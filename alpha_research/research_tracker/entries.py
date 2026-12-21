"""Read, check and render the research tracker (G220, DX172).

Two sources make the history, and no PR edits a file another PR edits:

- ``alpha_research/research/STRATEGY_TRACKER.md``: everything up to 2026-12-21, frozen. Its SHA-256 is pinned
  here, so the unit suite (which runs on every PR) refuses any change to it.
- ``alpha_research/research/tracker/<date>_<item>_<branch>.md``: one file per PR, holding one or
  more entries in the old format (``### date — title``, bullets, a ``- Status:`` line).

The chronological view is rendered on demand (``render``) into a git-ignored folder; it is never committed.
"""

from __future__ import annotations

import dataclasses
import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence

HISTORY = "alpha_research/research/STRATEGY_TRACKER.md"
ENTRY_DIR = "alpha_research/research/tracker"
RENDER_DIR = "data/research_tracker"  # git-ignored
RENDER_FILE = f"{RENDER_DIR}/STRATEGY_TRACKER.md"
FROZEN_ON = "2026-12-21"
# The frozen history. A change to the file changes this hash and fails `check` (and the unit test).
HISTORY_SHA256 = "93adcdcb8dc7aafdf0172a83109b47b2ec08dd24ef4f08725cb356f8cabf5c8f"

ENTRY_NAME = re.compile(
    r"^(20\d\d-\d\d-\d\d)_([A-Z][A-Za-z0-9.-]*)_([a-z0-9][a-z0-9-]*)\.md$"
)
HEAD = re.compile(r"^### (20\d\d-\d\d-\d\d)\b[^\n]*$", re.M)
ENTRY_HEAD = re.compile(r"^### (20\d\d-\d\d-\d\d) [—-] \S")
SECTION = re.compile(r"^## (.+)$", re.M)
FRONT = re.compile(r"\A---\n(.*?)\n---\n", re.S)
STATUS = re.compile(r"^- \*{0,2}Status:", re.M)
ALLOWED_EXTRA = {"README.md"}


@dataclasses.dataclass(frozen=True)
class Entry:
    date: str  # YYYY-MM-DD
    heading: str  # the heading line without "### "
    body: str
    section: str  # "" when none
    path: str  # the file it lives in, repo-relative
    order: int  # position in its file

    @property
    def text(self) -> str:
        return f"### {self.heading}\n{self.body}".rstrip() + "\n"


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def front_matter(text: str) -> Dict[str, str]:
    m = FRONT.match(text)
    out: Dict[str, str] = {}
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                out[k.strip()] = v.strip()
    return out


def parse(text: str, path: str, section: str = "") -> List[Entry]:
    """Every dated ``###`` entry of a file; the section is the nearest ``##`` above (history) or the front
    matter's ``section`` (entry files)."""
    sections = [(m.start(), m.group(1).strip()) for m in SECTION.finditer(text)]
    heads = list(HEAD.finditer(text))
    out = []
    for n, h in enumerate(heads):
        end = heads[n + 1].start() if n + 1 < len(heads) else len(text)
        body = re.split(r"^#{1,3} ", text[h.end() : end], maxsplit=1, flags=re.M)[0]
        above = [name for pos, name in sections if pos < h.start()]
        out.append(
            Entry(
                h.group(1),
                h.group(0)[4:],
                body.strip("\n"),
                above[-1] if above else section,
                path,
                n,
            )
        )
    return out


def entry_paths(paths: Iterable[str]) -> List[str]:
    """The entry files among repo-relative paths, sorted."""
    pre = ENTRY_DIR + "/"
    return sorted(
        p
        for p in paths
        if p.startswith(pre)
        and "/" not in p[len(pre) :]
        and ENTRY_NAME.match(p[len(pre) :])
    )


def from_texts(files: Dict[str, str]) -> List[Entry]:
    """All entries, from ``{repo-relative path: text}`` holding the history and any entry files."""
    out = parse(files.get(HISTORY, ""), HISTORY)
    for p in entry_paths(files):
        text = files[p]
        out += parse(
            FRONT.sub("", text, count=1), p, front_matter(text).get("section", "")
        )
    return out


def read(root: Path) -> Dict[str, str]:
    files = {}
    hist = root / HISTORY
    if hist.exists():
        files[HISTORY] = hist.read_text(encoding="utf-8")
    d = root / ENTRY_DIR
    if d.is_dir():
        for f in d.iterdir():
            files[f"{ENTRY_DIR}/{f.name}"] = (
                f.read_text(encoding="utf-8") if f.is_file() else ""
            )
    return files


def chronological(entries: Sequence[Entry]) -> List[Entry]:
    """Newest day first; inside a day the entry files (by name) before the history (in file order)."""
    return sorted(
        entries,
        key=lambda e: (
            [-int(x) for x in e.date.split("-")],
            e.path == HISTORY,
            e.path,
            e.order,
        ),
    )


# --------------------------------------------------------------------------- check


