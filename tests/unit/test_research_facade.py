"""Research facade (WP-1.1c): lake only, PIT by availability, the research
clock, and the verification gate — on a synthetic lake and ledger, never the
network."""

from __future__ import annotations

import socket
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data import research, tracker
from alpha_research.quant_data.qconfig import QuantDataSettings

ETF = "yfinance/bars/etf_us/1d"
FRED = "fred/macro/global/native"


def _write(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)


def _etf_rows(n: int = 30, first: str = "2024-01-02") -> pd.DataFrame:
    sessions = pd.bdate_range(first, periods=n)
    close = 100.0 + np.arange(n, dtype=float)
    tr = close * 1.01  # a dividend earlier in history: TR above the raw close
    return pd.DataFrame(
        {
            "session_date": sessions,
            "open": close - 0.5,
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
            "volume": np.full(n, 1_000, dtype="int64"),
            "ret_total": pd.Series(tr).pct_change().to_numpy(),
            "tr_index": tr,
            "close_available_at": (
                (sessions + pd.Timedelta(hours=16))
                .tz_localize("America/New_York")
                .tz_convert("UTC")
            ),
        }
    )


def _fred_rows() -> pd.DataFrame:
    # Monthly observations available 45 days after the reference month.
    ref = pd.date_range("2023-11-01", periods=4, freq="MS")
    avail = (ref + pd.Timedelta(days=45) + pd.Timedelta(hours=9)).tz_localize(
        "America/New_York"
    )
    return pd.DataFrame(
        {
            "date": ref,
            "value": [1.0, 2.0, 3.0, 4.0],
            "value_available_at": avail.tz_convert("UTC"),
        }
    )


@pytest.fixture
def lake(tmp_path, monkeypatch) -> QuantDataSettings:
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    root = tmp_path / "lake" / "clean"
    _write(root / ETF / "symbol=SPY" / "part-000.parquet", _etf_rows())
    _write(
        root / ETF / "symbol=TLT" / "part-000.parquet",
        _etf_rows(20, first="2024-01-16"),
    )
    _write(root / FRED / "series_id=CPIAUCSL" / "part-000.parquet", _fred_rows())
    return QuantDataSettings(
        data_lake_root=tmp_path / "lake",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "lake" / "x.duckdb",
    )


def _sign(dataset: str, status: str = "WARN") -> dict:
    return tracker.record("signoff", dataset, "test sign-off", status=status)


@pytest.fixture
def signed(lake) -> QuantDataSettings:
    _sign(ETF)
    _sign(FRED, "PASS")
    return lake


# ---------------------------------------------------------------- the gate


class TestVerificationGate:
    def test_unsigned_dataset_is_refused(self, lake):
        with pytest.raises(research.UnverifiedDataError, match="no sign-off"):
            research.load("etf_bars", ["SPY"], "2024-01-01", settings=lake)

    def test_fail_signoff_is_refused(self, lake):
        _sign(ETF, "FAIL")
        with pytest.raises(research.UnverifiedDataError, match="FAIL"):
            research.load("etf_bars", ["SPY"], "2024-01-01", settings=lake)

    def test_latest_signoff_wins(self, lake):
        _sign(ETF, "FAIL")
        event = _sign(ETF, "PASS")
        out = research.load("etf_bars", ["SPY"], "2024-01-01", settings=lake)
        assert out.attrs["verification"] == [f"{ETF}@{event['ts']}"]

    def test_allow_unverified_reads_and_records_the_gap(self, lake):
        out = research.load(
            "etf_bars", ["SPY"], "2024-01-01", allow_unverified=True, settings=lake
        )
        assert not out.empty
        assert out.attrs["verification"] == []
        assert out.attrs["unverified"] == [f"{ETF} (no sign-off)"]

    def test_derived_kinds_gate_on_their_sources(self, lake):
        # futures_curve is computed from the chain: no chain sign-off, no read.
        with pytest.raises(research.UnverifiedDataError, match="futures_chain"):
            research.load("futures_curve", ["ES"], "2024-01-01", settings=lake)

    def test_option_features_gate_on_every_input_chain(self):
        slugs = research.KINDS["option_features"].datasets(["ES"])
        assert "databento/futures_chain/cme/1d" in slugs
        assert FRED in slugs  # the DFF discount rate
        assert "databento/options_chain/cme_es/1d" in slugs

    def test_unknown_kind(self, signed):
        with pytest.raises(KeyError, match="unknown research kind"):
            research.load("tick_data", ["SPY"], settings=signed)


