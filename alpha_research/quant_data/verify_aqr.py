"""Verify the AQR Data Library tables in the lake (G106). Prints PASS / WARN / FAIL per check.

Reports hold aggregate numbers only: AQR's terms forbid redistributing its data.

  L0  the clean tables come from a successful ingest; raw copies keep their sha256; rows match the manifest.
  L1  one value per date, sheet and series; no infinite values.
  L2  monthly tables: one date per calendar month per series and no missing month inside a series (WARN);
      daily tables: weekdays only (WARN). First months the pages state: TSMOM January 1985, VME January 1972
      (WARN if different).
  L3  scale: the median |value| of the return sheets is <= 10% a month / 3% a day (PASS), <= 50% (WARN), else FAIL
      (percent read as decimals). Sheets of market equity (``ME(t-1)``, ASSUMED name) are left out.
  L4  freshness: the newest date is within 120 days of the ingest stamp (AQR publishes about two months late),
      else WARN. Not point in time by construction (AQR revises the whole history): noted, not graded.
  L6  published statistics of Moskowitz, Ooi and Pedersen (2012), "Time Series Momentum", Journal of Financial
      Economics 104, 228-250, for the diversified TSMOM factor, January 1985 to December 2009: annualised volatility
      about 12% (section 4.1) and an annual Sharpe ratio above one (introduction). PASS when the file's ``TSMOM``
      series has a volatility of 8%-16% and a Sharpe ratio >= 1.0 over that window; else WARN (AQR revises its
      history and may scale the series differently, so this never FAILs). The paper's alpha of 1.58% a month
      against MSCI World, SMB, HML and UMD (Table 3, panel A) needs MSCI World, which the lake lacks: not checked.
  L5  the Ken French library in our lake: AQR's US market (sheet ``MKT``, column ``USA``; ASSUMED names) against
      Mkt-RF, monthly from the BAB and QMJ files and daily from the daily BAB file: correlation >= 0.98 PASS,
      >= 0.95 WARN, else FAIL. ``SMB``, ``HML FF`` and ``UMD`` against SMB, HML and Mom: >= 0.90 PASS, else WARN
      (AQR builds them its own way). SKIP when French or the sheet is not there.

Thresholds were fixed on 2026-12-12, before any file was seen; changing one is a new decision, not a fix.

Usage:
  python -m alpha_research.quant_data.verify_aqr [--no-french] [--out DIR] [--no-record]
"""

from __future__ import annotations

import argparse
import re
from datetime import date
from pathlib import Path
from typing import Any, Optional, Sequence

import numpy as np
import pandas as pd

from alpha_research.quant_data.pipelines.ingest_aqr import AQR_ID, load_aqr
from alpha_research.quant_data.qconfig import QuantDataSettings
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

PAPER_WINDOW = ("1985-01-01", "2009-12-31")
PAPER_VOL = (0.08, 0.16)  # the paper: about 12% a year (section 4.1)
PAPER_SHARPE = 1.0  # the paper: "a Sharpe ratio greater than one on an annual basis"
STATED_START = {"tsmom_monthly": "1985-01", "vme_monthly": "1972-01"}
SCALE = {"monthly": (0.10, 0.5), "daily": (0.03, 0.5)}
FRESH_DAYS = 120
MIN_OVERLAP = {"monthly": 60, "daily": 1000}
#: AQR sheet -> Ken French series; the first is the market check that can FAIL
FRENCH_PAIRS = [
    ("MKT", "Mkt-RF", True),
    ("SMB", "SMB", False),
    ("HML FF", "HML", False),
    ("UMD", "Mom", False),
]


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", str(text)).strip().upper()


def _is_equity_size_sheet(sheet: str) -> bool:
    return _norm(sheet).startswith("ME(") or _norm(sheet) == "ME"


