import hashlib
import math
import re
from typing import Protocol

import httpx

from app.core.config import Settings

DIMENSIONS = 1536
HASH_MODEL = "hash-words-v1"
OPENAI_MODEL = "text-embedding-3-small"


class EmbeddingProvider(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class HashEmbedding:
    """Deterministic lexical baseline for local infrastructure tests, not semantic embeddings."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        result = []
        for text in texts:
            vector = [0.0] * DIMENSIONS
            for word in re.findall(r"\w+|[^\w\s]", text.casefold()):
                digest = hashlib.sha256(word.encode()).digest()
                index = int.from_bytes(digest[:4], "big") % DIMENSIONS
                vector[index] += 1.0
            norm = math.sqrt(sum(x * x for x in vector))
            result.append([x / norm for x in vector] if norm else vector)
        return result


class OpenAIEmbedding:
    def __init__(self, key: str):
        self.key = key

    def embed(self, texts: list[str]) -> list[list[float]]:
        # Each input is a bounded chunk; a batch has at most 16 entries.
        with httpx.Client(timeout=25) as client:
            response = client.post(
                "https://api.openai.com/v1/embeddings",
                headers={"Authorization": f"Bearer {self.key}"},
                json={
                    "model": OPENAI_MODEL,
                    "input": texts,
                    "dimensions": DIMENSIONS,
                    "encoding_format": "float",
                },
            )
            response.raise_for_status()
            data = sorted(response.json()["data"], key=lambda item: item["index"])
            if [item["index"] for item in data] != list(range(len(texts))):
                raise ValueError("embedding index mismatch")
            return [item["embedding"] for item in data]


def model_name(settings: Settings) -> str:
    return OPENAI_MODEL if settings.embedding_provider == "openai" else HASH_MODEL


def provider_for(settings: Settings, model: str) -> EmbeddingProvider:
    if model == HASH_MODEL:
        return HashEmbedding()
    if (
        model == OPENAI_MODEL
        and settings.openai_api_key
        and settings.openai_api_key.get_secret_value()
    ):
        return OpenAIEmbedding(settings.openai_api_key.get_secret_value())
    raise ValueError("embedding model or credentials unavailable")


def validate_vectors(vectors: list[list[float]], count: int) -> None:
    if len(vectors) != count or any(
        len(vector) != DIMENSIONS or not all(math.isfinite(x) for x in vector) or not any(vector)
        for vector in vectors
    ):
        raise ValueError("invalid embedding response")
