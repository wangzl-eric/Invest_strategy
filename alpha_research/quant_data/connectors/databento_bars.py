"""Databento CME futures 1-minute bars (GLBX.MDP3 ``ohlcv-1m``) keyed to real contracts.

Bars are requested through continuous symbology (``CL.c.0`` .. ``CL.c.2``) but stored
per *contract*: each bar's instrument_id is resolved to the contract that held the id
on that trade date (point in time, ``attach_identity`` — CME recycles ids), so a bar
row carries ``raw_symbol`` / ``expiration`` and joins the signed-off settle chain on
(trade_date, raw_symbol). Research picks front / next from the chain, not from the
continuous symbol a bar happened to be requested under.

Conventions (verified on live data, see scripts/verify_futures_bars.py):
  * ``ts_event`` is the bar's open (UTC); a bar exists only for minutes with trades —
    a missing minute is no trade, never a zero-volume bar.
  * Trade date: CME Globex trade dates open at 17:00 America/Chicago the evening
    before, so ``trade_date = date(ts_event in Chicago + 7 h)`` (grains reopen 19:00
    CT, same rule). A weekend trade date cannot exist and is logged as an anomaly.
  * Holiday trading (abbreviated Globex sessions with no settlement) belongs to the
    next session: dates outside the root's sessions roll forward (``roll_to_sessions``).
  * Prices can be negative (CLK0, 2020-04-20).
"""

from __future__ import annotations

import pandas as pd

from alpha_research.quant_data.connectors.databento_futures import (
    ANOMALY_COLUMNS,
    _anomalies,
    attach_identity,
    identity_versions,
)

TRADE_TZ = "America/Chicago"
TRADE_DATE_SHIFT = pd.Timedelta(hours=7)  # 17:00 CT -> 00:00 of the next trade date
BAR_COLUMNS: tuple[str, ...] = (
    "trade_date",
    "ts_event",
    "root",
    "raw_symbol",
    "instrument_id",
    "expiration",
    "open",
    "high",
    "low",
    "close",
    "volume",
)


def trade_date(ts_event: pd.Series) -> pd.Series:
    """CME trade date of each bar (naive date): Chicago time + 7 h, normalized."""
    ct = pd.to_datetime(ts_event, utc=True).dt.tz_convert(TRADE_TZ)
    return (ct + TRADE_DATE_SHIFT).dt.tz_localize(None).dt.normalize()


def roll_to_sessions(trade_dates: pd.Series, sessions) -> pd.Series:
    """Move dates that are not sessions to the next session.

    CME holiday trading (abbreviated Globex sessions on e.g. Independence Day, Labor
    Day, MLK Day) carries the NEXT trade date — there is no settlement on the holiday.
    ``sessions``: the root's trade dates (signed-off chain ∪ vendor-degraded days on
    which the exchange was open; exchange_calendars counts holiday Globex sessions as
    sessions, so it cannot be used directly).
    """
    s = pd.DatetimeIndex(sorted(set(pd.DatetimeIndex(sessions))))
    d = pd.DatetimeIndex(trade_dates)
    pos = s.searchsorted(d, side="left")
    pos = pos.clip(max=len(s) - 1)
    rolled = pd.Series(s[pos], index=trade_dates.index)
    return rolled.where(d <= s[-1], trade_dates)  # beyond the calendar: unchanged


def build_bars_with_anomalies(
    bars: pd.DataFrame, versions: pd.DataFrame, sessions_by_root: dict | None = None
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Contract-keyed bars + anomaly log.

    ``bars``: DBN ohlcv frame (index ts_event, columns instrument_id, open, high, low,
    close, volume). ``versions``: ``identity_versions(definitions)``.
    Anomalies: ``duplicate_bar`` (same id + minute with different values; first
    kept), ``weekend_session``, ``unmapped_instrument`` and non-futures identities.
    """
    empty = pd.DataFrame(columns=list(ANOMALY_COLUMNS))
    if bars.empty:
        return pd.DataFrame(columns=list(BAR_COLUMNS)), empty
    b = bars.reset_index()
    if "ts_event" not in b.columns:
        b = b.rename(columns={b.columns[0]: "ts_event"})
    b = b[["ts_event", "instrument_id", "open", "high", "low", "close", "volume"]]
    anomalies = []

    # identical repeats (one instrument reached through two continuous symbols) are
    # harmless; different values for the same id + minute are not
    b = b.drop_duplicates()
    dup = b.duplicated(["instrument_id", "ts_event"], keep="first")
    if dup.any():
        anomalies.append(
            _bar_anomalies(
                b[dup],
                "duplicate_bar",
                "same instrument and minute, different values; first kept",
            )
        )
        b = b[~dup]

    b["trade_date"] = trade_date(b["ts_event"])
    weekend = b["trade_date"].dt.dayofweek >= 5
    if weekend.any():
        anomalies.append(
            _bar_anomalies(
                b[weekend], "weekend_session", "trade date on a weekend; excluded"
            )
        )
        b = b[~weekend]

    # resolve each (instrument_id, trade_date) once, then broadcast to the bars
    keys = (
        b[["instrument_id", "trade_date"]]
        .drop_duplicates()
        .rename(columns={"trade_date": "session_date"})
    )
    ident, id_anom = attach_identity(keys, versions)
    if len(id_anom):
        anomalies.append(id_anom)
    ident = ident[ident["instrument_class"] == "F"]
    ident = ident.rename(columns={"session_date": "trade_date", "asset": "root"})[
        ["instrument_id", "trade_date", "root", "raw_symbol", "expiration"]
    ]
    out = b.merge(ident, on=["instrument_id", "trade_date"], how="inner")
    if sessions_by_root:
        for root, idx in out.groupby("root").groups.items():
            if root in sessions_by_root:
                out.loc[idx, "trade_date"] = roll_to_sessions(
                    out.loc[idx, "trade_date"], sessions_by_root[root]
                ).to_numpy()
    out = out[list(BAR_COLUMNS)].sort_values(
        ["root", "raw_symbol", "ts_event"], kind="mergesort"
    )
    anom = (
        pd.concat([a for a in anomalies if len(a)], ignore_index=True)
        if anomalies
        else empty
    )
    return out.reset_index(drop=True), anom


def _bar_anomalies(frame: pd.DataFrame, kind: str, detail: str) -> pd.DataFrame:
    a = frame.assign(
        stat_type=float("nan"),
        session_date=frame.get("trade_date"),
        ts_recv=frame["ts_event"],
        price=frame["close"],
        quantity=frame["volume"],
    )
    return _anomalies(a, kind, detail)


__all__ = [
    "BAR_COLUMNS",
    "build_bars_with_anomalies",
    "identity_versions",
    "roll_to_sessions",
    "trade_date",
]
