"""Contract specifications for CME futures — loaded from ``contracts.yaml``.

One :class:`ContractSpec` per root: economics (multiplier, tick), calendar (listed
and active months, settlement window) and the last-trade / roll-anchor rules.
The YAML is the single source of truth; this module validates it and turns the
rules into dates.

Business days come from :data:`CME_HOLIDAYS` (CME clearing holidays). It is a
rule-based approximation: ad-hoc closures (national days of mourning, Good
Fridays on which rates traded) are not in it. Research code should take a
listed contract's expiry from the lake's ``expiration`` column; the rules here
date contracts the lake does not hold (micros, future listings) and anchor the
roll deadline for physically delivered contracts, whose first notice day is not
in the data.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping, Optional

import pandas as pd
import yaml
from pandas.tseries.holiday import (
    MO,
    AbstractHolidayCalendar,
    EasterMonday,
    GoodFriday,
    Holiday,
    USColumbusDay,
    USLaborDay,
    USMartinLutherKingJr,
    USMemorialDay,
    USPresidentsDay,
    USThanksgivingDay,
    nearest_workday,
    next_monday,
    next_monday_or_tuesday,
    sunday_to_monday,
)
from pandas.tseries.offsets import CustomBusinessDay, DateOffset

CONTRACTS_YAML = Path(__file__).with_name("contracts.yaml")
MONTH_CODES = "FGHJKMNQUVXZ"
ROLL_ANCHORS = ("last_trade", "first_notice")
ROLL_TRIGGERS = ("open_interest", "volume")
# A root may start with a digit (CME currency roots: 6E, 6J, 6M).
_SYMBOL = re.compile(
    rf"^(?P<root>[A-Z0-9][A-Z0-9]*?)(?P<code>[{MONTH_CODES}])(?P<year>\d{{1,2}})$"
)
#: Lake universe of the signed-off 15-root chain; other roots name theirs in the YAML.
DEFAULT_LAKE_UNIVERSE = "cme"


class CMEHolidayCalendar(AbstractHolidayCalendar):
    """CME clearing holidays: no settlement session on these dates."""

    rules = [
        Holiday("NewYearsDay", month=1, day=1, observance=sunday_to_monday),
        USMartinLutherKingJr,
        USPresidentsDay,
        GoodFriday,
        USMemorialDay,
        Holiday(
            "Juneteenth",
            month=6,
            day=19,
            start_date="2022-01-01",
            observance=nearest_workday,
        ),
        Holiday("IndependenceDay", month=7, day=4, observance=nearest_workday),
        USLaborDay,
        USThanksgivingDay,
        Holiday("Christmas", month=12, day=25, observance=nearest_workday),
    ]


CME_HOLIDAYS = CMEHolidayCalendar()
BDAY = CustomBusinessDay(calendar=CME_HOLIDAYS)


class USBankHolidayCalendar(CMEHolidayCalendar):
    """CME holidays plus the US bank holidays CME trades through (Columbus, Veterans).

    CME currency futures stop trading a set number of *bank* business days before
    the third Wednesday, so Columbus Day moves an October expiry back to Friday.
    """

    rules = CMEHolidayCalendar.rules + [
        USColumbusDay,
        Holiday("VeteransDay", month=11, day=11, observance=sunday_to_monday),
    ]


class UKHolidayCalendar(AbstractHolidayCalendar):
    """England and Wales bank holidays (ICE Futures Europe), rule-based.

    Ad-hoc days (royal weddings, jubilees, the 2022 state funeral) are left out:
    none falls on a Brent expiry date between 2010 and 2026.
    """

    rules = [
        Holiday("NewYearsDay", month=1, day=1, observance=next_monday),
        GoodFriday,
        EasterMonday,
        Holiday("EarlyMay", month=5, day=1, offset=DateOffset(weekday=MO(1))),
        Holiday("SpringBank", month=5, day=31, offset=DateOffset(weekday=MO(-1))),
        Holiday("SummerBank", month=8, day=31, offset=DateOffset(weekday=MO(-1))),
        Holiday("Christmas", month=12, day=25, observance=next_monday),
        Holiday("BoxingDay", month=12, day=26, observance=next_monday_or_tuesday),
    ]


BANK_BDAY = CustomBusinessDay(calendar=USBankHolidayCalendar())
UK_BDAY = CustomBusinessDay(calendar=UKHolidayCalendar())
#: ICE moved Brent expiry to the last business day of the second prior month from
#: the March 2016 contract; earlier contracts used the 15-days-before rule.
_BRENT_NEW_RULE_FROM = (2016, 3)


def _month_start(year: int, month: int, offset: int = 0) -> pd.Timestamp:
    return pd.Timestamp(year, month, 1) + pd.DateOffset(months=offset)


def _bdays_in_month(year: int, month: int, offset: int = 0) -> pd.DatetimeIndex:
    start = _month_start(year, month, offset)
    return pd.date_range(start, start + pd.offsets.MonthEnd(0), freq=BDAY)


def _nth_weekday(
    year: int, month: int, weekday: int, n: int, offset: int = 0
) -> pd.Timestamp:
    start = _month_start(year, month, offset)
    days = pd.date_range(start, periods=31, freq="D")
    return days[(days.weekday == weekday) & (days.month == start.month)][n - 1]


def _rollback(day: pd.Timestamp) -> pd.Timestamp:
    """``day`` if it is a business day, else the business day before it."""
    return BDAY.rollback(day)


def last_trade_date(rule: Mapping[str, Any], year: int, month: int) -> pd.Timestamp:
    """Last trading day of the ``year``/``month`` contract under a ``last_trade`` rule."""
    kind = rule["rule"]
    if kind == "third_friday":
        return _rollback(_nth_weekday(year, month, 4, 3))
    if kind == "before_25th_prior_month":
        prior = _month_start(year, month, -1)
        return _rollback(prior.replace(day=25)) - int(rule["bdays"]) * BDAY
    if kind == "nth_last_bday":
        return _bdays_in_month(year, month, int(rule.get("month_offset", 0)))[
            -int(rule["n"])
        ]
    if kind == "bday_before_day":
        return pd.Timestamp(year, month, int(rule["day"])) - BDAY
    if kind == "bday_before_last_bday":
        return _bdays_in_month(year, month)[-1] - int(rule["n"]) * BDAY
    if kind == "bday_before_third_wednesday":
        return _nth_weekday(year, month, 2, 3, int(rule["month_offset"])) - BDAY
    if kind == "nth_weekday":
        day = _nth_weekday(
            year,
            month,
            int(rule["weekday"]),
            int(rule["n"]),
            int(rule.get("month_offset", 0)),
        )
        bdays = int(rule.get("bdays_before", 0))
        bday = BANK_BDAY if rule.get("bank_holidays") else BDAY
        return day - bdays * bday if bdays else _rollback(day)
    if kind == "nth_bday":
        return _bdays_in_month(year, month, int(rule.get("month_offset", 0)))[
            int(rule["n"]) - 1
        ]
    if kind == "last_weekday":
        start = _month_start(year, month)
        days = pd.date_range(start, start + pd.offsets.MonthEnd(0), freq="D")
        return _rollback(days[days.weekday == int(rule["weekday"])][-1])
    if kind == "ice_brent":
        return _ice_brent(year, month)
    if kind == "cme_feeder_cattle":
        return _feeder_cattle(year, month)
    raise ValueError(f"unknown last_trade rule {kind!r}")


def _ice_brent(year: int, month: int) -> pd.Timestamp:
    """ICE Brent expiry (CME BZ settles on it), London business days.

    From March 2016: the last business day of the second month before delivery,
    or the business day before that when it is the business day preceding New
    Year's Day (so every February contract stops one day early). Before: the
    business day before the 15th day prior to the delivery month's first day,
    that 15th day rolled back to a business day.
    """
    if (year, month) >= _BRENT_NEW_RULE_FROM:
        start = _month_start(year, month, -2)
        last = UK_BDAY.rollback(start + pd.offsets.MonthEnd(0))
        return last - UK_BDAY if last.month == 12 else last
    fifteenth = UK_BDAY.rollback(pd.Timestamp(year, month, 1) - pd.Timedelta(days=15))
    return fifteenth - UK_BDAY


def _feeder_cattle(year: int, month: int) -> pd.Timestamp:
    """CME Feeder Cattle: the last Thursday of the month (November: the Thursday
    before Thanksgiving), moved a week earlier while it or any of the four weekdays
    before it is a holiday (Good Friday, Memorial Day)."""
    if month == 11:
        day = _nth_weekday(year, 11, 3, 4) - pd.Timedelta(days=7)
    else:
        start = _month_start(year, month)
        days = pd.date_range(start, start + pd.offsets.MonthEnd(0), freq="D")
        day = days[days.weekday == 3][-1]
    holidays = set(CME_HOLIDAYS.holidays(day - pd.Timedelta(days=60), day))
    while any(
        d in holidays for d in pd.bdate_range(end=day, periods=5)
    ):  # the day itself and the four weekdays before it
        day -= pd.Timedelta(days=7)
    return day


@dataclass(frozen=True)
class ContractSpec:
    """Specification of one futures root (see ``contracts.yaml`` for the units)."""

    root: str
    name: str
    exchange: str
    asset_class: str
    currency: str
    multiplier: float
    tick_size: float
    tick_value: float
    price_unit: str
    listed_months: str
    active_months: str
    settlement_time: str
    settlement_tz: str
    settlement_type: str
    last_trade: Mapping[str, Any] = field(hash=False)
    roll_anchor: str
    roll_days: int
    roll_on: str
    in_lake: bool
    micro_of: Optional[str] = None
    data_start: Optional[pd.Timestamp] = None
    #: lake universe of the chain that holds this root (``databento/futures_chain/<it>/1d``)
    lake_universe: str = DEFAULT_LAKE_UNIVERSE

    @property
    def chain_dataset(self) -> str:
        """Lake slug of the daily chain that holds this root."""
        return f"databento/futures_chain/{self.lake_universe}/1d"

    def is_active(self, month_code: str) -> bool:
        return month_code in self.active_months

    def last_trade_date(self, year: int, month: int) -> pd.Timestamp:
        return last_trade_date(self.last_trade, year, month)

    def first_notice_date(self, year: int, month: int) -> pd.Timestamp:
        """Last business day of the month before the contract month."""
        return _bdays_in_month(year, month, -1)[-1]

    def roll_deadline(
        self, year: int, month: int, last_trade: Optional[pd.Timestamp] = None
    ) -> pd.Timestamp:
        """Soft roll deadline: ``roll_days`` business days before the roll anchor.

        ``last_trade`` overrides the rule-based date (pass the lake's expiry).
        """
        if self.roll_anchor == "first_notice":
            anchor = self.first_notice_date(year, month)
        else:
            anchor = (
                last_trade
                if last_trade is not None
                else self.last_trade_date(year, month)
            )
        return anchor - self.roll_days * BDAY


def parse_symbol(raw_symbol: str) -> tuple[str, str, str]:
    """``"SR3U7"`` → ``("SR3", "U", "7")``: root, month code, year digits."""
    match = _SYMBOL.match(raw_symbol)
    if not match:
        raise ValueError(f"not an outright futures symbol: {raw_symbol!r}")
    return match["root"], match["code"], match["year"]


def contract_month(raw_symbol: str, expiration: pd.Timestamp) -> tuple[int, int]:
    """(year, month) of a contract, resolving the symbol's 1–2 year digits by expiry.

    A contract expires within a year of its contract month in either direction
    (CL/NG expire the month before, SR3 a quarter after), so the year whose
    trailing digits match and that lies within ±1 year of the expiry is unique.
    """
    _, code, digits = parse_symbol(raw_symbol)
    mod = 10 ** len(digits)
    year = next(
        y
        for y in (expiration.year - 1, expiration.year, expiration.year + 1)
        if y % mod == int(digits)
    )
    return year, MONTH_CODES.index(code) + 1


def contract_id(raw_symbol: str, expiration: pd.Timestamp) -> str:
    """Unambiguous contract label, ``"ESH7"`` → ``"ESH2017"``.

    Exchange symbols carry one year digit and recycle every decade (``ESH7`` is
    both March 2017 and March 2027), so they cannot key a 16-year history.
    """
    root, code, _ = parse_symbol(raw_symbol)
    return f"{root}{code}{contract_month(raw_symbol, expiration)[0]}"


def _validate(spec: ContractSpec) -> None:
    months_ok = set(spec.listed_months) <= set(MONTH_CODES)
    if not months_ok or not set(spec.active_months) <= set(spec.listed_months):
        raise ValueError(
            f"{spec.root}: active months must be a subset of valid listed months"
        )
    if abs(spec.multiplier * spec.tick_size - spec.tick_value) > 1e-9 * max(
        spec.tick_value, 1.0
    ):
        raise ValueError(f"{spec.root}: tick_value != multiplier * tick_size")
    if spec.roll_anchor not in ROLL_ANCHORS or spec.roll_on not in ROLL_TRIGGERS:
        raise ValueError(f"{spec.root}: roll_anchor / roll_on not recognised")
    last_trade_date(spec.last_trade, 2024, MONTH_CODES.index(spec.listed_months[0]) + 1)


@lru_cache(maxsize=None)
def load_specs(path: Path = CONTRACTS_YAML) -> dict[str, ContractSpec]:
    """Every root in ``contracts.yaml``, validated."""
    raw = yaml.safe_load(path.read_text())
    defaults = raw.get("defaults", {})
    specs: dict[str, ContractSpec] = {}
    for root, entry in raw["roots"].items():
        merged = {**defaults, **entry}
        start = merged.pop("data_start", None)
        spec = ContractSpec(
            root=root,
            data_start=pd.Timestamp(start) if start else None,
            **merged,
        )
        _validate(spec)
        specs[root] = spec
    return specs


def get_spec(root: str) -> ContractSpec:
    try:
        return load_specs()[root]
    except KeyError:
        raise KeyError(
            f"no contract spec for {root!r}; add it to {CONTRACTS_YAML.name}"
        ) from None


def lake_roots(universe: Optional[str] = None) -> list[str]:
    """Roots held in a Databento chain (spec-only micros excluded).

    ``universe`` keeps the roots of one lake universe (``cme``, ``cme_ext``); the
    default lists every chain.
    """
    return [
        root
        for root, spec in load_specs().items()
        if spec.in_lake and (universe is None or spec.lake_universe == universe)
    ]


__all__ = [
    "BDAY",
    "CME_HOLIDAYS",
    "CONTRACTS_YAML",
    "ContractSpec",
    "DEFAULT_LAKE_UNIVERSE",
    "MONTH_CODES",
    "contract_id",
    "contract_month",
    "get_spec",
    "lake_roots",
    "last_trade_date",
    "load_specs",
    "parse_symbol",
]
