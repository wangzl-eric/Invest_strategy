"""IDEA-117: the tables for the repo (eda_plan.md 5.1 to 5.4, the positions part of 5.6, panel P1).

Written 2026-12-27 (goal G304) before any data run. Every function is handed
``context.public(ctx)``: positions, release days, the marked violent weeks and *which* weeks have
a price, but no number made from a price. The rows of ``checks.py`` read their numbers off these
tables, so a row and its table cannot differ.
"""

from __future__ import annotations

from importlib import import_module
from pathlib import Path
from typing import Dict, List, Mapping

import numpy as np
import pandas as pd

_HERE = f"knowledge.studies.{Path(__file__).resolve().parent.name}"
calc = import_module(f"{_HERE}.calc")
measure = import_module(f"{_HERE}.measure")
part = import_module(f"{_HERE}.context").part

PERIODS = ("whole", "before 2018", "from 2018")
SIDES = {"both": (-1, 1), "funds buying": (1,), "funds selling": (-1,)}
SAMPLES = {"legs": "legs", "all clear market-weeks": "market_weeks"}
SAME_WAY = "same way in weeks 3 and 4"
OLD = "commercials of the old report"
FAST, SLOW = "funds", "slow lean against its own past"
HEAVY, UNKNOWN = {2: "both", 1: "one", 0: "none"}, "no lean known"

# ---------------------------------------------------------------------- one line


def by_class(values: pd.Series, n: pd.Series, classes, **labels) -> dict:
    """One line of a table: a number per class, their mean (each class the same weight, a class
    with fewer than 20 pairs left out and named), the mean without grains, the pairs behind.
    """
    names = list(classes)
    values = values.reindex(names).astype(float)
    n = n.reindex(names).fillna(0).astype(int)
    mean, left_out = measure.class_mean(values, n)
    without = measure.class_mean(values.drop("grains", errors="ignore"), n)[0]
    counts = {f"pairs {c}": int(k) for c, k in n.items()}
    line = {**labels, **values.to_dict(), "mean": mean, "without grains": without}
    return {**line, "left out": " ".join(left_out), **counts}


def pick(table: pd.DataFrame, **labels) -> pd.Series:
    """The one line of a table that carries these labels."""
    hit = table
    for name, value in labels.items():
        hit = hit[hit[name] == value]
    if len(hit) != 1:
        raise KeyError(f"{len(hit)} lines carry {labels}")
    return hit.iloc[0]


# ------------------------------------- 5.1: are the weeks complete, what comes late


def complete(ctx) -> pd.DataFrame:
    """Report x class: at least three markets with a change, a scale and a price move that week,
    and a publication day."""
    there = (ctx.x.notna() & ctx.z.notna() & ctx.has_price).loc[ctx.windows["to 2021"]]
    known = ctx.plan["published"].reindex(there.index).notna()
    enough = {
        c: there[ms].sum(axis=1) >= measure.MIN_MARKETS for c, ms in ctx.classes.items()
    }
    return pd.DataFrame({c: ok & known for c, ok in enough.items()})


def complete_share(ctx) -> pd.DataFrame:
    """Per year and for the ten years that decide: the share of complete class-weeks."""
    weeks = complete(ctx)
    year = pd.Series(weeks.index.year, index=weeks.index)
    out = weeks.groupby(year).mean()
    out.index = [str(y) for y in out.index]
    out.loc["2012 to 2021"] = weeks[year.between(2012, 2021)].mean()
    return out.rename_axis("reports of").reset_index()


def late_reports(ctx) -> pd.DataFrame:
    """The weeks in which nobody may pretend to have traded as usual: a day lost, no entry at
    all, or a day that rests on a second source."""
    plan = ctx.plan.loc[ctx.windows["whole"]]
    odd = plan[(plan["lost"] > 0) | plan["second_source"]]
    columns = ["published", "second_source", "cause", "u", "e", "enterable", "lost"]
    return odd[columns].rename_axis("positions day").reset_index()


def late_by_year(ctx) -> pd.DataFrame:
    """By year and cause: the reports that lose a day and those that cannot be entered."""
    plan = ctx.plan.loc[ctx.windows["whole"]]
    flags = pd.DataFrame(
        {"loses a day": plan["lost"] == 1, "no entry": ~plan["enterable"]}
    )
    keys = [plan.index.year.rename("year"), plan["cause"].to_numpy()]
    out = flags.groupby(keys).sum()
    out.insert(0, "reports", plan.groupby(keys).size())
    return out.rename_axis(["year", "cause"]).reset_index()


