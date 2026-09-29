"""Backfill the whole E-mini S&P option family (GLBX.MDP3) through the verified pipeline.

1. Submits the statistics + definition batch jobs for every parent up front
   (Databento processes them server-side in parallel) and records the job ids in
   ``{lake}/raw/databento/options_chain/_es_jobs.json`` so a restart reuses them.
2. Ingests parents one at a time, in priority order, via
   ``alpha_research.quant_data.pipelines.ingest_option_chain`` (SOP L0 checks,
   month-by-month, raw deleted only after verification, resumable). A failing
   parent is logged and the next one continues.

Output per parent: {lake}/clean/databento/options_chain/cme_<parent>/1d/…

Usage:
  PYTHONPATH=. python scripts/backfill_es_options.py --start 2010-06-06 --end 2026-09-27
  PYTHONPATH=. python scripts/backfill_es_options.py ... --parents ES,EW,EW3
"""

from __future__ import annotations

import argparse
import json
import logging
import time
import traceback

from alpha_research.quant_data.connectors.databento_futures import (
    DatabentoFuturesConnector,
)
from alpha_research.quant_data.paths import DataLakeConfig
from alpha_research.quant_data.pipelines.ingest_option_chain import (
    DATASET,
    SCHEMAS,
    ingest_option_chain,
)
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetLayer

log = logging.getLogger("backfill_es_options")

# Priority: quarterly, monthly, Friday weeklies, then Mon/Wed/Tue/Thu weeklies.
PARENTS = (
    ["ES", "EW3", "EW", "EW1", "EW2", "EW4"]
    + [f"E{w}A" for w in "12345"]
    + [f"E{w}C" for w in "12345"]
    + [f"E{w}B" for w in "12345"]
    + [f"E{w}D" for w in "12345"]
)


def _submit_with_retry(client, attempts: int = 5, **kw):
    """submit_job with backoff on transient server errors (seen: 504 gateway timeout)."""
    from databento.common.error import BentoServerError

    for i in range(attempts):
        try:
            return client.batch.submit_job(**kw)
        except BentoServerError as e:
            if i == attempts - 1:
                raise
            wait = 30 * (i + 1)
            log.warning(
                "submit failed (%s); retrying in %ss", str(e).splitlines()[0], wait
            )
            time.sleep(wait)


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--start", required=True)
    p.add_argument("--end", required=True)
    p.add_argument(
        "--parents", help="comma-separated subset (default: all, in priority order)"
    )
    p.add_argument(
        "--submit-only",
        action="store_true",
        help="only (re)submit batch jobs; do not ingest",
    )
    args = p.parse_args()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )

    parents = args.parents.split(",") if args.parents else PARENTS
    lake = DataLakeConfig(root=QuantDataSettings.from_env().data_lake_root)
    jobs_path = (
        lake.layer_root(DatasetLayer.RAW)
        / "databento"
        / "options_chain"
        / "_es_jobs.json"
    )
    jobs_path.parent.mkdir(parents=True, exist_ok=True)
    jobs = json.loads(jobs_path.read_text()) if jobs_path.exists() else {}

    client = DatabentoFuturesConnector().client
    for parent in parents:
        key = f"{parent}|{args.start}|{args.end}"
        for schema in SCHEMAS:
            saved = jobs.get(key, {}).get(schema)
            if saved:
                try:
                    client.batch.get_job_details(saved)
                    continue
                except Exception as e:  # e.g. 404 after an API-key / account change
                    log.warning(
                        "saved job %s not accessible (%s); resubmitting",
                        saved,
                        str(e).splitlines()[0],
                    )
            job = _submit_with_retry(
                client,
                dataset=DATASET,
                symbols=[f"{parent}.OPT"],
                stype_in="parent",
                schema=schema,
                start=args.start,
                end=args.end,
                split_duration="month",
            )
            jobs.setdefault(key, {})[schema] = job["id"]
            jobs_path.write_text(json.dumps(jobs, indent=2))
            log.info("submitted %s %s -> %s", parent, schema, job["id"])

    if args.submit_only:
        log.info("submit-only: %d parents have jobs", len(parents))
        return

    results = {}
    for parent in parents:
        key = f"{parent}|{args.start}|{args.end}"
        try:
            ingest_option_chain(
                parent=f"{parent}.OPT",
                universe=f"cme_{parent.lower()}",
                start=args.start,
                end=args.end,
                stats_job=jobs[key]["statistics"],
                defs_job=jobs[key]["definition"],
            )
            results[parent] = "success"
        except Exception as e:  # keep going; the parent's manifest records the failure
            results[parent] = f"failed: {e}"
            log.error("%s failed: %s\n%s", parent, e, traceback.format_exc())
        log.info("progress %s", results)
    log.info("DONE %s", results)


if __name__ == "__main__":
    main()
