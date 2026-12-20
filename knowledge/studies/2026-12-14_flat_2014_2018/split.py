# 2026-12-14: created by researcher base-book-components. Plan: plan.md (committed first).
"""The base book's return to 2021-12-31, split by asset class, by ETF and by layer. Uses the G134 bench's locked loader.

    DATA_LAKE_ROOT=<main checkout>/data_lake PYTHONPATH=. python <this folder>/split.py --runs-dir <data/backtest_runs>

Writes ``results/daily.csv.gz`` (net and zero-cost returns of each step, contributions by ETF), ``results/months.csv.gz``
(month-end weights and scores) and ``results/run.json``; a line per book in ``sandbox_log.jsonl``. No trial, no ledger row.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
STEPS = ("60/40", "equal", "rp1", "core", "shrunk", "timed", "trend")
SAID = {
    "60/40": "SPY 60%, IEF 40%, monthly",
    "equal": "same money in every ETF that trades, monthly, fully invested",
    "class20": "20% in each class, same money inside it, monthly (beside equal)",
    "rp1": "core weights scaled to sum 1",
    "core": "G120 none: five sleeves at equal risk, towards 10% volatility, gross to 1.5, cap 25%",
    "shrunk": "core times the trend book's average gross over the core's (constant, hindsight)",
    "timed": "core times trend score, no drawdown tiers (G120 T)",
    "trend": "recorded book d8cba4eb: trend score and drawdown tiers",
}


def load_bench():
    path = HERE.parent / "2026-12-13_train_bench/bench.py"
    spec = importlib.util.spec_from_file_location("g134_bench", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def allocation(ctx):
    """The allocator's own record for both books (scale, risk shares) and the score on the rebalance dates."""
    from alpha_research.backtests.runners.allocator_book import trend_gate
    from alpha_research.backtests.strategies.manifest import load_manifest
    from alpha_research.portfolio import allocator as al

    p = load_manifest(
        "alpha_research/research/pool/rp_trend_book_v1/manifest.yaml"
    ).params
    trad = ctx.universe[ctx.risky]
    order = [c for c in ctx.universe.columns if c not in ctx.cash]
    trad = ctx.universe[order]
    sleeves = {
        n: al.inverse_vol_sleeve(trad, t, int(p["vol_window"]))
        for n, t in p["sleeves"].items()
    }
    gate = trend_gate(
        trad[sorted({t for ts in p["sleeves"].values() for t in ts})], None, p["gate"]
    )
    lim = replace(
        al.AllocatorLimits.from_factory_config(vol_target=None), drawdown_tiers=()
    )
    res = {
        b: al.allocate(
            sleeves,
            ctx.universe,
            ctx.rebal,
            lim,
            cov_window=int(p["cov_window"]),
            max_weight=float(p["max_weight"]),
            conditioner=gate if b == "trend" else None,
            cash_instruments=ctx.cash,
            rules=ctx.rules,
            start=ctx.base[b].index[0],
            short_history="skip_rebalance",
        )
        for b in ("trend", "core")
    }
    return p["sleeves"], gate, res


def run(ctx, targets: pd.DataFrame, cash_leg: bool = True):
    """Net and zero-cost returns, held weights and contributions over cash of one set of risky targets."""
    from alpha_research.review.engine import run_weights_backtest

    w = ctx.add_cash(targets.copy(), ctx.universe, ctx.cash) if cash_leg else targets
    w = w.reindex(ctx.universe.index).reindex(columns=ctx.universe.columns)
    issued = w.notna().any(axis=1)
    w.loc[issued] = w.loc[issued].fillna(0.0)
    net = run_weights_backtest(w, ctx.universe, **ctx.engine_kw(1.0))
    free = run_weights_backtest(w, ctx.universe, **ctx.engine_kw(0.0))
    return net, free


def over_cash(ctx, var, res) -> pd.DataFrame:
    """Weight times (return minus cash) by holding; ``cash_etf`` and ``borrow`` are lines of their own."""
    w = res.weights
    part = var.contributions(w, ctx.universe, ctx.open)
    rf = ctx.rf.reindex(w.index)
    part = part - w.mul(rf, axis=0)
    out = part[ctx.risky].copy()
    out["cash_etf"] = part[ctx.cash].sum(axis=1)
    out["borrow"] = np.minimum(1 - w.sum(axis=1), 0) * ctx.spread / 252
    return out