def late_days(ctx) -> pd.DataFrame:
    """$D$: the part of all holding days that late reports take, over the speaking class-weeks;
    beside it the same over all reports."""
    talk, rows = calc.speaks(ctx.z, ctx.classes), []
    for window in (*PERIODS, "to 2021"):
        weeks = ctx.windows[window]
        lost = ctx.plan["lost"].loc[weeks]
        said = lost.repeat(talk.loc[weeks].sum(axis=1).to_numpy())
        line = {
            "window": window,
            "speaking class-weeks": len(said),
            "days lost": int(said.sum()),
        }
        both = {
            "share lost": calc.late_share(said),
            "all reports": calc.late_share(lost),
        }
        rows.append({**line, **both})
    return pd.DataFrame(rows)


def missing_sessions(ctx) -> pd.DataFrame:
    """Sessions the calendar has and the price files lack: holes in the files, never counted as
    days lost to the CFTC."""
    rows = [(m, day) for m, days in ctx.holes.items() for day in days]
    return pd.DataFrame(rows, columns=["market", "session"])


# ------------------------------------------------- 5.2: how often does it speak


def forms(ctx) -> dict:
    """The main version, the two other versions of the plan, and the slow form with "the same table"
    (plan 5.2): by class and for all 20 markets together."""
    together = {"all 20": ctx.markets}
    return {
        FAST: (ctx.z, ctx.classes, "lowest"),
        "funds, all 20 together": (ctx.z, together, "lowest"),
        "producers turned round": (ctx.turned, ctx.classes, "lowest"),
        SLOW: (ctx.q, ctx.classes, "highest"),
        f"{SLOW}, all 20 together": (ctx.q, together, "highest"),
    }


def speech(ctx, score, classes: Mapping[str, list], buy: str, at: float) -> List[dict]:
    """One form at one level, per window, year and class, with what pure noise would give. An
    episode belongs to the week it starts in and keeps its full length; ``same pair`` is $F$ over
    all speaking weeks."""
    talk = calc.speaks(score, classes, at)
    starts = calc.episode_starts(talk)
    clear = calc.clear(score, at).abs()
    said = calc.pairs(score.loc[ctx.windows["whole"]], classes, at, buy)
    entered = calc.enterable_only(said, ctx.plan)
    lasted = pd.concat(
        [
            pd.DataFrame(
                {
                    "week": talk.index[starts[c]],
                    "cls": c,
                    "n": np.array(calc.episode_lengths(talk[c]), dtype=float),
                }
            )
            for c in classes
        ]
    )
    rows = []
    for window, weeks in {**ctx.windows, **ctx.years}.items():
        if not len(weeks):
            continue
        years = len(weeks) / calc.WEEKS_A_YEAR
        here = {
            k: part(t, weeks)
            for k, t in (("said", said), ("in", entered), ("new", lasted))
        }
        same = calc.most_frequent_pair_share(here["said"])
        count = {
            k: t["cls"].value_counts().reindex(list(classes)).fillna(0)
            for k, t in here.items()
        }

        def line(name, names, same_pair, left_out=()):
            new = here["new"][here["new"]["cls"].isin(names)]["n"]
            markets = [m for c in names for m in classes[c]]
            total = {k: int(v[names].sum()) for k, v in count.items()}
            chance = calc.noise(at, [len(classes[c]) for c in names])
            return {
                "window": window,
                "class": name,
                "reports": len(weeks),
                "speaking weeks": total["said"],
                "episodes": total["new"],
                "pairs entered": total["in"],
                "clear markets a week": float(
                    clear.loc[weeks, markets].sum(axis=1).mean()
                ),
                "speaking weeks a year": total["said"] / years,
                "episodes a year": total["new"] / years,
                "pairs a year": total["in"] / years,
                **{f"{k}, noise": v for k, v in chance.items()},
                "median weeks": float(new.median()),
                "same pair": same_pair,
                "left out of same pair": " ".join(left_out),
            }

        rows += [line(c, [c], same.get(c, np.nan)) for c in classes]
        if len(classes) > 1:
            mean, left_out = measure.class_mean(
                same.reindex(list(classes)), count["said"]
            )
            rows.append(line("all", list(classes), mean, left_out))
    return rows


