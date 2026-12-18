"""IDEA-100 EDA (G162): the card's own analyses (design §3a), one @eda_check per row of eda_plan.md §2.

Plan committed before any data (220d90fa, 2026-12-16, G149). Run under G162 on 2026-12-19. Nothing after 2021-12-31 is
read for any purpose (DX136). The book swap (arms A and B) is run by ``swap.py`` and read here from ``results/``; the
three P7 looks and the panels are in ``run_rest.py``.

Spread series (plan §0 coverage rule): the ICE BofA OAS series are not in the lake, and FRED itself now serves them only
from 2023-12-18 (checked 2026-12-19), so both looks use Moody's BAA10Y (FRED, from 1986) as the plan fixes.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import load_cash, load_etf_panel, load_fred, load_regimes
from knowledge.shared.eda.stats import ols_hac

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
STUDIES = HERE.parent
TRAIN_END = "2021-12-31"
TD = 252
VOL = 0.10
FUNDS = ["LQD", "HYG"]
UNIVERSE = ["LQD", "HYG", "IEF", "SPY"]
WINDOWS = {
    "2008 金融危机": ("2008-09-01", "2009-03-09"),
    "2011 降级与欧债": ("2011-07-22", "2011-10-03"),
    "2015-16 人民币与油价": ("2015-08-17", "2016-02-11"),
    "2018 Q4": ("2018-10-01", "2018-12-24"),
    "2020 新冠": ("2020-02-19", "2020-03-23"),
}
REGIMES = ["equity_drawdown", "high_vol", "rates_rising"]


def _f(x, k=4):
    return None if x is None or not np.isfinite(x) else round(float(x), k)


def month_ends(idx: pd.DatetimeIndex) -> pd.DatetimeIndex:
    s = pd.Series(idx, index=idx)
    return pd.DatetimeIndex(s.groupby(idx.to_period("M")).last().to_numpy())


def build_hc(
    ret: pd.DataFrame,
    rf: pd.Series,
    hedge: pd.Series | None = None,
    win: int = TD,
    volwin: int = 63,
) -> SimpleNamespace:
    """Module HC exactly as plan §0 fixes it.

    ``ret``: daily total returns with LQD, HYG and IEF; ``rf``: cash per session; ``hedge``: an excess-return series to
    hedge with in place of IEF (the ZN check). Returns the daily hedged legs u_f, the hedge ratios h_{f,m}, the module's
    month-end holdings (fund legs and the hedge) and its daily return (holdings at m times excess returns in m+1).
    """
    x = ret[FUNDS].sub(rf, axis=0)
    hx = (ret["IEF"] - rf) if hedge is None else hedge
    x = x.reindex(hx.index)
    me = month_ends(hx.dropna().index)
    me = me[me <= pd.Timestamp(TRAIN_END)]
    h, legs, scale = {}, {}, {}
    for m in me:
        row = {}
        for f in FUNDS:
            w = pd.concat([x[f], hx], axis=1).loc[:m].dropna().iloc[-win:]
            if len(w) < win:
                continue
            row[f] = float(
                np.cov(w.iloc[:, 0], w.iloc[:, 1])[0, 1] / w.iloc[:, 1].var()
            )
        if not row:
            continue
        h[m] = row
        past = pd.concat([x[list(row)], hx.rename("H")], axis=1).loc[:m].iloc[-volwin:]
        u = pd.DataFrame({f: past[f] - row[f] * past["H"] for f in row})
        inv = 1.0 / u.std()
        a = inv / inv.sum()
        sig = float((u @ a).std() * np.sqrt(TD))
        c = VOL / sig
        legs[m] = {f: c * a[f] for f in row}
        scale[m] = c
    H = pd.DataFrame(h).T
    L = pd.DataFrame(legs).T.reindex(columns=FUNDS).fillna(0.0)
    hold = L.copy()
    hold["IEF"] = -(L * H.reindex(columns=FUNDS).fillna(0.0)).sum(axis=1)
    # daily: holdings set at month-end m earn from the next session to the next month-end
    held = hold.reindex(hx.index).ffill().shift(1)
    xx = x.copy()
    xx["IEF"] = hx
    daily = (
        (held * xx[held.columns])
        .sum(axis=1, min_count=1)
        .where(held.notna().any(axis=1))
    )
    daily = daily.loc[:TRAIN_END].dropna()
    hh = H.reindex(hx.index).ffill().shift(1)
    u = pd.DataFrame({f: x[f] - hh[f] * hx for f in FUNDS}).loc[:TRAIN_END]
    legs_ret = {f: (held[f] * x[f]).loc[daily.index] for f in FUNDS}
    legs_ret["IEF short"] = (held["IEF"] * hx).loc[daily.index]
    return SimpleNamespace(
        h=H, legs=L, hold=hold, daily=daily, u=u, legs_ret=pd.DataFrame(legs_ret)
    )


def monthly(r: pd.Series) -> pd.Series:
    m = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    m.index = m.index.to_timestamp("M")
    return m


def ann_sharpe(r: pd.Series) -> float:
    r = r.dropna()
    return float(r.mean() / r.std() * np.sqrt(TD))


def build_context(clock=TRAIN_END):
    panel = load_etf_panel(UNIVERSE, clock=clock)
    ret = panel["ret"].loc[:TRAIN_END]
    days = ret.index
    rf = load_cash(days, clock=clock)
    hc = build_hc(ret, rf)
    spy = (ret["SPY"] - rf).loc[:TRAIN_END]
    fred = load_fred(["BAA10Y"], start="1986-01-01", clock=clock)
    reg = (
        load_regimes(REGIMES, start="2002-01-01", clock=clock).reindex(days).fillna(0.0)
    )
    zn = None
    try:
        from alpha_research.quant_data.futures.returns import futures_returns

        z = futures_returns("ZN", start="2010-01-01", end=TRAIN_END)["ret"]
        zx = (z - rf.reindex(z.index).fillna(0.0)).reindex(days)
        zn = build_hc(ret, rf, hedge=zx.dropna())
    except Exception as exc:  # recorded in eda.md if it happens
        zn = SimpleNamespace(error=repr(exc))
    sw = None
    if (RES / "swap_daily.csv.gz").exists():
        sw = pd.read_csv(RES / "swap_daily.csv.gz", index_col=0, parse_dates=True)
    g143 = pd.read_csv(
        STUDIES / "2026-12-16_module-profiles" / "results" / "streams.csv.gz",
        index_col=0,
        parse_dates=True,
    )
    return SimpleNamespace(
        ret=ret,
        rf=rf,
        hc=hc,
        spy=spy,
        fred=fred,
        reg=reg,
        zn=zn,
        swap=sw,
        g143=g143.loc[:TRAIN_END],
    )


# ------------------------------------------------------------------------------------------------ chain
@eda_check(
    link="who",
    implication="the hedged legs earn a premium",
    refuted_if="HC's mean <= 0",
)
def spread_premium_exists(ctx):
    out = {}
    for name, s in {
        "LQD hedged": ctx.hc.u["LQD"],
        "HYG hedged": ctx.hc.u["HYG"],
        "HC": ctx.hc.daily,
    }.items():
        m = monthly(s.dropna())
        t = _nw_t(m)
        out[name] = {
            "start": str(s.dropna().index[0].date()),
            "ann_mean": _f(s.dropna().mean() * TD),
            "ann_vol": _f(s.dropna().std() * np.sqrt(TD)),
            "sharpe": _f(ann_sharpe(s)),
            "nw_t_monthly": _f(t, 2),
            "months": int(len(m)),
        }
    hc = out["HC"]
    v = "holds" if hc["ann_mean"] > 0 else "refuted"
    return Outcome(
        v,
        out,
        f"HC {hc['start']}..2021: {hc['ann_mean']:+.2%}/yr, Sharpe {hc['sharpe']:.2f}, NW t {hc['nw_t_monthly']:.2f} ({hc['months']} months)",
    )


def _nw_t(m: pd.Series, lags: int = 3) -> float:
    e = (m - m.mean()).to_numpy()
    n = len(e)
    s = e @ e / n
    for k in range(1, lags + 1):
        s += 2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n
    return float(m.mean() / np.sqrt(s / n))


@eda_check(
    link="pressure",
    implication="the premium is paid for crash risk",
    refuted_if="not negative in SPY's worst 10% months",
)
def spread_widens_in_falls(ctx):
    hm = monthly(ctx.hc.daily)
    sm = monthly(ctx.spy).reindex(hm.index)
    cut = sm.quantile(0.10)
    worst = sm <= cut
    a, b = float(hm[worst].mean()), float(hm[~worst].mean())
    tb = float(np.polyfit(sm[worst], hm[worst], 1)[0])
    v = "holds" if a < 0 else "refuted"
    return Outcome(
        v,
        {
            "worst_months": int(worst.sum()),
            "months": int(len(hm)),
            "hc_mean_worst": _f(a),
            "hc_mean_rest": _f(b),
            "tail_beta_on_spy_worst": _f(tb, 3),
            "spy_cut": _f(cut),
        },
        f"HC in SPY's worst {int(worst.sum())} of {len(hm)} months: {a:+.2%}/month vs {b:+.2%} otherwise; tail beta {tb:.2f}",
    )


@eda_check(
    link="trace",
    implication="the hedge takes out the level of rates",
    refuted_if="HC's |beta| on IEF > 0.4",
)
def hedge_removes_level(ctx):
    ief = monthly((ctx.ret["IEF"] - ctx.rf).loc[:TRAIN_END])
    out = {}
    for name, s in {
        "LQD unhedged": ctx.ret["LQD"] - ctx.rf,
        "HYG unhedged": ctx.ret["HYG"] - ctx.rf,
        "HC": ctx.hc.daily,
    }.items():
        m = monthly(s.dropna().loc[:TRAIN_END])
        j = pd.concat([m.rename("y"), ief.rename("x")], axis=1).dropna()
        fit = ols_hac(
            j["y"].to_numpy(),
            np.column_stack([np.ones(len(j)), j["x"].to_numpy()]),
            lags=3,
        )
        out[name] = {
            "beta": _f(fit["beta"][1], 3),
            "se": _f(fit["se"][1], 3),
            "months": int(len(j)),
        }
    b = out["HC"]["beta"]
    v = "refuted" if abs(b) > 0.4 else ("holds" if abs(b) <= 0.2 else "undecided")
    return Outcome(
        v,
        out,
        f"monthly beta on IEF: LQD {out['LQD unhedged']['beta']:.2f}, HYG {out['HYG unhedged']['beta']:.2f}, HC {b:+.2f} (SE {out['HC']['se']:.2f})",
    )


@eda_check(
    link="failure:hedge_beta_moves",
    implication="HYG's rate beta moves in stress",
    refuted_if="none (a description)",
)
def hedge_ratio_path(ctx):
    H = ctx.hc.h
    out = {
        "range": {
            f: [_f(H[f].min(), 3), _f(H[f].max(), 3), _f(H[f].median(), 3)]
            for f in FUNDS
        },
        "windows": {},
    }
    for k, (a, b) in WINDOWS.items():
        pre = H.loc[:a].iloc[-1] if len(H.loc[:a]) else None
        post = H.loc[:b].iloc[-1]
        out["windows"][k] = {
            f: [_f(pre[f], 3) if pre is not None else None, _f(post[f], 3)]
            for f in FUNDS
        }
    hy = out["range"]["HYG"]
    return Outcome(
        "holds" if hy[0] < 0.3 else "undecided",
        out,
        f"h_LQD {out['range']['LQD'][0]:.2f}..{out['range']['LQD'][1]:.2f} (median {out['range']['LQD'][2]:.2f}); h_HYG {hy[0]:.2f}..{hy[1]:.2f} (median {hy[2]:.2f})",
    )


@eda_check(
    link="returns",
    implication="HC is not just the CREDIT module again",
    refuted_if=">= 0.9 with CREDIT",
)
def overlap_with_credit(ctx):
    g = ctx.g143
    others = {
        "CREDIT (M-062)": g["CREDIT"],
        "DURATION (M-061)": g["DURATION"],
        "EQ": g["EQ"],
        "SPY": ctx.spy,
        "STRESS (M-066)": g["STRESS"],
    }
    out = {}
    for k, s in others.items():
        j = pd.concat([ctx.hc.daily.rename("hc"), s.rename("o")], axis=1).dropna()
        mj = pd.concat([monthly(j["hc"]), monthly(j["o"])], axis=1)
        out[k] = {
            "daily": _f(j.corr().iloc[0, 1], 3),
            "monthly": _f(mj.corr().iloc[0, 1], 3),
            "days": int(len(j)),
        }
    c = out["CREDIT (M-062)"]["daily"]
    v = "refuted" if c >= 0.9 else "holds"
    return Outcome(
        v,
        out,
        f"HC vs CREDIT daily {c:.2f} (monthly {out['CREDIT (M-062)']['monthly']:.2f}); vs DURATION {out['DURATION (M-061)']['daily']:.2f}; vs SPY {out['SPY']['daily']:.2f}",
    )


def _by_state(s: pd.Series, state: pd.Series) -> dict:
    j = pd.concat([s.rename("r"), state.rename("s")], axis=1).dropna()
    on, off = j.loc[j["s"] > 0, "r"], j.loc[j["s"] == 0, "r"]
    return {
        "on_ann": _f(on.mean() * TD),
        "off_ann": _f(off.mean() * TD),
        "days_on": int(len(on)),
        "days": int(len(j)),
    }


@eda_check(
    link="failure:equity_drawdown",
    implication="both legs lose together in crashes",
    refuted_if="HC not lower in drawdowns",
)
def crash_both_legs(ctx):
    st = ctx.reg["equity_drawdown"]
    out = {"HC": _by_state(ctx.hc.daily, st)}
    for c in ctx.hc.legs_ret:
        out[c] = _by_state(ctx.hc.legs_ret[c], st)
    out["windows"] = {
        k: {
            "HC": _f((1 + ctx.hc.daily.loc[a:b]).prod() - 1),
            **{
                c: _f((1 + ctx.hc.legs_ret[c].loc[a:b]).prod() - 1)
                for c in ctx.hc.legs_ret
            },
        }
        for k, (a, b) in WINDOWS.items()
    }
    h = out["HC"]
    v = "holds" if h["on_ann"] < h["off_ann"] else "refuted"
    return Outcome(
        v,
        out,
        f"HC {h['on_ann']:+.1%}/yr on {h['days_on']} drawdown days vs {h['off_ann']:+.1%} otherwise; IEF short {out['IEF short']['on_ann']:+.1%} vs {out['IEF short']['off_ann']:+.1%}",
    )


@eda_check(
    link="failure:high_vol",
    implication="the fund price overshoots in a run",
    refuted_if="no rebound",
)
def etf_basis_stress(ctx):
    u = ctx.hc.u
    out = {
        f: {
            "fall_0309_0323": _f((1 + u[f].loc["2020-03-09":"2020-03-23"]).prod() - 1),
            "rebound_0324_0430": _f(
                (1 + u[f].loc["2020-03-24":"2020-04-30"]).prod() - 1
            ),
        }
        for f in FUNDS
    }
    out["HC_high_vol"] = _by_state(ctx.hc.daily, ctx.reg["high_vol"])
    ok = all(
        out[f]["fall_0309_0323"] < 0 and out[f]["rebound_0324_0430"] > 0 for f in FUNDS
    )
    return Outcome(
        "holds" if ok else "refuted",
        out,
        "; ".join(
            f"{f} hedged {out[f]['fall_0309_0323']:+.1%} then {out[f]['rebound_0324_0430']:+.1%}"
            for f in FUNDS
        ),
    )


@eda_check(
    link="failure:funding",
    implication="the futures hedge gives the same module",
    refuted_if="< 0.85",
)
def futures_vs_etf_hedge(ctx):
    if getattr(ctx.zn, "error", None):
        return Outcome(
            "undecided", {"error": ctx.zn.error}, "ZN returns could not be read"
        )
    j = (
        pd.concat([ctx.hc.daily.rename("ief"), ctx.zn.daily.rename("zn")], axis=1)
        .loc["2011-06-01":TRAIN_END]
        .dropna()
    )
    c = float(j.corr().iloc[0, 1])
    v = "holds" if c >= 0.95 else ("refuted" if c < 0.85 else "undecided")
    return Outcome(
        v,
        {
            "corr": _f(c, 3),
            "days": int(len(j)),
            "sharpe_ief": _f(ann_sharpe(j["ief"]), 3),
            "sharpe_zn": _f(ann_sharpe(j["zn"]), 3),
        },
        f"daily corr {c:.3f} over {len(j)} days (2011-06..2021); Sharpe IEF-hedged {ann_sharpe(j['ief']):.2f}, ZN-hedged {ann_sharpe(j['zn']):.2f}",
    )


@eda_check(
    link="failure:rates_rising",
    implication="a correct hedge leaves no level in",
    refuted_if="gap >= 4% a year",
)
def level_leaks_when_rising(ctx):
    o = _by_state(ctx.hc.daily, ctx.reg["rates_rising"])
    gap = o["on_ann"] - o["off_ann"]
    v = "holds" if abs(gap) < 0.02 else ("refuted" if abs(gap) >= 0.04 else "undecided")
    return Outcome(
        v,
        {**o, "gap": _f(gap)},
        f"HC {o['on_ann']:+.1%}/yr on {o['days_on']} rising-rate days vs {o['off_ann']:+.1%}; gap {gap:+.1%}",
    )


# ------------------------------------------------------------------------------------------------ book (from swap.py)
def _need_swap(ctx):
    return ctx.swap is None or "A" not in ctx.swap


def _dd(x: pd.Series) -> float:
    w = (1 + x.dropna()).cumprod()
    return float((w / w.cummax() - 1).min())


@eda_check(
    link="failure:book_crash_hedge",
    implication="removing duration removes the crash hedge",
    refuted_if="B no worse in 4 or more of 5",
)
def book_crash_windows(ctx):
    if _need_swap(ctx):
        return Outcome("undecided", {}, "swap.py not run")
    sw = ctx.swap
    out, worse = {}, 0
    for k, (a, b) in WINDOWS.items():
        cola, colb = ("A|early", "B|early") if a < "2010" else ("A", "B")
        ra, rb = sw[cola].loc[a:b], sw[colb].loc[a:b]
        o = {
            "A_ret": _f((1 + ra).prod() - 1),
            "B_ret": _f((1 + rb).prod() - 1),
            "A_dd": _f(_dd(ra)),
            "B_dd": _f(_dd(rb)),
        }
        o["B_worse"] = bool(o["B_dd"] < o["A_dd"])
        worse += o["B_worse"]
        out[k] = o
    v = "holds" if worse >= 4 else "refuted"
    return Outcome(
        v,
        {"windows": out, "B_worse_count": worse, "of": 5},
        f"B's drawdown deeper than A's in {worse} of 5 windows",
    )


@eda_check(
    link="returns",
    implication="the swapped book co-moves with stocks when stocks fall",
    refuted_if="B's down-month beta not higher",
)
def book_down_months(ctx):
    if _need_swap(ctx):
        return Outcome("undecided", {}, "swap.py not run")
    sw = ctx.swap
    sm = monthly(ctx.spy.loc["2010":TRAIN_END])
    out = {}
    for arm in ("A", "B"):
        m = monthly(sw[arm].dropna()).reindex(sm.index)
        dn = sm < 0
        out[arm] = {
            "beta_all": _f(np.polyfit(sm, m, 1)[0], 3),
            "corr_all": _f(m.corr(sm), 3),
            "beta_down": _f(np.polyfit(sm[dn], m[dn], 1)[0], 3),
            "corr_down": _f(m[dn].corr(sm[dn]), 3),
            "mean_down": _f(m[dn].mean()),
            "down_months": int(dn.sum()),
            "months": int(len(sm)),
        }
    v = "holds" if out["B"]["beta_down"] > out["A"]["beta_down"] else "refuted"
    return Outcome(
        v,
        out,
        f"down-month beta on SPY: A {out['A']['beta_down']:.3f}, B {out['B']['beta_down']:.3f} ({out['A']['down_months']} of {out['A']['months']} months)",
    )


@eda_check(
    link="returns",
    implication="what the swap does to the book",
    refuted_if="none (a description)",
)
def book_whole(ctx):
    if _need_swap(ctx):
        return Outcome("undecided", {}, "swap.py not run")
    sw = ctx.swap

    def st(x):
        x = x.dropna()
        ann, dd = float(x.mean() * TD), _dd(x)
        return {
            "excess": _f(ann),
            "vol": _f(x.std() * np.sqrt(TD)),
            "sharpe": _f(ann_sharpe(x), 3),
            "max_dd": _f(dd),
            "calmar": _f(ann / abs(dd), 3),
            "skew": _f(monthly(x).skew(), 3),
        }

    out = {}
    for arm in ("A", "B"):
        full = pd.concat([sw[f"{arm}|early"].dropna(), sw[arm].dropna()])
        out[arm] = {"2010-2021": st(sw[arm]), "2008-2021 (two runs joined)": st(full)}
    out["corr_daily_A_B"] = _f(sw[["A", "B"]].dropna().corr().iloc[0, 1], 3)
    return Outcome(
        "holds",
        out,
        f"2010-2021 Sharpe A {out['A']['2010-2021']['sharpe']:.2f} vs B {out['B']['2010-2021']['sharpe']:.2f}; maxDD A {out['A']['2010-2021']['max_dd']:.1%} vs B {out['B']['2010-2021']['max_dd']:.1%}; corr {out['corr_daily_A_B']:.2f}",
    )
