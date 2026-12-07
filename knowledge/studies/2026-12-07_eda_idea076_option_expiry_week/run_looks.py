"""IDEA-076 EDA: the three declared P7 looks (eda_plan.md §4), each run once through run_look.

2026-12-07: written by Claude (researcher event-flows, plan G72). Each look is a signal-ledger row
(verdict EDA_LOOK, family flow_positioning) and a record in p7_looks.json; run_look cuts the score
and the returns at the train end 2021-12-31 (DX52) and refuses a repeat.

Usage (from the repo root): python knowledge/studies/2026-12-07_eda_idea076_option_expiry_week/run_looks.py P7-1
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("idea076_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)

from knowledge.shared.eda.predictive import Look, declared_looks, run_look  # noqa: E402

CARD, FAMILY, TIER = "IDEA-076", "flow_positioning", "novel"


def main(look_id: str) -> int:
    question = declared_looks(HERE / "eda_plan.md")[look_id]
    look = Look(
        CARD,
        look_id,
        FAMILY,
        TIER,
        1,
        question,
        scope="time_series",
        pooling="pooled_within",
    )
    ctx = checks.build_context()
    if look_id not in ("P7-1", "P7-2", "P7-3"):
        raise SystemExit(f"unknown look {look_id}")
    score, returns = checks.p7_inputs(ctx, look_id)
    out = run_look(look, score, returns, plan_path=HERE / "eda_plan.md")
    print(
        json.dumps(
            {
                k: out.get(k)
                for k in (
                    "look_id",
                    "slope",
                    "t",
                    "p_value",
                    "ic_mean",
                    "n",
                    "n_dates",
                    "n_etfs",
                    "bh_adjusted_p",
                    "ledger_id",
                    "research_clock",
                )
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
