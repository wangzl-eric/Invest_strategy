"""Golden tests of the ICE daily-bar clean layer (DATA-4, G77): one per anomaly kind seen in the raw pull.

The fixtures under tests/fixtures/databento/ice/ are raw records cut from the 2026-12-07 pull (ohlcv-1d bars as
read from the DBN files, and the definitions of the same instruments), unchanged.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data.pipelines import ingest_ice_bars as m

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "databento" / "ice"


def _load(name: str):
    bars = pd.read_csv(FIX / f"{name}_bars.csv", parse_dates=["ts_event"])
    defs = pd.read_csv(FIX / f"{name}_defs.csv", parse_dates=["ts_event", "expiration"])
    return m.clean_bars(bars, defs)


def _row(clean, date, root, rank):
    r = clean[
        (clean["date"] == pd.Timestamp(date))
        & (clean["root"] == root)
        & (clean["rank"] == rank)
    ]
    assert len(r) == 1, r
    return r.iloc[0]


def test_off_market_publisher_rows_are_dropped_and_logged():
    clean, an = _load("ice_cc_serial_offmarket_20230301")
    off = an[an["kind"] == "off_market_trades"]
    assert set(off["publisher_id"]) == {98}
    assert set(clean["publisher_id"]) == {97}
    # 2023-03-03: the exchange bar of the May contract is kept, the off-market one (604 lots) is not
    row = _row(clean, "2023-03-03", "CC", 2)
    assert row["volume"] == 21934 and row["close"] == 2760.0


def test_ranks_carry_month_code_and_point_in_time_definition():
    clean, _ = _load("ice_cc_serial_offmarket_20230301")
    # on 2023-03-01 the March contract sits at rank 1 (the serial April, expiring 3 March, is rank 0)
    row = _row(clean, "2023-03-01", "CC", 1)
    assert row["raw_symbol"].startswith("CC") and row["month_code"] == "H"
    assert row["expiration"] == pd.Timestamp("2023-03-16")
    assert _row(clean, "2023-03-03", "CC", 2)["month_code"] == "K"


def test_weekend_bars_are_dropped_and_logged():
    clean, an = _load("ice_g_weekend_20230305")
    wk = an[an["kind"] == "weekend_bar"]
    assert len(wk) == 3 and set(wk["date"].dt.day_of_week) == {6}
    assert (clean["date"].dt.day_of_week < 5).all()


def test_zero_price_field_is_nulled_not_dropped():
    clean, an = _load("ice_sb_zero_price_20220518")
    assert (an["kind"] == "zero_price_field").sum() == 1
    row = _row(clean, "2022-05-18", "SB", 0)
    assert np.isnan(row["close"]) and np.isnan(row["low"])
    assert row["open"] == 19.90 and row["high"] == 20.13
    assert "zero_price_field" in row["flags"]


def test_price_scale_day_is_nulled_and_never_rescaled():
    clean, an = _load("ice_mfs_price_scale_20210813")
    sc = an[an["kind"] == "price_scale"]
    assert list(sc["close"]) == [237.49]
    row = _row(clean, "2021-08-13", "MFS", 0)
    assert row[m.PRICES].isna().all() and row["volume"] == 15997
    # the neighbours are untouched and no 10x jump is left in the series
    assert _row(clean, "2021-08-16", "MFS", 0)["close"] == 2362.8
    assert (an["kind"] == "price_jump").sum() == 0


def test_price_jump_is_flagged_and_kept():
    clean, an = _load("ice_ct_price_jump_20220624")
    jumps = an[an["kind"] == "price_jump"]
    assert list(jumps["date"]) == [pd.Timestamp("2022-06-24")]
    row = _row(clean, "2022-06-24", "CT", 0)
    assert row["close"] == 100.0 and "price_jump" in row["flags"]


def test_unknown_publisher_is_refused():
    bars = pd.read_csv(
        FIX / "ice_sb_zero_price_20220518_bars.csv", parse_dates=["ts_event"]
    )
    defs = pd.read_csv(
        FIX / "ice_sb_zero_price_20220518_defs.csv",
        parse_dates=["ts_event", "expiration"],
    )
    bars.loc[0, "publisher_id"] = 1
    with pytest.raises(ValueError, match="publisher ids with no rule"):
        m.clean_bars(bars, defs)


def test_cycle_rule_reads_volume_share():
    bars = pd.DataFrame(
        {"root": ["X"] * 3, "month_code": ["H", "J", "K"], "volume": [5000, 10, 4990]}
    )
    assert m.cycles(bars) == {"X": ["H", "K"]}


def test_volume_ranks_pair_the_traded_months_calendar_ranks_miss():
    # KC 2023-02-27..03-01: the calendar ranks hold one traded contract (March, c.1; c.0 and c.2 did not
    # trade), the volume ranks hold May and July
    clean, an = _load("ice_kc_volume_rank_20230227")
    assert set(clean["roll"]) == {"c", "v"}
    assert not clean.duplicated(["date", "root", "roll", "rank"]).any()
    assert (an["kind"] == "off_market_trades").sum() == 8
    v0 = clean[(clean["roll"] == "v") & (clean["rank"] == 0)]
    v1 = clean[(clean["roll"] == "v") & (clean["rank"] == 1)]
    assert set(v0["month_code"]) == {"K"} and set(v1["month_code"]) == {"N"}
    cov = m.coverage(clean)["KC"]
    assert (
        cov["carry_ready_days"] == 3 and cov["carry_ready_share_calendar_only"] == 0.0
    )
    assert cov["rolls"] == ["c", "v"]


def _with_copy_in_other_family(close_delta: float):
    bars = pd.read_csv(
        FIX / "ice_kc_volume_rank_20230227_bars.csv", parse_dates=["ts_event"]
    )
    defs = pd.read_csv(
        FIX / "ice_kc_volume_rank_20230227_defs.csv",
        parse_dates=["ts_event", "expiration"],
    )
    row = bars[(bars["symbol"] == "KC.v.0") & (bars["publisher_id"] == 97)].iloc[[-1]]
    row = row.assign(symbol="KC.c.2", close=row["close"] + close_delta)
    return m.clean_bars(pd.concat([bars, row], ignore_index=True), defs)


def test_same_bar_in_both_families_must_agree():
    clean, an = _with_copy_in_other_family(0.0)
    assert (an["kind"] == "pull_disagreement").sum() == 0
    assert clean.duplicated(["instrument_id", "date"]).sum() == 1

    clean, an = _with_copy_in_other_family(0.05)
    bad = an[an["kind"] == "pull_disagreement"]
    assert len(bad) == 2 and set(bad["symbol"]) == {"KC.v.0", "KC.c.2"}
    assert clean["flags"].str.contains("pull_disagreement").sum() == 2
