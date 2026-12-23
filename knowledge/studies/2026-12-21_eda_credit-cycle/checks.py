"""IDEA-111 EDA — the card's own analyses, one @eda_check per row of eda_plan.md §3 (G226).

Declared 2026-12-21 with the plan, before any data; implemented 2026-12-22 after the lead's go and the owner's sign-off
of the rungs. Every row reads the monthly frame of ``state.py`` (BAA10Y from 1993, funds from 2002-07, to 2025-09-30).
Rows that group credit returns by the spread state (``wide_spreads_pay``, ``failure_default_wave``) read returns to
2021-12-31 only and were run after the two P7 looks were recorded (DX52); they describe the looks, they are not looks.
Rows marked blocked need ICI flows and iShares NAV, not in the lake. Reading rules, written with this file before its
first run: "holds" needs the stated sign with a NW t of 2 or more where a t is given; listed in eda.md §5.

Two rows corrected on 2026-12-23 (page and record audit, G280), same data, rule and period; no look was re-run:
``failure_treasuries_sold`` read the VIX one trading day late (the publication lag) while describing the same day's
return, so it measured the day after a jump; it now reads the VIX on its own date and applies the plan's rule as
written. ``tight_spreads_widen`` counted its Newey-West lags in rows although the tight months have gaps of years; the
status now uses calendar months.

    PYTHONPATH=. python -m knowledge.shared.eda run knowledge/studies/2026-12-21_eda_credit-cycle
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
from knowledge.shared.eda.stats import mean_nw

HERE = Path(__file__).resolve().parent
BLOCKED = "not run: needs ICI weekly flows and iShares daily NAV, not in the lake (hand download on the owner's yes)"
TRAIN_END = pd.Period("2021-12", "M")


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    sys.modules[name] = m
    s.loader.exec_module(m)
    return m


ST = _load("idea111_state", HERE / "state.py")


def _f(x, k=4):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return x
    return None if not np.isfinite(x) else round(x, k)


def _p(s):
    return pd.Period(s, "M")


def mean_t_calendar(x: pd.Series, lags: int) -> float:
    """t of the mean of a monthly series with gaps: Bartlett weights by months apart, not by rows apart."""
    e = (x - x.mean()).to_numpy()
    at = np.array([p.ordinal for p in x.index])
    w = np.clip(1 - np.abs(at[:, None] - at[None, :]) / (lags + 1), 0, None)
    return float(x.mean() / (np.sqrt(e @ w @ e) / len(x)))


def vix_jump_days(days: pd.DatetimeIndex) -> pd.Series:
    """1 on the days whose own VIX close is at least 1.5x its 21-day low (``vol_spike``'s rule on the VIX's own date).

    For a description of the same day only. ``vol_spike`` itself carries the VIX from its publication date, the next
    trading day: right for a decision, a day late for "what did the fund do on the day of the jump".
    """
    from alpha_research.quant_data.pit import get_publication_lag
    from knowledge.shared.eda.data import load_fred

    v = load_fred(["VIXCLS"], start="2002-01-01")["VIXCLS"].dropna()
    v.index = v.index - pd.Timedelta(days=get_publication_lag("VIXCLS"))
    ratio = v / v.rolling(21, min_periods=15).min()
    return (ratio > 1.5).astype(float).where(ratio.notna()).reindex(days)


def fwd3(h: pd.Series) -> pd.Series:
    """Sum of the next three months' hedged returns (months t+1..t+3), blank if any is missing."""
    return h.shift(-1).rolling(3).sum().shift(-2).where(h.shift(-3).notna())


def build_context(clock=None):
    m, fits = ST.read()
    looks = (
        json.loads((HERE / "p7_looks.json").read_text())
        if (HERE / "p7_looks.json").exists()
        else []
    )
    return SimpleNamespace(m=m, fits=fits, looks=looks, clock=clock)


