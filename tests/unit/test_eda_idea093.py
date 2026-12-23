"""IDEA-093's definitions (plan §5) on made-up data: the mix, squeeze days, falls, readings, gates, luck, power."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

FOLDER = (
    Path(__file__).resolve().parents[2]
    / "knowledge/studies/2026-12-13_eda_liquidity_gate"
)
sys.path.insert(0, str(FOLDER))

import liq_inputs as li  # noqa: E402
import liq_rules as sq  # noqa: E402

pytestmark = pytest.mark.unit


def made_up(n=700, seed=0, end="2021-12-31"):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range(end=end, periods=n)
    vol = np.linspace(0.002, 0.02, len(sq.UNIVERSE))
    market = rng.standard_normal(n)
    noise = rng.standard_normal((n, len(sq.UNIVERSE)))
    x = (0.5 * market[:, None] + np.sqrt(0.75) * noise) * vol
    return pd.DataFrame(x, index=days, columns=sq.UNIVERSE)


# ------------------------------------------------------------------ the mix
def test_mix_gives_every_sleeve_the_same_risk_and_ten_percent_in_all():
    ex = made_up()
    w = sq.mix_weights(ex, sq.SLEEVES)
    t = 400
    past = ex.iloc[t - sq.VOL + 1 : t + 1]
    assert (past * w.iloc[t]).sum(axis=1).std() * np.sqrt(252) == pytest.approx(0.10)
    risks = [
        (past[list(v)] * w.iloc[t][list(v)]).sum(axis=1).std()
        for v in sq.SLEEVES.values()
    ]
    assert max(risks) == pytest.approx(min(risks))
    inside = w.iloc[t][sq.SLEEVES["stocks"]] * past[sq.SLEEVES["stocks"]].std()
    assert inside.max() == pytest.approx(inside.min())


def test_weights_read_nothing_later_and_wait_for_every_sleeve():
    ex = made_up()
    ex.iloc[:100, ex.columns.get_loc("TIP")] = np.nan  # TIP starts on row 100
    ex.iloc[:300, ex.columns.get_loc("HYG")] = np.nan  # HYG joins a live sleeve
    w = sq.mix_weights(ex, sq.SLEEVES)
    assert w.iloc[: 100 + sq.VOL - 1].isna().all().all()
    assert w.iloc[100 + sq.VOL - 1].notna().all()
    assert (w["HYG"].iloc[200 : 300 + sq.VOL - 1] == 0).all()
    assert w["HYG"].iloc[300 + sq.VOL - 1] > 0
    later = ex.copy()
    later.iloc[500:] *= 7
    pd.testing.assert_frame_equal(
        sq.mix_weights(later, sq.SLEEVES).iloc[:500], w.iloc[:500]
    )


def test_sleeve_results_hold_the_mix_for_ten_sessions():
    ex = made_up()
    w = sq.mix_weights(ex, sq.SLEEVES)
    got = sq.sleeve_results(w, ex, sq.SLEEVES)
    t = 300
    grown = (1 + ex.iloc[t + 1 : t + 1 + sq.H]).prod() - 1
    want = {
        k: (w.iloc[t][list(v)] * grown[list(v)]).sum() for k, v in sq.SLEEVES.items()
    }
    assert got.iloc[t].to_dict() == pytest.approx(want)
    assert got.iloc[-sq.H :].isna().all().all()


# ------------------------------------------------------------------ squeeze days and squeezes
def test_every_condition_of_d1_is_needed():
    i = pd.RangeIndex(5)
    parts = pd.DataFrame(
        [
            [-0.01, -0.01, -0.01, -0.01, 0.0],  # a squeeze: −4%, four of five
            [-0.01, -0.01, -0.01, -0.005, 0.0],  # −3.5% only
            [-0.03, -0.01, -0.01, 0.001, 0.001],  # three sleeves
            [-0.01, -0.01, -0.01, -0.01, 0.0],  # the dollar rises too little
            [-0.01, -0.01, -0.01, -0.01, 0.0],  # the spread widens too little
        ],
        index=i,
        columns=list(sq.SLEEVES),
    )
    one = pd.Series(1.0, index=i)
    usd = pd.Series([1.0, 2, 2, 0.9, 2], index=i)
    baa = pd.Series([1.0, 2, 2, 2, 0.9], index=i)
    assert sq.d1_days(parts, usd, one, baa, one, breadth=4).tolist() == [
        True,
        False,
        False,
        False,
        False,
    ]


def test_squeeze_days_at_most_21_sessions_apart_are_one_squeeze():
    days = pd.Series(False, index=range(100))
    days[[5, 26, 48, 90]] = True
    assert sq.squeezes(days) == [(5, 26), (48, 48), (90, 90)]
    assert sq.squeezes(days & False) == []


def test_fall_runs_to_the_low_and_marks_the_rows_with_half_of_it_ahead():
    path = [1.00, 0.99, 0.97, 0.96, 0.93, 0.90, 0.92, 0.95] + [0.97] * 10
    level = pd.DataFrame({"A": path})
    w = pd.DataFrame({"A": np.ones(len(path))})
    f = sq.fall_of(0, 2, w, level)
    assert (f.first, f.low) == (0, 5)
    assert f.depth == pytest.approx(0.10)
    assert f.in_time.tolist() == [
        0,
        1,
        2,
        3,
    ]  # at 0.96 0.06 is ahead, at 0.93 only 0.03


def test_ordinary_move_is_one_deviation_of_ten_sessions():
    rng = np.random.default_rng(1)
    d = pd.bdate_range("2000-01-03", periods=600)
    x = pd.Series(100 * np.exp(np.cumsum(0.004 * rng.standard_normal(600))), index=d)
    m = sq.ordinary_move(x, log=True)
    assert m.iloc[: sq.MIN_MOVE].isna().all() and m.iloc[sq.MIN_MOVE] > 0
    assert m.iloc[-1] == pytest.approx(0.004 * np.sqrt(10), rel=0.15)


# ------------------------------------------------------------------ readings
def test_percentile_counts_earlier_values_only_and_ties_by_half():
    rng = np.random.default_rng(2)
    x = pd.Series(
        np.round(rng.standard_normal(400), 1),
        index=pd.bdate_range("2001-01-01", periods=400),
    )
    got = sq.percentile_so_far(x, least=126)
    for t in (126, 200, 399):
        past = x.iloc[:t]
        want = ((past < x.iloc[t]).sum() + 0.5 * (past == x.iloc[t]).sum()) / t
        assert got.iloc[t] == pytest.approx(want)
    assert got.iloc[:126].isna().all()


def test_percentile_skips_blank_days_and_the_years_before_1993():
    x = pd.Series(np.arange(300.0), index=pd.bdate_range("1992-06-01", periods=300))
    x.iloc[250] = np.nan
    got = sq.percentile_so_far(x, least=100)
    start = (x.index < "1993-01-01").sum()
    first = start + 100 + 1  # one blank day among the first hundred
    assert got.iloc[:first].isna().all() and got.iloc[first] == 1.0


def test_range_spread_finds_a_planted_spread_and_is_never_negative():
    rng = np.random.default_rng(3)
    n, m, true = 1500, 390, 0.01
    mid = 100 * np.exp(
        np.cumsum(0.01 / np.sqrt(m) * rng.standard_normal((n, m)).ravel())
    ).reshape(n, m)
    trade = mid * (1 + true / 2 * rng.choice([-1, 1], size=(n, m)))
    f = lambda a: pd.DataFrame({"X": a})  # noqa: E731
    s = sq.range_spread(f(trade.max(1)), f(trade.min(1)), f(trade[:, -1]))["X"]
    assert (s.dropna() >= 0).all()
    assert 0.007 < s.mean() < 0.013


def test_failed_hedges_is_high_when_bonds_and_gold_fall_with_stocks():
    rng = np.random.default_rng(4)
    spy = pd.Series(0.01 * rng.standard_normal(200))
    helps = pd.DataFrame({"SPY": spy, "IEF": -0.3 * spy, "GLD": -0.5 * spy})
    fails = pd.DataFrame({"SPY": spy, "IEF": 0.3 * spy, "GLD": 0.5 * spy})
    assert sq.failed_hedges(helps, "SPY", ["IEF", "GLD"]).iloc[-1] < 0
    assert sq.failed_hedges(fails, "SPY", ["IEF", "GLD"]).iloc[-1] > 0


# ------------------------------------------------------------------ gates
def test_gates_switch_and_stay():
    avg = pd.Series([0.5, 0.79, 0.80, 0.6, 0.5, 0.49, 0.7, 0.9])
    assert sq.five_gate(avg).tolist() == [
        False,
        False,
        True,
        True,
        True,
        False,
        False,
        True,
    ]
    curve = pd.Series([0.9, 1.0, 1.0, 0.95, 0.9])
    pct = pd.DataFrame(
        {"vix_curve": [0.5, 0.95, 0.95, 0.7, 0.4], "dollar": [0.9, 0.7, 0.8, 0.6, 0.3]}
    )
    assert sq.pair_gate(curve, pct).tolist() == [False, False, True, True, False]
    vix = pd.Series([1.1, 1.1, 0.9, 0.9, 0.9, 0.9, 0.9, 0.9])
    assert sq.vix_gate(vix).tolist() == [
        False,
        True,
        True,
        True,
        True,
        True,
        False,
        False,
    ]


def test_alarms_are_in_time_late_or_false():
    falls = [sq.Fall(10, 12, 18, 0.05, np.array([10, 11, 12, 13]))]
    out = pd.Series(False, index=range(60))
    out[3:5] = True  # over before the fall
    out[8:12] = True  # still out on the first squeeze day
    out[16:20] = True  # inside the fall, too late
    out[40:45] = True
    assert sq.judge(out, falls)["kind"].tolist() == [
        "false",
        "in time",
        "late",
        "false",
    ]
    assert sq.caught(out.to_numpy(), falls).tolist() == [True]


def test_luck_is_the_share_of_random_dates():
    rng = np.random.default_rng(5)
    n = 4000
    out = np.zeros(n, bool)
    for s in rng.choice(n - 20, 40, replace=False):
        out[s : s + 10] = True
    falls = [
        sq.Fall(int(a), int(a) + 2, int(a) + 8, 0.05, np.arange(a, a + 5))
        for a in range(200, 3800, 300)
    ]
    c = sq.shifted_counts(out, falls, runs=1000)
    reach = np.convolve(out, np.ones(5), "valid") > 0
    assert c.mean() / len(falls) == pytest.approx(reach.mean(), abs=0.03)


# ------------------------------------------------------------------ power
def test_power_matches_the_table_of_the_plan():
    alpha = 0.067 / 4
    assert sq.needed(2, 0.15, alpha) is None
    table = {
        3: (3, 0.06, 0.08),
        4: (3, 0.18, 0.21),
        5: (4, 0.09, 0.12),
        8: (5, 0.17, 0.22),
        10: (5, 0.37, 0.39),
        20: (8, 0.58, 0.55),
    }
    for n, (k, at40, avg) in table.items():
        assert sq.needed(n, 0.15, alpha) == k
        assert sq.pass_probability(n, 0.15, alpha, 0.40) == pytest.approx(
            at40, abs=0.006
        )
        assert sq.pass_probability(n, 0.15, alpha) == pytest.approx(avg, abs=0.006)
    assert sq.pass_probability(2, 0.15, alpha) == 0.0


# ------------------------------------------------------------------ inputs
def test_par_bond_earns_its_coupon_and_loses_duration():
    d = pd.date_range("2001-01-01", periods=3)
    r = li.par_bond(pd.Series([8.0, 8.0, 8.1], index=d))
    assert r.iloc[0] == pytest.approx(0.08 / 365.25)
    assert r.iloc[1] == pytest.approx(0.08 / 365.25 - 0.00984, abs=0.0002)


def test_the_unseen_years_give_counts_and_nothing_else(monkeypatch):
    ex = made_up(n=1300, seed=6, end="2025-09-30")
    days = ex.index
    rng = np.random.default_rng(7)
    obs = pd.DataFrame(
        {
            "DTWEXBGS": 110 * np.exp(np.cumsum(0.003 * rng.standard_normal(len(days)))),
            "BAA10Y": 2 + np.cumsum(0.02 * rng.standard_normal(len(days))),
        },
        index=days,
    )
    monkeypatch.setattr(li, "bars", lambda end: SimpleNamespace(ex=ex, days=days))
    monkeypatch.setattr(li, "described", lambda series, end: obs)
    got = li.count_unseen()
    assert set(got) == {"d1", "d2", "sessions"}
    assert all(type(v) is int for v in got.values())
    assert got["d2"] >= got["d1"]


# ------------------------------------------------------------------ the checks of step 1, end to end on made-up data
def made_up_context(monkeypatch, seed=8):
    """A whole context from made-up bars, so that every check runs before it sees a real number."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "idea093_checks", FOLDER / "checks.py"
    )
    checks = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(checks)

    rng = np.random.default_rng(seed)
    n = 4200
    ex = made_up(n=n, seed=seed, end="2021-12-31")
    days = ex.index
    crash = [900, 1800, 2900, 3700]
    for c in crash:
        ex.iloc[c : c + 8] -= 0.8 * ex.std() * 2
    close = 100 * (1 + ex).cumprod()
    wide = 1 + np.abs(0.004 * rng.standard_normal(ex.shape))
    panel = {
        "ret": ex,
        "close": close,
        "high": close * wide,
        "low": close / wide,
        "open": close.shift(1).fillna(100.0),
        "volume": pd.DataFrame(
            1e6 * np.exp(0.3 * rng.standard_normal(ex.shape)),
            index=days,
            columns=ex.columns,
        ),
    }

    def walk(start, step, lift=0.0):
        d = step * rng.standard_normal(n)
        for c in crash:
            d[c : c + 10] += lift
        return start + np.cumsum(d)

    fred = pd.DataFrame(
        {
            "VIXCLS": 18 + 3 * np.abs(rng.standard_normal(n)),
            "VXVCLS": 20.0,
            "DTWEXBGS": walk(100, 0.2, 0.3),
            "DFF": 2.0,
            "DTB3": walk(2, 0.01),
            "BAA10Y": walk(3, 0.02, 0.04),
            "DFII10": walk(1, 0.03),
            "T10YIE": walk(2, 0.03),
            "DGS10": walk(3, 0.04),
            "WRESBAL": walk(2000, 10),
        },
        index=days,
    )
    for c in crash:
        fred.iloc[c - 3 : c + 15, fred.columns.get_loc("VIXCLS")] = 45.0
    b = SimpleNamespace(panel=panel, days=days, cash=pd.Series(0.0, index=days), ex=ex)
    names = [c for v in sq.OLD_SLEEVES.values() for c in v]
    old = pd.DataFrame(
        0.01 * rng.standard_normal((n, len(names))), index=days, columns=names
    )
    frame = SimpleNamespace(
        days=days, ex=old, dollar=fred["DTWEXBGS"], spread=fred["BAA10Y"], cash=b.cash
    )

    from alpha_research.quant_data import research
    from knowledge.shared.eda import data

    monkeypatch.setattr(research, "check_verified", lambda *a, **k: ([], []))
    monkeypatch.setattr(data, "load_fred", lambda *a, **k: fred)
    monkeypatch.setattr(li, "bars", lambda end: b)
    monkeypatch.setattr(li, "described", lambda series, end: fred[series])
    monkeypatch.setattr(li, "old_frame", lambda end: frame)
    monkeypatch.setattr(li, "count_unseen", lambda: {"d1": 2, "d2": 9, "sessions": 900})
    monkeypatch.setattr(li, "count_old", lambda: {"d1_old": 7, "sessions": 3600})
    ctx = checks.build_context()
    return checks, ctx


