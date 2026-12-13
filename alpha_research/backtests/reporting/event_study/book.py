"""What an event study reads: one book's saved daily frames, and a window of calendar days (G116).

Nothing here runs a backtest. :func:`load_run` reads the frames a pool review saved. The loss by holding
repeats the review engine's own arithmetic one holding at a time, and :func:`holding_returns` refuses a
run whose holdings do not add up to its recorded net return.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

import pandas as pd
import yaml

from alpha_research.backtests.run_manager import DEFAULT_RUN_ROOT
from alpha_research.backtests.strategies.manifest import (
    ExecutionConvention,
    StrategyManifest,
    load_manifest,
)
from alpha_research.research_pack.stages import StageStore

#: the 60/40 every return chart carries (owner, 2026-12-12)
MIX = {"SPY": 0.6, "IEF": 0.4}
RESIDUAL = "interest minus costs"
#: largest gap allowed between a day's holdings plus interest and the recorded net return
TOLERANCE = 1e-9

COSTS = {
    "ibkr_tiered": "IBKR Tiered commission + {bps:g} bps slippage",
    "ibkr_fixed": "IBKR Fixed commission + {bps:g} bps slippage",
    "proportional": "{bps:g} bps of the amount traded",
}
FILLS = {
    ExecutionConvention.T1_OPEN: "decided at the close, filled at the next open",
    ExecutionConvention.T1_CLOSE: "decided at the close, filled at the next close",
    ExecutionConvention.T_CLOSE: "decided and filled at the same close",
}


class EventStudyError(ValueError):
    """The run or the window cannot be drawn as asked; the message says why."""


def day(ts: pd.Timestamp) -> str:
    return f"{ts.day} {ts:%b %Y}"


@dataclass(frozen=True)
class Book:
    """One book's daily frames. ``net`` is enough for the return, macro and liquidity panels; the
    price, position and loss panels need the rest."""

    name: str
    net: pd.Series
    weights: Optional[pd.DataFrame] = None  # the engine's: held from the day's fill on
    prices: Optional[pd.DataFrame] = None  # closes, dividends reinvested
    opens: Optional[pd.DataFrame] = None  # same basis; set only when trades fill there
    cash_rate: Optional[pd.Series] = None  # daily rate on uninvested cash
    sleeves: Mapping[str, Sequence[str]] = field(default_factory=dict)
    cash: Sequence[str] = ()  # cash ETFs
    replay: Optional[pd.Series] = None  # net returns of the integer-share replay
    about: str = ""  # what the book is, in its manifest's words
    run: str = ""  # run id
    made: str = ""  # when the run was made
    saved: str = ""  # when its daily frames were written
    costs: str = "costs not stated"
    trading: str = ""  # rebalance and fill, in words

    @property
    def holdings(self) -> List[str]:
        return [c for c in self.weights.columns if c not in self.cash]

    def groups(self) -> Dict[str, List[str]]:
        """Sleeve -> holdings. A holding no sleeve names stands under ``other``; without sleeves, all in one."""
        if not self.sleeves:
            return {"holdings": self.holdings}
        named = {
            s: [t for t in tickers if t in self.holdings]
            for s, tickers in self.sleeves.items()
        }
        rest = sorted(set(self.holdings) - {t for ts in named.values() for t in ts})
        return {s: ts for s, ts in {**named, "other": rest}.items() if ts}


def _sleeves(manifest: StrategyManifest) -> Dict[str, List[str]]:
    if manifest.params.get("sleeves"):
        return {s: list(ts) for s, ts in manifest.params["sleeves"].items()}
    classes = manifest.construction.asset_classes if manifest.is_composite else {}
    out: Dict[str, List[str]] = {}
    for ticker, name in classes.items():
        out.setdefault(name, []).append(ticker)
    return out


def load_run(run: str | Path) -> Book:
    """The book of one pool review: a run id under ``data/backtest_runs``, or the run's folder."""
    folder = Path(run) if Path(run).is_dir() else Path(DEFAULT_RUN_ROOT) / str(run)
    store = StageStore(folder)

    def saved(stage: str, name: str):
        try:
            return store.get(stage, name)
        except (FileNotFoundError, KeyError):
            return None

    net = saved("05_portfolio", "vectorized_returns")
    if net is None:
        raise EventStudyError(
            f"{folder.name}: no saved daily frames. An event study reads the stages of a pool review; write "
            "them with `python -m alpha_research.research_pack build <its manifest.yaml> --run "
            f"{folder.name}`"
        )
    manifest = load_manifest(folder / "manifest_snapshot.yaml")
    if manifest.futures_roots:
        raise EventStudyError(
            f"{folder.name}: a book with futures is not supported: a future ties up no cash, so the cash and "
            "the loss by holding drawn here would be wrong"
        )
    config = yaml.safe_load((folder / "config.yaml").read_text(encoding="utf-8"))
    cash = manifest.params.get("cash_instruments") or (
        manifest.construction.cash_instruments if manifest.is_composite else []
    )
    fill = manifest.rebalance.execution_convention
    cost = manifest.cost_model
    costs = COSTS.get(cost.id, f"cost model {cost.id or 'default'}, {{bps:g}} bps")
    return Book(
        name=manifest.name,
        net=net,
        weights=saved("05_portfolio", "effective_weights"),
        prices=saved("01_data", "prices"),
        opens=saved("01_data", "opens")
        if fill is ExecutionConvention.T1_OPEN
        else None,
        cash_rate=saved("01_data", "rf_daily"),
        sleeves=_sleeves(manifest),
        cash=tuple(cash),
        replay=saved("05b_native", "native_returns_design"),
        about=" ".join(manifest.description.split()),
        run=str(config.get("run_id", folder.name)),
        made=str(config.get("created_at", ""))[:10],
        saved=str(store.manifest()["written_at"])[:10],
        costs=costs.format(bps=cost.bps),
        trading=f"{manifest.rebalance.frequency} rebalance, {FILLS[fill]}",
    )


