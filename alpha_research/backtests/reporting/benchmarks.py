# 2026-11-09: RF-REPORT-1 — presentation-only benchmark plumbing shared by the
# chart-embedded report (02) and the professional report (03): a cash (risk-free growth
# of 1) baseline, a fixed-mix benchmark rebalanced on the strategy's calendar, the
# cumulative excess vs the benchmark, and the main-chart helper that shades that
# excess green/red on a secondary axis. Nothing here feeds a gate or a statistic.
# 2026-11-10: owner-approved ("加上") vol-matched excess shown next to the raw excess.
"""Report benchmarks: cash line, fixed-mix / buy-and-hold benchmark, cumulative excess.

The benchmark resolution order for the main equity chart is

1. a fixed mix — ``benchmark_mix=`` (CLI ``--benchmark SHY=0.5,TLT=0.5``) or the
   manifest's ``report_benchmark`` — rebalanced back to its weights on the manifest's
   rebalance calendar, frictionless;
2. otherwise the existing buy & hold: the manifest's ``benchmark`` ticker when the
   bundle holds its prices, else an equal-weight buy & hold of the traded universe.

Cumulative excess is the difference of the two growth-of-1 curves,
``E_t = S_t / S_0 − B_t / B_0`` (in units of the starting capital), so the shaded
area reads directly as "how many cents per dollar ahead of the benchmark".

The raw excess is the headline. Next to it, both reports show a **vol-matched** excess:
the benchmark held at ``k_t = σ_S / σ_B`` (trailing 63 sessions up to t−1, clipped to
[0, 3]) with the remainder in cash, so a low-vol book is compared at equal risk.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

TRADING_DAYS = 252

# Main-chart colours shared by both reports.
COLORS = {
    "strategy": "#1b4965",
    "benchmark": "#9aa0a6",
    "cash": "#b8860b",
    "excess_pos": "#2a9d8f",
    "excess_neg": "#d62728",
    "excess_vm": "#5e60ce",
}


@dataclass
class ReportBenchmark:
    """A benchmark growth-of-1 curve plus how it was built (for captions)."""

    label: str
    equity: pd.Series
    kind: str  # "fixed_mix" | "ticker" | "equal_weight"
    source: str  # human-readable provenance for the caption


# ---------------------------------------------------------------------------
# Pure series math
# ---------------------------------------------------------------------------


def normalize_mix(mix: Mapping[str, float]) -> Dict[str, float]:
    """Validate a fixed mix (ticker -> weight): non-empty, weights ≥ 0, sum ≈ 1."""
    if not mix:
        raise ValueError("benchmark mix must not be empty")
    out = {str(k): float(v) for k, v in mix.items()}
    if any(v < 0 for v in out.values()):
        raise ValueError(f"benchmark mix weights must be >= 0: {out}")
    total = sum(out.values())
    if abs(total - 1.0) > 1e-6:
        raise ValueError(f"benchmark mix weights must sum to 1 (got {total:.6f})")
    return out


def parse_mix(text: str) -> Dict[str, float]:
    """Parse ``"SHY=0.5,TLT=0.5"`` (``:`` also accepted) into a validated mix."""
    mix: Dict[str, float] = {}
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        sep = "=" if "=" in part else ":"
        if sep not in part:
            raise ValueError(f"bad benchmark component {part!r}; use TICKER=WEIGHT")
        k, v = part.split(sep, 1)
        mix[k.strip().upper()] = float(v)
    return normalize_mix(mix)


def mix_label(mix: Mapping[str, float], rebalance: Optional[str] = None) -> str:
    body = " / ".join(f"{w * 100:g}% {t}" for t, w in mix.items())
    return f"Fixed mix {body}" + (f" ({rebalance})" if rebalance else "")


def fixed_mix_returns(
    prices: pd.DataFrame, mix: Mapping[str, float], rebalance: str = "monthly"
) -> pd.Series:
    """Daily returns of a fixed-weight mix reset to ``mix`` on each rebalance date.

    Starts on the first date every mix ticker has a price, holds the weights
    (drifting with prices) between rebalance dates, and resets at the close of each
    date in ``rebalance_dates(index, rebalance)`` — the same calendar the strategy
    rebalances on. Frictionless (no costs): it is a reference line, not a trade.
    """
    # lazy: alpha_research.review's package init imports the pipeline, which imports
    # the reports that import this module
    from alpha_research.review.engine import rebalance_dates

    mix = normalize_mix(mix)
    tickers = list(mix)
    missing = [t for t in tickers if t not in prices.columns]
    if missing:
        raise KeyError(f"no prices for benchmark mix tickers {missing}")
    px = prices[tickers].astype(float).sort_index()
    valid = px.notna().all(axis=1)
    if not valid.any():
        raise ValueError("benchmark mix tickers never all have prices")
    px = px.loc[valid.idxmax() :].ffill()
    rel = (px / px.shift(1)).fillna(1.0).to_numpy()
    resets = set(rebalance_dates(px.index, rebalance))
    w = np.array([mix[t] for t in tickers], dtype=float)
    hold = w.copy()  # value held in each asset per unit of portfolio
    out = np.zeros(len(px))
    for i, dt in enumerate(px.index):
        if i:
            before = hold.sum()
            hold = hold * rel[i]
            out[i] = hold.sum() / before - 1.0
        if dt in resets:
            hold = w * hold.sum()
    return pd.Series(out, index=px.index, name="fixed_mix")


def buy_and_hold_equity(prices: pd.DataFrame) -> pd.Series:
    """Equal-weight buy & hold (no rebalancing) growth of 1 over ``prices``' columns."""
    px = prices.astype(float).sort_index().dropna(how="all")
    first = px.apply(lambda c: c.dropna().iloc[0] if c.notna().any() else np.nan)
    rel = px.div(first).ffill()
    return rel.mean(axis=1).rename("buy_and_hold")


