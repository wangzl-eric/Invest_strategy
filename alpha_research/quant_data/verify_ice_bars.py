"""Verify the ICE daily-bar clean layer (DATA-4, goal G77) and write the report.

Checks (fixed 2026-12-08 after the first ingest; the volume-rank pull of the same day added L1's agreement
check and read L2 over every rank pulled; none reads a return for research):
  L0  ingest manifest status success; every raw file of every pull manifest present with its sha256 and size;
      clean rows on disk = manifest rows; read records = clean rows + dropped rows                     FAIL
  L1  unique (date, root, roll, rank); no empty key; every price present is > 0; volume >= 0; the same
      contract and date identical in every row it appears in (pull_disagreement)                       FAIL
  L2  carry coverage: per root, the share of its trading days with two distinct traded-cycle contracts
      holding a close, over every rank pulled (c.0-c.2, plus v.0-v.1 for nine roots); under 0.90        WARN
  L3  calendar ranks in expiration order, no bar after its contract's expiration, no unmapped instrument FAIL
  L4  anomaly kinds: zero_price_field, price_scale (vendor errors, nulled) WARN; price_jump listed (information)
  L5  vendor condition: dates the vendor marks degraded                                                 WARN
  L6  independent cross-check (Yahoo Finance front-month series, free, settles): SB, KC, CC, CT only; the
      other roots have no free source. Median |log(ours / Yahoo)| over 1% or daily-change correlation under 0.9
      WARN. Our close is the last exchange trade of the UTC day, Yahoo's a settle, and the two roll on
      different days, so a small gap is expected.

Output: data/verification/databento/futures_bars/ice/<run date>/report.{json,md}
Usage:  python -m alpha_research.quant_data.verify_ice_bars [--no-yahoo]
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd

from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.pipelines import ingest_ice_bars as ice
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetLayer

REPO = Path(__file__).resolve().parents[2]
CARRY_LINE = 0.90
YAHOO = {"SB": "SB=F", "KC": "KC=F", "CC": "CC=F", "CT": "CT=F"}
XCHECK_MAX_GAP = 0.01
XCHECK_MIN_CORR = 0.9


def front_traded(clean: pd.DataFrame, root: str) -> pd.DataFrame:
    """Per date, the nearest traded-cycle contract with a close (what a front-month series follows)."""
    g = clean[(clean["root"] == root) & clean["traded_cycle"] & clean["close"].notna()]
    g = g.sort_values(["date", "expiration"]).drop_duplicates("date", keep="first")
    return g.set_index("date")[["close", "instrument_id", "raw_symbol"]]


def cross_check(clean: pd.DataFrame, fetch=None) -> Dict[str, Any]:
    """Our front traded-cycle close against Yahoo's front-month series (independent, free)."""
    if fetch is None:
        import yfinance as yf

        def fetch(ticker: str) -> pd.Series:
            df = yf.download(
                ticker,
                start="2018-12-20",
                end="2026-12-07",
                progress=False,
                auto_adjust=False,
            )
            s = df["Close"]
            s = s.iloc[:, 0] if isinstance(s, pd.DataFrame) else s
            s.index = pd.to_datetime(s.index).tz_localize(None)
            return s.dropna()

    out = {}
    for root, ticker in YAHOO.items():
        ours = front_traded(clean, root)
        try:
            y = fetch(ticker)
        except Exception as e:  # noqa: BLE001 — reported, not raised
            out[root] = {"ticker": ticker, "error": f"{type(e).__name__}: {e}"}
            continue
        j = ours.join(y.rename("yahoo"), how="inner").dropna()
        j = j[j["yahoo"] > 0]
        gap = np.log(j["close"] / j["yahoo"]).abs()
        same = j["instrument_id"].eq(j["instrument_id"].shift())
        d_ours = np.log(j["close"]).diff()[same]
        d_y = np.log(j["yahoo"]).diff()[same]
        corr = float(d_ours.corr(d_y)) if len(d_ours) > 30 else np.nan
        out[root] = {
            "ticker": ticker,
            "days": int(len(j)),
            "median_abs_log_gap": round(float(gap.median()), 5),
            "share_within_1pct": round(float((gap <= 0.01).mean()), 4),
            "share_within_3pct": round(float((gap <= 0.03).mean()), 4),
            "daily_change_corr_same_contract": round(corr, 4)
            if np.isfinite(corr)
            else None,
            "days_same_contract": int(same.sum()),
        }
    return out


