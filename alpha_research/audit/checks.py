"""The process-audit rules as pure functions (UP-18, 2026-11-13).

Every check takes plain data — ledger rows, cards, spec files, open PRs, counts — and returns a
``CheckResult`` that is ``pass``, ``fail`` or ``not_run``. Nothing here reads a file, a database
or the network (``sources.py`` does), so each rule is tested with a planted error.

``not_run`` is not a pass: a check whose input could not be read says so and keeps the run from
being green.
"""

from __future__ import annotations

import dataclasses
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

PASS, FAIL, NOT_RUN = "pass", "fail", "not_run"

TITLES = {
    "1": "cards agree with the ledger",
    "2": "no research PR open longer than 48 h",
    "3": "a clear pre-check for every recorded screen",
    "4a": "ledger and research index list the same screens",
    "4b": "ledger and Notion Experiments agree on the count",
    "5": "research_pack check --all passes",
    "6": "the main checkout is not behind origin/main",
    "7": "the tracker: history frozen, no open PR edits it",
    "8": "every tested card has its one HTML report and a Chinese line, every concluded EDA its walkthrough notebook",
}

VERDICTS = ("PASS", "FAIL")

# Where a card may stand once the ledger holds a quick-screen verdict for it. Mirrors
# ``SCREEN_MOVES`` in alpha_research/ideas/funnel.py: a PASS moves an unscreened or failed card to
# screened-pass, a FAIL moves an unscreened card to screened-fail and never takes back a PASS.
# ``selected`` / ``screening`` after a FAIL is a card picked again for a new spec.
AFTER_PASS = frozenset(
    {"screened-pass", "proposal", "formal-review", "pooled", "graveyard"}
)
AFTER_FAIL = frozenset({"screened-fail", "selected", "screening", "graveyard"})

# A card line cites the first 12 characters of the spec hash; shorter text is not a hash.
MIN_HASH_PREFIX = 8

# The rule of check 2. A PR is a research PR when it comes from the research autopilot or changes
# a research record; a tooling PR that only adds a tracker entry is not one. (The GitHub CLI
# lists at most 100 files of a PR, so a very large PR is recognised by its branch or by one of
# its first 100 paths.)
MAX_PR_AGE_HOURS = 48
RESEARCH_BRANCH_PREFIXES = ("claude/rf-auto-",)
RESEARCH_RECORD_PATHS = (
    "knowledge/reports/IDEAS.md",
    "knowledge/brain/VERDICTS.md",
    "alpha_research/research/RESEARCH_INDEX.md",
    "alpha_research/research/signals/",
    "alpha_research/research/conditions/",
    "alpha_research/research/pool/",
    "alpha_research/research/strategies/",
    "alpha_research/research/forks/",
)

# Recorded screens need a clear pre-check since UP-15 Check A reached main: PR #116, merge commit
# 3df5f25, 2026-11-11 08:25:25 +08:00. Screens recorded before that have none and are counted,
# not judged.
PRECHECK_GATE = datetime(2026, 11, 11, 0, 25, 25, tzinfo=timezone.utc)

NOTION_COUNT_RULE = (
    "Experiments rows with Test type Quick screen or Conditional gate and Stage Ran or "
    "Reviewed"
)


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------


@dataclasses.dataclass
class CheckResult:
    check_id: str
    title: str
    status: str  # pass | fail | not_run
    summary: str
    problems: List[str] = dataclasses.field(default_factory=list)
    notes: List[str] = dataclasses.field(default_factory=list)

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)


@dataclasses.dataclass(frozen=True)
class LedgerRow:
    """One row of ``signal_ledger`` (a quick screen or a conditional screen)."""

    signal_id: str
    spec_hash: str
    verdict: str
    idea_ids: Tuple[str, ...] = ()
    created_at: Optional[datetime] = None  # UTC


