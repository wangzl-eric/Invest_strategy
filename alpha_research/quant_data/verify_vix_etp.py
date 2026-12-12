"""Verify the VIX futures ETPs in the lake (``yfinance/bars/vix_etp/1d``, G117). PASS / WARN / FAIL per check.

  L0-L4, L7  the ETF checks of :mod:`verify_etf` (snapshot hashes, schema, NYSE calendar, OHLC, total return against
      Yahoo's Adj Close, vendor revisions), one line per symbol. A daily move over 25% is a WARN there and is normal
      for these products.
  L5  an independent source. Each product tracks an index of VIX futures, so its daily total return must match the
      return of that index rebuilt from Cboe's settles (:func:`vix_term.index_returns`): VIXY and VXX the short-term
      index; SVXY -1x and UVXY 2x of it through 2018-02-27, then -0.5x and 1.5x (ProShares' change, effective after
      the close that day); VIXM and VXZ the mid-term index. Days on which the index moved more than 20% are left out
      and counted: until October 2020 the futures settled at 16:15 ET, a quarter of an hour after the ETPs' close
      (CFE moved the settlement to 16:00 ET then, rule filing of 2020-09-24), which matters on such days.
        tracks_index     per leverage period of >= 250 days: correlation >= 0.97 PASS, >= 0.90 WARN, else FAIL; and
                         the slope within 10% of the stated leverage PASS, 20% WARN, else FAIL. Shown beside it, not
                         graded: the fit before and from 2020-10-26, CME's date for the same change of the settlement
                         time (CFE set its own by a notice that was not found).
        split_days       on every split date the return is within 0.10 of leverage x index PASS, 0.25 WARN, else
                         FAIL: a wrong ratio or date would show as a jump of -50% or +300%.
        unexplained_days any other day more than 0.25 away: none PASS, all within 0.40 WARN, else FAIL (a split
                         Yahoo did not record).
        volume           added on 2026-12-13 after the first read, so it can only warn: sessions without a trade, when
                         the close is an old price; and the last session on which Yahoo's split adjustment rounds the
                         volume away (one adjusted share stands for more than 10% of the median daily volume).

The other thresholds were fixed on 2026-12-12, before any of these prices was read; changing one is a new decision,
not a fix.
The committed report names days and ratios of Yahoo's and statistics of the comparison, no Cboe price.

Usage:
  python -m alpha_research.quant_data.verify_vix_etp [--out DIR] [--no-record]
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path
from typing import Any, Optional, Sequence

import numpy as np
import pandas as pd

from alpha_research.quant_data import verify_etf
from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.pipelines.ingest_cboe import VX_ID, load_vx
from alpha_research.quant_data.pipelines.ingest_etf_bars import (
    VIX_ETPS,
    VIX_UNIVERSE,
    dataset_ids,
)
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetLayer
from alpha_research.quant_data.verify_kit import FAIL, PASS, SKIP, WARN, Checks, finish
from alpha_research.quant_data.vix_term import (
    MID_TERM,
    SHORT_TERM,
    cfe_sessions,
    index_returns,
    monthly_settles,
)

LEVERAGE_CHANGE = pd.Timestamp("2018-02-27")
#: symbol -> index and leverage periods, each (last day it applies, leverage)
PRODUCTS: dict[str, tuple[str, tuple[tuple[Optional[pd.Timestamp], float], ...]]] = {
    "VIXY": (SHORT_TERM, ((None, 1.0),)),
    "VXX": (SHORT_TERM, ((None, 1.0),)),
    "SVXY": (SHORT_TERM, ((LEVERAGE_CHANGE, -1.0), (None, -0.5))),
    "UVXY": (SHORT_TERM, ((LEVERAGE_CHANGE, 2.0), (None, 1.5))),
    "VIXM": (MID_TERM, ((None, 1.0),)),
    "VXZ": (MID_TERM, ((None, 1.0),)),
}
SETTLE_AT_THE_CLOSE = pd.Timestamp("2020-10-26")
EXTREME_INDEX_MOVE = 0.20
MIN_DAYS = 250


def leverage(symbol: str, days: pd.DatetimeIndex) -> pd.Series:
    """The product's stated leverage on each day."""
    out = pd.Series(np.nan, index=days)
    start = pd.Timestamp.min
    for last, value in PRODUCTS[symbol][1]:
        end = last if last is not None else pd.Timestamp.max
        out[(days > start) & (days <= end)] = value
        start = end
    return out


