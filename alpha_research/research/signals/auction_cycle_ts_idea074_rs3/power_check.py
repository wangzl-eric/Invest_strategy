# 2026-12-08: created by Claude (researcher event-flows, plan G81) — cost-aware power of IDEA-074's
# spec under screen rule set 3, through the real screen battery, on SIMULATED returns.
"""Cost-aware power of ``auction_cycle_ts_idea074_rs3`` (IDEA-074 under rule set 3, G81). SIMULATED DATA ONLY.

The G65 method (the set-2 spec's ``power_check.py``: its market model, calendar, controls,
calibration and seeds, imported from that file and not changed), with the spec's score run
through ``evaluate()`` and ``screen_checks()`` under three settings on the same paths:

* ``set3`` — what this spec is judged by: rule set 3, the no-trade band of 25% of an equal
  slot and each ETF's measured one-way cost from the latest dated table, read by the screen's
  own ``measured_cost``; the 2x line (not gated) is recorded beside it;
* ``set2_5bp`` — the set-2 spec as it stands (flat 5 bp, no band): reproduces G65's numbers,
  a check that the paths are the same;
* ``set2_2bp`` — set 2 at a flat 2 bp, no band: separates what the lower cost does from what
  the band does (G70's ``power_floor_2bp.json`` ran the same setting at IC 0, 0.03, 0.05).

The simulated tickers are named ``SIM_<ETF>``; the screen's ``measured_cost`` is called with
the real ticker names and its costs are renamed back, so each simulated ETF pays exactly what
the real one would (``_sim_measured_cost``). Nothing else in the screen is touched.

Run from the repo root: ``PYTHONPATH=. python alpha_research/research/signals/auction_cycle_ts_idea074_rs3/power_check.py``
(``--sims`` paths per IC, ``--workers`` processes). Writes ``power_check.json`` beside the spec.
Nothing goes to the signal ledger, the trial ledger or a research index.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

HERE = Path(__file__).resolve().parent
SPEC = HERE / "signal.yaml"
OUT = HERE / "power_check.json"
SET2_PC = HERE.parent / "auction_cycle_ts_idea074" / "power_check.py"
TARGETS = (0.0, 0.02, 0.03, 0.04, 0.05)
#: tag -> (rule set, flat cost or None for the rule set's own cost model)
SETTINGS = {"set3": (3, None), "set2_5bp": (2, 5.0), "set2_2bp": (2, 2.0)}
PREFIX = "SIM_"

_PC = None


def _pc():
    """The set-2 spec's power_check module (model, calendar, calibration, helpers)."""
    global _PC
    if _PC is None:
        spec = importlib.util.spec_from_file_location("idea074_power_check", SET2_PC)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["idea074_power_check"] = mod  # picklable for the worker processes
        spec.loader.exec_module(mod)
        _PC = mod
    return _PC


def _manifest():
    from alpha_research.signals.spec import load_signal_manifest

    return load_signal_manifest(SPEC)


def _sim_measured_cost(universe, rules, asset_class, flat):
    """The screen's ``measured_cost`` read with the real tickers, renamed to ``SIM_``."""
    from alpha_research.signals import evaluate as ev

    real = [u[len(PREFIX) :] if u.startswith(PREFIX) else u for u in universe]
    costs, info = ev._orig_measured_cost(real, rules, asset_class, flat)
    if isinstance(costs, dict):
        costs = {PREFIX + k: v for k, v in costs.items()}
    return costs, info


def _install_cost_patch() -> None:
    from alpha_research.signals import evaluate as ev

    if not hasattr(ev, "_orig_measured_cost"):
        ev._orig_measured_cost = ev.measured_cost
        ev.measured_cost = _sim_measured_cost


def one_run(args) -> Dict[str, Any]:
    from alpha_research.backtests.stats.multiple_testing import fdr_correction
    from alpha_research.factory.config import load_factory_config
    from alpha_research.signals.evaluate import evaluate
    from alpha_research.signals.screen import screen_checks

    _install_cost_patch()
    pc = _pc()
    seed, target, k, scores, listed, family_p, manifest = args
    cfg = load_factory_config()
    sim_scores = scores.set_axis([PREFIX + t for t in scores.columns], axis=1)
    ret, sigma = pc._base(seed, scores.index, list(scores.columns))
    ret = ret + pc._push(scores, sigma, k)
    bundle = pc._bundle(ret, scores, listed)
    row: Dict[str, Any] = {"seed": seed, "target_ic": target, "k": k}
    for tag, (rule_set, flat) in SETTINGS.items():
        sim_manifest = manifest.model_copy(
            update={
                "signal_id": "sim_" + manifest.signal_id,
                "target_universe": [PREFIX + t for t in manifest.target_universe],
                "gate_rules": rule_set,
            }
        )
        rules = cfg.screen_rules(rule_set)
        res = evaluate(
            sim_manifest,
            bundle,
            sim_scores,
            cost_bps=5.0 if flat is None else flat,
            rules=rules,
        )
        prim = res["primary"]
        p = prim.get("p_one_sided")
        values = np.concatenate([family_p, [1.0 if p is None or np.isnan(p) else p]])
        pad = max(0, manifest.n_trials - len(values))
        values = np.concatenate([values, np.ones(pad)])
        _, adj = fdr_correction(values)
        fdr = {"available": True, "bh_adjusted_p": float(adj[len(family_p)])}
        checks = screen_checks(sim_manifest, res, fdr, cfg)
        cell = {
            "ic": prim.get("mean"),
            "t": prim.get("tstat"),
            "joint_alpha_t": (res.get("spanning_vs_baselines") or {}).get(
                "alpha_tstat"
            ),
            "net_sharpe": res["portfolios"]["signal"]["net"].get("sharpe"),
            "gross_sharpe": res["portfolios"]["signal"]["gross"].get("sharpe"),
            "pass": {name: bool(c["passed"]) for name, c in checks.items()},
        }
        cell["PASS"] = all(cell["pass"].values())
        stress = res.get("cost_stress")
        if stress:
            cell["x2_net_sharpe"] = stress["signal_net"].get("sharpe")
            cell["x2_joint_alpha_t"] = stress["spanning_vs_baselines"].get(
                "alpha_tstat"
            )
        if seed == 0 and target == 0.0:
            cell["turnover"] = res.get("turnover")
            cell["cost_bps_one_way"] = res.get("cost_bps_one_way")
            cell["cost_model"] = res.get("cost_model")
        row[tag] = cell
    return row


