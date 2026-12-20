# 2026-12-21: created by researcher session rf-team-g162-credit-hedge (lead goal G185, rework for DX162).
"""What taking the drawdown tiers out of the base-book backtest would change in the recorded results. A proposal's evidence.

Nothing is changed and nothing is recorded: no ledger row, no run folder, no new return is reported. Three reads:
  runs      both recorded allocator-book runs (d8cba4eb, cc1feaca): the target weights are built twice from the run's own saved
            prices and its own manifest snapshot, with ``apply_drawdown_tiers`` true and false. Equal weights give equal returns,
            since the engine sees nothing else. The build must also give back the saved target weights.
  variants  the 20 parameter variants that d8cba4eb's sensitivity.json records, built twice in the same way.
  studies   the saved daily curves of the studies whose books ran with the tiers (not ledger runs). The rule reads a simulated
            value with cash interest and before costs; the saved curves are lower (after costs, most of them over cash), so a
            curve that never lost 10% could not set the rule off. The others are named, with the dates when the study saved them.
  config    what the allocator does when ``risk_limits.drawdown_tiers`` is deleted from the configuration.

Run: PYTHONPATH=. python docs/plans/2026-12-20_drawdown_tiers_off.py        (about one minute, three processes)
"""

from __future__ import annotations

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

HERE = Path(__file__).resolve().parent
OUT = HERE / "2026-12-20_drawdown_tiers_off.json"
STUDIES = HERE.parents[1] / "knowledge" / "studies"
RUNS = next(
    p / "data/backtest_runs"
    for p in HERE.parents
    if (p / "data/backtest_runs/d8cba4eb").is_dir()
)
LINE = 0.10
# folder, file, columns whose books carried the tiers
SAVED = [
    ("2026-12-12_base_book_components", "daily.csv.gz", ["D", "DS", "VD", "VDS", "TD", "TDS", "TVD", "TVDS"]),
    ("2026-12-13_train_bench", "daily.csv.gz", ["trend", "A|trend", "B|trend", "two_steps|trend", "deep|trend"]),
    ("2026-12-14_flat_2014_2018", "daily.csv.gz", ["trend"]),
    ("2026-12-15_flow_features_exploration", "daily.csv.gz", ["trend", "leave|trend", "leave_oy|trend", "every_fall|trend", "known|trend", "return|trend", "return_oy|trend", "half_always|trend", "reread|trend", "gate|trend", "deep|trend"]),
    ("2026-12-15_eda_best-book", "candidate.csv.gz", ["recorded", "candidate"]),
    ("2026-12-16_eda_modular-book", "r0_daily.csv.gz", ["recorded|A5", "candidate|A5"]),
    ("2026-12-16_ladder-r1-r2-r4", "ladder_daily.csv.gz", ["R1", "R2", "R3", "R5"]),
    ("2026-12-16_eda_credit-spread-hedged", "swap_daily.csv.gz", ["A", "A|early", "B", "B|early"]),
    ("2026-12-19_sandbox_credit-v0-book", "book_daily.csv.gz", ["A", "A|early", "B-HC", "B-HC|early", "B-V0", "B-V0|early", "B-V3", "B-V3|early"]),
    ("2026-12-16_eda_duration-direction", "book_daily.csv.gz", ["R1", "A", "B", "B stress"]),
    ("2026-12-16_eda_duration-direction", "book_early_daily.csv.gz", ["R1", "A", "B", "B stress"]),
]  # fmt: skip


def frame(path: Path) -> pd.DataFrame:
    d = pd.read_parquet(path)
    d = d.set_index("date") if "date" in d else d
    d.index = pd.to_datetime(d.index)
    return d


def both(job: tuple[str, dict]) -> dict:
    """Target weights with the rule and without it, from the run's own prices."""
    logging.disable(logging.CRITICAL)
    run, change = job
    man = yaml.safe_load((RUNS / run / "manifest_snapshot.yaml").read_text())
    px = frame(RUNS / run / "stages/01_data/prices.parquet")[man["universe"]]
    p = {**man["params"], **change}
    on = book.build_weights(px, None, {**p, "apply_drawdown_tiers": True})
    off = book.build_weights(px, None, {**p, "apply_drawdown_tiers": False})
    out = {"same_weights": bool(on.equals(off)), "rows": int(on.notna().any(axis=1).sum()), "apply_drawdown_tiers_recorded": man["params"]["apply_drawdown_tiers"]}  # fmt: skip
    if not change:
        was = frame(RUNS / run / "stages/03_scores/target_weights.parquet")
        a, b = off.dropna(how="all"), was.dropna(how="all")[off.columns]
        if not a.index.equals(b.index):
            raise SystemExit(f"{run}: the rebuilt rebalance dates differ")
        out["largest_gap_to_saved_weights"] = float(np.abs(a.fillna(0.0) - b.fillna(0.0)).to_numpy().max())  # fmt: skip
    return out


def deepest(r: pd.Series) -> float:
    v = (1 + r.dropna()).cumprod()
    return round(100 * float(-(v / np.maximum(v.cummax(), 1.0) - 1).min()), 2)


