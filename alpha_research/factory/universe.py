# 2026-12-20: RF-TEAM G184 (DX144, DX159) — the universe check of a new spec, by version.
"""What may a new spec trade? (G184, owner decisions DX144, DX159 and DX163)

A ``signal.yaml``, a ``condition.yaml`` and a pool ``manifest.yaml`` declare
``universe_rules: N`` and keep it for life, the way they declare ``gate_rules``. Version 1
is the universe in force until DX159; a spec that says nothing is under it, with the spec
hash it always had. Later versions live in ``factory_config.yaml`` (``universe_rules``).

:func:`require_current_universe` runs before a trial is spent: the version must be the
current one, every traded instrument must be in the core pool or have signed-off data, and
a leveraged or inverse product must come with its ``friction``. Signal inputs are never
checked.
"""

from __future__ import annotations

import re
from typing import Iterable, List, Mapping, Optional

from alpha_research.factory.config import FactoryConfig, load_factory_config
from core.universe import TradableRegistry, UniverseRules


def tradable_registry(
    version: Optional[int] = None, config: Optional[FactoryConfig] = None
) -> TradableRegistry:
    """The registry of a universe version; default: the current one, for new work."""
    config = config or load_factory_config()
    version = config.universe_version() if version is None else version
    return TradableRegistry.load(rules=config.universe_rules(version))


DAILY_OR_SLOWER = ("daily", "weekly", "monthly", "quarterly", "yearly", "annual")
# pandas aliases of a day or more. Days and weeks in either case; months and longer in
# capitals only, because a small m is minutes to a reader and to pandas.
_DAY_OR_WEEK = re.compile(r"(?:[1-9]\d*)?(?:[DBC]|W(?:-[A-Z]{3})?)", re.IGNORECASE)
_MONTH_OR_LONGER = re.compile(
    r"(?:[1-9]\d*)?(?:C?B?M[ES]?|SM[ES]?|B?Q[ES]?(?:-[A-Z]{3})?|B?[AY][ES]?(?:-[A-Z]{3})?)"
)


def daily_or_slower(frequency: str) -> bool:
    """True for a rebalance frequency known to be a day or longer.

    A list of what is allowed, not of what is refused: a spelling nobody listed (``15m``,
    ``"5 minutes"``, ``H``) is not let through as "not faster than daily" (G187).
    """
    word = str(frequency).strip()
    return (
        word.lower() in DAILY_OR_SLOWER
        or _DAY_OR_WEEK.fullmatch(word) is not None
        or _MONTH_OR_LONGER.fullmatch(word) is not None
    )


def universe_problems(
    rules: UniverseRules,
    *,
    etfs: Iterable[str] = (),
    futures: Iterable[str] = (),
    frequency: Optional[str] = None,
    friction: Optional[Mapping[str, object]] = None,
    registry: Optional[TradableRegistry] = None,
) -> List[str]:
    """Why a spec is outside ``rules``; empty when it is inside."""
    out: List[str] = []
    registry = registry or TradableRegistry.load(rules=rules)
    etfs = {str(t).upper() for t in etfs}
    check = registry.check(etfs)
    if check.passed is None:
        out.append("the committed core pool file is missing, nothing can be checked")
    for t in check.not_tradable:
        out.append(
            f"{t}: not in the core pool, and no signed-off data for it "
            "(config/universe/signed_off_products.yaml)"
        )
    for r in sorted({str(f).upper() for f in futures}):
        status = rules.derivative_status(r)
        if status == "signal_only":
            out.append(f"{r}: an input to signals, never traded (DX40)")
        elif status == "unknown":
            out.append(
                f"{r}: no signed-off futures data for this root "
                "(config/universe/signed_off_products.yaml)"
            )
    declared = set(friction or {})
    if rules.leveraged_needs_friction:
        geared = {t for t in etfs if t in rules.etps and rules.etps[t].leverage != 1}
        for t in sorted(geared - declared):
            out.append(
                f"{t}: a {rules.etps[t].leverage:g}x product must declare its `friction` "
                "(daily_reset, fee, financing, spread_bps)"
            )
    for t in sorted(declared - etfs):
        out.append(f"{t}: `friction` is declared but the spec does not trade it")
    if rules.fastest_rebalance and frequency is not None:
        if not daily_or_slower(frequency):
            out.append(
                f"rebalance {frequency!r} is not a known frequency of a day or longer "
                f"(use {', '.join(DAILY_OR_SLOWER)}, or a pandas alias such as B, W-FRI, ME)"
            )
    return out


def require_current_universe(
    spec_id: str,
    declared: int,
    *,
    config: FactoryConfig,
    etfs: Iterable[str] = (),
    futures: Iterable[str] = (),
    frequency: Optional[str] = None,
    friction: Optional[Mapping[str, object]] = None,
    registry: Optional[TradableRegistry] = None,
) -> None:
    """Refuse a new trial outside the current universe, before anything is spent."""
    current = config.universe_version()
    if declared != current:
        raise ValueError(
            f"{spec_id} declares universe version {declared}, but a new spec trades "
            f"version {current} (factory_config universe_rules.current): set "
            f"`universe_rules: {current}` in the spec. An earlier version is for a spec "
            "already recorded under it, which is never changed and never recorded again: "
            "replay it without recording"
        )
    if current == 1:  # the old universe is checked where it always was, in the review
        return
    problems = universe_problems(
        config.universe_rules(current),
        etfs=etfs,
        futures=futures,
        frequency=frequency,
        friction=friction,
        registry=registry,
    )
    if problems:
        raise ValueError(
            f"{spec_id} trades outside universe version {current}: "
            + "; ".join(problems)
        )


__all__ = [
    "daily_or_slower",
    "require_current_universe",
    "tradable_registry",
    "universe_problems",
]