@dataclasses.dataclass(frozen=True)
class SpecFile:
    """A ``signal.yaml`` / ``condition.yaml`` in the checkout and the pre-check beside it."""

    kind: str  # signal | condition
    spec_id: str
    spec_hash: str
    path: str = ""
    precheck_status: str = "missing"  # missing | clear | hold | invalid
    precheck_spec_hash: str = ""
    precheck_checked_at: Optional[datetime] = None  # UTC
    precheck_detail: str = ""  # why it is invalid


@dataclasses.dataclass(frozen=True)
class ScreenLine:
    """One ``*screen:*`` line of a card."""

    verdict: str  # PASS | FAIL | PROVISIONAL
    signal: str = ""
    spec: str = ""  # the hash prefix as written on the card


@dataclasses.dataclass(frozen=True)
class Card:
    idea_id: str
    status: str
    screens: Tuple[ScreenLine, ...] = ()


@dataclasses.dataclass(frozen=True)
class OpenPR:
    number: int
    title: str
    branch: str
    created_at: datetime  # UTC
    files: Tuple[str, ...] = ()


@dataclasses.dataclass(frozen=True)
class CheckoutState:
    label: str  # "main checkout" | "audited checkout"
    path: str
    branch: str = ""  # empty when detached
    head: str = ""
    behind: Optional[int] = None  # commits behind origin/main
    error: str = ""


def not_run(check_id: str, reason: str) -> CheckResult:
    return CheckResult(check_id, TITLES[check_id], NOT_RUN, reason)


def _result(
    check_id: str, summary: str, problems: List[str], notes: Iterable[str] = ()
) -> CheckResult:
    return CheckResult(
        check_id,
        TITLES[check_id],
        FAIL if problems else PASS,
        summary,
        problems,
        list(notes),
    )


def latest_per_spec(rows: Sequence[LedgerRow]) -> List[LedgerRow]:
    """The newest row of every distinct spec, in order of first appearance (rows: oldest first)."""
    latest: Dict[str, LedgerRow] = {}
    for row in rows:
        latest[row.spec_hash] = row
    return list(latest.values())


def screen_ids(rows: Sequence[LedgerRow]) -> List[str]:
    """The ids the ledger's screens go by now (a re-run or a renamed spec is still one screen)."""
    return sorted({row.signal_id for row in latest_per_spec(rows)})


def _spec_index(
    specs: Sequence[SpecFile],
) -> Tuple[Dict[str, List[SpecFile]], Dict[str, List[SpecFile]]]:
    by_hash: Dict[str, List[SpecFile]] = defaultdict(list)
    by_id: Dict[str, List[SpecFile]] = defaultdict(list)
    for spec in specs:
        by_hash[spec.spec_hash].append(spec)
        by_id[spec.spec_id].append(spec)
    return by_hash, by_id


def _spec_for(row: LedgerRow, by_hash: Dict[str, List[SpecFile]]) -> Optional[SpecFile]:
    """The spec file of a ledger row. The spec hash is the trial's identity — it leaves out the
    id, so a renamed spec is the same trial; of two files with one hash, the row's own id wins.
    """
    found = by_hash.get(row.spec_hash) or []
    for spec in found:
        if spec.spec_id == row.signal_id:
            return spec
    return found[0] if found else None


def _why_unplaced(row: LedgerRow, by_id: Dict[str, List[SpecFile]]) -> str:
    edited = by_id.get(row.signal_id)
    if edited:
        return (
            f"{edited[0].path} now hashes to {edited[0].spec_hash[:12]} — the spec changed "
            "after the trial"
        )
    return (
        "no spec file with this hash in the checkout — the record has not landed here"
    )


def _plural(n: int, noun: str) -> str:
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def _names(ids: Iterable[str]) -> str:
    return ", ".join(f"`{i}`" for i in ids)


def _label(row: LedgerRow) -> str:
    return (
        f"`{row.signal_id}` ({row.verdict or 'no verdict'}, spec {row.spec_hash[:12]})"
    )


# ---------------------------------------------------------------------------
# 1 — every ledger screen has a card whose status agrees with the verdict
# ---------------------------------------------------------------------------


