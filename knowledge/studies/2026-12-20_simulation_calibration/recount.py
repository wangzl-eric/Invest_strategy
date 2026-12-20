# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177, after the independent check in PR 361).
"""How much can "2 of 23 windows after publication" carry? Written after the result was known: a recount, not a new test.

The same 23 windows of Ken French's five factors (all to 2021-12-31, read before in part B), t >= 2 on weekly, daily and monthly returns, and
the exact (Clopper-Pearson) 90% range of a count. The range treats the windows as independent, so the honest one is wider.
Run: PYTHONPATH=. python knowledge/studies/2026-12-20_simulation_calibration/recount.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import beta, binom

sys.path.insert(0, str(Path(__file__).resolve().parent))
import calibration as C  # noqa: E402

TABLE = {"SMB": "ff3_daily", "HML": "ff3_daily", "Mom": "mom_daily", "RMW": "ff5_daily", "CMA": "ff5_daily"}  # fmt: skip


def exact(k: int, n: int) -> list:
    return [
        float(beta.ppf(0.05, k, n - k + 1)) if k else 0.0,
        float(beta.ppf(0.95, k + 1, n - k)) if k < n else 1.0,
    ]


def main() -> None:
    rows = json.loads((C.HERE / "results/calibration.json").read_text())["5 years"][
        "table"
    ]
    after = [r for r in rows if r["first"] >= C.PUBLISHED.get(r["stream"], 9999)]
    hits: dict = {"weekly": [], "daily": [], "monthly": []}
    for r in after:
        from measure import LAKE

        path = f"{LAKE}/ken_french/factors/us/native/table={TABLE[r['stream']]}/part-000.parquet"
        f = pd.read_parquet(
            path,
            columns=["date", "series", "value"],
            filters=[
                ("series", "==", r["stream"]),
                ("date", ">=", pd.Timestamp(f"{r['first']}-01-01")),
                ("date", "<=", pd.Timestamp(f"{r['first'] + 4}-12-31")),
            ],
        )
        assert set(f["series"]) == {r["stream"]} and f["date"].max() <= C.STOP
        x = f.set_index("date")["value"].sort_index()
        month = np.expm1(np.log1p(x).groupby(x.index.to_period("M")).sum())
        for k, v in (("weekly", C.X.B.compound_week(x)), ("daily", x), ("monthly", month)):  # fmt: skip
            if v.mean() / v.std(ddof=1) * np.sqrt(len(v)) >= 2:
                hits[k].append(f"{r['stream']} {r['first']}")
    n = len(after)
    assert len(hits["weekly"]) == sum(r["passed_A"] for r in after)
    out = {
        "made": pd.Timestamp.now(tz="Asia/Singapore").isoformat(timespec="seconds"),
        "windows": n,
        "streams": sorted({r["stream"] for r in after}),
        "passed": {
            k: {"count": len(v), "which": v, "exact_90": exact(len(v), n)}
            for k, v in hits.items()
        },
        "chance_of_2_or_fewer_if_truth_is_10pct": float(binom.cdf(2, n, 0.10)),
    }
    (C.HERE / "results/recount.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
