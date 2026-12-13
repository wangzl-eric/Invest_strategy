# 2026-12-13: written by researcher etf-pairs-rv (goal G131) on the plan committed in 2db358b8 / 3711ce4f, before any data run.
"""IDEA-093 EDA: the card's own analyses. One @eda_check per row of eda_plan.md §2 and per point the card must settle.

Run in the order of the plan (§ "Order of work"):

    STEP1="episode_counts more_than_bad_luck older_years_usable power_measured"
    PYTHONPATH=. python -m knowledge.shared.eda run knowledge/studies/2026-12-13_eda_liquidity_gate --only ${=STEP1}
    PYTHONPATH=. python -m knowledge.shared.eda run knowledge/studies/2026-12-13_eda_liquidity_gate      # steps 1 and 2

No descriptive check pairs an alarm with what came after it. The only place where alarms and squeezes meet is
``power_measured``, and there the alarms are moved to random dates first. The looks (step 4) are not in this file until
the lead has read steps 1 to 3: the rows P7-1 to P7-3 say so.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import liq_inputs as li  # noqa: E402
import liq_rules as sq  # noqa: E402

from knowledge.shared.eda.checks import Outcome, eda_check  # noqa: E402
from knowledge.shared.eda.data import load_regimes  # noqa: E402

CARD = "IDEA-093"
ALPHA, LINE, LUCK = 0.067 / 4, 0.10, 0.15
NAMES = {"vix": "VIX curve alone", "pair": "owner's pair", "five": "five signs"}
REGIMES = ["rates_rising", "qe_expanding", "low_vol", "vol_spike"]
CFTC = {
    "stocks": {"13874A": 1.0},
    "treasuries": {
        "044601": 4.0,
        "043602": 6.0,
        "043607": 8.5,
        "020601": 12.0,
        "020604": 17.0,
    },
}
CURRENCIES = ["6E", "6J", "6B", "6C", "6A", "6S"]


def _chance():
    spec = importlib.util.spec_from_file_location("idea093_chance", HERE / "chance.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("idea093_chance", mod)
    spec.loader.exec_module(mod)
    return mod


def _f(x, n=2):
    if x is None or pd.isna(x) or not np.isfinite(float(x)):
        return None
    return round(float(x), n)


def build_context(clock=None) -> SimpleNamespace:
    """The seen years, loaded once. Later and earlier years enter as counts only (``liq_inputs``)."""
    ctx = li.load_seen()
    ctx.squeezes = sq.squeezes(ctx.lab["d1"])
    ctx.cache = {}
    return ctx


def once(ctx, key, make):
    if key not in ctx.cache:
        ctx.cache[key] = make()
    return ctx.cache[key]


def first_days(ctx) -> pd.DatetimeIndex:
    return ctx.lab["d1"].index[[a for a, _ in ctx.squeezes]]


def regimes(ctx) -> pd.DataFrame:
    return once(
        ctx,
        "regimes",
        lambda: load_regimes(
            REGIMES, clock=str(li.SEEN_END.date()), start="2002-01-01"
        ).reindex(ctx.bars.days),
    )


def falls(ctx) -> list:
    """Falls of the seen squeezes on the rows of the gates' window (a squeeze before it has no gate to judge)."""

    def make():
        w = ctx.lab["weights"].reindex(ctx.win)
        level = sq.growth(ctx.bars.ex[sq.UNIVERSE]).reindex(ctx.win)
        return sq.all_falls(ctx.lab["d1"].reindex(ctx.win).fillna(False), w, level)

    return once(ctx, "falls", make)


