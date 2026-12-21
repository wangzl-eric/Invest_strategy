"""IDEA-112 EDA: the declared P7 looks (eda_plan.md §5), each run once, training data only (to 2021-12-31).

2026-12-21: written by researcher session rf-team-g160-bond-state (G229), before any look and before the descriptive
checks that read the tilt's return (P7-2's content).

- P7-1: run_look's slope of SPY's excess return over the 252 sessions after the skipped session on s_t. The score
  s_t sits on session t+1, so the forward window is sessions t+2..t+253. Rows are month ends; the overlap is eleven
  months, so the statistic's NW lag is 12 (in rows), swapped for that call only.
- P7-2: the mean monthly tilt return (m_t - 1) x SPY's excess return over the holding period, net of 1x costs, NW
  lag 1. The statistic is swapped for that call only: it reads the monthly tilt series passed as the returns frame
  (row = month end t, value = the return of the period that weight sets), not forward_returns.

Usage (repo root): python knowledge/studies/2026-12-21_eda_insider-market-tilt/run_looks.py [--plumbing]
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
_spec = importlib.util.spec_from_file_location("idea112_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)
idata = checks.idata
TRAIN_END = idata.TRAIN_END


@contextmanager
def swapped(stat_fn):
    orig = predictive.statistic
    predictive.statistic = stat_fn
    try:
        yield
    finally:
        predictive.statistic = orig


def ols(x: pd.Series, y: pd.Series, lags: int, extra: pd.Series | None = None) -> dict:
    cols = [x, y] + ([extra] if extra is not None else [])
    z = pd.concat(cols, axis=1).dropna()
    X = [np.ones(len(z)), z.iloc[:, 0]] + ([z.iloc[:, 2]] if extra is not None else [])
    fit = ols_hac(z.iloc[:, 1].to_numpy(), np.column_stack(X), lags=lags)
    b, se = float(fit["beta"][1]), float(fit["se"][1])
    return {"slope": b, "t": b / se if se > 0 else float("nan"), "n": int(len(z))}


def slope_stat(lags: int):
    def stat(look, score, returns):
        fwd = predictive.forward_returns(returns, look.horizon)
        s, f = score.iloc[:, 0], fwd.iloc[:, 0]
        d = pd.concat([s, f], axis=1).dropna()
        r = ols(d.iloc[:, 0], d.iloc[:, 1], lags)
        return {
            "ic_mean": float(d.iloc[:, 0].corr(d.iloc[:, 1], method="spearman")),
            **r,
        }

    return stat


def tilt_mean_stat(look, score, returns):
    s = returns.iloc[:, 0].dropna()
    r = mean_nw(s, lags=1)
    return {"ic_mean": r["mean"], "mean": r["mean"], "t": r["t"], "n": r["n"]}


def _look(look_id: str, horizon: int) -> Look:
    return Look(
        card="IDEA-112",
        look_id=look_id,
        family="value",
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
        return [
            r
            for r in json.loads(checks.LOOKS_FILE.read_text())
            if r.get("look_id") == look_id
        ][-1]


def main() -> None:
    ctx = checks.build_context()
    d, mk, x = ctx.d, ctx.mk, ctx.x
    days = mk.days
    spy = mk.ex["SPY"]
    # P7-1: s_t at session t+1; forward sessions t+2..t+253, all on or before 2021-12-31
    pos = days.get_indexer(d.index)
    s_at = pd.Series(d["s"].to_numpy(), index=days[np.minimum(pos + 1, len(days) - 1)])
    end_pos = days.get_indexer(s_at.index) + 252
    ok = (end_pos < len(days)) & (days[np.minimum(end_pos, len(days) - 1)] <= TRAIN_END)
    s1 = s_at[ok].dropna()
    r1 = spy[spy.index <= TRAIN_END]
    # P7-2: the monthly tilt series, periods ending by 2021-12-31
    xt = x[x["end"] <= TRAIN_END]
    s2 = pd.DataFrame({"s": xt["s"]})
    r2 = pd.DataFrame({"r": xt["tilt_net1"]})
    print(
        f"P7-1 rows {len(s1)} ({s1.index.min().date()} to {s1.index.max().date()}); P7-2 months {len(xt)} ({xt.index.min().date()} to {xt.index.max().date()}, periods end {xt['end'].max().date()})"
    )
    if not RECORD:
        return

    with swapped(slope_stat(12)):
        res = {
            "P7-1": _run("P7-1", 252, pd.DataFrame({"s": s1}), pd.DataFrame({"r": r1}))
        }
    with swapped(tilt_mean_stat):
        res["P7-2"] = _run("P7-2", 21, s2, r2)
    looks = [res["P7-1"], res["P7-2"]]
    checks.LOOKS_FILE.write_text(json.dumps(looks, indent=1, default=str) + "\n")

    # detail, shown not judged
    fwd = predictive.forward_returns(pd.DataFrame({"r": r1}), 252)["r"].reindex(
        s1.index
    )
    iwm = predictive.forward_returns(
        pd.DataFrame({"r": mk.ex["IWM"][mk.ex.index <= TRAIN_END]}), 252
    )["r"].reindex(s1.index)
    f63 = predictive.forward_returns(pd.DataFrame({"r": r1}), 63)["r"].reindex(s1.index)
    prior24 = pd.Series(d["spy_504"].to_numpy(), index=s_at.index).reindex(s1.index)
    covid = (s1.index >= pd.Timestamp(idata.COVID[0]) - pd.DateOffset(months=12)) & (
        s1.index <= idata.COVID[1]
    )
    h1 = s1.index <= "2015-12-31"
    det = {
        "p7_1": {
            "with_prior24_control": ols(s1, fwd, 12, prior24),
            "iwm": ols(s1, iwm, 12),
            "h63": ols(s1, f63, 3),
            "without_covid_windows": ols(s1[~covid], fwd[~covid], 12),
            "half_to_2015": ols(s1[h1], fwd[h1], 12),
            "half_from_2016": ols(s1[~h1], fwd[~h1], 12),
            "by_fifth": {
                str(k): float(v)
                for k, v in fwd.groupby(pd.qcut(s1, 5, labels=False, duplicates="drop"))
                .mean()
                .items()
            },
        }
    }
    cov2 = (xt.index >= idata.COVID[0]) & (xt.index <= idata.COVID[1])
    xh = xt.index <= "2015-12-31"
    det["p7_2"] = {
        "gross": mean_nw(xt["tilt_gross"], lags=1),
        "net2": mean_nw(xt["tilt_net2"], lags=1),
        "without_2020_02_06": mean_nw(xt.loc[~cov2, "tilt_net1"], lags=1),
        "half_to_2015": mean_nw(xt.loc[xh, "tilt_net1"], lags=1),
        "half_from_2016": mean_nw(xt.loc[~xh, "tilt_net1"], lags=1),
        "sleeve_tilt": mean_nw(xt["sleeve_tilt"], lags=1),
        "cost_year_pct": float(1200 * xt["cost1"].mean()),
        "mean_abs_dm": float(xt["m"].diff().abs().mean()),
        "book_vs_hold": {
            "book_mean": float(xt["book"].mean()),
            "hold_mean": float(xt["spy"].mean()),
        },
    }
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / "data" / "p7_detail.json").write_text(
        json.dumps(det, indent=1, default=float) + "\n"
    )
    for k, v in res.items():
        print(
            k,
            {
                kk: v.get(kk)
                for kk in ("slope", "mean", "t", "n", "p_value", "bh_adjusted_p")
            },
        )


if __name__ == "__main__":
    main()
