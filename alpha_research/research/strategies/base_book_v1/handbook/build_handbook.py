"""底仓说明书 (G307): a plain-Chinese page about the old base book M-010 (run d8cba4eb), from saved results only.

Two steps, both from the repo root with ``PYTHONPATH=.``:

    python alpha_research/research/strategies/base_book_v1/handbook/build_handbook.py numbers
    python alpha_research/research/strategies/base_book_v1/handbook/build_handbook.py page

``numbers`` reads the saved run (``$IBKR_SHARED_ROOT/data/backtest_runs/d8cba4eb``), the committed component streams of
2026-12-12 (the book without its trend switch) and, from the lake, the total returns of SPY and IEF (60/40 and the
S&P 500), the NBER months, the dollar index, the VIX closes (``storm_vix``) and the ten-year yield (``yield10``), and
writes ``daily.csv.gz`` and ``numbers.json``; what comes from those last two is in ``numbers.json`` only.
The falls of the stock market, the recessions and the storms are those of ``alpha_research/portfolio/bad_times.py``.
``page`` reads those two files only, so it works where the run folder is absent. No backtest, no trial, no ledger row.
Nothing after 2025-09-30 is read.
"""

from __future__ import annotations

import datetime as dt
import gzip
import io
import json
import math
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from alpha_research.portfolio import bad_times as bt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
DAILY = HERE / "daily.csv.gz"
NUMBERS = HERE / "numbers.json"
COMPONENTS = (
    ROOT / "knowledge/studies/2026-12-12_base_book_components/results/daily.csv.gz"
)
USREC = "data_lake/clean/fred/macro/global/native/series_id=USREC/part-000.parquet"
BARS = "data_lake/clean/yfinance/bars/etf_us/1d/symbol={}/part-000.parquet"
RUN_ID = "d8cba4eb"
SESSIONS = 252

PARAMS = {
    "first": "2005-09-02",
    "last": "2025-03-25",
    "no_later_than": "2025-09-30",
    "target_vol": 0.10,
    "z": 1.645,
    "storm_window": 21,
    "storm_lines": [0.15, 0.20, 0.25],
    "storm_line": 0.20,
    "last_before": "2013-06-27",
    "after_from": "2013-06-28",
    "first_month": "2005-10",
    "last_month": "2025-02",
    "need_from": "2006-01-01",
    "need_line": 1.5,
    "fall": bt.FALL,
    "high_sessions": bt.HIGH_SESSIONS,
    #: the first stretch of a fall of the stock market, about a month: the longest the book waits for a rebalance
    "early_sessions": 21,
    #: the same cut at the length of the fall of 2020: how much the answer hangs on where the line is drawn
    "other_cut": 23,
    "vix_line": bt.STORM_LEVEL,
    "vix_pad": bt.STORM_PAD,
    #: the two limits the page quotes; a test holds them to research/factory/factory_config.yaml
    "gross_cap": 1.5,
    "loan_spread": 0.015,
    #: a month "adds" when the five groups hold at least this much more of the book than the month before
    "add_step": 0.10,
    #: the shades of the calendar of joint falls: held less than the first, up to the second, more. For the eye only
    "held_steps": [0.20, 0.50],
    #: 60/40: the parts of SPY and IEF, the same every day, as M-001 of the lineage registry is held on every page (G308)
    "mix": [0.6, 0.4],
    #: a month that ends this close to where it began, as a return, did not fall: SPY in November 2010 is one
    "no_change": 1e-9,
    #: how far the run's own prices of SPY and IEF may lie from the lake's on a day, as a return
    "price_gap": 1e-6,
    #: where a long fall is cut to tell its story, by its peak: the month-ends after which the book sat almost all in
    #: cash, and came back. Picked after looking at the path: a description, not a rule and not a test
    "legs": {
        "2006-05-10": ["2006-06-30", "2007-01-31"],
        "2021-09-15": ["2022-01-31", "2023-01-31"],
    },
    "adds_from": "2023-02",
    #: month-ends at which the recorded run skipped its rebalance (STRATEGY_TRACKER.md, G126)
    "skipped_month_ends": [
        "2006-07",
        "2006-08",
        "2006-09",
        "2006-10",
        "2006-11",
        "2006-12",
        "2007-04",
        "2007-05",
        "2007-06",
        "2007-07",
        "2007-08",
        "2007-09",
        "2008-03",
        "2008-04",
        "2008-05",
        "2012-02",
        "2012-03",
        "2012-04",
    ],
}
#: group -> ETFs, in the order of the page; the cash funds are a group of their own
GROUPS = {
    "equity": ["SPY", "IWM", "EFA", "EEM", "EWJ"],
    "rates": ["SHY", "IEF", "TLT"],
    "inflation": ["TIP"],
    "credit": ["LQD", "HYG", "EMB"],
    "commodity": ["GLD", "SLV", "USO", "CPER", "DBA", "GSG"],
    "cash": ["SGOV", "BIL"],
}
#: left out of "money at risk" when we ask how much must be borrowed
NO_RISK = ("SHY", "SGOV", "BIL")
#: the four books of the page: key -> column of daily.csv.gz holding its total daily return
BOOKS = {"M-010": "replay", "M-001": "r_m001", "M-020": "r_m020", "M-002": "spy_tr"}
#: the same two simple books as the study of 2026-12-12 saved them. Its engine adds the move of the night and of the day
#: where they should be compounded; here only to say how far such a line is off (``other_way.study``)
STUDY = {"M-001": "study_m001", "M-002": "study_m002"}


class FalseSentence(ValueError):
    """A sentence of the page states a direction the numbers do not bear out."""


def claim(holds: bool, sentence: str) -> None:
    if not holds:
        raise FalseSentence(f"the page would say something false: {sentence}")


# --- definitions ------------------------------------------------------------------------------------------------------


def scale_to_vol(excess: pd.Series, target: float = PARAMS["target_vol"]) -> float:
    """The one number that brings a daily series above cash to ``target`` volatility a year."""
    return float(target / (excess.std(ddof=1) * math.sqrt(SESSIONS)))


def falls(r: pd.Series, count: int) -> List[dict]:
    """The deepest falls of the compounded curve of ``r``: peak, low, day the peak is regained, depth."""
    value = (1 + r).cumprod()
    high = value.cummax().clip(lower=1.0)
    under = value < high
    out = []
    for _, spell in value[under].groupby((~under).cumsum()[under]):
        first = value.index.get_loc(spell.index[0])
        last = value.index.get_loc(spell.index[-1])
        low = spell.idxmin()
        out.append(
            {
                "peak": value.index[first - 1] if first else None,
                "low": low,
                "regained": value.index[last + 1] if last + 1 < len(value) else None,
                "depth": float(spell.min() / high[low] - 1),
            }
        )
    return sorted(out, key=lambda f: f["depth"])[:count]


def deepest_fall(r: pd.Series) -> dict:
    return falls(r, 1)[0]


