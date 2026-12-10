import csv
from contextlib import contextmanager
from decimal import Decimal
from types import SimpleNamespace

import pytest

from ui import database as db, integration


class CatalogCursor:
    def __init__(self, site=1):
        self.site = site
        self.status = "VALID"
        self.arguments = db.FUNCTION_ARGUMENTS
        self.source = db.repository_function(site)
        self.views = db.repository_views(site)
        self.view_flags = ("Y", "DEFINER")
        self.dependencies = db.REVENUE_VIEWS
        self.tables_available = True
        self.links = [(f"SITE{peer}_LINK",) for peer in (1, 2, 3) if peer != site]
        self.calls = []

    def execute(self, sql, binds=None, **kwargs):
        self.calls.append((sql, binds, kwargs))
        if sql == db.OBJECT_SQL:
            assert binds == {}
            self.result = ([("CALCULATEGLOBALREVENUE", "FUNCTION", self.status)] if self.status else [])
            self.result += [(db.LOCAL_FUNCTION, "FUNCTION", "VALID")]
            self.result += [(name, "VIEW", "VALID") for name in db.REVENUE_VIEWS]
            self.result += [("UPDATEBOOKING", "PROCEDURE", "VALID")]
        elif sql == db.SOURCE_SQL:
            source = db.repository_function(self.site, "local") if binds["name"] == db.LOCAL_FUNCTION else self.source
            self.result = [(line,) for line in source.splitlines(keepends=True)]
        elif sql == db.ARGUMENT_SQL:
            self.result = (self.arguments if binds["name"] in (db.FUNCTION, db.LOCAL_FUNCTION)
                           else [(1, "P_BOOKING_ID", "IN", "NUMBER")])
        elif sql == db.LINK_SQL:
            self.result = self.links
        elif sql == db.FUNCTION_DEPENDENCIES_SQL:
            self.result = [(name,) for name in (
                db.physical_tables(self.site) if binds["dependency_type"] == "TABLE" else self.dependencies)]
        elif sql == db.VIEW_SQL:
            self.result = [(self.views[binds["name"]], *self.view_flags)]
        elif sql.startswith("SELECT table_name FROM user_tables"):
            self.result = [(name,) for name in binds.values()] if self.tables_available else []
        elif sql in (db.INVOCATION, db.LOCAL_INVOCATION):
            self.result = [(Decimal("17.25"),)]
        elif sql == db.SCHEMA_SQL:
            self.result = [("DEMO", "DEMO")]
        else:
            assert sql == "SET TRANSACTION READ ONLY"

    def fetchall(self):
        return self.result

    def close(self):
        pass


def use_catalog(monkeypatch, cursor):
    @contextmanager
    def connection():
        yield SimpleNamespace(cursor=lambda: cursor)
    monkeypatch.setattr(db, "oracle_connector", lambda config: SimpleNamespace(connection=connection))
    return SimpleNamespace(current_site=cursor.site)


@pytest.mark.parametrize("site", (1, 2, 3))
def test_reviewed_sources_and_crud_inventory(site):
    source = db.repository_function(site)
    assert source.startswith("FUNCTION CalculateGlobalRevenue")
    assert "p_hotel_id IN NUMBER" in source
    assert db.source_hash(source) == db.source_hash(source.lower().replace("\n", "\r\n"))
    assert db.source_hash(source) == db.APPROVED_SOURCE_SHA256
    assert db.source_hash(db.repository_function(site, "local")) == db.APPROVED_LOCAL_SHA256[site]
    assert db.source_hash(source.replace("= 0", "= 1")) != db.APPROVED_SOURCE_SHA256
    views = db.repository_views(site)
    for name in db.REVENUE_VIEWS:
        assert db.source_hash(views[name], view=True) == db.APPROVED_VIEW_SHA256[site][name]
    procedures = db.repository_procedures(site)
    assert set(procedures) == set(db.PROCEDURES)
    assert all(f"PROCEDURE {name}" in body for name, body in procedures.items())
    assert ("UPDATE BOOKING_3B" in procedures["UpdateBooking"]) == (site == 3)


def test_approved_hotels_match_seed_data():
    with (integration.ROOT / "database/data/HOTEL.csv").open(encoding="utf-8-sig") as stream:
        assert db.HOTELS == {int(row["hotel_id"]): row["hotel_name"] for row in csv.DictReader(stream)}


@pytest.mark.parametrize("hotel_id", (1, 2))
@pytest.mark.parametrize("scope", ("local", "global"))
def test_verified_revenue_uses_parameterized_oracle_read(monkeypatch, hotel_id, scope):
    cursor = CatalogCursor()
    config = use_catalog(monkeypatch, cursor)
    catalog = db.inspect(config)
    assert catalog["revenue"][scope] is None
    assert catalog["procedures"]["UPDATEBOOKING"][0][1] == "P_BOOKING_ID"
    cursor.calls.clear()
    assert db.run_revenue(config, hotel_id, scope) == Decimal("17.25")
    assert cursor.calls[0] == ("SET TRANSACTION READ ONLY", None, {})
    assert cursor.calls[-1] == (db.FUNCTIONS[scope][1], {"hotel_id": hotel_id}, {"fetch_decimals": True})
    if scope == "local":
        assert not any("@SITE" in sql for sql, _, _ in cursor.calls)
    assert all(sql.lstrip().startswith("SELECT") for sql, _, _ in cursor.calls[1:])


@pytest.mark.parametrize("hotel_id", (0, 3, "1", 1.0, True, None))
def test_invalid_hotel_never_connects(monkeypatch, hotel_id):
    monkeypatch.setattr(db, "oracle_connector", lambda config: pytest.fail("Unexpected connection"))
    with pytest.raises(db.RevenueUnavailable, match="approved hotel"):
        db.run_revenue(None, hotel_id)


@pytest.mark.parametrize(("attribute", "value", "message"), (
    ("status", None, "missing"), ("status", "INVALID", "invalid"),
    ("arguments", [(0, None, "OUT", "NUMBER")], "signature"),
    ("source", "", "source"), ("source", "FUNCTION CalculateGlobalRevenue AS BEGIN NULL; END;", "source"),
    ("dependencies", ["BOOKING_GLOBAL"], "expected local global views"),
    ("links", [], "database links"),
    ("tables_available", False, "physical tables"),
))
def test_function_gate_fails_closed(monkeypatch, attribute, value, message):
    cursor = CatalogCursor()
    config = use_catalog(monkeypatch, cursor)
    setattr(cursor, attribute, value)
    with pytest.raises(db.RevenueUnavailable, match=message):
        db.run_revenue(config, 1)
    assert all(sql != db.INVOCATION for sql, _, _ in cursor.calls)


def test_deployed_view_drift_blocks_invocation(monkeypatch):
    cursor = CatalogCursor()
    config = use_catalog(monkeypatch, cursor)
    cursor.views["BOOKING_GLOBAL"] = "SELECT * FROM BOOKING_1"
    with pytest.raises(db.RevenueUnavailable, match="BOOKING_GLOBAL"):
        db.run_revenue(config, 2)
    assert all(sql != db.INVOCATION for sql, _, _ in cursor.calls)


def test_view_catalog_flags_are_verified(monkeypatch):
    cursor = CatalogCursor()
    config = use_catalog(monkeypatch, cursor)
    cursor.view_flags = ("N", "DEFINER")
    with pytest.raises(db.RevenueUnavailable, match="BOOKING_GLOBAL"):
        db.run_revenue(config, 1)
    assert all(sql != db.INVOCATION for sql, _, _ in cursor.calls)
