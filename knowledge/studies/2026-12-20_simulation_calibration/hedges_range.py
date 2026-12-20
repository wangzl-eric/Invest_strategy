# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177, part A). Committed before its first run.
"""IDEA-105's and IDEA-100's pass chance under every assumption of plan_a.md section 4. No market data beyond 2021.

IDEA-105: G171's own rule (one-sided block bootstrap of the mean in down months, level 0.0352, full window and without its first
12 months), on histories drawn from its saved EDA months. The sums over blocks are G174's (the same test, faster). Its recorded
point-prior number, 5.8%, must come back within counting error.
IDEA-100: t >= 2 on weekly returns over 4.885 years, against the formula's 5.6%.

Run: PYTHONPATH=. OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 python <this folder>/hedges_range.py
"""

from __future__ import annotations

import importlib.util
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.signal import lfilter
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
_spec = importlib.util.spec_from_file_location(
    "g174", ROOT / "docs/plans/2026-12-20_hedge_idea_test_windows_power.py"
)
g174 = importlib.util.module_from_spec(_spec)
sys.modules["g174"] = g174
_spec.loader.exec_module(g174)
hp = g174.hp

SEED, WORKERS, CHUNK = 20261220177, 6, 250
ONE, SETS, PER_SET, NULL = 4000, 300, 1000, 10_000
OUT = HERE / "results/hedges_range.json"

# ------------------------------------------------------------------ IDEA-105
BASE105 = {
    "shrink": 0.5,
    "error": 0.0,
    "from_pst": 0.5,
    "block": 6.0,
    "down_share": 0.0,
    "spread": 1.0,
    "bad_2022": 0.0,
}
#: ends tried; ``down_share`` 0 means as drawn, ``error`` in standard errors of the mean
ENDS105 = {
    "shrink": (0.25, 1.0),
    "error": (1.0,),
    "from_pst": (0.0, 1.0),
    "block": (1.0, 12.0),
    "down_share": (0.25, 0.45),
    "spread": (0.75, 1.33),
    "bad_2022": (1.0,),
}
MONTHS = 57


def one105(p: dict, rng: np.random.Generator, src: dict) -> bool:
    dn0, d0 = src["pst" if rng.random() < p["from_pst"] else "cme"]
    m = hp.EDA_MEAN * p["shrink"] + p["error"] * hp.SE * rng.standard_normal()
    up, down = d0[~dn0].mean(), d0[dn0].mean()
    x = np.where(dn0, (d0 - down) * p["spread"] + m, (d0 - up) * p["spread"] + hp.MU_UP)
    block = int(round(p["block"]))
    start = rng.integers(0, len(d0), int(np.ceil(MONTHS / block)))
    if p["down_share"]:
        # keep a drawn block with a chance that leaves the wanted share of down months
        share = np.array(
            [dn0[(s + np.arange(block)) % len(d0)].mean() for s in range(len(d0))]
        )
        tilt = _tilt(share, p["down_share"])
        start = rng.choice(len(d0), len(start), p=tilt)
    idx = ((start[:, None] + np.arange(block)) % len(d0)).reshape(-1)[:MONTHS]
    if p["bad_2022"]:
        idx[:12] = np.where(
            rng.random(12) < 2 / 3,
            rng.choice(np.flatnonzero(dn0), 12),
            rng.choice(np.flatnonzero(~dn0), 12),
        )
    dn, d = dn0[idx], x[idx]
    return (
        g174.mean_p(d, dn, rng) <= g174.LEVEL
        and g174.mean_p(d[12:], dn[12:], rng) <= g174.LEVEL
    )


def _tilt(share: np.ndarray, want: float) -> np.ndarray:
    """Weights exp(k * share) on block starts so the average share of down months is ``want``."""
    lo, hi = -60.0, 60.0
    for _ in range(60):
        k = (lo + hi) / 2
        w = np.exp(k * (share - share.max())) if k > 0 else np.exp(k * share)
        w /= w.sum()
        lo, hi = (k, hi) if w @ share < want else (lo, k)
    return w


