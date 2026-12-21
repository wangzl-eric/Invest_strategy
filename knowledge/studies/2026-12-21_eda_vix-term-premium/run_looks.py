"""IDEA-108 EDA: the declared P7 looks (eda_plan.md §5), each run once, training data only (to 2021-12-31).

2026-12-21: written by researcher session rf-team-g160-bond-state (G227). P7-1 and P7-3 are means: they go
through run_look with its statistic replaced for that call only (plan §5, as IDEA-079's run_looks.py). P7-2 is
run_look's own slope. P7-3 runs only if P7-1's mean is positive (plan §5); otherwise it stays unspent.

Usage (repo root, the ibkr-analytics env): python knowledge/studies/2026-12-21_eda_vix-term-premium/run_looks.py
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
from knowledge.shared.eda.data import train_end
from knowledge.shared.eda.predictive import Look, LookRefused, declared_looks, run_look
from knowledge.shared.eda.stats import mean_nw, ols_hac

RECORD = "--plumbing" not in sys.argv  # --plumbing: dry run, prints only n
HERE = Path(__file__).resolve().parent
PLAN = HERE / "eda_plan.md"
_spec = importlib.util.spec_from_file_location("idea108_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)


@contextmanager
def mean_statistic():
    """For P7-1 and P7-3 only: the look's statistic is the mean of the forward series (NW t, lag 1)."""
    orig = predictive.statistic

    def stat(look, score, returns):
        fwd = predictive.forward_returns(returns, look.horizon)
        s = score.iloc[:, 0] if isinstance(score, pd.DataFrame) else score
        f = fwd.iloc[:, 0] if isinstance(fwd, pd.DataFrame) else fwd
        d = pd.concat([s, f], axis=1).dropna()
        r = mean_nw(d.iloc[:, 1], lags=1)
        return {"ic_mean": r["mean"], "mean": r["mean"], "t": r["t"], "n": r["n"]}

    predictive.statistic = stat
    try:
        yield
    finally:
        predictive.statistic = orig


def _look(look_id: str) -> Look:
    return Look(
        card="IDEA-108",
        look_id=look_id,
        family="carry",
        evidence_tier="novel",
        horizon=1,
        question=declared_looks(PLAN)[look_id],
        scope="time_series",
    )


def _run(look_id, score, returns):
    try:
        return run_look(_look(look_id), score, returns, plan_path=PLAN, record=RECORD)
    except LookRefused as exc:
        if "already" not in str(exc):
            raise
        rows = [
            r
            for r in json.loads(checks.LOOKS_FILE.read_text())
            if r.get("look_id") == look_id
        ]
        return rows[-1]


def month_ends(d: pd.DataFrame) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(d.groupby(d.index.to_period("M")).tail(1).index)


def slope(x: pd.Series, y: pd.Series) -> dict:
    z = pd.concat([x, y], axis=1).dropna()
    if len(z) < 12:
        return {"n": int(len(z))}
    fit = ols_hac(
        z.iloc[:, 1].to_numpy(),
        np.column_stack([np.ones(len(z)), z.iloc[:, 0]]),
        lags=1,
    )
    b, se = float(fit["beta"][1]), float(fit["se"][1])
    return {
        "slope": b,
        "t": b / se if se > 0 else float("nan"),
        "n": int(len(z)),
        "spearman": float(z.iloc[:, 0].corr(z.iloc[:, 1], method="spearman")),
    }


