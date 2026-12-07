"""CFTC COT connector and ingest (IDEA-073, G61): parsing, the open-interest identity, the API read-back,
and that a failed run writes nothing."""

from __future__ import annotations

import io
import json
import zipfile

import pandas as pd
import pytest

from alpha_research.quant_data.connectors import cftc_cot as cot
from alpha_research.quant_data.pipelines import ingest_cftc_cot as ing
from alpha_research.quant_data.qconfig import QuantDataSettings

LEGACY_HEADER = (
    "Market and Exchange Names,As of Date in Form YYMMDD,As of Date in Form YYYY-MM-DD,CFTC Contract Market Code,"
    "Open Interest (All),Noncommercial Positions-Long (All),Noncommercial Positions-Short (All),"
    "Noncommercial Positions-Spreading (All),Commercial Positions-Long (All),Commercial Positions-Short (All),"
    " Total Reportable Positions-Long (All),Nonreportable Positions-Long (All),Nonreportable Positions-Short (All)"
)


def _legacy_row(code, day, oi=100, ncl=30, ncs=10, sp=5, cl=40, cs=70, nrl=25, nrs=15):
    return f'"GOLD - COMMODITY EXCHANGE INC.",{day[2:].replace("-", "")},{day},{code},{oi},{ncl},{ncs},{sp},{cl},{cs},{ncl + sp + cl},{nrl},{nrs}'


def _zip(text: str, member: str = "annual.txt") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(member, text)
    return buf.getvalue()


def test_normalise_and_parse_keep_published_columns():
    blob = _zip("\n".join([LEGACY_HEADER, _legacy_row("88691", "2017-01-03")]))
    frame = cot.parse_file(blob)
    assert frame.loc[0, "market_code"] == "088691"
    assert frame.loc[0, "report_date"] == pd.Timestamp("2017-01-03")
    assert frame.loc[0, "total_reportable_positions_long_all"] == 75
    assert (
        cot.normalise(" Total Reportable Positions-Long (All)")
        == "total_reportable_positions_long_all"
    )
    assert cot.normalise("Swap__Positions_Short_All") == "swap_positions_short_all"


def test_dates_in_both_published_formats():
    got = cot.parse_dates(pd.Series(["2017-01-03", "12/27/2016 12:00:00 AM"]))
    assert list(got) == [pd.Timestamp("2017-01-03"), pd.Timestamp("2016-12-27")]
    with pytest.raises(ValueError, match="unreadable"):
        cot.parse_dates(pd.Series(["27.12.2016"]))


def test_identity_flags_a_row_that_does_not_add_up():
    good = _legacy_row("088691", "2017-01-03")
    bad = _legacy_row("088691", "2017-01-10", oi=101)
    frame = cot.parse_file(_zip("\n".join([LEGACY_HEADER, good, bad])))
    breaks = cot.legacy_identity_breaks(frame)
    assert list(breaks["report_date"]) == [pd.Timestamp("2017-01-10")]
    assert breaks.iloc[0]["long_gap"] == -1


def test_file_names_cover_the_history():
    assert cot.file_names("legacy", 1988) == [
        "deacot1986.zip",
        "deacot1987.zip",
        "deacot1988.zip",
    ]
    assert cot.file_names("financial", 2018) == [
        "fin_fut_txt_2006_2016.zip",
        "fut_fin_txt_2017.zip",
        "fut_fin_txt_2018.zip",
    ]


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    return QuantDataSettings(
        data_lake_root=tmp_path / "lake",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "lake" / "x.duckdb",
    )


def _files():
    rows = {
        "deacot1986.zip": [_legacy_row("088691", "1986-01-14")],
        "deacot1987.zip": [
            _legacy_row("088691", "1987-01-13"),
            _legacy_row("088691", "1987-01-16", oi=99),
        ],
    }
    return {name: _zip("\n".join([LEGACY_HEADER] + r)) for name, r in rows.items()}


def _api(report, code, day):
    return [
        {
            "open_interest_all": "100",
            "comm_positions_long_all": "40",
            "comm_positions_short_all": "70",
            "noncomm_positions_long_all": "30",
            "noncomm_positions_short_all": "10",
        }
    ]


