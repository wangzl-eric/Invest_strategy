"""Constant-maturity implied-vol features for E-mini S&P options (WP-1.2).

Each row is keyed by availability ``date`` — the day every input it uses was known
(option settles, the futures settle of the forward, the rate) — with the session it
describes in ``reference_date``. Built from the per-expiry smiles of
:mod:`.surface`; no value depends on any later session, so the frame is
truncation-invariant (re-building on a shorter history reproduces every earlier row).

Constant maturity ``τ`` (calendar days): for each measure, the two listed expiries
bracketing ``τ`` (nearest at or below and at or above, at most ``MAX_BRACKET_DAYS``
apart) are interpolated linearly in **total variance** ``σ²T``; no extrapolation.
25-delta wings are interpolated at constant delta.

Features (vols in decimal, annualised):

* ``atm_iv_30`` / ``atm_iv_60`` / ``atm_iv_90`` — at-the-money (``K = F``) vol.
* ``iv_25c_30`` / ``iv_25p_30`` — 25-delta call / put vol (forward delta).
* ``rr25_30``  = ``iv_25c_30 − iv_25p_30`` — 25-delta risk reversal; negative when
  downside puts are bid (the normal equity-index state).
* ``bf25_30``  = ``(iv_25c_30 + iv_25p_30)/2 − atm_iv_30`` — 25-delta butterfly
  (smile curvature).
* ``skew_30``  = ``(iv_25p_30 − iv_25c_30) / atm_iv_30`` — scale-free skew, the risk
  reversal in units of ATM vol (comparable across vol regimes).
* ``term_slope`` = ``atm_iv_90 − atm_iv_30`` — positive in contango, negative when
  the curve inverts (stress).
* ``rv_21`` — trailing realised vol of the ES continuous future (ratio-adjusted log
  returns, 21 sessions, ×√252), known on ``date``.
* ``vrp`` = ``atm_iv_30 − rv_21`` — variance risk premium in vol points, measured
  against *trailing* realised vol. (The ex-post version against the next 30 days'
  realised vol is look-ahead by construction and is deliberately not stored.)

Diagnostics: ``n_expiries`` (smiles with an ATM vol that session),
``bracket_30_lo`` / ``bracket_30_hi`` (days to the expiries bracketing 30d),
``forward_source_30`` and ``rate``.

Build (writes ``{lake}/features/options/iv_expiry/cme_es/1d`` and
``{lake}/features/options/iv_cm/cme_es/1d`` and records the build in the data
tracker)::

    python -m alpha_research.quant_data.options.features build [--start 2010-06-01] [--end ...]
"""

from __future__ import annotations

import argparse
import json
import logging
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Sequence

import numpy as np
import pandas as pd

from alpha_research.quant_data import lake, tracker
from alpha_research.quant_data.options.spec import parents_on
from alpha_research.quant_data.options.surface import (
    OPTION_COLUMNS,
    SMILE_COLUMNS,
    expiry_smiles,
    fred_rate,
)
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetLayer

log = logging.getLogger(__name__)

TENORS = (30, 60, 90)
MAX_BRACKET_DAYS = 92.0  # quarterly spacing is the widest acceptable gap
RV_WINDOW = 21
ROOT = "ES"
UNIVERSE = "cme_es"

CM_COLUMNS = [
    "date",
    "reference_date",
    *(f"atm_iv_{t}" for t in TENORS),
    "iv_25c_30",
    "iv_25p_30",
    "rr25_30",
    "bf25_30",
    "skew_30",
    "term_slope",
    "rv_21",
    "vrp",
    "n_expiries",
    "bracket_30_lo",
    "bracket_30_hi",
    "forward_source_30",
    "rate",
]


# ---------------------------------------------------------------------------
# Constant-maturity interpolation
# ---------------------------------------------------------------------------


def constant_maturity(
    smiles: pd.DataFrame, column: str, tenor_days: float
) -> pd.DataFrame:
    """Total-variance interpolation of ``column`` to ``tenor_days`` per session.

    Returns one row per session that has a bracket: ``reference_date``, ``value``,
    ``lo`` / ``hi`` (days of the bracketing expiries) and the ``forward_source`` of
    the lower one.
    """
    s = smiles[smiles[column].notna()][
        ["reference_date", "tenor_days", column, "forward_source"]
    ]
    lo = (
        s[s["tenor_days"] <= tenor_days]
        .sort_values(["reference_date", "tenor_days"])
        .drop_duplicates("reference_date", keep="last")
        .set_index("reference_date")
    )
    hi = (
        s[s["tenor_days"] >= tenor_days]
        .sort_values(["reference_date", "tenor_days"])
        .drop_duplicates("reference_date", keep="first")
        .set_index("reference_date")
    )
    b = lo.join(hi, lsuffix="_lo", rsuffix="_hi", how="inner")
    b = b[b["tenor_days_hi"] - b["tenor_days_lo"] <= MAX_BRACKET_DAYS]
    t0, t1 = b["tenor_days_lo"], b["tenor_days_hi"]
    w0 = b[f"{column}_lo"] ** 2 * t0
    w1 = b[f"{column}_hi"] ** 2 * t1
    span = (t1 - t0).where(t1 > t0)
    weight = ((tenor_days - t0) / span).fillna(0.0)
    var = (w0 + weight * (w1 - w0)) / tenor_days
    out = pd.DataFrame(
        {
            "value": np.sqrt(var.where(var > 0)),
            "lo": t0,
            "hi": t1,
            "forward_source": b["forward_source_lo"],
        }
    )
    return out.reset_index()


