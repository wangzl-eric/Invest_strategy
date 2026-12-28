"""The home page's 收益分布 (G306, 2026-12-27): ``/returns`` and a folded block on a card's page.

Display only. It reads the saved daily series the strategy basket already offers (:meth:`basket.Desk.cards`) and the S&P
500 and 60/40 a study saved, computes with :mod:`alpha_research.portfolio.return_shape`, and draws. No strategy is run
again, nothing is written, no gate or verdict hangs on a number here, and nothing is simulated or resampled (DX155,
DX156). Every number is worked out when the page is served, so no number of a strategy stands in this file. The page is
for this computer only: the friends' edition never asks the server (``friends.py`` builds its own files).

Where the rows come from:

* one row per saved book of a card (只买 and 有买有卖 apart), and the base book, grouped by the home page's one rule for a
  card's result (:func:`page.result_key`);
* two yardsticks, S&P 500 and 60/40, from the file of the base book study (after costs, above cash, to 2025-09-30);
* the S&P 500 that is taken out of a strategy before its second t, cut by the regression to the strategy's own days, on
  the strategy's own clock: from one open to the next for a screen's book (:func:`open_market`), from close to close for
  every other book and for a screen of futures, which fills at the settle (:func:`basket.market`);
* which days a book held something, from what its run saved (:func:`holdings`); where a run saved nothing of it, a day
  with a return of 0 counts as aside, and the book's block says that no positions were saved.

The pictures of one strategy are asked for when they are opened (``/returns?part=…``), as figures in plain JSON that a
few lines of script hand to plotly.
"""

from __future__ import annotations

import html
import json
import math
import re
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple
from urllib.parse import parse_qs

import numpy as np
import pandas as pd

from alpha_research.portfolio import at_close
from alpha_research.portfolio import basket as bk
from alpha_research.portfolio import return_shape as rs
from alpha_research.research_pack.home import basket, curves, page, state, words
from knowledge.shared import page_look

#: the model the correlations are read against (the lineage registry's id of the old base book)
OLD_BASE = "M-010"
#: the yardsticks: key, id in the lineage registry, name, its column in the base book study's file
YARDS = (
    ("SPX", "M-002", "S&P 500", "SPY-cash"),
    ("MIX6040", "M-001", "60/40（股六债四）", "60/40-cash"),
)
SPX = YARDS[0][0]
#: the groups, in the order the table and the small pictures show them
GROUPS = (
    ("yard", "参照"),
    ("pass", words.RESULT["pass"]),
    ("fail", words.RESULT["fail"]),
    ("open", words.RESULT["open"]),
    ("none", "底仓（不做通过与否的检验）"),
)
BLUE, ORANGE, RED, GREY = "#257de0", "#f47230", "#ec4647", "#8a94a6"
#: behind the curve of a passed card that cannot be held as it stands; the basket page's words for it
LOOK_ONLY = "只能比较"
#: beside a book dated from one open to the next: what "a day" and its date mean there
OPEN_DAYS = "这条按开盘到开盘记账：图里说的某一天，是前一天开盘到这天开盘这一段，日期写的是结束的那天。"
#: in the block of a book whose run saved nothing that says which days it held something
NO_POSITIONS = "这条没有存下每天的持仓，哪些日子空着看不出来。"
#: why the basket page reads another Sharpe ratio off the same strategy
BASKET_NOTE = (
    f"策略篮子页每月用过去 {bk.WINDOW} 个月重新定一次大小、开头 {bk.WINDOW} 个月不算，有整股回放的还按整股另算、取两个里低的，"
    "所以同一条策略那边的夏普和这里会不一样。"
)
#: where the red line finds a t
SIDE_ZH = {1: "在红线右边", 0: "没到红线", -1: "在左边红线以外"}
esc = html.escape


@dataclass
class Book:
    """One row of the page: a saved book, or a yardstick."""

    key: str
    card: str  # '' for a yardstick and the base book
    name: str
    group: str  # a key of GROUPS
    daily: pd.Series
    shape: Optional[rs.Shape] = None
    problem: str = ""  # why there is no shape
    private: bool = False  # its numbers may not leave this computer
    note: str = ""  # what was corrected in its curve
    open_clock: bool = False  # dated open to open
    weights: Optional[pd.Series] = None  # how much was on, dated as daily
    beside: Optional[rs.Beside] = None  # with the old base book
    spx: Optional[float] = None  # monthly correlation with S&P 500, on beside's days
    model: str = ""
    holdable: bool = True  # the basket page's rule: it can be held as it stands

    @property
    def yard(self) -> bool:
        return self.group == "yard"

    @property
    def span(self) -> Tuple[pd.Timestamp, pd.Timestamp]:
        return self.daily.index[0], self.daily.index[-1]


def version(key: str) -> str:
    """Which of a run's two books this is, from its key; '' for a run with one book."""
    return "只买" if key.endswith(".long") else "有买有卖" * key.endswith(".ls")


def _shaped(book: Book, market: Optional[pd.Series]) -> Book:
    try:
        book.shape = rs.return_shape(book.daily, book.weights, market)
    except rs.ShapeError as exc:
        book.problem = str(exc)
    return book


def assemble(
    items: Sequence[Book],
    yards: Sequence[Book],
    base: Optional[pd.Series],
    market: Optional[pd.Series],
    market_open: Optional[pd.Series] = None,
) -> List[Book]:
    """The yardsticks and the books, each with its shape, and beside the old base book and the S&P 500. ``market`` and
    ``market_open``: the S&P 500 above cash from close to close and from open to open; a book is set against the one of
    its own clock, or against none."""
    out = [
        _shaped(b, None if b.key == SPX else (market_open if b.open_clock else market))
        for b in [*yards, *items]
    ]
    spx = next((b.daily for b in yards if b.key == SPX), None)
    for b in out:
        if base is None:
            continue
        b.beside = rs.beside(b.daily, base)
        if b.beside is not None and spx is not None:
            days = b.daily.loc[b.beside.first : b.beside.last]
            b.spx = rs.month_correlation(days, spx)[0]
    return out


# ----------------------------------------------------------------------------- reading
def open_market(reader: curves.Reader) -> Optional[pd.Series]:
    """SPY from one open to the next, above cash: the clock a screen keeps its books on
    (``signals.evaluate.open_to_open_returns`` of the adjusted open, ``open x total return index / close``). None where
    the lake or its opens cannot be read."""
    try:
        d = reader._parquet(reader.data.parent / basket.SPY)
        days = pd.to_datetime(d["session_date"])

        def column(name: str) -> pd.Series:
            return pd.Series(d[name].astype(float).to_numpy(), days)

        total = (1 + column("ret_total").fillna(0.0)).cumprod()
        adjusted = column("open") * total / column("close")
        bills = reader.bills(adjusted.index)
    except (OSError, KeyError, ValueError):
        return None
    if bills is None:
        return None
    return (adjusted / adjusted.shift(1) - 1 - bills).dropna()


def _covers(v: state.View, reader: curves.Reader) -> Dict[str, curves.Cover]:
    """The run the basket read each book from, by the part of the book's key before ``.long`` or ``.ls``: the rule of
    ``basket.shelf``."""
    out: Dict[str, curves.Cover] = {}
    members = [p for p in v.pool if p["state"] != "retired"]
    for p in members:
        c = basket._member(v, reader, p)
        if c is not None:
            short = re.split("[：（]", c.model_name)[0] if c.model else ""
            out[c.model if short else p["strategy_id"]] = c
    inside = {p["run"] for p in members}
    for r in v.rows:
        c = v.covers.get(r.id)
        if c is not None and not c.sandbox and c.run not in inside:
            out[r.id] = c
    return out


def _weights(file: Path) -> pd.DataFrame:
    w = pd.read_parquet(file)
    if "date" in w.columns:
        w = w.set_index("date")
    w.index = pd.to_datetime(w.index)
    return w.select_dtypes("number")


def _screen_held(
    reader: curves.Reader,
    file: Path,
    told: Dict[str, Any],
    label: pd.DataFrame,
    scores: pd.DataFrame,
) -> Optional[pd.Series]:
    """How much of a screen's saved book was on, a day at a time: its positions built again from the run's saved scores
    by the screen's own functions, and believed only when they give the saved turnover back.
    """
    from alpha_research.signals import evaluate as ev

    book = file.stem[len("portfolio_") :]
    if book == "signal":
        w = ev.positions(scores, told["scope"], told["kind"])
    else:
        name, w = ev.long_only_book(scores, told["scope"], len(label.columns))
        if name != book:
            return None
    w = w.reindex(columns=label.columns).fillna(0.0)
    slot = (told.get("no_trade_band") or {}).get("fraction_of_equal_slot")
    every = told["rebalance_days"]
    held = (
        ev.banded_held(w, every, ev.band_width(label, slot))
        if slot
        else ev.held(w, every)
    )
    saved = reader._parquet(file)["turnover"]
    again = held.diff().abs().sum(axis=1).shift(2).reindex(saved.index)
    if not (again - saved).abs().lt(1e-9).all():
        return None
    return held.shift(2).abs().sum(axis=1)


