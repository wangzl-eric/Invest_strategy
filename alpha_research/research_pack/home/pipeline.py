"""Where every IDEAS card stands (G191), from the records and nothing else.

A card's **stage** is the furthest step a record exists for. Its **list** says whether work is moving. Both are derived
here, because the status on the card alone is too coarse: most open cards read ``unvalidated`` whether they were never
looked at, are in the middle of an EDA, or were closed at triage.
"""

from __future__ import annotations

import functools
import hashlib
import json
import logging
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import yaml

from alpha_research.lead.deliverables import _CONCLUSION, _paragraph, conclusion
from alpha_research.research_pack.home import words
from alpha_research.research_pack.home.gitsrc import Commit

LOG = logging.getLogger(__name__)
IDEAS = "knowledge/reports/IDEAS.md"
STAGES = ("idea", "eda", "precheck", "screen", "adversarial", "review", "pool")
STAGE_ZH = {s: words.STEP[s] for s in STAGES}
LISTS = ("active", "queued", "held", "done", "method")  # a row's ``bucket``
UNREAD = "记录读不出来"  # the verdict of a card whose own records broke its reading
# what a reader sees: one name and one count per state, the same on every tab (``page.group``)
GROUPS = ("active", "queued", "held", "pool", "done", "method")
LIST_ZH = {
    "active": "推进中",
    "queued": words.STATE["queue"],
    "held": words.STATE["stop"],
    "pool": words.STATE["pool"],
    "done": words.STATE["end"],
    "method": words.STATE["method"],
}
STALE_DAYS = 14
SWEEP = 6  # a commit that touches more study folders than this moved no single study
POOL_ZH = {
    "candidate": "候选",
    "paper": "模拟盘",
    "live": "实盘",
    "retired": "已退役",
}
REVIEW_ZH = {
    "FORCED": "总评审不达标，要补一次",  # it was run past its checks (--force)
    "PROVISIONAL": "总评审还没定论",
    "REVISE": "总评审要求修改",
    "KILL": "总评审结论是放弃",
    "PASS": "总评审达标",
}
# One outcome per card (owner decision DX186, 2026-12-23). 通过 says one thing: the strategy may go into the pool, or is in
# it. What one recorded run's own test said is worded 达标 or 不达标 and never 通过: a condition written before the run, a
# review or a close can still stop a card whose test cleared its gates. The words are in research/words_zh.yaml (G292).
OUTCOME_ZH = {k: words.RESULT[k] for k in ("pass", "fail")}
#: why the formal review of a pool candidate has not been cleared, by its recorded verdict (G287)
NOT_CLEARED = {
    "": "还没有评审过",
    "FORCED": "上次评审跳过了不达标的前置检查，按规矩要补一次",
    "PROVISIONAL": "上次评审还没定论",
    "REVISE": "上次评审要求先修改",
    "KILL": "上次评审的结论是放弃",
}
RUN_ZH = words.TEST  # NOT_PROMOTED: the rung was no better than the simpler one
# the card statuses that still carry a PASS; a lead who turns a passing card down sets it to graveyard
CANDIDATE = ("screened-pass", "proposal", "formal-review", "pooled")
# *pool pick:* 2026-12-23 · the owner counts it as passed: it may go into the strategy pool …
_PICK = re.compile(r"^\*pool pick:\*[ ]*(20\d\d-\d\d-\d\d)[ ]*·[ ]*(\S.*)$", re.M)
DECISION_ZH = words.DECISION
# a lead decision stands as written, in one of these words, at the start of the statement
_LEAD_WORD = re.compile(
    r"^[*`]*(closed?|not run|spec|narrow|conditioner|parked?)\b", re.I
)
_LEAD_AS = {"closed": "close", "not run": "not-run", "park": "parked"}
# 2026-12-02 (lead): closed at triage … | Lead, 2026-12-19: not run …
_LEAD_AT = (
    re.compile(r"(20\d\d-\d\d-\d\d) \(lead[^)]*\)[:,]? *([^·\n]*)"),
    re.compile(r"\bLead, (20\d\d-\d\d-\d\d): *([^\n]*)", re.I),
)
# *reopened:* 2026-12-22 (research lead, G244): reopened and narrowed to currencies. …
_REOPENED = re.compile(
    r"^\*reopened:\*[ ]*(20\d\d-\d\d-\d\d)[ ]*(?:\([^)]*\))?[ ,.:;]*(.*)$", re.M
)
# the reason itself says the next word is the owner's: "… until the owner settles two definitions"
_OWNER_WAITS = re.compile(
    r"\b(?:until the owner|wait(?:s|ing)? (?:on|for) the owner)\b|(?:由|等)你(?:来)?(?:定|决定)",
    re.I,
)
PRECHECK_ZH = {
    "clear": words.PRECHECK["clear"],
    "hold": words.PRECHECK["hold"],
    "": words.PRECHECK["none"],
}
# The words inside a record string (``row.reason``). A Chinese reason is written against that string
# (card_reasons_zh.yaml, ``of:``), so these never change; a page shows them through ``words.plain``.
_RECORD_RUN = {
    **RUN_ZH,
    "PASS": "过线",
    "FAIL": "没过线",
    "FORCED": "评审没过关",
    "PROVISIONAL": "暂定",
    "NOT_PROMOTED": "没采用",
}
_RECORD_REVIEW = {
    "FORCED": "正式评审没过关，要补一次",
    "PROVISIONAL": "评审只有暂定的结论，还没过",
    "REVISE": "评审要求修改",
    "KILL": "评审结论是放弃",
    "PASS": "正式评审过关",
}
_RECORD_PRECHECK = {"clear": "预检放行", "hold": "预检拦下", "": "还没有预检"}
#: a verdict that says the lead is reading a finished report: the card is still 在做
LEAD_REVIEWS = "主管在复核"

