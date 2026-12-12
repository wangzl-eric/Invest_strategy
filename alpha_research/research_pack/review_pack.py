"""Research pack for a formal review run (WP-2.8 part 2, DX14).

A formal review (``review.pipeline.run_review``) is replayed step by step with the same
production functions, from the run's frozen manifest snapshot and data window:

    load_review_data → review_weights (the runner) → execution_setup
    → run_weights_backtest (vectorized) → run_replays (native engine: the primary stream)
    → stats_battery → cost_sensitivity → evaluate_gates → verdict

Pool correlations and spanning α are read from the recorded run: they depend on the pool
as it stood then (as a screen's BH p depends on the ledger). Compliance and the forced
reasons are also taken as recorded (the tradable list is local-only and never read here).

Each pack lives in ``alpha_research/research/pool/<strategy_id>/runs/<run_id>/`` with a
copy of the run's ``manifest_snapshot.yaml``; the stages live in the run dir. A run is
packed only if the replay reproduces it: data hashes, effective weights, the primary
(native) daily returns, the stats battery, the replay capitals and every gate and kill.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from alpha_research.backtests.reporting.raw_sharpe import markdown_from_run
from alpha_research.research_pack import plots
from alpha_research.research_pack.stages import (
    StageStore,
    _assert_json_close,
    code_commit,
)
from core.paths import repo_root

POOL_ROOT = Path("alpha_research/research/pool")


class ReviewReplayMismatch(RuntimeError):
    """The replay does not reproduce the recorded review run."""


def review_run_dir(run_id: str) -> Path:
    from alpha_research.backtests.run_manager import DEFAULT_RUN_ROOT

    return Path(DEFAULT_RUN_ROOT) / run_id


def pack_dir(strategy_id: str, run_id: str) -> Path:
    return repo_root() / POOL_ROOT / strategy_id / "runs" / run_id


def _jsonable(obj: Any) -> Any:
    def default(o: Any) -> Any:
        if isinstance(o, pd.Timestamp):
            return str(o.date())
        if isinstance(o, (pd.Series, pd.DataFrame)):
            return None
        if hasattr(o, "item"):
            return o.item()
        return str(o)

    return json.loads(json.dumps(obj, default=default))


def _read(run: Path, name: str) -> Any:
    return json.loads((run / name).read_text())


@dataclass
class ReviewReplay:
    run_id: str
    manifest: Any
    data: Dict[str, Any]
    traced: Dict[str, Any]
    weights: pd.DataFrame
    universe_prices: pd.DataFrame
    allocator: Any
    vectorized: Any
    primary: Any
    replay: Dict[str, Any]
    battery: Dict[str, Any]
    cost_rows: List[Dict[str, Any]]
    gates: Dict[str, Any]


def replay_review(run_id: str, manifest=None) -> ReviewReplay:
    """Re-run a recorded review's computation: no pool, no ledger, no files."""
    from alpha_research.backtests.strategies.manifest import load_manifest
    from alpha_research.factory.config import load_factory_config
    from alpha_research.review import pipeline as P
    from alpha_research.review.engine import run_weights_backtest
    from alpha_research.review.replay import run_replays
    from alpha_research.signals import trace

    run = review_run_dir(run_id)
    manifest = manifest or load_manifest(run / "manifest_snapshot.yaml")
    lineage = _read(run, "data_lineage.json")
    config = load_factory_config()
    data = P.load_review_data(
        manifest,
        config,
        start=lineage["window"]["start"],
        end=lineage["window"]["research_end"],
        price_loader=P.default_price_loader,
        macro_loader=P.default_macro_loader,
    )
    cash_kw = {
        "cash_rate": data["rf_daily"],
        "financing_spread": config.financing_spread(),
    }
    with trace.capture() as traced:
        weights, up, alloc = P.review_weights(manifest, data["prices"], data["macro"])
    shift, _, open_px, engine_kw = P.execution_setup(
        manifest, config, data["prices"], up, cash_kw
    )
    vectorized = run_weights_backtest(weights, up, **engine_kw(1.0))
    primary, _, replay = run_replays(
        weights,
        up,
        vectorized,
        config=config,
        cost_id=engine_kw.cost_model,
        bps=manifest.cost_model.bps,
        shift_bars=shift,
        open_prices=open_px,
        rf_daily=data["rf_daily"],
    )
    trial = _read(run, "trial_ledger.json")
    battery = P.stats_battery(
        primary.excess_returns,
        manifest,
        primary.metrics["sharpe_ratio"],
        n_trials_effective=trial.get("n_trials_effective") or manifest.n_trials,
    )
    cost_rows = P.cost_sensitivity(weights, up, manifest, engine_kw=engine_kw)
    gates = P.evaluate_gates(
        manifest,
        battery,
        cost_rows,
        _read(run, "correlations.json"),
        metrics=primary.metrics,
        config=config,
        spanning=_read(run, "spanning.json"),
        paper=_paper_kill_input(run, primary),
        # UP-26: None under rule set 1; rebuilt from the replayed streams otherwise
        drawdown=P.replay_drawdown(
            manifest, config, weights, primary, up, data["prices"], engine_kw
        ),
        # G108: None unless the manifest is a base book
        book_rule=P.review_book_rule(
            manifest, config, primary, data["prices"], data["rf_daily"]
        ),
    )
    return ReviewReplay(
        run_id,
        manifest,
        data,
        dict(traced),
        weights,
        up,
        alloc,
        vectorized,
        primary,
        _jsonable(replay),
        _jsonable(battery),
        _jsonable(cost_rows),
        _jsonable(gates),
    )


