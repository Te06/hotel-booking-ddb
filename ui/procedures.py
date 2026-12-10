"""Allowlisted Oracle procedure calls and session-owned rollback demonstrations."""

import re
from decimal import Decimal, InvalidOperation

from src.db_connector.oracle_connector import OracleError, closing_resource, database_error
from src.query_engine.fragmentation import get_horizontal_fragments
from ui import database as db
from ui.procedure_sources import APPROVED_PROCEDURE_SHA256

DEMO_MIN, DEMO_MAX = 900001000, 900001999
READ_NAMES = ("GetBooking", "GetStayDetails")
DEFAULT_BOOKING = {
    "p_hotel_id": 1, "p_arrival_year": 2018, "p_customer_type": "Transient",
    "p_market_segment": "Online TA", "p_lead_time": 10, "p_adr": "100.00", "p_is_canceled": 0,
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
              "p_booking_id": 1 if name in READ_NAMES else DEMO_MIN}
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


def verify_demo_id(cursor, site, booking_id):
    for table in db.physical_tables(site):
        if db.rows(cursor, PK_SQL, table_name=table) != [(table, "BOOKING_ID")]:
            raise ProcedureUnavailable(f"{table} requires an enabled, validated, non-deferrable booking ID key.")
        if db.rows(cursor, TRIGGER_SQL, table_name=table):
            raise ProcedureUnavailable(f"{table} has enabled triggers. Demo Write Mode is unavailable.")
        if db.rows(cursor, f"SELECT booking_id FROM {table} WHERE booking_id = :id", id=booking_id):
            raise ProcedureUnavailable("That demonstration ID already exists. Choose another reserved ID.")


def seed_steps(site, name, booking_id):
    booking = (("InsertBooking", {**DEFAULT_BOOKING, "p_country": default_country(site),
                                 "p_booking_id": booking_id}),)
    stay = (("InsertStayDetails", {**DEFAULT_STAY, "p_booking_id": booking_id}),)
    if name == "InsertBooking":
        return ()
    if name in ("DeleteBooking", "UpdateStayDetails", "DeleteStayDetails"):
        return booking + stay
    return booking


def run_write(config, name, values, *, authorized):
    if authorized is not True or name not in db.PROCEDURES or name in READ_NAMES:
        raise ProcedureUnavailable("Explicit Demo Write Mode authorization is required.")
    site = config.current_site
    clean = validate_parameters(site, name, values)
    booking_id = clean["p_booking_id"]
    if not DEMO_MIN <= booking_id <= DEMO_MAX:
        raise ProcedureUnavailable("Choose a booking ID in the reserved demonstration range.")
    steps = [(step, validate_parameters(site, step, inputs)) for step, inputs in seed_steps(site, name, booking_id)]
    steps.append((name, clean))
    connector = db.oracle_connector(config)
    try:
        with connector.connection() as connection:
            try:
                with closing_resource(connection.cursor()) as cursor:
                    verify_schema(cursor)
                    objects = db.rows(cursor, db.OBJECT_SQL)
                    for step in dict.fromkeys(step for step, _ in steps):
                        verify_procedure(cursor, site, step, objects)
                    issue = db.verify_site_tables(cursor, site, site)
                    if issue:
                        raise ProcedureUnavailable(issue)
                    verify_demo_id(cursor, site, booking_id)
                    for step, inputs in steps:
                        cursor.execute(invocation(site, step), inputs)
            finally:
                connection.rollback()
    except (OracleError, ProcedureUnavailable):
        raise
    except Exception as exc:
        raise database_error(exc) from None
    return tuple(step for step, _ in steps)
