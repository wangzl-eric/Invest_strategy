"""GDELT 2.0 Global Knowledge Graph files -> finance-news article rows.

GDELT publishes one GKG file every 15 minutes, with no key and no quota, from
February 2015. Each row is one English-language article GDELT processed in that
window, with its themes, tone and URL (never the article text). Only rows with a
theme in :data:`TOPICS` are kept: about 13% of rows in the 2026-10-30 sample.
Survey: ``docs/data/history/2026-11-01_news_source_survey.md``.

``published_at`` is GDELT's 15-minute batch time, not the publisher's timestamp.
Receipt time, our own clock, is what the point-in-time read uses.
"""

from __future__ import annotations

import hashlib
import io
import re
import zipfile
from typing import Optional

import pandas as pd
import requests

FILE_URL = "http://data.gdeltproject.org/gdeltv2/{stamp}.gkg.csv.zip"
FILES_PER_DAY = 96
COLUMNS = (
    "date",
    "published_at",
    "published_at_available_at",
    "record_id",
    "source",
    "url",
    "title",
    "topics",
    "tone",
)
#: Our topic -> the GKG themes that select it.
TOPICS: dict[str, tuple[str, ...]] = {
    "central_banks": ("ECON_CENTRALBANK", "WB_1235_CENTRAL_BANKS"),
    "credit": ("ECON_BANKRUPTCY", "ECON_DEBT"),
    "equities": ("ECON_STOCKMARKET",),
    "fx": ("ECON_CURRENCY_EXCHANGE_RATE",),
    "inflation": ("ECON_COST_OF_LIVING", "ECON_INFLATION", "WB_442_INFLATION"),
    "oil": ("ECON_GASOLINEPRICE", "ECON_OILPRICE"),
    "rates": ("ECON_INTEREST_RATES",),
}
_THEME_TOPIC = {theme: t for t, themes in TOPICS.items() for theme in themes}
_TITLE = re.compile(r"<PAGE_TITLE>(.*?)</PAGE_TITLE>", re.S)
# GKG 2.1 field positions.
_ID, _DATE, _SOURCE, _URL, _THEMES, _THEMES_V2, _TONE, _EXTRAS = (
    0,
    1,
    3,
    4,
    7,
    8,
    15,
    26,
)
_MIN_FIELDS = 16


def day_stamps(day: str | pd.Timestamp) -> list[str]:
    """The 96 file stamps of one UTC day."""
    start = pd.Timestamp(day).normalize()
    times = pd.date_range(start, periods=FILES_PER_DAY, freq="15min")
    return [t.strftime("%Y%m%d%H%M%S") for t in times]


def fetch_file(
    stamp: str, session: Optional[requests.Session] = None
) -> Optional[bytes]:
    """One zipped GKG file; ``None`` if GDELT has no file for that window."""
    get = (session or requests).get
    response = get(FILE_URL.format(stamp=stamp), timeout=60)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    return response.content


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _topics(themes: str, enhanced: str) -> str:
    names = set(themes.split(";"))
    names.update(entry.split(",")[0] for entry in enhanced.split(";"))
    return ";".join(sorted({_THEME_TOPIC[n] for n in names if n in _THEME_TOPIC}))


def parse_file(content: bytes) -> pd.DataFrame:
    """The finance rows of one zipped GKG file, without receipt columns."""
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        text = archive.read(archive.namelist()[0]).decode("utf-8", "replace")
    rows = []
    for line in text.split("\n"):
        fields = line.split("\t")
        if len(fields) < _MIN_FIELDS:
            continue
        topics = _topics(fields[_THEMES], fields[_THEMES_V2])
        if not topics:
            continue
        extras = fields[_EXTRAS] if len(fields) > _EXTRAS else ""
        title = _TITLE.search(extras)
        tone = fields[_TONE].split(",")[0]
        rows.append(
            {
                "record_id": fields[_ID],
                "stamp": fields[_DATE],
                "source": fields[_SOURCE],
                "url": fields[_URL],
                "title": title.group(1).strip() if title else "",
                "topics": topics,
                "tone": float(tone) if tone else float("nan"),
            }
        )
    return pd.DataFrame(rows)


def finalize(rows: pd.DataFrame, received_at: pd.Timestamp) -> pd.DataFrame:
    """Add dates and the receipt time; one row per article URL (first batch wins)."""
    if rows.empty:
        return pd.DataFrame(columns=list(COLUMNS))
    out = rows.sort_values(["stamp", "record_id"]).drop_duplicates("url")
    published = pd.to_datetime(out["stamp"], format="%Y%m%d%H%M%S", utc=True)
    out = out.assign(
        date=published.dt.tz_localize(None).dt.normalize(),
        published_at=published,
        published_at_available_at=received_at,
    )
    return out[list(COLUMNS)].reset_index(drop=True)
