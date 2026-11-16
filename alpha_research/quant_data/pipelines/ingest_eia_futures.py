"""EIA NYMEX energy futures history -> raw per-series files + clean long table (IDEA-060).

Each run downloads the sixteen history files (crude, heating oil, RBOB, natural gas;
contracts 1 to 4), parses all of them, and only then writes: a failure leaves the lake
as it was. The first file stored for a series is its original and is never
overwritten. When a later download parses to different rows, the new file is kept
beside the original and reported as an anomaly for a person to decide; the clean layer
is always built from the originals.

Layout:
  {lake}/raw/eia/futures_chain/nymex_energy_nearby/1d/series={KEY}/original.xls
  {lake}/raw/eia/futures_chain/nymex_energy_nearby/1d/series={KEY}/revised_{YYYY-MM-DD}.xls
  {lake}/clean/eia/futures_chain/nymex_energy_nearby/1d/product={P}/part-000.parquet
  {lake}/clean/eia/futures_chain/nymex_energy_nearby/1d/_ingest_manifest.json

Usage:
  python -m alpha_research.quant_data.pipelines.ingest_eia_futures
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import time
from datetime import date
from pathlib import Path
from typing import Callable, Optional

import pandas as pd

from alpha_research.quant_data.connectors import eia_futures as ef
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

EIA_ID = DatasetId(
    "eia", MarketDataKind.FUTURES_CHAIN, "nymex_energy_nearby", DatasetFrequency.DAY
)
ORIGINAL = "original.xls"
Fetcher = Callable[[ef.Series], bytes]


def original_path(raw_root: Path, key: str) -> Path:
    return raw_root / f"series={key}" / ORIGINAL


def read_clean(root: Path) -> pd.DataFrame:
    parts = sorted(root.glob("product=*/part-000.parquet"))
    frame = pd.concat([pd.read_parquet(p) for p in parts], ignore_index=True)
    return frame.sort_values(["date", "product", "contract"], kind="stable")


def ingest_eia_futures(
    *,
    fetch: Fetcher = ef.fetch_file,
    settings: Optional[QuantDataSettings] = None,
    today: Optional[str] = None,
    pause: float = 0.5,
) -> IngestManifest:
    settings = settings or QuantDataSettings.from_env()
    today = today or date.today().isoformat()
    lake = DataLakeConfig(root=settings.data_lake_root)
    raw_root = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=EIA_ID)
    clean_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=EIA_ID)
    manifest = IngestManifest(
        dataset=EIA_ID.slug(), request={"source": ef.SOURCE, "ingest_date": today}
    )

    init_meta_db(settings)
    with get_meta_db_context(settings) as db:
        reg = register_dataset_version(
            db,
            ds=EIA_ID,
            description="EIA NYMEX energy futures settlements, contracts 1-4 (frozen)",
        )
        run = start_ingestion_run(
            db, dataset_version_id=reg.dataset_version_id, parameters=manifest.request
        )
        try:
            series = ef.all_series()
            new: dict[str, bytes] = {}
            revised: dict[str, bytes] = {}
            blobs: dict[str, bytes] = {}
            parsed: dict[str, pd.DataFrame] = {}
            for s in series:
                blob = fetch(s)
                rows = ef.parse_file(blob, s)
                if rows.empty:
                    raise RuntimeError(f"EIA series {s.key} has no rows")
                stored = original_path(raw_root, s.key)
                if stored.exists():
                    original = stored.read_bytes()
                    kept = ef.parse_file(original, s)
                    if not kept.equals(rows):
                        revised[s.key] = blob
                    blobs[s.key], parsed[s.key] = original, kept
                else:
                    new[s.key] = blob
                    blobs[s.key], parsed[s.key] = blob, rows
                time.sleep(pause)
            clean = ef.clean_rows(parsed)

            # ---- everything fetched and parsed: write
            for key, blob in new.items():
                out = original_path(raw_root, key)
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(blob)
            for key, blob in revised.items():
                (raw_root / f"series={key}" / f"revised_{today}.xls").write_bytes(blob)
            for product, part in clean.groupby("product"):
                out = clean_root / f"product={product}"
                out.mkdir(parents=True, exist_ok=True)
                part.to_parquet(out / "part-000.parquet", index=False)

            manifest.files = [
                {
                    "series": s.key,
                    "product": s.product,
                    "contract": s.contract,
                    "url": s.url,
                    "sha256": hashlib.sha256(blobs[s.key]).hexdigest(),
                    "bytes": len(blobs[s.key]),
                    "records": len(parsed[s.key]),
                    "first": str(parsed[s.key]["date"].min().date()),
                    "last": str(parsed[s.key]["date"].max().date()),
                }
                for s in series
            ]
            manifest.outputs = {
                "rows": len(clean),
                "series": len(series),
                "new_series": len(new),
                "sessions": [
                    str(clean["date"].min().date()),
                    str(clean["date"].max().date()),
                ],
                "revised_series": sorted(revised),
            }
            manifest.anomalies = {"revised_series": len(revised)}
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
            record_ingest(EIA_ID.slug(), manifest, clean_root / "_ingest_manifest.json")
    return manifest


def main() -> None:
    argparse.ArgumentParser(description=__doc__.split("\n\n")[0]).parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    m = ingest_eia_futures()
    print(
        f"{m.status}: rows={m.outputs.get('rows')} series={m.outputs.get('series')} "
        f"new={m.outputs.get('new_series')} sessions={m.outputs.get('sessions')} "
        f"anomalies={m.anomalies}"
    )


if __name__ == "__main__":
    main()
