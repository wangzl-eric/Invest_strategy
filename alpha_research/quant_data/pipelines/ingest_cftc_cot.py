"""CFTC Commitments of Traders (futures only) -> raw history files + clean ``positions`` dataset (IDEA-073, G61).

Each run fetches every history file of the three reports (legacy from 1986, disaggregated and financial from
2006-06). A closed year's file already in the raw layer is read from there; the current year's files are always
fetched again. Everything is fetched, parsed and checked before anything is written: a failure leaves the lake
as it was.

Checks, written to the manifest's ``anomalies`` (a non-zero count is for a person to read, not a failure):
duplicate market-weeks across files, report dates that are not Tuesdays, legacy rows whose long or short side
does not add up to open interest, rows without open interest, and a read-back of sample rows from the CFTC's
public API (``api_mismatches``: a value that differs; ``api_missing``: a sample row the API does not return).

Layout:
  {lake}/raw/official/positions/cftc_cot/native/report={report}/{file}.zip     (as received)
  {lake}/clean/official/positions/cftc_cot/native/table={report}/year={YYYY}/part-000.parquet
  {lake}/clean/official/positions/cftc_cot/native/_ingest_manifest.json

Usage:
  python -m alpha_research.quant_data.pipelines.ingest_cftc_cot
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

from alpha_research.quant_data.connectors import cftc_cot as cot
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

COT_ID = DatasetId(
    "official", MarketDataKind.POSITIONS, "cftc_cot", DatasetFrequency.NATIVE
)
#: report -> markets read back from the API (gold, WTI crude, corn; 2-year and 10-year notes)
API_SAMPLE_MARKETS = {
    "legacy": ["088691", "067651", "002602", "043602"],
    "disaggregated": ["088691", "067651", "002602"],
    "financial": ["043602", "042601"],
}
API_SAMPLE_DATES = (
    3  # per market: the first report of 2010, the middle of the history, the latest
)


def _closed_year(name: str, this_year: int) -> bool:
    digits = "".join(ch for ch in name if ch.isdigit())
    return len(digits) == 4 and int(digits) < this_year or name.endswith("2016.zip")


def api_check(
    report: str,
    frame: pd.DataFrame,
    fetch_rows: Callable[[str, str, str], list] = cot.fetch_api_rows,
    pause: float = 0.2,
) -> dict[str, int]:
    """Read sample rows back from the public API and count the values that differ."""
    checked = mismatches = missing = 0
    for code in API_SAMPLE_MARKETS[report]:
        rows = frame[frame["market_code"] == code].sort_values("report_date")
        if rows.empty:
            missing += 1
            continue
        in_2010 = rows[rows["report_date"].dt.year >= 2010]
        picks = [
            in_2010.iloc[0] if len(in_2010) else rows.iloc[0],
            rows.iloc[len(rows) // 2],
            rows.iloc[-1],
        ]
        for row in picks[:API_SAMPLE_DATES]:
            got = fetch_rows(report, code, row["report_date"].strftime("%Y-%m-%d"))
            time.sleep(pause)
            if len(got) != 1:
                missing += 1
                continue
            for col, field in cot.API_FIELDS[report]:
                checked += 1
                if field not in got[0] or float(got[0][field]) != float(row[col]):
                    mismatches += 1
    return {
        "api_values_checked": checked,
        "api_mismatches": mismatches,
        "api_missing": missing,
    }


def ingest_cftc_cot(
    *,
    fetch: Callable[[str], bytes] = cot.fetch_file,
    fetch_rows: Callable[[str, str, str], list] = cot.fetch_api_rows,
    settings: Optional[QuantDataSettings] = None,
    reports: tuple[str, ...] = tuple(cot.REPORTS),
    last_year: Optional[int] = None,
    pause: float = 0.5,
) -> IngestManifest:
    settings = settings or QuantDataSettings.from_env()
    this_year = last_year or date.today().year
    lake = DataLakeConfig(root=settings.data_lake_root)
    raw_root = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=COT_ID)
    clean_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=COT_ID)
    manifest = IngestManifest(
        dataset=COT_ID.slug(),
        request={
            "source": cot.BASE_URL,
            "api": cot.API_URL,
            "reports": list(reports),
            "last_year": this_year,
        },
    )

    init_meta_db(settings)
    with get_meta_db_context(settings) as db:
        reg = register_dataset_version(
            db,
            ds=COT_ID,
            description="CFTC Commitments of Traders, futures only, weekly (as-of Tuesday)",
        )
        run = start_ingestion_run(
            db, dataset_version_id=reg.dataset_version_id, parameters=manifest.request
        )
        try:
            blobs: dict[tuple[str, str], bytes] = {}
            frames: dict[str, pd.DataFrame] = {}
            anomalies: dict[str, int] = {}
            outputs: dict[str, object] = {}
            for report in reports:
                parts = []
                for name in cot.file_names(report, this_year):
                    stored = raw_root / f"report={report}" / name
                    if stored.exists() and _closed_year(name, this_year):
                        blob = stored.read_bytes()
                    else:
                        blob = fetch(name)
                        time.sleep(pause)
                    blobs[(report, name)] = blob
                    part = cot.parse_file(blob)
                    if part.empty:
                        raise RuntimeError(f"{name} has no rows")
                    parts.append(part.assign(_file=name))
                    manifest.files.append(
                        {
                            "report": report,
                            "name": name,
                            "sha256": hashlib.sha256(blob).hexdigest(),
                            "bytes": len(blob),
                            "rows": len(part),
                        }
                    )
                frame = pd.concat(parts, ignore_index=True)
                key = ["market_code", "report_date"]
                dup = frame.duplicated(key, keep="last")
                anomalies[f"{report}_duplicate_rows"] = int(dup.sum())
                frame = (
                    frame[~dup]
                    .drop(columns="_file")
                    .sort_values(key)
                    .reset_index(drop=True)
                )
                anomalies[f"{report}_not_tuesday"] = int(
                    (frame["report_date"].dt.day_of_week != 1).sum()
                )
                anomalies[f"{report}_no_open_interest"] = int(
                    frame["open_interest_all"].isna().sum()
                )
                if report == "legacy":
                    anomalies["legacy_identity_breaks"] = len(
                        cot.legacy_identity_breaks(frame)
                    )
                for k, v in api_check(report, frame, fetch_rows).items():
                    anomalies[f"{report}_{k}"] = v
                frames[report] = frame
                outputs[report] = {
                    "rows": len(frame),
                    "markets": int(frame["market_code"].nunique()),
                    "weeks": int(frame["report_date"].nunique()),
                    "sessions": [
                        str(frame["report_date"].min().date()),
                        str(frame["report_date"].max().date()),
                    ],
                }

            # ---- everything fetched, parsed and checked: write
            for (report, name), blob in blobs.items():
                out = raw_root / f"report={report}"
                out.mkdir(parents=True, exist_ok=True)
                if not (out / name).exists() or (out / name).read_bytes() != blob:
                    (out / name).write_bytes(blob)
            for report, frame in frames.items():
                for year, part in frame.groupby(frame["report_date"].dt.year):
                    out = clean_root / f"table={report}" / f"year={year}"
                    out.mkdir(parents=True, exist_ok=True)
                    part.to_parquet(out / "part-000.parquet", index=False)

            all_dates = pd.concat([f["report_date"] for f in frames.values()])
            outputs["rows"] = int(sum(len(f) for f in frames.values()))
            outputs["sessions"] = [
                str(all_dates.min().date()),
                str(all_dates.max().date()),
            ]
            manifest.outputs = outputs
            manifest.anomalies = anomalies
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
            record_ingest(COT_ID.slug(), manifest, clean_root / "_ingest_manifest.json")
    return manifest


def load_cot(
    report: str = "legacy", settings: Optional[QuantDataSettings] = None
) -> pd.DataFrame:
    """The clean rows of one report, every year (one row per market and as-of Tuesday)."""
    settings = settings or QuantDataSettings.from_env()
    lake = DataLakeConfig(root=settings.data_lake_root)
    root: Path = (
        dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=COT_ID)
        / f"table={report}"
    )
    files = sorted(root.glob("year=*/part-000.parquet"))
    if not files:
        raise FileNotFoundError(f"no clean COT rows for {report} under {root}")
    return pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)


def main() -> None:
    argparse.ArgumentParser(description=__doc__.split("\n\n")[0]).parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    m = ingest_cftc_cot()
    print(
        f"{m.status}: rows={m.outputs.get('rows')} sessions={m.outputs.get('sessions')} anomalies={m.anomalies}"
    )


if __name__ == "__main__":
    main()
