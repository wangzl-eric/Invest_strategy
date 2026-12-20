# 2026-12-21: created by researcher session spare-4 (G197).
"""IDEA-105 read again inside the pysystemtrade sign-off: month-end prices only, 1993-01..2010-05. Plan: signoff_reread_plan.md (bd7b84c1).

No trial, no counted look, no ledger row, nothing resampled or made up. The saved daily results of G163 and G178 are used only for
the "what moved it" rows. Errors by formula (less_exposure_formula.test).
Run: PYTHONPATH=. python knowledge/studies/2026-12-19_eda_commodity-trend-carry/signoff_reread.py
Writes results/signoff_reread.json and results/signoff_reread_monthly.csv.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import duckdb
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checks as C  # noqa: E402
import less_exposure_formula as F  # noqa: E402
import pst  # noqa: E402

from alpha_research.backtests.native.futures import FuturesTerms  # noqa: E402

L, cta, r = F.L, pst.cta, F.r
START, END = "1993-01-01", "2010-05-31"
VOL, MIN_RET, MIN_CARRY, CARRY_BACK = (
    12,
    12,
    1,
    6,
)  # CARRY_BACK: the last session and the five before it
SCALE, SCALE_MIN, SESSIONS = 12, 6, 21


# ---------------------------------------------------------------- data: one row a month
def month_end_rows(codes) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One price row and one carry row a month: the latest of the month's last six sessions that has the value.

    The plan took the month's last session. Some have no price at all (SP500 in 1999-05), so the plan's five-session tolerance for
    carry is used for prices too. Changed after the first run stopped on the gap and before any result was printed.
    """
    names = ", ".join(repr(c) for c in codes)

    def src(table: str, cols: str) -> str:
        return (f"select instrument, ts, session_date, date_trunc('month', session_date) as m, {cols}, "
                f"dense_rank() over (partition by instrument, date_trunc('month', session_date) order by session_date desc) as back "
                f"from read_parquet('{pst.lake()}/table={table}/**/*.parquet', hive_partitioning=1) "
                f"where session_date >= '{START}' and session_date <= '{END}' and instrument in ({names})")  # fmt: skip

    latest = "qualify row_number() over (partition by instrument, m order by session_date desc, ts desc) = 1"
    last = duckdb.sql(
        f"select a.instrument, a.m, a.ts, a.session_date, a.back, a.price as level, b.price, b.price_contract from "
        f"({src('adjusted', 'price')}) a join ({src('multiple', 'price, price_contract')}) b using (instrument, ts) "
        f"where a.back <= {CARRY_BACK} and a.price is not null and not isnan(a.price) and b.price is not null and not isnan(b.price) "
        f"{latest.replace('instrument, m', 'a.instrument, a.m').replace('session_date desc, ts', 'a.session_date desc, a.ts')}"
    ).df()
    carry = duckdb.sql(
        f"select instrument, m, session_date, price, carry, price_contract, carry_contract from "
        f"({src('multiple', 'price, carry, price_contract, carry_contract')}) "
        f"where back <= {CARRY_BACK} and price > 0 and carry > 0 and not isnan(price) and not isnan(carry) {latest}"
    ).df()
    for f in (last, carry):
        f["month"] = pd.PeriodIndex(pd.to_datetime(f["m"]), freq="M").to_timestamp("M")
    assert str(max(last.session_date.max(), carry.session_date.max()).date()) <= END
    assert str(min(last.session_date.min(), carry.session_date.min()).date()) >= START
    return last, carry


def load(roots) -> cta.Data:
    last, car = month_end_rows(roots)
    months = pd.period_range(START, END, freq="M").to_timestamp("M")

    def wide(f, c):
        return f.pivot(index="month", columns="instrument", values=c).reindex(months)

    level, price = wide(last, "level"), wide(last, "price")
    price = price.where(price > 0)
    contract = wide(last, "price_contract")
    ret = level.diff() / price.shift(1)
    dT = (pst.months(car["carry_contract"]) - pst.months(car["price_contract"])) / 12.0
    car["roll_yield"] = ((np.log(car["price"]) - np.log(car["carry"])) / dT).where(
        dT != 0
    )
    cols = [c for c in roots if c in level]
    cost, rolls = {}, {}
    for c in cols:
        t = FuturesTerms.from_spec(pst.CME[c])
        cost[c] = (
            t.tick_size * t.slippage_ticks + t.fee_per_contract / t.multiplier
        ) / price[c]
        k = contract[c].dropna()
        rolls[c] = pd.DatetimeIndex(k.index[k.ne(k.shift(1))][1:])
    return cta.Data(ret[cols], price[cols], level[cols], wide(car, "roll_yield").reindex(columns=cols), rolls, pd.DataFrame(cost))  # fmt: skip


