"""A recorded screen whose numbers stay off the public repo (G262; exchange terms).

A spec folder that holds ``WITHHELD.md`` (why, where the pack is, who can open it) keeps its pack, the notebook,
report, fail test and figures, in ``<run folder>/pack/``, outside git. Every committed surface shows the verdict and
:data:`NOTE`: the card's ``*screen:*`` line, ``RESEARCH_INDEX.md`` and the home page's link. The marker is committed
before the run. Screens only: a condition test with the marker is refused, so nothing is written by mistake.
"""

from __future__ import annotations

from pathlib import Path

MARKER = "WITHHELD.md"
NOTE = "numbers kept on the owner's computer (exchange terms)"
#: files a pack writes; none may stand in a marked spec folder
PACK_FILES = (
    "report.md",
    "report.v*.md",
    "notebook.ipynb",
    "failtest.md",
    "failtest.json",
    "report_assets",
)


def is_withheld(spec_dir: Path | str) -> bool:
    return (Path(spec_dir) / MARKER).is_file()


def pack_folder(spec_path: Path | str) -> Path:
    """Where the pack of a screen spec lives: beside the spec, or under its run folder when the folder is marked."""
    spec_path = Path(spec_path)
    if not is_withheld(spec_path.parent):
        return spec_path.parent
    from alpha_research.signals.spec import load_signal_manifest
    from alpha_research.signals.store import run_dir

    return run_dir(load_signal_manifest(spec_path)) / "pack"


def leaked(spec_dir: Path | str) -> list:
    """Pack files standing in a marked spec folder (they would be committed)."""
    spec_dir = Path(spec_dir)
    if not is_withheld(spec_dir):
        return []
    return sorted(p.name for pattern in PACK_FILES for p in spec_dir.glob(pattern))
