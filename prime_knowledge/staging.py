"""Private staging entry point; gateway and TLS required before remote access."""
import os
from math import isfinite
from pathlib import Path
from .runtime import build_app
from .providers import gemini_generator

def create_staging_app():
    directory = Path(os.environ["PKI_DATA_DIR"])
    if not directory.is_absolute() or not directory.is_dir():
        raise ValueError("PKI_DATA_DIR must be an existing absolute persistent directory")
    key = os.environ["GEMINI_API_KEY"].strip()
    model_name = os.environ.get("PKI_GEMINI_MODEL", "gemini-3.6-flash")
    threshold = float(os.environ.get("PKI_MIN_SCORE", "0.5"))
    if not key or not model_name.strip() or not isfinite(threshold) or not -1 <= threshold <= 1:
        raise ValueError("Invalid staging configuration")
    from google import genai
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
    client = genai.Client(api_key=key)
    def rank(q, texts):
        vectors = model.encode([q] + texts, normalize_embeddings=True)
        return vectors[1:] @ vectors[0]
    return build_app(directory, rank, gemini_generator(client, [model_name]), threshold)
