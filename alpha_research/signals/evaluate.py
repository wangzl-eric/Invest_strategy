"""Evaluation battery for one signal (EXECUTION_PLAN.md v2 §3.3, WP-2.2).

Everything is measured against **forward excess returns from the t+1 open**:
a score known after the close of *t* is traded at the next open (D11), so the
label for horizon *h* is ``open[t+1+h] / open[t+1] - 1`` on the total-return
adjusted open, minus the risk-free carry (FRED DTB3, PIT) over the same days.

The daily information coefficient (IC) series is the unit of inference:

* ``cross_sectional`` — per date, the correlation across instruments of score
  and forward return (Spearman = ``rank_ic``, Pearson = ``ic``; >= 3 names).
* ``time_series`` — per date, the mean over instruments of
  ``(score / rms(score)) x (fwd / rms(fwd))`` per instrument: an *undemeaned*
  pooled correlation, so getting the direction right counts. ``rank_ic`` is
  the same with each series replaced by its centred time-series rank (drift
  removed: pure timing).

Overlapping *h*-day labels make the daily IC series autocorrelated, so the
t-stat is Newey-West with ``lag = h``; a non-overlapping subsample (every
*h*-th date) is reported as a robustness check. **Only the pre-declared
primary horizon gates**; the rest are diagnostics.

Also reported: purged K-fold IC (the fold logic ported from the legacy
``run_signal_research_ml``), decay and half-life, score autocorrelation and
implied turnover, quantile spreads (cross-sectional), long-flat / top-k vs EW
portfolio returns gross and net of costs, regime-split IC, and incremental IC
plus spanning alpha vs the naive baselines (EW, inverse-vol, 12-1 momentum).

**Futures specs** (``asset_class: futures``, UP-6 / DX40) use the same battery on a
different label index: the cumulative held-contract return of each root
(:meth:`SignalBundle.futures_index`), so the label for horizon *h* runs from **settle
t+1 to settle t+1+h** (a score known after the settle of *t* fills at the next settle),
and the "open-to-open" return is settle to settle. No risk-free rate is taken off: a
futures return is already an excess return over the collateral the margin earns. The
baselines are computed on the same index.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, Mapping, Optional, Tuple, Union

import numpy as np
import pandas as pd
from scipy import stats

from alpha_research.factory.config import SCREEN_RULES_V1, ScreenRules
from alpha_research.signals.bundle import SignalBundle, returns_index
from alpha_research.signals.features.price import realized_vol, trailing_return, xs_rank
from alpha_research.signals.registry import compute_ungated_scores
from alpha_research.signals.spec import HORIZONS, SignalManifest

TRADING_DAYS = 252
DECAY_LAGS = (0, 1, 2, 5, 10, 21, 42, 63, 126)
MIN_XS_NAMES = 3


# ---------------------------------------------------------------------------
# Labels
# ---------------------------------------------------------------------------


def adjusted_open(bundle: SignalBundle, universe) -> pd.DataFrame:
    """Open on the total-return scale: ``open x tr_index / close``.

    The day's adjustment factor applies to its open too (an ex-dividend open
    is already ex), so open-to-open returns include distributions.
    """
    o, c, tr = (
        bundle.etf(f).reindex(columns=universe) for f in ("open", "close", "tr_index")
    )
    return o * tr / c


def futures_label_index(bundle: SignalBundle, universe) -> pd.DataFrame:
    """Cumulative held-contract return per root (fills at the settle; UP-6)."""
    return returns_index(bundle.futures("ret").reindex(columns=universe))


def label_index(
    bundle: SignalBundle, universe, asset_class: str = "etf"
) -> pd.DataFrame:
    """The price index labels and books are measured on, by asset class.

    ``etf``: the total-return adjusted open (fill at the t+1 open). ``futures``: the
    cumulative settle-to-settle held-contract return (fill at settle t+1, DX40).
    """
    if asset_class == "futures":
        return futures_label_index(bundle, universe)
    return adjusted_open(bundle, universe)


class MissingData(ValueError):
    """An input or a traded instrument has no rows: the screen will not run on a gap."""


def require_traded_prices(manifest, bundle: SignalBundle) -> None:
    """Every instrument a spec trades has prices to measure it on (G184).

    Without this a screen drops the missing ones and a trial is spent on a smaller book
    than the spec describes.
    """
    prices = label_index(bundle, manifest.target_universe, manifest.asset_class)
    absent = [t for t in prices if not prices[t].notna().any()]
    if absent:
        raise MissingData(
            f"{manifest.signal_id}: no prices for {absent}, which the spec trades — not "
            "recording a trial on a smaller book than the spec describes"
        )


def label_rf(
    bundle: SignalBundle,
    index: pd.DatetimeIndex,
    asset_class: str = "etf",
    *,
    days: int = 360,
) -> pd.Series:
    """Daily rf taken off labels and long books: DTB3 for ETFs, zero for futures.

    ``days``: what the annual rate is divided by (``ScreenRules.cash_days`` of the spec's
    rule set: 360 up to set 3, 252 from set 4)."""
    if asset_class == "futures":
        return pd.Series(0.0, index=index)
    return risk_free_daily(bundle, index, days=days)


def risk_free_daily(
    bundle: SignalBundle, index: pd.DatetimeIndex, *, days: int = 360
) -> pd.Series:
    """DTB3 (annual %, PIT by availability) / ``days`` per session; 0 when absent."""
    try:
        dtb3 = bundle.macro()["DTB3"]
    except KeyError:
        return pd.Series(0.0, index=index)
    return (
        dtb3.reindex(index.union(dtb3.index)).ffill().reindex(index) / 100.0 / days
    ).fillna(0.0)


def forward_excess_returns(
    adj_open: pd.DataFrame, rf: pd.Series, h: int
) -> pd.DataFrame:
    """Return from the t+1 open to the t+1+h open, minus ``h`` days of rf known at t."""
    fwd = adj_open.shift(-(1 + h)) / adj_open.shift(-1) - 1.0
    return fwd.sub(rf * h, axis=0)


def open_to_open_returns(adj_open: pd.DataFrame) -> pd.DataFrame:
    """``r[t]`` = return from the open of t-1 to the open of t."""
    return adj_open / adj_open.shift(1) - 1.0


# ---------------------------------------------------------------------------
# IC series and inference
# ---------------------------------------------------------------------------


def _rms(x: pd.DataFrame) -> pd.Series:
    return np.sqrt((x**2).mean())


def _centred_rank(x: pd.DataFrame) -> pd.DataFrame:
    return 2.0 * x.rank(pct=True) - 1.0


def daily_ic(scores: pd.DataFrame, fwd: pd.DataFrame, scope: str) -> pd.DataFrame:
    """Daily ``ic`` and ``rank_ic`` (see module docstring for each scope)."""
    s, f = scores.align(fwd, join="inner")
    both = s.notna() & f.notna()
    s, f = s.where(both), f.where(both)
    if scope == "cross_sectional":
        enough = both.sum(axis=1) >= MIN_XS_NAMES
        s, f = s[enough], f[enough]
        ic = s.sub(s.mean(1), axis=0).mul(f.sub(f.mean(1), axis=0)).sum(1) / (
            s.std(1, ddof=0) * f.std(1, ddof=0) * both[enough].sum(1)
        )
        rs, rf_ = s.rank(axis=1), f.rank(axis=1)
        rank_ic = rs.corrwith(rf_, axis=1)
        out = pd.DataFrame({"ic": ic, "rank_ic": rank_ic})
    else:
        ic = (s / _rms(s)).mul(f / _rms(f)).mean(axis=1)
        rank_ic = _centred_rank(s).mul(_centred_rank(f)).mean(axis=1) * 3.0
        out = pd.DataFrame({"ic": ic, "rank_ic": rank_ic})
    return out.replace([np.inf, -np.inf], np.nan).dropna(how="all")


def hac_mean_test(x: pd.Series, lag: int) -> Dict[str, Any]:
    """Mean of ``x`` with a Newey-West (Bartlett, ``lag``) t-stat; one-sided p."""
    x = x.dropna()
    n = len(x)
    if n < max(30, 3 * lag):
        return {
            "n_obs": n,
            "mean": float(x.mean()) if n else None,
            "tstat": None,
            "p_one_sided": None,
        }
    e = (x - x.mean()).to_numpy()
    var = e @ e / n
    for k in range(1, lag + 1):
        var += 2.0 * (1.0 - k / (lag + 1.0)) * (e[k:] @ e[:-k]) / n
    se = np.sqrt(max(var, 1e-300) / n)
    t = float(x.mean() / se)
    return {
        "n_obs": n,
        "mean": float(x.mean()),
        "tstat": t,
        "p_one_sided": float(stats.norm.sf(t)),
    }


def _plain_t(x: pd.Series) -> Optional[float]:
    x = x.dropna()
    if len(x) < 10 or x.std() == 0:
        return None
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x))))


# Andrews & Monahan (1992): keep the plug-in bandwidth away from a unit root
ANDREWS_RHO_CAP = 0.97


def andrews_lag(x: np.ndarray, floor: int) -> int:
    """Newey-West lag from the series' own persistence, never below ``floor``.

    Andrews (1991) plug-in bandwidth for the Bartlett kernel under an AR(1) fit:
    ``1.1447 * (alpha * n) ** (1/3)`` with ``alpha = 4 rho^2 / (1 - rho^2)^2`` and ``rho``
    the lag-1 autocorrelation of ``x``. A slow score makes the daily IC of an h-day label
    persistent, and a lag of h then understates the variance of its mean (UP-8 §2).
    """
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    n = len(x)
    if n < 3:
        return int(floor)
    e = x - x.mean()
    denom = float(e @ e)
    rho = float(e[1:] @ e[:-1]) / denom if denom > 0 else 0.0
    rho = min(max(rho, 0.0), ANDREWS_RHO_CAP)
    alpha = 4.0 * rho**2 / (1.0 - rho**2) ** 2
    return max(int(floor), int(np.ceil(1.1447 * (alpha * n) ** (1.0 / 3.0))))


def ic_lag(series: pd.Series, h: int, method: str = "newey_west_lag_h") -> int:
    """The Newey-West lag of an IC t-stat under ``quick_screen``'s method (UP-26)."""
    if method == "newey_west_lag_h":
        return h
    if method == "newey_west_andrews":
        return andrews_lag(series.dropna().to_numpy(), floor=h)
    raise ValueError(f"unknown ic_tstat_method {method!r}")


