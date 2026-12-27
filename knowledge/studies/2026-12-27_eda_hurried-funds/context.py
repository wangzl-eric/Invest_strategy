"""IDEA-117: the weekly tables every row and table of eda_plan.md is computed from.

Written 2026-12-27 (goal G304) before any data run. ``assemble`` puts the pieces of the readers
together; it opens no file. Every table is positions day x market. All that is made from a price
stands apart in ``ctx.price``: its numbers stay on this Mac. ``public(ctx)`` is the context
without that part, and every table for the repo is made from it. What it still knows of prices is
presence only: one bit per market and week (``has_price``) and the dates the files lack.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Dict, Mapping

import numpy as np
import pandas as pd


def part(table: pd.DataFrame, weeks: pd.DatetimeIndex) -> pd.DataFrame:
    """The rows of these weeks: by the ``week`` column of a list of pairs or legs, else by the
    index of a weekly table."""
    if "week" in table.columns:
        return table[table["week"].isin(weeks)].reset_index(drop=True)
    return table.loc[table.index.isin(weeks)]


def windows(
    days: pd.DatetimeIndex, vix: pd.Series, dates
) -> Dict[str, pd.DatetimeIndex]:
    """The plan's periods as lists of weeks; a week belongs to the period of its positions day.
    Those that end in 2021 are for everything made from a price, the VIX included. A week without
    a VIX close is in neither of the two last ones."""
    whole = days[(days >= dates.FIRST_REPORT) & (days <= dates.POSITIONS_END)]
    early = whole[whole <= dates.PRICE_END]
    level = vix.reindex(early)
    return {
        "whole": whole,
        "before 2018": whole[whole < dates.CUT],
        "from 2018": whole[whole >= dates.CUT],
        "from 2021": whole[whole >= dates.SINCE],
        "to 2021": early,
        "2018 to 2021": early[early >= dates.CUT],
        "VIX above 25": early[(level > dates.VIOLENT).to_numpy()],
        "VIX at most 25": early[(level <= dates.VIOLENT).to_numpy()],
    }


def leg_changes(
    contracts: pd.DataFrame, plan: pd.DataFrame, must_change
) -> pd.DataFrame:
    """Per week and market: has a leg entered that week to change its contract before day 10?
    Contract calendar only. NaN when the week cannot be entered or no contract is known.
    """
    out = np.full(contracts.shape, np.nan)
    for i, (week, held) in enumerate(contracts.iterrows()):
        line = plan.loc[week]
        if not line["enterable"]:
            continue
        for k, contract in enumerate(held):
            if isinstance(contract, str):
                market = contracts.columns[k]
                out[i, k] = must_change(
                    market, contract, line["entry_date"], line["exit_date"]
                )
    return pd.DataFrame(out, index=contracts.index, columns=contracts.columns)


def assemble(
    calc,
    measure,
    positions: SimpleNamespace,
    releases: pd.DataFrame,
    calendar: pd.DatetimeIndex,
    vix: pd.Series,
    prices: SimpleNamespace,
    facts: pd.DataFrame,
    classes: Mapping[str, list],
    dates,
    must_change,
) -> SimpleNamespace:
    """The context of the checks. ``dates`` carries the plan's dates (the module ``readers``)."""
    funds, oi = positions.net["MM"], positions.oi
    x = calc.weekly_change(funds, oi)
    size = calc.usual_size(x)
    z = calc.scaled(x, size)
    changes = {k: calc.weekly_change(positions.net[k], oi) for k in measure.OTHERS}
    ratio = calc.ratio_change(funds, oi)
    lean = calc.slow_lean(positions.long, positions.short)
    plan = releases.join(calc.schedule(releases["published"], calendar))
    span = windows(positions.days, vix, dates)
    whole = span["whole"]
    pairs = calc.enterable_only(calc.pairs(z.loc[whole], classes), plan)
    has_price = prices.rho.notna().reindex(index=positions.days, columns=oi.columns)
    return SimpleNamespace(
        classes={c: list(ms) for c, ms in classes.items()},
        markets=list(oi.columns),
        days=positions.days,
        windows=span,
        years={str(y): whole[whole.year == y] for y in sorted(set(whole.year))},
        net=positions.net,
        oi=oi,
        x=x,
        size=size,
        z=z,
        ratio_z=calc.scaled(ratio, calc.usual_size(ratio)),
        xhat={k: calc.scaled(v, size) for k, v in changes.items()},
        old_xhat=calc.scaled(calc.weekly_change(positions.old_net, oi), size),
        # the producers' change with its sign turned, in the producers' own usual weeks
        turned=-calc.scaled(changes["PM"], calc.usual_size(changes["PM"])),
        lean=lean,
        q=calc.against_own_past(lean),
        old_lean=calc.slow_lean(positions.old_long, positions.old_short),
        level=funds / oi.where(oi > 0),
        plan=plan,
        # the pairs that could have been entered, their legs, and every clear market-week
        pairs=pairs,
        legs=measure.legs(pairs),
        market_weeks=measure.clear_market_weeks(z.loc[whole], classes),
        has_price=has_price.fillna(False).astype(bool),
        holes=prices.holes,
        facts=facts,
        price=SimpleNamespace(
            rho=prices.rho,
            sigma=prices.sigma,
            settle=prices.settle,
            carry=prices.carry,
            momentum=prices.momentum,
            change=leg_changes(prices.contract, plan, must_change),
        ),
    )


def public(ctx: SimpleNamespace) -> SimpleNamespace:
    """The context without its price part."""
    return SimpleNamespace(**{k: v for k, v in vars(ctx).items() if k != "price"})
