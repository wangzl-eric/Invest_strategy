"""EIA NYMEX energy futures history: connector, ingest, verifier, fault injection (IDEA-060)."""

from __future__ import annotations

import io
import json

import pandas as pd
import pytest

from alpha_research.quant_data import tracker
from alpha_research.quant_data import verify_eia_futures as ve
from alpha_research.quant_data.connectors import eia_futures as ef
from alpha_research.quant_data.pipelines import ingest_eia_futures as ing
from alpha_research.quant_data.qconfig import QuantDataSettings

SESSIONS = pd.bdate_range("2023-01-02", "2023-12-15")
TODAY = str(SESSIONS[-1].date())
BASE = {"CL": 70.0, "HO": 2.5, "RB": 2.2, "NG": 3.0}
GOLD = [("2023-01-02", "CL", 1, 70.5), ("2023-01-03", "NG", 4, 3.591)]


def price(product: str, k: int, i: int) -> float:
    """A smooth synthetic settle: contract k a little above contract 1, slow drift."""
    step = 0.01 if product == "CL" else 0.001
    return round(BASE[product] * (1 + 0.01 * (k - 1)) + 0.5 * (k == 1) + step * i, 4)


def table(series: ef.Series, sessions=SESSIONS) -> list[list]:
    return [
        [
            str(d.date()),
            price(series.product, series.contract, i)
            - 0.5 * (series.contract == 1)
            + 0.5,
        ]
        for i, d in enumerate(sessions)
    ]


def blob(series: ef.Series, rows=None, key=None) -> bytes:
    """A stand-in for one history file: the sheet's cells as JSON."""
    rows = table(series) if rows is None else rows
    return json.dumps({"key": key or series.key, "rows": rows}).encode()


def fake_read_excel(buf, sheet_name=None, header=None, engine=None):
    """The 'Data 1' sheet as pandas reads it: two header rows, titles, then data."""
    assert sheet_name == ef.SHEET and header is None and engine == "xlrd"
    doc = json.loads(buf.read() if isinstance(buf, io.BytesIO) else buf)
    cells = [
        ["Back to Contents", "Data 1: synthetic"],
        ["Sourcekey", doc["key"]],
        ["Date", "settle"],
    ]
    cells += [[pd.Timestamp(d), v] for d, v in doc["rows"]]
    return pd.DataFrame(cells)


@pytest.fixture(autouse=True)
def synthetic_sheets(monkeypatch):
    monkeypatch.setattr(ef.pd, "read_excel", fake_read_excel)


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    return QuantDataSettings(
        data_lake_root=tmp_path / "lake",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "lake" / "x.duckdb",
    )


def ingest(settings, fetch=blob, today=TODAY):
    return ing.ingest_eia_futures(fetch=fetch, settings=settings, today=today, pause=0)


def chain(product: str) -> pd.DataFrame:
    """A chain that agrees with the synthetic files (rank = contract - 1)."""
    rows = []
    for s in ef.all_series():
        if s.product != product:
            continue
        for d, v in table(s):
            rows.append({"session_date": d, "rank": s.contract - 1, "settle": v})
    return pd.DataFrame(rows)


def verify(settings, **kw):
    kw.setdefault("chain_reader", chain)
    kw.setdefault("golden_values", GOLD)
    kw.setdefault("today", TODAY)
    return ve.verify(settings, **kw)


def roots(settings):
    lake = settings.data_lake_root
    tail = "eia/futures_chain/nymex_energy_nearby/1d"
    return lake / "raw" / tail, lake / "clean" / tail


def rewrite(settings, product: str, change) -> None:
    """Fault injection: edit one clean product partition in place."""
    _, clean = roots(settings)
    path = clean / f"product={product}" / "part-000.parquet"
    change(pd.read_parquet(path)).to_parquet(path, index=False)


# ---------------------------------------------------------------- connector


