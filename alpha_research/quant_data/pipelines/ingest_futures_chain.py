"""Databento futures-chain backfill -> Parquet lake + registry (SOP L0 enforced).

Batch path: submit (or reuse) jobs -> wait -> verified download of raw DBN
(sha256 + size, file coverage, record counts, vendor condition) -> build chain
with record hygiene -> write one Parquet per root + anomaly log + manifest.
Raw ``.dbn.zst`` files are kept so the chain can be rebuilt without
re-downloading (pass the job ids again; verified local copies are reused).

Layout:
  {lake}/raw/databento/futures_chain/{universe}/1d/{schema}/{job_id}/*.dbn.zst
  {lake}/clean/databento/futures_chain/{universe}/1d/root={ROOT}/part-000.parquet
  {lake}/clean/databento/futures_chain/{universe}/1d/_anomalies.parquet
  {lake}/clean/databento/futures_chain/{universe}/1d/_ingest_manifest.json

Usage:
  python -m alpha_research.quant_data.pipelines.ingest_futures_chain \
      --dataset GLBX.MDP3 --universe cme --start 2010-06-06 --end 2026-09-27
  # rebuild from already-downloaded jobs:
  ... --stats-job GLBX-... --defs-job GLBX-...
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Mapping, Optional

import pandas as pd

from alpha_research.quant_data.connectors.databento_futures import (
    DEFAULT_ROOTS,
    DatabentoConfig,
    DatabentoFuturesConnector,
    build_chain_with_anomalies,
    read_dbn_files,
)
from alpha_research.quant_data.io.databento_batch import (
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

# CME equity-index + dividend futures, added to the commodity/rates defaults.
CME_INDEX_ROOTS: dict[str, int] = {"NQ": 2, "RTY": 2, "SDA": 3}
SCHEMAS = ("statistics", "definition")


def futures_chain_dataset_id(universe: str) -> DatasetId:
    return DatasetId(
        provider="databento",
        kind=MarketDataKind.FUTURES_CHAIN,
        universe=universe,
        frequency=DatasetFrequency.DAY,
    )


def write_chain(chain: pd.DataFrame, clean_root: Path) -> int:
    files = 0
    for root, df in chain.groupby("root"):
        out = clean_root / f"root={root}"
        out.mkdir(parents=True, exist_ok=True)
        # hive-partitioned: `root` lives in the path, not in the file (avoids a type clash on read)
        df.drop(columns="root").reset_index(drop=True).to_parquet(
            out / "part-000.parquet", index=False
        )
        files += 1
    return files


def ingest_futures_chain(
    *,
    dataset: str,
    universe: str,
    roots: Mapping[str, int],
    start: str,
    end: str,
    stats_job: Optional[str] = None,
    defs_job: Optional[str] = None,
) -> pd.DataFrame:
    settings = QuantDataSettings.from_env()
    lake = DataLakeConfig(root=settings.data_lake_root)
    ds_id = futures_chain_dataset_id(universe)
    raw_root = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=ds_id)
    clean_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=ds_id)

    base = DatabentoConfig.from_env()
    con = DatabentoFuturesConnector(
        DatabentoConfig(api_key=base.api_key, dataset=dataset)
    )
    client = con.client
    manifest = IngestManifest(
        dataset=dataset,
        request={
            "universe": universe,
            "roots": dict(roots),
            "start": start,
            "end": end,
        },
    )

    init_meta_db(settings)  # idempotent create_all
    with get_meta_db_context(settings) as db:
        reg = register_dataset_version(
            db,
            ds=ds_id,
            description=f"Databento {dataset} daily futures chain (settle/OI/volume)",
            start_date=start,
            end_date=end,
        )
        run = start_ingestion_run(
            db,
            dataset_version_id=reg.dataset_version_id,
            parameters={
                "dataset": dataset,
                "roots": dict(roots),
                "start": start,
                "end": end,
            },
        )
        db.commit()
        try:
            given = {"statistics": stats_job, "definition": defs_job}
            jobs = {s: j for s, j in given.items() if j}
            if len(jobs) < len(SCHEMAS):
                submitted = con.submit_backfill(start, end, roots)
                jobs = {s: jobs.get(s) or submitted[s] for s in SCHEMAS}
            manifest.jobs = jobs
            log.info("jobs %s", jobs)

            frames = {}
            for schema, job_id in jobs.items():
                details = wait_until_done(client, job_id)
                files = job_files(client, job_id)
                by_month = data_files_by_month(files, schema)
                check_file_coverage(
                    by_month,
                    details["start"][:10],
                    details["end"][:10],
                    f"{schema} job {job_id}",
                )
                if schema == "statistics":
                    cond = fetch_condition(client, job_id, raw_root / schema, files)
                    manifest.condition = summarize_condition(cond)
                paths = download_verified(
                    client, job_id, raw_root / schema, list(by_month.values()), files
                )
                counts: dict[str, int] = {}
                frames[schema] = read_dbn_files(list(paths.values()), schema, counts)
                check_record_count(
                    details["record_count"],
                    sum(counts.values()),
                    f"{schema} job {job_id}",
                )
                manifest.record_counts[schema] = counts
                for name in by_month.values():
                    manifest.add_file(job_id, name, files[name], counts.get(name))
                log.info(
                    "%s: %d files verified, %d records",
                    schema,
                    len(paths),
                    sum(counts.values()),
                )

            chain, anomalies = build_chain_with_anomalies(
                frames["statistics"], frames["definition"], roots
            )
            # Sessions before the window only carry late records (e.g. a Friday final
            # published Sunday) — partial by construction, so they are trimmed.
            in_window = chain["session_date"] >= pd.Timestamp(start)
            manifest.outputs["trimmed_partial_rows"] = int((~in_window).sum())
            chain = chain[in_window].reset_index(drop=True)
            n_files = write_chain(chain, clean_root)
            anomalies.to_parquet(clean_root / "_anomalies.parquet", index=False)
            manifest.anomalies = (
                anomalies["kind"].value_counts().to_dict() if len(anomalies) else {}
            )
            manifest.outputs = {
                **manifest.outputs,
                "rows": int(len(chain)),
                "root_files": n_files,
                "roots": sorted(chain["root"].unique().tolist()),
                "sessions": [
                    str(chain["session_date"].min().date()),
                    str(chain["session_date"].max().date()),
                ],
            }
            manifest.status = "success"
            finish_ingestion_run(db, run_id=run.id, status="success")
            log.info(
                "wrote %d rows, %d root files, anomalies %s -> %s",
                len(chain),
                n_files,
                manifest.anomalies,
                clean_root,
            )
            return chain
        except Exception as e:
            manifest.status, manifest.error = "failed", str(e)
            finish_ingestion_run(db, run_id=run.id, status="failed", error=str(e))
            raise
        finally:
            manifest.write(clean_root / "_ingest_manifest.json")
            # history copy next to the raw files: survives a clean-output rebuild
            stamp = manifest.started_at.replace(":", "").replace("+", "_")
            manifest.write(raw_root / "_manifests" / f"{stamp}.json")
            record_ingest(ds_id.slug(), manifest, clean_root / "_ingest_manifest.json")


def _parse_roots(spec: str | None) -> dict[str, int]:
    if not spec:
        return {**DEFAULT_ROOTS, **CME_INDEX_ROOTS}
    return {k: int(v) for k, v in (item.split(":") for item in spec.split(","))}


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--dataset", default="GLBX.MDP3")
    p.add_argument("--universe", default="cme")
    p.add_argument(
        "--roots",
        help="ROOT:depth,... (default: commodity/rates defaults + NQ/RTY/SDA)",
    )
    p.add_argument("--start", required=True)
    p.add_argument("--end", required=True)
    p.add_argument("--stats-job", help="reuse an existing statistics batch job")
    p.add_argument("--defs-job", help="reuse an existing definition batch job")
    args = p.parse_args()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    ingest_futures_chain(
        dataset=args.dataset,
        universe=args.universe,
        roots=_parse_roots(args.roots),
        start=args.start,
        end=args.end,
        stats_job=args.stats_job,
        defs_job=args.defs_job,
    )


if __name__ == "__main__":
    main()
