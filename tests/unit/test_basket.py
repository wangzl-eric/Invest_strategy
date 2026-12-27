"""The strategy basket's calculation (G278, G293). Every series here is made up: random or typed by hand, no market data."""

import math
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm
from sklearn.covariance import ledoit_wolf as sklearn_shrunk

from alpha_research.portfolio import basket as bk
from alpha_research.portfolio.allocator import erc_weights

DAYS = pd.bdate_range("2010-01-01", "2019-12-31")
MONTHS = DAYS.to_period("M").unique()  # 120 of them: 36 to size by, 84 shown


def made_up(seed: int, sharpe: float, vol: float, days=DAYS) -> pd.Series:
    """Random daily returns whose Sharpe ratio and volatility are exactly the ones asked for."""
    x = np.random.default_rng(seed).normal(size=len(days))
    x = (x - x.mean()) / x.std(ddof=1)
    return pd.Series((x + sharpe / np.sqrt(252)) * vol / np.sqrt(252), index=days)


@pytest.fixture
def four():
    market = made_up(1, 0.4, 0.18)
    return {
        "market": market,
        "a": made_up(2, 0.6, 0.03) + 0.05 * market,
        "b": made_up(3, 0.3, 0.15) - 0.2 * market,
        "c": made_up(4, 0.2, 0.25) + 0.9 * market,
    }


@pytest.fixture
def three(four):
    return bk.align({k: v for k, v in four.items() if k != "market"})


def sharpe(x: pd.Series) -> float:
    return float(x.mean() / x.std() * np.sqrt(252))


def shown(x: pd.Series) -> pd.Series:
    """The months a basket of these days can show: after the first 36."""
    return x[x.index.to_period("M") >= MONTHS[36]]


# ---------------------------------------------------------------- the common years
def test_different_starts_are_cut_to_the_years_all_share():
    a = pd.Series(0.001, index=pd.bdate_range("2010-01-01", "2015-12-31"))
    b = pd.Series(0.002, index=pd.bdate_range("2012-03-01", "2018-06-29"))
    f = bk.align({"a": a, "b": b})
    assert (f.index[0], f.index[-1]) == (
        pd.Timestamp("2012-03-01"),
        pd.Timestamp("2015-12-31"),
    )
    assert (f["a"] == 0.001).all() and (f["b"] == 0.002).all()


def test_a_day_only_one_calendar_has_is_a_zero_for_the_other():
    a = pd.Series(0.001, index=DAYS)
    f = bk.align({"a": a, "b": a.drop(DAYS[100])})
    assert len(f) == len(DAYS)
    assert f["b"].iloc[100] == 0.0 and f["a"].iloc[100] == 0.001


def test_nothing_after_the_cutoff_is_used():
    from alpha_research.factory.config import load_factory_config

    assert pd.Timestamp(load_factory_config().exploratory_cutoff()) == bk.END
    late = pd.Series(0.001, index=pd.bdate_range("2023-01-02", "2026-06-30"))
    f = bk.align({"a": late, "b": late})
    assert f.index[-1] == pd.Timestamp("2025-09-30")
    only_after = pd.Series(0.001, index=pd.bdate_range("2025-10-01", "2026-06-30"))
    with pytest.raises(bk.BasketError, match="没有每日收益"):
        bk.align({"a": late, "b": only_after})


def test_a_long_hole_and_too_few_common_years_are_refused():
    a = pd.Series(0.001, index=DAYS)
    with pytest.raises(bk.BasketError, match="天没有收益"):
        bk.align({"a": a, "b": a.drop(DAYS[100:115])})
    for part in (a[DAYS[1005] :], a[: DAYS[1005]]):  # nor one across either end
        with pytest.raises(bk.BasketError, match="b：中间有 2[0-9] 天没有收益"):
            bk.align({"a": part, "b": a.drop(DAYS[990:1020])})
    early, late = a[:"2012-06-30"], a["2012-01-01":]
    with pytest.raises(bk.BasketError, match="共同的年份"):
        bk.align({"a": early, "b": late})
    with pytest.raises(bk.BasketError, match="共同的年份"):
        bk.align({"a": a[:"2011-12-30"], "b": a["2015-01-01":]})
    with pytest.raises(bk.BasketError, match="一条策略也没有"):
        bk.align({})


# ---------------------------------------------------------------- the rule, month by month
def by_hand(f: pd.DataFrame, month: pd.Period, method: str) -> np.ndarray:
    """What is held in ``month``, told only what was known when it began. Written apart from the module."""
    per = f.index.to_period("M")
    months = per.unique()
    k = months.get_loc(month)
    size = f[(per >= months[k - 36]) & (per < month)].std().to_numpy() * np.sqrt(252)
    past = (1 + f[per < month]).groupby(per[per < month]).prod() - 1
    cov = sklearn_shrunk((past / past.std()).to_numpy())[0]
    spread = np.sqrt(np.diag(cov))
    corr = cov / np.outer(spread, spread)
    n = f.shape[1]
    w = np.full(n, 1 / n) if method == "equal_vol" else erc_weights(corr)
    return w * 0.10 / size / np.sqrt(w @ corr @ w)