def _paper_kill_input(run: Path, primary) -> Optional[Dict[str, Any]]:
    """UP-22: runs recorded with ``main_table.json`` used validation ÷ train Sharpe for
    the IS/OOS kill; older runs used the walk-forward mean (None keeps that)."""
    if not (run / "main_table.json").exists():
        return None
    from alpha_research.review.main_table import kill_input

    return kill_input(primary.excess_returns)


KILL_RULE_KEYS = (
    "rule",
    "absolute_breached",
    "reference",
    "excess_drawdown",
    "max_excess_drawdown",
    "reference_max_drawdown",
)


def gate_table(gates: Dict[str, Any]) -> Dict[str, Any]:
    """What must match between a replay and the recorded run: every gate and kill."""

    def binding(row: Dict[str, Any]) -> Dict[str, Any]:
        # G108: only a check a base-book rule set reports without binding carries it
        return {"binding": row["binding"]} if "binding" in row else {}

    return {
        "gates": {
            k: {
                "passed": g.get("passed"),
                "value": g.get("value"),
                "threshold": g.get("threshold"),
                **binding(g),
            }
            for k, g in gates["gates"].items()
        },
        "kills": {
            k: {
                "breached": g.get("breached"),
                "value": g.get("value"),
                "threshold": g.get("threshold"),
                # UP-26: what a later rule set's drawdown kill read (absent under set 1)
                **{x: g[x] for x in KILL_RULE_KEYS if x in g},
                **binding(g),
            }
            for k, g in gates.get("kills", {}).items()
        },
        "verdict_from_gates": gates["verdict"],
    }


def verify_review(r: ReviewReplay) -> List[str]:
    """Every way the replay differs from the recorded run (empty = reproduced)."""
    from alpha_research.review import pipeline as P

    run = review_run_dir(r.run_id)
    problems: List[str] = []
    lineage = _read(run, "data_lineage.json")
    mine = P.data_lineage(
        r.data["prices"],
        r.data["macro"],
        start=lineage["window"]["start"],
        end=lineage["window"]["research_end"],
        requested_end=lineage["window"]["requested_end"],
        final=lineage["window"]["final_run"],
        embargo_months=lineage["window"]["embargo_months"],
        loaders=[],
    )["series"]
    moved = [
        k
        for k, v in lineage["series"].items()
        if mine.get(k, {}).get("sha256") != v["sha256"]
    ]
    if moved:
        problems.append(f"data differs from the run's lineage: {moved}")
    saved_w = pd.read_parquet(run / "weights.parquet").set_index("date")
    try:
        pd.testing.assert_frame_equal(
            r.primary.weights,
            saved_w,
            check_freq=False,
            check_names=False,
            check_index_type=False,
            rtol=1e-9,
        )
    except AssertionError as exc:
        problems.append(f"effective weights differ: {str(exc)[:200]}")
    saved_r = pd.read_parquet(run / "daily_returns.parquet")
    saved_r = saved_r.iloc[:, 0] if isinstance(saved_r, pd.DataFrame) else saved_r
    gap = (
        r.primary.daily_returns - saved_r.reindex(r.primary.daily_returns.index)
    ).abs()
    if len(saved_r) != len(r.primary.daily_returns) or not np.isclose(
        gap.max(), 0.0, atol=1e-12
    ):
        problems.append(f"primary daily returns differ (max gap {gap.max():.3g})")
    try:
        _assert_json_close(
            r.battery, _read(run, "stats_battery.json"), 1e-9, path="stats battery"
        )
    except AssertionError as exc:
        problems.append(str(exc))
    # capitals the run recorded (a run from before first_live existed has only the design
    # capital, which is the primary stream)
    theirs = _read(run, "replay.json")["capitals"]
    design = f"{float(r.replay['design_capital']):.0f}"
    if design not in theirs:
        problems.append(f"the run recorded no replay at design capital {design}")
    common = sorted(set(theirs) & set(r.replay["capitals"]))
    try:
        _assert_json_close(
            {c: r.replay["capitals"][c] for c in common},
            {c: theirs[c] for c in common},
            1e-9,
            path="replay capitals",
        )
    except AssertionError as exc:
        problems.append(str(exc))
    recorded = _read(run, "gates.json")
    try:
        _assert_json_close(
            gate_table(r.gates),
            gate_table({**recorded, "verdict": recorded["gate_verdict"]}),
            1e-9,
            path="gates",
        )
    except AssertionError as exc:
        problems.append(str(exc))
    return problems


