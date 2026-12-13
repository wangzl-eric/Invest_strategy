"""The VIX entries of the research facade (G130): when a value may be used, the contract count, what is refused."""

from __future__ import annotations

import pandas as pd
import pytest

from alpha_research.quant_data import research, tracker
from alpha_research.quant_data.qconfig import QuantDataSettings

VX = "cboe/futures_chain/vx/1d"
INDICES = "cboe/bars/vol_indices/1d"
ETP = "yfinance/bars/vix_etp/1d"


def _write(path, df):
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)


def _vx_rows() -> pd.DataFrame:
    expiries = ["2013-01-16", "2013-02-13", "2013-03-20"]
    days = ["2012-12-18", "2012-12-19", "2013-01-15", "2013-01-16", "2013-01-18"]
    rows = [
        (e, d, "M", 10.0 * (i + 1) + j)
        for i, e in enumerate(expiries)
        for j, d in enumerate(days)
        if d <= e
    ]
    rows.append(("2013-01-23", "2013-01-18", "W", 99.0))
    out = pd.DataFrame(
        rows, columns=["expiry", "trade_date", "duration_type", "settle"]
    )
    for col in ("expiry", "trade_date"):
        out[col] = pd.to_datetime(out[col])
    # February has no settle on 2013-01-15: March must stay the third contract
    gap = (out["expiry"] == "2013-02-13") & (out["trade_date"] == "2013-01-15")
    out["settle"] = out["settle"].mask(gap)
    return out.assign(total_volume=5.0, open_interest=7.0)


def _index_rows(days) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "session_date": pd.to_datetime(days),
            "close": [20.0 + i for i in range(len(days))],
        }
    )


def _etp_rows() -> pd.DataFrame:
    days = pd.to_datetime(["2015-05-19", "2015-05-20"])
    at_close = (days + pd.Timedelta(hours=16)).tz_localize("America/New_York")
    return pd.DataFrame(
        {
            "session_date": days,
            **{c: [10.0, 11.0] for c in ("open", "high", "low", "close", "tr_index")},
            "volume": [0, 900],
            "ret_total": [None, 0.1],
            "close_available_at": at_close.tz_convert("UTC"),
        }
    )


@pytest.fixture
def lake(tmp_path, monkeypatch) -> QuantDataSettings:
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    root = tmp_path / "lake" / "clean"
    _write(root / VX / "table=settlements" / "part-000.parquet", _vx_rows())
    daily = root / INDICES / "table=daily"
    _write(
        daily / "symbol=VIX" / "part-000.parquet",
        _index_rows(["2013-01-17", "2013-01-18"]),
    )
    _write(
        daily / "symbol=VVIX" / "part-000.parquet",
        _index_rows(["2006-11-13", "2006-11-14"]),
    )
    for symbol in ("UVXY", "VXZ"):
        _write(root / ETP / f"symbol={symbol}" / "part-000.parquet", _etp_rows())
    return QuantDataSettings(
        data_lake_root=tmp_path / "lake",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "lake" / "x.duckdb",
    )


@pytest.fixture
def signed(lake) -> QuantDataSettings:
    for slug in (VX, INDICES, ETP):
        tracker.record("signoff", slug, "test sign-off", status="WARN")
    return lake


def _vx(settings, ids=("VX1", "VX2", "VX3"), **kw) -> pd.DataFrame:
    return research.load(
        "vix_futures", list(ids), "2012-01-01", "2013-02-28", settings=settings, **kw
    )


@pytest.mark.parametrize(
    "kind, ids",
    [("vix_futures", ["VX1"]), ("vol_indices", ["VIX"]), ("vix_etp_bars", ["UVXY"])],
)
def test_each_entry_needs_its_own_signoff(lake, kind, ids):
    with pytest.raises(research.UnverifiedDataError, match="no sign-off"):
        research.load(kind, ids, "2005-01-01", settings=lake)