def ic_summary(
    ic: pd.DataFrame, h: int, method: str = "newey_west_lag_h"
) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for col in ("ic", "rank_ic"):
        series = ic[col].dropna()
        lag = ic_lag(series, h, method)
        test = hac_mean_test(series, lag=lag)
        out[col] = {
            **test,
            "std": float(series.std()) if len(series) > 1 else None,
            "pct_positive": float((series > 0).mean()) if len(series) else None,
            "tstat_nonoverlap": _plain_t(series.iloc[::h]),
            "n_nonoverlap": int(len(series.iloc[::h])),
        }
        if method != "newey_west_lag_h":  # rule set 1 keeps its exact keys
            out[col]["nw_lag"] = int(lag)
    return out


# ---------------------------------------------------------------------------
# Fold IC (ported from the legacy run_signal_research_ml)
# ---------------------------------------------------------------------------


def fold_ic(
    scores: pd.DataFrame,
    fwd: pd.DataFrame,
    scope: str,
    h: int,
    n_splits: int = 5,
    embargo_pct: float = 0.01,
) -> Dict[str, Any]:
    """IC and directional accuracy on purged K-fold test folds.

    Ported from ``run_signal_research_ml``: folds are contiguous blocks of
    signal dates; a label's outcome window ends ``h`` sessions after entry and
    is purged from training (labels here are forward returns, not
    triple-barrier). The screen fits nothing, so only the *test* folds matter:
    the per-fold IC shows whether the edge is spread over time or one block.
    """
    from alpha_research.backtests.stats.cross_validation import purged_kfold_split

    ic = daily_ic(scores, fwd, scope)["ic"].dropna()
    if len(ic) < n_splits * 20:
        return {"available": False, "reason": f"only {len(ic)} IC dates"}
    dates = ic.index
    ends = pd.Series(dates.to_series().shift(-h).fillna(dates[-1]).values, index=dates)
    splits = purged_kfold_split(
        dates, n_splits=n_splits, embargo_pct=embargo_pct, label_end_times=ends
    )
    s, f = scores.align(fwd, join="inner")
    folds = []
    for _, test_idx in splits:
        test_dates = dates[test_idx]
        st, ft = s.loc[test_dates].stack().dropna(), f.loc[test_dates].stack().dropna()
        st, ft = st.align(ft, join="inner")
        nz = (ft != 0) & (st != 0)
        acc = (
            float((np.sign(st[nz]) == np.sign(ft[nz])).mean())
            if nz.sum() >= 5
            else None
        )
        folds.append(
            {
                "start": str(test_dates[0].date()),
                "end": str(test_dates[-1].date()),
                "mean_ic": float(ic.loc[test_dates].mean()),
                "accuracy": acc,
            }
        )
    fold_ics = np.array([fd["mean_ic"] for fd in folds])
    std = float(fold_ics.std())
    return {
        "available": True,
        "folds": folds,
        "mean_ic": float(fold_ics.mean()),
        "ic_std": std,
        "ic_ir": float(fold_ics.mean() / std) if std > 0 else None,
        "n_positive": int((fold_ics > 0).sum()),
        "n_folds": len(folds),
    }