def _lines_for(card: Card, row: LedgerRow) -> List[ScreenLine]:
    """The card's lines for this spec: by hash prefix, else a hash-less line naming the signal."""
    by_hash = [
        line
        for line in card.screens
        if len(line.spec) >= MIN_HASH_PREFIX and row.spec_hash.startswith(line.spec)
    ]
    if by_hash:
        return by_hash
    return [
        line for line in card.screens if not line.spec and line.signal == row.signal_id
    ]


def _card_state(card: Optional[Card], idea_id: str) -> str:
    if card is None:
        return f"card {idea_id} does not exist"
    return f"card {idea_id} is `{card.status}`"


def check_cards(
    rows: Sequence[LedgerRow],
    specs: Sequence[SpecFile],
    cards: Sequence[Card],
    spec_errors: Sequence[str] = (),
) -> CheckResult:
    """Cards and ledger tell the same story, in both directions.

    Ledger → cards: each quick screen is written on the card of every idea it names (a
    ``*screen:*`` line with the same verdict) and the card's status follows from the verdicts
    (``AFTER_PASS`` / ``AFTER_FAIL``). A conditional screen is a verdict on the gate, never on the
    card of its conditioner, so only the card's existence is checked. A screen whose spec file is
    not in the checkout — not landed here, or edited after the trial — cannot be placed and fails.

    Cards → ledger: a card does not carry a PASS / FAIL the ledger does not hold.
    """
    card_by_id = {card.idea_id: card for card in cards}
    by_hash, by_id = _spec_index(specs)
    problems: List[str] = list(spec_errors)
    quick: Dict[str, List[LedgerRow]] = defaultdict(list)
    held: Dict[str, Set[str]] = defaultdict(set)
    unplaced: Set[str] = set()
    n: Counter = Counter()

    for row in latest_per_spec(rows):
        spec = _spec_for(row, by_hash)
        kind = spec.kind if spec else None
        label = _label(row)
        n[kind or "unplaced"] += 1
        if row.verdict not in VERDICTS:
            problems.append(f"{label}: the ledger verdict is neither PASS nor FAIL")
        if not row.idea_ids:
            problems.append(f"{label}: the ledger row names no idea card")
        if kind is None:
            unplaced.update(row.idea_ids)
            seen = "; ".join(_card_state(card_by_id.get(i), i) for i in row.idea_ids)
            problems.append(
                f"{label}: {_why_unplaced(row, by_id)}" + (f" ({seen})" if seen else "")
            )
            continue
        for idea in row.idea_ids:
            card = card_by_id.get(idea)
            if card is None:
                problems.append(f"{label}: card {idea} does not exist")
                continue
            held[idea].add(row.verdict)
            if kind != "signal":
                continue
            quick[idea].append(row)
            lines = _lines_for(card, row)
            if not lines:
                problems.append(f"{label}: card {idea} has no *screen:* line for it")
            elif row.verdict not in {line.verdict for line in lines}:
                written = "/".join(sorted({line.verdict for line in lines}))
                problems.append(f"{label}: card {idea} records {written} for it")

    for idea in sorted(quick):
        status = card_by_id[idea].status
        passed = [r.signal_id for r in quick[idea] if r.verdict == "PASS"]
        failed = [r.signal_id for r in quick[idea] if r.verdict == "FAIL"]
        if passed and status not in AFTER_PASS:
            problems.append(
                f"card {idea} is `{status}` but the ledger holds a PASS for {_names(passed)}"
            )
        elif failed and not passed and status not in AFTER_FAIL:
            if status == "unvalidated":
                problems.append(
                    f"card {idea} is `unvalidated` but the ledger holds a FAIL for "
                    f"{_names(failed)} — the idea queue offers it again"
                )
            else:
                problems.append(
                    f"card {idea} is `{status}` but the ledger holds no PASS for it "
                    f"(FAIL for {_names(failed)})"
                )

    hashes = [row.spec_hash for row in rows]
    ledger_ids = {row.signal_id for row in rows}
    for card in sorted(cards, key=lambda c: c.idea_id):
        for line in card.screens:
            if line.verdict not in VERDICTS:
                continue  # PROVISIONAL: a dry run or a conditional write-back
            if len(line.spec) >= MIN_HASH_PREFIX:
                known = any(h.startswith(line.spec) for h in hashes)
            else:
                known = bool(line.signal) and line.signal in ledger_ids
            if not known:
                problems.append(
                    f"card {card.idea_id} records a {line.verdict} for "
                    f"`{line.signal or '?'}`"
                    + (f" (spec {line.spec})" if line.spec else "")
                    + " but the ledger holds no such screen"
                )
        if card.idea_id in unplaced or card.idea_id in quick:
            continue
        if card.status == "screened-pass":
            problems.append(
                f"card {card.idea_id} is `screened-pass` but the ledger holds no quick "
                "screen for it"
            )
        elif card.status == "screened-fail" and "FAIL" not in held.get(
            card.idea_id, ()
        ):
            problems.append(
                f"card {card.idea_id} is `screened-fail` but the ledger holds no FAIL for it"
            )

    summary = (
        f"{_plural(n['signal'], 'quick screen')} on {_plural(len(quick), 'card')}, "
        f"{n['condition']} conditional"
    )
    if n["unplaced"]:
        summary += f", {n['unplaced']} without a spec file"
    notes = []
    if n["condition"]:
        notes.append(
            "conditional screens: only the card's existence is checked — a gate's verdict "
            "does not move the card of its conditioner"
        )
    return _result("1", summary, problems, notes)


