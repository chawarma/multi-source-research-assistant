"""Text-to-SQL for the direct route: LLM writes one SELECT against the
known schema, guardrails in SQLSource reject anything else, and the raw
result is kept so the UI can show exactly what was executed (the SQL query
itself becomes the citation)."""

import re
from dataclasses import dataclass, field

_SQL_SYSTEM = """You translate a research question into ONE SQLite-compatible SELECT query.

Rules:
- Output ONLY the SQL, no explanation, no markdown fences.
- SELECT (or WITH ... SELECT) only. Never modify data.
- Use only these tables and columns:
{schema}
- Add LIMIT 50 unless the question implies a single aggregate value.
- If the question cannot be answered from this schema, output exactly: NO_QUERY"""


@dataclass
class SQLResult:
    question: str
    sql: str = ""
    columns: list = field(default_factory=list)
    rows: list = field(default_factory=list)
    error: str = ""

    @property
    def ok(self):
        return not self.error and bool(self.sql)

    def as_text(self, max_rows=20):
        """Compact text rendering, used as an LLM context block."""
        if not self.ok:
            return ""
        lines = [" | ".join(self.columns)]
        for row in self.rows[:max_rows]:
            lines.append(" | ".join(str(v) for v in row))
        if len(self.rows) > max_rows:
            lines.append(f"... ({len(self.rows) - max_rows} more rows)")
        return "\n".join(lines)


def _strip_fences(sql):
    sql = sql.strip()
    sql = re.sub(r"^```(?:sql)?\s*", "", sql)
    sql = re.sub(r"\s*```$", "", sql)
    return sql.strip()


class SQLAgent:
    def __init__(self, source, llm):
        self.source = source
        self.llm = llm

    def answer(self, question):
        result = SQLResult(question=question)
        raw = self.llm.complete(
            _SQL_SYSTEM.format(schema=self.source.schema_summary()),
            question,
        )
        sql = _strip_fences(raw)
        if sql.upper().startswith("NO_QUERY") or not sql:
            result.error = "model could not produce a query for this schema"
            return result
        result.sql = sql
        try:
            result.columns, result.rows = self.source.run_select(sql)
        except Exception as exc:  # bad SQL from the model, guardrail hit, ...
            result.error = str(exc)
        return result