@eda_check(
    link="who",
    implication="BAA10Y's 10-year percentile is defined month by month without look-ahead",
    refuted_if="a month-end value revised after the fact, or gaps longer than five sessions",
)
def spread_state_audit(ctx):
    m = ctx.m
    s = m["baa10y"]
    p = m["p"]
    n = {
        "first_value": str(s.first_valid_index()),
        "first_state": str(p.first_valid_index()),
        "months": int(s.notna().sum()),
        "missing_month_ends": int(s.isna().sum()),
        "share_wide": _f((p >= ST.WIDE).mean()),
        "share_tight": _f((p <= ST.TIGHT).mean()),
        "level_min": _f(s.min(), 2),
        "level_max": _f(s.max(), 2),
        "level_max_month": str(s.idxmax()),
        "beta_IEF": {k: _f(v["beta_IEF"], 3) for k, v in ctx.fits.items()},
        "beta_IEF_t": {k: _f(v["t"], 2) for k, v in ctx.fits.items()},
    }
    ok = n["missing_month_ends"] == 0
    return Outcome(
        "holds" if ok else "refuted",
        n,
        "BAA10Y read point in time (value known at each business month-end, the lake's publication lag); "
        "first state 1998-01, one month after the plan's 1997-12, because the 60 month-ends are the previous ones",
    )


@eda_check(
    link="pressure",
    implication="wide spreads follow selling (a 5% three-month hedged-credit loss), not calm repricing",
    refuted_if="fewer than half of wide months follow such a loss",
)
def wide_after_selloffs(ctx):
    m = ctx.m[(ctx.m.index >= _p("2002-08")) & (ctx.m.index <= _p("2025-09"))]
    loss = pd.Series(False, index=m.index)
    for k in ("LQD", "HYG"):
        three = m[f"h_{k}"].rolling(3).sum()
        loss |= three <= -0.05
    after = (
        loss.astype(float).rolling(13, min_periods=1).max().astype(bool)
    )  # a loss in this month or the 12 before
    wide = m["p"] >= ST.WIDE
    share = float(after[wide].mean()) if wide.any() else float("nan")
    loss_months = [str(i) for i in m.index[loss]]
    wide_no_loss = [str(i) for i in m.index[wide & ~after]]
    n = {
        "wide_months": int(wide.sum()),
        "share_after_loss": _f(share),
        "loss_months": loss_months,
        "wide_without_loss": wide_no_loss,
    }
    status = "holds" if share >= 2 / 3 else ("refuted" if share < 0.5 else "undecided")
    return Outcome(
        status,
        n,
        "loss: hedged LQD or HYG down 5% or more over three months; 'after': same month or the 12 before",
    )


@eda_check(
    link="trace",
    implication="weekly bond-fund outflows below -2 sd mark the named runs",
    refuted_if="blocked: ICI flows not in the lake",
)
def run_trace_flows(ctx):
    return Outcome("undecided", {}, BLOCKED)


@eda_check(
    link="trace",
    implication="LQD's discount to NAV marks the same runs; HYG's may not",
    refuted_if="LQD never below -2% outside 2020; blocked: no NAV in the lake",
)
def run_trace_discount(ctx):
    return Outcome("undecided", {}, BLOCKED)


