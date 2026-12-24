"""Checks on comparisons: Sharpe wording, equal risk, fair rivals, switched-off books, costs and cash.

E-07  a Sharpe is a plain number and says whether cash was taken off; it is never printed as a per cent.
E-08  a table or chart that sets books side by side is at one volatility, or shows each volatility and says what counts.
E-09  a page that sets books side by side names the rival and what it shares with the book (from 2026-12-24 on).
E-16  a switched book says how much it still held while the switch was off.
E-18  code that charges a day of cash counts the calendar days; half a tick is half the contract's tick.

They read committed text and code only. Whether the rival is a good one, and whether a sentence in running text compares
two books at different risk, needs a reader: see ``conclude.py`` for the second reader's record.
"""

from __future__ import annotations

import ast
import html
import io
import re
import tokenize
from functools import lru_cache
from pathlib import Path
from typing import Dict, Iterator, List, NamedTuple, Optional, Set, Tuple

import yaml

from knowledge.shared.guards import Guard, Hit, Repo, day_of

SINCE = "2026-12-24"  # the day the owner asked for these checks; the strict form holds for pages dated from here on
CONTRACTS = "alpha_research/quant_data/futures/contracts.yaml"
#: what other people wrote, frozen old studies, and the pages of the account dashboard
_NOT_OURS = (
    "knowledge/papers/",
    "knowledge/books/",
    "knowledge/sources/",
    "knowledge/studies/_legacy/",
    "dashboard/",
    "infrastructure/",
)
_DIGEST = re.compile(r"^knowledge/reports/\d{4}/")
_SH = re.compile(r"sharpe|夏普", re.I)
_SHARPE_WORDS = ("harpe", "HARPE", "夏普")
_TAG = re.compile(r"<[^>]+>")
_CELL = re.compile(r"</t[hd]>", re.I)
_OPEN = re.compile(r"<(script|style|svg|math)\b", re.I)


class Page(NamedTuple):
    path: str
    text: str  # as saved; for HTML without scripts, styles and drawings, line numbers kept
    said: str  # as a reader sees it
    charts: str  # the part of an HTML page that can hold an unmarked growth chart, raw
    tables: Tuple["Table", ...]


class Table(NamedTuple):
    """A table that mentions a Sharpe; the others are not kept."""

    line: int
    start: int
    end: int
    rows: List[List[str]]


# ----------------------------------------------------------------------------- reading


def _cut(raw: str) -> str:
    """HTML without scripts, styles, drawings and formulas. ``find`` instead of a lazy regex: pages have 5 MB on a line."""
    out: List[str] = []
    at = 0
    while True:
        m = _OPEN.search(raw, at)
        if not m:
            return "".join(out) + raw[at:]
        end = raw.find(f"</{m[1]}>", m.start())
        out.append(raw[at : m.start()])
        if end < 0:
            return "".join(out)
        out.append("\n" * raw.count("\n", m.start(), end))
        at = end + len(m[1]) + 3


def _unmarked(raw: str) -> str:
    """The page from its first shared growth chart that carries no volatility mark; '' when every one is marked."""
    at = raw.find('class="book-chart"')
    while at >= 0:
        tag = raw[at : raw.find(">", at)]
        if not re.search(r'data-same-vol="(?:open|not-a-contest)"', tag):
            return raw[raw.rfind("<", 0, at) :]
        at = raw.find('class="book-chart"', at + 1)
    return ""


@lru_cache(maxsize=4)
def _read(root: Path, paths: Tuple[str, ...]) -> Tuple[Page, ...]:
    """Every page and report that mentions a Sharpe. Not through ``Repo.text``: that would keep 400 MB of pages."""
    out = []
    for path in paths:
        saved = (root / path).read_bytes()
        if not any(w.encode() in saved for w in _SHARPE_WORDS):
            continue  # most pages, seen before they are decoded
        raw = saved.decode("utf-8", errors="replace")
        web = path.endswith(".html")
        text = _cut(raw) if web else raw
        if not any(w in text for w in _SHARPE_WORDS):
            continue
        said = html.unescape(_TAG.sub(" ", _CELL.sub(" | ", text))) if web else text
        charts = ""
        if web:
            charts = raw if day_of(path) >= SINCE else _unmarked(raw)
        find = _web_tables if web else _md_tables
        tables = tuple(find(text)) if path.endswith((".html", ".md")) else ()
        out.append(Page(path, text, said, charts, tables))
    return tuple(out)


def _files(repo: Repo, *ends: str) -> List[str]:
    """``repo.files`` once for all the checks here: matching every path against a pattern takes half a second."""
    kept = repo.__dict__.setdefault("_compare_files", None)
    if kept is None:
        kept = repo.__dict__["_compare_files"] = repo.files("*")
    return [p for p in kept if p.endswith(ends)]


