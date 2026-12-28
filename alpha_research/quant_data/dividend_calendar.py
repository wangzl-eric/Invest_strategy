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
    U - 2 years, and U + 24 days is not after the last price.

So a payment is looked for only where the fund paid a year before. A lost one rings 24 days after its usual day if
the fund also paid near that day one and two years before; otherwise only when the payment two years after has
arrived (and the one a year after is there).

The row is dated U. Two payments with the same usual day give one row, and the second of a doubled pair is not a
payment of its own. Different usual days give a row each, so one lost payment can be two rows. Its size is the
average size of the neighbouring payments in percent of the price: the one a year before and the one a year after
in (a), the two years before in (b).

DOUBLED. Two successive payments at most 12 days apart, the smaller at least 75% of the larger, unless in the year
before or the year after there are also two payments within 14 days of that day. The row is dated by the second of
the two, and its size is that of the second.

STOPPED. The last payment is more than 400 days before the fund's last price. One row, dated the last payment plus
one year and sized as the last payment. A missing row dated within 24 days of it is the same hole and is left out.

A found row is not a proven error: a fund may truly skip a payment or pay twice. The rows already seen are listed
in ``docs/data/known/<universe>_dividend_gaps.csv``, with a row of kind ``short`` (no date) for each fund known to
be too short. :func:`compare` separates them from the new ones; a too short fund without its row is new. A listed
row is gone only when the vendor's list changed there: a payment now stands near a missing one's day, a double's
two payments are no longer both there, a stopped fund's last payment is another one, a short fund has 6 payments.
A row the rule merely stops finding stays a known gap.

What the rule cannot see: a wrong amount on the right day; a day wrong by less than 24 days; a lost special
payment; one of two payments that stand within 24 days of each other; a loss in a fund's first year (one in its
second year rings only two years later); the same payment lost two years running (the second is never named, the
first at most for a year, and only if the fund paid near that day two years before).
Guide: ``docs/guides/data_verification_sop.md``.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Mapping, Optional

import pandas as pd

KNOWN_DIR = Path(__file__).resolve().parents[2] / "docs/data/known"
#: the datasets the check runs on; ``benchmark_etf`` has its own schedule check, ``vix_etp`` pays nothing
CHECKED_UNIVERSES = ("etf_us",)

NEAR_DAYS = 24
MIN_PAYMENTS = 6
DOUBLE_DAYS, DOUBLE_SHARE, PAIR_DAYS = 12, 0.75, 14
STOPPED_DAYS = 400

COLUMNS = ["kind", "date", "pct"]
#: ``short`` stands only in a known list and in :func:`compare`
KINDS = ("missing", "doubled", "stopped", "short")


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


def _same_twice(first: pd.Timestamp, a: float, second: pd.Timestamp, b: float) -> bool:
    """Whether two successive payments look like one payment entered twice."""
    small, large = sorted((a, b))
    return (second - first).days <= DOUBLE_DAYS and small >= DOUBLE_SHARE * large


