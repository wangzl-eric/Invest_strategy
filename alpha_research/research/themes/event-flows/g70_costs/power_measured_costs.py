# 2026-12-07: created by Claude (researcher event-flows, plan G70) — IDEA-074's cost-aware pass
# probability when the screen charges each ETF its own measured one-way cost, not the flat 5 bp.
"""IDEA-074 (``auction_cycle_ts_idea074``) through the screen battery at measured per-ETF costs.

The same simulation as the spec's ``power_check.py`` (SIMULATED returns from the UP-8 market
model; the real calendar, controls, ``evaluate()``, ``screen_checks()`` and the family's
ledger p-values; the same seeds), with three cost settings:

* ``5bp`` — the screen's flat cost: reproduces the G65 numbers (a check of the run);
* ``measured`` — each ETF's one-way cost from ``costs_g70.py`` (half the model spread plus
  IBKR tiered fees on a USD 25,000 order), averaged over 2007-2025;
* ``measured_x2`` — twice that: a stress for crisis widening and the opening auction.

Nothing here changes the screen: ``evaluate()`` takes the per-ETF costs as an argument; its
default stays the flat 5 bp.

The run reuses the spec's ``power_check.py`` (its model, calendar, calibration and helpers,
from PR #234) and runs its own copy of ``one_run`` over named cost settings, so the spec's file
and its recorded ``power_check.json`` stay as they are. It needs #234 merged to run again; its
outputs are committed.

    python alpha_research/research/themes/event-flows/g70_costs/power_measured_costs.py --sims 200

writes ``power_measured_costs.json`` beside this file.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
PC_PATH = (
    ROOT / "alpha_research/research/signals/auction_cycle_ts_idea074/power_check.py"
)


def _power_check():
    spec = importlib.util.spec_from_file_location("idea074_power_check", PC_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["idea074_power_check"] = mod  # picklable for the worker processes
    spec.loader.exec_module(mod)
    return mod


_PC = None


def _pc():
    global _PC
    if _PC is None:
        _PC = _power_check()
    return _PC


def one_run(args) -> Dict[str, Any]:
    """``power_check.one_run`` over named cost settings (tag -> one number or ticker -> bp)."""
    from alpha_research.backtests.stats.multiple_testing import fdr_correction
    from alpha_research.factory.config import load_factory_config
    from alpha_research.signals.evaluate import evaluate
    from alpha_research.signals.screen import screen_checks

    pc = _pc()
    seed, target, k, scores, listed, family_p, manifest, costs = args
    cfg = load_factory_config()
    rules = cfg.screen_rules(manifest.gate_rules)
    sim_manifest = manifest.model_copy(
        update={
            "signal_id": "sim_" + manifest.signal_id,
            "target_universe": ["SIM_" + t for t in manifest.target_universe],
        }
    )
    sim_scores = scores.set_axis(["SIM_" + t for t in scores.columns], axis=1)
    ret, sigma = pc._base(seed, scores.index, list(scores.columns))
    ret = ret + pc._push(scores, sigma, k)
    bundle = pc._bundle(ret, scores, listed)
    row: Dict[str, Any] = {"seed": seed, "target_ic": target, "k": k}
    for tag, cost in costs.items():
        if not isinstance(cost, (int, float)):
            cost = {"SIM_" + t: float(v) for t, v in cost.items()}
        res = evaluate(sim_manifest, bundle, sim_scores, cost_bps=cost, rules=rules)
        prim = res["primary"]
        p = prim.get("p_one_sided")
        values = np.concatenate([family_p, [1.0 if p is None or np.isnan(p) else p]])
        pad = max(0, manifest.n_trials - len(values))
        values = np.concatenate([values, np.ones(pad)])
        _, adj = fdr_correction(values)
        fdr = {"available": True, "bh_adjusted_p": float(adj[len(family_p)])}
        checks = screen_checks(sim_manifest, res, fdr, cfg)
        row[tag] = {
            "ic": prim.get("mean"),
            "t": prim.get("tstat"),
            "net_sharpe": res["portfolios"]["signal"]["net"].get("sharpe"),
            "gross_sharpe": res["portfolios"]["signal"]["gross"].get("sharpe"),
            "pass": {name: bool(c["passed"]) for name, c in checks.items()},
        }
        row[tag]["PASS"] = all(row[tag]["pass"].values())
    return row


def _median(xs) -> float:
    return round(float(np.nanmedian([np.nan if x is None else x for x in xs])), 2)


def summarise(rows, targets, tags) -> Dict[str, Any]:
    """The summary of ``power_check.summarise``, for any cost tags."""
    out: Dict[str, Any] = {}
    for target in targets:
        sub = [r for r in rows if r["target_ic"] == target]
        cell: Dict[str, Any] = {"n": len(sub)}
        for tag in tags:
            got = [r[tag] for r in sub]
            gates = got[0]["pass"].keys() if got else []
            cell[tag] = {
                "pass_rate": round(float(np.mean([g["PASS"] for g in got])), 3),
                "gate_rates": {
                    name: round(float(np.mean([g["pass"][name] for g in got])), 3)
                    for name in gates
                },
                "ic_reached_mean": round(float(np.nanmean([g["ic"] for g in got])), 4),
                "t_median": _median([g["t"] for g in got]),
                "net_sharpe_median": _median([g["net_sharpe"] for g in got]),
                "gross_sharpe_median": _median([g["gross_sharpe"] for g in got]),
            }
        out[f"ic_{target:g}"] = cell
    return out


def measured_costs(tickers) -> dict:
    costs = json.loads((HERE / "costs_g70.json").read_text())["idea074_etfs"]
    return {t: float(costs[t]["cost_bp_mean_2007_2025"]) for t in tickers}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sims", type=int, default=200)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument(
        "--floor",
        type=float,
        default=None,
        help="instead: one run at max(measured, FLOOR) per ETF, at IC 0, 0.03 and 0.05, "
        "written to power_floor_<FLOOR>bp.json",
    )
    a = ap.parse_args(argv)

    pc = _pc()
    from alpha_research.signals.ledger import SignalLedger

    manifest = pc._manifest()
    scores = pc.real_scores(manifest)
    listed = pc._listed(scores.index, list(scores.columns))
    fam = SignalLedger().family_pvalues(manifest.family)
    family_p = fam.drop(manifest.spec_hash(), errors="ignore").fillna(1.0).to_numpy()
    slope = pc.calibrate(scores, listed)
    per_etf = measured_costs(scores.columns)
    costs = {
        "5bp": 5.0,
        "measured": per_etf,
        "measured_x2": {t: 2 * v for t, v in per_etf.items()},
    }
    targets = pc.TARGETS
    out_path = HERE / "power_measured_costs.json"
    if a.floor is not None:
        costs = {
            f"floor_{a.floor:g}bp": {t: max(v, a.floor) for t, v in per_etf.items()}
        }
        targets = (0.0, 0.03, 0.05)
        out_path = HERE / f"power_floor_{a.floor:g}bp.json"
    jobs = [
        (seed, t, (t / slope if t else 0.0), scores, listed, family_p, manifest, costs)
        for t in targets
        for seed in range(a.sims)
    ]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(one_run, jobs, chunksize=4))
    summary = summarise(rows, targets, list(costs))
    turnover = pc.calendar_stats(manifest, scores)["book_turnover_per_year"]
    out = {
        "what": "SIMULATED returns; real spec, calendar, controls, screen battery and family "
        "p-values; per-ETF measured one-way costs (G70)",
        "spec": "auction_cycle_ts_idea074/signal.yaml",
        "spec_hash": manifest.spec_hash(),
        "sims_per_ic": a.sims,
        "seeds": f"0..{a.sims - 1}, as power_check.py",
        "gate_ic_per_unit_k": slope,
        "costs_one_way_bp": costs,
        "book_turnover_per_year": turnover,
        "summary": summary,
    }
    out_path.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
