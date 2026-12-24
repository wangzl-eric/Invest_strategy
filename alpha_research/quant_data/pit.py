# 2026-12-21, G209: the lags of the statistical releases are the measured ones (G207, PR 390: the largest delay since
# 2010 outside the three federal shutdowns, from ALFRED's first-publication dates): CPI and core CPI 45 -> 56, PCE and
# core PCE 60 -> 63, INDPRO 45 -> 48, RSAFS 45 -> 48, HOUST 48 -> 51, PAYEMS and UNRATE 38 -> 40, GDP and GDPC1
# 120 -> 121, Z.1 equities 170 -> 177. Owner by voice 2026-12-21: the lead decides. Shutdown months stay early (see the
# note above PUBLICATION_LAG_DAYS); recorded runs are not re-run.
# 2026-12-23, G286 (audit finding A09-6): the Fed's two weekly releases are release rules, not a number of days. H.10
# (DTWEX*, DEX*) was shown one day after its date; a whole week comes out the next Monday after the close. H.4.1 (WALCL,
# WTREGEN, WRESBAL, TREAS*) was one session early after a Thursday holiday. Recorded runs are not re-run.
"""Point-in-time (PIT) discipline for macro/FRED series.

FRED timestamps observations by **reference period**, not by publication
date: the CPI row dated 2024-01-01 describes January but was not public
until mid-February. Any backtest that joins raw FRED data on its reference
date is look-ahead biased.

This module shifts each observation's date to a conservative estimate of
its **availability date** (reference date + publication lag, or the day a
weekly release rule gives, :class:`WeeklyRelease`), so that a standard
as-of/ffill join only ever sees published values.

Several observations can share an availability date (a whole H.10 week does):
the latest reference date wins in :func:`as_of_series`.

The shifted frame keeps the original reference date in a
``reference_date`` column for transparency.

Usage::

    from alpha_research.quant_data.pit import apply_publication_lag
    pit_df = apply_publication_lag(raw_fred_df)  # (date, series_id, value)

``quant_data.api.get_data`` applies this automatically to macro results
(``pit=True`` is the default; opting out logs a warning).
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Dict, Iterable, Optional, Union

import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Weekly releases on a fixed weekday (a rule, not a number of days)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class WeeklyRelease:
    """A release on a fixed weekday, after the New York close, that carries a whole week.

    The release day is ``weekday`` (Monday = 0) of the week ``weeks_ahead`` after the reference
    date's week, moved to the next business day when it is a federal holiday. It comes out after
    16:00 New York, so the first close that can use it is the next day's: :meth:`available` is the
    release day plus one calendar day. ``max_days`` is the longest wait from reference date to
    availability (for staleness limits and the ingest manifest).

    Not covered: one-off closures of the government (for example 2014-12-26, Christmas Eve 2018
    and 2020, 2025-01-09) and FRED posting a release late.
    """

    name: str
    weekday: int
    weeks_ahead: int
    max_days: int

    def release_dates(self, reference: Iterable) -> pd.DatetimeIndex:
        ref = pd.DatetimeIndex(pd.to_datetime(reference)).normalize()
        if not len(ref):
            return ref
        out = (
            ref
            - pd.to_timedelta(ref.day_of_week, unit="D")
            + pd.Timedelta(days=self.weekday + 7 * self.weeks_ahead)
        )
        holidays = USFederalHolidayCalendar().holidays(
            out.min(), out.max() + pd.Timedelta(days=14)
        )
        closed = out.isin(holidays) | (out.day_of_week > 4)
        while closed.any():
            out = out.where(~closed, out + pd.Timedelta(days=1))
            closed = out.isin(holidays) | (out.day_of_week > 4)
        return out

    def available(self, reference: Iterable) -> pd.DatetimeIndex:
        return self.release_dates(reference) + pd.Timedelta(days=1)


# H.10 Foreign Exchange Rates: "On Mondays at 4:15 p.m." with the daily rates of "the previous business week"; "If Monday
# falls on a Federal Holiday, the data will be released on the following business day"
# (https://www.federalreserve.gov/releases/h10/default.htm, read 2026-12-23). A week's Monday to Friday values are first
# usable at the next Tuesday's close (8, 7, 6, 5, 4 days later), Wednesday's after a Monday holiday. ALFRED's first
# publication days agree on 99.95% of days for DTWEXBGS (2019-02 on) and 98.8% for DEXUSEU and DEXJPUS (2014-03 on);
# the rest were posted later (one day earlier). From 2006-05-22 to 2008-12 the Board posted a daily web update instead
# of the weekly release (https://www.federalreserve.gov/releases/H10/Update/): the rule is a few sessions late there.
H10 = WeeklyRelease("H.10", weekday=0, weeks_ahead=1, max_days=9)
# H.4.1 Factors Affecting Reserve Balances: "each Thursday, generally at 4:30 p.m.", with the levels of the day before;
# the next business day "when the regular publication date falls on a federal holiday"
# (https://www.federalreserve.gov/releases/h41/, read 2026-12-23). Usable on Friday (2 days, as before), one day later in
# a Thursday-holiday week. ALFRED agrees on 99.2% to 99.4% of weeks since 2010; the rest were posted later.
H41 = WeeklyRelease("H.4.1", weekday=3, weeks_ahead=0, max_days=3)

# Every daily exchange rate (DEXxxxx) and dollar index (DTWEXxxx) on FRED is H.10, registered below or not.
_H10_ID = re.compile(r"(DEX[A-Z]{4}|DTWEX[A-Z]+)")

# ---------------------------------------------------------------------------
# Publication lags (calendar days, conservative; or a weekly release rule)
# ---------------------------------------------------------------------------
# Monthly macro releases: CPI is published ~2 weeks after month *end*, i.e.
# ~45 days after the reference date FRED uses (month *start*). Employment
# data lands the first Friday after month end (~7 days after month end,
# ~38 days after month start) — we key lags off the FRED reference date.
#
# The statistical-release lags are the measured ones (G209, from G207): each is the largest delay
# since 2010 between the reference date and ALFRED's first publication day, outside the three federal
# shutdowns (2013-10, 2018-12 to 2019-01, 2025-10 to 2025-11). Every ordinary month is then covered; a
# lag long enough for a shutdown would hold back every month's value by up to a month. The shutdown
# months are NOT covered: under the new lags a value published late by a shutdown is still shown before
# it was public (CPI of 2013-09, published 2013-10-30, shows on 2013-10-27). Only the real first-print
# date fixes those, and revisions are a separate look-ahead: ``get_data`` serves today's revised values.
PUBLICATION_LAG_DAYS: Dict[str, Union[int, WeeklyRelease]] = {
    # Monthly, released mid-following-month (reference date = month start)
    "CPIAUCSL": 56,
    "CPILFESL": 56,
    "PCEPI": 63,
    "PCEPILFE": 63,
    "INDPRO": 48,
    "RSAFS": 48,
    "HOUST": 51,
    "PAYEMS": 40,
    "UNRATE": 40,
    # Quarterly, advance estimate ~30 days after quarter end
    # (reference date = quarter start -> ~120 days; measured 121, G209)
    "GDP": 121,
    "GDPC1": 121,
    # Z.1 Financial Accounts, nonfinancial corporate equities at market value (quarterly,
    # reference date = quarter start; Z.1 lands ~10-11 weeks after quarter end, so ~170 days
    # was assumed; measured 177 in 2013-Q2, G209); 2026-11-09, IDEA-017 equity valuation leg (market value / GDP)
    "NCBEILQ027S": 177,
    # Weekly balance sheet, H.4.1 (the rule above; G286, was 2 days)
    "WALCL": H41,
    "WTREGEN": H41,
    # H.4.1 Treasuries held outright by remaining maturity (Wednesday level, released
    # Thursday 16:30 ET); 2026-11-04, IDEA-005 Fed purchase share by sector
    "TREAST": H41,
    "TREAS15": H41,
    "TREAS1590": H41,
    "TREAS911Y": H41,
    "TREAS1T5": H41,
    "TREAS5T10": H41,
    "TREAS10Y": H41,
    "RRPONTSYD": 1,
    # H.4.1 reserve balances (week average, released Thursday) and H.8 total assets of
    # all commercial banks (Wednesday level, released the second Friday after);
    # 2026-11-06, IDEA-016 reserve drain in units of bank assets
    "WRESBAL": H41,
    "TLAACBW027SBOG": 10,
    "ICSA": 5,
    # Daily market-derived series (known by the next morning). For the Treasury yields and DTB3 the 1 day rests on
    # the Treasury's own posting, usually by 6 p.m. New York the same day; the Fed's H.15 (and FRED's copy of it) comes
    # at 4:15 p.m. on the next business day, so a live rule that reads FRED trades one session later (G286)
    "DGS2": 1,
    "DGS5": 1,
    "DGS10": 1,
    "DGS30": 1,
    "T10Y2Y": 1,
    "T10YIE": 1,
    # 10y TIPS real yield (H.15, daily, 2003+; published next business day) and the
    # Cleveland Fed model 10y expected inflation (monthly, dated the 1st, released about
    # mid-month; 30 days is conservative); 2026-11-30, IDEA-063 TIPS liquidity premium
    "DFII10": 1,
    "EXPINF10YR": 30,
    "DFF": 1,
    "DTB3": 1,  # risk-free rate for the review's cash leg / excess returns
    "IORB": 1,
    "BAMLH0A0HYM2": 1,
    "BAMLC0A0CM": 1,
    # Moody's Baa corporate yield minus the 10y Treasury (daily, 1986+); 2026-11-09,
    # IDEA-017 credit-vs-equity valuation wedge (the ICE OAS series only start 2023-10)
    "BAA10Y": 1,
    "VIXCLS": 1,
    "VXVCLS": 1,  # CBOE 3-month VIX (VIX3M); 2026-10-25, IDEA-047 term-structure gate
    # Exchange rates and the dollar index, H.10: daily values, published once a week (the rule above; G286, was 1 day)
    "DTWEXBGS": H10,
    "DEXUSEU": H10,
    "DEXJPUS": H10,
    # G297: the Fed's old G-10 index of the dollar (March 1973 = 100), ended with 1998.
    # TWEX is weekly, dated the Wednesday that ends its week: usable the day after the next Monday's H.10, as
    # DTWEXBGS. Today's release calendar: in the 1980s H.10 also came out on a Tuesday, Wednesday or Friday, so a
    # study of those years should ask for a value some days older than this rule requires.
    "TWEX": H10,
    # TWEXMTHY is a month's average, dated the month's first day, released in G.5 early in the next month. 45 days
    # from the reference date is the middle of that month; conservative, not measured on old releases.
    "TWEXMTHY": 45,
    # OECD MEI, monthly, published with the aggregation lag typical of the
    # monthly bucket above
    "IRLTLT01JPM156N": 45,
    # 2026-12-19, G166 (ingested for G160's foreign check): OECD MEI monthly averages, same 45 days as
    # IRLTLT01JPM156N. No documented OECD release lag found; FRED's updates of an MEI share-price series
    # (Feb 2026 on Mar 16, May 2026 on Jun 15) land 43-45 days after the reference date.
    "IRLTLT01DEM156N": 45,  # Germany long-term government bond yield
    "IRLTLT01GBM156N": 45,  # UK long-term government bond yield
    "IR3TIB01DEM156N": 45,  # Germany 3-month interbank rate
    "IR3TIB01GBM156N": 45,  # UK 3-month interbank rate
    "IR3TIB01JPM156N": 45,  # Japan 3-month interbank rate (from 2002-04)
    "SPASTT01DEM661N": 45,  # Germany share price index (price only)
    "SPASTT01GBM661N": 45,  # UK share price index (price only)
    "SPASTT01JPM661N": 45,  # Japan share price index (price only)
    # 2026-12-21, G206 (IDEA-106), PROPOSAL waiting for the owner's data sign-off: the largest day of first
    # publication after the reference month's start, measured on ALFRED for 2016-03..2025-08 (114 months;
    # verify_alfred report of 2026-12-21). Used only on the latest-vintage path; the IDEA-106 study reads
    # each value on its own ALFRED publication day instead. Median in brackets.
    # Michigan: largest release day 57 on Michigan's own dates [26]; FRED, the live source, posts ~4 weeks later,
    # so 57 + 35 (IDEA-106 plan §2d)
    "UMCSENT": 92,
    "GACDFSA066MSFRBPHI": 26,  # Philadelphia Fed, seasonally adjusted [17]
    "NOCDFSA066MSFRBPHI": 26,
    "GACDFNA066MNFRBPHI": 26,  # same, not seasonally adjusted [17]
    "NOCDFNA066MNFRBPHI": 26,
    "GACDISA066MSFRBNY": 17,  # New York Fed Empire State [14]
    "NOCDISA066MSFRBNY": 17,
    "GACDINA066MNFRBNY": 17,
    "NOCDINA066MNFRBNY": 17,
    "BACTSAMFRBDAL": 32,  # Dallas Fed: last Monday of the reference month, Tuesday after a holiday (its calendar;
    "BACTUAMFRBDAL": 32,  # ALFRED dates run one release late in 8 months, G207) [27]
    "DGORDER": 82,  # durable goods orders, the 2018-19 shutdown included [55]
    # 2026-12-22, G245 (exploration report on credit and the business cycle). Measured as G209 does: the largest delay
    # since 2010 between the reference date and ALFRED's first publication day, outside the three federal shutdowns
    # (fetch of every release, 2026-12-22; 203 months each). Moody's Aaa and Baa: 49 (2017-05 and 2017-02), outside one
    # batch of 2017-03-22 that published 2016-10 to 2017-01 at once, 80 to 172 days late (cause not stated by FRED;
    # covering it would hold every month back five months, so it stays uncovered, like a shutdown); median 32,
    # 1996-2009 at most 38. The H.15 10-year and the effective funds rate: 44 (2015-08); median 31, 1996-2009 at most 38.
    "BAA": 49,
    "AAA": 49,
    "GS10": 44,
    "FEDFUNDS": 44,
    # Senior Loan Officer Survey, net share of banks tightening C&I standards to large and middle-market firms,
    # quarterly, dated the quarter's first day. ALFRED from 2010: at most 46 (2010-07). Before, the Fed's archive
    # (federalreserve.gov/boarddocs/snloansurvey, read 2026-12-22): 1997-2002 surveys ran in Jan, May, Aug and Nov and
    # came out as late as 2000-08-25 and 1998-05-26, 55 days after the quarter's first day; FRED's 1998-10-01 value
    # (36.4) is the November survey, not the special one of September. 1990-1996 is not in that archive: unmeasured,
    # the same schedule assumed.
    "DRTSCILM": 55,
    # NBER recession indicator (1 from the month after a peak through the trough). A month's value is known only once
    # the committee announces the turning point: the longest delay since 1980 is the March 1991 trough, announced
    # 1992-12-22, 662 days after 1991-03-01; 700 with FRED's posting. Description only; pages read the announcement
    # dates themselves (knowledge/shared/eda/nber_cycles.yaml).
    "USREC": 700,
}

# Fallback lags by inferred reference-period spacing (calendar days).
_FALLBACK_BY_SPACING = [
    (3, 1),  # ~daily -> 1 day
    (10, 7),  # ~weekly -> 7 days
    (45, 45),  # ~monthly -> 45 days (conservative)
    (120, 120),  # ~quarterly -> 120 days
]
_DEFAULT_LAG = 45


def release_rule(series_id: str) -> Optional[WeeklyRelease]:
    """The weekly release that publishes ``series_id``, or None when it has a fixed lag."""
    entry = PUBLICATION_LAG_DAYS.get(series_id)
    if isinstance(entry, WeeklyRelease):
        return entry
    if entry is None and _H10_ID.fullmatch(series_id):
        return H10
    return None


def available_dates(series_id: str, reference_dates: Iterable) -> pd.DatetimeIndex:
    """The first day whose New York close can use each observation, in the order given.

    The one place that turns a reference date into an availability date: the
    series' release rule, or its registered (else inferred) lag in calendar days.
    """
    ref = pd.DatetimeIndex(pd.to_datetime(reference_dates))
    rule = release_rule(series_id)
    if rule is not None:
        return rule.available(ref)
    return ref + pd.Timedelta(days=get_publication_lag(series_id, ref.to_series()))


def hold_until_release(df: pd.DataFrame, id_col: str = "series_id") -> pd.DataFrame:
    """Move ``date`` to the later of itself and the series' weekly release.

    For frames already dated by a stored availability (the lake's
    ``value_available_at``), which can predate the rule. Series with a fixed lag
    keep their stored date. Rows are sorted by (date, id, reference_date).
    """
    if df.empty:
        return df
    out = df.copy()
    for sid in out[id_col].unique():
        rule = release_rule(str(sid))
        if rule is None:
            continue
        rows = out[id_col] == sid
        stored = pd.DatetimeIndex(out.loc[rows, "date"])
        released = rule.available(out.loc[rows, "reference_date"])
        released = released.as_unit(stored.unit)  # pandas 2.1 refuses mixed units
        out.loc[rows, "date"] = stored.where(stored >= released, released)
    return out.sort_values(["date", id_col, "reference_date"]).reset_index(drop=True)


def get_publication_lag(
    series_id: str,
    dates: Optional[pd.Series] = None,
) -> int:
    """Return the publication lag (calendar days) for a series.

    Known series use :data:`PUBLICATION_LAG_DAYS`. Unknown series fall back
    to a conservative lag inferred from the spacing of ``dates`` (daily ->
    1d, weekly -> 7d, monthly -> 45d, quarterly -> 120d) and log a warning
    so the table can be extended deliberately.

    A series published by a weekly release rule has no single lag and raises
    ``ValueError``: use :func:`available_dates`.
    """
    rule = release_rule(series_id)
    if rule is not None:
        raise ValueError(
            f"{series_id} is published by the weekly {rule.name} release: its lag depends on the "
            "day; use pit.available_dates(series_id, reference_dates)"
        )
    if series_id in PUBLICATION_LAG_DAYS:
        return PUBLICATION_LAG_DAYS[series_id]

    lag = _DEFAULT_LAG
    if dates is not None and len(dates) >= 3:
        spacing = (
            pd.to_datetime(pd.Series(dates).sort_values())
            .diff()
            .dt.days.dropna()
            .median()
        )
        for max_spacing, fallback in _FALLBACK_BY_SPACING:
            if spacing <= max_spacing:
                lag = fallback
                break
        else:
            lag = 120
    logger.warning(
        "PIT: no publication lag registered for '%s'; using conservative "
        "fallback of %d days. Add it to PUBLICATION_LAG_DAYS.",
        series_id,
        lag,
    )
    return lag


def apply_publication_lag(
    df: pd.DataFrame,
    lag_days: Optional[int] = None,
) -> pd.DataFrame:
    """Shift macro observations from reference date to availability date.

    Args:
        df: Long-format macro frame with columns ``(date, series_id, value)``
            (the ``get_data`` macro schema).
        lag_days: Override lag for *all* rows. When None (default), each
            series uses its release rule or registered/inferred lag.

    Returns:
        A copy with ``date`` moved forward to the availability date and the
        original reference date preserved in ``reference_date``. Rows are
        re-sorted by (series_id, date, reference_date).
    """
    if df is None or df.empty:
        return df
    required = {"date", "series_id", "value"}
    if not required.issubset(df.columns):
        raise ValueError(
            f"apply_publication_lag expects columns {sorted(required)}, "
            f"got {list(df.columns)}"
        )

    out = df.copy()
    out["date"] = pd.to_datetime(out["date"])
    out["reference_date"] = out["date"]

    if lag_days is not None:
        out["date"] = out["date"] + pd.to_timedelta(int(lag_days), unit="D")
    else:
        shifted = []
        for sid, grp in out.groupby("series_id"):
            grp = grp.copy()
            grp["date"] = available_dates(str(sid), grp["reference_date"])
            shifted.append(grp)
        out = pd.concat(shifted, ignore_index=True)

    by = ["series_id", "date", "reference_date"]
    return out.sort_values(by).reset_index(drop=True)


def as_of_series(
    df: pd.DataFrame,
    series_id: str,
    index: pd.DatetimeIndex,
) -> pd.Series:
    """Return a PIT-safe daily series aligned to ``index`` via as-of ffill.

    ``df`` must already be availability-dated (output of
    :func:`apply_publication_lag`). At each index date *t* the value is the
    most recent observation published on or before *t*.
    """
    sub = df[df["series_id"].str.upper() == series_id.upper()]
    if sub.empty:
        return pd.Series(index=index, dtype=float, name=series_id)
    if "reference_date" in sub.columns:
        sub = sub.sort_values("reference_date", kind="stable")
    s = sub.set_index(pd.to_datetime(sub["date"]))["value"].astype(float)
    # Observations published together share a date: keep the latest reference date.
    s = s.sort_index(kind="stable")
    s = s[~s.index.duplicated(keep="last")]
    return s.reindex(index.union(s.index)).ffill().reindex(index).rename(series_id)


def as_of(
    values: pd.Series | pd.DataFrame, days: pd.DatetimeIndex
) -> pd.Series | pd.DataFrame:
    """The last value of each column published on or before each of ``days``.

    :func:`as_of_series` for a Series or a date x series frame that is already dated by
    availability (``bundle.macro()``, the EDA's ``load_fred``). NaN before a column's first
    value. Both short forms lose values on such a frame:

    * ``x.reindex(days).ffill()``: a Friday close is dated Saturday, so it is dropped and
      Monday shows Thursday's (G123);
    * ``x.reindex(days, method="ffill")``: it looks rows up by date, and a frame of several
      series is blank on a date only another series has. ``.fillna(0)`` then made the bill
      rate zero: no interest on 126 sessions of one EDA (G129).
    """
    out = values.sort_index(kind="stable")
    out = out[~out.index.duplicated(keep="last")]
    sessions = pd.DatetimeIndex(days)
    return out.reindex(sessions.union(out.index)).ffill().reindex(sessions)


__all__ = [
    "H10",
    "H41",
    "PUBLICATION_LAG_DAYS",
    "WeeklyRelease",
    "available_dates",
    "hold_until_release",
    "release_rule",
    "get_publication_lag",
    "apply_publication_lag",
    "as_of",
    "as_of_series",
]