_SPLIT = re.compile(r"^### (IDEA-\d{3}) · (\S+)", re.M)
_NEED = re.compile(
    r"^(knowledge/reports/IDEAS\.md"
    r"|knowledge/studies/[^/]+/(study\.yaml|eda\.md|eda_plan\.md)"
    r"|alpha_research/research/(signals|conditions)/[^/]+/(signal\.yaml|condition\.yaml|precheck\.json|WITHHELD\.md)"
    r"|alpha_research/research/strategies/[^/]+/proposal\.md"
    r"|alpha_research/research/pool/[^/]+/(manifest\.yaml|runs/[^/]+/review_page\.json)"
    r"|alpha_research/research/themes/[^/]+/(theme\.yaml|close_memo\.md))$"
)


def needed(paths: Sequence[str]) -> List[str]:
    """The files the pipeline reads."""
    return [p for p in paths if _NEED.match(p)]


@dataclass
class Trial:
    signal_id: str
    verdict: str
    date: str
    row: int
    source: str = "ledger"  # ledger | card: a run the signal ledger does not hold, read from the card
    note: str = ""
    card: str = ""


@dataclass
class Eda:
    folder: str
    title: str
    planned: bool
    recommendation: str = ""
    reason: str = ""
    decision: str = ""  # first word of the lead's decision; '' while there is none
    decision_text: str = ""
    decision_from: str = (
        ""  # '' = the eda.md's own field; else where the decision was read
    )
    added: str = ""  # time of the commit that put eda.md in the repo
    concluded: str = ""  # the date section 8 gives
    moved: str = ""  # last commit to the folder
    verdict: str = ""  # study.yaml
    next_step: str = ""

    @property
    def run(self) -> bool:
        return bool(self.recommendation)


@dataclass
class Spec:
    id: str
    folder: str
    precheck: str  # clear | hold | ''
    moved: str
    withheld: bool = False  # its report is not in git (WITHHELD.md, G262)


@dataclass
class Row:
    """One card on the page."""

    id: str
    slug: str
    zh: str
    status: str
    stage: str = "idea"
    bucket: str = "queued"
    verdict: str = ""
    reason: str = ""  # why it stands there; always set for held and done
    reason_zh: str = ""  # its Chinese summary, '' when none is on file or the record has changed since
    zh_gap: str = ""  # why the reason shows in English: "旧" (the Chinese is of an earlier reason) or "没写"
    reason_from: str = ""  # the record the reason is quoted from
    blocked: str = ""  # what the card still lacks: its own last `blocked by:` line, unless that says none
    rule_why: str = ""  # the written reason a card is marked in card_reasons_zh.yaml
    short: str = ""  # card_reasons_zh.yaml ``short``: what stopped a card whose own test cleared, in a few words
    how: str = ""  # card_reasons_zh.yaml ``how``: what its pass turned out to rest on, in a few words
    lacks: str = ""  # card_reasons_zh.yaml ``lacks``: what it still needs, in Chinese
    ask: Dict[str, str] = field(
        default_factory=dict
    )  # card_reasons_zh.yaml ``ask``: the question the card's own reason leaves with the owner
    old_rule: str = ""  # DX165: "stopped" or "mentions" when the shown reason quotes the abolished pass-chance line
    replay: Tuple[str, str] = ("", "")  # set when its reason quotes a replay number
    date: str = ""
    theme: str = ""
    report: str = ""  # repo path of the best report, '' when none
    edas: List[Eda] = field(default_factory=list)
    specs: List[Spec] = field(default_factory=list)
    trials: List[Trial] = field(default_factory=list)
    goals: List[str] = field(default_factory=list)  # running goals that name it
    outcome: str = ""  # OUTCOME_ZH's key; '' = never tested, or tested and still open
    pass_zh: str = ""  # beside 通过 while the formal review is not cleared: what 通过 means and what is missing
    review_zh: str = ""  # the same in a few words, for a card in the pool
    steps: List[str] = field(default_factory=list)  # the stages a record exists for
    owner_waits: bool = False  # its record says the next word is the owner's
    unread: List[str] = field(
        default_factory=list
    )  # its files that could not be read, in Chinese; what stands here may be wrong then
    unsure: bool = False  # the ledger or its own records could not be read: no result is worked out for it (G292)


def cards(ideas_md: str) -> Dict[str, Tuple[str, str]]:
    """id -> (slug, the card's text)."""
    heads = list(_SPLIT.finditer(ideas_md))
    ends = [h.start() for h in heads[1:]] + [len(ideas_md)]
    return {h[1]: (h[2], ideas_md[h.start() : e]) for h, e in zip(heads, ends)}


def fingerprint(reason: str) -> str:
    """Ties a Chinese summary in ``card_reasons_zh.yaml`` to the record it summarises."""
    return hashlib.sha256(reason.encode()).hexdigest()[:10]


def plain(text: str, limit: int = 220) -> str:
    """One line of card or report text without markup."""
    t = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    t = re.sub(r"[*`$]", "", t)
    t = " ".join(t.split())
    return t if len(t) <= limit else t[: limit - 1].rstrip() + "…"


def moved_dates(history: Sequence[Commit]) -> Dict[str, str]:
    """study or spec folder -> date of the last commit that worked on it. Repo-wide sweeps do not count."""
    out: Dict[str, str] = {}
    for c in history:  # newest first
        folders = {
            m.group(1)
            for _, p in c.files
            for m in [
                re.match(
                    r"(knowledge/studies/[^/]+|alpha_research/research/(?:signals|conditions)/[^/]+)/",
                    p,
                )
            ]
            if m
        }
        if len(folders) > SWEEP:
            continue
        for f in folders:
            out.setdefault(f, c.date)
    return out


