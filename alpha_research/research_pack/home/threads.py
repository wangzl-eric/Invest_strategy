"""One thread per card (G191): everything on record about a topic, newest first, like an email thread.

Every entry says whether it is a **record** (a ledger row, a pre-check, a merged PR) or a **summary** someone wrote (an
EDA's conclusion, a tracker entry, a discussion note). Nothing outside the repo is scraped: discussions come only from the
lead's notes file.

A title is one Chinese line, written by the script from the kind of event (G284). What was recorded in English, with its ids
and row numbers, is the entry's ``source`` and stands once in the folded 出处 at the end of the thread. A merge that only kept
files or fields in order is counted (``tidy``), never listed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import AbstractSet, Dict, List, Optional, Sequence, Set, Tuple

from alpha_research.research_pack.home import pipeline, words
from alpha_research.research_pack.home.gitsrc import Commit, GitSource, when
from alpha_research.research_tracker import entries as research_tracker

TRACKER = "alpha_research/research/STRATEGY_TRACKER.md"
MODELS = "alpha_research/research/lineage/models.yaml"
_CJK = re.compile("[\u4e00-\u9fff]")
_LINKS_ONLY = re.compile(r"^\*(?:inspired by|related):\*")


@dataclass
class Entry:
    at: str  # "2026-12-19 14:05" or "2026-12-19" when only the day is known
    kind: str  # record | summary
    what: str  # ledger | precheck | pr | eda | pick | decision | tracker | note
    title: str  # one Chinese line; "" = the record is English and says nothing the page can show
    lines: List[str] = field(default_factory=list)
    link: str = ""  # URL or repo path
    who: str = ""
    source: str = (
        ""  # the record as it was written: English titles and reasons, ids, row numbers
    )
    tidy: bool = (
        False  # a merge that changed nothing about the card's state or its results
    )


WIDE = 5  # a merge that touched this many cards is housekeeping for each card its title does not name
STATUS_ZH = {
    "unvalidated": "还没检验",
    "screened-fail": "检验不达标",
    "screened-pass": "检验达标",
    "graveyard": "已结束",
    "proposal": "写了评审提案",
    "pool": "进了策略池",
}


@dataclass
class CardChange:
    """What one commit did to one card."""

    created: bool
    status: Tuple[str, str]  # before, after
    fields: List[str]  # names of the changed lines


def _body(text: str) -> List[str]:
    """The card's lines that carry its content; link lines are kept up by tools and by other cards."""
    return [x for x in text.splitlines() if x.strip() and not _LINKS_ONLY.match(x)]


def _status(text: str) -> str:
    m = re.search(r"\*\*status: ([a-z_-]+)\*\*", text)
    return m[1] if m else ""


def card_changes(
    src: GitSource, history: Sequence[Commit]
) -> Dict[str, Dict[str, CardChange]]:
    """card id -> commit -> what that commit changed on the card."""
    touched = [
        c for c in reversed(history) if any(p == pipeline.IDEAS for _, p in c.files)
    ]
    blobs = src.read(f"{c.sha}:{pipeline.IDEAS}" for c in touched)
    out: Dict[str, Dict[str, CardChange]] = {}
    before: Dict[str, str] = {}
    for c in touched:
        raw = blobs.get(f"{c.sha}:{pipeline.IDEAS}")
        if raw is None:
            continue
        now = {
            k: t for k, (_, t) in pipeline.cards(raw.decode("utf-8", "replace")).items()
        }
        for cid, text in now.items():
            old = before.get(cid)
            if old == text:
                continue
            a, b = _body(old or ""), _body(text)
            if old is not None and a == b:
                continue
            gone = set(a)
            names = [
                (re.match(r"^\*([a-z ]+):\*", x) or [None, "正文"])[1]
                for x in b
                if x not in gone
            ]
            out.setdefault(cid, {})[c.sha] = CardChange(
                old is None,
                (_status(old or ""), _status(text)),
                list(dict.fromkeys(names)),
            )
        before = now
    return out


