import csv
from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from ui import database as db, integration, procedures as proc


class Cursor:
    def __init__(self, calls, site=3, collision=False, failing=None, drift=False):
        self.site = site
        self.calls = calls
        self.collision = collision
        self.failing = failing
        self.drift = drift
        self.output = SimpleNamespace(description=[("BOOKING_ID",)], fetchall=lambda: [(1,)],
                                      close=lambda: calls.append("refcursor closed"))
        self.connection = SimpleNamespace(cursor=lambda: self.output)

    def execute(self, sql, binds=None):
        self.calls.append((sql, binds))
        if sql == db.SCHEMA_SQL:
            self.result = [("PROJECT", "PROJECT")]
        elif sql == db.OBJECT_SQL:
            self.result = [(name.upper(), "PROCEDURE", "VALID") for name in db.PROCEDURES]
        elif sql in (db.ARGUMENT_SQL, db.SOURCE_SQL):
            name = next(name for name in db.PROCEDURES if name.upper() == binds["name"])
            if sql == db.SOURCE_SQL:
                self.result = [(db.repository_procedures(self.site)[name].removeprefix("CREATE OR REPLACE ")
                                if not self.drift else "PROCEDURE unexpected AS BEGIN NULL; END;",)]
            else:
                self.result = [(index, p.upper(), mode, "REF CURSOR" if kind == "SYS_REFCURSOR" else kind)
                               for index, (p, mode, kind) in enumerate(proc.signature(self.site, name), 1)]
        elif sql.startswith("SELECT table_name FROM user_tables"):
            self.result = [(name,) for name in binds.values()]
        elif sql == proc.PK_SQL:
            self.result = [(binds["table_name"], "BOOKING_ID")]
        elif sql == proc.TRIGGER_SQL:
            self.result = []
        elif sql.startswith("SELECT booking_id FROM"):
            self.result = [(binds["id"],)] if self.collision else []
        elif sql.startswith("BEGIN"):
            if sql.startswith("BEGIN Get"):
                assert binds["p_result"] is self.output
            if self.failing and sql.startswith(f"BEGIN {self.failing}("):
                raise RuntimeError("Mock Oracle failure")
        else:
            assert sql == "SET TRANSACTION READ ONLY"

    def fetchall(self):
        return self.result

    def close(self):
        self.calls.append("cursor closed")


def setup(monkeypatch, **options):
    calls = []
    cursor = Cursor(calls, **options)

    @contextmanager
    def connection():
        calls.append("session opened")
        try:
            yield SimpleNamespace(cursor=lambda: cursor, rollback=lambda: calls.append("rollback"))
        finally:
            calls.append("session closed")

    monkeypatch.setattr(db, "oracle_connector", lambda config: SimpleNamespace(connection=connection))
    return SimpleNamespace(current_site=cursor.site), calls


@pytest.mark.parametrize("site", (1, 2, 3))
def test_reviewed_procedure_inventory(site):
    for name, source in db.repository_procedures(site).items():
        assert db.source_hash(source.removeprefix("CREATE OR REPLACE ")) == proc.APPROVED_PROCEDURE_SHA256[site][name]
        assert proc.signature(site, name)[0] == ("p_booking_id", "IN", "NUMBER")


def test_reserved_booking_range_is_outside_accepted_data():
    with (integration.ROOT / "database/data/BOOKING.csv").open(encoding="utf-8-sig", newline="") as stream:
        assert not any(proc.DEMO_MIN <= int(row["booking_id"]) <= proc.DEMO_MAX
                       for row in csv.DictReader(stream))


@pytest.mark.parametrize("name", proc.READ_NAMES)
def test_read_refcursor_binding_and_resource_cleanup(monkeypatch, name):
    config, calls = setup(monkeypatch)
    assert proc.run_read(config, name, {"p_booking_id": 1}) == {"columns": ["BOOKING_ID"], "rows": [(1,)]}
    assert calls[1] == ("SET TRANSACTION READ ONLY", None)
    assert calls[-3:] == ["refcursor closed", "cursor closed", "session closed"]


@pytest.mark.parametrize(("override", "message"), [
    ({"p_country": "PRT"}, "current site"), ({"p_adr": "1.999"}, "NUMBER"),
])
def test_write_argument_validation(override, message):
    with pytest.raises(proc.ProcedureUnavailable, match=message):
        proc.validate_parameters(3, "InsertBooking", {**proc.defaults(3, "InsertBooking"), **override})
