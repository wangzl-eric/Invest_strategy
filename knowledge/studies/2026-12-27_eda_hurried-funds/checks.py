"""IDEA-117 EDA: the eleven rows of eda_plan.md section 4.

Written 2026-12-27 (goal G304) before any data run. The lines stand in ``words.py``, the numbers
come from ``position_tables.py`` and, for the three rows made from exchange prices, from
``price_tables.py``. ``build_context`` hands out weekly tables that end on each week's positions
day, never a price panel; the two cut dates are applied in ``readers.py``.

    python -m knowledge.shared.eda run knowledge/studies/2026-12-27_eda_hurried-funds
    python knowledge/studies/2026-12-27_eda_hurried-funds/outputs.py      # tables, end word
"""

from __future__ import annotations

from importlib import import_module
from pathlib import Path

from knowledge.shared.eda.checks import Outcome, eda_check

_HERE = f"knowledge.studies.{Path(__file__).resolve().parent.name}"
calc, measure = import_module(f"{_HERE}.calc"), import_module(f"{_HERE}.measure")
context, words = import_module(f"{_HERE}.context"), import_module(f"{_HERE}.words")
tables = import_module(f"{_HERE}.position_tables")
price_tables = import_module(f"{_HERE}.price_tables")

# What each row may do to the end word (plan section 6).
ROLE = {
    "data_suffice": "condition",
    "who_takes_the_other_side": "decides",
    "hurry_is_over": "decides",
    "can_pay_cost": "decides",
    "not_only_last_weeks_price": "decides",
    "price_moves_with_funds": "named",
    "funds_keep_adding": "named",
    "hurry_in_violent_weeks": "named",
    "funds_do_not_undo_in_week_1": "named",
    "takers_since_2021": "named",
    "enough_pairs_beside_a_heavy_lean": "named",
}
# Rows made from exchange prices: no number and no digit of theirs is ever committed.
PRICE_ROWS = ("not_only_last_weeks_price", "price_moves_with_funds", "can_pay_cost")
FILE_ROWS = (
    "data_suffice",
)  # counts weeks in the CME files: its numbers stay on this Mac too (G315)


def build_context():
    """The weekly tables of ``context.assemble`` and the three the notebook shows."""
    readers = import_module(f"{_HERE}.readers")
    positions, calendar = readers.positions(), readers.sessions()
    ctx = context.assemble(
        calc,
        measure,
        positions,
        readers.releases(),
        calendar,
        readers.vix_on(positions.days),
        readers.weekly_prices(positions.days, calendar),
        readers.contract_facts(),
        readers.CLASSES,
        readers,
        readers.weekly.must_change,
    )
    shown = context.public(ctx)
    ctx.audit = tables.audit(shown)
    ctx.clear_weeks_by_year = tables.by_year(shown)
    likeness = tables.likeness(shown)
    ctx.likeness_positions = likeness[likeness["window"].isin(tables.PERIODS)]
    return ctx


# ------------------------------------------------------------------- small helpers


def _left_out(line) -> str:
    names = line["left out"]
    return f"left out for fewer than 20 pairs: {names}" if names else ""


def _note(*parts: str) -> str:
    return "; ".join(p for p in parts if p)


def _pairs(line) -> int:
    return int(line.filter(like="pairs ").sum())


def _words_only(name: str, ctx) -> Outcome:
    """A row made from exchange prices leaves one of three words and a sentence, no number and no
    digit. An error tells only its kind here, because its own text may hold a price."""
    try:
        answer = price_tables.ROWS[name](ctx)
    except Exception as exc:  # noqa: BLE001
        kind = type(exc).__name__
        raise RuntimeError(f"{name}: {kind}; outputs.py shows it on this Mac") from None
    if any(c.isdigit() for c in answer.sentence):
        raise ValueError(f"{name}: a digit in the sentence")
    return Outcome(answer.status, {}, answer.sentence)


# ------------------------------------------------------------------------ the rows


@eda_check(
    link="trace",
    implication=(
        "positions, scale, price move and release day are there together in nearly every "
        "week"
    ),
    refuted_if="below 0.80 over the ten years in two or more classes",
)
def data_suffice(ctx):
    share = tables.complete_share(context.public(ctx)).set_index("reports of")
    ten, years = (
        share.loc["2012 to 2021"],
        share.loc[[str(y) for y in range(2012, 2022)]],
    )
    low = years.min()
    below = [
        c for c in ten.index if ten[c] < words.DATA_HOLDS or low[c] < words.DATA_LOW
    ]
    note = f"below one of the two lines: {', '.join(below)}" if below else ""
    return Outcome(words.data_suffice(ten.to_dict(), years), {}, note)


def _taken(table, window="whole", side="both", taker="PM"):
    return tables.pick(table, sample="legs", window=window, side=side, taker=taker)


@eda_check(
    link="who",
    implication="in clear weeks producers and merchants take most of what funds trade",
    refuted_if="PM share below 0.5 over the whole period",
)
def who_takes_the_other_side(ctx):
    table = tables.takers(context.public(ctx))
    whole = _taken(table)
    cuts = {
        w: float(_taken(table, window=w)["mean"]) for w in ("before 2018", "from 2018")
    }
    sides = ("funds buying", "funds selling")
    cuts |= {s: float(_taken(table, side=s)["mean"]) for s in sides}
    numbers = {"PM": float(whole["mean"]), **{f"PM {k}": v for k, v in cuts.items()}}
    numbers["PM without grains"] = float(whole["without grains"])
    numbers |= {k: float(_taken(table, taker=k)["mean"]) for k in ("SD", "OR", "NR")}
    numbers["pairs"] = _pairs(whole)
    less = [c for c in ctx.classes if whole[c] < words.HALF]
    note = f"producers have less than half in {', '.join(less)}" if less else ""
    status = words.who_takes_the_other_side(whole["mean"], list(cuts.values()))
    return Outcome(status, numbers, _note(note, _left_out(whole)))


