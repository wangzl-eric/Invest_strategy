"""Put the growth charts of a saved page on the same 10% volatility a year (G276, 2026-12-23).

Owner, by voice, 2026-12-23: "所有的这个图或者是比较吧，我觉得都应该统一 volatility". A line that takes four times the risk
ends higher or lower for that reason alone, so lines are compared only after each has been brought to the same volatility.

``knowledge.shared.book_chart`` does it for a page built today. This tool does it for a page already saved, from the
numbers inside the page: nothing is run again, and what others wrote into the page (the lead's box) stays.

    python -m knowledge.shared.same_vol list  <page.html>                      # its growth charts: number, id, volatility of each line
    python -m knowledge.shared.same_vol apply <page.html> --chart 1 [--cash | --excess] [--name "旧名=M-010 旧名"]
    python -m knowledge.shared.same_vol leave <page.html> --chart 2 --why "三条线是同一份收益的三个部分，不比高低"
    python -m knowledge.shared.same_vol check <page.html ...>                  # exit 1: a chart of two lines or more without it

What is scaled is each line's return above cash, times one number, over the window drawn. ``--cash`` takes the three-month
bill (DTB3, by its release date, from the data lake) off lines that include cash; ``--excess`` says the lines are above
cash already. A chart that says neither is refused: the study's builder tells which. ``--no-cash-in NAME`` names a line that
earns no cash inside a ``--cash`` chart (a leg held within the day). The original stays behind the switch 原样.

A builder calls the same function on the page it is about to write, so a rebuilt page keeps it::

    from knowledge.shared import same_vol
    page = same_vol.apply(page, {"c1": "excess"})
"""

from __future__ import annotations

import argparse
import base64
import functools
import html as _html
import json
import math
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, Union

from knowledge.shared import book_chart as bc

STATES = ("open", "not-a-contest")
BILLS = "data_lake/clean/fred/macro/global/native/series_id=DTB3/part-000.parquet"
CASH_NAME = "3 个月国库券（DTB3，按发布日）"
MIN_POINTS = 24  # fewer points are not a growth line of a book
UNEQUAL = 1.10  # volatilities this close draw the same picture

_FRAG = re.compile(r'<div id="([\w-]+)" class="book-chart" ([^>]*)>')
_CALL = re.compile(
    r"Plotly\.(?:newPlot|react)\(\s*([\"'])([^\"']{1,120})\1\s*,\s*(?=\[)"
)
_FIGS = re.compile(r"\b(?:const|let|var)\s+FIGS\s*=\s*(?=\{)")
_STATE = re.compile(r'data-same-vol="([^"]*)"')
_WHY = re.compile(r'data-same-vol-why="[^"]{6,}"')
_PER_YEAR = ((4, 252), (10, 52), (45, 12), (120, 4))  # median gap in days -> periods


# --------------------------------------------------------------------------- numbers


@functools.lru_cache(maxsize=1)
def bills():
    """DTB3 (percent a year) by the day it was published, from the data lake; read once, never written."""
    import pandas as pd

    from alpha_research.quant_data.pit import apply_publication_lag

    root = Path(
        os.environ.get("IBKR_SHARED_ROOT") or Path(__file__).resolve().parents[2]
    )
    raw = pd.read_parquet(root / BILLS)[["date", "value"]].assign(series_id="DTB3")
    seen = apply_publication_lag(raw).set_index("date")["value"]
    return seen.astype(float).sort_index()


def cash_growth(dates: Sequence[str], dtb3=None) -> List[float]:
    """Growth of 1 in three-month bills on ``dates``: what a funded line has to beat."""
    import pandas as pd

    from alpha_research.backtests.reporting.raw_sharpe import cash_per_session

    idx = pd.DatetimeIndex(pd.to_datetime(list(dates)))
    rate = cash_per_session(bills() if dtb3 is None else dtb3, idx)
    gap = _per_year(dates)
    rate = (
        rate * bc.TRADING_DAYS / gap
    )  # a weekly or monthly line earns its own share of the year
    rate.iloc[0] = 0.0  # the first point is the start, not a return
    return bc._round((1.0 + rate).cumprod().tolist(), 8)


def _per_year(dates: Sequence[str]) -> int:
    import pandas as pd

    gaps = pd.Series(pd.to_datetime(list(dates))).diff().dt.days.dropna()
    middle = float(gaps.median()) if len(gaps) else 1.0
    return next((n for most, n in _PER_YEAR if middle <= most), 1)