@dataclass(frozen=True)
class Window:
    """Every calendar day from ``start`` to ``end``, and the run's trading days among them."""

    calendar: pd.DatetimeIndex
    sessions: pd.DatetimeIndex

    @classmethod
    def of(cls, book: Book, start: str, end: str) -> "Window":
        lo, hi = pd.Timestamp(start), pd.Timestamp(end)
        first, last = book.net.index[0], book.net.index[-1]
        if not first <= lo < hi <= last:
            raise EventStudyError(
                f"the window {lo.date()} to {hi.date()} must lie inside the run's data, "
                f"{first.date()} to {last.date()}"
            )
        sessions = book.net.loc[lo:hi].index
        if len(sessions) < 2:
            raise EventStudyError(
                f"only {len(sessions)} trading day from {lo.date()} to {hi.date()}"
            )
        return cls(pd.date_range(lo, hi, freq="D"), sessions)

    @property
    def closed(self) -> pd.DatetimeIndex:
        return self.calendar.difference(self.sessions)

    @property
    def base(self) -> pd.Timestamp:
        """The first trading day: every level is 100 at its close, every profit starts at 0 there."""
        return self.sessions[0]

    def joined(self, daily: pd.Series) -> pd.Series:
        """One slot per calendar day, a value only on a trading day: the gaps break the line."""
        return daily.reindex(self.sessions).reindex(self.calendar)

    def dots(self, weekly: pd.Series) -> pd.Series:
        """One slot per calendar day, a value on the day the series is dated, trading day or not."""
        return weekly.reindex(self.calendar)

    def absent(self, daily: pd.Series) -> pd.DatetimeIndex:
        """The trading days this series has no value for."""
        values = daily.reindex(self.sessions)
        return values.index[values.isna()]

    def labels(self) -> List[str]:
        """One date label per calendar day; the year is in it when the window crosses a year end."""
        month = "%b" if self.calendar[0].year == self.calendar[-1].year else "%b %Y"
        return [f"{d:%a} {d.day} {d:{month}}" for d in self.calendar]

    def span(self) -> str:
        return f"{day(self.calendar[0])} to {day(self.calendar[-1])}"

    def headline(self) -> str:
        m, n = len(self.calendar), len(self.sessions)
        return (
            f"DAILY on a calendar axis, {self.span()}: {m} calendar days, {n} trading days = {n} dots per "
            "line. Closed days (white bands, grey labels) have no dot and the line is broken there."
        )


