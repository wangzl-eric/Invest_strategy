"""IDEA-117: the definitions of eda_plan.md section 3, as functions on small tables.

Written 2026-12-27 (goal G304) before any data run. Nothing here opens a file, so nothing here
can read too far; the readers cut the data (``readers.py``). A *wide* table has one row per weekly
report (its positions day, oldest first) and one column per market; NaN says that the market has
no value that week.
"""

from __future__ import annotations

import math
from typing import Dict, List, Mapping, Sequence, Tuple

import numpy as np
import pandas as pd

GAP_DAYS = (6, 8)  # two reports make a weekly change only at this distance
PAST, PAST_MIN = 52, 46  # the usual size: weeks looked back, weeks that must be there
LEAN_PAST, LEAN_PAST_MIN = 156, 138  # the slow lean against its own past
CLEAR = 1.0  # more than the market's own usual week
CLEAR_SHOWN = (1.0, 1.5, 2.0)  # 1.5 and 2 are shown and decide nothing
MIN_MARKETS = 3  # a class counts in a week only with this many usable markets
WEEKS_A_YEAR = 52  # "a year" is 52 reports, as in the noise numbers of plan section 2
FIRST_ENTRY, LAST_ENTRY, EXIT = 4, 5, 10  # sessions counted from the positions day
HELD_RETURNS = EXIT - FIRST_ENTRY  # days 5 to 10 of a normal week

# ----------------------------------------------------------------- the weekly change


def _with_previous(
    first: pd.Series, second: pd.Series
) -> Tuple[pd.DataFrame, pd.Series]:
    """The reports in which one market has both values, and whether the report before it lies
    6 to 8 days back."""
    both = pd.concat({"a": first, "b": second}, axis=1).dropna()
    days = both.index.to_series().diff().dt.days
    return both, days.between(*GAP_DAYS)


def weekly_change(net: pd.DataFrame, oi: pd.DataFrame) -> pd.DataFrame:
    """$x = (N_w - N_{w-1}) / OI_{w-1}$: contracts that changed hands, over last week's open
    interest. Missing when the two reports are not 6 to 8 days apart."""
    out = {}
    for m in net.columns:
        both, week_apart = _with_previous(net[m], oi[m])
        before = both["b"].shift(1)
        out[m] = (both["a"].diff() / before.where(before > 0)).where(week_apart)
    return pd.DataFrame(out).reindex(index=net.index, columns=net.columns)


def ratio_change(net: pd.DataFrame, oi: pd.DataFrame) -> pd.DataFrame:
    """The other version of plan section 3, $N_w/OI_w - N_{w-1}/OI_{w-1}$. Shown, decides nothing."""
    out = {}
    for m in net.columns:
        both, week_apart = _with_previous(net[m], oi[m])
        out[m] = (both["a"] / both["b"].where(both["b"] > 0)).diff().where(week_apart)
    return pd.DataFrame(out).reindex(index=net.index, columns=net.columns)


def usual_size(x: pd.DataFrame) -> pd.DataFrame:
    """$s_w$: root mean square of the 52 changes *before* week w. The week itself is left out; at
    least 46 of the 52 must be there and the mean is over those present."""
    past = (x**2).shift(1).rolling(PAST, min_periods=PAST_MIN).mean()
    size = np.sqrt(past)
    return size.where(size > 0)


def scaled(x: pd.DataFrame, size: pd.DataFrame) -> pd.DataFrame:
    """A change in units of the market's own usual week: $z$ for the funds, $\\hat x^k$ for the
    others (always the *funds'* usual size)."""
    return x / size


# -------------------------------------------------------------------- the slow lean


def slow_lean(long: pd.DataFrame, short: pd.DataFrame) -> pd.DataFrame:
    """$H$: mean over the last 52 reports, this one included (at least 46), of
    $HP = (short - long) / (short + long)$ of the producers."""
    total = short + long
    lean = (short - long) / total.where(total > 0)
    return lean.rolling(PAST, min_periods=PAST_MIN).mean()


