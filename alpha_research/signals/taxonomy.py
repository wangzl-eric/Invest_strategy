"""Strategy taxonomy: how an idea is *built*, not only what it is about (RF-TAXO-1, 2026-11-10).

The owner asked (2026-11-10) to group ideas, signals and pool strategies by construction —
time series vs cross-sectional and so on — and not only by theme. Three descriptive axes:

* ``construction`` — how the position is formed:

  - ``time_series``: per-asset directional (TSMOM, time-series carry);
  - ``cross_sectional``: rank across assets, long/short or top-minus-bottom (XS momentum, BAB);
  - ``relative_value``: spreads, pairs, curve or basis;
  - ``overlay``: a conditional / state gate that only scales the exposure of another book
    (the ``conditioner`` role and the ``signals condition`` mode);
  - ``event``: calendar, announcement or central-bank-meeting driven;
  - ``allocation``: risk parity, vol targeting — no alpha signal.

* ``style`` — the return style: ``momentum_trend``, ``carry``, ``value_reversion``,
  ``defensive_lowvol``, ``flow_positioning``, ``macro``.
* ``asset`` — what is traded: ``equity``, ``rates``, ``credit``, ``fx``, ``commodities``,
  ``vol``, ``multi_asset`` (two or more classes).

``none`` is allowed for ``construction`` and ``style`` on ``role: method`` IDEAS cards only
(a method changes how we research or size; it is not a position).

**Descriptive only.** ``family`` stays exactly as it is: it drives ``n_trials``, correlation
grouping and the DSR / BH machinery. The taxonomy is never part of a spec hash, a gate or a
statistic — the ``taxonomy:`` block in ``signal.yaml`` / ``condition.yaml`` / pool
``manifest.yaml`` is excluded from every hash, like the thesis.

**Scope.** A signal spec's ``scope`` (what the screen evaluates: IC per asset over time, or
rank IC across assets) must agree with its construction — see :data:`SCOPES` and
:func:`scope_problem`. A condition spec is always ``overlay``.

``scripts/check_ideas_integrity.py`` keeps its own copy of the enums (it runs without the
package); ``tests/unit/test_strategy_taxonomy.py`` asserts the two agree.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Literal, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict

CONSTRUCTIONS = (
    "time_series",
    "cross_sectional",
    "relative_value",
    "overlay",
    "event",
    "allocation",
)
STYLES = (
    "momentum_trend",
    "carry",
    "value_reversion",
    "defensive_lowvol",
    "flow_positioning",
    "macro",
)
ASSETS = ("equity", "rates", "credit", "fx", "commodities", "vol", "multi_asset")
NONE = "none"  # construction / style of a role-method card only

LABELS = {
    "time_series": "Time series",
    "cross_sectional": "Cross-sectional",
    "relative_value": "Relative value",
    "overlay": "Overlay (gates)",
    "event": "Event",
    "allocation": "Allocation",
    NONE: "Method (none)",
}

# construction -> the signal-spec scopes it may be evaluated under. A state variable screened
# on its own (overlay), a calendar rule (event) or a curve spread scored per bucket over time
# is still a per-asset time series to the screen; only a ranking is cross-sectional.
SCOPES: Dict[str, Tuple[str, ...]] = {
    "time_series": ("time_series",),
    "cross_sectional": ("cross_sectional",),
    "relative_value": ("time_series", "cross_sectional"),
    "overlay": ("time_series",),
    "event": ("time_series",),
    "allocation": ("time_series",),
}

Construction = Literal[
    "time_series",
    "cross_sectional",
    "relative_value",
    "overlay",
    "event",
    "allocation",
]
Style = Literal[
    "momentum_trend",
    "carry",
    "value_reversion",
    "defensive_lowvol",
    "flow_positioning",
    "macro",
]
Asset = Literal["equity", "rates", "credit", "fx", "commodities", "vol", "multi_asset"]


class Taxonomy(BaseModel):
    """The ``taxonomy:`` block of a spec or manifest. Descriptive: never hashed."""

    model_config = ConfigDict(extra="forbid")

    construction: Construction
    style: Style
    asset: Asset

    def label(self) -> str:
        return f"{self.construction} · {self.style} · {self.asset}"


def scope_problem(construction: str, scope: str) -> Optional[str]:
    """An error message when a signal spec's ``scope`` contradicts its construction."""
    allowed = SCOPES.get(construction)
    if allowed is None:
        return f"unknown construction '{construction}'"
    if scope not in allowed:
        return (
            f"scope '{scope}' contradicts construction '{construction}' "
            f"(allowed scopes: {', '.join(allowed)})"
        )
    return None


