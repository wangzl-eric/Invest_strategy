"""Gaps in a fund's dividend list, found from the fund's own payment calendar (G313).

The list of an ETF vendor can lose a payment or carry one twice. Nothing else in the lake shows it (the total
return is built from the same list), so the fund's own habit is the only witness. The rule looks at one fund at a
time. A fund with fewer than 6 payments is too short to have a habit: it is reported as too short, never as clean.

"A payment near day X" is an ex-date at most 24 days before or after X.

MISSING. Take every payment of the fund and call the same calendar day one year later the usual day U. The payment
around U is missing when there is no payment near U, U is not after the fund's last price, and one of two holds:

(a) the following year can be judged (U + 1 year + 24 days is not after the last price): the fund did pay near
    U + 1 year, and it paid near U - 2 years or near U + 2 years;
(b) the following year cannot be judged yet: the fund paid near U - 1 year (that is the payment itself) and near
    U - 2 years, and U + 24 days is not after the last price. So a lost payment shows 24 days after its usual day,
    not a year later.

One lost payment is one row, dated U, also when several payments point at it: the second of a doubled pair (below)
is not a payment of its own, and two payments with the same usual day give one row. Its size is the average size of
the neighbouring payments in percent of the price: the one a year before and the one a year after in (a), the two
years before in (b).

DOUBLED. Two successive payments at most 12 days apart, the smaller at least 75% of the larger, unless in the year
before or the year after there are also two payments within 14 days of that day. The row is dated by the second of
the two, and its size is that of the second.

A found row is not a proven error: a fund may truly skip a payment or pay twice. The rows already seen are listed
in ``docs/data/known/<universe>_dividend_gaps.csv``; :func:`compare` separates them from the new ones. A listed row
is gone only when the vendor's list changed there: a payment now stands near a missing one's day, or a double's twin
is no longer there. A row the rule merely stops finding (a fund that paid no more has nothing to judge it by a year
later) stays a known gap.

What the rule cannot see: a wrong amount on the right day, a day wrong by less than 24 days, a loss in a fund's first
two years, a lost special payment, and one of two payments that stand within 24 days of each other.
Guide: ``docs/guides/data_verification_sop.md``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Mapping, Optional

import pandas as pd

KNOWN_DIR = Path(__file__).resolve().parents[2] / "docs/data/known"
#: the datasets the check runs on; ``benchmark_etf`` has its own schedule check, ``vix_etp`` pays nothing
CHECKED_UNIVERSES = ("etf_us",)

NEAR_DAYS = 24
MIN_PAYMENTS = 6
DOUBLE_DAYS, DOUBLE_SHARE, PAIR_DAYS = 12, 0.75, 14

COLUMNS = ["kind", "date", "pct"]


def _near(
    days: pd.DatetimeIndex, day: pd.Timestamp, within: int = NEAR_DAYS
) -> list[int]:
    """Positions of the payments at most ``within`` days from ``day``, the closest first."""
    off = abs(days - day).days
    return sorted(
        (i for i in range(len(days)) if off[i] <= within), key=off.__getitem__
    )


def _years(day: pd.Timestamp, n: int) -> pd.Timestamp:
    return day + pd.DateOffset(years=n)


def _missing(
    days: pd.DatetimeIndex,
    pct: list[float],
    last: pd.Timestamp,
    extra: set[pd.Timestamp],
) -> list[tuple[str, pd.Timestamp, float]]:
    near = pd.Timedelta(days=NEAR_DAYS)
    rows: dict[pd.Timestamp, float] = {}  # usual day -> size: one row per usual day
    for i, day in enumerate(days):
        usual = _years(day, 1)
        if day in extra or usual > last or _near(days, usual):
            continue
        if _years(usual, 1) + near <= last:  # (a) the following year can be judged
            after = _near(days, _years(usual, 1))
            longer = _near(days, _years(usual, -2)) or _near(days, _years(usual, 2))
            if not (after and longer):
                continue
            other = after[0]
        else:  # (b) it cannot yet: two years before must agree
            before = _near(days, _years(usual, -2))
            if not (before and usual + near <= last):
                continue
            other = before[0]
        rows.setdefault(usual, (pct[i] + pct[other]) / 2)
    return [("missing", usual, size) for usual, size in rows.items()]


def _doubled(
    days: pd.DatetimeIndex, amounts: list[float], pct: list[float]
) -> list[tuple[str, pd.Timestamp, float]]:
    rows = []
    for i in range(1, len(days)):
        small, large = sorted(amounts[i - 1 : i + 1])
        if (days[i] - days[i - 1]).days > DOUBLE_DAYS or small < DOUBLE_SHARE * large:
            continue
        habit = any(
            len(_near(days, _years(days[i], k), PAIR_DAYS)) >= 2 for k in (-1, 1)
        )
        if not habit:
            rows.append(("doubled", days[i], pct[i]))
    return rows


def _payments(actions: pd.DataFrame) -> pd.DataFrame:
    return actions[actions["dividend"].fillna(0) > 0].sort_values("ex_date")


def gaps(actions: pd.DataFrame, closes: pd.Series) -> Optional[pd.DataFrame]:
    """The rows of one fund (``kind``, ``date``, ``pct``), or ``None`` when the fund is too short to judge.

    ``actions`` has ``ex_date`` and ``dividend``; ``closes`` is the fund's close per session, indexed by session
    date.
    """
    paid = _payments(actions)
    if len(paid) < MIN_PAYMENTS:
        return None
    closes = closes.sort_index()
    last = closes.index[-1]
    days = pd.DatetimeIndex(paid["ex_date"])
    amounts = paid["dividend"].tolist()
    price = closes.reindex(days, method="ffill").to_numpy()
    pct = [100 * a / p for a, p in zip(amounts, price)]
    doubled = _doubled(days, amounts, pct)
    extra = {day for _, day, _ in doubled}
    rows = _missing(days, pct, last, extra) + doubled
    out = pd.DataFrame(rows, columns=COLUMNS)
    return out.sort_values(["date", "kind"], ignore_index=True)


def dataset_gaps(
    actions: Mapping[str, pd.DataFrame],
    bars: Mapping[str, pd.DataFrame],
) -> tuple[pd.DataFrame, list[str]]:
    """Every fund of ``bars`` (``session_date``, ``close``): (rows with a ``fund`` column, funds too short)."""
    closes = {
        fund: frame.set_index(pd.DatetimeIndex(frame["session_date"]))["close"]
        for fund, frame in bars.items()
    }
    rows: list[pd.DataFrame] = []
    too_short: list[str] = []
    for fund in sorted(closes):
        one = gaps(actions[fund], closes[fund])
        if one is None:
            too_short.append(fund)
        elif len(one):
            rows.append(one.assign(fund=fund))
    if not rows:
        return pd.DataFrame(columns=["fund", *COLUMNS]), too_short
    return pd.concat(rows, ignore_index=True)[["fund", *COLUMNS]], too_short


def load_known(universe: str) -> pd.DataFrame:
    """The rows already looked at for ``universe``; empty when it has no list yet."""
    path = KNOWN_DIR / f"{universe}_dividend_gaps.csv"
    if not path.exists():
        return pd.DataFrame(columns=["fund", "kind", "date"])
    return pd.read_csv(path, parse_dates=["date"])


def _repaired(kind: str, day: pd.Timestamp, days: pd.DatetimeIndex) -> bool:
    """Whether the vendor's list changed at a listed row: a payment is there now, or the double's twin is not."""
    if kind == "missing":
        return bool(_near(days, day))
    pair = days[_near(days, day, DOUBLE_DAYS)].sort_values()
    return not any((b - a).days <= DOUBLE_DAYS for a, b in zip(pair, pair[1:]))


def compare(
    found: pd.DataFrame, listed: pd.DataFrame, actions: Mapping[str, pd.DataFrame]
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """(known gaps, new gaps, listed rows that are gone) for the funds in ``actions``.

    A listed row stands for one found row of the same fund and kind, dated at most 24 days from it; the closest
    pairs are matched first. A listed row without a found one is gone when the list changed there (see above);
    otherwise it is still a known gap, without a size.
    """
    listed = listed[listed["fund"].isin(list(actions))]
    pairs = sorted(
        (abs((a.date - b.date).days), a.Index, b.Index)
        for a in found.itertuples()
        for b in listed.itertuples()
        if (a.fund, a.kind) == (b.fund, b.kind)
        and abs((a.date - b.date).days) <= NEAR_DAYS
    )
    matched: dict[int, int] = {}  # found row -> listed row
    for _, i, j in pairs:
        if i not in matched and j not in matched.values():
            matched[i] = j
    hit = found.index.isin(list(matched))
    rest = listed.drop(index=list(matched.values()))
    gone = pd.Series(
        [
            _repaired(
                r.kind, r.date, pd.DatetimeIndex(_payments(actions[r.fund])["ex_date"])
            )
            for r in rest.itertuples()
        ],
        index=rest.index,
        dtype=bool,
    )
    silent = rest.loc[~gone, ["fund", "kind", "date"]]
    known = pd.concat([found[hit], silent], ignore_index=True)
    return known, found[~hit], rest[gone]
