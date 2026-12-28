"""IDEA-119 EDA: the card's own analyses, one @eda_check per row of eda_plan.md section 2.

Written 2026-12-28 (goal G316). Nothing is computed yet. The dollar futures of the test stretch lie in the reserved
window RES-003: until the lead has written the release, loading refuses, so no notebook and no command can run ahead.
"""

from __future__ import annotations


def build_context(clock=None):
    raise RuntimeError(
        "IDEA-119: RES-003 is closed; no release written, see eda_plan.md"
    )
