# 2026-12-15: written by researcher base-book-components (lead goal G137) on the plan committed in 5942d9b0.
"""IDEA-095 EDA: one @eda_check per row of eda_plan.md section 2, then the points the card must settle.

    DATA_LAKE_ROOT=<main checkout>/data_lake PYTHONPATH=. python -m knowledge.shared.eda run <this folder>
    DATA_LAKE_ROOT=... PYTHONPATH=. python <this folder>/checks.py      # the panels: results/panels.json

Everything ends on 2021-12-31, whatever clock the tool passes (training sandbox, DX136). The race and the books are run by
race.py, books.py and reads.py; the checks read their saved results and compute the descriptive rows here.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda.checks import Outcome, eda_check

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
spec = importlib.util.spec_from_file_location("g137_books", HERE / "books.py")
bk = importlib.util.module_from_spec(spec)
sys.modules["g137_books"] = bk
spec.loader.exec_module(bk)
rc = bk.rc
TD = 252
NAMED = {  # SPY's high and low of each fall, as in G136
    "2011-08": ("2011-07-22", "2011-08-08"),
    "2015-08": ("2015-08-17", "2015-08-25"),
    "2018-02": ("2018-01-26", "2018-02-08"),
    "2018-12": ("2018-12-03", "2018-12-24"),
    "2020-03": ("2020-02-19", "2020-03-23"),
}
REGIMES = ["equity_bear", "bear_rebound", "qe_expanding", "low_vol", "high_vol", "stock_bond_corr_positive"]  # fmt: skip


def saved(name: str) -> dict:
    return json.loads((OUT / f"{name}.json").read_text())


def build_context(clock=None):
    """The bench, the forecasts and the saved results. ``clock`` is not used: the bench reads to 2021-12-31 only."""
    from knowledge.shared.eda.data import load_regimes

    s = bk.load_all()
    end = str(s.b.CLOCK.date())
    raw = bk.parts(s)
    u = raw["stocks"]["uncut"]
    vol = bk.past_vol(u, s.ret)
    first = s.days.get_loc(u.index[0]) + 1
    sleeve = bk.simple(u, s.ret).iloc[first:]
    size = 1 / vol
    size *= sleeve.std() / bk.simple(u.mul(size, axis=0), s.ret).iloc[first:].std()
    return SimpleNamespace(
        s=s,
        raw=raw,
        runs=rc.races(s),
        sleeve=sleeve,
        size=size,  # of the volatility-sized sleeve; 1 = the fixed one, same volatility over all years
        held_size=size.reindex(s.days).ffill().shift(1).reindex(sleeve.index),
        rest=bk.simple(raw["rest"]["cut"], s.ret).iloc[first:],
        rf=s.ctx.rf.reindex(sleeve.index),
        regimes=load_regimes(REGIMES, clock=end).reindex(s.days),
        race=saved("race"),
        grid=saved("grid"),
        sized=saved("sized"),
        cand=saved("candidate"),
        reads=saved("reads"),
        curves=pd.read_csv(OUT / "candidate.csv.gz", index_col="date", parse_dates=True),
    )  # fmt: skip


def known(ctx, name: str) -> pd.Series:
    """The state known at the close before each session of the sleeve's return."""
    return ctx.regimes[name].shift(1).reindex(ctx.sleeve.index)


def share(x: float) -> float:
    return round(100 * float(x), 1)


# ------------------------------------------------------------------------------------------------ the chain
@eda_check(
    link="who",
    implication="Stocks lose when credit is tight, so their holders bear a risk others pay to shed",
    refuted_if="the mean month in the tenth of months when LQD loses most against IEF is above -1%",
)
def who_bad_times(ctx):
    r = ctx.s.ret.loc[ctx.sleeve.index]
    month = r.index.to_period("M")
    gap = (1 + r[["LQD", "IEF"]]).groupby(month).prod()
    gap = gap["LQD"] - gap["IEF"]
    ex = (1 + r[bk.STOCKS].mean(axis=1)).groupby(month).prod() - (1 + ctx.rf).groupby(
        month
    ).prod()
    worst = gap <= gap.quantile(0.10)
    x, all_ = float(ex[worst].mean()), float(ex.mean())
    return Outcome(
        "refuted" if x > -0.01 else "holds",
        {
            "mean_month_pct": share(x),
            "any_month_pct": share(all_),
            "months": int(worst.sum()),
            "negative": int((ex[worst] < 0).sum()),
        },
        "stocks fall with credit: the premium is pay for a real risk",
    )