def _goes_on(table, number, window="whole"):
    return tables.pick(table, sample="legs", window=window, number=number)


@eda_check(
    link="trace",
    implication="the funds have mostly finished when we would hold",
    refuted_if="$C_2$ above 0.25 over the whole period",
)
def hurry_is_over(ctx):
    table = tables.waves(context.public(ctx))
    whole, before, after = (_goes_on(table, "C2", w) for w in tables.PERIODS)
    numbers = {
        "C2": float(whole["mean"]),
        "C2 before 2018": float(before["mean"]),
        "C2 from 2018": float(after["mean"]),
        "C2 without grains": float(whole["without grains"]),
        **{k: float(_goes_on(table, k)["mean"]) for k in ("C1", "C3", "C4")},
        "pairs": _pairs(whole),
    }
    status = words.hurry_is_over(whole["mean"], before["mean"], after["mean"])
    return Outcome(status, numbers, _left_out(whole))


@eda_check(
    link="returns",
    implication="the published 0.30% is at least twice the cost of one round trip of the pair",
    refuted_if="cost above 0.30% in 2018 to 2021",
)
def can_pay_cost(ctx):
    return _words_only("can_pay_cost", ctx)


@eda_check(
    link="failure:price_only",
    implication="the position change says something the last five weeks of price do not",
    refuted_if="$V$ above 0.8 over the whole period",
)
def not_only_last_weeks_price(ctx):
    return _words_only("not_only_last_weeks_price", ctx)


@eda_check(
    link="pressure",
    implication=(
        "the price moved the funds' way in the same week, so there is something to give "
        "back"
    ),
    refuted_if="at most 50%",
)
def price_moves_with_funds(ctx):
    return _words_only("price_moves_with_funds", ctx)


@eda_check(
    link="failure:news",
    implication="if the change carried news, funds would still be adding after our exit",
    refuted_if="at least 60%",
)
def funds_keep_adding(ctx):
    line = _goes_on(tables.waves(context.public(ctx)), tables.SAME_WAY)
    numbers = {
        "same way": float(line["mean"]),
        "without grains": float(line["without grains"]),
    }
    numbers["pairs"] = _pairs(line)
    return Outcome(words.funds_keep_adding(line["mean"]), numbers, _left_out(line))


@eda_check(
    link="failure:high_vol",
    implication="the hurry is also over in violent weeks",
    refuted_if="$C_2$ above 0.25 in violent weeks",
)
def hurry_in_violent_weeks(ctx):
    table = tables.waves(context.public(ctx))
    violent, other = (
        _goes_on(table, "C2", f"VIX {w} 25") for w in ("above", "at most")
    )
    numbers = {
        "C2 violent": float(violent["mean"]),
        "C2 other weeks": float(other["mean"]),
        "violent weeks": len(ctx.windows["VIX above 25"]),
        "pairs": _pairs(violent),
    }
    if set(str(violent["left out"]).split()) == set(ctx.classes):
        # First run, 2026-12-28: no class has the 20 pairs of plan section 3, so there is no mean to
        # hold against the line. The line stays; the row says that these weeks are too few.
        del numbers["C2 violent"]
        return Outcome(words.UNDECIDED, numbers, "too few pairs in every class")
    return Outcome(
        words.hurry_in_violent_weeks(violent["mean"]), numbers, _left_out(violent)
    )


@eda_check(
    link="failure:over_early",
    implication="funds are not already undoing the trade in the first week",
    refuted_if="$C_1$ below -0.25",
)
def funds_do_not_undo_in_week_1(ctx):
    line = _goes_on(tables.waves(context.public(ctx)), "C1")
    numbers = {
        "C1": float(line["mean"]),
        "without grains": float(line["without grains"]),
    }
    numbers["pairs"] = _pairs(line)
    return Outcome(
        words.funds_do_not_undo_in_week_1(line["mean"]), numbers, _left_out(line)
    )


@eda_check(
    link="failure:post_2021",
    implication="producers still take most of it from 2021 on",
    refuted_if="PM share below 0.5",
)
def takers_since_2021(ctx):
    table = tables.takers(context.public(ctx))
    lines = {k: _taken(table, window="from 2021", taker=k) for k in measure.OTHERS}
    numbers = {k: float(line["mean"]) for k, line in lines.items()}
    numbers["PM without grains"] = float(lines["PM"]["without grains"])
    numbers["pairs"] = _pairs(lines["PM"])
    status = words.takers_since_2021(numbers["PM"])
    return Outcome(status, numbers, _left_out(lines["PM"]))


@eda_check(
    link="failure:slow_lean",
    implication=(
        "the part of the trade for which a payment was published happens often enough to "
        "be a habit"
    ),
    refuted_if="fewer than 12 a year, four classes together",
)
def enough_pairs_beside_a_heavy_lean(ctx):
    table = tables.heavy_side(context.public(ctx))

    def a_year(many, lean="producers"):
        labels = {"lean of": lean, "window": "whole", "legs on the heavy side": many}
        return float(tables.pick(table, **labels)["a year"])

    numbers = {f"{many} a year": a_year(many) for many in ("both", "one", "none")}
    numbers["both a year, old commercials"] = a_year("both", tables.OLD)
    status = words.enough_pairs_beside_a_heavy_lean(numbers["both a year"])
    return Outcome(status, numbers, "")
