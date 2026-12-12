"""Cboe index histories and VIX futures settlements (G106): parsing, ingest from a local folder, verifier checks.

The files are made up here with random numbers; no Cboe value is in the repo. Their layout is that of the real files
read on 2026-12-12 (G117): a DATE header then OPEN/HIGH/LOW/CLOSE or one value column for the indices; one
``VX_<expiry>.csv`` per contract, zeros meaning "none", the 2013 archive ``CFE_<month><yy>_VX.csv`` and Cboe's
contract list for the futures. The one real number is VIX's record close, 82.69 on 2020-03-16, which our lake's FRED
VIXCLS also holds.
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
from alpha_research.quant_data.vix_term import cfe_sessions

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


def _write_list(root: Path, kinds: dict[str, str]) -> None:
    """Cboe's contract list as its page serves it: by year, with the file path, the expiry and M or W."""
    entries = [
        {
            "product_display": "VX",
            "expire_date": expiry,
            "contract_dt": expiry,
            "futures_root": "VX",
            "duration_type": kind,
            "path": f"data/us/futures/market_statistics/historical_data/VX/VX_{expiry}.csv",
        }
        for expiry, kind in kinds.items()
    ]
    root.mkdir(parents=True, exist_ok=True)
    (root / "vx_list.json").write_text(json.dumps({"2020": entries}))


def _write_vx(root: Path, vix: pd.DataFrame, expiries=EXPIRIES, kinds=None) -> None:
    """The basis to VIX shrinks by 0.05 a day, so the contracts converge as real ones do."""
    _write_list(root, kinds or {e: "M" for e in expiries})
    for expiry in expiries:
        end = pd.Timestamp(expiry)
        days = cfe_sessions(end - pd.Timedelta(days=90), end)
        basis = 0.05 * np.arange(len(days))[::-1]
        settle = vix["CLOSE"].reindex(days).ffill().to_numpy() + basis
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
    root, vix = _drop(settings)
    _write_totals(root)
    _fred_vixcls(settings, vix)
    ing.ingest_cboe(settings=settings)
    index, futures = ver.verify(settings, today="2026-12-12")
    assert index.status == PASS, [c.line() for c in index.items if c.status != PASS]
    assert index.get("vix_vs_fred_vixcls").detail["share"] == 1.0
    assert index.get("vix_record_close_2020_03_16").status == PASS
    open_checks = {c.name: c.status for c in futures.items if c.status != PASS}
    assert open_checks == {
        "slope_sign_on_stress_dates": SKIP,  # no VIX3M in this test lake
        "settles_vs_pysystemtrade": SKIP,
    }, [c.line() for c in futures.items if c.status != PASS]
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


YEAR_OF_MONTHLIES = [
    "2019-05-22", "2019-06-19", "2019-07-17", "2019-08-21", "2019-09-18", "2019-10-16",
    "2019-11-20", "2019-12-18", "2020-01-22", "2020-02-19", "2020-03-18", "2020-04-15",
]  # fmt: skip
HEADER = "Trade Date,Futures,Open,High,Low,Close,Settle,Change,Total Volume,EFP,Open Interest"