def spells_of(
    score: pd.DataFrame, live: pd.DataFrame
) -> list[tuple[str, bool, int, int]]:
    """(ETF, in or out, first month-end, month-end after the last) of each run of one state."""
    out = []
    for c in score:
        rows = np.flatnonzero(live[c].to_numpy())
        if not len(rows):
            continue
        s = score[c].to_numpy()[rows[0] :] > 0
        edge = np.r_[0, np.flatnonzero(np.diff(s.astype(int))) + 1, len(s)]
        for a, b in zip(edge[:-1], edge[1:]):
            out.append((c, bool(s[a]), int(rows[0] + a), int(rows[0] + b)))
    return out


def main(runs_dir: Path) -> None:
    from knowledge.shared.eda.data import load_fred

    b = load_bench()
    var, ctx = b.module(b.G120, "variants"), b.load()
    sleeves, gate, alloc = allocation(ctx)
    gaps = []
    for k in ("trend", "core"):
        mine = alloc[k].weights[ctx.risky].dropna(how="all")
        gaps.append(float((mine - ctx.base[k]).abs().max().max()))
    core, timed = ctx.base["core"], ctx.base["trend"]
    book = b.run_row(ctx, "trend", None)

    live = ctx.universe[ctx.risky].notna()
    month = ctx.rebal[ctx.rebal >= core.index[0]]
    equal = live.loc[month].astype(float)
    equal = equal.div(equal.sum(axis=1), axis=0)
    class20 = pd.DataFrame(0.0, index=month, columns=ctx.risky)
    for names in sleeves.values():
        part = live.loc[month, names].astype(float)
        class20[names] = part.div(part.sum(axis=1), axis=0) * 0.2
    mix = pd.DataFrame(0.0, index=month, columns=ctx.risky)
    mix["SPY"], mix["IEF"] = 0.6, 0.4

    tier = b.daily_pass(ctx, timed, ctx.tiers, None)[0]
    tier_risky = tier[ctx.risky].dropna(how="all")
    size = book.weights[ctx.risky].sum(axis=1).mean()
    core_run = run(ctx, core)
    const = float(size / core_run[0].weights[ctx.risky].sum(axis=1).mean())
    plans = {
        "60/40": mix,
        "equal": equal,
        "class20": class20,
        "rp1": core.div(core.sum(axis=1), axis=0),
        "core": core,
        "shrunk": core * const,
        "timed": timed,
        "trend": tier_risky,
    }
    net, free, held, part = {}, {}, {}, {}
    for k, w in plans.items():
        one, zero = run(ctx, w)
        net[k], free[k], held[k] = one.daily_returns, zero.daily_returns, one.weights
        part[k] = over_cash(ctx, var, one)
    rf = ctx.rf.reindex(net["trend"].index)
    frame = pd.DataFrame(net)
    spy = pd.read_csv(
        b.OUT / "daily.csv.gz", index_col="date", parse_dates=True
    ).reindex(frame.index)
    check = {
        "trend_vs_G134": float((frame["trend"] - spy["trend"]).abs().max()),
        "core_vs_G134": float((frame["core"] - spy["core"]).abs().max()),
        "60/40_vs_G134": float((frame["60/40"] - spy["60/40"]).abs().max()),
        "parts_add_up": max(
            float((part[k].sum(axis=1) - (free[k] - rf)).abs().max()) for k in plans
        ),
        "allocation_vs_G134": max(gaps),
    }
    print(json.dumps(check, indent=1))
    if max(check.values()) > 1e-7 or frame.isna().any().any():
        raise SystemExit("a check failed")
    frame["SPY"], frame["cash"] = spy["SPY"], rf
    days, more = frame.index, {}
    for k in plans:
        more[f"free|{k}"] = free[k]
    for k in ("trend", "timed", "shrunk", "core", "equal", "rp1", "60/40"):
        for c in part[k]:
            if part[k][c].abs().sum() > 0:
                more[f"part|{k}|{c}"] = part[k][c]
    for k in ("trend", "core"):
        more[f"gross|{k}"] = held[k][ctx.risky].sum(axis=1)
    fred = load_fred(
        ["DTWEXBGS", "DGS10", "DFF", "T10YIE"], on=days, clock=str(b.CLOCK.date())
    )
    for c in fred:
        more[f"fred|{c}"] = fred[c]
    own = ctx.universe[ctx.risky].ffill().pct_change(fill_method=None)
    for c in ctx.risky:  # the ETF's own total return, blank before it trades
        more[f"etf|{c}"] = own[c].where(live[c]).reindex(days)
    frame = pd.concat([frame, pd.DataFrame(more)], axis=1)
    b.locked(frame)
    frame.index.name = "date"
    var.write_gz(frame, OUT / "daily.csv.gz")

    # month-ends: score, core weight, spells of the score
    score = gate.reindex(index=core.index, columns=ctx.risky)
    on_book = core > 0
    m = pd.concat(
        {
            "score": score.where(on_book),
            "core": core,
            "timed": timed,
            "held": tier_risky.reindex(core.index),
        },
        axis=1,
    )
    m.columns = ["|".join(x) for x in m.columns]
    for k, r in alloc.items():
        share = r.risk_contributions if k == "core" else r.risk_contributions_post
        for s in sleeves:
            m[f"risk|{k}|{s}"] = share[s]
    m["scale"] = alloc["core"].scale
    m["cut_by_cap"] = alloc["core"].scale - core.sum(axis=1)
    m["ex_ante_vol_core"] = alloc["core"].ex_ante_vol
    m.index.name = "date"
    var.write_gz(m, OUT / "months.csv.gz")

    active = part["timed"][ctx.risky] - part["shrunk"][ctx.risky]
    days, spells = active.index, []
    ends = list(core.index) + [days[-1]]
    for c, state, i, j in spells_of(score.where(on_book, 0.0), on_book):
        a, z = days.searchsorted(ends[i], "right"), days.searchsorted(ends[j], "right")
        spells.append(
            {
                "etf": c,
                "in": state,
                "from": str(ends[i].date()),
                "to": str(ends[j].date()),
                "months": j - i,
                "open": j == len(core),
                "timing": float(active[c].iloc[a:z].sum() * 100),
                "etf_over_cash": float(
                    (
                        (1 + frame[f"etf|{c}"].iloc[a:z]).prod()
                        - (1 + rf.iloc[a:z]).prod()
                    )
                    * 100
                ),
            }
        )
    info = {
        "made_on": f"{datetime.now():%Y-%m-%d}",
        "clock": str(b.CLOCK.date()),
        "window": [str(frame.index[0].date()), str(frame.index[-1].date())],
        "sessions": len(frame),
        "execution": ctx.mode,
        "checks": check,
        "sleeves": {k: list(v) for k, v in sleeves.items()},
        "first_day": {
            c: str(ctx.universe[c].first_valid_index().date()) for c in ctx.risky
        },
        "first_month_in_core": {
            c: str(core.index[core[c] > 0][0].date()) for c in ctx.risky
        },
        "shrink": const,
        "tiers": [list(t) for t in ctx.tiers],
        "tier_events": tier_events(b, ctx, timed),
        "skipped": alloc["core"].short_history["skipped_rebalances"],
        "spells": spells,
    }
    (OUT / "run.json").write_text(json.dumps(info, indent=1) + "\n")
    b.LOG = HERE / "sandbox_log.jsonl"
    for k in plans:
        ex = (frame[k] - rf).mean() * 252
        b.record(
            {
                "run": k,
                "changed": SAID[k],
                "read": f"{info['window'][0]} to {info['window'][1]}",
                "number": f"mean over cash {ex:+.4%} a year, net",
                "reference": True,
            }
        )


def tier_events(b, ctx, base) -> list[dict]:
    """Every change of the drawdown multiplier."""
    rets = ctx.universe.ffill().pct_change(fill_method=None).fillna(0.0)
    state, held, own, nav, out = (
        ctx.tier_state(ctx.tiers, ctx.rules),
        None,
        None,
        1.0,
        [],
    )
    for d in ctx.universe.index[ctx.universe.index >= base.index[0]]:
        event = None
        if held is not None:
            nav *= 1 + float((held * rets.loc[d, held.index]).sum())
            event = state.step(nav)
            if event:
                out.append({"date": str(d.date()), "event": event, "mult": state.mult})
        if d in base.index:
            own = base.loc[d]
        if d in base.index or event:
            held = ctx.with_cash(own * state.mult, d, ctx.universe, ctx.cash)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs-dir", type=Path, required=True)
    main(ap.parse_args().runs_dir)
