"""IDEA-098: the wider description behind the page and the standard panels P1, P4, P5, P8. Writes results.json.

2026-12-24, exploration agent (G288). Reads the context of checks.py. Everything is either a state (slope, rank, rate) or a
return of the SAME month; no later return is sorted by the slope here (that is look P7-1, run once by run_looks.py). Single countries' returns stop at 2021-12.
Whatever uses a return is on the seven series that are monthly averages (checks.AVG); slopes and ranks are on all nine.

    python survey.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import checks as C  # noqa: E402

from knowledge.shared.eda import panels as P  # noqa: E402
from knowledge.shared.eda.explore import distribution_summary  # noqa: E402
from knowledge.shared.eda.explore import (  # noqa: E402
    drawdown_table,
    nber_cycles,
    recession_months,
)
from knowledge.shared.eda.stats import mean_nw  # noqa: E402

EXAMPLE = "2025-08"
EVENTS = {
    "1992-09": "欧洲汇率机制危机", "1994-05": "1994 年加息冲击", "1998-09": "俄罗斯、长期资本", "2008-10": "金融危机",
    "2011-11": "欧债危机", "2013-06": "缩减购债", "2015-05": "德债急跌", "2020-03": "疫情", "2022-09": "2022 年加息",
}  # fmt: skip
SPANS = {
    "1987–1992": ("1987-01", "1992-12"), "1993–1998": ("1993-01", "1998-12"), "1999–2007": ("1999-01", "2007-12"),
    "2008–2012": ("2008-01", "2012-12"), "2013–2021": ("2013-01", "2021-12"), "2022–2025-08": ("2022-01", "2025-08"),
}  # fmt: skip


def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, np.ndarray)):
        return [clean(v) for v in x]
    if isinstance(x, pd.DataFrame):
        return {str(i): clean(r.to_dict()) for i, r in x.iterrows()}
    if isinstance(x, pd.Series):
        return clean(x.to_dict())
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        return None if not np.isfinite(x) else round(float(x), 5)
    if x is pd.NaT or x is None or x is pd.NA:
        return None
    return str(x) if not isinstance(x, str) else x


def example(ctx, month=EXAMPLE) -> pd.DataFrame:
    """What a holder of 100 of each country's ten-year bond future stood to collect that month: yields only."""
    m = pd.Period(month, "M")
    t = pd.DataFrame({"ten": ctx.y10.loc[m], "three": ctx.s3.loc[m]})
    t["slope"] = t["ten"] - t["three"]
    t["duration"] = ctx.dur.loc[m]
    t["carry_month"] = t["slope"] / 12
    t["roll_year_line"] = (
        t["slope"] / 9.75 * t["duration"]
    )  # straight line: a ceiling when the curve is hollow
    t["loss_10bp"] = t["duration"] * 0.10
    t["cushion_bp"] = 100 * t["slope"] / t["duration"]
    t["place"] = t["slope"].rank(ascending=False)
    return t


def roll_line(ctx) -> dict:
    """US: slope of the curve between 5 and 10 years against the straight line from 3 months to 10 years."""
    u = ctx.us.groupby(ctx.us.index.to_period("M")).mean().loc[: C.TRAIN]
    piece, line = (u["DGS10"] - u["DGS5"]) / 5, (u["DGS10"] - u["bill"]) / 9.75
    b = C.beta_hac(piece, line)
    return {
        "piece_mean": piece.mean(),
        "line_mean": line.mean(),
        "corr": piece.corr(line),
        "slope": b["beta"],
        "n": len(u),
    }


