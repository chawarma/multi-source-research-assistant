"""Streamlit UI: ingest sources from the sidebar, ask questions in the main
panel, and inspect citations segmented by source type (PDF / Web / SQL)."""

import tempfile
from pathlib import Path

import streamlit as st

from src import config
from src.ingestion.pdf_loader import load_pdf
from src.ingestion.sql_loader import SQLSource
from src.ingestion.web_loader import load_url
from src.pipeline import ResearchAssistant
from src.vectorstore import VectorStore

st.set_page_config(page_title="Multi-Source Research Assistant", layout="wide")

ROUTE_BADGES = {
    "sql": "🗄️ SQL (direct query)",
    "semantic": "📚 Semantic (vector search)",
    "hybrid": "🔀 Hybrid (SQL + vector search)",
}
SOURCE_ICONS = {"pdf": "📄 PDF", "web": "🌐 Web", "sql": "🗄️ SQL"}


@st.cache_resource
def get_store():
    return VectorStore(persist_dir=config.CHROMA_DIR)


@st.cache_resource
def get_assistant():
    try:
        sql_source = SQLSource()
        if not sql_source.table_names():
            sql_source = None
    except Exception:
        sql_source = None
    return ResearchAssistant(store=get_store(), sql_source=sql_source)


store = get_store()

# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("Ingest sources")

    uploaded = st.file_uploader("PDF documents", type="pdf",
                                accept_multiple_files=True)
    if uploaded and st.button("Ingest PDFs"):
        for file in uploaded:
            # pypdf wants a path; dump the upload to a temp file
            with tempfile.NamedTemporaryFile(suffix=f"_{file.name}",
                                             delete=False) as tmp:
                tmp.write(file.getvalue())
                tmp_path = tmp.name
            docs = load_pdf(tmp_path)
            for doc in docs:  # keep the original filename in citations
                doc.source_ref = doc.source_ref.replace(
                    Path(tmp_path).name, file.name)
                doc.extra["file"] = file.name
            n = store.add_documents(docs)
            st.success(f"{file.name}: {len(docs)} pages → {n} chunks")

    url = st.text_input("Web page URL")
    if url and st.button("Ingest URL"):
        try:
            n = store.add_documents(load_url(url))
            st.success(f"→ {n} chunks")
        except Exception as exc:
            st.error(f"fetch failed: {exc}")

    if st.button("Index SQL schema"):
        try:
            docs = SQLSource().schema_documents()
            n = store.add_documents(docs)
            st.success(f"{len(docs)} tables → {n} chunks")
        except Exception as exc:
            st.error(f"database error: {exc}")

    st.divider()
    counts = store.counts_by_source_type()
    st.caption(
        f"Indexed chunks — PDF: {counts['pdf']} · "
        f"Web: {counts['web']} · SQL: {counts['sql']}"
    )

# ------------------------------------------------------------------ main
st.title("Multi-Source Research Assistant")
st.caption("Ask across PDFs, web pages and a SQL database — numeric "
           "questions are routed to real SQL, not embeddings.")

question = st.text_input(
    "Question",
    placeholder="e.g. Which country produced the most solar power in 2023?",
)

if question:
    with st.spinner("Routing, retrieving, synthesizing…"):
        answer = get_assistant().answer(question)

    st.info(f"Route: {ROUTE_BADGES.get(answer.route, answer.route)} — "
            f"{answer.route_reason}")
    st.markdown(answer.text)

    grouped = answer.blocks_by_source()
    if grouped:
        st.subheader("Sources")
        tabs = st.tabs([SOURCE_ICONS.get(t, t) for t in grouped])
        for tab, (source_type, blocks) in zip(tabs, grouped.items()):
            with tab:
                for block in blocks:
                    with st.expander(f"[{block.number}] {block.label}"):
                        if source_type == "sql" and "sql" in block.metadata:
                            st.code(block.metadata["sql"], language="sql")
                        st.text(block.text[:2000])