# ------------------------------------------------------ PIT and the clock


class TestPointInTime:
    def test_long_frame_shape_and_order(self, signed):
        out = research.load("etf_bars", ["TLT", "SPY"], "2024-01-01", settings=signed)
        assert list(out.columns[:3]) == ["date", "reference_date", "id"]
        assert set(research.KINDS["etf_bars"].fields) <= set(out.columns)
        assert out["date"].is_monotonic_increasing
        assert set(out["id"]) == {"SPY", "TLT"}

    def test_clock_cuts_by_availability_not_reference(self, signed):
        # Jan-2024 CPI (available 2024-02-15) is outside a 2024-01-31 clock
        # even though its reference month is inside the window.
        out = research.load(
            "fred",
            ["CPIAUCSL"],
            "2023-01-01",
            research_clock="2024-01-31",
            settings=signed,
        )
        assert list(out["value"]) == [1.0, 2.0]  # Nov, Dec (available 01-15)
        assert out["reference_date"].max() == pd.Timestamp("2023-12-01")
        assert (out["date"] <= "2024-01-31").all()
        assert out.attrs["research_clock"] == "2024-01-31"

    def test_end_bounds_reference_and_defaults_the_clock(self, signed):
        out = research.load(
            "etf_bars", ["SPY"], "2024-01-01", "2024-01-10", settings=signed
        )
        assert out["reference_date"].max() <= pd.Timestamp("2024-01-10")
        assert out.attrs["research_clock"] == "2024-01-10"

    def test_truncation_invariance(self, signed):
        full = research.load("etf_bars", ["SPY"], "2024-01-01", settings=signed)
        cut = research.load(
            "etf_bars",
            ["SPY"],
            "2024-01-01",
            research_clock="2024-01-19",
            settings=signed,
        )
        head = full[full["date"] <= "2024-01-19"].reset_index(drop=True)
        pd.testing.assert_frame_equal(cut, head)

    def test_missing_ids_are_reported_not_fetched(self, signed):
        out = research.load("etf_bars", ["SPY", "XLK"], "2024-01-01", settings=signed)
        assert out.attrs["missing"] == ["XLK"]

    def test_no_network(self, signed, monkeypatch):
        def refuse(*args, **kwargs):
            raise AssertionError("the research facade opened a socket")

        monkeypatch.setattr(socket.socket, "connect", refuse)
        out = research.load("etf_bars", ["SPY", "XLK"], "2024-01-01", settings=signed)
        assert not out.empty


class TestWide:
    def test_pivot_is_availability_by_id_and_stamped(self, signed):
        frames = research.load_wide(
            "etf_bars", ["SPY", "TLT"], "2024-01-01", fields=["close"], settings=signed
        )
        close = frames["close"]
        assert isinstance(close.index, pd.DatetimeIndex)
        assert list(close.columns) == ["SPY", "TLT"]
        assert close["TLT"].first_valid_index() == pd.Timestamp("2024-01-16")
        assert close.attrs["verification"]

    def test_same_day_backlog_keeps_the_later_session(self):
        frame = pd.DataFrame(
            {
                "date": pd.to_datetime(["2024-01-02", "2024-01-02"]),
                "reference_date": pd.to_datetime(["2023-12-29", "2024-01-02"]),
                "id": ["X", "X"],
                "value": [1.0, 2.0],
            }
        )
        assert research.wide(frame, "value").loc["2024-01-02", "X"] == 2.0

    def test_empty(self):
        out = research.wide(pd.DataFrame(columns=["date", "id", "value"]), "value")
        assert out.empty

    def test_a_futures_return_is_cut_by_publication_and_used_by_session(
        self, lake, monkeypatch
    ):
        """Friday's settle comes out on Sunday: known on Sunday, earned on Friday (G111)."""
        from alpha_research.quant_data.futures import returns

        _sign("databento/futures_chain/cme/1d")
        thu, fri, sun, mon = pd.to_datetime(
            ["2024-01-04", "2024-01-05", "2024-01-07", "2024-01-08"]
        )
        rows = pd.DataFrame(
            {"ret": [0.01, 0.02, 0.03], "source": "x", "available": [thu, sun, mon]},
            index=pd.DatetimeIndex([thu, fri, mon], name="date"),
        )
        monkeypatch.setattr(returns, "futures_returns", lambda *a, **k: rows)

        def read(clock):
            args = ("futures_returns", ["ES"], "2024-01-01", "2024-01-31", clock)
            return research.load_wide(*args, settings=lake)["ret"]["ES"]

        assert list(read("2024-01-31").index) == [thu, fri, mon]
        assert list(read(sun).index) == [thu, fri]
        assert list(read(fri).index) == [thu]  # not out yet on Friday's clock