# ---------------------------------------------------------------- signals and arms
def decay(span: int) -> float:
    """Monthly alpha with the same decay as ``span`` sessions over 21 sessions."""
    return 1.0 - (1.0 - 2.0 / (span + 1)) ** SESSIONS


def signals(d: cta.Data, vol_span: int):
    sig = d.ret.ewm(span=vol_span, min_periods=MIN_RET).std() * np.sqrt(12)
    pvol = d.price.ffill() * sig / 16.0
    lv = d.level.ffill()
    fs = []
    for fast, slow, k in cta.SPEEDS:
        gap = (
            lv.ewm(alpha=decay(fast), min_periods=MIN_RET).mean()
            - lv.ewm(alpha=decay(slow), min_periods=MIN_RET).mean()
        )
        fs.append((k * gap / pvol.where(pvol > 0)).clip(-cta.CAP, cta.CAP))
    trend = (sum(fs) / len(fs)).clip(-cta.CAP, cta.CAP)
    raw = d.carry / sig.where(sig > 0)
    carry = (
        cta.CARRY_SCALAR
        * raw.ewm(alpha=decay(cta.CARRY_SPAN), min_periods=MIN_CARRY).mean()
    ).clip(-cta.CAP, cta.CAP)
    return sig, trend, carry


def scale(x: pd.Series, window: int) -> pd.Series:
    vol = x.rolling(window, min_periods=SCALE_MIN).std() * np.sqrt(12)
    return (0.10 / vol).shift(1)


def build(d: cta.Data, vol_span: int = VOL, window: int = SCALE) -> SimpleNamespace:
    roots = list(d.ret.columns)
    sig, trend, carry = signals(d, vol_span)
    n = d.ret.notna().cumsum()
    seen = d.carry.notna().rolling(3, min_periods=1).sum()
    ok = ((n >= MIN_RET) & (seen >= MIN_CARRY)).cummax()
    cnt = pst.counted(ok)
    start = cnt[cnt].index[0]
    assert cnt.loc[start:].all()
    ten = pd.DataFrame(10.0, index=sig.index, columns=roots)
    fc = {"LO": ten, "TC": cta.combined(trend, carry), "trend": trend, "carry": carry.fillna(0.0)}  # fmt: skip
    books = {k: pst.run_book(d, f, sig, ok, pst.CLASS_OF, start) for k, f in fc.items()}
    after = sig.index[sig.index > start]
    k = {a: scale(b.net.loc[after], window) for a, b in books.items()}
    net = pd.DataFrame({a: k[a] * b.net.loc[after] for a, b in books.items()}).dropna()
    cost = pd.DataFrame(
        {a: k[a] * b.cost.loc[after] for a, b in books.items()}
    ).reindex(net.index)
    return SimpleNamespace(d=d, roots=roots, sig=sig, trend=trend, carry=carry, F=fc["TC"], ok=ok, start=start, books=books,
                           after=after, k=k, net=net, cost=cost)  # fmt: skip


def label(d: cta.Data) -> pd.DataFrame:
    out = d.ret[["SP500", "US10"]].copy()
    out["6040"] = 0.6 * out["SP500"] + 0.4 * out["US10"]
    return out


# ---------------------------------------------------------------- reads
def windows(idx) -> dict:
    y = idx.year
    return {"full": np.ones(len(idx), bool), "without_2008": y != 2008, "to_2005": y <= 2005}  # fmt: skip


def drop(x):
    if isinstance(x, dict):
        return {k: drop(v) for k, v in x.items() if k != "_psi"}
    return x


def gap_rule(D: pd.Series, m: pd.Series) -> dict:
    """G163's statistic with G178's formula errors: mean of D in the label's down months, and in all months."""
    z = np.zeros(len(D))
    return {w: drop(F.test(D.to_numpy(), z, z, m.to_numpy(), "B", 0.0, k)) for w, k in windows(D.index).items()}  # fmt: skip