def review_stage_items(r: ReviewReplay) -> List[Tuple[str, str, Any]]:
    run = review_run_dir(r.run_id)
    prices = r.data["prices"]
    items: List[Tuple[str, str, Any]] = [("01_data", "prices", prices)]
    opens = prices.attrs.get("open")
    if opens is not None and not opens.empty:
        items.append(("01_data", "opens", opens))
    for sid, s in (r.data["macro"] or {}).items():
        if s is not None:
            items.append(("01_data", f"macro.{sid}", s))
    if r.data["rf_daily"] is not None:
        items.append(("01_data", "rf_daily", r.data["rf_daily"].rename("rf")))
    for name, value in r.traced.items():
        items.append(("02_features", name, value))
    if r.allocator is not None:
        items.append(
            ("02_features", "allocator", _jsonable(r.allocator["diagnostics"]))
        )
    items.append(("03_scores", "target_weights", r.weights))
    items.append(("04_eval", "battery", r.battery))
    items.append(("04_eval", "cost_sensitivity", {"rows": r.cost_rows}))
    items.append(
        ("05_portfolio", "vectorized_returns", r.vectorized.daily_returns.rename("net"))
    )
    items.append(("05_portfolio", "effective_weights", r.vectorized.weights))
    items.append(
        ("05b_native", "native_returns_design", r.primary.daily_returns.rename("net"))
    )
    items.append(("05b_native", "replay", r.replay))
    recorded = _read(run, "gates.json")
    items.append(
        (
            "06_verdict",
            "verdict",
            {
                "verdict": recorded["verdict"],
                "gate_verdict": recorded["gate_verdict"],
                "gates": gate_table({**recorded, "verdict": recorded["gate_verdict"]}),
                "compliance_passed": (recorded.get("compliance") or {}).get("passed"),
                "forced_reasons": recorded.get("forced_reasons") or [],
                "provisional_reason": recorded.get("provisional_reason"),
                "trial": _read(run, "trial_ledger.json"),
            },
        )
    )
    return items


def write_review_stages(
    r: ReviewReplay, *, provenance: str, note: str = ""
) -> Dict[str, Any]:
    run = review_run_dir(r.run_id)
    lineage = _read(run, "data_lineage.json")
    trial = _read(run, "trial_ledger.json")
    meta = {
        "test_type": "formal_review",
        "signal_id": r.manifest.strategy_id,
        "run_id": r.run_id,
        "spec_hash": trial.get("manifest_hash"),
        "research_clock": lineage["window"]["research_end"],
        "provenance": provenance,
        "code": code_commit(),
        "verification": lineage.get("verification"),
        **({"note": note} if note else {}),
    }
    return StageStore(run).write(review_stage_items(r), meta=meta)


# ---------------------------------------------------------------------------
# Notebook
# ---------------------------------------------------------------------------

SETUP = """\
# Replay setup: run from the repo root so the production modules import.
import os, sys
from pathlib import Path

_here = Path.cwd().resolve()
ROOT = next(p for p in (_here, *_here.parents) if (p / "CLAUDE.md").exists() and (p / "alpha_research").is_dir())
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

import inspect, json
import pandas as pd
from IPython.display import Markdown, display

from alpha_research.backtests.strategies.manifest import load_manifest
from alpha_research.factory.config import load_factory_config
from alpha_research.research_pack import StageStore, plots
from alpha_research.research_pack import iplots
import plotly.io as pio
pio.renderers.default = "plotly_mimetype+notebook"  # interactive in JupyterLab and in the exported HTML
from alpha_research.research_pack.review_pack import gate_table, review_run_dir
from alpha_research.review import pipeline as P
from alpha_research.review.engine import run_weights_backtest
from alpha_research.review.main_table import kill_input
from alpha_research.review.replay import run_replays
from alpha_research.signals import trace

RUN_ID = "{run_id}"
manifest = load_manifest("{snapshot}")   # the manifest exactly as the run saw it
run = review_run_dir(RUN_ID)
store = StageStore(run)
recorded = store.manifest()
lineage = json.loads((run / "data_lineage.json").read_text())
config = load_factory_config()
START, END = lineage["window"]["start"], lineage["window"]["research_end"]
print(f"{{manifest.strategy_id}} · run {{RUN_ID}} · window {{START}} → {{END}} · "
      f"fingerprint {{recorded['fingerprint']['id']}} · recorded by {{recorded['provenance']}}")
"""

