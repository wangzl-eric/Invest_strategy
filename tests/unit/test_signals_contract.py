"""Signal contract (WP-2.1): manifest, PIT bundle, registry validation, store."""

import json

import numpy as np
import pandas as pd
import pytest
from pydantic import ValidationError

from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.signals import registry
from alpha_research.signals.bundle import SignalBundle, load_bundle
from alpha_research.signals.registry import compute_scores, validate_scores
from alpha_research.signals.spec import SignalManifest, load_signal_manifest
from alpha_research.signals.store import load_scores, save_scores

pytestmark = pytest.mark.unit

BASE = dict(
    signal_id="tsmom_12_1_core",
    family="ts_momentum",
    scope="time_series",
    primary_horizon=21,
    signal_fn="tsmom_12_1",
    inputs=[{"kind": "etf_bars", "ids": ["spy", "tlt"]}],
    target_universe=["SPY", "TLT"],
    params={"lookback": 60, "skip": 5, "vol_window": 20},
)


def _manifest(**over) -> SignalManifest:
    return SignalManifest.model_validate({**BASE, **over})


# -- spec ---------------------------------------------------------------------


def test_manifest_normalises_ids_and_validates():
    m = _manifest()
    assert m.inputs[0].ids == ["SPY", "TLT"]
    with pytest.raises(ValidationError):
        _manifest(primary_horizon=10)
    with pytest.raises(ValidationError):
        _manifest(signal_id="Bad-Id")
    with pytest.raises(ValidationError):
        _manifest(target_universe=["SPY", "spy"])
    with pytest.raises(ValidationError):
        _manifest(scope="sideways")


def test_spec_hash_tracks_economics_not_identity():
    m = _manifest()
    renamed = _manifest(signal_id="other_name", description="x", idea_ids=["IDEA-001"])
    assert renamed.spec_hash() == m.spec_hash()
    assert _manifest(params={"lookback": 61}).spec_hash() != m.spec_hash()
    assert _manifest(primary_horizon=63).spec_hash() != m.spec_hash()
    reordered = _manifest(target_universe=["TLT", "SPY"])
    assert reordered.spec_hash() == m.spec_hash()


def test_load_signal_manifest_roundtrip(tmp_path):
    p = tmp_path / "signal.yaml"
    p.write_text(_manifest().to_yaml())
    assert load_signal_manifest(p).spec_hash() == _manifest().spec_hash()
    with pytest.raises(FileNotFoundError):
        load_signal_manifest(tmp_path / "missing.yaml")


# -- bundle -------------------------------------------------------------------


def _frame(start="2024-01-01", n=10, cols=("SPY",)):
    idx = pd.bdate_range(start, periods=n)
    return pd.DataFrame(np.arange(n * len(cols), dtype=float).reshape(n, -1), idx, cols)


def test_bundle_cuts_every_frame_at_the_clock():
    f = _frame()
    clock = f.index[4]
    b = SignalBundle(research_clock=clock, data={"etf_bars": {"close": f}})
    assert b.etf("close").index.max() == clock
    assert b.truncate(f.index[2]).etf("close").index.max() == f.index[2]
    # truncate never moves the clock forward
    assert b.truncate(f.index[-1]).research_clock == clock
    with pytest.raises(KeyError, match="has"):
        b.get("fred", "value")


@pytest.fixture
def lake(tmp_path):
    root = tmp_path / "lake"
    sessions = pd.bdate_range("2024-01-02", periods=6)
    for sym, px in (("SPY", 470.0), ("TLT", 98.0)):
        d = root / f"clean/yfinance/bars/etf_us/1d/symbol={sym}"
        d.mkdir(parents=True)
        bars = pd.DataFrame(
            {
                "session_date": sessions,
                "open": px,
                "high": px + 1,
                "low": px - 1,
                "close": px + np.arange(6),
                "volume": 1000,
                "ret_total": 0.001,
                "tr_index": 1 + np.arange(6) / 100,
                "close_available_at": (sessions + pd.Timedelta(hours=16))
                .tz_localize("America/New_York")
                .tz_convert("UTC"),
            }
        )
        bars.to_parquet(d / "part-000.parquet")
    d = root / "clean/fred/macro/global/native/series_id=DTB3"
    d.mkdir(parents=True)
    fred = pd.DataFrame(
        {
            "date": sessions,
            "value": [5.2, 5.21, 5.22, 5.23, 5.24, 5.25],
            # published the next morning: available one day after the reference
            "value_available_at": (sessions + pd.Timedelta(days=1, hours=9))
            .tz_localize("America/New_York")
            .tz_convert("UTC"),
        }
    )
    fred.to_parquet(d / "part-000.parquet")
    return QuantDataSettings(
        data_lake_root=root,
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=root / "x.duckdb",
    )