@pytest.mark.parametrize("method", list(bk.WEIGHTINGS))
def test_each_months_sizes_are_those_worked_by_hand(three, method):
    out = bk.basket(three, method)
    assert list(out.path.index) == list(MONTHS[36:])
    for month in (MONTHS[36], MONTHS[77], MONTHS[-1]):
        assert np.allclose(out.path.loc[month], by_hand(three, month, method))
    held = out.path.reindex(three.index.to_period("M")).set_axis(three.index)
    raw = (three * held).sum(axis=1)[out.daily.index]
    assert np.allclose(out.daily, raw * 0.10 / out.vol_before)  # one clock
    assert out.vol_before == pytest.approx(raw.std() * np.sqrt(252))
    assert out.daily.std() * np.sqrt(252) == pytest.approx(0.10)
    assert out.times.equals(out.path.iloc[-1]) and out.most.equals(out.path.max())


def test_the_correlations_are_read_from_every_month_before_not_only_the_months_that_size():
    """Two that moved as one for five years and apart for the next five: the last months still know the first ones."""
    early = made_up(21, 0.2, 0.16) * (DAYS < "2015-01-01")
    f = bk.align(
        {"x": made_up(22, 0.3, 0.05) + early, "y": made_up(23, 0.3, 0.05) + early}
    )
    month = MONTHS[-1]
    assert np.allclose(bk.basket(f).path.loc[month], by_hand(f, month, bk.DEFAULT))
    per = f.index.to_period("M")
    before = (1 + f[per < month]).groupby(per[per < month]).prod() - 1
    # the two windows would say different things: all the months before, high; the last three years alone, about none
    assert (
        before.corr().iloc[0, 1] > 0.6
        and abs(before.iloc[-36:].corr().iloc[0, 1]) < 0.4
    )


@pytest.mark.parametrize("method", list(bk.WEIGHTINGS))
@pytest.mark.parametrize("cut", ["2014-02-01", "2016-07-01", "2019-12-01"])
def test_what_happens_later_moves_no_earlier_weight(three, method, cut):
    later = three.copy()
    rng = np.random.default_rng(12)
    later.loc[cut:] = rng.normal(0.001, 0.03, size=later.loc[cut:].shape)
    a, b = bk.basket(three, method), bk.basket(later, method)
    month = pd.Period(cut, "M")
    pd.testing.assert_frame_equal(a.path.loc[:month], b.path.loc[:month])
    if month < MONTHS[-1]:
        assert not np.allclose(a.path.iloc[-1], b.path.iloc[-1])
    before = a.daily[: pd.Timestamp(cut) - pd.Timedelta(days=1)]
    assert np.allclose(
        before * a.vol_before,
        b.daily.loc[before.index] * b.vol_before,  # the same raw returns until then
    )


def test_with_two_strategies_both_ways_are_the_same(four):
    f = bk.align({"a": four["a"], "c": four["c"]})
    halves, by_risk = bk.basket(f, "equal_vol"), bk.basket(f, "equal_risk")
    assert np.allclose(halves.path, by_risk.path)
    assert np.allclose(halves.daily, by_risk.daily)
    assert halves.weights.tolist() == [0.5, 0.5]
    assert np.allclose(halves.risk, 0.5)


def test_from_three_on_those_that_move_together_share_one_place():
    """Two books that are nearly one and a third of its own: equal halves give the pair two thirds of the risk, the other
    way gives it about half."""
    core, own = made_up(21, 0.5, 0.10), made_up(22, 0.5, 0.10)
    f = pd.DataFrame(
        {"a": core, "again": core + 0.2 * made_up(23, 0.0, 0.10), "alone": own}
    )
    even, shared = bk.basket(f, "equal_vol"), bk.basket(f, "equal_risk")
    assert np.allclose(shared.risk, 1 / 3, atol=1e-6)
    assert even.risk[["a", "again"]].sum() > 0.75
    assert shared.weights["alone"] > 0.40 > even.weights["alone"]


@pytest.mark.parametrize("method", list(bk.WEIGHTINGS))
def test_the_volatility_it_really_had_is_near_the_one_aimed_at(three, method):
    out = bk.basket(three, method)
    assert 0.08 <= out.vol_before <= 0.12
    assert (out.weights >= 0).all() and out.weights.sum() == pytest.approx(1.0)
    assert out.risk.sum() == pytest.approx(1.0)
    assert (out.path >= 0).all().all() and not out.idle.any()


def test_a_strategy_that_only_held_cash_is_held_at_nothing_until_it_moves(four):
    """``b`` holds cash for its first 40 months: in the five months whose 36 before were all cash it is left out."""
    f = bk.align({"a": four["a"], "b": four["b"]})
    f.loc[f.index.to_period("M") < MONTHS[40], "b"] = 0.0
    out = bk.basket(f)
    assert out.idle.tolist() == [0, 5]
    assert (out.path["b"].iloc[:5] == 0).all() and (out.path["b"].iloc[5:] > 0).all()
    assert (out.path["a"] > 0).all()
    # alone in such a month the other one is the whole basket, at 10% by itself
    month = MONTHS[38]
    size = f["a"][f.index.to_period("M").isin(MONTHS[2:38])].std() * np.sqrt(252)
    assert out.path.at[month, "a"] == pytest.approx(0.10 / size)


