"""Base book of documented premia (lead goal G101, theme base-book, owner decision DX107, 2026-12-12).

The main line after 28 single-signal screens: a small set of documented premia, fixed before any
data, combined into one book and judged against 60/40. Proposal and thesis:
``alpha_research/research/strategies/base_book_v1/proposal.md``. Seven sleeves, every parameter from
a cited paper or from a recorded spec:

* **core, five asset-class sleeves** (equity, rates, inflation-linked, credit, commodity): the
  recorded core of ``rp_trend_book_v1``, equal risk per ETF inside a sleeve over 63 sessions
  (:func:`~alpha_research.portfolio.allocator.inverse_vol_sleeve`);
* **trend** (:func:`tsmom_sleeve`): Hurst, Ooi & Pedersen (2017), *A Century of Evidence on
  Trend-Following Investing*: per ETF the average sign of its 1-, 3- and 12-month excess return,
  long or short, sized by the inverse of its ex-ante volatility (exponentially weighted, centre of
  mass 60 sessions, as in Moskowitz, Ooi & Pedersen 2012);
* **carry** (:func:`duration_carry_sleeve`): the recorded PASS ``duration_carry_ts_idea049``
  (Koijen, Moskowitz, Pedersen & Vrugt 2018 bond carry): per Treasury bucket the carry plus
  roll-down per unit of duration from the FRED curve, held in proportion to it over its volatility.

The sleeves go to the WP-5.1 allocator unchanged (:func:`~alpha_research.portfolio.allocator.allocate`):
equal risk contribution across the seven sleeves on a Ledoit-Wolf covariance of sleeve returns, each
sleeve's share at most 40%, netted, volatility-targeted, gross and per-ETF caps, the factory drawdown
tiers, idle money in SGOV / BIL. Weights at *t* use data <= *t* only; the review applies the
execution shift (weights contract).
"""

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional, Sequence

import numpy as np
import pandas as pd

from alpha_research.backtests.runners.allocator_book import _tightened
from alpha_research.portfolio.allocator import (
    TRADING_DAYS,
    AllocatorLimits,
    DrawdownRules,
    allocate,
    inverse_vol_sleeve,
)
from alpha_research.review.engine import rebalance_dates
from alpha_research.signals.library.rates import interp_yield

# Hurst, Ooi & Pedersen (2017): 1-, 3- and 12-month lookbacks, equal weights.
TSMOM_LOOKBACKS = (21, 63, 252)
# Moskowitz, Ooi & Pedersen (2012): ex-ante vol from exponentially weighted squared daily
# returns with centre of mass 60 days.
TSMOM_VOL_COM = 60
# duration_carry_ts_idea049 (recorded PASS, spec ac9aa96981da): parameters unchanged.
CARRY_KNOTS = {"DTB3": 0.25, "DGS2": 2.0, "DGS5": 5.0, "DGS10": 10.0, "DGS30": 30.0}
CARRY_ETFS = {
    "SHY": [1.9, 1.9],
    "IEI": [4.6, 4.3],
    "IEF": [8.3, 7.3],
    "TLT": [25.5, 16.8],
    "ZROZ": [27.0, 26.5],
}
RISK_FREE = "DTB3"

DEFAULTS: Dict[str, Any] = {
    "sleeves": {},  # core: class -> ETFs
    "trend": {
        "universe": None,
        "lookbacks": list(TSMOM_LOOKBACKS),
        "vol_com": TSMOM_VOL_COM,
    },
    "carry": {
        "knots": CARRY_KNOTS,
        "etfs": CARRY_ETFS,
        "ffill_limit": 5,
        "vol_window": 63,
    },
    "vol_window": 63,
    "cov_window": 252,
    "max_weight": 0.25,
    "vol_target": None,  # None = factory objective.target_portfolio_vol (a value may only tighten)
    "gross_max": None,  # None = factory risk_limits.max_gross_leverage
    "rebalance": "monthly",
    "cash_instruments": [],
    "drawdown_rules": {},
    "apply_drawdown_tiers": True,
}
UNIT_VOL = (
    0.10  # per-ETF sizing unit inside a sleeve; the allocator rescales each sleeve
)