def hold_all(ctx) -> dict:
    """The seven comparable countries always held, eight years of duration each, equal weights: an asset, not the rule."""
    q7 = ctx.q[C.AVG]
    q = (q7.loc[C.START + 1 : C.TRAIN].mean(axis=1) * C.BOOK_D).rename("all")
    ts = q.copy()
    ts.index = ts.index.to_timestamp("M")
    dist = distribution_summary(ts).iloc[0]
    scaled = q * 10 / (q.std() * 12**0.5)
    st = ctx.stock.reindex(q.index)
    worst = st <= st.quantile(0.1)
    rows = {}
    for k, (a, b) in {
        "1987–1999": ("1987-01", "1999-12"),
        "2000–2009": ("2000-01", "2009-12"),
        "2010–2021": ("2010-01", "2021-12"),
        "全部": ("1987-01", "2021-12"),
    }.items():
        s, w = scaled.loc[a:b], worst.loc[a:b]
        cum = (1 + s / 100).cumprod()
        rows[k] = {
            "ret": s.mean() * 12,
            "vol": s.std() * 12**0.5,
            "sharpe": s.mean() * 12 / (s.std() * 12**0.5),
            "max_dd": ((cum / cum.cummax().clip(lower=1)) - 1).min() * 100,
            "worst_stock_mean": s[w].mean(),
            "worst_stock_n": int(w.sum()),
            "carry_part": None,
        }
    carry = (
        (ctx.slope.shift(1) / 12 / ctx.dur.shift(1) * C.BOOK_D)
        .loc[C.START + 1 : C.TRAIN][C.AVG]
        .where(q7.notna())
        .mean(axis=1)
    )
    f = 10 / (q.std() * 12**0.5)
    for k, (a, b) in {
        "1987–1999": ("1987-01", "1999-12"),
        "2000–2009": ("2000-01", "2009-12"),
        "2010–2021": ("2010-01", "2021-12"),
        "全部": ("1987-01", "2021-12"),
    }.items():
        rows[k]["carry_part"] = carry.loc[a:b].mean() * 12 * f
    dd = drawdown_table(ts / 100, 4)
    lo, hi = q.nsmallest(6), q.nlargest(4)
    z = (q - q.mean()) / q.std()
    return {
        "dist": dist, "raw_vol": q.std() * 12**0.5, "scale": f, "periods": rows, "acf1": q.autocorr(1),
        "drawdowns": dd.assign(**{c: dd[c].astype(str) for c in ("peak", "trough", "recovery")}).to_dict("records"),
        "worst": {str(k): v for k, v in lo.items()}, "best": {str(k): v for k, v in hi.items()},
        # no overlap: each row of q is one calendar month's own return, so no two rows share a period
        "t_mean": mean_nw(q)["t"], "beyond_2sd_down": int((z < -2).sum()), "beyond_2sd_up": int((z > 2).sum()), "n": len(q),
        "monthly": {str(k): v for k, v in q.items()},
    }  # fmt: skip