def tracker_paths(paths: Sequence[str]) -> List[str]:
    """The tracker's files among a commit's paths: the frozen history and the entry files (G220)."""
    return [TRACKER, *research_tracker.entry_paths(paths)]


def tracker_entries(files: Dict[str, str]) -> List[Tuple[str, str, str, str]]:
    """(date, heading, body, file) of every dated entry: the frozen history and each entry file (G220)."""
    return [
        (e.date, e.heading, e.body.strip(), e.path)
        for e in research_tracker.from_texts(files)
    ]


def names(card: str, text: str) -> bool:
    return re.search(rf"\b{card}\b", text) is not None


def families(
    cards: Dict[str, Tuple[str, str]], models: Sequence[dict]
) -> Dict[str, List[str]]:
    """card -> the cards it grew from or that grew from it, directly or through a chain: the ``inspired by``
    links, and the parent links of the model registry between cards."""
    models = [m for m in models if isinstance(m, dict)]
    card_of = {str(m.get("id")): m.get("card") for m in models}
    parent = {c: c for c in cards}

    def root(c: str) -> str:
        while parent[c] != c:
            c = parent[c]
        return c

    def join(a: Optional[str], b: Optional[str]) -> None:
        if a in parent and b in parent:
            parent[root(a)] = root(b)

    for cid, (_, text) in cards.items():
        m = re.search(r"^\*inspired by:\*(.*)$", text, re.M)
        for other in re.findall(r"\b(IDEA-\d{3}|M-\d{3})\b", m[1] if m else ""):
            join(cid, other if other in cards else card_of.get(other))
    for m in models:
        join(m.get("card"), card_of.get(str(m.get("parent"))))
    groups: Dict[str, List[str]] = {}
    for c in cards:
        groups.setdefault(root(c), []).append(c)
    return {c: sorted(x for x in g if x != c) for g in groups.values() for c in g}


def _pr_told(row, commit: Commit, change: Optional[CardChange]) -> List[str]:
    """What a merge did to this card, in words: only what moves the card or its reports. Changed fields, renamed and
    deleted files say nothing about the idea, so they are left out."""
    out = []
    if change:
        a, b = change.status
        if change.created:
            out.append("建卡")
        elif a and b and a != b:
            out.append(f"卡片状态：{STATUS_ZH.get(a, a)} → {STATUS_ZH.get(b, b)}")
    folders = [e.folder for e in row.edas] + [s.folder for s in row.specs]
    for state, path in commit.files:
        if state == "D" or not any(path.startswith(f + "/") for f in folders):
            continue
        name, new = path.rsplit("/", 1)[-1], state == "A"
        told = {
            "eda_plan.md": "写好探索计划" if new else "探索计划更新",
            "eda.md": "写好探索分析" if new else "探索分析更新",
            "signal.yaml": "写好检验的设定" if new else "",
            "condition.yaml": "写好检验的设定" if new else "",
            "report.md": "检验报告写好" if new else "检验报告更新",
        }.get(name, "")
        if name.endswith(".html") and "template" not in name:
            told = "报告页更新"
        if told:
            out.append(told)
    return list(dict.fromkeys(out))


def spread(
    history: Sequence[Commit],
    changes: Dict[str, Dict[str, CardChange]],
    rows: Sequence,
) -> AbstractSet[str]:
    """The merges that touched :data:`WIDE` cards or more, by the card's text or by a file of its folders."""
    touched: Dict[str, Set[str]] = {}
    for card, by in changes.items():
        for sha in by:
            touched.setdefault(sha, set()).add(card)
    owner: Dict[str, Set[str]] = {}
    for r in rows:
        for folder in [e.folder for e in r.edas] + [s.folder for s in r.specs]:
            owner.setdefault(folder, set()).add(r.id)
    depth = {f.count("/") for f in owner}
    for c in history:
        for _, path in c.files:
            parts = path.split("/")
            for d in depth:
                touched.setdefault(c.sha, set()).update(
                    owner.get("/".join(parts[: d + 1]), ())
                )
    return frozenset(sha for sha, cards in touched.items() if len(cards) >= WIDE)


