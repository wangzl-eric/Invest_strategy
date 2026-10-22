"""Synthetic CME chains for the futures tests (WP-1.3) — never the real lake.

Rows mimic ``databento/futures_chain/cme/1d``: one row per (session, contract)
with ``*_available_at`` stamps. A settle is known on its session at 22:00 UTC
(Friday's on Sunday 18:00 UTC, as in the real chain); open interest and cleared
volume publish on the next business day at 13:30 UTC.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Mapping, Optional

import numpy as np
import pandas as pd

from alpha_research.quant_data.futures.spec import BDAY
from alpha_research.quant_data.lake import apply_availability
from alpha_research.quant_data.qconfig import QuantDataSettings

#: ``(symbol, session index) -> value``; ``None`` = contract not listed that session.
Value = Callable[[str, int], Optional[float]]


def sessions(start: str, end: str) -> pd.DatetimeIndex:
    return pd.date_range(start, end, freq=BDAY)


def _at(day: pd.Timestamp, hhmm: str) -> pd.Timestamp:
    return pd.Timestamp(f"{day.date()} {hhmm}", tz="UTC")


def raw_chain(
    contracts: Mapping[str, str],
    days: pd.DatetimeIndex,
    settle: Value,
    oi: Value,
) -> pd.DataFrame:
    """Session-keyed chain (the lake's ``pit=False`` shape); volume = OI / 2."""
    rows = []
    for k, day in enumerate(days):
        for symbol, expiration in contracts.items():
            exp = pd.Timestamp(expiration, tz="UTC")
            px = settle(symbol, k)
            if px is None or day > exp.tz_localize(None).normalize():
                continue
            o = oi(symbol, k)
            known = (
                _at(day + pd.Timedelta(days=2), "18:00")
                if day.weekday() == 4
                else _at(day, "22:00")
            )
            liq_at = _at(day + BDAY, "13:30")
            rows.append(
                {
                    "session_date": day,
                    "raw_symbol": symbol,
                    "expiration": exp,
                    "settle": px,
                    "settle_available_at": pd.NaT if np.isnan(px) else known,
                    "open_interest": o,
                    "open_interest_available_at": pd.NaT
                    if o is None or np.isnan(o)
                    else liq_at,
                    "cleared_volume": None if o is None or np.isnan(o) else o / 2,
                    "cleared_volume_available_at": liq_at,
                }
            )
    df = pd.DataFrame(rows)
    df["settle_available_at"] = pd.to_datetime(df["settle_available_at"], utc=True)
    df["open_interest_available_at"] = pd.to_datetime(
        df["open_interest_available_at"], utc=True
    )
    df["open_interest"] = df["open_interest"].astype(float)
    df["cleared_volume"] = df["cleared_volume"].astype(float)
    df["rank"] = (
        df.groupby("session_date")["expiration"].rank(method="first").astype(int) - 1
    )
    return df


def pit_views(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """What ``get_futures_chain(pit=True)`` returns: settle- and OI-anchored views."""
    return (
        apply_availability(raw, anchor="settle"),
        apply_availability(raw, anchor="open_interest"),
    )


def truncate(frame: pd.DataFrame, t: str | pd.Timestamp) -> pd.DataFrame:
    """Drop every row not yet available on ``t``."""
    return frame[frame["date"] <= pd.Timestamp(t)]


def write_lake(base: Path, root: str, raw: pd.DataFrame) -> QuantDataSettings:
    path = (
        base / "clean" / "databento" / "futures_chain" / "cme" / "1d" / f"root={root}"
    )
    path.mkdir(parents=True, exist_ok=True)
    raw.to_parquet(path / "part-000.parquet", index=False)
    return QuantDataSettings(
        data_lake_root=base,
        meta_db_url="sqlite:///:memory:",
        duckdb_path=base / "research.duckdb",
    )


def walk(n: int, *, seed: int, start: int, step: int) -> np.ndarray:
    """Deterministic integer random walk (in ticks)."""
    return start + np.cumsum(
        np.random.default_rng(seed).integers(-step, step + 1, size=n)
    )


# --- Scenarios ---------------------------------------------------------------------

ES_CONTRACTS = {
    "ESH4": "2024-03-15 13:30",
    "ESM4": "2024-06-21 13:30",
    "ESU4": "2024-09-20 13:30",
}


def es_chain(*, crossover: bool = True) -> pd.DataFrame:
    """ES around the March 2024 roll, depth 2 (ESU4 lists once ESH4 has expired).

    OI crosses on session 2024-03-08 (Fri); that OI publishes Monday 03-11.
    ESH4's expiry-day settle is NaN (FUT-KI-3).
    """
    days = sessions("2024-02-26", "2024-03-28")
    ticks = walk(len(days), seed=7, start=20_000, step=40)
    offset = {"ESH4": 0, "ESM4": 240, "ESU4": 480}

    def settle(symbol: str, k: int) -> Optional[float]:
        if symbol == "ESU4" and days[k] <= pd.Timestamp("2024-03-15"):
            return None
        if symbol == "ESH4" and days[k] == pd.Timestamp("2024-03-15"):
            return np.nan
        return (ticks[k] + offset[symbol]) * 0.25

    def oi(symbol: str, k: int) -> Optional[float]:
        if symbol == "ESH4":
            return (
                np.nan
                if days[k] == pd.Timestamp("2024-03-15")
                else 2_000_000 - 100_000 * k
            )
        if symbol == "ESM4":
            return 400_000 + 100_000 * k if crossover else 100_000.0
        return 10_000.0

    return raw_chain(ES_CONTRACTS, days, settle, oi)


CL_CONTRACTS = {
    "CLH4": "2024-02-20 19:30",
    "CLJ4": "2024-03-20 18:30",
    "CLK4": "2024-04-22 18:30",
    "CLM4": "2024-05-21 18:30",
    "CLN4": "2024-06-20 18:30",
    "CLQ4": "2024-07-22 18:30",
}


def cl_chain() -> pd.DataFrame:
    """CL Feb–May 2024, depth 4, backwardated; OI peaks ~25 sessions before expiry."""
    days = sessions("2024-02-01", "2024-05-10")
    cents = walk(len(days), seed=11, start=7_800, step=150)
    symbols = list(CL_CONTRACTS)
    expiry = {s: pd.Timestamp(e).normalize() for s, e in CL_CONTRACTS.items()}

    def settle(symbol: str, k: int) -> Optional[float]:
        if symbol not in [s for s in symbols if expiry[s] >= days[k]][:4]:
            return None
        return (cents[k] - 35 * symbols.index(symbol)) / 100

    def oi(symbol: str, k: int) -> Optional[float]:
        to_expiry = len(pd.date_range(days[k], expiry[symbol], freq=BDAY))
        return float(max(1_000, 1_000_000 - 40_000 * abs(to_expiry - 25)))

    return raw_chain(CL_CONTRACTS, days, settle, oi)


GC_CONTRACTS = {
    "GCH4": "2024-03-26 17:30",  # serial
    "GCJ4": "2024-04-26 17:30",
    "GCK4": "2024-05-29 17:30",  # serial
    "GCM4": "2024-06-26 17:30",
}


def gc_chain() -> pd.DataFrame:
    """GC Feb–Apr 2024 with serial months at rank 0 / 2 (FUT-KI-4).

    GCH4 is the nearest contract but carries OI 15; GCK4 has an OI spike above
    GCJ4 on 2024-02-23 that an active-months-only rule must ignore.
    """
    days = sessions("2024-02-20", "2024-04-30")
    ticks = walk(len(days), seed=3, start=20_300, step=60)
    offset = {"GCH4": 0, "GCJ4": 90, "GCK4": 180, "GCM4": 270}

    def settle(symbol: str, k: int) -> Optional[float]:
        return (ticks[k] + offset[symbol]) / 10

    def oi(symbol: str, k: int) -> Optional[float]:
        if symbol == "GCH4":
            return 15.0
        if symbol == "GCK4":
            return 500_000.0 if days[k] == pd.Timestamp("2024-02-23") else 2_000.0
        if symbol == "GCJ4":
            return float(max(1_000, 400_000 - 15_000 * k))
        return float(100_000 + 15_000 * k)

    return raw_chain(GC_CONTRACTS, days, settle, oi)