def places(ctx) -> dict:
    """Average place by calendar year (0 = steepest, 1 = flattest), for the map; and who leads by period."""
    s = ctx.sl
    n = s.notna().sum(axis=1)
    pl = (s.rank(axis=1, ascending=False) - 1).div(n - 1, axis=0)
    year = pl.groupby(pl.index.year).mean()
    hi, lo = C.ends(s)
    per = {}
    for k, (a, b) in SPANS.items():
        on = s.loc[a:b].notna()
        per[k] = {
            "steep": {c: hi.loc[a:b, c][on[c]].mean() for c in C.ALL if on[c].any()},
            "flat": {c: lo.loc[a:b, c][on[c]].mean() for c in C.ALL if on[c].any()},
        }
    nine = s.loc["2002-04" : C.TRAIN]
    w = {
        "both_us_steep_jp_flat_2009_18": float(
            (hi["US"] & lo["JP"]).loc["2009-01":"2018-12"].mean()
        )
    }
    w["fixed_share_nine"] = C.fixed_share(nine)
    w["fixed_share_all"] = C.fixed_share(s.loc[: C.TRAIN])
    w["rank_corr_nine"] = C.rank_persistence(nine, lags=(1, 3, 6, 12, 24, 36))[
        "mean_rank_corr"
    ]
    w["rank_corr_without_us_jp"] = C.rank_persistence(
        s.loc[: C.TRAIN].drop(columns=["US", "JP"]), lags=(1, 12, 24)
    )["mean_rank_corr"]
    # the US with half a point taken off, for the bill against interbank rates
    alt = s.copy()
    alt["US"] = alt["US"] - 0.5
    ha, la = C.ends(alt.loc[: C.TRAIN])
    on = alt["US"].loc[: C.TRAIN].notna()
    w["us_steep_share"] = float(hi["US"].loc[: C.TRAIN][on].mean())
    w["us_steep_share_minus_half"] = float(ha["US"][on].mean())
    w["us_flat_share_minus_half"] = float(la["US"][on].mean())
    w["gap_minus_half_median"] = float(C.gap(alt.loc[: C.TRAIN]).median())
    # how much of the gap US and Japan make
    w["gap_without_us_jp"] = float(
        C.gap(s.loc["2002-04" : C.TRAIN].drop(columns=["US", "JP"])).median()
    )
    w["gap_nine"] = float(C.gap(nine).median())
    # against each country's own last ten years
    own = s - s.rolling(120, min_periods=60).mean()
    w["own_history_from"] = str(own.dropna(how="all").index[0])
    w["fixed_share_own_history"] = C.fixed_share(own.loc["1995-01" : C.TRAIN])
    w["rank_corr_own_history_12"] = float(
        C.rank_persistence(own.loc["1995-01" : C.TRAIN], lags=(12,))["mean_rank_corr"][
            12
        ]
    )
    return {"year": year, "periods": per, **w}


def macro(ctx) -> dict:
    """What goes with a steep curve. States only."""
    s, r3 = ctx.sl, ctx.s3.loc[: C.LAST]
    d12 = (r3 - r3.shift(12)).loc[s.index]
    bins = {
        "降了 0.5 点以上": d12 <= -0.5,
        "变动不到 0.5 点": d12.abs() < 0.5,
        "升了 0.5 点以上": d12 >= 0.5,
    }
    own = {}
    for k, m in bins.items():
        v = s.where(m).loc[: C.TRAIN]
        own[k] = {
            "median": v.stack().median(),
            "n": int(v.notna().sum().sum()),
            "inverted": (v.stack() < 0).mean(),
            "by_country": v.median(),
        }
    g = C.gap(s)
    rec = recession_months(nber_cycles(), s.index).astype(bool)
    us = s["US"].dropna()
    out = {
        "own_rate": own,
        "nber": {
            "us_slope_recession": us[rec[us.index]].median(),
            "us_slope_other": us[~rec[us.index]].median(),
            "gap_recession": g[rec].median(),
            "gap_other": g[~rec].median(),
            "months": int(rec.sum()),
            "months_us": int(rec[us.index].sum()),
        },
    }
    cyc = nber_cycles()
    rows = {}
    for _, c in cyc.iterrows():
        if c["peak"] < pd.Period("1990-01", "M"):
            continue
        rows[str(c["peak"])] = {
            k: s.loc[p].to_dict() if p in s.index else {}
            for k, p in {
                "before12": c["peak"] - 12,
                "peak": c["peak"],
                "trough": c["trough"],
                "after12": c["trough"] + 12,
            }.items()
        }
    out["recessions"] = rows
    cpi = C.nb.fred("CPIAUCSL", "1993-01-01", str(ctx.clock.date()))
    cpi.index = cpi.index.to_period("M")
    yoy = (100 * (cpi / cpi.shift(12) - 1)).dropna().reindex(us.index).dropna()
    out["cpi"] = {
        "high_n": int((yoy > 3).sum()),
        "us_slope_high": us[yoy.index][yoy > 3].median(),
        "us_slope_low": us[yoy.index][yoy <= 3].median(),
        "gap_high": g[yoy.index][yoy > 3].median(),
        "gap_low": g[yoy.index][yoy <= 3].median(),
    }
    lv = s.stack()
    out["levels"] = {
        "corr_slope_short_rate": lv.corr(r3.stack().reindex(lv.index)),
        "corr_slope_ten_year": lv.corr(ctx.y10.stack().reindex(lv.index)),
    }
    out["inverted_share"] = (s.loc[: C.TRAIN] < 0).sum().sum() / s.loc[
        : C.TRAIN
    ].notna().sum().sum()
    b = ctx.baa.diff().dropna()
    b = b.loc[: C.TRAIN]
    wide = b >= b.quantile(0.9)
    x = (ctx.x7 * C.BOOK_D).reindex(b.index)
    out["credit"] = {
        "months": int(wide.sum()),
        "mean_by_country": x[wide].mean(),
        "spread_wide": C.spread_x(ctx, ctx.x7).reindex(b.index)[wide].mean(),
        "spread_other": C.spread_x(ctx, ctx.x7).reindex(b.index)[~wide].mean(),
    }
    # second reader: Baa minus the US ten-year widens by itself when Treasuries rally; Baa minus Aaa holds no Treasury
    m = {k: C.nb.fred(k, "1993-01-01", str(ctx.clock.date())) for k in ("BAA", "AAA")}
    e = m["BAA"] - m["AAA"]
    e.index = e.index.to_period("M")
    e = e.diff().dropna().loc[: C.TRAIN]
    w2, x2 = e >= e.quantile(0.9), (ctx.x7 * C.BOOK_D).reindex(e.index)
    out["credit_no_treasury"] = {
        "months": int(w2.sum()),
        "mean_by_country": x2[w2].mean(),
        "median_us": x2["US"][w2].median(),
    }
    return out


