#!/usr/bin/env python3
"""Every committed strategy spec states its thesis (owner decision DX16, 2026-11-08).

Checks each ``signal.yaml``, ``condition.yaml`` and pool ``manifest.yaml`` under
``alpha_research/research/`` for a valid ``thesis:`` block: the economic rationale,
what it earns (``mispricing`` / ``risk_premium`` / ``both``, with the detail) and when
it fails (each condition with a regime proxy from ``alpha_research/signals/regimes.py``
or the reason it cannot be measured). The thesis is outside every spec hash, so adding
one never makes a new trial.

    python scripts/check_strategy_thesis.py
"""

from __future__ import annotations

import pathlib
import sys

import yaml

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
RESEARCH = REPO / "alpha_research/research"
SPECS = ("signals/*/signal.yaml", "conditions/*/condition.yaml", "pool/*/manifest.yaml")


def main() -> int:
    from pydantic import ValidationError

    from alpha_research.signals.thesis import Thesis

    problems, n = [], 0
    for pattern in SPECS:
        for path in sorted(RESEARCH.glob(pattern)):
            n += 1
            rel = path.relative_to(REPO)
            raw = yaml.safe_load(path.read_text()) or {}
            if not raw.get("thesis"):
                problems.append(f"{rel}: no thesis block")
                continue
            try:
                Thesis.model_validate(raw["thesis"])
            except ValidationError as exc:
                first = exc.errors()[0]
                where = ".".join(str(x) for x in first["loc"])
                problems.append(f"{rel}: thesis.{where}: {first['msg']}")
    if problems:
        print(f"FAIL  {len(problems)} spec(s) without a valid thesis (DX16):")
        for p in problems:
            print(f"  - {p}")
        print("  see docs/guides/strategy_thesis.md")
        return 1
    print(f"OK    {n} specs state a thesis (rationale · what it earns · when it fails)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
