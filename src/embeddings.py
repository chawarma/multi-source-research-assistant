"""Embedding providers behind one interface: embed(list[str]) -> list[list[float]].

HashingEmbedder is a real (if crude) embedder — a normalized bag-of-words
projected into a fixed-size vector by hashing tokens. It has no external
dependency, which makes the whole retrieval pipeline testable offline:
texts sharing vocabulary genuinely score higher on cosine similarity.
"""

import hashlib
import math
import re

import requests

from src import config


class OpenAIEmbedder:
    def __init__(self, model=None):
        from openai import OpenAI
        self.client = OpenAI(api_key=config.OPENAI_API_KEY)
        self.model = model or config.OPENAI_EMBED_MODEL

    def embed(self, texts):
        resp = self.client.embeddings.create(model=self.model, input=texts)
        return [item.embedding for item in resp.data]


class OllamaEmbedder:
    def __init__(self, model=None, base_url=None):
        self.model = model or config.OLLAMA_EMBED_MODEL
        self.base_url = (base_url or config.OLLAMA_BASE_URL).rstrip("/")

    def embed(self, texts):
        out = []
        for t in texts:
            resp = requests.post(
                f"{self.base_url}/api/embeddings",
                json={"model": self.model, "prompt": t},
                timeout=60,
            )
            resp.raise_for_status()
            out.append(resp.json()["embedding"])
        return out


class HashingEmbedder:
    """Offline embedder: hashed bag-of-words, L2-normalized."""

    def __init__(self, dim=256):
        self.dim = dim

    def _tokenize(self, text):
        return re.findall(r"[a-z0-9]+", text.lower())

    def embed(self, texts):
        vectors = []
        for text in texts:
            vec = [0.0] * self.dim
            for token in self._tokenize(text):
                h = int(hashlib.md5(token.encode()).hexdigest(), 16)
                vec[h % self.dim] += 1.0
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            vectors.append([v / norm for v in vec])
        return vectors


def get_embedder():
    if config.EMBEDDING_PROVIDER == "ollama":
        return OllamaEmbedder()
    if config.EMBEDDING_PROVIDER == "hashing":
        return HashingEmbedder()
    return OpenAIEmbedder()
