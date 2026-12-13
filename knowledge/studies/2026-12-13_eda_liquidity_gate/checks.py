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


# ================================================================================= step 2: the chain, described
# Nothing below reads a return after an alarm. Squeezes and alarms are described apart.
def after_and_before(
    frame: pd.DataFrame, rows: pd.DatetimeIndex, how: str
) -> pd.DataFrame:
    """Mean of the ten sessions after each row over the ``how`` of the 63 sessions before it."""
    after = frame[::-1].rolling(sq.H, min_periods=sq.H).mean()[::-1].shift(-1)
    r = frame.shift(1).rolling(sq.VOL, min_periods=sq.VOL)
    return (after / (r.median() if how == "median" else r.mean())).reindex(rows)


def fund_frames(ctx) -> dict[str, pd.DataFrame]:
    pn, f = ctx.bars.panel, sq.FUNDS
    dollars = (pn["close"][f] * pn["volume"][f]).where(lambda d: d > 0)
    return {
        "volume": dollars,
        "impact": pn["ret"][f].abs() / dollars,
        "range_spread": sq.range_spread(pn["high"][f], pn["low"][f], pn["close"][f]),
    }


@eda_check(
    link="who",
    implication="Asset managers cut stocks and Treasuries in the same weeks",
    refuted_if="the median change of either is zero or above",
)
def who_funds_cut(ctx):
    out, med = {}, {}
    for k, codes in CFTC.items():
        net = li.asset_manager_net(codes, li.SEEN_END)
        change = net.shift(-2) - net
        sd = change.loc[li.SEEN[0] :].std()
        at = []
        for d in first_days(ctx):
            last = net.index[net.index <= d]
            at.append(change.loc[last[-1]] / sd if len(last) else np.nan)
        med[k] = float(np.nanmedian(at))
        out[f"{k}_median_change_sd"] = _f(med[k])
        out[f"{k}_each_squeeze_sd"] = ", ".join(f"{x:+.1f}" for x in at)
    status = (
        "refuted"
        if max(med.values()) >= 0
        else ("holds" if max(med.values()) <= -0.25 else "undecided")
    )
    return Outcome(
        status,
        out,
        "two weeks from the last Tuesday report; net long over open interest",
    )


@eda_check(
    link="who",
    implication="The bond funds change hands far more than usual",
    refuted_if="median volume ratio at or below 1.1",
)
def who_fund_volume(ctx):
    v = fund_frames(ctx)["volume"]
    r = after_and_before(v, first_days(ctx), "median").median(axis=1)
    every = after_and_before(v, ctx.lab["d1"].index, "median").median(axis=1)
    m = float(r.median())
    return Outcome(
        "holds" if m >= 1.5 else ("refuted" if m <= 1.1 else "undecided"),
        {
            "median_ratio": _f(m),
            "each_squeeze": ", ".join(f"{x:.1f}" for x in r),
            "median_all_days": _f(every.median()),
            "share_of_all_days_above_the_median_squeeze": _f((every >= m).mean(), 3),
        },
        "every sale has a buyer: weak evidence of forced selling",
    )


@eda_check(
    link="pressure",
    implication="Bonds that are harder to sell lose more than Treasuries of the same duration",
    refuted_if="at least three of the four funds lose more in at most half of the squeezes",
)
def pressure_slow_bonds_fall_most(ctx):
    a = sq.ahead(sq.growth(ctx.bars.ex)).reindex(first_days(ctx))
    gap = pd.DataFrame(
        {c: a[c] - a["IEF"] * sq.DURATION[c] / sq.DURATION["IEF"] for c in sq.FUNDS}
    )
    share = float(((gap < 0).sum(axis=1) >= 3).mean())
    return Outcome(
        "holds" if share >= 0.75 else ("refuted" if share <= 0.50 else "undecided"),
        {
            "share_of_squeezes": _f(share),
            **{f"{c}_median_gap_pct": _f(100 * gap[c].median(), 1) for c in gap},
            "EMB_and_TIP_lose_more": f"{int((gap['EMB'] < 0).sum())} and {int((gap['TIP'] < 0).sum())} of {len(gap)}",
            "IEF_ten_sessions_pct": ", ".join(f"{100 * x:+.1f}" for x in a["IEF"]),
        },
        "for LQD and HYG partly built into the label (the Baa spread widens)",
    )