def versions(arm: pd.Series, lo: pd.Series, c: pd.Series, m: pd.Series) -> dict:
    g = lo + c
    return {v: {w: drop(F.test(arm.to_numpy(), g.to_numpy(), c.to_numpy(), m.to_numpy(), v, 0.0, k)) for w, k in windows(arm.index).items()}
            for v in "AB"}  # fmt: skip


def stats(x: pd.Series) -> dict:
    return C.stats_m(x)


def headline(arm, lo, c, m) -> dict:
    g, v = gap_rule(arm - lo, m), versions(arm, lo, c, m)
    pick = lambda x, k: {q: x[k][q] for q in ("value", "t", "p")}  # noqa: E731
    A, B = v["A"]["full"], v["B"]["full"]
    return {
        "from": str(arm.index[0].date())[:7], "to": str(arm.index[-1].date())[:7], "months": len(arm), "down_months": int((m < 0).sum()),
        "gap_down": pick(g["full"], "down"), "gap_down_without_2008": pick(g["without_2008"], "down"), "gap_all": pick(g["full"], "all"),
        "arm_minus_bills_down": pick(B, "down"), "arm_minus_A_down": pick(A, "down"), "size_A": A["size"],
        "extra_A": pick(A, "extra_in_down"), "arm": stats(arm), "LO": stats(lo),
    }  # fmt: skip


def book(legs, sleeve, window=SCALE) -> pd.Series:
    b = pd.concat([legs["SP500"], legs["US10"], sleeve], axis=1).dropna().mean(axis=1)
    return (scale(b, window) * b).dropna()


