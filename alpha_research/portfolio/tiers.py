"""Three tiers of a saved strategy (G308): does it beat simply holding what it trades, and if not, does it at least
help beside the base book?

Pure functions: daily returns in, numbers out; no file is read here. Every series is a saved daily return ABOVE CASH,
after costs, and nothing after :data:`END` is used. The cut-offs are lines that stood before: the red line 1.645 of
G306, and the basket page's own rule for a book that helps (``portfolio.basket.three_ticks``), whose answers the caller
hands to :func:`tier`. The tiers are a description, not a gate: no card's result moves and nothing enters the pool.

A standing rule since 2026-12-28 (owner decision DX219): every strategy with a saved daily series gets its tier by
script, a new one too. The cut-offs were written before the first list was seen and are never moved for a list.

* **第一档** (:func:`answers`, all three): it earned more a year than its trivial portfolio; the intercept of its daily
  return on that portfolio's has a t of at least :data:`RED_LINE` (``spanning_alpha``, Newey-West); its deepest fall is
  no deeper. Both are scaled by one constant each to :data:`TARGET` volatility over the days they share.
* **第二档**: not tier 1, and all three ticks of the basket page.
* **第三档**: the rest.

:func:`trivial_of` is the one place that says what the trivial portfolio of a book is, from what the book may hold and
never from a return. "Held all the time" is meant as written: the equal-weight book a screen saved holds a thing only on
the days it has a score for it, so it carries part of the signal's own timing and is not used. A caller builds the equal
shares from the daily returns of the things.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from alpha_research.backtests.stats.spanning import MIN_OBS, spanning_alpha
from alpha_research.portfolio.basket import monthly
from knowledge.shared.book_chart import drawdown, to_growth, to_volatility

END = pd.Timestamp("2025-09-30")  # exploratory data stop here (DX42)
TARGET = 0.10  # volatility a year both are compared at
RED_LINE = 1.645  # the t of line 2 (G306)
ROUNDING = (
    1e-12  # two numbers this close are one number computed twice, not a difference
)

FLAT = 1e-9  # a day above cash smaller than this is a day the book held nothing

#: 60/40 as in M-001 of the lineage registry
MIXED: Tuple[Tuple[str, float], ...] = (("SPY", 0.6), ("IEF", 0.4))

_FUNDS = {
    "US share funds": (
        "SPY IWM IWD IWN IWO IJH RSP QUAL USMV MTUM SCHD XLK XLF XLE XLV XLI XLY XLP XLU XLB XLC XLRE IYR VOX SMH "
        "IGV FDN CIBR SKYY KBE KRE KIE XBI IHI XHB XRT ITA IYT XOP OIH AMLP XME"
    ),
    "share funds abroad or worldwide": (
        "EFA EEM VGK EWJ INDA FXI EWT EWY EWZ EWW EWC EWU EWG EWQ EWL EWA EWH EZA EWS EWI EWP VNM KSA EIDO ILF AAXJ "
        "KWEB GDX GDXJ SILJ COPX URA ICLN LIT IGF MOO BOTZ"
    ),
    "Treasuries": "SHY IEI IEF TLT ZROZ TIP",
    "corporate bonds": "LQD HYG",
    "emerging government bonds": "EMB",
    "commodities": "GLD SLV USO DBO CPER DBA GSG UNG WEAT PPLT PALL",
    "currencies": "UUP FXA FXB FXC FXE FXF FXY 6A 6B 6C 6E 6J 6M 6N 6S",
    "cash": "SGOV BIL",
}
#: ticker -> the one kind of thing it is
KIND_OF: Dict[str, str] = {t: k for k, names in _FUNDS.items() for t in names.split()}
US_SHARES = "US share funds"
SHARES = (US_SHARES, "share funds abroad or worldwide")


@dataclass(frozen=True)
class Trivial:
    """What a book is compared with: the rule's line that decided (1 to 4), what it holds and in what shares."""

    line: int
    holds: Tuple[str, ...]
    weights: Tuple[float, ...]
    why: str


def trivial_of(universe: Sequence[str]) -> Trivial:
    """The trivial portfolio of a book that may hold ``universe``: what it trades, simply held all the time. The first
    line that fits decides.

    1. One thing (or that thing and cash): that thing.
    2. Only US share funds: SPY.
    3. Share funds and Treasuries both among them: 60/40 (:data:`MIXED`).
    4. Everything else: the same things in equal shares.

    A book that only buys and one with short legs get the same answer. A ticker the table of kinds
    (:data:`KIND_OF`) does not know is not guessed.
    """
    things = tuple(t for t in dict.fromkeys(universe) if KIND_OF.get(t) != "cash")
    if not things:
        raise ValueError("the book trades nothing but cash, or nothing is named")
    if len(things) == 1:
        return Trivial(1, things, (1.0,), "one thing, or it and cash")
    unknown = [t for t in things if t not in KIND_OF]
    if unknown:
        raise ValueError(f"no kind for {', '.join(unknown)} in the table")
    kinds = {KIND_OF[t] for t in things}
    if kinds == {US_SHARES}:
        return Trivial(2, ("SPY",), (1.0,), "only US share funds")
    if kinds & set(SHARES) and "Treasuries" in kinds:
        holds, weights = zip(*MIXED)
        return Trivial(3, holds, weights, "share funds and Treasuries are both there")
    return Trivial(
        4,
        things,
        (1.0 / len(things),) * len(things),
        f"the same things in equal shares ({', '.join(sorted(kinds))})",
    )