def growth_of_one(returns: pd.Series) -> pd.Series:
    """Growth of 1 from daily returns, equal to 1 on the first date."""
    r = returns.fillna(0.0).copy()
    if len(r):
        r.iloc[0] = 0.0
    return (1.0 + r).cumprod()


def rebase(equity: pd.Series, index: Optional[pd.DatetimeIndex] = None) -> pd.Series:
    """``equity`` reindexed to ``index`` (forward-filled) and rebased to 1."""
    s = equity.dropna().sort_index()
    if index is not None:
        s = s.reindex(index.union(s.index)).ffill().reindex(index)
    s = s.dropna()
    return s / s.iloc[0] if len(s) else s


def cash_equity(rf_daily: pd.Series, index: pd.DatetimeIndex) -> pd.Series:
    """Cash (T-bill) growth of 1 on ``index`` from a daily decimal risk-free rate.

    ``rf_daily`` is the per-session decimal rate the review already uses for Sharpe
    and the cash leg (``DTB3 / 100 / 252``, PIT); the first day earns nothing.
    """
    rf = rf_daily.reindex(index).ffill().fillna(0.0)
    return growth_of_one(rf).rename("cash")


def cumulative_excess(strategy: pd.Series, benchmark: pd.Series) -> pd.Series:
    """``S_t/S_0 − B_t/B_0`` on the strategy's dates (benchmark forward-filled)."""
    s = rebase(strategy)
    b = rebase(benchmark, s.index)
    s = s.reindex(b.index)
    return (s - b).rename("cumulative_excess")


VOL_WINDOW = 63  # trading days for the trailing-vol estimate
VOL_SCALE_CAP = 3.0  # vol-matched scale k_t is clipped to [0, VOL_SCALE_CAP]


def vol_match_scale(
    strategy_returns: pd.Series,
    benchmark_returns: pd.Series,
    window: int = VOL_WINDOW,
    cap: float = VOL_SCALE_CAP,
) -> pd.Series:
    """``k_t = σ_S / σ_B`` over the ``window`` sessions ending at t−1, clipped to [0, cap].

    Both vols use returns up to and including t−1 only (the rolling estimate is
    shifted one bar), so ``k_t`` is known before day t's returns — no look-ahead.
    NaN during the warm-up and wherever the benchmark vol is zero.
    """
    s = strategy_returns.astype(float)
    b = benchmark_returns.reindex(s.index).astype(float)
    s_vol = s.rolling(window, min_periods=window).std().shift(1)
    b_vol = b.rolling(window, min_periods=window).std().shift(1)
    k = s_vol / b_vol.where(b_vol > 0)
    return k.clip(lower=0.0, upper=cap).rename("vol_match_scale")