def studies() -> dict:
    out = {}
    for folder, name, cols in SAVED:
        d = pd.read_csv(STUDIES / folder / "results" / name, index_col=0)
        x = {c: deepest(d[c]) for c in cols}
        out[f"{folder}/{name}"] = {"maxdd_pct": x, "could_not_fire": [c for c in cols if x[c] < 100 * LINE], "reached_10pct": [c for c in cols if x[c] >= 100 * LINE]}  # fmt: skip
    run = json.loads((STUDIES / "2026-12-12_base_book_components/results/run.json").read_text())  # fmt: skip
    g120 = pd.read_csv(STUDIES / "2026-12-12_base_book_components/results/daily.csv.gz", index_col=0)  # fmt: skip
    pairs = {"D": "none", "DS": "S", "VD": "V", "VDS": "VS", "TD": "T", "TDS": "TS", "TVD": "TV", "TVDS": "TVS"}  # fmt: skip
    out["G120 pairs, with the rule against without"] = {f"{a} / {b}": bool(g120[a].equals(g120[b])) for a, b in pairs.items()}  # fmt: skip
    out["G120 saved events"] = {k: [f"{e['date']} {e['event']}" for e in run["variants"][k]["tier_events"]] for k in ("D", "DS")}  # fmt: skip
    m = pd.read_csv(STUDIES / "2026-12-16_eda_modular-book/results/r0_daily.csv.gz", index_col=0)  # fmt: skip
    gap = (m["candidate|A5"] - m["candidate|A4"]).abs()
    days = gap[gap > 1e-12].index
    r0 = json.loads((STUDIES / "2026-12-16_eda_modular-book/results/r0.json").read_text())  # fmt: skip
    out["M-030 rebuilt, with the rule against without"] = {
        "days_that_differ": len(days), "from": days[0], "to": days[-1],
        "saved_step_pct_a_year": round(100 * r0["candidate"]["attribution"]["A5 + DD tiers = R0"]["mean"], 2),
        "M-010_days_that_differ": int(((m["recorded|A5"] - m["recorded|A3"]).abs() > 1e-12).sum()),
    }  # fmt: skip
    # the one trial that carried the rule (G138): the last day its saved curve stood 10% below its high. No new variant is read.
    h = pd.read_csv(STUDIES / "2026-12-15_eda_best-book/results/holdout_daily.csv.gz", index_col=0)["candidate"]  # fmt: skip
    v = (1 + h).cumprod()
    low = v / np.maximum(v.cummax(), 1.0) - 1
    out["M-030 saved curve of G138"] = {"last_day_10pct_below_high": low[low <= -LINE].index[-1], "to": h.index[-1]}  # fmt: skip
    for folder in ("2026-12-16_eda_signal-decomposition/results/daily.csv.gz", "2026-12-16_module-profiles/results/streams.csv.gz"):  # fmt: skip
        dd = pd.read_csv(STUDIES / folder, index_col=0)["DD"]
        out[f"the rule read alone, {folder.split('/')[0]}"] = {"days_not_zero": int((dd.abs() > 1e-12).sum()), "of": len(dd)}  # fmt: skip
    return out


def config() -> dict:
    raw = copy.deepcopy(load_factory_config().raw)
    kept = AllocatorLimits.from_factory_config(raw)
    del raw["risk_limits"]["drawdown_tiers"]
    gone = AllocatorLimits.from_factory_config(raw)
    return {"as_configured": [list(t) for t in kept.drawdown_tiers], "after_deleting_the_key": [list(t) for t in gone.drawdown_tiers],
            "source_after_deleting": gone.sources["drawdown_tiers"], "deleting_switches_the_rule_off": not gone.drawdown_tiers}  # fmt: skip


def main() -> None:
    runs = ("d8cba4eb", "cc1feaca")
    sens = json.loads((RUNS / "d8cba4eb/sensitivity.json").read_text())["params"]
    jobs = [(r, {}) for r in runs] + [("d8cba4eb", {v["param"]: v["value"]}) for v in sens]  # fmt: skip
    with Pool(3) as pool:
        got = pool.map(both, jobs)
    out: dict = {"kind": "rebuild from saved prices and saved curves; no new result, no trial, nothing recorded", "runs": {}}  # fmt: skip
    for r, g in zip(runs, got):
        a = json.loads((RUNS / r / "allocator.json").read_text())
        out["runs"][r] = {**g, "tier_days": a["tier_days"], "events": a["events"], "simulated_maxdd_pct": round(-100 * a["simulated_nav_max_drawdown"], 2)}  # fmt: skip
    var = [{"param": v["param"], "value": round(v["value"], 4), "same_weights": g["same_weights"]} for v, g in zip(sens, got[2:])]  # fmt: skip
    out["variants_of_d8cba4eb"] = {"n": len(var), "same_weights": sum(v["same_weights"] for v in var), "each": var}  # fmt: skip
    out["studies"], out["config"] = studies(), config()
    OUT.write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
