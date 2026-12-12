"""Ken French factor files (G106): block parsing, ingest from a local folder, and the verifier's checks.

The fixture files are made up here with random numbers (no file was downloaded, and no library value is copied).
Their layout is ASSUMED, as the connector says: a text preamble; a header line with an empty first cell
(``,Mkt-RF,SMB,HML,RF``); rows dated ``YYYYMM`` (monthly), ``YYYYMMDD`` (daily) or ``YYYY`` (the "Annual Factors"
block); values in percent; a copyright line at the end. File names follow the links on data_library.html.
"""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data import verify_ken_french as ver
from alpha_research.quant_data.connectors import ken_french as kf
from alpha_research.quant_data.connectors import local_files
from alpha_research.quant_data.pipelines import ingest_ken_french as ing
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


def _series(seed: int, start: str, end: str, names: list[str]):
    """Daily percent returns, the monthly numbers compounded from them, and the annual numbers from the months."""
    rng = np.random.default_rng(seed)
    days = pd.bdate_range(start, end)
    daily = pd.DataFrame(
        rng.normal(0.03, 1.0, (len(days), len(names))).round(2),
        index=days,
        columns=names,
    )
    if "RF" in names:
        daily["RF"] = 0.01
    month = daily.index.to_period("M")
    monthly = pd.DataFrame(index=sorted(set(month)), columns=names, dtype=float)
    for p in monthly.index:
        d = daily[month == p] / 100
        if "RF" in names:
            mkt = np.prod(1 + d["Mkt-RF"] + d["RF"]) - 1
            rf = np.prod(1 + d["RF"]) - 1
            monthly.loc[p, "RF"] = rf * 100
            monthly.loc[p, "Mkt-RF"] = (mkt - rf) * 100
        for n in names:
            if n not in ("Mkt-RF", "RF"):
                monthly.loc[p, n] = (np.prod(1 + d[n]) - 1) * 100
    monthly = monthly.astype(float).round(2)
    annual = pd.DataFrame(columns=names, dtype=float)
    for year in sorted({p.year for p in monthly.index}):
        m = monthly[[p.year == year for p in monthly.index]] / 100
        if len(m) < 12:
            continue
        row = {n: (np.prod(1 + m[n]) - 1) * 100 for n in names}
        if "RF" in names:
            rf = np.prod(1 + m["RF"]) - 1
            row["Mkt-RF"] = (np.prod(1 + m["Mkt-RF"] + m["RF"]) - 1 - rf) * 100
        annual.loc[year] = row
    return daily, monthly, annual.astype(float).round(2)


def _block(frame: pd.DataFrame, fmt) -> list[str]:
    lines = ["," + ",".join(f"{c}   " if c == "Mom" else c for c in frame.columns)]
    for idx, row in frame.iterrows():
        lines.append(fmt(idx) + "," + ",".join(f"{v:8.2f}" for v in row))
    return lines


def _text(daily=None, monthly=None, annual=None) -> str:
    lines = ["This file was made for a test from random numbers.", "", ""]
    if daily is not None:
        lines += _block(daily, lambda d: d.strftime("%Y%m%d"))
    if monthly is not None:
        lines += _block(monthly, lambda p: f"{p.year}{p.month:02d}")
        lines += ["", " Annual Factors: January-December ", *_block(annual, str)]
    lines += ["", "Copyright 2025 test", ""]
    return "\r\n".join(lines)


def _zip(path: Path, member: str, text: str) -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(member, text)
    path.write_bytes(buf.getvalue())