@eda_check(
    link="pressure",
    implication="Trading the funds costs more: more price move per dollar traded, wider ranges",
    refuted_if="price impact or the range-based spread is not above its level of the 63 sessions before",
)
def pressure_dealers_step_back(ctx):
    f = fund_frames(ctx)
    days = first_days(ctx)
    imp = after_and_before(f["impact"], days, "median").median(axis=1)
    rng = after_and_before(f["range_spread"], days, "mean").median(axis=1)
    a, b = float(imp.median()), float(rng.median())
    return Outcome(
        "refuted" if min(a, b) <= 1 else ("holds" if a >= 1.5 else "undecided"),
        {
            "impact_median_ratio": _f(a),
            "impact_each": ", ".join(f"{x:.1f}" for x in imp),
            "range_spread_median_ratio": _f(b),
            "range_spread_each": ", ".join(f"{x:.1f}" for x in rng),
        },
    )


@eda_check(
    link="trace",
    implication="The five readings are separate signs, not one sign measured five times",
    refuted_if="mean rank correlation between the readings at or above 0.8",
)
def trace_separate_signs(ctx):
    c = ctx.five.reindex(ctx.win).corr(method="spearman")
    iu = np.triu_indices(len(c), 1)
    m = float(c.to_numpy()[iu].mean())
    top = np.argmax(c.to_numpy()[iu])
    return Outcome(
        "holds" if m <= 0.5 else ("refuted" if m >= 0.8 else "undecided"),
        {
            "mean_rank_correlation": _f(m),
            "highest": f"{c.index[iu[0][top]]} and {c.index[iu[1][top]]} {c.to_numpy()[iu][top]:.2f}",
            "share_of_sessions_average_at_0.80": _f(
                (ctx.average.loc[ctx.win] >= sq.OUT_AT).mean(), 4
            ),
            "highest_average": _f(ctx.average.max()),
        },
        "signal only",
    )


def alarm_facts(out: pd.Series) -> dict[str, float]:
    s = sq.spells(out)
    years = (out.index[-1] - out.index[0]).days / 365.25
    return {
        "alarms": len(s),
        "a_year": len(s) / years,
        "median_sessions": float(s["sessions"].median()) if len(s) else np.nan,
        "share_out": float(out.mean()),
    }


@eda_check(
    link="trace",
    implication="Signs read together are rarely all high",
    refuted_if="the pair or the five signs raise more than four alarms a year or are out on more than 15% of sessions",
)
def trace_rare(ctx):
    f = {g: alarm_facts(ctx.gates[g]) for g in ("vix", "pair", "five")}
    two = [f["pair"], f["five"]]
    worst_year, worst_share = (
        max(x["a_year"] for x in two),
        max(x["share_out"] for x in two),
    )
    return Outcome(
        "refuted"
        if worst_year > 4 or worst_share > 0.15
        else ("holds" if worst_year <= 2 and worst_share <= 0.08 else "undecided"),
        {
            f"{g}": f"{x['alarms']} alarms, {x['a_year']:.1f} a year, median {x['median_sessions']:.0f} sessions, "
            f"out {100 * x['share_out']:.1f}% of sessions"
            for g, x in f.items()
        },
        f"signal only, {ctx.win[0].date()} to {ctx.win[-1].date()}",
    )


@eda_check(
    link="trace",
    implication="Most alarms of the VIX curve stand alone",
    refuted_if="the pair and the five signs are also on during at least 80% of them",
)
def trace_vix_alone(ctx):
    v = sq.spells(ctx.gates["vix"])
    share = {}
    for g in ("pair", "five"):
        o = ctx.gates[g].to_numpy()
        share[g] = float(
            np.mean([o[a.on : a.on + a.sessions].any() for a in v.itertuples()])
        )
    return Outcome(
        "refuted"
        if min(share.values()) >= 0.8
        else ("holds" if max(share.values()) <= 0.5 else "undecided"),
        {
            "vix_alarms": len(v),
            "also_the_pair": _f(share["pair"]),
            "also_the_five": _f(share["five"]),
        },
        "signal only",
    )


