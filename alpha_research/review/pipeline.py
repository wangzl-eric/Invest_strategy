"""One-call review pipeline: manifest -> rigor battery -> artifacts -> pool.

``run_review`` is the single supported path from a strategy manifest to a
strategy-pool entry. Data loaders are injectable so the full pipeline runs
offline in tests; the defaults read the verified lake through the research
facade ``quant_data.research`` (no network; PIT; refused unless signed off).

Artifact set per run (under ``data/backtest_runs/<run_id>/``):

    config.yaml             frozen run config (RunManager)
    manifest_snapshot.yaml  manifest as reviewed
    qc_report.json          data QC preflight
    metrics.json            primary backtest metrics (RunManager)
    daily_returns.parquet   net daily returns
    equity_curve.parquet    equity curve
    replay.json             executable replay: design + first-live capital, gap vs the
                            vectorized engine, band, granularity report (WP-3.2)
    replay_trades.parquet / replay_positions.parquet  fills and share holdings at design capital
    stats_battery.json      PSR/DSR/MinBTL/CI/segments/regime stats
    performance.json        comprehensive return/risk suite (Sortino/Calmar/CAGR/VaR/
                            CVaR/tail ratio/monthly+yearly tables/alpha-beta vs benchmark)
    engine_reconciliation.json  vectorized vs independent reference-loop cross-check
    diagnostics.json        never-a-trial placebo (weights rotated in time) + named crisis
                            windows (UP-23, DX43); the crisis table is also in performance.json
    sensitivity.json        cost (1x/2x/3x) and parameter (+/-20/40%) grids
    correlations.json       pairwise correlation vs active pool strategies
    gates.json              promotion-gate evaluation
    verdict.md              human-readable verdict summary
    review.json / review.md / quantstats_report.html  (reporting layer)
    weights.parquet / prices.parquet / benchmarks.parquet  support frames for the
                            professional report (effective weights, universe prices, benchmark level)
    timings.json            per-stage wall-clock seconds and how the reruns ran (WP-3.3)
    report.md + charts/     auto-generated chart-embedded report (deliverable artifact 02;
                            re-render into a strategy folder with `review report <run_id>`)
    03_PROFESSIONAL_REPORT.md + charts_pro/  presentation-grade report (deliverable artifact 03;
                            re-render with `review report-pro <run_id> --out <folder>`)
"""

from __future__ import annotations

import hashlib
import logging
import multiprocessing
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from time import perf_counter
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from alpha_research.backtests.costs.ibkr import COST_MODELS, IBKRFixedCost
from alpha_research.backtests.reporting.performance import (
    compute_performance_metrics,
    performance_headline,
)
from alpha_research.backtests.reporting.professional_report import (
    render_professional_report,
)
from alpha_research.backtests.reporting.report import render_backtest_report
from alpha_research.backtests.reporting.review import (
    ReviewConfig,
    build_review_bundle_from_run,
)
from alpha_research.backtests.run_manager import DEFAULT_RUN_ROOT, RunManager
from alpha_research.backtests.stats import (
    correlation_with_existing,
    deflated_sharpe_ratio,
    minimum_backtest_length,
    probabilistic_sharpe_ratio,
    regime_conditional_sharpe,
    sharpe_confidence_interval,
    walk_forward_split,
)
from alpha_research.backtests.stats.spanning import spanning_alpha
from alpha_research.backtests.strategies.manifest import (
    ExecutionConvention,
    StrategyManifest,
    load_manifest,
)
from alpha_research.factory.config import (
    FactoryConfig,
    ReviewRules,
    load_factory_config,
)
from alpha_research.factory.universe import require_current_universe
from alpha_research.pool.registry import PoolRegistry
from alpha_research.quant_data.qc import run_price_qc
from alpha_research.review.diagnostics import load_extra_prices, review_diagnostics
from alpha_research.review.drawdown import drawdown_input, relative_drawdown_kill
from alpha_research.review.engine import (
    BacktestResult,
    equal_weight_baseline,
    run_weights_backtest,
)
from alpha_research.review.frame_attrs import shared_attrs
from alpha_research.review.ledger import (
    TrialLedger,
    derive_hypothesis_id,
    manifest_spec_hash,
)
from alpha_research.review.main_table import (
    MAIN_TABLE_TICKERS,
    review_main_table,
    review_raw_sharpe,
)
from alpha_research.review.replay import run_futures_replays, run_replays
from alpha_research.review.timing import StageTimer
from alpha_research.review.validation import reconcile_reference_loop
from core.universe import (
    HOLD_RULE_IN_ENGINE,
    UNIVERSE_RULES_V1,
    TradableRegistry,
    UniverseRules,
)

logger = logging.getLogger(__name__)

COST_MULTIPLIERS = (1.0, 2.0, 3.0)
PARAM_SCALES = (0.6, 0.8, 1.2, 1.4)
# Later segments under a fixed rule (fields named walk-forward): leave out a first stretch,
# then measure this many non-overlapping segments after it. Nothing is fitted in between.
N_WALKFORWARD_WINDOWS = 6
WALKFORWARD_ANCHOR_FRAC = 0.4
# Parameter reruns move to worker processes only when the remaining serial work is
# estimated above this: spawning workers costs ~4 s (they re-import the stack), so
# on today's runners (0.2 s a rerun) serial is faster.
PARALLEL_MIN_SECONDS = 8.0
MAX_AUTO_WORKERS = 4

PriceLoader = Callable[[List[str], str, str], pd.DataFrame]
MacroLoader = Callable[[List[str], str, str, pd.DatetimeIndex], Dict[str, pd.Series]]


# ---------------------------------------------------------------------------
# Default data loaders: the research facade (read-only lake, no network)
# ---------------------------------------------------------------------------


class MissingLakeDataError(RuntimeError):
    """A review asked for ids the verified lake does not hold."""


def default_price_loader(tickers: List[str], start: str, end: str) -> pd.DataFrame:
    """Wide total-return price frame from the verified ETF lake.

    ``close`` is the forward total-return index (dividends reinvested), so
    returns are total returns; ``attrs["open"]`` is the open on the same basis
    (``open * tr_index / close``) for t+1-open fills. Every ticker must be in
    the lake — reviews never fall back to the network.
    """
    from alpha_research.quant_data import research

    bars = research.load("etf_bars", tickers, start, end, research_clock=end)
    if bars.attrs["missing"]:
        raise MissingLakeDataError(
            f"not in the verified ETF lake: {bars.attrs['missing']}. Add them to "
            "config/universe/etf_lake.yaml, ingest (python -m "
            "alpha_research.quant_data.pipelines.ingest_etf_bars --symbols ...) "
            "and sign off, or pass price_loader= for an offline fixture."
        )
    tr = research.wide(bars, "tr_index")
    close = research.wide(bars, "close")
    opens = research.wide(bars, "open") * tr / close
    wide = tr
    wide.attrs = shared_attrs(
        {
            "open": opens,
            # Lets QC tell genuine late inception from a truncated history.
            "inception": research.etf_inception(list(wide.columns)),
            "verification": bars.attrs["verification"],
        }
    )
    return wide


#: the signed-off 15-root CME chain (UP-6); a root's own chain comes from its spec
#: (``ContractSpec.chain_dataset``: ``cme`` or the 2026-12 extension ``cme_ext``)
FUTURES_CHAIN = "databento/futures_chain/cme/1d"
#: the CME continuous series starts here (the chain's first session)
FUTURES_CHAIN_START = "2010-01-01"


def default_futures_loader(roots: List[str], start: str, end: str) -> pd.DataFrame:
    """Wide futures returns index from the verified CME chain (UP-6, DX40).

    Each column is ``(1 + r).cumprod()`` of the daily return of the contract held
    overnight (``futures.returns.continuous_returns``) — never a back-adjusted level —
    starting at 1.0 on the root's first settle and flat on a session it did not settle.
    The index is the trading session, not the settle's publication day (G111): one row a
    session, so a fill at settle *t+1* is the next session's settle and an ETF input joins
    on its own date.
    The review reads the CME continuous series only (no EIA splice): the replay needs the
    contract held each day, which the EIA nearby history does not name.
    ``attrs["futures"]`` holds the ``ContinuousSeries`` per root for the replay.
    """
    from alpha_research.quant_data import research
    from alpha_research.quant_data.futures.continuous import continuous
    from alpha_research.quant_data.futures.spec import get_spec

    chains = sorted({get_spec(r).chain_dataset for r in roots} or {FUTURES_CHAIN})
    used, _ = research.check_verified(chains)
    lo = max(pd.Timestamp(start), pd.Timestamp(FUTURES_CHAIN_START))
    series = {r: continuous(r, lo, end) for r in roots}
    return futures_returns_index(series, verification=[v.id for v in used])


def futures_returns_index(
    series: Dict[str, Any], verification: Optional[List[str]] = None
) -> pd.DataFrame:
    """``session x root`` returns index of ``{root: ContinuousSeries}`` (see the loader)."""
    from alpha_research.quant_data.futures.continuous import by_session
    from alpha_research.quant_data.futures.returns import continuous_returns

    series = {root: by_session(cs) for root, cs in series.items()}
    cols = {}
    for root, cs in series.items():
        ret = continuous_returns(cs)
        cols[root] = (1.0 + ret.fillna(0.0)).cumprod()
    wide = pd.DataFrame(cols).sort_index()
    wide.index = pd.DatetimeIndex(wide.index)
    wide = wide.ffill()  # flat on a session the root did not settle; NaN before it
    inception = {
        r: wide[r].first_valid_index() for r in wide.columns if wide[r].notna().any()
    }
    wide.attrs = shared_attrs(
        {
            "futures": series,
            "inception": inception,
            "verification": list(verification or []),
        }
    )
    return wide


def check_futures_review(manifest: StrategyManifest) -> None:
    """A futures manifest the review can run: a futures-only book filled at settle t+1.

    Raises ``ValueError`` for a mixed book (ETFs and futures in one universe), any
    convention other than ``t+1_close`` (DX40: decide on settle t, fill at settle t+1),
    a root with no CME chain (``EIA_ONLY``; empty since the 2026-12 extension holds HO
    and RB) or a
    ``benchmark_portfolio`` (its replay is ETF-only).
    """
    roots = list(manifest.futures_roots)
    if not roots:
        return
    from alpha_research.quant_data.futures.returns import EIA_ONLY

    problems = []
    others = [t for t in manifest.universe if t not in roots]
    if others:
        problems.append(f"the universe mixes ETFs with futures roots: {others}")
    if manifest.rebalance.execution_convention is not ExecutionConvention.T1_CLOSE:
        problems.append(
            "futures fill at settle t+1 (DX40): set rebalance.execution_convention "
            "to t+1_close"
        )
    eia_only = [r for r in roots if r in EIA_ONLY]
    if eia_only:
        problems.append(f"no CME chain to replay for {eia_only} (EIA history only)")
    if manifest.benchmark_portfolio:
        problems.append("benchmark_portfolio is not supported on a futures book yet")
    if problems:
        raise ValueError(
            f"{manifest.strategy_id}: futures review refused — " + "; ".join(problems)
        )