def build(
    row: pipeline.Row,
    history: Sequence[Commit],
    changes: Dict[str, CardChange],
    ledger: Sequence[Dict],
    prechecks: Dict[str, dict],
    tracker: Sequence[Tuple[str, str, str, str]],
    notes: Sequence,
    text: str = "",
    wide: AbstractSet[str] = frozenset(),
) -> List[Entry]:
    """The thread of one card, newest first. ``text`` is the card itself: the owner's pool pick and the lead's dated
    decisions written on it are entries of their own. ``wide``: the merges :func:`spread` found.
    """
    out: List[Entry] = []
    picked = [(d, s) for d, s in pipeline.picks_on(text) if row.outcome == "pass"]
    stands = max((d for d, _ in picked), default="")

    def lead_says(day: str, word: str, said: str, link: str = "") -> Entry:
        zh = pipeline.DECISION_ZH.get(word, word)
        if word == "close" and day <= stands:
            zh += "（后来被你的决定取代）"
        return Entry(
            day,
            "summary",
            "decision",
            f"主管决定：{zh}",
            link=link,
            source=pipeline.plain(said, 900),
        )

    for day, said in picked:
        out.append(
            Entry(
                day,
                "summary",
                "pick",
                "你的决定：通过，可以放进策略池",
                link=pipeline.IDEAS,
                source=pipeline.plain(said, 900),
            )
        )
    mine = [e.folder for e in row.edas] + [s.folder for s in row.specs]
    for c in history:
        change = changes.get(c.sha)
        named = names(row.id, c.title)
        if not (
            named
            or change
            or any(p.startswith(f + "/") for _, p in c.files for f in mine)
        ):
            continue
        did = _pr_told(row, c, change)
        if c.sha in wide and not named and "建卡" not in did:
            did = []
        out.append(
            Entry(
                f"{c.at:%Y-%m-%d %H:%M}",
                "record",
                "pr",
                "；".join(did),
                link=f"pr:{c.pr}" if c.pr else "",
                source=c.title,
                tidy=not did,
            )
        )
    looks: Dict[str, List[Dict]] = {}
    for r in ledger:
        if row.id not in r["ideas"]:
            continue
        if r["look"]:
            looks.setdefault(r["at"].date().isoformat(), []).append(r)
            continue
        kind = "检验一次" if r["trial"] else "重跑一次（不计数）"
        zh = pipeline.RUN_ZH.get(r["verdict"], r["verdict"])
        book = (
            "策略试验账本" if r.get("book") else "信号账本"
        )  # experiment_ledger rows number apart from signal_ledger's
        out.append(
            Entry(
                f"{r['at']:%Y-%m-%d %H:%M}",
                "record",
                "ledger",
                f"{kind}：{zh}",
                source=f"{r['signal_id']}，{book}第 {r['id']} 行，家族 {r['family']}",
            )
        )
    for day, rows in looks.items():
        out.append(
            Entry(
                f"{rows[-1]['at']:%Y-%m-%d %H:%M}",
                "record",
                "ledger",
                f"拿之后的收益看了 {len(rows)} 次（计数的探索检验），结果在探索分析报告里",
                source="信号账本第 " + "、".join(str(r["id"]) for r in rows) + " 行",
            )
        )
    for s in row.specs:
        p = prechecks.get(s.folder)
        if p and p.get("checked_at"):
            at = when(str(p["checked_at"]))
            out.append(
                Entry(
                    f"{at:%Y-%m-%d %H:%M}",
                    "record",
                    "precheck",
                    pipeline.PRECHECK_ZH.get(p.get("status", ""), p.get("status", "")),
                    link=f"{s.folder}/precheck.json",
                    source=s.id,
                )
            )
    told: Set[Tuple[str, str]] = set()
    for e in row.edas:
        if e.run:
            zh = pipeline.DECISION_ZH.get(e.recommendation, e.recommendation)
            out.append(
                Entry(
                    e.concluded or e.moved,
                    "summary",
                    "eda",
                    f"探索做完，建议{zh}",
                    link=f"{e.folder}/eda.md",
                    source=pipeline.plain(e.reason, 900),
                )
            )
        day = re.search(r"20\d\d-\d\d-\d\d", e.decision_text)
        if e.decision and day:
            told.add((day[0], e.decision))
            out.append(
                lead_says(day[0], e.decision, e.decision_text, f"{e.folder}/eda.md")
            )
    for on, word, said in pipeline.lead_notes(text):
        if (on, word) not in told:
            told.add((on, word))
            out.append(lead_says(on, word, said, pipeline.IDEAS))
    for day, head, _, path in tracker:
        if names(row.id, head):
            said = pipeline.plain(re.sub(r"^20\d\d-\d\d-\d\d\s*[—-]*\s*", "", head))
            chinese = bool(_CJK.search(said))
            out.append(
                Entry(
                    day,
                    "summary",
                    "tracker",
                    said if chinese else "",
                    link=path,
                    source="" if chinese else said,
                )
            )
    for n in notes:
        if n.topic == row.id:
            out.append(
                Entry(
                    n.date.isoformat(),
                    "summary",
                    "note",
                    "讨论",
                    [n.text],
                    n.link or "",
                    n.who,
                )
            )
    out.sort(key=order, reverse=True)
    _tell(row, out)
    return out