def _array(v: Any) -> List[Any]:
    if isinstance(v, dict) and "bdata" in v:
        import numpy as np

        return np.frombuffer(base64.b64decode(v["bdata"]), dtype=v["dtype"]).tolist()
    return v if isinstance(v, list) else []


def _days(v: Any) -> List[str]:
    out = [str(q)[:10] for q in _array(v)]
    return (
        out if out and all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", q) for q in out) else []
    )


def growth_line(trace: Mapping[str, Any]) -> bool:
    """A line of dates and money that starts near 1 (or 100): the growth of a book."""
    if trace.get("type", "scatter") not in ("scatter", "scattergl"):
        return False
    if "lines" not in (trace.get("mode") or "lines") or trace.get("stackgroup"):
        return False
    y = _array(trace.get("y"))
    if len(y) < MIN_POINTS or len(_days(trace.get("x"))) != len(y):
        return False
    seen = [v for v in y if isinstance(v, (int, float)) and math.isfinite(v)]
    if len(seen) != len(y) or min(seen) <= 0:
        return False
    return 0.85 <= seen[0] <= 1.15 or 85 <= seen[0] <= 115


def _fall_line(trace: Mapping[str, Any]) -> bool:
    y = [v for v in _array(trace.get("y")) if v is not None]
    return (
        trace.get("type", "scatter") in ("scatter", "scattergl")
        and len(y) >= MIN_POINTS
        and max(y) <= 1e-9
        and min(y) < 0
    )


def rescale(
    dates: Sequence[str], y: Sequence[float], cash: Optional[Sequence[float]] = None
) -> Tuple[List[float], Dict[str, float]]:
    """One line at the target volatility: its growth from 1, and the numbers before and after.

    Each period's return above cash times one factor, compounded; the same arithmetic as ``book_chart.to_volatility``.
    """
    import numpy as np

    late = 0
    g = np.asarray(y, dtype=float)
    r = g[1:] / g[:-1] - 1
    if cash is not None:
        c = np.asarray(cash, dtype=float)
        r = r - (c[1:] / c[:-1] - 1)
        late = bc.not_started(g)
        r[:late] = 0.0
    vol = float(r[late:].std(ddof=1) * math.sqrt(_per_year(dates)))
    k = bc.TARGET_VOL / vol if vol > 1e-6 else 1.0
    out = np.concatenate([[1.0], np.cumprod(1 + k * r)])

    def fall(v) -> float:
        return float((v / np.maximum.accumulate(v) - 1).min())

    return out.tolist(), {
        "vol": vol,
        "multiple": k,
        "end": float(g[-1] / g[0]),
        "max_drawdown": fall(g),
        "end_same_vol": float(out[-1]),
        "max_drawdown_same_vol": fall(out),
    }


def opened_lines(data: Mapping[str, Any]) -> List[Dict[str, Any]]:
    """The books of a shared chart that opens at the same volatility, each with the line its reader sees first."""
    cash = data.get("cash")
    return [
        {
            **b,
            "y": rescale(
                data["dates"], b["y"], None if b.get("sharpe") == "excess" else cash
            )[0],
        }
        for b in data["books"]
    ]


# --------------------------------------------------------------------------- the charts of a page


class Chart:
    """One growth chart of a saved page: where it stands and how to read it."""

    def __init__(
        self,
        cid: str,
        at: int,
        kind: str,
        tag: str,
        books: List[Tuple[str, List[str], List[float]]],
        **more: Any,
    ):
        self.id, self.at, self.kind, self.tag, self.books = cid, at, kind, tag, books
        self.more = more

    @property
    def state(self) -> str:
        m = _STATE.search(self.tag)
        return m.group(1) if m else ""


