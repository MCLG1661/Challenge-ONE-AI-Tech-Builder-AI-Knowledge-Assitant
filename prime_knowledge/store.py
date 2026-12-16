"""SQLite document snapshots for a trusted local operator; no pickle."""
import hashlib
import json
import sqlite3
from contextlib import closing, contextmanager

class DocumentStore:
    def __init__(self, path):
        self.path = str(path)
        with self.connection() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY, project TEXT NOT NULL,
                name TEXT NOT NULL, digest TEXT NOT NULL,
                version INTEGER NOT NULL,
                UNIQUE(project,name,version), UNIQUE(project,name,digest));
            CREATE TABLE IF NOT EXISTS chunks (
                document_id INTEGER NOT NULL REFERENCES documents(id),
                ordinal INTEGER NOT NULL, text TEXT NOT NULL,
                PRIMARY KEY(document_id,ordinal));
            """)

    @contextmanager
    def connection(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("PRAGMA foreign_keys=ON")
            yield db

    def add(self, project, name, chunks):
        if any(not isinstance(v,str) or not v.strip() for v in (project,name)):
            raise ValueError("Project and name required")
        if project != project.strip():
            raise ValueError("Noncanonical project")
        if isinstance(chunks, str):
            raise ValueError("Expected sequence of chunks")
        chunks = tuple(chunks)
        if not chunks or any(not isinstance(c,str) or not c.strip() for c in chunks):
            raise ValueError("Nonempty chunks required")
        digest = hashlib.sha256(json.dumps(chunks, ensure_ascii=False).encode("utf-8")).hexdigest()
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT id FROM documents WHERE project=? AND name=? AND digest=?",
                             (project,name,digest)).fetchone()
            if old:
                return old[0]
            version = db.execute("SELECT COALESCE(MAX(version),0)+1 FROM documents WHERE project=? AND name=?",
                                 (project,name)).fetchone()[0]
            doc = db.execute("INSERT INTO documents(project,name,digest,version) VALUES(?,?,?,?)",
                             (project,name,digest,version)).lastrowid
            db.executemany("INSERT INTO chunks VALUES(?,?,?)",
                           ((doc,i,c) for i,c in enumerate(chunks,1)))
            return doc

    def snapshot(self, project, *, allowed=None):
        if not isinstance(project,str) or not project.strip() or project != project.strip():
            raise ValueError("Project required")
        with self.connection() as db:
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute("""
                SELECT d.id AS document_id,d.name,d.version,d.digest,c.ordinal,c.text
                FROM documents d JOIN chunks c ON c.document_id=d.id
                WHERE d.project=? AND d.version=(
                    SELECT MAX(v.version) FROM documents v
                    WHERE v.project=d.project AND v.name=d.name)
                AND (? IS NULL OR d.id IN (SELECT value FROM json_each(?)))
                ORDER BY d.id,c.ordinal""",(project, None if allowed is None else 1, json.dumps(allowed)))]
