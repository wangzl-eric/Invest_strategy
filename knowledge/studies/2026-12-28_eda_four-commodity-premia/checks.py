"""IDEA-118 EDA: the card's own analyses, one @eda_check per row of eda_plan.md section 2.

Written 2026-12-28 (goal G315). Stage 1 needs no return and is run by ``first_rows.py`` and ``stage1.py``. Stage 2
starts on a written release (eda_plan.md, first section). Until then loading refuses, so nothing can run ahead of it.
"""

from __future__ import annotations


def build_context(clock=None):
    raise RuntimeError("IDEA-118: not released, see eda_plan.md section 9")
