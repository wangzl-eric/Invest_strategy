"""What a conclusion may rest on: E-10 to E-15 of ``alpha_research/research/lessons.yaml`` (goal G291).

Two kinds of check live here, because a machine can read words but cannot judge a claim.

**E-14 and E-15 are read by the machine.** The pass chance, the power lines (0.20, later 0.10) and counts of "effective
bets" as a reason were abolished on 2026-12-21 (DX165); made-up and resampled markets decide nothing since 2026-12-20
(DX155, DX156). The check looks only at words that *conclude*: a study's ``verdict`` and ``next_step``, a card's EDA line
with its decision, a reason or finding the owner reads, the opening and the conclusion of a report, the lead's box and the
conclusion of a page. An old document may keep its history when one sentence in the same place says that it is history.

**E-10 to E-13 are read by a second person.** Whether a number is true by construction, whether one episode carries the
result, whether the good half was picked afterwards and whether a sentence explains more than was measured: a pattern
cannot say. So from 2026-12-24 a new or changed page needs a second reader's record (``reading.py``), and the check
refuses a page without one, one written by the author, one with empty or copied answers, and one whose numbers,
conclusion or explanations changed after the reading.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from typing import Callable, Dict, Iterable, Iterator, List, Optional, Tuple

from knowledge.shared.guards import Hit, Repo, day_of, reading

ABOLISHED = (
    "2026-12-21"  # DX165: the day the computed pass chance stopped being a reason
)

# --------------------------------------------------------------------------------------------------------- the words

_NUM = r"(?:0?\.\d+|\d+(?:\.\d+)?%|\d+/\d+|\d+ (?:of|in|times in) \d+)"
_CHANCE = re.compile(
    r"pass(?:ing)?[- ](?:chance|probabilit)\w*|chances? (?:of|to) (?:a )?pass(?:ing)?\b"
    r"|pass(?:es)? with probability|probability of (?:a )?pass(?:ing)?\b"
    r"|\b(?:not |under)-?powered\b|\bpowered\b(?= (?:family|reads?|looks?|trials?|test))"
    r"|\bpower lines?\b"
    rf"|\bpower\b(?:[ ,:(=*]+(?:at|of|the|is|was|about|only|under|read|prior|written|measured|sample|for|designs?|quarterly|to"
    rf"|n_trials|and|high|end|plausible|timing|ic|is|\d\b|0\.\d+)){{0,9}}[ ,:(=*]*{_NUM}"
    r"|\b(?:low|no|little|enough|too little|statistical) power\b(?! (?:reads?|checks?|tables?)\b)|has no power"
    r"|\bB_?\{?eq\}?|\b0\.[12]0 (?:power|stop|pass) line\b|\b20% (?:power |stop )?line\b"
    r"|\b(?:under|below|reach\w*) (?:the |a |its )?(?:plan's |theme's )?(?:0\.20|20%) line\b"
    r"|\b(?:run|trial|holdout)\b[^.;]{0,60}\(0\.\d+, line 0\.[12]0\b|DX130\b|DX161\b"
    r"|(?:\b(?:chances?|probability|odds) (?:of|to) (?:detect\w*|see\w*|find\w*)[^.;]{0,40}"
    rf"{_NUM})|\b(?:detection|detecting) (?:chance|probabilit)\w*"
    r"|\bwould (?:only )?(?:see|find|detect)\b[^.;]{0,60}\b(?:one|two|three|1|2|3) (?:times? )?(?:in|out of) (?:ten|five|20|10|100|a hundred)\b"
    r"|通过(?:的)?(?:概率|机会|可能)|(?:过关|达标|检出|查出来|测出来|看出来)(?:的)?(?:概率|机会|可能性?)|功效|检验力",
    re.I,
)
_BETS = re.compile(
    r"effective (?:independent |separate )?bets|independent bets|separate bets|effective breadth|有效下注|独立下注",
    re.I,
)
# A count of bets is a plain description until a sentence uses it to decide.
_DECIDES = re.compile(
    r"too few|too thin|\benough\b|\bunder\b|\bbelow\b|short of|\bmore (?:independent|effective|separate)\b"
    r"|不够|太少|低于|不到|没到|关闭|收窄",
    re.I,
)
_WORLDS = re.compile(
    r"(?:synthetic|simulated|made-up|artificial|invented|fake) (?:\w+ ){0,2}?"
    r"(?:worlds?|markets?|power|paths?|histor(?:y|ies)|signals?|prices?|returns?|samples?|years?|check)"
    r"|\bplanted (?:\w+ ){0,2}?(?:test|check|pattern|signal|effect|timing|IC|k)\b"
    r"|\b\d+ of \d+ (?:worlds|paths|draws|simulations)\b|monte[- ]carlo|noise worlds?"
    r"|(?:block[- ])?bootstrap(?:ped)? \$?p\b|resampl\w+ (?:p\b|markets?|histor|months|returns)"
    r"|随机(?:生成|造|编)[^。；]{0,12}(?:价格|行情|市场|收益|曲线)|(?:生成|造|编)[^。；]{0,10}随机(?:的)?(?:价格|行情|市场|收益|曲线)"
    r"|\b(?:random(?:ly generated)?|computer[- ]generated) (?:\w+ )?(?:prices?|markets?|paths?|returns|series)\b"
    r"|(?:合成|模拟|人造|编出来|造出来|假)的?(?:世界|市场|行情|历史|价格|收益)|重抽样|自助法|蒙特卡洛",
    re.I,
)
# One of these in the same place says "history, not a reason"; plain "history" does not ("the history is too short").
_SAID = re.compile(
    r"DX1(?:65|55|56)\b|abolish|no longer (?:a |count|decide|used)|no evidence|not evidence|superseded"
    r"|not a reason|\bhistory:|\(history|(?:are|is|as) history\b|History\.|withdrawn"
    r"|作废|停用|旧办法|只作历史|废除|废掉|取消|现在(?:都)?不用|不再(?:用|是|算|作)|不算(?:证据|理由|数)|不是(?:证据|理由)|旧规矩|（历史|是历史|历史记录",
    re.I,
)
# Allowed uses of made-up data: checking that code works says nothing about a market.
_CODE = re.compile(
    r"unit test|code (?:check|test|path|works)|checks? (?:the|that the) code|pipeline works|known answer|kernel model|numerical"
    r"|代码|程序(?:对不对|检查)|管线",
    re.I,
)

FIX_14 = (
    "Give a reason that still holds (what the real data showed, who pays, the cost). If the old pass chance or power "
    "number stays, say in the same place that it was abolished on 2026-12-21 (DX165) and is history."
)
FIX_15 = (
    "Rest the conclusion on real history. If the made-up or resampled number stays, say in the same place that it is no "
    "evidence (DX155) and what the real data showed."
)

# ------------------------------------------------------------------------------------------------ where a study concludes


@dataclass(frozen=True)
class Block:
    """Words that conclude something, the line they start on, and whether their place says 'this is history'."""

    line: int
    words: str
    said: bool


_LEAD_IN = re.compile(
    r"\s*[-*>]*\s*\**(?:Recommendation|Reason|Lead decision|Concluded|Conclusion|Verdict|In one paragraph|Outcome|结论|建议"
    r"|一段话)\b",
    re.I,
)
_COMMENT = re.compile(r"(?s)<!--.*?-->")
_NOT_OPENING = re.compile(r"^(?:\||!\[|```|\s*$)")


def _markdown(text: str, day: str) -> Iterator[Block]:
    """The opening, the concluding sections and the 'Recommendation:' paragraphs of a report."""
    text = _COMMENT.sub(lambda m: "\n" * m[0].count("\n"), text)
    lines = text.splitlines()
    first = next((n for n, s in enumerate(lines) if s.startswith("## ")), len(lines))
    top = " ".join(lines[: max(first, 1)])
    history = bool(_SAID.search(top)) and day < ABOLISHED
    concluding, part, start = True, [], 0
    for n, s in enumerate(lines + [""], 1):
        if s.startswith("#"):
            concluding = n <= first or bool(reading.CONCLUDES.search(s))
        if s.strip() and not s.startswith("#"):
            if not part:
                start = n
            part.append(s)
            continue
        if part and (concluding or _LEAD_IN.match(part[0])):
            words = " ".join(p for p in part if not _NOT_OPENING.match(p))
            if words:
                yield Block(start, words, history or bool(_SAID.search(words)))
        part = []


_FIELD = re.compile(r"^(\s*(?:- )?)([A-Za-z_][\w-]*):\s?(.*)$")


def _fields(text: str, names: Tuple[str, ...]) -> Iterator[Block]:
    """The named fields of a yaml file, continuation lines included. Read as text to keep the line numbers."""
    start, words, inside, depth = 0, [], False, 0
    for n, s in enumerate(text.splitlines() + ["end:"], 1):
        m = _FIELD.match(s)
        if m and (not inside or len(m[1]) <= depth):
            if inside:
                said = " ".join(words)
                yield Block(start, said, bool(_SAID.search(said)))
            inside, depth, start, words = m[2] in names, len(m[1]), n, [m[3]]
        elif inside:
            words.append(s.strip())


_CARD_FIELDS = (
    "*eda:*",
    "**To test later.**",
    "**Statement.**",
    "**Evidence so far.**",
)


def _cards(text: str) -> Iterator[Block]:
    """The card lines that hold a decision or are read as true today; a dated triage line is a record of its day."""
    for n, s in enumerate(text.splitlines(), 1):
        if s.lstrip("-| ").startswith(_CARD_FIELDS) or "**lead decision" in s:
            yield Block(n, s, bool(_SAID.search(s)))


def _entries(text: str) -> Iterator[Block]:
    """Each entry of the verdict list as one place: a note anywhere in it covers it."""
    start, part = 0, []
    for n, s in enumerate(text.splitlines() + ["## end"], 1):
        if re.match(r"#{2,3} ", s):
            words = " ".join(part)
            if "VERDICT-" in words[:200]:
                yield Block(start, words, bool(_SAID.search(words)))
            start, part = n, []
        part.append(s)


_PARA = re.compile(r"(?i)</(?:p|li|div|td|tr|h[1-6]|figcaption|section)>|<br\s*/?>")
_TAG = re.compile(r"<[^>]+>")


def _page(page: str, day: str) -> Iterator[Block]:
    """The opening, the lead's box and the concluding sections of a page, one paragraph at a time."""
    old = day < ABOLISHED
    spans = reading.concluding_spans(page)
    said = [bool(_SAID.search(_words(page[lo:hi]))) for lo, hi in spans]
    boxes = [n for n, (lo, _) in enumerate(spans) if page.startswith("<section", lo)]
    # An older page keeps its text; a note in its opening or in the lead's box above it speaks for the whole page.
    noted = old and any(said[n] for n in [0, *boxes])
    for (lo, hi), marked in zip(spans, said):
        at, line = lo, page.count("\n", 0, lo) + 1
        for m in [*_PARA.finditer(page, lo, hi), None]:
            piece = page[at : m.start() if m else hi]
            words = _words(piece)
            if words:
                skip = len(piece) - len(piece.lstrip())
                first = line + piece.count("\n", 0, skip)
                history = noted or (old and marked) or bool(_SAID.search(words))
                yield Block(first, words, history)
            if m:
                line += page.count("\n", at, m.end())
                at = m.end()


