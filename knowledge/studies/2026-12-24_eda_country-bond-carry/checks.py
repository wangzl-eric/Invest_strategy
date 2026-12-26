"""IDEA-098 EDA: the card's own analyses (design §3a), one @eda_check per row of eda_plan.md §2.

2026-12-24, exploration agent (G288). Plan committed before any data (663c0dfd). Monthly average yields of eight countries
(OECD through FRED) and the US from daily Treasury yields since 1993 (1970-1992 are reserved, RES-001); bond futures of
pysystemtrade as weekly prices to 2010-05-31 only (SL-001). Nothing after reference month 2025-08 is read.

No return after a month is computed here by the slope known at that month (that is look P7-1, run once by run_looks.py). Returns
of single countries stop at 2021-12. Months are the month a number is ABOUT; it is known around the 15th of the next one.
"""

from __future__ import annotations

import json
from itertools import combinations
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda import explore_nb as nb
from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import check_clock, load_fred, load_regimes
from knowledge.shared.eda.panels import beta_hac, rank_persistence
from knowledge.shared.eda.stats import mean_nw, row_spearman

HERE = Path(__file__).resolve().parent
FOREIGN = ["AU", "CA", "CH", "DE", "FR", "GB", "JP", "SE"]
ALL = sorted(FOREIGN + ["US"])
# found in the first run (post hoc): the ten-year yields of CH and JP are month-end readings, the other seven are averages
AVG = ["AU", "CA", "DE", "FR", "GB", "SE", "US"]
START = pd.Period("1986-12", "M")  # first month with six countries
TRAIN = pd.Period("2021-12", "M")
LAST = pd.Period("2025-08", "M")
LAG = 45  # days from the first of the month to availability, as stored in the lake
BOOK_D = 8.0  # results in percent are for a leg with a duration of eight years
BAD = {("IR3TIB01AUM156N", "1969-11"), ("SPASTT01FRM661N", "1982-03")}
FUT = {"US": "US10", "GB": "GILT", "CA": "CAD10", "JP": "JGB", "DE": "BUND"}
PST_END = "2010-05-31"
REG = ["rates_rising", "vol_spike", "high_vol", "dollar_rally", "equity_drawdown", "high_inflation", "hiking_cycle"]  # fmt: skip


def _f(x, k=2):
    return None if x is None or not np.isfinite(x) else round(float(x), k)


def par_duration(y, n=10):
    """Modified duration of an n-year par bond at yield y (percent), semi-annual coupons."""
    v = y.astype(float) / 100.0
    d = (1.0 - (1.0 + v / 2.0) ** (-2.0 * n)) / v
    return d.mask(v.abs() < 1e-6, float(n)).where(v.notna())


def bill_bond_yield(d):
    """Discount rate of a 91-day bill (percent, 360 days) as a yield on the money paid (percent, 365 days)."""
    return 100.0 * 365.0 * (d / 100.0) / (360.0 - 91.0 * (d / 100.0))


def oecd(prefix, suffix, clock, start):
    """Monthly series of the eight countries by the month they are about."""
    ids = {c: f"{prefix}{c}{suffix}" for c in FOREIGN}
    v = load_fred(list(ids.values()), start=start, clock=clock)
    out = {}
    for c, sid in ids.items():
        s = v[sid].dropna()
        s.index = (s.index - pd.Timedelta(days=LAG)).to_period("M")
        for bad_id, month in BAD:
            if bad_id == sid:
                s = s.drop(pd.Period(month, "M"), errors="ignore")
        out[c] = s
    f = pd.DataFrame(out).sort_index()
    return f.reindex(pd.period_range(f.index[0], f.index[-1], freq="M"))


def pst_weekly(inst: str) -> pd.DataFrame:
    """Last price of each week, 1993-01 to 2010-05 only: back-adjusted, held contract, and the second contract."""
    from core.paths import shared_path

    root = Path(shared_path("data_lake/clean/pysystemtrade/futures_chain/pst/native"))
    adj = pd.read_parquet(root / f"table=adjusted/instrument={inst}")
    mul = pd.read_parquet(root / f"table=multiple/instrument={inst}")
    a = adj.groupby("session_date")["price"].last().rename("adj")
    m = mul.groupby("session_date")[
        ["price", "carry", "price_contract", "carry_contract"]
    ].last()
    df = pd.concat([a, m], axis=1)
    df.index = pd.DatetimeIndex(df.index)
    df = df[(df.index >= "1993-01-01") & (df.index <= PST_END)].dropna(
        subset=["adj", "price"]
    )
    df["day"] = df.index
    wk = df.groupby(df.index.to_period("W-FRI")).last()
    wk.index = pd.DatetimeIndex(wk.pop("day"))
    return wk