def check_entry_file(name: str, text: str) -> List[str]:
    """Problems of one entry file (``name`` is the file name)."""
    where = f"{ENTRY_DIR}/{name}"
    m = ENTRY_NAME.match(name)
    if not m:
        return [
            f"{where}: the name must be <YYYY-MM-DD>_<ITEM>_<branch>.md "
            "(e.g. 2026-12-21_G220_rf-team-g220-tracker-entries.md)"
        ]
    day, item, _ = m.groups()
    problems = []
    rest = FRONT.sub("", text, count=1)
    before = rest.split("\n### ", 1)[0] if not rest.startswith("### ") else ""
    if before.strip():
        problems.append(
            f"{where}: text before the first `### ` entry (only a front matter may come first)"
        )
    for line in rest.splitlines():
        if re.match(r"^#{1,2} ", line):
            problems.append(
                f"{where}: a `#` or `##` heading ({line[:60]!r}); entries use `###` only"
            )
    entries = parse(rest, where)
    if not entries:
        return problems + [f"{where}: no entry (`### {day} — <item>: <what> (<who>)`)"]
    if entries[0].date != day:
        problems.append(
            f"{where}: the first entry is dated {entries[0].date}, the file name {day}"
        )
    if item not in entries[0].heading:
        problems.append(f"{where}: the first entry's heading does not name {item}")
    for e in entries:
        if not ENTRY_HEAD.match("### " + e.heading):
            problems.append(
                f"{where}: heading {e.heading[:60]!r} must read `### YYYY-MM-DD — ...`"
            )
        if not STATUS.search(e.body):
            problems.append(
                f"{where}: entry {e.heading[:60]!r} has no `- Status:` line"
            )
    return problems


def check(root: Path, paths: Sequence[str] = ()) -> List[str]:
    """Every problem: the frozen history changed, an entry file malformed or misplaced, a rendered file
    committed. ``paths`` are files a commit touches (pre-commit); any under the render folder is refused.
    """
    problems = []
    hist = root / HISTORY
    if not hist.exists():
        problems.append(
            f"{HISTORY} is missing (it is the frozen history; never delete it)"
        )
    elif sha256(hist.read_text(encoding="utf-8")) != HISTORY_SHA256:
        problems.append(
            f"{HISTORY} changed. It is frozen since {FROZEN_ON} (G220, DX172): write a new entry file with "
            "`python -m alpha_research.research_tracker new`, or move a branch's lines with `migrate-branch`"
        )
    d = root / ENTRY_DIR
    if d.is_dir():
        for f in sorted(d.iterdir()):
            if f.name in ALLOWED_EXTRA:
                continue
            if f.is_dir():
                problems.append(f"{ENTRY_DIR}/{f.name}: no folders in the entry folder")
                continue
            problems += check_entry_file(f.name, f.read_text(encoding="utf-8"))
    for p in paths:
        if p.startswith(RENDER_DIR + "/"):
            problems.append(
                f"{p}: the rendered view is never committed (render it with `make tracker`)"
            )
    return problems


# --------------------------------------------------------------------------- render


def render(entries: Sequence[Entry], now: Optional[datetime] = None) -> str:
    now = now or datetime.now(timezone.utc)
    n_files = len({e.path for e in entries if e.path != HISTORY})
    out = [
        "# Strategy tracker — one chronological view",
        "",
        f"> Rendered {now:%Y-%m-%d %H:%M} UTC by `python -m alpha_research.research_tracker render` from the frozen "
        f"`{HISTORY}` (to {FROZEN_ON}) and {n_files} entry files under `{ENTRY_DIR}/`. Do not edit this file: "
        "it is not committed and is written again on every render. Newest day first. The tables of the old "
        "file (status legend, pipeline, gates, next steps) are in the frozen file.",
        "",
    ]
    day = None
    for e in chronological(entries):
        if e.date != day:
            out += [f"## {e.date}", ""]
            day = e.date
        out.append(f"### {e.heading}")
        where = e.path if e.path != HISTORY else "STRATEGY_TRACKER.md (frozen)"
        out.append(f"*{(e.section + ' · ') if e.section else ''}{where}*")
        if e.body.strip():
            out.append(e.body.rstrip())
        out.append("")
    return "\n".join(out)


def filtered(entries: Sequence[Entry], since: str = "", grep: str = "") -> List[Entry]:
    pat = re.compile(grep, re.I) if grep else None
    return [
        e
        for e in entries
        if (not since or e.date >= since)
        and (pat is None or pat.search(e.heading + "\n" + e.body))
    ]


# --------------------------------------------------------------------------- new


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "session"


def new_entry(day: str, item: str, session: str, title: str, section: str = "") -> str:
    front = f"---\nsection: {section}\n---\n\n" if section else ""
    return (
        f"{front}### {day} — {item}: {title} (researcher session {session})\n"
        "- What changed or was discussed, and why\n"
        '- Files: (or "discussion only")\n'
        "- Status: IN PROGRESS\n"
    )


def entry_name(day: str, item: str, tag: str) -> str:
    """``<date>_<item>_<tag>.md``; the tag is the branch name by default, unique among open PRs."""
    return f"{day}_{item.split('/')[0]}_{slug(tag)}.md"
