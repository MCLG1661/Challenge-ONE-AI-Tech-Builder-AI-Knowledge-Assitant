"""Authorization facade. Actor must come from a trusted authentication layer."""
import sqlite3
import json
import uuid
from dataclasses import replace
from .rag import Answer
from contextlib import closing
from datetime import datetime, timezone

ROLES = {"reader": {"ask"}, "editor": {"ask","document","memory"},
         "owner": {"ask","document","memory","grant","revoke"}}

class Governance:
    def __init__(self,path):
        self.path = str(path)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS memberships(
                project TEXT NOT NULL, actor TEXT NOT NULL, role TEXT NOT NULL,
                PRIMARY KEY(project,actor));
            CREATE TABLE IF NOT EXISTS operations(
                trace TEXT PRIMARY KEY, project TEXT, actor TEXT, outcome TEXT,
                created TEXT, finished TEXT, evidence TEXT, reason TEXT,
                reviewer TEXT, decision TEXT, decided TEXT);
            CREATE TABLE IF NOT EXISTS sensitive(
                project TEXT, phrase TEXT, PRIMARY KEY(project,phrase));
            CREATE TABLE IF NOT EXISTS permissions(
                project TEXT, subject TEXT, purpose TEXT, kind TEXT, resource INTEGER,
                PRIMARY KEY(project,subject,purpose,kind,resource));
            CREATE TABLE IF NOT EXISTS audit(
                id INTEGER PRIMARY KEY, actor TEXT NOT NULL, project TEXT NOT NULL,
                action TEXT NOT NULL, outcome TEXT NOT NULL, timestamp TEXT NOT NULL);
            """)

    def bootstrap(self,project,owner):
        """Trusted administrative provisioning only; never expose as public endpoint."""
        self.validate(project,owner)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM memberships WHERE project=?",(project,)).fetchone():
                raise ValueError("Project already provisioned")
            db.execute("INSERT INTO memberships VALUES(?,?,?)",(project,owner,"owner"))
            self.log(db,owner,project,"bootstrap","allowed")

    @staticmethod
    def validate(*values):
        if any(not isinstance(v,str) or not v.strip() or v != v.strip() for v in values):
            raise ValueError("Nonempty identifiers required")

    @staticmethod
    def log(db,actor,project,action,outcome):
        db.execute("INSERT INTO audit(actor,project,action,outcome,timestamp) VALUES(?,?,?,?,?)",
                   (actor,project,action,outcome,datetime.now(timezone.utc).isoformat()))

    def allowed(self,db,actor,project,action):
        row = db.execute("SELECT role FROM memberships WHERE project=? AND actor=?",
                         (project,actor)).fetchone()
        return bool(row and action in ROLES.get(row[0],set()))

    def require(self,actor,project,action):
        self.validate(actor,project,action)
        with closing(sqlite3.connect(self.path)) as db, db:
            allowed = self.allowed(db,actor,project,action)
            self.log(db,actor,project,action,"allowed" if allowed else "denied")
        if not allowed:
            raise PermissionError("Access denied")

    def membership(self,actor,project,target,role=None):
        self.validate(actor,project,target)
        if role is not None and role not in ROLES:
            raise ValueError("Invalid role")
        action = "grant" if role is not None else "revoke"
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            allowed = self.allowed(db,actor,project,action) and actor != target
            if allowed:
                if role is None:
                    db.execute("DELETE FROM permissions WHERE project=? AND subject=?",
                               (project,target))
                    db.execute("DELETE FROM memberships WHERE project=? AND actor=?",(project,target))
                else:
                    db.execute("INSERT INTO memberships VALUES(?,?,?) ON CONFLICT(project,actor) DO UPDATE SET role=excluded.role",(project,target,role))
            self.log(db,actor,project,action,"allowed" if allowed else "denied")
        if not allowed:
            raise PermissionError("Access denied")

    def _permission(self, actor, project, subject, purpose, kind, resource, enable):
        self.validate(actor, project)
        if purpose != "export":
            self.validate(subject)
        if type(enable) is not bool:
            raise ValueError("Boolean required")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            allowed = self.allowed(db, actor, project, "grant") and (
                purpose == "export" or self.allowed(db, subject, project, "ask"))
            if allowed:
                sql = ("INSERT OR IGNORE INTO permissions VALUES(?,?,?,?,?)" if enable else
                       "DELETE FROM permissions WHERE project=? AND subject=? AND purpose=? AND kind=? AND resource=?")
                db.execute(sql, (project, subject, purpose, kind, resource))
            self.log(db, actor, project, f"{purpose}:{kind}:{resource}:{subject}:{enable}",
                     "allowed" if allowed else "denied")
        if not allowed:
            raise PermissionError("Access denied")

    def allow_questions(self, actor, project, subject, enable):
        """Explicit approval to send this member's questions to Gemini."""
        self._permission(actor, project, subject, "question", "project", 0, enable)

    def scope(self, actor, project, external):
        self.require(actor, project, "ask")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN")
            owner = self.allowed(db, actor, project, "grant")
            rows = set(db.execute("SELECT subject,purpose,kind,resource FROM permissions "
                                  "WHERE project=? AND subject IN (?, '')", (project, actor)))
            if external and (actor, "question", "project", 0) not in rows:
                raise PermissionError("External questions disabled")
            def ids(kind):
                if owner and not external:
                    return None
                return sorted(i for _, _, k, i in rows if k == kind
                              and (owner or (actor, "read", k, i) in rows)
                              and (not external or ("", "export", k, i) in rows))
            return ids("document"), ids("memory")


    def refer_phrase(self, owner, project, phrase):
        self.require(owner, project, "grant")
        self.validate(phrase)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT OR IGNORE INTO sensitive VALUES(?,?)", (project, phrase.casefold()))
            self.log(db, owner, project, "review-rule", "added")

    def start(self, trace, actor, project, question):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO operations(trace,project,actor,outcome,created) VALUES(?,?,?,?,?)",
                       (trace, project, actor, "started", datetime.now(timezone.utc).isoformat()))
            return any(row[0] in question.casefold() for row in db.execute(
                "SELECT phrase FROM sensitive WHERE project=?", (project,)))

    def finish(self, trace, result):
        evidence = []
        if result:
            for source in result.sources:
                kind, resource, _ = source.source.split(":", 2)
                evidence.append([kind, int(resource), source.chunk])
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE operations SET outcome=?,finished=?,evidence=?,reason=? WHERE trace=?",
                       (result.status if result else "failed", datetime.now(timezone.utc).isoformat(),
                        json.dumps({"sources": evidence, "claims": [c["sources"] for c in result.claims] if result else []}), result.reason if result else "", trace))

    def pending(self, reviewer, project):
        self.require(reviewer, project, "grant")
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute("""
                SELECT trace,actor,reason,created FROM operations
                WHERE project=? AND outcome='review' AND decision IS NULL
                ORDER BY created""", (project,))]

    def decide(self, reviewer, project, trace, decision):
        if decision not in ("approved", "rejected", "corrected"):
            raise ValueError("Invalid decision")
        self.require(reviewer, project, "grant")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if not self.allowed(db, reviewer, project, "grant") or not db.execute("""
                UPDATE operations SET reviewer=?, decision=?, decided=?
                WHERE project=? AND trace=? AND actor<>? AND outcome='review' AND decision IS NULL
                """, (reviewer, decision, datetime.now(timezone.utc).isoformat(),
                      project, trace, reviewer)).rowcount:
                raise PermissionError("Review unavailable")
            self.log(db, reviewer, project, "review:"+trace, decision)


