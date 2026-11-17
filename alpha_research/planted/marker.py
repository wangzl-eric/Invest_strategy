"""The one mark every simulated run carries (UP-8), and the guard the real stores apply.

Simulated runs are not research results. Every id the harness creates — signal ids,
condition ids, strategy ids, families and tickers — starts with :data:`SIM_PREFIX`, and
the three real stores refuse such ids:

* the signal ledger (``alpha_research.signals.ledger.SignalLedger.record``),
* the trial ledger (``alpha_research.review.ledger.TrialLedger.record``),
* the strategy pool (``alpha_research.pool.registry.PoolRegistry.register``).

The harness itself never hands them a real store (it builds an in-memory sandbox), so
the guard is the second lock, not the first. This module imports nothing so that the
stores can import it without a cycle.
"""

from __future__ import annotations

SIM_PREFIX = "sim_"  # ids: sim_planted_..., family sim_planted
SIM_TICKER_PREFIX = "SIM_"  # simulated instruments: SIM_SPY, SIM_TLT, ...
BANNER = (
    "SIMULATED DATA (UP-8 planted-signal harness). Not a research result: never "
    "a trial, never in the signal ledger, the trial ledger, the pool or the research index."
)


class SimulatedRunRefused(RuntimeError):
    """A simulated id reached a real ledger or the pool."""


def is_simulated(identifier: object) -> bool:
    """True for any id or ticker the planted-signal harness creates."""
    s = str(identifier or "")
    return s.lower().startswith(SIM_PREFIX) or s.upper().startswith(SIM_TICKER_PREFIX)


def refuse_simulated(store: str, *identifiers: object) -> None:
    """Raise when any identifier is simulated (called by the real stores)."""
    hits = [str(i) for i in identifiers if is_simulated(i)]
    if hits:
        raise SimulatedRunRefused(
            f"{store} refuses simulated ids {hits}: planted-signal runs (UP-8) never "
            "enter a real ledger or the pool"
        )


__all__ = [
    "BANNER",
    "SIM_PREFIX",
    "SIM_TICKER_PREFIX",
    "SimulatedRunRefused",
    "is_simulated",
    "refuse_simulated",
]