def _sharpe_lines(text: str) -> Iterator[Tuple[int, str]]:
    """(line number, line) of the lines that mention a Sharpe, without a look at every other line."""
    at, n = 0, 1
    ahead = {w: text.find(w) for w in _SHARPE_WORDS}
    while True:
        for w, i in list(ahead.items()):
            if 0 <= i < at:
                i = ahead[w] = text.find(w, at)
            if i < 0:
                del ahead[w]
        if not ahead:
            return
        start = text.rfind("\n", 0, min(ahead.values())) + 1
        end = text.find("\n", start)
        end = len(text) if end < 0 else end
        n += text.count("\n", at, start)
        yield n, text[start:end]
        at = end


def _pages(repo: Repo) -> Tuple[Page, ...]:
    paths = tuple(
        p
        for p in _files(repo, ".md", ".html", ".yaml")
        if not p.startswith(_NOT_OURS)
        and not _DIGEST.match(p)
        and not Path(p).name.startswith("tearsheet")  # QuantStats' own page
    )
    return _read(repo.root, paths)


def _words(s: str) -> str:
    return " ".join(html.unescape(_TAG.sub(" ", s)).split())


def _web_tables(text: str) -> Iterator[Table]:
    for m in re.finditer(r"<table\b.*?</table>", text, re.S | re.I):
        if not any(w in m[0] for w in _SHARPE_WORDS):
            continue
        rows = [
            [
                _words(c)
                for c in re.findall(
                    r"<t[hd]\b[^>]*>(.*?)(?=<t[hd]\b|</tr>|$)", r, re.S | re.I
                )
            ]
            for r in re.findall(r"<tr\b.*?(?=<tr\b|</table>)", m[0], re.S | re.I)
        ]
        line = text.count("\n", 0, m.start()) + 1
        yield Table(line, m.start(), m.end(), [r for r in rows if r])


def _md_tables(text: str) -> Iterator[Table]:
    lines = text.split("\n")
    at = [0]
    for s in lines:
        at.append(at[-1] + len(s) + 1)
    i = 0
    while i < len(lines) - 1:
        rule = lines[i + 1]
        if (
            lines[i].lstrip().startswith("|")
            and "-" in rule
            and re.match(r"^\s*\|?[\s:|-]+\|?\s*$", rule)
        ):
            j = i + 2
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                j += 1
            if not any(_SH.search(s) for s in lines[i:j]):
                i = j
                continue
            rows = [
                [
                    _words(re.sub(r"[*`]", "", c))
                    for c in re.split(r"(?<!\\)\|", lines[k].strip().strip("|"))
                ]
                for k in [i, *range(i + 2, j)]
            ]
            yield Table(i + 1, at[i], at[j], rows)
            i = j
        else:
            i += 1


# ----------------------------------------------------------------------------- E-07