def charts(text: str) -> List[Chart]:
    """The growth charts of a page, in reading order; other charts (bars, rates, scatter) are not listed."""
    out: List[Chart] = []
    read = json.JSONDecoder().raw_decode
    for m in _FRAG.finditer(text):
        end = text.find("</script></div>", m.start())
        at = text.find("var D=", m.start(), end)
        if end < 0 or at < 0:
            continue
        data, stop = read(text, at + 6)
        books = [(b["name"], data["dates"], b["y"]) for b in data["books"]]
        out.append(
            Chart(m[1], m.start(), "book_chart", m[0], books, data=data, end=end + 15)
        )

    def plain(cid: str, traces: List[Any], **more: Any) -> None:
        tag = re.search(rf"<\w+[^<>]*\bid=[\"']?{re.escape(cid)}[\"'\s>][^<>]*>?", text)
        books = [
            (str(t.get("name") or f"第 {n + 1} 条线"), _days(t["x"]), _array(t["y"]))
            for n, t in enumerate(traces)
            if isinstance(t, dict) and growth_line(t)
        ]
        if tag and books:
            out.append(
                Chart(cid, tag.start(), "plotly", tag[0], books, traces=traces, **more)
            )

    for m in _CALL.finditer(text):
        if text[max(0, m.start() - 9) : m.start()].endswith("function "):
            continue
        try:
            traces, end = read(text, m.end())
        except ValueError:
            continue
        brace = text.find("{", end)
        if brace < 0 or text[end:brace].strip() != ",":
            continue
        layout, stop = read(text, brace)
        plain(m[2], traces, layout=layout, span=(m.end(), stop))
    for m in _FIGS.finditer(text):
        try:
            figs, stop = read(text, m.end())
        except ValueError:
            continue
        for cid, fig in figs.items():
            if isinstance(fig, dict) and isinstance(fig.get("data"), list):
                plain(
                    cid,
                    fig["data"],
                    layout=fig.get("layout") or {},
                    figs=(m.end(), stop),
                )
    return sorted(out, key=lambda c: c.at)


def pick(found: Sequence[Chart], which: Union[int, str]) -> Chart:
    """A chart by its number in reading order (1 is the first) or its id."""
    for n, c in enumerate(found, 1):
        if str(which) in (str(n), c.id):
            return c
    raise ValueError(
        f"no growth chart {which!r}; the page has "
        + (", ".join(f"{n} {c.id}" for n, c in enumerate(found, 1)) or "none")
    )


def unequal_charts(text: str) -> List[str]:
    """Growth charts of two lines or more that are neither at the same volatility nor marked, with a reason, as no contest."""
    out = []
    for n, c in enumerate(charts(text), 1):
        if len(c.books) < 2 or c.state == "open":
            continue
        if c.state == "not-a-contest" and _WHY.search(c.tag):
            continue
        names = "、".join(b[0][:18] for b in c.books[:3])
        out.append(
            f"chart {n} ({c.id}: {names})"
            + (" has no reason" if c.state == "not-a-contest" else "")
        )
    return out


# --------------------------------------------------------------------------- changing a page


def _mark(tag: str, attr: str) -> str:
    tag = re.sub(r'\s*data-same-vol(?:-why)?="[^"]*"', "", tag)
    return tag[:-1] + " " + attr + ">"


def _new_style(text: str, at: int) -> str:
    return "" if "button.bc-on" in text[:at] else bc._STYLE


