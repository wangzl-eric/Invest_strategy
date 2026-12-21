"""IDEA-109 EDA: the declared P7 looks (eda_plan.md §5), each run once, training data only (to 2021-12-31).

2026-12-21: written by researcher session rf-team-g160-bond-state (G228), before any look and before the descriptive
checks (they read the book's training return, which is P7-3's content; plan §4 reads that column after P7-3).

- P7-1: run_look's own slope of the next 5 sessions' r~ on -z_{t-1} placed at t (NW lag 5 = the horizon).
- P7-2: the same slope on the weekly pysystemtrade fly: -z_w placed at w+1, so the return is week w+2; NW lag 2 (plan
  §5), the statistic's lag swapped for that call only.
- P7-3: the mean monthly return of the fixed book net of 1x costs, NW lag 1, the statistic swapped for that call only
  (as IDEA-079's and IDEA-108's run_looks.py).

Usage (repo root, the ibkr-analytics env): python knowledge/studies/2026-12-21_eda_treasury-butterfly/run_looks.py
[--plumbing: dry run, prints only n and dates]
"""

from __future__ import annotations

import importlib.util
import json
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda import predictive
from knowledge.shared.eda.predictive import Look, LookRefused, declared_looks, run_look
from knowledge.shared.eda.stats import mean_nw, ols_hac

