"""NY Fed SOMA Treasury holdings -> raw per-date files + clean ``holdings`` dataset (IDEA-030).

Each run asks the API for its list of as-of dates, fetches the dates not yet in the raw
layer (one gzipped JSON file per date, as received, with its sha256), re-fetches the
latest few stored dates to see whether the source revised them, fetches the weekly
summary by security type, and rebuilds the clean layer from every raw file. The fetch
and the parse both finish before anything is written: a failure leaves the lake as it
was. A revised date is never overwritten: the new version is kept beside the original
and reported as an anomaly for a person to decide.

Layout:
  {lake}/raw/official/holdings/soma_treasury/native/asof={YYYY-MM-DD}/holdings.json.gz
  {lake}/raw/official/holdings/soma_treasury/native/summary/ingest={YYYY-MM-DD}/summary.json.gz
  {lake}/clean/official/holdings/soma_treasury/native/table=holdings/year={YYYY}/part-000.parquet
  {lake}/clean/official/holdings/soma_treasury/native/table=summary/part-000.parquet
  {lake}/clean/official/holdings/soma_treasury/native/_ingest_manifest.json

Usage:
  python -m alpha_research.quant_data.pipelines.ingest_soma_holdings
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import logging
import time
from datetime import date
from pathlib import Path
from typing import Any, Callable, Optional

from alpha_research.quant_data.connectors import soma_holdings as sh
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

SOMA_ID = DatasetId(
    "official", MarketDataKind.HOLDINGS, "soma_treasury", DatasetFrequency.NATIVE
)
HOLDINGS_FILE = "holdings.json.gz"
SUMMARY_FILE = "summary.json.gz"
#: Stored dates re-fetched on every run to detect a revision at the source.
RECHECK_LATEST = 4
Records = list[dict[str, Any]]


def canonical(records: Records) -> bytes:
    """Canonical JSON of the records (sorted keys), the unit the sha256 covers."""
    return json.dumps(records, sort_keys=True, separators=(",", ":")).encode()


def read_raw(path: Path) -> Records:
    return json.loads(gzip.decompress(path.read_bytes()))


def stored_dates(raw_root: Path) -> list[str]:
    """As-of dates that already have a raw holdings file, oldest first."""
    return sorted(
        d.name.split("=", 1)[1]
        for d in raw_root.glob("asof=*")
        if (d / HOLDINGS_FILE).exists()
    )


def ingest_soma_holdings(
    *,
    fetch_dates: Callable[[], list[str]] = sh.fetch_asof_dates,
    fetch_holdings: Callable[[str], Records] = sh.fetch_holdings,
    fetch_summary: Callable[[], Records] = sh.fetch_summary,
    settings: Optional[QuantDataSettings] = None,
    today: Optional[str] = None,
    recheck: int = RECHECK_LATEST,
    pause: float = 0.2,
) -> IngestManifest:
    settings = settings or QuantDataSettings.from_env()
    today = today or date.today().isoformat()
    lake = DataLakeConfig(root=settings.data_lake_root)
    raw_root = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=SOMA_ID)
    clean_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=SOMA_ID)
    manifest = IngestManifest(
        dataset=SOMA_ID.slug(),
        request={"source": sh.API_URL, "ingest_date": today},
    )

    init_meta_db(settings)
    with get_meta_db_context(settings) as db:
        reg = register_dataset_version(
            db, ds=SOMA_ID, description="NY Fed SOMA Treasury holdings, weekly, PIT"
        )
        run = start_ingestion_run(
            db, dataset_version_id=reg.dataset_version_id, parameters=manifest.request
        )
        try:
            api_dates = fetch_dates()
            if not api_dates:
                raise RuntimeError("SOMA API returned no as-of dates")
            have = stored_dates(raw_root)
            new_dates = [d for d in api_dates if d not in set(have)]

            fetched: dict[str, Records] = {}
            for i, day in enumerate(new_dates):
                records = fetch_holdings(day)
                if not records:
                    raise RuntimeError(f"SOMA holdings empty for {day}")
                if {r["asOfDate"] for r in records} != {day}:
                    raise RuntimeError(f"SOMA holdings for {day} carry another date")
                fetched[day] = records
                if i % 100 == 99:
                    log.info("fetched %d of %d new dates", i + 1, len(new_dates))
                time.sleep(pause)

            stored = {d: read_raw(raw_root / f"asof={d}" / HOLDINGS_FILE) for d in have}
            revised: dict[str, Records] = {}
            for day in [d for d in have if d in set(api_dates)][-recheck:]:
                again = fetch_holdings(day)
                if canonical(again) != canonical(stored[day]):
                    revised[day] = again
                time.sleep(pause)

            summary_records = fetch_summary()
            if not summary_records:
                raise RuntimeError("SOMA summary returned no rows")
            summary = sh.clean_summary(summary_records)
            by_date = {**stored, **fetched}
            clean = sh.clean_rows([r for d in sorted(by_date) for r in by_date[d]])

            # ---- everything fetched and parsed: write
            for day, records in fetched.items():
                out = raw_root / f"asof={day}"
                out.mkdir(parents=True, exist_ok=True)
                (out / HOLDINGS_FILE).write_bytes(gzip.compress(canonical(records)))
            for day, records in revised.items():
                name = f"revised_{today}.json.gz"
                (raw_root / f"asof={day}" / name).write_bytes(
                    gzip.compress(canonical(records))
                )
            summary_blob = canonical(summary_records)
            snap = raw_root / "summary" / f"ingest={today}"
            snap.mkdir(parents=True, exist_ok=True)
            (snap / SUMMARY_FILE).write_bytes(gzip.compress(summary_blob))

            for year, part in clean.groupby(clean["date"].dt.year):
                out = clean_root / "table=holdings" / f"year={year}"
                out.mkdir(parents=True, exist_ok=True)
                part.to_parquet(out / "part-000.parquet", index=False)
            out = clean_root / "table=summary"
            out.mkdir(parents=True, exist_ok=True)
            summary.to_parquet(out / "part-000.parquet", index=False)

            manifest.files = [
                {
                    "asof": day,
                    "sha256": hashlib.sha256(canonical(by_date[day])).hexdigest(),
                    "records": len(by_date[day]),
                }
                for day in sorted(by_date)
            ]
            manifest.request[
                "summary_snapshot"
            ] = f"summary/ingest={today}/{SUMMARY_FILE}"
            manifest.request["summary_sha256"] = hashlib.sha256(
                summary_blob
            ).hexdigest()
            manifest.outputs = {
                "rows": len(clean),
                "dates": len(by_date),
                "api_dates": api_dates,
                "new_dates": len(fetched),
                "summary_rows": len(summary),
                "sessions": [
                    str(clean["date"].min().date()),
                    str(clean["date"].max().date()),
                ],
                "revised_sample": sorted(revised)[:10],
            }
            manifest.anomalies = {
                "revised_dates": len(revised),
                "dates_gone_from_api": len(set(have) - set(api_dates)),
            }
            manifest.status = "success"
            finish_ingestion_run(db, run_id=run.id, status="success")
        except Exception as e:
            manifest.status, manifest.error = "failed", str(e)
            finish_ingestion_run(db, run_id=run.id, status="failed", error=str(e))
            raise
        finally:
            manifest.write(clean_root / "_ingest_manifest.json")
            stamp = manifest.started_at.replace(":", "").replace("+", "_")
            manifest.write(raw_root / "_manifests" / f"{stamp}.json")
            record_ingest(
                SOMA_ID.slug(), manifest, clean_root / "_ingest_manifest.json"
            )
    return manifest


def main() -> None:
    argparse.ArgumentParser(description=__doc__.split("\n\n")[0]).parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    m = ingest_soma_holdings()
    print(
        f"{m.status}: rows={m.outputs.get('rows')} dates={m.outputs.get('dates')} "
        f"new={m.outputs.get('new_dates')} anomalies={m.anomalies}"
    )


if __name__ == "__main__":
    main()
