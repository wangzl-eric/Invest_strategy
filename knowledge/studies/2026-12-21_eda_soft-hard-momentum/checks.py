"""IDEA-106 EDA — the card's own analyses, one @eda_check per row of eda_plan.md §3 (G208, 2026-12-21).

Written after the owner's go-ahead (2026-12-21 09:27 SGT, relayed by the lead) and before any check ran; the state is
built by ``state.py`` exactly as plan §2 fixes it. Windows: descriptive rows read the state and activity data to
2025-09-30; no stock or credit return after 2021-12-31 is read anywhere (the daily returns are cut there when loaded).
The rows that describe returns (``state_in_rebounds``, ``state_in_qe``) do so only after the three P7 looks are
recorded (``p7_looks.json``); before that they report the state alone.

    PYTHONPATH=. python -m knowledge.shared.eda run knowledge/studies/2026-12-21_eda_soft-hard-momentum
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
from knowledge.shared.eda.data import load_cash, load_etf_panel, load_regimes
from knowledge.shared.eda.stats import ols_hac

HERE = Path(__file__).resolve().parent


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    sys.modules[name] = m
    s.loader.exec_module(m)
    return m


ST = _load("idea106_state", HERE / "state.py")
CARRIERS = ["SPY", "LQD", "HYG", "EMB"]
REGIMES = [
    "equity_drawdown",
    "bear_rebound",
    "high_inflation",
    "qe_expanding",
    "curve_inverted",
]


def _f(x, k=3):
    if x is None:
        return None
    try:
        x = float(x)
    except (TypeError, ValueError):
        return x
    return None if not np.isfinite(x) else round(x, k)


def looks_done() -> list:
    p = HERE / "p7_looks.json"
    return json.loads(p.read_text()) if p.exists() else []


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only)."""
    panel = load_etf_panel(CARRIERS, start="2000-08-01", clock=clock)
    days = panel["close"].index
    rows, series, cells = ST.build(days)
    cash = load_cash(days, clock=clock)
    ret = panel["ret"]
    excess = ret.sub(cash, axis=0)
    excess = excess.loc[
        excess.index <= ST.TRAIN_END
    ]  # no return after 2021-12-31 is read here (GL-8)
    regimes = load_regimes(REGIMES, start="2000-01-01", clock=clock)
    ends = cells.index
    reg_me = regimes.reindex(
        ends, method="ffill"
    )  # the proxy as known at each month end (daily, so exact days)
    return SimpleNamespace(
        rows=rows, series=series, cells=cells, ends=ends, close=panel["close"], excess=excess, regimes=regimes,
        reg_me=reg_me,
    )  # fmt: skip


def _cell(ctx, name=None):
    name = name or ST.BASE_CELL
    c = ctx.cells
    return c[f"S|{name}"], c[f"H|{name}"], c[f"G|{name}"], c[f"state|{name}"]


def _lead_fit(y_side: pd.Series, g: pd.Series, ctrl: pd.Series, k: int) -> dict:
    """y_{t+k} - y_t on [1, g_t, ctrl_t], Newey-West lag k."""
    y = y_side.shift(-k) - y_side
    d = pd.concat([y, g, ctrl], axis=1).dropna()
    if len(d) < 24:
        return {"b": None, "t": None, "n": len(d)}
    fit = ols_hac(
        d.iloc[:, 0].to_numpy(),
        np.column_stack([np.ones(len(d)), d.iloc[:, 1], d.iloc[:, 2]]),
        lags=k,
    )
    b, se = float(fit["beta"][1]), float(fit["se"][1])
    return {"b": _f(b, 4), "t": _f(b / se if se > 0 else np.nan, 2), "n": len(d)}


def lead_table(ctx) -> dict:
    out = {}
    for w, thr, soft in ST.CELLS:
        name = ST.cell_name(w, thr, soft)
        S, H, G, _ = _cell(ctx, name)
        row = {}
        for k in (1, 3, 6):
            row[f"k{k}"] = _lead_fit(H, G, H - H.shift(3), k)
            row[f"k{k}_reverse"] = _lead_fit(S, -G, S - S.shift(3), k)
        out[name] = row
    return out


