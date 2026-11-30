"""Quick screen: one ``signal.yaml`` → scores → battery → ledger + FDR → verdict.

``python -m alpha_research.signals screen <signal.yaml>`` (EXECUTION_PLAN.md
§3.5): the gate an idea passes before any proposal is written.

The screen is blind to the embargo window: the research clock defaults to the
fixed ``rigor.exploratory_cutoff`` (factory_config.yaml, DX42: 2025-09-30; the
legacy rolling ``today - rigor.embargo_months`` applies only when it is unset)
and may only move earlier. A spec **passes** when all of these hold (numbers from the config):

1. BH-adjusted one-sided p at the primary horizon ≤ ``quick_screen.bh_adjusted_p_max``,
   the family being every spec of the signal's ``family`` in the ledger;
2. it beats every naive baseline in ``quick_screen.must_beat_baselines``
   (higher primary-horizon IC *and* positive spanning alpha of its portfolio);
3. the IC half-life is at least the declared rebalance period.

A recorded screen (``record=True``) first needs a ``clear`` pre-check for the spec as it
is now (``precheck.json`` beside the spec, UP-15 Check A, DX29); without one it refuses
before anything reaches the ledger. Dry runs need none.

A ledger failure leaves the verdict ``PROVISIONAL`` — the trial was not
counted, so it cannot pass. Artifacts land beside the scores in
``data/signal_runs/<signal_id>/<spec_hash>/``: ``signal_eval.json`` and
``verdict.md``. With ``stages`` the never-a-trial diagnostics (UP-23, DX43: placebo,
family n_eff/RAS, shifted windows) follow under ``diagnostics/`` and are appended to
``verdict.md``.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from alpha_research.factory.config import load_factory_config
from alpha_research.signals import trace
from alpha_research.signals.bundle import bundle_for
from alpha_research.signals.evaluate import evaluate
from alpha_research.signals.ledger import SignalLedger
from alpha_research.signals.precheck import Precheck, require_clear
from alpha_research.signals.registry import compute_scores
from alpha_research.signals.report import render_verdict
from alpha_research.signals.spec import SignalManifest, load_signal_manifest
from alpha_research.signals.store import save_scores

log = logging.getLogger(__name__)


def embargo_cutoff(
    today: Optional[pd.Timestamp] = None, months: Optional[int] = None
) -> pd.Timestamp:
    """Last date a screen, condition test, study or EDA may see.

    The fixed ``rigor.exploratory_cutoff`` (DX42) when configured. Passing ``months``
    (or a config without the fixed date) gives the legacy rolling rule
    ``today - months``.
    """
    cfg = load_factory_config()
    fixed = cfg.exploratory_cutoff()
    if months is None and fixed:
        return pd.Timestamp(fixed).normalize()
    months = cfg.embargo_months() if months is None else months
    today = pd.Timestamp(today or pd.Timestamp.today()).normalize()
    return today - pd.DateOffset(months=months)


def embargo_rule(cfg=None) -> str:
    """How the cutoff is set, for error messages and reports."""
    cfg = cfg or load_factory_config()
    fixed = cfg.exploratory_cutoff()
    return (
        f"fixed exploratory cutoff {fixed}"
        if fixed
        else f"{cfg.embargo_months()}-month embargo"
    )


def screen_checks(
    manifest: SignalManifest, result: Dict[str, Any], fdr: Dict[str, Any], cfg=None
) -> Dict[str, Dict[str, Any]]:
    """The three pass conditions, from the battery ``result`` and the ledger's ``fdr``."""
    cfg = cfg or load_factory_config()
    p_max = cfg.quick_screen_p_max()
    required = cfg.quick_screen_baselines()
    return {
        "fdr": {
            "passed": bool(fdr.get("available") and fdr["bh_adjusted_p"] <= p_max),
            "value": fdr.get("bh_adjusted_p"),
            "threshold": p_max,
        },
        "baselines": {
            "passed": all(
                result["baselines"].get(b, {}).get("beaten", False) for b in required
            ),
            "required": required,
            "failed": [
                b
                for b in required
                if not result["baselines"].get(b, {}).get("beaten", False)
            ],
        },
        "half_life": {
            "passed": bool(result["decay"]["half_life_ge_rebalance"]),
            "value": result["decay"]["half_life_days"],
            "threshold": manifest.rebalance_days,
        },
    }


