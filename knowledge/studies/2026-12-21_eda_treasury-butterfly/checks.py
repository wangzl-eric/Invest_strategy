"""IDEA-109 EDA — the card's own analyses (eda_plan.md §3). One @eda_check per descriptive row of the plan.

2026-12-21: written by researcher session rf-team-g160-bond-state (G228), after the plan was committed (a4afd2ae,
§9 144b568f) and before any look was recorded. Series: flydata.py (§1).

Two windows. Rows that read the fly's structure (auctions, supply, neutrality, the cash match, dislocation size, the
steps at rolls) read to the exploratory cutoff 2025-09-30, as the plan's rows say. Rows that read the book's return or
the strength of the reversion (reversion_speed, the episodes, the failure rows) stop at 2021-12-31: plan §9 keeps
2022-01 to 2024-01 unseen for the final run's verdict, and policy_turns_up already says "2022 not read".
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import check_clock, load_regimes, train_end

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
_spec = importlib.util.spec_from_file_location("idea109_flydata", HERE / "flydata.py")
flydata = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(flydata)

LOOKS_FILE = HERE / "p7_looks.json"
DETAIL_FILE = HERE / "data" / "p7_detail.json"
PANELS_FILE = HERE / "data" / "panels.json"

PROXIES = [
    "vol_spike",
    "high_vol",
    "hiking_cycle",
    "rates_falling",
    "qe_expanding",
    "zero_rates",
]
#: §4 episodes (first and last session whose return counts)
EPISODES = {
    "F1": ("2011-08-01", "2011-08-31"),
    "F2": ("2013-05-01", "2013-07-31"),
    "F3": ("2014-10-14", "2014-10-17"),
    "F4": ("2016-11-08", "2016-12-15"),
    "F5": ("2020-03-02", "2020-04-09"),
}
HALVES = (("2012-09", "2016-06"), ("2016-07", "2021-12"))
WIN = 5  # sessions either side of an auction


# --------------------------------------------------------------------------- context


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    when = check_clock(clock)
    d = flydata.build(when)
    reg = load_regimes(PROXIES, clock=when).reindex(d.index, method="ffill")
    return SimpleNamespace(when=when, d=d, reg=reg, m=month_table(d))


def month_table(d: pd.DataFrame) -> pd.DataFrame:
    """Monthly sums of the book (months whose every session has a position: first 2012-09), on the month's last session."""
    has = d["book_gross"].notna()
    full = has.groupby(d.index.to_period("M")).transform("all")
    x = d[full]
    cols = ["book_gross", "book_net1", "book_net2", "cost1", "r_tilde"]
    g = x[cols].groupby(x.index.to_period("M"))
    m = g.sum()
    m.index = pd.DatetimeIndex(g.apply(lambda f: f.index[-1]))
    m["n"] = g.size().to_numpy()
    m["period"] = m.index.to_period("M")
    return m


def train(x: pd.DataFrame) -> pd.DataFrame:
    return x[x.index <= train_end()]


def nw_mean(x: pd.Series, lags: int = 1) -> dict:
    from knowledge.shared.eda.stats import mean_nw

    r = mean_nw(x.dropna(), lags=lags)
    return {"mean": float(r["mean"]), "t": float(r["t"]), "n": int(r["n"])}


def path_stats(r: pd.Series) -> dict:
    """Value path of a book earning r each session, starting at 1: end and trough in % of the book."""
    p = (1 + r.fillna(0.0)).cumprod()
    return {
        "end_pct": float(100 * (p.iloc[-1] - 1)),
        "trough_pct": float(100 * (p.min() - 1)),
        "sessions": int(len(r)),
    }


def max_drawdown(r: pd.Series) -> float:
    p = (1 + r.fillna(0.0)).cumprod()
    return float(100 * (p / p.cummax() - 1).min())


