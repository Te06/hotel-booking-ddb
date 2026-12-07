"""N4 fake Oracle driver. No live connections or database writes."""

from types import SimpleNamespace

import oracledb
import pytest

from src.db_connector.oracle_config import OracleConfig


class FakeOracleError(Exception):
    def __init__(self, code=0, full_code="", message="sensitive driver diagnostic"):
        super().__init__(SimpleNamespace(code=code, full_code=full_code, message=message))


class FakeCursor:
    def __init__(self, driver):
        self.driver = driver
        self.description = driver.description
        self.closed = False
        self.position = 0

    def execute(self, sql, parameters=None, **kwargs):
        self.driver.executions.append((sql, parameters, kwargs))
        if sql == "SET TRANSACTION READ ONLY":
            if self.driver.readonly_error:
                raise self.driver.readonly_error
        elif self.driver.execute_error:
            raise self.driver.execute_error
        return self

    def setinputsizes(self, **kwargs):
        self.input_sizes = kwargs

    def fetchone(self):
        return self.driver.health_row

    def fetchmany(self, size):
        self.driver.fetch_sizes.append(size)
        if self.driver.fetch_error:
            raise self.driver.fetch_error
        batch = self.driver.rows[self.position:self.position + size]
        self.position += len(batch)
        return batch

    def close(self):
        self.closed = True
        if self.driver.cursor_close_error:
            raise self.driver.cursor_close_error


class FakeConnection:
    def __init__(self, driver):
        self.driver = driver
        self.closed = False

    def __setattr__(self, name, value):
        if name == "call_timeout" and self.driver.setup_error:
            raise self.driver.setup_error
        super().__setattr__(name, value)

    def cursor(self):
        if self.driver.cursor_error:
            raise self.driver.cursor_error
        cursor = FakeCursor(self.driver)
        self.driver.cursors.append(cursor)
        return cursor

    def close(self):
        self.closed = True
        if self.driver.connection_close_error:
            raise self.driver.connection_close_error


class FakeOracleDriver:
    ConnectParams = oracledb.ConnectParams
    Error = FakeOracleError

    def __init__(self):
        self.connect_calls = []
        self.connections = []
        self.cursors = []
        self.executions = []
        self.fetch_sizes = []
        self.rows = [(1,)]
        self.health_row = (1,)
        self.description = [("BOOKING_ID", oracledb.DB_TYPE_NUMBER, None, None, 10, 0, False)]
        for name in ("connect_error", "setup_error", "cursor_error", "execute_error",
                     "fetch_error", "readonly_error", "cursor_close_error", "connection_close_error"):
            setattr(self, name, None)

    def connect(self, **kwargs):
        self.connect_calls.append(kwargs)
        if self.connect_error:
            raise self.connect_error
        connection = FakeConnection(self)
        self.connections.append(connection)
        return connection


@pytest.fixture
def oracle_config():
    return OracleConfig(3, "localhost", 1521, "xepdb1", "HOTEL_APP", "sentinel-test-password")


@pytest.fixture
def oracle_driver():
    return FakeOracleDriver()
