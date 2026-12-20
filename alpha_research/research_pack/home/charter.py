"""The research charter in Chinese, held to the English (G191).

``METHODOLOGY.md`` is the authority. ``methodology_zh.yaml`` carries one entry per id with a hash of the English block it
translates, so a changed line shows up as stale instead of leaving an old translation in place.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

import yaml

CHARTER = "alpha_research/research/METHODOLOGY.md"
ZH = "alpha_research/research/methodology_zh.yaml"
CARDS_ZH = "alpha_research/research/cards_zh.yaml"
REPORTING = "alpha_research/research/REPORTING.md"  # the reporting charter; a draft until the owner switches it on
REPORTING_STAGE_ZH = {
    "OP": "给你看的每一页",
    "EA": "探索分析报告",
    "SR": "筛选和评审报告",
    "FC": "失败和关闭",
    "ML": "机器学习页",
    "LB": "主管的框",
    "EM": "每日邮件",
    "SE": "会话的最后一条消息和回复",
    "NO": "永远不出现的东西",
}

# The same line shapes as scripts/check_methodology.py, which refuses a charter that breaks them.
_TRAILER = re.compile(
    r" \*\((?P<source>[^·]+) · (?P<check>.+?)(?: · open: (?P<open>[OQ]\d+(?:, [OQ]\d+)*))?\)\*$"
)
_PRINCIPLE = re.compile(r"^\*\*(?P<id>[PR]\d+)\. (?P<text>.+)\*\*$")
_LINE = re.compile(r"^- \*\*(?P<id>[A-Z]{2}-\d+)(?P<name> [^*]+\.)?\*\* (?P<text>.+)$")

STAGE_ZH = {
    "GL": "名词",
    "ID": "想法与论点",
    "ED": "探索分析",
    "SP": "研究设定与试验之前",
    "TR": "试验与结论",
    "GA": "评审与门槛",
    "BK": "组合",
    "LV": "晋级与实盘",
    "DA": "数据",
    "RE": "报告",
    "TE": "团队分工",
}


@dataclass
class Block:
    """One charter entry: its English text as written, and the facts in its trailer."""

    id: str
    text: str
    source: str = ""
    check: str = ""
    open: List[str] = field(default_factory=list)

    @property
    def body(self) -> str:
        """The text of a glossary or stage line without its id and its trailer; a principle keeps its lines."""
        if not self.text.startswith("- **"):
            return self.text
        return _TRAILER.sub("", re.sub(r"^- \*\*[A-Z]{2}-\d+[^*]*\*\* ", "", self.text))

    @property
    def hash(self) -> str:
        return hashlib.sha256(" ".join(self.text.split()).encode()).hexdigest()[:12]


def parse(markdown: str) -> Dict[str, Block]:
    """Every principle (with its *Why* and *Case*), glossary and stage line, in file order."""
    out: Dict[str, Block] = {}
    lines = markdown.splitlines()
    for n, line in enumerate(lines):
        m = _PRINCIPLE.match(line)
        if m:
            body = [line]
            for later in lines[n + 1 :]:
                if not later.strip():
                    break
                body.append(later)
            out[m["id"]] = Block(m["id"], "\n".join(body))
            continue
        m = _LINE.match(line)
        if m:
            t = _TRAILER.search(line)
            out[m["id"]] = Block(
                m["id"],
                line,
                source=t["source"].strip() if t else "",
                check=t["check"].replace("**", "").strip() if t else "",
                open=re.findall(r"[OQ]\d+", t["open"] or "") if t else [],
            )
    return out


def in_force(markdown: str) -> str:
    """The charter's own status line, without markup ('' when it has none)."""
    m = re.search(r"^\*\*((?:In force|Draft)[^*]*)\*\*", markdown, re.M)
    return m.group(1).strip() if m else ""


def load_zh(text: str) -> dict:
    data = yaml.safe_load(text) or {}
    return {
        "entries": data.get("entries") or {},
        "questions": data.get("questions") or {},
    }


def problems(markdown: str, zh_text: str) -> List[str]:
    """Why the Chinese file does not match the charter; empty when it does."""
    blocks, zh = parse(markdown), load_zh(zh_text)
    entries, questions = zh["entries"], zh["questions"]
    out = [f"{i}: no Chinese entry" for i in blocks if i not in entries]
    out += [f"{i}: not an id of the charter" for i in entries if i not in blocks]
    for i, block in blocks.items():
        e = entries.get(i)
        if e is None:
            continue
        need = ["text"]
        if i.startswith("P"):
            need += ["why", "case"]
        if i.startswith("GL-"):
            need += ["name", "example"]
        out += [f"{i}: `{k}` is empty" for k in need if not str(e.get(k, "")).strip()]
        if e.get("en_hash") != block.hash:
            out.append(
                f"{i}: the English changed after this translation; update it, then "
                f"`python -m alpha_research.research_pack home stamp {i}`"
            )
    marked = {o for b in blocks.values() for o in b.open}
    waiting = {q for q, d in questions.items() if d.get("status") == "open"}
    out += [
        f"{q}: marked open in the charter, not an open question here"
        for q in sorted(marked - waiting)
    ]
    return out


def card_problems(card_ids, cards_zh_text: str) -> List[str]:
    """Lines for ids that are not cards. A card without a line is reported by the page, not here."""
    known = set(card_ids)
    return [
        f"{i}: not a card in IDEAS.md"
        for i in (yaml.safe_load(cards_zh_text) or {})
        if i not in known
    ]


def stamp(root: Path, ids: List[str]) -> List[str]:
    """Record that the named entries were translated from the present English. Returns the ids changed."""
    blocks = parse((root / CHARTER).read_text(encoding="utf-8"))
    path = root / ZH
    text = path.read_text(encoding="utf-8")
    changed = []
    for i in ids:
        if i not in blocks:
            raise ValueError(f"{i} is not an id of the charter")
        new, n = re.subn(
            rf"(^  {re.escape(i)}:\n(?:    .*\n)*?    en_hash: )\S+",
            rf"\g<1>{blocks[i].hash}",
            text,
            flags=re.M,
        )
        if not n:
            raise ValueError(f"{i} has no entry with an en_hash line in {ZH}")
        if new != text:
            changed.append(i)
        text = new
    path.write_text(text, encoding="utf-8")
    return changed
