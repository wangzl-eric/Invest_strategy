"""``@eda_check``: a card's own analyses, tied to the economic chain (design §3a).

A card's ``checks.py`` declares one function per implication::

    from knowledge.shared.eda.checks import Outcome, eda_check

    @eda_check(link="who", implication="the skew ranking is stable enough to be priced",
               refuted_if="3-month rank autocorrelation indistinguishable from random")
    def skew_rank_persistence(ctx):
        ...
        return Outcome("holds", {"rank_corr_63d": 0.61, "t": 9.2}, "stable")

``run_checks(module, ctx)`` runs them in order and returns one :class:`Result` each;
:func:`knowledge.shared.eda.report.implication_table` turns them into the table in
``eda.md``. A check that touches forward returns conditioned on the signal must be
declared ``tier="predictive"`` and call :func:`knowledge.shared.eda.predictive.run_look`
(a counted P7 look, which reads the training period only, DX52); a descriptive check never
may.
"""

from __future__ import annotations

import time
import traceback
from dataclasses import dataclass, field
from types import ModuleType
from typing import Any, Callable, Dict, List, Literal, Optional

CHAIN = ("who", "pressure", "trace", "returns")
STATUSES = ("holds", "refuted", "undecided")
TIERS = ("descriptive", "predictive")
_ATTR = "__eda_check__"


@dataclass(frozen=True)
class Check:
    name: str
    link: str  # who | pressure | trace | returns | failure:<proxy or short name>
    implication: str
    refuted_if: str
    tier: str = "descriptive"
    post_hoc: bool = False
    order: int = 0


@dataclass
class Outcome:
    status: Literal["holds", "refuted", "undecided"]
    numbers: Dict[str, Any] = field(default_factory=dict)
    note: str = ""

    def __post_init__(self):
        if self.status not in STATUSES:
            raise ValueError(f"status {self.status!r} not in {STATUSES}")


@dataclass
class Result:
    check: Check
    outcome: Optional[Outcome]
    error: Optional[str] = None
    seconds: float = 0.0

    @property
    def status(self) -> str:
        return "error" if self.outcome is None else self.outcome.status


_counter = [0]


def valid_link(link: str) -> bool:
    return link in CHAIN or (
        link.startswith("failure:") and len(link) > len("failure:")
    )


def eda_check(
    *,
    link: str,
    implication: str,
    refuted_if: str,
    tier: str = "descriptive",
    post_hoc: bool = False,
) -> Callable:
    """Register a function as one implication of the card's economic chain."""
    if not valid_link(link):
        raise ValueError(f"link {link!r}: use one of {CHAIN} or 'failure:<name>'")
    if tier not in TIERS:
        raise ValueError(f"tier {tier!r} not in {TIERS}")
    if not implication.strip() or not refuted_if.strip():
        raise ValueError("an eda_check needs an implication and a refutation condition")

    def wrap(fn: Callable) -> Callable:
        _counter[0] += 1
        setattr(
            fn,
            _ATTR,
            Check(
                fn.__name__,
                link,
                implication.strip(),
                refuted_if.strip(),
                tier,
                post_hoc,
                _counter[0],
            ),
        )
        return fn

    return wrap


def collect(module: ModuleType) -> List[Callable]:
    fns = [v for v in vars(module).values() if callable(v) and hasattr(v, _ATTR)]
    return sorted(fns, key=lambda f: getattr(f, _ATTR).order)


def run_checks(
    module: ModuleType, ctx: Any, only: Optional[List[str]] = None
) -> List[Result]:
    """Run every registered check of ``module`` (or the named ones) against ``ctx``."""
    out: List[Result] = []
    for fn in collect(module):
        chk: Check = getattr(fn, _ATTR)
        if only and chk.name not in only:
            continue
        t0 = time.time()
        try:
            res = fn(ctx)
            if not isinstance(res, Outcome):
                raise TypeError(
                    f"{chk.name} returned {type(res).__name__}, not Outcome"
                )
            out.append(Result(chk, res, seconds=time.time() - t0))
        except Exception:  # noqa: BLE001 — a failed check is reported, not fatal
            out.append(
                Result(chk, None, traceback.format_exc(limit=3), time.time() - t0)
            )
    return out


__all__ = [
    "CHAIN",
    "Check",
    "Outcome",
    "Result",
    "collect",
    "eda_check",
    "run_checks",
    "valid_link",
]
