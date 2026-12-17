import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from prime_knowledge.store import DocumentStore

class StoreTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "docs.sqlite"
        self.store = DocumentStore(self.path)

    def test_versions_and_reopen(self):
        first = self.store.add("A","manual",["old"])
        self.assertEqual(first,self.store.add("A","manual",["old"]))
        second = self.store.add("A","manual",["new","extra"])
        self.assertNotEqual(first,second)
        rows = DocumentStore(self.path).snapshot("A")
        self.assertEqual([r["text"] for r in rows],["new","extra"])
        self.assertEqual(rows[0]["version"],2)

    def test_project_filter(self):
        self.store.add("A","manual",["private"])
        self.store.add("B","manual",["public"])
        self.assertEqual(self.store.snapshot("B")[0]["text"],"public")
        self.assertEqual(self.store.snapshot("C"),[])

    def test_invalid_input(self):
        for chunks in ([],[""],"text"):
            with self.assertRaises(ValueError):
                self.store.add("A","manual",chunks)
        self.assertEqual(self.store.snapshot("A"),[])

    def test_concurrent_duplicate(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            ids = list(pool.map(lambda _: self.store.add("A","manual",["same"]),range(8)))
        self.assertEqual(len(set(ids)),1)
        self.assertEqual(len(self.store.snapshot("A")),1)
