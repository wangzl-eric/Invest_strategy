"""IDEA-104 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2."""

from __future__ import annotations

from types import SimpleNamespace

from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import load_etf_panel

UNIVERSE: list = []  # tickers


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    panel = load_etf_panel(UNIVERSE, clock=clock)
    # Interest and FRED values on the same trading days (both from knowledge.shared.eda.data):
    #   days = panel["ret"].index
    #   cash = load_cash(days, clock=clock)
    #   fred = load_fred(["VIXCLS", "DGS10"], on=days, clock=clock)
    return SimpleNamespace(panel=panel)


@eda_check(link="who", implication="...", refuted_if="...")
def example_check(ctx):
    return Outcome("undecided", {}, "not written yet")