def test_a_settle_is_dated_the_next_exchange_session(signed):
    out = _vx(signed).set_index(["reference_date", "id"])["date"]
    assert out[(pd.Timestamp("2013-01-15"), "VX1")] == pd.Timestamp("2013-01-16")
    # Friday 2013-01-18 -> Tuesday: the Monday was Martin Luther King Day
    assert out[(pd.Timestamp("2013-01-18"), "VX1")] == pd.Timestamp("2013-01-22")


def test_the_clock_hides_the_settle_of_its_own_day(signed):
    out = _vx(signed, research_clock="2013-01-16")
    assert out["reference_date"].max() == pd.Timestamp("2013-01-15")


def test_contracts_are_counted_by_expiry_and_roll_on_the_expiry_day(signed):
    out = _vx(signed)
    settle = out.pivot(index="reference_date", columns="id", values="settle")
    assert settle.loc["2013-01-15", "VX1"] == 12.0  # January
    assert (
        settle.loc["2013-01-16", "VX1"] == 23.0
    )  # January expires: February is the front
    # a missing February settle is no row, and does not move March up
    assert pd.isna(settle.loc["2013-01-15", "VX2"])
    assert settle.loc["2013-01-15", "VX3"] == 32.0
    front = out[(out["id"] == "VX1") & (out["reference_date"] == "2013-01-16")].iloc[0]
    assert pd.Timestamp("1970-01-01") + pd.Timedelta(
        days=front["expiry_day"]
    ) == pd.Timestamp("2013-02-13")
    assert (front["volume"], front["open_interest"]) == (5.0, 7.0)


def test_no_contract_is_called_the_front_before_the_files_hold_it(signed):
    assert _vx(signed)["reference_date"].min() == pd.Timestamp("2012-12-19")


def test_weekly_contracts_are_left_out(signed):
    assert 99.0 not in set(_vx(signed)["settle"])


def test_unknown_contract_place(signed):
    with pytest.raises(KeyError, match="VX10"):
        _vx(signed, ids=("VX10",))


def test_index_close_is_dated_the_next_session_and_early_vvix_is_left_out(signed):
    out = research.load(
        "vol_indices", ["VIX", "VVIX"], "2005-01-01", "2013-01-31", settings=signed
    )
    vix = out[out["id"] == "VIX"]
    assert list(vix["date"]) == list(pd.to_datetime(["2013-01-18", "2013-01-22"]))
    assert list(out.loc[out["id"] == "VVIX", "reference_date"]) == [
        pd.Timestamp("2006-11-14")
    ]


@pytest.mark.parametrize("ids", [["VXZ"], ["vxz"], ["VIXY", "VXZ"]])
@pytest.mark.parametrize("allow", [False, True])
def test_vxz_is_refused_even_for_exploration(signed, ids, allow):
    with pytest.raises(research.UnverifiedDataError, match="ETP-KI-1"):
        research.load(
            "vix_etp_bars", ids, "2015-01-01", allow_unverified=allow, settings=signed
        )


def test_uvxy_volume_lost_by_the_split_adjustment_is_empty_not_zero(signed):
    out = research.load("vix_etp_bars", ["UVXY"], "2015-01-01", settings=signed)
    assert list(out["date"]) == list(pd.to_datetime(["2015-05-19", "2015-05-20"]))
    assert pd.isna(out["volume"].iloc[0]) and out["volume"].iloc[1] == 900
    assert list(out["close"]) == [10.0, 11.0]


def test_empty_lake_reports_missing(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    settings = QuantDataSettings(
        data_lake_root=tmp_path / "none",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "x.duckdb",
    )
    for kind, ids in (
        ("vix_futures", ["VX1"]),
        ("vol_indices", ["VIX"]),
        ("vix_etp_bars", ["VIXY"]),
    ):
        out = research.load(
            kind, ids, "2013-01-01", allow_unverified=True, settings=settings
        )
        assert out.attrs["missing"] == ids
