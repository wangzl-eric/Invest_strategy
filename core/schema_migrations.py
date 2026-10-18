"""Additive schema sync: add model columns that an existing table is missing.

``Base.metadata.create_all`` creates missing *tables* but never touches existing
ones, so a new column on a model (e.g. ``positions.conid``) would make every query
on an older database fail. ``add_missing_columns`` closes that gap, and only that:

* it only ever runs ``ALTER TABLE ... ADD COLUMN`` (plus ``CREATE INDEX`` for
  indexes declared on those columns) — never drops, renames or retypes anything,
  so it is safe to run on every start;
* added columns are nullable with no server default (existing rows read NULL;
  the ORM applies Python-side defaults to new rows);
* it is idempotent and works on SQLite and PostgreSQL.

Anything that is not a pure addition needs a real migration.
"""

import logging
from typing import List

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.sql.schema import MetaData

logger = logging.getLogger(__name__)


def add_missing_columns(engine: Engine, metadata: MetaData) -> List[str]:
    """Add every model column missing from its existing table; returns "table.column"s."""
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    preparer = engine.dialect.identifier_preparer
    added = []
    with engine.begin() as conn:
        for table in metadata.sorted_tables:
            if table.name not in existing_tables:
                continue  # create_all handles new tables
            present = {c["name"] for c in inspector.get_columns(table.name)}
            for column in table.columns:
                if column.name in present:
                    continue
                col_type = column.type.compile(dialect=engine.dialect)
                conn.execute(
                    text(
                        f"ALTER TABLE {preparer.quote(table.name)} "
                        f"ADD COLUMN {preparer.quote(column.name)} {col_type}"
                    )
                )
                added.append(f"{table.name}.{column.name}")
            # Indexes declared on the columns just added (index=True)
            new_cols = {
                a.split(".", 1)[1] for a in added if a.startswith(f"{table.name}.")
            }
            for index in table.indexes:
                if new_cols & {c.name for c in index.columns}:
                    index.create(bind=conn, checkfirst=True)
    if added:
        logger.info(f"Added missing columns: {', '.join(added)}")
    return added
