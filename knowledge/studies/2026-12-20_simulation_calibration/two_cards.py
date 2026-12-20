# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177, after the re-check in PR 361, point N1).
"""What the formula-only rule reads on IDEA-075 and IDEA-105, with and without the after-cost check.

Committed files only: IDEA-075's saved look and EDA results, its spec's measured costs, and results/closed_form.json.
Nothing is simulated and no return is read. Written after both cards' old numbers were known.

IDEA-075, in daily standard deviations: the effect written before the look is 0.04. The standard error is the real look's own
(slope over t). Where 0.069 comes from: p7_looks.json, look P7-1, `slope` 0.000347. The score is 1 or 0, so that slope is how much
more an ETF returned on an announcement session than on its other sessions, each return first scaled to 8% a year. One day at 8%
a year is 0.00504, and 0.000347 / 0.00504 = 0.069 of a day's volatility. The 0.04 is the same quantity in the same unit: the EDA's
power check adds 0.04 * 0.00504 to the same scaled returns on the same sessions (checks.py, `_power_t`) and reads the same slope.
`ic_mean` 0.0217 in that file is another measure, a rank correlation, so 0.04 must not be set against it. After costs the effect is 0.04 * (1 - cost / break-even): the EDA's break-even is the cost a side that eats
the whole 0.04. Passing both checks needs the after-cost mean to be significant, which is the harder of the two.

Run: PYTHONPATH=. python <this folder>/two_cards.py
"""

from __future__ import annotations

import json
from pathlib import Path

from scipy.stats import norm

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EDA = HERE.parent / "2026-12-07_eda_idea075_macro_announcement_days"
SPEC = ROOT / "alpha_research/research/signals/macro_announcement_ts_idea075_set3"
DAY = 0.08 / 252**0.5  # the look's returns are scaled to 8% a year


def main() -> None:
    look = json.loads((EDA / "p7_looks.json").read_text())[0]
    power = json.loads((SPEC / "power_check.json").read_text())
    eda = json.loads((EDA / "eda_results.json").read_text())
    text = json.dumps(eda)
    assert (
        '"breakeven_bp_median": 2.41' in text and power["prior_delta"]["spec"] == 0.04
    )
    effect, break_even, cost = 0.04, 2.41, power["measured_cost"]["median_bps"]
    seen = look["slope"] / DAY
    se = seen / look["t"]
    net = effect * (1 - cost / break_even)
    z = norm.isf(0.05)
    old = json.loads((HERE / "results/closed_form.json").read_text())["idea105_chance"]
    out = {
        "idea075": {
            "old": 0.0,
            "effect": effect,
            "look": "P7-1, p7_looks.json",
            "slope_as_saved": look["slope"],
            "one_day_at_8pct_a_year": DAY,
            "seen_in_the_look": seen,
            "ic_mean_as_saved_not_comparable": look["ic_mean"],
            "t_of_the_look": look["t"],
            "standard_error": se,
            "break_even_bp": break_even,
            "cost_bp": cost,
            "effect_after_costs": net,
            "significance_only": float(norm.cdf(effect / se - z)),
            "significance_only_at_t_2": float(norm.cdf(effect / se - 2)),
            "significance_after_costs": float(norm.cdf(net / se - z)),
        },
        "idea105": {
            "old": old["recorded"],
            "after_costs_already": old["formula_one_leg"],
        },
    }
    (HERE / "results/two_cards.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
