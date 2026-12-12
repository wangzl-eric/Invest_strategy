"""Verify the Ken French factor tables in the lake (G106). Prints PASS / WARN / FAIL per check.

  L0  the clean tables come from a successful ingest; raw copies keep their sha256; rows match the manifest.
  L1  one row per date and series; no infinite values.
  L2  first dates the library's pages state: 3 factors monthly 1926-07, daily 1926-07-01; 5 factors monthly
      1963-07; momentum monthly 1927-01 (FAIL if different: a wrong block or a cut file). Monthly series have no
      missing month (WARN). Daily dates on a weekend after 1952-06-30 (the NYSE's last Saturday sessions were in
      1952): WARN.
  L3  scale: the median |Mkt-RF| is 0.5%-20% a month and 0.05%-5% a day once divided by 100 (else FAIL: percent
      read as decimals or the other way round). Missing-value sentinels (-99.99, -999): WARN with the count.
  L6  daily compounds to monthly (the CIZ note: monthly returns compound daily returns): the market return
      Mkt-RF + RF compounded over each month's days against the monthly value, within 0.15 percentage points
      (rounding to 0.01% a day): >= 95% of months PASS, >= 50% WARN, else FAIL.
  L6  monthly compounds to annual: RF and the market return compounded over each year against the annual block,
      within 0.10 percentage points. How the library builds its annual numbers is ASSUMED, so these can only WARN;
      both the compounded excess return and compounded market minus compounded bill are tried.
  L5  SPY from our lake (yfinance total-return index) against the market: monthly SPY return minus the library's
      own RF against Mkt-RF, and daily SPY total return against Mkt-RF + RF; correlation >= 0.98 PASS, >= 0.95
      WARN, else FAIL; overlap from 1993. The mean annual gap is reported, not graded.

Thresholds were fixed on 2026-12-12, before any file was seen; changing one is a new decision, not a fix.

Usage:
  python -m alpha_research.quant_data.verify_ken_french [--no-spy] [--out DIR] [--no-record]
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path
from typing import Any, Optional, Sequence

import numpy as np
import pandas as pd

from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.pipelines.ingest_ken_french import FRENCH_ID, load_french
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

#: first dates stated on the library's pages (Data_Library/f-f_factors.html, f-f_5_factors_2x3.html, det_mom_factor.html)
STARTS = {
    "ff3_monthly": "1926-07-31",
    "ff3_daily": "1926-07-01",
    "ff5_monthly": "1963-07-31",
    "mom_monthly": "1927-01-31",
}
SCALE = {"monthly": (0.005, 0.2), "daily": (0.0005, 0.05)}
DAILY_TOL = 0.0015
ANNUAL_TOL = 0.0010
MIN_MONTHS = 60


def compound(r: pd.Series) -> float:
    return float(np.prod(1.0 + r.to_numpy()) - 1.0)


def daily_to_monthly(daily: pd.DataFrame, monthly: pd.DataFrame) -> dict[str, Any]:
    """Market return compounded from daily rows against the monthly row, per month in both."""
    d = daily.dropna(subset=["Mkt-RF", "RF"])
    mkt = (d["Mkt-RF"] + d["RF"]).groupby(d.index.to_period("M")).apply(compound)
    m = monthly.dropna(subset=["Mkt-RF", "RF"])
    want = pd.Series((m["Mkt-RF"] + m["RF"]).to_numpy(), index=m.index.to_period("M"))
    both = mkt.index.intersection(want.index)
    if not len(both):
        return {"months": 0, "share": None}
    gap = (mkt[both] - want[both]).abs()
    return {
        "months": int(len(both)),
        "share": float((gap <= DAILY_TOL).mean()),
        "median_gap_pp": float(gap.median() * 100),
        "worst": [str(p) for p in gap.nlargest(3).index],
    }


def monthly_to_annual(monthly: pd.DataFrame, annual: pd.DataFrame) -> dict[str, Any]:
    """RF and the market's annual numbers against compounded months (two readings of Mkt-RF)."""
    m = monthly.dropna(subset=["Mkt-RF", "RF"])
    years = m.groupby(m.index.year)
    full = [y for y, g in years if len(g) == 12]
    a = annual.dropna(subset=["Mkt-RF", "RF"])
    a = pd.DataFrame(a.to_numpy(), index=a.index.year, columns=a.columns)
    both = [y for y in full if y in a.index]
    if not both:
        return {"years": 0}
    rf, excess, difference = [], [], []
    for y in both:
        g = years.get_group(y)
        rf_y = compound(g["RF"])
        rf.append(abs(rf_y - a.loc[y, "RF"]))
        excess.append(abs(compound(g["Mkt-RF"]) - a.loc[y, "Mkt-RF"]))
        difference.append(
            abs(compound(g["Mkt-RF"] + g["RF"]) - rf_y - a.loc[y, "Mkt-RF"])
        )

    def share(gaps: list[float]) -> float:
        return float(np.mean(np.array(gaps) <= ANNUAL_TOL))

    return {
        "years": len(both),
        "rf_share": share(rf),
        "mkt_share_compounded_excess": share(excess),
        "mkt_share_market_minus_bill": share(difference),
    }


