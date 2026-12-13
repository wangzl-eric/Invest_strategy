"""Verify the Cboe index histories and VIX futures settlements in the lake (G106). PASS / WARN / FAIL per check.

Indices (``cboe/bars/vol_indices/1d``):
  L0  successful ingest; raw copies keep their sha256; rows match the manifest.
  L1  one row per symbol and date; closes finite and above zero (FAIL otherwise).
  L2  weekdays only, and gaps longer than 7 calendar days (WARN with counts); VIX starts in 1990 as the page says.
  L3  closes inside wide plausible ranges fixed in advance (VIX 5-100, VIX9D 2-200, VVIX 40-300, SKEW 90-200) and
      high >= open, close >= low where all four are given (WARN with counts).
  L5  VIX close against FRED's VIXCLS in our lake (FRED takes it from Cboe), same date: share within 0.005,
      >= 99.5% PASS, >= 95% WARN, else FAIL; the record close of 82.69 on 2020-03-16 (FAIL if different).
      VIX9D and VVIX daily changes against VIX changes: correlation >= 0.8 and >= 0.5 PASS, else WARN.
VIX futures (``cboe/futures_chain/vx/1d``):
  L1  one row per expiry and trade date; settles finite (FAIL); settles at or below zero (WARN).
  L2  expiries on a Wednesday, or the Tuesday before when the Wednesday is a holiday: share >= 90% else FAIL (the
      expiry was read wrongly), any other weekday WARN. Rows after their expiry: > 1% FAIL, any WARN.
  L3  settle inside the day's low-high where both are above zero: WARN with the count.
  L6  the settle on the expiry date against the VIX open that day (the final settlement value comes from a
      special opening quotation, not the open print, so this can only WARN): median gap <= 3% PASS.

Thresholds were fixed on 2026-12-12, before any file was seen; changing one is a new decision, not a fix.

Usage:
  python -m alpha_research.quant_data.verify_cboe [--out DIR] [--no-record]
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path
from typing import Any, Optional, Sequence

import numpy as np
import pandas as pd

from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.pipelines.ingest_cboe import (
    INDEX_ID,
    VX_ID,
    load_cboe_index,
    load_vx,
)
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetLayer
from alpha_research.quant_data.verify_kit import (
    FAIL,
    PASS,
    SKIP,
    WARN,
    Checks,
    band,
    cap,
    finish,
    lineage,
    rows_match,
)

RANGES = {"VIX": (5, 100), "VIX9D": (2, 200), "VVIX": (40, 300), "SKEW": (90, 200)}
CHANGE_CORR = {"VIX9D": 0.8, "VVIX": 0.5}
GOLDEN_VIX = ("2020-03-16", 82.69)
FRED_TOL = 0.005


def fred_vixcls(settings: QuantDataSettings) -> pd.Series:
    """FRED's VIXCLS observations from our lake by observation date, read as verify_fred reads them."""
    from alpha_research.quant_data.pipelines.ingest_fred import FRED_ID

    lake = DataLakeConfig(root=Path(settings.data_lake_root))
    path = (
        dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=FRED_ID)
        / "series_id=VIXCLS"
        / "part-000.parquet"
    )
    if not path.exists():
        return pd.Series(dtype="float64")
    obs = pd.read_parquet(path, columns=["date", "value"])
    return obs.set_index("date")["value"].sort_index().dropna()


def vix_against_fred(vix: pd.Series, fred: pd.Series) -> dict[str, Any]:
    both = vix.index.intersection(fred.index)
    if not len(both):
        return {"days": 0, "share": None}
    gap = (vix[both] - fred[both]).abs()
    return {
        "days": int(len(both)),
        "first": str(both.min().date()),
        "share": float((gap <= FRED_TOL).mean()),
        "worst_dates": [
            str(d.date()) for d in gap.nlargest(3).index if gap[d] > FRED_TOL
        ],
    }


