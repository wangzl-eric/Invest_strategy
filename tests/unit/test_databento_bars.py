"""1-minute futures bars: trade-date rule, contract identities, anomalies."""

import pandas as pd

from alpha_research.quant_data.connectors.databento_bars import (
    BAR_COLUMNS,
    build_bars_with_anomalies,
    trade_date,
)
from alpha_research.quant_data.connectors.databento_futures import identity_versions


def _ts(s):
    return pd.Timestamp(s, tz="UTC")


def test_trade_date_follows_the_17h_chicago_open():
    ts = pd.Series(
        [
            _ts("2026-09-27 22:00"),  # Sun 17:00 CDT -> Monday 09-28
            _ts("2026-09-25 19:59"),  # Fri 14:59 CDT -> Friday 09-25
            _ts("2026-09-24 21:59"),  # Thu 16:59 CDT -> Thursday (last minute)
            _ts("2026-09-24 22:00"),  # Thu 17:00 CDT -> Friday
            _ts("2026-09-24 00:00"),  # Wed 19:00 CDT, grains reopen -> Thursday
            _ts("2026-01-12 23:00"),  # Mon 17:00 CST (winter) -> Tuesday
        ]
    )
    got = trade_date(ts).dt.strftime("%Y-%m-%d").tolist()
    assert got == [
        "2026-09-28",
        "2026-09-25",
        "2026-09-24",
        "2026-09-25",
        "2026-09-24",
        "2026-01-13",
    ]


def _defs():
    rows = [
        # id 7 recycled: CLX6 until 2026-10-20, then (first received 10-22) GCZ6
        ("2026-01-02", 7, "F", "CL", "CLX6", "2026-10-20 18:30"),
        ("2026-10-22", 7, "F", "GC", "GCZ6", "2026-12-29 18:30"),
        ("2026-01-02", 8, "S", "CL", "CLX6-CLZ6", "2026-10-20 18:30"),  # spread
    ]
    d = pd.DataFrame(
        rows,
        columns=[
            "ts_recv",
            "instrument_id",
            "instrument_class",
            "asset",
            "raw_symbol",
            "expiration",
        ],
    )
    d["ts_recv"] = pd.to_datetime(d["ts_recv"], utc=True)
    d["expiration"] = pd.to_datetime(d["expiration"], utc=True)
    return identity_versions(d.set_index("ts_recv"))


def _bars(rows):
    b = pd.DataFrame(
        rows,
        columns=["ts_event", "instrument_id", "open", "high", "low", "close", "volume"],
    )
    b["ts_event"] = pd.to_datetime(b["ts_event"], utc=True)
    return b.set_index("ts_event")


def test_bars_are_keyed_to_the_contract_holding_the_id():
    bars = _bars(
        [
            ("2026-10-19 14:00", 7, 70.0, 70.2, 69.9, 70.1, 120),  # CLX6
            (
                "2026-10-26 14:00",
                7,
                2500.0,
                2501.0,
                2499.5,
                2500.5,
                40,
            ),  # GCZ6 after recycling
            ("2026-10-19 14:00", 8, 0.10, 0.12, 0.10, 0.11, 5),  # spread: dropped
        ]
    )
    out, anom = build_bars_with_anomalies(bars, _defs())
    assert list(out.columns) == list(BAR_COLUMNS)
    got = out.set_index("trade_date")[["root", "raw_symbol", "close"]]
    assert got.loc[pd.Timestamp("2026-10-19")].tolist() == ["CL", "CLX6", 70.1]
    assert got.loc[pd.Timestamp("2026-10-26")].tolist() == ["GC", "GCZ6", 2500.5]
    assert len(out) == 2 and anom.empty


def test_weekend_trade_date_and_conflicting_duplicates_are_logged():
    bars = _bars(
        [
            (
                "2026-09-26 15:00",
                7,
                70.0,
                70.0,
                70.0,
                70.0,
                1,
            ),  # Saturday 10:00 CDT -> Saturday
            ("2026-09-28 14:00", 7, 70.0, 70.2, 69.9, 70.1, 10),
            (
                "2026-09-28 14:00",
                7,
                70.0,
                70.2,
                69.9,
                70.1,
                10,
            ),  # identical repeat: silently merged
            ("2026-09-28 14:01", 7, 70.1, 70.3, 70.0, 70.2, 12),
            (
                "2026-09-28 14:01",
                7,
                70.1,
                70.4,
                70.0,
                70.3,
                13,
            ),  # same minute, different values
        ]
    )
    out, anom = build_bars_with_anomalies(bars, _defs())
    assert sorted(anom["kind"]) == ["duplicate_bar", "weekend_session"]
    assert len(out) == 2 and out["close"].tolist() == [70.1, 70.2]


def test_negative_prices_are_kept():
    """CLK0 traded below zero on 2020-04-20 (low -40.32)."""
    bars = _bars([("2026-10-19 18:00", 7, -37.0, -36.0, -40.32, -37.6, 900)])
    out, _ = build_bars_with_anomalies(bars, _defs())
    assert out["low"].iloc[0] == -40.32


def test_holiday_trading_rolls_to_the_next_session():
    """MLK Day 2026-01-19: Globex trades an abbreviated session, trade date = Tuesday."""
    from alpha_research.quant_data.connectors.databento_bars import roll_to_sessions

    sessions = pd.to_datetime(["2026-01-16", "2026-01-20", "2026-01-21"])
    d = pd.Series(
        pd.to_datetime(["2026-01-16", "2026-01-19", "2026-01-20", "2026-02-27"])
    )
    assert roll_to_sessions(d, sessions).dt.strftime("%m-%d").tolist() == [
        "01-16",
        "01-20",
        "01-20",
        "02-27",
    ]


def test_build_applies_the_session_roll_per_root():
    bars = _bars(
        [("2026-01-19 15:00", 7, 70.0, 70.2, 69.9, 70.1, 50)]
    )  # Mon 09:00 CST, MLK Day
    d = _defs()
    out, _ = build_bars_with_anomalies(
        bars, d, {"CL": pd.to_datetime(["2026-01-16", "2026-01-20"])}
    )
    assert out["trade_date"].tolist() == [pd.Timestamp("2026-01-20")]
