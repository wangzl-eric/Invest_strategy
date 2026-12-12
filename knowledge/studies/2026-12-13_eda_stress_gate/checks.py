"""IDEA-089 EDA: the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2.

Stub committed with the plan, before any data run; the checks are written after it.
"""

from __future__ import annotations

from types import SimpleNamespace

from knowledge.shared.eda.checks import Outcome, eda_check


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    return SimpleNamespace()


@eda_check(link="who", implication="...", refuted_if="...")
def example_check(ctx):
    return Outcome("undecided", {}, "not written yet")