_GAP = (
    r"(?:\s|\*|`|差值?|变差|变好|变化|下降|降低?|上升|升|少了?|多了?|提高|了|delta|Δ|\bdiff(?:erence)?|change[sd]?|"
    r"fell|falls|down|up|gain|of|ratio|=|:|：|是|为|by|improv\w*|rose|about|约|~|worse|better|increase[sd]?|从|\(|（)*"
)
#: a per cent beside a Sharpe that is not the Sharpe: an interval, a chance, a test level, a grid of settings
_NOT_IT = (
    r"(?!\s*(?:CI|置信|区间|的?可能|的重复|confidence|interval|range|bootstrap|自助|of\b|vol|波动|置|\*{0,2}\s*CI|"
    r"level|test|grid|/|[-−–]\s*\d))"
)
_AFTER = re.compile(
    r"(?:sharpe|夏普)(?:比率)?" + _GAP + r"[+\-−–±~≈]?\d+(?:\.\d+)?\s?[%％]" + _NOT_IT,
    re.I,
)
_BEFORE = re.compile(
    r"(?<![/±\d.])(?:[+\-−–]\d+(?:\.\d+)?\s?[%％]\s*|\d+(?:\.\d+)?\s?[%％]\s*(?:更?(?:高|低|差|好)的?|higher|lower|"
    r"worse|better)\s*)(?:sharpe|夏普)(?!\s*(?:test|grid|检验))",
    re.I,
)
_CHANCE = re.compile(
    r"%|％|CI\b|prob|psr|dsr|概率|可能|机会|区间|分位|更高的|占|share of|(?:sharpe|夏普)\D{0,3}\d", re.I
)
_NAMES_IT = re.compile(r"^\W*(?:sharpe|夏普)|(?:sharpe|夏普)(?:比率| ratio)?\W*$", re.I)
_PCT = re.compile(r"[+\-−–]?\d+(?:\.\d+)?\s?[%％]")
_SHARPE_NUMBER = re.compile(r"(?:sharpe|夏普)[^0-9\n]{0,24}[+\-−–]?\d\.\d+", re.I)
#: the words that tell a reader which Sharpe it is
_BASIS = re.compile(
    r"(?:above|over|excess (?:of|over)|less|minus|net of|against|vs\.?|versus|beats?)\s+(?:the\s+|3-month\s+)*"
    r"(?:cash|t-?bills?|bills?|bill rate|dtb3|risk[- ]free)|excess[- ](?:returns?|of|sharpe)|raw sharpe|rf ?=|"
    r"excess a year|total[- ]return sharpe|self[- ]financ|cash (?:is )?(?:included|not taken off)|"
    r"(?:包含|含|没扣|没有扣|不扣)[^。\n]{0,6}(?:现金|利息)|"
    r"(?:扣|减|超过|超出|高于|高过|跑赢|比|对)[^。\n]{0,14}(?:现金|利息|国库券|短债|无风险|融资)|"
    r"超额|超现金|无风险利率|自融资|不占用?(?:本金|资金)",
    re.I,
)
_NO_PCT = (
    "A Sharpe is not a per cent. Print the two numbers and their difference as plain numbers, for example "
    "0.105 to 0.024, difference -0.082."
)
_SAY_BASIS = "Say once on the page which Sharpe this is: 夏普都先扣掉现金利息 (above cash), or 夏普没有扣现金利息 (total return)."
_CODE_PCT = re.compile(
    r"\{[^{}\n]*sharpe[^{}\n]*:[+\-]?[\d,]*\.\d%\}|sharpe[^\n{}]{0,40}\{:[+\-]?\.\d%\}",
    re.I,
)


def _pct_in_table(table: Table) -> Iterator[str]:
    if not table.rows:
        return
    head = table.rows[0]
    for row in table.rows[1:]:
        if _NAMES_IT.search(row[0]) and not _CHANCE.search(row[0]):
            numbers = [c for c in row[1:] if re.search(r"\d", c)]
            if numbers and all(_PCT.fullmatch(c) for c in numbers):
                yield " | ".join(row)
        if len(row) != len(head):
            continue
        for name, cell in zip(head, row):
            if (
                _NAMES_IT.search(name)
                and not _CHANCE.search(name + row[0])
                and _PCT.fullmatch(cell)
            ):
                yield f"{name}: {cell} ({row[0]})"


def sharpe_wording(repo: Repo) -> Iterator[Hit]:
    """E-07: a Sharpe printed as a per cent anywhere; a page with a Sharpe that never says whether cash was taken off."""
    for page in _pages(repo):
        for n, line in _sharpe_lines(page.said):
            for m in (*_AFTER.finditer(line), *_BEFORE.finditer(line)):
                yield Hit("E-07", page.path, n, " ".join(m[0].split()), f"{_NO_PCT}")
        for table in page.tables:
            for what in _pct_in_table(table):
                yield Hit("E-07", page.path, table.line, what, _NO_PCT)
        if _must_say_basis(page) and not _BASIS.search(page.said):
            at = _first_sharpe(page)
            if at:
                yield Hit("E-07", page.path, at[0], at[1], _SAY_BASIS)
        if _must_say_basis(page):
            for n, what in _one_label(page):
                yield Hit("E-07", page.path, n, what, _SAY_BOTH)
    for path in _files(repo, ".py"):
        if path.startswith("tests/"):
            continue
        source = repo.text(path)
        if "harpe" not in source:
            continue
        for n, line in _sharpe_lines(source):
            code = _CODE_PCT.search(line)
            if code and not re.search(r"prob|psr|dsr", line, re.I):
                yield Hit("E-07", path, n, code[0], _NO_PCT)


#: the label right before a Sharpe, and a second Sharpe of the same sentence that carries none
_LABELLED = re.compile(
    r"(超(?:过)?现金|超额|总收益|含现金|above[- ]cash|excess|total[- ]return)?\s*(?:的\s*)?(?:sharpe|夏普)(?:比率| ratio)?\s*[:：为是]?\s*[+\-−–]?\d\.\d+",
    re.I,
)


def _one_label(page: Page) -> Iterator[Tuple[int, str]]:
    """'超现金 Sharpe 0.05 … Sharpe 0.12': one of two is called above cash, so the other reads as something else."""
    for n, line in _sharpe_lines(page.said):
        for sentence in re.split(r"[。\n]", line):
            labels = [bool(m[1]) for m in _LABELLED.finditer(sentence)]
            if len(labels) > 1 and labels[0] and not all(labels):
                yield n, " ".join(sentence.split())[:160]


