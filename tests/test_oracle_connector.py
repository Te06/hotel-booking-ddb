from dataclasses import replace
import json
import subprocess
import sys

import pytest

from src.db_connector.oracle_config import OracleConfig, OracleConfigError, load_oracle_config
from src.db_connector.oracle_connector import OracleConnector, OracleError


def site_settings():
    return {"current_site": 3, "sites": {"3": {"oracle": {
        "host": "localhost", "port": 1521, "service_name": "xepdb1",
        "username_env": "DDB_TEST_USER", "password_env": "DDB_TEST_PASSWORD",
        "connection_timeout_seconds": 5, "call_timeout_ms": 5000,
    }}}}


def test_site_config_and_network_compatibility():
    from src.network.peer_config import PeerConfig
    from pathlib import Path
    data = json.loads(Path("config/sites.example.json").read_text())
    data["current_site"] = 3
    before = PeerConfig.from_dict(data)
    data["sites"]["3"]["oracle"] = site_settings()["sites"]["3"]["oracle"]
    config = OracleConfig.from_site_config(data, environ={"DDB_TEST_USER": "HOTEL_APP", "DDB_TEST_PASSWORD": "test"})
    assert config.site_id == 3
    assert config.username == "HOTEL_APP"
    assert config.password == "test"
    assert PeerConfig.from_dict(data) == before


def test_load_oracle_config_and_repr(tmp_path):
    path = tmp_path / "sites.local.json"
    path.write_text(json.dumps(site_settings()), encoding="utf-8-sig")
    config = load_oracle_config(path, environ={"DDB_TEST_USER": "HOTEL_APP", "DDB_TEST_PASSWORD": "secret-sentinel"})
    assert config.connection_timeout_seconds == 5
    assert config.call_timeout_ms == 5000
    assert "secret-sentinel" not in repr(config)
    assert "HOTEL_APP" not in repr(config)


@pytest.mark.parametrize("field,value", [
    ("site_id", True), ("site_id", 4), ("host", ""), ("host", "bad/(host)"),
    ("port", True), ("port", 0), ("port", 65536), ("service_name", ""),
    ("service_name", "xepdb1?password=bad"), ("username", "SYS"), ("username", "system"),
    ("username", "SYS AS SYSDBA"), ("username", ""), ("password", ""),
    ("connection_timeout_seconds", 0), ("connection_timeout_seconds", float("inf")),
    ("connection_timeout_seconds", True), ("call_timeout_ms", 0), ("call_timeout_ms", 1.5),
])
def test_invalid_oracle_config(oracle_config, field, value):
    with pytest.raises(OracleConfigError) as caught:
        replace(oracle_config, **{field: value})
    assert "sentinel-test-password" not in str(caught.value)


@pytest.mark.parametrize("data", [None, [], {}, {"current_site": True}, {"current_site": 3, "sites": {}}])
def test_missing_config(data):
    with pytest.raises(OracleConfigError):
        OracleConfig.from_site_config(data, environ={})


@pytest.mark.parametrize("change", [
    {"password": "never-print-this"}, {"password_env": "BAD NAME"},
    {"username_env": "BAD NAME"}, {"username": "HOTEL_APP"}, {"unexpected": "bad"},
])
def test_bad_config_fields(change):
    data = site_settings()
    data["sites"]["3"]["oracle"].update(change)
    with pytest.raises(OracleConfigError) as caught:
        OracleConfig.from_site_config(data, environ={"DDB_TEST_USER": "HOTEL_APP", "DDB_TEST_PASSWORD": "secret-sentinel"})
    assert "never-print-this" not in str(caught.value)
    assert "secret-sentinel" not in str(caught.value)


def test_explicit_username_and_site_specific_environment():
    data = site_settings()
    settings = data["sites"]["3"]["oracle"]
    del settings["username_env"]
    settings["username"] = "HOTEL_APP"
    config = OracleConfig.from_site_config(data, environ={"DDB_TEST_PASSWORD": "test"})
    assert config.username == "HOTEL_APP"
    with pytest.raises(OracleConfigError):
        OracleConfig.from_site_config(data, environ={"UNRELATED_PASSWORD": "must-not-use"})