def sharpe_and_depth(r: pd.Series) -> dict:
    """Of returns above cash: the Sharpe ratio a year and the deepest fall."""
    return {
        "sharpe": float(math.sqrt(SESSIONS) * r.mean() / r.std(ddof=1)),
        "depth": deepest_fall(r)["depth"],
    }


def parts_frame(book, groups: Mapping[str, Sequence[str]]) -> pd.DataFrame:
    """Each group's part of the book's return above cash, the trading cost and the whole-share difference.

    ``h = replay - rate = sum(parts) - cost + whole`` on every day. A part is the holding's return, by the review
    engine's arithmetic, less the bill rate on the money it ties up.
    """
    from alpha_research.backtests.reporting.event_study.book import holding_returns

    w = book.weights
    rate = book.cash_rate.reindex(w.index).ffill().fillna(0.0)
    per = holding_returns(book) - w.mul(rate, axis=0)
    named = [t for ts in groups.values() for t in ts]
    left = [t for t in w.columns if t not in named and w[t].abs().max() > 0]
    if left:
        raise ValueError(f"holdings in no group: {left}")
    out = pd.DataFrame(
        {
            f"part_{g}": per.reindex(columns=ts).fillna(0.0).sum(axis=1)
            for g, ts in groups.items()
        }
    )
    paper = book.net.reindex(w.index) - rate
    replay = book.replay.reindex(w.index) - rate
    out["cost"] = out.sum(axis=1) - paper
    out["whole"] = replay - paper
    return out


def year_table(frame: pd.DataFrame, cut_by: Sequence) -> pd.DataFrame:
    """Sums of the daily numbers by calendar year; the years of the dates in ``cut_by`` are marked part years."""
    out = frame.groupby(frame.index.year).sum()
    part = {pd.Timestamp(d).year for d in cut_by}
    out["part_year"] = [y in part for y in out.index]
    return out


def without_best_year(r: pd.Series, cut_by: Sequence) -> dict:
    """A book's best full calendar year (its daily returns added up; the years of ``cut_by`` are cut, so they do not count),
    and its mean a year over all the other days, at the same size.
    """
    by = r.groupby(r.index.year).sum()
    full = by[~by.index.isin({pd.Timestamp(d).year for d in cut_by})]
    best = int(full.idxmax())
    rest = r[r.index.year != best]
    return {
        "year": best,
        "value": float(full[best]),
        "mean": float(rest.mean() * SESSIONS),
    }


def without_best_lead(ours: pd.Series, theirs: pd.Series, cut_by: Sequence) -> dict:
    """The full calendar year in which ``ours`` led ``theirs`` by most, and both means a year over all the other days."""
    lead = (ours - theirs).groupby(ours.index.year).sum()
    full = lead[~lead.index.isin({pd.Timestamp(d).year for d in cut_by})]
    best = int(full.idxmax())
    rest = ours.index.year != best
    return {
        "year": best,
        "lead": float(full[best]),
        "ours": float(ours[rest].mean() * SESSIONS),
        "theirs": float(theirs[rest].mean() * SESSIONS),
    }


def best_years_of_gain(ours: pd.Series, theirs: pd.Series, count: int = 2) -> dict:
    """Where the gain of ``ours`` over ``theirs`` comes from: its ``count`` best calendar years, and all the others."""
    gain = (ours - theirs).groupby(ours.index.year).sum()
    best = gain.nlargest(count).index
    return {
        "years": sorted(int(y) for y in best),
        "best": float(gain[best].sum()),
        "rest": float(gain.drop(best).sum()),
        "rest_a_year": float(
            (ours - theirs)[~ours.index.year.isin(best)].mean() * SESSIONS
        ),
    }


def split_fall(parts: pd.DataFrame, r: pd.Series, peak, low) -> pd.Series:
    """Each column's share of the fall from ``peak`` to ``low``: its daily part at the size the book then had.

    ``parts`` add up to ``r`` every day, so the shares add up to the fall exactly.
    """
    value = (1 + r).cumprod()
    days_in = r.loc[peak:low].index[1:]
    size = value.shift(1).reindex(days_in) / value.loc[peak]
    return parts.reindex(days_in).mul(size, axis=0).sum()


def legs_of(
    parts: pd.DataFrame,
    books: Mapping[str, pd.Series],
    held: pd.Series,
    cuts: Sequence[pd.Timestamp],
) -> List[dict]:
    """A fall cut at ``cuts`` (its peak first, its low last): each piece from its own start, for every book.

    ``held`` is the share of our book in the five groups; a piece shows its average. The parts of a piece add up to the
    book's return over that piece.
    """
    ours = books["M-010"]
    out = []
    for a, b in zip(cuts[:-1], cuts[1:]):
        span = ours.loc[a:b].index[1:]
        split = split_fall(parts, ours, a, b)
        out.append(
            {
                "from": f"{a:%Y-%m-%d}",
                "to": f"{b:%Y-%m-%d}",
                "sessions": len(span),
                **{key: total(x.loc[span]) for key, x in books.items()},
                "held": float(held.loc[span].mean()),
                "by_part": {c: float(split[c]) for c in split.index},
            }
        )
    return out


def adding_months(
    book: pd.Series,
    held: pd.Series,
    first: str,
    last: str,
    step: float = PARAMS["add_step"],
) -> List[dict]:
    """The months from ``first`` to ``last`` in which the book held at least ``step`` more in the five groups than the
    month before, with its return in that month. The holdings change once a month, so a month's average is what it set.
    """
    share = held.groupby(held.index.to_period("M")).mean()
    result = monthly(book)
    rise = share.diff()
    return [
        {
            "month": str(m),
            "before": float(share[m - 1]),
            "held": float(share[m]),
            "value": float(result[m]),
        }
        for m in share.loc[pd.Period(first, "M") : pd.Period(last, "M")].index
        if rise[m] >= step
    ]


def adding_record(
    book: pd.Series, held: pd.Series, first: str, last: str
) -> Dict[str, float]:
    """Every month from ``first`` to ``last``: how often the book lost in the months in which it added, and in the others.

    The check beside a story told about one stretch: is it so in the whole history too?
    """
    span = slice(pd.Period(first, "M"), pd.Period(last, "M"))
    result = monthly(book).loc[span]
    adds = [pd.Period(m["month"], "M") for m in adding_months(book, held, first, last)]
    added = result.index.isin(adds)
    return {
        "months": int(added.sum()),
        "lost": int((result[added] < 0).sum()),
        "mean": float(result[added].mean()),
        "other_months": int((~added).sum()),
        "other_lost": int((result[~added] < 0).sum()),
        "other_mean": float(result[~added].mean()),
    }


def monthly(r: pd.Series) -> pd.Series:
    return (1 + r).groupby(r.index.to_period("M")).prod() - 1


