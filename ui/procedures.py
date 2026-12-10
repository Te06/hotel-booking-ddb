"""Allowlisted Oracle procedure calls and demo record validation."""

import hashlib
import json
import re
from decimal import Decimal, InvalidOperation

from src.db_connector.oracle_connector import closing_resource
from src.query_engine.fragmentation import get_horizontal_fragments, get_physical_fragments
from ui import database as db
from ui.procedure_sources import APPROVED_PROCEDURE_SHA256

DEMO_MIN, DEMO_MAX = 900001000, 900001999
SITE_RANGES = {
    1: (DEMO_MIN, 900001332), 2: (900001333, 900001665), 3: (900001666, DEMO_MAX),
}
READ_NAMES = ("GetBooking", "GetStayDetails")
DEFAULT_BOOKING = {
    "p_hotel_id": 1, "p_arrival_year": 2018, "p_customer_type": "Transient",
    "p_market_segment": "Assigned by demo registry", "p_lead_time": 10, "p_adr": "100.00", "p_is_canceled": 0,
}
DEFAULT_STAY = {
    "p_arrival_month": "July", "p_arrival_day": 15, "p_adults": 2, "p_children": 0,
    "p_babies": 0, "p_weekend_nights": 2, "p_week_nights": 3, "p_reserved_room_type": "A", "p_meal": "BB",
}
TEXT_MAX = {"p_customer_type": 20, "p_market_segment": 30, "p_arrival_month": 10,
            "p_reserved_room_type": 1, "p_meal": 15}
NUMBER_LIMITS = {"p_booking_id": (1, 9999999999), "p_arrival_year": (1, 9999),
                 "p_lead_time": (0, 99999), "p_is_canceled": (0, 1), "p_arrival_day": (1, 31),
                 **dict.fromkeys(("p_adults", "p_children", "p_babies", "p_weekend_nights",
                                  "p_week_nights"), (0, 999))}
PK_SQL = """
SELECT c.table_name, k.column_name
FROM user_constraints c JOIN user_cons_columns k ON k.constraint_name = c.constraint_name
WHERE c.table_name = :table_name AND c.constraint_type = 'P' AND c.status = 'ENABLED'
  AND c.validated = 'VALIDATED' AND c.deferrable = 'NOT DEFERRABLE'
ORDER BY k.position
"""
TRIGGER_SQL = "SELECT trigger_name FROM user_triggers WHERE table_name = :table_name AND status = 'ENABLED'"
DEPLOYMENT_SQL = """
SELECT SYS_CONTEXT('USERENV', 'DB_UNIQUE_NAME'), SYS_CONTEXT('USERENV', 'CON_NAME'),
       SYS_CONTEXT('USERENV', 'SESSION_USER'), global_name
FROM sys.global_name
"""


class ProcedureUnavailable(db.DatabaseUnavailable):
    """Return a safe validation or execution message to the dashboard."""


def signature(site, name):
    if name not in db.PROCEDURES:
        raise ProcedureUnavailable("Choose an official procedure.")
    source = db.repository_procedures(site)[name]
    declaration = source.split("(", 1)[1].split(")", 1)[0]
    return [tuple(parameter.split()) for parameter in declaration.strip().split(",")]


def invocation(site, name):
    arguments = ", ".join(f":{parameter}" for parameter, _, _ in signature(site, name))
    return f"BEGIN {name}({arguments}); END;"


def default_country(site):
    fragment = get_horizontal_fragments("BOOKING")[site - 1]
    return fragment.get("countries", ["USA"])[0]


def defaults(site, name):
    values = {**DEFAULT_BOOKING, **DEFAULT_STAY, "p_country": default_country(site),
              "p_booking_id": 1 if name in READ_NAMES else SITE_RANGES[site][0]}
    return {parameter: values[parameter] for parameter, direction, _ in signature(site, name) if direction == "IN"}


