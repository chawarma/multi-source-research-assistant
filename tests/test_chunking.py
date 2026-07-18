from src.ingestion.base import SourceDocument, chunk_documents


def make_doc(n_paragraphs=40):
    paragraphs = [
        f"Paragraph {i}: solar and wind deployment keeps growing in region {i}."
        for i in range(n_paragraphs)
    ]
    return SourceDocument(
        content="\n\n".join(paragraphs),
        source_type="pdf",
        source_ref="doc.pdf#page=1",
        title="doc",
        extra={"page": 1},
    )


def test_chunks_respect_max_size():
    chunks = chunk_documents([make_doc()], chunk_size=500, chunk_overlap=100)
    assert len(chunks) > 1
    assert all(len(c.text) <= 500 for c in chunks)


def test_chunks_overlap():
    chunks = chunk_documents([make_doc()], chunk_size=500, chunk_overlap=200)
    # consecutive chunks must share some text (the overlap window)
    tail = chunks[0].text[-120:]
    assert any(part in chunks[1].text for part in [tail[:60], tail[60:]])


def test_metadata_carried_and_ids_deterministic():
    doc = make_doc()
    a = chunk_documents([doc], chunk_size=500, chunk_overlap=100)
    b = chunk_documents([doc], chunk_size=500, chunk_overlap=100)
    assert [c.id for c in a] == [c.id for c in b]  # idempotent re-ingestion
    first = a[0].metadata
    assert first["source_type"] == "pdf"
    assert first["source_ref"] == "doc.pdf#page=1"
    assert first["chunk_index"] == 0
    assert first["page"] == 1