def size(ctx) -> dict:
    """Common share, volatility of the neutral book over all splits and the gross size for 10%, by period."""
    k = C.average_too_smooth(ctx)
    out = {}
    for name, (a, b) in SPANS.items():
        # the US's first change is 1993-02
        d = ctx.dy.loc["1993-02" if a == "1993-01" else a : b, C.AVG].dropna(
            axis=1, how="any"
        )
        v = C.all_splits(d)
        s7 = ctx.sl[C.AVG]
        c8 = C.gap(s7, s7.div(ctx.dur.loc[s7.index, C.AVG]) * C.BOOK_D)
        out[name] = {
            "countries": d.shape[1],
            "common": C.common_share(d),
            "vol": v["mean"] * k["ratio"],
            "gross": 20 / (v["mean"] * k["ratio"]),
            "splits": v["splits"],
            "gap": float(C.gap(s7).loc[a:b].median()),
            "carry_at_10": float(c8.loc[a:b].median() * 10 / (v["mean"] * k["ratio"])),
            "yield_vol": float(d.std().mean() * 12**0.5 * k["ratio"]),
        }
    sp = C.spread_x(ctx, ctx.x7).loc[C.START + 1 :]
    xx = ctx.x7 * C.BOOK_D
    top = {}
    for m, v in sp.loc[: C.TRAIN].nlargest(12).items():
        r = xx.loc[m].dropna()
        top[str(m)] = {
            "spread": v,
            "worst": r.idxmin(),
            "worst_ret": r.min(),
            "best": r.idxmax(),
            "best_ret": r.max(),
        }
    roll = {
        str(m): C.common_share(ctx.dy.loc[m - 35 : m, C.AVG].dropna(axis=1, how="any"))
        for m in sp.index[36:]
    }
    return {
        "smoothing": k,
        "periods": out,
        "top_months": top,
        "rolling_common": roll,
        "spread": {str(i): v for i, v in sp.items()},
    }


SETS = {
    "九国": C.ALL,
    "七国：同一口径": C.AVG,
    "去掉日本": [c for c in C.ALL if c != "JP"],
    "去掉美国和日本": [c for c in C.ALL if c not in ("US", "JP")],
    "六国：有十年期期货": ["AU", "CA", "DE", "FR", "GB", "US"],
}


