"""IDEA-009 EDA: the nine rows of eda_plan.md §2, thresholds as committed there.

2026-12-23: session explore-idea009 (goal G279). Every number comes from ``crash_length.py``: lake and saved runs, cut at
2025-09-30. No look is run: a return is read only over the days of a fall, a rebound or a same-day state.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from knowledge.shared.eda.checks import Outcome, eda_check

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("crash_length", HERE / "crash_length.py")
crash = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(crash)

LOW_INFLATION = 4.0
MONTH = 25  # sessions


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    d = crash.load(clock)
    k = crash.multiples(d)
    rows = [crash.one_fall(d, f, k) for f in d.falls]
    return SimpleNamespace(
        d=d,
        k=k,
        rows=rows,
        traded=[r for r in rows if "slow" in r["books"]],
        more=crash.more(d, rows, k),
    )


def _short(v):
    """Rounded, and one text per fall, so that the results table stays readable (every digit is in crash_length.json)."""
    if isinstance(v, dict):
        return ", ".join(f"{str(h)[:7]} {_short(x)}" for h, x in v.items())
    return round(v, 2) if isinstance(v, float) else v


def _of(ctx, kind):
    return [r for r in ctx.traded if r["kind"] == kind]


@eda_check(
    link="who",
    implication="Both trend books own shares on the day of the high",
    refuted_if="net stock weight above zero in 5 of 9 falls or fewer, in either book",
)
def long_shares_at_the_high(ctx):
    n = len(ctx.traded)
    got = {
        b: sum(r["books"][b]["weight_high"] > 0 for r in ctx.traded)
        for b in ("slow", "faster")
    }
    low = min(got.values())
    status = "holds" if low >= 8 else "refuted" if low <= 5 else "undecided"
    return Outcome(
        status,
        {"falls": n, **got},
        f"slow book {got['slow']} of {n}, faster book {got['faster']} of {n}",
    )


@eda_check(
    link="pressure",
    implication="Only long falls outlast the delay: the slow book turns before the low in slow falls, not in fast ones",
    refuted_if="turned before the low in 2 or more fast falls, or in 1 or fewer slow ones",
)
def turns_only_in_slow_falls(ctx):
    def count(book, kind):
        return sum(r["books"][book]["turn_held"] is not None for r in _of(ctx, kind))

    slow, fast = count("slow", "slow"), count("slow", "fast")
    if slow == 3 and fast <= 1:
        status = "holds"
    elif fast >= 2 or slow <= 1:
        status = "refuted"
    else:
        status = "undecided"
    turns = {
        r["high"]: r["books"]["slow"]["turn_held"]
        for r in ctx.traded
        if r["books"]["slow"]["turn_held"] is not None
    }
    return Outcome(
        status,
        {
            "slow_falls": slow,
            "fast_falls": fast,
            "sessions": _short(turns),
            "faster_slow_falls": count("faster", "slow"),
            "faster_fast_falls": count("faster", "fast"),
        },
        f"slow book {slow} of 3 slow and {fast} of 4 fast falls, after {min(turns.values())} to {max(turns.values())} "
        f"sessions; faster book {count('faster', 'slow')} of 3 and {count('faster', 'fast')} of 4",
    )


@eda_check(
    link="trace",
    implication="The stock part of the slow book loses in fast falls and gains in slow ones",
    refuted_if="the slow mean at or below the fast mean",
)
def stock_part_changes_sign(ctx):
    m = {
        kind: float(np.mean([r["books"]["slow"]["stock_part"] for r in _of(ctx, kind)]))
        for kind in ("slow", "fast")
    }
    if m["slow"] <= m["fast"]:
        status = "refuted"
    else:
        status = "holds" if m["slow"] > 0 > m["fast"] else "undecided"
    each = {r["high"]: r["books"]["slow"]["stock_part"] for r in ctx.traded}
    return Outcome(
        status,
        {**m, "each": _short(each)},
        f"{m['slow']:+.1f} points of the book in slow falls, {m['fast']:+.1f} in fast ones (weights as saved)",
    )


@eda_check(
    link="returns",
    implication="The pay of the slow trend book rises with the length of the fall",
    refuted_if="slow minus fast mean, or the rank correlation with length, at or below zero",
)
def trend_pays_more_in_long_falls(ctx):
    g = crash.leave_one_out(ctx.rows, "slow")
    if g["gap"] <= 0 or g["rank"] <= 0:
        status = "refuted"
    else:
        status = "holds" if g["gap_min"] > 0 and g["rank_min"] > 0 else "undecided"
    return Outcome(
        status,
        g,
        f"slow {g['slow']:+.1f}%, fast {g['fast']:+.1f}% at 10% volatility; gap {g['gap']:.1f} ({g['gap_min']:.1f} to "
        f"{g['gap_max']:.1f} with one fall left out), rank {g['rank']:.2f} ({g['rank_min']:.2f} to {g['rank_max']:.2f})",
    )


@eda_check(
    link="returns",
    implication="The faster trend book does better than the slow one in fast falls",
    refuted_if="faster minus slow at or below zero over the fast falls",
)
def faster_rule_pays_in_faster_falls(ctx):
    diff = {
        r["high"]: r["vol10"]["faster"] - r["vol10"]["slow"] for r in _of(ctx, "fast")
    }
    v = list(diff.values())
    mean, better = float(np.mean(v)), sum(x > 0 for x in v)
    without = float(np.mean(sorted(v)[:-1]))
    pay = float(np.mean([r["vol10"]["faster"] for r in _of(ctx, "fast")]))
    if mean <= 0:
        status = "refuted"
    else:
        status = "holds" if better > len(v) / 2 else "undecided"
    return Outcome(
        status,
        {
            "mean": mean,
            "without_largest": without,
            "each": _short(diff),
            "faster_pay": pay,
        },
        f"{mean:+.1f} points, better in {better} of {len(v)}; {without:+.1f} without the largest (2020); the faster book "
        f"itself still made {pay:+.1f}%",
    )


@eda_check(
    link="returns",
    implication="Length also ranks the pay of Treasuries, gold and the dollar",
    refuted_if="gap and rank both above zero for 1 of the 4 or none",
)
def length_ranks_every_hedge(ctx):
    g = {c: crash.leave_one_out(ctx.rows, c) for c in ("IEF", "TLT", "GLD", "USD")}
    ok = [c for c, v in g.items() if v["gap"] > 0 and v["rank"] > 0]
    status = "holds" if len(ok) >= 3 else "refuted" if len(ok) <= 1 else "undecided"
    text = ", ".join(f"{c} {v['gap']:+.1f} / {v['rank']:.2f}" for c, v in g.items())
    return Outcome(
        status,
        {
            f"{c}_gap_range": f"{v['gap_min']:.1f} to {v['gap_max']:.1f}"
            for c, v in g.items()
        },
        f"{len(ok)} of 4, {' and '.join(ok)} (gap / rank): {text}",
    )


@eda_check(
    link="trace",
    implication="For Treasuries the cause decides: yields fall when inflation is 4% or lower, rise when it is higher",
    refuted_if="yields down in fewer than 60% of the falls with inflation at 4% or lower",
)
def cause_decides_treasuries(ctx):
    low = [r for r in ctx.rows if r["cpi"] <= LOW_INFLATION]
    high = [r for r in ctx.rows if r["cpi"] > LOW_INFLATION]
    down = [r["high"] for r in low if r["yields_bp"]["DGS10"] < 0]
    up_high = sum(r["yields_bp"]["DGS10"] > 0 for r in high)
    share = len(down) / len(low)
    if share < 0.60:
        status = "refuted"
    else:
        status = "holds" if share >= 0.80 and up_high == len(high) else "undecided"
    return Outcome(
        status,
        {
            "low_inflation": len(low),
            "down": len(down),
            "high_inflation": len(high),
            "up": up_high,
            "each_bp": _short(
                {r["high"]: round(r["yields_bp"]["DGS10"]) for r in ctx.rows}
            ),
        },
        f"down in {len(down)} of {len(low)} ({share:.0%}); inflation above 4% in one fall only (2022), yields up",
    )


@eda_check(
    link="failure:vol_spike",
    implication="A crash that ends within 25 sessions is over before the slow book has turned",
    refuted_if="pay above zero in each of them",
)
def inside_a_month_no_help(ctx):
    use = [r for r in ctx.traded if r["sessions"] <= MONTH]
    pay = {r["high"]: r["vol10"]["slow"] for r in use}
    weight = {r["high"]: r["books"]["slow"]["weight_low"] for r in use}
    if all(v > 0 for v in pay.values()):
        status = "refuted"
    else:
        ok = all(v < 0 for v in pay.values()) and all(v > 0 for v in weight.values())
        status = "holds" if ok else "undecided"
    group = {
        kind: float(
            np.average(
                [r["vix_spike_share"] for r in ctx.rows if r["kind"] == kind],
                weights=[r["vix_days"] for r in ctx.rows if r["kind"] == kind],
            )
        )
        for kind in ("fast", "middle", "slow")
    }
    return Outcome(
        status,
        {"weight_low": _short(weight), "vix_share_of_days": _short(group)},
        "; ".join(f"{h[:7]} {v:+.1f}%, still long shares" for h, v in pay.items())
        + f"; days with the VIX 1.5 times its 21-day low: fast {group['fast']:.0%}, slow {group['slow']:.0%}",
    )


@eda_check(
    link="failure:bear_rebound",
    implication="After the low of a slow fall the turned book loses on the way up",
    refuted_if="pay above zero after 2 or more of the 3 slow falls",
)
def rebound_takes_it_back(ctx):
    pay = {
        b: {r["high"]: r["books"][b]["rebound_vol10"] for r in _of(ctx, "slow")}
        for b in ("slow", "faster")
    }
    above = sum(v > 0 for v in pay["slow"].values())
    days = ctx.more["bear_rebound"]["slow"]
    if above >= 2:
        status = "refuted"
    else:
        ok = above == 0 and days["inside_bp"] < days["outside_bp"]
        status = "holds" if ok else "undecided"
    return Outcome(
        status,
        {
            "faster_book": _short(pay["faster"]),
            "bear_rebound_days": _short(days["by_year"]),
        },
        "slow book "
        + ", ".join(f"{h[:4]} {v:+.1f}%" for h, v in pay["slow"].items())
        + f"; {days['inside_bp']:+.0f} bp a day on {days['days_inside']} bear_rebound days against "
        f"{days['outside_bp']:+.0f} on the others",
    )
