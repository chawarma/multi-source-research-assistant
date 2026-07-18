"""Create research.db with a small renewable-energy dataset.

Deterministic on purpose: the README examples and the numbers I quote in
docs stay reproducible across machines.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, text

from src import config

COUNTRIES = [
    # name, region, population_m
    ("Germany", "Europe", 84.5),
    ("France", "Europe", 68.2),
    ("Spain", "Europe", 48.3),
    ("Morocco", "Africa", 37.8),
    ("China", "Asia", 1425.0),
    ("United States", "North America", 335.0),
    ("Brazil", "South America", 216.0),
    ("India", "Asia", 1428.0),
]

# base TWh production in 2015 per (country, source), with a yearly growth factor
BASE = {
    ("Germany", "solar"): (38.0, 1.06), ("Germany", "wind"): (80.0, 1.05),
    ("Germany", "hydro"): (19.0, 1.00),
    ("France", "solar"): (7.0, 1.12), ("France", "wind"): (21.0, 1.08),
    ("France", "hydro"): (59.0, 1.00),
    ("Spain", "solar"): (14.0, 1.10), ("Spain", "wind"): (49.0, 1.04),
    ("Spain", "hydro"): (28.0, 0.99),
    ("Morocco", "solar"): (0.8, 1.25), ("Morocco", "wind"): (2.4, 1.15),
    ("Morocco", "hydro"): (2.0, 1.00),
    ("China", "solar"): (39.0, 1.28), ("China", "wind"): (186.0, 1.15),
    ("China", "hydro"): (1114.0, 1.02),
    ("United States", "solar"): (39.0, 1.20), ("United States", "wind"): (191.0, 1.09),
    ("United States", "hydro"): (250.0, 1.00),
    ("Brazil", "solar"): (0.1, 1.60), ("Brazil", "wind"): (21.6, 1.14),
    ("Brazil", "hydro"): (360.0, 1.00),
    ("India", "solar"): (7.0, 1.32), ("India", "wind"): (41.0, 1.08),
    ("India", "hydro"): (129.0, 1.01),
}

YEARS = range(2015, 2025)


def seed(database_url=None):
    engine = create_engine(database_url or config.DATABASE_URL)
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS energy_production"))
        conn.execute(text("DROP TABLE IF EXISTS countries"))
        conn.execute(text("""
            CREATE TABLE countries (
                name TEXT PRIMARY KEY,
                region TEXT NOT NULL,
                population_m REAL NOT NULL
            )
        """))
        conn.execute(text("""
            CREATE TABLE energy_production (
                id INTEGER PRIMARY KEY,
                country TEXT NOT NULL REFERENCES countries(name),
                year INTEGER NOT NULL,
                source TEXT NOT NULL,          -- solar | wind | hydro
                twh REAL NOT NULL,
                UNIQUE (country, year, source)
            )
        """))
        for name, region, pop in COUNTRIES:
            conn.execute(
                text("INSERT INTO countries VALUES (:n, :r, :p)"),
                {"n": name, "r": region, "p": pop},
            )
        rows = 0
        for (country, source), (base, growth) in BASE.items():
            for i, year in enumerate(YEARS):
                twh = round(base * (growth ** i), 2)
                conn.execute(
                    text("INSERT INTO energy_production (country, year, source, twh) "
                         "VALUES (:c, :y, :s, :t)"),
                    {"c": country, "y": year, "s": source, "t": twh},
                )
                rows += 1
    print(f"seeded {len(COUNTRIES)} countries, {rows} production rows "
          f"-> {database_url or config.DATABASE_URL}")


if __name__ == "__main__":
    seed()
