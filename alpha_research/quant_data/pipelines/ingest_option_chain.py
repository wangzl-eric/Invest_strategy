"""Databento options-chain backfill, month by month with bounded disk use (SOP L0 enforced).

Submits (or reuses) monthly-split batch jobs (statistics + definition) for a
parent symbol (default ``ES.OPT``). Each month's two raw files are downloaded,
**verified before anything is deleted** (sha256 + size vs the job file list),
reduced to settle/OI/volume + contract terms, and only then deleted. The total
record count is checked against the job's own ``record_count`` at the end.

Month *m* is built from the reduced records of months m-1, m and m+1: late
records (OI, final settles) for m arrive in m+1, and the ts_ref-regression
check needs m-1 to know what was already received. Peak disk ≈ one month of
raw files; memory ≈ three months of reduced records.

Resumable: months whose Parquet already exists are skipped (neighbours are
still fetched when an unfinished month needs them).

Output ({lake}/clean/databento/options_chain/{universe}/1d/):
  year=YYYY/month=MM/part-000.parquet
  _anomalies/year=YYYY/month=MM/part-000.parquet
  _ingest_manifest.json

Usage:
  python -m alpha_research.quant_data.pipelines.ingest_option_chain \
      --parent ES.OPT --universe cme_es --start 2010-06-06 --end 2026-09-27
  ... --stats-job GLBX-... --defs-job GLBX-...   # reuse submitted jobs
"""

from __future__ import annotations

import argparse
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pandas as pd

