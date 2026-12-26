"""One value and one name in every place: E-19 (corrected here, still old there) and E-20 (one thing, two names).

E-19 is checked in seven ways, because the old value hides in different forms:

- a look's t before its lag was corrected, without the corrected one beside it;
- an IC with a t or p beside it that is not the recorded pair;
- words on the hand-kept list of corrections (``headline_numbers.yaml``), without the right ones beside them;
- a number at the top of a page that stands nowhere else on the page;
- a card, study or page that still waits for a decision that has been taken, or whose status contradicts it;
- a ``Lead decision:`` line nobody can read by script, or two of them;
- a file or command that is no longer there.

E-20 compares model names, page names and the names of the owner's book with their registries.

What no check here can see: a wrong number that never had a recorded or listed right one, a number without a label, and
a sentence that is old in its meaning only. Those stay with the second reader (module ``conclude``).
"""

from __future__ import annotations

import os
import re
import subprocess
from collections import defaultdict
from typing import Dict, Iterable, Iterator, List, Optional, Set, Tuple
from urllib.parse import unquote

import yaml

from knowledge.shared.guards import Guard, Hit, Repo, _tracked
from knowledge.shared.guards.record_numbers import (
    IDEAS,
    LAG,
    LIST,
    Record,
    build,
    corrected,
    page,
    plain,
    records,
    same,
    units,
)

REASONS = "alpha_research/research/card_reasons_zh.yaml"
MODELS = "alpha_research/research/lineage/models.yaml"
KINDS = "alpha_research/research/page_kinds.yaml"
RENAMED = "alpha_research/research/report_names.yaml"
DECISIONS = ("close", "spec", "narrow", "conditioner", "parked", "not-run", "pending")
CLOSED = ("graveyard", "screened-fail", "screened-pass")

# --- which card a sentence is about --------------------------------------------------------------------------------

_CARD = re.compile(r"IDEA-\d{3}")
_HEAD = re.compile(r"(?:#+ )?(IDEA-\d{3})\b")
_PLANS = re.compile(r"(?:^|[/_])(?:plan|\w*_plan|precheck|TEMPLATE)\.(?:md|yaml)$")
_NOT_READ = (  # records of the past, other people's texts, generated lists
    "alpha_research/research/tracker/",
    "alpha_research/research/STRATEGY_TRACKER.md",
    "alpha_research/research/pool/",
    "knowledge/studies/INDEX.md",
    "knowledge/studies/_legacy/",
    LIST,
)
_READ = ("alpha_research/research/", "knowledge/studies/", "knowledge/brain/", IDEAS)


def _files(repo: Repo, *kinds: str) -> List[str]:
    """The research records: cards, studies, pages, themes. Plans say what was thought before, so they are left out."""
    ends = tuple(k.lstrip("*") for k in kinds) or (".md", ".yaml", ".html")
    return [
        p
        for p in _tracked(repo.root)
        if p.endswith(ends)
        and p.startswith(_READ)
        and not p.startswith(_NOT_READ)
        and not _PLANS.search(p)
        and _asked(repo, p)
    ]


def _asked(repo: Repo, path: str) -> bool:
    """Whether the check was asked to look at this file."""
    return (repo.root / path).is_file() and (repo.only is None or path in repo.only)


def _own_card(repo: Repo, path: str) -> str:
    """The one card a file belongs to; '' for a file about several."""
    said = set(_CARD.findall(path)) | {
        f"IDEA-{n}" for n in re.findall(r"idea[-_]?(\d{3})", path)
    }
    if not said and path.startswith("knowledge/studies/"):
        study = "/".join(path.split("/")[:3]) + "/study.yaml"
        if (repo.root / study).is_file():
            said = set(re.findall(r"^card: *(IDEA-\d{3})", repo.text(study), re.M))
    return said.pop() if len(said) == 1 else ""


Pieces = Dict[str, List[Tuple[str, int, str]]]


