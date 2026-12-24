"""IDEA-115 EDA: profitable companies instead of the whole market. One @eda_check per row of eda_plan.md section 3.

Two rules of the plan are built in: Ken French is read from 1993-01 only (RES-001), and nothing here gives QUAL's average
return over the market (that is the declared look: run_looks.py, run once on 2026-12-24, its result in p7_detail.json). ``fit`` therefore drops the constant of every
regression of a fund.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from alpha_research.quant_data import research
from knowledge.shared.eda import explore as X
from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import cutoff, load_cash, load_etf_panel, load_regimes

HERE = Path(__file__).resolve().parent
BOOK = HERE.parent / "2026-12-12_base_book_components/results/daily.csv.gz"
FIRST = "1993-01-01"
FUNDS = ["QUAL", "SPY", "USMV", "SCHD", "XLK", "IWO", "IWN", "IEF", "TLT", "GLD", "GSG", "XLP"]  # fmt: skip
FACTORS = ["Mkt-RF", "RF", "SMB", "HML", "RMW", "CMA", "Mom"]
#: fixed in the plan
MANIA = {"1998-10..2000-02": ("1998-10", "2000-02"), "2020-04..2021-01": ("2020-04", "2021-01")}  # fmt: skip
STRETCH = {"1993-99": ("1993-01", "1999-12"), "2000-09": ("2000-01", "2009-12"), "2010-19": ("2010-01", "2019-12"), "2020-25": ("2020-01", "2025-07")}  # fmt: skip
INDEX_CHANGE = "2015-09"  # QUAL's index became sector neutral
MIN_LOADING, MIN_R2, MIN_REST = 0.15, 0.05, 1.0  # the plan's lines
NW = 3


# ---------------------------------------------------------------------------------------------------------- loading
def french(freq: str) -> pd.DataFrame:
    """Factor returns by the day (or month-end) they belong to; the clock leaves out the last two months."""
    c = cutoff()
    ids = FACTORS if freq == "monthly" else FACTORS[:5]
    d = research.load(f"french_{freq}", ids, FIRST, c, c)
    w = d.pivot(index="reference_date", columns="id", values="value")
    assert w.index.min() >= pd.Timestamp(FIRST), "RES-001: nothing before 1993"
    return w


def reference_months(ids: list) -> pd.DataFrame:
    """FRED monthly series by the month they describe (for same-month facts, never a rule)."""
    c = cutoff()
    held = [i for i in ids if i == "DGS10"]  # RES-001: no Treasury yield before 1993
    free = [i for i in ids if i not in held]
    d = pd.concat(
        [
            research.load("fred", s, first, c, c)
            for s, first in ((free, "1991-01-01"), (held, FIRST))
            if s
        ]
    )
    d = d.assign(m=pd.to_datetime(d["reference_date"]).dt.to_period("M"))
    return d.pivot_table(index="m", columns="id", values="value", aggfunc="last")


def to_months(daily: pd.DataFrame, skip: int = 0) -> pd.DataFrame:
    """Compounded calendar months. ``skip=10``: from a month's 10th session (excluded) to the next month's 10th."""
    d = daily.copy()
    m = d.index.to_period("M")
    if skip:
        k = pd.Series(1, index=d.index).groupby(m).cumsum()
        m = pd.PeriodIndex(np.where(k > skip, m, m - 1), freq="M")
    g = (1 + d).groupby(m)
    out = g.prod(min_count=1) - 1
    n = d.notna().groupby(m).sum()
    out = out.where(n >= 15)  # a month cut by the first or last bar is left out
    return out


def build_context(clock=None):
    panel = load_etf_panel(FUNDS, start=FIRST, clock=clock)
    ret = panel["ret"]
    days = ret["SPY"].dropna().index
    ret = ret.loc[days]
    cash = load_cash(days, clock=clock)
    ex = ret.sub(cash, axis=0)
    ff = french("monthly")
    ff.index = ff.index.to_period("M")
    ffd = french("daily")
    mon = to_months(ret).sub(to_months(cash.to_frame("c"))["c"], axis=0)
    book = pd.read_csv(BOOK, index_col=0, parse_dates=True).loc[: cutoff()]
    bookm = to_months((book[["TD", "cash", "60/40", "SPY"]]))
    reg = load_regimes(
        ["bear_rebound", "rates_rising", "post_2021"], start=FIRST, clock=clock
    )
    return SimpleNamespace(
        panel=panel,
        ret=ret,
        cash=cash,
        ex=ex,
        ff=ff,
        ffd=ffd,
        mon=mon,
        book=bookm["TD"] - bookm["cash"],
        mix=bookm["60/40"] - bookm["cash"],
        reg=reg,
        regm=reg.groupby(reg.index.to_period("M")).last(),
    )


# ---------------------------------------------------------------------------------------------------------- tools
def fit(y: pd.Series, x: pd.DataFrame, lags: int = NW, fund: bool = True) -> dict:
    """Slopes, t, R2. For a fund the constant is dropped: it is what the declared look measures."""
    r = X.ols_nw(y, x, lags)
    if fund:
        r["coef"].pop("const", None)
        r["t"].pop("const", None)
    return r


def after_market(f: pd.Series, m: pd.Series) -> tuple:
    d = pd.concat([f.rename("f"), m.rename("m")], axis=1).dropna()
    b = float(d["f"].cov(d["m"]) / d["m"].var())
    return b, d["f"] - b * d["m"]


def mean_t(x: pd.Series) -> dict:
    x = x.dropna()
    n = len(x)
    if n < 3:
        return dict(n=n)
    return dict(
        n=n,
        mean=100 * 12 * float(x.mean()),
        vol=100 * 12**0.5 * float(x.std()),
        sharpe=float(12**0.5 * x.mean() / x.std()),
        t=float(x.mean() / x.std() * n**0.5),
    )


def state_row(x: pd.Series, on: pd.Series) -> dict:
    """Same-month return in the months of a state, in percent a month."""
    v = 100 * x[on.reindex(x.index).fillna(False).astype(bool)].dropna()
    if not len(v):
        return dict(n=0)
    return dict(
        n=len(v),
        mean=float(v.mean()),
        median=float(v.median()),
        above=float((v > 0).mean()),
        low=float(v.min()),
        high=float(v.max()),
        best_month=str(v.idxmax()),
        worst_month=str(v.idxmin()),
        without_top=float(v.drop(v.abs().idxmax()).mean()) if len(v) > 1 else None,
    )


def worst_tenth(m: pd.Series) -> pd.Series:
    m = m.dropna()
    return m.rank(method="first") <= round(len(m) / 10)


def junk_months(m: pd.Series) -> pd.Series:
    """Market +5% or more, begun 15% or more below its highest month-end of the past twelve months."""
    w = (1 + m).cumprod()
    dd = w / w.rolling(13, min_periods=2).max() - 1
    return (m >= 0.05) & (dd.shift(1) <= -0.15)


def active(ctx, fund="QUAL"):
    """Fund minus a SPY position of its whole-window beta, demeaned so that no average can be read off it."""
    b, a = after_market(ctx.mon[fund], ctx.mon["SPY"])
    return b, a - a.mean()


def jd(**k):
    return {a: (round(b, 4) if isinstance(b, float) else b) for a, b in k.items()}


# ---------------------------------------------------------------------------------------------------------- checks
@eda_check(
    link="who",
    implication="The unprofitable side behaves like lottery stocks: it swings more than the market and moves with small growth firms",
    refuted_if="factor's market beta zero or above, or correlation with small growth minus small value zero or above",
)
def short_side_is_story(ctx):
    b, _ = after_market(ctx.ff["RMW"], ctx.ff["Mkt-RF"])
    story = ctx.mon["IWO"] - ctx.mon["IWN"]
    c = float(ctx.ff["RMW"].corr(story))
    n = int((ctx.ff["RMW"] * story).count())
    later = float(ctx.ff["RMW"].loc["2003-01":].corr(story))
    ok = b < 0 and c < -0.3
    return Outcome(
        "holds" if ok else "refuted" if b >= 0 or c >= 0 else "undecided",
        jd(beta=b, corr_story=c, months=n, corr_story_from_2003=later),
        "",
    )


@eda_check(
    link="pressure",
    implication="Money goes to earning firms when the market falls",
    refuted_if="mean or median of the factor after its beta at or below zero in the market's worst tenth of months",
)
def gains_in_a_panic(ctx):
    f, m = ctx.ff["RMW"], ctx.ff["Mkt-RF"]
    _, e = after_market(f, m)
    on = worst_tenth(m)
    r, q = state_row(f, on), state_row(e, on)
    ok = min(r["mean"], r["median"], q["mean"], q["median"]) > 0
    bad = min(q["mean"], q["median"]) <= 0
    return Outcome(
        "holds" if ok else "refuted" if bad else "undecided",
        jd(
            months=r["n"],
            raw_mean=r["mean"],
            raw_median=r["median"],
            raw_above=r["above"],
            after_beta_mean=q["mean"],
            after_beta_median=q["median"],
            after_beta_above=q["above"],
        ),
        "percent a month",
    )


def loading_table(ctx, fund="QUAL", mon=None, ff=None, window=None):
    mon = ctx.mon if mon is None else mon
    ff = ctx.ff if ff is None else ff
    x = pd.concat(
        [mon["SPY"].rename("SPY"), ff[["RMW", "SMB", "HML"]]], axis=1
    ).dropna()
    y = mon[fund]
    if window:
        x = x.loc[window[0] : window[1]]
    x = x.loc[x.index.intersection(y.dropna().index)]
    y = y.loc[x.index]
    b, a = after_market(y, x["SPY"])
    full, only_m = fit(y, x), fit(y, x[["SPY"]])
    af, a0 = fit(a, x), fit(a, x[["SPY", "SMB", "HML"]])
    a1 = fit(a, x[["RMW"]])
    return dict(
        n=full["n"],
        first=str(x.index[0]),
        last=str(x.index[-1]),
        beta_alone=only_m["coef"]["SPY"],
        r2_market=only_m["r2"],
        r2_all=full["r2"],
        coef=full["coef"],
        t=full["t"],
        active_vol=100 * 12**0.5 * float(a.std()),
        active_r2_all=af["r2"],
        active_r2_without_rmw=a0["r2"],
        active_r2_rmw_alone=a1["r2"],
        rmw_adds=af["r2"] - a0["r2"],
    )


@eda_check(
    link="trace",
    implication="QUAL is on the other side of the overpriced firms: its return over the market moves with the factor",
    refuted_if="loading below 0.15, or the factor adds less than 5 points to the R2 of the active return",
)
def fund_holds_the_factor(ctx):
    r = loading_table(ctx)
    ok = r["coef"]["RMW"] >= MIN_LOADING and r["rmw_adds"] >= MIN_R2
    return Outcome(
        "holds" if ok else "refuted",
        jd(
            months=r["n"],
            loading=r["coef"]["RMW"],
            t=r["t"]["RMW"],
            factor_adds_r2=r["rmw_adds"],
            factor_alone_r2=r["active_r2_rmw_alone"],
            market_r2=r["r2_market"],
            beta=r["beta_alone"],
        ),
        "",
    )


def tech_table(ctx, window=None):
    tech = (ctx.mon["XLK"] - ctx.mon["SPY"]).rename("tech")
    y = ctx.mon["QUAL"]
    d = pd.concat(
        [y, ctx.mon["SPY"], tech, ctx.ff["RMW"], ctx.ff["SMB"], ctx.ff["HML"]], axis=1
    ).dropna()
    if window:
        d = d.loc[window[0] : window[1]]
    _, a = after_market(d["QUAL"], d["SPY"])
    t, f = fit(a, d[["tech"]]), fit(a, d[["RMW"]])
    both = fit(a, d[["tech", "RMW"]])
    all4 = fit(a, d[["SPY", "tech", "RMW", "SMB", "HML"]])
    return dict(
        n=len(d),
        tech_alone=t["r2"],
        tech_loading=t["coef"]["tech"],
        tech_t=t["t"]["tech"],
        factor_alone=f["r2"],
        factor_loading=f["coef"]["RMW"],
        both=both["r2"],
        both_tech=both["coef"]["tech"],
        both_tech_t=both["t"]["tech"],
        both_factor=both["coef"]["RMW"],
        both_factor_t=both["t"]["RMW"],
        factor_adds_to_tech=both["r2"] - t["r2"],
        everything=all4["r2"],
    )


@eda_check(
    link="trace",
    implication="What moves QUAL against the market is profitability, not large technology firms",
    refuted_if="technology explains more of the active return than the factor and the factor adds less than 5 points to it",
)
def not_just_technology(ctx):
    r = tech_table(ctx)
    a, b = tech_table(ctx, ("2013-08", "2015-08")), tech_table(
        ctx, (INDEX_CHANGE, "2025-07")
    )
    ok = r["factor_alone"] > r["tech_alone"]
    bad = not ok and r["factor_adds_to_tech"] < MIN_R2
    return Outcome(
        "holds" if ok else "refuted" if bad else "undecided",
        jd(
            tech_alone_r2=r["tech_alone"],
            factor_alone_r2=r["factor_alone"],
            both_r2=r["both"],
            factor_adds=r["factor_adds_to_tech"],
            tech_loading_before_2015_09=a["tech_loading"],
            tech_loading_after=b["tech_loading"],
        ),
        "",
    )


@eda_check(
    link="returns",
    implication="The factor pays after the market is taken out, across decades",
    refuted_if="without 2000-01 to 2002-12 the mean is at or below 1% a year",
)
def pays_beyond_2000_02(ctx):
    f, m = ctx.ff["RMW"], ctx.ff["Mkt-RF"]
    _, e = after_market(f, m)
    keep = (e.index < "2000-01") | (e.index > "2002-12")
    allm, rest = mean_t(e), mean_t(after_market(f[keep], m[keep])[1])
    by = {
        k: mean_t(after_market(f.loc[a:b], m.loc[a:b])[1])
        for k, (a, b) in STRETCH.items()
    }
    up = sum(v["mean"] > 0 for v in by.values())
    ok = rest["mean"] > MIN_REST and up >= 3
    return Outcome(
        "holds" if ok else "refuted" if rest["mean"] <= MIN_REST else "undecided",
        jd(
            whole=allm["mean"],
            whole_t=allm["t"],
            without_2000_02=rest["mean"],
            without_t=rest["t"],
            **{f"mean_{k}": v["mean"] for k, v in by.items()},
        ),
        "percent a year",
    )


def book_months(ctx) -> pd.DataFrame:
    """Same months: the base book, SPY, QUAL and SPY at QUAL's beta (beta of the whole window), in percent."""
    b, _ = after_market(ctx.mon["QUAL"], ctx.mon["SPY"])
    d = pd.DataFrame(
        {
            "book": ctx.book,
            "SPY": ctx.mon["SPY"],
            "QUAL": ctx.mon["QUAL"],
            "IEF": ctx.mon["IEF"],
            "SPY_beta": b * ctx.mon["SPY"],
        }
    )
    return 100 * d.loc["2014-01":].dropna()