def eda_checks(a, lab, D, m, reg) -> dict:
    """Plan section 2's rows on monthly data; the ones in days get a monthly stand-in or none."""
    out, me = {}, a.net.index
    cot = C.cot_monthly(a.after)
    cf = a.carry.reindex(a.after)
    cc = {}
    for x in cot.columns:
        j = pd.concat([cot[x], cf.get(x)], axis=1).dropna()
        if len(j) >= 24:
            cc[x] = r(j.iloc[:, 0].corr(j.iloc[:, 1]), 3)
    out["hedgers_short_backwardation"] = {
        "median_corr": r(np.median(list(cc.values())), 3),
        "n_roots": len(cc),
    }
    held = a.books["LO"].weights.shift(1).mul(a.k["LO"], axis=0).loc[me]
    roll = (held * a.d.carry.shift(1).reindex(me) / 12).fillna(0.0)
    yr = me.year
    by = roll.sum(axis=1).groupby(yr).sum()
    medc = a.d.carry.loc[me].median(axis=1).groupby(yr).mean()
    cont = medc[medc < 0].index
    cls = pd.Series(pst.CLASS_OF)[a.roots]
    out["roll_cost_of_long_only"] = {
        "roll_pct_a_year_in_contango_years": r(100 * by.reindex(cont).mean(), 2),
        "contango_years": len(cont),
        "of_years": len(medc),
        "roll_pct_a_year_all": r(100 * 12 * roll.sum(axis=1).mean(), 2),
        "by_class": {
            k: r(100 * 12 * v, 2) for k, v in roll.T.groupby(cls).sum().T.mean().items()
        },
    }
    ac = {x: cf[x].dropna().autocorr(1) for x in cf if cf[x].notna().sum() >= 24}
    out["carry_persists"] = {"share_above_0.5": r(np.mean([v > 0.5 for v in ac.values()]), 3), "lowest": r(min(ac.values()), 3)}  # fmt: skip
    mr = a.d.ret.loc[a.after].fillna(0.0)
    per = {c: {q: C.vr(mr[c].to_numpy(), q) for q in (3, 6, 12)} for c in mr}
    out["slow_reaction"] = {k: r(np.median([per[x][q] for x in rs if x in per for q in (3, 6, 12)]), 3)
                            for k, rs in pst.CLASSES.items()}  # fmt: skip
    yrs = len(me) / 12
    out["costs_and_turnover"] = {
        n: {
            "cost_pct_a_year": r(100 * a.cost[n].sum() / yrs, 2),
            "turnover_a_year": r(
                a.books[n].turnover.mul(a.k[n], axis=0).loc[me].sum().sum() / yrs, 1
            ),
        }
        for n in ("LO", "TC", "trend")
    }
    fa = a.trend.where(a.ok).abs().mean(axis=1).loc[me]
    tc = a.net["TC"]
    full = [y for y in sorted(set(yr)) if 1994 <= y <= 2009]
    ret = tc.groupby(yr).apply(lambda x: float((1 + x).prod() - 1))
    weak = fa.groupby(yr).mean().loc[full].nsmallest(len(full) // 3).index
    rest = [y for y in full if y not in weak]
    out["trendless_years"] = {"weak_years": sorted(int(y) for y in weak), "TC_weak_pct": r(100 * ret.loc[weak].mean(), 2),
                              "TC_rest_pct": r(100 * ret.loc[rest].mean(), 2)}  # fmt: skip
    share = reg.groupby(reg.index.to_period("M")).mean()
    share.index = share.index.to_timestamp("M")
    for name in ("high_inflation", "equity_drawdown", "dollar_rally"):
        on = (share[name].reindex(me).fillna(0.0) > 0.5).to_numpy()
        out[name] = {"months_on": int(on.sum()), "D_on_pct_a_year": r(1200 * D[on].mean(), 2), "D_off_pct_a_year": r(1200 * D[~on].mean(), 2)}  # fmt: skip
    return out


def panels(a, lab, D, m) -> dict:
    import statsmodels.api as sm

    me = D.index
    x = lab.reindex(me)
    fit = sm.OLS(D, sm.add_constant(x[["SP500", "US10"]])).fit(
        cov_type="HAC", cov_kwds={"maxlags": 3}
    )
    cls = pd.Series(pst.CLASS_OF)[a.roots]
    con = {n: a.books[n].contrib.mul(a.k[n], axis=0).loc[me].T.groupby(cls).sum().T for n in ("LO", "TC")}  # fmt: skip
    dn = (m < 0).to_numpy()
    worst = (m <= m.quantile(0.10)).to_numpy()
    eps = {}
    for a0, b0 in (("1997-07", "1998-12"), ("2000-09", "2002-09"), ("2003-01", "2007-12"), ("2008-07", "2008-12")):  # fmt: skip
        eps[f"{a0}..{b0}"] = {
            n: r(100 * ((1 + a.net[n].loc[a0:b0]).prod() - 1), 1)
            for n in ("LO", "TC", "trend")
        }
    loyo = {}
    for y in sorted(set(me.year)):
        k = me.year != y
        z = np.zeros(len(me))
        loyo[int(y)] = F.test(D.to_numpy(), z, z, m.to_numpy(), "B", 0.0, k)["down"]["p"]  # fmt: skip
    return {
        "P2_D_on_SP500_US10": {k: {"beta": r(fit.params[k], 3), "t": r(fit.tvalues[k], 2)} for k in ("const", "SP500", "US10")},
        "P8_corr_with_6040": {n: r(a.net[n].corr(x["6040"]), 3) for n in ("LO", "TC", "trend")}, "corr_TC_LO": r(a.net["TC"].corr(a.net["LO"]), 3),
        "corr_with_SP500": {n: r(a.net[n].corr(x["SP500"]), 3) for n in ("LO", "TC")},
        "P3_worst_decile": {"months": int(worst.sum()), "D_pct": r(100 * D[worst].mean(), 2), "LO_pct": r(100 * a.net["LO"][worst].mean(), 2), "TC_pct": r(100 * a.net["TC"][worst].mean(), 2)},
        "by_class_D_down_pct": {k: r(100 * (con["TC"][k] - con["LO"][k])[dn].mean(), 2) for k in pst.CLASSES},
        "D_by_year_pct": {int(y): r(v, 1) for y, v in (100 * D.groupby(me.year).sum()).items()}, "episodes_pct": eps,
        "leave_one_year_out_p": {"largest": max(loyo.values()), "year_left_out": max(loyo, key=loyo.get), "n_above_0.10": sum(p > 0.10 for p in loyo.values())},
    }  # fmt: skip


def main() -> None:
    d = load(pst.ROOTS)
    lab_all = label(load(list(pst.LABEL)))
    a = build(d)
    me = a.net.index
    m = lab_all["6040"].reindex(me)
    assert m.notna().all() and str(me[-1].date()) == END
    TC, LO, c = a.net["TC"], a.net["LO"], a.cost["LO"]
    D = TC - LO
    reg = C.load_regimes(C.REGIMES, start=START, clock="2021-12-31").loc[START:END]

    # recorded daily arms, saved, for the ladder only
    old = pd.read_csv(HERE / "results/daily.csv.gz", index_col=0, parse_dates=True)
    g178 = pd.read_csv(HERE / "results/less_exposure_daily.csv.gz", index_col=0, parse_dates=True)  # fmt: skip
    J = json.loads((HERE / "results/less_exposure_formula.json").read_text())["first_window"]  # fmt: skip
    s = J["versions"]["A"]["full"]["size"]
    cost_old = L.monthly_sum((g178["A"] / s - g178["LO"]) / 2.0).loc[
        :END
    ]  # A = s (LO + c) - |s| c, s < 0
    om = pd.DataFrame({n: C.month(old[n].dropna()) for n in ("LO", "TC", "trend", "carry", "P6040")}).loc[:END]  # fmt: skip
    lab_old = lab_all["6040"].reindex(om.index)
    cut = om.loc[me[0] :].index
    ladder = {"recorded_arms_to_2010_05": headline(om["TC"], om["LO"], cost_old, lab_old),
              "recorded_arms_same_months": headline(om.loc[cut, "TC"], om.loc[cut, "LO"], cost_old.loc[cut], lab_old.loc[cut]),
              "monthly_arms": headline(TC, LO, c, m)}  # fmt: skip
    ladder_trend = {"recorded_arms_to_2010_05": headline(om["trend"], om["LO"], cost_old, lab_old),
                    "recorded_arms_same_months": headline(om.loc[cut, "trend"], om.loc[cut, "LO"], cost_old.loc[cut], lab_old.loc[cut]),
                    "monthly_arms": headline(a.net["trend"], LO, c, m)}  # fmt: skip

    V = {n: versions(a.net[n], LO, c, m) for n in ("TC", "trend")}
    ex = V["TC"]["A"]["full"]["extra_in_down"]
    need = {f"true_extra_{e}": F.months_needed(e, ex["se"], len(me)) for e in (ex["value"], L.PLANNING) if e > 0}  # fmt: skip

    sA = V["TC"]["A"]["full"]["size"]
    short = L.less(sA, (LO + c).to_numpy(), c.to_numpy())
    q = pd.qcut(m.to_numpy(), 5, labels=False)
    quint = [{"m6040_pct": r(100 * m[q == i].mean(), 2), "TC_pct": r(100 * TC[q == i].mean(), 2), "LO_pct": r(100 * LO[q == i].mean(), 2),
              "TC_minus_A_pct": r(100 * (TC.to_numpy() - short)[q == i].mean(), 2)} for i in range(5)]  # fmt: skip
    z = np.zeros(len(me))
    bM = float(L.beta(TC.to_numpy(), m.to_numpy()))
    fake = {n: {w: drop(F.test(x - LO.to_numpy(), z, z, m.to_numpy(), "B", 0.0, k))["down"] for w, k in windows(me).items() if w != "to_2005"}
            for n, x in (("bills", z), ("half_LO", 0.5 * LO.to_numpy()), ("short_6040_at_TC_beta", bM * m.to_numpy()))}  # fmt: skip

    legs = {x: scale(lab_all[x].loc[a.after], SCALE) * lab_all[x].loc[a.after] for x in ("SP500", "US10")}  # fmt: skip
    sl = {"TC": TC, "LO": LO, "trend": a.net["trend"], "bills": LO * 0.0, "A": pd.Series(short, me)}  # fmt: skip
    bk = {n: book(legs, x) for n, x in sl.items()}
    held = {n: a.books[n].weights.shift(1).mul(a.k[n], axis=0).loc[me] for n in ("LO", "TC")}  # fmt: skip

    from knowledge.shared.eda.predictive import pooled_within

    good = a.ok & a.sig.notna()
    fwd = (d.ret.shift(-1) * 0.10 / a.sig).loc[a.start :]
    looks = {}
    for lid, f in (("P7-1 trend", a.trend), ("P7-2 carry", a.carry), ("P7-3 combined", a.F)):  # fmt: skip
        x = pooled_within(f.where(good).loc[a.start :], fwd, 1)
        looks[lid] = {
            k: r(x[k], 4) if isinstance(x[k], float) else x[k]
            for k in ("slope", "t", "ic_mean", "n")
        }

    sens = {}
    for vs in (6, 12, 24):
        for w in (12, 24):
            b = build(d, vs, w)
            h = headline(b.net["TC"], b.net["LO"], b.cost["LO"], lab_all["6040"].reindex(b.net.index))  # fmt: skip
            t = headline(b.net["trend"], b.net["LO"], b.cost["LO"], lab_all["6040"].reindex(b.net.index))  # fmt: skip
            sens[f"vol {vs}, scaling {w}"] = {"TC": h, "trend": t}

    gaps = {x: int(d.ret[x].loc[d.ret[x].first_valid_index() :].isna().sum()) for x in a.roots}  # fmt: skip
    out = {
        "run_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "plan_commit": "bd7b84c1",
        "window": {"first_scaled": str(me[0].date())[:7], "to": str(me[-1].date())[:7], "months": len(me), "start": str(a.start.date())[:7]},
        "input": {"roots": len(a.roots), "missing_months_after_first": {k: v for k, v in gaps.items() if v},
                  "carry_fill": {x: r(d.carry[x].loc[d.ret[x].first_valid_index() :].notna().mean(), 2) for x in a.roots},
                  "label_sign_agrees_with_recorded": r(float(((om["P6040"] < 0) == (lab_old < 0)).mean()), 3),
                  "corr_monthly_arm_with_recorded": {n: r(a.net[n].corr(om[n].reindex(me)), 3) for n in a.net}},
        "ladder_TC": ladder, "ladder_trend": ladder_trend,
        "rule_TC": gap_rule(D, m), "rule_trend": gap_rule(a.net["trend"] - LO, m), "rule_carry": gap_rule(a.net["carry"] - LO, m),
        "stats": {w: {n: stats(a.net[n][k]) for n in a.net} for w, k in windows(me).items()},
        "volatility_pct": {n: r(100 * a.net[n].std() * np.sqrt(12), 2) for n in a.net},
        "versions": V, "months_needed": need, "quintiles_TC": quint, "fake_hedges": fake,
        "beta_to_6040": {n: r(float(L.beta(a.net[n].to_numpy(), m.to_numpy())), 3) for n in ("LO", "TC", "trend")},
        "exposure": {n: {"gross": r(h.abs().sum(axis=1).mean(), 2), "net": r(h.sum(axis=1).mean(), 2)} for n, h in held.items()},
        "books": {n: {**stats(x), "months": len(x), "from": str(x.index[0].date())[:7]} for n, x in bk.items()},
        "eda_checks": eda_checks(a, lab_all, D, m, reg), "panels": panels(a, lab_all, D, m),
        "looks_monthly_uncounted": looks, "sensitivity": sens,
    }  # fmt: skip
    (HERE / "results/signoff_reread.json").write_text(json.dumps(out, indent=1, default=str) + "\n")  # fmt: skip
    pd.concat([a.net.add_suffix("_monthly"), m.rename("label_6040"), om.reindex(me).drop(columns="P6040").add_suffix("_recorded"),
               pd.DataFrame(bk).add_prefix("book_")], axis=1).round(7).to_csv(HERE / "results/signoff_reread_monthly.csv")  # fmt: skip
    rec = {"time": out["run_at"], "goal": "G197", "event": "signoff_reread", "trial": False, "counted_look": False, "read_to": END}  # fmt: skip
    with (HERE / "sandbox_log.jsonl").open("a") as f:
        f.write(json.dumps(rec) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k not in ("versions", "sensitivity", "rule_TC", "rule_trend", "rule_carry")}, indent=1, default=str))  # fmt: skip
    for n in ("rule_TC", "rule_trend", "rule_carry"):
        for w, x in out[n].items():
            print(n, w, x["months"], x["down_months"], "down", x["down"], "all", x["all"]["value"], x["all"]["t"])  # fmt: skip
    for n, vv in V.items():
        for v, ws in vv.items():
            for w, x in ws.items():
                print(n, v, w, x["size"], *[(k, x[k]["value"], x[k]["t"], x[k]["p"], x[k]["ci90"]) for k in ("down", "all", "extra_in_down", "curvature")])  # fmt: skip
    for k, x in sens.items():
        print(k, {n: (y["months"], y["gap_down"], y["gap_down_without_2008"]["p"], y["arm_minus_bills_down"]["t"], y["arm_minus_A_down"]["t"], y["extra_A"]["t"]) for n, y in x.items()})  # fmt: skip


if __name__ == "__main__":
    main()