def vol_matched_returns(
    strategy_returns: pd.Series,
    benchmark_returns: pd.Series,
    rf_daily: Optional[pd.Series] = None,
    window: int = VOL_WINDOW,
    cap: float = VOL_SCALE_CAP,
) -> pd.Series:
    """Benchmark held at ``k_t`` with the rest in cash: ``k_t·r^B_t + (1−k_t)·r^f_t``.

    ``k_t`` from :func:`vol_match_scale`; the unlevered remainder (k < 1) earns the
    risk-free rate and leverage (k > 1) pays it. Starts after the warm-up.
    """
    k = vol_match_scale(strategy_returns, benchmark_returns, window, cap)
    b = benchmark_returns.reindex(k.index).astype(float)
    rf = (
        rf_daily.reindex(k.index).fillna(0.0)
        if rf_daily is not None
        else pd.Series(0.0, index=k.index)
    )
    out = k * b + (1.0 - k) * rf
    return out[k.notna()].rename("vol_matched")


def vol_matched_benchmark(
    strategy: pd.Series,
    benchmark: "ReportBenchmark",
    cash: Optional[pd.Series] = None,
) -> Optional["ReportBenchmark"]:
    """The benchmark rescaled to the strategy's trailing vol, as growth of 1."""
    s = rebase(strategy)
    b = rebase(benchmark.equity, s.index)
    rf = rebase(cash, s.index).pct_change() if cash is not None else None
    r = vol_matched_returns(s.pct_change(), b.pct_change(), rf)
    if len(r) < 2:
        return None
    eq = growth_of_one(r)
    k = vol_match_scale(s.pct_change(), b.pct_change()).dropna()
    return ReportBenchmark(
        f"{benchmark.label}, vol-matched",
        eq,
        "vol_matched",
        f"{benchmark.label} scaled daily by k = σ(strategy)/σ(benchmark) over the "
        f"{VOL_WINDOW} sessions to t−1, capped at [0, {VOL_SCALE_CAP:g}], rest in cash "
        f"(mean k {k.mean():.2f}, from {eq.index[0].date()})",
    )


def _excess_block(s: pd.Series, b: pd.Series) -> Dict[str, float]:
    s = rebase(s, b.index) if len(b) and b.index[0] > s.index[0] else s
    ex = cumulative_excess(s, b)
    ms = s.resample("M").last().pct_change().dropna()
    mb = b.resample("M").last().pct_change().reindex(ms.index)
    return {
        "final_excess": float(ex.iloc[-1]),
        "max_excess": float(ex.max()),
        "min_excess": float(ex.min()),
        "monthly_hit_rate": float((ms > mb).mean()) if len(ms) else float("nan"),
        "start": str(ex.index[0].date()),
    }


def _stats(eq: pd.Series) -> Dict[str, float]:
    eq = eq.dropna()
    years = max((eq.index[-1] - eq.index[0]).days / 365.25, 1e-9)
    total = float(eq.iloc[-1] / eq.iloc[0] - 1.0)
    r = eq.pct_change().dropna()
    return {
        "total_return": total,
        "cagr": float((1.0 + total) ** (1.0 / years) - 1.0),
        "vol": float(r.std() * np.sqrt(TRADING_DAYS)) if len(r) > 1 else float("nan"),
        "max_drawdown": float((eq / eq.cummax() - 1.0).min()),
    }


