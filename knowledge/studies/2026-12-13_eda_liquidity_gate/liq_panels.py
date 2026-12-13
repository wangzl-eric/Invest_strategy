# 2026-12-13: written by researcher etf-pairs-rv (goal G131): panels P1, P4 and P8 of eda_plan.md §3, seen years only.
"""P1 input audit, P4 events, P8 redundancy → ``data/panels.json``.

    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_liquidity_gate/liq_panels.py

Squeezes (label) and alarms (signal) sit in two tables that are not joined: alarms are counted by year only.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import checks as ck  # noqa: E402
import liq_inputs as li  # noqa: E402
import liq_rules as sq  # noqa: E402


def f(x, n=3):
    return None if x is None or not np.isfinite(float(x)) else round(float(x), n)


def audit(ctx) -> list[dict]:
    rows = []
    for c in sq.INDICATORS:
        p = ctx.pct[c].reindex(ctx.win)
        rows.append(
            {
                "indicator": c,
                "missing": int(p.isna().sum()),
                "median_reading": f(p.median()),
                "autocorrelation_1": f(p.autocorr(1)),
                "autocorrelation_21": f(p.autocorr(21)),
                "share_at_0.80": f((p >= sq.OUT_AT).mean()),
            }
        )
    for c in list(sq.SIGNS) + ["average"]:
        p = (ctx.average if c == "average" else ctx.five[c]).reindex(ctx.win)
        rows.append(
            {
                "indicator": f"sign: {c}" if c != "average" else "five-sign average",
                "missing": int(p.isna().sum()),
                "median_reading": f(p.median()),
                "autocorrelation_1": f(p.autocorr(1)),
                "autocorrelation_21": f(p.autocorr(21)),
                "share_at_0.80": f((p >= sq.OUT_AT).mean()),
            }
        )
    return rows


def by_year(ctx) -> dict[str, dict]:
    out = {}
    for g, o in ctx.gates.items():
        on = pd.Series(False, index=o.index)
        on.iloc[sq.spells(o)["on"].to_numpy()] = True
        out[g] = {
            "share_out": {
                int(y): f(v) for y, v in o.groupby(o.index.year).mean().items()
            },
            "alarms": {
                int(y): int(v) for y, v in on.groupby(on.index.year).sum().items()
            },
        }
    return out


def named(first: pd.Timestamp, last: pd.Timestamp) -> str:
    """Events of the shared list between a month before the first squeeze day and the last one."""
    from knowledge.shared.eda.events import load_events

    e = load_events()
    d = pd.to_datetime(e["date"])
    hit = e[(d >= first - pd.Timedelta(days=30)) & (d <= last + pd.Timedelta(days=14))]
    return (
        ", ".join(
            f"{r['name']} {pd.Timestamp(r['date']).date()}" for _, r in hit.iterrows()
        )
        or "none on the list"
    )


def squeeze_table(ctx) -> list[dict]:
    b, lab = ctx.bars, ctx.lab
    days = lab["d1"].index
    w = lab["weights"]
    level = sq.growth(b.ex[sq.UNIVERSE])
    rows = []
    for a, z in ctx.squeezes:
        first, last = days[a], days[z]
        fall = sq.fall_of(
            w.index.get_loc(first), w.index.get_loc(last), w, level.reindex(w.index)
        )
        low = w.index[fall.low]
        unit = w.loc[first]
        held = unit * (level.loc[low] / level.loc[first] - 1)
        usd, baa = ctx.outcome["DTWEXBGS"], ctx.outcome["BAA10Y"]
        us, bs = sq.on_sessions(usd, w.index), sq.on_sessions(baa, w.index)
        reg = ck.regimes(ctx).loc[first]
        rows.append(
            {
                "first": str(first.date()),
                "last": str(last.date()),
                "squeeze_days": int(lab["d1"].iloc[a : z + 1].sum()),
                "low": str(low.date()),
                "sessions_to_low": int(fall.low - fall.first),
                "rows_in_time": int(len(fall.in_time)),
                "fall_pct": f(100 * fall.depth, 1),
                "ten_session_loss_pct": f(100 * lab["parts"].loc[first].sum(), 1),
                "by_sleeve_pct": {
                    k: f(100 * held[list(v)].sum(), 1) for k, v in sq.SLEEVES.items()
                },
                "IEF_pct": f(
                    100 * (level.loc[low, "IEF"] / level.loc[first, "IEF"] - 1), 1
                ),
                "GLD_pct": f(
                    100 * (level.loc[low, "GLD"] / level.loc[first, "GLD"] - 1), 1
                ),
                "SPY_pct": f(
                    100 * (level.loc[low, "SPY"] / level.loc[first, "SPY"] - 1), 1
                ),
                "dollar_pct": f(100 * np.log(us.loc[low] / us.loc[first]), 1),
                "spread_points": f(bs.loc[low] - bs.loc[first], 2),
                "dollar_in_ordinary_moves": f(lab["moves"].loc[first, "dollar"], 1),
                "spread_in_ordinary_moves": f(lab["moves"].loc[first, "spread"], 1),
                "regimes_on": ", ".join(k for k, v in reg.items() if v == 1) or "none",
                "gross_of_the_mix": f(unit.abs().sum(), 1),
                "events": named(first, last),
            }
        )
    return rows


def real_yield_gate(ctx) -> pd.Series:
    """IDEA-092's rule as its card states it: out when the 21-session rise of the 10-year real yield is above an
    ordinary month's move, back when it is zero or less."""
    y = ctx.fred["DFII10"]
    rise = y.diff(21)
    limit = y.diff().rolling(252, min_periods=252).std() * np.sqrt(21)
    return sq.switch(rise > limit, rise <= 0).reindex(ctx.win)


