import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from prime_knowledge.auth import TokenAuth
from prime_knowledge.governance import Governance, GovernedService
from prime_knowledge.memory import OperationalMemory
from prime_knowledge.providers import gemini_generator
from prime_knowledge.recovery import backup, restore
from prime_knowledge.service import KnowledgeService
from prime_knowledge.store import DocumentStore


class Pilot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.p = self.root / "live"
        self.p.mkdir()
        TokenAuth(self.p / "auth.db")
        self.g = Governance(self.p / "access.db")
        self.g.bootstrap("A", "owner")
        self.g.membership("owner", "A", "r", "reader")
        self.client = Mock()
        self.send = self.client.models.generate_content
        self.send.return_value.text = '{"answer":"yes","citations":[1]}'
        self.rank = Mock(side_effect=lambda q, t: [.9]*len(t))
        self.service = KnowledgeService(DocumentStore(self.p/"docs.db"),
                                        OperationalMemory(self.p/"memory.db"),
                                        self.rank, gemini_generator(self.client, ["fake"]))
        self.s = GovernedService(self.g, self.service)
        self.d = self.s.add_document("owner", "A", "manual", ["doc"])
        self.m = self.s.add_memory("owner", "A", "decision", "memo", "ref")

    def ask(self):
        return self.s.ask("r", "A", "query", min_score=.5)

    def permit(self, kind="document", reader="r"):
        self.s.permission("owner", "A", kind, self.d if kind=="document" else self.m,
                          True, reader=reader)

    def questions(self):
        self.g.allow_questions("owner", "A", "r", True)

    def test_external_default(self):
        with self.assertRaises(PermissionError):
            self.ask()
        self.send.assert_not_called()
        self.rank.assert_not_called()

    def test_intersection(self):
        self.questions()
        self.permit()
        self.permit("memory", None)
        self.assertEqual(self.ask().status, "insufficient")
        self.rank.assert_not_called()
        self.send.assert_not_called()

    def test_memory_only(self):
        self.questions()
        self.permit("memory")
        self.permit("memory", None)
        self.assertEqual(self.ask().status, "answered")
        self.rank.assert_called_once_with("query", ["memo"])
        self.assertNotIn("doc", self.send.call_args.kwargs["contents"])

    def test_version_requires_fresh_approval(self):
        self.questions()
        self.permit()
        self.permit(reader=None)
        self.assertEqual(self.ask().status, "answered")
        self.s.add_document("owner", "A", "manual", ["replacement"])
        self.assertEqual(self.ask().status, "insufficient")
        self.send.assert_called_once()

    def test_no_self_grant(self):
        with self.assertRaises(PermissionError):
            self.s.permission("r", "A", "document", self.d, True, reader="r")

    def test_wrong_project(self):
        self.g.bootstrap("B", "owner")
        with self.assertRaises(ValueError):
            self.s.permission("owner", "B", "document", self.d, True, reader="owner")

    def test_rejoin(self):
        self.questions()
        self.permit()
        self.permit(reader=None)
        self.g.membership("owner", "A", "r")
        self.g.membership("owner", "A", "r", "reader")
        self.questions()
        self.assertEqual(self.ask().status, "insufficient")

    def test_revoke_during_rank(self):
        self.questions()
        self.permit()
        self.permit(reader=None)
        def revoke(q, texts):
            self.g.allow_questions("owner", "A", "r", False)
            return [.9]
        self.rank.side_effect = revoke
        with self.assertRaises(PermissionError):
            self.ask()
        self.send.assert_not_called()

    def test_restore(self):
        self.permit()
        dest = self.root/"restored"
        key = backup(self.p, self.root/"copy")
        restore(self.root/"copy", dest, key)
        self.assertEqual(Governance(dest/"access.db").scope("r","A",False), ([self.d], []))
        self.assertEqual(DocumentStore(dest/"docs.db").snapshot("A")[0]["text"], "doc")
        self.assertEqual(OperationalMemory(dest/"memory.db").list_records("A")[0]["content"], "memo")
        with self.assertRaises(FileExistsError):
            restore(self.root/"copy", self.p, key)

    def test_modified_backup(self):
        key = backup(self.p, self.root/"copy")
        (self.root/"copy"/"auth.db").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            restore(self.root/"copy", self.root/"bad", key)
        self.assertFalse((self.root/"bad").exists())

    def test_operator_cli(self):
        from unittest.mock import patch
        from prime_knowledge.runtime import main
        def policy(*args):
            with patch("sys.argv", ["runtime","--data",str(self.p),"policy","A","owner",*args]):
                main()
        item = ["--kind","document","--resource",str(self.d)]
        policy("allow","questions","--member","r")
        policy("allow","read","--member","r",*item)
        self.assertEqual(self.ask().status, "insufficient")
        policy("allow","export",*item)
        self.assertEqual(self.ask().status, "answered")
        policy("deny","export",*item)
        self.assertEqual(self.ask().status, "insufficient")

    def test_local_reader(self):
        self.service.generate = lambda prompt: '{"answer":"yes","citations":[1]}'
        self.assertEqual(self.ask().status, "insufficient")
        self.permit()
        self.assertEqual(self.ask().status, "answered")
        self.rank.assert_called_once_with("query", ["doc"])
