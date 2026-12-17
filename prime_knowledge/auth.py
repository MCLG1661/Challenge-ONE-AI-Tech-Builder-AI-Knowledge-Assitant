"""Administrative token provisioning; use TLS for remote transport."""
import hashlib
import secrets
import sqlite3
import time
from contextlib import closing

class TokenAuth:
    def __init__(self,path):
        self.path = str(path)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS tokens (digest TEXT PRIMARY KEY, actor TEXT NOT NULL, expires REAL NOT NULL)")

    @staticmethod
    def digest(token):
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def issue(self,actor,ttl=86400):
        if not isinstance(actor,str) or not actor.strip() or actor != actor.strip() or type(ttl) is not int or not 1 <= ttl <= 2592000:
            raise ValueError("Invalid credential settings")
        token = secrets.token_urlsafe(32)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO tokens VALUES(?,?,?)",(self.digest(token),actor,time.time()+ttl))
        return token

    def authenticate(self,header):
        if not isinstance(header,str) or not header.startswith("Bearer ") or len(header)>256:
            raise PermissionError("Invalid credentials")
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT actor FROM tokens WHERE digest=? AND expires>?",
                             (self.digest(header[7:]),time.time())).fetchone()
        if not row:
            raise PermissionError("Invalid credentials")
        return row[0]

    def revoke(self,token):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DELETE FROM tokens WHERE digest=?",(self.digest(token),))
