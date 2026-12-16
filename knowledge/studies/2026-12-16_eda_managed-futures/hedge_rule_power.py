"""IDEA-102 hedge rule (DX148): its false-pass rate and power, before any CTA data (G151 add-on 2).

Reads only R1's recorded daily returns (G144, M-070: knowledge/studies/2026-12-16_ladder-r1-r2-r4/results/
ladder_daily.csv.gz), a recorded result and not CTA data. The CTA side is simulated: normal monthly returns at 10%
annual volatility with a chosen mean in R1's up and down months. Writes hedge_rule_power.json.
Run: PYTHONPATH=. python knowledge/studies/2026-12-16_eda_managed-futures/hedge_rule_power.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
R1 = HERE.parent / "2026-12-16_ladder-r1-r2-r4" / "results" / "ladder_daily.csv.gz"
WINDOW = ("2011-06", "2021-12")
BLOCK, DRAWS, SIMS, ALPHA, SEED = 5, 2000, 4000, 0.10, 20261216
SIG = 0.10 / np.sqrt(12)


def rule_p(cta: np.ndarray, r1: np.ndarray, idx: np.ndarray) -> float:
    """One-sided p: share of block-bootstrap draws of the (R1, CTA) month pairs whose CTA mean in R1's down months is <= 0."""
    down = r1[idx] < 0
    m = (cta[idx] * down).sum(1) / down.sum(1)
    return float((m <= 0).mean())


def blocks(n: int, rng) -> np.ndarray:
    nb = int(np.ceil(n / BLOCK))
    starts = rng.integers(0, n, size=(DRAWS, nb))
    return ((starts[:, :, None] + np.arange(BLOCK)[None, None, :]) % n).reshape(
        DRAWS, -1
    )[:, :n]


def main() -> None:
    daily = pd.read_csv(R1, index_col=0, parse_dates=True)["R1"]
    r1 = ((1 + daily).resample("ME").prod() - 1).loc[WINDOW[0] : WINDOW[1]].to_numpy()
    n, down = len(r1), r1 < 0
    rng = np.random.default_rng(SEED)
    idx = blocks(n, rng)
    cases = {
        "null: no premium, no hedge": (0.0, 0.0),
        "premium only, Sharpe 0.15": (0.00125, 0.00125),
        "premium only, Sharpe 0.3": (0.0025, 0.0025),
        "hedge +0.25% a month in R1 down months": (0.0, 0.0025),
        "hedge +0.50% a month in R1 down months": (0.0, 0.005),
        "hedge +0.75% a month in R1 down months": (0.0, 0.0075),
        "hedge +1.00% a month in R1 down months": (0.0, 0.01),
        "hedge +0.50% plus premium Sharpe 0.3": (0.0025, 0.0075),
    }
    out = {
        "months": n,
        "r1_down_months": int(down.sum()),
        "block": BLOCK,
        "draws": DRAWS,
        "sims": SIMS,
        "alpha": ALPHA,
    }
    for name, (up, dn) in cases.items():
        hits = 0
        for _ in range(SIMS):
            c = rng.normal(0.0, SIG, n) + np.where(down, dn, up)
            hits += rule_p(c, r1, idx) <= ALPHA
        out[name] = round(hits / SIMS, 3)
    (HERE / "hedge_rule_power.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
