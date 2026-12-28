"""Verifier of the comparison-line funds QQQ and DIA (G312): each planted error is noticed, a clean set passes.

Every price, dividend and "published" return here is made up; no lake and no network are needed.
"""

from __future__ import annotations

import sys

import exchange_calendars as xcals
import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data import verify_benchmark_etf as v
from alpha_research.quant_data.connectors import yfinance_etf as yfe
from alpha_research.quant_data.pipelines import ingest_etf_bars as pipe
from alpha_research.quant_data.qconfig import QuantDataSettings

SESSIONS = (
    xcals.get_calendar("XNYS", start="1999-01-01")
    .sessions_in_range("1999-12-01", "2004-01-30")
    .tz_localize(None)
)
AFTER = "2004-02-02"
SPLIT_DAY = pd.Timestamp("2000-03-20")
YEARS = (2000, 2001, 2002, 2003)


def snapshot(symbol: str) -> pd.DataFrame:
    """A made-up Yahoo frame (split adjusted): its own path, a quarterly 1% dividend, one split for QQQ."""
    n = len(SESSIONS)
    drift = 0.0006 if symbol == "QQQ" else -0.0003
    wave = 0.008 * np.sin(np.arange(n) * {"QQQ": 1.0, "DIA": 1.7, "SPY": 2.3}[symbol])
    close = 100 * np.cumprod(1 + drift + wave)
    first_of_quarter = ~pd.Series(SESSIONS.to_period("Q")).duplicated().to_numpy()
    dividend = np.where(first_of_quarter, 0.01 * close, 0.0)
    dividend[0] = 0.0
    split = np.where((SESSIONS == SPLIT_DAY) & (symbol == "QQQ"), 2.0, 1.0)
    previous = np.concatenate(([close[0]], close[:-1]))
    adj = close[0] * np.cumprod((close + dividend) / previous)
    return pd.DataFrame(
        {
            "session_date": SESSIONS,
            "open": close,
            "high": close * 1.01,
            "low": close * 0.99,
            "close": close,
            "adj_close": adj,
            "volume": np.full(n, 1000, dtype="int64"),
            "dividend": dividend,
            "capital_gain": 0.0,
            "split_ratio": split,
        }
    )


