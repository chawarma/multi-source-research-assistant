import pytest

from src.llm import FakeLLM
from src.sql_agent import SQLAgent


def test_schema_documents_describe_tables(sql_source):
    docs = sql_source.schema_documents()
    assert len(docs) == 1
    doc = docs[0]
    assert doc.source_type == "sql"
    assert doc.source_ref == "table:energy_production"
    assert "4 rows" in doc.content
    assert "country" in doc.content


def test_run_select_returns_rows(sql_source):
    cols, rows = sql_source.run_select(
        "SELECT country, twh FROM energy_production WHERE source = 'solar' "
        "ORDER BY twh DESC"
    )
    assert cols == ["country", "twh"]
    assert rows[0] == ("Germany", 61.2)


@pytest.mark.parametrize("bad", [
    "DROP TABLE energy_production",
    "DELETE FROM energy_production",
    "SELECT 1; DROP TABLE energy_production",
    "UPDATE energy_production SET twh = 0",
    "PRAGMA table_info(energy_production)",
])
def test_run_select_guardrails(sql_source, bad):
    with pytest.raises(ValueError):
        sql_source.run_select(bad)


def test_sql_agent_executes_generated_query(sql_source):
    llm = FakeLLM(["```sql\nSELECT country, MAX(twh) FROM energy_production "
                   "WHERE source = 'wind'\n```"])
    result = SQLAgent(sql_source, llm).answer("Which country has the most wind?")
    assert result.ok
    assert result.rows[0][0] == "Germany"
    # schema must have been shown to the model
    assert "energy_production" in llm.calls[0][0]


def test_sql_agent_handles_no_query(sql_source):
    llm = FakeLLM(["NO_QUERY"])
    result = SQLAgent(sql_source, llm).answer("What is the meaning of life?")
    assert not result.ok