def test_cash_in_every_window_and_too_few_months_are_refused():
    x = pd.Series(0.0, index=DAYS)
    x.iloc[-1] = 0.01  # it moves only on the very last day
    with pytest.raises(bk.BasketError, match="只有现金"):
        bk.basket(x.to_frame("a"))
    short = made_up(5, 0.5, 0.1)
    with pytest.raises(bk.BasketError, match="至少要有 48 个月"):
        bk.basket(short[: MONTHS[46].end_time].to_frame("a"))
    assert len(bk.basket(short[: MONTHS[47].end_time].to_frame("a")).path) == 12


def test_the_menu_starts_with_the_default_and_an_old_name_leads_to_it():
    assert list(bk.WEIGHTINGS) == ["equal_vol", "equal_risk"]
    assert [w.zh for w in bk.WEIGHTINGS.values()] == ["风险平分", "算上相关性"]
    assert bk.DEFAULT == "equal_vol"
    assert bk.RENAMED == {
        "most_diversified": "equal_vol",
        "equal_money": "equal_vol",
        "least_vol": "equal_vol",
    }
    assert set(bk.RENAMED) == set(bk.OLD) and not set(bk.OLD) & set(bk.WEIGHTINGS)


@pytest.mark.parametrize("clocks", [None, {"a": "open", "b": "close"}])
def test_a_book_and_its_mirror_leave_nothing_to_bring_to_ten_percent(clocks):
    x = made_up(5, 0.6, 0.10)
    with pytest.raises(bk.BasketError, match="互相抵消"):
        bk.basket(pd.DataFrame({"a": x, "b": -x}), "equal_vol", clocks)


def test_one_strategy_is_sized_by_its_own_past_and_a_flat_one_is_refused():
    a = made_up(5, 0.6, 0.03)
    for method in bk.WEIGHTINGS:
        out = bk.basket(a.to_frame("a"), method)
        assert out.weights["a"] == pytest.approx(1.0)
        size = [
            a[a.index.to_period("M").isin(MONTHS[k - 36 : k])].std() * np.sqrt(252)
            for k in range(36, 120)
        ]
        assert np.allclose(out.path["a"], 0.10 / np.array(size))
    with pytest.raises(bk.BasketError, match="没有动过"):
        bk.basket(bk.align({"a": a, "b": 0.0 * a}))
    with pytest.raises(bk.BasketError, match="没有这种加权办法"):
        bk.basket(a.to_frame("a"), "best_past_return")


def test_hindsight_is_one_size_for_all_years_read_from_those_years(four):
    f = bk.align({"a": four["a"], "c": four["c"]})
    f = f[f.index.to_period("M") >= MONTHS[36]]
    out = bk.hindsight(f)
    r = f["a"].corr(f["c"])
    assert out.weights.tolist() == [0.5, 0.5]
    assert out.path.nunique().tolist() == [1, 1] and len(out.path) == 84
    assert out.times["a"] / out.times["c"] == pytest.approx(f["c"].std() / f["a"].std())
    # at one volatility the two halves make (S1 + S2) / sqrt(2 (1 + r))
    by_hand_ = (sharpe(f["a"]) + sharpe(f["c"])) / np.sqrt(2 * (1 + r))
    assert sharpe(out.daily) == pytest.approx(by_hand_)
    assert out.daily.std() * np.sqrt(252) == pytest.approx(0.10)


def test_shrunk_is_the_same_estimator_as_scikit_learns():
    rng = np.random.default_rng(0)
    for n, p in ((2, 2), (3, 6), (12, 3), (36, 12), (200, 4)):
        x = rng.normal(size=(n, p)) @ rng.normal(size=(p, p))
        assert np.allclose(bk._shrunk(x), sklearn_shrunk(x)[0], rtol=1e-10)


# ---------------------------------------------------------------- the numbers
def test_numbers_are_the_shared_charts_and_beta_is_monthly(four):
    market = four["market"]
    f = pd.DataFrame({"twice": 2 * market, "a": four["a"]})
    out = bk.numbers(f, market)
    assert out.at["a", "sharpe"] == pytest.approx(sharpe(four["a"]))
    grown = (1 + four["a"]).cumprod()
    fall = (grown / np.maximum(grown.cummax(), 1.0) - 1).min()
    assert out.at["a", "max_dd"] == pytest.approx(fall)
    assert out.at["a", "calmar"] == pytest.approx(out.at["a", "cagr"] / -fall)
    m, t = bk.monthly(f)["twice"], bk.monthly(market.to_frame("m"))["m"]
    assert out.at["twice", "beta"] == pytest.approx(np.polyfit(t, m, 1)[0])
    worst = bk.monthly(f)["a"]
    assert out.at["a", "worst_month"] == pytest.approx(worst.min())
    assert out.at["a", "worst_when"] == str(worst.idxmin())
    assert bk.numbers(f)["beta"].isna().all()


def test_a_market_that_does_not_cover_the_years_is_refused(four):
    with pytest.raises(bk.BasketError, match="盖不住"):
        bk.numbers(four["a"].to_frame("a"), four["market"]["2015-01-01":])


def test_a_sharpe_ratio_by_months_counts_the_full_months_only(four):
    a = four["a"]  # ten years of months, the first and the last in full
    full = (1 + a).groupby([a.index.year, a.index.month]).prod().iloc[1:-1] - 1
    by_hand_ = full.mean() / full.std() * np.sqrt(12)
    assert len(full) == 118 and bk.sharpe_by_months(a) == pytest.approx(by_hand_)
    # those two may be cut short, so what they hold does not count
    cut = a["2010-01-20":"2019-12-10"].copy()
    cut[:"2010-01"] = cut["2019-12":] = 0.05
    assert bk.sharpe_by_months(cut) == pytest.approx(by_hand_)