def _held_by_run(
    reader: curves.Reader,
    c: curves.Cover,
    told: Dict[str, Any],
    corrected: Dict[str, pd.DataFrame],
) -> Dict[str, pd.Series]:
    """'' (a run with one book), 'long' or 'ls' -> how much was on, dated as that book's returns are."""
    run = (reader.data / c.path).parent
    if c.kind == "screen":
        stages = run.parent
        if told.get("asset_class") != "futures":
            # the book is marked at the close (G314): its days and what it held come from the one loader
            out = {}
            for file in sorted(run.glob("portfolio_*.parquet")):
                book = file.stem[len("portfolio_") :]
                wanted = book in ("signal", "long_flat") or re.fullmatch(
                    r"top_\d+", book
                )
                if not wanted or (corrected and book not in corrected):
                    continue
                on = at_close.mark_file(file, corrected=corrected.get(book)).on
                if on is not None:
                    out["ls" if book == "signal" else "long"] = on
            return out
        if corrected:
            return {
                "ls" if book == "signal" else "long": days["exposure"].abs()
                for book, days in corrected.items()
            }
        label = pd.read_parquet(stages / "04_eval/open_to_open.parquet")
        scores = pd.read_parquet(stages / "03_scores/scores.parquet").reindex(
            index=label.index, columns=label.columns
        )
        out = {}
        for file in sorted(run.glob("portfolio_*.parquet")):
            book = file.stem[len("portfolio_") :]
            if book in ("signal", "long_flat") or re.fullmatch(r"top_\d+", book):
                on = _screen_held(reader, file, told, label, scores)
                if on is not None:
                    out["ls" if book == "signal" else "long"] = on
        return out
    if (
        c.kind == "review"
    ):  # the weights in force: a day holds what its row or the one before holds
        size = _weights(run / "weights.parquet").abs().sum(axis=1)
        return {"": np.maximum(size, size.shift(1).fillna(0.0))}
    if c.kind == "condition":  # targets set at a close, traded at the next open
        w = _weights(run.parent / "03_scores/weights_gated.parquet")
        issued = w.notna().any(axis=1)
        on = w[issued].fillna(0.0).reindex(w.index).ffill().abs().sum(axis=1)
        return {"": np.maximum(on.shift(1).fillna(0.0), on.shift(2).fillna(0.0))}
    return {}


def holdings(v: state.View, desk: basket.Desk) -> Tuple[Dict[str, pd.Series], Set[str]]:
    """How much each book held, a day at a time, by the book's key, and the keys (before ``.long`` or ``.ls``) whose
    screen traded futures. A book whose run saved nothing that says so is not in the first.
    """

    def blob(path: str) -> bytes:
        return desk.blob(v.repo, path)

    reader = desk.reader
    faults = basket.known_faults(blob(basket.FAULTS)) or {}
    held: Dict[str, pd.Series] = {}
    futures: Set[str] = set()
    for head, c in _covers(v, reader).items():
        try:
            told: Dict[str, Any] = {}
            corrected: Dict[str, pd.DataFrame] = {}
            fault = faults.get(c.run)
            if fault:
                mended = basket._mended(reader, c, fault["fixed"])
                if mended is not None:
                    c = mended
                elif c.kind == "screen":
                    corrected = basket.corrected_days(blob, fault["corrected"])
                    if not corrected:
                        continue  # the basket offers none of this run's books
            if c.kind == "screen":
                run = (reader.data / c.path).parent
                told = reader._json(run.parents[1] / "signal_eval.json")
                if told.get("asset_class") == "futures":
                    futures.add(head)
            for side, on in _held_by_run(reader, c, told, corrected).items():
                held[f"{head}.{side}" if side else head] = on
        except (OSError, KeyError, ValueError, TypeError):
            continue
    return held, futures


class Returns:
    """The page's books, read through the basket's desk and kept while the curves are the same."""

    def __init__(self, desk: basket.Desk):
        self.desk = desk
        self._lock = threading.Lock()
        self._kept: Tuple[tuple, List[Book]] = ((), [])

    def books(self, v: state.View) -> List[Book]:
        cards = self.desk.cards(v)
        market = basket.market(self.desk.reader)
        market_open = open_market(self.desk.reader)
        pairs = [(c, i) for c in cards for i in c.items]
        rows = {r.id: r for r in v.rows}
        results = {r: page.result_key(row) for r, row in rows.items()}
        # a new record can change a card's result or name while main and the curves stay
        stamp = (
            v.repo.sha,
            basket._stamp([i for _, i in pairs], market),
            basket._stamp([], market_open),
            tuple((c.card, c.short, results.get(c.card, "")) for c in cards),
        )
        with self._lock:
            if self._kept[0] == stamp:
                return self._kept[1]
        held, futures = holdings(v, self.desk)
        items = []
        for c, i in pairs:
            said = version(i.key)
            items.append(
                Book(
                    key=i.key,
                    card=c.card,
                    name=c.short + (f"（{said}）" if said else ""),
                    group=results.get(c.card) or "none",
                    daily=i.daily.dropna(),
                    private=i.private,
                    note=c.note if i.renewed else "",
                    open_clock=i.clock == "open"
                    and i.key.partition(".")[0] not in futures,
                    weights=held.get(i.key),
                    holdable=i.held,
                )
            )
        base = next((i.daily for _, i in pairs if i.key == OLD_BASE), None)
        if base is None:  # out of the pool it goes by its card's key
            base = next(
                (
                    i.daily
                    for c, i in pairs
                    if getattr(v.covers.get(c.card), "model", "") == OLD_BASE
                ),
                None,
            )
        books = assemble(items, self._yards(v), base, market, market_open)
        with self._lock:
            self._kept = (stamp, books)
        return books

    def _yards(self, v: state.View) -> List[Book]:
        path = basket.BASE[2].split("#")[0]
        out = []
        for key, model, name, column in YARDS:
            try:
                daily = curves.series(
                    lambda p: self.desk.blob(v.repo, p), f"{path}#{column}"
                ).dropna()
            except (OSError, ValueError, KeyError):
                continue  # the page then stands without this yardstick
            out.append(Book(key, "", name, "yard", daily, model=model))
        return out

    # ------------------------------------------------------------------ the three answers
    def page(self, v: state.View, links: page.Links, query: str = "") -> str:
        """``/returns``, or with ``part=…`` the pictures of one card or one book."""
        asked = parse_qs(query)
        part = asked.get("part", [""])[0]
        if part:
            books = self.books(v)
            if part == "card":
                card = asked.get("card", [""])[0]
                mine = [b for b in books if card and b.card == card]
                out = "".join(one_html(b) for b in mine) + all_link(links)
            else:
                key = asked.get("key", [""])[0]
                mine = [b for b in books if b.key == key]
                out = "".join(one_html(b) for b in mine)
            if not mine:
                out = '<p class="shp-none">没有这条策略的每日收益。</p>'
            return basket._true_minus(page.scope(out))
        body = page.scope(overview_html(self.books(v), links))
        stamp = f"读取时间 {v.now:%Y-%m-%d %H:%M:%S}；刷新页面就重新读一遍"
        top = page._top(
            stamp,
            True,
            links.base + "/",
            tabs=False,
            findings=links.base + "/findings",
            basket=links.base + "/basket",
            find=links.base + "/find",
        )
        whole = page._shell(
            "收益分布",
            top + f"<style>{page_look.desk_css()}{CSS}{PAGE_CSS}</style>"
            f'<div class="rh-panes"><div class="rh-pane rh-solo">{body}</div></div>',
            _js(links) + PAGE_JS,
        )
        return basket._true_minus(whole)

    def card_block(self, v: state.View, card: str, links: page.Links) -> str:
        """The folded block on a card's page; '' for a card without a saved daily series. The pictures come when it is
        opened.
        """
        if not any(c.card == card and c.items for c in self.desk.cards(v)):
            return ""
        return page.scope(
            f"<style>{page_look.desk_css()}{CSS}</style>"
            f'<section class="shp-blk" data-shp-card="{esc(card)}"><details><summary>收益分布'
            "<span>每天赚亏多少、大跌的日子、像不像运气</span></summary>"
            '<div data-shp-body><p class="shp-none">打开这一栏时才算。</p></div></details></section>'
        ) + (f"<script>{_js(links)}{CARD_JS}</script>")


# ----------------------------------------------------------------------------- small words
pct = rs.percent  # a loss too small to show is 0.0%, not -0.0%


def two(x: Optional[float]) -> str:
    if x is None or not math.isfinite(x):
        return "—"
    said = f"{x:.2f}"
    return "0.00" if said == "-0.00" else said


def _month(day: pd.Timestamp) -> str:
    return f"{day:%Y-%m}"


