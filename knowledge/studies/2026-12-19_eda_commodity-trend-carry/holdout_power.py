# 2026-12-19: created by researcher session spare-4 (lead goal G171). Committed before its first run. No price is read and
# nothing after 2021-12-31: it resamples the saved EDA months (results/*.csv.gz) and simulates the 2022 holdout.
"""Power of IDEA-105's one counted test on 2022 onward (G171).

Fixed here, before the first run:

* RULE: mean of D = TC - LO in the 60/40 proxy's down months; one-sided circular block bootstrap (block 6, 2,000 draws),
  the EDA's statistic. Pass = both legs, the full window AND the window without 2022, at the same level.
* LEVEL: the standing screen gate, BH-adjusted p <= 0.067 in family ts_momentum (18 ledger specs on 2026-12-19, this is the
  19th; a hand count of 20 stood here before the run, which reads the ledger itself). ``raw_level`` turns it into a raw p. The EDA's 0.10 is shown beside it and is not the rule.
* PRIOR for the mean of D in down months: half the EDA's +1.147% a month = +0.574%. Standard error 0.457%, read from the EDA's
  own p (0.006, z 2.51).
* RECORDED pass probability: the SMALLER of (a) power at the point prior and (b) power averaged over the prior's error.
* MONTHS: 57 (2022-01..2026-09) and 45 (to the exploratory cutoff, 2025-09). 2022 is the first 12.
* SHAPE: pairs (label, D) drawn in blocks of 6 from the EDA's two samples, pysystemtrade 1994-2011 and CME 2011-2021 (either
  sample with chance 1/2 per simulated history), with D re-centred so that down months average mu and up months -0.25%.

Run: PYTHONPATH=. python <this folder>/holdout_power.py   (reads the signal ledger for the family's p-values)
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BLOCK, DRAWS, SIMS, SEED = 6, 2000, 3000, 20261219
BH_MAX, EDA_LEVEL, MU_UP = 0.067, 0.10, -0.0025
EDA_MEAN, SHRINK, SE = 0.01147, 0.5, 0.00457
PRIOR = EDA_MEAN * SHRINK
FAMILY = "ts_momentum"


def raw_level(pvals: np.ndarray) -> float:
    """Largest raw p of one more spec whose BH-adjusted p in the family is still <= BH_MAX."""
    best = 0.0
    for p in np.arange(0.0005, 0.1, 0.0001):
        s = np.sort(np.append(pvals, p))
        adj = np.minimum.accumulate((s * len(s) / np.arange(1, len(s) + 1))[::-1])[::-1]
        if adj[np.searchsorted(s, p)] <= BH_MAX:
            best = p
    return round(float(best), 4)


def month(r: pd.Series) -> pd.Series:
    return (1 + r.dropna()).groupby(r.dropna().index.to_period("M")).prod() - 1


def samples() -> dict:
    """The EDA's (down, D) months of the two samples; the CME label is rebuilt from ES and ZN to 2021-12-31."""
    a = pd.read_csv(HERE / "results/daily.csv.gz", index_col=0, parse_dates=True)
    b = pd.read_csv(
        HERE / "results/seen_cme_daily.csv.gz", index_col=0, parse_dates=True
    )
    lab_b = pd.read_csv(
        HERE / "results/seen_cme_label.csv", index_col=0, parse_dates=True
    )["P6040"]
    out = {}
    for n, f, lab in (("pst", a, a["P6040"]), ("cme", b, lab_b)):
        j = pd.concat(
            [month(f["TC"]) - month(f["LO"]), month(lab)], axis=1, keys=["d", "l"]
        ).dropna()
        out[n] = (j["l"].to_numpy() < 0, j["d"].to_numpy())
    return out


def rule_p(
    d: np.ndarray, down: np.ndarray, rng: np.random.Generator
) -> tuple[float, int]:
    n = len(d)
    k = int(np.ceil(n / BLOCK))
    idx = (rng.integers(0, n, (DRAWS, k))[:, :, None] + np.arange(BLOCK)) % n
    idx = idx.reshape(DRAWS, -1)[:, :n]
    dn = down[idx]
    m = (d[idx] * dn).sum(1) / np.maximum(dn.sum(1), 1)
    return float((m <= 0).mean()), int(down.sum())


def simulate(
    src: dict,
    n: int,
    mu: float,
    rng: np.random.Generator,
    level: float,
    se: float = 0.0,
    down_2022: float | None = None,
) -> dict:
    hits = {"rule": 0, "full_only": 0, "eda_0.10": 0}
    downs, downs_ex = [], []
    keys = list(src)
    for _ in range(SIMS):
        dn0, d0 = src[keys[rng.integers(len(keys))]]
        m = mu + (se * rng.standard_normal() if se else 0.0)
        shifted = np.where(dn0, d0 - d0[dn0].mean() + m, d0 - d0[~dn0].mean() + MU_UP)
        k = int(np.ceil(n / BLOCK))
        idx = (rng.integers(0, len(d0), k)[:, None] + np.arange(BLOCK)) % len(d0)
        idx = idx.reshape(-1)[:n]
        if down_2022 is not None:  # 2022 forced to hold about this share of down months
            pick = rng.random(12) < down_2022
            idx[:12] = np.where(
                pick,
                rng.choice(np.flatnonzero(dn0), 12),
                rng.choice(np.flatnonzero(~dn0), 12),
            )
        dn, d = dn0[idx], shifted[idx]
        p1, k1 = rule_p(d, dn, rng)
        p2, k2 = rule_p(d[12:], dn[12:], rng)
        hits["full_only"] += p1 <= level
        hits["rule"] += p1 <= level and p2 <= level
        hits["eda_0.10"] += p1 <= EDA_LEVEL and p2 <= EDA_LEVEL
        downs.append(k1)
        downs_ex.append(k2)
    return {
        **{k: round(v / SIMS, 3) for k, v in hits.items()},
        "down_months": float(np.median(downs)),
        "down_months_without_2022": float(np.median(downs_ex)),
    }


def main() -> None:
    from alpha_research.signals.ledger import SignalLedger

    fam = SignalLedger().family_pvalues(FAMILY)
    level = raw_level(fam.to_numpy(float))
    src, rng = samples(), np.random.default_rng(SEED)
    out = {
        "family": FAMILY,
        "family_specs_before": int(len(fam)),
        "bh_max": BH_MAX,
        "raw_level": level,
        "prior_mean_down": PRIOR,
        "prior_se": SE,
        "sims": SIMS,
        "draws": DRAWS,
        "samples": {
            k: {
                "months": len(d),
                "down_share": round(float(dn.mean()), 3),
                "sd_down": round(float(d[dn].std()), 4),
            }
            for k, (dn, d) in src.items()
        },
    }
    for n in (57, 45):
        res = {}
        for mu in (0.0, 0.0025, 0.005, PRIOR, 0.0075, 0.01, EDA_MEAN, 0.015):
            res[f"mean D in down months {100 * mu:+.3f}%"] = simulate(
                src, n, mu, rng, level
            )
        res["averaged over the prior's error"] = simulate(
            src, n, PRIOR, rng, level, se=SE
        )
        res["point prior, 2022 with two thirds down months (assumption)"] = simulate(
            src, n, PRIOR, rng, level, down_2022=2 / 3
        )
        out[f"{n} months"] = res
        point, avg = (
            res[f"mean D in down months {100 * PRIOR:+.3f}%"]["rule"],
            res["averaged over the prior's error"]["rule"],
        )
        out[f"{n} months"]["RECORDED"] = min(point, avg)
    (HERE / "holdout_power.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
