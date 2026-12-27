"""Verify the comparison-line funds (``yfinance/bars/benchmark_etf/1d``, G312). PASS / WARN / FAIL per check.

QQQ (Nasdaq-100) and DIA (Dow Jones Industrial Average) are display data: comparison lines on charts, DX217. No
strategy universe, test or gate reads them.

  L0-L4, L7  the ETF checks of :mod:`verify_etf` (snapshot hashes, schema, NYSE calendar, OHLC, total return against
      Yahoo's Adj Close, vendor revisions), one line per fund.
  L2  same_sessions_as_spy   over the days both datasets cover, the sessions of SPY in ``etf_us``: none missing and
      none extra, else FAIL.
  L3  total_return_rebuilt   ``ret_total`` rebuilt from the clean close, dividend, capital gain and split ratio,
      within 1e-9 on every day, else FAIL.
  L6  split golden value, first trading day and the list of splits, from the public record: FAIL if not equal.
  L5  calendar_year_returns  calendar-year total returns against the NAV-basis returns the funds' own prospectuses
      state (``PUBLISHED``). Ours is close to close with distributions reinvested at the ex-date close. The limits were
      fixed on 2026-12-28, before any published value was read:
        |ours - published| <= 0.25 points  PASS: the noise of a right series (two-decimal rounding, the last trade
                           against NAV on the two year-end days, reinvestment at the ex date against the pay date).
        <= 1.00 point      WARN: more than that noise, still below a year of DIA's dividends (about 2 points). Until
                           2008 both funds traded on the AMEX, for years of it to 16:15, and NAV is struck at 16:00.
        > 1.00 point       FAIL: a year of DIA's dividends lost, a split not applied, the other fund.
                           Beside each year of 1999-2003, shown and never graded: the same gap after the two
                           year-end closes are put on the level of the fund's index (``INDEX_YEAR_END``). Added on
                           2026-12-28 after the first read, to tell a wrong series from a last trade away from NAV.
  L5  dividends_per_fiscal_year   the dividends and capital gains by ex-date, summed over each fiscal year (QQQ ends
      30 September, DIA 31 October), against the distributions per unit in the trusts' SEC filings
      (``FILED_DISTRIBUTIONS``). Filed in cents: a gap above 0.015 a share is a FAIL. Added on 2026-12-28 after a
      review found rows missing, doubled and extra that the checks above let through: they all use the vendor's own
      dividend list. A special payment is in the filed total and passes.
  L2  dividend_schedule      spacing and count of the ex-dates (QQQ four a year from 2006, DIA twelve), without the
      known special payments (``SPECIAL_PAYMENTS``): odd gaps and years are a WARN with their dates, for review.
  L5  funds_not_swapped      each fund's mean gap to its own published years against the same series' mean gap to the
      other fund's years: ratio <= 0.25 PASS, < 1 WARN, else FAIL.
  L3  ten_largest_moves      beside SPY's move of the same day. A move of more than 8% that SPY does not confirm (SPY
      less than 2% in the same direction: smaller, flat or the other way), or that has no SPY day, is a WARN.
  L5  second_vendor_daily    always SKIP: no second price vendor is compared day by day.

The sign-off is the owner's.

Usage:
  python -m alpha_research.quant_data.verify_benchmark_etf [--out DIR] [--no-record]
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path
from typing import Any, Optional, Sequence

import numpy as np
import pandas as pd

from alpha_research.quant_data import verify_etf
from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.pipelines.ingest_etf_bars import (
    BARS_ID,
    BENCHMARK_ETFS,
    BENCHMARK_UNIVERSE,
    dataset_ids,
)
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetLayer
from alpha_research.quant_data.verify_kit import (
    FAIL,
    PASS,
    SKIP,
    WARN,
    Checks,
    band,
    finish,
)

PASS_GAP, WARN_GAP = 0.25, 1.00  # percentage points of one calendar year
SWAP_PASS_RATIO = 0.25
REBUILD_TOL = 1e-9
BIG_MOVE, SPY_CONFIRM = 0.08, 0.02

_SEC = "https://www.sec.gov/Archives/edgar/data"
_QQQ, _DIA = f"{_SEC}/1067839", f"{_SEC}/1041130"
# QQQ 2000-2002 and 2003: the bar chart of the January 2004 prospectus (its values come without year labels in the
# text; they are matched in chart order, 2003 by the table's one-year figure). DIA 1999-2002: the labelled bar chart
# of the February 2003 prospectus. Every other year: the "past one year, before taxes" figure of the prospectus of
# the following winter.
_QQQ_2004 = f"{_QQQ}/000120677404000023/d13831.txt"
_DIA_2003 = f"{_DIA}/000093041303000587/c26306_485bpos-.txt"

#: symbol -> year -> (NAV total return in percent, the page it was read on, 2026-12-28)
PUBLISHED: dict[str, dict[int, tuple[float, str]]] = {
    "QQQ": {
        2000: (-36.93, _QQQ_2004),
        2001: (-32.78, _QQQ_2004),
        2002: (-37.66, _QQQ_2004),
        2003: (49.17, _QQQ_2004),
        2008: (-41.68, f"{_QQQ}/000120677409000129/powershares_485bpos.htm"),
        2011: (3.44, f"{_QQQ}/000110465912006108/a11-30095_1497.htm"),
        2018: (-0.13, f"{_QQQ}/000119312519021082/d677442d485bpos.htm"),
        2020: (48.63, f"{_QQQ}/000119312521019335/d78829d485bpos.htm"),
        2022: (-32.51, f"{_QQQ}/000119312523017732/d365144d485bpos.htm"),
        2023: (54.73, f"{_QQQ}/000119312524016662/d881880d485bpos.htm"),
    },
    "DIA": {
        1999: (26.92, _DIA_2003),
        2000: (-4.85, _DIA_2003),
        2001: (-5.53, _DIA_2003),
        2002: (-15.10, _DIA_2003),
        2008: (-31.92, f"{_DIA}/000095012309003691/y01059e485bpos.htm"),
        2012: (9.99, f"{_DIA}/000119312513076798/d477369d497.htm"),
        2018: (-3.60, f"{_DIA}/000119312519035635/d653095d485bpos.htm"),
        2020: (9.65, f"{_DIA}/000119312521036032/d116465d485bpos.htm"),
        2022: (-6.98, f"{_DIA}/000119312523050998/d624985d485bpos.htm"),
        2023: (15.96, f"{_DIA}/000119312524046158/d745996d485bpos.htm"),
    },
}

# Distributions per unit, net investment income, by fiscal year, from the financial highlights of the trusts' filings
# on sec.gov (read 2026-12-28). QQQ's fiscal year ends 30 September, DIA's 31 October. DIA's fiscal 2025 is the
# comparison column of the semiannual report to 2026-04-30. DIA's fiscal 2026 is not filed yet.
_QF, _DF = f"{_QQQ}/", f"{_DIA}/"
_Q09 = _QF + "000120677409000129/powershares_485bpos.htm"
_Q13 = _QF + "000110465914003107/a13-21957_1n30b2.htm"
_Q18 = _QF + "000119312519021082/d677442d485bpos.htm"
_Q23 = _QF + "000119312524016662/d881880d485bpos.htm"
_Q26 = _QF + "000110465926138863/tm2629021d1_485bpos.htm"
_D03 = _DF + "000095013604000565/file001.htm"
_D08 = _DF + "000095012309003691/y01059e485bpos.htm"
_D13 = _DF + "000119312514060322/d632035d485bpos.htm"
_D18 = _DF + "000119312519035635/d653095d485bpos.htm"
_D24 = _DF + "000119312525034807/d909573d485bpos.htm"
_D26 = _DF + "000119312526290785/d163486dn30d.htm"


def _filed(url: str, first: int, *amounts: float) -> dict[int, tuple[float, str]]:
    return {first + i: (amount, url) for i, amount in enumerate(amounts)}


#: symbol -> fiscal year -> (dollars per unit, the page it was read on)
FILED_DISTRIBUTIONS: dict[str, dict[int, tuple[float, str]]] = {
    "QQQ": {
        **_filed(_Q09, 2004, 0.01, 0.41, 0.18, 0.14, 0.15),
        **_filed(_Q13, 2009, 0.18, 0.33, 0.41, 0.62, 0.99),
        **_filed(_Q18, 2014, 1.34, 1.15, 1.24, 1.33, 1.31),
        **_filed(_Q23, 2019, 1.54, 1.63, 1.77, 1.97, 2.17),
        **_filed(_Q26, 2024, 3.04, 2.84, 3.09),
    },
    "DIA": {
        **_filed(_DIA_2003, 1998, 1.00),
        **_filed(_D03, 1999, 1.48, 1.48, 1.59, 1.68, 1.88),
        **_filed(_D08, 2004, 1.94, 2.44, 2.41, 2.70, 3.02),
        **_filed(_D13, 2009, 2.68, 2.63, 3.20, 3.22, 3.48),
        **_filed(_D18, 2014, 3.46, 3.91, 4.48, 4.72, 5.13),
        **_filed(_D24, 2019, 5.79, 5.87, 5.62, 6.27, 6.70, 6.88),
        **_filed(_D26, 2025, 6.75),
    },
}
FISCAL_END_MONTH = {"QQQ": 9, "DIA": 10}
#: filed in cents, the vendor's amounts in tenths of a cent: rounding alone stays under this
DIVIDEND_TOL = 0.015
#: symbol -> (first year counted, payments a year, least and most days between two ex-dates)
SCHEDULE = {"QQQ": (2006, 4, 60, 125), "DIA": (1998, 12, 20, 45)}
#: real payments outside the schedule: both are in the filed fiscal-year totals
SPECIAL_PAYMENTS = {"QQQ": ["2023-12-27"], "DIA": ["2004-11-15"]}

#: symbol -> year -> (index value at the year's last close, index points per share, as traded). Only for the
#: diagnostic beside the early years. Read in the two prospectuses named above.
INDEX_YEAR_END: dict[str, dict[int, tuple[float, int]]] = {
    "QQQ": {
        1999: (3707.83, 20),  # before the 2-for-1 split
        2000: (2341.70, 40),
        2001: (1577.05, 40),
        2002: (984.36, 40),
        2003: (1467.92, 40),
    },
    "DIA": {
        1998: (9181.43, 100),
        1999: (11497.12, 100),
        2000: (10786.85, 100),
        2001: (10021.50, 100),
        2002: (8341.63, 100),
    },
}

_QQQ_NEWS = "https://mondovisione.com/news/nasdaq100-index-tracking-stock-celebrates-stellar-first-year-2011124"
#: symbol -> (first trading day, source)
FIRST_SESSION = {
    "QQQ": ("1999-03-10", _QQQ_NEWS),
    "DIA": (
        "1998-01-20",
        "https://www.govinfo.gov/content/pkg/FR-1998-01-29/html/98-2188.htm",
    ),
}
#: symbol -> every split, ex-date -> new shares per old share. QQQ's 2-for-1 took effect before the open of
#: 2000-03-20 (``_QQQ_NEWS``; the prospectus names the pay date, 2000-03-17). No split of DIA is on record.
SPLITS: dict[str, dict[str, float]] = {"QQQ": {"2000-03-20": 2.0}, "DIA": {}}
GOLDEN = [("QQQ", "2000-03-20", "split_ratio", 2.0)]


def same_sessions(fund: pd.Series, spy: pd.Series) -> tuple[str, dict[str, Any]]:
    """Both arguments are session dates. Compared over the days both series cover."""
    a, b = pd.DatetimeIndex(fund), pd.DatetimeIndex(spy)
    first, last = max(a.min(), b.min()), min(a.max(), b.max())
    a, b = a[(a >= first) & (a <= last)], b[(b >= first) & (b <= last)]
    missing, extra = b.difference(a), a.difference(b)
    twice = int(a.duplicated().sum())
    detail = {
        "common": [str(first.date()), str(last.date())],
        "spy_sessions": len(b),
        "missing": len(missing),
        "extra": len(extra),
        "doubled": twice,
        "missing_dates": [str(d.date()) for d in missing[:10]],
        "extra_dates": [str(d.date()) for d in extra[:10]],
    }
    return (FAIL if len(missing) or len(extra) or twice else PASS), detail


def rebuild_returns(
    bars: pd.DataFrame, actions: pd.DataFrame
) -> tuple[str, dict[str, Any]]:
    """``ret = (close + dividend + capital gain) x split ratio / previous close - 1``, prices as traded."""
    days = pd.DatetimeIndex(bars["session_date"])
    lost = pd.DatetimeIndex(actions["ex_date"]).difference(days)
    at = actions.set_index("ex_date").reindex(days)
    paid = at["dividend"].fillna(0).to_numpy() + at["capital_gain"].fillna(0).to_numpy()
    ratio = at["split_ratio"].fillna(1).to_numpy()
    close = bars["close"].to_numpy()
    want = (close[1:] + paid[1:]) * ratio[1:] / close[:-1] - 1
    got = bars["ret_total"].to_numpy()
    gap = np.abs(got[1:] - want)
    off = ~(gap <= REBUILD_TOL)  # a missing return counts as off
    detail = {
        "days": int(len(want)),
        "days_off": int(off.sum()),
        "dates": [str(d.date()) for d in days[1:][off][:10]],
        "worst_gap": float(np.nanmax(gap)) if len(gap) else None,
        "actions_off_a_session": [str(d.date()) for d in lost[:10]],
        "first_day_empty": bool(np.isnan(got[0])),
    }
    ok = not off.any() and not len(lost) and detail["first_day_empty"]
    return (PASS if ok else FAIL), detail


def year_return(bars: pd.DataFrame, year: int) -> Optional[float]:
    """Total return of one calendar year in percent; None unless the series has sessions before and after it."""
    days = pd.DatetimeIndex(bars["session_date"])
    inside = days.year == year
    if not inside.any() or days.min().year >= year or days.max().year <= year:
        return None
    return float(100 * ((1 + bars.loc[inside, "ret_total"]).prod(skipna=False) - 1))


def on_index_level(
    bars: pd.DataFrame, year: int, index: dict[int, tuple[float, int]]
) -> Optional[float]:
    """The year's return in percent with both year-end closes moved to ``index / points per share``, about NAV."""
    got = year_return(bars, year)
    if got is None or year not in index or year - 1 not in index:
        return None
    closes = bars.set_index("session_date")["close"]
    premium = []
    for y in (year - 1, year):
        level, per_share = index[y]
        premium.append(closes[closes.index.year == y].iloc[-1] / (level / per_share))
    return float(100 * ((1 + got / 100) * premium[0] / premium[1] - 1))


