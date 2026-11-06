"""Macro-regime signals (2026-10-26, IDEA-001).

The stock-bond correlation sign is the shock-mix regime: growth shocks make bonds hedge
equities (rho < 0), inflation / discount-rate shocks make them fall together (rho > 0).
Two estimates of rho, both causal (row t uses close-to-close returns up to t only, so the
score is known after the close of t and is never pre-shifted):

* ``stock_bond_corr_regime`` — the trailing-window sample correlation (the simple benchmark).
* ``stock_bond_hmm_regime`` — a 2-state Gaussian hidden Markov model on vol-standardised daily
  returns; rho is the state correlations weighted by the *filtered* state probabilities.
  Parameters are refit by EM on an expanding window every ``refit_days`` sessions and only
  ever applied to later rows; the forward filter never uses smoothing (no future data).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict

import numpy as np
import pandas as pd

from alpha_research.signals import trace
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.registry import signal

_FAST = {"window": 60, "hedges": ["TLT"], "diversifiers": ["GLD"]}
_HMM_FAST = {
    "vol_window": 20,
    "min_train": 100,
    "refit_days": 60,
    "hedges": ["TLT"],
    "diversifiers": ["GLD"],
}


def _regime_scores(
    rho: pd.Series, tr: pd.DataFrame, params: Dict[str, Any]
) -> pd.DataFrame:
    """Hedges (duration) score ``-rho``; diversifiers (real assets) score ``+rho``."""
    hedges = list(params.get("hedges", ["TLT", "IEF"]))
    divers = list(params.get("diversifiers", ["TIP", "GLD", "GSG"]))
    out = {t: -rho for t in hedges}
    out.update({t: rho for t in divers})
    scores = pd.DataFrame(out, index=tr.index)
    # no score for an instrument before it trades
    return scores.where(tr.reindex(columns=scores.columns).notna())


@signal("stock_bond_corr_regime", example_params=_FAST)
def stock_bond_corr_regime(
    bundle: SignalBundle, params: Dict[str, Any]
) -> pd.DataFrame:
    """Trailing ``window``-day correlation rho of ``equity`` and ``bond`` daily total returns.

    Hedges (duration) score ``-rho``: hold them while they diversify equities. Diversifiers
    (real assets) score ``+rho``: hold them when bonds stop hedging. Continuous, so a
    correlation near zero carries near-zero weight; NaN until the window is full.
    """
    eq, bd = params.get("equity", "SPY"), params.get("bond", "TLT")
    window = int(params.get("window", 126))
    tr = bundle.etf("tr_index")
    ret = tr[[eq, bd]].pct_change(fill_method=None)
    rho = ret[eq].rolling(window, min_periods=window).corr(ret[bd])
    trace.record("rho", rho.rename("rho"))
    return _regime_scores(rho, tr, params)


# ---------------------------------------------------------------------------
# 2-state Gaussian HMM (numpy; EM fit + forward filter)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GaussianHMM:
    start: np.ndarray  # (K,)
    trans: np.ndarray  # (K, K), rows sum to 1
    means: np.ndarray  # (K, D)
    covs: np.ndarray  # (K, D, D)
    loglik: float
    n_iter: int

    @property
    def rho(self) -> np.ndarray:
        """Correlation of the first two dimensions in each state."""
        c = self.covs
        return c[:, 0, 1] / np.sqrt(c[:, 0, 0] * c[:, 1, 1])

    @property
    def expected_duration(self) -> np.ndarray:
        """Expected sessions spent in each state per visit: 1 / (1 - p_kk)."""
        return 1.0 / np.maximum(1.0 - np.diag(self.trans), 1e-12)


def _emissions(x: np.ndarray, means: np.ndarray, covs: np.ndarray) -> np.ndarray:
    """Gaussian densities ``B[t, k]``, floored so a scaled recursion never divides by 0."""
    T, D = x.shape
    out = np.empty((T, len(means)))
    for k, (mu, cov) in enumerate(zip(means, covs)):
        inv = np.linalg.inv(cov)
        e = x - mu
        q = np.einsum("ti,ij,tj->t", e, inv, e)
        norm = 1.0 / np.sqrt((2 * np.pi) ** D * np.linalg.det(cov))
        out[:, k] = norm * np.exp(-0.5 * q)
    return np.maximum(out, 1e-300)


def _forward(B: np.ndarray, start: np.ndarray, trans: np.ndarray):
    """Scaled forward pass: filtered ``P(s_t | x_<=t)`` and the scale factors."""
    T, K = B.shape
    alpha, scale = np.empty((T, K)), np.empty(T)
    a = start * B[0]
    for t in range(T):
        if t:
            a = (a @ trans) * B[t]
        scale[t] = a.sum()
        a = a / scale[t]
        alpha[t] = a
    return alpha, scale


def fit_gaussian_hmm(
    x: np.ndarray, n_states: int = 2, max_iter: int = 100, tol: float = 1e-5
) -> GaussianHMM:
    """Baum-Welch EM on ``x`` (T x D). Deterministic init: zero means, the sample covariance
    with its correlation set to an evenly spaced grid in [-0.5, 0.5], sticky transitions.
    """
    T, D = x.shape
    K = n_states
    sample = np.cov(x, rowvar=False) + 1e-6 * np.eye(D)
    sd = np.sqrt(np.diag(sample))
    covs = np.empty((K, D, D))
    for k, r in enumerate(np.linspace(-0.5, 0.5, K)):
        corr = np.full((D, D), r)
        np.fill_diagonal(corr, 1.0)
        covs[k] = corr * np.outer(sd, sd)
    means = np.zeros((K, D))
    trans = np.full((K, K), 0.01 / max(K - 1, 1))
    np.fill_diagonal(trans, 0.99)
    start = np.full(K, 1.0 / K)
    prev, ll, it = -np.inf, -np.inf, 0
    for it in range(1, max_iter + 1):
        B = _emissions(x, means, covs)
        alpha, scale = _forward(B, start, trans)
        ll = float(np.log(scale).sum())
        beta = np.empty((T, K))
        beta[-1] = 1.0
        for t in range(T - 2, -1, -1):
            beta[t] = trans @ (B[t + 1] * beta[t + 1]) / scale[t + 1]
        gamma = alpha * beta
        gamma /= gamma.sum(axis=1, keepdims=True)
        xi = (
            alpha[:-1, :, None]
            * trans[None]
            * (B[1:] * beta[1:])[:, None, :]
            / scale[1:, None, None]
        ).sum(axis=0)
        start = gamma[0]
        trans = xi / xi.sum(axis=1, keepdims=True)
        w = gamma.sum(axis=0)
        means = (gamma.T @ x) / w[:, None]
        for k in range(K):
            e = x - means[k]
            covs[k] = (gamma[:, k, None] * e).T @ e / w[k] + 1e-6 * np.eye(D)
        if ll - prev < tol:
            break
        prev = ll
    return GaussianHMM(start, trans, means, covs.copy(), ll, it)


def filtered_probs(x: np.ndarray, model: GaussianHMM) -> np.ndarray:
    """``P(s_t | x_<=t)`` for every row — the forward filter only, no smoothing."""
    B = _emissions(x, model.means, model.covs)
    return _forward(B, model.start, model.trans)[0]


def hmm_inputs(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """Daily total returns over their trailing ``vol_window`` vol, known at t-1 (rows with
    both legs only). Standardising makes the states separate co-movement, not vol level.
    """
    eq, bd = params.get("equity", "SPY"), params.get("bond", "TLT")
    vw = int(params.get("vol_window", 63))
    ret = bundle.etf("tr_index")[[eq, bd]].pct_change(fill_method=None)
    vol = ret.rolling(vw, min_periods=vw).std().shift(1)
    return (ret / vol.where(vol > 0)).dropna()


@signal("stock_bond_hmm_regime", example_params=_HMM_FAST)
def stock_bond_hmm_regime(bundle: SignalBundle, params: Dict[str, Any]) -> pd.DataFrame:
    """Filtered stock-bond correlation from a 2-state Gaussian HMM: ``E[rho_t] = sum_k p_k rho_k``.

    Refit schedule is anchored at the first usable row: the model scoring rows
    ``[s, s + refit_days)`` is fit on rows ``< s`` only (``s = min_train, min_train +
    refit_days, ...``), so truncating the data never changes an earlier fit. Scores as in
    :func:`stock_bond_corr_regime` (hedges ``-rho``, diversifiers ``+rho``).
    """
    tr = bundle.etf("tr_index")
    z = hmm_inputs(bundle, params)
    x = z.to_numpy()
    min_train = int(params.get("min_train", 756))
    refit = int(params.get("refit_days", 252))
    n_states = int(params.get("n_states", 2))
    rho = np.full(len(x), np.nan)
    for s in range(min_train, len(x), refit):
        model = fit_gaussian_hmm(x[:s], n_states=n_states)
        e = min(s + refit, len(x))
        rho[s:e] = filtered_probs(x[:e], model)[s:e] @ model.rho
    rho_s = pd.Series(rho, index=z.index).reindex(tr.index)
    trace.record("hmm_inputs", z)
    trace.record("filtered_rho", rho_s.rename("rho"))
    return _regime_scores(rho_s, tr, params)


__all__ = [
    "GaussianHMM",
    "filtered_probs",
    "fit_gaussian_hmm",
    "hmm_inputs",
    "stock_bond_corr_regime",
    "stock_bond_hmm_regime",
]
