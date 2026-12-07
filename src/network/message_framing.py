import json
import math
import struct

HEADER_SIZE = 4
DEFAULT_MAX_MESSAGE_BYTES = 64 * 1024 * 1024


def recv_exact(sock, size):
    data = bytearray()

    while len(data) < size:
        chunk = sock.recv(size - len(data))

        if not chunk:
            raise ConnectionError(
                "Connection closed unexpectedly"
            )

        data.extend(chunk)

    return bytes(data)


def send_message(
    sock,
    message,
    max_message_bytes=DEFAULT_MAX_MESSAGE_BYTES
):
    if not isinstance(message, dict):
        raise ValueError("Message must be a JSON object")

    payload = json.dumps(
        message,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":")
    ).encode("utf-8")

    if len(payload) > max_message_bytes:
        raise ValueError("Message exceeds maximum size")

    header = struct.pack("!I", len(payload))
    packet = header + payload

    sock.sendall(packet)

    return len(packet)


def _reject_constant(value):
    raise ValueError(f"Invalid JSON constant: {value}")


def _finite_float(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("JSON number exceeds finite float range")
    return result


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON field: {key}")
        result[key] = value
    return result


def receive_message(
    sock,
    max_message_bytes=DEFAULT_MAX_MESSAGE_BYTES
):
    header = recv_exact(sock, HEADER_SIZE)
    payload_size = struct.unpack("!I", header)[0]

    if not 0 < payload_size <= max_message_bytes:
        raise ValueError("Invalid message size")

    payload = recv_exact(sock, payload_size)

    message = json.loads(
        payload.decode("utf-8"),
        parse_constant=_reject_constant,
        parse_float=_finite_float,
        object_pairs_hook=_unique_object
    )

    if not isinstance(message, dict):
        raise ValueError("Message must be a JSON object")

    return message, HEADER_SIZE + payload_size