def _look_only(b: Book) -> bool:
    """A passed card's curve that cannot be held as it stands: it stands under 通过 with its card, and is not counted."""
    return b.group == "pass" and not b.holdable


def _tag(b: Book) -> str:
    """What stands behind a name: its card or model id, that it can only be compared, that it may only be seen here."""
    said = b.card or b.model or b.key
    out = f"<small>{esc(said)}</small>"
    if _look_only(b):
        out += f"<small>{LOOK_ONLY}</small>"
    if b.private:
        out += f'<small class="shp-private">{esc(basket.PRIVATE)}</small>'
    return out


def all_link(links: page.Links) -> str:
    return (
        f'<p class="shp-all"><a href="{esc(links.base)}/returns">看所有策略放在一起的收益分布</a></p>'
    )


def table_says(books: Sequence[Book]) -> str:
    mine = [b for b in books if not b.yard and b.key != OLD_BASE and b.beside]
    with_corr = [b for b in mine if b.beside.corr is not None]
    if not with_corr:
        return "说明什么：还没有可以和旧底仓比的策略。"
    higher = sum(
        b.beside.sharpe is not None
        and b.beside.base_sharpe is not None
        and b.beside.sharpe > b.beside.base_sharpe
        for b in mine
    )
    least = min(with_corr, key=lambda b: b.beside.corr)
    how = "走得最相反" if least.beside.corr < 0 else "走得最不像"
    return (
        f"说明什么：{len(mine)} 条里有 {higher} 条在自己那段日子的夏普比旧底仓高；"
        f"跟旧底仓{how}的是 {least.name}（相关性 {two(least.beside.corr)}）。"
    )


def small_says(books: Sequence[Book]) -> str:
    mine = [b for b in books if not b.yard and b.shape]
    if not mine:
        return "说明什么：还没有可以画的策略。"
    fat = sum(rs.many_big_losses(b.shape.daily) for b in mine)
    said = "大跌比钟形曲线说的多，是常态，不是例外。" if 2 * fat > len(mine) else "多数策略的大跌并没有比钟形曲线多出很多。"
    return f"说明什么：{len(mine)} 条里有 {fat} 条，一天跌超 2% 的日子是钟形曲线说的两倍以上。{said}"


# ----------------------------------------------------------------------------- the figures
def _layout(**more: Any) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "height": 300,
        "margin": {"l": 44, "r": 10, "t": 10, "b": 42},
        "showlegend": False,
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "bargap": 0,
        "hovermode": "closest",
    }
    out.update(more)
    return out


def _axis(title: str = "", **more: Any) -> Dict[str, Any]:
    out: Dict[str, Any] = {"fixedrange": True, "zeroline": False, "automargin": True}
    if title:
        out["title"] = {"text": title, "standoff": 8}
    out.update(more)
    return out


def _num(x: float) -> float:
    return round(float(x), 6)


def _between(bar: rs.Bar) -> str:
    if bar.low is None:
        return f"低于 {pct(bar.high, 2)}"
    if bar.high is None:
        return f"高于 {pct(bar.low, 2)}"
    return f"{pct(bar.low, 2)} 到 {pct(bar.high, 2)}"


def _bar_fig(
    bars: Sequence[rs.Bar], step: float, unit: str, axis: str, ends: Tuple[str, str]
) -> Dict[str, Any]:
    """Bars of real counts, the bell curve's line over them, and the open bars named with their counts."""
    counted = "个月" if unit == "月" else unit
    centre = []
    for b in bars:
        if b.low is None:
            centre.append(100 * (b.high - step / 2))
        elif b.high is None:
            centre.append(100 * (b.low + step / 2))
        else:
            centre.append(100 * (b.low + b.high) / 2)
    x = [_num(c) for c in centre]
    room = (
        150 * step
    )  # left of the first bar, so that its tick stays clear of the 0 of the other axis
    notes = []
    for i, label, anchor in ((0, ends[0], "left"), (-1, ends[1], "right")):
        if label and bars[i].open:
            edge = x[i] - 50 * step if anchor == "left" else x[i] + 50 * step
            notes.append(
                {
                    "x": _num(edge),
                    "y": 0.3,
                    "yref": "paper",
                    "xanchor": anchor,
                    "align": anchor,
                    "showarrow": False,
                    "text": f"{label}<br>{bars[i].count} {counted}",
                }
            )
    return {
        "data": [
            {
                "type": "bar",
                "x": x,
                "y": [b.count for b in bars],
                "width": _num(100 * step * 0.86),
                "marker": {"color": BLUE},
                "customdata": [_between(b) for b in bars],
                "hovertemplate": "%{customdata}<br>真实 %{y} "
                + counted
                + "<extra></extra>",
            },
            {
                "type": "scatter",
                "mode": "lines",
                "x": x,
                "y": [_num(b.bell) for b in bars],
                "line": {"color": ORANGE, "width": 2},
                "hovertemplate": "钟形曲线 %{y:.1f} " + counted + "<extra></extra>",
            },
        ],
        "layout": _layout(
            xaxis=_axis(
                axis,
                range=[_num(x[0] - 50 * step - room), _num(x[-1] + 50 * step)],
                ticksuffix="%",
            ),
            yaxis=_axis(unit + "数", rangemode="tozero"),
            annotations=notes,
        ),
    }


def days_fig(shape: rs.Shape) -> Dict[str, Any]:
    return _bar_fig(shape.daily.bars, rs.DAY_STEP, "天", "一天赚或亏", ("亏超 4%", "赚超 4%"))


def tail_fig(shape: rs.Shape) -> Dict[str, Any]:
    return _bar_fig(rs.tail_bars(shape.daily), rs.DAY_STEP, "天", "一天亏多少", ("亏超 4%", ""))


def month_fig(shape: rs.Shape) -> Dict[str, Any]:
    fig = _bar_fig(
        shape.months.bars, rs.MONTH_STEP, "月", "一个月赚或亏", ("亏超 10%", "赚超 10%")
    )
    fig["layout"]["height"] = 240
    return fig


def average_fig(a: rs.Average) -> Dict[str, Any]:
    """Two bell curves of the average a year: round zero (luck alone) and round the average found."""
    se, got = 100 * a.se, 100 * a.yearly
    lo, hi = min(-4 * se, got - 4 * se), max(4 * se, got + 4 * se)

    def curve(mid: float, left: float, right: float, n: int) -> Tuple[list, list]:
        xs = [left + (right - left) * i / n for i in range(n + 1)]
        return [_num(x) for x in xs], [
            _num(math.exp(-0.5 * ((x - mid) / se) ** 2)) for x in xs
        ]

    def trace(
        mid: float, left: float, right: float, fill: str, line: str, width: float
    ) -> Dict[str, Any]:
        x, y = curve(mid, left, right, 200)
        return {
            "type": "scatter",
            "mode": "lines",
            "x": x,
            "y": y,
            "fill": "tozeroy",
            "fillcolor": fill,
            "line": {"color": line, "width": width},
            "hoverinfo": "skip",
        }

    reds = [100 * r for r in rs.red_lines(a)]
    line = lambda x, top, colour, dash: {  # noqa: E731
        "type": "line",
        "x0": _num(x),
        "x1": _num(x),
        "y0": 0,
        "y1": top,
        "line": {"color": colour, "width": 2, "dash": dash},
    }
    notes = []
    for r in reds:
        # with two red lines each word stands outside them, else left of its one line
        outward = "left" if r > 0 and len(reds) > 1 else "right"
        notes.append(
            {
                "x": _num(r),
                "y": 1.31,
                "xanchor": outward,
                "yanchor": "bottom",
                "align": outward,
                "showarrow": False,
                "text": f"红线 {pct(r / 100)}<br>10% 显著性",
            }
        )
    # the average's words stand away from the nearer red line
    right = min([r - got for r in reds if r > got], default=math.inf)
    left = min([got - r for r in reds if r <= got], default=math.inf)
    side = "left" if right >= left else "right"
    notes.append(
        {
            "x": _num(got),
            "y": 1.03,
            "xanchor": side,
            "yanchor": "bottom",
            "align": side,
            "showarrow": False,
            "text": f"算出来每年 {pct(a.yearly)}<br>t 值 {a.t:.2f}",
        }
    )
    return {
        "data": [
            trace(0.0, lo, hi, "rgba(138,148,166,.16)", GREY, 2),
            trace(got, lo, hi, "rgba(0,0,0,0)", BLUE, 2),
            trace(got, 100 * a.low, 100 * a.high, "rgba(37,125,224,.20)", BLUE, 0),
        ],
        "layout": _layout(
            height=320,
            margin={"l": 8, "r": 8, "t": 10, "b": 42},
            xaxis=_axis(
                "平均每年比现金多赚",
                range=[_num(lo), _num(hi)],
                ticksuffix="%",
            ),
            yaxis=_axis(range=[0, 1.62], visible=False),
            shapes=[line(r, 1.3, RED, "solid") for r in reds]
            + [line(got, 1.0, BLUE, "dash")],
            annotations=notes,
        ),
    }


