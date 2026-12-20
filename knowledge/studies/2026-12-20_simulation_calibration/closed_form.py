# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177, plan_c.md section C2).
"""A formula beside each recorded resampled number, on the same saved data. Re-reads only; no verdict is reopened.

Plan change before the run: only the four runs of the trial ledger. The other five on disk reach into 2026.
First run 2026-12-20 18:12 corrected: it centred the interval on total instead of excess returns. The saved IDEA-105 label starts in
1994-04, so 206 months are read against 207 recorded; the recorded method is run on the same 206 beside the formula.
Run: PYTHONPATH=.:<this folder> python <this folder>/closed_form.py <data/backtest_runs of the main checkout>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import hedges_range as H
import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
RUNS = ("d8cba4eb", "cc1feaca", "dbc75d7c", "20d2ae78")
EDA = HERE.parent / "2026-12-19_eda_commodity-trend-carry/results"


def sharpe_interval(r: np.ndarray, sharpe: float) -> list:
    """The recorded Sharpe ratio over cash plus and minus 1.96 of PSR's own standard error (sharpe_tests.py), a year.

    The saved days are total returns, so only their skew and kurtosis are used; cash moves neither by much.
    """
    s = sharpe / np.sqrt(252)
    se = np.sqrt(
        (1 - stats.skew(r) * s + (stats.kurtosis(r) + 2) / 4 * s**2) / (len(r) - 1)
    )
    return [float((s + k * 1.96 * se) * np.sqrt(252)) for k in (-1, 0, 1)]


def block_p(d: np.ndarray, down: np.ndarray) -> float:
    """The recorded rule (checks.py ``rule``: blocks of 6, 2,000 draws, seed 20261219) on exactly the months the formula reads."""
    rng, n = np.random.default_rng(20261219), len(d)
    i = (
        (rng.integers(0, n, (2000, int(np.ceil(n / 6))))[:, :, None] + np.arange(6)) % n
    ).reshape(2000, -1)[:, :n]
    return float(((d[i] * down[i]).sum(1) / np.maximum(down[i].sum(1), 1) <= 0).mean())


def down_t(d: np.ndarray, down: np.ndarray, lag: int = 5) -> dict:
    """Mean of ``d`` in the down months with a Newey-West t that keeps the calendar distance between months."""
    e = np.where(down, d - d[down].mean(), 0.0)
    v = e @ e + sum(
        2 * (1 - k / (lag + 1)) * (e[k:] @ e[:-k]) for k in range(1, lag + 1)
    )
    t = float(d[down].sum() / np.sqrt(v))
    return {
        "months": len(d),
        "down_months": int(down.sum()),
        "mean_pct": float(100 * d[down].mean()),
        "t": t,
        "p": float(stats.norm.sf(t)),
    }


def main(runs: Path) -> None:
    out = {
        "made": pd.Timestamp.now(tz="Asia/Singapore").isoformat(timespec="seconds"),
        "sharpe_interval": {},
    }
    for r in RUNS:
        x = (
            pd.read_parquet(runs / r / "daily_returns.parquet")["returns"]
            .dropna()
            .to_numpy()
        )
        b = json.loads((runs / r / "stats_battery.json").read_text())
        out["sharpe_interval"][r] = {
            "days": len(x),
            "recorded_bootstrap": b["sharpe_ci_95"],
            "formula": sharpe_interval(
                x, json.loads((runs / r / "metrics.json").read_text())["sharpe_ratio"]
            ),
        }
    rest = json.loads((EDA / "rest.json").read_text())
    f = pd.read_csv(EDA / "daily.csv.gz", index_col=0, parse_dates=True)
    j = pd.concat(
        [H.hp.month(f["TC"]) - H.hp.month(f["LO"]), H.hp.month(f["P6040"])],
        axis=1,
        keys=["d", "l"],
    ).dropna()
    cases = {
        "rule_full": j,
        "rule_without_2008": j[j.index.year != 2008],
        "rule_1993_2005": j[j.index.year <= 2005],
    }
    out["idea105_rule"] = {
        k: {
            "recorded": rest[k],
            "formula": down_t(v["d"].to_numpy(), v["l"].to_numpy() < 0),
            "recorded_method_same_months": block_p(
                v["d"].to_numpy(), v["l"].to_numpy() < 0
            ),
        }
        for k, v in cases.items()
    }
    src = H.hp.samples()
    sd = float(np.mean([d[b].std(ddof=1) for b, d in src.values()]))
    n = 57 * float(np.mean([b.mean() for b, _ in src.values()]))
    mu, z = H.hp.EDA_MEAN / 2, stats.norm.isf(0.0352)
    out["idea105_chance"] = {
        "recorded": 0.058,
        "mu": mu,
        "sd": sd,
        "down_months_in_57": n,
        "z": float(z),
        "formula_one_leg": float(stats.norm.cdf(mu / (sd / np.sqrt(n)) - z)),
    }
    (HERE / "results/closed_form.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
