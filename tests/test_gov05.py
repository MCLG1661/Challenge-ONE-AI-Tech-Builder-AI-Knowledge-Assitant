import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock, patch

from prime_knowledge.governance import Governance, GovernedService
from prime_knowledge.memory import OperationalMemory
from prime_knowledge.service import KnowledgeService
from prime_knowledge.store import DocumentStore


class Controlled(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.g = Governance(root/"access.db")
        self.g.bootstrap("A", "owner")
        self.g.membership("owner", "A", "r", "reader")
        self.docs = DocumentStore(root/"docs.db")
        self.mem = OperationalMemory(root/"memory.db")
        self.mem.add("A", "decision", "unapproved", "note")
        self.rank = Mock(side_effect=lambda q, t: [.9]*len(t))
        self.generate = Mock(return_value='{"claims":[{"text":"policy","citations":[1]}]}')
        self.app = GovernedService(self.g, KnowledgeService(
            self.docs, self.mem, self.rank, self.generate))
        self.d = self.docs.add("A", "manual", ["secret fragment", "second"])
        self.change("control")

    def change(self, action, *args):
        self.docs.transition("A", "owner", action, *args)

    def ask(self, actor="owner"):
        return self.app.ask(actor, "A", "private question", min_score=.5)

    def record(self):
        with closing(sqlite3.connect(self.g.path)) as db:
            db.row_factory = sqlite3.Row
            return dict(db.execute("SELECT * FROM operations ORDER BY rowid DESC LIMIT 1").fetchone())

    def test_draft_and_memory_excluded(self):
        self.assertEqual(self.ask().status, "insufficient")
        self.rank.assert_not_called()
        self.generate.assert_not_called()

    def test_publication_does_not_grant_access(self):
        self.change("approve", self.d)
        self.assertEqual(self.ask("r").status, "insufficient")
        self.app.permission("owner", "A", "document", self.d, True, reader="r")
        self.assertEqual(self.ask("r").status, "answered")

    def test_dates_and_no_resurrection(self):
        with patch("prime_knowledge.store.time.time", return_value=10):
            self.change("approve", self.d)
            new = self.docs.add("A", "manual", ["new"])
            self.change("approve", new, 20, 30)
            self.assertEqual(self.docs.policy("A"), (self.d,))
            self.assertEqual(self.ask().sources[0].text, "secret fragment")
        with patch("prime_knowledge.store.time.time", return_value=20):
            self.assertEqual(self.ask().sources[0].text, "new")
        with patch("prime_knowledge.store.time.time", return_value=30):
            self.assertEqual(self.ask().status, "insufficient")

    def test_invalid_window(self):
        with self.assertRaises(ValueError):
            self.change("approve", self.d, 20, 10)

    def test_foreign_version(self):
        with self.assertRaises(ValueError):
            self.change("approve", self.docs.add("B", "other", ["x"]))

    def test_claim_mapping(self):
        self.change("approve", self.d)
        self.generate.return_value = json.dumps({"claims":[
            {"text":"one", "citations":[2]}, {"text":"two", "citations":[1,2]}]})
        answer = self.ask()
        self.assertEqual(answer.sources[0].chunk, 2)
        self.assertEqual(answer.claims[1]["sources"], [1,2])
        row = self.record()
        self.assertEqual(row["trace"], answer.trace)
        self.assertEqual(json.loads(row["evidence"])["claims"], [[1],[1,2]])
        for secret in ("private question", "secret fragment", "one"):
            self.assertNotIn(secret, json.dumps(row))

    def test_no_partial_unsupported_claim(self):
        self.change("approve", self.d)
        for invalid in ([], [True], [3]):
            self.generate.return_value = json.dumps({"claims":[
                {"text":"ok","citations":[1]}, {"text":"bad","citations":invalid}]})
            self.assertEqual(self.ask().status, "insufficient")

    def test_legacy_answer_in_controlled_project(self):
        self.change("approve", self.d)
        self.generate.return_value = '{"answer":"legacy","citations":[1]}'
        self.assertEqual(self.ask().status, "insufficient")

    def test_conflict(self):
        self.change("approve", self.d)
        self.generate.return_value = '{"conflict":true,"answer":"unsafe"}'
        result = self.ask()
        self.assertEqual(result.status, "review")
        self.assertEqual(result.sources, ())
        self.assertNotIn("unsafe", result.text)

    def test_sensitive_and_review(self):
        self.g.refer_phrase("owner", "A", "PRIVATE")
        result = self.ask("r")
        self.assertEqual(result.status, "review")
        self.generate.assert_not_called()
        self.rank.assert_not_called()
        with self.assertRaises(PermissionError):
            self.g.decide("r", "A", result.trace, "approved")
        self.assertEqual(self.g.pending("owner", "A")[0]["trace"], result.trace)
        self.g.decide("owner", "A", result.trace, "rejected")
        self.assertEqual(self.g.pending("owner", "A"), [])
        self.assertEqual(self.record()["decision"], "rejected")
        with self.assertRaises(PermissionError):
            self.g.decide("owner", "A", result.trace, "approved")

    def test_self_review(self):
        self.g.refer_phrase("owner", "A", "private")
        with self.assertRaises(PermissionError):
            self.g.decide("owner", "A", self.ask().trace, "approved")

    def test_revoked_during_rank(self):
        self.change("approve", self.d)
        def revoke(q, texts):
            self.change("revoke", self.d)
            return [.9]*len(texts)
        self.rank.side_effect = revoke
        with self.assertRaises(PermissionError):
            self.ask()
        self.generate.assert_not_called()
        self.assertEqual(self.record()["outcome"], "failed")
