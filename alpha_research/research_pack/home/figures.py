"""The cover of a card without a recorded run: the main figure of its own exploration (G277, owner decision DX188).

A new card has to reach the home page with its picture without anyone choosing one. A card with a run shows that run's
saved daily returns (``curves.py``). Every other card shows the first figure of its exploration page that can be drawn
small; where the page has none, the first one of the study's notebook; then a saved picture of either; without any, the
card says its stage in words. A page can name another figure as the main one: ``data-cover`` on that figure's ``<div>``.

Nothing is computed here but where a point lands on the screen: the numbers are the ones the page or notebook holds. The
picture is drawn for the page the home service sends and is never written into the repository.
"""

from __future__ import annotations

import base64
import html
import io
import json
import math
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple

LABEL = "探索图，不是检验结果"
COLOURS = 4  # series with a colour of their own; the ones after them are drawn in grey
POINTS = 0.6  # a line keeps this many points per unit of width: the lowest and the highest of each short stretch
DOTS = 400
BINS = 40
LIBRARY = 1_000_000  # a script longer than this that names plotly.js is the chart library, not a chart
PLOTLY = "application/vnd.plotly.v1+json"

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
    growth: bool = False  # a shared growth chart (knowledge.shared.book_chart)
    bands: List[Tuple[float, float]] = field(default_factory=list)
    picture: str = ""  # a saved image as a data URI, for the card's own page
    thumb: str = ""  # the same image, small, for the cover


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
    return said if re.search("[\u4e00-\u9fff]", said) else ""


def short(f: "Figure") -> str:
    """The caption for the one line a card has: without its number; a shared growth chart, whose caption gives its
    dates and settings, says which books it draws."""
    if f.growth:
        names = [re.sub(r"^M-\d+\s*|IDEA-\d+\s*", "", s.name) for s in f.series[:3]]
        return "收益曲线：" + "、".join(n for n in names if n)
    return re.sub(r"^图\s*[A-Z]?[\d.]+\w?\s*[·.、：:]?\s*", "", caption(f.title))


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


def _charts(text: str) -> List[Tuple[int, Any]]:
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
            found.append((where, lambda at=m.end(): _book(_json(text, at)[0])))
    return sorted(found, key=lambda q: q[0])


