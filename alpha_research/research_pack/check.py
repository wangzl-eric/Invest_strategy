"""Prove a test's notebook, report, saved stages and ledger row agree (WP-2.8, DX14).

``check`` compares the fingerprint written into ``report.md``, the clean
``notebook.ipynb`` and the stage manifest; confirms the executed notebook replayed
without a failed stage check; and confirms the signal ledger has a row for the spec
with the same verdict and primary IC. Anything that disagrees is listed, never fixed.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any, Dict, List

from alpha_research.research_pack.stages import StageStore
from alpha_research.signals.spec import load_signal_manifest
from alpha_research.signals.store import run_dir

_TAG = re.compile(r"research-pack fingerprint: (\w+)")


def check_screen(spec_path: Path, *, ledger=None) -> Dict[str, Any]:
    spec_path = Path(spec_path)
    manifest = load_signal_manifest(spec_path)
    problems: List[str] = []
    store = StageStore(run_dir(manifest))
    try:
        rec = store.manifest()
    except FileNotFoundError:
        return {"ok": False, "problems": [f"no saved stages for {manifest.signal_id}"]}
    fp = rec["fingerprint"]["id"]
    if rec["spec_hash"] != manifest.spec_hash():
        problems.append(
            "signal.yaml changed since the recorded run (spec hash differs)"
        )

    report = spec_path.parent / "report.md"
    if not report.exists():
        problems.append("report.md missing")
    else:
        m = _TAG.search(
            report.read_text().splitlines()[0] if report.read_text() else ""
        )
        if not m or m.group(1) != fp:
            problems.append(
                f"report.md fingerprint {m.group(1) if m else 'missing'} != stages {fp}"
            )

    clean = spec_path.parent / "notebook.ipynb"
    if not clean.exists():
        problems.append("notebook.ipynb missing")
    else:
        meta = (
            json.loads(clean.read_text()).get("metadata", {}).get("research_pack", {})
        )
        if meta.get("fingerprint") != fp:
            problems.append(
                f"notebook.ipynb fingerprint {meta.get('fingerprint')} != stages {fp}"
            )

    executed = store.run_dir / "notebook.executed.ipynb"
    if not executed.exists():
        problems.append("executed notebook missing (replay not run)")
    else:
        meta = (
            json.loads(executed.read_text())
            .get("metadata", {})
            .get("research_pack", {})
        )
        if meta.get("fingerprint") != fp or not meta.get("replay_verified"):
            problems.append("executed notebook did not verify this fingerprint")

    verdict = store.get("06_verdict", "verdict")["verdict"]
    primary = store.get("04_eval", "battery")["primary"].get("mean")
    if verdict != "PROVISIONAL":
        problems += _ledger_problems(manifest, verdict, primary, ledger)
    return {
        "ok": not problems,
        "signal_id": manifest.signal_id,
        "fingerprint": fp,
        "verdict": verdict,
        "provenance": rec["provenance"],
        "problems": problems,
    }


def _ledger_problems(manifest, verdict: str, primary: Any, ledger) -> List[str]:
    from alpha_research.signals.ledger import SignalLedger

    try:
        rows = (ledger or SignalLedger()).family_summary(manifest.family)
    except Exception as exc:  # noqa: BLE001 — report, don't crash
        return [f"ledger unreadable: {type(exc).__name__}: {exc}"]
    rows = rows[rows["spec_hash"] == manifest.spec_hash()] if len(rows) else rows
    if not len(rows):
        return ["no ledger row for this spec"]
    row = rows.iloc[0]  # newest
    out = []
    if row["verdict"] != verdict:
        out.append(f"ledger verdict {row['verdict']} != stages {verdict}")
    ic = row.get("ic_mean")
    if (
        primary is not None
        and ic is not None
        and not math.isclose(float(ic), float(primary), rel_tol=1e-9)
    ):
        out.append(f"ledger IC {ic} != stages {primary}")
    return out


__all__ = ["check_screen"]
