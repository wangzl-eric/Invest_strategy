"""AQR Data Library workbooks (G106): sheet parsing, ingest from a local folder, and the verifier's checks.

The workbooks are made up here with random numbers (nothing was downloaded; no AQR value is copied). No AQR page
states the sheet layout, so it is ASSUMED, as the connector says: description rows, a header row starting with
DATE, one row per month. File names follow the dataset pages' Excel links.
"""

from __future__ import annotations

import ast
import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from openpyxl import Workbook

from alpha_research.quant_data import verify_aqr as ver
from alpha_research.quant_data.connectors import aqr_library as aqr
from alpha_research.quant_data.connectors import local_files
from alpha_research.quant_data.pipelines import ingest_aqr as ing
from alpha_research.quant_data.pipelines import ingest_ken_french as kf_ing
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.verify_kit import FAIL, PASS, SKIP, WARN


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    return QuantDataSettings(
        data_lake_root=tmp_path / "lake",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "lake" / "x.duckdb",
    )


def _months(start: str, end: str) -> pd.DatetimeIndex:
    return pd.date_range(
        start, end, freq=pd.offsets.MonthEnd()
    )  # "ME" is missing in pandas 2.1


def _exact(z: np.ndarray, mean: float, sd: float) -> np.ndarray:
    z = (z - z.mean()) / z.std(ddof=1)
    return mean + sd * z


def _sheet(
    wb: Workbook,
    title: str,
    header: list[str],
    index,
    columns: list[np.ndarray],
    text_dates=False,
):
    ws = wb.create_sheet(title)
    ws.append([f"{title}: a made-up test sheet"])
    for _ in range(16):
        ws.append([])
    ws.append(["Monthly returns, made up"])
    ws.append(header)
    for i, when in enumerate(index):
        cell = when.strftime("%m/%d/%Y") if text_dates else when.to_pydatetime()
        ws.append([cell, *[None if np.isnan(c[i]) else float(c[i]) for c in columns]])
    ws.append([])
    ws.append(["A footnote below the data that is not a date"])


def _tsmom_book(path: Path, sharpe: float = 1.25, scale: float = 1.0) -> None:
    rng = np.random.default_rng(7)
    idx = _months("1985-01-31", "2012-12-31")
    sd = 0.12 / np.sqrt(12)
    paper = (idx <= "2009-12-31").sum()
    main = np.concatenate(
        [
            _exact(rng.normal(size=paper), sharpe * 0.12 / 12, sd),
            rng.normal(0.005, sd, len(idx) - paper),
        ]
    )
    legs = [rng.normal(0.005, 0.05, len(idx)) for _ in range(4)]
    legs[0][:12] = np.nan  # a leg that starts later
    wb = Workbook()
    wb.remove(wb.active)
    cols = ["DATE", "TSMOM", "TSMOM^CM", "TSMOM^EQ", "TSMOM^FI", "TSMOM^FX"]
    _sheet(wb, "TSMOM Factors", cols, idx, [main * scale] + [x * scale for x in legs])
    ws = wb.create_sheet("Sources and Definitions")
    ws.append(["Sources: made up for a test."])
    wb.save(path)


def _bab_book(
    path: Path, factors: dict[str, np.ndarray], idx: pd.DatetimeIndex
) -> None:
    rng = np.random.default_rng(11)
    wb = Workbook()
    wb.remove(wb.active)
    _sheet(
        wb,
        "BAB Factors",
        ["DATE", "AUS", "USA", "Global"],
        idx,
        [rng.normal(0.007, 0.03, len(idx)) for _ in range(3)],
    )
    _sheet(
        wb,
        "MKT",
        ["DATE", "USA", "Global"],
        idx,
        [factors["MKT"], factors["MKT"] * 0.8],
        text_dates=True,
    )
    for sheet in ("SMB", "HML FF", "UMD"):
        _sheet(wb, sheet, ["DATE", "USA"], idx, [factors[sheet]])
    _sheet(wb, "ME(t-1)", ["DATE", "USA"], idx, [rng.normal(20000, 100, len(idx))])
    wb.save(path)


def _french_monthly(
    settings, factors: dict[str, np.ndarray], idx: pd.DatetimeIndex
) -> None:
    """French tables in the same lake: the 3-factor and momentum files, monthly only."""
    root = local_files.inbox(settings, "ken_french")
    root.mkdir(parents=True, exist_ok=True)
    stamp = [f"{d.year}{d.month:02d}" for d in idx]
    rows = [",Mkt-RF,SMB,HML,RF"] + [
        f"{s},{m * 100:.2f},{b * 100:.2f},{h * 100:.2f},0.30"
        for s, m, b, h in zip(stamp, factors["MKT"], factors["SMB"], factors["HML FF"])
    ]
    (root / "F-F_Research_Data_Factors.CSV").write_text("\n".join(rows) + "\n")
    mom = [",Mom   "] + [f"{s},{u * 100:.2f}" for s, u in zip(stamp, factors["UMD"])]
    (root / "F-F_Momentum_Factor.CSV").write_text("\n".join(mom) + "\n")
    kf_ing.ingest_ken_french(settings=settings)


def _drop(settings, sharpe=1.25, scale=1.0, market_corr=True) -> Path:
    root = local_files.inbox(settings, "aqr")
    root.mkdir(parents=True, exist_ok=True)
    _tsmom_book(
        root / "Time-Series-Momentum-Factors-Monthly.xlsx", sharpe=sharpe, scale=scale
    )
    idx = _months("1990-01-31", "2012-12-31")
    rng = np.random.default_rng(3)
    factors = {
        name: rng.normal(0.005, 0.04, len(idx))
        for name in ("MKT", "SMB", "HML FF", "UMD")
    }
    _bab_book(
        root / "Betting-Against-Beta-Equity-Factors-Monthly (1).xlsx", factors, idx
    )
    (root / "notes.txt").write_text("not a workbook")
    french = dict(factors)
    if not market_corr:
        french["MKT"] = rng.normal(0.007, 0.045, len(idx))
    _french_monthly(settings, french, idx)
    return root


