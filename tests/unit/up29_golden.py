"""The battery's numbers under screen rule sets 1 and 2 on a fixture (UP-29, not a test module).

``payload()`` runs ``evaluate`` and the DX93 raw-Sharpe line on the synthetic market of
``signal_fixtures`` for a time-series and a cross-sectional spec under rule set 1 and the
owner's rule set 2. ``tests/unit/data/up29_rule_sets_1_2_golden.json`` holds what the code
gave before rule set 3 was added (main at 7b8f6bb); ``test_up29_rule_set_3.py`` checks the
code still gives it, key for key and number for number.

Regenerate only to pin a deliberate change, never to make a failing pin pass:
``PYTHONPATH=. python -m tests.unit.up29_golden``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

import numpy as np
import pandas as pd

from alpha_research.factory.config import SCREEN_RULES_V1, ScreenRules
from alpha_research.signals.evaluate import evaluate
from alpha_research.signals.paper_table import screen_raw_sharpe
from alpha_research.signals.spec import SignalManifest
from tests.unit.signal_fixtures import TICKERS, market

GOLDEN = Path(__file__).parent / "data" / "up29_rule_sets_1_2_golden.json"

#: rule set 2 as factory_config.yaml defines it (owner, DX51)
SET_2 = ScreenRules(
    version=2,
    time_series_baseline_rule="spanning_joint",
    time_series_spanning_min_tstat=1.645,
    ic_tstat_method="newey_west_andrews",
    nonoverlap_tstat_min=1.282,
)


def spec(scope: str, gate_rules: int) -> SignalManifest:
    return SignalManifest.model_validate(
        {
            "signal_id": f"golden_{scope}",
            "family": "test_family",
            "scope": scope,
            "primary_horizon": 21,
            "rebalance_days": 5,
            "signal_fn": "tests.unit.signal_fixtures:planted_signal",
            "inputs": [{"kind": "etf_bars", "ids": TICKERS}],
            "target_universe": TICKERS,
            "gate_rules": gate_rules,
        }
    )


def _frame_summary(v: Any) -> Any:
    if isinstance(v, pd.Series):
        v = v.to_frame()
    if not isinstance(v, pd.DataFrame):
        return None
    x = v.select_dtypes("number")
    return {
        "shape": list(v.shape),
        "sum": {str(c): float(np.nansum(x[c].to_numpy())) for c in x.columns[:8]},
        "abs_sum": float(np.nansum(np.abs(x.to_numpy()))),
    }


def payload() -> Dict[str, Any]:
    b = market(n=900, edge=0.2, seed=3)
    scores = b.curve("carry")
    out: Dict[str, Any] = {}
    for scope in ("time_series", "cross_sectional"):
        for version, rules in ((1, SCREEN_RULES_V1), (2, SET_2)):
            m = spec(scope, version)
            frames: Dict[str, Any] = {}
            res = evaluate(m, b, scores, capture=frames.__setitem__, rules=rules)
            raw = screen_raw_sharpe(
                m,
                scores,
                frames,
                research_clock=b.research_clock,
                cost_bps=res["cost_bps_one_way"],
                ext=b,
            )
            out[f"{scope}|{version}"] = {
                "battery": json.loads(json.dumps(res, default=str)),
                "frames": {k: _frame_summary(v) for k, v in sorted(frames.items())},
                "raw_sharpe": json.loads(json.dumps(raw, default=str)),
            }
    return out


if __name__ == "__main__":
    GOLDEN.write_text(json.dumps(payload(), indent=1, sort_keys=True) + "\n")
    print(GOLDEN)