def verify(
    settings: Optional[QuantDataSettings] = None, yahoo: bool = True, fetch=None
) -> Dict[str, Any]:
    settings = settings or QuantDataSettings.from_env()
    lake = DataLakeConfig(settings.data_lake_root)
    raw = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=ice.ICE_ID)
    out = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=ice.ICE_ID)
    man = json.loads((out / "_ingest_manifest.json").read_text())
    fail, warn, info = [], [], []

    # L0
    if man["status"] != "success":
        fail.append(
            f"L0 ingest manifest status {man['status']}: {man.get('error', '')}"
        )
    files = [
        f
        for name in man["request"]["pull_manifests"]
        for f in ice.check_raw_files(raw, json.loads((raw / name).read_text()))
    ]
    bad = [f["file"] for f in files if not f["ok"]]
    if bad:
        fail.append(f"L0 raw files failing presence/sha256/size: {bad}")
    clean = ice.load_ice_bars(settings)
    an = pd.read_parquet(out / "_anomalies.parquet")
    if len(clean) != man["outputs"]["rows"]:
        fail.append(
            f"L0 clean rows on disk {len(clean)} != manifest {man['outputs']['rows']}"
        )
    dropped = int(an["kind"].isin(ice.DROPPED).sum())
    read = man["record_counts"]["ohlcv-1d"]["records"]
    if len(clean) + dropped != read:
        fail.append(f"L0 records read {read} != clean {len(clean)} + dropped {dropped}")

    # L1
    keys = clean.duplicated(["date", "root", "roll", "rank"]).sum()
    empty = (
        clean[["date", "root", "roll", "rank", "instrument_id"]]
        .isna()
        .any(axis=1)
        .sum()
    )
    disagree = int((an["kind"] == "pull_disagreement").sum())
    nonpos = int((clean[ice.PRICES] <= 0).sum().sum())
    negvol = int((clean["volume"] < 0).sum())
    for n, what in (
        (keys, "duplicate keys"),
        (empty, "empty keys"),
        (nonpos, "prices <= 0"),
        (negvol, "volume < 0"),
        (disagree, "rows where the same contract and date differ between pulls"),
    ):
        if n:
            fail.append(f"L1 {n} {what}")

    # L2
    cov = ice.coverage(clean)
    short = {
        r: c["carry_ready_share"]
        for r, c in cov.items()
        if c["carry_ready_share"] < CARRY_LINE
    }
    if short:
        warn.append(
            "L2 carry coverage under 0.90 (two distinct traded-cycle contracts with a close, every rank pulled): "
            + ", ".join(
                f"{r} {v:.2f} ({'+'.join(cov[r]['rolls'])})"
                for r, v in sorted(short.items(), key=lambda kv: kv[1])
            )
            + ". The rest of the days hold one traded contract with a close in every rank pulled"
        )
    po = man["outputs"].get("pull_overlap", {})
    info.append(
        f"L1 the two pulls share {po.get('bars', 0):,} bars (same contract, same date; "
        f"{po.get('rows_in_both_families', 0):,} rows); disagreeing rows {po.get('disagreeing_rows', 0)}"
    )

    # L3
    for kind in (
        "rank_order",
        "after_expiry",
        "unmapped_instrument",
        "ohlc_inconsistent",
    ):
        n = int((an["kind"] == kind).sum())
        if n:
            fail.append(f"L3 {n} {kind}")

    # L4
    by = (
        an.drop_duplicates(["kind", "instrument_id", "date"])
        .groupby(["kind", "root"])
        .size()
    )
    for kind in ("zero_price_field", "price_scale"):
        if kind in by.index.get_level_values(0):
            s = by[kind]
            warn.append(
                f"L4 {kind} {int(s.sum())} bars, prices nulled: "
                + ", ".join(f"{r} {int(v)}" for r, v in s.items())
            )
    jumps = an[an["kind"] == "price_jump"]
    info.append(
        f"L4 price_jump {len(jumps)} bars kept (information): "
        + "; ".join(
            f"{d.date()} {r} {f}.{k} {c}"
            for d, r, f, k, c in jumps[
                ["date", "root", "roll", "rank", "close"]
            ].itertuples(index=False)
        )
    )
    info.append(
        f"L4 dropped: off_market_trades {int((an['kind'] == 'off_market_trades').sum())} "
        f"(of which close <= 0: {man['outputs']['off_market_zero_close']}), weekend_bar "
        f"{int((an['kind'] == 'weekend_bar').sum())}"
    )

    # L5
    degraded = {}
    for job, c in man["condition"].items():
        degraded[job] = len(c["not_available"])
    venues: Dict[str, int] = {}
    for job, n in degraded.items():
        venues[job.split("-")[0]] = max(venues.get(job.split("-")[0], 0), n)
    if any(venues.values()):
        warn.append(
            "L5 vendor marks dates degraded (of 2,490 calendar dates): "
            + ", ".join(f"{v} {n}" for v, n in sorted(venues.items()))
            + "; bars on those dates are kept, none is missing a key"
        )

    # L6
    xc: Dict[str, Any] = {}
    if yahoo:
        xc = cross_check(clean, fetch)
        for r, s in xc.items():
            if "error" in s:
                warn.append(f"L6 {r}: Yahoo fetch failed ({s['error']})")
                continue
            if (
                s["median_abs_log_gap"] > XCHECK_MAX_GAP
                or (s["daily_change_corr_same_contract"] or 0) < XCHECK_MIN_CORR
            ):
                warn.append(
                    f"L6 {r} vs {s['ticker']}: median gap {s['median_abs_log_gap']:.4f}, daily-change correlation "
                    f"{s['daily_change_corr_same_contract']}"
                )
    else:
        warn.append("L6 cross-check not run (--no-yahoo)")
    warn.append(
        "L6 no free independent source for MFS, MME, Z, R, I, SO3, G, C: unchecked against a second source"
    )
    warn.append(
        "Use: the close is the last exchange trade of the UTC day, not a settlement; carry from two traded-cycle"
        " contracts on the same date only; not for returns against settle-based series"
    )

    status = "FAIL" if fail else ("WARN" if warn else "PASS")
    return {
        "dataset": ice.ICE_ID.slug(),
        "run_date": date.today().isoformat(),
        "status": status,
        "fail": fail,
        "warn": warn,
        "info": info,
        "manifest_started_at": man["started_at"],
        "files": len(files),
        "rows": int(len(clean)),
        "roots": sorted(clean["root"].unique().tolist()),
        "sessions": man["outputs"]["sessions"],
        "anomalies": man["anomalies"],
        "anomaly_bars": man["outputs"].get("anomaly_bars", {}),
        "rows_by_roll": man["outputs"].get("rows_by_roll", {}),
        "pull_overlap": man["outputs"].get("pull_overlap", {}),
        "coverage": cov,
        "traded_cycle": man["outputs"].get("traded_cycle", {}),
        "cross_check": xc,
        "degraded_dates": degraded,
    }


