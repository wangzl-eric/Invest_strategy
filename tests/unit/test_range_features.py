"""Range-vol and overnight-gap features (WP-1.4): known answers, the session
windows, same-contract gaps, the held-contract rule and truncation invariance,
on synthetic bars."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data.futures import range_features as rf

ES_OPEN, ES_CLOSE = "08:30", "15:00"  # America/Chicago


def _minutes(
    session: str, first: str = ES_OPEN, last: str = ES_CLOSE
) -> pd.DatetimeIndex:
    """Bar-open instants (UTC) in ``[first, last)`` of a session, Chicago time."""
    day = pd.Timestamp(session)
    idx = pd.date_range(f"{day.date()} {first}", f"{day.date()} {last}", freq="1min")
    return idx[:-1].tz_localize("America/Chicago").tz_convert("UTC")


def _bars(
    session: str,
    contract: str = "ESH2024",
    path=None,
    *,
    first: str = ES_OPEN,
    last: str = ES_CLOSE,
) -> pd.DataFrame:
    ts = _minutes(session, first, last)
    px = np.full(len(ts), 100.0) if path is None else np.asarray(path, dtype=float)
    return pd.DataFrame(
        {
            "trade_date": pd.Timestamp(session),
            "ts_event": ts,
            "contract": contract,
            "open": px,
            "high": px,
            "low": px,
            "close": px,
        }
    )


def _series(rows: list[tuple[str, str]]) -> pd.DataFrame:
    """A continuous series: (availability date = session, contract)."""
    dates = pd.to_datetime([d for d, _ in rows])
    return pd.DataFrame(
        {"reference_date": dates, "contract": [c for _, c in rows]},
        index=pd.DatetimeIndex(dates, name="date"),
    )


def _simulate(
    n: int,
    *,
    sigma: float = 0.20,
    overnight: float = 0.0,
    seed: int = 3,
    root_bars_per_day: int = 390,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """A driftless diffusion: ``sigma`` annual vol spread over the day session,
    plus an overnight jump of ``overnight`` annual vol."""
    rng = np.random.default_rng(seed)
    sessions = pd.bdate_range("2023-01-03", periods=n)
    minute_vol = sigma / np.sqrt(252 * root_bars_per_day)
    gap_vol = overnight / np.sqrt(252)
    level = np.log(100.0)
    frames = []
    for d in sessions:
        level += rng.normal(0.0, gap_vol) if gap_vol else 0.0
        steps = rng.normal(0.0, minute_vol, root_bars_per_day)
        opened = np.exp(level)
        path = np.exp(level + np.cumsum(steps))
        level = np.log(path[-1])
        ts = _minutes(str(d.date()))[:root_bars_per_day]
        frames.append(
            pd.DataFrame(
                {
                    "trade_date": d,
                    "ts_event": ts,
                    "contract": "ESH2030",
                    "open": np.r_[opened, path[:-1]],
                    "high": np.maximum(np.r_[opened, path[:-1]], path),
                    "low": np.minimum(np.r_[opened, path[:-1]], path),
                    "close": path,
                }
            )
        )
    series = _series(
        [("2022-12-30", "ESH2030")] + [(str(d.date()), "ESH2030") for d in sessions]
    )
    return pd.concat(frames, ignore_index=True), series


class TestHeldContract:
    def test_roll_takes_effect_the_session_after_it_is_known(self):
        series = _series(
            [
                ("2024-03-08", "ESH2024"),
                ("2024-03-11", "ESH2024"),
                ("2024-03-12", "ESM2024"),  # rolled at this settle
                ("2024-03-13", "ESM2024"),
            ]
        )
        sessions = pd.to_datetime(["2024-03-11", "2024-03-12", "2024-03-13"])
        held = rf.held_contracts(series, sessions).set_index("trade_date")["contract"]
        assert held.loc["2024-03-12"] == "ESH2024"
        assert held.loc["2024-03-13"] == "ESM2024"

    def test_session_before_the_first_known_row_is_dropped(self):
        series = _series([("2024-03-11", "ESH2024")])
        sessions = pd.to_datetime(["2024-03-11", "2024-03-12"])
        held = rf.held_contracts(series, sessions)
        assert list(held["trade_date"]) == [pd.Timestamp("2024-03-12")]

    def test_session_missing_from_the_chain_keeps_the_held_contract(self):
        series = _series([("2024-03-11", "ESH2024"), ("2024-03-13", "ESH2024")])
        sessions = pd.to_datetime(["2024-03-12"])  # no settle that day (VA-003)
        assert rf.held_contracts(series, sessions)["contract"].iloc[0] == "ESH2024"


class TestDayWindow:
    def test_bars_outside_the_window_are_excluded(self):
        day = _bars("2024-01-16", path=np.full(390, 100.0))
        early = _bars("2024-01-16", first="08:00", last="08:30", path=np.full(30, 50.0))
        late = _bars("2024-01-16", first="15:00", last="15:30", path=np.full(30, 200.0))
        out = rf.day_session_ohlc(pd.concat([early, day, late]), "ES")
        assert out["n_minutes"].iloc[0] == 390
        assert out["low"].iloc[0] == 100.0 and out["high"].iloc[0] == 100.0

    @pytest.mark.parametrize("session", ["2024-01-16", "2024-07-16"])
    def test_window_is_local_across_daylight_saving(self, session):
        out = rf.day_session_ohlc(_bars(session, path=np.full(390, 100.0)), "ES")
        assert out["n_minutes"].iloc[0] == 390

    def test_new_york_settlement_root(self):
        # CL: 09:00–14:30 ET, i.e. 330 minutes.
        ts = pd.date_range("2024-01-16 08:00", "2024-01-16 15:00", freq="1min")[:-1]
        ts = ts.tz_localize("America/New_York").tz_convert("UTC")
        bars = pd.DataFrame(
            {
                "trade_date": pd.Timestamp("2024-01-16"),
                "ts_event": ts,
                "contract": "CLH2024",
                "open": 70.0,
                "high": 70.0,
                "low": 70.0,
                "close": 70.0,
            }
        )
        assert rf.day_session_ohlc(bars, "CL")["n_minutes"].iloc[0] == 330

    def test_ohlc_are_first_max_min_last(self):
        path = np.full(390, 100.0)
        path[0], path[100], path[200], path[-1] = 101.0, 105.0, 95.0, 102.0
        row = rf.day_session_ohlc(_bars("2024-01-16", path=path), "ES").iloc[0]
        assert (row["open"], row["high"], row["low"], row["close"]) == (
            101.0,
            105.0,
            95.0,
            102.0,
        )

    def test_empty(self):
        assert rf.day_session_ohlc(pd.DataFrame(), "ES").empty


class TestKnownAnswers:
    @staticmethod
    def _one(o, h, low, c, prev=None):
        rows = pd.DataFrame(
            {
                "trade_date": [pd.Timestamp("2024-01-16")],
                "contract": ["ESH2024"],
                "open": [o],
                "high": [h],
                "low": [low],
                "close": [c],
                "n_minutes": [390],
                "var_rv5": [0.0],
                "prev_close": [prev],
            }
        )
        return rf.daily_features(rows).iloc[0]

    def test_parkinson_garman_klass_rogers_satchell(self):
        h, low = np.exp(0.02), np.exp(-0.02)
        c = np.exp(0.01)
        row = self._one(1.0, h, low, c)
        assert row["var_park"] == pytest.approx(0.04**2 / (4 * np.log(2)))
        assert row["var_gk"] == pytest.approx(
            0.5 * 0.04**2 - (2 * np.log(2) - 1) * 0.01**2
        )
        assert row["var_rs"] == pytest.approx(
            (0.02 - 0.01) * 0.02 + (-0.02 - 0.01) * (-0.02)
        )
        assert row["intraday"] == pytest.approx(0.01)

    def test_gap_is_log_open_over_previous_close(self):
        assert self._one(101.0, 102.0, 100.0, 101.0, prev=100.0)[
            "gap"
        ] == pytest.approx(np.log(1.01))

    def test_flat_session_has_zero_variance(self):
        row = self._one(100.0, 100.0, 100.0, 100.0)
        assert row[["var_park", "var_gk", "var_rs"]].sum() == 0.0

    def test_non_positive_prices_are_nan_not_inf(self):
        row = self._one(-5.0, 1.0, -37.0, -10.0, prev=1.0)
        assert np.isnan(row["var_park"]) and np.isnan(row["gap"])

    def test_rv5_sums_squared_bucket_returns_from_the_open(self):
        path = np.full(390, 100.0)
        path[3:] = 101.0  # one jump inside the first bucket; flat after
        row = rf.day_session_ohlc(_bars("2024-01-16", path=path), "ES").iloc[0]
        assert row["var_rv5"] == pytest.approx(np.log(1.01) ** 2)

    def test_thin_session_is_kept_with_nan_values(self):
        rows = pd.DataFrame(
            {
                "trade_date": [pd.Timestamp("2024-01-16")],
                "contract": ["SDAH2024"],
                "open": [10.0],
                "high": [11.0],
                "low": [9.0],
                "close": [10.0],
                "n_minutes": [rf.MIN_DAY_MINUTES - 1],
                "var_rv5": [0.01],
                "prev_close": [10.0],
            }
        )
        row = rf.daily_features(rows).iloc[0]
        assert np.isnan(row[rf.DAILY_FEATURES].astype(float)).all()


class TestGap:
    def test_a_roll_is_not_a_gap(self):
        # ESM trades 500 points above ESH; held switches on 01-17.
        bars = pd.concat(
            [
                _bars("2024-01-15", "ESH2024", np.full(390, 100.0)),
                _bars("2024-01-16", "ESH2024", np.full(390, 100.0)),
                _bars("2024-01-16", "ESM2024", np.full(390, 600.0)),
                _bars("2024-01-17", "ESM2024", np.full(390, 600.0)),
            ]
        )
        series = _series(
            [
                ("2024-01-12", "ESH2024"),
                ("2024-01-15", "ESH2024"),
                ("2024-01-16", "ESM2024"),
                ("2024-01-17", "ESM2024"),
            ]
        )
        out = rf.root_features(bars, series, "ES").set_index("date")
        assert out.loc["2024-01-17", "contract"] == "ESM2024"
        assert out.loc["2024-01-17", "prev_close"] == 600.0
        assert out.loc["2024-01-17", "gap"] == 0.0

    def test_no_previous_session_trade_means_no_gap(self):
        bars = pd.concat(
            [
                _bars("2024-01-15", "ESH2024"),
                # ESH does not trade on 01-16, ESM does (it defines the session)
                _bars("2024-01-16", "ESM2024"),
                _bars("2024-01-17", "ESH2024"),
            ]
        )
        series = _series([("2024-01-12", "ESH2024"), ("2024-01-17", "ESH2024")])
        out = rf.root_features(bars, series, "ES").set_index("date")
        assert np.isnan(out.loc["2024-01-17", "gap"])

    def test_partial_last_bar_session_is_dropped(self):
        # BARS-KI-1: bars run past the last settle in the lake.
        bars = pd.concat(
            [
                _bars("2024-01-15"),
                _bars("2024-01-16"),
                _bars("2024-01-17", first="08:30", last="08:40"),
            ]
        )
        series = _series([("2024-01-12", "ESH2024"), ("2024-01-16", "ESH2024")])
        out = rf.root_features(bars, series, "ES")
        assert out["date"].max() == pd.Timestamp("2024-01-16")


class TestEstimators:
    """On a simulated diffusion each estimator should recover the true vol."""

    def test_day_session_estimators_recover_sigma(self):
        bars, series = _simulate(252)
        out = rf.root_features(bars, series, "ES")
        for col in (
            "parkinson_21",
            "garman_klass_21",
            "rogers_satchell_21",
            "rv_5m_21",
        ):
            assert out[col].dropna().median() == pytest.approx(0.20, rel=0.12), col

    def test_gap_measures_are_zero_without_an_overnight_move(self):
        bars, series = _simulate(60)
        out = rf.root_features(bars, series, "ES")
        assert out["gap_vol_21"].dropna().max() == pytest.approx(0.0, abs=1e-6)

    def test_yang_zhang_includes_the_overnight_variance(self):
        bars, series = _simulate(252, sigma=0.15, overnight=0.15)
        out = rf.root_features(bars, series, "ES")
        total = np.sqrt(2) * 0.15
        assert out["yang_zhang_21"].dropna().median() == pytest.approx(total, rel=0.12)
        assert out["rogers_satchell_21"].dropna().median() == pytest.approx(
            0.15, rel=0.12
        )
        assert out["overnight_share_21"].dropna().median() == pytest.approx(
            0.5, abs=0.12
        )

    def test_gap_z_excludes_today(self):
        rows = pd.DataFrame({"gap": [0.01, -0.01] * 15 + [0.05]})
        for col in ("var_park", "var_gk", "var_rs", "var_rv5", "intraday"):
            rows[col] = 0.0001
        out = rf.trailing_features(rows)
        assert out["gap_z"].iloc[-1] == pytest.approx(5.0)

    def test_warm_up(self):
        bars, series = _simulate(30)
        out = rf.root_features(bars, series, "ES")
        assert out["parkinson_21"].iloc[: rf.MIN_PERIODS - 1].isna().all()
        assert out["parkinson_21"].iloc[rf.MIN_PERIODS - 1 :].notna().all()


def test_held_contract_without_bars_stays_nan():
    # The bars hold only c.0-c.2: a further-out held month has no bars. The
    # session is kept empty, never filled from a thinner contract.
    bars = pd.concat([_bars("2024-01-15", "GCG2024"), _bars("2024-01-16", "GCG2024")])
    series = _series([("2024-01-12", "GCJ2024"), ("2024-01-15", "GCJ2024")])
    out = rf.root_features(bars.assign(contract="GCG2024"), series, "ES")
    assert out["contract"].eq("GCJ2024").all()
    assert out["n_minutes"].isna().all()
    assert out[rf.DAILY_FEATURES].isna().all().all()


def test_truncation_invariance():
    bars, series = _simulate(80, overnight=0.10)
    full = rf.root_features(bars, series, "ES").reset_index(drop=True)
    cut = pd.Timestamp("2023-03-15")
    head = rf.root_features(
        bars[bars["trade_date"] <= cut], series[series.index <= cut], "ES"
    ).reset_index(drop=True)
    expected = full[full["date"] <= cut].reset_index(drop=True)
    assert len(head) == len(expected) > 40
    pd.testing.assert_frame_equal(head, expected, check_exact=False, rtol=1e-12)


def test_every_lake_root_has_a_day_open_before_its_settlement():
    from alpha_research.quant_data.futures.spec import get_spec

    for root, (clock, tz) in rf.DAY_OPEN.items():
        spec = get_spec(root)
        day = pd.Timestamp("2024-01-16")
        opened = pd.Timestamp(f"{day.date()} {clock}", tz=tz)
        closed = pd.Timestamp(
            f"{day.date()} {spec.settlement_time}", tz=spec.settlement_tz
        )
        assert (closed - opened) > pd.Timedelta(hours=4), root


@pytest.fixture
def bars_lake(tmp_path, monkeypatch):
    from alpha_research.quant_data.qconfig import QuantDataSettings

    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    root = tmp_path / "lake" / "clean" / "databento" / "bars" / "cme_futures" / "1m"
    for year, session in ((2023, "2023-12-29"), (2024, "2024-01-02")):
        part = root / "root=ES" / f"year={year}"
        part.mkdir(parents=True)
        _bars(session).assign(raw_symbol="ESH4").to_parquet(part / "part-000.parquet")
    other = root / "root=NQ" / "year=2024"
    other.mkdir(parents=True)
    _bars("2024-01-02").to_parquet(other / "part-000.parquet")
    return QuantDataSettings(
        data_lake_root=tmp_path / "lake",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "lake" / "x.duckdb",
    )


class TestLakeBars:
    def test_prunes_by_root_and_date_and_keeps_utc(self, bars_lake):
        from alpha_research.quant_data import lake

        out = lake.get_futures_bars(
            ["ES"],
            "2024-01-01",
            "2024-01-31",
            columns=["trade_date", "ts_event", "close"],
            settings=bars_lake,
        )
        assert len(out) == 390
        assert pd.to_datetime(out["trade_date"]).nunique() == 1
        first = pd.to_datetime(out["ts_event"], utc=True).min()
        assert first == pd.Timestamp("2024-01-02 14:30", tz="UTC")

    def test_empty_lake(self, tmp_path):
        from alpha_research.quant_data import lake
        from alpha_research.quant_data.qconfig import QuantDataSettings

        settings = QuantDataSettings(
            data_lake_root=tmp_path / "lake",
            meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
            duckdb_path=tmp_path / "x.duckdb",
        )
        assert lake.get_futures_bars(["ES"], settings=settings).empty


class TestFacadeKind:
    def _built(self, settings) -> pd.DataFrame:
        bars, series = _simulate(40)
        frame = rf.root_features(bars, series, "ES")
        rf._write(frame, rf._features_path(settings))
        return frame

    def test_gated_on_bars_and_chain(self, bars_lake):
        from alpha_research.quant_data import research

        self._built(bars_lake)
        with pytest.raises(research.UnverifiedDataError, match="cme_futures/1m"):
            research.load("futures_range_vol", ["ES"], settings=bars_lake)

    def test_read_through_the_facade_cuts_at_the_clock(self, bars_lake):
        from alpha_research.quant_data import research, tracker

        built = self._built(bars_lake)
        for slug in research.KINDS["futures_range_vol"].datasets(["ES"]):
            tracker.record("signoff", slug, "test", status="WARN")
        out = research.load(
            "futures_range_vol",
            ["ES"],
            "2023-01-01",
            research_clock="2023-02-15",
            settings=bars_lake,
        )
        assert out["date"].max() <= pd.Timestamp("2023-02-15")
        assert len(out) == (built["date"] <= "2023-02-15").sum()
        assert set(out["id"]) == {"ES"} and len(out.attrs["verification"]) == 2
        assert research.wide(out, "yang_zhang_21").columns.tolist() == ["ES"]

    def test_unbuilt_dataset_reports_the_root_missing(self, bars_lake):
        from alpha_research.quant_data import research, tracker

        for slug in research.KINDS["futures_range_vol"].datasets(["ES"]):
            tracker.record("signoff", slug, "test", status="WARN")
        out = research.load("futures_range_vol", ["ES"], settings=bars_lake)
        assert out.empty and out.attrs["missing"] == ["ES"]
