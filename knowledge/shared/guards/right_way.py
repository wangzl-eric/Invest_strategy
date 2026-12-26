"""The right way to do three things that went wrong before; the checks in dates.py and stats.py ask for these.

``by_day``   (E-01)  a VIX or yield state on the day itself, or on the day it was known: the caller must say which.
``mean_t``   (E-05)  the t of a mean when windows overlap, months are missing or several markets share a date.
``acted``    (E-17)  how often a written rule had data and really changed a position, saved beside the study.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, Iterable, List, Union

import numpy as np
import pandas as pd

ACTED = "rules_acted.json"
DAYS = ("own", "known")


def by_day(state: pd.Series, *, day: str) -> pd.Series:
    """A daily state from ``load_regimes`` (or a series from ``load_fred(on=days)``) dated the way the study needs.

    ``day="known"``: as it comes, each session shows what was published before it. Right for a decision.
    ``day="own"``: each session shows its own close, so "what did bonds do on the day of the jump" is answered with the
    day of the jump. The last session is blank: its value was not known yet. Right for a description only.

    For series that are published the next day (VIX, Treasury yields). A weekly release (the dollar index, the Fed's
    balance sheet) or a monthly one (CPI) has another delay and is dated by ``reference_date`` instead.
    """
    if day not in DAYS:
        raise ValueError(
            f"day={day!r}: say 'own' (what happened that day) or 'known' (what one could act on)"
        )
    if not state.index.is_monotonic_increasing or state.index.has_duplicates:
        raise ValueError("the state needs one row a session, in order")
    return state if day == "known" else state.shift(-1)


def _ordinal(index: pd.Index, freq: str) -> np.ndarray:
    if isinstance(index, pd.PeriodIndex):
        return index.asfreq(freq).asi8
    return pd.DatetimeIndex(index).to_period(freq).asi8


def mean_t(x: pd.Series, *, window: int, freq: str = "M") -> Dict[str, float]:
    """t of the mean of ``x``: each row sums ``window`` periods, so rows less than ``window`` periods apart overlap.

    The distance between two rows is counted on the calendar (``freq``: "M", "W", "B" for sessions), not in rows, so two
    stretches with nine years between them do not count as neighbours. Rows with the same date (several countries or
    funds) are averaged first: they are one observation, not many. ``window=1`` still allows for one neighbour.
    """
    if window < 1:
        raise ValueError("window: how many periods does one row cover (1 or more)?")
    s = x.dropna().astype(float)
    s = s.groupby(level=0).mean().sort_index()
    n = len(s)
    if n < 3:
        return {"mean": float(s.mean()) if n else math.nan, "t": math.nan, "n": n}
    at = _ordinal(s.index, freq)
    e = s.to_numpy() - s.mean()
    apart = np.abs(at[:, None] - at[None, :])
    w = np.clip(1.0 - apart / (window + 1.0), 0.0, None)
    se = math.sqrt(max(float(e @ w @ e), 0.0)) / n
    return {
        "mean": float(s.mean()),
        "se": se,
        "t": float(s.mean() / se) if se > 0 else math.nan,
        "n": n,
        "window": window,
    }


def acted(
    rule: str,
    *,
    has_data: Union[pd.Series, Iterable[bool]],
    changed: Union[pd.Series, Iterable[bool]],
    says: str = "",
) -> Dict[str, Any]:
    """One rule as it really ran: on how many dates it was read, had its data, and changed a position.

    ``rule`` is the sentence of the plan. ``changed`` compares the weights with and without the rule. When the rule had
    data on less than half of the dates, or never changed anything, ``says`` must tell the reader so in one sentence.
    """
    data = np.asarray(list(has_data), dtype=bool)
    moved = np.asarray(list(changed), dtype=bool)
    if len(data) != len(moved) or not len(data):
        raise ValueError(
            "has_data and changed need the same dates, one entry per date the rule was read"
        )
    row = {
        "rule": rule,
        "dates": int(len(data)),
        "with_data": int(data.sum()),
        "acted": int((moved & data).sum()),
        "says": says,
    }
    problem = idle(row)
    if problem:
        raise ValueError(problem)
    return row


def idle(row: Dict[str, Any]) -> str:
    """Why a rule's row is not enough as it stands; '' when it is."""
    n, data, moved = (int(row.get(k) or 0) for k in ("dates", "with_data", "acted"))
    said = len(str(row.get("says") or "").strip()) >= 12
    if n <= 0:
        return f"{row.get('rule')!r} was never read"
    if data * 2 < n and not said:
        return f"{row.get('rule')!r} had data on {data} of {n} dates only: say so in `says` and in the report"
    if moved == 0 and not said:
        return f"{row.get('rule')!r} never changed a position in {n} dates: say so in `says` and in the report"
    return ""


def save_acted(folder: Path, rows: List[Dict[str, Any]]) -> Path:
    """Write the rows beside the study or the spec, where the check of E-17 reads them."""
    path = Path(folder) / ACTED
    path.write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return path
