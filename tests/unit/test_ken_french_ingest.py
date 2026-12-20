"""Ken French factor files (G106, G130): block parsing, ingest from a local folder, and the verifier's checks.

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


CRASH = pd.Timestamp("1987-10-19")


def _grow(returns, keys):
    return (1 + returns).groupby(keys).prod() - 1


def _compound(returns: pd.DataFrame, keys) -> pd.DataFrame:
    """Each column compounded by ``keys``; Mkt-RF as the compounded market minus the compounded bill."""
    out = _grow(returns, keys)
    if "RF" in returns:
        out["Mkt-RF"] = _grow(returns["Mkt-RF"] + returns["RF"], keys) - out["RF"]
    return out


def _series(seed: int, start: str, end: str, names: list[str], market=None):
    """Daily percent returns on NYSE sessions, the months compounded from them, and the years from the months.

    ``market`` (another daily frame) supplies Mkt-RF and RF, as the library's two files share them.
    """
    rng = np.random.default_rng(seed)
    days = ver.nyse_weekdays(pd.Timestamp(start), pd.Timestamp(end))
    draws = rng.normal(0.03, 1.0, (len(days), len(names))).round(2)
    daily = pd.DataFrame(draws, index=days, columns=names)
    if "RF" in names:
        daily["RF"] = 0.01
        if CRASH in days:
            daily.loc[CRASH, "Mkt-RF"] = -17.0
    if market is not None:
        daily[["Mkt-RF", "RF"]] = market.loc[days, ["Mkt-RF", "RF"]]
    monthly = (_compound(daily / 100, days.to_period("M")) * 100).round(2)
    years = monthly.index.year
    full = monthly[pd.Series(years).groupby(years).transform("size").to_numpy() == 12]
    annual = (_compound(full / 100, full.index.year) * 100).round(2)
    return daily, monthly, annual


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
    d3, m3, a3 = _series(1, "1926-07-01", "1988-12-30", ["Mkt-RF", "SMB", "HML", "RF"])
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
    five = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF"]
    d5, m5, a5 = _series(2, "1963-07-01", "1988-12-30", five, market=d3)
    _zip(
        root / "F-F_Research_Data_5_Factors_2x3_CSV.zip",
        "F-F_Research_Data_5_Factors_2x3.csv",
        _text(monthly=m5, annual=a5),
    )
    _zip(
        root / "F-F_Research_Data_5_Factors_2x3_daily_CSV.zip",
        "F-F_Research_Data_5_Factors_2x3_daily.csv",
        _text(daily=d5),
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
        "ff5_daily",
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
    checks = ver.verify(settings, today="2026-12-12", outside=False)
    assert checks.status == PASS, [c.line() for c in checks.items if c.status != PASS]
    assert checks.get("daily_compounds_to_monthly_ff3").detail["share"] == 1.0
    assert checks.get("daily_rf_compounds_to_monthly_ff3").detail["share"] == 1.0
    assert checks.get("monthly_compounds_to_annual_ff3").detail["rf_share"] == 1.0
    assert checks.get("ff3_equals_ff5_daily").detail["share"] == 1.0
    assert checks.get("worst_market_day").detail["worst"] == "1987-10-19"
    assert checks.get("coverage").detail["ff3_daily"][:2] == [
        "1926-07-01",
        "1988-12-30",
    ]
    late = checks.get("sessions_ff3_daily").detail["from_1953"]
    assert late["missing"] == 0 and late["calendar_weekdays"] > 9000
    full = ver.verify(settings, today="2026-12-12", outside=True)
    for name in ("spy_vs_market_monthly", "rf_vs_fred_bill", "market_vs_sp500_futures"):
        assert full.get(name).status == SKIP  # none of the three is in this lake
    assert ver.finish(full, out=tmp_path / "report") == 0


def test_verify_catches_dates_moved_by_one_session(settings):
    """Every row one session late still lies on the calendar; the known crash day gives it away."""
    daily, _, _ = _series(1, "1926-07-01", "1988-12-30", ["Mkt-RF", "SMB", "HML", "RF"])
    root = local_files.inbox(settings, "ken_french")
    root.mkdir(parents=True)
    late = daily.iloc[:-1].set_axis(daily.index[1:])
    (root / "F-F_Research_Data_Factors_daily.CSV").write_text(_text(daily=late))
    ing.ingest_ken_french(settings=settings)
    checks = ver.verify(settings, today="2026-12-13", outside=False)
    assert checks.get("sessions_ff3_daily").status == PASS
    assert checks.get("worst_market_day").status == FAIL
    assert checks.get("worst_market_day").detail["worst"] == "1987-10-20"


def test_sessions_against_the_exchange_calendar():
    cal = ver.nyse_weekdays(pd.Timestamp("1950-01-01"), pd.Timestamp("1975-12-31"))
    assert pd.Timestamp("1968-06-12") not in cal  # a Wednesday closed for paperwork
    saturday = pd.DatetimeIndex(["1950-02-04"])
    ok = ver.against_calendar(cal.union(saturday), cal)
    assert ver.grade_sessions(ok) == PASS
    assert ok["before_1953"]["saturdays_not_checked"] == 1

    gone = pd.Timestamp("1970-06-15")
    christmas = pd.DatetimeIndex(["1970-12-25"])
    res = ver.against_calendar(cal.drop(gone).union(christmas), cal)
    assert res["from_1953"]["missing"] == 1 and res["from_1953"]["off_calendar"] == 1
    assert res["from_1953"]["dates"] == ["missing 1970-06-15", "off 1970-12-25"]
    assert ver.grade_sessions(res) == WARN
    six = cal[(cal >= "1970-06-01") & (cal <= "1970-06-08")]
    assert ver.grade_sessions(ver.against_calendar(cal.drop(six), cal)) == FAIL
    old = cal[cal < "1951-01-01"][1:20]  # nineteen gaps, but before 1953: warn only
    assert ver.grade_sessions(ver.against_calendar(cal.drop(old), cal)) == WARN


def test_bill_rate_rounded_too_coarsely_is_seen():
    """A daily RF printed to 0.01% cannot rebuild the month; printed to 0.001% it can."""
    days = ver.nyse_weekdays(pd.Timestamp("1975-01-01"), pd.Timestamp("1979-12-31"))
    month = days.to_period("M")
    monthly = pd.Series(0.0045, index=sorted(set(month)))
    size = pd.Series(1, index=days).groupby(month).transform("size").to_numpy()
    exact = pd.Series((1.0045) ** (1 / size) - 1, index=days)
    ends = monthly.set_axis(pd.PeriodIndex(monthly.index).to_timestamp("M"))
    fine = ver.month_gaps(exact.round(5), ends, ver.RF_DAILY_TOL)
    coarse = ver.month_gaps(exact.round(4), ends, ver.RF_DAILY_TOL)
    assert fine["share"] == 1.0 and coarse["share"] < 0.5


def test_daily_bill_rate_is_rebuilt_from_the_monthly_file(settings):
    """0.45% a month is about 0.022% a day and prints as 0.02, which loses a tenth of it; the rebuilt rate does not."""
    days = ver.nyse_weekdays(pd.Timestamp("1975-02-01"), pd.Timestamp("1975-04-30"))
    ends = pd.to_datetime(["1975-02-28", "1975-03-31", "1975-04-30"])
    rf = pd.Series([0.0045, 0.0040, 0.0050], index=ends)
    daily = ing.daily_rate_from_monthly(rf, days)
    assert daily.index.equals(days)
    grown = (1 + daily).groupby(days.to_period("M")).prod() - 1
    assert grown.to_numpy() == pytest.approx(rf.to_numpy())

    shown = ver.printed_rate_error(daily.round(4), rf)
    assert shown["rebuilt_rate_prints_the_same"] == 1.0
    wrong = daily.round(4) + 0.0001  # a digit higher on every day
    assert ver.printed_rate_error(wrong, rf)["rebuilt_rate_prints_the_same"] == 0.0
    other_year = rf.set_axis(rf.index + pd.DateOffset(years=1))
    assert ver.printed_rate_error(daily, other_year) == {}  # no month in both

    _write_drop(local_files.inbox(settings, "ken_french"))
    ing.ingest_ken_french(settings=settings)
    loaded = ing.load_daily_rf(settings=settings)
    month = ing.load_french("ff3_monthly", wide=True, settings=settings)["RF"]
    grown = (1 + loaded).groupby(loaded.index.to_period("M")).prod() - 1
    assert grown.to_numpy() == pytest.approx(month.to_numpy())


def test_two_files_with_different_markets_are_seen():
    names = ["Mkt-RF", "SMB", "HML", "RF"]
    a, _, _ = _series(1, "1970-01-02", "1972-12-29", names)
    b, _, _ = _series(2, "1970-01-02", "1972-12-29", names)
    assert ver.same_series(a / 100, a / 100)["share"] == 1.0
    res = ver.same_series(a / 100, b / 100)
    assert res["share_RF"] == 1.0 and res["share"] < 0.1


def _quotes() -> pd.Series:
    """A made-up daily 3-month bill rate (percent, discount basis) that wanders between 1% and 12%."""
    days = pd.bdate_range("1960-01-01", "1990-12-31")
    walk = np.random.default_rng(5).normal(0, 0.06, len(days)).cumsum()
    return pd.Series(6 + 5 * np.sin(walk / 3), index=days)


def test_bill_return_uses_the_quote_of_the_month_before():
    flat = pd.Series([6.0, 7.2], index=pd.to_datetime(["1970-01-30", "1970-02-27"]))
    r = ver.bill_month_returns(flat)
    assert [str(p) for p in r.index] == ["1970-02", "1970-03"]
    price = 1 - 0.06 * 91 / 360
    assert r.iloc[0] == pytest.approx((1 / price) ** (28 / 91) - 1)


def test_rf_against_bills_checks_level_and_timing():
    bills = ver.bill_month_returns(_quotes())
    good = ver.rf_against_bills(bills.round(4), bills)
    assert ver.grade_bills(good) == PASS and good["best_shift"] == 0

    late = pd.Series(bills.to_numpy(), index=bills.index + 1)  # a month too late
    assert ver.rf_against_bills(late, bills)["best_shift"] == 1
    yearly = ver.rf_against_bills(bills * 12, bills)  # a yearly rate read as monthly
    assert yearly["corr"] > 0.99 and ver.grade_bills(yearly) == FAIL
    short = ver.rf_against_bills(bills[:12], bills)
    assert ver.grade_bills(short) == SKIP


def test_futures_month_returns_ignore_the_roll_gap():
    """The held contract earns 1% then 2%; the next contract trades 10 points higher, which is not a return."""
    days = pd.to_datetime(["1990-01-31", "1990-02-28", "1990-03-01", "1990-03-30"])
    held = pd.Series([100.0, 101.0, 111.0, 113.22], index=days)  # rolled on 1 March
    stitched = pd.Series([110.0, 111.0, 111.0, 113.22], index=days)
    r = ver.futures_month_returns(stitched, held)
    assert r["1990-02"] == pytest.approx(0.01)
    assert r["1990-03"] == pytest.approx(2.22 / 101)
    gap = ver.futures_month_returns(stitched.drop(days[1]), held.drop(days[1]))
    assert gap.empty  # no February price: neither February nor March has a return


def test_sp500_futures_stop_where_their_sign_off_stops(settings, monkeypatch):
    from alpha_research.quant_data.pipelines import ingest_pysystemtrade as pst

    days = pd.bdate_range("2003-01-01", "2012-12-31")
    price = pd.Series(np.linspace(900, 1400, len(days)), index=days)

    def fake(table, instruments, *, daily, settings):
        assert instruments == ["SP500"] and daily
        return pd.DataFrame({"session_date": days, "price": price.to_numpy()})

    monkeypatch.setattr(pst, "load_pysystemtrade", fake)
    futures = ver.sp500_futures(settings)
    assert str(futures.index.min()) == "2003-02"
    assert str(futures.index.max()) == "2010-05"
    res = ver.market_against_futures(futures, futures)
    assert res["months"] == 88 and res["corr"] == pytest.approx(1.0)
    assert res["corr_to_1992"] is None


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
    checks = ver.verify(settings, today="2026-12-12", outside=False)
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
