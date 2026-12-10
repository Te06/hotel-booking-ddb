"""Durable, local journal for the Oracle demo transactions."""

import json
import os
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from ui.database import DatabaseUnavailable

RUNTIME = Path(__file__).resolve().parent / ".runtime"


class Registry:
    def __init__(self, directory=RUNTIME):
        self.directory = directory

    @contextmanager
    def connect(self):
        try:
            self.directory.mkdir(mode=0o700, exist_ok=True)
            with closing(sqlite3.connect(self.directory / "demo.sqlite3", timeout=5)) as conn:
                conn.execute("PRAGMA synchronous = FULL")
                with conn:
                    conn.execute("CREATE TABLE IF NOT EXISTS journals "
                                 "(site INTEGER, deployment TEXT, document TEXT NOT NULL, "
                                 "PRIMARY KEY (site, deployment))")
                    yield conn
        except (OSError, sqlite3.Error, json.JSONDecodeError):
            raise DatabaseUnavailable("The local demo registry could not be read or updated.") from None

    @contextmanager
    def lease(self, site):
        """Serialize pending writers and recovery across sessions and processes."""
        try:
            self.directory.mkdir(mode=0o700, exist_ok=True)
            stream = (self.directory / f"site-{site}.lock").open("a+b")
            with stream:
                if stream.tell() == 0:
                    stream.write(b"\0")
                    stream.flush()
                stream.seek(0)
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                # Closing the descriptor releases the OS lock, including after process exit.
                yield
        except OSError:
            raise DatabaseUnavailable("A demo transaction is already active at this site or its lock is unavailable.") from None

    def state(self, site, deployment):
        with self.connect() as conn:
            result = conn.execute("SELECT document FROM journals WHERE site=? AND deployment=?",
                                  (site, deployment)).fetchone()
            return json.loads(result[0]) if result else {"records": {}, "intent": None}

    def save(self, site, deployment, state):
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO journals VALUES (?, ?, ?) ON CONFLICT(site, deployment) "
                "DO UPDATE SET document=excluded.document",
                (site, deployment, json.dumps(state, sort_keys=True)),
            )

    def summaries(self):
        if not (self.directory / "demo.sqlite3").exists():
            return []
        with self.connect() as conn:
            return [(site, deployment, json.loads(document)) for site, deployment, document in
                    conn.execute("SELECT site, deployment, document FROM journals ORDER BY site")]