def added_times(history: Sequence[Commit]) -> Dict[str, str]:
    """study folder -> time (ISO, SGT) of the commit that put its ``eda.md`` in the repo: the real order of two EDAs of one day."""
    out: Dict[str, str] = {}
    for c in history:  # newest first, so the oldest add wins
        for how, path in c.files:
            if how == "A" and re.fullmatch(r"knowledge/studies/[^/]+/eda\.md", path):
                out[path.rsplit("/", 1)[0]] = c.at.isoformat()
    return out


def lead_notes(text: str) -> List[Tuple[str, str, str]]:
    """The lead's dated decisions written on a card: (date, word, statement), oldest first.

    Read: ``2026-12-02 (lead): closed at triage …`` and ``Lead, 2026-12-19: not run …``. A statement that does not start
    with a decision word ("the lead decides", "lead power") is not one. The ``Lead decision:`` field of an ``eda.md`` is
    read apart, in ``_decision``.
    """
    found = []
    for rx in _LEAD_AT:
        for m in rx.finditer(text):
            w = _LEAD_WORD.match(m[2].strip())
            if w:
                word = w[1].lower()
                found.append(
                    (m[1], _LEAD_AS.get(word, word), plain(m[2].strip(), 1200))
                )
    return sorted(found)


def memo_decisions(files: Dict[str, str]) -> Dict[str, Tuple[str, str]]:
    """card -> (decision word, what the theme's close memo says) from the ``lead`` column of its card table."""
    out: Dict[str, Tuple[str, str]] = {}
    for path in sorted(files):
        if not path.endswith("/close_memo.md"):
            continue
        folder = path.rsplit("/", 1)[0]
        if _yaml(files.get(f"{folder}/theme.yaml", "")).get("status") != "closed":
            continue
        head: List[str] = []
        for line in files[path].splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not line.startswith("|"):
                head = []
            elif (
                not head
                and "lead" in [c.lower() for c in cells]
                and "card" in [c.lower() for c in cells]
            ):
                head = [c.lower() for c in cells]
            elif (
                head and len(cells) == len(head) and re.match(r"IDEA-\d{3}\b", cells[0])
            ):
                cell = cells[head.index("lead")]
                said = re.search(r'accepted\s+"([a-z-]+)"', cell) or _LEAD_WORD.match(
                    cell
                )
                if said:
                    word = said[1].lower()
                    why = cells[-1] if head[-1] in ("why", "reason") else ""
                    out[cells[0][:8]] = (
                        _LEAD_AS.get(word, word),
                        plain(f"{cell}：{why}" if why else cell, 1200),
                    )
    return out


def card_runs(text: str, card: str = "") -> List[Trial]:
    """Runs the card records as trials that the signal ledger does not hold (a study-folder holdout): ``a trial: FAIL``."""
    out = []
    for line in re.findall(r"^\*holdout:\*.*$", text, re.M):
        m = re.match(r"\*holdout:\*\s*(20\d\d-\d\d-\d\d)", line)
        v = re.search(r"\ba trial:\s*\**\s*(PASS|FAIL)\b", line)
        if m and v:
            note = re.sub(r"^\*holdout:\*\s*20\d\d-\d\d-\d\d\W*", "", line)
            out.append(
                Trial("holdout（卡片记录）", v[1], m[1], 0, "card", plain(note, 600), card)
            )
    return out


def _holdout_note(text: str, card: str, fails: Sequence[Trial]) -> str:
    """The card's own ``*holdout:*`` words for a failed run that the ledger now holds too (a late row has only a run id)."""
    return next(
        (
            c.note
            for c in card_runs(text, card)
            for t in fails
            if c.date == t.date and c.verdict == t.verdict and c.note
        ),
        "",
    )


# DX165 (2026-12-21): the computed pass or detection chance and its line are abolished. A reason that quotes one is history.
CHANCE_ABOLISHED = "2026-12-21"
_N = r"(?:\d?\.\d+|\d+(?:\.\d+)?%|\d+ times in 100)"
_CHANCE = re.compile(
    r"pass (?:probabilit(?:y|ies)|chance|rate)[^.;]{0,80}?"
    + _N
    + r"|"
    + _N
    + r"[^.;]{0,40}?pass probabilit"
    + r"|\bdetect(?:s|ion)\b[^.;]{0,80}?"
    + _N
    + r"|\bpower\b[^.;()]{0,40}?"
    + _N
    + r"|\bpower (?:beyond|depends)"
    + r"|0\.[12]0 (?:\w+ )?line|20% line|10% line|detection chance"
    + r"|(?:通过概率|检出概率|功效)[^。；]{0,12}\d|\d[^。；]{0,8}的线",
    re.I,
)
_CHANCE_PAREN = re.compile(
    r"\s*\((?=[^()]*(?:pass probabilit|detect|power|line))[^()]*\)", re.I
)


def chance(text: str) -> bool:
    """Does the text quote a pass or detection chance, or the line it was held to?"""
    return bool(_CHANCE.search(text))


def strip_chance(text: str) -> str:
    """The text without parentheses that only carry the abolished chance and its line."""
    return _CHANCE_PAREN.sub("", text) if chance(text) else text


RULE_MARKS = ("stopped", "mentions")
LEDGER_SOURCES = (
    "账本",
    "策略池",
)  # reasons read from the shared database, not from a file of the tree


