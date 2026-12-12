"""SEC insider transactions data sets → raw quarterly zips + clean tables + issuer SIC codes (IDEA-084, G89).

Each run fetches every quarter from 2006 Q1 to ``--last`` (default: the quarter before today's). A quarter already
in the raw layer is read from there: the SEC posts each quarter once. A quarter the SEC does not have is an error,
except at the tail (the newest two quarters may not be posted yet), where it is counted. Then each issuer's SIC
code is read from EDGAR's submissions API (one paced request per issuer CIK; the answers are cached in the raw
layer, so a stopped run resumes). Last, sample filings are read back from the EDGAR archive and compared with the
flattened rows.

Everything is fetched, parsed and checked before the clean layer is written: a failure leaves it as it was. Each
downloaded zip is staged as received under ``raw/.../_incoming/`` (read on the next run instead of downloading again)
and moves to ``quarter={q}/`` only when the run succeeds.

Counts written to the manifest's ``anomalies`` (non-zero is for a person to read, not a failure):
- ``<table>_dup_keys_within_quarter``: rows sharing a unique key inside one quarter;
- ``<table>_dup_keys_across_quarters``: a key posted in two quarters;
- ``unparseable.<table>.<column>``: dates or numbers that did not parse;
- ``orphan_<table>``: child rows whose accession is not in SUBMISSION;
- ``tail_quarters_missing``;
- ``issuers_not_found`` and ``issuers_without_sic``;
- ``readback_*``: sample accessions checked, those whose purchase and sale rows differ from the original filing,
  and those whose original could not be read.

Layout:
  {lake}/raw/official/positions/sec_insider/native/quarter={q}/{q}_form345.zip        (as received)
  {lake}/raw/official/positions/sec_insider/native/issuer_cache.parquet               (submissions API answers)
  {lake}/clean/official/positions/sec_insider/native/table={submission|reportingowner|nonderiv_trans}/
      quarter={q}/part-000.parquet
  {lake}/clean/official/positions/sec_insider/native/table=issuer_sic/part-000.parquet
  {lake}/clean/official/positions/sec_insider/native/_ingest_manifest.json

Usage:
  python -m alpha_research.quant_data.pipelines.ingest_sec_insider [--last 2026q3] [--readback 60]
"""

from __future__ import annotations

import argparse
import hashlib
import logging
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Callable, Optional

import numpy as np
import pandas as pd

from alpha_research.quant_data.connectors import sec_insider as sec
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

INSIDER_ID = DatasetId(
    "official", MarketDataKind.POSITIONS, "sec_insider", DatasetFrequency.NATIVE
)
TAIL = 2  # the newest quarters that may be missing without failing the run
READBACK_SEED = 84
READ_CODES = ("P", "S")


def _key_dups(frame: pd.DataFrame, key: list[str]) -> tuple[int, int]:
    """Rows sharing a key within one quarter, and keys found in more than one quarter."""
    within = int(frame.duplicated(key + ["quarter"]).sum())
    per_key = frame.drop_duplicates(key + ["quarter"]).groupby(key).size()
    return within, int((per_key > 1).sum())


def issuer_codes(
    ciks: list[int],
    cache_path: Path,
    fetch: Callable[[int], dict] = sec.fetch_issuer,
    save_every: int = 500,
) -> pd.DataFrame:
    """The submissions-API fields of every CIK, from the cache where present; the cache is saved as it grows."""
    cache = pd.read_parquet(cache_path) if cache_path.exists() else pd.DataFrame()
    have = set(cache["cik"].astype(int)) if len(cache) else set()
    todo = [c for c in ciks if c not in have]
    rows: list[dict] = []
    for i, cik in enumerate(todo, 1):
        rows.append(fetch(cik))
        if i % save_every == 0 or i == len(todo):
            cache = pd.concat([cache, pd.DataFrame(rows)], ignore_index=True)
            rows = []
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache.to_parquet(cache_path, index=False)
            log.info("issuer codes: %d of %d fetched", i, len(todo))
    if not len(cache):
        return pd.DataFrame(columns=["cik", "status", "sic"])
    return cache[cache["cik"].astype(int).isin(set(ciks))].reset_index(drop=True)


