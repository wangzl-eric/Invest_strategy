"""The fixed calendar train / validation / test split (UP-22, owner decision DX43).

| segment    | dates                              | who sees it                                    |
|------------|------------------------------------|------------------------------------------------|
| train      | data start → 2021-12-31            | screens, reviews, EDA (panels and P7 looks)    |
| validation | 2022-01-01 → the run's cutoff      | screens, reviews (report-only), EDA panels only|
| test       | after the cutoff                   | the single final run only                      |

The cutoff is wherever the run's data stop: the research clock of a screen, or the
embargo boundary of a non-final review (both already enforced upstream), so no date
other than the train end is fixed here.

* **Purge (h+1 rule).** A screen label at *t* is the return from the open of *t+1* to
  the open of *t+1+h*, so the last ``h + 1`` trading days of the train segment have
  labels that reach into validation. They are dropped from the train IC. Daily realised
  returns (the review) have no label overlap, so the review passes ``purge=0``.
* **Short history.** When the data start after 2016-01-01 the train segment would be
  shorter than six years; the sample before the cutoff is then cut 70/30 by calendar
  time, and the method says so.

* **EDA (owner decision DX52).** The descriptive panels read to the exploratory cutoff.
  A predictive look (P7) reads the train segment only, to ``TRAIN_END`` for every card:
  the short-history rule does not move that date, so a card whose data start after it
  has no look (``knowledge.shared.eda.predictive``).

Display and the IS/OOS kill input only: every gate statistic is still computed on the
full sample before the cutoff.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

import pandas as pd

TRAIN_END = pd.Timestamp("2021-12-31")
SHORT_HISTORY_START = pd.Timestamp("2016-01-01")
SHORT_TRAIN_FRACTION = 0.70

FIXED = "fixed_calendar"
SHORT = "calendar_70_30_short_history"


def fixed_split(
    index: pd.DatetimeIndex,
    *,
    purge: int = 0,
    cutoff: Optional[pd.Timestamp] = None,
) -> Dict[str, Any]:
    """Boolean masks over ``index`` for the train and validation segments.

    Returns ``{"method", "train_end", "cutoff", "purge_days", "train", "validation"}``
    where ``train`` / ``validation`` are boolean ``pd.Series`` on ``index``. Dates after
    ``cutoff`` belong to neither (they are the test segment).
    """
    index = pd.DatetimeIndex(index).sort_values()
    if len(index) == 0:
        raise ValueError("empty index")
    first = index.min()
    last = index.max() if cutoff is None else index[index <= pd.Timestamp(cutoff)].max()
    if pd.isna(last):
        raise ValueError(f"no date on or before the cutoff {cutoff}")
    if first > SHORT_HISTORY_START:
        train_end = first + (last - first) * SHORT_TRAIN_FRACTION
        method = SHORT
    else:
        train_end = TRAIN_END
        method = FIXED
    in_sample = pd.Series(index <= last, index=index)
    train = pd.Series(index <= train_end, index=index) & in_sample
    validation = pd.Series(index > train_end, index=index) & in_sample
    if purge > 0 and train.any():
        drop = train[train].index[-int(purge) :]
        train.loc[drop] = False
    return {
        "method": method,
        "train_end": str(pd.Timestamp(train_end).date()),
        "cutoff": str(pd.Timestamp(last).date()),
        "purge_days": int(purge),
        "train": train,
        "validation": validation,
    }


def describe(split: Dict[str, Any]) -> Dict[str, Any]:
    """The JSON-safe part of :func:`fixed_split` (segment bounds and sizes)."""
    out: Dict[str, Any] = {
        k: split[k] for k in ("method", "train_end", "cutoff", "purge_days")
    }
    for seg in ("train", "validation"):
        m = split[seg]
        days = m[m].index
        out[seg] = {
            "start": str(days.min().date()) if len(days) else None,
            "end": str(days.max().date()) if len(days) else None,
            "n_days": int(len(days)),
        }
    return out


__all__ = [
    "FIXED",
    "SHORT",
    "SHORT_HISTORY_START",
    "SHORT_TRAIN_FRACTION",
    "TRAIN_END",
    "describe",
    "fixed_split",
]
