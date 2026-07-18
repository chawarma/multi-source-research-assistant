from src.ingestion.web_loader import extract_text, load_url

HTML = """
<html><head><title>Solar Energy Basics</title>
<script>var tracking = true;</script></head>
<body>
<nav><a href="/">Home</a><a href="/about">About</a></nav>
<main>
  <h1>Solar Energy Basics</h1>
  <p>Photovoltaic cells convert sunlight directly into electricity.</p>
  <p>Module prices fell more than 80 percent over the last decade.</p>
</main>
<footer>Copyright 2026 — cookie policy</footer>
</body></html>
"""


def test_extract_text_strips_chrome():
    title, text = extract_text(HTML)
    assert title == "Solar Energy Basics"
    assert "Photovoltaic cells" in text
    assert "tracking" not in text       # script removed
    assert "cookie policy" not in text  # footer removed
    assert "About" not in text          # nav removed


def test_load_url_builds_document(monkeypatch):
    class FakeResponse:
        text = HTML
        def raise_for_status(self):
            pass

    monkeypatch.setattr("src.ingestion.web_loader.requests.get",
                        lambda *a, **kw: FakeResponse())
    docs = load_url("https://example.com/solar")
    assert len(docs) == 1
    assert docs[0].source_type == "web"
    assert docs[0].source_ref == "https://example.com/solar"
    assert docs[0].title == "Solar Energy Basics"
