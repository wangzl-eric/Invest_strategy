"""IDEA-108 EDA: the episode review of the sleeve's three worst stretches with the event-study module (G116).

2026-12-21: written by researcher session rf-team-g160-bond-state (G227). The sleeve is the plan's §4 book: the
short CM30 at w* = 0.10 of the book, net of 1x costs, daily, to the exploratory cutoff 2025-09-30. The book is a
return series only (no saved backtest run), so the module draws its return-only panel sets (macro, liquidity).
Pages go to the git-ignored data/event_studies/idea108/ (Cboe's terms: derived daily values stay out of git); the
committed summary is data/events.json.

Usage (repo root, the ibkr-analytics env): python knowledge/studies/2026-12-21_eda_vix-term-premium/run_events.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pandas as pd

from alpha_research.backtests.reporting import event_study as es

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "data" / "event_studies" / "idea108"
_spec = importlib.util.spec_from_file_location("idea108_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)


def main() -> None:
    ctx = checks.build_context()
    d = ctx.d
    w = checks.vxdata.W_STAR
    net = (w * d["short_net1"]).dropna()
    net = net[net.index >= d["beta2"].first_valid_index()]
    worst = es.worst_stretches(net, 3)
    book = es.Book(
        name="IDEA-108 short 30-day VIX futures sleeve (10% of the book)",
        net=net,
        costs="VX 0.03 index points per contract traded",
        about="short constant-30-day VIX futures, 10% of the book, rebalanced daily (EDA series, not a backtest run)",
        run="idea108",
    )
    rows = []
    for _, r in worst.iterrows():
        peak, trough = pd.Timestamp(r["peak"]), pd.Timestamp(r["trough"])
        start = peak - pd.Timedelta(days=7)
        end = min(trough + pd.Timedelta(days=14), net.index[-1])
        if (
            trough - peak
        ).days > 120:  # a long slide: zoom into its steepest 30-day leg
            lvl = (1 + net.loc[peak:trough]).cumprod()
            drop = lvl / lvl.shift(21) - 1
            leg_end = drop.idxmin()
            start, end = leg_end - pd.Timedelta(days=37), leg_end + pd.Timedelta(
                days=14
            )
        study = es.build(
            book, str(start.date()), str(end.date()), sections=["macro", "liquidity"]
        )
        done = es.write(study, OUT)
        sl = net.loc[start:end]
        rows.append(
            {
                "peak": str(peak.date()),
                "trough": str(trough.date()),
                "regained": str(r["regained"]),
                "depth_pct_of_book": round(float(r["depth %"]), 2),
                "days_to_trough": int(r["days to trough"]),
                "window": [str(start.date()), str(end.date())],
                "window_loss_pct_of_book": round(float(100 * ((1 + sl).prod() - 1)), 2),
                "worst_session": str(sl.idxmin().date()),
                "worst_session_pct_of_book": round(float(100 * sl.min()), 2),
                "vix_at_peak": round(float(d["vix"].asof(peak)), 1),
                "vix_max_in_window": round(float(d.loc[start:end, "vix"].max()), 1),
                "basis_at_peak": round(float(d["basis"].asof(peak)), 3),
                "low_vol_21_before_peak": bool(
                    ctx.reg["low_vol"].loc[:peak].tail(21).max() == 1
                ),
                "page": str(done["page"].relative_to(ROOT)),
            }
        )
    # stretch 1 runs from 2018-01 to 2020-03 (the sleeve never got back before 2020): its first leg, 5 Feb 2018,
    # is the plan's E1, drawn as well
    start, end = pd.Timestamp("2018-01-25"), pd.Timestamp("2018-02-23")
    done = es.write(
        es.build(
            book,
            str(start.date()),
            str(end.date()),
            sections=["macro", "liquidity"],
            marks=[es.Mark.parse("2018-02-05:5 Feb 2018")],
        ),
        OUT,
    )
    sl = net.loc[start:end]
    extra = {
        "of": "stretch 1, first leg (E1)",
        "window": [str(start.date()), str(end.date())],
        "window_loss_pct_of_book": round(float(100 * ((1 + sl).prod() - 1)), 2),
        "worst_session": str(sl.idxmin().date()),
        "worst_session_pct_of_book": round(float(100 * sl.min()), 2),
        "vix_max_in_window": round(float(d.loc[start:end, "vix"].max()), 1),
        "page": str(done["page"].relative_to(ROOT)),
    }
    out = {"book": book.name, "weight": w, "stretches": rows, "extra": [extra]}
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / "data" / "events.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
