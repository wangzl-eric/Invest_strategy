# 2026-12-13: created by researcher etf-pairs-rv (lead goal G123). Diagnostic re-read of this study's recorded input
# numbers after the stale-Friday finding. No trial and no look: the P7-3 look is not run again, and checks.py stays as run.
"""Do the recorded input numbers move when a Friday close reaches Monday?

    PYTHONPATH=. python knowledge/studies/2026-12-03_eda_etf_daily_timing/reread_g123.py

``checks.build_context`` takes the trading sessions first and fills after (``fred.reindex(ret.index).ffill()``). FRED
dates are availability dates, a Friday close is dated Saturday, so that row was lost. This puts the same series on the
sessions with the loss removed and calls the same checks. Writes reread_g123.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import checks  # noqa: E402
from panels import CUTOFF, vix_bursts  # noqa: E402

from knowledge.shared.eda.data import load_fred  # noqa: E402

NAMES = (
    "vix_term_bursts",
    "drift_bar",
    "failure_post_2021",
)  # the checks that read FRED


def differs(a, b) -> dict:
    """Sessions on which two versions of one input disagree, and by how much where they do."""
    gap = (a - b).abs()
    on = gap > 1e-12
    return {
        "sessions": int(gap.notna().sum()),
        "differ": int(on.sum()),
        "share": round(float(on.sum() / gap.notna().sum()), 4),
        "median_gap_where_different": round(float(gap[on].median()), 4),
        "largest_gap": round(float(gap.max()), 4),
    }


def main() -> None:
    ctx = checks.build_context()
    days = ctx.ret.index
    raw = load_fred(["VIXCLS", "VXVCLS", "DTB3"], start="2005-01-01")
    fred = raw.reindex(days.union(raw.index)).ffill().reindex(days)
    fixed = SimpleNamespace(**{**vars(ctx), "fred": fred})

    recorded = {
        r["check"]: r for r in json.loads((HERE / "eda_results.json").read_text())
    }
    reread = {}
    for name in NAMES:
        as_run, corrected = getattr(checks, name)(ctx), getattr(checks, name)(fixed)
        assert json.loads(json.dumps(as_run.numbers)) == recorded[name]["numbers"], name
        reread[name] = {
            "recorded": as_run.numbers,
            "corrected": corrected.numbers,
            "status": [recorded[name]["status"], corrected.status],
        }

    old, new = ctx.fred.loc["2012":"2021"], fred.loc["2012":"2021"]
    out = {
        "what": "diagnostic re-read of recorded input numbers; not a trial, not a look; P7-3 was not run again",
        "checks": reread,
        "vix_bursts_above_30": {
            k: len(vix_bursts(f["VIXCLS"].loc["2003-01-01":CUTOFF], 30, 21))
            for k, f in {"recorded": ctx.fred, "corrected": fred}.items()
        },
        "size_model_inputs_in_the_look_years_2012_2021": {
            "log_vix": differs(np.log(old["VIXCLS"]), np.log(new["VIXCLS"])),
            "vix_ratio": differs(
                old["VIXCLS"] / old["VXVCLS"], new["VIXCLS"] / new["VXVCLS"]
            ),
            "cash_rate_bp_a_year": round(
                float((new["DTB3"] - old["DTB3"]).mean() * 100), 3
            ),
        },
    }
    (HERE / "reread_g123.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
