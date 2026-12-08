"""IDEA-080 EDA: the three declared P7 looks (eda_plan.md §4), each run once, training data only.

2026-12-08: written by Claude (researcher afml-etf-meta for the event-flows theme, plan G78).
- Run only after power_at_prior cleared 0.20: part (a) for P7-1, part (b) for P7-2 and P7-3
  (eda.md §6).
- P7-1 and P7-3 are means: they go through run_look with its statistic replaced for that call only
  (plan §4). P7-2 is run_look's own slope.
- After P7-1: the P8 correlation with IDEA-079's monthly hedged P&L (G76's data/straddles.csv),
  training months only.

Usage (repo root): python knowledge/studies/2026-12-08_eda_idea080_treasury_vrp/run_looks.py
(--plumbing: a dry run that prints only n and the clock, records nothing).
"""

from __future__ import annotations

import importlib.util
import json
import sys
from contextlib import contextmanager
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from knowledge.shared.eda import predictive  # noqa: E402
from knowledge.shared.eda.data import cutoff, train_end  # noqa: E402
from knowledge.shared.eda.predictive import (  # noqa: E402
    Look,
    LookRefused,
    declared_looks,
    run_look,
)
from knowledge.shared.eda.stats import mean_nw, ols_hac  # noqa: E402

RECORD = "--plumbing" not in sys.argv
HERE = Path(__file__).resolve().parent
PLAN = HERE / "eda_plan.md"
IDEA079 = HERE.parent / "2026-12-08_eda_idea079_iv_carry" / "data" / "straddles.csv"
IDEA079_CRASH = {"2011-08": "2011-08", "2013-06": "2013-06", "2020-03": "2020-03"}
_spec = importlib.util.spec_from_file_location("idea080_checks", HERE / "checks.py")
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
        card="IDEA-080",
        look_id=look_id,
        family="carry",
        evidence_tier="novel",
        horizon=1,
        question=declared_looks(PLAN)[look_id],
        scope="time_series",
    )


def _placed(values: pd.Series) -> pd.Series:
    """Cycle m's value placed at S_{m+1}, so forward_returns pairs it with the score at S_m."""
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


def _month_of_most_sessions(tr: pd.DataFrame, sess: pd.DatetimeIndex) -> pd.Series:
    out = {}
    for S, m in tr.iterrows():
        d = sess[(sess >= m["E"]) & (sess <= m["X"])]
        out[S] = str(pd.Series(d.to_period("M")).mode().iloc[0])
    return pd.Series(out)


def p8_after_p7_1(ctx, tr: pd.DataFrame) -> dict:
    """IDEA-079's monthly hedged E-mini P&L beside this book, training months only (plan §3 P8)."""
    if not IDEA079.exists():
        return {"status": "IDEA-079's series does not exist yet: the row waits"}
    es = pd.read_csv(IDEA079)
    es = es[es["status"] == "ok"].copy()
    es["X"] = pd.to_datetime(es["X"])
    es = es[es["X"] <= train_end()].set_index("month")["pi_net1_bp"]
    month = _month_of_most_sessions(tr, ctx.zb.index)
    ozb = tr["pi_net1_bp"].copy()
    ozb.index = month.reindex(tr.index).to_numpy()
    ozb = ozb.groupby(level=0).sum()  # one OZB cycle per month in practice
    j = pd.concat({"ozb": ozb, "es": es}, axis=1).dropna()
    both_bad = (
        (j["ozb"] < j["ozb"].quantile(0.1)) & (j["es"] < j["es"].quantile(0.1))
    ).sum()
    return {
        "months_paired": int(len(j)),
        "corr_net_1x": float(j["ozb"].corr(j["es"])),
        "spearman_net_1x": float(j["ozb"].corr(j["es"], method="spearman")),
        "months_both_in_worst_decile": int(both_bad),
        "crash_months_side_by_side_bp": {
            k: {
                "ozb": float(j.loc[mo, "ozb"]) if mo in j.index else None,
                "es": float(j.loc[mo, "es"]) if mo in j.index else None,
            }
            for k, mo in IDEA079_CRASH.items()
        },
        "equal_bp_blend": checks.book_stats(
            pd.Series(
                0.5 * j["ozb"].to_numpy() + 0.5 * j["es"].to_numpy(),
                index=pd.PeriodIndex(j.index, freq="M").to_timestamp(),
            )
        ),
    }


