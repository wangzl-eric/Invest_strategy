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

**Universe versions (G184, owner decisions DX144 and DX159).** Everything above is
version 1, and it stays the default: a spec that declares no ``universe_rules`` is
checked under it for life. Later versions are defined in ``factory_config.yaml``
(``universe_rules.sets``) and reach this module as a :class:`UniverseRules`; a new spec
declares the current one. Version 2 does not read the local list and sets no minimum
hold. It permits every product (DX163); a spec can use the committed core pool and, when it
names them, the products and futures roots whose data is signed off
(``config/universe/signed_off_products.yaml``, :func:`load_products`).

Local list schema::

    version: 1
    instruments:
      - {ticker: SPY, region: USA, asset_class: Equity, kind: etf}
      - {ticker: SPX, region: INDEX, asset_class: Index, kind: index}
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, FrozenSet, Iterable, List, Mapping, Optional, Tuple

import yaml

from core.paths import repo_root, shared_path

LOCAL_LIST_PATH = shared_path("config", "local", "tradable_instruments.yaml")
CORE_POOL_PATH = repo_root() / "config" / "universe" / "core_etfs.yaml"
# products outside the core pool, and futures roots, whose data is signed off (G184)
PRODUCTS_PATH = repo_root() / "config" / "universe" / "signed_off_products.yaml"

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
class Product:
    """One exchange-traded product outside the core pool whose data is signed off."""

    asset_class: str
    dataset: str
    leverage: float  # daily multiple; not 1 = leveraged or inverse


def load_products(
    path: Path | str | None = None,
) -> Tuple[Dict[str, Product], Dict[str, str]]:
    """``(products by ticker, dataset by futures or options root)`` with signed-off data."""
    raw = yaml.safe_load(Path(path or PRODUCTS_PATH).read_text()) or {}
    etps: Dict[str, Product] = {}
    for ticker, row in (raw.get("etps") or {}).items():
        # every key is required: a leveraged fund written without its multiple must not
        # pass for a plain one
        if set(row) != {"class", "dataset", "leverage"} or not all(row.values()):
            raise ValueError(f"{path or PRODUCTS_PATH}: bad row for {ticker}: {row}")
        etps[str(ticker).upper()] = Product(
            row["class"], row["dataset"], float(row["leverage"])
        )
    roots: Dict[str, str] = {}
    for block in ("futures", "options"):
        for dataset, names in (raw.get(block) or {}).items():
            for name in names:
                if str(name).upper() in roots:
                    raise ValueError(f"{path or PRODUCTS_PATH}: {name} is listed twice")
                roots[str(name).upper()] = str(dataset)
    return etps, roots


@dataclass(frozen=True)
class UniverseRules:
    """One version of "what may a spec trade?" (G184).

    The defaults are version 1, the rules in force until DX159. A later version is read
    from ``factory_config.yaml`` by ``FactoryConfig.universe_rules(version)``.
    """

    version: int = 1
    # the gitignored local list and the minimum hold it puts on off-list ETFs
    local_list: bool = True
    # refuse a review book that is short an ETF (shorts only through futures/options, D3).
    # Version 1 states the limit in the config and checks it nowhere.
    etf_long_only: bool = False
    # "daily": refuse a spec that rebalances within the day (None: not checked)
    fastest_rebalance: Optional[str] = None
    # products outside the core pool a spec may name, with signed-off data (G184, DX163)
    etps: Mapping[str, Product] = field(default_factory=dict)
    # a leveraged or inverse product needs the spec's ``friction`` declaration (DX163)
    leveraged_needs_friction: bool = False
    # futures / options roots with signed-off data -> dataset (None: DERIVATIVE_STATUS)
    roots: Optional[Mapping[str, str]] = None
    # roots that feed signals and are never traded (DX40)
    signal_only: Tuple[str, ...] = ()

    def derivative_status(self, root: str) -> str:
        """``research``, ``signal_only`` or ``unknown`` (no signed-off data) under a later
        version; version 1 as it always was."""
        r = root.upper()
        if self.roots is None:
            return DERIVATIVE_STATUS.get(r, "unknown")
        if r in self.signal_only:
            return "signal_only"
        return "research" if r in self.roots else "unknown"


#: The rules in force until DX159 (2026-12-20). Lives in code and cannot be redefined.
UNIVERSE_RULES_V1 = UniverseRules()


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
        rules: UniverseRules = UNIVERSE_RULES_V1,
    ):
        self.rules = rules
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
        *,
        rules: UniverseRules = UNIVERSE_RULES_V1,
    ) -> "TradableRegistry":
        """Load the local list (absent -> unavailable) and the core pool (optional).

        Under a later universe version (``rules``) the local list is not read: the
        committed core pool is the list, and without it the registry is unavailable.
        """
        if not rules.local_list:
            core_path = Path(core_path) if core_path else CORE_POOL_PATH
            if not core_path.exists():
                return cls(None, None, rules=rules)
            raw = yaml.safe_load(core_path.read_text()) or {}
            names = [str(row["ticker"]) for row in raw.get("etfs", [])]
            names += list(rules.etps)
            return cls(names, names, rules=rules)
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
    def allow_all(cls, rules: UniverseRules = UNIVERSE_RULES_V1) -> "TradableRegistry":
        """Permissive registry for synthetic-data tests only."""
        return cls(listed=None, allow_all=True, rules=rules)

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
    """Version-1 status of a futures/options root: tradable | permitted_not_traded | pending_* | signal_only | unknown.

    Under a later universe version ask ``UniverseRules.derivative_status``.
    """
    return DERIVATIVE_STATUS.get(root.upper(), "unknown")


__all__ = [
    "LOCAL_LIST_PATH",
    "CORE_POOL_PATH",
    "PRODUCTS_PATH",
    "DERIVATIVE_STATUS",
    "HOLD_RULE_IN_ENGINE",
    "UNIVERSE_RULES_V1",
    "ComplianceCheck",
    "Product",
    "TradableRegistry",
    "UniverseRules",
    "derivative_status",
    "load_products",
]