def episode_stats(ctx) -> dict:
    d = ctx.d
    m = train(ctx.m)
    month_mean = float(m["book_net1"].mean())
    out = {
        "month_mean_net1_train_pct": 100 * month_mean,
        "first_book_session": str(d["book_gross"].first_valid_index().date()),
    }
    for k, (a, b) in EPISODES.items():
        x = d.loc[a:b]
        row = {"window": [a, b]}
        if x["book_net1"].notna().any():
            row["book"] = path_stats(x["book_net1"])
            row["book"]["months_of_mean"] = (
                float(-row["book"]["trough_pct"] / (100 * month_mean))
                if month_mean > 0
                else None
            )
            row["mean_abs_q"] = float(x["q"].abs().mean())
        else:
            row["book"] = None
            row["note"] = "before the first score (2012-08-29): no position"
        if (
            x["r_tilde"].notna().any()
        ):  # the fly at full size, either sign: what a fully loaded position could lose
            row["fly_long_full"] = path_stats(x["r_tilde"])
            row["fly_short_full"] = path_stats(-x["r_tilde"])
        else:
            row["fly_long_full"] = row["fly_short_full"] = None
            row[
                "note"
            ] = "before the first vol-scaled fly return (2011-09-01): nothing to size"
        row["max_abs_z"] = float(x["z"].abs().max()) if x["z"].notna().any() else None
        out[k] = row
    worst = min(
        v["book"]["trough_pct"]
        for k, v in out.items()
        if k in EPISODES and v.get("book")
    )
    out["worst_episode_loss_pct"] = worst
    out["fails_10pct_line"] = bool(worst < -10)
    tr = train(d)
    yr = float(252 * tr["book_net1"].mean())
    out["year_mean_net1_train_pct"] = 100 * yr
    out["not_worth_a_sleeve"] = bool(100 * yr < 0.5)
    bm = m["book_net1"]
    out["skew_daily_train"] = float(tr["book_net1"].skew())
    out["skew_monthly_train"] = float(bm.skew())
    out["worst5_months"] = {
        str(p): float(100 * v)
        for p, v in zip(m.loc[bm.nsmallest(5).index, "period"], bm.nsmallest(5))
    }
    return out


def state_split(d: pd.DataFrame, state: pd.Series, col: str = "book_net1") -> dict:
    x = pd.concat([d[col], state], axis=1).dropna()
    x.columns = ["r", "s"]
    out = {}
    for lab, v in (("in", 1.0), ("out", 0.0)):
        r = x.loc[x["s"] == v, "r"]
        out[lab] = {
            "sessions": int(len(r)),
            "sum_pct": float(100 * r.sum()),
            "mean_year_pct": float(100 * 252 * r.mean()) if len(r) else None,
            "max_drawdown_pct": max_drawdown(r) if len(r) else None,
        }
    return out


# --------------------------------------------------------------------------- who and pressure


def auction_dates(clock, tenor: str) -> pd.DatetimeIndex:
    from alpha_research.quant_data.lake import scan

    a = scan(
        kind="auctions",
        universe="us_treasury",
        provider="official",
        start=pd.Timestamp(flydata.START),
        end=pd.Timestamp(clock),
        filters={"tenor": [tenor]},
    )
    return pd.DatetimeIndex(sorted(pd.to_datetime(a["reference_date"]).unique()))


def auction_path(r: pd.Series, dates: pd.DatetimeIndex) -> dict:
    """Cumulative r from the close of session -5 to sessions -4..+5 around each auction session."""
    r = r.dropna()
    idx = r.index
    rows = []
    for dt in dates:
        i = idx.searchsorted(dt)
        if i - WIN < 0 or i + WIN >= len(idx):
            continue
        seg = r.iloc[i - WIN + 1 : i + WIN + 1].to_numpy()
        rows.append(np.cumsum(seg))
    A = np.array(rows)
    mean, se = A.mean(axis=0), A.std(axis=0, ddof=1) / np.sqrt(len(A))
    offs = list(range(-WIN + 1, WIN + 1))
    into, after = A[:, WIN - 1], A[:, -1] - A[:, WIN - 1]
    return {
        "auctions": int(len(A)),
        "offsets": offs,
        "mean_bp": [float(1e4 * x) for x in mean],
        "se_bp": [float(1e4 * x) for x in se],
        "into_bp": float(1e4 * into.mean()),
        "into_se_bp": float(1e4 * into.std(ddof=1) / np.sqrt(len(A))),
        "after_bp": float(1e4 * after.mean()),
        "after_se_bp": float(1e4 * after.std(ddof=1) / np.sqrt(len(A))),
        "within_one_se_everywhere": bool(np.all(np.abs(mean) < se)),
    }


