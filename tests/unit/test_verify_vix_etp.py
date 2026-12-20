"""VIX ETPs checked against the index rebuilt from VX settles (G117), in a made-up one-factor VIX world.

Every VX contract moves by the same daily x, so the short- and mid-term index both return x; each ETP returns its
leverage times x plus a little noise. A split Yahoo failed to record, or a leverage that did not change in 2018, must
fail.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data import verify_vix_etp as ver
from alpha_research.quant_data.connectors import local_files
from alpha_research.quant_data.connectors import yfinance_etf as yfe
from alpha_research.quant_data.pipelines import ingest_cboe, ingest_etf_bars
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.verify_kit import FAIL, PASS, WARN
from alpha_research.quant_data.vix_term import cfe_sessions

START, END = pd.Timestamp("2016-06-01"), pd.Timestamp("2019-12-31")
DAYS = cfe_sessions(START, END)
X = pd.Series(
    np.clip(np.random.default_rng(11).normal(0, 0.04, len(DAYS)), -0.12, 0.12),
    index=DAYS,
)
LEVERAGE = {
    "VIXY": (1.0, 1.0), "VXX": (1.0, 1.0), "VIXM": (1.0, 1.0), "VXZ": (1.0, 1.0),
    "SVXY": (-1.0, -0.5), "UVXY": (2.0, 1.5),
}  # fmt: skip


@pytest.fixture(scope="module")
def vx_lake(tmp_path_factory):
    """A lake with the VX settles only; each test adds its own ETPs."""
    base = tmp_path_factory.mktemp("vx")
    root = local_files.inbox(
        QuantDataSettings(
            data_lake_root=base / "lake",
            meta_db_url=f"sqlite:///{base / 'meta.db'}",
            duckdb_path=base / "lake" / "x.duckdb",
        ),
        "cboe",
    )
    root.mkdir(parents=True)
    level = 20 * (1 + X).cumprod()
    entries = []
    for month in pd.period_range("2016-07", "2020-09", freq="M"):
        friday = pd.date_range((month + 1).start_time, periods=31, freq="W-FRI")[
            2
        ]  # third Friday of the next month
        expiry = friday - pd.Timedelta(days=30)
        while expiry not in DAYS and expiry <= END:
            expiry -= pd.Timedelta(days=1)
        days = DAYS[(DAYS >= expiry - pd.Timedelta(days=260)) & (DAYS <= expiry)]
        if not len(days):
            continue
        settle = (level[days] * (1 + 0.01 * month.month)).round(6)
        pd.DataFrame(
            {
                "Trade Date": days.strftime("%Y-%m-%d"), "Futures": "x", "Open": settle, "High": settle, "Low": settle,
                "Close": settle, "Settle": settle, "Change": 0, "Total Volume": 10, "EFP": 0, "Open Interest": 10,
            }  # fmt: skip
        ).to_csv(root / f"VX_{expiry:%Y-%m-%d}.csv", index=False)
        entries.append(
            {
                "path": f"VX/VX_{expiry:%Y-%m-%d}.csv",
                "expire_date": f"{expiry:%Y-%m-%d}",
                "duration_type": "M",
            }
        )
    (root / "vx_list.json").write_text(json.dumps({"2019": entries}))
    return base


def _settings(base, tmp_path, monkeypatch) -> QuantDataSettings:
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    import shutil

    lake = tmp_path / "lake"
    shutil.copytree(base / "lake", lake)
    settings = QuantDataSettings(
        data_lake_root=lake,
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=lake / "x.duckdb",
    )
    ingest_cboe.ingest_cboe(settings=settings)
    return settings


def _yahoo(
    symbol: str, unrecorded_split: str | None = None, keep_old_leverage: bool = False
) -> pd.DataFrame:
    """Yahoo's history: split-adjusted closes and a recorded 1-for-4 reverse split on 2017-07-17."""
    days = DAYS if symbol != "VXX" else DAYS[DAYS >= "2018-01-25"]
    old, new = LEVERAGE[symbol]
    lev = np.where((days <= "2018-02-27") | keep_old_leverage, old, new)
    noise = np.random.default_rng(len(symbol)).normal(0, 0.001, len(days))
    ret = lev * X[days].to_numpy() + noise
    ret[0] = 0.0
    close = 50 * np.cumprod(1 + ret)
    splits = np.zeros(len(days))
    if unrecorded_split:
        close[days >= unrecorded_split] *= 4  # prices as traded, no split entry
    else:
        splits[days == pd.Timestamp("2017-07-17")] = 0.25
    return pd.DataFrame(
        {
            "Open": close, "High": close * 1.001, "Low": close * 0.999, "Close": close, "Adj Close": close,
            "Volume": 1000, "Dividends": 0.0, "Stock Splits": splits,
        },
        index=days.tz_localize("America/New_York"),
    )  # fmt: skip


