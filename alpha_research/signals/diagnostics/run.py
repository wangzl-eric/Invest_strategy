"""Run the screen diagnostics on a saved screen (UP-23, DX43 §3).

    python -m alpha_research.signals diagnose <signal.yaml | run_dir> [--no-ledger]

Reads only the run's saved stages (``03_scores/scores.parquet``,
``04_eval/fwd_excess_primary.parquet``, ``04_eval/ic_daily_primary.parquet``) and the
ledger's list of the family's specs, so it can run on any recorded screen without
spending a trial. Writes ``<run_dir>/diagnostics/screen_diagnostics.json`` and
``diagnostics.md``; with a ledger, one ``signal_diagnostics`` row per kind. Nothing
here changes a verdict, the ``signal_ledger`` or a BH family.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pandas as pd

from alpha_research.signals.diagnostics.family import RAS_DRAWS, family_stats
from alpha_research.signals.diagnostics.placebo import N_REPS, screen_placebo
from alpha_research.signals.diagnostics.shifted import shifted_windows

log = logging.getLogger(__name__)

DIAGNOSTICS_DIR = "diagnostics"


def _family_specs(
    ledger, family: str, signal_id: str, spec_hash: str
) -> List[Tuple[str, str]]:
    rows = ledger.family_summary(family)
    specs: List[Tuple[str, str]] = []
    if not rows.empty:
        latest = rows.drop_duplicates("spec_hash", keep="first")  # newest first
        specs = list(zip(latest["signal_id"], latest["spec_hash"]))
    if spec_hash not in {h for _, h in specs}:
        specs.append((signal_id, spec_hash))  # a dry run is not in the ledger
    return specs


def diagnose_screen_run(
    run_dir: Path | str,
    *,
    ledger=None,
    record: bool = True,
    n_reps: int = N_REPS,
    draws: int = RAS_DRAWS,
    seed: int = 0,
) -> Dict[str, Any]:
    """Placebo, family n_eff/RAS and shifted windows for one saved screen."""
    run_dir = Path(run_dir)
    spec = json.loads((run_dir / "spec.json").read_text())
    m = spec["manifest"]
    signal_id, spec_hash = spec["signal_id"], spec["spec_hash"]
    family, scope, h = m["family"], m["scope"], int(m["primary_horizon"])
    gate_col = "rank_ic" if scope == "cross_sectional" else "ic"
    stages = run_dir / "stages"
    scores = pd.read_parquet(stages / "03_scores" / "scores.parquet")
    fwd = pd.read_parquet(stages / "04_eval" / "fwd_excess_primary.parquet")
    ic = pd.read_parquet(stages / "04_eval" / "ic_daily_primary.parquet")

    placebo = screen_placebo(scores, fwd, scope, h, n_reps=n_reps, seed=seed)
    shifted = shifted_windows(ic[gate_col], h)

    fdr: Dict[str, Any] = {}
    eval_path = run_dir / "signal_eval.json"
    if eval_path.exists():
        fdr = json.loads(eval_path.read_text()).get("fdr", {}) or {}
    if ledger is None:
        from alpha_research.signals.ledger import SignalLedger

        ledger = SignalLedger()
    try:
        specs = _family_specs(ledger, family, signal_id, spec_hash)
        family_out = family_stats(
            family,
            spec_hash,
            specs,
            root=run_dir.parent.parent,
            n_trials_floor=int(m.get("n_trials", 1)),
            draws=draws,
            seed=seed,
        )
    except Exception as exc:  # noqa: BLE001 — no ledger, no family view
        log.error("family stats unavailable: %s", exc)
        family_out = {"available": False, "reason": f"{type(exc).__name__}: {exc}"}
    family_out["n_family_specs_bh"] = fdr.get("n_family_specs")

    payload = {
        "signal_id": signal_id,
        "spec_hash": spec_hash,
        "family": family,
        "scope": scope,
        "primary_horizon": h,
        "gate_column": gate_col,
        "research_clock": spec.get("research_clock"),
        "is_trial": False,
        "note": "Diagnostics only (UP-23, DX43): not a trial, no verdict depends on them.",
        "placebo": placebo,
        "family_stats": family_out,
        "shifted_windows": shifted,
        "computed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    out = run_dir / DIAGNOSTICS_DIR
    out.mkdir(exist_ok=True)
    (out / "screen_diagnostics.json").write_text(
        json.dumps(payload, indent=2, default=str)
    )
    (out / "diagnostics.md").write_text(render_diagnostics(payload))

    recorded: List[Dict[str, Any]] = []
    if record:
        rows = [
            (
                "placebo",
                placebo.get("real_percentile"),
                _placebo_line(placebo),
                placebo,
            ),
            (
                "family_stats",
                family_out.get("n_eff"),
                _family_line(family_out),
                family_out,
            ),
            (
                "shifted_windows",
                float(shifted["n_same_sign"]) if shifted.get("available") else None,
                _shifted_line(shifted),
                shifted,
            ),
        ]
        for kind, headline, summary, detail in rows:
            try:
                recorded.append(
                    ledger.record_diagnostic(
                        signal_id=signal_id,
                        family=family,
                        spec_hash=spec_hash,
                        kind=kind,
                        research_clock=spec.get("research_clock"),
                        headline=None if headline is None else float(headline),
                        summary=summary,
                        detail_json=json.dumps(detail, default=str),
                    )
                )
            except (
                Exception
            ) as exc:  # noqa: BLE001 — a log failure never fails a screen
                log.error("signal_diagnostics write failed (%s): %s", kind, exc)
    payload["recorded"] = recorded
    payload["artifact"] = str(out)
    return payload


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def _f(x: Any, fmt: str = ".4f") -> str:
    return "n/a" if x is None else format(x, fmt)


def _placebo_line(p: Dict[str, Any]) -> str:
    if not p.get("available"):
        return f"Placebo: n/a ({p.get('reason', 'unavailable')})."
    verdict = "clears" if p["beats_p95"] else "does not clear"
    return (
        f"Placebo: the real {p['statistic']} of {_f(p['real'])} sits at the "
        f"{_f(p['real_percentile'], '.1f')}th percentile of {p['n_reps']} placebo draws "
        f"(placebo mean {_f(p['placebo_mean'])}, 95th percentile {_f(p['placebo_p95'])}); "
        f"it {verdict} the placebo's 95th percentile."
    )


def _family_line(fam: Dict[str, Any]) -> str:
    if not fam.get("available"):
        return f"Family: n/a ({fam.get('reason', 'unavailable')})."
    n_bh = fam.get("n_family_specs_bh")
    parts = [
        f"Family `{fam['family']}`: {fam['n_specs_with_ic']} specs with a saved IC"
        + (f" (BH family size {n_bh})" if n_bh is not None else ""),
        f"effective number of tests n_eff {_f(fam['n_eff'], '.1f')}",
    ]
    ras = fam.get("ras", {})
    if ras.get("available"):
        mine = ras.get("this_spec") or {}
        parts.append(
            f"RAS (T {ras['T']}, δ {ras['delta']}): R̂ {_f(ras['R_hat'])}; this spec's IC "
            f"{_f(mine.get('theta_hat'))} → search-adjusted {_f(mine.get('search_adjusted'))}, "
            f"sub-Gaussian lower bound {_f(mine.get('subgaussian_lower'))} "
            "(≤ 0 is inconclusive)"
        )
    else:
        parts.append(f"RAS n/a ({ras.get('reason', 'unavailable')})")
    return "; ".join(parts) + ". Shown only: BH and DSR still count the ledger's specs."


def _shifted_line(s: Dict[str, Any]) -> str:
    if not s.get("available"):
        return f"Shifted windows: n/a ({s.get('reason', 'unavailable')})."
    return (
        f"Shifted windows: {s['n_same_sign']} of {s['n_windows']} keep the full-window sign; "
        f"NW t from {_f(s['tstat_min'], '.2f')} to {_f(s['tstat_max'], '.2f')} "
        f"(full window t {_f(s['full'].get('tstat'), '.2f')})."
    )


def render_diagnostics(payload: Dict[str, Any]) -> str:
    """Markdown section for the verdict / report (English, like ``verdict.md``)."""
    s = payload["shifted_windows"]
    lines = [
        "## Diagnostics (not trials; no verdict depends on them)",
        "",
        "*UP-23, owner decision DX43. Computed from the saved stages; recorded in "
        "`signal_diagnostics`, never in the signal ledger or a BH family.*",
        "",
        f"- {_placebo_line(payload['placebo'])}",
        f"- {_family_line(payload['family_stats'])}",
        f"- {_shifted_line(s)}",
    ]
    if s.get("available"):
        lines += [
            "",
            f"| window | start | end | mean {payload['gate_column']} | NW t | n |",
            "|---|---|---|---|---|---|",
            f"| full | {s['full']['start']} | {s['full']['end']} | {_f(s['full']['mean'])} | "
            f"{_f(s['full']['tstat'], '.2f')} | {s['full']['n_obs']} |",
        ]
        lines += [
            f"| {w['variant']} | {w['start']} | {w['end']} | {_f(w['mean'])} | "
            f"{_f(w['tstat'], '.2f')} | {w['n_obs']} |"
            for w in s["windows"]
        ]
    return "\n".join(lines) + "\n"


__all__ = ["DIAGNOSTICS_DIR", "diagnose_screen_run", "render_diagnostics"]