def published_years(
    bars: pd.DataFrame,
    published: dict[int, tuple[float, str]],
    index: Optional[dict[int, tuple[float, int]]] = None,
) -> tuple[str, dict[str, Any]]:
    years, grades, gaps = {}, [], {}
    for year, (want, _) in sorted(published.items()):
        got = year_return(bars, year)
        if got is None or got != got:
            grades.append(FAIL)
            years[str(year)] = {"published": want, "ours": None}
            continue
        gap = got - want
        gaps[year] = abs(gap)
        grades.append(
            band(abs(gap), pass_at=PASS_GAP, warn_at=WARN_GAP, higher_is_better=False)
        )
        years[str(year)] = {
            "published": want,
            "ours": round(got, 2),
            "gap": round(gap, 2),
            "grade": grades[-1],
        }
        moved = on_index_level(bars, year, index or {})
        if moved is not None:
            years[str(year)]["gap_on_index_level_not_graded"] = round(moved - want, 2)
    status = next((s for s in (FAIL, WARN, PASS) if s in grades), FAIL)
    worst = max(gaps, key=gaps.get) if gaps else None
    return status, {
        "years_compared": len(gaps),
        "within_0.25": grades.count(PASS),
        "worst_gap_points": round(gaps[worst], 2) if worst else None,
        "worst_year": worst,
        "basis": "NAV, before taxes",
        "years": years,
    }


