# Multi-Source Research Assistant

My research material never lives in one place: reports are PDFs, context is
scattered across web pages, and the actual numbers sit in a SQL database.
I built this assistant to ask questions across all three at once — with one
rule I cared about: **numeric questions get answered by real SQL, not by
embedding similarity**. Embedded table rows retrieve poorly and LLMs
paraphrase numbers; running the query is exact.

## How it works

```
            ┌──────────────┐
question ──▶│ QueryRouter  │  keyword heuristic (optional LLM router)
            └──────┬───────┘
        ┌──────────┼──────────────┐
        ▼ sql      ▼ hybrid       ▼ semantic
  ┌──────────┐ ┌──────────────┐ ┌─────────────┐
  │ SQLAgent │ │ SQL + vector │ │ ChromaDB    │
  │ text→SQL │ │   search     │ │ top-k       │
  └────┬─────┘ └──────┬───────┘ └──────┬──────┘
       └──────────────┼────────────────┘
                      ▼
        numbered context blocks (SQL first)
                      ▼
       LLM synthesis with mandatory [n] citations
                      ▼
       Streamlit UI, sources segmented by type
```

Three ingestion pipelines produce the same `SourceDocument` shape:

- **PDF** (`pypdf`) — one document per page, so citations point to
  `file.pdf, page 3` instead of just the file.
- **Web** (`requests` + BeautifulSoup) — strips nav/scripts/footers, keeps
  readable text; parsing is separated from fetching so it's testable offline.
- **SQL** (SQLAlchemy) — only *schema descriptions + sample rows* are
  embedded (so retrieval knows the database exists); actual data is fetched
  at question time through a guarded read-only text-to-SQL path.

Every chunk carries a `source_type` tag in ChromaDB metadata, which enables
filtered retrieval and lets the UI group citations by source.

## Structure

```
src/
  ingestion/
    base.py         shared document model + overlapping chunking
    pdf_loader.py   per-page PDF extraction
    web_loader.py   HTML fetch + boilerplate stripping
    sql_loader.py   schema docs + guarded read-only query execution
  embeddings.py     openai / ollama / hashing (offline) providers
  vectorstore.py    ChromaDB wrapper (explicit embeddings, source_type filter)
  router.py         sql / semantic / hybrid routing
  sql_agent.py      text-to-SQL with SELECT-only guardrails
  synthesis.py      numbered context blocks + citation-enforcing prompt
  pipeline.py       route -> gather -> synthesize orchestration
scripts/
  seed_database.py  deterministic sample dataset (renewable energy, 240 rows)
  make_sample_pdf.py sample 3-page report (dev-only)
  ingest.py         CLI ingestion into the persistent store
app.py              Streamlit UI
tests/              27 offline tests (fake LLM + hashing embedder)
```

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # add OPENAI_API_KEY, or switch providers to ollama

python scripts/seed_database.py                                  # sample DB
python scripts/ingest.py --pdf data/sample/renewable_energy_report.pdf --sql
python scripts/ingest.py --url https://en.wikipedia.org/wiki/Solar_power

streamlit run app.py
```

Try: *"Which country produced the most solar power in 2023?"* (routes to
SQL) vs *"Why are grid connection queues a bottleneck?"* (routes to the
vector store) vs *"What explains Morocco's wind growth?"* (hybrid).

## Technical notes

- **Routing before retrieval.** The router is a cheap keyword heuristic
  (aggregation vocabulary × known table/column names) with an optional LLM
  fallback. Both signals → `sql`, one → `hybrid`, none → `semantic`. If
  text-to-SQL fails, the pipeline degrades to semantic retrieval instead of
  erroring.
- **SQL guardrails.** Generated queries are single-statement, `SELECT`/`WITH`
  only, mutation keywords rejected, results capped. The executed SQL is
  surfaced in the UI as the citation itself.
- **Citations are enforced by construction.** The synthesizer only sees
  numbered, source-labeled blocks and is instructed to cite every claim;
  the UI maps each `[n]` back to the exact snippet (or SQL query) it came
  from, in tabs per source type.
- **Offline testability.** `HashingEmbedder` (hashed bag-of-words, cosine)
  and `FakeLLM` make the entire pipeline — chunking, retrieval ranking,
  routing, SQL generation, synthesis prompts — testable without any API key
  or network access: `pytest tests/ -q`.
- **Idempotent ingestion.** Chunk ids are deterministic hashes of
  `source_ref + index`, so re-ingesting a document upserts instead of
  duplicating.

## Stack

Python · LangChain text splitters · ChromaDB · SQLAlchemy · BeautifulSoup ·
pypdf · Streamlit · OpenAI or Ollama for LLM + embeddings

## Limitations / next steps

- Confidence scoring on retrieval distance (flag weak answers).
- Incremental web crawling (sitemaps) instead of single URLs.
- Post-hoc citation verification (check each [n] claim against its block).
