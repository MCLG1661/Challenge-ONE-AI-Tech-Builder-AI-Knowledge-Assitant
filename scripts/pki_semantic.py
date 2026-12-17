"""Synthetic GOV-06B. No network calls. ONNX weights are supplied separately."""
import hashlib
import json
from pathlib import Path
import sys

from scripts.pki_evaluation import extract, run, words, lexical, FIXTURE

REVISION = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"
HASHES = {
    "model.onnx": "10f7a088420252b26caf819236ca2c9d2987afd0fc06fec7553b542a5655a05a",
    "tokenizer.json": "2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8",
}


class MiniLM:
    def __init__(self, directory):
        import numpy as np
        import onnxruntime as ort
        import tokenizers
        for name, expected in HASHES.items():
            with (directory/name).open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                    raise ValueError("Incorrect model artifact: " + name)
        self.versions = dict(numpy=np.__version__, onnxruntime=ort.__version__,
                             tokenizers=tokenizers.__version__)
        self.tokenizer = tokenizers.Tokenizer.from_file(str(directory/"tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=128)
        self.tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = ort.InferenceSession(str(directory/"model.onnx"), options,
                                            providers=["CPUExecutionProvider"])
        self.cache = {}
        self.observations = {}

    def __call__(self, query, texts):
        import numpy as np
        missing = [t for t in [query, *texts] if t not in self.cache]
        if missing:
            batch = self.tokenizer.encode_batch(missing)
            ids = np.asarray([t.ids for t in batch], dtype=np.int64)
            mask = np.asarray([t.attention_mask for t in batch], dtype=np.int64)
            features = dict(input_ids=ids, attention_mask=mask, token_type_ids=np.zeros_like(ids))
            hidden = self.session.run(None, {i.name:features[i.name] for i in self.session.get_inputs()})[0]
            if hidden.shape != (*ids.shape, 384):
                raise ValueError("Expected multilingual MiniLM token vectors")
            pooled = (hidden * mask[...,None].astype(np.float32)).sum(axis=1)
            vectors = pooled / np.linalg.norm(pooled, axis=1, keepdims=True)
            if not np.isfinite(vectors).all():
                raise ValueError("Nonfinite embedding")
            self.cache.update(zip(missing, vectors))
        scores = [float(np.clip(self.cache[t] @ self.cache[query], -1, 1)) for t in texts]
        self.observations[query] = {t:round(s, 6) for t,s in zip(texts,scores)}
        return scores


def conservative(payload):
    """Experimental abstention for structured field:value records only."""
    keys = set()
    for item in payload["evidence"]:
        keys.update(words(item["text"].partition(":")[0]))
    if not words(payload["question"]) <= keys:
        return json.dumps({"claims": []})
    return extract(payload)


def experiment(directory):
    model = MiniLM(directory)
    results = {}
    sample = FIXTURE.with_name("holdout_06b.json").read_bytes()
    cases = json.loads(sample)
    for cut in (.5, .28):
        results[str(cut)] = run(holdout=cases, ranker=model, generator=extract, threshold=cut,
                                mode="minilm-onnx-extractive")
    def hybrid(q, texts):
        return [max(cosine, overlap) for cosine, overlap in zip(model(q, texts), lexical(q, texts))]
    results["hybrid"] = run(holdout=cases, ranker=hybrid, generator=conservative,
                            threshold=.5, mode="experimental-field-coverage")
    return dict(holdout_sha256=hashlib.sha256(sample).hexdigest(), revision=REVISION, hashes=HASHES, versions=model.versions,
                scores=model.observations, results=results)


if __name__ == "__main__":
    print(json.dumps(experiment(Path(sys.argv[1])), ensure_ascii=False, indent=2))
