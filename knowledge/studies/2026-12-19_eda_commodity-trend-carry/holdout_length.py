# 2026-12-19: researcher session spare-4 (G171). ADDED AFTER holdout_power.py's first result: how long a sample would the
# rule need? Same prior, level and shape; holdout_power.json is not touched. No price is read, only the saved EDA months.
"""Months against power for IDEA-105's rule, at the prior of holdout_plan.md section 5 (both legs, one year left out)."""

from __future__ import annotations

import json
from pathlib import Path

import holdout_power as hp
import numpy as np


def main() -> None:
    level = json.loads((hp.HERE / "holdout_power.json").read_text())["raw_level"]
    src, rng = hp.samples(), np.random.default_rng(hp.SEED + 1)
    out = {"raw_level": level, "prior_mean_down": hp.PRIOR, "sims": hp.SIMS}
    for n in (57, 83, 120, 180, 240, 360):
        point = hp.simulate(src, n, hp.PRIOR, rng, level)
        avg = hp.simulate(src, n, hp.PRIOR, rng, level, se=hp.SE)
        out[str(n)] = {
            "years": round(n / 12, 1),
            "point": point["rule"],
            "averaged": avg["rule"],
            "recorded_by_the_rule": min(point["rule"], avg["rule"]),
            "down_months": point["down_months"],
        }
        print(n, out[str(n)], flush=True)
    Path(hp.HERE / "holdout_length.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