@eda_check(
    link="returns",
    implication="It changes what the base book fears: QUAL loses less than SPY of the same beta in the book's worst months",
    refuted_if="QUAL loses as much or more in at least half of them",
)
def softens_the_base_book(ctx):
    d = book_months(ctx)
    bad = d[worst_tenth(d["book"])]
    both = d[(d["SPY"] < 0) & (d["IEF"] < 0)]
    less, less2 = (bad["QUAL"] > bad["SPY_beta"]).mean(), (
        both["QUAL"] > both["SPY_beta"]
    ).mean()
    return Outcome(
        "holds" if less > 0.5 else "refuted",
        jd(
            worst_months=len(bad),
            share_QUAL_better=float(less),
            QUAL=float(bad["QUAL"].mean()),
            SPY_same_beta=float(bad["SPY_beta"].mean()),
            both_fell_months=len(both),
            both_fell_share_QUAL_better=float(less2),
            both_fell_QUAL=float(both["QUAL"].mean()),
            both_fell_SPY=float(both["SPY_beta"].mean()),
        ),
        "percent a month",
    )


@eda_check(
    link="returns",
    implication="QUAL earns more than SPY of the same beta (P7-1)",
    refuted_if="mean at or below zero",
    tier="predictive",
)
def qual_against_same_beta(ctx):
    f = HERE / "p7_looks.json"
    if not f.exists():
        return Outcome(
            "undecided", {}, "the declared look was not run (run_looks.py waits)"
        )
    r = json.loads(f.read_text())[0]
    return Outcome(
        # plan, section 5, rule 6: above zero with a t below 1 supports nothing
        "refuted" if r["difference"] <= 0 else "holds" if r["t"] >= 1 else "undecided",
        jd(mean=1200 * r["difference"], t=r["t"], months=r["n"]),
        "percent a year, 2014-08 to 2021-12, before costs; a t below 1 supports nothing (plan, section 5, rule 6)",
    )


