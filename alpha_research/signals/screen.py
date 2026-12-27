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

These are rule set 1. A spec declares the rule set it is judged under (``gate_rules``,
UP-26, DX50); later sets are defined in factory_config.yaml (``gate_rules.screen``) and may
judge a time-series baseline by spanning alpha alone, choose the Newey-West lag from the
IC's own persistence and add the non-overlapping subsample t as a condition. A recorded
screen refuses a spec that does not declare the config's current set.

Rule set 4 (DX195) adds four things: cash earns and pays 1/252 of the T-bill rate a
session; a spec that declares ``switch.ungated`` must beat that score too, by one joint
spanning alpha, and a cross-sectional spec whose whole book goes empty without the block
is refused unrecorded; a target of zero is sold in full inside the no-trade band; and the
card's own earlier looks and tests enter the family's BH pass at p = 1 (so the spec must
name its card as ``IDEA-NNN``). A dry run is not refused: it warns, and lists under
``would_refuse`` what the recorded screen would refuse.

A recorded screen (``record=True``) first needs a ``clear`` pre-check for the spec as it
is now (``precheck.json`` beside the spec, UP-15 Check A, DX29); without one it refuses
before anything reaches the ledger. Dry runs need none.

A spec whose recorded verdict is PASS is never screened again as a trial (owner decision
DX52): a recorded screen of it is refused first of all, and its ledger row and p-value
stay as they are. How it holds at a later research clock is a diagnostic
(``python -m alpha_research.signals clock-rerun <spec>``, one ``signal_diagnostics`` row).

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
from alpha_research.factory.universe import require_current_universe
from alpha_research.signals import trace
from alpha_research.signals.bundle import bundle_for
from alpha_research.signals.evaluate import (
    UNGATED,
    empty_book_days,
    evaluate,
    label_index,
    require_traded_prices,
)
from alpha_research.signals.ledger import SignalLedger, card_ids, recorded_pass_guard
from alpha_research.signals.precheck import Precheck, require_clear
from alpha_research.signals.registry import compute_scores
from alpha_research.signals.report import render_verdict
from alpha_research.signals.spec import SignalManifest, load_signal_manifest
from alpha_research.signals.store import DRY_DIR, dry_run_root, save_scores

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
    """The pass conditions, from the battery ``result`` and the ledger's ``fdr``.

    Judged under the rule set the spec declares (``gate_rules``, UP-26). Set 1 gives the
    three conditions it always gave; a later set may tighten the p of a time-series spec
    and add the non-overlapping subsample t as a fourth condition (``nonoverlap``). How a
    baseline is beaten is decided in the battery (``baselines.*.beaten``).
    """
    cfg = cfg or load_factory_config()
    rules = cfg.screen_rules(manifest.gate_rules)
    p_max = rules.p_max(manifest.scope, cfg.quick_screen_p_max())
    required = cfg.quick_screen_baselines()
    if rules.switch_rule is not None and manifest.switch is not None:  # DX195
        required = required + [UNGATED]
    checks = {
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
    if rules.nonoverlap_tstat_min is not None:
        t_no = (result.get("primary") or {}).get("tstat_nonoverlap")
        checks["nonoverlap"] = {
            "passed": bool(t_no is not None and t_no >= rules.nonoverlap_tstat_min),
            "value": t_no,
            "threshold": rules.nonoverlap_tstat_min,
        }
    return checks


def require_current_rules(manifest: SignalManifest, cfg=None) -> None:
    """A new trial is judged under the config's current rule set, no other (UP-26), and
    trades the current universe, no other (G184)."""
    cfg = cfg or load_factory_config()
    current = cfg.screen_rules_version()
    if manifest.gate_rules != current:
        raise ValueError(
            f"spec declares screen rule set {manifest.gate_rules}, but a new trial is judged "
            f"under rule set {current} (factory_config gate_rules.screen.current): set "
            f"`gate_rules: {current}` in the spec. An earlier rule set is for replaying a "
            "run recorded under it, never for a new trial. A spec that already has a "
            "recorded run is never changed: the same idea under the current rule set is "
            "a new spec (its own folder and signal_id) and a new counted trial"
        )
    futures = manifest.asset_class == "futures"
    require_current_universe(
        manifest.signal_id,
        manifest.universe_rules,
        config=cfg,
        etfs=() if futures else manifest.target_universe,
        futures=manifest.target_universe if futures else (),
        friction=manifest.friction,
    )


def require_card_named(manifest: SignalManifest, rules) -> None:
    """Screen rule set 4 (DX195): the card's own earlier tries are found by its name, so
    a spec without a card, or with one spelled another way, is refused."""
    if rules.own_tries != "count_only":
        return
    try:
        card_ids(manifest.idea_ids)
    except ValueError as exc:
        raise ValueError(
            f"{manifest.signal_id}: {exc}. Screen rule set {rules.version} counts the "
            "card's own earlier looks and tests by this name"
        ) from None


def require_switch_declared(
    manifest: SignalManifest,
    rules,
    bundle,
    scores: pd.DataFrame,
) -> None:
    """Screen rule set 4 (DX195): a cross-sectional score that empties its whole book
    carries a switch, so it must name the score without it (``switch.ungated``) and beat
    it. Refused before anything is recorded. A time-series spec is flat by construction
    on some days and already meets the joint alpha against always-long; the pre-check
    asks there whether the score is an old score times a state.
    """
    if (
        rules.switch_rule is None
        or manifest.scope != "cross_sectional"
        or manifest.switch is not None
    ):
        return
    prices = label_index(bundle, manifest.target_universe, manifest.asset_class)
    empty = empty_book_days(scores, prices, manifest.kind)
    if len(empty):
        first = ", ".join(str(d.date()) for d in empty[:3])
        raise ValueError(
            f"{manifest.signal_id}: the whole target book is empty on {len(empty)} days "
            f"between its first and last position (first: {first}). That is a switch: "
            "declare `switch: {ungated: {fn, params}, why: ...}` so the score is also "
            f"compared with itself without it (screen rule set {rules.version}). If data "
            "are missing on those days, repair them. If the scores are right and simply "
            "all equal, there is nothing to repair: change no correct score, declare no "
            "switch that does not exist, and take it to the owner, since the rule has "
            "no exception for it"
        )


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
    frames: Optional[Dict[str, Any]] = None,
    config=None,
) -> Dict[str, Any]:
    """Screen one signal spec; returns the ``signal_eval.json`` payload.

    With ``record`` the spec needs a ``clear`` pre-check (UP-15): ``precheck.json``
    beside the spec file, or ``precheck=`` (an object or a path) — required when the
    manifest is passed in memory. The refusal comes before anything is written.

    With ``record`` a spec whose recorded verdict is PASS is refused before every other
    check (:class:`~alpha_research.signals.ledger.RecordedPass`, DX52): the only ledger
    access before the pre-check is that one read.

    With ``stages`` (the default) every step's output is also saved under the run
    directory's ``stages/`` for the research pack (WP-2.8): the notebook replays the
    run against them and the report is built from them.

    ``frames``, when given, receives the battery's intermediate frames (labels, daily IC,
    portfolio returns) in memory; it changes no number and writes nothing (UP-26: the
    planted-signal harness reads the IC series from it).

    ``config``: a factory config other than the repo's, for a dry run only (UP-26: the
    harness judges simulated signals under a candidate rule set). A recorded screen is
    judged under the repo's config and refuses any other.
    """
    spec_path: Optional[Path] = None
    if not isinstance(manifest, SignalManifest):
        spec_path = Path(manifest)
        manifest = load_signal_manifest(manifest)
    cleared: Optional[Precheck] = None
    if record and config is not None:
        raise ValueError(
            "a recorded screen is judged under the repo's factory config: `config` is "
            "for dry runs only"
        )
    cfg = config or load_factory_config()
    ledger = ledger if ledger is not None else SignalLedger()
    guard_error: Optional[str] = None
    if record:  # DX52: a recorded PASS is never screened again as a trial
        guard_error = recorded_pass_guard(
            ledger, manifest.spec_hash(), manifest.signal_id
        )
    rules = cfg.screen_rules(manifest.gate_rules)
    if record:  # UP-26: before anything is spent, the rule set must be the current one
        require_current_rules(manifest, cfg)
        require_card_named(manifest, rules)
    if record:  # UP-15 Check A: no trial is spent on a spec the checker did not clear
        cleared = require_clear(manifest, spec_path=spec_path, precheck=precheck)
    cutoff = embargo_cutoff()
    research_clock = pd.Timestamp(clock).normalize() if clock else cutoff
    if research_clock > cutoff:
        raise ValueError(
            f"research clock {research_clock.date()} is inside the embargo "
            f"({embargo_rule(cfg)}, cutoff {cutoff.date()}); quick screens never see it"
        )
    if record:
        ledger.check_tier(manifest.signal_id, manifest.evidence_tier)

    if bundle is None:
        bundle = bundle_for(manifest, research_clock=research_clock, settings=settings)
    else:  # an injected bundle is still blind past the clock
        bundle = bundle.truncate(research_clock)
    if record:  # G184: before a trial is spent
        require_traded_prices(manifest, bundle)
    eval_frames: Dict[str, Any] = {}
    with trace.capture() as traced:
        scores = compute_scores(manifest, bundle)
    refusals: List[str] = []
    if record:  # DX195: before anything is recorded
        require_switch_declared(manifest, rules, bundle, scores)
    else:  # a dry run says what the recorded screen would refuse
        for check in (
            lambda: require_card_named(manifest, rules),
            lambda: require_switch_declared(manifest, rules, bundle, scores),
        ):
            try:
                check()
            except ValueError as exc:
                refusals.append(str(exc))
                log.warning("a recorded screen would refuse this spec: %s", exc)
    result = evaluate(
        manifest,
        bundle,
        scores,
        capture=eval_frames.__setitem__,
        rules=rules,
    )
    if frames is not None:
        frames.update(eval_frames)
    battery = json.loads(json.dumps(result, default=_json))  # before the verdict keys

    primary = result["primary"]
    p = primary.get("p_one_sided")
    fdr: Dict[str, Any] = {"available": False}
    # the recorded-PASS check could not read the ledger: nothing is recorded (DX52)
    ledger_error: Optional[str] = guard_error
    try:
        fdr = {
            "available": True,
            **ledger.bh_adjust(
                manifest.family,
                manifest.spec_hash(),
                p,
                manifest.n_trials,
                # DX195: the card's own earlier looks and tests count, at p = 1 (a dry run
                # of a spec with no card, as in the planted harness, has none to find)
                count_only_ids=(
                    manifest.idea_ids
                    if rules.own_tries == "count_only" and (record or manifest.idea_ids)
                    else None
                ),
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
            **(
                {"universe_rules": manifest.universe_rules}
                if manifest.universe_rules > 1
                else {}
            ),
            "evidence_tier": manifest.evidence_tier,
            "idea_ids": manifest.idea_ids,
            **({"would_refuse": refusals} if refusals else {}),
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
    if root is None and not result["ledger"]["recorded"]:
        # a run that records nothing leaves a recorded run's saved files alone
        root, kept = dry_run_root(manifest.signal_id, manifest.spec_hash(), ledger)
        if kept is not None:
            log.warning(
                "%s: nothing recorded, files under %s/ (%s)",
                manifest.signal_id,
                DRY_DIR,
                kept,
            )
            result["kept_apart"] = {"written_under": DRY_DIR, "reason": kept}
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
    raw: Optional[List[str]] = None
    try:  # DX93: raw Sharpe against cash opens verdict.md; display only
        from alpha_research.backtests.reporting.raw_sharpe import render_markdown
        from alpha_research.signals.paper_table import screen_raw_sharpe

        raw = render_markdown(
            screen_raw_sharpe(
                manifest,
                scores,
                eval_frames,
                research_clock=research_clock,
                cost_bps=result["cost_bps_one_way"],
                rules=rules,
            )
        )
    except Exception as exc:  # noqa: BLE001 — a display line never fails a screen
        log.error("raw Sharpe line failed: %s", exc)
    (out / "verdict.md").write_text(render_verdict(manifest, result, paper, raw))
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
                    render_verdict(manifest, result, paper + [mt, ""], raw)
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


__all__ = [
    "embargo_cutoff",
    "embargo_rule",
    "require_current_rules",
    "screen",
    "screen_checks",
]
