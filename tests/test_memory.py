import tempfile
import unittest
from pathlib import Path
from prime_knowledge.memory import OperationalMemory

class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "memory.sqlite"
        self.memory = OperationalMemory(self.path)

    def test_persistence_and_filtering(self):
        self.memory.add("A", "decision", "Use SQLite", "ADR-1")
        self.memory.add("A", "pending", "Run tests", "CP-1")
        self.memory.add("B", "decision", "Other project", "ADR-2")
        reopened = OperationalMemory(self.path)
        self.assertEqual(len(reopened.list_records("A")), 2)
        self.assertEqual(reopened.list_records("A", "decision")[0]["source"], "ADR-1")
        self.assertEqual(reopened.list_records("A")[0]["kind"], "pending")
        self.assertEqual(reopened.list_records("B")[0]["content"], "Other project")
        self.assertEqual(reopened.list_records("C"), [])

    def test_invalid_records(self):
        for args in [("", "decision", "x", "y"), ("A", "unknown", "x", "y"),
                     ("A", "pending", "", "y"), ("A", "checkpoint", "x", "")]:
            with self.assertRaises(ValueError):
                self.memory.add(*args)
        self.assertEqual(self.memory.list_records("A"), [])

    def test_literal_project(self):
        self.memory.add("A", "checkpoint", "Ready", "CP-1")
        self.assertEqual(self.memory.list_records("' OR 1=1 --"), [])

if __name__ == "__main__":
    unittest.main()