@eda_check(
    link="who",
    implication="the gap today predicts the change in hard momentum one to six months ahead, beyond hard momentum's "
    "own past (surveys see the turn first)",
    refuted_if="coefficient on G <= 0 at 3 or 6 months, or activity leads: -G predicts S_{t+k}-S_t more strongly than "
    "G predicts H_{t+k}-H_t",
)
def surveys_lead_activity(ctx):
    tab = lead_table(ctx)
    base = tab[ST.BASE_CELL]
    fwd = [base[f"k{k}"] for k in (3, 6)]
    rev = [base[f"k{k}_reverse"] for k in (3, 6)]
    cells_pos = sum(
        1 for r in tab.values() if (r["k3"]["b"] or 0) > 0 and (r["k6"]["b"] or 0) > 0
    )
    nums = {"base": base, "cells_positive_at_3_and_6": f"{cells_pos}/8", "all_cells": tab,
            "sample": "month ends 2001-06 to 2025-09 (t+k inside)"}  # fmt: skip
    if any((f["b"] or 0) <= 0 for f in fwd) or any(
        (r["t"] or 0) > (f["t"] or 0) for f, r in zip(fwd, rev)
    ):
        return Outcome(
            "refuted",
            nums,
            "at the base cell the gap does not lead activity, or activity leads surveys",
        )
    if all((f["t"] or 0) > 2 for f in fwd):
        return Outcome(
            "holds",
            nums,
            f"base cell: t {fwd[0]['t']} at 3 months, {fwd[1]['t']} at 6; {cells_pos}/8",
        )
    return Outcome(
        "undecided",
        nums,
        "coefficient positive at 3 and 6 months but t <= 2 at one of them",
    )


@eda_check(
    link="trace",
    implication="the lead is not an artefact of revisions: built from first-published hard data it stays",
    refuted_if="the lead with first-published data is under half the revised one, or its sign flips",
)
def lead_in_real_time(ctx):
    S, H, G, _ = _cell(ctx)
    Hr = ctx.cells["Hrev|w12"]
    Gr = S - Hr
    nums = {}
    ok = []
    for k in (1, 3, 6):
        rt = _lead_fit(H, G, H - H.shift(3), k)
        rv = _lead_fit(Hr, Gr, Hr - Hr.shift(3), k)
        nums[f"k{k}"] = {"real_time": rt, "revised": rv}
        if k in (3, 6):
            ok.append(rt["b"] is not None and rv["b"] is not None and (rt["b"] * rv["b"] > 0)
                      and abs(rt["b"]) >= 0.5 * abs(rv["b"]))  # fmt: skip
    nums[
        "revised_values"
    ] = "hard side read from the vintage of 2025-09-30, same months as the real-time read"
    if all(ok):
        return Outcome(
            "holds",
            nums,
            "real-time coefficient at least half the revised one at 3 and 6 months",
        )
    return Outcome(
        "refuted",
        nums,
        "real-time coefficient under half the revised one, or of the other sign",
    )