def screen(
    manifest: SignalManifest | str | Path,
    *,
    clock: Optional[str | pd.Timestamp] = None,
    ledger: Optional[SignalLedger] = None,
    record: bool = True,
    root: Optional[Path] = None,
    settings=None,
    bundle=None,
    stages: bool = True,
    precheck: Optional[Precheck | str | Path] = None,
) -> Dict[str, Any]:
    """Screen one signal spec; returns the ``signal_eval.json`` payload.

    With ``record`` the spec needs a ``clear`` pre-check (UP-15): ``precheck.json``
    beside the spec file, or ``precheck=`` (an object or a path) — required when the
    manifest is passed in memory. The refusal comes before any ledger access.

    With ``stages`` (the default) every step's output is also saved under the run
    directory's ``stages/`` for the research pack (WP-2.8): the notebook replays the
    run against them and the report is built from them.
    """
    spec_path: Optional[Path] = None
    if not isinstance(manifest, SignalManifest):
        spec_path = Path(manifest)
        manifest = load_signal_manifest(manifest)
    cleared: Optional[Precheck] = None
    if record:  # UP-15 Check A: no trial is spent on a spec the checker did not clear
        cleared = require_clear(manifest, spec_path=spec_path, precheck=precheck)
    cfg = load_factory_config()
    cutoff = embargo_cutoff()
    research_clock = pd.Timestamp(clock).normalize() if clock else cutoff
    if research_clock > cutoff:
        raise ValueError(
            f"research clock {research_clock.date()} is inside the embargo "
            f"({embargo_rule(cfg)}, cutoff {cutoff.date()}); quick screens never see it"
        )
    ledger = ledger if ledger is not None else SignalLedger()
    if record:
        ledger.check_tier(manifest.signal_id, manifest.evidence_tier)

    if bundle is None:
        bundle = bundle_for(manifest, research_clock=research_clock, settings=settings)
    else:  # an injected bundle is still blind past the clock
        bundle = bundle.truncate(research_clock)
    eval_frames: Dict[str, Any] = {}
    with trace.capture() as traced:
        scores = compute_scores(manifest, bundle)
    result = evaluate(manifest, bundle, scores, capture=eval_frames.__setitem__)
    battery = json.loads(json.dumps(result, default=_json))  # before the verdict keys

    primary = result["primary"]
    p = primary.get("p_one_sided")
    fdr: Dict[str, Any] = {"available": False}
    ledger_error: Optional[str] = None
    try:
        fdr = {
            "available": True,
            **ledger.bh_adjust(
                manifest.family, manifest.spec_hash(), p, manifest.n_trials
            ),
        }
    except Exception as exc:  # noqa: BLE001 — a broken ledger must not crash the screen
        ledger_error = f"{type(exc).__name__}: {exc}"
        log.error("signal ledger unavailable: %s", ledger_error)

    checks = screen_checks(manifest, result, fdr, cfg)
    verdict = "PASS" if all(c["passed"] for c in checks.values()) else "FAIL"

    if record and ledger_error is None:
        try:
            ledger.record(
                signal_id=manifest.signal_id,
                family=manifest.family,
                spec_hash=manifest.spec_hash(),
                evidence_tier=manifest.evidence_tier,
                primary_horizon=manifest.primary_horizon,
                research_clock=str(research_clock.date()),
                ic_mean=primary.get("mean"),
                ic_tstat=primary.get("tstat"),
                p_value=p,
                bh_adjusted_p=fdr.get("bh_adjusted_p"),
                n_family_specs=fdr.get("n_family_specs"),
                verdict=verdict,
                idea_ids=",".join(manifest.idea_ids),
            )
        except Exception as exc:  # noqa: BLE001
            ledger_error = f"{type(exc).__name__}: {exc}"
            log.error("signal ledger write failed: %s", ledger_error)
    if ledger_error is not None or not record:
        verdict = "PROVISIONAL"

    result.update(
        {
            "verdict": verdict,
            "checks": checks,
            "fdr": fdr,
            "ledger": {
                "recorded": record and ledger_error is None,
                "error": ledger_error,
            },
            "family": manifest.family,
            "spec_hash": manifest.spec_hash(),
            "evidence_tier": manifest.evidence_tier,
            "idea_ids": manifest.idea_ids,
            "precheck": _precheck_receipt(cleared),
            "embargo_cutoff": str(cutoff.date()),
            "screened_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
    )
    native = None
    if verdict == "PASS" and stages:  # DX14 item 7: executability before the proposal
        try:
            from alpha_research.research_pack.capture import screen_native

            native = screen_native(manifest, bundle, scores, eval_frames)
            result["native_replay"] = (
                {k: n["summary"] for k, n in native.items()}
                if native is not None
                else {
                    "available": False,
                    "reason": f"no native replay for asset_class {manifest.asset_class!r} yet (UP-6 F6)",
                }
            )
        except Exception as exc:  # noqa: BLE001 — a diagnostic never fails a screen
            log.error("native replay of the PASS failed: %s", exc)
            result["native_replay"] = {"error": f"{type(exc).__name__}: {exc}"}
    out = save_scores(manifest, scores, research_clock=research_clock, root=root)
    (out / "signal_eval.json").write_text(json.dumps(result, indent=2, default=_json))
    paper: Optional[List[str]] = None
    paper_t: Dict[str, Any] = {}
    try:  # UP-22 (DX43): the paper-style table leads verdict.md; display only
        from alpha_research.signals.paper_table import (
            render_screen_paper,
            screen_paper_table,
        )

        paper_t = screen_paper_table(
            eval_frames, scope=manifest.scope, h=manifest.primary_horizon
        )
        paper = render_screen_paper(paper_t)
    except Exception as exc:  # noqa: BLE001 — a display table never fails a screen
        log.error("paper-style table failed: %s", exc)
    (out / "verdict.md").write_text(render_verdict(manifest, result, paper))
    if paper is not None:  # for the card line only; signal_eval.json stays as recorded
        result["paper_red_flags"] = paper_t["red_flags"]
    if stages:
        from alpha_research.research_pack.capture import write_screen_stages

        write_screen_stages(
            out,
            manifest,
            research_clock=research_clock,
            bundle=bundle,
            traced=traced,
            scores=scores,
            eval_frames=eval_frames,
            battery=battery,
            verdict={"verdict": verdict, "checks": checks, "fdr": fdr},
            native=native,
            provenance="screen",
        )
        # UP-23 (DX43): placebo, family n_eff/RAS, shifted windows — never a trial.
        # Appended to verdict.md only; signal_eval.json keeps the battery as recorded.
        try:
            from alpha_research.signals.diagnostics.run import diagnose_screen_run

            diag = diagnose_screen_run(
                out, ledger=ledger, record=record and ledger_error is None
            )
            md = (out / "diagnostics" / "diagnostics.md").read_text()
            if paper is not None:  # UP-22: the multiple-testing line under the table
                from alpha_research.signals.paper_table import (
                    screen_multiple_testing_line,
                )

                mt = screen_multiple_testing_line(result, manifest.n_trials, diag)
                (out / "verdict.md").write_text(
                    render_verdict(manifest, result, paper + [mt, ""])
                )
            with open(out / "verdict.md", "a") as fh:
                fh.write("\n" + md)
            result["diagnostics"] = diag["artifact"]
        except Exception as exc:  # noqa: BLE001 — a diagnostic never fails a screen
            log.error("screen diagnostics failed: %s", exc)
            result["diagnostics"] = {"error": f"{type(exc).__name__}: {exc}"}
    result["artifacts"] = str(out)
    return result


def _precheck_receipt(pc: Optional[Precheck]) -> Optional[Dict[str, Any]]:
    """Which pre-check cleared this recorded run (None for a dry run)."""
    if pc is None:
        return None
    return {
        "status": pc.status,
        "checker_session": pc.checker_session,
        "checked_at": pc.checked_at,
        "commit": pc.commit,
    }


def _json(o: Any) -> Any:
    if isinstance(o, (pd.Timestamp,)):
        return str(o.date())
    if hasattr(o, "item"):
        return o.item()
    return str(o)


__all__ = ["embargo_cutoff", "embargo_rule", "screen", "screen_checks"]
