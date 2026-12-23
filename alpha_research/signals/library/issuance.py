"""Treasury issuance mix vs the Fed's bid, by curve sector (IDEA-005, 2026-11-04).

The card (issuance-mix-taper-sector-loser): the sector that must absorb the most new
supply *without* the central bank's price-insensitive bid underperforms the rest of the
curve, independent of the level view. US transposition, one duration ETF per sector:

* supply ``S_b`` — public coupon issuance into sector ``b`` over the trailing window:
  the sum of announced offering amounts of the nominal auctions whose remaining term
  falls in ``b`` (``treasury_auctions.offering_amt``; the public issue across the whole
  history, SOMA add-ons excluded);
* Fed bid ``F_b`` — the change over the same window in the Fed's holdings in the
  matching H.4.1 remaining-maturity bucket (FRED ``TREAS1T5`` / ``TREAS5T10`` /
  ``TREAS10Y``, $mn). It includes securities ageing into the next-shorter bucket; the
  z-score below removes its steady part;
* private absorption share ``x_b = (S_b − F_b) / Σ_b S_b`` — issuance share minus
  purchase share, both as a share of total coupon issuance (so a near-zero or negative
  total Fed flow during QT cannot blow up the ratio);
* score ``−z_b``: ``x_b`` standardised against its own trailing history (sectors differ
  structurally in size, so only the abnormal share is information). The sector with the
  most abnormal private supply scores lowest.

PIT: auction amounts are keyed by the results date (16:00 ET), H.4.1 levels by their
availability date (``pit.available_dates``: Friday, Saturday after a Thursday holiday); a
non-trading-day value lands on the next session. Every row t uses rows <= t only. Scores
are unshifted.
"""

from __future__ import annotations

from typing import Any, Dict

import pandas as pd

from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.registry import signal

FED_UNITS = 1e6  # H.4.1 levels are in $ millions, auction amounts in dollars


def _on_calendar_cumsum(
    values: pd.DataFrame, calendar: pd.DatetimeIndex
) -> pd.DataFrame:
    """Cumulative sums carried onto the trading calendar (late values roll forward)."""
    cum = values.fillna(0.0).sort_index().cumsum()
    return cum.reindex(calendar.union(cum.index)).ffill().reindex(calendar).fillna(0.0)


def _level_on_calendar(
    level: pd.Series, calendar: pd.DatetimeIndex, limit: int
) -> pd.Series:
    out = level.reindex(calendar.union(level.index)).ffill(limit=limit)
    return out.reindex(calendar)


def _mask_to_traded(scores: pd.DataFrame, bundle: SignalBundle) -> pd.DataFrame:
    px = bundle.etf("tr_index").reindex(index=scores.index, columns=scores.columns)
    return scores.where(px.notna())


_EXAMPLE = {
    "buckets": {
        "SPY": {"tenors": ["2Y"], "fed": "DTB3"},
        "TLT": {"tenors": ["10Y", "30Y"], "fed": "T10Y2Y"},
    },
    "window": 21,
    "z_window": 126,
    "z_min_periods": 63,
}


@signal(
    "issuance_private_absorption",
    inputs=("etf_bars", "treasury_auctions", "fred"),
    example_params=_EXAMPLE,
)
def issuance_private_absorption(
    bundle: SignalBundle, params: Dict[str, Any]
) -> pd.DataFrame:
    """Minus the z-scored private absorption share of each sector's new supply.

    ``buckets`` maps a target ETF to its auction ``tenors`` and its H.4.1 ``fed``
    series. ``window`` (sessions) sums supply and differences the Fed's holdings;
    ``z_window`` / ``z_min_periods`` standardise each sector against its own history.
    """
    cal = bundle.calendar
    window = int(params["window"])
    field = params.get("supply_field", "offering_amt")
    limit = int(params.get("fed_ffill_limit", 10))
    amounts = bundle.get("treasury_auctions", field)
    macro = bundle.macro()

    supply, fed = {}, {}
    for etf, spec in params["buckets"].items():
        cols = [t for t in spec["tenors"] if t in amounts.columns]
        cum = _on_calendar_cumsum(amounts.reindex(columns=cols), cal).sum(axis=1)
        supply[etf] = cum - cum.shift(window)
        held = _level_on_calendar(macro[spec["fed"]], cal, limit) * FED_UNITS
        fed[etf] = held - held.shift(window)
    supply, fed = pd.DataFrame(supply), pd.DataFrame(fed)

    total = supply.sum(axis=1, min_count=len(supply.columns))
    share = (supply - fed).div(total.where(total > 0), axis=0)
    roll = share.rolling(
        int(params["z_window"]), min_periods=int(params["z_min_periods"])
    )
    z = (share - roll.mean()) / roll.std()
    trace.record("supply", supply)
    trace.record("fed_change", fed)
    trace.record("private_share", share)
    return _mask_to_traded(-z, bundle)
