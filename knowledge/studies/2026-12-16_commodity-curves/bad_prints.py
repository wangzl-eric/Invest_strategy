"""G145 follow-up: reversed price jumps in the ETF lake, and what CPER's two bad prints did to two books.

Data check, not a look at any book's performance and not a trial.

1. Scan every ETF in the clean yfinance lake (etf_us and vix_etp) to 2025-09-30 for a daily total return with
   |log| > 25% that is reversed within two sessions (the next one or two log returns undo at least half of it).
   Also list every zero-volume session with |log| > 10% that is reversed the same way.
2. Size what CPER's two bad prints (2014-12-04 and 2015-02-02) did to:
   - the recorded base book: rp_trend_book_v1, review run d8cba4eb, its stored effective weights;
   - the G137 candidate: its daily weights saved by G138 (knowledge/studies/2026-12-15_eda_best-book).
   Each book is computed the way the engine earns it: yesterday's weight over the overnight gap, today's weight
   from the open to the close. "Fixed" prices treat the bad session as missing: CPER's open and close on that day
   are set to the previous close. The effect is the book's return with the bad prices minus the return with the
   fixed prices, day by day, in basis points of the book. The weights stay as stored, so a weight change the bad
   price caused through a volatility or trend estimate is not counted here.

Writes results/bad_prints.json. Reads the lake through the configured root, never an absolute path:
    DATA_LAKE_ROOT=<main checkout>/data_lake PYTHONPATH=. python <this folder>/bad_prints.py --runs-dir <data/backtest_runs>
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_research.quant_data.qconfig import QuantDataSettings

HERE = Path(__file__).resolve().parent
OUT = HERE / "results" / "bad_prints.json"
REPO = HERE.parents[2]
SCAN_TO = "2025-09-30"
BAD = {"CPER": ["2014-12-04", "2015-02-02"]}
RUN = "d8cba4eb"
CAND = (
    REPO / "knowledge/studies/2026-12-15_eda_best-book/results/holdout_weights.csv.gz"
)


def lake() -> Path:
    return Path(QuantDataSettings.from_env().data_lake_root)


def bars(universe: str, symbol: str) -> pd.DataFrame:
    f = lake() / f"clean/yfinance/bars/{universe}/1d/symbol={symbol}/part-000.parquet"
    d = pd.read_parquet(f).set_index("session_date")
    d.index = pd.to_datetime(d.index)
    return d.sort_index().loc[:SCAN_TO]


def reversed_at(r: np.ndarray, i: int) -> int:
    """Sessions after i within which the move at i is at least half undone (0 if not within two)."""
    for k in (1, 2):
        if i + k < len(r) and abs(r[i : i + k + 1].sum()) < 0.5 * abs(r[i]):
            return k
    return 0


def scan() -> dict:
    hits, zero_vol, n = [], [], {}
    for universe in ("etf_us", "vix_etp"):
        root = lake() / f"clean/yfinance/bars/{universe}/1d"
        symbols = sorted(p.name.split("=", 1)[1] for p in root.glob("symbol=*"))
        n[universe] = len(symbols)
        for sym in symbols:
            d = bars(universe, sym)
            r = np.log1p(d["ret_total"].fillna(0.0)).to_numpy()
            flat = (d[["open", "high", "low", "close"]].nunique(axis=1) == 1).to_numpy()
            vol = d["volume"].fillna(0).to_numpy()
            for i in np.flatnonzero(np.abs(r) > 0.10):
                k = reversed_at(r, i)
                if not k:
                    continue
                row = {
                    "universe": universe,
                    "symbol": sym,
                    "date": str(d.index[i].date()),
                    "ret_pct": round(100 * float(d["ret_total"].iat[i]), 1),
                    "next_pct": [
                        round(100 * float(x), 1)
                        for x in d["ret_total"].iloc[i + 1 : i + k + 1]
                    ],
                    "volume": int(vol[i]),
                    "open_high_low_close_equal": bool(flat[i]),
                }
                if abs(r[i]) > 0.25:
                    hits.append(row)
                if vol[i] == 0:
                    zero_vol.append(row)
    return {"symbols": n, "hits_over_25pct": hits, "zero_volume_over_10pct": zero_vol}


def raw_pulls(symbol: str, days: list[str]) -> dict:
    """The same sessions in every raw yfinance pull: a re-pull that changed them would show here."""
    out = {}
    for f in sorted(
        (lake() / "raw/yfinance/bars/etf_us/1d").glob(f"ingest=*/{symbol}.parquet")
    ):
        d = pd.read_parquet(f).set_index("session_date")
        d.index = pd.to_datetime(d.index)
        out[f.parent.name] = {
            day: d.loc[day, ["open", "high", "low", "close", "volume"]]
            .astype(float)
            .round(4)
            .tolist()
            for day in days
        }
    return out


def copper_futures(days: list[str]) -> dict:
    """COMEX copper front month (signed-off CME chain) on the session before, of and after each bad print."""
    from alpha_research.quant_data.futures.continuous import by_session, continuous

    hg = by_session(continuous("HG", "2014-11-01", "2015-03-01")).series["unadjusted"]
    out = {}
    for day in days:
        i = hg.index.get_loc(pd.Timestamp(day))
        s = hg.iloc[i - 1 : i + 2]
        out[day] = {str(k.date()): round(float(v), 4) for k, v in s.items()}
    return out


def engine_return(w: pd.DataFrame, px: pd.DataFrame, op: pd.DataFrame) -> pd.Series:
    """Yesterday's weight over the overnight gap plus today's from the open (the engine's next-open convention)."""
    px, op = px.reindex(index=w.index, columns=w.columns), op.reindex(
        index=w.index, columns=w.columns
    )
    gap = (op / px.shift(1) - 1.0).fillna(0.0)
    day = (px / op - 1.0).fillna(0.0)
    return (w.shift(1).fillna(0.0) * gap + w * day).sum(axis=1)


def fixed(px: pd.DataFrame, op: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    px, op = px.copy(), op.copy()
    for sym, days in BAD.items():
        for day in days:
            i = px.index.get_loc(pd.Timestamp(day))
            prev = px[sym].iat[i - 1]
            px.loc[px.index[i], sym] = prev
            op.loc[op.index[i], sym] = prev
    return px, op


def effect(name: str, w: pd.DataFrame, px: pd.DataFrame, op: pd.DataFrame) -> dict:
    w = w.loc[:"2021-12-31"]
    bad = engine_return(w, px, op)
    good = engine_return(w, *fixed(px, op))
    diff = (bad - good)[lambda s: s.abs() > 0]
    days = {}
    for sym, ds in BAD.items():
        for day in ds:
            i = w.index.get_loc(pd.Timestamp(day))
            days[day] = {
                "weight_held_into_the_gap": round(float(w[sym].iat[i - 1]), 6),
                "weight_on_the_bad_day": round(float(w[sym].iat[i]), 6),
                "weight_next_day": round(float(w[sym].iat[i + 1]), 6),
            }
    return {
        "book": name,
        "cper_weights": days,
        "effect_by_day_bp": {
            str(k.date()): round(1e4 * float(v), 3) for k, v in diff.items()
        },
        "effect_by_year_bp": {
            str(y): round(1e4 * float(v.sum()), 3)
            for y, v in diff.groupby(diff.index.year)
        },
        "effect_total_bp": round(1e4 * float(diff.sum()), 3),
    }


def main(runs_dir: Path) -> None:
    days = [d for ds in BAD.values() for d in ds]
    runs = runs_dir / RUN / "stages"
    px = pd.read_parquet(runs / "01_data/prices.parquet")
    op = pd.read_parquet(runs / "01_data/opens.parquet")
    rec_w = pd.read_parquet(runs / "05_portfolio/effective_weights.parquet")
    cand_w = pd.read_csv(CAND, index_col=0, parse_dates=True)
    out = {
        "note": __doc__.split("\n\n")[0],
        "scan_to": SCAN_TO,
        "scan": scan(),
        "cper_raw_pulls": raw_pulls(
            "CPER",
            [
                x
                for d in days
                for x in (d, str((pd.Timestamp(d) + pd.offsets.BDay(1)).date()))
            ],
        ),
        "copper_futures_front_month": copper_futures(days),
        "books": [
            effect(f"recorded base book (rp_trend_book_v1, run {RUN})", rec_w, px, op),
            effect("G137 candidate (daily weights saved by G138)", cand_w, px, op),
        ],
    }
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(
        json.dumps(
            {k: out[k] for k in ("copper_futures_front_month", "books")},
            indent=1,
            ensure_ascii=False,
        )
    )
    print(
        len(out["scan"]["hits_over_25pct"]),
        "hits over 25%;",
        len(out["scan"]["zero_volume_over_10pct"]),
        "zero-volume over 10%",
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs-dir", type=Path, required=True)
    main(ap.parse_args().runs_dir)