def test_missing_file_and_malformed_json(tmp_path):
    with pytest.raises(OracleConfigError):
        load_oracle_config(tmp_path / "missing.json")
    path = tmp_path / "bad.json"
    path.write_text('{"password":"secret-sentinel",', encoding="utf-8")
    with pytest.raises(OracleConfigError) as caught:
        load_oracle_config(path)
    assert "secret-sentinel" not in str(caught.value)


def test_health_check_and_connection_parameters(oracle_config, oracle_driver):
    connector = OracleConnector(oracle_config, driver=oracle_driver)
    assert connector.health_check() is True
    call = oracle_driver.connect_calls[0]
    assert call["user"] == oracle_config.username
    assert call["password"] == oracle_config.password
    params = call["params"]
    assert params.host == "localhost" and params.port == 1521
    assert params.service_name == "xepdb1" and params.tcp_connect_timeout == 10
    assert params.retry_count == 0
    assert "SERVICE_NAME=xepdb1" in params.get_connect_string()
    assert oracle_driver.connections[0].autocommit is False
    assert oracle_driver.connections[0].call_timeout == 120000
    assert oracle_driver.connections[0].closed and oracle_driver.cursors[0].closed
    assert oracle_driver.executions == [("SELECT 1 FROM dual", None, {})]


@pytest.mark.parametrize("code,full,expected", [
    (1017, "ORA-01017", "DB_AUTHENTICATION_ERROR"),
    (28000, "ORA-28000", "DB_AUTHENTICATION_ERROR"),
    (12514, "ORA-12514", "DB_SERVICE_ERROR"),
    (0, "DPY-6001", "DB_SERVICE_ERROR"),
    (0, "DPY-6005", "DB_CONNECTION_ERROR"),
    (1013, "ORA-01013", "DB_TIMEOUT"),
])
def test_connection_errors_are_sanitized(oracle_config, oracle_driver, code, full, expected):
    oracle_driver.connect_error = oracle_driver.Error(code, full, "password=secret-sentinel host=private")
    with pytest.raises(OracleError) as caught:
        OracleConnector(oracle_config, driver=oracle_driver).health_check()
    assert caught.value.error_code == expected
    assert "secret-sentinel" not in str(caught.value)
    assert "private" not in str(caught.value)
    assert not oracle_driver.connections


@pytest.mark.parametrize("stage", ["setup_error", "cursor_error", "execute_error", "cursor_close_error", "connection_close_error"])
def test_resources_closed_on_failure(oracle_config, oracle_driver, stage):
    setattr(oracle_driver, stage, RuntimeError("sensitive failure"))
    with pytest.raises(OracleError):
        OracleConnector(oracle_config, driver=oracle_driver).health_check()
    assert all(connection.closed for connection in oracle_driver.connections)
    assert all(cursor.closed for cursor in oracle_driver.cursors)


def test_health_check_requires_actual_result(oracle_config, oracle_driver):
    oracle_driver.health_row = None
    with pytest.raises(OracleError):
        OracleConnector(oracle_config, driver=oracle_driver).health_check()
    assert oracle_driver.connections[0].closed


def test_cleanup_preserves_primary_failure(oracle_config, oracle_driver):
    oracle_driver.execute_error = oracle_driver.Error(1017)
    oracle_driver.cursor_close_error = RuntimeError("cursor secret")
    oracle_driver.connection_close_error = RuntimeError("connection secret")
    with pytest.raises(OracleError) as caught:
        OracleConnector(oracle_config, driver=oracle_driver).health_check()
    assert caught.value.error_code == "DB_AUTHENTICATION_ERROR"
    assert oracle_driver.connections[0].closed and oracle_driver.cursors[0].closed


def test_smoke_cli_missing_credentials_is_safe(tmp_path):
    path = tmp_path / "sites.local.json"
    data = site_settings()
    data["sites"]["3"]["oracle"]["password_env"] = "DDB_TEST_UNSET_PASSWORD_73825"
    path.write_text(json.dumps(data), encoding="utf-8")
    result = subprocess.run([sys.executable, "-m", "src.db_connector.oracle_connector", "--config", str(path)],
                            capture_output=True, text=True, timeout=5)
    assert result.returncode == 1
    assert json.loads(result.stdout)["error_code"] == "DB_CONFIG_ERROR"
    assert "Traceback" not in result.stderr
