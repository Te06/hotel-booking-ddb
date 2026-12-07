import socket
import struct

import pytest

from src.network.message_framing import (
    send_message,
    receive_message,
    recv_exact
)


def test_send_receive_message():
    message = {
        "protocol_version": "1.0",
        "request_id": "test-001",
        "message_type": "PING",
        "sender_site": 3,
        "target_site": 1,
        "payload": {}
    }

    sender, receiver = socket.socketpair()

    with sender, receiver:
        sender.settimeout(2)
        receiver.settimeout(2)

        sent = send_message(sender, message)
        received, size = receive_message(receiver)

        assert received == message
        assert sent == size


def test_unicode_message():
    sender, receiver = socket.socketpair()

    with sender, receiver:
        receiver.settimeout(2)

        message = {"text": "Cơ sở dữ liệu phân tán"}

        send_message(sender, message)
        received, _ = receive_message(receiver)

        assert received == message


def test_multiple_messages():
    sender, receiver = socket.socketpair()

    with sender, receiver:
        receiver.settimeout(2)

        send_message(sender, {"id": 1})
        send_message(sender, {"id": 2})

        assert receive_message(receiver)[0] == {"id": 1}
        assert receive_message(receiver)[0] == {"id": 2}


def test_invalid_message_size():
    sender, receiver = socket.socketpair()

    with sender, receiver:
        receiver.settimeout(2)

        sender.sendall(struct.pack("!I", 0))

        with pytest.raises(ValueError):
            receive_message(receiver)


def test_connection_closed():
    sender, receiver = socket.socketpair()

    sender.close()

    with receiver:
        receiver.settimeout(2)

        with pytest.raises(ConnectionError):
            recv_exact(receiver, 4)


def test_message_too_large():
    sender, receiver = socket.socketpair()

    with sender, receiver:
        with pytest.raises(ValueError):
            send_message(
                sender,
                {"data": "a" * 100},
                max_message_bytes=10
            )


def test_invalid_json():
    sender, receiver = socket.socketpair()

    with sender, receiver:
        receiver.settimeout(2)

        payload = b"invalid json"
        header = struct.pack("!I", len(payload))

        sender.sendall(header + payload)

        with pytest.raises(ValueError):
            receive_message(receiver)


@pytest.mark.parametrize("payload", [
    b'{"sender_site":2,"sender_site":3}',
    b'{"payload":{"x":1,"x":2}}',
    b'{"value":1e999}', b'{"value":-1e999}',
])
def test_ambiguous_or_nonfinite_json_rejected(payload):
    sender, receiver = socket.socketpair()
    with sender, receiver:
        receiver.settimeout(1)
        sender.sendall(struct.pack("!I", len(payload)) + payload)
        with pytest.raises(ValueError):
            receive_message(receiver)
