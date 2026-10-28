"""WP-3.1: instrument master, per-order IBKR fees and integer sizing (known answers)."""

import numpy as np
import pandas as pd
import pytest
import yaml

from alpha_research.backtests.costs.ibkr import COST_MODELS, IBKRFixedCost, ibkr_cost
from alpha_research.portfolio.sizing import (
    granularity_markdown,
    granularity_report,
    rebalance,
)
from core.instruments import INSTRUMENT_MASTER_PATH, load_instrument_master
from core.paths import repo_root

pytestmark = pytest.mark.unit


def _tiered_fee(shares, price):
    broker = min(max(shares * 0.0035, 0.35), shares * price * 0.01)
    return broker + shares * 0.0018 + shares * price * 0.14e-4


@pytest.fixture
def master(tmp_path):
    path = tmp_path / "instruments.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "version": 1,
                "defaults": {"sec_type": "ETF", "currency": "USD"},
                "instruments": {
                    "AAA": {},
                    "BBB": {},
                    "LOT": {"lot_size": 100},
                    "FUT": {"sec_type": "FUT", "multiplier": 50},
                },
            }
        )
    )
    return load_instrument_master(path)


# ---------------------------------------------------------------------------
# Instrument master
# ---------------------------------------------------------------------------


class TestInstrumentMaster:
    def test_repo_master_covers_lake_and_core_pool(self):
        m = load_instrument_master()
        lake = yaml.safe_load(
            (repo_root() / "config/universe/etf_lake.yaml").read_text()
        )
        core = yaml.safe_load(
            (repo_root() / "config/universe/core_etfs.yaml").read_text()
        )

        def flat(node):
            if isinstance(node, dict):
                return [t for v in node.values() for t in flat(v)]
            return list(node)

        wanted = set(flat(lake)) | {e["ticker"] for e in core["etfs"]}
        wanted |= set(core["benchmarks"])
        assert m.unknown(wanted) == []
        assert INSTRUMENT_MASTER_PATH.name == "instruments.yaml"

    def test_repo_master_specs_are_whole_share_usd_etfs(self):
        m = load_instrument_master()
        spy = m.get("SPY")
        assert (spy.sec_type, spy.currency, spy.multiplier, spy.lot_size) == (
            "ETF",
            "USD",
            1.0,
            1,
        )
        assert spy.known

    def test_defaults_and_overrides(self, master):
        assert master.get("LOT").lot_size == 100
        fut = master.get("FUT")
        assert (fut.sec_type, fut.multiplier, fut.lot_value_per_price) == (
            "FUT",
            50.0,
            50.0,
        )
        assert len(master) == 4 and "AAA" in master

    def test_unknown_symbol_falls_back_or_raises(self, master):
        spec = master.get("ZZZ")
        assert not spec.known and spec.lot_size == 1
        with pytest.raises(KeyError):
            master.get("ZZZ", strict=True)

    def test_bad_fields_rejected(self, tmp_path):
        p = tmp_path / "bad.yaml"
        p.write_text(yaml.safe_dump({"instruments": {"X": {"lotsize": 5}}}))
        with pytest.raises(ValueError, match="unknown instrument fields"):
            load_instrument_master(p)
        p.write_text(yaml.safe_dump({"instruments": {"X": {"lot_size": 0}}}))
        with pytest.raises(ValueError):
            load_instrument_master(p)


# ---------------------------------------------------------------------------
# Per-order fees
# ---------------------------------------------------------------------------


