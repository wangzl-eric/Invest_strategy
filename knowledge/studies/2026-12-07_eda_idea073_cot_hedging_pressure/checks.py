"""IDEA-073 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2.

All descriptive: none pairs the score with returns that come after it. Definitions (hedging pressure, the
score, when a report may be used, months and regimes) are the ones fixed in eda_plan.md before any data run.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd

from alpha_research.quant_data.futures.continuous import label_contracts, load_chain
from alpha_research.quant_data.futures.curve_features import curve_features
from alpha_research.quant_data.futures.spec import get_spec
from alpha_research.quant_data.pipelines.ingest_cftc_cot import load_cot
from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import check_clock, load_etf_panel, load_regimes

#: CFTC contract market code -> (name, CME root, ETF)
MARKETS = {
    "088691": ("gold", "GC", "GLD"),
    "084691": ("silver", "SI", "SLV"),
    "085692": ("copper", "HG", "CPER"),
    "076651": ("platinum", "PL", "PPLT"),
    "075651": ("palladium", "PA", "PALL"),
    "067651": ("wti_crude", "CL", "USO"),
    "023651": ("natural_gas", "NG", "UNG"),
    "002602": ("corn", "ZC", "CORN"),
    "005602": ("soybeans", "ZS", "SOYB"),
    "001602": ("wheat_srw", "ZW", "WEAT"),
    "042601": ("note_2y", "ZT", "SHY"),
    "044601": ("note_5y", "ZF", "IEI"),
    "043602": ("note_10y", "ZN", "IEF"),
    "020601": ("bond", "ZB", "TLT"),
}
CODES = list(MARKETS)
#: earlier codes of the same contract, joined as the plan allows: P1 shows each old code ends 1997-12-30 under
#: the same market name and the new one starts the next week, 1998-01-06
OLD_CODES = {"002601": "002602", "005601": "005602", "001601": "001602"}
COMMODITY = CODES[:10]
NAMES = {c: v[0] for c, v in MARKETS.items()}
ROOTS = {c: v[1] for c, v in MARKETS.items()}
ETFS = {c: v[2] for c, v in MARKETS.items()}
REGIMES = ["vol_spike", "equity_bear", "dollar_rally", "post_2021", "high_vol"]

POSITIONS_START = pd.Timestamp("1990-01-01")
SCORE_START = pd.Period("2006-06", "M")
CURVE_START = "2010-06-01"
ALL14_START = pd.Period("2011-10", "M")
USE_LAG = pd.Timedelta(days=7)  # a report is used from its as-of date + 7 calendar days
WINDOW_WEEKS, MIN_WEEKS = 52, 46
MIN_MONTH_DAYS = 15
MIN_NAMES = (
    10  # month ends with fewer scored markets are left out of cross-sectional rows
)


def _weekly(frame: pd.DataFrame, values: pd.Series) -> pd.DataFrame:
    """Report date x market name, one value per market and as-of date."""
    out = frame.assign(v=values).pivot(
        index="report_date", columns="market_code", values="v"
    )
    return out.reindex(columns=CODES).rename(columns=NAMES).sort_index()


def score_at(hp: pd.DataFrame, sessions: pd.DatetimeIndex) -> pd.DataFrame:
    """S at each session: mean of the 52 latest usable weekly HP; missing below 46 of 52."""
    dates = hp.index.to_numpy()
    values = hp.to_numpy(float)
    out = np.full((len(sessions), hp.shape[1]), np.nan)
    for i, t in enumerate(sessions):
        usable = np.searchsorted(dates, np.datetime64(t - USE_LAG), side="right")
        if usable == 0:
            continue
        lo = max(0, usable - WINDOW_WEEKS)
        # the 52 latest report weeks, counted on the calendar (364 days back from the latest usable one)
        first = np.searchsorted(
            dates, dates[usable - 1] - np.timedelta64(364, "D"), side="right"
        )
        win = values[max(lo, first) : usable]
        n = np.isfinite(win).sum(axis=0)
        with np.errstate(invalid="ignore"):
            mean = np.nanmean(win, axis=0) if len(win) else np.full(hp.shape[1], np.nan)
        out[i] = np.where(n >= MIN_WEEKS, mean, np.nan)
    return pd.DataFrame(out, index=sessions, columns=hp.columns)


def _month_end(s):
    """The value on the last session of each calendar month."""
    month = s.index.to_period("M")
    last = ~pd.Series(month).duplicated(keep="last").to_numpy()
    out = s.iloc[np.flatnonzero(last)]
    out.index = month[last]
    return out


def _monthly(r: pd.DataFrame) -> pd.DataFrame:
    """Compounded monthly return; at least 15 days."""
    month = r.index.to_period("M")
    value = np.expm1(np.log1p(r).groupby(month).sum(min_count=1))
    return value.where(r.groupby(month).count() >= MIN_MONTH_DAYS)


def _front_leg(root: str, when: pd.Timestamp) -> SimpleNamespace:
    """Daily carry and the return of the contract that was the first leg the session before."""
    prices, liquidity = load_chain(root, CURVE_START, when)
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
    held = curve["front"].to_numpy(object)
    values = px.to_numpy(float, na_value=np.nan)
    column = {c: j for j, c in enumerate(px.columns)}
    r = np.full(len(sessions), np.nan)
    for i in range(1, len(sessions)):
        j = column.get(held[i - 1])
        if j is None:
            continue
        before, now = values[i - 1, j], values[i, j]
        if np.isfinite(before) and np.isfinite(now) and before > 0 and now > 0:
            r[i] = now / before - 1
    carry = pd.Series(curve["carry"].to_numpy(float), index=sessions)
    return SimpleNamespace(
        carry=carry,
        r1=pd.Series(r, index=sessions),
        front=curve["front"].set_axis(sessions),
    )


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    when = check_clock(clock)
    legacy = load_cot("legacy")
    legacy = legacy.assign(market_code=legacy["market_code"].replace(OLD_CODES))
    legacy = legacy[legacy["market_code"].isin(CODES) & (legacy["report_date"] <= when)]
    cl, cs = (
        legacy["commercial_positions_long_all"],
        legacy["commercial_positions_short_all"],
    )
    nl, ns = (
        legacy["noncommercial_positions_long_all"],
        legacy["noncommercial_positions_short_all"],
    )
    oi = legacy["open_interest_all"]
    hp = _weekly(legacy, (cs - cl) / (cs + cl))
    nc = _weekly(legacy, (nl - ns) / oi)
    cn = _weekly(legacy, (cl - cs) / oi)

    disagg = load_cot("disaggregated")
    disagg = disagg[
        disagg["market_code"].isin(COMMODITY) & (disagg["report_date"] <= when)
    ]
    pl, ps = (
        disagg["prod_merc_positions_long_all"],
        disagg["prod_merc_positions_short_all"],
    )
    hp_pm = _weekly(disagg, (ps - pl) / (ps + pl))

    tickers = [ETFS[c] for c in CODES]
    etf = load_etf_panel(tickers + ["SPY"], clock=when)
    sessions = etf["ret"]["SPY"].dropna().index
    ret = etf["ret"][tickers].rename(columns={ETFS[c]: NAMES[c] for c in CODES})
    ret_m = _monthly(ret)

    score = score_at(hp, sessions)
    score_m = _month_end(score)
    panel = score_m.loc[SCORE_START:]
    panel = panel[panel.notna().sum(axis=1) >= MIN_NAMES]

    legs = {NAMES[c]: _front_leg(ROOTS[c], when) for c in CODES}
    carry = pd.DataFrame({k: v.carry for k, v in legs.items()}).sort_index()
    r1 = pd.DataFrame({k: v.r1 for k, v in legs.items()}).sort_index()
    carry_m = _month_end(carry.reindex(columns=list(NAMES.values())))
    r1_m = _monthly(r1.reindex(columns=list(NAMES.values())))

    regimes = load_regimes(REGIMES, clock=when)
    month = regimes.index.to_period("M")
    in_state = regimes.groupby(month).mean() > 0.5  # more than half of the sessions
    return SimpleNamespace(
        clock=when,
        legacy=legacy,
        disagg=disagg,
        hp=hp,
        nc=nc,
        cn=cn,
        hp_pm=hp_pm,
        etf=etf,
        ret=ret,
        ret_m=ret_m,
        sessions=sessions,
        score=score,
        score_m=score_m,
        panel=panel,
        legs=legs,
        carry=carry,
        r1=r1,
        carry_m=carry_m,
        r1_m=r1_m,
        regimes=regimes,
        in_state=in_state,
    )


def _r(x, n: int = 3):
    return None if x is None or not np.isfinite(x) else round(float(x), n)


def rank_corr(a: pd.Series, b: pd.Series, min_names: int = MIN_NAMES) -> float:
    both = pd.concat([a, b], axis=1).dropna()
    if len(both) < min_names:
        return np.nan
    return both.iloc[:, 0].rank().corr(both.iloc[:, 1].rank())


def rank_autocorr(panel: pd.DataFrame, lag: int) -> pd.Series:
    out = {
        t: rank_corr(panel.loc[t], panel.loc[t - lag])
        for t in panel.index
        if t - lag in panel.index
    }
    return pd.Series(out, dtype=float).dropna()


def _window(frame: pd.DataFrame, start, end=None) -> pd.DataFrame:
    end = end if end is not None else frame.index.max()
    return frame.loc[
        (frame.index >= pd.Timestamp(start)) & (frame.index <= pd.Timestamp(end))
    ]


def _mean_pair_corr(r: pd.DataFrame) -> float:
    c = r.dropna().corr().to_numpy()
    return float(c[np.triu_indices(len(c), 1)].mean())


@eda_check(
    link="who",
    implication="producers who sell output forward make commercials net short in most commodity markets most of the time",
    refuted_if="fewer than 5 of the 10 commodity markets are net short (HP > 0) in 60% or more of weeks, 1990-01 to 2025-09",
)
def commodity_hedgers_are_net_short(ctx):
    hp = _window(ctx.hp, POSITIONS_START)
    share = {k: _r((hp[k].dropna() > 0).mean()) for k in hp.columns}
    weeks = {k: int(hp[k].notna().sum()) for k in hp.columns}
    names = [NAMES[c] for c in COMMODITY]
    reached = [k for k in names if share[k] is not None and share[k] >= 0.6]
    n = len(reached)
    status = "holds" if n >= 7 else "refuted" if n < 5 else "undecided"
    return Outcome(
        status,
        {"share_net_short": share, "weeks": weeks, "commodity_markets_at_60pct": n},
        f"{n} of 10 commodity markets net short in 60% or more of weeks",
    )


@eda_check(
    link="pressure",
    implication="the hedgers' change in position is absorbed by speculators, not by small traders",
    refuted_if="median over the 14 of the correlation of weekly changes (commercial net vs noncommercial net, over OI) is above -0.5",
)
def speculators_take_the_other_side(ctx):
    corr = {}
    for k in ctx.cn.columns:
        both = _window(
            pd.DataFrame({"c": ctx.cn[k], "n": ctx.nc[k]}), POSITIONS_START
        ).dropna()
        gap = both.index.to_series().diff().dt.days
        d = both.diff()[gap.le(10)]  # consecutive report weeks only
        corr[k] = _r(d["c"].corr(d["n"]))
    med = float(np.nanmedian([v for v in corr.values() if v is not None]))
    status = "holds" if med <= -0.7 else "refuted" if med > -0.5 else "undecided"
    return Outcome(
        status,
        {"median_corr": _r(med), "corr_by_market": corr},
        f"median correlation {med:.2f}",
    )


@eda_check(
    link="pressure",
    implication="the lean is not a fixed ordering of markets, so ranking it is not a fixed tilt",
    refuted_if="the 12-month rank autocorrelation of S across the 14 (mean over month ends 2006-06 to 2025-09) is 0.85 or more",
)
def lean_moves_across_markets(ctx):
    p = ctx.panel
    pct = p.rank(axis=1, pct=True)
    at_end = (pct <= 1 / 3) | (pct > 2 / 3)
    share = {k: _r(at_end[k][p[k].notna()].mean()) for k in p.columns}
    moving = sum(1 for v in share.values() if v is not None and v >= 0.15)
    ac = float(rank_autocorr(p, 12).mean())
    ac1 = float(rank_autocorr(p, 1).mean())
    if ac >= 0.85:
        status = "refuted"
    elif ac < 0.7 and moving >= 10:
        status = "holds"
    else:
        status = "undecided"
    return Outcome(
        status,
        {
            "rank_autocorr_12m": _r(ac),
            "rank_autocorr_1m": _r(ac1),
            "share_in_top_or_bottom_third": share,
            "markets_at_15pct": moving,
            "month_ends": int(len(p)),
            "first": str(p.index.min()),
            "last": str(p.index.max()),
        },
        f"12-month rank autocorrelation {ac:.2f}; {moving} of 14 markets reach 15%",
    )


@eda_check(
    link="failure:commercial_mix",  # was "who"; relabelled 2026-12-07 after the run (eda_plan.md note 1)
    implication="in commodities the legacy commercial class is mostly producers and merchants, not swap dealers",
    refuted_if="median over the 10 commodity markets of the weekly correlation of legacy HP with producer/merchant HP is under 0.5",
)
def legacy_commercials_are_hedgers(ctx):
    corr, weeks = {}, {}
    for c in COMMODITY:
        k = NAMES[c]
        both = pd.DataFrame({"legacy": ctx.hp[k], "pm": ctx.hp_pm[k]}).dropna()
        corr[k] = _r(both["legacy"].corr(both["pm"]))
        weeks[k] = int(len(both))
    med = float(np.nanmedian([v for v in corr.values() if v is not None]))
    status = "holds" if med >= 0.7 else "refuted" if med < 0.5 else "undecided"
    return Outcome(
        status,
        {"median_corr": _r(med), "corr_by_market": corr, "weeks": weeks},
        f"median correlation {med:.2f}",
    )


@eda_check(
    link="trace",
    implication="net-short hedging comes with backwardation, without being carry read again",
    refuted_if="median month-end rank correlation of S with carry (2010-07 to 2025-09) is 0 or below, or 0.7 or above",
)
def lean_goes_with_the_curve(ctx):
    p = ctx.panel.loc[pd.Period("2010-07", "M") :]
    c = pd.Series(
        {
            t: rank_corr(p.loc[t], ctx.carry_m.loc[t])
            for t in p.index
            if t in ctx.carry_m.index
        }
    ).dropna()
    names = pd.Series(
        {
            t: int(pd.concat([p.loc[t], ctx.carry_m.loc[t]], axis=1).dropna().shape[0])
            for t in c.index
        }
    )
    med = float(c.median())
    if med <= 0 or med >= 0.7:
        status = "refuted"
    elif 0.1 <= med <= 0.6:
        status = "holds"
    else:
        status = "undecided"
    return Outcome(
        status,
        {
            "median_rank_corr": _r(med),
            "mean_rank_corr": _r(c.mean()),
            "share_positive": _r((c > 0).mean()),
            "month_ends": int(len(c)),
            "names_min": int(names.min()),
            "names_median": float(names.median()),
        },
        f"median rank correlation with carry {med:.2f}",
    )


@eda_check(
    link="trace",
    implication="each ETF carries its market's futures return closely enough to collect the payment",
    refuted_if="the monthly ETF vs CME front-leg return correlation is under 0.6 in 3 or more of the 14 markets",
)
def etfs_follow_their_futures(ctx):
    corr, months = {}, {}
    for k in ctx.ret_m.columns:
        both = pd.DataFrame({"etf": ctx.ret_m[k], "fut": ctx.r1_m[k]}).dropna()
        both = both.loc[: pd.Period(ctx.clock, "M")]
        corr[k] = _r(both["etf"].corr(both["fut"]))
        months[k] = int(len(both))
    high = sum(1 for v in corr.values() if v is not None and v >= 0.8)
    low = [k for k, v in corr.items() if v is None or v < 0.6]
    status = "refuted" if len(low) >= 3 else "holds" if high >= 12 else "undecided"
    return Outcome(
        status,
        {
            "corr_by_market": corr,
            "months": months,
            "markets_at_0_8": high,
            "markets_under_0_6": low,
        },
        f"{high} of 14 at 0.8 or more; {len(low)} under 0.6",
    )


@eda_check(
    link="returns",
    implication="the 14 ETFs' monthly returns give at least 6 effective independent bets (2011-10 to 2025-09)",
    refuted_if="the effective number of bets is under 4",
)
def fourteen_markets_are_enough_bets(ctx):
    m = ctx.ret_m.loc[ALL14_START : pd.Period(ctx.clock, "M")].dropna()
    corr = m.corr()
    lam = np.linalg.eigvalsh(corr.to_numpy())
    bets = float(lam.sum() ** 2 / (lam**2).sum())
    off = corr.to_numpy()[np.triu_indices(len(corr), 1)]
    status = "holds" if bets >= 6 else "refuted" if bets < 4 else "undecided"
    return Outcome(
        status,
        {
            "effective_bets": _r(bets, 2),
            "months": int(len(m)),
            "first": str(m.index.min()),
            "last": str(m.index.max()),
            "mean_pair_corr": _r(off.mean()),
            "max_pair_corr": _r(off.max()),
            "pc1_share": _r(lam.max() / lam.sum()),
        },
        f"{bets:.2f} effective bets from 14 ETFs",
    )


@eda_check(
    link="failure:post_2021",
    implication="more index and trend capital absorbs hedging cheaply, so the leans narrow from 2021 on",
    refuted_if="median cross-sectional SD of S in post_2021 months over 2006-06 to 2020-12 months is 1.0 or more",
)
def lean_shrinks_after_2021(ctx):
    sd = ctx.panel.std(axis=1)
    flag = ctx.in_state["post_2021"].reindex(sd.index).fillna(False).astype(bool)
    before = sd[(~flag) & (sd.index <= pd.Period("2020-12", "M"))]
    ratio = float(sd[flag].median() / before.median())
    return Outcome(
        "holds" if ratio < 1 else "refuted",
        {
            "ratio": _r(ratio),
            "median_post": _r(sd[flag].median()),
            "median_before": _r(before.median()),
            "months_post": int(flag.sum()),
            "months_before": int(len(before)),
        },
        f"ratio {ratio:.2f}",
    )


def _inside_outside(ctx, regime: str, cols) -> tuple[float, float, int, int]:
    r = ctx.ret[cols]
    r = r[(r.index.to_period("M") >= ALL14_START) & (r.index <= ctx.clock)].dropna()
    flag = (
        ctx.in_state[regime]
        .reindex(r.index.to_period("M"))
        .fillna(False)
        .to_numpy(bool)
    )
    return (
        _mean_pair_corr(r[flag]),
        _mean_pair_corr(r[~flag]),
        int(flag.sum()),
        int((~flag).sum()),
    )


@eda_check(
    link="failure:equity_bear",
    implication="in an equity bear market the 14 move together and the cross-section has less to sort",
    refuted_if="mean pairwise daily correlation inside equity_bear months exceeds outside by under 0.05",
)
def markets_fall_together_in_bear(ctx):
    inside, outside, n_in, n_out = _inside_outside(
        ctx, "equity_bear", list(ctx.ret.columns)
    )
    diff = inside - outside
    status = "holds" if diff >= 0.10 else "refuted" if diff < 0.05 else "undecided"
    return Outcome(
        status,
        {
            "inside": _r(inside),
            "outside": _r(outside),
            "difference": _r(diff),
            "days_inside": n_in,
            "days_outside": n_out,
        },
        f"correlation {outside:.2f} outside, {inside:.2f} inside",
    )


@eda_check(
    link="failure:dollar_rally",
    implication="a dollar rally pushes the 10 commodity ETFs together whatever the hedging",
    refuted_if="mean pairwise daily correlation of the 10 commodity ETFs inside dollar_rally months minus outside is 0 or below",
)
def commodities_fall_together_in_dollar_rally(ctx):
    cols = [NAMES[c] for c in COMMODITY]
    inside, outside, n_in, n_out = _inside_outside(ctx, "dollar_rally", cols)
    diff = inside - outside
    status = "holds" if diff >= 0.05 else "refuted" if diff <= 0 else "undecided"
    return Outcome(
        status,
        {
            "inside": _r(inside),
            "outside": _r(outside),
            "difference": _r(diff),
            "days_inside": n_in,
            "days_outside": n_out,
        },
        f"correlation {outside:.2f} outside, {inside:.2f} inside",
    )


@eda_check(
    link="failure:vol_spike",
    implication="after a volatility spike speculators cut, so the side that is paid gives back",
    refuted_if="the mean 4-week change of |NC| after a report week holding a vol_spike session is no lower than the rest",
)
def speculators_cut_after_vol_spike(ctx):
    spike = ctx.regimes["vol_spike"].fillna(0)
    spike_days = spike.index[spike.to_numpy() > 0].to_numpy()
    after, rest = [], []
    for k in ctx.nc.columns:
        s = _window(ctx.nc[k].dropna().abs(), POSITIONS_START)
        s = s[s.index + pd.Timedelta(days=28) <= ctx.clock]
        dates = s.index
        ahead = s.shift(-4)
        span = (dates.to_series().shift(-4) - dates.to_series()).dt.days
        change = (ahead - s)[span.le(35).to_numpy()]
        for t, v in change.dropna().items():
            lo = np.searchsorted(
                spike_days, np.datetime64(t - pd.Timedelta(days=7)), side="right"
            )
            hi = np.searchsorted(spike_days, np.datetime64(t), side="right")
            (after if hi > lo else rest).append(v)
    diff = float(np.mean(after) - np.mean(rest))
    status = "holds" if diff <= -0.01 else "refuted" if diff >= 0 else "undecided"
    return Outcome(
        status,
        {
            "after_spike": _r(np.mean(after), 4),
            "rest": _r(np.mean(rest), 4),
            "difference": _r(diff, 4),
            "n_after": len(after),
            "n_rest": len(rest),
        },
        f"difference {diff:+.4f}",
    )