def against_own_past(lean: pd.DataFrame) -> pd.DataFrame:
    """$q$: the slow lean less its mean over the 156 weeks *before*, over their standard
    deviation (sample formula, n - 1). At least 138 of the 156 must be there."""
    past = lean.shift(1).rolling(LEAN_PAST, min_periods=LEAN_PAST_MIN)
    spread = past.std(ddof=1)
    return (lean - past.mean()) / spread.where(spread > 0)


# -------------------------------------------------------- clear, speaking, the pair


def clear(score: pd.DataFrame, at: float = CLEAR) -> pd.DataFrame:
    """+1 at or above the line, -1 at or below minus the line, 0 between, NaN without a value."""
    sign = (score >= at).astype(float) - (score <= -at).astype(float)
    return sign.where(score.notna())


def class_counts(
    score: pd.DataFrame, classes: Mapping[str, Sequence[str]]
) -> pd.DataFrame:
    """Week x class: does the class count this week, that is, has it three usable markets?"""
    return pd.DataFrame(
        {
            c: score.reindex(columns=list(ms)).notna().sum(axis=1) >= MIN_MARKETS
            for c, ms in classes.items()
        },
        index=score.index,
    )


def speaks(
    score: pd.DataFrame, classes: Mapping[str, Sequence[str]], at: float = CLEAR
) -> pd.DataFrame:
    """Week x class: one market at or above the line *and* one at or below minus the line, in a
    class that counts."""
    out = class_counts(score, classes)
    for c, ms in classes.items():
        part = score.reindex(columns=list(ms))
        out[c] &= (part.max(axis=1) >= at) & (part.min(axis=1) <= -at)
    return out


def pairs(
    score: pd.DataFrame,
    classes: Mapping[str, Sequence[str]],
    at: float = CLEAR,
    buy: str = "lowest",
) -> pd.DataFrame:
    """One row per speaking class-week: ``week, cls, buy, sell, score_buy, score_sell``.

    ``buy="lowest"`` is the fast form (buy what the funds sold most), ``buy="highest"`` the slow
    one (buy where producers are short beyond their habit).
    """
    if buy not in ("lowest", "highest"):
        raise ValueError(f"buy {buy!r}: 'lowest' or 'highest'")
    talk = speaks(score, classes, at)
    rows: List[tuple] = []
    for c, ms in classes.items():
        part = score.reindex(columns=list(ms)).loc[talk[c]]
        for week, row in part.iterrows():
            low, high = row.idxmin(), row.idxmax()
            b, s = (low, high) if buy == "lowest" else (high, low)
            rows.append((week, c, b, s, row[b], row[s]))
    cols = ["week", "cls", "buy", "sell", "score_buy", "score_sell"]
    out = pd.DataFrame(rows, columns=cols)
    out["week"] = pd.to_datetime(out["week"])
    return out.sort_values(["week", "cls"], kind="stable").reset_index(drop=True)


def episode_starts(talk: pd.DataFrame) -> pd.DataFrame:
    """A speaking week whose class did not speak in the week before starts an episode."""
    return talk & ~talk.shift(1, fill_value=False)


def episode_lengths(talk: pd.Series) -> List[int]:
    """Weeks in a row, one number per episode, of one class."""
    number = episode_starts(talk.to_frame("c"))["c"].cumsum()
    return [int(n) for n in number[talk].value_counts(sort=False).sort_index()]


def most_frequent_pair_share(pair_table: pd.DataFrame) -> pd.Series:
    """Per class, the share of its speaking weeks that hold its most frequent pair (same buy,
    same sell). $F$ is the mean of the classes."""
    share: Dict[str, float] = {}
    for c, part in pair_table.groupby("cls", sort=False):
        share[c] = float(part.groupby(["buy", "sell"]).size().max() / len(part))
    return pd.Series(share, dtype=float)


