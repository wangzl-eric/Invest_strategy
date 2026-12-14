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
import yaml

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import checks as ck  # noqa: E402
import liq_inputs as li  # noqa: E402
import liq_rules as sq  # noqa: E402

BOOK_MANIFEST = (
    HERE.parents[2] / "alpha_research/research/pool/rp_trend_book_v1/manifest.yaml"
)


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


# --------------------------------------------------------------------------------- added after the first run
def what_the_dollar_removes(ctx) -> dict[str, dict]:
    """Post hoc, signal only. The pair differs from IDEA-089's rule in three ways (one close instead of two, another
    buy-back, and the dollar). One change at a time, so that the dollar's own effect is visible.
    """
    curve = (ctx.fred["VIXCLS"] / ctx.fred["VXVCLS"]).reindex(ctx.win)
    pct = ctx.pct.reindex(ctx.win)
    calm = pct[["vix_curve", "dollar"]].mean(axis=1) < sq.BACK_AT
    inverted, strong = curve >= 1, pct["dollar"] >= sq.OUT_AT
    twice = inverted & inverted.shift(1, fill_value=False)
    both = inverted & strong
    rules = {
        "VIX curve, two closes out, five calm closes back (IDEA-089)": ctx.gates["vix"],
        "VIX curve, one close out, the pair's buy-back": sq.switch(inverted, calm),
        "the same and a strong dollar = the owner's pair": ctx.gates["pair"],
        "VIX curve, two closes out, the pair's buy-back": sq.switch(twice, calm),
        "the same and a strong dollar on both closes": sq.switch(
            both & both.shift(1, fill_value=False), calm
        ),
    }
    return {
        k: {m: f(v) for m, v in ck.alarm_facts(o).items()} for k, o in rules.items()
    }


def what_the_books_lost(ctx) -> list[dict]:
    """Post hoc, label side only. The recorded books over cash, from the close of the first squeeze day to the mix's low.
    The trend book is its run's headline series, as in the curves; the plain core has only the test's vectorized one.
    """
    days, w = ctx.lab["d1"].index, ctx.lab["weights"]
    trend = li.trend_headline()
    books = {
        "core": ck.books(ctx)["core"].excess,
        "trend": (trend - ctx.bars.cash.reindex(trend.index)).dropna(),
    }
    level = sq.growth(ctx.bars.ex[sq.UNIVERSE]).reindex(w.index)
    rows = []
    for a, z in ctx.squeezes:
        fall = sq.fall_of(w.index.get_loc(days[a]), w.index.get_loc(days[z]), w, level)
        row = {"first": str(days[a].date()), "low": str(w.index[fall.low].date())}
        for name, excess in books.items():
            e = excess.loc[days[a] : w.index[fall.low]].iloc[1:]
            known = excess.index[0] <= days[a]
            row[f"{name}_pct"] = f(100 * ((1 + e).prod() - 1), 1) if known else None
        rows.append(row)
    return rows


def ordinary_risk(ctx) -> dict[str, float]:
    """Post hoc. What each sleeve's part of the mix moves on all days of 2008 to 2021, % a year: the mix gives the five
    sleeves equal risk, so a sleeve that takes more than a fifth of a squeeze's loss is sized for calm days.
    """
    ex = ctx.bars.ex
    w = sq.mix_weights(ex[sq.UNIVERSE], sq.SLEEVES).shift(1)
    part = {
        s: (w[e] * ex[e]).sum(axis=1, min_count=1).loc[li.SEEN[0] : li.SEEN[1]]
        for s, e in sq.SLEEVES.items()
    }
    return {s: f(100 * v.std() * np.sqrt(252), 2) for s, v in part.items()}


def trend_book_by_sleeve(ctx) -> list[dict]:
    """Post hoc, label side only. Where the recorded trend book lost between the first squeeze day and the mix's low: the
    event-study tool's split (G116) of the run's vectorized return, % of the book, beside what it held on the first day.
    """
    from alpha_research.backtests.reporting.event_study import book as es

    run = es.load_run(li.lake_root().parent / "data" / "backtest_runs" / li.BOOK_RUN)
    rows = []
    for q in what_the_books_lost(ctx):
        window = es.Window.of(run, q["first"], q["low"])
        got = es.profit_by_holding(run, window).iloc[-1]
        lost = {s: got.reindex(e).sum() for s, e in run.groups().items()}
        lost["cash and costs"] = got.sum() - sum(lost.values())
        held = {
            s: run.weights.loc[q["first"], e].sum() for s, e in run.groups().items()
        }
        worst = got.drop(es.RESIDUAL).sort_values().head(4)
        rows.append(
            {
                "first": q["first"],
                "low": q["low"],
                "book_pct": f(got.sum(), 2),
                "lost_pct": {k: f(v, 2) for k, v in lost.items()},
                "held_pct": {k: f(100 * v, 1) for k, v in held.items()},
                "largest_pct": {k: f(v, 2) for k, v in worst.items()},
            }
        )
    return rows


