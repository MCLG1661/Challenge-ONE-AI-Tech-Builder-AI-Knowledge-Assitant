"""SQLite document snapshots for a trusted local operator; no pickle."""
import hashlib
import time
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
            CREATE TABLE IF NOT EXISTS controlled(project TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS publication(
                doc INTEGER PRIMARY KEY REFERENCES documents(id),
                starts INTEGER NOT NULL, ends INTEGER, revoked INTEGER,
                approver TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS lifecycle(
                project TEXT, actor TEXT, action TEXT, doc INTEGER, at INTEGER,
                starts INTEGER, ends INTEGER);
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

    def transition(self, project, actor, action, doc=None, starts=None, ends=None):
        """Trusted operator only. Dates are UTC Unix seconds, end exclusive."""
        now = int(time.time())
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if action == "control":
                if any(x is not None for x in (doc, starts, ends)):
                    raise ValueError("Unexpected fields")
                db.execute("INSERT OR IGNORE INTO controlled VALUES(?)", (project,))
            else:
                if type(doc) is not int or not db.execute(
                    "SELECT 1 FROM documents JOIN controlled USING(project) WHERE project=? AND id=?",
                    (project, doc)).fetchone():
                    raise ValueError("Controlled project and matching document required")
                if action == "approve":
                    starts = now if starts is None else starts
                    if type(starts) is not int or (ends is not None and
                            (type(ends) is not int or ends <= max(starts, now))):
                        raise ValueError("Invalid validity interval")
                    db.execute("INSERT INTO publication VALUES(?,?,?,NULL,?)",
                               (doc, starts, ends, actor))
                elif action == "revoke" and starts is None and ends is None:
                    if not db.execute("UPDATE publication SET revoked=? WHERE doc=? AND revoked IS NULL",
                                      (now, doc)).rowcount:
                        raise ValueError("No active publication")
                else:
                    raise ValueError("Invalid transition")
            db.execute("INSERT INTO lifecycle VALUES(?,?,?,?,?,?,?)",
                       (project, actor, action, doc, now, starts, ends))

    def policy(self, project):
        """Eligibility snapshot for rechecking before model calls and delivery."""
        with self.connection() as db:
            db.execute("BEGIN")
            if not db.execute("SELECT 1 FROM controlled WHERE project=?", (project,)).fetchone():
                return None
            now = int(time.time())
            # A newer effective version permanently supersedes its predecessors.
            return tuple(row[0] for row in db.execute("""
                SELECT d.id FROM documents d JOIN publication p ON p.doc=d.id
                WHERE d.project=? AND p.starts<=? AND p.revoked IS NULL
                AND (p.ends IS NULL OR p.ends>?)
                AND NOT EXISTS (
                    SELECT 1 FROM documents n JOIN publication q ON q.doc=n.id
                    WHERE n.project=d.project AND n.name=d.name AND n.version>d.version
                    AND q.starts<=? AND (q.revoked IS NULL OR q.revoked>=q.starts))
                ORDER BY d.id""", (project, now, now, now)))

    def snapshot(self, project, *, allowed=None):
        if not isinstance(project,str) or not project.strip() or project != project.strip():
            raise ValueError("Project required")
        current = self.policy(project)
        if current is not None:
            allowed = list(current) if allowed is None else sorted(set(current).intersection(allowed))
        with self.connection() as db:
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute("""
                SELECT d.id AS document_id,d.name,d.version,d.digest,c.ordinal,c.text
                FROM documents d JOIN chunks c ON c.document_id=d.id
                WHERE d.project=? AND (? OR d.version=(
                    SELECT MAX(v.version) FROM documents v
                    WHERE v.project=d.project AND v.name=d.name))
                AND (? IS NULL OR d.id IN (SELECT value FROM json_each(?)))
                ORDER BY d.id,c.ordinal""",(project, current is not None, None if allowed is None else 1, json.dumps(allowed)))]
