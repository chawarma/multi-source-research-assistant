"""Orchestration: route -> gather -> synthesize.

Routes:
- sql:      run text-to-SQL; if it fails, degrade to semantic retrieval
- semantic: vector search over all sources
- hybrid:   both, SQL result block first
"""

from dataclasses import dataclass, field

from src import config
from src.router import QueryRouter
from src.sql_agent import SQLAgent
from src.synthesis import build_blocks, synthesize


@dataclass
class Answer:
    question: str
    route: str
    route_reason: str
    text: str = ""
    blocks: list = field(default_factory=list)
    sql_result: object = None

    def blocks_by_source(self):
        grouped = {}
        for block in self.blocks:
            grouped.setdefault(block.source_type, []).append(block)
        return grouped


class ResearchAssistant:
    def __init__(self, store, sql_source=None, llm=None, top_k=None,
                 use_llm_router=False):
        from src.llm import get_llm
        self.store = store
        self.sql_source = sql_source
        self.llm = llm or get_llm()
        self.top_k = top_k or config.TOP_K
        table_names = sql_source.table_names() if sql_source else []
        column_names = sql_source.column_names() if sql_source else []
        schema = sql_source.schema_summary() if sql_source else ""
        self.router = QueryRouter(
            table_names=table_names,
            column_names=column_names,
            llm=self.llm,
            use_llm=use_llm_router,
            schema_summary=schema,
        )
        self.sql_agent = SQLAgent(sql_source, self.llm) if sql_source else None

    def answer(self, question):
        decision = self.router.route(question)
        route = decision.route
        if route in ("sql", "hybrid") and self.sql_agent is None:
            route = "semantic"  # no database attached

        sql_result = None
        chunks = []

        if route in ("sql", "hybrid"):
            sql_result = self.sql_agent.answer(question)
            if route == "sql" and not sql_result.ok:
                # text-to-SQL failed -> fall back to the vector store rather
                # than returning an error to the user
                route = "semantic"

        if route in ("semantic", "hybrid"):
            chunks = self.store.query(question, k=self.top_k)

        blocks = build_blocks(chunks=chunks, sql_result=sql_result)
        text = synthesize(question, blocks, self.llm)
        return Answer(
            question=question,
            route=route,
            route_reason=decision.reason,
            text=text,
            blocks=blocks,
            sql_result=sql_result,
        )