def answers(
    avg_book: float,
    avg_trivial: float,
    t: Optional[float],
    fall_book: float,
    fall_trivial: float,
) -> Dict[str, bool]:
    """The three lines of the first tier. A fall is a negative number; a ``t`` that does not exist passes nothing."""
    return {
        "more": bool(avg_book - avg_trivial > ROUNDING),
        "beyond_luck": t is not None and bool(t >= RED_LINE),
        "no_deeper": bool(fall_book - fall_trivial >= -ROUNDING),
    }


def month_corr(a: pd.Series, b: pd.Series) -> Optional[float]:
    """Correlation of calendar months over the days both have, none after :data:`END`. For reading only, no line of the
    tiers. None where there are under three months or one of the two never moves."""
    both = pd.concat({"a": a, "b": b}, axis=1).sort_index()
    months = monthly(both[both.index <= END].dropna())
    if len(months) < 3 or not (months.std() > 1e-12).all():
        return None
    return float(months["a"].corr(months["b"]))


def judge(book: pd.Series, trivial: pd.Series) -> Dict[str, Any]:
    """``book`` beside its ``trivial`` portfolio over the days both have, none after :data:`END`, each at 10%
    volatility. A day one of them lacks is left out of both and counted (``days_left_out``).

    Three numbers are for reading only and are no line of the tiers. ``t_month`` is the same t on calendar months (None
    under :data:`MIN_OBS` months). ``flat_share`` is the share of days the book held nothing, and ``vol_held`` its
    volatility on the other days: the flat days count in the 10%, so a book flat for long swings more while invested.
    """
    both = pd.concat({"book": book, "trivial": trivial}, axis=1).sort_index()
    both = both[both.index <= END]
    common = both.dropna()
    if len(common) < MIN_OBS:
        raise ValueError(f"only {len(common)} common days, {MIN_OBS} are needed")
    if not (common.std() > 1e-9).all():
        raise ValueError("one of the two never moved over the common days")
    span = both.loc[common.index[0] : common.index[-1]]
    at = to_volatility(common, TARGET)[0]
    avg = at.mean() * 252
    sharpe = at.mean() / at.std() * np.sqrt(252)
    fall = drawdown(to_growth(at)).min()
    fit = spanning_alpha(at["book"], {"trivial": at["trivial"]})
    # the trivial portfolio over again: nothing is left to tell from luck, and a t would be rounding over rounding
    itself = fit["r2"] > 1.0 - 1e-10
    t = None if itself else fit["alpha_tstat"]
    months = monthly(at)
    by_month = spanning_alpha(months["book"], {"trivial": months["trivial"]})
    idle = common["book"].abs() <= FLAT
    return {
        "first": f"{common.index[0]:%Y-%m-%d}",
        "last": f"{common.index[-1]:%Y-%m-%d}",
        "n_days": int(len(common)),
        "days_left_out": int(len(span) - len(common)),
        "avg_book": float(avg["book"]),
        "avg_trivial": float(avg["trivial"]),
        "sharpe_book": float(sharpe["book"]),
        "sharpe_trivial": float(sharpe["trivial"]),
        "intercept": 0.0 if itself else fit["alpha_annual"],
        "t": t,
        "t_month": None
        if itself or not by_month["available"]
        else by_month["alpha_tstat"],
        "flat_share": float(idle.mean()),
        "vol_held": float(at.loc[~idle, "book"].std() * np.sqrt(252)),
        "beta": fit["betas"]["trivial"],
        "nw_lags": fit["nw_lags"],
        "fall_book": float(fall["book"]),
        "fall_trivial": float(fall["trivial"]),
        "corr_month": month_corr(common["book"], common["trivial"]),
        **answers(avg["book"], avg["trivial"], t, fall["book"], fall["trivial"]),
    }


def tier(judged: Dict[str, Any], ticks: Optional[Sequence[bool]]) -> int:
    """1, 2 or 3. ``judged``: :func:`judge`'s answer. ``ticks``: the basket page's three (``three_ticks``) against the
    base book; None where that rule does not read the book at all, which then cannot be tier 2.

    The basket page does not read a book that cannot be held as it stands (DX163), so the caller hands None for one.
    Whether "the page's rule, unchanged" means that, or tier 2 for any book with three ticks, is not settled. A caller
    who wants the second reading hands such a book's ticks in.
    """
    if judged["more"] and judged["beyond_luck"] and judged["no_deeper"]:
        return 1
    if ticks is not None and all(ticks):
        return 2
    return 3


__all__ = [
    "END",
    "KIND_OF",
    "MIXED",
    "RED_LINE",
    "TARGET",
    "Trivial",
    "answers",
    "judge",
    "month_corr",
    "tier",
    "trivial_of",
]