def test_step_one_runs_on_made_up_data_and_finds_the_planted_squeezes(monkeypatch):
    checks, ctx = made_up_context(monkeypatch)
    assert 3 <= len(ctx.squeezes) <= 8
    for name in (
        "episode_counts",
        "more_than_bad_luck",
        "older_years_usable",
        "power_measured",
    ):
        res = getattr(checks, name)(ctx)
        assert res.status in ("holds", "refuted", "undecided"), name
    assert ctx.cache["sims"]["seen"].mean() < 12


def test_step_two_runs_on_made_up_data(monkeypatch):
    checks, ctx = made_up_context(monkeypatch)
    days, rng = ctx.bars.days, np.random.default_rng(9)
    flags = pd.DataFrame(
        (rng.random((len(days), len(checks.REGIMES))) < 0.2).astype(float),
        index=days,
        columns=checks.REGIMES,
    )
    monkeypatch.setattr(checks, "load_regimes", lambda *a, **k: flags)
    tuesdays = days[days.weekday == 1]
    net = pd.Series(
        np.cumsum(0.01 * rng.standard_normal(len(tuesdays))), index=tuesdays
    )
    monkeypatch.setattr(li, "asset_manager_net", lambda codes, end: net)
    monkeypatch.setattr(
        li, "currency_basket", lambda roots, end: np.log(ctx.fred["DTWEXBGS"])
    )
    w = ctx.lab["weights"].fillna(0.0)
    same = SimpleNamespace(weights=w, excess=checks.mix_daily(ctx).dropna())
    monkeypatch.setattr(li, "plain_core", lambda: same)
    monkeypatch.setattr(li, "trend_book", lambda: same)
    names = [
        "who_funds_cut",
        "who_fund_volume",
        "pressure_slow_bonds_fall_most",
        "pressure_dealers_step_back",
        "trace_separate_signs",
        "trace_rare",
        "trace_vix_alone",
        "fail_rate_shock",
        "fail_rescue",
        "fail_from_calm",
        "fail_dollar_falls",
        "label_is_the_book",
        "dollar_as_traded",
        "cost_per_round_trip",
    ]
    got = {n: getattr(checks, n)(ctx) for n in names}
    assert got["label_is_the_book"].status == "holds"
    assert got["label_is_the_book"].numbers["core_daily"] == 1.0
    assert (
        got["dollar_as_traded"].numbers["rank_correlation_with_currency_futures"] == 1.0
    )
    assert got["who_fund_volume"].numbers["median_all_days"] == pytest.approx(
        1.0, abs=0.1
    )