def _series(
    macro: Optional[Mapping[str, pd.Series]],
    sid: str,
    index: pd.DatetimeIndex,
    limit: int,
) -> pd.Series:
    """A macro series on the trading calendar, forward-filled at most ``limit`` sessions; NaN if absent."""
    s = (macro or {}).get(sid)
    if s is None:
        return pd.Series(np.nan, index=index)
    s = s.dropna()
    return s.reindex(index.union(s.index)).ffill(limit=limit).reindex(index)


def cash_index(
    macro: Optional[Mapping[str, pd.Series]], index: pd.DatetimeIndex
) -> pd.Series:
    """Growth of 1 at the T-bill rate (DTB3, annual %, PIT); flat where the rate is missing.

    One step per session, so the year is 252 steps, as in the review engine (2026-12-13: it was / 360, which
    charged 3.6% a year at a 5% rate; found by session etf-pairs-rv before any run of the book).
    """
    rate = _series(macro, RISK_FREE, index, 5).fillna(0.0) / 100.0 / TRADING_DAYS
    return (1.0 + rate.shift(1).fillna(0.0)).cumprod()


def tsmom_sleeve(
    prices: pd.DataFrame,
    macro: Optional[Mapping[str, pd.Series]],
    tickers: Sequence[str],
    lookbacks: Sequence[int] = TSMOM_LOOKBACKS,
    vol_com: int = TSMOM_VOL_COM,
) -> pd.DataFrame:
    """Time-series momentum (Hurst, Ooi & Pedersen 2017), unit weights per ETF.

    signal = mean over the lookbacks of sign(excess total return over the lookback), in
    {-1, -1/3, 1/3, 1}; weight = signal x 10% / ex-ante vol / live count. An ETF is live once
    every lookback and its vol are defined (row *t* uses prices <= *t*).
    """
    cols = [t for t in tickers if t in prices.columns]
    px = prices[cols].ffill()
    cash = cash_index(macro, px.index)
    signs = []
    for k in lookbacks:
        excess = px / px.shift(int(k)) - (cash / cash.shift(int(k))).values[:, None]
        signs.append(np.sign(excess.where(px.shift(int(k)).notna())))
    signal = sum(signs) / len(signs)  # NaN where any lookback is undefined
    rets = px.pct_change(fill_method=None)
    vol = rets.ewm(com=vol_com, min_periods=vol_com).std() * np.sqrt(TRADING_DAYS)
    raw = signal * UNIT_VOL / vol.where(vol > 0)
    live = raw.notna().sum(axis=1)
    return raw.div(live.where(live > 0), axis=0)


def duration_carry_scores(
    macro: Optional[Mapping[str, pd.Series]],
    index: pd.DatetimeIndex,
    knots: Mapping[str, float] = CARRY_KNOTS,
    etfs: Mapping[str, Sequence[float]] = CARRY_ETFS,
    ffill_limit: int = 5,
) -> pd.DataFrame:
    """Carry + roll-down per unit of duration (percent a year), the recorded IDEA-049 formula.

    ``(y(M) - y(3m) + D (y(M) - y(M - 1))) / D`` on the FRED constant-maturity curve, linear
    between knots, NaN on a day with any knot missing (``signals.library.rates``).
    """
    order = sorted(knots, key=lambda s: float(knots[s]))
    curve = pd.DataFrame(
        {s: _series(macro, s, index, ffill_limit) for s in order}, index=index
    )
    tenors = np.array([float(knots[s]) for s in order])
    funding = interp_yield(tenors, curve, float(tenors[0]))
    out = {}
    for ticker, (maturity, duration) in etfs.items():
        y_m = interp_yield(tenors, curve, float(maturity))
        y_rolled = interp_yield(
            tenors, curve, max(float(maturity) - 1.0, float(tenors[0]))
        )
        out[ticker] = (y_m - funding + float(duration) * (y_m - y_rolled)) / float(
            duration
        )
    return pd.DataFrame(out, index=index)