@eda_check(
    link="returns",
    implication="hedged credit earns more in the quarter after wide spreads (P7-1, P7-2)",
    refuted_if="slope <= 0 for both LQD and HYG",
)
def wide_spreads_pay(ctx):
    looks = {q["look_id"]: q for q in ctx.looks}
    m = ctx.m[ctx.m.index <= TRAIN_END]
    n = {
        "looks": {
            k: {
                kk: _f(q.get(kk))
                for kk in ("slope", "t", "p_value", "bh_adjusted_p", "n")
            }
            for k, q in looks.items()
        }
    }
    for k, start in (("LQD", "2002-08"), ("HYG", "2007-05")):
        d = pd.DataFrame({"p": m["p"], "f": fwd3(m[f"h_{k}"])})
        d = d[(d.index >= _p(start))].dropna()
        lehman = (d.index >= _p("2008-07")) & (d.index <= _p("2009-03"))
        grp = {}
        for lab, sel in (
            ("wide", d["p"] >= ST.WIDE),
            ("middle", (d["p"] > ST.TIGHT) & (d["p"] < ST.WIDE)),
            ("tight", d["p"] <= ST.TIGHT),
        ):
            r = (
                mean_nw(d.loc[sel, "f"], lags=3)
                if sel.sum() >= 3
                else {"mean": np.nan, "t": np.nan, "n": int(sel.sum())}
            )
            grp[lab] = {
                "mean_next_quarter": _f(r["mean"]),
                "t": _f(r["t"]),
                "n": int(sel.sum()),
            }
        dx = d[~lehman]
        rx = np.polyfit(dx["p"], dx["f"], 1)[0] if len(dx) > 10 else np.nan
        grp["slope_without_2008-07_to_2009-03"] = _f(rx)
        grp["slope_all_monthly"] = _f(np.polyfit(d["p"], d["f"], 1)[0])
        n[k] = grp
    slopes = [looks[x]["slope"] for x in ("P7-1", "P7-2") if x in looks]
    if len(slopes) < 2:
        return Outcome("undecided", n, "the looks are not recorded yet")
    ts = [looks[x]["t"] for x in ("P7-1", "P7-2")]
    if all(s <= 0 for s in slopes):
        status = "refuted"
    elif all(s > 0 for s in slopes) and max(ts) >= 2:
        status = "holds"
    else:
        status = "undecided"
    return Outcome(
        status,
        n,
        "looks P7-1/P7-2 as recorded; the next-quarter hedged return by fifth and the slope without Lehman are a "
        "description of the looks, training months only, not counted",
    )


@eda_check(
    link="returns",
    implication="stepping out while the trace is on avoids the loss and the re-entry catches most of the rebound (P7-3)",
    refuted_if="hedged return while the trace is on >= 0, or re-entry after most of the rebound; blocked",
)
def run_exit_then_reentry(ctx):
    return Outcome("undecided", {}, BLOCKED + "; P7-3 not run and not counted")


@eda_check(
    link="returns",
    implication="tight spreads are followed by widening over 24 months (1998 to 2021-12)",
    refuted_if="narrowing or no change after tight months",
)
def tight_spreads_widen(ctx):
    m = ctx.m[ctx.m.index <= TRAIN_END]
    s = m["baa10y"]
    ch = s.shift(-24) - s
    d = pd.DataFrame({"p": m["p"], "ch": ch}).dropna()
    tight = d[d["p"] <= ST.TIGHT]["ch"]
    allm = d["ch"]
    rt = mean_nw(tight, lags=24)
    n = {
        "tight_mean_change_pp": _f(rt["mean"], 3),
        "tight_t_nw24": _f(rt["t"], 2),
        "tight_t_calendar24": _f(mean_t_calendar(tight, 24), 2),
        "tight_n": int(len(tight)),
        "all_mean_change_pp": _f(allm.mean(), 3),
        "all_n": int(len(allm)),
        "tight_share_widened": _f((tight > 0).mean(), 3),
        "tight_months_first_last": [str(tight.index.min()), str(tight.index.max())]
        if len(tight)
        else None,
        "last_start_month": str(d.index.max()),
    }
    if rt["mean"] <= 0:
        status = "refuted"
    elif rt["mean"] > allm.mean() and n["tight_t_calendar24"] >= 2:
        status = "holds"
    else:
        status = "undecided"
    return Outcome(
        status,
        n,
        "BAA10Y change from month t to t+24, t from 1998-01 to 2019-12 (ends by 2021-12); NW lag 24 calendar months "
        "(corrected 2026-12-23: the lag of 24 rows first used, t 2.37, ignores the gaps between tight months)",
    )