def compare(symbol: str, etp: pd.Series, index: pd.Series) -> pd.DataFrame:
    """Both daily returns and the stated leverage on the days both exist; ``extreme`` marks large index moves."""
    frame = pd.DataFrame({"etp": etp, "index": index}).dropna()
    frame["leverage"] = leverage(symbol, frame.index)
    frame["extreme"] = frame["index"].abs() > EXTREME_INDEX_MOVE
    frame["gap"] = frame["etp"] - frame["leverage"] * frame["index"]
    return frame


def grade_tracking(frame: pd.DataFrame) -> tuple[str, dict[str, Any]]:
    used = frame[~frame["extreme"]]
    grades, periods = [], []
    for value in dict.fromkeys(frame["leverage"]):
        part = used[used["leverage"] == value]
        entry: dict[str, Any] = {"leverage": value, "days": int(len(part))}
        if len(part) < MIN_DAYS:
            grades.append(SKIP)
        else:
            x, y = part["index"], part["etp"]
            entry["corr"] = float((np.sign(value) * x).corr(y))
            entry["slope"] = float(x.cov(y) / x.var())
            off = abs(entry["slope"] / value - 1)
            grades += [
                PASS
                if entry["corr"] >= 0.97
                else WARN
                if entry["corr"] >= 0.90
                else FAIL,
                PASS if off <= 0.10 else WARN if off <= 0.20 else FAIL,
            ]
        periods.append(entry)
    worst = next((s for s in (FAIL, WARN, SKIP, PASS) if s in grades), SKIP)
    return worst, {
        "periods": periods,
        "days_left_out_index_move_over_20pct": int(frame["extreme"].sum()),
    }


def fit_by_settlement_time(frame: pd.DataFrame) -> dict[str, Any]:
    """The same comparison before and after the futures settled at the ETPs' closing time; shown, never graded."""
    used = frame[~frame["extreme"]]
    late = used.index < SETTLE_AT_THE_CLOSE
    out = {}
    for name, part in (
        ("settled_15_min_after_the_close", used[late]),
        ("settled_at_the_close", used[~late]),
    ):
        enough = len(part) >= MIN_DAYS
        target = part["leverage"] * part["index"]
        out[name] = {
            "days": int(len(part)),
            "corr": float(target.corr(part["etp"])) if enough else None,
            "gap_sd_pct": float(100 * part["gap"].std()) if enough else None,
        }
    return out


def grade_volume(volume: pd.Series, splits: pd.Series) -> tuple[str, dict[str, Any]]:
    """Sessions without a trade, and the stretch in which Yahoo's rounding leaves no volume. It can only warn."""
    later = pd.Series(1.0, index=volume.index)
    for day, ratio in splits.items():
        later[volume.index < day] *= ratio
    rounded = 1 / later > 0.10 * volume.median()
    idle = volume.index[(volume == 0) & ~rounded]
    detail = {
        "rounded_away_until": str(volume.index[rounded][-1].date())
        if rounded.any()
        else None,
        "sessions_without_a_trade": {
            str(y): int(n) for y, n in idle.year.value_counts().sort_index().items()
        },
    }
    return WARN if rounded.any() or len(idle) else PASS, detail


def grade_splits(frame: pd.DataFrame, splits: pd.Series) -> tuple[str, dict[str, Any]]:
    """``splits``: ratio by ex-date, only real splits."""
    seen = splits[splits.index.isin(frame.index)]
    gaps = frame.loc[seen.index, "gap"].abs()
    detail = {
        "splits_compared": {str(d.date()): float(r) for d, r in seen.items()},
        "splits_outside_the_comparison": int(len(splits) - len(seen)),
        "worst_gap": float(gaps.max()) if len(gaps) else None,
    }
    if not len(gaps):
        return (SKIP if len(splits) else PASS), detail
    worst = gaps.max()
    return (PASS if worst <= 0.10 else WARN if worst <= 0.25 else FAIL), detail


