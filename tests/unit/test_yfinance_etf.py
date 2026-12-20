"""yfinance ETF connector + ingest pipeline (WP-1.1a): un-adjustment, total
return, snapshot revisions, and the fail-closed ingest — all on synthetic
vendor frames, never the network."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data.connectors import yfinance_etf as yfe
from alpha_research.quant_data.pipelines import ingest_etf_bars as pipe
from alpha_research.quant_data.qconfig import QuantDataSettings

DATES = pd.bdate_range("2020-01-02", periods=8)

# Truth as traded: a 2:1 split on day 3, a 1:4 reverse split on day 6, and a
# 0.50 dividend (per share outstanding at the time) on day 4.
RAW_CLOSE = np.array([100.0, 102.0, 104.0, 52.5, 53.0, 52.0, 210.0, 212.0])
RAW_VOLUME = np.array([1000, 1100, 1200, 2500, 2400, 2300, 600, 650])
SPLITS = {3: 2.0, 6: 0.25}
DIVS = {4: 0.50}


def vendor_frame(asof: int = len(DATES)) -> pd.DataFrame:
    """What Yahoo would serve on day ``asof``: history split-adjusted to the
    share count after every split known by then."""
    n = asof
    f = np.ones(n)
    for i in range(n):
        f[i] = np.prod([r for d, r in SPLITS.items() if i < d < n])
    close = RAW_CLOSE[:n] / f
    div = np.array([DIVS.get(i, 0.0) for i in range(n)]) / f
    idx = pd.DatetimeIndex(DATES[:n]).tz_localize("America/New_York")
    return pd.DataFrame(
        {
            "Open": close * 0.99,
            "High": close * 1.01,
            "Low": close * 0.98,
            "Close": close,
            "Adj Close": close,
            "Volume": (RAW_VOLUME[:n] * f).astype(int),
            "Dividends": div,
            "Stock Splits": [SPLITS.get(i, 0.0) for i in range(n)],
        },
        index=idx,
    )


def test_normalize_history_fills_defaults():
    snap = yfe.normalize_history(vendor_frame())
    assert list(snap.columns) == list(yfe.SNAPSHOT_COLUMNS)
    assert snap["session_date"].dt.tz is None
    assert (snap["capital_gain"] == 0).all()
    assert snap["split_ratio"].tolist() == [1, 1, 1, 2, 1, 1, 0.25, 1]


def test_build_clean_recovers_prices_as_traded():
    bars, actions = yfe.build_clean(yfe.normalize_history(vendor_frame()))
    np.testing.assert_allclose(bars["close"], RAW_CLOSE)
    assert bars["volume"].tolist() == RAW_VOLUME.tolist()
    assert actions["ex_date"].tolist() == [DATES[3], DATES[4], DATES[6]]
    assert actions.set_index("ex_date").loc[DATES[4], "dividend"] == pytest.approx(0.5)
    assert actions["split_ratio"].tolist() == [2.0, 1.0, 0.25]


def test_total_return_is_split_neutral_and_reinvests_dividends():
    bars, _ = yfe.build_clean(yfe.normalize_history(vendor_frame()))
    r = bars["ret_total"]
    assert np.isnan(r.iloc[0])
    # split days: raw close halves / quadruples, total return does not jump
    assert r.iloc[3] == pytest.approx(52.5 * 2 / 104.0 - 1)
    assert r.iloc[6] == pytest.approx(210.0 * 0.25 / 52.0 - 1)
    assert r.iloc[4] == pytest.approx((53.0 + 0.5) / 52.5 - 1)
    assert bars["tr_index"].iloc[0] == pytest.approx(100.0)
    np.testing.assert_allclose(
        bars["tr_index"].iloc[1:].to_numpy(),
        100.0 * np.cumprod(1 + r.iloc[1:].to_numpy()),
    )
    avail = bars["close_available_at"].iloc[0]
    assert str(avail.tz) == "UTC" and avail.hour == 21  # 16:00 ET in January


@pytest.mark.parametrize("asof", [3, 5, 7])
def test_earlier_vendor_snapshots_give_the_same_history(asof):
    """Truncation invariance across vendor snapshots: a later split re-scales
    Yahoo's whole history, but the as-traded bars and the TR index for the
    sessions both snapshots cover are unchanged."""
    early, _ = yfe.build_clean(yfe.normalize_history(vendor_frame(asof)))
    full, _ = yfe.build_clean(yfe.normalize_history(vendor_frame()))
    cols = ["open", "high", "low", "close", "volume", "ret_total", "tr_index"]
    pd.testing.assert_frame_equal(early[cols], full[cols].iloc[:asof])


def test_revisions_ignore_new_splits_but_catch_changed_values():
    old = yfe.normalize_history(vendor_frame(5))
    new = yfe.normalize_history(vendor_frame())
    assert yfe.revisions(old, new).empty  # day-6 split re-scales history only

    edited = new.copy()
    edited.loc[1, "close"] *= 1.01
    edited.loc[4, "dividend"] = 0.0
    rev = yfe.revisions(old, edited.drop(index=2))
    got = dict(zip(rev["session_date"], rev["fields"]))
    assert got == {DATES[1]: "close", DATES[2]: "deleted", DATES[4]: "dividend"}


def test_snapshot_sha256_is_content_hash():
    a = yfe.normalize_history(vendor_frame())
    b = a.copy()
    assert yfe.snapshot_sha256(a) == yfe.snapshot_sha256(b)
    b.loc[0, "close"] += 0.01
    assert yfe.snapshot_sha256(a) != yfe.snapshot_sha256(b)


# ---------------------------------------------------------------- pipeline


@pytest.fixture
def lake(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    return QuantDataSettings(
        data_lake_root=tmp_path / "lake",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "lake" / "research.duckdb",
    )


def _fetcher(frames):
    def fetch(sym):
        if isinstance(frames[sym], Exception):
            raise frames[sym]
        return yfe.normalize_history(frames[sym]), {
            "first_trade_date": str(DATES[0].date())
        }

    return fetch


def test_ingest_writes_snapshot_clean_layers_and_manifest(lake, tmp_path):
    fetch = _fetcher({"AAA": vendor_frame(5), "BBB": vendor_frame()})
    m = pipe.ingest_etf_bars(
        ["AAA", "BBB"], fetch=fetch, pause=0, settings=lake, today="2026-10-17"
    )
    assert m.status == "success"
    assert m.outputs["rows"] == 13 and m.outputs["symbols"] == 2
    clean = lake.data_lake_root / "clean/yfinance"
    bars = pd.read_parquet(clean / "bars/etf_us/1d/symbol=BBB/part-000.parquet")
    np.testing.assert_allclose(bars["close"], RAW_CLOSE)
    assert (clean / "corporate_actions/etf_us/1d/symbol=AAA/part-000.parquet").exists()
    raw = lake.data_lake_root / "raw/yfinance/bars/etf_us/1d/ingest=2026-10-17"
    assert sorted(p.name for p in raw.glob("*.parquet")) == [
        "AAA.parquet",
        "BBB.parquet",
    ]
    saved = json.loads((clean / "bars/etf_us/1d/_ingest_manifest.json").read_text())
    assert saved["anomalies"] == {
        "revised_sessions": 0,
        "deleted_sessions": 0,
        "start_not_inception": 0,
    }
    ledger = (tmp_path / "tracker/ledger.jsonl").read_text().splitlines()
    kinds = [json.loads(line)["dataset"] for line in ledger]
    assert kinds == ["yfinance/bars/etf_us/1d", "yfinance/corporate_actions/etf_us/1d"]


def test_second_ingest_reports_vendor_revisions(lake):
    pipe.ingest_etf_bars(
        ["AAA"],
        fetch=_fetcher({"AAA": vendor_frame(5)}),
        pause=0,
        settings=lake,
        today="2026-10-16",
    )
    revised = vendor_frame()
    revised.iloc[1, revised.columns.get_loc("Close")] *= 1.02
    m = pipe.ingest_etf_bars(
        ["AAA"],
        fetch=_fetcher({"AAA": revised}),
        pause=0,
        settings=lake,
        today="2026-10-17",
    )
    assert m.anomalies["revised_sessions"] == 1
    assert m.files[0]["previous_snapshot"] == "ingest=2026-10-16"


def test_a_symbols_run_keeps_the_other_symbols_in_the_manifest(lake):
    """ETF-KI-1: adding symbols must not drop the rest from the manifest verify_etf walks."""
    pipe.ingest_etf_bars(
        ["AAA", "BBB"],
        fetch=_fetcher({"AAA": vendor_frame(5), "BBB": vendor_frame()}),
        pause=0,
        settings=lake,
        today="2026-10-16",
    )
    m = pipe.ingest_etf_bars(
        ["CCC"],
        fetch=_fetcher({"CCC": vendor_frame()}),
        pause=0,
        settings=lake,
        today="2026-10-17",
    )
    assert [f["symbol"] for f in m.files] == ["AAA", "BBB", "CCC"]
    snaps = {f["symbol"]: f["snapshot"] for f in m.files}
    assert snaps["AAA"] == "ingest=2026-10-16/AAA.parquet"  # the original snapshot
    assert m.outputs["symbols"] == 3 and m.outputs["this_run"]["symbols"] == 1
    assert m.outputs["rows"] == sum(f["rows"] for f in m.files)
    assert m.request["carried_over"]["symbols"] == ["AAA", "BBB"]
    # re-ingesting a symbol replaces its entry rather than duplicating it
    m2 = pipe.ingest_etf_bars(
        ["AAA"],
        fetch=_fetcher({"AAA": vendor_frame()}),
        pause=0,
        settings=lake,
        today="2026-10-18",
    )
    assert sorted(f["symbol"] for f in m2.files) == ["AAA", "BBB", "CCC"]
    assert {f["symbol"]: f["snapshot"] for f in m2.files}["AAA"].startswith(
        "ingest=2026-10-18"
    )


def test_one_failed_symbol_fails_the_run_and_writes_nothing(lake):
    fetch = _fetcher({"AAA": vendor_frame(), "BBB": ConnectionError("rate limited")})
    with pytest.raises(RuntimeError, match="BBB"):
        pipe.ingest_etf_bars(["AAA", "BBB"], fetch=fetch, pause=0, settings=lake)
    clean = lake.data_lake_root / "clean/yfinance/bars/etf_us/1d"
    assert not list(clean.glob("symbol=*"))
    saved = json.loads((clean / "_ingest_manifest.json").read_text())
    assert saved["status"] == "failed"


def test_load_universe_flattens_and_dedupes(tmp_path):
    f = tmp_path / "u.yaml"
    f.write_text("a:\n  x: [spy, TLT]\n  y: [GLD]\ncash: [BIL, SPY]\n")
    assert pipe.load_universe(f) == ["SPY", "TLT", "GLD", "BIL"]
    assert "SGOV" in pipe.load_universe()


def test_another_universe_is_its_own_dataset(lake):
    """G117: the VIX ETPs never enter ``etf_us``, whose sign-off does not cover them."""
    m = pipe.ingest_etf_bars(
        ["AAA"],
        universe=pipe.VIX_UNIVERSE,
        fetch=_fetcher({"AAA": vendor_frame(5)}),
        pause=0,
        settings=lake,
        today="2026-10-17",
    )
    assert m.dataset == "yfinance/bars/vix_etp/1d"
    clean = lake.data_lake_root / "clean/yfinance"
    assert (clean / "bars/vix_etp/1d/symbol=AAA/part-000.parquet").exists()
    assert (clean / "corporate_actions/vix_etp/1d/symbol=AAA/part-000.parquet").exists()
    assert not (clean / "bars/etf_us").exists()