def realized_vol(prices: pd.Series, window: int = RV_WINDOW) -> pd.Series:
    """Annualised trailing realised vol from a PIT price series indexed by date.

    ``prices`` must be return-consistent across rolls (the ratio-adjusted
    continuous series): only its log returns are used, which do not change when a
    later roll rescales the level.
    """
    r = np.log(prices.sort_index()).diff()
    return np.sqrt(252.0 * (r**2).rolling(window, min_periods=window).mean())


def cm_features(smiles: pd.DataFrame, rv: Optional[pd.Series] = None) -> pd.DataFrame:
    """Constant-maturity feature frame from per-expiry smiles (see module doc)."""
    if smiles.empty:
        return pd.DataFrame(columns=CM_COLUMNS)
    sess = (
        smiles.groupby("reference_date")
        .agg(
            date=("date", "max"),
            rate=("rate", "first"),
            n_expiries=("atm_iv", "count"),
        )
        .sort_index()
    )
    for tenor in TENORS:
        cm = constant_maturity(smiles, "atm_iv", tenor).set_index("reference_date")
        sess[f"atm_iv_{tenor}"] = cm["value"]
        if tenor == 30:
            sess["bracket_30_lo"] = cm["lo"]
            sess["bracket_30_hi"] = cm["hi"]
            sess["forward_source_30"] = cm["forward_source"]
    for col in ("iv_25c", "iv_25p"):
        cm = constant_maturity(smiles, col, 30).set_index("reference_date")
        sess[f"{col}_30"] = cm["value"]
    sess["rr25_30"] = sess["iv_25c_30"] - sess["iv_25p_30"]
    sess["bf25_30"] = (sess["iv_25c_30"] + sess["iv_25p_30"]) / 2.0 - sess["atm_iv_30"]
    sess["skew_30"] = (sess["iv_25p_30"] - sess["iv_25c_30"]) / sess["atm_iv_30"]
    sess["term_slope"] = sess["atm_iv_90"] - sess["atm_iv_30"]

    out = sess.reset_index()
    # merge_asof needs identical datetime units (the lake mixes us and ns).
    out["date"] = pd.to_datetime(out["date"]).astype("datetime64[ns]")
    if rv is not None and len(rv):
        rv_frame = (
            rv.dropna()
            .rename("rv_21")
            .rename_axis("date")
            .reset_index()
            .sort_values("date")
        )
        rv_frame["date"] = pd.to_datetime(rv_frame["date"]).astype("datetime64[ns]")
        out = pd.merge_asof(out.sort_values("date"), rv_frame, on="date")
    else:
        out["rv_21"] = np.nan
    out["vrp"] = out["atm_iv_30"] - out["rv_21"]
    # Two sessions can become known on the same date (a delayed settle): keep the
    # newest session, which is what a reader on that date would see.
    out = out.sort_values(["date", "reference_date"]).drop_duplicates(
        "date", keep="last"
    )
    return out[CM_COLUMNS].reset_index(drop=True)


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------


def _features_root(settings: QuantDataSettings) -> Path:
    return settings.data_lake_root / DatasetLayer.FEATURES.value / "options"


def dataset_slug(kind: str) -> str:
    return f"features/options/{kind}/{UNIVERSE}/1d"


def _months(
    start: pd.Timestamp, end: pd.Timestamp
) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    out = []
    cur = start.normalize().replace(day=1)
    while cur <= end:
        nxt = cur + pd.offsets.MonthBegin(1)
        out.append((max(cur, start), min(nxt - pd.Timedelta(days=1), end)))
        cur = nxt
    return out


def build_smiles(
    start: str | pd.Timestamp,
    end: Optional[str | pd.Timestamp] = None,
    *,
    settings: Optional[QuantDataSettings] = None,
) -> pd.DataFrame:
    """Per-expiry smiles for every session in ``[start, end]``, month by month."""
    s = settings or QuantDataSettings.from_env()
    start_ts = pd.Timestamp(start)
    end_ts = pd.Timestamp(end) if end is not None else pd.Timestamp.today().normalize()
    futures = lake.get_futures_chain(
        [ROOT],
        start_ts - pd.Timedelta(days=7),
        end_ts,
        columns=["instrument_id", "settle"],
        settings=s,
    )
    rates = fred_rate(
        "DFF", start=str((start_ts - pd.Timedelta(days=30)).date()), settings=s
    )
    frames = []
    for lo, hi in _months(start_ts, end_ts):
        t0 = time.time()
        chain = lake.get_option_chain(
            parents_on(ROOT), lo, hi, columns=OPTION_COLUMNS, settings=s
        )
        if chain.empty:
            continue
        sm = expiry_smiles(chain, futures, rates)
        frames.append(sm)
        log.info(
            "%s: %d option rows -> %d smiles (%.1fs)",
            lo.strftime("%Y-%m"),
            len(chain),
            len(sm),
            time.time() - t0,
        )
    if not frames:
        return pd.DataFrame(columns=SMILE_COLUMNS)
    return pd.concat(frames, ignore_index=True)