# ---------------------------------------------------------------------------
# Decay, turnover, portfolios
# ---------------------------------------------------------------------------


def decay(
    scores: pd.DataFrame, fwd: pd.DataFrame, scope: str, rebalance_days: int
) -> Dict[str, Any]:
    """Mean IC of the score lagged *k* sessions against the primary-horizon label.

    ``half_life`` is the first lag (linearly interpolated) at which the IC
    falls to half its lag-0 value; ``None`` when it never does within the grid.
    """
    curve = {
        k: float(daily_ic(scores.shift(k), fwd, scope)["ic"].mean()) for k in DECAY_LAGS
    }
    ic0 = curve[0]
    half_life: Optional[float]
    if not np.isfinite(ic0) or ic0 <= 0:
        half_life = 0.0
    else:
        half_life = None
        lags = list(DECAY_LAGS)
        for a, b in zip(lags, lags[1:]):
            ya, yb = curve[a], curve[b]
            if np.isfinite(yb) and yb <= ic0 / 2:
                half_life = (
                    float(a + (b - a) * (ya - ic0 / 2) / (ya - yb))
                    if ya != yb
                    else float(b)
                )
                break
    return {
        "ic_by_lag": {str(k): v for k, v in curve.items()},
        "half_life_days": half_life,
        "half_life_ge_rebalance": half_life is None or half_life >= rebalance_days,
    }


#: a score, or its distance from the day's mean, this small beside the day's largest
#: score is what floating-point arithmetic leaves of a zero
ROUNDING = 1e-12


def _without_rounding(values: pd.DataFrame, scores: pd.DataFrame) -> pd.DataFrame:
    """``values`` with the rounding noise of the day's ``scores`` set to exactly 0."""
    noise = ROUNDING * (1.0 + scores.abs().max(axis=1))
    return values.mask(values.abs().le(noise, axis=0), 0.0)


def positions(
    scores: pd.DataFrame,
    scope: str,
    kind: str = "continuous",
    *,
    exact_zero: bool = False,
) -> pd.DataFrame:
    """Unit-gross positions per date: XS scores demeaned (dollar-neutral).

    ``exact_zero`` (screen rule set 4, DX195): a target that is zero up to rounding is
    exactly zero. Demeaning leaves about 1e-17 on the middle name of a rank score, and
    on every name of a day whose scores are all equal; without this the first is never
    sold in full, and the second is scaled up to a full book of noise.
    """
    raw = _without_rounding(scores, scores) if exact_zero else scores
    raw = np.sign(raw) if kind == "direction" else raw
    s = raw
    if scope == "cross_sectional":
        s = s.sub(s.mean(axis=1), axis=0)
        if exact_zero:
            s = _without_rounding(s, raw)
    gross = s.abs().sum(axis=1)
    return s.div(gross.where(gross > 0), axis=0).fillna(0.0)


def held(weights: pd.DataFrame, rebalance_days: int) -> pd.DataFrame:
    """Weights refreshed every ``rebalance_days`` sessions, held in between."""
    mask = np.arange(len(weights)) % rebalance_days == 0
    return (
        weights.where(pd.Series(mask, index=weights.index), np.nan).ffill().fillna(0.0)
    )


