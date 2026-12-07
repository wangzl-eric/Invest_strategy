"""Verify the CFTC Commitments of Traders dataset (SOP levels, IDEA-073, G61) and write the report.

Checks (fixed 2026-12-07 after the first successful ingest; nothing in them reads a return):
  L0  manifest status success; each raw file's sha256 recomputed = manifest; clean rows = manifest rows FAIL
  L1  unique (market code, report date) per report; no empty date or code; open interest and the legacy
      commercial / noncommercial positions never negative FAIL
  L2  weekly cadence from 1992-10 (the reports were twice a month before): per market, gaps between
      consecutive reports outside 5-9 days are counted WARN (a market can pause; a holiday moves a report a
      day); the latest report more than 14 days before the run WARN
  L3  the legacy open-interest identity (long side and short side, all months): a break of 1 or 2
      contracts is rounding WARN, a larger one FAIL
  L4  point in time: no report dated less than 3 days before the ingest (a report is published the Friday
      after its Tuesday) FAIL. When a report may be used is the reader's rule (IDEA-073: as-of + 7 days)
  L5  the ingest's read-back of sample rows from the CFTC public API: a differing value FAIL, a row the API
      does not return WARN
  L6  no golden values typed by hand: the L5 read-back of a separate service stands in WARN

Output: data/verification/official/positions/cftc_cot/<run date>/report.{json,md}
Usage:  python -m alpha_research.quant_data.verify_cftc_cot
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

from alpha_research.quant_data.connectors import cftc_cot as cot
from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.pipelines.ingest_cftc_cot import COT_ID, load_cot
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetLayer

REPO = Path(__file__).resolve().parents[2]
WEEKLY_FROM = pd.Timestamp("1992-10-01")
NON_NEGATIVE = {
    "legacy": [
        "open_interest_all",
        "commercial_positions_long_all",
        "commercial_positions_short_all",
        "noncommercial_positions_long_all",
        "noncommercial_positions_short_all",
    ],
    "disaggregated": [
        "open_interest_all",
        "prod_merc_positions_long_all",
        "prod_merc_positions_short_all",
    ],
    "financial": [
        "open_interest_all",
        "dealer_positions_long_all",
        "dealer_positions_short_all",
    ],
}


def verify(
    settings: Optional[QuantDataSettings] = None, today: Optional[date] = None
) -> dict[str, Any]:
    settings = settings or QuantDataSettings.from_env()
    today = today or date.today()
    lake = DataLakeConfig(root=settings.data_lake_root)
    raw_root = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=COT_ID)
    clean_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=COT_ID)
    manifest = json.loads((clean_root / "_ingest_manifest.json").read_text())
    fail: list[str] = []
    warn: list[str] = []
    stats: dict[str, Any] = {}

    # L0
    if manifest.get("status") != "success":
        fail.append(f"L0 manifest status {manifest.get('status')}")
    for f in manifest["files"]:
        path = raw_root / f"report={f['report']}" / f["name"]
        if (
            not path.exists()
            or hashlib.sha256(path.read_bytes()).hexdigest() != f["sha256"]
        ):
            fail.append(f"L0 raw file {f['name']} missing or sha256 differs")
    ingested = pd.Timestamp(manifest["started_at"]).tz_localize(None)
    for report in cot.REPORTS:
        frame = load_cot(report, settings)
        out = manifest["outputs"][report]
        s: dict[str, Any] = {
            "rows": len(frame),
            "markets": int(frame["market_code"].nunique()),
        }
        if len(frame) != out["rows"]:
            fail.append(
                f"L0 {report}: clean rows {len(frame)} != manifest {out['rows']}"
            )
        # L1
        if frame.duplicated(["market_code", "report_date"]).any():
            fail.append(f"L1 {report}: duplicate (market, report date)")
        if frame["report_date"].isna().any() or frame["market_code"].isna().any():
            fail.append(f"L1 {report}: empty report date or market code")
        negative = {c: int((frame[c] < 0).sum()) for c in NON_NEGATIVE[report]}
        if any(negative.values()):
            fail.append(f"L1 {report}: negative positions {negative}")
        # L2
        weekly = frame[frame["report_date"] >= WEEKLY_FROM].sort_values(
            ["market_code", "report_date"]
        )
        gaps = weekly.groupby("market_code")["report_date"].diff().dt.days.dropna()
        odd = int(((gaps < 5) | (gaps > 9)).sum())
        s["gaps_outside_5_9_days"] = odd
        s["gap_share_outside"] = round(odd / max(len(gaps), 1), 4)
        s["first"], s["last"] = str(frame["report_date"].min().date()), str(
            frame["report_date"].max().date()
        )
        s["not_tuesday"] = int((frame["report_date"].dt.day_of_week != 1).sum())
        s["not_tuesday_from_1992_10"] = int(
            (weekly["report_date"].dt.day_of_week != 1).sum()
        )
        if odd:
            warn.append(
                f"L2 {report}: {odd} gaps between a market's reports outside 5-9 days since 1992-10"
            )
        if (pd.Timestamp(today) - frame["report_date"].max()).days > 14:
            warn.append(
                f"L2 {report}: latest report {s['last']} is more than 14 days old"
            )
        # L3
        if report == "legacy":
            br = cot.legacy_identity_breaks(frame)
            worst = (
                float(max(br["long_gap"].abs().max(), br["short_gap"].abs().max()))
                if len(br)
                else 0.0
            )
            s["identity_breaks"], s["identity_worst_gap"] = len(br), worst
            s["identity_break_years"] = (
                [
                    int(br["report_date"].dt.year.min()),
                    int(br["report_date"].dt.year.max()),
                ]
                if len(br)
                else []
            )
            if worst > 2:
                fail.append(f"L3 legacy: identity off by up to {worst:g} contracts")
            elif len(br):
                warn.append(
                    f"L3 legacy: {len(br)} rows off the identity by 1-2 contracts (rounding)"
                )
        # L4
        late = frame["report_date"] > ingested - pd.Timedelta(days=3)
        if late.any():
            fail.append(
                f"L4 {report}: {int(late.sum())} reports dated within 3 days of the ingest"
            )
        # L5
        a = manifest["anomalies"]
        s["api_values_checked"] = a.get(f"{report}_api_values_checked")
        if a.get(f"{report}_api_mismatches"):
            fail.append(
                f"L5 {report}: {a[f'{report}_api_mismatches']} values differ from the API"
            )
        if a.get(f"{report}_api_missing"):
            warn.append(
                f"L5 {report}: {a[f'{report}_api_missing']} sample rows not returned by the API"
            )
        stats[report] = s
    warn.append(
        "L6 no golden values typed by hand; the L5 read-back of the public API stands in"
    )
    status = "FAIL" if fail else "WARN" if warn else "PASS"
    return {
        "dataset": COT_ID.slug(),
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
    lines = [
        f"# Verification — {report['dataset']} ({report['run_date']})",
        "",
        f"**Status: {report['status']}** · {report['files']} raw files · ingest {report['manifest_started_at']}",
        "",
        "## FAIL",
        *([f"- {x}" for x in report["fail"]] or ["- none"]),
        "",
        "## WARN",
        *([f"- {x}" for x in report["warn"]] or ["- none"]),
        "",
        "## By report",
        "",
        "| report | rows | markets | first | last | not Tuesday (all / since 1992-10) | gaps outside 5-9 d | API values |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for k, s in report["stats"].items():
        lines.append(
            f"| {k} | {s['rows']:,} | {s['markets']} | {s['first']} | {s['last']} | {s['not_tuesday']} / "
            f"{s['not_tuesday_from_1992_10']} | {s['gaps_outside_5_9_days']} ({s['gap_share_outside']:.2%}) | "
            f"{s['api_values_checked']} |"
        )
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
        / "cftc_cot"
        / report["run_date"],
    )
    s = report["stats"]
    summary = (
        f"COT legacy {s['legacy']['rows']:,} rows / disaggregated {s['disaggregated']['rows']:,} / financial "
        f"{s['financial']['rows']:,}; API read-back {sum(v['api_values_checked'] or 0 for v in s.values())} values, "
        f"{len(report['fail'])} FAIL, {len(report['warn'])} WARN"
    )
    record_safely(
        "verify", COT_ID.slug(), summary, status=report["status"], ref=str(path)
    )
    print(
        f"{report['status']}: {summary}\n" + "\n".join(report["fail"] + report["warn"])
    )
    return 1 if report["status"] == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