def test_weekly_release_shows_a_week_on_the_next_tuesday():
    days = pd.bdate_range("2020-03-02", "2020-03-20")
    v = pd.Series(np.arange(len(days), dtype=float), index=days)
    got = li.weekly_release(v, days)
    assert np.isnan(got.loc["2020-03-09"])  # Monday: not out before the close
    assert got.loc["2020-03-10"] == v.loc["2020-03-06"] == got.loc["2020-03-16"]
    assert got.loc["2020-03-17"] == v.loc["2020-03-13"]


# ------------------------------------------------------------------ the tree model, on made-up inputs
def made_up_inputs(n=3400, seed=10):
    import liq_model as lm

    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2008-06-06", periods=n)
    z = np.zeros((n, len(lm.INPUTS)))
    e = rng.standard_normal(z.shape)
    for t in range(1, n):
        z[t] = 0.95 * z[t - 1] + np.sqrt(1 - 0.95**2) * e[t]
    x = np.round(np.argsort(np.argsort(z, axis=0), axis=0) / n, 2)
    shapes = [lm.Shape((0, 1, 2, 4), (0, 1, 2, 3, 4, 5), 9)] * 4
    ripe = (x[:, 0] >= 0.9) & (x[:, 1] >= 0.8)
    y, squeeze, falls = lm.place(shapes, [300, 1200, 2200, 3000], n)
    five = np.column_stack([x[:, i] for i in range(5)])
    return lm, {
        "days": days,
        "x": x,
        "five": five,
        "y": y,
        "squeeze": squeeze,
        "falls": falls,
        "shapes": shapes,
        "block": lm.blocks(days),
        "budget": five.mean(1) >= np.quantile(five.mean(1), 0.97),
        "ripe": ripe,
    }


def test_no_training_label_reaches_into_a_scored_block():
    lm, d = made_up_inputs()
    b = d["block"]
    assert sorted(np.unique(b)) == list(range(7))
    rows = np.flatnonzero(lm.train_rows(b, [3], [0, 1, 2, 4, 5, 6]))
    inside = np.flatnonzero(b == 3)
    assert not np.isin(rows, np.arange(inside[0] - 10, inside[-1] + 22)).any()
    assert inside[0] - 11 in rows and inside[-1] + 22 in rows


def test_weights_give_every_squeeze_the_same_say():
    lm, d = made_up_inputs()
    w = lm.sample_weights(d["y"], d["squeeze"])
    per = [w[d["squeeze"] == k].sum() for k in range(4)]
    assert max(per) == pytest.approx(min(per))
    assert w[d["y"]].sum() == pytest.approx(w[~d["y"]].sum())


def test_the_trees_find_a_strong_pattern_and_nothing_in_noise():
    lm, d = made_up_inputs()
    ripe = np.flatnonzero(d["ripe"][:-40])
    starts, last = [], -200
    for r in ripe:
        if r - last >= 150:
            starts.append(int(r))
            last = r
    shapes = [d["shapes"][0]] * len(starts)
    y, squeeze, falls = lm.place(shapes, starts, len(d["y"]))
    makers = [lambda: lm.trees(2, 50)]

    def auc(x):
        o = lm.nested(x, y, squeeze, d["block"], d["budget"], makers)
        return lm.auc_inside(o.score, y, d["block"])

    assert auc(d["x"]) > 0.85
    noise = [auc(lm.noise_inputs(d["x"], np.random.default_rng(k))) for k in range(6)]
    assert 0.35 < np.mean(noise) < 0.65


def test_a_world_of_each_kind_runs_for_both_models():
    lm, d = made_up_inputs()
    for kind in ("noise", "moved", "planted"):
        r = lm.world(kind, 0, d, "linear")
        assert 0 <= r["p"] <= 1 and 0 <= r["auc_out"] <= 1
    assert lm.world("moved", 1, d, "trees")["caught"] >= 0


def test_more_planted_squeezes_stay_apart_and_run_through_all_gates():
    lm, d = made_up_inputs()
    starts = lm.scatter(16, d, np.random.default_rng(3))
    assert len(starts) == 16 and lm.apart(starts)
    rows = lm.lesson(8, 0, d)
    assert [r["gate"] for r in rows] == ["told", "trees", "linear"]
    assert all(0 <= r["caught"] <= 1 and 0 <= r["p"] <= 1 for r in rows)


def test_fairness_reads_the_same_planted_worlds_as_the_control():
    lm, d = made_up_inputs()
    r = lm.fairness(d, worlds=4)
    assert 0 <= r["told_gate_beats_luck_on_the_control_worlds"] <= 4
    share = r["share_that_begin_on_a_ripe_day"]
    starts = [
        lm.planted_starts(d, np.random.default_rng([lm.SEED, 3, k])) for k in range(4)
    ]
    assert share["control"] == pytest.approx(
        np.mean([d["ripe"][x].mean() for x in starts]), abs=0.0051
    )


