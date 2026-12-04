# 2026-12-04: created by researcher afml-etf-meta, assignment G55 (owner decisions DX72-DX74).
"""Sample count of plan.md s.2: which (session, ETF) cells exist. Data availability only, no returns.

A cell counts when the ETF has a total-return value that day and at least 252 earlier ones.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/count_sample.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import yaml

from alpha_research.signals.bundle import load_bundle
from alpha_research.signals.spec import SignalInput

HERE = Path(__file__).resolve().parent
CLOCK = "2021-12-31"
FIRST = "2006-01-01"
HISTORY = 252


def core_tickers() -> list:
    cfg = yaml.safe_load(Path("config/universe/core_etfs.yaml").read_text())
    rows = cfg.get("etfs", cfg.get("instruments", cfg.get("tickers")))
    if isinstance(rows, dict):
        rows = [{"ticker": k, **v} for k, v in rows.items()]
    return sorted(r["ticker"] for r in rows if r.get("role") == "core")


def main() -> None:
    names = core_tickers()
    assert len(names) == 104, len(names)
    bundle = load_bundle(
        [SignalInput(kind="etf_bars", ids=names)], research_clock=CLOCK
    )
    have = bundle.etf("tr_index")[names].sort_index().notna()
    assert have.index.max() <= pd.Timestamp(CLOCK)
    cells = have & (have.cumsum().shift(1, fill_value=0) >= HISTORY)
    per_day = cells.sum(axis=1)
    study, before = per_day.loc[FIRST:], per_day.loc[:"2005-12-31"]
    out = {
        "rule": "tr_index present that day and at least 252 earlier values; read: presence only",
        "clock": CLOCK,
        "etfs": len(names),
        "first_session": str(have.index.min().date()),
        "sessions_2006_2021": int(len(study)),
        "etf_days_2006_2021": int(study.sum()),
        "etf_days_before_2006": int(before.sum()),
        "etfs_first_session_by_year": {
            str(y): int(s.iloc[0]) for y, s in study.groupby(study.index.year)
        },
        "etf_days_by_year": {
            str(y): int(s.sum())
            for y, s in per_day.groupby(per_day.index.year)
            if s.sum()
        },
    }
    (HERE / "data" / "sample_count.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out))


if __name__ == "__main__":
    main()
