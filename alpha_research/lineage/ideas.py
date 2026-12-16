"""The cards' ``*inspired by:*`` lines (G146): what each IDEAS card grew from.

The line names IDEAS cards (``[IDEA-085](#idea-085)``), registry models (``M-010``) and a kind of outside source
(``来源：论文``), separated by `` · ``. Lines written after the fact end ``（补记）``; a link read from a related line
rather than from the card's own source line is marked ``（推断）`` after the link.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from alpha_research.lineage.registry import IDEAS

LINE_RE = re.compile(r"^\*inspired by:\*(.*)$", re.M)
CARD_SPLIT = re.compile(r"^### (IDEA-\d{3}) · (\S+)", re.M)
BACKFILL_MARK = "（补记）"
INFERRED_MARK = "（推断）"

# Strategy ids and goal numbers that name a registered model, as they appear in card text.
MODEL_WORDS = {
    "rp_trend_book_v1": "M-010",
    "d8cba4eb": "M-010",
    "base_book_v1": "M-011",
    "sector_rotation_v1": "M-080",
    "vol_conditioned_reversal_v1": "M-081",
    "G137": "M-030",
}
# On card X, "[IDEA-Y] the follow-up ..." means Y grew from X; "[IDEA-Y] the parent ..." means X grew from Y.
FORWARD = re.compile(r"^(the )?(follow-up|derived after|successor|spin-off)", re.I)
BACKWARD = re.compile(
    r"^(the )?(parent|source|grew out|built on|born from|extends|seed)", re.I
)
SOURCE_KINDS = (
    (re.compile(r"\]\((?:private/)?\d{4}/"), "报告摘要"),
    (
        re.compile(
            r"\(\d{4}[a-z]?[,)]|\d{4}, Journal|Journal of|Review of|\bet al\b|& [A-Z][a-z]+ \(\d{4}"
        ),
        "论文",
    ),
    (re.compile(r"owner|DX\d+|负责人", re.I), "负责人的方向"),
    (re.compile(r"research brief|idea feed", re.I), "研究简报"),
    (
        re.compile(
            r"lesson|SCREEN-\d+|VERDICT-\d+|\bEDA\b|study|studies|G\d{2,3}\b", re.I
        ),
        "平台研究",
    ),
    (re.compile(r"EXECUTION_PLAN|plan v2|lead", re.I), "研究计划"),
)


@dataclass
class Card:
    id: str
    slug: str
    text: str
    inspired: Optional[str] = None  # the line's content, None when the card has no line
    links: List[str] = field(default_factory=list)  # IDEA-NNN and M-NNN, in order
    inferred: List[str] = field(default_factory=list)


def cards(path: Path = IDEAS) -> Dict[str, Card]:
    text = Path(path).read_text(encoding="utf-8")
    heads = list(CARD_SPLIT.finditer(text))
    out: Dict[str, Card] = {}
    for n, h in enumerate(heads):
        end = heads[n + 1].start() if n + 1 < len(heads) else len(text)
        body = text[h.start() : end]
        c = Card(h.group(1), h.group(2), body)
        lines = LINE_RE.findall(body)
        if lines:
            c.inspired = lines[0].strip()
            c.links, c.inferred = parse(c.inspired)
        out[c.id] = c
    return out


def parse(line: str) -> Tuple[List[str], List[str]]:
    """(every IDEA/M id the line links, the ones marked inferred)."""
    links, inferred = [], []
    for part in line.split(" · "):
        for mid in re.findall(r"\b(IDEA-\d{3}|M-\d{3})\b", part):
            if mid not in links:
                links.append(mid)
            if INFERRED_MARK in part and mid not in inferred:
                inferred.append(mid)
    return links, inferred


def status(card: Card) -> str:
    m = re.search(r"\*\*status: ([a-z_]+)\*\*", card.text)
    return m.group(1) if m else ""


def title(card: Card) -> str:
    m = re.search(r"^\*\*Statement\.\*\* (.+?)(?:\.|。)", card.text, re.M)
    return m.group(1).strip() if m else card.slug.replace("-", " ")


# ------------------------------------------------------------------------------------------- backfill


def _field(body: str, name: str) -> str:
    m = re.search(rf"^\*{name}:\*(.*)$", body, re.M)
    return m.group(1) if m else ""


def backfill(all_cards: Dict[str, Card], model_ids: set) -> Dict[str, str]:
    """card id -> the backfilled line content, read from the card's source line (certain) and the related lines of
    every card (inferred). Cards that already have a line are left out."""
    inferred: Dict[str, List[str]] = {cid: [] for cid in all_cards}
    for cid, c in all_cards.items():
        for target, phrase in re.findall(
            r"\[(IDEA-\d{3})\]\(#idea-\d{3}\) ([^·]*)", _field(c.text, "related")
        ):
            if target not in all_cards or target == cid:
                continue
            if FORWARD.match(phrase.strip()):
                inferred[target].append(cid)
            elif BACKWARD.match(phrase.strip()):
                inferred[cid].append(target)
    out = {}
    for cid, c in all_cards.items():
        if c.inspired is not None:
            continue
        source = _field(c.text, "source")
        parts, seen = [], set()
        for idea in re.findall(r"IDEA-\d{3}", source):
            if idea != cid and idea in all_cards and idea not in seen:
                parts.append(f"[{idea}](#{idea.lower()})")
                seen.add(idea)
        for word, mid in MODEL_WORDS.items():
            if (
                re.search(rf"\b{re.escape(word)}\b", source)
                and mid in model_ids
                and mid not in seen
            ):
                parts.append(mid)
                seen.add(mid)
        for idea in inferred[cid]:
            if idea not in seen:
                parts.append(f"[{idea}](#{idea.lower()}){INFERRED_MARK}")
                seen.add(idea)
        kinds = [label for rx, label in SOURCE_KINDS if rx.search(source)]
        kinds = list(dict.fromkeys(kinds))
        if kinds:
            parts.append("来源：" + "、".join(kinds))
        if not parts:
            parts.append("来源：卡片没有写明")
        out[cid] = " " + " · ".join(parts) + " " + BACKFILL_MARK
    return out


def write_backfill(path: Path = IDEAS, model_ids: Optional[set] = None) -> int:
    """Insert the backfilled line right after each card's source line. Returns how many cards gained one."""
    from alpha_research.lineage.registry import model_ids as _ids

    all_cards = cards(path)
    lines = backfill(all_cards, set(model_ids if model_ids is not None else _ids()))
    text = Path(path).read_text(encoding="utf-8")
    for cid, content in lines.items():
        body = all_cards[cid].text
        m = re.search(r"^\*source:\*.*$", body, re.M)
        if not m:
            m = re.search(r"^### .*$", body, re.M)
        new_body = body[: m.end()] + "\n*inspired by:*" + content + body[m.end() :]
        text = text.replace(body, new_body, 1)
    Path(path).write_text(text, encoding="utf-8")
    return len(lines)


def check(path: Path = IDEAS, model_ids: Optional[set] = None) -> List[str]:
    """Every card has exactly one inspired-by line, and every IDEA or M id on it exists (and is not the card)."""
    from alpha_research.lineage.registry import model_ids as _ids

    ids = set(model_ids if model_ids is not None else _ids())
    all_cards = cards(path)
    problems = []
    for cid, c in all_cards.items():
        n = len(LINE_RE.findall(c.text))
        if n != 1:
            problems.append(f"{cid}: needs exactly one *inspired by:* line, found {n}")
            continue
        for link in c.links:
            if link == cid:
                problems.append(f"{cid}: inspired by itself")
            elif link.startswith("IDEA-") and link not in all_cards:
                problems.append(f"{cid}: inspired by {link}, which is not a card")
            elif link.startswith("M-") and link not in ids:
                problems.append(
                    f"{cid}: inspired by {link}, which is not in the model registry"
                )
        for a, b in re.findall(r"\[IDEA-(\d{3})\]\(#idea-(\d{3})\)", c.inspired or ""):
            if a != b:
                problems.append(f"{cid}: link [IDEA-{a}] points at #idea-{b}")
    return problems
