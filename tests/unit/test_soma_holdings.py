"""NY Fed SOMA Treasury holdings: connector, ingest, verifier, fault injection (IDEA-030)."""

from __future__ import annotations

import gzip
import json

import pandas as pd
import pytest

from alpha_research.quant_data import tracker
from alpha_research.quant_data import verify_soma_holdings as vs
from alpha_research.quant_data.connectors import soma_holdings as sh
from alpha_research.quant_data.pipelines import ingest_soma_holdings as ing
from alpha_research.quant_data.qconfig import QuantDataSettings

DATES = ["2024-01-03", "2024-01-10", "2024-01-17", "2024-01-24"]
#: cusip -> (type, maturity, coupon, par on each of DATES; None = not held)
BOOK = {
    "912797AA1": ("Bills", "2024-06-27", "", [100e6, 100e6, 150e6, 150e6]),
    "91282CAA1": ("NotesBonds", "2030-05-15", "2.5", [900e6, 900e6, 900e6, 800e6]),
    "912810AA1": ("NotesBonds", "2050-02-15", "3", [None, 400e6, 400e6, 400e6]),
    "91282CFR1": ("FRNs", "2025-10-31", "", [50e6, 50e6, 50e6, 50e6]),
    "912828TP1": ("TIPS", "2032-01-15", "0.125", [200e6, 200e6, 200e6, 200e6]),
}
TIPS_IC = 20e6


def holdings(day: str) -> list[dict]:
    """The API's records for one as-of date (strings, "" for missing)."""
    i = DATES.index(day)
    out = []
    for cusip, (kind, maturity, coupon, pars) in BOOK.items():
        if pars[i] is None:
            continue
        before = (
            pars[i - 1] if i and pars[i - 1] is not None else (pars[i] if not i else 0)
        )
        out.append(
            {
                "asOfDate": day,
                "cusip": cusip,
                "maturityDate": maturity,
                "issuer": "",
                "spread": "",
                "coupon": coupon,
                "parValue": str(int(pars[i])),
                "inflationCompensation": str(int(TIPS_IC)) if kind == "TIPS" else "",
                "percentOutstanding": "0.25",
                "changeFromPriorWeek": str(int(pars[i] - before)),
                "changeFromPriorYear": "",
                "securityType": kind,
            }
        )
    return out


def summary(days: list[str] = DATES) -> list[dict]:
    rows = []
    for day in days:
        par = {"Bills": 0.0, "NotesBonds": 0.0, "FRNs": 0.0, "TIPS": 0.0}
        for r in holdings(day):
            par[r["securityType"]] += float(r["parValue"])
        rows.append(
            {
                "asOfDate": day,
                "mbs": "0.00",
                "cmbs": "0.00",
                "tips": str(int(par["TIPS"])),
                "frn": str(int(par["FRNs"])),
                "tipsInflationCompensation": str(int(TIPS_IC)),
                "notesbonds": str(int(par["NotesBonds"])),
                "bills": str(int(par["Bills"])),
                "agencies": "0",
                "total": str(int(sum(par.values()))),
            }
        )
    return rows


def h41() -> pd.Series:
    """The H.4.1 total ($mn) that agrees with the synthetic book."""
    return pd.Series(
        {
            pd.Timestamp(d): (sum(float(r["parValue"]) for r in holdings(d)) + TIPS_IC)
            / 1e6
            for d in DATES
        }
    )


def api_wam(day: str) -> float:
    frame = sh.clean_rows(holdings(day))
    return round(float(sh.wam_years(frame).iloc[0]), 2)


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    return QuantDataSettings(
        data_lake_root=tmp_path / "lake",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "lake" / "x.duckdb",
    )


def ingest(settings, days=DATES, fetch=holdings, **kw):
    return ing.ingest_soma_holdings(
        fetch_dates=lambda: list(days),
        fetch_holdings=fetch,
        fetch_summary=lambda: summary(list(days)),
        settings=settings,
        today="2024-01-26",
        pause=0,
        **kw,
    )


def verify(settings, **kw):
    kw.setdefault("fetch_h41", h41)
    kw.setdefault("fetch_wam", api_wam)
    kw.setdefault("golden_values", [("2024-01-03", {"bills": 100, "total": 1270})])
    return vs.verify(settings, today="2024-01-26", **kw)


def roots(settings):
    lake = settings.data_lake_root
    tail = "official/holdings/soma_treasury/native"
    return lake / "raw" / tail, lake / "clean" / tail


# ---------------------------------------------------------------- connector