@eda_check(
    link="failure:rates_rising",
    implication="When yields jump nobody has to sell, so the readings stay low",
    refuted_if="reported, not judged",
)
def fail_rate_shock(ctx):
    r = regimes(ctx)["rates_rising"].reindex(ctx.win)
    a = ctx.average.reindex(ctx.win)
    on, off = float(a[r == 1].mean()), float(a[r == 0].mean())
    at = regimes(ctx)["rates_rising"].reindex(first_days(ctx))
    return Outcome(
        "holds" if on < off else "undecided",
        {
            "average_reading_while_yields_jump": _f(on),
            "average_reading_otherwise": _f(off),
            "share_of_sessions_with_a_yield_jump": _f((r == 1).mean()),
            "squeezes_that_begin_in_a_yield_jump": f"{int((at == 1).sum())} of {len(at)}",
        },
    )


@eda_check(
    link="failure:qe_expanding",
    implication="The central bank supplies the cash while the gate is still out",
    refuted_if="reported, not judged",
)
def fail_rescue(ctx):
    q = regimes(ctx)["qe_expanding"].reindex(ctx.win)
    out = {}
    for g in ("pair", "five"):
        s = sq.spells(ctx.gates[g])
        back = s[s["off"] >= 0]
        inside = q.iloc[back["off"].to_numpy()].eq(1).mean() if len(back) else np.nan
        out[
            f"{g}_sessions_to_the_buy_back"
        ] = f"median {s['sessions'].median():.0f}, longest {s['sessions'].max()}"
        out[f"{g}_buy_backs_while_the_Fed_expands"] = _f(inside)
    out["share_of_sessions_the_Fed_expands"] = _f((q == 1).mean())
    return Outcome("undecided", out, "signal only")


@eda_check(
    link="failure:low_vol",
    implication="Some squeezes start in a calm market, before any sign can rise",
    refuted_if="reported, not judged",
)
def fail_from_calm(ctx):
    at = regimes(ctx)["low_vol"].reindex(first_days(ctx))
    n = int((at == 1).sum())
    return Outcome(
        "holds" if len(at) and n / len(at) < 1 / 3 else "undecided",
        {
            "squeezes_that_begin_with_VIX_under_15": f"{n} of {len(at)}",
            "share_of_sessions_with_VIX_under_15": _f(
                (regimes(ctx)["low_vol"].reindex(ctx.lab["d1"].index) == 1).mean()
            ),
        },
        "label only",
    )


@eda_check(
    link="failure:dollar falls",
    implication="Falls of the same kind in which the dollar drops are fewer than the squeezes",
    refuted_if="reported, not judged",
)
def fail_dollar_falls(ctx):
    n = len(sq.squeezes(ctx.lab["dollar_falls"]))
    return Outcome(
        "holds" if n < len(ctx.squeezes) else "undecided",
        {
            "episodes_with_a_falling_dollar": n,
            "squeezes": len(ctx.squeezes),
            "by_year": ", ".join(
                str(ctx.lab["dollar_falls"].index[a].year)
                for a, _ in sq.squeezes(ctx.lab["dollar_falls"])
            )
            or "none",
        },
        "label only",
    )


# --------------------------------------------------------------------------------- points the card must settle
def books(ctx) -> dict[str, SimpleNamespace]:
    return once(
        ctx, "books", lambda: {"core": li.plain_core(), "trend": li.trend_book()}
    )


def mix_daily(ctx) -> pd.Series:
    b = ctx.bars
    w = once(ctx, "mix_w", lambda: sq.mix_weights(b.ex[sq.UNIVERSE], sq.SLEEVES))
    return (w.shift(1) * b.ex[sq.UNIVERSE]).sum(axis=1, min_count=1)


@eda_check(
    link="returns",
    implication="The mix loses when the base book loses",
    refuted_if="daily correlation with the plain core below 0.70 (the work stops and goes to the lead)",
)
def label_is_the_book(ctx):
    m = mix_daily(ctx).loc[li.SEEN[0] : li.SEEN[1]]
    out, rho = {}, {}
    for k, b in books(ctx).items():
        j = pd.concat([m, b.excess], axis=1).dropna()
        ten = j.rolling(sq.H).sum().dropna()
        rho[k] = float(j.corr().iloc[0, 1])
        out[f"{k}_daily"] = _f(rho[k])
        out[f"{k}_ten_sessions"] = _f(ten.corr().iloc[0, 1])
        out[f"{k}_from"] = str(j.index[0].date())
    out["mix_volatility_pct"] = _f(100 * m.std() * np.sqrt(252), 1)
    return Outcome(
        "refuted"
        if rho["core"] < 0.70
        else ("holds" if rho["core"] >= 0.85 else "undecided"),
        out,
        "the plain core has saved weights only from February 2012 (the plan said 2004)",
    )