def series_of(
    frame: pd.DataFrame, series: str, sheet: Optional[str] = None
) -> pd.Series:
    """One series by (normalised) name, from the named sheet or the first sheet that has it."""
    f = frame[frame["series"].map(_norm) == _norm(series)]
    if sheet is not None:
        f = f[f["sheet"].map(_norm) == _norm(sheet)]
    if f.empty:
        return pd.Series(dtype="float64")
    first = f["sheet"].iloc[0]
    one = f[f["sheet"] == first]
    return one.set_index("date")["value"].sort_index()


def paper_statistics(tsmom: pd.Series) -> dict[str, Any]:
    window = tsmom[
        (tsmom.index >= PAPER_WINDOW[0]) & (tsmom.index <= PAPER_WINDOW[1])
    ].dropna()
    if len(window) < 240:
        return {"months": int(len(window))}
    vol = float(window.std(ddof=1) * np.sqrt(12))
    return {
        "months": int(len(window)),
        "annual_mean": float(window.mean() * 12),
        "annual_vol": vol,
        "sharpe": float(window.mean() * 12 / vol),
    }


def grade_paper(stats: dict[str, Any]) -> str:
    if "sharpe" not in stats:
        return SKIP
    ok = (
        PAPER_VOL[0] <= stats["annual_vol"] <= PAPER_VOL[1]
        and stats["sharpe"] >= PAPER_SHARPE
    )
    return PASS if ok else WARN


def correlate(a: pd.Series, b: pd.Series, freq: str) -> dict[str, Any]:
    """Correlation on common periods (calendar month for monthly, the day for daily)."""
    if freq == "monthly":
        a = a.groupby(a.index.to_period("M")).last()
        b = b.groupby(b.index.to_period("M")).last()
    both = a.dropna().index.intersection(b.dropna().index)
    if len(both) < MIN_OVERLAP[freq]:
        return {"periods": int(len(both))}
    return {
        "periods": int(len(both)),
        "first": str(both.min()),
        "last": str(both.max()),
        "corr": float(np.corrcoef(a[both], b[both])[0, 1]),
    }


def _french(settings: QuantDataSettings, table: str) -> pd.DataFrame:
    from alpha_research.quant_data.pipelines.ingest_ken_french import load_french

    try:
        return load_french(table, wide=True, settings=settings)
    except Exception:  # the French dataset is not in this lake
        return pd.DataFrame()


def _french_checks(
    checks: Checks, tables: dict[str, pd.DataFrame], settings: QuantDataSettings
) -> None:
    french = {
        "monthly": _french(settings, "ff3_monthly"),
        "daily": _french(settings, "ff3_daily"),
    }
    mom = {
        "monthly": _french(settings, "mom_monthly"),
        "daily": _french(settings, "mom_daily"),
    }
    for table in ("bab_monthly", "qmj_monthly", "bab_daily"):
        if table not in tables:
            continue
        freq = table.rsplit("_", 1)[1]
        for sheet, column, can_fail in FRENCH_PAIRS:
            name = f"{table}_{sheet.replace(' ', '_')}_vs_french"
            ours = series_of(tables[table], "USA", sheet=sheet)
            source = mom[freq] if column == "Mom" else french[freq]
            if ours.empty or source.empty or column not in source:
                if can_fail:
                    checks.add(
                        "L5", name, SKIP, "AQR sheet or French table not in the lake"
                    )
                continue
            res = correlate(ours, source[column], freq)
            if "corr" not in res:
                checks.add("L5", name, SKIP if can_fail else WARN, res)
            elif can_fail:
                checks.add(
                    "L5", name, band(res["corr"], pass_at=0.98, warn_at=0.95), res
                )
            else:
                checks.add("L5", name, PASS if res["corr"] >= 0.90 else WARN, res)


