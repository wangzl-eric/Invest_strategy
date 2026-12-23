#!/usr/bin/env python3
"""Integrity check for the reports idea pool.

Run after any pass that touches knowledge/reports/IDEAS.md.

    python3 scripts/check_ideas_integrity.py [--ideas PATH]

``--ideas PATH`` checks a copy of the pool (tests and the funnel's writers use it) as if
it sat at knowledge/reports/IDEAS.md: the rest of the library is read in place and the
copy's relative links resolve from the canonical location, so the committed file is
never written to be checked.

Why this exists: a re-digest re-scores ideas, which re-sorts them. An earlier
version of the skill told the agent to RENUMBER after sorting, which silently
invalidates every `IDEA-0NN` cross-reference in every digest. IDs are now
permanent and rank is display-only; this script enforces that and the other
invariants the pool depends on.
"""
import pathlib
import re
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
LIB = REPO / "knowledge/reports"
IDEAS = LIB / "IDEAS.md"

# Card grammar (WP-2.4). Legend: "Card fields and lifecycle" in IDEAS.md.
TRADABLE_VIA = {"etf", "futures", "options", "signal_only", "process"}
EVIDENCE_TIERS = {"documented", "novel"}
FAMILIES = {
    "ts_momentum",
    "xs_momentum",
    "carry",
    "value",
    "defensive_vol",
    "macro_regime",
    "flow_positioning",
    "rates_curve",
    "credit",
    "mean_reversion",  # DX45 (2026-11-30): candidates from a discovery scan of reverting spreads
    "process",
}
DATA_STATES = {"in_lake", "reachable", "gap"}
# What the idea is FOR (owner decision 2026-10-24): only `alpha` is queued for the
# quick-screen; a failed alpha screen with a conditioner/risk role is a research input,
# not the graveyard. `method` is a process; a process is never a standalone stream.
ROLES = {"alpha", "conditioner", "risk", "method"}
# a screened-out card kept as an input must say why, or it reads as dead
ROLE_NOTE_STATUSES = {"screened-fail", "graveyard"}
# statuses a *pool pick:* line can stand on (DX186): a card that has been turned down since is no pool candidate
PICK_STATUSES = {"screened-pass", "proposal", "formal-review", "pooled"}
STATUSES = (
    "unvalidated",
    "selected",
    "screening",
    "screened-pass",
    "screened-fail",
    "proposal",
    "formal-review",
    "pooled",
    "graveyard",
)
SCREEN_VERDICTS = {"PASS", "FAIL", "PROVISIONAL"}
MAX_IN_FLIGHT = 3  # EXECUTION_PLAN §3.5: quick-screen queue ≤ 3
# DX16 (2026-11-08): every card that could become a strategy states its thesis.
THESIS_ROLES = {"alpha", "conditioner", "risk"}
EARNS = {"risk premium", "mispricing", "both"}
THESIS_RE = re.compile(
    r"^\*\*Thesis\.\*\*\n"
    r"- \*Economic rationale:\* (?P<why>\S.*)\n"
    r"- \*What it earns:\* \*\*(?P<earns>[a-z ]+)\*\* — (?P<detail>\S.*)\n"
    r"(?:  \S.*\n)*"
    r"- \*When it fails:\*\n"
    r"(?P<fails>(?:  - .+\n?)+)",
    re.M,
)
FAIL_RE = re.compile(r"^  - (\S.*?) · (?:proxy `(\w+)`|not measurable: (\S.*))$")
CARD_RE = re.compile(
    r"^\*card:\* tradable via `(\w+)` · evidence `(\w+)` · family `(\w+)` · data `(\w+)`"
    r" · role `(\w+)`$",
    re.M,
)


def data_state(testability: int) -> str:
    """Testability score -> the card's data field (5-4 lake, 3 public source, 2-1 gap)."""
    return "in_lake" if testability >= 4 else "reachable" if testability == 3 else "gap"


