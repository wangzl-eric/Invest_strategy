"""Where a number came from: as-of, source, currency, method — and honest timestamps.

Storage rules (dashboard plan A6, 2026-10-19; columns stay naive):

* **instants** we record (TWS readings, fetch times) are stored as naive **UTC**;
* **end-of-day rows** (Flex NAV, account values, position batches) are stored at
  midnight of their **report date** — the US/Eastern trading day they close;
* **trade / cash-transaction times** are naive **US/Eastern**, as IBKR Flex reports
  them (so a trade's date is the exchange trading day).

At the API boundary each kind is serialised for what it is: instants as ISO UTC with
``Z``, report dates as ``YYYY-MM-DD``, exchange times with their real ET offset.
The UI shows instants in HKT.
"""

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Dict, Optional
from zoneinfo import ZoneInfo

UTC = timezone.utc
ET = ZoneInfo("America/New_York")
HKT = ZoneInfo("Asia/Hong_Kong")

SOURCE_FLEX = "flex"
SOURCE_TWS = "tws_provisional"


def utc_instant(value: Optional[datetime]) -> Optional[str]:
    """Naive-UTC (or aware) datetime -> ``2026-10-19T01:30:00Z``."""
    if value is None:
        return None
    if value.tzinfo is not None:
        value = value.astimezone(UTC).replace(tzinfo=None)
    return value.isoformat(timespec="seconds") + "Z"


def et_instant(value: Optional[datetime]) -> Optional[str]:
    """Naive US/Eastern (or aware) datetime -> ISO with its ET offset (DST-aware)."""
    if value is None:
        return None
    aware = value.astimezone(ET) if value.tzinfo else value.replace(tzinfo=ET)
    return aware.isoformat(timespec="seconds")


def utc_to_et_naive(value: datetime) -> datetime:
    """Aware or naive-UTC datetime -> naive US/Eastern (the trades.exec_time convention)."""
    aware = value if value.tzinfo else value.replace(tzinfo=UTC)
    return aware.astimezone(ET).replace(tzinfo=None)


def report_date(value) -> Optional[str]:
    """End-of-day row stamp (midnight of the report date) -> ``YYYY-MM-DD``."""
    if value is None:
        return None
    return (value.date() if isinstance(value, datetime) else value).isoformat()


def hkt_display(value: Optional[datetime]) -> Optional[str]:
    """Naive-UTC (or aware) instant -> ``2026-10-19 09:30 HKT`` for labels."""
    if value is None:
        return None
    aware = value if value.tzinfo else value.replace(tzinfo=UTC)
    return aware.astimezone(HKT).strftime("%Y-%m-%d %H:%M") + " HKT"


@dataclass
class Provenance:
    """Attached to every data response (headers, and a field on object responses)."""

    as_of: Optional[str]  # "YYYY-MM-DD" (report date) or ISO UTC instant
    as_of_kind: str  # "report_date" | "instant"
    source: str  # "flex" | "tws_provisional" | ...
    currency: Optional[str]
    method: str
    label: str  # human-readable, e.g. "2026-10-16 close (Flex)"

    def to_dict(self) -> Dict[str, Optional[str]]:
        return asdict(self)

    def headers(self) -> Dict[str, str]:
        values = {
            "X-Data-As-Of": self.as_of,
            "X-Data-As-Of-Kind": self.as_of_kind,
            "X-Data-Source": self.source,
            "X-Currency": self.currency,
            "X-Method": self.method,
            "X-Data-Label": self.label,
        }
        return {k: str(v) for k, v in values.items() if v is not None}


def eod_provenance(
    day, source: str, currency: Optional[str], method: str
) -> Provenance:
    """For data as of a statement close (report date)."""
    as_of = report_date(day)
    label = f"{as_of} close (Flex)" if as_of else "no data"
    return Provenance(as_of, "report_date", source, currency, method, label)


def live_provenance(
    instant: Optional[datetime], currency: Optional[str], method: str
) -> Provenance:
    """For a provisional TWS reading taken at ``instant`` (naive UTC)."""
    label = f"{hkt_display(instant)} (TWS, provisional)" if instant else "no data"
    return Provenance(
        utc_instant(instant), "instant", SOURCE_TWS, currency, method, label
    )


def for_source(
    source: Optional[str], stamp, currency: Optional[str], method: str
) -> Provenance:
    """Pick the right provenance for a row labelled "flex" or "tws_provisional"."""
    if source == SOURCE_TWS:
        return live_provenance(stamp, currency, method)
    return eod_provenance(stamp, source or SOURCE_FLEX, currency, method)


def stamp_for(source: Optional[str], value) -> Optional[str]:
    """Serialise a row timestamp by what it is: instant (TWS) or report date (Flex)."""
    if source == SOURCE_TWS:
        return utc_instant(value)
    return report_date(value)


__all__ = [
    "Provenance",
    "eod_provenance",
    "live_provenance",
    "for_source",
    "stamp_for",
    "utc_instant",
    "et_instant",
    "utc_to_et_naive",
    "report_date",
    "hkt_display",
]