def verify(
    settings: Optional[QuantDataSettings] = None,
    today: Optional[str] = None,
    french: bool = True,
) -> Checks:
    settings = settings or QuantDataSettings.from_env()
    checks = Checks(AQR_ID.slug(), today or date.today().isoformat())
    manifest = lineage(checks, ds=AQR_ID, settings=settings)
    if manifest is None:
        return checks
    tables = {}
    for name, entry in manifest.get("outputs", {}).items():
        if isinstance(entry, dict):
            tables[name] = load_aqr(name, settings=settings)
            rows_match(checks, manifest, name, len(tables[name]))

    dup = {
        t: int(f.duplicated(["date", "sheet", "series"]).sum())
        for t, f in tables.items()
    }
    checks.add(
        "L1", "unique_date_sheet_series", FAIL if any(dup.values()) else PASS, dup
    )
    inf = {t: int(np.isinf(f["value"]).sum()) for t, f in tables.items()}
    checks.add("L1", "values_finite", FAIL if any(inf.values()) else PASS, inf)

    repeats, holes, weekend = {}, {}, {}
    for t, f in tables.items():
        if t.endswith("_monthly"):
            per = f.assign(m=f["date"].dt.to_period("M"))
            repeats[t] = int(per.duplicated(["sheet", "series", "m"]).sum())
            span = per.groupby(["sheet", "series"])["m"].agg(["min", "max", "nunique"])
            months = span.apply(
                lambda r: len(pd.period_range(r["min"], r["max"], freq="M")), axis=1
            )
            holes[t] = int((months - span["nunique"]).sum())
        else:
            weekend[t] = int((f["date"].dt.dayofweek >= 5).sum())
    checks.add(
        "L2", "one_date_a_month", WARN if any(repeats.values()) else PASS, repeats
    )
    checks.add("L2", "no_missing_month", WARN if any(holes.values()) else PASS, holes)
    if weekend:
        checks.add(
            "L2", "daily_weekdays", WARN if any(weekend.values()) else PASS, weekend
        )
    for t, first in STATED_START.items():
        if t in tables and len(tables[t]):
            got = str(tables[t]["date"].min().to_period("M"))
            checks.add(
                "L2",
                f"start_{t}",
                PASS if got == first else WARN,
                {"first": got, "stated": first},
            )

    for t, f in tables.items():
        freq = t.rsplit("_", 1)[1]
        returns = f[~f["sheet"].map(_is_equity_size_sheet)]
        if returns.empty:
            continue
        med = float(returns["value"].abs().median())
        ok, warn = SCALE[freq]
        checks.add(
            "L3",
            f"scale_{t}",
            band(med, pass_at=ok, warn_at=warn, higher_is_better=False),
            {"median_abs": med},
        )

    stamp = str(manifest.get("request", {}).get("stamp", ""))[:8]
    if stamp:
        ingested = pd.Timestamp(stamp)
        stale = {
            t: str(f["date"].max().date())
            for t, f in tables.items()
            if (ingested - f["date"].max()).days > FRESH_DAYS
        }
        checks.add(
            "L4",
            "fresh_at_ingest",
            WARN if stale else PASS,
            {"ingested": str(ingested.date()), "stale": stale},
        )

    if "tsmom_monthly" in tables:
        tsmom = series_of(tables["tsmom_monthly"], "TSMOM")
        stats = paper_statistics(tsmom) if len(tsmom) else {"months": 0}
        stats[
            "paper"
        ] = "MOP 2012: vol about 12% (sec. 4.1), Sharpe > 1 (intro), 1985-01 to 2009-12"
        checks.add(
            "L6",
            "tsmom_vs_paper",
            cap(grade_paper(stats)) if len(tsmom) else SKIP,
            stats,
        )
    else:
        checks.add("L6", "tsmom_vs_paper", SKIP, "no tsmom_monthly table")

    if french:
        _french_checks(checks, tables, settings)
    return checks


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Verify the AQR Data Library tables in the lake (G106)"
    )
    ap.add_argument(
        "--no-french",
        action="store_true",
        help="skip the comparison with the Ken French tables",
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
    checks = verify(french=not args.no_french)
    return finish(checks, out=args.out, record=not args.no_record)


if __name__ == "__main__":
    raise SystemExit(main())
