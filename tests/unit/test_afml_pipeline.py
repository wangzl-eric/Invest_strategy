# 2026-12-07: created by researcher afml-etf-meta, goal G48 (RF-TEAM build, non-trial; DX67).
"""Known-answer tests for ``alpha_research.backtests.afml``: hand-checked small series for every piece, a
first-touch case for each barrier on both sides, and AFML's own sequential-bootstrap example."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
import sklearn

from alpha_research.backtests import afml
from alpha_research.backtests.strategies.labeling import TripleBarrierLabeler

# ----------------------------------------------------------------------------- bars


def test_ewma_vol_hand_value_and_warm_up():
    # span 3 -> alpha 0.5: weights 0.5, 1 on [0, 1]; mean 2/3, biased var 2/9, bias factor 2.25 -> var 0.5
    s = afml.ewma_vol(pd.Series([0.0, 1.0]), span=3, min_periods=2)
    assert np.isnan(s.iloc[0])
    assert s.iloc[1] == pytest.approx(np.sqrt(0.5), rel=1e-12)
    r = pd.Series(np.random.default_rng(1).normal(0, 0.01, 200))
    v = afml.ewma_vol(r)
    assert v.iloc[:59].isna().all() and np.isfinite(v.iloc[59])


def test_ewma_vol_is_past_only():
    r = pd.Series(np.random.default_rng(2).normal(0, 0.01, 300))
    a = afml.ewma_vol(r)
    r2 = r.copy()
    r2.iloc[150:] *= 5
    b = afml.ewma_vol(r2)
    assert np.allclose(a.iloc[:150], b.iloc[:150], equal_nan=True)
    assert not np.isclose(a.iloc[150], b.iloc[150])


def test_cusum_events_hand_series():
    r = np.array([np.nan, 0.01, 0.01, 0.015, -0.02, -0.02, 0.0])
    sigma = np.full(len(r), 0.01)  # threshold 3 x 1% = 3%
    pos, direction, size = afml.cusum_events(r, sigma, mult=3.0)
    assert pos.tolist() == [3, 5]
    assert direction.tolist() == [1, -1]
    assert size == pytest.approx([0.035 / 0.03, 0.04 / 0.03], rel=1e-12)


def test_cusum_threshold_uses_the_day_before():
    r = np.array([np.nan, 0.01, 0.01, 0.015, -0.02])
    sigma = np.array(
        [0.01, 0.01, 0.02, 0.01, 0.01]
    )  # day 3 is judged on sigma[2] = 2%: threshold 6%, not 3%
    pos, _, _ = afml.cusum_events(r, sigma, mult=3.0)
    assert pos.tolist() == []


def test_cusum_skips_missing_returns():
    r = np.array([np.nan, 0.02, np.nan, 0.02])
    pos, _, size = afml.cusum_events(r, np.full(4, 0.01), mult=3.0)
    assert pos.tolist() == [3] and size[0] == pytest.approx(0.04 / 0.03)


def test_dollar_bars_fixed_threshold():
    assert afml.dollar_bars([5, 5, 5, 5, 5], threshold=10).tolist() == [1, 3]
    assert afml.dollar_bars([5, np.nan, 5, 5], threshold=10).tolist() == [2]


def test_dollar_bars_trailing_threshold_and_start():
    dv = np.ones(6)  # trailing mean 1 from t = 1 (window 2), threshold 1.5
    assert afml.dollar_bars(dv, mult=1.5, window=2).tolist() == [1, 3, 5]
    assert afml.dollar_bars(dv, start=2, mult=1.5, window=2).tolist() == [3, 5]
    assert (
        afml.dollar_bars(np.ones(5), mult=1.0, window=10).tolist() == []
    )  # window never full


# ----------------------------------------------------------------------------- labels

DAYS = pd.bdate_range("2024-01-01", periods=8)


def _labels(path, side, pt=2.0, sl=1.0, unit="daily", h=4):
    close = pd.Series(path, index=DAYS[: len(path)], dtype=float)
    sigma = pd.Series(0.01, index=close.index)
    return afml.side_labels(
        close, sigma, close.index[:1], np.array([side]), h, pt, sl, unit
    ).iloc[0]


def test_labeler_extends_the_shared_labeler():
    lab = afml.SideBarrierLabeler(5, pd.Series(dtype=float))
    assert isinstance(lab, TripleBarrierLabeler)
    with pytest.raises(ValueError):
        afml.SideBarrierLabeler(5, pd.Series(dtype=float), side=0)
    with pytest.raises(ValueError):
        afml.SideBarrierLabeler(5, pd.Series(dtype=float), unit="weekly")


@pytest.mark.parametrize(
    "path, side, barrier, held, ret",
    [
        (
            [100, 101, 103, 100, 100],
            1,
            1,
            2,
            0.03,
        ),  # long: profit take at 102 first touched on day 2
        ([100, 99.5, 98.9, 100, 100], 1, -1, 2, -0.011),  # long: stop at 99 on day 2
        (
            [100, 100.5, 101.5, 99.5, 100.4],
            1,
            0,
            4,
            0.004,
        ),  # long: vertical after 4 sessions
        (
            [100, 99.5, 97.9, 100, 100],
            -1,
            1,
            2,
            0.021,
        ),  # short: profit take at 98 on day 2
        ([100, 101.2, 103, 100, 100], -1, -1, 1, -0.012),  # short: stop at 101 on day 1
        (
            [100, 99.5, 98.5, 100.5, 99.6],
            -1,
            0,
            4,
            0.004,
        ),  # short: vertical, earns the 0.4% fall
    ],
)
def test_first_touch_each_barrier_both_sides(path, side, barrier, held, ret):
    got = _labels(path, side)  # profit take 2 x 1%, stop 1 x 1% (asymmetric)
    assert got["barrier"] == barrier
    assert got["held"] == held
    assert got["ret"] == pytest.approx(ret, abs=1e-12)
    assert got["meta"] == int(ret > 0)
    assert not got["censored"]


def test_short_swaps_asymmetric_barriers():
    # a 1.5% fall: the short's profit take sits 2 x 1% below, so it is not reached (vertical, 0). A short read off
    # the long labeler without the swap would call the long's 1% stop a profit take (+1). The long is stopped.
    path = [100, 98.5, 98.5, 98.5, 98.5]
    assert _labels(path, -1)["barrier"] == 0
    assert _labels(path, 1)["barrier"] == -1


def test_barrier_unit_horizon_scales_by_root_h():
    path = [100, 101, 103, 100, 100]
    assert _labels(path, 1, pt=1, sl=1, unit="daily")["held"] == 1  # 101 >= 100 x 1.01
    assert (
        _labels(path, 1, pt=1, sl=1, unit="horizon")["held"] == 2
    )  # sqrt(4) x 1% = 2%: 103 >= 102


def test_censored_when_no_touch_and_too_few_sessions():
    close = pd.Series([100, 100.2, 100.1, 100.3], index=DAYS[:4], dtype=float)
    sigma = pd.Series(0.01, index=close.index)
    got = afml.side_labels(
        close, sigma, close.index[[0, 1]], np.array([1, -1]), 4, unit="daily"
    )
    assert got["censored"].tolist() == [True, True]
    with pytest.raises(ValueError):
        afml.side_labels(close, sigma, close.index[:1], np.array([0.0]), 4)


def test_side_labels_keep_event_order_across_sides():
    close = pd.Series([100, 101, 103, 99, 98, 97, 100, 104], index=DAYS, dtype=float)
    sigma = pd.Series(0.01, index=close.index)
    ev = close.index[[3, 0, 1]]
    got = afml.side_labels(close, sigma, ev, np.array([-1, 1, -1]), 2, unit="daily")
    assert got.index.equals(ev)
    one = [
        afml.side_labels(close, sigma, ev[[i]], np.array([s]), 2, unit="daily")
        for i, s in enumerate([-1, 1, -1])
    ]
    assert got.equals(pd.concat(one))


# ----------------------------------------------------------------------------- weights


def test_concurrency_hand_count():
    assert afml.concurrency([0, 2, 4], [3, 4, 6]).tolist() == [0, 1, 1, 2, 1, 1, 1]


def test_average_uniqueness_hand_values_and_groups():
    u = afml.average_uniqueness(
        np.zeros(3, int), np.array([0, 2, 4]), np.array([3, 4, 6])
    )
    assert u == pytest.approx([2.5 / 3, 0.75, 1.0], rel=1e-12)
    g = afml.average_uniqueness(np.array([0, 1]), np.array([0, 0]), np.array([3, 3]))
    assert g.tolist() == [1.0, 1.0]  # labels of different ETFs never overlap


def test_fixed_horizon_uniqueness_is_one_over_h():
    h, n = 5, 100
    start = np.arange(n)
    u = afml.average_uniqueness(np.zeros(n, int), start, start + h)
    inner = (start >= h - 1) & (start + h <= n - 1)
    assert np.allclose(u[inner], 1 / h, rtol=1e-12)


def test_sequential_bootstrap_afml_example():
    ind = afml.indicator_matrix([0, 2, 4], [3, 4, 6])
    assert ind.toarray().tolist() == [
        [1, 0, 0],
        [1, 0, 0],
        [1, 1, 0],
        [0, 1, 0],
        [0, 0, 1],
        [0, 0, 1],
    ]
    assert afml.bootstrap_probabilities(ind, np.zeros(6)) == pytest.approx([1 / 3] * 3)
    after_middle = ind[:, 1].toarray().ravel()
    assert afml.bootstrap_probabilities(ind, after_middle) == pytest.approx(
        [5 / 14, 3 / 14, 6 / 14], rel=1e-12
    )
    after_two = (ind[:, 1] + ind[:, 2]).toarray().ravel()
    assert afml.bootstrap_probabilities(ind, after_two) == pytest.approx(
        [5 / 11, 3 / 11, 3 / 11], rel=1e-12
    )


def test_sequential_bootstrap_draws_more_unique_samples():
    rng = np.random.default_rng(4)
    seq, std = [], []
    for _ in range(100):  # AFML 4.5.4: ten labels on 100 bars, spans up to 5 bars
        start = np.sort(rng.integers(0, 95, 10))
        end = start + rng.integers(1, 6, 10)
        for picks, out in (
            (afml.sequential_bootstrap(start, end, rng=rng), seq),
            (rng.integers(0, 10, 10), std),
        ):
            out.append(
                np.mean(
                    afml.average_uniqueness(np.zeros(10, int), start[picks], end[picks])
                )
            )
    assert np.median(seq) > np.median(std)


def test_indicator_matrix_blocks_groups_and_needs_bars():
    ind = afml.indicator_matrix([0, 0], [2, 2], group=[7, 3])
    assert ind.shape == (4, 2) and ind.toarray().sum(axis=0).tolist() == [2, 2]
    assert (ind.toarray()[:, 0] * ind.toarray()[:, 1]).sum() == 0
    with pytest.raises(ValueError):
        afml.indicator_matrix([1], [1])


# ----------------------------------------------------------------------------- cv


def test_purged_date_folds_hand_case():
    cal = pd.bdate_range("2024-01-01", periods=30)
    p0 = np.repeat(
        np.arange(30), 2
    )  # two ETFs, an event every session, label ends two sessions later
    train = pd.DataFrame(
        {"p0": p0, "p1": np.minimum(p0 + 2, 29), "col": np.tile([0, 1], 30)}
    )
    folds = list(afml.purged_date_folds(train, cal, n_folds=3, embargo=2))
    assert len(folds) == 3
    tr, te = folds[1]
    assert sorted(set(p0[te])) == list(range(10, 20))
    assert sorted(set(p0[tr])) == list(range(0, 8)) + list(
        range(22, 30)
    )  # 8, 9 purged; 20, 21 embargoed
    for tr, te in folds:  # a date's labels never split across train and test
        assert not set(p0[tr]) & set(p0[te])


def test_year_start_and_first_oos_year():
    cal = pd.bdate_range("2018-01-01", "2021-12-31")
    assert cal[afml.year_start(cal, 2020)] == pd.Timestamp("2020-01-01")
    events = {
        "a": pd.DataFrame({"p0": np.arange(0, 600)}),
        "b": pd.DataFrame({"p0": np.arange(0, 600, 2)}),
    }
    y, table = afml.first_oos_year(
        events, cal, minimum=240, horizon={"a": 5, "b": 5}, embargo=21
    )
    # 2019 starts at session 261: labels with p0 + 5 < 240 have ended, 235 of "a" and 118 of "b"; 2020 (session
    # 522): 496 and 248, both at least 240
    assert y == 2020
    assert table == [
        {"year": 2019, "a": 235, "b": 118},
        {"year": 2020, "a": 496, "b": 248},
    ]
    with pytest.raises(ValueError):
        afml.first_oos_year(events, cal, 240)


def test_yearly_walk_forward_has_no_leak_and_starts_at_y0():
    rng = np.random.default_rng(5)
    cal = pd.bdate_range("2015-01-01", "2019-12-31")
    n = 3000
    p0 = np.sort(rng.integers(0, len(cal) - 10, n))
    x = rng.normal(size=n)
    lab = pd.DataFrame(
        {
            "col": rng.integers(0, 4, n),
            "p0": p0,
            "pe": p0,
            "p1": p0 + 5,
            "f": x,
            "meta": (x + rng.normal(size=n) > 0).astype(int),
        }
    )
    out = afml.yearly_walk_forward(lab, cal, ["f"], 2017)
    first = cal[p0].year >= 2017
    for m in afml.MODELS:
        assert np.isfinite(out[m][first]).all() and np.isnan(out[m][~first]).all()
    assert out["n_train_first"] == int(
        (lab["p1"] < afml.year_start(cal, 2017) - 21).sum()
    )
    hi = out["logistic"][first & (x > 1)].mean()
    lo = out["logistic"][first & (x < -1)].mean()
    assert hi > 0.7 > 0.3 > lo


# ----------------------------------------------------------------------------- model, fracdiff, sizing


def _fit_data():
    rng = np.random.default_rng(48)
    x = rng.normal(size=(600, 3))
    y = (x[:, 0] + 0.5 * rng.normal(size=600) > 0).astype(int)
    return x, y, np.array([[-1.0, 0.0, 0.0], [0.0, 0.0, 0.0], [1.0, 0.0, 0.0]])


def test_meta_model_orders_probabilities():
    x, y, xt = _fit_data()
    for kind in afml.MODELS:
        p = afml.MetaModel(kind).fit(x, y, np.ones(len(y))).predict(xt)
        assert p[0] < 0.3 and p[0] < p[1] < p[2] and p[2] > 0.7
    with pytest.raises(ValueError):
        afml.MetaModel("forest")


@pytest.mark.skipif(
    sklearn.__version__ != "1.9.1",
    reason="HGB results move across scikit-learn versions; pinned to 1.9.1",
)
def test_meta_model_known_answer_on_pinned_sklearn():
    x, y, xt = _fit_data()
    want = {
        "logistic": [0.04008547814043076, 0.49350841199854234, 0.9578676794219159],
        "hgb": [0.07416795535246469, 0.5439274467245334, 0.9497286821702271],
    }
    for kind, p in want.items():
        got = afml.MetaModel(kind).fit(x, y, np.ones(len(y))).predict(xt)
        assert got == pytest.approx(p, rel=1e-9)


def test_ffd_weights_and_hand_series():
    assert afml.ffd_weights(1.0).tolist() == [1.0, -1.0]
    assert afml.ffd_weights(0.0).tolist() == [1.0]
    assert afml.ffd_weights(0.5)[:4].tolist() == [1.0, -0.5, -0.125, -0.0625]
    assert len(afml.ffd_weights(0.4)) == 55
    x = pd.Series([1.0, 2.0, 3.0, 4.0])
    out = afml.ffd(x, 0.5, thres=0.1)  # weights 1, -0.5, -0.125
    assert np.isnan(out.iloc[:2]).all()
    assert out.iloc[2:].tolist() == pytest.approx([3 - 1 - 0.125, 4 - 1.5 - 0.25])
    assert afml.ffd(pd.Series([1.0, 3.0, 6.0, 10.0]), 1.0).iloc[1:].tolist() == [
        2.0,
        3.0,
        4.0,
    ]


def test_bet_size_values():
    got = afml.bet_size(np.array([0.3, 0.5, 0.55, 0.7, 1.0]))
    assert got[:2].tolist() == [0.0, 0.0]
    assert got[2] == pytest.approx(0.0800556, abs=1e-6)
    assert got[3] == pytest.approx(0.3374794, abs=1e-6)
    assert np.all(np.diff(got) >= 0) and got[-1] <= 1


def test_quantile_keep_hand_case():
    keep = afml.quantile_keep(
        np.array([1.0, 2, 3, 4, 5, 10]), np.array([0, 0, 0, 0, 0, 1]), q=0.6
    )
    assert keep.tolist() == [
        False,
        False,
        True,
        True,
        True,
        True,
    ]  # 40% quantile of 1..5 is 2.6


def _past_keep_brute(p, group, side, when, q, warm):
    keep = np.empty(len(p), bool)
    for i in range(len(p)):
        own = p[(group == group[i]) & (when < when[i])]
        pool = p[(side == side[i]) & (when < when[i])]
        if len(own) >= warm:
            keep[i] = p[i] >= np.quantile(own, 1 - q)
        elif len(pool) >= warm:
            keep[i] = p[i] >= np.quantile(pool, 1 - q)
        else:
            keep[i] = True
    return keep


def test_past_quantile_keep_equals_brute_force():
    rng = np.random.default_rng(6)
    when = np.sort(rng.integers(0, 300, 900))
    group = rng.integers(0, 10, 900)
    when, group = np.unique(
        np.c_[when, group], axis=0
    ).T  # one trade per group and time
    side = np.where(group % 2 == 1, 1, -1)
    p = rng.random(len(when))
    for q, warm in ((0.7, 20), (0.5, 5)):
        fast = afml.past_quantile_keep(p, group, side, when, q, warm)
        assert np.array_equal(fast, _past_keep_brute(p, group, side, when, q, warm))
    assert afml.past_quantile_keep(
        p[:3], group[:3], side[:3], when[:3]
    ).all()  # warm-up: taken


# ----------------------------------------------------------------------------- nulls, power


def test_side_rotation_hand_case_and_counts():
    rot = afml.SideRotation(
        np.zeros(4, int), np.array([3, 1, 0, 2])
    )  # time order: rows 2, 1, 3, 0
    keep = np.array([False, True, True, True])  # in time order: T, T, T, F
    out = rot.draw(keep, 0.25)  # shift 1: in time order F, T, T, T
    assert out[[2, 1, 3, 0]].tolist() == [False, True, True, True]
    assert rot.draw(keep, 0.0).tolist() == keep.tolist()
    rng = np.random.default_rng(7)
    g = rng.integers(0, 12, 500)
    k = rng.random(500) < 0.7
    r = afml.SideRotation(g, rng.permutation(500))
    for u in rng.uniform(0.1, 0.9, 20):
        assert np.array_equal(
            np.bincount(g, r.draw(k, u).astype(float)), np.bincount(g, k.astype(float))
        )


def test_shuffle_within_keeps_each_group():
    rng = np.random.default_rng(8)
    g = rng.integers(0, 5, 200)
    v = rng.random(200)
    out = afml.shuffle_within(v, g, np.random.default_rng(9))
    for c in range(5):
        assert sorted(out[g == c]) == sorted(v[g == c])
    assert not np.array_equal(out, v)


def test_wilson_and_binomial():
    assert afml.wilson(3, 40) == pytest.approx(
        [0.025835556771858226, 0.19864530159097524], rel=1e-12
    )
    assert all(np.isnan(afml.wilson(0, 0)))
    assert afml.above_nominal(5, 10, 0.5) == pytest.approx(638 / 1024, rel=1e-12)


def test_centred_power_hand_case():
    df = pd.DataFrame(
        {
            "k": [0, 0, 0, 0, 1, 1, 1],
            "w": [0, 1, 2, 3, 0, 1, 2],
            "Z": [-1.0, 0.0, 1.0, 0.0, 2.0, 1.0, 3.0],
        }
    )
    out = afml.centred_power(df, 2.0, [0, 1], 4, 3)
    assert out["bar"] == pytest.approx(2 * np.sqrt(2 / 3), rel=1e-12)
    assert out["power"][1]["passes"] == 2 and out["power"][1]["n"] == 3
    assert out["strength0_pass_rate"] == 0.0


def test_probit_min_effect_crosses_the_level():
    from scipy.stats import norm

    x = np.linspace(0.0, 0.1, 200)
    y = (np.random.default_rng(10).random(200) < norm.cdf(-2 + 30 * x)).astype(float)
    got = afml.probit_min_effect(x, y)
    assert norm.cdf(got["a"] + got["b"] * (got["auc_at_level"] - 0.5)) == pytest.approx(
        0.2, abs=1e-9
    )
    assert afml.probit_min_effect(x, np.zeros(200))["auc_at_level"] is None
