"""Local checkpoint for one seller monitor, never credentials."""

import json
import sqlite3
from contextlib import closing, contextmanager
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter

_Rows = dict[str, dict[str, Any]]


@contextmanager
def checkpoint(path: Path, account: int, feedback: bool, rows: _Rows) -> Iterator[_Rows | None]:
    """Atomically merge the current page and yield the previous values for its keys."""
    with closing(sqlite3.connect(path, timeout=3)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS monitor_meta_v1(account INTEGER, feedback INTEGER)")
        meta = db.execute("SELECT account,feedback FROM monitor_meta_v1").fetchone()
        if meta is None:
            db.execute("CREATE TABLE monitor_state_v1(key TEXT PRIMARY KEY, payload TEXT NOT NULL)")
            db.execute("INSERT INTO monitor_meta_v1 VALUES(?,?)", (account, feedback))
        elif meta != (account, feedback):
            raise ValueError("checkpoint account or feedback mode mismatch")
        previous: _Rows = {}
        adapter = TypeAdapter(dict[str, Any])
        for key, row in rows.items():
            old = db.execute("SELECT payload FROM monitor_state_v1 WHERE key=?", (key,)).fetchone()
            if old:
                previous[key] = adapter.validate_json(old[0])
            if previous.get(key) != row:
                db.execute(
                    "INSERT OR REPLACE INTO monitor_state_v1 VALUES(?,?)",
                    (key, json.dumps(row, allow_nan=False)),
                )
        yield previous if meta else None
