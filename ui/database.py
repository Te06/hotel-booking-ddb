"""Catalog-only inspection and fixed read-only Oracle queries."""
import hashlib
import json
import re

import sqlglot
from sqlglot.tokens import TokenType

from src.db_connector.oracle_connector import OracleError, closing_resource, database_error
from src.query_engine.fragmentation import get_physical_fragments
from src.query_engine.global_schema import GLOBAL_SCHEMA

from ui.integration import ROOT, oracle_connector

PROCEDURES = {
    "InsertBooking": "Insert a booking into the local booking fragment.",
    "GetBooking": "Retrieve a local booking by ID.",
    "UpdateBooking": "Update local booking attributes while preserving its ID and country.",
    "DeleteBooking": "Delete a local booking and its associated stay details.",
    "InsertStayDetails": "Insert stay details into the local derived fragment.",
    "GetStayDetails": "Retrieve local stay details by booking ID.",
    "UpdateStayDetails": "Update local stay details for a booking.",
    "DeleteStayDetails": "Delete local stay details for a booking.",
}
VIEWS = ("HOTEL_GLOBAL", "BOOKING_GLOBAL", "STAY_DETAILS_GLOBAL")
REVENUE_VIEWS = VIEWS[1:]
HOTELS = {1: "City Hotel", 2: "Resort Hotel"}
FUNCTION = "CALCULATEGLOBALREVENUE"
INVOCATION = "SELECT CalculateGlobalRevenue(:hotel_id) AS total_revenue\nFROM dual"
LOCAL_FUNCTION = "CALCULATETOTALREVENUE"
LOCAL_INVOCATION = "SELECT CalculateTotalRevenue(:hotel_id) AS total_revenue\nFROM dual"
FUNCTIONS = {"global": (FUNCTION, INVOCATION), "local": (LOCAL_FUNCTION, LOCAL_INVOCATION)}
FUNCTION_ARGUMENTS = [(0, None, "OUT", "NUMBER"), (1, "P_HOTEL_ID", "IN", "NUMBER")]

# Reviewed deployment scripts from 609f16e.
APPROVED_SOURCE_SHA256 = "52152a3b0ce0ff0c97de04895309f9cad4db79cce18ae7ff52174d933c4b1b19"
APPROVED_LOCAL_SHA256 = {
    1: "23fc2bd3ba431d8c90ef0001c5f52a98530d9bafd9c0dad8ce17900936182b27",
    2: "1338140be04b6f8fa0c99ef6cab694ab67b12d45853083667a5348cf2a69a39a",
    3: "d26b380f237fbe98153061ea46ce61c77e669d7537c97bda167a7154aee6f219",
}
APPROVED_VIEW_SHA256 = {
    1: {
        "BOOKING_GLOBAL": "c6bd9fa0313aeaf99e5ef32a96c28c385d46fc3a4468c2f4ff20f0f8a0435abf",
        "STAY_DETAILS_GLOBAL": "3c73aa4f3d8b9fa3950c5a3d1e286410bbbaacb81aa67fca308d93f824ae2315",
    },
    2: {
        "BOOKING_GLOBAL": "067eaf360ef05c54f24645bd1fad5f4e641b3731f0eaad8149ba307290589dc7",
        "STAY_DETAILS_GLOBAL": "722de9c25e37f9c09feac6521b559e73f7f6e2769d75ece4670c97bf7adb934b",
    },
    3: {
        "BOOKING_GLOBAL": "a12d29047734ce224de057ed7a129287ebfb3efcb3fb8abb8fa948cdb6269061",
        "STAY_DETAILS_GLOBAL": "0ffd706747011023fb1d8feb5442edf8de987357806c093a164b520986f1f9a6",
    },
}


class DatabaseUnavailable(ValueError):
    """A safe Oracle validation message."""


class RevenueUnavailable(DatabaseUnavailable):
    """The deployed function did not pass the invocation gate."""