# ---------------------------------------------------------------------------
# 2 — no research PR is open longer than 48 hours
# ---------------------------------------------------------------------------


def is_research_pr(pr: OpenPR) -> bool:
    if pr.branch.startswith(RESEARCH_BRANCH_PREFIXES):
        return True
    return any(
        path == record or (record.endswith("/") and path.startswith(record))
        for path in pr.files
        for record in RESEARCH_RECORD_PATHS
    )


def _age(hours: float) -> str:
    return f"{hours:.0f} h" if hours < 72 else f"{hours / 24:.1f} days"


def check_open_prs(
    prs: Sequence[OpenPR], now: datetime, max_hours: float = MAX_PR_AGE_HOURS
) -> CheckResult:
    research = [pr for pr in prs if is_research_pr(pr)]
    problems = []
    for pr in sorted(research, key=lambda p: p.created_at):
        hours = (now - pr.created_at).total_seconds() / 3600
        if hours > max_hours:
            problems.append(
                f"#{pr.number} {pr.title} — open {_age(hours)} (branch {pr.branch})"
            )
    summary = (
        f"{_plural(len(research), 'research PR')} open, {len(problems)} longer than "
        f"{max_hours:.0f} h ({_plural(len(prs), 'open PR')} in all)"
    )
    return _result("2", summary, problems)


# ---------------------------------------------------------------------------
# 3 — every recorded screen has a clear pre-check
# ---------------------------------------------------------------------------


def _stamp(when: Optional[datetime]) -> str:
    return when.strftime("%Y-%m-%d %H:%M UTC") if when else "no time"


