"""Tradable-instrument registry (EXECUTION_PLAN v2, L0 / WP-0.1).

The owner may trade only instruments on a personal-trading compliance list.
That list is private: it lives **only locally** at
``<main checkout>/config/local/tradable_instruments.yaml`` (gitignored, built by
``scripts/build_tradable_registry.py``) and is never committed — the repo is public.

Tradable = local list ∩ committed core pool (``config/universe/core_etfs.yaml``,
once it exists — WP-1.1b). Anything else may be a *signal input* but never a
traded instrument. Without the local list the registry is ``available=False``:
the review marks verdicts PROVISIONAL and promotion to paper fails closed.

Since owner decision DX38 (2026-11-16, UP-5) an ETF off the exempt list is
buyable too, with a minimum holding period. A version-2 core pool file carries
``min_hold_days_off_list``; then every core pick is tradable, and a pick that is
not on the local list is *hold-restricted* (``min_hold_days``). Which picks those
are is worked out here at run time and never written to the repo. The engines
enforce the hold per lot, FIFO, in calendar days (``alpha_research.backtests.hold``,
``HOLD_RULE_IN_ENGINE``); with the flag off, a review that trades a
hold-restricted ETF is PROVISIONAL and promotion refuses it.

Local list schema::

    version: 1
    instruments:
      - {ticker: SPY, region: USA, asset_class: Equity, kind: etf}
      - {ticker: SPX, region: INDEX, asset_class: Index, kind: index}
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, FrozenSet, Iterable, List, Optional

import yaml

from core.paths import repo_root, shared_path

LOCAL_LIST_PATH = shared_path("config", "local", "tradable_instruments.yaml")
CORE_POOL_PATH = repo_root() / "config" / "universe" / "core_etfs.yaml"

# Derivatives on listed ETFs/indices: tradable only once their status clears.
# signal_only = never traded under the current compliance answer.
# permitted_not_traded = cleared to trade (futures permissions on since 2026-11-03,
# DX7; set by DX40 on 2026-11-16, UP-6) but no strategy trades it yet: research and
# replays may size it, the pool still keeps a research_only book at candidate.
DERIVATIVE_STATUS: Dict[str, str] = {
    **{r: "permitted_not_traded" for r in ("ES", "NQ", "RTY", "MES", "MNQ", "M2K")},
    **{f"{r}_OPT": "pending_permissions" for r in ("SPX", "XSP", "RUT", "NDX", "VIX")},
    "ES_FUT_OPT": "pending_compliance",
    **{r: "signal_only" for r in ("ZN", "ZQ", "SR3", "CL", "NG", "GC", "SI", "HG")},
    **{r: "signal_only" for r in ("ZC", "ZS", "ZW", "SDA")},
    **{r: "signal_only" for r in ("HO", "RB")},  # EIA history only (UP-6)
}

TRADABLE_REGIONS = frozenset({"USA", "INDEX"})

# The vectorized screen, the native engine and the replay stop a sale inside the
# minimum hold of an ETF off the exempt list (DX38; per lot, FIFO, calendar days;
# tests/unit/test_min_hold.py). Set to True on 2026-11-16 (UP-5).
HOLD_RULE_IN_ENGINE = True


@dataclass(frozen=True)
class ComplianceCheck:
    """Result of checking a set of traded instruments."""

    available: bool
    not_tradable: List[str] = field(default_factory=list)
    checked: List[str] = field(default_factory=list)
    hold_restricted: List[str] = field(
        default_factory=list
    )  # tradable, minimum hold (DX38)

    @property
    def passed(self) -> Optional[bool]:
        """True/False when the list is available, None when unchecked."""
        if not self.available:
            return None
        return not self.not_tradable

    def to_dict(self) -> Dict[str, object]:
        return {
            "available": self.available,
            "passed": self.passed,
            "not_tradable": self.not_tradable,
            "checked": self.checked,
            "hold_restricted": self.hold_restricted,
        }


class TradableRegistry:
    """Answers "may this instrument be traded?"."""

    def __init__(
        self,
        listed: Optional[Iterable[str]],
        core_pool: Optional[Iterable[str]] = None,
        *,
        allow_all: bool = False,
        min_hold_days_off_list: Optional[int] = None,
    ):
        self._listed: Optional[FrozenSet[str]] = (
            frozenset(t.upper() for t in listed) if listed is not None else None
        )
        self._core: Optional[FrozenSet[str]] = (
            frozenset(t.upper() for t in core_pool) if core_pool is not None else None
        )
        self._allow_all = allow_all
        # set only by a version-2 core pool (DX38): off-list core picks are tradable with a hold
        self._hold_days = (
            int(min_hold_days_off_list)
            if min_hold_days_off_list and self._core is not None
            else None
        )

    # ------------------------------------------------------------------
    @classmethod
    def load(
        cls,
        local_path: Path | str | None = None,
        core_path: Path | str | None = None,
    ) -> "TradableRegistry":
        """Load the local list (absent -> unavailable) and the core pool (optional)."""
        local_path = Path(local_path) if local_path else LOCAL_LIST_PATH
        core_path = Path(core_path) if core_path else CORE_POOL_PATH
        listed = None
        if local_path.exists():
            raw = yaml.safe_load(local_path.read_text()) or {}
            listed = [
                str(row["ticker"])
                for row in raw.get("instruments", [])
                if str(row.get("region", "")).upper() in TRADABLE_REGIONS
            ]
        core, hold = None, None
        if core_path.exists():
            raw = yaml.safe_load(core_path.read_text()) or {}
            core = [str(row["ticker"]) for row in raw.get("etfs", [])]
            hold = raw.get("min_hold_days_off_list")
        return cls(listed, core, min_hold_days_off_list=hold)

    @classmethod
    def allow_all(cls) -> "TradableRegistry":
        """Permissive registry for synthetic-data tests only."""
        return cls(listed=None, allow_all=True)

    # ------------------------------------------------------------------
    @property
    def available(self) -> bool:
        return self._allow_all or self._listed is not None

    def is_tradable(self, ticker: str) -> bool:
        if self._allow_all:
            return True
        if self._listed is None:
            return False  # fail closed
        t = ticker.upper()
        if self._hold_days is not None and t in self._core:  # DX38: any core pick
            return True
        if t not in self._listed:
            return False
        return self._core is None or t in self._core

    def min_hold_days(self, ticker: str) -> int:
        """Calendar days a position must be held: 0 on the exempt list, else the DX38 hold."""
        t = ticker.upper()
        if self._allow_all or self._listed is None or t in self._listed:
            return 0
        if self._hold_days is not None and self._core is not None and t in self._core:
            return self._hold_days
        return 0

    def hold_map(self, tickers: Iterable[str]) -> Dict[str, int]:
        """``{ticker: days}`` for the tickers that carry a minimum hold (DX38).

        It names ETFs off the exempt list: pass it to the engines, never write it out.
        """
        return {str(t): d for t in tickers if (d := self.min_hold_days(str(t))) > 0}

    def check(self, tickers: Iterable[str]) -> ComplianceCheck:
        names = sorted({t.upper() for t in tickers})
        if not self.available:
            return ComplianceCheck(available=False, checked=names)
        bad = [t for t in names if not self.is_tradable(t)]
        held = [t for t in names if t not in bad and self.min_hold_days(t) > 0]
        return ComplianceCheck(
            available=True, not_tradable=bad, checked=names, hold_restricted=held
        )


def derivative_status(root: str) -> str:
    """Status of a futures/options root: tradable | permitted_not_traded | pending_* | signal_only | unknown."""
    return DERIVATIVE_STATUS.get(root.upper(), "unknown")


__all__ = [
    "LOCAL_LIST_PATH",
    "CORE_POOL_PATH",
    "DERIVATIVE_STATUS",
    "HOLD_RULE_IN_ENGINE",
    "ComplianceCheck",
    "TradableRegistry",
    "derivative_status",
]
