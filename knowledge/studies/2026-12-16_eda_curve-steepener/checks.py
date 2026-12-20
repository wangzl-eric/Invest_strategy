"""IDEA-097 EDA: the card's own analyses (design §3a), one @eda_check per row of eda_plan.md §2.

Plan committed before any data (4fc9307d, 2026-12-16 11:46:39 SGT, G147). Run under G148. Nothing after 2021-12-31 is
read for any purpose (DX136). The three P7 looks and the panels are in ``run_rest.py``; it imports the context built here.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import load_etf_panel, load_fred, load_regimes
from knowledge.shared.eda.stats import ols_hac

HERE = Path(__file__).resolve().parent
TRAIN_END = "2021-12-31"
START = "1976-01-01"
REGIMES = [
    "hiking_cycle",
    "curve_inverted",
    "high_inflation",
    "zero_rates",
    "equity_drawdown",
]
# §0 of the plan: first cuts after a hiking cycle, and the last hikes before them
FIRST_CUTS = [
    "1984-09",
    "1989-06",
    "1995-07",
    "1998-09",
    "2001-01",
    "2007-09",
    "2019-07",
]
LAST_HIKES = [
    "1984-08",
    "1989-05",
    "1995-02",
    "1997-03",
    "2000-05",
    "2006-06",
    "2018-12",
]
VOL_TARGET = 0.10
TD = 252


def par_duration(n, y):
    """Modified duration of a par bond, maturity n years, yield y (decimal), semi-annual coupons."""
    y = np.asarray(y, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        d = (1.0 - (1.0 + y / 2.0) ** (-2.0 * n)) / y
    return np.where(np.abs(y) < 1e-6, float(n), d)


def _f(x, k=4):
    return None if x is None or not np.isfinite(x) else round(float(x), k)


def scale_ex_ante(r: pd.Series) -> pd.Series:
    """0.10 / trailing 63-session vol, set at each month-end and held through the next month."""
    vol = r.rolling(63, min_periods=63).std() * np.sqrt(TD)
    me = r.groupby(r.index.to_period("M")).tail(1).index
    k = (VOL_TARGET / vol.loc[me]).replace([np.inf, -np.inf], np.nan)
    return (
        k.reindex(r.index).shift(1).ffill()
    )  # set at month-end m, used from the next session


def build_context(clock=TRAIN_END):
    days = load_fred(["DGS10"], start=START, clock=clock)["DGS10"].dropna().index
    fred = load_fred(
        ["DGS2", "DGS5", "DGS10", "DTB3", "DFF"], on=days, start=START, clock=clock
    )
    fred = fred.loc[fred["DGS2"].first_valid_index() :]
    y = fred / 100.0
    days = y.index
    d2, d10 = par_duration(2, y["DGS2"]), par_duration(10, y["DGS10"])
    D = pd.DataFrame({"D2": d2, "D10": d10}, index=days)
    lag = y.shift(1)
    Dl = D.shift(1)
    r2 = (lag["DGS2"] - lag["DTB3"]) / TD - Dl["D2"] * y["DGS2"].diff()
    r10 = (lag["DGS10"] - lag["DTB3"]) / TD - Dl["D10"] * y["DGS10"].diff()
    rst = (r2 / Dl["D2"] - r10 / Dl["D10"]).dropna()
    carry = (
        (lag["DGS2"] - lag["DTB3"]) / (TD * Dl["D2"])
        - (lag["DGS10"] - lag["DTB3"]) / (TD * Dl["D10"])
    ).reindex(rst.index)
    k = scale_ex_ante(rst)
    st = (k * rst).dropna()  # unsigned steepener at 10% vol, ex ante
    slope = fred["DGS10"] - fred["DGS2"]
    reg = (
        load_regimes(REGIMES, start=START, clock=clock)
        .reindex(days)
        .ffill()
        .fillna(0.0)
    )
    etf = load_etf_panel(["SHY", "IEF", "SPY"], start="1993-01-01", clock=clock)
    cash_d = (fred["DTB3"] / 100.0 / TD).shift(1)
    return SimpleNamespace(
        fred=fred,
        y=y,
        D=D,
        rst=rst,
        carry=carry,
        k=k,
        st=st,
        slope=slope,
        reg=reg,
        etf=etf,
        cash_d=cash_d,
        clock=clock,
    )


def month_ends(idx: pd.DatetimeIndex) -> pd.DatetimeIndex:
    s = pd.Series(idx, index=idx)
    return pd.DatetimeIndex(s.groupby(idx.to_period("M")).tail(1).values)


def signal(ctx) -> pd.Series:
    """S_m = sign(s_m - s_{m-126 sessions}) at month-ends."""
    s = ctx.slope.dropna()
    ch = s - s.shift(126)
    me = month_ends(s.index)
    return np.sign(ch.loc[me]).dropna()


def _at_month(series: pd.Series, ym: str, before: bool = True) -> float:
    """Value on the last session of the month before ``ym`` (before=True) or of ``ym``."""
    p = pd.Period(ym, "M") - (1 if before else 0)
    s = series.dropna()
    s = s[s.index.to_period("M") == p]
    return float(s.iloc[-1]) if len(s) else np.nan


def _shift_months(ym: str, n: int) -> str:
    return str(pd.Period(ym, "M") + n)


@eda_check(
    link="who",
    implication="the 2-year moves with the policy rate, the 10-year much less",
    refuted_if="the 10y's beta >= the 2y's",
)
def front_end_follows_policy(ctx):
    f = ctx.fred
    me = month_ends(f.index)
    m = f.loc[me, ["DGS2", "DGS10", "DFF"]].iloc[::6].diff().dropna()
    X = np.column_stack([np.ones(len(m)), m["DFF"]])
    out = {}
    for c in ("DGS2", "DGS10"):
        fit = ols_hac(m[c].to_numpy(), X, lags=2)
        out[f"beta_{c}"] = _f(fit["beta"][1], 3)
        out[f"se_{c}"] = _f(fit["se"][1], 3)
    out["n_6m_windows"] = len(m)
    b2, b10 = out["beta_DGS2"], out["beta_DGS10"]
    if b10 >= b2:
        return Outcome(
            "refuted", out, "10-year moves as much as the 2-year with policy"
        )
    ok = 0.6 <= b2 <= 1.1 and b10 < 0.5 * b2
    return Outcome(
        "holds" if ok else "undecided",
        out,
        "6-month non-overlapping changes, 1976-2021, NW SE",
    )


@eda_check(
    link="pressure",
    implication="at each first cut the 2-year priced less easing than came",
    refuted_if="larger in 3 or fewer of 7",
)
def easing_underpriced(ctx):
    f = ctx.fred
    rows, more = [], 0
    for ym in FIRST_CUTS:
        dff0, y20 = _at_month(f["DFF"], ym), _at_month(f["DGS2"], ym)
        dff12 = _at_month(f["DFF"], _shift_months(ym, 12))
        realised, priced = dff12 - dff0, y20 - dff0
        more += int(realised < priced)
        rows.append(
            {
                "first_cut": ym,
                "dff_before": _f(dff0, 2),
                "priced_12m": _f(priced, 2),
                "realised_12m": _f(realised, 2),
            }
        )
    out = {"episodes": rows, "more_easing_than_priced": more, "of": len(rows)}
    st = "holds" if more >= 5 else ("refuted" if more <= 3 else "undecided")
    return Outcome(
        st,
        out,
        "state read on the last session before the cut month; priced = DGS2 - DFF (straight-line path)",
    )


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


@eda_check(
    link="trace",
    implication="slope changes trend over months (VR6 > 1)",
    refuted_if="VR6 <= 1",
)
def slope_trend_persistence(ctx):
    s = ctx.slope.dropna()
    ms = s.loc[month_ends(s.index)]
    vr, z, T = _vr(ms.diff(), 6)
    out = {"VR6": _f(vr, 3), "z_robust": _f(z, 2), "months": T}
    return Outcome(
        "holds" if vr > 1 else "refuted", out, "monthly slope changes 1976-2021"
    )


@eda_check(
    link="trace",
    implication="the curve steepens in the 12 months after the first cut",
    refuted_if="positive in 3 or fewer of 7",
)
def steepening_in_easing(ctx):
    s = ctx.slope
    rows, pos = [], 0
    for ym in FIRST_CUTS:
        a, b = _at_month(s, ym), _at_month(s, _shift_months(ym, 12))
        pos += int(b - a > 0)
        rows.append(
            {
                "first_cut": ym,
                "slope_before": _f(a, 2),
                "slope_12m_later": _f(b, 2),
                "change": _f(b - a, 2),
            }
        )
    out = {"episodes": rows, "steepened": pos, "of": len(rows)}
    st = "holds" if pos >= 5 else ("refuted" if pos <= 3 else "undecided")
    return Outcome(
        st, out, "from the last session before the cut month to 12 months later"
    )


@eda_check(
    link="failure:curve_inverted",
    implication="the steepener pays carry while inverted",
    refuted_if="carry not negative when inverted",
)
def carry_when_inverted(ctx):
    c = (ctx.carry * ctx.k * TD).dropna()
    inv = ctx.reg["curve_inverted"].reindex(c.index).fillna(0) > 0
    a, b = c[inv].mean(), c[~inv].mean()
    out = {
        "carry_inverted": _f(a, 4),
        "carry_other": _f(b, 4),
        "days_inverted": int(inv.sum()),
        "unit": "a year, at 10% vol",
    }
    if not a < 0:
        return Outcome(
            "refuted",
            out,
            "carry not negative when inverted: the failure condition is not active",
        )
    return Outcome("holds" if b > 0 else "undecided", out, "")


@eda_check(
    link="failure:hiking_cycle",
    implication="the slope flattens in hiking cycles",
    refuted_if="slope not falling in hiking months",
)
def hiking_flattens(ctx):
    s = ctx.slope.dropna()
    me = month_ends(s.index)
    ch = (s - s.shift(126)).loc[me]
    hk = ctx.reg["hiking_cycle"].reindex(me).fillna(0) > 0
    sig = np.sign(ch)
    after = []
    for ym in LAST_HIKES:
        p0 = pd.Period(ym, "M")
        w = sig[(sig.index.to_period("M") > p0) & (sig.index.to_period("M") <= p0 + 6)]
        after.append(
            {"last_hike": ym, "share_flattener_next_6m": _f((w < 0).mean(), 2)}
        )
    out = {
        "mean_6m_change_hiking": _f(ch[hk].mean(), 3),
        "mean_6m_change_other": _f(ch[~hk].mean(), 3),
        "hiking_months": int(hk.sum()),
        "after_last_hike": after,
        "mean_share_flattener": _f(
            np.nanmean([a["share_flattener_next_6m"] for a in after]), 2
        ),
    }
    return Outcome("holds" if ch[hk].mean() < 0 else "refuted", out, "")


@eda_check(
    link="failure:policy_reversal",
    implication="the slope trend breaks at policy turns",
    refuted_if="none (a count)",
)
def policy_turns(ctx):
    f = ctx.fred
    me = month_ends(f.index)
    dch = (f["DFF"] - f["DFF"].shift(126)).loc[me]
    state = pd.Series(np.where(dch > 0.25, 1, np.where(dch < -0.25, -1, 0)), index=me)
    nz = state[state != 0]
    turns = nz[nz != nz.shift(1)].iloc[1:]
    sig = signal(ctx)
    lags = []
    for t, v in turns.items():
        want = 1 if v < 0 else -1  # easing turn -> steepening expected
        w = sig[(sig.index > t)].iloc[:3]
        hit = np.flatnonzero((w == want).to_numpy())
        already = bool(sig.get(t, 0) == want)
        lags.append(0 if already else (int(hit[0]) + 1 if len(hit) else None))
    within3 = np.mean([lg is not None for lg in lags]) if lags else np.nan
    out = {
        "turns": len(turns),
        "turn_dates": [str(t.date()) for t in turns.index],
        "signal_agrees_within_3m_share": _f(within3, 2),
        "lag_months": lags,
    }
    return Outcome("holds", out, "a count; nothing to refute")


@eda_check(
    link="failure:high_inflation",
    implication="bear steepening when inflation is high",
    refuted_if="corr not higher in high inflation",
)
def bear_steepening(ctx):
    f = ctx.fred
    me = month_ends(f.index)
    m = f.loc[me]
    ds, dy = (m["DGS10"] - m["DGS2"]).diff(), m["DGS10"].diff()
    hi = ctx.reg["high_inflation"].reindex(me).fillna(0) > 0
    ch, co = ds[hi].corr(dy[hi]), ds[~hi].corr(dy[~hi])
    out = {
        "corr_high_inflation": _f(ch, 3),
        "corr_other": _f(co, 3),
        "months_high": int(hi.sum()),
    }
    if not ch > co:
        return Outcome("refuted", out, "")
    return Outcome("holds" if (ch > 0 and co < 0) else "undecided", out, "")


@eda_check(
    link="failure:zero_rates",
    implication="at the zero bound the slope moves with the 10-year only",
    refuted_if="2y share not lower at ZLB",
)
def zlb_pins_front(ctx):
    f = ctx.fred
    me = month_ends(f.index)
    m = f.loc[me]
    ds, dy2 = (m["DGS10"] - m["DGS2"]).diff(), -m["DGS2"].diff()
    z = ctx.reg["zero_rates"].reindex(me).fillna(0) > 0
    r2z, r2o = ds[z].corr(dy2[z]) ** 2, ds[~z].corr(dy2[~z]) ** 2
    out = {
        "R2_zero_rates": _f(r2z, 3),
        "R2_other": _f(r2o, 3),
        "months_zlb": int(z.sum()),
    }
    if not r2z < r2o:
        return Outcome("refuted", out, "")
    return Outcome("holds" if (r2z < 0.1 and r2o > 0.3) else "undecided", out, "")


def futures_steepener(ctx) -> pd.Series:
    """ZT / ZN held-contract returns, DV01-weighted (ZT at 2y on DGS2, ZN at 7y on DGS5-DGS10 interpolated)."""
    from alpha_research.quant_data.futures.returns import futures_returns

    zt = futures_returns("ZT", "2010-06-01", ctx.clock)["ret"]
    zn = futures_returns("ZN", "2010-06-01", ctx.clock)["ret"]
    y = ctx.y.copy()
    y.index = y.index - pd.Timedelta(
        days=1
    )  # PIT availability -> reference date (lag 1 calendar day)
    y = y.reindex(zt.index.union(zn.index)).ffill()
    y7 = y["DGS5"] + (y["DGS10"] - y["DGS5"]) * 0.4
    dzt = pd.Series(par_duration(2, y["DGS2"]), index=y.index).shift(1)
    dzn = pd.Series(par_duration(7, y7), index=y.index).shift(1)
    return (zt / dzt - zn / dzn).dropna()


def fred_reference(ctx) -> pd.Series:
    r = ctx.rst.copy()
    r.index = r.index - pd.Timedelta(days=1)
    return r


@eda_check(
    link="trace",
    implication="the FRED-built steepener tracks the futures steepener",
    refuted_if="daily corr below 0.80",
)
def fred_vs_futures(ctx):
    fut = futures_steepener(ctx)
    fr = fred_reference(ctx)
    j = pd.concat([fut.rename("fut"), fr.rename("fred")], axis=1).dropna()
    c = j["fut"].corr(j["fred"])
    jm = j.resample("ME").sum()
    cm = jm["fut"].corr(jm["fred"])
    # ETF check: SHY at 2y, IEF at 8.5y (weights set at the run; the plan names the pair only)
    e = ctx.etf["ret"][["SHY", "IEF"]].dropna()
    y = ctx.y.copy()
    y.index = y.index - pd.Timedelta(days=1)
    y = y.reindex(e.index).ffill()
    y85 = y["DGS5"] + (y["DGS10"] - y["DGS5"]) * 0.7
    cash = (y["DTB3"] / TD).shift(1)
    ds = pd.Series(par_duration(2, y["DGS2"]), index=e.index).shift(1)
    di = pd.Series(par_duration(8.5, y85), index=e.index).shift(1)
    etf_st = ((e["SHY"] - cash) / ds - (e["IEF"] - cash) / di).dropna()
    k = pd.concat([etf_st.rename("etf"), fr.rename("fred")], axis=1).dropna()
    out = {
        "corr_daily_futures": _f(c, 3),
        "corr_monthly_futures": _f(cm, 3),
        "days": len(j),
        "first": str(j.index[0].date()),
        "corr_daily_etf_shy_ief": _f(k["etf"].corr(k["fred"]), 3),
        "corr_monthly_etf_shy_ief": _f(k.resample("ME").sum().corr().iloc[0, 1], 3),
        "vol_ratio_futures_over_fred": _f(j["fut"].std() / j["fred"].std(), 3),
    }
    st = "holds" if c >= 0.90 else ("refuted" if c < 0.80 else "undecided")
    return Outcome(
        st, out, "FRED re-dated to the reference day (PIT lag 1 calendar day)"
    )


@eda_check(
    link="returns",
    implication="the scaled steepener carries little level or equity risk",
    refuted_if="a beta beyond +-0.5",
)
def level_neutral(ctx):
    st = ctx.st
    e = ctx.etf["ret"][["IEF", "SPY"]]
    cash = ctx.cash_d.reindex(e.index).fillna(0.0)
    ex = e.sub(cash, axis=0)
    j = pd.concat([st.rename("st"), ex], axis=1).dropna()
    j = j.loc["2002-07-31":]
    m = (1 + j).resample("ME").prod() - 1
    out = {}
    for c in ("IEF", "SPY"):
        fit = ols_hac(
            m["st"].to_numpy(), np.column_stack([np.ones(len(m)), m[c]]), lags=3
        )
        out[f"beta_{c}"] = _f(fit["beta"][1], 3)
        out[f"se_{c}"] = _f(fit["se"][1], 3)
    out["months"] = len(m)
    bi, bs = abs(out["beta_IEF"]), abs(out["beta_SPY"])
    if bi > 0.5 or bs > 0.5:
        return Outcome("refuted", out, "")
    return Outcome(
        "holds" if (bi <= 0.3 and bs <= 0.3) else "undecided",
        out,
        "monthly, 2002-07 to 2021, NW SE",
    )