_SAY_BOTH = "One Sharpe of this sentence is called above cash and the next one is not: take cash off both, or label both."


def _must_say_basis(page: Page) -> bool:
    """Pages for the owner of any date; reports and study texts from the day of the rule."""
    if "template" in page.path or page.path.startswith("docs/examples"):
        return False
    if page.path.endswith(".html"):
        return True
    return page.path.endswith(".md") and day_of(page.path) >= SINCE


def _first_sharpe(page: Page) -> Optional[Tuple[int, str]]:
    for n, line in _sharpe_lines(page.said):
        m = _SHARPE_NUMBER.search(line)
        if m:
            return n, " ".join(line[max(0, m.start() - 20) : m.end() + 20].split())
    for table in page.tables:
        for row in table.rows[1:]:
            if _SH.search(row[0]) and any(re.search(r"\d\.\d", c) for c in row[1:]):
                return table.line, " | ".join(row)[:120]
        if table.rows and any(_SH.search(c) for c in table.rows[0]):
            return table.line, " | ".join(table.rows[0])[:120]
    return None


# ----------------------------------------------------------------------------- E-08

_RET = re.compile(
    r"最大(?:回撤|跌幅)|最深跌|回撤|max(?:imum)?\.? ?(?:dd|drawdown)|maxdd|largest fall|年化|年收益|"
    r"每年(?:多)?赚|一年(?:平均|赚|多赚|收益)|cagr|return|a year|收益率?$",
    re.I,
)
_VOL = re.compile(r"波动|\bvol\b|volatil|标准差|\bstd\b", re.I)
_SAME = re.compile(
    r"(?:同样|相同|一样|统一|同一|都是|调到|缩到|放大到|都按|按)[^。\n]{0,14}波动|"
    r"波动[^。\n]{0,8}(?:相同|一样|都是|调到)|(?:same|equal|matched|scaled to|at one)[^.\n]{0,24}\bvol|"
    r"\bvol\w*[- ](?:match|target|scal)|(?:at|to) 10% vol|same[- ]beta|同样的?(?:贝塔|股市风险)|同 ?β|同为[^。\n]{0,8}波动|目标波动|"
    r"scaled (?:ex ante )?to \d+%",
    re.I,
)
#: one sentence that clears the tables of an older page: it says that they are not at one volatility
UNEQUAL = re.compile(
    r"(?:没有|没|未)(?:都)?(?:调|缩放?)到同样的?波动|not (?:brought|scaled) to (?:the same|one) volatility|"
    r"要按同样的?波动才好?比",
    re.I,
)
#: which comparison counts, asked of every table from 2026-12-24 on that shows volatilities instead of one volatility
_COUNTS = re.compile(
    r"只看夏普|看夏普|以[^。\n]{0,20}为准|比好坏[^。\n]{0,20}看|(?:judge|compare|read)[^.\n]{0,30}sharpe|"
    r"the comparison that counts|sharpe (?:is what )?counts",
    re.I,
)
#: rows that are one book in several settings, periods or measures, not several books
_NOT_BOOKS = re.compile(
    r"^(?:.{0,12}(?:cost|成本)|\d+(?:\.\d+)?\s?[×x倍]|[×x]?[\d.,+\-−–~ ]+(?:bps?|个?基点|[天日年周只dymw]|个月|months?|days?|years?|[%x×倍])?\W*$|\(?(?:19|20)\d\d|(?:in|out)[- ]?of[- ]?sample|"
    r"as recorded|(?:as )?corrected|recorded|更正|改正|joint|训练|测试|样本|检验|前半|后半|全部|整段|全段|合计|full|train|test|first half|second half|vectori[sz]ed|native|"
    r"review engine|逐股|窗口|时段|阶段|公式|mean|average|median|平均|中位)",
    re.I,
)
#: the part of a name that only says what was charged: one book at three costs is one book
_COST = re.compile(
    r"[，,(（ ]*(?:平铺|flat)?\s*(?:\d+(?:\.\d+)? ?bp|ibkr )?\s*(?:tiered|fixed)?[)）]*$|(?:net|gross)(?: \d+x)?.*$",
    re.I,
)
_SAY_VOL = (
    "The books in this table differ in risk. Put them at one volatility, or add each one's volatility; on an older page "
    "write once: 这张表没有调到同样波动，几行的风险不一样大；比好坏只看夏普。"
)
_SAY_COUNTS = "The table shows volatilities that differ. Say beside it which comparison counts, for example: 比好坏只看夏普。"


