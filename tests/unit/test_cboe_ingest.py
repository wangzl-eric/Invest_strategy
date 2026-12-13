"""Cboe index histories and VIX futures settlements (G106): parsing, ingest from a local folder, verifier checks.

The files are made up here with random numbers (nothing was downloaded). The index layout (a DATE header, then
OPEN/HIGH/LOW/CLOSE or one value column) and the VIX futures layout (``VX_<expiry>.csv`` with Trade Date ... Open
Interest) are ASSUMED, as the connector says; no Cboe page read states them. The one real number is VIX's record
close, 82.69 on 2020-03-16, which our lake's FRED VIXCLS also holds.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data import verify_cboe as ver
from alpha_research.quant_data.connectors import cboe_files as cboe
from alpha_research.quant_data.connectors import local_files
from alpha_research.quant_data.pipelines import ingest_cboe as ing
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.verify_kit import FAIL, PASS, SKIP, WARN

EXPIRIES = ["2020-02-19", "2020-03-18", "2020-04-15"]  # Wednesdays


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    return QuantDataSettings(
        data_lake_root=tmp_path / "lake",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "lake" / "x.duckdb",
    )


def _vix() -> pd.DataFrame:
    rng = np.random.default_rng(5)
    days = pd.bdate_range("1990-01-02", "2021-12-31")
    level = np.exp(
        np.clip(
            np.log(20) + np.cumsum(rng.normal(0, 0.03, len(days))),
            np.log(10),
            np.log(70),
        )
    )
    close = pd.Series(level, index=days).round(2)
    close[pd.Timestamp("2020-03-16")] = 82.69
    opened = (close.shift(1).bfill() * (1 + rng.normal(0, 0.01, len(days)))).round(2)
    wiggle = np.abs(rng.normal(0, 0.5, len(days)))
    return pd.DataFrame(
        {
            "OPEN": opened,
            "HIGH": (np.maximum(opened, close) + wiggle).round(2),
            "LOW": (np.minimum(opened, close) - wiggle).round(2),
            "CLOSE": close,
        }
    )


def _write_indices(root: Path, vix: pd.DataFrame) -> None:
    root.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(6)
    out = vix.copy()
    out.insert(0, "DATE", out.index.strftime("%m/%d/%Y"))
    (root / "VIX_History.csv").write_text(
        "A made-up preamble line\n" + out.to_csv(index=False)
    )
    nine = vix.loc["2011-01-03":].copy() * 0.95
    nine.insert(0, "DATE", nine.index.strftime("%Y-%m-%d"))
    nine.round(2).to_csv(root / "VIX9D_History.csv", index=False)
    vv = vix.loc["2007-01-03":, "CLOSE"]
    vvix = 80 + 2 * (vv - 20) + rng.normal(0, 0.3, len(vv))
    pd.DataFrame(
        {"DATE": vv.index.strftime("%m/%d/%Y"), "VVIX": vvix.clip(45, 250).round(2)}
    ).to_csv(root / "VVIX_History.csv", index=False)
    skew = pd.Series(rng.uniform(110, 150, len(vix)), index=vix.index)
    pd.DataFrame(
        {"DATE": vix.index.strftime("%m/%d/%Y"), "SKEW": skew.round(2)}
    ).to_csv(root / "SKEW_History.csv", index=False)


def _write_vx(root: Path, vix: pd.DataFrame, expiries=EXPIRIES) -> None:
    for expiry in expiries:
        end = pd.Timestamp(expiry)
        days = pd.bdate_range(end - pd.Timedelta(days=90), end)
        settle = vix["CLOSE"].reindex(days).ffill().to_numpy() + 1.0
        if end in vix.index:
            settle[-1] = vix.loc[end, "OPEN"]  # final settlement near the open
        frame = pd.DataFrame(
            {
                "Trade Date": days.strftime("%Y-%m-%d"),
                "Futures": f"F ({end:%b %Y})",
                "Open": settle - 0.2,
                "High": settle + 0.5,
                "Low": settle - 0.5,
                "Close": settle + 0.1,
                "Settle": settle,
                "Change": np.r_[0.0, np.diff(settle)],
                "Total Volume": 1000,
                "EFP": 0,
                "Open Interest": 5000,
            }
        ).round(4)
        frame.to_csv(root / f"VX_{expiry}.csv", index=False)


def _fred_vixcls(settings, vix: pd.DataFrame, shift: float = 0.0) -> None:
    path = (
        Path(settings.data_lake_root)
        / "clean"
        / "fred"
        / "macro"
        / "global"
        / "native"
        / "series_id=VIXCLS"
    )
    path.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        {"date": vix.index, "value": vix["CLOSE"].to_numpy() + shift}
    ).to_parquet(path / "part-000.parquet")


def _drop(settings) -> tuple[Path, pd.DataFrame]:
    root = local_files.inbox(settings, "cboe")
    vix = _vix()
    _write_indices(root, vix)
    _write_vx(root, vix)
    return root, vix


def test_index_files_in_both_layouts(tmp_path):
    vix = _vix()
    _write_indices(tmp_path, vix)
    full = cboe.parse_index_file(tmp_path / "VIX_History.csv")
    assert list(full.columns) == ["session_date", "open", "high", "low", "close"]
    assert full["session_date"].iloc[0] == pd.Timestamp(
        "1990-01-02"
    )  # found below the preamble
    one = cboe.parse_index_file(tmp_path / "SKEW_History.csv")
    assert one["open"].isna().all() and one["close"].notna().all()
    nine = cboe.parse_index_file(tmp_path / "VIX9D_History.csv")
    assert nine["session_date"].iloc[0] == pd.Timestamp(
        "2011-01-03"
    )  # ISO dates read too
    assert cboe.index_symbol(Path("VIX9D_History.csv")) == "VIX9D"
    assert cboe.index_symbol(Path("VX_2020-03-18.csv")) is None


def test_vx_expiry_from_the_file_name_or_the_last_row(tmp_path):
    vix = _vix()
    _write_vx(tmp_path, vix, expiries=["2020-03-18"])
    one = cboe.parse_vx_file(tmp_path / "VX_2020-03-18.csv")
    assert (one["expiry"] == pd.Timestamp("2020-03-18")).all()
    assert set(one["expiry_source"]) == {"file_name"} and "open_interest" in one
    (tmp_path / "VX_march.csv").write_text((tmp_path / "VX_2020-03-18.csv").read_text())
    other = cboe.parse_vx_file(tmp_path / "VX_march.csv")
    assert set(other["expiry_source"]) == {"last_trade_date"}
    (tmp_path / "VX_bad.csv").write_text("Trade Date,Futures,Close\n2020-03-18,F,20\n")
    with pytest.raises(ValueError, match="missing columns"):
        cboe.parse_vx_file(tmp_path / "VX_bad.csv")


def test_ingest_writes_two_datasets(settings, tmp_path):
    _drop(settings)
    manifests = ing.ingest_cboe(settings=settings)
    assert set(manifests) == {"indices", "vx"}
    assert manifests["indices"].condition["symbols"] == ["SKEW", "VIX", "VIX9D", "VVIX"]
    assert manifests["vx"].condition["contracts"] == 3
    assert set(ing.load_cboe_index(["VVIX"], settings=settings)["symbol"]) == {"VVIX"}
    assert len(ing.load_vx(settings)) == manifests["vx"].outputs["rows"]
    events = [
        json.loads(x)
        for x in (tmp_path / "tracker" / "ledger.jsonl").read_text().splitlines()
    ]
    assert [e["dataset"] for e in events] == [
        "cboe/bars/vol_indices/1d",
        "cboe/futures_chain/vx/1d",
    ]


def test_ingest_refuses_an_empty_folder(settings):
    local_files.inbox(settings, "cboe").mkdir(parents=True)
    with pytest.raises(FileNotFoundError, match="no <SYMBOL>_History.csv"):
        ing.ingest_cboe(settings=settings)


def test_verify_passes_with_fred_in_the_lake(settings, tmp_path):
    _, vix = _drop(settings)
    _fred_vixcls(settings, vix)
    ing.ingest_cboe(settings=settings)
    index, futures = ver.verify(settings, today="2026-12-12")
    assert index.status == PASS, [c.line() for c in index.items if c.status != PASS]
    assert index.get("vix_vs_fred_vixcls").detail["share"] == 1.0
    assert index.get("vix_record_close_2020_03_16").status == PASS
    assert futures.status == PASS, [c.line() for c in futures.items if c.status != PASS]
    assert futures.get("final_settle_vs_vix_open").detail["median_gap"] == 0.0
    assert (
        ver.finish(index, out=tmp_path / "r1") == 0
        and ver.finish(futures, out=tmp_path / "r2") == 0
    )


def test_verify_without_fred_skips_and_warns(settings):
    _drop(settings)
    ing.ingest_cboe(settings=settings)
    index, _ = ver.verify(settings, today="2026-12-12")
    assert index.get("vix_vs_fred_vixcls").status == SKIP
    assert index.status == WARN


def test_verify_fails_when_vix_disagrees_with_fred(settings):
    _, vix = _drop(settings)
    _fred_vixcls(settings, vix, shift=0.5)
    ing.ingest_cboe(settings=settings)
    index, _ = ver.verify(settings, today="2026-12-12")
    assert index.get("vix_vs_fred_vixcls").status == FAIL


def test_verify_fails_when_expiries_are_not_wednesdays(settings):
    root = local_files.inbox(settings, "cboe")
    vix = _vix()
    _write_indices(root, vix)
    _write_vx(root, vix, expiries=["2020-02-21", "2020-03-20", "2020-04-17"])  # Fridays
    ing.ingest_cboe(settings=settings)
    _, futures = ver.verify(settings, today="2026-12-12")
    assert futures.get("expiry_wednesday_or_tuesday").status == FAIL


def test_vix_against_fred_counts_matches():
    idx = pd.bdate_range("2020-01-01", periods=4)
    res = ver.vix_against_fred(
        pd.Series([10, 11, 12, 13.0], idx), pd.Series([10, 11, 12.5, 13.0], idx)
    )
    assert res["share"] == 0.75 and res["worst_dates"] == [str(idx[2].date())]


@pytest.mark.parametrize("module", [cboe, ing])
def test_ingest_modules_have_no_network_code(module):
    tree = ast.parse(Path(module.__file__).read_text())
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[0])
    assert not names & {
        "urllib",
        "requests",
        "http",
        "socket",
        "httpx",
        "aiohttp",
        "ftplib",
        "urllib3",
    }