def not_swapped(
    bars: dict[str, pd.DataFrame],
    published: dict[str, dict[int, tuple[float, str]]],
) -> tuple[str, dict[str, Any]]:
    """Each series must sit far closer to its own fund's published years than to the other fund's."""

    def mean_gap(frame: pd.DataFrame, table: dict[int, tuple[float, str]]) -> float:
        got = [(year_return(frame, y), want) for y, (want, _) in table.items()]
        gaps = [abs(g - w) for g, w in got if g is not None]
        return float(np.mean(gaps)) if gaps else float("nan")

    detail, grades = {}, []
    for symbol, frame in bars.items():
        other = next(s for s in published if s != symbol)
        own = mean_gap(frame, published[symbol])
        cross = mean_gap(frame, published[other])
        ratio = own / cross if cross > 0 else float("nan")
        grades.append(PASS if ratio <= SWAP_PASS_RATIO else WARN if ratio < 1 else FAIL)
        detail[symbol] = {
            "mean_gap_own": round(own, 2),
            "mean_gap_other": round(cross, 2),
            "ratio": round(ratio, 3),
        }
    status = next((s for s in (FAIL, WARN, PASS) if s in grades), FAIL)
    return status, detail


def _paid(actions: pd.DataFrame) -> pd.Series:
    """Dividend plus capital gain by ex-date, the days with a payment only."""
    at = actions.set_index("ex_date")
    paid = at["dividend"].fillna(0) + at["capital_gain"].fillna(0)
    return paid[paid > 0].sort_index()


