"""IDEA-105 rule power (G163), written before any data: no price is read here.

The rule: D = TC - LO monthly (both books at 10% ex ante), mean of D in the months a 60/40 futures proxy lost money,
one-sided circular block bootstrap (block 6, 2,000 draws), p <= 0.10 on the full window AND on the window without
the 12 months of 2008 (a pass carried by 2008 alone is no pass). Simulated: 208 months (1994-02..2011-05; 2008 is
months 168-179), the proxy down in 38% of months (an assumption, not read), D normal with monthly sd 3.4%
(two 10%-vol books with correlation 0.3), mean D chosen per case in down and up months.
Run: python knowledge/studies/2026-12-19_eda_commodity-trend-carry/rule_power.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

N, P_DOWN, SD, BLOCK, DRAWS, SIMS, ALPHA, SEED = (
    208,
    0.38,
    0.034,
    6,
    2000,
    2000,
    0.10,
    20261219,
)


def blocks(n: int, rng: np.random.Generator) -> np.ndarray:
    k = int(np.ceil(n / BLOCK))
    starts = rng.integers(0, n, size=(DRAWS, k))
    idx = (starts[:, :, None] + np.arange(BLOCK)[None, None, :]) % n
    return idx.reshape(DRAWS, -1)[:, :n]


def rule_p(d: np.ndarray, down: np.ndarray, idx: np.ndarray) -> float:
    dn = down[idx]
    m = (d[idx] * dn).sum(1) / np.maximum(dn.sum(1), 1)
    return float((m <= 0).mean())


Y2008 = np.arange(168, 180)


def main() -> None:
    rng = np.random.default_rng(SEED)
    cases = {
        "null: D = 0": (0.0, 0.0),
        "premium only, D +0.25% every month": (0.0025, 0.0025),
        "D +0.25% in down months only": (0.0025, 0.0),
        "D +0.50% in down months only": (0.005, 0.0),
        "D +0.75% in down months only": (0.0075, 0.0),
        "D +1.00% in down months only": (0.01, 0.0),
        "D +0.50% in down months, -0.25% in up months": (0.005, -0.0025),
    }
    out = {
        "months": N,
        "p_down": P_DOWN,
        "sd_monthly": SD,
        "block": BLOCK,
        "draws": DRAWS,
        "sims": SIMS,
        "alpha": ALPHA,
    }
    for name, (mu_dn, mu_up) in cases.items():
        full = joint = 0
        keep = np.setdiff1d(np.arange(N), Y2008)
        for _ in range(SIMS):
            down = rng.random(N) < P_DOWN
            d = rng.normal(np.where(down, mu_dn, mu_up), SD)
            p_full = rule_p(d, down, blocks(N, rng))
            p_ex = rule_p(d[keep], down[keep], blocks(len(keep), rng))
            full += p_full <= ALPHA
            joint += (p_full <= ALPHA) and (p_ex <= ALPHA)
        out[name] = {
            "full_window": round(full / SIMS, 3),
            "full_and_without_2008": round(joint / SIMS, 3),
        }
        print(name, out[name])
    (Path(__file__).with_suffix(".json")).write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