def test_which_way_the_months_differ_from_the_days():
    """Days that take each other back make the ratio by months the higher one, days that run on the lower one."""
    x = np.random.default_rng(11).normal(size=len(DAYS) + 1)
    for days, higher in ((x[1:] - x[:-1], True), (x[1:] + x[:-1], False)):
        days = pd.Series((days - days.mean()) / days.std() * 0.006, index=DAYS)
        days += 0.6 / np.sqrt(252) * days.std()
        assert sharpe(days) == pytest.approx(0.6)
        assert abs(bk.sharpe_by_months(days) - 0.6) > 0.1
        assert (bk.sharpe_by_months(days) > 0.6) is higher


# ---------------------------------------------------------------- correlations
def test_correlations_agree_with_the_existing_helper(four):
    from alpha_research.backtests.stats import correlation_with_existing

    f = bk.align({"a": four["a"], "b": four["b"]})
    helper = correlation_with_existing(f["b"], {"a": f["a"]})
    mine = bk.correlations(f, four["market"])
    assert mine["day"].values.at["a", "b"] == pytest.approx(
        helper.at["a", "new_strategy"]
    )
    m = bk.monthly(f)
    helper = correlation_with_existing(m["b"], {"a": m["a"]})
    assert mine["month"].values.at["a", "b"] == pytest.approx(
        helper.at["a", "new_strategy"]
    )
    assert mine["month"].n == 120 and mine["worst"].n == 12
    assert set(bk.correlations(f)) == {"month", "day"}


def test_the_markets_worst_months_by_hand(four):
    f = bk.align({"a": four["a"], "c": four["c"]})
    months, m = bk.monthly(f), bk.monthly(four["market"].to_frame("m"))["m"]
    worst = months.loc[m.sort_values().index[:12]]  # a tenth of ten years
    out = bk.numbers(f, four["market"])
    assert out.at["c", "bad"] == pytest.approx(worst["c"].mean())
    mine = bk.correlations(f, four["market"])["worst"].values.at["a", "c"]
    assert mine == pytest.approx(worst.corr().at["a", "c"])


def test_what_is_left_beyond_the_market_is_the_partial_correlation(four):
    f = bk.align({"b": four["b"], "c": four["c"]})
    m = bk.monthly(f.assign(m=four["market"]))
    r = m.corr()
    partial = (r.at["b", "c"] - r.at["b", "m"] * r.at["c", "m"]) / np.sqrt(
        (1 - r.at["b", "m"] ** 2) * (1 - r.at["c", "m"] ** 2)
    )
    out = bk.correlations(f, four["market"])["beyond_market"]
    assert out.values.at["b", "c"] == pytest.approx(partial)
    assert out.controls == 1


def test_interval_by_hand():
    # r = 0.5 with 28 months: z = 0.5493, half width 1.96 / 5 = 0.392
    low, high = bk.interval(0.5, 28)
    assert (round(low, 3), round(high, 3)) == (0.156, 0.736)
    assert bk.interval(0.5, 29, controls=1) == pytest.approx((low, high))
    assert np.isnan(bk.interval(0.5, 3)).all() and np.isnan(bk.interval(1.0, 50)).all()


# ---------------------------------------------------------------- is one more worth it?
@pytest.mark.parametrize("own", [0.05, 0.10, 0.20, 0.30, 0.45])
def test_a_little_helps_exactly_when_the_hurdle_is_cleared(own):
    """Mix in one part in a thousand of the newcomer's risk and see which way the pool's Sharpe ratio goes."""
    pool = made_up(7, 0.5, 0.10)
    other = made_up(8, 0.0, 0.10)
    new = 0.4 * (pool - pool.mean()) + np.sqrt(1 - 0.4**2) * (other - other.mean())
    new = new / new.std() * 0.10 / np.sqrt(252) + own * 0.10 / 252
    r = float(new.corr(pool))
    line, gap, _ = bk.hurdle(own, 0.5, r, 10.0)
    assert line == pytest.approx(r * 0.5)
    better = sharpe(0.999 * pool + 0.001 * new) > sharpe(pool)
    assert better == (gap > 0)


def test_the_gaps_t_is_the_t_of_the_return_beyond_the_pool():
    pool, new = made_up(7, 0.5, 0.10), made_up(9, 0.9, 0.12)
    new = new + 0.6 * pool
    fit = sm.OLS(new, sm.add_constant(pool)).fit()
    years = len(DAYS) / 252
    _, _, t = bk.hurdle(sharpe(new), sharpe(pool), float(new.corr(pool)), years)
    assert t == pytest.approx(fit.tvalues.iloc[0], rel=0.01)


def test_beyond_the_pool_is_the_monthly_regression_with_newey_west(four):
    own, pool = four["a"] + 0.3 * four["c"], four["c"]
    months = bk.monthly(pd.DataFrame({"own": own, "pool": pool}))
    fit = sm.OLS(months["own"], sm.add_constant(months["pool"])).fit(
        cov_type="HAC", cov_kwds={"maxlags": 4, "use_correction": False}
    )
    extra, error, lags = bk.beyond_pool(own, pool)
    assert lags == 4  # floor(4 x (120 / 100) ^ (2 / 9))
    assert extra == pytest.approx(fit.params["const"] * 12)
    assert error == pytest.approx(fit.bse["const"] * 12)