def clean(symbol: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    return yfe.build_clean(snapshot(symbol))


def record(symbol: str) -> dict[int, tuple[float, str]]:
    """The made-up public record of one fund: the returns of its own made-up series."""
    bars, _ = clean(symbol)
    return {y: (round(v.year_return(bars, y), 2), "made up") for y in YEARS}


# ---------------------------------------------------------------- single checks


def test_clean_frames_pass_every_check():
    bars, actions = clean("QQQ")
    assert v.same_sessions(bars["session_date"], bars["session_date"])[0] == "PASS"
    assert v.rebuild_returns(bars, actions)[0] == "PASS"
    assert v.published_years(bars, record("QQQ"))[0] == "PASS"
    assert v.splits(actions, {"2000-03-20": 2.0})[0] == "PASS"
    assert v.first_session(bars, "1999-12-01")[0] == "PASS"


def test_missing_extra_and_doubled_days_fail():
    days = clean("QQQ")[0]["session_date"]
    status, detail = v.same_sessions(days.drop(index=100), days)
    assert status == "FAIL" and detail["missing_dates"] == [str(SESSIONS[100].date())]
    status, detail = v.same_sessions(days, days.drop(index=100))
    assert status == "FAIL" and detail["extra"] == 1
    status, detail = v.same_sessions(pd.concat([days, days.iloc[[100]]]), days)
    assert status == "FAIL" and detail["doubled"] == 1
    # days outside the common span are not compared
    assert v.same_sessions(days, days.iloc[:-30])[0] == "PASS"


def test_one_changed_close_is_noticed():
    bars, actions = clean("DIA")
    bars.loc[200, "close"] *= 1.001
    status, detail = v.rebuild_returns(bars, actions)
    assert status == "FAIL"
    assert detail["dates"] == [str(SESSIONS[i].date()) for i in (200, 201)]


def test_a_dropped_dividend_is_noticed():
    bars, actions = clean("DIA")
    assert v.rebuild_returns(bars, actions.iloc[1:])[0] == "FAIL"
    # dropped at the source, so bars and actions agree with each other: the published year sees it
    snap = snapshot("DIA")
    snap.loc[snap["session_date"].dt.year == 2002, "dividend"] = 0.0
    lost, _ = yfe.build_clean(snap)
    status, detail = v.published_years(lost, record("DIA"))
    assert status == "FAIL" and detail["worst_year"] == 2002


def test_a_split_not_applied_is_noticed():
    bars, actions = clean("QQQ")
    unsplit = actions.assign(split_ratio=1.0)
    assert v.rebuild_returns(bars, unsplit)[0] == "FAIL"
    assert v.splits(unsplit, {"2000-03-20": 2.0})[0] == "FAIL"
    snap = snapshot("QQQ")
    adjusted_only = bars.assign(close=snap["close"])  # never put back to "as traded"
    assert v.rebuild_returns(adjusted_only, actions)[0] == "FAIL"


def test_swapped_funds_are_noticed():
    records = {s: record(s) for s in ("QQQ", "DIA")}
    right = {s: clean(s)[0] for s in records}
    wrong = {"QQQ": right["DIA"], "DIA": right["QQQ"]}
    assert v.not_swapped(right, records)[0] == "PASS"
    assert v.not_swapped(wrong, records)[0] == "FAIL"
    assert v.published_years(wrong["QQQ"], records["QQQ"])[0] == "FAIL"


def test_the_limits_of_a_published_year():
    bars, _ = clean("DIA")
    true = v.year_return(bars, 2001)
    for gap, grade in ((0.2, "PASS"), (0.9, "WARN"), (1.1, "FAIL")):
        assert v.published_years(bars, {2001: (true + gap, "x")})[0] == grade
    # a year the series does not enclose is a FAIL, never skipped silently
    assert v.year_return(bars, 1999) is None and v.year_return(bars, 2004) is None
    assert v.published_years(bars, {2004: (1.0, "x")})[0] == "FAIL"


def test_year_ends_on_the_index_level():
    bars, _ = clean("DIA")
    closes = bars.set_index("session_date")["close"]
    ends = {y: closes[closes.index.year == y].iloc[-1] for y in (2000, 2001)}
    # the close stands 1% under the index level at the end of 2001 and on it at the end of 2000
    index = {2000: (ends[2000] * 100, 100), 2001: (ends[2001] * 100 / 0.99, 100)}
    got = v.on_index_level(bars, 2001, index)
    assert got == pytest.approx(
        100 * ((1 + v.year_return(bars, 2001) / 100) / 0.99 - 1)
    )
    assert v.on_index_level(bars, 2002, index) is None


def test_a_large_move_spy_does_not_share_is_a_warn_with_its_date():
    days = SESSIONS[:40]
    fund = pd.DataFrame({"session_date": days, "ret_total": 0.001})
    spy = fund.copy()
    fund.loc[10, "ret_total"], spy.loc[10, "ret_total"] = 0.09, 0.05  # shared
    assert v.largest_moves(fund, spy)[0] == "PASS"
    for other in (0.01, 0.0, -0.01, -0.05):
        spy.loc[10, "ret_total"] = other
        status, detail = v.largest_moves(fund, spy)
        assert status == "WARN" and detail["flagged"] == [str(days[10].date())]
    status, detail = v.largest_moves(fund, spy.drop(index=10))
    assert status == "WARN" and len(detail["fund_pct_and_spy_pct"]) == 10
    fund.loc[10, "ret_total"] = 0.07  # not above 8%
    assert v.largest_moves(fund, spy)[0] == "PASS"


def test_published_record_is_complete_and_not_from_yahoo():
    for symbol in pipe.BENCHMARK_ETFS:
        years = v.PUBLISHED[symbol]
        assert len(years) >= 6 and {2002, 2008, 2020, 2022} <= set(years)
        sources = [url for _, url in years.values()] + [v.FIRST_SESSION[symbol][1]]
        assert all(u.startswith("https://") and "yahoo" not in u for u in sources)


# ---------------------------------------------------------------- dividends against the filings (made-up filings)

FISCAL_YEARS = (2000, 2001, 2002, 2003)


def filing(symbol: str) -> dict[int, tuple[float, str]]:
    """Made-up filed distributions: the made-up series' own fiscal-year sums, in cents."""
    _, actions = clean(symbol)
    paid = v._paid(actions)
    end = v.FISCAL_END_MONTH[symbol]
    fiscal = paid.index.year + (paid.index.month > end)
    return {
        y: (round(float(paid[fiscal == y].sum()), 2), "made up") for y in FISCAL_YEARS
    }


QUARTERLY = (2000, 4, 60, 125)


def planted(kind: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One dividend of 2002 missing, doubled five sessions later, or an extra small one."""
    snap = snapshot("QQQ")
    paid = snap.index[(snap["session_date"].dt.year == 2002) & (snap["dividend"] > 0)]
    row = paid[1]
    if kind == "missing":
        snap.loc[row, "dividend"] = 0.0
    else:
        share = 1.0 if kind == "doubled" else 0.5
        snap.loc[row + 5, "dividend"] = share * snap.loc[row, "dividend"]
    return yfe.build_clean(snap)


@pytest.mark.parametrize("kind", ["missing", "doubled", "extra"])
def test_a_wrong_dividend_row_fails_against_the_filings(kind):
    bars, actions = planted(kind)
    # the vendor's own list and prices agree with each other, so this check cannot see it
    assert v.rebuild_returns(bars, actions)[0] == "PASS"
    status, detail = v.fiscal_dividends(bars, actions, filing("QQQ"), 9)
    assert status == "FAIL" and detail["years_off"] == [2002]
    status, detail = v.dividend_schedule(bars, actions, QUARTERLY)
    assert status == "WARN" and detail["odd_gaps_days"]
    assert detail["years_with_another_count"] == (
        {"2002": 3} if kind == "missing" else {"2002": 5}
    )


def test_a_special_payment_in_the_filed_total_does_not_fail():
    bars, actions = planted("extra")
    paid = v._paid(actions)
    day = str(paid[paid.index.year == 2002].index[2].date())  # the planted row
    filed = filing("QQQ")
    total = paid[(paid.index > "2001-09-30") & (paid.index <= "2002-09-30")].sum()
    filed[2002] = (round(float(total), 2), "made up")
    assert v.fiscal_dividends(bars, actions, filed, 9)[0] == "PASS"
    assert v.dividend_schedule(bars, actions, QUARTERLY, [day])[0] == "PASS"


def test_a_fiscal_year_the_data_do_not_reach_fails():
    bars, actions = clean("QQQ")
    assert v.fiscal_dividends(bars, actions, {2004: (1.0, "x")}, 9)[0] == "FAIL"
    assert v.fiscal_dividends(bars, actions, {}, 9)[0] == "FAIL"


def test_filed_distributions_cover_the_chart_years_from_sec():
    for symbol, last in (("QQQ", 2026), ("DIA", 2025)):
        filed = v.FILED_DISTRIBUTIONS[symbol]
        first = 2004 if symbol == "QQQ" else 1998
        assert sorted(filed) == list(range(first, last + 1))
        assert all(u.startswith("https://www.sec.gov/") for _, u in filed.values())


# ---------------------------------------------------------------- universe


def test_universe_option_fetches_exactly_qqq_and_dia(monkeypatch):
    seen = {}

    class Done:
        status, outputs, anomalies = "success", {}, {}

    def fake(symbols, *, universe):
        seen.update(symbols=symbols, universe=universe)
        return Done()

    monkeypatch.setattr(pipe, "ingest_etf_bars", fake)
    monkeypatch.setattr(sys, "argv", ["ingest", "--universe", "benchmark_etf"])
    pipe.main()
    assert seen == {"symbols": ["QQQ", "DIA"], "universe": "benchmark_etf"}


def test_the_strategy_universe_does_not_hold_them():
    assert not set(pipe.load_universe()) & set(pipe.BENCHMARK_ETFS)
    assert pipe.dataset_ids("benchmark_etf")[0].slug() == (
        "yfinance/bars/benchmark_etf/1d"
    )


# ---------------------------------------------------------------- the whole run on a made-up lake


@pytest.fixture
def lake(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    settings = QuantDataSettings(
        data_lake_root=tmp_path / "lake",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "lake" / "x.duckdb",
    )
    for universe, symbols in (("benchmark_etf", ["QQQ", "DIA"]), ("etf_us", ["SPY"])):
        pipe.ingest_etf_bars(
            symbols,
            fetch=lambda s: (snapshot(s), {}),
            pause=0,
            settings=settings,
            today=AFTER,
            universe=universe,
        )
    monkeypatch.setattr(v, "PUBLISHED", {s: record(s) for s in ("QQQ", "DIA")})
    start = ("1999-12-01", "made up")
    monkeypatch.setattr(v, "FIRST_SESSION", {"QQQ": start, "DIA": start})
    monkeypatch.setattr(v, "INDEX_YEAR_END", {"QQQ": {}, "DIA": {}})
    monkeypatch.setattr(
        v, "FILED_DISTRIBUTIONS", {s: filing(s) for s in ("QQQ", "DIA")}
    )
    monkeypatch.setattr(v, "SCHEDULE", {"QQQ": QUARTERLY, "DIA": QUARTERLY})
    return settings


def test_whole_run_on_a_clean_lake(lake):
    checks = v.verify(lake, today=AFTER)
    not_pass = {c.name: c.status for c in checks.items if c.status != "PASS"}
    assert not_pass == {"second_vendor_daily": "SKIP"}
    assert checks.status == "WARN"  # never a PASS without a second vendor


def test_whole_run_notices_a_day_taken_out_of_the_lake(lake):
    part = lake.data_lake_root / "clean/yfinance/bars/benchmark_etf/1d/symbol=DIA"
    bars = pd.read_parquet(part / "part-000.parquet")
    bars.drop(index=300).to_parquet(part / "part-000.parquet", index=False)
    checks = v.verify(lake, today=AFTER)
    assert checks.get("DIA_same_sessions_as_spy").status == "FAIL"
    assert checks.get("DIA_total_return_rebuilt").status == "FAIL"
    assert checks.get("QQQ_same_sessions_as_spy").status == "PASS"
    assert checks.status == "FAIL"


def test_whole_run_without_an_ingest_fails(tmp_path):
    settings = QuantDataSettings(
        data_lake_root=tmp_path / "lake",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "lake" / "x.duckdb",
    )
    assert v.verify(settings, today=AFTER).status == "FAIL"
