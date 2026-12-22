"""Prove a test's notebook, report, saved stages and ledger row agree (WP-2.8, DX14).

``check`` compares the fingerprint written into ``report.md``, the clean
``notebook.ipynb`` and the stage manifest; confirms the executed notebook replayed
without a failed stage check; and confirms the ledger has a row for the spec with the
same verdict and primary statistic (the signal ledger for quick and conditional screens).

For a spec that states a thesis (DX16) it also confirms the report and ``failtest.json``
were built from the spec's *current* thesis (by digest) and from this run, and that the
report links the fail test. The thesis is outside the spec hash, so without this a pack
built before its thesis was written or sharpened would still pass.
Anything that disagrees is listed, never fixed.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any, Dict, List

from alpha_research.research_pack.stages import StageStore
from alpha_research.research_pack.withheld import leaked, pack_folder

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


def thesis_problems(spec_dir: Path, thesis, fp: str) -> List[str]:
    """The report and fail test reflect the spec's current thesis (DX16).

    A spec without a thesis is left to ``scripts/check_strategy_thesis.py`` and the
    trial commands, which refuse it; here there is nothing to compare.
    """
    from alpha_research.signals.thesis import THESIS_TAG_RE, thesis_digest

    if thesis is None:
        return []
    want = thesis_digest(thesis)
    fix = "rebuild the pack (`research_pack build <spec> --no-execute`)"
    problems: List[str] = []
    report = spec_dir / "report.md"
    if report.exists():
        text = report.read_text()
        m = THESIS_TAG_RE.search(text)
        if not m or m.group(1) != want:
            problems.append(
                f"report.md thesis {m.group(1) if m else 'missing'} != spec thesis {want}: {fix}"
            )
        elif "(failtest.md)" not in text:
            problems.append(f"report.md does not link failtest.md: {fix}")
    ft = spec_dir / "failtest.json"
    if not ft.exists() or not (spec_dir / "failtest.md").exists():
        problems.append(f"fail test missing (failtest.md / failtest.json): {fix}")
    else:
        rec = json.loads(ft.read_text())
        if rec.get("fingerprint") != fp:
            problems.append(
                f"failtest.json fingerprint {rec.get('fingerprint')} != stages {fp}: {fix}"
            )
        if rec.get("thesis") != want:
            problems.append(
                f"failtest.json thesis {rec.get('thesis', 'missing')} != spec thesis {want}: {fix}"
            )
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
    home = pack_folder(spec_path)
    problems += pack_problems(home, store, fp)
    problems += thesis_problems(home, manifest.thesis, fp)
    problems += [
        f"WITHHELD.md: {name} stands in the spec folder and would be committed"
        for name in leaked(spec_path.parent)
    ]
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
    problems += thesis_problems(spec_path.parent, spec.thesis, fp)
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


__all__ = [
    "check_condition",
    "check_screen",
    "notebook_problems",
    "pack_problems",
    "thesis_problems",
]
