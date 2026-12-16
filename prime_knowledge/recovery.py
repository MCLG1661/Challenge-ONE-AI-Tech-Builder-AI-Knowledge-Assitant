"""Offline copies only. Stop all writers. Keep the returned digest separately."""
import hashlib
import hmac
import os
from pathlib import Path
import sqlite3
import tempfile
from contextlib import closing

FILES = ("access.db", "auth.db", "docs.db", "memory.db")


def fingerprint(directory):
    digest = hashlib.sha256()
    for name in FILES:
        path = directory / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Expected regular database files")
        with path.open("rb") as stream:
            digest.update(hashlib.file_digest(stream, "sha256").digest())
    return digest.hexdigest()


def _copy(source, destination, expected):
    source, destination = Path(source), Path(destination)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp) / "data"
        stage.mkdir(mode=0o700)
        if expected is not None:
            if {p.name for p in source.iterdir()} != set(FILES):
                raise ValueError("Unexpected backup contents")
            if not hmac.compare_digest(fingerprint(source), expected):
                raise ValueError("Backup integrity failure")
        for name in FILES:
            path = source / name
            if path.is_symlink() or not path.is_file():
                raise ValueError("Missing or invalid database")
            target = stage / name
            target.touch(mode=0o600)
            if expected is None:
                with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as src, \
                     closing(sqlite3.connect(target)) as dst:
                    src.backup(dst)
            else:
                import shutil
                shutil.copyfile(path, target)
        actual = fingerprint(stage)
        if expected is not None and not hmac.compare_digest(actual, expected):
            raise ValueError("Backup changed")
        for name in FILES:
            with closing(sqlite3.connect((stage/name).as_uri()+"?immutable=1", uri=True)) as db:
                if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or \
                        db.execute("PRAGMA foreign_key_check").fetchone():
                    raise ValueError("Database integrity failure")
        os.rename(stage, destination)
        return actual


def backup(source, destination):
    return _copy(source, Path(destination).absolute(), None)


def restore(source, destination, digest):
    if not isinstance(digest, str) or len(digest) != 64:
        raise ValueError("Trusted digest required")
    return _copy(source, Path(destination).absolute(), digest)
