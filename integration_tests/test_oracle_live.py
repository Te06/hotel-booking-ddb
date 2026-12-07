"""Opt-in real Oracle tests; run separately only with a confirmed project schema.

No mocks, test DDL, DML, users or grants. Missing credentials are errors, not skips.
Run: python -m pytest integration_tests/test_oracle_live.py -v
"""

from decimal import Decimal
from datetime import datetime
import os

import oracledb
import pytest

from src.db_connector.oracle_config import load_oracle_config
from src.db_connector.oracle_connector import OracleConnector, closing_resource
from src.execution.local_executor import LocalQueryExecutor
from src.execution.result_serialization import decode_result
from src.execution.sql_safety import local_fragments
from src.query_engine.execution_plan import create_sql_task


@pytest.fixture
def live_connector():
    return OracleConnector(load_oracle_config(os.environ.get("DDB_ORACLE_CONFIG", "config/sites.local.json")))


def test_live_connection_health(live_connector):
    assert live_connector.health_check() is True


def test_live_project_objects_are_local_base_tables(live_connector):
    with live_connector.connection() as connection:
        with closing_resource(connection.cursor()) as cursor:
            cursor.execute("SELECT table_name FROM user_tables")
            actual = {row[0] for row in cursor}
    assert local_fragments(live_connector.config.site_id) <= actual


def test_live_local_empty_queries_and_bind_parameters(live_connector):
    site = live_connector.config.site_id
    executor = LocalQueryExecutor(live_connector)
    for fragment in sorted(local_fragments(site)):
        column = "hotel_id" if fragment == "HOTEL" else "booking_id"
        task = create_sql_task(f"empty-{fragment}", site,
            f"SELECT {column} FROM {fragment} WHERE 1=0 AND {column}=:id",
            [fragment], [column], {"id": -1})
        result = executor.execute(task)
        assert result["status"] == "SUCCESS", result
        assert result["rows"] == [] and result["row_count"] == 0


def test_live_decimal_values(live_connector):
    site = live_connector.config.site_id
    fragment = {1: "BOOKING_1", 2: "BOOKING_2", 3: "BOOKING_3B"}[site]
    task = create_sql_task("decimal-sample", site,
        f"SELECT adr FROM {fragment} WHERE ROWNUM <= 10", [fragment], ["adr"])
    result = LocalQueryExecutor(live_connector).execute(task)
    assert result["status"] == "SUCCESS", result
    assert all(row[0] is None or isinstance(row[0], Decimal)
               for row in result["rows"])


def test_live_local_join(live_connector):
    site = live_connector.config.site_id
    if site == 3:
        sql = ("SELECT a.booking_id,b.adr FROM BOOKING_3A a INNER JOIN BOOKING_3B b "
               "ON a.booking_id=b.booking_id WHERE 1=0")
        fragments = ["BOOKING_3A", "BOOKING_3B"]
    else:
        sql = (f"SELECT b.booking_id,b.adr FROM BOOKING_{site} b INNER JOIN HOTEL h "
               "ON b.hotel_id=h.hotel_id WHERE 1=0")
        fragments = [f"BOOKING_{site}", "HOTEL"]
    task = create_sql_task("local-join-empty", site, sql, fragments, ["booking_id", "adr"])
    result = LocalQueryExecutor(live_connector).execute(task)
    assert result["status"] == "SUCCESS", result
    assert result["columns"] == ["booking_id", "adr"]
    assert result["row_count"] == 0


def test_live_identity_service_and_container(live_connector):
    with live_connector.connection() as connection:
        with closing_resource(connection.cursor()) as cursor:
            cursor.execute("SELECT SYS_CONTEXT('USERENV','SESSION_USER'), "
                           "SYS_CONTEXT('USERENV','SERVICE_NAME'), "
                           "SYS_CONTEXT('USERENV','CON_NAME') FROM dual")
            username, service, container = cursor.fetchone()
    assert username == live_connector.config.username.upper()
    assert service.lower().split('.')[0] == live_connector.config.service_name.lower().split('.')[0]
    if live_connector.config.site_id == 3:
        assert container.upper() == "XEPDB1"


def test_live_expected_fragment_counts_and_nulls(live_connector):
    # Dataset-derived counts, not claims that the import has happened.
    counts = {1: 48590, 2: 38399, 3: 32401}
    site = live_connector.config.site_id
    owner = live_connector.config.username.upper()
    with live_connector.connection() as connection:
        with closing_resource(connection.cursor()) as cursor:
            cursor.execute("SET TRANSACTION READ ONLY")
            for table in sorted(local_fragments(site)):
                cursor.execute(f'SELECT COUNT(*) FROM "{owner}"."{table}"')
                expected = 2 if table == "HOTEL" else counts[site]
                assert cursor.fetchone()[0] == expected
            if site == 3:
                cursor.execute(f'SELECT COUNT(*) FROM "{owner}".BOOKING_3A WHERE country IS NULL')
                assert cursor.fetchone()[0] == 488
                cursor.execute(f'SELECT COUNT(*) FROM "{owner}".BOOKING_3A a '
                               f'INNER JOIN "{owner}".BOOKING_3B b ON a.booking_id=b.booking_id')
                assert cursor.fetchone()[0] == counts[3]


def test_live_number_date_and_timestamp_driver_mapping(live_connector):
    whole = Decimal("12345678901234567890123456789012345678")
    fraction = Decimal("12345678901234567890.12345678")
    instant = datetime(2026, 12, 7, 14, 30, 59, 123456)
    with live_connector.connection() as connection:
        with closing_resource(connection.cursor()) as cursor:
            cursor.execute("SET TRANSACTION READ ONLY")
            cursor.setinputsizes(moment=oracledb.DB_TYPE_TIMESTAMP)
            cursor.execute("SELECT CAST(:whole AS NUMBER(38,0)), CAST(:fraction AS NUMBER(38,8)), "
                           "CAST(:adr AS NUMBER(10,2)), CAST(:moment AS DATE), "
                           "CAST(:moment AS TIMESTAMP(6)) FROM dual",
                           {"whole": whole, "fraction": fraction, "adr": Decimal("-6.38"), "moment": instant},
                           fetch_decimals=True)
            row = cursor.fetchone()
    assert all(isinstance(value, Decimal) for value in row[:3])
    assert row[:3] == (whole, fraction, Decimal("-6.38"))
    assert row[3] == instant.replace(microsecond=0)
    assert row[4] == instant
    assert row[3].tzinfo is None and row[4].tzinfo is None


def test_live_cleanup(live_connector):
    with live_connector.connection() as connection:
        with closing_resource(connection.cursor()) as cursor:
            cursor.execute("SELECT 1 FROM dual")
            assert cursor.fetchone() == (1,)
    assert not connection.is_healthy()
    with pytest.raises(oracledb.Error):
        cursor.execute("SELECT 1 FROM dual")
