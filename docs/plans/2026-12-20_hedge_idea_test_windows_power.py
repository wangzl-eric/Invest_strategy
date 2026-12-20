# 2026-12-20: created by researcher session spare-4 (lead goal G174). Committed before its first run.
"""Power of three hedge tests as a function of window length, from priors already written. No market data is read.

Fixed here, before the first run. Each rule keeps its own recorded level; nothing is loosened for a longer window.

* IDEA-105 (G171): mean of D = TC - LO in the 60/40's down months, one-sided circular block bootstrap (block 6, 2,000
  draws), pass = p <= 0.0352 on the full window AND without its first 12 months. Prior +0.574% a month. Histories are
  drawn in blocks of 6 from the saved EDA months (pysystemtrade 1994-2011 or CME 2011-2021, chance 1/2 each), re-centred.
* IDEA-100 V0 (G170): pass = t >= 2, P = Phi(S sqrt(T) - 2), prior Sharpe 0.187. Closed form, no simulation.
* GENERIC: a hedge scaled to 10% volatility a year, judged on its mean in the worst tenth of the window's 60/40 months,
  with IDEA-105's bootstrap, level and two legs. Prior: half of +14.5% a year, the 12-month trend rule's return in the
  eight S&P 500 drawdowns of 1985-2018 at 10% volatility (Harvey et al. 2019, JPM 45(5), Exhibit 2), so +0.57% a month.
  Monthly noise: Student t with 5 degrees of freedom, independent months, the bad months placed at random.
* HALF: every rule again at half of its prior; NULL: at zero effect in the bad months, the false-pass rate.
* SLOPE (option e): does D move against the 60/40? Slope of monthly D on the 60/40 return below 0 by the same bootstrap,
  level and legs, at half of the slope in the saved EDA months, and at slope 0. It answers another question than the mean.

ADDED AFTER the first run (2026-12-20 13:16 SGT), which showed the generic rule passing 3.5% to 4.9% of the time at zero
effect (too few bad months for a bootstrap), against 2% for IDEA-105's:

* GENERIC, SIZE-MATCHED: the generic rule with its level tightened, per length, until zero effect passes 2.2% of the time
  (G171's recorded rate). The first run's generic curve stays in the file; the page leads with the tightened one.
* SLOPE, WEEKLY: the slope test on weekly returns (blocks of 26 weeks, first 52 weeks left out in the second leg).

Run: PYTHONPATH=. python docs/plans/2026-12-20_hedge_idea_test_windows_power.py   (about 5 minutes on 4 processes)
"""

from __future__ import annotations

import importlib.util
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[1] / "knowledge/studies/2026-12-19_eda_commodity-trend-carry"
OUT = HERE / "2026-12-20_hedge_idea_test_windows_power.json"
_spec = importlib.util.spec_from_file_location(
    "g171_holdout_power", STUDY / "holdout_power.py"
)
hp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hp)

SIMS, SEED, BLOCK, DRAWS = 3000, 20261220, hp.BLOCK, hp.DRAWS
LEVEL = json.loads((STUDY / "holdout_power.json").read_text())["raw_level"]
V0 = json.loads(
    (STUDY.parent / "2026-12-19_sandbox_credit-v0-book/results/prior.json").read_text()
)["decision"]["central_sharpe"]
GEN_SD, GEN_MU = 0.10 / np.sqrt(12), 0.5 * (1.145 ** (1 / 12) - 1)
YEARS = (5, 7, 10, 15, 20, 25, 30, 35, 40)
HOLDOUT = 57  # 2022-01..2026-09, G171
MATCH = 0.022  # G171's false-pass rate at 57 months, both legs (holdout_power.json)
# IDEA-105 on one vendor (pysystemtrade): see the page, section 4
OWN = {
    "1986-01..1992-12": 84,
    "1986-01..1992-12 + 2022-01..2024-03": 111,
    "the same + 33 months if the file is extended to 2026-12": 144,
}


def block_p(
    num: np.ndarray, den: np.ndarray, rng: np.random.Generator, block: int = BLOCK
) -> tuple[np.ndarray, np.ndarray]:
    """Bootstrap sums of ``num`` and ``den`` (rows = series, columns = months), as hp.rule_p draws them, by block sums."""
    n = num.shape[1]
    k = int(np.ceil(n / block))
    last = n - block * (k - 1)
    start = rng.integers(0, n, (DRAWS, k))

    def sums(x: np.ndarray) -> np.ndarray:
        c = np.concatenate(
            [np.zeros((len(x), 1)), np.cumsum(np.hstack([x, x[:, :block]]), axis=1)], 1
        )
        full, part = c[:, block : block + n] - c[:, :n], c[:, last : last + n] - c[:, :n]  # fmt: skip
        return full[:, start[:, :-1]].sum(2) + part[:, start[:, -1]]

    return sums(num), sums(den)


