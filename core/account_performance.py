"""Daily account performance computed on read from end-of-day NAV (dashboard plan A9).

Replaces the ``performance_metrics`` table, which nothing kept filled: ``/performance``
and the performance export now derive their rows from ``pnl_history`` (Flex EOD NAV)
and ``cash_transactions`` (external flows) through the A2 returns engine, so they are
never empty when NAV exists and always agree with ``/performance/analytics``.

One row per NAV date after the first, oldest first:

* ``daily_return`` — time-weighted, flows at end of day (core.returns.daily_twr);
* ``cumulative_return`` — TWR index − 1 since the start of the window;
* ``sharpe_ratio`` / ``sortino_ratio`` / ``max_drawdown`` — over the window up to and
  including that day, with the same formulas as core.performance (252 periods a year,
  risk-free 0), so the last row equals the analytics suite;
* trade statistics — trades executed up to that day; wins and losses are trades with
  a realized P&L (Flex ``fifoPnlRealized``, in base currency).

Results are cached in-process, keyed by a fingerprint of the inputs (row counts, last
dates, sums), so a new or re-imported statement invalidates them by itself.
"""

from collections import OrderedDict
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sqlalchemy import func

from core.models import CashTransaction, PnLHistory, Trade
from core.performance import TRADING_DAYS
from core.returns import daily_twr, load_nav_and_flows

_CACHE_SIZE = 32
_cache: "OrderedDict[Tuple, List[Dict]]" = OrderedDict()


def _finite(x) -> Optional[float]:
    x = float(x)
    return x if np.isfinite(x) else None


def trade_statistics(trades: pd.DataFrame, days: pd.DatetimeIndex) -> pd.DataFrame:
    """Cumulative trade statistics as of each day in ``days``.

    ``trades``: columns ``date`` (trading day) and ``realized`` (base currency).
    """
    cols = [
        "total_trades",
        "winning_trades",
        "losing_trades",
        "win_rate",
        "avg_win",
        "avg_loss",
        "profit_factor",
    ]
    out = pd.DataFrame(0.0, index=days, columns=cols)
    if trades is None or trades.empty or len(days) == 0:
        return out
    t = trades.copy()
    t["date"] = pd.to_datetime(t["date"]).dt.normalize()
    t["realized"] = t["realized"].fillna(0.0)
    daily = pd.DataFrame(
        {
            "n": t.groupby("date").size(),
            "wins": t[t.realized > 0].groupby("date").size(),
            "losses": t[t.realized < 0].groupby("date").size(),
            "gain": t[t.realized > 0].groupby("date")["realized"].sum(),
            "loss": t[t.realized < 0].groupby("date")["realized"].sum(),
        }
    ).fillna(0.0)
    cum = daily.sort_index().cumsum()
    # as of each day: the last cumulative value on or before it
    cum = cum.reindex(cum.index.union(days)).ffill().fillna(0.0).reindex(days)
    closed = cum.wins + cum.losses
    out["total_trades"] = cum.n
    out["winning_trades"] = cum.wins
    out["losing_trades"] = cum.losses
    out["win_rate"] = np.where(closed > 0, cum.wins / closed.where(closed > 0), 0.0)
    out["avg_win"] = np.where(
        cum.wins > 0, cum.gain / cum.wins.where(cum.wins > 0), 0.0
    )
    out["avg_loss"] = np.where(
        cum.losses > 0, cum.loss / cum.losses.where(cum.losses > 0), 0.0
    )
    out["profit_factor"] = np.where(
        cum.loss < 0, cum.gain / cum.loss.abs().where(cum.loss < 0), 0.0
    )
    return out