def _fragment(
    text: str,
    c: Chart,
    basis: str,
    names: Mapping[str, str],
    dtb3,
    no_cash: Sequence[str],
) -> str:
    """A saved book_chart, brought to today's drawing code with the switch open."""
    data, part = c.more["data"], text[c.at : c.more["end"]]
    old = [b.get("sharpe") for b in data["books"]]
    had_cash = bool(data.get("cash"))
    if had_cash and basis == "cash":
        basis = "saved"
    if basis == "saved" and (None in old or "raw" in old):
        raise ValueError(
            f"{c.id}: the page does not say what its returns are; say cash or excess"
        )
    for b in data["books"]:
        if any(v is None for v in b["y"]):
            raise ValueError(f"{c.id}: {b['name']} has gaps")
        if basis != "saved":
            b["sharpe"] = "excess" if b["name"] in no_cash else basis
        b["name"] = names.get(b["name"], b["name"])
        b.setdefault("desc", "")
        why = bc.model_problem(b["name"])
        if why:
            raise ValueError(f"{c.id}: curve {b['name']!r} {why}; pass its new name")
    if basis == "cash":
        data["cash"] = cash_growth(data["dates"], dtb3)
    data.setdefault("cash", None)
    data["same_vol"] = {"target": bc.TARGET_VOL, "open": True}
    held = data.get("holdings")
    if held:
        held["book"] = names.get(held["book"], held["book"])
        held.setdefault("view", "ticker" if len(held["layers"]) == 1 else "sleeve")
    tag = _mark(
        re.sub(r'data-book-chart="v\d+"', bc.MARKER, c.tag), 'data-same-vol="open"'
    )
    body = part[len(c.tag) : part.index("<script>")]
    for a, b in names.items():  # the words around the picture name the lines too
        body = re.sub(
            rf"(?<!M-\d\d\d ){re.escape(_html.escape(a))}",
            lambda _m, b=b: _html.escape(b),
            body,
        )
    # the switches of a page built before v2 carry the class "on"
    body = body.replace(' class="on"', ' class="bc-on"')
    body = re.sub(
        r'<div class="bc-ctl">怎么比：.*?</div>\n?|<p class="bc-note">没给现金利率.*?</p>\n?',
        "",
        body,
        flags=re.S,
    )
    body = re.sub(r'<p class="bc-note" id="[\w-]+_mult">.*?</p>\n?', "", body)
    ctl = bc.volatility_control(True, bool(held))
    start = re.search(r'<div class="bc-ctl">起点：.*?</div>\n?', body, re.S) or re.search(
        r'<div class="bc-ctl">.*?_start".*?</div>\n?', body, re.S
    )
    if not start:
        raise ValueError(f"{c.id}: no start-date control found")
    body = body[: start.end()] + ctl + body[start.end() :]
    words = _html.escape(bc.multiples_line(bc.book_multiples(data)))
    fig = f'<div id="{c.id}_fig"></div>\n'
    if fig not in body:
        raise ValueError(f"{c.id}: no figure place found")
    body = body.replace(
        fig, fig + f'<p class="bc-note" id="{c.id}_mult">{words}</p>\n', 1
    )
    said = re.search(r"夏普 = .*?（(?:.*?)扣(.*?)(?:；|）；t)", body)
    cash_name = CASH_NAME
    if had_cash and said:
        cash_name = _html.unescape(said[1])
    line = bc.method_line([(b["name"], b["sharpe"]) for b in data["books"]], cash_name)
    body, n = re.subn(
        r'<p class="bc-note">按日算：.*?</p>', lambda _m: line, body, flags=re.S
    )
    if n != 1:
        raise ValueError(f"{c.id}: no method line found")
    return (
        text[: c.at]
        + _new_style(text, c.at)
        + tag
        + body
        + bc.chart_script(data, c.id)
        + "</div>"
        + text[c.more["end"] :]
    )


_PLAIN_JS = r"""(function(){var D=__DATA__,ID='__ID__',box=document.getElementById(ID+'_same');
function set(v){var s=v?D.same:D.raw;Plotly.update(ID,{y:s.y},s.layout,D.at);
  document.getElementById(ID+'_mult').textContent=v?D.words:D.words_raw;
  box.querySelectorAll('button').forEach(function(b){b.classList.toggle('bc-on',(b.getAttribute('data-v')==='1')===v);});}
box.querySelectorAll('button').forEach(function(b){b.addEventListener('click',function(){set(b.getAttribute('data-v')==='1');});});})();"""


def _axis(trace: Mapping[str, Any]) -> str:
    return "yaxis" + str(trace.get("yaxis") or "y")[1:]


