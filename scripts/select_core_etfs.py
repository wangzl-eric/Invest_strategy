#!/usr/bin/env python3
"""Select the core ETF pool by the pre-committed rule (EXECUTION_PLAN v2, WP-1.1b).

    python scripts/select_core_etfs.py            # pull stats (yfinance), select, write
    python scripts/select_core_etfs.py --dry-run  # print the selection only

Rule: ``config/universe/core_rule.yaml`` (committed before any stats were pulled). Stats are an
*unverified* pull — first trade date and median daily dollar volume — because they only rank
liquidity; the selected ETFs then go through the verified ingest (WP-1.1a) and the SOP sign-off.
Output: ``config/universe/core_etfs.yaml``, read by ``core.universe.TradableRegistry`` (tradable =
local list ∩ core pool), so it lists the cash ETFs and benchmarks as well as the bucket picks.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import sys
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional

import yaml

ROOT = Path(__file__).resolve().parents[1]
RULE = ROOT / "config" / "universe" / "core_rule.yaml"
OUT = ROOT / "config" / "universe" / "core_etfs.yaml"
LOCAL_LIST = ROOT / "config" / "local" / "tradable_instruments.yaml"


@dataclasses.dataclass(frozen=True)
class Stats:
    ticker: str
    first_trade: Optional[dt.date]
    median_dollar_adv: Optional[float]


@dataclasses.dataclass
class BucketResult:
    bucket: str
    pick: Optional[str]
    candidates: List[
        Dict
    ]  # one row per candidate with its stats and why it was dropped


def history_years(first: Optional[dt.date], asof: dt.date) -> float:
    return (asof - first).days / 365.25 if first else 0.0


def select(
    rule: dict, stats: Dict[str, Stats], tradable: Iterable[str], asof: dt.date
) -> List[BucketResult]:
    """Apply the rule to every bucket. Pure: no I/O, no network."""
    listed = {t.upper() for t in tradable}
    min_years = float(rule["min_history_years"])
    min_adv = float(rule["min_dollar_adv"])
    out = []
    for bucket, candidates in rule["buckets"].items():
        rows, eligible = [], []
        for t in candidates:
            s = stats.get(t)
            row = {
                "ticker": t,
                "first_trade": str(s.first_trade) if s and s.first_trade else None,
                "median_dollar_adv_musd": (
                    round(s.median_dollar_adv / 1e6, 1)
                    if s and s.median_dollar_adv is not None
                    else None
                ),
            }
            if t.upper() not in listed:
                row["dropped"] = "not on the tradable list"
            elif s is None or s.first_trade is None or s.median_dollar_adv is None:
                row["dropped"] = "no stats"
            elif history_years(s.first_trade, asof) < min_years:
                row["dropped"] = f"history < {min_years:g}y"
            elif s.median_dollar_adv < min_adv:
                row["dropped"] = f"dollar ADV < {min_adv / 1e6:g}M"
            else:
                eligible.append(s)
            rows.append(row)
        eligible.sort(key=lambda s: (-s.median_dollar_adv, s.first_trade))
        out.append(BucketResult(bucket, eligible[0].ticker if eligible else None, rows))
    return out


def pull_stats(tickers: Iterable[str], window: int) -> Dict[str, Stats]:
    """First trade date and median dollar volume over the last ``window`` sessions (yfinance)."""
    import yfinance as yf

    out = {}
    for t in sorted(set(tickers)):
        hist = yf.Ticker(t).history(period="max", auto_adjust=False)
        if hist.empty:
            out[t] = Stats(t, None, None)
            continue
        dollar = (hist["Close"] * hist["Volume"]).tail(window)
        out[t] = Stats(t, hist.index[0].date(), float(dollar.median()))
    return out


def load_tradable(path: Path = LOCAL_LIST) -> List[str]:
    if not path.exists():
        raise SystemExit(
            f"{path} is missing — the core pool cannot be selected (fail closed)"
        )
    raw = yaml.safe_load(path.read_text()) or {}
    return [
        str(r["ticker"])
        for r in raw.get("instruments", [])
        if str(r.get("region", "")).upper() == "USA"
    ]


def render(
    rule: dict, results: List[BucketResult], asof: dt.date, rule_commit: str
) -> str:
    picks = [r for r in results if r.pick]
    etfs = [{"ticker": r.pick, "role": "core", "bucket": r.bucket} for r in picks]
    seen = {e["ticker"] for e in etfs}
    for t in rule["cash"]:
        etfs.append({"ticker": t, "role": "cash"})
        seen.add(t)
    for t in rule["benchmarks"]:
        if t not in seen:
            etfs.append({"ticker": t, "role": "benchmark"})
    doc = {
        "version": 1,
        "selected_on": str(asof),
        "rule": f"config/universe/core_rule.yaml @ {rule_commit}",
        "etfs": etfs,
        "benchmarks": list(rule["benchmarks"]),
        "signal_only": list(rule["signal_only"]),
        "empty_buckets": [r.bucket for r in results if not r.pick],
        "selection": {r.bucket: r.candidates for r in results},
    }
    header = (
        "# GENERATED by scripts/select_core_etfs.py — do not edit by hand (WP-1.1b).\n"
        "# Tradable = local list ∩ these `etfs` (core.universe.TradableRegistry). `selection` is the\n"
        "# audit trail: every candidate's unverified stats and why it lost.\n"
    )
    return header + yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=100)


def main(argv: Optional[List[str]] = None, puller: Callable = pull_stats) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--asof", help="selection date (default today)")
    ap.add_argument(
        "--rule-commit", default="HEAD", help="git revision the rule was committed at"
    )
    a = ap.parse_args(argv)

    rule = yaml.safe_load(RULE.read_text())
    asof = dt.date.fromisoformat(a.asof) if a.asof else dt.date.today()
    tradable = load_tradable()
    candidates = [t for c in rule["buckets"].values() for t in c]
    stats = puller(candidates, int(rule["adv_window"]))
    results = select(rule, stats, tradable, asof)

    for r in results:
        lost = ", ".join(
            f"{c['ticker']} ({c['dropped']})" for c in r.candidates if "dropped" in c
        )
        print(
            f"{r.bucket:18} → {r.pick or '— EMPTY —':6} {('dropped: ' + lost) if lost else ''}"
        )
    if not a.dry_run:
        OUT.write_text(render(rule, results, asof, a.rule_commit))
        print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
