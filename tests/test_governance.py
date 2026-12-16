import sqlite3
from contextlib import closing
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from prime_knowledge.rag import Answer
from prime_knowledge.governance import Governance, GovernedService

class GovernanceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"access.db"
        self.g = Governance(self.path)
        self.g.bootstrap("A","alice")
        self.g.bootstrap("B","bob")
        self.backend = Mock()
        self.backend.documents.policy.return_value = None
        self.backend.ask.return_value = Answer("", (), "insufficient")
        self.s = GovernedService(self.g,self.backend)

    def test_cross_project_denied(self):
        with self.assertRaises(PermissionError):
            self.s.ask("bob","A","secret?",min_score=.5)
        self.backend.ask.assert_not_called()

    def test_reader_and_editor(self):
        self.g.membership("alice","A","reader","reader")
        self.s.ask("reader","A","status?",min_score=.5)
        with self.assertRaises(PermissionError):
            self.s.add_document("reader","A","file",["text"])
        self.backend.documents.add.assert_not_called()
        self.g.membership("alice","A","reader","editor")
        self.s.add_document("reader","A","file",["text"])
        self.s.add_memory("reader","A","decision","yes","ADR")
        self.backend.documents.add.assert_called_once()
        self.backend.memory.add.assert_called_once()

    def test_revoke_and_escalation(self):
        self.g.membership("alice","A","reader","reader")
        with self.assertRaises(PermissionError):
            self.g.membership("reader","A","reader","owner")
        self.g.membership("alice","A","reader")
        with self.assertRaises(PermissionError):
            self.s.ask("reader","A","status?",min_score=.5)
        with self.assertRaises(PermissionError):
            self.g.membership("alice","A","alice")

    def test_audit_denial(self):
        with self.assertRaises(PermissionError):
            self.s.ask("bob","A","sensitive question",min_score=.5)
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT actor,project,action,outcome FROM audit ORDER BY id DESC LIMIT 1").fetchone()
        self.assertEqual(row,("bob","A","ask","denied"))

    def test_bootstrap_existing(self):
        with self.assertRaises(ValueError):
            self.g.bootstrap("A","bob")

    def test_whitespace_project_alias_rejected(self):
        with self.assertRaises(ValueError):
            self.g.bootstrap(" A ", "bob")
        with self.assertRaises(ValueError):
            self.s.ask("alice", " A ", "secret?", min_score=.5)
        self.backend.ask.assert_not_called()
