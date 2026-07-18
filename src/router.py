"""Query routing: decide whether a question should hit the database
directly, the vector store, or both.

The interesting design decision in this project: numeric/factual questions
("how much solar did Germany produce in 2023?") should NOT be answered by
embedding similarity. Embedded table rows retrieve poorly and LLMs
paraphrase numbers. Instead we detect those questions and run real SQL.

The default router is a cheap heuristic (no LLM call, no latency):
- the question uses aggregation/comparison vocabulary  -> wants numbers
- the question mentions a known table/column name      -> about our data
Both signals  -> sql, one signal -> hybrid, none -> semantic.

An optional LLM router (use_llm=True) handles phrasings the keyword list
misses; the heuristic stays as fallback if the LLM answer is unusable.
"""

import re
from dataclasses import dataclass

# vocabulary that signals an aggregate / numeric / comparative question
_SQL_HINTS = [
    "how many", "how much", "count", "number of", "average", "avg",
    "total", "sum", "maximum", "max", "minimum", "min", "highest",
    "lowest", "most", "least", "top ", "rank", "per year", "per month",
    "per country", "between", "more than", "less than", "compare",
    "combien", "moyenne", "nombre de", "le plus", "le moins",
]

_ROUTER_SYSTEM = (
    "You route research questions. Answer with exactly one word:\n"
    "- sql: the question asks for numbers/aggregates available in the database\n"
    "- semantic: the question asks for explanations, context or opinions from documents\n"
    "- hybrid: the question needs both\n"
    "Database schema:\n{schema}"
)


@dataclass
class RouteDecision:
    route: str   # "sql" | "semantic" | "hybrid"
    reason: str


class QueryRouter:
    def __init__(self, table_names=None, column_names=None,
                 llm=None, use_llm=False, schema_summary=""):
        self.data_tokens = set()
        for name in list(table_names or []) + list(column_names or []):
            # split snake_case so "energy_production" matches "energy production"
            self.data_tokens.update(re.split(r"[_\W]+", name.lower()))
        self.data_tokens.discard("")
        # ignore generic column words that appear in any question
        self.data_tokens -= {"id", "name", "type", "value", "date"}
        self.llm = llm
        self.use_llm = use_llm
        self.schema_summary = schema_summary

    # --- heuristic route ---------------------------------------------------
    def _heuristic(self, question):
        q = question.lower()
        wants_numbers = any(hint in q for hint in _SQL_HINTS)
        q_tokens = set(re.findall(r"[a-z0-9]+", q))
        mentions_data = bool(q_tokens & self.data_tokens)

        if wants_numbers and mentions_data:
            return RouteDecision("sql", "aggregation wording + known table/column")
        if wants_numbers or mentions_data:
            return RouteDecision(
                "hybrid",
                "aggregation wording" if wants_numbers else "mentions known data",
            )
        return RouteDecision("semantic", "no numeric/data signal")

    # --- optional LLM route ------------------------------------------------
    def _llm_route(self, question):
        answer = self.llm.complete(
            _ROUTER_SYSTEM.format(schema=self.schema_summary),
            question,
        ).strip().lower()
        for route in ("hybrid", "semantic", "sql"):
            if route in answer:
                return RouteDecision(route, "llm router")
        return None

    def route(self, question):
        if self.use_llm and self.llm is not None:
            decision = self._llm_route(question)
            if decision:
                return decision
        return self._heuristic(question)
