"""IDEA-109 EDA: the episode review of the book's three worst stretches with the event-study module (G116).

2026-12-21: written by researcher session rf-team-g160-bond-state (G228), after the looks. The book is plan §1's
fixed daily fly book at 5% volatility, training only (2012-08-31 to 2021-12-31; plan §9 keeps 2022 on unseen).

Net of costs the book has one drawdown stretch, the whole sample (the cost bleed, 6% a year). The stretches that say
something about the signal are the gross book's, so the windows are the gross book's three worst 21-session legs
(not overlapping); the pages draw the net book. Return-only book: the module's macro and liquidity panels. Pages go to
the git-ignored data/event_studies/idea109/; the committed summary is data/events.json.

Usage (repo root, the ibkr-analytics env): python knowledge/studies/2026-12-21_eda_treasury-butterfly/run_events.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pandas as pd

from alpha_research.backtests.reporting import event_study as es

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "data" / "event_studies" / "idea109"
_spec = importlib.util.spec_from_file_location("idea109_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)
LEG = 21


def worst_legs(r: pd.Series, n: int = 3, gap: int = 63) -> list:
    """End sessions of the n worst 21-session sums of r, at least ``gap`` sessions apart."""
    s = r.rolling(LEG).sum().dropna().sort_values()
    picked = []
    pos = {k: i for i, k in enumerate(r.index)}
    for end in s.index:
        if all(abs(pos[end] - pos[p]) >= gap for p in picked):
            picked.append(end)
        if len(picked) == n:
            break
    return picked


def main() -> None:
    ctx = checks.build_context()
    d = checks.train(ctx.d)
    net, gross = d["book_net1"].dropna(), d["book_gross"].dropna()
    book = es.Book(
        name="IDEA-109 Treasury futures 2s5s10s fly book (5% vol, net of 1x costs)",
        net=net,
        costs="a full tick (twice the half tick the plan named) plus USD 1.50 per contract, each leg, on every change and on rolls",
        about="fade the level- and slope-neutral ZT/ZF/ZN fly's 252-session z, rebalanced daily (EDA series, not a backtest run)",
        run="idea109",
    )
    stretches = {
        "net": es.worst_stretches(net, 1).astype(str).to_dict("records"),
        "gross": es.worst_stretches(gross, 3).astype(str).to_dict("records"),
    }
    rows = []
    for end in worst_legs(gross):
        i = d.index.get_loc(end)
        start = d.index[i - LEG + 1]
        a, b = start - pd.Timedelta(days=21), min(
            end + pd.Timedelta(days=21), d.index[-1]
        )
        done = es.write(
            es.build(
                book, str(a.date()), str(b.date()), sections=["macro", "liquidity"]
            ),
            OUT,
        )
        x = d.loc[start:end]
        rows.append(
            {
                "leg": [str(start.date()), str(end.date())],
                "window": [str(a.date()), str(b.date())],
                "gross_pct": round(float(100 * x["book_gross"].sum()), 2),
                "net_pct": round(float(100 * x["book_net1"].sum()), 2),
                "cost_pct": round(float(100 * x["cost1"].sum()), 2),
                "fly_move_pct": round(float(100 * x["r_tilde"].sum()), 2),
                "z_start": round(float(d["z"].asof(start)), 2),
                "z_end": round(float(d["z"].asof(end)), 2),
                "mean_q": round(float(x["q"].mean()), 2),
                "states": {
                    s: round(float(ctx.reg[s].reindex(x.index).mean()), 2)
                    for s in checks.PROXIES
                },
                "page": str(done["page"].relative_to(ROOT)),
            }
        )
    out = {"book": book.name, "stretches": stretches, "legs": rows}
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / "data" / "events.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
