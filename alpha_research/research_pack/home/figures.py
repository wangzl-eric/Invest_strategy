"""The cover of a card without a recorded run: the main figure of its own exploration (G277, owner decision DX188).

A new card has to reach the home page with its picture without anyone choosing one. A card with a run shows that run's
saved daily returns (``curves.py``). Every other card shows the first figure of its exploration page that can be drawn
small; where the page has none, the first one of the study's notebook; then a saved picture of either; without any, the
card says its stage in words.

What a page can say with ``data-cover``, on a chart's ``<div>`` or a picture's ``<img>``: ``data-cover`` alone makes that
figure the cover; ``data-cover="一句中文"`` does the same and gives it its caption; ``data-cover="none"`` anywhere leaves
the card its words.

What is never a cover, marked or not: a picture of the abolished chance to pass (DX165), told by the words around it or its
file name (:data:`_OLD`). A saved picture that a tile cannot show (a tall sheet of panels, a thin strip) or that shows only
the books an idea would be compared with gives way to the next one.

**A growth curve is drawn like a run's cover (owner, 2026-12-23): at the same volatility.** Each line is its daily return
above cash times one number that brings it to 10% a year, from the strategy's first day with a position on; the strategy is
blue, a line its page draws grey stays grey. A chart its page already drew that way (``data-same-vol="open"``) is taken as
it is. Every other figure keeps the numbers and the scale of its page. The picture is drawn for the page the home service
sends and is never written into the repository.
"""

from __future__ import annotations

import base64
import html
import io
import json
import math
import re
from dataclasses import dataclass, field, replace
from datetime import date
from typing import Any, Callable, Dict, Iterator, List, Optional, Sequence, Tuple

from alpha_research.research_pack.home.curves import held, waited

LABEL = "探索图，不是检验结果"
COLOURS = 4  # series with a colour of their own; the ones after them are drawn in grey
POINTS = 0.6  # a line keeps this many points per unit of width: the lowest and the highest of each short stretch
DOTS = 400
BINS = 40
LIBRARY = 1_000_000  # a script longer than this that names plotly.js is the chart library, not a chart
PLOTLY = "application/vnd.plotly.v1+json"
READABLE = (0.2, 0.8)  # height over width of a saved picture a tile can show
IDLE = 0.2  # a book with this share of days at exactly 0 earns nothing on idle money
Bills = Callable[[Any], Any]  # days -> the bill rate of each day, or None

_CALL = re.compile(
    r"Plotly\.(?:newPlot|react)\(\s*([\"'])([^\"']{1,120})\1\s*,\s*(?=\[)"
)
_FIGS = re.compile(r"\b(?:const|let|var)\s+FIGS\s*=\s*(?=\{)")
_BOOK = re.compile(r"\bvar D=(?=\{\"dates\")")
_CAPTION = re.compile(
    r"<(p class=[\"']?(?:bc-)?cap\b|figcaption|h[2-4])[^>]*>(.*?)</(?:p|figcaption|h[2-4])>",
    re.S,
)
_OTHER = re.compile(
    r"<(?:table|svg|img|h[2-4])\b|</table>|Plotly\."
)  # something else stands between
_LOOKS = re.compile(
    "[红蓝绿黄橙紫灰黑白青粉棕]色?(?:线|带|点|柱|区|虚|实|是|为|=|＝|：|）|\\)|/| )|[虚实点]线|[左右]轴|颜色|阴影|持仓是"
)  # words about how the original looks, or about a part of it that is not drawn here
_OLD = re.compile(
    r"pass[- _]?(?:probabilit|prob\b|chance)|prior and power|\bpower\.png|B_eq|(?:通过|过线)的?(?:概率|机会|可能)",
    re.I,
)  # the chance to pass, abolished on 2026-12-21 (DX165)
_RIVALS = re.compile(
    r"\bbaselines?\b|baseline_|\bbase book\b|judged against", re.I
)  # a picture of the books an idea is compared with, not of the idea
_WEALTH = re.compile(r"\b1\s*元|净值|收益曲线|growth of|equity curve", re.I)
_NAMED = re.compile(r"image\([^)]*?([\w.-]+\.(?:png|jpe?g))")
_FILE = re.compile(r"[\w./-]+\.(?:json|csv|parquet)\b")
_IMG = re.compile(
    r"<img\b[^>]*?\bsrc=[\"'](data:image/(?:png|jpeg|webp|svg\+xml);base64,[A-Za-z0-9+/=\s]+)[\"'][^>]*>"
)


@dataclass
class Series:
    name: str
    kind: str  # line | dots | bars
    x: List[Optional[float]]
    y: List[Optional[float]]
    grey: bool = False  # a comparison line, or whatever its page draws in grey
    dash: bool = False  # the second grey line of one figure
    pale: List[bool] = field(default_factory=list)  # bars their page greys out


@dataclass
class Figure:
    """One figure, ready to be drawn: ``series`` for a chart, ``picture`` (a data URI) for a saved image."""

    title: str
    source: str  # the page or notebook it was read from
    series: List[Series] = field(default_factory=list)
    x_kind: str = "number"  # number | date | words
    x_words: List[str] = field(default_factory=list)
    x_log: bool = False
    y_log: bool = False
    x_range: Optional[Tuple[float, float]] = None
    y_range: Optional[Tuple[float, float]] = None
    y_percent: bool = False
    x_percent: bool = False
    stacked: bool = False
    lying: bool = False  # bars on their side: the words are on the y axis
    growth: bool = (
        False  # growth of 1: a shared growth chart, or one marked data-same-vol
    )
    same_vol: bool = False  # its lines are at 10% volatility a year
    mults: List[float] = field(
        default_factory=list
    )  # what each line was multiplied by; empty when its page did it
    cash_in: bool = False  # interest on cash could not be taken off the lines
    start: str = ""  # the day the drawing starts, when its page starts earlier
    own: str = ""  # the caption the page gives it (data-cover="…")
    left_out: bool = False  # its page draws more lines than this
    refs: List[Tuple[float, str]] = field(
        default_factory=list
    )  # reference lines across the sizes
    bands: List[Tuple[float, float]] = field(default_factory=list)
    picture: str = ""  # a saved image as a data URI, for the card's own page
    thumb: str = ""  # the same image, small, for the cover


