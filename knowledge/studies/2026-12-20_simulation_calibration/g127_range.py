# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177, part A). Committed before its first run.
"""G127's pass chance under every assumption of plan_a.md. Made-up markets only, no market data.

First it repeats prior.json with the frozen seed (2,000 histories: 0.123 documented, 0.1175 novel); a different number stops it.
Then: one assumption at a time, all together, 300 random sets, nothing pays, and nothing trends (``plan_a.md`` section 3).

Run: PYTHONPATH=. OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 python <this folder>/g127_range.py
"""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fastbook as F  # noqa: E402
import worlds as X  # noqa: E402

SEED, CHUNK, WORKERS = 20261220177, 100, 6
ONE, SETS, PER_SET, NULL = 4000, 300, 400, 10_000
COUNTS = (1, 29)
OUT = X.HERE / "results/g127_range.json"
KEEP = [f"pass_{t}_{n}" for n in COUNTS for t in ("documented", "novel")]
VALUES = ["sharpe", "alpha_t", "trend_sleeve", "max_drawdown", "volatility", "psr"]


def chunk(job: tuple) -> tuple:
    key, seed, first, n, p = job
    j = F.judge(F.run(*X.batch(seed, range(first, first + n), p)), COUNTS)
    return (
        key,
        first,
        np.column_stack([j[k] for k in KEEP]),
        np.column_stack([j[k] for k in VALUES]),
    )


def simulate(pool: ProcessPoolExecutor, cases: dict) -> dict:
    """``cases``: key -> (seed, first path, how many, parameters). Passes and values of each history, in path order."""
    jobs = [
        (k, seed, a, min(CHUNK, first + n - a), p)
        for k, (seed, first, n, p) in cases.items()
        for a in range(first, first + n, CHUNK)
    ]
    got: dict = {}
    for key, first, passed, values in pool.map(chunk, jobs, chunksize=1):
        got.setdefault(key, []).append((first, passed, values))
    return {
        k: tuple(
            np.concatenate([x[i] for x in sorted(v, key=lambda q: q[0])])
            for i in (1, 2)
        )  # fmt: skip
        for k, v in got.items()
    }


def line(passed: np.ndarray, values: np.ndarray, base: np.ndarray | None = None) -> dict:  # fmt: skip
    n, p = len(passed), passed.mean(0)
    q = F.DESIGN["judge"]
    out = {"histories": n}
    for i, k in enumerate(KEEP):
        out[k] = round(float(p[i]), 5)
        out[k + "_se"] = round(float(np.sqrt(p[i] * (1 - p[i]) / n)), 5)
        if base is not None:
            d = passed[:, i].astype(float) - base[:, i]
            out[k + "_change"] = round(float(d.mean()), 5)
            out[k + "_change_se"] = round(float(d.std(ddof=1) / np.sqrt(n)), 5)
    for i, k in enumerate(VALUES):
        out[k + "_mean"] = round(float(values[:, i].mean()), 4)
    out["ok_alpha"] = round(
        float((values[:, 1] >= q["spanning_alpha_min_tstat"]).mean()), 4
    )
    out["ok_drawdown"] = round(float((values[:, 3] >= q["max_drawdown"]).mean()), 4)
    out["ok_sharpe"] = round(
        float((values[:, 0] >= q["standalone_sharpe_min"]).mean()), 4
    )
    return out