def validate_parameters(site, name, values):
    if values.keys() != defaults(site, name).keys():
        raise ProcedureUnavailable("Fill in exactly the displayed input parameters.")
    clean = dict(values)
    for field, value in values.items():
        if field == "p_hotel_id":
            if type(value) is not int or value not in db.HOTELS:
                raise ProcedureUnavailable("Select an approved hotel ID.")
        elif field == "p_country":
            fragment = get_horizontal_fragments("BOOKING")[site - 1]
            valid_country = isinstance(value, str) and re.fullmatch("[A-Z]{3}", value)
            if value in (None, "") and fragment.get("includes_null"):
                clean[field] = None
            elif not valid_country or (value not in fragment["countries"] if "countries" in fragment
                                       else value in fragment["excluded_countries"]):
                raise ProcedureUnavailable("Country does not belong to the current site's booking fragment.")
        elif field == "p_adr":
            try:
                decimal = Decimal(str(value))
            except InvalidOperation:
                raise ProcedureUnavailable("ADR must be numeric.") from None
            if not decimal.is_finite() or not 0 <= decimal < 100000000 or decimal.as_tuple().exponent < -2:
                raise ProcedureUnavailable("ADR must fit NUMBER(10,2) with up to two decimal places.")
            clean[field] = decimal
        elif field in TEXT_MAX:
            if not isinstance(value, str) or not value.strip() or len(value) > TEXT_MAX[field]:
                raise ProcedureUnavailable(f"{field} must contain 1 to {TEXT_MAX[field]} characters.")
        elif field in NUMBER_LIMITS:
            minimum, maximum = NUMBER_LIMITS[field]
            if field == "p_children" and value is None:
                continue
            if type(value) is not int or not minimum <= value <= maximum:
                raise ProcedureUnavailable(f"{field} must be an integer from {minimum} through {maximum}.")
    return clean


def verify_procedure(cursor, site, name, objects):
    oracle_name = name.upper()
    if db.object_status(objects, oracle_name, "PROCEDURE") != "VALID":
        raise ProcedureUnavailable(f"{name} is missing or invalid in the local Oracle catalog.")
    source = "".join(line or "" for (line,) in db.rows(
        cursor, db.SOURCE_SQL, name=oracle_name, object_type="PROCEDURE"))
    if db.source_hash(source) != APPROVED_PROCEDURE_SHA256[site][name]:
        raise ProcedureUnavailable(f"{name} does not match the reviewed source for Site {site}.")
    deployed = db.rows(cursor, db.ARGUMENT_SQL, name=oracle_name)
    expected = [(index, param.upper(), direction, "REF CURSOR" if kind == "SYS_REFCURSOR" else kind)
                for index, (param, direction, kind) in enumerate(signature(site, name), 1)]
    if [tuple(row) for row in deployed] != expected:
        raise ProcedureUnavailable(f"{name} does not match the reviewed signature.")


def verify_schema(cursor):
    if not db.schema_matches(cursor):
        raise ProcedureUnavailable("Oracle must use the authenticated user's schema.")


def run_read(config, name, values):
    if name not in READ_NAMES:
        raise ProcedureUnavailable("Choose an official read procedure.")
    clean = validate_parameters(config.current_site, name, values)

    def read(cursor):
        verify_schema(cursor)
        objects = db.rows(cursor, db.OBJECT_SQL)
        verify_procedure(cursor, config.current_site, name, objects)
        with closing_resource(cursor.connection.cursor()) as output:
            cursor.execute(invocation(config.current_site, name), {**clean, "p_result": output})
            return {"columns": [column[0] for column in output.description], "rows": output.fetchall()}
    return db.oracle_read(config, read)


def verify_write_tables(cursor, site):
    issue = db.verify_site_tables(cursor, site, site)
    if issue:
        raise ProcedureUnavailable(issue)
    for table in db.physical_tables(site):
        if db.rows(cursor, PK_SQL, table_name=table) != [(table, "BOOKING_ID")]:
            raise ProcedureUnavailable(f"{table} requires an enabled, validated, non-deferrable booking ID key.")
        if db.rows(cursor, TRIGGER_SQL, table_name=table):
            raise ProcedureUnavailable(f"{table} has enabled triggers. Demo Write Mode is unavailable.")