# ------------------------------------------------- consumers on the facade


class TestConsumers:
    def test_review_price_loader_is_total_return_with_matching_open(
        self, signed, monkeypatch
    ):
        from alpha_research.review import pipeline

        monkeypatch.setattr(
            QuantDataSettings, "from_env", classmethod(lambda cls: signed)
        )
        px = pipeline.default_price_loader(["SPY", "TLT"], "2024-01-01", "2024-03-01")
        raw = research.load("etf_bars", ["SPY"], "2024-01-01", settings=signed)
        assert px["SPY"].iloc[0] == pytest.approx(raw["tr_index"].iloc[0])
        opens = px.attrs["open"]
        ratio = opens["SPY"] / px["SPY"]
        assert ratio.iloc[0] == pytest.approx(
            raw["open"].iloc[0] / raw["close"].iloc[0]
        )
        assert px.attrs["inception"]["TLT"] == pd.Timestamp("2024-01-16")
        assert px.attrs["verification"]
        # Inception is the first lake session, not the first session in the window.
        late = pipeline.default_price_loader(["SPY"], "2024-02-01", "2024-03-01")
        assert late.attrs["inception"]["SPY"] == pd.Timestamp("2024-01-02")

    def test_review_price_loader_refuses_tickers_outside_the_lake(
        self, signed, monkeypatch
    ):
        from alpha_research.review import pipeline

        monkeypatch.setattr(
            QuantDataSettings, "from_env", classmethod(lambda cls: signed)
        )
        with pytest.raises(pipeline.MissingLakeDataError, match="XLK"):
            pipeline.default_price_loader(["SPY", "XLK"], "2024-01-01", "2024-03-01")

    def test_review_macro_loader_is_as_of_aligned(self, signed, monkeypatch):
        from alpha_research.review import pipeline

        monkeypatch.setattr(
            QuantDataSettings, "from_env", classmethod(lambda cls: signed)
        )
        idx = pd.bdate_range("2024-01-02", "2024-02-29")
        out = pipeline.default_macro_loader(
            ["CPIAUCSL"], "2023-01-01", "2024-02-29", idx
        )
        s = out["CPIAUCSL"]
        assert s.index.equals(idx)
        assert s.loc["2024-01-12"] == 1.0  # Nov; Dec is not out until 01-15
        assert s.loc["2024-01-16"] == 2.0  # Dec
        assert s.loc["2024-02-29"] == 3.0  # Jan, available 02-15
        assert s.attrs["verification"]

    def test_signal_bundle_reads_through_the_facade(self, signed):
        from alpha_research.signals.bundle import LOADERS

        frames = LOADERS["etf_bars"](
            ["SPY"], pd.Timestamp("2024-01-01"), pd.Timestamp("2024-01-19"), signed
        )
        assert frames["tr_index"].index.max() <= pd.Timestamp("2024-01-19")
        assert frames["tr_index"].attrs["verification"]

    def test_signal_bundle_inherits_the_gate(self, lake):
        from alpha_research.signals.bundle import LOADERS

        with pytest.raises(research.UnverifiedDataError):
            LOADERS["fred"](
                ["CPIAUCSL"],
                pd.Timestamp("2023-01-01"),
                pd.Timestamp("2024-03-01"),
                lake,
            )
