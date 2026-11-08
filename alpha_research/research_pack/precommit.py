"""Pre-commit guard for research packs (WP-2.8 part 3, DX14 item 8).

    python -m alpha_research.research_pack.precommit <staged files...>

For every staged research-pack notebook: strip outputs and execution counts (the
committed copy is the clean replay; outputs live in the executed copy beside the run and
in the report's addendum). Then, for every pack touched by the commit (its notebook,
``report.md``, a ``report.vN.md``, its ``failtest.md`` / ``failtest.json``, or the spec
it was built from — ``signal.yaml``, ``condition.yaml``, or a pool ``manifest.yaml``, whose
every recorded run's pack is checked), run ``research_pack check``: the commit is refused
when the notebook and report fingerprints disagree with the stages, the replay section
was edited, or the report or fail test predates the spec's current thesis (DX16). A pack
whose stages are not on this machine is reported as SKIP; a spec not yet run (no pack)
is ignored.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import List, Optional, Tuple

PACK_FILE = re.compile(
    r"(^|/)(notebook\.ipynb|report(\.v\d+)?\.md|failtest\.(md|json)"
    r"|signal\.yaml|condition\.yaml|manifest\.yaml)$"
)


def pack_notebooks(path: Path) -> List[Path]:
    """The research-pack notebooks a staged file belongs to (none for an unrun spec)."""
    if path.name == "manifest.yaml" and path.parent.parent.name == "pool":
        return sorted(path.parent.glob("runs/*/notebook.ipynb"))
    nb = path.parent / "notebook.ipynb"
    return [nb] if nb.exists() else []


def strip(path: Path) -> bool:
    """Remove outputs from a research-pack notebook; True if the file changed."""
    import nbformat

    nb = nbformat.read(path, as_version=4)
    if "research_pack" not in nb.metadata:
        return False
    changed = False
    for cell in nb.cells:
        if cell.cell_type == "code" and (cell.outputs or cell.execution_count):
            cell.outputs, cell.execution_count = [], None
            changed = True
    for key in ("replay_verified", "executed_at"):
        if nb.metadata["research_pack"].pop(key, None) is not None:
            changed = True
    if changed:
        nbformat.write(nb, path)
    return changed


def pack_of(path: Path) -> Optional[Tuple[Path, Optional[str]]]:
    """(spec path, review run id) of the pack whose notebook (or a file beside it) is staged."""
    nb_path = path.parent / "notebook.ipynb"
    if not nb_path.exists():
        return None
    meta = json.loads(nb_path.read_text()).get("metadata", {}).get("research_pack")
    if not meta:
        return None
    if meta["test_type"] == "formal_review":
        # the pool manifest two levels up: pool/<id>/runs/<run_id>/
        return path.parent.parent.parent / "manifest.yaml", meta.get("run_id")
    return Path(meta["spec_path"]), None


def main(argv: Optional[List[str]] = None) -> int:
    from alpha_research.research_pack.build import check_any

    files = [Path(f) for f in (argv if argv is not None else sys.argv[1:])]
    files = [f for f in files if PACK_FILE.search(f.as_posix()) and f.exists()]
    rc = 0
    for f in files:
        if f.name == "notebook.ipynb" and strip(f):
            print(f"stripped outputs: {f} (re-add it)")
            rc = 1
    seen = set()
    for nb in [n for f in files for n in pack_notebooks(f)]:
        target = pack_of(nb)
        if target is None or target in seen:
            continue
        f = nb
        seen.add(target)
        spec, run = target
        try:
            out = check_any(spec, run=run)
        except FileNotFoundError as exc:
            print(f"SKIP {f.parent}: {exc}")
            continue
        if not out["ok"] and any("no saved stages" in p for p in out["problems"]):
            print(f"SKIP {f.parent}: stages not on this machine")
            continue
        if not out["ok"]:
            rc = 1
            print(f"FAIL {f.parent}: " + "; ".join(out["problems"]))
    return rc


if __name__ == "__main__":
    sys.exit(main())
