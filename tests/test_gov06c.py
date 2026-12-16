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

    def test_fee_is_not_a_limit(self):
        rank = Mock()
        self.assertEqual(select("Qual a taxa?", ["Limite: 200"], rank, threshold=.5,
                                limit=5, semantic=True, intent_filter=True), {})
        rank.assert_not_called()

    def test_registration_channel_excludes_deadline(self):
        rank = Mock(return_value=[.72])
        result = select("Onde registro o pedido?", ["Prazo: amanhã", "Canal: portal"],
                        rank, threshold=.5, limit=5, semantic=True, intent_filter=True)
        self.assertEqual(result, {1: .72})
        self.assertEqual(rank.call_args.args[1], ["canal"])

    def test_location_is_not_registration(self):
        rank = Mock(return_value=[.1])
        self.assertEqual(select("Onde está a sede?", ["Canal: portal"], rank, threshold=.5,
                                limit=5, semantic=True, intent_filter=True), {})
        self.assertEqual(rank.call_args.args[0], "Onde está a sede")


class ProviderPreflightTests(unittest.TestCase):
    def test_missing_credential_stops_before_client_creation(self):
        from unittest.mock import patch
        from scripts.pki_intent import integrated
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaisesRegex(SystemExit, "GEMINI_API_KEY"):
                integrated(None, True, 31)

    def test_invalid_call_cap(self):
        from scripts.pki_intent import integrated
        for cap in (0, -1, 53):
            with self.assertRaisesRegex(ValueError, "Call cap"):
                integrated(None, False, cap)

    def test_changed_fixture_stops_before_client_creation(self):
        from unittest.mock import patch
        from scripts.pki_intent import integrated
        with patch("pathlib.Path.read_bytes", return_value=b"changed"):
            with self.assertRaisesRegex(ValueError, "Synthetic fixture changed"):
                integrated(None, False, 31)