def deepest_falls() -> list[dict]:
    """Post hoc: the recorded trend book's three deepest falls to 2021, by the event-study tool's own rule."""
    from alpha_research.backtests.reporting.event_study import book as es

    return [
        {
            "peak": str(r["peak"]),
            "trough": str(r["trough"]),
            "depth_pct": f(r["depth %"], 2),
        }
        for r in es.worst_stretches(li.trend_headline(), 3).to_dict("records")
    ]


def when_gates_shut(
    gate: pd.DataFrame, price: pd.DataFrame, decided: str, low: str
) -> dict[str, dict]:
    """For each fund: its gate at the book's decision, and the first later close with the gate under one half. Falls are
    counted from the fund's highest close since the decision.
    """
    g, p = gate.loc[decided:low], price.loc[decided:low]
    fall = p / p.cummax() - 1
    out = {}
    for c in g.columns:
        shut = g.index[g[c] < 0.5]
        out[c] = {
            "gate_at_decision": f(g[c].iloc[0], 2),
            "under_half_on": str(shut[0].date()) if len(shut) else None,
            "fallen_by_then_pct": f(100 * fall[c].loc[shut[0]], 1)
            if len(shut)
            else None,
            "fallen_at_the_low_pct": f(100 * fall[c].iloc[-1], 1),
        }
    return out


def trend_gates_march_2020() -> dict[str, dict]:
    """Post hoc, a re-read of the recorded trend book: its own gate (the runner's function on the run's saved prices) from
    the month-end decision of 28 February 2020 to the mix's low on 18 March. The book traded on 2 March and on 1 April.
    """
    from alpha_research.backtests.reporting.event_study import book as es
    from alpha_research.backtests.runners.allocator_book import trend_gate

    run = es.load_run(li.lake_root().parent / "data" / "backtest_runs" / li.BOOK_RUN)
    spec = yaml.safe_load(BOOK_MANIFEST.read_text())["params"]
    funds = [c for e in spec["sleeves"].values() for c in e]
    price = run.prices.loc[:"2020-03-18", funds]
    gate = trend_gate(price, None, spec["gate"])
    return when_gates_shut(gate, price, "2020-02-28", "2020-03-18")


def how_long_accidents_last(ctx, runs: int = 1000) -> dict:
    """Post hoc, no market data beyond the measured correlations: squeeze days inside one accidental squeeze."""
    ch = ck._chance()
    b = ctx.bars
    usd, baa = (sq.on_sessions(ctx.outcome[c], b.days) for c in ("DTWEXBGS", "BAA10Y"))
    w = sq.mix_weights(b.ex[sq.UNIVERSE], sq.SLEEVES)
    corr, dof = ck.ordinary(ctx, ck.daily_parts(b.ex, w, sq.SLEEVES, usd, baa))
    rng, root = np.random.default_rng(ch.SEED), np.linalg.cholesky(corr)
    n = len(ctx.lab["d1"]) + ch.MOVE_WINDOW + ch.H
    days, worlds = [], 0
    for _ in range(runs):
        hit = ch.d1_days(*ch.forward_parts(ch._world(rng, root, n, dof), 5))
        here = [int(hit[a : z + 1].sum()) for a, z in sq.squeezes(pd.Series(hit))]
        days += here
        worlds += any(d >= 9 for d in here)
    d = np.array(days)
    return {
        "accidental_squeezes": len(d),
        "median_days": f(np.median(d)),
        "share_with_1_or_2_days": f((d <= 2).mean()),
        "share_with_9_or_more_days": f((d >= 9).mean()),
        "share_of_14_year_histories_with_one_of_9_or_more": f(worlds / runs),
        "longest": int(d.max()),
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
        "post_hoc": {
            "what_the_dollar_removes": what_the_dollar_removes(ctx),
            "what_the_books_lost": what_the_books_lost(ctx),
            "ordinary_risk_of_the_sleeves": ordinary_risk(ctx),
            "trend_book_by_sleeve": trend_book_by_sleeve(ctx),
            "trend_gates_march_2020": trend_gates_march_2020(),
            "trend_book_deepest_falls": deepest_falls(),
            "how_long_accidents_last": how_long_accidents_last(ctx),
        },
    }
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / "data" / "panels.json").write_text(json.dumps(out, indent=1) + "\n")
    print(f"wrote {HERE.name}/data/panels.json")


if __name__ == "__main__":
    main()
