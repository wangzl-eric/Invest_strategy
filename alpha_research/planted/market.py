"""Simulated ETF markets shaped like the lake (UP-8): fat tails, volatility clustering,
cross-correlation, overnight gaps.

**Fit** (:func:`fit_moments`, run once, result committed as ``fits/moments.json``): for each
lake ETF a universe needs, from the verified lake up to the embargo cutoff —

* drift: the mean daily total return in excess of DTB3 (annualised), and the volatility;
* a GARCH(1,1) with Student-t innovations (variance targeting; MLE of ``alpha``, ``beta``, ``nu``);
* the overnight share of variance (adjusted open vs previous close);
* the first trading date (inception);
* the correlation matrix of the GARCH-standardised residuals (pairwise, made positive definite).

Only these moments leave the lake. No real return series is ever used as a signal or
copied into a simulated path.

**Simulate** (:class:`MarketModel` → :class:`BasePath`): a constant-conditional-correlation
GARCH(1,1) with a multivariate-t shock (one chi-square mixing draw per day, so tails are
joint), its conditional vol capped at ``VOL_CAP`` times the unconditional vol. Each
day's shock is split into an overnight and an intraday piece by the fitted overnight
share. Members that stand in for a non-lake theme load ``sqrt(WITHIN_CORR)`` on
their proxy's shock plus an independent shock of their own (see ``universes.py``).

The base path holds the noise and the conditional volatility; :meth:`BasePath.bars` adds the
drift, the risk-free rate and an optional **planted** expected-return component, so one noise
path serves every planted strength (common random numbers).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import numpy as np
import pandas as pd
from scipy import optimize, signal, special

from alpha_research.planted.marker import SIM_TICKER_PREFIX
from alpha_research.planted.universes import WITHIN_CORR, Member, members

TRADING_DAYS = 252
FIT_PATH = Path(__file__).parent / "fits" / "moments.json"
FIT_START = "2005-01-01"
RF_ANNUAL_PCT = 2.0  # simulated DTB3 (annual %): flat, so the label's rf term is known
# Ceiling on the conditional vol, as a multiple of the unconditional vol. A simulated
# GARCH-t with persistence near 1 occasionally runs away (study up8_v1: up to 90x, prices
# near zero), which no lake ETF has done: the fitted GARCH vol of the 41 fitted ETFs peaks
# at 2.5-8.3x (median 4.5x; CPER 12x on one bad print). 8x keeps 2008-like spikes.
VOL_CAP = 8.0


# ---------------------------------------------------------------------------
# Fit (reads the lake; never called by a simulation)
# ---------------------------------------------------------------------------


def _garch_t_nll(params, e: np.ndarray, var: float) -> float:
    a, b, nu = params
    if a <= 0 or b <= 0 or a + b >= 0.999 or nu <= 2.05:
        return 1e12
    omega = var * (1 - a - b)
    e2 = np.concatenate([[var], e[:-1] ** 2])
    s2 = signal.lfilter([a], [1, -b], e2) + omega / (1 - b)
    s2 = np.maximum(s2, 1e-12)
    z2 = e**2 / s2 / (nu - 2)
    ll = (
        special.gammaln((nu + 1) / 2)
        - special.gammaln(nu / 2)
        - 0.5 * np.log(np.pi * (nu - 2))
        - 0.5 * np.log(s2)
        - (nu + 1) / 2 * np.log1p(z2)
    )
    return float(-ll.sum())


def fit_garch_t(e: np.ndarray) -> Dict[str, float]:
    """GARCH(1,1)-t on a demeaned daily series (variance targeting)."""
    e = np.asarray(e, float)
    var = float(e.var())
    best = None
    for x0 in ((0.08, 0.90, 6.0), (0.05, 0.93, 8.0), (0.12, 0.85, 5.0)):
        res = optimize.minimize(
            _garch_t_nll,
            x0,
            args=(e, var),
            method="Nelder-Mead",
            options={"xatol": 1e-4, "fatol": 1e-3, "maxiter": 2000},
        )
        if best is None or res.fun < best.fun:
            best = res
    a, b, nu = (float(x) for x in best.x)
    return {"alpha": a, "beta": b, "nu": nu, "daily_var": var}


def _garch_sigma(e: np.ndarray, g: Dict[str, float]) -> np.ndarray:
    a, b, var = g["alpha"], g["beta"], g["daily_var"]
    e2 = np.concatenate([[var], e[:-1] ** 2])
    s2 = signal.lfilter([a], [1, -b], e2) + var * (1 - a - b) / (1 - b)
    return np.sqrt(np.maximum(s2, 1e-12))


def nearest_corr(c: np.ndarray, floor: float = 1e-4) -> np.ndarray:
    """Eigenvalue-clipped correlation matrix (positive definite, unit diagonal)."""
    c = (c + c.T) / 2
    w, v = np.linalg.eigh(c)
    c = (v * np.maximum(w, floor)) @ v.T
    d = np.sqrt(np.diag(c))
    c = c / np.outer(d, d)
    np.fill_diagonal(c, 1.0)
    return c


def fit_moments(
    tickers: Sequence[str],
    *,
    end: Optional[str] = None,
    start: str = FIT_START,
    out: Optional[Path] = FIT_PATH,
) -> Dict:
    """Fit the per-ETF moments and residual correlations from the verified lake."""
    from alpha_research.quant_data import research
    from alpha_research.signals.screen import embargo_cutoff

    end = end or str(embargo_cutoff().date())
    bars = research.load("etf_bars", list(tickers), start, end, research_clock=end)
    tr = research.wide(bars, "tr_index")
    close = research.wide(bars, "close")
    opn = research.wide(bars, "open")
    fred = research.load("fred", ["DTB3"], start, end, research_clock=end)
    fred = research.wide(fred, "value") if len(fred) else pd.DataFrame()
    dtb3 = (
        fred["DTB3"].reindex(tr.index.union(fred.index)).ffill().reindex(tr.index)
        if "DTB3" in fred
        else pd.Series(0.0, index=tr.index)
    )
    rf = (dtb3 / 100.0 / TRADING_DAYS).fillna(0.0)
    ret = tr.ffill().pct_change(fill_method=None)
    adj_open = opn * tr / close
    gap = adj_open / tr.shift(1) - 1.0
    intra = tr / adj_open - 1.0

    per: Dict[str, Dict] = {}
    std_resid: Dict[str, pd.Series] = {}
    for t in tickers:
        x = (ret[t] - rf).dropna()
        x = x[x.abs() < 0.5]  # a bad print never drives a fit
        if len(x) < 750:
            raise ValueError(f"{t}: only {len(x)} days in the lake")
        mu = float(x.mean())
        e = (x - mu).to_numpy()
        g = fit_garch_t(e)
        sig = _garch_sigma(e, g)
        std_resid[t] = pd.Series(e / sig, index=x.index)
        gv, iv = gap[t].loc[x.index].var(), intra[t].loc[x.index].var()
        share = float(gv / (gv + iv)) if np.isfinite(gv + iv) and gv + iv > 0 else 0.3
        per[t] = {
            "drift_ann": mu * TRADING_DAYS,
            "vol_ann": float(x.std() * np.sqrt(TRADING_DAYS)),
            "alpha": g["alpha"],
            "beta": g["beta"],
            "nu": g["nu"],
            "overnight_share": min(max(share, 0.05), 0.8),
            "inception": str(x.index[0].date()),
            "n_days": int(len(x)),
            "kurtosis_excess": float(pd.Series(e).kurt()),
        }
    resid = pd.DataFrame(std_resid)
    corr = resid.corr(min_periods=500).fillna(0.0).to_numpy()
    corr = nearest_corr(corr)
    fit = {
        "what": "UP-8 planted-signal harness: moments of lake ETFs (no return series)",
        "fitted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "window": [start, end],
        "model": "GARCH(1,1)-t per ETF, CCC of standardised residuals",
        "nu_common": float(np.median([p["nu"] for p in per.values()])),
        "tickers": per,
        "corr": {"tickers": list(tickers), "matrix": np.round(corr, 6).tolist()},
    }
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(fit, indent=1))
    return fit


def load_fit(path: Path = FIT_PATH) -> Dict:
    if not path.exists():
        raise FileNotFoundError(
            f"no moment fit at {path}; run `python -m alpha_research.planted fit` once "
            "(reads the verified lake)"
        )
    return json.loads(path.read_text())


# ---------------------------------------------------------------------------
# Simulation
# ---------------------------------------------------------------------------


def _stable_unit(key: str) -> float:
    """A deterministic number in [0, 1) from a string (placeholder inceptions)."""
    return int(hashlib.sha256(key.encode()).hexdigest()[:8], 16) / 2**32


@dataclass
class MarketModel:
    """Everything needed to simulate one universe (from the fit and the member table)."""

    universe: str
    members: List[Member]
    fit: Dict

    @classmethod
    def for_universe(cls, universe: str, fit: Optional[Dict] = None) -> "MarketModel":
        return cls(universe, members(universe), fit or load_fit())

    @property
    def tickers(self) -> List[str]:
        return [SIM_TICKER_PREFIX + m.ticker for m in self.members]

    def params(self) -> pd.DataFrame:
        rows = []
        for m in self.members:
            p = self.fit["tickers"][m.proxy]
            sharpe = p["drift_ann"] / p["vol_ann"]
            vol = p["vol_ann"] * m.vol_mult
            if m.own:
                inception = pd.Timestamp(p["inception"])
            else:  # placeholder: proxy inception or a stable date in 2005-2014
                lo = max(pd.Timestamp(p["inception"]), pd.Timestamp("2005-01-03"))
                span = (pd.Timestamp("2014-12-31") - lo).days
                inception = lo + pd.Timedelta(
                    days=int(_stable_unit(m.ticker) * max(span, 0))
                )
            rows.append(
                {
                    "ticker": SIM_TICKER_PREFIX + m.ticker,
                    "proxy": m.proxy,
                    "load": 1.0 if m.own else float(np.sqrt(WITHIN_CORR)),
                    "drift_ann": sharpe * vol,
                    "vol_ann": vol,
                    "alpha": p["alpha"],
                    "beta": p["beta"],
                    "overnight_share": p["overnight_share"],
                    "inception": inception,
                }
            )
        return pd.DataFrame(rows).set_index("ticker")

    def proxy_corr(self, proxies: List[str]) -> np.ndarray:
        names = self.fit["corr"]["tickers"]
        full = np.asarray(self.fit["corr"]["matrix"])
        idx = [names.index(p) for p in proxies]
        return full[np.ix_(idx, idx)]

    def simulate(
        self,
        dates: pd.DatetimeIndex,
        seed: int,
        *,
        burn: int = 500,
        listed_all: bool = False,
        nu: Optional[float] = None,
    ) -> "BasePath":
        """One base noise path over ``dates`` (GARCH-t CCC, overnight/intraday split)."""
        rng = np.random.default_rng(seed)
        par = self.params()
        n, T = len(par), len(dates) + burn
        proxies = sorted(set(par["proxy"]))
        L = np.linalg.cholesky(self.proxy_corr(proxies))
        pidx = par["proxy"].map({p: i for i, p in enumerate(proxies)}).to_numpy()
        load = par["load"].to_numpy()
        nu = float(nu or self.fit["nu_common"])
        a, b = par["alpha"].to_numpy(), par["beta"].to_numpy()
        var = (par["vol_ann"].to_numpy() ** 2) / TRADING_DAYS
        omega = var * (1 - a - b)
        s2_cap = var * VOL_CAP**2
        f = par["overnight_share"].to_numpy()

        def shocks() -> np.ndarray:  # T x n correlated unit-variance Gaussian shocks
            common = rng.standard_normal((T, len(proxies))) @ L.T
            own = rng.standard_normal((T, n))
            return load * common[:, pidx] + np.sqrt(1 - load**2) * own

        mix = np.sqrt((nu - 2) / rng.chisquare(nu, T))[:, None]  # joint fat tails
        z_gap, z_in = shocks() * mix, shocks() * mix
        z = np.sqrt(f) * z_gap + np.sqrt(1 - f) * z_in  # unit variance, same corr
        s2 = np.empty((T, n))
        eps = np.empty((T, n))
        s2[0] = var
        eps[0] = np.sqrt(var) * z[0]
        for t in range(1, T):
            s2[t] = np.minimum(omega + a * eps[t - 1] ** 2 + b * s2[t - 1], s2_cap)
            eps[t] = np.sqrt(s2[t]) * z[t]
        sig = np.sqrt(s2[burn:])
        listed = (
            np.ones((len(dates), n), bool)
            if listed_all
            else (dates.values[:, None] >= par["inception"].to_numpy()[None, :])
        )
        return BasePath(
            dates=dates,
            tickers=list(par.index),
            sigma=sig,
            eps_gap=sig * np.sqrt(f) * z_gap[burn:],
            eps_in=sig * np.sqrt(1 - f) * z_in[burn:],
            drift_daily=par["drift_ann"].to_numpy() / TRADING_DAYS,
            overnight_share=f,
            listed=listed,
            seed=seed,
            universe=self.universe,
        )


@dataclass
class BasePath:
    """The noise of one simulated market; :meth:`bars` turns it into prices."""

    dates: pd.DatetimeIndex
    tickers: List[str]
    sigma: np.ndarray  # T x n conditional daily vol of day t (known at the close of t-1)
    eps_gap: np.ndarray
    eps_in: np.ndarray
    drift_daily: np.ndarray  # n, excess of rf
    overnight_share: np.ndarray  # n
    listed: np.ndarray  # T x n
    seed: int
    universe: str
    rf_annual_pct: float = RF_ANNUAL_PCT

    @property
    def rf_daily(self) -> float:
        """Annual % / 252 per session: the engine's and, since G6, the screen's convention."""
        return self.rf_annual_pct / 100.0 / TRADING_DAYS

    def expected(self, planted: Optional[np.ndarray] = None) -> Dict[str, np.ndarray]:
        """Expected overnight and intraday returns of each day (the truth a P&L is checked
        against): rf + drift + the planted component, split by the overnight share."""
        push = np.zeros_like(self.sigma) if planted is None else np.nan_to_num(planted)
        mean = self.rf_daily + self.drift_daily[None, :] + push
        f = self.overnight_share[None, :]
        return {"gap": f * mean, "intra": (1 - f) * mean}

    def components(self, planted: Optional[np.ndarray] = None) -> Dict[str, np.ndarray]:
        """Realised overnight (close t-1 -> open t) and intraday (open -> close) returns."""
        e = self.expected(planted)
        gap = np.maximum(e["gap"] + self.eps_gap, -0.9)
        intra = np.maximum(e["intra"] + self.eps_in, -0.9)
        return {"gap": gap, "intra": intra}

    def bars(self, planted: Optional[np.ndarray] = None) -> Dict[str, pd.DataFrame]:
        """Bundle-shaped ETF bars (wide frames). ``tr_index`` = close (no distributions)."""
        c = self.components(planted)
        growth = (1 + c["gap"]) * (1 + c["intra"])
        close = 100.0 * np.cumprod(growth, axis=0)
        prev = np.vstack([np.full((1, close.shape[1]), 100.0), close[:-1]])
        opn = prev * (1 + c["gap"])
        mask = ~self.listed
        frames = {}
        for name, arr in (
            ("open", opn),
            ("close", close),
            ("high", np.maximum(opn, close) * 1.002),
            ("low", np.minimum(opn, close) * 0.998),
        ):
            a = arr.copy()
            a[mask] = np.nan
            frames[name] = pd.DataFrame(a, self.dates, self.tickers)
        frames["tr_index"] = frames["close"].copy()
        frames["ret_total"] = frames["close"].ffill().pct_change(fill_method=None)
        frames["volume"] = frames["close"] * 0 + 1e7
        return frames

    def dtb3(self) -> pd.DataFrame:
        return pd.DataFrame({"DTB3": self.rf_annual_pct}, index=self.dates)


def sim_dates(end: str | pd.Timestamp, start: str = FIT_START) -> pd.DatetimeIndex:
    return pd.bdate_range(start, pd.Timestamp(end))


__all__ = [
    "BasePath",
    "FIT_PATH",
    "MarketModel",
    "fit_garch_t",
    "fit_moments",
    "load_fit",
    "nearest_corr",
    "sim_dates",
]