def sets(ctx) -> dict:
    """The same description for smaller groups of countries, 2002-05 to 2021-12 (added after the first run)."""
    k = C.average_too_smooth(ctx)["ratio"]
    out = {}
    for name, cols in SETS.items():
        d, s = (
            ctx.dy.loc["2002-05" : C.TRAIN, cols],
            ctx.sl.loc["2002-04" : C.TRAIN, cols],
        )
        v = C.all_splits(d)
        hi, lo = C.ends(s)
        g = C.gap(s, s.div(ctx.dur.loc[s.index, cols]) * C.BOOK_D)
        out[name] = {
            "countries": len(cols),
            "gap": float(C.gap(s).median()),
            "common": C.common_share(d),
            "vol": v["mean"] * k,
            "gross": 20 / (v["mean"] * k),
            "carry_at_10": float(g.median() * 10 / (v["mean"] * k)),
            "fixed_share": C.fixed_share(s),
            "rank_corr_12": float(
                C.rank_persistence(s, lags=(12,))["mean_rank_corr"][12]
            ),
            "most_steep": [hi.mean().idxmax(), float(hi.mean().max())],
            "most_flat": [lo.mean().idxmax(), float(lo.mean().max())],
        }
    return out


def stress(ctx) -> dict:
    """Same month, no slope: stocks' worst tenth, and Treasuries and stocks falling together."""
    x, st, us = C.stock_frames(ctx, C.LAST, ctx.x7)
    x21, st21, us21 = C.stock_frames(ctx, C.TRAIN, ctx.x7)
    worst = st21 <= st21.quantile(0.10)
    both = (st21 < 0) & (us21 < 0)
    sp = x.std(axis=1)
    out = {
        "worst": {
            "n": int(worst.sum()),
            "cut_pct": st21.quantile(0.10),
            "mean": x21[worst].mean(),
            "median": x21[worst].median(),
            "share_down": (x21[worst] < 0).sum() / x21[worst].notna().sum(),
            "n_by_country": x21[worst].notna().sum(),
        },
        "both": {
            "n": int(both.sum()),
            "mean": x21[both].mean(),
            "median": x21[both].median(),
            "n_by_country": x21[both].notna().sum(),
        },
    }
    late = (st.loc["2022-01":] < 0) & (us.loc["2022-01":] < 0)
    b_all = (st < 0) & (us < 0)
    out["spread"] = {
        "both_to_2021": sp.loc[both.index][both].mean(),
        "both_2022_25": sp.loc["2022-01":][late].mean(),
        "both_2022_25_n": int(late.sum()),
        "other_to_2021": sp.loc["1993-02" : C.TRAIN][~both.loc["1993-02":]].mean(),
        "worst_to_2021": sp.loc[worst.index][worst].mean(),
        "all": sp.mean(),
    }
    # rate shocks on the seven comparable series: the tenth of months with the largest rise of their mean yield
    lvl = ctx.dy[C.AVG].mean(axis=1).loc["1987-01" : C.TRAIN]
    up = lvl >= lvl.quantile(0.9)
    out["rate_shock"] = {
        "months": int(up.sum()),
        "cut": lvl.quantile(0.9),
        "spread_in": sp.loc[up.index][up].mean(),
        "spread_other": sp.loc[up.index][~up].mean(),
    }
    w = both | worst
    m = w[w].index
    out["years_worst"] = pd.Series([i.year for i in worst[worst].index]).value_counts().sort_index()  # fmt: skip
    out["years_both"] = pd.Series([i.year for i in b_all[b_all].index]).value_counts().sort_index()  # fmt: skip
    out["months_either"] = len(m)
    hold = ctx.q[C.AVG].mean(axis=1).reindex(st21.index) * C.BOOK_D
    out["hold_all_in_worst"] = hold[worst].mean()
    out["hold_all_in_both"] = hold[both].mean()
    return out