def mean_p(d: np.ndarray, bad: np.ndarray, rng: np.random.Generator) -> float:
    s, m = block_p((d * bad)[None], bad[None].astype(float), rng)
    return float((s[0] / np.maximum(m[0], 1) <= 1e-15).mean())


def slope_p(
    d: np.ndarray, r: np.ndarray, rng: np.random.Generator, block: int = BLOCK
) -> float:
    s, _ = block_p(np.stack([d * r, d, r, r * r]), np.zeros((1, len(d))), rng, block)
    n = len(d)
    return float((s[0] - s[1] * s[2] / n >= 0).mean())


def week(r: pd.Series) -> pd.Series:
    return (1 + r.dropna()).resample("W-FRI").prod() - 1


def months(step=hp.month) -> dict:
    """(down, D, 60/40 return) of the two saved EDA samples; by month the first two are hp.samples()."""
    a = pd.read_csv(STUDY / "results/daily.csv.gz", index_col=0, parse_dates=True)
    b = pd.read_csv(
        STUDY / "results/seen_cme_daily.csv.gz", index_col=0, parse_dates=True
    )
    lb = pd.read_csv(
        STUDY / "results/seen_cme_label.csv", index_col=0, parse_dates=True
    )
    out = {}
    for n, f, lab in (("pst", a, a["P6040"]), ("cme", b, lb["P6040"])):
        j = pd.concat([step(f["TC"]) - step(f["LO"]), step(lab)], axis=1).dropna().to_numpy()  # fmt: skip
        out[n] = (j[:, 1] < 0, j[:, 0], j[:, 1])
    return out


def cell(job: dict) -> dict:
    rng = np.random.default_rng([SEED, job["id"]])
    n, mu, kind = job["n"], job["mu"], job["kind"]
    weekly = kind == "slope_weekly"
    src = months(week) if weekly else months()
    block, skip = (26, 52) if weekly else (BLOCK, 12)
    keys, level = job.get("shape") or list(src), job.get("level", LEVEL)
    hits = full = 0
    count, worst = [], []
    for _ in range(SIMS):
        if kind == "generic":
            bad = np.zeros(n, bool)
            bad[rng.choice(n, int(np.ceil(n / 10)), replace=False)] = True
            d = GEN_SD * rng.standard_t(5, n) / np.sqrt(5 / 3) + mu * bad
            p = mean_p(d, bad, rng), mean_p(d[12:], bad[12:], rng)
        else:
            dn, d0, r0 = src[keys[rng.integers(len(keys))]]
            idx = (
                rng.integers(0, len(d0), int(np.ceil(n / block)))[:, None]
                + np.arange(block)
            ) % len(d0)
            idx = idx.reshape(-1)[:n]
            if kind.startswith("slope"):
                b = np.cov(d0, r0)[0, 1] / r0.var(ddof=1)
                d, r = (d0 - (b - mu * b) * (r0 - r0.mean()))[idx], r0[idx]
                p = (
                    slope_p(d, r, rng, block),
                    slope_p(d[skip:], r[skip:], rng, block),
                )
                bad = dn[idx]
            else:
                x = np.where(
                    dn, d0 - d0[dn].mean() + mu, d0 - d0[~dn].mean() + hp.MU_UP
                )
                d, bad = x[idx], dn[idx]
                p = mean_p(d, bad, rng), mean_p(d[12:], bad[12:], rng)
        full += p[0] <= level
        hits += p[0] <= level and p[1] <= level
        count.append(bad.sum())
        worst.append(max(p))
    if kind == "generic":
        job = {**job, "worst_p": np.sort(worst)}
    return {
        **{k: v for k, v in job.items() if k != "id"},
        "pass": hits / SIMS,
        "full_leg_only": full / SIMS,
        "bad_months": float(np.median(count)),
    }


def years_to(curve: dict, target: float) -> float | None:
    """Linear between simulated lengths; None when 40 years do not reach it."""
    xs, ys = list(curve), list(curve.values())
    for x0, x1, y0, y1 in zip(xs, xs[1:], ys, ys[1:]):
        if y0 < target <= y1:
            return round(x0 + (x1 - x0) * (target - y0) / (y1 - y0), 1)
    return xs[0] if ys[0] >= target else None


