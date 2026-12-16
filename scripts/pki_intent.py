"""Compare the pilot vocabulary with unchanged GOV-06C semantic selection."""
import hashlib
import json
from functools import partial
from pathlib import Path

from prime_knowledge.field_retrieval import select
from scripts.pki_evaluation import FIXTURE, run
from scripts.pki_semantic import MiniLM, REVISION


def evaluate(directory):
    model = MiniLM(directory)
    extra = FIXTURE.with_name("additional_pt.json").read_bytes()
    check = FIXTURE.with_name("check_pt.json").read_bytes()
    samples = [json.loads(FIXTURE.with_name(name).read_bytes())
               for name in ("holdout_06b.json", "stress_06c.json")]
    previous = json.loads(FIXTURE.with_name("results_06c.json").read_bytes())["results"]["semantic"]
    report = {}
    for enabled in (False, True):
        mode = "intent" if enabled else "semantic"
        result = run(holdout=samples[0]+samples[1]+json.loads(extra)+json.loads(check), ranker=model,
                     selector=partial(select, semantic=True, intent_filter=enabled),
                     threshold=.5, mode=mode)
        validation = result["validation"]
        split = len(samples[0])
        end = split + len(samples[1])
        result.update(validation=validation[:split], stress=validation[split:end],
                      additional=validation[end:end+len(json.loads(extra))],
                      check=validation[end+len(json.loads(extra)):])
        if not enabled:
            for key in ("rows", "challenge", "validation", "stress", "probe", "metrics"):
                if result[key] != previous[key]:
                    raise ValueError("Baseline drift: " + key)
        report[mode] = result
    return dict(revision=REVISION, versions=model.versions, generator="extract",
                check_sha256=hashlib.sha256(check).hexdigest(),
                additional_sha256=hashlib.sha256(extra).hexdigest(), results=report)


# Only the frozen synthetic corpus may be sent to an external provider.
FROZEN = {
    "pilot_v1": "203fa1aff0b475e7810ef63b59497e7ed077a5f1b80d87edb13e89f417e8c9b4",
    "challenge_v1": "89f6620ce304730ec71540fbfb8c373f4ca71f19bcf44dbef58994a8b46cffee",
    "holdout_06b": "f77f435fd707fd3e2d2eb666b9ab08b1601845cdc949509f23da9c921228959a",
    "stress_06c": "4cbaf387bf1cfa0e90c675d57f116fcd472c5c0cd0b8ea069e8b06d62af940c1",
    "additional_pt": "7fd17203928c769be6a4bc1f32efb9ed78a6e955881738fbd9a97d2b41db8648",
    "check_pt": "1ba879dea7459da48cd9e9db9467578b2f18e7f742e452b00c6537cff7e3e84f",
}


def integrated(directory, live, max_calls):
    import os
    if live:
        key = os.getenv("GEMINI_API_KEY", "").strip()
        model = os.getenv("PKI_GEMINI_MODEL", "").strip()
        if not key or not model:
            raise SystemExit("GEMINI_API_KEY and PKI_GEMINI_MODEL required")
    else:
        key, model = "dummy", "gemini-mock"
    if not 1 <= max_calls <= 52:
        raise ValueError("Call cap must be between 1 and 52")
    datasets = []
    for name, digest in FROZEN.items():
        raw = FIXTURE.with_name(name + ".json").read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("Synthetic fixture changed: " + name)
        datasets.append(json.loads(raw))

    from google import genai
    from prime_knowledge.providers import gemini_generator
    from scripts.pki_evaluation import extract

    def mock_reply(request):
        prompt = json.loads(request.content)["contents"][0]["parts"][0]["text"]
        answer = extract(json.loads(prompt.split("\n", 1)[1]))
        return httpx.Response(200, json={"candidates": [{"content": {
            "role": "model", "parts": [{"text": answer}]}, "finishReason": "STOP"}]})

    options = dict(retry_options={"attempts": 1}, timeout=30000)
    if not live:
        import httpx
        options["httpx_client"] = httpx.Client(transport=httpx.MockTransport(mock_reply),
                                                trust_env=False)
        options["base_url"] = "https://mock.invalid"
    embeddings = MiniLM(directory)
    review = []
    count = 0
    with genai.Client(api_key=key, vertexai=False, http_options=options) as client:
        generate = gemini_generator(client, [model])

        def bounded(prompt):
            nonlocal count
            if count >= max_calls:
                raise RuntimeError("Call budget exhausted")
            count += 1
            return generate(prompt)

        report = run(provider=bounded, review=review, holdout=sum(datasets[2:], []),
                     ranker=embeddings, threshold=.5, mode="intent",
                     selector=partial(select, semantic=True, intent_filter=True))
    cases = datasets[0]["cases"] + sum(datasets[1:], []) + [["probe", "Qual o código reservado?", "insufficient", []]]
    if len(review) != len(cases):
        raise RuntimeError("Incomplete evaluation")
    for row, (case, question, expected, refs) in zip(review, cases):
        if row["question"] != question:
            raise RuntimeError("Unexpected question order")
        row.update(id=case, expected=expected, expected_sources=refs)

    return dict(provider="Gemini" if live else "HTTP mock / extract", model=model,
                calls=count, sdk=genai.__version__, revision=REVISION, fixtures=FROZEN,
                review=review, literal_comparison=report, semantic_verdict="pending")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--mock-sdk", action="store_true")
    group.add_argument("--gemini", action="store_true")
    parser.add_argument("--max-calls", type=int)
    args = parser.parse_args()
    if args.gemini and args.max_calls is None:
        parser.error("--gemini requires --max-calls")
    if args.mock_sdk or args.gemini:
        result = integrated(args.directory, args.gemini,
                            52 if args.max_calls is None else args.max_calls)
    else:
        result = evaluate(args.directory)
    print(json.dumps(result, ensure_ascii=False, indent=2))