def readback_sample(
    sub: pd.DataFrame, trans: pd.DataFrame, per_year: int = 3
) -> pd.DataFrame:
    """Original Form 4 accessions with at least one purchase or sale row, ``per_year`` a filing year, fixed seed."""
    hits = trans.loc[trans["trans_code"].isin(READ_CODES), "accession_number"].unique()
    pool = sub[
        (sub["document_type"] == "4") & sub["accession_number"].isin(hits)
    ].drop_duplicates("accession_number")
    rng = np.random.default_rng(READBACK_SEED)
    picks = []
    for _, g in pool.groupby(pool["filing_date"].dt.year):
        idx = rng.choice(len(g), size=min(per_year, len(g)), replace=False)
        picks.append(g.iloc[sorted(idx)])
    return pd.concat(picks, ignore_index=True) if picks else pool.iloc[:0]


def _cents(x) -> Optional[Decimal]:
    """Half-up to the cent, as the SEC rounds the flat files (an original's 7.1750 is published as 7.18; a float
    ``round`` would give 7.17, since 7.175 is stored as 7.17499...)."""
    if x is None or pd.isna(x):
        return None
    return Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _rows(records) -> list[tuple]:
    """Purchase and sale rows at the precision the flat files publish (cents for shares and price)."""
    out = []
    for r in records:
        if r["trans_code"] not in READ_CODES:
            continue
        price = r["trans_pricepershare"]
        out.append(
            (
                r["trans_code"],
                pd.Timestamp(r["trans_date"]).date()
                if pd.notna(r["trans_date"])
                else None,
                _cents(r["trans_shares"]),
                _cents(price),
                r["trans_acquired_disp_cd"],
            )
        )
    return sorted(out, key=str)


def readback(
    sample: pd.DataFrame,
    trans: pd.DataFrame,
    fetch: Callable[[int, str], Optional[str]] = sec.fetch_original,
) -> tuple[dict[str, int], list[dict]]:
    """Compare each sampled accession's purchase and sale rows with its original filing."""
    checked = mismatched = unreadable = 0
    detail = []
    for _, s in sample.iterrows():
        acc = s["accession_number"]
        ours = _rows(trans[trans["accession_number"] == acc].to_dict("records"))
        try:
            text = fetch(int(s["issuercik"]), acc)
            theirs = _rows(sec.parse_original(text)) if text else None
        except (ValueError, sec.ElementTree.ParseError):
            theirs = None
        if theirs is None:
            unreadable += 1
            detail.append({"accession": acc, "result": "unreadable"})
            continue
        checked += 1
        same = ours == theirs
        mismatched += not same
        detail.append(
            {
                "accession": acc,
                "filing_date": str(s["filing_date"].date()),
                "result": "match" if same else "mismatch",
                "rows": len(ours),
                **(
                    {}
                    if same
                    else {
                        "ours": [list(map(str, r)) for r in ours],
                        "original": [list(map(str, r)) for r in theirs],
                    }
                ),
            }
        )
    return {
        "readback_checked": checked,
        "readback_mismatched": mismatched,
        "readback_unreadable": unreadable,
    }, detail


