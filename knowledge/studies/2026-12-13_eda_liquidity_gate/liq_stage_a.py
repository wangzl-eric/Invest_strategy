# 2026-12-13: written by researcher etf-pairs-rv (goal G131): stage A of the ML process (DX80) for the tree model.
"""Numbers of ``eda_ml.md`` → ``data/checks_ml.json``. Inputs and labels are described apart and never paired.

    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_liquidity_gate/liq_stage_a.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import checks as ck  # noqa: E402
import liq_model as lm  # noqa: E402
import liq_rules as sq  # noqa: E402


def r(v, n=3):
    return None if v is None or not np.isfinite(float(v)) else round(float(v), n)


def labels(data: dict) -> dict:
    """A1 and A2: how many squeezes, days and independent ten-session windows."""
    y, days, block = data["y"], data["days"], data["block"]
    year = pd.Series(y, index=days).groupby(days.year).agg(["sum", "size"])
    run = []
    for f in data["falls"]:
        run.append(
            {
                "days": int(y[f.first : f.last + 1].sum()),
                "span": f.last - f.first + 1,
                "rows_in_time": len(f.in_time),
            }
        )
    return {
        "sessions": len(y),
        "squeeze_days": int(y.sum()),
        "share_of_squeeze_days": r(y.mean(), 4),
        "squeezes": len(data["falls"]),
        "separate_ten_session_windows_with_a_squeeze_day": int(
            sum(int(np.ceil(x["span"] / sq.H)) for x in run)
        ),
        "shape_of_each": run,
        "squeeze_days_by_year": {int(k): int(v) for k, v in year["sum"].items() if v},
        "by_block": [
            {
                "from": str(days[block == b][0].date()),
                "to": str(days[block == b][-1].date()),
                "sessions": int((block == b).sum()),
                "squeeze_days": int(y[block == b].sum()),
                "squeezes": len(set(data["squeeze"][(block == b) & y])),
            }
            for b in range(int(block.max()) + 1)
        ],
    }


def inputs(data: dict) -> dict:
    """A3 and A4: each input alone, then together."""
    x = pd.DataFrame(data["x"], index=data["days"], columns=lm.INPUTS)
    alone = {}
    for c in x:
        v = x[c]
        means = v.groupby(v.index.year).mean()
        alone[c] = {
            "missing": int(v.isna().sum()),
            "autocorrelation_1": r(v.autocorr(1)),
            "share_of_unchanged_days": r((v.diff() == 0).mean()),
            "lowest_year": f"{int(means.idxmin())} {means.min():.2f}",
            "highest_year": f"{int(means.idxmax())} {means.max():.2f}",
            "share_of_variance_between_years": r(
                means.reindex(v.index.year).var() / v.var()
            ),
        }
    c = x.corr(method="spearman")
    pairs = [(a, b, c.loc[a, b]) for i, a in enumerate(c) for b in list(c)[i + 1 :]]
    pairs.sort(key=lambda p: -abs(p[2]))
    ev = np.linalg.eigvalsh(c.to_numpy())[::-1]
    return {
        "alone": alone,
        "closest_pairs": [f"{a} and {b} {v:+.2f}" for a, b, v in pairs[:8]],
        "share_of_variance_first_three_factors": [r(v / ev.sum()) for v in ev[:3]],
        "independent_directions": r(ev.sum() ** 2 / (ev**2).sum(), 1),
    }


def power(data: dict) -> dict:
    """A6: what a gate must do on these squeezes to be told from luck."""
    n = len(data["falls"])
    out = {}
    for luck in (0.03, 0.10, 0.15, 0.20):
        k = sq.needed(n, luck, 0.10)
        out[f"luck_{luck:.2f}"] = {
            "needed_for_p_0.10": k,
            "chance_at_40pct": r(sq.pass_probability(n, luck, 0.10, 0.40)),
            "chance_at_60pct": r(sq.pass_probability(n, luck, 0.10, 0.60)),
        }
    return out


def main() -> None:
    ctx = ck.build_context()
    data = lm.assemble(ctx)
    out = {
        "labels": labels(data),
        "inputs": inputs(data),
        "power": power(data),
        "no_model_references": {
            g: {k: r(v) for k, v in ck.alarm_facts(ctx.gates[g]).items()}
            for g in ("vix", "pair", "five")
        },
        "ripe_sessions": int(data["ripe"].sum()),
        "ripe_spells": int(len(sq.spells(pd.Series(data["ripe"])))),
    }
    (HERE / "data" / "checks_ml.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