@eda_check(
    link="who",
    implication="Supply in one tenor moves its price: the belly cheapens into 5-year auctions and recovers after",
    refuted_if="the path stays within one standard error of zero for the 5-year auctions",
)
def auction_cheapening(ctx):
    r = ctx.d["r_tilde"]
    out = {t: auction_path(r, auction_dates(ctx.when, t)) for t in ("5Y", "2Y", "10Y")}
    f = out["5Y"]
    if f["within_one_se_everywhere"]:
        status = "refuted"
    elif f["into_bp"] < -f["into_se_bp"]:
        status = "holds"
    else:
        status = "undecided"
    note = (
        f"long fly from session -4 to the 5-year auction: {f['into_bp']:+.1f} bp (se {f['into_se_bp']:.1f}, "
        f"{f['auctions']} auctions), after to +5: {f['after_bp']:+.1f} bp; into 2-year auctions {out['2Y']['into_bp']:+.1f} bp, "
        f"10-year {out['10Y']['into_bp']:+.1f} bp (fly at 5% vol, 2011-09 to 2025-09)"
    )
    return Outcome(status, out, note)


def year_block_interval(
    x: pd.Series, y: pd.Series, draws: int = 2000, seed: int = 109
) -> list:
    """95% interval of the Spearman correlation, resampling calendar years (descriptive; decides nothing)."""
    z = pd.concat([x, y], axis=1).dropna()
    years = z.index.year.unique()
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(draws):
        pick = rng.choice(years, size=len(years), replace=True)
        s = pd.concat([z[z.index.year == yy] for yy in pick])
        vals.append(s.iloc[:, 0].corr(s.iloc[:, 1], method="spearman"))
    return [float(np.nanpercentile(vals, 2.5)), float(np.nanpercentile(vals, 97.5))]


@eda_check(
    link="pressure",
    implication="More 5-year supply leaves the belly cheaper (Greenwood & Vayanos, by tenor)",
    refuted_if="positive, with the interval above zero",
)
def supply_tilt(ctx):
    from alpha_research.quant_data.lake import scan

    a = scan(
        kind="auctions",
        universe="us_treasury",
        provider="official",
        start=pd.Timestamp(flydata.START),
        end=pd.Timestamp(ctx.when),
        filters={"tenor": ["2Y", "5Y", "10Y"]},
    )
    a["month"] = pd.to_datetime(a["reference_date"]).dt.to_period("M")
    amt = a.pivot_table(
        index="month", columns="tenor", values="offering_amt", aggfunc="sum"
    ).fillna(0.0)
    tr3 = amt.rolling(3).sum()
    share = (tr3["5Y"] / tr3.sum(axis=1)).dropna()
    z = ctx.d["z"].dropna()
    zme = z.groupby(z.index.to_period("M")).last()
    j = pd.concat([share.rename("share"), zme.rename("z")], axis=1).dropna()
    j.index = j.index.to_timestamp("M")
    rho = float(j["share"].corr(j["z"], method="spearman"))
    ci = year_block_interval(j["share"], j["z"])
    if rho > 0 and ci[0] > 0:
        status = "refuted"
    elif rho < 0 and ci[1] < 0:
        status = "holds"
    else:
        status = "undecided"
    nums = {
        "months": int(len(j)),
        "spearman": rho,
        "year_block_95": ci,
        "share_5y_mean": float(j["share"].mean()),
        "share_5y_range": [float(j["share"].min()), float(j["share"].max())],
        "spearman_train": float(
            train(j)["share"].corr(train(j)["z"], method="spearman")
        ),
    }
    note = (
        f"Spearman of the 5-year share of 2/5/10-year offerings (trailing 3 months) with the fly's z at month end: "
        f"{rho:+.2f} (year-block 95% {ci[0]:+.2f} to {ci[1]:+.2f}, {len(j)} months; descriptive interval)"
    )
    return Outcome(status, nums, note)


