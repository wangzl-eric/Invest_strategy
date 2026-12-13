"""Continuous futures series + roll table (WP-1.3a) on synthetic chains only."""

from dataclasses import replace
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data.futures.continuous import (
    ROLL_REASONS,
    build_continuous,
    by_session,
    continuous,
    contract_table,
    label_contracts,
)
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


def _build(root: str, raw: pd.DataFrame, spec=None):
    prices, liquidity = pit_views(raw)
    return build_continuous(prices, liquidity, spec or get_spec(root))


def _session_settles(raw: pd.DataFrame) -> pd.Series:
    return label_contracts(raw.dropna(subset=["settle"])).set_index(
        ["contract", "session_date"]
    )["settle"]


def assert_roll_invariants(result, raw: pd.DataFrame, spec) -> None:
    rolls, series = result.rolls, result.series
    table = contract_table(
        label_contracts(pit_views(raw)[0].dropna(subset=["settle"])), spec
    )
    assert rolls["reason"].iloc[0] == "start" and pd.isna(
        rolls["from_contract"].iloc[0]
    )
    assert set(rolls["reason"]) <= set(ROLL_REASONS)
    assert rolls["date"].is_monotonic_increasing and rolls["date"].is_unique
    # A chain: each roll leaves the contract the previous one entered, always forward in expiry.
    assert (
        rolls["from_contract"].iloc[1:].to_numpy()
        == rolls["to_contract"].iloc[:-1].to_numpy()
    ).all()
    assert table.loc[rolls["to_contract"], "expiry"].is_monotonic_increasing
    switches = rolls.iloc[1:]
    # Never held on (or after) its last trading session.
    assert (
        switches["reference_date"].to_numpy()
        < table.loc[switches["from_contract"], "expiry"].to_numpy()
    ).all()
    held_expiry = table.loc[series["contract"], "expiry"].to_numpy()
    assert (series["reference_date"].to_numpy() < held_expiry).all()
    # Only active months, unless forced out at expiry with no active successor.
    voluntary = rolls[rolls["reason"] != "expiry"]
    assert table.loc[voluntary["to_contract"], "active"].all()
    # Both legs priced at the same session's settle.
    px = _session_settles(raw)
    for leg in ("from", "to"):
        keys = zip(switches[f"{leg}_contract"], switches["reference_date"])
        assert (switches[f"{leg}_settle"].to_numpy() == [px[k] for k in keys]).all()
    crossed = switches[switches["reason"].isin(["open_interest", "volume"])]
    assert (crossed["to_trigger"] > crossed["from_trigger"]).all()
    # The series holds the latest roll's contract.
    held = rolls.set_index("date")["to_contract"].reindex(series.index).ffill()
    assert (held == series["contract"]).all()
    assert not series[["unadjusted", "panama", "ratio"]].isna().any().any()


@pytest.mark.unit
@pytest.mark.parametrize("root", sorted(CHAINS))
def test_roll_table_invariants(root):
    raw = CHAINS[root]()
    assert_roll_invariants(_build(root, raw), raw, get_spec(root))


@pytest.mark.unit
@pytest.mark.parametrize("root", ["ES", "CL"])
def test_dollar_exact_reconciliation(root):
    """Continuous P&L == Σ held-contract settle changes × multiplier, across rolls."""
    raw, spec = CHAINS[root](), get_spec(root)
    result = _build(root, raw)
    rolls, series = result.rolls, result.series
    assert len(rolls) >= 2, "fixture must roll at least once"
    px = _session_settles(raw)

    bounds = list(rolls["reference_date"]) + [series["reference_date"].iloc[-1]]
    held_pnl = sum(
        Decimal(str(px[(c, b)])) - Decimal(str(px[(c, a)]))
        for c, a, b in zip(rolls["to_contract"], bounds[:-1], bounds[1:])
    ) * Decimal(str(spec.multiplier))
    panama_pnl = series["panama"].diff().sum() * spec.multiplier
    assert round(panama_pnl, 2) == float(round(held_pnl, 2))

    # Row by row: Panama differences and ratio returns are the held contract's own.
    prev = series.shift(1).iloc[1:]
    held = [
        px[(c, r)] - px[(c, r0)]
        for c, r, r0 in zip(
            prev["contract"], series["reference_date"].iloc[1:], prev["reference_date"]
        )
    ]
    np.testing.assert_allclose(series["panama"].diff().iloc[1:], held, atol=1e-9)
    base = [px[(c, r0)] for c, r0 in zip(prev["contract"], prev["reference_date"])]
    np.testing.assert_allclose(
        series["ratio"].pct_change().iloc[1:], np.divide(held, base), atol=1e-12
    )
    # The latest segment is never adjusted.
    last = series.index >= rolls["date"].iloc[-1]
    np.testing.assert_array_equal(
        series.loc[last, "panama"], series.loc[last, "unadjusted"]
    )


