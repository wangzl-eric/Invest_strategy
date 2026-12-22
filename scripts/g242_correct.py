"""G242 correction (2026-12-22, lead's review of PR 424): IDEA-076's third Friday was the fourth in 38 of 264 training
months, so every row that uses its weeks is run again on the right calendar. Nothing is recorded: the December files stay
as the record of what was run; the new outputs go to ``<study>/correction_2026-12-22/`` with an old-against-new table.

    python scripts/g242_correct.py           # writes correction.json, panels and figures in both studies

P7-1 of IDEA-076 is run again with ``record=False``: the ledger row 97 stays, the card's look count stays 1. P7-2 and
P7-3 are not run, not even dry: they are unspent looks.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
S76 = ROOT / "knowledge/studies/2026-12-07_eda_idea076_option_expiry_week"
S77 = ROOT / "knowledge/studies/2026-12-07_eda_idea077_turn_of_month"
OUT = "correction_2026-12-22"


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def jsonable(x: Any) -> Any:
    if isinstance(x, dict):
        return {str(k): jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jsonable(v) for v in x]
    if isinstance(x, (pd.DataFrame, pd.Series)):
        return jsonable(x.to_dict())
    if hasattr(x, "item"):
        try:
            return x.item()
        except (ValueError, AttributeError):
            pass
    if isinstance(x, float) and x != x:
        return None
    return x if isinstance(x, (int, float, str, bool, type(None))) else str(x)


def leaves(x: Any, path: str = "") -> Dict[str, Any]:
    if isinstance(x, dict):
        out: Dict[str, Any] = {}
        for k, v in x.items():
            out.update(leaves(v, f"{path}.{k}" if path else str(k)))
        return out
    return {path: x}


def differ(old: Any, new: Any) -> List[Dict[str, Any]]:
    a, b = leaves(old), leaves(new)
    rows = []
    for k in sorted(set(a) | set(b)):
        u, v = a.get(k), b.get(k)
        same = (
            u == v
            if not (isinstance(u, float) and isinstance(v, float))
            else bool(np.isclose(u, v, rtol=0, atol=5e-4))
        )
        if not same:
            rows.append({"path": k, "old": u, "new": v})
    return rows


def main() -> None:
    from knowledge.shared.eda.checks import run_checks
    from knowledge.shared.eda.predictive import Look, declared_looks, run_look

    c76 = load(S76 / "checks.py", "idea076_checks")
    ctx = c76.build_context()
    out76 = S76 / OUT
    (out76).mkdir(exist_ok=True)

    # 1) the fifteen implication rows
    old_rows = {
        r["check"]: r for r in json.loads((S76 / "eda_results.json").read_text())
    }
    rows = []
    for res in run_checks(c76, ctx):
        o = old_rows[res.check.name]
        new = {
            "status": res.status,
            "numbers": jsonable(res.outcome.numbers) if res.outcome else {},
        }
        rows.append(
            {
                "check": res.check.name,
                "link": res.check.link,
                "old_status": o["status"],
                "new_status": new["status"],
                "changed_numbers": differ(o["numbers"], new["numbers"]),
                "new_numbers": new["numbers"],
                "error": res.error,
            }
        )
    # 2) the panels and their figures, beside the December ones
    run_panels = load(S76 / "run_panels.py", "idea076_run_panels")
    run_panels.main(out76)
    panels_old = json.loads((S76 / "data/panels.json").read_text())
    panels_new = json.loads((out76 / "data/panels.json").read_text())
    # 3) the one recorded P7 look, run again with record=False
    looks = {}
    plan = S76 / "eda_plan.md"
    declared = declared_looks(plan)
    old_looks = {
        r["look_id"]: r for r in json.loads((S76 / "p7_looks.json").read_text())
    }
    for look_id in (
        "P7-1",
    ):  # the one look that was recorded; P7-2 and P7-3 stay unread
        look = Look(
            "IDEA-076",
            look_id,
            "flow_positioning",
            "novel",
            1,
            declared[look_id],
            scope="time_series",
            pooling="pooled_within",
        )
        score, returns = c76.p7_inputs(ctx, look_id)
        got = run_look(look, score, returns, plan_path=plan, record=False)
        keep = (
            "slope",
            "t",
            "p_value",
            "ic_mean",
            "n",
            "n_dates",
            "nw_lag",
            "recorded",
        )
        looks[look_id] = {
            "new": {k: got.get(k) for k in keep},
            "recorded": {k: old_looks.get(look_id, {}).get(k) for k in keep},
        }
    exp = ctx.exp
    # months whose first day is a Friday: the December code took the fourth Friday as the third
    first_friday = [pd.Period(m).start_time.weekday() == 4 for m in exp["month"]]
    wrong = exp.loc[first_friday, "month"].tolist()
    start = exp["E"].min()
    (out76 / "correction.json").write_text(
        json.dumps(
            jsonable(
                {
                    "what": "IDEA-076 option-expiry calendar: third Friday was the fourth in months that start on a Friday",
                    "months_total": len(exp),
                    "months_wrong_all": len(wrong),
                    "months_wrong_training": sum(m <= "2021-12" for m in wrong),
                    "months_total_training": int((exp["month"] <= "2021-12").sum()),
                    "implication_rows": rows,
                    "panels_changed": differ(panels_old, panels_new),
                    "p7_dry_runs": looks,
                    "first_expiration": str(start.date()),
                }
            ),
            indent=1,
        )
        + "\n"
    )

    # 077: the one panel that borrows IDEA-076's weeks (P8, redundancy of the turn score with the other cards' events)
    c77 = load(S77 / "checks.py", "idea077_checks")
    ctx77 = c77.build_context()
    p8_new = jsonable(c77.panel_p8(ctx77))
    p8_old = json.loads((S77 / "data/panels.json").read_text())["P8"]
    (S77 / OUT).mkdir(exist_ok=True)
    (S77 / OUT / "correction.json").write_text(
        json.dumps(
            {
                "what": "IDEA-077 P8 rows 'expiry_week_next_076' and 'week_after_next_076' use IDEA-076's calendar",
                "p8_changed": differ(p8_old, p8_new),
                "p8_new": p8_new,
            },
            indent=1,
        )
        + "\n"
    )
    print("wrote", out76 / "correction.json", "and", S77 / OUT / "correction.json")


if __name__ == "__main__":
    main()
