"""Curve features (WP-1.3b) on synthetic chains only."""

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data.futures import curve_features as cf
from alpha_research.quant_data.futures.spec import get_spec
from tests.unit.futures_chain_fixtures import (
    cl_chain,
    es_chain,
    gc_chain,
    pit_views,
    truncate,
    write_lake,
)

CHAINS = {"ES": es_chain, "CL": cl_chain, "GC": gc_chain}


def _features(root: str, raw: pd.DataFrame) -> pd.DataFrame:
    return cf.curve_features(*pit_views(raw), get_spec(root))


def _settle(raw: pd.DataFrame, symbol: str, session: str) -> float:
    row = raw[(raw["raw_symbol"] == symbol) & (raw["session_date"] == session)]
    return float(row["settle"].iloc[0])


@pytest.mark.unit
def test_known_answer_cl():
    raw = cl_chain()
    row = _features("CL", raw).loc["2024-02-29"]
    assert (row["front"], row["next"], row["third"], row["far"]) == (
        "CLJ2024",
        "CLK2024",
        "CLM2024",
        "CLN2024",
    )
    assert (row["tenor_front"], row["tenor_next"], row["tenor_third"]) == (20, 53, 82)
    ln = {
        s: np.log(_settle(raw, s, "2024-02-29"))
        for s in ("CLJ4", "CLK4", "CLM4", "CLN4")
    }
    carry = (ln["CLJ4"] - ln["CLK4"]) * 365 / 33
    assert row["carry"] == pytest.approx(carry, abs=1e-12)
    assert row["slope"] == pytest.approx(
        (ln["CLJ4"] - ln["CLN4"]) * 365 / 92, abs=1e-12
    )
    behind = (ln["CLK4"] - ln["CLM4"]) * 365 / 29
    assert row["curvature"] == pytest.approx(carry - behind, abs=1e-12)
    assert row["serial_legs"] == 0
    # Backwardated fixture (each later month 35c cheaper): carry > 0.
    assert row["carry"] > 0


@pytest.mark.unit
def test_front_leaves_at_roll_deadline():
    feats = _features("CL", cl_chain())
    # CLJ4 expires 03-20; deadline two business days earlier (03-18).
    assert feats.loc["2024-03-14", "front"] == "CLJ2024"
    assert feats.loc["2024-03-18", "front"] == "CLK2024"


@pytest.mark.unit
def test_legs_come_from_one_session():
    """CLK4's 02-29 settle lands a day late: it is not paired with a 02-29 front."""
    raw = cl_chain()
    late = (raw["raw_symbol"] == "CLK4") & (raw["session_date"] == "2024-02-29")
    raw.loc[late, "settle_available_at"] = pd.Timestamp("2024-03-01 06:00", tz="UTC")
    row = _features("CL", raw).loc["2024-02-29"]
    assert (row["front"], row["next"]) == ("CLJ2024", "CLM2024")
    ln_j, ln_m = (np.log(_settle(raw, s, "2024-02-29")) for s in ("CLJ4", "CLM4"))
    assert row["carry"] == pytest.approx((ln_j - ln_m) * 365 / 62, abs=1e-12)


@pytest.mark.unit
class TestKnownIssues:
    def test_fut_ki_4_serial_month_never_front(self):
        feats = _features("GC", gc_chain())
        # GCH4 (serial, rank 0, OI 15) is the nearest contract until 03-26.
        assert not feats["front"].isin(["GCH2024", "GCK2024"]).any()
        row = feats.loc["2024-02-29"]
        assert (row["front"], row["next"], row["serial_legs"]) == (
            "GCJ2024",
            "GCM2024",
            0,
        )

    def test_serial_month_fills_a_short_chain_and_is_flagged(self):
        raw = gc_chain()
        raw = raw[
            raw["raw_symbol"] != "GCM4"
        ]  # depth-limited chain: no next active month
        row = _features("GC", raw).loc["2024-02-29"]
        assert (row["front"], row["next"], row["serial_legs"]) == (
            "GCJ2024",
            "GCK2024",
            1,
        )
        assert np.isfinite(row["carry"])

    def test_fut_ki_3_expiring_contract_never_on_the_curve(self):
        feats = _features("ES", es_chain())
        assert (
            not (feats.loc["2024-03-13":, ["front", "next"]] == "ESH2024").any().any()
        )
        # 2-deep chain: between ESH4's deadline and ESU4's listing there is one leg.
        assert np.isnan(feats.loc["2024-03-14", "carry"])
        assert feats.loc["2024-03-18", ["front", "next"]].tolist() == [
            "ESM2024",
            "ESU2024",
        ]
        assert feats["curvature"].isna().all()


@pytest.mark.unit
@pytest.mark.parametrize("root", sorted(CHAINS))
@pytest.mark.parametrize(
    "cut", ["2024-03-06", "2024-03-10", "2024-03-11", "2024-03-20", "2024-04-16"]
)
def test_truncation_invariance(root, cut):
    """Features at t are unchanged when every row available after t is removed."""
    prices, liquidity = pit_views(CHAINS[root]())
    full = cf.curve_features(prices, liquidity, get_spec(root))
    part = cf.curve_features(
        truncate(prices, cut), truncate(liquidity, cut), get_spec(root)
    )
    pd.testing.assert_frame_equal(part, full.loc[:cut])


@pytest.mark.unit
def test_rows_are_keyed_by_availability():
    feats = _features("ES", es_chain())
    # Friday 03-08's settles are only known on Sunday 03-10.
    assert feats.loc["2024-03-10", "reference_date"] == pd.Timestamp("2024-03-08")
    assert pd.Timestamp("2024-03-08") not in feats.index


@pytest.mark.unit
class TestRealisedRollYield:
    def _rolls(self):
        return pd.DataFrame(
            {
                "date": pd.to_datetime(
                    ["2020-01-02", "2020-04-01", "2020-07-01", "2021-03-01"]
                ),
                "from_settle": [np.nan, 50.0, 40.0, 60.0],
                "to_settle": [50.0, 52.0, 38.0, -1.0],
                "reason": ["start", "open_interest", "deadline", "open_interest"],
            }
        )

    def test_trailing_year_sum_of_log_gaps(self):
        dates = pd.date_range("2020-01-02", "2021-12-31", freq="D")
        ry = cf._realised_roll_yield(self._rolls(), dates)
        assert ry.loc[:"2020-12-31"].isna().all()  # first year: not enough history
        assert ry.loc["2021-01-02"] == pytest.approx(np.log(50 / 52) + np.log(40 / 38))
        # 2020-04-01 has left the window; the roll at a negative price adds nothing.
        assert ry.loc["2021-04-01"] == pytest.approx(np.log(40 / 38))
        assert ry.loc["2021-12-31"] == 0.0


@pytest.mark.unit
def test_reads_through_the_lake(tmp_path):
    settings = write_lake(tmp_path, "CL", cl_chain())
    got = cf.futures_curve("CL", "2024-01-01", "2024-12-31", settings=settings)
    pd.testing.assert_frame_equal(got, _features("CL", cl_chain()))
    assert list(got.columns) == cf.COLUMNS