@pytest.mark.unit
class TestPointInTime:
    def test_roll_waits_for_open_interest_to_publish(self):
        """OI crosses on session Fri 03-08 but publishes Mon 03-11: roll 03-11, not before."""
        result = _build("ES", es_chain())
        roll = result.rolls.iloc[1]
        assert (roll["date"], roll["reason"]) == (
            pd.Timestamp("2024-03-11"),
            "open_interest",
        )
        assert (roll["from_contract"], roll["to_contract"]) == ("ESH2024", "ESM2024")
        assert roll["to_trigger"] == 1_300_000 and roll["from_trigger"] == 1_100_000
        # Friday's settle is only known on Sunday, and the position is still the old one.
        assert result.series.loc["2024-03-10", "reference_date"] == pd.Timestamp(
            "2024-03-08"
        )
        assert result.series.loc["2024-03-10", "contract"] == "ESH2024"

    def test_roll_gap_measured_within_one_session(self):
        """ESH4's 03-11 settle lands a day late: no roll on a stale leg, roll on 03-12."""
        raw = es_chain()
        late = (raw["raw_symbol"] == "ESH4") & (raw["session_date"] == "2024-03-11")
        raw.loc[late, "settle_available_at"] = pd.Timestamp(
            "2024-03-12 06:00", tz="UTC"
        )
        result = _build("ES", raw)
        assert result.rolls["date"].iloc[1] == pd.Timestamp("2024-03-12")
        assert_roll_invariants(result, raw, get_spec("ES"))

    @pytest.mark.parametrize("root", sorted(CHAINS))
    @pytest.mark.parametrize(
        "cut", ["2024-03-06", "2024-03-10", "2024-03-11", "2024-03-20", "2024-04-16"]
    )
    def test_truncation_invariance(self, root, cut):
        raw = CHAINS[root]()
        prices, liquidity = pit_views(raw)
        full = build_continuous(prices, liquidity, get_spec(root))
        part = build_continuous(
            truncate(prices, cut), truncate(liquidity, cut), get_spec(root)
        )
        if part.series.empty:
            pytest.skip("fixture ends before the cut")
        stable = ["reference_date", "contract", "unadjusted"]
        pd.testing.assert_frame_equal(
            part.series[stable], full.series.loc[:cut, stable]
        )
        pd.testing.assert_frame_equal(
            part.rolls, full.rolls[full.rolls["date"] <= cut].reset_index(drop=True)
        )
        # Back-adjusted levels move with later rolls; their changes / returns do not.
        pd.testing.assert_series_equal(
            part.series["panama"].diff(), full.series["panama"].diff().loc[:cut]
        )
        pd.testing.assert_series_equal(
            part.series["ratio"].pct_change(),
            full.series["ratio"].pct_change().loc[:cut],
        )


@pytest.mark.unit
class TestBySession:
    """One row per session, dated on the session, not on the day its settle came out (G111)."""

    @pytest.mark.parametrize("root", sorted(CHAINS))
    def test_every_settle_sits_on_its_own_session(self, root):
        raw = CHAINS[root]()
        cs = _build(root, raw)
        assert (cs.series.index.dayofweek == 6).any()  # as built: Friday's on Sunday
        s = by_session(cs).series
        assert s.index.is_unique and (s.index.dayofweek < 5).all()
        keys = pd.MultiIndex.from_arrays([s["contract"], s.index])
        np.testing.assert_array_equal(s["unadjusted"], _session_settles(raw).loc[keys])
        wait = (s["available"] - s.index).dt.days
        assert set(wait[s.index.dayofweek == 4]) == {2}
        assert set(wait[s.index.dayofweek != 4]) == {0}

    def test_a_repeated_session_goes_and_no_money_moves(self):
        """ESH4's 03-11 settle lands a day late, so the 03-11 row still shows session 03-08."""
        raw = es_chain()
        late = (raw["raw_symbol"] == "ESH4") & (raw["session_date"] == "2024-03-11")
        raw.loc[late, "settle_available_at"] = pd.Timestamp(
            "2024-03-12 06:00", tz="UTC"
        )
        cs = _build("ES", raw)
        assert cs.series.loc["2024-03-11", "reference_date"] == pd.Timestamp(
            "2024-03-08"
        )
        s = by_session(cs).series
        assert s.loc["2024-03-08", "available"] == pd.Timestamp("2024-03-10")
        assert pd.Timestamp("2024-03-11") not in s.index
        was = cs.series["panama"].diff()
        assert was.loc["2024-03-11"] == 0.0
        np.testing.assert_array_equal(
            s["panama"].diff(), was[was.index != pd.Timestamp("2024-03-11")]
        )

    def test_a_roll_is_dated_on_the_session_whose_settles_it_uses(self):
        cs = _build("CL", cl_chain())
        v = by_session(cs)
        assert cs.rolls["date"].iloc[1] == pd.Timestamp("2024-02-04")  # a Sunday
        assert v.rolls["date"].iloc[1] == pd.Timestamp("2024-02-02")
        assert v.rolls["date"].isin(v.series.index).all()
        pd.testing.assert_frame_equal(
            v.rolls.drop(columns="date"), cs.rolls.drop(columns="date")
        )

    def test_a_roll_on_the_second_copy_of_a_session_keeps_the_new_contract(self):
        """The next return divides by the settle of the contract held overnight: the new one's."""
        cs = _build("CL", cl_chain())
        roll = cs.rolls.iloc[1]
        before = cs.series.loc[[roll["date"]]].assign(
            contract=roll["from_contract"], unadjusted=roll["from_settle"]
        )
        before.index = before.index - pd.Timedelta(days=1)
        twice = replace(cs, series=pd.concat([cs.series, before]).sort_index())
        got, want = (
            by_session(x).series.drop(columns="available") for x in (twice, cs)
        )
        pd.testing.assert_frame_equal(got, want)

    def test_twice_is_once_and_two_rolls_in_a_session_are_refused(self):
        cs = _build("CL", cl_chain())
        v = by_session(cs)
        assert by_session(v) is v and "available" not in cs.series.columns
        twice = pd.concat([cs.rolls, cs.rolls.tail(1)], ignore_index=True)
        with pytest.raises(ValueError, match="two rolls within one session"):
            by_session(replace(cs, rolls=twice))


