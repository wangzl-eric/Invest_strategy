"""The drawdown kill of a long-only book, judged against a reference (UP-26, DX50).

Rule set 1 kills any book whose max drawdown is below ``max_drawdown_limit``. A long-only
equity book takes the market's drawdown whatever its skill, so that rule ends it for the
market's loss, not its own (UP-8 §6: 83-100 % of the long-only simulated equity books).

A later review rule set may use ``relative_long_only`` (``factory_config``
``gate_rules.review.sets.<n>.max_drawdown``). A book that is never short is then killed
only when both hold on the same day:

* it sits below ``max_drawdown_limit`` from its running peak (the absolute rule), and
* it has lost more than ``max_excess_drawdown`` beyond what its reference book lost since
  that same peak date.

So a drawdown the reference shares is not a kill, and a drawdown the book made on its own
still is. The rule can only spare a book the absolute rule would end, never end one it
would spare. A book with any short target weight, and a book whose reference returns are
missing, keep the absolute rule (fail closed). The absolute max drawdown stays in every
report.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

import pandas as pd

from alpha_research.factory.config import ReviewRules

SHORT_TOL = 1e-9  # a target weight below this is a short position
MIN_REFERENCE_COVERAGE = 0.99  # share of the book's days the reference must cover


def is_long_only(weights: pd.DataFrame) -> bool:
    """No target weight is ever negative (NaN rows are holds)."""
    return not bool((weights.to_numpy(dtype=float) < -SHORT_TOL).any())


def drawdown_curves(net: pd.Series, reference: pd.Series) -> pd.DataFrame:
    """Day by day: the book's drawdown from its running peak, the reference's return since
    that same peak date, and the gap (``excess``; negative = the book lost more).

    The equity convention is ``engine.summary_metrics``: the first day's close is the first
    peak. A day the reference has no return counts as a flat day for it.
    """
    net = net.astype(float)
    ref = reference.reindex(net.index).astype(float).fillna(0.0)
    equity = (1.0 + net).cumprod()
    peak = equity.cummax()
    ref_equity = (1.0 + ref).cumprod()
    ref_at_peak = ref_equity.where(equity >= peak).ffill()
    drawdown = equity / peak - 1.0
    ref_return = ref_equity / ref_at_peak - 1.0
    return pd.DataFrame(
        {
            "drawdown": drawdown,
            "reference_return": ref_return,
            "excess": drawdown - ref_return,
        }
    )


def drawdown_input(
    weights: pd.DataFrame,
    net: pd.Series,
    reference: Optional[pd.Series],
    *,
    limit: float,
    reference_name: str,
) -> Dict[str, Any]:
    """What the relative rule reads (``drawdown_reference.json``), JSON-serialisable.

    ``excess_drawdown`` is the worst gap on any day the book is below ``limit``: the rule
    is breached when it is below ``max_excess_drawdown``. ``available`` is False, with the
    reason, when the absolute rule applies instead.
    """
    out: Dict[str, Any] = {
        "rule": "relative_long_only",
        "reference": reference_name,
        "limit": float(limit),
        "long_only": is_long_only(weights),
        "available": False,
    }
    if not out["long_only"]:
        out["reason"] = "the book holds short positions: the absolute rule applies"
        return out
    if reference is None or len(net) == 0:
        out["reason"] = f"no {reference_name} returns: the absolute rule applies"
        return out
    coverage = float(reference.reindex(net.index).notna().mean())
    out["reference_coverage"] = coverage
    if coverage < MIN_REFERENCE_COVERAGE:
        out["reason"] = (
            f"{reference_name} returns cover {coverage:.1%} of the book's days "
            f"(< {MIN_REFERENCE_COVERAGE:.0%}): the absolute rule applies"
        )
        return out
    curves = drawdown_curves(net, reference)
    trough = curves["drawdown"].idxmin()
    below = curves[curves["drawdown"] < limit]
    ref_equity = (
        1.0 + reference.reindex(net.index).astype(float).fillna(0.0)
    ).cumprod()
    out.update(
        available=True,
        max_drawdown=float(curves["drawdown"].min()),
        trough_date=str(pd.Timestamp(trough).date()),
        reference_return_to_trough=float(curves.loc[trough, "reference_return"]),
        excess_at_trough=float(curves.loc[trough, "excess"]),
        reference_max_drawdown=float((ref_equity / ref_equity.cummax() - 1.0).min()),
        days_below_limit=int(len(below)),
        excess_drawdown=float(below["excess"].min()) if len(below) else None,
        excess_date=(
            str(pd.Timestamp(below["excess"].idxmin()).date()) if len(below) else None
        ),
    )
    return out


def relative_drawdown_kill(
    mdd: float,
    limit: float,
    rules: ReviewRules,
    drawdown: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """The max-drawdown kill row under ``relative_long_only`` (merged over the absolute row).

    Without a usable reference input the absolute rule decides. With one, the book is
    killed only when it is below the limit *and* its excess drawdown is beyond
    ``max_excess_drawdown``; a missing excess on a book below the limit is a breach.
    """
    absolute = bool(mdd < limit)
    row: Dict[str, Any] = {
        "breached": absolute,
        "rule": "absolute",
        "absolute_breached": absolute,
        "reference": rules.drawdown_reference,
        "max_excess_drawdown": rules.max_excess_drawdown,
    }
    if not drawdown or not drawdown.get("available"):
        row["note"] = (drawdown or {}).get("reason") or (
            "no drawdown reference input: the absolute rule applies"
        )
        return row
    excess = drawdown.get("excess_drawdown")
    row.update(
        rule="relative_long_only",
        breached=bool(
            absolute and (excess is None or excess < rules.max_excess_drawdown)
        ),
        excess_drawdown=excess,
        reference_max_drawdown=drawdown.get("reference_max_drawdown"),
        reference_return_to_trough=drawdown.get("reference_return_to_trough"),
    )
    return row


__all__ = [
    "MIN_REFERENCE_COVERAGE",
    "drawdown_curves",
    "drawdown_input",
    "is_long_only",
    "relative_drawdown_kill",
]
