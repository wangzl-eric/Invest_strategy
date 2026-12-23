"""Verify the FRED macro lake (SOP L0–L7) and write the sign-off report.

Checks (thresholds fixed before the first run, 2026-10-18)
  L0  manifest status success; snapshot sha256 recomputed = manifest; clean rows = manifest
  L1  schema; unique observation date per series; finite values; UTC availability
  L2  first observation = FRED's observation_start FAIL; gap > 1.5x the native spacing
      (daily: > 7 calendar days) WARN; last observation older than its publication lag +
      one period + 15 days WARN; dated after the run WARN; < 5 years of history WARN
      (revised after run 1, before sign-off: a 2x gap missed the single missing month of
      CPI / UNRATE in Oct 2025, and a fixed staleness limit flagged PCE released on time)
  L3  Percent units within [-20, 100], other units >= 0 FAIL; a series whose FRED title starts with
      "Net Percentage" (share tightening minus share easing) within [-100, 100] (G245, lead 2026-12-22:
      DRTSCILM's net easing of -32.4 is a real value)
  L4  value_available_at = date + registered lag (or the weekly release rule, G286) at 09:00 ET FAIL
  L5  T10Y2Y = DGS10 - DGS2 within 0.011 on >= 99% of common dates FAIL;
      ZQ expiry settle = 100 - mean daily DFF of the month (CME, lake futures chain):
      share within 0.5 bp < 95% WARN, < 80% FAIL;
      H.4.1 buckets TREAS15 + ... + TREAS10Y = TREAST within $5mn on every week FAIL
      (added 2026-11-04 with the buckets, IDEA-005)
  L6  golden values from the public record FAIL
  L5 and L6 read a series that is not in the current manifest from its clean file in the lake, so a
  partial ingest (``--series``) still runs them (G245, 2026-12-22: three partial ingests had shown a false
  FAIL). A check whose series the lake does not hold is listed under ``not_run``; a golden value that was
  not run never counts as passed.
  L7  revisions since the previous snapshot: reported (normal for macro), not graded

Output: data/verification/fred/macro/global/<run date>/report.{json,md}
Usage:  python -m alpha_research.quant_data.verify_fred
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd

from alpha_research.quant_data.connectors import fred_series as fs
from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.pipelines.ingest_fred import FRED_ID, snapshot_sha256
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetLayer

REPO = Path(__file__).resolve().parents[2]
SPACING = {"D": 1, "W": 7, "M": 31, "Q": 92}
STALE_GRACE_DAYS = 15
MIN_HISTORY_YEARS = 5
GOLDEN = [  # (series, observation date, value) — public record
    ("UNRATE", "2020-04-01", 14.8),
    ("DGS10", "2020-03-09", 0.54),
    ("DGS10", "2020-08-04", 0.52),
    # G245: net share of banks tightening C&I standards, Fed SLOOS (lead confirmed on the Fed's release, 2026-12-22)
    ("DRTSCILM", "2008-10-01", 83.6),
    ("DRTSCILM", "2020-07-01", 71.2),
]
#: series the L5 identities and the ZQ check need, read from the lake when the manifest does not list them
IDENTITY_SERIES = ("T10Y2Y", "DGS10", "DGS2", "TREAST", "DFF") + (
    "TREAS15",
    "TREAS1590",
    "TREAS911Y",
    "TREAS1T5",
    "TREAS5T10",
    "TREAS10Y",
)


def is_net_percentage(info: dict[str, Any]) -> bool:
    """A diffusion series (share tightening minus share easing): FRED title starts with "Net Percentage"."""
    return str(info.get("title") or "").startswith("Net Percentage")


def check_series(
    clean: pd.DataFrame, info: dict[str, Any], *, series_id: str, today: str
) -> dict[str, Any]:
    fails: dict[str, Any] = {}
    warns: dict[str, Any] = {}
    freq = (info.get("frequency") or "D")[0].upper()
    d = clean["date"]

    if list(clean.columns) != list(fs.COLUMNS):
        fails["schema"] = list(clean.columns)
    if d.duplicated().any():
        fails["duplicate_date"] = int(d.duplicated().sum())
    if not np.isfinite(clean["value"]).all():
        fails["non_finite"] = int((~np.isfinite(clean["value"])).sum())
    if str(clean["value_available_at"].dt.tz) != "UTC":
        fails["timezone"] = True

    if (
        info.get("observation_start")
        and str(d.iloc[0].date()) != info["observation_start"]
    ):
        fails["start_not_observation_start"] = {
            "first": str(d.iloc[0].date()),
            "observation_start": info["observation_start"],
        }
    limit = 7 if freq == "D" else 1.5 * SPACING.get(freq, 31)
    gaps = d.diff().dt.days
    if (gaps > limit).any():
        warns["gaps"] = {
            "n": int((gaps > limit).sum()),
            "after": [str(x.date()) for x in d[gaps > limit][-10:]],
        }
    run = pd.Timestamp(today)
    stale_limit = fs.lag_days(series_id) + SPACING.get(freq, 31) + STALE_GRACE_DAYS
    if (run - d.iloc[-1]).days > stale_limit:
        warns["stale_end"] = str(d.iloc[-1].date())
    if (d > run).any():
        warns["future_dated"] = [str(x.date()) for x in d[d > run]]
    if (d.iloc[-1] - d.iloc[0]).days < 365 * MIN_HISTORY_YEARS:
        warns["short_history"] = {"first": str(d.iloc[0].date())}

    if "Percent" in (info.get("units") or "") and is_net_percentage(info):
        bad = ~clean["value"].between(-100, 100)
    elif "Percent" in (info.get("units") or ""):
        bad = ~clean["value"].between(-20, 100)
    else:
        bad = clean["value"] < 0
    if bad.any():
        fails["value_domain"] = [str(x.date()) for x in d[bad][:20]]

    expected = fs.with_availability(clean[["date", "value"]], series_id)[
        "value_available_at"
    ]
    if (clean["value_available_at"].reset_index(drop=True) != expected).any():
        fails["availability"] = True
    return {
        "rows": len(clean),
        "first": str(d.iloc[0].date()),
        "last": str(d.iloc[-1].date()),
        "frequency": info.get("frequency"),
        "fail": fails,
        "warn": warns,
    }


def t10y2y_identity(series: dict[str, pd.DataFrame]) -> Optional[dict[str, Any]]:
    if not {"T10Y2Y", "DGS10", "DGS2"} <= set(series):
        return None
    s = {k: series[k].set_index("date")["value"] for k in ("T10Y2Y", "DGS10", "DGS2")}
    j = pd.concat(s, axis=1, join="inner")
    diff = (j["T10Y2Y"] - (j["DGS10"] - j["DGS2"])).abs()
    return {
        "dates": len(j),
        "within_0.011": float((diff <= 0.011).mean()),
        "max_abs": float(diff.max()),
    }


#: H.4.1 remaining-maturity buckets that partition the Fed's outright Treasuries.
H41_BUCKETS = ("TREAS15", "TREAS1590", "TREAS911Y", "TREAS1T5", "TREAS5T10", "TREAS10Y")
H41_TOLERANCE = 5.0  # $mn: each bucket is rounded to $1mn


def h41_identity(series: dict[str, pd.DataFrame]) -> Optional[dict[str, Any]]:
    """The six maturity buckets sum to TREAST (Wednesday levels, $mn)."""
    if not {"TREAST", *H41_BUCKETS} <= set(series):
        return None
    s = {k: series[k].set_index("date")["value"] for k in ("TREAST", *H41_BUCKETS)}
    j = pd.concat(s, axis=1, join="inner").dropna()
    diff = (j[list(H41_BUCKETS)].sum(axis=1) - j["TREAST"]).abs()
    return {
        "weeks": len(j),
        "within_tolerance": float((diff <= H41_TOLERANCE).mean()),
        "max_abs_mn": float(diff.max()),
    }


def zq_identity(
    dff: pd.DataFrame, settings: QuantDataSettings
) -> Optional[dict[str, Any]]:
    from alpha_research.quant_data.lake import get_futures_chain

    ch = get_futures_chain(["ZQ"], "2010-01-01", pit=False, settings=settings)
    if ch.empty:
        return None
    last = (
        ch.dropna(subset=["settle"])
        .sort_values("session_date")
        .groupby("raw_symbol")
        .tail(1)
    )
    exp_day = last["expiration"].dt.tz_localize(None).dt.normalize()
    last = last[exp_day == last["session_date"]]
    eff = dff.set_index("date")["value"]
    diffs = []
    for r in last.itertuples():
        m = r.expiration.tz_localize(None).to_period("M")
        month = eff.reindex(pd.date_range(m.start_time, m.end_time.normalize()))
        if not month.isna().any():
            diffs.append((r.settle - (100 - month.mean())) * 100)
    d = pd.Series(diffs, dtype=float)
    if d.empty:
        return None
    return {
        "contracts": len(d),
        "within_0.5bp": float((d.abs() <= 0.5).mean()),
        "max_abs_bp": float(d.abs().max()),
    }


def verify(
    settings: Optional[QuantDataSettings] = None, today: Optional[str] = None
) -> dict:
    settings = settings or QuantDataSettings.from_env()
    today = today or date.today().isoformat()
    lake = DataLakeConfig(root=settings.data_lake_root)
    raw_root = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=FRED_ID)
    clean_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=FRED_ID)
    manifest = json.loads((clean_root / "_ingest_manifest.json").read_text())
    report: dict[str, Any] = {
        "dataset": FRED_ID.slug(),
        "run_date": today,
        "fail": {},
        "warn": {},
    }
    if manifest.get("status") != "success":
        report["fail"]["L0_manifest"] = manifest.get("error", manifest.get("status"))

    per: dict[str, Any] = {}
    frames: dict[str, pd.DataFrame] = {}
    for entry in manifest.get("files", []):
        sid = entry["series_id"]
        snap = pd.read_parquet(raw_root / entry["snapshot"])
        clean = pd.read_parquet(clean_root / f"series_id={sid}" / "part-000.parquet")
        frames[sid] = clean
        res = check_series(clean, entry, series_id=sid, today=today)
        if snapshot_sha256(snap) != entry["sha256"]:
            res["fail"]["L0_sha256"] = True
        if len(clean) != entry["rows"]:
            res["fail"]["L0_rows"] = {"clean": len(clean), "manifest": entry["rows"]}
        res["revisions"] = entry.get("revisions")
        per[sid] = res

    # series outside this manifest: read their clean files, so a partial ingest still runs L5 and L6
    from_lake: list[str] = []
    wanted = set(IDENTITY_SERIES) | {sid for sid, _, _ in GOLDEN}
    for sid in sorted(wanted - set(frames)):
        f = clean_root / f"series_id={sid}" / "part-000.parquet"
        if f.exists():
            frames[sid] = pd.read_parquet(f)
            from_lake.append(sid)
    report["read_from_lake"] = from_lake
    report["not_run"] = []

    ident = t10y2y_identity(frames)
    if ident is None:
        report["not_run"].append("L5_t10y2y")
    report["L5_t10y2y"] = ident
    if ident and ident["within_0.011"] < 0.99:
        report["fail"]["L5_t10y2y"] = ident
    h41 = h41_identity(frames)
    if h41 is None:
        report["not_run"].append("L5_h41_buckets")
    report["L5_h41_buckets"] = h41
    if h41 and h41["within_tolerance"] < 1.0:
        report["fail"]["L5_h41_buckets"] = h41
    zq = zq_identity(frames["DFF"], settings) if "DFF" in frames else None
    report["L5_zq_dff"] = zq
    if zq is None:
        report["not_run"].append("L5_zq_dff")
    if zq and zq["within_0.5bp"] < 0.80:
        report["fail"]["L5_zq_dff"] = zq
    elif zq and zq["within_0.5bp"] < 0.95:
        report["warn"]["L5_zq_dff"] = zq

    gold = []
    for sid, day, want in GOLDEN:
        f = frames.get(sid)
        row = (
            f.loc[f["date"] == pd.Timestamp(day), "value"]
            if f is not None
            else pd.Series(dtype=float)
        )
        got = float(row.iloc[0]) if len(row) else None
        gold.append(
            {
                "series": sid,
                "date": day,
                "want": want,
                "got": got,
                "pass": got is not None and abs(got - want) < 1e-9,
                "not_run": f is None,
            }
        )
    report["golden"] = gold
    if not all(g["pass"] for g in gold):
        report["fail"]["L6_golden"] = [g for g in gold if not g["pass"]]

    report["rows"] = sum(r["rows"] for r in per.values())
    report["per_series"] = per
    any_fail = report["fail"] or any(r["fail"] for r in per.values())
    any_warn = report["warn"] or any(r["warn"] for r in per.values())
    report["status"] = "FAIL" if any_fail else ("WARN" if any_warn else "PASS")
    report["code"] = manifest.get("code")
    return report


def write_report(report: dict, out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, indent=2, default=str) + "\n")
    g = report["golden"]
    lines = [
        f"# FRED macro verification — {report['run_date']}",
        "",
        f"**Status: {report['status']}** — {report['rows']:,} observations, {len(report['per_series'])} series",
        "",
        f"- Dataset-level FAIL: `{json.dumps(report['fail'], default=str)}`",
        f"- Dataset-level WARN: `{json.dumps(report['warn'], default=str)}`",
        f"- L5 T10Y2Y = DGS10 − DGS2: `{json.dumps(report['L5_t10y2y'])}`",
        f"- L5 ZQ expiry settle vs DFF: `{json.dumps(report['L5_zq_dff'])}`",
        f"- L5 H.4.1 buckets = TREAST: `{json.dumps(report.get('L5_h41_buckets'))}`",
        f"- Golden: {sum(x['pass'] for x in g)}/{len(g)} pass"
        f" ({sum(bool(x.get('not_run')) for x in g)} not run: the lake has no file; not run never counts as passed)",
        f"- Read from the lake (outside this manifest): {', '.join(report.get('read_from_lake', [])) or '—'}",
        f"- Checks not run (series not in the lake): {', '.join(report.get('not_run', [])) or '—'}",
        "",
        "| series | frequency | obs | first | last | FAIL | WARN |",
        "|---|---|---|---|---|---|---|",
    ]
    for sid, r in report["per_series"].items():
        lines.append(
            f"| {sid} | {r['frequency']} | {r['rows']:,} | {r['first']} | {r['last']} | "
            f"{', '.join(r['fail']) or '—'} | {', '.join(r['warn']) or '—'} |"
        )
    (out / "report.md").write_text("\n".join(lines) + "\n")
    return out / "report.json"


def main() -> int:
    from alpha_research.quant_data.tracker import record_safely

    report = verify()
    path = write_report(
        report, REPO / "data/verification/fred/macro/global" / report["run_date"]
    )
    zq = report["L5_zq_dff"] or {}
    record_safely(
        "verify",
        FRED_ID.slug(),
        f"observations {report['rows']:,}, {len(report['per_series'])} series; "
        f"T10Y2Y identity {report['L5_t10y2y'] and round(report['L5_t10y2y']['within_0.011'], 4)}; "
        f"ZQ vs DFF within 0.5bp {zq.get('within_0.5bp') and round(zq['within_0.5bp'], 3)}; "
        f"golden {sum(x['pass'] for x in report['golden'])}/{len(report['golden'])}",
        status=report["status"],
        ref=str(path),
    )
    print("STATUS", report["status"], "->", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