def _pieces_of(repo: Repo) -> Pieces:
    """What every file says about which card; read once, because four of the checks go through all of it."""
    return {path: list(_by_card(repo, path)) for path in _files(repo)}


def _by_card(repo: Repo, path: str) -> Iterator[Tuple[str, int, str]]:
    """(card, line, words) for every piece of a file that is about exactly one card."""
    own, here = _own_card(repo, path), ""
    for line, words in units(repo, path):
        head = _HEAD.match(words)
        if head and (words.startswith("#") or path.endswith(".yaml")):
            here = head[1]
        elif words.startswith("## "):
            here = ""
        card = here or own
        if not card:
            named = set(_CARD.findall(words))
            card = named.pop() if len(named) == 1 else ""
        if card:
            yield card, line, plain(words)
        named = set(_CARD.findall(words)) - {card}
        if card and len(named) == 1 and len(words) < 1500:
            yield named.pop(), line, plain(
                words
            )  # a sentence about another card, on this card's page


# --- numbers -------------------------------------------------------------------------------------------------------

_T = r"(?<![A-Za-z])(?:NW )?t(?: ?值| ?stat)?[\s=:：为是]*(?P<t>[+-]?\d+\.\d{1,2})(?![\d%])"
_MORE_T = re.compile(
    r"(?<![A-Za-z])t(?: ?值)?[\s=:：为是]*[+-]?\d+\.\d+((?:(?:\s*[/,、]\s*|\s+and\s+)[+-]?\d\.\d\d(?!\d))+)"
)
_IC = r"(?:rank IC|rank_ic|RANK_IC|\bIC|信息系数|排序相关|相关系数)(?: mean)?[^\d+\-|]{0,16}(?P<ic>[+-]?0?\.\d{3,4})(?![\d%])"
_PAIR = re.compile(
    _IC + r"(?P<gap>[^|。;；]{0,30}?)" + _T + r"(?:, (?P<bh>BH )?p (?P<p>0\.\d+))?"
)
_LABELLED_T = re.compile(_T)
_CELL = re.compile(r"\| *([+-]?\d+\.\d\d) *(?=\|)")
_LONG = re.compile(
    r"(?<![\d.])[+-]?\d\.\d{3,}(?!\d)"
)  # an IC, which names the look of a table row  # fmt: skip


def _t_values(words: str) -> List[str]:
    """Every number said to be a t, also the later ones of a row such as "t 2.48 / 2.14 / 3.15"."""
    out = [m["t"] for m in _LABELLED_T.finditer(words)]
    for m in _MORE_T.finditer(words):
        out += re.findall(r"[+-]?\d\.\d\d", m[1])
    if re.search(r"(?:^|\|) *(?:\w+[ /])?P7-\d", words):
        out += _CELL.findall(words + " |")
    return [t for t in out if len(t.split(".")[1]) == 2]


def _named(words: str, r: Record, t: str) -> bool:
    """Whether the words give this look's IC, and then this t for it before another t comes."""
    for m in _LONG.finditer(words):
        if same(m[0], r.ic[0]):
            near = re.match(r"[^\d]{0,12}?\bt ?(-?\d\.\d)(?!\d)", words[m.end() :])
            if near and near[1] == t:
                return True
    return False