def panels(ctx) -> dict:
    s = ctx.sl
    ts = s.copy()
    ts.index = ts.index.to_timestamp()
    yt = ctx.y10.loc[C.START :].copy()
    yt.index = yt.index.to_timestamp()
    out = {}
    # P1
    rep = {
        c: int((ctx.y10[c].diff().abs() < 1e-12).loc[C.START :].sum()) for c in C.ALL
    }
    rep3 = {
        c: int((ctx.s3[c].diff().abs() < 1e-12).loc[C.START :].sum()) for c in C.ALL
    }
    jump = {}
    for nm, f, lim in (("ten", ctx.y10, 1.5), ("three", ctx.s3, 1.5)):
        d = f.loc[C.START :].diff()
        jump[nm] = [
            [str(m), c, float(v)] for (m, c), v in d.stack().items() if abs(v) > lim
        ]
    u = ctx.us.dropna()
    um = u.groupby(u.index.to_period("M"))
    e = (um["DGS10"].last() - um["bill"].last()) - (
        um["DGS10"].mean() - um["bill"].mean()
    )
    mid = (um["DGS10"].nth(9).reset_index(drop=True) - um["bill"].nth(9).reset_index(drop=True)) - (um["DGS10"].last() - um["bill"].last()).reset_index(drop=True)  # fmt: skip
    out["P1"] = {
        "months": s.notna().sum(),
        "first": {c: str(s[c].first_valid_index()) for c in C.ALL},
        "gaps_inside": {
            c: int(s[c].loc[s[c].first_valid_index() :].isna().sum()) for c in C.ALL
        },
        "first_ever": {c: str(ctx.y10[c].first_valid_index()) for c in C.ALL},
        "unchanged_ten": rep,
        "unchanged_three": rep3,
        "jumps": jump,
        "slope_dist": P.distribution(ts),
        "us_month_end_minus_average": {
            "mean": e.mean(),
            "sd": e.std(),
            "max_abs": e.abs().max(),
        },
        "us_tenth_session_minus_month_end": {
            "mean": mid.mean(),
            "sd": mid.std(),
            "max_abs": mid.abs().max(),
        },
    }
    # P4
    g = C.gap(s)
    ev = {}
    for m, name in EVENTS.items():
        p = pd.Period(m, "M")
        r = s.loc[p].dropna().sort_values()
        ev[m] = {
            "name": name,
            "gap": g[p],
            "steepest": [r.index[-1], r.iloc[-1]],
            "flattest": [r.index[0], r.iloc[0]],
            "spread_x": C.spread_x(ctx, ctx.x7)[p],
        }
    reg = {}
    sp = C.spread_x(ctx, ctx.x7)
    for c in ctx.states:
        st = ctx.states[c].dropna().astype(bool).loc[: C.TRAIN]
        reg[c] = {
            "months": int(st.sum()),
            "gap_in": g[st.index][st].median(),
            "gap_out": g[st.index][~st].median(),
            "spread_in": sp[st.index][st].mean(),
            "spread_out": sp[st.index][~st].mean(),
        }
    gt = g.loc[: C.TRAIN].copy()
    gt.index = gt.index.to_timestamp()
    mb = P.mean_breaks(gt, min_size=60)
    out["P4"] = {
        "events": ev,
        "regimes": reg,
        "breaks": [str(b) for b in mb["breaks"]],
        "segments": mb["segments"].astype({"start": str, "end": str}).to_dict("records"),
    }  # fmt: skip
    # P5
    d9 = ctx.dy.loc["2002-05" : C.TRAIN]
    z = (d9 - d9.mean()) / d9.std()
    val, vec = np.linalg.eigh(np.cov(z.to_numpy().T))
    o = np.argsort(val)[::-1]
    v1, v2 = vec[:, o[0]], vec[:, o[1]]
    dt = d9.copy()
    dt.index = dt.index.to_timestamp()
    pc = P.pca_stability(dt, window=60, step=12)["rolling"]
    out["P5"] = {
        "explained": (val[o] / val.sum())[:4],
        "pc1": dict(zip(C.ALL, v1 * np.sign(v1.sum()))),
        "pc2": dict(zip(C.ALL, v2 * np.sign(v2[C.ALL.index("JP")]))),
        "rolling_explained_1": {str(k.date()): v for k, v in pc["explained_1"].items()},
        "pc1_stability_min": pc["pc1_stability"].min(),
        "tenure": {
            k: v for k, v in P.leader_tenure(s.loc[: C.TRAIN]).items() if k != "spells"
        },
    }
    # P8: states against states, same month
    tr = s.loc[: C.TRAIN]
    others = {
        "短期利率低": -ctx.s3,
        "十年期收益率高": ctx.y10,
        "短期利率 12 个月降得多": -(ctx.s3 - ctx.s3.shift(12)),
        "十年期收益率 12 个月降得多": -(ctx.y10 - ctx.y10.shift(12)),
    }
    out["P8"] = {
        "rank_corr": {
            k: float(C.row_spearman(tr, v.loc[tr.index].where(tr.notna())).mean())
            for k, v in others.items()
        }
    }
    w = ctx.dy.loc[C.START + 1 : C.TRAIN].mean(axis=1)
    x = ctx.x7.loc[C.START + 1 : C.TRAIN] * C.BOOK_D
    b = ctx.baa.diff()
    out["P8"]["remainder_corr"] = {
        c: {
            "world_yields": x[c].corr(w),
            "stocks": x[c].corr(ctx.stock),
            "credit_spread": x[c].corr(b),
        }
        for c in C.AVG
    }
    return out


