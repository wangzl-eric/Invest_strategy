"""Verify the NY Fed SOMA Treasury holdings (SOP L0-L7) and write the sign-off report.

Checks (thresholds fixed on 2026-11-12 after a nine-date scratch dry run of the API and
before the first full ingest; that dry run is where the conventions below come from)
  L0  manifest status success; every raw per-date file's sha256 recomputed = manifest;
      raw dates = manifest dates; clean rows = raw records = manifest rows; summary
      snapshot sha256 = manifest FAIL
  L1  schema of both tables; unique (as-of date, CUSIP); 9-character CUSIP; security
      type in {Bills, NotesBonds, FRNs, TIPS}; no null date, CUSIP, maturity or par FAIL
  L2  clean dates = the API's as-of list at ingest; consecutive dates 6, 7 or 8 days
      apart (Wednesdays, moved a day in holiday weeks); summary dates = holdings dates
      FAIL; latest date more than 10 days before the run date WARN
  L3  par < 0, maturity before the as-of date, coupon outside [0, 20] FAIL; par = 0 or
      share of the issue outside [0, 0.7005] (the SOMA per-issue limit is 70%) WARN;
      identities: par summed by security type = the summary endpoint within $1 FAIL;
      inflation compensation summed = the summary within $1 wherever it is itemised
      FAIL, and dates where it is not itemised although the summary reports it WARN;
      change from prior week = par now - par on the previous date, on at least 98% of
      rows, else WARN
  L4  every row's available_at = 17:00 ET on the first federal business day after its
      as-of date FAIL
  L5  second source: the Board's H.4.1 "U.S. Treasury securities held outright"
      (FRED TREAST, Wednesday level, $mn) against par + inflation compensation: any
      date off by more than 0.5% FAIL, more than 0.05% WARN; more than 1% of dates
      with no H.4.1 value WARN; skipped (offline) WARN. Also the API's own WAM on a
      seeded sample of 60 dates against ``wam_years``: off by more than 0.011y WARN
  L6  golden values typed from the H.4.1 releases themselves (federalreserve.gov
      /releases/h41/<date>/, Wednesday levels by security type, $mn) FAIL
  L7  dates revised at the source, or gone from its as-of list, since they were stored
      WARN

Known limitations (reported, not graded): the availability stamp applies today's
publication practice (next business day, with the H.4.1) to the whole history; the
per-security inflation compensation is not itemised on the earliest dates.

Output: data/verification/official/holdings/soma_treasury/<run date>/report.{json,md}
Usage:  python -m alpha_research.quant_data.verify_soma_holdings [--offline]
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import time
from datetime import date
from pathlib import Path
from typing import Any, Callable, Optional

import pandas as pd
import requests

from alpha_research.quant_data.connectors import soma_holdings as sh
from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.pipelines.ingest_soma_holdings import (
    HOLDINGS_FILE,
    SOMA_ID,
    canonical,
    read_raw,
    stored_dates,
)
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetLayer

REPO = Path(__file__).resolve().parents[2]
TREAST_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=TREAST"
DOLLAR_TOL = 1.0
ALLOWED_GAPS = (6, 7, 8)
STALE_DAYS = 10
ISSUE_SHARE_MAX = 0.7005
CHANGE_IDENTITY_MIN = 0.98
H41_FAIL, H41_WARN, H41_MISSING_MAX = 0.005, 0.0005, 0.01
WAM_SAMPLE, WAM_SEED, WAM_TOL = 60, 20261112, 0.011
#: (as-of date, field -> $mn): Wednesday levels typed from the H.4.1 release of the next
#: day, table 1. "nominal" is notes and bonds including FRNs; "total" adds bills, TIPS
#: and inflation compensation.
GOLDEN = [
    (
        "2012-06-27",
        {"bills": 18_423, "nominal": 1_570_357, "tips": 67_915, "inflation": 9_835}
        | {"total": 1_666_530},
    ),
    (
        "2020-03-25",
        {"bills": 326_044, "nominal": 2_456_125, "tips": 166_932, "inflation": 29_271}
        | {"total": 2_978_372},
    ),
    ("2024-01-03", {"total": 4_753_330}),
]
H41Fetcher = Callable[[], pd.Series]
WamFetcher = Callable[[str], float]


def read_clean(root: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    parts = sorted((root / "table=holdings").glob("year=*/part-000.parquet"))
    holdings = pd.concat([pd.read_parquet(p) for p in parts], ignore_index=True)
    summary = pd.read_parquet(root / "table=summary" / "part-000.parquet")
    return holdings.sort_values(["date", "cusip"]), summary.sort_values("date")


def fetch_treast() -> pd.Series:
    """H.4.1 Treasury securities held outright, Wednesday level, $mn (FRED TREAST)."""
    resp = requests.get(TREAST_URL, timeout=60)
    resp.raise_for_status()
    frame = pd.read_csv(io.StringIO(resp.text))
    frame.columns = ["date", "value"]
    values = pd.to_numeric(frame["value"], errors="coerce")
    return pd.Series(values.values, index=pd.to_datetime(frame["date"])).dropna()


def type_totals(holdings: pd.DataFrame) -> pd.DataFrame:
    """Par by security type and itemised inflation compensation, per as-of date."""
    par = holdings.pivot_table(
        index="date", columns="security_type", values="par_value", aggfunc="sum"
    ).reindex(columns=list(sh.SECURITY_TYPES))
    par = par.fillna(0.0)
    ic = holdings["inflation_compensation"].groupby(holdings["date"])
    par["inflation"] = ic.sum(min_count=1)
    return par


def _dates(index: Any, k: int = 10) -> dict[str, Any]:
    days = [str(pd.Timestamp(d).date()) for d in index]
    return {"dates": len(days), "sample": days[:k]}


def _rows(frame: pd.DataFrame, k: int = 10) -> dict[str, Any]:
    keys = [f"{d.date()} {c}" for d, c in zip(frame["date"], frame["cusip"])]
    return {"rows": len(frame), "sample": keys[:k]}


def check_rows(
    holdings: pd.DataFrame, summary: pd.DataFrame
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """L1 schema and keys, L2 cadence, L3 ranges and identities, L4 availability."""
    fail: dict[str, Any] = {}
    warn: dict[str, Any] = {}
    if list(holdings.columns) != list(sh.COLUMNS):
        fail["L1_schema"] = sorted(set(holdings.columns) ^ set(sh.COLUMNS))
        return fail, warn, {"rows": len(holdings)}
    if list(summary.columns) != list(sh.SUMMARY_COLUMNS):
        fail["L1_summary_schema"] = sorted(
            set(summary.columns) ^ set(sh.SUMMARY_COLUMNS)
        )
        return fail, warn, {"rows": len(holdings)}
    dup = holdings.duplicated(["date", "cusip"])
    if dup.any():
        fail["L1_duplicate_keys"] = _rows(holdings[dup])
    for col in ("date", "cusip", "maturity_date", "par_value"):
        if holdings[col].isna().any():
            fail[f"L1_null_{col}"] = int(holdings[col].isna().sum())
    bad = holdings["cusip"].str.len() != 9
    if bad.any():
        fail["L1_cusip"] = _rows(holdings[bad])
    bad = ~holdings["security_type"].isin(sh.SECURITY_TYPES)
    if bad.any():
        fail["L1_security_type"] = sorted(holdings.loc[bad, "security_type"].unique())

    days = pd.DatetimeIndex(sorted(holdings["date"].unique()))
    gaps = pd.Series(days[1:] - days[:-1], index=days[1:]).dt.days
    if (~gaps.isin(ALLOWED_GAPS)).any():
        fail["L2_cadence"] = _dates(gaps[~gaps.isin(ALLOWED_GAPS)].index)
    if set(summary["date"]) != set(days):
        fail["L2_summary_dates"] = _dates(set(summary["date"]) ^ set(days))

    if (holdings["par_value"] < 0).any():
        fail["L3_par_negative"] = _rows(holdings[holdings["par_value"] < 0])
    if (holdings["par_value"] == 0).any():
        warn["L3_par_zero"] = _rows(holdings[holdings["par_value"] == 0])
    bad = holdings["maturity_date"] < holdings["date"]
    if bad.any():
        fail["L3_matured"] = _rows(holdings[bad])
    coupon = holdings["coupon"].dropna()
    if ((coupon < 0) | (coupon > 20)).any():
        fail["L3_coupon"] = _rows(
            holdings.loc[coupon[(coupon < 0) | (coupon > 20)].index]
        )
    share = holdings["percent_outstanding"]
    bad = share.isna() | (share < 0) | (share > ISSUE_SHARE_MAX)
    if bad.any():
        warn["L3_issue_share"] = _rows(holdings[bad])

    totals = type_totals(holdings)
    ref = summary.set_index("date").reindex(totals.index)
    pairs = [("Bills", "bills"), ("NotesBonds", "notes_bonds")]
    pairs += [("FRNs", "frns"), ("TIPS", "tips")]
    for ours, theirs in pairs:
        off = (totals[ours] - ref[theirs].fillna(0.0)).abs() > DOLLAR_TOL
        if off.any():
            fail[f"L3_sum_{theirs}"] = _dates(off[off].index)
    ref_ic = ref["tips_inflation_compensation"].fillna(0.0)
    itemised = totals["inflation"].notna()
    off = itemised & ((totals["inflation"] - ref_ic).abs() > DOLLAR_TOL)
    if off.any():
        fail["L3_sum_inflation_compensation"] = _dates(off[off].index)
    missing = ~itemised & (ref_ic > 0)
    if missing.any():
        warn["L3_inflation_not_itemised"] = _dates(missing[missing].index) | {
            "last": str(missing[missing].index.max().date())
        }

    prev_day = dict(zip(days[1:], days[:-1]))
    later = holdings[holdings["date"] > days[0]]
    key = pd.MultiIndex.from_arrays([later["date"].map(prev_day), later["cusip"]])
    unique = holdings.drop_duplicates(["date", "cusip"])
    par = unique.set_index(["date", "cusip"])["par_value"]
    before = par.reindex(key).fillna(0.0).to_numpy()
    want = later["par_value"].to_numpy() - before
    got = later["change_from_prior_week"].to_numpy()
    agree = float((abs(got - want) <= DOLLAR_TOL).mean()) if len(later) else 1.0
    if agree < CHANGE_IDENTITY_MIN:
        warn["L3_change_identity"] = round(agree, 4)

    want_at = sh.available_instant(holdings["date"])
    if not holdings["available_at"].eq(want_at).all():
        fail["L4_available_at"] = int((~holdings["available_at"].eq(want_at)).sum())
    if not summary["available_at"].eq(sh.available_instant(summary["date"])).all():
        fail["L4_summary_available_at"] = True

    stats = {
        "rows": len(holdings),
        "dates": len(days),
        "first": str(days[0].date()),
        "last": str(days[-1].date()),
        "non_wednesday": [str(d.date()) for d in days[days.dayofweek != 2]],
        "securities": int(holdings["cusip"].nunique()),
        "rows_by_type": holdings["security_type"].value_counts().sort_index().to_dict(),
        "change_identity_share": round(agree, 4),
        "matures_on_asof_date": int(
            (holdings["maturity_date"] == holdings["date"]).sum()
        ),
        "latest_par_bn": round(
            float(totals.iloc[-1][list(sh.SECURITY_TYPES)].sum()) / 1e9, 1
        ),
    }
    return fail, warn, stats


def second_source(
    holdings: pd.DataFrame, summary: pd.DataFrame, h41: pd.Series
) -> dict[str, Any]:
    """L5: par + inflation compensation against the H.4.1 Wednesday level ($mn)."""
    par = holdings["par_value"].groupby(holdings["date"]).sum()
    ic = summary.set_index("date")["tips_inflation_compensation"].fillna(0.0)
    ours = (par + ic.reindex(par.index).fillna(0.0)) / 1e6
    rows, missing = [], []
    for day, value in ours.items():
        near = [day + pd.Timedelta(days=k) for k in (0, 1, -1)]
        wednesday = next((d for d in near if d.dayofweek == 2 and d in h41.index), None)
        if wednesday is None:
            missing.append(str(day.date()))
            continue
        rows.append((day, value, float(h41[wednesday])))
    frame = pd.DataFrame(rows, columns=["date", "ours", "h41"]).set_index("date")
    rel = (frame["ours"] - frame["h41"]).abs() / frame["h41"]

    def listing(mask: pd.Series) -> list[dict[str, Any]]:
        return [
            {"date": str(d.date()), "ours_mn": round(frame.at[d, "ours"], 1)}
            | {"h41_mn": frame.at[d, "h41"], "rel": round(float(rel[d]), 5)}
            for d in rel[mask].sort_values(ascending=False).index[:10]
        ]

    return {
        "compared": len(frame),
        "missing": missing,
        "max_rel": round(float(rel.max()), 6) if len(rel) else None,
        "median_rel": round(float(rel.median()), 8) if len(rel) else None,
        "over_fail": int((rel > H41_FAIL).sum()),
        "over_warn": int((rel > H41_WARN).sum()),
        "over_warn_last": str(rel[rel > H41_WARN].index.max().date())
        if (rel > H41_WARN).any()
        else None,
        "worst": listing(rel > H41_WARN),
    }


def wam_check(
    holdings: pd.DataFrame,
    fetch: WamFetcher,
    *,
    n: int = WAM_SAMPLE,
    pause: float = 0.2,
) -> dict[str, Any]:
    """L5: the API's own WAM against ours on a seeded sample of dates."""
    ours = sh.wam_years(holdings)
    sample = ours.sample(n=min(n, len(ours)), random_state=WAM_SEED).sort_index()
    off, failed = [], []
    for day, value in sample.items():
        try:
            theirs = fetch(str(day.date()))
        except (requests.RequestException, ValueError, KeyError) as e:
            failed.append(f"{day.date()}: {type(e).__name__}")
            continue
        finally:
            time.sleep(pause)
        if abs(value - theirs) > WAM_TOL:
            off.append(
                {"date": str(day.date()), "ours": round(value, 4), "api": theirs}
            )
    return {"sampled": len(sample), "off": off, "not_fetched": failed}


