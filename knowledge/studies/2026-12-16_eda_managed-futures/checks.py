"""IDEA-102 EDA (G161): one @eda_check per row of eda_plan.md §2, CME settles only, 41 roots (amendment 4).

Plan committed before any data: 9ad83b9c (first version), amendments 1-2 (#331, #332), 3 (44a3a67a, 2026-12-17 01:04:07)
and 4 (9edb79ec, 01:08:17). The three P7 looks were recorded first (run_looks.py, ledger rows 68-70); these checks are
descriptive book reads after them. Nothing after 2021-12-31 is read (DX136).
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
import cta  # noqa: E402

STUDIES = HERE.parent
CRISES = {
    "2011-08": ("2011-07-22", "2011-10-03"),
    "2015-16": ("2015-08-17", "2016-02-11"),
    "2018-Q4": ("2018-10-01", "2018-12-24"),
    "2020-03": ("2020-02-19", "2020-03-23"),
}
BOND_BEARS = {
    "2013": ("2013-05-01", "2013-09-30"),
    "2016-H2": ("2016-07-01", "2016-12-31"),
    "2017-18": ("2017-09-01", "2018-10-31"),
}
WEAK, STRONG = [2011, 2012, 2013, 2016, 2017, 2018, 2019], [2014, 2015, 2020, 2021]
#: CFTC contract market codes (legacy report), from the 2026-12-12 hedging-pressure EDA
COT_CODES = {
    "CL": "067651", "NG": "023651", "HO": "022651", "RB": "111659", "BZ": "06765T", "GC": "088691", "SI": "084691",
    "HG": "085692", "PL": "076651", "PA": "075651", "ZC": "002602", "ZS": "005602", "ZW": "001602", "KE": "001612",
    "ZM": "026603", "ZL": "007601", "ZO": "004603", "ZR": "039601", "LE": "057642", "HE": "054642", "GF": "061641",
    "ES": "13874A", "NQ": "209742", "YM": "124603", "EMD": "33874A", "NKD": "240741", "RTY": "239742",
    "ZT": "042601", "ZF": "044601", "ZN": "043602", "ZB": "020601", "UB": "020604", "TN": "043607",
    "6E": "099741", "6J": "097741", "6B": "096742", "6A": "232741", "6C": "090741", "6S": "092741",
    "6N": "112741", "6M": "095741",
}  # fmt: skip
COT_LAG = pd.Timedelta(
    days=7
)  # report (Tuesday) used a week later: published Friday, conservative


def scale_ex_ante(r: pd.Series, target: float = cta.TARGET) -> pd.Series:
    """0.10 / trailing 63-session vol at each month-end, held the next month. The first two months use the
    sessions so far (at least 21): without that the book's first quarter, August 2011 included, has no scale.
    """
    vol = r.rolling(63, min_periods=21).std() * np.sqrt(252)
    me = r.groupby(r.index.to_period("M")).tail(1).index
    k = (target / vol.loc[me]).replace([np.inf, -np.inf], np.nan)
    return k.reindex(r.index).shift(1).ffill()


def month(r: pd.Series) -> pd.Series:
    m = cta.monthly(r)
    m.index = m.index.to_timestamp("M")
    return m


def cot_monthly(me: pd.DatetimeIndex) -> dict:
    from alpha_research.quant_data.pipelines.ingest_cftc_cot import load_cot

    c = load_cot("legacy")
    c = c[c["cftc_contract_market_code"].isin(COT_CODES.values())].copy()
    oi = c["open_interest_all"].astype(float)
    c["comm"] = (
        c["commercial_positions_long_all"] - c["commercial_positions_short_all"]
    ) / oi
    c["noncomm"] = (
        c["noncommercial_positions_long_all"] - c["noncommercial_positions_short_all"]
    ) / oi
    c["avail"] = pd.to_datetime(c["report_date"]) + COT_LAG
    out = {}
    for name in ("comm", "noncomm"):
        cols = {}
        for root, code in COT_CODES.items():
            s = (
                c[c["cftc_contract_market_code"] == code]
                .sort_values("avail")
                .set_index("avail")[name]
            )
            s = s[~s.index.duplicated(keep="last")]
            if len(s):
                cols[root] = s.reindex(s.index.union(me)).ffill().reindex(me)
        out[name] = pd.DataFrame(cols)
    return out


def build_context(clock=None, speeds=cta.SPEEDS):
    d = cta.load()
    sig = cta.ann_vol(d.ret)
    tr, ca = cta.trend_forecast(d, sig, speeds), cta.carry_forecast(d, sig)
    F = cta.combined(tr, ca)
    start = cta.book_start(d)
    books = {
        "book": cta.run_book(d, F, sig, start=start),
        "trend": cta.run_book(d, tr, sig, start=start),
        "carry": cta.run_book(d, ca.reindex_like(tr), sig, start=start),
        "commodity": cta.run_book(d, F, sig, classes=cta.COMMODITY, start=start),
    }
    k = {n: scale_ex_ante(b.net.loc[start:]) for n, b in books.items()}
    scaled = {n: (k[n] * books[n].net.loc[start:]).dropna() for n in books}
    first = scaled["book"].index[0]
    me = d.ret.loc[start:].groupby(d.ret.loc[start:].index.to_period("M")).tail(1).index
    r1 = pd.read_csv(
        STUDIES / "2026-12-16_ladder-r1-r2-r4/results/ladder_daily.csv.gz",
        index_col=0,
        parse_dates=True,
    )
    streams = pd.read_csv(
        STUDIES / "2026-12-16_module-profiles/results/streams.csv.gz",
        index_col=0,
        parse_dates=True,
    )
    reg = load_regimes(
        ["vol_spike", "high_vol", "bear_rebound"], start="2010-01-01", clock=cta.END
    )
    return SimpleNamespace(
        d=d,
        sig=sig,
        trend=tr,
        carry=ca,
        F=F,
        start=start,
        first=first,
        books=books,
        k=k,
        scaled=scaled,
        mon={
            n: month(s).loc[first.to_period("M").to_timestamp("M") :]
            for n, s in scaled.items()
        },
        r1=month(r1["R1"].loc[: cta.END]),
        streams=streams.loc[: cta.END],
        reg=reg.loc[: cta.END],
        me=me,
        cot=cot_monthly(me),
    )


def _status(ok: bool, bad: bool) -> str:
    return "holds" if ok else ("refuted" if bad else "undecided")


def vr_z(x: np.ndarray, q: int):
    """Lo-MacKinlay variance ratio of overlapping q-period sums and its heteroskedasticity-robust z."""
    x = x[np.isfinite(x)]
    n, mu = len(x), x.mean()
    e = x - mu
    s1 = (e**2).sum() / (n - 1)
    sq = pd.Series(x).rolling(q).sum().dropna().to_numpy() - q * mu
    m = q * (n - q + 1) * (1 - q / n)
    vr = (sq**2).sum() / m / s1
    theta = 0.0
    for j in range(1, q):
        delta = n * ((e[j:] ** 2) * (e[:-j] ** 2)).sum() / ((e**2).sum() ** 2)
        theta += (2 * (q - j) / q) ** 2 * delta
    return float(vr), float((vr - 1) / np.sqrt(theta)) if theta > 0 else float("nan")


@eda_check(
    link="who",
    implication="prices continue over months in every class",
    refuted_if="median VR <= 1 in 4 or more classes",
)
def slow_reaction(ctx):
    m = (1 + ctx.d.ret.loc[ctx.start :]).groupby(
        ctx.d.ret.loc[ctx.start :].index.to_period("M")
    ).prod() - 1
    rows, med = {}, {}
    for r in m.columns:
        rows[r] = {f"VR{q}": vr_z(m[r].to_numpy(), q) for q in (3, 6, 12)}
    for c, rs in cta.CLASSES.items():
        med[c] = round(
            float(np.median([rows[r][f"VR{q}"][0] for r in rs for q in (3, 6, 12)])), 3
        )
    above = sum(v > 1 for v in med.values())
    per_root = {
        r: {k: [round(a, 3), round(b, 2)] for k, (a, b) in v.items()}
        for r, v in rows.items()
    }
    return Outcome(
        _status(above >= 4, 6 - above >= 4),
        {
            "median_vr_by_class": med,
            "classes_above_1": f"{above} of 6",
            "per_root_vr_z": per_root,
        },
        "median over roots and q = 3, 6, 12 of monthly variance ratios, book start to 2021-12",
    )


@eda_check(
    link="pressure",
    implication="hedgers' positions line up with the roll yield",
    refuted_if="median correlation >= 0 for commodities",
)
def hedgers_pay_carry(ctx):
    comm = ctx.cot["comm"]
    cf = ctx.carry.reindex(ctx.me)
    out = {}
    for r in [x for c in cta.COMMODITY for x in cta.CLASSES[c]]:
        if r in comm:
            j = pd.concat([comm[r], cf[r]], axis=1).dropna()
            if len(j) >= 24:
                out[r] = round(float(j.iloc[:, 0].corr(j.iloc[:, 1])), 3)
    med = float(np.median(list(out.values())))
    return Outcome(
        _status(med < 0, med >= 0),
        {"median_corr": round(med, 3), "n_roots": len(out), "per_root": out},
        "monthly: commercial net % of open interest (legacy COT, used 7 days after the report date) vs the carry forecast",
    )


@eda_check(
    link="trace",
    implication="the roll yield is a slow state",
    refuted_if="most roots below 0.5",
)
def carry_persists(ctx):
    cf = ctx.carry.reindex(ctx.me)
    ac = {
        r: round(float(cf[r].dropna().autocorr(1)), 3)
        for r in cf
        if cf[r].notna().sum() >= 24
    }
    share = float(np.mean([v > 0.5 for v in ac.values()]))
    return Outcome(
        _status(share > 0.5, share < 0.5),
        {"share_above_0.5": round(share, 3), "n_roots": len(ac), "ar1": ac},
        "first-order autocorrelation of the month-end carry forecast",
    )


@eda_check(
    link="trace",
    implication="the book is tradable at our costs",
    refuted_if="cost above 2% a year",
)
def costs_and_turnover(ctx):
    b, k = ctx.books["book"], ctx.k["book"]
    s = ctx.first
    cost = (b.cost.loc[s:] * k.loc[s:]).dropna()
    turn = b.turnover.loc[s:].mul(k.loc[s:], axis=0)
    yrs = len(cost) / 252
    cls = pd.Series(cta.CLASS_OF)[turn.columns]
    by_class = (turn.T.groupby(cls).sum().T.sum() / yrs).round(2).to_dict()
    rate = ctx.d.cost_rate[b.turnover.columns].reindex(b.turnover.index).ffill()
    cost_class = (b.turnover.loc[s:] * rate.loc[s:]).mul(k.loc[s:], axis=0)
    cpy = float(cost.sum() / yrs)
    return Outcome(
        _status(cpy < 0.01, cpy > 0.02),
        {
            "cost_pct_a_year": round(100 * cpy, 3),
            "turnover_notional_a_year": round(float(turn.sum().sum() / yrs), 2),
            "turnover_by_class": by_class,
            "cost_pct_by_class": (100 * cost_class.T.groupby(cls).sum().T.sum() / yrs)
            .round(3)
            .to_dict(),
        },
        "scaled book (10% vol ex ante); tick + IBKR fee per trade, rolls traded twice",
    )


@eda_check(
    link="returns",
    implication="the book diversifies the base book when it falls",
    refuted_if="correlation above +0.3 in R1's down months",
)
def book_vs_r1_down_months(ctx):
    j = pd.concat([ctx.mon["book"].rename("cta"), ctx.r1.rename("r1")], axis=1).dropna()
    dn = j[j["r1"] < 0]

    def cb(x):
        return round(float(x["cta"].corr(x["r1"])), 3), round(
            float(np.polyfit(x["r1"], x["cta"], 1)[0]), 3
        )

    c_all, b_all = cb(j)
    c_dn, b_dn = cb(dn)
    return Outcome(
        _status(c_dn <= 0, c_dn > 0.3),
        {
            "months": len(j),
            "r1_down_months": len(dn),
            "corr_all": c_all,
            "beta_all": b_all,
            "corr_down": c_dn,
            "beta_down": b_dn,
        },
        "monthly, scaled CTA book vs R1 (M-070, G144 saved daily)",
    )


def window(r: pd.Series, a: str, b: str):
    x = r.loc[a:b]
    g = (1 + x).cumprod()
    return float(g.iloc[-1] - 1), float((g / g.cummax().clip(lower=1) - 1).min())


@eda_check(
    link="returns",
    implication="the book earns in equity falls",
    refuted_if="negative in 3 or more of 4",
)
def crisis_windows(ctx):
    out = {
        n: [round(100 * v, 2) for v in window(ctx.scaled["book"], a, b)]
        for n, (a, b) in CRISES.items()
    }
    pos = sum(v[0] > 0 for v in out.values())
    return Outcome(
        _status(pos >= 2, 4 - pos >= 3),
        {
            "return_and_maxdd_pct": out,
            "positive": f"{pos} of 4",
            "first_scaled_day": str(ctx.first.date()),
        },
        "scaled book; window 1 starts on the first day with an ex-ante scale",
    )


@eda_check(
    link="returns",
    implication="unlike the base book, it can be short bonds",
    refuted_if="long through all three",
)
def short_bonds_in_bond_bears(ctx):
    w = ctx.books["book"].weights[cta.CLASSES["bonds"]]
    risk = (w.abs() * ctx.sig[w.columns]).fillna(0)
    short = (risk.where(w < 0, 0).sum(axis=1) / risk.sum(axis=1)).fillna(0)
    contrib = ctx.books["book"].contrib[w.columns].sum(axis=1) * ctx.k["book"]
    out = {}
    for n, (a, b) in BOND_BEARS.items():
        idx = short.loc[a:b].index
        out[n] = {
            "short_share_at_start_plus_42": round(
                float(short.loc[idx[min(42, len(idx) - 1)]]), 3
            ),
            "mean_short_share": round(float(short.loc[a:b].mean()), 3),
            "bond_class_return_pct": round(100 * float(contrib.loc[a:b].sum()), 2),
        }
    mostly = sum(v["short_share_at_start_plus_42"] > 0.5 for v in out.values())
    never = all(v["mean_short_share"] < 0.05 for v in out.values())
    return Outcome(
        _status(mostly >= 2, never),
        {"windows": out, "mostly_short": f"{mostly} of 3"},
        "share of the bond class's risk held short; class contribution to the scaled book",
    )


@eda_check(
    link="failure:trendless",
    implication="ranges weaken the forecasts and the book",
    refuted_if="not lower",
)
def trendless_years(ctx):
    fa = ctx.trend.where(cta.live(ctx.d)).abs().mean(axis=1).loc[ctx.first :]
    by_year = fa.groupby(fa.index.year).mean().round(2)
    ret = (
        ctx.scaled["book"]
        .groupby(ctx.scaled["book"].index.year)
        .apply(lambda x: float((1 + x).prod() - 1))
    )
    weak_f, strong_f = by_year.loc[WEAK].mean(), by_year.loc[STRONG].mean()
    weak_r, strong_r = ret.loc[WEAK].mean(), ret.loc[STRONG].mean()
    ok = weak_f < strong_f and weak_r < strong_r
    return Outcome(
        _status(ok, weak_r >= strong_r),
        {
            "abs_trend_forecast_by_year": by_year.to_dict(),
            "book_return_by_year_pct": (100 * ret).round(2).to_dict(),
            "weak_vs_strong_forecast": [round(weak_f, 2), round(strong_f, 2)],
            "weak_vs_strong_return_pct": [
                round(100 * weak_r, 2),
                round(100 * strong_r, 2),
            ],
        },
        "weak 2011-13, 2016-19; strong 2014-15, 2020-21 (2011 from the first scaled day)",
    )


@eda_check(
    link="failure:vol_spike",
    implication="sharp reversals hurt before the signals flip",
    refuted_if="not lower",
)
def reversals(ctx):
    s = ctx.scaled["book"]
    v = ctx.reg["vol_spike"].reindex(s.index).fillna(0)
    on = v[(v == 1) & (v.shift(1) == 0)].index
    f10 = s[::-1].rolling(10).sum()[::-1].shift(-1)
    after = f10.reindex(on).dropna()
    return Outcome(
        _status(after.mean() < f10.mean(), after.mean() >= f10.mean()),
        {
            "onsets": len(after),
            "mean_10d_after_onset_pct": round(100 * float(after.mean()), 3),
            "mean_10d_all_pct": round(100 * float(f10.mean()), 3),
        },
        "scaled book, sum of the next 10 sessions",
    )


@eda_check(
    link="failure:crowding",
    implication="crowded positions exit together",
    refuted_if="not lower",
)
def crowding(ctx):
    nc = ctx.cot["noncomm"]
    w = ctx.books["book"].weights.reindex(ctx.me)
    c = (ctx.books["book"].contrib.mul(ctx.k["book"], axis=0)).loc[ctx.first :]
    cm = c.groupby(c.index.to_period("M")).sum()
    cm.index = cm.index.to_timestamp("M")
    corr, rows = {}, []
    for r in nc.columns:
        if r not in w:
            continue
        j = pd.concat([nc[r], w[r]], axis=1).dropna()
        if len(j) >= 24:
            corr[r] = round(float(j.iloc[:, 0].corr(j.iloc[:, 1])), 3)
        ch = nc[r].diff()
        ch.index = ch.index.to_period("M").to_timestamp("M")
        rows.append(pd.DataFrame({"chg": ch, "ret": cm[r].reindex(ch.index)}).dropna())
    p = pd.concat(rows)
    cut = p["chg"].quantile(0.10)
    exit_m, other = (
        p.loc[p["chg"] <= cut, "ret"].mean(),
        p.loc[p["chg"] > cut, "ret"].mean(),
    )
    return Outcome(
        _status(exit_m < other, exit_m >= other),
        {
            "median_corr_noncomm_vs_book_weight": round(
                float(np.median(list(corr.values()))), 3
            ),
            "n_roots": len(corr),
            "mean_root_month_contrib_bp_when_crowd_exits": round(
                1e4 * float(exit_m), 2
            ),
            "mean_root_month_contrib_bp_other": round(1e4 * float(other), 2),
            "root_months": len(p),
        },
        "legacy COT non-commercial net % OI; exits = bottom decile of monthly changes, pooled over roots",
    )


def on_off(r: pd.Series, flag: pd.Series):
    f = flag.reindex(r.index).fillna(0)
    return (
        252 * float(r[f == 1].mean()),
        252 * float(r[f == 0].mean()),
        int((f == 1).sum()),
    )


@eda_check(
    link="failure:high_vol",
    implication="carry unwinds in risk-off",
    refuted_if="not lower",
)
def carry_crash(ctx):
    on, off, n = on_off(ctx.scaled["carry"], ctx.reg["high_vol"])
    return Outcome(
        _status(on < 0, on >= off),
        {
            "annualised_on_pct": round(100 * on, 2),
            "annualised_off_pct": round(100 * off, 2),
            "days_on": n,
        },
        "carry-only variant, scaled",
    )


@eda_check(
    link="failure:bear_rebound",
    implication="the trend is still short when stocks rebound",
    refuted_if="not lower",
)
def bear_rebound(ctx):
    eq = ctx.books["book"].contrib[cta.CLASSES["equity"]].sum(axis=1) * ctx.k["book"]
    on, off, n = on_off(eq.loc[ctx.first :].dropna(), ctx.reg["bear_rebound"])
    return Outcome(
        _status(on < 0, on >= off),
        {
            "annualised_on_pct": round(100 * on, 2),
            "annualised_off_pct": round(100 * off, 2),
            "days_on": n,
        },
        "equity class contribution to the scaled book",
    )
