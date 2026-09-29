"""Offline unit tests for the Databento options-chain connector.

The record-hygiene rules are shared with the futures connector (tested there);
these tests lock in the option-specific shaping: calls/puts only, contract terms
joined, expired options dropped, anomalies passed through.
"""

from __future__ import annotations

import pandas as pd

from alpha_research.quant_data.connectors.databento_options import (
    OPTION_CHAIN_COLUMNS,
    build_option_chain_with_anomalies,
    reduce_definitions,
    reduce_statistics,
)


def _ts(s: str) -> pd.Timestamp:
    return pd.Timestamp(s, tz="UTC")


def _stats(rows) -> pd.DataFrame:
    cols = [
        "ts_recv",
        "instrument_id",
        "ts_ref",
        "stat_type",
        "price",
        "quantity",
        "stat_flags",
        "update_action",
    ]
    return pd.DataFrame(rows, columns=cols).set_index("ts_recv")


def _defs() -> pd.DataFrame:
    rows = [
        # ts_recv, id, raw, asset, underlying, underlying_id, class, strike, expiration
        (
            "2026-09-24",
            10,
            "ESZ6 C9000",
            "ES",
            "ESZ6",
            1,
            "C",
            9000.0,
            "2026-12-18 14:30",
        ),
        (
            "2026-09-24",
            11,
            "ESZ6 P9000",
            "ES",
            "ESZ6",
            1,
            "P",
            9000.0,
            "2026-12-18 14:30",
        ),
        (
            "2026-09-24",
            12,
            "ESU6 P6000",
            "ES",
            "ESU6",
            2,
            "P",
            6000.0,
            "2026-09-18 13:30",
        ),  # expired
        (
            "2026-09-24",
            13,
            "ESZ6-ESH7",
            "ES",
            "",
            0,
            "T",
            0.0,
            "2026-12-18 14:30",
        ),  # calendar spread
    ]
    df = pd.DataFrame(
        rows,
        columns=[
            "ts_recv",
            "instrument_id",
            "raw_symbol",
            "asset",
            "underlying",
            "underlying_id",
            "instrument_class",
            "strike_price",
            "expiration",
        ],
    )
    df["ts_recv"] = pd.to_datetime(df["ts_recv"], utc=True)
    df["expiration"] = pd.to_datetime(df["expiration"], utc=True)
    return df.set_index("ts_recv")


def _settle(iid, price, day="2026-09-24", flags=3, recv="2026-09-24 23:00"):
    return (_ts(recv), iid, _ts(day), 3, price, 0, flags, 1)


def test_shapes_calls_and_puts_with_terms():
    stats = _stats([_settle(10, 55.25), _settle(11, 2240.0), _settle(13, 1.5)])
    chain, anom = build_option_chain_with_anomalies(stats, _defs())
    assert list(chain.columns) == list(OPTION_CHAIN_COLUMNS)
    assert set(chain["option_type"]) == {"C", "P"}
    call = chain[chain["option_type"] == "C"].iloc[0]
    assert (
        call["underlying"] == "ESZ6"
        and call["strike"] == 9000.0
        and call["settle"] == 55.25
    )
    assert 13 not in chain["instrument_id"].tolist()  # spreads excluded
    assert anom.empty


def test_expired_options_dropped():
    stats = _stats([_settle(12, 0.05), _settle(10, 55.25)])
    chain, _ = build_option_chain_with_anomalies(stats, _defs())
    assert 12 not in chain["instrument_id"].tolist()


def test_hygiene_anomalies_pass_through():
    stats = _stats(
        [
            _settle(10, 55.00, day="2026-09-23", recv="2026-09-23 23:00"),
            _settle(10, 55.25, day="2026-09-24", flags=2, recv="2026-09-24 18:30"),
            _settle(
                10, 55.25, day="2026-09-23", recv="2026-09-24 21:43"
            ),  # mislabelled final
        ]
    )
    chain, anom = build_option_chain_with_anomalies(stats, _defs())
    by_day = chain.set_index("session_date")["settle"]
    assert by_day[pd.Timestamp("2026-09-23")] == 55.00
    assert anom["kind"].tolist() == ["ts_ref_regression"]


def test_reducers_keep_only_needed_rows_and_columns():
    stats = _stats(
        [
            _settle(10, 55.25),
            (_ts("2026-09-24 20:00"), 10, _ts("2026-09-24"), 7, 55.0, 0, 0, 1),
        ]
    )
    assert reduce_statistics(stats)["stat_type"].tolist() == [3]
    d = reduce_definitions(_defs())
    # all classes kept on purpose: a recycled id's spread periods must resolve to their own identity
    assert set(d["instrument_class"]) == {"C", "P", "T"}


def test_recycled_instrument_id_keeps_each_identity_in_its_own_interval():
    """Real pattern (E1D.OPT 2026): id 42993174 = E1DN6 P6940 until 07-02, then E1DV6 P7475 from 08-21."""
    defs = pd.DataFrame(
        {
            "ts_recv": pd.to_datetime(
                ["2026-06-02 23:08", "2026-08-25 21:53"], utc=True
            ),
            "instrument_id": [42993174, 42993174],
            "raw_symbol": ["E1DN6 P6940", "E1DV6 P7475"],
            "asset": ["E1D", "E1D"],
            "underlying": ["ESU6", "ESZ6"],
            "underlying_id": [1, 2],
            "instrument_class": ["P", "P"],
            "strike_price": [6940.0, 7475.0],
            "expiration": pd.to_datetime(
                ["2026-07-02 20:00", "2026-10-01 20:00"], utc=True
            ),
            "activation": pd.to_datetime(
                ["2026-05-22 20:00", "2026-08-21 20:00"], utc=True
            ),
        }
    ).set_index("ts_recv")
    stats = _stats(
        [
            _settle(42993174, 12.50, day="2026-06-03", recv="2026-06-03 21:00"),
            _settle(42993174, 30.00, day="2026-08-26", recv="2026-08-26 21:00"),
            _settle(
                42993174, 99.00, day="2026-07-20", recv="2026-07-20 21:00"
            ),  # between identities
        ]
    )
    chain, anom = build_option_chain_with_anomalies(stats, defs)
    got = chain.set_index("session_date")[["raw_symbol", "strike", "settle"]]
    assert got.loc[pd.Timestamp("2026-06-03")].tolist() == [
        "E1DN6 P6940",
        6940.0,
        12.50,
    ]
    assert got.loc[pd.Timestamp("2026-08-26")].tolist() == [
        "E1DV6 P7475",
        7475.0,
        30.00,
    ]
    assert pd.Timestamp("2026-07-20") not in got.index
    assert anom["kind"].tolist() == ["unmapped_instrument"]


