"""Event study: zoom into one stretch of a book's history, in the owner's fixed format (G116, 2026-12-12).

    python -m alpha_research.backtests.reporting.event_study <run> --worst 3
    python -m alpha_research.backtests.reporting.event_study <run> --start 2020-02-19 --end 2020-03-31 --out <folder>

One interactive page per episode (hover, zoom, hide a line) and one picture per panel set for an email body, in the
order the episode is read: prices, positions, loss by holding, macro, liquidity. The format is built in: a calendar
axis with one slot per calendar day, a dot only on a trading day, closed days blank with the line broken there,
nothing filled, a value missing on a trading day counted, weekly series as unjoined dots. No backtest is run.

It lives under ``alpha_research`` because the review reports and the notebooks under ``knowledge`` can both import
it here; ``alpha_research`` may not import ``knowledge``. Guide: ``docs/guides/event_study.md``.
"""

from .book import Book, EventStudyError, Window, load_run, worst_stretches
from .panels import SECTIONS, Mark, Phase, Study, build
from .render import page, picture, write

__all__ = [
    "SECTIONS",
    "Book",
    "EventStudyError",
    "Mark",
    "Phase",
    "Study",
    "Window",
    "build",
    "load_run",
    "page",
    "picture",
    "worst_stretches",
    "write",
]