def es_realized_vol(settings: Optional[QuantDataSettings] = None) -> pd.Series:
    """ES trailing realised vol over 21 sessions, keyed by the day its last settle was known.

    The window counts sessions (G111): the publication-day rows of ``continuous`` repeat a
    session now and then with a return of 0, which used to take a place in the window.
    """
    from alpha_research.quant_data.futures.continuous import by_session, continuous

    series = by_session(continuous(ROOT, settings=settings)).series
    rv = realized_vol(series["ratio"])
    return rv.set_axis(pd.DatetimeIndex(series["available"], name="date"))


def _git_sha() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
            cwd=Path(__file__).parent,
        ).stdout.strip()
    except Exception:  # noqa: BLE001
        return ""


def _write(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    df.to_parquet(tmp, index=False)
    tmp.replace(path)


def build(
    start: str = "2010-06-01",
    end: Optional[str] = None,
    *,
    settings: Optional[QuantDataSettings] = None,
    record: bool = True,
) -> dict:
    """Build both feature datasets for ``[start, end]``, write them, record the build."""
    s = settings or QuantDataSettings.from_env()
    t0 = time.time()
    smiles = build_smiles(start, end, settings=s)
    feats = cm_features(smiles, es_realized_vol(s))

    root = _features_root(s)
    paths = {
        "iv_expiry": root / "iv_expiry" / UNIVERSE / "1d" / "part-000.parquet",
        "iv_cm": root / "iv_cm" / UNIVERSE / "1d" / "part-000.parquet",
    }
    _write(smiles, paths["iv_expiry"])
    _write(feats, paths["iv_cm"])

    cov = {c: int(feats[c].notna().sum()) for c in CM_COLUMNS[2:15]}
    manifest = {
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "code_version": _git_sha(),
        "inputs": [
            "databento/options_chain/cme_*/1d",
            "databento/futures_chain/cme/1d (root=ES)",
            "fred/macro/global/native (DFF)",
        ],
        "span": [
            str(pd.Timestamp(start).date()),
            str(pd.Timestamp(end).date()) if end else None,
        ],
        "iv_expiry": {
            "rows": len(smiles),
            "sessions": int(smiles["reference_date"].nunique()),
            "forward_source": smiles["forward_source"].value_counts().to_dict(),
        },
        "iv_cm": {
            "rows": len(feats),
            "dates": [str(feats["date"].min().date()), str(feats["date"].max().date())]
            if len(feats)
            else [],
            "non_null": cov,
        },
        "seconds": round(time.time() - t0, 1),
    }
    manifest_path = root / "_build_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, default=str))
    if record:
        for kind in ("iv_expiry", "iv_cm"):
            part = manifest[kind]
            rows = part["rows"]
            span = (
                f"{smiles['reference_date'].min().date()} → {smiles['reference_date'].max().date()}"
                if kind == "iv_expiry" and rows
                else (" → ".join(part.get("dates", [])) if rows else "empty")
            )
            tracker.record_safely(
                "ingest",
                dataset_slug(kind),
                f"feature build: rows {rows:,}, {span}",
                status="success",
                ref=str(manifest_path),
                details={
                    "code_version": manifest["code_version"],
                    **{k: v for k, v in part.items() if k != "rows"},
                },
            )
    return manifest


def read_features(
    kind: str = "iv_cm", settings: Optional[QuantDataSettings] = None
) -> pd.DataFrame:
    """Read a built feature dataset (``iv_cm`` or ``iv_expiry``)."""
    s = settings or QuantDataSettings.from_env()
    return pd.read_parquet(
        _features_root(s) / kind / UNIVERSE / "1d" / "part-000.parquet"
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(
        prog="python -m alpha_research.quant_data.options.features"
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="build the ES implied-vol features into the lake")
    b.add_argument("--start", default="2010-06-01")
    b.add_argument("--end", default=None)
    b.add_argument(
        "--no-record", action="store_true", help="do not write a tracker event"
    )
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    if args.cmd == "build":
        manifest = build(args.start, args.end, record=not args.no_record)
        print(json.dumps(manifest, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())


__all__ = [
    "CM_COLUMNS",
    "TENORS",
    "build",
    "build_smiles",
    "cm_features",
    "constant_maturity",
    "read_features",
    "realized_vol",
]