@eda_check(
    link="trace",
    implication="surveys are public before the same month's activity data",
    refuted_if="an activity series is out before the surveys in most months",
)
def release_order(ctx):
    first = {sid: ST.first_release_day(ctx.rows[sid]) for sid in ST.RULE}
    days = pd.DataFrame({sid: (d - d.index).dt.days for sid, d in first.items()})
    days = days[(days.index >= "2014-01-01") & (days.index <= "2025-09-01")]
    real = days[
        (days <= 75).all(axis=1)
    ]  # every series published within 75 days: a real-time first print
    surveys = [ST.MICHIGAN] + ST.REGIONAL
    order = real[surveys].max(axis=1) < real[ST.HARD].min(axis=1)
    regional_only = real[ST.REGIONAL].max(axis=1) < real[ST.HARD].min(axis=1)
    mich_pub = ST.public_rows(ST.MICHIGAN, ctx.rows[ST.MICHIGAN])
    mp = mich_pub.dropna(subset=["value"]).groupby("date")["realtime_start"].min()
    mich_fred = (mp - mp.index).dt.days.reindex(real.index)
    with_fred = pd.concat([real[ST.REGIONAL].max(axis=1), mich_fred], axis=1).max(
        axis=1
    ) < real[ST.HARD].min(axis=1)
    nums = {
        "months": len(real), "from": str(real.index.min().date()), "to": str(real.index.max().date()),
        "share_surveys_first": _f(order.mean()), "share_regional_first": _f(regional_only.mean()),
        "share_surveys_first_michigan_at_fred_posting": _f(with_fred.mean()),
        "median_days_after_month_start": {k: _f(v, 1) for k, v in real.median().items()},
        "michigan_fred_posting_median_days": _f(mich_fred.median(), 1),
    }  # fmt: skip
    if order.mean() >= 0.9:
        return Outcome(
            "holds", nums, f"surveys first in {order.mean():.0%} of {len(real)} months"
        )
    if order.mean() < 0.5:
        return Outcome(
            "refuted", nums, "an activity series is out first in most months"
        )
    return Outcome(
        "undecided", nums, f"surveys first in {order.mean():.0%} of months, under 90%"
    )


def _spells(state: pd.Series):
    s = state.dropna().astype(int)
    runs, cur = [], 0
    for v in s:
        if v == 1:
            cur += 1
        elif cur:
            runs.append(cur)
            cur = 0
    if cur:
        runs.append(cur)
    flips = int((s.diff().abs() > 0).sum())
    years = len(s) / 12
    return {"share_on": _f(s.mean()), "median_spell": _f(np.median(runs) if runs else np.nan, 1),
            "longest_spell": max(runs) if runs else 0, "spells": len(runs), "flips_per_year": _f(flips / years, 2),
            "months": len(s)}  # fmt: skip


@eda_check(
    link="pressure",
    implication="slow repricing needs a state that lasts: the gap opens for several months, not flipping",
    refuted_if="median spell 1 month: the state is noise",
)
def state_persistence(ctx):
    tab = {
        ST.cell_name(*c): _spells(ctx.cells[f"state|{ST.cell_name(*c)}"])
        for c in ST.CELLS
    }
    b = tab[ST.BASE_CELL]
    nums = {"base": b, "all_cells": tab, "sample": "month ends 2001-06 to 2025-09"}
    if (b["median_spell"] or 0) <= 1:
        return Outcome("refuted", nums, "median spell of one month")
    if 0.35 <= b["share_on"] <= 0.60 and b["median_spell"] >= 3:
        return Outcome(
            "holds",
            nums,
            f"on {b['share_on']:.0%} of months, median spell {b['median_spell']}",
        )
    return Outcome(
        "undecided",
        nums,
        f"on {b['share_on']:.0%} of months, median spell {b['median_spell']}",
    )


@eda_check(
    link="trace",
    implication="surveys weak with activity firm is followed by a larger fall in activity than both weak",
    refuted_if="both weak is followed by the larger fall: plain weak growth is the signal and the gap is noise",
)
def gap_vs_both_weak(ctx):
    S, H, _, _ = _cell(ctx)
    y = H.shift(-6) - H
    d = pd.DataFrame({"S": S, "H": H, "y": y}).dropna()
    q = {
        "soft_weak_hard_firm": d[(d.S < 0) & (d.H >= 0)].y,
        "both_weak": d[(d.S < 0) & (d.H < 0)].y,
        "soft_firm_hard_weak": d[(d.S >= 0) & (d.H < 0)].y,
        "both_firm": d[(d.S >= 0) & (d.H >= 0)].y,
    }
    nums = {
        k: {"mean_dH6": _f(v.mean()), "median_dH6": _f(v.median()), "n": len(v)}
        for k, v in q.items()
    }
    a, b = q["soft_weak_hard_firm"].mean(), q["both_weak"].mean()
    if a < b:
        return Outcome(
            "holds",
            nums,
            f"soft weak, hard firm: H moves {a:+.2f} in 6 months; both weak: {b:+.2f}",
        )
    return Outcome(
        "refuted",
        nums,
        f"both weak is followed by the larger fall ({b:+.2f} against {a:+.2f})",
    )


