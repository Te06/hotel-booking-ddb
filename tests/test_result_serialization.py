from datetime import date, datetime, timezone, timedelta
from decimal import Decimal
import json
import socket

import pytest

from src.execution.result_serialization import (
    SerializationError, encode_result, decode_result, encode_value, decode_value,
)
from src.network.message_framing import send_message, receive_message
from src.network.protocol import create_request, create_response, validate_response


def result(rows):
    return {"task_id": "t1", "site_id": 3, "status": "SUCCESS", "columns": ["value"],
            "rows": rows, "row_count": len(rows), "execution_time_ms": 1.25}


@pytest.mark.parametrize("value", [
    None, 0, 10**80, -3, True, 1.25, -0.0, "Khách sạn", "DROP; -- literal",
    Decimal("123456789012345678901234567890.12345678"), Decimal("1.2300"), Decimal("-0.00"),
    date(2026, 12, 7), datetime(2026, 12, 7, 11, 22, 33, 123456),
    datetime(2026, 12, 7, 11, 22, 33, 123456, tzinfo=timezone(timedelta(hours=7))),
])
def test_lossless_value_roundtrip(value):
    encoded = encode_value(value)
    restored = decode_value(json.loads(json.dumps(encoded, ensure_ascii=False, allow_nan=False)))
    assert type(restored) is type(value)
    assert restored == value
    if isinstance(value, Decimal):
        assert restored.as_tuple() == value.as_tuple()


@pytest.mark.parametrize("value", [float("nan"), float("inf"), Decimal("NaN"), Decimal("Infinity"),
    b"bytes", object(), {"*type*": "decimal", "value": "1"}, {1: "bad"}, "\ud800"])
def test_unsupported_value_rejected(value):
    with pytest.raises(SerializationError):
        encode_value(value)


@pytest.mark.parametrize("value", [
    {"*type*": "unknown/v1", "value": "1"},
    {"*type*": "decimal", "value": "NaN"},
    {"*type*": "date", "value": "2026-99-01"},
    {"*type*": "datetime", "value": "bad"},
    {"*type*": "decimal", "value": 1},
    {"*type*": "decimal", "value": "1", "extra": 1},
    {"*type*": None}, {"*type*": []}, float("nan"),
])
def test_malformed_wire_value_rejected(value):
    with pytest.raises(SerializationError):
        decode_value(value)


def test_result_over_existing_protocol_and_framing():
    original = result([[Decimal("10000000000000000.00000000000001")], [None], [Decimal("1.2300")]])
    request = create_request("EXECUTE_SQL", 1, 3, {
        "task_id": "t1", "site_id": 3, "sql": "SELECT adr FROM BOOKING_3B",
        "parameters": {}, "fragments": ["BOOKING_3B"], "output_columns": ["adr"],
    })
    response = create_response(request, "SQL_RESULT", encode_result(original))
    left, right = socket.socketpair()
    with left, right:
        right.settimeout(1)
        sent = send_message(left, response)
        received, size = receive_message(right)
    assert sent == size
    validate_response(received, request)
    assert decode_result(received["payload"]) == original


def test_empty_and_error_results_roundtrip():
    assert decode_result(encode_result(result([]))) == result([])
    failed = {"task_id": "t1", "site_id": 3, "status": "ERROR",
              "error_code": "DB_EXECUTION_ERROR", "error_message": "Oracle query execution failed"}
    assert decode_result(encode_result(failed)) == {**failed, "error_code": "SQL_EXECUTION_ERROR"}


@pytest.mark.parametrize("change", [
    {"row_count": 2}, {"rows": [[1, 2]]}, {"execution_time_ms": -1},
    {"execution_time_ms": float("inf")}, {"columns": []}, {"site_id": True}, {"status": "UNKNOWN"},
])
def test_bad_result_envelope(change):
    data = result([[1]])
    data.update(change)
    with pytest.raises(SerializationError):
        encode_result(data)
