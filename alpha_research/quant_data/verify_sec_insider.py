"""Verify the SEC insider transactions dataset (SOP levels, IDEA-084, G89) and write the report.

Checks (fixed 2026-12-09 before the first ingest; nothing in them reads a return):
  L0  manifest status success; each raw zip's sha256 recomputed = manifest; clean rows per table = manifest  FAIL
  L1  keys unique inside a quarter (SUBMISSION accession; owner by accession and owner CIK; transaction by
      accession and surrogate key) FAIL; a key posted in two quarters, child rows with no SUBMISSION row WARN;
      a filing date that does not parse, a document type outside 3, 3/A, 4, 4/A, 5, 5/A FAIL; a transaction
      date that does not parse, a transaction code outside the readme's list WARN
  L2  every quarter from 2006 Q1 to the last requested is posted, the tail excepted FAIL; a quarter whose
      transaction rows are under half the median of its four neighbours WARN
  L3  open-market purchases (P) marked disposed and sales (S) marked acquired, P or S rows with no price or a
      price <= 0, prices over 100,000 a share, shares <= 0 WARN (counted; the data are as filed)
  L4  point in time: a filing date outside its posted quarter (the SEC posts a filing made after 17:30 ET on a
      quarter's last business day with the next quarter, so one day past the quarter end is allowed) WARN, over
      1% of accessions FAIL; a transaction dated after its filing WARN; the filing-lag distribution of Form 4
      is reported
  L5  read-back of sample Form 4 filings (3 a filing year, fixed seed) against the original in the EDGAR
      archive: purchase and sale rows that differ FAIL, an original that cannot be read WARN
  L6  issuer SIC codes: issuers EDGAR does not know, and issuers with no SIC code WARN; the share of Form 4
      purchase accessions whose issuer has a code is reported
  L7  no golden values typed by hand: the L5 read-back of the original filings stands in WARN

Output: data/verification/official/positions/sec_insider/<run date>/report.{json,md}
Usage:  python -m alpha_research.quant_data.verify_sec_insider
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from alpha_research.quant_data.connectors import sec_insider as sec
from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.pipelines.ingest_sec_insider import (
    INSIDER_ID,
    TAIL,
    load_insider,
)
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetLayer

REPO = Path(__file__).resolve().parents[2]
DOCUMENT_TYPES = {"3", "3/A", "4", "4/A", "5", "5/A"}
TRANS_CODES = set("ACDEFGHIJLMOPSUWXZ")  # readme appendix 6.2
PIT_FAIL_SHARE = 0.01
PRICE_CAP = 100_000.0


def verify(
    settings: Optional[QuantDataSettings] = None, today: Optional[date] = None
) -> dict[str, Any]:
    settings = settings or QuantDataSettings.from_env()
    today = today or date.today()
    lake = DataLakeConfig(root=settings.data_lake_root)
    raw_root = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=INSIDER_ID)
    clean_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=INSIDER_ID)
    manifest = json.loads((clean_root / "_ingest_manifest.json").read_text())
    a = manifest.get("anomalies", {})
    fail: list[str] = []
    warn: list[str] = []
    stats: dict[str, Any] = {}

    # L0
    if manifest.get("status") != "success":
        fail.append(f"L0 manifest status {manifest.get('status')}")
    for f in manifest["files"]:
        path = raw_root / f"quarter={f['quarter']}" / f["name"]
        if not path.exists():
            fail.append(f"L0 raw file missing: {f['name']}")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != f["sha256"]:
            fail.append(f"L0 sha256 differs: {f['name']}")
    sub = load_insider("submission", settings)
    own = load_insider("reportingowner", settings)
    trans = load_insider("nonderiv_trans", settings)
    for name, frame in (
        ("submission", sub),
        ("reportingowner", own),
        ("nonderiv_trans", trans),
    ):
        want = manifest["outputs"]["rows_by_table"][name]
        if len(frame) != want:
            fail.append(f"L0 {name}: {len(frame):,} clean rows, manifest {want:,}")
    stats["rows"] = {
        "submission": len(sub),
        "reportingowner": len(own),
        "nonderiv_trans": len(trans),
    }

    # L1
    for t in ("submission", "reportingowner", "nonderiv_trans"):
        if a.get(f"{t}_dup_keys_within_quarter"):
            fail.append(
                f"L1 {t}: {a[f'{t}_dup_keys_within_quarter']:,} rows share a key inside one quarter"
            )
        if a.get(f"{t}_dup_keys_across_quarters"):
            warn.append(
                f"L1 {t}: {a[f'{t}_dup_keys_across_quarters']:,} keys posted in two quarters"
            )
    for t in ("reportingowner", "nonderiv_trans"):
        if a.get(f"orphan_{t}"):
            warn.append(f"L1 {t}: {a[f'orphan_{t}']:,} rows with no SUBMISSION row")
    if sub["filing_date"].isna().any():
        fail.append(
            f"L1 {int(sub['filing_date'].isna().sum())} filing dates do not parse"
        )
    odd_doc = sub.loc[~sub["document_type"].isin(DOCUMENT_TYPES), "document_type"]
    if len(odd_doc):
        fail.append(
            f"L1 {len(odd_doc)} document types outside 3/4/5 and amendments: {sorted(odd_doc.unique())[:5]}"
        )
    stats["document_types"] = sub["document_type"].value_counts().to_dict()
    if trans["trans_date"].isna().any():
        warn.append(
            f"L1 {int(trans['trans_date'].isna().sum()):,} transaction dates do not parse"
        )
    codes = trans["trans_code"].fillna("")
    odd_code = codes[~codes.isin(TRANS_CODES)]
    if len(odd_code):
        warn.append(
            f"L1 {len(odd_code):,} transaction rows with a code outside the readme list "
            f"({odd_code.value_counts().head(5).to_dict()})"
        )
    stats["trans_codes"] = codes.value_counts().head(20).to_dict()

    # L2
    wanted = sec.quarters(manifest["request"]["first"], manifest["request"]["last"])
    have = {f["quarter"] for f in manifest["files"]}
    gaps = [q for q in wanted[:-TAIL] if q not in have]
    if gaps:
        fail.append(f"L2 quarters not posted: {gaps}")
    tail = [q for q in wanted[-TAIL:] if q not in have]
    if tail:
        warn.append(f"L2 newest quarters not yet posted: {tail}")
    per_q = trans.groupby("quarter").size().reindex(sorted(have))
    thin = []
    for i, q in enumerate(per_q.index):
        nb = per_q.iloc[max(0, i - 2) : i].tolist() + per_q.iloc[i + 1 : i + 3].tolist()
        if nb and per_q.iloc[i] < 0.5 * pd.Series(nb).median():
            thin.append(q)
    if thin:
        warn.append(
            f"L2 quarters with under half their neighbours' transaction rows: {thin}"
        )
    stats["quarters"] = [min(have), max(have), len(have)]
    stats["trans_rows_per_quarter"] = {
        "min": int(per_q.min()),
        "median": int(per_q.median()),
        "max": int(per_q.max()),
    }

    # L3
    ps = trans[trans["trans_code"].isin(("P", "S"))]
    checks = {
        "P marked disposed": (
            (ps["trans_code"] == "P") & (ps["trans_acquired_disp_cd"] == "D")
        ),
        "S marked acquired": (
            (ps["trans_code"] == "S") & (ps["trans_acquired_disp_cd"] == "A")
        ),
        "no price or price <= 0": ps["trans_pricepershare"].isna()
        | (ps["trans_pricepershare"] <= 0),
        f"price over {PRICE_CAP:,.0f}": ps["trans_pricepershare"] > PRICE_CAP,
        "shares <= 0 or missing": ps["trans_shares"].isna() | (ps["trans_shares"] <= 0),
    }
    stats["purchase_rows"] = int((ps["trans_code"] == "P").sum())
    stats["sale_rows"] = int((ps["trans_code"] == "S").sum())
    stats["l3"] = {}
    for k, m in checks.items():
        n = int(m.sum())
        stats["l3"][k] = n
        if n:
            warn.append(
                f"L3 {n:,} P/S rows: {k} ({n / max(len(ps), 1):.3%} of P/S rows)"
            )

    # L4
    q_end = sub["quarter"].map(lambda q: sec.quarter_window(q)[1])
    q_start = sub["quarter"].map(lambda q: sec.quarter_window(q)[0])
    outside = (sub["filing_date"] < q_start) | (
        sub["filing_date"] > q_end + pd.offsets.BDay(1)
    )
    share = float(outside.mean())
    stats["filing_outside_quarter"] = int(outside.sum())
    if share > PIT_FAIL_SHARE:
        fail.append(
            f"L4 {int(outside.sum()):,} accessions ({share:.2%}) filed outside their posted quarter"
        )
    elif outside.any():
        warn.append(
            f"L4 {int(outside.sum()):,} accessions ({share:.3%}) filed outside their posted quarter"
        )
    t4 = trans.merge(
        sub[["accession_number", "filing_date", "document_type", "quarter"]],
        on=["accession_number", "quarter"],
    )
    after = t4["trans_date"] > t4["filing_date"]
    if after.any():
        warn.append(f"L4 {int(after.sum()):,} transactions dated after their filing")
    f4 = t4[t4["document_type"] == "4"]
    lag = (f4["filing_date"] - f4["trans_date"]).dt.days
    stats["form4_filing_lag_days"] = {
        "median": float(lag.median()),
        "p90": float(lag.quantile(0.9)),
        "share_over_4_calendar_days": float((lag > 4).mean()),
    }

    # L5
    stats["readback"] = {
        k: a.get(k)
        for k in ("readback_checked", "readback_mismatched", "readback_unreadable")
    }
    if a.get("readback_mismatched"):
        fail.append(
            f"L5 {a['readback_mismatched']} of {a.get('readback_checked')} sampled filings differ from the original"
        )
    if a.get("readback_unreadable"):
        warn.append(
            f"L5 {a['readback_unreadable']} sampled originals could not be read"
        )

    # L6
    try:
        codes_t = load_insider("issuer_sic", settings)
    except FileNotFoundError:
        codes_t = None
        fail.append("L6 no issuer SIC table")
    if codes_t is not None:
        # the files publish a CIK with leading zeros in some quarters and without in others: compare integers
        cik = pd.to_numeric(sub["issuercik"], errors="coerce")
        if cik.isna().any():
            fail.append(
                f"L6 {int(cik.isna().sum())} filings with an issuer CIK that is not a number"
            )
        ints = set(cik.dropna().astype(int))
        n_iss = len(ints)
        stats["issuers"] = n_iss
        stats["issuer_cik_spellings"] = int(sub["issuercik"].nunique())
        stats["issuers_not_found"] = int((codes_t["status"] == 404).sum())
        stats["issuers_without_sic"] = int(
            ((codes_t["status"] == 200) & codes_t["sic"].isna()).sum()
        )
        no_lookup = ints - set(codes_t["cik"].astype(int))
        if no_lookup:
            fail.append(f"L6 {len(no_lookup)} issuers have no SIC lookup")
        if stats["issuers_not_found"]:
            warn.append(
                f"L6 {stats['issuers_not_found']:,} issuer CIKs unknown to the submissions API"
            )
        if stats["issuers_without_sic"]:
            warn.append(
                f"L6 {stats['issuers_without_sic']:,} issuers without a SIC code"
            )
        p_acc = sub[
            (sub["document_type"] == "4")
            & sub["accession_number"].isin(
                ps.loc[ps["trans_code"] == "P", "accession_number"]
            )
        ]
        with_sic = set(codes_t.loc[codes_t["sic"].notna(), "cik"].astype(int))
        stats["purchase_accessions_with_sic"] = float(
            p_acc["issuercik"].astype(int).isin(with_sic).mean()
        )

    warn.append(
        "L7 no golden values typed by hand; the L5 read-back of the original filings stands in"
    )
    status = "FAIL" if fail else "WARN" if warn else "PASS"
    return {
        "dataset": INSIDER_ID.slug(),
        "run_date": str(today),
        "status": status,
        "fail": fail,
        "warn": warn,
        "stats": stats,
        "manifest_started_at": manifest["started_at"],
        "files": len(manifest["files"]),
    }


def write_report(report: dict[str, Any], out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, indent=2, default=str) + "\n")
    s = report["stats"]
    lines = [
        f"# Verification — {report['dataset']} ({report['run_date']})",
        "",
        f"**Status: {report['status']}** · {report['files']} quarterly files · ingest {report['manifest_started_at']}",
        "",
        "## FAIL",
        *([f"- {x}" for x in report["fail"]] or ["- none"]),
        "",
        "## WARN",
        *([f"- {x}" for x in report["warn"]] or ["- none"]),
        "",
        "## Numbers",
        "",
        "| item | value |",
        "|---|---|",
    ]
    for k in (
        "rows",
        "quarters",
        "trans_rows_per_quarter",
        "document_types",
        "purchase_rows",
        "sale_rows",
        "l3",
        "filing_outside_quarter",
        "form4_filing_lag_days",
        "readback",
        "issuers",
        "issuers_not_found",
        "issuers_without_sic",
        "purchase_accessions_with_sic",
        "trans_codes",
    ):
        if k in s:
            lines.append(f"| {k} | {json.dumps(s[k], default=str)} |")
    (out / "report.md").write_text("\n".join(lines) + "\n")
    return out / "report.json"


def main(argv: Optional[list[str]] = None) -> int:
    from alpha_research.quant_data.tracker import record_safely

    argparse.ArgumentParser(description=__doc__.split("\n\n")[0]).parse_args(argv)
    report = verify()
    path = write_report(
        report,
        REPO
        / "data"
        / "verification"
        / "official"
        / "positions"
        / "sec_insider"
        / report["run_date"],
    )
    s = report["stats"]
    summary = (
        f"SEC insider {s['rows']['submission']:,} filings / {s['rows']['nonderiv_trans']:,} Table I rows, "
        f"quarters {s['quarters'][0]}-{s['quarters'][1]}; read-back {s['readback'].get('readback_checked')} filings; "
        f"{len(report['fail'])} FAIL, {len(report['warn'])} WARN"
    )
    record_safely(
        "verify", INSIDER_ID.slug(), summary, status=report["status"], ref=str(path)
    )
    print(
        f"{report['status']}: {summary}\n" + "\n".join(report["fail"] + report["warn"])
    )
    return 1 if report["status"] == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
