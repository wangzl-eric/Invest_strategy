"""Every strategy's day is marked at the close (G314, DX218, owner 2026-12-28).

A screen trades at the next open and books its days **open to open**. A review, a condition test, a study, a screen of
futures and a market index book **close to close**. Set side by side, the two ran on two clocks. Here the screen's same
trades are only *marked* at the close: nothing is run again, no trade moves, no cost changes, and no record changes.

**The re-marking, in words.** Row ``d`` of a screen's book runs from the open of the session before ``d`` to the open of
``d``, on the holdings of row ``d``; what the trade done at the earlier of those two opens cost stands in row ``d``. So
row ``d`` is two pieces, one after the other:

* the *daytime* of the session before ``d`` (its open to its close), trade included:
  ``A(d) = sum of holding x (close / open - 1) - cost(d)``. The open and the close come from one row of the bars, so no
  dividend and no split enters;
* the *night*, from that close to the open of ``d``, which is whatever of the row is left:
  ``night(d) = (1 + net(d)) / (1 + A(d)) - 1``. The bill rate of a book that ties up money falls here.

The day ``d``, close to close, is then the night of row ``d`` followed by the daytime of the next row::

    close_to_close(d) = (1 + night(d)) x (1 + A(next row)) - 1

By holding it adds up exactly. Over night a holding of row ``d`` earns ``w(d) x (r(d) - i) / (1 + A(d))`` (``r``: its
open-to-open return above cash; ``i``: its daytime return of the session before). Over the day, the holding of the next
row earns ``(1 + night(d)) x w(next) x i(d)``, and the cost of the next row is paid at ``(1 + night(d)) x cost(next)``.
**The holding of day d is the one held at its close: the next row's.**

The first day is the daytime of the session in which the book first traded. The last row's daytime is not in the run, so
the series ends one session before the open-to-open one did, and what is left of that last row is its night: growth of
1 over the whole span, times ``1 + night(last row)``, is the open-to-open book's growth. That is checked every time.

**The bars must be the run's own.** Every run saved each fund's return from one open to the next, the number its book
was made from (``04_eval/open_to_open.parquet``). The bars a book is marked with have to give it back
(:func:`check_bars`: ``open x tr_index / close``, the open on the total-return scale, as ``signals.evaluate`` takes it),
whether the run saved them or they come from the lake. Growth over the span cannot see wrong bars: it is the same
whatever the move from open to close is. The return from open to open does not see a close, or the level of the opens,
so each day's open and close must also lie within that day's low and high. A close wrong at the source but inside the
day's range, with its total-return index built from it, still passes.

**A price that is missing is a refusal, never a zero.** A name that did not trade yet is the one exception, as the run
booked it: its stake is money that stood still (:attr:`~alpha_research.portfolio.held.Held.unpriced` names it).

**One loader.** :func:`mark_file` is where every page gets a screen's daily series from, so a card's cover, the basket
page, the sentence on a tile and ``/returns`` show the same numbers. :func:`holdings` is the same book by holding.
What comes out is kept in a small cache outside the record folders (:data:`CACHE`), keyed by the size and time of every
file that went into it and by the code that made it; a cache file that is old, broken or changed is computed again.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from alpha_research.portfolio import corrected as fixed
from alpha_research.portfolio import held as hd

#: the largest daily difference between the rebuilt open-to-open book and the series it stands for
PROOF = hd.PROOF
#: the folder under data/ that keeps what was marked (git-ignored); :data:`CACHE_ENV` names another one
CACHE = "at_close_cache"
CACHE_ENV = "RESEARCH_AT_CLOSE_CACHE"
#: the lake's daily bars, for a run that did not save its own
BARS = "data_lake/clean/yfinance/bars/etf_us/1d/symbol={}/part-000.parquet"
FIELDS = ("open", "high", "low", "close", "tr_index")
SAVED_BARS = tuple(f"01_data/etf_bars.{f}.parquet" for f in FIELDS)
#: each fund's return from one open to the next, as the run saved it: what the bars are held against
LABEL = "04_eval/open_to_open.parquet"
#: how far bars may stand from that label. A day is off beyond DAY_OFF; a fund is refused when more than SHARE_OFF of its
#: common days are off, or one day is off by more than FAR_OFF.
#: Measured 2026-12-28 on every saved screen of ETFs. The worst real book, with its saved bars and with the lake's: no
#: day off, the largest difference 0.0. The mildest planted fault over every fund: 0.10% of days off and 0.16% in one
#: day (the dividends left out of the adjustment). Bars of another fund, a session late or early, or open and close
#: swapped: more than 80% of days off. One open or close wrong by 1%: more than 0.9% that day.
DAY_OFF = 1e-4
SHARE_OFF = 5e-4
FAR_OFF = 1e-3
#: how far an open or a close may stand outside its own day's low and high, relative: rounding, no more
OUTSIDE = 1e-6
#: (fund, "YYYY-MM-DD") -> why that day may stand further from the label. Such a day counts for neither line. None so far
LISTED: Dict[Tuple[str, str], str] = {}
#: said once on each page that shows a screen's book, in its details (DX218). 0.023 is the largest change of one book's
#: Sharpe ratio from the open-booked days to these, same days and same bill (``test_at_close`` holds it to the real shelf)
SAID = "每天按收盘价记账；买卖还是在第二天开盘。检验报告里的旧数字按开盘记，同样这些天比，单条策略的夏普最多差 0.023，结论不变。"
#: what a page says before the reason why a book is not marked, and so not shown beside the others
NOT_MARKED = "这本账没法按收盘价记账，所以不和别的账放在一起"
#: kinds of refusal -> the page's words. The English detail stays in :attr:`Marked.detail`
WHY = {
    "holdings": "持仓没法从运行存下的文件重建出来",
    "prices": "持有过的品种缺开盘价或收盘价",
    "label": "运行没有存下每只品种每天的收益，价格没法核对",
    "bars": "手上的开盘价和收盘价，和检验当时算收益用的不是一套",
    "days": "存下来的日子不连续",
    "bill": "运行没有存国库券利率",
    "series": "重建出来的账和页面上原来那条对不上",
}


class CannotMark(ValueError):
    """The book cannot be marked at the close; ``kind`` is a key of :data:`WHY`."""

    def __init__(self, kind: str, detail: str):
        super().__init__(detail)
        self.kind = kind


@dataclass(frozen=True, eq=False)
class Book:
    """A book on close-to-close days, by holding: ``(stakes * returns).sum(1) - costs == net`` on every day."""

    net: pd.Series  # above cash
    stakes: pd.DataFrame  # columns (holding, "night") and (holding, "day")
    returns: pd.DataFrame  # what 1 of each stake earned
    costs: pd.Series
    weights: pd.DataFrame  # held at that day's close
    unpriced: pd.DataFrame  # True: held in a name that did not trade yet


def marked_at_close(
    weights: pd.DataFrame,
    net: pd.Series,
    costs: pd.Series,
    open_to_open: pd.DataFrame,
    intraday: pd.DataFrame,
) -> Book:
    """The same trades as an open-to-open book, marked at each close (the module's docstring says how).

    ``weights``, ``net``, ``costs``, ``open_to_open`` are the rows of the open-to-open book: row ``d`` runs from the
    open of the session before ``d`` to the open of ``d``, ``open_to_open`` is each name's return over it above cash,
    and ``net`` is ``(weights * open_to_open).sum(1) - costs`` with a missing return counted 0. ``intraday`` is each
    name's ``close / open - 1``, one row a session of the run's calendar, which holds every row of the book and the
    session before the first one.
    """
    rows, names = net.index, list(weights.columns)
    sessions = intraday.index
    at = sessions.get_indexer(rows)
    if len(rows) < 2 or at[0] < 1 or (at < 0).any() or (np.diff(at) != 1).any():
        raise CannotMark("days", "the book's days are not the run's sessions in a row")
    w = weights.loc[rows].fillna(0.0).to_numpy(float)
    r = open_to_open.reindex(index=rows, columns=names).to_numpy(float)
    before = intraday.reindex(columns=names).to_numpy(float)
    i = before[at - 1]  # the daytime of the session before each row
    stake = np.abs(w) > 1e-12
    # the first session each name traded in; a name with no price at all never did
    ever = np.isfinite(before)
    first = np.where(ever.any(axis=0), ever.argmax(axis=0), len(sessions))
    waiting = (at - 1)[:, None] < first[None, :]  # did not trade yet
    have_r, have_i = np.isfinite(r), np.isfinite(i)
    lacking = stake & ((have_r != have_i) | (~have_r & ~have_i & ~waiting))
    if lacking.any():
        row, name = np.argwhere(lacking)[0]
        raise CannotMark(
            "prices",
            f"{names[name]} is held on {rows[row]:%Y-%m-%d} and an open or a close is missing",
        )

    cost = costs.loc[rows].to_numpy(float)
    over_day = np.nansum(w * i, axis=1) - cost  # A(d)
    whole = net.to_numpy(float)
    if not ((1.0 + over_day > 0).all() and np.isfinite(whole).all()):
        raise CannotMark(
            "holdings", "a day of the book loses all of it, or has no value"
        )
    night = (1.0 + whole) / (1.0 + over_day) - 1.0

    days = pd.DatetimeIndex([sessions[at[0] - 1]]).append(rows[:-1])
    days.name = rows.name
    nothing = np.zeros((1, len(names)))
    had = np.vstack([nothing, w[:-1]])  # the holdings over each day's night
    gone = np.r_[0.0, night[:-1]]  # that night's return
    lost = np.r_[0.0, over_day[:-1]]
    stake_night = had / (1.0 + lost)[:, None]
    return_night = np.vstack([nothing * np.nan, (r - i)[:-1]])
    stake_day = (1.0 + gone)[:, None] * w
    paid = (1.0 + gone) * cost
    value = (1.0 + gone) * (1.0 + over_day) - 1.0

    # growth over the whole span is the open-to-open book's: only the last night is not in the series yet
    apart = np.log1p(value).sum() + np.log1p(night[-1]) - np.log1p(whole).sum()
    if not abs(apart) <= 1e-8:
        raise CannotMark("holdings", f"growth over the span differs by {apart:.1e}")

    def frame(values: np.ndarray) -> pd.DataFrame:
        return pd.DataFrame(values, index=days, columns=names)

    columns = pd.MultiIndex.from_tuples(
        [(n, leg) for leg in ("night", "day") for n in names]
    )
    stakes = pd.DataFrame(np.hstack([stake_night, stake_day]), days, columns)
    returns = pd.DataFrame(np.hstack([return_night, i]), days, columns)
    empty_night = (np.abs(had) > 1e-12) & ~np.vstack([nothing > 0, have_r[:-1]])
    empty_day = stake & ~have_i
    return Book(
        pd.Series(value, days, name="net"),
        stakes,
        returns,
        pd.Series(paid, days),
        frame(w),
        frame(empty_night | empty_day),
    )


# ----------------------------------------------------------------------------- a saved screen
def told_of(file: Path) -> Dict[str, Any]:
    """``signal_eval.json`` of the run that saved ``file`` (``<run>/stages*/05_portfolio/portfolio_<book>.parquet``)."""
    return json.loads(
        (Path(file).parents[2] / "signal_eval.json").read_text(encoding="utf-8")
    )


def _bars(
    file: Path, names: List[str]
) -> Tuple[Dict[str, pd.DataFrame], str, List[Path]]:
    """:data:`FIELDS` of each name a session, where they came from, and the files that were looked at.

    The run's own saved bars if it saved its opens, closes and total returns, else the lake's. A low or a high that is
    not there is left out here and refused by :func:`check_bars`: the run's bars are never topped up from the lake.
    """
    needed = ("open", "close", "tr_index")
    stages = Path(file).parents[1]
    saved = {f: stages / p for f, p in zip(FIELDS, SAVED_BARS)}
    looked = list(saved.values())
    if all(saved[f].is_file() for f in needed):
        frames = {f: pd.read_parquet(p) for f, p in saved.items() if p.is_file()}
        if all(set(names) <= set(frames[f].columns) for f in needed):
            for f in frames.values():
                f.index = pd.to_datetime(f.index)
            got = {
                k: f[[n for n in names if n in f.columns]] for k, f in frames.items()
            }
            return got, "run", looked
    root = _data_of(file)
    if root is None:
        raise CannotMark("prices", "the run saved no opens, closes and total returns")
    each = {}
    for name in names:
        bars = root.parent / BARS.format(name)
        looked.append(bars)
        if not bars.is_file():
            raise CannotMark("prices", f"no opens and closes of {name}")
        d = pd.read_parquet(bars)
        d = d[[c for c in ("session_date", *FIELDS) if c in d.columns]]
        d.index = pd.to_datetime(d.pop("session_date"))
        each[name] = d
    out = {
        k: pd.DataFrame({n: d[k] for n, d in each.items() if k in d}) for k in FIELDS
    }
    return {k: f.sort_index() for k, f in out.items()}, "lake", looked


def check_bars(label: pd.DataFrame, bars: Dict[str, pd.DataFrame], source: str) -> None:
    """Refuse bars that are not the ones the run's returns were made from, or that do not hang together.

    ``label`` is each fund's return from one open to the next as the run saved it, one row a session of its calendar;
    ``bars`` the :data:`FIELDS` on the same sessions. Every fund of the label is held to all of it, held by the book or
    not, on every session:

    1. ``open x tr_index / close`` gives the label back (the lines and their reasons: :data:`FAR_OFF`).
    2. A session on which the label has a value and the bars give no return refuses the book. Left out of the count, a
       hole in ``tr_index`` alone switched line 1 off and hid a wrong close. Real bars have no such session
       (counted 2026-12-28 on every saved screen of ETFs, funds held or not: none in 1,070,199 fund-days with a saved
       return, with the run's saved bars or the lake's).
    3. The open and the close lie within that day's low and high (:data:`OUTSIDE`): line 1 does not see a close, nor
       opens that are all off by one factor. Bars without a low and a high are refused. Real bars are never outside
       (the same runs, no day).

    What it still cannot see: a close that is wrong at the source and stays inside the day's low and high, with its
    total-return index built from it (opens all off by a factor small enough to stay inside, the same).
    """
    opens = bars["open"] * bars["tr_index"] / bars["close"]
    moved = opens / opens.shift(1) - 1.0
    for name in label.columns:
        apart = (label[name] - moved[name]).abs().dropna()
        apart = apart.drop(
            [pd.Timestamp(day) for fund, day in LISTED if fund == name], errors="ignore"
        )
        if apart.empty:
            if label[name].notna().any():
                raise CannotMark(
                    "bars", f"{name}: no day on which to check the {source}'s bars"
                )
            continue
        share, far = float((apart > DAY_OFF).mean()), float(apart.max())
        if share > SHARE_OFF or not far <= FAR_OFF:
            raise CannotMark(
                "bars",
                f"{name}: the {source}'s bars are not the run's: {share:.2%} of days off, the furthest "
                f"{far:.2%} on {apart.idxmax():%Y-%m-%d}",
            )
        lacking = label[name].notna() & moved[name].isna()
        if lacking.any():
            raise CannotMark(
                "bars",
                f"{name}: the {source}'s bars give no return on {int(lacking.sum())} days on which the run saved "
                f"one, the first {lacking.idxmax():%Y-%m-%d}",
            )
        _check_range(name, bars, source)


def _check_range(name: str, bars: Dict[str, pd.DataFrame], source: str) -> None:
    """Line 3 of :func:`check_bars` for one fund. A low or a high missing on a day with a price counts as outside."""
    if any(f not in bars or name not in bars[f].columns for f in ("low", "high")):
        raise CannotMark("bars", f"{name}: the {source}'s bars have no low and high")
    low, high = bars["low"][name], bars["high"][name]
    for side in ("open", "close"):
        price = bars[side][name]
        inside = (price >= low * (1.0 - OUTSIDE)) & (price <= high * (1.0 + OUTSIDE))
        outside = price.notna() & ~inside
        if outside.any():
            day = outside.idxmax()
            raise CannotMark(
                "bars",
                f"{name}: the {source}'s {side} on {day:%Y-%m-%d} is {price[day]:.8g}, outside that day's low and "
                f"high, {low[day]:.8g} to {high[day]:.8g} (days outside: {int(outside.sum())})",
            )


def _data_of(file: Path) -> Optional[Path]:
    """The ``data/`` folder a saved run's file stands in."""
    for folder in Path(file).parents:
        if folder.name == "signal_runs":
            return folder.parent
    return None


def close_book(file: Path, opened: hd.Held) -> Tuple[Book, str, List[Path]]:
    """A screen's proven open-to-open book (``held.at_open``) marked at the close; also where the prices came from and
    the price files that were looked at."""
    label = pd.read_parquet(Path(file).parents[1] / LABEL)
    label.index = pd.to_datetime(label.index)
    if opened.costs is None or opened.returns is None:
        raise CannotMark("holdings", opened.reason)
    names = list(opened.weights.columns)
    bars, source, looked = _bars(file, names)
    bars = {k: f.reindex(label.index) for k, f in bars.items()}
    check_bars(label[names], bars, source)
    book = marked_at_close(
        opened.weights,
        opened.net,
        opened.costs,
        opened.returns,
        bars["close"] / bars["open"] - 1.0,
    )
    return book, source, looked


def _opened(file: Path, corrected: Optional[pd.DataFrame]) -> hd.Held:
    if not (Path(file).parents[1] / LABEL).is_file():
        raise CannotMark("label", f"the run saved no {LABEL}")
    opened = hd.at_open(file, corrected=corrected)
    if not opened.proof:
        raise CannotMark("holdings", opened.reason)
    told = told_of(file)
    name = Path(file).stem[len("portfolio_") :]
    taken = pd.read_parquet(Path(file).parents[1] / "04_eval/risk_free_daily.parquet")
    if hd._funded(told, name) and taken.iloc[:, 0].any() and not opened.whole_bill:
        raise CannotMark("bill", "part of the bill rate would stay in the book")
    return opened


def holdings(
    file: Path,
    *,
    bill: Optional[pd.Series] = None,
    shown: Optional[pd.Series] = None,
    corrected: Optional[pd.DataFrame] = None,
) -> hd.Held:
    """A saved book by holding, as every page reads it: ``held.held`` (a screen of ETFs marked at the close)."""
    return hd.held(file, bill=bill, shown=shown, corrected=corrected)


# ----------------------------------------------------------------------------- the loader
@dataclass(frozen=True, eq=False)
class Marked:
    """A saved screen's book as every page shows it, or why it is not shown."""

    daily: Optional[
        pd.Series
    ]  # above cash, one value a day, to that day's close; None when refused
    on: Optional[pd.Series] = None  # how much was on, a share of capital a day
    reason: str = ""  # why there is none, in the page's words
    detail: str = ""  # the same for whoever mends it
    prices: str = ""  # run, lake or settlement
    at_open: Optional[
        pd.Series
    ] = None  # the proven open-to-open series it was made from


def _refused(kind: str, detail: str) -> Marked:
    return Marked(None, reason=f"{NOT_MARKED}：{WHY[kind]}", detail=detail)


_LOCK = threading.Lock()
_MEMO: Dict[str, Tuple[Dict[str, Optional[List[int]]], Marked]] = {}


def mark_file(
    file: Path,
    *,
    shown: Optional[pd.Series] = None,
    corrected: Optional[pd.DataFrame] = None,
) -> Marked:
    """A screen's saved book on close-to-close days. **Every page gets a screen's series from here.**

    ``file`` is the run's ``stages*/05_portfolio/portfolio_<book>.parquet``. ``corrected``: the days (``net``,
    ``exposure``) a study booked again for a run with a known fault (``basket_faults.yaml``). ``shown``: the
    open-to-open series a page would have shown, above cash; the rebuilt book must give it back to 1e-9 or nothing is
    marked. A screen of futures settles at the close already and comes back as it is (``shown``, else the saved net).
    A book that cannot be marked has ``daily`` None and says why in :attr:`Marked.reason`. A book a study booked
    again, read without ``corrected``, raises ``corrected.NeedsCorrectedDays``.
    """
    file = Path(file)
    fixed.require_days(file, corrected)
    try:
        told = told_of(file)
        if told.get("asset_class") == "futures":
            net = shown
            if net is None:
                net = pd.read_parquet(file)["net"].dropna()
            return Marked(net, prices="settlement")
        out = _kept(file, corrected)
    except CannotMark as exc:
        return _refused(exc.kind, str(exc))
    except (OSError, KeyError, ValueError, TypeError) as exc:
        return _refused("holdings", f"{type(exc).__name__}: {exc}")
    if shown is not None and out.daily is not None:
        want = shown.dropna()
        if len(want) == 0 or not want.index.isin(out.at_open.index).all():
            return _refused("series", "the series shown has days the book has not")
        apart = float((out.at_open.reindex(want.index) - want).abs().max())
        if not apart <= PROOF:
            return _refused("series", f"they differ by up to {apart:.1e} on some day")
    return out


def _compute(
    file: Path, corrected: Optional[pd.DataFrame]
) -> Tuple[Marked, List[Path]]:
    """One book marked, or its refusal, with every file that was read for it."""
    stages = file.parents[1]
    inputs = [
        file,
        stages.parent / "signal_eval.json",
        stages / LABEL,
        stages / "04_eval/risk_free_daily.parquet",
        stages / "03_scores/scores.parquet",
        stages / "01_data/fred.value.parquet",
        *(stages / p for p in SAVED_BARS),
    ]
    if corrected is not None:
        inputs += fixed.inputs(file)
    try:
        opened = _opened(file, corrected)
        book, source, looked = close_book(file, opened)
    except CannotMark as exc:
        root = _data_of(file)
        # a price file may come later, or be pulled again
        if exc.kind in ("prices", "bars") and root is not None:
            names = pd.read_parquet(stages / LABEL).columns
            inputs += [root.parent / BARS.format(n) for n in names]
        return _refused(exc.kind, str(exc)), inputs
    size = book.weights.abs().sum(axis=1)
    # a day holds what stood over its night and what stood at its close
    on = np.maximum(size, size.shift(1).fillna(0.0))
    out = Marked(book.net, on=on, prices=source, at_open=opened.net)
    return out, inputs + looked


# ----------------------------------------------------------------------------- the cache
def _stat(path: Path) -> Optional[List[int]]:
    try:
        s = path.stat()
    except OSError:
        return None
    return [s.st_size, s.st_mtime_ns]


def _code() -> str:
    """A digest of the code that marks a book: what an older version made is made again."""
    from alpha_research.quant_data import pit
    from alpha_research.signals import evaluate
    from knowledge.shared.guards import tied_books

    global _CODE
    if not _CODE:
        digest = hashlib.sha256()
        for module in (hd, fixed, evaluate, pit, tied_books):
            digest.update(Path(module.__file__).read_bytes())
        digest.update(Path(__file__).read_bytes())
        _CODE = digest.hexdigest()
    return _CODE


_CODE = ""


def _of_days(corrected: Optional[pd.DataFrame]) -> str:
    if corrected is None:
        return ""
    rows = corrected[["net", "exposure"]]
    digest = hashlib.sha256(pd.DatetimeIndex(rows.index).asi8.tobytes())
    digest.update(rows.to_numpy(float).tobytes())
    return digest.hexdigest()


def cache_folder(file: Path) -> Optional[Path]:
    named = os.getenv(CACHE_ENV)
    if named:
        return Path(named)
    root = _data_of(file)
    return None if root is None else root / CACHE


def _digest(record: Dict[str, Any]) -> str:
    body = {k: v for k, v in record.items() if k != "digest"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def _pack(s: Optional[pd.Series]) -> Optional[Dict[str, list]]:
    if s is None:
        return None
    return {
        "days": [f"{d:%Y-%m-%d}" for d in s.index],
        "values": [float(x) for x in s.to_numpy()],
    }


def _unpack(x: Optional[Dict[str, list]], name: str = "net") -> Optional[pd.Series]:
    if x is None:
        return None
    return pd.Series(x["values"], pd.DatetimeIndex(x["days"]), dtype=float, name=name)


def _unmoved(inputs: Dict[str, Optional[List[int]]]) -> bool:
    return all(_stat(Path(p)) == said for p, said in inputs.items())


def _current(record: Any) -> bool:
    """Whether a kept record was made by today's code from the files as they are now, and is whole."""
    try:
        return (
            record["code"] == _code()
            and record["digest"] == _digest(record)
            and _unmoved(record["inputs"])
        )
    except (KeyError, TypeError, AttributeError, ValueError):
        return False


def _read(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _write(path: Path, record: Dict[str, Any]) -> None:
    """Whole or not at all; a folder that cannot be written costs the cache only."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle, part = tempfile.mkstemp(dir=path.parent, suffix=".part")
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            json.dump(record, out)
        os.replace(part, path)
    except OSError:
        pass


def _marked(record: Dict[str, Any]) -> Marked:
    return Marked(
        _unpack(record["daily"]),
        on=_unpack(record["on"], "on"),
        at_open=_unpack(record["at_open"]),
        reason=record["reason"],
        detail=record["detail"],
        prices=record["prices"],
    )


def _kept(file: Path, corrected: Optional[pd.DataFrame]) -> Marked:
    """:func:`_compute`, kept in this process and in :data:`CACHE` while nothing it was made from moves."""
    days = _of_days(corrected)
    name = hashlib.sha256(f"{file.resolve()}|{days}".encode()).hexdigest()[:24]
    folder = cache_folder(file)
    path = None if folder is None else folder / f"{name}.json"
    memo = str(path or name)
    with _LOCK:
        kept = _MEMO.get(memo)
    if kept is not None and _unmoved(kept[0]):
        return kept[1]
    record = None if path is None else _read(path)
    if record is None or not _current(record):
        started = time.time_ns()
        out, inputs = _compute(file, corrected)
        seen = {str(p): _stat(p) for p in inputs}
        record = {
            "code": _code(),
            "inputs": seen,
            "daily": _pack(out.daily),
            "on": _pack(out.on),
            "at_open": _pack(out.at_open),
            "reason": out.reason,
            "detail": out.detail,
            "prices": out.prices,
        }
        record["digest"] = _digest(record)
        # a file written while it was being read: what came out is not kept, the next look reads it again
        if any(said is not None and said[1] >= started for said in seen.values()):
            return _marked(record)
        if path is not None:
            _write(path, record)
    out = _marked(record)
    with _LOCK:
        _MEMO[memo] = (record["inputs"], out)
    return out