def test_parse_sheet_finds_the_date_row_and_stops_at_the_first_blank(tmp_path):
    raw = pd.DataFrame(
        [
            ["Title", None, None],
            [None, None, None],
            ["DATE", "USA", "Global"],
            [datetime(1990, 1, 31), 0.01, 0.02],
            ["02/28/1990", "", 0.03],
            [32963, 0.02, None],  # an Excel serial date, 1990-03-31
            [None, None, None],
            ["Footnote", None, None],
        ]
    )
    long = aqr.parse_sheet(raw, "x")
    assert sorted(long["date"].unique()) == list(
        pd.to_datetime(["1990-01-31", "1990-02-28", "1990-03-31"])
    )
    assert len(long) == 4  # blanks left out
    assert aqr.parse_sheet(pd.DataFrame([["Sources"], ["text"]]), "x") is None


def test_parse_sheet_refuses_text_in_a_value_cell():
    raw = pd.DataFrame([["DATE", "USA"], [datetime(1990, 1, 31), "n.a."]])
    with pytest.raises(ValueError, match="not numbers"):
        aqr.parse_sheet(raw, "x")


def test_file_names_map_to_tables():
    assert (
        aqr.table_for(Path("Time-Series-Momentum-Factors-Monthly.xlsx"))
        == "tsmom_monthly"
    )
    assert (
        aqr.table_for(Path("Betting-Against-Beta-Equity-Factors-Daily (2).xlsx"))
        == "bab_daily"
    )
    assert (
        aqr.table_for(Path("Century-of-Factor-Premia-Monthly.xlsx"))
        == "century_monthly"
    )
    assert aqr.table_for(Path("Something-Else.xlsx")) is None


def test_ingest_writes_long_tables_and_lists_what_it_skipped(settings, tmp_path):
    _drop(settings)
    manifest = ing.ingest_aqr(settings=settings)
    assert manifest.status == "success"
    assert set(k for k, v in manifest.outputs.items() if isinstance(v, dict)) == {
        "tsmom_monthly",
        "bab_monthly",
    }
    assert manifest.condition["skipped_files"] == ["notes.txt"]
    assert manifest.condition["skipped_sheets"]["tsmom_monthly"] == [
        "Sources and Definitions"
    ]
    mkt = ing.load_aqr("bab_monthly", sheet="MKT", settings=settings)
    assert set(mkt["series"]) == {"USA", "Global"}
    assert mkt["date"].min() == pd.Timestamp("1990-01-31")  # read from text dates
    tsmom = ing.load_aqr("tsmom_monthly", settings=settings)
    assert tsmom[tsmom["series"] == "TSMOM^CM"]["date"].min() == pd.Timestamp(
        "1986-01-31"
    )
    events = [
        json.loads(x)
        for x in (tmp_path / "tracker" / "ledger.jsonl").read_text().splitlines()
    ]
    assert (
        events[-1]["dataset"] == "aqr/factors/library/native"
        and events[-1]["status"] == "success"
    )


def test_two_downloads_of_one_dataset_are_refused(settings):
    root = _drop(settings)
    _tsmom_book(root / "Time-Series-Momentum-Factors-Monthly (1).xlsx")
    with pytest.raises(ValueError, match="two files give tsmom_monthly"):
        ing.ingest_aqr(settings=settings)


def test_verify_passes_and_matches_the_paper_and_french(settings, tmp_path):
    _drop(settings)
    ing.ingest_aqr(settings=settings, stamp="20130215T000000Z")
    checks = ver.verify(settings, today="2026-12-12")
    assert checks.status == PASS, [c.line() for c in checks.items if c.status != PASS]
    stats = checks.get("tsmom_vs_paper").detail
    assert stats["months"] == 300 and abs(stats["sharpe"] - 1.25) < 1e-9
    assert checks.get("bab_monthly_MKT_vs_french").detail["corr"] > 0.999
    assert ver.finish(checks, out=tmp_path / "report") == 0
    assert (
        "TSMOM^CM" not in (tmp_path / "report" / "report.md").read_text()
    )  # no rows of AQR data in a report


def test_low_sharpe_only_warns_and_percent_units_fail(settings):
    _drop(settings, sharpe=0.5, scale=100.0)
    ing.ingest_aqr(settings=settings, stamp="20130215T000000Z")
    checks = ver.verify(settings, today="2026-12-12", french=False)
    assert checks.get("tsmom_vs_paper").status == WARN
    assert checks.get("scale_tsmom_monthly").status == FAIL
    assert (
        checks.get("scale_bab_monthly").status == PASS
    )  # ME(t-1) is left out of the scale check


def test_a_market_unrelated_to_french_fails(settings):
    _drop(settings, market_corr=False)
    ing.ingest_aqr(settings=settings, stamp="20130215T000000Z")
    checks = ver.verify(settings, today="2026-12-12")
    assert checks.get("bab_monthly_MKT_vs_french").status == FAIL
    assert checks.get("bab_monthly_UMD_vs_french").status in (
        WARN,
        PASS,
        SKIP,
    )  # never FAIL


def test_stale_download_warns(settings):
    _drop(settings)
    ing.ingest_aqr(settings=settings, stamp="20261212T000000Z")
    checks = ver.verify(settings, today="2026-12-12", french=False)
    assert checks.get("fresh_at_ingest").status == WARN


@pytest.mark.parametrize("module", [aqr, ing])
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