def _plain(text: str, c: Chart, basis: str, dtb3, no_cash: Sequence[str]) -> str:
    """A plain Plotly figure: its growth and drawdown lines redrawn in place, the originals behind the switch."""
    if basis not in ("cash", "excess"):
        raise ValueError(f"{c.id}: say cash or excess")
    traces, layout = c.more["traces"], c.more["layout"]
    at, raw, same, mult, axes = [], [], [], {}, []
    scaled: Dict[str, List[float]] = {}
    for n, t in enumerate(traces):
        if not growth_line(t):
            continue
        if t.get("customdata") is not None or t.get("text") is not None:
            raise ValueError(
                f"{c.id}: hover numbers beside the line would stay as saved"
            )
        days, y = _days(t["x"]), _array(t["y"])
        name = str(t.get("name") or f"第 {n + 1} 条线")
        less = (
            cash_growth(days, dtb3) if basis == "cash" and name not in no_cash else None
        )
        g, s = rescale(days, y, less)
        base = 100.0 if y[0] > 50 else 1.0
        scaled[name] = g
        mult[name] = s["multiple"]
        at.append(n)
        raw.append(bc._round(y, 7))
        same.append(bc._round([base * v for v in g], 6))
        axes.append(_axis(t))
    grow = set(axes)
    for n, t in enumerate(traces):  # a drawdown line carries its growth line's name
        g = scaled.get(str(t.get("name") or ""))
        if n in at or g is None or not _fall_line(t):
            continue
        peak, fall = g[0], []
        for v in g:
            peak = max(peak, v)
            fall.append(v / peak - 1)
        y = _array(t["y"])
        size = 100.0 if min(y) < -1 else 1.0
        at.append(n)
        raw.append(bc._round(y, 6))
        same.append(bc._round([size * v for v in fall], 6))
        axes.append(_axis(t))
    keep: Dict[str, Any] = {}
    new: Dict[str, Any] = {}
    for a in sorted(set(axes)):
        ax = layout.setdefault(a, {})
        title = ax.get("title")
        words = title.get("text", "") if isinstance(title, dict) else (title or "")
        log = "，对数刻度" if ax.get("type") == "log" else ""
        if a in grow:
            keep[a + ".title.text"] = words
            new[a + ".title.text"] = f"超过现金的增长，波动都是 {bc.TARGET_VOL:.0%}{log}"
            ax["title"] = {
                **(title if isinstance(title, dict) else {}),
                "text": new[a + ".title.text"],
            }
        if ax.get("range"):
            keep[a + ".range"], new[a + ".autorange"] = ax.pop("range"), True
    for n, y in zip(at, same):
        traces[n]["y"] = y
    words, words_raw = bc.multiples_line(mult), bc.multiples_line(mult, False)
    blob = json.dumps(
        {
            "at": at,
            "raw": {"y": raw, "layout": keep},
            "same": {"y": same, "layout": new},
            "words": words,
            "words_raw": words_raw,
        },
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("</", "<\\/")
    script = _PLAIN_JS.replace("__DATA__", blob).replace("__ID__", c.id)

    def dump(v: Any) -> str:
        return json.dumps(v, ensure_ascii=False, separators=(",", ":")).replace(
            "</", "<\\/"
        )

    if "span" in c.more:
        a, b = c.more["span"]
        text = text[:a] + dump(traces) + "," + dump(layout) + text[b:]
        close = text.find("</script>", a) + len("</script>")
    else:
        a, b = c.more["figs"]
        figs = json.loads(text[a:b])
        figs[c.id].update(data=traces, layout=layout)
        text = text[:a] + dump(figs) + text[b:]
        close = text.find("</script>", a) + len("</script>")
    text = text[:close] + f"<script>{script}</script>" + text[close:]
    tag = re.search(re.escape(c.tag), text)
    ctl = f'<div id="{c.id}_same">{bc.volatility_control(True).replace("（见表）", "（见图下）")}</div>'
    line = f'<p class="bc-note" id="{c.id}_mult">{_html.escape(words)}</p>'
    end = tag.start() + _element(text[tag.start() :])
    drawn = _mark(c.tag, 'data-same-vol="open"') + text[tag.end() : end]
    return (
        text[: tag.start()]
        + _new_style(text, tag.start())
        + ctl
        + drawn
        + line
        + text[end:]
    )


def _element(text: str) -> int:
    """Length of the element that opens ``text`` (the plot's own place, normally empty)."""
    name = re.match(r"<(\w+)", text)[1]
    depth = 0
    for m in re.finditer(rf"<(/?){name}\b[^>]*>", text):
        depth += -1 if m[1] else 1
        if depth == 0:
            return m.end()
    raise ValueError("the chart's place is not closed")


Basis = Union[str, Mapping[str, Any]]


def apply(page: str, basis: Mapping[Union[int, str], Basis], *, dtb3=None) -> str:
    """``page`` with the named charts at the same volatility.

    ``basis``: chart (its id, or its number in reading order) -> "excess" (its returns are above cash already), "cash"
    (they include cash: DTB3 comes off), "saved" (a book_chart that already says), or a mapping with ``basis`` and, where
    needed, ``names`` (old curve name -> name with its registry id) and ``no_cash`` (lines that earn no cash).
    A chart already done is left as it is, so a builder may call this on every page it writes.
    """
    for which, how in basis.items():
        how = dict(how) if isinstance(how, Mapping) else {"basis": how}
        c = pick(charts(page), which)
        if c.state == "open":
            continue
        if len(c.books) < 2:
            raise ValueError(f"{c.id}: one line has nothing to be compared with")
        skip = tuple(how.get("no_cash", ()))
        unknown = [
            n
            for n in (*skip, *how.get("names", {}))
            if n not in {b[0] for b in c.books}
        ]
        if unknown:
            raise ValueError(f"{c.id}: no line called {unknown[0]!r}")
        if c.kind == "book_chart":
            page = _fragment(page, c, how["basis"], how.get("names", {}), dtb3, skip)
        else:
            page = _plain(page, c, how["basis"], dtb3, skip)
    return page


def leave(page: str, why: Mapping[Union[int, str], str]) -> str:
    """``page`` with the named charts marked as no contest between lines, and the reason under each."""
    for which, words in why.items():
        c = pick(charts(page), which)
        attr = bc.not_a_contest_attr(words)
        if attr in c.tag:
            continue
        at = page.index(c.tag, c.at)
        page = page[:at] + _mark(c.tag, attr) + page[at + len(c.tag) :]
    return page


def numbers(c: Chart, basis: Basis, dtb3=None) -> Dict[str, Dict[str, float]]:
    """Each line's volatility, end value and deepest fall, as saved and at the same volatility."""
    how = dict(basis) if isinstance(basis, Mapping) else {"basis": basis}
    out = {}
    data = c.more.get("data") or {}
    saved = {b["name"]: b.get("sharpe") for b in data.get("books", [])}
    for name, days, y in c.books:
        kind = saved.get(name) if how["basis"] == "saved" else how["basis"]
        cash = None
        if kind == "cash" and name not in how.get("no_cash", ()):
            cash = data.get("cash") or cash_growth(days, dtb3)
        out[name] = rescale(days, y, cash)[1]
    return out


# --------------------------------------------------------------------------- command line


def _name(text: str) -> Tuple[str, str]:
    old, sep, new = text.partition("=")
    if not sep:
        raise argparse.ArgumentTypeError('write --name "old name=M-010 new name"')
    return old, new


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m knowledge.shared.same_vol",
        description=__doc__.split("\n\n")[0],
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name, words in (
        ("list", "the growth charts of a page"),
        ("apply", "bring charts to the same volatility"),
        ("leave", "mark a chart whose lines are no contest"),
    ):
        s = sub.add_parser(name, help=words)
        s.add_argument("page", type=Path)
        if name != "list":
            s.add_argument(
                "--chart", action="append", required=True, help="number or id"
            )
        if name == "apply":
            how = s.add_mutually_exclusive_group()
            how.add_argument(
                "--cash", action="store_true", help="the lines include cash"
            )
            how.add_argument("--excess", action="store_true", help="above cash already")
            s.add_argument("--no-cash-in", action="append", default=[], metavar="LINE")
            s.add_argument("--name", action="append", default=[], type=_name)
        if name == "leave":
            s.add_argument("--why", required=True)
    c = sub.add_parser(
        "check", help="exit 1 when a chart of two lines or more is not done"
    )
    c.add_argument("pages", nargs="*", type=Path)
    args = parser.parse_args(argv)
    if args.cmd == "check":
        bad = 0
        for p in args.pages:
            for w in unequal_charts(p.read_text(encoding="utf-8")):
                bad += 1
                print(f"{p}: {w} is not at the same volatility")
        return 1 if bad else 0
    text = args.page.read_text(encoding="utf-8")
    if args.cmd == "list":
        for n, ch in enumerate(charts(text), 1):
            vols = {b[0]: rescale(b[1], b[2])[1]["vol"] for b in ch.books}
            print(f"{n} {ch.id} ({ch.kind}) same-vol={ch.state or 'none'}")
            for name, v in vols.items():
                print(f"    {v:6.1%}  {name}")
        return 0
    try:
        if args.cmd == "leave":
            new = leave(text, {w: args.why for w in args.chart})
        else:
            basis = "cash" if args.cash else "excess" if args.excess else "saved"
            new = text
            for w in args.chart:
                there = {b[0] for b in pick(charts(new), w).books}
                new = apply(
                    new,
                    {
                        w: {
                            "basis": basis,
                            "names": {a: b for a, b in args.name if a in there},
                            "no_cash": [n for n in args.no_cash_in if n in there],
                        }
                    },
                )
    except ValueError as e:
        print(f"{args.page}: {e}")
        return 2
    if new != text:
        args.page.write_text(new, encoding="utf-8")
        print(f"{args.page}: changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
