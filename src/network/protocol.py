from uuid import uuid4

PROTOCOL_VERSION = "1.0"

VALID_SITES = {1, 2, 3}

REQUEST_TYPES = {"PING", "EXECUTE_SQL"}

RESPONSE_TYPES = {"PONG", "SQL_RESULT", "ERROR"}

REQUIRED_FIELDS = {
    "protocol_version",
    "request_id",
    "message_type",
    "sender_site",
    "target_site",
    "payload"
}


class ProtocolError(ValueError):
    pass


def validate_message(message):
    if not isinstance(message, dict):
        raise ProtocolError("Message must be a dictionary")

    missing = REQUIRED_FIELDS - message.keys()

    if missing:
        raise ProtocolError(f"Missing fields: {sorted(missing)}")

    if message["protocol_version"] != PROTOCOL_VERSION:
        raise ProtocolError("Unsupported protocol version")

    request_id = message["request_id"]

    if not isinstance(request_id, str) or not request_id.strip():
        raise ProtocolError("Invalid request ID")

    message_type = message["message_type"]

    if (
        not isinstance(message_type, str)
        or message_type not in REQUEST_TYPES | RESPONSE_TYPES
    ):
        raise ProtocolError("Unsupported message type")

    for field in ("sender_site", "target_site"):
        site = message[field]

        if type(site) is not int or site not in VALID_SITES:
            raise ProtocolError(f"Invalid {field}")

    if message["sender_site"] == message["target_site"]:
        raise ProtocolError("Sender and target must differ")

    if not isinstance(message["payload"], dict):
        raise ProtocolError("Payload must be a dictionary")

    return message


def validate_request(message, local_site=None):
    validate_message(message)

    if message["message_type"] not in REQUEST_TYPES:
        raise ProtocolError("Invalid request type")

    if local_site is not None:
        if message["target_site"] != local_site:
            raise ProtocolError("Request sent to wrong site")

    if message["message_type"] == "EXECUTE_SQL":
        task = message["payload"]

        required = {
            "task_id": str,
            "site_id": int,
            "sql": str,
            "parameters": dict,
            "fragments": list,
            "output_columns": list
        }

        for field, expected_type in required.items():
            if type(task.get(field)) is not expected_type:
                raise ProtocolError(f"Invalid task field: {field}")

        if task["site_id"] != message["target_site"]:
            raise ProtocolError("Task site does not match target")

        for field in ("task_id", "sql"):
            if not task[field].strip():
                raise ProtocolError(f"Empty task field: {field}")

        for field in ("fragments", "output_columns"):
            if not task[field] or not all(
                isinstance(item, str) and item.strip()
                for item in task[field]
            ):
                raise ProtocolError(f"Invalid task field: {field}")

    return message


def create_request(
    message_type,
    sender_site,
    target_site,
    payload=None
):
    message = {
        "protocol_version": PROTOCOL_VERSION,
        "request_id": uuid4().hex,
        "message_type": message_type,
        "sender_site": sender_site,
        "target_site": target_site,
        "payload": {} if payload is None else payload
    }

    return validate_request(message)


def validate_response(response, request):
    validate_request(request)
    validate_message(response)

    expected_type = {
        "PING": "PONG",
        "EXECUTE_SQL": "SQL_RESULT"
    }[request["message_type"]]

    if response["message_type"] not in {expected_type, "ERROR"}:
        raise ProtocolError("Unexpected response type")

    if response["request_id"] != request["request_id"]:
        raise ProtocolError("Request ID mismatch")

    if response["sender_site"] != request["target_site"]:
        raise ProtocolError("Invalid response sender")

    if response["target_site"] != request["sender_site"]:
        raise ProtocolError("Invalid response target")

    return response


def create_response(request, message_type, payload=None):
    validate_request(request)

    response = {
        "protocol_version": PROTOCOL_VERSION,
        "request_id": request["request_id"],
        "message_type": message_type,
        "sender_site": request["target_site"],
        "target_site": request["sender_site"],
        "payload": {} if payload is None else payload
    }

    return validate_response(response, request)


def create_error_response(request, error_code, error_message):
    return create_response(
        request,
        "ERROR",
        {
            "error_code": error_code,
            "error_message": error_message
        }
    )