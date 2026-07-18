import os
import sys
from pathlib import Path

# make "src" importable and force offline providers before src.config loads
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["EMBEDDING_PROVIDER"] = "hashing"
os.environ["LLM_PROVIDER"] = "openai"  # never instantiated in tests

import pytest
from sqlalchemy import text

from src.ingestion.sql_loader import SQLSource


@pytest.fixture()
def sql_source(tmp_path):
    """A small seeded SQLite database in a temp file."""
    url = f"sqlite:///{tmp_path / 'test.db'}"
    source = SQLSource(url)
    with source.engine.begin() as conn:
        conn.execute(text(
            "CREATE TABLE energy_production ("
            "id INTEGER PRIMARY KEY, country TEXT, year INTEGER, "
            "source TEXT, twh REAL)"
        ))
        rows = [
            ("Germany", 2023, "solar", 61.2),
            ("Germany", 2023, "wind", 118.7),
            ("Spain", 2023, "solar", 42.4),
            ("Morocco", 2023, "wind", 6.7),
        ]
        for country, year, src_, twh in rows:
            conn.execute(
                text("INSERT INTO energy_production (country, year, source, twh) "
                     "VALUES (:c, :y, :s, :t)"),
                {"c": country, "y": year, "s": src_, "t": twh},
            )
    return source
