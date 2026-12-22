"""IDEA-069 EDA: the nine rows of eda_plan.md §2, thresholds as committed there and in the amendment of 2026-12-22.

2026-12-22: researcher session rf-team-g160-bond-state (G269). Lake only, cut at 2025-09-30; the two looks are read
from p7_looks.json once run_looks.py has recorded them (a look is never repeated, training data only).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
from scipy.stats import kruskal

from alpha_research.signals.bundle import load_bundle
from alpha_research.signals.spec import SignalInput
from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import check_clock, load_regimes
from knowledge.shared.eda.predictive import (
    LOOKS_FILE,
    Look,
    declared_looks,
    forward_returns,
    run_look,
)
from knowledge.shared.eda.stats import mean_nw

HERE = Path(__file__).resolve().parent
PLAN = HERE / "eda_plan.md"
CARD, FAMILY, TIER, HORIZON = "IDEA-069", "flow_positioning", "documented", 21
PROXIES = ["equity_bear", "high_vol", "low_vol", "vol_spike", "post_2021"]
TRAIN_END = pd.Timestamp("2021-12-31")

_spec = importlib.util.spec_from_file_location("idea069_season", HERE / "season.py")
season = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(season)


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    when = check_clock(clock, None)
    bars = load_bundle(
        [SignalInput(kind="etf_bars", ids=list(season.UNIVERSE))],
        research_clock=when,
        start="1990-01-01",
    ).data["etf_bars"]
    frames = {
        k: bars[k].reindex(columns=season.UNIVERSE).loc[:when]
        for k in ("tr_index", "ret_total", "close", "volume")
    }
    keep = frames["ret_total"]["SPY"].notna()
    frames = {k: v.loc[keep] for k, v in frames.items()}
    s = season.scores(frames["tr_index"])
    ends = s["Z"].index
    reg = (
        load_regimes(PROXIES, clock=clock)
        .reindex(frames["ret_total"].index, method="ffill")
        .loc[ends]
    )
    return SimpleNamespace(
        tr=frames["tr_index"],
        ret=frames["ret_total"],
        close=frames["close"],
        volume=frames["volume"],
        s=s,
        ends=ends,
        reg=reg,
    )


def monthly(ret: pd.DataFrame) -> pd.DataFrame:
    """Calendar-month total return per fund; a fund's first month is left out when it is partial."""
    by = ret.index.to_period("M")
    out = np.expm1(np.log1p(ret).groupby(by).sum(min_count=1))
    first_session = ret.index.to_series().groupby(by).min()
    for c in ret.columns:
        first = ret[c].first_valid_index()
        if first is not None and first > first_session[first.to_period("M")]:
            out.loc[first.to_period("M"), c] = np.nan
    return out


def month_effects(ret: pd.DataFrame, min_months: int = 60) -> pd.Series:
    """Per fund: p of a Kruskal-Wallis test across calendar months, on return minus that month's cross-section."""
    m = monthly(ret.loc[:TRAIN_END])
    excess = m.sub(m.mean(axis=1), axis=0)
    out = {}
    for c in excess.columns:
        x = excess[c].dropna()
        if len(x) >= min_months:
            out[c] = float(
                kruskal(*[g.to_numpy() for _, g in x.groupby(x.index.month)]).pvalue
            )
    return pd.Series(out)


def inside_outside(x: pd.Series, state: pd.Series) -> dict:
    d = pd.concat([x.rename("x"), state.rename("s")], axis=1).dropna()
    a, b = d.x[d.s > 0.5], d.x[d.s <= 0.5]
    return {
        "inside": float(a.median()),
        "outside": float(b.median()),
        "diff": float(a.median() - b.median()),
        "months_inside": int(len(a)),
        "months_outside": int(len(b)),
    }


def later_over_score(ctx) -> pd.Series:
    """Per month-end: spread of the next 21-session return over the spread of the score (no pairing)."""
    fwd = forward_returns(ctx.ret, HORIZON).loc[ctx.ends]
    z = ctx.s["Zb"]
    both = z.notna() & fwd.notna()
    ok = both.sum(axis=1) >= 5
    return (fwd.where(both).std(axis=1) / z.where(both).std(axis=1))[ok]


@eda_check(
    link="who",
    implication="Baskets differ by month of the year by more than chance (share with p < 0.05 of 10% or more)",
    refuted_if="share 5% or less",
)
def month_effects_beyond_chance(ctx):
    p = month_effects(ctx.ret)
    share = float((p < 0.05).mean())
    status = "holds" if share >= 0.10 else "refuted" if share <= 0.05 else "undecided"
    return Outcome(
        status,
        {
            "funds": int(len(p)),
            "funds_p_below_005": int((p < 0.05).sum()),
            "share": share,
        },
        f"{share:.0%} of {len(p)} funds (training period)",
    )


@eda_check(
    link="pressure",
    implication="The score is spread more than the other-month placebo (median ratio 1.1 or more)",
    refuted_if="median ratio 1.0 or less",
)
def calendar_score_beats_placebo(ctx):
    r = season.spread_ratio(ctx.s)
    med = float(r.ratio.median())
    status = "holds" if med >= 1.1 else "refuted" if med <= 1.0 else "undecided"
    return Outcome(
        status,
        {
            "median_ratio": med,
            "share_above_1": float((r.ratio > 1).mean()),
            "month_ends": int(len(r)),
            "median_ratio_as_written": float(r.as_written.median()),
        },
        f"ratio {med:.2f} (as written {r.as_written.median():.2f}, which is 1.41 with no calendar)",
    )


