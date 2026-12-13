"""Point-in-time futures returns (UP-6, F4): CME continuous, EIA rolled, splice.

Synthetic data only: an EIA-shaped nearby file is generated from known contracts, so
the rolled return can be checked against the true held contract's return.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data.futures import returns as R
from alpha_research.quant_data.futures.continuous import (
    build_continuous,
    by_session,
    label_contracts,
)
from alpha_research.quant_data.futures.spec import BDAY, get_spec, last_trade_date
from tests.unit.futures_chain_fixtures import (
    cl_chain,
    es_chain,
    gc_chain,
    pit_views,
    truncate,
)

CHAINS = {"ES": es_chain, "CL": cl_chain, "GC": gc_chain}


# ----------------------------------------------------------------- EIA fixture
def _contracts(
    product: str, years=(2022, 2023, 2024)
) -> dict[tuple[int, int], pd.Timestamp]:
    rule = get_spec(product).last_trade
    return {(y, m): last_trade_date(rule, y, m) for y in years for m in range(1, 13)}


def eia_like(product: str = "CL", start="2023-01-02", end="2023-12-29", seed=5):
    """EIA nearby rows from a known contract set, plus each contract's own settles."""
    days = pd.date_range(start, end, freq=BDAY)
    expiry = _contracts(product)
    rng = np.random.default_rng(seed)
    level = 70 + np.cumsum(rng.normal(0, 1, len(days)))
    own = {}
    rows = []
    for i, day in enumerate(days):
        live = sorted((e, c) for c, e in expiry.items() if e >= day)[:4]
        for k, (_, c) in enumerate(live, start=1):
            # each contract has its own fixed basis to the level, so a wrong contract
            # identity shows up as a wrong return
            px = round(level[i] + 0.7 * (c[0] * 12 + c[1] - 2023 * 12), 4)
            own[(c, day)] = px
            rows.append({"date": day, "product": product, "contract": k, "settle": px})
    return pd.DataFrame(rows), own, expiry


def true_held_returns(frame, own, expiry, hold=2):
    """Return of the contract that was contract ``hold`` at the previous session."""
    days = sorted(frame["date"].unique())
    out = {}
    for prev, day in zip(days[:-1], days[1:]):
        live = sorted((e, c) for c, e in expiry.items() if e >= prev)
        held = live[hold - 1][1]
        out[pd.Timestamp(day)] = own[(held, day)] / own[(held, prev)] - 1
    return pd.Series(out)


@pytest.mark.unit
class TestEiaRolledReturns:
    @pytest.mark.parametrize("product", ["CL", "NG", "HO", "RB"])
    def test_equals_true_held_contract_return(self, product):
        frame, own, expiry = eia_like(product)
        got = R.eia_held_returns(product, frame)
        want = true_held_returns(frame, own, expiry)
        pd.testing.assert_series_equal(
            got["ret"], want.reindex(got.index), check_names=False, atol=1e-12
        )
        # one switch per contract-1 last trade inside [first session, last session)
        inside = [
            e for e in expiry.values() if frame["date"].min() <= e < got.index[-1]
        ]
        assert got["switch"].sum() == len(inside)

    def test_switch_day_is_first_session_after_last_trade(self):
        frame, _, expiry = eia_like("CL")
        got = R.eia_held_returns("CL", frame)
        jan = expiry[(2023, 2)]  # CL Feb-23 last trade, in January
        first_after = got.index[got.index > jan][0]
        assert got.loc[first_after, "switch"]
        assert not got.loc[got.index <= jan, "switch"].iloc[-1]

    def test_gap_over_two_expiries_is_nan(self):
        frame, _, _ = eia_like("CL")
        cut = frame[~frame["date"].between("2023-03-01", "2023-05-15")]
        got = R.eia_held_returns("CL", cut)
        after = got.index[got.index > pd.Timestamp("2023-05-15")][0]
        assert np.isnan(got.loc[after, "ret"])

    @pytest.mark.parametrize("cut", ["2023-03-20", "2023-07-21", "2023-10-19"])
    def test_truncation_invariance(self, cut):
        frame, _, _ = eia_like("CL")
        full = R.eia_held_returns("CL", frame)
        part = R.eia_held_returns("CL", frame[frame["date"] <= cut])
        pd.testing.assert_frame_equal(part, full.loc[: part.index[-1]])

    def test_last_trade_rules(self):
        ho = R.last_trade_dates("HO", 2024, 2024)
        assert pd.Timestamp("2024-01-31") in ho  # Feb-24: last bday of January
        cl = R.last_trade_dates("CL", 2024, 2024)
        assert pd.Timestamp("2024-03-20") in cl  # CLJ4: 3 bdays before Mar 25 (Mon)

    def test_unknown_product(self):
        with pytest.raises(KeyError):
            R.eia_held_returns("GC", pd.DataFrame())