def test_the_pool_over_again_has_nothing_left_to_tell_from_luck(four):
    extra, error, _ = bk.beyond_pool(four["a"], four["a"])
    assert extra == pytest.approx(0.0, abs=1e-12) and error == 0.0


def test_seen_reads_the_t_against_one_point_six_five():
    assert [bk.seen(t) for t in (1.66, 1.65, 0.0, -1.65, -1.66, np.nan)] == [
        1,
        0,
        0,
        0,
        -1,
        0,
    ]


def test_against_the_pool_before_and_after(four):
    both = {"a": four["a"], "b": four["b"]}
    out = bk.against_pool("b", both, four["market"])
    f = bk.align(both)
    after, before, alone = bk.basket(f), bk.basket(f[["a"]]), bk.basket(f[["b"]])
    days = after.daily.index
    assert (out.first, out.last) == (f"{days[0]:%Y-%m-%d}", f"{days[-1]:%Y-%m-%d}")
    assert (out.first, out.months) == ("2013-01-01", 84)
    assert out.own["sharpe"] == pytest.approx(sharpe(alone.daily))
    assert out.before["sharpe"] == pytest.approx(sharpe(before.daily))
    assert out.after["sharpe"] == pytest.approx(sharpe(after.daily))
    assert out.money == pytest.approx(after.times["b"] / after.times.sum())
    assert out.risk == pytest.approx(0.5)
    small = 0.9 * before.daily + 0.1 * alone.daily
    assert out.little["sharpe"] == pytest.approx(sharpe(small))
    # what the small step takes of the risk: its part of the months' variance, with both at one volatility
    r = out.corr["month"].value
    part = 0.1 * (0.1 + 0.9 * r) / (0.1**2 + 0.9**2 + 2 * 0.1 * 0.9 * r)
    assert out.little_risk == pytest.approx(part) and 0 < abs(part) < 0.1
    money = 0.1 * alone.times["b"] / alone.vol_before
    rest = 0.9 * before.times["a"] / before.vol_before
    assert out.little_money == pytest.approx(money / (money + rest))
    assert out.line == pytest.approx(r * out.before["sharpe"])
    assert (out.gap > 0) == (out.own["sharpe"] > out.line)
    # the answer: what b's months earn beyond the part that moves with the pool's
    pair = bk.monthly(pd.DataFrame({"own": alone.daily, "pool": before.daily}))
    fit = sm.OLS(pair["own"], sm.add_constant(pair["pool"])).fit(
        cov_type="HAC", cov_kwds={"maxlags": 3, "use_correction": False}
    )
    assert out.extra == pytest.approx(fit.params["const"] * 12)
    assert out.error == pytest.approx(fit.bse["const"] * 12)
    assert out.t == pytest.approx(fit.tvalues["const"])
    lost = pair < 0
    m = bk.monthly(four["market"][days].to_frame("m"))["m"]
    bad = m <= m.quantile(0.10)
    assert out.both_lost == lost[bad].all(axis=1).sum() > 0
    assert set(out.corr) == set(bk.KINDS)
    with pytest.raises(bk.BasketError, match="池子是空的"):
        bk.against_pool("b", {"b": four["b"]})


@pytest.mark.parametrize("method", list(bk.WEIGHTINGS))
def test_a_pool_of_two_is_weighted_as_the_method_says(four, method):
    f = bk.align({k: four[k] for k in "abc"})
    out = bk.against_pool("c", dict(f.items()), method=method)
    after, before = bk.basket(f, method), bk.basket(f[["a", "b"]], method)
    assert out.after["sharpe"] == pytest.approx(sharpe(after.daily))
    assert out.before["sharpe"] == pytest.approx(sharpe(before.daily))
    assert out.money == pytest.approx(after.times["c"] / after.times.sum())
    assert out.risk == pytest.approx(after.risk["c"])
    assert np.isnan(out.both_lost)  # no market, no bad months to count in


def test_half_the_risk_of_a_wild_one_is_little_of_the_money(four):
    out = bk.against_pool("c", {"a": four["a"], "c": four["c"]})
    assert out.risk == pytest.approx(0.5)
    assert out.money < 0.2 and out.little_money < 0.02


def test_a_copy_of_the_pool_adds_nothing_and_a_mirror_takes_risk_off(four):
    same = bk.against_pool("b", {"a": four["a"], "b": four["a"]})
    assert same.little_risk == pytest.approx(0.1)
    assert bk.seen(same.t) == 0 and np.isnan(same.t)
    against = bk.against_pool("b", {"a": four["a"], "b": four["c"] / 90 - four["a"]})
    r = against.corr["month"].value
    assert r < -0.9 and against.little_risk == pytest.approx(
        0.1 * (0.1 + 0.9 * r) / (0.82 + 0.18 * r)
    )
    assert against.little_risk < -0.05