def git_ignored(path: pathlib.Path) -> bool:
    """True if git ignores ``path`` — a local-only file (e.g. a report PDF under
    ``knowledge/reports/**/*.pdf``) that a fresh clone or CI never has, so a link to it
    cannot be required to resolve. Without git, nothing counts as ignored (strict)."""
    try:
        run = subprocess.run(
            [
                "git",
                "-C",
                str(path.parent if path.parent.exists() else REPO),
                "check-ignore",
                "-q",
                str(path),
            ],
            capture_output=True,
        )
    except OSError:
        return False
    return run.returncode == 0


def regime_names() -> set:
    """Proxy names a thesis may cite (alpha_research/signals/regimes.py)."""
    src = (REPO / "alpha_research/signals/regimes.py").read_text()
    return set(re.findall(r'^    Regime\(\n        "(\w+)"', src, re.M))


def pick_problems(eid: str, block: str, status, screens) -> list:
    """The ``*pool pick:*`` line (DX186): one dated sentence, on a card with a PASS that nobody has closed since."""
    lines = re.findall(r"^\*pool pick:\*(.*)$", block, re.M)
    if not lines:
        return []
    out = []
    if len(lines) > 1:
        out.append(f"{eid}: at most one *pool pick:* line, found {len(lines)}")
    day = re.match(r" (\d{4}-\d{2}-\d{2}) · \S", lines[-1])
    if not day:
        out.append(f"{eid}: *pool pick:* needs `YYYY-MM-DD · <one sentence>`")
    if "PASS" not in screens:
        out.append(f"{eid}: a *pool pick:* line needs a PASS on a *screen:* line")
    closed = re.findall(r"^\*closed:\* (\d{4}-\d{2}-\d{2})", block, re.M)
    if status not in PICK_STATUSES:
        out.append(
            f"{eid}: '{status}' card with a *pool pick:* line: the card was turned down, or its status is behind"
        )
    elif day and closed and max(closed) > day[1]:
        out.append(
            f"{eid}: closed after its *pool pick:* line: set the status to graveyard"
        )
    return out


def thesis_problems(eid: str, block: str) -> list:
    """DX16: rationale · what it earns · when it fails, each failure with a proxy or a reason."""
    found = THESIS_RE.findall(block)
    if len(found) != 1:
        return [
            f"{eid}: needs exactly one well-formed **Thesis.** block (rationale · what it "
            "earns · when it fails; see 'Thesis (DX16)' at the top), found "
            f"{len(found)}"
        ]
    m = THESIS_RE.search(block)
    out = []
    if m.group("earns") not in EARNS:
        out.append(f"{eid}: thesis earns '{m.group('earns')}' not in {sorted(EARNS)}")
    known = regime_names()
    for line in m.group("fails").rstrip("\n").split("\n"):
        f = FAIL_RE.match(line)
        if not f:
            out.append(
                f"{eid}: failure condition needs '· proxy `name`' or "
                f"'· not measurable: why': {line.strip()[:60]}"
            )
        elif f.group(2) and f.group(2) not in known:
            out.append(f"{eid}: unknown regime proxy `{f.group(2)}` (regimes.py)")
    return out


def _library(ideas_text: str) -> list:
    """Every library page as ``(canonical path, text)``; IDEAS.md is the checked copy."""
    return [
        (f, ideas_text if f == LIB / "IDEAS.md" else f.read_text(encoding="utf-8"))
        for f in sorted(LIB.rglob("*.md"))
    ]


