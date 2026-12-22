"""IDEA-068 EDA: the nine rows of eda_plan.md §2, thresholds as committed there.

2026-12-22: researcher session rf-team-g160-bond-state (G266). Lake only, cut at 2025-09-30; the two looks are
read from p7_looks.json once run_looks.py has recorded them (a look is never repeated, training data only).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import load_regimes
from knowledge.shared.eda.predictive import LOOKS_FILE, Look, declared_looks, run_look
from knowledge.shared.eda.stats import mean_nw

HERE = Path(__file__).resolve().parent
PLAN = HERE / "eda_plan.md"
CARD, FAMILY, TIER, HORIZON = "IDEA-068", "xs_momentum", "novel", 21
PROXIES = ["vol_spike", "high_vol", "low_vol", "equity_bear", "post_2021"]

_spec = importlib.util.spec_from_file_location("idea068_linked", HERE / "linked.py")
linked = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(linked)


def pair_corr(
    ret: pd.DataFrame, ends, window: int = 63, min_obs: int = 50
) -> pd.Series:
    """Mean pairwise correlation of daily returns over the sessions to each month-end."""
    out = {}
    for t in ends:
        w = ret.loc[:t].tail(window)
        c = w.loc[:, w.notna().sum() >= min_obs].corr(min_periods=min_obs).to_numpy()
        out[t] = np.nanmean(c[~np.eye(len(c), dtype=bool)])
    return pd.Series(out)


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    m = linked.load(clock=clock)
    ends = m.Z.index
    reg = (
        load_regimes(PROXIES, clock=clock)
        .reindex(m.ret.index, method="ffill")
        .loc[ends]
    )
    diff = m.S - m.own
    return SimpleNamespace(
        m=m,
        ends=ends,
        reg=reg,
        gap=m.d5 - m.d1,
        spread=diff.quantile(0.75, axis=1) - diff.quantile(0.25, axis=1),
        corr=pair_corr(m.ret, ends),
    )


def gap_stats(gap: pd.DataFrame, names=None) -> dict:
    """Mean over month-ends of the cross-sectional mean weekly-minus-daily gap, NW lag 12."""
    s = (gap if names is None else gap[names]).mean(axis=1).dropna()
    r = mean_nw(s, lags=12)
    return {"gap": r["mean"], "t": r["t"], "month_ends": r["n"]}


def inside_outside(x: pd.Series, state: pd.Series) -> dict:
    d = pd.concat([x.rename("x"), state.rename("s")], axis=1).dropna()
    a, b = d.x[d.s > 0.5], d.x[d.s <= 0.5]
    return {
        "inside": a.mean(),
        "outside": b.mean(),
        "diff": a.mean() - b.mean(),
        "n_inside": len(a),
        "n_outside": len(b),
    }


@eda_check(
    link="who",
    implication="A delayed reaction makes the correlation with the linked set build up over a week: 5-session "
    "returns correlate more than daily ones, gap 0.02 or more with t of 2 or more",
    refuted_if="gap <= 0",
)
def weekly_correlation_exceeds_daily(ctx):
    allg = gap_stats(ctx.gap)
    nums = dict(allg)
    nums["daily_corr"] = ctx.m.d1.mean(axis=1).mean()
    nums["weekly_corr"] = ctx.m.d5.mean(axis=1).mean()
    for key, names in linked.SPLIT.items():
        if key != "all":
            g = gap_stats(ctx.gap, names)
            nums[f"gap_{key}"], nums[f"t_{key}"] = g["gap"], g["t"]
    old = ctx.m.old5 - ctx.m.old1
    for key in ("all", "us", "country"):
        g = gap_stats(old, linked.SPLIT[key])
        nums[f"gap_links_year_before_{key}"] = g["gap"]
        nums[f"t_links_year_before_{key}"] = g["t"]
    if allg["gap"] >= 0.02 and allg["t"] >= 2:
        status = "holds"
    elif allg["gap"] <= 0:
        status = "refuted"
    else:
        status = "undecided"
    return Outcome(
        status,
        nums,
        f"gap {allg['gap']:+.4f} (t {allg['t']:.1f}); US {nums['gap_us']:+.4f} (t {nums['t_us']:.1f}), "
        f"countries {nums['gap_country']:+.4f} (t {nums['t_country']:.1f})",
    )


@eda_check(
    link="pressure",
    implication="The linked set's month and the fund's own month part ways enough to rank on: median "
    "interquartile range of the difference 2 points or more",
    refuted_if="median range under 1 point",
)
def own_and_linked_part_ways(ctx):
    s = ctx.spread.dropna()
    med = s.median()
    nums = {
        "median_range": med,
        "share_2pp_or_more": (s >= 0.02).mean(),
        "month_ends": len(s),
    }
    status = "holds" if med >= 0.02 else "refuted" if med < 0.01 else "undecided"
    return Outcome(
        status,
        nums,
        f"median range {med:.2%}; 2 points or more in {nums['share_2pp_or_more']:.0%} of months",
    )


def kept(links: dict, lag: int, names=None) -> float:
    """Share of a linked set's members still in it ``lag`` month-ends later."""
    dates = sorted(links)
    hit = total = 0
    for a, b in zip(dates[:-lag], dates[lag:]):
        for name, members in links[a].items():
            if (names is None or name in names) and name in links[b]:
                hit += len(set(members) & set(links[b][name]))
                total += len(members)
    return hit / total if total else float("nan")


@eda_check(
    link="trace",
    implication="The linked set is a lasting link: 60% or more of its members are kept after one month",
    refuted_if="under 40% kept after one month",
)
def links_are_stable(ctx):
    one, year = kept(ctx.m.links, 1), kept(ctx.m.links, 12)
    status = "holds" if one >= 0.60 else "refuted" if one < 0.40 else "undecided"
    return Outcome(
        status,
        {"kept_1m": one, "kept_12m": year},
        f"kept {one:.0%} after a month, {year:.0%} after a year",
    )