@eda_check(
    link="returns",
    implication="P7-1: stocks earn less over bills in the month after the state is on",
    refuted_if="slope <= 0",
    tier="predictive",
)
def p7_1_stocks(ctx):
    return _look_outcome("P7-1")


@eda_check(
    link="returns",
    implication="P7-2: the credit sleeve earns less over bills in the month after the state is on",
    refuted_if="slope <= 0",
    tier="predictive",
)
def p7_2_credit(ctx):
    return _look_outcome("P7-2")


@eda_check(
    link="failure:old price news",
    implication="P7-3: the result holds in months where the 10-month price trend still says hold",
    refuted_if="slope <= 0",
    tier="predictive",
)
def p7_3_trend_on(ctx):
    return _look_outcome("P7-3")


def _look_outcome(look_id):
    rec = [r for r in looks_done() if r["look_id"] == look_id]
    if not rec:
        return Outcome("undecided", {}, f"{look_id} not run yet (p7_looks.py)")
    r = rec[-1]
    nums = {k: r.get(k) for k in ("slope", "t", "p_value", "bh_adjusted_p", "n", "ic_mean", "ledger_id",
                                  "research_clock", "n_family_specs")}  # fmt: skip
    return Outcome("holds" if (r["slope"] or 0) > 0 else "refuted", nums,
                   f"slope {r['slope']:+.4f}, t {r['t']:.2f}, n {r['n']} (train to {r['research_clock']})")  # fmt: skip


@eda_check(
    link="failure:equity_drawdown",
    implication="surveys do not fall merely because stocks fell: under half of state onsets follow a 10% drawdown",
    refuted_if="most onsets follow a drawdown: the state repeats an old price move",
)
def onset_after_price_fall(ctx):
    _, _, _, state = _cell(ctx)
    s = state.dropna()
    onsets = s.index[(s == 1) & (s.shift(1) == 0)]
    dd = ctx.regimes["equity_drawdown"]
    hit = []
    for t in onsets:
        win = dd[(dd.index > t - pd.DateOffset(months=3)) & (dd.index <= t)]
        hit.append(bool((win == 1).any()))
    share = float(np.mean(hit)) if hit else np.nan
    nums = {"onsets": len(onsets), "after_drawdown": int(sum(hit)), "share": _f(share),
            "onset_dates_after_drawdown": [str(t.date()) for t, h in zip(onsets, hit) if h]}  # fmt: skip
    if share < 0.5:
        return Outcome(
            "holds", nums, f"{sum(hit)} of {len(onsets)} onsets follow a 10% drawdown"
        )
    return Outcome(
        "refuted", nums, f"{sum(hit)} of {len(onsets)} onsets follow a 10% drawdown"
    )


def _monthly_excess(ctx, col="SPY") -> pd.Series:
    """Compounded excess return of each calendar month, to 2021-12 only."""
    x = ctx.excess[col].dropna()
    return np.expm1(np.log1p(x).groupby(x.index.to_period("M")).sum())