# ------------------------------------------------------------------ IDEA-100
WEEKS = int(round(1231 / 252 * 52))
BASE100 = {
    "sharpe": g174.V0,
    "error": 0.0,
    "tail": 0.0,
    "clustering": 0.0,
    "autocorrelation": 0.0,
    "jumps": 0.0,
}
ENDS100 = {
    "sharpe": (0.13, 0.37),
    "error": (0.20,),
    "tail": (0.25,),
    "clustering": (0.7,),
    "autocorrelation": (0.2,),
    "jumps": (1.0,),
}


def one100(p: dict, rng: np.random.Generator) -> bool:
    """``tail`` is one over the degrees of freedom, so 0 is normal and 0.25 is four degrees."""
    x = rng.standard_normal(WEEKS)
    if p["tail"]:
        df = 1 / p["tail"]
        x = x * np.sqrt((df - 2) / rng.chisquare(df, WEEKS))
    if p["clustering"]:
        a = 0.5 ** (1 / 13)
        e = rng.standard_normal(WEEKS) * np.sqrt(1 - a**2)
        e[0] = rng.standard_normal()
        h = p["clustering"] * lfilter([1.0], [1.0, -a], e)
        x = x * np.exp(h - p["clustering"] ** 2)
    if p["jumps"]:
        hit = rng.random(WEEKS) < 1 / 52
        x = (x - 3.0 * hit + 3.0 / 52) / np.sqrt(1 + 9.0 / 52 * (1 - 1 / 52))
    a = p["autocorrelation"]
    if a:  # the yearly Sharpe ratio is held at its weekly value times sqrt(52)
        x = lfilter([1.0], [1.0, -a], x * np.sqrt(1 - a**2))
    s = p["sharpe"] + p["error"] * rng.standard_normal()
    x = x + s / np.sqrt(52)
    return x.mean() / x.std(ddof=1) * np.sqrt(WEEKS) >= 2.0


def chunk(job: tuple) -> tuple:
    which, key, tag, n, p = job
    rng = np.random.default_rng([SEED, *tag])
    if which == "105":
        src = hp.samples()
        return (which, key), [one105(p, rng, src) for _ in range(n)]
    return (which, key), [one100(p, rng) for _ in range(n)]