@eda_check(
    link="failure:bear_rebound",
    implication="After a deep fall the weakest firms jump most, so the factor loses in a junk rally",
    refuted_if="mean of the factor in junk-rally months zero or above",
)
def junk_rally(ctx):
    f, m = ctx.ff["RMW"], ctx.ff["Mkt-RF"]
    on = junk_months(m)
    r = state_row(f, on)
    e = state_row(after_market(f, m)[1], on)
    p = state_row(f, ctx.regm["bear_rebound"] == 1)
    spring = float(100 * f.loc["2009-03":"2009-05"].sum())
    return Outcome(
        "holds" if r["mean"] < 0 else "refuted",
        jd(
            months=r["n"],
            mean=r["mean"],
            median=r["median"],
            after_beta_mean=e["mean"],
            spring_2009_sum=spring,
            proxy_months=p["n"],
            proxy_mean=p["mean"],
        ),
        "percent a month; months: " + ", ".join(map(str, on[on].index)),
    )


@eda_check(
    link="failure:mania (not measurable)",
    implication="Firms without profits lead for a year or more",
    refuted_if="factor above zero over both fixed stretches",
)
def mania(ctx):
    f = ctx.ff["RMW"]
    v = {k: float(100 * ((1 + f.loc[a:b]).prod() - 1)) for k, (a, b) in MANIA.items()}
    n = sum(x < 0 for x in v.values())
    return Outcome(
        "holds" if n == 2 else "refuted" if n == 0 else "undecided",
        jd(**v),
        "cumulated percent",
    )


