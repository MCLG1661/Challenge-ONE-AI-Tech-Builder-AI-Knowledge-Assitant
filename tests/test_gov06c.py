import unittest
from unittest.mock import Mock
from prime_knowledge.field_retrieval import select
from prime_knowledge.service import KnowledgeService


class FieldTests(unittest.TestCase):
    def choose(self, question, records, scores=(), limit=5):
        return select(question, records, lambda q, fields: scores,
                      threshold=.5, limit=limit, semantic=True)

    def test_compound(self):
        self.assertEqual(self.choose("Qual o prazo e o canal?", ["Canal: site", "Prazo: hoje"]),
                         {1: 1., 0: 1.})

    def test_missing_component(self):
        self.assertEqual(self.choose("Qual o prazo e o custo?", ["Prazo: hoje"], [.2]), {})

    def test_attribute_mismatch(self):
        self.assertEqual(self.choose("Qual o custo do canal?", ["Canal: site"], [.99]), {})

    def test_keep_disagreement_or_abstain(self):
        rows = ["Taxa: 2", "Taxa: 3"]
        self.assertEqual(len(self.choose("Taxa?", rows)), 2)
        self.assertEqual(self.choose("Taxa?", rows, limit=1), {})

    def test_ambiguous_or_invalid_rank(self):
        for scores in ([.88,.84], [float("nan"),.9], [.9], [.49,.1]):
            self.assertEqual(self.choose("Onde?", ["Local: sala", "Canal: site"], scores), {})

    def test_malformed_records(self):
        self.assertEqual(self.choose("Canal?", ["Canal:", "Canal: A\nTaxa: 2", "Canal"]), {})

    def test_single_winner(self):
        self.assertEqual(self.choose("Onde?", ["Local: sala", "Canal: site"], [.9,.2]), {0:.9})

    def test_partial_generation(self):
        docs = Mock()
        docs.snapshot.return_value = [
            dict(document_id=1, name="policy", version=1, ordinal=i, text=t)
            for i,t in enumerate(["Prazo: hoje", "Canal: site"], 1)]
        memory = Mock()
        memory.list_records.return_value = []
        generate = Mock(return_value='{"claims":[{"text":"Prazo: hoje","citations":[1]}]}')
        service = KnowledgeService(docs, memory, Mock(), generate, field_selector=select)
        result = service.ask("A", "Qual o prazo e o canal?", min_score=.5, strict=True)
        self.assertEqual(result.reason, "incomplete_citations")
        self.assertFalse(result.sources)
        generate.assert_called_once()
