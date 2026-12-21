"""Where the work goes (G191): merged PRs by kind, and trials and looks by week.

A merged PR is one piece of work, not an amount of time. The kind is read from the title first and the files second;
what neither decides is ``unclassified`` and listed, never guessed.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import AbstractSet, Dict, List, Sequence, Tuple

from alpha_research.research_pack.home.gitsrc import SGT, Commit

KINDS = ("research", "process", "data", "tooling", "unclassified")
KIND_ZH = {
    "research": "研究产出",
    "process": "流程与规则",
    "data": "数据",
    "tooling": "工具与代码",
    "unclassified": "未分类",
}

# Files nearly every PR touches: they say nothing about its kind.
COMMON = re.compile(
    r"(^|/)(STRATEGY_TRACKER\.md|INDEX\.md|RESEARCH_INDEX\.md|CLAUDE\.md|\.gitignore|DATA_TRACKER\.md|ledger\.jsonl)$"
    r"|^tests/|^docs/repo_layout\.md$|^docs/guides/|^alpha_research/research/tracker/"
)
PATH_KINDS: Sequence[Tuple[str, re.Pattern]] = (
    ("tooling", re.compile(r"^knowledge/shared/")),
    (
        "process",
        re.compile(
            r"^alpha_research/research/(METHODOLOGY|RESEARCH_PHILOSOPHY|methodology_zh)|/factory/"
        ),
    ),
    ("research", re.compile(r"^knowledge/|^alpha_research/research/")),
    ("data", re.compile(r"^alpha_research/quant_data/|^docs/data/|^data/")),
    (
        "process",
        re.compile(
            r"^docs/(plans|calibration)/|^\.claude/|^alpha_research/(lead|audit)/|^EXECUTION_PLAN"
        ),
    ),
    (
        "tooling",
        re.compile(
            r"^(alpha_research|core|dashboard|scripts|bin|infrastructure|config|docs)/|^[^/]+$|^\."
        ),
    ),
)
# Read in this order; the first that matches the title decides.
TITLE_KINDS: Sequence[Tuple[str, re.Pattern]] = (
    ("process", re.compile(r"^UP-\d+\b")),
    ("data", re.compile(r"^(DATA\b|DATA-\d+)")),
    ("tooling", re.compile(r"^(TOOL-\d+|DASH-|FLEX-|WP-)")),
    (
        "process",
        re.compile(
            r"independent check|methodology|\bcharter\b|draft rule|synthetic data", re.I
        ),
    ),
    (
        "research",
        re.compile(
            r"\bIDEA-\d{3}\b|\btriage\b|\btheme\b.*\bclose|\bclose\b.*\btheme\b", re.I
        ),
    ),
)
RULE_ZH = (
    "先看标题：UP- 开头，或写明是独立核对、方法论、规则草稿的，算流程与规则；DATA 开头算数据；"
    "TOOL-、DASH-、FLEX-、WP- 开头算工具与代码；写了卡号（IDEA-NNN）、主题关闭或主题筛查，而且确实改了研究文件的，算研究产出。"
    "标题定不了，再数改动的文件：哪一类超过一半就算哪一类。每个 PR 都会改的文件（研究日志、目录、指南、测试）不数。"
    "两步都定不了的列为未分类。"
)


# The strict share (G196): only what makes a card, an EDA, a trial or a review. A PR of research kind counts when it writes a
# new card or adds or changes one of these files; checks, charters, re-renders and lead boxes never do.
STRICT_PATH = re.compile(
    r"^knowledge/studies/[^/]*_eda_[^/]*/(eda|eda_plan)\.md$"
    r"|^alpha_research/research/(signals|conditions)/[^/]+/(signal|condition|report)\.(yaml|md)$"
    r"|^alpha_research/research/pool/[^/]+/manifest\.yaml$"
    r"|^alpha_research/research/strategies/[^/]+/proposal\.md$"
)
STRICT_NOT = re.compile(
    r"re-?render|rebuil[dt]|regenerat|independent check|\bcheck of\b|\bcharter\b|lead.?s? box|lead_note",
    re.I,
)
STRICT_RULE_ZH = (
    "严格口径只算做出了卡片、探索分析、试验或评审的 PR：在宽口径算研究产出的 PR 里，新写了一张卡片，"
    "或新增、改动了探索分析（eda.md、eda_plan.md）、筛选的设定或报告、策略池的清单、对抗性审查的提案，才算；"
    "标题写着独立核对、章程、重新生成、重新渲染、主管读法的不算。"
)
STRICT_OUT_ZH = {
    "kind": "宽口径就不是研究产出（流程、数据、工具、未分类）",
    "title": "标题是核对、章程、重新生成或重新渲染",
    "files": "没有新卡片，也没有改探索分析、设定、报告、策略池或提案文件（结题书、没有卡片的研究、文献、初筛等）",
}


def strict_kind(commit: Commit, kind: str, new_card: bool) -> Tuple[bool, str]:
    """(counts in the strict share, why not when it does not)."""
    if kind != "research":
        return False, "kind"
    if STRICT_NOT.search(commit.title):
        return False, "title"
    if new_card or any(STRICT_PATH.search(p) for _, p in commit.files):
        return True, ""
    return False, "files"


def path_kind(path: str) -> str:
    """The kind a changed file points to, or '' for a file that says nothing."""
    if COMMON.search(path):
        return ""
    return next((k for k, rx in PATH_KINDS if rx.search(path)), "")


def classify(commit: Commit) -> Tuple[str, str]:
    """(kind, what decided it)."""
    votes = Counter(k for k in (path_kind(p) for _, p in commit.files) if k)
    for kind, rx in TITLE_KINDS:
        m = rx.search(commit.title)
        # A card named in passing is not research output: the PR must also change a research file.
        if m and (kind != "research" or votes["research"]):
            return kind, f"标题：{m.group(0)[:40]}"
    total = sum(votes.values())
    if votes:
        kind, n = votes.most_common(1)[0]
        if 2 * n > total:
            return kind, f"文件：{n}/{total}"
        return "unclassified", "文件：没有哪一类超过一半"
    return "unclassified", "只改了每个 PR 都会改的文件"


def monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


def weeks(today: date, n: int) -> List[date]:
    """The last ``n`` weeks, oldest first, each by its Monday."""
    return [monday(today) - timedelta(days=7 * k) for k in range(n - 1, -1, -1)]


@dataclass
class MergedPR:
    pr: int
    title: str
    at: datetime
    kind: str
    why: str
    strict: bool = False
    strict_out: str = (
        ""  # a key of STRICT_OUT_ZH when the PR is not in the strict share
    )
    source: str = "git"  # git | github: the second has no merge commit of its own on main (it came in through another PR)


def to_pr(
    commit: Commit, new_cards: AbstractSet[str] = frozenset(), source: str = "git"
) -> MergedPR:
    kind, why = classify(commit)
    ok, out = strict_kind(commit, kind, commit.sha in new_cards)
    return MergedPR(commit.pr or 0, commit.title, commit.at, kind, why, ok, out, source)


def merged_prs(
    history: Sequence[Commit], new_cards: AbstractSet[str] = frozenset()
) -> List[MergedPR]:
    """``new_cards``: shas of the commits that wrote a new card."""
    return [to_pr(c, new_cards) for c in history if c.pr is not None]


def by_week(prs: Sequence[MergedPR], mondays: Sequence[date]) -> List[Dict]:
    out = []
    for m in mondays:
        n = Counter(p.kind for p in prs if monday(p.at.date()) == m)
        out.append(
            {
                "week": m,
                "total": sum(n.values()),
                "strict": sum(p.strict for p in prs if monday(p.at.date()) == m),
                **{k: n[k] for k in KINDS},
            }
        )
    return out


def ledger_by_week(
    rows: Sequence[Dict], mondays: Sequence[date], card_runs: Sequence = ()
) -> List[Dict]:
    """Trials (first row of each spec), their passes, and EDA looks, by the Monday of the week in SGT.

    ``card_runs``: trials only a card records (``pipeline.Trial`` with source ``card``); they count as trials on their
    date and are also counted apart in ``off``, so the page can say which the ledger does not hold.
    """
    out = []
    for m in mondays:
        wk = [r for r in rows if monday(r["at"].astimezone(SGT).date()) == m]
        trials = [r for r in wk if r["trial"]]
        off = [t for t in card_runs if monday(date.fromisoformat(t.date)) == m]
        out.append(
            {
                "week": m,
                "trials": len(trials) + len(off),
                "passes": sum(r["verdict"] == "PASS" for r in trials)
                + sum(t.verdict == "PASS" for t in off),
                "looks": sum(r["look"] for r in wk),
                "off": len(off),
            }
        )
    return out