def _words(markup: str) -> str:
    return " ".join(html.unescape(_TAG.sub("", markup)).split())


_REASONS = (
    "alpha_research/research/card_reasons_zh.yaml",
    "alpha_research/research/cards_zh.yaml",
    "alpha_research/research/lineage/models.yaml",
)
_TOLD = ("zh", "lacks", "short", "ask", "status", "why_zh", "verdict")
_REPORTS = r"/(?:eda|report|results|README|close_memo|share_report|sandbox)\.md$"
# Whose subject is the abolished method itself; every sentence there is about it.
_ABOUT_IT = (
    "2026-12-20_simulation_calibration",
    "2026-12-03_power_scout",
    "_audit_all_experiments/",
)
_NOT_READ = (
    "/_legacy/",
    "/templates/",
    "template.html",
    "TEMPLATE",
    "/plan",
    "eda_plan",
)


def _in_scope(path: str) -> bool:
    return not any(s in path for s in _ABOUT_IT + _NOT_READ)


def concluding(repo: Repo) -> List[Tuple[str, Block]]:
    """Every place of the repository that concludes something about a market, read once for both checks."""
    kept = repo.__dict__.setdefault("_concluding", [])
    if not kept:
        kept.extend(_concluding(repo))
    return kept


_STUDIES = "knowledge/studies/"


