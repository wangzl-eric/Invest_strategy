"""Keep a test's report in step with its notebook (WP-2.8 part 3, DX14 item 8).

``research_pack sync <notebook>`` runs on every save (the Jupyter post-save hook) and by hand.
It never touches the pre-registered record. It does two things:

* **Exploration addendum.** Cells below the ``## Exploration`` marker that carry the tag
  ``report`` are copied, with their outputs, into a clearly labelled post-hoc section at the
  end of ``report.md``. Untagged exploration stays in the notebook only. The verdict and
  every number above the addendum never change.
* **Replay edits.** If a cell above the marker no longer matches the generated replay, the
  edit is recorded in ``pack_state.json`` beside the run and reported. Numbers can only
  move through ``research_pack rerun``, which writes a new ``report.vN.md`` instead of
  rewriting the record; ``check`` refuses a commit while the replay section is edited.
"""

from __future__ import annotations

import base64
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import nbformat

from alpha_research.research_pack.report import manifest_rel
from alpha_research.research_pack.stages import StageStore
from alpha_research.research_pack.withheld import pack_folder
from core.paths import repo_root

REPORT_TAG = "report"
EXPLORE_MARK = "## Exploration"
BEGIN = "<!-- exploration addendum: begin -->"
END = "<!-- exploration addendum: end -->"
STATE = "pack_state.json"


@dataclass
class Pack:
    """Where one test's pack lives and how to regenerate its replay notebook."""

    kind: str  # quick_screen | conditional_screen | formal_review
    spec_dir: Path  # the folder holding notebook.ipynb and report.md
    store: StageStore
    template: Any  # the generated (clean) replay notebook


def resolve(nb: nbformat.NotebookNode, notebook: Optional[Path] = None) -> Pack:
    """The pack a notebook belongs to, from its ``research_pack`` metadata.

    The spec is found at its repo-relative path, or beside the notebook (where every pack
    keeps it) when the repo-relative path does not exist.
    """
    meta = nb.metadata.get("research_pack")
    if not meta:
        raise ValueError("not a research-pack notebook (no research_pack metadata)")
    kind, spec_rel = meta["test_type"], meta["spec_path"]
    spec_path = repo_root() / spec_rel
    if not spec_path.exists() and notebook is not None:
        spec_path = Path(notebook).parent / Path(spec_rel).name
    if kind == "quick_screen":
        from alpha_research.research_pack import notebook as nbk
        from alpha_research.signals.spec import load_signal_manifest
        from alpha_research.signals.store import run_dir

        m = load_signal_manifest(spec_path)
        store = StageStore(run_dir(m))
        template = nbk.screen_notebook(spec_rel, m, store.manifest())
    elif kind == "conditional_screen":
        from alpha_research.research_pack.condition_pack import (
            condition_notebook,
            condition_run_dir,
        )
        from alpha_research.signals.condition import load_condition_spec

        spec = load_condition_spec(spec_path)
        store = StageStore(condition_run_dir(spec))
        template = condition_notebook(spec_rel, spec, store.manifest())
    elif kind == "formal_review":
        from alpha_research.backtests.strategies.manifest import load_manifest
        from alpha_research.research_pack.review_pack import (
            review_notebook,
            review_run_dir,
        )

        run_id = meta["run_id"]
        store = StageStore(review_run_dir(run_id))
        template = review_notebook(
            spec_rel, run_id, load_manifest(spec_path), store.manifest()
        )
    else:
        raise ValueError(f"unknown test_type '{kind}'")
    home = pack_folder(spec_path) if kind == "quick_screen" else spec_path.parent
    return Pack(kind, home, store, template)


def explore_index(nb: nbformat.NotebookNode) -> int:
    """Index of the ``## Exploration`` markdown cell (everything above is the replay)."""
    for i, cell in enumerate(nb.cells):
        if cell.cell_type == "markdown" and cell.source.lstrip().startswith(
            EXPLORE_MARK
        ):
            return i
    raise ValueError("the notebook has no '## Exploration' cell")


def replay_edits(
    nb: nbformat.NotebookNode, template: nbformat.NotebookNode
) -> List[int]:
    """Indices of replay cells whose source differs from the generated replay."""
    k, t = explore_index(nb), explore_index(template)
    mine, theirs = nb.cells[:k], template.cells[:t]
    edited = [
        i
        for i, (a, b) in enumerate(zip(mine, theirs))
        if a.cell_type != b.cell_type or a.source.strip() != b.source.strip()
    ]
    edited += list(range(min(len(mine), len(theirs)), max(len(mine), len(theirs))))
    return edited


def _scrub(text: str) -> str:
    """No absolute local paths in a committed report (the repo is public)."""
    root = str(repo_root())
    text = text.replace(root, ".")
    return re.sub(r"/Users/[^/\s]+", "~", text)


def _outputs(cell, assets: Path, stem: str) -> List[str]:
    out: List[str] = []
    for j, o in enumerate(cell.get("outputs", [])):
        if o.output_type == "stream":
            if o.get("name") == "stderr":  # warnings and logs are not results
                continue
            out += ["```text", _scrub(o.text).rstrip(), "```"]
        elif o.output_type == "error":
            out += ["```text", _scrub(f"{o.ename}: {o.evalue}"), "```"]
        else:
            data = o.get("data", {})
            if "image/png" in data:
                name = f"{stem}_{j}.png"
                (assets / name).write_bytes(base64.b64decode(data["image/png"]))
                out.append(f"![{stem}](report_assets/{name})")
            elif "text/markdown" in data:
                out.append(_scrub(data["text/markdown"]))
            elif "text/plain" in data:
                out += ["```text", _scrub(data["text/plain"]).rstrip(), "```"]
    return out