def _old_t(said_in: Pieces, rec: Dict[str, List[Record]]) -> Iterable[Hit]:
    """A t that a correction replaced. A table made from the saved results may keep it under a note with both values."""
    moved = {
        card: [r for r in rows if r.old_t is not None and r.old_t not in r.t]
        for card, rows in rec.items()
    }
    for path, rows in said_in.items():
        said = [x for x in rows if moved.get(x[0])]
        block: Dict[int, str] = defaultdict(
            str
        )  # a chart with its table is one line of a page  # fmt: skip
        for _, line, words in said:
            block[line] += " " + words
        noted = {
            (card, r.name)
            for card, _, words in said
            for r in moved[card]
            if f"{r.new_t:.2f}" in words and f"{r.old_t:.2f}" in words
        }
        for card, line, words in said:
            values = _t_values(words)
            for r in moved[card]:
                new, old = f"{r.new_t:.2f}", f"{r.old_t:.2f}"
                short = f"{r.old_t:.1f}"  # t 2.1 for 2.06: one decimal counts when the look is named beside it
                if short != f"{r.new_t:.1f}" and _named(words, r, short):
                    if new[:-1] not in words:
                        values = values + [old]
                row = any(same(t, r.old_t) for t in _CELL.findall("| " + words + " |"))
                here = row and any(same(x, r.ic[0]) for x in _LONG.findall(words))
                if not here and not any(same(t, r.old_t) for t in values):
                    continue
                if new in block[line]:
                    continue
                if any(same(old, v) for x in rec[card] for v in x.t):
                    continue  # another recorded t of the card has this value
                table = " | " in words or words.startswith("|") or "ledger_id" in words
                if table and (card, r.name) in noted:
                    continue
                yield Hit(
                    "E-19",
                    path,
                    line,
                    f"{card} {r.name} t {old}",
                    f"this t was corrected to {new} (p {r.p[-2]}, {r.p[-1]} after the family correction; table in"
                    f" {os.path.basename(LAG)}): write the corrected value, or both with the word corrected",
                )


def _pairs(said_in: Pieces, rec: Dict[str, List[Record]]) -> Iterable[Hit]:
    """An IC names the test; the t and p beside it must be that test's."""
    for path, rows in said_in.items():
        for card, line, words in rows:
            for m in _PAIR.finditer(words) if card in rec else ():
                if "P7-" in m["gap"] or " to " in m["gap"]:
                    continue
                tests = [
                    r
                    for r in rec[card]
                    if any(same(m["ic"], v) for v in r.ic + r.extra)
                ]
                if not tests:
                    continue  # an IC of something the record does not hold: nothing to compare with
                right = [
                    v for r in tests for v in r.t + [r.old_t]
                ]  # the old t is _old_t's
                if not any(same(m["t"], v) for v in right):
                    stands = ", ".join(f"{r.name} t {r.t[0]:.2f}" for r in tests)
                    yield Hit("E-19", path, line, f"{card} IC {m['ic']} with t {m['t']}", f"the record has {stands} ({tests[0].source}): write that value")  # fmt: skip
                elif m["p"] and not any(same(m["p"], v) for r in tests for v in r.p):
                    stands = ", ".join(
                        f"{r.name} p {'/'.join(f'{v:.3f}' for v in r.p)}" for r in tests
                    )
                    yield Hit("E-19", path, line, f"{card} IC {m['ic']} with p {m['p']}", f"the record has {stands} ({tests[0].source}): write that value")  # fmt: skip


def _old_words(repo: Repo, said_in: Pieces) -> Iterable[Hit]:
    """Words on the hand-kept list, standing without the ones that replaced them."""
    old: Dict[str, List[dict]] = defaultdict(list)
    for row in corrected(repo):
        old[str(row["card"])].append(row)
    for path, rows in said_in.items():
        for card, line, words in rows:
            for row in old.get(card, []):
                now = row["now"] if isinstance(row["now"], list) else [row["now"]]
                if plain(row["was"]) not in words or any(plain(n) in words for n in now):  # fmt: skip
                    continue
                yield Hit("E-19", path, line, f"{card} {row['was']}", f"corrected to: {now[0]} ({row['source']}). Write that instead")  # fmt: skip


def _list_in_step(repo: Repo) -> Iterable[Hit]:
    if repo.only is not None and LIST not in repo.only:
        return
    if not (repo.root / LIST).is_file():
        return
    said = (yaml.safe_load(repo.text(LIST)) or {}).get("cards") or {}
    now = build(repo)
    for card in sorted(set(said) | set(now)):
        if said.get(card) != now.get(card):
            yield Hit("E-19", LIST, 0, f"{card}: the list and the recorded files differ", "run python -m knowledge.shared.guards.record_numbers and look at what moved")  # fmt: skip


