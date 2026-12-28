"""The numbers under screen rule set 3 and the review's equal-weight book before rule
sets 4 and 5 existed (G300, not a test module).

``payload()`` runs ``evaluate`` and the DX93 raw-Sharpe line on the synthetic market of
``signal_fixtures`` for a time-series and a cross-sectional spec under rule set 3, and the
equal-weight comparison book on a price panel with a late-listed fund.
``tests/unit/data/g300_rule_set_3_golden.json`` holds what the code gave before G300
(main at 5f0cb493); ``test_g300_rule_sets.py`` checks the code still gives it. Sets 1 and
2 are pinned the same way by ``up29_golden.py``.

Regenerate only to pin a deliberate change, never to make a failing pin pass:
``PYTHONPATH=. python -m tests.unit.g300_golden``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

import numpy as np
import pandas as pd

from alpha_research.factory.config import ScreenRules
from alpha_research.review.engine import equal_weight_baseline
from alpha_research.signals.evaluate import evaluate
from alpha_research.signals.paper_table import screen_raw_sharpe
from tests.unit.signal_fixtures import market
from tests.unit.up29_golden import _frame_summary, spec

GOLDEN = Path(__file__).parent / "data" / "g300_rule_set_3_golden.json"

#: rule set 3 as factory_config.yaml defines it (owner, DX95)
SET_3 = ScreenRules(
    version=3,
    time_series_baseline_rule="spanning_joint",
    time_series_spanning_min_tstat=1.645,
    ic_tstat_method="newey_west_andrews",
    nonoverlap_tstat_min=1.282,
    no_trade_band=0.25,
    cost_model="etf_measured",
    cost_floor_bps=2.0,
    cost_missing_bps=5.0,
    cost_stress_multiple=2.0,
)


def late_listing_prices(n: int = 1000, listed: int = 520) -> pd.DataFrame:
    """Two funds over ``n`` sessions; ``BBB`` has no price before session ``listed``."""
    rng = np.random.default_rng(11)
    idx = pd.bdate_range("2010-01-04", periods=n)
    px = pd.DataFrame(
        100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, (n, 2)), axis=0)),
        idx,
        ["AAA", "BBB"],
    )
    px.iloc[:listed, 1] = np.nan
    return px


def payload() -> Dict[str, Any]:
    b = market(n=900, edge=0.2, seed=3)
    scores = b.curve("carry")
    out: Dict[str, Any] = {}
    for scope in ("time_series", "cross_sectional"):
        m = spec(scope, 3)
        frames: Dict[str, Any] = {}
        res = evaluate(m, b, scores, capture=frames.__setitem__, rules=SET_3)
        raw = screen_raw_sharpe(
            m,
            scores,
            frames,
            research_clock=b.research_clock,
            cost_bps=res["cost_bps_one_way"],
            ext=b,
            rules=SET_3,
        )
        out[f"{scope}|3"] = {
            "battery": json.loads(json.dumps(res, default=str)),
            "frames": {k: _frame_summary(v) for k, v in sorted(frames.items())},
            "raw_sharpe": json.loads(json.dumps(raw, default=str)),
        }
    ew = equal_weight_baseline(late_listing_prices())
    out["equal_weight_book"] = {
        "first_day": str(ew.daily_returns.index[0].date()),
        "daily": _frame_summary(ew.daily_returns),
        "weights": _frame_summary(ew.weights),
        "metrics": json.loads(json.dumps(ew.metrics, default=float)),
    }
    return out


if __name__ == "__main__":
    GOLDEN.write_text(json.dumps(payload(), indent=1, sort_keys=True) + "\n")
    print(GOLDEN)