def main() -> None:
    ctx = checks.build_context()
    allc = checks.ok_cycles(
        ctx, cutoff()
    )  # the clock cut in run_look keeps cycles ended by 2021-12-31
    S = allc.index
    pi1 = allc["pi_net1_bp"] / 1e4
    results = {}

    # P7-1: always-on, mean net of 1x
    with mean_statistic():
        results["P7-1"] = _run(
            "P7-1",
            pd.DataFrame({"on": 1.0}, index=S),
            pd.DataFrame({"pi": _placed(pi1)}, index=S),
        )

    # P7-2: slope of the cycle's P&L on s_m
    results["P7-2"] = _run(
        "P7-2", pd.DataFrame({"s": allc["s"]}), pd.DataFrame({"pi": _placed(pi1)})
    )

    # P7-3: timed minus p-bar times always-on (timed from the 13th cycle)
    t = allc[allc["timed"].notna()]
    tr_t = t[t["X"] <= train_end()]
    pbar = float(tr_t["timed"].mean())
    d = (t["timed"] * t["pi_net1_bp"] - pbar * t["pi_net1_bp"]) / 1e4
    with mean_statistic():
        results["P7-3"] = _run(
            "P7-3",
            pd.DataFrame({"on": 1.0}, index=t.index),
            pd.DataFrame({"d": d.shift(1)}, index=t.index),
        )

    if not RECORD:
        print({k: (v.get("n"), v.get("research_clock")) for k, v in results.items()})
        return

    # detail: tails, costs, halves, beta control (training cycles only)
    tr = checks.train(ctx)
    tr_s = tr[tr["s"].notna()]
    detail = {"pbar_timed": pbar, "cycles_train": int(len(tr))}
    for lab, col in (
        ("gross", "pi_gross_bp"),
        ("net_1x", "pi_net1_bp"),
        ("net_2x", "pi_net2_bp"),
    ):
        x = tr[col]
        tt = tr[tr["timed"].notna()]
        timed = tt["timed"] * tt[col]
        dd = tt["timed"] * tt[col] - pbar * tt[col]
        fit = ols_hac(
            x.to_numpy(),
            np.column_stack([np.ones(len(x)), tr["zb_ret_bp"].to_numpy()]),
            lags=1,
        )
        detail[f"always_on_{lab}"] = {
            **checks.book_stats(x),
            "halves": checks.halves(x, tr),
            "crash_legs": checks.crash_legs(tr, x),
            "beta_control": {
                "corr_with_zb_hold_return": float(x.corr(tr["zb_ret_bp"])),
                "slope_on_zb_hold_return": float(fit["beta"][1]),
                "intercept_bp_post_hoc": float(fit["beta"][0]),
                "intercept_t_post_hoc": float(fit["beta"][0] / fit["se"][0]),
            },
            "share_of_entry_premium": float(x.mean() / tr["premium_bp"].mean()),
        }
        detail[f"timed_{lab}"] = {
            **checks.book_stats(timed),
            "halves": checks.halves(timed, tt),
            "crash_legs": checks.crash_legs(tt, timed),
        }
        detail[f"timed_minus_scaled_{lab}"] = {
            **checks.book_stats(dd),
            "halves": checks.halves(dd, tt),
        }
    for half, (a, b) in (("in_sample", checks.IS), ("out_of_sample", checks.OOS)):
        h = tr_s[(tr_s["X"] >= a) & (tr_s["X"] <= b)]
        detail[f"p7_2_{half}"] = {
            "corr": float(h["s"].corr(h["pi_net1_bp"])),
            "spearman": float(h["s"].corr(h["pi_net1_bp"], method="spearman")),
            "n": int(len(h)),
        }
    detail["p7_2_spearman_all"] = float(
        tr_s["s"].corr(tr_s["pi_net1_bp"], method="spearman")
    )
    q = pd.qcut(tr_s["s"], 5, labels=False)
    detail["p7_2_quintiles_net_1x_bp"] = (
        tr_s.groupby(q)["pi_net1_bp"]
        .agg(["mean", "std", "count", "min"])
        .round(1)
        .to_dict()
    )
    detail["worst_day_bp_min"] = float(tr["worst_day_bp"].min())
    detail["p8_after_p7_1"] = p8_after_p7_1(ctx, tr)
    (HERE / "data").mkdir(exist_ok=True)
    checks.DETAIL_FILE.write_text(json.dumps(detail, indent=1, default=str) + "\n")

    # figures (training cycles only)
    assets = HERE / "eda_assets"
    assets.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 3.4))
    ax.plot(tr["E"], tr["pi_gross_bp"].cumsum(), label="always-on, gross", lw=0.8)
    ax.plot(tr["E"], tr["pi_net1_bp"].cumsum(), label="always-on, net 1x")
    ax.plot(tr["E"], tr["pi_net2_bp"].cumsum(), label="always-on, net 2x", lw=0.8)
    tt = tr[tr["timed"].notna()]
    ax.plot(tt["E"], (tt["timed"] * tt["pi_net1_bp"]).cumsum(), label="timed, net 1x")
    for a, b in checks.CRASH.values():
        ax.axvspan(
            pd.Timestamp(a),
            pd.Timestamp(b) + pd.Timedelta(days=3),
            color="tab:red",
            alpha=0.2,
        )
    ax.axvline(pd.Timestamp(checks.OOS[0]), color="k", lw=0.6)
    ax.axhline(0, color="k", lw=0.4)
    ax.set_title(
        "Short delta-hedged 1-month ATM OZB straddle, cumulative bp of notional (training cycles)",
        fontsize=9,
    )
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(assets / "cumulative_pnl_train.png", dpi=120)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(5, 3.6))
    ax.scatter(tr_s["s"], tr_s["pi_net1_bp"], s=8)
    ax.axhline(0, color="k", lw=0.5)
    ax.set_xlabel("entry score s (ATM IV − RV 21, vol points)")
    ax.set_ylabel("cycle's hedged P&L, net 1x, bp of notional")
    ax.set_title("P7-2: score against the cycle's P&L (training)", fontsize=9)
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
