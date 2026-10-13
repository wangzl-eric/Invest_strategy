"""Backfill CME futures 1-minute bars (GLBX.MDP3 ``ohlcv-1m``) into the lake.

Verified like the settle chain (docs/guides/data_verification_sop.md, L0): independent
sha256 + size per month file, month coverage, record count vs the job, vendor
condition, manifest. Bars are resolved to contracts with the futures definitions
(point-in-time identities) and written per root and year:

    {lake}/clean/databento/bars/<universe>/1m/root=<ROOT>/year=<YYYY>/part-000.parquet

Raw DBN files are kept (≈ 1 GB) so the bars can be rebuilt without re-downloading.

Usage:
    PYTHONPATH=. python -m alpha_research.quant_data.pipelines.ingest_futures_bars \\
        --bars-job GLBX-... --defs-job GLBX-20260929-NEFQXYQ5JG
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import pandas as pd

from alpha_research.quant_data.connectors.databento_bars import (
    BAR_COLUMNS,
    build_bars_with_anomalies,
)
from alpha_research.quant_data.connectors.databento_futures import (
    DatabentoConfig,
    identity_versions,
    read_dbn_files,
)
from alpha_research.quant_data.io.databento_batch import (
    IngestIntegrityError,
    IngestManifest,
    check_file_coverage,
    check_record_count,
    data_files_by_month,
    download_verified,
    fetch_condition,
    job_files,
    summarize_condition,
    wait_until_done,
)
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
DATASET = "GLBX.MDP3"
SCHEMA = "ohlcv-1m"
FUTURES_CHAIN_RAW_DEFS = Path("futures_chain") / "cme" / "1d" / "definition"
# exchange calendar per root (exchange_calendars names): only to confirm vendor-degraded days traded
CALENDARS = {
    "CL": "NYMEX", "NG": "NYMEX", "GC": "COMEX", "SI": "COMEX", "HG": "COMEX",
    "ZC": "CBOT", "ZS": "CBOT", "ZW": "CBOT", "ZN": "CBOT", "ZQ": "CBOT",
    "SR3": "CME", "ES": "CMES", "NQ": "CMES", "RTY": "CMES", "SDA": "CMES",
}  # fmt: skip


def sessions_by_root(lake: DataLakeConfig, start: str, end: str) -> dict:
    """Trade dates per root: the signed-off settle chain's sessions, plus the
    vendor-degraded dates on which the exchange was open (the chain has no settles
    there, e.g. 2020-02-27, yet those days traded).

    The exchange calendar alone is not usable: exchange_calendars counts CME holiday
    Globex sessions (Independence Day, Labor Day, ...) as sessions, but they carry the
    next trade date — exactly the case the roll must catch.
    """
    import json

    import exchange_calendars as xc
    import pyarrow.dataset as pads

    chain_root = (
        lake.layer_root(DatasetLayer.CLEAN)
        / "databento"
        / "futures_chain"
        / "cme"
        / "1d"
    )
    ch = (
        pads.dataset(chain_root, format="parquet", partitioning="hive")
        .to_table(columns=["root", "session_date"])
        .to_pandas()
    )
    ch["root"] = ch["root"].astype(str)
    cond = json.loads((chain_root / "_ingest_manifest.json").read_text())["condition"]
    degraded = pd.DatetimeIndex([x["date"] for x in cond.get("not_available", [])])
    out = {}
    for root, cal in CALENDARS.items():
        c = xc.get_calendar(cal).sessions_in_range(
            start, pd.Timestamp(end) + pd.Timedelta(days=10)
        )
        c = c.tz_localize(None) if c.tz is not None else c
        out[root] = set(ch.loc[ch.root == root, "session_date"]) | set(
            degraded.intersection(c)
        )
    return out


def bars_dataset_id(universe: str) -> DatasetId:
    return DatasetId(
        provider="databento",
        kind=MarketDataKind.BARS,
        universe=universe,
        frequency=DatasetFrequency.MINUTE,
    )


def _write_year(frames: list[pd.DataFrame], clean_root: Path, year: int) -> int:
    if not frames:
        return 0
    df = pd.concat(frames, ignore_index=True)
    n = 0
    for root, g in df.groupby("root"):
        out = clean_root / f"root={root}" / f"year={year}" / "part-000.parquet"
        out.parent.mkdir(parents=True, exist_ok=True)
        g.drop(columns="root").to_parquet(out, index=False)  # root lives in the path
        n += 1
    return n


def ingest_futures_bars(*, universe: str, bars_job: str, defs_job: str) -> dict:
    import databento as db

    settings = QuantDataSettings.from_env()
    lake = DataLakeConfig(root=settings.data_lake_root)
    ds_id = bars_dataset_id(universe)
    raw_root = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=ds_id)
    clean_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=ds_id)
    # download_verified stores files under <out_dir>/<job_id>/: pass the schema folder
    defs_raw = lake.layer_root(DatasetLayer.RAW) / "databento" / FUTURES_CHAIN_RAW_DEFS

    client = db.Historical(DatabentoConfig.from_env().api_key)
    manifest = IngestManifest(
        dataset=DATASET,
        request={"universe": universe, "schema": SCHEMA},
        jobs={SCHEMA: bars_job, "definition": defs_job},
    )
    init_meta_db(settings)
    with get_meta_db_context(settings) as meta:
        details = wait_until_done(client, bars_job)
        manifest.request.update(start=details["start"][:10], end=details["end"][:10])
        reg = register_dataset_version(
            meta,
            ds=ds_id,
            description=f"Databento {DATASET} {SCHEMA} futures bars keyed to contracts",
            start_date=manifest.request["start"],
            end_date=manifest.request["end"],
        )
        run = start_ingestion_run(
            meta, dataset_version_id=reg.dataset_version_id, parameters=manifest.request
        )
        meta.commit()
        try:
            # definitions: the futures-chain job (its continuous symbols cover c.0..c.2+)
            d_details = wait_until_done(client, defs_job)
            d_files = job_files(client, defs_job)
            d_by_month = data_files_by_month(d_files, "definition")
            d_paths = download_verified(
                client, defs_job, defs_raw, list(d_by_month.values()), d_files
            )
            d_counts: dict[str, int] = {}
            defs = read_dbn_files(list(d_paths.values()), "definition", d_counts)
            check_record_count(
                d_details["record_count"],
                sum(d_counts.values()),
                f"definition job {defs_job}",
            )
            versions = identity_versions(defs)
            sessions = sessions_by_root(
                lake, manifest.request["start"], manifest.request["end"]
            )
            log.info(
                "definitions: %d records, %d identity versions",
                sum(d_counts.values()),
                len(versions),
            )

            files = job_files(client, bars_job)
            by_month = data_files_by_month(files, SCHEMA)
            check_file_coverage(
                by_month,
                manifest.request["start"],
                manifest.request["end"],
                f"{SCHEMA} job {bars_job}",
            )
            manifest.condition = summarize_condition(
                fetch_condition(client, bars_job, raw_root, files)
            )

            counts: dict[str, int] = {}
            year_frames: list[pd.DataFrame] = []
            anomalies: list[pd.DataFrame] = []
            rows = files_written = 0
            current_year = None
            for month in sorted(by_month):
                name = by_month[month]
                path = download_verified(client, bars_job, raw_root, [name], files)[
                    name
                ]
                raw = db.DBNStore.from_file(path).to_df()
                counts[name] = len(raw)
                manifest.add_file(bars_job, name, files[name], len(raw))
                bars, anom = build_bars_with_anomalies(raw, versions, sessions)
                year = int(month[:4])
                if current_year is not None and year != current_year:
                    files_written += _write_year(year_frames, clean_root, current_year)
                    year_frames = []
                current_year = year
                year_frames.append(bars)
                if len(anom):
                    anomalies.append(anom)
                rows += len(bars)
                log.info(
                    "%s: %d bars read, %d kept, anomalies %s",
                    month,
                    len(raw),
                    len(bars),
                    anom["kind"].value_counts().to_dict() if len(anom) else {},
                )
            files_written += _write_year(year_frames, clean_root, current_year)
            check_record_count(
                details["record_count"],
                sum(counts.values()),
                f"{SCHEMA} job {bars_job}",
            )
            manifest.record_counts = {SCHEMA: counts, "definition": d_counts}

            anom_all = (
                pd.concat(anomalies, ignore_index=True) if anomalies else pd.DataFrame()
            )
            if len(anom_all):
                anom_all.to_parquet(clean_root / "_anomalies.parquet", index=False)
            manifest.anomalies = (
                anom_all["kind"].value_counts().to_dict() if len(anom_all) else {}
            )
            manifest.outputs = {
                "rows": rows,
                "root_year_files": files_written,
                "columns": list(BAR_COLUMNS),
                "sessions": [manifest.request["start"], manifest.request["end"]],
            }
            manifest.status = "success"
            finish_ingestion_run(meta, run_id=run.id, status="success")
            return manifest.outputs
        except Exception as e:
            manifest.status, manifest.error = "failed", str(e)
            finish_ingestion_run(meta, run_id=run.id, status="failed", error=str(e))
            raise
        finally:
            manifest.write(clean_root / "_ingest_manifest.json")
            stamp = manifest.started_at.replace(":", "").replace("+", "_")
            manifest.write(raw_root / "_manifests" / f"{stamp}.json")
            record_ingest(ds_id.slug(), manifest, clean_root / "_ingest_manifest.json")


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--universe", default="cme_futures")
    p.add_argument("--bars-job", required=True)
    p.add_argument(
        "--defs-job",
        required=True,
        help="futures-chain definition job (raw kept locally)",
    )
    a = p.parse_args()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    out = ingest_futures_bars(
        universe=a.universe, bars_job=a.bars_job, defs_job=a.defs_job
    )
    log.info("done %s", out)


if __name__ == "__main__":
    main()

__all__ = ["IngestIntegrityError", "ingest_futures_bars", "bars_dataset_id"]
