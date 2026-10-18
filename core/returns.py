"""Account returns engine: time-weighted and money-weighted returns with cash flows.

Conventions (owner decisions, dashboard plan A2, 2026-10-18):

* **Flows at end of day.** A deposit or withdrawal reported on day *t* does not earn
  that day's return::

      r_t = (NAV_t - NAV_{t-1} - F_t) / NAV_{t-1}

  where ``F_t`` is the net external flow (deposits +, withdrawals -) reported in
  ``(t-1, t]`` — so a weekend deposit counts on the next NAV day. Only deposits and
  withdrawals are external; dividends, interest, withholding tax and fees are
  performance.
* **Time-weighted return (TWR)** chains the daily returns; drawdown is measured on
  the TWR index, so flows never look like gains or losses.
* **Money-weighted return (MWR)** is the IRR of the investor's cash flows (initial
  NAV in, deposits in, withdrawals out, final NAV out) on an actual/365 day count.
* **Ratios** come from the shared suite ``core.performance`` (also used by the
  research backtests): 252 periods per year, risk-free rate 0 unless given.
  Annualised *return* uses elapsed calendar time, because the Flex NAV series has
  ~261 weekday rows a year (US holidays included).

Pure functions on pandas Series, plus ``load_nav_and_flows`` to read them from the DB.
"""

from datetime import datetime
from typing import Any, Dict, Optional, Tuple

import numpy as np
import pandas as pd

from core.performance import TRADING_DAYS, compute_performance_metrics

DAYS_PER_YEAR = 365.0


def _daily(series: pd.Series) -> pd.Series:
    """Float series on a sorted, tz-naive, midnight DatetimeIndex."""
    s = pd.Series(series, dtype=float)
    s.index = pd.to_datetime(s.index).normalize()
    return s.sort_index()


def flows_per_interval(nav_dates: pd.DatetimeIndex, flows: pd.Series) -> pd.Series:
    """Sum flows into the NAV interval they fall in: (previous NAV date, this NAV date].

    Flows on or before the first NAV date are dropped (they are already in the
    starting NAV); flows after the last NAV date are dropped (not yet valued).
    """
    out = pd.Series(0.0, index=nav_dates)
    if flows is None or len(flows) == 0 or len(nav_dates) == 0:
        return out
    f = _daily(flows)
    f = f[(f.index > nav_dates[0]) & (f.index <= nav_dates[-1])]
    if f.empty:
        return out
    # position of the first NAV date >= flow date
    slots = nav_dates.searchsorted(f.index, side="left")
    return out.add(f.groupby(nav_dates[slots]).sum(), fill_value=0.0)


def daily_twr(nav: pd.Series, flows: Optional[pd.Series] = None) -> pd.Series:
    """Daily time-weighted returns, flows at end of day. Index: NAV dates after the first.

    Days whose previous NAV is not positive have no defined return and are dropped.
    """
    v = _daily(nav).dropna()
    v = v[~v.index.duplicated(keep="last")]
    if len(v) < 2:
        return pd.Series(dtype=float)
    f = flows_per_interval(v.index, flows)
    prev = v.shift(1)
    r = (v - prev - f) / prev
    r = r.iloc[1:]
    return r[prev.iloc[1:] > 0].rename("twr")


def twr_index(returns: pd.Series, base: float = 1.0) -> pd.Series:
    """Growth of ``base`` under the daily returns (the curve drawdown is measured on)."""
    return base * (1.0 + returns).cumprod()


def _xnpv(rate: float, amounts: np.ndarray, years: np.ndarray) -> float:
    return float(np.sum(amounts / (1.0 + rate) ** years))


