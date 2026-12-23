"""FRED series -> observations with a point-in-time availability timestamp.

FRED dates each observation by its reference period (CPI for January is dated
01-01). The lake keeps that date and adds ``value_available_at``: the reference
date moved by ``quant_data.pit.available_dates`` (the series' publication lag, or
its weekly release rule for H.10 and H.4.1), at 09:00 ET. A series that is not in
``PUBLICATION_LAG_DAYS`` is refused — the lake never falls back to a guessed lag.

Values are FRED's latest vintage: later revisions of monthly / quarterly data
are visible on the original availability date (the residual look-ahead of a
lag-based PIT layer; ALFRED vintages would remove it).
"""

from __future__ import annotations

import os
from typing import Any, Optional

import numpy as np
import pandas as pd

from alpha_research.quant_data.pit import (
    PUBLICATION_LAG_DAYS,
    available_dates,
    release_rule,
)

ET = "America/New_York"
AVAIL_TIME = "09:00"
COLUMNS = ("date", "value", "value_available_at")
_INFO_FIELDS = ("title", "frequency", "units", "seasonal_adjustment", "last_updated")


def lag_days(series_id: str) -> int:
    """The registered lag; for a weekly release rule, its longest wait."""
    if series_id not in PUBLICATION_LAG_DAYS:
        raise KeyError(
            f"{series_id}: no publication lag in quant_data.pit.PUBLICATION_LAG_DAYS"
        )
    rule = release_rule(series_id)
    return rule.max_days if rule else PUBLICATION_LAG_DAYS[series_id]


def release_name(series_id: str) -> str:
    """Name of the weekly release that dates the series ("" for a fixed lag)."""
    rule = release_rule(series_id)
    return rule.name if rule else ""


def fetch_series(
    series_id: str, api_key: Optional[str] = None
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Full history of one series (as received, '.' rows dropped) + metadata."""
    from fredapi import Fred

    if api_key is None:
        from core.config import settings

        api_key = settings.market_data.fred_api_key or os.getenv("FRED_API_KEY", "")
    fred = Fred(api_key=api_key)
    raw = fred.get_series(series_id)
    info = fred.get_series_info(series_id)
    obs = pd.DataFrame({"date": pd.to_datetime(raw.index), "value": raw.to_numpy()})
    meta = {k: str(info.get(k, "")) for k in _INFO_FIELDS}
    meta["observation_start"] = str(pd.Timestamp(info["observation_start"]).date())
    meta["missing_dropped"] = int(obs["value"].isna().sum())
    obs = obs.dropna(subset=["value"]).reset_index(drop=True)
    return obs, meta


def with_availability(obs: pd.DataFrame, series_id: str) -> pd.DataFrame:
    """Observations + ``value_available_at`` (UTC)."""
    lag_days(series_id)  # refuse an unregistered series
    out = obs[["date", "value"]].sort_values("date").reset_index(drop=True)
    local = available_dates(series_id, out["date"]).strftime("%Y-%m-%d")
    out["value_available_at"] = (
        pd.to_datetime(local + f" {AVAIL_TIME}").tz_localize(ET).tz_convert("UTC")
    )
    return out


def revisions(previous: pd.DataFrame, current: pd.DataFrame) -> dict[str, Any]:
    """Observations FRED changed or removed since the previous snapshot."""
    a = previous.set_index("date")["value"]
    b = current.set_index("date")["value"]
    common = a.index.intersection(b.index)
    changed = ~np.isclose(a.loc[common], b.loc[common], rtol=1e-9, atol=1e-12)
    gone = a.index.difference(b.index)
    return {
        "revised": int(changed.sum()),
        "deleted": len(gone),
        "sample": [str(d.date()) for d in common[changed][:20]]
        + [f"{d.date()} deleted" for d in gone[:5]],
    }
