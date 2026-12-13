# 2026-12-14: created by researcher etf-pairs-rv (goal G131/G134, IDEA-094). Made-up data only.
"""Tests of the false-alarm model: alarms, features, labels, the fit, the left-out year, the trade and the luck check."""

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "knowledge/studies/2026-12-14_false_alarm_model"))
import alarm_model as am  # noqa: E402


def quiet(n=120, **kw):
    base = {"ratio": np.full(n, 0.9), "breadth": np.full(n, 0.5), "value": np.ones(n), "days": pd.bdate_range("2010-01-04", periods=n)}  # fmt: skip
    return SimpleNamespace(**{**base, **kw})


def with_trend(s):
    s.trend = pd.Series(s.ratio).diff(am.TREND).to_numpy()
    return s


def test_alarms_keep_21_sessions_apart():
    r = np.full(100, 0.9)
    r[[10, 11, 30, 31, 60]] = 1.0
    assert am.alarms(r) == [10, 31, 60]
    assert am.alarms(r + 0.1) == [0, 21, 42, 63, 84]


def test_features_and_labels_of_one_alarm():
    s = quiet()
    s.ratio[40], s.ratio[43], s.ratio[45] = 1.04, 1.12, 0.97
    s.breadth[40], s.breadth[45] = 0.8, 0.3
    s.value[44:] = 0.99  # a new low on session 4
    s.value[50:] = 0.96  # 4% under the alarm on session 10
    d = am.table(with_trend(s), [40]).iloc[0]
    assert (d["depth"], d["trend"], d["breadth"]) == pytest.approx((0.04, 0.14, 0.8))
    assert (d["ratio_change"], d["breadth_change"], d["new_low"]) == pytest.approx(
        (-0.07, -0.5, 1.0)
    )
    assert d["deepest"] == 1.12 and d["fall"] == pytest.approx(-0.04)
    assert d["real"] and d["still"] and d["later"] == pytest.approx(0.96 / 0.99 - 1)
    s.value[:] = 1.0
    s.value[62:] = 0.5  # session 22 is past the window
    d = am.table(with_trend(s), [40]).iloc[0]
    assert (
        not d["real"] and d["new_low"] == 1.0
    )  # a flat line counts as its own low: ties
    assert len(am.table(with_trend(s), [5, 40, 99])) == 1


def test_nothing_after_the_decision_enters_a_feature():
    rng = np.random.default_rng(0)
    a = quiet(ratio=0.9 + 0.2 * rng.random(120), breadth=rng.random(120), value=np.cumprod(1 + 0.01 * rng.standard_normal(120)))  # fmt: skip
    b = SimpleNamespace(**{k: np.array(v, copy=True) if k != "days" else v for k, v in vars(a).items()})  # fmt: skip
    for k in ("ratio", "breadth", "value"):
        getattr(b, k)[41:] *= 1.5
    assert am.table(with_trend(a), [40])[am.ONE].equals(
        am.table(with_trend(b), [40])[am.ONE]
    )
    c = SimpleNamespace(**{k: np.array(v, copy=True) if k != "days" else v for k, v in vars(a).items()})  # fmt: skip
    for k in ("ratio", "breadth", "value"):
        getattr(c, k)[46:] *= 1.5
    assert am.table(with_trend(a), [40])[am.TWO].equals(
        am.table(with_trend(c), [40])[am.TWO]
    )


def test_the_fit_is_the_usual_logistic_regression():
    from sklearn.linear_model import LogisticRegression

    rng = np.random.default_rng(1)
    x = rng.standard_normal((80, 3)) * [1, 5, 0.1] + [0, 2, 1]
    y = rng.random(80) < 1 / (1 + np.exp(1 - x[:, 0]))
    m = am.fit(x, y)
    z = (x - x.mean(0)) / x.std(0)
    ref = LogisticRegression(C=1.0, max_iter=5000, tol=1e-10).fit(z, y)
    assert m.b[1:] == pytest.approx(ref.coef_[0], abs=1e-4)
    assert m.b[0] == pytest.approx(ref.intercept_[0], abs=1e-4)
    assert am.score(m, x) == pytest.approx(ref.decision_function(z) - am.logit(y.mean()), abs=1e-3)  # fmt: skip


def test_a_left_out_year_is_scored_without_itself():
    rng = np.random.default_rng(2)
    x, y = rng.standard_normal((60, 3)), rng.random(60) < 0.3
    years = np.repeat([2010, 2011, 2012], 20)
    got = am.left_out(x, y, years)
    other = y.copy()
    other[years == 2011] = ~other[years == 2011]
    assert am.left_out(x, other, years)[years == 2011] == pytest.approx(
        got[years == 2011]
    )


def test_auc_counts_pairs():
    y = np.array([1, 1, 0, 0], bool)
    assert am.auc(np.array([3.0, 2.0, 1.0, 0.0]), y) == 1.0
    assert am.auc(np.array([1.0, 0.0, 1.0, 0.0]), y) == 0.5
    assert am.auc(np.array([0.0, 2.0, 1.0, 1.0]), y) == 0.5


def made_up_alarms(n, seed, pull):
    rng = np.random.default_rng(seed)
    d = pd.DataFrame(rng.standard_normal((n, 3)), columns=am.ONE)
    d["real"] = rng.random(n) < 1 / (1 + np.exp(1.2 - pull * d["depth"]))
    d["year"] = 2008 + np.arange(n) * 14 // n
    d["episode"] = np.arange(n) // 2
    return d


