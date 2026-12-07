"""One connection per request, with coordinator-perspective metrics."""

import argparse
import json
import socket

from src.network._transport import MeasuredSocket
from src.network.message_framing import receive_message, send_message
from src.network.peer_config import load_config
from src.network.protocol import create_request, validate_request, validate_response


class PeerCommunicationError(ConnectionError):
    def __init__(self, message, metrics):
        super().__init__(message)
        self.metrics = metrics


class PeerClient:
    def __init__(self, config):
        self.config = config

    def request(self, request):
        validate_request(request)
        if request["sender_site"] != self.config.current_site:
            raise ValueError("Request sender must be the configured local site")
        peer = self.config.sites[request["target_site"]]
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            measured = MeasuredSocket(sock)
            try:
                sock.settimeout(self.config.connection_timeout_seconds)
                sock.bind((self.config.local.host, 0))
                sock.connect((peer.host, peer.port))
                sock.settimeout(self.config.read_timeout_seconds)
                send_message(measured, request, self.config.max_message_bytes)
                response, _ = receive_message(measured, self.config.max_message_bytes)
                validate_response(response, request)
                return {"response": response, "metrics": measured.metrics()}
            except (OSError, ValueError, ConnectionError, RecursionError) as exc:
                raise PeerCommunicationError(str(exc), measured.metrics()) from exc

    def ping(self, target_site):
        return self.request(create_request("PING", self.config.current_site, target_site))


def main():
    parser = argparse.ArgumentParser(description="Send a peer PING")
    parser.add_argument("--config", default="config/sites.local.json")
    parser.add_argument("--target", type=int, choices=(1, 2, 3), required=True)
    args = parser.parse_args()
    try:
        result = PeerClient(load_config(args.config)).ping(args.target)
    except PeerCommunicationError as exc:
        print(json.dumps({"status": "ERROR", "error": str(exc),
                          "metrics": exc.metrics}, ensure_ascii=False, indent=2))
        return 1
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"Peer request failed: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result["response"]["message_type"] == "ERROR" else 0


if __name__ == "__main__":
    raise SystemExit(main())
