# 2026-12-04: created by researcher afml-etf-meta, assignment G55 (owner decisions DX72-DX74).
"""Every data read of this study. Nothing dated after LIMIT is returned (DX42; lead 2026-12-04).

Each read asks for no more than ``clock``, drops any later row itself (not every platform read cuts on
every date column), and asserts before it returns. No other module of the study may read data;
``selftest`` scans their source for that.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/loader.py selftest
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
LIMIT = pd.Timestamp("2025-09-30")  # the end of exploratory data
READS = re.compile(
    r"quant_data|load_bundle|signals\.bundle|feats\.load|read_parquet|read_csv|duckdb"
)


def stamp(clock: str) -> pd.Timestamp:
    ts = pd.Timestamp(clock)
    assert (
        ts <= LIMIT
    ), f"clock {ts.date()} is past the exploratory limit {LIMIT.date()}"
    return ts


def cut(frame, clock: str, column: str | None = None):
    """Rows dated at or before ``clock``: on ``column``, or on the index. Asserted."""
    ts = stamp(clock)
    dates = pd.to_datetime(frame.index if column is None else frame[column])
    out = frame[(dates <= ts).tolist()]
    kept = pd.to_datetime(out.index if column is None else out[column])
    assert not (kept > ts).any()
    return out


def panel(clock: str) -> dict:
    """G52's loader (ETF panel, macro, cash rate)."""
    import feats  # the G52 study folder, put on the path by base

    return {name: cut(x, clock) for name, x in feats.load(clock).items()}


def _bundle(clock: str, kind: str, ids: list):
    from alpha_research.signals.bundle import load_bundle
    from alpha_research.signals.spec import SignalInput

    stamp(clock)
    return load_bundle([SignalInput(kind=kind, ids=list(ids))], research_clock=clock)


def bars(clock: str, names: list, field: str = "tr_index") -> pd.DataFrame:
    return cut(
        _bundle(clock, "etf_bars", names).etf(field)[list(names)].sort_index(), clock
    )


def macro(clock: str, series: list) -> pd.DataFrame:
    """FRED series, point in time (indexed by availability date)."""
    return cut(_bundle(clock, "fred", series).macro(), clock)


def wide(clock: str, dataset: str, ids: list, start: str, fields) -> dict:
    """field -> date x id."""
    from alpha_research.quant_data import research

    stamp(clock)
    out = research.load_wide(
        dataset, list(ids), start, clock, research_clock=clock, fields=fields
    )
    return {name: cut(frame, clock) for name, frame in out.items()}


def events(clock: str, ids: list, start: str) -> pd.DataFrame:
    from alpha_research.quant_data import research

    stamp(clock)
    out = research.load("events", list(ids), start, clock, research_clock=clock)
    return cut(out, clock, "reference_date")


def lake_rows(clock: str, date_column: str, start: str, **query) -> pd.DataFrame:
    """A raw lake scan, cut on ``date_column``: the scan does not cut on every date column."""
    from alpha_research.quant_data.lake import scan

    stamp(clock)
    return cut(scan(start=start, end=clock, **query), clock, date_column)


def results(name: str) -> pd.DataFrame:
    """A table this study wrote itself (its data folder), not platform data."""
    path = (HERE / "data" / name).resolve()
    assert path.parent == HERE / "data"
    return pd.read_csv(path)


def selftest() -> None:
    days = pd.to_datetime(["2021-12-30", "2021-12-31", "2022-01-03", "2026-01-05"])
    frame = pd.DataFrame({"ex_date": days.astype(str), "x": range(4)}, index=days)
    assert list(cut(frame, "2021-12-31")["x"]) == [0, 1]
    assert list(cut(frame.reset_index(drop=True), "2021-12-31", "ex_date")["x"]) == [
        0,
        1,
    ]
    assert list(cut(frame["x"], "2025-09-30")) == [0, 1, 2]
    try:
        cut(frame, "2025-10-01")
    except AssertionError:
        pass
    else:
        raise AssertionError("a clock past the limit must be refused")
    other = {
        p.name: sorted(set(READS.findall(p.read_text())))
        for p in HERE.glob("*.py")
        if p.name != "loader.py"
    }
    assert not any(other.values()), f"data read outside loader.py: {other}"
    print("selftest ok;", len(other), "other modules, none reads data")


if __name__ == "__main__":
    {"selftest": selftest}[sys.argv[1]]()
