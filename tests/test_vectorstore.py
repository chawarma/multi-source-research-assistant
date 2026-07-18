from src.embeddings import HashingEmbedder
from src.ingestion.base import SourceDocument
from src.vectorstore import VectorStore


def make_store():
    return VectorStore(embedder=HashingEmbedder())  # ephemeral, offline


DOCS = [
    SourceDocument(
        "Solar photovoltaic module prices fell more than 80 percent, making "
        "solar the cheapest source of new electricity in many markets.",
        "pdf", "report.pdf#page=1", "report", {"page": 1, "file": "report.pdf"}),
    SourceDocument(
        "Grid connection queues and permitting are now the main bottleneck "
        "for wind deployment in mature markets.",
        "web", "https://example.com/wind", "wind article"),
    SourceDocument(
        "Database table 'energy_production' with 240 rows. Columns: country, "
        "year, source, twh.",
        "sql", "table:energy_production", "SQL table energy_production"),
]


def test_add_and_count_by_source():
    store = make_store()
    n = store.add_documents(DOCS, chunk_size=500, chunk_overlap=50)
    assert n >= 3
    counts = store.counts_by_source_type()
    assert counts["pdf"] >= 1 and counts["web"] >= 1 and counts["sql"] >= 1


def test_query_ranks_relevant_text_first():
    store = make_store()
    store.add_documents(DOCS, chunk_size=500, chunk_overlap=50)
    hits = store.query("Why did solar module prices fall?", k=3)
    assert hits[0].get("metadata")["source_type"] == "pdf"


def test_source_type_filter():
    store = make_store()
    store.add_documents(DOCS, chunk_size=500, chunk_overlap=50)
    hits = store.query("anything about energy", k=5, source_types=["web"])
    assert hits and all(h["metadata"]["source_type"] == "web" for h in hits)


def test_reingestion_is_idempotent():
    store = make_store()
    store.add_documents(DOCS, chunk_size=500, chunk_overlap=50)
    before = store.count()
    store.add_documents(DOCS, chunk_size=500, chunk_overlap=50)  # upsert
    assert store.count() == before