def euro(ctx) -> dict:
    g = (ctx.y10["FR"] - ctx.y10["DE"]).loc["1986-12":]
    sl = (ctx.slope["FR"] - ctx.slope["DE"]).loc["1986-12":]
    return {
        "yield_gap": {str(k): v for k, v in g.items()},
        "slope_gap": {str(k): v for k, v in sl.items()},
        "fr_place_by_year": ctx.sl.rank(axis=1, ascending=False)["FR"]
        .loc["2009-01":"2014-12"]
        .groupby(lambda p: p.year)
        .mean(),
    }


def main():
    ctx = C.build_context()
    s = ctx.sl
    single, pairs, _ = C.approx_table(ctx)
    res = {
        "example": example(ctx),
        "example_low": example(ctx, "2006-12"),
        "roll": roll_line(ctx),
        "hold_all": hold_all(ctx),
        "slopes": {c: {str(k): v for k, v in s[c].dropna().items()} for c in C.ALL},
        "gap": {str(k): v for k, v in C.gap(s).items()},
        "stays": C.stays(ctx),
        "parts": C.slope_parts(ctx),
        "places": places(ctx),
        "macro": macro(ctx),
        "size": size(ctx),
        "sets": sets(ctx),
        "stress": stress(ctx),
        "bad_months": C.bad_months(ctx),
        "cost": C.cost_table(ctx),
        "cost_seven": C.cost_table(ctx, C.AVG),
        "size_seven": C.neutral_size(ctx, C.AVG),
        "month_end": C.month_end_test(ctx),
        "approx_single": single,
        "approx_pairs": pairs,
        "panels": panels(ctx),
        "euro": euro(ctx),
        "ranks": C.rank_persistence(s.loc[: C.TRAIN], lags=tuple(range(1, 49)))[
            "mean_rank_corr"
        ],
    }
    (HERE / "results.json").write_text(
        json.dumps(clean(res), ensure_ascii=False, indent=1) + "\n"
    )
    return res


if __name__ == "__main__":
    main()