def test_load_bundle_keys_by_availability_and_respects_clock(lake):
    m = _manifest(
        inputs=[
            {"kind": "etf_bars", "ids": ["SPY", "TLT"]},
            {"kind": "fred", "ids": ["DTB3"]},
        ]
    )
    clock = pd.Timestamp("2024-01-05")  # Friday
    b = load_bundle(m.inputs, research_clock=clock, start="2024-01-01", settings=lake)
    close = b.etf("close")
    assert list(close.columns) == ["SPY", "TLT"]
    assert close.index.max() == clock
    assert close.loc["2024-01-05", "SPY"] == 473.0
    macro = b.macro()
    # Friday's DTB3 (reference 01-05) is not known until Saturday: excluded.
    assert macro.index.max() == clock
    assert macro.loc[clock, "DTB3"] == 5.22  # Thursday's print, known Friday
    assert "2024-01-02" not in macro.index  # Tuesday's print is keyed Wednesday


# -- registry -----------------------------------------------------------------


def test_compute_scores_runs_registered_signal_and_validates():
    idx = pd.bdate_range("2020-01-01", periods=200)
    rng = np.random.default_rng(0)
    tr = pd.DataFrame(
        np.exp(rng.normal(0, 0.01, (200, 2)).cumsum(axis=0)), idx, ["SPY", "TLT"]
    )
    b = SignalBundle(research_clock=idx[-1], data={"etf_bars": {"tr_index": tr}})
    scores = compute_scores(_manifest(target_universe=["SPY", "TLT", "GLD"]), b)
    assert list(scores.columns) == ["SPY", "TLT", "GLD"]
    assert scores["GLD"].isna().all() and scores["SPY"].notna().any()


def test_validate_scores_rejects_contract_breaches():
    clock = pd.Timestamp("2024-01-10")
    good = _frame(n=5)
    with pytest.raises(TypeError):
        validate_scores(good.reset_index(drop=True), ["SPY"], clock)
    with pytest.raises(ValueError, match="research clock"):
        validate_scores(_frame(n=20), ["SPY"], clock)
    with pytest.raises(ValueError, match="outside"):
        validate_scores(_frame(n=5, cols=("SPY", "QQQ")), ["SPY"], clock)
    with pytest.raises(ValueError, match="sorted"):
        validate_scores(good.iloc[::-1], ["SPY"], clock)
    with pytest.raises(ValueError, match="inf"):
        validate_scores(good.replace(0.0, np.inf), ["SPY"], clock)
    with pytest.raises(ValueError, match="all NaN"):
        validate_scores(good * np.nan, ["SPY"], clock)


def test_registry_refuses_duplicate_names_and_resolves_paths():
    registry.load_builtin()
    with pytest.raises(ValueError, match="already registered"):
        registry.signal("tsmom_12_1")(lambda b, p: None)
    fn = registry.resolve_signal_fn(
        "alpha_research.signals.library.momentum:tsmom_12_1"
    )
    assert fn is registry.signals()["tsmom_12_1"].fn
    with pytest.raises(KeyError, match="unknown signal"):
        registry.resolve_signal_fn("no_such_signal")
    with pytest.raises(ImportError):
        registry.resolve_signal_fn("alpha_research.signals.library.momentum:nope")


# -- store --------------------------------------------------------------------


def test_store_roundtrip(tmp_path):
    m = _manifest()
    scores = _frame(n=5, cols=("SPY", "TLT"))
    out = save_scores(m, scores, research_clock=scores.index[-1], root=tmp_path)
    assert out == tmp_path / m.signal_id / m.spec_hash()
    back = load_scores(m.signal_id, m.spec_hash(), root=tmp_path)
    pd.testing.assert_frame_equal(back, scores.rename_axis("date"), check_freq=False)
    meta = json.loads((out / "spec.json").read_text())
    assert meta["spec_hash"] == m.spec_hash() and meta["n_rows"] == 5
    with pytest.raises(FileNotFoundError):
        load_scores("nope", "0" * 64, root=tmp_path)


def test_futures_curve_loader_pivots_roots(monkeypatch, lake):
    import alpha_research.quant_data.futures.curve_features as cf

    idx = pd.bdate_range("2024-01-02", periods=4, name="date")

    def fake_curve(root, start, end, settings=None):
        return pd.DataFrame(
            {
                f: 1.0 if root == "CL" else 2.0
                for f in ("carry", "slope", "curvature", "roll_yield")
            },
            index=idx,
        )

    monkeypatch.setattr(cf, "futures_curve", fake_curve)
    m = _manifest(inputs=[{"kind": "futures_curve", "ids": ["CL", "GC"]}])
    b = load_bundle(m.inputs, research_clock=idx[2], settings=lake)
    assert list(b.curve("carry").columns) == ["CL", "GC"]
    assert b.curve().index.max() == idx[2]
    assert b.calendar.equals(idx[:3])