# ------------------------------------------------------------------ step 4: the looks, before they are run
def test_open_to_open_is_what_a_trade_at_the_next_open_earns():
    import liq_looks as lk

    days = pd.bdate_range("2021-01-04", periods=4)
    o = pd.DataFrame({"A": [100.0, 102.0, 101.0, 105.0]}, index=days)
    c = pd.DataFrame({"A": [101.0, 100.0, 104.0, 106.0]}, index=days)
    cash = pd.Series(0.001, index=days)
    got = lk.open_to_open(c.pct_change(), o, c, cash)["A"]
    assert got.iloc[0] == pytest.approx(102 / 100 - 1 - 0.001)
    assert got.iloc[2] == pytest.approx(105 / 101 - 1 - 0.001)
    assert np.isnan(got.iloc[3])  # the next open is not known yet


def test_a_payoff_runs_from_the_open_after_the_alarm_to_the_open_after_the_buy_back():
    import liq_looks as lk

    days = pd.bdate_range("2019-01-01", periods=10)
    out = pd.Series([0, 0, 1, 1, 1, 0, 0, 0, 0, 1], index=days).astype(bool)
    w = pd.DataFrame({"SPY": 2.0}, index=days)
    moves = pd.DataFrame({"SPY": np.arange(10) / 1000.0}, index=days)
    moves.iloc[-1] = np.nan
    book = lk.held(w, moves)
    assert np.isnan(book.iloc[0]) and book.iloc[3] == pytest.approx(0.006)
    p = lk.payoffs(out, book, w, pd.Series({"SPY": 5.0}))
    # alarm at the close of row 2, buy-back at the close of row 5: rows 3, 4 and 5 are missed
    missed = 1.006 * 1.008 * 1.010 - 1
    assert len(p) == 1 and p["missed"].iloc[0] == pytest.approx(missed)
    assert p["cost"].iloc[0] == pytest.approx(2 * 2.0 * 3 * 5 / 1e4)
    assert p["payoff"].iloc[0] == pytest.approx(-missed - 0.006)
    assert not p["known"].iloc[0]


def test_premium_leaves_out_the_known_squeezes_and_break_even_is_payout_over_premium():
    import liq_looks as lk

    days = pd.bdate_range("2008-06-06", "2021-12-31")
    p = pd.DataFrame(
        {
            "on": pd.to_datetime(["2008-09-10", "2012-05-01", "2020-02-27"]),
            "back": pd.to_datetime(["2008-11-20", "2012-05-20", "2020-03-30"]),
            "payoff": [0.20, -0.05, 0.10],
            "known": [True, False, True],
        }
    )
    r = lk.insurance(p, days)
    years = (~lk.known_rows(days)).sum() / 252
    assert r["premium_a_year"] == pytest.approx(-0.05 / years)
    assert r["payout"] == pytest.approx(0.15)
    assert r["break_even_years"] == pytest.approx(0.15 / 0.05 * years)
    later = lk.insurance(p.iloc[1:], days[days >= "2012-03-01"])
    assert later["payout"] == pytest.approx(0.10)  # the book did not live through 2008


def test_the_words_of_the_plan():
    import liq_looks as lk

    c = {"outside": {"caught": 2, "by_luck": 0.4, "p": 0.05}}
    assert lk.word(1e-4, 0.05, c, 0.01) == "holds"
    assert lk.word(1e-4, 0.30, c, 0.01) == "undecided"
    assert lk.word(-1e-4, 0.05, c, 0.01) == "refuted"
    c["outside"]["caught"] = 0
    assert lk.word(1e-4, 0.05, c, 0.01) == "refuted"


def test_one_row_per_alarm_with_its_word_and_its_payoffs():
    """Two alarms, one inside a fall with all of it ahead, one far from any: in time and false, and each pays what the
    book lost or earned from the next open on."""
    import liq_looks as lk

    days = pd.bdate_range("2012-01-02", periods=40)
    out = pd.Series(False, index=days)
    out.iloc[5:9] = out.iloc[25:27] = True
    w = pd.DataFrame({"SPY": 1.0}, index=days)
    moves = pd.DataFrame({"SPY": 0.01}, index=days)
    moves.iloc[6:10] = -0.02
    late = w.copy()
    late.iloc[:20] = np.nan
    weights = {"mix": w, "late": late}
    books = {k: lk.held(v, moves) for k, v in weights.items()}
    fall = sq.Fall(first=5, last=6, low=12, depth=0.08, in_time=np.arange(5, 9))
    rows = lk.per_alarm(out, [fall], books, weights, pd.Series({"SPY": 5.0}))
    assert [r["kind"] for r in rows] == ["in time", "false"]
    assert rows[0]["squeeze"] == str(days[5].date()) and rows[1]["squeeze"] is None
    assert rows[0]["mix_missed"] == pytest.approx(0.98**4 - 1)
    assert rows[0]["mix_after_cost"] == pytest.approx(1 - 0.98**4 - 2 * 5 / 1e4)
    assert rows[0]["mix_after_3x_cost"] == pytest.approx(1 - 0.98**4 - 6 * 5 / 1e4)
    assert rows[0]["late_after_3x_cost"] is None  # the book did not exist yet
    assert rows[1]["late_after_3x_cost"] == pytest.approx(1 - 1.01**2 - 6 * 5 / 1e4)


def test_what_a_timely_exit_kept():
    """Out at the close of row 5, back at the close of row 11. The book fell 2% a day for four days and rose 1% a day
    for two, so the exit kept the fall less the way back."""
    import liq_looks as lk

    days = pd.bdate_range("2012-01-02", periods=40)
    out = pd.Series(False, index=days)
    out.iloc[5:11] = out.iloc[25:27] = True
    book = pd.Series(0.0, index=days)
    book.iloc[4:6], book.iloc[6:10], book.iloc[10:12] = -0.01, -0.02, 0.01
    later = book.copy()
    later.iloc[:20] = np.nan
    fall = sq.Fall(first=3, last=6, low=9, depth=0.1, in_time=np.arange(3, 8))
    rows = lk.kept(out, [fall], {"mix": book, "later": later})
    assert (
        len(rows) == 1
    )  # the false alarm has no row, and the second book did not exist yet
    r = rows[0]
    assert (r["kind"], r["on"], r["back"]) == ("in time", str(days[5].date()), str(days[11].date()))  # fmt: skip
    assert r["before"] == pytest.approx(0.99**2 - 1)
    assert r["fell"] == pytest.approx(0.98**4 - 1)
    assert r["rose"] == pytest.approx(1.01**2 - 1)
    assert r["kept"] == pytest.approx(1 - 0.98**4 * 1.01**2)


def test_the_days_out_and_in_explain_the_slope():
    """The look's slope is the mean of the days in minus the mean of the days out."""
    import liq_looks as lk

    import knowledge.shared.eda.predictive as pr

    days = pd.bdate_range("2011-01-03", periods=500)
    rng = np.random.default_rng(1)
    book = pd.Series(rng.normal(0, 0.01, 500), index=days)
    out = pd.Series(rng.random(500) < 0.2, index=days)
    d = lk.day_by_day(out, book)
    look = pr.Look("IDEA-093", "P7-1", "f", "novel", 1, "q", "time_series")
    s = pr.statistic(look, lk.score(out).to_frame("mix"), book.to_frame("mix"))
    assert d["bp_a_day_in"] - d["bp_a_day_out"] == pytest.approx(1e4 * s["slope"])
    assert d["sessions_out"] + d["sessions_in"] == s["n"]


