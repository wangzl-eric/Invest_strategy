"""IDEA-110 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §3.

Declared 2026-12-21 (G225) with the plan, before any data; implemented 2026-12-22 after the owner's sign-off of the six
new ETFs (about 07:53 SGT, relayed by the lead) and before any check ran. Every row reads the monthly frame of
``state.py`` (monthly excess returns over bills, the residual fit to 2021-12, the wave clock, regime months), read to
2025-09-30. The reading rules below (a t of 2 for "larger", under 1 for "about equal") were written with the code, before
the first run; they are listed in eda.md §5.

    PYTHONPATH=. python -m knowledge.shared.eda run knowledge/studies/2026-12-21_eda_fallen-angels
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.stats import mean_nw, ols_hac

HERE = Path(__file__).resolve().parent
DESIGN_CAPITAL = 100_000  # factory_config.yaml capital.design: an upper bound on the high-yield position


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    sys.modules[name] = m
    s.loader.exec_module(m)
    return m


ST = _load("idea110_state", HERE / "state.py")


def _f(x, k=4):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return x
    return None if not np.isfinite(x) else round(x, k)


def _p(s):
    return pd.Period(s, "M")


def _slope(y: pd.Series, x: pd.Series, lags=3):
    d = pd.concat([y, x], axis=1).dropna()
    X = np.column_stack([np.ones(len(d)), d.iloc[:, 1].to_numpy()])
    fit = ols_hac(d.iloc[:, 0].to_numpy(), X, lags=lags)
    return {
        "a": float(fit["beta"][0]),
        "a_t": float(fit["beta"][0] / fit["se"][0]),
        "b": float(fit["beta"][1]),
        "b_t": float(fit["beta"][1] / fit["se"][1]),
        "n": len(d),
    }


def _diff_t(e: pd.Series, flag: pd.Series):
    """Mean of e where flag is 1 minus where it is 0, with its NW t (lag 3), from e on [1, flag]."""
    d = pd.concat([e, flag.astype(float)], axis=1).dropna()
    r = _slope(d.iloc[:, 0], d.iloc[:, 1])
    on = d[d.iloc[:, 1] == 1].iloc[:, 0]
    off = d[d.iloc[:, 1] == 0].iloc[:, 0]
    return {
        "mean_on": float(on.mean()),
        "n_on": len(on),
        "mean_off": float(off.mean()),
        "n_off": len(off),
        "diff": r["b"],
        "t": r["b_t"],
    }


def build_context(clock=None):
    m, fits = ST.read()
    m = m[m.index >= _p("2012-01")]
    return SimpleNamespace(m=m, fits=fits, clock=clock)


@eda_check(
    link="who",
    implication="the forced seller is documented outside our data",
    refuted_if="not testable with free data",
)
def seller_on_record(ctx):
    return Outcome(
        "holds",
        {
            "ejl_2011": "insurers sell under capital pressure; median price falls about 10% in the two weeks before the cut",
            "dnr_2019": "index-forced sales; price lowest at the month-end exclusion, recovers over 30 days",
            "ach_2012_against": "no-news downgrades: -1.21% (t -1.23); the rebound is in bad-news cases",
        },
        "documented in the literature (citations.md); Ambrose, Cai and Helwege cut against the rebound part. "
        "Not testable with free data.",
    )


def _wave_sum(e: pd.Series, w: str) -> float:
    a, b = ST.WAVE_MONTHS[w]
    s = e[(e.index >= _p(a)) & (e.index <= _p(b))]
    return float(s.sum()) if s.notna().all() and len(s) else float("nan")


@eda_check(
    link="pressure",
    implication="in W1 and W2 the fallen-angel fund falls by more than HYG, LQD and IEF explain",
    refuted_if="the summed residual is zero or positive in both waves",
)
def wave_drawdown(ctx):
    m = ctx.m
    n = {
        "ANGL_W1": _wave_sum(m["e_ANGL"], "W1"),
        "ANGL_W2": _wave_sum(m["e_ANGL"], "W2"),
        "FALN_W2": _wave_sum(m["e_FALN"], "W2"),
    }
    per_month = {
        w: {
            str(k): _f(v)
            for k, v in m["e_ANGL"][(m.index >= _p(a)) & (m.index <= _p(b))].items()
        }
        for w, (a, b) in ST.WAVE_MONTHS.items()
    }
    neg = [n["ANGL_W1"] < 0, n["ANGL_W2"] < 0]
    status = "holds" if all(neg) else ("refuted" if not any(neg) else "undecided")
    return Outcome(
        status,
        {**{k: _f(v) for k, v in n.items()}, "ANGL_by_month": per_month},
        "summed monthly residual over the wave months (W1 2015-12..2016-03, W2 2020-02..2020-05)",
    )


def _path(e: pd.Series, start: str):
    s = _p(start)
    seg = e[(e.index >= s - 6) & (e.index <= s + ST.POST)].dropna()
    cum = seg.cumsum()
    pre = float(cum[cum.index < s].iloc[-1]) if (cum.index < s).any() else 0.0
    w_end = _p(ST.WAVE_MONTHS[[k for k, v in ST.WAVES.items() if v == start][0]][1])
    at_end = float(cum.loc[w_end]) if w_end in cum.index else float("nan")
    after = cum[cum.index > w_end]
    back = after[after >= pre]
    return {
        "pre": pre,
        "at_wave_end": at_end,
        "low": float(cum.min()),
        "low_month": str(cum.idxmin()),
        "at_plus24": float(cum.iloc[-1]),
        "last_month": str(cum.index[-1]),
        "back_above_pre": str(back.index[0]) if len(back) else None,
        "path": {str(k): _f(v) for k, v in cum.items()},
    }


@eda_check(
    link="trace",
    implication="the residual falls into the wave and recovers after it (a V)",
    refuted_if="no fall, or a fall that never recovers",
)
def wave_v_shape(ctx):
    m = ctx.m
    out = {
        "ANGL_W1": _path(m["e_ANGL"], ST.WAVES["W1"]),
        "ANGL_W2": _path(m["e_ANGL"], ST.WAVES["W2"]),
        "FALN_W2": _path(m["e_FALN"], ST.WAVES["W2"]),
    }
    v = []
    for k in ("ANGL_W1", "ANGL_W2"):
        o = out[k]
        fell = o["at_wave_end"] < o["pre"]
        v.append(fell and o["back_above_pre"] is not None)
    fell_any = any(
        out[k]["at_wave_end"] < out[k]["pre"] for k in ("ANGL_W1", "ANGL_W2")
    )
    status = "holds" if all(v) else ("refuted" if not fell_any else "undecided")
    return Outcome(
        status,
        out,
        "cumulative residual from 6 months before to 24 months after each wave start",
    )


@eda_check(
    link="returns",
    implication="the residual is larger after waves (forced sale), not the same in every month (BB tilt)",
    refuted_if="equal (|t| < 1), or larger outside the waves",
)
def steady_or_wave(ctx):
    m = ctx.m[(ctx.m.index >= _p("2012-05")) & (ctx.m.index <= _p("2025-09"))]
    flag = (m["wave"] == 1).astype(float)
    out = {}
    for f, start in (("ANGL", "2012-05"), ("FALN", "2016-07")):
        e = m.loc[m.index >= _p(start), f"e_{f}"]
        out[f] = {k: _f(v) for k, v in _diff_t(e, flag.loc[e.index]).items()}
        ex = (m[f"x_{f}"] - m["x_HYG"]).loc[e.index]
        out[f + "_minus_HYG_raw"] = {
            k: _f(v) for k, v in _diff_t(ex, flag.loc[e.index]).items()
        }
        out[f + "_resid_mean_all"] = {k: _f(v) for k, v in mean_nw(e, lags=3).items()}
    d, t = out["ANGL"]["diff"], out["ANGL"]["t"]
    status = (
        "holds"
        if (d > 0 and t >= 2)
        else ("refuted" if (d <= 0 or abs(t) < 1) else "undecided")
    )
    return Outcome(
        status,
        out,
        "mean residual in post-wave months minus the rest, NW t (lag 3), 2012-05 to 2025-09",
    )


@eda_check(
    link="failure:BB tilt",
    implication="ANGL earns more than a BB-only fund (HYBB) at the same duration",
    refuted_if="ANGL about equal to HYBB (|t| < 1) or below it",
)
def bb_tilt_rival(ctx):
    m = ctx.m[(ctx.m.index >= _p("2020-11")) & (ctx.m.index <= _p("2025-09"))]
    y = m["x_ANGL"] - m["x_HYBB"]
    r = _slope(y, m["x_IEF"])
    raw = mean_nw(y, lags=3)
    angl_e = mean_nw(m["e_ANGL"], lags=3)
    n = {
        "alpha_after_IEF": _f(r["a"]),
        "alpha_t": _f(r["a_t"]),
        "beta_IEF": _f(r["b"]),
        "n": r["n"],
        "raw_mean_diff": _f(raw["mean"]),
        "raw_t": _f(raw["t"]),
        "ANGL_resid_same_months": _f(angl_e["mean"]),
        "ANGL_resid_t": _f(angl_e["t"]),
    }
    a, t = r["a"], r["a_t"]
    status = (
        "holds"
        if (a > 0 and t >= 2)
        else ("refuted" if (a <= 0 or abs(t) < 1) else "undecided")
    )
    return Outcome(
        status,
        n,
        "ANGL minus HYBB monthly excess on IEF's, 2020-11 to 2025-09 (only after W2)",
    )


@eda_check(
    link="failure:rates_rising",
    implication="the excess over HYG is not just longer duration losing in rate rises",
    refuted_if="the residual is negative in rate-rise months (difference t <= -2)",
)
def duration_part(ctx):
    m = ctx.m[(ctx.m.index >= _p("2012-05")) & (ctx.m.index <= _p("2025-09"))]
    e = m["e_ANGL"]
    raw = m["x_ANGL"] - m["x_HYG"]
    out = {
        "resid": {k: _f(v) for k, v in _diff_t(e, m["rates_rising"]).items()},
        "raw_minus_HYG": {k: _f(v) for k, v in _diff_t(raw, m["rates_rising"]).items()},
    }
    y22 = m[m.index.year == 2022]
    out["2022"] = {
        "resid_sum": _f(y22["e_ANGL"].sum()),
        "raw_minus_HYG_sum": _f((y22["x_ANGL"] - y22["x_HYG"]).sum()),
        "ANGL_sum": _f(y22["x_ANGL"].sum()),
        "HYG_sum": _f(y22["x_HYG"].sum()),
    }
    r = out["resid"]
    if r["mean_on"] < 0 and r["t"] <= -2:
        status = "refuted"
    elif abs(r["t"]) < 2:
        status = "holds"
    else:
        status = "undecided"
    return Outcome(
        status, out, "rates_rising at the month's last session; 2022 shown on its own"
    )


@eda_check(
    link="failure:qe_expanding",
    implication="W2's recovery is not only the Fed's buying",
    refuted_if="positive only after W2, and gone without the Fed's months",
)
def fed_buyer(ctx):
    m = ctx.m
    e = m["e_ANGL"]
    w1 = e[(e.index > _p("2015-12")) & (e.index <= _p("2015-12") + 24)]
    w2 = e[(e.index > _p("2020-02")) & (e.index <= _p("2020-02") + 24)]
    fed = (w2.index >= _p(ST.FED[0])) & (w2.index <= _p(ST.FED[1]))
    w2x = w2[~fed]
    n = {
        "after_W1": {k: _f(v) for k, v in mean_nw(w1, lags=3).items()},
        "after_W2": {k: _f(v) for k, v in mean_nw(w2, lags=3).items()},
        "after_W2_without_fed_months": {
            k: _f(v) for k, v in mean_nw(w2x, lags=3).items()
        },
        "W2_fed_months_sum": _f(w2[fed].sum()),
        "qe": {
            k: _f(v)
            for k, v in _diff_t(e[e.index >= _p("2012-05")], m["qe_expanding"]).items()
        },
    }
    pos1 = n["after_W1"]["mean"] > 0
    pos2x = n["after_W2_without_fed_months"]["mean"] > 0
    if pos1:
        status = "holds"
    elif not pos2x:
        status = "refuted"
    else:
        status = "undecided"
    return Outcome(
        status,
        n,
        "mean monthly residual in the 24 months after each wave start; Fed months 2020-04..2020-12",
    )


@eda_check(
    link="failure:equity_bear",
    implication="in equity bear markets the fallen-angel fund does not fall far below HYG on defaults",
    refuted_if="a large negative residual that does not recover",
)
def deep_recession(ctx):
    m = ctx.m[(ctx.m.index >= _p("2012-05")) & (ctx.m.index <= _p("2025-09"))]
    e = m["e_ANGL"]
    bear = m["equity_bear"]
    tr = m[m.index <= _p("2021-12")]
    k = float(tr["x_ANGL"].std() / tr["x_HYG"].std())
    diff = m["x_ANGL"] - k * m["x_HYG"]
    n = {
        "bear_months": [str(i) for i in m.index[bear == 1]],
        "resid": {kk: _f(v) for kk, v in _diff_t(e, bear).items()},
        "ANGL_minus_HYG_same_vol": {kk: _f(v) for kk, v in _diff_t(diff, bear).items()},
        "hyg_scale": _f(k),
    }
    r = n["resid"]
    if r["n_on"] == 0:
        status = "undecided"
    elif r["mean_on"] < -0.01 and r["t"] <= -2:
        status = "refuted"
    else:
        status = "holds"
    return Outcome(
        status,
        n,
        "equity_bear at the month's last session; HYG scaled to ANGL's 2012-05..2021-12 volatility",
    )


@eda_check(
    link="failure:dilution",
    implication="the effect survives the funds holding old fallen angels",
    refuted_if="not measurable: no free history of the funds' holdings by downgrade date",
)
def old_angels(ctx):
    return Outcome(
        "undecided", {}, "not measurable: no free history of holdings by downgrade date"
    )


@eda_check(
    link="failure:implementation",
    implication="the fund can be held in the book's size",
    refuted_if="median daily dollar volume below 50 times the sleeve's position",
)
def cost_and_liquidity(ctx):
    from knowledge.shared.eda.data import load_etf_panel

    p = load_etf_panel(["ANGL", "FALN", "HYG", "HYBB"], start="2024-10-01")
    dv = (p["close"] * p["volume"]).loc["2024-10-01":"2025-09-30"]
    med = dv.median()
    n = {
        "median_dollar_volume": {t: _f(v, 0) for t, v in med.items()},
        "expense_ratio": {"ANGL": 0.0025, "FALN": 0.0025, "HYG": 0.0049, "HYBB": None},
        "position_upper_bound": DESIGN_CAPITAL,
        "multiple_ANGL": _f(med["ANGL"] / DESIGN_CAPITAL, 1),
        "multiple_FALN": _f(med["FALN"] / DESIGN_CAPITAL, 1),
    }
    status = "holds" if med["ANGL"] >= 50 * DESIGN_CAPITAL else "refuted"
    return Outcome(
        status,
        n,
        "daily volume read for this row only (not returns), 2024-10 to 2025-09; HYBB expense ratio not checked",
    )
