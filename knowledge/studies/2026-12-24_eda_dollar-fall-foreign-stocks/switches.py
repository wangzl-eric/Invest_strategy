"""IDEA-116, looked at after the result (post hoc): where the two switches of look 1 stood, month by month (G297, 2026-12-24).

It holds no return and none is computed from it: 1 = the five funds held in that month, 0 = SPY. The price switch is made
from the sign of a sum of past returns; only that sign is kept. The counts must equal those the look saved. Run:
PYTHONPATH=. python knowledge/studies/2026-12-24_eda_dollar-fall-foreign-stocks/switches.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
_s = importlib.util.spec_from_file_location("idea116_looks", HERE / "run_looks.py")
L = importlib.util.module_from_spec(_s)
_s.loader.exec_module(L)


def main() -> None:
    saved = json.loads(L.DETAIL["P7-1"].read_text())
    first, last, months = L.MONTHS["P7-1"]
    x = L.inputs_one()
    both = {"dollar_rule": x["s"], "price_rule": L.R.price_switch(x["d"])}
    # the switch of the end of month t is the holding of month t+1
    held = {k: v.shift(1).loc[first:last].astype(int) for k, v in both.items()}
    a, b = held["dollar_rule"], held["price_rule"]
    for k, v in held.items():
        same = (len(v), v.mean(), int((v.diff().dropna() != 0).sum()))
        want = (months, saved[k]["share_foreign"], saved[k]["switches"])
        if same[0] != want[0] or abs(same[1] - want[1]) > 1e-12 or same[2] != want[2]:
            raise SystemExit(f"{k}: {same} is not what look 1 saved: {want}")
    out = {
        "post_hoc": "looked at after the result; no return in it",
        "first_month": first,
        "last_month": last,
        "held_abroad": {k: "".join(map(str, v)) for k, v in held.items()},
        "months_abroad": {k: int(v.sum()) for k, v in held.items()},
        "both_abroad": int((a * b).sum()),
        "both_us": int(((1 - a) * (1 - b)).sum()),
        "only_dollar_abroad": int((a * (1 - b)).sum()),
        "only_price_abroad": int((b * (1 - a)).sum()),
        "same_side": int((a == b).sum()),
    }
    (HERE / "switches.json").write_text(json.dumps(out, indent=1) + "\n")
    print({k: v for k, v in out.items() if k != "held_abroad"})


if __name__ == "__main__":
    main()
