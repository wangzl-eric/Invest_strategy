"""IDEA-079 EDA: the three declared P7 looks (eda_plan.md §4), each run once, training data only.

2026-12-08: written by Claude (researcher event-flows, plan G76). Run only after power_at_prior
cleared 0.20 for each look (eda.md §6). P7-1 and P7-3 are means: they go through run_look with its
statistic replaced for that call only (plan §4); P7-2 is run_look's own slope.

Usage (repo root): python knowledge/studies/2026-12-08_eda_idea079_iv_carry/run_looks.py
"""

from __future__ import annotations

import importlib.util
import json
from contextlib import contextmanager
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import sys  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from knowledge.shared.eda import predictive  # noqa: E402
from knowledge.shared.eda.data import cutoff, train_end  # noqa: E402
from knowledge.shared.eda.predictive import (  # noqa: E402
    Look,
    LookRefused,
    declared_looks,
    run_look,
)

RECORD = (
    "--plumbing" not in sys.argv
)  # --plumbing: dry run, prints only n (no statistic)
from knowledge.shared.eda.stats import mean_nw  # noqa: E402

HERE = Path(__file__).resolve().parent
PLAN = HERE / "eda_plan.md"
_spec = importlib.util.spec_from_file_location("idea079_checks", HERE / "checks.py")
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
    q = declared_looks(PLAN)[look_id]
    return Look(
        card="IDEA-079",
        look_id=look_id,
        family="carry",
        evidence_tier="novel",
        horizon=1,
        question=q,
        scope="time_series",
    )


def _placed(values: pd.Series) -> pd.Series:
    """Month m's value placed at S_{m+1}, so forward_returns pairs it with the score at S_m."""
    return values.shift(1)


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


def main() -> None:
    ctx = checks.build_context()
    allm = checks.ok_months(
        ctx, cutoff()
    )  # the clock cut in run_look keeps months ended by 2021-12-31
    S = allm.index
    pi1 = allm["pi_net1_bp"] / 1e4
    results = {}

    # P7-1: always-on, mean net of 1x
    score1 = pd.DataFrame({"on": 1.0}, index=S)
    ret1 = pd.DataFrame({"pi": _placed(pi1)}, index=S)
    with mean_statistic():
        results["P7-1"] = _run("P7-1", score1, ret1)

    # P7-2: slope of the month's P&L on s_m
    sc = allm["s"]
    results["P7-2"] = _run(
        "P7-2", pd.DataFrame({"s": sc}), pd.DataFrame({"pi": _placed(pi1)})
    )

    # P7-3: timed minus p-bar times always-on (timed from 2011-07)
    t = allm[allm["timed"].notna()]
    tr_t = t[t["X"] <= train_end()]
    pbar = float(tr_t["timed"].mean())
    d = (t["timed"] * t["pi_net1_bp"] - pbar * t["pi_net1_bp"]) / 1e4
    score3 = pd.DataFrame({"on": 1.0}, index=t.index)
    with mean_statistic():
        results["P7-3"] = _run(
            "P7-3", score3, pd.DataFrame({"d": d.shift(1)}, index=t.index)
        )

    if not RECORD:
        print({k: (v.get("n"), v.get("research_clock")) for k, v in results.items()})
        return
    # detail: tails, costs, halves (training months only)
    tr = checks.train(ctx)
    tr_s = tr[tr["s"].notna()]
    detail = {"pbar_timed": pbar, "months_train": int(len(tr))}
    for lab, col in (
        ("gross", "pi_gross_bp"),
        ("net_1x", "pi_net1_bp"),
        ("net_2x", "pi_net2_bp"),
    ):
        x = tr[col]
        tt = tr[tr["timed"].notna()]
        timed = tt["timed"] * tt[col]
        dd = tt["timed"] * tt[col] - pbar * tt[col]
        detail[f"always_on_{lab}"] = {
            **checks.book_stats(x),
            "halves": checks.halves(x),
            "crash_legs": checks.crash_legs(tr, col),
            "corr_with_es_return": float(x.corr(tr["es_ret_bp"])),
        }
        detail[f"timed_{lab}"] = {
            **checks.book_stats(timed),
            "halves": checks.halves(timed),
            "crash_legs": {
                m: float(timed[tt["month"] == mo].iloc[0])
                for m, mo in checks.CRASH.items()
                if (tt["month"] == mo).any()
            },
        }
        detail[f"timed_minus_scaled_{lab}"] = {
            **checks.book_stats(dd),
            "halves": checks.halves(dd),
        }
    for half, (a, b) in (("in_sample", checks.IS), ("out_of_sample", checks.OOS)):
        h = tr_s.loc[a:b]
        detail[f"p7_2_{half}"] = {
            "corr": float(h["s"].corr(h["pi_net1_bp"])),
            "spearman": float(h["s"].corr(h["pi_net1_bp"], method="spearman")),
            "n": int(len(h)),
        }
    q = pd.qcut(tr_s["s"], 5, labels=False)
    detail["p7_2_quintiles_net_1x_bp"] = (
        tr_s.groupby(q)["pi_net1_bp"]
        .agg(["mean", "std", "count", "min"])
        .round(1)
        .to_dict()
    )
    detail["inverted_curve_months_net_1x_bp"] = {
        str(k.date()): v
        for k, v in tr.loc[tr["term_slope_S"] < 0, "pi_net1_bp"].round(1).items()
    }
    (HERE / "data").mkdir(exist_ok=True)
    checks.DETAIL_FILE.write_text(json.dumps(detail, indent=1, default=str) + "\n")

    # figures (training months only)
    assets = HERE / "eda_assets"
    assets.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 3.4))
    ax.plot(tr["E"], tr["pi_net1_bp"].cumsum(), label="always-on, net 1x")
    ax.plot(tr["E"], tr["pi_net2_bp"].cumsum(), label="always-on, net 2x", lw=0.8)
    tt = tr[tr["timed"].notna()]
    ax.plot(tt["E"], (tt["timed"] * tt["pi_net1_bp"]).cumsum(), label="timed, net 1x")
    for mo in checks.CRASH.values():
        r = tr[tr["month"] == mo]
        if len(r):
            ax.axvline(r["E"].iloc[0], color="tab:red", lw=0.6, ls="--")
    ax.axvline(pd.Timestamp(checks.OOS[0]), color="k", lw=0.6)
    ax.set_title(
        "Short delta-hedged 1-month ATM E-mini straddle, cumulative bp of notional (training months)",
        fontsize=9,
    )
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(assets / "cumulative_pnl_train.png", dpi=120)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(5, 3.6))
    ax.scatter(tr_s["s"], tr_s["pi_net1_bp"], s=8)
    ax.axhline(0, color="k", lw=0.5)
    ax.set_xlabel("entry score s (ATM IV 30d − RV 21d, vol points)")
    ax.set_ylabel("month's hedged P&L, net 1x, bp of notional")
    ax.set_title("P7-2: score against the month's P&L (training)", fontsize=9)
    fig.tight_layout()
    fig.savefig(assets / "score_vs_pnl_train.png", dpi=120)
    plt.close(fig)
    print(
        json.dumps(
            {
                k: {
                    kk: v.get(kk)
                    for kk in (
                        "mean",
                        "slope",
                        "t",
                        "p_value",
                        "n",
                        "ledger_id",
                        "bh_adjusted_p",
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