def test_sixteen_series_with_keys_units_and_urls():
    series = ef.all_series()
    assert len(series) == 16 and len({s.key for s in series}) == 16
    by = {(s.product, s.contract): s for s in series}
    assert by[("CL", 1)].url.endswith("/pet/hist_xls/RCLC1d.xls")
    assert by[("NG", 4)].url.endswith("/ng/hist_xls/RNGC4d.xls")
    assert (
        by[("HO", 2)].key == "EER_EPD2F_PE2_Y35NY_DPG"
        and by[("RB", 3)].unit == "USD/gal"
    )


def test_parse_file_reads_rows_and_refuses_another_series():
    s = ef.all_series()[0]
    rows = ef.parse_file(blob(s), s)
    assert list(rows.columns) == ["date", "settle"] and len(rows) == len(SESSIONS)
    assert rows["settle"].iloc[0] == pytest.approx(70.5)
    with pytest.raises(ValueError, match="carries series"):
        ef.parse_file(blob(s, key="RCLC2"), s)
    with pytest.raises(ValueError, match="sheet shape"):
        ef.parse_file(blob(s, rows=[]), s)


@pytest.mark.parametrize(
    "day, utc", [("2024-01-10", "2024-01-10 23:00"), ("2023-07-10", "2023-07-10 22:00")]
)
def test_available_instant_is_six_pm_new_york(day, utc):
    got = ef.available_instant(pd.Series(pd.to_datetime([day]))).iloc[0]
    assert got == pd.Timestamp(utc, tz="UTC")


def test_clean_rows_long_table_sorted():
    series = ef.all_series()
    frame = ef.clean_rows({s.key: ef.parse_file(blob(s), s) for s in series})
    assert list(frame.columns) == list(ef.COLUMNS)
    assert len(frame) == 16 * len(SESSIONS)
    assert frame["date"].is_monotonic_increasing
    assert ef.clean_rows({}).empty


# ---------------------------------------------------------------- ingest


def test_ingest_writes_raw_clean_manifest_and_tracker(settings):
    m = ingest(settings)
    raw, clean = roots(settings)
    assert m.status == "success" and m.outputs["rows"] == 16 * len(SESSIONS)
    assert m.outputs["new_series"] == 16 and len(m.files) == 16
    assert len(list(raw.glob("series=*/original.xls"))) == 16
    assert len(ing.read_clean(clean)) == 16 * len(SESSIONS)
    assert (
        json.loads((clean / "_ingest_manifest.json").read_text())["status"] == "success"
    )
    events = tracker.read_events()
    assert events[-1]["kind"] == "ingest" and events[-1]["dataset"] == ing.EIA_ID.slug()


def test_second_run_keeps_originals_and_adds_nothing(settings):
    ingest(settings)
    m = ingest(settings)
    assert m.outputs["new_series"] == 0 and m.anomalies["revised_series"] == 0


def test_revision_is_kept_beside_the_original_and_flagged(settings):
    ingest(settings)
    raw, clean = roots(settings)
    target = ef.all_series()[0]
    original = ing.original_path(raw, target.key).read_bytes()

    def revised(s):
        if s.key != target.key:
            return blob(s)
        rows = table(s)
        rows[5][1] += 1.0
        return blob(s, rows=rows)

    m = ingest(settings, fetch=revised, today="2023-12-20")
    assert m.anomalies["revised_series"] == 1
    assert ing.original_path(raw, target.key).read_bytes() == original
    assert (raw / f"series={target.key}" / "revised_2023-12-20.xls").exists()
    report = verify(settings)
    assert report["warn"]["L7_revised"] == [target.key] and not report["fail"]


def test_failed_fetch_leaves_the_lake_untouched(settings):
    last = ef.all_series()[-1]

    def broken(s):
        return blob(s, rows=[]) if s.key == last.key else blob(s)

    with pytest.raises(ValueError, match="sheet shape"):
        ingest(settings, fetch=broken)
    raw, clean = roots(settings)
    assert not list(raw.glob("series=*")) and not list(clean.glob("product=*"))
    assert verify(settings)["fail"]["L0_manifest"]


# ---------------------------------------------------------------- verifier