def fiscal_dividends(
    bars: pd.DataFrame,
    actions: pd.DataFrame,
    filed: dict[int, tuple[float, str]],
    end_month: int,
) -> tuple[str, dict[str, Any]]:
    """Sum of the ex-date amounts of each fiscal year against the filed distributions per unit."""
    days = pd.DatetimeIndex(bars["session_date"])
    paid = _paid(actions)
    fiscal = paid.index.year + (paid.index.month > end_month)
    years, off = {}, []
    for year, (want, _) in sorted(filed.items()):
        end = pd.Timestamp(year, end_month, 1) + pd.offsets.MonthEnd(0)
        # the data must reach the year's last weeks (the last month's ex-date is past by then)
        if days.max() < end - pd.Timedelta(days=5):
            years[str(year)] = {"filed": want, "ours": None}
            off.append(year)
            continue
        got = float(paid[fiscal == year].sum())
        years[str(year)] = {
            "filed": want,
            "ours": round(got, 3),
            "gap": round(got - want, 3),
        }
        if abs(got - want) > DIVIDEND_TOL:
            off.append(year)
    detail = {
        "years_compared": len(filed),
        "years_off": off,
        "not_compared": sorted({int(y) for y in fiscal} - set(filed)),
        "years": years,
    }
    return (FAIL if off or not filed else PASS), detail


