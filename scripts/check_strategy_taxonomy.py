#!/usr/bin/env python3
"""Every committed strategy spec says how it is built (RF-TAXO-1, owner decision 2026-11-10).

Checks each ``signal.yaml``, ``condition.yaml`` and pool ``manifest.yaml`` under
``alpha_research/research/`` for a valid ``taxonomy:`` block — ``construction`` · ``style`` ·
``asset`` from ``alpha_research/signals/taxonomy.py`` — and that it agrees with the spec:

* a signal spec's ``scope`` (what the screen evaluates) fits its construction
  (``taxonomy.SCOPES``: a cross-sectional construction is never screened as a time series,
  and an overlay / event / allocation spec is never a ranking);
* a condition spec (``signals condition``) is always an ``overlay``.

The block is descriptive and outside every spec hash; ``family`` stays the trial grouping.

    python scripts/check_strategy_taxonomy.py
"""

from __future__ import annotations

import pathlib
import sys

import yaml

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
RESEARCH = REPO / "alpha_research/research"
SPECS = ("signals/*/signal.yaml", "conditions/*/condition.yaml", "pool/*/manifest.yaml")


def problems_of(rel: str, raw: dict) -> list:
    """What is wrong with one spec's taxonomy block (an empty list when it is fine)."""
    from pydantic import ValidationError

    from alpha_research.signals.taxonomy import Taxonomy, scope_problem

    block = raw.get("taxonomy")
    if not block:
        return [f"{rel}: no taxonomy block (construction · style · asset)"]
    try:
        tax = Taxonomy.model_validate(block)
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(x) for x in first["loc"])
        return [f"{rel}: taxonomy.{where}: {first['msg']}"]
    if rel.endswith("signal.yaml"):
        p = scope_problem(tax.construction, raw.get("scope", ""))
        return [f"{rel}: {p}"] if p else []
    if rel.endswith("condition.yaml") and tax.construction != "overlay":
        return [
            f"{rel}: a condition spec gates another book: construction 'overlay', "
            f"not '{tax.construction}'"
        ]
    return []


def main() -> int:
    problems, n = [], 0
    for pattern in SPECS:
        for path in sorted(RESEARCH.glob(pattern)):
            n += 1
            raw = yaml.safe_load(path.read_text()) or {}
            problems += problems_of(str(path.relative_to(REPO)), raw)
    if problems:
        print(f"FAIL  {len(problems)} spec(s) without a valid taxonomy (RF-TAXO-1):")
        for p in problems:
            print(f"  - {p}")
        print("  see docs/guides/strategy_pool_workflow.md#strategy-taxonomy-rf-taxo-1")
        return 1
    print(
        f"OK    {n} specs carry a taxonomy (construction · style · asset) that fits them"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