def excess_summary(
    strategy: pd.Series,
    benchmark: Optional[ReportBenchmark],
    cash: Optional[pd.Series],
) -> Dict[str, Any]:
    """Headline numbers for the excess table (presentation only, never gated).

    ``raw`` is the excess vs the benchmark as declared (the headline); ``vol_matched``
    is the risk-adjusted view vs the benchmark rescaled to the strategy's trailing vol,
    measured from the end of the vol warm-up.
    """
    s = rebase(strategy)
    out: Dict[str, Any] = {"strategy": _stats(s)}
    if cash is not None and len(cash.dropna()) > 1:
        out["cash"] = _stats(rebase(cash, s.index))
    if benchmark is not None and len(benchmark.equity.dropna()) > 1:
        b = rebase(benchmark.equity, s.index)
        out["benchmark"] = _stats(b)
        out["benchmark_label"] = benchmark.label
        out["raw"] = _excess_block(s, b)
        out["raw"]["cagr_excess"] = out["strategy"]["cagr"] - out["benchmark"]["cagr"]
        vm = vol_matched_benchmark(s, benchmark, cash)
        if vm is not None:
            bv = vm.equity
            out["benchmark_vm"] = _stats(bv)
            out["benchmark_vm_label"] = vm.label
            out["benchmark_vm_source"] = vm.source
            out["vol_matched"] = _excess_block(s, bv)
            s_win = _stats(rebase(s, bv.index))
            out["vol_matched"]["cagr_excess"] = (
                s_win["cagr"] - out["benchmark_vm"]["cagr"]
            )
    return out


def _fmt_pct(x: Any, dp: int = 2) -> str:
    try:
        v = float(x)
        return f"{v * 100:.{dp}f}%" if v == v else "n/a"
    except (TypeError, ValueError):
        return "n/a"


def excess_section(
    ex: Dict[str, Any], benchmark: Optional[ReportBenchmark], heading: str = "##"
) -> List[str]:
    """Strategy vs benchmark vs cash, raw and vol-matched (presentation only)."""
    if "benchmark" not in ex and "cash" not in ex:
        return []
    L = [
        f"{heading} Excess vs benchmark",
        "",
        "| line | total return | CAGR | vol | max drawdown |",
        "|---|---:|---:|---:|---:|",
    ]
    rows = [("Strategy", ex["strategy"])]
    if "benchmark" in ex:
        rows.append((ex["benchmark_label"], ex["benchmark"]))
    if "benchmark_vm" in ex:
        rows.append((ex["benchmark_vm_label"] + " ¹", ex["benchmark_vm"]))
    if "cash" in ex:
        rows.append(("Cash (T-bill)", ex["cash"]))
    for label, st in rows:
        L.append(
            f"| {label} | {_fmt_pct(st['total_return'])} | {_fmt_pct(st['cagr'])} | "
            f"{_fmt_pct(st['vol'])} | {_fmt_pct(st['max_drawdown'])} |"
        )
    L.append("")
    if "raw" in ex:
        raw, vm = ex["raw"], ex.get("vol_matched")
        L += [
            "| cumulative excess | raw (headline) | vol-matched ¹ |",
            "|---|---:|---:|",
        ]
        for key, name, dp in (
            ("final_excess", "at the end", 2),
            ("min_excess", "low", 2),
            ("max_excess", "high", 2),
            ("cagr_excess", "CAGR excess", 2),
            ("monthly_hit_rate", "months beating the benchmark", 0),
        ):
            v = _fmt_pct(vm[key], dp) if vm else "n/a"
            L.append(f"| {name} | {_fmt_pct(raw[key], dp)} | {v} |")
        L += [
            "",
            f"- Benchmark: {benchmark.source if benchmark else ex['benchmark_label']}. "
            "Raw excess $E_t = S_t/S_0 - B_t/B_0$ (in units of starting capital), shaded "
            "green when $E_t \\ge 0$ and red when $E_t < 0$ on the equity chart.",
        ]
        if vm:
            L.append(
                f"- ¹ Vol-matched (risk-adjusted view, line on the chart): "
                f"{ex['benchmark_vm_source']}. Measured from {vm['start']}, after the "
                f"{VOL_WINDOW}-session warm-up. It removes the volatility gap: a low-vol "
                "book is neither punished for missing a levered rally nor credited for "
                "sitting out a crash it never had the risk budget to take."
            )
        L.append("")
    return L


# ---------------------------------------------------------------------------
# Bundle resolution (with an opt-in lake fallback for older bundles)
# ---------------------------------------------------------------------------


def _frame(path: Path) -> Optional[pd.DataFrame]:
    if not path.exists():
        return None
    df = pd.read_parquet(path)
    if df.empty:
        return None
    if "date" in df.columns:
        df = df.set_index(pd.to_datetime(df["date"])).drop(columns=["date"])
    else:
        df.index = pd.to_datetime(df.index)
    return df.sort_index()