OBJECT_SQL = """
SELECT object_name, object_type, status
FROM user_objects
WHERE (object_type = 'PROCEDURE' AND object_name IN
       ('INSERTBOOKING', 'GETBOOKING', 'UPDATEBOOKING', 'DELETEBOOKING',
        'INSERTSTAYDETAILS', 'GETSTAYDETAILS', 'UPDATESTAYDETAILS', 'DELETESTAYDETAILS'))
   OR (object_type = 'VIEW' AND object_name IN
       ('HOTEL_GLOBAL', 'BOOKING_GLOBAL', 'STAY_DETAILS_GLOBAL'))
   OR (object_type = 'FUNCTION' AND object_name IN ('CALCULATEGLOBALREVENUE', 'CALCULATETOTALREVENUE'))
ORDER BY object_type, object_name
"""
SOURCE_SQL = """
SELECT text FROM user_source
WHERE name = :name AND type = :object_type ORDER BY line
"""
ARGUMENT_SQL = """
SELECT position, argument_name, in_out, data_type
FROM user_arguments
WHERE object_name = :name AND package_name IS NULL AND data_level = 0
ORDER BY position
"""
LINK_SQL = r"""
SELECT db_link FROM user_db_links
WHERE REGEXP_LIKE(db_link, '^SITE[123]_LINK(\.|$)')
ORDER BY db_link
"""
VIEW_SQL = "SELECT text, read_only, bequeath FROM user_views WHERE view_name = :name"
FUNCTION_DEPENDENCIES_SQL = """
SELECT referenced_name
FROM user_dependencies
WHERE name = :name AND type = 'FUNCTION'
  AND referenced_owner = USER AND referenced_type = :dependency_type
  AND referenced_link_name IS NULL
"""
TABLE_SQL = "SELECT table_name FROM {catalog} WHERE table_name IN ({bind_names})"
SCHEMA_SQL = "SELECT SYS_CONTEXT('USERENV', 'CURRENT_SCHEMA'), USER FROM sys.dual"


def rows(cursor, sql, *, fetch_decimals=False, **binds):
    if fetch_decimals:
        cursor.execute(sql, binds, fetch_decimals=True)
    else:
        cursor.execute(sql, binds)
    return cursor.fetchall()


def function_metadata(cursor, name):
    source = "".join(line or "" for (line,) in rows(cursor, SOURCE_SQL, name=name, object_type="FUNCTION"))
    arguments = rows(cursor, ARGUMENT_SQL, name=name)
    return source, arguments


def source_hash(source, *, view=False):
    """Ignore formatting and comments while preserving tokens and quoted values."""
    if not source or re.search(r"/\*\+|--\+", source):
        return None
    if view:
        # Oracle can represent WITH READ ONLY separately from the SELECT text.
        source = re.sub(r"\s+WITH\s+READ\s+ONLY\s*;?\s*$", "", source, flags=re.I)
        source = source.rstrip().removesuffix(";")
    try:
        tokens = sqlglot.Dialect.get_or_raise("oracle").tokenize(source)
    except sqlglot.errors.SqlglotError:
        return None
    quoted = {TokenType.IDENTIFIER, TokenType.STRING}
    canonical = [(token.token_type.name, token.text if token.token_type in quoted else token.text.upper())
                 for token in tokens]
    return hashlib.sha256(json.dumps(canonical).encode("utf-8")).hexdigest()


def repository_function(site, scope="global"):
    script = deployment_source(site, "09_create_global_function.sql" if scope == "global"
                               else "04_create_procedures.sql")
    name = FUNCTIONS[scope][0]
    return re.search(rf"^CREATE OR REPLACE (FUNCTION {name}\b.*?)(?=^/\s*$)",
                     script, re.M | re.S | re.I).group(1).strip()


def repository_views(site):
    script = deployment_source(site, "07_create_global_views.sql")
    return dict(re.findall(r"^CREATE OR REPLACE VIEW (\w+) AS\s+(.*?;)", script, re.M | re.S))


