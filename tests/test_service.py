import json
import tempfile
import unittest
from pathlib import Path
from prime_knowledge.store import DocumentStore
from prime_knowledge.memory import OperationalMemory
from prime_knowledge.service import KnowledgeService

class ServiceTests(unittest.TestCase):
    def test_combined_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            docs = DocumentStore(Path(tmp)/"docs.db")
            mem = OperationalMemory(Path(tmp)/"memory.db")
            docs.add("A","manual",["policy"])
            mem.add("A","decision","approved","ADR-1")
            mem.add("B","decision","secret","ADR-2")
            def rank(q,texts):
                self.assertEqual(set(texts),{"policy","approved"})
                return [.8,.9]
            def generate(prompt):
                self.assertNotIn("secret",prompt)
                return json.dumps({"answer":"approved policy","citations":[1,2]})
            answer = KnowledgeService(docs,mem,rank,generate).ask("A","status?",min_score=.5)
            self.assertEqual(answer.status,"answered")
            self.assertTrue(answer.sources[0].source.startswith("memory:"))
            self.assertTrue(answer.sources[1].source.startswith("document:"))

    def test_empty_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            docs = DocumentStore(Path(tmp)/"docs.db")
            mem = OperationalMemory(Path(tmp)/"memory.db")
            def unexpected(*args):
                self.fail("Provider must not run")
            result = KnowledgeService(docs,mem,unexpected,unexpected).ask("A","status?",min_score=.5)
            self.assertEqual(result.status,"insufficient")