def _lake_prices(tickers: list, index: pd.DatetimeIndex) -> Optional[pd.DataFrame]:
    """Verified-lake prices cut at the run's last date (research clock = bundle end)."""
    try:
        from alpha_research.review.pipeline import default_price_loader

        start, end = str(index[0].date()), str(index[-1].date())
        return default_price_loader(list(tickers), start, end)
    except Exception as exc:  # lake absent / ticker missing — just skip the line
        logger.warning("benchmark prices unavailable for %s: %s", tickers, exc)
        return None


def load_cash(
    run_dir: Path, index: pd.DatetimeIndex, *, fetch_missing: bool = False
) -> Optional[pd.Series]:
    """Cash growth of 1 from the bundle's ``risk_free.parquet``.

    Older bundles lack the file; with ``fetch_missing`` the factory's risk-free
    series (the one Sharpe uses) is read from the verified FRED lake instead.
    """
    rf = None
    df = _frame(Path(run_dir) / "risk_free.parquet")
    if df is not None and df.shape[1]:
        rf = pd.to_numeric(df.iloc[:, 0], errors="coerce")
    elif fetch_missing and len(index):
        try:
            from alpha_research.factory.config import load_factory_config
            from alpha_research.review.pipeline import default_macro_loader

            sid = load_factory_config().risk_free_series()
            start, end = str(index[0].date()), str(index[-1].date())
            raw = default_macro_loader([sid], start, end, index).get(sid)
            if raw is not None and not raw.dropna().empty:
                rf = (raw.reindex(index).ffill() / 100.0 / TRADING_DAYS).fillna(0.0)
        except Exception as exc:
            logger.warning("risk-free series unavailable: %s", exc)
    if rf is None or not len(index):
        return None
    return cash_equity(rf, index)


def resolve_benchmark(
    run_dir: Path,
    manifest: Mapping[str, Any],
    index: pd.DatetimeIndex,
    *,
    benchmark_mix: Optional[Mapping[str, float]] = None,
    fetch_missing: bool = False,
) -> Optional[ReportBenchmark]:
    """The main-chart benchmark (see the module docstring for the order)."""
    run_dir = Path(run_dir)
    if not len(index):
        return None
    rebalance = (manifest.get("rebalance") or {}).get("frequency") or "monthly"
    mix = benchmark_mix or manifest.get("report_benchmark")
    if mix:
        mix = normalize_mix(mix)
        px = _frame(run_dir / "benchmark_mix_prices.parquet")
        if px is None or not set(mix) <= set(px.columns):
            px = _lake_prices(list(mix), index) if fetch_missing else None
        if px is not None and set(mix) <= set(px.columns):
            eq = growth_of_one(fixed_mix_returns(px, mix, rebalance))
            return ReportBenchmark(
                mix_label(mix, rebalance),
                eq,
                "fixed_mix",
                f"fixed mix rebalanced {rebalance} on the strategy calendar, frictionless",
            )
        logger.warning("fixed-mix benchmark %s has no prices; falling back", mix)

    ticker = manifest.get("benchmark")
    bench = _frame(run_dir / "benchmarks.parquet")
    if bench is not None and bench.shape[1]:
        col = ticker if ticker in bench.columns else bench.columns[0]
        return ReportBenchmark(
            f"Buy & hold ({col})", rebase(bench[col]), "ticker", f"buy & hold of {col}"
        )
    universe = list(manifest.get("universe") or [])
    prices = _frame(run_dir / "prices.parquet")
    if prices is None and fetch_missing:
        if ticker:
            px = _lake_prices([ticker], index)
            if px is not None and ticker in px.columns:
                return ReportBenchmark(
                    f"Buy & hold ({ticker})",
                    rebase(px[ticker]),
                    "ticker",
                    f"buy & hold of {ticker}",
                )
        if universe:
            prices = _lake_prices(universe, index)
    if prices is not None and prices.shape[1]:
        cols = [c for c in universe if c in prices.columns] or list(prices.columns)
        return ReportBenchmark(
            "Buy & hold (equal-weight universe)",
            buy_and_hold_equity(prices[cols].loc[index[0] :]),
            "equal_weight",
            f"equal-weight buy & hold of the {len(cols)}-ticker universe",
        )
    return None