def band_width(r_oo: pd.DataFrame, fraction: float) -> pd.Series:
    """The no-trade band of screen rule set 3 (UP-29, DX95): ``fraction`` of an equal
    slot, ``b_t = fraction / n_t`` with ``n_t`` the instruments that have a valid
    open-to-open return on t (inf when none has: nothing trades)."""
    n = r_oo.notna().sum(axis=1).astype(float)
    return (fraction / n.where(n > 0)).fillna(np.inf)


def banded_held(
    weights: pd.DataFrame,
    rebalance_days: int,
    band: pd.Series,
    *,
    exit_zero: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """:func:`held` with a no-trade band (screen rule set 3, UP-29, DX95).

    The book starts flat. On a rebalance day, per instrument: a holding more than
    ``band[t]`` from its target trades to the band's edge (target - sign(target - held)
    x band), else it does not trade; in between it is held. With proportional costs this
    is the no-trade region of the optimal policy (Constantinides 1986; Davis-Norman
    1990): trading to the edge, not to the target, is what makes the band cheaper.

    ``exit_zero`` (screen rule set 4, DX195): date x instrument, True where the instrument
    can trade that day. There a target of exactly zero is sold in full, not to the band's
    edge; every other target keeps the rule above. The targets must come from
    :func:`positions` with ``exact_zero``, or rounding noise passes for a target.
    """
    target = weights.fillna(0.0).to_numpy(dtype=float)
    b = band.reindex(weights.index).to_numpy(dtype=float)
    can_exit = (
        None
        if exit_zero is None
        else exit_zero.reindex(index=weights.index, columns=weights.columns)
        .eq(True)
        .to_numpy()
    )
    out = np.zeros_like(target)
    cur = np.zeros(target.shape[1])
    for i in range(len(target)):
        if i % rebalance_days == 0:
            gap = target[i] - cur
            move = np.abs(gap) > b[i]  # never when b is inf (no valid return that day)
            cur = cur.copy()
            cur[move] = target[i][move] - np.sign(gap[move]) * b[i]
            if can_exit is not None:
                cur[(target[i] == 0.0) & can_exit[i]] = 0.0
        out[i] = cur
    return pd.DataFrame(out, index=weights.index, columns=weights.columns)


#: one-way bp per unit of turnover: one number, or ticker -> bp (G70)
CostBps = Union[float, Mapping[str, float]]


def cost_label(cost_bps_one_way: Any) -> str:
    """The cost a battery charged, for a report line: "5 bp" or "per ETF, 0.4-3.1 bp"."""
    if isinstance(cost_bps_one_way, dict):
        v = [float(x) for x in cost_bps_one_way.values()]
        return f"per ETF, {min(v):.2g}-{max(v):.2g} bp"
    return f"{cost_bps_one_way:g} bp"


def scale_cost(cost_bps: CostBps, multiple: float) -> CostBps:
    """The same cost at ``multiple`` times its size (the set-3 stress line)."""
    if isinstance(cost_bps, (int, float)):
        return float(cost_bps) * multiple
    return {k: float(v) * multiple for k, v in dict(cost_bps).items()}


def measured_cost(
    universe, rules: ScreenRules, asset_class: str, flat: CostBps
) -> Tuple[CostBps, Dict[str, Any]]:
    """The cost screen rule set 3 charges (UP-29, DX95), and what it was built from.

    An ETF spec: each ETF's measured one-way cost from the latest dated table
    (``alpha_research.backtests.costs.screen_costs``) at an order of the design capital
    over the spec's instruments, floored, with the missing-ETF cost for any ETF the table
    lacks. Any other asset class keeps ``flat``, and the record says so.
    """
    if asset_class != "etf":
        return flat, {
            "model": "flat",
            "reason": f"a {asset_class} spec keeps the flat cost; the band still applies",
        }
    from alpha_research.backtests.costs.screen_costs import etf_costs
    from alpha_research.factory.config import load_factory_config

    return etf_costs(
        list(universe),
        capital=load_factory_config().design_capital(),
        floor_bps=float(rules.cost_floor_bps),
        missing_bps=float(rules.cost_missing_bps),
    )


def portfolio_returns(
    weights: pd.DataFrame,
    r_oo: pd.DataFrame,
    rf: pd.Series,
    *,
    rebalance_days: int,
    cost_bps: CostBps,
    self_financing: bool,
    band: Optional[pd.Series] = None,
    full_exit: bool = False,
) -> pd.DataFrame:
    """Daily gross / net excess returns of trading ``weights`` at the next open.

    Weights decided after the close of t are held over [open t+1, open t+2],
    which ``r_oo`` books on t+2: hence the 2-session shift. Costs are charged
    on the turnover at each open. Long-only books earn returns in excess of rf;
    dollar-neutral (self-financing) books are already excess.

    ``cost_bps`` is one-way bp per unit of turnover: one number for every
    instrument (the screen's default), or a mapping ticker -> bp that charges each
    instrument its own cost (G70; every column of ``r_oo`` needs a value).

    ``band``: the no-trade band per date (:func:`band_width`, screen rule set 3); the
    book, its turnover and its cost are then those of :func:`banded_held`.
    ``full_exit`` (screen rule set 4): inside the band, a target of zero is sold in full.
    """
    w = weights.reindex(columns=r_oo.columns).fillna(0.0)
    w = (
        held(w, rebalance_days)
        if band is None
        else banded_held(
            w, rebalance_days, band, exit_zero=r_oo.notna() if full_exit else None
        )
    )
    ret = r_oo if self_financing else r_oo.sub(rf, axis=0)
    gross = (w.shift(2) * ret).sum(axis=1, min_count=1)
    dw = w.diff().abs()
    turnover = dw.sum(axis=1).shift(2)
    if isinstance(cost_bps, (int, float)):
        net = gross - turnover * cost_bps / 1e4
    else:
        per = pd.Series(dict(cost_bps), dtype=float).reindex(w.columns)
        if per.isna().any():
            missing = sorted(per.index[per.isna()])
            raise ValueError(f"cost_bps has no value for {missing}")
        net = gross - (dw * per).sum(axis=1).shift(2) / 1e4
    return pd.DataFrame({"gross": gross, "net": net, "turnover": turnover}).dropna()


def long_only_book(
    scores: pd.DataFrame, scope: str, n_instruments: int, *, exact_zero: bool = False
) -> Tuple[str, pd.DataFrame]:
    """The screen's long-only book (name, unit-gross positions): long-flat for a
    time-series signal (hold what scores > 0), top third for a cross-sectional one.

    ``exact_zero`` (screen rule set 4): scores that are zero, or equal, up to rounding
    are treated as zero, or equal, as in :func:`positions`."""
    if exact_zero:
        clean = _without_rounding(scores, scores)
        if scope == "cross_sectional":
            clean = _without_rounding(clean.sub(clean.mean(axis=1), axis=0), scores)
        scores = clean
    if scope == "time_series":
        return "long_flat", positions(
            (scores > 0).astype(float).where(scores.notna()), "time_series"
        )
    k = max(1, n_instruments // 3)
    top = scores.rank(axis=1, ascending=False) <= k
    return f"top_{k}", positions(top.astype(float).where(scores.notna()), "time_series")


def empty_book_days(
    scores: pd.DataFrame, prices: pd.DataFrame, kind: str = "continuous"
) -> pd.DatetimeIndex:
    """The days a cross-sectional spec's whole target book is empty although it could
    have held one: a switch that is off (screen rule set 4, DX195).

    A book is empty when :func:`positions` (``exact_zero``) gives every name a target of
    zero: all scores missing, or all equal. Every such day counts, a single one by
    coincidence too, and whether or not the book is rebalanced on it.
    Counted between the first and the last day with a book, so the warm-up and the days
    after an input ends are not a switch, on days with prices for two instruments or more.
    What it therefore cannot see: a switch that is on in one stretch only, or that goes
    off for good. The pre-check asks for those.
    """
    book = positions(scores, "cross_sectional", kind, exact_zero=True)
    holds = (book != 0.0).any(axis=1)
    inside = holds.cummax() & holds[::-1].cummax()[::-1]
    priced = prices.reindex(index=book.index, columns=book.columns).notna()
    return book.index[~holds & inside & (priced.sum(axis=1) >= 2)]


def perf(r: pd.Series) -> Dict[str, Optional[float]]:
    r = r.dropna()
    if len(r) < 20 or r.std() == 0:
        return {"ann_return": None, "ann_vol": None, "sharpe": None}
    vol = float(r.std() * np.sqrt(TRADING_DAYS))
    ann = float(r.mean() * TRADING_DAYS)
    return {"ann_return": ann, "ann_vol": vol, "sharpe": ann / vol}


def turnover_stats(
    scores: pd.DataFrame,
    scope: str,
    kind: str,
    rebalance_days: int,
    *,
    exact_zero: bool = False,
) -> Dict[str, Any]:
    ac1 = scores.apply(lambda c: c.autocorr(1)).mean()
    acr = scores.apply(lambda c: c.autocorr(rebalance_days)).mean()
    w = held(positions(scores, scope, kind, exact_zero=exact_zero), rebalance_days)
    per_day = w.diff().abs().sum(axis=1)
    return {
        "score_autocorr_1d": float(ac1),
        f"score_autocorr_{rebalance_days}d": float(acr),
        "annual_turnover": float(per_day.mean() * TRADING_DAYS),
    }


# ---------------------------------------------------------------------------
# Baselines (factory_config.yaml quick_screen.must_beat_baselines)
# ---------------------------------------------------------------------------


def baseline_scores(
    bundle: SignalBundle, universe, scope: str, asset_class: str = "etf"
) -> Dict[str, pd.DataFrame]:
    tr = (
        futures_label_index(bundle, universe)
        if asset_class == "futures"
        else bundle.etf("tr_index").reindex(columns=universe)
    )
    ew = tr.notna().astype(float).where(tr.notna())
    inv_vol = 1.0 / realized_vol(tr, 63)
    mom = trailing_return(tr, 252, 21)
    if scope == "cross_sectional":
        mom = xs_rank(mom)
    return {"equal_weight": ew, "inverse_vol": inv_vol, "momentum_12_1": mom}


def _residualise(
    scores: pd.DataFrame, base: Dict[str, pd.DataFrame], scope: str
) -> pd.DataFrame:
    """Score with the baselines' linear content removed (per date XS, per instrument TS)."""
    usable = {k: v for k, v in base.items() if v.stack().std() > 0}
    if scope == "cross_sectional":
        out = pd.DataFrame(index=scores.index, columns=scores.columns, dtype=float)
        for t in scores.index:
            X = pd.DataFrame({k: v.loc[t] for k, v in usable.items() if t in v.index})
            y = scores.loc[t]
            frame = pd.concat([y.rename("y"), X], axis=1).dropna()
            frame = frame.loc[:, frame.std() > 0] if len(frame) else frame
            if "y" not in frame or len(frame) < frame.shape[1] + 2:
                continue
            A = np.column_stack(
                [np.ones(len(frame)), frame.drop(columns="y").to_numpy()]
            )
            beta, *_ = np.linalg.lstsq(A, frame["y"].to_numpy(), rcond=None)
            out.loc[t, frame.index] = frame["y"].to_numpy() - A @ beta
        return out
    out = scores.copy() * np.nan
    for col in scores.columns:
        frame = pd.concat(
            {"y": scores[col], **{k: v[col] for k, v in usable.items()}}, axis=1
        ).dropna()
        if len(frame) < 60:
            continue
        A = np.column_stack([np.ones(len(frame)), frame.drop(columns="y").to_numpy()])
        beta, *_ = np.linalg.lstsq(A, frame["y"].to_numpy(), rcond=None)
        out.loc[frame.index, col] = frame["y"].to_numpy() - A @ beta + beta[0]
    return out


# ---------------------------------------------------------------------------
# The battery
# ---------------------------------------------------------------------------

#: the baseline name of a switch spec's own score without the switch (DX195)
UNGATED = "ungated"
#: R^2 this close to 1: the controls reproduce the book, no residual is left to test
REPRODUCED_R2 = 1e-8


def screen_rules_for(manifest: Any) -> ScreenRules:
    """The rule set a spec declares; set 1 needs no config (UP-26)."""
    version = int(getattr(manifest, "gate_rules", 1) or 1)
    if version == 1:
        return SCREEN_RULES_V1
    from alpha_research.factory.config import load_factory_config

    return load_factory_config().screen_rules(version)


def evaluate(
    manifest: SignalManifest,
    bundle: SignalBundle,
    scores: pd.DataFrame,
    *,
    cost_bps: CostBps = 5.0,
    capture: Optional[Callable[[str, Any], None]] = None,
    rules: Optional[ScreenRules] = None,
) -> Dict[str, Any]:
    """Run the full battery; returns a JSON-serialisable dict (``signal_eval.json``).

    ``capture(name, frame)``, when given, receives the intermediate frames the battery
    builds (labels, daily IC, portfolio returns) for the research pack's stages (WP-2.8);
    it never changes a number.

    ``rules`` is the screen rule set (UP-26); by default the one the spec declares
    (``gate_rules``). Under set 1 the output is what it always was, key for key.
    """
    from alpha_research.backtests.stats.spanning import spanning_alpha

    rules = rules or screen_rules_for(manifest)
    rec = capture or (lambda name, value: None)
    universe = list(manifest.target_universe)
    scope, kind, h = manifest.scope, manifest.kind, manifest.primary_horizon
    rb = manifest.rebalance_days
    asset = manifest.asset_class
    scores = scores.reindex(columns=universe)
    adj = label_index(bundle, universe, asset).reindex(scores.index)
    rf = label_rf(bundle, scores.index, asset, days=rules.cash_days)
    # DX195 (screen rule set 4): a target of zero (up to rounding) is sold in full, and a
    # spec with a switch is also compared with its own score without the switch
    full_exit = rules.zero_target == "full_exit"

    def target(s: pd.DataFrame, how: str = "continuous") -> pd.DataFrame:
        return positions(s, scope, how, exact_zero=full_exit)

    switch = getattr(manifest, "switch", None)
    if switch is not None and rules.switch_rule is None:
        raise ValueError(
            f"{manifest.signal_id}: the spec declares `switch:`, which screen rule set "
            f"{rules.version} does not read; declare the current `gate_rules`"
        )
    fwd = {k: forward_excess_returns(adj, rf, k) for k in HORIZONS}
    r_oo = open_to_open_returns(adj)
    # How the books are costed: sets 1 and 2 hold the target and charge the flat cost;
    # set 3 trades inside a no-trade band and charges each ETF its measured cost (UP-29)
    band = band_width(r_oo, rules.no_trade_band) if rules.no_trade_band else None
    cost_info: Optional[Dict[str, Any]] = None
    if rules.cost_model == "etf_measured":
        cost_bps, cost_info = measured_cost(universe, rules, asset, cost_bps)
    rec("adj_open", adj)
    rec("risk_free_daily", rf.rename("rf"))
    rec("fwd_excess_primary", fwd[h])
    rec("open_to_open", r_oo)

    horizons = {
        str(k): ic_summary(daily_ic(scores, fwd[k], scope), k, rules.ic_tstat_method)
        for k in HORIZONS
    }
    primary_ic = daily_ic(scores, fwd[h], scope)
    rec("ic_daily_primary", primary_ic)
    gate_col = "rank_ic" if scope == "cross_sectional" else "ic"

    # regime splits on the primary-horizon IC
    halves = np.array_split(primary_ic.index, 2)
    ew_ret = r_oo.mean(axis=1)
    vol = ew_ret.rolling(63, min_periods=63).std()
    high_vol = vol > vol.expanding(min_periods=252).median()
    regimes = {
        "first_half": primary_ic.loc[halves[0], gate_col],
        "second_half": primary_ic.loc[halves[1], gate_col],
        "high_vol": primary_ic[gate_col][
            high_vol.reindex(primary_ic.index, fill_value=False)
        ],
        "low_vol": primary_ic[gate_col][
            ~high_vol.reindex(primary_ic.index, fill_value=True)
        ],
    }

    # portfolios
    self_fin = scope == "cross_sectional"
    sig_pf = portfolio_returns(
        target(scores, kind),
        r_oo,
        rf,
        rebalance_days=rb,
        cost_bps=cost_bps,
        band=band,
        full_exit=full_exit,
        self_financing=self_fin,
    )
    ew_w = positions(scores.notna().astype(float).where(scores.notna()), "time_series")
    ew_pf = portfolio_returns(
        ew_w,
        r_oo,
        rf,
        rebalance_days=rb,
        cost_bps=cost_bps,
        band=band,
        full_exit=full_exit,
        self_financing=False,
    )
    rec("portfolio_signal", sig_pf)
    rec("portfolio_equal_weight", ew_pf)
    portfolios: Dict[str, Any] = {
        "signal": {"gross": perf(sig_pf["gross"]), "net": perf(sig_pf["net"])},
        "equal_weight_long": perf(ew_pf["net"]),
    }
    if scope == "time_series":
        _, lf = long_only_book(scores, scope, len(universe), exact_zero=full_exit)
        lf_pf = portfolio_returns(
            lf,
            r_oo,
            rf,
            rebalance_days=rb,
            cost_bps=cost_bps,
            band=band,
            full_exit=full_exit,
            self_financing=False,
        )
        rec("portfolio_long_flat", lf_pf)
        portfolios["long_flat"] = {
            "gross": perf(lf_pf["gross"]),
            "net": perf(lf_pf["net"]),
        }
    else:
        k = max(1, len(universe) // 3)
        _, tk = long_only_book(scores, scope, len(universe), exact_zero=full_exit)
        tk_pf = portfolio_returns(
            tk,
            r_oo,
            rf,
            rebalance_days=rb,
            cost_bps=cost_bps,
            band=band,
            full_exit=full_exit,
            self_financing=False,
        )
        rec(f"portfolio_top_{k}", tk_pf)
        portfolios[f"top_{k}"] = {
            "gross": perf(tk_pf["gross"]),
            "net": perf(tk_pf["net"]),
        }
        portfolios["top_minus_ew_net"] = perf((tk_pf["net"] - ew_pf["net"]).dropna())
        nq = max(2, min(5, len(universe) // 2))
        q = scores.rank(axis=1, pct=True)
        spread = fwd[h].where(q > 1 - 1 / nq).mean(axis=1) - fwd[h].where(
            q <= 1 / nq
        ).mean(axis=1)
        portfolios["quantile_spread"] = {"n_quantiles": nq, **hac_mean_test(spread, h)}

    # baselines: IC, spanning alpha and incremental IC
    base = baseline_scores(bundle, universe, scope, asset)
    base_rows: Dict[str, Any] = {}
    regressors: Dict[str, pd.Series] = {}
    baseline_rule = rules.baseline_rule(scope)  # ic_and_spanning under rule set 1
    min_t = rules.spanning_min_tstat(scope)  # 0 under rule set 1
    kinds: Dict[str, str] = {}  # how a baseline's score becomes a book, if not as usual
    if switch is not None:
        # the same method without the switch: built here, held like the signal's own
        # book, and judged with the other baselines by one joint alpha (both scopes)
        ungated = compute_ungated_scores(manifest, bundle).reindex(scores.index)
        rec("ungated_scores", ungated)
        base[UNGATED] = ungated
        kinds[UNGATED] = kind
        baseline_rule = "spanning_joint"
        min_t = max(min_t, float(rules.switch_spanning_min_tstat))
    for name, b in base.items():
        b = b.reindex(scores.index)
        b_ic = daily_ic(b, fwd[h], scope)
        b_pf = portfolio_returns(
            target(b, kinds.get(name, "continuous")),
            r_oo,
            rf,
            rebalance_days=rb,
            cost_bps=cost_bps,
            band=band,
            full_exit=full_exit,
            self_financing=self_fin,
        )
        rec(f"baseline_ic_{name}", b_ic)
        rec(f"baseline_portfolio_{name}", b_pf)
        degenerate = b_pf["net"].abs().sum() == 0
        if not degenerate:
            regressors[name] = b_pf["net"]
        span = (
            spanning_alpha(sig_pf["net"], {name: b_pf["net"]})
            if not degenerate
            else {
                "available": False,
                "reason": "baseline has no position in this scope",
            }
        )
        b_mean = (
            float(b_ic[gate_col].mean())
            if gate_col in b_ic and b_ic[gate_col].notna().any()
            else None
        )
        s_mean = float(primary_ic[gate_col].mean())
        ic_ok = b_mean is None or s_mean > b_mean
        span_ok = (not span.get("available")) or span["alpha_tstat"] > min_t
        if baseline_rule != "ic_and_spanning" and not degenerate:
            # the alpha is the only evidence under these rules: a baseline that holds
            # positions but has no regression is not beaten (fail closed)
            span_ok = bool(span.get("available")) and span["alpha_tstat"] > min_t
        base_rows[name] = {
            "ic_mean": b_mean,
            "spanning": span,
            "beaten": bool(
                (ic_ok and span_ok) if baseline_rule == "ic_and_spanning" else span_ok
            ),
        }
        if rules.version > 1:  # what the rule read; rule set 1 keeps its exact keys
            base_rows[name]["ic_beaten"] = bool(ic_ok)
            base_rows[name]["spanning_beaten"] = bool(span_ok)
    resid = _residualise(
        scores, {k: v.reindex(scores.index) for k, v in base.items()}, scope
    )
    rec("residual_scores", resid)
    incremental = ic_summary(daily_ic(resid, fwd[h], scope), h, rules.ic_tstat_method)
    joint = (
        spanning_alpha(sig_pf["net"], regressors)
        if regressors
        else {"available": False, "reason": "no usable baselines"}
    )
    switch_read: Optional[Dict[str, Any]] = None
    if baseline_rule == "spanning_joint":
        # one alpha, against the baselines together: every baseline is beaten or none is
        joint_ok = bool(joint.get("available")) and joint["alpha_tstat"] > min_t
        if switch is not None:
            # fail closed: without the ungated book among the regressors the switch has
            # not been compared with anything, and a book the regressors reproduce has
            # no residual, so its alpha t is rounding noise divided by rounding noise
            reason = None
            if UNGATED not in regressors:
                reason = "the ungated book holds nothing"
            elif not joint.get("available"):
                reason = str(joint.get("reason"))
            elif not joint["r2"] < 1.0 - REPRODUCED_R2:
                reason = "the controls reproduce the book: the switch adds nothing"
            joint_ok = joint_ok and reason is None
            switch_read = {
                "rule": rules.switch_rule,
                "ungated": switch.ungated.model_dump(),
                "min_tstat": min_t,
                "passed": joint_ok,
                **({"reason": reason} if reason else {}),
            }
        for row in base_rows.values():
            row["beaten"] = joint_ok

    stress: Optional[Dict[str, Any]] = None
    if (
        rules.cost_stress_multiple
    ):  # set 3: the net line at a multiple of the cost, not gated
        mult = float(rules.cost_stress_multiple)
        c2 = scale_cost(cost_bps, mult)

        def at_c2(w: pd.DataFrame, sf: bool) -> pd.DataFrame:
            return portfolio_returns(
                w,
                r_oo,
                rf,
                rebalance_days=rb,
                cost_bps=c2,
                self_financing=sf,
                band=band,
                full_exit=full_exit,
            )

        s2 = at_c2(target(scores, kind), self_fin)
        lo_name, lo_w = long_only_book(
            scores, scope, len(universe), exact_zero=full_exit
        )
        reg2 = {
            name: at_c2(
                target(base[name].reindex(scores.index), kinds.get(name, "continuous")),
                self_fin,
            )["net"]
            for name in regressors
        }
        joint2 = (
            spanning_alpha(s2["net"], reg2)
            if reg2
            else {"available": False, "reason": "no usable baselines"}
        )
        stress = {
            "multiple": mult,
            "cost": cost_label(c2),
            "gated": False,
            "signal_net": perf(s2["net"]),
            f"{lo_name}_net": perf(at_c2(lo_w, False)["net"]),
            "spanning_vs_baselines": {
                k: joint2.get(k)
                for k in ("available", "reason", "alpha_annual", "alpha_tstat", "r2")
                if k in joint2
            },
        }
    to = turnover_stats(scores, scope, kind, rb, exact_zero=full_exit)
    if band is not None:
        to["annual_turnover_banded"] = float(
            banded_held(
                target(scores, kind),
                rb,
                band,
                exit_zero=r_oo.notna() if full_exit else None,
            )
            .diff()
            .abs()
            .sum(axis=1)
            .mean()
            * TRADING_DAYS
        )

    return {
        "signal_id": manifest.signal_id,
        "spec_hash": manifest.spec_hash(),
        "scope": scope,
        "kind": kind,
        **({"asset_class": asset} if asset != "etf" else {}),
        **({"gate_rules": rules.version} if rules.version > 1 else {}),
        **(
            {"baseline_rule": {"rule": baseline_rule, "spanning_min_tstat": min_t}}
            if rules.version > 1
            else {}
        ),
        # DX195: present only where a set differs from what sets 1 to 3 do
        **(
            {"cash_accrual": rules.cash_accrual}
            if rules.cash_accrual != "days_360"
            else {}
        ),
        **({"zero_target": rules.zero_target} if full_exit else {}),
        **({"switch": switch_read} if switch_read is not None else {}),
        "primary_horizon": h,
        "rebalance_days": rb,
        "gate_statistic": gate_col,
        "cost_bps_one_way": (
            cost_bps
            if isinstance(cost_bps, (int, float))
            else {k: float(v) for k, v in dict(cost_bps).items()}
        ),
        **({"cost_model": cost_info} if cost_info is not None else {}),
        **(
            {
                "no_trade_band": {
                    "fraction_of_equal_slot": float(rules.no_trade_band),
                    "band_median": float(band[np.isfinite(band)].median()),
                    "n_instruments_median": float(r_oo.notna().sum(axis=1).median()),
                    "starts_flat": True,
                }
            }
            if band is not None
            else {}
        ),
        **({"cost_stress": stress} if stress is not None else {}),
        "sample": {
            "first_score": str(scores.dropna(how="all").index.min().date()),
            "last_score": str(scores.dropna(how="all").index.max().date()),
            "research_clock": str(bundle.research_clock.date()),
            "n_instruments": len(universe),
        },
        "primary": horizons[str(h)][gate_col],
        "horizons": horizons,
        "fold_ic": fold_ic(scores, fwd[h], scope, h),
        "decay": decay(scores, fwd[h], scope, rb),
        "turnover": to,
        "regimes": {k: hac_mean_test(v, h) for k, v in regimes.items()},
        "portfolios": portfolios,
        "baselines": base_rows,
        "beats_baselines": all(r["beaten"] for r in base_rows.values()),
        "incremental_ic": incremental[gate_col],
        "spanning_vs_baselines": joint,
    }


__all__ = [
    "adjusted_open",
    "andrews_lag",
    "daily_ic",
    "decay",
    "evaluate",
    "fold_ic",
    "forward_excess_returns",
    "futures_label_index",
    "hac_mean_test",
    "ic_lag",
    "ic_summary",
    "label_index",
    "label_rf",
    "portfolio_returns",
    "band_width",
    "banded_held",
    "empty_book_days",
    "UNGATED",
    "long_only_book",
    "measured_cost",
    "scale_cost",
    "positions",
    "screen_rules_for",
]
