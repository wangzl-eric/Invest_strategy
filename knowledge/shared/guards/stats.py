"""Checks about tests and rules: E-05 errors too small, E-06 looks not all counted, E-17 the rule that did not run.

They compare texts with committed records (the G238 re-read, ``p7_looks.json``, the specs) and read new study code.
They cannot recompute a t: that needs the data. ``knowledge/shared/guards/right_way.py`` holds the shared way to do it,
and ``tests/unit/test_eda_look_lag.py`` holds the error of the counted looks.
"""

from __future__ import annotations

import ast
import json
import re
from functools import lru_cache
from typing import Any, Dict, Iterable, Iterator, List, NamedTuple, Optional, Tuple

import yaml

from knowledge.shared.guards import Guard, Hit, Repo, day_of
from knowledge.shared.guards.dates import (
    NEW_FROM,
    assigned,
    by_folder,
    calls,
    excused,
    expanded,
    line_at,
    name_of,
    tree_of,
    whole,
)
from knowledge.shared.guards.right_way import ACTED, idle
from knowledge.shared.guards.tied_books import unlisted

LOOKS = "p7_looks.json"
IDEAS = "knowledge/reports/IDEAS.md"
SPECS = (
    "alpha_research/research/signals/*/signal.yaml",
    "alpha_research/research/conditions/*/condition.yaml",
)

# ---------------------------------------------------------------------------------------------- E-05

# The committed list of t values that were recomputed with the right error; the ledger rows stay as recorded.
RIGHT_T = "alpha_research/research/framework_audit/2026-12-22_g238_look_lag.md"
_ROW = re.compile(
    r"^\| (IDEA-\d+) (P7-\d) \| \d+ \| \d+ \| (-?[\d.]+) \| \*\*(-?[\d.]+)\*\*", re.M
)
_T_NEAR = re.compile(r"\bt\b|t 值|t值|统计量")
_TEXTS = (".md", ".yaml", ".html")


class Corrected(NamedTuple):
    look: str
    old: str
    new: str


@lru_cache(maxsize=8)
def _corrections(source: str) -> Dict[str, List[Corrected]]:
    out: Dict[str, List[Corrected]] = {}
    for card, look, old, new in _ROW.findall(source):
        if abs(float(old) - float(new)) >= 0.03:  # a move in the last digit is rounding
            out.setdefault(card, []).append(Corrected(look, old, new))
    return out


def _has(number: str, text: str) -> bool:
    """The number with its sign: a minus may be written -, − or –."""
    digits = re.escape(number.lstrip("-"))
    sign = r"[-−–]\s?" if number.startswith("-") else r"(?<![-−–\d.])"
    return re.search(rf"{sign}{digits}(?![\d%])", text) is not None


def _quotes_t(number: str, text: str) -> bool:
    digits = re.escape(number.lstrip("-"))
    for m in re.finditer(rf"(?<![\d.]){digits}(?![\d%])", text):
        minus = text[max(0, m.start() - 2) : m.start()].strip()[-1:] in ("-", "−", "–")
        near = text[max(0, m.start() - 45) : m.end() + 12]
        if minus == number.startswith("-") and _T_NEAR.search(near):
            return True
    return False