def write_report(report: Dict[str, Any], out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, indent=2, default=str) + "\n")
    lines = [
        f"# Verification — {report['dataset']} ({report['run_date']})",
        "",
        f"**Status: {report['status']}** · {report['files']} raw files · {report['rows']:,} clean rows · "
        f"{len(report['roots'])} roots · sessions {report['sessions'][0]} to {report['sessions'][1]} · ingest "
        f"{report['manifest_started_at']}",
        "",
        "## FAIL",
        *([f"- {x}" for x in report["fail"]] or ["- none"]),
        "",
        "## WARN",
        *([f"- {x}" for x in report["warn"]] or ["- none"]),
        "",
        "## Information",
        *([f"- {x}" for x in report["info"]] or ["- none"]),
        "",
        "## By root",
        "",
        "Rank columns: share of the root's trading days with a close at that rank (— = not pulled). Carry-ready:"
        " two distinct traded-cycle contracts with a close, from the calendar ranks only and from every rank.",
        "",
        "| root | days | c.0 | c.1 | c.2 | v.0 | v.1 | traded cycle | carry-ready, calendar only |"
        " carry-ready, every rank |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]

    def cell(c: Dict[str, Any], k: str) -> str:
        return f"{c[k]:.2f}" if k in c else "—"

    for r, c in report["coverage"].items():
        lines.append(
            f"| {r} | {c['days']} | "
            + " | ".join(cell(c, k) for k in ("c.0", "c.1", "c.2", "v.0", "v.1"))
            + f" | {''.join(report['traded_cycle'].get(r, []))} | "
            f"{c['carry_ready_share_calendar_only']:.2f} | {c['carry_ready_share']:.2f} |"
        )
    if report["cross_check"]:
        lines += [
            "",
            "## Cross-check against Yahoo Finance (front-month settles)",
            "",
            "| root | ticker | days | median abs log gap | within 1% | within 3% | daily-change corr (same contract) |",
            "|---|---|---|---|---|---|---|",
        ]
        for r, s in report["cross_check"].items():
            if "error" in s:
                lines.append(f"| {r} | {s['ticker']} | error: {s['error']} | | | | |")
            else:
                lines.append(
                    f"| {r} | {s['ticker']} | {s['days']} | {s['median_abs_log_gap']:.4f} | "
                    f"{s['share_within_1pct']:.2f} | {s['share_within_3pct']:.2f} | "
                    f"{s['daily_change_corr_same_contract']} |"
                )
    lines += [
        "",
        "## Anomaly kinds",
        "",
        "Rows count each rank a bar sits in; bars count each contract and date once.",
        "",
        "| kind | rows | bars |",
        "|---|---|---|",
    ]
    lines += [
        f"| {k} | {v:,} | {report['anomaly_bars'].get(k, 0):,} |"
        for k, v in report["anomalies"].items()
    ]
    (out / "report.md").write_text("\n".join(lines) + "\n")
    return out / "report.json"


def main(argv: Optional[list[str]] = None) -> int:
    from alpha_research.quant_data.tracker import record_safely

    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument(
        "--no-yahoo", action="store_true", help="skip the independent cross-check"
    )
    a = ap.parse_args(argv)
    report = verify(yahoo=not a.no_yahoo)
    path = write_report(
        report,
        REPO
        / "data"
        / "verification"
        / "databento"
        / "futures_bars"
        / "ice"
        / report["run_date"],
    )
    summary = (
        f"ICE bars {report['rows']:,} rows, {len(report['roots'])} roots; {len(report['fail'])} FAIL, "
        f"{len(report['warn'])} WARN"
    )
    record_safely(
        "verify",
        ice.ICE_ID.slug(),
        summary,
        status=report["status"],
        ref=str(path.relative_to(REPO)),
    )
    print(
        f"{report['status']}: {summary}\n" + "\n".join(report["fail"] + report["warn"])
    )
    return 1 if report["status"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
