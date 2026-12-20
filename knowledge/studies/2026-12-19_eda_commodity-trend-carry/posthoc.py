"""IDEA-105 post hoc reads (G163), after the rule: none is counted, none changes the verdict.

1. Leave one calendar year out, the §5 rule on the rest (is the pass carried by one year besides 2008?).
2. The three looks' statistic (sandbox, not recorded) with a missing session counted as a 0 return inside the
   forward window, because the recorded looks kept 1,881 of 3,939 scored root-months (21 consecutive prints needed).
Run: PYTHONPATH=. python knowledge/studies/2026-12-19_eda_commodity-trend-carry/posthoc.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checks as C  # noqa: E402
import pst  # noqa: E402
import run_looks as L  # noqa: E402
import run_rest as R  # noqa: E402


def main() -> None:
    from knowledge.shared.eda.predictive import Look, statistic

    ctx = C.build_context()
    loyo = {}
    for y in sorted(set(ctx.D.index.year)):
        k = ctx.D.index.year != y
        x = C.rule(ctx.D[k], ctx.lab_m[k])
        loyo[int(y)] = {"p": x["p"], "mean_down_pct": x["mean_down_pct"]}
    d = pst.load()
    scores, ret, _ = L.inputs(d)
    lv = pst.live(d, list(ret.columns)).reindex(ret.index)
    ret0 = ret.where(ret.notna() | ~lv, 0.0)
    sand = {}
    for lid in scores:
        look = Look(card="IDEA-105", look_id=lid, family="ts_momentum", evidence_tier="documented", horizon=21,
                    question=L.QUESTIONS[lid], scope="time_series", pooling="pooled_within")  # fmt: skip
        s = statistic(look, scores[lid], ret0)
        sand[lid] = {k: (round(float(v), 4) if isinstance(v, float) else v) for k, v in s.items()
                     if k in ("ic_mean", "slope", "t", "n", "n_dates", "p_value")}  # fmt: skip
    out = {"leave_one_year_out": loyo, "max_p": max(v["p"] for v in loyo.values()),
           "looks_missing_as_zero_sandbox": sand}  # fmt: skip
    (HERE / "results" / "posthoc.json").write_text(json.dumps(out, indent=1) + "\n")
    R.log(
        "posthoc",
        trial=False,
        max_loyo_p=out["max_p"],
        looks_sandbox={k: v.get("t") for k, v in sand.items()},
    )
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
