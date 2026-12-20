# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177, part A).
"""Is the fast copy the same as the frozen code? Histories from every kind of world, one by one through both.

1. ``worlds.history`` at base values against ``chances.world``, same seed.
2. ``fastbook`` against ``book.py``: weekly returns, every check, every verdict.

Run: PYTHONPATH=. python knowledge/studies/2026-12-20_simulation_calibration/parity.py   (stops with an error on any gap)
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fastbook as F  # noqa: E402
import worlds as X  # noqa: E402

SEED, EACH = X.C.SEED, 6


def cases() -> dict:
    low = {f"{k} low": {**X.BASE, k: v[0]} for k, v in X.RANGE.items()}
    high = {f"{k} high": {**X.BASE, k: v[1]} for k, v in X.RANGE.items()}
    every = {"every low": {k: v[0] for k, v in X.RANGE.items()}, "every high": {k: v[1] for k, v in X.RANGE.items()}}  # fmt: skip
    return {"base": X.BASE, "nothing pays": {**X.BASE, "share": 0.0}, **low, **high, **every}  # fmt: skip


def main() -> None:
    gap = 0.0
    for share, without in ((0.75, ""), (0.0, ""), (1.0, "treasury")):
        p = {**X.BASE, "share": share, "treasury_prem": float(without != "treasury")}
        for i in range(20):
            w = X.C.world(np.random.default_rng([SEED, i]), share, without)
            a, m = X.history(SEED, i, p)
            assert (np.isfinite(m) == w.markets.notna().to_numpy()).all()
            gap = max(gap, np.abs(a - w.assets.to_numpy()).max(), np.nanmax(np.abs(m - w.markets.to_numpy())))  # fmt: skip
    assert gap < 1e-15, gap
    design, worst, compared, verdicts = F.DESIGN, {}, 0, 0
    fast = slow = 0.0
    for name, p in cases().items():
        a, m = X.batch(SEED, range(EACH), p)
        t = time.time()
        r = F.run(a, m)
        j = F.judge(r, (1, 29))
        fast += time.time() - t
        for i in range(EACH):
            t = time.time()
            b = X.B.run_book(X.weekly(a[i], m[i]), design)
            nets = {k: h.net for k, h in b["book"].items()}
            pairs = {"net1": nets[1.0], "net2": nets[2.0], "net3": nets[3.0], "mix": b["equal_weight"].net, "stocks": b["stocks"]}  # fmt: skip
            for k, y in pairs.items():
                worst[k] = max(
                    worst.get(k, 0.0), float(np.abs(r[k][i] - y.to_numpy()).max())
                )
            for tier in ("documented", "novel"):
                for n in (1, 29):
                    o = X.B.judge(nets, b["stocks"], b["equal_weight"].net, n_trials=n, tier=tier, rules=design["judge"])  # fmt: skip
                    assert (o["verdict"] == "PASS") == bool(j[f"pass_{tier}_{n}"][i]), (
                        name,
                        i,
                        tier,
                        n,
                    )
                    verdicts += 1
                    c = {k: v["value"] for k, v in o["checks"].items()}
                    for mine, theirs in (("psr", "psr"), (f"dsr_{n}", "dsr"), ("sharpe", "sharpe"), ("alpha_t", "alpha_t"), ("max_drawdown", "max_drawdown"), ("sharpe_2x", "sharpe_at_2x_cost"), ("sharpe_3x", "sharpe_at_3x_cost")):  # fmt: skip
                        worst[theirs] = max(
                            worst.get(theirs, 0.0), abs(float(j[mine][i]) - c[theirs])
                        )
            slow += time.time() - t
            compared += 1
    out = {"worlds": len(cases()), "histories": compared, "verdicts": verdicts, "largest_gap_world": gap, "largest_gap": worst, "seconds_frozen": round(slow, 1), "seconds_fast": round(fast, 1)}  # fmt: skip
    print(json.dumps(out, indent=1))
    assert max(worst[k] for k in ("net1", "net2", "net3", "mix", "stocks")) < 1e-9
    assert max(worst.values()) < 1e-6
    (X.HERE / "results/parity.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