def test_a_planted_pattern_is_found_and_noise_is_not(monkeypatch):
    monkeypatch.setattr(am, "SHUFFLES", 100)
    monkeypatch.setattr(am, "DRAWS", 100)
    d = made_up_alarms(200, 3, 2.5)
    none = np.zeros(len(d))
    got = am.judged(d, am.ONE, "real", none, none)
    assert got["works"] and got["auc"]["out_of_sample"] > 0.8
    assert got["auc"]["in_sample"] >= got["auc"]["out_of_sample"]
    assert got["slopes"]["depth"]["lowest"] > 0.5
    works = [
        am.judged(made_up_alarms(53, s, 0.0), am.ONE, "real", np.zeros(53), np.zeros(53))["works"]
        for s in range(20)
    ]  # fmt: skip
    assert sum(works) <= 5


def test_the_companion_explains_a_line_and_not_noise():
    d = made_up_alarms(140, 4, 1.0)
    y = -d["depth"].to_numpy() + 0.1 * np.random.default_rng(0).standard_normal(140)
    got = am.companion(d, am.ONE, y)
    assert got["r2_in_sample"] > 0.95 and got["r2_out_of_sample"] > 0.95
    noise = am.companion(d, am.ONE, np.random.default_rng(1).standard_normal(140))
    assert noise["r2_out_of_sample"] < 0.05 < noise["r2_in_sample"] + 0.05


def test_how_long_the_action_is_on():
    out = am.held(100, [10, 40, 70], [True, True, False], [True, False, True])
    assert np.flatnonzero(out).tolist() == list(range(10, 30)) + list(range(40, 45))
    r = np.full(100, 1.0)
    r[18], r[33], r[60] = 1.10, 1.2, 1.2
    # alarm 10 waits for row 18 and holds to 38; alarm 31 finds 1.2 only while the book is out; alarm 52 acts on row 60
    got = am.deep_rule(r, [10, 31, 52])
    assert np.flatnonzero(got).tolist() == list(range(18, 38)) + list(range(60, 79 + 1))


def market(n=400, seed=3):
    import liq_rules as sq
    import liq_sandbox as sb

    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2010-01-04", periods=n)
    ex = pd.DataFrame(0.005 * rng.standard_normal((n, len(sq.UNIVERSE))), index=days, columns=sq.UNIVERSE)  # fmt: skip
    w = pd.DataFrame(0.1, index=days, columns=ex.columns)
    return sb, days, sb.market(ex, w, ex, pd.Series(4.0, index=ex.columns))


def test_the_daily_overlay_adds_up_to_what_an_exit_pays():
    sb, days, m = market()
    out = am.held(400, [100, 200], [True, True], [True, False])
    paid = sb.pays(out, m, am.SOLD, am.INTO)
    add = am.overlay(out, m)
    for x in paid.itertuples():
        t = np.arange(x.row + 1, x.end + 1)
        before = np.concatenate([[1.0], np.cumprod(1 + m.book[t])[:-1]])
        assert (add[t] * before).sum() == pytest.approx(x.paid, abs=1e-9)
    assert add[:101].any() == False and not add[260:].any()  # noqa: E712


def test_the_luck_check_refits_in_every_world_and_repeats():
    sb, days, m = market(900, 5)
    rng = np.random.default_rng(6)
    s = SimpleNamespace(ratio=0.85 + 0.2 * rng.random(900), breadth=rng.random(900), value=np.cumprod(1 + 0.01 * rng.standard_normal(900)), days=days)  # fmt: skip
    with_trend(s)
    got = am.luck(s, m, 1.0, worlds=8)
    assert got == am.luck(s, m, 1.0, worlds=8)
    assert 0 <= got["as_high"] <= 1 and am.luck(s, m, 1e9, worlds=4)["as_high"] == 0


def test_the_chance_shown_is_the_score_put_back():
    x = np.random.default_rng(3).standard_normal((60, 3))
    y = x[:, 0] + 0.5 * np.random.default_rng(4).standard_normal(60) > 0.8
    m = am.fit(x, y)
    p = am.chance(m, x)
    assert ((p >= 0) & (p <= 1)).all()
    assert ((p >= y.mean()) == (am.score(m, x) >= 0)).all()


def test_parts_counts_every_alarm_once():
    d = pd.DataFrame(
        {"real": [True, False, False, True], "depth": [0.01, 0.02, 0.2, 0.3]}
    )
    by = pd.cut(d["depth"], [-1, 0.1, 9], labels=["light", "deep"])
    assert am.parts(d, by, "real") == [
        {"group": "light", "alarms": 2, "real": 1},
        {"group": "deep", "alarms": 2, "real": 1},
    ]


def test_the_fall_by_class_stops_at_the_worst_close():
    s = quiet(n=40, value=np.r_[np.ones(11), 0.98, 0.95, np.full(27, 0.99)])
    each = np.zeros((40, 2))
    each[11], each[12], each[13] = (-0.02, 0.0), (-0.04, 0.01), (0.04, 0.0)
    m = SimpleNamespace(each=each, at={"LQD": 0, "IEF": 1})
    out = am.fall_by_sleeve(pd.DataFrame({"row": [10]}), s, m).iloc[0]
    assert out["credit"] == pytest.approx(-0.06) and out["treasuries"] == pytest.approx(
        0.01
    )
    assert out["stocks"] == 0