def golden(
    holdings: pd.DataFrame, values: Optional[list] = None
) -> list[dict[str, Any]]:
    totals = type_totals(holdings)
    out = []
    for day, want in GOLDEN if values is None else values:
        key = pd.Timestamp(day)
        got: dict[str, Any] = {}
        if key in totals.index:
            row = totals.loc[key].fillna(0.0)
            got = {
                "bills": row["Bills"],
                "nominal": row["NotesBonds"] + row["FRNs"],
                "tips": row["TIPS"],
                "inflation": row["inflation"],
            }
            got["total"] = sum(got.values())
            got = {k: round(v / 1e6, 1) for k, v in got.items() if k in want}
        ok = bool(got) and all(abs(got[k] - v) <= 1.0 for k, v in want.items())
        out.append({"date": day, "want": want, "got": got, "pass": bool(ok)})
    return out


def verify(
    settings: Optional[QuantDataSettings] = None,
    today: Optional[str] = None,
    *,
    offline: bool = False,
    fetch_h41: H41Fetcher = fetch_treast,
    fetch_wam: WamFetcher = sh.fetch_wam,
    golden_values: Optional[list] = None,
) -> dict[str, Any]:
    settings = settings or QuantDataSettings.from_env()
    today = today or date.today().isoformat()
    lake = DataLakeConfig(root=settings.data_lake_root)
    raw_root = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=SOMA_ID)
    root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=SOMA_ID)
    manifest = json.loads((root / "_ingest_manifest.json").read_text())
    fail: dict[str, Any] = {}
    warn: dict[str, Any] = {}
    if manifest.get("status") != "success":
        fail["L0_manifest"] = manifest.get("error") or manifest.get("status")
        return _report(today, fail, warn, {}, {}, {}, [], manifest)

    holdings, summary = read_clean(root)
    listed = {f["asof"]: f for f in manifest["files"]}
    on_disk = stored_dates(raw_root)
    if set(on_disk) != set(listed):
        fail["L0_raw_dates"] = _dates(sorted(set(on_disk) ^ set(listed)))
    bad_sha, raw_records = [], 0
    for day in sorted(set(on_disk) & set(listed)):
        records = read_raw(raw_root / f"asof={day}" / HOLDINGS_FILE)
        raw_records += len(records)
        if hashlib.sha256(canonical(records)).hexdigest() != listed[day]["sha256"]:
            bad_sha.append(day)
    if bad_sha:
        fail["L0_sha256"] = {"dates": len(bad_sha), "sample": bad_sha[:10]}
    if not len(holdings) == raw_records == manifest["outputs"]["rows"]:
        fail["L0_rows"] = {
            "clean": len(holdings),
            "raw": raw_records,
            "manifest": manifest["outputs"]["rows"],
        }
    snap = read_raw(raw_root / manifest["request"]["summary_snapshot"])
    if (
        hashlib.sha256(canonical(snap)).hexdigest()
        != manifest["request"]["summary_sha256"]
    ):
        fail["L0_summary_sha256"] = True

    row_fail, row_warn, stats = check_rows(holdings, summary)
    fail.update(row_fail)
    warn.update(row_warn)
    if "L1_schema" in fail or "L1_summary_schema" in fail:
        return _report(today, fail, warn, stats, {}, {}, [], manifest)
    clean_days = {str(d.date()) for d in holdings["date"].unique()}
    if clean_days != set(manifest["outputs"]["api_dates"]):
        fail["L2_api_dates"] = _dates(
            sorted(clean_days ^ set(manifest["outputs"]["api_dates"]))
        )
    age = (pd.Timestamp(today) - holdings["date"].max()).days
    if age > STALE_DAYS:
        warn["L2_stale"] = f"latest as-of date is {age} days before the run date"

    if offline:
        l5: dict[str, Any] = {"skipped": "offline"}
        wam: dict[str, Any] = {"skipped": "offline"}
        warn["L5_second_source"] = "skipped (offline)"
    else:
        l5 = second_source(holdings, summary, fetch_h41())
        if l5["over_fail"]:
            fail["L5_h41"] = l5["worst"]
        elif l5["over_warn"]:
            warn["L5_h41"] = {
                "dates": l5["over_warn"],
                "last": l5["over_warn_last"],
                "max_rel": l5["max_rel"],
            }
        if len(l5["missing"]) > H41_MISSING_MAX * stats["dates"]:
            warn["L5_h41_missing"] = l5["missing"][:20]
        wam = wam_check(holdings, fetch_wam)
        if wam["off"] or wam["not_fetched"]:
            warn["L5_wam"] = {"off": wam["off"], "not_fetched": wam["not_fetched"]}

    gold = golden(holdings, golden_values)
    if not all(g["pass"] for g in gold):
        fail["L6_golden"] = [g for g in gold if not g["pass"]]

    anomalies = manifest.get("anomalies", {})
    if anomalies.get("revised_dates") or anomalies.get("dates_gone_from_api"):
        warn["L7_revisions"] = anomalies | {
            "sample": manifest["outputs"].get("revised_sample", [])
        }
    return _report(today, fail, warn, stats, l5, wam, gold, manifest)