def test_clean_rows_types_and_order():
    frame = sh.clean_rows(holdings("2024-01-10") + holdings("2024-01-03"))
    assert list(frame.columns) == list(sh.COLUMNS)
    assert frame["date"].is_monotonic_increasing
    bill = frame[frame["cusip"] == "912797AA1"].iloc[0]
    assert pd.isna(bill["coupon"]) and bill["par_value"] == 100e6
    tips = frame[frame["security_type"] == "TIPS"].iloc[0]
    assert tips["inflation_compensation"] == TIPS_IC and tips["coupon"] == 0.125
    assert sh.clean_rows([]).empty


@pytest.mark.parametrize(
    "asof, release",
    [
        ("2024-01-03", "2024-01-04 17:00"),  # Wednesday -> Thursday
        ("2024-12-24", "2024-12-26 17:00"),  # Tuesday before Christmas -> Thursday
        ("2019-11-28", "2019-11-29 17:00"),  # Thanksgiving Thursday -> Friday
        ("2024-06-18", "2024-06-20 17:00"),  # Tuesday before Juneteenth -> Thursday
        ("2020-11-10", "2020-11-12 17:00"),  # Tuesday before Veterans Day -> Thursday
    ],
)
def test_available_instant_is_next_federal_business_day(asof, release):
    got = sh.available_instant(pd.Series(pd.to_datetime([asof]))).iloc[0]
    assert got == pd.Timestamp(release, tz=sh.ET).tz_convert("UTC")
    assert got > pd.Timestamp(asof, tz="UTC") + pd.Timedelta(days=1)


def test_wam_is_par_weighted_days_over_365():
    frame = sh.clean_rows(
        [
            holdings("2024-01-03")[0]
            | {"maturityDate": "2025-01-02", "parValue": "300"},
            holdings("2024-01-03")[1]
            | {"maturityDate": "2026-01-02", "parValue": "100"},
        ]
    )
    assert sh.wam_years(frame).iloc[0] == pytest.approx(
        (365 * 300 + 730 * 100) / 400 / 365
    )


# ---------------------------------------------------------------- ingest


def test_ingest_writes_raw_clean_manifest_and_tracker(settings):
    m = ingest(settings)
    raw, clean = roots(settings)
    assert m.status == "success" and m.outputs["rows"] == 19 and m.outputs["dates"] == 4
    assert ing.stored_dates(raw) == DATES
    frame, totals = vs.read_clean(clean)
    assert len(frame) == 19 and len(totals) == 4
    assert (
        json.loads((clean / "_ingest_manifest.json").read_text())["status"] == "success"
    )
    events = tracker.read_events()
    assert (
        events[-1]["kind"] == "ingest" and events[-1]["dataset"] == ing.SOMA_ID.slug()
    )


def test_second_run_fetches_only_new_dates(settings):
    ingest(settings, days=DATES[:2])
    asked: list[str] = []

    def fetch(day):
        asked.append(day)
        return holdings(day)

    m = ingest(settings, fetch=fetch, recheck=1)
    assert asked == ["2024-01-17", "2024-01-24", "2024-01-10"]  # 2 new + 1 recheck
    assert m.outputs["new_dates"] == 2 and m.anomalies["revised_dates"] == 0


def test_revision_is_kept_beside_the_original_and_flagged(settings):
    ingest(settings)
    raw, _ = roots(settings)
    original = (raw / "asof=2024-01-24" / ing.HOLDINGS_FILE).read_bytes()

    def revised(day):
        rows = holdings(day)
        if day == "2024-01-24":
            rows[0] = rows[0] | {"parValue": "1"}
        return rows

    m = ingest(settings, fetch=revised)
    assert m.anomalies["revised_dates"] == 1
    assert (raw / "asof=2024-01-24" / ing.HOLDINGS_FILE).read_bytes() == original
    assert (raw / "asof=2024-01-24" / "revised_2024-01-26.json.gz").exists()
    assert "L7_revisions" in verify(settings)["warn"]


def test_failed_fetch_leaves_the_lake_untouched(settings):
    ingest(settings, days=DATES[:2])
    raw, clean = roots(settings)
    before = sorted(p.name for p in raw.glob("asof=*"))

    def broken(day):
        if day == "2024-01-24":
            return []
        return holdings(day)

    with pytest.raises(RuntimeError, match="empty"):
        ingest(settings, fetch=broken)
    assert sorted(p.name for p in raw.glob("asof=*")) == before
    assert len(vs.read_clean(clean)[0]) == 9


# ---------------------------------------------------------------- verifier


def test_clean_lake_passes(settings):
    ingest(settings)
    report = verify(settings)
    assert report["status"] == "PASS", (report["fail"], report["warn"])
    assert report["stats"]["change_identity_share"] == 1.0
    assert report["L5_h41"]["compared"] == 4 and report["L5_h41"]["max_rel"] == 0