@eda_check(
    link="returns",
    implication="at tight spreads the short and BB rungs pay more per unit of risk than LQD and HYG",
    refuted_if="the safe rungs no better in tight months than in others",
)
def safe_rungs_at_tight(ctx):
    m = ctx.m[ctx.m.index <= _p("2025-09")]
    tight = m["p"] <= ST.TIGHT
    out = {}
    for rung, base in (("VCSH", "LQD"), ("IGSB", "LQD"), ("HYBB", "HYG")):
        d = m[[f"x_{rung}", f"x_{base}"]].dropna()
        t = tight.reindex(d.index)

        def ratio(sel, col):
            x = d.loc[sel, col]
            return (
                float(x.mean() / x.std() * np.sqrt(12))
                if len(x) >= 6 and x.std() > 0
                else float("nan")
            )

        out[f"{rung}_vs_{base}"] = {
            "first": str(d.index.min()),
            "tight_months": int(t.sum()),
            "rung_tight": _f(ratio(t, f"x_{rung}"), 2),
            "base_tight": _f(ratio(t, f"x_{base}"), 2),
            "rung_other": _f(ratio(~t, f"x_{rung}"), 2),
            "base_other": _f(ratio(~t, f"x_{base}"), 2),
        }
    gaps = []
    for v in out.values():
        if all(
            np.isfinite(
                [
                    v[k] or np.nan
                    for k in ("rung_tight", "base_tight", "rung_other", "base_other")
                ]
            )
        ):
            gaps.append(
                (v["rung_tight"] - v["base_tight"])
                - (v["rung_other"] - v["base_other"])
            )
    out["gap_in_gap"] = [_f(g, 2) for g in gaps]
    if not gaps:
        status = "undecided"
    elif all(g > 0 for g in gaps):
        status = "holds"
    elif all(g <= 0 for g in gaps):
        status = "refuted"
    else:
        status = "undecided"
    return Outcome(
        status,
        out,
        "annualised excess return over volatility, same-month returns grouped by the month-end state (contemporaneous, "
        "not a forecast), each pair from its first common full month to 2025-09",
    )


@eda_check(
    link="failure:equity_bear",
    implication="buying when wide loses first inside a default wave",
    refuted_if="no difference inside and outside equity_bear",
)
def failure_default_wave(ctx):
    m = ctx.m[ctx.m.index <= TRAIN_END]
    out = {}
    for k, start in (("LQD", "2002-08"), ("HYG", "2007-05")):
        d = pd.DataFrame(
            {"p": m["p"], "f": fwd3(m[f"h_{k}"]), "bear": m["equity_bear"]}
        )
        d = d[(d.index >= _p(start))].dropna()
        w = d[d["p"] >= ST.WIDE]
        inside, outside = w[w["bear"] == 1]["f"], w[w["bear"] == 0]["f"]
        out[k] = {
            "wide_in_bear_n": int(len(inside)),
            "wide_in_bear_mean": _f(inside.mean()),
            "wide_in_bear_months": [str(i) for i in inside.index],
            "wide_outside_n": int(len(outside)),
            "wide_outside_mean": _f(outside.mean()),
        }
    lq = out["LQD"]
    if lq["wide_in_bear_n"] == 0:
        status = "undecided"
    elif (lq["wide_in_bear_mean"] or 0) < 0 < (lq["wide_outside_mean"] or 0):
        status = "holds"
    elif abs((lq["wide_in_bear_mean"] or 0) - (lq["wide_outside_mean"] or 0)) < 0.005:
        status = "refuted"
    else:
        status = "undecided"
    return Outcome(
        status,
        out,
        "next three months' hedged return after wide month-ends, inside and outside equity_bear; training months only",
    )


@eda_check(
    link="failure:qe_expanding",
    implication="a backstop ends the run before the selling runs out, so the trace-based re-entry is late",
    refuted_if="the trace turns off before 2020-03-23; blocked",
)
def failure_backstop(ctx):
    m = ctx.m
    seg = m[(m.index >= _p("2020-01")) & (m.index <= _p("2020-12"))]
    n = {
        "hedged_LQD_by_month": {str(i): _f(v) for i, v in seg["h_LQD"].items()},
        "hedged_HYG_by_month": {str(i): _f(v) for i, v in seg["h_HYG"].items()},
        "p_by_month": {str(i): _f(v, 3) for i, v in seg["p"].items()},
    }
    return Outcome(
        "undecided",
        n,
        BLOCKED
        + ". What can be shown: the 2020 path of hedged credit and of the spread state (descriptive)",
    )


