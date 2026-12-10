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


@pytest.mark.parametrize("name", tuple(name for name in db.PROCEDURES if name not in proc.READ_NAMES))
def test_writes_only_use_fresh_transaction_owned_records(monkeypatch, name):
    config, calls = setup(monkeypatch)
    default = proc.defaults(3, name)
    assert proc.run_write(config, name, default, authorized=True)[-1] == name
    blocks = [(sql, binds) for sql, binds in (call for call in calls if isinstance(call, tuple)) if sql.startswith("BEGIN")]
    assert all(binds["p_booking_id"] == proc.DEMO_MIN for _, binds in blocks)
    assert blocks[0][0] == proc.invocation(3, "InsertBooking")
    assert calls[-3:] == ["cursor closed", "rollback", "session closed"]


@pytest.mark.parametrize(("options", "message"), [
    ({"collision": True}, "already exists"), ({"drift": True}, "reviewed source"),
    ({"failing": "UpdateBooking"}, None),
])
def test_failed_writes_rollback(monkeypatch, options, message):
    config, calls = setup(monkeypatch, **options)
    with pytest.raises((proc.ProcedureUnavailable, db.OracleError), match=message):
        proc.run_write(config, "UpdateBooking", proc.defaults(3, "UpdateBooking"), authorized=True)
    if not options.get("failing"):
        assert not any(call[0].startswith("BEGIN") for call in calls if isinstance(call, tuple))
    assert calls[-2:] == ["rollback", "session closed"]


@pytest.mark.parametrize(("authorized", "override", "message"), [
    (False, {}, "authorization"), (True, {"p_booking_id": 1}, "reserved"),
    (True, {"p_country": "PRT"}, "current site"), (True, {"p_adr": "1.999"}, "NUMBER"),
])
def test_write_validation_runs_before_connecting(monkeypatch, authorized, override, message):
    config, calls = setup(monkeypatch)
    with pytest.raises(proc.ProcedureUnavailable, match=message):
        proc.run_write(config, "InsertBooking", {**proc.defaults(3, "InsertBooking"), **override},
                       authorized=authorized)
    assert not calls