DATA = """\
# Step 1 · data: lake prices (cut at the research clock), declared macro series, DTB3 as a
# daily rate. The content hashes must equal the run's data lineage.
data = P.load_review_data(manifest, config, start=START, end=END,
                          price_loader=P.default_price_loader, macro_loader=P.default_macro_loader)
prices, macro, rf_daily = data["prices"], data["macro"], data["rf_daily"]
mine = P.data_lineage(prices, macro, start=START, end=END, requested_end=lineage["window"]["requested_end"],
                      final=lineage["window"]["final_run"], embargo_months=lineage["window"]["embargo_months"],
                      loaders=[])["series"]
moved = [k for k, v in lineage["series"].items() if mine.get(k, {}).get("sha256") != v["sha256"]]
assert not moved, f"data moved since the run: {moved}"
print(f"✓ {len(lineage['series'])} series match the run's data lineage")
print(store.check("01_data", "prices", prices))
if prices.attrs.get("open") is not None:
    print(store.check("01_data", "opens", prices.attrs["open"]))
for sid, s in (macro or {}).items():
    print(store.check("01_data", f"macro.{sid}", s))
print(store.check("01_data", "rf_daily", rf_daily.rename("rf")))
display(pd.DataFrame({k: {kk: v[kk] for kk in ("first", "last", "rows")} for k, v in mine.items()}).T)
"""

RUNNER_SRC = """\
# The strategy: the weights-contract runner as it is at this commit, and its parameters.
fn = manifest.resolve_entrypoint()
print(inspect.getsource(fn))
display(Markdown("**Runner parameters**")); print(json.dumps(manifest.runner_params(), indent=2, default=str))
"""

WEIGHTS = """\
# Step 3a · target weights (unshifted: weights at t use data <= t only).
with trace.capture() as traced:
    weights, universe_prices, alloc = P.review_weights(manifest, prices, macro)
for name, value in traced.items():
    print(store.check("02_features", name, value))
if alloc is not None:
    print(store.check("02_features", "allocator", json.loads(json.dumps(alloc["diagnostics"], default=str))))
print(store.check("03_scores", "target_weights", weights))
iplots.lines(weights.dropna(how="all"), "Target weights")
"""

VECTORIZED = """\
# Step 3b · execution and the vectorized backtest (the fast engine, the "screen" of D7).
cash_kw = {"cash_rate": rf_daily, "financing_spread": config.financing_spread()}
shift, mode, open_px, engine_kw = P.execution_setup(manifest, config, prices, universe_prices, cash_kw)
vectorized = run_weights_backtest(weights, universe_prices, **engine_kw(1.0))
print(f"execution: {mode} · cost model {engine_kw.cost_model} + {manifest.cost_model.bps:g} bps")
print(store.check("05_portfolio", "vectorized_returns", vectorized.daily_returns.rename("net")))
print(store.check("05_portfolio", "effective_weights", vectorized.weights))
"""

NATIVE = """\
# Step 3c · the native event-driven replay at design and first-live capital: whole shares,
# IBKR per-order fees, next-open fills, cash, the no-trade band. The design-capital replay
# is the review's primary stream; every gate below reads it.
primary, native, replay = run_replays(weights, universe_prices, vectorized, config=config,
                                      cost_id=engine_kw.cost_model, bps=manifest.cost_model.bps,
                                      shift_bars=shift, open_prices=open_px, rf_daily=rf_daily)
replay = json.loads(json.dumps(replay, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
print(store.check("05b_native", "native_returns_design", primary.daily_returns.rename("net")))
# unknown_instruments lists what the instrument master lacked at replay time (it gained the
# sector SPDRs on 2026-11-07); it describes the environment, not the result, so it is
# compared apart and any difference is printed.
print(store.check("05b_native", "replay", replay, ignore=("unknown_instruments",)))
cols = ["sharpe_ratio", "annualized_return", "volatility", "max_drawdown", "annual_turnover",
        "orders_per_year", "commission_bps_per_year"]
display(pd.DataFrame({f"native ${float(c):,.0f}": {k: v[k] for k in cols} for c, v in replay["capitals"].items()}
                     | {"vectorized": {k: replay["vectorized"].get(k) for k in cols}}))
iplots.books({"vectorized": vectorized.daily_returns, "native (design capital)": primary.daily_returns},
             "Vectorized vs native replay (growth of $1)")
"""

