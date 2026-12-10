from contextlib import contextmanager
from copy import deepcopy
from time import monotonic, sleep
from types import SimpleNamespace

import pytest

from ui import database as db, procedures as proc
from ui.demo_registry import Registry
from ui.demo_transactions import DemoSession


class FakeOracle:
    def __init__(self, site):
        self.site = site
        self.data = {}
        self.connections = []
        self.calls = []
        self.global_collision = False
        self.commit_failure = None
        self.fail_operation = None
        self.settings = SimpleNamespace(site_id=site, host="local-test", port=1,
                                        service_name="demo", username="test")

    @contextmanager
    def connection(self):
        db_connection = FakeConnection(self)
        self.connections.append(db_connection)
        try:
            yield db_connection
        finally:
            db_connection.closed = True


class FakeConnection:
    def __init__(self, database):
        self.database = database
        self.uncommitted = deepcopy(database.data)
        self.call_timeout = 120000
        self.autocommit = False
        self.transaction_in_progress = False
        self.commits = self.rollbacks = 0
        self.closed = False

    def cursor(self):
        return FakeCursor(self)

    def commit(self):
        self.commits += 1
        if self.database.commit_failure != "before":
            self.database.data = deepcopy(self.uncommitted)
        self.transaction_in_progress = False
        if self.database.commit_failure:
            raise OSError("disconnected during commit")

    def rollback(self):
        self.rollbacks += 1
        self.uncommitted = deepcopy(self.database.data)
        self.transaction_in_progress = False


class FakeCursor:
    def __init__(self, connection):
        self.connection = connection
        self.result = []

    def execute(self, sql, binds=None):
        if sql in ("SET TRANSACTION READ ONLY", db.OBJECT_SQL):
            return
        assert sql.startswith("BEGIN ")
        name = sql.split()[1].split("(")[0]
        key = binds["p_booking_id"]
        oracle = self.connection.database
        oracle.calls.append((name, deepcopy(binds)))
        self.connection.transaction_in_progress = True
        tables = self.connection.uncommitted.setdefault(key, {})
        stay = f"STAY_DETAILS_{oracle.site}"
        bookings = [item for item in db.physical_tables(oracle.site) if item != stay]
        if name == "InsertBooking":
            for table in bookings:
                tables[table] = {"hash": f"{table}-insert",
                                 "marker": binds["p_market_segment"] if table != "BOOKING_3A" else None}
        elif name == "UpdateBooking":
            for table in bookings:
                tables[table]["hash"] = f"{table}-updated"
        elif name in ("InsertStayDetails", "UpdateStayDetails"):
            tables[stay] = {"hash": name, "marker": None}
        elif name == "DeleteStayDetails":
            del tables[stay]
        elif name == "DeleteBooking":
            # Reproduce the ordering in the reviewed production procedure.
            for table in (stay, *reversed(bookings)):
                if table in tables:
                    del tables[table]
        else:
            raise AssertionError(name)
        if oracle.fail_operation == name:
            raise OSError("failed after write")

    def fetchall(self):
        return self.result

    def close(self):
        pass


@pytest.fixture
def setup(monkeypatch, tmp_path):
    def make(site=1, ttl=120):
        oracle = FakeOracle(site)
        connector = SimpleNamespace(config=oracle.settings, connection=oracle.connection)
        monkeypatch.setattr(db, "oracle_connector", lambda config: connector)
        monkeypatch.setattr(proc, "deployment_identity", lambda cursor, endpoint: f"deployment-{endpoint}")
        monkeypatch.setattr(proc, "verify_write_tables", lambda *_: None)
        monkeypatch.setattr(proc, "verify_procedure", lambda *_: None)
        monkeypatch.setattr(proc, "snapshot", lambda cursor, site, key, **kwargs:
                            deepcopy(cursor.connection.uncommitted.get(key, {})))

        def check_global(*_):
            if oracle.global_collision:
                raise proc.ProcedureUnavailable("The demonstration booking ID is already present at Site 2.")

        monkeypatch.setattr(proc, "verify_global_id_available", check_global)
        return oracle, SimpleNamespace(current_site=site), DemoSession(Registry(tmp_path), ttl=ttl)
    return make


def execute(session, config, name, **edits):
    return session.start(config, name, {**proc.defaults(config.current_site, name), **edits})


def committed_booking(session, config, *, with_stay=False):
    key = execute(session, config, "InsertBooking")
    assert session.commit(config) == (key,)
    if with_stay:
        execute(session, config, "InsertStayDetails")
        assert session.commit(config) == (key,)
    return key


