"""The strategy basket's calculation (G278). Every series here is made up: random or typed by hand, no market data."""

import numpy as np
import pandas as pd
import pytest

from alpha_research.portfolio import basket as bk

DAYS = pd.bdate_range("2010-01-01", "2019-12-31")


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


def sharpe(x: pd.Series) -> float:
    return float(x.mean() / x.std() * np.sqrt(252))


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
    early, late = a[:"2012-06-30"], a["2012-01-01":]
    with pytest.raises(bk.BasketError, match="共同的年份"):
        bk.align({"a": early, "b": late})
    with pytest.raises(bk.BasketError, match="共同的年份"):
        bk.align({"a": a[:"2011-12-30"], "b": a["2015-01-01":]})
    with pytest.raises(bk.BasketError, match="一条策略也没有"):
        bk.align({})


# ---------------------------------------------------------------- the weights
def test_two_strategies_by_hand():
    """Equal volatility: with correlation r the two halves together move 10% x sqrt((1 + r) / 2), and the Sharpe ratio is
    (S1 + S2) / sqrt(2 (1 + r))."""
    f = pd.DataFrame({"a": made_up(5, 0.6, 0.03), "b": made_up(6, 0.2, 0.24)})
    r = f["a"].corr(f["b"])
    out = bk.basket(f, "equal_vol")
    assert out.weights.tolist() == [0.5, 0.5]
    assert out.vol_before == pytest.approx(0.10 * np.sqrt((1 + r) / 2))
    assert sharpe(out.daily) == pytest.approx((0.6 + 0.2) / np.sqrt(2 * (1 + r)))
    assert out.daily.std() * np.sqrt(252) == pytest.approx(0.10)
    # 3% volatility taken to 10% is x 3.33, half of it, then up again to a 10% basket
    assert out.times["a"] == pytest.approx(0.5 * 0.10 / 0.03 * 0.10 / out.vol_before)
    assert out.times["a"] / out.times["b"] == pytest.approx(0.24 / 0.03)
    assert np.allclose(out.daily, f["a"] * out.times["a"] + f["b"] * out.times["b"])


def test_equal_money_keeps_the_saved_sizes():
    f = pd.DataFrame({"a": made_up(5, 0.6, 0.03), "b": made_up(6, 0.2, 0.24)})
    out = bk.basket(f, "equal_money")
    assert out.vol_before == pytest.approx(f.mean(axis=1).std() * np.sqrt(252))
    assert out.times["a"] == pytest.approx(out.times["b"])
    assert out.risk["b"] > 0.9  # the wild one is nearly all of the risk


@pytest.mark.parametrize("method", list(bk.WEIGHTINGS))
def test_weights_add_up_and_are_never_short(four, method):
    f = bk.align({k: v for k, v in four.items() if k != "market"})
    out = bk.basket(f, method)
    assert out.weights.sum() == pytest.approx(1.0)
    assert (out.weights >= 0).all()
    assert out.risk.sum() == pytest.approx(1.0)
    assert out.daily.std() * np.sqrt(252) == pytest.approx(0.10)


def test_the_two_optimizers_do_what_they_say(four):
    f = bk.align({k: v for k, v in four.items() if k != "market"})
    corr = f.corr().to_numpy()  # each is at the same volatility before it is weighted
    even = bk.basket(f, "equal_risk")
    assert np.allclose(even.risk, 1 / 3, atol=0.01)
    # the shares are those of the basket shown, not of the pulled-in correlations the weights were fitted on
    w = even.weights.to_numpy()
    assert np.allclose(even.risk, w * (corr @ w) / (w @ corr @ w), atol=1e-12)

    def variance(w) -> float:
        return float(np.asarray(w) @ corr @ np.asarray(w))

    least = variance(bk.basket(f, "least_vol").weights)
    rng = np.random.default_rng(0)
    others = [np.full(3, 1 / 3), *np.eye(3), *rng.dirichlet(np.ones(3), 500)]
    assert least <= min(variance(w) for w in others) + 1e-4


def test_one_strategy_is_itself_and_a_flat_one_is_refused():
    a = made_up(5, 0.6, 0.03)
    for method in bk.WEIGHTINGS:
        out = bk.basket(a.to_frame("a"), method)
        assert out.weights["a"] == pytest.approx(1.0)
        assert sharpe(out.daily) == pytest.approx(0.6)
    with pytest.raises(bk.BasketError, match="没有动过"):
        bk.basket(bk.align({"a": a, "b": 0.0 * a}))
    with pytest.raises(bk.BasketError, match="没有这种加权办法"):
        bk.basket(a.to_frame("a"), "best_past_return")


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
    import statsmodels.api as sm

    pool, new = made_up(7, 0.5, 0.10), made_up(9, 0.9, 0.12)
    new = new + 0.6 * pool
    fit = sm.OLS(new, sm.add_constant(pool)).fit()
    years = len(DAYS) / 252
    _, _, t = bk.hurdle(sharpe(new), sharpe(pool), float(new.corr(pool)), years)
    assert t == pytest.approx(fit.tvalues.iloc[0], rel=0.01)


def test_against_the_pool_before_and_after(four):
    both = {"a": four["a"], "b": four["b"]}
    out = bk.against_pool("b", both, four["market"])
    assert (out.first, out.last, out.months) == ("2010-01-01", "2019-12-31", 120)
    assert out.own["sharpe"] == pytest.approx(sharpe(four["b"]))
    assert out.before["sharpe"] == pytest.approx(sharpe(four["a"]))
    f = bk.align(both)
    assert out.after["sharpe"] == pytest.approx(sharpe(bk.basket(f).daily))
    assert out.share == 0.5
    own = f / f.std()
    assert out.little["sharpe"] == pytest.approx(
        sharpe(0.9 * own["a"] + 0.1 * own["b"])
    )
    assert out.line == pytest.approx(out.corr["month"].value * out.before["sharpe"])
    assert out.clears == (out.own["sharpe"] > out.line)
    assert set(out.corr) == set(bk.KINDS)
    with pytest.raises(bk.BasketError, match="池子是空的"):
        bk.against_pool("b", {"b": four["b"]})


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
    assert right.vol_before == pytest.approx(0.10, rel=0.03)
    assert right.vol_times == pytest.approx(right.vol_before / fooled.vol_before)
    r = bk.correlations(f)["month"].values.at["close", "open"]
    by_hand = (sharpe(f["close"]) + sharpe(f["open"])) / np.sqrt(2 * (1 + r))
    out = bk.numbers(right.daily.to_frame("b"), vol_times={"b": right.vol_times})
    assert out.at["b", "sharpe"] == pytest.approx(by_hand, rel=0.01)
    assert out.at["b", "vol"] == pytest.approx(0.10)
    assert bk.basket(f, clocks=dict.fromkeys(f, "open")).vol_times == 1.0
    added = bk.against_pool("open", dict(f.items()), clocks=clocks)
    assert added.after["sharpe"] == pytest.approx(out.at["b", "sharpe"])
    assert added.little["vol"] == pytest.approx(0.10)
