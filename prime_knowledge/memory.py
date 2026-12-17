"""Project-scoped operational records. Local trusted operator only; not an auth boundary."""
import sqlite3
import json
from contextlib import closing
from datetime import datetime, timezone

KINDS = frozenset(("decision", "checkpoint", "pending"))

class OperationalMemory:
    def __init__(self, path):
        self.path = str(path)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS records (
                id INTEGER PRIMARY KEY, project TEXT NOT NULL,
                kind TEXT NOT NULL CHECK(kind IN ('decision','checkpoint','pending')),
                content TEXT NOT NULL, source TEXT NOT NULL,
                created_at TEXT NOT NULL)""")
            db.execute("CREATE INDEX IF NOT EXISTS records_project ON records(project, id)")

    def add(self, project, kind, content, source):
        values = (project, content, source)
        if any(not isinstance(v, str) or not v.strip() for v in values):
            raise ValueError("Project, content and source are required")
        if project != project.strip():
            raise ValueError("Noncanonical project")
        if kind not in KINDS:
            raise ValueError("Invalid record kind")
        with closing(sqlite3.connect(self.path)) as db, db:
            cursor = db.execute(
                "INSERT INTO records(project,kind,content,source,created_at) VALUES (?,?,?,?,?)",
                (project.strip(), kind, content.strip(), source.strip(),
                 datetime.now(timezone.utc).isoformat()))
            return cursor.lastrowid

    def list_records(self, project, kind=None, *, allowed=None):
        if not isinstance(project, str) or not project.strip() or project != project.strip():
            raise ValueError("Project is required")
        if kind is not None and kind not in KINDS:
            raise ValueError("Invalid record kind")
        query = "SELECT * FROM records WHERE project = ?"
        params = [project.strip()]
        if allowed is not None:
            query += " AND id IN (SELECT value FROM json_each(?))"
            params.append(json.dumps(allowed))
        if kind is not None:
            query += " AND kind = ?"
            params.append(kind)
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute(query + " ORDER BY id DESC", params)]
