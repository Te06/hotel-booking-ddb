"""Concurrent private-network peer server. No SQL is executed."""

import argparse
from collections import deque
import socket
import socketserver
import threading

from src.network._transport import MeasuredSocket
from src.network.message_framing import receive_message, send_message
from src.network.peer_config import load_config
from src.network.protocol import (
    create_error_response, create_response, validate_request,
)


class _Handler(socketserver.BaseRequestHandler):
    def handle(self):
        server = self.server
        sock = self.request
        sock.settimeout(server.config.read_timeout_seconds)
        while not server.stopping.is_set():
            measured = MeasuredSocket(sock)
            record = {"status": "ERROR", "peer_ip": self.client_address[0]}
            try:
                request, _ = receive_message(measured, server.config.max_message_bytes)
                validate_request(request, local_site=server.config.current_site)
                if server.config.sites[request["sender_site"]].host != self.client_address[0]:
                    raise ValueError("Sender site does not match peer IP")
                record["request_id"] = request["request_id"]
                if request["message_type"] == "PING":
                    response = create_response(request, "PONG")
                elif server.execution_handler is not None:
                    response = create_response(request, "SQL_RESULT", server.execution_handler(request["payload"]))
                else:
                    response = create_error_response(
                        request, "NOT_IMPLEMENTED", "Remote SQL execution is not implemented"
                    )
                try:
                    send_message(measured, response, server.config.max_message_bytes)
                except ValueError:
                    response = create_error_response(request, "SERIALIZATION_ERROR", "Response cannot be encoded within the configured limit")
                    send_message(measured, response, server.config.max_message_bytes)
                record["status"] = response["message_type"]
            except (OSError, ValueError, ConnectionError, RecursionError) as exc:
                record["error"] = str(exc)
                return
            finally:
                # Ignore an ordinary EOF between requests; keep partial failures.
                if measured.sent or measured.received or "request_id" in record:
                    record.update(measured.metrics())
                    with server.lock:
                        server.history.append(record)


class PeerServer(socketserver.ThreadingTCPServer):
    # Windows SO_REUSEADDR permits a second listener to hijack the same port.
    allow_reuse_address = not hasattr(socket, "SO_EXCLUSIVEADDRUSE")
    request_queue_size = 128
    max_active_connections = 64
    daemon_threads = False
    block_on_close = True

    def __init__(self, config, *, bind_address=None, execution_handler=None):
        self.execution_handler = execution_handler
        self.config = config
        self.lock = threading.Lock()
        self.history = deque(maxlen=1000)
        self.connections = set()
        self.stopping = threading.Event()
        self.thread = None
        # Optional address allows ephemeral ports in isolated integration tests.
        super().__init__(bind_address or (config.local.host, config.local.port), _Handler)

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    @property
    def metrics(self):
        """Recent per-request server observations; do not add to client totals."""
        with self.lock:
            return [dict(item) for item in self.history]

    def verify_request(self, request, client_address):
        return client_address[0] in {
            site.host for site_id, site in self.config.sites.items()
            if site_id != self.config.current_site
        }

    def process_request(self, request, client_address):
        with self.lock:
            reject = (self.stopping.is_set()
                      or len(self.connections) >= self.max_active_connections)
            if not reject:
                self.connections.add(request)
        if reject:
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            with self.lock:
                self.connections.discard(request)
            raise

    def shutdown_request(self, request):
        super().shutdown_request(request)
        with self.lock:
            self.connections.discard(request)

    def start(self):
        if self.thread is not None or self.stopping.is_set():
            raise RuntimeError("Server can only be started once")
        self.thread = threading.Thread(
            target=self.serve_forever, kwargs={"poll_interval": 0.05},
            name=f"peer-site-{self.config.current_site}",
        )
        self.thread.start()
        return self

    def close(self):
        self.stopping.set()
        if self.thread is not None:
            self.shutdown()
            self.thread.join()
        with self.lock:
            connections = list(self.connections)
        for sock in connections:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        self.server_close()

    def __enter__(self):
        return self.start()

    def __exit__(self, *args):
        self.close()


def main():
    parser = argparse.ArgumentParser(description="Run the peer TCP server")
    parser.add_argument("--config", default="config/sites.local.json")
    parser.add_argument("--oracle", action="store_true", help="Explicitly enable local Oracle execution")
    args = parser.parse_args()
    try:
        config = load_config(args.config)
        handler = None
        if args.oracle:
            from src.execution.distributed import SQLHandler
            from src.execution.local_executor import LocalQueryExecutor
            from src.db_connector.oracle_config import load_oracle_config
            from src.db_connector.oracle_connector import OracleConnector
            handler = SQLHandler(LocalQueryExecutor(OracleConnector(load_oracle_config(args.config))), config.current_site)
        with PeerServer(config, execution_handler=handler) as server:
            print(f"Site {server.config.current_site} listening on {server.server_address}", flush=True)
            try:
                server.stopping.wait()
            except KeyboardInterrupt:
                pass
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"Peer server failed: {exc}\n")


if __name__ == "__main__":
    main()