def _concluding(repo: Repo) -> Iterator[Tuple[str, Block]]:
    for path in filter(
        _in_scope, reading.chosen(repo, _STUDIES, names=r"/study\.yaml$")
    ):
        for b in _fields(repo.text(path), ("verdict", "next_step")):
            yield path, b
    told = reading.chosen(repo, _STUDIES, names=r"/findings\.yaml$")
    for path in told + reading.chosen(repo, *_REASONS, names=r"\.yaml$"):
        for b in _fields(repo.text(path), _TOLD):
            yield path, b
    for path in reading.chosen(repo, reading.CARDS, names=r"\.md$"):
        for b in _cards(repo.text(path)):
            yield path, b
    for path in reading.chosen(repo, "knowledge/brain/VERDICTS.md", names=r"\.md$"):
        for b in _entries(repo.text(path)):
            yield path, b
    themes = "alpha_research/research/themes/"
    for path in filter(
        _in_scope, reading.chosen(repo, _STUDIES, themes, names=_REPORTS)
    ):
        text = repo.text(path)
        day = day_of(path) or day_of(text[:1500]) or "2026"
        for b in _markdown(text, day):
            yield path, b
    for path in filter(_in_scope, reading.pages(repo)):
        for b in _page(reading.words(repo, path), day_of(path)):
            yield path, b