@eda_check(
    link="failure:dear quality (not measurable)",
    implication="The holder pays for quality in advance",
    refuted_if="nothing refutes it here: no valuation in the lake",
)
def dear_quality(ctx):
    r = loading_table(ctx)
    return Outcome(
        "undecided",
        jd(QUAL_value_loading=r["coef"]["HML"], t=r["t"]["HML"]),
        "no valuation of the fund or of the factor's two sides in the lake",
    )


@eda_check(
    link="failure:rates_rising",
    implication="Dear, large, profitable firms are marked down when long rates jump",
    refuted_if="QUAL above SPY of its beta in the same months",
)
def rates_up(ctx):
    on = ctx.regm["rates_rising"] == 1
    d = book_months(ctx)
    q = state_row((d["QUAL"] - d["SPY_beta"]) / 100, on)
    f = state_row(ctx.ff["RMW"], on)
    return Outcome(
        "holds" if q["mean"] < 0 else "refuted",
        jd(
            months=q["n"],
            QUAL_less_SPY=q["mean"],
            median=q["median"],
            factor_months=f["n"],
            factor=f["mean"],
        ),
        "percent a month",
    )


@eda_check(
    link="failure:post_2021",
    implication="Known and bought, the gap closes: the factor pays less after 2013",
    refuted_if="larger after 2013-07 than before",
)
def after_publication(ctx):
    f, m = ctx.ff["RMW"], ctx.ff["Mkt-RF"]

    def part(a, b):
        return mean_t(after_market(f.loc[a:b], m.loc[a:b])[1])

    old, new, late = (
        part("1993-01", "2013-06"),
        part("2013-07", "2025-07"),
        part("2021-01", "2025-07"),
    )
    return Outcome(
        "holds" if new["mean"] < old["mean"] else "refuted",
        jd(
            before=old["mean"],
            before_t=old["t"],
            after=new["mean"],
            after_t=new["t"],
            from_2021=late["mean"],
            from_2021_t=late["t"],
        ),
        "percent a year",
    )