def check_prechecks(
    rows: Sequence[LedgerRow],
    specs: Sequence[SpecFile],
    since: datetime = PRECHECK_GATE,
) -> CheckResult:
    """A screen recorded since the gate has a ``clear`` pre-check, for its spec, dated before it."""
    by_hash, by_id = _spec_index(specs)
    gated: Dict[str, LedgerRow] = {}
    earlier: Set[str] = set()
    for row in rows:
        if row.created_at is None or row.created_at >= since:
            gated[row.spec_hash] = row
        else:
            earlier.add(row.spec_hash)
    earlier -= set(gated)

    problems = []
    for row in gated.values():
        label = _label(row)
        spec = _spec_for(row, by_hash)
        if spec is None:
            problems.append(
                f"{label}: {_why_unplaced(row, by_id)}; no pre-check can be shown for it"
            )
        elif spec.precheck_status == "missing":
            problems.append(f"{label}: no precheck.json beside {spec.path}")
        elif spec.precheck_status == "invalid":
            problems.append(
                f"{label}: the precheck.json beside {spec.path} is not a valid pre-check "
                f"({spec.precheck_detail})"
            )
        elif spec.precheck_status != "clear":
            problems.append(
                f"{label}: the pre-check is `{spec.precheck_status}`, yet the screen was "
                "recorded"
            )
        elif spec.precheck_spec_hash != row.spec_hash:
            problems.append(
                f"{label}: the pre-check cleared spec {spec.precheck_spec_hash[:12]}, "
                "not the recorded one"
            )
        elif (
            spec.precheck_checked_at is None
            or row.created_at is None
            or spec.precheck_checked_at > row.created_at
        ):
            problems.append(
                f"{label}: the pre-check ({_stamp(spec.precheck_checked_at)}) is not dated "
                f"before the trial ({_stamp(row.created_at)})"
            )

    if gated:
        summary = (
            f"{_plural(len(gated), 'screen')} recorded since the pre-check gate "
            f"({since:%Y-%m-%d}), {len(gated) - len(problems)} with a clear pre-check"
        )
    else:
        summary = f"no screen recorded since the pre-check gate ({since:%Y-%m-%d})"
    notes = []
    if earlier:
        notes.append(
            f"{_plural(len(earlier), 'screen')} recorded before the gate "
            f"{'has' if len(earlier) == 1 else 'have'} no pre-check; counted, not judged"
        )
    return _result("3", summary, problems, notes)


# ---------------------------------------------------------------------------
# 4 — the ledger, the research index and Notion Experiments agree on the count
# ---------------------------------------------------------------------------


def check_index(
    rows: Sequence[LedgerRow], index_ids: Optional[Sequence[str]]
) -> CheckResult:
    """The tracked RESEARCH_INDEX.md lists exactly the ledger's screens (quick + conditional)."""
    ledger = set(screen_ids(rows))
    if index_ids is None:
        return _result(
            "4a",
            f"ledger {len(ledger)}, no research index",
            ["alpha_research/research/RESEARCH_INDEX.md is not in the checkout"],
        )
    index = set(index_ids)
    problems = []
    if ledger - index:
        problems.append(
            f"in the ledger, not in the index: {_names(sorted(ledger - index))} — "
            "regenerate with `python -m alpha_research.research_pack index`"
        )
    if index - ledger:
        problems.append(
            f"in the index, not in the ledger: {_names(sorted(index - ledger))}"
        )
    summary = f"ledger {len(ledger)}, research index {len(index)}"
    return _result("4a", summary, problems)


def check_notion_count(
    rows: Sequence[LedgerRow], notion_count: Optional[int]
) -> CheckResult:
    """The count is an input: this command holds no Notion credential and calls no model."""
    ledger = len(latest_per_spec(rows))
    if notion_count is None:
        return not_run(
            "4b",
            f"ledger {ledger}; no Notion count given — pass --notion-experiments N "
            f"({NOTION_COUNT_RULE})",
        )
    summary = f"ledger {ledger}, Notion Experiments {notion_count}"
    problems = [] if ledger == notion_count else [f"{summary} ({NOTION_COUNT_RULE})"]
    return _result("4b", summary, problems)


# ---------------------------------------------------------------------------
# 5 — research_pack check --all passes
# ---------------------------------------------------------------------------


def check_research_pack(
    exit_code: Optional[int], output: str, error: str = ""
) -> CheckResult:
    """Judge the output of ``python -m alpha_research.research_pack check --all``."""
    if exit_code is None:
        return not_run("5", error or "the command did not run")
    lines = output.splitlines()
    n = Counter(line.split(" ", 1)[0] for line in lines if line.strip())
    problems = [line.strip() for line in lines if line.startswith("FAIL")]
    if exit_code != 0 and not problems:
        tail = (error.strip().splitlines() or ["no output"])[-1]
        problems.append(f"exit code {exit_code}: {tail}")
    summary = f"{n['OK']} OK, {n['FAIL']} failed, {n['SKIP']} skipped"
    return _result("5", summary, problems)