def old_seen(ctx) -> SimpleNamespace:
    """The older label and the older version of the signs, read on the seen years."""

    def make():
        lab, o = li.count_old_label_in_seen_years()
        fred = ctx.fred.reindex(o.days)
        futures = ["SP500", "US5", "US10", "US20", "GOLD", "COPPER", "CRUDE_W"]
        one = pd.DataFrame(
            {
                "vix_level": fred["VIXCLS"]
                / fred["VIXCLS"].rolling(sq.VOL, min_periods=sq.VOL).mean(),
                "dollar": np.log(o.dollar).diff(sq.H),
                "bills": (fred["DFF"] - fred["DTB3"]).diff(sq.H),
                "baa": fred["BAA10Y"].diff(sq.H),
                "breadth": sq.share_below_cash(o.ex[futures]),
                "failed_hedges": sq.failed_hedges(o.ex, "SP500", ["US10", "GOLD"]),
            }
        )
        pct = pd.DataFrame({c: sq.percentile_so_far(one[c]) for c in one})
        four = pd.DataFrame(
            {
                "protection": pct["vix_level"],
                "dollars": pct[["dollar", "bills"]].mean(axis=1, skipna=False),
                "credit": pct["baa"],
                "safe_assets": pct[["breadth", "failed_hedges"]].mean(
                    axis=1, skipna=False
                ),
            }
        ).reindex(ctx.win)
        pct = pct.reindex(ctx.win)
        both = pct[["vix_level", "dollar"]].mean(axis=1, skipna=False)
        pair = sq.switch(
            (pct["vix_level"] >= sq.OLD_OUT_VIX) & (pct["dollar"] >= sq.OUT_AT),
            both < sq.BACK_AT,
        )
        average = four.mean(axis=1, skipna=False)
        return SimpleNamespace(
            lab=lab,
            frame=o,
            average=average,
            gates={"pair": pair, "five": sq.five_gate(average)},
        )

    return once(ctx, "old_seen", make)


# ================================================================================= step 1: how many, and can we tell
@eda_check(
    link="trace",
    implication="The inputs cover the years the plan names, without gaps, and a signal sees a FRED value one day late",
    refuted_if="an input starts later than the plan says, or a row shows a FRED value of its own day",
)
def coverage(ctx):
    """Dates and missing values only, also for the unseen years."""
    first = li.starts()
    seen = li.holes(li.SEEN_END, li.SEEN[0])
    later = li.holes(li.CUTOFF, li.UNSEEN[0])
    obs = li.described(["VIXCLS"], li.SEEN_END)["VIXCLS"]
    at = sq.on_sessions(obs, ctx.bars.days)
    shown = ctx.fred["VIXCLS"].loc[ctx.win]
    late = float((shown == at.shift(1).loc[ctx.win]).mean())
    own = float((shown == at.loc[ctx.win]).mean())
    missing = {
        f"{w}_{k}": ", ".join(f"{c} {n}" for c, n in v.items()) or "none"
        for w, d in (("seen", seen), ("unseen", later))
        for k, v in d.items()
        if k != "fred_longest_gap_days"
    }
    good = all(v == "none" for k, v in missing.items() if k.endswith(("ret", "open")))
    return Outcome(
        "holds" if good and late > 0.99 else "undecided",
        {
            "gates_judged_from": str(ctx.win[0].date()),
            "first_days": ", ".join(f"{k} {v}" for k, v in first.items()),
            **missing,
            "fred_longest_gap_days_seen": max(seen["fred_longest_gap_days"].values()),
            "fred_longest_gap_days_unseen": max(
                later["fred_longest_gap_days"].values()
            ),
            "rows_that_show_yesterdays_VIX": _f(late, 4),
            "rows_equal_to_todays_VIX": _f(own, 4),
        },
        "a missing volume or range blanks only sign 4 of that fund",
    )


