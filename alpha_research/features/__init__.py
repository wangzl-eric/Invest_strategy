"""Research helpers used by the dashboard.

This module provides:
- DuckDB wrapper for fast SQL queries over Parquet data (``ResearchDB``)
- The legacy feature catalogue (``FeatureRegistry`` — metadata only)
"""

from alpha_research.features.duckdb_utils import ResearchDB
from alpha_research.features.features import FeatureRegistry

__all__ = [
    "ResearchDB",
    "FeatureRegistry",
]