def index_checks(checks: Checks, settings: QuantDataSettings) -> None:
    manifest = lineage(checks, ds=INDEX_ID, settings=settings)
    if manifest is None:
        return
    frame = load_cboe_index(settings=settings)
    rows_match(checks, manifest, "daily", len(frame))
    wide = frame.pivot(
        index="session_date", columns="symbol", values="close"
    ).sort_index()

    dup = int(frame.duplicated(["symbol", "session_date"]).sum())
    checks.add("L1", "unique_symbol_date", FAIL if dup else PASS, {"duplicates": dup})
    bad = int((~np.isfinite(frame["close"]) | (frame["close"] <= 0)).sum())
    checks.add("L1", "close_positive", FAIL if bad else PASS, {"rows": bad})

    weekend = int((frame["session_date"].dt.dayofweek >= 5).sum())
    gaps = {
        s: int((g["session_date"].sort_values().diff().dt.days > 7).sum())
        for s, g in frame.groupby("symbol")
    }
    checks.add(
        "L2",
        "weekdays_and_gaps",
        WARN if weekend or any(gaps.values()) else PASS,
        {"weekend_rows": weekend, "gaps_over_7_days": gaps},
    )
    if "VIX" in wide:
        first = wide["VIX"].dropna().index.min()
        checks.add(
            "L2",
            "vix_starts_1990",
            PASS if first.year == 1990 else WARN,
            {"first": str(first.date())},
        )

    outside = {}
    for symbol, (lo, hi) in RANGES.items():
        if symbol in wide:
            s = wide[symbol].dropna()
            outside[symbol] = int(((s < lo) | (s > hi)).sum())
    checks.add(
        "L3", "plausible_ranges", WARN if any(outside.values()) else PASS, outside
    )
    ohlc = frame.dropna(subset=["open", "high", "low", "close"])
    broken = int(
        (
            (ohlc["high"] < ohlc[["open", "close"]].max(axis=1))
            | (ohlc["low"] > ohlc[["open", "close"]].min(axis=1))
        ).sum()
    )
    checks.add(
        "L3",
        "ohlc_order",
        WARN if broken else PASS,
        {"rows": broken, "rows_with_ohlc": int(len(ohlc))},
    )

    if "VIX" not in wide:
        checks.add("L5", "vix_vs_fred_vixcls", SKIP, "no VIX_History.csv in the drop")
    else:
        vix = wide["VIX"].dropna()
        fred = fred_vixcls(settings)
        if fred.empty:
            checks.add("L5", "vix_vs_fred_vixcls", SKIP, "no FRED VIXCLS in this lake")
        else:
            res = vix_against_fred(vix, fred)
            checks.add(
                "L5",
                "vix_vs_fred_vixcls",
                band(res["share"], pass_at=0.995, warn_at=0.95),
                res,
            )
        day, value = GOLDEN_VIX
        if pd.Timestamp(day) in vix.index:
            got = float(vix[pd.Timestamp(day)])
            checks.add(
                "L6",
                "vix_record_close_2020_03_16",
                PASS if abs(got - value) <= FRED_TOL else FAIL,
                {"close": got, "known": value},
            )
        changes = wide.diff()
        for symbol, floor in CHANGE_CORR.items():
            if symbol in wide:
                both = changes[["VIX", symbol]].dropna()
                corr = float(both.corr().iloc[0, 1]) if len(both) > 250 else None
                status = SKIP if corr is None else PASS if corr >= floor else WARN
                checks.add(
                    "L3",
                    f"{symbol.lower()}_moves_with_vix",
                    status,
                    {"corr_daily_changes": corr, "days": int(len(both))},
                )


