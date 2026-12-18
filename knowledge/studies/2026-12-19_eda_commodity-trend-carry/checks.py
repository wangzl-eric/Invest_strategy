"""IDEA-105 EDA (G163): one @eda_check per row of eda_plan.md §2, pysystemtrade only, 19 commodity roots, 1993-01..2011-05.

Plan committed before any data: 9fe20f3e (2026-12-19T03:06:00+08:00). The three P7 looks were recorded first
(run_looks.py, ledger rows 74-76); these checks are descriptive book reads after them. Nothing before 1993-01-01 is
read (reserved for G127) and nothing after 2011-05-31 from pysystemtrade.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import load_regimes

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pst  # noqa: E402

cta = pst.cta
COT_CODES = {"CRUDE_W": "067651", "BRENT_W": "06765T", "GAS_US": "023651", "HEATOIL": "022651", "GASOILINE": "111659",
             "GOLD": "088691", "SILVER": "084691", "COPPER": "085692", "PLAT": "076651", "PALLAD": "075651",
             "CORN": "002602", "SOYBEAN": "005602", "WHEAT": "001602", "SOYMEAL": "026603", "SOYOIL": "007601",
             "RICE": "039601", "LIVECOW": "057642", "LEANHOG": "054642", "FEEDCOW": "061641"}  # fmt: skip
COT_LAG = pd.Timedelta(days=7)
REGIMES = ["vol_spike", "high_inflation", "equity_drawdown", "dollar_rally"]


def scale_ex_ante(r: pd.Series, target: float = 0.10) -> pd.Series:
    """0.10 / trailing 63-session vol (at least 21 in the first months) at each month-end, held the next month."""
    vol = r.rolling(63, min_periods=21).std() * np.sqrt(252)
    me = r.groupby(r.index.to_period("M")).tail(1).index
    k = (target / vol.loc[me]).replace([np.inf, -np.inf], np.nan)
    return k.reindex(r.index).shift(1).ffill()


def month(r: pd.Series) -> pd.Series:
    m = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    m.index = m.index.to_timestamp("M")
    return m


def cot_monthly(me: pd.DatetimeIndex) -> pd.DataFrame:
    from alpha_research.quant_data.pipelines.ingest_cftc_cot import load_cot

    c = load_cot("legacy")
    c = c[c["cftc_contract_market_code"].isin(COT_CODES.values())].copy()
    c["avail"] = pd.to_datetime(c["report_date"]) + COT_LAG
    c = c[(c["avail"] >= pst.START) & (c["avail"] <= pst.END)]
    oi = c["open_interest_all"].astype(float)
    c["comm"] = (
        c["commercial_positions_long_all"] - c["commercial_positions_short_all"]
    ) / oi
    cols = {}
    for root, code in COT_CODES.items():
        s = (
            c[c["cftc_contract_market_code"] == code]
            .sort_values("avail")
            .set_index("avail")["comm"]
        )
        s = s[~s.index.duplicated(keep="last")]
        if len(s):
            cols[root] = s.reindex(s.index.union(me)).ffill().reindex(me)
    return pd.DataFrame(cols)


def build_context(clock=None, speeds=cta.SPEEDS):
    d = pst.load()
    roots = list(d.ret.columns)
    ok = pst.live(d, roots)
    cnt = pst.counted(ok)
    start = cnt[cnt].index[0]
    a = pst.build(d, roots, pst.CLASS_OF, ok, start, speeds)
    k = {n: scale_ex_ante(b.net.loc[start:]) for n, b in a.books.items()}
    scaled = {n: (k[n] * a.books[n].net.loc[start:]).dropna() for n in a.books}
    first = max(s.index[0] for s in scaled.values())
    mon = {n: month(s.loc[first:]) for n, s in scaled.items()}
    lab = pst.label_returns()
    lab_m = month(lab["6040"].dropna().loc[first:])
    idx = mon["TC"].index.intersection(lab_m.index)
    D = (mon["TC"] - mon["LO"]).reindex(idx)
    reg = load_regimes(REGIMES, start=pst.START, clock="2021-12-31").loc[
        pst.START : pst.END
    ]
    me = cnt[cnt].index
    return SimpleNamespace(d=d, roots=roots, a=a, ok=ok, start=start, first=first, k=k, scaled=scaled,
                           mon={n: m.reindex(idx) for n, m in mon.items()}, D=D, lab=lab, lab_m=lab_m.reindex(idx),
                           reg=reg, me=me, cot=cot_monthly(me))  # fmt: skip


def _status(ok: bool, bad: bool) -> str:
    return "holds" if ok else ("refuted" if bad else "undecided")


def vr(x: np.ndarray, q: int) -> float:
    x = x[np.isfinite(x)]
    e = x - x.mean()
    sq = pd.Series(x).rolling(q).sum().dropna().to_numpy() - q * x.mean()
    m = q * (len(x) - q + 1) * (1 - q / len(x))
    return float((sq**2).sum() / m / ((e**2).sum() / (len(x) - 1)))


def daily_d(ctx) -> pd.Series:
    return (ctx.scaled["TC"] - ctx.scaled["LO"]).dropna().loc[ctx.first :]


def on_off(r: pd.Series, flag: pd.Series):
    f = flag.reindex(r.index).fillna(0)
    return (
        252 * float(r[f == 1].mean()),
        252 * float(r[f == 0].mean()),
        int((f == 1).sum()),
    )


@eda_check(
    link="who",
    implication="where commercials are more net short, the curve is more backwardated",
    refuted_if="median correlation >= 0",
)
def hedgers_short_backwardation(ctx):
    cf = ctx.a.carry.reindex(ctx.me)
    out = {}
    for r in ctx.cot.columns:
        j = pd.concat([ctx.cot[r], cf.get(r)], axis=1).dropna()
        if len(j) >= 24:
            out[r] = round(float(j.iloc[:, 0].corr(j.iloc[:, 1])), 3)
    med = float(np.median(list(out.values())))
    return Outcome(
        _status(med < 0, med >= 0),
        {"median_corr": round(med, 3), "n_roots": len(out), "per_root": out},
        "monthly: legacy COT commercial net % OI (7 days after the report) vs the carry forecast, 1994-2011",
    )


@eda_check(
    link="pressure",
    implication="LO pays the roll in contango",
    refuted_if="roll share >= 0 in contango years",
)
def roll_cost_of_long_only(ctx):
    b, k = ctx.a.books["LO"], ctx.k["LO"]
    held = b.weights.shift(1).mul(k, axis=0).loc[ctx.first :]
    roll = (
        held
        * ctx.a.d.carry.reindex(held.index).ffill(limit=5).reindex(columns=held.columns)
        / 252
    ).fillna(0)
    tot = b.contrib.mul(k, axis=0).loc[ctx.first :]
    cls = pd.Series(pst.CLASS_OF)[held.columns]
    yr = held.index.year
    roll_y = roll.sum(axis=1).groupby(yr).sum()
    tot_y = tot.sum(axis=1).groupby(yr).sum()
    med_c = ctx.a.d.carry.loc[ctx.first :].median(axis=1).groupby(yr).mean()
    contango = med_c[med_c < 0].index
    roll_cont = float(roll_y.reindex(contango).mean())
    by_cls = (
        (100 * roll.T.groupby(cls).sum().T.groupby(yr).sum().mean()).round(2).to_dict()
    )
    return Outcome(_status(roll_cont < 0, roll_cont >= 0), {
        "roll_pct_a_year_in_contango_years": round(100 * roll_cont, 2), "contango_years": [int(y) for y in contango],
        "roll_pct_a_year_all": round(100 * float(roll_y.mean()), 2), "total_pct_a_year_all": round(100 * float(tot_y.mean()), 2),
        "roll_pct_a_year_by_class": by_cls}, "scaled LO arm; roll = held weight x carry / 252; contango year = median carry < 0")  # fmt: skip


@eda_check(
    link="trace",
    implication="the roll yield is a slow state",
    refuted_if="most roots below 0.5",
)
def carry_persists(ctx):
    cf = ctx.a.carry.reindex(ctx.me)
    ac = {
        r: round(float(cf[r].dropna().autocorr(1)), 3)
        for r in cf
        if cf[r].notna().sum() >= 24
    }
    share = float(np.mean([v > 0.5 for v in ac.values()]))
    return Outcome(
        _status(share > 0.5, share < 0.5),
        {"share_above_0.5": round(share, 3), "ar1": ac},
        "AR1 of the month-end carry forecast",
    )


@eda_check(
    link="trace",
    implication="commodity returns continue over months",
    refuted_if="median VR <= 1 in 2 or more classes",
)
def slow_reaction(ctx):
    r = ctx.a.d.ret.loc[ctx.start :].fillna(0)
    m = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    per = {
        c: {f"VR{q}": round(vr(m[c].to_numpy(), q), 3) for q in (3, 6, 12)} for c in m
    }
    med = {c: round(float(np.median([per[x][f"VR{q}"] for x in rs if x in per for q in (3, 6, 12)])), 3)
           for c, rs in pst.CLASSES.items()}  # fmt: skip
    above = sum(v > 1 for v in med.values())
    return Outcome(_status(above >= 2, 3 - above >= 2), {"median_vr_by_class": med, "classes_above_1": f"{above} of 3",
                   "per_root": per}, "monthly variance ratios, median over roots and q = 3, 6, 12")  # fmt: skip


@eda_check(
    link="trace",
    implication="both arms tradable at our costs",
    refuted_if="TC cost above 2% a year",
)
def costs_and_turnover(ctx):
    out = {}
    for n in ("LO", "TC"):
        b, k = ctx.a.books[n], ctx.k[n]
        c = (b.cost * k).loc[ctx.first :].dropna()
        out[n] = {
            "cost_pct_a_year": round(100 * float(c.sum() / (len(c) / 252)), 3),
            "turnover_a_year": round(
                float(
                    b.turnover.mul(k, axis=0).loc[ctx.first :].sum().sum()
                    / (len(c) / 252)
                ),
                1,
            ),
        }
    tc = out["TC"]["cost_pct_a_year"]
    return Outcome(
        _status(tc < 2.0, tc >= 2.0),
        out,
        "scaled arms; CME tick and IBKR fee on pysystemtrade prices",
    )


def rule(
    D: pd.Series,
    lab: pd.Series,
    block: int = 6,
    draws: int = 2000,
    seed: int = 20261219,
) -> dict:
    j = pd.concat([D.rename("d"), lab.rename("l")], axis=1).dropna()
    d, down = j["d"].to_numpy(), j["l"].to_numpy() < 0
    rng = np.random.default_rng(seed)
    n = len(j)
    kk = int(np.ceil(n / block))
    idx = (
        (
            rng.integers(0, n, size=(draws, kk))[:, :, None]
            + np.arange(block)[None, None, :]
        )
        % n
    ).reshape(draws, -1)[:, :n]
    dn = down[idx]
    m_dn = (d[idx] * dn).sum(1) / np.maximum(dn.sum(1), 1)
    m_up = (d[idx] * ~dn).sum(1) / np.maximum((~dn).sum(1), 1)
    diff = m_dn - m_up
    return {"months": n, "from": str(j.index[0].date())[:7], "to": str(j.index[-1].date())[:7], "down_months": int(down.sum()),
            "mean_down_pct": round(100 * float(d[down].mean()), 3), "p": round(float((m_dn <= 0).mean()), 4),
            "mean_up_pct": round(100 * float(d[~down].mean()), 3),
            "down_minus_up_pct": round(100 * float(d[down].mean() - d[~down].mean()), 3),
            "down_minus_up_90ci_pct": [round(100 * float(np.quantile(diff, q)), 3) for q in (0.05, 0.95)]}  # fmt: skip


@eda_check(
    link="returns",
    implication="TC beats LO when the stock-bond book loses",
    refuted_if="p > 0.10",
)
def d_in_stress_months(ctx):
    full = rule(ctx.D, ctx.lab_m)
    keep = ctx.D.index.year != 2008
    ex = rule(ctx.D[keep], ctx.lab_m[keep])
    ok = full["p"] <= 0.10 and ex["p"] <= 0.10
    return Outcome(
        "holds" if ok else "refuted",
        {"full": full, "without_2008": ex, "decision_pass": ok},
        "§5 rule: spec needs p <= 0.10 on the full window and without 2008",
    )


def stats_m(m: pd.Series) -> dict:
    g = (1 + m).cumprod()
    dd = float((g / g.cummax() - 1).min())
    cagr = float(g.iloc[-1] ** (12 / len(m)) - 1)
    return {"mean_pct": round(100 * m.mean(), 3), "sharpe": round(float(m.mean() / m.std() * np.sqrt(12)), 3),
            "maxdd_pct": round(100 * dd, 2), "calmar": round(cagr / -dd, 3) if dd < 0 else None,
            "worst_month_pct": round(100 * m.min(), 2)}  # fmt: skip


@eda_check(
    link="returns",
    implication="TC beats LO over the whole window",
    refuted_if="TC Sharpe below LO's",
)
def d_whole_window(ctx):
    lo, tc = stats_m(ctx.mon["LO"]), stats_m(ctx.mon["TC"])
    return Outcome(_status(tc["sharpe"] > lo["sharpe"], tc["sharpe"] < lo["sharpe"]),
                   {"LO": lo, "TC": tc, "mean_D_pct": round(100 * float(ctx.D.mean()), 3),
                    "corr_TC_LO": round(float(ctx.mon["TC"].corr(ctx.mon["LO"])), 3)}, "monthly, both arms scaled to 10%")  # fmt: skip


@eda_check(
    link="failure:vol_spike",
    implication="sharp reversals hurt TC against LO",
    refuted_if="not lower",
)
def reversals(ctx):
    dd = daily_d(ctx)
    v = ctx.reg["vol_spike"].reindex(dd.index).fillna(0)
    on = v[(v == 1) & (v.shift(1) == 0)].index
    f10 = dd[::-1].rolling(10).sum()[::-1].shift(-1)
    after = f10.reindex(on).dropna()
    return Outcome(_status(after.mean() < f10.mean(), after.mean() >= f10.mean()), {
        "onsets": len(after), "mean_10d_D_after_onset_pct": round(100 * float(after.mean()), 3),
        "mean_10d_D_all_pct": round(100 * float(f10.mean()), 3)}, "daily D = TC - LO, next 10 sessions")  # fmt: skip


def _state(ctx, name: str, label: str):
    on, off, n = on_off(daily_d(ctx), ctx.reg[name])
    return Outcome(_status(on < off, on >= off), {"D_annualised_on_pct": round(100 * on, 2),
                   "D_annualised_off_pct": round(100 * off, 2), "days_on": n}, label)  # fmt: skip


@eda_check(
    link="failure:high_inflation",
    implication="LO beats TC when inflation is high",
    refuted_if="not lower",
)
def inflation_boom(ctx):
    return _state(
        ctx, "high_inflation", "daily D in high_inflation (CPI > 4%) against outside"
    )


@eda_check(
    link="failure:equity_drawdown",
    implication="a broad sell-off with TC still long",
    refuted_if="not lower",
)
def risk_off_crash(ctx):
    return _state(
        ctx,
        "equity_drawdown",
        "daily D in equity_drawdown (SPY > 10% below its high) against outside",
    )


@eda_check(
    link="failure:trendless", implication="ranges weaken TC", refuted_if="not lower"
)
def trendless_years(ctx):
    fa = ctx.a.trend.where(ctx.ok).abs().mean(axis=1).loc[ctx.first :]
    by_year = fa.groupby(fa.index.year).mean()
    tc = ctx.scaled["TC"].loc[ctx.first :]
    ret = tc.groupby(tc.index.year).apply(lambda x: float((1 + x).prod() - 1))
    full = [y for y in by_year.index if 1994 <= y <= 2010]
    weak = by_year.loc[full].nsmallest(len(full) // 3).index
    w, s = ret.loc[weak].mean(), ret.loc[[y for y in full if y not in weak]].mean()
    nums = {"weak_years": [int(y) for y in weak], "TC_return_weak_vs_rest_pct": [round(100 * w, 2), round(100 * s, 2)],
            "abs_trend_by_year": {int(k): v for k, v in by_year.round(2).items()}}  # fmt: skip
    return Outcome(
        _status(w < s, w >= s),
        nums,
        "the third of full years (1994-2010) with the weakest mean |trend forecast|",
    )


@eda_check(
    link="failure:dollar_rally",
    implication="a dollar rally breaks the link",
    refuted_if="not lower",
)
def dollar_rally(ctx):
    return _state(
        ctx,
        "dollar_rally",
        "daily D in dollar_rally (broad dollar +5% over 126 days) against outside",
    )
