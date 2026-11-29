"""UP-22 (DX43) blast radius: which recorded review verdicts would the new IS/OOS kill
input change? Report only — no run artifact is written or changed.

    PYTHONPATH=. python scripts/up22_is_oos_blast_radius.py [--run-root DIR] [--out FILE.md]

For each run under the run root: rebuild the data window from ``data_lineage.json``,
take the recorded primary stream (``daily_returns.parquet``) minus the risk-free rate,
compute validation Sharpe ÷ train Sharpe on the fixed split, and re-derive the gate
verdict (KILL on any breached kill, else PASS when every gate passed, else REVISE)
with the old and the new IS/OOS kill. Recorded labels that override the gate verdict
(FORCED, NON_TRADABLE, PROVISIONAL) are shown as they were. The paper-style main table
of each run is rebuilt too (weights from ``manifest_snapshot.yaml`` on today's code).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

from alpha_research.backtests.strategies.manifest import load_manifest
from alpha_research.factory.config import load_factory_config
from alpha_research.review import pipeline as pl
from alpha_research.review.diagnostics import load_extra_prices
from alpha_research.review.engine import BacktestResult, run_weights_backtest
from alpha_research.review.main_table import (
    MAIN_TABLE_TICKERS,
    kill_input,
    render_main_table,
    review_main_table,
)

DEFAULT_ROOT = Path("data/backtest_runs")


def _gate_verdict(gates: Dict[str, Any], kills: Dict[str, Any]) -> str:
    if any(k.get("breached") for k in kills.values()):
        return "KILL"
    return "PASS" if gates.get("all_passed") else "REVISE"


def one_run(run_dir: Path) -> Dict[str, Any]:
    manifest = load_manifest(run_dir / "manifest_snapshot.yaml")
    r = pd.read_parquet(run_dir / "daily_returns.parquet")["returns"]
    lineage = run_dir / "data_lineage.json"
    if lineage.exists():
        window = json.loads(lineage.read_text())["window"]
        start, end = window["start"], window["research_end"]
    else:  # bundles from before data_lineage.json: the recorded stream's own span
        start, end = str(r.index.min().date()), str(r.index.max().date())
    config = load_factory_config()
    data = pl.load_review_data(
        manifest,
        config,
        start=start,
        end=end,
        price_loader=pl.default_price_loader,
        macro_loader=pl.default_macro_loader,
    )
    prices, macro, rf = data["prices"], data["macro"], data["rf_daily"]
    rf_r = rf.reindex(r.index).fillna(0.0) if rf is not None else 0.0
    excess = r - rf_r
    new = kill_input(excess)
    gates = json.loads((run_dir / "gates.json").read_text())
    old_kills = dict(gates.get("kills", {}))
    thr = config.kill_thresholds().get("is_oos_sharpe_ratio_min")
    new_kills = {k: v for k, v in old_kills.items() if k != "is_oos_ratio"}
    if new["ratio"] is not None and thr is not None:
        new_kills["is_oos_ratio"] = {
            "value": new["ratio"],
            "breached": new["ratio"] < thr,
        }
    old_k = old_kills.get("is_oos_ratio") or {}

    # the main table on the recorded stream (display only)
    cash_kw = {"cash_rate": rf, "financing_spread": config.financing_spread()}
    weights, up, _ = pl.review_weights(manifest, prices, macro)
    _, _, _, engine_kw = pl.execution_setup(manifest, config, prices, up, cash_kw)
    w_eff = pd.DataFrame()
    if (run_dir / "weights.parquet").exists():
        w_eff = pd.read_parquet(run_dir / "weights.parquet")
        if "date" in w_eff.columns:
            w_eff = w_eff.set_index("date")
        w_eff.index = pd.to_datetime(w_eff.index)
    primary = BacktestResult(
        daily_returns=r,
        equity_curve=pd.DataFrame(),
        weights=w_eff,
        excess_returns=excess,
    )
    baseline = pl.equal_weight_baseline(
        up, rebalance=manifest.rebalance.frequency, **engine_kw(1.0)
    )
    table = review_main_table(
        primary=primary,
        gross=run_weights_backtest(weights, up, **engine_kw(0.0)),
        baseline=baseline,
        universe_prices=up,
        prices=prices,
        benchmark=manifest.benchmark,
        extra=load_extra_prices(
            prices, MAIN_TABLE_TICKERS, pl.default_price_loader, start, end
        ),
        bps=manifest.cost_model.bps,
        rf_daily=rf,
        financing_spread=config.financing_spread(),
    )
    return {
        "run_id": run_dir.name,
        "strategy": manifest.strategy_id,
        "recorded": gates.get("verdict"),
        "full_sharpe": json.loads((run_dir / "metrics.json").read_text()).get(
            "sharpe_ratio"
        ),
        "old_ratio": old_k.get("value"),
        "old_breached": old_k.get("breached"),
        "train_sharpe": new["train_sharpe"],
        "validation_sharpe": new["validation_sharpe"],
        "new_ratio": new["ratio"],
        "new_breached": (new_kills.get("is_oos_ratio") or {}).get("breached"),
        "gate_old": _gate_verdict(gates, old_kills),
        "gate_new": _gate_verdict(gates, new_kills),
        "split": new["split"],
        "main_table": table,
    }


def _f(x, fmt=".2f") -> str:
    return "—" if x is None else format(x, fmt)


def render(rows: List[Dict[str, Any]]) -> str:
    L = [
        "# UP-22 blast radius: the IS/OOS kill input on recorded reviews",
        "",
        "Old input: walk-forward OOS mean ÷ full Sharpe. New input (DX43): validation ÷ "
        "train Sharpe on the fixed split, threshold unchanged (0.5). Report only: no "
        "recorded verdict is changed. *Gate verdict* re-derives KILL / PASS / REVISE from "
        "the recorded gates and kills; the *recorded* label also carries overrides "
        "(FORCED, NON_TRADABLE).",
        "",
        "| run | strategy | recorded | full Sharpe | old ratio | train Sh | valid Sh | new ratio | gate verdict old → new |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        if "error" in r:
            L.append(f"| {r['run_id']} | — | — | error: {r['error']} | | | | | |")
            continue
        flip = r["gate_old"] != r["gate_new"]
        verdict = f"{r['gate_old']} → {r['gate_new']}"
        L.append(
            f"| `{r['run_id']}` | {r['strategy']} | {r['recorded']} | {_f(r['full_sharpe'])} | "
            f"{_f(r['old_ratio'])} | {_f(r['train_sharpe'])} | {_f(r['validation_sharpe'])} | "
            f"{_f(r['new_ratio'])} | {'**' + verdict + '**' if flip else verdict} |"
        )
    L += ["", "## Main tables (rebuilt, display only)", ""]
    for r in rows:
        if "error" in r:
            continue
        L += [f"### `{r['run_id']}` — {r['strategy']}", ""]
        L += render_main_table(r["main_table"])
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run-root", default=str(DEFAULT_ROOT))
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    rows = []
    for d in sorted(
        p for p in Path(a.run_root).iterdir() if (p / "gates.json").exists()
    ):
        try:
            rows.append(one_run(d))
        except Exception as exc:  # noqa: BLE001 — one broken run never hides the rest
            rows.append(
                {"run_id": d.name, "error": f"{type(exc).__name__}: {exc}"[:160]}
            )
    md = render(rows)
    if a.out:
        Path(a.out).write_text(md)
    print(md)


if __name__ == "__main__":
    main()
