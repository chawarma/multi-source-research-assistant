"""Shared document model + chunking.

Every ingestion pipeline (pdf, web, sql) produces SourceDocument objects.
The only thing downstream code cares about is: text, source_type, and a
reference precise enough to cite (file+page, url, table name).
"""

import hashlib
from dataclasses import dataclass, field

from langchain_text_splitters import RecursiveCharacterTextSplitter

from src import config


@dataclass
class SourceDocument:
    content: str
    source_type: str  # "pdf" | "web" | "sql"
    source_ref: str   # e.g. "report.pdf#page=3", a url, or "table:energy_production"
    title: str = ""
    extra: dict = field(default_factory=dict)


@dataclass
class Chunk:
    id: str
    text: str
    metadata: dict


def chunk_documents(docs, chunk_size=None, chunk_overlap=None):
    """Split documents into overlapping chunks, keeping source metadata.

    RecursiveCharacterTextSplitter tries paragraph breaks first, then
    sentences, then words — so chunks tend to end on natural boundaries
    instead of mid-sentence.
    """
    chunk_size = chunk_size or config.CHUNK_SIZE
    chunk_overlap = chunk_overlap or config.CHUNK_OVERLAP
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    chunks = []
    for doc in docs:
        pieces = splitter.split_text(doc.content)
        for i, piece in enumerate(pieces):
            # deterministic id -> re-ingesting the same doc upserts instead
            # of duplicating
            raw = f"{doc.source_ref}::{i}"
            chunk_id = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]
            metadata = {
                "source_type": doc.source_type,
                "source_ref": doc.source_ref,
                "title": doc.title or doc.source_ref,
                "chunk_index": i,
            }
            # chroma only accepts scalar metadata values
            metadata.update({k: v for k, v in doc.extra.items()
                             if isinstance(v, (str, int, float, bool))})
            chunks.append(Chunk(id=chunk_id, text=piece, metadata=metadata))
    return chunks