def test_losing_together_is_counted_since_the_correlation_there_cannot_say_it():
    """The market's four worst months: both lose in every one, each more where the other loses less, so the correlation
    is -1."""
    days = pd.date_range("2012-01-01", periods=40, freq="MS")
    market = pd.Series([-0.10] * 4 + [0.01] * 36, index=days)
    a = [-0.01, -0.02, -0.03, -0.04] + [-0.01] * 9 + [0.01] * 27
    b = [-0.04, -0.03, -0.02, -0.01] + [-0.01, 0.01] * 18
    frame = pd.DataFrame({"a": a, "b": b}, index=days)
    worst = bk.correlations(frame, market)["worst"].of("a", "b")
    assert worst.value == pytest.approx(-1) and worst.n == 4
    bad, others = bk.down_together(frame, market)
    assert bad.at["a", "b"] == bad.at["a", "a"] == 4
    assert others.at["a", "b"] == pytest.approx(5 / 36)
    assert others.at["a", "a"] == pytest.approx(9 / 36)


# ---------------------------------------------------------------- strategies whose day ends at different hours
def two_clocks():
    """The same made-up market moves, a stock-like strategy booked at the close and its twin booked at the open."""
    rng = np.random.default_rng(3)
    halves = rng.normal(0.0002, 0.005, size=2 * len(DAYS) + 1)
    close = pd.Series(halves[0:-1:2] + halves[1::2], index=DAYS)
    open_ = pd.Series(halves[1::2] + halves[2::2], index=DAYS)
    return pd.DataFrame({"close": close, "open": open_})


def test_half_a_day_apart_shows_in_days_not_in_months():
    out = bk.correlations(two_clocks())
    assert out["day"].values.at["close", "open"] == pytest.approx(0.5, abs=0.05)
    assert out["month"].values.at["close", "open"] > 0.9


def test_a_basket_on_two_clocks_is_not_made_to_look_calm():
    """Two copies of one strategy do not offset at all: the basket must be as risky as each, whatever the hour of the
    books, and its Sharpe ratio no better than theirs."""
    f = two_clocks()
    clocks = {"close": "close", "open": "open"}
    fooled, right = bk.basket(f), bk.basket(f, clocks=clocks)
    assert fooled.vol_before < 0.09 and fooled.vol_times == 1.0
    assert right.vol_before == pytest.approx(0.10, rel=0.08)
    assert right.vol_times == pytest.approx(right.vol_before / fooled.vol_before)
    told = bk.hindsight(f, clocks=clocks)
    r = bk.correlations(f)["month"].values.at["close", "open"]
    by_hand_ = (sharpe(f["close"]) + sharpe(f["open"])) / np.sqrt(2 * (1 + r))
    out = bk.numbers(told.daily.to_frame("b"), vol_times={"b": told.vol_times})
    assert out.at["b", "sharpe"] == pytest.approx(by_hand_, rel=0.01)
    assert out.at["b", "vol"] == pytest.approx(0.10)
    assert bk.basket(f, clocks=dict.fromkeys(f, "open")).vol_times == 1.0
    added = bk.against_pool("open", dict(f.items()), clocks=clocks)
    assert added.after["sharpe"] == pytest.approx(sharpe(right.daily) / right.vol_times)
    assert added.little["vol"] == pytest.approx(0.10)


def test_a_pool_whose_members_end_their_day_at_different_hours():
    """Its own Sharpe ratio, and that of the pool with a little of a newcomer, take the volatility the months show."""
    f = two_clocks().assign(new=made_up(9, 0.3, 0.2))
    clocks = {"close": "close", "open": "open", "new": "close"}
    out = bk.against_pool("new", dict(f.items()), clocks=clocks)
    pool = bk.basket(f[["close", "open"]], clocks=clocks)
    alone = bk.basket(f[["new"]])
    assert pool.vol_times > 1.1
    assert out.before["sharpe"] == pytest.approx(sharpe(pool.daily) / pool.vol_times)
    ten = pd.DataFrame({"pool": pool.daily, "new": alone.daily})  # both at 10%
    r = bk.monthly(ten).corr().at["pool", "new"]
    mean = (0.9 * ten["pool"] + 0.1 * ten["new"]).mean() * 252
    vol = 0.10 * np.sqrt(0.81 + 0.01 + 2 * 0.09 * r)
    assert out.little["sharpe"] == pytest.approx(mean / vol)


# ---------------------------------------------------------------- the three ticks (G293 section F)
def told(
    moves=0.2,
    fall=(-0.27, -0.20),
    halves=((-0.2, -0.2), (-0.27, -0.2)),
    share=(0.5, 0.6),
):
    """What :func:`bk.three_ticks` reads of a comparison, typed by hand: (pool alone, pool with the newcomer)."""
    before, after = ({"max_dd": fall[i], "sharpe": share[i]} for i in (0, 1))
    return SimpleNamespace(moves=moves, halves=halves, before=before, after=after)


@pytest.mark.parametrize(
    "moves, yes",
    [(0.39, True), (-0.39, True), (0.4, False), (0.93, False), (-0.93, False)],
)
def test_tick_one_is_how_closely_it_moves_with_a_member_either_way(moves, yes):
    assert bk.three_ticks(told(moves=moves), 0.4)[0] is yes