def level(returns: pd.Series, window: Window) -> pd.Series:
    """Growth since the window's first close, which is 100."""
    later = (1 + returns.reindex(window.sessions).iloc[1:]).cumprod() * 100
    return pd.concat([pd.Series({window.base: 100.0}), later])


def turnover(weights: pd.DataFrame) -> pd.Series:
    """Bought plus sold, as a share of the book; the first row is the entry."""
    change = weights.diff().abs()
    change.iloc[0] = weights.iloc[0].abs()
    return change.sum(axis=1)


def trades(book: Book, window: Window) -> pd.Series:
    """Fill date -> bought plus sold, for the window. A weight filled at a close shows from the next day."""
    moved = turnover(book.weights)
    if book.opens is None:
        moved = moved.shift(-1)
    moved = moved.reindex(window.sessions)
    return moved[moved > TOLERANCE]


def holding_returns(book: Book) -> pd.DataFrame:
    """Each holding's part of the book's daily return, by the review engine's arithmetic.

    Filled at the open, a day has two legs: yesterday's weight earns the overnight gap, today's weight
    earns open to close. Filled at a close, today's weight earns close to close. The parts plus interest on
    cash must equal the recorded net return; a day with a trade or borrowed cash may fall short of them by
    its cost, which the saved frames do not hold.
    """
    w = book.weights
    prices = book.prices.reindex(columns=w.columns)
    if book.opens is None:
        parts = w * prices.ffill().pct_change(fill_method=None).reindex(w.index)
    else:
        opens = book.opens.reindex(index=prices.index, columns=w.columns)
        overnight = (opens / prices.shift(1) - 1).reindex(w.index)
        intraday = (prices / opens - 1).reindex(w.index)
        parts = (w.shift(1) * overnight).fillna(0.0) + (w * intraday).fillna(0.0)
    parts = parts.fillna(0.0)
    cash = 1 - w.sum(axis=1)
    rate = (
        0.0
        if book.cash_rate is None
        else book.cash_rate.reindex(w.index).ffill().fillna(0.0)
    )
    cost = parts.sum(axis=1) + cash * rate - book.net
    free = (turnover(w) <= TOLERANCE) & (cash >= 0)
    wrong = (cost < -TOLERANCE) | (free & (cost > TOLERANCE))
    if wrong.any():
        worst = cost[wrong].abs().idxmax()
        raise EventStudyError(
            f"{book.run or book.name}: the holdings do not add up to the recorded net return on "
            f"{wrong.sum()} days (worst {worst.date()}: off by {cost[worst]:.1e}), so a loss by holding "
            "would be wrong"
        )
    return parts


def profit_by_holding(book: Book, window: Window) -> pd.DataFrame:
    """Each holding's running profit since the window's first close, in % of the book's value then.

    A day's part counts at the size the book had that morning, so the columns add up to the book's own
    return over the window. What the holdings leave over is :data:`RESIDUAL`.
    """
    value = level(book.net, window)
    daily = holding_returns(book).reindex(window.sessions).mul(value.shift(1), axis=0)
    daily[RESIDUAL] = value.diff() - daily.sum(axis=1)
    daily.iloc[0] = 0.0
    return daily.cumsum()


