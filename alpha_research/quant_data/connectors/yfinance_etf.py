"""yfinance daily ETF history -> raw OHLCV, corporate actions, total return.

Yahoo serves OHLC, volume and dividends **split-adjusted** to today's share
count (verified 2026-10-18: AAPL's 2020-08-07 dividend is 0.205 = 0.82 / 4, and
pre-split volume is scaled by 4). The as-received frame is kept verbatim as the
raw snapshot; the clean layer stores prices *as traded*:

    F_t   = product of split ratios r_s for every split with ex-date s > t
    raw_t = adjusted_t * F_t      (open / high / low / close, dividend, capital gain)
    vol_t = adjusted volume_t / F_t

with r = new shares per old share (2:1 split -> 2.0, 1:4 reverse split -> 0.25).

Total return is computed in the split-adjusted space, where splits leave no
discontinuity, with distributions reinvested at the ex-date close:

    ret_t = (close_t + dividend_t + capital_gain_t) / close_{t-1} - 1
    tr_index_t = tr_index_{t-1} * (1 + ret_t),  tr_index_0 = first raw close

The index runs forward from inception, so history never changes when new
sessions or dividends are appended (unlike a back-adjusted close).
"""

from __future__ import annotations

import hashlib
from typing import Any

import numpy as np
import pandas as pd

ET = "America/New_York"
#: Session close (ET): the daily bar and its distributions are knowable from here.
CLOSE_TIME = "16:00"

SNAPSHOT_COLUMNS = (
    "session_date",
    "open",
    "high",
    "low",
    "close",
    "adj_close",
    "volume",
    "dividend",
    "capital_gain",
    "split_ratio",
)
BARS_COLUMNS = (
    "session_date",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "ret_total",
    "tr_index",
    "close_available_at",
)
ACTIONS_COLUMNS = ("ex_date", "dividend", "capital_gain", "split_ratio")

_RENAME = {
    "Open": "open",
    "High": "high",
    "Low": "low",
    "Close": "close",
    "Adj Close": "adj_close",
    "Volume": "volume",
    "Dividends": "dividend",
    "Capital Gains": "capital_gain",
    "Stock Splits": "split_ratio",
}


def normalize_history(hist: pd.DataFrame) -> pd.DataFrame:
    """yfinance ``history(auto_adjust=False, actions=True)`` -> snapshot frame."""
    df = hist.rename(columns=_RENAME).copy()
    for col in ("dividend", "capital_gain"):
        if col not in df.columns:
            df[col] = 0.0
    if "split_ratio" not in df.columns:
        df["split_ratio"] = 0.0
    idx = pd.DatetimeIndex(df.index)
    if idx.tz is not None:
        idx = idx.tz_convert(ET).tz_localize(None)
    df["session_date"] = idx.normalize()
    df["split_ratio"] = df["split_ratio"].replace(0.0, 1.0).fillna(1.0)
    df[["dividend", "capital_gain"]] = df[["dividend", "capital_gain"]].fillna(0.0)
    df["volume"] = df["volume"].astype("int64")
    out = df[list(SNAPSHOT_COLUMNS)].sort_values("session_date")
    return out.reset_index(drop=True)


def fetch_history(symbol: str) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Full daily history for one symbol, as received, plus Yahoo's metadata."""
    import yfinance as yf

    ticker = yf.Ticker(symbol)
    hist = ticker.history(period="max", auto_adjust=False, actions=True, repair=False)
    meta = ticker.history_metadata or {}
    first = meta.get("firstTradeDate")
    info = {
        "first_trade_date": (
            str(pd.Timestamp(first, unit="s", tz="UTC").tz_convert(ET).date())
            if isinstance(first, (int, float))
            else None
        ),
        "exchange": meta.get("exchangeName"),
        "currency": meta.get("currency"),
        "instrument_type": meta.get("instrumentType"),
    }
    return normalize_history(hist), info


