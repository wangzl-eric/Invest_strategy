"""G124 (DX131): how often does a book pass the three luck gates when the length gate follows the tier?

Checks the number the owner approved on: at a true Sharpe of 0.5, 13 trials and 4,921 sessions a
documented book passed 7.8% of the time as coded and 30.8% with the change (lead, 2,500 paths).

Method, the lead's: draw 21-day blocks of the recorded base book's own daily returns over cash
(run d8cba4eb), move the mean to a chosen true Sharpe, and judge each path with the repo's PSR, DSR
and minimum-backtest-length functions. No review, no trial, no new market data. The cost,
correlation and spanning-alpha gates are not simulated, so every rate here is an upper bound.

    PYTHONPATH=. python scripts/g124_length_tier.py        # 5 to 15 minutes
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_research.backtests.stats.minimum_backtest import minimum_backtest_length
from alpha_research.backtests.stats.sharpe_tests import (
    deflated_sharpe_ratio,
    probabilistic_sharpe_ratio,
)
from alpha_research.backtests.strategies.manifest import load_manifest
from alpha_research.factory import load_factory_config
from alpha_research.review.pipeline import evaluate_gates, stats_battery
from core.paths import repo_root, shared_path

RUN = "d8cba4eb"
OUT = repo_root() / "docs" / "calibration" / "G124_length_tier"
TRIALS, BLOCK, PATHS, SEED = 13, 21, 10_000, 20261213
TRUE_SHARPES = (0.0, 0.4, 0.5, 0.6, 0.7)
# name: evidence tier, review rule set, the confidence the length gate reads, in words
CASES = {
    "novel": ("novel", 2, 0.95, "novel, before and after"),
    "documented_before": ("documented", 2, 0.95, "documented, rule sets 1 and 2"),
    "documented_after": ("documented", 4, 0.80, "documented, rule set 4"),
}
LEAD_PATHS = 2_500  # the lead's note of 2026-12-12 20:35, true Sharpe 0.4 to 0.7
LEAD = {
    "novel": (0.033, 0.074, 0.185, 0.326),
    "documented_before": (0.036, 0.078, 0.190, 0.333),
    "documented_after": (0.159, 0.308, 0.488, 0.644),
}


def book_over_cash() -> np.ndarray:
    run = shared_path("data", "backtest_runs", RUN)
    book = pd.read_parquet(run / "daily_returns.parquet").iloc[:, 0]
    cash = pd.read_parquet(run / "stages" / "01_data" / "rf_daily.parquet").iloc[:, 0]
    over = (book - cash.reindex(book.index).fillna(0.0)).to_numpy()
    saved = json.loads((run / "stats_battery.json").read_text())
    if abs(probabilistic_sharpe_ratio(over) - saved["psr"]) > 1e-9:
        sys.exit(f"the returns of run {RUN} do not give its saved PSR")
    return over


def passes(path: np.ndarray, min_psr: float, min_dsr: dict) -> dict:
    """Case -> does this path clear PSR, DSR and the length gate."""
    sharpe = path.mean() / path.std(ddof=1) * np.sqrt(252)
    psr = probabilistic_sharpe_ratio(path)
    dsr = deflated_sharpe_ratio(path, n_trials=TRIALS)
    return {
        case: bool(
            psr >= min_psr
            and dsr >= min_dsr[tier]
            and len(path) >= minimum_backtest_length(sharpe, TRIALS, confidence=at)
        )
        for case, (tier, _, at, _) in CASES.items()
    }


def review_says(path: np.ndarray, case: str, manifest, costs, config) -> bool:
    """The same three gates, answered by the review's own code under the case's rule set."""
    tier, rules, _, _ = CASES[case]
    book = manifest.model_copy(
        update={"evidence_tier": tier, "gate_rules": rules, "n_trials": TRIALS}
    )
    r = pd.Series(path, index=pd.bdate_range("2006-03-01", periods=len(path)))
    sharpe = path.mean() / path.std(ddof=1) * np.sqrt(252)
    battery = stats_battery(r, book, sharpe, config=config)
    metrics = {"sharpe_ratio": sharpe, "max_drawdown": -0.05}
    gates = evaluate_gates(book, battery, costs, {}, metrics=metrics, config=config)
    return all(gates["gates"][g]["passed"] for g in ("psr", "dsr", "minbtl"))


def sharpe_needed(days: int, confidence: float) -> float:
    """The least observed Sharpe, to 0.001, that the length gate accepts on ``days`` sessions."""
    grid = np.arange(0.2, 1.5, 0.001)
    ok = [
        s
        for s in grid
        if minimum_backtest_length(s, TRIALS, confidence=confidence) <= days
    ]
    return round(float(ok[0]), 3)


def gap_in_errors(mine: float, lead: float, paths: int) -> float:
    """How far apart the two simulations are, in standard errors of their difference."""
    noise = np.sqrt(lead * (1 - lead) * (1 / paths + 1 / LEAD_PATHS))
    return float(abs(mine - lead) / noise)


def simulate(paths: int = PATHS) -> dict:
    over, config = book_over_cash(), load_factory_config()
    min_psr = float(config.raw["gates"]["candidate_to_paper"]["min_psr"])
    min_dsr = {t: config.min_dsr(t) for t in ("documented", "novel")}
    n, sd = len(over), over.std(ddof=1)
    run = shared_path("data", "backtest_runs", RUN)
    manifest = load_manifest(run / "manifest_snapshot.yaml")
    costs = json.loads((run / "sensitivity.json").read_text())["cost"]
    rng = np.random.default_rng(SEED)
    won = {(s, c): 0 for s in TRUE_SHARPES for c in CASES}
    checked = {c: 0 for c in CASES}
    for i in range(paths):
        starts = rng.integers(0, n, size=n // BLOCK + 1)
        days = ((starts[:, None] + np.arange(BLOCK)) % n).ravel()[:n]
        path = over[days] - over.mean()
        for s in TRUE_SHARPES:
            x = path + s * sd / np.sqrt(252)
            for c, ok in passes(x, min_psr, min_dsr).items():
                won[s, c] += ok
                # 40 paths a case: the review's own code has to give the same answer
                if i < 8:
                    if review_says(x, c, manifest, costs, config) != ok:
                        sys.exit(f"the review disagrees: path {i}, Sharpe {s}, {c}")
                    checked[c] += 1
    rate = {c: [won[s, c] / paths for s in TRUE_SHARPES] for c in CASES}
    for c, lead in LEAD.items():
        for s, mine, theirs in zip(TRUE_SHARPES[1:], rate[c][1:], lead):
            if gap_in_errors(mine, theirs, paths) > 3:
                sys.exit(f"{c} at {s}: {mine:.1%} here, {theirs:.1%} from the lead")
    return {
        "run": RUN,
        "sessions": n,
        "trials": TRIALS,
        "paths": paths,
        "block_days": BLOCK,
        "seed": SEED,
        "true_sharpes": list(TRUE_SHARPES),
        "pass_rate": rate,
        "lead": {c: list(v) for c, v in LEAD.items()},
        "sharpe_needed": {
            "0.95": sharpe_needed(n, 0.95),
            "0.80": sharpe_needed(n, 0.80),
        },
        "checked_against_review": checked,
    }


def render(d: dict) -> str:
    at = d["true_sharpes"].index(0.5)
    before, after = (
        d["pass_rate"][c][at] for c in ("documented_before", "documented_after")
    )
    gaps = [
        (abs(mine - lead), gap_in_errors(mine, lead, d["paths"]))
        for c in CASES
        for mine, lead in zip(d["pass_rate"][c][1:], d["lead"][c])
    ]
    head = " | ".join(f"{s:g}" for s in d["true_sharpes"])
    lines = [
        "# G124: the length gate at the evidence tier's own level (DX131)",
        "",
        f"**A documented book with a true Sharpe of 0.5 passes the three luck gates {after:.1%} of "
        f"the time under review rule set 4, {before:.1%} before.** The owner approved the change on "
        f"the lead's 30.8% and 7.8% ({LEAD_PATHS:,} paths). Across all 12 of the lead's figures the "
        f"largest gap is {100 * max(g for g, _ in gaps):.1f} points, {max(e for _, e in gaps):.1f} standard "
        "errors, so the two simulations agree.",
        "",
        "A true Sharpe is the one the book would show over an endless history. On 19.5 years the "
        "Sharpe a backtest shows is that number plus luck, about ± 0.45 (95% range), so a good "
        "book often misses a fixed bar and a worthless one sometimes clears it.",
        "",
        f"Share of simulated books that pass, by true Sharpe ({d['trials']} trials, "
        f"{d['sessions']:,} sessions, {d['paths']:,} paths; the lead's figures in brackets):",
        "",
        f"| True Sharpe | {head} |",
        "|---|" + "---|" * len(d["true_sharpes"]),
    ]
    for c, (_, _, _, words) in CASES.items():
        cells = []
        for s, p in zip(d["true_sharpes"], d["pass_rate"][c]):
            lead = dict(zip(d["true_sharpes"][1:], d["lead"][c])).get(s)
            digits = 2 if s == 0 else 1
            cells.append(f"{p:.{digits}%}" + (f" ({lead:.1%})" if lead else ""))
        lines.append(f"| {words} | " + " | ".join(cells) + " |")
    need = d["sharpe_needed"]
    lines += [
        "",
        f"The bar itself: on {d['sessions']:,} sessions and {d['trials']} trials the length gate "
        f"needs an observed Sharpe of {need['0.95']:.2f} at 95% confidence and {need['0.80']:.2f} "
        "at 80%. The documented DSR gate asks for about the same 0.62, so before the change the "
        "length gate alone decided and the documented tier gave no relief.",
        "",
        "What the change costs: the first column. A worthless book that calls itself documented "
        "gets past luck more often than before, so the tier has to be earned (at least two "
        "independent out-of-sample studies of the same mechanism, with notes in "
        "`knowledge/papers/`; that rule is unchanged).",
        "",
        "What this leaves out: the cost, correlation and spanning-alpha gates and the kill checks. "
        "Every rate is an upper bound for the whole review.",
        "",
        f"Method: {d['block_days']}-day blocks of the daily returns over cash of run `{d['run']}`, "
        "the mean moved to the true Sharpe, judged by the repo's own functions. On "
        f"{sum(d['checked_against_review'].values())} of the cases the review's own code was asked "
        "as well and gave the same answer each time. Rebuild: "
        "`PYTHONPATH=. python scripts/g124_length_tier.py`.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    d = simulate()
    Path(f"{OUT}.json").write_text(json.dumps(d, indent=1) + "\n")
    Path(f"{OUT}.md").write_text(render(d))
    print(render(d))


if __name__ == "__main__":
    main()