@eda_check(
    link="failure:bear_rebound",
    implication="the cut does not miss most rebounds from a bear market: state on in under half of rebound months",
    refuted_if="state on in most rebound months",
)
def state_in_rebounds(ctx):
    _, _, _, state = _cell(ctx)
    reb = ctx.reg_me["bear_rebound"]
    in_force = state.shift(
        1
    )  # the state decided at the end of month m-1 sets month m's exposure
    d = pd.DataFrame({"reb": reb, "state": in_force})
    d = d[(d.index <= ST.TRAIN_END)].dropna()
    r = d[d.reb == 1]
    nums = {"rebound_months_to_2021": len(r), "state_on": int(r.state.sum()), "share_on": _f(r.state.mean()),
            "months": [str(t.date()) for t in r.index]}  # fmt: skip
    if len(looks_done()) >= 3:
        m = _monthly_excess(ctx)
        rm = pd.Series(
            m.reindex(r.index.to_period("M")).to_numpy(), index=r.index
        )  # the rebound month's own return
        nums["spy_excess_in_rebound_months"] = {
            "state_on_mean": _f(rm[r.state == 1].mean(), 4), "state_off_mean": _f(rm[r.state == 0].mean(), 4),
            "note": "described after the three looks; to 2021-12-31 only",
        }  # fmt: skip
    if not len(r):
        return Outcome("undecided", nums, "no rebound month")
    if r.state.mean() < 0.5:
        return Outcome(
            "holds",
            nums,
            f"state on in {int(r.state.sum())} of {len(r)} rebound months",
        )
    return Outcome(
        "refuted", nums, f"state on in {int(r.state.sum())} of {len(r)} rebound months"
    )


@eda_check(
    link="failure:high_inflation",
    implication="in inflation surges the state turns on mainly through Michigan (households hit by prices)",
    refuted_if="the business surveys alone turn the state on as often as with Michigan",
)
def state_in_inflation(ctx):
    hi = ctx.reg_me["high_inflation"]
    a = ctx.cells[f"state|{ST.cell_name(12, 0.0, 'mich')}"]
    b = ctx.cells[f"state|{ST.cell_name(12, 0.0, 'regional')}"]
    d = pd.DataFrame({"hi": hi, "mich": a, "regional": b}).dropna()
    h = d[d.hi == 1]
    nums = {"inflation_months": len(h), "share_on_with_michigan": _f(h.mich.mean()),
            "share_on_regional_only": _f(h.regional.mean()), "share_on_all_months_with_michigan": _f(d.mich.mean()),
            "share_on_all_months_regional_only": _f(d.regional.mean()),
            "years": sorted({t.year for t in h.index})}  # fmt: skip
    if not len(h):
        return Outcome("undecided", nums, "no inflation month")
    if h.mich.mean() > h.regional.mean():
        return Outcome(
            "holds",
            nums,
            f"on {h.mich.mean():.0%} with Michigan, {h.regional.mean():.0%} without",
        )
    return Outcome(
        "refuted",
        nums,
        f"on {h.mich.mean():.0%} with Michigan, {h.regional.mean():.0%} without",
    )


@eda_check(
    link="failure:qe_expanding",
    implication="central-bank buying lifts stocks whatever the data say (a description of the state in QE months)",
    refuted_if="n/a: a description, not a test",
)
def state_in_qe(ctx):
    _, _, _, state = _cell(ctx)
    qe = ctx.reg_me["qe_expanding"]
    d = pd.DataFrame({"qe": qe, "state": state}).dropna()
    q = d[d.qe == 1]
    nums = {"qe_months_to_2025_09": len(q), "share_on": _f(q.state.mean()),
            "share_on_outside_qe": _f(d[d.qe == 0].state.mean())}  # fmt: skip
    if len(looks_done()) >= 3:
        m = _monthly_excess(ctx)
        nxt = pd.Series(
            {
                t: m.get(t.to_period("M") + 1, np.nan)
                for t in q.index
                if t <= ST.TRAIN_END
            }
        )
        st = q.state.reindex(nxt.index)
        nums["spy_excess_next_month_in_qe"] = {
            "state_on_mean": _f(nxt[st == 1].mean(), 4), "state_off_mean": _f(nxt[st == 0].mean(), 4),
            "n_on": int((st == 1).sum()), "n_off": int((st == 0).sum()),
            "note": "described after the three looks; month ends to 2021-11, returns to 2021-12-31 only",
        }  # fmt: skip
    return Outcome(
        "undecided",
        nums,
        f"state on in {q.state.mean():.0%} of {len(q)} QE months (description)",
    )