def main() -> None:
    ctx = checks.build_context()
    d, m = ctx.d, ctx.m
    me = month_ends(d)
    S = me[
        (me >= me[me.get_indexer([m.index[0]])[0] - 1]) & (me <= m.index[-1])
    ]  # one month-end before the first
    a1 = m["alpha_net1"].reindex(S)  # month m's residual sits on month m's last session
    results = {}

    # P7-1: always-on residual, mean net of 1x
    with mean_statistic():
        results["P7-1"] = _run(
            "P7-1", pd.DataFrame({"on": 1.0}, index=S), pd.DataFrame({"a": a1})
        )

    # P7-2: next month's residual on the month-end basis (read on the second-to-last session)
    basis = checks.vxdata.month_end_basis(d).reindex(S)
    results["P7-2"] = _run("P7-2", pd.DataFrame({"b": basis}), pd.DataFrame({"a": a1}))

    # P7-3: only if P7-1's mean is positive
    if results["P7-1"]["mean"] > 0:
        on = (basis > 0).astype(float).where(basis.notna())
        tr_on = on[on.index <= train_end()].dropna()
        pbar = float(tr_on.mean())
        nxt = a1.shift(-1)  # the month the position is held
        dd = (on * nxt - pbar * nxt).shift(1)  # placed on the held month's end
        with mean_statistic():
            results["P7-3"] = _run(
                "P7-3", pd.DataFrame({"on": 1.0}, index=S), pd.DataFrame({"d": dd})
            )
    else:
        results["P7-3"] = {
            "run": False,
            "reason": "P7-1's mean is not positive (plan §5): unspent, not counted",
        }

    if not RECORD:
        print({k: (v.get("n"), v.get("research_clock")) for k, v in results.items()})
        return

    # detail (training months only): costs, halves, without the crash months, SVXY beside
    tr = checks.train(m)
    detail = {
        "months_train": int(len(tr)),
        "first_month": str(tr.index[0].date()),
        "last_month": str(tr.index[-1].date()),
    }
    crash = tr["period"].astype(str).isin(checks.CRASH_MONTHS)
    for lab in (
        "short_ret",
        "short_net1",
        "short_net2",
        "alpha_gross",
        "alpha_net1",
        "alpha_net2",
        "svxy_ret",
        "svxy_alpha",
    ):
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
            "without_crash_months": checks.nw_mean(x[~crash]),
        }
    pb = pd.DataFrame({"b": basis, "a": a1.shift(-1)}).dropna()
    pb = pb[pb.index < m.index[m.index <= train_end()][-1]]
    detail["p7_2"] = {
        "net1": slope(pb["b"], pb["a"]),
        "gross": slope(
            pb["b"], m["alpha_gross"].reindex(S).shift(-1).reindex(pb.index)
        ),
        "net2": slope(pb["b"], m["alpha_net2"].reindex(S).shift(-1).reindex(pb.index)),
        "halves": {
            f"{a}..{b}": slope(
                pb["b"][
                    (pb.index.to_period("M") >= pd.Period(a) - 1)
                    & (pb.index.to_period("M") <= pd.Period(b) - 1)
                ],
                pb["a"][
                    (pb.index.to_period("M") >= pd.Period(a) - 1)
                    & (pb.index.to_period("M") <= pd.Period(b) - 1)
                ],
            )
            for a, b in checks.HALVES
        },
        "without_crash_months": slope(
            pb["b"][
                ~(pb.index + pd.offsets.MonthEnd(1))
                .to_period("M")
                .astype(str)
                .isin(checks.CRASH_MONTHS)
            ],
            pb["a"][
                ~(pb.index + pd.offsets.MonthEnd(1))
                .to_period("M")
                .astype(str)
                .isin(checks.CRASH_MONTHS)
            ],
        ),
        "quintiles_next_month_alpha_net1_pct": (
            pb.groupby(pd.qcut(pb["b"], 5, labels=False))["a"]
            .agg(["mean", "count"])
            .assign(mean=lambda x: 100 * x["mean"])
            .round(3)
            .to_dict()
        ),
        "basis_quintile_edges": [
            float(v) for v in pb["b"].quantile([0, 0.2, 0.4, 0.6, 0.8, 1.0])
        ],
    }
    (HERE / "data").mkdir(exist_ok=True)
    checks.DETAIL_FILE.write_text(
        json.dumps({"results": results, "detail": detail}, indent=1, default=str) + "\n"
    )
    print(
        json.dumps(
            {
                k: {
                    kk: v.get(kk)
                    for kk in (
                        "mean",
                        "slope",
                        "t",
                        "n",
                        "p_value",
                        "bh_adjusted_p",
                        "ledger_id",
                        "run",
                    )
                }
                for k, v in results.items()
            },
            indent=1,
            default=str,
        )
    )


if __name__ == "__main__":
    main()
