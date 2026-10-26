"""2-state Gaussian HMM behind ``stock_bond_hmm_regime`` (2026-10-26, IDEA-001).

The truncation guard (test_signals_truncation.py) already covers the registered signal; these
tests check the model itself: EM recovers known regimes, and the filter is causal.
"""

import numpy as np
import pytest

from alpha_research.signals.library.regime import filtered_probs, fit_gaussian_hmm


def _two_regimes(n_per: int = 400, n_blocks: int = 6, seed: int = 3):
    """Alternating blocks of bivariate normals with correlation -0.6 / +0.6."""
    rng = np.random.default_rng(seed)
    xs, states = [], []
    for b in range(n_blocks):
        r = -0.6 if b % 2 == 0 else 0.6
        cov = np.array([[1.0, r], [r, 1.0]])
        xs.append(rng.multivariate_normal([0.0, 0.0], cov, size=n_per))
        states += [b % 2] * n_per
    return np.vstack(xs), np.array(states)


@pytest.mark.unit
def test_em_recovers_state_correlations():
    x, _ = _two_regimes()
    model = fit_gaussian_hmm(x)
    assert np.allclose(np.sort(model.rho), [-0.6, 0.6], atol=0.08)
    assert (model.expected_duration > 100).all()  # blocks of 400: sticky states


@pytest.mark.unit
def test_filtered_states_track_the_truth():
    x, states = _two_regimes()
    model = fit_gaussian_hmm(x)
    p = filtered_probs(x, model)
    pos = int(np.argmax(model.rho))
    hit = ((p[:, pos] > 0.5).astype(int) == states).mean()
    assert hit > 0.9


@pytest.mark.unit
def test_filter_is_causal():
    x, _ = _two_regimes()
    model = fit_gaussian_hmm(x[:800])
    full = filtered_probs(x, model)
    for cut in (300, 1000, 1700):
        assert np.allclose(filtered_probs(x[:cut], model), full[:cut], atol=1e-12)
