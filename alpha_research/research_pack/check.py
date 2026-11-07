"""Prove a test's notebook, report, saved stages and ledger row agree (WP-2.8, DX14).

``check`` compares the fingerprint written into ``report.md``, the clean
``notebook.ipynb`` and the stage manifest; confirms the executed notebook replayed
without a failed stage check; and confirms the ledger has a row for the spec with the
same verdict and primary statistic (the signal ledger for quick and conditional screens).
Anything that disagrees is listed, never fixed.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any, Dict, List

from alpha_research.research_pack.stages import StageStore

_TAG = re.compile(r"research-pack fingerprint: (\w+)")


def pack_problems(spec_dir: Path, store: StageStore, fp: str) -> List[str]:
    """Report, clean notebook and executed notebook against the stage fingerprint."""
    problems: List[str] = []
    report = spec_dir / "report.md"
    if not report.exists():
        problems.append("report.md missing")
    else:
        text = report.read_text()
        m = _TAG.search(text.splitlines()[0] if text else "")
        if not m or m.group(1) != fp:
            problems.append(
                f"report.md fingerprint {m.group(1) if m else 'missing'} != stages {fp}"
            )

    clean = spec_dir / "notebook.ipynb"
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
        else:
            problems += notebook_problems(clean)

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
    return problems


def notebook_problems(path: Path) -> List[str]:
    """The committed notebook must be clean and its replay section untouched."""
    import nbformat

    from alpha_research.research_pack.sync import replay_edits, resolve

    nb = nbformat.read(path, as_version=4)
    out: List[str] = []
    if any(c.cell_type == "code" and c.get("outputs") for c in nb.cells):
        out.append(f"{path.name} has outputs: strip them (pre-commit does)")
    try:
        edited = replay_edits(nb, resolve(nb, path).template)
    except Exception as exc:  # noqa: BLE001 — report, don't crash
        return out + [f"{path.name}: replay section unreadable ({exc})"]
    if edited:
        out.append(
            f"{path.name}: replay cells {edited} edited — numbers move only through "
            "`research_pack rerun` (a new report.vN.md), never by editing the record"
        )
    return out


def _result(
    spec_id: str, rec: Dict[str, Any], verdict: str, problems: List[str], store=None
):
    notes: List[str] = []
    if store is not None:
        from alpha_research.research_pack.rerun import held

        notes = [
            f"re-run v{h['version']}: verdict {h['verdict_recorded']} → {h['verdict_rerun']} "
            "held for the owner's sign-off"
            for h in held(store)
        ]
    return {
        "notes": notes,
        "ok": not problems,
        "signal_id": spec_id,
        "fingerprint": rec["fingerprint"]["id"],
        "verdict": verdict,
        "provenance": rec["provenance"],
        "problems": problems,
    }


def check_screen(spec_path: Path, *, ledger=None) -> Dict[str, Any]:
    from alpha_research.signals.spec import load_signal_manifest
    from alpha_research.signals.store import run_dir

    spec_path = Path(spec_path)
    manifest = load_signal_manifest(spec_path)
    store = StageStore(run_dir(manifest))
    try:
        rec = store.manifest()
    except FileNotFoundError:
        return {"ok": False, "problems": [f"no saved stages for {manifest.signal_id}"]}
    fp = rec["fingerprint"]["id"]
    problems: List[str] = []
    if rec["spec_hash"] != manifest.spec_hash():
        problems.append(
            "signal.yaml changed since the recorded run (spec hash differs)"
        )
    problems += pack_problems(spec_path.parent, store, fp)
    verdict = store.get("06_verdict", "verdict")["verdict"]
    primary = store.get("04_eval", "battery")["primary"].get("mean")
    if verdict != "PROVISIONAL":
        problems += _ledger_problems(
            manifest.family, manifest.spec_hash(), verdict, primary, ledger
        )
    return _result(manifest.signal_id, rec, verdict, problems, store)


def check_condition(spec_path: Path, *, ledger=None) -> Dict[str, Any]:
    from alpha_research.research_pack.condition_pack import condition_run_dir
    from alpha_research.signals.condition import load_condition_spec

    spec_path = Path(spec_path)
    spec = load_condition_spec(spec_path)
    store = StageStore(condition_run_dir(spec))
    try:
        rec = store.manifest()
    except FileNotFoundError:
        return {"ok": False, "problems": [f"no saved stages for {spec.condition_id}"]}
    fp = rec["fingerprint"]["id"]
    problems: List[str] = []
    if rec["spec_hash"] != spec.spec_hash():
        problems.append(
            "condition.yaml changed since the recorded run (spec hash differs)"
        )
    problems += pack_problems(spec_path.parent, store, fp)
    verdict = store.get("06_verdict", "verdict")["verdict"]
    delta = store.get("04_eval", "battery")["primary"].get("delta")
    if verdict != "PROVISIONAL":
        problems += _ledger_problems(
            spec.family, spec.spec_hash(), verdict, delta, ledger
        )
    return _result(spec.condition_id, rec, verdict, problems, store)


def _ledger_problems(
    family: str, spec_hash: str, verdict: str, primary: Any, ledger
) -> List[str]:
    from alpha_research.signals.ledger import SignalLedger

    try:
        rows = (ledger or SignalLedger()).family_summary(family)
    except Exception as exc:  # noqa: BLE001 — report, don't crash
        return [f"ledger unreadable: {type(exc).__name__}: {exc}"]
    rows = rows[rows["spec_hash"] == spec_hash] if len(rows) else rows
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
        out.append(f"ledger primary {ic} != stages {primary}")
    return out


__all__ = ["check_condition", "check_screen", "notebook_problems", "pack_problems"]