def fell(months: pd.Series) -> pd.Series:
    """Whether each month fell. No change is not a fall (as in ``bad_times.months_all_down``), and what the rounding of
    the product leaves behind is no change: the answer must not hang on the last digit.
    """
    return months < -PARAMS["no_change"]


def month_cells(
    spy: pd.Series, ief: pd.Series, first: str, last: str
) -> Dict[str, pd.Series]:
    """The full months by whether stocks and Treasuries fell: every month is in one of four cells."""
    span = slice(pd.Period(first, "M"), pd.Period(last, "M"))
    s, i = (fell(monthly(x).loc[span]) for x in (spy, ief))
    return {
        "both_up": ~s & ~i,
        "stock_up_bond_down": ~s & i,
        "stock_down_bond_up": s & ~i,
        "both_down": s & i,
    }


def joint_edge(
    books: Mapping[str, pd.Series],
    spy: pd.Series,
    ief: pd.Series,
    first: str,
    last: str,
) -> dict:
    """The months that are no joint fall only because one of the two ended where it began, and the count with them.

    ``flat`` names the one without a change. ``lost`` counts the losing months of the first of ``books``; the points are
    the months' returns added up.
    """
    span = slice(pd.Period(first, "M"), pd.Period(last, "M"))
    moves = {"SPY": monthly(spy).loc[span], "IEF": monthly(ief).loc[span]}
    results = {key: monthly(x).loc[span] for key, x in books.items()}
    wide = (moves["SPY"] <= PARAMS["no_change"]) & (moves["IEF"] <= PARAMS["no_change"])
    edge = wide & ~month_cells(spy, ief, first, last)["both_down"]
    ours = next(iter(books))
    return {
        "list": [
            {
                "month": str(m),
                "flat": [t for t, x in moves.items() if not fell(x)[m]],
                **{key: float(x[m]) for key, x in results.items()},
            }
            for m in edge.index[edge]
        ],
        "with_them": {
            "months": int(wide.sum()),
            "lost": int((results[ours][wide] < 0).sum()),
            **{key: float(x[wide].sum()) for key, x in results.items()},
        },
    }


def split_months(parts: pd.DataFrame, r: pd.Series, months) -> pd.Series:
    """Each column's points in ``months``, every month from its own start: they add up to the sum of the months' returns."""
    out = pd.Series(0.0, index=parts.columns)
    of = r.index.to_period("M")
    for m in months:
        inside = of == m
        size = (1 + r[inside]).cumprod().shift(1, fill_value=1.0)
        out = out + parts[inside].mul(size, axis=0).sum()
    return out


def month_kinds(
    book: pd.Series, spy: pd.Series, ief: pd.Series, first: str, last: str
) -> Dict[str, dict]:
    """The book's full months in the four cells of ``month_cells``."""
    span = slice(pd.Period(first, "M"), pd.Period(last, "M"))
    b = monthly(book).loc[span]
    cells = month_cells(spy, ief, first, last)
    return {
        name: {
            "months": int(m.sum()),
            "mean": float(b[m].mean()) if m.any() else 0.0,
            "lost": int((b[m] < 0).sum()),
            "total": float(b[m].sum()),
        }
        for name, m in cells.items()
    }


def joint_falls(
    books: Mapping[str, pd.Series],
    held: pd.DataFrame,
    spy: pd.Series,
    ief: pd.Series,
    first: str,
    last: str,
) -> dict:
    """The full months in which stocks and Treasuries both fell, one by one, and what the book held when each began.

    A month's holding is bought at the open of its first session, as the month-end before decided, so each column of
    ``held`` is read on that session: for the month itself and, as ``_next``, for the month after it. A joint fall right
    behind another one is "behind", every other joint fall is "first", and the rest of the months are "other". The first
    of ``books`` is ours: ``lost`` counts its losing months. The points of a kind are its months' returns added up.
    """
    both = month_cells(spy, ief, first, last)["both_down"]
    behind = both & both.shift(1, fill_value=False)
    kind = pd.Series("other", index=both.index).mask(both, "first")
    kind = kind.mask(behind, "behind")
    opened = held.groupby(held.index.to_period("M")).first()
    shares = opened.join(opened.shift(-1).add_suffix("_next"))
    results = pd.DataFrame({key: monthly(x) for key, x in books.items()})
    months = shares.join(results).reindex(both.index)
    ours = next(iter(books))
    return {
        "list": [
            {"month": str(m), "kind": kind[m], **{c: float(row[c]) for c in months}}
            for m, row in months[both].iterrows()
        ],
        "kinds": {
            name: {
                "months": len(rows),
                "lost": int((rows[ours] < 0).sum()),
                **{c: float(rows[c].mean()) for c in shares},
                **{key: float(rows[key].sum()) for key in books},
            }
            for name, rows in months.groupby(kind)
        },
    }


def joint_groups(found: Sequence[dict], low: float) -> dict:
    """Of the joint falls: those the book began holding less than ``low`` against the rest, and the year with the most.

    ``crowded`` is the first year with the largest number of them; ``held_later`` is the most the book held at the start
    of any of them but the first, and the points are the months' returns added up.
    """
    light = [m["M-010"] for m in found if m["held"] < low]
    rest = [m["M-010"] for m in found if m["held"] >= low]
    by_year: Dict[str, list] = {}
    for m in found:
        by_year.setdefault(m["month"][:4], []).append(m)
    year = max(sorted(by_year), key=lambda y: len(by_year[y]))
    crowd = by_year[year]
    return {
        "light": {"months": len(light), "mean": float(np.mean(light))},
        "rest": {"months": len(rest), "mean": float(np.mean(rest))},
        "crowded": {
            "year": int(year),
            "months": len(crowd),
            "held_later": max(m["held"] for m in crowd[1:]),
            **{b: float(sum(m[b] for m in crowd)) for b in ("M-010", "M-001")},
        },
    }


def joint_days(
    books: Mapping[str, pd.Series], spy: pd.Series, ief: pd.Series
) -> Dict[str, float]:
    """The sessions on which stocks and Treasuries both closed lower: how many, on how many ours lost, points of each."""
    both = (spy < 0) & (ief < 0)
    ours = next(iter(books))
    return {
        "days": int(both.sum()),
        "lost": int((books[ours][both] < 0).sum()),
        **{key: float(x[both].sum()) for key, x in books.items()},
    }


def storm_vol(spy: pd.Series, window: int = PARAMS["storm_window"]) -> pd.Series:
    """SPY's last ``window`` daily returns, the day's own included: their standard deviation a year."""
    return spy.rolling(window).std(ddof=1) * math.sqrt(SESSIONS)