def snapshot_sha256(snapshot: pd.DataFrame) -> str:
    """Content hash of a snapshot, independent of Parquet encoding."""
    payload = snapshot[list(SNAPSHOT_COLUMNS)].to_csv(
        index=False, float_format="%.10g", date_format="%Y-%m-%d"
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def split_factor(snapshot: pd.DataFrame) -> pd.Series:
    """F_t: product of the split ratios strictly after each session."""
    r = snapshot["split_ratio"].to_numpy(dtype=float)
    after = np.cumprod(r[::-1])[::-1]  # product over s >= t
    return pd.Series(after / r, index=snapshot.index)


def build_clean(snapshot: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Snapshot -> (bars as traded + total return, corporate actions as paid)."""
    s = snapshot.reset_index(drop=True)
    f = split_factor(s)
    bars = pd.DataFrame({"session_date": s["session_date"]})
    for col in ("open", "high", "low", "close"):
        bars[col] = s[col] * f
    bars["volume"] = np.rint(s["volume"] / f).astype("int64")
    bars["ret_total"] = (s["close"] + s["dividend"] + s["capital_gain"]) / s[
        "close"
    ].shift() - 1.0
    growth = (1.0 + bars["ret_total"].fillna(0.0)).cumprod()
    bars["tr_index"] = bars["close"].iloc[0] * growth if len(bars) else growth
    close_local = s["session_date"].dt.strftime("%Y-%m-%d") + f" {CLOSE_TIME}"
    bars["close_available_at"] = (
        pd.to_datetime(close_local).dt.tz_localize(ET).dt.tz_convert("UTC")
    )

    event = (s["dividend"] != 0) | (s["capital_gain"] != 0) | (s["split_ratio"] != 1)
    actions = pd.DataFrame(
        {
            "ex_date": s.loc[event, "session_date"],
            "dividend": (s["dividend"] * f)[event],
            "capital_gain": (s["capital_gain"] * f)[event],
            "split_ratio": s.loc[event, "split_ratio"],
        }
    )
    return bars[list(BARS_COLUMNS)], actions.reset_index(drop=True)


def revisions(previous: pd.DataFrame, current: pd.DataFrame) -> pd.DataFrame:
    """Sessions whose as-traded values changed between two snapshots.

    Compared after un-adjusting each snapshot with its own splits, so a new
    split (which re-scales Yahoo's whole history) is not a revision; a changed
    price, volume or distribution on an already-ingested session is.
    """
    cols = ["open", "high", "low", "close", "volume"]
    prev_bars, prev_act = build_clean(previous)
    cur_bars, cur_act = build_clean(current)
    a = prev_bars.set_index("session_date")[cols]
    b = cur_bars.set_index("session_date")[cols]
    common = a.index.intersection(b.index)
    gone = a.index.difference(b.index)
    a, b = a.loc[common], b.loc[common]
    changed = ~np.isclose(a.to_numpy(float), b.to_numpy(float), rtol=1e-6, atol=1e-9)
    rows = changed.any(axis=1)

    none = {"dividend": 0.0, "capital_gain": 0.0, "split_ratio": 1.0}
    pa = prev_act.set_index("ex_date").reindex(common).fillna(none)
    ca = cur_act.set_index("ex_date").reindex(common).fillna(none)
    act_changed = ~np.isclose(pa.to_numpy(float), ca.to_numpy(float), atol=1e-6)
    rows = rows | act_changed.any(axis=1)
    out = pd.DataFrame({"session_date": common[rows]})
    out["fields"] = [
        ",".join(
            [c for c, x in zip(cols, changed[i]) if x]
            + [c for c, x in zip(pa.columns, act_changed[i]) if x]
        )
        for i in np.flatnonzero(rows)
    ]
    deleted = pd.DataFrame({"session_date": gone, "fields": "deleted"})
    return pd.concat([out, deleted], ignore_index=True).sort_values("session_date")
