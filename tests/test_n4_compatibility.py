"""N4 boundary checks; fake Oracle execution is never physical DB evidence."""

from copy import deepcopy
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import inspect
import json
from pathlib import Path
import socket

import oracledb
import pytest
import sqlglot

from src.db_connector.oracle_connector import OracleConnector, database_error
from src.execution.local_executor import LocalQueryExecutor
from src.execution.result_serialization import (
    SerializationError, decode_result, decode_value, encode_result, encode_value,
)
from src.execution.sql_safety import TaskValidationError, validate_local_task
from src.network.message_framing import receive_message, send_message
from src.network.protocol import create_request, create_response, validate_request, validate_response
from src.query_engine import plan_query
from src.query_engine.execution_plan import create_sql_task


DEMO_QUERIES = [query.sql(dialect="oracle", comments=False) for query in
                sqlglot.parse(Path("docs/demo_queries.sql").read_text(encoding="utf-8"), read="oracle")
                if query is not None]


@pytest.mark.parametrize("sql", DEMO_QUERIES)
@pytest.mark.parametrize("verified_keys", [False, True])
def test_official_planner_tasks_execute_through_n4_with_fake_driver(
    oracle_config, oracle_driver, sql, verified_keys,
):
    for coordinator in (1, 2, 3):
        plans = plan_query(sql, coordinator, vertical_keys_verified=verified_keys)
        for key in ("baseline_plan", "optimized_plan"):
            for task in plans[key]["tasks"]:
                config = replace(oracle_config, site_id=task["site_id"])
                validated = validate_local_task(task, config.site_id, config.username)
                assert '"HOTEL_APP".' in validated.sql
                oracle_driver.description = [(column,) for column in task["output_columns"]]
                oracle_driver.rows = [tuple(None for _ in task["output_columns"])]
                result = LocalQueryExecutor(OracleConnector(config, driver=oracle_driver)).execute(task)
                assert result["status"] == "SUCCESS", (task, result)
                assert result["columns"] == task["output_columns"]
                assert result["row_count"] == 1
                assert oracle_driver.connections[-1].closed
                assert oracle_driver.cursors[-1].closed


@pytest.mark.parametrize("sql", [
    "SELECT q.* FROM (SELECT * FROM OTHER.BOOKING_3A) q",
    "SELECT q.* FROM (SELECT * FROM BOOKING_1) q",
    "SELECT q.* FROM (SELECT * FROM BOOKING_3A FOR UPDATE) q",
    "SELECT q.* FROM (SELECT do_write() FROM BOOKING_3A) q",
    "SELECT q.* FROM (SELECT * FROM BOOKING_3A@evil) q",
    "SELECT q.* FROM (SELECT * FROM BOOKING_3A UNION ALL SELECT * FROM BOOKING_3B) q",
    "SELECT (SELECT booking_id FROM BOOKING_3A) FROM BOOKING_3A",
    "SELECT * FROM BOOKING_3A WHERE booking_id IN (SELECT booking_id FROM BOOKING_3B)",
])
def test_nested_queries_do_not_bypass_local_authorization(sql):
    task = create_sql_task("unsafe-nested", 3, sql, ["BOOKING_3A"], ["booking_id"])
    with pytest.raises(TaskValidationError):
        validate_local_task(task, 3, "HOTEL_APP")


@pytest.mark.parametrize("kind,text", [
    ("decimal", "1_2"), ("decimal", " 1.20"), ("decimal", "1.20 "),
    ("decimal", "１２.５"), ("decimal", "1,20"),
    ("date", "20261207"), ("date", "2026-W50-1"),
    ("datetime", "2026-12-07"),
    ("datetime", "2026-12-07T01:02:03.1234567"),
    ("datetime", "2026-12-07T01:02:03.1234567+07:00"),
    ("datetime", "2026-12-07T01:02:03+00:00:00.1234567"),
    ("datetime", "2026-12-07T01:02:03+00:61"),
])
def test_malformed_typed_text_is_rejected_without_rounding(kind, text):
    with pytest.raises(SerializationError):
        decode_value({"*type*": kind, "value": text})


