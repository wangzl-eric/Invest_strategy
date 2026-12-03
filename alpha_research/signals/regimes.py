"""Named market regimes: measurable proxies for "when does this signal fail?" (DX16).

Every strategy thesis lists the conditions under which it should fail
(:mod:`alpha_research.signals.thesis`). Each condition names one proxy from
:data:`REGIMES` when it can be measured, so the adversarial review can split the
signal's IC and net book by it (:mod:`alpha_research.signals.failtest`) and say
whether the signal does fail there.

A proxy is a daily boolean series on the SPY trading calendar, built only from
data available on each date (the research facade keys every frame by availability
date and cuts it at the research clock), so the state at *t* is what was knowable at
*t*. Thresholds are round, conventional numbers fixed here once, never tuned to a
result; adding a proxy is fine, changing a threshold after a fail test has been run
on it is not. (No credit-spread proxy: the lake's ICE high-yield spread starts in
2023, FRED's licence window, so it cannot cover a backtest.)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, Iterable, Optional, Sequence

import numpy as np
import pandas as pd

Frames = Dict[str, pd.DataFrame]


@dataclass(frozen=True)
class Regime:
    name: str
    description: str
    etf: Sequence[str]
    fred: Sequence[str]
    fn: Callable[["_Data"], pd.Series]


class _Data:
    """Daily views of the inputs on the SPY calendar (FRED forward-filled)."""

    def __init__(self, etf: Frames, fred: Optional[pd.DataFrame]):
        tr = etf.get("tr_index")
        if tr is None or tr.empty:
            tr = etf["close"]
        self.tr = tr.sort_index()
        self.index = self.tr["SPY"].dropna().index
        self._fred = fred.sort_index() if fred is not None else pd.DataFrame()

    def etf(self, ticker: str) -> pd.Series:
        return self.tr[ticker].reindex(self.index)

    def fred_obs(self, sid: str) -> pd.Series:
        """The series at its own observation (availability) dates."""
        if sid not in self._fred:
            return pd.Series(dtype=float)
        return self._fred[sid].dropna()

    def daily(self, s: pd.Series) -> pd.Series:
        """Carry the last available value onto each trading day."""
        if s.empty:
            return pd.Series(np.nan, index=self.index)
        both = s.index.union(self.index)
        return s.reindex(both).ffill().reindex(self.index)


def _state(cond: pd.Series, defined: pd.Series) -> pd.Series:
    """True / False where the inputs exist, NaN before (so it is never 'outside')."""
    out = cond.astype(float)
    return out.where(defined.notna())


def _corr_sb(d: _Data) -> pd.Series:
    r = (
        pd.DataFrame({"spy": d.etf("SPY"), "ief": d.etf("IEF")})
        .ffill()
        .pct_change(fill_method=None)
    )
    c = r["spy"].rolling(63, min_periods=50).corr(r["ief"])
    return _state(c > 0, c)


def _vix(level: Callable[[pd.Series], pd.Series]):
    def fn(d: _Data) -> pd.Series:
        v = d.daily(d.fred_obs("VIXCLS"))
        return _state(level(v), v)

    return fn


def _vix_spike(d: _Data) -> pd.Series:
    v = d.daily(d.fred_obs("VIXCLS"))
    ratio = v / v.rolling(21, min_periods=15).min()
    return _state(ratio > 1.5, ratio)


def _drawdown(depth: float):
    def fn(d: _Data) -> pd.Series:
        p = d.etf("SPY")
        dd = p / p.rolling(252, min_periods=126).max() - 1.0
        return _state(dd < -depth, dd)

    return fn


def _bear_rebound(d: _Data) -> pd.Series:
    p = d.etf("SPY")
    filled = p.ffill()
    r12, r1 = filled.pct_change(252, fill_method=None), filled.pct_change(
        21, fill_method=None
    )
    return _state((r12 < 0) & (r1 > 0.05), r12 + r1)


def _dgs10_move(sign: int):
    def fn(d: _Data) -> pd.Series:
        y = d.daily(d.fred_obs("DGS10"))
        chg = y - y.shift(63)
        return _state(sign * chg > 0.5, chg)

    return fn


def _inverted(d: _Data) -> pd.Series:
    s = d.daily(d.fred_obs("T10Y2Y"))
    return _state(s < 0, s)


def _inflation(d: _Data) -> pd.Series:
    cpi = d.fred_obs("CPIAUCSL")
    yoy = d.daily(cpi.ffill().pct_change(12, fill_method=None))
    return _state(yoy > 0.04, yoy)


def _qe(d: _Data) -> pd.Series:
    g = d.daily(d.fred_obs("WALCL").ffill().pct_change(13, fill_method=None))
    return _state(g > 0.02, g)


def _hiking(d: _Data) -> pd.Series:
    r = d.daily(d.fred_obs("DFF"))
    chg = r - r.shift(126)
    return _state(chg > 0.75, chg)


def _zero_rates(d: _Data) -> pd.Series:
    r = d.daily(d.fred_obs("DFF"))
    return _state(r < 0.25, r)


def _dollar(d: _Data) -> pd.Series:
    x = d.daily(d.fred_obs("DTWEXBGS"))
    chg = x / x.shift(126) - 1.0
    return _state(chg > 0.05, chg)


def _post_2021(d: _Data) -> pd.Series:
    s = pd.Series(d.index >= pd.Timestamp("2021-01-01"), index=d.index)
    return s.astype(float)


_REGIMES = [
    Regime(
        "stock_bond_corr_positive",
        "63-day correlation of SPY and IEF daily total returns above zero: bonds stop "
        "hedging equities",
        ("SPY", "IEF"),
        (),
        _corr_sb,
    ),
    Regime(
        "high_vol",
        "VIX close above 25",
        ("SPY",),
        ("VIXCLS",),
        _vix(lambda v: v > 25),
    ),
    Regime(
        "low_vol",
        "VIX close below 15: calm, crowded carry",
        ("SPY",),
        ("VIXCLS",),
        _vix(lambda v: v < 15),
    ),
    Regime(
        "vol_spike",
        "VIX at least 1.5x its 21-day low: a volatility shock under way",
        ("SPY",),
        ("VIXCLS",),
        _vix_spike,
    ),
    Regime(
        "equity_drawdown",
        "SPY more than 10% below its 252-day high",
        ("SPY",),
        (),
        _drawdown(0.10),
    ),
    Regime(
        "equity_bear",
        "SPY more than 20% below its 252-day high",
        ("SPY",),
        (),
        _drawdown(0.20),
    ),
    Regime(
        "bear_rebound",
        "SPY down over 12 months but up more than 5% over the last month: the "
        "momentum-crash setting",
        ("SPY",),
        (),
        _bear_rebound,
    ),
    Regime(
        "rates_rising",
        "10-year Treasury yield up more than 50bp over 63 trading days",
        ("SPY",),
        ("DGS10",),
        _dgs10_move(+1),
    ),
    Regime(
        "rates_falling",
        "10-year Treasury yield down more than 50bp over 63 trading days",
        ("SPY",),
        ("DGS10",),
        _dgs10_move(-1),
    ),
    Regime(
        "curve_inverted",
        "10y-2y Treasury spread below zero",
        ("SPY",),
        ("T10Y2Y",),
        _inverted,
    ),
    Regime(
        "high_inflation",
        "CPI inflation above 4% year on year (as published)",
        ("SPY",),
        ("CPIAUCSL",),
        _inflation,
    ),
    Regime(
        "qe_expanding",
        "Fed balance sheet up more than 2% over 13 weeks: asset purchases under way",
        ("SPY",),
        ("WALCL",),
        _qe,
    ),
    Regime(
        "hiking_cycle",
        "Fed funds rate up more than 75bp over 126 trading days",
        ("SPY",),
        ("DFF",),
        _hiking,
    ),
    Regime(
        "zero_rates",
        "Fed funds rate below 0.25%: the zero lower bound",
        ("SPY",),
        ("DFF",),
        _zero_rates,
    ),
    Regime(
        "dollar_rally",
        "Broad trade-weighted dollar up more than 5% over 126 trading days",
        ("SPY",),
        ("DTWEXBGS",),
        _dollar,
    ),
    Regime(
        "post_2021",
        "From 2021 on: the inflation era in which stock-bond correlation turned positive",
        ("SPY",),
        (),
        _post_2021,
    ),
]

#: The registry thesis proxies are validated against.
REGIMES: Dict[str, Regime] = {r.name: r for r in _REGIMES}


def regime_frame(
    names: Iterable[str],
    *,
    research_clock: str | pd.Timestamp,
    start: str | pd.Timestamp = "1990-01-01",
    loader: Optional[
        Callable[[Sequence[str], Sequence[str], pd.Timestamp], tuple]
    ] = None,
) -> pd.DataFrame:
    """Daily 1/0 states (NaN before a proxy's inputs exist) for ``names``.

    ``loader(etf_ids, fred_ids, clock) -> (etf_frames, fred_values)`` defaults to the
    research facade (lake only, PIT, signed-off datasets, cut at the clock).
    """
    names = list(dict.fromkeys(names))
    unknown = [n for n in names if n not in REGIMES]
    if unknown:
        raise KeyError(f"unknown regime proxies {unknown}; known: {sorted(REGIMES)}")
    clock = pd.Timestamp(research_clock)
    etf_ids = sorted({t for n in names for t in REGIMES[n].etf} | {"SPY"})
    fred_ids = sorted({s for n in names for s in REGIMES[n].fred})
    etf, fred = (loader or _facade)(etf_ids, fred_ids, clock, pd.Timestamp(start))
    data = _Data(etf, fred)
    out = pd.DataFrame({n: REGIMES[n].fn(data) for n in names}, index=data.index)
    return out.loc[out.index <= clock]


def _facade(etf_ids, fred_ids, clock, start):
    from alpha_research.signals.bundle import load_bundle
    from alpha_research.signals.spec import SignalInput

    inputs = [SignalInput(kind="etf_bars", ids=list(etf_ids))]
    if fred_ids:
        inputs.append(SignalInput(kind="fred", ids=list(fred_ids)))
    b = load_bundle(inputs, research_clock=clock, start=start)
    etf = b.data["etf_bars"]
    fred = b.data.get("fred", {}).get("value")
    return etf, fred


__all__ = ["REGIMES", "Regime", "regime_frame"]