def speaking(ctx) -> pd.DataFrame:
    rows = []
    for form, (score, classes, buy) in forms(ctx).items():
        for at in calc.CLEAR_SHOWN:
            lines = speech(ctx, score, classes, buy, at)
            rows += [{"form": form, "clear at": at, **line} for line in lines]
    return pd.DataFrame(rows)


def by_year(ctx) -> pd.DataFrame:
    """Panel P4: clear weeks and episodes of the main version, year by year."""
    lines = pd.DataFrame(speech(ctx, *forms(ctx)[FAST], calc.CLEAR))
    return lines[
        lines["window"].isin(ctx.years) & (lines["class"] == "all")
    ].reset_index(drop=True)


def slow_answer(table: pd.DataFrame) -> dict:
    """What chooses the closing line of IDEA-061: $F$ and the fresh episodes a year of the slow
    form, 2010-06 to 2021 (plan section 6)."""
    labels = {"form": SLOW, "clear at": calc.CLEAR, "window": "to 2021", "class": "all"}
    line = pick(table, **labels)
    return {
        "same_pair": float(line["same pair"]),
        "episodes_a_year": float(line["episodes a year"]),
        "left_out": line["left out of same pair"],
    }


# ------------------------------------------------- 5.3: who takes the other side


def shares(legs, tables: Mapping[str, pd.DataFrame], classes, **labels) -> List[dict]:
    """$a_k$, one line per trader class, over the legs in which every table has a value. The four
    classes of the new report must add up to one: that is a test of the data."""
    values = pd.DataFrame({k: measure.at_legs(legs, t) for k, t in tables.items()})
    use = legs[values.notna().all(axis=1)]
    share = measure.taker_shares(use, tables)
    if (
        set(tables) == set(measure.OTHERS)
        and ((share.sum(axis=1) - 1).abs() > 0.001).any()
    ):
        raise ValueError("the four shares do not add up to one")
    n = measure.pairs_per_class(use)
    return [by_class(share[k], n, classes, taker=k, **labels) for k in tables]


def takers(ctx) -> pd.DataFrame:
    both = {"PM and SD": ctx.xhat["PM"] + ctx.xhat["SD"]}
    rows = []
    for sample, name in SAMPLES.items():
        for window in (*PERIODS, "from 2021"):
            legs = part(getattr(ctx, name), ctx.windows[window])
            for side, signs in SIDES.items():
                use = legs[legs["sign"].isin(signs)].reset_index(drop=True)
                labels = {"sample": sample, "window": window, "side": side}
                for tables in (ctx.xhat, both, {OLD: ctx.old_xhat}):
                    rows += shares(use, tables, ctx.classes, **labels)
    return pd.DataFrame(rows)


# ------------------------------------------------------- 5.4: is the hurry over


def wave(legs, x, size, classes, **labels) -> List[dict]:
    """$C_1$ to $C_4$ and the share of legs that go on the same way in weeks 3 and 4."""
    rows = []
    for h in (1, 2, 3, 4):
        values, n = measure.continuation(legs, x, size, h)
        rows.append(by_class(values, n, classes, number=f"C{h}", **labels))
    values, n = measure.same_way_share(legs, x)
    return [*rows, by_class(values, n, classes, number=SAME_WAY, **labels)]


def waves(ctx) -> pd.DataFrame:
    """The two rows of violent and other weeks end with 2021, their later changes too."""
    early = ctx.x.loc[: ctx.windows["to 2021"].max()]
    rows = []
    for sample, name in SAMPLES.items():
        for window in (*PERIODS, "VIX above 25", "VIX at most 25"):
            legs = part(getattr(ctx, name), ctx.windows[window])
            x = early if window.startswith("VIX") else ctx.x
            rows += wave(legs, x, ctx.size, ctx.classes, sample=sample, window=window)
    return pd.DataFrame(rows)


# --------------------------------------- 5.2 and 5.6: likeness, and the heavy side