@pytest.mark.unit
class TestReconcile:
    def test_identical_sources_match(self):
        frame, _, _ = eia_like("CL")
        chain = frame.rename(columns={"date": "session_date"}).assign(
            rank=lambda f: f["contract"] - 1
        )
        rep = R.reconcile_eia_cme("CL", frame, chain)
        assert rep["match"] == 1.0 and rep["match_same_calendar"] == 1.0
        assert rep["switches_eia"] == rep["switches_cme"] == rep["switches_same"]

    def test_missing_session_only_breaks_the_next_return(self):
        frame, _, _ = eia_like("CL")
        chain = frame.rename(columns={"date": "session_date"}).assign(
            rank=lambda f: f["contract"] - 1
        )
        thin = frame[frame["date"] != pd.Timestamp("2023-06-14")]
        rep = R.reconcile_eia_cme("CL", thin, chain)
        assert rep["match_same_calendar"] == 1.0
        assert rep["common"] - rep["same_calendar"] == 1


# ----------------------------------------------------------------- CME returns
def _no_cme(root):
    """A continuous series with no sessions (the EIA leg alone)."""
    none = pd.DatetimeIndex([], name="date")
    series = pd.DataFrame(index=none, columns=["unadjusted", "panama"], dtype=float)
    series["reference_date"] = none
    rolls = pd.DataFrame({"date": none, "reference_date": none})
    return R.ContinuousSeries(root=root, series=series, rolls=rolls)


def _cs(root):
    prices, liquidity = pit_views(CHAINS[root]())
    return build_continuous(prices, liquidity, get_spec(root))


@pytest.mark.unit
class TestContinuousReturns:
    @pytest.mark.parametrize("root", ["ES", "CL"])
    def test_held_overnight_return(self, root):
        cs = by_session(_cs(root))
        ret = R.continuous_returns(cs)
        s = cs.series
        # off roll days the held contract is unchanged: plain settle return
        same = s["contract"] == s["contract"].shift(1)
        want = s["unadjusted"] / s["unadjusted"].shift(1) - 1
        np.testing.assert_allclose(ret[same], want[same], atol=1e-12)
        # on every day it equals the ratio-adjusted return (all prices positive here)
        np.testing.assert_allclose(
            ret.iloc[1:], s["ratio"].pct_change().iloc[1:], atol=1e-12
        )

    @pytest.mark.parametrize("root", sorted(CHAINS))
    def test_a_return_sits_on_the_session_it_was_earned(self, root):
        """Known answer: what an account holding the contract overnight made each session."""
        cs = _cs(root)
        settles = label_contracts(CHAINS[root]().dropna(subset=["settle"])).pivot(
            index="session_date", columns="contract", values="settle"
        )
        change = settles / settles.shift(1) - 1
        overnight = cs.series.set_index("reference_date")["contract"].shift(1).dropna()
        want = [change.at[day, held] for day, held in overnight.items()]
        ret = R.continuous_returns(cs).dropna()
        assert list(ret.index) == list(overnight.index)
        np.testing.assert_allclose(ret, want, atol=1e-12)
        # the index the recorded studies used: no Friday, and Friday's return on Sunday
        old = R.continuous_returns(cs, dated="available").dropna()
        assert set(old.index.dayofweek) == {0, 1, 2, 3, 6}
        np.testing.assert_array_equal(old, ret)  # here no session repeats
        with pytest.raises(ValueError, match="dated must be"):
            R.continuous_returns(cs, dated="date")

    @pytest.mark.parametrize("cut", ["2024-03-07", "2024-03-08", "2024-03-10"])
    def test_later_settles_change_no_return_already_known(self, cut):
        prices, liquidity = pit_views(cl_chain())
        spec = get_spec("CL")
        full = by_session(build_continuous(prices, liquidity, spec))
        part = build_continuous(truncate(prices, cut), truncate(liquidity, cut), spec)
        known = full.series["available"] <= pd.Timestamp(cut)
        pd.testing.assert_series_equal(
            R.continuous_returns(part), R.continuous_returns(full)[known]
        )

    def test_defined_through_a_negative_settle(self):
        cs = by_session(_cs("CL"))
        s = cs.series.copy()
        day = s.index[10]
        shift = s.loc[day, "unadjusted"] + 40.0  # settle at about -40
        s.loc[day, ["unadjusted", "panama"]] -= shift
        neg = R.continuous_returns(type(cs)(root="CL", series=s, rolls=cs.rolls))
        assert np.isfinite(neg.loc[day]) and neg.loc[day] < -1
        nxt = s.index[11]
        assert np.isfinite(
            neg.loc[nxt]
        )  # from a negative base: sign-correct P&L / |px|