class Books(NamedTuple):
    names: List[str]
    has_vol: bool
    said_same: bool
    near: str


def _sharpes(rows: List[List[str]], across: bool) -> List[str]:
    """The Sharpe cell of each book, in the order the table names them; '' where it has none."""
    if across:
        at = next(i for i, c in enumerate(rows[0]) if i and _SH.search(c))
        return [r[at] if at < len(r) else "" for r in rows[1:]]
    row = next(r for r in rows[1:] if _SH.search(r[0]))
    return (row[1:] + [""] * len(rows[0]))[: len(rows[0]) - 1]


def _books(page: Page, table: Table) -> Optional[Books]:
    """The books a table sets side by side with a return or a drawdown and a Sharpe; None for any other table."""
    rows = table.rows
    if len(rows) < 3:
        return None
    head, first = rows[0], [r[0] for r in rows[1:]]
    across, down = " | ".join(head[1:]), " | ".join(first)
    if _SH.search(across) and _RET.search(across):
        names, labels = first, across
    elif _SH.search(down) and _RET.search(down) and len(head) >= 3:
        names, labels = head[1:], down
    else:
        return None
    if re.search(r"tracking error", down, re.I) or re.match(r"核对|checks?$", head[0]):
        return None  # a replay beside its own vectorized run, or a list of checks: nothing competes
    numbers = _sharpes(rows, across=names is first)
    names = [
        n
        for n, v in zip(names, numbers)
        if n and not _NOT_BOOKS.match(n) and re.match(r"\W*\d", v)
    ]
    if len({_COST.sub("", n) for n in names}) < 2:
        return None
    before = _words(page.text[max(0, table.start - 900) : table.start])[-450:]
    after = _words(page.text[table.end : table.end + 700])[:350]
    near = UNEQUAL.sub("", f"{before} {after} {' '.join(head)} {down}")
    return Books(names, bool(_VOL.search(labels)), bool(_SAME.search(near)), near)


def _vol_beside(page: Page, n: int, books: Books) -> bool:
    """Whether the table right above or below table ``n`` gives a volatility for each of the same books."""
    this = page.tables[n]
    for more in (page.tables[n - 1 : n] if n else ()) + page.tables[n + 1 : n + 2]:
        gap = max(more.start - this.end, this.start - more.end)
        if gap > 2500 or not more.rows:
            continue
        if _VOL.search(" | ".join(more.rows[0][1:])):
            if set(books.names) <= {r[0] for r in more.rows[1:]}:
                return True
    return False


def _ours(path: str) -> bool:
    """Studies, screens, reviews and strategy reports; not plans, guides, ledgers of text or templates."""
    return (
        path.startswith(("knowledge/studies/", "alpha_research/research/"))
        and "template" not in path
        and Path(path).name not in ("STRATEGY_TRACKER.md", "plan.md", "eda_plan.md")
    )


def _unequal_risk(text: str) -> List[str]:
    """The unmarked growth charts whose lines differ in volatility by more than a tenth, with each line's volatility."""
    from knowledge.shared.same_vol import charts, rescale

    out = []
    for c in charts(text) if text else ():
        if len(c.books) < 2 or c.state in ("open", "not-a-contest"):
            continue
        vols = {b[0]: rescale(b[1], b[2])[1]["vol"] for b in c.books}
        if max(vols.values()) > 1.1 * min(vols.values()):
            lines = " / ".join(f"{k[:18]} {v:.1%}" for k, v in vols.items())
            out.append(f"chart {c.id}: {lines}")
    return out


#: a sentence that sets one book against another: with and without, held all the time, ahead, behind
_VERSUS = re.compile(
    r"不加|加(?:了)?[^。；%]{0,8}后|不(?:带|用|开)(?:开关|门控|趋势)|一直(?:拿着|持有|做多)|买入(?:后)?(?:不动|持有)|朴素|对手|对照|基准|"
    r"领先|落后|跑赢|跑输|\bversus\b|\bvs\b|\bagainst\b|\bahead of\b|\bbehind\b|\bbeats?\b|buy[- ]and[- ]hold|with(?:out)? the (?:gate|switch)",
    re.I,
)
_RESULT = re.compile(
    r"(?:赚|亏|跌|回撤|收益|年化|earn|los[et]|return|drawdown|made)[^。；;%\n]{0,24}?[-−–+]?\d+(?:\.\d+)?\s?[%％]",
    re.I,
)
_AHEAD = re.compile(
    r"(?:领先|落后|跑赢|跑输|\bahead\b|\bbehind\b|\bbeats?\b)[^。；;\n]{0,24}?\d+(?:\.\d+)?\s?(?:[%％]|个(?:百分)?点|points?)",
    re.I,
)
#: how often one is ahead is a chance, not a return
_HOW_OFTEN = re.compile(
    r"机会|概率|胜率|日子|天数|占|\bchance|share of|of the (?:time|days|months)|probab", re.I
)
_BLOCK = re.compile(
    r"</?(?:p|li|h[1-6]|div|td|th|section|figcaption|blockquote|summary|details)\b[^>]*>|\n\s*\n|\n(?=\s*(?:[-*#|]|\d+\.))"
)