def _doubled(
    days: pd.DatetimeIndex, amounts: list[float], pct: list[float]
) -> list[tuple[str, pd.Timestamp, float]]:
    rows = []
    for i in range(1, len(days)):
        if not _same_twice(days[i - 1], amounts[i - 1], days[i], amounts[i]):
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
    rows = _missing(days, pct, last, extra)
    if (last - days[-1]).days > STOPPED_DAYS:
        stop = _years(days[-1], 1)
        rows = [row for row in rows if abs((row[1] - stop).days) > NEAR_DAYS]
        rows.append(("stopped", stop, pct[-1]))
    rows += doubled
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
    """The rows already looked at for ``universe``; empty when it has no list yet.

    A damaged file raises ``ValueError`` with the line: a column ``fund``, ``kind`` or ``date`` missing, an unknown
    kind, a date that is not YYYY-MM-DD (a ``short`` row has none), or a row that stands twice.
    """
    path = KNOWN_DIR / f"{universe}_dividend_gaps.csv"
    if not path.exists():
        return pd.DataFrame(columns=["fund", "kind", "date"])
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        columns = list(reader.fieldnames or [])
        absent = [c for c in ("fund", "kind", "date") if c not in columns]
        if absent:
            raise ValueError(f"{path.name} line 1: column missing: {', '.join(absent)}")
        rows, seen = [], set()
        for row in reader:
            where = f"{path.name} line {reader.line_num}"
            if not row["fund"] or row["kind"] is None or row["date"] is None:
                raise ValueError(f"{where}: column missing")
            if row["kind"] not in KINDS:
                raise ValueError(f"{where}: unknown kind {row['kind']!r}")
            day = pd.to_datetime(row["date"], format="%Y-%m-%d", errors="coerce")
            if pd.isna(day) == (row["kind"] != "short") or (
                pd.isna(day) and row["date"]
            ):
                raise ValueError(f"{where}: date cannot be read: {row['date']!r}")
            key = (row["fund"], row["kind"], str(day))
            if key in seen:
                raise ValueError(f"{where}: this row stands twice")
            seen.add(key)
            rows.append({**row, "date": day})
    out = pd.DataFrame(rows, columns=columns)
    return out.assign(date=pd.to_datetime(out["date"]))


def _repaired(kind: str, day: pd.Timestamp, paid: pd.DataFrame) -> bool:
    """Whether the vendor's list changed at a listed row that the rule did not find (see the docstring above)."""
    if kind == "short":
        return (
            True  # a fund that is still too short has its found row, so this one is not
        )
    days = pd.DatetimeIndex(paid["ex_date"])
    if kind == "missing":
        return bool(_near(days, day))
    if kind == "stopped":
        return not _near(days[-1:], _years(day, -1))
    pair = paid.iloc[_near(days, day, DOUBLE_DAYS)].sort_values("ex_date")
    rows = list(zip(pair["ex_date"], pair["dividend"]))
    return not any(_same_twice(*a, *b) for a, b in zip(rows, rows[1:]))


def _apart(a, b) -> int:
    """Days between a found and a listed row of the same fund and kind; a ``short`` row has no date."""
    return 0 if a.kind == "short" else abs((a.date - b.date).days)


def compare(
    found: pd.DataFrame, listed: pd.DataFrame, actions: Mapping[str, pd.DataFrame]
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """(known gaps, new gaps, listed rows that are gone) for the funds in ``actions``.

    A fund of ``actions`` that is too short is a found row of kind ``short``. A listed row stands for one found row
    of the same fund and kind, dated at most 24 days from it; the closest pairs are matched first. A listed row
    without a found one is gone when the list changed there (see above); otherwise it is still a known gap, without
    a size.
    """
    short = [f for f, a in actions.items() if len(_payments(a)) < MIN_PAYMENTS]
    if short:
        more = pd.DataFrame({"fund": short, "kind": "short"})
        more = more.assign(date=pd.NaT, pct=float("nan"))
        found = pd.concat([found, more], ignore_index=True) if len(found) else more
    listed = listed[listed["fund"].isin(list(actions))]
    pairs = sorted(
        (_apart(a, b), a.Index, b.Index)
        for a in found.itertuples()
        for b in listed.itertuples()
        if (a.fund, a.kind) == (b.fund, b.kind) and _apart(a, b) <= NEAR_DAYS
    )
    matched: dict[int, int] = {}  # found row -> listed row
    for _, i, j in pairs:
        if i not in matched and j not in matched.values():
            matched[i] = j
    hit = found.index.isin(list(matched))
    rest = listed.drop(index=list(matched.values()))
    gone = pd.Series(
        [
            _repaired(r.kind, r.date, _payments(actions[r.fund]))
            for r in rest.itertuples()
        ],
        index=rest.index,
        dtype=bool,
    )
    silent = rest.loc[~gone, ["fund", "kind", "date"]]
    known = pd.concat([found[hit], silent], ignore_index=True)
    return known, found[~hit], rest[gone]