def _plot(fig: Dict[str, Any], label: str) -> str:
    said = json.dumps(fig, ensure_ascii=False, separators=(",", ":"))
    return (
        f'<div class="shp-plot" role="img" aria-label="{esc(label)}" '
        f'style="height:{fig["layout"]["height"]}px" data-shp-fig="{esc(said)}"></div>'
    )


def _how(text: str) -> str:
    """One plain sentence of how to look; the rest of it folded."""
    first, stop, rest = text.partition("。")
    out = f'<p class="shp-how">{esc(first + stop)}</p>'
    if rest:
        out += f'<details class="shp-more"><summary>细说</summary><p class="shp-how">{esc(rest)}</p></details>'
    return out


def _figure(title: str, fig: str, how: str, says: str, key: str = "") -> str:
    return (
        f'<figure class="shp-fig"><h4>{esc(title)}</h4>{key}{fig}'
        f'{_how(how)}<p class="shp-says">{esc(says)}</p></figure>'
    )


def _keys(*keys: Tuple[str, str]) -> str:
    """The legend above a picture: (kind of mark, words)."""
    return (
        '<p class="shp-key">'
        + "".join(
            f'<span><i class="shp-{k}"></i>{esc(said)}</span>' for k, said in keys
        )
        + "</p>"
    )


# ----------------------------------------------------------------------------- one strategy
def facts_html(b: Book) -> str:
    """夏普 and the correlations, on the days the strategy and the old base book both have."""
    p = b.beside
    if p is None:
        return '<p class="shp-none">读不到旧底仓，夏普和相关性算不了。</p>'
    cells = (
        ("夏普", two(p.sharpe)),
        ("旧底仓在同一段日子的夏普", two(p.base_sharpe)),
        ("跟旧底仓的相关性", two(p.corr)),
        ("跟 S&P 500 的相关性", two(b.spx)),
    )
    return (
        '<dl class="shp-facts">'
        + "".join(f"<div><dt>{esc(k)}</dt><dd>{v}</dd></div>" for k, v in cells)
        + "</dl>"
        + f'<p class="shp-small">这四个数用 {p.first:%Y-%m-%d} 到 {p.last:%Y-%m-%d} 的日子；相关性按月算（{p.months} 个月）。</p>'
    )


def one_html(b: Book) -> str:
    """Everything about one strategy: its numbers and the pictures."""
    head = f'<article class="shp-one"><h3>{esc(b.name)}{_tag(b)}</h3>'
    if b.note:
        head += f'<p class="shp-warn">{esc(b.note)}</p>'
    s = b.shape
    if s is None:
        return head + f'<p class="shp-none">{esc(b.problem)}</p></article>'
    a = s.average
    what = "空仓" if s.by_weights else "收益为零"
    aside = f"，其中{what} {s.aside} 天" if s.aside else ""
    out = head + facts_html(b)
    out += (
        f"<p>{s.first:%Y-%m-%d} 到 {s.last:%Y-%m-%d}，{s.days} 天{aside}。"
        f"下面的图和平均收益都按一年波动 10% 折算。</p><p>{esc(rs.t_sentence(a))}</p>"
    )
    if not b.yard and not s.by_weights:
        out += f'<p class="shp-small">{esc(NO_POSITIONS)}</p>'
    said = rs.disagreement(a)
    if said:
        out += f'<p class="shp-warn">{esc(said)}</p>'
    if s.market is not None:
        out += f"<p>{esc(rs.market_says(s))}</p>"
    if b.open_clock:
        out += f'<p class="shp-small">{esc(OPEN_DAYS)}</p>'
    bars = (("bar", "真实的天数"), ("bell", "钟形曲线该有的"))
    two_ = s.daily.tails[0]
    bell = "不到 1 天" if two_.bell < 0.5 else f"{two_.bell:.0f} 天"
    out += '<div class="shp-figs">'
    out += _figure(
        "每天赚亏多少",
        _plot(days_fig(s), f"{b.name} 每天赚亏的分布"),
        rs.days_how(s),
        rs.days_says(s),
        _keys(*bars),
    )
    out += _figure(
        f"只看大跌的日子：一天跌超 2% 的有 {two_.count} 天，钟形曲线说该有 {bell}",
        _plot(tail_fig(s), f"{b.name} 大跌的日子"),
        rs.tail_how(),
        rs.tail_says(s.daily),
        _keys(*bars),
    )
    out += _figure(
        f"平均每年多赚多少，像不像运气：{rs.average_title(a)}",
        _plot(average_fig(a), f"{b.name} 平均收益和红线"),
        rs.average_how(),
        rs.average_says(a),
        _keys(
            ("luck", "光靠运气会落在哪里"),
            ("found", "真正的平均大概在哪里"),
            ("range", f"九成的范围 {pct(a.low)} 到 {pct(a.high)}"),
            ("red", "红线"),
        ),
    )
    out += _figure(
        "按月加起来再看：更接近钟形曲线吗",
        _plot(month_fig(s), f"{b.name} 每个月赚亏的分布") if s.months else "",
        rs.months_how(s) if s.months else "怎么看：完整的月份太少。",
        rs.months_says(s),
        _keys(("bar", "真实的月数"), ("bell", "钟形曲线该有的")) if s.months else "",
    )
    return out + "</div></article>"


# ----------------------------------------------------------------------------- all strategies
def _ranked(books: Sequence[Book]) -> List[Book]:
    return sorted(
        (b for b in books if b.shape), key=lambda b: b.shape.average.t, reverse=True
    )


def ranking_html(books: Sequence[Book]) -> str:
    """One row a strategy on one t axis: its dot, plus and minus 1.645, and the one red line."""
    rows = _ranked(books)
    if not rows:
        return '<p class="shp-none">还没有可以画的策略。</p>'
    ts = [b.shape.average.t for b in rows]
    lo = min(-2, math.floor(min(ts) - rs.Z))
    hi = max(3, math.ceil(max(ts) + rs.Z))

    def at(t: float) -> str:
        return f"{100 * (t - lo) / (hi - lo):.2f}%"

    ticks = "".join(
        f'<i class="{"shp-odd" if k % 2 else "shp-even"}" style="left:{at(k)}">{k}</i>'
        for k in range(lo + 1, hi)
    )
    grid = (
        f'<i class="shp-zero" style="left:{at(0)}"></i>'
        f'<i class="shp-redline" style="left:{at(rs.Z)}"></i>'
    )
    out = (
        '<div class="shp-rank"><div class="shp-rhead"><span></span><span class="shp-axis">'
        f'<b style="left:{at(rs.Z)}">红线 {rs.Z}</b>{ticks}</span><span>t</span></div>'
    )
    for b in rows:
        t = b.shape.average.t
        kind = " shp-yard" if b.yard else ""
        yard = "<em>参照</em>" if b.yard else ""
        passed = (
            f'<em class="shp-pass">{esc(words.RESULT["pass"])}</em>'
            if b.group == "pass" and b.holdable
            else ""
        )
        private = "<em>只在本机看</em>" if b.private else ""
        out += (
            f'<button type="button" class="shp-row{kind}" data-shp-open="{esc(b.key)}" '
            f'aria-label="{esc(b.name)}，t {t:.2f}，打开它的大图">'
            f'<span class="shp-name">{esc(b.name)}{yard}{passed}{private}</span><span class="shp-track">{grid}'
            f'<i class="shp-ci" style="left:{at(t - rs.Z)};width:{100 * 2 * rs.Z / (hi - lo):.2f}%"></i>'
            f'<i class="shp-dot" style="left:{at(t)}"></i></span><span class="shp-t">{t:.2f}</span></button>'
        )
    return out + "</div>"


@dataclass
class Scatter:
    """The second overview picture: the books that have the whole of one stretch of days, and those left out."""

    window: Tuple[pd.Timestamp, pd.Timestamp]
    base: float  # the old base book's Sharpe ratio on the window
    dots: List[Tuple[Book, float, float]]  # book, correlation, Sharpe
    out: List[Book]

    @property
    def strategies(self) -> List[Tuple[Book, float, float]]:
        return [d for d in self.dots if not d[0].yard and d[0].key != OLD_BASE]


def scatter(books: Sequence[Book]) -> Optional[Scatter]:
    """All dots on the same days (:func:`return_shape.common_window`, ending with the old base book)."""
    base = next((b for b in books if b.key == OLD_BASE), None)
    if base is None or base.daily.empty:
        return None
    first, last = base.span
    mine = [b for b in books if not b.yard and b.key != OLD_BASE and len(b.daily)]
    window = rs.common_window([b.span for b in mine], first, last)
    if window is None:
        return None
    days = base.daily.loc[window[0] : window[1]]
    base_sharpe = rs.sharpe(days)
    if base_sharpe is None:
        return None
    dots, out = [], []
    for b in books:
        if not len(b.daily) or not rs.covers(b.span, window):
            out.append(b)
            continue
        cut = b.daily.loc[window[0] : window[1]]
        corr, own = rs.month_correlation(cut, days)[0], rs.sharpe(cut)
        if corr is None or own is None:
            out.append(b)
        else:
            dots.append((b, corr, own))
    return Scatter(window, base_sharpe, dots, out)


