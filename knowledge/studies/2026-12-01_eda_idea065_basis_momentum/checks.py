"""IDEA-065 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2.

All descriptive: none pairs the score with returns that come after it. Definitions (legs,
months, coverage) are the ones in eda_plan.md as amended on 2026-12-02, before any run.
A "usable day" of the score is a session with both leg returns, used for both products.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd

from alpha_research.quant_data.futures.continuous import (
    asof_panel,
    label_contracts,
    load_chain,
)
from alpha_research.quant_data.futures.curve_features import curve_features
from alpha_research.quant_data.futures.spec import get_spec
from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import check_clock, load_regimes

ROOTS = ["CL", "NG", "GC", "SI", "HG", "ZC", "ZS", "ZW"]
REGIMES = ["vol_spike", "high_vol", "equity_bear", "post_2021"]
START = "2010-06-01"
WINDOW = 252
MIN_DAYS = 230
MIN_MONTH_DAYS = 15
MIN_ROOTS = 4


def _root(root: str, when: pd.Timestamp) -> SimpleNamespace:
    """Legs, settles, leg returns and open interest of one root, as known by ``when``."""
    prices, liquidity = load_chain(root, START, when)
    curve = curve_features(prices, liquidity, get_spec(root))
    curve = (
        curve.dropna(subset=["reference_date"])
        .sort_index()
        .drop_duplicates("reference_date", keep="last")
    )
    sessions = pd.DatetimeIndex(curve["reference_date"], name="session")
    settles = (
        label_contracts(prices.dropna(subset=["settle"]))
        .sort_values("date")
        .drop_duplicates(["contract", "reference_date"], keep="last")
    )
    px = settles.pivot(
        index="reference_date", columns="contract", values="settle"
    ).reindex(sessions)
    # open interest as known on each curve date (publication lag kept)
    oi, _ = asof_panel(
        label_contracts(liquidity.dropna(subset=["open_interest"])),
        "open_interest",
        pd.DatetimeIndex(curve.index),
    )
    oi.index = sessions
    legs = curve.set_index(sessions)[["front", "next", "serial_legs", "carry"]]

    ret, left_out = {}, {}
    values = px.to_numpy(float, na_value=np.nan)
    column = {c: j for j, c in enumerate(px.columns)}
    for name, leg in (("r1", "front"), ("r2", "next")):
        held = legs[leg].to_numpy(object)
        r = np.full(len(sessions), np.nan)
        out = 0
        for i in range(1, len(sessions)):
            j = column.get(held[i - 1])
            if j is None:
                continue
            before, now = values[i - 1, j], values[i, j]
            if np.isfinite(before) and np.isfinite(now) and before > 0 and now > 0:
                r[i] = now / before - 1
            else:
                out += 1
        ret[name] = pd.Series(r, index=sessions)
        left_out[name] = out
    return SimpleNamespace(
        legs=legs, px=px, oi=oi, r1=ret["r1"], r2=ret["r2"], left_out=left_out
    )


def _score_frames(x: SimpleNamespace) -> pd.DataFrame:
    """Daily score, momentum and concentration of one root over 252 of its sessions."""
    both = x.r1.notna() & x.r2.notna()

    def compound(r: pd.Series, use: pd.Series, window: int) -> pd.Series:
        logs = np.log1p(r.where(use, 0.0).fillna(0.0))
        return np.expm1(logs.rolling(window).sum())

    n_both = both.astype(float).rolling(WINDOW).sum()
    n_one = x.r1.notna().astype(float).rolling(WINDOW).sum()
    score = compound(x.r1, both, WINDOW) - compound(x.r2, both, WINDOW)
    mom = compound(x.r1, x.r1.notna(), WINDOW).where(n_one >= MIN_DAYS)
    mom_12_1 = (
        compound(x.r1, x.r1.notna(), WINDOW - 21).shift(21).where(n_one >= MIN_DAYS)
    )
    spread = (x.r1 - x.r2).abs().where(both, 0.0).to_numpy(float)
    share = np.full(len(spread), np.nan)
    for i in range(WINDOW - 1, len(spread)):
        w = spread[i - WINDOW + 1 : i + 1]
        total = w.sum()
        if total > 0:
            share[i] = np.sort(w)[-5:].sum() / total
    return pd.DataFrame(
        {
            "score": score.where(n_both >= MIN_DAYS),
            "mom": mom,
            "mom_12_1": mom_12_1,
            "top5_share": pd.Series(share, index=x.r1.index).where(n_both >= MIN_DAYS),
            "carry": x.legs["carry"],
            "usable": n_both,
        }
    )


def _month_end(s: pd.Series | pd.DataFrame):
    """The value on the last session of each calendar month (missing stays missing)."""
    month = s.index.to_period("M")
    last = ~pd.Series(month).duplicated(keep="last").to_numpy()
    out = s.iloc[np.flatnonzero(last)]
    out.index = month[last]
    return out


def _monthly(r: pd.Series, how: str) -> pd.Series:
    """Compounded (``prod``) or summed monthly value; at least 15 usable days."""
    g = r.dropna().groupby(r.dropna().index.to_period("M"))
    value = g.apply(lambda v: np.prod(1 + v) - 1) if how == "prod" else g.sum()
    return value.where(g.count() >= MIN_MONTH_DAYS)


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    when = check_clock(clock)
    roots = {r: _root(r, when) for r in ROOTS}
    daily = {r: _score_frames(x) for r, x in roots.items()}
    ends = {
        k: pd.DataFrame({r: _month_end(daily[r][k]) for r in ROOTS})
        for k in ("score", "mom", "mom_12_1", "carry", "top5_share")
    }
    r1 = pd.DataFrame({r: roots[r].r1 for r in ROOTS}).sort_index()
    d = pd.DataFrame({r: roots[r].r1 - roots[r].r2 for r in ROOTS}).sort_index()
    r1_m = pd.DataFrame({r: _monthly(roots[r].r1, "prod") for r in ROOTS})
    d_m = pd.DataFrame({r: _monthly(roots[r].r1 - roots[r].r2, "sum") for r in ROOTS})

    scored_any = ends["score"].notna().any(axis=1)
    from_first = ends["score"].loc[scored_any.idxmax() :]
    coverage = from_first.notna().mean()
    scored = [r for r in ROOTS if coverage[r] >= 0.5]
    panel = ends["score"][scored]
    panel = panel[panel.notna().sum(axis=1) >= MIN_ROOTS]

    regimes = load_regimes(REGIMES, start=START, clock=clock)
    month = regimes.index.to_period("M")
    in_state = regimes.groupby(month).mean() > 0.5  # more than half of the sessions
    any_day = regimes.groupby(month).max() > 0
    return SimpleNamespace(
        clock=when,
        roots=roots,
        daily=daily,
        ends=ends,
        r1=r1,
        d=d,
        r1_m=r1_m,
        d_m=d_m,
        coverage=coverage,
        scored=scored,
        panel=panel,
        regimes=regimes,
        in_state=in_state,
        any_day=any_day,
    )


def _r(x, n: int = 3):
    return None if x is None or not np.isfinite(x) else round(float(x), n)


def rank_corr(a: pd.Series, b: pd.Series) -> float:
    """Spearman correlation over the names both have, with at least 4 of them."""
    both = pd.concat([a, b], axis=1).dropna()
    if len(both) < MIN_ROOTS:
        return np.nan
    return both.iloc[:, 0].rank().corr(both.iloc[:, 1].rank())


def rank_autocorr(panel: pd.DataFrame, lag: int) -> pd.Series:
    """Rank correlation of the score at month t with month t - lag, indexed by t."""
    out = {}
    for t in panel.index:
        if t - lag in panel.index:
            out[t] = rank_corr(panel.loc[t], panel.loc[t - lag])
    return pd.Series(out, dtype=float).dropna()


@eda_check(
    link="who",
    implication="open interest leaves the front month in the 20 sessions before it stops being the first leg",
    refuted_if="fewer than 5 of 8 roots reach one half (median over contracts)",
)
def roll_demand_is_concentrated(ctx):
    per_root, counts = {}, {}
    for r, x in ctx.roots.items():
        front = x.legs["front"]
        left = []
        for contract in front.dropna().unique():
            at = np.flatnonzero((front == contract).to_numpy())
            last = at[-1]
            if last == len(front) - 1 or last < 20 or contract not in x.oi.columns:
                continue  # still the first leg at the cutoff, or too early
            now = x.oi[contract].iloc[last]
            before = x.oi[contract].iloc[last - 20]
            if np.isfinite(now) and np.isfinite(before) and before > 0:
                left.append(1 - float(now) / float(before))
        per_root[r] = _r(np.median(left)) if left else None
        counts[r] = len(left)
    reached = [r for r, v in per_root.items() if v is not None and v >= 0.5]
    return Outcome(
        "holds" if len(reached) >= 5 else "refuted",
        {
            "median_share_left": per_root,
            "contracts": counts,
            "roots_at_half": len(reached),
        },
        f"{len(reached)} of 8 roots reach one half",
    )


@eda_check(
    link="pressure",
    implication="the first-second spread moves more in high-volatility months",
    refuted_if="median over roots of mean |monthly spread return| inside over outside high_vol is 1.0 or less",
)
def spread_moves_more_in_high_vol(ctx):
    state = ctx.in_state["high_vol"].reindex(ctx.d_m.index)
    ratios, inside = {}, {}
    for r in ROOTS:
        s = ctx.d_m[r].abs().dropna()
        flag = state.reindex(s.index).fillna(False).astype(bool)
        ratios[r] = _r(s[flag].mean() / s[~flag].mean())
        inside[r] = int(flag.sum())
    med = float(np.nanmedian([v for v in ratios.values() if v is not None]))
    status = "holds" if med >= 1.2 else "refuted" if med <= 1.0 else "undecided"
    return Outcome(
        status,
        {"median_ratio": _r(med), "ratio_by_root": ratios, "high_vol_months": inside},
        f"median ratio {med:.2f}",
    )


@eda_check(
    link="trace",
    implication="a large first-second month comes with open interest moving between the two months",
    refuted_if="median over roots of the |share change| ratio (top fifth of |spread| months over the rest) is 1.0 or less",
)
def spread_months_move_open_interest(ctx):
    ratios, months, level = {}, {}, {}
    for r, x in ctx.roots.items():
        legs = _month_end(x.legs[["front", "next"]])
        oi = _month_end(x.oi)
        change, share_prev = {}, []
        for t in legs.index:
            if t - 1 not in legs.index:
                continue
            a, b = legs.at[t - 1, "front"], legs.at[t - 1, "next"]
            if not isinstance(a, str) or not isinstance(b, str):
                continue
            va = oi.loc[[t - 1, t], a].to_numpy(float, na_value=np.nan)
            vb = oi.loc[[t - 1, t], b].to_numpy(float, na_value=np.nan)
            total = va + vb
            if np.all(np.isfinite(total)) and np.all(total > 0):
                change[t] = va[1] / total[1] - va[0] / total[0]
                share_prev.append(va[0] / total[0])
        s = pd.Series(change, dtype=float)
        dev = (s - s.groupby(s.index.month).transform("median")).abs()
        both = pd.DataFrame({"dev": dev, "spread": ctx.d_m[r].abs()}).dropna()
        top = both["spread"] >= both["spread"].quantile(0.8)
        ratios[r] = _r(both.loc[top, "dev"].mean() / both.loc[~top, "dev"].mean())
        months[r] = int(len(both))
        level[r] = _r(np.median(share_prev)) if share_prev else None
    med = float(np.nanmedian([v for v in ratios.values() if v is not None]))
    status = "holds" if med >= 1.1 else "refuted" if med <= 1.0 else "undecided"
    return Outcome(
        status,
        {
            "median_ratio": _r(med),
            "ratio_by_root": ratios,
            "months": months,
            "median_first_leg_oi_share": level,
        },
        f"median ratio {med:.2f}",
    )


@eda_check(
    link="trace",
    implication="the score is not 12-month momentum or carry read again",
    refuted_if="the median month-end rank correlation with momentum or with carry is 0.7 or more",
)
def score_is_not_momentum_or_carry(ctx):
    out = {}
    for name in ("mom", "carry"):
        other = ctx.ends[name][ctx.scored]
        c = pd.Series(
            {t: rank_corr(ctx.panel.loc[t], other.loc[t]) for t in ctx.panel.index}
        ).dropna()
        out[name] = (float(c.median()), float(c.mean()), int(len(c)))
    worst = max(v[0] for v in out.values())
    status = "refuted" if worst >= 0.7 else "holds" if worst <= 0.4 else "undecided"
    return Outcome(
        status,
        {
            "median_vs_momentum": _r(out["mom"][0]),
            "median_vs_carry": _r(out["carry"][0]),
            "mean_vs_momentum": _r(out["mom"][1]),
            "mean_vs_carry": _r(out["carry"][1]),
            "months": out["mom"][2],
            "scored_roots": ctx.scored,
        },
        f"momentum {out['mom'][0]:.2f}, carry {out['carry'][0]:.2f}",
    )


@eda_check(
    link="trace",
    implication="the roots at the ends of the ranking change over time",
    refuted_if="fewer than 5 roots spend 10% of month ends at an end, or the 12-month rank autocorrelation is 0.7 or more",
)
def ranks_move_between_roots(ctx):
    p = ctx.panel
    rank = p.rank(axis=1)
    n = p.notna().sum(axis=1)
    at_end = rank.le(2) | rank.ge(n - 1, axis=0)
    share = {r: _r(at_end[r][p[r].notna()].mean()) for r in ctx.scored}
    moving = sum(1 for v in share.values() if v is not None and v >= 0.10)
    ac = float(rank_autocorr(p, 12).mean())
    if moving < 5 or ac >= 0.7:
        status = "refuted"
    elif moving >= 6 and ac < 0.5:
        status = "holds"
    else:
        status = "undecided"
    return Outcome(
        status,
        {
            "share_at_an_end": share,
            "roots_at_10pct": moving,
            "rank_autocorr_12m": _r(ac),
            "month_ends": int(len(p)),
            "coverage_by_root": ctx.coverage.round(3).to_dict(),
        },
        f"{moving} roots reach 10%; 12-month rank autocorrelation {ac:.2f}",
    )


@eda_check(
    link="returns",
    implication="the 8 roots give at least 4 effective independent bets (monthly first-leg returns)",
    refuted_if="the effective number of bets is under 4",
)
def eight_roots_are_enough_bets(ctx):
    m = ctx.r1_m[ROOTS].dropna()
    corr = m.corr()
    lam = np.linalg.eigvalsh(corr.to_numpy())
    bets = float(lam.sum() ** 2 / (lam**2).sum())
    off = corr.to_numpy()[np.triu_indices(len(ROOTS), 1)]
    return Outcome(
        "holds" if bets >= 4 else "refuted",
        {
            "effective_bets": _r(bets, 2),
            "months": int(len(m)),
            "first": str(m.index.min()),
            "last": str(m.index.max()),
            "mean_pair_corr": _r(off.mean()),
            "max_pair_corr": _r(off.max()),
            "pc1_share": _r(lam.max() / lam.sum()),
        },
        f"{bets:.2f} effective bets from 8 roots",
    )


@eda_check(
    link="returns",
    implication="the score's ranking lasts from one month end to the next",
    refuted_if="mean 1-month rank autocorrelation under 0.5",
)
def score_lasts_a_month(ctx):
    ac = rank_autocorr(ctx.panel, 1)
    mean = float(ac.mean())
    status = "holds" if mean >= 0.7 else "refuted" if mean < 0.5 else "undecided"
    return Outcome(
        status,
        {"rank_autocorr_1m": _r(mean), "pairs": int(len(ac))},
        f"1-month rank autocorrelation {mean:.2f}",
    )


@eda_check(
    link="failure:vol_spike",
    implication="a volatility spike reshuffles the ranking",
    refuted_if="the 1-month rank autocorrelation in months with a vol_spike day is no lower (difference 0 or above)",
)
def vol_spike_reshuffles_ranks(ctx):
    ac = rank_autocorr(ctx.panel, 1)
    flag = ctx.any_day["vol_spike"].reindex(ac.index).fillna(False).astype(bool)
    diff = float(ac[flag].mean() - ac[~flag].mean())
    status = "holds" if diff <= -0.10 else "refuted" if diff >= 0 else "undecided"
    return Outcome(
        status,
        {
            "with_spike": _r(ac[flag].mean()),
            "without": _r(ac[~flag].mean()),
            "difference": _r(diff),
            "months_with": int(flag.sum()),
            "months_without": int((~flag).sum()),
        },
        f"difference {diff:+.2f}",
    )


@eda_check(
    link="failure:equity_bear",
    implication="in an equity bear market the roots move together",
    refuted_if="mean pairwise correlation inside minus outside equity_bear is under 0.05",
)
def equity_bear_joins_the_roots(ctx):
    flag = ctx.regimes["equity_bear"].reindex(ctx.r1.index) == 1

    def mean_corr(frame):
        c = frame.corr(min_periods=20).to_numpy()
        return float(np.nanmean(c[np.triu_indices(len(ROOTS), 1)]))

    inside, outside = mean_corr(ctx.r1[flag]), mean_corr(ctx.r1[~flag])
    diff = inside - outside
    status = "holds" if diff >= 0.10 else "refuted" if diff < 0.05 else "undecided"
    return Outcome(
        status,
        {
            "inside": _r(inside),
            "outside": _r(outside),
            "difference": _r(diff),
            "days_inside": int(flag.sum()),
            "days_outside": int((~flag).sum()),
        },
        f"correlation {outside:.2f} outside, {inside:.2f} inside",
    )


@eda_check(
    link="failure:post_2021",
    implication="the imbalances are smaller from 2021 on (post_2021)",
    refuted_if="the cross-sectional spread of the score and the mean |monthly spread return| are both 1.0 or more of their earlier level",
)
def imbalance_shrinks_after_2021(ctx):
    xs = ctx.panel.std(axis=1)
    post = ctx.in_state["post_2021"].reindex(xs.index).fillna(False).astype(bool)
    r_score = float(xs[post].median() / xs[~post].median())
    pooled = ctx.d_m.abs().stack().dropna()
    p2 = ctx.in_state["post_2021"].reindex(pooled.index.get_level_values(0))
    p2 = p2.fillna(False).astype(bool).to_numpy()
    r_spread = float(pooled[p2].mean() / pooled[~p2].mean())
    status = "holds" if min(r_score, r_spread) < 1.0 else "refuted"
    by_root = {}
    for r in ROOTS:
        s = ctx.d_m[r].abs().dropna()
        f = ctx.in_state["post_2021"].reindex(s.index).fillna(False).astype(bool)
        by_root[r] = _r(s[f].mean() / s[~f].mean())
    return Outcome(
        status,
        {
            "score_dispersion_ratio": _r(r_score),
            "spread_size_ratio": _r(r_spread),
            "spread_ratio_by_root": by_root,
            "months_post": int(post.sum()),
            "months_before": int((~post).sum()),
        },
        f"score dispersion {r_score:.2f}, spread size {r_spread:.2f}",
    )


@eda_check(
    link="failure:delivery_squeeze",
    implication="the 12-month score is not made by a few days",
    refuted_if="3 or more roots have a median top-5-day share of one half or more",
)
def score_is_not_a_few_days(ctx):
    share = ctx.ends["top5_share"][ctx.scored]
    med = {r: _r(share[r].median()) for r in ctx.scored}
    high = sum(1 for v in med.values() if v is not None and v >= 0.5)
    low = sum(1 for v in med.values() if v is not None and v < 0.25)
    status = "refuted" if high >= 3 else "holds" if low >= 5 else "undecided"
    return Outcome(
        status,
        {
            "median_top5_share": med,
            "roots_half_or_more": high,
            "roots_under_quarter": low,
        },
        f"{low} roots under one quarter, {high} at one half or more",
    )