def ingest_sec_insider(
    *,
    fetch_quarter: Callable[[str], Optional[tuple[bytes, str]]] = sec.fetch_quarter,
    fetch_issuer: Callable[[int], dict] = sec.fetch_issuer,
    fetch_original: Callable[[int, str], Optional[str]] = sec.fetch_original,
    settings: Optional[QuantDataSettings] = None,
    first: str = sec.FIRST_QUARTER,
    last: Optional[str] = None,
    readback_per_year: int = 3,
    with_sic: bool = True,
) -> IngestManifest:
    settings = settings or QuantDataSettings.from_env()
    lake = DataLakeConfig(root=settings.data_lake_root)
    raw_root = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=INSIDER_ID)
    clean_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=INSIDER_ID)
    wanted = sec.quarters(first, last)
    manifest = IngestManifest(
        dataset=INSIDER_ID.slug(),
        request={
            "source": list(sec.DATA_SETS),
            "issuer_api": sec.SUBMISSIONS_API,
            "archive": sec.ARCHIVE,
            "first": wanted[0],
            "last": wanted[-1],
            "user_agent": f"from {sec.ENV_VAR} (value not recorded)",
            "max_rate": sec.MAX_RATE,
        },
    )

    init_meta_db(settings)
    with get_meta_db_context(settings) as db:
        reg = register_dataset_version(
            db,
            ds=INSIDER_ID,
            description="SEC insider transactions data sets (Forms 3/4/5 as filed, quarterly) + issuer SIC codes",
        )
        run = start_ingestion_run(
            db, dataset_version_id=reg.dataset_version_id, parameters=manifest.request
        )
        try:
            blobs: dict[str, bytes] = {}
            parts: dict[str, list[pd.DataFrame]] = {t: [] for t in sec.TABLES}
            anomalies: dict[str, int] = {}
            missing_tail: list[str] = []
            for i, q in enumerate(wanted):
                stored = raw_root / f"quarter={q}" / sec.file_name(q)
                staged = raw_root / "_incoming" / sec.file_name(q)
                if stored.exists():
                    blob, url = stored.read_bytes(), "raw layer"
                elif staged.exists():
                    blob, url = staged.read_bytes(), "staged download"
                else:
                    got = fetch_quarter(q)
                    if got is None:
                        if i >= len(wanted) - TAIL:
                            missing_tail.append(q)
                            continue
                        raise RuntimeError(f"{q} is not posted at any SEC location")
                    blob, url = got
                    # staged as received, so a run stopped later (SIC lookup, read-back) does not download it again
                    staged.parent.mkdir(parents=True, exist_ok=True)
                    staged.write_bytes(blob)
                frames, bad = sec.parse_quarter(blob)
                for k, v in bad.items():
                    anomalies[f"unparseable.{k}"] = (
                        anomalies.get(f"unparseable.{k}", 0) + v
                    )
                for t, f in frames.items():
                    parts[t].append(f.assign(quarter=q))
                blobs[q] = blob
                manifest.files.append(
                    {
                        "quarter": q,
                        "name": sec.file_name(q),
                        "url": url,
                        "sha256": hashlib.sha256(blob).hexdigest(),
                        "bytes": len(blob),
                        "rows": {t: len(f) for t, f in frames.items()},
                    }
                )
                log.info("%s: %s", q, {t: len(f) for t, f in frames.items()})
            if missing_tail and missing_tail != wanted[-len(missing_tail) :]:
                raise RuntimeError(
                    f"a missing quarter is not at the tail: {missing_tail}"
                )
            anomalies["tail_quarters_missing"] = len(missing_tail)
            tables = {t: pd.concat(p, ignore_index=True) for t, p in parts.items()}
            for t, f in tables.items():
                within, across = _key_dups(f, [k.lower() for k in sec.KEYS[t]])
                anomalies[f"{t.lower()}_dup_keys_within_quarter"] = within
                anomalies[f"{t.lower()}_dup_keys_across_quarters"] = across
            accs = set(tables["SUBMISSION"]["accession_number"])
            for t in ("REPORTINGOWNER", "NONDERIV_TRANS"):
                anomalies[f"orphan_{t.lower()}"] = int(
                    (~tables[t]["accession_number"].isin(accs)).sum()
                )

            sub = tables["SUBMISSION"]
            ciks = sorted(
                {int(c) for c in sub["issuercik"] if str(c).strip().isdigit()}
            )
            if with_sic:
                codes = issuer_codes(
                    ciks, raw_root / "issuer_cache.parquet", fetch_issuer
                )
                anomalies["issuers_not_found"] = int((codes["status"] == 404).sum())
                anomalies["issuers_without_sic"] = int(
                    ((codes["status"] == 200) & codes["sic"].isna()).sum()
                )
            else:
                codes = None

            sample = readback_sample(
                sub, tables["NONDERIV_TRANS"], per_year=readback_per_year
            )
            rb, detail = readback(sample, tables["NONDERIV_TRANS"], fetch_original)
            anomalies.update(rb)

            # ---- everything fetched, parsed and checked: write
            for q, blob in blobs.items():
                out = raw_root / f"quarter={q}" / sec.file_name(q)
                out.parent.mkdir(parents=True, exist_ok=True)
                if not out.exists() or out.read_bytes() != blob:
                    out.write_bytes(blob)
                staged = raw_root / "_incoming" / sec.file_name(q)
                if staged.exists():
                    staged.unlink()  # our own staging copy, now in quarter={q}
            for t, f in tables.items():
                for q, part in f.groupby("quarter"):
                    out = clean_root / f"table={t.lower()}" / f"quarter={q}"
                    out.mkdir(parents=True, exist_ok=True)
                    part.to_parquet(out / "part-000.parquet", index=False)
            if codes is not None:
                out = clean_root / "table=issuer_sic"
                out.mkdir(parents=True, exist_ok=True)
                codes.to_parquet(out / "part-000.parquet", index=False)
            (clean_root / "_readback.json").write_text(
                pd.Series(detail, dtype=object).to_json(orient="values", indent=1)
            )

            manifest.outputs = {
                "rows": len(tables["NONDERIV_TRANS"]),
                "rows_by_table": {t.lower(): len(f) for t, f in tables.items()},
                "quarters": [min(blobs), max(blobs)],
                "issuers": len(ciks),
                "issuers_with_sic": (
                    int(codes["sic"].notna().sum()) if codes is not None else None
                ),
                "sessions": [
                    str(sub["filing_date"].min().date()),
                    str(sub["filing_date"].max().date()),
                ],
            }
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
            record_ingest(
                INSIDER_ID.slug(), manifest, clean_root / "_ingest_manifest.json"
            )
    return manifest


