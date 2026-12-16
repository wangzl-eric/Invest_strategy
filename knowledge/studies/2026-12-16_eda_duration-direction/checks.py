"""IDEA-101 EDA (G150 plan, G156 run): the card's own analyses, one @eda_check per row of eda_plan.md §2.

Train only: nothing after 2021-12-31 is read for any purpose (DX136). The scores are built exactly as §0 of the plan.
``run_rest.py`` runs the three P7 looks, the panels and §8's book test; it imports the context built here.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import load_cash, load_etf_panel, load_fred, load_regimes
from knowledge.shared.eda.stats import ols_hac

TRAIN_END = "2021-12-31"
START = "2005-01-01"
WINDOW = ("2008-01-01", TRAIN_END)
TD = 252
VOL_TARGET = 0.10
REGIMES = [
    "rates_rising",
    "hiking_cycle",
    "zero_rates",
    "high_inflation",
    "equity_drawdown",
    "stock_bond_corr_positive",
]
PERIODS = {
    "R-1": ("2009-01", "2009-12"),
    "R-2": ("2013-05", "2013-12"),
    "R-3": ("2016-07", "2016-12"),
    "R-4": ("2017-09", "2018-10"),
}


def _f(x, k=4):
    return None if x is None or not np.isfinite(x) else round(float(x), k)


def month_ends(idx: pd.DatetimeIndex) -> pd.DatetimeIndex:
    s = pd.Series(idx, index=idx)
    return pd.DatetimeIndex(s.groupby(idx.to_period("M")).tail(1).values)


def scale_ex_ante(r: pd.Series) -> pd.Series:
    """0.10 / trailing 63-session vol, set at each month-end and held through the next month."""
    vol = r.rolling(63, min_periods=63).std() * np.sqrt(TD)
    me = month_ends(r.dropna().index)
    k = (VOL_TARGET / vol.loc[me]).replace([np.inf, -np.inf], np.nan)
    return (
        k.reindex(r.index).shift(1).ffill()
    )  # set at month-end m, used from the next session


def trend_score(mret: pd.Series, long_months: int = 12) -> pd.Series:
    """S_tr = 1/2 sign(R over the last `long_months` months) + 1/2 sign(R_m), at month-ends."""
    cum = np.log1p(mret).rolling(long_months).sum()
    return (0.5 * np.sign(cum) + 0.5 * np.sign(mret)).dropna()


def scores(ctx, long_months: int = 12) -> pd.DataFrame:
    me = ctx.me
    tr = trend_score(ctx.mret, long_months)
    g = (ctx.fred["DGS2"] - ctx.fred["DFF"]).loc[me]
    pp = pd.Series(np.where(g > 0.50, -1.0, np.where(g < -0.25, 1.0, 0.0)), index=me)[
        g.notna()
    ]
    cpi = ctx.fred["CPIAUCSL"].loc[me]
    pi = (cpi / cpi.shift(12) - 1) * 100
    inf = pd.Series(np.where((pi > 4.0) & (pi > pi.shift(6)), -1.0, 0.0), index=me)[
        pi.notna()
    ]
    out = pd.DataFrame({"tr": tr, "pp": pp, "inf": inf, "g": g, "pi": pi}).dropna(
        subset=["tr", "pp", "inf"]
    )
    out["D"] = (out["tr"] + out["pp"] + out["inf"]) / 3
    return out


def build_context(clock=TRAIN_END):
    etf = load_etf_panel(["IEF", "TLT", "SHY", "TIP", "SPY"], start=START, clock=clock)
    ret = etf["ret"].loc[:TRAIN_END]
    days = ret["IEF"].dropna().index
    cash = load_cash(days, clock=clock)
    fred = load_fred(
        ["DGS10", "DGS2", "DTB3", "DFF", "CPIAUCSL"], on=days, start=START, clock=clock
    )
    x = ret.reindex(days).sub(cash, axis=0)
    ief = x["IEF"]
    k = scale_ex_ante(ief)
    me = month_ends(days)
    mret = (1 + ief).groupby(ief.index.to_period("M")).prod() - 1
    mret.index = me[: len(mret)]
    reg = (
        load_regimes(REGIMES, start=START, clock=clock)
        .reindex(days)
        .ffill()
        .fillna(0.0)
    )
    ctx = SimpleNamespace(
        ret=ret,
        days=days,
        cash=cash,
        fred=fred,
        x=x,
        ief=ief,
        k=k,
        st=(k * ief).dropna(),
        me=me,
        mret=mret,
        reg=reg,
        clock=clock,
    )
    ctx.sc = scores(ctx)
    return ctx


def zn_returns(ctx) -> pd.Series:
    from alpha_research.quant_data.futures.returns import futures_returns

    return futures_returns("ZN", "2010-06-01", ctx.clock)["ret"].loc[:TRAIN_END]


def synthetic_inverse(
    long_ret: pd.Series, cash: pd.Series, fee: float = 0.0095
) -> pd.Series:
    """Plan §0: r_inv = -r_long + 2 * bill/252 - fee/252 (cash already per session)."""
    return -long_ret + 2 * cash.reindex(long_ret.index) - fee / TD


def stream(ctx, s: pd.Series) -> pd.Series:
    """Daily stream of a month-end score held over the next month on the scaled bond."""
    pos = s.reindex(ctx.st.index).shift(1).ffill()
    return (pos * ctx.st).dropna()


def _vr(x: pd.Series, q: int):
    """Lo-MacKinlay variance ratio and heteroskedasticity-robust z."""
    x = x.dropna().to_numpy()
    T = len(x)
    mu = x.mean()
    e = x - mu
    var1 = (e**2).sum() / (T - 1)
    sq = pd.Series(x).rolling(q).sum().dropna().to_numpy() - q * mu
    m = q * (T - q + 1) * (1 - q / T)
    varq = (sq**2).sum() / m
    vr = varq / var1
    theta = 0.0
    den = ((e**2).sum()) ** 2
    for j in range(1, q):
        dj = T * (e[j:] ** 2 * e[:-j] ** 2).sum() / den
        theta += (2 * (q - j) / q) ** 2 * dj
    z = (vr - 1) / np.sqrt(theta / T) if theta > 0 else np.nan
    return vr, z, T


def _win(s, a=WINDOW[0], b=WINDOW[1]):
    return s.loc[a:b]


@eda_check(
    link="trace",
    implication="IEF, TLT and the futures move together, and the synthetic short mirrors its fund",
    refuted_if="IEF with ZN below 0.80",
)
def instruments_agree(ctx):
    zn = zn_returns(ctx)
    j = pd.concat({"ief": ctx.x["IEF"], "zn": zn}, axis=1).dropna()
    c_zn = float(j.corr().iloc[0, 1])
    c_tlt = float(_win(ctx.x[["IEF", "TLT"]]).dropna().corr().iloc[0, 1])
    inv = synthetic_inverse(ctx.ret["IEF"], ctx.cash)
    c_inv = float(
        pd.concat([inv, ctx.ret["IEF"]], axis=1)
        .dropna()
        .loc[WINDOW[0] :]
        .corr()
        .iloc[0, 1]
    )
    out = {
        "corr_ief_zn": _f(c_zn, 3),
        "days_zn": len(j),
        "corr_ief_tlt": _f(c_tlt, 3),
        "corr_synthetic_tbx_ief": _f(c_inv, 4),
    }
    if c_zn < 0.80:
        return Outcome("refuted", out, "daily, 2010-06 to 2021")
    return Outcome(
        "holds" if c_zn >= 0.90 else "undecided",
        out,
        "daily, 2010-06 to 2021; ZN held-contract returns",
    )


@eda_check(
    link="trace",
    implication="bond excess returns trend over months (VR12 > 1)",
    refuted_if="VR12 <= 1",
)
def return_autocorrelation(ctx):
    m = _win(ctx.mret)
    out = {}
    for q in (3, 6, 12):
        vr, z, T = _vr(m, q)
        out[f"vr{q}"], out[f"z{q}"] = _f(vr, 3), _f(z, 2)
    out["months"] = int(len(m))
    return Outcome(
        "holds" if out["vr12"] > 1 else "refuted",
        out,
        "monthly IEF excess return, 2008-01 to 2021-12",
    )


@eda_check(
    link="pressure",
    implication="a wide 2-year over fed funds comes before hikes",
    refuted_if="DFF falls on average after g > 0.50",
)
def two_year_leads_hikes(ctx):
    sc = ctx.sc
    dff = ctx.fred["DFF"].loc[ctx.me]
    fwd = dff.shift(-12) - dff
    sel = _win(sc.index.to_series())
    wide = sc.loc[sel.index, "g"] > 0.50
    f = fwd.reindex(sel.index)[wide].dropna()
    pre = sc["g"].loc["2015-06":"2015-11"]
    out = {
        "months_wide": int(wide.sum()),
        "months_with_12m_ahead": int(len(f)),
        "mean_dff_change_12m": _f(f.mean(), 3),
        "share_dff_up": _f((f > 0).mean(), 3),
        "g_before_2015_12_hike": {str(k.date()): _f(v, 2) for k, v in pre.items()},
    }
    if len(f) and f.mean() < 0:
        return Outcome("refuted", out, "")
    ok = len(f) and f.mean() > 0 and (f > 0).mean() > 0.5 and (pre > 0.5).any()
    return Outcome(
        "holds" if ok else "undecided",
        out,
        "month-ends 2008-2021; 12-month-ahead DFF read to 2021-12",
    )


@eda_check(
    link="trace",
    implication="the 10-year keeps repricing after the 2-year has moved",
    refuted_if="correlation <= 0",
)
def ten_year_follows_two(ctx):
    q = month_ends(ctx.days)
    q = q[q.month % 3 == 0]
    g = (ctx.fred["DGS2"] - ctx.fred["DFF"]).loc[q]
    y10 = ctx.fred["DGS10"].loc[q]
    d = (
        pd.DataFrame({"dg": g.diff(), "next": y10.diff().shift(-1)})
        .loc[WINDOW[0] : WINDOW[1]]
        .dropna()
    )
    fit = ols_hac(
        d["next"].to_numpy(), np.column_stack([np.ones(len(d)), d["dg"]]), lags=2
    )
    c = float(d.corr().iloc[0, 1])
    out = {
        "corr": _f(c, 3),
        "beta": _f(fit["beta"][1], 3),
        "nw_t": _f(fit["beta"][1] / fit["se"][1], 2),
        "quarters": len(d),
    }
    return Outcome(
        "holds" if c > 0 else "refuted",
        out,
        "non-overlapping quarters, Newey-West SE (2 lags)",
    )


@eda_check(
    link="who",
    implication="in high and rising inflation, duration stops hedging stocks",
    refuted_if="the stock-bond correlation is not higher in those months",
)
def inflation_turns_correlation(ctx):
    c = ctx.x["IEF"].rolling(63).corr(ctx.x["SPY"]).loc[ctx.me]
    sc = ctx.sc.loc[WINDOW[0] : WINDOW[1]]
    on = sc["inf"] == -1
    a, b = c.reindex(sc.index)[on].mean(), c.reindex(sc.index)[~on].mean()
    out = {
        "months_on": int(on.sum()),
        "corr_on": _f(a, 3),
        "corr_off": _f(b, 3),
        "months_on_list": [str(d.date())[:7] for d in sc.index[on]],
    }
    if not on.any() or not (a > b):
        return Outcome(
            "refuted" if on.any() else "undecided",
            out,
            "63-session correlation at month-ends",
        )
    return Outcome(
        "holds" if (a > 0 and b < 0) else "undecided",
        out,
        "63-session correlation of IEF and SPY excess returns",
    )


@eda_check(
    link="returns",
    implication="always long loses in the four rising periods",
    refuted_if="— (context)",
)
def rising_periods_unsigned(ctx):
    st = ctx.st
    out, neg = {}, 0
    mask = pd.Series(False, index=st.index)
    for p, (a, b) in PERIODS.items():
        r = float((1 + st.loc[a:b]).prod() - 1)
        out[p] = _f(r, 4)
        neg += r < 0
        mask.loc[a:b] = True
    w = _win(st)
    rest = w[~mask.reindex(w.index)]
    out["outside_annual"] = _f((1 + rest).prod() ** (TD / len(rest)) - 1, 4)
    out["periods_negative"] = int(neg)
    return Outcome(
        "holds" if neg >= 3 and out["outside_annual"] > 0 else "undecided",
        out,
        "scaled IEF (10% vol), compounded",
    )


@eda_check(
    link="failure: range-bound years",
    implication="the trend loses in trendless years",
    refuted_if="— (a count)",
)
def whipsaw_years(ctx):
    tr = _win(ctx.sc["tr"])
    flips = (np.sign(tr) != np.sign(tr.shift())).groupby(tr.index.year).sum()
    absr = (
        _win(ctx.mret)
        .groupby(lambda d: d.year)
        .apply(lambda r: abs((1 + r).prod() - 1))
    )
    j = pd.concat({"flips": flips, "abs12": absr}, axis=1).dropna()
    c = float(j.corr().iloc[0, 1])
    out = {
        "corr_flips_abs_return": _f(c, 3),
        "by_year": {int(y): [int(r.flips), _f(r.abs12, 3)] for y, r in j.iterrows()},
    }
    return Outcome(
        "holds" if c < 0 else "undecided",
        out,
        "sign changes of S_tr a year vs |IEF's calendar-year excess return|",
    )


@eda_check(
    link="failure: policy reversal",
    implication="the trend score lags the turns",
    refuted_if="— (a count)",
)
def policy_turns(ctx):
    dff = ctx.fred["DFF"]
    ch = (dff - dff.shift(126)).loc[ctx.me]
    sgn = np.sign(ch.where(ch.abs() > 0.25, 0.0))
    nz = sgn[sgn != 0].loc["2007-01" : WINDOW[1]]
    turns = nz[nz != nz.shift(1)].iloc[1:]
    tr = ctx.sc["tr"]
    lags = {}
    for d, v in turns.items():
        want = -v  # a hike (v > 0) should turn the bond score short
        after = tr.loc[d:]
        hit = after[np.sign(after) == want]
        lags[str(d.date())[:7]] = (
            int(len(after.loc[: hit.index[0]]) - 1) if len(hit) else None
        )
    return Outcome(
        "holds",
        {"turns": len(turns), "months_until_trend_turns": lags},
        "turn = sign of the 126-session DFF change, |change| > 0.25",
    )


@eda_check(
    link="failure: zero_rates",
    implication="at the zero bound the policy score is mostly 0",
    refuted_if="share below 0.5",
)
def zlb_silences_policy(ctx):
    z = ctx.reg["zero_rates"].reindex(ctx.sc.index)
    sc = ctx.sc[z == 1].loc[WINDOW[0] : WINDOW[1]]
    share = float((sc["pp"] == 0).mean()) if len(sc) else np.nan
    out = {"zero_rate_months": len(sc), "share_pp_zero": _f(share, 3)}
    st = "holds" if share > 0.8 else ("refuted" if share < 0.5 else "undecided")
    return Outcome(st, out, "zero_rates months 2008-2021")


@eda_check(
    link="failure: equity_drawdown",
    implication="a short side loses in equity crashes",
    refuted_if="— (a cost to state)",
)
def crash_cost_of_short(ctx):
    on = _win(ctx.reg["equity_drawdown"]) == 1
    r = _win(ctx.x["IEF"])
    out = {
        "days": int(on.sum()),
        "ief_mean_bp_on": _f(r[on].mean() * 1e4, 2),
        "ief_mean_bp_off": _f(r[~on].mean() * 1e4, 2),
    }
    for c in ("tr", "pp", "inf", "D"):
        pos = ctx.sc[c].reindex(r.index).shift(1).ffill()
        out[f"share_short_{c}"] = _f((pos[on] < 0).mean(), 3)
    return Outcome(
        "holds",
        out,
        "IEF excess return on equity_drawdown days, 2008-2021; score held from the last month-end",
    )


@eda_check(
    link="failure: hiking_cycle",
    implication="in a hiking cycle the 10-year may not follow",
    refuted_if="— (context)",
)
def conundrum(ctx):
    h = _win(ctx.reg["hiking_cycle"])
    runs = (h != h.shift()).cumsum()[h == 1]
    out = {}
    for _, d in runs.groupby(runs):
        a, b = d.index[0], d.index[-1]
        dy = float(ctx.fred["DGS10"].loc[b] - ctx.fred["DGS10"].loc[a])
        df = float(ctx.fred["DFF"].loc[b] - ctx.fred["DFF"].loc[a])
        out[f"{a.date()}..{b.date()}"] = {
            "d10y": _f(dy, 2),
            "dff": _f(df, 2),
            "ratio": _f(dy / df, 2) if df else None,
        }
    # post hoc (G156): hiking_cycle (126-session DFF rise > 0.75) never fires in 2015-2018 at 25 bp a quarter, so the
    # plan's 2016-2018 reading is shown on the first-to-last-hike span instead
    a, b = pd.Timestamp("2015-12-16"), pd.Timestamp("2018-12-19")
    dy = float(ctx.fred["DGS10"].asof(b) - ctx.fred["DGS10"].asof(a))
    df = float(
        ctx.fred["DFF"].asof(b + pd.Timedelta(days=7))
        - ctx.fred["DFF"].asof(a - pd.Timedelta(days=1))
    )
    out["hikes_2015-12-16..2018-12-19 (post hoc)"] = {
        "d10y": _f(dy, 2),
        "dff": _f(df, 2),
        "ratio": _f(dy / df, 2),
    }
    return Outcome(
        "holds" if dy / df < 0.5 else "undecided",
        out,
        "first to last hike of 2015-2018 (post hoc span)",
    )
