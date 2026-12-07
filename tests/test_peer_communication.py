from contextlib import ExitStack
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import socket
import struct
import subprocess
import sys
import threading
import time

import pytest

from src.network._transport import MeasuredSocket
from src.network.message_framing import receive_message, send_message
from src.network.peer_client import PeerClient, PeerCommunicationError
from src.network.peer_config import PeerConfig, load_config
from src.network.peer_server import PeerServer
from src.network.protocol import create_request, create_response


def settings(current=1):
    return {
        "protocol_version": "1.0", "current_site": current,
        "network": {"connection_timeout_seconds": 0.5,
                    "read_timeout_seconds": 0.3, "max_message_bytes": 4096},
        "sites": {str(i): {"name": str(i), "host": "127.0.0.1", "port": 9000 + i}
                  for i in (1, 2, 3)},
    }


@pytest.fixture
def peers():
    data = settings()
    with PeerServer(PeerConfig.from_dict(data), bind_address=("127.0.0.1", 0)) as server:
        data["sites"]["1"]["port"] = server.server_address[1]
        data["current_site"] = 3
        yield server, PeerClient(PeerConfig.from_dict(data))


def connect(server):
    sock = socket.create_connection(server.server_address, timeout=1)
    sock.settimeout(1)
    return sock


def wait_for(predicate):
    deadline = time.monotonic() + 2
    while not predicate():
        assert time.monotonic() < deadline, "Timed out waiting for server"
        time.sleep(0.005)


def assert_closed(sock):
    try:
        assert sock.recv(1) == b""
    except ConnectionResetError:
        pass


def wire_size(message):
    return 4 + len(json.dumps(message, ensure_ascii=False, allow_nan=False,
                              separators=(",", ":")).encode("utf-8"))


def test_ping_and_exact_metrics(peers):
    server, client = peers
    request = create_request("PING", 3, 1, {"text": "Xin chào"})
    result = client.request(request)
    assert result["response"] == create_response(request, "PONG")
    metrics = result["metrics"]
    assert metrics["network_bytes_sent"] == wire_size(request)
    assert metrics["network_bytes_received"] == wire_size(result["response"])
    assert metrics["total_network_bytes"] == wire_size(request) + wire_size(result["response"])
    assert metrics["execution_time_ms"] > 0
    wait_for(lambda: len(server.metrics) == 1)
    assert server.metrics[0]["network_bytes_sent"] == metrics["network_bytes_received"]
    assert server.metrics[0]["network_bytes_received"] == metrics["network_bytes_sent"]


def test_multiple_frames_on_one_connection(peers):
    server, _ = peers
    with connect(server) as sock:
        requests = [create_request("PING", 3, 1) for _ in range(4)]
        for request in requests:
            send_message(sock, request)
        for request in requests:
            assert receive_message(sock)[0] == create_response(request, "PONG")


def test_concurrent_requests(peers):
    _, client = peers
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: client.ping(1), range(24)))
    assert all(item["response"]["message_type"] == "PONG" for item in results)
    assert len({item["response"]["request_id"] for item in results}) == 24


@pytest.mark.parametrize("field,value", [
    ("sender_site", 99), ("sender_site", True), ("target_site", 2),
    ("target_site", 3), ("protocol_version", "2.0"),
    ("request_id", ""), ("request_id", None), ("message_type", "PONG"),
    ("message_type", []), ("payload", []),
])
def test_invalid_envelopes_close_without_crash(peers, field, value):
    server, client = peers
    request = create_request("PING", 3, 1)
    request[field] = value
    with connect(server) as sock:
        send_message(sock, request)
        assert_closed(sock)
    assert client.ping(1)["response"]["message_type"] == "PONG"


def test_missing_field(peers):
    server, client = peers
    request = create_request("PING", 3, 1)
    del request["request_id"]
    with connect(server) as sock:
        send_message(sock, request)
        assert_closed(sock)
    assert client.ping(1)["response"]["message_type"] == "PONG"


@pytest.mark.parametrize("packet", [
    struct.pack("!I", 0), struct.pack("!I", 4097),
    struct.pack("!I", 1) + b"{", struct.pack("!I", 1) + b"\xff",
    struct.pack("!I", 2) + b"[]",
    struct.pack("!I", 9) + b'{"x":NaN}',
])
def test_malformed_frames(peers, packet):
    server, client = peers
    with connect(server) as sock:
        sock.sendall(packet)
        assert_closed(sock)
    assert client.ping(1)["response"]["message_type"] == "PONG"


