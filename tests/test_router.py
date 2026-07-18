from src.llm import FakeLLM
from src.router import QueryRouter

TABLES = ["energy_production", "countries"]
COLUMNS = ["country", "year", "source", "twh", "region", "population_m"]


def make_router(**kw):
    return QueryRouter(table_names=TABLES, column_names=COLUMNS, **kw)


def test_numeric_question_about_known_data_goes_sql():
    decision = make_router().route(
        "How much solar energy did Germany produce per year?")
    assert decision.route == "sql"


def test_conceptual_question_goes_semantic():
    decision = make_router().route(
        "Why are grid connection queues slowing deployment?")
    assert decision.route == "semantic"


def test_mixed_question_goes_hybrid():
    # mentions known data (country/production) but no aggregation wording
    decision = make_router().route(
        "What explains the growth of wind production in Morocco?")
    assert decision.route == "hybrid"


def test_llm_router_wins_when_enabled():
    llm = FakeLLM(["hybrid"])
    decision = make_router(llm=llm, use_llm=True).route("anything at all")
    assert decision.route == "hybrid"
    assert decision.reason == "llm router"


def test_llm_router_falls_back_on_garbage():
    llm = FakeLLM(["I am not sure, maybe both?"])
    # "both" is not a route word -> heuristic fallback
    decision = make_router(llm=llm, use_llm=True).route(
        "Why did costs fall?")
    assert decision.route == "semantic"
