"""Only previous reviewed file names influence ranking. Never reuse approvals."""

import sqlite3
import os
import json
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def connect():
    path = Path(os.getenv("REPOPILOT_DB", "reports/pilot.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    try:
        db.execute(
            "CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY,repo TEXT,status TEXT,body TEXT)"
        )
        yield db
        db.commit()
    finally:
        db.close()


def save(report):
    with connect() as db:
        db.execute(
            "INSERT OR REPLACE INTO runs VALUES (?,?,?,?)",
            (report["id"], report["repo"], report["status"], json.dumps(report)),
        )
        db.execute(
            "DELETE FROM runs WHERE rowid NOT IN (SELECT rowid FROM runs ORDER BY rowid DESC LIMIT 100)"
        )


def prior(repo):
    with connect() as db:
        rows = db.execute(
            "SELECT body FROM runs WHERE repo=? AND status IN ('review','published') ORDER BY rowid DESC LIMIT 5",
            (repo,),
        ).fetchall()
        return sorted(
            {k for row in rows for k in json.loads(row[0]).get("changes", {})}
        )


def history():
    with connect() as db:
        return [
            dict(id=k, repo=r, status=s)
            for k, r, s in db.execute(
                "SELECT id,repo,status FROM runs ORDER BY rowid DESC LIMIT 100"
            )
        ]


def read(key):
    with connect() as db:
        row = db.execute("SELECT body FROM runs WHERE id=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None