def _look(look_id: str) -> Look:
    question = declared_looks(PLAN)[look_id]
    return Look(CARD, look_id, FAMILY, TIER, HORIZON, question, "cross_sectional")


def run_once(look: Look, score: pd.DataFrame, returns: pd.DataFrame) -> dict:
    """The recorded result of a look, running it once if it has none."""
    f = HERE / LOOKS_FILE
    if f.exists():
        for rec in json.loads(f.read_text()):
            if rec.get("spec_hash") == look.spec_hash() and rec.get("recorded"):
                return rec
    return run_look(look, score, returns, plan_path=PLAN)


def _nums(rec: dict) -> dict:
    keys = (
        "ic_mean",
        "t",
        "n",
        "nw_lag",
        "p_value",
        "bh_adjusted_p",
        "n_family_specs",
        "research_clock",
        "ledger_id",
    )
    return {k: rec.get(k) for k in keys}


@eda_check(
    link="returns",
    implication="The score ranks next month's total return (P7-1), mean rank IC positive, about 0.015",
    refuted_if="mean rank IC <= 0",
    tier="predictive",
)
def p7_score_rank_ic(ctx):
    rec = run_once(_look("P7-1"), ctx.m.Z, ctx.m.ret)
    ctx.p7_1 = rec
    ic = rec["ic_mean"]
    status = "refuted" if ic <= 0 else "holds" if ic >= 0.015 else "undecided"
    return Outcome(
        status,
        _nums(rec),
        f"mean rank IC {ic:+.4f} (t {rec['t']:.2f}), train to {rec['research_clock']}",
    )


@eda_check(
    link="returns",
    implication="The lead is stronger where fewer traders carry the news across (P7-2): positive and above P7-1",
    refuted_if="mean rank IC <= 0",
    tier="predictive",
)
def p7_score_rank_ic_less_traded(ctx):
    rec = run_once(_look("P7-2"), linked.less_traded(ctx.m), ctx.m.ret)
    ic, base = rec["ic_mean"], ctx.p7_1["ic_mean"]
    status = "refuted" if ic <= 0 else "holds" if ic > base else "undecided"
    return Outcome(
        status,
        _nums(rec),
        f"mean rank IC {ic:+.4f} (t {rec['t']:.2f}); all names {base:+.4f}",
    )


@eda_check(
    link="failure:vol_spike",
    implication="In a shock every fund moves on the same news: mean pairwise correlation higher by 0.1 or more",
    refuted_if="not higher inside (difference <= 0)",
)
def everything_moves_together_in_a_spike(ctx):
    c = inside_outside(ctx.corr, ctx.reg["vol_spike"])
    g = inside_outside(ctx.spread, ctx.reg["vol_spike"])
    nums = {f"corr_{k}": v for k, v in c.items()}
    nums.update(range_inside=g["inside"], range_outside=g["outside"])
    status = (
        "holds" if c["diff"] >= 0.1 else "refuted" if c["diff"] <= 0 else "undecided"
    )
    return Outcome(
        status,
        nums,
        f"correlation {c['inside']:.2f} against {c['outside']:.2f} ({c['n_inside']} month-ends); "
        f"range {g['inside']:.2%} against {g['outside']:.2%}",
    )


@eda_check(
    link="failure:high_vol",
    implication="With correlations high everywhere the linked set is close to the market: its correlation with "
    "SPY higher by 0.05 or more",
    refuted_if="not higher inside (difference <= 0)",
)
def linked_set_is_the_market_in_high_vol(ctx):
    c = inside_outside(ctx.m.linked_spy63.mean(axis=1), ctx.reg["high_vol"])
    status = (
        "holds" if c["diff"] >= 0.05 else "refuted" if c["diff"] <= 0 else "undecided"
    )
    return Outcome(
        status,
        c,
        f"linked set with SPY {c['inside']:.2f} against {c['outside']:.2f}",
    )


@eda_check(
    link="failure:not measurable",
    implication="For the most-traded funds the delay is gone: their gap smaller than the least-traded third's "
    "by 0.02 or more",
    refuted_if="the most-traded third's gap not smaller (difference <= 0)",
)
def liquid_baskets_have_no_lag(ctx):
    most, least = linked.thirds(ctx.m)
    a, b = gap_stats(ctx.gap.where(most)), gap_stats(ctx.gap.where(least))
    diff = b["gap"] - a["gap"]
    nums = {
        "gap_most_traded": a["gap"],
        "gap_least_traded": b["gap"],
        "least_minus_most": diff,
    }
    status = "holds" if diff >= 0.02 else "refuted" if diff <= 0 else "undecided"
    return Outcome(
        status, nums, f"most traded {a['gap']:+.4f}, least traded {b['gap']:+.4f}"
    )


@eda_check(
    link="failure:post_2021",
    implication="The lag has shrunk: the gap smaller by 0.01 or more after 2021 than before",
    refuted_if="not smaller after (difference >= 0)",
)
def lag_shrinks_after_2021(ctx):
    c = inside_outside(ctx.gap.mean(axis=1), ctx.reg["post_2021"])
    nums = {
        "gap_after": c["inside"],
        "gap_before": c["outside"],
        "after_minus_before": c["diff"],
        "month_ends_after": c["n_inside"],
    }
    status = (
        "holds" if c["diff"] <= -0.01 else "refuted" if c["diff"] >= 0 else "undecided"
    )
    return Outcome(
        status, nums, f"after {c['inside']:+.4f}, before {c['outside']:+.4f}"
    )
