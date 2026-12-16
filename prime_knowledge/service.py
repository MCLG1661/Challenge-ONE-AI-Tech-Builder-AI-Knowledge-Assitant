"""Trusted local service; project selection is not user authorization."""
from .rag import Answer, Passage, answer_question

class KnowledgeService:
    def __init__(self, documents, memory, rank, generate, *, field_selector=None):
        self.field_selector = field_selector
        self.documents = documents
        self.memory = memory
        self.rank = rank
        self.generate = generate

    def ask(self, project, question, *, min_score, k=5, language=None, scope=(None, None), check=None, strict=False):
        required = set()

        def retrieve(query, limit):
            candidates = [
                (f"document:{r['document_id']}:{r['name']}@v{r['version']}",
                 r["ordinal"], r["text"])
                for r in self.documents.snapshot(project, allowed=scope[0])
            ]
            candidates.extend(
                (f"memory:{r['id']}:{r['kind']}:{r['source']}", 1, r["content"])
                for r in self.memory.list_records(project, allowed=scope[1])
            )
            if not candidates:
                return []
            texts = [c[2] for c in candidates]
            if strict and self.field_selector is not None:
                selected = self.field_selector(query, texts, self.rank, threshold=min_score, limit=limit)
                required.update(candidates[i][:2] for i in selected)
                return [Passage(*candidates[i], score) for i, score in selected.items()]
            scores = list(self.rank(query, texts))
            if len(scores) != len(candidates):
                raise ValueError("Ranking returned inconsistent scores")
            from math import isfinite
            passages = [Passage(*c, float(s)) for c,s in zip(candidates,scores)
                        if isfinite(float(s)) and -1 <= float(s) <= 1]
            return sorted(passages, key=lambda p:p.score, reverse=True)[:limit]
        def generate(prompt):
            if check:
                check()
            return self.generate(prompt)
        result = answer_question(question, retrieve, generate, min_score=min_score,
                                 k=k, language=language, strict=strict)
        if required and result.status == "answered":
            cited = {(p.source, p.chunk) for p in result.sources}
            if not required.issubset(cited):
                text = ("Incomplete evidence coverage." if language == "EN" else
                        "As citações não cobrem todas as evidências selecionadas.")
                return Answer(text, (), "insufficient", reason="incomplete_citations")
        return result