@eda_check(
    link="trace",
    implication="Country funds carry more of the calendar spread than US funds (net 0.2 pp or more, t >= 2)",
    refuted_if="difference <= 0",
)
def countries_carry_more_calendar(ctx):
    d = season.country_minus_us(ctx.s)
    net, real, fake = (
        mean_nw(d.net, lags=12),
        mean_nw(d.real, lags=12),
        mean_nw(d.placebo, lags=12),
    )
    status = (
        "holds"
        if net["mean"] >= 0.002 and net["t"] >= 2
        else "refuted"
        if net["mean"] <= 0
        else "undecided"
    )
    return Outcome(
        status,
        {
            "net_pp": net["mean"] * 100,
            "net_t": net["t"],
            "as_written_pp": real["mean"] * 100,
            "as_written_t": real["t"],
            "placebo_pp": fake["mean"] * 100,
            "month_ends": net["n"],
        },
        f"net {net['mean'] * 100:+.2f} pp (t {net['t']:.1f}); as written {real['mean'] * 100:+.2f} pp",
    )


def _look(look_id: str) -> Look:
    question = declared_looks(PLAN)[look_id]
    return Look(CARD, look_id, FAMILY, TIER, HORIZON, question, "cross_sectional")


def recorded(look_id: str) -> dict | None:
    f = HERE / LOOKS_FILE
    if f.exists():
        for rec in json.loads(f.read_text()):
            if rec.get("spec_hash") == _look(look_id).spec_hash() and rec.get(
                "recorded"
            ):
                return rec
    return None


def run_once(look_id: str, score: pd.DataFrame, returns: pd.DataFrame) -> dict:
    """The recorded result of a look, running it once if it has none."""
    return recorded(look_id) or run_look(_look(look_id), score, returns, plan_path=PLAN)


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
    implication="The score ranks next month's total return across the 77 funds (P7-1, training only)",
    refuted_if="mean rank IC <= 0",
)
def p7_score_rank_ic(ctx):
    rec = recorded("P7-1")
    if rec is None:
        return Outcome("undecided", {}, "P7-1 not run yet")
    status = "holds" if rec["ic_mean"] > 0 else "refuted"
    return Outcome(
        status, _nums(rec), f"rank IC {rec['ic_mean']:+.4f} (t {rec['t']:.2f})"
    )


@eda_check(
    link="returns",
    implication="It is larger among the country and region funds (P7-2, training only)",
    refuted_if="mean rank IC <= 0",
)
def p7_score_rank_ic_countries(ctx):
    rec, base = recorded("P7-2"), recorded("P7-1")
    if rec is None or base is None:
        return Outcome("undecided", {}, "P7-2 not run yet")
    above = rec["ic_mean"] > base["ic_mean"]
    status = "refuted" if rec["ic_mean"] <= 0 else "holds" if above else "undecided"
    return Outcome(
        status,
        _nums(rec),
        f"rank IC {rec['ic_mean']:+.4f} (t {rec['t']:.2f}) against {base['ic_mean']:+.4f}",
    )


def _ratio_row(ctx, proxy: str) -> Outcome:
    c = inside_outside(later_over_score(ctx), ctx.reg[proxy])
    rel = c["inside"] / c["outside"] - 1
    status = "holds" if rel >= 0.2 else "refuted" if c["diff"] <= 0 else "undecided"
    return Outcome(status, {**c, "relative": rel}, f"{rel:+.0%} inside {proxy}")


@eda_check(
    link="failure:equity_bear",
    implication="In a crash the common move dwarfs the seasonal spread (ratio 20% or more higher inside)",
    refuted_if="not higher inside",
)
def crash_swamps_the_season(ctx):
    return _ratio_row(ctx, "equity_bear")


@eda_check(
    link="failure:high_vol",
    implication="In high volatility a month's noise dwarfs the seasonal spread (ratio 20% or more higher inside)",
    refuted_if="not higher inside",
)
def noise_dwarfs_the_season(ctx):
    return _ratio_row(ctx, "high_vol")


@eda_check(
    link="failure:not measurable",
    implication="US funds share one calendar: their spread ratio lower than the country funds' by 0.05 or more",
    refuted_if="the US group's ratio not lower (the condition does not bite)",
)
def us_baskets_share_one_calendar(ctx):
    us = float(season.spread_ratio(ctx.s, season.US).ratio.median())
    cn = float(season.spread_ratio(ctx.s, season.COUNTRY).ratio.median())
    status = "holds" if cn - us >= 0.05 else "refuted" if us - cn >= 0 else "undecided"
    return Outcome(
        status,
        {"us": us, "countries": cn, "us_minus_countries": us - cn},
        f"US {us:.2f}, countries {cn:.2f}",
    )


@eda_check(
    link="failure:post_2021",
    implication="The effect fades once published: median ratio lower after 2021 by 0.05 or more",
    refuted_if="not lower after (the condition does not bite)",
)
def season_fades_after_2021(ctx):
    c = inside_outside(season.spread_ratio(ctx.s).ratio, ctx.reg["post_2021"])
    status = (
        "holds" if c["diff"] <= -0.05 else "refuted" if c["diff"] >= 0 else "undecided"
    )
    return Outcome(status, c, f"after {c['inside']:.2f}, before {c['outside']:.2f}")
