"""Move an open branch's added lines of the frozen tracker into an entry file (G220, DX172).

Run in a checkout of the branch (HEAD = the branch):

    python -m alpha_research.research_tracker migrate-branch [--base origin/main] [--commit]

It reads what the branch added to ``STRATEGY_TRACKER.md`` since it left ``--base`` (the file at the merge
base against the file on the branch, entry by entry), writes those entries to ``alpha_research/research/tracker/<date>_<item>_<branch>.md``, and puts
the base's ``STRATEGY_TRACKER.md`` back, so merging the base afterwards does not touch the tracker.

- ``### date — ...`` blocks the branch added become entries, as written; the section is the ``##`` above them.
- Lines added inside an older entry (a "same day" bullet) become an entry of their own that names the
  older one.
- The one-line ``# date: ...`` comments at the top are summaries of those entries and are dropped; when the
  branch added a comment and no entry, the comment becomes the entry.
- A branch that deleted or changed tracker lines is refused: that needs a hand.
- The file is named after the first new entry: ``<its date>_<its item>_<branch name>.md``.
"""

from __future__ import annotations

import dataclasses
import re
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from alpha_research.research_tracker import entries as en

COMMENT = re.compile(r"^# (20\d\d-\d\d-\d\d):?\s*(.*)$")
ITEM = re.compile(r"\b(G\d+[a-z]?|IDEA-\d+|[A-Z]{2,}-[A-Z]?\d+(?:\.\d+)?)\b")


class MigrateError(RuntimeError):
    pass


@dataclasses.dataclass
class Plan:
    name: str  # entry file name
    text: str  # entry file content
    dropped: List[str]  # header comments not kept
    n_entries: int