def _write_drop(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    d3, m3, a3 = _series(1, "1926-07-01", "1930-12-31", ["Mkt-RF", "SMB", "HML", "RF"])
    _zip(
        root / "F-F_Research_Data_Factors_CSV.zip",
        "F-F_Research_Data_Factors.CSV",
        _text(monthly=m3, annual=a3),
    )
    _zip(
        root / "F-F_Research_Data_Factors_daily_CSV.zip",
        "F-F_Research_Data_Factors_daily.CSV",
        _text(daily=d3),
    )
    d5, m5, a5 = _series(
        2, "1963-07-01", "1965-12-31", ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF"]
    )
    _zip(
        root / "F-F_Research_Data_5_Factors_2x3_CSV.zip",
        "F-F_Research_Data_5_Factors_2x3.csv",
        _text(monthly=m5, annual=a5),
    )
    _, mm, am = _series(3, "1927-01-03", "1929-12-31", ["Mom"])
    (root / "F-F_Momentum_Factor.CSV").write_text(_text(monthly=mm, annual=am))
    _zip(root / "F-F_Research_Data_Factors_weekly_CSV.zip", "x.csv", "not read")
    return root


def test_blocks_by_date_width():
    _, monthly, annual = _series(
        1, "1926-07-01", "1927-12-31", ["Mkt-RF", "SMB", "HML", "RF"]
    )
    blocks = kf.parse_blocks(_text(monthly=monthly, annual=annual), "x")
    assert set(blocks) == {"monthly", "annual"}
    m = blocks["monthly"]
    assert m["date"].min() == pd.Timestamp("1926-07-31")
    assert set(m["series"]) == {"Mkt-RF", "SMB", "HML", "RF"}
    assert blocks["annual"]["date"].tolist()[0] == pd.Timestamp("1927-12-31")
    mom = kf.parse_blocks(",Mom   ,\n192701,   1.25,\n192702,  -0.50,\n", "mom")
    assert mom["monthly"]["series"].unique().tolist() == [
        "Mom"
    ]  # trailing spaces and comma dropped


@pytest.mark.parametrize(
    "text, match",
    [
        (",A,B\n192607,1.0\n", "do not have 2 values"),
        (",A\n192607,1.0\n19260701,1.0\n", "mixes"),
        (",A\n192607,1.0\n\n,A\n192608,1.0\n", "two monthly blocks"),
        ("no blocks here\n", "no factor block"),
    ],
)
def test_parse_blocks_refuses_a_broken_layout(text, match):
    with pytest.raises(ValueError, match=match):
        kf.parse_blocks(text, "x")


def test_file_names_map_to_factor_sets():
    assert kf.factor_set(Path("F-F_Research_Data_Factors_CSV.zip")) == "ff3"
    assert kf.factor_set(Path("F-F_Research_Data_Factors_daily.CSV")) == "ff3"
    assert (
        kf.factor_set(Path("F-F_Research_Data_5_Factors_2x3_daily_CSV (1).zip"))
        == "ff5"
    )
    assert kf.factor_set(Path("F-F_Momentum_Factor_daily_CSV.zip")) == "mom"
    assert kf.factor_set(Path("F-F_Research_Data_Factors_weekly_CSV.zip")) is None


def test_ingest_writes_decimal_tables(settings, tmp_path):
    _write_drop(local_files.inbox(settings, "ken_french"))
    manifest = ing.ingest_ken_french(settings=settings)
    assert manifest.status == "success"
    assert sorted(k for k, v in manifest.outputs.items() if isinstance(v, dict)) == [
        "ff3_annual",
        "ff3_daily",
        "ff3_monthly",
        "ff5_annual",
        "ff5_monthly",
        "mom_annual",
        "mom_monthly",
    ]
    assert manifest.condition["skipped_files"] == [
        "F-F_Research_Data_Factors_weekly_CSV.zip"
    ]
    m = ing.load_french("ff3_monthly", wide=True, settings=settings)
    assert m.index.min() == pd.Timestamp("1926-07-31")
    assert m["RF"].abs().max() < 0.01  # percent stored as decimals
    events = [
        json.loads(x)
        for x in (tmp_path / "tracker" / "ledger.jsonl").read_text().splitlines()
    ]
    assert (
        events[-1]["dataset"] == "ken_french/factors/us/native"
        and events[-1]["status"] == "success"
    )


def test_sentinels_become_missing_and_are_counted(settings):
    root = local_files.inbox(settings, "ken_french")
    root.mkdir(parents=True)
    (root / "F-F_Momentum_Factor.CSV").write_text(
        ",Mom\n192701,1.00\n192702,-99.99\n192703,-999\n"
    )
    manifest = ing.ingest_ken_french(settings=settings)
    assert manifest.anomalies["mom_monthly_missing_sentinels"] == 2
    assert ing.load_french("mom_monthly", settings=settings)["value"].isna().sum() == 2


def test_zip_and_csv_of_the_same_file_are_refused(settings):
    root = _write_drop(local_files.inbox(settings, "ken_french"))
    (root / "F-F_Research_Data_Factors.CSV").write_text(",A\n192607,1.0\n")
    with pytest.raises(ValueError, match="either the zip or the CSV"):
        ing.ingest_ken_french(settings=settings)
    assert not (Path(settings.data_lake_root) / "clean").exists()


def test_verify_passes_a_consistent_drop(settings, tmp_path):
    _write_drop(local_files.inbox(settings, "ken_french"))
    ing.ingest_ken_french(settings=settings)
    checks = ver.verify(settings, today="2026-12-12", spy=False)
    assert checks.status == PASS, [c.line() for c in checks.items if c.status != PASS]
    assert checks.get("daily_compounds_to_monthly_ff3").detail["share"] == 1.0
    assert checks.get("monthly_compounds_to_annual_ff3").detail["rf_share"] == 1.0
    with_spy = ver.verify(settings, today="2026-12-12", spy=True)
    assert with_spy.get("spy_vs_market").status == SKIP  # no SPY in this lake
    assert ver.finish(with_spy, out=tmp_path / "report") == 0


def test_verify_fails_on_decimal_input_and_a_wrong_start(settings):
    root = local_files.inbox(settings, "ken_french")
    root.mkdir(parents=True)
    _, monthly, annual = _series(
        1, "1927-01-03", "1930-12-31", ["Mkt-RF", "SMB", "HML", "RF"]
    )
    text = _text(
        monthly=monthly / 100, annual=annual / 100
    )  # values already decimals: read /100 again
    (root / "F-F_Research_Data_Factors.csv").write_text(text)
    ing.ingest_ken_french(settings=settings)
    checks = ver.verify(settings, today="2026-12-12", spy=False)
    assert checks.get("scale_ff3_monthly").status == FAIL
    assert (
        checks.get("start_ff3_monthly").status == FAIL
    )  # starts 1927-01, the library states 1926-07
    assert checks.status == FAIL


def test_daily_and_monthly_from_different_data_fail():
    d, m, _ = _series(1, "1926-07-01", "1930-12-31", ["Mkt-RF", "SMB", "HML", "RF"])
    _, other, _ = _series(9, "1926-07-01", "1930-12-31", ["Mkt-RF", "SMB", "HML", "RF"])
    daily = d / 100
    monthly = other / 100
    monthly.index = monthly.index.to_timestamp("M")
    res = ver.daily_to_monthly(daily, monthly)
    assert res["share"] < 0.5


def test_spy_against_market_reads_a_total_return_index():
    d, m, _ = _series(4, "1993-01-04", "2000-12-29", ["Mkt-RF", "SMB", "HML", "RF"])
    daily = d / 100
    monthly = m / 100
    monthly.index = monthly.index.to_timestamp("M")
    tr = (
        1 + daily["Mkt-RF"] + daily["RF"]
    ).cumprod() * 100  # a fund that is the market, to the decimal
    res = ver.spy_against_market(tr, monthly, daily)
    assert res["monthly"]["corr"] > 0.999 and res["daily"]["corr"] > 0.999
    assert ver.band(res["monthly"]["corr"], pass_at=0.98, warn_at=0.95) == PASS
    assert ver.band(0.96, pass_at=0.98, warn_at=0.95) == WARN


def test_ingest_module_has_no_network_code():
    import ast

    for module in (kf, ing):
        tree = ast.parse(Path(module.__file__).read_text())
        names = {
            (n.module or "").split(".")[0]
            if isinstance(n, ast.ImportFrom)
            else a.name.split(".")[0]
            for n in ast.walk(tree)
            if isinstance(n, (ast.Import, ast.ImportFrom))
            for a in (n.names if isinstance(n, ast.Import) else [n])
        }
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