def _ingest(settings, frames) -> None:
    ingest_etf_bars.ingest_etf_bars(
        list(frames),
        universe=ingest_etf_bars.VIX_UNIVERSE,
        fetch=lambda s: (
            yfe.normalize_history(frames[s]),
            {"first_trade_date": str(frames[s].index[0].date())},
        ),
        pause=0,
        settings=settings,
        today=str(END.date()),
    )


def test_every_product_tracks_its_index(vx_lake, tmp_path, monkeypatch):
    settings = _settings(vx_lake, tmp_path, monkeypatch)
    _ingest(settings, {s: _yahoo(s) for s in LEVERAGE})
    checks = ver.verify(settings, today=str(END.date()))
    bad = [c.line() for c in checks.items if c.status == FAIL]
    assert not bad
    for symbol in LEVERAGE:
        assert checks.get(f"{symbol}_tracks_index").status == PASS, checks.get(
            f"{symbol}_tracks_index"
        ).line()
        assert checks.get(f"{symbol}_unexplained_days").status == PASS
    svxy = checks.get("SVXY_tracks_index").detail["periods"]
    assert [p["leverage"] for p in svxy] == [-1.0, -0.5]
    assert svxy[1]["slope"] == pytest.approx(-0.5, abs=0.01)
    assert checks.get("UVXY_split_days").detail["splits_compared"] == {
        "2017-07-17": 0.25
    }
    assert checks.get("UVXY_split_days").status == PASS
    fit = checks.get("VIXY_tracks_index").detail
    assert (
        fit["settled_15_min_after_the_close"]["corr"] > 0.99
        and fit["settled_at_the_close"]["corr"] is None
    )
    assert checks.get("VIXY_volume").status == PASS
    out = settings.data_lake_root / "clean/yfinance/bars"
    assert (out / "vix_etp/1d/symbol=VIXY/part-000.parquet").exists() and not (
        out / "etf_us"
    ).exists()


def test_an_unrecorded_split_and_a_missed_leverage_change_fail(
    vx_lake, tmp_path, monkeypatch
):
    settings = _settings(vx_lake, tmp_path, monkeypatch)
    frames = {s: _yahoo(s) for s in LEVERAGE}
    frames["UVXY"] = _yahoo("UVXY", unrecorded_split="2018-09-18")
    frames["SVXY"] = _yahoo("SVXY", keep_old_leverage=True)
    _ingest(settings, frames)
    checks = ver.verify(settings, today=str(END.date()))
    uvxy = checks.get("UVXY_unexplained_days")
    assert uvxy.status == FAIL and uvxy.detail["days"] == ["2018-09-18"]
    svxy = checks.get("SVXY_tracks_index")
    assert svxy.status == FAIL and svxy.detail["periods"][1]["slope"] == pytest.approx(
        -1.0, abs=0.02
    )
    assert checks.status == FAIL


def test_volume_flags_idle_sessions_and_yahoo_rounding():
    """VXZ-like: no trades for two weeks. UVXY-like: splits of 1:1000 in all leave the early volume at zero."""
    days = pd.bdate_range("2018-01-02", periods=60)
    none = pd.Series(dtype="float64")
    status, detail = ver.grade_volume(
        pd.Series([0] * 10 + [500] * 50, index=days), none
    )
    assert status == WARN
    assert detail == {
        "rounded_away_until": None,
        "sessions_without_a_trade": {"2018": 10},
    }

    volume = pd.Series([0] * 20 + [3000] * 40, index=days)
    splits = pd.Series([0.001], index=[days[20]])
    status, detail = ver.grade_volume(volume, splits)
    assert status == WARN
    assert detail == {
        "rounded_away_until": str(days[19].date()),
        "sessions_without_a_trade": {},
    }
    assert ver.grade_volume(volume + 1000, none)[0] == PASS