def tagged(nb: nbformat.NotebookNode) -> List[int]:
    """Indices of the exploration cells tagged ``report``."""
    k = explore_index(nb)
    return [
        i
        for i, cell in enumerate(nb.cells[k + 1 :], start=k + 1)
        if REPORT_TAG in cell.get("metadata", {}).get("tags", [])
    ]


def addendum(nb: nbformat.NotebookNode, spec_dir: Path) -> Optional[str]:
    """The post-hoc section built from the exploration cells tagged ``report``."""
    k = explore_index(nb)
    assets = spec_dir / "report_assets"
    assets.mkdir(exist_ok=True)
    for old in assets.glob("exploration_*.png"):
        old.unlink()
    body: List[str] = []
    n = 0
    for i, cell in enumerate(nb.cells[k + 1 :], start=k + 1):
        if REPORT_TAG not in cell.get("metadata", {}).get("tags", []):
            continue
        n += 1
        if cell.cell_type == "markdown":
            body += [_scrub(cell.source), ""]
        else:
            body += ["```python", _scrub(cell.source).rstrip(), "```"]
            body += _outputs(cell, assets, f"exploration_{i}")
            body.append("")
    if not n:
        return None
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    head = [
        BEGIN,
        "## Exploration addendum (post-hoc)",
        "",
        f"> Added after the recorded run, from the {n} notebook cell(s) tagged `{REPORT_TAG}` "
        f"below the Exploration marker (synced {stamp}). **Not pre-registered:** nothing here "
        "changes the verdict or any number above. A finding worth testing becomes a new card "
        "(`python -m alpha_research.ideas fork …`), counted in the family's trials.",
        "",
    ]
    return "\n".join(head + body + [END, ""])


def with_addendum(report_text: str, block: Optional[str]) -> str:
    """``report_text`` with its addendum replaced by ``block`` (or removed)."""
    if BEGIN in report_text and END in report_text:
        i, j = report_text.index(BEGIN), report_text.index(END) + len(END)
        report_text = report_text[:i].rstrip("\n") + "\n" + report_text[j:].lstrip("\n")
    report_text = report_text.rstrip("\n") + "\n"
    return report_text + ("\n" + block if block else "")


def current_addendum(report: Path) -> Optional[str]:
    """The addendum block of an existing report, so a rebuild keeps it."""
    if not report.exists():
        return None
    text = report.read_text()
    if BEGIN not in text or END not in text:
        return None
    return text[text.index(BEGIN) : text.index(END) + len(END)] + "\n"


def exploration_cells(notebook: Path) -> Optional[List[Any]]:
    """The cells after the Exploration marker of an existing notebook (None if absent)."""
    notebook = Path(notebook)
    if not notebook.exists():
        return None
    nb = nbformat.read(notebook, as_version=4)
    try:
        k = explore_index(nb)
    except ValueError:
        return None
    return list(nb.cells[k + 1 :])


def splice_exploration(notebook: Path, cells: List[Any]) -> None:
    """Put the owner's exploration cells back under a rebuilt notebook's marker.

    A rebuild regenerates the replay section; it must never drop the owner's own work.
    """
    nb = nbformat.read(notebook, as_version=4)
    k = explore_index(nb)
    nb.cells = nb.cells[: k + 1] + list(cells)
    for cell in nb.cells:
        if cell.cell_type == "code":
            cell.outputs, cell.execution_count = [], None
    nbformat.write(nb, notebook)


def read_state(store: StageStore) -> Dict[str, Any]:
    path = store.run_dir / STATE
    return json.loads(path.read_text()) if path.exists() else {}


def sync(notebook: Path) -> Dict[str, Any]:
    """Refresh the report's exploration addendum and record replay edits."""
    notebook = Path(notebook)
    nb = nbformat.read(notebook, as_version=4)
    pack = resolve(nb, notebook)
    fp = pack.store.manifest()["fingerprint"]["id"]
    if nb.metadata["research_pack"].get("fingerprint") != fp:
        raise ValueError(
            f"{notebook.name} is for fingerprint {nb.metadata['research_pack'].get('fingerprint')}, "
            f"the saved stages are {fp}: rebuild the pack (research_pack build)"
        )
    edited = replay_edits(nb, pack.template)
    report = pack.spec_dir / "report.md"
    block = addendum(nb, pack.spec_dir)
    if report.exists():
        report.write_text(with_addendum(report.read_text(), block))
        from alpha_research.research_pack.home import (  # the card's one HTML report (G224, DX173)
            mdhtml,
        )

        mdhtml.refresh(report)
    state = {
        **read_state(pack.store),
        "notebook": manifest_rel(
            notebook
        ),  # a withheld pack lives outside the checkout
        "fingerprint": fp,
        "last_sync": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "replay_edited_cells": edited,
        "addendum_cells": len(tagged(nb)),
    }
    (pack.store.run_dir / STATE).write_text(json.dumps(state, indent=2) + "\n")
    return {
        "notebook": state["notebook"],
        "fingerprint": fp,
        "addendum": block is not None,
        "replay_edited_cells": edited,
        "next": (
            "replay section edited: numbers move only through "
            "`python -m alpha_research.research_pack rerun <spec>`"
            if edited
            else None
        ),
    }


__all__ = [
    "BEGIN",
    "END",
    "Pack",
    "addendum",
    "current_addendum",
    "explore_index",
    "exploration_cells",
    "splice_exploration",
    "read_state",
    "replay_edits",
    "resolve",
    "sync",
    "tagged",
    "with_addendum",
]
