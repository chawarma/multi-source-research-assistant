"""Final synthesis: assemble numbered, source-labeled context blocks and
ask the LLM to answer with mandatory [n] citations. The block list is
returned alongside the answer so the UI can display, per citation, the
exact snippet (and for SQL, the exact query) the claim came from."""

from dataclasses import dataclass

_SYNTH_SYSTEM = """You are a careful research assistant.

Answer the question using ONLY the numbered sources below. Rules:
- Cite every factual claim with its source number in brackets, e.g. [1].
- A claim supported by several sources gets several citations, e.g. [1][3].
- Numbers coming from a SQL RESULT block are exact — quote them as-is.
- If the sources disagree, say so explicitly and cite both sides.
- If the sources are not sufficient to answer, say so. Do not invent facts."""


@dataclass
class ContextBlock:
    number: int
    source_type: str   # "pdf" | "web" | "sql"
    label: str         # human-readable citation label
    text: str          # what the LLM actually sees
    metadata: dict


def build_blocks(chunks=None, sql_result=None):
    """Merge retrieval hits and an optional SQL result into numbered blocks.
    SQL comes first: exact numbers should outrank fuzzy prose."""
    blocks = []
    n = 1
    if sql_result is not None and sql_result.ok:
        blocks.append(ContextBlock(
            number=n,
            source_type="sql",
            label=f"SQL query: {sql_result.sql}",
            text=f"SQL RESULT for query [{sql_result.sql}]:\n{sql_result.as_text()}",
            metadata={"sql": sql_result.sql, "row_count": len(sql_result.rows)},
        ))
        n += 1
    for hit in chunks or []:
        meta = hit["metadata"]
        label = meta.get("source_ref", "unknown")
        if meta.get("source_type") == "pdf" and meta.get("page"):
            label = f"{meta.get('file', label)}, page {meta['page']}"
        blocks.append(ContextBlock(
            number=n,
            source_type=meta.get("source_type", "unknown"),
            label=label,
            text=hit["text"],
            metadata=meta,
        ))
        n += 1
    return blocks


def synthesize(question, blocks, llm):
    if not blocks:
        return ("I could not find anything relevant in the ingested sources "
                "for this question.")
    context = "\n\n".join(
        f"[{b.number}] ({b.source_type.upper()}: {b.label})\n{b.text}"
        for b in blocks
    )
    user = f"Sources:\n\n{context}\n\nQuestion: {question}"
    return llm.complete(_SYNTH_SYSTEM, user)