def make_result(rows):
    return {"task_id": "compat-1", "site_id": 3, "status": "SUCCESS", "columns": ["value"],
            "rows": rows, "row_count": len(rows), "execution_time_ms": 0.5}


@pytest.mark.parametrize("value", [
    2**100 + 1, Decimal("125.7500"), Decimal("-0.0000"), Decimal("1E+50"),
    date(2026, 12, 7), datetime(2026, 12, 7, 14, 30, 59, 999999),
    datetime(2026, 12, 7, 14, 30, 59, 123456, tzinfo=timezone(timedelta(hours=7))),
    datetime(2026, 12, 7, 14, 30, 59, 123456, tzinfo=timezone(timedelta(hours=-5, minutes=-30))),
    "Khách sạn 🏨", None,
])
def test_precision_types_and_immutability_through_real_framing(value):
    original = make_result([[value], [value]])
    snapshot = deepcopy(original)
    request = create_request("EXECUTE_SQL", 1, 3, create_sql_task(
        "compat-1", 3, "SELECT adr FROM BOOKING_3B", ["BOOKING_3B"], ["value"]))
    encoded = encode_result(original)
    assert original == snapshot
    wire_snapshot = deepcopy(encoded)
    response = create_response(request, "SQL_RESULT", encoded)
    sender, receiver = socket.socketpair()
    with sender, receiver:
        receiver.settimeout(1)
        sent = send_message(sender, response)
        received, size = receive_message(receiver)
    validate_response(received, request)
    restored = decode_result(received["payload"])
    assert sent == size
    assert restored == original
    assert encoded == wire_snapshot
    assert type(restored["rows"][0][0]) is type(value)
    if isinstance(value, Decimal):
        assert restored["rows"][0][0].as_tuple() == value.as_tuple()
    if isinstance(value, datetime):
        assert restored["rows"][0][0].utcoffset() == value.utcoffset()
    restored["columns"].append("changed")
    assert original == snapshot


def test_exact_existing_codec_spelling_and_proposed_key_are_not_aliases():
    assert encode_value(Decimal("125.7500")) == {"*type*": "decimal", "value": "125.7500"}
    with pytest.raises(SerializationError):
        decode_value({"_type_": "decimal", "value": "125.7500"})


def test_decoding_is_not_a_json_object_hook():
    marker = {"*type*": "decimal", "value": "1.20"}
    decoded = json.loads(json.dumps({"arbitrary": marker}))
    assert isinstance(decoded["arbitrary"], dict)
    original = {"task_id": "t1", "site_id": 3, "status": "ERROR", "error_code": "DB_EXECUTION_ERROR",
                "error_message": json.dumps(marker)}
    assert decode_result(original) == original


def test_duplicate_output_columns_are_preserved_by_task_codec():
    original = make_result([[1, 1], [1, 1]])
    original["columns"] = ["b.booking_id", "b.booking_id"]
    assert decode_result(encode_result(original)) == original


def test_native_typed_bind_parameters_are_forwarded(oracle_config, oracle_driver):
    params = {"rate": Decimal("125.7500"), "day": date(2026, 12, 7),
              "moment": datetime(2026, 12, 7, 13, 14, 15, 123456)}
    task = create_sql_task("bind-types", 3,
        "SELECT booking_id FROM BOOKING_3B WHERE adr=:rate AND booking_id=:day AND booking_id=:moment",
        ["BOOKING_3B"], ["booking_id"], params)
    result = LocalQueryExecutor(OracleConnector(oracle_config, driver=oracle_driver)).execute(task)
    assert result["status"] == "SUCCESS"
    assert oracle_driver.executions[1][1] == params
    assert oracle_driver.cursors[0].input_sizes["moment"] == oracledb.DB_TYPE_TIMESTAMP
    assert oracle_driver.executions[1][1]["rate"].as_tuple() == params["rate"].as_tuple()


