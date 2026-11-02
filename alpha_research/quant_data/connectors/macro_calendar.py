"""US macro event calendar: FOMC statements, CPI and the Employment Situation.

Sources:

* CPI and NFP (the Employment Situation): FRED's release calendar
  (``fred/release/dates``), which carries past and scheduled dates; both release
  at 08:30 ET. The calendar also lists non-headline dates, so one month can have two:
  CPI's seasonal-factor revision comes days *before* the February release, and NFP
  corrections and benchmark notes come *after* the release.
  :func:`primary_release_dates` keeps the headline date.
* FOMC: the Federal Reserve's calendar pages. FRED's "FOMC Press Release" (release
  101) is unusable: it is dated almost every day. Past statement dates come from the
  statement links, so an action announced after its call date is dated by the
  announcement; future meetings from the listed dates.

Statement times: 14:00 ET for scheduled meetings from March 2013; earlier meetings
and unscheduled actions vary (12:30, 14:15, weekends), so their ``event_at`` is
nominal and ``time_exact`` is false. The **date** is exact on every row.

Availability (``event_at_available_at``) is the earlier of the event itself and the
first time an ingest saw the row. History therefore becomes known when it happened,
and a future date when we first received it. The rule is conservative: schedules are
public well ahead, but the date a past schedule was published is not on record, and
it does move (the 2013 and 2025 shutdowns rescheduled CPI and NFP).
"""

from __future__ import annotations

import os
import re
from typing import Any, Optional

import pandas as pd
import requests

ET = "America/New_York"
FRED_RELEASES = {"CPI": 10, "NFP": 50}
FRED_URL = "https://api.stlouisfed.org/fred/release/dates"
FED_CALENDAR_URL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
FED_HISTORY_URL = (
    "https://www.federalreserve.gov/monetarypolicy/fomchistorical{year}.htm"
)
START_YEAR = 2000
RELEASE_TIME = "08:30"
STATEMENT_TIME = "14:00"
EXACT_STATEMENT_FROM = pd.Timestamp("2013-03-01")
COLUMNS = (
    "date",
    "event_at",
    "event_at_available_at",
    "first_seen_at",
    "scheduled",
    "time_exact",
    "has_sep",
    "source",
)
_MONTHS = {
    m: i + 1
    for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())
}
#: Statement links across the site's layouts (boarddocs, newsevents, pressreleases).
_STATEMENT = re.compile(
    r'href="[^"]*press[^"]*?(\d{8})[a-z]?\d?(?:/default\.htm|/|\.htm)"[^>]*>\s*'
    r"(?:Statement|Press Release)\s*</a>"
)
_SEP = re.compile(r"SEP|fomcproj|Summary of Economic Projections")
_HEADING = re.compile(r"<h5[^>]*>\s*([^<]*?)\s*</h5>")
_YEAR_PANEL = re.compile(r"<h4>\s*<a[^>]*>\s*(\d{4}) FOMC Meetings")
_MEETING = re.compile(
    r"fomc-meeting__month[^>]*>\s*<strong>\s*([A-Za-z/]+)\s*</strong>.*?"
    r"fomc-meeting__date[^>]*>\s*([^<]*?)\s*</div>",
    re.S,
)


def fetch_release_dates(release_id: int, api_key: Optional[str] = None) -> list[str]:
    """Every past and scheduled date of a FRED release, as received."""
    if api_key is None:
        from core.config import settings

        api_key = settings.market_data.fred_api_key or os.getenv("FRED_API_KEY", "")
    response = requests.get(
        FRED_URL,
        params={
            "release_id": release_id,
            "api_key": api_key,
            "file_type": "json",
            "sort_order": "asc",
            "include_release_dates_with_no_data": "true",
            "limit": 10000,
            "realtime_start": "1776-07-04",
            "realtime_end": "9999-12-31",
        },
        timeout=30,
    )
    response.raise_for_status()
    return [row["date"] for row in response.json()["release_dates"]]


def fetch_page(url: str) -> str:
    response = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    response.raise_for_status()
    return response.text


def parse_fomc_history(html: str) -> list[dict[str, Any]]:
    """Statements on a ``fomchistorical{year}`` page: one row per statement."""
    heads = list(_HEADING.finditer(html))
    rows = []
    for i, head in enumerate(heads):
        stop = heads[i + 1].start() if i + 1 < len(heads) else len(html)
        block = html[head.end() : stop]
        found = _STATEMENT.search(block)
        if not found:
            continue
        title = head.group(1)
        rows.append(
            {
                "date": pd.Timestamp(found.group(1)),
                "scheduled": "Meeting" in title and "(unscheduled)" not in title,
                "has_sep": bool(_SEP.search(block)),
            }
        )
    return rows


