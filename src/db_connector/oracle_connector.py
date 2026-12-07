"""Thin-mode-by-default Oracle connections, with safe errors and owned resources."""

import argparse
from contextlib import contextmanager
import json
from time import perf_counter

import oracledb

from src.db_connector.oracle_config import OracleConfigError, load_oracle_config


MESSAGES = {
    "DB_CONNECTION_ERROR": "Oracle connection failed",
    "DB_AUTHENTICATION_ERROR": "Oracle authentication failed",
    "DB_SERVICE_ERROR": "Oracle service could not be resolved",
    "DB_TIMEOUT": "Oracle operation timed out",
    "DB_TABLE_NOT_FOUND": "Required Oracle table is unavailable",
    "DB_BIND_ERROR": "Oracle bind parameters are invalid",
    "SQL_SYNTAX_ERROR": "Oracle rejected the SQL syntax or column reference",
    "SQL_NOT_AUTHORIZED": "Oracle operation is not authorized",
    "DB_EXECUTION_ERROR": "Oracle query execution failed",
    "RESOURCE_CLEANUP_ERROR": "Oracle resource cleanup failed",
}


class OracleError(RuntimeError):
    def __init__(self, code):
        self.error_code = code
        self.error_message = MESSAGES[code]
        super().__init__(self.error_message)


def database_error(exc, *, connecting=False):
    """Classify using structured error identifiers; never forward driver text."""
    detail = exc.args[0] if exc.args else None
    code = getattr(detail, "code", None)
    full_code = getattr(detail, "full_code", None)
    if code in {1017, 28000, 28001}:
        return OracleError("DB_AUTHENTICATION_ERROR")
    if code in {12514, 12505, 12154} or full_code == "DPY-6001":
        return OracleError("DB_SERVICE_ERROR")
    if code == 1013 or full_code in {"DPY-4024", "DPI-1067"} or isinstance(exc, TimeoutError):
        return OracleError("DB_TIMEOUT")
    if connecting:
        return OracleError("DB_CONNECTION_ERROR")
    if code == 942:
        return OracleError("DB_TABLE_NOT_FOUND")
    if code == 1031:
        return OracleError("SQL_NOT_AUTHORIZED")
    if code in {1008, 1036} or full_code in {"DPY-4008", "DPY-4010"} or isinstance(exc, (TypeError, ValueError)):
        return OracleError("DB_BIND_ERROR")
    if code in {900, 903, 904, 907, 917, 923, 933, 936}:
        return OracleError("SQL_SYNTAX_ERROR")
    return OracleError("DB_EXECUTION_ERROR")


@contextmanager
def closing_resource(resource):
    """Always close. Preserve a primary failure if cleanup also fails."""
    failed = False
    try:
        yield resource
    except BaseException:
        failed = True
        raise
    finally:
        try:
            resource.close()
        except Exception:
            if not failed:
                raise OracleError("RESOURCE_CLEANUP_ERROR") from None


class OracleConnector:
    def __init__(self, config, *, driver=oracledb):
        self.config = config
        self.driver = driver

    @contextmanager
    def connection(self):
        try:
            params = self.driver.ConnectParams(
                host=self.config.host, port=self.config.port,
                service_name=self.config.service_name,
                tcp_connect_timeout=self.config.connection_timeout_seconds,
                retry_count=0,
            )
            connection = self.driver.connect(
                user=self.config.username, password=self.config.password, params=params,
            )
        except Exception as exc:
            raise database_error(exc, connecting=True) from None
        with closing_resource(connection):
            try:
                connection.autocommit = False
                connection.call_timeout = self.config.call_timeout_ms
            except Exception as exc:
                raise database_error(exc, connecting=True) from None
            yield connection

    def health_check(self):
        try:
            with self.connection() as connection:
                with closing_resource(connection.cursor()) as cursor:
                    cursor.execute("SELECT 1 FROM dual")
                    if cursor.fetchone() != (1,):
                        raise OracleError("DB_EXECUTION_ERROR")
            return True
        except OracleError:
            raise
        except Exception as exc:
            raise database_error(exc) from None


def main():
    parser = argparse.ArgumentParser(description="Read-only Oracle connection smoke test")
    parser.add_argument("--config", default="config/sites.local.json")
    args = parser.parse_args()
    started = perf_counter()
    try:
        config = load_oracle_config(args.config)
        OracleConnector(config).health_check()
        result = {"status": "SUCCESS", "site_id": config.site_id,
                  "thin_mode": oracledb.is_thin_mode()}
        status = 0
    except OracleConfigError:
        result = {"status": "ERROR", "error_code": "DB_CONFIG_ERROR",
                  "error_message": "Oracle configuration or environment credentials are incomplete"}
        status = 1
    except OracleError as exc:
        result = {"status": "ERROR", "error_code": exc.error_code,
                  "error_message": exc.error_message}
        status = 1
    result["execution_time_ms"] = (perf_counter() - started) * 1000
    print(json.dumps(result, indent=2))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
