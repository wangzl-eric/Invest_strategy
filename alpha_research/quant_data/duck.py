"""Fetch a DuckDB result as pandas with the same timestamp types on DuckDB 1.x and 2.x.

DuckDB 1.x reads a nanosecond UTC parquet timestamp as ``TIMESTAMP WITH TIME ZONE``:
microseconds, tz-aware. DuckDB 2.x reads it as ``TIMESTAMPTZ_NS`` and hands pandas a
**tz-naive** column holding UTC wall times. The lake's availability instants are such
columns, so every point-in-time read goes through :func:`fetch_frame` (TOOL-7, DX58).
"""

from __future__ import annotations

from typing import Any

import pandas as pd

_NANO_UTC = "TIMESTAMPTZ_NS"


def fetch_frame(result: Any) -> pd.DataFrame:
    """``result.fetch_df()`` for an executed query, with UTC instants kept tz-aware.

    A ``TIMESTAMPTZ_NS`` column becomes ``datetime64[us, UTC]`` truncated to the
    microsecond, which is exactly what DuckDB 1.x returns for the same file.
    """
    types = [(column[0], str(column[1])) for column in result.description or []]
    frame = result.fetch_df()
    for name, kind in types:
        if kind == _NANO_UTC:
            instants = frame[name].dt.tz_localize("UTC")
            frame[name] = instants.dt.floor("us").dt.as_unit("us")
    return frame


__all__ = ["fetch_frame"]
