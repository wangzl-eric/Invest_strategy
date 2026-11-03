"""Per-stage wall-clock timings for one review run (EXECUTION_PLAN v2, WP-3.3, 2026-11-01)."""

from __future__ import annotations

from time import perf_counter
from typing import Any, Dict


class StageTimer:
    """Lap timer: ``lap(name)`` books the time since the previous lap to ``name``."""

    def __init__(self) -> None:
        self._start = perf_counter()
        self._last = self._start
        self.stages: Dict[str, float] = {}

    def lap(self, name: str) -> float:
        now = perf_counter()
        elapsed = now - self._last
        self._last = now
        self.stages[name] = self.stages.get(name, 0.0) + elapsed
        return elapsed

    def to_dict(self, **extra: Any) -> Dict[str, Any]:
        return {
            "total_s": round(perf_counter() - self._start, 4),
            "stages_s": {k: round(v, 4) for k, v in self.stages.items()},
            **extra,
        }


__all__ = ["StageTimer"]