def test_typed_parameter_wire_support_stops_at_envelope_validation():
    encoded = {"rate": encode_value(Decimal("125.7500"))}
    task = create_sql_task("bind-wire", 3, "SELECT adr FROM BOOKING_3B WHERE adr=:rate",
                           ["BOOKING_3B"], ["adr"], encoded)
    request = create_request("EXECUTE_SQL", 1, 3, task)
    validate_request(request)
    # Records the missing boundary: no typed-parameter decoder exists yet.
    assert isinstance(validate_local_task(task, 3, "HOTEL_APP").task["parameters"]["rate"], dict)


def test_protocol_validation_is_not_task_result_validation():
    task = create_sql_task("expected-id", 3, "SELECT adr FROM BOOKING_3B", ["BOOKING_3B"], ["adr"])
    request = create_request("EXECUTE_SQL", 1, 3, task)
    response = create_response(request, "SQL_RESULT", {"task_id": "unrelated", "rows": "invalid"})
    validate_response(response, request)
    with pytest.raises(SerializationError):
        decode_result(response["payload"])


@pytest.mark.parametrize("code,expected", [
    (1017, "DB_AUTHENTICATION_ERROR"), (12514, "DB_SERVICE_ERROR"),
    (942, "DB_TABLE_NOT_FOUND"), (1008, "DB_BIND_ERROR"),
    (1031, "SQL_NOT_AUTHORIZED"), (933, "SQL_SYNTAX_ERROR"), (1013, "DB_TIMEOUT"),
])
def test_existing_application_error_vocabulary_is_preserved(oracle_driver, code, expected):
    assert database_error(oracle_driver.Error(code)).error_code == expected


def test_installed_driver_accepts_statement_scoped_fetch_decimals():
    parameter = inspect.signature(oracledb.Cursor.execute).parameters["fetch_decimals"]
    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY


@pytest.mark.parametrize("kind", ["DB_TYPE_CLOB", "DB_TYPE_BLOB", "DB_TYPE_JSON", "DB_TYPE_RAW",
    "DB_TYPE_ROWID", "DB_TYPE_OBJECT", "DB_TYPE_INTERVAL_DS", "DB_TYPE_CURSOR"])
def test_unsupported_oracle_types_cannot_masquerade_as_supported_python_values(
    oracle_config, oracle_driver, kind,
):
    oracle_driver.description = [("BOOKING_ID", getattr(oracledb, kind), None, None, None, None, True)]
    oracle_driver.rows = [("ordinary-looking text",)]
    task = create_sql_task("unsupported-type", 3, "SELECT booking_id FROM BOOKING_3A",
                           ["BOOKING_3A"], ["booking_id"])
    result = LocalQueryExecutor(OracleConnector(oracle_config, driver=oracle_driver)).execute(task)
    assert result["error_code"] == "SERIALIZATION_ERROR"
    assert not oracle_driver.fetch_sizes
    assert oracle_driver.connections[0].closed and oracle_driver.cursors[0].closed


def test_integral_and_fractional_decimal_rows_never_pass_through_float(oracle_config, oracle_driver):
    values = (Decimal("12345678901234567890123456789012345678"), Decimal("125.7500"))
    oracle_driver.description = [("ID", oracledb.DB_TYPE_NUMBER, None, None, 38, 0, False),
                                 ("ADR", oracledb.DB_TYPE_NUMBER, None, None, 10, 2, False)]
    oracle_driver.rows = [values]
    task = create_sql_task("number-types", 3, "SELECT booking_id AS id,adr FROM BOOKING_3B",
                           ["BOOKING_3B"], ["id", "adr"])
    result = LocalQueryExecutor(OracleConnector(oracle_config, driver=oracle_driver)).execute(task)
    assert result["status"] == "SUCCESS"
    actual = result["rows"][0]
    assert all(type(value) is Decimal for value in actual)
    assert [value.as_tuple() for value in actual] == [value.as_tuple() for value in values]
    assert oracle_driver.executions[-1][2]["fetch_decimals"] is True
