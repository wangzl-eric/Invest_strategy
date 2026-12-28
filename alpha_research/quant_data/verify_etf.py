"""Verify the yfinance ETF lake (SOP L0–L7) and write the sign-off report.

Checks (thresholds fixed before the first run, 2026-10-18)
  L0  manifest status success; snapshot sha256 recomputed = manifest; clean rows = manifest
  L1  bars schema; unique session per symbol; no NaN prices; naive session dates, UTC availability
  L2  vs the XNYS calendar: sessions off the calendar FAIL; calendar sessions missing inside
      [first, last] WARN; first session != Yahoo's first trade date FAIL; last session more
      than 5 XNYS sessions before the run WARN
  L3  prices > 0 and volume >= 0 FAIL; open/close outside [low, high] (rel 1e-6) WARN,
      FAIL above 1% of a symbol's rows; total return vs Yahoo Adj Close: |diff| > 1e-4 on a
      day without a distribution or split FAIL, > 5e-3 on an event day WARN;
      |daily total return| > 25% WARN; >= 5 identical closes in a row WARN
  L4  close_available_at = 16:00 ET of the session FAIL; PIT read keeps the session date
  L5  second source: run separately (needs IB Gateway / TWS) with --ibkr-crosscheck,
      see verify_etf_ibkr.py; this report keeps L5 as WARN (owner 2026-10-18)
  L6  golden values from the public record (closes as traded, split ratios) FAIL
  L7  vendor revisions / deleted sessions vs the previous snapshot WARN
  dividends (``etf_us``, added 2026-12-28, G313): gaps by the fund's own payment calendar
      (:mod:`dividend_calendar`): a gap, or a fund with too few payments to judge, that is not in
      docs/data/known/etf_us_dividend_gaps.csv FAIL; a listed gap WARN; a listed row whose place in the vendor's
      list changed WARN; a listed fund with too few payments says nothing

Output: data/verification/yfinance/bars/etf_us/<run date>/report.{json,md}
Usage:  python -m alpha_research.quant_data.verify_etf
        python -m alpha_research.quant_data.verify_etf --ibkr-crosscheck [--symbols ...] [--sample N]
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd

from alpha_research.quant_data import dividend_calendar
from alpha_research.quant_data.connectors import yfinance_etf as yfe
from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.pipelines.ingest_etf_bars import (
    BARS_ID,
    UNIVERSE,
    dataset_ids,
)
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetLayer

REPO = Path(__file__).resolve().parents[2]
OHLC_FAIL_SHARE = 0.01
TR_TOL_PLAIN, TR_TOL_EVENT = 1e-4, 5e-3
BIG_MOVE, STALE_RUN, STALE_SESSIONS = 0.25, 5, 5

#: (symbol, session, field, value) — public record, independent of this pipeline.
GOLDEN = [
    ("SPY", "2020-03-16", "close", 239.85),
    ("SPY", "2020-03-23", "close", 222.95),
    ("SLV", "2008-07-24", "split_ratio", 10.0),
    ("IWM", "2005-06-09", "split_ratio", 2.0),
    ("UNG", "2018-01-05", "split_ratio", 0.25),
    ("USO", "2020-04-29", "split_ratio", 0.125),
]


def _runs(values: np.ndarray) -> int:
    """Longest run of identical consecutive values."""
    if len(values) == 0:
        return 0
    change = np.flatnonzero(np.diff(values) != 0)
    edges = np.concatenate(([-1], change, [len(values) - 1]))
    return int(np.diff(edges).max())


def check_symbol(
    bars: pd.DataFrame,
    snap: pd.DataFrame,
    *,
    sessions: pd.DatetimeIndex,
    inception: Optional[str],
) -> dict[str, Any]:
    """Every per-symbol check; returns counts and up to 20 example dates each."""
    fails: dict[str, Any] = {}
    warns: dict[str, Any] = {}

    def note(bucket: dict, key: str, mask: pd.Series) -> None:
        if bool(mask.any()):
            bucket[key] = {
                "n": int(mask.sum()),
                "dates": [str(d.date()) for d in bars.loc[mask, "session_date"][:20]],
            }

    # L1
    if list(bars.columns) != list(yfe.BARS_COLUMNS):
        fails["schema"] = list(bars.columns)
    note(fails, "duplicate_session", bars["session_date"].duplicated())
    note(fails, "nan_price", bars[["open", "high", "low", "close"]].isna().any(axis=1))
    if (
        bars["session_date"].dt.tz is not None
        or str(bars["close_available_at"].dt.tz) != "UTC"
    ):
        fails["timezone"] = True

    # L2
    days = pd.DatetimeIndex(bars["session_date"])
    off = ~days.isin(sessions)
    note(fails, "off_calendar", pd.Series(off, index=bars.index))
    inside = sessions[(sessions >= days.min()) & (sessions <= days.max())]
    missing = inside.difference(days)
    if len(missing):
        warns["missing_sessions"] = {
            "n": len(missing),
            "dates": [str(d.date()) for d in missing[:20]],
        }
    if inception and str(days.min().date()) != inception:
        fails["start_not_inception"] = {
            "first": str(days.min().date()),
            "inception": inception,
        }
    if (sessions > days.max()).sum() > STALE_SESSIONS:
        warns["stale_end"] = str(days.max().date())

    # L3
    note(
        fails,
        "non_positive_price",
        (bars[["open", "high", "low", "close"]] <= 0).any(axis=1),
    )
    note(fails, "negative_volume", bars["volume"] < 0)
    lo = bars[["open", "close"]].min(axis=1) < bars["low"] * (1 - 1e-6)
    hi = bars[["open", "close"]].max(axis=1) > bars["high"] * (1 + 1e-6)
    bad = lo | hi
    note(fails if bad.mean() > OHLC_FAIL_SHARE else warns, "ohlc_outside_range", bad)
    event = (
        (snap["dividend"] != 0)
        | (snap["capital_gain"] != 0)
        | (snap["split_ratio"] != 1)
    )
    diff = (
        bars["ret_total"] - snap["adj_close"].ffill().pct_change(fill_method=None)
    ).abs()
    note(fails, "tr_vs_adj_close_plain", (diff > TR_TOL_PLAIN) & ~event)
    note(warns, "tr_vs_adj_close_event", (diff > TR_TOL_EVENT) & event)
    note(warns, "big_move", bars["ret_total"].abs() > BIG_MOVE)
    longest = _runs(bars["close"].to_numpy())
    if longest >= STALE_RUN:
        warns["stale_close_run"] = longest

    # L4
    expected = (
        pd.to_datetime(
            bars["session_date"].dt.strftime("%Y-%m-%d") + f" {yfe.CLOSE_TIME}"
        )
        .dt.tz_localize(yfe.ET)
        .dt.tz_convert("UTC")
    )
    note(fails, "availability", bars["close_available_at"] != expected)

    return {
        "rows": len(bars),
        "first": str(days.min().date()),
        "last": str(days.max().date()),
        "zero_volume_days": int((bars["volume"] == 0).sum()),
        "fail": fails,
        "warn": warns,
    }


def golden(
    bars: dict[str, pd.DataFrame],
    actions: dict[str, pd.DataFrame],
    values: Optional[list[tuple]] = None,
) -> list[dict]:
    out = []
    for sym, day, field, want in GOLDEN if values is None else values:
        frame = actions.get(sym) if field == "split_ratio" else bars.get(sym)
        key = "ex_date" if field == "split_ratio" else "session_date"
        got = None
        if frame is not None:
            row = frame.loc[frame[key] == pd.Timestamp(day), field]
            got = float(row.iloc[0]) if len(row) else None
        tol = 1e-9 if field == "split_ratio" else 0.006  # closes are quoted to the cent
        ok = got is not None and abs(got - want) <= tol
        out.append(
            {
                "symbol": sym,
                "session": day,
                "field": field,
                "want": want,
                "got": got,
                "pass": ok,
            }
        )
    return out


def check_dividends(
    per_symbol: dict[str, Any],
    actions: dict[str, pd.DataFrame],
    bars: dict[str, pd.DataFrame],
    listed: pd.DataFrame,
) -> dict[str, Any]:
    """Add each fund's dividend findings to ``per_symbol``; returns the counts and the funds too short to judge.

    ``known`` counts gaps only, not the listed funds that are too short; ``carried`` of them are on the list but not
    found today. ``not_checked`` are listed funds that are not among the funds at hand.
    """
    found, too_short = dividend_calendar.dataset_gaps(actions, bars)
    known, new, gone = dividend_calendar.compare(found, listed, actions)
    known = known[known["kind"] != "short"]
    carried = len(known) - (len(found) - int((new["kind"] != "short").sum()))
    for bucket, key, rows in (
        ("warn", "dividend_gap_known", known),
        ("fail", "dividend_gap_new", new),
        ("warn", "dividend_gap_gone", gone),
    ):
        for fund, group in rows.groupby("fund"):
            note: dict[str, Any] = {
                "n": len(group),
                "dates": ["" if pd.isna(d) else str(d.date()) for d in group["date"]],
                "kinds": list(group["kind"]),
            }
            if "pct" in group:  # a listed row that is gone has no size
                note["pct_of_price"] = [
                    None if pd.isna(x) else round(float(x), 2) for x in group["pct"]
                ]
            per_symbol[fund][bucket][key] = note
    return {
        "known": len(known),
        "carried": carried,
        "new": len(new),
        "gone": len(gone),
        "too_short": too_short,
        "not_checked": sorted(set(listed["fund"]) - set(actions)),
    }


def verify(
    settings: Optional[QuantDataSettings] = None,
    today: Optional[str] = None,
    *,
    universe: str = UNIVERSE,
    golden_values: Optional[list[tuple]] = None,
) -> dict:
    """L0-L7 for one yfinance universe; ``golden_values`` replaces ``GOLDEN`` (known values are per universe)."""
    bars_id, actions_id = dataset_ids(universe)
    import exchange_calendars as xcals

    settings = settings or QuantDataSettings.from_env()
    today = today or date.today().isoformat()
    lake = DataLakeConfig(root=settings.data_lake_root)
    raw_root = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=bars_id)
    bars_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=bars_id)
    actions_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=actions_id)
    manifest = json.loads((bars_root / "_ingest_manifest.json").read_text())

    cal = xcals.get_calendar("XNYS", start="1990-01-01")
    sessions = cal.sessions_in_range(cal.first_session, today).tz_localize(None)
    report: dict[str, Any] = {
        "dataset": bars_id.slug(),
        "run_date": today,
        "fail": {},
        "warn": {},
    }
    if manifest.get("status") != "success":
        report["fail"]["L0_manifest"] = manifest.get("error", manifest.get("status"))

    per_symbol: dict[str, Any] = {}
    all_bars: dict[str, pd.DataFrame] = {}
    all_actions: dict[str, pd.DataFrame] = {}
    for entry in manifest.get("files", []):
        sym = entry["symbol"]
        snap = pd.read_parquet(raw_root / entry["snapshot"])
        bars = pd.read_parquet(bars_root / f"symbol={sym}" / "part-000.parquet")
        all_bars[sym] = bars
        all_actions[sym] = pd.read_parquet(
            actions_root / f"symbol={sym}" / "part-000.parquet"
        )
        res = check_symbol(
            bars, snap, sessions=sessions, inception=entry.get("inception")
        )
        if yfe.snapshot_sha256(snap) != entry["sha256"]:
            res["fail"]["L0_sha256"] = True
        if len(bars) != entry["rows"]:
            res["fail"]["L0_rows"] = {"clean": len(bars), "manifest": entry["rows"]}
        if entry.get("revised_sessions") or entry.get("deleted_sessions"):
            res["warn"]["L7_revisions"] = {
                "revised": entry.get("revised_sessions"),
                "deleted": entry.get("deleted_sessions"),
                "sample": entry.get("revision_sample"),
            }
        per_symbol[sym] = res

    if universe in dividend_calendar.CHECKED_UNIVERSES:
        report["dividend_gaps"] = check_dividends(
            per_symbol,
            all_actions,
            all_bars,
            dividend_calendar.load_known(universe),
        )

    gold = golden(all_bars, all_actions, golden_values)
    if not all(g["pass"] for g in gold):
        report["fail"]["L6_golden"] = [g for g in gold if not g["pass"]]
    report["warn"][
        "L5_second_source"
    ] = "pending: IBKR cross-check runs separately (verify_etf --ibkr-crosscheck, L5.6)"
    report["golden"] = gold
    report["rows"] = sum(r["rows"] for r in per_symbol.values())
    report["per_symbol"] = per_symbol
    any_fail = report["fail"] or any(r["fail"] for r in per_symbol.values())
    any_warn = report["warn"] or any(r["warn"] for r in per_symbol.values())
    report["status"] = "FAIL" if any_fail else ("WARN" if any_warn else "PASS")
    report["manifest_started_at"] = manifest.get("started_at")
    report["code"] = manifest.get("code")
    return report


def _dividend_line(report: dict) -> list[str]:
    found = report.get("dividend_gaps")
    if found is None:
        return []
    short = found["too_short"]
    known, carried = found["known"], found["carried"]
    lines = [
        f"- Dividend gaps: {known} known ({known - carried} found today, {carried} only carried on from the list), "
        f"{found['new']} new, {found['gone']} listed but gone; "
        f"{len(short)} funds too short to judge: {', '.join(short) or '—'}"
    ]
    if found["not_checked"]:
        lines.append(
            f"- On the dividend list but not among the funds checked: {', '.join(found['not_checked'])}"
        )
    return lines


def write_report(report: dict, out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, indent=2, default=str) + "\n")
    lines = [
        f"# ETF bars verification (yfinance) — {report['run_date']}",
        "",
        f"**Status: {report['status']}** — {report['rows']:,} sessions, "
        f"{len(report['per_symbol'])} symbols",
        "",
        f"- Dataset-level FAIL: `{json.dumps(report['fail'], default=str)}`",
        f"- Dataset-level WARN: `{json.dumps(report['warn'], default=str)}`",
        f"- Golden: {sum(g['pass'] for g in report['golden'])}/{len(report['golden'])} pass",
        *_dividend_line(report),
        "",
        "| symbol | sessions | first | last | zero-vol days | FAIL | WARN |",
        "|---|---|---|---|---|---|---|",
    ]
    for sym, r in report["per_symbol"].items():
        fl = ", ".join(
            f"{k}({v['n']})" if isinstance(v, dict) and "n" in v else k
            for k, v in r["fail"].items()
        )
        wn = ", ".join(
            f"{k}({v['n']})" if isinstance(v, dict) and "n" in v else k
            for k, v in r["warn"].items()
        )
        lines.append(
            f"| {sym} | {r['rows']:,} | {r['first']} | {r['last']} | {r['zero_volume_days']} | {fl or '—'} | {wn or '—'} |"
        )
    (out / "report.md").write_text("\n".join(lines) + "\n")
    return out / "report.json"


def main(argv: Optional[list[str]] = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--ibkr-crosscheck",
        action="store_true",
        help="run L5.6 (yfinance vs IBKR history) instead of L0-L7; needs IB Gateway/TWS",
    )
    ap.add_argument(
        "--symbols", nargs="+", help="L5.6: symbols (default: all in the lake)"
    )
    ap.add_argument(
        "--sample", type=int, default=60, help="L5.6: older sessions per symbol"
    )
    ap.add_argument(
        "--recent-years", type=float, default=2.0, help="L5.6: compared in full"
    )
    ap.add_argument("--seed", type=int, default=20261118)
    ap.add_argument("--host", help="L5.6: default settings.ibkr.host")
    ap.add_argument("--port", type=int, help="L5.6: default settings.ibkr.port")
    ap.add_argument(
        "--client-id", type=int, help="L5.6: default the research client id"
    )
    ap.add_argument(
        "--min-interval", type=float, default=10.5, help="L5.6: s between requests"
    )
    args = ap.parse_args(argv)
    if args.ibkr_crosscheck:
        from alpha_research.quant_data import verify_etf_ibkr

        return verify_etf_ibkr.run(
            symbols=args.symbols,
            sample=args.sample,
            seed=args.seed,
            recent_years=args.recent_years,
            host=args.host,
            port=args.port,
            client_id=args.client_id,
            min_interval=args.min_interval,
        )

    from alpha_research.quant_data.tracker import record_safely

    report = verify()
    out = REPO / "data/verification/yfinance/bars/etf_us" / report["run_date"]
    path = write_report(report, out)
    n_fail = sum(bool(r["fail"]) for r in report["per_symbol"].values())
    record_safely(
        "verify",
        BARS_ID.slug(),
        f"sessions {report['rows']:,}, {len(report['per_symbol'])} symbols; "
        f"symbols with FAIL {n_fail}; golden "
        f"{sum(g['pass'] for g in report['golden'])}/{len(report['golden'])}; "
        "IBKR cross-check (L5.6) runs separately",
        status=report["status"],
        ref=str(path),
    )
    print("STATUS", report["status"], "->", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