def repository_procedures(site):
    script = deployment_source(site, "04_create_procedures.sql")
    return {
        name: source.strip()
        for source, name in re.findall(
            r"^(CREATE OR REPLACE PROCEDURE (\w+)\b.*?)(?=^/\s*$)", script, re.M | re.S
        )
    }


def verify_revenue(cursor, site, objects, scope="global"):
    if not schema_matches(cursor):
        return "The current Oracle schema differs from the authenticated schema."
    name = FUNCTIONS[scope][0]
    status = object_status(objects, name, "FUNCTION")
    if status is None:
        return "Function is missing from the Oracle catalog."
    if status != "VALID":
        return "The deployed function is invalid."
    source, arguments = function_metadata(cursor, name)
    if [tuple(argument) for argument in arguments] != FUNCTION_ARGUMENTS:
        return "The deployed function signature differs from the reviewed signature."
    if not source.strip():
        return "The deployed function source is unavailable in the Oracle catalog."
    expected = APPROVED_SOURCE_SHA256 if scope == "global" else APPROVED_LOCAL_SHA256[site]
    if source_hash(source) != expected:
        return "The deployed function source differs from the reviewed source."
    kind = "VIEW" if scope == "global" else "TABLE"
    dependencies = {item for (item,) in rows(cursor, FUNCTION_DEPENDENCIES_SQL, name=name, dependency_type=kind)}
    if scope == "local":
        if dependencies != set(physical_tables(site)):
            return "The deployed function does not resolve to the expected local physical tables."
        return verify_site_tables(cursor, site, site)
    if dependencies != set(REVENUE_VIEWS):
        return "The deployed function does not resolve to both expected local global views."
    for name in REVENUE_VIEWS:
        definition = rows(cursor, VIEW_SQL, name=name)
        if ((name, "VIEW", "VALID") not in objects or len(definition) != 1
                or tuple(definition[0][1:]) != ("Y", "DEFINER")
                or source_hash(definition[0][0], view=True) != APPROVED_VIEW_SHA256[site][name]):
            return f"{name} is unavailable, invalid, or differs from its reviewed definition."
    return verify_physical_dependencies(cursor, site)


def schema_matches(cursor):
    schema = rows(cursor, SCHEMA_SQL)
    return len(schema) == 1 and schema[0][0] == schema[0][1]


def verify_physical_dependencies(cursor, local_site):
    # Use the same link names and base tables as the reviewed views.
    links = [int(name[4]) for (name,) in rows(cursor, LINK_SQL)]
    if sorted(links) != sorted({1, 2, 3} - {local_site}):
        return "The expected private database links are missing or ambiguous."
    for site in (1, 2, 3):
        try:
            issue = verify_site_tables(cursor, site, local_site)
        except Exception as exc:
            code = database_error(exc).error_code
            issue = f"Site {site} {'database link' if site != local_site else 'local table'} check failed ({code})."
        if issue:
            return issue
    return None


def physical_tables(site):
    return [row["Fragment"] for row in allocation() if row["Site"] == site and row["Relation"] != "HOTEL"]


def verify_site_tables(cursor, site, local_site):
    tables = physical_tables(site)
    binds = {f"t{index}": table for index, table in enumerate(tables)}
    catalog = "user_tables" if site == local_site else f"user_tables@SITE{site}_LINK"
    sql = TABLE_SQL.format(catalog=catalog, bind_names=", ".join(f":{name}" for name in binds))
    if {name for (name,) in rows(cursor, sql, **binds)} != set(tables):
        return f"Site {site} does not expose the expected physical tables."
    return None


def oracle_read(config, operation):
    connector = oracle_connector(config)
    try:
        with connector.connection() as connection:
            with closing_resource(connection.cursor()) as cursor:
                cursor.execute("SET TRANSACTION READ ONLY")
                return operation(cursor)
    except (OracleError, DatabaseUnavailable):
        raise
    except Exception as exc:
        raise database_error(exc) from None