@pytest.mark.parametrize(
    "fall, halves, yes",
    [
        ((-0.27, -0.27), ((-0.2, -0.2), (-0.27, -0.27)), True),  # no deeper at all
        (
            (-0.27, -0.2701),
            ((-0.2, -0.2), (-0.27, -0.27)),
            False,
        ),  # deeper over all the years
        (
            (-0.27, -0.2),
            ((-0.2, -0.209), (-0.27, -0.2)),
            True,
        ),  # one half deeper by under a point
        ((-0.27, -0.2), ((-0.2, -0.212), (-0.27, -0.2)), False),  # by over a point
        (
            (-0.27, -0.2),
            ((-0.2, -0.2), (-0.27, -0.282)),
            False,
        ),  # the later half counts too
    ],
)
def test_tick_two_is_the_deepest_fall_over_all_years_and_in_each_half(
    fall, halves, yes
):
    assert bk.three_ticks(told(fall=fall, halves=halves), 0.4)[1] is yes


@pytest.mark.parametrize(
    "share, yes", [((0.5, 0.5), True), ((0.5, 0.501), True), ((0.5, 0.499), False)]
)
def test_tick_three_is_what_a_unit_of_risk_earns(share, yes):
    assert bk.three_ticks(told(share=share), 0.4)[2] is yes


def test_the_deepest_fall_is_also_told_for_each_half_of_the_days(four):
    out = bk.against_pool("c", {k: four[k] for k in "abc"})
    held = bk.basket(bk.align({k: four[k] for k in "abc"})).daily
    without = bk.basket(bk.align({k: four[k] for k in "ab"})).daily
    half = len(held) // 2

    def deepest(
        x,
    ):  # that stretch at 10% volatility on its own, from 1 on the day before
        x = x * 0.10 / (x.std() * np.sqrt(252))
        grown = np.concatenate([[1.0], np.cumprod(1 + x.to_numpy())])
        return float((grown / np.maximum.accumulate(grown) - 1).min())

    for days, pair in zip((slice(None, half), slice(half, None)), out.halves):
        assert pair == pytest.approx(
            (deepest(without.iloc[days]), deepest(held.iloc[days]))
        )


def test_moves_is_with_the_member_it_moves_most_with_over_every_common_year(four):
    a, b = four["a"], four["b"]
    new = made_up(9, 0.1, 0.01) - a  # nearly the mirror of the first member
    out = bk.against_pool("new", {"a": a, "b": b, "new": new})
    by_month = [(1 + x).groupby(x.index.to_period("M")).prod() - 1 for x in (new, a, b)]
    with_a, with_b = by_month[0].corr(by_month[1]), by_month[0].corr(by_month[2])
    assert with_a < 0 and abs(with_a) > abs(with_b)
    assert out.moves == pytest.approx(
        with_a
    )  # all 120 months, the 36 the first sizes are read from too


def test_the_months_a_newcomer_had_nothing_to_be_sized_by_are_counted(four):
    late = four["b"].copy()
    late[late.index.to_period("M") < MONTHS[40]] = 0.0
    assert bk.against_pool("b", {"a": four["a"], "b": late}).idle == 5
    assert bk.against_pool("b", {"a": four["a"], "b": four["b"]}).idle == 0


# ---------------------------------------------------------------- a closer look (G293 follow-up)
def test_the_parts_of_a_basket_add_up_to_it_day_by_day(three):
    for method in bk.WEIGHTINGS:
        held = bk.basket(three, method)
        parts = bk.parts(held)
        assert list(parts.columns) == ["a", "b", "c"]
        pd.testing.assert_series_equal(parts.sum(axis=1), held.daily, check_names=False)


def test_without_one_strategy_is_the_basket_of_the_others_over_the_same_days(three):
    held = bk.basket(three, "equal_vol")
    rest = bk.without(three, "equal_vol")
    assert list(rest) == ["a", "b", "c"]
    for name, got in rest.items():
        assert got.daily.index.equals(held.daily.index)
        pd.testing.assert_series_equal(
            got.daily, bk.basket(three.drop(columns=name), "equal_vol").daily
        )
    assert bk.without(three[["a"]], "equal_vol") == {}


def test_by_hand_without_the_latest_starter_the_row_keeps_the_baskets_days(four):
    # c begins on Thursday 1 April 2010, a and b on Friday 1 January 2010: the basket of the three is sized on April 2010
    # to March 2013 and shown from Monday 1 April 2013. Its row without c keeps those days; a and b put together by
    # themselves are sized on 2010 to 2012 and shown from Tuesday 1 January 2013, so their numbers need not agree
    late = four["c"][four["c"].index >= "2010-04-01"]
    frame = bk.align({"a": four["a"], "b": four["b"], "c": late})
    assert bk.basket(frame).daily.index[0] == pd.Timestamp("2013-04-01")
    assert bk.without(frame, "equal_vol")["c"].daily.index[0] == pd.Timestamp(
        "2013-04-01"
    )
    alone = bk.basket(bk.align({"a": four["a"], "b": four["b"]}))
    assert alone.daily.index[0] == pd.Timestamp("2013-01-01")


def test_a_strategy_whose_removal_leaves_nothing_to_hold_says_why(three):
    frame = three[["a"]].assign(b=-three["a"], c=three["c"])
    rest = bk.without(frame, "equal_vol")
    assert isinstance(rest["c"], bk.BasketError) and "互相抵消" in str(rest["c"])
    assert not isinstance(rest["a"], bk.BasketError)


def test_a_calendar_year_is_its_days_compounded():
    days = pd.DatetimeIndex(["2020-12-30", "2020-12-31", "2021-01-04", "2021-01-05"])
    got = bk.yearly(pd.DataFrame({"x": [0.10, -0.10, 0.02, 0.03]}, index=days))["x"]
    assert list(got.index) == [2020, 2021]
    assert (got[2020], got[2021]) == pytest.approx((1.1 * 0.9 - 1, 1.02 * 1.03 - 1))


