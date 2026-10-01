"""Tradable-instrument registry (EXECUTION_PLAN v2, L0 / WP-0.1).

The owner may trade only instruments on a personal-trading compliance list.
That list is private: it lives **only locally** at
``<main checkout>/config/local/tradable_instruments.yaml`` (gitignored, built by
``scripts/build_tradable_registry.py``) and is never committed — the repo is public.

Tradable = local list ∩ committed core pool (``config/universe/core_etfs.yaml``,
once it exists — WP-1.1b). Anything else may be a *signal input* but never a
traded instrument. Without the local list the registry is ``available=False``:
the review marks verdicts PROVISIONAL and promotion to paper fails closed.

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
DERIVATIVE_STATUS: Dict[str, str] = {
    **{r: "pending_permissions" for r in ("ES", "NQ", "RTY", "MES", "MNQ", "M2K")},
    **{f"{r}_OPT": "pending_permissions" for r in ("SPX", "XSP", "RUT", "NDX", "VIX")},
    "ES_FUT_OPT": "pending_compliance",
    **{r: "signal_only" for r in ("ZN", "ZQ", "SR3", "CL", "NG", "GC", "SI", "HG")},
    **{r: "signal_only" for r in ("ZC", "ZS", "ZW", "SDA")},
}

TRADABLE_REGIONS = frozenset({"USA", "INDEX"})


@dataclass(frozen=True)
class ComplianceCheck:
    """Result of checking a set of traded instruments."""

    available: bool
    not_tradable: List[str] = field(default_factory=list)
    checked: List[str] = field(default_factory=list)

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
        }


class TradableRegistry:
    """Answers "may this instrument be traded?"."""

    def __init__(
        self,
        listed: Optional[Iterable[str]],
        core_pool: Optional[Iterable[str]] = None,
        *,
        allow_all: bool = False,
    ):
        self._listed: Optional[FrozenSet[str]] = (
            frozenset(t.upper() for t in listed) if listed is not None else None
        )
        self._core: Optional[FrozenSet[str]] = (
            frozenset(t.upper() for t in core_pool) if core_pool is not None else None
        )
        self._allow_all = allow_all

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
        core = None
        if core_path.exists():
            raw = yaml.safe_load(core_path.read_text()) or {}
            core = [str(row["ticker"]) for row in raw.get("etfs", [])]
        return cls(listed, core)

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
        if t not in self._listed:
            return False
        return self._core is None or t in self._core

    def check(self, tickers: Iterable[str]) -> ComplianceCheck:
        names = sorted({t.upper() for t in tickers})
        if not self.available:
            return ComplianceCheck(available=False, checked=names)
        bad = [t for t in names if not self.is_tradable(t)]
        return ComplianceCheck(available=True, not_tradable=bad, checked=names)


def derivative_status(root: str) -> str:
    """Status of a futures/options root: tradable | pending_* | signal_only | unknown."""
    return DERIVATIVE_STATUS.get(root.upper(), "unknown")


__all__ = [
    "LOCAL_LIST_PATH",
    "CORE_POOL_PATH",
    "DERIVATIVE_STATUS",
    "ComplianceCheck",
    "TradableRegistry",
    "derivative_status",
]