def mix_level(prices: pd.DataFrame, window: Window) -> pd.Series:
    """The 60/40 at 100 on the window's first close: reset to its weights at each month-end close, no costs."""
    px = prices[list(MIX)].dropna()
    if px.empty:
        return pd.Series(float("nan"), index=window.sessions)
    share = pd.Series(MIX)
    value, anchor, out = 1.0, px.iloc[0], []
    for _, month in px.groupby(px.index.to_period("M")):
        out.append(value * (month / anchor).dot(share))
        value, anchor = out[-1].iloc[-1], month.iloc[-1]
    grown = pd.concat(out).reindex(window.sessions)
    return grown / grown.loc[window.base] * 100


def benchmark_prices(book: Book, window: Window) -> Tuple[pd.DataFrame, str]:
    """SPY and IEF closes with dividends reinvested, and where they come from."""
    if book.prices is not None and set(MIX) <= set(book.prices.columns):
        return book.prices[list(MIX)], "the run's saved prices"
    from alpha_research.quant_data import research

    frame = research.load_wide(
        "etf_bars",
        list(MIX),
        window.base - pd.DateOffset(months=2),
        window.calendar[-1],
        fields=["tr_index"],
    )["tr_index"]
    return frame, "the ETF lake, signed off " + signed_off(frame.attrs)


def signed_off(attrs: Mapping) -> str:
    """Sign-off dates of a facade read (``dataset@2026-12-01T…`` -> ``2026-12-01``)."""
    return ", ".join(sorted({v.split("@")[-1][:10] for v in attrs["verification"]}))


def loss_table(book: Book, window: Window) -> pd.DataFrame:
    """Profit by holding at the book's low and at the window's end, the largest loss at the low first.

    Both, because a rebound can hide who did the damage: in March 2020 the inflation-linked bonds had cost run
    d8cba4eb the most at its low, and had won nearly all of it back by the end of the month.
    """
    profit = profit_by_holding(book, window)
    total = level(book.net, window) - 100
    low = total.idxmin()
    at_low = f"profit at the low, {day(low)}, %"
    at_end = f"profit at the end, {day(window.sessions[-1])}, %"
    sleeve = {t: s for s, ts in book.groups().items() for t in ts}
    w = book.weights.reindex(window.sessions) * 100
    px = book.prices.reindex(window.sessions)
    rows = [
        {
            "holding": t,
            at_low: profit.at[low, t],
            at_end: profit[t].iloc[-1],
            "weight, first day %": w[t].iloc[0],
            "weight, last day %": w[t].iloc[-1],
            "price change %": (px[t].iloc[-1] / px[t].iloc[0] - 1) * 100,
            "sleeve": sleeve.get(t, "cash"),
        }
        for t in w.columns
        if w[t].abs().max() > 0
    ]
    table = pd.DataFrame(rows).sort_values([at_low, at_end], ignore_index=True)
    for label, values in ((RESIDUAL, profit[RESIDUAL]), ("the book", total)):
        table.loc[len(table)] = {
            "holding": label,
            at_low: values[low],
            at_end: values.iloc[-1],
        }
    return table


def worst_stretches(net: pd.Series, count: int = 3) -> pd.DataFrame:
    """The deepest drawdowns: peak, trough, the day the peak was regained, depth, calendar days to the trough."""
    value = (1 + net).cumprod()
    high = value.cummax().clip(lower=1.0)
    under = value < high
    rows: List[dict] = []
    for _, spell in value[under].groupby((~under).cumsum()[under]):
        first = value.index.get_loc(spell.index[0])
        last = value.index.get_loc(spell.index[-1])
        # a book that starts with a loss has its peak before its first saved day
        peak, trough = value.index[max(first - 1, 0)], spell.idxmin()
        rows.append(
            {
                "peak": peak.date(),
                "trough": trough.date(),
                "regained": value.index[last + 1].date()
                if last + 1 < len(value)
                else "not yet",
                "depth %": (spell.min() / high[trough] - 1) * 100,
                "days to trough": (trough - peak).days,
            }
        )
    columns = ["peak", "trough", "regained", "depth %", "days to trough"]
    table = pd.DataFrame(rows, columns=columns)
    return table.sort_values("depth %", ignore_index=True).head(count)
