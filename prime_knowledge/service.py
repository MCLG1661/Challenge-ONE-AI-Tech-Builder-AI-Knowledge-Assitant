"""Trusted local service; project selection is not user authorization."""
from .rag import Passage, answer_question

class KnowledgeService:
    def __init__(self, documents, memory, rank, generate):
        self.documents = documents
        self.memory = memory
        self.rank = rank
        self.generate = generate

    def ask(self, project, question, *, min_score, k=5, language=None, scope=(None, None), check=None, strict=False):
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
            scores = list(self.rank(query, [c[2] for c in candidates]))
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
        return answer_question(question, retrieve, generate, min_score=min_score,k=k,language=language,strict=strict)