def scatter_how(s: Scatter) -> str:
    return (
        "怎么看：点在虚线上面，往旧底仓里加一点点这条策略，合起来的夏普会变高；在线下面不会。"
        "一个点一条策略。横轴是它跟旧底仓按月算的相关性，纵轴是夏普。虚线是 夏普 = 相关性 × 旧底仓的夏普"
        f"（这段日子旧底仓是 {two(s.base)}）。"
        "夏普按天算、相关性按月算，所以这条线是很接近的判断，不是分毫不差。"
        f"所有点用同一段日子：{s.window[0]:%Y-%m-%d} 到 {s.window[1]:%Y-%m-%d}（能放进最多策略、又尽量长的一段），"
        "所以和下面表里按各自日子算的数会差一点。"
    )


def scatter_says(s: Scatter) -> str:
    mine = s.strategies
    if not mine:
        return "说明什么：这段日子里还没有策略可以画。"
    error = rs.sharpe_error(*s.window)
    above = [d for d in mine if rs.above_line(d[2], d[1], s.base) > 0]
    near = sum(abs(rs.above_line(d[2], d[1], s.base)) < error for d in mine)
    return (
        f"说明什么：画出来的 {len(mine)} 条策略里，{len(above)} 条在线上面。过去算出来的夏普大约有正负 {error:.2f} 的误差"
        f"（1 ÷ √年数），其中 {near} 条离线还不到一个误差，分不出在上还是在下。"
    )


def left_out(s: Scatter) -> str:
    if not s.out:
        return ""
    names = "、".join(
        f"{b.name}（{_month(b.span[0])} 到 {_month(b.span[1])}）"
        for b in s.out
        if len(b.daily)
    )
    return f"没画进图里的（这段日子它们的数据不全，表里还在）：{names}。"


def free_side(x: float, y: float, dots: Sequence[Tuple[Book, float, float]]) -> str:
    """Where to write a yardstick's name at (x, y): the side with the fewest dots under the words, above first. The
    boxes are about a name's size on a phone, in correlation across and Sharpe ratio up.
    """
    boxes = [  # position, dx from and to, dy from and to
        ("top center", -0.13, 0.13, 0.01, 0.09),
        ("bottom center", -0.13, 0.13, -0.09, -0.01),
        ("middle right", 0.02, 0.26, -0.04, 0.04),
        ("middle left", -0.26, -0.02, -0.04, 0.04),
    ]
    if x > 0.75:  # near the right edge the words would leave the picture
        boxes = [
            ("top left", -0.26, 0.0, 0.01, 0.09),
            ("bottom left", -0.26, 0.0, -0.09, -0.01),
            boxes[3],
        ]

    def under(box: tuple) -> int:
        _, x0, x1, y0, y1 = box
        return sum(x0 <= d[1] - x <= x1 and y0 <= d[2] - y <= y1 for d in dots)

    return min(boxes, key=under)[0]


def scatter_fig(s: Scatter) -> Dict[str, Any]:
    def points(dots: list, **look: Any) -> Dict[str, Any]:
        return {
            "type": "scatter",
            "x": [_num(d[1]) for d in dots],
            "y": [_num(d[2]) for d in dots],
            "customdata": [d[0].key for d in dots],
            "text": [d[0].name + ("（只在本机看）" if d[0].private else "") for d in dots],
            "hovertemplate": "%{text}<br>相关性 %{x:.2f}，夏普 %{y:.2f}<extra></extra>",
            **look,
        }

    yards = [d for d in s.dots if d[0].yard or d[0].key == OLD_BASE]
    xs = [d[1] for d in s.dots] or [0.0]
    lo, hi = min(min(xs), 0.0) - 0.08, max(max(xs), 1.0) + 0.06
    labels = points(
        yards,
        mode="markers+text",
        marker={"color": GREY, "size": 12, "symbol": "diamond"},
        textposition=[free_side(d[1], d[2], s.strategies) for d in yards],
    )
    labels["text"] = [
        "旧底仓" if d[0].key == OLD_BASE else d[0].name.split("（")[0] for d in yards
    ]
    return {
        "data": [
            {
                "type": "scatter",
                "mode": "lines",
                "x": [_num(lo), _num(hi)],
                "y": [_num(lo * s.base), _num(hi * s.base)],
                "line": {"color": GREY, "width": 2, "dash": "dash"},
                "hoverinfo": "skip",
            },
            points(
                s.strategies,
                mode="markers",
                marker={
                    "color": BLUE,
                    "size": 10,
                    "line": {"color": "#fff", "width": 1},
                },
            ),
            labels,
        ],
        "layout": _layout(
            height=440,
            margin={"l": 46, "r": 12, "t": 12, "b": 46},
            xaxis=_axis("跟旧底仓的相关性", range=[_num(lo), _num(hi)]),
            yaxis=_axis("夏普", zeroline=True),
        ),
    }


HEADS = (
    "策略",
    "夏普",
    "旧底仓同期夏普",
    "跟旧底仓相关性",
    "跟 S&P 500 相关性",
    "天数",
    "平均每年多赚",
    "t",
    "扣掉 S&P 500 后的 t",
    "红线",
    "跌超 2% 的天数（钟形曲线）",
    "最差一天",
    "偏度",
)


def _cells(b: Book) -> List[Tuple[str, Optional[float]]]:
    """A row's cells after the name: what is shown, and the number it sorts by."""
    p, s = b.beside, b.shape
    out: List[Tuple[str, Optional[float]]] = [
        (two(x), x)
        for x in (
            (p.sharpe, p.base_sharpe, p.corr, b.spx) if p else (None, None, None, None)
        )
    ]
    if s is None:
        return out + [(esc(b.problem), None)] + [("—", None)] * 7
    a, tail = s.average, s.daily.tails[0]
    after = s.market
    what = "空仓" if s.by_weights else "收益为零"
    aside = f"<small>{what} {s.aside}</small>" if s.aside else ""
    return out + [
        (f"{s.days}{aside}", s.days),
        (pct(a.yearly), a.yearly),
        (two(a.t), a.t),
        (two(after.t) if after else "—", after.t if after else None),
        (SIDE_ZH[a.side], float(a.side)),
        (f"{tail.count}<small>（{tail.bell:.0f}）</small>", float(tail.count)),
        (pct(s.daily.worst), s.daily.worst),
        (two(s.daily.skew), s.daily.skew),
    ]


def table_html(books: Sequence[Book]) -> str:
    head = "".join(
        f'<th scope="col"><button type="button" data-shp-col="{n}">{esc(h)}</button></th>'
        for n, h in enumerate(HEADS)
    )
    picks = "".join(
        f'<option value="{n}">{esc(h)}</option>' for n, h in enumerate(HEADS) if n
    )
    out = (
        '<p class="shp-sort"><label>按哪一列排'
        f'<select data-shp-sort><option value="">原来的顺序</option>{picks}</select></label>'
        '<button type="button" data-shp-way>从大到小</button></p>'
        f'<div class="shp-scroll"><table class="shp-table"><thead><tr>{head}</tr></thead>'
    )
    for group, said in GROUPS:
        mine = [b for b in books if b.group == group]
        if not mine:
            continue
        only = sum(_look_only(b) for b in mine)
        many = f"{len(mine) - only}" + (f"，另有 {only} 条{LOOK_ONLY}" if only else "")
        out += f'<tbody><tr class="shp-group"><th colspan="{len(HEADS)}">{esc(said)}（{many}）</th></tr>'
        for n, b in enumerate(mine):
            cells = "".join(
                f'<td data-h="{esc(h)}" data-v="{"" if v is None else _num(v)}">{shown}</td>'
                for h, (shown, v) in zip(HEADS[1:], _cells(b))
            )
            out += (
                f'<tr data-n="{n}"><td><button type="button" class="shp-link" data-shp-open="{esc(b.key)}">'
                f"{esc(b.name)}</button>{_tag(b)}</td>{cells}</tr>"
            )
        out += "</tbody>"
    return out + "</table></div>"