def test_zero_prices_are_missing_and_2013_settles_come_from_the_archive(tmp_path):
    """The current 2013 files carry Settle 0; a reader that took it as a price would see VIX futures at zero."""
    _write_list(tmp_path, {"2013-03-20": "M"})
    (tmp_path / "VX_2013-03-20.csv").write_text(
        f"{HEADER}\n"
        "2013-03-18,H (Mar 2013),14.1,14.5,13.9,14.0,0,0,900,0,60000\n"
        "2013-03-19,H (Mar 2013),0,0,0,0,0,0,0,0,60000\n"
        "2013-03-20,H (Mar 2013),0,0,0,0,12.6,-2.3,0,0,0\n"
    )
    (tmp_path / "CFE_H13_VX.csv").write_text(
        f"{HEADER}\n"
        "06/14/2012,H (Mar 13),0.00,0.00,0.00,0.00,0.00,0.00,0,0,0\n"
        "12/03/2012,H (Mar 13),18.20,18.90,18.00,18.50,18.60,0.10,10,0,20\n"
        "03/18/2013,H (Mar 13),14.10,14.50,13.90,14.00,14.20,-0.40,900,0,60000\n"
        "03/19/2013,H (Mar 13),0.00,0.00,0.00,0.00,14.90,0.70,0,0,60000\n"
        "03/20/2013,H (Mar 13),0.00,0.00,0.00,0.00,12.70,-2.20,0,0,0\n"
    )
    drop = cboe.parse_vx(tmp_path)
    frame = drop.tables["settlements"].set_index("trade_date")
    assert frame.loc["2013-03-18", "settle"] == 14.20
    assert frame.loc["2013-03-18", ["open", "settle_source"]].tolist() == [
        14.1,
        "archive",
    ]
    assert (
        np.isnan(frame.loc["2013-03-19", "open"])
        and frame.loc["2013-03-19", "settle"] == 14.90
    )
    assert frame.loc["2013-03-20", ["settle", "settle_source"]].tolist() == [
        12.6,
        "file",
    ]  # ours is kept
    assert frame.loc["2012-12-03", "settle"] == 18.6  # a session the current file lacks
    assert pd.Timestamp("2012-06-14") not in frame.index  # listed, not yet settled
    assert set(frame["duration_type"]) == {"M"} and set(frame["expiry"]) == {
        pd.Timestamp("2013-03-20")
    }
    wanted = {
        "settles_from_archive": 2,
        "rows_added_from_archive": 1,
        "archive_settle_conflicts": 1,
    }
    assert {k: drop.anomalies[k] for k in wanted} == wanted


def test_quotes_of_a_day_without_trades_are_not_a_trading_range(tmp_path):
    """Without volume the files put a bid in High and an offer in Low, so High is often below Low."""
    (tmp_path / "VX_2026-07-29.csv").write_text(
        f"{HEADER}\n"
        "2026-06-29,N (Jul 2026),17.9,18.4,17.7,18.0,18.05,0.1,12,0,40\n"
        "2026-06-30,N (Jul 2026),0,14.05,28.75,0,17.95,-0.1,0,0,40\n"
    )
    drop = cboe.parse_vx(tmp_path)
    frame = drop.tables["settlements"].set_index("trade_date")
    assert frame.loc["2026-06-29", ["open", "high", "low", "close"]].tolist() == [
        17.9,
        18.4,
        17.7,
        18.0,
    ]
    assert frame.loc["2026-06-30", ["open", "high", "low", "close"]].isna().all()
    assert frame.loc["2026-06-30", "settle"] == 17.95 and "quotes" not in frame
    assert drop.anomalies["untraded_rows_with_quotes"] == 1


def test_weekly_contracts_stay_out_of_the_monthly_term_structure(settings):
    root, vix = local_files.inbox(settings, "cboe"), _vix()
    _write_indices(root, vix)
    kinds = {"2020-03-18": "M", "2020-03-25": "W"}
    _write_vx(root, vix, expiries=list(kinds), kinds=kinds)
    manifest = ing.ingest_cboe(settings=settings)["vx"]
    assert manifest.condition["monthly"] == 1 and manifest.condition["weekly"] == 1
    assert set(ing.load_vx(settings, monthly=True)["expiry"]) == {
        pd.Timestamp("2020-03-18")
    }
    assert len(ing.load_vx(settings)["expiry"].unique()) == 2


def test_a_traded_day_without_a_settle_is_flagged(settings):
    root, vix = _drop(settings)
    path = root / "VX_2020-03-18.csv"
    frame = pd.read_csv(path)
    frame.loc[frame["Trade Date"] == "2020-03-10", "Settle"] = 0
    frame.to_csv(path, index=False)
    ing.ingest_cboe(settings=settings)
    _, futures = ver.verify(settings, today="2026-12-12")
    check = futures.get("settle_present_when_traded")
    assert check.status == FAIL and check.detail["without_settle"] == 1


def _numbers(value) -> list[float]:
    if isinstance(value, dict):
        return [n for v in value.values() for n in _numbers(v)]
    if isinstance(value, (list, tuple)):
        return [n for v in value for n in _numbers(v)]
    return [float(value)] if isinstance(value, float) else []


