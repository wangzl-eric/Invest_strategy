"""The holdings of the books a study booked again for a run with a known fault (``basket_faults.yaml``, G314).

Two recorded screens were booked again after a fault (G296, G302): the study saved each corrected day's ``gross``,
``net`` and money held, but no holdings. This module makes the holdings again **from the same saved scores, by the same
rule the study used** (``knowledge/studies/2026-12-24_what_gets_in/correct_017.py`` and ``correct_051.py``), and
``held.at_open`` accepts them only when they give the study's days back to 1e-9, net and money held. Accounting only:
no screen is run, nothing is written, nothing after the run's last day is read.

A new correction needs a rule here. Until it has one its books are not marked at the close, and a page says so.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from alpha_research.quant_data import pit
from alpha_research.signals import evaluate as ev
from knowledge.shared.guards import tied_books

DOLLAR = "data_lake/clean/fred/macro/global/native/series_id=DTWEXBGS/part-000.parquet"


def _signal_of(file: Path) -> str:
    """The run's signal id, from ``<data>/signal_runs/<id>/<hash>/stages*/05_portfolio/<file>``."""
    return Path(file).parents[3].name


def inputs(file: Path) -> List[Path]:
    """Files a rule reads that the run did not save."""
    if _signal_of(file) == "dollar_trend_idea051":
        return [Path(file).parents[6] / DOLLAR]
    return []


def target(
    file: Path, book: str, scores: pd.DataFrame, told: Dict[str, Any], names: int
) -> pd.DataFrame:
    """The corrected unit-gross positions of one book, before the rebalance days."""
    run = _signal_of(file)
    if run == "dollar_trend_idea051":
        scores = _released(file, scores)
    elif run != "credit_equity_wedge_idea017":
        raise LookupError(f"no rule that rebuilds the corrected books of {run}")
    if book == "signal":
        return ev.positions(scores, told["scope"], told["kind"])
    name, positions = ev.long_only_book(scores, told["scope"], names)
    if name != book:
        raise LookupError(f"the screen's long-only book is {name}, not {book}")
    if run == "credit_equity_wedge_idea017":  # equal scores share the place
        positions = tied_books.share_equally(scores, int(name.split("_")[1]))
    return positions


def _released(file: Path, scores: pd.DataFrame) -> pd.DataFrame:
    """IDEA-051's score (minus the 63-session log change of the dollar) with each value usable from its release."""
    raw = pd.read_parquet(Path(file).parents[6] / DOLLAR, columns=["date", "value"])
    dollar = pd.Series(
        raw["value"].to_numpy(float), index=pd.to_datetime(raw["date"])
    ).sort_index()
    dollar = dollar.loc[: scores.index.max()].dropna()
    available = pit.available_dates("DTWEXBGS", dollar.index)
    level = pd.Series(dollar.to_numpy(), index=available).groupby(level=0).last()
    level = level.reindex(level.index.union(scores.index)).ffill().reindex(scores.index)
    s = -(np.log(level) - np.log(level.shift(63)))
    return pd.DataFrame({c: s for c in scores.columns}).where(scores.notna())