@eda_check(
    link="returns",
    implication="Squeezes are rare but there is more than one in the unseen years (plan §6: 5 to 12 seen, 1 to 4 unseen)",
    refuted_if="fewer than two in the unseen years: no final run on them can ever pass",
)
def episode_counts(ctx):
    unseen = once(ctx, "unseen", li.count_unseen)
    old = once(ctx, "old", li.count_old)
    seen1, seen2 = len(ctx.squeezes), len(sq.squeezes(ctx.lab["d2"]))
    new = unseen["d1"]
    expected = 5 <= seen1 <= 12 and 1 <= new <= 4
    return Outcome(
        "refuted" if new < 2 else ("holds" if expected else "undecided"),
        {
            "D1_2008_2021": seen1,
            "D1_days_2008_2021": int(ctx.lab["d1"].sum()),
            "D1_2022_2025": new,
            "D1_1993_2007_older_label": old["d1_old"],
            "D2_2008_2021": seen2,
            "D2_2022_2025": unseen["d2"],
            "sessions": f"{len(ctx.lab['d1'])} seen, {unseen['sessions']} unseen, {old['sessions']} older",
        },
        "from the unseen and the older years only these counts were read",
    )


def ordinary(ctx, frame: pd.DataFrame) -> tuple[np.ndarray, float]:
    """Correlations and tails of daily moves, each in units of its own last 63 sessions."""
    z = (frame / frame.rolling(sq.VOL, min_periods=sq.VOL).std().shift(1)).dropna()
    z = z.loc[li.SEEN[0] : li.SEEN[1]]
    dof = np.median([stats.t.fit(z[c], floc=0)[0] for c in z])
    return z.corr().to_numpy(), float(max(dof, 2.5))


def daily_parts(
    ex: pd.DataFrame, w: pd.DataFrame, sleeves, dollar: pd.Series, spread: pd.Series
) -> pd.DataFrame:
    p = w.shift(1) * ex[w.columns]
    out = pd.DataFrame(
        {k: p[list(v)].sum(axis=1, min_count=1) for k, v in sleeves.items()}
    )
    out["dollar"] = np.log(dollar).diff()
    out["spread"] = spread.diff()
    return out


@eda_check(
    link="returns",
    implication="There are more squeezes than calm markets with the same correlations and tails would show by accident",
    refuted_if="D1's count for 2008 to 2021 is at or below the mean of the simulated calm markets",
)
def more_than_bad_luck(ctx):
    ch = once(ctx, "chance", _chance)
    b = ctx.bars
    usd = sq.on_sessions(ctx.outcome["DTWEXBGS"], b.days)
    baa = sq.on_sessions(ctx.outcome["BAA10Y"], b.days)
    w = sq.mix_weights(b.ex[sq.UNIVERSE], sq.SLEEVES)
    corr, dof = ordinary(ctx, daily_parts(b.ex, w, sq.SLEEVES, usd, baa))
    o = old_seen(ctx)
    cols = [c for names in sq.OLD_SLEEVES.values() for c in names]
    ow = sq.mix_weights(o.frame.ex[cols], sq.OLD_SLEEVES)
    ocorr, odof = ordinary(
        ctx,
        daily_parts(
            o.frame.ex,
            ow,
            sq.OLD_SLEEVES,
            o.frame.dollar,
            sq.on_sessions(o.frame.spread, o.frame.days),
        ),
    )
    old_design = ch.Design(sq.LOSS, 3, sq.MOVES)
    sims = {
        "seen": ch.chance_counts(corr, len(ctx.lab["d1"]) / 252, dof=dof),
        "unseen": ch.chance_counts(
            corr, once(ctx, "unseen", li.count_unseen)["sessions"] / 252, dof=dof
        ),
        "older": ch.chance_counts(
            ocorr,
            once(ctx, "old", li.count_old)["sessions"] / 252,
            design=old_design,
            dof=odof,
            sleeves=4,
        ),
    }
    got = {
        "seen": len(ctx.squeezes),
        "unseen": ctx.cache["unseen"]["d1"],
        "older": ctx.cache["old"]["d1_old"],
    }
    ctx.cache["sims"] = sims
    mean, high = sims["seen"].mean(), np.percentile(sims["seen"], 90)
    return Outcome(
        "refuted"
        if got["seen"] <= mean
        else ("holds" if got["seen"] > high else "undecided"),
        {
            **{
                f"{k}_counted_vs_by_accident": f"{got[k]} vs {ch.describe(v).strip()}"
                for k, v in sims.items()
            },
            "chance_of_at_least_the_seen_count": _f(
                (sims["seen"] >= got["seen"]).mean(), 3
            ),
            "tail_dof": f"{dof:.1f} (older label {odof:.1f})",
        },
        "correlations and tails of 2008 to 2021 were used for all three windows, because only counts may be read elsewhere",
    )


