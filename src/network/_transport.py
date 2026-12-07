"""Count bytes actually accepted by or read from the application socket."""

from time import perf_counter


class MeasuredSocket:
    def __init__(self, sock):
        self.sock = sock
        self.sent = 0
        self.received = 0
        self.started = perf_counter()

    def sendall(self, packet):
        remaining = memoryview(packet)
        while remaining:
            count = self.sock.send(remaining)
            if count == 0:
                raise ConnectionError("Connection closed while sending")
            self.sent += count
            remaining = remaining[count:]

    def recv(self, size):
        chunk = self.sock.recv(size)
        self.received += len(chunk)
        return chunk

    def metrics(self):
        return {
            "network_bytes_sent": self.sent,
            "network_bytes_received": self.received,
            "total_network_bytes": self.sent + self.received,
            "execution_time_ms": (perf_counter() - self.started) * 1000,
        }
