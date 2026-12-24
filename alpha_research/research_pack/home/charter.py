"""The research charter in Chinese, held to the English (G191).

``METHODOLOGY.md`` is the authority. ``methodology_zh.yaml`` carries one entry per id with a hash of the English block it
translates, so a changed line shows up as stale instead of leaving an old translation in place.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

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


def _entries(text: str) -> Tuple[dict, List[str]]:
    """(the file's entries that are mappings, what is wrong with it): one slip in a file costs that entry, not the page."""
    from alpha_research.research_pack.home import pipeline

    data, why = pipeline.read_yaml(text)
    odd = [str(k) for k, v in data.items() if not isinstance(v, dict)]
    bad = [why] if why else []
    bad += [f"{'、'.join(odd)} 读不出来（要写成 名字: 内容 的格式）"] if odd else []
    return {str(k): v for k, v in data.items() if isinstance(v, dict)}, bad


def unread(text: str) -> str:
    """Why a file of Chinese lines (``cards_zh.yaml``, ``card_reasons_zh.yaml``) is not read whole, in Chinese, or ''."""
    return "；".join(_entries(text)[1])


def _halves(text: str) -> Tuple[dict, List[str]]:
    """The charter's Chinese file: its ``entries`` and ``questions``, and what is wrong with it."""
    from alpha_research.research_pack.home import pipeline

    data, why = pipeline.read_yaml(text)
    out: Dict[str, dict] = {}
    bad = [why] if why else []
    for half in ("entries", "questions"):
        got = data.get(half) or {}
        if not isinstance(got, dict):
            bad.append(f"{half} 读不出来（内容的格式不对）")
            got = {}
        odd = [str(k) for k, v in got.items() if not isinstance(v, dict)]
        bad += [f"{'、'.join(odd)} 读不出来（要写成 名字: 内容 的格式）"] if odd else []
        out[half] = {str(k): v for k, v in got.items() if isinstance(v, dict)}
    return out, bad


def load_zh(text: str) -> dict:
    return _halves(text)[0]


def zh_unread(text: str) -> str:
    """Why the charter's Chinese file is not read whole, in Chinese, or ''."""
    return "；".join(_halves(text)[1])


def problems(markdown: str, zh_text: str) -> List[str]:
    """Why the Chinese file does not match the charter; empty when it does."""
    blocks, (zh, bad) = parse(markdown), _halves(zh_text)
    entries, questions = zh["entries"], zh["questions"]
    out = [f"{ZH.rsplit('/', 1)[-1]}: {b}" for b in bad]
    out += [f"{i}: no Chinese entry" for i in blocks if i not in entries]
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


def slug_hash(slug: str) -> str:
    """Ties a Chinese card line to the card statement (its slug) it names."""
    return hashlib.sha256(slug.encode()).hexdigest()[:10]


def card_lines(cards_zh_text: str, slugs: Dict[str, str]) -> Dict[str, str]:
    """id -> Chinese line, only where the line was written for the card's present statement."""
    return {
        i: str(v.get("zh", ""))
        for i, v in _entries(cards_zh_text)[0].items()
        if i in slugs and v.get("of") == slug_hash(slugs[i])
    }


def card_problems(slugs: Dict[str, str], cards_zh_text: str) -> List[str]:
    """Lines for ids that are not cards, and lines whose card statement changed since they were written.

    A card without a line is reported by the page, not here.
    """
    found, bad = _entries(cards_zh_text)
    out = [f"{CARDS_ZH.rsplit('/', 1)[-1]}: {b}" for b in bad]
    for i, v in found.items():
        if i not in slugs:
            out.append(f"{i}: not a card in IDEAS.md")
        elif v.get("of") != slug_hash(slugs[i]):
            out.append(
                f"{i}: the card statement changed since its Chinese line was written; translate again, then stamp"
            )
    return out


def stamp(root: Path, ids: List[str]) -> List[str]:
    """Record that the named entries were translated from the present English. Returns the ids changed.

    A charter id (P1, GL-3, ...) is stamped in ``methodology_zh.yaml``, a card id (IDEA-NNN) in ``cards_zh.yaml``.
    """
    rules = [i for i in ids if not i.startswith("IDEA-")]
    changed = _stamp_charter(root, rules) if rules else []
    return changed + _stamp_cards(root, [i for i in ids if i.startswith("IDEA-")])


def _stamp_cards(root: Path, ids: List[str]) -> List[str]:
    if not ids:
        return []
    from alpha_research.research_pack.home import pipeline

    slugs = {
        k: v[0]
        for k, v in pipeline.cards(
            (root / pipeline.IDEAS).read_text(encoding="utf-8")
        ).items()
    }
    path = root / CARDS_ZH
    text, changed = path.read_text(encoding="utf-8"), []
    for i in ids:
        if i not in slugs:
            raise ValueError(f"{i} is not a card of IDEAS.md")
        new, n = re.subn(
            rf"(^{re.escape(i)}:\n  zh: .*\n  of: )\S+",
            rf"\g<1>'{slug_hash(slugs[i])}'",
            text,
            flags=re.M,
        )
        if not n:
            raise ValueError(f"{i} has no line with an `of:` hash in {CARDS_ZH}")
        if new != text:
            changed.append(i)
        text = new
    path.write_text(text, encoding="utf-8")
    return changed


def _stamp_charter(root: Path, ids: List[str]) -> List[str]:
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


def reason_problems(text: str) -> List[str]:
    """``card_reasons_zh.yaml``: each entry has ``zh`` and ``of``; ``rule`` (stopped | mentions) needs a written ``why``.

    Four more may stand there: ``short`` (at most 12 characters: what stopped a card whose test cleared), ``how`` (at most 14:
    what a pass turned out to rest on), ``lacks`` (what it still needs) and ``ask`` (``title``, ``question``, ``default``,
    ``reply``: what its reason leaves with the owner, and the words that settle it).
    """
    from alpha_research.research_pack.home import pipeline

    data, why = pipeline.read_yaml(text)
    out = [f"card_reasons_zh.yaml: {why}"] if why else []
    for cid, e in data.items():
        if (
            not isinstance(e, dict)
            or not {"zh", "of"} <= set(e)
            or set(e) - {"zh", "of", "rule", "why", "short", "how", "lacks", "ask"}
        ):
            out.append(
                f"{cid}: needs zh and of, and optionally rule, why, short, how, lacks and ask"
            )
        elif len(str(e.get("short") or "")) > 12:
            out.append(f"{cid}: short is longer than 12 characters")
        elif len(str(e.get("how") or "")) > 14:
            out.append(f"{cid}: how is longer than 14 characters")
        elif "ask" in e and (
            not isinstance(e["ask"], dict)
            or not all(e["ask"].get(k) for k in ("title", "question"))
            or set(e["ask"]) - {"title", "question", "default", "reply"}
        ):
            out.append(
                f"{cid}: ask needs a title and a question, and may have a default and a reply"
            )
        elif "rule" in e and (
            e["rule"] not in pipeline.RULE_MARKS or not str(e.get("why") or "").strip()
        ):
            out.append(
                f"{cid}: rule must be one of {list(pipeline.RULE_MARKS)} and needs a written why"
            )
        elif "why" in e and "rule" not in e:
            out.append(f"{cid}: why without a rule")
    return out


def unmatched_reasons(rows: Sequence[Any], told: Dict[str, Any]) -> List[str]:
    """Stopped, narrowed and open cards whose Chinese reason is missing or sums up an older record (G265).

    ``rows`` come from ``pipeline.build`` without running goals. Only reasons quoted from a file of this tree count (an EDA,
    the card, a close memo): a run another branch records in the shared ledger must not stop this branch's commit. A
    reason the page already writes in Chinese needs no line.
    """
    from alpha_research.research_pack.home import pipeline

    out = []
    for r in rows:
        first = re.search(r"[A-Za-z\u4e00-\u9fff]", r.reason)
        if (
            r.bucket in ("method", "queued")
            or r.reason_from in pipeline.LEDGER_SOURCES
            or not first
            or first[0] > "\u4dff"
        ):
            continue
        of, entry = pipeline.fingerprint(r.reason), told.get(r.id)
        if not isinstance(entry, dict) or not entry:
            out.append(
                f"{r.id}: no Chinese reason in card_reasons_zh.yaml, the page shows English (write one, of: '{of}')"
            )
        elif entry.get("of") != of:
            out.append(
                f"{r.id}: its English reason changed; correct the Chinese line in card_reasons_zh.yaml, then set of: '{of}'"
            )
    return out