class Contest(NamedTuple):
    path: str
    said: str
    lines: Tuple[Tuple[int, str, str], ...]  # (line, sentence, its paragraph)
    chart: str


@lru_cache(maxsize=4)
def _contests(root: Path, paths: Tuple[str, ...]) -> Tuple[Contest, ...]:
    """Pages and reports from SINCE on that set books against each other in a sentence or a growth chart, table or not."""
    from knowledge.shared.same_vol import charts

    out = []
    for path in paths:
        raw = (root / path).read_text(encoding="utf-8", errors="replace")
        web = path.endswith(".html")
        text = _cut(raw) if web else raw
        lines, at = [], 0
        for part in _BLOCK.split(text):
            here = text.find(part, at)
            at = here + len(part)
            block = _words(html.unescape(_TAG.sub(" ", part))) if web else part
            for sentence in re.split(r"。|\.\s", block):
                if not _VERSUS.search(sentence) or sentence.lstrip().startswith("|"):
                    continue
                if _HOW_OFTEN.search(sentence):
                    continue
                if len(_RESULT.findall(sentence)) > 1 or _AHEAD.search(sentence):
                    lines.append(
                        (text.count("\n", 0, here) + 1, sentence.strip(), block)
                    )
        drawn = ""
        if web and "book-chart" in raw:
            many = [
                c
                for c in charts(raw)
                if len(c.books) > 1 and c.state != "not-a-contest"
            ]
            drawn = " / ".join(b[0][:18] for b in many[0].books) if many else ""
        said = html.unescape(_TAG.sub(" ", text)) if web else text
        out.append(Contest(path, said, tuple(lines), drawn))
    return tuple(out)


def _new_contests(repo: Repo) -> Tuple[Contest, ...]:
    return _contests(
        repo.root,
        tuple(
            p
            for p in _files(repo, ".html", ".md")
            if _ours(p) and "/tracker/" not in p and day_of(p) >= SINCE
        ),
    )


_SAY_SENTENCE = (
    "Two books are compared by what they earned or lost and the paragraph gives no volatility. Compare them at one "
    "volatility and say so (同样 10% 波动), or give each one's volatility in the same paragraph."
)


def equal_risk(repo: Repo) -> Iterator[Hit]:
    """E-08: books side by side in a table, a growth chart or a sentence at different risk, and nothing says so."""
    for contest in _new_contests(repo):
        for line, sentence, block in contest.lines:
            if not _SAME.search(block) and not _VOL.search(block):
                yield Hit("E-08", contest.path, line, sentence[:160], _SAY_SENTENCE)
    for page in _pages(repo):
        if not _ours(page.path):
            continue
        new = day_of(page.path) >= SINCE
        if new or not UNEQUAL.search(page.said):
            for n, table in enumerate(page.tables):
                books = _books(page, table)
                if books is None or books.said_same:
                    continue
                what = "books side by side: " + " / ".join(books.names[:4])
                if not books.has_vol and not _vol_beside(page, n, books):
                    yield Hit("E-08", page.path, table.line, what, _SAY_VOL)
                elif new and not _COUNTS.search(books.near):
                    yield Hit("E-08", page.path, table.line, what, _SAY_COUNTS)
        if page.charts:
            for chart in _unequal_risk(page.charts):
                yield Hit("E-08", page.path, 0, chart, _FIX_CHART)


_FIX_CHART = (
    "Draw the lines at the same volatility: python -m knowledge.shared.same_vol apply <page> --chart N --cash|--excess, "
    "or say why it is no contest with `leave --why`."
)

# ----------------------------------------------------------------------------- E-09

#: the sentence fair_book.rival_line writes
RIVAL = re.compile(
    r"对手：[^；\n]{4,}；\s*同样的日子：[^；\n]{8,}；\s*同样的成本：[^；\n]{2,}；\s*同样的现金利息：[^；\n]{2,}；"
    r"\s*同样的波动：[^；\n]{4,}；\s*为什么拿它来比：[^。\n]{6,}。"
)
NO_CONTEST = re.compile(r"不(?:是)?(?:在)?比高低[^。\n]{0,4}[，,：:（(][^。\n]{6,}")
_SAY_RIVAL = (
    "Name the rival with the sentence of knowledge.shared.guards.fair_book.rival_line (who, same days, costs, cash, "
    "volatility, why this one), or write 不比高低，因为…… when nothing is being beaten."
)