def test_fragmented_frame(peers):
    server, _ = peers
    request = create_request("PING", 3, 1)
    payload = json.dumps(request).encode()
    packet = struct.pack("!I", len(payload)) + payload
    with connect(server) as sock:
        for offset in range(0, len(packet), 3):
            sock.sendall(packet[offset:offset + 3])
        assert receive_message(sock)[0] == create_response(request, "PONG")


def test_unauthorized_peer():
    data = settings()
    data["sites"]["2"]["host"] = "127.0.0.2"
    data["sites"]["3"]["host"] = "127.0.0.3"
    with PeerServer(PeerConfig.from_dict(data), bind_address=("127.0.0.1", 0)) as server:
        with connect(server) as sock:
            assert_closed(sock)
        assert server.metrics == []


def test_sender_ip_must_match_claimed_site():
    data = settings()
    data["sites"]["3"]["host"] = "127.0.0.3"
    with PeerServer(PeerConfig.from_dict(data), bind_address=("127.0.0.1", 0)) as server:
        with connect(server) as sock:
            send_message(sock, create_request("PING", 3, 1))
            assert_closed(sock)
        with connect(server) as sock:
            send_message(sock, create_request("PING", 2, 1))
            assert receive_message(sock)[0]["message_type"] == "PONG"


def test_sql_not_implemented(peers):
    _, client = peers
    task = {"task_id": "t1", "site_id": 1, "sql": "SELECT id FROM BOOKING_1",
            "parameters": {}, "fragments": ["BOOKING_1"], "output_columns": ["id"]}
    response = client.request(create_request("EXECUTE_SQL", 3, 1, task))["response"]
    assert response["message_type"] == "ERROR"
    assert response["payload"]["error_code"] == "NOT_IMPLEMENTED"


def test_partial_disconnect_and_metrics(peers):
    server, client = peers
    with connect(server) as sock:
        sock.sendall(struct.pack("!I", 100) + b"abc")
    wait_for(lambda: bool(server.metrics))
    assert server.metrics[0]["network_bytes_received"] == 7
    assert server.metrics[0]["network_bytes_sent"] == 0
    assert client.ping(1)["response"]["message_type"] == "PONG"


def test_server_read_timeout(peers):
    server, client = peers
    with connect(server) as sock:
        sock.sendall(b"\x00")
        assert_closed(sock)
    wait_for(lambda: bool(server.metrics))
    assert server.metrics[0]["network_bytes_received"] == 1
    assert client.ping(1)["response"]["message_type"] == "PONG"


@contextmanager
def fake_peer(callback):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        listener.settimeout(2)
        data = settings(3)
        data["sites"]["1"]["port"] = listener.getsockname()[1]
        errors = []

        def run():
            try:
                with listener.accept()[0] as sock:
                    sock.settimeout(2)
                    callback(sock)
            except Exception as exc:
                errors.append(exc)

        thread = threading.Thread(target=run)
        thread.start()
        try:
            yield PeerClient(PeerConfig.from_dict(data))
        finally:
            thread.join(3)
            assert not thread.is_alive()
            assert not errors


def test_client_read_timeout():
    release = threading.Event()

    def stall(sock):
        receive_message(sock)
        release.wait(2)

    with fake_peer(stall) as client:
        try:
            with pytest.raises(PeerCommunicationError) as caught:
                client.ping(1)
            assert isinstance(caught.value.__cause__, TimeoutError)
            assert caught.value.metrics["network_bytes_sent"] > 4
            assert caught.value.metrics["network_bytes_received"] == 0
        finally:
            release.set()


def test_client_disconnect():
    def disconnect(sock):
        receive_message(sock)
        sock.sendall(b"\x00\x00")

    with fake_peer(disconnect) as client:
        with pytest.raises(PeerCommunicationError) as caught:
            client.ping(1)
        assert caught.value.metrics["network_bytes_received"] == 2