@eda_check(
    link="trace",
    implication="A live gate can see the dollar in time: the index follows currencies that trade all day",
    refuted_if="rank correlation with the futures below 0.9, or more than one alarm in ten changes with the Fed's release days",
)
def dollar_as_traded(ctx):
    idx = np.log(ctx.outcome["DTWEXBGS"].dropna())
    fut = li.currency_basket(CURRENCIES, li.SEEN_END)
    days = idx.index.intersection(fut.index)
    a, b = idx.loc[days].diff(sq.H), fut.loc[days].diff(sq.H)
    rho = float(a.corr(b, method="spearman"))
    fred = ctx.fred.copy()
    fred["DTWEXBGS"] = li.weekly_release(ctx.outcome["DTWEXBGS"], ctx.bars.days)
    one = ctx.one.copy()
    one["dollar"] = np.log(fred["DTWEXBGS"]).diff(sq.H)
    pct, _, average = sq.readings(one, ctx.per_fund)
    curve = (fred["VIXCLS"] / fred["VXVCLS"]).loc[ctx.win]
    slow = {
        "pair": sq.pair_gate(curve, pct.loc[ctx.win]),
        "five": sq.five_gate(average.loc[ctx.win]),
    }
    out = {"rank_correlation_with_currency_futures": _f(rho, 3)}
    moved = {}
    for g in ("pair", "five"):
        n = len(sq.spells(ctx.gates[g]))
        moved[g] = 1 - near(ctx.gates[g], slow[g], within=5)
        out[f"{g}_alarms_lost_or_moved"] = f"{round(moved[g] * n)} of {n}"
        out[f"{g}_alarms_by_release_days"] = len(sq.spells(slow[g]))
    good = rho >= 0.9 and max(moved.values()) <= 0.10
    return Outcome(
        "holds" if good else ("refuted" if rho < 0.9 else "undecided"),
        out,
        f"futures from {days[0].date()}; six currencies at equal weight",
    )


@eda_check(
    link="returns",
    implication="Stepping out of the whole book and back costs little against a squeeze of 4% or more",
    refuted_if="reported, not judged",
)
def cost_per_round_trip(ctx):
    from alpha_research.backtests.costs.screen_costs import etf_costs

    w = {"mix": ctx.lab["weights"]}
    w.update({k: b.weights for k, b in books(ctx).items()})
    names = sorted({c for f in w.values() for c in f.columns} - {"SGOV", "BIL"})
    costs, info = etf_costs(names, capital=100_000, floor_bps=2.0, missing_bps=5.0)
    c = pd.Series(costs)
    out = {
        "cost_table": info["table"],
        "one_way_bp": f"{c.min():.1f} to {c.max():.1f}",
    }
    for g in ("pair", "five"):
        s = sq.spells(ctx.gates[g])
        on = ctx.win[s["on"].to_numpy()]
        off = ctx.win[[k if k >= 0 else len(ctx.win) - 1 for k in s["off"]]]
        for k, f in w.items():
            x = f.reindex(ctx.win, method=None).fillna(0.0)
            cols = [z for z in x.columns if z in c.index]
            trip = (x.loc[on, cols].abs() * c[cols]).sum(axis=1).to_numpy() + (
                x.loc[off, cols].abs() * c[cols]
            ).sum(axis=1).to_numpy()
            held = trip[trip > 0]
            out[f"{k}_{g}_bp_1x"] = _f(np.median(held), 1) if len(held) else None
            out[f"{k}_{g}_bp_3x"] = _f(3 * np.median(held), 1) if len(held) else None
        out[f"mix_{g}_yearly_bp_3x"] = _f(
            3
            * (
                (ctx.lab["weights"].reindex(ctx.win).loc[on].abs() * c[sq.UNIVERSE])
                .sum(axis=1)
                .sum()
                + (ctx.lab["weights"].reindex(ctx.win).loc[off].abs() * c[sq.UNIVERSE])
                .sum(axis=1)
                .sum()
            )
            / ((ctx.win[-1] - ctx.win[0]).days / 365.25),
            1,
        )
    out["gross_of_the_mix"] = _f(ctx.lab["weights"].abs().sum(axis=1).median(), 1)
    return Outcome("holds", out, "bp of the book; median over the alarms")
