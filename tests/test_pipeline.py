from src.embeddings import HashingEmbedder
from src.ingestion.base import SourceDocument
from src.llm import FakeLLM
from src.pipeline import ResearchAssistant
from src.vectorstore import VectorStore


def make_assistant(sql_source, llm):
    store = VectorStore(embedder=HashingEmbedder())
    store.add_documents([
        SourceDocument(
            "Permitting reform is widely seen as the cheapest lever to "
            "accelerate renewable deployment.",
            "pdf", "report.pdf#page=3", "report", {"page": 3, "file": "report.pdf"}),
        SourceDocument(
            "Morocco's Noor complex is among the largest concentrated solar "
            "installations in the world.",
            "web", "https://example.com/noor", "noor article"),
    ])
    return ResearchAssistant(store=store, sql_source=sql_source, llm=llm)


def test_sql_route_end_to_end(sql_source):
    llm = FakeLLM([
        "SELECT country, twh FROM energy_production WHERE source = 'solar' "
        "ORDER BY twh DESC LIMIT 1",              # text-to-SQL call
        "Germany produced the most solar power, 61.2 TWh [1].",  # synthesis
    ])
    assistant = make_assistant(sql_source, llm)
    answer = assistant.answer("Which country produced the most solar twh?")
    assert answer.route == "sql"
    assert answer.sql_result.ok
    assert "61.2" in answer.text
    # the synthesis prompt must contain the exact SQL result block
    assert "SQL RESULT" in llm.calls[-1][1]


def test_semantic_route_returns_citation_blocks(sql_source):
    llm = FakeLLM(["Permitting reform is the cheapest lever [1]."])
    assistant = make_assistant(sql_source, llm)
    answer = assistant.answer("Why is permitting reform considered cheap?")
    assert answer.route == "semantic"
    assert answer.blocks
    grouped = answer.blocks_by_source()
    assert "pdf" in grouped or "web" in grouped


def test_sql_failure_falls_back_to_semantic(sql_source):
    llm = FakeLLM([
        "NO_QUERY",                                # text-to-SQL fails
        "I could not find exact figures, but sources describe trends [1].",
    ])
    assistant = make_assistant(sql_source, llm)
    answer = assistant.answer("How many twh of geothermal did Iceland produce?")
    assert answer.route == "semantic"   # degraded gracefully
    assert answer.blocks                # still cites vector-store sources


def test_hybrid_route_combines_sql_and_chunks(sql_source):
    llm = FakeLLM([
        "SELECT year, twh FROM energy_production WHERE country = 'Morocco'",
        "Morocco's wind output grew [1], driven by projects like Noor [2].",
    ])
    assistant = make_assistant(sql_source, llm)
    answer = assistant.answer(
        "What explains the growth of wind production in Morocco?")
    assert answer.route == "hybrid"
    types = {b.source_type for b in answer.blocks}
    assert "sql" in types and ("pdf" in types or "web" in types)