# ---------------------------------------------------------------------------
# Chart helper (both reports' main chart)
# ---------------------------------------------------------------------------


def plot_equity_with_excess(
    ax,
    strategy: pd.Series,
    benchmark: Optional[ReportBenchmark],
    cash: Optional[pd.Series],
    *,
    strategy_lw: float = 1.6,
):
    """Strategy, benchmark and cash growth of 1 on ``ax``; excess shaded on a twin axis.

    Returns ``(base, twin)`` — the rebased strategy curve (for markers) and the
    secondary axis (``None`` without a benchmark). Raw excess ≥ 0 is shaded green,
    < 0 red; the vol-matched excess (benchmark rescaled to the strategy's trailing vol)
    is a line on the same axis.
    """
    base = rebase(strategy)
    ax.plot(
        base.index,
        base.values,
        color=COLORS["strategy"],
        lw=strategy_lw,
        label="Strategy",
        zorder=3,
    )
    twin = None
    if benchmark is not None and len(benchmark.equity.dropna()) > 5:
        b = rebase(benchmark.equity, base.index)
        ex = cumulative_excess(base, b)
        ax.plot(
            b.index,
            b.values,
            color=COLORS["benchmark"],
            lw=1.3,
            ls="--",
            label=benchmark.label,
            zorder=2,
        )
        twin = ax.twinx()
        x, y = ex.index, ex.values * 100.0
        for mask, color, label in (
            (y >= 0, COLORS["excess_pos"], "Raw excess ≥ 0"),
            (y < 0, COLORS["excess_neg"], "Raw excess < 0"),
        ):
            twin.fill_between(
                x, y, 0, where=mask, color=color, alpha=0.18, lw=0,
                interpolate=True, label=label,
            )  # fmt: skip
        ys = [y]
        vm = vol_matched_benchmark(base, benchmark, cash)
        if vm is not None:
            vex = cumulative_excess(rebase(base, vm.equity.index), vm.equity) * 100.0
            twin.plot(
                vex.index,
                vex.values,
                color=COLORS["excess_vm"],
                lw=1.1,
                label="Vol-matched excess",
            )
            ys.append(vex.values)
        twin.axhline(0, color="#888888", lw=0.6, ls=":")
        twin.set_ylabel("Cumulative excess vs benchmark (pp)", fontsize=8)
        twin.tick_params(axis="y", labelsize=8)
        peak = max(float(np.nanmax(np.abs(v))) if len(v) else 0.0 for v in ys)
        lim = max(peak, 1e-6) * 1.1
        twin.set_ylim(-lim, lim)  # zero centred so the sign reads at a glance
        twin.spines["top"].set_visible(False)
        ax.set_zorder(twin.get_zorder() + 1)  # lines above the shading
        ax.patch.set_visible(False)
    if cash is not None and len(cash.dropna()) > 5:
        c = rebase(cash, base.index)
        ax.plot(
            c.index,
            c.values,
            color=COLORS["cash"],
            lw=1.1,
            ls=":",
            label="Cash (T-bill)",
            zorder=2,
        )
    ax.set_ylabel("Growth of $1")
    return base, twin


def combined_legend(ax, twin, ncol: int = 4, fontsize: float = 8.0) -> None:
    """One legend for the primary and the excess axes, below the plot area."""
    h, lab = ax.get_legend_handles_labels()
    if twin is not None:
        h2, l2 = twin.get_legend_handles_labels()
        h, lab = h + h2, lab + l2
    ax.legend(
        h,
        lab,
        frameon=False,
        fontsize=fontsize,
        ncol=ncol,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.07),
    )


__all__ = [
    "COLORS",
    "ReportBenchmark",
    "buy_and_hold_equity",
    "cash_equity",
    "combined_legend",
    "cumulative_excess",
    "excess_section",
    "excess_summary",
    "vol_match_scale",
    "vol_matched_benchmark",
    "vol_matched_returns",
    "fixed_mix_returns",
    "growth_of_one",
    "load_cash",
    "mix_label",
    "normalize_mix",
    "parse_mix",
    "plot_equity_with_excess",
    "rebase",
    "resolve_benchmark",
]