@eda_check(
    link="failure:vol_spike",
    implication="Treasuries fall with credit in a run, so the exit goes to bills",
    refuted_if="IEF positive on vol_spike days as reliably as on other days",
)
def failure_treasuries_sold(ctx):
    from knowledge.shared.eda.data import load_cash, load_etf_panel

    p = load_etf_panel(["IEF", "LQD", "HYG"], start="2002-08-01")
    days = p["ret"].index
    cash = load_cash(days)
    x = p["ret"].sub(cash, axis=0)
    spike = vix_jump_days(days)
    on, off = x[spike == 1], x[spike == 0]
    first = x[(spike == 1) & (spike.shift(1) != 1)]
    to21, late = x.index <= "2021-12-31", x.index > "2021-12-31"

    def ief(sel):
        r = x.loc[sel, "IEF"]
        return {
            "days": int(len(r)),
            "share_up": _f((r > 0).mean(), 3),
            "mean_bp": _f(r.mean() * 1e4, 1),
        }

    mar = x.loc["2020-03-09":"2020-03-18"]
    n = {
        "spike_days": int(len(on)),
        "IEF_share_up_on_spike": _f((on["IEF"] > 0).mean(), 3),
        "IEF_share_up_other": _f((off["IEF"] > 0).mean(), 3),
        "IEF_mean_bp_on_spike": _f(on["IEF"].mean() * 1e4, 2),
        "IEF_mean_bp_other": _f(off["IEF"].mean() * 1e4, 2),
        "IEF_down_when_LQD_down_on_spike": _f(
            ((on["IEF"] < 0) & (on["LQD"] < 0)).mean(), 3
        ),
        "first_day_of_a_jump": {
            "days": int(len(first)),
            "share_up": _f((first["IEF"] > 0).mean(), 3),
            "mean_bp": _f(first["IEF"].mean() * 1e4, 1),
        },
        "to_2021": {
            "spike": ief((spike == 1) & to21),
            "other": ief((spike == 0) & to21),
        },
        "2022_to_2025-09": {
            "spike": ief((spike == 1) & late),
            "other": ief((spike == 0) & late),
        },
        "2020-03-09_to_18": {
            "IEF": _f(mar["IEF"].sum()),
            "LQD": _f(mar["LQD"].sum()),
            "HYG": _f(mar["HYG"].sum()),
        },
    }
    up_on, up_off = n["IEF_share_up_on_spike"], n["IEF_share_up_other"]
    # the plan's rule: refuted when IEF is positive on spikes as reliably as on other days; March 2020 is shown beside it
    status = "refuted" if up_on >= up_off else "holds"
    return Outcome(
        status,
        n,
        "daily excess returns over bills, 2002-08 to 2025-09; a spike day = the day's own VIX close at least 1.5x its "
        "21-day low (corrected 2026-12-23: the first version read the VIX a day late, so it measured the day after: "
        "48.2% up, -0.8 bp, holds)",
    )


@eda_check(
    link="failure:rates_rising",
    implication="in 2022 the trace fires with no fire sale and the step-out costs carry",
    refuted_if="a description of the cost; blocked",
)
def failure_slow_outflows(ctx):
    m = ctx.m
    y = m[(m.index >= _p("2022-01")) & (m.index <= _p("2022-12"))]
    n = {
        "2022_hedged_LQD": _f(y["h_LQD"].sum()),
        "2022_hedged_HYG": _f(y["h_HYG"].sum()),
        "2022_p_range": [_f(y["p"].min(), 3), _f(y["p"].max(), 3)],
        "2022_rates_rising_months": int(y["rates_rising"].sum()),
    }
    return Outcome(
        "undecided",
        n,
        BLOCKED
        + ". What can be shown: 2022's hedged credit and spread state (descriptive)",
    )


@eda_check(
    link="failure:not measurable",
    implication="frothy issuance lowers credit returns at any spread",
    refuted_if="not measurable: no free issuer-quality series in the lake",
)
def failure_issuer_quality(ctx):
    return Outcome(
        "undecided", {}, "not measurable: no free issuer-quality series in the lake"
    )