def _median(xs) -> float:
    v = [np.nan if x is None else x for x in xs]
    return round(float(np.nanmedian(v)), 2) if v else float("nan")


def summarise(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for target in TARGETS:
        sub = [r for r in rows if r["target_ic"] == target]
        cell: Dict[str, Any] = {"n": len(sub)}
        for tag in SETTINGS:
            got = [r[tag] for r in sub]
            gates = got[0]["pass"].keys() if got else []
            c = {
                "pass_rate": round(float(np.mean([g["PASS"] for g in got])), 3),
                "gate_rates": {
                    n: round(float(np.mean([g["pass"][n] for g in got])), 3)
                    for n in gates
                },
                "ic_reached_mean": round(float(np.nanmean([g["ic"] for g in got])), 4),
                "t_median": _median([g["t"] for g in got]),
                "joint_alpha_t_median": _median([g["joint_alpha_t"] for g in got]),
                "net_sharpe_median": _median([g["net_sharpe"] for g in got]),
                "gross_sharpe_median": _median([g["gross_sharpe"] for g in got]),
            }
            if "x2_net_sharpe" in got[0]:
                c["x2_net_sharpe_median"] = _median([g["x2_net_sharpe"] for g in got])
                c["x2_joint_alpha_t_median"] = _median(
                    [g["x2_joint_alpha_t"] for g in got]
                )
                c["x2_joint_alpha_t_above_1645"] = round(
                    float(
                        np.mean([(g["x2_joint_alpha_t"] or -9) > 1.645 for g in got])
                    ),
                    3,
                )
            cell[tag] = c
        out[f"ic_{target:g}"] = cell
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sims", type=int, default=200)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args(argv)

    from alpha_research.signals.ledger import SignalLedger

    pc = _pc()
    manifest = _manifest()
    assert manifest.gate_rules == 3
    scores = pc.real_scores(manifest)
    listed = pc._listed(scores.index, list(scores.columns))
    calendar = pc.calendar_stats(manifest, scores)
    fam = SignalLedger().family_pvalues(manifest.family)
    family_p = fam.drop(manifest.spec_hash(), errors="ignore").fillna(1.0).to_numpy()
    slope = pc.calibrate(scores, listed)
    print(f"gate IC per unit k: {slope:.4f}; family p-values: {len(family_p)}")
    jobs = [
        (seed, t, (t / slope if t else 0.0), scores, listed, family_p, manifest)
        for t in TARGETS
        for seed in range(a.sims)
    ]
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(one_run, jobs, chunksize=4))
    first = next(r for r in rows if r["seed"] == 0 and r["target_ic"] == 0.0)
    summary = summarise(rows)
    out = {
        "what": "SIMULATED returns; real spec, calendar, controls, screen battery, cost table and family p-values",
        "spec": "auction_cycle_ts_idea074_rs3/signal.yaml",
        "spec_hash": manifest.spec_hash(),
        "method": "G65's power_check.py (same model, calendar, calibration and seeds 0..sims-1)",
        "research_clock": str(pc.CLOCK.date()),
        "sims_per_ic": a.sims,
        "family_ledger_pvalues": [float(x) for x in family_p],
        "gate_ic_per_unit_k": slope,
        "calendar": calendar,
        "settings": {
            k: {"rule_set": v[0], "flat_cost_bp": v[1]} for k, v in SETTINGS.items()
        },
        "set3_costs": {
            "cost_bps_one_way": first["set3"].get("cost_bps_one_way"),
            "cost_model": first["set3"].get("cost_model"),
            "turnover": first["set3"].get("turnover"),
        },
        "set2_turnover": first["set2_5bp"].get("turnover"),
        "summary": summary,
    }
    OUT.write_text(json.dumps(out, indent=1, default=str) + "\n")
    print(json.dumps(summary, indent=1))
    print(f"wrote {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