# --------------------------------------------------------------------------- trace


def variance_ratio(r: pd.Series, k: int) -> float:
    r = r.dropna()
    s = r.rolling(k).sum().dropna()
    return float(s.var() / (k * r.var()))


def half_life_by_year(P: pd.Series) -> dict:
    out = {}
    for y, x in P.dropna().groupby(P.dropna().index.year):
        if len(x) < 120:
            continue
        v = (x - x.mean()).to_numpy()
        phi = float(np.dot(v[1:], v[:-1]) / np.dot(v[:-1], v[:-1]))
        out[int(y)] = float(-np.log(2) / np.log(phi)) if 0 < phi < 1 else None
    return out


@eda_check(
    link="trace",
    implication="The fly mean-reverts over weeks (training period only; plan §9 keeps 2022-01 to 2024-01 unseen)",
    refuted_if="VR(60) >= 1 over the training period",
)
def reversion_speed(ctx):
    tr = train(ctx.d)
    r = tr["r_tilde"]
    vr = {f"VR{k}": variance_ratio(r, k) for k in (5, 20, 60)}
    hl = half_life_by_year(tr["P"])
    inside = [v for v in hl.values() if v is not None and 10 <= v <= 60]
    nums = {
        **vr,
        "half_life_by_year": hl,
        "years_with_half_life_10_60": len(inside),
        "years": len(hl),
    }
    if vr["VR60"] >= 1:
        status = "refuted"
    elif vr["VR20"] < 1 and vr["VR60"] < 1 and len(inside) > len(hl) / 2:
        status = "holds"
    else:
        status = "undecided"
    note = (
        f"VR(5) {vr['VR5']:.2f}, VR(20) {vr['VR20']:.2f}, VR(60) {vr['VR60']:.2f} (2011-09 to 2021-12); "
        f"AR(1) half-life 10 to 60 sessions in {len(inside)} of {len(hl)} years"
    )
    return Outcome(status, nums, note)


@eda_check(
    link="trace",
    implication="The weights remove the level and the slope",
    refuted_if="R^2 over 30% in most years",
)
def neutrality(ctx):
    d = ctx.d.dropna(subset=["r_tilde", "ZN", "ZT"])
    out = {}
    for y, x in d.groupby(d.index.year):
        X = np.column_stack([np.ones(len(x)), x["ZN"], x["ZN"] - x["ZT"]])
        yy = x["r_tilde"].to_numpy()
        beta, *_ = np.linalg.lstsq(X, yy, rcond=None)
        res = yy - X @ beta
        out[int(y)] = float(1 - res.var() / yy.var())
    tr = {y: v for y, v in out.items() if y <= 2021}
    over30 = sum(v > 0.30 for v in tr.values())
    under10 = sum(v < 0.10 for v in tr.values())
    status = (
        "refuted"
        if over30 > len(tr) / 2
        else ("holds" if under10 > len(tr) / 2 else "undecided")
    )
    nums = {
        "r2_by_year": out,
        "training_years": len(tr),
        "years_r2_under_10pct": under10,
        "years_r2_over_30pct": over30,
    }
    note = (
        f"R^2 of the fly on ZN and ZN-ZT, per year: under 10% in {under10} of {len(tr)} training years, over 30% in "
        f"{over30}; median {np.median(list(out.values())):.1%} over 2011-2025"
    )
    return Outcome(status, nums, note)


