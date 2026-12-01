"""Clock re-run of a recorded PASS: a diagnostic, never a trial (owner decision DX52).

A spec whose recorded verdict is PASS is never screened again as a trial: its ledger row
and its p-value stay as recorded. What the data since the recorded clock say is still
worth knowing, so this runs the same spec through the real dry path (``screen`` or
``condition`` with ``record=False``) at a later research clock and writes one
``signal_diagnostics`` row of kind ``clock_rerun``:

* nothing reaches ``signal_ledger``, a Benjamini-Hochberg family or a trial count;
* the recorded run's saved files are not touched. The re-run's files go under
  ``<signal runs>/_clock_rerun/<clock>/<id>/<spec_hash>/``;
* the spec is judged under the rule set it declares, as its replay is;
* a re-run that would not pass changes no verdict. It is printed, kept in the row
  (``verdict_differs``) and is the owner's to weigh.

Only a recorded PASS has one. A spec that failed, or was never screened, gets no free
second look here: screening it is a counted trial.

    python -m alpha_research.signals clock-rerun <signal.yaml | condition.yaml> [--clock D]
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd

KIND = "clock_rerun"
RERUN_DIR = "_clock_rerun"
DECISION = "DX52"
_RECORDED = (
    "id",
    "research_clock",
    "ic_mean",
    "ic_tstat",
    "p_value",
    "bh_adjusted_p",
    "n_family_specs",
    "verdict",
)


class ClockRerunRefused(ValueError):
    """Not a recorded PASS, a clock that reads nothing new, or an unreadable ledger."""


def clock_rerun(
    spec_path: str | Path,
    *,
    clock: Optional[str | pd.Timestamp] = None,
    ledger=None,
    record: bool = True,
    root: Optional[Path] = None,
    settings=None,
    bundle=None,
) -> Dict[str, Any]:
    """Run a recorded PASS at a later research clock and log it as a diagnostic.

    ``clock`` defaults to the exploratory cutoff; it must be later than the recorded
    run's clock and never past the cutoff. With ``record`` one ``signal_diagnostics`` row
    is written; without it only the files are. ``root``, ``settings`` and ``bundle`` are
    passed to the dry run (tests inject a synthetic market).
    """
    from alpha_research.signals.ledger import PASS_VERDICT, SignalLedger
    from alpha_research.signals.precheck import load_spec
    from alpha_research.signals.screen import embargo_cutoff
    from alpha_research.signals.store import signal_runs_root

    spec = load_spec(spec_path)
    is_condition = hasattr(spec, "condition_id")
    name = spec.condition_id if is_condition else spec.signal_id
    spec_hash = spec.spec_hash()
    ledger = ledger if ledger is not None else SignalLedger()

    row = ledger.latest(spec_hash)
    if row is None or row["verdict"] != PASS_VERDICT:
        state = "no ledger row" if row is None else f"latest verdict {row['verdict']}"
        raise ClockRerunRefused(
            f"{name} has no recorded PASS ({state}). A clock re-run is the diagnostic of "
            "a recorded PASS only (DX52): a spec that failed, or was never screened, "
            "gets no free second look, and screening it is a counted trial"
        )
    cutoff = embargo_cutoff()
    when = pd.Timestamp(clock).normalize() if clock else cutoff
    recorded_clock = pd.Timestamp(row["research_clock"]).normalize()
    if when > cutoff:
        raise ClockRerunRefused(
            f"clock {when.date()} is past the exploratory cutoff {cutoff.date()}: later "
            "data is the holdout for the single final run"
        )
    if when <= recorded_clock:
        raise ClockRerunRefused(
            f"clock {when.date()} is not later than the recorded run's clock "
            f"{recorded_clock.date()}: a clock re-run reads the data since the recorded "
            "run, and here there is none"
        )

    out_root = (
        Path(root)
        if root is not None
        else signal_runs_root() / RERUN_DIR / str(when.date())
    )
    if is_condition:
        from alpha_research.signals.condition import condition

        res = condition(
            spec_path,
            clock=when,
            ledger=ledger,
            record=False,
            root=out_root,
            settings=settings,
            bundle=bundle,
        )
        metric = res["primary"].get("metric", "delta")
        stat = res["primary"].get("delta")
    else:
        from alpha_research.signals.screen import screen

        res = screen(
            spec_path,
            clock=when,
            ledger=ledger,
            record=False,
            root=out_root,
            settings=settings,
            bundle=bundle,
            stages=False,
        )
        metric = res.get("gate_statistic", "ic")
        stat = res["primary"].get("mean")

    fdr = res.get("fdr") or {}
    if not fdr.get("available"):
        raise ClockRerunRefused(
            f"the signal ledger could not be read ({res['ledger'].get('error')}), so the "
            "re-run has no family-adjusted p: no diagnostic recorded"
        )
    checks = res["checks"]
    failed = sorted(k for k, c in checks.items() if not c["passed"])
    primary = res["primary"]
    rerun = {
        "research_clock": str(when.date()),
        "statistic": stat,
        "tstat": primary.get("tstat"),
        "p_value": primary.get("p_one_sided"),
        "bh_adjusted_p": fdr.get("bh_adjusted_p"),
        "n_family_specs": fdr.get("n_family_specs"),
        "n_ledger_specs": fdr.get("n_ledger_specs"),
        "checks": checks,
        "failed_checks": failed,
        "would_pass": not failed,
    }
    detail = {
        "decision": DECISION,
        "is_trial": False,
        "note": (
            "Clock re-run of a recorded PASS (DX52): a diagnostic. The recorded verdict "
            "and p-value are unchanged whatever it shows."
        ),
        "spec_kind": "condition" if is_condition else "signal",
        "metric": metric,
        "gate_rules": getattr(spec, "gate_rules", None),
        "recorded": {"ledger_id" if k == "id" else k: row[k] for k in _RECORDED},
        "rerun": rerun,
        "verdict_differs": bool(failed),
        # relative to the signal-runs root (or to an injected ``root``)
        "artifacts": (
            f"{name}/{spec_hash}"
            if root is not None
            else f"{RERUN_DIR}/{when.date()}/{name}/{spec_hash}"
        ),
        "computed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    summary = summarize(name, detail)
    out = Path(res["artifacts"])
    (out / "clock_rerun.json").write_text(json.dumps(detail, indent=2, default=str))

    recorded: Optional[Dict[str, Any]] = None
    if record:
        recorded = ledger.record_diagnostic(
            signal_id=name,
            family=spec.family,
            spec_hash=spec_hash,
            kind=KIND,
            research_clock=str(when.date()),
            headline=None if stat is None else float(stat),
            summary=summary,
            detail_json=json.dumps(detail, default=str),
        )
    return {
        **detail,
        "signal_id": name,
        "family": spec.family,
        "spec_hash": spec_hash,
        "summary": summary,
        "diagnostic_row": recorded,
        "artifact": str(out),
    }


def _f(x: Any, fmt: str = ".4f") -> str:
    return "n/a" if x is None or (isinstance(x, float) and x != x) else format(x, fmt)


def summarize(name: str, detail: Dict[str, Any]) -> str:
    """One line: the recorded numbers beside the re-run's."""
    a, b = detail["recorded"], detail["rerun"]
    outcome = (
        "every check still passes"
        if b["would_pass"]
        else "it would NOT pass at this clock (failed: "
        + ", ".join(b["failed_checks"])
        + ")"
    )
    return (
        f"Clock re-run of {name}, {a['research_clock']} → {b['research_clock']} "
        f"(diagnostic, not a trial; {detail['decision']}): {detail['metric']} "
        f"{_f(a['ic_mean'])} → {_f(b['statistic'])}, t {_f(a['ic_tstat'], '.2f')} → "
        f"{_f(b['tstat'], '.2f')}, raw p {_f(a['p_value'])} → {_f(b['p_value'])}, BH p "
        f"{_f(a['bh_adjusted_p'])} ({a['n_family_specs']} specs) → "
        f"{_f(b['bh_adjusted_p'])} ({b['n_family_specs']} specs); {outcome}. "
        "The recorded PASS and its p-value are unchanged."
    )


__all__ = ["ClockRerunRefused", "KIND", "RERUN_DIR", "clock_rerun", "summarize"]