# The caption of a cover whose page gives it none that names the picture. IDEA-089: the page also holds a growth chart from before the
# shared book chart, and the G139 check refuses any edit until that chart is redrawn. Its template carries the same
# words, so a rebuilt page brings them itself and the entry here goes.
WORDED = {
    "IDEA-089_VIX倒挂撤信用基金_数据探索.html": "每次报警撤出信用基金，比不撤多赚多少（%，扣成本前）。最高的灰柱是 2020 年 3 月，"
    "不算数；其余 33 次平均 −0.32%，24 次亏钱",
    "IDEA-093_抢美元信号转现金_数据探索.html": "两次抢现金时，各只基金跌了多少",
    "IDEA-097_做陡动量替代久期_数据探索.html": "10 年减 2 年利率差，1976 到 2021 年",
    "IDEA-106_问卷动能落后减仓_数据探索.html": "问卷分、实际数据分，和两者之差（2001 到 2025 年，月末）",
}
# Pages whose picture says nothing at the size of a cover (small English panels, drawn from exchange data that is not
# redrawn here): the card shows its conclusion in words until its page has a chart that can be drawn (G284).
WORDS_ONLY = (
    "IDEA-073_套保方付钱ETF收_数据探索.html",
    "IDEA-088_期权链先发下跌警报_数据探索.html",
)
WORDS = Figure("", "")  # what a page that asks for words is read as


# ---------------------------------------------------------------------- reading a page or a notebook
def plain(text: str) -> str:
    """A caption without its tags and line breaks."""
    return re.sub(
        r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", str(text or "")))
    ).strip()


def caption(text: str) -> str:
    """A figure's own words, for a drawing in other colours: nothing from the first part on that names a colour, a line
    style or a side axis; '' when no Chinese is left (a file name, a template's heading).
    """
    kept: List[str] = []
    text = re.sub(
        r"（[^（）]*）", lambda m: "" if _LOOKS.search(m[0]) else m[0], plain(text)
    )
    for part in re.split(r"(?<=[，；。：,;:])", text):
        if _LOOKS.search(part):
            break
        kept.append(part)
    said = "".join(kept).strip(" ，；。：,;:·")
    return said if _zh(said) else ""


def _zh(text: str) -> bool:
    return bool(re.search("[\u4e00-\u9fff]", text))


#: names a page wrote in its own shorthand, in words (the letters stand in the formulas of those pages)
PLAIN = {
    "S 问卷分": "问卷分",
    "H 实际数据分": "实际数据分",
    "G = S − H": "两者之差",
}


def brief(name: str, short: Optional[Dict[str, str]] = None) -> str:
    """A line's name for the colour key: without the ids and the remarks in brackets. ``short``: model id -> its short
    name in the lineage registry, which says it best."""
    model = re.match(r"M-\d{3}\b", name)
    if model and short and short.get(model[0]):
        return short[model[0]]
    for said, words in PLAIN.items():
        if name.startswith(said):
            return words
    said = re.sub(r"M-\d+\s*|IDEA-\d+\s*", "", name)
    return re.sub(r"（[^（）]*）|\([^()]*\)", "", said).strip() or said


def keys(
    f: "Figure", short: Optional[Dict[str, str]] = None
) -> List[Tuple[str, str, str]]:
    """(class of its colour, sign, name) of every named line of a figure with two or more; [] for one line alone."""
    if len(f.series) < 2:
        return []
    names = [brief(s.name, short) for s in f.series]
    if len(set(names)) < len(names):
        names = [s.name for s in f.series]
    return [
        (_tone(s, i), "┅" if s.dash else "■", n)
        for i, (s, n) in enumerate(zip(f.series, names))
        if n
    ]


def where(f: "Figure") -> str:
    return "笔记本" if f.source.endswith(".ipynb") else "探索页"


def short(f: "Figure") -> str:
    """The caption under a card's cover, never empty: the words its page gives it, or what kind of picture it is."""
    if f.growth:
        said = f.own or "收益曲线"
        if f.same_vol:
            said += "，同样 10% 波动" + ("，没有扣现金利息" if f.cash_in else "")
        elif len(f.series) > 1:
            said += "。各条线波动不同，不能直接比高低"
        return said + (f"，从 {f.start} 起" if f.start else "")
    said = f.own or re.sub(r"^图\s*[A-Z]?[\d.]+\w?\s*[·.、：:]?\s*", "", caption(f.title))
    if not said:
        said = f"{where(f)}里的图" + ("（英文原图，点开看大图）" if f.picture else "")
    return said + remarks(f)


def tile(f: "Figure") -> str:
    """The caption under a cover: the picture's name and nothing else. What was left out stands on the card's page."""
    if f.growth:
        return short(f)
    return f.own or re.split("[。；]", short(f).split("（这里只画了")[0])[0]


def lender(f: "Figure", card: str) -> str:
    """The card whose page this figure stands on, when it is not ``card`` (IDEA-099 is told on IDEA-097's page)."""
    ids = re.findall(r"IDEA-\d+", f.source.rsplit("/", 1)[-1])
    return ids[0] if ids and card not in ids else ""


def shared(f: "Figure", card: str) -> str:
    """Who else is told on the page this figure stands on, in words; empty when the page is the card's own. A market's
    exploration carries no card in its name: several cards open it (card_reports.yaml).
    """
    other, name = lender(f, card), f.source.rsplit("/", 1)[-1]
    if other:
        return f"和 {other} 共用"
    return "和别的卡共用" if name.endswith("_数据探索.html") and "IDEA-" not in name else ""


def remarks(f: "Figure") -> str:
    """What the drawing leaves out of its page's figure, and what its dashed line is."""
    said = ""
    if f.left_out:
        names = [s.name for s in f.series if s.name]
        few = 0 < len(names) == len(f.series) < 4
        said = f"（这里只画了：{'、'.join(names)}）" if few else "（这里只画了原图的一部分）"
    told = "、".join(w for _, w in f.refs if w).replace("12-1 动量", "普通动量")
    return said + (f"；虚线：{told}" if told else "")