def _report(today, fail, warn, stats, l5, wam, gold, manifest) -> dict[str, Any]:
    return {
        "dataset": SOMA_ID.slug(),
        "run_date": today,
        "status": "FAIL" if fail else "WARN" if warn else "PASS",
        "fail": fail,
        "warn": warn,
        "stats": stats,
        "L5_h41": l5,
        "L5_wam": wam,
        "golden": gold,
        "limitations": [
            "available_at applies today's publication practice (next federal business "
            "day, 17:00 ET) to the whole history; real-time availability of the "
            "security-level file in 2003-2009 is not verified",
            "per-security inflation compensation is not itemised on the earliest dates",
        ],
        "code": manifest.get("code"),
    }


def write_report(report: dict, out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, indent=2, default=str) + "\n")
    g, s, l5, wam = (
        report["golden"],
        report["stats"],
        report["L5_h41"],
        report["L5_wam"],
    )
    lines = [
        f"# NY Fed SOMA Treasury holdings verification — {report['run_date']}",
        "",
        f"**Status: {report['status']}** — {s.get('rows', 0):,} holdings rows on "
        f"{s.get('dates', 0):,} as-of dates, {s.get('first')} to {s.get('last')}; "
        f"{s.get('securities', 0):,} securities",
        "",
        f"- FAIL: `{json.dumps(report['fail'], default=str)}`",
        f"- WARN: `{json.dumps(report['warn'], default=str)}`",
        f"- Golden (H.4.1 releases): {sum(x['pass'] for x in g)}/{len(g)} pass",
    ]
    if "skipped" in l5 or not l5:
        lines.append("- Second source (H.4.1 via FRED TREAST): skipped")
    else:
        lines.append(
            f"- Second source (H.4.1 via FRED TREAST): {l5['compared']:,} dates "
            f"compared, median gap {l5['median_rel']:.6%}, largest {l5['max_rel']:.4%}; "
            f"{l5['over_warn']} over 0.05%, {l5['over_fail']} over 0.5%, "
            f"{len(l5['missing'])} with no H.4.1 value"
        )
        lines.append(
            f"- API weighted-average maturity: {wam['sampled']} dates sampled, "
            f"{len(wam['off'])} off by more than {WAM_TOL}y, "
            f"{len(wam['not_fetched'])} not fetched"
        )
    lines.append(
        f"- Change-from-prior-week identity holds on "
        f"{s.get('change_identity_share', 0):.2%} of rows"
    )
    lines += ["", "Known limitations:"] + [f"- {x}" for x in report["limitations"]]
    lines += ["", "| Security type | Rows |", "|---|---|"]
    lines += [f"| {t} | {n:,} |" for t, n in s.get("rows_by_type", {}).items()]
    (out / "report.md").write_text("\n".join(lines) + "\n")
    return out / "report.json"


def main(argv: Optional[list[str]] = None) -> int:
    from alpha_research.quant_data.tracker import record_safely

    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--offline", action="store_true", help="skip the L5 second source")
    args = ap.parse_args(argv)
    report = verify(offline=args.offline)
    path = write_report(
        report,
        REPO / "data/verification/official/holdings/soma_treasury" / report["run_date"],
    )
    g = report["golden"]
    record_safely(
        "verify",
        SOMA_ID.slug(),
        f"holdings rows {report['stats'].get('rows', 0):,} on "
        f"{report['stats'].get('dates', 0):,} dates; golden "
        f"{sum(x['pass'] for x in g)}/{len(g)}",
        status=report["status"],
        ref=str(path.relative_to(REPO)),
    )
    print("STATUS", report["status"], "->", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
