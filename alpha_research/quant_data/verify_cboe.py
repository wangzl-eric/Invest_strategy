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
VIX futures (``cboe/futures_chain/vx/1d``); checks marked G117 were fixed on 2026-12-12 before the files were read
beyond three samples:
  L1  one row per expiry and trade date; settles finite (FAIL); settles at or below zero (WARN). G117: a session
      with volume but no settle (Cboe's zeros are read as missing): none PASS, <= 0.1% of traded rows WARN, else
      FAIL; settles of the 2013 archive that contradict the current files: none PASS, else WARN.
  L2  G117: every CFE session (exchange_calendars XCBF) between the first and the last trade date has rows: none
      missing and none off the calendar PASS, at most 5 of each WARN, else FAIL; a monthly contract without a row
      on some session between its first row and its expiry: none PASS, <= 5% of contracts WARN, else FAIL.
  L2  expiries on a Wednesday, or the Tuesday before when the Wednesday is a holiday: share >= 90% else FAIL (the
      expiry was read wrongly), any other weekday WARN. Rows after their expiry: > 1% FAIL, any WARN.
  L3  settle inside the day's low-high where both are above zero: WARN with the count. G117: volume and open
      interest never negative (FAIL); the front monthly contract has open interest on >= 99.5% of sessions PASS,
      >= 97% WARN, else FAIL. Summed over all contracts, volume and open interest are within 1% of CFE's own daily
      totals (cfevoloi.csv) on >= 99% of the sessions from 2013-01-02 on PASS, else WARN: a missing contract file
      would show here. It can only warn, because Cboe does not say how the totals count block and TAS trades.
  L6  the settle on the expiry date against the VIX open that day (the final settlement value comes from a
      special opening quotation, not the open print, so this can only WARN): median gap <= 3% PASS.
      G117: the final settle is there for >= 99% of the expired monthly contracts PASS, >= 95% WARN, else FAIL;
      convergence, the median |settle - VIX close| 20, 10, 5 and 1 sessions before expiry falls at every step PASS,
      else WARN.
  L5  G117, independent sources: on 2015-08-24, 2018-02-05, 2020-03-16, 2024-08-05 and 2025-04-04 the sign of
      VX1 - VX2 equals the sign of VIX - VIX3M (FRED VIXCLS and VXVCLS): 5 of 5 PASS, 4 WARN, else FAIL; the
      pysystemtrade VIX prices of the same contracts (end-of-day snapshots, not settles, so the level can only
      WARN): median gap <= 1 tick and p95 <= 4 PASS; monthly return correlation >= 0.99 PASS, else WARN.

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
    load_vx_totals,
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
from alpha_research.quant_data.vix_term import (
    cfe_sessions,
    monthly_settles,
    nth_contract,
)

RANGES = {"VIX": (5, 100), "VIX9D": (2, 200), "VVIX": (40, 300), "SKEW": (90, 200)}
CHANGE_CORR = {"VIX9D": 0.8, "VVIX": 0.5}
GOLDEN_VIX = ("2020-03-16", 82.69)
FRED_TOL = 0.005
STRESS_DATES = ("2015-08-24", "2018-02-05", "2020-03-16", "2024-08-05", "2025-04-04")
VX_TICK = 0.05
TOTALS_FROM = "2013-01-02"


def fred_vixcls(settings: QuantDataSettings) -> pd.Series:
    """FRED's VIXCLS observations from our lake by observation date, read as verify_fred reads them."""
    return fred_series(settings, "VIXCLS")


def fred_series(settings: QuantDataSettings, series_id: str) -> pd.Series:
    from alpha_research.quant_data.pipelines.ingest_fred import FRED_ID

    lake = DataLakeConfig(root=Path(settings.data_lake_root))
    path = (
        dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=FRED_ID)
        / f"series_id={series_id}"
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
                {"matches_the_public_record": abs(got - value) <= FRED_TOL},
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
    traded = vx["total_volume"].fillna(0) > 0
    silent = vx["settle"].isna() & traded
    silent_share = float(silent.sum() / traded.sum()) if traded.any() else 0.0
    checks.add(
        "L1",
        "settle_present_when_traded",
        PASS if not silent.any() else WARN if silent_share <= 0.001 else FAIL,
        {
            "traded_rows": int(traded.sum()),
            "without_settle": int(silent.sum()),
            "share": silent_share,
            "by_expiry_year": vx.loc[silent, "expiry"]
            .dt.year.value_counts()
            .head(6)
            .to_dict(),
            "rows_without_settle_not_traded": int(
                (vx["settle"].isna() & ~traded).sum()
            ),
        },
    )
    anomalies = manifest.get("anomalies", {})
    conflicts = int(anomalies.get("archive_settle_conflicts", 0))
    checks.add(
        "L1",
        "archive_settles_agree",
        WARN if conflicts else PASS,
        {
            k: anomalies.get(k)
            for k in (
                "settles_from_archive",
                "rows_added_from_archive",
                "archive_settle_conflicts",
            )
        },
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

    _term_structure_checks(checks, vx, settings)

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


def totals_agree(vx: pd.DataFrame, totals: pd.DataFrame, since: str) -> dict[str, Any]:
    """Share of sessions on which the contracts add up to the exchange's own totals, per column."""
    mine = vx.groupby("trade_date")[["total_volume", "open_interest"]].sum()
    both = mine.join(totals.set_index("trade_date"), how="inner", rsuffix="_cfe").loc[
        since:
    ]
    out: dict[str, Any] = {"sessions": int(len(both))}
    for name, ours, theirs in (
        ("volume", "total_volume", "volume"),
        ("open_interest", "open_interest", "open_interest_cfe"),
    ):
        gap = (both[ours] - both[theirs]) / both[theirs]
        off = gap[gap.abs() > 0.01]
        out[name] = {
            "share_within_1pct": float((gap.abs() <= 0.01).mean())
            if len(both)
            else None,
            "days_off": int(len(off)),
            "files_below_totals": int((off < 0).sum()),
            "first_days_off": [str(d.date()) for d in off.index[:5]],
            "by_year": off.groupby(off.index.year).size().to_dict(),
        }
    return out


def _term_structure_checks(
    checks: Checks, vx: pd.DataFrame, settings: QuantDataSettings
) -> None:
    """Calendar, volume, the monthly term structure and the independent sources (G117)."""
    sessions = cfe_sessions(vx["trade_date"].min(), vx["trade_date"].max())
    have = pd.DatetimeIndex(sorted(vx["trade_date"].unique()))
    missing, extra = sessions.difference(have), have.difference(sessions)
    checks.add(
        "L2",
        "sessions_vs_cfe_calendar",
        PASS
        if not len(missing) and not len(extra)
        else WARN
        if len(missing) <= 5 and len(extra) <= 5
        else FAIL,
        {
            "sessions": int(len(sessions)),
            "first": str(sessions[0].date()),
            "last": str(sessions[-1].date()),
            "missing": [str(d.date()) for d in missing[:10]],
            "off_calendar": [str(d.date()) for d in extra[:10]],
        },
    )
    bad = int(((vx["total_volume"] < 0) | (vx["open_interest"] < 0)).sum())
    monthly = vx[vx["duration_type"] == "M"]
    if monthly.empty:
        checks.add(
            "L2",
            "monthly_contract_gaps",
            SKIP,
            "no contract type: put vx_list.json into the drop",
        )
        return
    last = sessions[-1]
    expired = monthly[monthly["expiry"] <= last]
    gaps = {}
    for expiry, part in expired.groupby("expiry"):
        life = sessions[(sessions >= part["trade_date"].min()) & (sessions <= expiry)]
        lost = life.difference(pd.DatetimeIndex(part["trade_date"]))
        if len(lost):
            gaps[str(expiry.date())] = int(len(lost))
    contracts = int(expired["expiry"].nunique())
    checks.add(
        "L2",
        "monthly_contract_gaps",
        PASS if not gaps else WARN if len(gaps) <= 0.05 * contracts else FAIL,
        {"expired_monthly": contracts, "with_gaps": gaps},
    )
    final = expired[expired["trade_date"] == expired["expiry"]].set_index("expiry")[
        "settle"
    ]
    final_share = float(
        final.reindex(sorted(expired["expiry"].unique())).notna().mean()
    )
    checks.add(
        "L6",
        "final_settle_present",
        band(final_share, pass_at=0.99, warn_at=0.95),
        {"expired_monthly": contracts, "share": final_share},
    )

    wide = monthly_settles(vx, sessions)
    oi = monthly.pivot(
        index="trade_date", columns="expiry", values="open_interest"
    ).reindex(sessions)
    oi.columns = pd.DatetimeIndex(oi.columns)
    oi = oi[sorted(oi.columns)]
    # only sessions that have a later contract at all: the last expiry in the drop has none
    listed = nth_contract(
        pd.DataFrame(1.0, index=oi.index, columns=oi.columns), 1
    ).notna()
    held = float((nth_contract(oi, 1) > 0)[listed].mean())
    checks.add(
        "L3",
        "volume_and_open_interest",
        FAIL if bad else band(held, pass_at=0.995, warn_at=0.97),
        {"negative_rows": bad, "sessions_with_front_open_interest": held},
    )

    totals = load_vx_totals(settings)
    if totals.empty:
        checks.add(
            "L3", "adds_up_to_exchange_totals", SKIP, "no cfevoloi.csv in the drop"
        )
    else:
        res = totals_agree(vx, totals, TOTALS_FROM)
        shares = [res[k]["share_within_1pct"] for k in ("volume", "open_interest")]
        worst = None if None in shares else min(shares)
        checks.add(
            "L3",
            "adds_up_to_exchange_totals",
            cap(band(worst, pass_at=0.99, warn_at=0.95)),
            res,
        )

    vx1, vx2 = nth_contract(wide, 1), nth_contract(wide, 2)
    vix, vix3m = fred_series(settings, "VIXCLS"), fred_series(settings, "VXVCLS")
    if vix.empty or vix3m.empty:
        checks.add(
            "L5",
            "slope_sign_on_stress_dates",
            SKIP,
            "no FRED VIXCLS and VXVCLS in this lake",
        )
    else:
        slope = pd.DataFrame(
            {"vx": vx1 - vx2, "index": (vix - vix3m).reindex(sessions)}
        ).dropna()
        same = np.sign(slope["vx"]) == np.sign(slope["index"])
        days = [pd.Timestamp(d) for d in STRESS_DATES]
        agree = [str(d.date()) for d in days if d in same.index and bool(same[d])]
        status = (
            PASS
            if len(agree) == len(days)
            else WARN
            if len(agree) == len(days) - 1
            else FAIL
        )
        checks.add(
            "L5",
            "slope_sign_on_stress_dates",
            status,
            {
                "agree": agree,
                "disagree_or_missing": [d for d in STRESS_DATES if d not in agree],
                "share_of_all_sessions_agreeing": float(same.mean()),
                "sessions": int(len(same)),
            },
        )
    if vix.empty:
        checks.add("L6", "convergence_to_vix", SKIP, "no FRED VIXCLS in this lake")
    else:
        ahead = {}
        for n in (20, 10, 5, 1):
            gap = []
            for expiry in pd.DatetimeIndex(expired["expiry"].unique()):
                before = sessions[sessions < expiry]
                if (
                    len(before) >= n
                    and before[-n] in vix.index
                    and expiry in wide.columns
                ):
                    gap.append(abs(wide.at[before[-n], expiry] - vix[before[-n]]))
            ahead[n] = float(np.nanmedian(gap)) if gap else np.nan
        steps = [ahead[n] for n in (20, 10, 5, 1)]
        falling = all(a > b for a, b in zip(steps, steps[1:]))
        checks.add(
            "L6",
            "convergence_to_vix",
            PASS if falling else WARN,
            {
                "median_gap_shrinks_at_every_step": falling,
                "one_day_over_twenty": steps[-1] / steps[0],
            },
        )

    from alpha_research.quant_data.pipelines.ingest_pysystemtrade import (
        load_pysystemtrade,
    )
    from alpha_research.quant_data.verify_pysystemtrade import (
        MONTH_CODES,
        compare_to_settles,
        grade_horizons,
        grade_settles,
        horizon_agreement,
        same_contract_returns,
    )

    try:
        other = load_pysystemtrade("multiple", ["VIX"], settings=settings)
    except Exception as exc:  # no such dataset in this lake
        other, reason = (
            pd.DataFrame(),
            f"pysystemtrade not readable: {type(exc).__name__}",
        )
    else:
        reason = "no pysystemtrade VIX prices in this lake"
    if other.empty:
        checks.add("L5", "settles_vs_pysystemtrade", SKIP, reason)
        return
    ours = monthly.dropna(subset=["settle"])
    settles = pd.DataFrame(
        {
            "session_date": ours["trade_date"],
            "contract": [
                f"VX{MONTH_CODES[e.month - 1]}{e.year}" for e in ours["expiry"]
            ],
            "settle": ours["settle"],
        }
    )
    level = compare_to_settles(other, settles, "VX", VX_TICK)
    one = compare_to_settles(
        other, settles[settles["contract"] == "VXH2020"], "VX", VX_TICK
    )
    level["one_contract_VXH2020"] = {
        k: one.get(k) for k in ("sessions", "median_ticks", "p95_ticks")
    }
    checks.add("L5", "settles_vs_pysystemtrade", cap(grade_settles(level)), level)
    horizons = horizon_agreement(same_contract_returns(other, settles, "VX"))
    checks.add("L5", "returns_vs_pysystemtrade", grade_horizons(horizons), horizons)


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
