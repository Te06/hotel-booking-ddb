"""Optional per-site Oracle settings; secrets are resolved only from named env vars."""

from dataclasses import dataclass, field
import json
import math
import os
from pathlib import Path
import re


class OracleConfigError(ValueError):
    pass


@dataclass(frozen=True)
class OracleConfig:
    site_id: int
    host: str
    port: int
    service_name: str
    username: str = field(repr=False)
    password: str = field(repr=False, compare=False)
    connection_timeout_seconds: float = 10
    call_timeout_ms: int = 120000

    def __post_init__(self):
        if type(self.site_id) is not int or self.site_id not in (1, 2, 3):
            raise OracleConfigError("Invalid Oracle site")
        if (not isinstance(self.host, str)
                or not re.fullmatch(r"[A-Za-z0-9_.:-]+", self.host)):
            raise OracleConfigError("Invalid Oracle host")
        if type(self.port) is not int or not 1 <= self.port <= 65535:
            raise OracleConfigError("Invalid Oracle listener port")
        if (not isinstance(self.service_name, str)
                or not re.fullmatch(r"[A-Za-z0-9_.-]+", self.service_name)):
            raise OracleConfigError("Invalid Oracle service name")
        if (not isinstance(self.username, str)
                or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_$#]{0,127}", self.username)
                or self.username.upper() in {"SYS", "SYSTEM"}):
            raise OracleConfigError("A non-administrative project username is required")
        if not isinstance(self.password, str) or not self.password:
            raise OracleConfigError("Oracle password environment variable is not set")
        if (type(self.connection_timeout_seconds) not in (int, float)
                or not 0 < self.connection_timeout_seconds <= 3600
                or not math.isfinite(self.connection_timeout_seconds)):
            raise OracleConfigError("Invalid Oracle connection timeout")
        if type(self.call_timeout_ms) is not int or not 1 <= self.call_timeout_ms <= 2147483647:
            raise OracleConfigError("Invalid Oracle call timeout")

    @classmethod
    def from_site_config(cls, data, *, environ=None):
        env = os.environ if environ is None else environ
        try:
            if not isinstance(data, dict):
                raise OracleConfigError("Site configuration must be an object")
            site_id = data["current_site"]
            if type(site_id) is not int or site_id not in (1, 2, 3):
                raise OracleConfigError("Invalid Oracle site")
            settings = data["sites"][str(site_id)]["oracle"]
            if not isinstance(settings, dict) or "password" in settings:
                raise OracleConfigError("Oracle passwords must use environment variables")
            allowed = {"host", "port", "service_name", "username", "username_env",
                       "password_env", "connection_timeout_seconds", "call_timeout_ms"}
            if settings.keys() - allowed:
                raise OracleConfigError("Unknown Oracle configuration field")
            def resolve_env(key):
                name = settings[key]
                if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
                    raise OracleConfigError("Invalid Oracle environment variable name")
                return env.get(name, "")

            username = settings.get("username")
            if username and "username_env" in settings:
                raise OracleConfigError("Configure username or username_env, not both")
            if not username:
                username = resolve_env("username_env")
            return cls(
                site_id, settings["host"], settings["port"], settings["service_name"],
                username, resolve_env("password_env"),
                settings.get("connection_timeout_seconds", 10),
                settings.get("call_timeout_ms", 120000),
            )
        except (KeyError, TypeError, AttributeError):
            raise OracleConfigError("Oracle settings for the current site are incomplete") from None


def load_oracle_config(path="config/sites.local.json", *, environ=None):
    try:
        with Path(path).open(encoding="utf-8-sig") as stream:
            data = json.load(stream)
    except (OSError, ValueError):
        raise OracleConfigError("Cannot read Oracle site configuration") from None
    return OracleConfig.from_site_config(data, environ=environ)
