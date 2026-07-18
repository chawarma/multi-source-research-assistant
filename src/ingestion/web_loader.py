"""Web ingestion: fetch a page, strip the chrome (nav, scripts, footers),
keep the readable text. extract_text() is separate from the HTTP call so
it can be unit-tested without network access."""

import requests
from bs4 import BeautifulSoup

from src.ingestion.base import SourceDocument

_STRIP_TAGS = ["script", "style", "nav", "footer", "header", "aside",
               "form", "noscript", "iframe", "button"]


def extract_text(html, fallback_title=""):
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(_STRIP_TAGS):
        tag.decompose()

    title = fallback_title
    if soup.title and soup.title.get_text(strip=True):
        title = soup.title.get_text(strip=True)

    # prefer semantic containers when the page has them
    main = soup.find("main") or soup.find("article") or soup.body or soup
    lines = [line.strip() for line in main.get_text("\n").splitlines()]
    text = "\n".join(line for line in lines if line)
    return title, text


def load_url(url, timeout=15):
    resp = requests.get(
        url,
        timeout=timeout,
        headers={"User-Agent": "research-assistant/0.1 (personal project)"},
    )
    resp.raise_for_status()
    title, text = extract_text(resp.text, fallback_title=url)
    if not text:
        return []
    return [SourceDocument(
        content=text,
        source_type="web",
        source_ref=url,
        title=title,
    )]
