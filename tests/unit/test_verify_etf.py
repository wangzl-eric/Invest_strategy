"""ETF lake verifier (SOP §6 fault injection): every check fires on the fault
it exists for and stays quiet on clean data."""

from __future__ import annotations

import json

import exchange_calendars as xcals
import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data import dividend_calendar
from alpha_research.quant_data import verify_etf as v
from alpha_research.quant_data.connectors import yfinance_etf as yfe
from alpha_research.quant_data.pipelines import ingest_etf_bars as pipe
from alpha_research.quant_data.qconfig import QuantDataSettings

SESSIONS = xcals.get_calendar("XNYS").sessions_in_range("2021-01-04", "2021-12-31")[
    :250
]
AFTER = str((SESSIONS[-1] + pd.Timedelta(days=1)).date())


def clean_snapshot(n: int = 250) -> pd.DataFrame:
    close = 100 * np.cumprod(1 + 0.01 * np.sin(np.arange(n)))
    return pd.DataFrame(
        {
            "session_date": SESSIONS[:n],
            "open": close * 0.999,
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


def run(snap: pd.DataFrame, bars: pd.DataFrame | None = None, inception=None):
    if bars is None:
        bars, _ = yfe.build_clean(snap)
    first = str(bars["session_date"].iloc[0].date())
    return v.check_symbol(bars, snap, sessions=SESSIONS, inception=inception or first)


def test_clean_data_raises_nothing():
    res = run(clean_snapshot())
    assert res["fail"] == {} and res["warn"] == {}


def test_duplicate_and_off_calendar_sessions_fail():
    snap = clean_snapshot()
    bars, _ = yfe.build_clean(snap)
    dup = pd.concat([bars, bars.iloc[[3]]]).sort_values("session_date")
    assert "duplicate_session" in run(snap, dup.reset_index(drop=True))["fail"]
    weekend = bars.copy()
    weekend.loc[5, "session_date"] = pd.Timestamp("2021-01-09")  # a Saturday
    assert "off_calendar" in run(snap, weekend)["fail"]


def test_missing_session_warns_and_late_start_fails():
    snap = clean_snapshot().drop(index=7).reset_index(drop=True)
    res = run(snap)
    assert res["warn"]["missing_sessions"]["dates"] == [str(SESSIONS[7].date())]
    late = run(clean_snapshot(), inception="2020-12-31")
    assert "start_not_inception" in late["fail"]


def test_ohlc_outside_range_warns_then_fails_above_one_percent():
    snap = clean_snapshot()
    snap.loc[4, "open"] = snap.loc[4, "high"] * 1.05
    assert "ohlc_outside_range" in run(snap)["warn"]  # 1 of 250 rows: 0.4%
    many = clean_snapshot()
    assert "ohlc_outside_range" not in run(many)["fail"]
    many.loc[[2, 9, 15], "low"] = many.loc[[2, 9, 15], "close"] * 1.02  # 1.2%
    assert "ohlc_outside_range" in run(many)["fail"]


def test_total_return_disagreeing_with_adj_close_fails():
    snap = clean_snapshot()
    snap.loc[10:, "adj_close"] *= 0.99  # a dividend Yahoo saw and the snapshot lost
    res = run(snap)
    assert res["fail"]["tr_vs_adj_close_plain"]["dates"] == [str(SESSIONS[10].date())]


def test_big_move_and_stale_closes_warn():
    snap = clean_snapshot()
    snap.loc[12:, ["open", "high", "low", "close", "adj_close"]] *= 0.6
    snap.loc[20:25, ["open", "high", "low", "close", "adj_close"]] = 50.0
    res = run(snap)
    assert res["warn"]["big_move"]["dates"] == [str(SESSIONS[12].date())]
    assert res["warn"]["stale_close_run"] == 6


def test_wrong_availability_fails():
    snap = clean_snapshot()
    bars, _ = yfe.build_clean(snap)
    bars["close_available_at"] -= pd.Timedelta(hours=7)  # before the close
    assert "availability" in run(snap, bars)["fail"]


def test_golden_compares_closes_and_split_ratios():
    bars = {
        "SPY": pd.DataFrame(
            {"session_date": [pd.Timestamp("2020-03-16")], "close": [239.85]}
        )
    }
    actions = {
        "UNG": pd.DataFrame(
            {"ex_date": [pd.Timestamp("2018-01-05")], "split_ratio": [0.25]}
        )
    }
    got = {(g["symbol"], g["session"]): g["pass"] for g in v.golden(bars, actions)}
    assert got[("SPY", "2020-03-16")] and got[("UNG", "2018-01-05")]
    assert not got[("SPY", "2020-03-23")]  # absent -> fails, never silently passes


@pytest.fixture
def ingested(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    # AAA pays nothing, so the dividend check has to be told that it is too short to judge (G313)
    monkeypatch.setattr(dividend_calendar, "KNOWN_DIR", tmp_path)
    (tmp_path / "etf_us_dividend_gaps.csv").write_text("fund,kind,date\nAAA,short,\n")
    settings = QuantDataSettings(
        data_lake_root=tmp_path / "lake",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "lake" / "x.duckdb",
    )
    snap = clean_snapshot()
    pipe.ingest_etf_bars(
        ["AAA"],
        fetch=lambda s: (snap, {"first_trade_date": str(SESSIONS[0].date())}),
        pause=0,
        settings=settings,
        today=AFTER,
    )
    return settings


def test_verify_end_to_end_warns_on_pending_second_source(ingested, monkeypatch):
    monkeypatch.setattr(v, "GOLDEN", [])
    report = v.verify(ingested, today=AFTER)
    assert report["status"] == "WARN"
    assert set(report["warn"]) == {"L5_second_source"}
    assert report["per_symbol"]["AAA"]["fail"] == {}


def test_verify_detects_a_tampered_snapshot(ingested, monkeypatch, tmp_path):
    monkeypatch.setattr(v, "GOLDEN", [])
    raw = (
        ingested.data_lake_root
        / f"raw/yfinance/bars/etf_us/1d/ingest={AFTER}/AAA.parquet"
    )
    snap = pd.read_parquet(raw)
    snap.loc[3, "volume"] += 1
    snap.to_parquet(raw, index=False)
    report = v.verify(ingested, today=AFTER)
    assert report["status"] == "FAIL"
    assert report["per_symbol"]["AAA"]["fail"]["L0_sha256"] is True
    out = v.write_report(report, tmp_path / "out")
    assert json.loads(out.read_text())["status"] == "FAIL"
    assert "| AAA |" in (tmp_path / "out" / "report.md").read_text()
