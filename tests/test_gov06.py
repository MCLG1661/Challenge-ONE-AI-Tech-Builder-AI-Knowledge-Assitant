import json
import unittest

from prime_knowledge.rag import Answer, Passage
from scripts.pki_evaluation import FIXTURE, run, score


class EvaluationTests(unittest.TestCase):
    def test_frozen_reference(self):
        report = run()
        self.assertEqual(report["sha256"], "203fa1aff0b475e7810ef63b59497e7ed077a5f1b80d87edb13e89f417e8c9b4")
        self.assertTrue(report["reference_passed"])
        self.assertEqual(len(report["rows"]), 15)
        self.assertEqual(len(report["challenge"]), 6)
        self.assertEqual(report, json.loads(FIXTURE.with_name("results_v1.json").read_text(encoding="utf8")))

    def test_wrong_evidence(self):
        result = Answer("A", (Passage("wrong", 1, "B", .9),), "answered",
                        ({"text":"A","sources":[1]},))
        self.assertFalse(score(result, "answered", {"A"}))

    def test_incomplete_multi_source(self):
        result = Answer("A", (Passage("one", 1, "A", .9),), "answered",
                        ({"text":"A","sources":[1]},))
        self.assertFalse(score(result, "answered", {"A","B"}))

    def test_unsupported_response(self):
        self.assertFalse(score(Answer("guess", (), "answered"), "insufficient", set()))

    def test_unrelated_review(self):
        self.assertFalse(score(Answer("review", (), "review", reason="sensitive"), "review", set()))
