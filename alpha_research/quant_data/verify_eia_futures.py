"""Verify the EIA NYMEX energy futures history (SOP L0-L7) and write the sign-off report.

Checks (thresholds fixed on 2026-11-15 in the strategy tracker, after a scratch sample
of nine of the sixteen source files and before any ingest)
  L0  manifest status success; every raw file's sha256 recomputed = manifest; clean
      rows = rows parsed from the raw files = manifest rows FAIL
  L1  schema; product, contract and series key as declared; unique (date, product,
      contract); no null date or price FAIL
  L2  a weekend date FAIL; a gap of more than five calendar days inside a series WARN,
      listed; latest date before the run date WARN (the source is frozen)
  L3  a non-positive price outside the exception list (crude contract 1, 2020-04-20)
      FAIL; a daily move above 25%, or a contract more than twice or less than half of
      contract 1 on the same session WARN, listed
  L4  every row's available_at = 18:00 New York time on its session date FAIL
  L5  second source, crude and natural gas only: the signed CME chain in the lake, EIA
      contract k against chain rank k-1, over the common window. Per product and
      contract: share of common sessions within tolerance (crude 0.011 dollars a
      barrel, natural gas 0.0051 dollars per MMBtu) below 97% FAIL, below 99.5% WARN;
      EIA dates that are not chain sessions above 1% FAIL, any WARN; chain sessions
      missing at EIA above 2% FAIL, any WARN. Heating oil and RBOB have no second
      source in the lake WARN; skipped (offline) WARN
  L6  known answers: crude contract 1 on 2020-04-16 / 17 / 20 / 21 = 19.87 / 18.27 /
      -37.63 / 10.01 (the SOP's own sample) and 145.29 on 2008-07-03 FAIL
  L7  a series whose download no longer parses to the stored original WARN

Known limitations (reported, not graded): the source is frozen at 2024-04-05; the
availability stamp is the settlement's (that evening), not the EIA file's, which
appeared days later; heating oil and RBOB are not checked against a second source;
"contract k" is EIA's own nearby numbering, checked against the chain only from 2010.

Output: data/verification/eia/futures_chain/nymex_energy_nearby/<run date>/report.{json,md}
Usage:  python -m alpha_research.quant_data.verify_eia_futures [--offline]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any, Callable, Optional

import pandas as pd

from alpha_research.quant_data.connectors import eia_futures as ef
from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.pipelines.ingest_eia_futures import (
    EIA_ID,
    original_path,
    read_clean,
)
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import (
    DatasetFrequency,
    DatasetId,
    DatasetLayer,
    MarketDataKind,
)

REPO = Path(__file__).resolve().parents[2]
CHAIN_ID = DatasetId(
    "databento", MarketDataKind.FUTURES_CHAIN, "cme", DatasetFrequency.DAY
)
#: product -> price tolerance against the chain (quoting units)
CHAIN_TOL = {"CL": 0.011, "NG": 0.0051}
MATCH_FAIL, MATCH_WARN = 0.97, 0.995
EXTRA_FAIL, MISSING_FAIL = 0.01, 0.02
GAP_DAYS = 5
MOVE_MAX = 0.25
RATIO_MAX = 2.0
#: (date, product, contract) allowed to be non-positive
NON_POSITIVE_OK = {("2020-04-20", "CL", 1)}
#: (date, product, contract, settle)
GOLDEN = [
    ("2020-04-16", "CL", 1, 19.87),
    ("2020-04-17", "CL", 1, 18.27),
    ("2020-04-20", "CL", 1, -37.63),
    ("2020-04-21", "CL", 1, 10.01),
    ("2008-07-03", "CL", 1, 145.29),
]
GOLDEN_TOL = 0.005
ChainReader = Callable[[str], pd.DataFrame]


def read_chain(
    product: str, settings: Optional[QuantDataSettings] = None
) -> pd.DataFrame:
    """(session_date, rank, settle) of the signed CME chain for one root."""
    settings = settings or QuantDataSettings.from_env()
    lake = DataLakeConfig(root=settings.data_lake_root)
    root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=CHAIN_ID)
    parts = sorted((root / f"root={product}").glob("*.parquet"))
    if not parts:
        raise FileNotFoundError(f"no chain files for root {product}")
    cols = ["session_date", "rank", "settle"]
    return pd.concat([pd.read_parquet(p, columns=cols) for p in parts])


def _keys(frame: pd.DataFrame, k: int = 10) -> dict[str, Any]:
    keys = [
        f"{pd.Timestamp(d).date()} {p}{c}"
        for d, p, c in zip(frame["date"], frame["product"], frame["contract"])
    ]
    return {"rows": len(frame), "sample": keys[:k]}


def check_rows(
    frame: pd.DataFrame, today: str
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """L1 schema and keys, L2 calendar, L3 ranges, L4 availability."""
    fail: dict[str, Any] = {}
    warn: dict[str, Any] = {}
    if list(frame.columns) != list(ef.COLUMNS):
        fail["L1_schema"] = sorted(set(frame.columns) ^ set(ef.COLUMNS))
        return fail, warn, {"rows": len(frame)}
    declared = {(s.product, s.contract, s.key, s.unit) for s in ef.all_series()}
    found = set(
        frame[["product", "contract", "series", "unit"]]
        .drop_duplicates()
        .itertuples(index=False, name=None)
    )
    if found != declared:
        fail["L1_series"] = sorted(str(x) for x in found ^ declared)
    for col in ("date", "settle"):
        if frame[col].isna().any():
            fail[f"L1_null_{col}"] = int(frame[col].isna().sum())
    dup = frame.duplicated(["date", "product", "contract"])
    if dup.any():
        fail["L1_duplicate_keys"] = _keys(frame[dup])

    weekend = frame["date"].dt.dayofweek >= 5
    if weekend.any():
        fail["L2_weekend"] = _keys(frame[weekend])
    ordered = frame.sort_values(["product", "contract", "date"], kind="stable")
    group = ordered.groupby(["product", "contract"], sort=False)
    gap = group["date"].diff().dt.days
    wide = ordered[gap > GAP_DAYS]
    if len(wide):
        by_series = (wide["product"] + wide["contract"].astype(str)).value_counts()
        warn["L2_gaps"] = _keys(wide) | {
            "by_series": by_series.sort_index().to_dict(),
            "longest_days": int(gap.max()),
        }
    last = frame["date"].max()
    if pd.notna(last) and last < pd.Timestamp(today):
        age = (pd.Timestamp(today) - last).days
        warn["L2_stale"] = f"latest session {last.date()} is {age} days before the run"

    key = list(
        zip(frame["date"].dt.strftime("%Y-%m-%d"), frame["product"], frame["contract"])
    )
    allowed = pd.Series([k in NON_POSITIVE_OK for k in key], index=frame.index)
    bad = (frame["settle"] <= 0) & ~allowed
    if bad.any():
        fail["L3_non_positive"] = _keys(frame[bad])
    prev = group["settle"].shift()
    move = (ordered["settle"] / prev - 1).abs().where(prev > 0)
    big = ordered[move > MOVE_MAX]
    if len(big):
        warn["L3_daily_move"] = _keys(big, k=20)
    front = frame[frame["contract"] == 1].drop_duplicates(["date", "product"])
    front = front.set_index(["date", "product"])["settle"]
    base = pd.Series(
        front.reindex(pd.MultiIndex.from_frame(frame[["date", "product"]])).to_numpy(),
        index=frame.index,
    )
    ratio = (frame["settle"] / base).where(base > 0)
    off = frame[(ratio > RATIO_MAX) | (ratio < 1 / RATIO_MAX)]
    if len(off):
        warn["L3_curve_ratio"] = _keys(off, k=20)

    if not frame["available_at"].eq(ef.available_instant(frame["date"])).all():
        fail["L4_available_at"] = int(
            (~frame["available_at"].eq(ef.available_instant(frame["date"]))).sum()
        )

    span = group["date"].agg(["min", "max", "size"])
    stats = {
        "rows": len(frame),
        "first": str(frame["date"].min().date()),
        "last": str(frame["date"].max().date()),
        "series": {
            f"{p}{c}": {
                "first": str(r["min"].date()),
                "last": str(r["max"].date()),
                "rows": int(r["size"]),
            }
            for (p, c), r in span.iterrows()
        },
        "non_positive": int((frame["settle"] <= 0).sum()),
    }
    return fail, warn, stats


def second_source(frame: pd.DataFrame, chain: dict[str, pd.DataFrame]) -> list[dict]:
    """L5: EIA contract k against chain rank k-1, per product and contract."""
    out = []
    for product, ref in chain.items():
        ref = ref.assign(session_date=pd.to_datetime(ref["session_date"]))
        for k in ef.CONTRACTS:
            ours = frame[(frame["product"] == product) & (frame["contract"] == k)]
            ours = ours.drop_duplicates("date").set_index("date")["settle"]
            ours = ours.sort_index()
            theirs = ref[ref["rank"] == k - 1].drop_duplicates("session_date")
            theirs = theirs.set_index("session_date")["settle"].dropna().sort_index()
            if ours.empty or theirs.empty:
                out.append({"product": product, "contract": k, "common": 0})
                continue
            lo = max(ours.index.min(), theirs.index.min())
            hi = min(ours.index.max(), theirs.index.max())
            ours, theirs = ours[lo:hi], theirs[lo:hi]
            common = ours.index.intersection(theirs.index)
            diff = (ours[common] - theirs[common]).abs()
            within = diff <= CHAIN_TOL[product]
            extra = ours.index.difference(theirs.index)
            missing = theirs.index.difference(ours.index)
            out.append(
                {
                    "product": product,
                    "contract": k,
                    "window": [str(lo.date()), str(hi.date())],
                    "common": len(common),
                    "match": round(float(within.mean()), 6) if len(common) else None,
                    "max_diff": round(float(diff.max()), 4) if len(common) else None,
                    "worst": [
                        {"date": str(d.date()), "eia": float(ours[d])}
                        | {"chain": float(theirs[d])}
                        for d in diff[~within].sort_values(ascending=False).index[:5]
                    ],
                    "eia_not_in_chain": len(extra),
                    "eia_not_in_chain_share": round(len(extra) / max(len(ours), 1), 6),
                    "eia_not_in_chain_sample": [str(d.date()) for d in extra[:10]],
                    "chain_not_in_eia": len(missing),
                    "chain_not_in_eia_share": round(
                        len(missing) / max(len(theirs), 1), 6
                    ),
                    "chain_not_in_eia_sample": [str(d.date()) for d in missing[:10]],
                }
            )
    return out


def grade_second_source(rows: list[dict]) -> tuple[dict[str, Any], dict[str, Any]]:
    fail: dict[str, Any] = {}
    warn: dict[str, Any] = {}
    for r in rows:
        name = f"{r['product']}{r['contract']}"
        if not r["common"]:
            fail.setdefault("L5_no_overlap", []).append(name)
            continue
        if r["match"] < MATCH_FAIL:
            fail.setdefault("L5_match", {})[name] = r["match"]
        elif r["match"] < MATCH_WARN:
            warn.setdefault("L5_match", {})[name] = r["match"]
        if r["eia_not_in_chain_share"] > EXTRA_FAIL:
            fail.setdefault("L5_eia_not_in_chain", {})[name] = r["eia_not_in_chain"]
        elif r["eia_not_in_chain"]:
            warn.setdefault("L5_eia_not_in_chain", {})[name] = r["eia_not_in_chain"]
        if r["chain_not_in_eia_share"] > MISSING_FAIL:
            fail.setdefault("L5_chain_not_in_eia", {})[name] = r["chain_not_in_eia"]
        elif r["chain_not_in_eia"]:
            warn.setdefault("L5_chain_not_in_eia", {})[name] = r["chain_not_in_eia"]
    return fail, warn


def golden(frame: pd.DataFrame, values: Optional[list] = None) -> list[dict[str, Any]]:
    out = []
    for day, product, k, want in GOLDEN if values is None else values:
        hit = frame[
            (frame["date"] == pd.Timestamp(day))
            & (frame["product"] == product)
            & (frame["contract"] == k)
        ]["settle"]
        got = float(hit.iloc[0]) if len(hit) == 1 else None
        ok = got is not None and abs(got - want) <= GOLDEN_TOL
        out.append(
            {"date": day, "series": f"{product}{k}", "want": want, "got": got}
            | {"pass": bool(ok)}
        )
    return out


def verify(
    settings: Optional[QuantDataSettings] = None,
    today: Optional[str] = None,
    *,
    offline: bool = False,
    chain_reader: Optional[ChainReader] = None,
    golden_values: Optional[list] = None,
) -> dict[str, Any]:
    settings = settings or QuantDataSettings.from_env()
    today = today or date.today().isoformat()
    lake = DataLakeConfig(root=settings.data_lake_root)
    raw_root = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=EIA_ID)
    root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=EIA_ID)
    manifest = json.loads((root / "_ingest_manifest.json").read_text())
    fail: dict[str, Any] = {}
    warn: dict[str, Any] = {}
    if manifest.get("status") != "success":
        fail["L0_manifest"] = manifest.get("error") or manifest.get("status")
        return _report(today, fail, warn, {}, [], [], manifest)

    frame = read_clean(root)
    series = {s.key: s for s in ef.all_series()}
    listed = {f["series"]: f for f in manifest["files"]}
    if set(listed) != set(series):
        fail["L0_series"] = sorted(set(listed) ^ set(series))
    bad_sha, raw_rows = [], 0
    for key in sorted(set(listed) & set(series)):
        path = original_path(raw_root, key)
        if not path.exists():
            bad_sha.append(key)
            continue
        blob = path.read_bytes()
        if hashlib.sha256(blob).hexdigest() != listed[key]["sha256"]:
            bad_sha.append(key)
            continue
        raw_rows += len(ef.parse_file(blob, series[key]))
    if bad_sha:
        fail["L0_sha256"] = bad_sha
    if not len(frame) == raw_rows == manifest["outputs"]["rows"]:
        fail["L0_rows"] = {
            "clean": len(frame),
            "raw": raw_rows,
            "manifest": manifest["outputs"]["rows"],
        }

    row_fail, row_warn, stats = check_rows(frame, today)
    fail.update(row_fail)
    warn.update(row_warn)
    if "L1_schema" in fail:
        return _report(today, fail, warn, stats, [], [], manifest)

    if offline:
        l5: list[dict] = []
        warn["L5_second_source"] = "skipped (offline)"
    else:
        reader = chain_reader or (lambda p: read_chain(p, settings))
        l5 = second_source(frame, {p: reader(p) for p in CHAIN_TOL})
        l5_fail, l5_warn = grade_second_source(l5)
        fail.update(l5_fail)
        warn.update(l5_warn)
    warn["L5_no_second_source"] = sorted(set(ef.PRODUCTS) - set(CHAIN_TOL))

    gold = golden(frame, golden_values)
    if not all(g["pass"] for g in gold):
        fail["L6_golden"] = [g for g in gold if not g["pass"]]

    if manifest.get("anomalies", {}).get("revised_series"):
        warn["L7_revised"] = manifest["outputs"].get("revised_series", [])
    return _report(today, fail, warn, stats, l5, gold, manifest)


def _report(today, fail, warn, stats, l5, gold, manifest) -> dict[str, Any]:
    return {
        "dataset": EIA_ID.slug(),
        "run_date": today,
        "status": "FAIL" if fail else "WARN" if warn else "PASS",
        "fail": fail,
        "warn": warn,
        "stats": stats,
        "L5_chain": l5,
        "golden": gold,
        "limitations": [
            "the source is frozen: EIA stopped publishing these series and every one "
            "ends on 2024-04-05 (history only, no live updates)",
            "available_at is the settlement's availability (18:00 New York time on the "
            "session date), not the EIA file's, which appeared days later",
            "heating oil and RBOB have no second source in the lake; crude and natural "
            "gas are checked against the CME chain only from 2010-06",
            "'contract k' is EIA's nearby numbering; its roll dates before 2010 are "
            "not independently checked",
        ],
        "code": manifest.get("code"),
    }


def write_report(report: dict, out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, indent=2, default=str) + "\n")
    s, g = report["stats"], report["golden"]
    lines = [
        f"# EIA NYMEX energy futures history verification — {report['run_date']}",
        "",
        f"**Status: {report['status']}** — {s.get('rows', 0):,} rows, "
        f"{s.get('first')} to {s.get('last')}, {len(s.get('series', {}))} series",
        "",
        f"- FAIL: `{json.dumps(report['fail'], default=str)}`",
        f"- WARN: `{json.dumps(report['warn'], default=str)}`",
        f"- Known answers: {sum(x['pass'] for x in g)}/{len(g)} pass",
        "",
        "Known limitations:",
    ]
    lines += [f"- {x}" for x in report["limitations"]]
    lines += ["", "| Series | First | Last | Rows |", "|---|---|---|---|"]
    lines += [
        f"| {name} | {v['first']} | {v['last']} | {v['rows']:,} |"
        for name, v in s.get("series", {}).items()
    ]
    if report["L5_chain"]:
        lines += [
            "",
            "Second source (CME chain in the lake, EIA contract k = chain rank k-1):",
            "",
            "| Series | Window | Common | Within tolerance | Largest gap "
            "| EIA not in chain | Chain not in EIA |",
            "|---|---|---|---|---|---|---|",
        ]
        for r in report["L5_chain"]:
            if not r["common"]:
                lines.append(
                    f"| {r['product']}{r['contract']} | — | 0 | — | — | — | — |"
                )
                continue
            lines.append(
                f"| {r['product']}{r['contract']} | {r['window'][0]} to "
                f"{r['window'][1]} | {r['common']:,} | {r['match']:.2%} | "
                f"{r['max_diff']} | {r['eia_not_in_chain']} | {r['chain_not_in_eia']} |"
            )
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
        REPO / "data/verification" / EIA_ID.slug() / report["run_date"],
    )
    g = report["golden"]
    record_safely(
        "verify",
        EIA_ID.slug(),
        f"rows {report['stats'].get('rows', 0):,} in "
        f"{len(report['stats'].get('series', {}))} series; known answers "
        f"{sum(x['pass'] for x in g)}/{len(g)}",
        status=report["status"],
        ref=str(path.relative_to(REPO)),
    )
    print("STATUS", report["status"], "->", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