def likeness(ctx) -> pd.DataFrame:
    """$L$ of two orders, per period and year, within the four classes together and in each of them.
    Positions only; what needs a price stands in ``price_tables.py``."""
    z, q, turned = ctx.z, ctx.q, ctx.turned
    couples = [
        (FAST, "the week before", z, z.shift(1)),
        (FAST, "producers turned round", z, turned),
        (FAST, "change of the ratio", z, ctx.ratio_z),
        (FAST, "slow lean", z, ctx.lean),
        (FAST, SLOW, z, q),
        (FAST, "funds' net position", z, ctx.level),
        ("producers turned round", "the week before", turned, turned.shift(1)),
        (SLOW, "the week before", q, q.shift(1)),
        (SLOW, "slow lean", q, ctx.lean),
        (SLOW, "funds' net position", q, ctx.level),
    ]
    spans, rows = {**{w: ctx.windows[w] for w in PERIODS}, **ctx.years}, []
    for order, beside, a, b in couples:
        within = measure.rank_products(a, b, ctx.classes)
        together = measure.rank_products(a, b, {"all 20": ctx.markets})
        for window, weeks in spans.items():
            here = part(within, weeks)
            line = {"order": order, "beside": beside, "window": window}
            line["within classes"] = measure.same_order(here)
            line |= {c: measure.same_order(here[here["cls"] == c]) for c in ctx.classes}
            line["all 20 together"] = measure.same_order(part(together, weeks))
            rows.append(line)
    return pd.DataFrame(rows)


def heavy_side(ctx) -> pd.DataFrame:
    """The pairs that could have been entered, by how many of their legs sit on the heavy side of
    the slow lean, by the producers' lean and by that of the old report's commercials.
    """
    rows = []
    for name, lean in (("producers", ctx.lean), (OLD, ctx.old_lean)):
        legs = measure.legs_on_heavy_side(ctx.pairs, measure.heavy_side(lean))
        found = ctx.pairs.assign(legs=[HEAVY.get(k, UNKNOWN) for k in legs])
        for window in PERIODS:
            weeks = ctx.windows[window]
            here = part(found, weeks)
            for many in (*HEAVY.values(), UNKNOWN):
                n = here[here["legs"] == many]["cls"].value_counts()
                n = n.reindex(list(ctx.classes)).fillna(0).astype(int)
                line = {
                    "lean of": name,
                    "window": window,
                    "legs on the heavy side": many,
                }
                a_year = float(n.sum() / (len(weeks) / calc.WEEKS_A_YEAR))
                rows.append(
                    {**line, **n.to_dict(), "pairs": int(n.sum()), "a year": a_year}
                )
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ P1: the input


def audit(ctx) -> pd.DataFrame:
    """Per market: reports, gaps, stale weeks, the five nets that must add up to zero, and how
    the scaled change is spread."""
    weeks, of = ctx.windows["whole"], {
        m: c for c, ms in ctx.classes.items() for m in ms
    }
    net, z = ctx.net["MM"].loc[weeks], ctx.z.loc[weeks]
    five = sum(ctx.net.values()).loc[weeks].abs().max()
    rows = []
    for m in ctx.markets:
        have = net[m].dropna()
        rows.append(
            {
                "market": m,
                "class": of[m],
                "first report": have.index.min(),
                "reports": len(have),
                "weeks without a report": int(net[m].isna().sum()),
                "largest sum of the five": five[m],
                "funds unchanged": int((ctx.x[m].loc[weeks] == 0).sum()),
                "weeks with a scaled change": int(z[m].notna().sum()),
                **{f"z at {p}%": z[m].quantile(p / 100) for p in (5, 50, 95)},
                "largest z": z[m].abs().max(),
                "share clear": float((z[m].dropna().abs() >= calc.CLEAR).mean()),
                "weeks with a price": int(
                    ctx.has_price[m].loc[ctx.windows["to 2021"]].sum()
                ),
                "sessions the files lack": len(ctx.holes.get(m, [])),
                "times a leg": int((ctx.legs["market"] == m).sum()),
            }
        )
    return pd.DataFrame(rows)


def all_tables(ctx) -> Dict[str, pd.DataFrame]:
    """Name of the file -> table. ``ctx`` is the public context."""
    makers = (
        audit,
        complete_share,
        late_reports,
        late_by_year,
        late_days,
        missing_sessions,
    )
    makers += (speaking, takers, waves, likeness, heavy_side)
    return {f.__name__: f(ctx) for f in makers}