#: whose words a card's reason is -> the entry it was written for
_REASON_OF = {
    "探索分析": "eda",
    "主管的决定": "decision",
    "卡片（主管的决定）": "decision",
    "卡片（你的决定）": "pick",
}


def _tell(row: pipeline.Row, entries: Sequence[Entry]) -> None:
    """Put the card's Chinese reason under the newest entry it was written for. The head of the page shows it in any case,
    so an entry it does not fit stays without: a card closed after "go and test it", or a reason that names a later day.
    """
    what = _REASON_OF.get(row.reason_from)
    last = row.edas[-1] if row.edas else None
    if what == "eda" and last and last.decision not in ("", last.recommendation):
        what = "decision"  # the lead decided otherwise: the reason is theirs, not the recommendation's
    e = next((e for e in entries if e.what == what), None)
    if not e or not row.reason_zh:
        return
    if any(d > e.at[:10] for d in re.findall(r"20\d\d-\d\d-\d\d", row.reason_zh)):
        return
    if (
        what == "eda"
        and last
        and row.bucket == "done"
        and last.recommendation in ("spec", "screen")
    ):
        return
    e.lines = [words.plain(row.reason_zh)]


#: what follows what within a day when no time is on file: the exploration ends, the lead decides, the owner decides
_LATER = {"eda": " 97", "decision": " 99", "pick": " 99+"}


def order(e: Entry) -> str:
    """A day without a time sorts after that day's timed entries: it was written once they were known. The lead's decision
    comes after the exploration it was made on, the owner's own after all of them."""
    if len(e.at) > 10:
        return e.at
    return e.at + _LATER.get(e.what, " 98")


def decisions(
    row: pipeline.Row, texts: Sequence[Tuple[str, str]]
) -> List[Tuple[str, List[str]]]:
    """(DX id, the records that name it), for the owner decisions named where this card is described."""
    found: Dict[str, Set[str]] = {}
    for where, text in texts:
        for d in re.findall(r"\bDX\d+\b", text):
            found.setdefault(d, set()).add(where)
    return [
        (d, sorted(w)) for d, w in sorted(found.items(), key=lambda x: int(x[0][2:]))
    ]
