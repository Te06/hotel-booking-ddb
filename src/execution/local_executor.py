"""Execute one validated local task; no planning, remote dispatch or aggregation."""

from time import perf_counter
from datetime import datetime

import oracledb

from src.db_connector.oracle_config import load_oracle_config
from src.db_connector.oracle_connector import (
    OracleConnector, OracleError, closing_resource, database_error,
)
from src.execution.result_serialization import SerializationError, encode_result
from src.execution.sql_safety import TaskValidationError, validate_local_task


_SUPPORTED_ORACLE_TYPES = {
    oracledb.DB_TYPE_NUMBER, oracledb.DB_TYPE_BINARY_FLOAT, oracledb.DB_TYPE_BINARY_DOUBLE,
    oracledb.DB_TYPE_VARCHAR, oracledb.DB_TYPE_NVARCHAR, oracledb.DB_TYPE_CHAR,
    oracledb.DB_TYPE_NCHAR, oracledb.DB_TYPE_DATE, oracledb.DB_TYPE_TIMESTAMP,
}


class LocalQueryExecutor:
    def __init__(self, connector, *, batch_size=1000):
        if type(batch_size) is not int or not 1 <= batch_size <= 100000:
            raise ValueError("Invalid fetch batch size")
        self.connector = connector
        self.batch_size = batch_size

    def execute(self, task):
        # Without an identity, no contract-compatible correlated result can be made.
        if (not isinstance(task, dict) or not isinstance(task.get("task_id"), str)
                or not task["task_id"].strip()):
            raise TaskValidationError("INVALID_TASK", "A task ID is required")
        site_id = self.connector.config.site_id
        started = perf_counter()
        try:
            validated = validate_local_task(task, site_id, self.connector.config.username)
            clean = validated.task
            with self.connector.connection() as connection:
                with closing_resource(connection.cursor()) as cursor:
                    cursor.arraysize = self.batch_size
                    # This is the first statement on a fresh connection, never on
                    # an existing caller transaction. No commits or DDL are issued.
                    cursor.execute("SET TRANSACTION READ ONLY")
                    timestamp_binds = {name: (oracledb.DB_TYPE_TIMESTAMP_TZ if value.utcoffset() is not None else oracledb.DB_TYPE_TIMESTAMP)
                                       for name, value in clean["parameters"].items() if isinstance(value, datetime)}
                    if timestamp_binds:
                        cursor.setinputsizes(**timestamp_binds)
                    cursor.execute(validated.sql, clean["parameters"], fetch_decimals=True)
                    description = cursor.description
                    if not description:
                        raise SerializationError("Missing result column metadata")
                    for column in description:
                        kind = column[1] if len(column) > 1 else None
                        if len(column) > 1 and kind not in _SUPPORTED_ORACLE_TYPES:
                            raise SerializationError("Unsupported Oracle result column type")
                        # TZ/LTZ types are outside the allowlist above. Plain
                        # timestamps must not lose nanoseconds in Python datetime.
                        if kind == oracledb.DB_TYPE_TIMESTAMP:
                            digits = column[4:6]
                            if len(digits) != 2 or any(type(value) is not int or not 0 <= value <= 6 for value in digits):
                                raise SerializationError("Timestamp precision is not supported losslessly")
                    actual = [column[0] for column in description]
                    expected = clean["output_columns"]
                    if len(actual) != len(expected) or any(
                        observed != wanted and not (
                            observed == observed.upper() and observed.casefold() == wanted.casefold()
                        ) for observed, wanted in zip(actual, expected)
                    ):
                        raise TaskValidationError("COLUMN_MISMATCH", "Result columns do not match task output columns")
                    rows = []
                    while True:
                        batch = cursor.fetchmany(self.batch_size)
                        if not batch:
                            break
                        rows.extend(batch)
                    result = {
                        "task_id": clean["task_id"], "site_id": site_id, "status": "SUCCESS",
                        "columns": expected.copy(), "rows": [list(row) for row in rows], "row_count": len(rows),
                        "execution_time_ms": 0,
                    }
                    encode_result(result) # Validate supported values without changing native results.
            result["execution_time_ms"] = (perf_counter() - started) * 1000
            return result
        except (TaskValidationError, OracleError) as exc:
            return _failure(task["task_id"], site_id, exc.error_code, exc.error_message)
        except SerializationError:
            return _failure(task["task_id"], site_id, "SERIALIZATION_ERROR", "Oracle result cannot be serialized losslessly")
        except Exception as exc:
            safe = database_error(exc)
            return _failure(task["task_id"], site_id, safe.error_code, safe.error_message)


def _failure(task_id, site_id, code, message):
    return {"task_id": task_id, "site_id": site_id, "status": "ERROR",
            "error_code": code, "error_message": message}


def execute_local_task(task, config_path="config/sites.local.json"):
    """Configuration-loading entry point; failures never become empty success."""
    config = load_oracle_config(config_path)
    return LocalQueryExecutor(OracleConnector(config)).execute(task)
