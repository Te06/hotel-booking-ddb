"""Candidate lossless scalar codec. Requires team agreement before N5 wire use.

The task-result envelope is unchanged. Only Decimal/date/datetime cells use
versioned JSON objects; ordinary scalar cells keep their JSON representations.
"""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import math
import re


_DECIMAL_TEXT = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
_DATE_TEXT = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_DATETIME_TEXT = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?"
    r"(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9]"
    r"(?::[0-5][0-9](?:\.[0-9]{1,6})?)?)?"
)


class SerializationError(ValueError):
    pass


def encode_value(value):
    if value is None or type(value) in (int, bool):
        return value
    if type(value) is str:
        try:
            value.encode("utf-8")
        except UnicodeError:
            raise SerializationError("Invalid Unicode result value") from None
        return value
    if type(value) is float and math.isfinite(value):
        return value
    if isinstance(value, Decimal) and value.is_finite():
        return {"$ddb_type": "decimal/v1", "value": str(value)}
    if type(value) is datetime:
        return {"$ddb_type": "datetime/v1", "value": value.isoformat(timespec="microseconds")}
    if type(value) is date:
        return {"$ddb_type": "date/v1", "value": value.isoformat()}
    raise SerializationError("Unsupported or nonfinite Oracle result value")


def decode_value(value):
    if not isinstance(value, dict):
        if value is None or type(value) in (str, int, bool):
            return encode_value(value)
        if type(value) is float and math.isfinite(value):
            return value
        raise SerializationError("Invalid wire result value")
    if set(value) != {"$ddb_type", "value"} or not isinstance(value["value"], str):
        raise SerializationError("Invalid typed result value")
    kind, text = value["$ddb_type"], value["value"]
    try:
        if kind == "decimal/v1" and _DECIMAL_TEXT.fullmatch(text):
            result = Decimal(text)
            if result.is_finite():
                return result
        elif kind == "datetime/v1" and _DATETIME_TEXT.fullmatch(text):
            return datetime.fromisoformat(text)
        elif kind == "date/v1" and _DATE_TEXT.fullmatch(text):
            return date.fromisoformat(text)
    except (ValueError, InvalidOperation, OverflowError):
        pass
    raise SerializationError("Invalid typed result value")


def _validate_result(result):
    if (not isinstance(result, dict) or not isinstance(result.get("task_id"), str)
            or not result["task_id"].strip()
            or type(result.get("site_id")) is not int or result["site_id"] not in (1, 2, 3)):
        raise SerializationError("Invalid task result identity")
    if result.get("status") == "ERROR":
        if any(not isinstance(result.get(key), str) or not result[key].strip()
               for key in ("error_code", "error_message")):
            raise SerializationError("Invalid failed task result")
        return
    columns = result.get("columns")
    rows = result.get("rows")
    elapsed = result.get("execution_time_ms")
    if (result.get("status") != "SUCCESS"
            or not isinstance(columns, list) or not columns
            or any(not isinstance(column, str) or not column.strip() for column in columns)
            or not isinstance(rows, list)
            or type(result.get("row_count")) is not int or result["row_count"] != len(rows)
            or type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0
            or any(not isinstance(row, (list, tuple)) or len(row) != len(columns) for row in rows)):
        raise SerializationError("Invalid successful task result")


def _convert_result(result, converter):
    _validate_result(result)
    if result["status"] == "ERROR":
        return {key: result[key] for key in ("task_id", "site_id", "status", "error_code", "error_message")}
    return {
        "task_id": result["task_id"], "site_id": result["site_id"], "status": "SUCCESS",
        "columns": result["columns"].copy(),
        "rows": [[converter(value) for value in row] for row in result["rows"]],
        "row_count": result["row_count"], "execution_time_ms": result["execution_time_ms"],
    }


def encode_result(result):
    return _convert_result(result, encode_value)


def decode_result(result):
    return _convert_result(result, decode_value)
