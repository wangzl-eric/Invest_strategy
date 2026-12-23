"""IDEA-114: the two declared looks (eda_plan.md section 4), each once, 1963 to 2000. NOT RUN when written (2026-12-24).

    python knowledge/studies/2026-12-23_eda_month-end-chasing/run_looks.py            # refuses: says what is missing
    python knowledge/studies/2026-12-23_eda_month-end-chasing/run_looks.py --record   # only on the lead's release

It needs the saved descriptive checks (``eda_results.json``): ``overlap_with_month`` must hold, and ``equal_ruler`` says
whether slopes or ranks are the statistic, both settled before any next return is read.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from contextlib import contextmanager
from pathlib import Path

from knowledge.shared.eda import predictive
from knowledge.shared.eda.predictive import Look, LookRefused, declared_looks, run_look

HERE = Path(__file__).resolve().parent
PLAN = HERE / "eda_plan.md"
_spec = importlib.util.spec_from_file_location("idea114_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)


@contextmanager
def swapped(stat_fn):
    orig = predictive.statistic
    predictive.statistic = stat_fn
    try:
        yield
    finally:
        predictive.statistic = orig


def before_any_look(results: Path) -> bool:
    """True when ranks are the statistic. Refuses when the descriptive checks are missing or stop the looks."""
    if not results.exists():
        raise LookRefused("run the descriptive checks first (eda_results.json)")
    rows = {r["check"]: r["status"] for r in json.loads(results.read_text())}
    if rows.get("overlap_with_month") != "holds":
        raise LookRefused("overlap_with_month does not hold: the looks are not run")
    if rows.get("equal_ruler") not in ("holds", "undecided", "refuted"):
        raise LookRefused("equal_ruler has no result")
    return rows["equal_ruler"] == "refuted"


def run_both(ret, ranks: bool, *, record: bool, ledger=None, committed=True) -> dict:
    score = checks.past_table(ret)[["P"]]
    detail: dict = {}

    def stat_one(look, s, r):
        out = detail["P7-1"] = checks.look_one(r.iloc[:, 0], ranks)
        rho = (out if ranks else out["other_ruler"])["diff"]["b"]
        d = out["diff"]
        return {"ic_mean": rho, "difference": d["b"], "t": d["t"], "n": d["n"]}

    def stat_two(look, s, r):
        out = detail["P7-2"] = checks.look_two(r.iloc[:, 0])
        d = out["diff"]
        # no rank version was declared for this look: the ledger's ic column takes the slope difference
        return {"ic_mean": d["b"], "difference": d["b"], "t": d["t"], "n": d["n"]}

    for look_id, horizon, stat in (("P7-1", 21, stat_one), ("P7-2", 10, stat_two)):
        look = Look(
            card="IDEA-114",
            look_id=look_id,
            family="xs_momentum",
            evidence_tier="novel",
            horizon=horizon,
            question=declared_looks(PLAN)[look_id],
            scope="time_series",
        )
        with swapped(stat):
            try:
                run_look(
                    look,
                    score,
                    ret.to_frame(),
                    plan_path=PLAN,
                    clock=checks.END,
                    record=record,
                    ledger=ledger,
                    require_committed=committed,
                )
            except LookRefused as exc:
                if "already run" not in str(exc):
                    raise
                stat(look, score, ret.to_frame())  # restores the saved detail only
    return detail


def main() -> int:
    ranks = before_any_look(HERE / "eda_results.json")
    if "--record" not in sys.argv:
        print("not run: the lead releases the looks; then --record")
        return 2
    detail = run_both(checks.load_mom(), ranks, record=True)
    detail["decision"] = checks.decide(detail["P7-1"], detail["P7-2"])
    checks.DETAIL.write_text(json.dumps(detail, indent=1) + "\n")
    print(json.dumps(detail["decision"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
