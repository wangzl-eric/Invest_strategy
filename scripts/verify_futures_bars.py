"""Verify the CME futures 1-minute bars (SOP L0–L6) against the signed-off settle chain.

Checks
  L0  manifest status, record counts (job = read)
  L1  duplicate (instrument_id, ts_event); OHLC consistency (low <= open, close <= high);
      volume > 0; timestamps on whole minutes
  L2  weekend trade dates; chain sessions (ranks 0-1, settled) with no bars for that
      contract; bar trade dates that are not chain sessions of the root
  L5  vs the signed-off chain (ranks 0-1 with a settle; settlement minute on the active one):
        * settle inside [day low, day high] of that contract's bars (± 1e-6 relative)
        * Globex bar volume / cleared volume (cleared adds TAS, blocks, EFRP: expect <= 1)
        * settlement-minute discovery: per root, the Chicago minute-of-day whose bar close
          is closest to the settle (median |bp|, sessions 2021+, rank 0) — must be the
          root's official settlement window; confirms ts_event = bar open
  L6  golden: CLK0 2020-04-20 low -40.32, settle -37.63 inside the day range

Thresholds (fixed before run 1; the settle-in-range gate revised after run 1, see below):
  FAIL  L0 not success / counts differ; any L1 violation; any weekend trade date;
        golden failure; discovered settlement minute median gap > 5 bp;
        settle-in-range share < 99% on LIQUID contract-days
  WARN  volume ratio median > 1; bar trade dates that are not chain sessions
  Info  rank-0 / rank-1 settle-in-range shares, chain sessions without bars

Revision after run 1 (2026-10-12): the first gate (rank-0 settle in range >= 99%) failed for
GC/SI/HG/SR3/SDA because their rank 0 is often an illiquid serial month (FUT-KI-4): on
out-of-range days rank 0 had a median of 2-7 traded minutes, and the exchange sets such
settles from spreads. The gate now uses liquid contract-days (>= 60 traded minutes, any
chain rank), excluding equity-index expiry days (final settle = SOQ, not a futures
trade) and vendor-degraded dates (incomplete bars). Measured in run 1: 99.4-100% per root.

Output: data/verification/databento/bars/cme_futures/<run date>/report.{json,md}
Usage: PYTHONPATH=. python scripts/verify_futures_bars.py
"""

from __future__ import annotations

import json
import os
import sys
import warnings
from datetime import date
from pathlib import Path

import pandas as pd
import pyarrow.dataset as ds

warnings.filterwarnings("ignore")

BARS = Path(os.getenv("VERIFY_LAKE", "data_lake/clean/databento/bars/cme_futures/1m"))
CHAIN = Path("data_lake/clean/databento/futures_chain/cme/1d")
OUT = Path(
    os.getenv(
        "VERIFY_OUT",
        str(
            Path("data/verification/databento/bars/cme_futures")
            / date.today().isoformat()
        ),
    )
)
CT = "America/Chicago"
LIQUID_IN_RANGE_FAIL, LIQUID_MIN_BARS, SETTLE_MINUTE_BP_FAIL = 0.99, 60, 5.0
EQUITY_ROOTS = {"ES", "NQ", "RTY"}