def _book(d: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """The growth lines of a shared chart as traces, as the page opens: at the same 10% volatility when it does (G276)."""
    if (d.get("same_vol") or {}).get("open"):
        from knowledge.shared.same_vol import opened_lines

        d = {**d, "books": opened_lines(d)}
    traces = [
        {
            "type": "scatter",
            "mode": "lines",
            "name": b["name"],
            "x": d["dates"],
            "y": b["y"],
        }
        for b in d["books"]
    ]
    return traces, {"growth": True}


def from_page(text: str, source: str) -> Optional[Figure]:
    """The page's main figure: the one marked ``data-cover``, else the first that can be drawn."""
    first = None
    asked = "data-cover" in text
    for at, read in _charts(text):
        tag = text[text.rfind("<", 0, at) : text.find(">", at)]
        marked = "data-cover" in tag
        if first is not None and not marked:
            continue
        try:
            got = build(*read(), _above(text, at), source)
        except (ValueError, KeyError, TypeError):
            continue  # its arguments are JavaScript, not JSON
        if got and (marked or not asked):
            return got
        first = first or got
    return first


def picture_of_page(text: str, source: str) -> Optional[Figure]:
    for m in _IMG.finditer(text):
        got = _picture(m[1], _above(text, m.start() + 1), source)
        if got:
            return got
    return None


def _outputs(text: str) -> Iterator[Tuple[str, Dict[str, Any]]]:
    """Each saved output of a notebook with the heading that stands above it."""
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
                yield plain(re.sub(r"[*`]", "", heading)), out["data"]


def from_notebook(text: str, source: str) -> Optional[Figure]:
    """The notebook's first figure someone drew; the bars a template draws of every saved table do not count."""
    for heading, data in _outputs(text):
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
        if got and _FILE.match(own):
            long = max(len(s.x) for s in got.series)
            if got.x_kind != "date" or long < 60:
                continue
            got.title = re.split("[：:]", own, maxsplit=1)[-1] if "：" in own else heading
        if got:
            return got
    return None


def picture_of_notebook(text: str, source: str) -> Optional[Figure]:
    for heading, data in _outputs(text):
        for mime in ("image/png", "image/jpeg"):
            body = data.get(mime)
            if body and PLOTLY not in data:
                body = "".join(body) if isinstance(body, list) else body
                got = _picture(f"data:{mime};base64,{body}", heading, source)
                if got:
                    return got
    return None


def read(text: str, name: str) -> Optional[Figure]:
    """The main figure of one page or notebook: the first chart that can be drawn, else the first saved picture."""
    if name.endswith(".ipynb"):
        return from_notebook(text, name) or picture_of_notebook(text, name)
    text = _lean(text)
    return from_page(text, name) or picture_of_page(text, name)


def _picture(uri: str, title: str, source: str) -> Optional[Figure]:
    """A saved image, small enough to travel with the page (``thumb`` for the cover); None for a logo or an icon."""
    head, _, body = uri.partition(",")
    if "svg" in head:
        uri = re.sub(r"\s+", "", uri)
        return Figure(title=title, source=source, picture=uri, thumb=uri)
    from PIL import Image

    im = Image.open(io.BytesIO(base64.b64decode(body)))
    if im.width < 120 or im.height < 80:
        return None
    im = im.convert("RGBA")
    paper = Image.new("RGB", im.size, "white")
    paper.paste(im, mask=im.split()[3])

    def saved(box: Tuple[int, int], deep: Optional[int] = None) -> str:
        small = paper.crop((0, 0, paper.width, min(deep or paper.height, paper.height)))
        small.thumbnail(box)
        out = io.BytesIO()
        small.save(out, "WEBP", quality=66)
        return "data:image/webp;base64," + base64.b64encode(out.getvalue()).decode()

    # a tall sheet of panels would be a stamp on the cover: the cover shows its top at full width
    top = paper.width // 2 if paper.height > 0.8 * paper.width else None
    return Figure(
        title=title,
        source=source,
        picture=saved((1100, 1400)),
        thumb=saved((560, 280), top),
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
            series.append(Series(plain(t.get("name")), k, a, b))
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


def _cut(text: str, n: int) -> str:
    return text if len(text) <= n else text[: n - 1] + "…"


def svg(f: Figure, w: int = 300, h: int = 128) -> str:
    """The figure as a small chart in the page's own colours (classes f0 to f4: grey, then one colour per series)."""
    big = w > 400
    # the small one is a cover: its label stands above the drawing, not on it
    pl, pr, pt, pb = (120 if f.lying and big else 34), 8, (12 if big else 28), 18
    bars = [s for s in f.series if s.kind == "bars"]
    sizes = [q for s in f.series for q in s.y if q is not None]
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
    for t in _ticks(lo, hi, 4 if big else 3):
        at, zero = along(t), "one" if t == 0 else "gl"
        label = html.escape(_say(t, f.y_log, f.y_percent))
        if f.lying:
            out.append(
                f'<line class="{zero}" x1="{at:.1f}" x2="{at:.1f}" y1="{pt}" y2="{h - pb}"/>'
                f'<text class="ax" x="{at:.1f}" y="{h - 4}" text-anchor="middle">{label}</text>'
            )
        else:
            out.append(
                f'<line class="{zero}" x1="{pl}" x2="{w - pr}" y1="{at:.1f}" y2="{at:.1f}"/>'
                f'<text class="ax" x="{pl - 4}" y="{at + 3:.1f}" text-anchor="end">{label}</text>'
            )
    base_up: Dict[float, float] = {}
    base_down: Dict[float, float] = {}
    zero_at = min(max(0.0, lo), hi)
    for i, s in enumerate(f.series):
        tone = f"f{i + 1}" if i < COLOURS else "f0"
        if s.kind == "bars":
            k = bars.index(s)
            n = 1 if f.stacked else len(bars)
            wide = gap * 0.8 / n
            for p, q in zip(s.x, s.y):
                if p is None or q is None:
                    continue
                left = p - gap * 0.4 + (0 if f.stacked else k * wide)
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
                    f'<rect class="fb {tone}" x="{x:.1f}" y="{y:.1f}" width="{max(dx, 0.6):.1f}" height="{max(dy, 0.6):.1f}"/>'
                )
        elif s.kind == "line":
            for part in _thin(s.x, s.y, POINTS * w):
                pts = [(across(p), along(q)) for p, q in part]
                pts = [(y, x) for x, y in pts] if f.lying else pts
                out.append(
                    f'<polyline class="fl {tone}" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}"/>'
                )
        else:
            dots = [(p, q) for p, q in zip(s.x, s.y) if p is not None and q is not None]
            for p, q in dots[:: max(1, math.ceil(len(dots) / DOTS))]:
                x, y = (along(q), across(p)) if f.lying else (across(p), along(q))
                out.append(
                    f'<circle class="fb {tone}" cx="{x:.1f}" cy="{y:.1f}" r="{2.4 if big else 1.6}"/>'
                )
    out.append(_words(f, a, b, across, w, h, pl, pr))
    names = "、".join(s.name for s in f.series[:COLOURS] if s.name)
    said = html.escape(f"{LABEL}：{f.title}" + (f"（{names}）" if names else ""))
    return (
        f'<svg viewBox="0 0 {w} {h}" preserveAspectRatio="none" role="img" aria-label="{said}"><title>{said}</title>'
        + "".join(out)
        + "</svg>"
    )


def _words(
    f: Figure, a: float, b: float, across, w: int, h: int, pl: int, pr: int
) -> str:
    """The labels of the places: the two ends of a line, or the names of a few bars."""
    big = w > 400
    if f.x_kind == "words":
        room = 14 if big else 6
        if len(f.x_words) > room or (f.lying and not big):
            return ""
        size = max(3, int((w - pl - pr) / max(len(f.x_words), 1) / 9))
        if f.lying:
            return "".join(
                f'<text class="ax" x="{pl - 6}" y="{across(i) + 3:.1f}" text-anchor="end">{html.escape(_cut(t, 14))}</text>'
                for i, t in enumerate(f.x_words)
            )
        return "".join(
            f'<text class="ax" x="{across(i):.1f}" y="{h - 4}" text-anchor="middle">{html.escape(_cut(t, size))}</text>'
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
        f'<text class="ax" x="{pl}" y="{h - 4}">{html.escape(ends[0])}</text>'
        f'<text class="ax" x="{w - pr}" y="{h - 4}" text-anchor="end">{html.escape(ends[1])}</text>'
    )
