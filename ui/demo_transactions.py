"""Session-owned Oracle transactions with a durable write-ahead journal."""

from contextlib import ExitStack
from dataclasses import dataclass
from datetime import datetime, timezone
from secrets import token_hex
from threading import RLock, Timer
from time import monotonic

from src.db_connector.oracle_config import OracleConfigError
from src.db_connector.oracle_connector import OracleError, closing_resource, database_error
from ui import database as db, procedures as proc
from ui.demo_registry import Registry

PENDING_SECONDS = 120
MAX_CLEANUP = 20


@dataclass
class Pending:
    site: int
    endpoint: str
    deployment: str
    operation: str
    changes: dict
    resources: ExitStack
    connection: object
    deadline: float
    state: dict
    timer: Timer | None = None


def safe_error(exc):
    if isinstance(exc, (OracleError, OracleConfigError, db.DatabaseUnavailable)):
        return exc
    return database_error(exc)


def current_time():
    return datetime.now(timezone.utc).isoformat()


class DemoSession:
    """One instance per Streamlit session. The timer never calls Streamlit."""

    def __init__(self, registry=None, ttl=PENDING_SECONDS):
        self.registry = registry if registry is not None else Registry()
        self.ttl = ttl
        self._lock = RLock()
        self._pending = None
        self.notice = None

    def pending(self, site):
        with self._lock:
            pending = self._pending
            if pending and (pending.site != site or monotonic() >= pending.deadline):
                self._abort()
                if not self.notice:
                    self.notice = ("The pending demo transaction expired or its execution site changed. "
                                   "It was closed without commit.")
            pending = self._pending
            if pending:
                return pending.site, pending.operation, tuple(map(int, pending.changes))
            return None

    def _expire(self, pending):
        with self._lock:
            if self._pending is pending:
                self._abort()
                if not self.notice:
                    self.notice = "The pending demo transaction expired and was closed without commit."

    def start(self, config, name, values):
        site = config.current_site
        if name not in db.PROCEDURES or name in proc.READ_NAMES:
            raise proc.ProcedureUnavailable("Choose an official write procedure.")
        clean = proc.validate_parameters(site, name, values)
        booking_id = clean["p_booking_id"]
        proc.validate_demo_id(site, booking_id)
        with self._lock:
            self._stage(config, name, {str(booking_id): clean})
            return booking_id

    def cleanup(self, config, targets, deployment, *, confirmed):
        if confirmed is not True or not deployment:
            raise proc.ProcedureUnavailable("Confirm the verified list of demo bookings before cleanup.")
        if not 1 <= len(targets) <= MAX_CLEANUP:
            raise proc.ProcedureUnavailable(f"Choose 1 through {MAX_CLEANUP} distinct demo bookings.")
        for booking_id in targets:
            proc.validate_demo_id(config.current_site, booking_id)
        with self._lock:
            self._stage(config, "Cleanup", {str(key): {"p_booking_id": key} for key in sorted(targets)},
                        expected_deployment=deployment, expected_versions=targets)
            return self.commit(config)

    def _stage(self, config, operation, inputs, expected_deployment=None, expected_versions=None):
        if self._pending:
            raise proc.ProcedureUnavailable("Finish the pending transaction before running another write.")
        self.notice = None
        site = config.current_site
        name = "DeleteBooking" if operation == "Cleanup" else operation
        context = ExitStack()
        connection = None
        try:
            context.enter_context(self.registry.lease(site))
            connector = db.oracle_connector(config)
            endpoint = proc.endpoint(connector.config)
            connection = context.enter_context(connector.connection())
            if connection.autocommit:
                raise proc.ProcedureUnavailable("Demo writes require an Oracle session with autocommit disabled.")
            connection.call_timeout = min(connection.call_timeout or 8000, 8000)
            deadline = monotonic() + self.ttl
            with closing_resource(connection.cursor()) as cursor:
                deployment = proc.deployment_identity(cursor, endpoint)
                if expected_deployment and deployment != expected_deployment:
                    raise proc.ProcedureUnavailable("The Oracle deployment changed. Refresh demo data before cleanup.")
                state = self.registry.state(site, deployment)
                if state["intent"]:
                    raise proc.ProcedureUnavailable("An unresolved journal entry exists. Refresh demo data before writing.")
                proc.verify_write_tables(cursor, site)
                proc.verify_procedure(cursor, site, name, db.rows(cursor, db.OBJECT_SQL))
                changes = self._prepare_changes(cursor, site, name, inputs, state["records"],
                                                deadline, expected_versions)
                pending = Pending(site, endpoint, deployment, operation, changes, context, connection, deadline, state)
                self._pending = pending
                state["intent"] = {"id": token_hex(16), "phase": "pending",
                                   "operation": operation, "changes": changes}
                self.registry.save(site, deployment, state)
                self._execute(cursor, pending, name, inputs)
                if not connection.transaction_in_progress or monotonic() >= deadline:
                    raise proc.ProcedureUnavailable("Oracle did not retain a valid pending write transaction.")
                self.registry.save(site, deployment, state)
            pending.timer = Timer(max(0, deadline - monotonic()), self._expire, args=(pending,))
            pending.timer.daemon = True
            pending.timer.start()
        except BaseException as exc:
            if self._pending:
                self._abort()
            else:
                self._discard(context, connection)
            if isinstance(exc, Exception):
                raise safe_error(exc) from None
            raise

    def _prepare_changes(self, cursor, site, name, inputs, records, deadline, expected_versions):
        changes = {}
        stay = f"STAY_DETAILS_{site}"
        for key in inputs:
            if monotonic() >= deadline:
                raise proc.ProcedureUnavailable("The demonstration transaction expired during verification.")
            before = records.get(key)
            actual = proc.snapshot(cursor, site, int(key), lock=True)
            if name == "InsertBooking":
                if before or actual:
                    raise proc.ProcedureUnavailable("That booking ID has already been used. Choose a new reserved ID.")
                proc.verify_global_id_available(cursor, site, int(key))
                token = "DDB-DEMO-" + token_hex(10)
            else:
                proc.verify_owned(site, before, actual)
                if expected_versions is not None and expected_versions[int(key)] != before["updated"]:
                    raise proc.ProcedureUnavailable("The verified cleanup targets changed. Refresh demo data.")
                if name == "InsertStayDetails" and stay in actual:
                    raise proc.ProcedureUnavailable("The verified parent booking already has stay details.")
                if name in ("UpdateStayDetails", "DeleteStayDetails") and stay not in actual:
                    raise proc.ProcedureUnavailable("The verified booking has no stay details.")
                token = before["token"]
            changes[key] = {"before": before, "after": None, "token": token}
        return changes

    def _execute(self, cursor, pending, name, inputs):
        for key, clean in inputs.items():
            if monotonic() >= pending.deadline:
                raise proc.ProcedureUnavailable("The demonstration transaction expired.")
            change = pending.changes[key]
            if name in ("InsertBooking", "UpdateBooking"):
                clean = {**clean, "p_market_segment": change["token"]}
            cursor.execute(proc.invocation(pending.site, name), clean)
            after = proc.snapshot(cursor, pending.site, int(key))
            before = change["before"]
            before_tables = before["tables"] if before else {}
            proc.verify_after(pending.site, name, before_tables, after, change["token"])
            if before_tables == after:
                raise proc.ProcedureUnavailable("The procedure produced no changes to the verified record.")
            change["after"] = {
                "created": before["created"] if before else current_time(), "token": change["token"],
                "tables": after, "state": "committed" if after else "removed",
                "operation": pending.operation, "updated": current_time(),
            }

    def commit(self, config):
        with self._lock:
            if not self.pending(config.current_site):
                raise proc.ProcedureUnavailable("There is no valid pending demo transaction to commit.")
            pending = self._pending
            connection = pending.connection
            committing = False
            try:
                if (proc.endpoint(db.oracle_connector(config).config) != pending.endpoint
                        or not connection.transaction_in_progress):
                    raise proc.ProcedureUnavailable("The Oracle session, deployment settings or transaction changed.")
                if self.registry.state(pending.site, pending.deployment) != pending.state:
                    raise proc.ProcedureUnavailable("The durable demo journal changed before commit.")
                pending.state["intent"]["phase"] = "committing"
                self.registry.save(pending.site, pending.deployment, pending.state)
                if monotonic() >= pending.deadline:
                    pending.state["intent"]["phase"] = "pending"
                    raise proc.ProcedureUnavailable("The pending transaction expired before Oracle commit.")
                committing = True
                connection.commit()
                with closing_resource(connection.cursor()) as cursor:
                    cursor.execute("SET TRANSACTION READ ONLY")
                    if not matches(cursor, pending.site, pending.changes, "after"):
                        raise proc.ProcedureUnavailable("Oracle did not confirm the expected committed records.")
                finish(self.registry, pending.site, pending.deployment, pending.state)
                return tuple(map(int, pending.changes))
            except BaseException as exc:
                if committing and isinstance(exc, Exception):
                    raise proc.ProcedureUnavailable(
                        "Commit could not be confirmed. Refresh demo data to reconcile the observed Oracle records."
                    ) from None
                if isinstance(exc, Exception):
                    raise safe_error(exc) from None
                raise
            finally:
                self._abort()

    def _abort(self):
        pending = self._pending
        self._pending = None
        if pending.timer:
            pending.timer.cancel()
        # Never discard an intent after issuing COMMIT. Recovery needs both snapshots.
        try:
            pending.connection.rollback()
            intent = pending.state["intent"]
            if intent and intent["phase"] == "pending":
                actual = self.registry.state(pending.site, pending.deployment)
                stored = actual["intent"]
                if stored and stored["id"] == intent["id"]:
                    actual["intent"] = None
                    self.registry.save(pending.site, pending.deployment, actual)
        except Exception:
            self.notice = "Oracle rollback or registry recovery could not be confirmed. Refresh demo data."
        finally:
            try:
                self._discard(pending.resources)
            except Exception:
                self.notice = "Oracle session cleanup could not be confirmed. Refresh demo data."

    @staticmethod
    def _discard(resources, connection=None):
        try:
            if connection is not None:
                connection.rollback()
        finally:
            resources.close()

    def refresh(self, config):
        with self._lock:
            if self.pending(config.current_site):
                raise proc.ProcedureUnavailable("Finish the pending demo transaction before refreshing.")
            site = config.current_site
            with self.registry.lease(site):
                endpoint = proc.endpoint(db.oracle_connector(config).config)

                def read(cursor):
                    deployment = proc.deployment_identity(cursor, endpoint)
                    state = self.registry.state(site, deployment)
                    notice = reconcile(self.registry, cursor, site, deployment, state)
                    records = verified_status(cursor, site, state)
                    return deployment, records, notice, bool(state["intent"])

                return db.oracle_read(config, read)


