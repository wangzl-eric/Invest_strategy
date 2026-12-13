# 2026-12-13: created by researcher ml-lit-basis (lead goal G107, theme tail-hedge).
"""Gather what the share report's page draws, from results the theme already saved. No new analysis, no trial.

    DATA_LAKE_ROOT=<data_lake> PYTHONPATH=. python alpha_research/research/themes/tail-hedge/share_data.py \
        --run <data/signal_runs/cond_trend_gate_6040_equity_leg/<spec hash>>

Writes share_data.json.gz beside this file. The daily returns are the recorded run's own; the monthly legs and the put
rolls are rebuilt with the studies' own functions and must repeat the numbers those studies saved, or nothing is written.
"""

from __future__ import annotations

import argparse
import gzip
import importlib.util
import json
from pathlib import Path
from types import ModuleType
from typing import Any, Dict

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
STUDIES = ROOT / "knowledge" / "studies"
PUTS, GATES, SCALE = (
    STUDIES / f"2026-12-11_eda_{name}"
    for name in ("tail-hedge", "trend_gate_6040", "vol_scale_6040")
)
READS = (
    ROOT / "alpha_research/research/conditions/cond_trend_gate_6040_equity_leg/reads"
)
TD = 252


def module(path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        path.parent.name.replace("-", "_"), path
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def saved(study: Path, check: str) -> Dict[str, Any]:
    """The numbers a study saved for one of its checks."""
    rows = json.loads((study / "eda_results.json").read_text())
    return next(r for r in rows if r["check"] == check)["numbers"]


def close(what: str, mine: float, theirs: float, tolerance: float) -> None:
    if not abs(mine - theirs) <= tolerance:
        raise SystemExit(
            f"{what}: {mine} here, {theirs} saved. Stop: the page would not match the study."
        )


def recorded(run: Path, reads: Dict[str, Any]) -> pd.DataFrame:
    """Daily returns of the recorded test, with SPY and cash for the same sessions (as reads_g105.py builds them)."""
    from knowledge.shared.eda.data import load_etf_panel, load_fred

    part = run / "stages" / "05_portfolio"
    f = pd.DataFrame(
        {
            "gated": pd.read_parquet(part / "returns_gated.parquet")["value"],
            "sixty_forty": pd.read_parquet(part / "returns_ungated.parquet")["value"],
        }
    ).dropna()
    f["spy"] = (
        load_etf_panel(["SPY", "IEF"], clock="2025-09-30")["ret"]["SPY"]
        .reindex(f.index)
        .fillna(0.0)
    )
    bills = load_fred(["DTB3"], clock="2025-09-30")["DTB3"]
    f["cash"] = (
        bills.reindex(f.index.union(bills.index)).ffill().reindex(f.index) / 100 / TD
    ).fillna(0.0)
    for key, name in (("gated", "gated"), ("sixty_forty", "ungated_6040")):
        over = f[key] - f["cash"]
        close(
            f"Sharpe of {key}",
            over.mean() / over.std() * np.sqrt(TD),
            reads["books"][name]["sharpe"],
            1e-9,
        )
    return f


def worst_months(f: pd.DataFrame, reads: Dict[str, Any]) -> pd.DataFrame:
    """The 27 worst months of the 60/40: each leg's part, and the gated book beside the 60/40 at its volatility."""
    study = module(GATES / "checks.py")
    legs = study.crisis_frame(study.build_context())
    cause = saved(GATES, "who_crisis_cause")
    close("crisis months", len(legs), cause["crisis_months"], 0)
    close("bond-led months", int(legs["bond_led"].sum()), cause["bond_led"], 0)
    k = f["gated"].std() / f["sixty_forty"].std()
    same_vol = f["cash"] + k * (f["sixty_forty"] - f["cash"])
    month = pd.DataFrame({"gated": f["gated"], "same_vol": same_vol})
    month = (1 + month).groupby(month.index.to_period("M")).prod() - 1
    out = legs.join(month)
    if [str(m) for m in out.index] != [d[:7] for d in reads["crisis_months"]]:
        raise SystemExit("the study and the test do not share their 27 months")
    gap = out["gated"] - out["same_vol"]
    close(
        "mean gap",
        gap.mean(),
        reads["paired_crisis_months"]["gated_vs_vol_matched"]["delta"],
        1e-9,
    )
    return out


def put_rolls() -> pd.DataFrame:
    """The monthly 95% index put: what it cost and what it paid, per roll."""
    study = module(PUTS / "checks.py")
    from knowledge.shared.eda.data import load_fred

    vix = load_fred(["VIXCLS"], clock="2025-09-30")["VIXCLS"].dropna()
    rolls, _ = study.put_leg(study.es_futures(), vix)
    kept = rolls[~rolls["missing"].astype(bool) & (rolls["expiry"] <= study.CUTOFF)]
    was = saved(PUTS, "who_put_premium")
    close("rolls", len(kept), was["rolls"], 0)
    close(
        "payoff over premium",
        kept["payoff_pct"].mean() / kept["premium_pct"].mean(),
        was["payoff_over_premium"],
        6e-4,
    )
    return kept


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, required=True)
    run = parser.parse_args().run
    reads = json.loads((READS / "reads.json").read_text())
    f = recorded(run, reads)
    months, rolls = worst_months(f, reads), put_rolls()
    crashes = saved(SCALE, "trace_scale_vs_gate")["episodes"]
    depth = {e["peak"]: e for e in saved(PUTS, "catalogue_table")["episodes"]}
    data = {
        "run": reads["run"],
        "daily": {"date": [d.strftime("%Y-%m-%d") for d in f.index]}
        | {c: [round(float(x), 7) for x in f[c]] for c in f.columns},
        "months": [
            {
                "month": str(m),
                "stocks": float(r["spy_leg"]),
                "bonds": float(r["ief_leg"]),
                "bond_led": bool(r["bond_led"]),
                "gated": float(r["gated"]),
                "same_vol": float(r["same_vol"]),
            }
            for m, r in months.iterrows()
        ],
        "puts": {
            "expiry": [d.strftime("%Y-%m-%d") for d in pd.to_datetime(rolls["expiry"])],
            "paid": [round(float(x), 6) for x in rolls["premium_pct"]],
            "got": [round(float(x), 6) for x in rolls["payoff_pct"]],
            "vix": [round(float(x), 2) for x in rolls["vix"]],
        },
        "crashes": [
            {
                k: depth[e["peak"]][k]
                for k in ("peak", "trough", "depth", "sessions", "bucket")
            }
            | {k: e[k] for k in ("gate_at_trough", "scale_at_trough")}
            for e in crashes
        ],
        "legs": reads["crash_legs"],
    }
    out = HERE / "share_data.json.gz"
    out.write_bytes(
        gzip.compress(json.dumps(data, separators=(",", ":")).encode(), 9, mtime=0)
    )
    print(
        f"{out.name}: {out.stat().st_size / 1024:,.0f} KB, {len(f)} days, {len(months)} months, {len(rolls)} put rolls"
    )


if __name__ == "__main__":
    main()
