import os
from functools import lru_cache
from pathlib import Path
from threading import Lock

from fastembed import TextEmbedding

MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
MODEL_DIMENSIONS = 384


class Embedder:
    def __init__(self) -> None:
        cache = Path(__file__).resolve().parents[2] / "data" / "models"
        cache_dir = os.getenv("CONTENT_EMBEDDING_CACHE", str(cache))
        # Keep model weights and temporary downloads with the project data.
        self.model = TextEmbedding(model_name=MODEL_NAME, cache_dir=cache_dir, threads=2)
        self.lock = Lock()

    def token_count(self, value: str) -> int:
        with self.lock:
            return len(self.model.model.tokenizer.encode(value).ids)

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        with self.lock:
            vectors = [vector.tolist() for vector in self.model.embed(texts, batch_size=16)]
        if len(vectors) != len(texts) or any(len(vector) != MODEL_DIMENSIONS for vector in vectors):
            raise RuntimeError("Embedding model returned an unexpected shape")
        return vectors


@lru_cache(maxsize=1)
def embedder() -> Embedder:
    return Embedder()