@eda_check(
    link="failure:surveys fall for other reasons",
    implication="in 2022-2025 surveys were weak and activity steady: in most state months hard momentum did not "
    "fall six months later (the false alarm the card expects); no return after 2021 is read",
    refuted_if="a description of the state and of activity, not of returns",
)
def false_alarms(ctx):
    _, H, _, state = _cell(ctx)
    y = H.shift(-6) - H
    d = pd.DataFrame({"state": state, "y": y})
    w = d[(d.index >= "2022-01-01") & (d.index <= ST.READ_TO)]
    on = w[w.state == 1]
    known = on.dropna(subset=["y"])
    share = float((known.y >= 0).mean()) if len(known) else np.nan
    early = d[
        (d.index >= ST.FIRST_STATE) & (d.index <= "2021-12-31") & (d.state == 1)
    ].dropna(subset=["y"])
    nums = {"state_months_2022_2025_09": len(on), "of_months": len(w), "with_6m_outcome": len(known),
            "share_no_fall": _f(share), "mean_dH6": _f(known.y.mean()),
            "for_reference_2001_2021_share_no_fall": _f((early.y >= 0).mean()),
            "for_reference_2001_2021_mean_dH6": _f(early.y.mean())}  # fmt: skip
    if len(known) and share > 0.5:
        return Outcome(
            "holds",
            nums,
            f"{share:.0%} of {len(known)} state months: no fall in activity 6 months on",
        )
    return Outcome(
        "undecided",
        nums,
        f"{share:.0%} of {len(known)} state months: no fall in activity 6 months on",
    )


@eda_check(
    link="who",
    implication="post hoc: the lead survives hard momentum's own level (mean reversion), not only its 3-month change",
    refuted_if="the coefficient on G loses its sign or most of its size once H_t is a control",
    post_hoc=True,
)
def lead_beyond_mean_reversion(ctx):
    S, H, G, _ = _cell(ctx)
    nums = {}
    for k in (3, 6):
        y = H.shift(-k) - H
        d = pd.concat([y, G, H - H.shift(3), H, S], axis=1).dropna()
        X = np.column_stack([np.ones(len(d)), d.iloc[:, 1], d.iloc[:, 2], d.iloc[:, 3]])
        fit = ols_hac(d.iloc[:, 0].to_numpy(), X, lags=k)
        b, se = fit["beta"], fit["se"]
        X2 = np.column_stack(
            [np.ones(len(d)), d.iloc[:, 4], d.iloc[:, 2], d.iloc[:, 3]]
        )
        fit2 = ols_hac(d.iloc[:, 0].to_numpy(), X2, lags=k)
        nums[f"k{k}"] = {"b_G": _f(b[1], 4), "t_G": _f(b[1] / se[1], 2), "b_H_level": _f(b[3], 4),
                         "t_H_level": _f(b[3] / se[3], 2), "b_S_given_H": _f(fit2["beta"][1], 4),
                         "t_S_given_H": _f(fit2["beta"][1] / fit2["se"][1], 2), "n": len(d)}  # fmt: skip
    nums["why"] = (
        "G = S - H contains -H; if H mean-reverts, G predicts a rise in H with no survey information. "
        "With H_t as a control the coefficient on G is the survey's own part (= coefficient on S)."
    )
    base = lead_table(ctx)[ST.BASE_CELL]
    keep = [
        (nums[f"k{k}"]["b_G"] or 0) > 0
        and (nums[f"k{k}"]["b_G"] or 0) >= 0.5 * (base[f"k{k}"]["b"] or 0)
        for k in (3, 6)
    ]
    if all(keep) and all((nums[f"k{k}"]["t_G"] or 0) > 2 for k in (3, 6)):
        return Outcome(
            "holds",
            nums,
            "the survey's own part predicts activity beyond mean reversion",
        )
    if not any(keep):
        return Outcome(
            "refuted",
            nums,
            "with H_t as control the coefficient on G loses its sign or half its size",
        )
    return Outcome("undecided", nums, "mixed across horizons")


