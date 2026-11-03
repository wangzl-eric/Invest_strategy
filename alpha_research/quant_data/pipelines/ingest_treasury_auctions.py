"""US Treasury auction results -> raw snapshot + clean ``auctions`` dataset (IDEA-005).

Every run fetches the full auction history from Treasury Fiscal Data, keeps it as a
dated raw snapshot (gzipped JSON, as received, with its sha256), diffs it against the
previous snapshot (results should never change) and rebuilds the clean layer. The
fetch and the parse both finish before anything is written: a failure leaves the clean
layer as it was.

Layout:
  {lake}/raw/official/auctions/us_treasury/native/ingest={YYYY-MM-DD}/auctions.json.gz
  {lake}/clean/official/auctions/us_treasury/native/security_type={TYPE}/part-000.parquet
  {lake}/clean/official/auctions/us_treasury/native/_ingest_manifest.json

Usage:
  python -m alpha_research.quant_data.pipelines.ingest_treasury_auctions
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import logging
from datetime import date
from pathlib import Path
from typing import Any, Callable, Optional

from alpha_research.quant_data.connectors import treasury_auctions as ta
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

AUCTIONS_ID = DatasetId(
    "official", MarketDataKind.AUCTIONS, "us_treasury", DatasetFrequency.NATIVE
)
SNAPSHOT = "auctions.json.gz"
Fetcher = Callable[[], list[dict[str, Any]]]


def snapshot_bytes(records: list[dict[str, Any]]) -> bytes:
    """Canonical JSON of the records (sorted keys), the unit the sha256 covers."""
    return json.dumps(records, sort_keys=True, separators=(",", ":")).encode()


def read_snapshot(path: Path) -> list[dict[str, Any]]:
    return json.loads(gzip.decompress(path.read_bytes()))


def previous_snapshot(raw_root: Path, today: str) -> Optional[Path]:
    """The snapshot of the latest ingest day before ``today``."""
    days = sorted(
        d
        for d in raw_root.glob("ingest=*")
        if d.name.split("=", 1)[1] < today and (d / SNAPSHOT).exists()
    )
    return days[-1] / SNAPSHOT if days else None


def ingest_treasury_auctions(
    *,
    fetch: Fetcher = ta.fetch_records,
    settings: Optional[QuantDataSettings] = None,
    today: Optional[str] = None,
) -> IngestManifest:
    settings = settings or QuantDataSettings.from_env()
    today = today or date.today().isoformat()
    lake = DataLakeConfig(root=settings.data_lake_root)
    raw_root = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=AUCTIONS_ID)
    clean_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=AUCTIONS_ID)
    manifest = IngestManifest(
        dataset=AUCTIONS_ID.slug(),
        request={"source": ta.API_URL, "ingest_date": today},
    )

    init_meta_db(settings)
    with get_meta_db_context(settings) as db:
        reg = register_dataset_version(
            db, ds=AUCTIONS_ID, description="US Treasury auction results, PIT"
        )
        run = start_ingestion_run(
            db, dataset_version_id=reg.dataset_version_id, parameters=manifest.request
        )
        try:
            records = fetch()
            if not records:
                raise RuntimeError("auctions_query returned no records")
            clean = ta.clean_rows(records)
            prev = previous_snapshot(raw_root, today)
            rev = (
                ta.revisions(ta.clean_rows(read_snapshot(prev)), clean)
                if prev
                else {"revised": 0, "deleted": 0, "sample": []}
            )

            blob = snapshot_bytes(records)
            snap_dir = raw_root / f"ingest={today}"
            snap_dir.mkdir(parents=True, exist_ok=True)
            (snap_dir / SNAPSHOT).write_bytes(gzip.compress(blob))
            for sec_type, part in clean.groupby("security_type"):
                out = clean_root / f"security_type={sec_type}"
                out.mkdir(parents=True, exist_ok=True)
                # hive-partitioned: `security_type` lives in the path, not the file
                part.drop(columns="security_type").to_parquet(
                    out / "part-000.parquet", index=False
                )
                manifest.files.append(
                    {
                        "security_type": sec_type,
                        "rows": len(part),
                        "first": str(part["date"].min().date()),
                        "last": str(part["date"].max().date()),
                    }
                )
            manifest.request["snapshot"] = f"ingest={today}/{SNAPSHOT}"
            manifest.request["sha256"] = hashlib.sha256(blob).hexdigest()
            manifest.request["previous_snapshot"] = prev.parent.name if prev else ""
            manifest.outputs = {
                "rows": len(clean),
                "records_received": len(records),
                "tenors": clean["tenor"].value_counts().sort_index().to_dict(),
                "sessions": [
                    str(clean["date"].min().date()),
                    str(clean["date"].max().date()),
                ],
                "revision_sample": rev["sample"],
            }
            manifest.anomalies = {
                "revised_auctions": rev["revised"],
                "deleted_auctions": rev["deleted"],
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
                AUCTIONS_ID.slug(), manifest, clean_root / "_ingest_manifest.json"
            )
    return manifest


def main() -> None:
    argparse.ArgumentParser(description=__doc__.split("\n\n")[0]).parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    m = ingest_treasury_auctions()
    print(f"{m.status}: rows={m.outputs.get('rows')} anomalies={m.anomalies}")


if __name__ == "__main__":
    main()
