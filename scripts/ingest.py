"""CLI ingestion into the persistent Chroma store.

Examples:
    python scripts/ingest.py --pdf data/sample/renewable_energy_report.pdf
    python scripts/ingest.py --url https://en.wikipedia.org/wiki/Solar_power
    python scripts/ingest.py --sql
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.ingestion.pdf_loader import load_pdf
from src.ingestion.sql_loader import SQLSource
from src.ingestion.web_loader import load_url
from src.vectorstore import VectorStore


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", nargs="*", default=[], help="PDF file paths")
    parser.add_argument("--url", nargs="*", default=[], help="web page URLs")
    parser.add_argument("--sql", action="store_true",
                        help="embed schema docs for DATABASE_URL")
    args = parser.parse_args()

    store = VectorStore(persist_dir=config.CHROMA_DIR)
    total = 0

    for path in args.pdf:
        docs = load_pdf(path)
        n = store.add_documents(docs)
        print(f"pdf  {path}: {len(docs)} pages -> {n} chunks")
        total += n

    for url in args.url:
        docs = load_url(url)
        n = store.add_documents(docs)
        print(f"web  {url}: -> {n} chunks")
        total += n

    if args.sql:
        docs = SQLSource().schema_documents()
        n = store.add_documents(docs)
        print(f"sql  {config.DATABASE_URL}: {len(docs)} tables -> {n} chunks")
        total += n

    print(f"total chunks written: {total} (store now holds {store.count()})")


if __name__ == "__main__":
    main()
