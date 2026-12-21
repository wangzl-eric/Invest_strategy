# 2026-12-21: G204 check of PR 366 (researcher session rf-team-g160-bond-state). My own arithmetic, not the page's functions.
"""Section 4: the tiers on and off for both recorded runs and the 20 variants, from each run's own saved prices.

A control shows the switch is live (a tier at -0.1% must change the weights), and the config item is deleted on a copy.
    PYTHONPATH=. python docs/plans/2026-12-21_g204_check/tiers.py
"""
import copy
import json
import logging
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

import alpha_research.backtests.runners.allocator_book as book
from alpha_research.factory.config import load_factory_config
from alpha_research.portfolio.allocator import AllocatorLimits

RUNS = next(
    p / "data/backtest_runs"
    for p in Path(__file__).resolve().parents
    if (p / "data/backtest_runs/d8cba4eb").is_dir()
)


def fr(p):
    d = pd.read_parquet(p)
    d = d.set_index("date") if "date" in d else d
    d.index = pd.to_datetime(d.index)
    return d


def job(a):
    logging.disable(logging.CRITICAL)
    run, ch = a
    man = yaml.safe_load((RUNS / run / "manifest_snapshot.yaml").read_text())
    px = fr(RUNS / run / "stages/01_data/prices.parquet")[man["universe"]]
    p = {**man["params"], **ch}
    w = {
        k: book.build_weights(px, None, {**p, "apply_drawdown_tiers": v})
        for k, v in (("on", True), ("off", False))
    }
    out = {
        "run": run,
        "change": ch,
        "recorded_flag": man["params"].get("apply_drawdown_tiers"),
        "gap_on_off": float(
            np.nanmax(np.abs((w["on"].fillna(0) - w["off"].fillna(0)).to_numpy()))
        ),
        "rebalances": int(w["on"].notna().any(axis=1).sum()),
    }
    if not ch:
        sv = fr(RUNS / run / "stages/03_scores/target_weights.parquet").dropna(
            how="all"
        )[w["on"].columns]
        a_ = w["on"].dropna(how="all")
        out["dates_equal_saved"] = bool(a_.index.equals(sv.index))
        out["gap_to_saved"] = float(
            np.abs(a_.fillna(0) - sv.fillna(0)).to_numpy().max()
        )
    return out


def control(run):
    logging.disable(logging.CRITICAL)

    man = yaml.safe_load((RUNS / run / "manifest_snapshot.yaml").read_text())
    px = fr(RUNS / run / "stages/01_data/prices.parquet")[man["universe"]]
    raw = copy.deepcopy(load_factory_config().raw)
    raw["risk_limits"]["drawdown_tiers"] = [
        {"portfolio_drawdown": -0.001, "action": "halve_gross"}
    ]
    orig = AllocatorLimits.from_factory_config
    AllocatorLimits.from_factory_config = classmethod(
        lambda cls, r=None, **kw: orig.__func__(cls, raw, **kw)
    )
    try:
        on = book.build_weights(
            px, None, {**man["params"], "apply_drawdown_tiers": True}
        )
        off = book.build_weights(
            px, None, {**man["params"], "apply_drawdown_tiers": False}
        )
    finally:
        AllocatorLimits.from_factory_config = orig
    return {
        "run": run,
        "control_tier_-0.1pct_gap": float(
            np.nanmax(np.abs((on.fillna(0) - off.fillna(0)).to_numpy()))
        ),
    }


if __name__ == "__main__":
    sens = json.loads((RUNS / "d8cba4eb/sensitivity.json").read_text())["params"]
    jobs = [("d8cba4eb", {}), ("cc1feaca", {})] + [
        ("d8cba4eb", {v["param"]: v["value"]}) for v in sens
    ]
    with Pool(4) as p:
        got = p.map(job, jobs)
        ctl = p.map(control, ["d8cba4eb", "cc1feaca"])
    for g in got:
        print(g)
    print(ctl)
    raw = copy.deepcopy(load_factory_config().raw)
    a = AllocatorLimits.from_factory_config(raw)
    del raw["risk_limits"]["drawdown_tiers"]
    b = AllocatorLimits.from_factory_config(raw)
    print(
        "config",
        a.drawdown_tiers,
        "| after delete",
        b.drawdown_tiers,
        b.sources.get("drawdown_tiers"),
    )
    print("variants", len(sens), "all equal", all(g["gap_on_off"] == 0 for g in got))
