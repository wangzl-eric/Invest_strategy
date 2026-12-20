"""Idempotent, additive schema migrations (the repo has no Alembic).

``create_all`` creates missing tables but never adds columns to existing ones.
Each entry below adds one nullable column if it is absent; safe to run on every
``init_db()``.
"""

from __future__ import annotations

from typing import List, Tuple

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

# (table, column, SQL type + default)
ADDITIVE_COLUMNS: List[Tuple[str, str, str]] = [
    ("experiment_ledger", "evidence_tier", "VARCHAR DEFAULT 'novel'"),
    ("experiment_ledger", "final_run", "BOOLEAN DEFAULT 0"),
    ("experiment_ledger", "idea_ids", "VARCHAR DEFAULT ''"),
    # G200: a row written after the fact says so (old rows read 0 / NULL / NULL)
    ("experiment_ledger", "recorded_late", "BOOLEAN DEFAULT 0"),
    ("experiment_ledger", "ran_at", "VARCHAR"),
    ("experiment_ledger", "source_ref", "VARCHAR"),
    ("signal_ledger", "recorded_late", "BOOLEAN DEFAULT 0"),
    ("signal_ledger", "ran_at", "VARCHAR"),
    ("signal_ledger", "source_ref", "VARCHAR"),
]


def ensure_columns(engine: Engine) -> List[str]:
    """Add any missing ADDITIVE_COLUMNS; returns the ``table.column`` names added."""
    insp = inspect(engine)
    tables = set(insp.get_table_names())
    added: List[str] = []
    with engine.begin() as conn:
        for table, column, ddl in ADDITIVE_COLUMNS:
            if table not in tables:
                continue  # create_all builds it with every column
            existing = {c["name"] for c in insp.get_columns(table)}
            if column not in existing:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
                added.append(f"{table}.{column}")
    return added


__all__ = ["ADDITIVE_COLUMNS", "ensure_columns"]
