"""Family (d), AFML ch. 17-18 (plan.md s.2 d), evaluated at event closes only (data <= t)."""

import feats
import numpy as np
import pandas as pd

D = ["sadf", "csw", "entropy"]
MIN_WIN, MAX_WIN = 63, 252


def sadf(y: np.ndarray, t: int) -> float:
    """Sup of the Dickey-Fuller t value (constant, no lags) over windows of 63..252 returns ending at t."""
    m = min(MAX_WIN, t)
    if m < MIN_WIN:
        return np.nan
    x = (y[t - m : t] - y[t])[::-1]  # lagged level, newest first
    dy = np.diff(y[t - m : t + 1])[::-1]
    n = np.arange(1, m + 1, dtype=float)
    sx, sy = np.cumsum(x), np.cumsum(dy)
    sxx = np.cumsum(x * x) - sx**2 / n
    sxy = np.cumsum(x * dy) - sx * sy / n
    syy = np.cumsum(dy * dy) - sy**2 / n
    keep = slice(MIN_WIN - 1, None)
    n, sxx, sxy, syy = n[keep], sxx[keep], sxy[keep], syy[keep]
    with np.errstate(divide="ignore", invalid="ignore"):
        beta = sxy / sxx
        resid = np.maximum(syy - beta * sxy, 0) / (n - 2)
        tv = beta / np.sqrt(resid / sxx)
    tv = tv[np.isfinite(tv)]
    return float(tv.max()) if len(tv) else np.nan


def csw(y: np.ndarray, var: np.ndarray, t: int) -> float:
    """Chu-Stinchcombe-White statistic over reference points 21..252 sessions back, signed at the sup."""
    lo, hi = max(0, t - MAX_WIN), t - 21
    if t < MIN_WIN or hi <= lo or not var[t] > 0:
        return np.nan
    n = np.arange(lo, hi + 1)
    s = (y[t] - y[n]) / np.sqrt(var[t] * (t - n))
    return float(s[np.argmax(np.abs(s))])


def entropy(r: np.ndarray, t: int, window: int = 100, word: int = 3) -> float:
    """Plug-in entropy per bit of the return signs (AFML 18.2)."""
    if t < window:
        return np.nan
    b = (r[t - window + 1 : t + 1] > 0).astype(int)
    codes = sum(b[k : window - word + 1 + k] << (word - 1 - k) for k in range(word))
    p = np.bincount(codes, minlength=2**word) / len(codes)
    p = p[p > 0]
    return float(-(p * np.log2(p)).sum() / word)


def attach(data: dict, ev: pd.DataFrame) -> pd.DataFrame:
    out = ev.copy()
    for name in D:
        out[name] = np.nan
    for ticker, rows in out.groupby("ticker").groups.items():
        s = data["tr"][ticker].dropna()
        y = np.log(s.to_numpy(float))
        r = np.diff(y, prepend=y[0])
        var = np.cumsum(r**2) / np.maximum(np.arange(len(r)), 1)
        pos = s.index.get_indexer(pd.DatetimeIndex(out.loc[rows, "t0"]))
        assert (pos >= 0).all()
        out.loc[rows, "sadf"] = [sadf(y, t) for t in pos]
        out.loc[rows, "csw"] = [csw(y, var, t) for t in pos]
        out.loc[rows, "entropy"] = [entropy(r, t) for t in pos]
    assert set(D).isdisjoint(feats.MAIN)
    return out
