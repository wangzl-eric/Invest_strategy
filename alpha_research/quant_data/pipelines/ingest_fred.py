"""FRED macro series -> raw snapshots + clean PIT observations (SOP L0, L7).

The series are exactly those with a registered publication lag
(``quant_data.pit.PUBLICATION_LAG_DAYS``, which includes DTB3), without those of
``ONLY_BY_NAME``, which come only when ``--series`` names them. Like the ETF
pipeline: full history per run, dated raw snapshot with content sha256,
revision diff against the previous snapshot, all-or-nothing writes.

Layout:
  {lake}/raw/fred/macro/global/native/ingest={YYYY-MM-DD}/{SERIES}.parquet
  {lake}/clean/fred/macro/global/native/series_id={SERIES}/part-000.parquet
  {lake}/clean/fred/macro/global/native/_ingest_manifest.json

Usage:
  python -m alpha_research.quant_data.pipelines.ingest_fred [--series DGS10,DTB3]
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import time
from datetime import date
from typing import Any, Callable, Optional

import pandas as pd

from alpha_research.quant_data.connectors import fred_series as fs
from alpha_research.quant_data.io.databento_batch import IngestManifest
from alpha_research.quant_data.meta_db import get_meta_db_context, init_meta_db
from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.pipelines.ingest_etf_bars import previous_snapshot
from alpha_research.quant_data.pit import PUBLICATION_LAG_DAYS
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

FRED_ID = DatasetId("fred", MarketDataKind.MACRO, "global", DatasetFrequency.NATIVE)
Fetcher = Callable[[str], tuple[pd.DataFrame, dict[str, Any]]]

#: Registered, but fetched only when ``--series`` names them. The Fed's old dollar indices hold reserved years (RES-003 in
#: knowledge/studies/RESERVATIONS.yaml) and the owner has not been asked for the download (G297, 2026-12-24).
ONLY_BY_NAME = frozenset({"TWEX", "TWEXMTHY"})


def default_series() -> list[str]:
    """What a run without ``--series`` fetches."""
    return sorted(set(PUBLICATION_LAG_DAYS) - ONLY_BY_NAME)


def snapshot_sha256(obs: pd.DataFrame) -> str:
    payload = obs[["date", "value"]].to_csv(
        index=False, float_format="%.12g", date_format="%Y-%m-%d"
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def ingest_fred(
    series: list[str],
    *,
    fetch: Fetcher = fs.fetch_series,
    pause: float = 0.3,
    settings: Optional[QuantDataSettings] = None,
    today: Optional[str] = None,
) -> IngestManifest:
    settings = settings or QuantDataSettings.from_env()
    today = today or date.today().isoformat()
    lake = DataLakeConfig(root=settings.data_lake_root)
    raw_root = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=FRED_ID)
    clean_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=FRED_ID)
    manifest = IngestManifest(
        dataset=FRED_ID.slug(),
        request={"source": "fred", "series": series, "ingest_date": today},
    )

    init_meta_db(settings)
    with get_meta_db_context(settings) as db:
        reg = register_dataset_version(
            db, ds=FRED_ID, description="FRED macro series, PIT availability"
        )
        run = start_ingestion_run(
            db, dataset_version_id=reg.dataset_version_id, parameters=manifest.request
        )
        try:
            fetched: dict[str, tuple[pd.DataFrame, dict[str, Any]]] = {}
            errors: dict[str, str] = {}
            for i, sid in enumerate(series):
                try:
                    fs.lag_days(sid)  # unregistered lag -> refuse before fetching
                    fetched[sid] = fetch(sid)
                    if fetched[sid][0].empty:
                        errors[sid] = "empty series"
                except Exception as e:  # noqa: BLE001 - collected, run fails below
                    errors[sid] = f"{type(e).__name__}: {e}"
                if pause and i < len(series) - 1:
                    time.sleep(pause)
            if errors:
                raise RuntimeError(f"fetch failed for {sorted(errors)}: {errors}")

            snap_dir = raw_root / f"ingest={today}"
            snap_dir.mkdir(parents=True, exist_ok=True)
            n_rows = n_revised = n_deleted = 0
            dates: list[pd.Timestamp] = []
            for sid, (obs, info) in fetched.items():
                prev = previous_snapshot(raw_root, sid, today)
                rev = (
                    fs.revisions(pd.read_parquet(prev), obs)
                    if prev
                    else {"revised": 0, "deleted": 0, "sample": []}
                )
                obs.to_parquet(snap_dir / f"{sid}.parquet", index=False)
                clean = fs.with_availability(obs, sid)
                out = clean_root / f"series_id={sid}"
                out.mkdir(parents=True, exist_ok=True)
                clean.to_parquet(out / "part-000.parquet", index=False)
                manifest.files.append(
                    {
                        "series_id": sid,
                        "snapshot": f"ingest={today}/{sid}.parquet",
                        "sha256": snapshot_sha256(obs),
                        "rows": len(clean),
                        "first": str(clean["date"].iloc[0].date()),
                        "last": str(clean["date"].iloc[-1].date()),
                        "lag_days": fs.lag_days(sid),
                        "release_rule": fs.release_name(sid),
                        "previous_snapshot": prev.parent.name if prev else "",
                        "revisions": rev,
                        **info,
                    }
                )
                n_rows += len(clean)
                n_revised += rev["revised"]
                n_deleted += rev["deleted"]
                dates += [clean["date"].min(), clean["date"].max()]

            manifest.outputs = {
                "rows": n_rows,
                "series": len(fetched),
                "sessions": [str(min(dates).date()), str(max(dates).date())],
            }
            manifest.anomalies = {
                "revised_observations": n_revised,
                "deleted_observations": n_deleted,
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
                FRED_ID.slug(), manifest, clean_root / "_ingest_manifest.json"
            )
    return manifest


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument(
        "--series",
        help="comma-separated; default: every registered lag except "
        f"{', '.join(sorted(ONLY_BY_NAME))} (reserved years: fetched only when named here)",
    )
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    series = (
        [s.strip().upper() for s in args.series.split(",") if s.strip()]
        if args.series
        else default_series()
    )
    m = ingest_fred(series)
    print(f"{m.status}: {m.outputs} anomalies={m.anomalies}")


if __name__ == "__main__":
    main()