def test_the_recommendation_rule_of_the_plan():
    import liq_looks as lk

    def gate(word, caught, false, years):
        return {
            "word": word,
            "label": {"outside": {"caught": caught}, "false_a_year": false},
            "books": {"mix": {"break_even_years": years}},
        }

    chance = {"pair": 0.08, "five": 0.36}
    none = gate("refuted", 0, 0.2, 99.0)
    pair = gate("undecided", 1, 1.5, 14.0)
    r = lk.recommend({"pair": gate("refuted", 0, 1.5, 99.0), "five": none}, chance)
    assert (r["word"], r["why"]) == ("close", "every gate is refuted")
    r = lk.recommend({"pair": pair, "five": none}, chance)
    assert (r["best"], r["word"]) == ("pair", "conditioner")
    r = lk.recommend({"pair": gate("holds", 2, 1.5, 9.9), "five": none}, chance)
    assert r["word"] == "close"  # one squeeze in ten years would not pay for it
    r = lk.recommend({"pair": gate("holds", 2, 1.5, 20.0), "five": none}, chance)
    assert r["word"] == "conditioner"  # it holds, but the final run cannot tell
    five = gate("holds", 1, 0.2, 20.0)
    r = lk.recommend({"pair": pair, "five": five}, chance)
    assert (r["best"], r["word"]) == ("five", "spec")


def test_step_four_needs_the_leads_word():
    import subprocess

    r = subprocess.run(
        [sys.executable, str(FOLDER / "liq_looks.py")], capture_output=True, text=True
    )
    assert r.returncode != 0 and "lead's word" in r.stderr


def test_step_four_runs_on_made_up_data(monkeypatch, tmp_path):
    import json

    import liq_looks as lk

    import knowledge.shared.eda.predictive as pr

    checks, ctx = made_up_context(monkeypatch)
    w = sq.mix_weights(ctx.bars.ex[sq.UNIVERSE], sq.SLEEVES)
    same = SimpleNamespace(weights=w, excess=None)
    monkeypatch.setattr(li, "plain_core", lambda: same)
    monkeypatch.setattr(li, "trend_book", lambda: same)
    monkeypatch.setattr(checks, "build_context", lambda: ctx)
    monkeypatch.setitem(sys.modules, "checks", checks)
    seen = []

    def look(look, score, returns, plan_path):
        seen.append(look.look_id)
        assert score.loc["2008-09-02":"2008-12-31"].isna().all().all()
        assert score.loc["2020-02-20":"2020-05-29"].isna().all().all()
        return {**pr.statistic(look, score, returns), "p_value": 0.5, "ledger_id": 0}

    monkeypatch.setattr(pr, "run_look", look)
    (tmp_path / "data").mkdir()
    numbers = {"pass_2022_2025_pair": 0.08, "pass_2022_2025_five": 0.36}
    (tmp_path / "eda_results.json").write_text(
        json.dumps([{"check": "power_measured", "numbers": numbers}])
    )
    monkeypatch.setattr(lk, "HERE", tmp_path)
    lk.main("made-up data, no lead")
    saved = (tmp_path / "data" / "looks.json").read_text()
    assert "NaN" not in saved and "Infinity" not in saved  # the page reads it
    lk.main("show")  # the tables again, without a second look
    assert (tmp_path / "data" / "looks.json").read_text() == saved
    r = json.loads(saved)
    assert seen == ["P7-1", "P7-2"]
    assert r["recommendation"]["word"] in ("close", "conditioner", "spec")
    for g in ("pair", "five"):
        assert r["gates"][g]["word"] in ("holds", "refuted", "undecided")
        a = r["gates"][g]["label"]["alarms"]
        assert sum(a.values()) == len(sq.spells(ctx.gates[g].astype(bool)))
        assert r["gates"][g]["books"]["mix"] == r["gates"][g]["books"]["trend"]
        rows = r["gates"][g]["alarms"]
        assert {k: sum(x["kind"] == k for x in rows) for k in a} == a
    assert "word" not in r["gates"]["vix"]  # a reference, not a look


def test_the_saved_looks_agree_with_the_ledger_file_and_the_split():
    """The committed outputs of step 4: one set of numbers, nothing after 2021, and what a timely exit kept is minus
    what it missed."""
    import json

    looks = json.loads((FOLDER / "data" / "looks.json").read_text())
    rows = {r["look_id"]: r for r in json.loads((FOLDER / "p7_looks.json").read_text())}
    split = json.loads((FOLDER / "data" / "looks_split.json").read_text())
    assert looks["data_to"] == "2021-12-31" and set(rows) == {"P7-1", "P7-2"}
    for look_id, gate in {"P7-1": "pair", "P7-2": "five"}.items():
        g, r = looks["gates"][gate], rows[look_id]
        assert r["research_clock"] == "2021-12-31"
        for k in ("slope", "t", "p_value", "n", "ledger_id"):
            assert g["recorded"][k] == pytest.approx(r[k], abs=1e-7)
    for gate, g in looks["gates"].items():
        assert all(a["back"] <= "2021-12-31" for a in g["alarms"])
        kinds = [a["kind"] for a in g["alarms"]]
        assert g["label"]["alarms"] == {
            k: kinds.count(k) for k in ("in time", "late", "false")
        }
        inside = kinds.count("in time") + kinds.count("late")
        assert len(g["label"]["sessions_from_alarm_to_low"]) == inside
        mix = g["books"]["mix"]
        assert mix["break_even_years"] == pytest.approx(
            mix["payout"] / -mix["premium_a_year"], rel=1e-4
        )
        missed = {a["on"]: a["mix_missed"] for a in g["alarms"]}
        for s in split[gate]:
            if s["book"] == "mix":
                assert s["kept"] == pytest.approx(-missed[s["on"]], abs=1e-7)


# ------------------------------------------------------------------ the same exits, other things protected
def test_the_scopes_are_the_book_cut_in_five_and_the_four_funds_of_idea_089():
    import liq_scopes as sc

    five = [c for k in sq.SLEEVES for c in sc.SCOPES[k]]
    assert sorted(five) == sorted(sc.SCOPES["whole"]) and len(set(five)) == 17
    assert set(sc.SCOPES["credit_tips"]) == {"LQD", "HYG", "EMB", "TIP"}
    assert len(sc.SCOPES) == 7  # the number a later spec counts


def test_an_exit_is_the_sum_of_its_parts():
    """Two ETFs, out at the close of row 2, back at the close of row 4: rows 3 and 4 are missed. Each part is the ETF's
    own return on the value the book had the evening before, less its own two trades."""
    import liq_looks as lk
    import liq_scopes as sc

    days = pd.bdate_range("2019-01-01", periods=8)
    out = pd.Series([0, 0, 1, 1, 0, 0, 0, 0], index=days).astype(bool)
    w = pd.DataFrame({"SPY": 0.5, "LQD": 2.0}, index=days)
    moves = pd.DataFrame({"SPY": 0.04, "LQD": -0.01}, index=days)
    moves.loc[days[4]] = [-0.02, 0.03]
    cost = pd.Series({"SPY": 2.0, "LQD": 5.0})
    parts = sc.exit_parts(out, moves, w, cost)
    # first day +2% and -2%, the book stands still; second day -1% and +6%
    assert parts["SPY"].iloc[0] == pytest.approx(-(0.02 - 0.01) - 2 * 0.5 * 3 * 2 / 1e4)
    assert parts["LQD"].iloc[0] == pytest.approx(
        -(-0.02 + 0.06) - 2 * 2.0 * 3 * 5 / 1e4
    )
    whole = lk.payoffs(out, lk.held(w, moves), w, cost)
    assert parts.sum(axis=1).iloc[0] == pytest.approx(whole["payoff"].iloc[0])
    paid = sc.by_scope(parts)
    assert paid["credit_tips"].iloc[0] == paid["credit"].iloc[0] == parts["LQD"].iloc[0]


