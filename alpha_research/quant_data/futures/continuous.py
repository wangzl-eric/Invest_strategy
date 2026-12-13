"""Continuous futures series and roll table from the point-in-time chain (WP-1.3a).

Input is the lake chain read with ``pit=True``: every row is keyed by ``date``,
the exchange-local day its value became *known*, with the session it describes
in ``reference_date``. Two views are read (:func:`load_chain`): settles anchored
on the settle, and open interest / cleared volume anchored on their own
availability — they publish the next UTC day, so in the settle-anchored view
they are masked.

On each availability date the builder sees, per contract, the newest settle and
the newest OI / volume known by then (an as-of view; a late row for an older
session never overwrites a newer one). The latest session known that day is the
*current session*; a contract is **live** when its settle belongs to it.

Roll rule (per root, from ``contracts.yaml``):

* Only active months are held (FUT-KI-4: serial GC/SI/SR3 months sit at rank 0
  with almost no OI).
* Roll from the held contract to the next live active month when the next one's
  OI (or volume, ``roll_on``) exceeds the held one's — reason ``open_interest`` /
  ``volume`` — or when the session reaches the soft deadline, ``roll_days``
  business days before the roll anchor (last trade, or first notice for physical
  delivery) — reason ``deadline``. Both legs must be live, so the roll gap is
  measured within one session.
* Never hold a contract on its last trading session: from the session before it
  the roll is forced, to a non-active month if no active one is live — reason
  ``expiry``. This sidesteps FUT-KI-3 (NaN equity-index settles on expiry day).
* Rolls execute at the settle of the current session and are irreversible.

Outputs, indexed by availability ``date`` (what a reader saw on that day):

* ``unadjusted`` — the held contract's settle (the new contract's on a roll date).
* ``panama`` — additive back-adjustment: earlier history is shifted by each later
  roll gap, so ``panama.diff()`` is the held contract's settle change.
* ``ratio`` — multiplicative back-adjustment: ``ratio.pct_change()`` is the held
  contract's return; NaN before a roll at a non-positive price.

Back-adjusted *levels* change when a later roll happens; their differences
(Panama) and returns (ratio) do not, so only translation- or scale-invariant
transforms of them are point-in-time safe.

**The availability index is not a trading calendar** (G111). Friday's final settle usually
comes out on Sunday afternoon, so Friday's row is dated Sunday; and a day that brings only
another contract's settle repeats the held contract's session with a change of exactly 0.
Daily returns, volatility windows and month ends need :func:`by_session`: the same history,
one row per session, dated on the session.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

import numpy as np
import pandas as pd

from alpha_research.quant_data.connectors.databento_futures import SETTLE_TZ
from alpha_research.quant_data.futures.spec import (
    BDAY,
    ContractSpec,
    contract_id,
    contract_month,
    get_spec,
    parse_symbol,
)
from alpha_research.quant_data.lake import get_futures_chain
from alpha_research.quant_data.qconfig import QuantDataSettings

log = logging.getLogger(__name__)

PRICE_COLUMNS = ("raw_symbol", "expiration", "settle")
LIQUIDITY_COLUMNS = ("raw_symbol", "expiration", "open_interest", "cleared_volume")
ROLL_REASONS = ("start", "open_interest", "volume", "deadline", "expiry")
TRIGGER_COLUMN = {"open_interest": "open_interest", "volume": "cleared_volume"}
ROLL_COLUMNS = [
    "date",
    "reference_date",
    "from_contract",
    "to_contract",
    "from_settle",
    "to_settle",
    "from_trigger",
    "to_trigger",
    "reason",
]


@dataclass(frozen=True)
class ContinuousSeries:
    root: str
    series: pd.DataFrame
    rolls: pd.DataFrame


def load_chain(
    root: str,
    start: str | pd.Timestamp,
    end: Optional[str | pd.Timestamp] = None,
    *,
    settings: QuantDataSettings | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """PIT price view (settle-anchored) and liquidity view (OI-anchored) of one root.

    The chain is read from the lake universe the root's spec names (``cme``,
    ``cme_ext`` or ``cme_fx``).
    """
    universe = get_spec(root).lake_universe
    prices = get_futures_chain(
        [root],
        start,
        end,
        columns=list(PRICE_COLUMNS),
        universe=universe,
        settings=settings,
    )
    liquidity = get_futures_chain(
        [root],
        start,
        end,
        columns=list(LIQUIDITY_COLUMNS),
        pit_anchor="open_interest",
        universe=universe,
        settings=settings,
    )
    return prices, liquidity


def label_contracts(frame: pd.DataFrame) -> pd.DataFrame:
    """Add ``contract`` (``ESH2017``): raw symbols recycle every decade."""
    pairs = frame[["raw_symbol", "expiration"]].drop_duplicates()
    pairs["contract"] = [
        contract_id(s, e) for s, e in zip(pairs["raw_symbol"], pairs["expiration"])
    ]
    return frame.merge(pairs, on=["raw_symbol", "expiration"], how="left")


def asof_panel(
    frame: pd.DataFrame, value: str, dates: pd.DatetimeIndex
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """``date × contract`` panels of the newest known ``value`` and its session.

    Only rows with ``date`` ≤ each output date contribute, so the panel at *t*
    is unchanged when later rows are removed.
    """
    f = frame.dropna(subset=[value]).sort_values(["contract", "date", "reference_date"])
    newest = f.groupby("contract")["reference_date"].cummax()
    f = f[f["reference_date"] >= newest].drop_duplicates(
        ["date", "contract"], keep="last"
    )
    index = pd.DatetimeIndex(f["date"].unique()).union(dates)
    panels = []
    for col in (value, "reference_date"):
        wide = f.pivot(index="date", columns="contract", values=col)
        panels.append(wide.reindex(index).ffill().reindex(dates))
    return panels[0], panels[1]


def contract_table(prices: pd.DataFrame, spec: ContractSpec) -> pd.DataFrame:
    """One row per contract, ordered by expiry: activity and roll deadlines."""
    last = prices.sort_values("date").drop_duplicates("contract", keep="last")
    rows = {}
    for contract, symbol, expiration in zip(
        last["contract"], last["raw_symbol"], last["expiration"]
    ):
        expiry = expiration.tz_convert(SETTLE_TZ).tz_localize(None).normalize()
        year, month = contract_month(symbol, expiration)
        last_hold = expiry - BDAY
        rows[contract] = {
            "expiry": expiry,
            "active": spec.is_active(parse_symbol(symbol)[1]),
            "last_hold": last_hold,
            "deadline": min(
                spec.roll_deadline(year, month, last_trade=expiry), last_hold
            ),
        }
    return pd.DataFrame.from_dict(rows, orient="index").sort_values("expiry")


def build_continuous(
    prices: pd.DataFrame, liquidity: pd.DataFrame, spec: ContractSpec
) -> ContinuousSeries:
    """Continuous series + roll table for one root from its two PIT chain views."""
    if spec.data_start is not None:
        prices = prices[prices["reference_date"] >= spec.data_start]
        liquidity = liquidity[liquidity["reference_date"] >= spec.data_start]
    prices = prices.dropna(subset=["settle"])
    if prices.empty:
        raise ValueError(f"{spec.root}: no settles to build a continuous series from")
    prices, liquidity = label_contracts(prices), label_contracts(liquidity)
    dates = pd.DatetimeIndex(sorted(prices["date"].unique()), name="date")
    contracts = contract_table(prices, spec)
    order = list(contracts.index)

    settle, session = (
        p.reindex(columns=order) for p in asof_panel(prices, "settle", dates)
    )
    trigger = asof_panel(liquidity, TRIGGER_COLUMN[spec.roll_on], dates)[0].reindex(
        columns=order
    )
    current = session.max(axis=1)
    expiry = contracts["expiry"].to_numpy()
    live = (
        session.eq(current, axis=0) & (expiry[None, :] > current.to_numpy()[:, None])
    ).to_numpy()
    px = settle.to_numpy(float, na_value=np.nan)
    trig = trigger.to_numpy(float, na_value=np.nan)
    active = contracts["active"].to_numpy(bool)
    deadline = contracts["deadline"].to_numpy()
    last_hold = contracts["last_hold"].to_numpy()

    def successor(i: int, held: int, active_only: bool) -> Optional[int]:
        for j in range(held + 1, len(order)):
            if live[i, j] and (active[j] or not active_only):
                return j
        return None

    held: Optional[int] = None
    rows, rolls = [], []
    for i, day in enumerate(dates):
        sess = current.iloc[i].to_datetime64()
        reason, to = None, None
        if held is None:
            first = [
                j
                for j in range(len(order))
                if live[i, j] and active[j] and deadline[j] > sess
            ]
            reason, to = ("start", first[0]) if first else (None, None)
        else:
            to = successor(i, held, active_only=True)
            if to is not None and live[i, held]:
                if trig[i, to] > trig[i, held]:
                    reason = spec.roll_on
                elif sess >= deadline[held]:
                    reason = "deadline"
            if reason is None and sess >= last_hold[held]:
                to = to if to is not None else successor(i, held, active_only=False)
                reason = "expiry" if to is not None else None
        if reason is not None:
            rolls.append(
                {
                    "date": day,
                    "reference_date": current.iloc[i],
                    "from_contract": order[held] if held is not None else None,
                    "to_contract": order[to],
                    "from_settle": px[i, held] if held is not None else np.nan,
                    "to_settle": px[i, to],
                    "from_trigger": trig[i, held] if held is not None else np.nan,
                    "to_trigger": trig[i, to],
                    "reason": reason,
                }
            )
            held = to
        if held is not None:
            rows.append((day, session.iat[i, held], order[held], px[i, held]))

    series = pd.DataFrame(
        rows, columns=["date", "reference_date", "contract", "unadjusted"]
    ).set_index("date")
    roll_table = pd.DataFrame(rolls, columns=ROLL_COLUMNS)
    for col in ("from_contract", "to_contract"):
        # object dtype with a real None on the start roll, on every pandas version
        roll_table[col] = pd.Series([r[col] for r in rolls], dtype=object)
    _back_adjust(series, roll_table)
    log.info(
        "%s: %d sessions, %d rolls", spec.root, len(series), max(len(roll_table) - 1, 0)
    )
    return ContinuousSeries(root=spec.root, series=series, rolls=roll_table)


def _back_adjust(series: pd.DataFrame, rolls: pd.DataFrame) -> None:
    """Add ``panama`` and ``ratio`` columns: each roll adjusts the history before it."""
    switches = rolls[rolls["reason"] != "start"].set_index("date")
    gap = pd.Series(0.0, index=series.index)
    factor = pd.Series(1.0, index=series.index)
    gap[switches.index] = switches["to_settle"] - switches["from_settle"]
    positive = (switches["from_settle"] > 0) & (switches["to_settle"] > 0)
    factor[switches.index] = (switches["to_settle"] / switches["from_settle"]).where(
        positive
    )
    if not positive.all():
        log.warning(
            "ratio series is NaN before %d roll(s) at a non-positive price",
            int((~positive).sum()),
        )
    # Strictly-later sums / products: the roll on date r adjusts dates before r only.
    after_gap = np.append(np.cumsum(gap.to_numpy()[::-1])[::-1][1:], 0.0)
    after_factor = np.append(np.cumprod(factor.to_numpy()[::-1])[::-1][1:], 1.0)
    series["panama"] = series["unadjusted"] + after_gap
    series["ratio"] = series["unadjusted"] * after_factor


def by_session(cs: ContinuousSeries) -> ContinuousSeries:
    """The same held-contract history with one row per session, dated on the session.

    Two things go (44 roots to 2025-09-30): the 20% of rows dated on a weekend move to the
    session they describe, and the 0.9% that repeat a session (all with a change of 0) are
    dropped. ``available`` keeps the day the session's settle was first known; a roll is
    dated on the session whose settles it uses.

    Still point in time for a decision taken after session *t* and traded at the next one:
    of 162,163 held settles, all but one were out before the next ETF open. A session on
    which the held contract has no settle, or gets it only after the next session's, has no
    row; the next change then spans both.
    """
    s = cs.series
    if "available" in s.columns:  # already one row per session
        return cs
    available = s.index.to_series().groupby(s["reference_date"].to_numpy()).first()
    series = s.drop_duplicates("reference_date", keep="last")
    series = series.set_index(pd.DatetimeIndex(series["reference_date"], name="date"))
    series["available"] = available.reindex(series.index)
    rolls = cs.rolls.assign(date=cs.rolls["reference_date"])
    if rolls["date"].duplicated().any():
        raise ValueError(f"{cs.root}: two rolls within one session")
    return ContinuousSeries(root=cs.root, series=series, rolls=rolls)


def continuous(
    root: str,
    start: str | pd.Timestamp = "2010-01-01",
    end: Optional[str | pd.Timestamp] = None,
    *,
    settings: QuantDataSettings | None = None,
) -> ContinuousSeries:
    """Read one root from the lake (PIT) and build its continuous series."""
    prices, liquidity = load_chain(root, start, end, settings=settings)
    return build_continuous(prices, liquidity, get_spec(root))


__all__ = [
    "ContinuousSeries",
    "ROLL_REASONS",
    "asof_panel",
    "build_continuous",
    "by_session",
    "continuous",
    "contract_table",
    "label_contracts",
    "load_chain",
]