#: what a stopped, narrowed or failed card's reason opens with; the verdict beside it has said that already
_SAID_FIRST = (
    (re.compile(r"^(?:已关闭|初筛时关闭|试验 |挑错复查：不继续)"), r"(?:关闭|没过|没通过|不达标|初筛时关闭)"),
    (re.compile(r"缩小范围"), r"(?:收窄|缩小范围(?:再看)?)"),
    (re.compile(r"(?:暂存|先放着)$"), r"(?:(?:先)?暂存|先放着)"),
    (re.compile(r"^策略池："), r"(?:已)?在策略池里?，是候选"),
)


def after_verdict(verdict: str, reason: str) -> str:
    """The Chinese reason without a first clause that only repeats the verdict it stands beside."""
    for rx, opening in _SAID_FIRST:
        if rx.search(verdict):
            cut = re.sub(rf"^{opening}(?:，(?:已关闭|没有做试验|没有做检验))?[。，：；]\s*", "", reason)
            return cut or reason
    return reason


def old_rule(row: "Row", written: str = "") -> str:
    """'' | 'stopped' (a closed or held card whose reason is the old line) | 'mentions' (it still quotes it).

    ``written`` is the mark the card carries in ``card_reasons_zh.yaml`` (``rule:``), which wins: the text cannot tell a
    card stopped by the chance from one that failed on the evidence and only mentions it.
    """
    if written in RULE_MARKS:
        return written
    shown = row.reason_zh or strip_chance(row.reason)
    if not chance(shown):
        return ""
    return "stopped" if row.bucket in ("done", "held") else "mentions"


@functools.lru_cache(maxsize=4096)
def read_yaml(text: str, kind: type = dict) -> Tuple[Any, str]:
    """(what the file holds, why it cannot be read: '' or a Chinese line). An unreadable file reads as an empty one.

    The one reader of the page: a file with a slip in it is named on the page and never takes the page down. The result
    is shared between callers, so it is not to be changed.
    """
    try:
        d = yaml.safe_load(text)
    except (yaml.YAMLError, ValueError, RecursionError) as exc:
        mark = getattr(exc, "problem_mark", None)
        return kind(), f"读不出来（第 {mark.line + 1} 行）" if mark else "读不出来"
    if d is None:
        return kind(), ""
    return (d, "") if isinstance(d, kind) else (kind(), "读不出来（内容的格式不对）")


def _yaml(text: str) -> dict:
    return read_yaml(text)[0]


def ids_in(value: Any) -> List[str]:
    """The card ids of a field, whether it was written as a list or as one word."""
    return re.findall(r"IDEA-\d{3,}", str(value or ""))


def unread_files(files: Dict[str, str]) -> Dict[str, str]:
    """path -> why, for every YAML file of the tree that cannot be read."""
    found = {}
    for p in sorted(files):
        if p.endswith((".yaml", ".yml")):
            why = read_yaml(files[p], list if p.endswith("/models.yaml") else dict)[1]
            if why:
                found[p] = why
    return found


def _unread_cards(files: Dict[str, str], known: Dict[str, Any]) -> Dict[str, List[str]]:
    """card -> its own files that cannot be read. Whose file it is: the id the file names, else its folder's name, else the
    card whose text names the folder."""
    out: Dict[str, List[str]] = {}
    for path, why in unread_files(files).items():
        folder, name = path.rsplit("/", 1)
        if name not in ("study.yaml", "signal.yaml", "condition.yaml", "manifest.yaml"):
            continue
        said = re.search(r"^(?:card|idea_ids):.*(?:\n[ \t]*-.*)*", files[path], re.M)
        base = folder.rsplit("/", 1)[1]
        ids = ids_in(said[0]) if said else []
        ids = ids or [f"IDEA-{n}" for n in re.findall(r"idea[-_]?(\d{3})", base, re.I)]
        ids = ids or [c for c, (_, text) in known.items() if base in text]
        for c in dict.fromkeys(ids):
            out.setdefault(c, []).append(f"{name} {why}，阶段可能不对")
    return out


def _decision(eda_md: str) -> Tuple[str, str]:
    m = _CONCLUSION.search(eda_md)
    text = _paragraph(m.group(1), "Lead decision") if m else ""
    word = re.match(r"[*`]*([a-z-]+)", text.lower())
    if not word or word[1] == "pending":
        return "", ""
    return word[1], text


def _edas(
    files: Dict[str, str], moved: Dict[str, str], added: Optional[Dict[str, str]] = None
) -> Dict[str, List[Eda]]:
    out: Dict[str, List[Eda]] = {}
    for path in sorted(p for p in files if p.endswith("/study.yaml")):
        meta, folder = _yaml(files[path]), path.rsplit("/", 1)[0]
        if meta.get("kind") != "eda" or not meta.get("card"):
            continue
        md = files.get(f"{folder}/eda.md", "")
        found = conclusion(md) or {}
        word, text = _decision(md)
        out.setdefault(str(meta["card"]), []).append(
            Eda(
                folder=folder,
                title=str(meta.get("title") or folder.rsplit("/", 1)[1]),
                planned=f"{folder}/eda_plan.md" in files,
                recommendation=found.get("recommendation", ""),
                reason=found.get("reason", "") if found.get("recommendation") else "",
                decision=word,
                concluded=(
                    re.findall(r"20\d\d-\d\d-\d\d", found.get("concluded", "")) or [""]
                )[0],
                decision_text=text,
                moved=moved.get(folder, str(meta.get("date", ""))),
                added=(added or {}).get(folder, ""),
                verdict=plain(str(meta.get("verdict") or "")),
                next_step=plain(str(meta.get("next_step") or "")),
            )
        )
    return out