def small_svg(shape: rs.Shape) -> str:
    """The days of one strategy as a picture a thumb wide: its bars and the bell curve."""
    bars = shape.daily.bars
    top = max(max(b.count, b.bell) for b in bars) or 1
    w, h = 170.0, 52.0
    step = w / len(bars)
    rects = "".join(
        f'<rect x="{i * step:.2f}" y="{h - h * b.count / top:.2f}" width="{step * 0.82:.2f}" '
        f'height="{h * b.count / top:.2f}" fill="{BLUE}"/>'
        for i, b in enumerate(bars)
        if b.count
    )
    line = " ".join(
        f"{(i + 0.41) * step:.2f},{h - h * b.bell / top:.2f}"
        for i, b in enumerate(bars)
    )
    return (
        f'<svg viewBox="0 0 {w:.0f} {h + 1:.0f}" preserveAspectRatio="none" aria-hidden="true">{rects}'
        f'<polyline points="{line}" fill="none" stroke="{ORANGE}" stroke-width="2" '
        'vector-effect="non-scaling-stroke"/></svg>'
    )


def small_html(books: Sequence[Book]) -> str:
    out = ""
    for group, said in GROUPS:
        mine = [b for b in books if b.group == group and b.shape]
        if not mine:
            continue
        out += f'<h3>{esc(said)}</h3><div class="shp-grid">'
        for b in mine:
            a = b.shape.average
            only = f"<em>{LOOK_ONLY}</em>" if _look_only(b) else ""
            private = "<em>只在本机看</em>" if b.private else ""
            out += (
                f'<button type="button" class="shp-mini" data-shp-open="{esc(b.key)}">'
                f'<span class="shp-name">{esc(b.name)}{only}{private}</span>{small_svg(b.shape)}'
                f"<span>t {two(a.t)}，{SIDE_ZH[a.side]}</span></button>"
            )
        out += "</div>"
    return out


#: how to read the small pictures and the table: one plain sentence, the rest folded
SMALL_HOW = "怎么看：柱子是真实的天数，橙色线是钟形曲线，只比形状。" "最两头的柱子是开口的（超过 4%）。每张图的高矮各自定。点一张看大图。"
TABLE_HOW = (
    "怎么看：名字后面四列是夏普和相关性，再往后看它自己。"
    "前四列只用这条策略和旧底仓都有数据的日子；后面几列用它自己的全部日子。偏度是负的，说明亏的一边拖得更长。"
    "扣 S&P 500 时，用和这条策略同样记账时间的 S&P 500。"
    f"“红线”一列说 t 落在哪里：{SIDE_ZH[1]}、{SIDE_ZH[0]}、{SIDE_ZH[-1]}。点名字打开大图。"
)
#: the sections, in the order of the page: the pictures come before the long table
SECTIONS = (
    ("shp-line", "红线图"),
    ("shp-sharpe", "夏普图"),
    ("shp-pics", "分布小图"),
    ("shp-numbers", "表"),
)


def overview_html(books: Sequence[Book], links: page.Links) -> str:
    mine = [b for b in books if not b.yard and b.shape]
    right = sum(b.shape.average.side > 0 for b in mine)
    left = sum(b.shape.average.side < 0 for b in mine)
    private = any(b.private for b in books)
    jumps = "".join(f'<a href="#{at}">{esc(said)}</a>' for at, said in SECTIONS)
    out = (
        '<div class="shp-page"><header class="shp-sheet shp-head"><h1>收益分布</h1>'
        '<p class="shp-first">先看第一张图：圆点在红线右边的，平均收益不太像光靠运气（这时横杠也不碰零）。'
        "点任何一条，打开它的大图。</p>"
        f"<p><b>{esc(rs.luck_sentence(len(mine), right))}</b></p>"
        f"<p>{esc(rs.NOT_A_PASS)}</p><p>{esc(rs.T_NOTE)}</p>"
        f"<p>{esc(rs.SIZE_NOTE + BASKET_NOTE)}</p>"
        + ('<p class="shp-warn">带“只在本机看”的几条用了交易所授权的数据，不要外传。</p>' if private else "")
        + (f'<nav class="shp-jump">{jumps}</nav>' if books else "")
        + "</header>"
    )
    if not books:
        return out + '<p class="shp-sheet">还读不到任何每日收益。</p></div>'
    out += (
        '<section class="shp-sheet" id="shp-line"><h2>所有策略对一条红线</h2>'
        + ranking_html(books)
        + _how(rs.ranking_how())
        + f'<p class="shp-says">{esc(rs.ranking_says(len(mine), right, left))}</p></section>'
    )
    s = scatter(books)
    out += '<section class="shp-sheet" id="shp-sharpe"><h2>夏普，和跟旧底仓的相关性</h2>'
    if s is None:
        out += '<p class="shp-none">读不到旧底仓，这张图画不了。</p></section>'
    else:
        out += (
            _keys(
                ("dot", "策略"),
                ("yardmark", "参照"),
                ("dash", "夏普 = 相关性 × 旧底仓的夏普"),
            )
            + _plot(scatter_fig(s), "每条策略的夏普和跟旧底仓的相关性")
            + _how(scatter_how(s))
            + f'<p class="shp-says">{esc(scatter_says(s))}</p>'
            + (f'<p class="shp-small">{esc(left_out(s))}</p>' if s.out else "")
            + "</section>"
        )
    out += (
        '<section class="shp-sheet" id="shp-pics"><h2>小图：每天赚亏多少</h2>'
        + _how(SMALL_HOW)
        + f'<p class="shp-says">{esc(small_says(books))}</p>'
        + small_html(books)
        + "</section>"
        + '<section class="shp-sheet" id="shp-numbers"><details class="shp-fold" data-shp-fold open>'
        + "<summary><h2>每条策略的数</h2></summary>"
        + table_html(books)
        + _how(TABLE_HOW)
        + f'<p class="shp-says">{esc(table_says(books))}</p></details></section>'
    )
    return out + (
        '<dialog class="shp-dialog" data-shp-dialog aria-label="一条策略的收益分布">'
        '<form method="dialog"><button class="shp-close">关闭</button></form>'
        "<div data-shp-body></div></dialog></div>"
    )


# ----------------------------------------------------------------------------- script and style
def _js(links: page.Links) -> str:
    """Load the chart library once and draw every figure under a node."""
    lib = json.dumps(links.base + basket.PLOTLY_URL)
    return (
        "window.rhShp = window.rhShp || (function () {\n"
        f"  var base = {json.dumps(links.base)}, lib = {lib}, waiting = null;"
        + """
  function library(then) {
    if (window.Plotly) return then();
    if (!waiting) {
      waiting = [];
      var s = document.createElement('script'); s.src = lib;
      s.onload = function () { var w = waiting; waiting = null; w.forEach(function (f) { f(); }); };
      s.onerror = function () { waiting = null; };
      document.head.appendChild(s);
    }
    waiting.push(then);
  }
  function draw(node, then) {
    library(function () {
      var look = getComputedStyle(node), ink = look.getPropertyValue('--desk-ink').trim() || '#18202c';
      var grid = look.getPropertyValue('--desk-well').trim() || '#c4d0de';
      node.querySelectorAll('[data-shp-fig]').forEach(function (at) {
        if (at.getAttribute('data-drawn')) return;
        at.setAttribute('data-drawn', '1');
        var fig = JSON.parse(at.getAttribute('data-shp-fig')), layout = fig.layout;
        layout.font = {family: "-apple-system,'PingFang SC','Hiragino Sans GB',sans-serif", size: 13, color: ink};
        ['xaxis', 'yaxis'].forEach(function (k) {
          if (!layout[k]) return;
          layout[k].gridcolor = grid; layout[k].linecolor = grid; layout[k].zerolinecolor = grid;
          if (k === 'xaxis') layout[k].showgrid = false;
        });
        var sheet = look.getPropertyValue('--desk-sheet').trim() || '#ffffff';
        (layout.annotations || []).forEach(function (n) { n.bgcolor = sheet; });
        Plotly.newPlot(at, fig.data, layout, {responsive: true, displayModeBar: false, displaylogo: false});
        if (then) then(at);
      });
    });
  }
  function fill(body, query) {
    body.innerHTML = '<p class="rh-shp-none">正在算…</p>';
    return fetch(base + '/returns?' + query).then(function (r) { if (!r.ok) throw new Error(r.status); return r.text(); })
      .then(function (text) { body.innerHTML = text; draw(body); return true; })
      .catch(function () {
        body.innerHTML = '<p class="rh-shp-none">没算出来：关上再打开，试一次。</p>';
        return false;
      });
  }
  return {draw: draw, fill: fill};
})();
"""
    )


#: the card's page: the pictures are asked for when the block is first opened
CARD_JS = """
document.querySelectorAll('[data-shp-card]').forEach(function (blk) {
  var fold = blk.querySelector('details'), body = blk.querySelector('[data-shp-body]'), asked = false;
  fold.addEventListener('toggle', function () {
    if (!fold.open || asked) return;
    asked = true;
    window.rhShp.fill(body, 'part=card&card=' + encodeURIComponent(blk.getAttribute('data-shp-card')))
      .then(function (ok) { asked = ok; });
  });
  if (location.hash === '#shp') { fold.open = true; blk.scrollIntoView(); }
});
"""