_TOP_NUMBER = re.compile(
    r"(?P<label>夏普|(?<![A-Za-z])t ?值|(?<![A-Za-z])t(?= )|回撤|Sharpe|drawdown)"
    r"(?P<gap>[^\d|。；;+\-]{0,10})(?P<n>[+-]?\d+\.\d{1,3})(?![\d.])"
)
_LINE_OR_OLD = re.compile(
    r"从|原|旧|曾|低于|高过|超过|不到|常用|大约|约|上限|门槛|below|above|from|under|over|about"
)
_NUMBER = re.compile(r"(?<![\d.])\d+\.\d+")
_FIRST_SECTION = re.compile(r"(?:§ ?)?(?:1[.、 ．]|一[、.]|第一)")
_SECOND_SECTION = re.compile(r"(?:§ ?)?(?:2[.、 ．]|二[、.]|第二)")


def _top_of_page(repo: Repo) -> Iterable[Hit]:
    """The box at the top is written by hand; a number in it that the page below never gives is old or wrong."""
    for path in _files(repo, "*.html"):
        if not re.search(r"\d{4}-\d\d-\d\d_[^/]*\.html$", path):
            continue  # templates and parts of pages
        said = [(n, plain(w).replace(",", "")) for n, w in page(repo, path)[0]]
        # a page that opens with "一、先说结论" has its box in section one: the top ends at section two
        opens = any(len(w) < 70 and _FIRST_SECTION.match(w) for _, w in said[:5])
        ends = _SECOND_SECTION if opens else _FIRST_SECTION
        first = next(
            (
                i
                for i, (_, w) in enumerate(said)
                if i > 4 and len(w) < 70 and ends.match(w)
            ),
            min(25, len(said) // 5),
        )
        where: Dict[str, Set[str]] = defaultdict(set)
        for _, words in said:
            for x in _NUMBER.findall(words):
                where[x].add(words)
        for line, words in said[:first]:
            if not re.search(r"[一-鿿]", words) or re.search(r"见|来自", words):
                continue  # an English draft has no box; a cited number has its place
            for m in _TOP_NUMBER.finditer(words):
                n = m["n"].lstrip("+-")
                if _LINE_OR_OLD.search(m["gap"]) or n in ("1.65", "1.64", "1.645"):
                    continue
                if any(
                    same(n, float(x)) and seen - {words} for x, seen in where.items()
                ):
                    continue
                yield Hit("E-19", path, line, f"{m['label'].strip()} {m['n']} at the top of the page", "no other place on this page gives this number: take the one the page gives, or show there where it comes from")  # fmt: skip


# --- decisions -----------------------------------------------------------------------------------------------------

_DECISION = re.compile(r"^Lead decision:[*` ]*([A-Za-z-]*)", re.M)
_STATUS = re.compile(r"\*\*status: ([\w-]+)")
_WAITS = re.compile(
    r"\bwaits? (?:for|on) the lead\b(?!'s (?:list|plan))|\b(?:until|once|when) the lead (?:decides|has decided)\b"
    r"|(?:^|[.;:,(·—-] ?|\band )the lead decides(?= *(?:$|[.;()])| on the card)|\bthe lead has not decided\b|\blead decision (?:is )?pending\b"
    r"|\bdecision pending\b|等主管(?:来)?(?:决定|定|确认|拍板|点头)|主管(?:还没|尚未)(?:决定|定)",
    re.I,
)


def _decisions(repo: Repo) -> Dict[str, Tuple[str, str]]:
    """card -> (decision, file) of its newest exploration that has one."""
    out: Dict[str, Tuple[str, str]] = {}
    for path in sorted(
        p
        for p in _tracked(repo.root)
        if p.startswith("knowledge/studies/") and p.endswith("/eda.md")
    ):
        card, words = _own_card(repo, path), _DECISION.findall(repo.text(path))
        if card and words and words[0].lower() in DECISIONS[:-1]:
            out[card] = (words[0].lower(), path)
    return out


def _decision_lines(repo: Repo) -> Iterable[Hit]:
    for path in _files(repo, "/eda.md"):
        found = list(_DECISION.finditer(repo.text(path)))
        for i, m in enumerate(found):
            line = repo.text(path).count("\n", 0, m.start()) + 1
            if i:
                yield Hit("E-19", path, line, f"second line: {m[0]}", "a study has one decision: keep the one that stands and tell the history in its text")  # fmt: skip
            elif m[1].lower() not in DECISIONS:
                yield Hit("E-19", path, line, m[0], f"start the line with one of: {', '.join(DECISIONS)}")  # fmt: skip


def _status(repo: Repo, taken: Dict[str, Tuple[str, str]]) -> Iterable[Hit]:
    """The card's status, its own words about the decision, and the Chinese reason against the decision that stands."""
    if _asked(repo, IDEAS):
        at = 1
        for part in repo.text(IDEAS).replace("\n### ", "\n\0### ").split("\0"):
            line, at = at, at + part.count("\n")
            head, status = _HEAD.match(part), _STATUS.search(part)
            if not head or head[1] not in taken or not status:
                continue
            word, source = taken[head[1]]
            line += part.count("\n", 0, status.start())
            if word == "close" and status[1] not in CLOSED:
                yield Hit("E-19", IDEAS, line, f"{head[1]} status: {status[1]}", f"the lead closed it ({source}): set the status to graveyard")  # fmt: skip
            if word != "close" and status[1] == "graveyard":
                yield Hit("E-19", IDEAS, line, f"{head[1]} status: {status[1]}", f"the decision that stands is {word} ({source}): set the status, or write the later decision into that file")  # fmt: skip
    if _asked(repo, REASONS):
        for card, line, words in _by_card(repo, REASONS):
            m = re.match(r"zh: ['\"]?(已关闭|维持关闭|关闭|缩小范围)", words)
            word = taken.get(card, ("", ""))[0]
            if m and word and (word == "close") != ("关闭" in m[1]):
                yield Hit("E-19", REASONS, line, f"{card} {m[1]}", f"the decision that stands is {word} ({taken[card][1]}): rewrite the reason")  # fmt: skip


def _still_waiting(said_in: Pieces, taken: Dict[str, Tuple[str, str]]) -> Iterable[Hit]:
    for path, rows in said_in.items():
        for card, line, words in rows:
            if card not in taken:
                continue
            for m in _WAITS.finditer(words):
                around = words[max(0, m.start() - 90) : m.end() + 90]
                if re.search(r"\b(?:history|overtaken|decided since)\b|当时|已经定", around):
                    continue  # told as history
                near = words[max(0, m.start() - 60) : m.end()].strip()
                yield Hit("E-19", path, line, f"{card} … {near}", f"the lead has decided: {taken[card][0]} ({taken[card][1]}). Say what was decided, or name the other question that is open")  # fmt: skip
                break


# --- files and commands that are gone ------------------------------------------------------------------------------

_FILE = re.compile(
    r"(?<![\w/.~\-{])((?:knowledge|alpha_research|docs|scripts|core|config)/[\w./\-]+?"
    r"\.(?:csv\.gz|py|md|yaml|html|ipynb|csv|json|parquet))(?![\w/])"
)
_COMMAND = re.compile(r"python3? -m ((?:alpha_research|knowledge|core)(?:\.\w+)+)")
_LINK = re.compile(r"\]\((?![a-z]+:|/|#|<)([^)\s#]+)")


def _gone(repo: Repo) -> Iterable[Hit]:
    """A file or command a record sends the reader to. Files git ignores live on this machine only and are fine."""
    here = set(_tracked(repo.root))
    folders = {p.rsplit("/", i)[0] for p in here for i in range(1, p.count("/") + 1)}
    found: List[Tuple[str, str, int, str]] = []
    for path in _files(repo):
        if path == RENAMED or "template" in path.lower():
            continue  # the list of old addresses is about files that are gone
        for line, words in units(repo, path):
            for name in _FILE.findall(words):
                found.append((name, path, line, name))
            for name in _LINK.findall(words) if path.endswith(".md") else ():
                if "." not in name and "/" not in name:
                    continue
                full = os.path.normpath(os.path.join(os.path.dirname(path), unquote(name)))  # fmt: skip
                found.append((full, path, line, name))
            for name in _COMMAND.findall(words):
                file = name.replace(".", "/")
                if f"{file}/__main__.py" in here or f"{file}.py" in here:
                    continue
                yield Hit("E-19", path, line, f"python -m {name}", "there is no such command any more: name the one that does this now")  # fmt: skip
    gone = {f for f, *_ in found if f not in here and f not in folders and f != "."}
    gone -= _ignored(repo, gone)
    for full, path, line, name in found:
        if full in gone:
            yield Hit("E-19", path, line, name, "there is no such file: give its present address, or say that it was removed")  # fmt: skip


def _ignored(repo: Repo, paths: Iterable[str]) -> Set[str]:
    asked = sorted(p for p in paths if not p.startswith(".."))
    if not asked:
        return set()
    said = subprocess.run(
        ["git", "-c", "core.quotepath=off", "check-ignore", "--stdin"],
        cwd=repo.root,
        input="\n".join(asked),
        capture_output=True,
        text=True,
    )
    return set(said.stdout.splitlines())


def one_value(repo: Repo) -> Iterable[Hit]:
    """E-19: corrected in one place, still old in another."""
    rec, taken, said_in = records(repo), _decisions(repo), _pieces_of(repo)
    yield from _old_t(said_in, rec)
    yield from _pairs(said_in, rec)
    yield from _old_words(repo, said_in)
    yield from _list_in_step(repo)
    yield from _top_of_page(repo)
    yield from _decision_lines(repo)
    yield from _status(repo, taken)
    yield from _still_waiting(said_in, taken)
    yield from _gone(repo)


# --- E-20: names ---------------------------------------------------------------------------------------------------

_MODEL = re.compile(
    r"(M-\d{3})(?!\d) +([^+\s:：,，。;；、|()（）=＝\"'<>×·…{][^:：,，。;；|()（）=＝\"'<>×·…{]{0,30})"
)
_WORDS = re.compile(r"[a-z]+|\d+(?:/\d+)?|[一-鿿]", re.I)
_TAIL = re.compile(r"\s*(?:的(?:持仓|仓位|目标权重|回撤|收益|净值).*|\s[+-]?\d+(?:\.\d+)?%?|\s对)$")
_SENTENCE = re.compile(r"[，。；=]")  # words after an id that go on about it, or a formula
_NOW = re.compile(r"(?:现在的|今天的?|目前的|原来的|已记录)底仓")  # true on the day it was written only
_PAGE_NAME = re.compile(
    r"\d{4}-\d\d-\d\d_(?:IDEA-\d{3}_)?[^_/]+_(?:数据探索|回测|筛选|事件研究|复核|数据核验|参考资料)\.html$"
)
_BOOK = re.compile(r"基础组合|分散组合|基础账本|核心组合")


def _pieces(name: str) -> Set[str]:
    """Pairs of neighbouring characters and whole Latin words: what two names of one model have in common."""
    seen = _WORDS.findall(name.lower())
    out = {w for w in seen if len(w) > 1}
    for a, b in zip(seen, seen[1:]):
        if len(a) == len(b) == 1:
            out.add(a + b)
    return out


def _model_names(repo: Repo) -> Iterable[Hit]:
    """The name beside a model's id: on pages only, where a curve or a table row carries it."""
    if not (repo.root / MODELS).is_file():
        return
    rows = yaml.safe_load(repo.text(MODELS)) or []
    known = {m["id"]: f"{m.get('short') or ''} {m.get('name') or ''}" for m in rows}
    for path in _files(repo, "*.html"):
        said, curves = page(repo, path)
        full: Dict[str, Dict[str, int]] = defaultdict(dict)
        for line, words in list(curves) + [
            (n, cell.strip(" |")) for n, w in said for cell in w.split(" | ")
        ]:
            m = _MODEL.match(words)
            if not m:
                continue  # in running text the words after an id are a sentence, not a name
            name = _TAIL.sub("", words[5:]).strip()
            if (
                len(_pieces(name)) > 1
                and len(words) < 60
                and not _SENTENCE.search(name)
            ):
                full[name].setdefault(m[1], line)
        for line, words in said:  # an id the registry does not know, wherever it stands
            for i in re.findall(r"(?<![A-Za-z0-9-])M-\d{3}(?!\d)", words):
                if i not in known and not any(i in ids for ids in full.values()):
                    full[i][i] = line
        for name, ids in full.items():
            if len(ids) > 1:
                yield Hit("E-20", path, min(ids.values()), f"{name} = {', '.join(sorted(ids))}", "one name for several models on one page: give each its own name from the registry")  # fmt: skip
        for name, ids in full.items():
            for i, line in ids.items():
                if i not in known:
                    yield Hit("E-20", path, line, f"{i} {name}", f"{i} is not in the registry of models: add it to {MODELS} first")  # fmt: skip
                    continue
                short = known[i].split(" ")[0]
                mine = _pieces(name)
                both = mine & _pieces(known[i])
                other = len(both) * 5 < len(mine) and not any(w.isascii() for w in both)
                book = "底仓" in name and short.endswith("底仓") and short not in name
                if other or book or _NOW.search(name):
                    yield Hit("E-20", path, line, f"{i} {name}", f"the registry calls it: {known[i].strip()[:60]}. Use that name (its short form may be used)")  # fmt: skip


def _pages(repo: Repo) -> Iterable[Hit]:
    """Names of page files (DX177), and entries of the lists of pages that lead nowhere."""
    here = _tracked(repo.root)
    kinds: Dict[str, List[str]] = {}
    if (repo.root / KINDS).is_file():
        kinds = yaml.safe_load(repo.text(KINDS)) or {}
    pieces = [str(x) for rows in kinds.values() for x in rows or []]
    for path in _files(repo, "*.html"):
        if "template" in path or not path.startswith(
            ("knowledge/studies/", "alpha_research/research/")
        ):
            continue
        if not _PAGE_NAME.search(path) and not any(x in path for x in pieces):
            yield Hit("E-20", path, 0, os.path.basename(path), "name the page 日期_IDEA-编号_短名_类型.html, or give its kind in page_kinds.yaml")  # fmt: skip
    for path in filter(lambda p: _asked(repo, p), (KINDS, RENAMED)):
        text = repo.text(path)
        want = (
            [x for x in pieces if x.startswith(("knowledge/", "alpha_research/"))]
            if path == KINDS
            else [str(v) for v in (yaml.safe_load(text).get("renamed") or {}).values()]
        )
        for x in want:
            if not any(p.startswith(x) for p in here):
                line = text[: text.find(x)].count("\n") + 1
                yield Hit("E-20", path, line, x, "no page has this address: correct it or take the line out")  # fmt: skip


def _book_names(repo: Repo) -> Iterable[Hit]:
    """The owner's book is called 底仓. Another word for it beside that one reads as another book."""
    for path in _files(repo, "*.html"):
        said = page(repo, path)[0]
        if not any("底仓" in w for _, w in said):
            continue
        for line, words in said:
            m: Optional[re.Match] = _BOOK.search(words)
            if m:
                yield Hit("E-20", path, line, m[0], "this page also says 底仓: use 底仓 for the book everywhere, or say in words which other book is meant")  # fmt: skip
                break
        for line, words in said:
            if "探索分析" in words:
                yield Hit("E-20", path, line, "探索分析", "the step is called 数据探索 everywhere: use that word")  # fmt: skip
                break


def one_name(repo: Repo) -> Iterable[Hit]:
    """E-20: one thing with several names."""
    yield from _model_names(repo)
    yield from _pages(repo)
    yield from _book_names(repo)


GUARDS: Dict[str, Guard] = {"E-19": one_value, "E-20": one_name}
