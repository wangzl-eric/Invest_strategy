"""IDEA-112 EDA: the standard panels (eda_plan.md §7), the daily tilt book for the page, and the failure review's
descriptive reads. Run after the looks (2026-12-21, researcher session rf-team-g160-bond-state, G229).

Writes data/panels.json and data/book_daily.csv.gz. Every market return read here ends by 2021-12-31; the filing
counts read to 2025-09-30. The failure review reads the recorded P7-2 series by year and the score's path: no new
pairing of the score with later returns (the skill's guard: that would be a look).

Usage (repo root): python knowledge/studies/2026-12-21_eda_insider-market-tilt/run_panels.py
"""

from __future__ import annotations

import gzip
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda.stats import mean_nw

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("idea112_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)
idata = checks.idata
TRAIN_END = idata.TRAIN_END
M010 = Path(
    "/Users/zelin/PA Investment/Invest_strategy/data/backtest_runs/d8cba4eb/daily_returns.parquet"
)


def compound(r: pd.Series) -> float:
    return float(np.expm1(np.log1p(r.dropna()).sum()))


def daily_book(ctx) -> pd.DataFrame:
    """The tilt book day by day: m_t held from the close of session t+1; cost |dm| x 2 bp on the first day held."""
    mk, d = ctx.mk, ctx.d
    days = mk.days
    m = d["m"].dropna()
    pos = days.get_indexer(m.index)
    first = pd.Series(m.to_numpy(), index=days[np.minimum(pos + 2, len(days) - 1)])
    w = first.reindex(days).ffill()
    dm = first.diff().abs()
    dm.iloc[0] = abs(first.iloc[0] - 1.0)
    cost = (dm * idata.COST_SIDE).reindex(days).fillna(0.0)
    spy = mk.ex["SPY"]
    out = pd.DataFrame({"tilt": w * spy - cost, "hold": spy}).dropna()
    return out[(out.index > first.index[0]) & (out.index <= TRAIN_END)]


def main() -> None:
    ctx = checks.build_context()
    d, mk, f4 = ctx.d, ctx.mk, ctx.f4
    x = idata.train(ctx.x)
    out: dict = {}

    # ---------------------------------------------------------------- P1 audit
    yr = d.groupby(d.index.year)
    sold = d["sell"]
    out["P1"] = {
        "by_year": {
            int(y): {
                "buy_filings_month": float(g["buy_filings"].mean()),
                "purchasing_issuers": float(g["buy"].mean()),
                "selling_issuers": float(g["sell"].mean()),
                "filing_issuers": float(g["active"].mean()),
                "b": float(g["b"].mean()),
            }
            for y, g in yr
        },
        "first_score": str(d["s"].first_valid_index().date()),
        "month_ends": int(d["s"].notna().sum()),
        "spy_missing_sessions_2006_2021": int(mk.ret["SPY"].loc["2006":"2021"].isna().sum()),
        "periods": {"first": [str(x["start"].iloc[0].date()), str(x["end"].iloc[0].date())],
                    "last": [str(x["start"].iloc[-1].date()), str(x["end"].iloc[-1].date())], "n": int(len(x))},
    }  # fmt: skip
    # dating lag: purchasing issuers counted to t-1 against to t (filed on t itself)
    buy = f4[f4["od"] & f4["buy"]]
    lag = []
    for t, prev in d["prev"].items():
        lo = prev - pd.DateOffset(months=3)
        a = buy[(buy["filing_date"] > lo) & (buy["filing_date"] <= prev)][
            "cik"
        ].nunique()
        b = buy[(buy["filing_date"] > lo) & (buy["filing_date"] <= t)]["cik"].nunique()
        lag.append((b - a) / b if b else np.nan)
    out["P1"]["dating_lag_share_mean"] = float(np.nanmean(lag))
    out["P1"]["dating_lag_share_max"] = float(np.nanmax(lag))
    _ = sold

    # ---------------------------------------------------------------- P3 tails (training)
    tl = x["tilt_net1"]
    worst = tl.nsmallest(5)
    book = daily_book(ctx)

    def mdd(r):
        w = (1 + r).cumprod()
        return float(100 * (w / w.cummax() - 1).min())

    out["P3"] = {
        "worst_months": {str(k.date()): float(100 * v) for k, v in worst.items()},
        "best_months": {str(k.date()): float(100 * v) for k, v in tl.nlargest(5).items()},
        "skew": float(tl.skew()),
        "vol_year_pct": float(100 * tl.std() * np.sqrt(12)),
        "daily": {"tilt_mdd_pct": mdd(book["tilt"]), "hold_mdd_pct": mdd(book["hold"]),
                  "tilt_vol_pct": float(100 * book["tilt"].std() * np.sqrt(252)),
                  "hold_vol_pct": float(100 * book["hold"].std() * np.sqrt(252)),
                  "tilt_ann_pct": float(100 * book["tilt"].mean() * 252), "hold_ann_pct": float(100 * book["hold"].mean() * 252),
                  "start": str(book.index[0].date()), "end": str(book.index[-1].date())},
    }  # fmt: skip

    # ---------------------------------------------------------------- P4 states and persistence
    me = d[d.index <= TRAIN_END]
    out["P4"] = {
        "months_in_state_train": {
            p: int(me[p].fillna(0).sum()) for p in checks.PROXIES
        },
        "months_train": int(len(me)),
        "autocorr_s": {str(k): float(d["s"].autocorr(k)) for k in (1, 3, 12)},
        "s_share_at_clip": float((d["s"].abs() >= 2).mean()),
        "m_range": [float(d["m"].min()), float(d["m"].max())],
    }

    # ---------------------------------------------------------------- P8 redundancy (training months)
    m010 = pd.read_parquet(M010)["returns"]
    m010.index = pd.DatetimeIndex(m010.index)
    m010_per = pd.Series(
        [
            compound(m010[(m010.index > s) & (m010.index <= e)])
            for s, e in zip(x["start"], x["end"])
        ],
        index=x.index,
    )
    m010_per[x["end"] > m010.index.max()] = np.nan
    out["P8"] = {
        "corr_spy_excess": float(tl.corr(x["spy"])),
        "corr_spy_trailing_126": float(tl.corr(d["spy_126"].reindex(x.index))),
        "corr_m010": float(tl.corr(m010_per)),
        "m010_months": int(m010_per.notna().sum()),
        "idea052": "no saved series: IDEA-052 has no recorded run or study series",
    }

    # ---------------------------------------------------------------- failure review (descriptive, recorded series)
    by_year = tl.groupby(tl.index.year)
    total = float(tl.sum())
    top = tl.sort_values(ascending=False)
    path = d.loc["2019-10-31":"2021-06-30", ["b", "s", "m", "buy", "active"]]
    out["failure_review"] = {
        "by_year": {int(y): {"sum_pct": float(100 * g.sum()), "months": int(len(g)), "mean_m": float(x.loc[g.index, "m"].mean())}
                    for y, g in by_year},
        "total_sum_pct": 100 * total,
        "top3_share_of_total": float(top.iloc[:3].sum() / total),
        "top3": {str(k.date()): float(100 * v) for k, v in top.iloc[:3].items()},
        "without_top3": mean_nw(tl.drop(top.index[:3]), lags=1),
        "path_2019_2021": {str(k.date()): {c: float(v[c]) for c in path.columns} for k, v in path.iterrows()},
        "hit_rate": float((tl > 0).mean()),
        "spy_by_m_side": {
            "m_above_1": {"months": int((x["m"] > 1).sum()), "spy_mean_pct": float(100 * x.loc[x["m"] > 1, "spy"].mean())},
            "m_below_1": {"months": int((x["m"] < 1).sum()), "spy_mean_pct": float(100 * x.loc[x["m"] < 1, "spy"].mean())},
        },
    }  # fmt: skip
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / "data" / "panels.json").write_text(
        json.dumps(out, indent=1, default=float) + "\n"
    )
    with gzip.GzipFile(HERE / "data" / "book_daily.csv.gz", "wb", mtime=0) as fh:
        fh.write(book.round(8).to_csv().encode())
    # monthly series for the page (score to 2025-09; returns to 2021-12)
    mon = d[["b", "bS", "s", "m", "buy", "active", "buy_filings"]].join(
        x[["spy", "tilt_net1", "book"]]
    )
    with gzip.GzipFile(HERE / "data" / "monthly.csv.gz", "wb", mtime=0) as fh:
        fh.write(mon.round(6).to_csv().encode())
    print(
        json.dumps({k: out[k] for k in ("P3", "P4", "P8")}, indent=1, default=float)[
            :2500
        ]
    )
    print(json.dumps(out["failure_review"], default=float)[:1800])


if __name__ == "__main__":
    main()
