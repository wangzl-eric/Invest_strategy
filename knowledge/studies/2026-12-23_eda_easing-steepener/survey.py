"""IDEA-099 EDA: the standard panels (P1, P4, P8) and the wider description for the page.

2026-12-23, exploration agent idea099 (G279). Description only, to 2021-12-31: no return after a month-end is sorted by the
card's state. The state itself, same-day, same-month and same-quarter facts, and whole episodes picked with hindsight.
Writes results.json. Usage (repo root): python knowledge/studies/2026-12-23_eda_easing-steepener/survey.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda import explore as X
from knowledge.shared.eda import panels as P
from knowledge.shared.eda.events import load_events
from knowledge.shared.eda.stats import mean_nw

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("idea099_checks", HERE / "checks.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)

BOOKS = {"steep3": "3m10y", "steep2": "2s10s", "short10": "short_10y"}
ERAS = {
    "1993-1999": ("1993-01", "1999-12"),
    "2000-2009": ("2000-01", "2009-12"),
    "2010-2021": ("2010-01", "2021-12"),
    "1993-2021": ("1993-01", "2021-12"),
}


def f(x, k=3):
    return C._f(x, k)


def rec(df, k=3):
    df = df.copy()
    df.index = [str(i) for i in df.index]
    df.columns = [str(c) for c in df.columns]
    out = {}
    for i, row in zip(df.index, df.itertuples(index=False)):
        out[i] = {c: (f(v, k) if isinstance(v, (float, np.floating)) else (int(v) if isinstance(v, np.integer) else (None if v is None or v is pd.NaT else (v if isinstance(v, (int, str, bool)) else str(v))))) for c, v in zip(df.columns, row)}  # fmt: skip
    return out


def cuts_checked(ctx) -> dict:
    """Each public cut date against the funds rate: ten-day medians after and before."""
    d = ctx.dff
    day = pd.Timedelta(days=1)
    out = {}
    for c in C.CUT_DAYS:
        t = pd.Timestamp(c)
        out[c] = f(
            d.loc[t + day : t + 10 * day].median()
            - d.loc[t - 10 * day : t - day].median(),
            2,
        )
    return out


def distribution(ctx) -> dict:
    ds = ctx.y["slope"].diff().dropna()
    pm = ctx.pm.iloc[1:]
    z = X.scale_to_vol(pm[list(BOOKS)], 0.10, "M")
    chg = ctx.dm["slope"]
    out = {
        "daily_slope_change": rec(X.distribution_summary(ds)),
        "monthly_slope_change": rec(X.distribution_summary(chg)),
        "monthly_books_at_10_vol": rec(X.distribution_summary(z), 4),
        "vol_points_of_slope_a_year": {
            BOOKS[k]: f(pm[k].std() * 12**0.5, 2) for k in BOOKS
        },
        "worst_days_slope_flatter": {
            str(i.date()): f(v, 2) for i, v in ds.nsmallest(5).items()
        },
        "best_days_slope_steeper": {
            str(i.date()): f(v, 2) for i, v in ds.nlargest(5).items()
        },
    }
    s = z["steep3"]
    out["worst_months"] = {
        str(i): [f(v, 4), f(chg[i], 2)] for i, v in s.nsmallest(5).items()
    }
    out["best_months"] = {
        str(i): [f(v, 4), f(chg[i], 2)] for i, v in s.nlargest(5).items()
    }
    out["beyond_3_sd"] = {
        "months": int((s.abs() > 3 * s.std()).sum()),
        "normal_expects": f(0.0027 * len(s), 1),
        "n": len(s),
    }
    out["steepener_months"] = {str(i): f(v, 5) for i, v in s.items()}
    return out


def books(ctx) -> dict:
    """Always held, funded: by era at 10% volatility (whole window, after the fact), beside drawdown and credit-stress months."""
    pm = ctx.pm.iloc[1:]
    z = X.scale_to_vol(pm[list(BOOKS)], 0.10, "M")
    bm = C.month_end(ctx.baa).diff().reindex(z.index)
    stress = bm >= bm.quantile(0.90)
    out = {
        "stress_months": int(stress.sum()),
        "stress_by_year": {},
        "stress_threshold": f(bm.quantile(0.90), 2),
    }
    for y, n in pd.Series(z.index[stress].year).value_counts().sort_index().items():
        out["stress_by_year"][int(y)] = int(n)
    for era, (a, b) in ERAS.items():
        w = z.loc[a:b]
        rows = {}
        for k, n in BOOKS.items():
            r = w[k]
            m = mean_nw(r)
            st = stress.loc[a:b]
            rows[n] = {
                "mean_a_year": f(r.mean() * 12, 4), "vol": f(r.std() * 12**0.5, 4), "sharpe": f(r.mean() / r.std() * 12**0.5, 2),
                "t": f(m["mean"] / m["se"], 2), "months": len(r), "max_drawdown": f(X.drawdown_table(r, 1)["depth"].iloc[0], 3),
                "stress_mean": f(r[st].mean(), 4), "stress_median": f(r[st].median(), 4), "other_mean": f(r[~st].mean(), 4), "n_stress": int(st.sum()),
            }  # fmt: skip
        out[era] = rows
    dd = X.drawdown_table(z["steep3"], 3).astype(str)
    out["steepener_drawdowns"] = dd.to_dict("records")
    out["years_steep3"] = {
        int(y): f(v, 4) for y, v in z["steep3"].groupby(z.index.year).sum().items()
    }
    out["corr"] = rec(z.corr(), 2)
    out["corr_with_credit_widening"] = {
        n: f(z[k].corr(bm), 2) for k, n in BOOKS.items()
    }
    top = z["steep3"][stress].sort_values()
    out["stress_steep3"] = {str(i): f(v, 4) for i, v in top.items()}
    return out


def pressure(ctx) -> dict:
    q = C.quarters(ctx)
    cut = [str(p) for p in C.cut_periods("Q")]
    kind = pd.Series("quiet", index=q.index)
    kind[q["dff"] >= 0.20] = "hike"
    kind[(q["dff"].abs() >= 0.10) & (q["dff"] < 0.20)] = "small_move"
    kind[q.index.isin(cut)] = "cut"
    era = pd.Series(
        [
            "1993-1999" if i < "2000" else "2000-2009" if i < "2010" else "2010-2021"
            for i in q.index
        ],
        index=q.index,
    )
    t = q.groupby([era, kind])["gain"].agg(["median", "mean", "count"])
    out = {
        "quarters": {
            i: {
                "kind": kind[i],
                "gain": f(q["gain"][i], 3),
                "bill": f(q["bill"][i], 2),
                "overnight": f(q["overnight"][i], 2),
            }
            for i in q.index
        }
    }
    out["by_era"] = {
        f"{a} {b}": {
            "median": f(r["median"]),
            "mean": f(r["mean"]),
            "n": int(r["count"]),
        }
        for (a, b), r in t.iterrows()
    }
    out["by_kind"] = {
        k: {
            "median": f(g.median()),
            "mean": f(g.mean()),
            "n": len(g),
            "positive": int((g > 0).sum()),
        }
        for k, g in q["gain"].groupby(kind)
    }
    out["cut_split"] = C.cut_quarters_split(ctx)
    # cut quarters against the quiet quarters of the same era: a constant gap between bill and funds rate drops out
    base = q["gain"][kind == "quiet"].groupby(era).median()
    ex = (q["gain"] - era.map(base))[kind == "cut"]
    out["cut_minus_quiet_same_era"] = {
        "median": f(ex.median()),
        "mean": f(ex.mean()),
        "positive": int((ex > 0).sum()),
        "n": len(ex),
        "each": {i: f(v, 2) for i, v in ex.items()},
    }
    gap = ctx.y["y3"] - C.funds_365(ctx.y["f"].rolling(5).mean())
    out["bill_minus_funds_by_year"] = {
        int(y): f(v, 2) for y, v in gap.groupby(gap.index.year).median().items()
    }
    out["bill_minus_funds_median"] = f(gap.median(), 3)
    out["bill_minus_funds_mean"] = f(gap.mean(), 4)
    c = ctx.carry[["short_leg", "long_leg", "total"]].dropna()
    out["carry_by_year"] = rec(c.groupby(c.index.year).median(), 2)
    y = ctx.y.loc[:"2007-09-30"].iloc[-1]
    d = ctx.dur.loc[:"2007-09-30"].iloc[-1]
    qq = ctx.pnl.groupby(ctx.pnl.index.to_period("Q")).sum().loc[pd.Period("2007Q4")]
    end = ctx.y.loc[:"2007-12-31"].iloc[-1]
    out["example_2007Q4"] = {
        "from": str(ctx.y.loc[: "2007-09-30"].index[-1].date()), "to": str(ctx.y.loc[: "2007-12-31"].index[-1].date()),
        "y3": f(y["y3"], 2), "y10": f(y["y10"], 2), "y3_end": f(end["y3"], 2), "y10_end": f(end["y10"], 2),
        "slope_change": f(end["slope"] - y["slope"], 2), "D3": f(d["D3"], 3), "D10": f(d["D10"], 2),
        "overnight": f(q["overnight"]["2007Q4"], 2), "bill_notional_m_per_10k_dv01": f(10000 / (d["D3"] * 1e-4) / 1e6, 0),
        "note_notional_m_per_10k_dv01": f(10000 / (d["D10"] * 1e-4) / 1e6, 1),
        "short_leg": f(qq["leg3"], 2), "long_leg": f(qq["short10"], 2), "steepener": f(qq["steep3"], 2), "dollars": f(qq["steep3"] * 100 * 10000 / 1e6, 2),
    }  # fmt: skip
    # rough roll-down of the 10-year: the slope between 2 and 10 years over eight years, one year of it, in points
    roll = (
        ((ctx.y["y10"] - ctx.y["y2"]) / 8.0).groupby(ctx.y.index.to_period("M")).last()
    )
    out["rough_roll_down_10y_points_a_year"] = {
        "median_all": f(roll.median(), 2),
        "median_state_on": f(roll[ctx.on_me.reindex(roll.index) == 1].median(), 2),
        "front_leg_median_all": f(
            ((ctx.y["y2"] - ctx.y["y3"]) / 1.75)
            .groupby(ctx.y.index.to_period("M"))
            .last()
            .median(),
            2,
        ),
    }
    return out


def macro(ctx) -> dict:
    t = C.turning_points(ctx)
    cyc = X.nber_cycles()
    infl = C.cpi_yoy(ctx)
    baa = ctx.baa.rolling(5).mean()
    rows = {}
    peaks = {"2001-03": "2001-03", "2007-08": "2007-12", "2019-20": "2020-02"}
    cyc = cyc.astype(str).set_index("peak")
    for n, r in t.iterrows():
        a = pd.Timestamp(r["first_cut"])
        w = baa.loc[a - pd.DateOffset(months=12) : a + pd.DateOffset(months=3)]
        p = (a - pd.DateOffset(months=1)).to_period("M")
        row = {
            "slope_low": str(r["low"]), "credit_spread_low": str(w.idxmin().date()), "first_cut": str(r["first_cut"]), "known": None if r["known"] is None or r["known"] != r["known"] else str(r["known"]),
            "inflation_month_before": f(infl.get(p, np.nan), 1), "real_10y": f(ctx.y["y10"][:a].iloc[-1] - infl.get(p, np.nan), 1), "funds_before": f(ctx.dff[: a - pd.Timedelta(days=1)].iloc[-5:].mean(), 2),
        }  # fmt: skip
        if n in peaks:
            pk = pd.Period(peaks[n], "M")
            ann = cyc.loc[peaks[n]]["peak_announced"]
            row["nber_peak"], row["announced"] = peaks[n], ann[:10]
            for c in ("slope_low", "first_cut", "known", "announced"):
                if row[c]:
                    row[f"{c}_months_from_peak"] = int(
                        (pd.Timestamp(row[c]).to_period("M") - pk).n
                    )
        rows[n] = row
    cm = ctx.dm.loc[C.cut_periods("M")]
    hot = infl.reindex(cm.index) > 3
    infl_t = {}
    for k, lab in ((hot, "above_3"), (~hot, "below_3")):
        x = cm[k]
        p = ctx.pm.loc[x.index]
        infl_t[lab] = {
            "n": len(x),
            "years": sorted({int(i.year) for i in x.index}),
            "y3": f(x["y3"].mean(), 2),
            "y3_median": f(x["y3"].median(), 2),
            "y10": f(x["y10"].mean(), 2),
            "y10_median": f(x["y10"].median(), 2),
            "slope": f(x["slope"].mean(), 2),
            "steepener": f(p["steep3"].mean(), 2),
            "steepener_median": f(p["steep3"].median(), 2),
        }
    dm = ctx.dm
    pm = ctx.pm.reindex(dm.index)
    kind = pd.Series("other", index=dm.index)
    kind[ctx.dm5["f"].reindex(dm.index) >= 0.20] = "hike"
    kind[dm.index.isin(cm.index)] = "cut"
    same = {
        k: {
            "n": len(g),
            "slope": f(g["slope"].mean(), 2),
            "slope_median": f(g["slope"].median(), 2),
            "y3": f(g["y3"].mean(), 2),
            "y10": f(g["y10"].mean(), 2),
            "steepener": f(pm.loc[g.index, "steep3"].mean(), 2),
            "steepener_median": f(pm.loc[g.index, "steep3"].median(), 2),
            "steepener_2s10s": f(pm.loc[g.index, "steep2"].mean(), 2),
        }
        for k, g in dm.groupby(kind)
    }
    rec_m = X.recession_months(X.nber_cycles(), dm.index) == 1
    recession = {
        k: {
            "n": int(s.sum()),
            "slope": f(dm["slope"][s].mean(), 3),
            "steepener": f(pm["steep3"][s].mean(), 3),
            "steepener_median": f(pm["steep3"][s].median(), 3),
        }
        for k, s in (("recession", rec_m), ("expansion", ~rec_m))
    }
    up = dm[dm["slope"] > 0.10]
    who = {
        "n": len(up),
        "short_leg_larger": int((-up["y3"] > up["y10"]).sum()),
        "long_leg_larger": int((up["y10"] > -up["y3"]).sum()),
    }
    return {
        "cycles": rows,
        "cut_months_by_inflation": infl_t,
        "same_month": same,
        "recession": recession,
        "steepening_months": who,
    }


def state(ctx) -> dict:
    """The state by itself, and the panels P1, P4 and P8."""
    on, eased = ctx.on, ctx.eased
    days = pd.Series(ctx.days, index=ctx.days)
    pos = days.groupby(days.index.to_period("M")).cumcount(
        ascending=False
    )  # 0 = last session
    out = {
        "spells_1993_2021": [[str(a), str(b)] for a, b in C.spells(ctx.on_me)],
        "months_on": int((ctx.on_me == 1).sum()),
    }
    mid = on[pos == 10]
    mid.index = mid.index.to_period("M")
    both = pd.concat([ctx.on_me, mid], axis=1).dropna()
    either = both[(both == 1).any(axis=1)]
    out["month_end_against_day_10_before"] = {
        "months_on_month_end": int((both.iloc[:, 0] == 1).sum()),
        "months_on_mid": int((both.iloc[:, 1] == 1).sum()),
        "either": len(either),
        "agree": int((either.iloc[:, 0] == either.iloc[:, 1]).sum()),
    }
    first = {}
    for n, (a, b) in C.CYCLES.items():
        w = on.loc[a : pd.Timestamp(b) + pd.DateOffset(months=12)]
        hit = w.index[w == 1]
        first[n] = str(hit[0].date()) if len(hit) else None
    out["first_day_on_daily_read"] = first
    noise = (ctx.y["f"] - ctx.y["f"].rolling(5).mean()).abs()
    qend = (pos == 0) & (days.index.month % 3 == 0)
    out["funds_noise_abs"] = {
        "quarter_end": f(noise[qend].mean(), 3),
        "other_month_end": f(noise[(pos == 0) & ~qend].mean(), 3),
        "other_days": f(noise[pos > 0].mean(), 3),
    }
    out["eased_on_the_edge"] = {
        n: f(eased.loc[a : pd.Timestamp(b) + pd.DateOffset(months=6)].max(), 2)
        for n, (a, b) in C.CYCLES.items()
    }
    # P1
    inp = {k: ctx.y[[k]] for k in ("f", "y3", "y2", "y10")}
    a = P.audit(inp, pd.DataFrame({"eased": eased.dropna()}))
    out["P1"] = {
        k: {
            "n": int(ctx.y[k].notna().sum()),
            "first": str(ctx.days[0].date()),
            "last": str(ctx.days[-1].date()),
            "longest_gap_days": int(days.diff().dt.days.max()),
            "distribution": rec(v["distribution"]).get(k),
        }
        for k, v in a["inputs"].items()
    }
    out["P1_eased"] = {
        "distribution": rec(a["score"]["distribution_level"])["eased"],
        "acf": {str(i): f(v) for i, v in a["score"]["acf_level"]["eased"].items()},
    }
    # P4
    ev = load_events()
    ev = ev[ev["date"] <= ctx.clock]
    rows = {}
    pm = ctx.pm.reindex(ctx.dm.index)
    for _, e in ev.iterrows():
        d = ctx.days[ctx.days >= e["date"]]
        m = e["date"].to_period("M")
        if e["date"] < ctx.days[0] or not len(d) or m not in ctx.dm.index:
            continue
        rows[e["name"]] = {
            "date": str(e["date"].date()),
            "slope": f(ctx.y["slope"][d[0]], 2),
            "cost": f(ctx.carry["total"][d[0]], 2),
            "state": int(on[d[0]] == 1),
            "slope_change_month": f(ctx.dm["slope"][m], 2),
            "steepener_month": f(pm["steep3"][m], 2),
        }
    out["P4_events"] = rows
    reg = C.month_end(ctx.reg)
    out["P4_regimes_slope_change"] = rec(P.by_regime(ctx.dm["slope"], reg))
    out["P4_regimes_steepener"] = rec(P.by_regime(pm["steep3"], reg))
    for n, s in (("slope_change", ctx.dm["slope"]), ("steepener", pm["steep3"])):
        cu = P.cusum(s.set_axis(s.index.to_timestamp(how="end")))
        out[f"P4_cusum_{n}"] = {"stat": f(cu["stat"], 2), "p": f(cu["p_value"], 2)}
    # P8
    m = pd.DataFrame({"eased": ctx.eased_me})
    rec_m = X.recession_months(X.nber_cycles(), m.index)
    others = {
        "funds_rate": ctx.m["f"],
        "slope_3m10y": ctx.m["slope"],
        "slope_2s10s": ctx.m["slope2"],
        "hiking_cycle": reg["hiking_cycle"],
        "curve_inverted": reg["curve_inverted"],
        "zero_rates": reg["zero_rates"],
        "recession": rec_m,
        "credit_spread": C.month_end(ctx.baa),
    }
    rd = P.redundancy_ts(m["eased"].dropna(), others)
    out["P8"] = rec(rd, 2)
    out["P8_r2"] = f(rd.attrs.get("r2_all", np.nan), 2)
    o = ctx.on_me == 1
    out["P8_state_overlap"] = {
        "on": int(o.sum()),
        "also_recession": int((o & (rec_m == 1)).sum()),
        "also_hiking_cycle": int(
            (o & (reg["hiking_cycle"].reindex(o.index) == 1)).sum()
        ),
        "also_zero_rates": int((o & (reg["zero_rates"].reindex(o.index) == 1)).sum()),
        "also_inverted": int((o & (reg["curve_inverted"].reindex(o.index) == 1)).sum()),
        "recession_months": int((rec_m == 1).sum()),
    }
    return out


def paths(ctx) -> dict:
    """Slope from 12 months before the first cut to the day the state became known (nothing later); weekly points."""
    out = {}
    t = C.turning_points(ctx)
    for n, r in t.iterrows():
        a = pd.Timestamp(r["first_cut"])
        end = (
            r["known"]
            if r["known"] == r["known"] and r["known"] is not None
            else r["last_cut"]
        )
        s = (
            ctx.y["slope"]
            .rolling(5)
            .mean()
            .loc[a - pd.DateOffset(months=12) : pd.Timestamp(end)]
        )
        s = s.iloc[::-5].iloc[::-1]
        out[n] = {
            "x": [round((d - a).days / 30.44, 2) for d in s.index],
            "y": [f(v, 3) for v in s],
            "date": [str(d.date()) for d in s.index],
        }
    s = ctx.y[["slope", "f"]].rolling(5).mean().iloc[::-5].iloc[::-1].dropna()
    out["history"] = {
        "date": [str(d.date()) for d in s.index],
        "slope": [f(v, 3) for v in s["slope"]],
        "funds": [f(v, 3) for v in s["f"]],
    }
    return out


def main() -> None:
    ctx = C.build_context()
    t = C.turning_points(ctx)
    out = {
        "window": [str(ctx.days[0].date()), str(ctx.days[-1].date())],
        "cuts_checked": cuts_checked(ctx),
        "turning_points": rec(t, 2),
        "low_to_high": rec(C.low_to_high(ctx), 2),
        "low_to_high_funding": {
            f"{k:.2f}": f(
                C.low_to_high(ctx, ctx.y["f365"] - k, 6)["steepener_paid"].sum(), 2
            )
            for k in (0.0, 0.05, 0.10, 0.15, 0.20, 0.25)
        },
        "low_to_high_sum": {
            k: f(v, 3) for k, v in C.low_to_high(ctx, k=6).sum().items()
        },
        "same_volatility": {
            f"{k:.2f}": C.same_volatility(ctx, k)
            for k in (0.0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35)
        },
        "same_volatility_roll": C.same_volatility(ctx, 0.0, True),
        "distribution": distribution(ctx),
        "books": books(ctx),
        "pressure": pressure(ctx),
        "macro": macro(ctx),
        "state": state(ctx),
        "paths": paths(ctx),
    }
    (HERE / "results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1, default=str) + "\n"
    )
    show = {k: v for k, v in out.items() if k != "paths"}
    show["distribution"] = {
        k: v for k, v in out["distribution"].items() if k != "steepener_months"
    }
    show["pressure"] = {k: v for k, v in out["pressure"].items() if k != "quarters"}
    for k, v in show.items():
        print(f"== {k}\n{json.dumps(v, ensure_ascii=False, default=str)}")


if __name__ == "__main__":
    main()