def _specs(files: Dict[str, str], moved: Dict[str, str]) -> Dict[str, List[Spec]]:
    out: Dict[str, List[Spec]] = {}
    for path in sorted(files):
        if not path.endswith(("/signal.yaml", "/condition.yaml")):
            continue
        folder = path.rsplit("/", 1)[0]
        state = re.search(
            r'"status":\s*"(clear|hold)"', files.get(f"{folder}/precheck.json", "")
        )
        spec = Spec(
            folder.rsplit("/", 1)[1],
            folder,
            state[1] if state else "",
            moved.get(folder, ""),
            f"{folder}/WITHHELD.md" in files,
        )
        for card in ids_in(_yaml(files[path]).get("idea_ids")):
            out.setdefault(card, []).append(spec)
    return out


def _line(text: str, name: str) -> str:
    """The card's last line of that name."""
    found = re.findall(rf"^\*{name}:\*[ ]*(.*)$", text, re.M)
    return found[-1] if found else ""


def _blocked(text: str, reason: str) -> str:
    """The card's last ``blocked by:`` clause: what it still lacks. '' when it says none, names a gate or the lead (a
    decision, not a missing input), or the reason already quotes it."""
    found = re.findall(r"blocked by:\s*([^·\n]*)", text)
    said = plain(found[-1].strip().rstrip(".;"), 260) if found else ""
    if (
        not said
        or re.match(r"none\b", said, re.I)
        or re.search(r"\bgate\b|\(lead,", said)
    ):
        return ""
    return "" if said[:40] in plain(reason, 1200) else said


def _triage(text: str) -> Tuple[str, str]:
    """(method | closed | blocked | open | '', the part of the line that says so)."""
    line = _line(text, "triage")
    if not line:
        return "", ""
    parts = [p.strip() for p in line.split(" · ")]
    verdict = next((p for p in parts if p.startswith("**")), "")
    block = next((p for p in parts if p.startswith("blocked by:")), "")
    why = plain(" · ".join(p for p in (verdict, block) if p))
    if "process card" in line:
        return "method", plain(next(p for p in parts if "process card" in p))
    if re.search(r"closed at triage|no trial asked", verdict):
        return "closed", why
    # a close said in plain words after the bold verdict of the same line; "…, until X" only waits for X
    for p in parts:
        m = re.search(r"(?:^|[.;] )(closed at triage, no trial)\b(?!, until)", p, re.I)
        if m and p != verdict:
            return "closed", plain(p[: m.end()] + ".", 600)
    if re.search(r"waiting on|not testable", verdict):
        return "blocked", why
    if block and not re.match(r"blocked by:\s*none", block):
        return "blocked", why
    return "open", why


def build(
    files: Dict[str, str],
    history: Sequence[Commit],
    ledger: Sequence[Dict],
    pool: Sequence[Dict],
    zh: Dict[str, str],
    today: date,
    running: Optional[Dict[str, List[str]]] = None,
    reasons_zh: Optional[Dict[str, Dict[str, str]]] = None,
) -> List[Row]:
    """One row per card, in card order. ``running``: card id -> ids of the queue's running goals that name it."""
    running = running or {}
    moved = moved_dates(history)
    edas, specs = _edas(files, moved, added_times(history)), _specs(files, moved)
    memo = memo_decisions(files)
    theme_of = {
        c: str(t.get("theme"))
        for p, text in files.items()
        if p.endswith("/theme.yaml")
        for t in [_yaml(text)]
        for c in ids_in(t.get("cards"))
    }
    manifests = {
        p.split("/")[-2]: ids_in(_yaml(t).get("idea_ids"))
        for p, t in files.items()
        if p.endswith("/manifest.yaml")
    }
    proposals = {p: text for p, text in files.items() if p.endswith("/proposal.md")}
    missed = review_missed(files)
    cutoff = (today - timedelta(days=STALE_DAYS)).isoformat()
    known = cards(files.get(IDEAS, ""))
    unread = _unread_cards(files, known)
    out = []
    for cid, (slug, text) in known.items():
        m = re.search(r"\*\*status: ([a-z_-]+)\*\*", text)
        row = Row(cid, slug, str(zh.get(cid, "")), m[1] if m else "")
        row.theme = theme_of.get(cid, "")
        row.edas = sorted(
            edas.get(cid, []), key=_eda_order
        )  # the real sequence, not the folder name
        row.specs = specs.get(cid, [])
        row.unread = list(unread.get(cid, []))
        row.unsure = bool(row.unread)
        books = [
            {**p, "missed": missed.get(str(p.get("run")), "")}
            for p in pool
            if cid in manifests.get(p["strategy_id"], [])
        ]
        told = (reasons_zh or {}).get(cid) or {}
        if not isinstance(told, dict):
            told = {}
            row.unread.append("这张卡的中文理由写错了格式，先显示英文")
        try:
            _fill(row, text, ledger, books, proposals, memo.get(cid), cutoff, told)
        except Exception as exc:  # one card's record never takes the other cards down
            LOG.exception("%s could not be placed", cid)
            _set(row, "held", UNREAD, "", "")
            row.outcome, row.reason_zh, row.zh_gap = "", "", ""
            row.pass_zh, row.review_zh = "", ""
            row.unsure = True
            row.unread.append(f"这张卡的记录读不出来（{type(exc).__name__}），状态不可信")
        row.goals = running.get(cid, [])
        if row.goals and row.bucket != "active":
            row.reason_zh = ""
            row.reason = f"队列里正在做（{'、'.join(row.goals)}）；此前：{row.verdict}"
            row.reason_from, row.bucket = "队列文件", "active"
            row.owner_waits = False
        same = told.get("of") == fingerprint(row.reason)
        written = told.get("rule", "") if same else ""
        row.old_rule = old_rule(row, str(written))
        row.rule_why = str(told.get("why", "")) if written else ""
        if same:  # written for this record; a newer record needs new words
            row.short = str(told.get("short") or "")
            row.how = str(told.get("how") or "")
            row.lacks = str(told.get("lacks") or "")
            row.ask = told["ask"] if isinstance(told.get("ask"), dict) else {}
        row.blocked = (
            _blocked(text, row.reason)
            if row.bucket in ("active", "held", "done")
            else ""
        )
        out.append(row)
    return out


