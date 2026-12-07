from datetime import date, datetime
from decimal import Decimal

import pytest

from src.db_connector.oracle_connector import OracleConnector
from src.execution.local_executor import LocalQueryExecutor
from src.execution.result_serialization import decode_result
from src.execution.sql_safety import TaskValidationError
from src.query_engine.execution_plan import create_sql_task, build_execution_plan, task_result_node
from src.query_engine.execution_plan_validator import validate_execution_plan


def task():
    return create_sql_task("local-1", 3, "SELECT booking_id FROM BOOKING_3A", ["BOOKING_3A"], ["booking_id"])


def executor(config, driver, batch_size=1000):
    return LocalQueryExecutor(OracleConnector(config, driver=driver), batch_size=batch_size)


def test_success_contract_resources_and_no_network_metrics(oracle_config, oracle_driver):
    request = task()
    plan = build_execution_plan("BASELINE", 3, [request], task_result_node(request["task_id"]))
    assert validate_execution_plan(plan) == []
    result = executor(oracle_config, oracle_driver).execute(plan["tasks"][0])
    assert set(result) == {"task_id", "site_id", "status", "columns", "rows", "row_count", "execution_time_ms"}
    assert result["status"] == "SUCCESS"
    assert result["rows"] == [[1]] and result["row_count"] == 1
    assert result["columns"] == ["booking_id"]
    assert result["execution_time_ms"] > 0
    assert oracle_driver.cursors[0].closed and oracle_driver.connections[0].closed
    assert oracle_driver.executions[0] == ("SET TRANSACTION READ ONLY", None, {})
    assert oracle_driver.executions[1][2] == {"fetch_decimals": True}
    assert '"HOTEL_APP".BOOKING_3A' in oracle_driver.executions[1][0]


def test_timestamp_precision_metadata_is_checked(oracle_config, oracle_driver):
    import oracledb
    oracle_driver.description = [("BOOKING_ID", oracledb.DB_TYPE_TIMESTAMP, None, None, 9, 0, True)]
    result = executor(oracle_config, oracle_driver).execute(task())
    assert result["error_code"] == "SERIALIZATION_ERROR"
    assert not oracle_driver.fetch_sizes


def test_parameters_forwarded_unchanged(oracle_config, oracle_driver):
    request = task()
    request["sql"] += " WHERE booking_id=:id"
    request["parameters"] = {"id": 100}
    assert executor(oracle_config, oracle_driver).execute(request)["status"] == "SUCCESS"
    assert oracle_driver.executions[1][1] == {"id": 100}


def test_vertical_join_and_metadata_alias_order(oracle_config, oracle_driver):
    request = create_sql_task("join-1", 3,
        'SELECT a.booking_id AS "Id",b.adr AS "Rate" FROM BOOKING_3A a INNER JOIN BOOKING_3B b ON a.booking_id=b.booking_id',
        ["BOOKING_3A", "BOOKING_3B"], ["Id", "Rate"])
    oracle_driver.description = [("Id",), ("Rate",)]
    oracle_driver.rows = [(1, Decimal("123.450000000000000000001"))]
    result = executor(oracle_config, oracle_driver).execute(request)
    assert result["columns"] == ["Id", "Rate"]
    assert decode_result(result)["rows"] == [[1, Decimal("123.450000000000000000001")]]
    assert "INNER JOIN" in oracle_driver.executions[1][0]


def test_empty_success_distinct_from_error(oracle_config, oracle_driver):
    oracle_driver.rows = []
    result = executor(oracle_config, oracle_driver).execute(task())
    assert result["status"] == "SUCCESS" and result["rows"] == [] and result["row_count"] == 0
    assert result["columns"] == ["booking_id"]
    oracle_driver.execute_error = oracle_driver.Error(942)
    failed = executor(oracle_config, oracle_driver).execute(task())
    assert failed["status"] == "ERROR" and "rows" not in failed


def test_null_unicode_decimal_and_temporal_values(oracle_config, oracle_driver):
    request = task()
    request["sql"] = "SELECT * FROM BOOKING_3A"
    request["output_columns"] = ["id", "null_value", "rate", "text", "date_value", "time_value", "float_value"]
    oracle_driver.description = [(column.upper(),) for column in request["output_columns"]]
    values = (123, None, Decimal("9999999999999999999999.00000000000001"),
              "Khách sạn", date(2026, 12, 7), datetime(2026, 12, 7, 12, 30, 10, 123456), 1.25)
    oracle_driver.rows = [values, values]
    result = executor(oracle_config, oracle_driver).execute(request)
    assert result["row_count"] == 2
    assert decode_result(result)["rows"] == [list(values), list(values)]