class GovernedService:
    def __init__(self,governance,service):
        self.governance = governance
        self.service = service

    def ask(self,actor,project,question,**settings):
        external = getattr(self.service.generate, "external", False) is True
        self.governance.require(actor, project, "ask")
        if not isinstance(question, str) or not question.strip():
            raise ValueError("Missing question")
        trace = uuid.uuid4().hex
        sensitive = self.governance.start(trace, actor, project, question)
        try:
            if sensitive:
                result = self._review(settings, "sensitive")
            else:
                result = self._query(actor, project, question, external, settings)
            result = replace(result, trace=trace)
        except Exception:
            self.governance.finish(trace, None)
            raise
        self.governance.finish(trace, result)
        return result

    @staticmethod
    def _review(settings, reason):
        text = ("Human review required" if settings.get("language") == "EN"
                else "Revisão humana necessária")
        return Answer(text, (), "review", reason=reason)

    def _query(self, actor, project, question, external, settings):
        scope = self.governance.scope(actor, project, external)
        current = self.service.documents.policy(project)
        strict = current is not None
        visible = (scope[0], []) if strict else scope

        def check():
            if (self.governance.scope(actor, project, external) != scope or
                    self.service.documents.policy(project) != current):
                raise PermissionError("Eligibility changed")

        result = self.service.ask(project, question, scope=visible, check=check,
                                  strict=strict, **settings)
        check()
        if not isinstance(result, Answer):
            raise TypeError("Invalid service result")
        if result.status == "conflict":
            return self._review(settings, "conflict")
        return result

    def permission(self, actor, project, kind, resource, enable, *, reader):
        """Trusted administration. Explicit reader=None means approval for Gemini export."""
        self.governance.require(actor, project, "grant")
        if type(resource) is not int or resource <= 0:
            raise ValueError("Invalid resource")
        if kind == "document":
            store, table = self.service.documents, "documents"
        elif kind == "memory":
            store, table = self.service.memory, "records"
        else:
            raise ValueError("Unknown kind")
        with closing(sqlite3.connect(store.path)) as db:
            if not db.execute(f"SELECT 1 FROM {table} WHERE project=? AND id=?",
                              (project, resource)).fetchone():
                raise ValueError("Unknown resource")
        export = reader is None
        self.governance._permission(actor, project, "" if export else reader,
                                    "export" if export else "read", kind, resource, enable)

    def add_document(self,actor,project,name,chunks):
        self.governance.require(actor,project,"document")
        return self.service.documents.add(project,name,chunks)

    def add_memory(self,actor,project,kind,content,source):
        self.governance.require(actor,project,"memory")
        return self.service.memory.add(project,kind,content,source)