def load_insider(
    table: str,
    settings: Optional[QuantDataSettings] = None,
    columns: Optional[list[str]] = None,
) -> pd.DataFrame:
    """One clean table, every quarter (``submission``, ``reportingowner``, ``nonderiv_trans`` or ``issuer_sic``).

    ``columns`` reads only those columns (all by default): the transaction table has 7 million rows.
    """
    settings = settings or QuantDataSettings.from_env()
    lake = DataLakeConfig(root=settings.data_lake_root)
    root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=INSIDER_ID)
    files = sorted((root / f"table={table}").glob("**/part-000.parquet"))
    if not files:
        raise FileNotFoundError(f"no clean {table} rows under {root}")
    return pd.concat(
        [pd.read_parquet(f, columns=columns) for f in files], ignore_index=True
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--first", default=sec.FIRST_QUARTER)
    ap.add_argument("--last", default=None, help="last quarter, e.g. 2026q3")
    ap.add_argument(
        "--readback", type=int, default=3, help="filings read back per year"
    )
    ap.add_argument(
        "--no-sic", action="store_true", help="skip the issuer SIC lookup (dry runs)"
    )
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    sec.user_agent()  # refuse before any work when SEC_USER_AGENT is missing (the value is never shown)
    m = ingest_sec_insider(
        first=a.first, last=a.last, readback_per_year=a.readback, with_sic=not a.no_sic
    )
    print(f"{m.status}: {m.outputs} anomalies={m.anomalies}")


if __name__ == "__main__":
    main()
