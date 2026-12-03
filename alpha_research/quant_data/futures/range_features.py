"""Range-based volatility and overnight-gap features from 1-minute bars (WP-1.4).

One row per root and trade date, on the contract the continuous series held
**going into** that session: the as-of value strictly before the trade date, so
the contract choice uses nothing from the session itself (a roll at the settle of
*t* takes effect on *t + 1*). Every value on a row is known at that session's
settlement, so ``date`` (availability) equals ``reference_date`` (the trade date);
a value at *t* never depends on a later session, so the frame is
truncation-invariant.

The **day session** runs from the conventional open (:data:`DAY_OPEN`) to the
settlement time in ``contracts.yaml``; a bar's ``ts_event`` is its open, and a
missing minute means no trade. The **overnight gap** runs from the previous
session's last day-session trade to this session's first, on the same contract,
so a roll never shows up as a gap.

Per session, with ``O, H, L, C`` the day-session prices (log returns, not
annualised):

* ``gap`` = ``ln(O / C_prev)`` — NaN unless the contract traded in the previous
  session's day window; ``intraday`` = ``ln(C / O)``.
* ``var_park`` = ``ln(H/L)² / (4 ln 2)`` — Parkinson (1980).
* ``var_gk`` = ``½ ln(H/L)² − (2 ln 2 − 1) ln(C/O)²`` — Garman & Klass (1980).
* ``var_rs`` = ``ln(H/C) ln(H/O) + ln(L/C) ln(L/O)`` — Rogers & Satchell (1991),
  unbiased under drift.
* ``var_rv5`` — sum of squared 5-minute returns, sampled on the last trade of each
  5-minute bucket from the open. Bid-ask bounce inflates it on thin contracts
  (ZQ, SR3, SDA): compare it within a root, not across roots.

Trailing over ``WINDOW`` sessions (annualised vol, ×√252; at least ``MIN_PERIODS``
valid sessions):

* ``parkinson_21`` / ``garman_klass_21`` / ``rogers_satchell_21`` / ``rv_5m_21`` —
  the root of the mean daily variance. All four measure the **day session only**.
* ``yang_zhang_21`` — Yang & Zhang (2000): overnight variance + ``k`` × open-to-close
  variance + ``(1 − k)`` × Rogers-Satchell, ``k = 0.34 / (1.34 + (n + 1)/(n − 1))``.
  The one estimator here that covers the whole day, gap included.
* ``gap_vol_21`` — root of the mean squared gap.
* ``overnight_share_21`` — mean squared gap over (mean squared gap + mean ``var_rv5``).
* ``gap_z`` — today's gap over the root of the mean squared gap of the previous
  ``WINDOW`` sessions (today excluded).

Sessions with fewer than ``MIN_DAY_MINUTES`` traded day-session minutes are too thin
for a range: their row is kept with every return and variance NaN.

**Coverage** (RANGE-KI-1): the bars hold the three nearest expiries only (c.0-c.2).
When serial months sit in front of the held active month (FUT-KI-4), the held
contract has no bars and the session is NaN; it is never filled from a thinner
contract, whose sparse trades would understate the range. CL, NG, ES, NQ, RTY, ZN,
ZC and ZW are complete. GC, HG, SI and ZS have seasonal holes, so check coverage
before use. ZQ, SR3 and SDA are too thin to use.

Build (writes ``{lake}/features/futures/range_vol/cme/1d`` and records the build in
the data tracker)::

    python -m alpha_research.quant_data.futures.range_features build [--roots ES,CL]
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
from alpha_research.quant_data.futures.continuous import continuous, label_contracts
from alpha_research.quant_data.options.spec import session_close
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetLayer

log = logging.getLogger(__name__)

UNIVERSE = "cme"
SLUG = f"features/futures/range_vol/{UNIVERSE}/1d"

WINDOW = 21
MIN_PERIODS = 15
ANNUALISE = 252
MIN_DAY_MINUTES = 60
RV_BUCKET_MINUTES = 5

#: Conventional day-session open per root (local time, zone): the US cash open
#: for equity indices, the former pit open elsewhere. The bars carry no session
#: flag, so this table defines the day/overnight split.
_CT, _ET = "America/Chicago", "America/New_York"
DAY_OPEN: dict[str, tuple[str, str]] = {
    "ES": ("08:30", _CT),
    "NQ": ("08:30", _CT),
    "RTY": ("08:30", _CT),
    "SDA": ("08:30", _CT),
    "ZN": ("07:20", _CT),
    "ZQ": ("07:20", _CT),
    "SR3": ("07:20", _CT),
    "CL": ("09:00", _ET),
    "NG": ("09:00", _ET),
    "GC": ("08:20", _ET),
    "SI": ("08:25", _ET),
    "HG": ("08:10", _ET),
    "ZC": ("08:30", _CT),
    "ZS": ("08:30", _CT),
    "ZW": ("08:30", _CT),
}
ROOTS = tuple(DAY_OPEN)

PRICE_COLUMNS = ["open", "high", "low", "close"]
DAILY_FEATURES = ["gap", "intraday", "var_park", "var_gk", "var_rs", "var_rv5"]
TRAILING_FEATURES = [
    "parkinson_21",
    "garman_klass_21",
    "rogers_satchell_21",
    "rv_5m_21",
    "yang_zhang_21",
    "gap_vol_21",
    "overnight_share_21",
    "gap_z",
]
COLUMNS = [
    "date",
    "reference_date",
    "root",
    "contract",
    *PRICE_COLUMNS,
    "prev_close",
    "n_minutes",
    *DAILY_FEATURES,
    *TRAILING_FEATURES,
]


def _session_dates(dates: pd.Series) -> pd.Series:
    """Normalised dates at one resolution: mixed units fail in merges and concats."""
    return pd.to_datetime(dates).dt.normalize().astype("datetime64[ns]")


def held_contracts(series: pd.DataFrame, sessions: pd.DatetimeIndex) -> pd.DataFrame:
    """The contract held going into each session, known strictly before it.

    ``series`` is :attr:`ContinuousSeries.series` (indexed by availability date).
    The merge uses dates, not a session join, so sessions the settle chain lacks
    (vendor-degraded dates, VA-003) still get the contract held at the time.
    """
    known = series[["contract"]].rename_axis("known_at").reset_index()
    known["known_at"] = _session_dates(known["known_at"])
    trade_dates = pd.DatetimeIndex(sessions).sort_values().astype("datetime64[ns]")
    frame = pd.DataFrame({"trade_date": trade_dates})
    held = pd.merge_asof(
        frame,
        known.sort_values("known_at"),
        left_on="trade_date",
        right_on="known_at",
        allow_exact_matches=False,
    )
    return held.dropna(subset=["contract"])[["trade_date", "contract"]]


def _local_instant(sessions: pd.Series, clock: tuple[str, str]) -> pd.Series:
    hh, mm = (int(x) for x in clock[0].split(":"))
    local = pd.to_datetime(sessions).dt.normalize() + pd.Timedelta(hours=hh, minutes=mm)
    return local.dt.tz_localize(clock[1]).dt.tz_convert("UTC")


def day_session_ohlc(bars: pd.DataFrame, root: str) -> pd.DataFrame:
    """Day-session O/H/L/C, traded minutes and 5-minute RV per (session, contract).

    ``bars`` needs ``trade_date, contract, ts_event`` (UTC) and the bar OHLC.
    """
    columns = ["trade_date", "contract", *PRICE_COLUMNS, "n_minutes", "var_rv5"]
    if bars.empty:
        return pd.DataFrame(columns=columns)
    frame = bars.assign(trade_date=_session_dates(bars["trade_date"]))
    sessions = pd.Series(frame["trade_date"].unique())
    start = pd.Series(
        _local_instant(sessions, DAY_OPEN[root]).to_numpy(), index=sessions
    )
    end = pd.Series(session_close(sessions, root).to_numpy(), index=sessions)

    frame = frame.assign(
        ts=pd.to_datetime(frame["ts_event"], utc=True),
        start=pd.to_datetime(frame["trade_date"].map(start), utc=True),
        end=pd.to_datetime(frame["trade_date"].map(end), utc=True),
    )
    frame = frame[(frame["ts"] >= frame["start"]) & (frame["ts"] < frame["end"])]
    if frame.empty:
        return pd.DataFrame(columns=columns)
    frame = frame.sort_values(["trade_date", "contract", "ts"])

    keys = ["trade_date", "contract"]
    grouped = frame.groupby(keys, sort=True)
    daily = grouped.agg(
        open=("open", "first"),
        high=("high", "max"),
        low=("low", "min"),
        close=("close", "last"),
        n_minutes=("close", "size"),
    )

    width = RV_BUCKET_MINUTES * 60
    bucket = ((frame["ts"] - frame["start"]).dt.total_seconds() // width).astype(int)
    last = frame.assign(bucket=bucket).groupby([*keys, "bucket"], sort=True)["close"]
    closes = last.last().where(lambda s: s > 0).reset_index()
    closes["log"] = np.log(closes["close"])
    first = closes[keys].merge(daily["open"].reset_index(), on=keys, how="left")["open"]
    prior = closes.groupby(keys, sort=False)["log"].shift()
    prior = prior.fillna(pd.Series(np.log(first.where(first > 0)).to_numpy()))
    squared = (closes["log"] - prior) ** 2
    daily["var_rv5"] = squared.groupby([closes[k] for k in keys]).sum(min_count=1)
    return daily.reset_index()[columns]


def _looked_up(table: pd.Series, keys: pd.Series) -> pd.Series:
    """``table[key]`` per key, NaT where absent, keeping the dtype when ``table`` is empty."""
    return pd.Series(table.reindex(keys).to_numpy(), index=keys.index)


def session_table(
    ohlc: pd.DataFrame,
    held: pd.DataFrame,
    calendar: pd.DatetimeIndex,
) -> pd.DataFrame:
    """One row per held session with the same-contract previous close.

    ``calendar`` is every session of the root: a contract that did not trade in
    the immediately preceding session has no previous close, and so no gap.
    """
    calendar = pd.DatetimeIndex(calendar).sort_values()
    previous = pd.Series(calendar[:-1], index=calendar[1:])
    rows = held.merge(ohlc, on=["trade_date", "contract"], how="left")
    rows["prior_session"] = _looked_up(previous, rows["trade_date"])
    prior = ohlc[["trade_date", "contract", "close"]].rename(
        columns={"trade_date": "prior_session", "close": "prev_close"}
    )
    rows = rows.merge(prior, on=["prior_session", "contract"], how="left")
    return rows.drop(columns="prior_session").sort_values("trade_date")


def daily_features(rows: pd.DataFrame) -> pd.DataFrame:
    """Add the per-session returns and variances; thin sessions are NaN."""
    out = rows.copy()
    numeric = [*PRICE_COLUMNS, "n_minutes", "var_rv5", "prev_close"]
    out[numeric] = out[numeric].astype(float)  # all-empty columns arrive as object
    liquid = out["n_minutes"].fillna(0) >= MIN_DAY_MINUTES
    prices = {c: out[c].where((out[c] > 0) & liquid) for c in PRICE_COLUMNS}
    o, h, l, c = (np.log(prices[k]) for k in PRICE_COLUMNS)
    prev = np.log(out["prev_close"].where(out["prev_close"] > 0))
    hl, co = h - l, c - o
    out["gap"] = o - prev
    out["intraday"] = co
    out["var_park"] = hl**2 / (4.0 * np.log(2.0))
    out["var_gk"] = 0.5 * hl**2 - (2.0 * np.log(2.0) - 1.0) * co**2
    out["var_rs"] = (h - c) * (h - o) + (l - c) * (l - o)
    out["var_rv5"] = out["var_rv5"].where(liquid)
    return out


def trailing_features(daily: pd.DataFrame, window: int = WINDOW) -> pd.DataFrame:
    """Add the trailing estimators to a one-root frame sorted by session."""
    out = daily.copy()

    def mean(s: pd.Series) -> pd.Series:
        return s.rolling(window, min_periods=MIN_PERIODS).mean()

    def var(s: pd.Series) -> pd.Series:
        return s.rolling(window, min_periods=MIN_PERIODS).var(ddof=1)

    def vol(variance: pd.Series) -> pd.Series:
        return np.sqrt(variance.clip(lower=0.0) * ANNUALISE)

    out["parkinson_21"] = vol(mean(out["var_park"]))
    out["garman_klass_21"] = vol(mean(out["var_gk"]))
    out["rogers_satchell_21"] = vol(mean(out["var_rs"]))
    out["rv_5m_21"] = vol(mean(out["var_rv5"]))
    k = 0.34 / (1.34 + (window + 1) / (window - 1))
    out["yang_zhang_21"] = vol(
        var(out["gap"]) + k * var(out["intraday"]) + (1 - k) * mean(out["var_rs"])
    )
    gap2 = out["gap"] ** 2
    mean_gap2, mean_rv = mean(gap2), mean(out["var_rv5"])
    out["gap_vol_21"] = vol(mean_gap2)
    out["overnight_share_21"] = mean_gap2 / (mean_gap2 + mean_rv)
    out["gap_z"] = out["gap"] / np.sqrt(mean_gap2.shift())
    return out


def root_features(bars: pd.DataFrame, series: pd.DataFrame, root: str) -> pd.DataFrame:
    """Every feature for one root from its labelled bars and continuous series.

    Sessions after the last known settle are dropped: the lake's final bar date
    can be partial (BARS-KI-1).
    """
    bars = bars.assign(trade_date=_session_dates(bars["trade_date"]))
    last_session = pd.Timestamp(series["reference_date"].max())
    calendar = pd.DatetimeIndex(bars["trade_date"].unique()).sort_values()
    calendar = calendar[calendar <= last_session]
    held = held_contracts(series, calendar)

    # Only the held contract, plus its bars in the session before (for the gap).
    previous = pd.Series(calendar[:-1], index=calendar[1:])
    keys = pd.concat(
        [
            held,
            held.assign(trade_date=_looked_up(previous, held["trade_date"])).dropna(),
        ]
    ).drop_duplicates()
    wanted = bars.merge(keys, on=["trade_date", "contract"])
    rows = session_table(day_session_ohlc(wanted, root), held, calendar)
    out = trailing_features(daily_features(rows))
    out["root"] = root
    out["date"] = out["trade_date"]
    return out.rename(columns={"trade_date": "reference_date"})[COLUMNS]


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------


def _features_path(settings: QuantDataSettings) -> Path:
    base = settings.data_lake_root / DatasetLayer.FEATURES.value / "futures"
    return base / "range_vol" / UNIVERSE / "1d" / "part-000.parquet"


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


def load_root(root: str, *, settings: QuantDataSettings) -> pd.DataFrame:
    """Read one root's bars and continuous series, and compute its features."""
    series = continuous(root, settings=settings).series
    bars = lake.get_futures_bars(
        [root],
        columns=["trade_date", "ts_event", "raw_symbol", "expiration", *PRICE_COLUMNS],
        settings=settings,
    )
    return root_features(label_contracts(bars), series, root)