def _fill(
    row: Row,
    text: str,
    ledger: Sequence[Dict],
    books: List[Dict],
    proposals: Dict[str, str],
    memo: Optional[Tuple[str, str]],
    cutoff: str,
    told: Dict[str, Any],
) -> None:
    """The runs of one card, where it stands and its reason in Chinese."""
    cid = row.id
    row.trials = [
        Trial(r["signal_id"], r["verdict"], r["at"].date().isoformat(), r["id"])
        for r in ledger
        if r["trial"] and cid in r["ideas"]
    ]
    row.trials += [  # a run only the card records, unless the ledger holds that run too
        t
        for t in card_runs(text, cid)
        if not any(x.date == t.date and x.verdict == t.verdict for x in row.trials)
    ]
    head = next(
        (
            (p, t)
            for p, t in sorted(proposals.items(), reverse=True)
            if re.search(rf"\b{cid}\b", "\n".join(t.splitlines()[:15]))
            and re.search(r"recommendation:\s*\**\s*(no-go|go)\b", t, re.I)
        ),
        None,
    )
    if row.edas:
        _lead_decision(row.edas[-1], text, memo)
    _place(row, text, books, head, cutoff)
    if told.get("of") == fingerprint(row.reason):
        row.reason_zh = str(told.get("zh", ""))
    elif row.reason and told.get("zh"):
        row.zh_gap = "旧"
    elif row.reason and not re.search("[\u4e00-\u9fff]", row.reason):
        row.zh_gap = "没写"
    row.owner_waits = row.bucket in ("active", "held") and bool(
        _OWNER_WAITS.search(f"{row.reason}\n{row.reason_zh}")
    )


def _eda_order(e: Eda) -> Tuple[str, str, str]:
    """Date the EDA concluded (or its study date), then the time its ``eda.md`` was added, then the folder."""
    day = e.concluded or e.moved
    return (day, e.added, e.folder)


def _lead_decision(eda: Eda, card_text: str, memo: Optional[Tuple[str, str]]) -> None:
    """Fill the lead's decision on the card's latest EDA when its own field says none (it is often left at "pending").

    Read in this order: the ``Lead decision:`` field (already in ``eda.decision``), a dated decision on the card that is
    not older than the EDA's conclusion, the card table of the theme's close memo (the theme is closed).
    """
    if eda.decision:
        return
    since = eda.concluded
    notes = [n for n in lead_notes(card_text) if n[0] >= since]
    if notes:
        day, word, said = notes[-1]
        eda.decision, eda.decision_text, eda.decision_from = (
            word,
            f"{said}（主管，{day}）",
            "主管的决定（卡片）",
        )
    elif memo and eda.run:
        eda.decision, eda.decision_text, eda.decision_from = memo[0], memo[1], "主题结题书"


def _decided(eda: Eda) -> str:
    """The day of the decision on an EDA: the date in its own words, else the day the EDA concluded."""
    said = re.findall(r"20\d\d-\d\d-\d\d", eda.decision_text)[:1]
    return said[0] if said else eda.concluded


def _last_close(text: str) -> Tuple[str, str]:
    """(date, statement) of the newest dated close the lead wrote on the card itself; ('', '') without one."""
    shut = [(day, said) for day, word, said in lead_notes(text) if word == "close"]
    return shut[-1] if shut else ("", "")


def _reopened(row: Row, text: str) -> str:
    """What the card's newest dated ``*reopened:*`` line says while nothing newer closed the card again; '' else.

    A close is an EDA's conclusion or the lead's decision on it, a dated ``closed`` on the card, a failed run, or the
    triage line. On the same day the close stands. A card whose own status is graveyard was not reopened.
    """
    found = _REOPENED.findall(text)
    if not found or row.status == "graveyard":
        return ""
    day = max(d for d, _ in found)
    closed = [t.date for t in row.trials if t.verdict == "FAIL"]
    closed += [d for d, word, _ in lead_notes(text) if word == "close"]
    closed += re.findall(r"^20\d\d-\d\d-\d\d", _line(text, "triage"))
    for e in row.edas:
        closed += [e.concluded, *re.findall(r"20\d\d-\d\d-\d\d", e.decision_text)[:1]]
    if any(d >= day for d in closed if d):
        return ""
    return next(said for d, said in found if d == day)


def picks_on(text: str) -> List[Tuple[str, str]]:
    """The owner's dated ``*pool pick:*`` lines of a card: (date, sentence)."""
    return _PICK.findall(text)


def _picked(row: Row, text: str, reviewed: str) -> str:
    """The owner's ``*pool pick:*`` sentence while it stands, '' otherwise (DX186).

    It needs a recorded PASS and a status that still carries one, and it stands over a failed run, a lead's close or a
    no-go review (``reviewed``) up to its own day: anything later takes it back.
    """
    runs = [t for t in row.trials if t.verdict in ("PASS", "FAIL")]
    if row.status not in CANDIDATE or all(t.verdict == "FAIL" for t in runs):
        return ""
    against = [d for d, word, _ in lead_notes(text) if word == "close"] + [reviewed]
    against += [t.date for t in runs if t.verdict == "FAIL"]
    eda = row.edas[-1] if row.edas else None
    if eda and eda.decision == "close":
        said = re.findall(r"20\d\d-\d\d-\d\d", eda.decision_text)[:1]
        against += said or [eda.concluded]
    return max([(d, s) for d, s in picks_on(text) if d >= max(against)] or [("", "")])[
        1
    ]