def _trailing(ctx, months: int) -> pd.Series:
    """SPY excess return over the ``months`` calendar months up to each month end (past only), to 2021-12."""
    m = _monthly_excess(ctx)
    lm = np.log1p(m).rolling(months, min_periods=months).sum()
    out = np.expm1(lm)
    return pd.Series(out.reindex(ctx.ends.to_period("M")).to_numpy(), index=ctx.ends)


def spell_table(ctx) -> list:
    """Each spell of the base state: onset, length, SPY drawdown at onset, activity six months on (no forward return)."""
    _, H, _, state = _cell(ctx)
    s = state.dropna()
    close = ctx.close["SPY"].dropna()
    dd = close / close.rolling(252, min_periods=126).max() - 1.0
    tr6 = _trailing(ctx, 6)
    out, start = [], None
    for i, (t, v) in enumerate(s.items()):
        if v == 1 and start is None:
            start = t
        last = i == len(s) - 1
        if start is not None and (v == 0 or last):
            end = s.index[i - 1] if v == 0 else t
            n = int(((s.index >= start) & (s.index <= end)).sum())
            h6 = H.shift(-6).get(start, np.nan) - H.get(start, np.nan)
            out.append({"onset": str(start.date()), "last_month_on": str(end.date()), "months": n,
                        "spy_drawdown_at_onset": _f(dd.asof(start)), "H_at_onset": _f(H.get(start)),
                        "dH6_after_onset": _f(h6),
                        "spy_excess_6m_before_onset": _f(tr6.get(start)) if start <= ST.TRAIN_END else None})  # fmt: skip
            start = None
    return out


@eda_check(
    link="pressure",
    implication="post hoc, after the looks: the survey score moves with stock prices that already moved, so the "
    "state is priced when it turns on (reads returns before each month end only, to 2021-12)",
    refuted_if="the gap is unrelated to past stock returns (|corr| < 0.1) and past returns differ by under 1 point "
    "between state and no-state months",
    post_hoc=True,
)
def state_follows_prices(ctx):
    S, H, G, state = _cell(ctx)
    nums = {}
    for k in (3, 6):
        tr = _trailing(ctx, k)
        d = pd.DataFrame({"S": S, "H": H, "G": G, "state": state, "tr": tr}).dropna()
        nums[f"past_{k}m"] = {
            "corr_S": _f(d.S.corr(d.tr)), "corr_H": _f(d.H.corr(d.tr)), "corr_G": _f(d.G.corr(d.tr)),
            "mean_past_spy_excess_state_on": _f(d[d.state == 1].tr.mean(), 4),
            "mean_past_spy_excess_state_off": _f(d[d.state == 0].tr.mean(), 4), "months": len(d),
        }  # fmt: skip
    nums["spells"] = spell_table(ctx)
    nums[
        "window"
    ] = "month ends 2001-06 to 2021-12 for the return part; spells to 2025-09 without returns after 2021"
    a = nums["past_6m"]
    nums["rule_note"] = (
        "post hoc twice: written after the looks, and its first rule (survey score S against activity score H) "
        "was replaced after the first output by this one, which tests the state itself, as the implication says"
    )
    gap_priced = (
        abs(a["corr_G"] or 0) >= 0.1
        or abs(
            (a["mean_past_spy_excess_state_on"] or 0)
            - (a["mean_past_spy_excess_state_off"] or 0)
        )
        >= 0.01
    )
    msg = (
        f"past 6-month SPY excess: corr with G {a['corr_G']}, with S {a['corr_S']}; "
        f"state on {a['mean_past_spy_excess_state_on']:+.2%}, off {a['mean_past_spy_excess_state_off']:+.2%}"
    )
    return Outcome("holds" if gap_priced else "refuted", nums, msg)