def trend_states(ctx) -> pd.Series:
    """Share of the 17 ETFs whose own trend gate (the recorded book's) is shut."""
    from alpha_research.signals.bundle import load_bundle
    from alpha_research.signals.condition import gate_frame, load_condition_spec
    from alpha_research.signals.spec import SignalInput

    spec = (
        HERE.parents[2]
        / "alpha_research/research/conditions/cond_trend_gate_equity_rp/condition.yaml"
    )
    b = load_bundle(
        [SignalInput(kind="etf_bars", ids=list(sq.UNIVERSE))],
        research_clock=li.SEEN_END,
        start="2002-01-01",
    )
    g = gate_frame(load_condition_spec(spec).conditioner, b, list(sq.UNIVERSE)).reindex(
        ctx.win
    )
    return (g <= 0).where(g.notna()).mean(axis=1)


def redundancy(ctx) -> list[dict]:
    others = {
        "VIX curve alone (IDEA-089)": ctx.gates["vix"],
        "VIX above 30": ctx.fred["VIXCLS"].reindex(ctx.win) > 30,
        "vol_spike": ck.regimes(ctx)["vol_spike"].reindex(ctx.win) == 1,
        "real-yield gate (IDEA-092)": real_yield_gate(ctx),
        "more than half of the trend gates shut": trend_states(ctx) > 0.5,
    }
    rows = []
    for g in ("pair", "five"):
        o = ctx.gates[g]
        for k, v in others.items():
            v = v.astype(bool)
            rows.append(
                {
                    "gate": g,
                    "other": k,
                    "other_on": f(v.mean()),
                    "other_on_while_gate_is_out": f(v[o].mean()),
                    "gate_out_while_other_is_on": f(o[v].mean()),
                    "correlation": f(
                        np.corrcoef(o.astype(float), v.astype(float))[0, 1]
                    ),
                }
            )
    o = ctx.gates["pair"]
    rows.append(
        {
            "gate": "pair",
            "other": "five signs",
            "other_on": f(ctx.gates["five"].mean()),
            "other_on_while_gate_is_out": f(ctx.gates["five"][o].mean()),
            "gate_out_while_other_is_on": f(o[ctx.gates["five"]].mean()),
            "correlation": f(
                np.corrcoef(o.astype(float), ctx.gates["five"].astype(float))[0, 1]
            ),
        }
    )
    return rows


def dollar_when_inverted(ctx) -> dict:
    """Why the pair is out almost as often as the curve: what the dollar's reading is on inverted days."""
    curve = (ctx.fred["VIXCLS"] / ctx.fred["VXVCLS"]).reindex(ctx.win)
    d = ctx.pct["dollar"].reindex(ctx.win)
    inv = curve >= 1
    return {
        "inverted_share": f(inv.mean()),
        "dollar_top_fifth_when_inverted": f((d[inv] >= sq.OUT_AT).mean()),
        "dollar_top_fifth_otherwise": f((d[~inv] >= sq.OUT_AT).mean()),
        "dollar_median_reading_when_inverted": f(d[inv].median()),
    }


def main() -> None:
    ctx = ck.build_context()
    out = {
        "window": [str(ctx.win[0].date()), str(ctx.win[-1].date())],
        "P1_audit": audit(ctx),
        "P1_by_year": by_year(ctx),
        "P4_squeezes": squeeze_table(ctx),
        "P8_redundancy": redundancy(ctx),
        "dollar_when_inverted": dollar_when_inverted(ctx),
        "correlation_of_readings": ctx.five.reindex(ctx.win)
        .corr(method="spearman")
        .round(2)
        .to_dict(),
        "correlation_of_indicators": ctx.pct.reindex(ctx.win)
        .corr(method="spearman")
        .round(2)
        .to_dict(),
    }
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / "data" / "panels.json").write_text(json.dumps(out, indent=1) + "\n")
    print(f"wrote {HERE.name}/data/panels.json")


if __name__ == "__main__":
    main()
