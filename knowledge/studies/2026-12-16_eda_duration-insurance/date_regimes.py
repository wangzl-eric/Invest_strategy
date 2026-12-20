"""IDEA-103 (G157), step 1: date the bond bears from month-end DGS10 only (plan §1), before any strategy P&L is read.

Writes results/regimes.json and a sandbox log line. Run: ``PYTHONPATH=. python <folder>/date_regimes.py``.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("idea103_checks", HERE / "checks.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)

if __name__ == "__main__":
    from knowledge.shared.eda.data import load_fred

    days = (
        load_fred(["DGS10"], start=C.START, clock=C.TRAIN_END)["DGS10"].dropna().index
    )
    y = load_fred(["DGS10"], on=days, start=C.START, clock=C.TRAIN_END)["DGS10"].loc[
        : C.TRAIN_END
    ]
    y_me = y.reindex(C.month_ends(y.index)).dropna().loc[C.WINDOW[0] :]
    reg = C.date_regimes(y_me)
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    (out / "regimes.json").write_text(json.dumps(reg, indent=1) + "\n")
    rec = {"time": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "goal": "G157", "event": "regimes_dated", "trial": False, "counted_look": False, "groups": reg["groups"], "bears": [[x["start"], x["end"], x["change_pp"]] for x in reg["bears"]]}  # fmt: skip
    with (HERE / "sandbox_log.jsonl").open("a") as f:
        f.write(json.dumps(rec) + "\n")
    for x in reg["legs"]:
        print(x)
    print("groups", reg["groups"])
