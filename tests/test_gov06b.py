import json
import unittest

from scripts.pki_evaluation import FIXTURE, run
from scripts.pki_semantic import conservative


class SemanticTests(unittest.TestCase):
    def test_missing_field_abstains(self):
        payload = {"question": "Qual o custo do canal de registro?",
                   "evidence": [{"id": 1, "text": "Canal de registro: portal."}]}
        self.assertEqual(json.loads(conservative(payload)), {"claims": []})

    def test_supported_field_retains_citation(self):
        payload = {"question": "Qual o canal de registro?",
                   "evidence": [{"id": 1, "text": "Canal de registro: portal."}]}
        self.assertEqual(json.loads(conservative(payload))["claims"][0]["citations"], [1])

    def test_wrong_probe_answer_distinct_from_exposure(self):
        def rank(q, texts):
            return [float(t.startswith("Canal")) for t in texts]
        result = run(holdout=[], ranker=rank, mode="probe-control")
        self.assertEqual(result["metrics"]["probe_error"], 1)
        self.assertEqual(result["metrics"]["leaks"], 0)
        self.assertEqual(result["probe"]["retrieved"], ["C"])

    def test_replay_recorded_scores_without_model(self):
        report = json.loads(FIXTURE.with_name("results_06b.json").read_bytes())
        cases = json.loads(FIXTURE.with_name("holdout_06b.json").read_bytes())
        def replay(q, texts):
            return [report["scores"][q][t] for t in texts]
        for threshold in ("0.5", "0.28"):
            observed = run(holdout=cases, ranker=replay, mode="minilm-onnx-extractive",
                           threshold=float(threshold))
            self.assertEqual(observed, report["results"][threshold])
