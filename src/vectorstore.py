"""ChromaDB wrapper. Embeddings are computed by our own embedder and passed
in explicitly — chroma's default embedding function would silently download
an ONNX model, and we want the provider choice to stay in config.py."""

import chromadb

from src import config
from src.embeddings import get_embedder
from src.ingestion.base import chunk_documents


class VectorStore:
    def __init__(self, persist_dir=None, embedder=None, collection="research"):
        if persist_dir:
            client = chromadb.PersistentClient(path=persist_dir)
        else:
            client = chromadb.EphemeralClient()
        self.collection = client.get_or_create_collection(
            collection,
            metadata={"hnsw:space": "cosine"},
        )
        self.embedder = embedder or get_embedder()

    def add_documents(self, docs, chunk_size=None, chunk_overlap=None):
        """Chunk, embed and upsert. Returns the number of chunks written."""
        chunks = chunk_documents(docs, chunk_size, chunk_overlap)
        if not chunks:
            return 0
        embeddings = self.embedder.embed([c.text for c in chunks])
        # upsert: deterministic chunk ids make re-ingestion idempotent
        self.collection.upsert(
            ids=[c.id for c in chunks],
            embeddings=embeddings,
            documents=[c.text for c in chunks],
            metadatas=[c.metadata for c in chunks],
        )
        return len(chunks)

    def query(self, question, k=None, source_types=None):
        """Top-k chunks, optionally restricted to given source types."""
        k = k or config.TOP_K
        if self.collection.count() == 0:
            return []
        embedding = self.embedder.embed([question])[0]
        where = None
        if source_types:
            where = {"source_type": {"$in": list(source_types)}}
        res = self.collection.query(
            query_embeddings=[embedding],
            n_results=min(k, self.collection.count()),
            where=where,
        )
        hits = []
        for text, meta, dist in zip(
            res["documents"][0], res["metadatas"][0], res["distances"][0]
        ):
            hits.append({"text": text, "metadata": meta, "distance": dist})
        return hits

    def count(self):
        return self.collection.count()

    def counts_by_source_type(self):
        out = {}
        for st in ("pdf", "web", "sql"):
            got = self.collection.get(where={"source_type": st}, include=[])
            out[st] = len(got["ids"])
        return out