def card_problems(
    eid: str, role: str, construction: str, style: str, asset: str
) -> List[str]:
    """The IDEAS-card rules: enums, and ``none`` only (and always) on a method card."""
    out = []
    method = role == "method"
    for name, value, allowed in (
        ("construction", construction, CONSTRUCTIONS),
        ("style", style, STYLES),
    ):
        if method:
            if value != NONE:
                out.append(f"{eid}: a 'method' card has {name} `none`, not '{value}'")
        elif value not in allowed:
            out.append(f"{eid}: card {name} '{value}' not in {sorted(allowed)}")
    if asset not in ASSETS:
        out.append(f"{eid}: card asset '{asset}' not in {sorted(ASSETS)}")
    return out


# ---------------------------------------------------------------------------
# Reading the axes off a spec file (for the CLIs and the research index)
# ---------------------------------------------------------------------------


def of_spec(path: str | Path) -> Optional[Taxonomy]:
    """The ``taxonomy:`` block of a signal / condition / pool manifest YAML, or None."""
    import yaml

    try:
        raw = yaml.safe_load(Path(path).read_text())
    except (OSError, yaml.YAMLError):
        return None
    block = raw.get("taxonomy") if isinstance(raw, dict) else None
    if not isinstance(block, dict):
        return None
    try:
        return Taxonomy.model_validate(block)
    except ValueError:
        return None


def matches(
    tax: Any,
    *,
    construction: Optional[str] = None,
    style: Optional[str] = None,
    asset: Optional[str] = None,
) -> bool:
    """True when ``tax`` (anything with the three attributes, or None) passes the filters."""
    for name, want in (
        ("construction", construction),
        ("style", style),
        ("asset", asset),
    ):
        if want and getattr(tax, name, None) != want:
            return False
    return True


# ---------------------------------------------------------------------------
# Counts and the construction x asset coverage table
# ---------------------------------------------------------------------------

PASSED = {"PASS"}
FAILED = {"FAIL", "KILL"}


def group_counts(rows: Iterable[Tuple[str, str]]) -> Dict[str, Dict[str, int]]:
    """``(construction, verdict)`` rows -> per construction: tested, passed, failed, other."""
    out: Dict[str, Dict[str, int]] = {}
    for construction, verdict in rows:
        c = out.setdefault(
            construction, {"tested": 0, "passed": 0, "failed": 0, "other": 0}
        )
        c["tested"] += 1
        key = (
            "passed"
            if verdict in PASSED
            else "failed"
            if verdict in FAILED
            else "other"
        )
        c[key] += 1
    return out


def coverage(
    tested: Iterable[Tuple[str, str]], cards: Iterable[Tuple[str, str]] = ()
) -> Dict[Tuple[str, str], Tuple[int, int]]:
    """``(construction, asset)`` -> ``(tests, cards)``; ``cards`` are the IDEAS cards there."""
    t, c = Counter(tested), Counter(cards)
    return {k: (t.get(k, 0), c.get(k, 0)) for k in set(t) | set(c)}


def coverage_markdown(
    cov: Dict[Tuple[str, str], Tuple[int, int]],
    constructions: Sequence[str] = CONSTRUCTIONS,
    assets: Sequence[str] = ASSETS,
    unit: str = "tests",
) -> List[str]:
    """A construction x asset table: ``tests (cards)`` per cell, ``·`` where both are zero."""
    lines = [
        "| construction | " + " | ".join(assets) + f" | **{unit}** |",
        "|---|" + "---:|" * len(assets) + "---:|",
    ]
    for con in constructions:
        cells, total = [], 0
        for a in assets:
            n, k = cov.get((con, a), (0, 0))
            total += n
            cells.append("·" if not (n or k) else f"{n} ({k})")
        lines.append(f"| {con} | " + " | ".join(cells) + f" | **{total}** |")
    col = [sum(cov.get((con, a), (0, 0))[0] for con in constructions) for a in assets]
    lines.append(
        f"| **{unit}** | "
        + " | ".join(f"**{n}**" for n in col)
        + f" | **{sum(col)}** |"
    )
    return lines


def ideas_cards() -> List[Any]:
    """IDEAS cards that carry a position (role alpha / conditioner / risk) and their axes."""
    from alpha_research.kb_index import parser

    return [
        a
        for a in parser.mechanisms()
        if a.card and a.card.role != "method" and a.card.construction
    ]


__all__ = [
    "ASSETS",
    "CONSTRUCTIONS",
    "LABELS",
    "NONE",
    "SCOPES",
    "STYLES",
    "Taxonomy",
    "card_problems",
    "coverage",
    "coverage_markdown",
    "group_counts",
    "ideas_cards",
    "matches",
    "of_spec",
    "scope_problem",
]