def simulate(pool: ProcessPoolExecutor, cases: dict) -> dict:
    """``cases``: (idea, key) -> (tag, how many, parameters)."""
    jobs = [
        (w, k, (int(w), *tag, i), CHUNK, p)
        for (w, k), (tag, n, p) in cases.items()
        for i in range(n // CHUNK)
    ]
    got: dict = {}
    for key, hits in pool.map(chunk, jobs):
        got.setdefault(key, []).extend(hits)
    return {k: np.array(v, float) for k, v in got.items()}


def cell(x: np.ndarray) -> dict:
    return {
        "pass": round(float(x.mean()), 5),
        "se": round(float(x.std() / np.sqrt(len(x))), 5),
        "histories": len(x),
    }


def main() -> None:
    t0 = time.time()
    out: dict = {
        "made": pd.Timestamp.now(tz="Asia/Singapore").isoformat(timespec="seconds"),
        "seed": SEED,
        "formula_idea100": float(norm.cdf(g174.V0 * np.sqrt(1231 / 252) - 2)),
        "base": {"105": BASE105, "100": BASE100},
        "ends": {"105": ENDS105, "100": ENDS100},
    }
    ideas = (("105", BASE105, ENDS105), ("100", BASE100, ENDS100))

    def save(**k) -> None:
        out.update(k)
        out["minutes"] = round((time.time() - t0) / 60, 1)
        OUT.write_text(json.dumps(out, indent=1) + "\n")
        print(out["minutes"], "min", list(k), flush=True)

    with ProcessPoolExecutor(WORKERS) as pool:
        cases = {}
        for w, b, ends in ideas:
            cases[w, "base"] = ((0,), ONE, b)
            for j, (k, vs) in enumerate(ends.items()):
                for i, v in enumerate(vs):
                    cases[w, f"{k}={v:g}"] = ((1, j, i), ONE, {**b, k: v})
        got = {k: cell(v) for k, v in simulate(pool, cases).items()}
        one = {w: {k: got[w, k] for (ww, k) in got if ww == w} for w, _, _ in ideas}
        b105 = one["105"]["base"]
        assert abs(b105["pass"] - 0.058) < 4 * np.hypot(b105["se"], 0.0043), b105
        save(one_at_a_time=one)

        cases, params = {}, {}
        for w, b, ends in ideas:
            worst, best = dict(b), dict(b)
            for k, vs in ends.items():
                tried = {
                    one[w]["base"]["pass"]: b[k],
                    **{one[w][f"{k}={v:g}"]["pass"]: v for v in vs},
                }
                worst[k], best[k] = tried[min(tried)], tried[max(tried)]
            for n, (name, p) in enumerate((("worst", worst), ("best", best))):
                cases[w, name], params[w, name] = ((2, n), ONE, p), p
        got = simulate(pool, cases)
        save(
            together={
                w: {
                    n: {"parameters": params[w, n], **cell(got[w, n])}
                    for n in ("worst", "best")
                }
                for w, _, _ in ideas
            }
        )

        zero = {
            "105": {
                "base": {},
                "block=1": {"block": 1.0},
                "block=12": {"block": 12.0},
                "down_share=0.25": {"down_share": 0.25},
                "from_pst=0": {"from_pst": 0.0},
            },
            "100": {
                "base": {},
                "tail=0.25": {"tail": 0.25},
                "clustering=0.7": {"clustering": 0.7},
                "autocorrelation=0.2": {"autocorrelation": 0.2},
                "jumps=1": {"jumps": 1.0},
                "all rough": {
                    "tail": 0.25,
                    "clustering": 0.7,
                    "autocorrelation": 0.2,
                    "jumps": 1.0,
                },
            },
        }
        null = {"105": {"shrink": 0.0}, "100": {"sharpe": 0.0}}
        cases = {
            (w, k): ((3, j), NULL, {**b, **null[w], **q})
            for w, b, _ in ideas
            for j, (k, q) in enumerate(zero[w].items())
        }
        got = simulate(pool, cases)
        save(nothing_pays={w: {k: cell(got[w, k]) for k in zero[w]} for w in zero})

        # everything uncertain: numbers evenly over the range, switches with chance one half
        rng = np.random.default_rng([SEED, 9])
        sets = {"105": [], "100": []}
        for _ in range(SETS):
            sets["105"].append(
                {
                    "shrink": rng.uniform(0.25, 1.0),
                    "error": float(rng.random() < 0.5),
                    "from_pst": rng.uniform(0, 1),
                    "block": float(rng.integers(1, 13)),
                    "down_share": rng.uniform(0.25, 0.45),
                    "spread": rng.uniform(0.75, 1.33),
                    "bad_2022": float(rng.random() < 0.5),
                }
            )
            sets["100"].append(
                {
                    "sharpe": rng.uniform(0.13, 0.37),
                    "error": 0.20 * float(rng.random() < 0.5),
                    "tail": rng.uniform(0, 0.25),
                    "clustering": rng.uniform(0, 0.7),
                    "autocorrelation": rng.uniform(0, 0.2),
                    "jumps": float(rng.random() < 0.5),
                }
            )
        cases = {
            (w, i): ((4, i), PER_SET, p) for w in sets for i, p in enumerate(sets[w])
        }
        got = simulate(pool, cases)
        done = {}
        for w in sets:
            p = np.array([got[w, i].mean() for i in range(SETS)])
            counting = float((p * (1 - p) / (PER_SET - 1)).mean())
            done[w] = {
                "sets": SETS,
                "histories_each": PER_SET,
                "share_of_sets_at_10pct_or_more": float((p >= 0.10).mean()),
                "mean": float(p.mean()),
                "p10_p50_p90": np.quantile(p, [0.1, 0.5, 0.9]).tolist(),
                "sd_after_counting_error": float(
                    np.sqrt(max(p.var(ddof=1) - counting, 0))
                ),
                "table": [{**q, "pass": float(v)} for q, v in zip(sets[w], p)],
            }
        save(all_uncertain=done)


if __name__ == "__main__":
    main()
