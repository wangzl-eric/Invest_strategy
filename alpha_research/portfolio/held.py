"""What a saved book really held, and what each holding earned over a stretch (G309).

Accounting on what a recorded run saved: nothing is run again as a test, no look and no trial, and nothing is
written. A book has holdings here only when they prove themselves: holdings times returns, minus costs, must give
the saved net series back, to :data:`PROOF` on every day. A book that fails gets no holdings.

Three kinds of saved file can be proved:

===========================  ====================================================================================
``portfolio_<name>.parquet``  a screen: rebuilt from the saved scores by the screen's own booking functions
                              (:mod:`alpha_research.signals.evaluate`), in the rules the run recorded
``returns_gated.parquet``     a condition test on a book: the saved targets through the review engine again
``daily_returns.parquet``     a formal review that saved its replay in whole shares: the saved shares and fills
(or ``equity_curve.parquet``)
===========================  ====================================================================================

**What is handed back.** ``weights`` is what the book held, as a share of its capital. ``stakes`` and ``returns``
are the accounting: ``stakes * returns`` is what each holding earned that day, above cash, and ``costs`` is what was
paid. A book that trades inside the day has two columns a holding, ``(holding, leg)``. :func:`earned_by_holding`
splits a stretch with them.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import pandas as pd

from alpha_research.signals import evaluate as ev

#: the largest daily difference between the rebuilt and the saved series
PROOF = 1e-9
#: the row of :func:`earned_by_holding` that holds what was paid
COSTS = "costs"
#: the column of a book that pays or earns on its cash balance
INTEREST = "interest on cash"
GATED = "returns_gated.parquet"
REVIEW = ("daily_returns.parquet", "equity_curve.parquet")


@dataclass(frozen=True, eq=False)
class Held:
    """A saved book's holdings, or why it has none."""

    proof: bool
    difference: Optional[float] = None  # the largest daily one; None when not rebuilt
    reason: str = ""  # why there is no proof
    #: date x holding: the share of capital held. A screen's: held for that day's return. A review's: at its close
    weights: Optional[pd.DataFrame] = None
    stakes: Optional[
        pd.DataFrame
    ] = None  # the shares that earned; (holding, leg) or holding
    returns: Optional[pd.DataFrame] = None  # what 1 of each stake earned, above cash
    costs: Optional[pd.Series] = None  # paid that day, a share of capital, positive
    net: Optional[pd.Series] = None  # (stakes * returns).sum(1) - costs


@dataclass(frozen=True)
class _Rebuilt:
    weights: pd.DataFrame
    stakes: pd.DataFrame
    returns: pd.DataFrame  # as the run booked them: what the proof reads
    costs: pd.Series
    net: pd.Series  # the run's saved series
    off_cash: pd.DataFrame  # as handed out: above the full bill


class _NoProof(ValueError):
    """The book cannot be rebuilt from what was saved."""


def by_holding(stakes: pd.DataFrame, returns: pd.DataFrame) -> pd.DataFrame:
    """What each holding earned each day: stakes times returns, the legs of one holding added up."""
    parts = (stakes * returns.reindex_like(stakes)).fillna(0.0)
    if isinstance(parts.columns, pd.MultiIndex):
        parts = parts.T.groupby(level=0, sort=False).sum().T
    return parts


def earned_by_holding(
    weights: pd.DataFrame,
    returns: pd.DataFrame,
    costs: pd.Series,
    stretch: pd.DatetimeIndex,
) -> pd.Series:
    """What each holding earned over ``stretch``, and what was paid, adding up to the book's total return over it.

    ``weights`` are the stakes that earned (:attr:`Held.stakes`). A day's part counts at the size the book had that
    morning, so the rows add up to the compounded total (the rule of the event study's ``profit_by_holding``). For a
    book held ``k`` times as large, hand in ``weights * k`` and ``costs * k``. Every session of the stretch must be
    one the book has; a stretch is never cut.
    """
    if len(stretch) == 0:
        raise ValueError("an empty stretch")
    absent = stretch.difference(weights.index).union(stretch.difference(costs.index))
    if len(absent):
        raise ValueError(
            f"the book has no value on {len(absent)} sessions of the stretch"
        )
    parts = by_holding(weights.loc[stretch], returns.loc[stretch])
    paid = costs.loc[stretch]
    net = parts.sum(axis=1) - paid
    morning = (1.0 + net).cumprod().shift(1, fill_value=1.0)
    out = parts.mul(morning, axis=0).sum()
    out[COSTS] = -float((paid * morning).sum())
    return out


