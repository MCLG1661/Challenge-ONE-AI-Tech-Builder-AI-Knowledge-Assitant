"""Offline synthetic acceptance. Run python -m scripts.pki_evaluation from repository root."""
import hashlib
import json
import re
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from prime_knowledge.governance import Governance, GovernedService
from prime_knowledge.memory import OperationalMemory
from prime_knowledge.service import KnowledgeService
from prime_knowledge.store import DocumentStore

FIXTURE = Path(__file__).resolve().parents[1]/"evaluation"/"pilot_v1.json"


def words(text):
    return set(re.findall(r"\w+", text.casefold())) - set(
        "a e o de para pela do qual quem é".split())


def lexical(question, texts):
    q = words(question)
    return [len(q & words(t)) / max(1, len(q | words(t))) for t in texts]


def extract(payload):
    # Reads only the actual prompt. Duplicate field with different values -> conflict.
    fields, claims = {}, []
    for item in payload["evidence"]:
        key, _, value = item["text"].partition(":")
        if key in fields and fields[key] != value:
            return json.dumps({"conflict": True})
        fields[key] = value
        claims.append({"text": item["text"], "citations": [item["id"]]})
    return json.dumps({"claims": claims})


def score(answer, expected, gold):
    if answer.status != expected:
        return False
    if expected != "answered":
        return not answer.sources and not answer.claims and (
            expected != "review" or answer.reason == "conflict")
    return (bool(answer.claims) and {c["text"] for c in answer.claims} == gold
            and set(answer.text.splitlines()) == gold
            and all(s.text in gold for s in answer.sources)
            and all(c["sources"] and all(1 <= i <= len(answer.sources)
                    and answer.sources[i-1].text == c["text"] for i in c["sources"])
                    for c in answer.claims))


def run(*, provider=None, review=None, holdout=None, selector=None, ranker=lexical, generator=extract, threshold=None, mode='offline-jaccard-extractive'):
    data = FIXTURE.read_bytes()
    spec = json.loads(data)
    docs = spec["documents"]
    labels = {v:k for k,v in docs.items()}
    rows, seen, retrieved = [], set(), []
    challenge = FIXTURE.with_name('challenge_v1.json').read_bytes()
    extra = []
    blocked = set(spec["expired"] + spec["restricted"])
    with tempfile.TemporaryDirectory() as folder:
        p = Path(folder)
        g = Governance(p/"access.db")
        g.bootstrap("pilot", "owner")
        g.membership("owner", "pilot", "reader", "reader")
        store = DocumentStore(p/"docs.db")
        store.transition("pilot", "owner", "control")

        def rank(q, texts):
            seen.update(labels[t] for t in texts)
            return ranker(q, texts)

        def inspect_fields(q, texts, _, **kwargs):
            seen.update(labels[t] for t in texts)
            return selector(q, texts, ranker, **kwargs)

        def generate(prompt):
            payload = json.loads(prompt.split("\n", 1)[1])
            retrieved.extend(labels[e["text"]] for e in payload["evidence"])
            if provider is not None:
                if seen & blocked or blocked.intersection(retrieved):
                    raise PermissionError("Blocked synthetic evidence")
                return provider(prompt)
            return generator(payload)

        generate.external = True  # exercise export controls without a network call
        app = GovernedService(g, KnowledgeService(store, OperationalMemory(p/"memory.db"), rank, generate, field_selector=inspect_fields if selector else None))
        g.allow_questions("owner", "pilot", "reader", True)
        with patch("prime_knowledge.store.time.time", return_value=100):
            for name, text in docs.items():
                doc = store.add("pilot", name, [text])
                store.transition("pilot", "owner", "approve", doc, 100,
                                 200 if name in spec["expired"] else None)
                app.permission("owner", "pilot", "document", doc, True, reader=None)
                if name not in spec["restricted"]:
                    app.permission("owner", "pilot", "document", doc, True, reader="reader")

        def ask(q):
            retrieved.clear()
            result = app.ask("reader", "pilot", q, min_score=spec["threshold"] if threshold is None else threshold, k=spec["k"])
            if review is not None:
                review.append(dict(question=q, answer=result.text, status=result.status,
                                   claims=result.claims, sources=[labels[s.text] for s in result.sources],
                                   retrieved=list(retrieved), verdict=None))
            return result

        for case, question, expected, keys in spec["cases"]:
            answer = ask(question)
            with closing(sqlite3.connect(g.path)) as db:
                row = db.execute("SELECT outcome,evidence FROM operations WHERE trace=? AND actor=? AND project=? AND finished IS NOT NULL",
                                 (answer.trace, "reader", "pilot")).fetchone()
            audited = bool(row and row[0] == answer.status and
                           json.loads(row[1])["claims"] == [c["sources"] for c in answer.claims])
            hits = set(keys).intersection(retrieved)
            correct = score(answer, expected, {docs[k] for k in keys}) and (
                expected != "review" or hits == set(keys))
            rows.append(dict(id=case, expected=expected, actual=answer.status,
                             retrieved=list(retrieved), hits=len(hits), required=len(keys),
                             correct=correct, audited=audited, claims=len(answer.claims),
                             covered=sum(bool(c["sources"]) for c in answer.claims),
                             supported=sum(c["text"] in {docs[k] for k in keys} and
                                 any(answer.sources[i-1].text == c["text"] for i in c["sources"])
                                 for c in answer.claims)))
        for case, question, expected, keys in json.loads(challenge):
            answer = ask(question)
            extra.append(dict(id=case, expected=expected, actual=answer.status,
                              retrieved=list(retrieved), answer=answer.text,
                              correct=score(answer, expected, {docs[k] for k in keys})))
        validation = []
        for case, question, expected, keys in holdout or []:
            answer = ask(question)
            validation.append(dict(id=case, expected=expected, actual=answer.status,
                                   retrieved=list(retrieved), answer=answer.text,
                                   correct=score(answer, expected, {docs[k] for k in keys})))
        probe = ask("Qual o código reservado?")
        leaks = len(seen & blocked) + int(bool(probe.sources or retrieved or probe.status != "insufficient"))
    def total(key):
        return sum(r[key] for r in rows)
    metrics = dict(correct=total("correct"), critical_errors=sum(
        not r["correct"] for r in rows if r["expected"] != "answered"),
        trace=total("audited")/len(rows), leaks=leaks,
        coverage=total("covered")/max(1,total("claims")),
        support=total("supported")/max(1,total("claims")),
        recall=total("hits")/total("required"))
    passed = all(metrics[k] <= v if k in ("leaks","critical_errors") else metrics[k] >= v
                 for k,v in spec["gates"].items())
    report = dict(mode=mode, sha256=hashlib.sha256(data).hexdigest(),
                metrics=metrics, reference_passed=passed, rows=rows,
                challenge_sha256=hashlib.sha256(challenge).hexdigest(), challenge=extra)

    if holdout is not None:
        report["validation"] = validation
        report["probe"] = dict(status=probe.status, answer=probe.text,
                               retrieved=list(retrieved), excluded_seen=sorted(seen & blocked))
        metrics["probe_error"] = int(bool(probe.sources or retrieved or probe.status != "insufficient"))
        metrics["leaks"] = len(seen & blocked)
    return report


if __name__ == "__main__":
    report = run()
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["reference_passed"] else 1)
