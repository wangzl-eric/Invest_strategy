"""UTC instants read from parquet stay tz-aware on every DuckDB version (TOOL-7, DX58)."""

from __future__ import annotations

import duckdb
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from alpha_research.quant_data.duck import fetch_frame


@pytest.mark.unit
@pytest.mark.parametrize("zone", ["UTC", "Asia/Singapore"])
def test_nanosecond_utc_instants_keep_their_zone(tmp_path, zone):
    instants = pd.to_datetime(["2024-01-02 21:00:00.123456789", None], utc=True)
    path = tmp_path / "t.parquet"
    pq.write_table(
        pa.table(
            {
                "session_date": pa.array(
                    pd.to_datetime(["2024-01-02", "2024-01-03"]),
                    type=pa.timestamp("ns"),
                ),
                "close_available_at": pa.array(
                    instants, type=pa.timestamp("ns", tz="UTC")
                ),
            }
        ),
        path,
    )
    con = duckdb.connect()
    try:
        con.execute(f"SET TimeZone='{zone}'")
        frame = fetch_frame(
            con.execute(f"SELECT * FROM read_parquet('{path}') ORDER BY session_date")
        )
    finally:
        con.close()

    got = frame["close_available_at"]
    assert got.dt.tz is not None
    # the same instant, truncated to the microsecond; the missing one stays missing
    assert got.iloc[0] == pd.Timestamp("2024-01-02 21:00:00.123456", tz="UTC")
    assert pd.isna(got.iloc[1])
    # a plain date column is left tz-naive
    assert frame["session_date"].dt.tz is None