def book_file(saved: Path, key: str) -> Path:
    """The saved file of one book of the basket desk, from the file its card's cover reads and the book's key.

    A screen saves two books beside each other (``.ls`` and ``.long``); every other run has one, the cover's own.
    """
    saved = Path(saved)
    if not saved.name.startswith("portfolio_"):
        return saved
    if key.endswith(".ls"):
        return saved.with_name("portfolio_signal.parquet")
    for file in sorted(saved.parent.glob("portfolio_*.parquet")):
        if re.fullmatch(r"portfolio_(long_flat|top_\d+)", file.stem):
            return file
    return saved


def held(
    book: Path,
    *,
    bill: Optional[pd.Series] = None,
    shown: Optional[pd.Series] = None,
) -> Held:
    """The holdings of the book saved in ``book``, with its proof.

    ``bill`` is the bill rate a session that stands for cash. Without it, the run's own saved rate is used. ``shown``
    is the series a page shows for this book, above cash. When handed in, the holdings must give it back too, on
    every day the book has (but the first one a review saved), or there is no proof.
    """
    book = Path(book)
    try:
        if not book.is_file():
            raise _NoProof("no saved file for this book")
        if book.name.startswith("portfolio_") and book.suffix == ".parquet":
            r, first_day = _screen(book, bill), None
        elif book.name == GATED:
            r, first_day = _gated(book, bill), None
        elif book.name in REVIEW:
            r, first_day = _replay(book.parent, bill)
        else:
            raise _NoProof("the run saved daily returns only, no holdings")
    except _NoProof as exc:
        return Held(False, reason=str(exc))
    except (OSError, KeyError, ValueError) as exc:
        return Held(False, reason=f"cannot be rebuilt: {type(exc).__name__}: {exc}")

    booked = by_holding(r.stakes, r.returns).sum(axis=1) - r.costs
    saved = r.net.dropna()
    if not saved.index.isin(booked.index).all():
        return Held(False, reason="the rebuilt book lacks days the saved one has")
    difference = float((booked.reindex(saved.index) - saved).abs().max())
    if not difference <= PROOF:
        return Held(False, difference, "the holdings do not give the saved series back")

    days = saved.index
    stakes, returns, costs = (
        r.stakes.loc[days],
        r.off_cash.loc[days],
        r.costs.loc[days],
    )
    net = by_holding(stakes, returns).sum(axis=1) - costs
    if shown is not None:
        on = shown.dropna().index.intersection(net.index)
        if first_day is not None:
            on = on.drop(first_day, errors="ignore")
        lacking = shown.dropna().index.difference(net.index)
        if len(on) == 0 or len(lacking):
            return Held(False, difference, "the series shown has days the book has not")
        apart = float((net.reindex(on) - shown.reindex(on)).abs().max())
        if not apart <= PROOF:
            reason = (
                f"not the series shown: they differ by up to {apart:.1e} on some day"
            )
            return Held(False, apart, reason)
    return Held(
        True, difference, "", r.weights.loc[days], stakes, returns, costs, net=net
    )


# ----------------------------------------------------------------------------- a screen
def _need(path: Path) -> Path:
    if not path.exists():
        raise _NoProof(f"the run did not save {path.parent.name}/{path.name}")
    return path


def _told(path: Path) -> Dict[str, Any]:
    return json.loads(_need(path).read_text(encoding="utf-8"))


def _bill_of_run(stages: Path, index: pd.DatetimeIndex) -> Optional[pd.Series]:
    """DTB3 / 252 a session from the run's own saved inputs, as the basket takes it off."""
    file = stages / "01_data/fred.value.parquet"
    if not file.exists():
        return None
    frame = pd.read_parquet(file)
    if "DTB3" not in frame:
        return None
    rate = frame["DTB3"]
    rate = rate.reindex(index.union(rate.index)).ffill().reindex(index)
    return (rate / 100.0 / 252).fillna(0.0)


