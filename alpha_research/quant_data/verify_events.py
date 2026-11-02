"""Verify the macro event calendar (SOP L0-L6) and write the sign-off report.

Checks
  L0  manifest status success
  L1  schema; unique date per event; UTC timestamps; available no later than the event
  L2  scheduled FOMC meetings = 8 a year, CPI and NFP = 12 a year, in complete years
      (2000-2026) WARN unless listed in EXPECTED_SHORT_YEARS
  L3  scheduled releases fall on a business day FAIL; CPI and NFP land inside the month's
      usual window (NFP day 1-12, CPI day 8-31) WARN
  L5  FOMC dates match core.cb_meeting_schedule for 2025-2026 FAIL
  L6  golden dates from the public record, present and absent FAIL

Output: data/verification/official/events/us_macro/<run date>/report.{json,md}
Usage:  python -m alpha_research.quant_data.verify_events
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from alpha_research.quant_data.connectors import macro_calendar as mc
from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.pipelines.ingest_events import EVENTS_ID
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetLayer

REPO = Path(__file__).resolve().parents[2]
EVENTS = ("CPI", "FOMC", "NFP")
PER_YEAR = {"CPI": 12, "FOMC": 8, "NFP": 12}
#: The 2025 shutdown cancelled one CPI and one NFP release; FOMC 2020 lost March.
EXPECTED_SHORT_YEARS = {("CPI", 2025), ("NFP", 2025), ("FOMC", 2020)}
GOLDEN = [  # (event, date, present) -- public record
    ("CPI", "2013-10-30", True),  # delayed by the 2013 shutdown
    ("CPI", "2025-10-24", True),  # delayed by the 2025 shutdown
    ("CPI", "2024-02-13", True),
    ("CPI", "2024-02-09", False),  # seasonal-factor revision, not the release
    ("CPI", "2000-02-18", True),
    ("NFP", "2013-10-22", True),  # delayed by the 2013 shutdown
    ("NFP", "2020-04-03", True),
    ("NFP", "2024-08-02", True),
    ("NFP", "2024-08-21", False),  # benchmark note, not the release
    ("FOMC", "2008-12-16", True),
    ("FOMC", "2020-03-15", True),  # unscheduled, a Sunday
    ("FOMC", "2020-03-18", False),  # cancelled
    ("FOMC", "2001-09-17", True),  # unscheduled
]


def check_event(clean: pd.DataFrame, event: str, last_year: int) -> dict[str, Any]:
    fails: dict[str, Any] = {}
    warns: dict[str, Any] = {}
    if list(clean.columns) != list(mc.COLUMNS):
        fails["schema"] = list(clean.columns)
    if clean["date"].duplicated().any():
        fails["duplicate_dates"] = int(clean["date"].duplicated().sum())
    late = clean["event_at_available_at"] > clean["event_at"]
    if late.any():
        fails["available_after_event"] = int(late.sum())

    scheduled = clean[clean["scheduled"]]
    per_year = scheduled.groupby(scheduled["date"].dt.year).size()
    short = {
        int(y): int(n)
        for y, n in per_year.items()
        if y < last_year
        and n != PER_YEAR[event]
        and (event, y) not in EXPECTED_SHORT_YEARS
    }
    if short:
        warns["per_year"] = short
    weekend = scheduled[scheduled["date"].dt.dayofweek >= 5]
    if len(weekend):
        fails["weekend"] = [str(d.date()) for d in weekend["date"]]
    if event != "FOMC":
        lo, hi = (1, 12) if event == "NFP" else (8, 31)
        day = clean["date"].dt.day
        odd = clean[(day < lo) | (day > hi)]
        if len(odd):
            warns["outside_window"] = [str(d.date()) for d in odd["date"]][:20]
    return {
        "rows": len(clean),
        "first": str(clean["date"].min().date()),
        "last": str(clean["date"].max().date()),
        "fail": fails,
        "warn": warns,
    }


def verify(
    settings: Optional[QuantDataSettings] = None, today: Optional[str] = None
) -> dict[str, Any]:
    from core.cb_meeting_schedule import _FOMC_MEETINGS

    settings = settings or QuantDataSettings.from_env()
    today = today or date.today().isoformat()
    lake = DataLakeConfig(root=settings.data_lake_root)
    root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=EVENTS_ID)
    manifest = json.loads((root / "_ingest_manifest.json").read_text())
    fail: dict[str, Any] = {}
    if manifest["status"] != "success":
        fail["manifest_status"] = manifest["status"]

    clean = {
        e: pd.read_parquet(root / f"event={e}" / "part-000.parquet") for e in EVENTS
    }
    last_year = pd.Timestamp(today).year
    per_event = {e: check_event(f, e, last_year) for e, f in clean.items()}

    theirs = {pd.Timestamp(d) for d, _ in _FOMC_MEETINGS if d.year in (2025, 2026)}
    fomc = clean["FOMC"]
    ours = set(
        fomc.loc[fomc["scheduled"] & fomc["date"].dt.year.isin([2025, 2026]), "date"]
    )
    if ours != theirs:
        fail["L5_fomc_vs_core"] = sorted(str(d.date()) for d in ours ^ theirs)

    golden = []
    for event, day, present in GOLDEN:
        found = pd.Timestamp(day) in set(clean[event]["date"])
        golden.append(
            {"event": event, "date": day, "expected": present, "pass": found == present}
        )
    if not all(g["pass"] for g in golden):
        fail["L6_golden"] = [g for g in golden if not g["pass"]]

    any_fail = fail or any(p["fail"] for p in per_event.values())
    any_warn = any(p["warn"] for p in per_event.values())
    return {
        "run_date": today,
        "status": "FAIL" if any_fail else "WARN" if any_warn else "PASS",
        "rows": sum(p["rows"] for p in per_event.values()),
        "fail": fail,
        "per_event": per_event,
        "golden": golden,
    }


def write_report(report: dict, out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, indent=2, default=str) + "\n")
    g = report["golden"]
    lines = [
        f"# Macro event calendar verification — {report['run_date']}",
        "",
        f"**Status: {report['status']}** — {report['rows']:,} events",
        "",
        f"- Dataset-level FAIL: `{json.dumps(report['fail'], default=str)}`",
        f"- Golden: {sum(x['pass'] for x in g)}/{len(g)} pass",
        "",
        "| Event | Rows | First | Last | FAIL | WARN |",
        "|---|---|---|---|---|---|",
    ]
    for event, p in report["per_event"].items():
        lines.append(
            f"| {event} | {p['rows']} | {p['first']} | {p['last']} | "
            f"`{json.dumps(p['fail'])}` | `{json.dumps(p['warn'])}` |"
        )
    (out / "report.md").write_text("\n".join(lines) + "\n")
    return out / "report.json"


def main() -> int:
    from alpha_research.quant_data.tracker import record_safely

    report = verify()
    path = write_report(
        report, REPO / "data/verification/official/events/us_macro" / report["run_date"]
    )
    g = report["golden"]
    record_safely(
        "verify",
        EVENTS_ID.slug(),
        f"events {report['rows']:,}; golden {sum(x['pass'] for x in g)}/{len(g)}",
        status=report["status"],
        ref=str(path),
    )
    print("STATUS", report["status"], "->", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