def near(a: pd.Series, b: pd.Series, within: int = 10) -> float:
    """Share of the alarms of ``a`` that have an alarm of ``b`` starting within ``within`` sessions."""
    x, y = sq.spells(a)["on"].to_numpy(), sq.spells(b)["on"].to_numpy()
    if not len(x):
        return float("nan")
    return (
        float(np.mean([bool(len(y)) and np.abs(y - k).min() <= within for k in x]))
        if len(y)
        else 0.0
    )


@eda_check(
    link="trace",
    implication="The version of the five signs that can be built for 1993 to 2007 raises the same alarms as the full one",
    refuted_if="fewer than 70% of the alarms have one of the other version within ten sessions, in either direction",
)
def older_years_usable(ctx):
    o = old_seen(ctx)
    out, shares = {}, {}
    for g in ("five", "pair"):
        a, b = ctx.gates[g], o.gates[g]
        shares[g] = (near(a, b), near(b, a))
        out[f"{g}_full_found_in_older"] = _f(shares[g][0])
        out[f"{g}_older_found_in_full"] = _f(shares[g][1])
        out[f"{g}_alarms_full_vs_older"] = f"{len(sq.spells(a))} vs {len(sq.spells(b))}"
    out["rank_correlation_of_the_averages"] = _f(
        ctx.average.reindex(ctx.win).corr(o.average, method="spearman")
    )
    out[
        "squeezes_2008_2021_D1_vs_older_label"
    ] = f"{len(ctx.squeezes)} vs {len(sq.squeezes(o.lab))}"
    good = min(shares["five"]) >= 0.70
    return Outcome("holds" if good else "refuted", out, "signals only, 2008 to 2021")


@eda_check(
    link="returns",
    implication="A single final run on years nobody has looked at can tell a gate that catches 40% of squeezes from luck",
    refuted_if="pass probability under 0.10 even with 1993 to 2007 added to 2022 to 2025 (stop 1 of the plan)",
)
def power_measured(ctx):
    n_new = once(ctx, "unseen", li.count_unseen)["d1"]
    n_old = once(ctx, "old", li.count_old)["d1_old"]
    f = falls(ctx)
    out = {
        "squeezes_2022_2025": n_new,
        "squeezes_with_1993_2007": n_new + n_old,
        "judged_for_the_luck_rate": len(f),
    }
    best = {}
    rates = {"planned": LUCK}
    for g in ("pair", "five"):
        rates[g] = float(
            sq.shifted_counts(ctx.gates[g].to_numpy(), f, seed=93).mean()
            / max(len(f), 1)
        )
        out[f"luck_rate_{g}"] = _f(rates[g], 3)
    for g, luck in rates.items():
        a = sq.pass_probability(n_new, luck, ALPHA)
        b = sq.pass_probability(n_new + n_old, luck, ALPHA)
        out[f"pass_2022_2025_{g}"] = _f(a, 3)
        out[f"pass_with_older_{g}"] = _f(b, 3)
        out[f"needed_{g}"] = (
            f"{sq.needed(n_new, luck, ALPHA)} of {n_new}; "
            f"{sq.needed(n_new + n_old, luck, ALPHA)} of {n_new + n_old}"
        )
        best[g] = (a, b)
    alone = max(best["pair"][0], best["five"][0])
    both = max(best["pair"][1], best["five"][1])
    return Outcome(
        "holds" if alone >= LINE else ("undecided" if both >= LINE else "refuted"),
        out,
        "averaged over the prior (40%, 20% to 60%); luck from alarms moved to random dates, the true overlap is not read",
    )