def test_large_results_fetch_all_batches_preserve_duplicates(oracle_config, oracle_driver):
    oracle_driver.rows = [(i // 2,) for i in range(25003)]
    result = executor(oracle_config, oracle_driver, 512).execute(task())
    assert result["row_count"] == 25003
    assert result["rows"] == [list(row) for row in oracle_driver.rows]
    assert len(oracle_driver.fetch_sizes) == 50
    assert set(oracle_driver.fetch_sizes) == {512}


@pytest.mark.parametrize("change,code", [
    ({"site_id": 2}, "TASK_SITE_MISMATCH"),
    ({"fragments": ["BOOKING_1"]}, "SQL_NOT_AUTHORIZED"),
    ({"sql": "DELETE FROM BOOKING_3A"}, "SQL_NOT_AUTHORIZED"),
    ({"parameters": []}, "INVALID_TASK"),
    ({"sql": "SELECT FROM"}, "SQL_SYNTAX_ERROR"),
    ({"sql": "SELECT * FROM BOOKING_3A WHERE country=:c"}, "DB_BIND_ERROR"),
])
def test_validation_precedes_any_connection(oracle_config, oracle_driver, change, code):
    request = task()
    request.update(change)
    result = executor(oracle_config, oracle_driver).execute(request)
    assert result["status"] == "ERROR" and result["error_code"] == code
    assert result["task_id"] == request["task_id"] and result["site_id"] == 3
    assert not oracle_driver.connect_calls


@pytest.mark.parametrize("invalid_task", [None, {}, {"task_id": ""}, {"task_id": 123}])
def test_missing_task_identity_raises_without_connection(oracle_config, oracle_driver, invalid_task):
    with pytest.raises(TaskValidationError):
        executor(oracle_config, oracle_driver).execute(invalid_task)
    assert not oracle_driver.connect_calls


@pytest.mark.parametrize("stage,code,full,expected", [
    ("connect_error", 1017, "ORA-01017", "DB_AUTHENTICATION_ERROR"),
    ("connect_error", 12514, "ORA-12514", "DB_SERVICE_ERROR"),
    ("execute_error", 942, "ORA-00942", "DB_TABLE_NOT_FOUND"),
    ("execute_error", 904, "ORA-00904", "SQL_SYNTAX_ERROR"),
    ("execute_error", 1008, "ORA-01008", "DB_BIND_ERROR"),
    ("execute_error", 1031, "ORA-01031", "SQL_NOT_AUTHORIZED"),
    ("execute_error", 0, "DPY-4024", "DB_TIMEOUT"),
    ("execute_error", 9999, "ORA-09999", "DB_EXECUTION_ERROR"),
    ("fetch_error", 3113, "ORA-03113", "DB_EXECUTION_ERROR"),
    ("readonly_error", 1031, "ORA-01031", "SQL_NOT_AUTHORIZED"),
])
def test_oracle_failures_are_safe_and_cleanup(oracle_config, oracle_driver, stage, code, full, expected):
    setattr(oracle_driver, stage, oracle_driver.Error(code, full, "password=never-leak host=private"))
    result = executor(oracle_config, oracle_driver).execute(task())
    assert result["status"] == "ERROR" and result["error_code"] == expected
    assert "never-leak" not in str(result) and "private" not in str(result)
    assert "rows" not in result
    assert all(connection.closed for connection in oracle_driver.connections)
    assert all(cursor.closed for cursor in oracle_driver.cursors)


@pytest.mark.parametrize("stage", ["cursor_close_error", "connection_close_error"])
def test_cleanup_failure_is_not_success(oracle_config, oracle_driver, stage):
    setattr(oracle_driver, stage, RuntimeError("sensitive cleanup failure"))
    result = executor(oracle_config, oracle_driver).execute(task())
    assert result["error_code"] == "RESOURCE_CLEANUP_ERROR"
    assert all(connection.closed for connection in oracle_driver.connections)
    assert all(cursor.closed for cursor in oracle_driver.cursors)


def test_column_mismatch_and_quoted_alias_case(oracle_config, oracle_driver):
    oracle_driver.description = [("unrelated",)]
    result = executor(oracle_config, oracle_driver).execute(task())
    assert result["error_code"] == "COLUMN_MISMATCH"
    assert not oracle_driver.fetch_sizes
    oracle_driver.description = [("Booking_Id",)]
    assert executor(oracle_config, oracle_driver).execute(task())["error_code"] == "COLUMN_MISMATCH"


@pytest.mark.parametrize("value", [object(), b"blob", Decimal("NaN"), float("inf")])
def test_serialization_failure_releases_resources(oracle_config, oracle_driver, value):
    oracle_driver.rows = [(value,)]
    result = executor(oracle_config, oracle_driver).execute(task())
    assert result["error_code"] == "SERIALIZATION_ERROR"
    assert oracle_driver.cursors[0].closed and oracle_driver.connections[0].closed


@pytest.mark.parametrize("size", [0, True, 100001])
def test_bad_batch_size(oracle_config, oracle_driver, size):
    with pytest.raises(ValueError):
        executor(oracle_config, oracle_driver, size)


@pytest.mark.parametrize("kind,scale,success", [
    ("DB_TYPE_TIMESTAMP", 6, True), ("DB_TYPE_TIMESTAMP", 9, False),
    ("DB_TYPE_TIMESTAMP", None, False), ("DB_TYPE_TIMESTAMP_TZ", 6, False),
    ("DB_TYPE_TIMESTAMP_LTZ", 6, False), ("DB_TYPE_DATE", None, True),
])
def test_temporal_metadata_prevents_lossy_conversion(oracle_config, oracle_driver, kind, scale, success):
    import oracledb
    oracle_driver.description = [("BOOKING_ID", getattr(oracledb, kind), None, None, 0, scale, True)]
    oracle_driver.rows = [(datetime(2026, 12, 7, 1, 2, 3, 123456),)]
    result = executor(oracle_config, oracle_driver).execute(task())
    if success:
        assert result["status"] == "SUCCESS"
        assert decode_result(result)["rows"][0][0].microsecond == 123456
    else:
        assert result["error_code"] == "SERIALIZATION_ERROR"
        assert not oracle_driver.fetch_sizes
    assert oracle_driver.cursors[0].closed and oracle_driver.connections[0].closed