def test_the_path_around_an_exit():
    import liq_scopes as sc

    days = pd.bdate_range("2012-01-02", periods=40)
    out = pd.Series(False, index=days)
    out.iloc[5:11] = out.iloc[25:27] = True
    book = pd.Series(0.0, index=days)
    book.iloc[6:10], book.iloc[10:12], book.iloc[26:28] = -0.02, 0.01, 0.01
    value = pd.Series(1.0, index=days)
    value.iloc[5] = 0.9  # ten percent under its high at the first exit
    way = sc.way_of(out, [], book, value)
    a, b = way.iloc[0], way.iloc[1]
    assert a["behind"] == pytest.approx(-0.10) and a["to_low"] == 4
    assert a["fell"] == pytest.approx(0.98**4 - 1)
    assert a["rose"] == pytest.approx(1.01**2 - 1)
    assert (b["fell"], b["to_low"]) == (0, 0)  # it only rose
    assert b["rose"] == pytest.approx(1.01**2 - 1)


def test_the_comparison_runs_on_made_up_data_and_adds_up(monkeypatch):
    import liq_scopes as sc

    checks, ctx = made_up_context(monkeypatch)
    w = sq.mix_weights(ctx.bars.ex[sq.UNIVERSE], sq.SLEEVES)
    same = SimpleNamespace(weights=w, excess=None)
    monkeypatch.setattr(li, "plain_core", lambda: same)
    monkeypatch.setattr(li, "trend_book", lambda: same)
    monkeypatch.setitem(sys.modules, "checks", checks)
    days, jump = ctx.bars.days, 2000
    rates = pd.DataFrame(
        {"DEXJPUS": 100.0, "DEXUSEU": np.where(np.arange(len(days)) < jump, 1.0, 1.1)},
        index=days,
    )
    monkeypatch.setattr(li, "described", lambda series, end: rates[series])
    ten = sc.before_alarms(ctx)
    assert ten["yen"].iloc[sq.H + 1 :].abs().max() == 0
    assert ten["euro"].iloc[jump] == 0  # the rate of a day is known on the next one
    assert ten["euro"].iloc[jump + 1] == pytest.approx(np.log(1.1))
    grown = np.log1p(ctx.bars.panel["ret"]["GLD"].iloc[jump - sq.H + 1 : jump + 1])
    assert ten["gold"].iloc[jump] == pytest.approx(grown.sum())
    res = sc.measure(ctx)
    assert set(res["rules"]) == {"pair", "five", "vix"}
    risk = res["share_of_ordinary_risk"]
    assert risk["whole"] == pytest.approx(1)
    assert sum(risk[s] for s in sq.SLEEVES) == pytest.approx(1)
    for rule in res["rules"].values():
        assert rule["mix"] == rule["core"] == rule["trend"]
        for k in (
            "average_exit_outside",
            "a_year_outside",
            "run_2008",
            "run_2020",
            "all_exits",
        ):
            parts = sum(rule["mix"][s][k] for s in sq.SLEEVES)
            assert parts == pytest.approx(rule["mix"]["whole"][k])
        for x in rule["exits"]:
            p = x["paid"]
            assert p["credit"] + p["inflation"] == pytest.approx(p["credit_tips"])
            # fall, way back and cost are the whole payoff
            missed = (1 + x["fell"]) * (1 + x["rose"]) - 1
            assert -missed - x["cost"] == pytest.approx(p["whole"])
    every = pd.DataFrame(res["funds"]["everyday"]).T
    assert every["share_of_risk"].sum() == pytest.approx(1)
    for k, v in sq.SLEEVES.items():
        assert every.loc[v, "share_of_risk"].sum() == pytest.approx(risk[k])
    falls = checks.falls(ctx)
    assert len(res["funds"]["squeezes"]) == len(falls)
    for f, rows in zip(falls, res["funds"]["squeezes"].values()):
        assert sum(r["lost"] for r in rows.values()) == pytest.approx(-f.depth)


def test_the_saved_comparison_matches_the_recorded_looks():
    """The committed file: the recorded exits, seven scopes that add up, nothing after 2021 and no statistic."""
    import json

    text = (FOLDER / "data" / "scopes.json").read_text()
    res = json.loads(text)
    looks = json.loads((FOLDER / "data" / "looks.json").read_text())["gates"]
    assert res["data_to"] == "2021-12-31" and "p_value" not in text
    for rule, e in res["rules"].items():
        whole, recorded = e["mix"]["whole"], looks[rule]["books"]["mix"]
        assert whole["average_exit_outside"] == pytest.approx(
            recorded["mean_payoff_outside"], abs=1e-7
        )
        assert whole["a_year_outside"] == pytest.approx(
            recorded["premium_a_year"], abs=1e-7
        )
        assert len(e["exits"]) == len(looks[rule]["alarms"])
        assert all(x["back"] <= "2021-12-31" for x in e["exits"])
        for book in ("mix", "mix_after_plain_cost", "core", "trend"):
            parts = sum(e[book][s]["all_exits"] for s in sq.SLEEVES)
            assert parts == pytest.approx(e[book]["whole"]["all_exits"], abs=1e-6)


# ------------------------------------------------------------------ the page
def test_days_in_cash_run_from_the_alarm_to_the_buy_back():
    import liq_page as page

    win = pd.bdate_range("2020-03-02", periods=10)
    out = pd.Series(False, index=win)
    out.iloc[2:5] = out.iloc[8:] = True  # Wednesday 4 to Monday 9; Thursday 12, open
    days = pd.date_range("2020-03-01", "2020-03-14")
    got = pd.Series(page.days_out(out, days), index=days)
    assert [d.day for d in days[got == 1]] == [5, 6, 7, 8, 9, 13]


def test_the_viewer_prints_every_recorded_exit_as_the_tables_do():
    """Every exit of every rule has its news and its numbers, and the review's text counts the same exits."""
    import json

    import liq_page as page

    scopes, looks, panels = (
        json.loads((FOLDER / "data" / f"{n}.json").read_text())
        for n in ("scopes", "looks", "panels")
    )
    got = page.cases(scopes, looks, panels["P4_squeezes"])
    assert {k: len(v) for k, v in got.items()} == {
        "pair": 28,
        "five": 4,
        "vix": 31,
        "squeeze": 4,
    }
    for rule in page.GATES:
        table = page.cases_table(scopes, looks, rule)
        for shown, x in zip(got[rule], scopes["rules"][rule]["exits"]):
            assert shown["on"] == x["on"] and shown["news"] in table
            assert page.pc(shown["paid"]["whole"] / 100) == page.pc(x["paid"]["whole"])
    text = page.review(scopes)
    assert text["cells"] == text["cells_lose"] == "21"
    assert (text["pair_whole_exit"], text["pair_four_exit"]) == ("−1.49%", "−0.70%")
    assert (text["four_paid_2008"], text["four_paid_2020"]) == ("101%", "68%")
    # selling Treasuries in March 2020 paid −2.76% at the cost and −2.85% at three times it: they earned 2.7%
    assert [text[f"bonds_{k}"] for k in ("outside", "2008", "2020")] == [
        "0.2%",
        "1.8%",
        "2.7%",
    ]


def test_the_record_prints_the_saved_comparison_and_every_exit_of_the_pair():
    """eda.md carries the two tables as liq_scopes.py writes them from the saved file."""
    import json

    import liq_scopes as sc

    res = json.loads((FOLDER / "data" / "scopes.json").read_text())
    record = (FOLDER / "eda.md").read_text()
    assert sc.markdown(res) in record and sc.markdown_exits(res) in record
    assert sc.said(-0.00001) == "0.00" and sc.said(-0.0149) == "−1.49"


def test_the_page_is_in_chinese():
    """The owner reads it: no English sentence outside code, in the text or in what the script writes."""
    import re

    page = (FOLDER / "report" / "2026-12-14_IDEA-093_抢美元信号转现金_数据探索.html").read_text()
    assert '<html lang="zh-CN">' in page
    script = page[page.rindex("const FIGS=") :]
    body = page[page.index("<main") : page.index("</main>")]
    # the shared chart brings its own style and script (G139): not text on the page
    body = re.sub(
        r"<(code|select|style|script)\b.*?</\1>|<[^>]+>", " ", body, flags=re.S
    )
    three_words = r"(?:\b[A-Za-z]{2,}\b[ ,]+){2,}[A-Za-z]{2,}"
    assert re.findall(three_words, body) == []
    for name in ("FIGS", "CHOICES", "CASES"):
        data = re.search(rf"^const {name}=(.*);$", script, flags=re.M)[1]
        strings = re.findall(r'"([^"]*)"', data)
        assert strings and not [s for s in strings if re.search(three_words, s)]


