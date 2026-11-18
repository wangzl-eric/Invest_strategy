"""SOP L5.6 (yfinance ETF lake vs IBKR): fake IBKR frames, no network, no broker."""

from __future__ import annotations

import asyncio
import socket

import exchange_calendars as xcals
import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data import verify_etf
from alpha_research.quant_data import verify_etf_ibkr as x
from alpha_research.quant_data.connectors import yfinance_etf as yfe

pytestmark = pytest.mark.unit

SESSIONS = xcals.get_calendar("XNYS").sessions_in_range("2020-01-02", "2023-12-29")
TODAY = "2024-01-02"
EX_DATES = SESSIONS[[100, 300, 500, 700, 900]]  # quarterly-ish distributions
SPLIT = SESSIONS[400]  # 2:1


def snapshot() -> pd.DataFrame:
    """Yahoo-style snapshot: OHLC and dividends split-adjusted to today."""
    n = len(SESSIONS)
    close = 50 * np.cumprod(1 + 0.004 * np.sin(np.arange(n) / 3.0))
    snap = pd.DataFrame(
        {
            "session_date": SESSIONS,
            "open": close,
            "high": close * 1.01,
            "low": close * 0.99,
            "close": close,
            "adj_close": close,
            "volume": np.full(n, 1000, dtype="int64"),
            "dividend": 0.0,
            "capital_gain": 0.0,
            "split_ratio": 1.0,
        }
    )
    snap.loc[snap["session_date"].isin(EX_DATES), "dividend"] = 0.4
    snap.loc[snap["session_date"] == SPLIT, "split_ratio"] = 2.0
    return snap


def ibkr_frames(snap: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """What IBKR would serve: TRADES split-adjusted, ADJUSTED_LAST back-adjusted."""
    close = snap["close"].to_numpy()
    factor = np.ones(len(close))
    for i in np.flatnonzero(snap["dividend"].to_numpy() > 0):
        factor[:i] *= 1 - snap["dividend"].iloc[i] / close[i - 1]
    dates = snap["session_date"]
    trades = pd.DataFrame({"date": dates.dt.date, "close": close})
    adjusted = pd.DataFrame({"date": dates.dt.date, "close": close * factor})
    return trades, adjusted


@pytest.fixture
def lake():
    snap = snapshot()
    bars, actions = yfe.build_clean(snap)
    return snap, bars, actions


def fake_fetch(table: dict):
    calls = []

    def fetch(sym, what, duration):
        calls.append((sym, what, duration))
        return table.get((sym, what))

    fetch.calls = calls
    return fetch


def check(lake_map, table):
    return x.crosscheck(lake_map, fake_fetch(table), today=TODAY, sample=40)


def test_matching_data_passes_and_finds_every_exdate(lake):
    snap, bars, actions = lake
    trades, adjusted = ibkr_frames(snap)
    fetch = fake_fetch({("SPY", "TRADES"): trades, ("SPY", "ADJUSTED_LAST"): adjusted})
    report = x.crosscheck({"SPY": (bars, actions)}, fetch, today=TODAY, sample=40)
    res = report["per_symbol"]["SPY"]
    assert report["status"] == "PASS", res
    assert res["close"]["share_within_0.5pct"] == 1.0  # split converted correctly
    assert res["return"]["corr"] > 0.9999
    assert res["exdate"]["status"] == "checked"
    assert res["exdate"]["found_on_ibkr"] == res["exdate"]["lake_material_exdates"] == 5
    assert {c[1] for c in fetch.calls} == {"TRADES", "ADJUSTED_LAST"}
    assert fetch.calls[0][2] == "5 Y"


def test_shifted_close_fails(lake):
    snap, bars, actions = lake
    trades, adjusted = ibkr_frames(snap)
    trades["close"] *= 1.01
    report = check(
        {"SPY": (bars, actions)},
        {("SPY", "TRADES"): trades, ("SPY", "ADJUSTED_LAST"): adjusted},
    )
    assert report["status"] == "FAIL"
    assert "close_mismatch" in report["per_symbol"]["SPY"]["fail"]


def test_few_close_mismatches_warn(lake):
    snap, bars, actions = lake
    trades, adjusted = ibkr_frames(snap)
    trades.loc[len(trades) - 10, "close"] *= 1.02  # one recent day, always compared
    report = check(
        {"SPY": (bars, actions)},
        {("SPY", "TRADES"): trades, ("SPY", "ADJUSTED_LAST"): adjusted},
    )
    res = report["per_symbol"]["SPY"]
    assert report["status"] == "WARN"
    assert res["warn"]["close_mismatch"]["n"] == 1 and not res["fail"]


def test_wrong_returns_fail(lake):
    snap, bars, actions = lake
    trades, adjusted = ibkr_frames(snap)
    adjusted["close"] = adjusted["close"].to_numpy()[::-1]
    report = check(
        {"SPY": (bars, actions)},
        {("SPY", "TRADES"): trades, ("SPY", "ADJUSTED_LAST"): adjusted},
    )
    assert "return_mismatch" in report["per_symbol"]["SPY"]["fail"]


def test_symbol_missing_on_ibkr_warns(lake):
    snap, bars, actions = lake
    trades, adjusted = ibkr_frames(snap)
    report = check(
        {"SPY": (bars, actions), "XYZ": (bars, actions)},
        {("SPY", "TRADES"): trades, ("SPY", "ADJUSTED_LAST"): adjusted},
    )
    assert report["status"] == "WARN"
    assert report["missing_on_ibkr"] == ["XYZ"]
    assert report["per_symbol"]["SPY"]["status"] == "PASS"
    assert "ibkr_missing" in report["per_symbol"]["XYZ"]["warn"]


def test_rounded_ibkr_prices_leave_exdates_not_checked(lake):
    snap, bars, actions = lake
    trades, adjusted = ibkr_frames(snap)
    trades["close"], adjusted["close"] = trades["close"].round(2), adjusted[
        "close"
    ].round(2)
    res = check(
        {"SPY": (bars, actions)},
        {("SPY", "TRADES"): trades, ("SPY", "ADJUSTED_LAST"): adjusted},
    )["per_symbol"]["SPY"]
    assert res["exdate"]["status"] == "not_checked"
    assert "exdate" not in res["warn"]


def test_no_connection_exits_cleanly_and_writes_nothing(monkeypatch, tmp_path, capsys):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]  # closed again: nothing listens there
    from alpha_research.quant_data import tracker

    def boom(*a, **k):
        raise AssertionError("must not record when IBKR is unreachable")

    monkeypatch.setattr(tracker, "record_safely", boom)
    monkeypatch.setattr(tracker, "record", boom)
    monkeypatch.setenv("IBKR_SHARED_ROOT", str(tmp_path))
    rc = verify_etf.main(
        ["--ibkr-crosscheck", "--host", "127.0.0.1", "--port", str(port)]
    )
    assert rc == 2
    assert (
        f"IB Gateway/TWS not reachable on 127.0.0.1:{port}" in capsys.readouterr().out
    )
    assert not any(tmp_path.iterdir())


