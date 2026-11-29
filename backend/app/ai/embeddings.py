import hashlib
import math
import re
from typing import Protocol

from app.ai.gemini import GeminiClient
from app.core.config import get_settings

TOKEN_PATTERN = re.compile(r"[a-z0-9]+")


class Embedder(Protocol):
    async def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    async def embed_query(self, text: str) -> list[float]: ...


class LocalHashEmbedder:
    """Dependency-free local vectors based on hashed words and character trigrams."""

    def __init__(self, dimensions: int) -> None:
        self.dimensions = dimensions

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        tokens = TOKEN_PATTERN.findall(text.lower())
        features = [*tokens]
        for token in tokens:
            padded = f"^{token}$"
            features.extend(padded[index : index + 3] for index in range(len(padded) - 2))

        for feature in features:
            digest = hashlib.blake2b(feature.encode(), digest_size=8).digest()
            bucket = int.from_bytes(digest) % self.dimensions
            vector[bucket] += 1.0

        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    async def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


def get_embedder() -> Embedder:
    settings = get_settings()
    if settings.rag_embedding_provider == "gemini":
        return GeminiClient(settings)
    if settings.rag_embedding_provider == "local":
        return LocalHashEmbedder(settings.gemini_embedding_dimensions)
    raise ValueError(f"Unsupported RAG_EMBEDDING_PROVIDER: {settings.rag_embedding_provider}")
