"""Option parent specifications — loaded from ``parents.yaml`` (WP-1.2).

Each parent names its underlying futures root; the futures economics (settlement
time and zone, tick, multiplier) are taken from the WP-1.3 futures spec table so
the two never drift apart.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Optional

import pandas as pd
import yaml

from alpha_research.quant_data.futures.spec import ContractSpec, get_spec

PARENTS_YAML = Path(__file__).with_name("parents.yaml")
EXERCISE_STYLES = ("american", "european")


@dataclass(frozen=True)
class OptionParent:
    parent: str
    underlying_root: str
    exercise: str
    cycle: str
    name: str = ""
    weekday: Optional[str] = None
    week: Optional[int] = None

    @property
    def american(self) -> bool:
        return self.exercise == "american"

    @property
    def universe(self) -> str:
        """Lake universe of the parent (``options_chain/cme_<parent>``)."""
        return f"cme_{self.parent.lower()}"

    def underlying_spec(self) -> ContractSpec:
        return get_spec(self.underlying_root)


@lru_cache(maxsize=1)
def load_parents(path: Path = PARENTS_YAML) -> dict[str, OptionParent]:
    raw = yaml.safe_load(path.read_text())
    defaults = raw.get("defaults", {})
    out: dict[str, OptionParent] = {}
    for parent, fields in raw["parents"].items():
        entry = {**defaults, **(fields or {})}
        if entry["exercise"] not in EXERCISE_STYLES:
            raise ValueError(f"{parent}: exercise must be one of {EXERCISE_STYLES}")
        get_spec(entry["underlying_root"])  # raises if the futures spec is missing
        out[parent] = OptionParent(parent=parent, **entry)
    return out


def get_parent(parent: str) -> OptionParent:
    try:
        return load_parents()[parent.upper()]
    except KeyError:
        raise KeyError(
            f"no option parent spec for {parent!r}; add it to {PARENTS_YAML.name}"
        ) from None


def parents_on(root: str) -> list[str]:
    """Option parents whose underlying futures root is ``root`` (e.g. every ES parent)."""
    return [p for p, spec in load_parents().items() if spec.underlying_root == root]


def parent_of_universe(universe: str) -> OptionParent:
    return get_parent(universe.removeprefix("cme_"))


def session_close(sessions: pd.Series, root: str = "ES") -> pd.Series:
    """UTC instant of the daily settlement on each session date of ``root``."""
    spec = get_spec(root)
    hh, mm = (int(x) for x in spec.settlement_time.split(":"))
    local = pd.to_datetime(sessions).dt.normalize() + pd.Timedelta(hours=hh, minutes=mm)
    return local.dt.tz_localize(spec.settlement_tz).dt.tz_convert("UTC")


__all__ = [
    "EXERCISE_STYLES",
    "OptionParent",
    "PARENTS_YAML",
    "get_parent",
    "load_parents",
    "parent_of_universe",
    "parents_on",
    "session_close",
]
