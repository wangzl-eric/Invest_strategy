"""IDEA-113 EDA: the standard panels (eda_plan.md §7), the daily books for the page, and the failure review's reads.
Run after the looks (2026-12-22, researcher session rf-team-g160-bond-state, G231).

Writes data/panels.json, data/book_daily.csv.gz (training, 1993-05 to 2021-12) and data/night_day.csv.gz (the
cumulative night and day to 2025-09, descriptive). The failure review decomposes the recorded edge by year and by
state: no new pairing of a signal with later returns.

Usage (repo root): python knowledge/studies/2026-12-21_eda_overnight-sp/run_panels.py
"""

from __future__ import annotations

import gzip
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("idea113_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)
odata = checks.odata
TRAIN_END = odata.TRAIN_END
M010 = Path(
    "/Users/zelin/PA Investment/Invest_strategy/data/backtest_runs/d8cba4eb/daily_returns.parquet"
)


def mdd(r: pd.Series) -> float:
    w = (1 + r.fillna(0)).cumprod()
    return float(100 * (w / w.cummax() - 1).min())


def write_gz(df: pd.DataFrame, name: str) -> None:
    with gzip.GzipFile(HERE / "data" / name, "wb", mtime=0) as fh:
        fh.write(df.round(8).to_csv().encode())


def main() -> None:
    from knowledge.shared.eda.data import load_fred

    ctx = checks.build_context()
    d, b = ctx.d, ctx.b
    bt = b[b.index <= TRAIN_END]
    out: dict = {}

    # P1
    divs = d["div"].gt(0).groupby(d.index.year).sum()
    out["P1"] = {
        "first_session": str(d.index[0].date()),
        "sessions_to_2025_09": int(len(d)),
        "dividend_sessions_per_year": {int(k): int(v) for k, v in divs.items()},
        "w_mean": float(bt["w"].mean()),
        "w_capped_share": float((bt["w"] >= odata.CAP - 1e-9).mean()),
        "w_by_year": {
            int(k): float(v) for k, v in bt["w"].groupby(bt.index.year).mean().items()
        },
        "identity_max_err": float(
            ((1 + d["rN"]) * (1 + d["rD"]) - (1 + d["rA"])).abs().max()
        ),
    }
    # P2: beta of the book (excess, 1x) to SPY's all-day return the same session and the next
    x = pd.concat(
        [bt["night_1x"], bt["hold"], bt["hold"].shift(-1).rename("next")], axis=1
    ).dropna()
    beta = lambda y, z: float(np.cov(y, z)[0, 1] / np.var(z, ddof=1))  # noqa: E731
    out["P2"] = {
        "beta_same": beta(x["night_1x"], x["hold"]),
        "beta_next": beta(x["night_1x"], x["next"]),
    }
    # P3
    out["P3"] = {
        "worst_nights": {str(k.date()): float(100 * v) for k, v in d["rN"].nsmallest(10).items()},
        "worst_days": {str(k.date()): float(100 * v) for k, v in d["rD"].nsmallest(10).items()},
        "skew": {k: float(d[k].skew()) for k in ("rN", "rD", "rA")},
        "train": {
            "book_1x": {"ann_pct": float(100 * 252 * bt["night_1x"].mean()), "vol_pct": float(100 * np.sqrt(252) * bt["night_1x"].std()), "mdd_pct": mdd(bt["night_1x"])},
            "book_gross": {"ann_pct": float(100 * 252 * bt["night_gross"].mean()), "vol_pct": float(100 * np.sqrt(252) * bt["night_gross"].std()), "mdd_pct": mdd(bt["night_gross"])},
            "hold": {"ann_pct": float(100 * 252 * bt["hold"].mean()), "vol_pct": float(100 * np.sqrt(252) * bt["hold"].std()), "mdd_pct": mdd(bt["hold"])},
        },
    }  # fmt: skip
    # P4: states, edge by year
    reg = ctx.reg.reindex(bt.index).shift(1).fillna(0)
    out["P4"] = {
        "sessions_in_state_train": {p: int(reg[p].sum()) for p in checks.PROXIES},
        "sessions_train": int(len(bt)),
        "edge_by_year_pct": {
            int(y): {"gross": float(100 * g["edge_gross"].sum()), "net_1x": float(100 * g["edge_1x"].sum()), "floor": float(100 * g["edge_floor"].sum())}
            for y, g in b.groupby(b.index.year)
            if y <= 2021
        },
    }  # fmt: skip
    # P8: monthly edge vs SPY excess, M-010, change in VIX (training)
    mon = odata.monthly(bt, ["edge_1x", "hold"])
    m010 = pd.read_parquet(M010)["returns"]
    m010.index = pd.DatetimeIndex(m010.index)
    m010m = m010.groupby(m010.index.to_period("M")).apply(
        lambda r: float(np.expm1(np.log1p(r).sum()))
    )
    m010m.index = m010m.index.to_timestamp("M")
    vix = load_fred(["VIXCLS"], start="1993-01-01", clock="2021-12-31")["VIXCLS"]
    vixm = vix.groupby(vix.index.to_period("M")).last()
    vixm.index = vixm.index.to_timestamp("M")
    j = mon.join(m010m.rename("m010")).join(vixm.diff().rename("dvix"))
    out["P8"] = {
        "corr_spy_excess": float(j["edge_1x"].corr(j["hold"])),
        "corr_m010": float(j["edge_1x"].corr(j["m010"])),
        "m010_months": int(j["m010"].notna().sum()),
        "corr_dvix": float(j["edge_1x"].corr(j["dvix"])),
    }
    # failure review: the edge by decade and side, the cost arithmetic, bear-state decomposition

    def ann(s):
        return float(100 * 252 * s.mean())

    out["failure_review"] = {
        "by_period": {
            lab: {
                "night_pct_yr": ann(d.loc[a:z, "rN"]),
                "day_pct_yr": ann(d.loc[a:z, "rD"]),
                "edge_gross_pct_yr": ann(b.loc[a:z, "edge_gross"]),
                "edge_1x_pct_yr": ann(b.loc[a:z, "edge_1x"]),
                "w": float(b.loc[a:z, "w"].mean()),
                "cost_1x_pct_yr": float(
                    100 * 252 * 2 * b.loc[a:z, "w"].mean() * odata.COST_1X
                ),
                "cost_floor_pct_yr": float(
                    100 * 252 * 2 * b.loc[a:z, "w"].mean() * odata.COST_FLOOR
                ),
            }
            for lab, a, z in (
                ("1993-1999", "1993", "1999"),
                ("2000-2009", "2000", "2009"),
                ("2010-2021", "2010", "2021"),
            )
        },
        "train_mean_edge_1x_pct_yr": ann(bt["edge_1x"]),
        "stale_open_sessions_2016_2017": int(
            ((d["open"] - d["close"].shift(1)).abs() < 1e-6).loc["2016":"2017"].sum()
        ),
        "night_mean_bp_2016_2017": float(1e4 * d.loc["2016":"2017", "rN"].mean()),
    }
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / "data" / "panels.json").write_text(json.dumps(out, indent=1) + "\n")
    write_gz(bt[["night_1x", "night_floor", "hold"]], "book_daily.csv.gz")
    nd = d[["rN", "rD", "rA"]]
    write_gz(nd, "night_day.csv.gz")
    print(
        json.dumps({k: out[k] for k in ("P2", "P3", "P8", "failure_review")}, indent=1)[
            :4000
        ]
    )


if __name__ == "__main__":
    main()