def spy_total_return(settings: QuantDataSettings) -> pd.Series:
    """SPY daily total-return index from our ETF lake, by session date (read-only)."""
    from alpha_research.quant_data.pipelines.ingest_etf_bars import BARS_ID

    lake = DataLakeConfig(root=Path(settings.data_lake_root))
    path = (
        dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=BARS_ID)
        / "symbol=SPY"
        / "part-000.parquet"
    )
    if not path.exists():
        return pd.Series(dtype="float64")
    bars = pd.read_parquet(path, columns=["session_date", "tr_index"])
    return bars.set_index("session_date")["tr_index"].sort_index().dropna()


def spy_against_market(
    tr: pd.Series, monthly: pd.DataFrame, daily: Optional[pd.DataFrame]
) -> dict[str, Any]:
    out: dict[str, Any] = {}
    # no fill: a month without a session leaves that month and the next out, never a two-month return
    month_ret = (
        tr.resample(pd.offsets.MonthEnd()).last().pct_change(fill_method=None).dropna()
    )
    month_ret.index = month_ret.index.to_period("M")
    m = monthly.dropna(subset=["Mkt-RF", "RF"]).copy()
    m.index = m.index.to_period("M")
    both = month_ret.index.intersection(m.index)
    if len(both) >= MIN_MONTHS:
        spy_x = month_ret[both] - m.loc[both, "RF"]
        out["monthly"] = {
            "months": int(len(both)),
            "first": str(both.min()),
            "corr": float(np.corrcoef(spy_x, m.loc[both, "Mkt-RF"])[0, 1]),
            "mean_gap_pp_a_year": float((m.loc[both, "Mkt-RF"] - spy_x).mean() * 1200),
        }
    if daily is not None and not daily.empty:
        day_ret = tr.pct_change(
            fill_method=None
        ).dropna()  # tr has no gaps: missing sessions were dropped
        d = daily.dropna(subset=["Mkt-RF", "RF"])
        both_d = day_ret.index.intersection(d.index)
        if len(both_d) >= MIN_MONTHS * 21:
            out["daily"] = {
                "days": int(len(both_d)),
                "corr": float(
                    np.corrcoef(
                        day_ret[both_d], d.loc[both_d, "Mkt-RF"] + d.loc[both_d, "RF"]
                    )[0, 1]
                ),
            }
    return out


