"""IDEA-117: everything with a number made from a settle (eda_plan.md 5.5, the price part of 5.6, 5.7).

Written 2026-12-27 (goal G304) before any data run. **These numbers stay on this Mac:**
``outputs.py`` writes them to ``data/`` only, which git ignores. What leaves this file for the
repo is ``answers``: per row one of three words and a sentence without a digit.

No price after a positions day is read anywhere here. The cost asks the contract *calendar*
whether a leg must change its contract while it is held; it knows no price of those days.
"""

from __future__ import annotations

from importlib import import_module
from pathlib import Path
from typing import Dict, NamedTuple

import numpy as np
import pandas as pd

_HERE = f"knowledge.studies.{Path(__file__).resolve().parent.name}"
measure = import_module(f"{_HERE}.measure")
words = import_module(f"{_HERE}.words")
tables = import_module(f"{_HERE}.position_tables")
part, by_class, pick = tables.part, tables.by_class, tables.pick

PERIODS = ("to 2021", "before 2018", "2018 to 2021")
WEEKS_BACK = 5  # this week and the four before
EVERY_WEEK, ON_LEGS = "all complete class-weeks", "legs of the pairs (larger by itself)"
DECIDES = {"ticks": 1.0, "rolls": True}  # one tick plus fee, rolls inside


# ------------------------------------------- 5.5: is it only the price of the last weeks


def explained(ctx) -> pd.DataFrame:
    """$V$. All complete class-weeks decide; beside them the legs alone (larger by itself, plan
    5.5), the same without grains, and each class alone."""
    lags = [ctx.price.rho.shift(k) for k in range(WEEKS_BACK)]
    without = {c: ms for c, ms in ctx.classes.items() if c != "grains"}
    cases = [
        (EVERY_WEEK, ctx.classes, None),
        (f"{EVERY_WEEK}, without grains", without, None),
        (ON_LEGS, ctx.classes, ctx.legs),
        (f"{ON_LEGS}, without grains", without, ctx.legs),
        *[(f"{c} alone", {c: ms}, None) for c, ms in ctx.classes.items()],
    ]
    rows = []
    for sample, classes, only in cases:
        for window in PERIODS:
            z = ctx.z.loc[ctx.windows[window]]
            got = measure.explained_share(z, lags, classes, only=only)
            line = {"sample": sample, "window": window, "V": got["V"]}
            b = {f"b{k}": v for k, v in enumerate(got["b"])}
            rows.append({**line, **b, "market-weeks": int(got["n"].sum())})
    return pd.DataFrame(rows)


def with_funds(ctx) -> pd.DataFrame:
    """Per class the share of pairs in which the market the funds bought most rose more, in its
    own usual weeks, than the one they sold most."""
    found = measure.moved_with_funds(ctx.pairs, ctx.price.rho)
    rows = []
    for window in PERIODS:
        by = part(found, ctx.windows[window]).groupby("cls", sort=False)["agrees"]
        rows.append(by_class(by.mean(), by.size(), ctx.classes, window=window))
    return pd.DataFrame(rows)


def price_alone(ctx) -> pd.DataFrame:
    """Per class the share of our pairs that the price of the same week would also pick: buy the
    lowest move, sell the highest, among the class's markets with a move that week."""
    rho, same = ctx.price.rho, []
    pairs = part(ctx.pairs, ctx.windows["to 2021"])
    for pair in pairs.itertuples():
        moves = rho.reindex(columns=ctx.classes[pair.cls]).loc[pair.week].dropna()
        usable = len(moves) >= measure.MIN_MARKETS and {pair.buy, pair.sell} <= set(
            moves.index
        )
        pick_same = (
            (moves.idxmin(), moves.idxmax()) == (pair.buy, pair.sell)
            if usable
            else None
        )
        same.append(np.nan if pick_same is None else float(pick_same))
    found = pairs.assign(same=same).dropna(subset=["same"])
    rows = []
    for window in PERIODS:
        by = part(found, ctx.windows[window]).groupby("cls", sort=False)["same"]
        rows.append(by_class(by.mean(), by.size(), ctx.classes, window=window))
    return pd.DataFrame(rows)


# -------------------------------------------- 5.6: carry, momentum and all five together


def held_already(ctx) -> pd.DataFrame:
    """Likeness of the fast and the slow signal with carry and momentum, and the share that all
    the orders we may hold already explain together, by ranks."""
    held = {"carry": ctx.price.carry, "momentum": ctx.price.momentum}
    levels = [ctx.lean, ctx.level, *held.values()]
    signals = {tables.FAST: (ctx.z, [ctx.q, *levels]), tables.SLOW: (ctx.q, levels)}
    rows = []
    for order, (signal, together) in signals.items():
        for window in PERIODS:
            here = signal.loc[ctx.windows[window]]
            line = {"order": order, "window": window}
            for name, other in held.items():
                line[f"L with {name}"] = measure.likeness(here, other, ctx.classes)
            joint = measure.explained_share(here, together, ctx.classes, ranks=True)
            rows.append({**line, "share explained together": joint["V"]})
    return pd.DataFrame(rows)


# --------------------------------------------------------------- 5.7: can it pay the cost