def test_pending_is_private_commit_uses_the_original_connection_and_survives_restart(setup):
    oracle, config, first = setup()
    other = DemoSession(first.registry)
    key = execute(first, config, "InsertBooking")
    connection = oracle.connections[0]
    assert first.pending(1) == (1, "InsertBooking", (key,))
    assert oracle.data == {}
    assert connection.commits == 0
    assert other.pending(1) is None
    with pytest.raises(ValueError, match="no valid pending"):
        other.commit(config)
    with pytest.raises(ValueError, match="already active"):
        execute(other, config, "InsertBooking")
    with pytest.raises(ValueError, match="Finish the pending"):
        execute(first, config, "UpdateBooking")
    assert first.commit(config) == (key,)
    assert oracle.connections == [connection] and connection.commits == 1 and connection.closed
    assert set(oracle.data) == {key}
    with pytest.raises(ValueError, match="no valid pending"):
        first.commit(config)
    new_session = DemoSession(Registry(first.registry.directory))
    _, rows, notice, unresolved = new_session.refresh(config)
    assert rows[0]["Cleanup status"] == "Verified target"
    assert rows[0]["Booking exists"] and not rows[0]["Stay details exist"]
    assert notice is None and not unresolved


@pytest.mark.parametrize(("case", "message"), [
    ("accepted", "demonstration booking IDs"), ("other-site", "demonstration booking IDs"),
    ("country", "current site"), ("collision", "already present"),
    ("missing-parent", "verified demo record"), ("unauthorized", "verified demo record"),
])
def test_write_protection_before_any_procedure(setup, case, message):
    oracle, config, session = setup()
    name, values = "InsertBooking", {}
    if case == "accepted":
        values = {"p_booking_id": 1}
    elif case == "other-site":
        values = {"p_booking_id": proc.SITE_RANGES[2][0]}
    elif case == "country":
        values = {"p_country": "GBR"}
    elif case == "collision":
        oracle.global_collision = True
    elif case == "missing-parent":
        name = "InsertStayDetails"
    elif case == "unauthorized":
        name = "DeleteBooking"
        oracle.data[proc.DEMO_MIN] = {"BOOKING_1": {"hash": "unrelated", "marker": None}}
    with pytest.raises(ValueError, match=message):
        execute(session, config, name, **values)
    assert not oracle.calls and session.pending(1) is None


def test_failed_write_rolls_back_and_does_not_leave_pending_intent(setup):
    oracle, config, session = setup()
    oracle.fail_operation = "InsertBooking"
    with pytest.raises(db.OracleError):
        execute(session, config, "InsertBooking")
    assert not oracle.data and oracle.connections[0].rollbacks == 1
    assert oracle.connections[0].closed and session.pending(1) is None
    assert session.registry.summaries()[0][2]["intent"] is None


def test_pending_expiry_and_site_changes_never_commit(setup):
    oracle, config, session = setup(ttl=0.35)
    execute(session, config, "InsertBooking")
    end = monotonic() + 3
    conn = oracle.connections[0]
    while not conn.closed and monotonic() < end:
        sleep(0.01)
    assert conn.closed and conn.rollbacks == 1 and conn.commits == 0
    assert not oracle.data and session.pending(1) is None
    execute(session, config, "InsertBooking")
    assert session.pending(2) is None
    assert oracle.connections[-1].closed and oracle.connections[-1].commits == 0


def test_changed_endpoint_prevents_commit_on_the_old_connection(setup):
    oracle, config, session = setup()
    execute(session, config, "InsertBooking")
    oracle.settings.service_name = "different"
    with pytest.raises(ValueError, match="deployment settings"):
        session.commit(config)
    assert oracle.data == {} and oracle.connections[0].commits == 0 and oracle.connections[0].closed


@pytest.mark.parametrize("outcome", ("before", "after"))
def test_uncertain_commit_recovery_requires_observed_after_state(setup, outcome):
    oracle, config, session = setup()
    key = execute(session, config, "InsertBooking")
    oracle.commit_failure = outcome
    with pytest.raises(ValueError, match="Commit could not be confirmed"):
        session.commit(config)
    reopened = DemoSession(Registry(session.registry.directory))
    _, records, recovery, unresolved = reopened.refresh(config)
    assert records[0]["Booking ID"] == key
    if outcome == "after":
        assert not unresolved and records[0]["Commit status"] == "reconciled"
        assert "acknowledgement is unavailable" in recovery
    else:
        assert unresolved and records[0]["Commit status"] == "Unresolved"
        with pytest.raises(ValueError, match="unresolved journal entry"):
            execute(reopened, config, "InsertBooking", p_booking_id=key + 1)


def test_cleanup_commits_only_reviewed_owned_site_three_records(setup):
    oracle, config, session = setup(3)
    key = committed_booking(session, config, with_stay=True)
    assert set(oracle.data[key]) == {"BOOKING_3A", "BOOKING_3B", "STAY_DETAILS_3"}
    deployment, records, _, _ = session.refresh(config)
    targets = {key: records[0]["Last recorded change (UTC)"]}
    with pytest.raises(ValueError, match="Confirm"):
        session.cleanup(config, targets, deployment, confirmed=False)
    with pytest.raises(ValueError, match="deployment changed"):
        session.cleanup(config, targets, "some-other-deployment", confirmed=True)
    with pytest.raises(ValueError, match="targets changed"):
        session.cleanup(config, {key: "stale"}, deployment, confirmed=True)
    assert session.cleanup(config, targets, deployment, confirmed=True) == (key,)
    assert oracle.calls[-1] == ("DeleteBooking", {"p_booking_id": key})
    assert not oracle.data[key]
    assert oracle.connections[-1].commits == 1
    _, records, _, _ = session.refresh(config)
    assert records[0]["Commit status"] == "removed"
    assert not records[0]["Booking exists"] and not records[0]["Stay details exist"]