BATTERY = """\
# Step 4 · the rigor battery on the primary stream: PSR, DSR at the effective n_trials,
# MinBTL, bootstrap CI, walk-forward segments, regime Sharpe; then cost sensitivity.
trial = json.loads((run / "trial_ledger.json").read_text())
battery = P.stats_battery(primary.excess_returns, manifest, primary.metrics["sharpe_ratio"],
                          n_trials_effective=trial.get("n_trials_effective") or manifest.n_trials)
battery = json.loads(json.dumps(battery, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
print(store.check("04_eval", "battery", battery))
cost_rows = P.cost_sensitivity(weights, universe_prices, manifest, engine_kw=engine_kw)
print(store.check("04_eval", "cost_sensitivity", {"rows": json.loads(json.dumps(cost_rows, default=float))}))
display(pd.DataFrame(battery["walkforward_segments"]))
display(pd.DataFrame(cost_rows))
"""

VERDICT = """\
# Step 5 · gates and kill thresholds, recomputed from the replayed battery and cost rows.
# Pool correlations and spanning come from the recorded run (they depend on the pool then);
# compliance and forced reasons are as recorded (the tradable list stays local).
gates = P.evaluate_gates(manifest, battery, cost_rows, json.loads((run / "correlations.json").read_text()),
                         metrics=primary.metrics, config=config,
                         spanning=json.loads((run / "spanning.json").read_text()),
                         # UP-22: runs with main_table.json kill on validation ÷ train Sharpe
                         paper=(kill_input(primary.excess_returns)
                                if (run / "main_table.json").exists() else None))
saved = store.get("06_verdict", "verdict")
mine = json.loads(json.dumps(gate_table(gates), default=float))
assert mine["verdict_from_gates"] == saved["gate_verdict"], (mine["verdict_from_gates"], saved["gate_verdict"])
display(pd.DataFrame(mine["gates"]).T); display(pd.DataFrame(mine["kills"]).T)
print(f"✓ gates reproduce the recorded gate verdict {saved['gate_verdict']}")
print(f"compliance passed: {saved['compliance_passed']} · forced: {saved['forced_reasons'] or 'none'}")
print(f"final verdict (as recorded): {saved['verdict']}")
"""


# UP-26: a run under a later review rule set also rebuilds the drawdown kill's reference
# input. Rule set 1 runs keep VERDICT exactly (a pack's replay cells are compared with
# today's template).
VERDICT_RULES = VERDICT.replace(
    """                         paper=(kill_input(primary.excess_returns)
                                if (run / "main_table.json").exists() else None))
""",
    """                         paper=(kill_input(primary.excess_returns)
                                if (run / "main_table.json").exists() else None),
                         # UP-26: this run's rule set judges the drawdown against a reference
                         drawdown=P.replay_drawdown(manifest, config, weights, primary,
                                                    universe_prices, prices, engine_kw))
""",
)
assert VERDICT_RULES != VERDICT

# G108: a base book also rebuilds what rule A reads, from the replayed stream.
VERDICT_BOOK = VERDICT_RULES.replace(
    """                                                    universe_prices, prices, engine_kw))
""",
    """                                                    universe_prices, prices, engine_kw),
                         # G108: rule A, the base book against the 60/40 over the same days
                         book_rule=P.review_book_rule(manifest, config, primary, prices, rf_daily))
""",
)
assert VERDICT_BOOK != VERDICT_RULES


def verdict_cell(manifest) -> str:
    """The notebook's gate cell for this manifest's rule set."""
    if getattr(manifest, "base_book", False):
        return VERDICT_BOOK
    return VERDICT if getattr(manifest, "gate_rules", 1) == 1 else VERDICT_RULES


def review_notebook(snapshot_rel: str, run_id: str, manifest, recorded: Dict[str, Any]):
    from nbformat.v4 import new_code_cell, new_markdown_cell

    from alpha_research.research_pack import notebook as nbk

    fp = recorded["fingerprint"]
    intro = (
        f"# Replay · {manifest.strategy_id} · formal review run `{run_id}`\n\n"
        f"> {(getattr(manifest, 'description', '') or manifest.name or '').strip()}\n\n"
        f"Research end **{recorded['research_clock']}** · fingerprint `{fp['id']}` · "
        f"code `{(fp.get('code_commit') or '')[:10]}`\n\n"
        "This notebook re-runs the recorded review with the production pipeline, step by "
        "step, and checks each step against its saved stage (✓ lines). It writes nothing, "
        "registers nothing and records no trial. The report (`report.md`, same folder) is "
        "built from the same stages."
    )
    cells = [
        new_markdown_cell(intro),
        new_code_cell(SETUP.format(run_id=run_id, snapshot=snapshot_rel)),
        new_markdown_cell("## 1 · Data"),
        new_code_cell(DATA),
        new_markdown_cell("## 2 · The strategy"),
        new_code_cell(RUNNER_SRC),
        new_markdown_cell(
            "## 3 · Weights, the vectorized backtest and the native replay"
        ),
        new_code_cell(WEIGHTS),
        new_code_cell(VECTORIZED),
        new_code_cell(NATIVE),
        new_markdown_cell("## 4 · Rigor battery"),
        new_code_cell(BATTERY),
        new_markdown_cell("## 5 · Gates and verdict"),
        new_code_cell(verdict_cell(manifest)),
        new_markdown_cell(nbk.EXPLORE),
        new_code_cell(nbk.EXPLORE_START),
    ]
    return nbk.finish(
        cells,
        {
            "test_type": "formal_review",
            "signal_id": manifest.strategy_id,
            "run_id": run_id,
            "spec_hash": recorded.get("spec_hash"),
            "spec_path": snapshot_rel,
            "fingerprint": fp["id"],
        },
    )


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