def test_ingest_writes_raw_clean_manifest_and_counts_anomalies(settings):
    files = _files()
    m = ing.ingest_cftc_cot(
        fetch=files.__getitem__,
        fetch_rows=_api,
        settings=settings,
        reports=("legacy",),
        last_year=1987,
        pause=0,
    )
    assert m.status == "success"
    assert m.outputs["legacy"]["rows"] == 3
    # one Friday date, and that row's open interest (99) breaks the identity
    assert m.anomalies["legacy_not_tuesday"] == 1
    assert m.anomalies["legacy_identity_breaks"] == 1
    # the latest gold row (OI 99) disagrees with the API's 100: one value differs
    assert m.anomalies["legacy_api_mismatches"] == 1
    assert (
        m.anomalies["legacy_api_missing"] == 3
    )  # the three other sample markets are not in the files
    root = settings.data_lake_root
    assert (
        root / "raw/official/positions/cftc_cot/native/report=legacy/deacot1987.zip"
    ).read_bytes() == files["deacot1987.zip"]
    clean = ing.load_cot("legacy", settings)
    assert len(clean) == 3 and clean["market_code"].eq("088691").all()
    manifest = json.loads(
        (
            root / "clean/official/positions/cftc_cot/native/_ingest_manifest.json"
        ).read_text()
    )
    assert [f["name"] for f in manifest["files"]] == [
        "deacot1986.zip",
        "deacot1987.zip",
    ]


def test_failed_fetch_leaves_the_lake_untouched(settings):
    files = _files()

    def fetch(name):
        if name == "deacot1987.zip":
            raise RuntimeError("network down")
        return files[name]

    with pytest.raises(RuntimeError, match="network down"):
        ing.ingest_cftc_cot(
            fetch=fetch,
            fetch_rows=_api,
            settings=settings,
            reports=("legacy",),
            last_year=1987,
            pause=0,
        )
    root = settings.data_lake_root
    assert not (root / "raw/official/positions/cftc_cot/native/report=legacy").exists()
    assert not (root / "clean/official/positions/cftc_cot/native/table=legacy").exists()


def test_verify_grades_rounding_warn_and_a_bad_file_fail(settings):
    from datetime import date

    from alpha_research.quant_data import verify_cftc_cot as v

    rows = {
        "deacot1986.zip": [_legacy_row("088691", "1986-01-14")],
        "deacot1987.zip": [
            _legacy_row("088691", "1987-01-13"),
            _legacy_row("088691", "1987-01-20", oi=101),
        ],
    }
    files = {name: _zip("\n".join([LEGACY_HEADER] + r)) for name, r in rows.items()}

    def api(
        report, code, day
    ):  # the API agrees with every stored row, the one off the identity too
        rows = _api(report, code, day)
        rows[0]["open_interest_all"] = "101" if day == "1987-01-20" else "100"
        return rows

    ing.ingest_cftc_cot(
        fetch=files.__getitem__,
        fetch_rows=api,
        settings=settings,
        reports=("legacy",),
        last_year=1987,
        pause=0,
    )
    clean = settings.data_lake_root / "clean/official/positions/cftc_cot/native"
    manifest = json.loads((clean / "_ingest_manifest.json").read_text())
    # the verifier reads every report; give the two not ingested here empty-but-valid entries
    for report in ("disaggregated", "financial"):
        manifest["outputs"][report] = {"rows": 0}
    (clean / "_ingest_manifest.json").write_text(json.dumps(manifest))
    real_load = v.load_cot
    v.load_cot = (
        lambda report, s: real_load(report, s)
        if report == "legacy"
        else pd.DataFrame(
            {
                "market_code": pd.Series(dtype=str),
                "report_date": pd.Series(dtype="datetime64[ns]"),
                **{c: pd.Series(dtype=float) for c in v.NON_NEGATIVE[report]},
            }
        )
    )
    try:
        report = v.verify(settings, today=date(1987, 1, 30))
        assert report["status"] == "WARN" and not report["fail"], report["fail"]
        assert report["stats"]["legacy"]["identity_breaks"] == 1
        raw = (
            settings.data_lake_root
            / "raw/official/positions/cftc_cot/native/report=legacy/deacot1987.zip"
        )
        raw.write_bytes(b"PK tampered")
        report = v.verify(settings, today=date(1987, 1, 30))
        assert report["status"] == "FAIL" and any("sha256" in f for f in report["fail"])
    finally:
        v.load_cot = real_load