#: /returns: a click opens one strategy's pictures, the table sorts
PAGE_JS = """
(function () {
  var root = document.getElementById('rh'), dialog = root.querySelector('[data-shp-dialog]');
  if (!dialog) return;
  var body = dialog.querySelector('[data-shp-body]');
  function open(key) {
    if (!dialog.open) dialog.showModal();
    dialog.scrollTop = 0;
    window.rhShp.fill(body, 'part=book&key=' + encodeURIComponent(key));
  }
  root.addEventListener('click', function (e) {
    var at = e.target.closest('[data-shp-open]');
    if (at) open(at.getAttribute('data-shp-open'));
    else if (e.target === dialog) dialog.close();
  });
  window.rhShp.draw(root.querySelector('.rh-shp-page'), function (plot) {
    plot.on('plotly_click', function (e) {
      var key = e.points && e.points[0] && e.points[0].customdata;
      if (key) open(key);
    });
  });
  var table = root.querySelector('.rh-shp-table'), pick = root.querySelector('[data-shp-sort]');
  var last = null, down = true, way = root.querySelector('[data-shp-way]');
  function turned() { way.textContent = down ? '从大到小' : '从小到大'; }
  function sort(col) {
    table.querySelectorAll('tbody').forEach(function (part) {
      var rows = Array.prototype.slice.call(part.querySelectorAll('tr[data-n]'));
      rows.sort(function (a, b) {
        if (col === null) return a.getAttribute('data-n') - b.getAttribute('data-n');
        if (col === 0) return (down ? 1 : -1) * a.cells[0].textContent.localeCompare(b.cells[0].textContent, 'zh');
        var x = a.cells[col].getAttribute('data-v'), y = b.cells[col].getAttribute('data-v');
        if (x === '' || y === '') return (x === '') - (y === '');
        return down ? y - x : x - y;
      });
      rows.forEach(function (r) { part.appendChild(r); });
    });
    table.querySelectorAll('thead th').forEach(function (th, n) {
      if (n === col) th.setAttribute('aria-sort', down ? 'descending' : 'ascending');
      else th.removeAttribute('aria-sort');
    });
    turned();
  }
  if (table) {
    table.querySelector('thead').addEventListener('click', function (e) {
      var at = e.target.closest('[data-shp-col]');
      if (!at) return;
      var col = +at.getAttribute('data-shp-col');
      down = col === last ? !down : true; last = col; pick.value = col ? col : '';
      sort(col);
    });
    pick.addEventListener('change', function () {
      last = pick.value === '' ? null : +pick.value; down = true; sort(last);
    });
    way.addEventListener('click', function () {
      down = !down;
      if (last !== null) sort(last);
      else turned();
    });
  }
  var fold = root.querySelector('[data-shp-fold]');
  if (fold && window.matchMedia('(max-width: 760px)').matches && location.hash !== '#shp-numbers') fold.open = false;
  root.querySelectorAll('a[href="#shp-numbers"]').forEach(function (a) {
    a.addEventListener('click', function () { if (fold) fold.open = true; });
  });
  var asked = new URLSearchParams(location.search).get('open');
  if (asked) open(asked);
})();
"""

#: the block and the pictures, on either page
CSS = """
.rh .rh-shp-blk { margin: 0 0 var(--desk-gap-4); color: var(--desk-ink); }
.rh .rh-shp-blk > details { margin: 0; border: 0; background: none; }
.rh .rh-shp-blk > details > summary { padding: 10px 20px; font-size: var(--desk-size-head); color: var(--desk-ink);
  background: var(--desk-sheet); box-shadow: 0 3px 0 var(--desk-well); margin-bottom: 3px; }
.rh .rh-shp-blk > details > summary:hover { background: var(--desk-accent-soft); }
.rh .rh-shp-blk > details > summary span { margin-left: 12px; font-size: var(--desk-size-small); font-weight: 400;
  color: var(--desk-ink2); }
.rh .rh-shp-one { margin: 0 0 var(--desk-gap-5); min-width: 0; font-size: var(--desk-size-text); line-height: 1.6;
  color: var(--desk-ink); }
.rh .rh-shp-one > h3 { margin: 0 0 8px; padding: 0 6px; font-size: var(--desk-size-head); }
.rh .rh-shp-one > p, .rh .rh-shp-one > dl { padding: 0 6px; max-width: 56em; }
.rh .rh-shp-one small, .rh .rh-shp-table small { margin-left: 8px; font-size: 13px; font-weight: 400; color: var(--desk-ink2); }
.rh small.rh-shp-private, .rh .rh-shp-warn { color: var(--desk-warn); }
.rh .rh-shp-none { padding: 4px 10px; color: var(--desk-ink2); font-size: var(--desk-size-small); }
.rh .rh-shp-small { font-size: 13px; color: var(--desk-ink2); }
.rh .rh-shp-facts { display: flex; flex-wrap: wrap; gap: 8px 36px; margin: 10px 0 0; }
.rh .rh-shp-facts dt { font-size: 13px; color: var(--desk-ink2); }
.rh .rh-shp-facts dd { margin: 0; font-size: 24px; font-weight: 700; font-family: var(--desk-figure-font); }
.rh .rh-shp-figs { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 560px), 1fr)); gap: 12px;
  margin-top: 12px; }
.rh .rh-shp-fig { margin: 0; min-width: 0; padding: 16px 16px 14px; border-radius: 20px; background: var(--desk-sheet); }
.rh .rh-shp-fig h4 { margin: 0 0 6px; font-size: var(--desk-size-name); line-height: 1.45; }
.rh .rh-shp-plot { width: 100%; min-width: 0; }
.rh p.rh-shp-how, .rh p.rh-shp-says { margin: 8px 0 0; max-width: 56em; font-size: var(--desk-size-small); line-height: 1.65; }
.rh p.rh-shp-how { color: var(--desk-ink2); }
.rh p.rh-shp-says { color: var(--desk-ink); font-weight: 600; }
.rh details.rh-shp-more { margin: 2px 0 0; border: 0; background: none; }
.rh p.rh-shp-key { display: flex; flex-wrap: wrap; gap: 4px 18px; margin: 0 0 4px; font-size: 13px; color: var(--desk-ink2); }
.rh .rh-shp-key i { display: inline-block; width: 12px; height: 12px; margin-right: 6px; vertical-align: -1px; }
.rh .rh-shp-key i.rh-shp-bar { background: #257de0; }
.rh .rh-shp-key i.rh-shp-bell { height: 2px; vertical-align: 4px; background: #f47230; }
.rh .rh-shp-key i.rh-shp-red { width: 2px; height: 14px; background: #ec4647; }
.rh .rh-shp-key i.rh-shp-luck { border: 2px solid #8a94a6; background: rgba(138,148,166,.16); }
.rh .rh-shp-key i.rh-shp-found { border: 2px solid #257de0; }
.rh .rh-shp-key i.rh-shp-range { background: rgba(37,125,224,.28); }
.rh .rh-shp-key i.rh-shp-dot { margin: 0 6px 0 0; border-radius: 50%; background: #257de0; }
.rh .rh-shp-key i.rh-shp-yardmark { width: 9px; height: 9px; transform: rotate(45deg); background: #8a94a6; }
.rh .rh-shp-key i.rh-shp-dash { width: 18px; height: 0; border-top: 2px dashed #8a94a6; vertical-align: 3px; }
.rh .rh-shp-all { padding: 0 6px; font-size: var(--desk-size-small); }
@media (max-width: 640px) {
  .rh .rh-shp-blk > details > summary { padding: 10px 14px; }
  .rh .rh-shp-blk > details > summary span { display: block; margin-left: 0; }
  .rh .rh-shp-fig { padding: 12px 8px; border-radius: 16px; }
  .rh .rh-shp-facts { gap: 8px 20px; }
  .rh .rh-shp-facts > div { flex: 1 1 40%; }
}
"""

