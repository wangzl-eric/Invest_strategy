"""Run a planted signal through the real quick screen, conditional gate and review (UP-8).

The harness calls the same functions the CLIs call — ``signals.screen.screen``,
``signals.condition.condition`` and ``review.pipeline.run_review`` — with the simulated data
injected and every store replaced by a **sandbox**:

* the signal ledger and the pool live in an in-memory SQLite database that is thrown away;
* screens and conditional tests run with ``record=False`` (no ledger row, verdict
  ``PROVISIONAL``); the harness reads the pass/fail of each check from the result and
  reports the verdict the check set *would* give (``would_pass``);
* reviews run with ``use_ledger=False`` and ``register=False``; the harness reads the gate
  verdict before the no-ledger fallback (``gate_result['gate_verdict']``);
* all artifacts go under ``data/planted_runs/<study>/`` (gitignored) beside a ``SIMULATED.txt``
  banner, never under ``data/signal_runs`` or ``data/backtest_runs``; ids start ``sim_`` and
  tickers ``SIM_``, which the real ledgers and the pool refuse (``marker.py``).

The research clock and the embargo are the screen's own: the simulated calendar ends at the
embargo cutoff and the screen and review apply their usual cut.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
import yaml
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from alpha_research.planted.marker import BANNER, SIM_PREFIX
from alpha_research.planted.market import BasePath
from alpha_research.planted.plant import H_PRIMARY, Plant
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.spec import SignalManifest
from core.paths import shared_path

FAMILY = f"{SIM_PREFIX}planted"
REAL_RUN_ROOTS = ("signal_runs", "backtest_runs")
THESIS = {
    "rationale": "Simulated: a planted expected-return component of known strength (UP-8).",
    "earns": {
        "source": "mispricing",
        "detail": "A simulated edge planted by the harness; it makes no claim about real markets.",
    },
    "fails_when": [
        {
            "when": "Never tested on real data",
            "unmeasured": "The market is simulated, so no real regime proxy applies.",
        }
    ],
}


# ---------------------------------------------------------------------------
# Sandbox
# ---------------------------------------------------------------------------


def planted_runs_root() -> Path:
    return shared_path("data", "planted_runs")


@dataclass
class Sandbox:
    """Throw-away stores and an artifact folder for one study."""

    root: Path
    session: Session

    @classmethod
    def create(cls, root: Optional[Path] = None) -> "Sandbox":
        root = Path(root or planted_runs_root() / "adhoc").resolve()
        for real in REAL_RUN_ROOTS:
            if real in root.parts:
                raise ValueError(
                    f"simulated runs never write under data/{real}: {root}"
                )
        root.mkdir(parents=True, exist_ok=True)
        (root / "SIMULATED.txt").write_text(BANNER + "\n")
        engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        from core.models import Base

        Base.metadata.create_all(engine)
        return cls(root=root, session=sessionmaker(bind=engine)())

    def signal_ledger(self):
        from alpha_research.signals.ledger import SignalLedger

        return SignalLedger(session=self.session)

    def pool(self):
        from alpha_research.pool.registry import PoolRegistry

        return PoolRegistry(session=self.session)

    def dir(self, *parts: str) -> Path:
        out = self.root.joinpath(*parts)
        out.mkdir(parents=True, exist_ok=True)
        return out


# ---------------------------------------------------------------------------
# Bundles and specs
# ---------------------------------------------------------------------------


def bundle_of(path: BasePath, p: Plant, clock: pd.Timestamp) -> SignalBundle:
    planted: Dict[str, pd.DataFrame] = {"score": p.score}
    if p.regime is not None:
        planted["regime"] = p.regime.to_frame("REGIME")
    return SignalBundle(
        research_clock=clock,
        data={
            "etf_bars": path.bars(p.push),
            "fred": {"value": path.dtb3()},
            "planted": planted,
        },
    )


def candidate_config(rules_path: str | Path):
    """The repo's factory config with a candidate ``gate_rules`` block on top (UP-26).

    The file holds the block exactly as it would enter factory_config.yaml. Simulated
    runs only: a recorded screen or review never takes a config from here.
    """
    from alpha_research.factory.config import (
        FactoryConfig,
        FactoryConfigError,
        load_factory_config,
    )

    block = yaml.safe_load(Path(rules_path).read_text()) or {}
    if not isinstance(block, dict):
        raise FactoryConfigError(f"{rules_path}: a gate_rules block must be a mapping")
    block = block.get("gate_rules", block)
    cfg = FactoryConfig(raw={**load_factory_config().raw, "gate_rules": block})
    cfg.validate_rule_sets()  # fail fast on a set that does not parse
    return cfg


def signal_manifest(
    path: BasePath, scope: str, label: str, gate_rules: int = 1
) -> SignalManifest:
    return SignalManifest.model_validate(
        {
            "signal_id": f"{SIM_PREFIX}planted_{label}",
            "family": FAMILY,
            "gate_rules": gate_rules,
            "evidence_tier": "novel",
            "kind": "continuous",
            "scope": scope,
            "primary_horizon": H_PRIMARY,
            "rebalance_days": 21,
            "signal_fn": "alpha_research.planted.signals:planted_score",
            "inputs": [
                {"kind": "etf_bars", "ids": path.tickers},
                {"kind": "fred", "ids": ["DTB3"]},
            ],
            "target_universe": path.tickers,
            "n_trials": 1,
            "author": "planted-signal harness (UP-8)",
            "description": BANNER,
            "thesis": THESIS,
        }
    )


def _drop(run_dir: Path, keep: bool) -> None:
    if not keep:
        shutil.rmtree(run_dir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Quick screen
# ---------------------------------------------------------------------------


SCORE_ACF_LAGS = (1, 5, 21, 63, 126)


def score_persistence(score: pd.DataFrame, scope: str) -> Dict[str, Optional[float]]:
    """Autocorrelation of the score at a few lags, measured the way its scope reads it.

    Time-series: each instrument's own autocorrelation, averaged. Cross-sectional: the
    mean correlation between the day's cross-section of scores and the one ``k`` days
    before. Both use only the scores, so a screen could compute them before any label.
    """
    out: Dict[str, Optional[float]] = {}
    for k in SCORE_ACF_LAGS:
        lagged = score.shift(k)
        if scope == "cross_sectional":
            v = score.corrwith(lagged, axis=1).mean()
        else:
            v = score.corrwith(lagged, axis=0).mean()
        out[str(k)] = float(v) if np.isfinite(v) else None
    return out


def save_series(
    series_dir: Path, label: str, frames: Dict[str, Any], gate_col: str
) -> Optional[str]:
    """The run's daily IC and net book returns as one compressed file (UP-26).

    Candidate significance rules (another Newey-West lag, a non-overlapping subsample) are
    then evaluated on the saved series without running the screen again.
    """
    ic = frames.get("ic_daily_primary")
    sig = frames.get("portfolio_signal")
    if ic is None or sig is None:
        return None
    arrays = {
        "ic": ic[gate_col].to_numpy(dtype="float32"),
        "sig_net": sig["net"].to_numpy(dtype="float32"),
    }
    for name, frame in frames.items():
        if name.startswith("baseline_portfolio_"):
            key = "base_" + name[len("baseline_portfolio_") :]
            arrays[key] = frame["net"].to_numpy(dtype="float32")
    series_dir.mkdir(parents=True, exist_ok=True)
    out = series_dir / f"{label}.npz"
    np.savez_compressed(out, **arrays)
    return out.name


def run_screen(
    path: BasePath,
    p: Plant,
    sandbox: Sandbox,
    *,
    clock: pd.Timestamp,
    label: str,
    keep: bool = False,
    series_dir: Optional[Path] = None,
    config=None,
) -> Dict[str, Any]:
    from alpha_research.factory.config import load_factory_config
    from alpha_research.signals.screen import screen

    # judged under the current screen rule set of the config in force (UP-26)
    current = (config or load_factory_config()).screen_rules_version()
    m = signal_manifest(path, p.scope, label, current)
    frames: Dict[str, Any] = {}
    out = screen(
        m,
        clock=clock,
        ledger=sandbox.signal_ledger(),
        record=False,
        root=sandbox.dir("signal_runs"),
        bundle=bundle_of(path, p, clock),
        stages=False,
        frames=frames,
        config=config,
    )
    _drop(Path(out["artifacts"]), keep)
    checks = out["checks"]
    pf = out["portfolios"]
    long_only = pf.get("long_flat") or next(
        (v for k, v in pf.items() if k.startswith("top_") and k != "top_minus_ew_net"),
        {},
    )
    prim = out["primary"]
    return {
        "stage": "screen",
        "ic": prim.get("mean"),
        "tstat": prim.get("tstat"),
        "p": prim.get("p_one_sided"),
        "bh_p": checks["fdr"]["value"],
        "p_max": checks["fdr"]["threshold"],
        "fdr_pass": checks["fdr"]["passed"],
        "baselines_pass": checks["baselines"]["passed"],
        "baselines_failed": checks["baselines"]["failed"],
        "half_life": checks["half_life"]["value"],
        "half_life_pass": checks["half_life"]["passed"],
        "would_pass": all(c["passed"] for c in checks.values()),
        "baseline_ic": {k: v.get("ic_mean") for k, v in out["baselines"].items()},
        # what the baseline check is made of, for the report's what-if rows
        "baseline_span_t": {
            k: (v.get("spanning") or {}).get("alpha_tstat")
            for k, v in out["baselines"].items()
        },
        "incremental_ic": (out.get("incremental_ic") or {}).get("mean"),
        "incremental_t": (out.get("incremental_ic") or {}).get("tstat"),
        "incremental_p": (out.get("incremental_ic") or {}).get("p_one_sided"),
        "joint_span_t": (out.get("spanning_vs_baselines") or {}).get("alpha_tstat"),
        "fold_positive": (out.get("fold_ic") or {}).get("n_positive"),
        "sharpe_signal_net": (pf["signal"]["net"] or {}).get("sharpe"),
        "sharpe_long_only_net": ((long_only or {}).get("net") or {}).get("sharpe"),
        "sharpe_equal_weight": (pf.get("equal_weight_long") or {}).get("sharpe"),
        "verdict_reported": out["verdict"],  # PROVISIONAL: nothing was recorded
        # UP-26: what a candidate significance rule needs beyond the lag-h t-stat
        "n_obs": prim.get("n_obs"),
        "tstat_nonoverlap": prim.get("tstat_nonoverlap"),
        "n_nonoverlap": prim.get("n_nonoverlap"),
        "gate_rules": m.gate_rules,
        "nw_lag": prim.get("nw_lag"),
        "nonoverlap_pass": (checks.get("nonoverlap") or {}).get("passed"),
        "score_acf": score_persistence(p.score.loc[:clock], p.scope),
        "series": (
            save_series(series_dir, label, frames, out["gate_statistic"])
            if series_dir is not None
            else None
        ),
    }


# ---------------------------------------------------------------------------
# Conditional gate
# ---------------------------------------------------------------------------


def run_condition(
    path: BasePath,
    p: Plant,
    sandbox: Sandbox,
    *,
    clock: pd.Timestamp,
    label: str,
    keep: bool = False,
) -> Dict[str, Any]:
    from alpha_research.signals.condition import condition

    if p.regime is None:
        raise ValueError("a conditional run needs a conditional plant (a regime)")
    spec_dir = sandbox.dir("specs", label)
    base = signal_manifest(path, p.scope, label)
    (spec_dir / "signal.yaml").write_text(base.to_yaml())
    spec = {
        "condition_id": f"cond_{SIM_PREFIX}planted_{label}",
        "evidence_tier": "novel",
        "base": {"kind": "signal", "manifest": str(spec_dir / "signal.yaml")},
        "conditioner": {
            "signals": [{"signal": "alpha_research.planted.signals:planted_regime"}],
            "combine": "raw",
            "broadcast": "REGIME",
            "rule": {
                "type": "threshold",
                "level": 0.5,
                "direction": "above",
                "when_true": 1.0,
                "when_false": 0.0,
            },
        },
        "primary_metric": "delta_ic",
        "n_trials": 1,
        "author": "planted-signal harness (UP-8)",
        "description": BANNER,
        "thesis": THESIS,
    }
    (spec_dir / "condition.yaml").write_text(yaml.safe_dump(spec, sort_keys=False))
    out = condition(
        spec_dir / "condition.yaml",
        clock=clock,
        ledger=sandbox.signal_ledger(),
        record=False,
        root=sandbox.dir("condition_runs"),
        bundle=bundle_of(path, p, clock),
        require_commit=False,
    )
    _drop(Path(out["artifacts"]), keep)
    _drop(spec_dir, keep)
    prim, checks = out["primary"], out["checks"]
    return {
        "stage": "condition",
        "delta_ic": prim.get("delta"),
        "tstat": prim.get("tstat"),
        "p": prim.get("p_one_sided"),
        "bh_p": checks["fdr"]["value"],
        "p_max": checks["fdr"]["threshold"],
        "improves": checks["improves"]["passed"],
        "ic_ungated": prim.get("ic_ungated"),
        "ic_gated": prim.get("ic_gated"),
        "would_pass": all(c["passed"] for c in checks.values()),
        "verdict_reported": out["verdict"],
    }


# ---------------------------------------------------------------------------
# Review (backtest, replay, rigor battery, gates)
# ---------------------------------------------------------------------------


def _loaders(path: BasePath, bars: Dict[str, pd.DataFrame]):
    inception = {t: bars["close"][t].first_valid_index() for t in path.tickers}

    def price_loader(tickers, start, end):
        close = bars["close"].loc[start:end, list(tickers)]
        opens = bars["open"].loc[start:end, list(tickers)]
        close.attrs = {
            "open": opens,
            "inception": {t: inception[t] for t in tickers},
            "verification": ["SIMULATED (UP-8)"],
        }
        return close

    def macro_loader(series_ids, start, end, index):
        return {sid: pd.Series(path.rf_annual_pct, index=index) for sid in series_ids}

    return price_loader, macro_loader


def strategy_manifest(
    path: BasePath, scope: str, label: str, score_path: Path, gate_rules: int = 1
):
    from alpha_research.backtests.strategies.manifest import StrategyManifest

    bench = "SIM_SPY" if "SIM_SPY" in path.tickers else path.tickers[0]
    return StrategyManifest.model_validate(
        {
            "strategy_id": f"{SIM_PREFIX}planted_{label}",
            "name": f"SIMULATED planted signal {label}",
            "track": "etf_rotation",
            "universe": path.tickers,
            "entrypoint": "alpha_research.planted.runner:build_weights",
            "params": {
                "score_path": str(score_path),
                "scope": scope,
                "top_frac": 1 / 3,
            },
            "rebalance": {"frequency": "monthly", "execution_convention": "t+1_open"},
            "benchmark": bench,
            "backtest_start": str(path.dates[0].date()),
            "n_trials": 1,
            "evidence_tier": "novel",
            "gate_rules": gate_rules,
            "author": "planted-signal harness (UP-8)",
            "description": BANNER,
            "thesis": THESIS,
        }
    )


SIXTY_FORTY = {"SIM_SPY": 0.6, "SIM_IEF": 0.4}


def sixty_forty_returns(close: pd.DataFrame) -> Optional[pd.Series]:
    """Daily returns of a 60/40 mix of the simulated SPY and IEF, rebalanced daily
    (the price-based mix ``review.portfolio_benchmark`` uses); None without both."""
    if not set(SIXTY_FORTY) <= set(close.columns):
        return None
    return sum(
        w * close[t].ffill().pct_change(fill_method=None)
        for t, w in SIXTY_FORTY.items()
    )


def save_review_series(
    series_dir: Path,
    label: str,
    run_dir: Path,
    benchmark: pd.Series,
    *,
    sixty_forty: Optional[pd.Series] = None,
    rf_daily: Optional[float] = None,
) -> str:
    """The book's net returns, the drawdown rule's reference stream (when the run saved
    one), the benchmark's returns and, where the universe has both legs, a 60/40 mix's, as
    float32 arrays in ``review_<label>.npz`` (UP-26). ``rf_daily`` is kept for the
    levered-copy check of the drawdown rule.
    """
    net = pd.read_parquet(run_dir / "daily_returns.parquet").iloc[:, 0]

    def aligned(r: pd.Series) -> np.ndarray:
        return r.reindex(net.index).fillna(0.0).to_numpy(dtype="float32")

    arrays = {
        "net": net.to_numpy(dtype="float32"),
        "bench": aligned(benchmark.ffill().pct_change(fill_method=None)),
    }
    if sixty_forty is not None:
        arrays["mix6040"] = aligned(sixty_forty)
    if rf_daily is not None:
        arrays["rf_daily"] = np.array([rf_daily], dtype="float64")
    ref_path = run_dir / "drawdown_reference.parquet"
    if ref_path.exists():
        arrays["ref"] = aligned(pd.read_parquet(ref_path).iloc[:, 0])
    series_dir.mkdir(parents=True, exist_ok=True)
    out = series_dir / f"review_{label}.npz"
    np.savez_compressed(out, **arrays)
    return out.name


def run_review(
    path: BasePath,
    p: Plant,
    sandbox: Sandbox,
    *,
    label: str,
    sweep: bool = True,
    keep: bool = False,
    series_dir: Optional[Path] = None,
    config=None,
) -> Dict[str, Any]:
    from alpha_research.factory.config import load_factory_config
    from alpha_research.review.pipeline import run_review as review
    from core.universe import TradableRegistry

    bars = path.bars(p.push)
    score_dir = sandbox.dir("scores")
    score_path = score_dir / f"{label}.parquet"
    p.score.to_parquet(score_path)
    # judged under the current review rule set of the config in force (UP-26)
    current = (config or load_factory_config()).review_rules_version()
    manifest = strategy_manifest(path, p.scope, label, score_path, current)
    price_loader, macro_loader = _loaders(path, bars)
    out = review(
        manifest,
        output_dir=str(sandbox.dir("backtest_runs_sim")),
        price_loader=price_loader,
        macro_loader=macro_loader,
        pool=sandbox.pool(),
        use_ledger=False,
        register=False,
        tearsheet=False,
        tradable_registry=TradableRegistry.allow_all(),
        factory_config=config,
        sweep=sweep,
        workers=1,
        # The QC preflight looks for vendor glitches; simulated fat tails trip its
        # +-25 % day rule now and then. Forcing past it does not touch the gate verdict
        # (read below); the forced reason is reported.
        force=True,
    )
    dsr_at = _dsr_at(Path(out["artifacts"]["run_dir"]) / "daily_returns.parquet")
    series = (
        save_review_series(
            series_dir,
            label,
            Path(out["artifacts"]["run_dir"]),
            bars["close"][manifest.benchmark],
            sixty_forty=sixty_forty_returns(bars["close"]),
            rf_daily=path.rf_daily,
        )
        if series_dir is not None
        else None
    )
    if not keep:
        score_path.unlink(missing_ok=True)
        shutil.rmtree(out["artifacts"]["run_dir"], ignore_errors=True)
    g = out["gate_result"]
    gates = {k: bool(v["passed"]) for k, v in g["gates"].items()}
    kills = {k: bool(v["breached"]) for k, v in g["kills"].items()}
    m, b = out["metrics"], out["battery"]
    rec = out.get("reconciliation") or {}
    rep = out.get("replay") or {}
    return {
        "stage": "review",
        "gate_verdict": g.get("gate_verdict", g["verdict"]),
        "would_pass": g.get("gate_verdict", g["verdict"]) == "PASS",
        "gates": gates,
        "kills": kills,
        "sharpe": m.get("sharpe_ratio"),
        "max_drawdown": m.get("max_drawdown"),
        "vectorized_sharpe": m.get("vectorized_sharpe_ratio"),
        "baseline_sharpe": m.get("baseline_sharpe_ratio"),
        "psr": b.get("psr"),
        "dsr": b.get("dsr"),
        "dsr_at_n_trials": dsr_at,
        "spanning_t": g["gates"].get("spanning_alpha", {}).get("value"),
        "replay": _replay_gap(rep),
        "reconciliation": _reconciliation_summary(rec),
        "qc_forced": g.get("forced_reasons") or [],
        # UP-26: what the drawdown kill read under a later review rule set
        "gate_rules": manifest.gate_rules,
        "drawdown_kill": {
            k: v
            for k, v in (g["kills"].get("max_drawdown") or {}).items()
            if k not in ("value", "threshold")
        },
        "series": series,
    }


DSR_TRIALS = (1, 3, 10, 30)


def _dsr_at(returns_path: Path) -> Dict[str, Optional[float]]:
    """The DSR the same net returns would get at other honest ``n_trials``.

    The review is run at ``n_trials=1``; the DSR gate deflates by the number of trials,
    so this shows how the verdict moves with the count a real study would declare.
    """
    from alpha_research.backtests.stats.sharpe_tests import deflated_sharpe_ratio

    try:
        r = pd.read_parquet(returns_path)["returns"].dropna().to_numpy()
    except Exception:  # noqa: BLE001
        return {str(n): None for n in DSR_TRIALS}
    return {str(n): float(deflated_sharpe_ratio(r, n_trials=n)) for n in DSR_TRIALS}


def _replay_gap(rep: Dict[str, Any]) -> Dict[str, Optional[float]]:
    """Replay at design capital vs the vectorized screen: what executability costs."""
    gap = rep.get("gap_vs_vectorized") or {}
    return {
        "sharpe_gap": gap.get("sharpe_replay_minus_vectorized"),
        "tracking_error_annual": gap.get("tracking_error_annual"),
        "daily_return_correlation": gap.get("daily_return_correlation"),
    }


def _reconciliation_summary(rec: Dict[str, Any]) -> Dict[str, Any]:
    keep = {}
    for k, v in rec.items():
        if isinstance(v, (bool, int, float, str)) or v is None:
            keep[k] = v
    return keep


# ---------------------------------------------------------------------------
# P&L truth check: the engine against the simulator's own arithmetic
# ---------------------------------------------------------------------------


def pnl_check(path: BasePath, p: Plant) -> Dict[str, Any]:
    """Does the review engine book the P&L the simulator knows it should?

    1. **Arithmetic**: the engine's gross daily return (no costs, no cash) against an
       independent sum over the simulated overnight and intraday returns with the same
       held weights (built here from the targets, not taken from the engine).
    2. **Unbiasedness**: realised gross return against the *expected* gross return —
       the held weights times the simulator's known expected overnight and intraday
       returns (rf + drift + planted). ``z`` is the standardised gap; across replicates
       it should look like a standard normal.
    3. **Edge recovered**: the planted part alone — held weights times the planted push —
       is the return the signal was built to earn; reported annualised next to the
       realised excess over the same weights with the push removed.
    """
    from alpha_research.planted.runner import build_weights
    from alpha_research.review.engine import run_weights_backtest

    bars = path.bars(p.push)
    close, opens = bars["close"], bars["open"]
    score_path = None
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        score_path = Path(tmp) / "score.parquet"
        p.score.to_parquet(score_path)
        targets = build_weights(
            close, None, {"score_path": str(score_path), "scope": p.scope}
        )
    eng = run_weights_backtest(
        targets, close, cost_bps=0.0, shift_bars=1, open_prices=opens
    )

    # independent held weights: issued rows hold until the next one, then one-bar shift
    issued = targets.notna().any(axis=1)
    held = targets[issued].fillna(0.0).reindex(close.index).ffill().shift(1)
    held = held.loc[eng.weights.index].fillna(0.0)
    prev = held.shift(1).fillna(0.0)
    real = path.components(p.push)
    exp = path.expected(p.push)
    pos = close.index.get_indexer(held.index)

    def book(gap: np.ndarray, intra: np.ndarray) -> pd.Series:
        g = np.nan_to_num(gap[pos]) * prev.to_numpy()
        i = np.nan_to_num(intra[pos]) * held.to_numpy()
        return pd.Series((g + i).sum(axis=1), index=held.index)

    independent = book(real["gap"], real["intra"])
    expected = book(exp["gap"], exp["intra"])
    no_push = path.expected(None)
    planted_part = expected - book(no_push["gap"], no_push["intra"])
    gap = independent - expected
    n = len(gap)
    z = float(gap.mean() / (gap.std(ddof=1) / np.sqrt(n))) if n > 30 else None
    return {
        "stage": "pnl",
        "weights_match": bool(
            np.allclose(held.to_numpy(), eng.weights.to_numpy(), atol=1e-12)
        ),
        "max_abs_daily_diff": float((eng.daily_returns - independent).abs().max()),
        "realized_ann": float(independent.mean() * 252),
        "expected_ann": float(expected.mean() * 252),
        "planted_ann": float(planted_part.mean() * 252),
        "z_realized_vs_expected": z,
        "n_days": n,
    }


def write_marker(path: Path, payload: Dict[str, Any]) -> None:
    """Every JSON the harness writes carries the simulated banner."""
    path.write_text(
        json.dumps(
            {"simulated": True, "banner": BANNER, **payload}, indent=1, default=str
        )
    )


__all__ = [
    "FAMILY",
    "Sandbox",
    "bundle_of",
    "pnl_check",
    "run_condition",
    "run_review",
    "run_screen",
    "signal_manifest",
    "strategy_manifest",
    "write_marker",
]