def test_clean_lake_has_only_the_standing_warn(settings):
    ingest(settings)
    report = verify(settings)
    assert not report["fail"], report["fail"]
    assert report["warn"] == {"L5_no_second_source": ["HO", "RB"]}
    assert report["status"] == "WARN" and all(g["pass"] for g in report["golden"])
    assert len(report["L5_chain"]) == 8
    assert all(
        r["match"] == 1.0 and r["common"] == len(SESSIONS) for r in report["L5_chain"]
    )
    assert report["stats"]["series"]["CL1"]["rows"] == len(SESSIONS)


def test_offline_and_stale_are_warns(settings):
    ingest(settings)
    report = verify(settings, offline=True, today="2024-06-01")
    assert report["status"] == "WARN" and not report["fail"]
    assert {"L5_second_source", "L2_stale"} <= set(report["warn"])


def test_report_files(settings, tmp_path):
    ingest(settings)
    path = ve.write_report(verify(settings), tmp_path / "report")
    assert json.loads(path.read_text())["status"] == "WARN"
    text = (tmp_path / "report" / "report.md").read_text()
    assert "Status: WARN" in text and "| CL1 |" in text and "Second source" in text


def test_fault_duplicate_row(settings):
    ingest(settings)
    rewrite(settings, "CL", lambda f: pd.concat([f, f.iloc[[0]]], ignore_index=True))
    fail = verify(settings)["fail"]
    assert "L1_duplicate_keys" in fail and "L0_rows" in fail


def test_fault_null_price_and_wrong_series_key(settings):
    ingest(settings)

    def corrupt(f):
        f.loc[0, "settle"] = None
        f.loc[f["contract"] == 2, "series"] = "RCLC9"
        return f

    rewrite(settings, "CL", corrupt)
    fail = verify(settings)["fail"]
    assert {"L1_null_settle", "L1_series"} <= set(fail)


def test_fault_weekend_date(settings):
    ingest(settings)

    def shift(f):
        f.loc[f.index[0], "date"] = pd.Timestamp("2023-01-07")
        f["available_at"] = ef.available_instant(f["date"])
        return f

    rewrite(settings, "HO", shift)
    assert "L2_weekend" in verify(settings)["fail"]


def test_fault_non_positive_price_outside_the_exception(settings):
    ingest(settings)

    def negative(f):
        f.loc[f.index[3], "settle"] = -1.0
        return f

    rewrite(settings, "RB", negative)
    report = verify(settings)
    assert report["fail"]["L3_non_positive"]["rows"] == 1
    assert report["stats"]["non_positive"] == 1


def test_the_one_allowed_negative_price_is_not_a_fail():
    days = pd.to_datetime(["2020-04-17", "2020-04-20", "2020-04-21"])
    parsed = {
        s.key: pd.DataFrame({"date": days, "settle": [18.27, -37.63, 10.01]})
        for s in ef.all_series()
        if s.product == "CL" and s.contract == 1
    }
    frame = ef.clean_rows(parsed)
    fail, warn, stats = ve.check_rows(frame, "2020-04-21")
    assert "L3_non_positive" not in fail and stats["non_positive"] == 1
    assert "L3_daily_move" in warn
    frame.loc[frame["date"] == days[2], "settle"] = -0.01
    assert "L3_non_positive" in ve.check_rows(frame, "2020-04-21")[0]


def test_fault_available_at_shifted(settings):
    ingest(settings)

    def early(f):
        f["available_at"] = f["available_at"] - pd.Timedelta(hours=3)
        return f

    rewrite(settings, "NG", early)
    assert verify(settings)["fail"]["L4_available_at"] == 4 * len(SESSIONS)


def test_fault_tampered_raw_file(settings):
    ingest(settings)
    raw, _ = roots(settings)
    target = ef.all_series()[2]
    rows = table(target)
    rows[0][1] = 1.23
    ing.original_path(raw, target.key).write_bytes(blob(target, rows=rows))
    assert verify(settings)["fail"]["L0_sha256"] == [target.key]


