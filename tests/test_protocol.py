import pytest

from src.network.protocol import (
    ProtocolError,
    create_request,
    create_response,
    create_error_response,
    validate_message,
    validate_request,
    validate_response
)


def test_create_ping_request():
    request = create_request("PING", 3, 1)

    assert request["protocol_version"] == "1.0"
    assert request["message_type"] == "PING"
    assert request["sender_site"] == 3
    assert request["target_site"] == 1
    assert request["request_id"]


def test_unique_request_ids():
    first = create_request("PING", 3, 1)
    second = create_request("PING", 3, 1)

    assert first["request_id"] != second["request_id"]


def test_create_pong_response():
    request = create_request("PING", 3, 1)
    response = create_response(request, "PONG")

    assert response["request_id"] == request["request_id"]
    assert response["sender_site"] == 1
    assert response["target_site"] == 3
    assert response["message_type"] == "PONG"


def test_invalid_site():
    with pytest.raises(ProtocolError):
        create_request("PING", 3, 99)


def test_invalid_message_type():
    with pytest.raises(ProtocolError):
        create_request("UNKNOWN", 3, 1)


def test_missing_field():
    request = create_request("PING", 3, 1)
    del request["request_id"]

    with pytest.raises(ProtocolError):
        validate_message(request)


def test_invalid_protocol_version():
    request = create_request("PING", 3, 1)
    request["protocol_version"] = "2.0"

    with pytest.raises(ProtocolError):
        validate_message(request)


def test_wrong_target_site():
    request = create_request("PING", 3, 1)

    with pytest.raises(ProtocolError):
        validate_request(request, local_site=2)


def test_response_request_id_mismatch():
    request = create_request("PING", 3, 1)
    response = create_response(request, "PONG")

    response["request_id"] = "wrong-id"

    with pytest.raises(ProtocolError):
        validate_response(response, request)


def test_error_response():
    request = create_request("PING", 3, 1)

    response = create_error_response(
        request,
        "TEST_ERROR",
        "Test error message"
    )

    assert response["message_type"] == "ERROR"
    assert response["payload"]["error_code"] == "TEST_ERROR"


def test_execute_sql_request():
    task = {
        "task_id": "task-001",
        "site_id": 1,
        "sql": "SELECT booking_id, adr FROM BOOKING_1",
        "parameters": {},
        "fragments": ["BOOKING_1"],
        "output_columns": ["booking_id", "adr"]
    }

    request = create_request(
        "EXECUTE_SQL", 3, 1, task
    )

    assert request["payload"] == task


def test_invalid_sql_task():
    with pytest.raises(ProtocolError):
        create_request("EXECUTE_SQL", 3, 1, {})


def test_task_site_mismatch():
    task = {
        "task_id": "task-001",
        "site_id": 2,
        "sql": "SELECT booking_id FROM BOOKING_2",
        "parameters": {},
        "fragments": ["BOOKING_2"],
        "output_columns": ["booking_id"]
    }

    with pytest.raises(ProtocolError):
        create_request("EXECUTE_SQL", 3, 1, task)


def test_unexpected_response_type():
    request = create_request("PING", 3, 1)

    with pytest.raises(ProtocolError):
        create_response(request, "SQL_RESULT")