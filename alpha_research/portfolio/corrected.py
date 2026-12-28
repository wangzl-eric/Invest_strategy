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
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
import yaml

from alpha_research.quant_data import pit
from alpha_research.signals import evaluate as ev
from knowledge.shared.guards import tied_books

#: the runs with a known fault, and the books a study booked again for them
FAULTS = Path(__file__).parents[1] / "research_pack/home/basket_faults.yaml"
DOLLAR = "data_lake/clean/fred/macro/global/native/series_id=DTWEXBGS/part-000.parquet"


class NeedsCorrectedDays(RuntimeError):
    """A saved book a study booked again was asked for without the study's days: what would come back is the book with
    the known fault. Not a ``ValueError``, so that no reader of saved files takes it for a book that cannot be read.
    """


def require_days(file: Path, days: Optional[pd.DataFrame]) -> None:
    """Raise when ``file`` is a book :data:`FAULTS` lists as booked again (``corrected``) and ``days`` is None."""
    file = Path(file)
    stages = file.parents[1]
    if days is not None or stages.name != "stages":  # a re-run takes the days' place
        return
    run = f"{stages.parents[1].name}@{stages.parent.name[:12]}"
    book = file.stem[len("portfolio_") :]
    for row in yaml.safe_load(FAULTS.read_text(encoding="utf-8")) or []:
        if str(row.get("run")) == run and book in (row.get("corrected") or {}):
            raise NeedsCorrectedDays(
                f"{run}: the {book} book has a known fault and a study booked it again; hand in those days "
                "(corrected=, home/strengths._corrected_days)"
            )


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