def main() -> None:
    t0 = time.time()
    b, novel = X.BASE, KEEP.index("pass_novel_1")
    out: dict = {"made": pd.Timestamp.now(tz="Asia/Singapore").isoformat(timespec="seconds"), "seed": SEED, "base": b, "range": X.RANGE}  # fmt: skip

    def save(**k) -> None:
        out.update(k)
        out["minutes"] = round((time.time() - t0) / 60, 1)
        OUT.write_text(json.dumps(out, indent=1) + "\n")
        print(out["minutes"], "min", list(k), flush=True)

    with ProcessPoolExecutor(WORKERS) as pool:
        # 0. the recorded number, again
        got = simulate(pool, {"recorded": (X.C.SEED, 0, 2000, b)})["recorded"]
        again = dict(zip(KEEP, got[0].mean(0).round(5).tolist()))
        assert (
            again["pass_documented_1"] == 0.123 and again["pass_novel_1"] == 0.1175
        ), again
        save(recorded_again=again)

        # 1. one at a time, same random numbers as the base
        cases = {"base": b}
        for k, (lo, hi) in X.RANGE.items():
            cases.update({f"{k}={v:g}": {**b, k: v} for v in (lo, hi) if v != b[k]})
        for d in (1.0 / 0.75, 1.15):
            cases[f"drift={d:.3f}"] = {**b, "drift": d}
        one = simulate(pool, {k: (SEED, 0, ONE, p) for k, p in cases.items()})
        base = one["base"][0]
        rows = {k: line(*v, base=base) for k, v in one.items()}
        save(one_at_a_time=rows)

        # 1b. drift that makes the trend sleeve earn three quarters of its full-size Sharpe
        full = rows["share=1"]["trend_sleeve_mean"]
        xs = sorted((cases[k]["drift"], rows[k]["trend_sleeve_mean"]) for k in rows if k == "base" or k.startswith("drift"))  # fmt: skip
        d = float(np.interp(0.75 * full, [y for _, y in xs], [x for x, _ in xs]))
        matched = simulate(pool, {"m": (SEED, 0, ONE, {**b, "drift": d})})["m"]
        save(trend_matched={"drift": d, "trend_sharpe_full": full, "trend_sharpe_wanted": 0.75 * full, **line(*matched, base=base)})  # fmt: skip

        # 2. together: each assumption at the end that lowered, then at the end that raised, the novel chance
        worst, best = dict(b), dict(b)
        for k in X.RANGE:
            ends = {0.0: b[k]}
            for v in X.RANGE[k]:
                if v != b[k]:
                    ends[rows[f"{k}={v:g}"]["pass_novel_1_change"]] = v
            worst[k], best[k] = ends[min(ends)], ends[max(ends)]
        both = simulate(
            pool, {"worst": (SEED, 0, ONE, worst), "best": (SEED, 0, ONE, best)}
        )
        save(together={k: {"parameters": p, **line(*both[k], base=base)} for k, p in (("worst", worst), ("best", best))})  # fmt: skip

        # 3. nothing pays, and premia without any trend
        rough = {"base": {}, "tail=4": {"tail": 4.0}, "clustering=0.5": {"clustering": 0.5}, "crisis=0.1": {"crisis": 0.10}, "crash=0.3": {"crash": 0.3}}  # fmt: skip
        rough["all rough"] = {k: v for q in rough.values() for k, v in q.items()}
        for name, change in (
            ("nothing_pays", {"share": 0.0}),
            ("nothing_trends", {"drift": 0.0}),
        ):
            res = simulate(pool, {k: (SEED, 0, NULL, {**b, **change, **q}) for k, q in rough.items()})  # fmt: skip
            save(**{name: {k: line(*v) for k, v in res.items()}})

        # 4. all uncertain at once
        rng = np.random.default_rng([SEED, 9])
        sets = []
        for _ in range(SETS):
            p = {k: float(rng.uniform(lo, hi)) for k, (lo, hi) in X.RANGE.items()}
            p["regime"] = float(p["regime"] < 0.5)
            sets.append(p)
        res = simulate(pool, {i: (SEED, 100_000 + 1000 * i, PER_SET, p) for i, p in enumerate(sets)})  # fmt: skip
        table = [{**sets[i], **{k: float(v) for k, v in zip(KEEP, res[i][0].mean(0))}, "trend_sleeve": float(res[i][1][:, 2].mean())} for i in range(SETS)]  # fmt: skip
        p = np.array([r["pass_novel_1"] for r in table])
        counting = float((p * (1 - p) / (PER_SET - 1)).mean())
        save(
            all_uncertain={
                "sets": SETS,
                "histories_each": PER_SET,
                "share_of_sets_at_10pct_or_more": float((p >= 0.10).mean()),
                "mean": float(p.mean()),
                "p10_p50_p90": np.quantile(p, [0.1, 0.5, 0.9]).tolist(),
                "sd_over_sets": float(p.std(ddof=1)),
                "sd_after_counting_error": float(
                    np.sqrt(max(p.var(ddof=1) - counting, 0))
                ),
                "documented_mean": float(
                    np.mean([r["pass_documented_1"] for r in table])
                ),
                "table": table,
            }
        )
    assert base[:, novel].mean() > 0


if __name__ == "__main__":
    main()