def _lean(text: str) -> str:
    """The page without the chart library inside it (several MB): what is read below stands in the rest."""
    kept: List[str] = []
    at = 0
    while True:
        start = text.find("<script", at)
        end = text.find("</script>", start) if start >= 0 else -1
        if end < 0:
            return "".join(kept) + text[at:]
        library = end - start > LIBRARY and "plotly.js" in text[start : start + 1000]
        kept.append(text[at : start if library else end + 9])
        at = end + 9


def _above(text: str, at: int) -> str:
    """The caption that belongs to what stands at ``at``: the one right above it, right below it, or the last heading."""
    heads = ""
    for m in _CAPTION.finditer(text, max(0, at - 6000), at):
        words = plain(m[2])
        if m[1].startswith("h"):
            heads = words or heads
        elif not words.startswith(("表", "Table")) and not _OTHER.search(
            text, m.end(), text.rfind("<", 0, at)
        ):
            return words
    end = text.find(">", at) + 1
    below = _CAPTION.search(text, end, end + 3000)
    if below and not below[1].startswith("h"):
        gap = re.sub(r"</?(?:div|figure|a|p)>", "", text[end : below.start()]).strip()
        if not gap:
            return plain(below[2])
    return heads


def _place(text: str, div: str) -> int:
    m = re.search(rf"\bid=\\?[\"']?{re.escape(div)}\\?[\"'\s>]", text)
    return m.start() if m else -1


def _json(text: str, at: int) -> Tuple[Any, int]:
    return json.JSONDecoder().raw_decode(text, at)


def _charts(text: str, bills: Optional[Bills] = None) -> List[Tuple[int, Any]]:
    """Every chart of a page in reading order: where it stands and how to read its traces and layout."""
    found: List[Tuple[int, Any]] = []

    def call(at: int):
        data, end = _json(text, at)
        brace = text.find("{", end)
        plain_comma = brace >= 0 and text[end:brace].strip() == ","
        return data, (_json(text, brace)[0] if plain_comma else {})

    for m in _CALL.finditer(text):
        where = _place(text, m[2])
        if where >= 0:
            found.append((where, lambda at=m.end(): call(at)))
    for m in _FIGS.finditer(
        text
    ):  # one constant that holds every figure of the page by the name of its place
        try:
            figs = _json(text, m.end())[0]
        except ValueError:
            continue
        for name, f in figs.items():
            where = _place(text, name)
            if where >= 0 and isinstance(f, dict) and isinstance(f.get("data"), list):
                found.append((where, lambda f=f: (f["data"], f.get("layout") or {})))
    for m in _BOOK.finditer(
        text
    ):  # the shared growth chart (knowledge.shared.book_chart)
        where = text.rfind('class="book-chart"', 0, m.start())
        if where >= 0:
            found.append(
                (
                    where,
                    lambda at=m.end(), div=where: _book(
                        _json(text, at)[0], _tag(text, div), _above(text, div), bills
                    ),
                )
            )
    return sorted(found, key=lambda q: q[0])


def _tag(text: str, at: int) -> str:
    """The whole tag that holds the place ``at``."""
    return text[text.rfind("<", 0, at) : text.find(">", at) + 1]


def _grey(color: Any) -> bool:
    m = re.fullmatch(r"#([0-9a-fA-F]{2})([0-9a-fA-F]{2})([0-9a-fA-F]{2})", str(color))
    if not m:
        return str(color).lower() in ("grey", "gray", "lightgrey", "lightgray")
    rgb = [int(q, 16) for q in m.groups()]
    return max(rgb) - min(rgb) < 24 and 60 < max(rgb) < 230


