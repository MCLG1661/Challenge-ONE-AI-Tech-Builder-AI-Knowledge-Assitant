"""Compare field selection against the unchanged 0.5 MiniLM baseline."""
from functools import partial
import hashlib
import json
from pathlib import Path
import sys

from prime_knowledge.field_retrieval import select
from scripts.pki_evaluation import FIXTURE, run
from scripts.pki_semantic import MiniLM, REVISION


def compare(directory):
    model = MiniLM(directory)
    old = FIXTURE.with_name("holdout_06b.json").read_bytes()
    new = FIXTURE.with_name("stress_06c.json").read_bytes()
    rows = json.loads(old) + json.loads(new)
    results = {}
    for mode, selector in (("baseline", None), ("exact", select),
                           ("semantic", partial(select, semantic=True))):
        report = run(holdout=rows, selector=selector, ranker=model, threshold=.5, mode=mode)
        report["stress"] = report["validation"][len(json.loads(old)):]
        del report["validation"][len(json.loads(old)):]
        results[mode] = report
    previous = json.loads(FIXTURE.with_name("results_06b.json").read_bytes())["results"]["0.5"]
    for key in ("rows", "challenge", "validation", "probe", "metrics"):
        if previous[key] != results["baseline"][key]:
            raise ValueError("Baseline drift: " + key)
    return dict(revision=REVISION, versions=model.versions, generator="extract",
                stress_sha256=hashlib.sha256(new).hexdigest(), holdout_sha256=hashlib.sha256(old).hexdigest(),
                results=results)


if __name__ == "__main__":
    print(json.dumps(compare(Path(sys.argv[1])), ensure_ascii=False, indent=2))