def early_and_late(
    books: Mapping[str, pd.Series],
    stretch: pd.DatetimeIndex,
    changes: pd.Series,
    count: int = PARAMS["early_sessions"],
) -> dict:
    """A fall of the stock market cut twice: after its first ``count`` sessions, and those again at the first session on
    which new month-end holdings are in the book (``changes``). Daily returns are added up, so the pieces add up.
    """
    early, later = stretch[:count], stretch[count:]
    turned = changes.reindex(early).to_numpy(dtype=bool)
    at = int(np.argmax(turned)) if turned.any() else len(early)
    return {
        "first_change": at + 1 if turned.any() else None,
        **{
            key: {
                "early": float(x.reindex(early).sum()),
                "before": float(x.reindex(early[:at]).sum()),
                "after": float(x.reindex(early[at:]).sum()),
                "later": float(x.reindex(later).sum()),
            }
            for key, x in books.items()
        },
    }


def cut_totals(cuts: Sequence[dict], ours: str, theirs: str) -> dict:
    """The pieces of every fall added up, book by book; and in how many falls ``ours`` lost less at the start."""
    books = [key for key in cuts[0] if key != "first_change"]
    return {
        "better_early": sum(c[ours]["early"] > c[theirs]["early"] for c in cuts),
        **{
            key: {piece: sum(c[key][piece] for c in cuts) for piece in cuts[0][key]}
            for key in books
        },
    }


def other_cuts(
    books: Mapping[str, pd.Series],
    falls: Sequence[pd.DatetimeIndex],
    ours: str,
    theirs: str,
    count: int = PARAMS["early_sessions"],
    other: int = PARAMS["other_cut"],
) -> dict:
    """How much the split of the falls hangs on where they are cut: the widest gap between the two books over the cuts
    after 1, 2, ... ``count`` sessions, both sums at another cut, and in how many of the falls that last longer than
    ``count`` sessions ``ours`` did better after it.
    """

    def start(key: str, n: int) -> float:
        return float(sum(books[key].reindex(f[:n]).sum() for f in falls))

    rests = [f[count:] for f in falls if len(f) > count]
    return {
        "widest": max(
            abs(start(ours, n) - start(theirs, n)) for n in range(1, count + 1)
        ),
        "at": {
            "sessions": other,
            ours: start(ours, other),
            theirs: start(theirs, other),
        },
        "longer": len(rests),
        "better_later": int(
            sum(
                books[ours].reindex(f).sum() > books[theirs].reindex(f).sum()
                for f in rests
            )
        ),
    }


def holding_changes(
    index: pd.DatetimeIndex, month_ends: Sequence[str] = PARAMS["skipped_month_ends"]
) -> pd.Series:
    """True on the sessions on which new month-end holdings are in the book: a month's first, unless its rebalance was
    skipped. The first session of the data counts as no change."""
    month = index.to_period("M")
    new = np.r_[False, month[1:] != month[:-1]]
    return pd.Series(new, index=index) & ~stale_sessions(index, month_ends)


def still_open(level: pd.Series, low, window: int = PARAMS["high_sessions"]) -> bool:
    """Whether no close after ``low`` is again the highest of ``window`` sessions: the fall is not over yet."""
    top = level.rolling(window, min_periods=1).max()
    return not bool((level >= top).loc[low:].iloc[1:].any())


def finished_falls(
    level: pd.Series,
) -> Tuple[List[pd.DatetimeIndex], Optional[pd.DatetimeIndex]]:
    """The falls of the stock market, and apart from them the one still open where the data end: its low is not known
    yet, and a fall the book does not cover in full counts nowhere.
    """
    found = bt.crashes(level)
    if found and still_open(level, found[-1][-1]):
        return found[:-1], found[-1]
    return found, None


def daily_mix(returns: pd.DataFrame, mix: Sequence[float]) -> pd.Series:
    """Daily returns of funds held in the proportions ``mix`` on every day, before costs."""
    return returns.mul(list(mix)).sum(axis=1)


def moved_a_year(returns: pd.DataFrame, mix: Sequence[float]) -> float:
    """What is sold and bought a year, as a part of the book, to bring the funds back to ``mix`` once a month."""
    moved, months = 0.0, [m for _, m in returns.groupby(returns.index.to_period("M"))]
    for month in months[:-1]:
        value = (1 + month).prod() * list(mix)
        moved += float((value / value.sum() - list(mix)).abs().sum())
    return moved * SESSIONS / len(returns)


def monthly_mix(returns: pd.DataFrame, mix: Sequence[float]) -> pd.Series:
    """Daily returns of funds held in the proportions ``mix`` at each month's start and left alone in it, before costs."""
    out = []
    for _, month in returns.groupby(returns.index.to_period("M")):
        value = (1 + month).cumprod().mul(list(mix)).sum(axis=1)
        out.append(value / value.shift(1, fill_value=1.0) - 1)
    return pd.concat(out)


def recession_stretches(flag: pd.Series) -> List[pd.DatetimeIndex]:
    """The recessions, from the flag every session carries (1 in a month the NBER dates as one)."""
    month = flag.groupby(flag.index.to_period("M")).last()
    return bt.recessions(
        pd.Series(month.to_numpy(), month.index.to_timestamp()), flag.index
    )


#: where a session of a storm stands: before a close above the line, such a close itself, after one, between two
STAGES = ("before", "high", "after", "between")


def storm_stages(
    vix: pd.Series,
    sessions: pd.DatetimeIndex,
    line: float = PARAMS["vix_line"],
    pad: int = PARAMS["vix_pad"],
) -> pd.Series:
    """The sessions of the storms (``bad_times.storms``), each with its stage ("" outside): ``pad`` sessions before a
    close above ``line``, that close, ``pad`` sessions after it, or both after one and before the next.
    """
    high = (vix.reindex(sessions) > line).to_numpy()
    before, after = np.zeros(len(high), dtype=bool), np.zeros(len(high), dtype=bool)
    for i in np.flatnonzero(high):
        before[max(0, i - pad) : i] = True
        after[i + 1 : i + pad + 1] = True
    stage = np.select(
        [high, before & after, before, after],
        ["high", "between", "before", "after"],
        default="",
    )
    return pd.Series(stage, index=sessions)


def stage_sums(
    books: Mapping[str, pd.Series], stages: pd.Series, seen: pd.Series
) -> Dict[str, dict]:
    """By stage, over the sessions the other storm rule has not marked (``seen``): each book's daily returns added up
    (added, not compounded, so that the stages add up).
    """
    return {
        stage: {
            key: float(x[(stages == stage) & ~seen].sum()) for key, x in books.items()
        }
        for stage in STAGES
    }


def whole_runs(marked: pd.Series) -> pd.Series:
    """The marked sessions without a run that touches the first or the last session: where it began or ended is not in
    the data, and a stretch the book does not cover in full counts nowhere."""
    run = (marked != marked.shift()).cumsum()
    return marked & ~run.isin([run.iloc[0], run.iloc[-1]])


def total(x: pd.Series) -> float:
    return float((1 + x).prod() - 1)