def _futures_engine_kwargs(
    manifest: StrategyManifest,
    prices: pd.DataFrame,
    cash_kw: Dict[str, Any],
) -> Callable[[float], Dict[str, Any]]:
    """Engine kwargs factory of a futures book: margined columns, per-contract costs.

    Costs use the terms of the contract the replay trades (the micro where there is
    one), so the screen and the replay charge the same fee and slippage.
    """
    from alpha_research.backtests.costs.ibkr import FuturesContractCost
    from alpha_research.backtests.native.futures import MICRO_OF, FuturesTerms

    roots = list(manifest.futures_roots)
    series = prices.attrs["futures"]
    settles = pd.DataFrame({r: series[r].series["unadjusted"] for r in roots})
    terms = {r: FuturesTerms.from_spec(MICRO_OF.get(r, r), priced_as=r) for r in roots}
    bps = manifest.cost_model.bps
    shift = ExecutionConvention.T1_CLOSE.shift_bars

    def build(mult: float) -> Dict[str, Any]:
        return {
            "shift_bars": shift,
            "cost_bps": bps * mult,
            "open_prices": None,
            "margined": roots,
            "cost_fn": FuturesContractCost(
                settles=settles, terms=terms, slippage_bps=bps, scale=mult
            ),
            **cash_kw,
        }

    build.cost_model = "futures_per_contract"  # type: ignore[attr-defined]
    build.hold_days = None  # type: ignore[attr-defined]
    return build


def default_macro_loader(
    series_ids: List[str], start: str, end: str, index: pd.DatetimeIndex
) -> Dict[str, pd.Series]:
    """PIT macro series from the verified FRED lake, as-of aligned to ``index``."""
    from alpha_research.quant_data import research
    from alpha_research.quant_data.pit import as_of_series

    if not series_ids:
        return {}
    raw = research.load("fred", series_ids, start, end, research_clock=end)
    if raw.empty:
        return {}
    raw = raw.rename(columns={"id": "series_id"})
    out = {}
    for sid in series_ids:
        s = as_of_series(raw, sid, index)
        s.attrs["verification"] = raw.attrs["verification"]
        out[sid] = s
    return out


# ---------------------------------------------------------------------------
# Battery pieces
# ---------------------------------------------------------------------------


