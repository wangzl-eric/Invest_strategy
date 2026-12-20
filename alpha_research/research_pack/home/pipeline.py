"""Where every IDEAS card stands (G191), from the records and nothing else.

A card's **stage** is the furthest step a record exists for. Its **list** says whether work is moving. Both are derived
here, because the status on the card alone is too coarse: most open cards read ``unvalidated`` whether they were never
looked at, are in the middle of an EDA, or were closed at triage.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Dict, List, Optional, Sequence, Tuple

import yaml

from alpha_research.lead.deliverables import _CONCLUSION, _field, conclusion
from alpha_research.research_pack.home.gitsrc import Commit

IDEAS = "knowledge/reports/IDEAS.md"
STAGES = ("idea", "eda", "precheck", "screen", "adversarial", "review", "pool")
STAGE_ZH = {
    "idea": "想法",
    "eda": "探索分析",
    "precheck": "预检",
    "screen": "筛选",
    "adversarial": "对抗性审查",
    "review": "正式评审",
    "pool": "策略池",
}
LISTS = ("active", "queued", "held", "done", "method")
LIST_ZH = {
    "active": "进行中",
    "queued": "排队",
    "held": "搁置",
    "done": "已完成",
    "method": "方法卡",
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
    "FORCED": "评审越过前置检查强制跑的（FORCED），不算通过",
    "PROVISIONAL": "评审结论暂定（PROVISIONAL），不算通过",
    "REVISE": "评审结论是要修改（REVISE）",
    "KILL": "评审结论是放弃（KILL）",
    "PASS": "评审通过",
}
DECISION_ZH = {
    "close": "关闭",
    "spec": "写设定",
    "narrow": "收窄",
    "conditioner": "留作条件因子",
    "parked": "暂存",
}
PRECHECK_ZH = {"clear": "预检放行", "hold": "预检拦下", "": "还没有预检"}

_SPLIT = re.compile(r"^### (IDEA-\d{3}) · (\S+)", re.M)
_NEED = re.compile(
    r"^(knowledge/reports/IDEAS\.md"
    r"|knowledge/studies/[^/]+/(study\.yaml|eda\.md|eda_plan\.md)"
    r"|alpha_research/research/(signals|conditions)/[^/]+/(signal\.yaml|condition\.yaml|precheck\.json)"
    r"|alpha_research/research/strategies/[^/]+/proposal\.md"
    r"|alpha_research/research/pool/[^/]+/manifest\.yaml"
    r"|alpha_research/research/themes/[^/]+/theme\.yaml)$"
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


@dataclass
class Eda:
    folder: str
    title: str
    planned: bool
    recommendation: str = ""
    reason: str = ""
    decision: str = ""  # first word of the lead's decision; '' while there is none
    decision_text: str = ""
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
    reason_from: str = ""  # the record the reason is quoted from
    date: str = ""
    theme: str = ""
    report: str = ""  # repo path of the best report, '' when none
    edas: List[Eda] = field(default_factory=list)
    specs: List[Spec] = field(default_factory=list)
    trials: List[Trial] = field(default_factory=list)
    goals: List[str] = field(default_factory=list)  # running goals that name it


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


def _yaml(text: str) -> dict:
    try:
        d = yaml.safe_load(text)
    except yaml.YAMLError:
        return {}
    return d if isinstance(d, dict) else {}


def _decision(eda_md: str) -> Tuple[str, str]:
    m = _CONCLUSION.search(eda_md)
    text = _field(m.group(1), "Lead decision") if m else ""
    word = re.match(r"[*`]*([a-z-]+)", text.lower())
    if not word or word[1] == "pending":
        return "", ""
    return word[1], text


def _edas(files: Dict[str, str], moved: Dict[str, str]) -> Dict[str, List[Eda]]:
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
        )
        for card in _yaml(files[path]).get("idea_ids") or []:
            out.setdefault(str(card), []).append(spec)
    return out


def _line(text: str, name: str) -> str:
    """The card's last line of that name."""
    found = re.findall(rf"^\*{name}:\*[ ]*(.*)$", text, re.M)
    return found[-1] if found else ""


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
    edas, specs = _edas(files, moved), _specs(files, moved)
    theme_of = {
        str(c): str(t.get("theme"))
        for p, text in files.items()
        if p.endswith("/theme.yaml")
        for t in [_yaml(text)]
        for c in t.get("cards") or []
    }
    manifests = {
        p.split("/")[-2]: [str(i) for i in _yaml(t).get("idea_ids") or []]
        for p, t in files.items()
        if p.endswith("/manifest.yaml")
    }
    proposals = {p: text for p, text in files.items() if p.endswith("/proposal.md")}
    cutoff = (today - timedelta(days=STALE_DAYS)).isoformat()
    out = []
    for cid, (slug, text) in cards(files.get(IDEAS, "")).items():
        m = re.search(r"\*\*status: ([a-z_-]+)\*\*", text)
        row = Row(cid, slug, str(zh.get(cid, "")), m[1] if m else "")
        row.theme = theme_of.get(cid, "")
        row.edas = sorted(edas.get(cid, []), key=lambda e: e.folder)
        row.specs = specs.get(cid, [])
        row.trials = [
            Trial(r["signal_id"], r["verdict"], r["at"].date().isoformat(), r["id"])
            for r in ledger
            if r["trial"] and cid in r["ideas"]
        ]
        row.goals = running.get(cid, [])
        books = [p for p in pool if cid in manifests.get(p["strategy_id"], [])]
        head = next(
            (
                (p, t)
                for p, t in sorted(proposals.items(), reverse=True)
                if re.search(rf"\b{cid}\b", "\n".join(t.splitlines()[:15]))
                and re.search(r"recommendation:\s*\**\s*(no-go|go)\b", t, re.I)
            ),
            None,
        )
        _place(row, text, books, head, cutoff)
        told = (reasons_zh or {}).get(cid) or {}
        if told.get("of") == fingerprint(row.reason):
            row.reason_zh = str(told.get("zh", ""))
        if row.goals and row.bucket != "active":
            row.reason_zh = ""
            row.reason = f"队列里正在做（{'、'.join(row.goals)}）；此前：{row.verdict}"
            row.reason_from, row.bucket = "队列文件", "active"
        out.append(row)
    return out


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
    row.date = (
        _last(row)
        or (re.findall(r"20\d\d-\d\d-\d\d", _line(text, "triage")) or [""])[0]
    )
    row.report = _report(row, proposal)
    active = (row.date or "") >= cutoff
    passes = [t for t in row.trials if t.verdict == "PASS"]
    fails = [t for t in row.trials if t.verdict == "FAIL"]
    tally = "，".join(f"{len(x)} 次{z}" for x, z in ((passes, "通过"), (fails, "失败")) if x)

    live = [b for b in books if b["state"] != "retired"]
    if live:
        b = live[0]
        _set(
            row,
            "held",
            f"策略池：{POOL_ZH.get(b['state'], b['state'])}",
            f"{b['strategy_id']}：{REVIEW_ZH.get(b['verdict'], '评审结论 ' + b['verdict'])}；这张卡的试验 {tally or '没有'}",
            "策略池",
        )
    elif proposal:
        word = re.search(r"recommendation:\s*\**\s*(no-go|go)\b(.*)", proposal[1], re.I)
        go = word[1].lower() == "go"
        first = re.search(
            r"recommendation:[^\n]*(?:\n(?!\n)[^\n]*){0,2}", proposal[1], re.I
        )
        _set(
            row,
            "active" if go and active else "held" if go else "done",
            "审查：继续" if go else "审查：不继续",
            f"试验 {tally}；" + (first[0] if first else ""),
            "对抗性审查",
        )
    elif fails and not passes:
        screen = re.sub(r"^20\d\d-\d\d-\d\d\W*", "", _line(text, "screen"))
        _set(
            row,
            "done",
            f"试验 {tally}",
            screen or "、".join(t.signal_id for t in fails),
            "卡片的筛选记录",
        )
    elif row.status == "graveyard" or (eda and eda.decision == "close"):
        said = (
            re.sub(r"^[*`]*close[*`\s]*(\([^)]*\))?[\s.,:;—-]*", "", eda.decision_text)
            if eda
            else ""
        )
        if len(said) < 40:  # the decision names no reason of its own
            said = eda.reason or eda.verdict if eda else why
        _set(row, "done", "已关闭", said or "卡片状态为 graveyard", "探索分析" if eda else "卡片")
    elif eda and not eda.run and triage == "closed":
        _set(row, "done", "初筛时关闭", eda.verdict or why, "探索分析" if eda.verdict else "初筛")
    elif eda and eda.decision == "conditioner":
        _set(row, "done", "留作条件因子", eda.decision_text, "主管的决定")
    elif eda:
        _eda_open(row, eda, unrun, active)
    elif unrun:
        state = PRECHECK_ZH[unrun[-1].precheck]
        _set(row, "active" if active else "held", "设定已写，没跑", state, "设定文件")
    elif triage == "method":
        _set(row, "method", "不做试验", why, "初筛")
    elif triage == "closed":
        _set(row, "done", "初筛时关闭", why, "初筛")
    elif triage == "blocked":
        _set(row, "held", "等条件", why, "初筛")
    else:
        _set(row, "queued", "还没开始", why, "初筛")