def part_of(
    book: pd.Series, inside: pd.DatetimeIndex, stretches: Sequence[pd.DatetimeIndex]
) -> dict:
    """The share of ``inside`` that lies in ``stretches``, and the book's daily returns added up on it and on the rest.

    Rounded once, here, to the whole points the page prints: a second rounding on the page could move a number by one.
    """
    here = inside.isin([day for s in stretches for day in s])
    return {
        "share": round(float(here.mean()), 2),
        "here": round(float(book.loc[inside[here]].sum()), 2),
        "rest": round(float(book.loc[inside[~here]].sum()), 2),
    }


def two_sides(
    books: Mapping[str, pd.Series], inside: pd.DatetimeIndex, outside: pd.DatetimeIndex
) -> dict:
    """Share of the sessions inside, and each book's total over all of them and over all those outside (never a yearly
    rate). A session in neither counts nowhere."""
    return {
        "share": len(inside) / (len(inside) + len(outside)),
        "books": {
            key: {"inside": total(x.loc[inside]), "outside": total(x.loc[outside])}
            for key, x in books.items()
        },
    }


def stale_sessions(
    index: pd.DatetimeIndex, month_ends: Sequence[str] = PARAMS["skipped_month_ends"]
) -> pd.Series:
    """True on the sessions of the month after a skipped month-end: the book then held the month before's target."""
    stale = [pd.Period(m, "M") + 1 for m in month_ends]
    return pd.Series(index.to_period("M").isin(stale), index=index)


def skipped_between(
    peak: pd.Timestamp,
    end: pd.Timestamp,
    index: pd.DatetimeIndex,
    month_ends: Sequence[str] = PARAMS["skipped_month_ends"],
) -> int:
    """How many skipped month-ends (the month's last session) lie after ``peak`` and no later than ``end``."""
    last = pd.Series(index, index=index).groupby(index.to_period("M")).last()
    days_ = [last.get(pd.Period(m, "M")) for m in month_ends]
    return sum(d is not None and peak < d <= end for d in days_)


def share_of_days(part_of: pd.Series, h: pd.Series, peak, low) -> Tuple[float, float]:
    """Points of the move from ``peak`` to ``low`` earned on the sessions marked in ``part_of``, and their share of it."""
    value = (1 + h).cumprod()
    daily_points = split_fall(
        h.to_frame("h"), h, peak, low
    )  # checks the same arithmetic as the split by part
    inside = h.loc[peak:low].index[1:]
    points = float(
        (h.reindex(inside) * value.shift(1).reindex(inside) / value.loc[peak])[
            part_of.reindex(inside)
        ].sum()
    )
    return points, points / float(daily_points["h"])


def all_three_down(
    book: pd.Series,
    spy: pd.Series,
    ief: pd.Series,
    usd_fell: pd.Series,
    first: str,
    last: str,
) -> dict:
    """The book's months in which stocks, Treasuries and the broad dollar index all fell, where the dollar is known."""
    span_ = slice(pd.Period(first, "M"), pd.Period(last, "M"))
    b, s, i = (monthly(x).loc[span_] for x in (book, spy, ief))
    usd = usd_fell.groupby(usd_fell.index.to_period("M")).last().loc[span_]
    known = usd >= 0
    hit = known & fell(s) & fell(i) & (usd == 1)
    return {
        "months": int(hit.sum()),
        "mean": float(b[hit].mean()) if hit.any() else 0.0,
        "lost": int((b[hit] < 0).sum()),
        "total": float(b[hit].sum()),
        "from": str(usd[known].index[0]),
    }


def nw_se(x: pd.Series, lags: int) -> float:
    """Newey-West standard error of the mean of ``x`` (Bartlett weights, no small-sample correction)."""
    d = np.asarray(x, dtype=float) - float(np.mean(x))
    n = len(d)
    s = float(d @ d) / n
    for lag in range(1, lags + 1):
        s += 2 * (1 - lag / (lags + 1)) * float(d[lag:] @ d[:-lag]) / n
    return math.sqrt(s / n)


def red_line(x: pd.Series, lags: int, z: float = PARAMS["z"]) -> dict:
    """Average a year, its error, the line luck beats one time in twenty, and the ninety per cent range."""
    mean, se = float(SESSIONS * x.mean()), SESSIONS * nw_se(x, lags)
    return {
        "mean": mean,
        "se": se,
        "line": z * se,
        "low": mean - z * se,
        "high": mean + z * se,
        "t": mean / se,
        "lags": lags,
    }


def leverage_need(
    risk_money: pd.Series, k: float, line: float = PARAMS["need_line"]
) -> dict:
    """What 10% volatility asks for: ``k`` times the money in risky funds, and what is borrowed above all of it."""
    need = k * risk_money
    return {
        "mean": float(need.mean()),
        "median": float(need.median()),
        "max": float(need.max()),
        "share_above": float((need > line).mean()),
        "borrowed_mean": float((need - 1).clip(lower=0).mean()),
    }


def before_after(x: pd.Series, last_before: str) -> dict:
    cut = pd.Timestamp(last_before)
    return {
        "before": float(SESSIONS * x[x.index <= cut].mean()),
        "after": float(SESSIONS * x[x.index > cut].mean()),
    }


# --- the saved results -> daily.csv.gz --------------------------------------------------------------------------------


def shared_root() -> Path:
    return Path(os.environ.get("IBKR_SHARED_ROOT") or ROOT)


def total_return(root: Path, ticker: str) -> pd.Series:
    """A fund's return from close to close with its dividends, on every session of the lake."""
    d = pd.read_parquet(
        root / BARS.format(ticker), columns=["session_date", "ret_total"]
    )
    r = d.set_index(pd.DatetimeIndex(pd.to_datetime(d["session_date"])))["ret_total"]
    return r.astype(float).sort_index().loc[: PARAMS["no_later_than"]]


def same_prices(own: pd.Series, lake: pd.Series, name: str) -> pd.Series:
    """The lake's returns, once the run's own say the same on each of its days."""
    gap = float((own - lake.reindex(own.index)).abs().max(skipna=False))
    if not gap <= PARAMS["price_gap"]:
        raise ValueError(f"{name}: the run's prices and the lake's differ by {gap:.1e}")
    return lake