def cash_fly(clock) -> pd.Series:
    """-(2 y5 - y2 - y10) by the date the yield was observed (FRED DGS, percent), for a same-day comparison."""
    from alpha_research.quant_data.research import load

    f = load("fred", ["DGS2", "DGS5", "DGS10"], flydata.START, clock)
    w = f.pivot_table(index="reference_date", columns="id", values="value")
    w.index = pd.to_datetime(w.index)
    return -(2 * w["DGS5"] - w["DGS2"] - w["DGS10"])


@eda_check(
    link="trace",
    implication="The futures fly is the cash curve's curvature, not delivery noise",
    refuted_if="correlation below 0.3",
)
def futures_vs_cash(ctx):
    d = ctx.d
    cf = cash_fly(ctx.when).diff()
    j = pd.concat([d["r_fly"], cf.rename("cash")], axis=1).dropna()
    rho = float(j.corr().iloc[0, 1])
    rho_tr = float(train(j).corr().iloc[0, 1])
    wk = j.resample("W-FRI").sum()
    rho_w = float(wk.corr().iloc[0, 1])
    status = "refuted" if rho < 0.3 else ("holds" if rho > 0.6 else "undecided")
    nums = {
        "corr_daily": rho,
        "corr_daily_train": rho_tr,
        "corr_weekly": rho_w,
        "sessions": int(len(j)),
    }
    nums.update(roll_steps(ctx))
    note = (
        f"correlation of the daily futures fly with minus the change of the cash fly 2y5-y2-y10: {rho:.2f} "
        f"(training {rho_tr:.2f}; weekly sums {rho_w:.2f}; {len(j)} sessions)"
    )
    return Outcome(status, nums, note)


@eda_check(
    link="pressure",
    implication="Dislocations are larger when arbitrage capital is scarce (Hu, Pan & Wang)",
    refuted_if="smaller in high_vol",
)
def dislocation_by_capital(ctx):
    d = ctx.d
    vol21 = d["r_fly"].rolling(21).std() * np.sqrt(252)
    j = pd.concat(
        [
            vol21.rename("vol"),
            d["z"].abs().rename("absz"),
            ctx.reg["high_vol"].rename("s"),
        ],
        axis=1,
    ).dropna()
    g = j.groupby("s")[["vol", "absz"]].mean()
    n = j.groupby("s").size()
    nums = {
        "vol21_unscaled_pct": {
            "in": float(100 * g.loc[1.0, "vol"]),
            "out": float(100 * g.loc[0.0, "vol"]),
        },
        "mean_abs_z": {
            "in": float(g.loc[1.0, "absz"]),
            "out": float(g.loc[0.0, "absz"]),
        },
        "sessions": {"in": int(n.get(1.0, 0)), "out": int(n.get(0.0, 0))},
    }
    larger = (
        g.loc[1.0, "vol"] > g.loc[0.0, "vol"]
        and g.loc[1.0, "absz"] > g.loc[0.0, "absz"]
    )
    smaller = (
        g.loc[1.0, "vol"] < g.loc[0.0, "vol"]
        and g.loc[1.0, "absz"] < g.loc[0.0, "absz"]
    )
    status = "holds" if larger else ("refuted" if smaller else "undecided")
    note = (
        f"in high_vol sessions the unscaled fly's 21-session vol {nums['vol21_unscaled_pct']['in']:.2f}% a year vs "
        f"{nums['vol21_unscaled_pct']['out']:.2f}%; mean |z| {nums['mean_abs_z']['in']:.2f} vs {nums['mean_abs_z']['out']:.2f}"
    )
    return Outcome(status, nums, note)


# --------------------------------------------------------------------------- failure rows