RECORD = "--plumbing" not in sys.argv
HERE = Path(__file__).resolve().parent
PLAN = HERE / "eda_plan.md"
_spec = importlib.util.spec_from_file_location("idea109_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)
flydata = checks.flydata


@contextmanager
def swapped(stat_fn):
    orig = predictive.statistic
    predictive.statistic = stat_fn
    try:
        yield
    finally:
        predictive.statistic = orig


def mean_stat(look, score, returns):
    """P7-3: the mean of the forward series (NW t, lag 1)."""
    fwd = predictive.forward_returns(returns, look.horizon)
    s = score.iloc[:, 0] if isinstance(score, pd.DataFrame) else score
    f = fwd.iloc[:, 0] if isinstance(fwd, pd.DataFrame) else fwd
    d = pd.concat([s, f], axis=1).dropna()
    r = mean_nw(d.iloc[:, 1], lags=1)
    return {"ic_mean": r["mean"], "mean": r["mean"], "t": r["t"], "n": r["n"]}


def slope_stat(lags: int):
    """P7-2: run_look's own time-series slope, with NW lag ``lags`` in place of the horizon."""

    def stat(look, score, returns):
        fwd = predictive.forward_returns(returns, look.horizon)
        s = score.iloc[:, 0] if isinstance(score, pd.DataFrame) else score
        f = fwd.iloc[:, 0] if isinstance(fwd, pd.DataFrame) else fwd
        d = pd.concat([s, f], axis=1).dropna()
        fit = ols_hac(
            d.iloc[:, 1].to_numpy(),
            np.column_stack([np.ones(len(d)), d.iloc[:, 0]]),
            lags=lags,
        )
        b, se = float(fit["beta"][1]), float(fit["se"][1])
        return {
            "ic_mean": float(d.iloc[:, 0].corr(d.iloc[:, 1], method="spearman")),
            "slope": b,
            "t": b / se if se > 0 else float("nan"),
            "n": len(d),
        }

    return stat


def _look(look_id: str, horizon: int) -> Look:
    return Look(
        card="IDEA-109",
        look_id=look_id,
        family="rates_curve",
        evidence_tier="novel",
        horizon=horizon,
        question=declared_looks(PLAN)[look_id],
        scope="time_series",
    )


def _run(look_id, horizon, score, returns):
    try:
        return run_look(
            _look(look_id, horizon), score, returns, plan_path=PLAN, record=RECORD
        )
    except LookRefused as exc:
        if "already" not in str(exc):
            raise
        rows = [
            r
            for r in json.loads(checks.LOOKS_FILE.read_text())
            if r.get("look_id") == look_id
        ]
        return rows[-1]


def slope(x: pd.Series, y: pd.Series, lags: int) -> dict:
    z = pd.concat([x, y], axis=1).dropna()
    if len(z) < 30:
        return {"n": int(len(z))}
    fit = ols_hac(
        z.iloc[:, 1].to_numpy(),
        np.column_stack([np.ones(len(z)), z.iloc[:, 0]]),
        lags=lags,
    )
    b, se = float(fit["beta"][1]), float(fit["se"][1])
    return {"slope": b, "t": b / se if se > 0 else float("nan"), "n": int(len(z))}


def fwd_sum(r: pd.Series, h: int) -> pd.Series:
    return r[::-1].rolling(h, min_periods=h).sum()[::-1].shift(-1)


def main() -> None:
    ctx = checks.build_context()
    d, m = ctx.d, ctx.m
    W, winfo = flydata.build_weekly()

    # P7-1: daily, -z_{t-1} at t, the next 5 sessions of r~
    s1 = (-d["z"].shift(1)).rename("s")
    res = {
        "P7-1": _run(
            "P7-1", 5, pd.DataFrame({"s": s1}), pd.DataFrame({"r": d["r_tilde"]})
        )
    }

    # P7-2: weekly, -z_w at w+1, the return of week w+2
    s2 = (-W["z"].shift(1)).rename("s")
    with swapped(slope_stat(2)):
        res["P7-2"] = _run(
            "P7-2", 1, pd.DataFrame({"s": s2}), pd.DataFrame({"r": W["r_tilde"]})
        )

    # P7-3: the monthly book net of 1x; month m's return sits on month m's last session, read from the month-end before
    me = pd.DatetimeIndex(d.groupby(d.index.to_period("M")).tail(1).index)
    first = me.get_indexer([m.index[0]])[0]
    S = me[first - 1 : me.get_indexer([m.index[-1]])[0] + 1]
    b1 = m["book_net1"].reindex(S)
    with swapped(mean_stat):
        res["P7-3"] = _run(
            "P7-3", 1, pd.DataFrame({"on": 1.0}, index=S), pd.DataFrame({"b": b1})
        )

    if not RECORD:
        print({k: (v.get("n"), v.get("research_clock")) for k, v in res.items()})
        print("weekly:", winfo, "scored weeks", int(s2.notna().sum()))
        return

    # detail, training only: shown, not judged
    tr = checks.train(m)
    no_f5 = ~tr["period"].astype(str).isin(["2020-03", "2020-04"])
    detail = {
        "months_train": int(len(tr)),
        "first_month": str(tr["period"].iloc[0]),
        "last_month": str(tr["period"].iloc[-1]),
    }
    for lab in ("book_gross", "book_net1", "book_net2", "cost1", "r_tilde"):
        x = tr[lab]
        detail[lab] = {
            **checks.nw_mean(x),
            "sd": float(x.std()),
            "skew": float(x.skew()),
            "worst_month": float(x.min()),
            "worst_month_at": str(tr.loc[x.idxmin(), "period"]),
            "halves": {
                f"{a}..{b}": checks.nw_mean(
                    x[(tr["period"] >= pd.Period(a)) & (tr["period"] <= pd.Period(b))]
                )
                for a, b in checks.HALVES
            },
            "without_F5": checks.nw_mean(x[no_f5]),
        }
    dt = checks.train(d)
    f5 = fwd_sum(dt["r_tilde"], 5)
    sd1 = -dt["z"].shift(1)
    detail["p7_1"] = {
        "halves": {
            f"{a}..{b}": slope(
                sd1[(dt.index >= a) & (dt.index <= pd.Period(b).end_time)], f5, 5
            )
            for a, b in checks.HALVES
        },
        "horizons": {
            f"h{h}": slope(sd1, fwd_sum(dt["r_tilde"], h), h) for h in (1, 5, 20, 60)
        },
        "turnover_year": float(252 * (dt["q"] * dt["k"]).diff().abs().mean()),
        "mean_abs_q": float(dt["q"].abs().mean()),
        "cost_year_pct": float(100 * 252 * dt["cost1"].mean()),
    }
    detail["p7_2_weekly"] = {
        **winfo,
        "scored_weeks": int(s2.notna().sum()),
        "first_scored": str(s2.first_valid_index().date()),
    }
    out = {"looks": res, "detail": detail}
    checks.DETAIL_FILE.parent.mkdir(parents=True, exist_ok=True)
    checks.DETAIL_FILE.write_text(json.dumps(out, indent=1, default=str))
    print(
        json.dumps(
            {
                k: {
                    x: v.get(x)
                    for x in (
                        "slope",
                        "mean",
                        "t",
                        "n",
                        "p_value",
                        "bh_adjusted_p",
                        "ledger_id",
                    )
                }
                for k, v in res.items()
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
