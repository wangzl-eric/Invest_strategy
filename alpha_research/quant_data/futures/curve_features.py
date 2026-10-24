"""Point-in-time curve features from the futures chain (WP-1.3b).

Each row is keyed by availability ``date`` and describes the curve as known on
that day (the as-of view of :mod:`.continuous`); ``reference_date`` is the
session it describes. A contract is **eligible** when it settled in that
session at a positive price and is not past its roll deadline (no contracts in
delivery or on expiry day — FUT-KI-3).

Legs, in expiry order:

* ``front`` — the nearest eligible *active* month (FUT-KI-4: an illiquid serial
  month at rank 0 is never the front).
* ``next`` / ``third`` — the next active month after the previous leg; when none
  is in the chain (depth-4 metals), the next listed month instead. Such serial
  legs are counted in ``serial_legs``.
* ``far`` — the furthest eligible active month within ``horizon_days`` of the
  front's expiry (``next`` when there is none).

Tenors ``T`` are calendar days from the session to expiry. Features, annualised,
positive = backwardation (a long position rolls up the curve):

* ``carry``      = (ln F_front − ln F_next) · 365 / (T_next − T_front) —
  Koijen et al. (2018) carry, log form.
* ``slope``      = the same between ``front`` and ``far``.
* ``curvature``  = carry(front, next) − carry(next, third): positive when the
  front segment is more backwardated than the one behind it.
* ``roll_yield`` — *realised*: Σ ln(from_settle / to_settle) over the rolls of
  the continuous series in the trailing 365 days — the part of its return that
  came from rolling (excess return = price change + roll yield). NaN for the
  first year.

For the IMM-index roots (ZQ, SR3; price = 100 − rate) these are returns on the
index price. A root with a 2-deep chain (ES, NQ, RTY, ZN) has no ``third``, so no
curvature, and ``slope`` equals ``carry``.
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

from alpha_research.quant_data.futures.continuous import (
    asof_panel,
    build_continuous,
    contract_table,
    label_contracts,
    load_chain,
)
from alpha_research.quant_data.futures.spec import ContractSpec, get_spec
from alpha_research.quant_data.qconfig import QuantDataSettings

LEGS = ("front", "next", "third", "far")
FEATURES = ("carry", "slope", "curvature", "roll_yield")
COLUMNS = [
    "reference_date",
    *LEGS,
    *(f"tenor_{leg}" for leg in LEGS),
    "serial_legs",
    *FEATURES,
]


def _carry(
    lnf: np.ndarray, tenor: np.ndarray, a: Optional[int], b: Optional[int]
) -> float:
    if a is None or b is None:
        return np.nan
    return (lnf[a] - lnf[b]) * 365.0 / (tenor[b] - tenor[a])


def _following(
    eligible: np.ndarray, active: np.ndarray, j: Optional[int]
) -> Optional[int]:
    """Next active month after position ``j``, else the next listed one."""
    if j is None:
        return None
    later = eligible[eligible > j]
    act = later[active[later]]
    if len(act):
        return int(act[0])
    return int(later[0]) if len(later) else None


def curve_features(
    prices: pd.DataFrame,
    liquidity: pd.DataFrame,
    spec: ContractSpec,
    *,
    horizon_days: int = 365,
) -> pd.DataFrame:
    """Curve legs and features per availability date from the two PIT chain views."""
    rolls = build_continuous(prices, liquidity, spec).rolls
    if spec.data_start is not None:
        prices = prices[prices["reference_date"] >= spec.data_start]
    prices = label_contracts(prices.dropna(subset=["settle"]))
    dates = pd.DatetimeIndex(sorted(prices["date"].unique()), name="date")
    contracts = contract_table(prices, spec)
    order = np.array(contracts.index)

    settle, session = (
        p.reindex(columns=order) for p in asof_panel(prices, "settle", dates)
    )
    current = session.max(axis=1)
    px = settle.to_numpy(float, na_value=np.nan)
    now = current.to_numpy()[:, None]
    deadline = contracts["deadline"].to_numpy()[None, :]
    eligible = (session.to_numpy() == now) & (px > 0) & (deadline > now)
    tenors = (contracts["expiry"].to_numpy()[None, :] - now) / np.timedelta64(1, "D")
    active = contracts["active"].to_numpy(bool)

    rows = []
    for i in range(len(dates)):
        elig = np.flatnonzero(eligible[i])
        tenor, row = tenors[i], {"reference_date": current.iloc[i]}
        if not active[elig].any():
            rows.append(row)
            continue
        lnf = np.log(np.where(eligible[i], px[i], np.nan))
        front = int(elig[active[elig]][0])
        nxt = _following(elig, active, front)
        third = _following(elig, active, nxt)
        within = elig[active[elig] & (elig > front)]
        within = within[tenor[within] <= tenor[front] + horizon_days]
        far = int(within[-1]) if len(within) else nxt
        legs = dict(zip(LEGS, (front, nxt, third, far)))
        for leg, j in legs.items():
            row[leg] = order[j] if j is not None else None
            row[f"tenor_{leg}"] = tenor[j] if j is not None else np.nan
        row["serial_legs"] = sum(
            not active[j] for j in {nxt, third, far} if j is not None
        )
        row["carry"] = _carry(lnf, tenor, front, nxt)
        row["slope"] = _carry(lnf, tenor, front, far)
        row["curvature"] = row["carry"] - _carry(lnf, tenor, nxt, third)
        rows.append(row)

    out = pd.DataFrame(rows, index=dates).reindex(columns=COLUMNS)
    out["roll_yield"] = _realised_roll_yield(rolls, dates)
    return out


def _realised_roll_yield(rolls: pd.DataFrame, dates: pd.DatetimeIndex) -> pd.Series:
    """Trailing-365-day Σ ln(from / to) over the continuous series' rolls."""
    switches = rolls[rolls["reason"] != "start"]
    positive = (switches["from_settle"] > 0) & (switches["to_settle"] > 0)
    ratio = (switches["from_settle"] / switches["to_settle"]).where(positive, 1.0)
    daily = pd.Series(0.0, index=dates)
    daily[switches["date"].to_numpy()] = np.log(ratio.to_numpy(float))
    out = daily.rolling("365D").sum()
    start = rolls["date"].iloc[0] if len(rolls) else dates[0]
    return out.where(dates >= start + pd.Timedelta(days=365))


def futures_curve(
    root: str,
    start: str | pd.Timestamp = "2010-01-01",
    end: Optional[str | pd.Timestamp] = None,
    *,
    horizon_days: int = 365,
    settings: QuantDataSettings | None = None,
) -> pd.DataFrame:
    """Read one root from the lake (PIT) and compute its curve features."""
    prices, liquidity = load_chain(root, start, end, settings=settings)
    return curve_features(prices, liquidity, get_spec(root), horizon_days=horizon_days)


__all__ = ["COLUMNS", "curve_features", "futures_curve"]