def money_weighted_return(
    nav: pd.Series, flows: Optional[pd.Series] = None
) -> Dict[str, float]:
    """IRR of the investor's cash flows over the NAV series' span (actual/365).

    Starts at the first positive NAV (an unfunded account has no IRR); flows on that
    day are already in the starting NAV. Returns ``{"annualized": irr, "period":
    (1 + irr) ** years - 1, "years": years}``, NaNs when undefined.
    """
    nan = {"annualized": float("nan"), "period": float("nan"), "years": float("nan")}
    v = _daily(nav).dropna()
    v = v[~v.index.duplicated(keep="last")]
    # Start at the first funded day: a zero NAV before the first deposit has no IRR
    positive = v[v > 0]
    if positive.empty:
        return nan
    v = v[v.index >= positive.index[0]]
    if len(v) < 2:
        return nan
    start, end = v.index[0], v.index[-1]
    years_total = (end - start).days / DAYS_PER_YEAR
    if years_total <= 0:
        return nan

    f = flows_per_interval(v.index, flows)
    f = f[f != 0]
    # Investor's view: money paid in is negative, money taken out (or held) positive
    dates = [start, *f.index, end]
    amounts = np.array([-v.iloc[0], *(-f.to_numpy()), v.iloc[-1]], dtype=float)
    years = np.array([(d - start).days / DAYS_PER_YEAR for d in dates])

    lo, hi = -0.9999, 1.0
    while _xnpv(hi, amounts, years) > 0 and hi < 1e6:
        hi *= 2.0
    f_lo, f_hi = _xnpv(lo, amounts, years), _xnpv(hi, amounts, years)
    if not (np.isfinite(f_lo) and np.isfinite(f_hi)) or f_lo * f_hi > 0:
        return nan
    for _ in range(200):  # bisection: robust, NPV is monotone for these flows
        mid = (lo + hi) / 2.0
        f_mid = _xnpv(mid, amounts, years)
        if abs(f_mid) < 1e-10 * max(1.0, abs(amounts).max()):
            break
        if f_lo * f_mid < 0:
            hi, f_hi = mid, f_mid
        else:
            lo, f_lo = mid, f_mid
    irr = (lo + hi) / 2.0
    return {
        "annualized": irr,
        "period": (1.0 + irr) ** years_total - 1.0,
        "years": years_total,
    }


def portfolio_metrics(
    nav: pd.Series,
    flows: Optional[pd.Series] = None,
    *,
    rf_annual: float = 0.0,
    periods_per_year: int = TRADING_DAYS,
    benchmark: Optional[pd.Series] = None,
) -> Dict[str, Any]:
    """Full metric suite on the TWR series, plus TWR / MWR / flow summaries."""
    returns = daily_twr(nav, flows)
    suite = compute_performance_metrics(
        returns,
        benchmark=benchmark,
        rf_annual=rf_annual,
        periods_per_year=periods_per_year,
    )
    if not suite.get("available"):
        return suite

    v = _daily(nav).dropna()
    days = (returns.index[-1] - v.index[0]).days
    total = float(twr_index(returns).iloc[-1] - 1.0)
    cagr = (1.0 + total) ** (DAYS_PER_YEAR / days) - 1.0 if days > 0 else float("nan")
    f = flows_per_interval(v.index, flows)
    suite["twr"] = {
        "total_return": total,
        "annualized_return": cagr,  # elapsed calendar time
        "start": str(v.index[0].date()),
        "end": str(returns.index[-1].date()),
    }
    suite["money_weighted"] = money_weighted_return(nav, flows)
    suite["flows"] = {
        "net": float(f.sum()),
        "deposits": float(f[f > 0].sum()),
        "withdrawals": float(f[f < 0].sum()),
        "n_flow_days": int((f != 0).sum()),
    }
    return suite


def load_nav_and_flows(
    db,
    account_id: str,
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    currency: Optional[str] = None,
) -> Tuple[pd.Series, pd.Series]:
    """End-of-day NAV (pnl_history) and external flows (cash_transactions).

    In the account's base currency, or in ``currency`` if given: each NAV and each
    flow converted at its own date's Flex rate (core.fx), so returns in that
    currency include the FX move — the investor-in-that-currency view.
    """
    from core.models import CashTransaction, PnLHistory

    q = db.query(PnLHistory.date, PnLHistory.net_liquidation).filter(
        PnLHistory.account_id == account_id,
        PnLHistory.net_liquidation.isnot(None),
    )
    fq = db.query(CashTransaction.report_date, CashTransaction.amount_in_base).filter(
        CashTransaction.account_id == account_id,
        CashTransaction.is_external_flow.is_(True),
    )
    if start is not None:
        q = q.filter(PnLHistory.date >= start)
        fq = fq.filter(CashTransaction.report_date >= start)
    if end is not None:
        q = q.filter(PnLHistory.date <= end)
        fq = fq.filter(CashTransaction.report_date <= end)

    nav_rows = q.order_by(PnLHistory.date).all()
    flow_rows = fq.all()
    nav = pd.Series(
        [r[1] for r in nav_rows],
        index=pd.DatetimeIndex([r[0] for r in nav_rows]),
        dtype=float,
        name="nav",
    )
    flows = pd.Series(
        [r[1] for r in flow_rows],
        index=pd.DatetimeIndex([r[0] for r in flow_rows]),
        dtype=float,
        name="flows",
    )
    if currency:
        from core.fx import FxTable, account_base_currency

        base = account_base_currency(db, account_id)
        if currency != base:
            fx = FxTable.from_db(db)
            nav = fx.convert_series(nav, base, currency).rename("nav")
            flows = fx.convert_series(flows, base, currency).rename("flows")
    return nav, flows