def digest(values):
    def normalized(value):
        return str(value.normalize()) if isinstance(value, Decimal) else value

    text = json.dumps([normalized(value) for value in values], ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def endpoint(settings):
    return digest((settings.site_id, settings.host, settings.port, settings.service_name, settings.username))


def deployment_identity(cursor, endpoint_hash):
    verify_schema(cursor)
    identity = db.rows(cursor, DEPLOYMENT_SQL)
    if len(identity) != 1 or not all(identity[0]):
        raise ProcedureUnavailable("Oracle deployment identity could not be verified.")
    return digest((endpoint_hash, *identity[0]))


def validate_demo_id(site, booking_id):
    minimum, maximum = SITE_RANGES[site]
    if type(booking_id) is not int or not minimum <= booking_id <= maximum:
        raise ProcedureUnavailable(f"Site {site} demonstration booking IDs are {minimum}–{maximum}.")


def verify_global_id_available(cursor, site, booking_id):
    issue = db.verify_physical_dependencies(cursor, site)
    if issue:
        raise ProcedureUnavailable(f"Global booking ID availability could not be verified. {issue}")
    for peer in SITE_RANGES:
        link = "" if peer == site else f"@SITE{peer}_LINK"
        for table in db.physical_tables(peer):
            if db.rows(cursor, f"SELECT booking_id FROM {table}{link} WHERE booking_id = :id", id=booking_id):
                raise ProcedureUnavailable(f"The demonstration booking ID is already present at Site {peer}.")


def snapshot(cursor, site, booking_id, *, lock=False):
    """Hash actual primary-key rows and record the booking's provenance marker."""
    tables = {}
    for relation in ("BOOKING", "STAY_DETAILS"):
        for fragment in get_physical_fragments(relation):
            if fragment["site_id"] != site:
                continue
            name = fragment["name"]
            columns = fragment["columns"]
            suffix = " FOR UPDATE NOWAIT" if lock else ""
            sql = (f"SELECT ROWIDTOCHAR(t.ROWID), {', '.join(columns)} "
                   f"FROM {name} t WHERE booking_id = :id{suffix}")
            rows = db.rows(cursor, sql, id=booking_id, fetch_decimals=True)
            if len(rows) > 1:
                raise ProcedureUnavailable(f"Multiple matching records exist in {name}.")
            if rows:
                row = rows[0]
                marker = row[1 + columns.index("market_segment")] if "market_segment" in columns else None
                tables[name] = {"hash": digest(row), "marker": marker if (
                    isinstance(marker, str) and re.fullmatch(r"DDB-DEMO-[0-9a-f]{20}", marker)) else None}
    return tables


def verify_owned(site, record, actual):
    booking_tables = set(db.physical_tables(site)) - {f"STAY_DETAILS_{site}"}
    token = record.get("token") if record else None
    if (not record or record["state"] not in ("committed", "reconciled")
            or not isinstance(token, str) or not re.fullmatch(r"DDB-DEMO-[0-9a-f]{20}", token)
            or not booking_tables <= actual.keys() or record["tables"] != actual
            or not any(info["marker"] == token for info in actual.values())):
        raise ProcedureUnavailable("The current booking and stay details do not match a verified demo record.")


def verify_after(site, name, before, after, token):
    stay = f"STAY_DETAILS_{site}"
    booking_tables = set(db.physical_tables(site)) - {stay}
    expected = set(before)
    if name == "DeleteBooking":
        expected.clear()
    elif name == "DeleteStayDetails":
        expected.discard(stay)
    elif name == "InsertBooking":
        expected = booking_tables
    elif name == "InsertStayDetails":
        expected.add(stay)
    if expected != set(after) or (after and not any(info["marker"] == token for info in after.values())):
        raise ProcedureUnavailable("The procedure outcome does not match the expected demo record.")
