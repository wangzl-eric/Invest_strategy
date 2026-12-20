"""Pooled within-asset time-series P7 look (G39): refusal, hashes, size and power."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from knowledge.shared.eda import predictive as PR
from knowledge.shared.eda.stats import ols_hac

ROOT = Path(__file__).resolve().parents[2]
H = 10  # overlapping forward horizon


def _ts_look(**kw):
    base = dict(
        card="IDEA-999",
        look_id="P7-1",
        family="ts_momentum",
        evidence_tier="novel",
        horizon=5,
        question="q",
        scope="time_series",
    )
    base.update(kw)
    return PR.Look(**base)


def _single_series():
    rng = np.random.default_rng(7)
    idx = pd.bdate_range("2010-01-01", periods=600)
    r = pd.DataFrame({"A": rng.normal(0, 0.01, 600)}, index=idx)
    s = pd.DataFrame({"A": rng.normal(size=600)}, index=idx)
    s = s + r["A"].shift(-1).fillna(0).to_frame().to_numpy() * 50
    return s, r


def test_single_series_result_unchanged():
    # Numbers recorded with the code before pooled looks existed (2026-12-03).
    s, r = _single_series()
    out = PR.statistic(_ts_look(), s, r)
    assert out["ic_mean"] == pytest.approx(0.1286843962722368, abs=1e-12)
    assert out["slope"] == pytest.approx(0.0028651415041783, abs=1e-15)
    assert out["t"] == pytest.approx(3.7498957384111593, abs=1e-10)
    assert out["n"] == 595
    assert _ts_look().spec_hash() == (
        "0544fba40f258b03244f773bac39b3e1f6ede8e8b6bea49a716fb7191cf11b47"
    )


def test_multi_column_time_series_refused_unless_pooled():
    score, rets = _panel(np.random.default_rng(0), T=300, N=4)
    with pytest.raises(PR.LookRefused, match="reads one series"):
        PR.statistic(_ts_look(), score, rets)
    out = PR.statistic(_ts_look(pooling="pooled_within"), score, rets)
    assert out["n_etfs"] == 4 and out["n_dates"] > 0 and out["n"] > 0


def test_pooling_refused_on_cross_sectional_look():
    score, rets = _panel(np.random.default_rng(0), T=300, N=4)
    look = _ts_look(scope="cross_sectional", pooling="pooled_within")
    with pytest.raises(PR.LookRefused, match="time-series looks only"):
        PR.statistic(look, score, rets)


def test_recorded_look_hashes_do_not_move():
    files = sorted(ROOT.glob("knowledge/studies/*/p7_looks.json"))
    recs = [r for f in files for r in json.loads(f.read_text())]
    assert len(recs) >= 4
    fields = [
        "card",
        "look_id",
        "family",
        "evidence_tier",
        "horizon",
        "question",
        "scope",
    ]
    for r in recs:
        # a look entered late (G200) never had a spec hash: it is known by its log record
        late = r.get("recorded_late", False)
        assert r["spec_hash"].startswith("log:") == late, r["signal_id"]
        if late:
            continue
        kw = {k: r[k] for k in fields}
        if "pooling" in r:  # a pooled look's record carries it, and it is in the hash
            kw["pooling"] = r["pooling"]
        look = PR.Look(**kw)
        assert look.spec_hash() == r["spec_hash"], r["signal_id"]


def test_pooling_enters_the_hash_only_when_not_default():
    assert _ts_look().spec_hash() == _ts_look(pooling="single").spec_hash()
    assert _ts_look().spec_hash() != _ts_look(pooling="pooled_within").spec_hash()


# ------------------------------------------------------------------ size and power


def _panel(rng, T=1000, N=20, rho=0.6, strength=0.0, phi=0.95):
    """Correlated assets (pairwise rho), a persistent score correlated across assets,
    daily returns; ``strength`` plants next-day timing on the score."""
    idx = pd.bdate_range("2005-01-03", periods=T)
    common_e = rng.normal(size=(T, 1))
    eps = np.sqrt(rho) * common_e + np.sqrt(1 - rho) * rng.normal(size=(T, N))
    z = np.zeros((T, N))
    shocks = np.sqrt(rho) * rng.normal(size=(T, 1)) + np.sqrt(1 - rho) * rng.normal(
        size=(T, N)
    )
    for t in range(1, T):
        z[t] = phi * z[t - 1] + np.sqrt(1 - phi**2) * shocks[t]
    drift = rng.normal(0.0004, 0.0002, size=N)  # each asset's own drift
    tilt = rng.normal(0, 1, size=N)  # static score level per asset
    r = drift + 0.01 * eps
    r[1:] += 0.01 * strength * z[:-1]
    score = pd.DataFrame(z + tilt, index=idx, columns=[f"E{i}" for i in range(N)])
    rets = pd.DataFrame(r, index=idx, columns=score.columns)
    return score, rets


def _naive_t(score, rets):
    fwd = PR.forward_returns(rets, H)
    x = score.stack()
    y = fwd.stack()
    d = pd.concat([x, y], axis=1).dropna()
    xd = d.iloc[:, 0] - d.groupby(level=1).transform("mean").iloc[:, 0]
    yd = d.iloc[:, 1] - d.groupby(level=1).transform("mean").iloc[:, 1]
    fit = ols_hac(yd.to_numpy(), xd.to_numpy()[:, None], lags=0)
    return fit["beta"][0] / fit["se"][0]


@pytest.mark.slow
def test_null_size_and_naive_over_rejection():
    look = _ts_look(horizon=H, pooling="pooled_within")
    dk, naive = [], []
    for seed in range(200):
        score, rets = _panel(np.random.default_rng(seed))
        dk.append(PR.statistic(look, score, rets)["t"])
        naive.append(_naive_t(score, rets))
    dk_rate = float(np.mean(np.array(dk) > 1.645))
    naive_rate = float(np.mean(np.array(naive) > 1.645))
    assert 0.02 <= dk_rate <= 0.09, dk_rate
    assert naive_rate > 0.15, naive_rate  # why Driscoll-Kraay is needed


def test_planted_signal_detected():
    look = _ts_look(horizon=H, pooling="pooled_within")
    score, rets = _panel(np.random.default_rng(11), strength=0.15)
    out = PR.statistic(look, score, rets)
    assert out["slope"] > 0 and out["t"] > 3.0, out
    assert out["ic_mean"] > 0


def test_drift_and_tilt_stay_out():
    # No timing, but drift lines up with the static tilt: a pooled OLS without the
    # within-asset demeaning would credit it; the pooled-within look must not.
    rng = np.random.default_rng(3)
    score, rets = _panel(rng, strength=0.0)
    tilt = score.mean()
    rets = rets - rets.mean() + 0.0005 * (tilt - tilt.mean()) / tilt.std()
    look = _ts_look(horizon=H, pooling="pooled_within")
    out = PR.statistic(look, score, rets)
    assert abs(out["t"]) < 3.0