def _show(words: str, at: int) -> str:
    """The sentence around a word, short enough to read in a message."""
    lo = max(words.rfind(". ", 0, at), words.rfind("。", 0, at), at - 70, 0)
    return words[lo : at + 80].strip(" .。")


_READ = re.compile(r"(?<!\bno )\bpower (?:reads?|checks?|tables?)\b", re.I)
_USED = re.compile(
    rf"{_NUM}|\bstopped\b|\breopen|\bif (?:the|it|that)\b|\bfirst\b", re.I
)


def _old_reason(words: str) -> Optional[int]:
    m = _CHANCE.search(words)
    if m:
        return m.start()
    for m in _READ.finditer(words):
        if _USED.search(words[max(0, m.start() - 40) : m.end() + 60]):
            return m.start()
    for m in _BETS.finditer(words):
        near = words[max(0, m.start() - 60) : m.end() + 60]
        if _DECIDES.search(near) or "recommend" in words[m.end() : m.end() + 30]:
            return m.start()
    return None


def _made_up(words: str) -> Optional[int]:
    for m in _WORLDS.finditer(words):
        if not _CODE.search(words[max(0, m.start() - 120) : m.end() + 120]):
            return m.start()
    return None


def _check_words(
    repo: Repo, kind: str, find: Callable[[str], Optional[int]], fix: str
) -> Iterable[Hit]:
    for path, b in concluding(repo):
        if b.said:
            continue
        at = find(b.words)
        if at is not None:
            yield Hit(kind, path, b.line, _show(b.words, at), fix)


def abolished_reason(repo: Repo) -> List[Hit]:
    """A conclusion that still rests on the pass chance, a power line or a count of bets, not marked as history."""
    return list(_check_words(repo, "E-14", _old_reason, FIX_14))


def made_up_market(repo: Repo) -> List[Hit]:
    """A conclusion that rests on made-up or resampled markets, not marked as no evidence."""
    return list(_check_words(repo, "E-15", _made_up, FIX_15))


GUARDS: Dict[str, Callable[[Repo], Iterable[Hit]]] = {
    "E-10": reading.true_by_definition,
    "E-11": reading.one_episode,
    "E-12": reading.chosen_after,
    "E-13": reading.more_than_measured,
    "E-14": abolished_reason,
    "E-15": made_up_market,
}