@eda_check(
    link="pressure",
    implication="A loud month is followed by a loud month",
    refuted_if="rank correlation of ES volatility inside the day with SPY's next month is under 0.3",
)
def pressure_clusters(ctx):
    p = ctx.s.panels["SPY"].loc[ctx.s.window]
    y = rc.ahead(ctx.s.ret["SPY"], 21).reindex(p.index)
    ends = ctx.raw["rest"]["cut"].index.intersection(p.index)
    x = pd.DataFrame({"es": p["t22"], "own": p["c21"], "vix": p["vix"], "y": y}).loc[
        ends
    ]
    x = x.dropna()
    c = x.corr("spearman")["y"]
    return Outcome(
        "refuted" if c["es"] < 0.3 else "holds",
        {
            "rank_corr_es": round(float(c["es"]), 2),
            "own_closes": round(float(c["own"]), 2),
            "vix": round(float(c["vix"]), 2),
            "months": len(x),
        },
        "volatility comes in clusters; daily closes and VIX show it as well",
    )


def race_row(ctx, group: str, h: int) -> dict:
    g = ctx.race["gains"][f"{group}|{h}"]["both - closes"]
    return {
        "lower_pct": share(g["lower_by"]),
        "t": round(g["t"], 1),
        "years": f"{g['years_won']}/11",
        "no_2020": share(g["lower_by_no_2020"]),
        "helps": g["verdict"],
    }


@eda_check(
    link="trace",
    implication="The table improves the volatility forecast of the stock ETFs",
    refuted_if="the loss is not lower at either 5 or 21 sessions",
)
def trace_stocks(ctx):
    rows = {h: race_row(ctx, "stocks", h) for h in rc.HORIZONS}
    lower = [rows[h]["lower_pct"] > 0 for h in (5, 21)]
    return Outcome(
        "holds" if any(lower) else "refuted",
        {f"{h}_sessions": rows[h] for h in rows},
        "yes for the next one to two weeks, in every year; no for the next month, the horizon a monthly book uses",
    )


@eda_check(
    link="trace",
    implication="The same holds for Treasuries, gold and oil",
    refuted_if="the loss is not lower in any of the three groups",
)
def trace_others(ctx):
    rows = {
        f"{g}_{h}": race_row(ctx, g, h)
        for g in ("treasuries", "gold", "oil")
        for h in (5, 21)
    }
    return Outcome(
        "holds" if any(r["lower_pct"] > 0 for r in rows.values()) else "refuted",
        rows,
        "gold and oil yes, also for the next month; Treasuries no, because of March 2020",
    )


@eda_check(
    link="returns",
    implication="More in stocks raises the return for the risk taken and does not deepen the fall",
    refuted_if="no size beats the recorded book on both Sharpe and Calmar over 2005 to 2021",
)
def returns_size(ctx):
    n = ctx.grid["numbers"]
    base = n["recorded"]["vol10"]
    out = {
        "recorded": [round(base[k], 2) for k in ("sharpe", "calmar")]
        + [share(base["max_dd"])]
    }
    wins = []
    for z in ("10", "20", "40"):
        x = n[f"{z}|fixed|rest|off"]["vol10"]
        out[f"{z}_pct"] = [round(x[k], 2) for k in ("sharpe", "calmar")] + [share(x["max_dd"])]  # fmt: skip
        wins.append(x["sharpe"] > base["sharpe"] and x["calmar"] > base["calmar"])
    return Outcome(
        "holds" if any(wins) else "refuted",
        out,
        "[Sharpe, Calmar, deepest fall %] at 10% volatility: 10% in stocks ties, 20% and 40% are worse",
    )