@pytest.mark.unit
class TestKnownIssues:
    def test_fut_ki_3_rolls_before_expiry_day_nan_settle(self):
        raw = es_chain()
        assert (
            raw.loc[
                (raw["raw_symbol"] == "ESH4") & (raw["session_date"] == "2024-03-15"),
                "settle",
            ]
            .isna()
            .all()
        )
        result = _build("ES", raw)
        assert not result.series["unadjusted"].isna().any()
        expiry_day = result.series[result.series["reference_date"] == "2024-03-15"]
        assert (expiry_day["contract"] == "ESM2024").all()

    def test_deadline_fallback_without_crossover(self):
        result = _build("ES", es_chain(crossover=False))
        roll = result.rolls.iloc[1]
        # ES: 2 business days before the 03-15 expiry.
        assert (roll["date"], roll["reason"], roll["to_contract"]) == (
            pd.Timestamp("2024-03-13"),
            "deadline",
            "ESM2024",
        )

    def test_forced_out_at_expiry_without_active_successor(self):
        spec = replace(
            get_spec("ES"), active_months="HU"
        )  # ESM4 serial, ESU4 not yet listed
        raw = es_chain()
        result = _build("ES", raw, spec)
        roll = result.rolls.iloc[1]
        assert (roll["date"], roll["reason"], roll["to_contract"]) == (
            pd.Timestamp("2024-03-14"),
            "expiry",
            "ESM2024",
        )
        assert_roll_invariants(result, raw, spec)

    def test_fut_ki_4_serial_months_never_held(self):
        """GCH4 sits at rank 0 with OI 15 and GCK4 spikes above GCJ4: hold J then M only."""
        result = _build("GC", gc_chain())
        assert set(result.series["contract"]) == {"GCJ2024", "GCM2024"}
        assert list(result.rolls["to_contract"]) == ["GCJ2024", "GCM2024"]
        assert result.rolls["date"].iloc[1] == pd.Timestamp("2024-03-07")

    def test_data_start_trims_pre_launch_sessions(self):
        spec = replace(get_spec("ES"), data_start=pd.Timestamp("2024-03-01"))
        result = _build("ES", es_chain(), spec)
        assert result.series["reference_date"].min() == pd.Timestamp("2024-03-01")


@pytest.mark.unit
def test_empty_chain_is_an_error():
    prices, liquidity = pit_views(es_chain())
    with pytest.raises(ValueError, match="no settles"):
        build_continuous(prices.iloc[:0], liquidity, get_spec("ES"))


@pytest.mark.unit
def test_reads_through_the_lake(tmp_path):
    """End to end: get_futures_chain(pit=True) on a fixture lake, both anchors."""
    settings = write_lake(tmp_path, "ES", es_chain())
    result = continuous("ES", "2024-01-01", "2024-12-31", settings=settings)
    expected = _build("ES", es_chain())
    pd.testing.assert_frame_equal(result.rolls, expected.rolls)
    pd.testing.assert_frame_equal(result.series, expected.series)
