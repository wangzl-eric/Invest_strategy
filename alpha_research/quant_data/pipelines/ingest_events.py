"""Macro event calendar -> raw snapshot + clean ``events`` dataset (WP-1.5).

Every run fetches FRED's CPI and Employment Situation calendars and the Fed's
current calendar page, keeps them as a dated raw snapshot, and rebuilds the clean
layer. Historical Fed pages never change, so each is fetched once and reused. All
sources are read before anything is written: a failure leaves the clean layer as it
was. A date that disappears from a source (a rescheduled release) is dropped from
clean and counted in the manifest; the raw snapshot keeps it.

Layout:
  {lake}/raw/official/events/us_macro/native/ingest={YYYY-MM-DD}/
  {lake}/raw/official/events/us_macro/native/fomc_history/{year}.html
  {lake}/clean/official/events/us_macro/native/event={EVENT}/part-000.parquet

Usage:
  python -m alpha_research.quant_data.pipelines.ingest_events
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import time
from datetime import date
from pathlib import Path
from typing import Callable, Optional

import pandas as pd

from alpha_research.quant_data.connectors import macro_calendar as mc
from alpha_research.quant_data.io.databento_batch import IngestManifest
from alpha_research.quant_data.meta_db import get_meta_db_context, init_meta_db
from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.registry import (
    finish_ingestion_run,
    register_dataset_version,
    start_ingestion_run,
)
from alpha_research.quant_data.spec import (
    DatasetFrequency,
    DatasetId,
    DatasetLayer,
    MarketDataKind,
)
from alpha_research.quant_data.tracker import record_ingest

log = logging.getLogger(__name__)

EVENTS_ID = DatasetId(
    "official", MarketDataKind.EVENTS, "us_macro", DatasetFrequency.NATIVE
)
LAST_HISTORY_YEAR = 2020  # later years are on the calendar page

ReleaseFetcher = Callable[[int], list[str]]
PageFetcher = Callable[[str], str]


def _history_pages(raw_root: Path, fetch: PageFetcher, pause: float) -> list[str]:
    folder = raw_root / "fomc_history"
    folder.mkdir(parents=True, exist_ok=True)
    pages = []
    for year in range(mc.START_YEAR, LAST_HISTORY_YEAR + 1):
        path = folder / f"{year}.html"
        if not path.exists():
            path.write_text(fetch(mc.FED_HISTORY_URL.format(year=year)))
            time.sleep(pause)
        pages.append(path.read_text())
    return pages


def _previous(clean_root: Path, event: str) -> Optional[pd.DataFrame]:
    path = clean_root / f"event={event}" / "part-000.parquet"
    return pd.read_parquet(path) if path.exists() else None


def ingest_events(
    *,
    fetch_release: ReleaseFetcher = mc.fetch_release_dates,
    fetch_page: PageFetcher = mc.fetch_page,
    pause: float = 1.0,
    settings: Optional[QuantDataSettings] = None,
    today: Optional[str] = None,
) -> IngestManifest:
    settings = settings or QuantDataSettings.from_env()
    today = today or date.today().isoformat()
    now = pd.Timestamp.now(tz="UTC")
    lake = DataLakeConfig(root=settings.data_lake_root)
    raw_root = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=EVENTS_ID)
    clean_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=EVENTS_ID)
    manifest = IngestManifest(
        dataset=EVENTS_ID.slug(),
        request={"sources": ["fred", "federalreserve.gov"], "ingest_date": today},
    )

    init_meta_db(settings)
    with get_meta_db_context(settings) as db:
        reg = register_dataset_version(
            db, ds=EVENTS_ID, description="FOMC, CPI, NFP dates with availability"
        )
        run = start_ingestion_run(
            db, dataset_version_id=reg.dataset_version_id, parameters=manifest.request
        )
        try:
            releases = {
                event: fetch_release(release_id)
                for event, release_id in mc.FRED_RELEASES.items()
            }
            calendar = fetch_page(mc.FED_CALENDAR_URL)
            history = _history_pages(raw_root, fetch_page, pause)

            parsed = [row for page in history for row in mc.parse_fomc_history(page)]
            parsed += mc.parse_fomc_calendar(calendar, LAST_HISTORY_YEAR + 1)
            built = {event: mc.release_rows(d, event) for event, d in releases.items()}
            built["FOMC"] = mc.fomc_rows(parsed)
            for event, frame in built.items():
                if frame.empty:
                    raise RuntimeError(f"{event}: no rows")

            snapshot = raw_root / f"ingest={today}"
            snapshot.mkdir(parents=True, exist_ok=True)
            (snapshot / "fred_releases.json").write_text(json.dumps(releases))
            (snapshot / "fomc_calendar.html").write_text(calendar)

            dropped = 0
            for event, frame in built.items():
                previous = _previous(clean_root, event)
                if previous is not None:
                    gone = set(previous["date"]) - set(frame["date"])
                    dropped += len(gone)
                clean = mc.with_availability(frame, previous, now)
                out = clean_root / f"event={event}"
                out.mkdir(parents=True, exist_ok=True)
                clean.to_parquet(out / "part-000.parquet", index=False)
                manifest.files.append(
                    {
                        "event": event,
                        "rows": len(clean),
                        "first": str(clean["date"].min().date()),
                        "last": str(clean["date"].max().date()),
                        "sha256": hashlib.sha256(
                            clean["date"].astype(str).str.cat().encode()
                        ).hexdigest(),
                    }
                )
            rows = sum(len(f) for f in built.values())
            manifest.outputs = {"rows": rows, "events": sorted(built)}
            manifest.anomalies = {"dropped_dates": dropped}
            manifest.status = "success"
            finish_ingestion_run(db, run_id=run.id, status="success")
        except Exception as e:
            manifest.status, manifest.error = "failed", str(e)
            finish_ingestion_run(db, run_id=run.id, status="failed", error=str(e))
            raise
        finally:
            manifest.write(clean_root / "_ingest_manifest.json")
            record_ingest(
                EVENTS_ID.slug(), manifest, clean_root / "_ingest_manifest.json"
            )
    return manifest


def main() -> None:
    argparse.ArgumentParser(description=__doc__.split("\n\n")[0]).parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    m = ingest_events()
    print(f"{m.status}: {m.outputs} anomalies={m.anomalies}")


if __name__ == "__main__":
    main()
