"""IDEA-102 CTA engine (G161): CME settles only, the definitions of eda_plan.md §0, fixed before any data.

One vendor (DX146/DX147): every price is a CME settle from the Databento chains (cme, cme_ext, cme_fx), read point in
time and dated on the session (``by_session``). Nothing after 2021-12-31 is read (DX136).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from alpha_research.backtests.native.futures import FuturesTerms
from alpha_research.quant_data.futures.continuous import by_session, continuous
from alpha_research.quant_data.futures.curve_features import futures_curve
from alpha_research.quant_data.futures.returns import continuous_returns

START, END = "2010-01-01", "2021-12-31"
CLASSES: Dict[str, List[str]] = {
    "equity": ["ES", "NQ", "RTY", "YM", "EMD", "NKD"],
    "bonds": [
        "ZT",
        "ZF",
        "ZN",
        "TN",
        "ZB",
        "UB",
    ],  # ZQ, SR3 out: amendment 4 (lead decision A, G161)
    "fx": ["6A", "6B", "6C", "6E", "6J", "6M", "6N", "6S"],
    "energy": ["CL", "NG", "HO", "RB", "BZ"],
    "metals": ["GC", "SI", "HG", "PL", "PA"],
    "agriculture": ["ZC", "ZS", "ZW", "KE", "ZM", "ZL", "ZO", "ZR", "LE", "HE", "GF"],
}
COMMODITY = ("energy", "metals", "agriculture")
ROOTS = [r for rs in CLASSES.values() for r in rs]
CLASS_OF = {r: c for c, rs in CLASSES.items() for r in rs}
SPEEDS: Tuple[Tuple[int, int, float], ...] = (
    (16, 64, 7.5),
    (32, 128, 5.3),
    (64, 256, 3.75),
)
NEIGHBOUR_SPEEDS = {
    "faster (8,32)": (8, 32, 10.6),
    "slower (128,512)": (128, 512, 2.65),
}
VOL_SPAN, CARRY_SPAN, CARRY_SCALAR, CAP = 35, 90, 30.0, 20.0
RISK, BUFFER, MIN_HISTORY, TARGET = 0.10, 0.10, 256, 0.10


@dataclass
class Data:
    ret: pd.DataFrame  # daily return of the contract held overnight, dated on the session
    price: pd.DataFrame  # unadjusted settle of the held contract
    level: pd.DataFrame  # Panama back-adjusted level (trend input)
    carry: pd.DataFrame  # annualised log carry front vs next active month, by session
    rolls: Dict[str, pd.DatetimeIndex]
    cost_rate: pd.DataFrame  # cost per unit of notional traded


def load(roots: Sequence[str] = ROOTS) -> Data:
    ret, price, level, carry, cost, rolls = {}, {}, {}, {}, {}, {}
    for r in roots:
        cs = continuous(r, START, END)
        s = by_session(cs)
        ser = s.series.loc[:END]
        ret[r] = continuous_returns(cs).loc[:END]
        price[r] = ser["unadjusted"]
        level[r] = ser["panama"]
        rolls[r] = pd.DatetimeIndex(s.rolls["date"])
        cf = futures_curve(r, START, END)
        cf = cf.dropna(subset=["reference_date"])
        carry[r] = cf.groupby("reference_date")["carry"].last()
        t = FuturesTerms.from_spec(r)
        p = ser["unadjusted"].where(ser["unadjusted"] > 0)
        cost[r] = (t.tick_size * t.slippage_ticks) / p + t.fee_per_contract / (
            t.multiplier * p
        )
    f = lambda d: pd.DataFrame(d).sort_index().loc[:END]  # noqa: E731
    return Data(f(ret), f(price), f(level), f(carry), rolls, f(cost))


def ann_vol(ret: pd.DataFrame) -> pd.DataFrame:
    """EW standard deviation of daily returns, span 35, annualised by sqrt(256) (Carver)."""
    return ret.ewm(span=VOL_SPAN, min_periods=VOL_SPAN).std() * 16.0


def ewmac(
    d: Data, sig: pd.DataFrame, fast: int, slow: int, scalar: float
) -> pd.DataFrame:
    lv = d.level.ffill()
    raw = (
        lv.ewm(span=fast, min_periods=fast).mean()
        - lv.ewm(span=slow, min_periods=slow).mean()
    )
    pvol = d.price.ffill() * sig / 16.0
    return (scalar * raw / pvol.where(pvol > 0)).clip(-CAP, CAP)


def trend_forecast(d: Data, sig: pd.DataFrame, speeds=SPEEDS) -> pd.DataFrame:
    fs = [ewmac(d, sig, f, s, k) for f, s, k in speeds]
    return (sum(fs) / len(fs)).clip(-CAP, CAP)


def carry_forecast(d: Data, sig: pd.DataFrame) -> pd.DataFrame:
    c = d.carry.reindex(d.ret.index).ffill(limit=5)
    raw = c / sig.where(sig > 0)
    return (CARRY_SCALAR * raw.ewm(span=CARRY_SPAN, min_periods=20).mean()).clip(
        -CAP, CAP
    )


def combined(trend: pd.DataFrame, carry: pd.DataFrame) -> pd.DataFrame:
    tr, ca = trend, carry.reindex_like(trend)
    both = 1.2 * (0.6 * tr + 0.4 * ca)
    return both.where(ca.notna(), tr).clip(
        -CAP, CAP
    )  # no rank-2 contract that day: trend alone


def live(d: Data) -> pd.DataFrame:
    n = d.ret.notna().cumsum()
    return (n >= MIN_HISTORY) & d.ret.notna().cummax()


def book_start(d: Data) -> pd.Timestamp:
    lv = live(d)
    me = lv.groupby(lv.index.to_period("M")).tail(1)
    ok = pd.concat(
        {c: me[rs].sum(axis=1) >= 2 for c, rs in CLASSES.items()}, axis=1
    ).all(axis=1)
    return ok[ok].index[0]


@dataclass
class Book:
    gross: pd.Series
    net: pd.Series
    cost: pd.Series
    weights: pd.DataFrame
    contrib: pd.DataFrame  # net contribution per root
    turnover: pd.DataFrame  # notional traded per root (incl. rolls)


def run_book(
    d: Data,
    forecast: pd.DataFrame,
    sig: pd.DataFrame,
    classes: Sequence[str] = tuple(CLASSES),
    start: Optional[pd.Timestamp] = None,
) -> Book:
    """Daily book: w_i = (F/10) b_i / sigma_i, b_i = 0.10 / live classes / live roots in the class; 10% buffer;
    signals at the close of t, held from t+1; tick + IBKR fee on every trade, each roll traded twice.
    """
    roots = [r for c in classes for r in CLASSES[c]]
    ok = live(d)[roots] & forecast[roots].notna() & sig[roots].notna()
    cls = pd.Series({r: CLASS_OF[r] for r in roots})
    per_class = ok.T.groupby(cls).sum().T  # live roots per class
    n_classes = (per_class > 0).sum(axis=1)
    b = pd.DataFrame(index=ok.index, columns=roots, dtype=float)
    for r in roots:
        b[r] = RISK / n_classes / per_class[CLASS_OF[r]]
    b = b.where(ok)
    unit = b / sig[roots]  # weight at F = 10
    target = (forecast[roots] / 10.0 * unit).where(ok).fillna(0.0)
    unit = unit.fillna(0.0)
    tv, uv = target.to_numpy(), unit.to_numpy()
    w = np.zeros_like(tv)
    cur = np.zeros(tv.shape[1])
    for i in range(len(tv)):
        move = np.abs(tv[i] - cur) > BUFFER * np.abs(uv[i])
        cur = np.where(move | (uv[i] == 0), tv[i], cur)
        w[i] = cur
    W = pd.DataFrame(w, index=target.index, columns=roots)
    if start is not None:
        W.loc[: start - pd.Timedelta(days=1)] = 0.0
    R = d.ret[roots].reindex(W.index).fillna(0.0)
    held = W.shift(1).fillna(0.0)
    gross_c = held * R
    traded = (W - W.shift(1).fillna(0.0)).abs()
    roll = pd.DataFrame(0.0, index=W.index, columns=roots)
    for r in roots:
        days = d.rolls[r].intersection(W.index)
        roll.loc[days, r] = 2.0 * held.loc[days, r].abs()
    turnover = traded + roll
    cost_c = turnover * d.cost_rate[roots].reindex(W.index).ffill().fillna(0.0)
    net_c = gross_c - cost_c
    return Book(
        gross_c.sum(axis=1), net_c.sum(axis=1), cost_c.sum(axis=1), W, net_c, turnover
    )


def scale_ex_ante(r: pd.Series, target: float = TARGET) -> pd.Series:
    """0.10 / trailing 63-session vol, set at each month-end and held through the next month."""
    vol = r.rolling(63, min_periods=63).std() * np.sqrt(252)
    me = r.groupby(r.index.to_period("M")).tail(1).index
    k = (target / vol.loc[me]).replace([np.inf, -np.inf], np.nan)
    return k.reindex(r.index).shift(1).ffill()


def monthly(r: pd.Series) -> pd.Series:
    return (1 + r).groupby(r.index.to_period("M")).prod() - 1