def main() -> None:
    jobs = []
    effects = {"null": 0.0, "half": 0.5, "prior": 1.0}
    lengths = [HOLDOUT] + [12 * y for y in YEARS]
    for kind, mu in (("idea105", hp.PRIOR), ("generic", GEN_MU)):
        for n in lengths:
            for e, w in effects.items():
                jobs.append({"kind": kind, "n": n, "effect": e, "mu": mu * w})
    for name, n in OWN.items():
        for shape in (None, ["pst"]):
            for e, w in effects.items():
                jobs.append({"kind": "idea105", "window": name, "n": n, "effect": e, "mu": hp.PRIOR * w, "shape": shape})  # fmt: skip
    for n in (HOLDOUT, 120, 240):
        for e, w in (("null", 0.0), ("half", 0.5)):
            jobs.append({"kind": "slope", "n": n, "effect": e, "mu": w})
    for n in (HOLDOUT, 120, 240):
        for e, w in (("null", 0.0), ("half", 0.5)):
            weeks = int(round(n * 52.18 / 12))
            jobs.append({"kind": "slope_weekly", "months": n, "n": weeks, "effect": e, "mu": w})  # fmt: skip
    for i, j in enumerate(jobs):
        j["id"] = i
    with ProcessPoolExecutor(4) as ex:
        cells = list(ex.map(cell, jobs))
    curves = {}
    for kind in ("idea105", "generic"):
        for e in effects:
            curves[f"{kind} {e}"] = {c["n"] / 12: round(c["pass"], 4) for c in cells if c["kind"] == kind and c["effect"] == e and "window" not in c}  # fmt: skip
    matched = {}
    worst = {
        (c["n"] / 12, c["effect"]): c.pop("worst_p")
        for c in cells
        if c["kind"] == "generic"
    }
    for n in lengths:
        y = n / 12
        # largest level at which zero effect passes at most MATCH of the time
        matched[y] = float(worst[y, "null"][int(MATCH * SIMS)] - 1e-9)
    for e in effects:
        curves[f"generic_matched {e}"] = {y: round(float((worst[y, e] <= v).mean()), 4) for y, v in matched.items()}  # fmt: skip
    for e, w in effects.items():
        curves[f"idea100 {e}"] = {t: round(float(norm.cdf(w * V0 * np.sqrt(t) - 2)), 4) for t in [n / 12 for n in lengths]}  # fmt: skip
    reach = {
        k: {"10%": years_to(v, 0.10), "50%": years_to(v, 0.50)}
        for k, v in curves.items()
        if not k.endswith("null")
    }
    for e, w in (("half", 0.5), ("prior", 1.0)):
        reach[f"idea100 {e}"] = {f"{100 * q:.0f}%": round(((2 + norm.ppf(q)) / (w * V0)) ** 2, 1) for q in (0.1, 0.5)}  # fmt: skip
    # normal approximation for 50%, where the simulated curve stops short: mean / (sd / sqrt(bad months)) = z of the level
    z, src = norm.ppf(1 - LEVEL), months()
    sd = float(np.sqrt(np.mean([d[b].var(ddof=1) for b, d, _ in src.values()])))
    share = float(np.mean([b.mean() for b, _, _ in src.values()]))
    approx = {}
    for k, mu, s, q in (("idea105", hp.PRIOR, sd, share), ("generic", GEN_MU, GEN_SD, 0.10)):  # fmt: skip
        for e, w in (("half", 0.5), ("prior", 1.0)):
            approx[f"{k} {e}"] = round((z * s / (mu * w)) ** 2 / q / 12, 1)
    out = {
        "made": pd.Timestamp.now(tz="Asia/Singapore").isoformat(timespec="seconds"),
        "level_raw": LEVEL,
        "sims": SIMS,
        "priors": {
            "idea105_mean_down_month": hp.PRIOR,
            "idea100_sharpe": V0,
            "generic_mean_bad_month": GEN_MU,
            "generic_sd_month": GEN_SD,
        },
        "idea105_sd_down": sd,
        "idea105_down_share": share,
        "slopes_in_saved_months": {
            k: float(np.cov(d, r)[0, 1] / r.var(ddof=1)) for k, (_, d, r) in src.items()
        },
        "generic_matched_level": matched,
        "curves_pass_by_years": curves,
        "years_to_reach": reach,
        "years_to_50pct_normal_approximation_full_leg": approx,
        "idea105_own_windows_and_slope": [
            c for c in cells if "window" in c or c["kind"].startswith("slope")
        ],
        "cells": cells,
    }
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "cells"}, indent=1))


if __name__ == "__main__":
    main()