def fair_rival(repo: Repo) -> Iterator[Hit]:
    """E-09: a page from 2026-12-24 on that sets books side by side and does not declare a fair rival."""
    seen: Set[str] = set()
    for page in _pages(repo):
        if not _ours(page.path) or day_of(page.path) < SINCE:
            continue
        seen.add(page.path)
        if RIVAL.search(page.said) or NO_CONTEST.search(page.said):
            continue
        for table in page.tables:
            books = _books(page, table)
            if books:
                what = "no rival declared: " + " / ".join(books.names[:4])
                yield Hit("E-09", page.path, table.line, what, _SAY_RIVAL)
                break
        else:
            seen.discard(page.path)
    for contest in _new_contests(repo):
        if (
            contest.path in seen
            or RIVAL.search(contest.said)
            or NO_CONTEST.search(contest.said)
        ):
            continue
        if contest.lines or contest.chart:
            line, what = contest.lines[0][:2] if contest.lines else (0, contest.chart)
            yield Hit(
                "E-09",
                contest.path,
                line,
                f"no rival declared: {what[:140]}",
                _SAY_RIVAL,
            )


# ----------------------------------------------------------------------------- E-16

_OFF = re.compile(
    r"zero target|is flat|switched off|gate (?:is |was )?off|empty book|flat days?|month-end|空仓|关(?:掉|着|了)|月末",
    re.I,
)
_HELD = re.compile(
    r"still (?:in|held)|(?:stay|remain)(?:s|ed)? (?:in|on)|invested|never asked|\bonly\b|还(?:拿|留|剩|有)|从来没有|只在",
    re.I,
)
_SAY_HELD = (
    "Say how much stays invested when the switch is off, measured from the saved weights: print the line of "
    "knowledge.shared.guards.fair_book.flat_line in the report."
)


def _states_held(text: str) -> bool:
    """One sentence that has the switch off, the position still there (or the days the switch is read on) and a number."""
    return any(
        _OFF.search(s) and _HELD.search(s) and re.search(r"\d", s)
        for s in re.split(r"[。\n](?!\w)|\.\s", text)
    )


def _can_be_off(rule: Dict[str, object]) -> bool:
    """Whether a conditioner can ask for nothing at all: one of its levels is 0, or its scale starts at 0."""
    ends = [v for k, v in rule.items() if k in ("when_true", "when_false", "floor")]
    if ends:
        return any(isinstance(v, (int, float)) and v == 0 for v in ends)
    return rule.get("lo", rule.get("low", 0)) == 0


def _beside(repo: Repo, report: str) -> str:
    """report.md with results.md of the same folder: together they are what a reader is given."""
    more = str(Path(report).with_name("results.md"))
    return repo.text(report) + (
        "\n" + repo.text(more) if (repo.root / more).is_file() else ""
    )


def flat_books(repo: Repo) -> Iterator[Hit]:
    """E-16: a switched book whose report does not say what was still held while the switch was off."""
    for spec in _files(repo, "/signal.yaml"):
        report = str(Path(spec).with_name("report.md"))
        if not (repo.root / report).is_file():
            continue
        told = yaml.safe_load(repo.text(spec)) or {}
        if int(told.get("gate_rules") or 1) < 3 or _states_held(_beside(repo, report)):
            continue  # before rule set 3 there was no no-trade band: a zero target was sold at the next rebalance
        yield Hit(
            "E-16", report, 0, "a no-trade band and no word on flat days", _SAY_HELD
        )
    for spec in _files(repo, "/condition.yaml"):
        report = str(Path(spec).with_name("report.md"))
        if not (repo.root / report).is_file():
            continue
        told = yaml.safe_load(repo.text(spec)) or {}
        rule = (told.get("conditioner") or {}).get("rule") or {}
        if not _can_be_off(rule) or _states_held(_beside(repo, report)):
            continue
        yield Hit(
            "E-16",
            report,
            0,
            "a monthly switch and no word on days it was off",
            _SAY_HELD,
        )


# ----------------------------------------------------------------------------- E-18