def test_fetcher_caches_and_never_repeats_a_request(tmp_path):
    class FakeClient:
        def __init__(self):
            self.calls = []
            self.ib = self

        async def get_historical_data(self, symbol, sec_type, **kw):
            self.calls.append((symbol, kw["what_to_show"], kw["duration"]))
            return pd.DataFrame(
                {"date": [pd.Timestamp("2024-01-02").date()], "close": [1.0]}
            )

        def disconnect(self):
            pass

    f = x.IBKRFetcher(
        host="127.0.0.1", port=1, client_id=99, cache_dir=tmp_path, min_interval=0
    )
    f.client, f._loop = FakeClient(), asyncio.new_event_loop()
    first = f("SPY", "TRADES", "2 Y")
    again = f("SPY", "TRADES", "2 Y")
    f.close()
    assert f.requests == 1 and len(f.client.calls) == 1
    assert again["close"].tolist() == first["close"].tolist() == [1.0]
    assert (tmp_path / "SPY_TRADES.parquet").exists()


# ---------------------------------------------------- calibration (2026-11-18 run)


def pair(trades, adjusted, sym="SPY"):
    return {(sym, "TRADES"): trades, (sym, "ADJUSTED_LAST"): adjusted}


def test_ibkr_history_starting_late_is_not_a_gap(lake):
    snap, bars, actions = lake
    trades, adjusted = ibkr_frames(snap)
    late = pd.to_datetime(trades["date"]) >= SESSIONS[600]
    res = check({"SPY": (bars, actions)}, pair(trades[late], adjusted[late]))
    sym = res["per_symbol"]["SPY"]
    assert sym["status"] == "PASS", sym
    assert sym["before_ibkr_history"] > 0
    assert (
        sym["exdate"]["before_ibkr_adjustment"] == 0
    )  # adjusted series starts late too


def test_one_old_close_mismatch_passes(lake):
    snap, bars, actions = lake
    trades, adjusted = ibkr_frames(snap)
    dates = x.sample_dates(
        pd.DatetimeIndex(bars["session_date"]),
        sample=40,
        seed=20261118,
        symbol="SPY",
        recent_years=2.0,
    )
    old = trades["date"].map(pd.Timestamp) == dates[0]  # first sampled older day
    trades.loc[old, "close"] *= 1.02  # one bad IBKR bar in both series
    adjusted.loc[old, "close"] *= 1.02
    sym = check({"SPY": (bars, actions)}, pair(trades, adjusted))["per_symbol"]["SPY"]
    assert sym["status"] == "PASS" and sym["close"]["mismatch"] == 1


def test_low_volatility_fund_skips_the_correlation_gate():
    sessions = SESSIONS[:600]
    n = len(sessions)
    rng = np.random.default_rng(0)
    close = 100 * np.cumprod(1 + 1e-4 + rng.normal(0, 2e-5, n))  # T-bill-like
    snap = snapshot().iloc[:n].copy()
    snap[["open", "high", "low", "close", "adj_close"]] = np.c_[
        close, close, close, close, close
    ]
    snap[["dividend", "split_ratio"]] = [0.0, 1.0]
    bars, actions = yfe.build_clean(snap)
    trades, adjusted = ibkr_frames(snap)
    adjusted["close"] = adjusted["close"] * (
        1 + rng.normal(0, 1e-5, n)
    )  # rounding-size noise
    sym = check({"BIL": (bars, actions)}, pair(trades, adjusted, "BIL"))["per_symbol"][
        "BIL"
    ]
    assert sym["return"]["corr_gated"] is False
    assert "return_mismatch" not in sym["fail"] and "return_mismatch" not in sym["warn"]


def test_exdates_before_ibkr_first_adjustment_are_not_missed(lake):
    snap, bars, actions = lake
    trades, adjusted = ibkr_frames(snap)
    first_ex = snap.index[snap["session_date"] == EX_DATES[0]][0]
    # IBKR's adjusted history ignores the first distribution
    adjusted.loc[: first_ex - 1, "close"] *= 1 / (
        1 - 0.4 / snap["close"].iloc[first_ex - 1]
    )
    sym = check({"SPY": (bars, actions)}, pair(trades, adjusted))["per_symbol"]["SPY"]
    ex = sym["exdate"]
    assert ex["before_ibkr_adjustment"] == 1 and ex["found_on_ibkr"] == 4
    assert "exdate" not in sym["warn"]
