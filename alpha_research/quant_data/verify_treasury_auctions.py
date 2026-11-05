"""Verify the US Treasury auction results (SOP L0-L7) and write the sign-off report.

Checks (thresholds fixed before the first full run, 2026-11-04)
  L0  manifest status success; raw snapshot sha256 recomputed = manifest; clean rows =
      records received = manifest rows FAIL
  L1  schema; unique (auction date, CUSIP); every row has a tenor; announcement <=
      auction <= issue <= maturity FAIL. Accounting identities wherever the bidder
      breakdown is reported (2008 on): total accepted = competitive + non-competitive +
      FIMA + SOMA within $1,000, competitive = primary dealers + direct + indirect within
      $1,000 FAIL, unless the press release itself carries the error
      (KNOWN_SOURCE_ERRORS) WARN; public issue (total - SOMA) within 0.1% of the
      offering FAIL
  L2  regular-cycle schedule in complete years from 2010: 2Y/3Y/5Y/7Y/10Y/30Y 12 a year,
      20Y 12 a year from 2021, FRN2Y 12 a year from 2014, BILL13W/BILL26W 52-53 a year,
      not counting small-value test auctions (offering <= $100mn) WARN
      (revised after the scratch-lake dry run, before sign-off: the dry run found four
      $25mn contingency-test reopenings and one press release that does not add up)
  L3  offering > 0; bid-to-cover in [1, 15]; high yield in [-3, 20] (TIPS go negative);
      bill high discount rate and investment rate in [0, 20] FAIL
  L4  every value's *_available_at = 16:00 ET on its announcement date (offering,
      maturing holdings) or auction date (results) FAIL
  L5  second source: TreasuryDirect (TA_WS, a separate Treasury system) on a seeded
      random sample of auctions: offering, total accepted, SOMA and high rate equal
      FAIL; more than 10% of the sample not found there WARN; skipped (offline) WARN
  L6  golden values from the results press releases (treasurydirect.gov PDFs) FAIL
  L7  revisions and deletions since the previous snapshot: results are final, so any
      WARN

Known limitations (reported, not graded): before 2008 SOMA and the bidder breakdown are
null and ``total_accepted`` includes Fed and foreign add-ons (the 2006-02-09 release
shows $841mn of Federal Reserve take-up the API omits), so ``offering_amt`` is the only
clean public-supply number there.

Output: data/verification/official/auctions/us_treasury/<run date>/report.{json,md}
Usage:  python -m alpha_research.quant_data.verify_treasury_auctions [--offline]
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
import time
from datetime import date
from pathlib import Path
from typing import Any, Callable, Optional

import numpy as np
import pandas as pd
import requests

from alpha_research.quant_data.connectors import treasury_auctions as ta
from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.pipelines.ingest_treasury_auctions import AUCTIONS_ID
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetLayer

REPO = Path(__file__).resolve().parents[2]
TD_URL = "https://www.treasurydirect.gov/TA_WS/securities/search"
AMOUNT_TOL = 1000.0  # dollars
PUBLIC_VS_OFFERING_TOL = 0.001
SCHEDULE_FROM = 2010
MONTHLY = {"2Y": 2010, "3Y": 2010, "5Y": 2010, "7Y": 2010, "10Y": 2010}
MONTHLY.update({"30Y": 2010, "20Y": 2021, "FRN2Y": 2014})
WEEKLY_BILLS = ("BILL13W", "BILL26W")
#: Treasury's small-value contingency tests ($25mn reopenings, primary dealers bidding
#: by telephone through FRBNY, e.g. announcement A_20190621_1): real, negligible issues.
SMALL_VALUE_MAX = 100e6
#: (auction date, CUSIP) -> the press release's own inconsistency, reproduced by the API.
KNOWN_SOURCE_ERRORS = {
    ("2009-01-26", "912795L66"): "R_20090126_1: primary dealer + direct + indirect "
    "= $26,385,980,500, total competitive printed $26,395,980,500 ($10mn)",
}
SAMPLE_SIZE = 120
SAMPLE_SEED = 20261104
GOLDEN = [  # (auction date, CUSIP, tenor, field -> value): results press releases
    (
        "2024-11-05",
        "91282CLW9",
        "10Y",
        {
            "total_accepted": 52_207_159_000,
            "soma_accepted": 10_207_143_200,
            "comp_accepted": 41_821_963_300,
            "high_yield": 4.347,
        },
    ),
    (
        "2021-02-25",
        "91282CBP5",
        "7Y",
        {
            "total_accepted": 75_431_149_700,
            "soma_accepted": 13_431_124_300,
            "high_yield": 1.195,
        },
    ),
    (
        "2020-05-20",
        "912810SR0",
        "20Y",
        {
            "total_accepted": 22_099_678_800,
            "soma_accepted": 2_099_658_500,
            "high_yield": 1.220,
        },
    ),
    (
        "2014-01-29",
        "912828WK2",
        "FRN2Y",
        {
            "total_accepted": 15_000_071_200,
            "soma_accepted": 0,
            "high_discnt_margin": 0.045,
        },
    ),
    (
        "2009-02-11",
        "912828KD1",
        "10Y",
        {
            "total_accepted": 22_069_329_400,
            "soma_accepted": 1_069_326_500,
            "high_yield": 2.818,
        },
    ),
    (
        "2008-12-09",
        "912795J69",
        "BILL4W",
        {
            "total_accepted": 32_420_952_400,
            "soma_accepted": 2_418_028_000,
            "high_discnt_rate": 0.0,
        },
    ),
    (
        "2006-02-09",
        "912810FT0",
        "30Y",
        {"total_accepted": 14_841_330_000, "high_yield": 4.530},
    ),
]
#: TreasuryDirect field -> our column.
TD_FIELDS = {
    "offeringAmount": "offering_amt",
    "grandTotalParAwarded": "total_accepted",
    "somaNoncompetitiveParAwarded": "soma_accepted",
    "highYield": "high_yield",
    "highDiscountMargin": "high_discnt_margin",
    "highInvestmentRate": "high_investment_rate",
}
TdFetcher = Callable[[str], list[dict[str, Any]]]


def read_clean(root: Path) -> pd.DataFrame:
    parts = []
    for path in sorted(root.glob("security_type=*/part-000.parquet")):
        frame = pd.read_parquet(path)
        frame.insert(2, "security_type", path.parent.name.split("=", 1)[1])
        parts.append(frame)
    return pd.concat(parts, ignore_index=True).sort_values(["date", "cusip"])


def check_rows(clean: pd.DataFrame) -> tuple[dict[str, Any], dict[str, Any]]:
    """L1 schema, keys, dates and identities; L3 ranges; L4 availability."""
    fail: dict[str, Any] = {}
    if list(clean.columns) != list(ta.COLUMNS):
        fail["L1_schema"] = sorted(set(clean.columns) ^ set(ta.COLUMNS))
    dup = clean.duplicated(["date", "cusip"])
    if dup.any():
        fail["L1_duplicate_keys"] = int(dup.sum())
    if clean["tenor"].isna().any():
        fail["L1_no_tenor"] = int(clean["tenor"].isna().sum())
    order = [
        ("announcement_date", "date"),
        ("date", "issue_date"),
        ("issue_date", "maturity_date"),
    ]
    for a, b in order:
        bad = clean[a] > clean[b]
        if bad.any():
            fail[f"L1_{a}_after_{b}"] = int(bad.sum())

    rep = clean[clean["comp_accepted"].notna()]
    parts = ["comp_accepted", "noncomp_accepted", "fima_noncomp_accepted"]
    total = rep[parts + ["soma_accepted"]].fillna(0).sum(axis=1)
    off = (rep["total_accepted"] - total).abs() > AMOUNT_TOL
    if off.any():
        fail["L1_total_identity"] = _sample(rep[off])
    bidders = ["primary_dealer_accepted", "direct_bidder_accepted"]
    bidders.append("indirect_bidder_accepted")
    comp = rep[bidders].sum(axis=1, min_count=3)
    off = (rep["comp_accepted"] - comp).abs() > AMOUNT_TOL
    keys = [(str(d.date()), c) for d, c in zip(rep["date"], rep["cusip"])]
    known = pd.Series([k in KNOWN_SOURCE_ERRORS for k in keys], index=rep.index)
    if (off & ~known).any():
        fail["L1_bidder_identity"] = _sample(rep[off & ~known])
    source_errors = [
        f"{d} {c}: {KNOWN_SOURCE_ERRORS[(d, c)]}"
        for (d, c), bad in zip(keys, off & known)
        if bad
    ]
    public = rep["total_accepted"] - rep["soma_accepted"]
    rel = (public - rep["offering_amt"]).abs() / rep["offering_amt"]
    if (rel > PUBLIC_VS_OFFERING_TOL).any():
        fail["L1_public_vs_offering"] = _sample(rep[rel > PUBLIC_VS_OFFERING_TOL])

    ranges = [
        ("offering_amt", 0.0, np.inf, False),
        ("bid_to_cover_ratio", 1.0, 15.0, True),
        ("high_yield", -3.0, 20.0, True),
        ("high_discnt_rate", 0.0, 20.0, True),
        ("high_investment_rate", 0.0, 20.0, True),
    ]
    for col, lo, hi, closed in ranges:
        v = clean[col].dropna()
        bad = (v < lo) | (v > hi) if closed else (v <= lo) | (v > hi)
        if bad.any():
            fail[f"L3_{col}"] = _sample(clean.loc[bad[bad].index])

    for col in ta.VALUES:
        day = clean["announcement_date"] if col in ta.ANNOUNCED else clean["date"]
        want = ta.available_instant(day)
        if not clean[f"{col}_available_at"].eq(want).all():
            fail[f"L4_{col}_available_at"] = int(
                (~clean[f"{col}_available_at"].eq(want)).sum()
            )
    stats = {
        "rows": len(clean),
        "first": str(clean["date"].min().date()),
        "last": str(clean["date"].max().date()),
        "breakdown_from": str(rep["date"].min().date()) if len(rep) else None,
        "tenors": clean["tenor"].value_counts().sort_index().to_dict(),
        "small_value_tests": _sample(
            clean[clean["offering_amt"] <= SMALL_VALUE_MAX], 50
        ),
        "known_source_errors": source_errors,
    }
    return fail, stats


def check_schedule(clean: pd.DataFrame, last_year: int) -> dict[str, Any]:
    """L2: auctions per complete year vs the regular cycle, unexplained deviations."""
    regular = clean[clean["offering_amt"] > SMALL_VALUE_MAX]
    counts = regular.groupby([regular["tenor"], regular["date"].dt.year]).size()
    warn: dict[str, Any] = {}
    for tenor, start in [*MONTHLY.items(), *((b, SCHEDULE_FROM) for b in WEEKLY_BILLS)]:
        want = (52, 53) if tenor in WEEKLY_BILLS else (12,)
        for year in range(max(start, SCHEDULE_FROM), last_year):
            n = int(counts.get((tenor, year), 0))
            if n not in want:
                warn[f"{tenor} {year}"] = n
    return warn


def td_search(cusip: str) -> list[dict[str, Any]]:
    resp = requests.get(
        TD_URL,
        params={"cusip": cusip, "format": "json"},
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()


def _num(value: Any) -> Optional[float]:
    try:
        return float(value) if value not in (None, "", "null") else None
    except (TypeError, ValueError):
        return None


def second_source(
    clean: pd.DataFrame,
    *,
    fetch: TdFetcher = td_search,
    n: int = SAMPLE_SIZE,
    pause: float = 0.3,
) -> dict[str, Any]:
    """L5: compare a seeded random sample with TreasuryDirect, field by field."""
    sample = clean.sample(n=min(n, len(clean)), random_state=SAMPLE_SEED)
    mismatches, missing, compared = [], [], 0
    for row in sample.itertuples(index=False):
        try:
            theirs = [
                r
                for r in fetch(row.cusip)
                if str(r.get("competitiveAuctionCloseDate", ""))[:10]
                == str(row.date.date())
            ]
        except requests.RequestException as e:
            missing.append(f"{row.date.date()} {row.cusip}: {type(e).__name__}")
            continue
        finally:
            time.sleep(pause)
        if len(theirs) != 1:
            missing.append(f"{row.date.date()} {row.cusip}: {len(theirs)} matches")
            continue
        for td_field, col in TD_FIELDS.items():
            a, b = getattr(row, col), _num(theirs[0].get(td_field))
            if pd.isna(a) or b is None:
                continue
            compared += 1
            tol = AMOUNT_TOL if col in ta.ANNOUNCED or "accepted" in col else 1e-6
            if abs(a - b) > tol:
                mismatches.append(
                    {
                        "date": str(row.date.date()),
                        "cusip": row.cusip,
                        "field": col,
                        "ours": a,
                        "td": b,
                    }
                )
    return {
        "sampled": len(sample),
        "values_compared": compared,
        "not_found": missing,
        "mismatches": mismatches,
    }


def golden(clean: pd.DataFrame) -> list[dict[str, Any]]:
    out = []
    keyed = clean.set_index(["date", "cusip"])
    for day, cusip, tenor, values in GOLDEN:
        key = (pd.Timestamp(day), cusip)
        row = keyed.loc[key] if key in keyed.index else None
        got = (
            {} if row is None else {c: row[c] for c in values} | {"tenor": row["tenor"]}
        )
        ok = row is not None and got["tenor"] == tenor
        for col, want in values.items():
            ok = ok and pd.notna(got[col]) and abs(float(got[col]) - want) < 1e-6
        out.append(
            {"date": day, "cusip": cusip, "want": {"tenor": tenor, **values}}
            | {"got": {k: (None if pd.isna(v) else v) for k, v in got.items()}}
            | {"pass": bool(ok)}
        )
    return out


def _sample(frame: pd.DataFrame, k: int = 10) -> dict[str, Any]:
    keys = [f"{d.date()} {c}" for d, c in zip(frame["date"], frame["cusip"])]
    return {"rows": len(frame), "sample": keys[:k]}


def verify(
    settings: Optional[QuantDataSettings] = None,
    today: Optional[str] = None,
    *,
    offline: bool = False,
    fetch: TdFetcher = td_search,
) -> dict[str, Any]:
    settings = settings or QuantDataSettings.from_env()
    today = today or date.today().isoformat()
    lake = DataLakeConfig(root=settings.data_lake_root)
    raw_root = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=AUCTIONS_ID)
    root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=AUCTIONS_ID)
    manifest = json.loads((root / "_ingest_manifest.json").read_text())
    fail: dict[str, Any] = {}
    warn: dict[str, Any] = {}
    if manifest.get("status") != "success":
        fail["L0_manifest"] = manifest.get("error") or manifest.get("status")

    clean = read_clean(root)
    snap = raw_root / manifest["request"]["snapshot"]
    records = json.loads(gzip.decompress(snap.read_bytes()))
    blob = json.dumps(records, sort_keys=True, separators=(",", ":")).encode()
    if hashlib.sha256(blob).hexdigest() != manifest["request"]["sha256"]:
        fail["L0_sha256"] = True
    if not len(clean) == len(records) == manifest["outputs"]["rows"]:
        fail["L0_rows"] = {
            "clean": len(clean),
            "snapshot": len(records),
            "manifest": manifest["outputs"]["rows"],
        }

    row_fail, stats = check_rows(clean)
    fail.update(row_fail)
    if stats["known_source_errors"]:
        warn["L1_known_source_errors"] = stats["known_source_errors"]
    schedule = check_schedule(clean, pd.Timestamp(today).year)
    if schedule:
        warn["L2_schedule"] = schedule

    if offline:
        l5: dict[str, Any] = {"skipped": "offline"}
        warn["L5_second_source"] = "skipped (offline)"
    else:
        l5 = second_source(clean, fetch=fetch)
        if l5["mismatches"]:
            fail["L5_second_source"] = l5["mismatches"]
        if len(l5["not_found"]) > 0.1 * l5["sampled"]:
            warn["L5_not_found"] = l5["not_found"]

    gold = golden(clean)
    if not all(g["pass"] for g in gold):
        fail["L6_golden"] = [g for g in gold if not g["pass"]]

    anomalies = manifest.get("anomalies", {})
    if anomalies.get("revised_auctions") or anomalies.get("deleted_auctions"):
        warn["L7_revisions"] = anomalies | {
            "sample": manifest["outputs"].get("revision_sample", [])
        }

    return {
        "dataset": AUCTIONS_ID.slug(),
        "run_date": today,
        "status": "FAIL" if fail else "WARN" if warn else "PASS",
        "fail": fail,
        "warn": warn,
        "stats": stats,
        "L5_second_source": l5,
        "golden": gold,
        "previous_snapshot": manifest["request"].get("previous_snapshot", ""),
        "code": manifest.get("code"),
    }


def write_report(report: dict, out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, indent=2, default=str) + "\n")
    g, s, l5 = report["golden"], report["stats"], report["L5_second_source"]
    lines = [
        f"# US Treasury auctions verification — {report['run_date']}",
        "",
        f"**Status: {report['status']}** — {s['rows']:,} auctions, {s['first']} to "
        f"{s['last']}; bidder breakdown and SOMA from {s['breakdown_from']}",
        "",
        f"- FAIL: `{json.dumps(report['fail'], default=str)}`",
        f"- WARN: `{json.dumps(report['warn'], default=str)}`",
        f"- Golden (results press releases): {sum(x['pass'] for x in g)}/{len(g)} pass",
    ]
    if "skipped" in l5:
        lines.append("- Second source (TreasuryDirect): skipped")
    else:
        lines.append(
            f"- Second source (TreasuryDirect): {l5['sampled']} auctions sampled, "
            f"{l5['values_compared']} values compared, {len(l5['mismatches'])} "
            f"mismatches, {len(l5['not_found'])} not found"
        )
    lines += ["", "| Tenor | Auctions |", "|---|---|"]
    lines += [f"| {t} | {n:,} |" for t, n in s["tenors"].items()]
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
        REPO / "data/verification/official/auctions/us_treasury" / report["run_date"],
    )
    g = report["golden"]
    record_safely(
        "verify",
        AUCTIONS_ID.slug(),
        f"auctions {report['stats']['rows']:,}; golden "
        f"{sum(x['pass'] for x in g)}/{len(g)}",
        status=report["status"],
        ref=str(path.relative_to(REPO)),
    )
    print("STATUS", report["status"], "->", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