def _last(row: Row) -> str:
    dates = [e.moved for e in row.edas] + [s.moved for s in row.specs]
    return max([d for d in dates + [t.date for t in row.trials] if d], default="")


def _set(row: Row, where: str, verdict: str, reason: str, source: str) -> None:
    row.bucket, row.verdict, row.reason, row.reason_from = (
        where,
        verdict,
        plain(reason, 1200),
        source,
    )


def _place(row: Row, text: str, books, proposal, cutoff: str) -> None:
    """Fill the stage, the list, the verdict and the one-line reason."""
    ran = {t.signal_id for t in row.trials}
    unrun = [s for s in row.specs if s.id not in ran]
    eda = row.edas[-1] if row.edas else None
    triage, why = _triage(text)
    has = {
        "eda": bool(row.edas),
        "precheck": bool(row.specs),
        "screen": bool(row.trials),
        "adversarial": bool(proposal),
        "review": bool(books),
        "pool": any(b["state"] != "retired" for b in books),
    }
    row.stage = next((s for s in reversed(STAGES) if has.get(s)), "idea")
    row.steps = [s for s in STAGES if s == "idea" or has.get(s)]
    row.date = (
        _last(row)
        or (re.findall(r"20\d\d-\d\d-\d\d", _line(text, "triage")) or [""])[0]
    )
    row.report = _report(row, proposal)
    active = (row.date or "") >= cutoff
    # a run only the card records does not close the card by itself: the lead has not said so
    kept = [t for t in row.trials if t.source == "ledger"]
    off = [t for t in row.trials if t.source != "ledger"]
    passes = [t for t in kept if t.verdict == "PASS"]
    fails = [t for t in kept if t.verdict == "FAIL"]
    tally, recorded = (
        "，".join(
            f"{len(x)} 次{said[k]}" for x, k in ((passes, "PASS"), (fails, "FAIL")) if x
        )
        for said in (
            RUN_ZH,
            _RECORD_RUN,
        )  # the verdict beside the card, and the record's own words
    )

    again = _reopened(row, text)
    live = [b for b in books if b["state"] != "retired"]
    head = "\n".join(proposal[1].splitlines()[:15]) if proposal else ""
    reviewed = (re.findall(r"20\d\d-\d\d-\d\d", head) or [""])[0]
    pick = _picked(row, text, reviewed)
    newest = max(passes + fails, key=lambda t: (t.date, t.row), default=None)
    shut = [
        said
        for day, word, said in lead_notes(text)
        if word == "close" and newest and day >= newest.date
    ]
    screen = re.sub(r"^20\d\d-\d\d-\d\d\W*", "", _line(text, "screen"))
    if live:
        b = live[0]
        _set(
            row,
            "held",
            f"策略池：{POOL_ZH.get(b['state'], b['state'])}",
            f"{b['strategy_id']}：{_RECORD_REVIEW.get(b['verdict'], '评审结论 ' + b['verdict'])}；这张卡的试验 {recorded or '没有'}",
            "策略池",
        )
    elif pick:
        _set(row, "active", "通过：可以放进策略池", pick, "卡片（你的决定）")
    elif proposal:
        word = re.search(r"recommendation:\s*\**\s*(no-go|go)\b(.*)", proposal[1], re.I)
        go = word[1].lower() == "go"
        first = (
            re.search(  # the whole paragraph: a sentence cut in the middle says nothing
                r"recommendation:.*(?:\n(?![ \t]*$).+)*", proposal[1], re.I | re.M
            )
        )
        _set(
            row,
            "active" if go and active else "held" if go else "done",
            "挑错复查：继续" if go else "挑错复查：不继续",
            f"试验 {recorded}；" + (first[0] if first else ""),
            "对抗性审查",
        )
    elif again and unrun:
        state = _RECORD_PRECHECK[unrun[-1].precheck]
        _set(row, "active" if active else "held", "设定已写，没跑", state, "设定文件")
    elif again:
        said = f"试验 {tally}，之后重新打开" if tally else "重新打开，还没检验"
        _set(row, "active" if active else "held", said, again, "卡片")
    elif newest and newest.verdict == "FAIL":
        _set(
            row,
            "done",
            f"试验 {tally}",
            screen
            or next((t.note for t in fails if t.note), "")
            or _holdout_note(text, row.id, fails)
            or "、".join(t.signal_id for t in fails),
            "卡片的筛选记录" if screen else "账本",
        )
    elif row.status == "graveyard" or (eda and eda.decision == "close") or shut:
        said = (
            eda.decision_text
            if eda and eda.decision_from
            else re.sub(
                r"^[*`]*close[*`\s]*(\([^)]*\))?[\s.,:;—-]*", "", eda.decision_text
            )
            if eda
            else ""
        )
        if len(said) < 40:  # the decision names no reason of its own
            said = eda.reason or eda.verdict if eda else (shut or [why])[-1]
        source = (eda.decision_from or "探索分析") if eda else "卡片"
        last = _last_close(text)
        # closed again after its EDA, or closed by the lead without one: that sentence is the reason
        if last[0] > (_decided(eda) if eda else ""):
            said, source = last[1], "卡片（主管的决定）"
        _set(row, "done", "已关闭", said or "卡片状态为 graveyard", source)
    elif newest:  # a PASS nobody has read yet: the test alone does not make it 通过
        _set(
            row,
            "active" if active else "held",
            f"检验达标，{LEAD_REVIEWS}能不能入池",
            screen or newest.signal_id,
            "卡片的筛选记录" if screen else "账本",
        )
    elif eda and not eda.run and triage == "closed":
        _set(row, "done", "初筛时关闭", eda.verdict or why, "探索分析" if eda.verdict else "初筛")
    elif eda and eda.decision == "conditioner":
        _set(row, "done", "留作辅助条件", eda.decision_text, eda.decision_from or "主管的决定")
    elif eda:
        _eda_open(row, eda, unrun, active)
    elif unrun:
        state = _RECORD_PRECHECK[unrun[-1].precheck]
        _set(row, "active" if active else "held", "设定已写，没跑", state, "设定文件")
    elif triage == "method":
        _set(row, "method", "不做试验", why, "初筛")
    elif triage == "closed":
        _set(row, "done", "初筛时关闭", why, "初筛")
    elif triage == "blocked":
        _set(row, "held", "等条件", why, "初筛")
    else:
        _set(row, "queued", "还没开始", why, "初筛")
    row.outcome = (
        "pass"
        if live or pick
        else "fail"
        if row.trials and row.bucket == "done"
        else ""
    )
    row.pass_zh = pass_note(live, bool(pick))
    if live and row.pass_zh:
        reviewed_ = live[0]["verdict"] in NOT_CLEARED and live[0]["verdict"]
        row.review_zh = "总评审不达标" if reviewed_ else "总评审还没达标"
    if off:
        said = "、".join(f"{t.date} {RUN_ZH.get(t.verdict, t.verdict)}" for t in off)
        row.verdict += f"；另有 {len(off)} 次试验只记在卡片上，不在账本里（{said}）"