class TestOrderFees:
    def test_tiered_known_answers(self):
        fee = ibkr_cost("ibkr_tiered", 100_000)
        f, d = fee.order_fees([10, -1000, 0], [100.0, 100.0, 5.0])
        assert f == pytest.approx([0.382, 6.7, 0.0])
        # minimum binds on 10 shares (0.35 vs 0.035), not on 1000 (3.50)
        assert d == pytest.approx([0.315, 0.0, 0.0])

    def test_fixed_minimum_and_cap(self):
        fee = ibkr_cost("ibkr_fixed", 100_000)
        assert fee.commission(10, 100.0) == pytest.approx(1.0)  # USD 1 minimum
        assert fee.commission(1000, 50.0) == pytest.approx(5.0)  # 0.005/share
        # 1 share at $20: minimum 1.00 capped at 1% of 20 = 0.20
        assert fee.commission(1, 20.0) == pytest.approx(0.20)

    def test_missing_price_and_scale(self):
        fee = ibkr_cost("ibkr_tiered", 100_000)
        assert fee.commission(10, float("nan")) == 0.0
        tripled = IBKRFixedCost(nav=100_000, scale=3.0, **COST_MODELS["ibkr_tiered"])
        assert tripled.commission(10, 100.0) == pytest.approx(3 * 0.382)

    def test_matches_weight_space_model_for_one_order(self):
        fee = ibkr_cost("ibkr_tiered", 100_000)
        dw = pd.DataFrame({"A": [0.05]}, index=pd.to_datetime(["2024-01-02"]))
        px = pd.DataFrame({"A": [50.0]}, index=dw.index)
        per_nav = float(fee(dw, px).iloc[0])
        assert per_nav * 100_000 == pytest.approx(fee.commission(100, 50.0))

    def test_proportional_has_no_schedule(self):
        assert ibkr_cost("proportional", 1e5) is None
        with pytest.raises(ValueError):
            ibkr_cost("nope", 1e5)


# ---------------------------------------------------------------------------
# One rebalance
# ---------------------------------------------------------------------------


class TestRebalance:
    PX = pd.Series({"AAA": 333.0, "BBB": 70.0, "LOT": 10.0})

    def test_known_answer_round_down(self, master):
        fee = ibkr_cost("ibkr_tiered", 10_000)
        tgt = pd.Series({"AAA": 0.5, "BBB": 0.3, "LOT": 0.001})
        r = rebalance(tgt, self.PX, 10_000, fee=fee, master=master)
        # 0.5*10000/333 = 15.02 -> 15 ; 0.3*10000/70 = 42.86 -> 42 ; LOT -> 0 lots
        assert r.shares.to_dict() == {"AAA": 15, "BBB": 42, "LOT": 0}
        assert r.orders.to_dict() == {"AAA": 15, "BBB": 42}
        fees = _tiered_fee(15, 333.0) + _tiered_fee(42, 70.0)
        assert r.commission.sum() == pytest.approx(fees)
        assert r.cash == pytest.approx(10_000 - 15 * 333 - 42 * 70 - fees)
        assert r.weights["AAA"] == pytest.approx(15 * 333 / 10_000)
        assert r.zero_share == ["LOT"]
        assert r.tracking_error == pytest.approx(
            abs(0.4995 - 0.5) + abs(0.294 - 0.3) + 0.001
        )

    def test_round_nearest(self, master):
        tgt = pd.Series({"BBB": 0.3})
        r = rebalance(tgt, self.PX, 10_000, master=master, rounding="nearest")
        assert r.shares["BBB"] == 43

    def test_lot_size(self, master):
        # 0.5 * 10000 / 10 = 500 shares = 5 lots of 100; 0.04 -> 40 -> 0 lots
        r = rebalance(pd.Series({"LOT": 0.5}), self.PX, 10_000, master=master)
        assert r.shares["LOT"] == 500
        r = rebalance(pd.Series({"LOT": 0.04}), self.PX, 10_000, master=master)
        assert r.shares["LOT"] == 0

    def test_band_keeps_and_exit_always_trades(self, master):
        cur = pd.Series({"BBB": 42.0})  # 42 * 70 / 10000 = 29.4% of NAV
        r = rebalance(
            pd.Series({"BBB": 0.30}), self.PX, 10_000, cur, band=0.01, master=master
        )
        assert r.orders.empty and r.shares["BBB"] == 42
        r = rebalance(
            pd.Series({"BBB": 0.35}), self.PX, 10_000, cur, band=0.01, master=master
        )
        assert r.orders.to_dict() == {"BBB": 8}  # 50 - 42
        r = rebalance(
            pd.Series({"BBB": 0.0}), self.PX, 10_000, cur, band=0.5, master=master
        )
        assert r.orders.to_dict() == {"BBB": -42}

    def test_held_name_absent_from_target_is_closed(self, master):
        cur = pd.Series({"AAA": 10.0})
        r = rebalance(pd.Series({"BBB": 0.2}), self.PX, 10_000, cur, master=master)
        assert r.orders.to_dict() == {"AAA": -10, "BBB": 28}

    def test_missing_price_leaves_position(self, master):
        px = pd.Series({"AAA": np.nan, "BBB": 70.0})
        cur = pd.Series({"AAA": 10.0})
        r = rebalance(
            pd.Series({"AAA": 0.0, "BBB": 0.2}), px, 10_000, cur, master=master
        )
        assert r.shares["AAA"] == 10 and "AAA" not in r.orders

    def test_multiplier(self, master):
        px = pd.Series({"FUT": 100.0})  # 50 x 100 = 5000 per contract
        r = rebalance(pd.Series({"FUT": 1.0}), px, 12_000, master=master)
        assert r.shares["FUT"] == 2

    def test_unknown_instruments_reported(self, master):
        r = rebalance(
            pd.Series({"ZZZ": 0.1}), pd.Series({"ZZZ": 10.0}), 1_000, master=master
        )
        assert r.unknown_instruments == ["ZZZ"] and r.shares["ZZZ"] == 10