@pytest.mark.parametrize("field,value", [
    ("request_id", "wrong"), ("protocol_version", "2.0"),
    ("sender_site", 2), ("target_site", 2), ("message_type", "SQL_RESULT"),
])
def test_client_rejects_invalid_response(field, value):
    def reply(sock):
        request, _ = receive_message(sock)
        response = create_response(request, "PONG")
        response[field] = value
        send_message(sock, response)

    with fake_peer(reply) as client:
        with pytest.raises(PeerCommunicationError):
            client.ping(1)


def test_offline_peer():
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        data = settings(3)
        data["sites"]["1"]["port"] = reserved.getsockname()[1]
        with pytest.raises(PeerCommunicationError) as caught:
            PeerClient(PeerConfig.from_dict(data)).ping(1)
    assert caught.value.metrics["total_network_bytes"] == 0


def test_connect_timeout_and_source_binding(monkeypatch):
    calls = []

    class TimeoutSocket:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            calls.append("closed")

        def settimeout(self, value):
            calls.append(value)

        def bind(self, address):
            calls.append(address)

        def connect(self, address):
            calls.append(address)
            raise TimeoutError("simulated connect timeout")

    monkeypatch.setattr(socket, "socket", lambda *args: TimeoutSocket())
    with pytest.raises(PeerCommunicationError) as caught:
        PeerClient(PeerConfig.from_dict(settings(3))).ping(1)
    assert calls == [0.5, ("127.0.0.1", 0), ("127.0.0.1", 9001), "closed"]
    assert isinstance(caught.value.__cause__, TimeoutError)
    assert caught.value.metrics["total_network_bytes"] == 0


def test_graceful_shutdown_with_idle_connection():
    server = PeerServer(PeerConfig.from_dict(settings()), bind_address=("127.0.0.1", 0))
    server.start()
    with connect(server) as sock:
        wait_for(lambda: bool(server.connections))
        started = time.monotonic()
        server.close()
        assert time.monotonic() - started < 1
        assert not server.thread.is_alive()
        assert not server.connections
        assert server.socket.fileno() == -1
        assert_closed(sock)
    server.close()


def test_measured_partial_send_failure():
    class PartialSocket:
        calls = 0

        def send(self, packet):
            self.calls += 1
            if self.calls == 1:
                return 3
            raise ConnectionResetError("disconnected")

    measured = MeasuredSocket(PartialSocket())
    with pytest.raises(ConnectionResetError):
        measured.sendall(b"123456")
    assert measured.metrics()["network_bytes_sent"] == 3


@pytest.mark.parametrize("field,value", [
    ("connection_timeout_seconds", 0), ("read_timeout_seconds", -1),
    ("read_timeout_seconds", float("nan")), ("read_timeout_seconds", True),
    ("max_message_bytes", 0), ("max_message_bytes", True),
])
def test_invalid_network_config(field, value):
    data = settings()
    data["network"][field] = value
    with pytest.raises(ValueError):
        PeerConfig.from_dict(data)


def test_load_config_and_invalid_sites(tmp_path):
    path = tmp_path / "sites.json"
    path.write_text(json.dumps(settings(3)), encoding="utf-8-sig")
    assert load_config(path).current_site == 3
    for field, value in [("host", "example.com"), ("port", 0), ("name", "")]:
        data = settings()
        data["sites"]["1"][field] = value
        with pytest.raises(ValueError):
            PeerConfig.from_dict(data)


def test_client_rejects_spoofed_local_sender(peers):
    _, client = peers
    with pytest.raises(ValueError, match="local site"):
        client.request(create_request("PING", 2, 1))


def test_client_maximum_message_size(peers):
    _, client = peers
    request = create_request("PING", 3, 1, {"text": "x" * 5000})
    with pytest.raises(PeerCommunicationError) as caught:
        client.request(request)
    assert caught.value.metrics["total_network_bytes"] == 0


def test_all_six_directions_on_loopback():
    data = settings()
    with ExitStack() as stack:
        for site_id in (1, 2, 3):
            data["current_site"] = site_id
            server = stack.enter_context(PeerServer(
                PeerConfig.from_dict(data), bind_address=("127.0.0.1", 0)))
            data["sites"][str(site_id)]["port"] = server.server_address[1]
        for sender in (1, 2, 3):
            data["current_site"] = sender
            client = PeerClient(PeerConfig.from_dict(data))
            for target in (1, 2, 3):
                if target != sender:
                    response = client.ping(target)["response"]
                    assert response["sender_site"] == target
                    assert response["target_site"] == sender