def test_fault_golden_value_and_absent_date(settings):
    ingest(settings)
    report = verify(
        settings,
        golden_values=[("2023-01-02", "CL", 1, 99.0), ("2019-01-02", "CL", 1, 1.0)],
    )
    got = report["fail"]["L6_golden"]
    assert [g["got"] for g in got] == [pytest.approx(70.5), None]


def test_warns_gap_daily_move_and_curve_ratio(settings):
    ingest(settings)

    def odd(f):
        f = f[~((f["contract"] == 2) & f["date"].between("2023-03-06", "2023-03-10"))]
        f = f.reset_index(drop=True)
        f.loc[
            (f["contract"] == 3) & (f["date"] == pd.Timestamp("2023-06-01")), "settle"
        ] *= 2.5
        return f

    rewrite(settings, "HO", odd)
    report = verify(settings)
    warn = report["warn"]
    assert {"L2_gaps", "L3_daily_move", "L3_curve_ratio"} <= set(warn)
    assert (
        warn["L2_gaps"]["by_series"] == {"HO2": 1}
        and warn["L2_gaps"]["longest_days"] == 10
    )
    assert set(report["fail"]) == {
        "L0_rows"
    }  # the removed rows no longer match the raw files


def off_chain(n_wrong=0, drop=0, extra=0):
    """A chain reader that disagrees with EIA on crude contract 1 only."""

    def reader(product):
        ref = chain(product)
        if product != "CL":
            return ref
        front = ref.index[ref["rank"] == 0]
        ref.loc[front[10 : 10 + n_wrong], "settle"] += 0.5
        ref = ref.drop(front[40 : 40 + drop])
        if extra:
            # weekend sessions the EIA files do not have, inside the common window
            more = pd.DataFrame(
                {
                    "session_date": [
                        str(d.date())
                        for d in pd.date_range("2023-02-04", periods=extra, freq="7D")
                    ],
                    "rank": 0,
                    "settle": 70.0,
                }
            )
            ref = pd.concat([ref, more], ignore_index=True)
        return ref

    return reader


def test_second_source_match_thresholds(settings):
    ingest(settings)
    n = len(SESSIONS)
    assert 1 - 1 / n >= ve.MATCH_WARN > 1 - 2 / n and 1 - 10 / n < ve.MATCH_FAIL
    one = verify(settings, chain_reader=off_chain(n_wrong=1))
    assert "L5_match" not in one["warn"] and not one["fail"]
    two = verify(settings, chain_reader=off_chain(n_wrong=2))
    assert list(two["warn"]["L5_match"]) == ["CL1"] and not two["fail"]
    ten = verify(settings, chain_reader=off_chain(n_wrong=10))
    assert list(ten["fail"]["L5_match"]) == ["CL1"]
    worst = [r for r in ten["L5_chain"] if r["product"] == "CL" and r["contract"] == 1][
        0
    ]
    assert worst["max_diff"] == pytest.approx(0.5) and len(worst["worst"]) == 5


def test_second_source_session_thresholds(settings):
    ingest(settings)
    n = len(SESSIONS)
    # EIA dates the chain does not have: any is a WARN, above 1% a FAIL
    few = verify(settings, chain_reader=off_chain(drop=1))
    assert few["warn"]["L5_eia_not_in_chain"] == {"CL1": 1} and not few["fail"]
    many = verify(settings, chain_reader=off_chain(drop=int(n * 0.01) + 2))
    assert "CL1" in many["fail"]["L5_eia_not_in_chain"]
    # chain sessions EIA lacks: any is a WARN, above 2% a FAIL
    some = verify(settings, chain_reader=off_chain(extra=2))
    assert some["warn"]["L5_chain_not_in_eia"] == {"CL1": 2} and not some["fail"]
    lots = verify(settings, chain_reader=off_chain(extra=int(n * 0.02) + 2))
    assert "CL1" in lots["fail"]["L5_chain_not_in_eia"]


def test_second_source_without_overlap_fails(settings):
    ingest(settings)

    def elsewhere(product):
        ref = chain(product)
        ref["rank"] = ref["rank"] + 10
        return ref

    assert len(verify(settings, chain_reader=elsewhere)["fail"]["L5_no_overlap"]) == 8
