"""Validated site configuration; IP addresses are literal IPv4 addresses."""

from dataclasses import dataclass
from ipaddress import IPv4Address
import json
import math
from pathlib import Path

from src.network.protocol import PROTOCOL_VERSION, VALID_SITES


@dataclass(frozen=True)
class Site:
    name: str
    host: str
    port: int


@dataclass(frozen=True)
class PeerConfig:
    current_site: int
    sites: dict[int, Site]
    connection_timeout_seconds: float
    read_timeout_seconds: float
    max_message_bytes: int

    @property
    def local(self):
        return self.sites[self.current_site]

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValueError("Configuration must be a JSON object")
        if data.get("protocol_version") != PROTOCOL_VERSION:
            raise ValueError("Unsupported configured protocol version")
        current = data.get("current_site")
        if type(current) is not int or current not in VALID_SITES:
            raise ValueError("Invalid current_site")
        entries = data.get("sites")
        if not isinstance(entries, dict) or set(entries) != {"1", "2", "3"}:
            raise ValueError("Configure exactly sites 1, 2 and 3")
        sites = {}
        for key, entry in entries.items():
            if not isinstance(entry, dict) or not {"host", "port", "name"} <= entry.keys():
                raise ValueError(f"Invalid site configuration: {key}")
            if not isinstance(entry["host"], str):
                raise ValueError("Site host must be an IPv4 string")
            host = str(IPv4Address(entry["host"]))
            if host in {"0.0.0.0", "255.255.255.255"} or IPv4Address(host).is_multicast:
                raise ValueError("Site host must be a unicast IPv4 address")
            port = entry["port"]
            if type(port) is not int or not 1 <= port <= 65535:
                raise ValueError("Site port must be between 1 and 65535")
            name = entry["name"]
            if not isinstance(name, str) or not name.strip():
                raise ValueError("Site name must be nonempty")
            sites[int(key)] = Site(name, host, port)
        network = data.get("network")
        if not isinstance(network, dict) or not {
            "connection_timeout_seconds", "read_timeout_seconds", "max_message_bytes"
        } <= network.keys():
            raise ValueError("Invalid network configuration")
        timeouts = []
        for field in ("connection_timeout_seconds", "read_timeout_seconds"):
            value = network[field]
            if (type(value) not in (int, float)
                    or not math.isfinite(value) or value <= 0):
                raise ValueError(f"Invalid {field}")
            timeouts.append(value)
        limit = network["max_message_bytes"]
        if type(limit) is not int or not 1 <= limit <= 0xFFFFFFFF:
            raise ValueError("Invalid max_message_bytes")
        return cls(current, sites, *timeouts, limit)


def load_config(path="config/sites.local.json"):
    with Path(path).open(encoding="utf-8-sig") as stream:
        return PeerConfig.from_dict(json.load(stream))
