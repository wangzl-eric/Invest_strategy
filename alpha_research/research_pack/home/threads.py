"""One thread per card (G191): everything on record about a topic, newest first, like an email thread.

Every entry says whether it is a **record** (a ledger row, a pre-check, a merged PR) or a **summary** someone wrote (an
EDA's conclusion, a tracker entry, a discussion note). Nothing outside the repo is scraped: discussions come only from the
lead's notes file.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Set, Tuple

from alpha_research.research_pack.home import pipeline
from alpha_research.research_pack.home.gitsrc import Commit, GitSource, when
from alpha_research.research_tracker import entries as research_tracker

TRACKER = "alpha_research/research/STRATEGY_TRACKER.md"
MODELS = "alpha_research/research/lineage/models.yaml"
_LINKS_ONLY = re.compile(r"^\*(?:inspired by|related):\*")


@dataclass
class Entry:
    at: str  # "2026-12-19 14:05" or "2026-12-19" when only the day is known
    kind: str  # record | summary
    what: str  # ledger | precheck | pr | eda | pick | decision | tracker | note
    title: str
    lines: List[str] = field(default_factory=list)
    link: str = ""  # URL or repo path
    who: str = ""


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


def _pr_lines(row, commit: Commit, change: Optional[CardChange]) -> List[str]:
    out = []
    if change:
        a, b = change.status
        if change.created:
            out.append("建卡")
        elif a != b:
            out.append(f"卡片状态：{a} → {b}")
        fields = [f for f in change.fields if f]
        if not change.created and fields:
            out.append("改了卡片：" + "、".join(fields[:8]))
    folders = [e.folder for e in row.edas] + [s.folder for s in row.specs]
    for state, path in commit.files:
        folder = next((f for f in folders if path.startswith(f + "/")), "")
        name = path.rsplit("/", 1)[-1]
        told = {
            "eda_plan.md": "探索分析计划",
            "eda.md": "探索分析报告",
            "signal.yaml": "研究设定",
            "condition.yaml": "研究设定",
            "report.md": "试验报告",
        }.get(name) or (
            f"报告页 {name}" if name.endswith(".html") and "template" not in name else ""
        )
        if folder and told:
            verb = {"A": "新增", "D": "删除"}.get(state, "更新")
            out.append(f"{verb}：{told}")
    return list(dict.fromkeys(out))


def build(
    row: pipeline.Row,
    history: Sequence[Commit],
    changes: Dict[str, CardChange],
    ledger: Sequence[Dict],
    prechecks: Dict[str, dict],
    tracker: Sequence[Tuple[str, str, str, str]],
    notes: Sequence,
    text: str = "",
) -> List[Entry]:
    """The thread of one card, newest first. ``text`` is the card itself: the owner's pool pick and the lead's dated
    decisions written on it are entries of their own."""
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
            f"主管的决定：{zh}",
            [pipeline.plain(said, 900)],
            link,
            "研究主管",
        )

    for day, said in picked:
        out.append(
            Entry(
                day,
                "summary",
                "pick",
                "你的决定：通过，可以放进策略池",
                [pipeline.plain(said, 900)],
                pipeline.IDEAS,
            )
        )
    mine = [e.folder for e in row.edas] + [s.folder for s in row.specs]
    for c in history:
        did = _pr_lines(row, c, changes.get(c.sha))
        if not did and not names(row.id, c.title):
            continue
        if not did and any(p.startswith(f + "/") for _, p in c.files for f in mine):
            did = ["更新了这张卡的研究文件"]
        others = [
            x for x in dict.fromkeys(re.findall(r"IDEA-\d{3}", c.title)) if x != row.id
        ]
        if did and others and not names(row.id, c.title):
            # the PR is another card's work that edited a line here: say so, so it does not read as work on this card
            did = [f"这个 PR 是 {'、'.join(others)} 的工作，在这张卡上只改了："] + did
        out.append(
            Entry(
                f"{c.at:%Y-%m-%d %H:%M}",
                "record",
                "pr",
                c.title,
                did,
                f"pr:{c.pr}" if c.pr else "",
            )
        )
    looks: Dict[str, List[Dict]] = {}
    for r in ledger:
        if row.id not in r["ideas"]:
            continue
        if r["look"]:
            looks.setdefault(r["at"].date().isoformat(), []).append(r)
            continue
        kind = "试验" if r["trial"] else "重跑（不计数）"
        zh = pipeline.RUN_ZH.get(r["verdict"], r["verdict"])
        book = (
            "策略试验账本" if r.get("book") else "信号账本"
        )  # experiment_ledger rows number apart from signal_ledger's
        out.append(
            Entry(
                f"{r['at']:%Y-%m-%d %H:%M}",
                "record",
                "ledger",
                f"{kind}：{zh}（{r['signal_id']}）",
                [f"{book}第 {r['id']} 行，家族 {r['family']}"],
            )
        )
    for day, rows in looks.items():
        out.append(
            Entry(
                f"{rows[-1]['at']:%Y-%m-%d %H:%M}",
                "record",
                "ledger",
                f"预测性查看 {len(rows)} 次",
                ["信号账本第 " + "、".join(str(r["id"]) for r in rows) + " 行，结果写在探索分析报告里"],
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
                    f"{pipeline.PRECHECK_ZH.get(p.get('status', ''), p.get('status', ''))}（{s.id}）",
                    [],
                    f"{s.folder}/precheck.json",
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
                    f"探索分析的结论：建议{zh}",
                    [pipeline.plain(e.reason, 900)],
                    f"{e.folder}/eda.md",
                    "研究员",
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
    for day, head, body, path in tracker:
        if names(row.id, head):
            out.append(
                Entry(
                    day,
                    "summary",
                    "tracker",
                    pipeline.plain(re.sub(r"^20\d\d-\d\d-\d\d\s*[—-]*\s*", "", head)),
                    [
                        pipeline.plain(x, 600)
                        for x in body.splitlines()
                        if x.startswith("- ")
                    ],
                    path,
                    "研究员",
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
    return sorted(out, key=order, reverse=True)


def order(e: Entry) -> str:
    """A day without a time sorts after that day's timed entries: it was written once they were known. The owner's own
    decision comes after all of them."""
    if len(e.at) > 10:
        return e.at
    return e.at + (" 99+" if e.what == "pick" else " 99")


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