# ---------------------------------------------------------------------------
# 6 — the local main checkout is not behind origin/main
# ---------------------------------------------------------------------------


def check_not_behind(
    states: Sequence[CheckoutState], fetch_error: str = ""
) -> CheckResult:
    """The main checkout — and the checkout the audit read its records from — hold origin/main."""
    if fetch_error:
        return not_run("6", f"origin/main could not be fetched: {fetch_error}")
    broken = [s for s in states if s.error or s.behind is None]
    if broken or not states:
        why = "; ".join(f"{s.label}: {s.error or 'unknown state'}" for s in broken)
        return not_run("6", why or "no checkout to look at")
    problems = [
        f"the {s.label} is {_plural(s.behind, 'commit')} behind origin/main "
        f"(at {s.head}{', branch ' + s.branch if s.branch else ''}; {s.path})"
        for s in states
        if s.behind
    ]
    summary = "; ".join(
        f"{s.label} at {s.head}{' (' + s.branch + ')' if s.branch else ''}, "
        f"{s.behind} behind"
        for s in states
    )
    return _result("6", summary, problems)


# ---------------------------------------------------------------------------
# 7 — the research tracker (G220, DX172): frozen history, entry files, no open PR edits the history
# ---------------------------------------------------------------------------

TRACKER_HISTORY = "alpha_research/research/STRATEGY_TRACKER.md"


def check_tracker(
    local_problems: Sequence[str], prs: Optional[Sequence[OpenPR]], pr_error: str = ""
) -> CheckResult:
    """The checkout's tracker passes ``research_tracker check``, and no open PR changes the frozen history:
    such a PR conflicts with every other one that does. ``migrate-branch`` moves its lines to an entry file.
    """
    problems = list(local_problems)
    notes = []
    if prs is None:
        notes.append(f"open PRs not read: {pr_error}")
        editing = []
    else:
        editing = [pr for pr in prs if TRACKER_HISTORY in pr.files]
    for pr in sorted(editing, key=lambda p: p.number):
        problems.append(
            f"#{pr.number} {pr.title} edits the frozen STRATEGY_TRACKER.md (branch {pr.branch}): "
            "run `python -m alpha_research.research_tracker migrate-branch --commit` on it"
        )
    summary = f"{len(local_problems)} problem(s) in the checkout; " + (
        f"{len(editing)} open PR(s) edit the frozen history"
        if prs is not None
        else "open PRs not read"
    )
    return _result("7", summary, problems, notes)


def check_reports(problems: Sequence[str]) -> CheckResult:
    """Every card with a concluded EDA or a recorded test has one owner HTML report (two in one folder only with a
    choice in ``card_reports.yaml``), and every card has a Chinese line (G224, DX173): ``home check --reports``.
    """
    return _result("8", f"{len(problems)} problem(s)", list(problems))


# ---------------------------------------------------------------------------
# Red or green
# ---------------------------------------------------------------------------


def verdict(
    results: Sequence[CheckResult], allow_not_run: bool = False
) -> Tuple[str, int, str]:
    """(``green`` | ``red`` | ``incomplete``, exit code, one line)."""
    n = Counter(r.status for r in results)
    counts = ", ".join(
        f"{n[status]} {word}"
        for status, word in ((FAIL, "failed"), (NOT_RUN, "not run"), (PASS, "passed"))
        if n[status]
    )
    if n[FAIL]:
        return "red", 1, f"RED — {counts}"
    if n[NOT_RUN] and not allow_not_run:
        return (
            "incomplete",
            2,
            f"INCOMPLETE — {counts}; a check that could not run is not a pass "
            "(--allow-not-run accepts it)",
        )
    return "green", 0, f"GREEN — {counts}"