def load_daily() -> pd.DataFrame:
    from alpha_research.backtests.reporting.event_study import load_run

    root = shared_root()
    book = load_run(root / "data/backtest_runs" / RUN_ID)
    last = pd.Timestamp(PARAMS["last"])
    days = book.net.loc[PARAMS["first"] : last].index
    parts = parts_frame(book, GROUPS).reindex(days)
    rf = book.cash_rate.reindex(days).ffill()
    comps = pd.read_csv(COMPONENTS, index_col="date", parse_dates=True)
    comps = comps.loc[:last].reindex(days)
    spy, ief = (
        same_prices(
            book.prices[t].pct_change(fill_method=None).reindex(days),
            total_return(root, t),
            t,
        )
        for t in ("SPY", "IEF")
    )
    rec = pd.read_parquet(root / USREC)
    rec = rec[rec["date"] <= pd.Timestamp(PARAMS["no_later_than"])]
    months = set(pd.to_datetime(rec.loc[rec["value"] == 1, "date"]).dt.to_period("M"))
    out = pd.DataFrame(index=days)
    out["replay"] = book.replay.reindex(days)
    out["paper"] = book.net.reindex(days)
    out["rf"] = rf
    out["td"] = comps["TD"]
    out["r_m020"] = comps["none"]
    out["study_m001"] = comps["60/40"]
    out["study_m002"] = comps["SPY"]
    out["cash"] = comps["cash"]
    out = out.join(parts)
    out["spy_tr"] = spy.reindex(days)
    out["ief_tr"] = ief.reindex(days)
    out["r_m001"] = daily_mix(out[["spy_tr", "ief_tr"]], PARAMS["mix"])
    out["spy_vol21"] = storm_vol(spy).reindex(days)
    out["recession"] = [int(d.to_period("M") in months) for d in days]
    out["usd_fell"] = (
        dollar_fell(root).reindex(days.to_period("M")).fillna(-1).astype(int).to_numpy()
    )
    weights = book.weights.reindex(days)
    for ticker in weights.columns:
        out[f"w_{ticker}"] = weights[ticker]
    if out.isna().any().any():
        raise ValueError(
            f"a value is missing in: {list(out.columns[out.isna().any()])}"
        )
    out.index.name = "date"
    return out


def _fred(root: Path, series: str, by_release: bool = False) -> pd.Series:
    d = pd.read_parquet(
        root
        / f"data_lake/clean/fred/macro/global/native/series_id={series}/part-000.parquet"
    )
    values = (
        pd.Series(
            d["value"].astype(float).to_numpy(),
            pd.DatetimeIndex(pd.to_datetime(d["date"])),
        )
        .dropna()
        .sort_index()
    )
    if by_release:
        from alpha_research.quant_data import pit

        values.index = pit.available_dates(series, values.index)
    values = values.loc[: PARAMS["no_later_than"]]
    return values[~values.index.duplicated(keep="last")]


def dollar_fell(root: Path) -> pd.Series:
    """By calendar month: 1 if the broad dollar index, by its release date, ended below the month before's end, else 0."""
    usd = _fred(root, "DTWEXBGS", by_release=True)
    last = usd.groupby(usd.index.to_period("M")).last()
    before = last.reindex(last.index - 1).to_numpy()
    return pd.Series((last.to_numpy() < before).astype(int), index=last.index)[
        ~np.isnan(before)
    ]


def market_level(root: Path) -> pd.Series:
    """SPY with its dividends on every session of the lake: the market's own calendar, not the book's."""
    return (1 + total_return(root, "SPY").fillna(0)).cumprod()


def check_the_stretches(
    numbers: dict, book: pd.DatetimeIndex, level: pd.Series, usrec: pd.Series
) -> None:
    """The page works its falls and recessions out on the days of the book. On the market's own calendar, which starts
    earlier and ends later, the shared rule must give the same ones, each covered by the book in full.
    """
    sessions = level.index

    def full(stretches):
        """The stretches of which the book has every session, as (last session before, last session, how many)."""
        return [
            (_day(sessions[sessions.get_loc(s[0]) - 1]), _day(s[-1]), len(s))
            for s in stretches
            if s.isin(book).all()
        ]

    here = [(c["start"], c["end"], c["sessions"]) for c in numbers["crashes"]]
    if full(bt.crashes(level)) != here:
        raise ValueError("the falls are not those of the market's own calendar")
    here = [
        (
            _day(sessions[sessions.get_loc(pd.Timestamp(r["first"])) - 1]),
            r["last"],
            r["sessions"],
        )
        for r in numbers["recession"]
    ]
    if full(bt.recessions(usrec, sessions)) != here:
        raise ValueError("the recessions are not those of the market's own calendar")


def vix_storm_block(daily: pd.DataFrame, root: Path) -> dict:
    """The storms by the VIX. No value, flag or date leaves this function and no number of days, only rounded results
    and rounded shares of the days: exact ones would give away when the last storm began.

    A storm of which the book has only a part counts on neither side (``left_out``: how many). ``only_here`` holds the
    sessions inside that the volatility rule does not mark (``only_share`` of all days): why the two rules disagree.
    ``first_days``: how much of the inside are first sessions of a fall of the stock market, and the old book's daily
    returns added up on them and on the rest.
    """

    def coarse(table: Mapping[str, Mapping[str, float]]) -> Dict[str, dict]:
        """To a tenth of a point, as the page prints it."""
        return {a: {b: round(v, 3) for b, v in row.items()} for a, row in table.items()}

    sessions, vix = market_level(root).index, _fred(root, "VIXCLS")
    if not daily.index.isin(sessions).all():
        raise ValueError("a session of the page is not on the SPY calendar")
    inside, outside, part = bt.inside_outside(
        daily.index, bt.storms(vix, sessions), sessions
    )
    stages = storm_stages(vix, sessions).reindex(daily.index)
    if stages.loc[inside].eq("").any() or stages.loc[outside].ne("").any():
        raise ValueError("the stages do not cover the days of the rule")
    k = {key: scale_to_vol(excess_of(daily, key)) for key in BOOKS}
    books = {key: excess_of(daily, key) * k[key] for key in BOOKS}
    seen = daily["spy_vol21"] > PARAMS["storm_line"]
    sides = two_sides(books, inside, outside)
    falls, _ = finished_falls((1 + daily["spy_tr"]).cumprod())
    starts = [f[: PARAMS["early_sessions"]] for f in falls]
    within = stages.where(stages.index.isin(inside), "")
    return {
        "share": round(sides["share"], 2),
        "books": coarse(sides["books"]),
        "left_out": len(part),
        "first_days": part_of(books["M-010"], inside, starts),
        "only_share": round(float((within.ne("") & ~seen).mean()), 2),
        "only_here": coarse(stage_sums(books, within, seen)),
    }


def yields_at(numbers: dict, root: Path) -> Dict[str, float]:
    """The ten-year Treasury yield (FRED DGS10, percent) at the start and the end of every piece of a fall that is cut."""
    ten = _fred(root, "DGS10")
    days_ = {
        leg[end]
        for f in numbers["falls"]
        for leg in f.get("legs", [])
        for end in ("from", "to")
    }
    return {d: float(ten.loc[:d].iloc[-1]) for d in sorted(days_)}


def write_daily(frame: pd.DataFrame, path: Path = DAILY) -> None:
    text = frame.to_csv(date_format="%Y-%m-%d", lineterminator="\n")
    raw = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as zipped:
        zipped.write(text.encode("utf-8"))
    path.write_bytes(raw.getvalue())


def read_daily(path: Path = DAILY) -> pd.DataFrame:
    return pd.read_csv(path, index_col="date", parse_dates=True)


# --- daily.csv.gz -> numbers.json ------------------------------------------------------------------------------------