#: /returns alone: the desk, its sheets, the ranking, the table, the small pictures and the dialog
PAGE_CSS = """
html, body { background: var(--desk-ground); }
.rh { background: var(--desk-ground); color: var(--desk-ink); }
.rh .rh-top { background: var(--desk-ground); border-bottom: 0; }
.rh .rh-panes { padding-top: 14px; padding-bottom: 64px; }
.rh .rh-shp-page { max-width: var(--desk-most); margin: 0 auto; font-size: var(--desk-size-text); line-height: 1.6; }
.rh .rh-shp-sheet { min-width: 0; margin: 0 0 var(--desk-gap-4); padding: 28px 32px; border-radius: var(--desk-corner-sheet);
  background: var(--desk-sheet); }
.rh .rh-shp-sheet h1 { font-size: var(--desk-size-answer); }
.rh .rh-shp-sheet h2 { margin: 0 0 14px; font-size: var(--desk-size-head); }
.rh .rh-shp-sheet h3 { margin: 18px 0 8px; font-size: var(--desk-size-name); }
.rh .rh-shp-head p { max-width: 62em; }
.rh .rh-shp-jump { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.rh .rh-shp-jump a { padding: 6px 14px; border-radius: var(--desk-corner-key); background: var(--desk-accent-soft);
  font-size: var(--desk-size-small); }
.rh .rh-shp-page section[id] { scroll-margin-top: 110px; }
.rh details.rh-shp-fold { margin: 0; border: 0; background: none; }
.rh details.rh-shp-fold > summary { min-height: 0; padding: 0; background: transparent; color: var(--desk-ink); }
.rh details.rh-shp-fold > summary h2 { display: inline; }
.rh details.rh-shp-fold > summary:hover h2 { color: var(--desk-accent-dark); }
.rh .rh-shp-page button { font: inherit; color: inherit; cursor: pointer; }
.rh .rh-shp-page :focus-visible { outline: 3px solid var(--desk-accent); outline-offset: 1px; }

.rh .rh-shp-rank { max-width: 1240px; font-size: var(--desk-size-small); }
.rh .rh-shp-rhead, .rh button.rh-shp-row { display: grid; grid-template-columns: minmax(0, 390px) minmax(0, 1fr) 46px;
  column-gap: 10px; align-items: stretch; width: 100%; }
.rh .rh-shp-rhead { position: relative; color: var(--desk-ink2); font-size: 13px; }
.rh .rh-shp-rhead > span:last-child { text-align: right; align-self: end; }
.rh .rh-shp-axis { position: relative; height: 40px; }
.rh .rh-shp-axis i, .rh .rh-shp-axis b { position: absolute; bottom: 0; transform: translateX(-50%); font-style: normal;
  white-space: nowrap; }
.rh .rh-shp-axis b { bottom: 19px; font-weight: 600; color: var(--desk-ink); }
.rh button.rh-shp-row { min-height: 28px; padding: 0; border: 0; background: none; text-align: left; }
.rh button.rh-shp-row:hover { background: var(--desk-accent-soft); }
.rh .rh-shp-name { align-self: center; min-width: 0; line-height: 1.3; overflow-wrap: anywhere; }
.rh .rh-shp-name em.rh-shp-pass { color: var(--desk-accent); font-weight: 600; }
.rh .rh-shp-name em, .rh .rh-shp-mini em { margin-left: 6px; font-style: normal; font-size: 13px; color: var(--desk-ink2); }
.rh .rh-shp-track { position: relative; min-height: 28px; }
.rh .rh-shp-track i { position: absolute; display: block; }
.rh i.rh-shp-zero { top: 0; bottom: 0; width: 1px; background: var(--desk-well); }
.rh i.rh-shp-redline { top: 0; bottom: 0; width: 2px; margin-left: -1px; background: #ec4647; }
.rh i.rh-shp-ci { top: 50%; height: 2px; margin-top: -1px; background: #257de0; }
.rh i.rh-shp-dot { top: 50%; width: 10px; height: 10px; margin: -5px 0 0 -5px; border-radius: 50%; background: #257de0; }
.rh .rh-shp-yard i.rh-shp-ci, .rh .rh-shp-yard i.rh-shp-dot { background: #8a94a6; }
.rh .rh-shp-yard i.rh-shp-dot { border-radius: 0; transform: rotate(45deg); }
.rh .rh-shp-t { align-self: center; text-align: right; }

.rh .rh-shp-sort select { margin-left: 8px; font: inherit; font-size: var(--desk-size-small); }
.rh .rh-shp-sort { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-top: 10px;
  font-size: var(--desk-size-small); color: var(--desk-ink2); }
.rh .rh-shp-sort button { padding: 4px 12px; border: 0; border-radius: var(--desk-corner-key);
  background: var(--desk-accent-soft); }
.rh .rh-shp-scroll { max-width: 100%; overflow-x: auto; }
.rh .rh-shp-table { width: 100%; border-collapse: collapse; font-size: var(--desk-size-small); font-variant-numeric: tabular-nums; }
.rh .rh-shp-table th, .rh .rh-shp-table td { padding: 6px 6px; border-bottom: 1px solid var(--desk-ground); text-align: right;
  vertical-align: top; background: none; }
.rh .rh-shp-table th:first-child, .rh .rh-shp-table td:first-child { text-align: left; min-width: 11em; }
.rh .rh-shp-table thead th { font-size: 13px; vertical-align: bottom; white-space: normal; }
.rh .rh-shp-table thead button { padding: 0; border: 0; background: none; font-weight: 600; text-align: inherit;
  word-break: keep-all; }
.rh .rh-shp-table th[aria-sort=descending] button::after { content: " ↓"; }
.rh .rh-shp-table th[aria-sort=ascending] button::after { content: " ↑"; }
.rh .rh-shp-table tr.rh-shp-group th { padding-top: 18px; text-align: left; font-size: var(--desk-size-text); }
.rh .rh-shp-table td small { display: block; margin-left: 0; }
.rh .rh-shp-table td[data-h="红线"] { white-space: nowrap; }
@media (min-width: 761px) {
  .rh .rh-shp-scroll { max-height: 80vh; overflow: auto; }
  .rh .rh-shp-table thead th { position: sticky; top: 0; z-index: 1; background: var(--desk-sheet); }
}
@media (min-width: 761px) and (max-width: 1279px) {
  .rh .rh-shp-table th, .rh .rh-shp-table td { padding-left: 3px; padding-right: 3px; font-size: 13px; }
}
.rh button.rh-shp-link { padding: 0; border: 0; background: none; color: var(--desk-accent); text-align: left; }
.rh button.rh-shp-link:hover { text-decoration: underline; }

.rh .rh-shp-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap: 10px; }
.rh button.rh-shp-mini { display: flex; flex-direction: column; gap: 6px; min-width: 0; padding: 10px 12px; border: 0;
  border-radius: var(--desk-corner-key); background: var(--desk-accent-soft); text-align: left; font-size: 13px; }
.rh button.rh-shp-mini .rh-shp-name { align-self: stretch; flex: 1 0 auto; font-size: var(--desk-size-small); font-weight: 600; }
.rh .rh-shp-mini svg { display: block; width: 100%; height: 56px; }

.rh dialog.rh-shp-dialog { width: min(1500px, 96vw); max-width: 96vw; max-height: 94vh; padding: 16px 18px 24px; border: 0;
  border-radius: 28px; background: var(--desk-ground); color: var(--desk-ink); overflow-x: hidden; }
.rh dialog.rh-shp-dialog::backdrop { background: rgba(16, 24, 40, .45); }
.rh .rh-shp-dialog form { position: sticky; top: 0; z-index: 2; display: flex; justify-content: flex-end; margin: 0; }
.rh button.rh-shp-close { padding: 8px 18px; border: 0; border-radius: var(--desk-corner-key); background: var(--desk-accent);
  color: #fff; font-weight: 600; }
@media (max-width: 1100px) {
  .rh .rh-shp-rhead, .rh button.rh-shp-row { grid-template-columns: minmax(0, 270px) minmax(0, 1fr) 46px; }
}
@media (max-width: 760px) {
  .rh .rh-tabs label, .rh .rh-tabs a { font-size: 13px; padding: 6px 6px 7px; }
  .rh .rh-shp-sheet { padding: 18px 14px; border-radius: 22px; }
  .rh .rh-shp-sheet h1 { font-size: 26px; }
  .rh .rh-shp-rhead, .rh button.rh-shp-row { grid-template-columns: minmax(0, 116px) minmax(0, 1fr) 38px; column-gap: 6px; }
  .rh .rh-shp-name { font-size: 13px; }
  .rh button.rh-shp-row { min-height: 40px; }
  .rh .rh-shp-jump a { display: inline-flex; align-items: center; min-height: 40px; }
  .rh details.rh-shp-fold > summary { min-height: 40px; padding: 8px 0; }
  .rh .rh-shp-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .rh .rh-shp-table, .rh .rh-shp-table tbody { display: block; }
  .rh .rh-shp-table thead { display: none; }
  .rh .rh-shp-table tr { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 4px 8px; padding: 10px 0;
    border-bottom: 1px solid var(--desk-well); }
  .rh .rh-shp-table td, .rh .rh-shp-table th { display: block; padding: 0; border: 0; text-align: left; }
  .rh .rh-shp-table td:first-child, .rh .rh-shp-table tr.rh-shp-group th { grid-column: 1 / -1; min-width: 0; }
  .rh .rh-shp-table td[data-h]::before { content: attr(data-h); display: block; font-size: 13px; color: var(--desk-ink2); }
  .rh .rh-shp-table td small { display: inline; margin-left: 4px; }
  .rh button.rh-shp-link { min-height: 40px; }
  .rh .rh-shp-page section[id] { scroll-margin-top: 90px; }
  .rh .rh-shp-axis i.rh-shp-odd { display: none; }
  .rh dialog.rh-shp-dialog { width: 100vw; max-width: 100vw; height: 100dvh; max-height: 100dvh; margin: 0; padding: 10px 8px 24px;
    border-radius: 0; }
}
"""