# ----------------------------------------------------------------------- splice
@pytest.mark.unit
class TestSplice:
    def test_eia_before_cme_after(self):
        eia = pd.Series(0.01, index=pd.date_range("2010-01-04", periods=200, freq="B"))
        cme = pd.Series(0.02, index=pd.date_range("2010-06-08", periods=50, freq="B"))
        out = R.splice(eia, cme)
        assert (out.loc[out.index < "2010-06-08", "source"] == "eia_c2").all()
        assert (out.loc[out.index >= "2010-06-08", "source"] == "cme_continuous").all()
        assert out.index.is_unique and out.index.is_monotonic_increasing
        assert out.loc["2010-06-08", "ret"] == 0.02

    def test_ho_and_rb_splice_since_the_extension(self):
        # the CME extension (cme_ext) holds HO and RB: EIA before the chain, CME after
        assert {"HO", "RB"} <= set(R.EIA_SPLICE) and not R.EIA_ONLY
        frame, _, _ = eia_like("HO")
        out = R.futures_returns("HO", eia=frame, cme=_no_cme("HO"))
        assert set(out["source"]) == {"eia_c2"} and len(out) > 200

    @pytest.mark.parametrize("root", ["GC", "ES"])
    def test_root_without_eia_history(self, root):
        # regression: the empty EIA series used to be compared with a Timestamp
        # (TypeError on every root outside CL, NG, HO and RB)
        cs = _cs(root)
        out = R.futures_returns(root, cme=cs)
        assert set(out["source"]) == {"cme_continuous"}
        pd.testing.assert_series_equal(
            out["ret"], R.continuous_returns(cs).dropna(), check_names=False
        )

    def test_futures_returns_spliced_root(self):
        frame, _, _ = eia_like("CL", start="2023-06-01", end="2024-03-29")
        cs = _cs("CL")  # synthetic CME CL, Feb–May 2024
        out = R.futures_returns("CL", eia=frame, cme=cs)
        first_cme = R.continuous_returns(cs).dropna().index.min()
        assert (out.loc[out.index < first_cme, "source"] == "eia_c2").all()
        assert (out.loc[out.index >= first_cme, "source"] == "cme_continuous").all()

    def test_available_is_the_day_the_settle_came_out(self):
        frame, _, _ = eia_like("CL", start="2023-06-01", end="2024-03-29")
        out = R.futures_returns("CL", eia=frame, cme=_cs("CL"))
        assert (out.index.dayofweek < 5).all() and out.index.is_unique
        wait = (out["available"] - out.index).dt.days
        cme_friday = (out["source"] == "cme_continuous") & (out.index.dayofweek == 4)
        assert set(wait[cme_friday]) == {2} and set(wait[~cme_friday]) == {0}

    def test_futures_returns_window(self):
        frame, _, _ = eia_like("HO")
        out = R.futures_returns(
            "HO", "2023-03-01", "2023-03-31", eia=frame, cme=_no_cme("HO")
        )
        assert out.index.min() >= pd.Timestamp("2023-03-01")
        assert out.index.max() <= pd.Timestamp("2023-03-31")