@eda_check(
    link="failure:vol_spike",
    implication="De-leveraging widens dislocations before they close: the episodes sized at the fixed risk unit (5% vol)",
    refuted_if="any one episode's loss at the fixed size is more than 10% of the book (fails the 10% line)",
)
def episodes(ctx):
    e = episode_stats(ctx)
    status = "refuted" if e["fails_10pct_line"] else "holds"
    parts = []
    for k in EPISODES:
        v = e[k]
        parts.append(
            f"{k} {v['book']['trough_pct']:+.2f}%"
            if v["book"]
            else f"{k} (before the series starts)"
        )
    note = (
        "book troughs at 5% vol, net 1x: "
        + ", ".join(parts)
        + f"; training mean {e['year_mean_net1_train_pct']:+.2f}% a year (not worth a sleeve: {e['not_worth_a_sleeve']})"
    )
    return Outcome(status, e, note)


@eda_check(
    link="failure:hiking_cycle",
    implication="A tightening turn moves the shape for a reason that lasts: the book does worse in hiking_cycle",
    refuted_if="it sizes the failure (training only, 2022 not read)",
)
def policy_turns_up(ctx):
    s = state_split(train(ctx.d), ctx.reg["hiking_cycle"])
    worse = (
        s["in"]["sessions"] > 0 and s["in"]["mean_year_pct"] < s["out"]["mean_year_pct"]
    )
    note = (
        f"book net 1x in hiking_cycle: {s['in']['mean_year_pct']:+.2f}% a year over {s['in']['sessions']} sessions "
        f"(max drawdown {s['in']['max_drawdown_pct']:.2f}%), rest {s['out']['mean_year_pct']:+.2f}%"
        if s["in"]["sessions"]
        else "no hiking_cycle session in the book's training window"
    )
    return Outcome("holds" if worse else "undecided", s, note)


@eda_check(
    link="failure:rates_falling",
    implication="An easing turn does the same from the other side: the book does worse in rates_falling",
    refuted_if="it sizes the failure (training only)",
)
def policy_turns_down(ctx):
    s = state_split(train(ctx.d), ctx.reg["rates_falling"])
    worse = (
        s["in"]["sessions"] > 0 and s["in"]["mean_year_pct"] < s["out"]["mean_year_pct"]
    )
    note = (
        f"book net 1x in rates_falling: {s['in']['mean_year_pct']:+.2f}% a year over {s['in']['sessions']} sessions "
        f"(max drawdown {s['in']['max_drawdown_pct']:.2f}%), rest {s['out']['mean_year_pct']:+.2f}%"
    )
    return Outcome("holds" if worse else "undecided", s, note)


def spells(flag: pd.Series) -> list:
    """Lengths of runs of True."""
    f = flag.astype(int).to_numpy()
    out, n = [], 0
    for v in f:
        if v:
            n += 1
        elif n:
            out.append(n)
            n = 0
    if n:
        out.append(n)
    return out


@eda_check(
    link="failure:qe_expanding",
    implication="Fed buying by bucket holds a dislocation in place: longer |z| > 1.5 spells and a lower return",
    refuted_if="it sizes the failure (training only)",
)
def qe_buckets(ctx):
    tr = train(ctx.d).dropna(subset=["z"])
    s = ctx.reg["qe_expanding"].reindex(tr.index)
    far = tr["z"].abs() > 1.5
    out = {}
    for lab, v in (("in", 1.0), ("out", 0.0)):
        sp = spells(far & (s == v))
        out[lab] = {
            "spells": len(sp),
            "mean_spell_sessions": float(np.mean(sp)) if sp else None,
        }
    out["book"] = state_split(tr, s)
    longer = (out["in"]["mean_spell_sessions"] or 0) > (
        out["out"]["mean_spell_sessions"] or 0
    )
    lower = (
        out["book"]["in"]["mean_year_pct"] is not None
        and out["book"]["in"]["mean_year_pct"] < out["book"]["out"]["mean_year_pct"]
    )
    note = (
        f"|z| > 1.5 spells: {out['in']['spells']} in qe_expanding (mean {out['in']['mean_spell_sessions'] or 0:.1f} sessions) "
        f"vs {out['out']['spells']} outside (mean {out['out']['mean_spell_sessions'] or 0:.1f}); book "
        f"{out['book']['in']['mean_year_pct'] or 0:+.2f}% a year in vs {out['book']['out']['mean_year_pct']:+.2f}% out"
    )
    return Outcome("holds" if (longer and lower) else "undecided", out, note)