def matches(cursor, site, changes, side):
    return all(proc.snapshot(cursor, site, int(key)) == (
        change[side]["tables"] if change[side] else {}) for key, change in changes.items())


def finish(registry, site, deployment, state, *, reconciled=False):
    for key, change in state["intent"]["changes"].items():
        record = change["after"]
        state["records"][key] = {**record, "state": (
            "reconciled" if record["tables"] else "absence-reconciled") if reconciled else record["state"]}
    state["intent"] = None
    registry.save(site, deployment, state)


def reconcile(registry, cursor, site, deployment, state):
    intent = state["intent"]
    if not intent:
        return None
    changes = intent["changes"]
    if intent["phase"] == "pending" and matches(cursor, site, changes, "before"):
        state["intent"] = None
        registry.save(site, deployment, state)
        return "Recovered an abandoned operation. Oracle still shows the pre-operation state."
    if intent["phase"] == "committing" and all(change["after"] for change in changes.values()):
        if matches(cursor, site, changes, "after"):
            finish(registry, site, deployment, state, reconciled=True)
            return "Reconciled an interrupted commit using observed Oracle records. The original commit acknowledgement is unavailable."
    return "Oracle records cannot resolve the journal entry. Demo writes and cleanup remain blocked for this deployment."


def verified_status(cursor, site, state):
    rows = []
    intent = state["intent"]
    ids = set(state["records"]) | (set(intent["changes"]) if intent else set())
    for key in sorted(ids):
        record = state["records"].get(key)
        current = proc.snapshot(cursor, site, int(key))
        blocked = bool(intent and key in intent["changes"])
        authorized = False
        if not blocked:
            try:
                proc.verify_owned(site, record, current)
                authorized = True
            except proc.ProcedureUnavailable:
                pass
        rows.append({"Booking ID": int(key), "Booking exists": any(name.startswith("BOOKING_") for name in current),
                     "Stay details exist": f"STAY_DETAILS_{site}" in current,
                     "Commit status": "Unresolved" if blocked else record["state"],
                     "Cleanup status": "Verified target" if authorized else "Absent" if (
                         not current and record and record["state"] in ("removed", "absence-reconciled")) else "Blocked",
                     "Created (UTC)": record["created"] if record else None,
                     "Last recorded change (UTC)": record["updated"] if record else None})
    return rows