def noise(at: float, sizes: Sequence[int] = (5, 5, 7, 3)) -> Dict[str, float]:
    """What pure noise would give (plan section 2): arithmetic on a bell curve, no data. With q the
    chance of one market beyond the line on one side, a class of n independent markets speaks with
    chance 1 - 2(1-q)^n + (1-2q)^n; an episode starts when the week before was silent.
    """
    q = 0.5 * math.erfc(at / math.sqrt(2))
    talk = [1 - 2 * (1 - q) ** n + (1 - 2 * q) ** n for n in sizes]
    return {
        "clear markets a week": 2 * q * sum(sizes),
        "speaking weeks a year": WEEKS_A_YEAR * sum(talk),
        "episodes a year": WEEKS_A_YEAR * sum(p * (1 - p) for p in talk),
    }


# ------------------------------------------------- when could it be used (plan 3, 5.1)


def first_usable_session(positions_day, published, sessions: pd.DatetimeIndex) -> int:
    """$u(w)$: the number, counted from the positions day (day 0), of the first session dated
    *after* the publication day. The report comes after these markets settle, so the publication
    day itself is too late."""
    day, out = pd.Timestamp(positions_day), pd.Timestamp(published)
    if out < day:
        raise ValueError(
            f"published {out.date()} before the positions day {day.date()}"
        )
    later = sessions[sessions > day]
    after = np.flatnonzero(later > out)
    if not len(after):
        raise ValueError(f"the calendar ends before a session after {out.date()}")
    return int(after[0]) + 1


def entry_day(u: int) -> int:
    """$e(w) = \\max(u(w), 4)$: never before day 4, never moved back."""
    return max(int(u), FIRST_ENTRY)


def days_lost(e: int) -> int:
    """Of the six daily returns of a normal week: none at day 4, one at day 5, all six for a
    report that cannot be entered."""
    return int(e) - FIRST_ENTRY if e <= LAST_ENTRY else HELD_RETURNS


def schedule(published: pd.Series, sessions: pd.DatetimeIndex) -> pd.DataFrame:
    """Per report (index: positions day; value: publication day, NaT if none is known): ``u, e``,
    the dates of day ``u``, ``e`` and 10, ``enterable`` and the days ``lost``."""
    rows = []
    for day, out in published.items():
        if pd.isna(out):
            rows.append((np.nan, np.nan, pd.NaT, pd.NaT, pd.NaT, False, HELD_RETURNS))
            continue
        later = sessions[sessions > pd.Timestamp(day)]
        u = first_usable_session(day, out, sessions)
        e = entry_day(u)
        if len(later) < max(e, EXIT):
            raise ValueError(f"the calendar ends before day 10 of {day}")
        rows.append(
            (
                u,
                e,
                later[u - 1],
                later[e - 1],
                later[EXIT - 1],
                e <= LAST_ENTRY,
                days_lost(e),
            )
        )
    cols = ["u", "e", "u_date", "entry_date", "exit_date", "enterable", "lost"]
    return pd.DataFrame(rows, index=published.index, columns=cols)


def late_share(lost: pd.Series) -> float:
    """$D = \\sum \\ell / (6n)$: the part of all holding days that late reports take away."""
    return float(lost.sum() / (HELD_RETURNS * len(lost))) if len(lost) else float("nan")


def enterable_only(pair_table: pd.DataFrame, plan: pd.DataFrame) -> pd.DataFrame:
    """The pairs that could have been entered. A week without a line in ``plan`` is an error, not
    a guess."""
    missing = sorted(set(pair_table["week"]) - set(plan.index))
    if missing:
        raise KeyError(f"no publication line for {[str(d.date()) for d in missing]}")
    ok = pair_table["week"].map(plan["enterable"]).astype(bool)
    return pair_table[ok].reset_index(drop=True)