def test_offline_is_a_warn_not_a_pass(settings):
    ingest(settings)
    report = verify(settings, offline=True)
    assert report["status"] == "WARN" and "L5_second_source" in report["warn"]


def test_report_files_and_cli_paths(settings, tmp_path):
    ingest(settings)
    path = vs.write_report(verify(settings), tmp_path / "report")
    assert json.loads(path.read_text())["status"] == "PASS"
    assert "Status: PASS" in (tmp_path / "report" / "report.md").read_text()


def rewrite(settings, year: int, change) -> None:
    """Fault injection: edit one clean holdings partition in place."""
    _, clean = roots(settings)
    path = clean / "table=holdings" / f"year={year}" / "part-000.parquet"
    frame = change(pd.read_parquet(path))
    frame.to_parquet(path, index=False)


def test_fault_duplicate_row(settings):
    ingest(settings)
    rewrite(settings, 2024, lambda f: pd.concat([f, f.iloc[[0]]], ignore_index=True))
    fail = verify(settings)["fail"]
    assert "L1_duplicate_keys" in fail and "L0_rows" in fail


def test_fault_par_scaled_breaks_summary_h41_and_golden(settings):
    ingest(settings)

    def scale(f):
        f.loc[f["cusip"] == "912797AA1", "par_value"] *= 100
        return f

    rewrite(settings, 2024, scale)
    fail = verify(settings)["fail"]
    assert {"L3_sum_bills", "L5_h41", "L6_golden"} <= set(fail)


def test_fault_available_at_before_release(settings):
    ingest(settings)

    def early(f):
        f["available_at"] = f["available_at"] - pd.Timedelta(days=2)
        return f

    rewrite(settings, 2024, early)
    assert "L4_available_at" in verify(settings)["fail"]


def test_fault_matured_negative_and_unknown_type(settings):
    ingest(settings)

    def corrupt(f):
        f.loc[0, "maturity_date"] = pd.Timestamp("2020-01-01")
        f.loc[1, "par_value"] = -5.0
        f.loc[2, "security_type"] = "Agency"
        return f

    rewrite(settings, 2024, corrupt)
    fail = verify(settings)["fail"]
    assert {"L3_matured", "L3_par_negative", "L1_security_type"} <= set(fail)


def test_fault_missing_week(settings):
    ingest(settings)
    rewrite(settings, 2024, lambda f: f[f["date"] != pd.Timestamp("2024-01-10")])
    fail = verify(settings)["fail"]
    assert {"L2_cadence", "L2_api_dates", "L2_summary_dates"} <= set(fail)


def test_fault_tampered_raw_file(settings):
    ingest(settings)
    raw, _ = roots(settings)
    path = raw / "asof=2024-01-17" / ing.HOLDINGS_FILE
    records = json.loads(gzip.decompress(path.read_bytes()))
    records[0]["parValue"] = "7"
    path.write_bytes(gzip.compress(ing.canonical(records)))
    assert verify(settings)["fail"]["L0_sha256"]["sample"] == ["2024-01-17"]


def test_warns_change_identity_issue_share_and_wam(settings):
    def odd(day):
        rows = holdings(day)
        for r in rows:
            r["changeFromPriorWeek"] = "123"
        rows[0]["percentOutstanding"] = "0.9"
        return rows

    ingest(settings, fetch=odd)
    report = verify(settings, fetch_wam=lambda day: api_wam(day) + 0.5)
    assert report["status"] == "WARN" and not report["fail"]
    assert {"L3_change_identity", "L3_issue_share", "L5_wam"} <= set(report["warn"])


def test_h41_small_gap_warns_large_gap_fails(settings):
    ingest(settings)
    assert "L5_h41" in verify(settings, fetch_h41=lambda: h41() * 1.001)["warn"]
    assert "L5_h41" in verify(settings, fetch_h41=lambda: h41() * 1.01)["fail"]
    report = verify(settings, fetch_h41=lambda: h41().iloc[:2])
    assert "L5_h41_missing" in report["warn"]


def test_inflation_compensation_not_itemised_is_a_warn(settings):
    def early(day):  # before 2007-03-14 the API sends "0" on every TIPS row
        return [
            r | {"inflationCompensation": "0" if r["securityType"] == "TIPS" else ""}
            for r in holdings(day)
        ]

    frame = sh.clean_rows(early("2024-01-03"))
    assert frame["inflation_compensation"].isna().all()

    ingest(settings, fetch=early)
    report = verify(settings, golden_values=[])
    assert "L3_inflation_not_itemised" in report["warn"] and not report["fail"]


def test_golden_date_absent_fails(settings):
    ingest(settings)
    report = verify(settings, golden_values=[("2012-06-27", {"total": 1_666_530})])
    assert report["fail"]["L6_golden"][0]["got"] == {}