from alpha_research.quant_data.connectors.databento_futures import (
    DatabentoFuturesConnector,
)
from alpha_research.quant_data.connectors.databento_options import (
    build_option_chain_with_anomalies,
    reduce_definitions,
    reduce_statistics,
)
from alpha_research.quant_data.io.databento_batch import (
    IngestIntegrityError,
    IngestManifest,
    check_file_coverage,
    check_record_count,
    data_files_by_month,
    download_verified,
    fetch_condition,
    interior_gaps,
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
SCHEMAS = ("statistics", "definition")
_REDUCERS = {"statistics": reduce_statistics, "definition": reduce_definitions}


def option_chain_dataset_id(universe: str) -> DatasetId:
    return DatasetId(
        provider="databento",
        kind=MarketDataKind.OPTIONS_CHAIN,
        universe=universe,
        frequency=DatasetFrequency.DAY,
    )


def partition_path(root: Path, month: str) -> Path:
    y, m = month.split("-")
    return root / f"year={y}" / f"month={m}" / "part-000.parquet"


@dataclass
class _Month:
    stats: pd.DataFrame
    defs: pd.DataFrame


class _MonthLoader:
    """Download -> verify (L0.1, L0.3) -> reduce -> delete raw, one month at a time."""

    def __init__(
        self,
        client,
        parent: str,
        jobs,
        files,
        by_month,
        tmp: Path,
        manifest: IngestManifest,
    ):
        self.client, self.parent, self.jobs, self.files = client, parent, jobs, files
        self.by_month, self.tmp, self.manifest = by_month, tmp, manifest
        self.counts: dict[str, int] = {}
        self.loaded: set[str] = set()

    def load(self, month: str) -> _Month:
        import databento as db

        self.loaded.add(month)
        frames = {}
        for schema in SCHEMAS:
            name = self.by_month[schema].get(month)
            if name is None:
                frames[schema] = pd.DataFrame()
                continue
            job_id = self.jobs[schema]
            path = download_verified(
                self.client, job_id, self.tmp, [name], self.files[schema]
            )[name]
            # download_verified already checked sha256 + size (L0.1); a failure raises
            # before this point and the raw file is kept as evidence.
            raw = db.DBNStore.from_file(path).to_df()
            self.counts[schema] = self.counts.get(schema, 0) + len(raw)
            self.manifest.add_file(job_id, name, self.files[schema][name], len(raw))
            frames[schema] = _REDUCERS[schema](raw) if len(raw) else raw
            Path(path).unlink(missing_ok=True)  # deleted only after L0.1 passed
        return _Month(frames["statistics"], frames["definition"])


def prove_empty_months(loader: "_MonthLoader", gaps: list[str]) -> dict[str, str]:
    """Accept a month without statistics only if no option contract was live in it.

    Weekly series have whole months with no listed contract (E5A: no 5th Monday;
    E3A 2023-01: the 3rd Monday is a holiday); Databento then has no statistics
    file and, usually, no definitions file either. When definitions exist they must
    hold only contracts that expired before the month or list after it (E5A 2017-06:
    re-sent definitions of contracts that expired 2017-05-30). Any live call/put →
    the statistics are really missing → fail.
    """
    empty: dict[str, str] = {}
    for month in gaps:
        if month not in loader.by_month["definition"]:
            empty[month] = "no definitions"
            continue
        defs = loader.load(month).defs
        m0 = pd.Timestamp(f"{month}-01", tz="UTC")
        m1 = m0 + pd.offsets.MonthBegin(1)
        live = (
            defs[
                defs["instrument_class"].isin(["C", "P"])
                & (defs["expiration"] >= m0)
                & (defs["activation"] < m1)
            ]
            if len(defs)
            else defs
        )
        if len(live):
            raise IngestIntegrityError(
                f"statistics missing for {month} but {len(live)} contracts were live "
                f"(e.g. {live['raw_symbol'].iloc[0]})"
            )
        empty[month] = "definitions hold no live contract"
    return empty


def ingest_option_chain(
    *,
    parent: str,
    universe: str,
    start: str,
    end: str,
    stats_job: Optional[str] = None,
    defs_job: Optional[str] = None,
) -> None:
    settings = QuantDataSettings.from_env()
    lake = DataLakeConfig(root=settings.data_lake_root)
    ds_id = option_chain_dataset_id(universe)
    clean_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=ds_id)
    tmp = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=ds_id) / "_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    manifest_path = clean_root / "_ingest_manifest.json"

    client = DatabentoFuturesConnector().client
    manifest = IngestManifest(
        dataset=DATASET,
        request={"parent": parent, "universe": universe, "start": start, "end": end},
    )

    init_meta_db(settings)
    with get_meta_db_context(settings) as db:
        reg = register_dataset_version(
            db,
            ds=ds_id,
            description=f"Databento {DATASET} {parent} daily option settles/OI (per strike)",
            start_date=start,
            end_date=end,
        )
        run = start_ingestion_run(
            db,
            dataset_version_id=reg.dataset_version_id,
            parameters={"parent": parent, "start": start, "end": end},
        )
        db.commit()
        try:
            given = {"statistics": stats_job, "definition": defs_job}
            jobs = {}
            for schema in SCHEMAS:
                if given[schema]:
                    jobs[schema] = given[schema]
                    continue
                job = client.batch.submit_job(
                    dataset=DATASET,
                    symbols=[parent],
                    stype_in="parent",
                    schema=schema,
                    start=start,
                    end=end,
                    split_duration="month",
                )
                jobs[schema] = job["id"]
            manifest.jobs = jobs
            log.info("jobs %s", jobs)

            files, by_month, job_counts, windows = {}, {}, {}, {}
            for schema, job_id in jobs.items():
                details = wait_until_done(client, job_id)
                job_counts[schema] = int(details["record_count"])
                files[schema] = job_files(client, job_id)
                by_month[schema] = data_files_by_month(files[schema], schema)
                windows[schema] = (details["start"][:10], details["end"][:10])
            loader = _MonthLoader(client, parent, jobs, files, by_month, tmp, manifest)
            empty = prove_empty_months(
                loader, interior_gaps(by_month["statistics"], *windows["statistics"])
            )
            manifest.request["empty_months"] = empty
            for schema, job_id in jobs.items():
                # leading months without files = product not yet listed (EW3 from 2016)
                leading = check_file_coverage(
                    by_month[schema],
                    *windows[schema],
                    f"{schema} job {job_id}",
                    allow_leading_gap=True,
                    allowed_gaps=empty,
                )
                manifest.request[f"{schema}_months_before_inception"] = len(leading)
            no_defs = sorted(set(by_month["statistics"]) - set(by_month["definition"]))
            if no_defs:
                raise IngestIntegrityError(
                    f"statistics months without definition files: {no_defs[:12]}"
                )
            manifest.condition = summarize_condition(
                fetch_condition(client, jobs["statistics"], tmp, files["statistics"])
            )

            months = sorted(by_month["statistics"])
            done = {m for m in months if partition_path(clean_root, m).exists()}
            log.info("%d months, %d already written", len(months), len(done))
            cache: dict[str, _Month] = {}
            anomaly_counts: dict[str, int] = {}

            for i, month in enumerate(months):
                if month in done:
                    continue
                window = months[max(0, i - 1) : i + 2]
                for m in list(cache):
                    if m not in window:
                        del cache[m]
                for m in window:
                    if m not in cache:
                        cache[m] = loader.load(m)
                stats = pd.concat(
                    [cache[m].stats for m in window if len(cache[m].stats)]
                )
                defs = pd.concat([cache[m].defs for m in window if len(cache[m].defs)])
                chain, anom = build_option_chain_with_anomalies(stats, defs)
                chain = chain[chain["session_date"].dt.strftime("%Y-%m") == month]
                if len(anom):
                    anom = anom[
                        pd.to_datetime(anom["ts_recv"], utc=True).dt.strftime("%Y-%m")
                        == month
                    ]
                    for k, n in anom["kind"].value_counts().items():
                        anomaly_counts[k] = anomaly_counts.get(k, 0) + int(n)
                    out = partition_path(clean_root / "_anomalies", month)
                    out.parent.mkdir(parents=True, exist_ok=True)
                    anom.to_parquet(out, index=False)
                out = partition_path(clean_root, month)
                out.parent.mkdir(parents=True, exist_ok=True)
                chain.to_parquet(out, index=False)
                done.add(month)
                manifest.outputs[month] = {
                    "rows": int(len(chain)),
                    "last_month_may_lack_late_records": month == months[-1],
                }
                manifest.anomalies = anomaly_counts
                manifest.write(
                    manifest_path
                )  # incremental: a crash still leaves lineage
                log.info(
                    "wrote %s: %d rows, anomalies so far %s",
                    month,
                    len(chain),
                    anomaly_counts,
                )

            # L0.3 at job level. Databento's metadata.get_record_count is NOT used: for
            # parent symbology it resolves at the request start and misses instruments
            # listed (or ids recycled) within the window — measured −6% on E1D.OPT,
            # while the batch files matched the job's own record_count exactly.
            # (loaded ⊇ months: empty-month proofs also read their definition files)
            if set(months) <= loader.loaded:
                for schema in SCHEMAS:
                    check_record_count(
                        job_counts[schema],
                        loader.counts.get(schema, 0),
                        f"{schema} job {jobs[schema]}",
                    )
                manifest.record_counts = {
                    s: {"job": job_counts[s], "read": loader.counts.get(s, 0)}
                    for s in SCHEMAS
                }
            else:
                manifest.record_counts = {
                    "resumed_run": {
                        "months_loaded": len(loader.loaded),
                        "months": len(months),
                    }
                }
            manifest.status = "success"
            finish_ingestion_run(db, run_id=run.id, status="success")
        except Exception as e:
            manifest.status, manifest.error = "failed", str(e)
            finish_ingestion_run(db, run_id=run.id, status="failed", error=str(e))
            raise
        finally:
            manifest.write(manifest_path)
            # history copy next to the raw data: survives a clean-output rebuild
            stamp = manifest.started_at.replace(":", "").replace("+", "_")
            manifest.write(tmp.parent / "_manifests" / f"{stamp}.json")
            record_ingest(ds_id.slug(), manifest, manifest_path)


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--parent", default="ES.OPT")
    p.add_argument("--universe", default="cme_es")
    p.add_argument("--start", required=True)
    p.add_argument("--end", required=True)
    p.add_argument("--stats-job")
    p.add_argument("--defs-job")
    args = p.parse_args()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    ingest_option_chain(
        parent=args.parent,
        universe=args.universe,
        start=args.start,
        end=args.end,
        stats_job=args.stats_job,
        defs_job=args.defs_job,
    )


if __name__ == "__main__":
    main()
