"""Archive GDELT finance news forward, one UTC day at a time (WP-1.5).

The receipt time is recorded on every row: it is the row's point-in-time
availability, whatever day the article is about. History starts with the first
archived day and accrues from there; no news signal may use it until it has
(EXECUTION_PLAN D17). The facade enforces that: the dataset has no sign-off, so
reads are refused without ``allow_unverified=True``.

A day is complete when at most ``MAX_MISSING_FILES`` of its 96 files are missing
(GDELT has short outages). An incomplete day writes nothing and fails the run. The
raw zips are not kept (about 480 MB a day): the manifest records each file's sha256,
and GDELT keeps them.

``--catch-up N`` archives any of the last N complete UTC days without a file, so a
day missed while the laptop was asleep is recovered with its true (later) receipt
time.

Layout:
  {lake}/clean/gdelt/news/gkg_finance/native/year={Y}/month={M}/{YYYY-MM-DD}.parquet
  {lake}/clean/gdelt/news/gkg_finance/native/_manifests/{YYYY-MM-DD}.json

Usage:
  python -m alpha_research.quant_data.pipelines.archive_news --catch-up 7
  python -m alpha_research.quant_data.pipelines.archive_news --day 2026-10-30
"""

from __future__ import annotations

import argparse
import logging
import time
from pathlib import Path
from typing import Callable, Optional

import pandas as pd
import requests

from alpha_research.quant_data.connectors import gdelt_gkg as gkg
from alpha_research.quant_data.io.databento_batch import IngestManifest
from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import (
    DatasetFrequency,
    DatasetId,
    DatasetLayer,
    MarketDataKind,
)
from alpha_research.quant_data.tracker import record_ingest

log = logging.getLogger(__name__)

NEWS_ID = DatasetId(
    "gdelt", MarketDataKind.NEWS, "gkg_finance", DatasetFrequency.NATIVE
)
MAX_MISSING_FILES = 4  # one hour

Fetcher = Callable[[str], Optional[bytes]]


def day_path(clean_root: Path, day: pd.Timestamp) -> Path:
    return (
        clean_root / f"year={day.year}" / f"month={day.month}" / f"{day.date()}.parquet"
    )


def archive_day(
    day: str | pd.Timestamp,
    *,
    fetch: Optional[Fetcher] = None,
    pause: float = 0.2,
    settings: Optional[QuantDataSettings] = None,
) -> IngestManifest:
    """Fetch, filter and write one UTC day (idempotent: an archived day is kept)."""
    settings = settings or QuantDataSettings.from_env()
    day = pd.Timestamp(day).normalize()
    lake = DataLakeConfig(root=settings.data_lake_root)
    clean_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=NEWS_ID)
    target = day_path(clean_root, day)
    manifest = IngestManifest(dataset=NEWS_ID.slug(), request={"day": str(day.date())})
    if target.exists():
        manifest.status = "skipped"
        return manifest

    if fetch is None:
        session = requests.Session()
        fetch = lambda stamp: gkg.fetch_file(stamp, session)  # noqa: E731
    path = clean_root / "_manifests" / f"{day.date()}.json"
    try:
        parts, missing, raw_rows = [], [], 0
        for stamp in gkg.day_stamps(day):
            content = fetch(stamp)
            if content is None:
                missing.append(stamp)
                continue
            rows = gkg.parse_file(content)
            parts.append(rows)
            raw_rows += len(rows)
            manifest.files.append(
                {"stamp": stamp, "sha256": gkg.sha256(content), "rows": len(rows)}
            )
            if pause:
                time.sleep(pause)
        if len(missing) > MAX_MISSING_FILES:
            raise RuntimeError(f"{len(missing)} of 96 GKG files missing: {missing[:8]}")

        received = pd.Timestamp.now(tz="UTC")
        frame = gkg.finalize(pd.concat(parts, ignore_index=True), received)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".tmp")
        frame.to_parquet(tmp, index=False)
        tmp.replace(target)
        manifest.outputs = {
            "rows": len(frame),
            "sessions": [str(day.date()), str(day.date())],
            "received_at": received.isoformat(),
            "mb": round(target.stat().st_size / 1e6, 2),
        }
        manifest.anomalies = {
            "missing_files": len(missing),
            "duplicate_urls": raw_rows - len(frame),
        }
        manifest.status = "success"
    except Exception as e:
        manifest.status, manifest.error = "failed", str(e)
        raise
    finally:
        manifest.write(path)
        record_ingest(NEWS_ID.slug(), manifest, path)
    return manifest


def days_to_archive(
    clean_root: Path, today: pd.Timestamp, look_back: int
) -> list[pd.Timestamp]:
    """Complete UTC days in the look-back window with no file yet, oldest first."""
    days = pd.date_range(end=today - pd.Timedelta(days=1), periods=look_back)
    return [d for d in days if not day_path(clean_root, d).exists()]


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--day", help="one UTC day, YYYY-MM-DD")
    p.add_argument("--catch-up", type=int, default=7, help="days to look back")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    settings = QuantDataSettings.from_env()
    if args.day:
        days = [pd.Timestamp(args.day)]
    else:
        lake = DataLakeConfig(root=settings.data_lake_root)
        clean_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=NEWS_ID)
        today = pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
        days = days_to_archive(clean_root, today, args.catch_up)
    for day in days:
        m = archive_day(day, settings=settings)
        print(f"{day.date()} {m.status}: {m.outputs} anomalies={m.anomalies}")


if __name__ == "__main__":
    main()