def _day(d) -> Optional[str]:
    return None if d is None else f"{pd.Timestamp(d):%Y-%m-%d}"


def excess_of(daily: pd.DataFrame, key: str) -> pd.Series:
    """A book's daily return above cash, as saved (not scaled)."""
    return daily[BOOKS[key]] - (daily["rf"] if key == "M-010" else daily["cash"])


def scaled_parts(daily: pd.DataFrame, k: float) -> pd.DataFrame:
    """The parts of M-010 at ``k``: the groups, the cost (negative) and the whole-share difference."""
    out = daily[[f"part_{g}" for g in GROUPS]].rename(columns=lambda c: c[5:])
    out["cost"] = -daily["cost"]
    out["whole"] = daily["whole"]
    return out * k


def compute(daily: pd.DataFrame, made_on: str) -> dict:
    """Every number the page prints, from the daily file alone."""
    from alpha_research.backtests.stats.spanning import newey_west_lags

    n = len(daily)
    ex = {key: excess_of(daily, key) for key in BOOKS}
    k = {key: scale_to_vol(x) for key, x in ex.items()}
    at10 = {key: ex[key] * k[key] for key in BOOKS}
    lags = newey_west_lags(n)
    out: dict = {
        "made_on": made_on,
        "run_id": RUN_ID,
        "first": _day(daily.index[0]),
        "last": _day(daily.index[-1]),
        "days": n,
        "params": PARAMS,
    }

    books = {}
    for key, x in at10.items():
        fall = deepest_fall(x)
        books[key] = {
            "k": k[key],
            "mean": float(SESSIONS * x.mean()),
            "vol": float(x.std(ddof=1) * math.sqrt(SESSIONS)),
            "sharpe": float(SESSIONS * x.mean() / PARAMS["target_vol"]),
            "depth": fall["depth"],
            "peak": _day(fall["peak"]),
            "low": _day(fall["low"]),
            "cagr": float((1 + x).prod() ** (SESSIONS / n) - 1),
            "grew": float((1 + x).prod()),
            **before_after(x, PARAMS["last_before"]),
        }
    out["books"] = books

    h = at10["M-010"]
    parts = scaled_parts(daily, k["M-010"])
    out["identity_gap"] = float(
        (parts.sum(axis=1) / k["M-010"] - ex["M-010"]).abs().max()
    )
    out["parts"] = {c: float(SESSIONS * parts[c].mean()) for c in parts}

    years = year_table(
        parts.assign(
            book=h, m002=at10["M-002"], m001=at10["M-001"], m020=at10["M-020"]
        ),
        (daily.index[0], daily.index[-1]),
    )
    out["years"] = [
        {
            "year": int(y),
            **{c: float(row[c]) for c in years.columns if c != "part_year"},
            "part_year": bool(row["part_year"]),
        }
        for y, row in years.iterrows()
    ]
    out["without_best"] = {
        key: without_best_year(x, (daily.index[0], daily.index[-1]))
        for key, x in at10.items()
    }
    out["without_lead"] = without_best_lead(
        h, at10["M-001"], (daily.index[0], daily.index[-1])
    )
    out["switch_years"] = best_years_of_gain(h, at10["M-020"])

    groups_w = {g: daily.reindex(columns=[f"w_{t}" for t in ts]).sum(axis=1) for g, ts in GROUPS.items()}  # fmt: skip
    gross = sum(groups_w.values())
    five = gross - groups_w["cash"]
    out["held"] = {
        **{g: float(w.mean()) for g, w in groups_w.items()},
        "gross": float(gross.mean()),
        "gross_max": float(gross.max()),
        "funds": sum(len(v) for g, v in GROUPS.items() if g != "cash"),
        "cash_funds": len(GROUPS["cash"]),
    }

    value = (1 + h).cumprod()
    three = []
    for f in falls(h, 3):
        peak, low = f["peak"], f["low"]
        span = h.loc[peak:low].index[1:]
        split = split_fall(parts, h, peak, low)
        worst = None
        if (low - peak).days > 365:
            m = monthly(h.loc[span])
            worst = {
                "month": str(m.idxmin()),
                "value": float(m.min()),
                # the month of the high counts from the day after it, so it is not that whole month's return
                "after_peak": bool(m.idxmin() == peak.to_period("M")),
            }
        end = f["regained"] if f["regained"] is not None else h.index[-1]
        three.append(
            {
                "peak": _day(peak),
                "low": _day(low),
                "regained": _day(f["regained"]),
                "depth": f["depth"],
                "sessions_down": len(span),
                "calendar_days": int((low - peak).days),
                "sessions_back": None
                if f["regained"] is None
                else len(h.loc[low : f["regained"]]) - 1,
                "shown_to": _day(end),
                "by_part": {c: float(split[c]) for c in split.index},
                "split_gap": float(
                    split.sum() - (value.loc[low] / value.loc[peak] - 1)
                ),
                **{
                    key: total(at10[key].loc[span])
                    for key in ("M-001", "M-020", "M-002")
                },
                "skipped_to_low": skipped_between(peak, low, daily.index),
                "skipped_to_regained": skipped_between(peak, end, daily.index),
                "worst_month": worst,
                "held_peak": {g: float(w.loc[peak]) for g, w in groups_w.items()},
            }
        )
        inner = PARAMS["legs"].get(_day(peak))
        if inner:
            three[-1]["legs"] = legs_of(
                parts, at10, five, [peak, *map(pd.Timestamp, inner), low]
            )
        if inner and _day(low)[:7] > PARAMS["adds_from"]:
            three[-1]["adds"] = adding_months(
                h, five, PARAMS["adds_from"], _day(low)[:7]
            )
    out["falls"] = three
    out["adds_ever"] = adding_record(
        h, five, PARAMS["first_month"], PARAMS["last_month"]
    )

    level = (1 + daily["spy_tr"]).cumprod()
    stale, changes = stale_sessions(daily.index), holding_changes(daily.index)
    whole_falls, unfinished = finished_falls(level)
    found = []
    for stretch in whole_falls:
        peak = daily.index[daily.index.get_loc(stretch[0]) - 1]
        points, share = share_of_days(stale, h, peak, stretch[-1])
        cut = early_and_late(at10, stretch, changes)
        turn = cut["first_change"]
        found.append(
            {
                "start": _day(peak),
                "end": _day(stretch[-1]),
                "sessions": len(stretch),
                **{key: total(at10[key].reindex(stretch)) for key in BOOKS},
                "stale_sessions": int(stale.reindex(stretch).sum()),
                "stale_points": points,
                "stale_share": share,
                "cut": cut,
                # what the book held, at 10% volatility, before and after its first rebalance inside the fall
                "held_change": None
                if turn is None
                else {
                    "day": _day(stretch[turn - 1]),
                    **{
                        side: {
                            g: float(k["M-010"] * w.iloc[at])
                            for g, w in groups_w.items()
                        }
                        for side, at in (
                            ("before", daily.index.get_loc(stretch[turn - 1]) - 1),
                            ("after", daily.index.get_loc(stretch[turn - 1])),
                        )
                    },
                },
            }
        )
    out["crashes"] = found
    # the high of the fall that the data end in the middle of; it is in no table and no sum
    out["crash_unfinished"] = (
        None
        if unfinished is None
        else _day(daily.index[daily.index.get_loc(unfinished[0]) - 1])
    )
    out["crash_cut"] = cut_totals([c["cut"] for c in found], "M-010", "M-001")
    out["crash_lines"] = other_cuts(at10, whole_falls, "M-010", "M-001")

    out["months"] = {
        key: month_kinds(
            x,
            daily["spy_tr"],
            daily["ief_tr"],
            PARAMS["first_month"],
            PARAMS["last_month"],
        )
        for key, x in at10.items()
    }
    for key, x in at10.items():
        out["months"][key]["all_three_down"] = all_three_down(
            x,
            daily["spy_tr"],
            daily["ief_tr"],
            daily["usd_fell"],
            PARAMS["first_month"],
            PARAMS["last_month"],
        )
    whole_months = slice(
        pd.Period(PARAMS["first_month"]), pd.Period(PARAMS["last_month"])
    )
    m = monthly(h).loc[whole_months]
    out["corr_months"] = float(m.corr(monthly(at10["M-001"]).loc[whole_months]))
    both = out["months"]["M-010"]["both_down"]
    out["other_months"] = {
        "months": int(len(m) - both["months"]),
        "total": float(m.sum() - both["total"]),
        "mean": float((m.sum() - both["total"]) / (len(m) - both["months"])),
        "all_months": int(len(m)),
    }
    cells = month_cells(
        daily["spy_tr"], daily["ief_tr"], PARAMS["first_month"], PARAMS["last_month"]
    )
    out["month_parts"] = {
        name: {
            c: float(v) for c, v in split_months(parts, h, marked[marked].index).items()
        }
        for name, marked in cells.items()
    }

    out["storm"] = {}
    for line in PARAMS["storm_lines"]:
        marked = daily["spy_vol21"] > line
        kept = whole_runs(marked)
        out["storm"][f"{line:.2f}"] = {
            **two_sides(at10, daily.index[kept], daily.index[~marked]),
            "cut": int((marked & ~kept).sum()),
        }
    out["recession"] = [
        {
            "first": _day(stretch[0]),
            "last": _day(stretch[-1]),
            "sessions": len(stretch),
            **{key: total(at10[key].reindex(stretch)) for key in BOOKS},
        }
        for stretch in recession_stretches(daily["recession"])
    ]

    out["sure"] = {
        "M-010": red_line(h, lags),
        "minus_M-001": red_line(h - at10["M-001"], lags),
        "minus_M-020": red_line(h - at10["M-020"], lags),
    }
    risky = daily[[f"w_{t}" for g, ts in GROUPS.items() for t in ts if t not in NO_RISK]].sum(axis=1)  # fmt: skip
    pair = {key: at10[key] for key in ("M-010", "M-001")}
    out["joint"] = {
        **joint_falls(
            pair,
            pd.DataFrame({"held": risky, "with_short": five}),
            daily["spy_tr"],
            daily["ief_tr"],
            PARAMS["first_month"],
            PARAMS["last_month"],
        ),
        "days": joint_days(pair, daily["spy_tr"], daily["ief_tr"]),
        "edge": joint_edge(
            pair,
            daily["spy_tr"],
            daily["ief_tr"],
            PARAMS["first_month"],
            PARAMS["last_month"],
        ),
    }
    out["joint"].update(joint_groups(out["joint"]["list"], PARAMS["held_steps"][0]))
    out["need"] = leverage_need(risky.loc[PARAMS["need_from"] :], k["M-010"])
    # the same with the short Treasuries (SHY) held on borrowed money too
    out["need"]["with_short"] = leverage_need(
        five.loc[PARAMS["need_from"] :], k["M-010"]
    )
    # what the loan costs a year when it is dearer than a Treasury bill by the spread of the repo's cost model
    out["need"]["loan_cost"] = PARAMS["loan_spread"] * out["need"]["borrowed_mean"]
    # the book on paper, the way the other three are booked; the page's own numbers for it are whole shares
    paper = daily["paper"] - daily["rf"]
    paper10 = paper * scale_to_vol(paper)
    out["paper"] = {
        **sharpe_and_depth(paper10),
        **{
            f"minus_{key}": float(SESSIONS * (paper10 - at10[key]).mean())
            for key in ("M-001", "M-020")
        },
        "gap_to_components_td": float((daily["paper"] - daily["td"]).abs().max()),
    }

    # 60/40 put back once a month, as a person would hold it; and the two simple books as the study of 2026-12-12 saved them
    def shown(r: pd.Series) -> dict:
        x = r - daily["cash"]
        return sharpe_and_depth(x * scale_to_vol(x))

    funds = daily[["spy_tr", "ief_tr"]]
    out["other_way"] = {
        "monthly": {
            **shown(monthly_mix(funds, PARAMS["mix"])),
            "moved": moved_a_year(funds, PARAMS["mix"]),
        },
        "study": {key: shown(daily[column]) for key, column in STUDY.items()},
    }
    # how often a calendar year lands within ten points of the average, for the plain meaning of "10% volatility"
    whole = [y["book"] for y in out["years"] if not y["part_year"]]
    out["years_within"] = float(
        np.mean(
            [abs(v - books["M-010"]["mean"]) <= PARAMS["target_vol"] for v in whole]
        )
    )
    return out