def _current_thesis(strategy_id: str):
    from alpha_research.backtests.strategies.manifest import load_manifest

    path = repo_root() / POOL_ROOT / strategy_id / "manifest.yaml"
    return load_manifest(path).thesis if path.exists() else None


def review_report(manifest, run_id: str, store: StageStore, *, out_dir: Path) -> Path:
    from alpha_research.research_pack.report import (
        FINGERPRINT_TAG,
        _f,
        _pct,
        _save_png,
        thesis_section,
    )
    from alpha_research.review.book_rule import book_rule_lines
    from alpha_research.review.pipeline import drawdown_rule_lines

    def verdict_mark(row: Dict[str, Any], key: str) -> str:
        shown = "" if row.get("binding", True) else " (reported only)"  # G108
        return _f(row[key]) + shown

    book_rule = review_run_dir(run_id) / "book_rule.json"  # G108: a base book only
    rec = store.manifest()
    fp = rec["fingerprint"]
    b = store.get("04_eval", "battery")
    rep = store.get("05b_native", "replay")
    v = store.get("06_verdict", "verdict")
    costs = store.get("04_eval", "cost_sensitivity")["rows"]
    vec = store.get("05_portfolio", "vectorized_returns")
    nat = store.get("05b_native", "native_returns_design")
    w = store.get("03_scores", "target_weights")

    assets = out_dir / "report_assets"
    assets.mkdir(parents=True, exist_ok=True)
    for old in assets.glob("*.png"):
        if not old.name.startswith("exploration_"):  # the addendum's own figures stay
            old.unlink()
    figs = {
        "books": plots.fig_books(
            {"vectorized": vec, f"native ${rep['design_capital']:,.0f}": nat},
            title="Vectorized vs native replay (growth of $1)",
        ),
        "drawdown": plots.fig_drawdowns({"native (primary)": nat}),
        "weights": plots.fig_lines(w.dropna(how="all"), "Target weights", max_lines=10),
    }
    for stem, fig in figs.items():
        _save_png(fig, assets / f"{stem}.png")
        plt.close(fig)

    caps = rep["capitals"]
    cap_keys = list(caps)
    trial = v["trial"]
    g = v["gates"]

    def metric_row(label: str, key: str, fmt) -> str:
        return (
            f"| {label} | "
            + " | ".join(fmt(caps[c].get(key)) for c in cap_keys)
            + f" | {fmt(rep['vectorized'].get(key))} |"
        )

    lines = [
        FINGERPRINT_TAG.format(
            id=fp["id"],
            spec=(rec.get("spec_hash") or "")[:12],
            clock=rec["research_clock"],
        ),
        f"# {manifest.strategy_id} — formal review `{run_id}`: **{v['verdict']}**",
        "",
        *markdown_from_run(review_run_dir(run_id)),  # DX93: raw Sharpe against cash
        f"Gates alone: **{v['gate_verdict']}** · research end {rec['research_clock']} · recorded by "
        f"`{rec['provenance']}` · fingerprint `{fp['id']}`",
        "",
        f"> {rec.get('note', '')}",
        "",
        "Replay every number below with [`notebook.ipynb`](notebook.ipynb); the manifest as the "
        "run saw it: [`manifest_snapshot.yaml`](manifest_snapshot.yaml).",
        "",
        "## Strategy",
        "",
        (getattr(manifest, "description", "") or manifest.name or "—").strip(),
        "",
        "## Thesis",
        "",
        "As stated in the pool manifest (DX16; the thesis is outside the spec hash, so a "
        "run recorded before it was written still answers to it).",
        "",
        thesis_section(_current_thesis(manifest.strategy_id), out_dir),
        "",
        "| | |",
        "|---|---|",
        f"| runner | `{manifest.entrypoint}` |",
        f"| universe | {', '.join(manifest.universe)} |",
        f"| rebalance / execution | {manifest.rebalance.frequency} / {rep['fills']} |",
        f"| costs | {rep['cost_model']} + {rep['slippage_or_commission_bps']:g} bps · band "
        f"{_pct(rep['band'])} ({rep['band_source']}) |",
        f"| n_trials | declared {trial.get('n_trials_declared')} · effective {trial.get('n_trials_effective')} |",
        f"| spec hash | `{(rec.get('spec_hash') or '')[:12]}` |",
        "",
        "## Verdict",
        "",
        "| gate | value | threshold | passed |",
        "|---|---|---|---|",
        *[
            f"| {k} | {_f(x['value'])} | {_f(x.get('threshold'))} | {verdict_mark(x, 'passed')} |"
            for k, x in g["gates"].items()
        ],
        *(
            book_rule_lines(
                json.loads(book_rule.read_text()),
                _read(review_run_dir(run_id), "gates.json")["gates"],
            )
            if book_rule.exists()
            else []
        ),
        "",
        "| kill threshold | value | threshold | breached |",
        "|---|---|---|---|",
        *[
            f"| {k} | {_f(x['value'])} | {_f(x.get('threshold'))} | {verdict_mark(x, 'breached')} |"
            for k, x in g["kills"].items()
        ],
        # UP-26: how a later rule set judged the drawdown (nothing under rule set 1)
        *drawdown_rule_lines(g["kills"].get("max_drawdown") or {}),
        "",
        f"Compliance: {'all traded instruments tradable' if v['compliance_passed'] else 'see the run'}"
        + (
            f" · forced: {'; '.join(v['forced_reasons'])}"
            if v["forced_reasons"]
            else ""
        )
        + ".",
        "",
        "## Headline numbers",
        "",
        "Primary stream = the native replay at design capital (D7).",
        "",
        "| | "
        + " | ".join(f"native ${float(c):,.0f}" for c in cap_keys)
        + " | vectorized |",
        "|---|" + "---|" * (len(cap_keys) + 1),
        metric_row("Sharpe", "sharpe_ratio", _f),
        metric_row("annual return", "annualized_return", _pct),
        metric_row("volatility", "volatility", _pct),
        metric_row("max drawdown", "max_drawdown", _pct),
        metric_row("annual turnover", "annual_turnover", lambda x: _f(x, 2)),
        metric_row("orders per year", "orders_per_year", lambda x: _f(x, 1)),
        metric_row("commission, bps/yr", "commission_bps_per_year", lambda x: _f(x, 1)),
        "",
        "![books](report_assets/books.png)",
        "",
        "![drawdown](report_assets/drawdown.png)",
        "",
        "## Rigor battery",
        "",
        "| PSR | DSR | Sharpe 95% CI | MinBTL (days) | days | walk-forward OOS Sharpe (mean) | positive segments |",
        "|---|---|---|---|---|---|---|",
        f"| {_f(b['psr'])} | {_f(b['dsr'])} | {_f(b['sharpe_ci_95'][0])} – {_f(b['sharpe_ci_95'][1])} | "
        f"{b['min_backtest_length_days']} | {b['n_days']} | {_f(b.get('walkforward_oos_sharpe_mean'))} | "
        f"{b.get('walkforward_positive_segments')}/{len(b.get('walkforward_segments') or [])} |",
        "",
        "| cost × | bps | Sharpe | annual return |",
        "|---|---|---|---|",
        *[
            f"| {r['cost_multiplier']:g} | {r['cost_bps']:g} | {_f(r['sharpe_ratio'])} | {_pct(r['annualized_return'])} |"
            for r in costs
        ],
        "",
        "![weights](report_assets/weights.png)",
        "",
        "## Reproduce",
        "",
        "```bash",
        f"jupyter lab {POOL_ROOT.as_posix()}/{manifest.strategy_id}/runs/{run_id}/notebook.ipynb",
        f"python -m alpha_research.research_pack check {POOL_ROOT.as_posix()}/{manifest.strategy_id}/manifest.yaml --run {run_id}",
        "```",
        "",
    ]
    out = out_dir / "report.md"
    out.write_text("\n".join(lines))
    return out