def grade_unexplained(
    frame: pd.DataFrame, split_days: pd.DatetimeIndex
) -> tuple[str, dict[str, Any]]:
    rest = frame[~frame["extreme"] & ~frame.index.isin(split_days)]
    far = rest[rest["gap"].abs() > 0.25]
    status = PASS if far.empty else WARN if far["gap"].abs().max() <= 0.40 else FAIL
    return status, {
        "days": [str(d.date()) for d in far.index[:10]],
        "count": int(len(far)),
    }


def verify(
    settings: Optional[QuantDataSettings] = None, today: Optional[str] = None
) -> Checks:
    settings = settings or QuantDataSettings.from_env()
    run_date = today or date.today().isoformat()
    bars_id, _ = dataset_ids(VIX_UNIVERSE)
    checks = Checks(bars_id.slug(), run_date)
    lake = DataLakeConfig(root=Path(settings.data_lake_root))
    root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=bars_id)
    if not (root / "_ingest_manifest.json").exists():
        checks.add(
            "L0", "manifest", FAIL, "no vix_etp ingest yet: run the ingest first"
        )
        return checks

    report = verify_etf.verify(
        settings, run_date, universe=VIX_UNIVERSE, golden_values=[]
    )
    checks.add(
        "L0", "dataset", FAIL if report["fail"] else PASS, report["fail"] or None
    )
    for symbol, res in report["per_symbol"].items():
        status = FAIL if res["fail"] else WARN if res["warn"] else PASS
        counts = {
            kind: {
                k: (v["n"] if isinstance(v, dict) and "n" in v else True)
                for k, v in res[kind].items()
            }
            for kind in ("fail", "warn")
        }
        checks.add(
            "L1",
            f"generic_{symbol}",
            status,
            {
                "sessions": res["rows"],
                "first": res["first"],
                "last": res["last"],
                **counts,
            },
        )
    missing = [s for s in VIX_ETPS if s not in report["per_symbol"]]
    checks.add(
        "L0", "all_six_products", FAIL if missing else PASS, {"missing": missing}
    )

    vx_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=VX_ID)
    if not (vx_root / "_ingest_manifest.json").exists():
        checks.add("L5", "tracks_index", SKIP, "no Cboe VX settles in this lake")
        return checks
    vx = load_vx(settings, monthly=True)
    wide = monthly_settles(
        vx, cfe_sessions(vx["trade_date"].min(), vx["trade_date"].max())
    )
    indices = {kind: index_returns(wide, kind) for kind in (SHORT_TERM, MID_TERM)}
    actions_root = dataset_root(
        lake, layer=DatasetLayer.CLEAN, dataset_id=dataset_ids(VIX_UNIVERSE)[1]
    )
    for symbol, (kind, _) in PRODUCTS.items():
        if symbol not in report["per_symbol"]:
            continue
        bars = pd.read_parquet(root / f"symbol={symbol}" / "part-000.parquet")
        actions = pd.read_parquet(
            actions_root / f"symbol={symbol}" / "part-000.parquet"
        )
        splits = actions.loc[
            actions["split_ratio"] != 1, ["ex_date", "split_ratio"]
        ].set_index("ex_date")["split_ratio"]
        bars = bars.set_index("session_date")
        frame = compare(symbol, bars["ret_total"], indices[kind])
        fit, fit_detail = grade_tracking(frame)
        for name, (status, detail) in (
            ("tracks_index", (fit, {**fit_detail, **fit_by_settlement_time(frame)})),
            ("volume", grade_volume(bars["volume"], splits)),
            ("split_days", grade_splits(frame, splits)),
            (
                "unexplained_days",
                grade_unexplained(frame, pd.DatetimeIndex(splits.index)),
            ),
        ):
            checks.add("L5", f"{symbol}_{name}", status, detail)
    return checks


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Verify the VIX ETP bars in the lake (G117)"
    )
    ap.add_argument(
        "--out",
        type=Path,
        default=None,
        help="report folder (default data/verification/<slug>/<date>)",
    )
    ap.add_argument(
        "--no-record", action="store_true", help="do not write data-tracker events"
    )
    args = ap.parse_args(argv)
    return finish(verify(), out=args.out, record=not args.no_record)


if __name__ == "__main__":
    raise SystemExit(main())
