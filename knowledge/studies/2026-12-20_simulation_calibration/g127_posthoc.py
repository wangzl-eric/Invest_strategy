# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177, part A). POST HOC, after g127_range.py's first stages.
"""Why does clustered volatility raise G127's chance? Made-up markets only.

In ``g127_range.py`` drifts and premia are fixed in return while volatility moves, so a book that sizes by volatility earns more per unit of
risk in calm weeks. Here they move with volatility instead (``follow``), at the planned end (0.5) and at the size measured in 1993-2021 (0.2).
Then the 300 random sets once more with ``follow`` on and, third, with clustering held to the measured 0 to 0.2. Same sets, same seeds.

Run: PYTHONPATH=. OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 python <this folder>/g127_posthoc.py
"""

from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor

import g127_range as R
import numpy as np
import pandas as pd

OUT = R.X.HERE / "results/g127_posthoc.json"


def summary(res: dict, sets: list) -> dict:
    p = np.array(
        [res[i][0][:, R.KEEP.index("pass_novel_1")].mean() for i in range(len(sets))]
    )
    counting = float((p * (1 - p) / (R.PER_SET - 1)).mean())
    return {
        "share_of_sets_at_10pct_or_more": float((p >= 0.10).mean()),
        "mean": float(p.mean()),
        "p10_p50_p90": np.quantile(p, [0.1, 0.5, 0.9]).tolist(),
        "sd_after_counting_error": float(np.sqrt(max(p.var(ddof=1) - counting, 0))),
        "chances": p.tolist(),
    }


def main() -> None:
    first = json.loads(R.OUT.read_text())
    table = first["all_uncertain"]["table"]
    sets = [{k: r[k] for k in R.X.RANGE} for r in table]
    b = R.X.BASE
    cases = {
        "base": b,
        "clustering=0.2": {**b, "clustering": 0.2},
        "clustering=0.2 follow": {**b, "clustering": 0.2, "follow": 1.0},
        "clustering=0.5 follow": {**b, "clustering": 0.5, "follow": 1.0},
        "crisis=0.1 follow": {**b, "crisis": 0.1, "follow": 1.0},
    }
    out = {
        "made": pd.Timestamp.now(tz="Asia/Singapore").isoformat(timespec="seconds"),
        "post_hoc": True,
    }
    with ProcessPoolExecutor(R.WORKERS) as pool:
        got = R.simulate(pool, {k: (R.SEED, 0, R.ONE, p) for k, p in cases.items()})
        base = got["base"][0]
        assert (
            abs(base.mean(0)[1] - first["one_at_a_time"]["base"]["pass_novel_1"]) < 1e-5
        )
        out["one_at_a_time"] = {k: R.line(*v, base=base) for k, v in got.items()}
        for name, change in (
            ("sets_follow", lambda p: {**p, "follow": 1.0}),
            (
                "sets_follow_measured_clustering",
                lambda p: {**p, "follow": 1.0, "clustering": 0.4 * p["clustering"]},
            ),
        ):
            res = R.simulate(
                pool,
                {
                    i: (R.SEED, 100_000 + 1000 * i, R.PER_SET, change(p))
                    for i, p in enumerate(sets)
                },
            )
            out[name] = summary(res, sets)
            OUT.write_text(json.dumps(out, indent=1) + "\n")
    print(
        json.dumps(
            {
                k: (
                    {a: b for a, b in v.items() if a != "chances"}
                    if isinstance(v, dict)
                    else v
                )
                for k, v in out.items()
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
