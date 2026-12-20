# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177). Planned in plan_b.md section 5, except where marked.
"""The three pass chances read again with the shrink and spread measured on past windows. A translation, not a new prior.

* G127: each history draws its own Sharpe ratio for stocks, the Treasury, the basket and the trend, ``shrink x documented + spread x normal``.
  The trend's drift is set so that the sleeve earns the drawn number on average (map from g127_range.json).
* IDEA-100: the same in closed form. IDEA-105: G171's simulator, the spread turned into an error of its mean.
* Post hoc: the calibration gap of our forecasts on the windows after publication only.

Run: PYTHONPATH=.:<this folder> OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 python <this folder>/translate.py
"""

from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor

import calibration as K
import fastbook as F
import g127_range as R
import hedges_range as H
import numpy as np
import pandas as pd
from scipy.stats import norm

X, OUT, N = R.X, R.X.HERE / "results/translate.json", 4000


def chunk(job: tuple) -> tuple:
    """Histories ``first`` to ``first + 100`` with premiums drawn one by one."""
    key, first, lam, tau, full, grid = job
    made = []
    for i in range(first, first + R.CHUNK):
        u = np.random.default_rng([R.SEED, i, 2]).standard_normal(4)
        stocks, bond, basket, trend = (
            lam * full[k] + tau * u[j]
            for j, k in enumerate(("stocks", "treasury", "basket", "trend"))
        )
        p = {
            **X.BASE,
            "share": 1.0,
            "stocks_prem": stocks / full["stocks"],
            "treasury_prem": bond / full["treasury"],
            "basket_prem": basket / full["basket"],
            "drift": float(np.interp(trend, grid[0], grid[1])),
        }
        made.append(X.history(R.SEED, i, p))
    j = F.judge(
        F.run(np.stack([a for a, _ in made]), np.stack([m for _, m in made])), R.COUNTS
    )
    return key, np.column_stack([j[k] for k in R.KEEP])


def main() -> None:
    one = json.loads(R.OUT.read_text())["one_at_a_time"]
    cal = json.loads((X.HERE / "results/calibration.json").read_text())["5 years"]
    after, pooled, late = (
        cal["splits"]["after publication"],
        cal["pooled"],
        cal["splits"]["from 1992"],
    )
    readings = {
        "as recorded: 0.75, no spread": (0.75, 0.0),
        "0.5, no spread": (0.5, 0.0),
        "after publication": (after["lambda"], after["tau"]),
        "all streams from 1992": (late["lambda"], late["tau"]),
        "all 81 windows": (pooled["lambda"], pooled["tau"]),
    }
    # drift times share against the trend sleeve's average Sharpe ratio; below zero the drift stays at zero
    points = [(0.0, 0.0)] + sorted(
        (one[k]["trend_sleeve_mean"], 0.75 * d)
        for k, d in (
            ("drift=0.75", 0.75),
            ("base", 1.0),
            ("drift=1.150", 1.15),
            ("drift=1.25", 1.25),
            ("drift=1.333", 4 / 3),
        )
    )
    points.append((points[-1][0] * 2, points[-1][1] * 2))
    grid = (np.array([a for a, _ in points]), np.array([b for _, b in points]))
    sl = F.run(*X.batch(R.SEED, range(200), {**X.BASE, "share": 0.0}))["sleeves"][
        :, :, 2
    ]
    vol = float(sl.std(1, ddof=1).mean() * np.sqrt(F.W))
    full = {
        **X.C.PREMIUM,
        "basket": X.C.BASKET_RETURN / vol,
        "trend": one["share=1"]["trend_sleeve_mean"],
    }
    out = {
        "made": pd.Timestamp.now(tz="Asia/Singapore").isoformat(timespec="seconds"),
        "documented_sharpe": full,
        "readings": {},
    }
    jobs = [
        (k, a, lam, tau, full, grid)
        for k, (lam, tau) in readings.items()
        for a in range(0, N, R.CHUNK)
    ]
    got: dict = {}
    with ProcessPoolExecutor(R.WORKERS) as pool:
        for k, passed in pool.map(chunk, jobs):
            got.setdefault(k, []).append(passed)
    years, src = 1231 / 252, H.hp.samples()
    # IDEA-105's mean in down months as a yearly Sharpe ratio: mean / spread of a down month x root of down months a year
    sd = float(np.mean([d[b].std(ddof=1) for b, d in src.values()]))
    share = float(np.mean([b.mean() for b, _ in src.values()]))
    s105 = H.hp.EDA_MEAN / sd * np.sqrt(12 * share)
    out["idea105_sharpe_of_the_eda"] = s105
    for n, (k, (lam, tau)) in enumerate(readings.items()):
        p = np.concatenate(got[k]).mean(0)
        rng = np.random.default_rng([R.SEED, 5, n])
        q = {**H.BASE105, "shrink": lam, "error": tau / s105 * H.hp.EDA_MEAN / H.hp.SE}
        hit = np.mean([H.one105(q, rng, src) for _ in range(N)])
        ideal = {
            name: float(
                norm.cdf((lam * s * np.sqrt(years) - 2) / np.sqrt(1 + tau**2 * years))
            )
            for name, s in (
                ("V0 net of fees, 0.187", 0.18747),
                ("long history, 0.37", 0.37),
            )
        }
        out["readings"][k] = {
            "lambda": lam,
            "tau": tau,
            "G127 documented": float(p[0]),
            "G127 novel": float(p[1]),
            "G127 novel, count 29": float(p[3]),
            "IDEA-105": float(hit),
            "IDEA-100": ideal,
        }

    # post hoc: are our forecasts right on the windows after publication?
    rng = np.random.default_rng([K.SEED, 5])
    ws = [w for w in K.cut(K.streams(), 5, rng) if w.name not in K.POOLED_OUT]
    ws = [w for w in ws if w.name in K.PUBLISHED and w.first >= K.PUBLISHED[w.name]]
    hit = np.array([w.passed["A"] for w in ws], float)
    gaps = {}
    for name, (lam, tau) in {
        "0.5": (0.5, 0.0),
        "0.75": (0.75, 0.0),
        "1": (1.0, 0.0),
        "fitted": (after["lambda"], after["tau"]),
    }.items():
        p = np.array([w.chance(lam, tau)["A"] for w in ws])
        g = K.resample(ws, lambda i: (hit[i] - p[i]).mean(), rng)
        gaps[name] = {
            "windows": len(ws),
            "said": float(p.mean()),
            "passed": float(hit.mean()),
            "expected_passes": float(p.sum()),
            "passes": int(hit.sum()),
            "gap_90": np.quantile(g, [0.05, 0.95]).tolist(),
        }
    out["after_publication_post_hoc"] = gaps
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    with open(X.HERE / "sandbox_log.jsonl", "a") as f:
        f.write(
            json.dumps(
                {
                    "when": out["made"],
                    "event": "translate.py: part B's windows read again for the after-publication split (post hoc)",
                    "data_to": "2021-12-31",
                    "trial": False,
                }
            )
            + "\n"
        )
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
