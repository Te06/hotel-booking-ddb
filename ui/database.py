"""Catalog-only inspection and fixed read-only Oracle queries."""
import hashlib
import re

from src.db_connector.oracle_connector import OracleError, closing_resource, database_error
from src.query_engine.fragmentation import get_physical_fragments
from src.query_engine.global_schema import GLOBAL_SCHEMA

from ui.integration import ROOT, oracle_connector

PROCEDURES = ("INSERTBOOKING", "GETBOOKING", "INSERTSTAYDETAILS", "GETSTAYDETAILS")
VIEWS = ("HOTEL_GLOBAL", "BOOKING_GLOBAL", "STAY_DETAILS_GLOBAL")
FUNCTION = "CALCULATE_TOTAL_REVENUE"
INVOCATION = "SELECT CALCULATE_TOTAL_REVENUE() AS TOTAL_REVENUE FROM DUAL"
# Populate only after reviewing the official source, signature, and dependencies.
APPROVED_SOURCE_SHA256 = None


class RevenueUnavailable(ValueError):
    """The deployed function did not pass the invocation gate."""


OBJECT_SQL = """
SELECT object_name, object_type, status
FROM user_objects
WHERE (object_type = 'PROCEDURE' AND object_name IN
       ('INSERTBOOKING', 'GETBOOKING', 'INSERTSTAYDETAILS', 'GETSTAYDETAILS'))
   OR (object_type = 'VIEW' AND object_name IN
       ('HOTEL_GLOBAL', 'BOOKING_GLOBAL', 'STAY_DETAILS_GLOBAL'))
   OR (object_type = 'FUNCTION' AND object_name = :function_name)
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


def rows(cursor, sql, **binds):
    cursor.execute(sql, binds)
    return cursor.fetchall()


def function_metadata(cursor):
    source = "".join(line for (line,) in rows(cursor, SOURCE_SQL, name=FUNCTION, object_type="FUNCTION"))
    arguments = rows(cursor, ARGUMENT_SQL, name=FUNCTION)
    return source, arguments


def function_ready(source, arguments, status):
    if not source or status != "VALID" or not APPROVED_SOURCE_SHA256:
        return False
    if [tuple(argument) for argument in arguments] != [(0, None, "OUT", "NUMBER")]:
        return False
    return hashlib.sha256(source.encode("utf-8")).hexdigest() == APPROVED_SOURCE_SHA256


def oracle_read(config, operation):
    connector = oracle_connector(config)
    try:
        with connector.connection() as connection:
            with closing_resource(connection.cursor()) as cursor:
                cursor.execute("SET TRANSACTION READ ONLY")
                return operation(cursor)
    except (OracleError, RevenueUnavailable):
        raise
    except Exception as exc:
        raise database_error(exc) from None


def inspect(config):
    def read(cursor):
        objects = rows(cursor, OBJECT_SQL, function_name=FUNCTION)
        procedures = {}
        for name, kind, _ in objects:
            if kind == "PROCEDURE" and name in PROCEDURES:
                source = rows(cursor, SOURCE_SQL, name=name, object_type=kind)
                procedures[name] = ("".join(line for (line,) in source), rows(cursor, ARGUMENT_SQL, name=name))
        source, arguments = function_metadata(cursor)
        links = {int(name[4]) for (name,) in rows(cursor, LINK_SQL)}
        return {"objects": objects, "procedures": procedures, "links": sorted(links),
                "function_source": source, "function_ready": function_ready(source, arguments, function_status(objects))}
    return oracle_read(config, read)


def function_status(objects):
    return next((status for name, kind, status in objects if name == FUNCTION and kind == "FUNCTION"), None)


def run_revenue(config):
    def read(cursor):
        objects = rows(cursor, OBJECT_SQL, function_name=FUNCTION)
        source, arguments = function_metadata(cursor)
        if not function_ready(source, arguments, function_status(objects)):
            raise RevenueUnavailable("The deployed revenue function is not verified for execution.")
        return rows(cursor, INVOCATION)[0][0]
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
