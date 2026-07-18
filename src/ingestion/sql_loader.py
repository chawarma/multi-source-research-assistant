"""SQL source. Plays two roles:

1. schema_documents() -> small text descriptions of each table (columns,
   row count, sample rows) that get EMBEDDED. That way semantic retrieval
   knows the database exists and what it contains.
2. run_select() -> direct read-only query execution, used by the SQL route.
   The actual numbers never go through embeddings — asking an LLM to recall
   figures from embedded rows is unreliable; running the query is exact.
"""

import re

from sqlalchemy import create_engine, inspect, text

from src import config

# one statement, SELECT/WITH only — this is not a security boundary for
# hostile input, just a guardrail against the LLM generating a mutation
_FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|attach|pragma|replace|vacuum)\b",
    re.IGNORECASE,
)


class SQLSource:
    def __init__(self, database_url=None):
        self.engine = create_engine(database_url or config.DATABASE_URL)

    def table_names(self):
        return inspect(self.engine).get_table_names()

    def column_names(self):
        insp = inspect(self.engine)
        cols = set()
        for table in insp.get_table_names():
            for col in insp.get_columns(table):
                cols.add(col["name"])
        return cols

    def schema_summary(self):
        """Full schema as text — injected into the SQL-generation prompt."""
        insp = inspect(self.engine)
        parts = []
        for table in insp.get_table_names():
            cols = ", ".join(
                f"{c['name']} {c['type']}" for c in insp.get_columns(table)
            )
            parts.append(f"TABLE {table} ({cols})")
        return "\n".join(parts)

    def schema_documents(self):
        """One embeddable document per table: schema + a few sample rows."""
        insp = inspect(self.engine)
        docs = []
        from src.ingestion.base import SourceDocument

        with self.engine.connect() as conn:
            for table in insp.get_table_names():
                cols = [c["name"] for c in insp.get_columns(table)]
                count = conn.execute(
                    text(f"SELECT COUNT(*) FROM {table}")  # noqa: table from inspector
                ).scalar()
                sample = conn.execute(
                    text(f"SELECT * FROM {table} LIMIT 3")
                ).fetchall()
                sample_txt = "\n".join(str(dict(zip(cols, row))) for row in sample)
                content = (
                    f"Database table '{table}' with {count} rows.\n"
                    f"Columns: {', '.join(cols)}.\n"
                    f"Sample rows:\n{sample_txt}"
                )
                docs.append(SourceDocument(
                    content=content,
                    source_type="sql",
                    source_ref=f"table:{table}",
                    title=f"SQL table {table}",
                    extra={"table": table, "row_count": int(count)},
                ))
        return docs

    def run_select(self, sql, max_rows=50):
        """Execute a read-only query and return (columns, rows)."""
        cleaned = sql.strip().rstrip(";")
        if ";" in cleaned:
            raise ValueError("Only a single statement is allowed")
        first = cleaned.split(None, 1)[0].lower() if cleaned else ""
        if first not in ("select", "with"):
            raise ValueError("Only SELECT queries are allowed")
        if _FORBIDDEN.search(cleaned):
            raise ValueError("Query contains a forbidden keyword")

        with self.engine.connect() as conn:
            result = conn.execute(text(cleaned))
            columns = list(result.keys())
            rows = [tuple(r) for r in result.fetchmany(max_rows)]
        return columns, rows