def looks_of(repo: Repo) -> Dict[str, List[Dict[str, Any]]]:
    """{path of p7_looks.json: its rows}"""
    out = {}
    for p in repo.files(f"knowledge/studies/*/{LOOKS}"):
        rows = json.loads(repo.text(p))
        out[p] = (
            [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []
        )
    return out


def _section(text: str, card: str) -> Tuple[int, str]:
    m = re.search(rf"^### {card}\b.*$", text, re.M)
    if not m:
        return 0, ""
    end = text.find("\n### ", m.end())
    return (
        text.count("\n", 0, m.start()),
        text[m.start() : end if end > 0 else len(text)],
    )


def _old_t(repo: Repo) -> Iterator[Hit]:
    """A text that still gives a t the G238 re-read corrected, without the right one beside it."""
    everything = whole(repo)
    if not (repo.root / RIGHT_T).is_file():
        return
    fixes = _corrections(everything.text(RIGHT_T))
    home: Dict[str, List[str]] = {}
    for p, rows in looks_of(everything).items():
        for card in {str(r.get("card")) for r in rows} & set(fixes):
            home.setdefault(p.rsplit("/", 1)[0], []).append(card)
    todo: List[Tuple[str, str]] = []
    for p in repo.files("knowledge/studies/*/*", "knowledge/reports/IDEAS.md"):
        if p == IDEAS:
            todo += [(p, card) for card in fixes]
        elif p.endswith(_TEXTS):
            todo += [(p, card) for card in home.get(p.rsplit("/", 1)[0], [])]
    for p, card in todo:
        if p.endswith(".html"):
            rows = repo.visible(p)
        else:
            skip, text = (
                _section(repo.text(p), card) if p == IDEAS else (0, repo.text(p))
            )
            rows = [(skip + i, s) for i, s in enumerate(text.splitlines(), 1)]
        full = "\n".join(s for _, s in rows)
        wrong = [
            f for f in fixes[card] if _quotes_t(f.old, full) and not _has(f.new, full)
        ]
        if not wrong:
            continue
        line = next((i for i, s in rows if any(_quotes_t(f.old, s) for f in wrong)), 0)
        said = ", ".join(f"{f.look} t {f.old}" for f in wrong)
        right = ", ".join(f"{f.look} t {f.new}" for f in wrong)
        yield Hit(
            "E-05",
            p,
            line,
            f"{card}: {said}",
            f"the error of this t counted the overlapping rows wrongly (G238): give {right}, or put it beside the recorded one",
        )


_ERRORS = {
    "ttest_1samp": "one-sample t-test",
    "ttest_ind": "two-sample t-test",
    "ttest_rel": "paired t-test",
    "sem": "plain standard error",
    "pearsonr": "p-value of a correlation",
    "spearmanr": "p-value of a rank correlation",
    "kendalltau": "p-value of a rank correlation",
    "linregress": "plain regression error",
    "mannwhitneyu": "rank test",
}
_ROOT_N = re.compile(
    r"/\s*\(?\s*(?:np\.|math\.)?sqrt\(\s*(?:len\(|\w*n\w{0,3}\b\s*\)|[\w.\[\]'\"]+\.(?:count|size|shape))"
)
_HAC = ("ols_hac", "mean_nw", "hac_mean_t", "nw_t", "newey_west")
_NO_OVERLAP = "no overlap"


def _own_error(repo: Repo) -> Iterator[Hit]:
    """New study code that makes its own standard error as if every row were a separate observation."""
    fix = (
        "use right_way.mean_t(x, window=...), which counts overlapping windows, missing months and several markets on "
        "one date; or write '# no overlap: why these rows are separate' above the line"
    )
    for folder, paths in by_folder(repo).items():
        if day_of(folder) < NEW_FROM:
            continue
        for p in paths:
            tree = tree_of(repo.text(p))
            if tree is None:
                continue
            found: Dict[int, str] = {}
            for c in calls(tree):
                name = name_of(c.func)
                kw = {k.arg for k in c.keywords}
                if name in _ERRORS:
                    found[c.lineno] = _ERRORS[name]
                elif (
                    name == "fit" and "cov_type" not in kw and "OLS(" in ast.unparse(c)
                ):
                    found[c.lineno] = "plain regression error"
                elif (
                    name in _HAC
                    and not kw & {"lags", "lag", "maxlags"}
                    and len(c.args) < 2
                ):
                    found[
                        c.lineno
                    ] = "the number of overlapping rows is left to a default"
                elif name in _HAC and "reset_index(drop=True)" in expanded(
                    c, assigned(tree), depth=1
                ):
                    found[
                        c.lineno
                    ] = "the dates are dropped, so a gap of years counts as one step"
            for i, s in enumerate(repo.text(p).splitlines(), 1):
                if _ROOT_N.search(s.split("#")[0]):
                    found.setdefault(i, "plain standard error")
            for i, why in sorted(found.items()):
                if not excused(repo, p, i, _NO_OVERLAP):
                    yield Hit("E-05", p, i, line_at(repo, p, i), f"{why}: {fix}")


def too_small(repo: Repo) -> Iterable[Hit]:
    yield from _old_t(repo)
    yield from _own_error(repo)


# ---------------------------------------------------------------------------------------------- E-06

_WORDS = {
    "no": 0,
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "1": 1,
    "2": 2,
    "3": 3,
    "4": 4,
}
_CLAIM = re.compile(
    r"\b(no|zero|one|two|three|four|[1-4]) (?:counted |predictive |P7 |counted predictive )+looks?\b",
    re.I,
)
_NONE_ZH = re.compile(
    r"(?:没有?(?:做|看|用|花)(?:过|任何)?|未做)(?:任何)?(?:一次)?(?:预测(?:检验|查看)|计数查看|查看)"
)
_READ_ZH = re.compile(
    r"(?:做|看|用|花)了?\s?[一两三123]\s?次(?:预测|计数|查看|检验)|20\d\d-\d\d-\d\d[^。\n]{0,30}(?:看|做)了"
)
# a later line of the same text, with its date, that says a look was read after all
_UPDATE = re.compile(r"20\d\d-\d\d-\d\d")
_HYPOTHETICAL = re.compile(
    r"\b(at most|up to|would|could|may|if|plan|cap|budget|allow|left|more|further|another|remain|other|each|not yet)\b"
    r"|IDEA-\d+",
    re.I,
)


def _spec_day(text: str) -> str:
    """The first date in the spec's header: when it was written."""
    m = re.search(r"20\d\d-\d\d-\d\d", text[:1500])
    return m.group(0) if m else ""


def _loaded(repo: Repo, path: str) -> Dict[str, Any]:
    said = yaml.safe_load(repo.text(path))
    return said if isinstance(said, dict) else {}


def not_counted(repo: Repo) -> Iterable[Hit]:
    """Committed looks against the ledger numbers they carry, the looks a text admits, and a new spec's n_trials."""
    everything = whole(repo)
    looks = looks_of(everything)
    seen: Dict[int, str] = {}
    family: Dict[str, int] = {}
    cards: Dict[str, int] = {}
    for p, rows in looks.items():
        for r in rows:
            who = f"{r.get('card')} {r.get('look_id')}"
            number = r.get("ledger_id")
            family[str(r.get("family"))] = family.get(str(r.get("family")), 0) + 1
            cards[str(r.get("card"))] = cards.get(str(r.get("card")), 0) + 1
            if not isinstance(number, int) or r.get("recorded") is not True:
                yield Hit(
                    "E-06",
                    p,
                    0,
                    f"{who} was read but has no ledger row",
                    "record it with python -m alpha_research.signals ledger-late, then put its number in the file",
                )
            elif number in seen:
                yield Hit(
                    "E-06",
                    p,
                    0,
                    f"{who} carries ledger row {number}, which belongs to {seen[number]}",
                    "give each look its own ledger row",
                )
            else:
                seen[number] = who
    for p in repo.files("knowledge/studies/*/eda.md"):
        folder = p.rsplit("/", 1)[0]
        n = len(looks.get(f"{folder}/{LOOKS}", []))
        lines = everything.text(p).splitlines()
        none = next((i for i, s in enumerate(lines, 1) if _NONE_ZH.search(s)), 0)
        if n and none and not any(_READ_ZH.search(x) for x in lines):
            yield Hit(
                "E-06",
                p,
                none,
                _NONE_ZH.search(lines[none - 1])[0],
                f"{LOOKS} of this study holds {n}: give the right count, or say with a date what was read later",
            )
        for i, s in enumerate(lines, 1):
            for m in _CLAIM.finditer(s):
                near = s[max(0, m.start() - 60) : m.end() + 60]
                if _WORDS[m.group(1).lower()] == n or _HYPOTHETICAL.search(near):
                    continue
                later = any(
                    _UPDATE.search(x) and re.search(r"\blooks?\b", x)
                    for x in lines[:12] + lines[i - 1 : i + 6]
                )
                if later:
                    continue
                yield Hit(
                    "E-06",
                    p,
                    i,
                    m.group(0),
                    f"{LOOKS} of this study holds {n}: give the right count, or say with a date what was read later",
                )
    for p in repo.files(*SPECS):
        text = repo.text(p)
        if _spec_day(text) < NEW_FROM:
            continue
        spec = _loaded(repo, p)
        ids = [str(c) for c in spec.get("idea_ids") or [spec.get("idea_id")] if c]
        fam = str(spec.get("family") or (spec.get("base") or {}).get("family"))
        need = max([family.get(fam, 0)] + [cards.get(c, 0) for c in ids]) + 1
        if int(spec.get("n_trials") or 0) < need:
            yield Hit(
                "E-06",
                p,
                0,
                f"n_trials {spec.get('n_trials')} with {need - 1} looks already read in family {fam}",
                f"n_trials must be at least {need}: every look at this family counts, and so does this test",
            )


# ---------------------------------------------------------------------------------------------- E-17

_ON_DAYS = re.compile(
    r"\b(?:sells?|sold|flat|exits?|leaves?|cash)\b[^.\n]{0,60}\b(?:on|the) (?:any|every|each|same|a) days?\b|"
    r"(?:当天|任何一天|每一天|一旦)[^。\n]{0,20}(?:清仓|卖出|卖光|换成现金|关掉)|"
    r"\b(?:to cash|gate|cut|off|out|halved?)\b[^.\n]{0,60}\b(?:on (?:the )?days?|every day|each day|daily)\b"
    r"|\bon days\b|每天(?:看|检查|读)",
    re.I,
)
_MONTH_END = re.compile(r"month[- ]end|monthly rebalanc|月末|每月", re.I)
_RULE = re.compile(
    r"\b(?:stop[- ]loss|re-?entry|circuit breaker|kill switch|no-trade band|drawdown tier|vol(?:atility)? cap|"
    r"max(?:imum)? weight|exposure cap|(?:capped|sold|closed|cut|halved) (?:at|when|if|once))\b|止损|上限|开关|闸门|熔断|不动区间",
    re.I,
)
_BOOK = re.compile(
    r"returns|weights|positions|holdings", re.I
)  # the study saved a book


def _acted_rows(repo: Repo, path: str) -> Optional[List[Dict[str, Any]]]:
    if not (repo.root / path).is_file():
        return None
    rows = json.loads(repo.text(path))
    return rows if isinstance(rows, list) else []


def not_the_rule(repo: Repo) -> Iterable[Hit]:
    """A text that says a rule acts every day where the engine reads it at the month end, and rules nobody counted.

    Also a screen's best-k book that equal scores emptied (tied_books.py)."""
    yield from unlisted(repo)
    for p in repo.files(*SPECS):
        text = repo.text(p)
        spec = _loaded(repo, p)
        step = spec.get("rebalance") or (spec.get("base") or {}).get("rebalance")
        if step != "monthly":
            continue
        header = text.split("\nschema_version", 1)[0]
        m = _ON_DAYS.search(header)
        if m and not _MONTH_END.search(header):
            yield Hit(
                "E-17",
                p,
                text.count("\n", 0, m.start()) + 1,
                " ".join(m.group(0).replace("#", " ").split()),
                "the engine reads this once a month: say 'read at month-end rebalances only', or test the daily rule",
            )
    everything = whole(repo)
    for folder in by_folder(repo, "*.md", ACTED):
        if day_of(folder) < NEW_FROM:
            continue
        texts = [
            p
            for p in everything.files("*.md")
            if p.startswith(folder + "/") and not p.endswith(("plan.md", "README.md"))
        ]
        said = [
            (p, m.group(0)) for p in texts for m in [_RULE.search(repo.text(p))] if m
        ]
        rows = _acted_rows(repo, f"{folder}/{ACTED}")
        if rows is None:
            if said and any(_BOOK.search(p) for p in _names(everything, folder)):
                yield Hit(
                    "E-17",
                    said[0][0],
                    0,
                    f"rule '{said[0][1]}' with no record of how often it acted",
                    f"count it with right_way.acted() and save_acted() ({ACTED} beside the study)",
                )
            continue
        for r in rows:
            problem = idle(r)
            if problem:
                yield Hit("E-17", f"{folder}/{ACTED}", 0, str(r.get("rule")), problem)
            elif r.get("says") and not any(
                str(r["says"]) in repo.text(p) for p in texts
            ):
                yield Hit(
                    "E-17",
                    f"{folder}/{ACTED}",
                    0,
                    str(r["says"]),
                    "this sentence must stand in the study's text, where the reader meets the rule",
                )


def _names(repo: Repo, folder: str) -> List[str]:
    return [p.rsplit("/", 1)[-1] for p in repo.files(f"{folder}/*", f"{folder}/*/*")]


GUARDS: Dict[str, Guard] = {
    "E-05": too_small,
    "E-06": not_counted,
    "E-17": not_the_rule,
}