def test_quiet_funds_share_of_the_loss_and_of_the_holdings():
    """Credit took 6 of the 8 points the mix lost; TIPS and credit were 40% of the book and 5 of its 6 points."""
    import liq_page as page

    def year(first, credit, fall):
        return {"first": first, "fall_pct": fall, "by_sleeve_pct": {"credit": credit}}

    book = {
        "first": "2020-02-26",
        "book_pct": -6.0,
        "lost_pct": {"equity": -1.0, "inflation": -2.0, "credit": -3.0},
        "held_pct": {"equity": 60.0, "inflation": 15.0, "credit": 25.0},
    }
    got = page.quiet_funds(
        {
            "P4_squeezes": [
                year("2008-09-02", -6.0, 8.0),
                year("2020-02-26", -5.0, 10.0),
            ],
            "post_hoc": {
                "trend_book_by_sleeve": [book],
                "trend_gates_march_2020": {
                    "TIP": {"gate_at_decision": 0.9, "fallen_by_then_pct": -7.0},
                    "LQD": {"gate_at_decision": 0.8, "fallen_by_then_pct": -8.0},
                },
            },
        }
    )
    assert got == {
        "credit_2008": "75%",
        "credit_2020": "50%",
        "quiet_held": "40%",
        "quiet_lost": "83%",
        "tip_gate": "0.90",
        "lqd_gate": "0.80",
        "tip_late": "7%",
        "lqd_late": "8%",
    }


def test_when_a_fund_gate_falls_under_one_half():
    """Full size at the decision, under one half on the third close; the fall is counted from the highest close."""
    import liq_panels as panels

    days = pd.bdate_range("2020-02-28", periods=5)
    gate = pd.DataFrame({"TIP": [0.9, 0.9, 0.4, 0.1, 0.0], "SHY": 0.9}, index=days)
    price = pd.DataFrame(
        {"TIP": [98.0, 100.0, 95.0, 90.0, 80.0], "SHY": 100.0}, index=days
    )
    got = panels.when_gates_shut(gate, price, "2020-02-28", str(days[-1].date()))
    assert got["TIP"] == {
        "gate_at_decision": 0.9,
        "under_half_on": str(days[2].date()),
        "fallen_by_then_pct": -5.0,
        "fallen_at_the_low_pct": -20.0,
    }
    assert got["SHY"]["under_half_on"] is None


def test_every_chart_and_table_of_the_page_has_a_number_the_text_can_point_to():
    """Numbers run 1, 2, 3 in page order, the contents box lists them all, and a window's number opens that window."""
    import re

    import liq_page as page

    got, numbers = page.numbered(
        "{{TOC}}<p>见 [[b]]</p>[[表 a|来历]]<table></table><h2>第一节</h2>[[图 b|一张图]]"
        '<div class="plot"></div>[[表 c|二]]<table><td>[[#b]]-01</td></table><table></table>'
    )
    assert numbers == {"a": 1, "b": 1, "c": 2}
    assert '<h2 id="s1">1. 第一节</h2>' in got and "<td>1-01</td>" in got
    assert '见 <a href="#n-b">图 1</a>' in got
    assert re.findall(r"[图表] \d", got[: got.index("</nav>")]) == [
        "表 1",
        "图 1",
        "表 2",
    ]

    built = (FOLDER / "report" / "2026-12-14_IDEA-093_抢美元信号转现金_数据探索.html").read_text()
    body = built[built.index("<main") : built.index("</main>")]
    labels = re.findall(r'<p class="num" id="n-\w+"><b>([图表]) (\d+)</b>', body)
    for kind in "图表":
        of_kind = [int(n) for k, n in labels if k == kind]
        assert of_kind == list(range(1, len(of_kind) + 1)) and len(of_kind) >= 12
    contents = body[body.index("<nav") : body.index("</nav>")]
    assert re.findall(r">([图表]) (\d+)</a>", contents) == labels
    targets = set(re.findall(r'id="([^"]+)"', body))
    assert set(re.findall(r'href="#([^"]+)"', body)) <= targets
    assert len(set(re.findall(r">(\d+-\d+)</a>", body))) == 28 + 4 + 31


# ------------------------------------------------------------------------- the page of the 28 exits
def test_the_low_may_lie_after_the_buy_back():
    import liq_exits as ex

    days = pd.bdate_range("2010-01-04", periods=60)
    value = pd.Series(1.0, index=days)
    value.iloc[10:20] = 0.95
    value.iloc[25] = 0.90  # below, and after the buy-back on row 20
    got = ex.around(value, on=8, back=20)
    assert got["low"] == str(days[25].date())
    assert (got["low_after_alarm"], got["back_after_low"]) == (17, -5)
    assert got["fell_to_low"] == pytest.approx(-0.10)
    assert got["after_10"] == pytest.approx(0.0)
    # further than 21 sessions after the buy-back is not looked at
    value.iloc[45] = 0.5
    assert ex.around(value, on=8, back=20)["low"] == str(days[25].date())
    # an exit at the lowest close, and one whose buy-back is too close to the end of the data
    assert ex.around(value, on=45, back=50)["low_after_alarm"] == 0
    assert ex.around(value, on=45, back=50)["after_10"] is None


def test_a_line_starts_from_zero_at_the_alarm():
    import liq_exits as ex

    r = pd.Series([np.nan, np.nan, 0.10, -0.50, 0.10])
    got = ex.growth(r, at=2)
    assert got.isna().tolist() == [True, True, False, False, False]
    assert got.iloc[2:].tolist() == pytest.approx([0.0, -50.0, -45.0])


def test_the_page_of_exits_repeats_the_recorded_ones():
    """Same 28 exits, same payoffs as in the review; every chart has its number, its date and its kind."""
    got = json.loads((FOLDER / "data" / "exits.json").read_text())
    recorded = json.loads((FOLDER / "data" / "scopes.json").read_text())
    recorded = recorded["rules"]["pair"]["exits"]
    assert [(x["on"], x["back"], x["paid"]) for x in got["exits"]] == [
        (x["on"], x["back"], x["paid"]["whole"]) for x in recorded
    ]
    assert got["data_to"] == "2021-12-31"
    page = (FOLDER / "report" / "2026-12-14_IDEA-093_抢美元信号转现金_事件研究.html").read_text()
    kinds = {"in time": "准时", "late": "迟到", "false": "误报"}
    for x in got["exits"]:
        assert f"<h3>图 5-{x['no']}　{x['on']}　{kinds[x['kind']]}" in page


def test_the_sandbox_log_keeps_every_run_once(tmp_path):
    import sandbox_log

    file = tmp_path / "log.jsonl"
    sandbox_log.write("a", "b", {"x": 1}, file)
    sandbox_log.write("a", "b", {"x": 1}, file)
    sandbox_log.write("a", "b", {"x": 2}, file)
    assert [x["run"] for x in sandbox_log.rows(file)] == [1, 2]
    for x in sandbox_log.rows():
        assert x["data_to"] == "2021-12-31"


# ------------------------------------------------------------------------- the sandbox
def world(n=60, **kw):
    base = {
        "go": np.zeros(n, bool), "both": np.zeros(n), "curve": np.full(n, 0.9),
        "credit": np.zeros(n), "value": np.ones(n),
    }  # fmt: skip
    return SimpleNamespace(**{**base, **kw})


def rows_out(out):
    return np.flatnonzero(out).tolist()


