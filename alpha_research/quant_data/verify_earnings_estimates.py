"""Verify one day's consensus snapshot (DATA-5) and write the validation report.

Thresholds were set after the P0 source test and before the first stored snapshot (2026-12-19).

Checks
  L0  the runs' raw answers still have their recorded sha256, and parsing them again gives the stored rows
  L1  schema; unique (as_of, ticker, period, field); one as_of, and every answer fetched on that UTC day
  L2  companies with rows against the day's list (a gap is WARN, under 80% of the list FAIL); rows per company;
      share of empty values (PASS up to 2%, WARN up to 10%); a usable headline number for every period: revenue and
      EPS on Yahoo's default basis, with at least one analyst (WARN)
  L3  counts are whole and between 0 and 200; revenue positive; |EPS| below 10,000; every amount has a currency;
      low <= average <= high; the estimate equals the "current" value of the EPS trend (WARN)
  L4  period ends are in order and a quarter or a year apart; a "current" quarter that ended more than 60 days ago
      has not been rolled by Yahoo (WARN)
  L5  against the previous stored day, by period end: no change of currency or default basis, no average moved by
      more than 25% (WARN); SKIP on the first day
  L7  the scheduled job's ledger events wait in a spool file until someone folds them into the ledger: WARN when one
      has waited more than 7 days, FAIL when the spool cannot be read

The report names companies and counts, and holds no table of Yahoo's values (the repository is public).

Output: data/verification/yfinance/estimates/earnings_watch/1d/<day>/report.{json,md}, or with ``--to-lake`` (the
        scheduled job, whose checkout must stay clean) _reports/<day>/ beside the stored rows
Usage:  python -m alpha_research.quant_data.verify_earnings_estimates [--day YYYY-MM-DD] [--to-lake]
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from alpha_research.quant_data import tracker
from alpha_research.quant_data.connectors import yahoo_estimates as ye
from alpha_research.quant_data.pipelines import ingest_earnings_estimates as ingest
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.verify_kit import (
    FAIL,
    PASS,
    SKIP,
    WARN,
    Checks,
    band,
    finish,
)

MIN_COVERAGE = 0.80
MAX_COUNT = 200
MAX_EPS = 1e4
STALE_DAYS = 60
SPOOL_DAYS = 7
JUMP = 0.25
COUNTS = tuple(f for f in ye.UNITLESS if not f.endswith("_growth"))
AVERAGES = ("revenue_avg", "eps_gaap_avg", "eps_norm_avg")


def _wide(rows: pd.DataFrame) -> pd.DataFrame:
    """One row per (ticker, period), one column per field."""
    unique = rows.drop_duplicates(ye.KEY)
    return unique.pivot(index=["ticker", "period"], columns="field", values="value")


def _names(index: pd.Index) -> list[str]:
    return [" ".join(map(str, i)) for i in index][:20]


def check_lineage(
    checks: Checks, rows: pd.DataFrame, raw_root: Path, manifests: list[dict[str, Any]]
) -> None:
    files = [f for m in manifests for f in m["files"]]
    changed, again = [], []
    unparsed = {
        t
        for m in manifests
        for t, reason in m["outputs"].get("failed", {}).items()
        if reason.startswith("not parsed")
    }
    for f in files:
        path = raw_root / f["raw"]
        blob = gzip.decompress(path.read_bytes()) if path.exists() else b""
        if hashlib.sha256(blob).hexdigest() != f["sha256"]:
            changed.append(f["raw"])
            continue
        day = pd.Timestamp(path.parent.name.split("=", 1)[1])
        for ticker, answer in json.loads(blob).items():
            if ticker not in unparsed:
                at = pd.Timestamp(answer["fetched_at"])
                again.append(
                    ye.parse(ticker, answer["modules"], as_of=day, fetched_at=at)
                )
    checks.add(
        "L0",
        "raw_sha256",
        FAIL if changed or not files else PASS,
        {"files": len(files), "changed_or_missing": changed},
    )
    same = False
    if again:
        order = ["ticker", "period", "field"]
        a = pd.concat(again, ignore_index=True).sort_values(order, ignore_index=True)
        b = rows.sort_values(order, ignore_index=True)
        # through text, so that null kinds and time units of the two readers compare equal
        same = (
            a.astype(str)
            .replace({"None": "nan", "NaT": "nan"})
            .equals(b.astype(str).replace({"None": "nan", "NaT": "nan"}))
        )
    checks.add("L0", "rows_from_raw", PASS if same else FAIL, {"rows": len(rows)})


def check_structure(checks: Checks, rows: pd.DataFrame, day: str) -> None:
    ok = list(rows.columns) == list(ye.COLUMNS) and set(rows["field"]) == set(ye.FIELDS)
    checks.add("L1", "schema", PASS if ok else FAIL, {"columns": len(rows.columns)})
    dup = int(rows.duplicated(ye.KEY).sum())
    checks.add("L1", "unique_keys", FAIL if dup else PASS, {"duplicates": dup})
    other_day = int((rows["as_of"] != pd.Timestamp(day)).sum())
    fetched = pd.to_datetime(rows["fetched_at"], utc=True).dt.strftime("%Y-%m-%d")
    late = int((fetched != day).sum())
    checks.add(
        "L1",
        "as_of",
        FAIL if other_day or late else PASS,
        {"rows_other_day": other_day, "rows_fetched_other_day": late},
    )


def check_coverage(checks: Checks, rows: pd.DataFrame, universe: list[str]) -> None:
    per = rows.groupby("ticker").size()
    missing = sorted(set(universe) - set(per.index))
    share = 1 - len(missing) / len(universe)
    status = PASS if not missing else WARN if share >= MIN_COVERAGE else FAIL
    checks.add(
        "L2",
        "companies",
        status,
        {"have": len(per), "expected": len(universe), "missing": missing},
    )
    odd = per[per != ye.ROWS_PER_TICKER].to_dict()
    checks.add(
        "L2",
        "rows_per_company",
        FAIL if odd else PASS,
        {"each": ye.ROWS_PER_TICKER, "odd": odd},
    )
    empty = rows[rows["value"].isna()]
    share = round(len(empty) / len(rows), 4)
    checks.add(
        "L2",
        "empty_values",
        band(share, pass_at=0.02, warn_at=0.10, higher_is_better=False),
        {"share": share, "by_company": empty.groupby("ticker").size().to_dict()},
    )
    wide = _wide(rows)
    basis = rows.drop_duplicates("ticker").set_index("ticker")["default_basis"]
    bad = []
    for (ticker, period), r in wide.iterrows():
        eps = f"eps_{basis[ticker]}"
        for name in ("revenue", eps):
            if pd.isna(r[f"{name}_avg"]) or not r[f"{name}_analysts"] >= 1:
                bad.append(f"{ticker} {period} {name}")
    checks.add("L2", "headline_usable", WARN if bad else PASS, {"not_usable": bad[:20]})


def check_values(checks: Checks, rows: pd.DataFrame) -> None:
    have = rows[rows["value"].notna()]
    counts = have[have["field"].isin(COUNTS)]
    bad = counts[~counts["value"].between(0, MAX_COUNT) | (counts["value"] % 1 != 0)]
    checks.add("L3", "counts", FAIL if len(bad) else PASS, {"bad": len(bad)})

    money = have[~have["field"].isin(ye.UNITLESS)]
    revenue = money["field"].str.startswith("revenue_")
    bad_rev = money[revenue & ~(money["value"] > 0)]
    bad_eps = money[~revenue & (money["value"].abs() >= MAX_EPS)]
    checks.add(
        "L3",
        "ranges",
        FAIL if len(bad_rev) or len(bad_eps) else PASS,
        {
            "revenue_not_positive": sorted(set(bad_rev["ticker"])),
            "eps_too_large": sorted(set(bad_eps["ticker"])),
        },
    )
    none = money[money["currency"].isna()]
    checks.add(
        "L3",
        "currency",
        FAIL if len(none) else PASS,
        {
            "without": sorted(set(none["ticker"])),
            "not_usd": sorted(set(money.loc[money["currency"] != "USD", "ticker"])),
        },
    )

    wide = _wide(rows)
    disorder, differs = [], []
    for p in ("revenue", "eps_gaap", "eps_norm"):
        low, avg, high = (wide[f"{p}_{x}"] for x in ("low", "avg", "high"))
        tol = 1e-4 * avg.abs()
        off = (low > avg + tol) | (avg > high + tol)
        disorder += [f"{n} {p}" for n in _names(wide.index[off])]
        if p != "revenue":
            off = (avg - wide[f"{p}_trend_current"]).abs() > tol
            differs += [f"{n} {p}" for n in _names(wide.index[off])]
    checks.add("L3", "low_avg_high", WARN if disorder else PASS, {"outside": disorder})
    checks.add("L3", "avg_is_trend", WARN if differs else PASS, {"differ": differs})


def check_periods(checks: Checks, rows: pd.DataFrame, day: str) -> None:
    ends = rows.drop_duplicates(["ticker", "period"]).pivot(
        index="ticker", columns="period", values="period_end"
    )
    ends = ends.apply(pd.to_datetime)
    quarter = (ends["+1q"] - ends["0q"]).dt.days
    year = (ends["+1y"] - ends["0y"]).dt.days
    bad = ends.index[~(quarter.between(80, 100) & year.between(355, 375))]
    checks.add("L4", "period_ends", FAIL if len(bad) else PASS, {"odd": list(bad)})
    age = (pd.Timestamp(day) - ends["0q"]).dt.days
    stale = age[age > STALE_DAYS].to_dict()
    ended = sorted(age[age > 0].index)
    checks.add(
        "L4",
        "current_quarter",
        WARN if stale else PASS,
        {"ended_not_rolled": ended, f"over_{STALE_DAYS}_days": stale},
    )


def check_previous(
    checks: Checks, rows: pd.DataFrame, before: pd.DataFrame, prev_day: str
) -> None:
    key = ["ticker", "period_end", "field"]
    cols = key + ["value", "currency", "default_basis"]
    parts = []
    for labels in (["0q", "+1q"], ["0y", "+1y"]):
        # apart, because a quarter and a year can end on the same day
        new, old = (f.loc[f["period"].isin(labels), cols] for f in (rows, before))
        parts.append(new.merge(old, on=key, suffixes=("", "_old")))
    both = pd.concat(parts, ignore_index=True)
    basis = both[both["default_basis"] != both["default_basis_old"]]
    money = both[both["value"].notna() & both["value_old"].notna()]
    money = money[~money["field"].isin(ye.UNITLESS)]
    currency = money[money["currency"] != money["currency_old"]]
    avg = money[money["field"].isin(AVERAGES) & (money["value_old"] != 0)]
    move = (avg["value"] / avg["value_old"] - 1).abs()
    jumps = avg[move > JUMP]
    detail = {
        "previous_day": prev_day,
        "rows_compared": len(both),
        "basis_changed": sorted(set(basis["ticker"])),
        "currency_changed": sorted(set(currency["ticker"])),
        "moved_over_25pct": sorted(set(jumps["ticker"] + " " + jumps["field"])),
    }
    flagged = len(basis) or len(currency) or len(jumps) or both.empty
    checks.add("L5", "against_previous", WARN if flagged else PASS, detail)


def check_spool(checks: Checks, lake_root: Path, now: pd.Timestamp) -> None:
    try:
        waiting = tracker.unfolded(tracker.spool_files(lake_root))
    except ValueError as e:
        # the file name only: the report may be committed, so no local path
        checks.add("L7", "ledger_spool", FAIL, str(e).rsplit("/", 1)[-1])
        return
    oldest = pd.Timestamp(waiting[0]["ts"]) if waiting else None
    late = oldest is not None and now - oldest > pd.Timedelta(days=SPOOL_DAYS)
    checks.add(
        "L7",
        "ledger_spool",
        WARN if late else PASS,
        {
            "not_folded": len(waiting),
            "oldest": str(oldest.date()) if waiting else None,
        },
    )


def verify(
    day: Optional[str] = None,
    settings: Optional[QuantDataSettings] = None,
    now: Optional[pd.Timestamp] = None,
) -> Checks:
    settings = settings or QuantDataSettings.from_env()
    raw_root, clean_root = ingest.roots(settings)
    days = ingest.snapshot_days(clean_root)
    if day is None:
        if not days:
            raise SystemExit("no snapshot stored yet")
        day = days[-1]
    checks = Checks(ingest.ESTIMATES_ID.slug(), day)
    check_spool(checks, Path(settings.data_lake_root), now or ingest.utc_now())
    rows = ingest.read_day(clean_root, day)
    if rows.empty:
        checks.add("L2", "companies", FAIL, f"no rows stored for {day}")
        return checks
    manifests = [
        json.loads(p.read_text())
        for p in sorted((clean_root / "_manifests").glob(f"{day}T*.json"))
    ]
    universe = sorted({t for m in manifests for t in m["request"]["universe"]})
    check_lineage(checks, rows, raw_root, manifests)
    check_structure(checks, rows, day)
    check_coverage(checks, rows, universe or sorted(set(rows["ticker"])))
    check_values(checks, rows)
    check_periods(checks, rows, day)
    earlier = [d for d in days if d < day]
    if earlier:
        before = ingest.read_day(clean_root, earlier[-1])
        check_previous(checks, rows, before, earlier[-1])
    else:
        checks.add("L5", "against_previous", SKIP, "first stored day")
    return checks


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--day", help="stored day, YYYY-MM-DD (default: the latest)")
    p.add_argument(
        "--to-lake", action="store_true", help="write the report beside the stored rows"
    )
    args = p.parse_args()
    checks = verify(args.day)
    out = None
    if args.to_lake:
        out = (
            ingest.roots(QuantDataSettings.from_env())[1] / "_reports" / checks.run_date
        )
    return finish(checks, out=out)


if __name__ == "__main__":
    sys.exit(main())