def _screen(book: Path, bill: Optional[pd.Series]) -> _Rebuilt:
    stages, name = book.parents[1], book.stem[len("portfolio_") :]
    told = _told(stages.parent / "signal_eval.json")
    label = pd.read_parquet(_need(stages / "04_eval/open_to_open.parquet"))
    taken = pd.read_parquet(_need(stages / "04_eval/risk_free_daily.parquet")).iloc[
        :, 0
    ]
    scores = pd.read_parquet(_need(stages / "03_scores/scores.parquet"))
    scores = scores.reindex(index=label.index, columns=label.columns)
    scope = told["scope"]
    if name == "signal":
        target = ev.positions(scores, scope, told["kind"])
        self_financing = scope == "cross_sectional"
    else:
        made, target = ev.long_only_book(scores, scope, len(label.columns))
        if made != name:
            raise _NoProof(f"the screen's long-only book is {made}, not {name}")
        self_financing = False
    days = int(told["rebalance_days"])
    slot = (told.get("no_trade_band") or {}).get("fraction_of_equal_slot")
    band = ev.band_width(label, slot) if slot else None
    kept = ev.held(target, days) if band is None else ev.banded_held(target, days, band)
    again = ev.portfolio_returns(
        target,
        label,
        taken,
        rebalance_days=days,
        cost_bps=told["cost_bps_one_way"],
        self_financing=self_financing,
        band=band,
    )
    weights = kept.shift(2).fillna(0.0)  # decided after t, earns from t+2
    costs = (again["gross"] - again["net"]).reindex(label.index).fillna(0.0)
    returns = label if self_financing else label.sub(taken, axis=0)
    off_cash = returns
    # a book that ties up money gives up the whole bill, where the screen took off a part of it
    funded = told.get("asset_class") != "futures" and (
        name != "signal" or scope == "time_series"
    )
    if funded and taken.any():
        full = bill if bill is not None else _bill_of_run(stages, label.index)
        if full is not None:
            off_cash = label.sub(full.reindex(label.index).fillna(0.0), axis=0)
    net = pd.read_parquet(book)["net"]
    return _Rebuilt(weights, weights, returns, costs, net, off_cash)


# ----------------------------------------------------------------------------- a condition test on a book
def _gated(book: Path, bill: Optional[pd.Series]) -> _Rebuilt:
    """The gated book of a condition test: its saved targets through the review engine, as the test booked them."""
    from alpha_research.backtests.costs.ibkr import COST_MODELS, IBKRFixedCost
    from alpha_research.factory.config import load_factory_config
    from alpha_research.review.engine import run_weights_backtest

    stages = book.parents[1]
    told = _told(stages.parent / "condition_eval.json")
    said = re.fullmatch(
        r"(\w+) \+ ([\d.]+) bps slippage", str(told.get("cost_model", ""))
    )
    if not said:
        raise _NoProof("the run does not say what costs it charged")
    fee, slippage = COST_MODELS[said[1]], float(said[2])
    targets = pd.read_parquet(_need(stages / "03_scores/weights_gated.parquet"))
    tr, close, open_ = (
        pd.read_parquet(_need(stages / f"01_data/etf_bars.{f}.parquet"))
        for f in ("tr_index", "close", "open")
    )
    adj = open_ * tr / close
    rate = _bill_of_run(stages, tr.index)
    if rate is None:
        raise _NoProof("the run did not save its bill rate")
    config = load_factory_config()
    spread = config.financing_spread()
    cols = list(targets.columns)
    charge = {}
    cost_fn = None
    if fee is not None:
        model = IBKRFixedCost(nav=config.design_capital(), slippage_bps=slippage, **fee)

        def charged(dw, px):  # the engine's charge, kept as it is charged
            charge["paid"] = model(dw, px)
            return charge["paid"]

        cost_fn = charged

    res = run_weights_backtest(
        targets[cols],
        tr[cols],
        shift_bars=1,
        open_prices=adj[cols],
        cash_rate=rate,
        financing_spread=spread,
        cost_bps=slippage,
        cost_fn=cost_fn,
    )
    w = res.weights
    days = w.index
    before = w.shift(1).fillna(0.0)
    if cost_fn is None:
        dw = w.diff().abs()
        dw.iloc[0] = w.iloc[0].abs()
        paid = dw.sum(axis=1) * slippage / 1e4
    else:
        paid = charge["paid"].reindex(days).fillna(0.0)
    px = tr[cols].sort_index()
    at_open = adj[cols].reindex(index=px.index, columns=cols)
    overnight = (at_open / px.shift(1) - 1.0).reindex(days).fillna(0.0)
    intraday = (px / at_open - 1.0).reindex(days).fillna(0.0)
    cash = 1.0 - w.sum(axis=1)
    rf = rate.reindex(days).ffill().fillna(0.0)
    interest = rf.where(cash >= 0, rf + spread / ev.TRADING_DAYS)
    full = rf if bill is None else bill.reindex(days).fillna(0.0)

    stakes = _legs(
        {"overnight": before, "day": w}, {INTEREST: cash.to_frame(INTEREST)}, days
    )
    returns = _legs(
        {"overnight": overnight, "day": intraday},
        {INTEREST: interest.to_frame(INTEREST)},
        days,
    )
    # above cash: every stake gives the bill up, the one in cash too
    off_cash = returns.copy()
    for column in off_cash.columns:
        if column[1] != "overnight":
            off_cash[column] = off_cash[column] - full
    net = pd.read_parquet(book)["value"]
    # the saved series is a total return: the proof adds nothing and takes nothing off
    return _Rebuilt(w, stakes, returns, paid, net, off_cash)