def build_page(numbers: dict, daily: pd.DataFrame) -> str:
    spec_path = HERE / "handbook_page.py"
    import importlib.util

    spec = importlib.util.spec_from_file_location("handbook_page", spec_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.page(numbers, daily, SimpleNamespace(**globals()))


def main(argv: Optional[Sequence[str]] = None) -> int:
    step = (list(sys.argv[1:] if argv is None else argv) or [""])[0]
    if step == "numbers":
        write_daily(load_daily())
        made_on = dt.date.today().isoformat()
        daily = read_daily()
        numbers = compute(daily, made_on)
        check_the_stretches(
            numbers,
            daily.index,
            market_level(shared_root()),
            _fred(shared_root(), "USREC"),
        )
        numbers["storm_vix"] = vix_storm_block(daily, shared_root())
        numbers["yield10"] = yields_at(numbers, shared_root())
        NUMBERS.write_text(
            json.dumps(numbers, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"wrote {DAILY.name} and {NUMBERS.name}")
        return 0
    if step == "page":
        numbers = json.loads(NUMBERS.read_text(encoding="utf-8"))
        text = build_page(numbers, read_daily())
        out = HERE / f"{numbers['made_on']}_IDEA-037_底仓说明书_复核.html"
        out.write_text(text, encoding="utf-8")
        print(f"wrote {out}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