@eda_check(
    link="failure:zero_rates",
    implication="At zero rates the 2-year is pinned: ZT's weight near zero in the state",
    refuted_if="it sizes the failure; a power warning if most training sessions are in it",
)
def zero_rates(ctx):
    tr = train(ctx.d).dropna(subset=["a"])
    s = ctx.reg["zero_rates"].reindex(tr.index)
    share = float(s.mean())
    a_in, a_out = float(tr.loc[s == 1, "a"].mean()), float(tr.loc[s == 0, "a"].mean())
    out = {
        "share_training_sessions": share,
        "a_mean": {"in": a_in, "out": a_out},
        "a_sd": {
            "in": float(tr.loc[s == 1, "a"].std()),
            "out": float(tr.loc[s == 0, "a"].std()),
        },
        "book": state_split(tr, s),
        "power_warning": bool(share > 0.5),
    }
    near_zero = abs(a_in) < abs(a_out)
    note = (
        f"{share:.0%} of training sessions in zero_rates; ZT weight a {a_in:+.2f} in vs {a_out:+.2f} out; book "
        f"{out['book']['in']['mean_year_pct'] or 0:+.2f}% a year in vs {out['book']['out']['mean_year_pct'] or 0:+.2f}% out"
        + (
            "; power warning: most training sessions are in the state"
            if share > 0.5
            else ""
        )
    )
    return Outcome("holds" if near_zero else "undecided", out, note)


def roll_steps(ctx) -> dict:
    d = ctx.d
    roll = d[[f"roll_{x}" for x in flydata.LEGS]].any(axis=1)
    near = roll.copy()
    for k in range(1, WIN + 1):
        near |= roll.shift(k, fill_value=False) | roll.shift(-k, fill_value=False)
    da, db = d["a"].diff().abs(), d["b"].diff().abs()
    vols = {
        x: (d[x].rolling(63).std() * np.sqrt(252)).diff().abs() for x in flydata.LEGS
    }
    out = {
        "roll_sessions": int(roll.sum()),
        "abs_step_a": {
            "near_roll": float(da[near].mean()),
            "rest": float(da[~near].mean()),
        },
        "abs_step_b": {
            "near_roll": float(db[near].mean()),
            "rest": float(db[~near].mean()),
        },
    }
    for x, v in vols.items():
        out[f"abs_step_vol63_{x}_bp"] = {
            "near_roll": float(1e4 * v[near].mean()),
            "rest": float(1e4 * v[~near].mean()),
        }
    return out


@eda_check(
    link="failure:not measurable (cheapest-to-deliver switches)",
    implication="A delivery switch changes a contract's sensitivity in a step: larger steps of a, b around rolls",
    refuted_if="descriptive; it only shows what can be seen of the unmeasurable condition",
)
def ctd_steps(ctx):
    s = roll_steps(ctx)
    larger = (
        s["abs_step_a"]["near_roll"] > s["abs_step_a"]["rest"]
        and s["abs_step_b"]["near_roll"] > s["abs_step_b"]["rest"]
    )
    note = (
        f"mean |daily step| of a {s['abs_step_a']['near_roll']:.4f} within 5 sessions of a roll vs {s['abs_step_a']['rest']:.4f} "
        f"elsewhere; of b {s['abs_step_b']['near_roll']:.4f} vs {s['abs_step_b']['rest']:.4f} ({s['roll_sessions']} roll sessions)"
    )
    return Outcome("holds" if larger else "undecided", s, note)
