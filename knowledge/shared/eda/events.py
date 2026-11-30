"""The owner's EDA event list (``events.yaml``) and its check against lake prices."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import yaml

EVENTS_FILE = Path(__file__).with_name("events.yaml")


def load_events(path: Optional[Path] = None) -> pd.DataFrame:
    """Events as a frame (name, group, date, kind, note); refuses one after the cutoff."""
    from knowledge.shared.eda.data import cutoff

    raw = yaml.safe_load(Path(path or EVENTS_FILE).read_text())["events"]
    df = pd.DataFrame(raw)
    df["date"] = pd.to_datetime(df["date"])
    late = df[df["date"] > cutoff()]
    if len(late):
        raise ValueError(f"events after the exploratory cutoff: {list(late['name'])}")
    return df.sort_values("date").reset_index(drop=True)


def verify_events(
    returns: pd.Series,
    events: Optional[pd.DataFrame] = None,
    window: int = 5,
    k: float = 2.0,
) -> pd.DataFrame:
    """For each anchor, the largest |daily return| within ±``window`` sessions in units of
    the series' full-sample sd. A shock anchor should show a move ≥ ``k`` sd; start and end
    anchors are checked as local extremes of the cumulative level instead."""
    events = load_events() if events is None else events
    r = pd.Series(returns).dropna()
    sd = r.std()
    level = (1 + r).cumprod()
    rows = []
    for _, ev in events.iterrows():
        pos = r.index.searchsorted(ev["date"])
        if pos >= len(r):
            rows.append(
                {"event": ev["name"], "ok": False, "detail": "after the series"}
            )
            continue
        seg = r.iloc[max(0, pos - window) : pos + window + 1]
        z = float(seg.abs().max() / sd)
        if ev.get("kind") in ("start", "end"):
            lv = level.iloc[max(0, pos - 3 * window) : pos + 3 * window + 1]
            here = level.iloc[pos]
            is_ext = bool(
                np.isclose(here, lv.max(), rtol=0.03)
                or np.isclose(here, lv.min(), rtol=0.03)
            )
            rows.append(
                {
                    "event": ev["name"],
                    "date": r.index[pos].date(),
                    "max_abs_z": z,
                    "ok": is_ext,
                    "detail": "local extreme of the level"
                    if is_ext
                    else "not a local extreme",
                }
            )
        else:
            rows.append(
                {
                    "event": ev["name"],
                    "date": r.index[pos].date(),
                    "max_abs_z": z,
                    "ok": z >= k,
                    "detail": f"largest move {z:.1f} sd",
                }
            )
    return pd.DataFrame(rows).set_index("event")


__all__ = ["EVENTS_FILE", "load_events", "verify_events"]
