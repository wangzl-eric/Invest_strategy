"""IDEA-103 EDA (G157): duration trend as insurance, one @eda_check per row of eda_plan.md §3.

FRED-only 10-year sleeve (one vendor, DX146) and Ken French Mkt-RF, 1962 to 2021-12-31 (DX136). ``run_rest.py`` dates
the bears first (results/regimes.json), then runs the looks, the sleeve, the premium/payout split and the 60/40 proxy.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import load_fred

HERE = Path(__file__).resolve().parent
TRAIN_END = "2021-12-31"
START = "1962-01-01"
WINDOW = ("1963-01-01", TRAIN_END)
SECULAR = ("1965-01", "1981-09")
TD = 252
VOL_TARGET = 0.10
ZIGZAG, MIN_MONTHS, MIN_RISE = 0.75, 9, 1.25


def _f(x, k=4):
    return None if x is None or not np.isfinite(x) else round(float(x), k)


def month_ends(idx: pd.DatetimeIndex) -> pd.DatetimeIndex:
    s = pd.Series(idx, index=idx)
    return pd.DatetimeIndex(s.groupby(idx.to_period("M")).tail(1).values)


def par_duration(n, y):
    return (1.0 / y) * (1.0 - (1.0 + y / 2.0) ** (-2 * n))


def sleeve(y: pd.Series, bill: pd.Series, n: float) -> pd.Series:
    """Constant-maturity excess return: carry over bills minus duration times the yield change (decimals)."""
    lag = y.shift(1)
    return ((lag - bill.shift(1)) / TD - par_duration(n, lag) * y.diff()).dropna()


def scale_ex_ante(r: pd.Series) -> pd.Series:
    vol = r.rolling(63, min_periods=63).std() * np.sqrt(TD)
    me = month_ends(r.dropna().index)
    k = (VOL_TARGET / vol.loc[me]).replace([np.inf, -np.inf], np.nan)
    return (
        k.reindex(r.index).shift(1).ffill()
    )  # set at month-end m, used from the next session


def trend_score(mret: pd.Series, long_months: int = 12) -> pd.Series:
    cum = np.log1p(mret).rolling(long_months).sum()
    return (0.5 * np.sign(cum) + 0.5 * np.sign(mret)).dropna()


def load_mkt() -> pd.Series:
    """Ken French daily Mkt-RF (decimal), cut at the train end."""
    from alpha_research.quant_data.qconfig import QuantDataSettings

    root = Path(QuantDataSettings.from_env().data_lake_root)
    t = pd.read_parquet(
        root / "clean" / "ken_french" / "factors" / "us" / "native" / "table=ff3_daily"
    )
    s = (
        t[t["series"].str.lower().str.replace("-", "_").isin(["mkt_rf"])]
        .set_index("date")["value"]
        .sort_index()
    )
    if s.abs().median() > 0.05:  # stored in percent
        s = s / 100.0
    return s.loc[:TRAIN_END]


def zigzag(y: pd.Series, thr: float = ZIGZAG) -> list:
    """Legs of month-end yields: a leg ends at the extreme from which yields reverse by at least ``thr``."""
    pts, piv, ext, d = [], y.index[0], y.index[0], 0
    for t, v in y.items():
        if d == 0:
            if v - y[piv] >= thr:
                d, ext = 1, t
            elif y[piv] - v >= thr:
                d, ext = -1, t
            continue
        if d == 1:
            if v > y[ext]:
                ext = t
            elif y[ext] - v >= thr:
                pts.append((piv, ext, "up"))
                piv, ext, d = ext, t, -1
        else:
            if v < y[ext]:
                ext = t
            elif v - y[ext] >= thr:
                pts.append((piv, ext, "down"))
                piv, ext, d = ext, t, 1
    pts.append((piv, ext, "up" if d == 1 else "down"))
    return pts


def date_regimes(y_me: pd.Series) -> dict:
    """§1 of the plan: persistent bears, short sell-offs, independent groups; from month-end DGS10 only."""
    legs = []
    for a, b, kind in zigzag(y_me):
        months = (b.to_period("M") - a.to_period("M")).n
        rise = float(y_me[b] - y_me[a])
        persistent = kind == "up" and months >= MIN_MONTHS and rise >= MIN_RISE
        legs.append(
            {
                "from": str(a.date())[:7],
                "to": str(b.date())[:7],
                "kind": kind,
                "months": months,
                "change_pp": round(rise, 2),
                "label": "persistent_bear"
                if persistent
                else ("short_selloff" if kind == "up" else "bull"),
            }
        )
    bears = [x for x in legs if x["label"] == "persistent_bear"]
    for x in bears:  # the bear runs from the month after the trough to the peak month
        x["start"] = str((pd.Period(x["from"]) + 1))
        x["end"] = x["to"]
        # a bear that overlaps 1965-01..1981-09 at all belongs to the secular group (the 1963-66 leg runs into it)
        inside = x["start"] <= SECULAR[1] and x["end"] >= SECULAR[0]
        x["group"] = "1965-81 secular" if inside else x["start"][:4]
    return {"rule": {"zigzag_pp": ZIGZAG, "min_months": MIN_MONTHS, "min_rise_pp": MIN_RISE}, "legs": legs, "bears": bears, "groups": sorted({x["group"] for x in bears})}  # fmt: skip


def month_labels(me: pd.DatetimeIndex, reg: dict) -> pd.Series:
    lab = pd.Series("bull_or_chop", index=me)
    per = me.to_period("M")
    for x in reg["bears"]:
        m = (per >= pd.Period(x["start"])) & (per <= pd.Period(x["end"]))
        lab[m] = x["start"]
    sell = [x for x in reg["legs"] if x["label"] == "short_selloff"]
    short = pd.Series(False, index=me)
    for x in sell:
        short |= (per >= pd.Period(x["from"]) + 1) & (per <= pd.Period(x["to"]))
    return lab, short


def build_context(clock=TRAIN_END):
    days = load_fred(["DGS10"], start=START, clock=clock)["DGS10"].dropna().index
    fred = load_fred(["DGS10", "DGS5", "DTB3"], on=days, start=START, clock=clock).loc[
        :TRAIN_END
    ]
    y = fred / 100.0
    r10 = sleeve(y["DGS10"], y["DTB3"], 10)
    r5 = sleeve(y["DGS5"], y["DTB3"], 5)
    k = scale_ex_ante(r10)
    me = month_ends(r10.index)
    mret = (1 + r10).groupby(r10.index.to_period("M")).prod() - 1
    mret.index = me[: len(mret)]
    sc = trend_score(mret)
    y_me = fred["DGS10"].reindex(me).dropna()
    mkt = load_mkt()
    ctx = SimpleNamespace(fred=fred, r10=r10, r5=r5, k=k, st=(k * r10).dropna(), me=me, mret=mret, sc=sc, y_me=y_me, mkt=mkt, clock=clock)  # fmt: skip
    path = HERE / "results" / "regimes.json"
    ctx.reg = (
        json.loads(path.read_text())
        if path.exists()
        else date_regimes(y_me.loc[WINDOW[0] :])
    )
    ctx.lab, ctx.short_sell = month_labels(me, ctx.reg)
    return ctx


def _vr(x: pd.Series, q: int):
    x = x.dropna().to_numpy()
    T = len(x)
    mu = x.mean()
    e = x - mu
    var1 = (e**2).sum() / (T - 1)
    sq = pd.Series(x).rolling(q).sum().dropna().to_numpy() - q * mu
    m = q * (T - q + 1) * (1 - q / T)
    vr = (sq**2).sum() / m / var1
    theta, den = 0.0, ((e**2).sum()) ** 2
    for j in range(1, q):
        theta += (2 * (q - j) / q) ** 2 * T * (e[j:] ** 2 * e[:-j] ** 2).sum() / den
    return vr, ((vr - 1) / np.sqrt(theta / T) if theta > 0 else np.nan), T


def _w(s):
    return s.loc[WINDOW[0] : WINDOW[1]]


def _in_bear(ctx, idx):
    return ctx.lab.reindex(idx) != "bull_or_chop"


@eda_check(
    link="trace",
    implication="the 10-year and 5-year sleeves agree",
    refuted_if="daily correlation below 0.80",
)
def sleeve_check(ctx):
    j = pd.concat([ctx.r10, ctx.r5], axis=1).dropna().loc[WINDOW[0] :]
    c = float(j.corr().iloc[0, 1])
    out = {
        "corr_10y_5y": _f(c, 3),
        "days": len(j),
        "first_day": str(ctx.r10.index[0].date()),
    }
    return Outcome(
        "refuted" if c < 0.8 else ("holds" if c >= 0.9 else "undecided"),
        out,
        "daily FRED sleeves, 1963-2021",
    )


@eda_check(
    link="who",
    implication="in persistent bears, holders lose the bond's hedge of stocks",
    refuted_if="not higher inside",
)
def hedge_lost_in_bears(ctx):
    bd = ctx.r10.copy()
    bd.index = bd.index - pd.Timedelta(
        days=1
    )  # back to the market date (the PIT layer dates a yield a day late)
    j = pd.concat(
        [bd, ctx.mkt], axis=1, join="inner"
    ).dropna()  # days both markets traded
    c = j.iloc[:, 0].rolling(63).corr(j.iloc[:, 1])
    c = _w(c.groupby(c.index.to_period("M")).last().dropna())
    c.index = c.index.to_timestamp("M")
    lab = ctx.lab.copy()
    lab.index = lab.index.to_period("M").to_timestamp("M")
    inside = (lab.reindex(c.index) != "bull_or_chop").to_numpy()
    a, b = float(c[inside].mean()), float(c[~inside].mean())
    out = {
        "corr_in_bears": _f(a, 3),
        "corr_outside": _f(b, 3),
        "months_in": int(inside.sum()),
    }
    return Outcome(
        "holds" if a > b else "refuted",
        out,
        "63-session correlation of the sleeve with Mkt-RF at month-ends",
    )


@eda_check(
    link="pressure",
    implication="persistent bears exist in the record and are few",
    refuted_if="fewer than 3 independent groups",
)
def bear_episodes(ctx):
    b = ctx.reg["bears"]
    g = ctx.reg["groups"]
    out = {"persistent_bears": [[x["start"], x["end"], x["months"], x["change_pp"]] for x in b], "independent_groups": g, "n_groups": len(g)}  # fmt: skip
    st = "refuted" if len(g) < 3 else ("holds" if len(g) >= 4 else "undecided")
    return Outcome(
        st,
        out,
        "zigzag 0.75 pp on month-end DGS10; persistent = up leg >= 9 months and >= 1.25 pp",
    )


@eda_check(
    link="trace",
    implication="the sleeve trends in persistent bears and not in bulls",
    refuted_if="VR12 not higher inside",
)
def trend_in_bears(ctx):
    m = _w(ctx.mret)
    inside = _in_bear(ctx, m.index)
    out = {}
    for tag, x in (("inside", m[inside]), ("outside", m[~inside]), ("all", m)):
        vr, z, T = _vr(x, 12)
        out[tag] = {"vr12": _f(vr, 3), "z": _f(z, 2), "months": T}
    out[
        "note"
    ] = "inside is the bear months joined end to end (a description; the joins add a little noise)"
    a, b = out["inside"]["vr12"], out["outside"]["vr12"]
    return Outcome(
        "holds" if (a > 1 and a > b) else ("refuted" if a <= b else "undecided"),
        out,
        "monthly unscaled sleeve",
    )


@eda_check(
    link="trace",
    implication="the score turns down early in a bear and stays down",
    refuted_if="share short below 0.3",
)
def score_short_in_bears(ctx):
    pos = ctx.sc.shift(
        1
    )  # the position held in month m is the score set at the end of month m-1
    rows, short_m = {}, []
    for x in ctx.reg["bears"]:
        s = pos.loc[x["start"] : x["end"]]
        neg = s[s < 0]
        first = (
            (neg.index[0].to_period("M") - pd.Period(x["start"])).n
            if len(neg)
            else None
        )
        rows[x["start"]] = {
            "share_short": _f((s < 0).mean(), 2),
            "months_to_first_short": first,
        }
        short_m.append(s < 0)
    share = float(pd.concat(short_m).mean())
    st = "refuted" if share < 0.3 else ("holds" if share > 0.5 else "undecided")
    return Outcome(
        st,
        {"share_short_all_bears": _f(share, 3), "by_bear": rows},
        "score at the month-end before each month",
    )


@eda_check(
    link="failure: choppy bulls",
    implication="the score flips in bulls and ranges",
    refuted_if="— (a count)",
)
def whipsaw_in_bulls(ctx):
    sc = _w(ctx.sc)
    ch = np.sign(sc) != np.sign(sc.shift())
    inside = _in_bear(ctx, sc.index)
    a = float(ch[inside].sum() / (inside.sum() / 12))
    b = float(ch[~inside].sum() / ((~inside).sum() / 12))
    return Outcome(
        "holds" if b > a else "undecided",
        {"flips_a_year_in_bears": _f(a, 2), "flips_a_year_outside": _f(b, 2)},
        "",
    )


@eda_check(
    link="failure: policy reversal",
    implication="the score stays short past a bear's peak",
    refuted_if="— (a count)",
)
def bear_end_reversal(ctx):
    pos = ctx.sc.shift(
        1
    )  # held in month m: the score set at the end of month m-1 (the peak month's score first)
    rows = {}
    for x in ctx.reg["bears"]:
        after = pos.loc[str(pd.Period(x["end"]) + 1) :].iloc[:24]
        run = 0
        for v in after:
            if v < 0:
                run += 1
            else:
                break
        a = str(pd.Period(x["end"]) + 1)
        r = ctx.mret.loc[a:].iloc[:run]
        rows[x["start"]] = {
            "months_short_after_peak": run,
            "sleeve_return_over_them": _f(float((1 + r).prod() - 1), 4),
        }
    return Outcome(
        "holds",
        rows,
        "consecutive months with S < 0 right after each bear's peak month",
    )


@eda_check(
    link="failure: equity crash",
    implication="a short side loses in equity crashes",
    refuted_if="— (a cost to state)",
)
def crash_cost(ctx):
    mk = ctx.mkt
    mm = (1 + mk).groupby(mk.index.to_period("M")).prod() - 1
    mm.index = mm.index.to_timestamp("M")
    sl = ctx.mret.copy()
    sl.index = sl.index.to_period("M").to_timestamp("M")
    pos = ctx.sc.copy()
    pos.index = pos.index.to_period("M").to_timestamp("M")
    j = (
        pd.concat({"m": mm, "s": sl, "pos": pos.shift(1)}, axis=1)
        .dropna()
        .loc[WINDOW[0] :]
    )
    worst = j["m"] <= j["m"].quantile(0.10)
    out = {
        "worst_months": int(worst.sum()),
        "sleeve_mean_in_worst": _f(j["s"][worst].mean(), 4),
        "sleeve_mean_other": _f(j["s"][~worst].mean(), 4),
        "share_B_short_in_worst": _f((j["pos"][worst] < 0).mean(), 3),
        "share_B_short_other": _f((j["pos"][~worst] < 0).mean(), 3),
    }
    return Outcome(
        "holds",
        out,
        "worst 10% of Mkt-RF months 1963-2021; B's position from the month-end before",
    )


@eda_check(
    link="failure: short bears",
    implication="the 12-month trend misses short sell-offs",
    refuted_if="— (context)",
)
def short_bears_missed(ctx):
    sc = _w(ctx.sc)
    pos = sc.shift(1)
    inside = _in_bear(ctx, sc.index)
    ss = ctx.short_sell.reindex(sc.index).fillna(False)
    out = {"share_short_in_persistent": _f((pos[inside] < 0).mean(), 3), "share_short_in_short_selloffs": _f((pos[ss] < 0).mean(), 3), "selloff_months": int(ss.sum())}  # fmt: skip
    return Outcome(
        "holds"
        if out["share_short_in_short_selloffs"] < out["share_short_in_persistent"]
        else "undecided",
        out,
        "",
    )