def test_cleanup_refuses_drift_and_rolls_back_when_procedure_fails(setup):
    oracle, config, session = setup(3)
    key = committed_booking(session, config, with_stay=True)
    deployment, records, _, _ = session.refresh(config)
    targets = {key: records[0]["Last recorded change (UTC)"]}
    original = deepcopy(oracle.data)
    oracle.data[key]["STAY_DETAILS_3"]["hash"] = "changed outside UI"
    with pytest.raises(ValueError, match="verified demo record"):
        session.cleanup(config, targets, deployment, confirmed=True)
    assert oracle.calls[-1][0] == "InsertStayDetails"
    oracle.data = original
    oracle.fail_operation = "DeleteBooking"
    with pytest.raises(db.OracleError):
        session.cleanup(config, targets, deployment, confirmed=True)
    assert oracle.data == original and oracle.connections[-1].commits == 0
    assert session.registry.state(3, deployment)["records"][str(key)]["state"] == "committed"


def test_updates_and_deletes_preserve_verified_booking_ownership(setup):
    oracle, config, session = setup(2)
    key = committed_booking(session, config, with_stay=True)
    marker = oracle.data[key]["BOOKING_2"]["marker"]
    for name in ("UpdateBooking", "UpdateStayDetails", "DeleteStayDetails", "DeleteBooking"):
        execute(session, config, name)
        assert session.commit(config) == (key,)
        if name == "UpdateBooking":
            assert oracle.calls[-1][1]["p_market_segment"] == marker
    assert not oracle.data[key]


def test_global_collision_checks_every_physical_booking_and_stay_table(monkeypatch):
    calls = []
    monkeypatch.setattr(db, "verify_physical_dependencies", lambda *_: None)

    def query(cursor, sql, **binds):
        calls.append((sql, binds))
        return [(binds["id"],)] if "STAY_DETAILS_3@SITE3_LINK" in sql else []

    monkeypatch.setattr(db, "rows", query)
    with pytest.raises(ValueError, match="Site 3"):
        proc.verify_global_id_available(None, 1, proc.DEMO_MIN)
    assert len(calls) == 7
    assert all(sql.endswith("WHERE booking_id = :id") and binds == {"id": proc.DEMO_MIN} for sql, binds in calls)


def test_global_check_blocks_when_a_required_link_cannot_be_verified(monkeypatch):
    monkeypatch.setattr(db, "verify_physical_dependencies", lambda *_: "Site 2 database link check failed.")
    monkeypatch.setattr(db, "rows", lambda *_: pytest.fail("Cannot trust the links"))
    with pytest.raises(ValueError, match="Global booking ID availability could not be verified"):
        proc.verify_global_id_available(None, 1, proc.DEMO_MIN)


def test_post_cleanup_uncertainty_reconciles_as_observed_absence(setup):
    oracle, config, session = setup()
    key = committed_booking(session, config, with_stay=True)
    deployment, rows, _, _ = session.refresh(config)
    oracle.commit_failure = "after"
    with pytest.raises(ValueError, match="Commit could not be confirmed"):
        session.cleanup(config, {key: rows[0]["Last recorded change (UTC)"]}, deployment, confirmed=True)
    _, rows, _, unresolved = DemoSession(session.registry).refresh(config)
    assert not unresolved and rows[0]["Commit status"] == "absence-reconciled"
    assert not rows[0]["Stay details exist"]


def test_recovery_after_acknowledged_commit_but_failed_registry_finalize(setup, monkeypatch):
    oracle, config, session = setup()
    key = execute(session, config, "InsertBooking")
    write = session.registry.save

    def fail_finish(site, deployment, state):
        if state["intent"] is None:
            raise db.DatabaseUnavailable("disk unavailable after commit")
        write(site, deployment, state)

    monkeypatch.setattr(session.registry, "save", fail_finish)
    with pytest.raises(ValueError, match="Commit could not be confirmed"):
        session.commit(config)
    assert oracle.connections[0].commits == 1 and key in oracle.data
    reopened = DemoSession(Registry(session.registry.directory))
    _, rows, _, unresolved = reopened.refresh(config)
    assert not unresolved and rows[0]["Commit status"] == "reconciled"


def test_reviewed_site_three_deletion_is_foreign_key_ordered():
    statements = proc.db.repository_procedures(3)["DeleteBooking"].upper()
    assert statements.index("DELETE FROM STAY_DETAILS_3") < statements.index("DELETE FROM BOOKING_3B")
    assert statements.index("DELETE FROM BOOKING_3B") < statements.index("DELETE FROM BOOKING_3A")
    assert statements.count("WHERE BOOKING_ID = P_BOOKING_ID") == 3