def _git(root: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    if done.returncode != 0:
        raise MigrateError(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout


def current_branch(root: Path) -> str:
    """The checked-out branch; ``HEAD`` when detached, ``""`` outside git."""
    try:
        return _git(root, "rev-parse", "--abbrev-ref", "HEAD").strip()
    except MigrateError:
        return ""


def branch_tag(branch: str, tag: str = "") -> str:
    """The last part of an entry file's name: the last segment of ``tag`` when given, else of the branch.

    A detached HEAD has no branch name (``git rev-parse --abbrev-ref`` says ``HEAD``): refused, or every
    detached checkout would write ``..._head.md`` and two PRs could pick the same name.
    """
    if tag:
        return en.slug(tag.rsplit("/", 1)[-1])
    if branch in ("", "HEAD"):
        raise MigrateError(
            "no branch name (detached HEAD): pass --tag <the PR's branch name>"
        )
    return en.slug(branch.rsplit("/", 1)[-1])


@dataclasses.dataclass
class _Block:
    heading: str  # the full "### date ..." line
    lines: List[str]  # body lines, blank lines dropped
    section: str
    start: int  # position in the file


def _blocks(text: str) -> Tuple[List[_Block], List[str]]:
    """The dated entries of a tracker text and the lines outside them (both without blank lines)."""
    sections = [(m.start(), m.group(1).strip()) for m in en.SECTION.finditer(text)]
    heads = list(en.HEAD.finditer(text))
    blocks, spans = [], []
    for n, h in enumerate(heads):
        end = heads[n + 1].start() if n + 1 < len(heads) else len(text)
        body = re.split(r"^#{1,3} ", text[h.end() : end], maxsplit=1, flags=re.M)[0]
        above = [name for pos, name in sections if pos < h.start()]
        blocks.append(
            _Block(
                h.group(0),
                [x for x in body.splitlines() if x.strip()],
                above[-1] if above else "",
                h.start(),
            )
        )
        spans.append((h.start(), h.end() + len(body)))
    rest, pos = [], 0
    for a, b in spans:
        rest.append(text[pos:a])
        pos = b
    rest.append(text[pos:])
    return blocks, [x for x in "".join(rest).splitlines() if x.strip()]


def _extra(base: List[str], branch: List[str]) -> Optional[List[str]]:
    """The lines of ``branch`` beyond ``base`` when ``base`` is a subsequence of it (else ``None``)."""
    out, k = [], 0
    for line in branch:
        if k < len(base) and line == base[k]:
            k += 1
        else:
            out.append(line)
    return out if k == len(base) else None


def _comments(rest: List[str]) -> List[str]:
    """The ``# date: ...`` header lines (above the first ``##`` section)."""
    out = []
    for line in rest:
        if line.startswith("## "):
            break
        if COMMENT.match(line):
            out.append(line)
    return out


def plan(old: str, new: str, branch: str = "", item: str = "", tag: str = "") -> Plan:
    """What ``migrate-branch`` writes, from the tracker at the merge base and on the branch.

    Entries are matched by their heading line, so the answer does not depend on how a diff aligns
    repeated lines such as ``- Status: COMPLETE``."""
    old_blocks, old_rest = _blocks(old)
    new_blocks, new_rest = _blocks(new)
    pool: Dict[str, List[_Block]] = {}
    for b in old_blocks:
        pool.setdefault(b.heading, []).append(b)
    found: List[
        Tuple[int, str, List[str], bool]
    ] = []  # (position, section, lines, is a new entry)
    for b in new_blocks:
        if pool.get(b.heading):
            was = pool[b.heading].pop(0)
            extra = _extra(was.lines, b.lines)
            if extra is None:
                raise MigrateError(
                    f"the branch changed lines of the entry {b.heading[:80]!r}; move them by hand"
                )
            if extra:
                head = (
                    f"### {b.heading[4:14]} — added to the entry {b.heading[4:].split(' — ', 1)[-1]!r} "
                    "of the frozen STRATEGY_TRACKER.md"
                )
                found.append((b.start, b.section, [head, *extra], False))
        else:
            found.append((b.start, b.section, [b.heading, *b.lines], True))
    gone = [b.heading for bs in pool.values() for b in bs]
    if gone:
        raise MigrateError(
            f"the branch removed {len(gone)} entries (first: {gone[0][:80]!r}); move them by hand"
        )
    old_c, new_c = _comments(old_rest), _comments(new_rest)
    added_c = list(new_c)
    for c in old_c:
        if c in added_c:
            added_c.remove(c)
    outside_old = [x for x in old_rest if x not in old_c]
    outside_new = [x for x in new_rest if x not in new_c]
    if outside_old != outside_new:
        changed = next(
            (a for a, b in zip(outside_new, outside_old) if a != b),
            (outside_new or outside_old)[-1],
        )
        raise MigrateError(
            f"the branch changed lines outside the dated entries (near {changed[:80]!r}); move them by hand"
        )
    dropped = list(added_c)
    if not found and added_c:
        for c in added_c:
            d, t = COMMENT.match(c).groups()
            found.append(
                (
                    0,
                    "",
                    [
                        f"### {d} — {t}",
                        "- Status: COMPLETE (moved from the tracker's header line)",
                    ],
                    True,
                )
            )
        dropped = []
    if not found:
        raise MigrateError("the branch added no tracker lines: nothing to move")
    found.sort(key=lambda f: f[0])
    first = next((f for f in found if f[3]), found[0])
    found.remove(first)
    found.insert(0, first)  # the file is named after it, and the check wants it first
    texts = []
    for _, _, lines, _ in found:
        if not any(en.STATUS.match(x) for x in lines):
            lines = [
                *lines,
                "- Status: see the entry above (moved from STRATEGY_TRACKER.md by migrate-branch)",
            ]
        texts.append("\n".join(lines))
    head = first[2][0]
    day = en.HEAD.match(head).group(1)
    if not item:
        m = ITEM.search(head[14:])
        item = m.group(1) if m else ""
    if not item:
        raise MigrateError(f"no item id in {head[:80]!r}; pass --item")
    tag = branch_tag(branch, tag)
    section = first[1]
    front = f"---\nsection: {section}\n---\n\n" if section else ""
    return Plan(
        en.entry_name(day, item, tag),
        front + "\n\n".join(texts) + "\n",
        dropped,
        len(found),
    )


def migrate_branch(
    root: Path, base: str = "origin/main", head: str = "HEAD", **kw
) -> Plan:
    mb = _git(root, "merge-base", base, head).strip()
    old = _git(root, "show", f"{mb}:{en.HISTORY}")
    new = _git(root, "show", f"{head}:{en.HISTORY}")
    if old == new:
        raise MigrateError(
            "the branch did not change STRATEGY_TRACKER.md: nothing to move"
        )
    branch = _git(root, "rev-parse", "--abbrev-ref", head).strip()
    return plan(old, new, branch=branch, **kw)


def apply(root: Path, p: Plan, base: str = "origin/main", commit: bool = False) -> Path:
    """Write the entry file, put the base's tracker back, stage both; commit when asked."""
    if _git(root, "status", "--porcelain", "--", en.HISTORY).strip():
        raise MigrateError(
            f"{en.HISTORY} has uncommitted changes; commit or drop them first"
        )
    target = root / en.ENTRY_DIR / p.name
    on_base = (
        subprocess.run(
            ["git", "cat-file", "-e", f"{base}:{en.ENTRY_DIR}/{p.name}"],
            cwd=root,
            capture_output=True,
        ).returncode
        == 0
    )
    if on_base or (target.exists() and target.read_text(encoding="utf-8") != p.text):
        raise MigrateError(f"{en.ENTRY_DIR}/{p.name} exists already; pass --tag")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(p.text, encoding="utf-8")
    (root / en.HISTORY).write_text(
        _git(root, "show", f"{base}:{en.HISTORY}"), encoding="utf-8"
    )
    _git(root, "add", "--", str(target.relative_to(root)), en.HISTORY)
    if commit:
        _git(
            root,
            "commit",
            "-q",
            "-m",
            f"G220: move this branch's tracker lines into {en.ENTRY_DIR}/{p.name}\n\n"
            f"python -m alpha_research.research_tracker migrate-branch --base {base}",
        )
    return target