def dividend_schedule(
    bars: pd.DataFrame,
    actions: pd.DataFrame,
    schedule: tuple[int, int, int, int],
    special: Sequence[str] = (),
) -> tuple[str, dict[str, Any]]:
    """Odd gaps between ex-dates and complete years with another number of payments: listed for review."""
    first_year, per_year, least, most = schedule
    days = pd.DatetimeIndex(bars["session_date"])
    paid = _paid(actions).drop(pd.to_datetime(list(special)), errors="ignore")
    dates = paid.index[paid.index.year >= first_year]
    gaps = [
        [str(a.date()), str(b.date()), int((b - a).days)]
        for a, b in zip(dates[:-1], dates[1:])
        if not least <= (b - a).days <= most
    ]
    if len(dates) and (days.max() - dates[-1]).days > most:
        gaps.append([str(dates[-1].date()), None, int((days.max() - dates[-1]).days)])
    counts = {}
    for year in range(max(first_year, days.min().year + 1), days.max().year):
        n = int((dates.year == year).sum())
        if n != per_year:
            counts[str(year)] = n
    return (WARN if gaps or counts or not len(dates) else PASS), {
        "per_year": per_year,
        "from": first_year,
        "odd_gaps_days": gaps,
        "years_with_another_count": counts,
        "special_payments_left_out": list(special),
    }


def first_session(bars: pd.DataFrame, want: str) -> tuple[str, dict[str, Any]]:
    got = str(pd.DatetimeIndex(bars["session_date"]).min().date())
    return (PASS if got == want else FAIL), {"first": got, "public_record": want}


def splits(actions: pd.DataFrame, want: dict[str, float]) -> tuple[str, dict[str, Any]]:
    """Every split in the actions table, against the public record: no other, none missing."""
    rows = actions[actions["split_ratio"] != 1]
    got = {str(d.date()): float(r) for d, r in zip(rows.ex_date, rows.split_ratio)}
    return (PASS if got == want else FAIL), {"splits": got, "public_record": want}


def largest_moves(
    bars: pd.DataFrame, spy: pd.DataFrame, n: int = 10
) -> tuple[str, dict[str, Any]]:
    fund = bars.set_index("session_date")["ret_total"].dropna()
    market = spy.drop_duplicates("session_date").set_index("session_date")["ret_total"]
    top = fund.loc[fund.abs().sort_values(ascending=False).index[:n]]
    days, flagged = {}, []
    for day, move in top.items():
        other = market.get(day, float("nan"))
        days[str(day.date())] = [
            round(100 * float(move), 2),
            None if other != other else round(100 * float(other), 2),
        ]
        confirmed = np.sign(move) * other >= SPY_CONFIRM  # False when SPY has no day
        if abs(move) > BIG_MOVE and not confirmed:
            flagged.append(str(day.date()))
    return (WARN if flagged else PASS), {
        "flagged": flagged,
        "fund_pct_and_spy_pct": days,
    }


def _clean(lake: DataLakeConfig, dataset_id: Any, symbol: str) -> Path:
    root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=dataset_id)
    return root / f"symbol={symbol}" / "part-000.parquet"