def inspect(config):
    def read(cursor):
        objects = rows(cursor, OBJECT_SQL)
        procedures = {}
        for name, kind, _ in objects:
            if kind == "PROCEDURE" and name in {procedure.upper() for procedure in PROCEDURES}:
                procedures[name] = rows(cursor, ARGUMENT_SQL, name=name)
        links = {int(name[4]) for (name,) in rows(cursor, LINK_SQL)}
        revenue = {}
        for scope in FUNCTIONS:
            try:
                revenue[scope] = verify_revenue(cursor, config.current_site, objects, scope)
            except Exception as exc:
                revenue[scope] = f"Oracle could not verify the revenue dependencies ({database_error(exc).error_code})."
        return {"objects": objects, "procedures": procedures, "links": sorted(links),
                "revenue": revenue}
    return oracle_read(config, read)


def object_status(objects, name, kind):
    return next((status for candidate, category, status in objects if candidate == name and category == kind), None)


def run_revenue(config, hotel_id, scope="global"):
    if type(hotel_id) is not int or hotel_id not in HOTELS:
        raise RevenueUnavailable("Select an approved hotel.")
    if scope not in FUNCTIONS:
        raise RevenueUnavailable("Select an approved revenue scope.")

    def read(cursor):
        objects = rows(cursor, OBJECT_SQL)
        issue = verify_revenue(cursor, config.current_site, objects, scope)
        if issue:
            raise RevenueUnavailable(issue)
        return rows(cursor, FUNCTIONS[scope][1], hotel_id=hotel_id, fetch_decimals=True)[0][0]
    return oracle_read(config, read)


def allocation():
    return [
        {"Site": fragment["site_id"], "Relation": table, "Fragment": fragment["name"],
         "Attributes": ", ".join(fragment["columns"])}
        for table in GLOBAL_SCHEMA for fragment in get_physical_fragments(table)
    ]


def checked_counts(config):
    fragments = [row["Fragment"] for row in allocation() if row["Site"] == config.current_site]

    def read(cursor):
        return [{"Fragment": name, "Rows": rows(cursor, f"SELECT COUNT(*) FROM {name}")[0][0]}
                for name in fragments]
    return oracle_read(config, read)


def verify_deployed(config):
    statements = [(f"Site {site} link", f"SELECT 1 FROM DUAL@SITE{site}_LINK")
                  for site in (1, 2, 3) if site != config.current_site]
    statements += [(name, f"SELECT COUNT(*) FROM {name}") for name in VIEWS]
    checks = []
    for name, statement in statements:
        try:
            value = oracle_read(config, lambda cursor: rows(cursor, statement)[0][0])
            checks.append({"Object": name, "SQL": statement, "Status": "SUCCESS", "Result": value})
        except OracleError as exc:
            checks.append({"Object": name, "SQL": statement, "Status": exc.error_code, "Result": None})
    return checks


def recorded_distribution():
    """Read reviewed handover counts for the imported dataset."""
    path = ROOT / "docs/QUAN_DATABASE_HANDOVER_FINAL.md"
    source = path.read_text(encoding="utf-8")
    booking = {int(site): int(count.replace(".", "")) for site, count in re.findall(
        r"^\| Site ([123]) \| .+? \| ([\d.]+) \|$", source, re.M
    )}
    hotel_match = re.search(r"^\| HOTEL \| (\d+) \| hotel_id \|", source, re.M)
    return [{"Site": row["Site"], "Fragment": row["Fragment"],
             "Recorded rows": int(hotel_match[1]) if hotel_match and row["Relation"] == "HOTEL"
             else booking.get(row["Site"]) if row["Relation"] != "HOTEL" else None}
            for row in allocation()]


def deployment_source(site, filename):
    return (ROOT / "database/sql" / f"site{site}" / filename).read_text(encoding="utf-8-sig")
