"""IDEA-112 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §3.

2026-12-21: written by researcher session rf-team-g160-bond-state (G229) on the lead's go, by the plan committed in
23cca333. Two windows: rows about the filings read to 2025-09-30; every row that reads a market return reads holding
periods that end by 2021-12-31 (plan header), so the months from 2022 stay unseen.

Readings fixed before the run, where the plan's words leave a choice:
- "Spearman of b_t with SPY's return over the 3 and 6 months to t": the return over the 63 and 126 sessions to t.
- "drawdown from its 12-month high": SPY's total-return index over its maximum of the 252 sessions to t, minus one.
- A "month that starts in" a state: the state on the month-end session t that sets the weight.
- `measure_drift` compares 2022-01..2025-09 with 2010-01..2021-12 month ends.
- `plan_trades` counts purchase filings whose 10b5-1 box reads 1 among those that answer it (1 or 0), 2023-04 on.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda.checks import Outcome, eda_check

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("insiderdata", HERE / "insiderdata.py")
idata = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(idata)

LOOKS_FILE = HERE / "p7_looks.json"
CACHE = Path("data/signal_runs/_eda/IDEA-112")
PROXIES = ["equity_bear", "vol_spike", "qe_expanding", "post_2021"]


def build_context(clock=None, use_cache=True):
    from knowledge.shared.eda.data import load_regimes

    CACHE.mkdir(parents=True, exist_ok=True)
    fp = CACHE / "form4.parquet"
    if use_cache and fp.exists():
        f4 = pd.read_parquet(fp)
    else:
        f4 = idata.filings()
        f4.to_parquet(fp)
    mk = idata.market()
    d = idata.breadth(f4, mk.days)
    sleeve = idata.sleeve_excess(mk)
    per = idata.period_table(d, mk, sleeve)
    x = idata.books(d, per)
    reg = load_regimes(PROXIES, start="2004-01-01", clock="2025-09-30")
    idx = mk.ex["SPY"].index
    tri = (1 + mk.ret["SPY"]).cumprod()
    d["spy_63"] = (tri / tri.shift(63) - 1).reindex(d.index)
    d["spy_126"] = (tri / tri.shift(126) - 1).reindex(d.index)
    d["spy_504"] = (tri / tri.shift(504) - 1).reindex(d.index)
    d["spy_dd"] = (tri / tri.rolling(252, min_periods=252).max() - 1).reindex(d.index)
    for p in PROXIES:
        d[p] = reg[p].reindex(idx).ffill().reindex(d.index)
    return SimpleNamespace(f4=f4, mk=mk, d=d, per=per, x=x, sleeve=sleeve, reg=reg)


def train_x(ctx) -> pd.DataFrame:
    return idata.train(ctx.x)


def spearman(a: pd.Series, b: pd.Series) -> tuple:
    z = pd.concat([a, b], axis=1).dropna()
    return float(z.iloc[:, 0].corr(z.iloc[:, 1], method="spearman")), int(len(z))


def state_split(x: pd.DataFrame, flag: pd.Series, col: str) -> dict:
    z = pd.concat([x[col], flag.reindex(x.index)], axis=1).dropna()
    out = {}
    for lab, v in (("in", 1.0), ("out", 0.0)):
        r = z.loc[z.iloc[:, 1] == v, col]
        out[lab] = {
            "months": int(len(r)),
            "mean_month_pct": float(100 * r.mean()) if len(r) else None,
            "sum_pct": float(100 * r.sum()) if len(r) else None,
        }
    return out


def max_drawdown(r: pd.Series) -> float:
    w = (1 + r.fillna(0)).cumprod()
    return float(100 * (w / w.cummax() - 1).min())


# ----------------------------------------------------------------------------- who
@eda_check(
    link="who",
    implication="The purchases are deliberate bets by officers and directors, not plan trades",
    refuted_if="under half of qualifying purchase filings have an officer or director among the owners",
)
def buyers_are_insiders(ctx):
    f = ctx.f4
    buy = f[f["buy"]]
    by_year = buy.groupby(buy["filing_date"].dt.year)["od"].mean()
    share = float(buy["od"].mean())
    late = buy[(buy["filing_date"] >= "2023-04-01") & buy["od"]]
    rep = late["aff10b5one"].astype(str).isin(["1", "0"])
    flagged = late["aff10b5one"].astype(str).eq("1")
    plan_share = float(flagged.sum() / rep.sum()) if rep.sum() else float("nan")
    nums = {
        "purchase_filings": int(len(buy)),
        "share_od": round(share, 4),
        "share_od_min_year": round(float(by_year.min()), 4),
        "share_od_by_year": {int(k): round(float(v), 4) for k, v in by_year.items()},
        "plan_share_2023_04_on": round(plan_share, 4),
        "plan_reported": int(rep.sum()),
    }
    note = (
        f"{share:.0%} of {len(buy):,} purchase filings (2006 to 2025-09) have an officer or director among the owners "
        f"(lowest year {by_year.min():.0%}); 10b5-1 box ticked on {plan_share:.1%} of the {int(rep.sum()):,} officer "
        f"and director purchase filings that answer it (2023-04 to 2025-09)"
    )
    return Outcome("holds" if share >= 0.5 else "refuted", nums, note)


# ----------------------------------------------------------------------------- pressure
@eda_check(
    link="pressure",
    implication="Insiders as a whole buy after the market falls",
    refuted_if="positive",
)
def buying_follows_falls(ctx):
    d = idata.train(ctx.d)
    r3, n = spearman(d["b"], d["spy_63"])
    r6, _ = spearman(d["b"], d["spy_126"])
    st = (
        "holds"
        if r3 < 0 and r6 < 0
        else ("refuted" if r3 > 0 and r6 > 0 else "undecided")
    )
    note = f"Spearman of b with SPY's return over the 63 sessions to t {r3:+.2f}, over 126 sessions {r6:+.2f} ({n} month ends, 2006-12 to 2021-12)"
    return Outcome(st, {"spearman_63": r3, "spearman_126": r6, "n": n}, note)


# ----------------------------------------------------------------------------- trace
@eda_check(
    link="trace",
    implication="The score carries more than the past price",
    refuted_if="Spearman with SPY's trailing 6-month return below -0.8 (the score is a price signal)",
)
def not_only_price(ctx):
    d = idata.train(ctx.d)
    r6, n = spearman(d["s"], d["spy_126"])
    rdd, _ = spearman(d["s"], d["spy_dd"])
    st = "refuted" if r6 < -0.8 else ("holds" if -0.8 <= r6 <= -0.3 else "undecided")
    note = f"Spearman of s with SPY's trailing 126-session return {r6:+.2f}, with its drawdown from the 252-session high {rdd:+.2f} ({n} month ends, 2009-11 to 2021-12)"
    return Outcome(st, {"spearman_126": r6, "spearman_dd": rdd, "n": n}, note)


@eda_check(
    link="trace",
    implication="The score moves with buying, not with the number of filers",
    refuted_if="correlation with the numerator-only score under 0.5",
)
def not_a_filer_count(ctx):
    d = ctx.d
    c = float(d[["s", "s_num"]].dropna().corr().iloc[0, 1])
    b = d["b"].dropna()
    tt = np.arange(len(b), dtype=float)
    fit = np.polyfit(tt, b.to_numpy(), 1)
    resid = b.to_numpy() - np.polyval(fit, tt)
    trend_share = float(1 - resid.var() / b.to_numpy().var())
    st = (
        "refuted"
        if c < 0.5
        else ("holds" if c > 0.7 and trend_share < 0.5 else "undecided")
    )
    note = (
        f"correlation of s with the score on the purchasing issuers alone {c:.2f}; a linear trend explains "
        f"{trend_share:.0%} of b's variance (2006-12 to 2025-09); filing issuers a year {int(d['active'].min()):,} to {int(d['active'].max()):,}"
    )
    return Outcome(
        st,
        {
            "corr_s_num": c,
            "trend_share": trend_share,
            "active_min": int(d["active"].min()),
            "active_max": int(d["active"].max()),
        },
        note,
    )


@eda_check(
    link="trace",
    implication="Sales carry the opposite view, weaker",
    refuted_if="(descriptive)",
)
def sales_mirror(ctx):
    d = idata.train(ctx.d)
    rbs, n = spearman(d["b"], d["bS"])
    rs6, _ = spearman(d["bS"], d["spy_126"])
    st = "holds" if rbs < 0 and rs6 > 0 else "undecided"
    note = f"Spearman of b with the sale breadth {rbs:+.2f}; of the sale breadth with SPY's trailing 126-session return {rs6:+.2f} ({n} month ends to 2021-12)"
    return Outcome(st, {"spearman_b_bS": rbs, "spearman_bS_126": rs6, "n": n}, note)


# ----------------------------------------------------------------------------- failure conditions
@eda_check(
    link="failure:vol_spike",
    implication="In a crash buying jumps while volatility still rises, so the tilt adds risk at the wrong time",
    refuted_if="the tilt book's largest fall in training is deeper than the constant hold's by more than a fifth",
)
def episodes(ctx):
    mk, d = ctx.mk, ctx.d
    out = {}
    for k, (a, b) in idata.EPISODES.items():
        win = (mk.days >= a) & (mk.days <= b)
        days = mk.days[win]
        mt = (
            d["m"].reindex(mk.days).ffill().shift(2).reindex(days)
        )  # set at t, held from the close of t+1
        spy = mk.ex["SPY"].reindex(days)
        tilt = (mt * spy).fillna(0)
        out[k] = {
            "m_mean": float(mt.mean()) if mt.notna().any() else None,
            "hold_pct": float(100 * np.expm1(np.log1p(spy).sum())),
            "tilt_pct": float(100 * np.expm1(np.log1p(tilt).sum())),
            "hold_trough_pct": max_drawdown(spy),
            "tilt_trough_pct": max_drawdown(tilt),
        }
    x = train_x(ctx)
    dd_hold, dd_tilt = max_drawdown(x["spy"]), max_drawdown(x["book"])
    deeper = dd_tilt < 1.2 * dd_hold
    out["max_drawdown_train"] = {"hold_pct": dd_hold, "tilt_pct": dd_tilt}
    parts = ", ".join(
        f"{k} {v['tilt_pct']:+.1f}% vs {v['hold_pct']:+.1f}% (m {v['m_mean']:.2f})"
        for k, v in out.items()
        if k.startswith("E") and v["m_mean"] is not None
    )
    note = f"episodes, tilt vs hold: {parts}; largest monthly-book fall in training {dd_tilt:.1f}% vs {dd_hold:.1f}% (deeper by more than a fifth: {deeper})"
    return Outcome("refuted" if deeper else "holds", out, note)


@eda_check(
    link="failure:equity_bear",
    implication="Insiders buy too early in a long fall",
    refuted_if="(it sizes the failure)",
)
def early_in_bears(ctx):
    x = train_x(ctx)
    s = state_split(x, ctx.d["equity_bear"], "tilt_net1")
    sm = ctx.d.loc[ctx.d["equity_bear"] == 1, "s"].mean()
    note = (
        f"the tilt's own return, net 1x, in months starting in equity_bear: {s['in']['mean_month_pct']:.3f}%/month over {s['in']['months']} months, "
        f"rest {s['out']['mean_month_pct']:.3f}% over {s['out']['months']}; mean score in the state {sm:+.2f}"
    )
    return Outcome(
        "undecided", {**s, "mean_s_in": float(sm) if pd.notna(sm) else None}, note
    )


@eda_check(
    link="failure:qe_expanding",
    implication="When easy money lifts everything, insiders' caution says nothing",
    refuted_if="(it sizes the failure)",
)
def easy_money(ctx):
    x = train_x(ctx)
    s = state_split(x, ctx.d["qe_expanding"], "tilt_net1")
    note = f"the tilt's own return, net 1x, in qe_expanding months {s['in']['mean_month_pct']:.3f}%/month over {s['in']['months']}, rest {s['out']['mean_month_pct']:.3f}% over {s['out']['months']}"
    return Outcome("undecided", s, note)


@eda_check(
    link="failure:post_2021",
    implication="The forms change what a filing holds, so the measure drifts",
    refuted_if="(descriptive)",
)
def measure_drift(ctx):
    d = ctx.d
    pre = d[(d.index >= "2010-01-01") & (d.index <= "2021-12-31")]
    post = d[(d.index >= "2022-01-01") & (d.index <= "2025-09-30")]
    nums = {
        k: {"pre": float(pre[c].mean()), "post": float(post[c].mean())}
        for k, c in (
            ("buy_filings_month", "buy_filings"),
            ("purchasing_issuers", "buy"),
            ("filing_issuers", "active"),
            ("b", "b"),
            ("s", "s"),
        )
    }
    note = (
        f"2022-01 to 2025-09 against 2010 to 2021: purchase filings a month {nums['buy_filings_month']['post']:.0f} vs {nums['buy_filings_month']['pre']:.0f}; "
        f"b {nums['b']['post']:.3f} vs {nums['b']['pre']:.3f}; mean score {nums['s']['post']:+.2f} vs {nums['s']['pre']:+.2f} (no return read after 2021)"
    )
    return Outcome("undecided", nums, note)


@eda_check(
    link="failure:not measurable (10b5-1 before 2023)",
    implication="Scheduled buying is not a view",
    refuted_if="(descriptive)",
)
def plan_trades(ctx):
    d = ctx.d
    late = d[d.index >= "2023-07-31"]
    without = (late["buy"] - late["buy_plan"]) / late["active"]
    full = late["b"]
    gap = float((full - without).mean())
    share = float((late["buy_plan"] / late["buy"]).mean())
    note = f"from 2023-07 month ends: {share:.1%} of purchasing issuers had a 10b5-1-flagged purchase; dropping them lowers b by {gap:.4f} on average ({len(late)} month ends)"
    return Outcome(
        "undecided",
        {"share_flagged_issuers": share, "b_gap": gap, "months": int(len(late))},
        note,
    )