_DAY_360 = re.compile(r"/\s*(?:36[05](?:\.0|\.25)?|36[05]00(?:\.0)?)\b")
_NAMED_360 = re.compile(r"^\s*(\w+)\s*(?::[^=\n]+)?=\s*36[05](?:\.0|\.25)?\s*$", re.M)
_RATE = re.compile(r"dtb3|\brf|bill|rate|cash|yield|financ|/\s*100", re.I)
_DAYS_IN = re.compile(
    r"gap|days|act_?360|\*\s*\d+\s*/|\b91\b|\bn\b|\bdt\b|elapsed|calendar", re.I
)
_SAY_DAYS = (
    "A /360 (or /365) rate is paid for calendar days, weekends too. Multiply by the days since the last session, or divide by 252 "
    "a session (raw_sharpe.cash_per_session); /360 once a session charges only 70% of the bill rate."
)


def _code(source: str) -> List[str]:
    """The lines of a file without comments and without texts of several lines (docstrings)."""
    lines = source.split("\n")
    for t in tokenize.generate_tokens(io.StringIO(source).readline):
        if t.type == tokenize.COMMENT:
            lines[t.start[0] - 1] = lines[t.start[0] - 1][: t.start[1]]
        elif t.type == tokenize.STRING and (
            t.end[0] > t.start[0] or t.string.startswith(('"""', "'''"))
        ):
            for n in range(t.start[0] - 1, t.end[0]):
                lines[n] = ""
    return lines


def _statement(lines: List[str], n: int) -> str:
    """Line ``n`` (from 0) with its neighbours: black breaks one formula over several lines."""
    return " ".join(lines[max(0, n - 2) : n + 2])


def _half_ticks(tree: ast.AST) -> Iterator[Tuple[int, str, float]]:
    """(line, root, value) of every table named HALF_TICK… in a file."""
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        names = [t.id for t in targets if isinstance(t, ast.Name)]
        value = node.value
        if not any("HALF_TICK" in n.upper() for n in names) or not isinstance(
            value, ast.Dict
        ):
            continue
        for k, v in zip(value.keys, value.values):
            size = _number(v)
            if isinstance(k, ast.Constant) and isinstance(k.value, str) and size:
                yield v.lineno, k.value, size


def _number(node: ast.AST) -> Optional[float]:
    """A plain number or a fraction of plain numbers, nothing else."""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Div, ast.Mult)):
        a, b = _number(node.left), _number(node.right)
        if a is None or not b:
            return None
        return a / b if isinstance(node.op, ast.Div) else a * b
    return None


#: Treasury futures the contract file does not list, points of 100. Not ZT: its tick was halved in 2019.
_BOND_TICKS = {"ZF": 1 / 128, "ZB": 1 / 32, "UB": 1 / 32}


def _tick_sizes(repo: Repo) -> Dict[str, float]:
    if not (repo.root / CONTRACTS).is_file():
        return {}
    told = yaml.safe_load(repo.text(CONTRACTS)) or {}
    listed = {
        root: float(row["tick_size"])
        for root, row in (told.get("roots") or {}).items()
        if isinstance(row, dict) and "tick_size" in row
    }
    return {**_BOND_TICKS, **listed}


def costs_and_cash(repo: Repo) -> Iterator[Hit]:
    """E-18: a day of cash at 1/360 without counting the days, and a half tick that is a whole one."""
    ticks = _tick_sizes(repo)
    for path in _files(repo, ".py"):
        if path.startswith(("tests/", "scripts/", "dashboard/")):
            continue
        source = repo.text(path)
        named = _NAMED_360.findall(source)
        divides = (
            re.compile(_DAY_360.pattern + r"|/\s*(?:" + "|".join(named) + r")\b")
            if named
            else _DAY_360
        )
        if divides.search(source):
            lines = _code(source)
            for n, line in enumerate(lines):
                if not divides.search(line):
                    continue
                near = _statement(lines, n)
                for constant in named:  # DAYS = 360 is no count of days
                    near = re.sub(rf"\b{constant}\b", "360", near)
                if _RATE.search(near) and not _DAYS_IN.search(near):
                    yield Hit("E-18", path, n + 1, line.strip(), _SAY_DAYS)
        if ticks and "HALF_TICK" in source.upper():
            for n, root, size in _half_ticks(ast.parse(source)):
                full = ticks.get(root)
                if full and abs(size / full - 0.5) > 0.01:
                    yield Hit(
                        "E-18",
                        path,
                        n,
                        f"half a tick of {root} = {size:g}, the contract's tick is {full:g}",
                        f"Half a tick of {root} is {full / 2:g} ({CONTRACTS}); the spread cost is wrong by the same factor.",
                    )


GUARDS: Dict[str, Guard] = {
    "E-07": sharpe_wording,
    "E-08": equal_risk,
    "E-09": fair_rival,
    "E-16": flat_books,
    "E-18": costs_and_cash,
}