def duration_carry_sleeve(
    prices: pd.DataFrame,
    macro: Optional[Mapping[str, pd.Series]],
    knots: Mapping[str, float] = CARRY_KNOTS,
    etfs: Mapping[str, Sequence[float]] = CARRY_ETFS,
    ffill_limit: int = 5,
    vol_window: int = 63,
) -> pd.DataFrame:
    """Each Treasury bucket held in proportion to its carry score over its 63-session vol.

    Long a bucket while its carry is positive, short while it is negative (an inverted curve);
    unit weight = score x 10% / vol / live count.
    """
    cols = [t for t in etfs if t in prices.columns]
    scores = duration_carry_scores(
        macro, prices.index, knots, {t: etfs[t] for t in cols}, ffill_limit
    )
    rets = prices[cols].ffill().pct_change(fill_method=None)
    vol = rets.rolling(vol_window).std() * np.sqrt(TRADING_DAYS)
    raw = scores * UNIT_VOL / vol.where(vol > 0)
    raw = raw.where(prices[cols].notna())
    live = raw.notna().sum(axis=1)
    return raw.div(live.where(live > 0), axis=0)


def build_weights(
    prices: pd.DataFrame, macro: Optional[dict], params: Dict[str, Any]
) -> pd.DataFrame:
    """Base-book target weights (unshifted), issued on rebalance and drawdown-tier dates."""
    p = {**DEFAULTS, **(params or {})}
    core: Dict[str, list] = dict(p.get("sleeves") or {})
    if not core:
        raise ValueError("base_book needs params.sleeves (asset class -> ETFs)")
    trend_p = {**DEFAULTS["trend"], **(p.get("trend") or {})}
    carry_p = {**DEFAULTS["carry"], **(p.get("carry") or {})}
    cash = [c for c in p["cash_instruments"] if c in prices.columns]
    tradables = prices.drop(columns=cash)
    base = AllocatorLimits.from_factory_config()
    limits = AllocatorLimits.from_factory_config(
        vol_target=_tightened(p["vol_target"], base.vol_target, "vol_target"),
        gross_max=_tightened(p["gross_max"], base.gross_max, "gross_max"),
    )
    if not p["apply_drawdown_tiers"]:
        limits = AllocatorLimits(
            limits.vol_target,
            limits.max_risk_contribution,
            limits.gross_max,
            (),
            {**limits.sources, "drawdown_tiers": "disabled"},
        )
    sleeves = {
        name: inverse_vol_sleeve(tradables, tickers, int(p["vol_window"]))
        for name, tickers in core.items()
    }
    trend_universe = trend_p.get("universe") or sorted(
        {t for ts in core.values() for t in ts}
    )
    sleeves["trend"] = tsmom_sleeve(
        tradables, macro, trend_universe, trend_p["lookbacks"], int(trend_p["vol_com"])
    )
    sleeves["carry"] = duration_carry_sleeve(
        tradables,
        macro,
        carry_p["knots"],
        carry_p["etfs"],
        int(carry_p["ffill_limit"]),
        int(carry_p["vol_window"]),
    )
    rebal = rebalance_dates(tradables.index, p["rebalance"])
    live_ok = pd.Series(True, index=rebal)
    for w in sleeves.values():
        live_ok &= w.reindex(rebal).notna().any(axis=1).values
    if not live_ok.any():
        raise ValueError("no rebalance date with every sleeve live")
    start = live_ok[live_ok].index[0]
    result = allocate(
        sleeves,
        prices,
        rebal,
        limits,
        cov_window=int(p["cov_window"]),
        max_weight=float(p["max_weight"]) if p["max_weight"] else None,
        cash_instruments=cash,
        rules=DrawdownRules.from_dict(p["drawdown_rules"]),
        start=start,
    )
    weights = result.weights
    for c in prices.columns:  # every universe column present (zeros never traded)
        if c not in weights.columns:
            weights[c] = np.where(weights.notna().any(axis=1), 0.0, np.nan)
    weights = weights[list(prices.columns)]
    diag = result.diagnostics()
    diag["start"] = str(start.date())  # every sleeve live
    issued_rows = weights.dropna(how="all").index
    diag["first_target"] = str(issued_rows[0].date())  # + covariance history
    diag["gated"] = False
    weights.attrs["allocator"] = {
        "diagnostics": diag,
        "sleeve_returns": result.sleeve_returns.loc[start:],
    }
    return weights


__all__ = [
    "CARRY_ETFS",
    "CARRY_KNOTS",
    "DEFAULTS",
    "TSMOM_LOOKBACKS",
    "build_weights",
    "duration_carry_scores",
    "duration_carry_sleeve",
    "tsmom_sleeve",
]