@eda_check(
    link="returns",
    implication="Sizing by a forecast lowers the deepest fall at the same volatility, the better forecast more",
    refuted_if="the fall is not smaller with any forecast",
)
def returns_sizing(ctx):
    n, base = ctx.sized["numbers"], ctx.sized["numbers"]["fixed"]["vol10"]
    rows = {k: v["vol10"] for k, v in n.items() if "|" in k}
    smaller = {k: v["max_dd"] - base["max_dd"] for k, v in rows.items() if v["max_dd"] > base["max_dd"]}  # fmt: skip
    ranges = [ctx.sized["against_fixed"][k]["vol10"]["max_dd"] for k in rows]
    better = sum(v["sharpe"] > base["sharpe"] for v in rows.values())
    sure = sum(r[1] > 0 for r in ranges)
    return Outcome(
        "refuted" if not smaller else "undecided",
        {
            "rows": len(rows),
            "fall_smaller": len(smaller),
            "best_by_points": share(max(smaller.values(), default=0)),
            "range_clear_of_zero": sure,
            "sharpe_higher": better,
            "sharpe_fixed": round(base["sharpe"], 2),
            "sharpe_sized": [
                round(min(v["sharpe"] for v in rows.values()), 2),
                round(max(v["sharpe"] for v in rows.values()), 2),
            ],
        },
        "2011 to 2021: some rows fall less, none beyond chance, and every one has a lower Sharpe ratio",
    )


# ------------------------------------------------------------------------------------------------ when it fails
@eda_check(
    link="failure:equity_bear",
    implication="In a long bear market the larger sleeve loses more than the book can make up",
    refuted_if="reported, no line: candidate against the recorded book and 60/40, 2007-10-09 to 2009-03-09",
)
def fail_bear(ctx):
    f = ctx.curves
    out = {}
    for c in ("candidate", "recorded", "60/40", "SPY"):
        ex = f[c] - f["cash"]
        k = 0.10 / (ex.std() * np.sqrt(TD))
        r = (f["cash"] + k * ex).loc["2007-10-10":"2009-03-09"]
        out[c] = share((1 + r).prod() - 1)
    worse = out["candidate"] < out["recorded"] and out["candidate"] > out["60/40"]
    return Outcome(
        "holds" if worse else "refuted",
        out,
        "% at 10% volatility: the trend score had most of the stocks sold",
    )


@eda_check(
    link="failure:bear_rebound",
    implication="The market turns within days and a sleeve cut for volatility misses it",
    refuted_if="reported, no line: size of the volatility-sized sleeve on bear_rebound days against the fixed one",
)
def fail_rebound(ctx):
    on = known(ctx, "bear_rebound") == 1
    ex = ctx.sleeve - ctx.rf
    missed = ((1 - ctx.held_size) * ex)[on]
    size = float(ctx.held_size[on].mean())
    return Outcome(
        "holds" if size < 2 / 3 else "refuted",
        {
            "days": int(on.sum()),
            "mean_size": round(size, 2),
            "sleeve_return_those_days_pct": share(ex[on].sum()),
            "missed_pct": share(missed.sum()),
        },
        "cut to under half just when the sleeve earned most",
    )


@eda_check(
    link="failure:qe_expanding",
    implication="A central bank ends the selling and the forecast stays too high for weeks",
    refuted_if="reported, no line: realized over forecast volatility of SPY, next 21 sessions, inside and outside",
)
def fail_qe(ctx):
    f = ctx.runs[("SPY", 21)]
    f = f[f["scored"]]
    q = np.sqrt(f["v"] / f["closes|out|var"])
    on = ctx.regimes["qe_expanding"].reindex(q.index) == 1
    a, b = float(q[on].median()), float(q[~on].median())
    return Outcome(
        "holds" if a < b else "refuted",
        {"inside": round(a, 2), "outside": round(b, 2), "days_inside": int(on.sum())},
        "median of realized over forecast: too high everywhere, no more so inside",
    )


@eda_check(
    link="failure:low_vol",
    implication="A shock out of a calm market finds the sleeve at its largest",
    refuted_if="reported, no line: size the close before SPY's ten worst days with VIX under 20",
)
def fail_calm(ctx):
    vix = ctx.s.vix.shift(1).reindex(ctx.sleeve.index)
    spy = ctx.s.ret["SPY"].reindex(ctx.sleeve.index)
    worst = spy[vix < 20].nsmallest(10)
    size = ctx.held_size[worst.index]
    return Outcome(
        "holds" if size.mean() >= 1.3 else "refuted",
        {
            "mean_size": round(float(size.mean()), 2),
            "smallest": round(float(size.min()), 2),
            "largest": round(float(size.max()), 2),
            "mean_day_pct": share(worst.mean()),
            "dates": [str(d.date()) for d in sorted(worst.index)],
        },
        "1 = the fixed size; the sized sleeve is largest when the shock comes",
    )


