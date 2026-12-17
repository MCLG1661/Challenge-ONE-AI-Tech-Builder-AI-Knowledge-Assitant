"""Adapters for the existing normalized-embedding FAISS and Gemini pipeline."""
from .rag import Passage

def faiss_retriever(index, embedding_model, chunks, metadata):
    def retrieve(question, k):
        if index.ntotal != len(chunks) or len(chunks) != len(metadata):
            raise ValueError("Index, chunks and metadata are inconsistent")
        if not index.ntotal:
            return []
        import numpy as np
        vector = np.asarray(embedding_model.encode([question], normalize_embeddings=True,
                            show_progress_bar=False), dtype="float32")
        scores, ids = index.search(vector, min(k, index.ntotal))
        return [Passage(metadata[i]["arquivo"], metadata[i]["chunk"], chunks[i], float(score))
                for score, i in zip(scores[0], ids[0]) if 0 <= i < len(chunks)]
    return retrieve

def gemini_generator(client, models):
    models = tuple(models)
    if not models:
        raise ValueError("At least one model is required")
    def generate(prompt):
        failures = []
        for model in models:
            try:
                response = client.models.generate_content(
                    model=model, contents=prompt,
                    config={"response_mime_type": "application/json"})
                if response.text:
                    return response.text
                failures.append(f"{model}: empty response")
            except Exception as exc:
                code = getattr(exc, "code", None)
                status = getattr(exc, "status", None)
                safe_status = status if isinstance(status, str) and status.isascii() and status.replace("_", "").isalnum() else "unknown"
                failures.append(f"{model}: {type(exc).__name__}; HTTP {code if isinstance(code, int) else 'unknown'}; {safe_status}")
        raise RuntimeError("Gemini generation failed: " + "; ".join(failures))
    generate.external = True
    return generate