def build(
    roots: Sequence[str] = ROOTS,
    *,
    settings: Optional[QuantDataSettings] = None,
    record: bool = True,
) -> dict:
    """Build the range-vol dataset, write it, record the build."""
    s = settings or QuantDataSettings.from_env()
    t0 = time.time()
    frames = []
    for root in roots:
        started = time.time()
        frames.append(load_root(root, settings=s))
        log.info(
            "%s: %d sessions (%.1fs)", root, len(frames[-1]), time.time() - started
        )
    feats = pd.concat(frames, ignore_index=True)
    path = _features_path(s)
    _write(feats, path)

    per_root = {
        str(root): {
            "rows": len(g),
            "span": [str(g["date"].min().date()), str(g["date"].max().date())],
            "liquid": int(g["var_rs"].notna().sum()),
            "held_without_bars": int(g["n_minutes"].isna().sum()),
            "yang_zhang_21": int(g["yang_zhang_21"].notna().sum()),
        }
        for root, g in feats.groupby("root")
    }
    manifest = {
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "code_version": _git_sha(),
        "inputs": ["databento/bars/cme_futures/1m", "databento/futures_chain/cme/1d"],
        "rows": len(feats),
        "roots": per_root,
        "seconds": round(time.time() - t0, 1),
    }
    manifest_path = path.parent / "_build_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, default=str))
    if record:
        tracker.record_safely(
            "ingest",
            SLUG,
            f"feature build: rows {len(feats):,}, {len(per_root)} roots, "
            f"{feats['date'].min().date()} → {feats['date'].max().date()}",
            status="success",
            ref=str(manifest_path),
            details={"code_version": manifest["code_version"], "roots": per_root},
        )
    return manifest


def read_features(settings: Optional[QuantDataSettings] = None) -> pd.DataFrame:
    """Read the built range-vol dataset."""
    s = settings or QuantDataSettings.from_env()
    return pd.read_parquet(_features_path(s))


def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(
        prog="python -m alpha_research.quant_data.futures.range_features"
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="build the range-vol features into the lake")
    b.add_argument("--roots", default=",".join(ROOTS))
    b.add_argument(
        "--no-record", action="store_true", help="do not write a tracker event"
    )
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    if args.cmd == "build":
        roots = [r.strip() for r in args.roots.split(",") if r.strip()]
        manifest = build(roots, record=not args.no_record)
        print(json.dumps(manifest, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())


__all__ = [
    "COLUMNS",
    "DAILY_FEATURES",
    "DAY_OPEN",
    "ROOTS",
    "SLUG",
    "TRAILING_FEATURES",
    "build",
    "daily_features",
    "day_session_ohlc",
    "held_contracts",
    "read_features",
    "root_features",
    "session_table",
    "trailing_features",
]