def months_between(a: pd.Series, b: pd.Series) -> pd.Series:
    """Months from contract a to contract b, both written YYYYMM..."""
    ya, yb = a.astype(str).str[:6].astype(float), b.astype(str).str[:6].astype(float)
    return (yb // 100 - ya // 100) * 12 + (yb % 100 - ya % 100)


def rel(f: pd.DataFrame) -> pd.DataFrame:
    """Each country minus the mean of the countries present that month."""
    return f.sub(f.mean(axis=1), axis=0)


def rel_change(f: pd.DataFrame, k: int) -> pd.DataFrame:
    """Change over k months minus the mean change of the countries present at both ends."""
    return rel(f - f.shift(k))


def ends(slope: pd.DataFrame):
    """Steepest and flattest third (True / False), a third of the countries present rounded down."""
    n = slope.notna().sum(axis=1) // 3
    hi = slope.rank(axis=1, ascending=False, method="first").le(n, axis=0)
    lo = slope.rank(axis=1, ascending=True, method="first").le(n, axis=0)
    return hi & slope.notna(), lo & slope.notna()


def gap(slope: pd.DataFrame, value=None) -> pd.Series:
    """Mean of ``value`` (default the slope itself) in the steepest third minus the flattest third, SAME month."""
    v = slope if value is None else value
    hi, lo = ends(slope)
    return v.where(hi).mean(axis=1) - v.where(lo).mean(axis=1)


def month_share(state: pd.Series) -> pd.Series:
    """A month is in a state when more than half of its sessions are."""
    s = state.dropna()
    return s.groupby(s.index.to_period("M")).mean() > 0.5


def build_context(clock=None):
    clock = check_clock(clock)
    end = str(clock.date())
    y10 = oecd("IRLTLT01", "M156N", clock, "1955-01-01")
    s3 = oecd("IR3TIB01", "M156N", clock, "1956-01-01")
    eq = oecd("SPASTT01", "M661N", clock, "1986-11-01")
    us = pd.DataFrame({k: nb.fred(k, "1993-01-01", end) for k in ("DGS10", "DGS5", "DTB3")})  # fmt: skip
    us["bill"] = bill_bond_yield(us["DTB3"])
    um = us.groupby(us.index.to_period("M")).mean()
    y10["US"], s3["US"] = um["DGS10"], um["bill"]
    y10, s3 = y10[ALL].loc[:LAST], s3[ALL].reindex(y10.index).loc[:LAST]
    slope = y10 - s3
    dur = par_duration(y10)
    dy = y10.diff()
    q = slope.shift(1) / (12.0 * dur.shift(1)) - dy  # points of yield, one month
    r = q * dur.shift(1)  # percent, the ten-year bond itself above its own cash rate
    sl = slope.loc[START:]
    use = sl.notna() & q.loc[START:].notna()
    qq = q.loc[START:].where(use)
    x = rel(qq)
    x7 = rel(qq[AVG])
    stock = np.log(eq).diff().mean(axis=1).loc[START:] * 100
    reg = load_regimes(REG, start="1993-01-01", clock=clock)
    states = pd.DataFrame({c: month_share(reg[c]) for c in reg}).loc[:LAST]
    known = pd.DataFrame({c: reg[c].groupby(reg.index.to_period("M")).count() > 10 for c in reg}).loc[:LAST]  # fmt: skip
    states = states.astype("boolean").where(known)
    baa = nb.fred("BAA10Y", "1993-01-01", end)
    return SimpleNamespace(
        clock=clock, y10=y10, s3=s3, eq=eq.loc[:LAST], us=us, slope=slope, sl=sl, dur=dur, dy=dy, q=q, r=r, x=x, x7=x7,
        stock=stock.loc[:LAST], states=states, baa=baa.groupby(baa.index.to_period("M")).mean().loc[:LAST],
        fut={c: pst_weekly(i) for c, i in FUT.items()},
    )  # fmt: skip


# ------------------------------------------------------------------------------------------------ pieces used twice
def average_too_smooth(ctx, last=TRAIN) -> dict:
    """Volatility of the US 10-year's monthly change: month-end days against monthly averages."""
    d = ctx.us["DGS10"].dropna()
    g = d.groupby(d.index.to_period("M"))
    a, e = g.mean().diff().loc[:last].dropna(), g.last().diff().loc[:last].dropna()
    return {
        "sd_month_end": _f(e.std(), 3),
        "sd_average": _f(a.std(), 3),
        "ratio": float(e.std() / a.std()),
        "acf1_month_end": _f(e.autocorr(1)),
        "acf1_average": _f(a.autocorr(1)),
        "n": len(a),
    }


def all_splits(x: pd.DataFrame) -> dict:
    """Every way to put a third of the countries against another third: volatility a year, percent, at 8 years' duration.

    An exact count over all splits, no draw and no use of the slope."""
    d = x.dropna()
    cols = list(d.columns)
    k = len(cols) // 3
    cov = d.cov().to_numpy()
    vols = []
    for a in combinations(range(len(cols)), k):
        rest = [i for i in range(len(cols)) if i not in a]
        for b in combinations(rest, k):
            w = np.zeros(len(cols))
            w[list(a)], w[list(b)] = 1.0 / k, -1.0 / k
            vols.append(np.sqrt(w @ cov @ w * 12) * BOOK_D)
    v = np.array(vols)
    return {
        "splits": len(v),
        "mean": v.mean(),
        "low": v.min(),
        "high": v.max(),
        "months": len(d),
    }


def common_share(dy: pd.DataFrame) -> float:
    d = dy.dropna()
    return 1.0 - rel(d).var().sum() / d.var().sum()


def fut_month(ctx, c: str) -> pd.DataFrame:
    """Futures of one country by month: average of the week-end prices, as a return, beside the approximation."""
    w = ctx.fut[c]
    g = w.groupby(w.index.to_period("M"))
    adj, raw = g["adj"].mean(), g["price"].mean()
    out = pd.DataFrame(
        {
            "fut": 100 * adj.diff() / raw.shift(1),
            "approx": ctx.r[c],
            "q": ctx.q[c],
            "dy": ctx.dy[c],
        }
    )
    if c == "US":
        d = ctx.us[["DGS10", "bill"]].dropna()
        d = d.reindex(w.index.intersection(d.index))
        m = d.groupby(d.index.to_period("M")).mean()
        du = par_duration(m["DGS10"]).shift(1)
        out["q_same"] = (m["DGS10"] - m["bill"]).shift(1) / 12 / du - m["DGS10"].diff()
        out["approx_same"] = out["q_same"] * du
    first = w.index[0].to_period("M") + 1
    # the first month of a contract may be a part month: start with the second full one
    return out.loc[first + 1 :].dropna(subset=["fut", "approx"])


# ---------------------------------------------------------------------------------------------------------- the chain
@eda_check(
    link="who",
    implication="local money does not close the gaps between the curves",
    refuted_if="the median gap between the steepest and the flattest third is below 0.75 points",
)
def slopes_differ(ctx):
    g = gap(ctx.sl)
    a, b = g.loc[:TRAIN], g.loc[TRAIN + 1 :]
    n = {"median_to_2021": _f(a.median()), "mean_to_2021": _f(a.mean()), "months": len(a), "share_above_1": _f((a > 1).mean()),
         "low": _f(a.min()), "low_month": str(a.idxmin()), "high": _f(a.max()), "high_month": str(a.idxmax()),
         "median_2022_25": _f(b.median())}  # fmt: skip
    return Outcome("holds" if a.median() >= 0.75 else "refuted", n, "points of yield")


def slope_parts(ctx, last=TRAIN, k=12) -> pd.DataFrame:
    """12-month change of the relative slope: how much is the short rate, how much the 10-year (shares sum to 1)."""
    y, s = rel_change(ctx.y10.where(ctx.slope.notna()), k), rel_change(
        ctx.s3.where(ctx.slope.notna()), k
    )
    y, s = y.loc[START:last], s.loc[START:last]
    z = y - s
    rows = {}
    for c in list(ALL) + ["all"]:
        a = (
            pd.concat(
                [z[c], y[c], -s[c]]
                if c != "all"
                else [z.stack(), y.stack(), -s.stack()],
                axis=1,
            )
            .dropna()
            .to_numpy()
        )
        a = a - (a.mean(axis=0) if c != "all" else 0)
        v = (a[:, 0] ** 2).mean()
        rows[c] = {
            "short_rate": (a[:, 0] * a[:, 2]).mean() / v,
            "ten_year": (a[:, 0] * a[:, 1]).mean() / v,
            "corr_short": np.corrcoef(a[:, 0], -a[:, 2])[0, 1],
            "ten_per_short": (a[:, 1] * -a[:, 2]).mean() / (a[:, 2] ** 2).mean(),
            "sd_change": np.sqrt(v),
            "n": len(a),
        }
    return pd.DataFrame(rows).T


@eda_check(
    link="pressure",
    implication="a country moves up the ranking because its own short rate fell",
    refuted_if="the short rate explains less than half of the 12-month change in relative slopes",
)
def own_central_bank(ctx):
    p = slope_parts(ctx)
    n = {
        "share_short_rate": _f(p.loc["all", "short_rate"]),
        "share_ten_year": _f(p.loc["all", "ten_year"]),
        "corr_slope_own_short_rate": _f(p.loc["all", "corr_short"]),
        "by_country": {c: _f(p.loc[c, "short_rate"]) for c in ALL},
        "country_months": int(p.loc["all", "n"]),
    }
    return Outcome(
        "holds" if n["share_short_rate"] >= 0.5 else "refuted",
        n,
        "relative to the mean of the countries",
    )


def fixed_share(slope: pd.DataFrame) -> float:
    """Share of the variance of the ranks that is each country's own average rank."""
    r = slope.rank(axis=1, pct=True)
    r = r.sub(r.mean(axis=1), axis=0).stack()
    m = r.groupby(level=1).transform("mean")
    return float((m**2).sum() / (r**2).sum())


@eda_check(
    link="trace",
    implication="a ranking lasts for months and still turns over",
    refuted_if="rank correlation below 0.8 after 1 month or above 0.8 after 12, or fixed averages explain over half",
)
def ranks_last_and_turn(ctx):
    s = ctx.sl.loc[:TRAIN]
    p = rank_persistence(s, lags=(1, 3, 6, 12, 24, 36))["mean_rank_corr"]
    fx = fixed_share(s)
    ok = p[1] >= 0.8 and p[12] <= 0.8 and fx <= 0.5
    n = {
        "rank_corr": {f"{k}m": _f(v) for k, v in p.items()},
        "fixed_average_share": _f(fx),
    }
    return Outcome("holds" if ok else "refuted", n)


def stays(ctx, last=TRAIN) -> pd.DataFrame:
    """Per country: share of its months at each end, average place (1 = steepest), longest stay at one end."""
    s = ctx.sl.loc[:last]
    hi, lo = ends(s)
    rows = {}
    for c in ALL:
        on = s[c].notna()

        def longest(f):
            best, run, end = 0, 0, None
            for m, v in f[c][on].items():
                run = run + 1 if v else 0
                if run > best:
                    best, end = run, m
            return best, end

        lh, eh = longest(hi)
        ll, el = longest(lo)
        pct = s.rank(axis=1, ascending=False, pct=True)[c][on]
        rows[c] = {
            "months": int(on.sum()),
            "steep": hi[c][on].mean(),
            "flat": lo[c][on].mean(),
            "place": pct.mean(),
            "longest_steep": lh,
            "steep_until": str(eh) if eh is not None else "",
            "longest_flat": ll,
            "flat_until": str(el) if el is not None else "",
            "mean_slope": s[c].mean(),
            "inverted": (s[c][on] < 0).mean(),
        }
    return pd.DataFrame(rows).T


@eda_check(
    link="trace",
    implication="the steep end is not one or two countries",
    refuted_if="two or more countries spend over 70% of their months at the same end",
)
def not_one_country(ctx):
    t = stays(ctx)
    n_hi, n_lo = int((t["steep"] > 0.7).sum()), int((t["flat"] > 0.7).sum())
    n = {
        "share_steep": {c: _f(v) for c, v in t["steep"].items()},
        "share_flat": {c: _f(v) for c, v in t["flat"].items()},
        "longest_steep_months": {c: int(v) for c, v in t["longest_steep"].items()},
    }
    return Outcome("refuted" if max(n_hi, n_lo) >= 2 else "holds", n)


PERIODS = {
    "1986-12..1992": ("1986-12", "1992-12"), "1993..1998": ("1993-01", "1998-12"), "1999..2007": ("1999-01", "2007-12"),
    "2008..2010": ("2008-01", "2010-12"), "2011..2012": ("2011-01", "2012-12"), "2013..2021": ("2013-01", "2021-12"),
    "2022..2025-08": ("2022-01", "2025-08"),
}  # fmt: skip


@eda_check(
    link="trace",
    implication="the gap is not a euro-crisis event",
    refuted_if="median gap outside 2011-12 below 0.75, or the 2011-12 gap more than twice the rest",
)
def not_2011_12(ctx):
    g = gap(ctx.sl)
    med = {k: _f(g.loc[a:b].median()) for k, (a, b) in PERIODS.items()}
    tr = g.loc[:TRAIN]
    out = tr[~((tr.index >= "2011-01") & (tr.index <= "2012-12"))].median()
    e = g.loc["2011-01":"2012-12"].median()
    place = ctx.sl["FR"].loc["2011-01":"2012-12"]
    rk = ctx.sl.rank(axis=1, ascending=False)["FR"].loc[place.index]
    n = {
        "median_by_period": med,
        "outside": _f(out),
        "in_2011_12": _f(e),
        "france_place_of_nine": [_f(rk.min(), 0), _f(rk.max(), 0)],
    }
    return Outcome("refuted" if out < 0.75 or e > 2 * out else "holds", n)


@eda_check(
    link="returns",
    implication="after duration is out enough is left for a position",
    refuted_if="a neutral book needs a gross size above 10 times capital for 10% volatility",
)
def remainder_is_big_enough(ctx):
    nine = ctx.dy.loc["2002-05":TRAIN]
    six = ctx.dy.loc[START + 1 : TRAIN, ["AU", "CA", "DE", "FR", "GB", "SE"]]
    sm = average_too_smooth(ctx)
    v = all_splits(nine)
    v6 = all_splits(six)
    vol = v["mean"] * sm["ratio"]
    gross = 2 * 10.0 / vol
    n = {
        "common_share_nine_2002_21": _f(common_share(nine)),
        "common_share_six_1987_2021": _f(common_share(six)),
        "splits": v["splits"],
        "vol_pct_averages": _f(v["mean"]),
        "smoothing_ratio": _f(sm["ratio"]),
        "vol_pct_corrected": _f(vol),
        "vol_pct_six_1987_2021": _f(v6["mean"] * sm["ratio"]),
        "gross_for_10pct": _f(gross, 1),
        "gross_range": [
            _f(20 / (v["high"] * sm["ratio"]), 1),
            _f(20 / (v["low"] * sm["ratio"]), 1),
        ],
    }
    return Outcome(
        "holds" if gross <= 10 else "refuted",
        n,
        "bond notional of 8 years' duration, both sides",
    )


def approx_table(ctx):
    """Futures against the approximation: single countries, then differences between two countries."""
    f = {c: fut_month(ctx, c) for c in FUT}
    single, eff = {}, {}
    for c, d in f.items():
        b = beta_hac(d["fut"], -d["dy"])
        eff[c] = b["beta"]
        single[c] = {
            "from": str(d.index[0]),
            "months": len(d),
            "corr": d["fut"].corr(d["approx"]),
            "vol_fut": d["fut"].std() * 12**0.5,
            "vol_approx": d["approx"].std() * 12**0.5,
            "duration_fut": b["beta"],
            "duration_par": float(ctx.dur[c].reindex(d.index).mean()),
            "corr_same_days": (
                d["fut"].corr(d["approx_same"]) if "approx_same" in d else np.nan
            ),
        }
    pairs = {}
    for a, b in combinations(FUT, 2):
        idx = f[a].index.intersection(f[b].index)
        df = f[a]["fut"][idx] / eff[a] - f[b]["fut"][idx] / eff[b]
        dq = f[a]["q"][idx] - f[b]["q"][idx]
        raw_f, raw_q = (
            f[a]["fut"][idx] - f[b]["fut"][idx],
            f[a]["approx"][idx] - f[b]["approx"][idx],
        )
        pairs[f"{a}-{b}"] = {
            "months": len(idx),
            "corr": df.corr(dq),
            "corr_unscaled": raw_f.corr(raw_q),
            "vol_fut": df.std() * 12**0.5 * BOOK_D,
            "vol_approx": dq.std() * 12**0.5 * BOOK_D,
        }
    return pd.DataFrame(single).T, pd.DataFrame(pairs).T, f


@eda_check(
    link="returns",
    implication="the return built from yields is the return of the futures",
    refuted_if="correlation of the country differences below 0.7, or size off by more than 30%",
)
def approximation_matches_futures(ctx):
    s, p, _ = approx_table(ctx)
    long = p[p["months"] >= 60]
    size = (s["vol_fut"] / s["vol_approx"]).astype(float)
    n = {
        "corr_single": {c: _f(v) for c, v in s["corr"].items()},
        "us_corr_same_week_ends": _f(s.loc["US", "corr_same_days"]),
        "corr_differences": {c: _f(v) for c, v in p["corr"].items()},
        "months": {c: int(v) for c, v in p["months"].items()},
        "size_ratio_single": {c: _f(v) for c, v in size.items()},
        "size_ratio_differences": {
            c: _f(v) for c, v in (p["vol_fut"] / p["vol_approx"]).items()
        },
    }
    bad = (
        long["corr"].min() < 0.7
        or ((long["vol_fut"] / long["vol_approx"]) - 1).abs().max() > 0.3
    )
    return Outcome(
        "refuted" if bad else "holds",
        n,
        "verdict on pairs with 60 months or more, each future per unit of its own duration",
    )


def futures_carry(ctx) -> dict:
    """Annualised gap between the two listed contracts (percent), monthly mean of week-ends, beside the slope."""
    out = {}
    for c, w in ctx.fut.items():
        d = w.dropna(subset=["carry", "price_contract", "carry_contract"])
        k = months_between(d["price_contract"], d["carry_contract"])
        d, k = d[k != 0], k[k != 0]
        # the nearer contract costs more when the curve is steep: near minus far, per year, in percent
        ann = 100 * (d["price"] - d["carry"]) / d["price"] * 12.0 / k
        m = ann.groupby(ann.index.to_period("M")).median()
        cc = pd.DataFrame({"futures": m, "slope": ctx.slope[c]}).dropna()
        out[c] = cc
    return out


def stale_share(ctx, c: str) -> float:
    """Share of weeks in which the second contract shows exactly last week's price (same contract)."""
    w = ctx.fut[c].dropna(subset=["carry", "carry_contract"])
    same = w["carry_contract"].eq(w["carry_contract"].shift(1))
    return float((w["carry"].diff().abs() < 1e-9)[same].mean())


@eda_check(
    link="returns",
    implication="the slope says what the futures curve says",
    refuted_if="correlation below 0.6 in two or more countries with five years of data",
)
def slope_is_futures_carry(ctx):
    fc = futures_carry(ctx)
    t = {
        c: {
            "corr": _f(d["futures"].corr(d["slope"])),
            "months": len(d),
            "median_futures": _f(d["futures"].median()),
            "median_slope": _f(d["slope"].median()),
        }
        for c, d in fc.items()
    }
    for c, d in fc.items():  # added after the run: why the monthly numbers disagree
        yr = d.groupby(d.index.year).median()
        t[c]["corr_year_medians_post_hoc"] = _f(yr["futures"].corr(yr["slope"]))
        t[c]["weeks_second_price_unchanged_post_hoc"] = _f(stale_share(ctx, c))
    low = [c for c, v in t.items() if v["months"] >= 60 and v["corr"] < 0.6]
    return Outcome(
        "refuted" if len(low) >= 2 else "holds",
        t,
        "below 0.6: " + (", ".join(low) or "none"),
    )


SAME = "2002-04"  # first month with all nine: size, carry and cost are read on the same months


def turnover(ctx, cols=None) -> dict:
    """Money that changes hands in a third-against-third book of equal legs, gross size 2 (one each side)."""
    s = ctx.sl.loc[SAME:TRAIN, cols or ALL]
    hi, lo = ends(s)
    w = hi.astype(float).div(hi.sum(axis=1), axis=0) - lo.astype(float).div(
        lo.sum(axis=1), axis=0
    )
    ch = w.diff().abs().sum(axis=1).iloc[1:]
    moved = (hi.astype(int).diff() == 1).sum(axis=1).iloc[1:] + (
        lo.astype(int).diff() == 1
    ).sum(axis=1).iloc[1:]
    return {
        "one_way_a_year": float(ch.mean() * 12),
        "places_changed_a_month": float(moved.mean()),
        "months_no_change": float((ch < 1e-9).mean()),
    }


STEP_BP = {"low": 1.5, "high": 4.0}  # one price step in basis points of the notional


def neutral_size(ctx, cols, start="2002-05", last=TRAIN) -> dict:
    """Volatility of a third against a third over every split, corrected for averaging, and the gross size for 10%."""
    d = ctx.dy.loc[start:last, cols]
    v, k = all_splits(d), average_too_smooth(ctx)["ratio"]
    return {
        "common": common_share(d),
        "vol": v["mean"] * k,
        "gross": 20.0 / (v["mean"] * k),
        "gross_low": 20.0 / (v["high"] * k),
        "gross_high": 20.0 / (v["low"] * k),
        "splits": v["splits"],
        "months": v["months"],
    }


def cost_table(ctx, cols=None) -> dict:
    cols = cols or ALL
    size = neutral_size(ctx, cols)["gross"]
    s = ctx.sl.loc[SAME:TRAIN, cols]
    c = gap(s, s.div(ctx.dur.loc[s.index, cols]) * BOOK_D)
    t = turnover(ctx, cols)
    carry = float(c.median()) * size / 2
    out = {
        "gross": size,
        "carry_median_pct": carry,
        "carry_q25": float(c.quantile(0.25)) * size / 2,
        "carry_q75": float(c.quantile(0.75)) * size / 2,
        **t,
    }
    for k, bp in STEP_BP.items():
        trade = t["one_way_a_year"] * bp / 2 / 100 * size / 2
        roll = 4 * bp / 100 * size
        out[f"cost_{k}"] = trade + roll
        out[f"trade_{k}"], out[f"roll_{k}"] = trade, roll
    return out


@eda_check(
    link="returns",
    implication="carry collected at 10% volatility is well above what trading costs",
    refuted_if="cost above half of the carry",
)
def carry_above_cost(ctx):
    t = cost_table(ctx)
    n = {k: _f(v) for k, v in t.items()}
    return Outcome(
        "refuted" if t["cost_high"] > 0.5 * t["carry_median_pct"] else "holds",
        n,
        "percent of capital a year at 10% volatility, 2002-04 to 2021-12; the carry is what is collected if no yield moves",
    )


def stock_frames(ctx, last=LAST, x=None):
    """Same-month frames: remainder in percent at eight years' duration, stocks, the US 10-year's return."""
    x = (ctx.x if x is None else x).loc[:last] * BOOK_D
    st = ctx.stock.reindex(x.index)
    us = ctx.r["US"].reindex(x.index)
    return x, st, us


@eda_check(
    link="returns",
    implication="the remainder does not lose when stocks lose",
    refuted_if="stocks explain more than a quarter of the remainder's variance in most countries",
)
def not_stocks_in_disguise(ctx):
    x, st, us = stock_frames(ctx, TRAIN)
    b = {
        c: beta_hac(x[c].dropna(), st.reindex(x[c].dropna().index).dropna())
        for c in ALL
    }
    worst = st <= st.quantile(0.10)
    both = (st < 0) & (us < 0)
    n = {
        "beta": {c: _f(v["beta"], 3) for c, v in b.items()},
        "t": {c: _f(v["t"], 1) for c, v in b.items()},
        "r2": {c: _f(v["r2"], 3) for c, v in b.items()},
        "worst_tenth_months": int(worst.sum()),
        "mean_in_worst_tenth_pct": {c: _f(x[c][worst].mean()) for c in ALL},
        "both_fell_months": int(both.sum()),
        "mean_when_both_fell_pct": {c: _f(x[c][both].mean()) for c in ALL},
    }
    many = sum(v["r2"] > 0.25 for v in b.values()) > len(ALL) / 2
    return Outcome("refuted" if many else "holds", n, "same month, no slope used")


# --------------------------------------------------------------------------------------------------- failure conditions
def spread_x(ctx, x=None) -> pd.Series:
    """How far the countries' duration-neutral returns lie apart in a month (standard deviation, percent)."""
    return ((ctx.x if x is None else x) * BOOK_D).std(axis=1)


@eda_check(
    link="failure:rates_rising",
    implication="a world rate shock moves the countries apart",
    refuted_if="the spread across countries is not wider in the worst tenth of rate months",
)
def rate_shock_splits(ctx):
    sp, dm = spread_x(ctx), ctx.dy.loc[START:].where(ctx.x.notna()).mean(axis=1)
    sp, dm = sp.loc[START + 1 : TRAIN], dm.loc[START + 1 : TRAIN]
    up, down = dm >= dm.quantile(0.9), dm <= dm.quantile(0.1)
    x = ctx.dy.loc[START + 1 : TRAIN]
    beta = {}
    for c in ALL:
        rest = x.drop(columns=c).mean(axis=1)
        b = beta_hac(x[c].dropna(), rest.reindex(x[c].dropna().index))
        beta[c] = _f(b["beta"])
    st = ctx.states["rates_rising"].reindex(sp.index)
    n = {
        "spread_in_worst_tenth": _f(sp[up].mean()),
        "spread_other_months": _f(sp[~up & ~down].mean()),
        "spread_in_best_tenth": _f(sp[down].mean()),
        "months": int(up.sum()),
        "spread_in_state": _f(sp[st.fillna(False).astype(bool)].mean()),
        "spread_out_of_state": _f(sp[(~st).fillna(False).astype(bool)].mean()),
        "beta_on_the_others": beta,
    }
    return Outcome("holds" if sp[up].mean() > sp[~up & ~down].mean() else "refuted", n, "percent a month at 8 years")  # fmt: skip


@eda_check(
    link="failure:dollar_rally",
    implication="in dollar rallies foreign bonds fall against Treasuries together",
    refuted_if="foreign minus US is not lower than in other months",
)
def dollar_rally_hits_foreign(ctx):
    q = ctx.q.loc["2006-07":TRAIN] * BOOK_D
    d = q[FOREIGN].mean(axis=1) - q["US"]
    st = ctx.states["dollar_rally"].reindex(d.index).dropna().astype(bool)
    d = d[st.index]
    n = {
        "in_state": _f(d[st].mean()),
        "months": int(st.sum()),
        "other": _f(d[~st].mean()),
        "share_negative_in_state": _f((d[st] < 0).mean()),
        "share_negative_other": _f((d[~st] < 0).mean()),
    }
    return Outcome(
        "holds" if d[st].mean() < d[~st].mean() else "refuted",
        n,
        "percent a month at 8 years, same month, local currency",
    )


def mean_pair_corr(d: pd.DataFrame) -> float:
    c = d.corr().to_numpy()
    return float(c[np.triu_indices_from(c, 1)].mean())


@eda_check(
    link="failure:vol_spike",
    implication="in volatility spikes the bond markets move as one",
    refuted_if="mean correlation across pairs not higher in the state",
)
def vol_spike_synchronises(ctx):
    d = ctx.dy.loc["1993-02":TRAIN]
    n = {}
    for name in ("vol_spike", "high_vol"):
        st = ctx.states[name].reindex(d.index).dropna().astype(bool)
        e = d.loc[st.index]
        n[name] = {
            "in_state": _f(mean_pair_corr(e[st])),
            "other": _f(mean_pair_corr(e[~st])),
            "months": int(st.sum()),
        }
    v = n["vol_spike"]
    return Outcome(
        "holds" if v["in_state"] > v["other"] else "refuted",
        n,
        "a month counts when more than half of its sessions are in the state",
    )


@eda_check(
    link="failure:euro default risk",
    implication="taking duration out does not cover default risk inside the euro",
    refuted_if="France's worst three months against Germany in 2011-12 no larger than those of other years",
)
def euro_split_uncovered(ctx):
    d = (ctx.q["FR"] - ctx.q["DE"]).loc["1999-01":TRAIN] * BOOK_D
    in12 = (d.index >= "2011-01") & (d.index <= "2012-12")
    a, b = d[in12].nsmallest(3), d[~in12].nsmallest(3)
    g = (ctx.y10["FR"] - ctx.y10["DE"]).loc["1999-01":]
    n = {
        "worst3_2011_12": {str(k): _f(v) for k, v in a.items()},
        "worst3_other": {str(k): _f(v) for k, v in b.items()},
        "usual_month_sd": _f(d[~in12].std()),
        "yield_gap_median_1999_2007": _f(g.loc["1999-01":"2007-12"].median()),
        "yield_gap_high": _f(g.loc["2010-01":"2013-12"].max()),
        "high_month": str(g.loc["2010-01":"2013-12"].idxmax()),
    }
    return Outcome(
        "holds" if a.mean() < b.mean() else "refuted",
        n,
        "percent a month at 8 years; Italy and Spain are not in the lake",
    )


# ------------------------------------------------------------------------------- added after the first run (post hoc)
def month_end_test(ctx) -> dict:
    """Is a yield series an average of the month or its last day? Two tells, both without the slope.

    An average moves with last month's change (about 0.25 by construction), a month-end reading does not; and a month-end
    change goes with the NEXT change of an averaged US yield more than an averaged one does.
    """
    us = ctx.us["DGS10"].dropna()
    g = us.groupby(us.index.to_period("M"))
    avg, end = g.mean().diff(), g.last().diff()
    out = {}
    for c in ALL:
        d = ctx.dy[c].loc["2008-01":TRAIN]
        out[c] = {
            "own_lag": _f(d.autocorr(1)),
            "us_average": _f(d.corr(avg)),
            "us_month_end": _f(d.corr(end)),
            "us_next_minus_previous": _f(d.corr(avg.shift(-1)) - d.corr(avg.shift(1))),
        }
    for c, w in ctx.fut.items():
        h = w.groupby(w.index.to_period("M"))
        a = 100 * h["adj"].mean().diff() / h["price"].mean().shift(1)
        e = 100 * h["adj"].last().diff() / h["price"].last().shift(1)
        r = ctx.r[c].loc[w.index[0].to_period("M") + 2 : pd.Period(PST_END, "M")]
        out[c]["future_average"], out[c]["future_last_week"] = _f(a.corr(r)), _f(
            e.corr(r)
        )
    d = (end - avg).loc["1993-02":TRAIN]
    out["false_spread_vol_pct"] = _f(d.std() * 12**0.5 * BOOK_D)
    return out


@eda_check(
    link="returns",
    implication="the nine yield series are all averages of the month, as the data notes say",
    refuted_if="a series moves with the US month-end and not with its own last month",
    post_hoc=True,
)
def all_series_are_averages(ctx):
    n = month_end_test(ctx)
    odd = [
        c
        for c in ALL
        if n[c]["own_lag"] < 0.1 and n[c]["us_month_end"] > n[c]["us_average"]
    ]
    return Outcome(
        "refuted" if odd else "holds", n, "month-end readings: " + ", ".join(odd)
    )


@eda_check(
    link="returns",
    implication="enough is left on the seven comparable series, at a cost well below the carry",
    refuted_if="gross size above 10 times capital, or cost above half of the carry",
    post_hoc=True,
)
def seven_comparable(ctx):
    z, t = neutral_size(ctx, AVG), cost_table(ctx, AVG)
    x = (ctx.x7 * BOOK_D).loc[:TRAIN]
    st = ctx.stock.reindex(x.index)
    r2 = {c: _f(x[c].corr(st) ** 2, 3) for c in AVG}
    n = {
        **{k: _f(v) for k, v in z.items()},
        **{k: _f(v) for k, v in t.items()},
        "stock_r2": r2,
    }
    bad = z["gross"] > 10 or t["cost_high"] > 0.5 * t["carry_median_pct"]
    return Outcome(
        "refuted" if bad else "holds", n, "AU CA DE FR GB SE US, 2002-05 to 2021-12"
    )


# ------------------------------------------------------------------------ added by the second reader (post hoc, 2026-12-24)
def bad_months(ctx) -> dict:
    """The US against the seven in months when stocks and bonds fell, by WHOSE bonds are used to pick the months.

    Months picked because Treasuries fell show a US loss against the others whatever stocks did: the state is made of the
    return it is meant to explain. The mean of the seven leans to no country."""
    x, st, us = stock_frames(ctx, TRAIN, ctx.x7)
    q7 = ctx.q[AVG].reindex(x.index)
    six, seven = q7[[c for c in AVG if c != "US"]].mean(axis=1), q7.mean(axis=1)
    on = x["US"].notna()
    pick = {
        "treasuries_and_stocks_fell": (us < 0) & (st < 0),
        "treasuries_fell_stocks_rose": (us < 0) & (st >= 0),
        "mean_of_seven_and_stocks_fell": (seven < 0) & (st < 0),
        "mean_of_seven_fell_stocks_rose": (seven < 0) & (st >= 0),
        "other_six_and_stocks_fell": (six < 0) & (st < 0),
    }
    return {k: {"months": int((m & on).sum()), "us": x["US"][m & on].mean(), "us_median": x["US"][m & on].median(),
                "by_country": x[m & on].mean()} for k, m in pick.items()}  # fmt: skip


@eda_check(
    link="returns",
    implication="the US loses against the others because stocks AND bonds fall, not only because Treasuries fall",
    refuted_if="the US does no worse when Treasuries and stocks fell than when Treasuries fell and stocks rose",
    post_hoc=True,
)
def us_loss_is_about_both(ctx):
    b = bad_months(ctx)
    n = {k: {"months": v["months"], "us": _f(v["us"]), "us_median": _f(v["us_median"])} for k, v in b.items()}  # fmt: skip
    gap_ = (
        b["treasuries_and_stocks_fell"]["us"] - b["treasuries_fell_stocks_rose"]["us"]
    )
    return Outcome("holds" if gap_ < -0.1 else "refuted", n, "percent a month at 8 years; a difference inside 0.1 counts as none")  # fmt: skip


def standing(ctx, cols, a, b, off=0.0) -> dict:
    """Who sits at the two ends, on the same months for every country."""
    s = ctx.sl.loc[a:b, cols].copy()
    s["US"] = s["US"] - off
    hi, lo = ends(s)
    flat = lo.mean().idxmax()
    return {
        "us_steep": _f(hi["US"].mean()),
        "us_flat": _f(lo["US"].mean()),
        "most_flat": flat,
        "most_flat_share": _f(lo[flat].mean()),
        "both": _f((hi["US"] & lo[flat]).mean()),
    }


@eda_check(
    link="trace",
    implication="with the seven countries the ranking is no longer one standing position",
    refuted_if="the US steep and one same country flat, together, in over half of the months of 2002-2021",
    post_hoc=True,
)
def seven_is_not_one_position(ctx):
    n = {
        "seven_2002_21": standing(ctx, AVG, SAME, TRAIN),
        "seven_2009_18": standing(ctx, AVG, "2009-01", "2018-12"),
        "seven_2022_25": standing(ctx, AVG, "2022-01", LAST),
        "seven_us_minus_half_2002_21": standing(ctx, AVG, SAME, TRAIN, 0.5),
        "nine_2002_21": standing(ctx, ALL, SAME, TRAIN),
        "nine_australia_flat_2002_21": _f(ends(ctx.sl.loc[SAME:TRAIN])[1]["AU"].mean()),
        "gap_2002_21": _f(gap(ctx.sl.loc[SAME:TRAIN, AVG]).median()),
        "gap_2002_21_without_us": _f(gap(ctx.sl.loc[SAME:TRAIN, [c for c in AVG if c != "US"]]).median()),
        "fixed_average_share_2002_21": _f(fixed_share(ctx.sl.loc[SAME:TRAIN, AVG])),
    }  # fmt: skip
    return Outcome(
        "refuted" if n["seven_2002_21"]["both"] > 0.5 else "holds",
        n,
        "states only, no return",
    )


@eda_check(
    link="returns",
    implication="the two failure rows that went the good way also do so without the month-end series",
    refuted_if="on the seven, pairs move closer in volatility spikes, or foreign bonds lose to the US in dollar rallies",
    post_hoc=True,
)
def failures_on_seven(ctx):
    d = ctx.dy.loc["1993-02":TRAIN, AVG]
    st = ctx.states["vol_spike"].reindex(d.index).dropna().astype(bool)
    e = d.loc[st.index]
    q = ctx.q.loc["2006-07":TRAIN, AVG] * BOOK_D
    f = q[[c for c in AVG if c != "US"]].mean(axis=1) - q["US"]
    dr = ctx.states["dollar_rally"].reindex(f.index).dropna().astype(bool)
    f = f[dr.index]
    n = {
        "vol_spike": {"in_state": _f(mean_pair_corr(e[st])), "other": _f(mean_pair_corr(e[~st])), "months": int(st.sum())},
        "dollar_rally": {"in_state": _f(f[dr].mean()), "other": _f(f[~dr].mean()), "months": int(dr.sum())},
    }  # fmt: skip
    v, w = n["vol_spike"], n["dollar_rally"]
    bad = v["in_state"] > v["other"] or w["in_state"] < w["other"]
    return Outcome("refuted" if bad else "holds", n, "same month")


@eda_check(
    link="returns",
    implication="steep countries earn more than flat ones, duration out",
    refuted_if="any of R1 to R4 of section 4a of the plan, or t below 1.65 (P7-1)",
)
def p7_carry_rank(ctx):
    """Reads the record of the one run (run_looks.py, 2026-12-24); nothing is computed again."""
    f = HERE / "p7_detail.json"
    if not f.exists():
        return Outcome("undecided", {}, "P7-1 is declared and was not run")
    d = json.loads(f.read_text())
    m, rule = d["money"], d["refutation"]
    n = {
        "ledger_id": d["ledger_id"],
        "rank_corr": _f(d["all_seven"]["ic"], 3),
        "t": _f(d["all_seven"]["t"]),
        "p": _f(d["p_value"], 4),
        "months": d["all_seven"]["n"],
        "without_us": _f(d["without"]["US"]["ic"], 3),
        "lowest_without_one": _f(min(v["ic"] for v in d["without"].values()), 3),
        "without_2011_12": _f(d["without_2011_12"]["ic"], 3),
        "by_decade": {k: _f(v["ic"], 3) for k, v in d["by_decade"].items()},
        "money_year": _f(m["mean_year"], 3),
        "carry_year": _f(m["carry_year"], 3),
        "yield_change_year": _f(m["yield_year"], 3),
        "sharpe": _f(m["sharpe"]),
    }
    note = "seven countries, returns 1987-02 to 2021-12, one run; money is steepest two minus flattest two, points per year of duration, before costs"
    return Outcome("refuted" if any(rule.values()) else "holds", n, note)


__all__ = ["build_context", "mean_nw", "row_spearman"]
