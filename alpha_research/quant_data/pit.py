# 2026-12-21, G209: the lags of the statistical releases are the measured ones (G207, PR 390: the largest delay since
# 2010 outside the three federal shutdowns, from ALFRED's first-publication dates): CPI and core CPI 45 -> 56, PCE and
# core PCE 60 -> 63, INDPRO 45 -> 48, RSAFS 45 -> 48, HOUST 48 -> 51, PAYEMS and UNRATE 38 -> 40, GDP and GDPC1
# 120 -> 121, Z.1 equities 170 -> 177. Owner by voice 2026-12-21: the lead decides. Shutdown months stay early (see the
# note above PUBLICATION_LAG_DAYS); recorded runs are not re-run.
"""Point-in-time (PIT) discipline for macro/FRED series.

FRED timestamps observations by **reference period**, not by publication
date: the CPI row dated 2024-01-01 describes January but was not public
until mid-February. Any backtest that joins raw FRED data on its reference
date is look-ahead biased.

This module shifts each observation's date to a conservative estimate of
its **availability date** (reference date + publication lag), so that a
standard as-of/ffill join only ever sees published values.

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
from typing import Dict, Optional

import pandas as pd

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Publication lags (calendar days, conservative)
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
PUBLICATION_LAG_DAYS: Dict[str, int] = {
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
    # Weekly balance-sheet style (published within days of reference)
    "WALCL": 2,
    "WTREGEN": 2,
    # H.4.1 Treasuries held outright by remaining maturity (Wednesday level, released
    # Thursday 16:30 ET); 2026-11-04, IDEA-005 Fed purchase share by sector
    "TREAST": 2,
    "TREAS15": 2,
    "TREAS1590": 2,
    "TREAS911Y": 2,
    "TREAS1T5": 2,
    "TREAS5T10": 2,
    "TREAS10Y": 2,
    "RRPONTSYD": 1,
    # H.4.1 reserve balances (week average, released Thursday) and H.8 total assets of
    # all commercial banks (Wednesday level, released the second Friday after);
    # 2026-11-06, IDEA-016 reserve drain in units of bank assets
    "WRESBAL": 2,
    "TLAACBW027SBOG": 10,
    "ICSA": 5,
    # Daily market-derived series (published next business day)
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
    "DTWEXBGS": 1,
    "DEXUSEU": 1,
    "DEXJPUS": 1,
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


def get_publication_lag(
    series_id: str,
    dates: Optional[pd.Series] = None,
) -> int:
    """Return the publication lag (calendar days) for a series.

    Known series use :data:`PUBLICATION_LAG_DAYS`. Unknown series fall back
    to a conservative lag inferred from the spacing of ``dates`` (daily ->
    1d, weekly -> 7d, monthly -> 45d, quarterly -> 120d) and log a warning
    so the table can be extended deliberately.
    """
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
            series uses its registered/inferred lag.

    Returns:
        A copy with ``date`` moved forward to the availability date and the
        original reference date preserved in ``reference_date``. Rows are
        re-sorted by (series_id, date).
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
            lag = get_publication_lag(str(sid), grp["reference_date"])
            grp = grp.copy()
            grp["date"] = grp["reference_date"] + pd.to_timedelta(lag, unit="D")
            shifted.append(grp)
        out = pd.concat(shifted, ignore_index=True)

    return out.sort_values(["series_id", "date"]).reset_index(drop=True)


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
    s = sub.set_index(pd.to_datetime(sub["date"]))["value"].sort_index().astype(float)
    # Collapse duplicate availability dates (revisions): keep the latest.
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
    out = values.sort_index()
    out = out[~out.index.duplicated(keep="last")]
    sessions = pd.DatetimeIndex(days)
    return out.reindex(sessions.union(out.index)).ffill().reindex(sessions)


__all__ = [
    "PUBLICATION_LAG_DAYS",
    "get_publication_lag",
    "apply_publication_lag",
    "as_of",
    "as_of_series",
]