def _stats_battery(
    returns: pd.Series,
    manifest: StrategyManifest,
    sharpe: float,
    *,
    n_trials_effective: Optional[int] = None,
    config: Optional[FactoryConfig] = None,
) -> Dict[str, Any]:
    # DSR/MinBTL deflate by the *effective* trial count from the ledger
    # (across spec versions and researchers); the manifest value is only a
    # floor. Falls back to the manifest when the ledger is unavailable.
    n_trials = int(n_trials_effective or manifest.n_trials)
    arr = returns.to_numpy(dtype=float)
    psr = float(probabilistic_sharpe_ratio(arr, benchmark_sharpe=0.0))
    dsr = float(deflated_sharpe_ratio(arr, n_trials=n_trials))
    try:
        ci_low, _, ci_high = sharpe_confidence_interval(arr)
    except Exception:
        ci_low, ci_high = float("nan"), float("nan")
    # The length gate's confidence: 95% for every book under rule sets 1 and 2, the evidence
    # tier's own DSR level under a set that says so (G124, DX131).
    config = config or load_factory_config()
    rules = config.review_rules(int(getattr(manifest, "gate_rules", 1) or 1))
    by_tier = rules.min_length_confidence == "evidence_tier"
    confidence = config.min_dsr(manifest.evidence_tier) if by_tier else 0.95
    min_len = int(
        minimum_backtest_length(sharpe, n_trials=n_trials, confidence=confidence)
    )

    # Consistency over later segments. The first stretch is left out
    # (lookback-starved early bars are not representative), then the
    # non-overlapping segments after it are measured. The rule and its parameters
    # are the same throughout and may have been chosen with all of this history known, so
    # this is not an out-of-sample test: it shows stability over time (look-ahead
    # is controlled upstream by the execution-convention shift + PIT macro).
    def _seg_sharpe(seg: pd.Series) -> float:
        return float(seg.mean() / seg.std() * np.sqrt(252)) if seg.std() > 0 else 0.0

    n = len(returns)
    anchor = max(int(n * WALKFORWARD_ANCHOR_FRAC), 1)
    test_window = max((n - anchor) // N_WALKFORWARD_WINDOWS, 1)
    splits = walk_forward_split(
        returns.index,
        train_window=anchor,
        test_window=test_window,
        step=test_window,
        expanding=True,
    )
    segments = [
        {
            "segment": i + 1,
            "start": str(returns.index[test_idx[0]].date()),
            "end": str(returns.index[test_idx[-1]].date()),
            "sharpe": _seg_sharpe(returns.iloc[test_idx]),
            "n_days": int(len(test_idx)),
            "train_days": int(len(train_idx)),
        }
        for i, (train_idx, test_idx) in enumerate(splits)
    ]
    # Fallback for samples too short to form ≥2 OOS windows: report the full
    # sample as a single window so downstream consumers still get a value.
    if len(segments) < 2:
        segments = [
            {
                "segment": 1,
                "start": str(returns.index.min().date()),
                "end": str(returns.index.max().date()),
                "sharpe": _seg_sharpe(returns),
                "n_days": int(n),
                "train_days": 0,
            }
        ]
        wf_method = "full_sample_fallback"
    else:
        wf_method = "expanding_oos"
    positive_segments = sum(1 for s in segments if s["sharpe"] > 0)
    wf_oos_sharpe_mean = float(np.mean([s["sharpe"] for s in segments]))

    # Regime-conditional Sharpe: trailing-63d realized-vol terciles of the
    # strategy's own returns (no external data dependency).
    try:
        trailing_vol = returns.rolling(63).std() * np.sqrt(252)
        labels = pd.qcut(
            trailing_vol,
            3,
            labels=["low_vol", "mid_vol", "high_vol"],
            duplicates="drop",
        )
        labels = labels[labels.notna()].astype(str)
        regime = regime_conditional_sharpe(returns, labels)
    except Exception:  # near-constant vol (synthetic/short samples)
        regime = {}

    return {
        "psr": psr,
        "dsr": dsr,
        "n_trials_declared": manifest.n_trials,
        "n_trials_effective": n_trials,
        "sharpe_ci_95": [float(ci_low), float(ci_high)],
        "min_backtest_length_days": min_len,
        **({"min_backtest_length_confidence": confidence} if by_tier else {}),
        "n_days": int(len(returns)),
        "minbtl_satisfied": bool(len(returns) >= min_len),
        "walkforward_segments": segments,
        "walkforward_positive_segments": positive_segments,
        "walkforward_method": wf_method,
        "walkforward_oos_sharpe_mean": wf_oos_sharpe_mean,
        "walkforward_oos_start": segments[0]["start"],
        "walkforward_oos_end": segments[-1]["end"],
        "regime_conditional_sharpe": {str(k): float(v) for k, v in regime.items()},
    }


def _engine_kwargs(
    manifest: StrategyManifest,
    config: FactoryConfig,
    shift: int,
    cash_kw: Dict[str, Any],
    open_px: Optional[pd.DataFrame],
    hold_days: Optional[Dict[str, int]] = None,
) -> Callable[[float], Dict[str, Any]]:
    """Engine kwargs factory: cost model at a multiplier + cash leg + fills.

    ``manifest.cost_model.id`` (or the config default) picks the cost model;
    IBKR models size orders at the factory's design capital and use ``bps`` as
    half-spread slippage. ``hold_days`` (DX38 minimum hold) goes to every book the
    review builds; it names off-list ETFs, so it is never written to an artifact.
    """
    cost_id = manifest.cost_model.id or config.default_cost_model()
    bps = manifest.cost_model.bps
    if cost_id not in COST_MODELS:
        raise ValueError(
            f"unknown cost model '{cost_id}' (known: {sorted(COST_MODELS)})"
        )

    def build(mult: float) -> Dict[str, Any]:
        kw: Dict[str, Any] = {
            "shift_bars": shift,
            "cost_bps": bps * mult,
            "open_prices": open_px,
            **cash_kw,
        }
        if hold_days:
            kw["hold_days"] = dict(hold_days)
        fee = COST_MODELS[cost_id]
        if fee is not None:
            kw["cost_fn"] = IBKRFixedCost(
                nav=config.design_capital(), slippage_bps=bps, scale=mult, **fee
            )
        return kw

    build.cost_model = cost_id  # type: ignore[attr-defined]
    build.hold_days = dict(hold_days) if hold_days else None  # type: ignore[attr-defined]
    return build


def _ekw(
    engine_kw: Optional[Callable[[float], Dict[str, Any]]],
    manifest: StrategyManifest,
    mult: float,
) -> Dict[str, Any]:
    """Engine kwargs at a cost multiplier (legacy flat-bps default)."""
    if engine_kw is not None:
        return engine_kw(mult)
    return {
        "cost_bps": manifest.cost_model.bps * mult,
        "shift_bars": manifest.rebalance.execution_convention.shift_bars,
    }


def _cost_sensitivity(
    weights: pd.DataFrame,
    prices: pd.DataFrame,
    manifest: StrategyManifest,
    engine_kw: Optional[Callable[[float], Dict[str, Any]]] = None,
) -> List[Dict[str, float]]:
    rows = []
    for mult in COST_MULTIPLIERS:
        res = run_weights_backtest(
            weights,
            prices,
            **_ekw(engine_kw, manifest, mult),
        )
        rows.append(
            {
                "cost_multiplier": mult,
                "cost_bps": manifest.cost_model.bps * mult,
                "sharpe_ratio": res.metrics["sharpe_ratio"],
                "annualized_return": res.metrics["annualized_return"],
            }
        )
    return rows


def _param_rerun(task: Dict[str, Any]) -> Dict[str, Any]:
    """One parameter rerun (module-level so worker processes can run it)."""
    row = dict(task["row"])
    try:
        w = task["weights_fn"](task["prices"], task["macro"], task["params"])
        res = run_weights_backtest(w, task["prices"], **task["engine_kwargs"])
        row["sharpe_ratio"] = res.metrics["sharpe_ratio"]
    except Exception as exc:  # record, don't abort the battery
        row["error"] = str(exc)
    return row


def _run_reruns(
    tasks: List[Dict[str, Any]], workers: Optional[int]
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Run the reruns in order; returns ``(rows, how they ran)``.

    ``workers``: 1 = serial; n > 1 = n worker processes; None = auto, which times the
    first rerun and goes parallel only past ``PARALLEL_MIN_SECONDS``. The results are
    the same either way: a rerun is a pure function of its task.
    """
    if not tasks:
        return [], {"reruns": 0, "mode": "serial", "workers": 1}
    start = perf_counter()
    rows = [_param_rerun(tasks[0])] if workers is None else []
    pending = tasks[len(rows) :]
    n = workers
    if workers is None:
        estimate = (perf_counter() - start) * len(pending)
        n = 1
        if estimate > PARALLEL_MIN_SECONDS:
            n = min(MAX_AUTO_WORKERS, os.cpu_count() or 1)
    if n > 1 and pending:
        try:
            ctx = multiprocessing.get_context("spawn")  # fork is unsafe on macOS
            with ProcessPoolExecutor(n, mp_context=ctx) as pool:
                rows += list(pool.map(_param_rerun, pending))
            return rows, {"reruns": len(tasks), "mode": "processes", "workers": n}
        except Exception as exc:  # pickling or a broken pool: reruns still complete
            logger.warning("Parallel reruns failed, running serially: %s", exc)
    rows += [_param_rerun(t) for t in pending]
    return rows, {"reruns": len(tasks), "mode": "serial", "workers": 1}


def _param_sensitivity(
    weights_fn: Callable,
    prices: pd.DataFrame,
    macro: Optional[Dict[str, pd.Series]],
    manifest: StrategyManifest,
    engine_kw: Optional[Callable[[float], Dict[str, Any]]] = None,
    workers: Optional[int] = 1,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Re-run the strategy with each numeric param scaled +/-20% and +/-40%."""
    numeric_params = {
        k: v
        for k, v in manifest.params.items()
        if isinstance(v, (int, float)) and not isinstance(v, bool)
    }
    engine_kwargs = _ekw(engine_kw, manifest, 1.0)
    tasks: List[Dict[str, Any]] = []
    for pname, pval in numeric_params.items():
        for scale in PARAM_SCALES:
            scaled = type(pval)(pval * scale) if isinstance(pval, int) else pval * scale
            tasks.append(
                {
                    "row": {"param": pname, "scale": scale, "value": scaled},
                    "weights_fn": weights_fn,
                    "prices": prices,
                    "macro": macro,
                    "params": manifest.runner_params({pname: scaled}),
                    "engine_kwargs": engine_kwargs,
                }
            )
    return _run_reruns(tasks, workers)


def _pool_correlations(
    returns: pd.Series,
    strategy_id: str,
    run_manager: RunManager,
    pool: PoolRegistry,
) -> Dict[str, Any]:
    """Pairwise correlation of the candidate vs every active pool strategy."""
    existing: Dict[str, pd.Series] = {}
    try:
        entries = pool.list_entries(active_only=True)
    except Exception as exc:
        logger.warning("Pool unavailable for correlation check: %s", exc)
        return {"available": False, "error": str(exc)}

    if not entries.empty:
        for _, row in entries.iterrows():
            if row["strategy_id"] == strategy_id or not row["latest_run_id"]:
                continue
            other = run_manager.load_daily_returns(row["latest_run_id"])
            if other is not None and len(other) >= 60:
                existing[row["strategy_id"]] = other

    if not existing:
        return {
            "available": True,
            "n_existing": 0,
            "max_abs_correlation": None,
            "_streams": {},
        }

    corr = correlation_with_existing(returns, existing)
    new_corr = corr["new_strategy"].drop(labels=["new_strategy"], errors="ignore")
    new_corr = new_corr.dropna()
    return {
        "available": True,
        "n_existing": len(existing),
        "pairwise": {k: float(v) for k, v in new_corr.items()},
        "max_abs_correlation": float(new_corr.abs().max()) if len(new_corr) else None,
        "_streams": existing,  # stripped before saving; feeds the spanning regression
    }


def _evaluate_gates(
    manifest: StrategyManifest,
    battery: Dict[str, Any],
    cost_rows: List[Dict[str, float]],
    correlations: Dict[str, Any],
    metrics: Optional[Dict[str, float]] = None,
    config: Optional[FactoryConfig] = None,
    spanning: Optional[Dict[str, Any]] = None,
    paper: Optional[Dict[str, Any]] = None,
    drawdown: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Candidate->paper gates + kill thresholds, from factory_config.yaml.

    Gate thresholds are the config's, tightened (never loosened) by the
    manifest's promotion rules. Any kill threshold breach -> KILL; otherwise
    PASS when every gate passes, else REVISE. ``paper``: the DX43 kill input
    (``main_table.kill_input``); without it (replays of runs recorded before
    UP-22) the IS/OOS kill reads the walk-forward mean as it did then.

    The book is judged under the review rule set its manifest declares
    (``gate_rules``, UP-26). Set 1 is what it always was; under a later set the
    drawdown kill may read ``drawdown`` (``review_drawdown``: the book against its
    reference), and the result carries ``gate_rules``.
    """
    config = config or load_factory_config()
    rules = config.review_rules(int(getattr(manifest, "gate_rules", 1) or 1))
    thr = config.effective_gates(manifest.promotion_rules, manifest.evidence_tier)
    gates: Dict[str, Any] = {}

    gates["psr"] = {
        "value": battery["psr"],
        "threshold": thr["min_psr"],
        "passed": battery["psr"] >= thr["min_psr"],
    }
    gates["dsr"] = {
        "value": battery["dsr"],
        "threshold": thr["min_dsr"],
        "evidence_tier": manifest.evidence_tier,
        "passed": battery["dsr"] >= thr["min_dsr"],
    }
    gates["minbtl"] = {
        "value": battery["n_days"],
        "threshold": battery["min_backtest_length_days"],
        "passed": battery["minbtl_satisfied"],
    }
    if (
        "min_backtest_length_confidence" in battery
    ):  # a set that reads it by tier (G124)
        gates["minbtl"].update(
            confidence=battery["min_backtest_length_confidence"],
            evidence_tier=manifest.evidence_tier,
        )

    # Cost survival: Sharpe must stay positive at the survival multiplier.
    survival_rows = [
        r for r in cost_rows if r["cost_multiplier"] >= thr["cost_multiplier_survival"]
    ]
    survival_row = min(
        survival_rows, key=lambda r: r["cost_multiplier"], default=cost_rows[-1]
    )
    gates["cost_survival"] = {
        "value": survival_row["sharpe_ratio"],
        "at_multiplier": survival_row["cost_multiplier"],
        "threshold": 0.0,
        "passed": survival_row["sharpe_ratio"] > 0.0,
    }

    max_corr = correlations.get("max_abs_correlation")
    gates["correlation"] = {
        "value": max_corr,
        "threshold": thr["max_abs_correlation"],
        "passed": True if max_corr is None else max_corr <= thr["max_abs_correlation"],
        "note": "no active pool strategies to compare" if max_corr is None else "",
    }

    if spanning is not None:
        t_min = config.spanning_alpha_min_tstat()
        gates["spanning_alpha"] = {
            "value": spanning.get("alpha_tstat"),
            "threshold": t_min,
            "alpha_annual": spanning.get("alpha_annual"),
            "regressors": spanning.get("regressors", []),
            "passed": bool(
                spanning.get("available") and spanning["alpha_tstat"] >= t_min
            ),
            "note": "" if spanning.get("available") else spanning.get("reason", ""),
        }

    kills = _kill_checks(
        config.kill_thresholds(),
        battery,
        cost_rows,
        metrics or {},
        paper=paper,
        rules=rules,
        drawdown=drawdown,
    )
    all_passed = all(g["passed"] for g in gates.values())
    if any(k["breached"] for k in kills.values()):
        verdict = "KILL"
    else:
        verdict = "PASS" if all_passed else "REVISE"
    return {
        "gates": gates,
        "kills": kills,
        "all_passed": all_passed,
        "verdict": verdict,
        **({"gate_rules": rules.version} if rules.version > 1 else {}),
    }


def _spanning(
    excess: pd.Series,
    benchmark_returns: Optional[pd.Series],
    baseline: BacktestResult,
    pool_streams: Dict[str, pd.Series],
    rf_daily: Optional[pd.Series],
) -> Dict[str, Any]:
    """Alpha of the candidate's excess returns vs benchmark, EW baseline, pool."""
    rf = rf_daily if rf_daily is not None else pd.Series(0.0, index=excess.index)

    def _excess(r: pd.Series) -> pd.Series:
        return r - rf.reindex(r.index).fillna(0.0)

    regressors: Dict[str, pd.Series] = {
        "ew_baseline": baseline.excess_returns
        if baseline.excess_returns is not None
        else baseline.daily_returns
    }
    if benchmark_returns is not None:
        regressors["benchmark"] = _excess(benchmark_returns)
    for sid, stream in pool_streams.items():
        regressors[f"pool:{sid}"] = _excess(stream)
    return spanning_alpha(excess, regressors)


def _kill_checks(
    thresholds: Dict[str, float],
    battery: Dict[str, Any],
    cost_rows: List[Dict[str, float]],
    metrics: Dict[str, float],
    paper: Optional[Dict[str, Any]] = None,
    rules: Optional[ReviewRules] = None,
    drawdown: Optional[Dict[str, Any]] = None,
) -> Dict[str, Dict[str, Any]]:
    """Kill thresholds (factory_config gates.kill_thresholds); None = not measurable.

    IS/OOS (UP-22, DX43): validation Sharpe ÷ train Sharpe of the fixed split when
    ``paper`` is given (needs a positive train Sharpe); the old walk-forward ratio
    (OOS mean ÷ full Sharpe) is kept beside it as ``walkforward_ratio`` for one release.

    Max drawdown (UP-26, DX50): below the limit is a kill (rule set 1, and any book
    with a short position). Under ``relative_long_only`` a book that is never short is
    killed only when it is below the limit and lost more than ``max_excess_drawdown``
    beyond its reference since the same peak (``review.drawdown``).
    """
    kills: Dict[str, Dict[str, Any]] = {}
    sharpe = metrics.get("sharpe_ratio")
    if sharpe is not None and "standalone_sharpe_min" in thresholds:
        kills["standalone_sharpe"] = {
            "value": sharpe,
            "threshold": thresholds["standalone_sharpe_min"],
            "breached": sharpe < thresholds["standalone_sharpe_min"],
        }
    mdd = metrics.get("max_drawdown")
    if mdd is not None and "max_drawdown_limit" in thresholds:
        kills["max_drawdown"] = {
            "value": mdd,
            "threshold": thresholds["max_drawdown_limit"],
            "breached": mdd < thresholds["max_drawdown_limit"],
        }
        if rules is not None and rules.drawdown_rule == "relative_long_only":
            kills["max_drawdown"].update(
                relative_drawdown_kill(
                    mdd, thresholds["max_drawdown_limit"], rules, drawdown
                )
            )
    row3 = next((r for r in cost_rows if r["cost_multiplier"] == 3.0), None)
    if row3 is not None and "cost_3x_sharpe_min" in thresholds:
        kills["cost_3x_sharpe"] = {
            "value": row3["sharpe_ratio"],
            "threshold": thresholds["cost_3x_sharpe_min"],
            "breached": row3["sharpe_ratio"] < thresholds["cost_3x_sharpe_min"],
        }
    oos = battery.get("walkforward_oos_sharpe_mean")
    wf_ratio = (
        oos / sharpe
        if (sharpe is not None and sharpe > 0 and oos is not None)
        else None
    )
    if "is_oos_sharpe_ratio_min" in thresholds:
        thr = thresholds["is_oos_sharpe_ratio_min"]
        if paper is not None:
            ratio = paper.get("ratio")
            if ratio is not None:
                kills["is_oos_ratio"] = {
                    "value": ratio,
                    "threshold": thr,
                    "breached": ratio < thr,
                    "input": paper.get("input"),
                    "train_sharpe": paper.get("train_sharpe"),
                    "validation_sharpe": paper.get("validation_sharpe"),
                    "walkforward_ratio": wf_ratio,
                }
        elif wf_ratio is not None:
            kills["is_oos_ratio"] = {
                "value": wf_ratio,
                "threshold": thr,
                "breached": wf_ratio < thr,
            }
    return kills


def review_drawdown(
    manifest: StrategyManifest,
    config: FactoryConfig,
    weights: pd.DataFrame,
    primary: BacktestResult,
    baseline: BacktestResult,
    benchmark_returns: Optional[pd.Series],
) -> Optional[Dict[str, Any]]:
    """The drawdown kill's reference input under this manifest's rule set (UP-26).

    None under the absolute rule (rule set 1). Otherwise the book's net stream against
    the configured reference over the same days: the equal-weight baseline of its own
    universe (same engine, costs and rebalance) or the manifest benchmark, buy & hold.
    """
    rules = config.review_rules(int(getattr(manifest, "gate_rules", 1) or 1))
    limit = config.kill_thresholds().get("max_drawdown_limit")
    if rules.drawdown_rule != "relative_long_only" or limit is None:
        return None
    return drawdown_input(
        weights,
        primary.daily_returns,
        drawdown_reference_returns(rules, baseline, benchmark_returns),
        limit=limit,
        reference_name=rules.drawdown_reference,
    )


def drawdown_reference_returns(
    rules: ReviewRules,
    baseline: BacktestResult,
    benchmark_returns: Optional[pd.Series],
) -> Optional[pd.Series]:
    """The reference book's daily net returns for the relative drawdown rule."""
    if rules.drawdown_reference == "equal_weight_baseline":
        return baseline.daily_returns
    return benchmark_returns


def review_equal_weight(
    rules: ReviewRules,
    weights: pd.DataFrame,
    universe_prices: pd.DataFrame,
    rebalance: str,
    engine_kwargs: Dict[str, Any],
) -> BacktestResult:
    """The equal-weight comparison book of a review, under its rule set.

    Sets 1 to 4: a slot for every column of the universe over the whole price panel.
    Set 5 (DX195): only funds with a price at the rebalance share the money, over the
    strategy's own window: from the first weights its runner issues. A runner that issues
    zeros while it warms up starts both on that day; missing values start both later.
    """
    extra: Dict[str, Any] = {}
    if rules.equal_weight_baseline == "listed_only":
        issued = weights.index[weights.notna().any(axis=1)]
        extra = {"listed_only": True, "start": issued.min() if len(issued) else None}
    return equal_weight_baseline(
        universe_prices, rebalance=rebalance, **engine_kwargs, **extra
    )


def replay_drawdown(
    manifest: StrategyManifest,
    config: FactoryConfig,
    weights: pd.DataFrame,
    primary: BacktestResult,
    universe_prices: pd.DataFrame,
    prices: pd.DataFrame,
    engine_kw,
) -> Optional[Dict[str, Any]]:
    """``review_drawdown`` for a replay: rebuilds the baseline and benchmark as the run did."""
    rules = config.review_rules(int(getattr(manifest, "gate_rules", 1) or 1))
    if rules.drawdown_rule != "relative_long_only":
        return None
    baseline = review_equal_weight(
        rules,
        weights,
        universe_prices,
        manifest.rebalance.frequency,
        engine_kw(1.0),
    )
    benchmark_returns = None
    if manifest.benchmark and manifest.benchmark in prices.columns:
        benchmark_returns = (
            prices[manifest.benchmark].ffill().pct_change(fill_method=None).dropna()
        )
    return review_drawdown(
        manifest, config, weights, primary, baseline, benchmark_returns
    )


def drawdown_rule_lines(row: Dict[str, Any]) -> List[str]:
    """How the max-drawdown kill was judged, for a run under the relative rule (UP-26).

    Nothing for rule set 1 (the row carries no ``rule``).
    """
    if "rule" not in row:
        return []
    absolute = "below" if row.get("absolute_breached") else "not below"
    if row["rule"] != "relative_long_only":
        return [
            "",
            f"Max drawdown: the absolute rule decided ({row.get('note', '')}).",
        ]
    excess = row.get("excess_drawdown")
    excess_s = "n/a (never below the limit)" if excess is None else f"{excess:.3f}"
    return [
        "",
        f"Max drawdown is judged against `{row.get('reference')}` (long-only book): "
        f"{absolute} the absolute limit; excess drawdown {excess_s} vs a limit of "
        f"{row.get('max_excess_drawdown')} (a kill needs both). The reference's own max "
        f"drawdown over the same days: {row.get('reference_max_drawdown'):.3f}.",
    ]


def require_current_review_rules(
    manifest: StrategyManifest,
    config: FactoryConfig,
    *,
    is_new_spec: bool,
    registry: Optional[TradableRegistry] = None,
) -> None:
    """A spec never reviewed before is judged under the config's current rule set (UP-26).

    A spec with a recorded run keeps the rule set it declared (its hash would change
    otherwise), so its later runs, the final run included, are judged as pre-committed.
    """
    current = config.review_rules_version()
    if is_new_spec and manifest.gate_rules != current:
        raise ValueError(
            f"{manifest.strategy_id} declares review rule set {manifest.gate_rules}, but a "
            f"new spec is judged under rule set {current} (factory_config "
            f"gate_rules.review.current): set `gate_rules: {current}` in the manifest. An "
            "earlier rule set is for the runs of a spec first reviewed under it"
        )
    if is_new_spec:  # G184: and it trades the current universe
        futures = set(manifest.futures_roots)
        require_current_universe(
            manifest.strategy_id,
            manifest.universe_rules,
            config=config,
            etfs=[t for t in manifest.universe if t not in futures],
            futures=futures,
            frequency=manifest.rebalance.frequency,
            friction=manifest.friction,
            registry=registry,
        )


def _apply_embargo_check(
    gate_result: Dict[str, Any],
    daily_returns: pd.Series,
    battery: Dict[str, Any],
    embargo_start: Any,
) -> Dict[str, Any]:
    """Final run only: the embargo window must agree with the full sample.

    Its annualised Sharpe must have the full sample's sign and lie inside the
    full-sample bootstrap 95% CI. Exposes regime-fitting; it cannot validate
    Sharpe and does not claim to. A failure downgrades PASS to REVISE.
    """
    window = daily_returns[daily_returns.index > pd.Timestamp(embargo_start)]
    full = daily_returns
    sd_w, sd_f = window.std(), full.std()
    sr_w = (
        float(window.mean() / sd_w * np.sqrt(252))
        if len(window) > 20 and sd_w > 0
        else float("nan")
    )
    sr_f = float(full.mean() / sd_f * np.sqrt(252)) if sd_f > 0 else float("nan")
    lo, hi = (battery.get("sharpe_ci_95") or [float("nan"), float("nan")])[:2]
    passed = bool(
        np.isfinite(sr_w)
        and np.sign(sr_w) == np.sign(sr_f)
        and (not np.isfinite(lo) or lo <= sr_w <= hi)
    )
    gate_result["gates"]["embargo"] = {
        "value": sr_w,
        "threshold": f"sign({sr_f:.3f}) and within CI [{lo:.3f}, {hi:.3f}]",
        "window_start": str(embargo_start),
        "n_days": int(len(window)),
        "passed": passed,
    }
    if not passed and gate_result["verdict"] == "PASS":
        gate_result["verdict"] = "REVISE"
    gate_result["all_passed"] = gate_result["all_passed"] and passed
    return gate_result


def _frame_hash(obj: Any) -> str:
    """Content hash of a DataFrame/Series (every cell, index included)."""
    if obj is None:
        return ""
    hashed = pd.util.hash_pandas_object(obj, index=True).values
    return hashlib.sha256(hashed.tobytes()).hexdigest()


def _data_lineage(
    prices: pd.DataFrame,
    macro: Optional[Dict[str, pd.Series]],
    *,
    start: str,
    end: str,
    requested_end: str,
    final: bool,
    embargo_months: int,
    loaders: Any,
    execution: Optional[Dict[str, Any]] = None,
    exploratory_cutoff: Optional[str] = None,
) -> Dict[str, Any]:
    """What data this run saw: window, per-series coverage, content hashes."""
    series: Dict[str, Any] = {}
    for col in prices.columns:
        s = prices[col].dropna()
        series[str(col)] = {
            "kind": "price",
            "first": str(s.index.min().date()) if len(s) else None,
            "last": str(s.index.max().date()) if len(s) else None,
            "rows": int(len(s)),
            "sha256": _frame_hash(s),
        }
    for sid, s in (macro or {}).items():
        s = s.dropna() if s is not None else pd.Series(dtype=float)
        series[str(sid)] = {
            "kind": "macro",
            "first": str(s.index.min().date()) if len(s) else None,
            "last": str(s.index.max().date()) if len(s) else None,
            "rows": int(len(s)),
            "sha256": _frame_hash(s),
        }
    combined = hashlib.sha256(
        "|".join(f"{k}:{v['sha256']}" for k, v in sorted(series.items())).encode()
    ).hexdigest()
    return {
        "window": {
            "start": start,
            "research_end": end,
            "requested_end": requested_end,
            "final_run": final,
            "embargo_months": embargo_months,
            "exploratory_cutoff": exploratory_cutoff,
        },
        "execution": execution,
        "loaders": [getattr(fn, "__qualname__", repr(fn)) for fn in loaders],
        "verification": sorted(
            {
                vid
                for obj in [prices, *(macro or {}).values()]
                if obj is not None
                for vid in obj.attrs.get("verification", [])
            }
        ),
        "series": series,
        "data_hash": combined,
    }


class IterationCapError(RuntimeError):
    """The hypothesis version has used up its formal review runs (factory_config)."""


def _default_tradable_registry(
    rules: UniverseRules = UNIVERSE_RULES_V1,
) -> TradableRegistry:
    """The registry of a universe version (tests patch this to allow-all).

    Version 1: local compliance list ∩ core pool. Later versions: the core pool and what
    ``factory_config.yaml`` ``universe_rules`` adds to it (G184).
    """
    return TradableRegistry.load(rules=rules)


def review_registry(
    manifest: StrategyManifest,
    config: FactoryConfig,
    registry: Optional[TradableRegistry] = None,
) -> TradableRegistry:
    """The registry of the universe version the manifest declares (G184).

    A registry passed in must be of that version: a book is never checked against
    another universe than its own.
    """
    rules = config.universe_rules(int(getattr(manifest, "universe_rules", 1) or 1))
    if registry is None:
        return _default_tradable_registry(rules)
    if registry.rules.version != rules.version:
        raise ValueError(
            f"{manifest.strategy_id} declares universe version {rules.version}, the "
            f"registry passed in is version {registry.rules.version}"
        )
    return registry


def _apply_compliance(
    gate_result: Dict[str, Any],
    weights: pd.DataFrame,
    registry: TradableRegistry,
    manifest: Optional[StrategyManifest] = None,
) -> Dict[str, Any]:
    """Overlay the tradability check on the gate verdict.

    Only instruments the strategy actually trades (any non-zero weight) are
    checked; signal inputs never are. Non-tradable -> NON_TRADABLE; no local
    list -> PROVISIONAL (fail closed: the pool is not touched). An ETF off the
    exempt list with a minimum hold (DX38) -> PROVISIONAL until the engine
    enforces the hold (``core.universe.HOLD_RULE_IN_ENGINE``).

    Futures roots (``manifest.futures_roots``, UP-6) are checked by
    ``core.universe.derivative_status`` instead of the ETF list: a root with no
    status is NON_TRADABLE. A ``research_only`` book that passes its gates is
    labelled RESEARCH_ONLY; the pool keeps it at candidate (``pool.registry``).

    Under a later universe version (``registry.rules``, G184) the roots are checked
    against that version, and a book that is short an ETF is NON_TRADABLE.
    """
    rules = registry.rules
    traded = [c for c in weights.columns if weights[c].fillna(0.0).abs().gt(0).any()]
    futures = set(getattr(manifest, "futures_roots", None) or [])
    check = registry.check([t for t in traded if t not in futures])
    gate_result["compliance"] = check.to_dict()
    gate_result["gate_verdict"] = gate_result["verdict"]
    unknown_roots: List[str] = []
    if futures:
        status = {t: rules.derivative_status(t) for t in traded if t in futures}
        # under version 1 a signal_only root stays a research book, as it always was
        closed = ("unknown", "signal_only") if rules.version > 1 else ("unknown",)
        unknown_roots = sorted(t for t, v in status.items() if v in closed)
        gate_result["compliance"]["futures"] = status
        if unknown_roots:
            gate_result["compliance"]["not_tradable"] = sorted(
                set(gate_result["compliance"].get("not_tradable") or [])
                | set(unknown_roots)
            )
            if check.passed is not None:
                gate_result["compliance"]["passed"] = False
    short_etfs: List[str] = []
    if rules.version > 1:
        gate_result["compliance"]["universe_rules"] = rules.version
        if rules.etf_long_only:
            short_etfs = sorted(
                t
                for t in traded
                if t not in futures and weights[t].fillna(0.0).lt(-1e-12).any()
            )
            gate_result["compliance"]["short_etfs"] = short_etfs
            if short_etfs and check.passed is not None:
                gate_result["compliance"]["passed"] = False
    if check.passed is False or unknown_roots or short_etfs:
        gate_result["verdict"] = "NON_TRADABLE"
    elif check.passed is None:
        gate_result["verdict"] = "PROVISIONAL"
    elif check.hold_restricted and not HOLD_RULE_IN_ENGINE:
        gate_result["verdict"] = "PROVISIONAL"
    elif getattr(manifest, "research_only", False) and gate_result["verdict"] == "PASS":
        gate_result["verdict"] = "RESEARCH_ONLY"
    return gate_result


def _replay_line(replay: Dict[str, Any]) -> str:
    """One verdict bullet: what the numbers above are and what else was run."""
    design = f"{replay['design_capital']:.0f}"
    others = [
        f"USD {float(k):,.0f} Sharpe `{v['sharpe_ratio']:.3f}`"
        for k, v in replay["capitals"].items()
        if k != design
    ]
    band = f"band {replay['band']:.2%}"
    if replay.get("unit") == "contracts":  # futures replay: no no-trade band
        band = "no band"
    elif replay["band_source"] != "factory_config":
        band += " (provisional)"
    text = (
        f"- numbers above: executable replay at USD {replay['design_capital']:,.0f} "
        f"(whole {replay.get('unit', 'shares')}, fills {replay['fills']}, "
        f"{replay['cost_model']}, {band}); "
        f"vectorized Sharpe `{replay['vectorized']['sharpe_ratio']:.3f}`"
    )
    return text + "".join(f"; {o}" for o in others)


def _verdict_markdown(
    manifest: StrategyManifest,
    run_id: str,
    metrics: Dict[str, float],
    baseline_metrics: Dict[str, float],
    gate_result: Dict[str, Any],
    trial: Optional[Dict[str, Any]] = None,
    replay: Optional[Dict[str, Any]] = None,
) -> str:
    trial = trial or {}
    n_decl = trial.get("n_trials_declared", manifest.n_trials)
    n_eff = trial.get("n_trials_effective", manifest.n_trials)
    trials_note = f"`{n_eff}`" + (
        f" (manifest floor `{n_decl}`)" if n_eff != n_decl else ""
    )
    lines = [
        f"# Verdict: {manifest.strategy_id} — {gate_result['verdict']}",
        "",
        f"- run_id: `{run_id}`",
        f"- track: `{manifest.track.value}`",
        f"- hypothesis: `{trial.get('hypothesis_id', manifest.strategy_id)}` "
        f"(spec v{trial.get('version', 1)})",
        f"- sharpe (net, 1x costs): `{metrics['sharpe_ratio']:.3f}`",
        f"- equal-weight baseline sharpe: `{baseline_metrics['sharpe_ratio']:.3f}`",
        f"- max drawdown: `{metrics['max_drawdown']:.1%}`",
        f"- annual turnover: `{metrics['annual_turnover']:.1f}x`",
        f"- DSR n_trials (effective): {trials_note}",
        "",
        "## Gates (candidate → paper, pre-committed in manifest)",
        "",
        "| gate | value | threshold | passed |",
        "|------|-------|-----------|--------|",
    ]
    if replay is not None:
        lines.insert(
            lines.index("## Gates (candidate → paper, pre-committed in manifest)") - 1,
            _replay_line(replay),
        )
    compliance = gate_result.get("compliance")
    if compliance is not None:
        if compliance["passed"] is None:
            missing = (
                "core pool file"
                if compliance.get("universe_rules", 1) > 1
                else "local tradable list"
            )
            status = f"UNCHECKED — {missing} missing (verdict PROVISIONAL)"
        elif compliance["passed"] and compliance.get("hold_restricted"):
            n = len(compliance["hold_restricted"])
            status = f"tradable; {n} traded ETF(s) carry the DX38 minimum hold" + (
                ""
                if HOLD_RULE_IN_ENGINE
                else ", not yet enforced by the engine (verdict PROVISIONAL)"
            )
        elif compliance["passed"]:
            status = "all traded instruments tradable"
        else:
            status = "NOT TRADABLE: " + ", ".join(
                list(compliance["not_tradable"])
                + [f"{t} held short" for t in compliance.get("short_etfs") or []]
            )
        if compliance.get("universe_rules", 1) > 1:
            status += f" (universe version {compliance['universe_rules']})"
        lines.insert(
            lines.index("## Gates (candidate → paper, pre-committed in manifest)") - 1,
            f"- compliance: {status}",
        )
    for name, g in gate_result["gates"].items():
        value = g["value"]
        value_s = f"{value:.3f}" if isinstance(value, float) else str(value)
        at = f" (at {g['confidence']:.0%} confidence)" if "confidence" in g else ""
        lines.append(
            f"| {name} | {value_s} | {g['threshold']}{at} | "
            f"{'✅' if g['passed'] else '❌'} |"
        )
    kills = gate_result.get("kills") or {}
    if kills:
        lines += [
            "",
            "## Kill thresholds (factory_config — any breach = KILL)",
            "",
            "| check | value | threshold | breached |",
            "|-------|-------|-----------|----------|",
        ]
        for name, k in kills.items():
            lines.append(
                f"| {name} | {k['value']:.3f} | {k['threshold']} | "
                f"{'❌' if k['breached'] else '✅'} |"
            )
        lines += drawdown_rule_lines(kills.get("max_drawdown") or {})
    if gate_result.get("provisional_reason"):
        lines += ["", f"**PROVISIONAL:** {gate_result['provisional_reason']}"]
    lines += [
        "",
        "_PASS means the rigor gates are satisfied; promotion to paper remains "
        "a human decision (`python -m alpha_research.pool promote ...`)._",
        "",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def load_review_data(
    manifest: StrategyManifest,
    config: FactoryConfig,
    *,
    start: str,
    end: str,
    price_loader: PriceLoader,
    macro_loader: MacroLoader,
    futures_loader: Optional[PriceLoader] = None,
) -> Dict[str, Any]:
    """Step 1 of a review: prices (cut at the research clock), declared macro series and
    the daily risk-free rate (PIT, decimal per session). ``missing_inputs`` lists declared
    series that came back empty; the caller decides whether that is fatal.

    The manifest's ``futures_roots`` come from ``futures_loader`` (default: the CME chain,
    as a returns index; UP-6) and every other ticker from ``price_loader``; the frame's
    attrs are the futures loader's, plus ``verification`` from both."""
    price_tickers = list(manifest.universe)
    for extra in [
        manifest.benchmark,
        *manifest.signal_inputs,
        *(manifest.benchmark_portfolio or {}),
    ]:
        if extra and extra not in price_tickers:
            price_tickers.append(extra)
    roots = [t for t in price_tickers if t in set(manifest.futures_roots)]
    if roots:
        prices = _load_futures_book(
            roots,
            [t for t in price_tickers if t not in roots],
            start,
            end,
            price_loader=price_loader,
            futures_loader=futures_loader or default_futures_loader,
        )
    else:
        prices = price_loader(price_tickers, start, end)
    if prices is None or prices.empty:
        raise RuntimeError(f"price loader returned no data for {price_tickers}")
    # Hard research-clock cutoff, whatever the loader returned.
    attrs = shared_attrs(prices.attrs)  # whichever loader built the frame
    prices = prices.loc[: pd.Timestamp(end)]
    prices.attrs.update(attrs)

    macro_ids = [r.id for r in manifest.data_requirements if r.kind == "macro"]
    macro = macro_loader(macro_ids, start, end, prices.index) if macro_ids else None
    missing_inputs = [
        sid
        for sid in macro_ids
        if not macro or macro.get(sid) is None or macro[sid].dropna().empty
    ]
    # Risk-free rate (annual %, PIT) -> daily decimal: cash leg + excess returns.
    rf_id = config.risk_free_series()
    rf_raw = (macro or {}).get(rf_id)
    if rf_raw is None:
        rf_raw = (macro_loader([rf_id], start, end, prices.index) or {}).get(rf_id)
    if rf_raw is None or rf_raw.dropna().empty:
        missing_inputs.append(rf_id)
        rf_daily = None
    else:
        rf_daily = (rf_raw.reindex(prices.index).ffill() / 100.0 / 252.0).fillna(0.0)
    return {
        "prices": prices,
        "macro": macro,
        "rf_daily": rf_daily,
        "missing_inputs": missing_inputs,
    }


def _load_futures_book(
    roots: List[str],
    others: List[str],
    start: str,
    end: str,
    *,
    price_loader: PriceLoader,
    futures_loader: PriceLoader,
) -> pd.DataFrame:
    """Futures roots and any ETF inputs (benchmark, signal inputs) in one frame."""
    fut = futures_loader(roots, start, end)
    attrs = dict(fut.attrs)
    if not others:
        return fut
    etf = price_loader(others, start, end)
    verification = list(attrs.get("verification", [])) + list(
        etf.attrs.get("verification", [])
    )
    inception = {**(etf.attrs.get("inception") or {}), **attrs.get("inception", {})}
    fut = fut.copy()
    fut.attrs = {}
    etf = etf.copy()
    etf.attrs = {}
    wide = fut.join(etf, how="left")
    wide.attrs = shared_attrs(
        {**attrs, "inception": inception, "verification": verification}
    )
    return wide


def review_weights(
    manifest: StrategyManifest,
    prices: pd.DataFrame,
    macro: Optional[Dict[str, pd.Series]],
) -> Tuple[pd.DataFrame, pd.DataFrame, Any]:
    """Step 3a: the strategy's target weights (the contract), validated.

    Returns ``(weights, universe_prices, allocator_attrs)``; allocator diagnostics
    (WP-5.1) ride on the weights' attrs and are popped before anything copies them.
    """
    weights_fn = manifest.resolve_entrypoint()
    universe_prices = prices[[t for t in manifest.universe if t in prices.columns]]
    signal_cols = [t for t in manifest.signal_inputs if t in prices.columns]
    weights = weights_fn(
        prices[list(universe_prices.columns) + signal_cols]
        if signal_cols
        else universe_prices,
        macro,
        manifest.runner_params(),
    )
    allocator_attrs = weights.attrs.pop("allocator", None)
    _validate_weights(weights, manifest)
    return weights, universe_prices, allocator_attrs


def execution_setup(
    manifest: StrategyManifest,
    config: FactoryConfig,
    prices: pd.DataFrame,
    universe_prices: pd.DataFrame,
    cash_kw: Dict[str, Any],
    registry: Optional[TradableRegistry] = None,
) -> Tuple[int, str, Optional[pd.DataFrame], Callable[[float], Dict[str, Any]]]:
    """Step 3b: execution shift, fill prices and the engine kwargs factory.

    The minimum hold of ETFs off the exempt list (DX38) comes from ``registry``
    (default: the local list and the core pool, as the compliance check uses).
    """
    if manifest.futures_roots:  # UP-6, DX40: research-only futures book
        return (
            ExecutionConvention.T1_CLOSE.shift_bars,
            "t+1_close (decide on settle t, fill at settle t+1; DX40)",
            None,
            _futures_engine_kwargs(manifest, prices, cash_kw),
        )
    shift = manifest.rebalance.execution_convention.shift_bars
    execution_mode = manifest.rebalance.execution_convention.value
    open_px = None
    if manifest.rebalance.execution_convention is ExecutionConvention.T1_OPEN:
        opens = prices.attrs.get("open")
        if opens is not None and not opens.empty:
            open_px = opens.reindex(columns=universe_prices.columns)
            shift, execution_mode = 1, "t+1_open (MOO fills at open prices)"
        else:
            execution_mode = "t+1_open approximated by a 2-bar shift (no open prices)"
    registry = review_registry(manifest, config, registry)
    hold = registry.hold_map(universe_prices.columns)
    engine_kw = _engine_kwargs(manifest, config, shift, cash_kw, open_px, hold)
    return shift, execution_mode, open_px, engine_kw


def run_review(
    manifest_or_path: StrategyManifest | str | Path,
    *,
    output_dir: str = DEFAULT_RUN_ROOT,
    price_loader: Optional[PriceLoader] = None,
    macro_loader: Optional[MacroLoader] = None,
    pool: Optional[PoolRegistry] = None,
    ledger: Optional[TrialLedger] = None,
    force: bool = False,
    futures_loader: Optional[PriceLoader] = None,
    tearsheet: bool = True,
    register: bool = True,
    use_ledger: bool = True,
    tradable_registry: Optional[TradableRegistry] = None,
    factory_config: Optional[FactoryConfig] = None,
    over_cap_reason: Optional[str] = None,
    final: bool = False,
    sweep: bool = False,
    workers: Optional[int] = None,
) -> Dict[str, Any]:
    """Run the full rigor battery for one manifest and register the result.

    Args:
        manifest_or_path: A loaded ``StrategyManifest`` or a path to its YAML.
        output_dir: RunManager root for run artifacts.
        price_loader / macro_loader: Injectable data loaders (tests pass
            synthetic frames; defaults hit the local lake / APIs).
        futures_loader: Injectable loader of the manifest's ``futures_roots``
            (default ``default_futures_loader``: the CME chain, UP-6). A futures
            book is replayed in whole contracts (``run_futures_replays``).
        pool: Injectable ``PoolRegistry`` (tests pass one bound to an
            in-memory session).
        ledger: Injectable ``TrialLedger``. When omitted it shares the pool's
            session (so tests stay offline) or opens the application DB.
        force: Proceed past a failing data QC report.
        tearsheet: Generate the QuantStats HTML report.
        register: Register/refresh the pool entry and attach the run.
        use_ledger: Compute the effective ``n_trials`` from the global trial
            ledger and append a trial row. The manifest ``n_trials`` is a floor;
            the ledger is what makes DSR honest across repeated runs (the
            factory's multiple-testing control, §4.1).
        sweep: Fast mode for parameter sweeps. Same primary stream, battery, gates
            and ledger row; skips the tear sheet, both reports, the first-live
            replay, the granularity report and the parameter reruns, and never
            touches the pool (the bundle is not a full one). A sweep run still
            counts as a trial.
        workers: Parameter reruns: 1 = serial, n = n processes, None = auto
            (processes only when the reruns are slow enough to pay for them).

    Returns:
        Dict with ``run_id``, ``verdict``, ``metrics``, ``gate_result``,
        ``artifacts`` (paths), and ``qc_status``.
    """
    if sweep and final:
        raise ValueError("the final run needs the full bundle: sweep cannot be final")
    if sweep:
        tearsheet, register = False, False
    timer = StageTimer()
    if isinstance(manifest_or_path, (str, Path)):
        manifest = load_manifest(manifest_or_path)
        manifest_path = str(manifest_or_path)
    else:
        manifest = manifest_or_path
        manifest_path = manifest.proposal_path or f"<in-memory:{manifest.strategy_id}>"

    check_futures_review(manifest)
    price_loader = price_loader or default_price_loader
    macro_loader = macro_loader or default_macro_loader
    if manifest.futures_roots:
        futures_loader = futures_loader or default_futures_loader
    pool = pool or PoolRegistry()
    run_manager = RunManager(output_dir=output_dir)

    # Trial ledger: share the pool's session by default so the ledger write
    # lands in the same DB (and tests stay offline against the in-memory fixture).
    if use_ledger and ledger is None:
        ledger = TrialLedger(session=getattr(pool, "_session", None))

    # Resolve the trial context up front (read-only) so the battery deflates by
    # the effective n_trials. The row itself is written after artifacts succeed.
    hypothesis_id = derive_hypothesis_id(manifest.strategy_id)
    spec_hash = manifest_spec_hash(manifest)
    trial: Dict[str, Any] = {
        "available": False,
        "hypothesis_id": hypothesis_id,
        "manifest_hash": spec_hash,
        "version": 1,
        "is_new_spec": True,
        "prior_runs_this_version": 0,
        "n_trials_declared": manifest.n_trials,
        "n_trials_effective": manifest.n_trials,
    }
    config = factory_config or load_factory_config()
    if use_ledger:
        try:
            trial = ledger.plan_trial(hypothesis_id, spec_hash, manifest.n_trials)
        except Exception as exc:  # fail closed: the verdict becomes PROVISIONAL
            logger.error(
                "Trial ledger unavailable — verdict will be PROVISIONAL "
                "(manifest n_trials=%d used): %s",
                manifest.n_trials,
                exc,
            )
    # UP-26: a new trial is judged under the current rule set. With the ledger down the
    # run is PROVISIONAL and counts nothing, and whether the spec has a recorded run is
    # unknown: no spec is called new then (the refusal would tell the user to change a
    # manifest that may have recorded runs).
    if use_ledger and trial.get("available"):
        require_current_review_rules(
            manifest,
            config,
            is_new_spec=bool(trial["is_new_spec"]),
            registry=tradable_registry,
        )
    cap = config.iteration_cap()
    if trial.get("available") and trial.get("prior_runs_this_version", 0) >= cap:
        if not over_cap_reason:
            raise IterationCapError(
                f"{hypothesis_id} v{trial['version']} already has "
                f"{trial['prior_runs_this_version']} formal runs (cap {cap}). Change the "
                "spec (a new version, counted in n_trials) or pass an audited "
                "over_cap_reason."
            )
        logger.warning(
            "Iteration cap overridden for %s: %s", hypothesis_id, over_cap_reason
        )

    start = manifest.backtest_start or "2010-01-01"
    requested_end = manifest.backtest_end or str(pd.Timestamp.today().date())
    # Embargo (research clock): every non-final run is blind to the data after the
    # fixed `rigor.exploratory_cutoff` (DX42; legacy: the most recent `embargo_months`);
    # only the single final run (--final) sees them.
    embargo_months = config.embargo_months()
    fixed_cutoff = config.exploratory_cutoff()
    if fixed_cutoff:
        embargo_start = min(
            pd.Timestamp(requested_end), pd.Timestamp(fixed_cutoff)
        ).date()
    else:
        embargo_start = (
            pd.Timestamp(requested_end) - pd.DateOffset(months=embargo_months)
        ).date()
    end = requested_end if final else str(embargo_start)
    forced_reasons: List[str] = []

    timer.lap("setup")

    # ------------------------------------------------------------------
    # 1. Data
    # ------------------------------------------------------------------
    data = load_review_data(
        manifest,
        config,
        start=start,
        end=end,
        price_loader=price_loader,
        macro_loader=macro_loader,
        futures_loader=futures_loader,
    )
    prices, macro, rf_daily = data["prices"], data["macro"], data["rf_daily"]
    missing_inputs = data["missing_inputs"]
    cash_kw = {"cash_rate": rf_daily, "financing_spread": config.financing_spread()}
    if missing_inputs:
        msg = f"declared data requirements returned no data: {missing_inputs}"
        if not force:
            raise RuntimeError(msg + " — fix the data or pass force=True")
        forced_reasons.append(msg)

    timer.lap("data")

    # ------------------------------------------------------------------
    # 2. QC preflight
    # ------------------------------------------------------------------
    # Check coverage against the REQUESTED window (a uniformly truncated history
    # is invisible if each ticker is only compared with the earliest one).
    qc_report = run_price_qc(
        prices,
        start=start,
        end=str(prices.index.max().date()),
        inception=prices.attrs.get("inception"),
    )
    if qc_report.failed and not force:
        raise RuntimeError(
            "Data QC failed — fix the data or pass force=True.\n" + qc_report.summary()
        )
    if qc_report.failed:
        forced_reasons.append(
            "data QC FAIL overridden: "
            + "; ".join(f"{f.ticker}:{f.check}" for f in qc_report.failures)
        )

    timer.lap("qc")

    # ------------------------------------------------------------------
    # 3. Strategy weights (the contract) + primary backtest
    # ------------------------------------------------------------------
    weights_fn = manifest.resolve_entrypoint()
    weights, universe_prices, allocator_attrs = review_weights(manifest, prices, macro)
    tradable_registry = review_registry(manifest, config, tradable_registry)
    shift, execution_mode, open_px, engine_kw = execution_setup(
        manifest, config, prices, universe_prices, cash_kw, tradable_registry
    )

    timer.lap("weights")

    # D7: the vectorized run is the screen; the integer-share replay at design
    # capital is the primary stream every promotion number below reads.
    vectorized: BacktestResult = run_weights_backtest(
        weights, universe_prices, **engine_kw(1.0)
    )
    timer.lap("vectorized")
    if manifest.futures_roots:
        primary, replay_native, replay = run_futures_replays(
            weights,
            prices.attrs["futures"],
            vectorized,
            config=config,
            bps=manifest.cost_model.bps,
            rf_daily=rf_daily,
            sweep=sweep,
        )
    else:
        primary, replay_native, replay = run_replays(
            weights,
            universe_prices,
            vectorized,
            config=config,
            cost_id=engine_kw.cost_model,
            bps=manifest.cost_model.bps,
            shift_bars=shift,
            open_prices=open_px,
            rf_daily=rf_daily,
            sweep=sweep,
        )
    timer.lap("replay")
    baseline = review_equal_weight(
        config.review_rules(manifest.gate_rules),
        weights,
        universe_prices,
        manifest.rebalance.frequency,
        engine_kw(1.0),
    )
    # UP-22 (DX43): the paper-style main table + the validation/train kill input.
    extra_px = load_extra_prices(
        prices, MAIN_TABLE_TICKERS, price_loader, start, prices.index.max()
    )
    main_table = review_main_table(
        primary=primary,
        gross=run_weights_backtest(weights, universe_prices, **engine_kw(0.0)),
        baseline=baseline,
        universe_prices=universe_prices,
        prices=prices,
        benchmark=manifest.benchmark,
        extra=extra_px,
        bps=manifest.cost_model.bps,
        rf_daily=rf_daily,
        financing_spread=config.financing_spread(),
    )
    # DX93: raw Sharpe against cash beside a same-beta SPY hold; display only
    raw_sharpe = review_raw_sharpe(primary, rf_daily, extra_px.get("SPY"))
    timer.lap("main_table")

    benchmark_portfolio, correlation_matrix = _portfolio_artifacts(
        manifest,
        config,
        weights,
        primary,
        replay,
        prices,
        allocator_attrs,
        engine_kw=engine_kw,
        shift=shift,
        rf_daily=rf_daily,
        sweep=sweep,
    )
    timer.lap("benchmark_portfolio")

    benchmark_returns = None
    if manifest.benchmark and manifest.benchmark in prices.columns:
        benchmark_returns = (
            prices[manifest.benchmark].ffill().pct_change(fill_method=None).dropna()
        )

    # Comprehensive return/risk metrics (always-on, dependency-light) + an
    # independent reference-loop cross-check of the vectorized engine.
    performance = compute_performance_metrics(
        primary.daily_returns, benchmark=benchmark_returns
    )
    # UP-23 (DX43): placebo + named crisis windows — display only, never a gate input.
    diagnostics = review_diagnostics(
        weights=weights,
        universe_prices=universe_prices,
        engine_kw=engine_kw,
        strategy_returns=primary.daily_returns,
        prices=prices,
        benchmark=manifest.benchmark,
        price_loader=price_loader,
        start=start,
        end=end,
        placebo=not sweep,
    )
    performance["crisis_windows"] = diagnostics["crisis_windows"]
    timer.lap("diagnostics")
    reconciliation = reconcile_reference_loop(
        weights,
        universe_prices,
        cost_bps=manifest.cost_model.bps,
        shift_bars=shift,
        hold_days=engine_kw.hold_days,  # type: ignore[attr-defined]
    )

    timer.lap("baseline_performance_reconciliation")

    # ------------------------------------------------------------------
    # 4. Battery
    # ------------------------------------------------------------------
    battery = _stats_battery(
        primary.excess_returns,
        manifest,
        primary.metrics["sharpe_ratio"],
        n_trials_effective=trial["n_trials_effective"],
        config=config,
    )
    timer.lap("battery")
    cost_rows = _cost_sensitivity(
        weights, universe_prices, manifest, engine_kw=engine_kw
    )
    timer.lap("cost_sensitivity")
    param_rows: List[Dict[str, Any]] = []
    param_mode: Dict[str, Any] = {"reruns": 0, "mode": "skipped (sweep)", "workers": 1}
    if not sweep:  # informational: no gate or kill check reads these rows
        param_rows, param_mode = _param_sensitivity(
            weights_fn,
            universe_prices,
            macro,
            manifest,
            engine_kw=engine_kw,
            workers=workers,
        )
    timer.lap("param_sensitivity")
    correlations = _pool_correlations(
        primary.daily_returns, manifest.strategy_id, run_manager, pool
    )
    pool_streams = correlations.pop("_streams", {})
    spanning = _spanning(
        primary.excess_returns, benchmark_returns, baseline, pool_streams, rf_daily
    )
    drawdown = review_drawdown(
        manifest, config, weights, primary, baseline, benchmark_returns
    )
    gate_result = _evaluate_gates(
        manifest,
        battery,
        cost_rows,
        correlations,
        metrics=primary.metrics,
        config=config,
        spanning=spanning,
        paper=main_table["kill_input"],
        drawdown=drawdown,
    )
    if final:
        gate_result = _apply_embargo_check(
            gate_result, primary.daily_returns, battery, embargo_start
        )
    gate_result = _apply_compliance(gate_result, weights, tradable_registry, manifest)
    if not trial.get("available") and gate_result["verdict"] != "NON_TRADABLE":
        # No trial ledger -> DSR deflation is unverified: fail closed.
        gate_result["verdict"] = "PROVISIONAL"
        gate_result["provisional_reason"] = "trial ledger unavailable"
    if forced_reasons:
        gate_result["forced_reasons"] = forced_reasons
        if gate_result["verdict"] not in ("NON_TRADABLE", "PROVISIONAL"):
            gate_result["verdict"] = "FORCED"
    lineage = _data_lineage(
        prices,
        macro,
        start=start,
        end=end,
        requested_end=requested_end,
        final=final,
        embargo_months=embargo_months,
        exploratory_cutoff=fixed_cutoff,
        loaders=tuple(
            f for f in (price_loader, macro_loader, futures_loader) if f is not None
        ),
        execution={
            "mode": execution_mode,
            "cost_model": engine_kw.cost_model,
            "engine": replay["engine"],
            "band": replay["band"],
            "band_source": replay["band_source"],
        },
    )

    timer.lap("gates")

    # ------------------------------------------------------------------
    # 5. Artifacts under a run_id
    # ------------------------------------------------------------------
    run_cfg = run_manager.create_run(
        data_hash=lineage["data_hash"],
        strategy_name=manifest.strategy_id,
        params=dict(manifest.params),
        description=manifest.description or manifest.name,
        config_path=manifest_path,
    )
    run_id = run_cfg.run_id

    metrics = dict(primary.metrics)
    metrics["vectorized_sharpe_ratio"] = vectorized.metrics["sharpe_ratio"]
    metrics["baseline_sharpe_ratio"] = baseline.metrics["sharpe_ratio"]
    metrics["sharpe_vs_baseline"] = (
        metrics["sharpe_ratio"] - baseline.metrics["sharpe_ratio"]
    )
    # Surface the richer headline metrics (cagr/sortino/calmar/tail/win/...) alongside
    # the primary metrics so they land in metrics.json and verdict.md.
    metrics.update(performance_headline(performance))
    run_manager.save_results(run_id, metrics, primary.equity_curve)
    run_dir = run_manager.get_run_dir(run_id)
    primary.daily_returns.to_frame("returns").to_parquet(
        run_dir / "daily_returns.parquet", engine="pyarrow"
    )

    run_manager.save_json_artifact(run_id, "replay.json", replay)
    pd.DataFrame(
        [
            {
                "date": t.dt,
                "symbol": t.symbol,
                "quantity": t.quantity,
                "price": t.price,
                "commission": t.commission,
                "slippage": t.slippage,
            }
            for t in replay_native.trades
        ],
        columns=["date", "symbol", "quantity", "price", "commission", "slippage"],
    ).to_parquet(run_dir / "replay_trades.parquet", engine="pyarrow")
    replay_native.positions.reset_index(names="date").to_parquet(
        run_dir / "replay_positions.parquet", engine="pyarrow"
    )

    run_manager.save_text_artifact(run_id, "manifest_snapshot.yaml", manifest.to_yaml())
    run_manager.save_json_artifact(run_id, "qc_report.json", qc_report.to_dict())
    run_manager.save_json_artifact(run_id, "data_lineage.json", lineage)
    run_manager.save_json_artifact(run_id, "stats_battery.json", battery)
    run_manager.save_json_artifact(run_id, "performance.json", performance)
    run_manager.save_json_artifact(run_id, "engine_reconciliation.json", reconciliation)
    run_manager.save_json_artifact(run_id, "diagnostics.json", diagnostics)
    run_manager.save_json_artifact(run_id, "main_table.json", main_table)
    run_manager.save_json_artifact(run_id, "raw_sharpe.json", raw_sharpe)
    run_manager.save_json_artifact(
        run_id, "sensitivity.json", {"cost": cost_rows, "params": param_rows}
    )
    run_manager.save_json_artifact(run_id, "correlations.json", correlations)
    if allocator_attrs is not None:
        run_manager.save_json_artifact(
            run_id, "allocator.json", allocator_attrs["diagnostics"]
        )
    if benchmark_portfolio is not None:
        run_manager.save_json_artifact(
            run_id, "benchmark_portfolio.json", benchmark_portfolio
        )
    if correlation_matrix is not None:
        run_manager.save_json_artifact(
            run_id, "correlation_matrix.json", correlation_matrix
        )
    run_manager.save_json_artifact(run_id, "spanning.json", spanning)
    if drawdown is not None:  # UP-26: only under a rule set with the relative rule
        run_manager.save_json_artifact(run_id, "drawdown_reference.json", drawdown)
        reference = drawdown_reference_returns(
            config.review_rules(manifest.gate_rules), baseline, benchmark_returns
        )
        if reference is not None:
            # the stream the kill read, beside daily_returns.parquet. A benchmark stream
            # carries the price panel's attrs (the opens frame), which pyarrow cannot
            # write into the file's metadata: save the plain series.
            saved = reference.reindex(primary.daily_returns.index).to_frame("returns")
            saved.attrs = {}
            saved.to_parquet(run_dir / "drawdown_reference.parquet", engine="pyarrow")
    run_manager.save_json_artifact(run_id, "gates.json", gate_result)
    run_manager.save_json_artifact(
        run_id,
        "trial_ledger.json",
        {
            "hypothesis_id": trial["hypothesis_id"],
            "manifest_hash": trial["manifest_hash"],
            "version": trial["version"],
            "is_new_spec": trial.get("is_new_spec", True),
            "prior_runs_this_version": trial.get("prior_runs_this_version", 0),
            "n_trials_declared": manifest.n_trials,
            "n_trials_effective": trial["n_trials_effective"],
            "ledger_available": trial.get("available", False),
            "iteration_cap": cap,
            "over_cap_reason": over_cap_reason,
            "final_run": final,
            "evidence_tier": manifest.evidence_tier,
        },
    )
    verdict_md = _verdict_markdown(
        manifest, run_id, metrics, baseline.metrics, gate_result, trial, replay
    )
    run_manager.save_text_artifact(run_id, "verdict.md", verdict_md)
    timer.lap("artifacts")

    review_config = ReviewConfig(
        strategy_archetype=manifest.track.value,
        primary_engine=replay["engine"],
        report_backend="quantstats" if tearsheet else "none",
        data_source="quant_data.research (verified lake, no network)",
        date_coverage=f"{prices.index.min().date()} → {prices.index.max().date()}",
        execution_convention=manifest.rebalance.execution_convention.value,
        cost_model=f"{engine_kw.cost_model} + {manifest.cost_model.bps}bps",
        benchmark=manifest.benchmark or "",
        naive_baseline=manifest.naive_baseline or "equal_weight",
        hypothesis=manifest.description,
        verdict=gate_result["verdict"],
    )
    # benchmark_returns computed once above (reused for performance + the tear sheet)
    bundle = build_review_bundle_from_run(
        run_manager=run_manager,
        run_id=run_id,
        review_config=review_config,
        benchmark_returns=benchmark_returns,
        gate_summary={k: g["passed"] for k, g in gate_result["gates"].items()},
        residual_risks=[w.message for w in qc_report.warnings],
        title=manifest.name,
    )

    timer.lap("review_bundle_tearsheet")

    # Optional richer artifacts consumed by the professional report (artifact 03):
    # effective post-shift weights, the universe price frame, and the benchmark price
    # level. Additive bundle files — they unlock the exposure markers, the trade strip, the
    # buy-and-hold overlay, and benchmark beta without altering any existing artifact. Never fail a
    # completed review on writing them.
    def _plain(df: pd.DataFrame) -> pd.DataFrame:
        # pyarrow serialises attrs as JSON; the loader's attrs carry DataFrames (opens)
        out = df.reset_index(names="date")
        out.attrs = {}
        return out

    try:
        _plain(primary.weights).to_parquet(
            run_dir / "weights.parquet", engine="pyarrow"
        )
        _plain(universe_prices).to_parquet(run_dir / "prices.parquet", engine="pyarrow")
        if manifest.benchmark and manifest.benchmark in prices.columns:
            _plain(prices[[manifest.benchmark]]).to_parquet(
                run_dir / "benchmarks.parquet", engine="pyarrow"
            )
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("Failed to write professional-report support artifacts: %s", exc)

    # Auto-render the chart-embedded markdown report (deliverable artifact 02) into the
    # run bundle. Never fail a completed review on report rendering.
    report_info: Dict[str, Any] = {"report_path": None}
    if not sweep:
        try:
            report_info = render_backtest_report(
                run_id, run_root=output_dir, strategy_name=manifest.name
            )
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning("Backtest report rendering failed: %s", exc)

    # Auto-render the professional, presentation-grade report (deliverable artifact 03)
    # into the run bundle. Additive — sits alongside artifact 02; never fails the review.
    pro_report_info: Dict[str, Any] = {"report_path": None}
    if not sweep:
        try:
            pro_report_info = render_professional_report(
                run_id, run_root=output_dir, strategy_name=manifest.name
            )
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning("Professional report rendering failed: %s", exc)
    timer.lap("reports")

    # ------------------------------------------------------------------
    # 6. Pool registration + trial-ledger write
    # ------------------------------------------------------------------
    # The ledger row is the system of record for FDR/iteration-cap control.
    # Written even when register=False (an exploratory run still consumed a
    # trial). A failed write fails CLOSED: the verdict becomes PROVISIONAL and
    # the pool is not touched.
    if use_ledger and trial.get("available"):
        try:
            ledger.record(
                hypothesis_id=trial["hypothesis_id"],
                strategy_id=manifest.strategy_id,
                family=manifest.track.value,
                version=trial["version"],
                manifest_hash=trial["manifest_hash"],
                run_id=run_id,
                verdict=gate_result["verdict"],
                sharpe=metrics["sharpe_ratio"],
                psr=battery["psr"],
                dsr=battery["dsr"],
                n_trials_declared=manifest.n_trials,
                n_trials_effective=trial["n_trials_effective"],
                evidence_tier=manifest.evidence_tier,
                final_run=final,
                idea_ids=list(manifest.idea_ids),
            )
        except Exception as exc:
            logger.error("Trial-ledger write failed — verdict PROVISIONAL: %s", exc)
            gate_result["verdict"] = "PROVISIONAL"
            gate_result["provisional_reason"] = f"trial ledger write failed: {exc}"
            run_manager.save_json_artifact(run_id, "gates.json", gate_result)
            with open(run_dir / "verdict.md", "a") as fh:
                fh.write(
                    "\n**Verdict downgraded to PROVISIONAL:** the trial-ledger write "
                    "failed, so this run is not counted for DSR/FDR.\n"
                )

    # PROVISIONAL (compliance or ledger unverified) never touches the pool.
    if register and gate_result["verdict"] != "PROVISIONAL":
        pool.register(manifest, manifest_path=manifest_path)
        pool.attach_run(
            manifest.strategy_id, run_id=run_id, verdict=gate_result["verdict"]
        )

    timer.lap("ledger_pool")
    timings = timer.to_dict(sweep=sweep, param_reruns=param_mode)
    run_manager.save_json_artifact(run_id, "timings.json", timings)

    logger.info(
        "Review complete: %s run_id=%s verdict=%s",
        manifest.strategy_id,
        run_id,
        gate_result["verdict"],
    )
    return {
        "run_id": run_id,
        "verdict": gate_result["verdict"],
        "metrics": metrics,
        "battery": battery,
        "performance": performance,
        "reconciliation": reconciliation,
        "replay": replay,
        "timings": timings,
        "gate_result": gate_result,
        "trial": trial,
        "qc_status": qc_report.status,
        "artifacts": {
            "run_dir": str(run_dir),
            "report_md": report_info.get("report_path"),
            "professional_report_md": pro_report_info.get("report_path"),
            **bundle["paths"],
        },
    }


def _portfolio_artifacts(
    manifest: StrategyManifest,
    config: FactoryConfig,
    weights: pd.DataFrame,
    primary: BacktestResult,
    replay: Dict[str, Any],
    prices: pd.DataFrame,
    allocator_attrs: Optional[Dict[str, Any]],
    *,
    engine_kw: Callable[[float], Dict[str, Any]],
    shift: int,
    rf_daily: Optional[pd.Series],
    sweep: bool,
) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """WP-5.1: vol-matched benchmark-mix replay + sleeve correlation matrix (no gating)."""
    mix = manifest.benchmark_portfolio
    if sweep or not mix:
        return None, None
    from alpha_research.review.portfolio_benchmark import (
        benchmark_portfolio_payload,
        correlation_payload,
    )

    cash = list(
        manifest.params.get("cash_instruments")
        or (manifest.construction.cash_instruments if manifest.construction else [])
    )
    cols = [c for c in list(mix) + cash if c in prices.columns]
    opens = prices.attrs.get("open")
    first_target = weights.dropna(how="all").index[0]
    first_live = replay["capitals"].get(f"{config.first_live_capital():.0f}")
    payload = benchmark_portfolio_payload(
        primary,
        mix,
        prices[cols],
        config=config,
        cost_id=engine_kw.cost_model,  # type: ignore[attr-defined]
        bps=manifest.cost_model.bps,
        shift_bars=shift,
        band=replay["band"],
        rebalance=manifest.rebalance.frequency,
        engine_kw=engine_kw(1.0),
        open_prices=opens.reindex(columns=cols) if opens is not None else None,
        rf_daily=rf_daily,
        cash_instruments=cash,
        book_first_live=first_live,
        start=first_target,
    )
    corr = None
    if allocator_attrs is not None:
        mix_daily = sum(
            w * prices[t].ffill().pct_change(fill_method=None) for t, w in mix.items()
        )
        corr = correlation_payload(
            allocator_attrs["sleeve_returns"],
            primary.daily_returns.loc[first_target:],
            mix_daily,
        )
    return payload, corr


def _validate_weights(weights: pd.DataFrame, manifest: StrategyManifest) -> None:
    """Enforce the weights contract before anything is backtested."""
    if not isinstance(weights, pd.DataFrame):
        raise TypeError(
            f"entrypoint must return a DataFrame, got {type(weights).__name__}"
        )
    if not isinstance(weights.index, pd.DatetimeIndex):
        raise ValueError("weights must be indexed by DatetimeIndex")
    unknown = [c for c in weights.columns if c not in manifest.universe]
    if unknown:
        raise ValueError(f"weights contain tickers outside the universe: {unknown}")
    gross = weights.abs().sum(axis=1).max()
    if gross > 3.0 + 1e-9:
        raise ValueError(
            f"max gross exposure {gross:.2f} exceeds sanity bound of 3.0 — "
            "leverage at this level needs an explicit design decision"
        )


# Public names for the steps a research-pack notebook replays (WP-2.8, DX14).
stats_battery = _stats_battery
cost_sensitivity = _cost_sensitivity
evaluate_gates = _evaluate_gates
data_lineage = _data_lineage

__all__ = [
    "MissingLakeDataError",
    "check_futures_review",
    "cost_sensitivity",
    "data_lineage",
    "default_futures_loader",
    "default_macro_loader",
    "default_price_loader",
    "evaluate_gates",
    "execution_setup",
    "drawdown_rule_lines",
    "replay_drawdown",
    "review_equal_weight",
    "require_current_review_rules",
    "review_drawdown",
    "futures_returns_index",
    "load_review_data",
    "review_weights",
    "run_review",
    "stats_battery",
]
