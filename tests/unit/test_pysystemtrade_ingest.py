"""pysystemtrade futures CSVs (G106): parsing, ingest from a local folder, and the verifier's checks.

The fixture files are made up here (no file was downloaded). Their layout follows the repository's reader and
writer code: index ``DATETIME`` (``DATE_TIME`` for roll calendars), adjusted ``price``, multiple PRICE / CARRY /
FORWARD and the three contract columns (sysdata/csv/csv_adjusted_prices.py, csv_multiple_prices.py,
csv_roll_calendars.py in github.com/pst-group/pysystemtrade). The column order of multiple prices is not stated
there, so the fixture writes an unusual order on purpose. The FX layout (``DATETIME,PRICE``) is ASSUMED.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data import verify_pysystemtrade as ver
from alpha_research.quant_data.connectors import local_files
from alpha_research.quant_data.connectors import pysystemtrade_csv as pst
from alpha_research.quant_data.lake import datasets
from alpha_research.quant_data.pipelines import ingest_pysystemtrade as ing
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.verify_kit import FAIL, PASS, SKIP, WARN

QUARTERS = [
    "20100900",
    "20101200",
    "20110300",
    "20110600",
    "20110900",
    "20111200",
    "20120300",
]


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    return QuantDataSettings(
        data_lake_root=tmp_path / "lake",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "lake" / "x.duckdb",
    )


def _multiple(seed: int, start_price: float) -> pd.DataFrame:
    """Business days 2010-06-01 .. 2011-10-31, rolling to the next quarter on the 25th of Feb/May/Aug/Nov."""
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2010-06-01", "2011-10-31")
    price = start_price + np.cumsum(rng.normal(0, 0.3, len(days)))
    k = np.array(
        [
            sum(
                d >= pd.Timestamp(y, m, 25)
                for y, m in [(2010, 8), (2010, 11), (2011, 2), (2011, 5), (2011, 8)]
            )
            for d in days
        ]
    )
    cur = [QUARTERS[i] for i in k]
    nxt = [QUARTERS[i + 1] for i in k]
    return pd.DataFrame(
        {
            "DATETIME": [f"{d.date()} 23:00:00" for d in days],
            "PRICE": price.round(6),
            "CARRY": (price - 0.4).round(6),
            "FORWARD": (price - 0.5).round(6),
            "PRICE_CONTRACT": [int(c) for c in cur],
            "CARRY_CONTRACT": [int(c) for c in nxt],
            "FORWARD_CONTRACT": [int(c) for c in nxt],
        }
    )


def _panama(mult: pd.DataFrame) -> pd.Series:
    """The stitch as sysobjects/adjusted_prices.py describes it, written independently of the verifier."""
    values = [mult["PRICE"].iloc[0]]
    for i in range(1, len(mult)):
        if mult["PRICE_CONTRACT"].iloc[i] != mult["PRICE_CONTRACT"].iloc[i - 1]:
            gap = mult["FORWARD"].iloc[i - 1] - mult["PRICE"].iloc[i - 1]
            values = [v + gap for v in values]
        values.append(mult["PRICE"].iloc[i])
    return pd.Series(values)


def _write_drop(
    root: Path, instruments=(("US10", 1, 120.0), ("CORN", 2, 450.0))
) -> Path:
    base = root / "data" / "futures"
    for folder in (
        "adjusted_prices_csv",
        "multiple_prices_csv",
        "roll_calendars_csv",
        "fx_prices_csv",
    ):
        (base / folder).mkdir(parents=True, exist_ok=True)
    for code, seed, start in instruments:
        mult = _multiple(seed, start)
        order = [
            "DATETIME",
            "CARRY",
            "CARRY_CONTRACT",
            "PRICE",
            "PRICE_CONTRACT",
            "FORWARD",
            "FORWARD_CONTRACT",
        ]
        mult[order].to_csv(base / "multiple_prices_csv" / f"{code}.csv", index=False)
        adj = pd.DataFrame({"DATETIME": mult["DATETIME"], "price": _panama(mult)})
        adj.to_csv(base / "adjusted_prices_csv" / f"{code}.csv", index=False)
        switch = mult["PRICE_CONTRACT"].ne(
            mult["PRICE_CONTRACT"].shift()
        ) & mult.index.to_series().gt(0)
        rolls = mult[switch]
        cal = pd.DataFrame(
            {
                "DATE_TIME": rolls["DATETIME"].values,
                "current_contract": mult["PRICE_CONTRACT"]
                .shift()
                .loc[rolls.index]
                .astype(int)
                .values,
                "next_contract": rolls["PRICE_CONTRACT"].values,
                "carry_contract": rolls["CARRY_CONTRACT"].values,
            }
        )
        cal.to_csv(base / "roll_calendars_csv" / f"{code}.csv", index=False)
    fx = pd.DataFrame({"DATETIME": ["2010-06-01", "2010-06-02"], "PRICE": [1.45, 1.46]})
    fx.to_csv(base / "fx_prices_csv" / "GBPUSD.csv", index=False)
    (base / "csvconfig").mkdir(exist_ok=True)
    (base / "csvconfig" / "instrumentconfig.csv").write_text(
        "Instrument,Description\nUS10,US 10 year\n"
    )
    return root


def test_parse_file_reads_each_layout(tmp_path):
    root = _write_drop(tmp_path / "drop")
    base = root / "data" / "futures"
    mult = pst.parse_file(base / "multiple_prices_csv" / "US10.csv", "multiple")
    assert list(mult.columns[:2]) == ["ts", "session_date"]
    assert mult.loc[0, "ts"] == pd.Timestamp("2010-06-01 23:00:00")
    assert mult.loc[0, "session_date"] == pd.Timestamp("2010-06-01")
    assert mult.loc[0, "price_contract"] == "20100900"
    assert mult["price"].dtype == "float64"
    cal = pst.parse_file(base / "roll_calendars_csv" / "US10.csv", "roll_calendar")
    assert cal.loc[0, ["current_contract", "next_contract"]].tolist() == [
        "20100900",
        "20101200",
    ]
    fx = pst.parse_file(base / "fx_prices_csv" / "GBPUSD.csv", "fx")
    assert fx["ts"].tolist() == [pd.Timestamp("2010-06-01"), pd.Timestamp("2010-06-02")]
    assert fx["price"].tolist() == [1.45, 1.46]


@pytest.mark.parametrize(
    "text, match",
    [
        ("DATETIME,price\n2010-06-01 23:00:00,abc\n", "not numbers"),
        ("DATETIME,price\n01/06/2010,1.0\n", "dates in none"),
        ("DATE,price\n2010-06-01,1.0\n", "no DATETIME column"),
    ],
)
def test_parse_file_refuses_a_broken_file(tmp_path, text, match):
    path = tmp_path / "X.csv"
    path.write_text(text)
    with pytest.raises(ValueError, match=match):
        pst.parse_file(path, "adjusted")


def test_contracts_keep_eight_digits_and_refuse_anything_else():
    got = pst.contracts(pd.Series(["20100900", "20101200.0", "", None]), "x")
    assert got.tolist() == ["20100900", "20101200", None, None]
    with pytest.raises(ValueError, match="not yyyymmdd"):
        pst.contracts(pd.Series(["201009"]), "x")
    with pytest.raises(ValueError, match="not yyyymmdd"):
        pst.contracts(pd.Series(["20101300"]), "x")


def test_ingest_writes_raw_clean_manifest_and_tracker(settings, tmp_path):
    root = _write_drop(local_files.inbox(settings, "pysystemtrade"))
    manifest = ing.ingest_pysystemtrade(settings=settings, stamp="20261212T000000Z")
    assert manifest.status == "success"
    assert manifest.outputs["multiple"]["instruments"] == 2
    assert manifest.outputs["fx"]["rows"] == 2
    assert manifest.request["source_folder"] == "inbox/pysystemtrade"
    assert manifest.condition["roll_calendar_files"] == 2
    assert all(
        not f["name"].startswith("/") for f in manifest.files
    )  # no absolute paths
    assert len(manifest.files) == 7  # csvconfig is not read

    raw = Path(settings.data_lake_root) / "raw" / ing.PST_ID.slug() / "20261212T000000Z"
    assert (raw / "data/futures/multiple_prices_csv/US10.csv").read_bytes() == (
        root / "data/futures/multiple_prices_csv/US10.csv"
    ).read_bytes()
    us10 = ing.load_pysystemtrade("multiple", ["US10"], settings=settings)
    assert us10["instrument"].unique().tolist() == ["US10"]
    assert len(us10) == manifest.outputs["multiple"]["rows"] / 2
    found = datasets(provider="pysystemtrade", settings=settings)
    assert [d.partition_keys for d in found] == [("table", "instrument")]

    events = [
        json.loads(x)
        for x in (tmp_path / "tracker" / "ledger.jsonl").read_text().splitlines()
    ]
    assert events[-1]["kind"] == "ingest" and events[-1]["status"] == "success"
    assert events[-1]["dataset"] == "pysystemtrade/futures_chain/pst/native"


def test_daily_view_keeps_the_last_row_of_each_date(settings):
    root = _write_drop(local_files.inbox(settings, "pysystemtrade"))
    path = root / "data/futures/adjusted_prices_csv/US10.csv"
    with path.open("a") as f:
        f.write(
            "2011-10-31 14:00:00,99.0\n"
        )  # an intraday row before the close row of the same date
    ing.ingest_pysystemtrade(settings=settings)
    every = ing.load_pysystemtrade("adjusted", ["US10"], settings=settings)
    daily = ing.load_pysystemtrade("adjusted", ["US10"], daily=True, settings=settings)
    assert len(every) == len(daily) + 1
    assert daily.iloc[-1]["ts"] == pd.Timestamp("2011-10-31 23:00:00")


def test_failed_ingest_leaves_the_lake_untouched(settings, tmp_path):
    root = _write_drop(local_files.inbox(settings, "pysystemtrade"))
    (root / "data/futures/multiple_prices_csv/BAD.csv").write_text(
        "DATETIME,PRICE,CARRY,FORWARD,PRICE_CONTRACT,CARRY_CONTRACT,FORWARD_CONTRACT\n"
        "2010-06-01,1,1,1,2010,2010,2010\n"
    )
    with pytest.raises(ValueError, match="not yyyymmdd"):
        ing.ingest_pysystemtrade(settings=settings, stamp="20261212T000000Z")
    lake = Path(settings.data_lake_root)
    assert not (lake / "clean").exists()
    raw = lake / "raw" / ing.PST_ID.slug()
    assert [p.name for p in raw.iterdir()] == ["_manifests"]
    failed = json.loads((raw / "_manifests" / "20261212T000000Z.json").read_text())
    assert failed["status"] == "failed" and "BAD.csv" in failed["error"]
    events = [
        json.loads(x)
        for x in (tmp_path / "tracker" / "ledger.jsonl").read_text().splitlines()
    ]
    assert events[-1]["status"] == "failed"


def test_second_ingest_moves_the_old_tables_aside(settings):
    _write_drop(local_files.inbox(settings, "pysystemtrade"))
    ing.ingest_pysystemtrade(settings=settings, stamp="20261212T000000Z")
    ing.ingest_pysystemtrade(settings=settings, stamp="20261213T000000Z")
    clean = Path(settings.data_lake_root) / "clean" / ing.PST_ID.slug()
    assert (
        clean
        / "_superseded"
        / "20261213T000000Z"
        / "table=adjusted"
        / "instrument=US10"
    ).is_dir()
    assert len(ing.load_pysystemtrade("adjusted", settings=settings)) > 0
    assert [
        d.partition_keys for d in datasets(provider="pysystemtrade", settings=settings)
    ] == [("table", "instrument")]


def test_verify_passes_a_consistent_drop_and_skips_missing_settles(settings, tmp_path):
    _write_drop(local_files.inbox(settings, "pysystemtrade"))
    ing.ingest_pysystemtrade(settings=settings)
    checks = ver.verify(settings, today="2026-12-12", settles=False)
    assert checks.status == PASS, [c.line() for c in checks.items if c.status != PASS]
    assert checks.get("panama_identity").detail["agreeing"] == 2
    assert checks.get("roll_calendar_agreement").detail["share"] == 1.0

    with_settles = ver.verify(settings, today="2026-12-12", settles=True)
    assert (
        with_settles.get("settles_US10_vs_ZN").status == SKIP
    )  # no ZN chain in this lake
    assert with_settles.status == WARN
    code = ver.finish(with_settles, out=tmp_path / "report")
    assert code == 0
    report = json.loads((tmp_path / "report" / "report.json").read_text())
    text = json.dumps(report)
    assert report["status"] == WARN
    assert (
        str(tmp_path) not in text and str(Path.home()) not in text
    )  # no local paths in a report


def test_verify_fails_when_adjusted_prices_do_not_follow_the_stitch(settings):
    root = _write_drop(local_files.inbox(settings, "pysystemtrade"))
    for code in ("US10", "CORN"):
        path = root / f"data/futures/adjusted_prices_csv/{code}.csv"
        adj = pd.read_csv(path)
        adj["price"] = (
            adj["price"].shift(1).bfill()
        )  # off by one row: what a misaligned parse would give
        adj.to_csv(path, index=False)
    ing.ingest_pysystemtrade(settings=settings)
    checks = ver.verify(settings, today="2026-12-12", settles=False)
    assert checks.get("panama_identity").status == FAIL
    assert checks.status == FAIL


def test_verify_fails_when_a_raw_copy_changes(settings):
    _write_drop(local_files.inbox(settings, "pysystemtrade"))
    manifest = ing.ingest_pysystemtrade(settings=settings)
    raw = (
        Path(settings.data_lake_root)
        / "raw"
        / ing.PST_ID.slug()
        / manifest.files[0]["raw"]
    )
    raw.write_text(raw.read_text() + "\n")
    checks = ver.verify(settings, today="2026-12-12", settles=False)
    assert checks.get("raw_sha256").status == FAIL


def test_roll_calendar_mismatch_is_graded():
    mult = pd.DataFrame(
        {
            "instrument": "US10",
            "ts": pd.to_datetime(
                ["2010-08-24", "2010-08-25", "2010-11-24", "2010-11-25"]
            ),
            "price_contract": ["20100900", "20101200", "20101200", "20110300"],
        }
    )
    rolls = pd.DataFrame(
        {
            "instrument": "US10",
            "ts": pd.to_datetime(["2010-08-25"]),
            "current_contract": ["20100900"],
            "next_contract": ["20101200"],
        }
    )
    res = ver.roll_calendar_agreement(mult, rolls)
    assert (res["switches"], res["matched"]) == (2, 1)
    assert res["first_unmatched"] == ["US10 2010-11-25 20101200->20110300"]


def _settles_for(mult_one: pd.DataFrame, offset: float) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "session_date": mult_one["session_date"],
            "contract": [
                ver.contract_label("ZN", c) for c in mult_one["price_contract"]
            ],
            "settle": mult_one["price"] + offset,
        }
    )


def test_settle_comparison_grades_by_ticks(tmp_path):
    root = _write_drop(tmp_path / "drop", instruments=(("US10", 1, 120.0),))
    one = pst.parse_file(root / "data/futures/multiple_prices_csv/US10.csv", "multiple")
    one = one.assign(instrument="US10")
    tick = 1 / 64
    exact = ver.compare_to_settles(one, _settles_for(one, 0.0), "ZN", tick)
    assert exact["sessions"] == len(one) and exact["median_ticks"] == 0
    assert ver.grade_settles(exact) == PASS
    far = ver.compare_to_settles(one, _settles_for(one, 10 * tick), "ZN", tick)
    assert ver.grade_settles(far) == FAIL
    near = ver.compare_to_settles(one, _settles_for(one, 2 * tick), "ZN", tick)
    assert ver.grade_settles(near) == WARN
    short = ver.compare_to_settles(
        one.head(100), _settles_for(one.head(100), 0.0), "ZN", tick
    )
    assert ver.grade_settles(short) == WARN


def test_contract_label_matches_our_contract_ids():
    assert ver.contract_label("ZN", "20100900") == "ZNU2010"
    assert ver.contract_label("ZN", "20111200") == "ZNZ2011"


NETWORK_MODULES = {
    "urllib",
    "requests",
    "http",
    "socket",
    "httpx",
    "aiohttp",
    "ftplib",
    "urllib3",
}


@pytest.mark.parametrize("module", [local_files, pst, ing])
def test_ingest_modules_have_no_network_code(module):
    tree = ast.parse(Path(module.__file__).read_text())
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert not imported & NETWORK_MODULES


def test_monthly_returns_separate_snapshot_timing_from_real_differences():
    """A price read at another time of day blurs daily returns but hardly monthly ones; another market does not agree."""
    rng = np.random.default_rng(7)
    days = pd.bdate_range("2012-01-02", "2019-12-31")
    settle = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, len(days))))
    settles = pd.DataFrame(
        {
            "session_date": days,
            "contract": ver.contract_label("ZN", "20991200"),
            "settle": settle,
        }
    )
    snapshot = pd.DataFrame(
        {
            "ts": days + pd.Timedelta(hours=23),
            "session_date": days,
            "price": settle * (1 + rng.normal(0, 0.002, len(days))),
            "price_contract": "20991200",
        }
    )
    res = ver.horizon_agreement(ver.same_contract_returns(snapshot, settles, "ZN"))
    assert res["daily"]["corr"] < res["weekly"]["corr"] < res["monthly"]["corr"]
    assert res["monthly"]["corr"] > 0.99 and ver.grade_horizons(res) == PASS
    assert abs(res["monthly"]["corr"] - res["monthly"]["timing_only_reference"]) < 0.01
    other = snapshot.assign(
        price=100 * np.exp(np.cumsum(rng.normal(0, 0.01, len(days))))
    )
    assert (
        ver.grade_horizons(
            ver.horizon_agreement(ver.same_contract_returns(other, settles, "ZN"))
        )
        == WARN
    )