def _eda_open(row: Row, eda: Eda, unrun: List[Spec], active: bool) -> None:
    """An EDA whose outcome still leads somewhere."""
    if not eda.run:
        said = ("计划已写，没跑", eda.next_step or "探索分析的计划已提交，还没有结果")
    elif not eda.decision:
        zh = DECISION_ZH.get(eda.recommendation, eda.recommendation)
        said = (f"建议{zh}，等主管决定", eda.reason)
    else:
        zh = DECISION_ZH.get(eda.decision, eda.decision)
        why = eda.decision_text if len(eda.decision_text) > 60 else eda.reason
        said = (f"主管决定：{zh}", why)
        if unrun and eda.decision == "spec":
            said = (f"设定已写，{PRECHECK_ZH[unrun[-1].precheck]}", why)
    parked = eda.decision == "parked"
    _set(row, "active" if active and not parked else "held", *said, "探索分析")


def _report(row: Row, proposal) -> str:
    if proposal:
        return proposal[0]
    if row.trials:
        ran = {t.signal_id: t.date for t in row.trials}
        done = [s for s in row.specs if s.id in ran]
        if done:
            return max(done, key=lambda s: ran[s.id]).folder + "/report.md"
    if row.edas:
        e = row.edas[-1]
        return f"{e.folder}/{'eda.md' if e.run else 'eda_plan.md'}"
    return ""