def recorded_runs(strategy_id: str) -> List[str]:
    """Run ids of this strategy's recorded reviews that carry a native replay."""
    from alpha_research.backtests.run_manager import DEFAULT_RUN_ROOT

    out = []
    for run in sorted(Path(DEFAULT_RUN_ROOT).glob("*/manifest_snapshot.yaml")):
        text = run.read_text()
        if (
            f"strategy_id: {strategy_id}" in text
            and (run.parent / "replay.json").exists()
        ):
            out.append(run.parent.name)
    return out


def legacy_runs(strategy_id: str) -> List[str]:
    """Recorded runs from before the native replay: not replayable by today's pipeline."""
    from alpha_research.backtests.run_manager import DEFAULT_RUN_ROOT

    return [
        run.parent.name
        for run in sorted(Path(DEFAULT_RUN_ROOT).glob("*/manifest_snapshot.yaml"))
        if f"strategy_id: {strategy_id}" in run.read_text()
        and not (run.parent / "replay.json").exists()
    ]


def build_review(
    run_id: str,
    *,
    execute: bool = True,
    rebuild_stages: bool = False,
    regime_loader=None,
) -> Dict[str, Any]:
    from alpha_research.backtests.strategies.manifest import load_manifest
    from alpha_research.research_pack import notebook as nbk

    run = review_run_dir(run_id)
    manifest = load_manifest(run / "manifest_snapshot.yaml")
    store = StageStore(run)
    if rebuild_stages or not (store.dir / "manifest.json").exists():
        r = replay_review(run_id, manifest)
        problems = verify_review(r)
        if problems:
            raise ReviewReplayMismatch(f"{run_id}: " + " · ".join(problems))
        then = _read(run, "replay.json")
        extra = sorted(set(r.replay["capitals"]) - set(then["capitals"]))
        band_note = (
            f"; the run's band {then['band']:g} came from {then['band_source']}, today's "
            f"{r.replay['band']:g} from {r.replay['band_source']} (same value)"
            if then.get("band_source") != r.replay.get("band_source")
            and then.get("band") == r.replay.get("band")
            else ""
        )
        write_review_stages(
            r,
            provenance="review-replay",
            note="stages rebuilt by replay; data hashes, effective weights, primary returns, "
            "stats battery, replay capitals and every gate matched the recorded run"
            + (
                f"; capital(s) {', '.join(extra)} were not in the run (first_live added later) "
                "and are replay-only"
                if extra
                else ""
            )
            + band_note,
        )
    rec = store.manifest()
    out_dir = pack_dir(manifest.strategy_id, run_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(run / "manifest_snapshot.yaml", out_dir / "manifest_snapshot.yaml")
    snapshot_rel = f"{POOL_ROOT.as_posix()}/{manifest.strategy_id}/runs/{run_id}/manifest_snapshot.yaml"
    nb = review_notebook(snapshot_rel, run_id, manifest, rec)
    executed = nbk.execute(nb) if execute else None
    paths = nbk.write(nbk.clean(nb), executed, spec_dir=out_dir, run_dir=run)
    from alpha_research.research_pack.build import pack_failtest

    pool_manifest = repo_root() / POOL_ROOT / manifest.strategy_id / "manifest.yaml"
    failtest = pack_failtest(
        pool_manifest,
        _current_thesis(manifest.strategy_id),
        run=run_id,
        regime_loader=regime_loader,
    )
    report = review_report(manifest, run_id, store, out_dir=out_dir)
    return {
        "signal_id": f"{manifest.strategy_id}@{run_id}",
        "fingerprint": rec["fingerprint"]["id"],
        "provenance": rec["provenance"],
        "notebook": str(paths["clean"].relative_to(repo_root())),
        "report": str(report.relative_to(repo_root())),
        "failtest": failtest is not None,
        "executed": execute,
    }


def check_review(run_id: str) -> Dict[str, Any]:
    from alpha_research.backtests.strategies.manifest import load_manifest
    from alpha_research.research_pack.check import pack_problems, thesis_problems

    run = review_run_dir(run_id)
    manifest = load_manifest(run / "manifest_snapshot.yaml")
    store = StageStore(run)
    try:
        rec = store.manifest()
    except FileNotFoundError:
        return {"ok": False, "problems": [f"no saved stages for run {run_id}"]}
    fp = rec["fingerprint"]["id"]
    out_dir = pack_dir(manifest.strategy_id, run_id)
    problems = pack_problems(out_dir, store, fp)
    problems += thesis_problems(out_dir, _current_thesis(manifest.strategy_id), fp)
    snap = out_dir / "manifest_snapshot.yaml"
    if (
        not snap.exists()
        or snap.read_bytes() != (run / "manifest_snapshot.yaml").read_bytes()
    ):
        problems.append("manifest_snapshot.yaml missing or differs from the run's")
    recorded = _read(run, "gates.json")
    saved = store.get("06_verdict", "verdict")
    if saved["verdict"] != recorded["verdict"]:
        problems.append(
            f"stages verdict {saved['verdict']} != run {recorded['verdict']}"
        )
    return {
        "ok": not problems,
        "signal_id": f"{manifest.strategy_id}@{run_id}",
        "fingerprint": fp,
        "verdict": saved["verdict"],
        "provenance": rec["provenance"],
        "problems": problems,
    }


__all__ = [
    "ReviewReplay",
    "ReviewReplayMismatch",
    "build_review",
    "check_review",
    "legacy_runs",
    "pack_dir",
    "recorded_runs",
    "replay_review",
    "review_notebook",
    "review_report",
    "review_run_dir",
    "verify_review",
    "write_review_stages",
]