def vx_checks(checks: Checks, settings: QuantDataSettings) -> None:
    manifest = lineage(checks, ds=VX_ID, settings=settings)
    if manifest is None:
        return
    vx = load_vx(settings)
    rows_match(checks, manifest, "settlements", len(vx))

    dup = int(vx.duplicated(["expiry", "trade_date"]).sum())
    checks.add(
        "L1", "unique_expiry_trade_date", FAIL if dup else PASS, {"duplicates": dup}
    )
    infinite = int((~np.isfinite(vx["settle"].fillna(0))).sum())
    nonpos = int((vx["settle"] <= 0).sum())
    checks.add("L1", "settle_finite", FAIL if infinite else PASS, {"rows": infinite})
    checks.add("L1", "settle_positive", WARN if nonpos else PASS, {"rows": nonpos})

    expiries = pd.Series(pd.to_datetime(vx["expiry"].unique()))
    wed_or_tue = expiries.dt.dayofweek.isin([1, 2])
    share = float(wed_or_tue.mean()) if len(expiries) else None
    status = (
        SKIP if share is None else FAIL if share < 0.9 else WARN if share < 1 else PASS
    )
    checks.add(
        "L2",
        "expiry_wednesday_or_tuesday",
        status,
        {
            "contracts": int(len(expiries)),
            "share": share,
            "other": [str(d.date()) for d in expiries[~wed_or_tue][:5]],
        },
    )
    late = vx["trade_date"] > vx["expiry"]
    late_share = float(late.mean()) if len(vx) else 0.0
    checks.add(
        "L2",
        "no_rows_after_expiry",
        FAIL if late_share > 0.01 else WARN if late.any() else PASS,
        {"rows": int(late.sum())},
    )

    if {"low", "high"} <= set(vx.columns):
        ranged = vx[(vx["low"] > 0) & (vx["high"] > 0)]
        outside = int(
            (
                (ranged["settle"] < ranged["low"]) | (ranged["settle"] > ranged["high"])
            ).sum()
        )
    else:
        ranged, outside = vx.iloc[0:0], 0
    checks.add(
        "L3",
        "settle_inside_low_high",
        WARN if outside else PASS,
        {"rows": outside, "rows_with_range": int(len(ranged))},
    )

    vix = load_cboe_index(["VIX"], settings=settings)
    if vix.empty or vix["open"].isna().all():
        checks.add(
            "L6", "final_settle_vs_vix_open", SKIP, "no VIX open prices in the lake"
        )
        return
    opens = vix.set_index("session_date")["open"]
    final = vx[vx["trade_date"] == vx["expiry"]].set_index("trade_date")["settle"]
    both = final.index.intersection(opens.dropna().index)
    if not len(both):
        checks.add(
            "L6", "final_settle_vs_vix_open", SKIP, "no expiry date with a VIX open"
        )
        return
    gap = ((final[both] - opens[both]).abs() / opens[both]).astype(float)
    res = {
        "expiries": int(len(both)),
        "median_gap": float(gap.median()),
        "max_gap": float(gap.max()),
    }
    checks.add(
        "L6",
        "final_settle_vs_vix_open",
        cap(PASS if res["median_gap"] <= 0.03 else WARN),
        res,
    )


def verify(
    settings: Optional[QuantDataSettings] = None, today: Optional[str] = None
) -> list[Checks]:
    """One :class:`Checks` per dataset that has been ingested (the indices, the futures, or both)."""
    settings = settings or QuantDataSettings.from_env()
    run_date = today or date.today().isoformat()
    lake = DataLakeConfig(root=Path(settings.data_lake_root))
    out = []
    for ds, fn in ((INDEX_ID, index_checks), (VX_ID, vx_checks)):
        if (
            dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=ds)
            / "_ingest_manifest.json"
        ).exists():
            checks = Checks(ds.slug(), run_date)
            fn(checks, settings)
            out.append(checks)
    if not out:
        checks = Checks(INDEX_ID.slug(), run_date)
        checks.add("L0", "manifest", FAIL, "no Cboe ingest yet: run the ingest first")
        out.append(checks)
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Verify the Cboe tables in the lake (G106)"
    )
    ap.add_argument(
        "--out",
        type=Path,
        default=None,
        help="report root (default data/verification/<slug>/<date>)",
    )
    ap.add_argument(
        "--no-record", action="store_true", help="do not write data-tracker events"
    )
    args = ap.parse_args(argv)
    codes = []
    for checks in verify():
        out = args.out / checks.dataset.replace("/", "_") if args.out else None
        codes.append(finish(checks, out=out, record=not args.no_record))
    return max(codes)


if __name__ == "__main__":
    raise SystemExit(main())