def performance_rows(
    nav: pd.Series,
    flows: Optional[pd.Series] = None,
    trades: Optional[pd.DataFrame] = None,
    periods_per_year: int = TRADING_DAYS,
) -> List[Dict]:
    """Daily rows (oldest first) from NAV and flows; see the module docstring."""
    r = daily_twr(nav, flows)
    if r.empty:
        return []
    ppy = periods_per_year
    equity = (1.0 + r).cumprod()
    drawdown = equity / equity.cummax() - 1.0
    n = pd.Series(np.arange(1, len(r) + 1), index=r.index, dtype=float)
    mean = r.expanding().mean()
    std = r.expanding().std()  # ddof=1, as pandas .std() in core.performance
    downside = np.sqrt((r.clip(upper=0.0) ** 2).cumsum() / n) * np.sqrt(ppy)
    sharpe = (mean / std * np.sqrt(ppy)).where(std > 0, 0.0)
    sortino = (mean * ppy / downside).where(downside > 0)
    stats = trade_statistics(trades, r.index)

    rows = []
    for i, day in enumerate(r.index):
        enough = i >= 1  # ratios need two returns
        rows.append(
            {
                "date": day.to_pydatetime(),
                "daily_return": _finite(r.iloc[i]),
                "cumulative_return": _finite(equity.iloc[i] - 1.0),
                "sharpe_ratio": _finite(sharpe.iloc[i]) if enough else None,
                "sortino_ratio": _finite(sortino.iloc[i]) if enough else None,
                "max_drawdown": _finite(drawdown.iloc[: i + 1].min()),
                "total_trades": int(stats.total_trades.iloc[i]),
                "winning_trades": int(stats.winning_trades.iloc[i]),
                "losing_trades": int(stats.losing_trades.iloc[i]),
                "win_rate": _finite(stats.win_rate.iloc[i]),
                "avg_win": _finite(stats.avg_win.iloc[i]),
                "avg_loss": _finite(stats.avg_loss.iloc[i]),
                "profit_factor": _finite(stats.profit_factor.iloc[i]),
            }
        )
    return rows


def default_account(db) -> Optional[str]:
    """The account with the most recent end-of-day NAV."""
    row = (
        db.query(PnLHistory.account_id)
        .filter(PnLHistory.net_liquidation.isnot(None))
        .order_by(PnLHistory.date.desc())
        .first()
    )
    return row[0] if row else None


def _fingerprint(db, account_id: str) -> Tuple:
    nav = (
        db.query(
            func.count(PnLHistory.id),
            func.max(PnLHistory.date),
            func.sum(PnLHistory.net_liquidation),
        )
        .filter(
            PnLHistory.account_id == account_id,
            PnLHistory.net_liquidation.isnot(None),
        )
        .one()
    )
    flows = (
        db.query(
            func.count(CashTransaction.id), func.sum(CashTransaction.amount_in_base)
        )
        .filter(
            CashTransaction.account_id == account_id,
            CashTransaction.is_external_flow.is_(True),
        )
        .one()
    )
    trades = (
        db.query(func.count(Trade.id), func.max(Trade.id))
        .filter(Trade.account_id == account_id)
        .one()
    )
    return tuple(nav) + tuple(flows) + tuple(trades)


def _load_trades(db, account_id: str, start, end) -> pd.DataFrame:
    q = db.query(Trade.exec_time, Trade.realized_pnl_base).filter(
        Trade.account_id == account_id
    )
    if start is not None:
        q = q.filter(Trade.exec_time >= start)
    rows = q.all()
    df = pd.DataFrame(rows, columns=["date", "realized"])
    if end is not None and not df.empty:
        df = df[pd.to_datetime(df["date"]).dt.normalize() <= pd.Timestamp(end)]
    return df


def account_performance(
    db,
    account_id: str,
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    currency: Optional[str] = None,
) -> List[Dict]:
    """Rows for an account (oldest first), computed from the DB and cached.

    With ``currency`` the NAV and flows are converted at each day's Flex rate
    (core.returns.load_nav_and_flows), as in ``/performance/analytics``; trade P&L
    stays in base currency.
    """
    key = (account_id, start, end, currency, _fingerprint(db, account_id))
    if key in _cache:
        _cache.move_to_end(key)
        return _cache[key]
    nav, flows = load_nav_and_flows(db, account_id, start, end, currency=currency)
    rows = performance_rows(nav, flows, _load_trades(db, account_id, start, end))
    _cache[key] = rows
    while len(_cache) > _CACHE_SIZE:
        _cache.popitem(last=False)
    return rows


def clear_cache() -> None:
    _cache.clear()