def review_missed(files: Mapping[str, str]) -> Dict[str, str]:
    """run -> what its formal review missed, from the numbers committed beside its report (``review_data.NUMBERS``): how
    many of its gates, and the data check when the review was run past it. A run without that file is not in it.
    """
    out = {}
    for path, text in files.items():
        if not path.endswith("/review_page.json"):
            continue
        try:
            said = json.loads(text)
            oks = [bool(g["passed"]) for g in said["gates"].values()]
            oks += [not k["breached"] for k in said["kills"].values()]
        except (ValueError, KeyError, TypeError, AttributeError):
            continue  # the review's own page and its check name a broken file
        lost = oks.count(False)
        words = f"{len(oks)} 道门槛有 {lost} 道没达到" if lost else ""
        if said.get("failed_checks"):
            words += ("，数据检查也是" if lost else "数据检查是") + "跳过去的"
        if words:
            out[path.split("/")[-2]] = words
    return out


def pass_note(live: Sequence[Dict], picked: bool = False) -> str:
    """One sentence for the reader of 通过 (G287): it only says that the card may go into the strategy pool. The formal
    review before paper trading is another step, so a card can have 通过 and an uncleared review at once. '' for a card
    without 通过, for one whose review is cleared, and for one that is past the review (paper or live).

    ``live``: the card's pool entries that are not retired, with ``missed`` from :func:`review_missed`; ``picked``: chosen for the pool and not in it yet.
    """
    if live:
        entry = live[0]
        if entry["state"] != "candidate" or entry["verdict"] == "PASS":
            return ""
        why = NOT_CLEARED.get(entry["verdict"] or "", "上次评审没有写下达标的结论")
        missed = entry.get("missed", "")
        if missed and entry["verdict"] == "FORCED":
            why = f"上次评审 {missed}"  # the skipped check is part of it, and not the whole of it
        elif missed:
            why += f"，{missed}"
        return f"“通过”只表示能进策略池；上模拟盘之前的总评审还没达标：{why}。"
    if picked:
        return "“通过”只表示能进策略池；现在还没进池，上模拟盘之前的总评审也还没做。"
    return ""


def _eda_open(row: Row, eda: Eda, unrun: List[Spec], active: bool) -> None:
    """An EDA whose outcome still leads somewhere."""
    if not eda.run:
        said = ("计划已写，没跑", eda.next_step or "探索分析的计划已提交，还没有结果")
    elif not eda.decision:
        zh = DECISION_ZH.get(eda.recommendation, eda.recommendation)
        said = (f"建议{zh}，{LEAD_REVIEWS}", eda.reason)
    else:
        zh = DECISION_ZH.get(eda.decision, eda.decision)
        why = eda.decision_text if len(eda.decision_text) > 60 else eda.reason
        said = (f"主管决定：{zh}", why)
        if eda.decision == "narrow" and not unrun:
            said = (f"主管决定：{zh}，先不检验", why)
        if unrun and eda.decision == "spec":
            said = (f"设定已写，{PRECHECK_ZH[unrun[-1].precheck]}", why)
    # a narrowed card waits until somebody writes its next step: a spec, or a goal of the queue
    parked = eda.decision in ("parked", "not-run") or (
        eda.decision == "narrow" and not unrun
    )
    _set(
        row,
        "active" if active and not parked else "held",
        *said,
        eda.decision_from or "探索分析",
    )


def _report(row: Row, proposal) -> str:
    if proposal:
        return proposal[0]
    if row.trials:
        ran = {t.signal_id: t.date for t in row.trials}
        done = [s for s in row.specs if s.id in ran and not s.withheld]
        if done:
            return max(done, key=lambda s: ran[s.id]).folder + "/report.md"
    if row.edas:
        e = row.edas[-1]
        return f"{e.folder}/{'eda.md' if e.run else 'eda_plan.md'}"
    return ""
