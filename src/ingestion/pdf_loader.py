"""PDF ingestion: one SourceDocument per page so citations can point to
the exact page instead of just the file."""

from pathlib import Path

from pypdf import PdfReader

from src.ingestion.base import SourceDocument


def load_pdf(path):
    path = Path(path)
    reader = PdfReader(str(path))
    docs = []
    for page_num, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if not text:
            continue  # scanned/empty pages: nothing to embed
        docs.append(SourceDocument(
            content=text,
            source_type="pdf",
            source_ref=f"{path.name}#page={page_num}",
            title=path.stem.replace("_", " "),
            extra={"page": page_num, "file": path.name},
        ))
    return docs