def verify(
    settings: Optional[QuantDataSettings] = None, today: Optional[str] = None
) -> Checks:
    settings = settings or QuantDataSettings.from_env()
    run_date = today or date.today().isoformat()
    bars_id, actions_id = dataset_ids(BENCHMARK_UNIVERSE)
    checks = Checks(bars_id.slug(), run_date)
    lake = DataLakeConfig(root=Path(settings.data_lake_root))
    root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=bars_id)
    if not (root / "_ingest_manifest.json").exists():
        checks.add(
            "L0", "manifest", FAIL, "no benchmark_etf ingest yet: run the ingest first"
        )
        return checks

    report = verify_etf.verify(
        settings, run_date, universe=BENCHMARK_UNIVERSE, golden_values=GOLDEN
    )
    dataset_fail = {k: v for k, v in report["fail"].items() if k != "L6_golden"}
    checks.add("L0", "dataset", FAIL if dataset_fail else PASS, dataset_fail or None)
    found = sorted(report["per_symbol"])
    checks.add(
        "L0",
        "funds",
        PASS if found == sorted(BENCHMARK_ETFS) else FAIL,
        {"found": found, "wanted": sorted(BENCHMARK_ETFS)},
    )
    for symbol, res in report["per_symbol"].items():
        status = FAIL if res["fail"] else WARN if res["warn"] else PASS
        checks.add(
            "L1",
            f"generic_{symbol}",
            status,
            {
                "sessions": res["rows"],
                "first": res["first"],
                "last": res["last"],
                "fail": res["fail"],
                "warn": res["warn"],
            },
        )
    checks.add(
        "L6",
        "golden",
        PASS if all(g["pass"] for g in report["golden"]) else FAIL,
        report["golden"],
    )

    spy_path = _clean(lake, BARS_ID, "SPY")
    spy = pd.read_parquet(spy_path) if spy_path.exists() else None
    frames: dict[str, pd.DataFrame] = {}
    for symbol in (s for s in BENCHMARK_ETFS if s in report["per_symbol"]):
        bars = pd.read_parquet(_clean(lake, bars_id, symbol))
        actions = pd.read_parquet(_clean(lake, actions_id, symbol))
        frames[symbol] = bars
        results = [
            ("L6", "first_session", first_session(bars, FIRST_SESSION[symbol][0])),
            ("L6", "splits", splits(actions, SPLITS[symbol])),
            ("L3", "total_return_rebuilt", rebuild_returns(bars, actions)),
            (
                "L5",
                "dividends_per_fiscal_year",
                fiscal_dividends(
                    bars,
                    actions,
                    FILED_DISTRIBUTIONS[symbol],
                    FISCAL_END_MONTH[symbol],
                ),
            ),
            (
                "L2",
                "dividend_schedule",
                dividend_schedule(
                    bars, actions, SCHEDULE[symbol], SPECIAL_PAYMENTS[symbol]
                ),
            ),
            (
                "L5",
                "calendar_year_returns",
                published_years(bars, PUBLISHED[symbol], INDEX_YEAR_END[symbol]),
            ),
        ]
        if spy is None:
            none = (SKIP, "no SPY of etf_us in this lake")
            results += [("L2", "same_sessions_as_spy", none)]
            results += [("L3", "ten_largest_moves", none)]
        else:
            compared = same_sessions(bars["session_date"], spy["session_date"])
            results += [("L2", "same_sessions_as_spy", compared)]
            results += [("L3", "ten_largest_moves", largest_moves(bars, spy))]
        for level, name, (status, detail) in results:
            checks.add(level, f"{symbol}_{name}", status, detail)
    if len(frames) == 2:
        checks.add("L5", "funds_not_swapped", *not_swapped(frames, PUBLISHED))
    checks.add(
        "L5",
        "second_vendor_daily",
        SKIP,
        "not run: no second price vendor is compared day by day",
    )
    return checks


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Verify the comparison-line funds QQQ and DIA in the lake (G312)"
    )
    ap.add_argument(
        "--out",
        type=Path,
        default=None,
        help="report folder (default data/verification/<slug>/<date>)",
    )
    ap.add_argument(
        "--no-record", action="store_true", help="do not write data-tracker events"
    )
    args = ap.parse_args(argv)
    return finish(verify(), out=args.out, record=not args.no_record)


if __name__ == "__main__":
    raise SystemExit(main())