def _legs(
    per_holding: Dict[str, pd.DataFrame],
    alone: Dict[str, pd.DataFrame],
    days: pd.DatetimeIndex,
) -> pd.DataFrame:
    """``(holding, leg)`` columns from one frame a leg, and columns that are no holding."""
    out = {(t, leg): frame[t] for leg, frame in per_holding.items() for t in frame}
    out.update({(name, "cash"): frame[name] for name, frame in alone.items()})
    return pd.DataFrame(out, index=days)


# ----------------------------------------------------------------------------- a formal review's replay
def _replay(run: Path, bill: Optional[pd.Series]) -> Tuple[_Rebuilt, pd.Timestamp]:
    """The replay in whole shares a review saved: its shares a day, its fills, and the cash that follows.

    A day earns on the shares carried into it (close to close) and on those traded in it (from the price before
    slippage to the close). Commission and slippage are the costs. Cash held into the day earns the run's rate.
    """
    from alpha_research.factory.config import load_factory_config

    if not (run / "replay_trades.parquet").exists():
        raise _NoProof("the review saved no replay in whole shares and no fills")
    told = _told(run / "replay.json")
    if told.get("unit") == "contracts":
        raise _NoProof("a replay in whole contracts is not rebuilt here")
    capital = float(told["design_capital"])
    shares = pd.read_parquet(_need(run / "replay_positions.parquet")).set_index("date")
    fills = pd.read_parquet(run / "replay_trades.parquet")
    days = shares.index
    cols = list(shares.columns)
    file = run / "stages/01_data/prices.parquet"
    if file.exists():
        prices = pd.read_parquet(file)
    else:
        prices = pd.read_parquet(_need(run / "prices.parquet")).set_index("date")
    close = prices.sort_index().ffill().reindex(index=days, columns=cols)
    rates = pd.read_parquet(_need(run / "stages/01_data/rf_daily.parquet")).iloc[:, 0]
    rates = rates.reindex(prices.index.sort_values()).ffill().fillna(0.0)
    rate = rates.reindex(days)
    spread = load_factory_config().financing_spread()

    fills = fills.assign(
        # the price before slippage: a buy filled above it, a sale below it
        value=fills.quantity * fills.price - fills.slippage,
        paid=fills.commission + fills.slippage,
        flow=fills.quantity * fills.price + fills.commission,
    )

    def daily(column: str) -> pd.DataFrame:
        table = fills.pivot_table(
            index="date", columns="symbol", values=column, aggfunc="sum"
        )
        return table.reindex(index=days, columns=cols).fillna(0.0)

    quantity, value = daily("quantity"), daily("value")
    paid = daily("paid").sum(axis=1)
    flow = daily("flow").sum(axis=1)
    if not set(fills.date) <= set(days):
        raise _NoProof("the replay has fills on days it saved no shares for")

    first_fill = fills.date.min() if len(fills) else days[-1]
    cash, equity, earned, paid_on = [], [], [], []
    balance, worth = capital, capital
    for n, day in enumerate(days):
        on = 0.0
        if day > first_fill:  # as the engine: no interest until a fill has been made
            on = float(rate.iloc[n]) + (spread / ev.TRADING_DAYS if balance < 0 else 0)
        cash.append(balance / worth)
        earned.append(on)
        paid_on.append(worth)
        balance += balance * on - float(flow.iloc[n])
        worth = balance + float((shares.iloc[n] * close.iloc[n]).fillna(0.0).sum())
        equity.append(worth)
    morning = pd.Series(paid_on, index=days)
    last_close = prices.sort_index().ffill().shift(1).reindex(index=days, columns=cols)
    carried = shares.shift(1).fillna(0.0)

    share_carried = (carried * last_close).div(morning, axis=0).fillna(0.0)
    share_traded = value.div(morning, axis=0)
    since_close = (close / last_close - 1.0).fillna(0.0)
    since_fill = (quantity * close - value).div(value.where(value != 0)).fillna(0.0)
    stakes = _legs(
        {"carried": share_carried, "traded": share_traded},
        {INTEREST: pd.DataFrame({INTEREST: cash}, index=days)},
        days,
    )
    returns = _legs(
        {"carried": since_close, "traded": since_fill},
        {INTEREST: pd.DataFrame({INTEREST: earned}, index=days)},
        days,
    )
    full = rate if bill is None else bill.reindex(days).fillna(0.0)
    # above cash: what was carried gives the bill up, and so does the cash
    off_cash = returns.copy()
    for column in off_cash.columns:
        if column[1] != "traded":
            off_cash[column] = off_cash[column] - full
    weights = (shares * close).div(pd.Series(equity, index=days), axis=0).fillna(0.0)
    net = pd.read_parquet(_need(run / "daily_returns.parquet"))["returns"]
    rebuilt = _Rebuilt(weights, stakes, returns, paid / morning, net, off_cash)
    return rebuilt, days[0]
