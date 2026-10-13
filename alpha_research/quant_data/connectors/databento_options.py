"""Databento CME options-on-futures chain — daily settles per strike (GLBX.MDP3).

One row per (session_date, option): settlement, OI, cleared volume plus the
contract terms (underlying future, call/put, strike, expiration). CME publishes
a settle for every listed strike with OI or volume, so a session's rows form a
full implied-vol surface (e.g. ``ES.OPT`` → SPX surface; note ES.OPT holds the
quarterly expiries only — monthly/weekly expiries live under EW, EW1–4, E1A…).

Record hygiene and point-in-time rules are shared with the futures connector
(``clean_statistics``): ts_ref-regression exclusion, deletes applied, final
conflicts flagged, sentinels converted, ``*_available_at`` on every value.
"""

from __future__ import annotations

import pandas as pd

from alpha_research.quant_data.connectors.databento_futures import (
    KEPT_STAT_TYPES,
    STAT_COLUMNS,
    _anomalies,
    attach_identity,
    identity_versions,
    normalize_statistics_with_anomalies,
)

OPTION_CHAIN_COLUMNS: tuple[str, ...] = (
    "session_date",
    "asset",
    "raw_symbol",
    "instrument_id",
    "underlying",
    "underlying_id",
    "option_type",
    "strike",
    "expiration",
    "settle",
    "settle_final",
    "settle_conflict",
    "settle_theoretical",
    "settle_legacy",
    "settle_available_at",
    "open_interest",
    "open_interest_available_at",
    "cleared_volume",
    "cleared_volume_available_at",
)

_DEF_COLS = [
    "instrument_id",
    "raw_symbol",
    "asset",
    "underlying",
    "underlying_id",
    "instrument_class",
    "strike_price",
    "expiration",
    "activation",
]


def reduce_statistics(stats: pd.DataFrame) -> pd.DataFrame:
    """Keep only settle / OI / volume records and the columns we need (index = ts_recv)."""
    if stats.empty:
        return stats
    return stats.loc[stats["stat_type"].isin(KEPT_STAT_TYPES), STAT_COLUMNS]


def reduce_definitions(defs: pd.DataFrame) -> pd.DataFrame:
    """One row per definition version, **all classes**, at its FIRST receipt
    (index = ts_recv): identity assignment is point in time on first receipt.

    Spreads (T/M) are kept on purpose: a recycled id's non-option periods must
    resolve to their own identity instead of looking unmapped.
    """
    if defs.empty:
        return pd.DataFrame(columns=_DEF_COLS)
    cols = [c for c in _DEF_COLS if c in defs.columns]
    d = defs[cols].sort_index(kind="mergesort")
    keep = (
        ~d.reset_index(drop=True)
        .duplicated(
            ["instrument_id", "raw_symbol", "expiration", "strike_price"], keep="first"
        )
        .to_numpy()
    )
    return d[keep]


def build_option_chain_with_anomalies(
    stats: pd.DataFrame, defs: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame]:
    daily, anom = normalize_statistics_with_anomalies(stats)
    versions = identity_versions(reduce_definitions(defs))
    if daily.empty or versions.empty:
        return pd.DataFrame(columns=list(OPTION_CHAIN_COLUMNS)), anom
    chain, id_anom = attach_identity(daily, versions)
    if len(id_anom):
        anom = id_anom if anom.empty else pd.concat([anom, id_anom], ignore_index=True)
    chain = chain[
        chain["instrument_class"].isin(["C", "P"]) & chain["settle"].notna()
    ].copy()
    chain = chain.rename(
        columns={"instrument_class": "option_type", "strike_price": "strike"}
    )
    # A call and a put on the same underlying / expiry / strike cannot both settle at
    # 0 (C − P = discounted F − K). Seen in ES options 2011-09-16: strike-250 call and
    # put both 0.00 with the future at 1211 — placeholders, not prices.
    pair_key = ["session_date", "underlying", "expiration", "strike"]
    zero = chain["settle"] == 0
    both_zero = zero & zero.groupby([chain[k] for k in pair_key]).transform("sum").ge(2)
    if both_zero.any():
        z = chain[both_zero].assign(
            stat_type=3,
            ts_recv=chain.loc[both_zero, "settle_available_at"],
            price=0.0,
            quantity=float("nan"),
        )
        zp = _anomalies(
            z,
            "zero_pair_placeholder",
            "call and put at the same strike both 0.00; dropped",
        )
        anom = zp if anom.empty else pd.concat([anom, zp], ignore_index=True)
        chain = chain[~both_zero]
    for c in ("open_interest", "cleared_volume"):
        chain[c] = chain[c].astype("Int64")
    for c in ("settle_final", "settle_conflict", "settle_theoretical", "settle_legacy"):
        chain[c] = chain[c].astype("boolean")
    chain = chain.sort_values(
        ["session_date", "expiration", "option_type", "strike"]
    ).reset_index(drop=True)
    return chain[list(OPTION_CHAIN_COLUMNS)], anom


def build_option_chain(stats: pd.DataFrame, defs: pd.DataFrame) -> pd.DataFrame:
    return build_option_chain_with_anomalies(stats, defs)[0]