# ---------------------------------------------------------------------------
# Granularity report
# ---------------------------------------------------------------------------


def _frames(prices, target):
    idx = pd.bdate_range("2024-01-01", periods=len(prices))
    px = pd.DataFrame({"AAA": prices}, index=idx)
    w = pd.DataFrame({"AAA": [target] + [np.nan] * (len(prices) - 1)}, index=idx)
    return w, px


class TestGranularityReport:
    def test_flat_prices_known_answer(self, master):
        w, px = _frames([1000.0] * 252, 0.5)
        rep = granularity_report(w, px, levels=[25_000, 100_000], master=master)
        small, big = rep["levels"]["25000"], rep["levels"]["100000"]
        # 25k: 12 shares (12.5 rounded down) bought once, never re-traded
        assert small["n_orders"] == 1
        assert small["commission_usd"] == pytest.approx(_tiered_fee(12, 1000.0))
        assert small["min_commission_drag_usd"] == pytest.approx(0.35 - 12 * 0.0035)
        assert small["min_binding_share"] == 1.0
        assert small["tracking_error_mean"] == pytest.approx(
            abs(12_000 / (25_000 - _tiered_fee(12, 1000.0)) - 0.5), rel=1e-9
        )
        # 100k: 50 shares exactly, so the tracking error is ~0
        assert big["tracking_error_mean"] < 1e-4
        assert big["tracking_error_mean"] < small["tracking_error_mean"]
        assert rep["n_days"] == 252 and rep["unknown_instruments"] == []

    def test_band_cuts_drift_orders(self, master):
        prices = list(np.linspace(100.0, 150.0, 252))
        w, px = _frames(prices, 0.5)
        no_band = granularity_report(w, px, levels=[100_000], master=master)
        banded = granularity_report(w, px, levels=[100_000], band=0.05, master=master)
        n0 = no_band["levels"]["100000"]["n_orders"]
        n1 = banded["levels"]["100000"]["n_orders"]
        assert n0 > 30 and n1 < n0 / 5

    def test_lost_names_at_small_capital(self, master):
        idx = pd.bdate_range("2024-01-01", periods=30)
        px = pd.DataFrame({"AAA": 2_000.0, "BBB": 70.0}, index=idx)
        w = pd.DataFrame({"AAA": 0.05, "BBB": 0.5}, index=idx[:1]).reindex(idx)
        rep = granularity_report(w, px, levels=[25_000, 100_000], master=master)
        # 0.05 * 25k = 1250 < one AAA share; at 100k it is 2 shares
        assert rep["levels"]["25000"]["zero_share_share"] == pytest.approx(0.5)
        assert rep["levels"]["100000"]["zero_share_share"] == 0.0
        md = granularity_markdown(rep)
        assert "$25k" in md and "Minimum-commission drag" in md

    def test_default_levels_from_factory_config(self, master):
        w, px = _frames([50.0] * 30, 0.5)
        rep = granularity_report(w, px, master=master)
        assert list(rep["levels"]) == ["25000", "50000", "100000"]


class TestHysteresis:
    def test_one_lot_of_rounding_noise_does_not_trade(self, master):
        px = pd.Series({"BBB": 70.0})
        cur = pd.Series({"BBB": 43.0})  # raw target 42.86: 43 is a lot neighbour
        r = rebalance(pd.Series({"BBB": 0.3}), px, 10_000, cur, master=master)
        assert r.orders.empty and r.shares["BBB"] == 43
        cur = pd.Series({"BBB": 44.0})  # more than one lot away: trade to 42
        r = rebalance(pd.Series({"BBB": 0.3}), px, 10_000, cur, master=master)
        assert r.orders.to_dict() == {"BBB": -2}
