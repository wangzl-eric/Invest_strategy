"""DX126 (2026-12-13): the pass chances on 1970 to 1992, checked with the review's own functions.

prior.py gets them from a formula. This draws 3,000 samples of 23 years in 21-day blocks from the stand-in's saved days,
shifts each to a true Sharpe of 0.3, 0.4 or 0.5, and asks PSR >= 0.90, DSR >= 0.80 and the length check at 0.80.
No return from those years is read. Run from the repository root:

    PYTHONPATH=. python alpha_research/research/strategies/base_book_v1/prior/check_untouched_years.py

Printed on 2026-12-13: one counted trial 0.569, 0.730, 0.851 (formula 0.562, 0.738, 0.868);
29 trials 0.073, 0.156, 0.276 (formula 0.048, 0.118, 0.240).
"""

import importlib.util
import json
from pathlib import Path

import numpy as np

from alpha_research.backtests.stats.minimum_backtest import minimum_backtest_length
from alpha_research.backtests.stats.sharpe_tests import (
    deflated_sharpe_ratio,
    probabilistic_sharpe_ratio,
)

HERE = Path(__file__).resolve().parent
SHARPES, COUNTS, BLOCK, PATHS = (0.3, 0.4, 0.5), (1, 29), 21, 3000


def main() -> None:
    spec = importlib.util.spec_from_file_location("prior", HERE / "prior.py")
    prior = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prior)
    now = json.loads((HERE / "prior_read.json").read_text())["these_years"]
    days = prior.fixed_mix(prior.load(), now["stand_in"]).to_numpy()
    n, sd, rng = 23 * 252, days.std(ddof=1), np.random.default_rng(20261213)
    hits = {(t, k): 0 for k in COUNTS for t in SHARPES}
    for _ in range(PATHS):
        starts = rng.integers(0, len(days), n // BLOCK + 1)
        picked = ((starts[:, None] + np.arange(BLOCK)) % len(days)).ravel()[:n]
        for t in SHARPES:
            y = days[picked] - days.mean() + t * sd / np.sqrt(252)
            sharpe = y.mean() / y.std(ddof=1) * np.sqrt(252)
            for k in COUNTS:
                hits[t, k] += bool(
                    probabilistic_sharpe_ratio(y) >= 0.90
                    and deflated_sharpe_ratio(y, k) >= 0.80
                    and minimum_backtest_length(sharpe, k, confidence=0.80) <= n
                )
    for (t, k), h in hits.items():
        print(f"true Sharpe {t}, {k} counted: passes {h / PATHS:.3f}")


if __name__ == "__main__":
    main()