@eda_check(
    link="failure:stock_bond_corr_positive",
    implication="Stocks and bonds fall together, so the rest of the book does not cushion the sleeve",
    refuted_if="reported, no line: correlation of the sleeve and the rest, inside and outside the state",
)
def fail_no_hedge(ctx):
    on = known(ctx, "stock_bond_corr_positive")
    a = float(ctx.sleeve[on == 1].corr(ctx.rest[on == 1]))
    b = float(ctx.sleeve[on == 0].corr(ctx.rest[on == 0]))
    return Outcome(
        "holds" if a - b >= 0.2 else "refuted",
        {
            "inside": round(a, 2),
            "outside": round(b, 2),
            "days_inside": int((on == 1).sum()),
        },
        "the rest as the trend score leaves it, against the stock sleeve",
    )


# ------------------------------------------------------------------------------------------------ points to settle
@eda_check(
    link="failure:coverage",
    implication="Point to settle: the inputs cover the years",
    refuted_if="a root misses more than a quarter of its rows, or a curve has a hole",
)
def coverage(ctx):
    c = ctx.race["coverage"]
    return Outcome(
        "refuted" if max(v["missing"] for v in c.values()) > 0.25 else "holds",
        {
            k: {
                "missing_pct": share(v["missing"]),
                "same_22_days_corr": round(v["same_22_days"], 2),
            }
            for k, v in c.items()
        },
        "gold misses a fifth of its rows; those days use closes, nothing is filled in",
    )


@eda_check(
    link="trace",
    implication="Point to settle: what a table row one session fresher would be worth",
    refuted_if="reported, no line",
)
def faster_lag(ctx):
    f = ctx.race["faster"]
    return Outcome(
        "holds",
        {
            f"stocks_{h}": [
                share(f[f"stocks|{h}"][k]["lower_by"]) for k in ("as_used", "fresher")
            ]
            for h in rc.HORIZONS
        },
        "[as used, one session fresher] % lower loss: four points more; known at 17:00, before the next open",
    )


@eda_check(
    link="trace",
    implication="Point to settle: the table still adds once VIX is known",
    refuted_if="SPY: the loss is not lower with the table on top of closes and VIX, at 5 or at 21 sessions",
)
def known_vix(ctx):
    v = ctx.race["vix"]
    adds = {h: v[h]["table_on_top"] for h in v}
    sure = any(x["verdict"] == "yes" for x in adds.values())
    return Outcome(
        "holds" if sure else "refuted",
        {
            f"{h}_sessions": {
                "table_adds_pct": share(x["lower_by"]),
                "t": round(x["t"], 1),
                "vix_adds_pct": share(v[h]["vix_on_top"]["lower_by"]),
            }
            for h, x in adds.items()
        },
        "VIX, free and daily, already holds what the table knows about stocks",
    )


@eda_check(
    link="failure:limits",
    implication="Point to settle: the book reaches 10% volatility inside the limits in force",
    refuted_if="its volatility with all limits on is under 9%",
)
def limits_at_size(ctx):
    n, b = ctx.cand["numbers"], ctx.cand["books"]
    ladder = [k for k in bk.LADDER]
    out = {
        k: [
            share(n[k]["raw"]["vol"]),
            share(n[k]["raw"]["excess"]),
            round(n[k]["raw"]["sharpe"], 2),
            share(n[k]["raw"]["max_dd"]),
            round(b[k]["gross_mean"], 2),
        ]
        for k in ladder
    }
    return Outcome(
        "refuted" if n[ladder[-1]]["raw"]["vol"] < 0.09 else "holds",
        out,
        "[volatility %, over cash % a year, Sharpe, deepest fall %, capital used], one limit more per row",
    )