def pair_cost(ctx, ticks: float, rolls: bool) -> pd.DataFrame:
    """$K$ of every pair to 2021 that could have been entered. NaN where a leg has no settle above
    zero, no usual move or no contract that week."""
    pairs = part(ctx.pairs, ctx.windows["to 2021"])
    side = {}
    for s in ("buy", "sell"):
        legs = pairs.rename(columns={s: "market"})
        price = measure.at_legs(legs, ctx.price.settle)
        facts = ctx.facts.loc[legs["market"]]
        numbers = zip(facts["tick_usd"], facts["fee"], price, facts["multiplier"])
        cost = [
            measure.one_way_cost(*n, ticks) if n[2] > 0 else np.nan for n in numbers
        ]
        change = measure.at_legs(legs, ctx.price.change)
        side[s] = (np.array(cost), measure.at_legs(legs, ctx.price.sigma), change)
    (c_1, vol_1, r_1), (c_2, vol_2, r_2) = side["buy"], side["sell"]
    w_1, w_2 = measure.equal_risk(vol_1, vol_2)
    if not rolls:
        r_1, r_2 = 0 * r_1, 0 * r_2
    k = measure.round_trip(c_1, c_2, w_1, w_2, r_1, r_2)
    return pairs.assign(cost_buy=c_1, cost_sell=c_2, K=np.asarray(k, dtype=float))


def cost(ctx) -> pd.DataFrame:
    """$K$ per class and as the mean of the classes: at one tick (this decides, 2018 to 2021) and
    at half a tick, with and without rolls, in both periods."""
    rows = []
    for ticks in (1.0, 0.5):
        for rolls in (True, False):
            found = pair_cost(ctx, ticks, rolls).dropna(subset=["K"])
            for window in PERIODS:
                by = part(found, ctx.windows[window]).groupby("cls", sort=False)["K"]
                labels = {"window": window, "ticks": ticks, "rolls": rolls}
                rows.append(by_class(by.mean(), by.size(), ctx.classes, **labels))
    return pd.DataFrame(rows)


def cost_by_market(ctx) -> pd.DataFrame:
    """One trade in one contract at one tick plus fee, 2018 to 2021, for the markets that are
    really picked: their true spread has to be found before any return."""
    found = part(pair_cost(ctx, **DECIDES), ctx.windows["2018 to 2021"])
    legs = pd.concat(
        [
            found[[s, f"cost_{s}"]].set_axis(["market", "one way"], axis=1)
            for s in ("buy", "sell")
        ]
    )
    return (
        legs.groupby("market")["one way"].agg(["size", "median", "max"]).reset_index()
    )


# ------------------------------------------------- what may leave this file for the repo


class Answer(NamedTuple):
    status: str
    sentence: str  # without a digit
    numbers: Dict[str, float]  # for ``data/`` only


def _price_row(ctx) -> Answer:
    table = explained(ctx)
    v = {w: float(pick(table, sample=EVERY_WEEK, window=w)["V"]) for w in PERIODS}
    status = words.not_only_last_weeks_price(*v.values())
    sentence = {
        "holds": "the price of the last five weeks explains at most half of the position change, "
        "in the whole period and in both parts of it",
        "undecided": "price says more than everything else together in at least one period, but "
        "not nearly all over the whole period",
        "refuted": "price explains nearly all of the position change: this is weekly price "
        "reversal under another name",
    }
    return Answer(status, sentence[status], v)


def _with_funds_row(ctx) -> Answer:
    line = pick(with_funds(ctx), window="to 2021")
    status = words.price_moves_with_funds(line["mean"])
    sentence = {
        "holds": "in most pairs the market the funds bought most rose more than the one they "
        "sold most",
        "undecided": "the market the funds bought most rose more somewhat more often than not",
        "refuted": "the market the funds bought most did not rise more often than the other one",
    }
    left = (
        f"; left out for too few pairs: {line['left out']}" if line["left out"] else ""
    )
    return Answer(
        status, sentence[status] + left, {"share of pairs": float(line["mean"])}
    )


def _cost_row(ctx) -> Answer:
    line = pick(cost(ctx), window="2018 to 2021", **DECIDES)
    status = words.can_pay_cost(line["mean"])
    left = line["left out"].split()
    named = {c: words.can_pay_cost(line[c]) for c in ctx.classes if c not in left}
    said = [f"{c} {word}" for c, word in named.items()] + [
        f"{c} too few pairs" for c in left
    ]
    above = [c for c, word in named.items() if word != words.HOLDS]
    tail = f"; above the line for holding: {', '.join(above)}" if above else ""
    sentence = f"by class: {', '.join(said)}{tail}; no spread was measured, so holds means not ruled out"
    return Answer(status, sentence, {c: float(line[c]) for c in [*ctx.classes, "mean"]})


ROWS = {
    "not_only_last_weeks_price": _price_row,
    "price_moves_with_funds": _with_funds_row,
    "can_pay_cost": _cost_row,
}


def answers(ctx) -> pd.DataFrame:
    """The three rows with the numbers behind their word, for ``data/``."""
    found = {name: row(ctx) for name, row in ROWS.items()}
    lines = [
        {"row": name, "status": a.status, "number": k, "value": v}
        for name, a in found.items()
        for k, v in a.numbers.items()
    ]
    return pd.DataFrame(lines)


def all_tables(ctx) -> Dict[str, pd.DataFrame]:
    """Name of the file -> table. ``ctx`` is the full context."""
    makers = (
        answers,
        explained,
        with_funds,
        price_alone,
        held_already,
        cost,
        cost_by_market,
    )
    return {f.__name__: f(ctx) for f in makers}