def parse_fomc_calendar(html: str, from_year: int) -> list[dict[str, Any]]:
    """Meetings on the current calendar page, past and future, from ``from_year``.

    The last meeting day is the statement date; ``*`` marks projections (SEP).
    Rows that are not numeric day ranges (unscheduled notes) are skipped here; the
    statement of an unscheduled action on this page is picked up from its link.
    """
    panels = list(_YEAR_PANEL.finditer(html))
    rows: dict[pd.Timestamp, dict[str, Any]] = {}
    for i, panel in enumerate(panels):
        year = int(panel.group(1))
        if year < from_year:
            continue
        stop = panels[i + 1].start() if i + 1 < len(panels) else len(html)
        block = html[panel.end() : stop]
        for month, days in _MEETING.findall(block):
            match = re.fullmatch(r"(?:\d+-)?(\d+)(\*?)", days.strip())
            if not match:
                continue
            last_month = month.split("/")[-1][:3]
            when = pd.Timestamp(year, _MONTHS[last_month], int(match.group(1)))
            rows[when] = {
                "date": when,
                "scheduled": True,
                "has_sep": bool(match.group(2)),
            }
        for stamp in re.findall(r"monetary(\d{8})a\.htm", block):
            when = pd.Timestamp(stamp)
            rows.setdefault(when, {"date": when, "scheduled": False, "has_sep": False})
    return list(rows.values())


def _local_instant(dates: pd.Series, clock: str) -> pd.Series:
    local = pd.to_datetime(dates.dt.strftime("%Y-%m-%d") + f" {clock}")
    return local.dt.tz_localize(ET).dt.tz_convert("UTC")


def primary_release_dates(dates: pd.DatetimeIndex, event: str) -> pd.DatetimeIndex:
    """One headline date per month: last for CPI, first for NFP.

    In 2000 the second CPI date of a month is the extra one, unlike every later
    year (checked by ``verify_events``).
    """
    frame = pd.DataFrame({"date": dates}).sort_values("date")
    month = frame["date"].dt.to_period("M")
    is_later_year = frame["date"].dt.year > 2000
    last_wins = is_later_year if event == "CPI" else pd.Series(False, frame.index)
    keep = ~(month.duplicated(keep="last") & last_wins) & ~(
        month.duplicated(keep="first") & ~last_wins
    )
    return pd.DatetimeIndex(frame.loc[keep, "date"])


def release_rows(dates: list[str], event: str) -> pd.DataFrame:
    """One event's headline rows from its FRED dates, from ``START_YEAR``."""
    every = pd.DatetimeIndex(pd.to_datetime(sorted(set(dates))))
    kept = primary_release_dates(every[every.year >= START_YEAR], event)
    frame = pd.DataFrame({"date": kept})
    frame["event_at"] = _local_instant(frame["date"], RELEASE_TIME)
    frame["scheduled"] = True
    frame["time_exact"] = True
    frame["has_sep"] = False
    frame["source"] = f"fred_release_{FRED_RELEASES[event]}"
    return frame


def fomc_rows(rows: list[dict[str, Any]]) -> pd.DataFrame:
    """FOMC rows from the parsed pages; a date on two pages keeps the first row."""
    frame = pd.DataFrame(rows).drop_duplicates("date").sort_values("date")
    frame = frame.reset_index(drop=True)
    frame["event_at"] = _local_instant(frame["date"], STATEMENT_TIME)
    frame["time_exact"] = frame["scheduled"] & (frame["date"] >= EXACT_STATEMENT_FROM)
    frame["source"] = "federalreserve.gov"
    return frame


def with_availability(
    frame: pd.DataFrame, previous: Optional[pd.DataFrame], now: pd.Timestamp
) -> pd.DataFrame:
    """Keep ``first_seen_at`` across ingests; availability is its min with the event."""
    out = frame.copy()
    out["first_seen_at"] = now
    if previous is not None and not previous.empty:
        seen = previous.set_index("date")["first_seen_at"]
        out["first_seen_at"] = out["date"].map(seen).fillna(now)
    out["first_seen_at"] = pd.to_datetime(out["first_seen_at"], utc=True)
    out["event_at_available_at"] = out[["event_at", "first_seen_at"]].min(axis=1)
    return out[list(COLUMNS)]