def test_each_way_back():
    import liq_sandbox as sb

    n = 60
    go = np.zeros(n, bool)
    go[10] = True
    both = np.zeros(n)
    both[10:17] = 0.9
    curve = np.full(n, 0.9)
    curve[8:15] = 1.2
    value = np.ones(n)
    value[11:14] = [0.98, 0.96, 0.97]
    value[14:30] = 0.97
    value[30:] = 1.01
    s = world(n, go=go, both=both, curve=curve, value=value)
    assert rows_out(sb.gate(s)) == list(range(10, 17))
    assert rows_out(sb.gate(s, "5 sessions")) == list(range(10, 15))
    # the curve is under 1 from row 15 on, the fifth such close is row 19
    assert rows_out(sb.gate(s, "curve")) == list(range(10, 19))
    # the lowest close is row 12
    assert rows_out(sb.gate(s, "no new low")) == list(range(10, 17))
    assert rows_out(sb.gate(s, "above the alarm")) == list(range(10, 30))
    s.value[30:] = 0.97  # never back above: after 40 sessions at the latest
    assert rows_out(sb.gate(s, "above the alarm")) == list(range(10, 50))


def test_an_alarm_that_waits_to_be_confirmed():
    import liq_sandbox as sb

    n = 60
    go = np.zeros(n, bool)
    go[25] = True
    both = np.zeros(n)
    both[25:33] = 0.9
    value = np.linspace(1.0, 1.3, n)
    value[28] = 0.9  # a new 21-session low three sessions after the alarm
    s = world(n, go=go, both=both, value=value)
    assert rows_out(sb.gate(s, act="new low")) == list(range(28, 33))
    s.value[28] = 1.2
    assert rows_out(sb.gate(s, act="new low")) == []
    s.credit[27] = 0.85
    assert rows_out(sb.gate(s, act="credit reading")) == list(range(27, 33))
    s.curve[34] = 1.2  # deep enough only after the recorded alarm was over
    assert rows_out(sb.gate(s, act="1.10")) == []
    s.curve[31] = 1.1
    assert rows_out(sb.gate(s, act="1.10")) == [31, 32]


def made_up_market(n=400, seed=3):
    import liq_sandbox as sb

    ex = made_up(n, seed) / 2
    w = pd.DataFrame(0.1, index=ex.index, columns=ex.columns)
    cost = pd.Series(4.0, index=ex.columns)
    return sb, ex, w, cost, sb.market(ex, w, ex, cost)


def test_the_sandbox_pays_what_the_looks_paid_and_the_day_curve_passes_through_it():
    import liq_looks as lk

    sb, ex, w, cost, m = made_up_market()
    out = np.zeros(len(ex), bool)
    out[100:112] = out[200:207] = True
    got = sb.pays(out, m, sq.UNIVERSE)
    old = lk.payoffs(pd.Series(out, index=ex.index), lk.held(w, ex), w, cost)
    assert got["paid"].tolist() == pytest.approx(old["payoff"].tolist())
    part = sb.pays(out, m, ["LQD", "HYG"])
    table = sb.after_days(m, [100, 200], ["LQD", "HYG"])
    assert [table[0, 11], table[1, 6]] == pytest.approx(part["paid"].tolist())


def test_a_purchase_has_the_volatility_of_what_is_sold():
    sb, ex, w, cost, m = made_up_market()
    out = np.zeros(len(ex), bool)
    out[100:112] = True
    cash = sb.pays(out, m, ["LQD", "HYG"])["paid"].iloc[0]
    into = sb.pays(out, m, ["LQD", "HYG"], "IEF")["paid"].iloc[0]
    past = ex.iloc[38:101]
    a = (past[["LQD", "HYG"]] @ [0.1, 0.1]).std() / past["IEF"].std()
    g = (1 + ex["IEF"].iloc[101:113]).prod()
    assert into - cash == pytest.approx(a * (g - 1) - a * (1 + g) * 12e-4)


def test_the_number_leaves_out_the_best_episode():
    import liq_sandbox as sb

    p = pd.DataFrame({"row": [10, 30, 100, 200], "paid": [5.0, -1.0, 1.0, -2.0]})
    p["on"] = pd.bdate_range("2010-01-04", periods=4)
    # rows 10 and 30 are one episode, which paid most
    assert sb.without_the_best(p) == (0.5, 2, "2010-01-04")
    # ten exits must be left, and a small lead goes to the recorded way
    many = pd.DataFrame(
        {"row": np.arange(12) * 50, "on": pd.bdate_range("2010-01-04", periods=12)}
    )
    a = many.assign(paid=[9.0] + [1.0, -2.0] * 5 + [1.0])
    b = many.assign(paid=[9.0] + [1.0, -1.0] * 5 + [1.0])
    near = many.assign(paid=[9.0] + [1.02, -2.0] * 5 + [1.0])
    assert sb.choose({"recorded": a, "b": b, "few": p}, "recorded") == "b"
    assert sb.choose({"recorded": a, "near": near}, "recorded") == "recorded"


def test_the_luck_of_a_pick_is_priced_with_all_its_tries():
    """In made-up noise the pick must look ordinary, and the same seed must give the same share."""
    sb, ex, w, cost, m = made_up_market(700, 5)
    rng = np.random.default_rng(1)
    s = world(
        700, go=rng.random(700) < 0.03, both=rng.random(700), credit=rng.random(700),
        curve=0.8 + 0.4 * rng.random(700), value=np.cumprod(1 + np.nan_to_num(m.book)),
    )  # fmt: skip
    f = sb.without_the_best(sb.three_steps(s, m)["paid"])[0]
    got = sb.luck(s, m, f, worlds=20)
    assert 0.0 <= got["as_high"] <= 1.0 and got == sb.luck(s, m, f, worlds=20)
    assert sb.luck(s, m, 1e9, worlds=5)["as_high"] == 0.0


# ------------------------------------------------------------------------- the day of the alarm
def test_the_kind_of_a_dollar_rise():
    import liq_alarm_days as ad

    assert ad.kind(0.05, 0.01, 0.01) == "rates"
    assert ad.kind(-0.05, -0.01, 0.01) == "haven"
    assert ad.kind(0.0, 0.01, -0.01) == "haven"
    assert ad.kind(-0.05, -0.01, -0.01) == "dollars only"


def test_what_tells_the_timely_alarms_apart():
    import liq_alarm_days as ad

    timely = pd.Series([True] * 3 + [False] * 24)
    high = pd.Series([9.0, 8.0, 7.0] + [float(x) for x in np.linspace(0, 1, 24)])
    got = ad.apart(high, timely)
    assert (got["from_the_top"], got["tells"]) == (3, True)
    high[2] = 0.5  # one of the three in the middle
    assert not ad.apart(high, timely)["tells"]
    assert not ad.apart(pd.Series(1.0, index=range(27)), timely)["tells"]


def test_sessions_to_the_nearest_date():
    import liq_alarm_days as ad

    days = pd.bdate_range("2010-01-04", periods=20)
    got = ad.to_nearest(days, days[[5, 15]])
    assert got[[0, 5, 9, 10, 11, 15, 19]].tolist() == [5, 0, 4, 5, 4, 0, 4]


def test_the_parts_of_a_round_trip_add_up():
    import liq_alarm_days as ad

    days = pd.bdate_range("2010-01-04", periods=40)
    r = pd.Series(np.linspace(-0.01, 0.012, 40), index=days)
    gross = -float((1 + r.iloc[6:21]).prod() - 1)
    trip = {"on": days[5], "off": days[20], "gross": gross, "gross_b": gross + 0.001, "cost_3x": 0.0012}  # fmt: skip
    p = ad.parts_089(r, [trip], days).iloc[0]
    whole = p[["ten_sessions", "time_of_the_buy_back", "next_open", "cost"]].sum()
    assert whole == pytest.approx(p["paid"]) == pytest.approx(gross - 0.0002)