def test_slope_second_source_and_no_cboe_price_in_the_report(settings, monkeypatch):
    """Backwardation on 2020-03-16 in both the futures and VIX/VIX3M; a second vendor agrees; no price is reported."""
    root, vix = local_files.inbox(settings, "cboe"), _vix()
    _write_indices(root, vix)
    _write_vx(
        root, vix, expiries=YEAR_OF_MONTHLIES
    )  # over the 250 sessions the second source needs
    april = root / "VX_2020-04-15.csv"
    frame = pd.read_csv(april)
    frame[
        ["Open", "High", "Low", "Close", "Settle"]
    ] -= 5  # April below March: backwardation
    frame.to_csv(april, index=False)
    _fred_vixcls(settings, vix)
    three = (
        Path(settings.data_lake_root)
        / "clean/fred/macro/global/native/series_id=VXVCLS"
    )
    three.mkdir(parents=True)
    pd.DataFrame({"date": vix.index, "value": vix["CLOSE"].to_numpy() - 4}).to_parquet(
        three / "part-000.parquet"
    )
    monkeypatch.setattr(ver, "STRESS_DATES", ("2020-03-16",))
    ing.ingest_cboe(settings=settings)
    ours = ing.load_vx(settings, monthly=True).dropna(subset=["settle"])
    second = pd.DataFrame(
        {
            "instrument": "VIX",
            "ts": ours["trade_date"] + pd.Timedelta(hours=23),
            "session_date": ours["trade_date"],
            "price": ours["settle"] + 0.02,
            "price_contract": [f"{e:%Y%m}00" for e in ours["expiry"]],
        }
    )
    monkeypatch.setattr(
        "alpha_research.quant_data.pipelines.ingest_pysystemtrade.load_pysystemtrade",
        lambda table, instruments=None, settings=None: second,
    )
    _, futures = ver.verify(settings, today="2026-12-12")
    slope = futures.get("slope_sign_on_stress_dates")
    assert slope.status == PASS and slope.detail["agree"] == ["2020-03-16"]
    assert futures.get("convergence_to_vix").status == PASS
    level = futures.get("settles_vs_pysystemtrade")
    assert level.status == PASS and level.detail["one_contract_VXH2020"]["sessions"] > 0
    prices = set(ours["settle"].round(4)) | set(vix["CLOSE"].round(4))
    reported = {
        round(n, 4)
        for c in futures.items
        for n in _numbers(c.detail)
        if not float(n).is_integer()
    }
    assert not reported & prices


def _write_totals(root: Path) -> None:
    """Cboe's ``cfevoloi.csv``: a disclaimer, the header, an empty line, then one row per day for every product."""
    frames = [pd.read_csv(p) for p in sorted(root.glob("VX_*.csv"))]
    total = (
        pd.concat(frames).groupby("Trade Date")[["Total Volume", "Open Interest"]].sum()
    )
    lines = [
        "CFE data is compiled for the convenience of site visitors,,,,",
        "Date,VOLATILITY INDEX VOLUME,VOLATILITY INDEX OI,S&P 500 Variance Volume,S&P 500 Variance OI",
        "",
    ]
    for day, (volume, oi) in zip(total.index, total.to_numpy()):
        d = pd.Timestamp(day)
        lines.append(f"{d.month}/{d.day}/{d.year},{volume:.0f},{oi:.0f},0,0")
    (root / "cfevoloi.csv").write_text("\n".join(lines) + "\n")


def test_contracts_must_add_up_to_the_exchange_totals(settings):
    root, _ = _drop(settings)
    _write_totals(root)
    ing.ingest_cboe(settings=settings)
    _, futures = ver.verify(settings, today="2026-12-12")
    check = futures.get("adds_up_to_exchange_totals")
    assert check.status == PASS and check.detail["volume"]["share_within_1pct"] == 1.0

    (root / "VX_2020-03-18.csv").unlink()  # one contract file missing
    ing.ingest_cboe(settings=settings, stamp="20261213T000001Z")
    _, futures = ver.verify(settings, today="2026-12-12")
    check = futures.get("adds_up_to_exchange_totals")
    assert check.status == WARN
    assert (
        check.detail["open_interest"]["files_below_totals"]
        == check.detail["open_interest"]["days_off"]
        > 0
    )