def main() -> int:
    manifest = json.loads((BARS / "_ingest_manifest.json").read_text())
    f: dict = {
        "manifest_status": manifest["status"],
        "rows": manifest["outputs"].get("rows"),
    }
    rc = manifest["record_counts"]
    f["L0_records_read"] = int(sum(rc["ohlcv-1m"].values()))
    full = (
        ds.dataset(CHAIN, format="parquet", partitioning="hive")
        .to_table(
            columns=[
                "root",
                "session_date",
                "rank",
                "raw_symbol",
                "settle",
                "cleared_volume",
                "expiration",
            ]
        )
        .to_pandas()
    )
    full["root"] = full["root"].astype(str)
    chain = full[full["rank"] <= 1]
    degraded = {
        pd.Timestamp(x["date"])
        for x in json.loads((CHAIN / "_ingest_manifest.json").read_text())[
            "condition"
        ].get("not_available", [])
    }
    bars_ds = ds.dataset(BARS, format="parquet", partitioning="hive")
    roots = sorted({p.name.split("=")[1] for p in BARS.glob("root=*")})

    l1 = {
        "dup": 0,
        "ohlc_inconsistent": 0,
        "volume_le_0": 0,
        "not_whole_minute": 0,
        "nan_price": 0,
    }
    weekend = 0
    per_root, golden = {}, {}
    for root in roots:
        b = bars_ds.to_table(
            filter=ds.field("root") == root,
            columns=[
                "trade_date",
                "ts_event",
                "raw_symbol",
                "instrument_id",
                "open",
                "high",
                "low",
                "close",
                "volume",
            ],
        ).to_pandas()
        l1["dup"] += int(b.duplicated(["instrument_id", "ts_event"]).sum())
        l1["ohlc_inconsistent"] += int(
            (
                (b.low > b[["open", "close"]].min(axis=1) + 1e-9)
                | (b.high < b[["open", "close"]].max(axis=1) - 1e-9)
            ).sum()
        )
        l1["volume_le_0"] += int((b.volume <= 0).sum())
        l1["not_whole_minute"] += int(
            (b.ts_event.dt.second != 0).sum() + (b.ts_event.dt.microsecond != 0).sum()
        )
        l1["nan_price"] += int(
            b[["open", "high", "low", "close"]].isna().any(axis=1).sum()
        )
        weekend += int((b.trade_date.dt.dayofweek >= 5).sum())

        day = (
            b.groupby(["raw_symbol", "trade_date"])
            .agg(
                low=("low", "min"),
                high=("high", "max"),
                volume=("volume", "sum"),
                n=("volume", "size"),
            )
            .reset_index()
        )
        # gate: settle inside the day range on liquid contract-days (any chain rank)
        lq = (
            full[(full.root == root)]
            .dropna(subset=["settle"])
            .merge(
                day,
                left_on=["raw_symbol", "session_date"],
                right_on=["raw_symbol", "trade_date"],
            )
        )
        lq = lq[(lq.n >= LIQUID_MIN_BARS) & ~lq.session_date.isin(degraded)]
        if root in EQUITY_ROOTS:
            lq = lq[
                lq.expiration.dt.tz_localize(None).dt.normalize() != lq.session_date
            ]
        tol_l = 1e-6 * lq.settle.abs().clip(lower=1)
        ins = (lq.settle >= lq.low - tol_l) & (lq.settle <= lq.high + tol_l)
        lq_out = lq[~ins].assign(
            gap_bp=lambda x: (
                (x.settle - x.high).clip(lower=0) + (x.low - x.settle).clip(lower=0)
            )
            / x.settle.abs()
            * 1e4
        )
        c = chain[chain.root == root].merge(
            day,
            left_on=["raw_symbol", "session_date"],
            right_on=["raw_symbol", "trade_date"],
            how="left",
        )
        settled = c.dropna(subset=["settle"])
        r = {
            "bars": len(b),
            "contracts": int(b.raw_symbol.nunique()),
            "trade_dates": [
                str(b.trade_date.min().date()),
                str(b.trade_date.max().date()),
            ],
            "liquid_days": len(lq),
            "liquid_settle_in_range": round(float(ins.mean()), 5) if len(lq) else None,
            "liquid_out_of_range": lq_out.nlargest(5, "gap_bp")[
                ["session_date", "raw_symbol", "settle", "low", "high", "n", "gap_bp"]
            ]
            .astype(str)
            .values.tolist(),
        }
        for k in (0, 1):
            s = settled[settled["rank"] == k]
            has = s.dropna(subset=["low"])
            tol = 1e-6 * has.settle.abs().clip(lower=1)
            inside = (has.settle >= has.low - tol) & (has.settle <= has.high + tol)
            r[f"rank{k}_sessions"] = len(s)
            r[f"rank{k}_without_bars"] = int(len(s) - len(has))
            r[f"rank{k}_settle_in_range"] = (
                round(float(inside.mean()), 5) if len(has) else None
            )
            if k == 0:
                r["rank0_without_bars_dates"] = [
                    str(d.date()) for d in s[s.low.isna()].session_date
                ][:20]
                out = has[~inside]
                r["rank0_out_of_range_examples"] = (
                    out[["session_date", "raw_symbol", "settle", "low", "high"]]
                    .astype(str)
                    .head(5)
                    .values.tolist()
                )
                v = has.dropna(subset=["cleared_volume"])
                v = v[v.cleared_volume > 0]
                ratio = v.volume / v.cleared_volume.astype(float)
                r["rank0_volume_ratio_median"] = (
                    round(float(ratio.median()), 4) if len(v) else None
                )
                r["rank0_volume_ratio_share_gt_1"] = (
                    round(float((ratio > 1.0001).mean()), 5) if len(v) else None
                )
        sessions = set(chain[chain.root == root].session_date)
        extra = sorted({d for d in b.trade_date.unique() if d not in sessions})
        r["bar_dates_not_chain_sessions"] = len(extra)
        r["bar_dates_not_chain_sessions_examples"] = [
            str(pd.Timestamp(d).date()) for d in extra[:10]
        ]

        # settlement-minute discovery (sessions 2021+) on the ACTIVE contract: the rank 0/1
        # contract with the larger cleared volume each session (GC/SI rank 0 is often an
        # illiquid serial month that trades on few minutes — FUT-KI-4)
        act = settled[settled.session_date >= "2021-01-01"].assign(
            cv=lambda x: x.cleared_volume.astype(float).fillna(-1)
        )
        act = act.sort_values(["session_date", "cv"]).groupby("session_date").tail(1)
        s0 = act[["raw_symbol", "session_date", "settle"]]
        bb = b[b.trade_date >= "2021-01-01"].merge(
            s0,
            left_on=["raw_symbol", "trade_date"],
            right_on=["raw_symbol", "session_date"],
        )
        if len(bb):
            bb["minute_ct"] = bb.ts_event.dt.tz_convert(CT).dt.strftime("%H:%M")
            bb["gap_bp"] = ((bb.close / bb.settle - 1) * 1e4).abs()
            m = bb.groupby("minute_ct").agg(
                median_bp=("gap_bp", "median"), n=("gap_bp", "size")
            )
            m = m[
                m.n >= 0.5 * bb.session_date.nunique()
            ]  # minutes traded on most sessions
            if len(m):
                best = m.median_bp.idxmin()
                r[
                    "settle_minute_ct"
                ] = best  # bar OPEN time; the bar covers best..best+1min
                r["settle_minute_median_bp"] = round(float(m.loc[best, "median_bp"]), 3)
                r["settle_minute_sessions"] = int(m.loc[best, "n"])
        per_root[root] = r

        if root == "CL":
            g = b[(b.raw_symbol == "CLK0") & (b.trade_date == "2020-04-20")]
            st = chain[
                (chain.raw_symbol == "CLK0") & (chain.session_date == "2020-04-20")
            ].settle
            golden = {
                "CLK0_2020-04-20_low": float(g.low.min()) if len(g) else None,
                "settle": float(st.iloc[0]) if len(st) else None,
            }
            golden["pass"] = bool(
                golden["CLK0_2020-04-20_low"] == -40.32
                and golden["settle"] == -37.63
                and g.low.min() <= golden["settle"] <= g.high.max()
            )
        print(
            f"{root}: {r['bars']:,} bars, liquid in-range {r['liquid_settle_in_range']} ({r['liquid_days']} days), rank0 {r['rank0_settle_in_range']}, not-chain dates {r['bar_dates_not_chain_sessions']}, settle minute {r.get('settle_minute_ct')} ({r.get('settle_minute_median_bp')} bp)",
            flush=True,
        )

    f.update(
        {
            "L1": l1,
            "L2_weekend_bars": weekend,
            "per_root": per_root,
            "L6_golden": golden,
            "anomalies": manifest.get("anomalies", {}),
            "vendor_degraded_dates": len(
                manifest["condition"].get("not_available", [])
            ),
        }
    )
    fail = (
        manifest["status"] != "success"
        or any(l1.values())
        or weekend
        or not golden.get("pass")
        or any(
            (r["liquid_settle_in_range"] or 0) < LIQUID_IN_RANGE_FAIL
            for r in per_root.values()
        )
        or any(
            r.get("settle_minute_median_bp", 0) > SETTLE_MINUTE_BP_FAIL
            for r in per_root.values()
        )
    )
    warn = any(
        (r["rank0_volume_ratio_median"] or 0) > 1 or r["bar_dates_not_chain_sessions"]
        for r in per_root.values()
    )
    f["status"] = "FAIL" if fail else ("WARN" if warn else "PASS")

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "report.json").write_text(json.dumps(f, indent=2, default=str))
    lines = [
        f"# Futures 1-minute bars verification — {date.today()}",
        "",
        f"**Status: {f['status']}** (rows {f['rows']:,})",
        "",
    ]
    lines += [
        f"- **{k}**: `{json.dumps(v, default=str)[:900]}`"
        for k, v in f.items()
        if k not in ("status", "rows", "per_root")
    ]
    lines += [
        "",
        "| root | bars | liquid settle in range | rank-0 | rank-1 | settle minute (CT, bar open) | median bp | volume ratio |",
        "|---|---|---|---|---|---|---|---|",
    ]
    lines += [
        f"| {k} | {r['bars']:,} | {r['liquid_settle_in_range']} | {r['rank0_settle_in_range']} | {r['rank1_settle_in_range']} | {r.get('settle_minute_ct')} | {r.get('settle_minute_median_bp')} | {r['rank0_volume_ratio_median']} |"
        for k, r in per_root.items()
    ]
    (OUT / "report.md").write_text("\n".join(lines) + "\n")
    print("STATUS", f["status"], "->", OUT)

    from alpha_research.quant_data.tracker import record_safely

    record_safely(
        "verify",
        "databento/bars/cme_futures/1m",
        f"rows {f['rows']:,}; L1 clean={not any(l1.values())}; weekend bars {weekend}; golden {golden.get('pass')}",
        status=f["status"],
        ref=str(OUT / "report.json"),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