def _book(
    d: Dict[str, Any], tag: str, words: str, bills: Optional[Bills]
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """The growth lines of a shared chart as traces, at the same volatility: the strategy (the line its page draws
    thickest) first, the grey ones last."""

    def wide(b: Dict[str, Any]) -> float:
        return float((b.get("line") or {}).get("width") or 0)

    books = sorted(
        d["books"], key=lambda b: (_grey((b.get("line") or {}).get("color")), -wide(b))
    )
    layout: Dict[str, Any] = {"growth": True}
    if 'data-same-vol="open"' in tag and not d.get("same_vol"):
        layout["same_vol"] = True  # its page holds the lines as they are to be shown
        days, lines = d["dates"], [b["y"] for b in books]
    else:
        days, lines, more = _level(d, books, "超额收益" in words, bills)
        layout.update(more)
    greys = [_grey((b.get("line") or {}).get("color")) for b in books]
    traces = [
        {
            "type": "scatter",
            "mode": "lines",
            "name": b["name"],
            "x": days,
            "y": y,
            "grey": grey,
            "dash": grey and sum(greys[:i]) > 0,
        }
        for i, (b, y, grey) in enumerate(zip(books, lines, greys))
    ]
    return traces, layout


def _level(
    d: Dict[str, Any], books: List[Dict[str, Any]], excess: bool, bills: Optional[Bills]
) -> Tuple[List[str], List[List[Optional[float]]], Dict[str, Any]]:
    """Every book's return above cash at 10% volatility a year, from the first day the strategy holds something.

    A chart says for each book what its Sharpe takes off ("excess": it is above cash already; "cash": the cash line saved
    with it; "raw": the page had no cash). For a raw book the bill rate comes from ``bills``, unless its idle money
    earned nothing: then the rate would be taken off money that is not there, and the caption says it was not.
    """
    import pandas as pd

    from knowledge.shared.book_chart import to_volatility

    index = pd.to_datetime(d["dates"])
    growth = pd.DataFrame({i: b["y"] for i, b in enumerate(books)}, index=index)
    r = growth.astype(float).pct_change(fill_method=None).iloc[1:]
    kinds = [b.get("sharpe") or ("excess" if excess else "raw") for b in books]
    cash = None
    if d.get("cash"):
        cash = pd.Series(d["cash"], index=index, dtype=float)
        cash = cash.ffill().pct_change(fill_method=None).iloc[1:]
    raw = [i for i, k in enumerate(kinds) if k == "raw"]
    unpaid = any((r[i] == 0).mean() > IDLE for i in raw)
    rate = bills(r.index) if raw and bills and not unpaid else None
    if raw and rate is None and not unpaid:
        return d["dates"], [b["y"] for b in books], {}
    for i, kind in enumerate(kinds):
        less = cash if kind == "cash" else rate if kind == "raw" else None
        if less is not None:
            r[i] = r[i] - less
    first = held(r[0])
    r = r.loc[first:]
    # a line that starts later is measured from its own first day: idle years would lift it above 10%
    r = r.apply(lambda q: q.loc[held(q) :])
    drawn, k = to_volatility(r)
    at = growth.index.get_loc(first)
    base = pd.DataFrame(1.0, index=[growth.index[at - 1]], columns=r.columns)
    out = pd.concat([base, (1 + drawn.fillna(0.0)).cumprod()])
    for i in out:  # nothing is drawn before a line's own first day
        out.loc[
            out.index < growth.index[growth.index.get_loc(held(r[i])) - 1], i
        ] = None
    more = {"same_vol": True, "mults": [float(q) for q in k], "cash_in": unpaid}
    if waited(growth.index[0], first):
        more["start"] = f"{first:%Y-%m-%d}"
    return [f"{q:%Y-%m-%d}" for q in out.index], out.round(5).T.values.tolist(), more


def _mark(tag: str) -> Optional[str]:
    """What ``data-cover`` says on a tag: None when it is not there, '' when it says nothing more."""
    m = re.search(r"\bdata-cover(?:=([\"'])(.*?)\1)?(?=[\s/>])", tag, re.S)
    return None if m is None else plain(m[2] or "")


def _refused(f: Figure, layout: Dict[str, Any]) -> bool:
    axes = [layout.get(q) or {} for q in ("xaxis", "yaxis")]
    said = [f.title, _title(layout), *map(_title, axes), *(s.name for s in f.series)]
    return any(_OLD.search(q) for q in said)


def from_page(
    text: str, source: str, bills: Optional[Bills] = None
) -> Optional[Figure]:
    """The page's main figure: the one marked ``data-cover``, else the first that can be drawn."""
    first = None
    asked = "data-cover" in text
    for at, read in _charts(text, bills):
        tag = _tag(text, at)
        mark = _mark(tag)
        if first is not None and mark is None:
            continue
        try:
            data, layout = read()
            got = build(data, layout, _above(text, at), source)
        except (ValueError, KeyError, TypeError):
            continue  # its arguments are JavaScript, not JSON
        if got is None or _refused(got, layout):
            continue
        got.own = mark or WORDED.get(source.rsplit("/", 1)[-1][11:], "")
        if 'data-same-vol="open"' in tag:
            got.growth = got.same_vol = True
        if mark is not None or not asked:
            return got
        first = first or got
    return first


def picture_of_page(text: str, source: str, marked: bool = False) -> Optional[Figure]:
    """The first saved picture a tile can show; with ``marked`` only one its page names as the cover."""
    for m in _IMG.finditer(text):
        tag = m[0].replace(m[1], "")
        mark, title = _mark(tag), _above(text, m.start() + 1)
        if marked and mark is None:
            continue
        alt = re.search(r"\balt=([\"'])(.*?)\1", tag, re.S)
        alt = plain(alt[2]) if alt else ""
        got = _picture(m[1], alt if _zh(alt) else title, source, f"{title} {alt}", mark)
        if got:
            return got
    return None


def _outputs(text: str) -> Iterator[Tuple[str, Dict[str, Any], str]]:
    """Each saved output of a notebook with the heading that stands above it and the picture file its cell shows."""
    heading = ""
    for cell in json.loads(text).get("cells", []):
        body = cell.get("source", "")
        body = "".join(body) if isinstance(body, list) else body
        if cell.get("cell_type") == "markdown":
            lines = [q.strip() for q in body.splitlines() if q.strip()]
            heads = [q.lstrip("#").strip() for q in lines if q.startswith("#")]
            heading = (heads or [heading])[-1]
        for out in cell.get("outputs", []):
            if isinstance(out.get("data"), dict):
                file = _NAMED.search(body)
                yield plain(re.sub(r"[*`]", "", heading)), out["data"], (
                    file[1] if file else ""
                )


def from_notebook(text: str, source: str) -> Optional[Figure]:
    """The notebook's first figure someone drew; the bars a template draws of every saved table do not count."""
    for heading, data, _ in _outputs(text):
        spec = data.get(PLOTLY)
        if not isinstance(spec, dict):
            continue
        own = plain(_title(spec.get("layout") or {}))
        try:
            got = build(
                spec.get("data") or [], spec.get("layout") or {}, own or heading, source
            )
        except (ValueError, KeyError, TypeError):
            continue
        if got and _refused(got, spec.get("layout") or {}):
            continue
        if got and _FILE.match(own):
            long = max(len(s.x) for s in got.series)
            if got.x_kind != "date" or long < 60:
                continue
            got.title = re.split("[：:]", own, maxsplit=1)[-1] if "：" in own else heading
        if got:
            return got
    return None


def read(text: str, name: str, bills: Optional[Bills] = None) -> Optional[Figure]:
    """The main figure of one page or notebook: the one it names, else the first chart that can be drawn, else the first
    saved picture a tile can show. ``bills`` gives the bill rate of the days it is asked for.
    """
    if name.endswith(".ipynb"):
        return from_notebook(text, name)  # never a saved picture: small and English
    text = _lean(text)
    return (
        picture_of_page(text, name, marked=True)
        or from_page(text, name, bills)
        or picture_of_page(text, name)
    )


def wants_words(text: str, name: str) -> bool:
    """True for a page that asks for no picture (``data-cover="none"``): its study's notebooks are not tried either."""
    if name.rsplit("/", 1)[-1][11:] in WORDS_ONLY:
        return True
    return name.endswith(".html") and bool(
        re.search(r"<[^<>]*\bdata-cover=[\"']none[\"']", text)
    )


def _picture(
    uri: str, title: str, source: str, said: str = "", mark: Optional[str] = None
) -> Optional[Figure]:
    """A saved image, small enough to travel with the page (``thumb`` for the cover); None for a logo or an icon, for
    the abolished chance to pass, and, unless its page names it, for one a tile cannot show or that shows only the
    books an idea is compared with."""
    if _OLD.search(said) or (mark is None and _RIVALS.search(said)):
        return None
    head, _, body = uri.partition(",")
    if "svg" in head:
        uri = re.sub(r"\s+", "", uri)
        return Figure(title, source, own=mark or "", picture=uri, thumb=uri)
    from PIL import Image

    im = Image.open(io.BytesIO(base64.b64decode(body)))
    low, high = READABLE
    if im.width < 120 or im.height < 80:
        return None
    if mark is None and not low <= im.height / im.width < high:
        return None
    im = im.convert("RGBA")
    paper = Image.new("RGB", im.size, "white")
    paper.paste(im, mask=im.split()[3])

    def saved(box: Tuple[int, int], deep: Optional[int] = None) -> str:
        small = paper.crop((0, 0, paper.width, deep or paper.height))
        small.thumbnail(box)
        out = io.BytesIO()
        small.save(out, "WEBP", quality=66)
        return "data:image/webp;base64," + base64.b64encode(out.getvalue()).decode()

    return Figure(
        title=title,
        source=source,
        own=mark or "",
        picture=saved((1100, 1400)),
        # a tall sheet its page names all the same: the cover shows its top at full width
        thumb=saved(
            (560, 280), im.width // 2 if im.height >= high * im.width else None
        ),
    )


# ---------------------------------------------------------------------- one Plotly figure -> what the small chart draws
def _title(layout: Dict[str, Any]) -> str:
    t = layout.get("title")
    return str(t.get("text") or "") if isinstance(t, dict) else str(t or "")


def _array(v: Any) -> List[Any]:
    """A trace's values; Plotly 6 and later pack numbers as ``{"dtype", "bdata"}``."""
    if isinstance(v, dict) and "bdata" in v:
        import numpy as np

        return np.frombuffer(base64.b64decode(v["bdata"]), dtype=v["dtype"]).tolist()
    return v if isinstance(v, list) else []


def _num(v: Any) -> Optional[float]:
    if v is None or isinstance(v, bool):
        return None
    try:
        q = float(v)
    except (TypeError, ValueError):
        return None
    return q if math.isfinite(q) else None


def _day(v: Any) -> Optional[float]:
    try:
        return float(date.fromisoformat(str(v)[:10]).toordinal())
    except ValueError:
        return None


def _scale(
    columns: Sequence[Sequence[Any]], asked: str
) -> Tuple[str, List[List[Optional[float]]], List[str]]:
    """Numbers, days or words: how the values of one axis are placed, and the words themselves."""
    seen = [v for c in columns for v in c if v is not None and v != ""]
    if asked not in ("category", "date") and all(_num(v) is not None for v in seen):
        return "number", [[_num(v) for v in c] for c in columns], []
    if asked != "category" and all(_day(v) is not None for v in seen):
        return "date", [[_day(v) for v in c] for c in columns], []
    words = {w: float(i) for i, w in enumerate(dict.fromkeys(str(v) for v in seen))}
    return "words", [[words.get(str(v)) for v in c] for c in columns], list(words)


def _log(values: List[Optional[float]]) -> List[Optional[float]]:
    return [math.log10(v) if v is not None and v > 0 else None for v in values]


def _limits(axis: Dict[str, Any], kind: str) -> Optional[Tuple[float, float]]:
    r = axis.get("range")
    if kind == "words" or not isinstance(r, list) or len(r) != 2:
        return None
    a, b = (_day(r[0]), _day(r[1])) if kind == "date" else (_num(r[0]), _num(r[1]))
    return None if a is None or b is None or a == b else (min(a, b), max(a, b))


def _kind(t: Dict[str, Any]) -> str:
    if t.get("visible") in (False, "legendonly"):
        return ""
    form = t.get("type", "scatter")
    if form in ("bar", "histogram"):
        return "bars"
    if form not in ("scatter", "scattergl"):
        return ""
    mode = t.get("mode") or "lines"
    line = t.get("line") if isinstance(t.get("line"), dict) else {}
    if "lines" in mode and line.get("width") != 0:
        return "line"
    return "dots" if "markers" in mode else ""


def _seen(t: Dict[str, Any]) -> bool:
    """False for a trace its page hides or draws without ink (a band's edge, a legend's stand-in)."""
    if t.get("visible") in (False, "legendonly"):
        return False
    line = t.get("line") if isinstance(t.get("line"), dict) else {}
    return not (t.get("mode") == "lines" and line.get("width") == 0)


def _pale(t: Dict[str, Any], n: int) -> List[bool]:
    """Which bars their page greys out among coloured ones: an episode it does not count, for example."""
    marker = t.get("marker") if isinstance(t.get("marker"), dict) else {}
    colours = marker.get("color")
    if not isinstance(colours, list) or len(colours) != n:
        return []
    greys = [_grey(c) for c in colours]
    return greys if any(greys) and not all(greys) else []


def _refs(layout: Dict[str, Any], lying: bool) -> List[Tuple[float, str]]:
    """Straight lines across the sizes, other than the zero line, with the Chinese words that stand at them."""
    along, across = ("x", "y") if lying else ("y", "x")
    said: Dict[float, str] = {}
    for note in layout.get("annotations") or []:
        at = _num(note.get(along)) if isinstance(note, dict) else None
        if at is not None and _zh(str(note.get("text") or "")):
            said.setdefault(at, plain(note["text"]))
    out = []
    for s in layout.get("shapes") or []:
        if not isinstance(s, dict) or s.get("type") != "line":
            continue
        a, b = _num(s.get(f"{along}0")), _num(s.get(f"{along}1"))
        wide = str(s.get(f"{across}ref") or "")
        if a and a == b and s.get(f"{along}ref", along) == along:
            if wide == "paper" or "domain" in wide:
                out.append((a, said.get(a, "")))
    return out[:3]


def build(
    data: Any, layout: Dict[str, Any], title: str, source: str
) -> Optional[Figure]:
    """What the small chart draws of a Plotly figure: its first pair of axes; None when nothing there can be drawn."""
    kept = [
        (t, _kind(t))
        for t in data
        if isinstance(t, dict)
        and t.get("xaxis", "x") in ("x", None)
        and t.get("yaxis", "y") in ("y", None)
        and _kind(t)
    ]
    if not kept:
        return None
    shown = [t for t in data if isinstance(t, dict) and _seen(t)]
    ax, ay = layout.get("xaxis") or {}, layout.get("yaxis") or {}
    names = [v for t, _ in kept for v in _array(t.get("y"))]
    lying = any(t.get("orientation") == "h" and k == "bars" for t, k in kept) or (
        ay.get("type") not in ("date", "log")
        and any(
            isinstance(v, str) and _num(v) is None and _day(v) is None for v in names
        )
    )
    xs, ys = [], []
    for t, k in kept:
        a, b = _array(t.get("x")), _array(t.get("y"))
        if t.get("type") == "histogram":
            import numpy as np

            values = [v for v in map(_num, a) if v is not None]
            if len(values) < 5:
                a, b = [], []
            else:
                n, edges = np.histogram(values, bins=BINS)
                a, b = ((edges[:-1] + edges[1:]) / 2).tolist(), n.tolist()
        a, b = (b, a) if lying else (a, b)  # places first, sizes second
        if not a:
            a = list(range(len(b)))
        n = min(len(a), len(b))
        xs.append(a[:n])
        ys.append(b[:n])
    place, size = (ay, ax) if lying else (ax, ay)
    kind, px, words = _scale(xs, str(place.get("type") or ""))
    x_log, y_log = (
        place.get("type") == "log" and kind == "number",
        size.get("type") == "log",
    )
    series = []
    for (t, k), a, b in zip(kept, px, ys):
        b = [_num(v) for v in b]
        a, b = (_log(a) if x_log else a), (_log(b) if y_log else b)
        if sum(p is not None and q is not None for p, q in zip(a, b)) >= (
            1 if k == "bars" else 2
        ):
            series.append(
                Series(
                    plain(t.get("name")),
                    k,
                    a,
                    b,
                    grey=t.get("grey") is True,
                    dash=t.get("dash") is True,
                    pale=_pale(t, len(a)) if k == "bars" else [],
                )
            )
    if (
        not series
        or sum(q is not None for s in series for q in s.y) < 2
        or all(q in (None, 0.0) for s in series for q in s.y)
    ):
        return None
    bands = []
    for s in layout.get("shapes") or []:
        if (
            isinstance(s, dict)
            and s.get("type") == "rect"
            and s.get("xref", "x") == "x"
            and "domain"
            in str(s.get("yref", "")) + " domain" * (s.get("yref") == "paper")
            and not lying
            and kind != "words"
        ):
            one = _day if kind == "date" else _num
            p, q = one(s.get("x0")), one(s.get("x1"))
            if p is not None and q is not None:
                bands.append((min(p, q), max(p, q)))
    return Figure(
        title=title or plain(_title(layout)),
        source=source,
        series=series,
        x_kind=kind,
        x_words=words,
        x_log=x_log,
        y_log=y_log,
        x_range=_limits(place, kind),
        y_range=_limits(size, "number"),
        x_percent="%" in str(place.get("tickformat") or ""),
        y_percent="%" in str(size.get("tickformat") or ""),
        stacked=layout.get("barmode") in ("stack", "relative"),
        lying=lying,
        growth=layout.get("growth") is True,
        same_vol=layout.get("same_vol") is True,
        mults=layout.get("mults") or [],
        cash_in=layout.get("cash_in") is True,
        start=layout.get("start") or "",
        left_out=len(series) < len(shown),
        refs=_refs(layout, lying) if not y_log else [],
        bands=bands[:40],
    )


# ---------------------------------------------------------------------- drawing
def _thin(
    x: List[Optional[float]], y: List[Optional[float]], most: float
) -> List[List[Tuple[float, float]]]:
    """A line as unbroken stretches; a long one keeps the lowest and the highest point of each short piece."""
    parts, part = [], []
    for p, q in zip(x, y):
        if p is None or q is None:
            if part:
                parts.append(part)
            part = []
        else:
            part.append((p, q))
    if part:
        parts.append(part)
    total = sum(map(len, parts))
    if total <= most:
        return parts
    step = max(2, math.ceil(2 * total / most))
    out = []
    for part in parts:
        keep = [part[0]]
        for i in range(0, len(part), step):
            piece = part[i : i + step]
            ends = {
                min(range(len(piece)), key=lambda j: piece[j][1]),
                max(range(len(piece)), key=lambda j: piece[j][1]),
            }
            keep += [piece[j] for j in sorted(ends)]
        out.append(keep + [part[-1]])
    return out


def _ticks(lo: float, hi: float, n: int = 4) -> List[float]:
    raw = (hi - lo) / n
    if raw <= 0:
        return [lo]
    power = 10 ** math.floor(math.log10(raw))
    step = next(m * power for m in (1, 2, 2.5, 5, 10) if m * power >= raw * 0.999)
    first = math.ceil(lo / step - 1e-9)
    return [
        round(k * step, 12)
        for k in range(first, first + n + 3)
        if k * step <= hi + step * 1e-6
    ]


def _say(v: float, log: bool, percent: bool) -> str:
    v = 10**v if log else v
    if percent:
        return f"{v * 100:.3g}%"
    if abs(v) >= 1e6:
        return f"{v / 1e6:.3g}M"
    if abs(v) >= 1e4:
        return f"{v / 1e3:.3g}k"
    return f"{v:.3g}" if abs(v) < 1000 else f"{v:.0f}"


#: the width of one Chinese character of a drawing's label, in drawing units: page.CSS sets the labels in that size
GLYPH = 13
#: the baseline of the labels under a drawing, above its lower edge: a cover rounds its corners there
FOOT = 6
#: how wide a browser sets each sign of a number in the label font, as a share of GLYPH; a sign not named here takes
#: 0.64, the widest digit (measured at 13 px: "0.001" is 33 units, "-100%" 40)
SIGNS = {".": 0.29, "1": 0.46, "-": 0.47, "k": 0.54, "7": 0.58, "M": 0.87, "%": 0.92}


def _number_wide(text: str) -> float:
    """How wide a number on an axis is, in drawing units, sign by sign."""
    return sum(SIGNS.get(c, 0.64) for c in text) * GLYPH


def _wide(text: str) -> float:
    """How wide a label is, in drawing units: a Chinese character takes a whole one, a letter or digit just over half."""
    return sum(1.0 if ord(c) >= 0x2E80 else 0.56 for c in text) * GLYPH


def _fit(text: str, room: float) -> str:
    """The label; where it is wider than ``room`` drawing units, without its spaces, or else cut with …."""
    if _wide(text) <= room + 2:
        return text
    if _wide(text.replace(" ", "")) <= room + 2:
        return text.replace(" ", "")
    while text and _wide(text + "…") > room + 2:
        text = text[:-1]
    return text + "…"


def _tone(s: Series, i: int) -> str:
    return f"f{i + 1}" if i < COLOURS and not s.grey else "f0"


def _steps(lo: float, hi: float) -> List[float]:
    """Round growths between two logs of growth, as logs: 0.5, 1, 2, 5 …; every tenth when the range is narrow."""
    for steps in ((1, 2, 5), (1, 1.5, 2, 3, 5, 7), (1, 1.1, 1.2, 1.3, 1.4, 1.6, 1.8)):
        at = [math.log10(m * 10.0**p) for p in range(-3, 4) for m in steps]
        at += [math.log10(q) for q in (0.7, 0.8, 0.9)] if len(steps) > 6 else []
        got = sorted(q for q in at if lo <= q <= hi)
        if len(got) > 2:
            return got if len(got) < 7 else got[:: math.ceil(len(got) / 6)]
    return got


def svg(f: Figure, w: int = 260, h: int = 111) -> str:
    """The figure as a small chart in the page's own colours (classes f0 to f4: grey, then one colour per series)."""
    if (
        f.growth
        and not f.y_log
        and all(q is None or q > 0 for s in f.series for q in s.y)
    ):
        # like a run's cover: one step up is one percentage, wherever the line stands
        f = replace(
            f,
            y_log=True,
            series=[replace(s, y=_log(s.y)) for s in f.series],
            y_range=None,
        )
    big = w > 400
    if _too_long(
        f, w
    ):  # bars whose names would be cut: on their side each name has a line of its own
        f = replace(f, lying=True)
    # the small one is a cover: its label stands above the drawing, not on it
    pl, pr, pt, pb = (120 if f.lying and big else 34), 8, (12 if big else 30), 18
    beside = _beside(f, w, h - pt - pb)
    grown = False
    if beside:  # a row per name, a line apart: the drawing is as tall as the names take
        pl, pt, pb = 12 + round(max(map(_wide, f.x_words))), 26, 16
        rows = pt + pb + len(f.x_words) * (GLYPH + 1)
        h, grown = max(h, rows), rows > h
    bars = [s for s in f.series if s.kind == "bars"]
    sizes = [q for s in f.series for q in s.y if q is not None]
    sizes += [v for v, _ in f.refs]
    if bars:
        sizes.append(0.0)
        if f.stacked:
            up: Dict[float, float] = {}
            down: Dict[float, float] = {}
            for s in bars:
                for p, q in zip(s.x, s.y):
                    if p is not None and q is not None:
                        pile = up if q >= 0 else down
                        pile[p] = pile.get(p, 0.0) + q
            sizes += [*up.values(), *down.values()]
    lo, hi = f.y_range or (min(sizes), max(sizes))
    if not f.y_range:
        pad = (hi - lo or abs(hi) or 1.0) * 0.04
        lo, hi = (
            lo - (0 if bars and lo == 0 else pad),
            hi + (0 if bars and hi == 0 else pad),
        )
    places = [p for s in f.series for p in s.x if p is not None]
    a, b = f.x_range or (min(places), max(places))
    spread = sorted({p for s in bars for p in s.x if p is not None})
    gap = min((q - p for p, q in zip(spread, spread[1:])), default=1.0) if bars else 0.0
    if bars or f.x_kind == "words":
        a, b = a - (gap or 1.0) / 2, b + (gap or 1.0) / 2
    if a == b:
        a, b = a - 1, b + 1
    # bars on their side in a narrow drawing: each name stands above its bar, which takes the lower half of its place
    named = (
        f.lying
        and not big
        and not beside
        and f.x_kind == "words"
        and len(f.x_words) <= 6
    )
    pt += 8 if named else 0  # the first name stands clear of the label in the corner
    ticks = _steps(lo, hi) if f.growth and f.y_log else _ticks(lo, hi, 4 if big else 3)
    # the numbers stand left of the drawing: the room there follows the longest of them
    if not f.lying:
        widest = max(
            (_number_wide(_say(t, f.y_log, f.y_percent)) for t in ticks), default=0
        )
        pl = max(pl, 8 + round(widest))
    long, tall = w - pl - pr, h - pt - pb

    def across(
        p: float,
    ) -> float:  # where a place lands: left to right, or top to bottom for lying bars
        part = (min(max(p, a), b) - a) / (b - a)
        return pt + tall * part if f.lying else pl + long * part

    def along(q: float) -> float:  # where a size lands
        part = (min(max(q, lo), hi) - lo) / (hi - lo)
        return pl + long * part if f.lying else pt + tall * (1 - part)

    out = []
    for p, q in f.bands:
        left, right = across(p), across(q)
        if right > pl and left < w - pr and q > a and p < b:
            out.append(
                f'<rect class="fband" x="{left:.1f}" y="{pt}" width="{max(right - left, 0.8):.1f}" height="{tall}"/>'
            )
    for t in ticks:
        at, zero = along(t), "one" if t == 0 else "gl"
        label = html.escape(_say(t, f.y_log, f.y_percent))
        if f.lying:
            # a number at the right end stays inside the drawing
            put = min(at, w - pr - _number_wide(_say(t, f.y_log, f.y_percent)) / 2)
            out.append(
                f'<line class="{zero}" x1="{at:.1f}" x2="{at:.1f}" y1="{pt}" y2="{h - pb}"/>'
                f'<text class="ax" x="{put:.1f}" y="{h - FOOT}" text-anchor="middle">{label}</text>'
            )
        else:
            out.append(
                f'<line class="{zero}" x1="{pl}" x2="{w - pr}" y1="{at:.1f}" y2="{at:.1f}"/>'
                f'<text class="ax" x="{pl - 4}" y="{at + GLYPH * 0.35:.1f}" text-anchor="end">{label}</text>'
            )
    base_up: Dict[float, float] = {}
    base_down: Dict[float, float] = {}
    zero_at = min(max(0.0, lo), hi)
    order = list(enumerate(f.series))
    for i, s in reversed(order) if f.growth else order:  # the strategy on top
        tone = _tone(s, i)
        if s.kind == "bars":
            k = bars.index(s)
            n = 1 if f.stacked else len(bars)
            wide = gap * (0.38 if named else 0.8) / n
            for j, (p, q) in enumerate(zip(s.x, s.y)):
                if p is None or q is None:
                    continue
                left = p - gap * (0 if named else 0.4) + (0 if f.stacked else k * wide)
                pile = base_up if q >= 0 else base_down
                start = pile.get(p, 0.0) if f.stacked else zero_at
                pile[p] = start + q if f.stacked else pile.get(p, 0.0)
                c0, c1 = sorted((across(left), across(left + wide)))
                d0, d1 = sorted((along(start), along(start + q if f.stacked else q)))
                x, y, dx, dy = (
                    (d0, c0, d1 - d0, c1 - c0)
                    if f.lying
                    else (c0, d0, c1 - c0, d1 - d0)
                )
                out.append(
                    f'<rect class="fb {"f0" if s.pale and s.pale[j] else tone}" x="{x:.1f}" y="{y:.1f}" width="{max(dx, 0.6):.1f}" height="{max(dy, 0.6):.1f}"/>'
                )
        elif s.kind == "line":
            for part in _thin(s.x, s.y, POINTS * w):
                pts = [(across(p), along(q)) for p, q in part]
                pts = [(y, x) for x, y in pts] if f.lying else pts
                out.append(
                    f'<polyline class="fl {tone}{" fdash" if s.dash else ""}" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}"/>'
                )
        else:
            dots = [(p, q) for p, q in zip(s.x, s.y) if p is not None and q is not None]
            for p, q in dots[:: max(1, math.ceil(len(dots) / DOTS))]:
                low = 0.2 * gap if named else 0.0
                x, y = (along(q), across(p + low)) if f.lying else (across(p), along(q))
                out.append(
                    f'<circle class="fb {tone}" cx="{x:.1f}" cy="{y:.1f}" r="{2.4 if big else 1.6}"/>'
                )
    for v, _ in f.refs:
        at = along(v)
        ends = (at, at, pt, h - pb) if f.lying else (pl, w - pr, at, at)
        out.append(
            '<line class="fref" x1="{:.1f}" x2="{:.1f}" y1="{:.1f}" y2="{:.1f}"/>'.format(
                *ends
            )
        )
    out.append(_words(f, a, b, across, w, h, pl, pr, beside))
    names = "、".join(s.name for s in f.series[:COLOURS] if s.name)
    what = short(f) if f.growth or f.own else f.title or short(f)
    said = html.escape(f"{LABEL}：{what}" + (f"（{names}）" if names else ""))
    return (
        f'<svg{" class=" + chr(34) + "tall" + chr(34) if grown else ""} viewBox="0 0 {w} {h}" role="img" aria-label="{said}"><title>{said}</title>'
        + "".join(out)
        + "</svg>"
    )


def _room(w: int, n: int) -> float:
    """How wide a name can be under each of ``n`` standing bars, in drawing units."""
    return max(3 * GLYPH, (w - 42) / max(n, 1))


def _too_long(f: Figure, w: int) -> bool:
    n = len(f.x_words)
    return (
        f.x_kind == "words"
        and not f.lying
        and 0 < n <= (14 if w > 400 else 6)
        and any(s.kind == "bars" for s in f.series)
        and all(s.kind != "line" for s in f.series)
        and max(map(_wide, f.x_words)) > _room(w, n) + 2
    )


def _beside(f: Figure, w: int, tall: int) -> bool:
    """A small drawing with many lying bars has no room for a name above each: short names stand left of them."""
    n = len(f.x_words)
    return (
        f.lying
        and w <= 400
        and f.x_kind == "words"
        and 0 < n <= 6
        and tall / n < GLYPH + 8
        and max(map(_wide, f.x_words)) <= 9 * GLYPH
    )


def _words(
    f: Figure,
    a: float,
    b: float,
    across,
    w: int,
    h: int,
    pl: int,
    pr: int,
    beside: bool = False,
) -> str:
    """The labels of the places: the two ends of a line, or the names of a few bars."""
    big = w > 400
    if f.x_kind == "words":
        room = 14 if big else 6
        if len(f.x_words) > room:
            return ""
        if f.lying and not big and not beside:
            return "".join(
                f'<text class="ax" x="{pl}" y="{across(i) - 3:.1f}">{html.escape(_fit(t, w - pl - pr))}</text>'
                for i, t in enumerate(f.x_words)
            )
        size = _room(w, len(f.x_words))
        if f.lying:
            return "".join(
                f'<text class="ax" x="{pl - 6}" y="{across(i) + GLYPH * 0.35:.1f}" text-anchor="end">'
                f"{html.escape(_fit(t, pl - 6))}</text>"
                for i, t in enumerate(f.x_words)
            )
        return "".join(
            f'<text class="ax" x="{across(i):.1f}" y="{h - FOOT}" text-anchor="middle">{html.escape(_fit(t, size))}</text>'
            for i, t in enumerate(f.x_words)
        )
    if f.lying:
        return ""
    if f.x_kind == "date":
        days = [date.fromordinal(int(v)).isoformat() for v in (a, b)]
        ends = [d[: 7 if days[0][:4] == days[1][:4] else 4] for d in days]
    else:
        ends = [_say(v, f.x_log, f.x_percent) for v in (a, b)]
    return (
        f'<text class="ax" x="{pl}" y="{h - FOOT}">{html.escape(ends[0])}</text>'
        f'<text class="ax" x="{w - pr}" y="{h - FOOT}" text-anchor="end">{html.escape(ends[1])}</text>'
    )