@eda_check(
    link="failure:power",
    implication="Point to settle: what 2022 to September 2025 can show",
    refuted_if="the chance to pass is under 0.10, the line of DX130",
)
def power(ctx):
    h = ctx.reads["holdout"]["candidate_out_of_year"]["averaged"]
    best = h["documented|14"]
    return Outcome(
        "refuted" if best < 0.10 else "holds",
        {
            "novel_14_tests": round(h["novel|14"], 3),
            "documented_14_tests": round(best, 3),
            "novel_1_test": round(h["novel|1"], 3),
            "documented_1_test": round(h["documented|1"], 3),
            "beats_6040": round(h["beats_6040"], 2),
        },
        "45 months; the recorded book and its variants have already been read on these years",
    )


# ------------------------------------------------------------------------------------------------ panels
def panels(ctx) -> dict:
    """P1, P3, P4, P8 beyond what race.json holds."""
    out: dict = {"p1": {}, "p3": {}, "p4_events": [], "p4_regimes": {}, "p8": {}}
    for root, t in (("ES", "SPY"), ("ZN", "IEF"), ("GC", "GLD"), ("CL", "USO")):
        p = ctx.s.panels[t].loc[ctx.s.window]
        v = 100 * np.exp(p["t1"].dropna())
        out["p1"][root] = {
            "median": float(v.median()),
            "p99": float(v.quantile(0.99)),
            "largest": float(v.max()),
            "largest_on": str(v.idxmax().date()),
            "overnight_share": float(p["overnight"].median()),
            "missing": float(p["t1"].isna().mean()),
        }
    for g in rc.GROUPS:
        for h in (5, 21):
            sc = ctx.race["scores"][f"{g}|{h}"]["all"]
            out["p3"][f"{g}|{h}"] = {m: sc[m]["out"]["twice"] for m in ("std63", "closes", "table", "both")}  # fmt: skip
    f5, f21 = ctx.runs[("SPY", 5)], ctx.runs[("SPY", 21)]
    days = f21.index
    for name, (high, low) in NAMED.items():
        i = days.get_loc(pd.Timestamp(high))
        row = {"fall": name, "high": high, "low": low}
        for tag, j in (("at_high", i), ("day_5", i + 5), ("day_10", i + 10)):
            for h, f in ((5, f5), (21, f21)):
                x = f.iloc[j]
                row[f"{tag}_{h}"] = {"came": 100 * float(np.sqrt(x["v"])), **{m: 100 * float(np.sqrt(x[f"{m}|out|var"])) for m in ("std63", "closes", "both")}}  # fmt: skip
        out["p4_events"].append(row)
    for name in ("low_vol", "high_vol", "qe_expanding"):
        on = ctx.regimes[name].reindex(days) == 1
        for h in (5, 21):
            lo, base = [], []
            for t in rc.GROUPS["stocks"]:
                f = ctx.runs[(t, h)]
                f = f[f["scored"] & on]
                a = rc.qlike(f["v"], f["both|out|var"])
                b = rc.qlike(f["v"], f["closes|out|var"])
                lo.append((b - a).mean())
                base.append(b.mean())
            out["p4_regimes"][f"{name}|{h}"] = {"days": int(on.sum()), "lower_by": float(np.mean(lo) / np.mean(base))}  # fmt: skip
    # what each state did to the candidate, 60/40 and the recorded book, all at 10% volatility (state known the day before)
    f = ctx.curves
    ex = f.sub(f["cash"], axis=0).drop(columns="cash")
    ex = ex * (0.10 / (ex.std() * np.sqrt(TD)))
    out["candidate_by_state"] = {}
    for name in REGIMES:
        on = known(ctx, name).reindex(ex.index) == 1
        out["candidate_by_state"][name] = {
            "days": int(on.sum()),
            "share": float(on.mean()),
            **{
                c: [float(ex.loc[on, c].mean() * TD), float(ex.loc[~on, c].mean() * TD)]
                for c in ("candidate", "candidate_out_of_year", "recorded", "60/40")
            },
        }
    out["p8"] = ctx.race["alike"]["both"]
    out["sleeve_size"] = {
        "lowest": [str(ctx.size.idxmin().date()), float(ctx.size.min())],
        "highest": [str(ctx.size.idxmax().date()), float(ctx.size.max())],
    }
    return out


if __name__ == "__main__":
    (OUT / "panels.json").write_text(
        json.dumps(rc.clean(panels(build_context())), indent=1) + "\n"
    )
