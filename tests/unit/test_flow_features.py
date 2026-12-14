"""Daily futures flow table (G135): known answers worked out by hand on a few bars, the
forward-only roll, blanked rows when the real front contract has no bars, sessions without
bars, truncation invariance, and the verifier's independent loops against the builder."""

from __future__ import annotations

import math
from datetime import date

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data import verify_futures_flow as vf
from alpha_research.quant_data.futures import flow_features as ff

CT = "America/Chicago"


def _phi(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _bars(day: str, contract: str, clock: list[str], rows: list[tuple]) -> pd.DataFrame:
    """Bars of one contract: Chicago clock times, rows of (open, high, low, close, volume)."""
    frame = pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"])
    ts = pd.DatetimeIndex([f"{day} {c}" for c in clock]).tz_localize(CT)
    frame["ts_event"] = ts.tz_convert("UTC")
    frame["trade_date"] = pd.Timestamp(day)
    frame["contract"] = contract
    month = {"H": 3, "M": 6, "U": 9, "Z": 12, "Q": 8, "V": 10}[contract[-5]]
    frame["expiration"] = pd.Timestamp(int(contract[-4:]), month, 20, 14, tz="UTC")
    return frame


def _walk(n_days: int, seed: int = 5) -> tuple[pd.DataFrame, pd.DataFrame]:
    """``n_days`` full ES days with a random walk and random volume, plus the settle chain."""
    rng = np.random.default_rng(seed)
    sessions = pd.bdate_range("2024-04-01", periods=n_days)
    price, frames = 5000.0, []
    for day in sessions:
        ts = pd.date_range(f"{day.date()} 06:00", f"{day.date()} 15:59", freq="1min")
        steps = rng.normal(0, 1.0, len(ts)).round(2)
        close = price + np.cumsum(steps)
        opened = np.r_[price, close[:-1]]
        price = close[-1]
        frames.append(
            pd.DataFrame(
                {
                    "trade_date": day,
                    "ts_event": ts.tz_localize(CT).tz_convert("UTC"),
                    "contract": "ESM2024",
                    "expiration": pd.Timestamp("2024-06-21 13:30", tz="UTC"),
                    "open": opened,
                    "high": np.maximum(opened, close),
                    "low": np.minimum(opened, close),
                    "close": close,
                    "volume": rng.integers(1, 2000, len(ts)),
                }
            )
        )
    chain = pd.DataFrame(
        {"session_date": sessions, "contract": "ESM2024", "cleared_volume": 1_000}
    )
    return pd.concat(frames, ignore_index=True), chain


class TestKnownAnswers:
    """Four minutes: the changes are +1, -1, +2, 0, so their standard deviation is
    sqrt(((1-.5)^2 + (-1-.5)^2 + (2-.5)^2 + (0-.5)^2) / 3) = sqrt(5 / 3)."""

    @pytest.fixture()
    def day(self) -> pd.DataFrame:
        rows = [
            (100.0, 101.0, 100.0, 101.0, 10),
            (101.0, 101.0, 100.0, 100.0, 20),
            (100.0, 102.0, 100.0, 102.0, 30),
            (102.0, 102.0, 102.0, 102.0, 40),
        ]
        clock = ["08:30", "08:31", "14:30", "14:59"]
        bars = _bars("2024-05-15", "ESM2024", clock, rows)
        return bars.assign(ts=bars["ts_event"])

    def test_signed_volume_is_the_hand_sum(self, day):
        s = math.sqrt(5 / 3)
        want = (
            10 * (2 * _phi(1 / s) - 1)
            + 20 * (2 * _phi(-1 / s) - 1)
            + 30 * (2 * _phi(2 / s) - 1)
            + 40 * 0.0
        )
        out = ff.whole_day(ff.classify(day)).iloc[0]
        assert out["signed_volume"] == pytest.approx(want, rel=1e-12)
        assert want == pytest.approx(20.745723, abs=1e-6)
        assert out["ofi"] == pytest.approx(want / 100, rel=1e-12)

    def test_down_over_up_volume(self, day):
        out = ff.whole_day(ff.classify(day)).iloc[0]
        assert out["down_up_volume"] == pytest.approx(20 / 40)

    def test_day_session_features(self, day):
        out = ff.day_session(day, "ES").iloc[0]
        paid = (302 * 10 + 301 * 20 + 304 * 30 + 306 * 40) / 3
        assert out["vwap_gap"] == pytest.approx((paid / 100 - 102) / 102, rel=1e-12)
        # last hour 14:00-15:00 Chicago: 100 before it, 102 at the end, 70 of 100 lots
        assert out["last_hour_return"] == pytest.approx(math.log(102 / 100))
        assert out["last_hour_volume_share"] == pytest.approx(0.7)

    def test_no_trade_in_the_last_hour_is_nan(self, day):
        out = ff.day_session(day.iloc[:2], "ES").iloc[0]
        assert np.isnan(out["last_hour_return"])
        assert np.isnan(out["last_hour_volume_share"])

    def test_first_minute_uses_its_own_open_not_the_day_before(self, day):
        out = ff.classify(day)
        assert list(out["dp"]) == [1.0, -1.0, 2.0, 0.0]


class TestBuckets:
    def test_a_minute_on_the_edge_is_split_pro_rata(self):
        # Buckets of 10: [10 all buy], [5 buy + 5 of the half-bought 10], rest dropped.
        volume, buy = np.array([15.0, 10.0]), np.array([15.0, 5.0])
        got = ff.bucket_imbalances(volume, buy, 10.0)
        assert got == pytest.approx([1.0, abs(2 * (5 + 2.5) - 10) / 10])

    def test_exactly_full_buckets_are_all_kept(self):
        volume = np.full(30, 0.1)
        got = ff.bucket_imbalances(volume, volume / 2, 0.3)
        assert len(got) == 10 and got == pytest.approx(np.zeros(10), abs=1e-9)


def _volumes(rows: list[tuple[str, str, str, int]]) -> pd.DataFrame:
    frame = pd.DataFrame(rows, columns=["trade_date", "contract", "expiry", "volume"])
    for c in ("trade_date", "expiry"):
        frame[c] = pd.to_datetime(frame[c]).astype("datetime64[ns]")
    return frame


class TestFrontContract:
    def test_rolls_on_the_day_volume_crosses_and_never_back(self):
        days = _volumes(
            [
                ("2024-03-08", "ESH2024", "2024-03-15", 90),
                ("2024-03-08", "ESM2024", "2024-06-21", 10),
                ("2024-03-11", "ESH2024", "2024-03-15", 40),
                ("2024-03-11", "ESM2024", "2024-06-21", 60),
                ("2024-03-12", "ESH2024", "2024-03-15", 55),
                ("2024-03-12", "ESM2024", "2024-06-21", 45),
            ]
        )
        out = ff.front_contracts(days)
        assert list(out["contract"]) == ["ESH2024", "ESM2024", "ESM2024"]
        assert list(out["rolled"]) == [False, True, False]

    def _ok(self, days, leaders, root="GC"):
        front = ff.front_contracts(days)
        chain = pd.DataFrame(leaders, columns=["session_date", "contract"])
        chain["session_date"] = pd.to_datetime(chain["session_date"])
        chain["cleared_volume"] = range(len(chain), 0, -1)  # the first one listed leads
        return list(ff.front_coverage(front, days, chain, root)["front_ok"])

    def test_a_month_that_never_leads_is_not_a_front(self):
        # December gold is in neither the bars nor the chain: October only looks like it.
        days = _volumes([("2025-08-20", "GCV2025", "2025-10-29", 5_000)])
        assert self._ok(days, [("2025-08-19", "GCV2025")]) == [False]

    def test_the_chain_leader_must_have_bars(self):
        days = _volumes([("2025-09-02", "GCQ2025", "2025-08-27", 5_000)])
        assert self._ok(days, [("2025-08-29", "GCZ2025")]) == [False]

    def test_past_the_deadline_the_next_main_month_must_have_bars(self):
        # August 2025 gold: first notice 07-31, deadline two business days before.
        rows = [
            ("2025-07-28", "GCQ2025", "2025-08-27", 5_000),
            ("2025-07-29", "GCQ2025", "2025-08-27", 5_000),
        ]
        assert self._ok(_volumes(rows), [("2025-07-25", "GCQ2025")]) == [True, False]
        both = [*rows, ("2025-07-29", "GCZ2025", "2025-12-29", 1_000)]
        assert self._ok(_volumes(both), [("2025-07-25", "GCQ2025")]) == [True, True]

    def test_todays_chain_leader_is_not_used(self):
        days = _volumes([("2025-06-03", "GCQ2025", "2025-08-27", 5_000)])
        assert self._ok(days, [("2025-06-03", "GCZ2025")]) == [True]

    def test_next_main_month_wraps_the_year(self):
        assert ff.next_main("GCQ2025", "GJMQZ") == "GCZ2025"
        assert ff.next_main("GCZ2025", "GJMQZ") == "GCG2026"


class TestTable:
    def test_truncation_changes_no_earlier_row(self):
        bars, chain = _walk(30)
        full = ff.root_features(bars, chain, "ES")
        cut = pd.Timestamp("2024-05-03")
        short = ff.root_features(
            bars[bars["trade_date"] <= cut], chain[chain["session_date"] <= cut], "ES"
        )
        pd.testing.assert_frame_equal(short, full[full["date"] <= cut])

    def test_dates_after_the_last_settled_session_are_dropped(self):
        bars, chain = _walk(5)
        out = ff.root_features(bars, chain.iloc[:-1], "ES")
        assert len(out) == 4

    def test_a_session_without_bars_breaks_the_overnight_return(self):
        bars, chain = _walk(5)
        days = chain["session_date"]
        bars = bars[bars["trade_date"] != days[2]]
        out = ff.root_features(bars, chain, "ES", sessions=list(days))
        gap = out.set_index("date")["overnight_return"]
        assert np.isnan(gap[days[3]]) and np.isfinite(gap[days[4]])

    def test_blanked_rows_keep_prices_and_lose_every_feature(self):
        bars, chain = _walk(4)
        chain.loc[1, "contract"] = "ESU2024"  # leader of day 2 has no bars on day 3
        out = ff.root_features(bars, chain, "ES")
        assert list(out["front_ok"]) == [True, True, False, True]
        assert out.loc[2, ff.FEATURES].isna().all()
        assert out.loc[2, ["open", "close", "volume", "n_bars"]].notna().all()

    def test_columns_and_clock(self):
        bars, chain = _walk(3)
        out = ff.root_features(bars, chain, "ES", degraded=["2024-04-02"])
        assert list(out.columns) == ff.COLUMNS
        # the date itself and the next one, which holds its evening
        assert list(out["vendor_degraded"]) == [False, True, True]
        assert not out["partial_day"].any()
        end = out["last_bar_end"].dt.tz_convert("America/New_York")
        assert set(end.dt.strftime("%H:%M")) == {"17:00"}

    def test_a_partial_degraded_day_is_blanked_and_not_used_later(self):
        bars, chain = _walk(25)
        days = list(chain["session_date"])
        bad = str(days[20].date())
        half = (bars["trade_date"] == days[20]) & (bars.index % 2 == 0)
        out = ff.root_features(bars[~half], chain, "ES", degraded=[bad])
        assert list(out.index[out["partial_day"]]) == [20]
        assert out.loc[20, ff.FEATURES].isna().all()
        without = out["volume"].drop(index=20).iloc[-21:-1].mean()
        assert out.loc[24, "vpin_bucket"] == pytest.approx(without / 50)
        # the same short day without the vendor's mark is a real short day
        kept = ff.root_features(bars[~half], chain, "ES")
        assert not kept["partial_day"].any() and np.isfinite(kept.loc[20, "ofi"])

    def test_degraded_friday_does_not_touch_monday(self):
        days = pd.DatetimeIndex(["2024-05-09", "2024-05-10", "2024-05-13"])
        assert list(ff.degraded_dates(days, ["2024-05-10"])) == [days[1]]
        assert list(ff.degraded_dates(days, ["2024-05-12"])) == [days[2]]

    def test_thin_roots_are_refused(self):
        with pytest.raises(ValueError, match="too thin"):
            ff.read_table(["ES", "ZQ"])

    def test_end_stops_the_reader_at_that_trade_date(self, tmp_path, monkeypatch):
        monkeypatch.setenv("DATA_LAKE_ROOT", str(tmp_path))
        days = pd.bdate_range("2021-12-27", "2022-01-07")
        for root in ("ES", "ZN"):
            folder = ff.table_root() / f"root={root}"
            folder.mkdir(parents=True)
            rows = pd.DataFrame({"date": days, "root": root, "ofi": 0.1})
            rows.to_parquet(folder / "part-000.parquet", index=False)
        out = ff.read_table(["ES", "ZN"], end="2021-12-31")
        assert out["date"].max() == pd.Timestamp("2021-12-31")
        assert list(out["root"].value_counts()) == [5, 5]
        assert len(ff.read_table(["ES"])) == len(days)


def test_the_verifiers_loops_agree_with_the_builder():
    """``hand_day`` shares no code with the builder: both must give the same 17 numbers."""
    bars, chain = _walk(26)
    last = chain["session_date"].iloc[-1]
    rows = [
        (ts.to_pydatetime(), 1, o, h, lo, c, v)
        for ts, o, h, lo, c, v in zip(
            bars["ts_event"],
            bars["open"],
            bars["high"],
            bars["low"],
            bars["close"],
            bars["volume"],
        )
    ]
    hand = vf.hand_day(rows, date.fromisoformat(str(last.date())), (9, 30), (16, 0))
    code = ff.root_features(bars, chain, "ES").iloc[-1]
    assert len(hand) == 17
    for name, value in hand.items():
        assert code[name] == pytest.approx(value, rel=1e-9), name
