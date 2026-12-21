"""IDEA-109 EDA: the standard panels (plan §7) and the post-hoc scope comparison of the failure review.

2026-12-21: written by researcher session rf-team-g160-bond-state (G228), after the three looks were recorded. Every
number here is descriptive. The book's return and the scope rows stop at 2021-12-31 (plan §9 keeps 2022-01 to
2024-01 unseen); the fly's structure (P1, P6) reads to 2025-09-30. Writes data/panels.json.

Usage (repo root, the ibkr-analytics env): python knowledge/studies/2026-12-21_eda_treasury-butterfly/run_panels.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda.data import load_etf_panel

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
_spec = importlib.util.spec_from_file_location("idea109_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)
flydata = checks.flydata
STEEP = (
    ROOT
    / "knowledge"
    / "studies"
    / "2026-12-16_eda_curve-steepener"
    / "results"
    / "daily.csv.gz"
)


def month_sum(r: pd.Series) -> pd.Series:
    return r.groupby(r.index.to_period("M")).sum()


def nw(x: pd.Series) -> dict:
    r = checks.nw_mean(x)
    return {"mean_pct": 100 * r["mean"], "t": r["t"], "n": r["n"]}


# --------------------------------------------------------------------------- scope (post hoc)


def variant(
    R: pd.DataFrame,
    *,
    factor=252,
    z=252,
    vol=63,
    rebalance="daily",
    band=0.0,
    state=None,
) -> dict:
    """The plan's book with one choice changed; training months from the plan book's first month (2012-09)."""
    d = flydata.fly_series(R, dict(factor=factor, vol=vol, z=z, ann=252))
    if rebalance == "weekly":
        week_end = (
            pd.Series(d.index, index=d.index)
            .groupby(d.index.to_period("W-FRI"))
            .transform("max")
            == d.index
        )
        for c in ("a", "b", "k"):
            d[c] = d[c].where(week_end).ffill()
        qn = (-d["z"].clip(-2, 2) / 2).where(week_end)
        if band > 0:
            held, out = np.nan, []
            for v in qn.to_numpy():
                if not np.isnan(v) and (np.isnan(held) or abs(v - held) > band):
                    held = v
                out.append(held)
            qn = pd.Series(out, index=d.index)
        d["q"] = qn.ffill()
        a1, b1 = d["a"].shift(1), d["b"].shift(1)
        d["r_fly"] = d["ZF"] + a1 * d["ZT"] + b1 * d["ZN"]
        d["r_tilde"] = d["k"].shift(1) * d["r_fly"]
        d["book_gross"] = d["q"].shift(1) * d["r_tilde"]
    c1 = flydata.costs(d, 1.0).where(d["book_gross"].notna())
    d["book_net1"] = d["book_gross"] - c1
    x = checks.train(d)
    x = x[x.index >= "2012-09-01"]
    if state is not None:
        x = x[state.reindex(x.index) == 0]
    g, n1 = month_sum(x["book_gross"].dropna()), month_sum(x["book_net1"].dropna())
    return {
        "gross": nw(g),
        "net1": nw(n1),
        "cost_year_pct": float(100 * 252 * c1.reindex(x.index).mean()),
        "turnover_year": float(252 * (x["q"] * x["k"]).diff().abs().mean()),
    }


def scope(ctx) -> dict:
    R = ctx.d[
        list(flydata.LEGS)
        + [f"px_{x}" for x in flydata.LEGS]
        + [f"roll_{x}" for x in flydata.LEGS]
    ]
    rows = {
        "plan: factor 252, z 252, daily": variant(R),
        "z window 63": variant(R, z=63),
        "z window 126": variant(R, z=126),
        "z window 504": variant(R, z=504),
        "factor window 126": variant(R, factor=126),
        "factor window 504": variant(R, factor=504),
        "weekly rebalancing": variant(R, rebalance="weekly"),
        "weekly, no-trade band 0.25": variant(R, rebalance="weekly", band=0.25),
        "z 63, weekly, band 0.25": variant(R, z=63, rebalance="weekly", band=0.25),
        "plan, outside zero_rates": variant(R, state=ctx.reg["zero_rates"]),
    }
    return {
        "rows": rows,
        "note": "post hoc, descriptive, training months from 2012-09 (train sandbox DX136); adds no look",
    }


# --------------------------------------------------------------------------- panels


def main() -> None:
    ctx = checks.build_context()
    d, m, reg = ctx.d, ctx.m, ctx.reg
    info = flydata.build_info()
    tr = checks.train(d)
    trm = checks.train(m)
    spy = load_etf_panel(["SPY"], clock=ctx.when)["ret"]["SPY"].reindex(d.index)
    out = {}

    # P1 input audit
    W, winfo = flydata.build_weekly()
    out["P1"] = {
        **info,
        "first_weights": str(d["a"].first_valid_index().date()),
        "first_fly_return_scaled": str(d["r_tilde"].first_valid_index().date()),
        "first_score": str(d["z"].first_valid_index().date()),
        "first_book": str(d["book_gross"].first_valid_index().date()),
        "a": {
            "mean": float(d["a"].mean()),
            "min": float(d["a"].min()),
            "max": float(d["a"].max()),
        },
        "b": {
            "mean": float(d["b"].mean()),
            "min": float(d["b"].min()),
            "max": float(d["b"].max()),
        },
        "k": {
            "mean": float(d["k"].mean()),
            "min": float(d["k"].min()),
            "max": float(d["k"].max()),
        },
        "pc_share": {
            "pc1": float(d["pc1_share"].mean()),
            "pc2": float(d["pc2_share"].mean()),
            "pc3": float(1 - d["pc1_share"].mean() - d["pc2_share"].mean()),
        },
        "a_by_year": {
            int(y): float(v) for y, v in d["a"].groupby(d.index.year).mean().items()
        },
        "b_by_year": {
            int(y): float(v) for y, v in d["b"].groupby(d.index.year).mean().items()
        },
        "k_by_year": {
            int(y): float(v) for y, v in d["k"].groupby(d.index.year).mean().items()
        },
        "weekly": {
            **winfo,
            "weekly_a_mean": float(W["a"].mean()),
            "weekly_b_mean": float(W["b"].mean()),
            "first_weekly_score": str(W["z"].first_valid_index().date()),
        },
        "auctions_counted": {
            t: checks.auction_path(d["r_tilde"], checks.auction_dates(ctx.when, t))[
                "auctions"
            ]
            for t in ("2Y", "5Y", "10Y")
        },
    }

    # P2 linear relation: the fly's beta to SPY and ZN per year (training)
    p2 = {}
    for y, x in tr.groupby(tr.index.year):
        j = pd.concat([x["r_tilde"], x["ZN"], spy.reindex(x.index)], axis=1).dropna()
        j.columns = ["f", "zn", "spy"]
        if len(j) < 60:
            continue
        p2[int(y)] = {
            "beta_zn": float(np.cov(j["f"], j["zn"])[0, 1] / j["zn"].var()),
            "beta_spy": float(np.cov(j["f"], j["spy"])[0, 1] / j["spy"].var()),
        }
    out["P2"] = {"by_year": p2}

    # P3 tails of the book (training)
    b = tr["book_net1"].dropna()
    bm = trm["book_net1"]
    zn, sp = tr["ZN"].reindex(b.index), spy.reindex(b.index)
    lo_zn, hi_zn = zn <= zn.quantile(0.1), zn >= zn.quantile(0.9)
    lo_sp = sp <= sp.quantile(0.1)
    out["P3"] = {
        "skew_daily": float(b.skew()),
        "kurt_daily": float(b.kurt()),
        "skew_monthly": float(bm.skew()),
        "skew_daily_gross": float(tr["book_gross"].dropna().skew()),
        "worst10_sessions": {
            str(k.date()): float(100 * v) for k, v in b.nsmallest(10).items()
        },
        "worst10_months": {
            str(trm.loc[k, "period"]): float(100 * v)
            for k, v in bm.nsmallest(10).items()
        },
        "mean_book_on_zn_worst10pct_days_bp": float(1e4 * b[lo_zn].mean()),
        "mean_book_on_zn_best10pct_days_bp": float(1e4 * b[hi_zn].mean()),
        "mean_book_on_spy_worst10pct_days_bp": float(1e4 * b[lo_sp].mean()),
        "corr_book_zn": float(b.corr(zn)),
        "corr_book_spy": float(b.corr(sp)),
        "max_drawdown_net1_pct": checks.max_drawdown(b),
        "max_drawdown_gross_pct": checks.max_drawdown(tr["book_gross"].dropna()),
    }

    # P4 regimes, z, half-life, by year
    states = {}
    for s in checks.PROXIES:
        st = reg[s].reindex(
            tr["book_gross"].dropna().index
        )  # the book's window, as the state returns use
        states[s] = {
            "in": int((st == 1).sum()),
            "out": int((st == 0).sum()),
            "unknown": int(st.isna().sum()),
        }
    by_year = {}
    for y, x in tr.groupby(tr.index.year):
        x = x.dropna(subset=["book_gross"])
        if not len(x):
            continue
        by_year[int(y)] = {
            "gross_pct": float(100 * x["book_gross"].sum()),
            "net1_pct": float(100 * x["book_net1"].sum()),
            "cost_pct": float(100 * x["cost1"].sum()),
            "mean_abs_z": float(x["z"].abs().mean()),
            "mean_abs_q": float(x["q"].abs().mean()),
        }
    out["P4"] = {
        "sessions_per_state_train": states,
        "by_year_train": by_year,
        "share_abs_z_over_2_train": float((tr["z"].abs() > 2).mean()),
        "gross_by_state_year_pct": {
            s: {
                lab: v["mean_year_pct"]
                for lab, v in checks.state_split(tr, reg[s], "book_gross").items()
            }
            for s in checks.PROXIES
        },
    }

    # P6 futures curve: front-to-next spread at the rolls (structure, to 2025-09)
    out["P6"] = {
        x: {
            "rolls": info[x]["rolls"],
            "roll_spread_mean_pts": info[x]["roll_spread_mean_pts"],
            "roll_spread_abs_mean_pts": info[x]["roll_spread_abs_mean_pts"],
            "reasons": info[x]["roll_reasons"],
        }
        for x in flydata.LEGS
    }
    # post hoc: how much of the futures fly do cash yield changes explain with free weights (is it the weighting or
    # delivery noise?), and the fly's own yield weights against the 2:1:1 cash fly
    from alpha_research.quant_data.research import load

    f = load("fred", ["DGS2", "DGS5", "DGS10"], flydata.START, ctx.when)
    yw = f.pivot_table(index="reference_date", columns="id", values="value")
    yw.index = pd.to_datetime(yw.index)
    dy = yw.diff()
    j = pd.concat([d["r_fly"], dy], axis=1).dropna()
    X = np.column_stack([np.ones(len(j)), j[["DGS2", "DGS5", "DGS10"]].to_numpy()])
    beta, *_ = np.linalg.lstsq(X, j["r_fly"].to_numpy(), rcond=None)
    res = j["r_fly"].to_numpy() - X @ beta
    out["P6"]["cash_free_weights_post_hoc"] = {
        "r2": float(1 - res.var() / j["r_fly"].var()),
        "weights_per_pct_yield": {
            "DGS2": float(beta[1]),
            "DGS5": float(beta[2]),
            "DGS10": float(beta[3]),
        },
        "sessions": int(len(j)),
        "note": "post hoc: OLS of the daily futures fly on the changes of the 2-, 5- and 10-year yields",
    }

    # P8 redundancy, training months
    bmon = month_sum(tr["book_net1"].dropna())
    steep = pd.read_csv(STEEP, index_col=0, parse_dates=True)["fut_steep"]
    p8 = {
        "zn": month_sum(tr["ZN"]),
        "steepener_idea097_futures": month_sum(steep[steep.index >= tr.index[0]]),
        "spy": month_sum(spy.reindex(tr.index).dropna()),
    }
    out["P8"] = {k: float(bmon.corr(v.reindex(bmon.index))) for k, v in p8.items()}
    out["P8"]["months"] = int(len(bmon))
    out["P8"][
        "idea049"
    ] = "no saved return series of IDEA-049's duration carry: not shown"

    # the page's curve (training only): the book net 1x (M-192), gross (M-193) and the always-long fly (M-194)
    curve = tr.loc[
        tr.index >= d["book_gross"].first_valid_index(),
        ["book_net1", "book_gross", "r_tilde"],
    ].fillna(0.0)
    curve.round(8).to_csv(
        HERE / "data" / "book_daily.csv.gz", compression={"method": "gzip", "mtime": 0}
    )
    # the worked cost example: mean settle and cost per unit of notional traded, per leg (training)
    ex = {}
    for x in flydata.LEGS:
        px = tr[f"px_{x}"]
        ex[x] = {
            "mean_px": float(px.mean()),
            "half_tick_bp": float(1e4 * (flydata.HALF_TICK[x] / px).mean()),
            "fee_bp": float(1e4 * (flydata.FEE / (px / 100 * flydata.FACE[x])).mean()),
        }
    ex["turnover_year_zf_units"] = float(252 * (tr["q"] * tr["k"]).diff().abs().mean())
    ex["mean_abs_a"], ex["mean_abs_b"], ex["mean_k"] = (
        float(tr["a"].abs().mean()),
        float(tr["b"].abs().mean()),
        float(tr["k"].mean()),
    )
    ex["cost_year_pct"] = float(100 * 252 * tr["cost1"].mean())
    roll_any = tr[[f"roll_{x}" for x in flydata.LEGS]].any(axis=1)
    ex["cost_on_roll_sessions_year_pct"] = float(
        100 * tr["cost1"].shift(-1)[roll_any].sum() / (len(tr) / 252)
    )
    out["cost_example"] = ex

    out["scope"] = scope(ctx)
    checks.PANELS_FILE.parent.mkdir(parents=True, exist_ok=True)
    checks.PANELS_FILE.write_text(json.dumps(out, indent=1, default=str))
    print(
        json.dumps(
            {
                "P3": {k: v for k, v in out["P3"].items() if "worst" not in k},
                "P6cash": out["P6"]["cash_free_weights_post_hoc"],
                "P8": out["P8"],
                "scope": {
                    k: (
                        round(v["gross"]["mean_pct"], 3),
                        round(v["gross"]["t"], 2),
                        round(v["net1"]["mean_pct"], 3),
                        round(v["net1"]["t"], 2),
                        round(v["cost_year_pct"], 2),
                    )
                    for k, v in out["scope"]["rows"].items()
                },
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