def verify(
    settings: Optional[QuantDataSettings] = None,
    today: Optional[str] = None,
    spy: bool = True,
) -> Checks:
    settings = settings or QuantDataSettings.from_env()
    checks = Checks(FRENCH_ID.slug(), today or date.today().isoformat())
    manifest = lineage(checks, ds=FRENCH_ID, settings=settings)
    if manifest is None:
        return checks
    names = [k for k, v in manifest.get("outputs", {}).items() if isinstance(v, dict)]
    long = {}
    for name in names:
        long[name] = load_french(name, settings=settings)
        rows_match(checks, manifest, name, len(long[name]))
    wide = {
        n: f.pivot(index="date", columns="series", values="value").sort_index()
        for n, f in long.items()
    }

    dup = {n: int(f.duplicated(["date", "series"]).sum()) for n, f in long.items()}
    checks.add("L1", "unique_date_series", FAIL if any(dup.values()) else PASS, dup)
    inf = {n: int(np.isinf(f["value"]).sum()) for n, f in long.items()}
    checks.add("L1", "values_finite", FAIL if any(inf.values()) else PASS, inf)

    for name, first in STARTS.items():
        if name in wide:
            got = str(wide[name].index.min().date())
            checks.add(
                "L2",
                f"start_{name}",
                PASS if got == first else FAIL,
                {"first": got, "stated": first},
            )
    gaps = {}
    for name, w in wide.items():
        if name.endswith("_monthly"):
            per = w.index.to_period("M")
            gaps[name] = int(
                len(pd.period_range(per.min(), per.max(), freq="M")) - per.nunique()
            )
    checks.add(
        "L2", "monthly_no_missing_month", WARN if any(gaps.values()) else PASS, gaps
    )
    weekend = {
        n: int(((w.index > "1952-06-30") & (w.index.dayofweek >= 5)).sum())
        for n, w in wide.items()
        if n.endswith("_daily")
    }
    checks.add(
        "L2",
        "daily_weekdays_after_1952",
        WARN if any(weekend.values()) else PASS,
        weekend,
    )

    for name, w in wide.items():
        freq = name.rsplit("_", 1)[1]
        if freq in SCALE and "Mkt-RF" in w:
            med = float(w["Mkt-RF"].abs().median())
            lo, hi = SCALE[freq]
            checks.add(
                "L3",
                f"scale_{name}",
                PASS if lo <= med <= hi else FAIL,
                {"median_abs_mkt_rf": med},
            )
    sentinels = {
        k: v
        for k, v in manifest.get("anomalies", {}).items()
        if k.endswith("missing_sentinels") and v
    }
    checks.add("L3", "missing_sentinels", WARN if sentinels else PASS, sentinels)

    for kind in ("ff3", "ff5"):
        daily, monthly = wide.get(f"{kind}_daily"), wide.get(f"{kind}_monthly")
        if daily is not None and monthly is not None:
            res = daily_to_monthly(daily, monthly)
            checks.add(
                "L6",
                f"daily_compounds_to_monthly_{kind}",
                band(res["share"], pass_at=0.95, warn_at=0.5),
                res,
            )
    monthly, annual = wide.get("ff3_monthly"), wide.get("ff3_annual")
    if monthly is not None and annual is not None:
        res = monthly_to_annual(monthly, annual)
        if res["years"]:
            best = max(
                res["mkt_share_compounded_excess"], res["mkt_share_market_minus_bill"]
            )
            ok = res["rf_share"] >= 0.95 and best >= 0.95
            checks.add(
                "L6", "monthly_compounds_to_annual_ff3", PASS if ok else cap(FAIL), res
            )

    if spy:
        if "ff3_monthly" not in wide:
            checks.add("L5", "spy_vs_market", SKIP, "no ff3_monthly table")
        else:
            tr = spy_total_return(settings)
            if tr.empty:
                checks.add("L5", "spy_vs_market", SKIP, "no SPY bars in this lake")
            else:
                res = spy_against_market(tr, wide["ff3_monthly"], wide.get("ff3_daily"))
                if "monthly" not in res:
                    checks.add(
                        "L5",
                        "spy_vs_market_monthly",
                        SKIP,
                        "overlap shorter than 60 months",
                    )
                else:
                    corr = res["monthly"]["corr"]
                    checks.add(
                        "L5",
                        "spy_vs_market_monthly",
                        band(corr, pass_at=0.98, warn_at=0.95),
                        res["monthly"],
                    )
                if "daily" in res:
                    corr = res["daily"]["corr"]
                    checks.add(
                        "L5",
                        "spy_vs_market_daily",
                        band(corr, pass_at=0.98, warn_at=0.95),
                        res["daily"],
                    )
    return checks


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Verify the Ken French factor tables in the lake (G106)"
    )
    ap.add_argument(
        "--no-spy", action="store_true", help="skip the comparison with our SPY"
    )
    ap.add_argument(
        "--out",
        type=Path,
        default=None,
        help="report folder (default data/verification/<slug>/<date>)",
    )
    ap.add_argument(
        "--no-record", action="store_true", help="do not write a data-tracker event"
    )
    args = ap.parse_args(argv)
    checks = verify(spy=not args.no_spy)
    return finish(checks, out=args.out, record=not args.no_record)


if __name__ == "__main__":
    raise SystemExit(main())