def test_listing_placeholder_theoretical_settle_loses_to_actual():
    """Real pattern (E1DN6 C4550, 2026-06-10): 0.00 flags=1 (final, theoretical) 32 s after listing."""
    stats = _stats(
        [
            _settle(10, 0.00, day="2026-06-10", flags=1, recv="2026-06-10 13:04"),
            _settle(10, 2782.75, day="2026-06-10", flags=2, recv="2026-06-10 20:26"),
            _settle(10, 2782.75, day="2026-06-10", flags=3, recv="2026-06-10 23:02"),
            _settle(
                11, 1.15, day="2026-06-10", flags=1, recv="2026-06-10 13:04"
            ),  # only a placeholder exists
        ]
    )
    chain, anom = build_option_chain_with_anomalies(stats, _defs())
    by_id = chain.set_index("instrument_id")
    assert by_id.loc[10, "settle"] == 2782.75
    assert not bool(by_id.loc[10, "settle_conflict"]) and not bool(
        by_id.loc[10, "settle_theoretical"]
    )
    assert 11 not in by_id.index  # a theoretical placeholder is never a price
    # id 10's morning placeholder is superseded later that day -> carry;
    # id 11 has nothing after its placeholder -> theoretical_only (settle NaN)
    assert set(anom["kind"]) == {"prior_settle_carry", "theoretical_only"}


def test_intraday_theoretical_placeholder_is_nan():
    """Strikes added intraday get a 0.00 theoretical settle after the settlement window."""
    stats = _stats(
        [_settle(11, 0.00, day="2026-06-10", flags=1, recv="2026-06-10 21:58")]
    )
    chain, anom = build_option_chain_with_anomalies(stats, _defs())
    assert chain.empty
    assert anom["kind"].tolist() == ["theoretical_only"]


def test_prior_settle_carry_is_not_a_conflict():
    """Real pattern (E1DQ6 C2100): the previous settle re-published at ~23:00 UTC under the next date."""
    stats = _stats(
        [
            _settle(10, 5449.5, day="2026-07-01", flags=1, recv="2026-06-30 23:08"),
            _settle(10, 5418.0, day="2026-07-01", flags=2, recv="2026-07-01 20:17"),
            _settle(10, 5418.0, day="2026-07-01", flags=3, recv="2026-07-01 23:03"),
        ]
    )
    chain, anom = build_option_chain_with_anomalies(stats, _defs())
    row = chain.iloc[0]
    assert row["settle"] == 5418.0 and not bool(row["settle_conflict"])
    assert anom["kind"].tolist() == ["prior_settle_carry"]


def test_renamed_symbol_with_same_interval_is_one_identity():
    """Real pattern (ES options 2010): id 207 = 'EZH1 C0670' then 'ESH1 C0670', same listing and expiry."""
    defs = pd.DataFrame(
        {
            "ts_recv": pd.to_datetime(["2010-12-21", "2011-01-05"], utc=True),
            "instrument_id": [207, 207],
            "raw_symbol": ["EZH1 C0670", "ESH1 C0670"],
            "asset": ["ES", "ES"],
            "underlying": ["ESH1", "ESH1"],
            "underlying_id": [1, 1],
            "instrument_class": ["C", "C"],
            "strike_price": [670.0, 670.0],
            "expiration": pd.to_datetime(
                ["2011-03-18 13:30", "2011-03-18 13:30"], utc=True
            ),
            "activation": pd.to_datetime(
                ["2010-12-20 21:25", "2010-12-20 21:25"], utc=True
            ),
        }
    ).set_index("ts_recv")
    stats = _stats([_settle(207, 590.0, day="2011-01-10", recv="2011-01-10 22:00")])
    chain, anom = build_option_chain_with_anomalies(stats, defs)
    assert chain["raw_symbol"].tolist() == ["ESH1 C0670"] and chain[
        "settle"
    ].tolist() == [590.0]
    assert anom.empty


def test_call_and_put_both_zero_are_placeholders():
    """Real pattern (ES options 2011-09-16): strike-250 call and put both 0.00, future at 1211."""
    stats = _stats(
        [_settle(10, 0.0), _settle(11, 0.0)]
    )  # ESZ6 C9000 / P9000, same strike
    chain, anom = build_option_chain_with_anomalies(stats, _defs())
    assert chain.empty
    assert anom["kind"].tolist() == ["zero_pair_placeholder", "zero_pair_placeholder"]


def test_single_zero_far_otm_is_kept():
    stats = _stats(
        [_settle(10, 0.0), _settle(11, 2240.0)]
    )  # worthless call, deep ITM put
    chain, anom = build_option_chain_with_anomalies(stats, _defs())
    assert sorted(chain["settle"].tolist()) == [0.0, 2240.0] and anom.empty
