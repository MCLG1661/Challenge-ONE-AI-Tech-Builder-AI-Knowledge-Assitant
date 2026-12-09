import unittest
import json
from prime_knowledge.rag import Passage, answer_question

class RagTests(unittest.TestCase):
    def setUp(self):
        self.passages = [Passage("manual.pdf", 1, "Policy A", .8),
                         Passage("old.pdf", 2, "Policy B", .2)]
        self.retrieve = lambda q, k: self.passages

    def test_grounded_answer(self):
        def generate(prompt):
            self.assertIn("Policy A", prompt)
            self.assertNotIn("Policy B", prompt)
            return json.dumps({"answer": "Policy A", "citations": [1, 1]})
        result = answer_question("Policy?", self.retrieve, generate, min_score=.5)
        self.assertEqual(result.status, "answered")
        self.assertEqual(result.sources, (self.passages[0],))

    def test_no_relevant_evidence(self):
        def generate(prompt):
            self.fail("Generation must not run")
        result = answer_question("Policy?", self.retrieve, generate, min_score=.9)
        self.assertEqual(result.status, "insufficient")

    def test_invalid_citations(self):
        for citations in ([2], [True], [], ["1"], None):
            result = answer_question("Policy?", self.retrieve,
                lambda p: json.dumps({"answer": "Unsupported", "citations": citations}),
                min_score=.5)
            self.assertEqual(result.status, "insufficient")

    def test_malformed_response(self):
        result = answer_question("Policy?", self.retrieve, lambda p: "not JSON", min_score=.5)
        self.assertEqual(result.status, "insufficient")

    def test_invalid_settings(self):
        for score in (float("nan"), 2, -2):
            with self.assertRaises(ValueError):
                answer_question("Policy?", self.retrieve, lambda p: "", min_score=score)