def main(argv=()) -> int:
    argv = list(argv)
    ideas = IDEAS
    if argv[:1] == ["--ideas"] and len(argv) == 2:
        ideas = pathlib.Path(argv[1]).resolve()
    elif argv:
        print("usage: check_ideas_integrity.py [--ideas PATH]")
        return 2
    if not ideas.exists():
        print(f"FAIL  {ideas} not found")
        return 1
    text = ideas.read_text(encoding="utf-8")
    library = _library(text)
    problems = []

    entries = re.findall(r"^### (IDEA-\d{3}) · (\S+)", text, re.M)
    ids = [i for i, _ in entries]
    slugs = [s for _, s in entries]

    dupe_ids = {i for i in ids if ids.count(i) > 1}
    if dupe_ids:
        problems.append(f"duplicate IDs: {sorted(dupe_ids)}")
    dupe_slugs = {s for s in slugs if slugs.count(s) > 1}
    if dupe_slugs:
        problems.append(f"duplicate slugs: {sorted(dupe_slugs)}")

    anchors = set(re.findall(r'<a id="(idea-\d+)">', text))
    for i in ids:
        if i.lower() not in anchors:
            problems.append(f"{i} has no anchor")

    table = set(re.findall(r"\| \[(\d{3})\]\(#idea-\d+\)", text))
    if table != {i[-3:] for i in ids}:
        problems.append(
            f"summary table ({len(table)}) does not match entries ({len(ids)})"
        )

    totals = [int(x) for x in re.findall(r"\| \*\*(\d+)\*\* \|$", text, re.M)]
    # A regex that matches nothing makes the sortedness test vacuously true. This pattern
    # is anchored to end-of-line, so adding any column AFTER Total silently disabled the
    # assertion below (verified 2026-08-18: mutating the table dropped 46 totals to 0 and
    # the sortedness check still passed). Count first, then compare.
    if not ids:
        problems.append(
            "no idea entries parsed — the '### IDEA-NNN ·' pattern matched nothing"
        )
    if len(totals) != len(ids):
        problems.append(
            f"summary table: matched {len(totals)} totals for {len(ids)} ideas — the Total "
            "column regex is end-of-line anchored; a column added after Total breaks it"
        )
    if totals != sorted(totals, reverse=True):
        problems.append("summary table is not sorted by total, descending")

    # every IDEA-NNN referenced anywhere in the library must resolve
    known = set(ids)
    for f, page in library:
        for m in re.finditer(r"IDEA-\d{3}", page):
            if m.group(0) not in known:
                problems.append(f"{f.relative_to(LIB)} references unknown {m.group(0)}")

    # a cited ID must also MATCH the slug the sentence describes. Checking only
    # that an ID resolves let nine mis-pointed references survive two passes: the
    # 2026-08-11 repair claimed a clean slug-vs-ID check while IDEA-005/006 were
    # still transposed throughout the prose. Where a canonical slug appears on the
    # same line as an ID, they must agree.
    slug_of = dict(entries)
    id_of_slug = {s: i for i, s in entries}
    for f, page in library:
        for lineno, line in enumerate(page.split("\n"), 1):
            if line.startswith("### IDEA-"):
                continue
            for slug, sid in id_of_slug.items():
                pos = line.find(slug)
                if pos < 0:
                    continue
                before = [
                    m for m in re.finditer(r"IDEA-\d{3}", line) if m.start() < pos
                ]
                if before and before[-1].group(0) != sid:
                    problems.append(
                        f"{f.relative_to(LIB)}:{lineno} cites {before[-1].group(0)} "
                        f"but slug '{slug}' is {sid}"
                    )

    # anchor links must point at their own id: [IDEA-014](#idea-014), never #idea-015
    for cited, anchor in re.findall(r"\[IDEA-(\d{3})\]\([^)]*#idea-(\d+)\)", text):
        if cited != anchor:
            problems.append(f"link [IDEA-{cited}] points at #idea-{anchor}")

    # *related:* edges must be reciprocal, so every relation is navigable both ways
    rel = {}
    for chunk in re.split(r"^### IDEA-", text, flags=re.M)[1:]:
        nnn = chunk[:3]
        m = re.search(r"^\*related:\*(.*)$", chunk, re.M)
        rel[nnn] = set(re.findall(r"#idea-(\d{3})", m.group(1))) if m else set()
    for src, targets in rel.items():
        for tgt in targets:
            if src not in rel.get(tgt, set()):
                problems.append(f"IDEA-{src} -> IDEA-{tgt} is not reciprocated")

    # every relative link in the library must resolve (file, and anchor if given)
    anchor_ids = {f"idea-{i[-3:]}" for i in ids}
    for f, page in library:
        for lineno, line in enumerate(page.split("\n"), 1):
            for _label, target in re.findall(r"\[([^\]]+)\]\(([^)]+)\)", line):
                if target.startswith(("http://", "https://", "mailto:")):
                    continue
                path, _, frag = target.partition("#")
                if path:
                    dest = (f.parent / path).resolve()
                    if not dest.exists():
                        if not git_ignored(dest):
                            problems.append(
                                f"{f.relative_to(LIB)}:{lineno} dead link {target}"
                            )
                        continue
                    if frag and dest.name != "IDEAS.md":
                        continue
                if frag.startswith("idea-") and frag not in anchor_ids:
                    problems.append(
                        f"{f.relative_to(LIB)}:{lineno} dead anchor {target}"
                    )

    # The summary table must AGREE with the entries, not merely be sorted and complete.
    # Verified 2026-08-21: mutating a row's kind, slug case and component scores to
    # 1|9|4 (which do not sum to its stated 14) passed this checker with exit 0, because
    # only the ID (line 45) and the Total (line 51) were ever read. The table is what a
    # reader scans; a table that disagrees with its entries is a silent lie.
    entry_meta = {}
    for block in re.split(r"^### ", text, flags=re.M)[1:]:
        head = block.split("\n", 1)[0]
        if not head.startswith("IDEA-"):
            continue
        eid = head.split(" ")[0]
        kind = re.search(r"^`(\w+)` · \*\*status:", block, re.M)
        parts = re.findall(r"\| \*\*([1-5])/5\*\* \|", block)
        stated = re.search(r"\*\*(\d+)/15\*\*", block)
        entry_meta[eid] = {
            "kind": kind.group(1) if kind else None,
            "scores": [int(x) for x in parts] if len(parts) == 3 else None,
            "total": int(stated.group(1)) if stated else None,
        }

    row_re = re.compile(
        r"^\| \[(\d{3})\]\(#idea-\d{3}\) \| `(\w+)` \| \*\*(\S+)\*\* \| "
        r"(\d) \| (\d) \| (\d) \| \*\*(\d+)\*\* \|$",
        re.M,
    )
    seen_rows = set()
    for nnn, kind, slug, e, d, tst, tot in row_re.findall(text):
        eid = f"IDEA-{nnn}"
        seen_rows.add(eid)
        meta = entry_meta.get(eid)
        if not meta:
            problems.append(f"summary row {eid} has no matching entry")
            continue
        if slug != slug_of.get(eid):
            problems.append(
                f"summary row {eid}: slug '{slug}' != entry slug '{slug_of.get(eid)}'"
            )
        if meta["kind"] and kind != meta["kind"]:
            problems.append(
                f"summary row {eid}: kind '{kind}' != entry kind '{meta['kind']}'"
            )
        row_scores = [int(e), int(d), int(tst)]
        if meta["scores"] and row_scores != meta["scores"]:
            problems.append(
                f"summary row {eid}: scores {row_scores} != entry scores {meta['scores']}"
            )
        if sum(row_scores) != int(tot):
            problems.append(
                f"summary row {eid}: {row_scores} do not sum to stated total {tot}"
            )
        if meta["total"] is not None and int(tot) != meta["total"]:
            problems.append(
                f"summary row {eid}: total {tot} != entry total {meta['total']}"
            )
    if len(seen_rows) != len(ids):
        problems.append(
            f"summary table: {len(seen_rows)} well-formed rows parsed for {len(ids)} entries "
            "— a row that does not match the expected shape is invisible to every row check"
        )

    # each entry's three scores must sum to its stated total
    for block in re.split(r"^### ", text, flags=re.M)[1:]:
        head = block.split("\n", 1)[0]
        if not head.startswith("IDEA-"):
            continue
        stated = re.search(r"\*\*(\d+)/15\*\*", block)
        parts = re.findall(r"\| \*\*([1-5])/5\*\* \|", block)
        if (
            stated
            and len(parts) == 3
            and sum(int(p) for p in parts) != int(stated.group(1))
        ):
            problems.append(
                f"{head.split(' ')[0]}: scores {parts} do not sum to {stated.group(1)}"
            )

    # Card fields and lifecycle (WP-2.4, 2026-10-24) — the funnel queues on these, so a
    # malformed card silently drops an idea from the queue. alpha_research/kb_index/parser.py
    # reads the same grammar; parser.agreement() asserts the two still count alike.
    in_flight = []
    for block in re.split(r"^### ", text, flags=re.M)[1:]:
        head = block.split("\n", 1)[0]
        if not head.startswith("IDEA-"):
            continue
        eid = head.split(" ")[0]
        cards = CARD_RE.findall(block)
        if len(cards) != 1:
            problems.append(
                f"{eid}: needs exactly one well-formed *card:* line, found {len(cards)}"
            )
        else:
            via, tier, fam, data, role = cards[0]
            for name, value, allowed in (
                ("tradable via", via, TRADABLE_VIA),
                ("evidence", tier, EVIDENCE_TIERS),
                ("family", fam, FAMILIES),
                ("data", data, DATA_STATES),
                ("role", role, ROLES),
            ):
                if value not in allowed:
                    problems.append(
                        f"{eid}: card {name} '{value}' not in {sorted(allowed)}"
                    )
            if (via == "process") != (fam == "process"):
                problems.append(
                    f"{eid}: tradable via 'process' and family 'process' go together"
                )
            if role == "method" and via != "process":
                problems.append(f"{eid}: role 'method' needs tradable via 'process'")
            if via == "process" and role == "alpha":
                problems.append(
                    f"{eid}: a 'process' card is not a standalone return stream (role 'alpha')"
                )
            tst = re.search(r"\| Testability \| \*\*(\d)/5\*\*", block)
            if tst and data != data_state(int(tst.group(1))):
                problems.append(
                    f"{eid}: card data '{data}' disagrees with Testability {tst.group(1)}/5"
                )
        if not re.search(r"^\*sketch:\* \S", block, re.M):
            problems.append(f"{eid}: missing *sketch:* line")
        status = re.search(r"^`\w+` · \*\*status: ([^*]+)\*\*", block, re.M)
        status = status.group(1).strip() if status else None
        if status not in STATUSES:
            problems.append(f"{eid}: status '{status}' not in {list(STATUSES)}")
        screens = re.findall(
            r"^\*screen:\* \d{4}-\d{2}-\d{2} · \*\*(\w+)\*\*", block, re.M
        )
        for verdict in screens:
            if verdict not in SCREEN_VERDICTS:
                problems.append(
                    f"{eid}: screen verdict '{verdict}' not in {sorted(SCREEN_VERDICTS)}"
                )
        if status in ("screened-pass", "screened-fail") and not screens:
            problems.append(f"{eid}: status '{status}' needs a *screen:* line")
        problems += pick_problems(eid, block, status, screens)
        role_notes = re.findall(r"^\*role:\* \d{4}-\d{2}-\d{2} · \S", block, re.M)
        if len(role_notes) > 1:
            problems.append(f"{eid}: at most one *role:* line, found {len(role_notes)}")
        if len(cards) == 1:
            role = cards[0][4]
            if role_notes and role == "alpha":
                problems.append(f"{eid}: a *role:* line explains a non-alpha role")
            if status in ROLE_NOTE_STATUSES and role != "alpha" and not role_notes:
                problems.append(
                    f"{eid}: '{status}' card kept as '{role}' needs a *role:* line "
                    "(date · the evidence it is still useful)"
                )
        if len(cards) == 1 and cards[0][4] in THESIS_ROLES:
            problems += thesis_problems(eid, block)
        if status in ("selected", "screening"):
            in_flight.append(eid)
    if len(in_flight) > MAX_IN_FLIGHT:
        problems.append(
            f"{len(in_flight)} cards selected/screening ({', '.join(in_flight)}); "
            f"the quick-screen queue holds at most {MAX_IN_FLIGHT}"
        )

    # *inspired by:* (G146): one line per card, every IDEA and M id on it exists
    sys.path.insert(0, str(REPO))
    from alpha_research.lineage import ideas as lineage_ideas

    problems += lineage_ideas.check(ideas)

    if problems:
        print(f"FAIL  {len(problems)} problem(s) in the idea pool:")
        for p in problems:
            print(f"  - {p}")
        return 1
    pairs = sum(len(v) for v in rel.values()) // 2
    print(
        f"OK    {len(ids)} ideas · IDs unique and anchored · table sorted and complete · "
        f"cross-refs resolve and match their slugs · {pairs} reciprocal relations · links live · "
        f"inspired-by links exist"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