def test_client_cli(peers, tmp_path):
    server, _ = peers
    data = settings(3)
    data["sites"]["1"]["port"] = server.server_address[1]
    path = tmp_path / "sites.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "src.network.peer_client", "--config", str(path),
         "--target", "1"], capture_output=True, text=True, timeout=5)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["response"]["message_type"] == "PONG"


def test_server_cli(tmp_path):
    # The CLI uses a real configured port selected dynamically by the OS.
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        port = reserved.getsockname()[1]
    data = settings()
    data["sites"]["1"]["port"] = port
    path = tmp_path / "sites.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    process = subprocess.Popen(
        [sys.executable, "-m", "src.network.peer_server", "--config", str(path)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        data["current_site"] = 3
        client = PeerClient(PeerConfig.from_dict(data))
        deadline = time.monotonic() + 5
        while True:
            try:
                assert client.ping(1)["response"]["message_type"] == "PONG"
                break
            except PeerCommunicationError:
                assert time.monotonic() < deadline
                time.sleep(0.02)
    finally:
        process.terminate()
        process.communicate(timeout=5)


def test_client_rejects_oversized_response():
    def reply(sock):
        receive_message(sock)
        sock.sendall(struct.pack("!I", 4097))

    with fake_peer(reply) as client:
        with pytest.raises(PeerCommunicationError) as caught:
            client.ping(1)
        assert caught.value.metrics["network_bytes_received"] == 4


def test_listener_cannot_be_bound_twice(peers):
    server, _ = peers
    with socket.socket() as competing:
        competing.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        with pytest.raises(OSError):
            competing.bind(server.server_address)
            competing.listen()


def test_connection_limit_and_recovery(peers):
    server, client = peers
    server.max_active_connections = 1
    with connect(server) as first:
        send_message(first, create_request("PING", 3, 1))
        assert receive_message(first)[0]["message_type"] == "PONG"
        with connect(server) as second:
            assert_closed(second)
    wait_for(lambda: not server.connections)
    assert client.ping(1)["response"]["message_type"] == "PONG"


@pytest.mark.parametrize("data", [[], None, 3, "bad"])
def test_config_requires_object(data):
    with pytest.raises(ValueError):
        PeerConfig.from_dict(data)


@pytest.mark.parametrize("section,value", [
    ("network", []), ("network", {}), ("sites", None),
    ("current_site", True), ("protocol_version", "2.0"),
])
def test_bad_config_sections(section, value):
    data = settings()
    data[section] = value
    with pytest.raises(ValueError):
        PeerConfig.from_dict(data)


@pytest.mark.parametrize("entry", [None, [], {}, {"host": "127.0.0.1"},
    {"host": True, "port": 9001, "name": "one"},
    {"host": "255.255.255.255", "port": 9001, "name": "one"}])
def test_bad_site_config(entry):
    data = settings()
    data["sites"]["1"] = entry
    with pytest.raises(ValueError):
        PeerConfig.from_dict(data)


def test_failed_client_cli_preserves_metrics(tmp_path):
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        data = settings(3)
        data["sites"]["1"]["port"] = reserved.getsockname()[1]
        path = tmp_path / "sites.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-m", "src.network.peer_client", "--config", str(path),
             "--target", "1"], capture_output=True, text=True, timeout=5)
    assert result.returncode == 1
    output = json.loads(result.stdout)
    assert output["status"] == "ERROR"
    assert output["metrics"]["total_network_bytes"] == 0
    assert output["metrics"]["execution_time_ms"] > 0


def test_client_binds_actual_source_address():
    observed = []

    def reply(sock):
        observed.append(sock.getpeername()[0])
        request, _ = receive_message(sock)
        send_message(sock, create_response(request, "PONG"))

    with fake_peer(reply) as client:
        data = settings(3)
        data["sites"]["1"]["port"] = client.config.sites[1].port
        data["sites"]["3"]["host"] = "127.0.0.3"
        assert PeerClient(PeerConfig.from_dict(data)).ping(1)["response"]["message_type"] == "PONG"
    assert observed == ["127.0.0.3"]