def test_the_deepest_falls_run_from_a_high_back_to_it_and_their_parts_add_up():
    days = pd.bdate_range("2021-01-04", periods=7)
    # made up: the money goes 0.90, 0.81, 1.053 (back), 1.053, 1.00035, 1.0103535, 1.0103535 (not back)
    daily = pd.DataFrame(
        {
            "x": [-0.10, 0.0, 0.30, 0.0, -0.05, 0.01, 0.0],
            "y": [0.0, -0.10, 0.0, 0.0, 0.0, 0.0, 0.0],
        },
        index=days,
    )
    first, second = bk.deepest_falls(daily, 3)
    assert first.depth == pytest.approx(
        -0.19
    )  # the money before the first day is the high
    assert (first.start, first.first, first.bottom, first.back) == (
        days[0],
        days[0],
        days[1],
        days[2],
    )
    # the second day's loss is taken on the 0.90 left, so it is 9 points, not 10
    assert dict(first.shares) == pytest.approx({"x": -0.10, "y": -0.09})
    assert (
        first.from_the_first_day
    )  # it fell from the money it started with, on the first day
    assert second.depth == pytest.approx(-0.05) and not second.from_the_first_day
    assert (second.start, second.first, second.bottom, second.back) == (
        days[3],
        days[4],
        days[4],
        None,
    )
    assert dict(second.shares) == pytest.approx({"x": -0.05, "y": 0.0})
    assert [f.depth for f in bk.deepest_falls(daily, 1)] == [first.depth]
    assert bk.deepest_falls(daily.abs(), 3) == []  # it never fell


def test_by_hand_a_fall_after_a_first_day_gain_starts_at_that_high():
    days = pd.bdate_range("2021-01-04", periods=2)
    (fall,) = bk.deepest_falls(pd.DataFrame({"x": [0.05, -0.10]}, index=days), 3)
    assert (fall.start, fall.from_the_first_day) == (days[0], False)
    assert fall.depth == pytest.approx(-0.10)


def test_a_month_counts_only_when_shares_and_bonds_both_lost_money():
    days = pd.bdate_range("2021-01-01", "2021-03-31")
    month = days.month
    stocks = pd.Series(
        np.where(month < 3, -0.001, 0.001), index=days
    )  # shares lose in January and February
    bonds = pd.Series(
        np.where(month == 2, -0.001, 0.001), index=days
    )  # bonds in February only
    assert [str(p) for p in bk.both_fell(days, stocks, bonds)] == ["2021-02"]
    assert [
        str(p) for p in bk.both_fell(days[month != 2], stocks, bonds)
    ] == []  # only the days given


def test_by_hand_a_month_held_only_in_part_does_not_count():
    calendar = pd.bdate_range("2021-01-01", "2021-03-31")
    days = calendar[(calendar >= "2021-01-15") & (calendar <= "2021-03-15")]
    down = pd.Series(
        -0.001, index=calendar
    )  # both fall every day, so also over the parts of January and March held
    assert [str(p) for p in bk.whole_months(days, calendar)] == ["2021-02"]
    assert [str(p) for p in bk.whole_months(calendar, calendar)] == [
        "2021-01",
        "2021-02",
        "2021-03",
    ]
    assert [str(p) for p in bk.both_fell(days, down, down)] == ["2021-02"]


def test_by_hand_a_calendar_that_stops_mid_month_does_not_finish_that_month():
    # the funds' files end on Monday 15 March 2021: March is not over, however far the days reach in them
    calendar = pd.bdate_range("2021-01-01", "2021-03-15")
    assert [str(p) for p in bk.whole_months(calendar, calendar)] == [
        "2021-01",
        "2021-02",
    ]


def months_of(values, year="2021"):
    """Daily returns that are ``values`` month by month: each month's one move on its first day."""
    days = pd.bdate_range(f"{year}-01-01", periods=25 * len(values))
    starts = days.to_series().groupby(days.to_period("M")).first().iloc[: len(values)]
    out = pd.Series(0.0, index=days[days <= starts.iloc[-1]])
    out.loc[starts] = values
    return out


def test_by_hand_the_error_of_a_gap_between_two_sharpe_ratios():
    # by hand: both books have monthly standard deviation s = 2% x sqrt(1/3), so each month's return over s is +-1.732 or
    # 0 and their difference +1.732, -1.732, +1.732, -1.732. Its mean is 0; with one Newey-West lag (4 months) the sum of
    # squares 12, plus twice half of -9, is 3, so the error of the mean is sqrt(3)/4 and, times sqrt(12), 1.5
    a = months_of([0.02, 0.0, 0.02, 0.0])
    b = months_of([0.0, 0.02, 0.0, 0.02])
    assert bk.sharpe_gap_error(a, b) == pytest.approx(1.5)
    assert bk.sharpe_gap_error(b, a) == pytest.approx(1.5)
    # the same book, or one twice as large, has no gap to be unsure of
    assert bk.sharpe_gap_error(a, a) == 0.0
    assert bk.sharpe_gap_error(a, 2 * a) == pytest.approx(0.0, abs=1e-12)
    # a book that never moves has no Sharpe ratio to compare
    assert math.isnan(bk.sharpe_gap_error(a, 0 * a))
