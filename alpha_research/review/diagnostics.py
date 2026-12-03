"""Never-a-trial diagnostics of a formal review (UP-23, owner decision DX43).

* **Placebo** (§3.1) — the target weights rotated in time by a random offset of at
  least 252 trading days, ``n_reps`` times, each run through the same vectorized
  engine at 1× cost. The rotation keeps the book's structure (which names, how much,
  how often it trades) and destroys its timing. The real Sharpe is compared with the
  placebo distribution; the real one is the same engine at offset 0, so the two are
  like for like (the promotion numbers come from the integer-share replay instead).
* **Crisis windows** (§3.4) — :func:`alpha_research.review.crisis_windows.crisis_table`
  over the primary (replay) stream, SPY buy-and-hold and a 60/40 SPY/IEF book.

Both are written to ``diagnostics.json`` in the run bundle; the crisis table also
goes into ``performance.json``. No gate, kill check or verdict reads either.

    python -m alpha_research.review diagnose <run_id>     # for a run made before UP-23
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Optional

import numpy as np
import pandas as pd

from alpha_research.review.crisis_windows import crisis_table, sixty_forty
from alpha_research.review.engine import run_weights_backtest

log = logging.getLogger(__name__)

N_REPS = 200
MIN_SHIFT_DAYS = 252
DIAGNOSTICS_FILE = "diagnostics.json"


def _daily_weights(weights: pd.DataFrame, index: pd.DatetimeIndex) -> pd.DataFrame:
    """The weights on every trading day of their span (all-NaN rows = hold)."""
    span = index[(index >= weights.index.min()) & (index <= weights.index.max())]
    return weights.reindex(span)


def review_placebo(
    weights: pd.DataFrame,
    universe_prices: pd.DataFrame,
    engine_kw: Callable[[float], Dict[str, Any]],
    *,
    n_reps: int = N_REPS,
    seed: int = 0,
    min_shift: int = MIN_SHIFT_DAYS,
) -> Dict[str, Any]:
    """Real vs time-rotated Sharpe on the vectorized engine; see the module docstring."""
    w = _daily_weights(weights, universe_prices.index)
    T = len(w)
    if T < 2 * min_shift + 1:
        return {
            "available": False,
            "reason": f"{T} trading days of weights; a rotation of ≥ {min_shift} days "
            f"each way needs {2 * min_shift + 1}",
        }
    kw = engine_kw(1.0)
    real = float(run_weights_backtest(w, universe_prices, **kw).metrics["sharpe_ratio"])
    rng = np.random.default_rng(seed)
    shifts = rng.integers(min_shift, T - min_shift + 1, size=n_reps)
    values = w.to_numpy()
    sharpes = []
    for k in shifts:
        rolled = pd.DataFrame(
            np.roll(values, int(k), axis=0), index=w.index, columns=w.columns
        )
        try:
            res = run_weights_backtest(rolled, universe_prices, **kw)
            sharpes.append(float(res.metrics["sharpe_ratio"]))
        except ValueError as exc:  # too few usable bars after a rotation
            log.debug("placebo rotation %s skipped: %s", k, exc)
    if len(sharpes) < max(20, n_reps // 2):
        return {"available": False, "reason": f"only {len(sharpes)} usable rotations"}
    arr = np.asarray(sharpes)
    return {
        "available": True,
        "method": f"circular rotation of the daily target weights by k ∈ [{min_shift}, "
        f"{T - min_shift}] trading days; vectorized engine at 1× cost",
        "statistic": "sharpe_ratio",
        "n_reps": int(len(arr)),
        "seed": int(seed),
        "real": real,
        "placebo_mean": float(arr.mean()),
        "placebo_std": float(arr.std(ddof=1)),
        "placebo_p95": float(np.quantile(arr, 0.95)),
        "real_percentile": float((arr < real).mean() * 100.0),
        "beats_p95": bool(real > np.quantile(arr, 0.95)),
    }


def load_extra_prices(
    prices: Optional[pd.DataFrame],
    tickers,
    price_loader: Optional[Callable[..., pd.DataFrame]],
    start: Optional[str],
    end: Any,
) -> pd.DataFrame:
    """Close prices of ``tickers``: from ``prices`` when there, else via the loader.

    A missing ticker is simply absent (its row shows as n/a); never raises.
    """
    px = prices if prices is not None else pd.DataFrame()
    have = [t for t in tickers if t in px.columns]
    out = px[have].copy() if have else pd.DataFrame(index=px.index)
    need = [t for t in tickers if t not in px.columns]
    if need and price_loader is not None:
        try:
            extra = price_loader(
                need, start, None if end is None else str(pd.Timestamp(end).date())
            )
            extra = extra.copy()
            extra.attrs = {}
            out = out.join(extra[[c for c in need if c in extra.columns]], how="outer")
        except Exception as exc:  # noqa: BLE001 — a benchmark gap shows as n/a
            log.warning("benchmark prices unavailable (%s): %s", need, exc)
    out.attrs = {}
    return out


def crisis_streams(
    strategy_returns: pd.Series,
    *,
    prices: Optional[pd.DataFrame] = None,
    benchmark: Optional[str] = None,
    price_loader: Optional[Callable[..., pd.DataFrame]] = None,
    start: Optional[str] = None,
    end: Optional[str] = None,
) -> Dict[str, pd.Series]:
    """Strategy + SPY + 60/40 SPY/IEF (+ the manifest benchmark when it differs)."""
    streams: Dict[str, pd.Series] = {"strategy": strategy_returns}
    px = prices if prices is not None else pd.DataFrame()
    extra = load_extra_prices(px, ("SPY", "IEF"), price_loader, start, end)
    px = px.join(extra[[c for c in extra.columns if c not in px.columns]], how="outer")
    if end is not None and not px.empty:
        px = px.loc[: pd.Timestamp(end)]
    if "SPY" in px.columns:
        streams["SPY"] = px["SPY"].ffill().pct_change(fill_method=None).dropna()
        if "IEF" in px.columns:
            streams["60/40 SPY/IEF"] = sixty_forty(px["SPY"], px["IEF"])
    if benchmark and benchmark not in ("SPY",) and benchmark in px.columns:
        streams[benchmark] = px[benchmark].ffill().pct_change(fill_method=None).dropna()
    return streams


def review_diagnostics(
    *,
    weights: pd.DataFrame,
    universe_prices: pd.DataFrame,
    engine_kw: Callable[[float], Dict[str, Any]],
    strategy_returns: pd.Series,
    prices: Optional[pd.DataFrame] = None,
    benchmark: Optional[str] = None,
    price_loader: Optional[Callable[..., pd.DataFrame]] = None,
    start: Optional[str] = None,
    end: Optional[str] = None,
    placebo: bool = True,
    n_reps: int = N_REPS,
    seed: int = 0,
) -> Dict[str, Any]:
    """The placebo and the crisis table for one review; never raises."""
    out: Dict[str, Any] = {
        "is_trial": False,
        "note": "Diagnostics only (UP-23, DX43): not a trial, no gate or verdict reads them.",
    }
    try:
        out["placebo"] = (
            review_placebo(
                weights, universe_prices, engine_kw, n_reps=n_reps, seed=seed
            )
            if placebo
            else {"available": False, "reason": "skipped (sweep)"}
        )
    except Exception as exc:  # noqa: BLE001
        log.error("review placebo failed: %s", exc)
        out["placebo"] = {"available": False, "reason": f"{type(exc).__name__}: {exc}"}
    try:
        streams = crisis_streams(
            strategy_returns,
            prices=prices,
            benchmark=benchmark,
            price_loader=price_loader,
            start=start,
            end=end,
        )
        out["crisis_windows"] = crisis_table(
            streams, data_end=pd.Timestamp(end) if end else None
        )
    except Exception as exc:  # noqa: BLE001
        log.error("crisis table failed: %s", exc)
        out["crisis_windows"] = {
            "available": False,
            "reason": f"{type(exc).__name__}: {exc}",
        }
    out["computed_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return out


def placebo_line(p: Dict[str, Any]) -> str:
    """One sentence for the verdict / report."""
    if not p or not p.get("available"):
        return f"Placebo: n/a ({(p or {}).get('reason', 'not run')})."
    verdict = "clears" if p["beats_p95"] else "does not clear"
    return (
        f"Placebo (weights rotated in time, {p['n_reps']} draws): real Sharpe "
        f"{p['real']:.2f} sits at the {p['real_percentile']:.1f}th percentile (placebo mean "
        f"{p['placebo_mean']:.2f}, 95th percentile {p['placebo_p95']:.2f}); it {verdict} "
        "the placebo's 95th percentile. Display only."
    )


def diagnose_run(
    run_id: str,
    *,
    run_root: str | Path,
    price_loader: Optional[Callable[..., pd.DataFrame]] = None,
    macro_loader: Optional[Callable[..., Any]] = None,
    n_reps: int = N_REPS,
    seed: int = 0,
) -> Dict[str, Any]:
    """Rebuild a saved run's weights from its manifest snapshot and data window, then
    run :func:`review_diagnostics`. Writes ``diagnostics.json`` only; the run's other
    artifacts (``performance.json`` included) stay as they were recorded."""
    from alpha_research.backtests.strategies.manifest import load_manifest
    from alpha_research.factory.config import load_factory_config
    from alpha_research.review import pipeline as pl

    run_dir = Path(run_root) / run_id
    manifest = load_manifest(run_dir / "manifest_snapshot.yaml")
    lineage = json.loads((run_dir / "data_lineage.json").read_text())
    window = lineage["window"]
    start, end = window["start"], window["research_end"]
    config = load_factory_config()
    price_loader = price_loader or pl.default_price_loader
    data = pl.load_review_data(
        manifest,
        config,
        start=start,
        end=end,
        price_loader=price_loader,
        macro_loader=macro_loader or pl.default_macro_loader,
    )
    prices, macro, rf_daily = data["prices"], data["macro"], data["rf_daily"]
    cash_kw = {"cash_rate": rf_daily, "financing_spread": config.financing_spread()}
    weights, universe_prices, _ = pl.review_weights(manifest, prices, macro)
    _, _, _, engine_kw = pl.execution_setup(
        manifest, config, prices, universe_prices, cash_kw
    )
    returns = pd.read_parquet(run_dir / "daily_returns.parquet")["returns"]
    out = review_diagnostics(
        weights=weights,
        universe_prices=universe_prices,
        engine_kw=engine_kw,
        strategy_returns=returns,
        prices=prices,
        benchmark=manifest.benchmark,
        price_loader=price_loader,
        start=start,
        end=end,
        n_reps=n_reps,
        seed=seed,
    )
    metrics_path = run_dir / "metrics.json"
    recorded = (
        json.loads(metrics_path.read_text()).get("vectorized_sharpe_ratio")
        if metrics_path.exists()
        else None
    )
    out["rebuilt_after_the_run"] = {
        "recorded_vectorized_sharpe": recorded,
        "rebuilt_vectorized_sharpe": out["placebo"].get("real"),
        "note": "Weights rebuilt from manifest_snapshot.yaml on today's code and lake; "
        "a gap between the two Sharpes means code or data moved since the run.",
    }
    (run_dir / DIAGNOSTICS_FILE).write_text(json.dumps(out, indent=2, default=str))
    out["artifact"] = str(run_dir / DIAGNOSTICS_FILE)
    return out


__all__ = [
    "DIAGNOSTICS_FILE",
    "crisis_streams",
    "diagnose_run",
    "placebo_line",
    "review_diagnostics",
    "review_placebo",
]
