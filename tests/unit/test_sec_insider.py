"""SEC insider transactions connector, ingest and verifier (IDEA-084, G89): parsing the quarterly tables, the
read-back against an original filing, the tail rule, that a failed run writes nothing, and the verifier's grades.
Synthetic files only; no network."""

from __future__ import annotations

import io
import zipfile
from datetime import date
from types import SimpleNamespace

import pandas as pd
import pytest

from alpha_research.quant_data import verify_sec_insider as v
from alpha_research.quant_data.connectors import sec_insider as sec
from alpha_research.quant_data.pipelines import ingest_sec_insider as ing
from alpha_research.quant_data.qconfig import QuantDataSettings

SUB_COLS = [
    "ACCESSION_NUMBER",
    "FILING_DATE",
    "PERIOD_OF_REPORT",
    "DATE_OF_ORIG_SUB",
    "NO_SECURITIES_OWNED",
    "NOT_SUBJECT_SEC16",
    "FORM3_HOLDING_REPORTED",
    "FORM4_TRANS_REPORTED",
    "DOCUMENT_TYPE",
    "ISSUERCIK",
    "ISSUERNAME",
    "ISSUERTRADINGSYMBOL",
    "REMARKS",
]
OWN_COLS = [
    "ACCESSION_NUMBER",
    "RPTOWNERCIK",
    "RPTOWNERNAME",
    "RPTOWNER_RELATIONSHIP",
    "RPTOWNER_TITLE",
    "RPTOWNER_TXT",
    "RPTOWNER_STREET1",
    "RPTOWNER_CITY",
]
TR_COLS = [
    "ACCESSION_NUMBER",
    "NONDERIV_TRANS_SK",
    "SECURITY_TITLE",
    "TRANS_DATE",
    "DEEMED_EXECUTION_DATE",
    "TRANS_FORM_TYPE",
    "TRANS_CODE",
    "EQUITY_SWAP_INVOLVED",
    "TRANS_TIMELINESS",
    "TRANS_SHARES",
    "TRANS_PRICEPERSHARE",
    "TRANS_ACQUIRED_DISP_CD",
    "SHRS_OWND_FOLWNG_TRANS",
    "DIRECT_INDIRECT_OWNERSHIP",
    "NATURE_OF_OWNERSHIP",
]


def _tsv(cols, rows):
    return "\n".join(["\t".join(cols)] + ["\t".join(r) for r in rows]) + "\n"


def _quarter_zip(
    acc_prefix: str, filed: str, n: int = 2, issuer: str = "320193"
) -> bytes:
    subs, owns, trs = [], [], []
    for i in range(n):
        acc = f"{acc_prefix}-{i:06d}"
        subs.append(
            [
                acc,
                filed,
                filed,
                "",
                "0",
                "0",
                "",
                "",
                "4",
                issuer,
                "ACME CORP",
                "ACME",
                "a remark",
            ]
        )
        owns.append(
            [acc, f"{1000 + i}", "DOE JOHN", "Director", "", "", "1 MAIN ST", "TOWN"]
        )
        trs.append(
            [
                acc,
                "1",
                "Common Stock",
                filed,
                "",
                "4",
                "P",
                "0",
                "",
                "100",
                "12.5",
                "A",
                "1100",
                "D",
                "",
            ]
        )
        trs.append(
            [
                acc,
                "2",
                "Common Stock",
                filed,
                "",
                "4",
                "S",
                "0",
                "",
                "40",
                "13",
                "D",
                "1060",
                "D",
                "",
            ]
        )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("SUBMISSION.tsv", _tsv(SUB_COLS, subs))
        z.writestr("REPORTINGOWNER.tsv", _tsv(OWN_COLS, owns))
        z.writestr("NONDERIV_TRANS.tsv", _tsv(TR_COLS, trs))
        z.writestr("FOOTNOTES.tsv", "ACCESSION_NUMBER\tFOOTNOTE_ID\tFOOTNOTE_TXT\n")
    return buf.getvalue()


ORIGINAL = """<SEC-DOCUMENT>
<XML>
<ownershipDocument>
  <nonDerivativeTable>
    <nonDerivativeTransaction>
      <transactionDate><value>{d}</value></transactionDate>
      <transactionCoding><transactionFormType>4</transactionFormType><transactionCode>P</transactionCode></transactionCoding>
      <transactionAmounts>
        <transactionShares><value>100</value></transactionShares>
        <transactionPricePerShare><value>12.50</value></transactionPricePerShare>
        <transactionAcquiredDisposedCode><value>A</value></transactionAcquiredDisposedCode>
      </transactionAmounts>
    </nonDerivativeTransaction>
    <nonDerivativeTransaction>
      <transactionDate><value>{d}</value></transactionDate>
      <transactionCoding><transactionFormType>4</transactionFormType><transactionCode>S</transactionCode></transactionCoding>
      <transactionAmounts>
        <transactionShares><value>40</value></transactionShares>
        <transactionPricePerShare><value>13</value></transactionPricePerShare>
        <transactionAcquiredDisposedCode><value>D</value></transactionAcquiredDisposedCode>
      </transactionAmounts>
    </nonDerivativeTransaction>
    <nonDerivativeTransaction>
      <transactionDate><value>{d}</value></transactionDate>
      <transactionCoding><transactionFormType>4</transactionFormType><transactionCode>F</transactionCode></transactionCoding>
      <transactionAmounts>
        <transactionShares><value>7</value></transactionShares>
        <transactionAcquiredDisposedCode><value>D</value></transactionAcquiredDisposedCode>
      </transactionAmounts>
    </nonDerivativeTransaction>
  </nonDerivativeTable>
</ownershipDocument>
</XML>
</SEC-DOCUMENT>"""

FILED = {"2006q1": "15-FEB-2006", "2006q2": "15-MAY-2006", "2006q3": "15-AUG-2006"}


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    return QuantDataSettings(
        data_lake_root=tmp_path / "lake",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "lake" / "x.duckdb",
    )


def _fetch_quarter(available):
    def fetch(q):
        if q not in available:
            return None
        return _quarter_zip(f"0000000000-{q[2:4]}{q[5]}", FILED[q]), "test://" + q

    return fetch


def _fetch_issuer(cik):
    return {
        "cik": cik,
        "status": 200,
        "name": "ACME CORP",
        "sic": 3571,
        "sic_description": "Computers",
    }


def _fetch_original(prices=None):
    def fetch(cik, acc):
        d = {"1": "2006-02-15", "2": "2006-05-15", "3": "2006-08-15"}[acc[13]]
        text = ORIGINAL.format(d=d)
        return text.replace("12.50", prices) if prices else text

    return fetch


def test_quarters_and_windows():
    assert sec.quarters("2006q1", "2007q2") == [
        "2006q1",
        "2006q2",
        "2006q3",
        "2006q4",
        "2007q1",
        "2007q2",
    ]
    assert sec.quarter_window("2006q4") == (
        pd.Timestamp("2006-10-01"),
        pd.Timestamp("2006-12-31"),
    )
    assert sec.file_name("2015q1") == "2015q1_form345.zip"


def test_parse_quarter_types_dates_and_drops_owner_details():
    frames, bad = sec.parse_quarter(_quarter_zip("0000000000-061", "15-FEB-2006"))
    sub, own, tr = (
        frames["SUBMISSION"],
        frames["REPORTINGOWNER"],
        frames["NONDERIV_TRANS"],
    )
    assert sub.loc[0, "filing_date"] == pd.Timestamp("2006-02-15")
    assert sub.loc[0, "aff10b5one"] == ""  # absent before 2023: kept as an empty column
    assert "rptownername" not in own.columns and "rptowner_street1" not in own.columns
    assert tr["trans_shares"].tolist() == [100, 40, 100, 40]
    assert tr["trans_pricepershare"].iloc[0] == 12.5
    assert bad == {}


def test_flags_are_normalised_and_odd_values_counted():
    blob = _quarter_zip("0000000000-061", "15-FEB-2006")
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(blob)) as src, zipfile.ZipFile(buf, "w") as z:
        for n in src.namelist():
            text = src.read(n).decode()
            if n == "SUBMISSION.tsv":
                rows = text.strip().split("\n")
                flags = ["AFF10B5ONE", "true", "maybe"]
                text = "\n".join(r + "\t" + f for r, f in zip(rows, flags)) + "\n"
            z.writestr(n, text)
    frames, bad = sec.parse_quarter(buf.getvalue())
    assert frames["SUBMISSION"]["aff10b5one"].tolist() == ["1", ""]
    assert bad == {"SUBMISSION.AFF10B5ONE": 1}


def test_unparseable_dates_are_counted_not_dropped():
    blob = _quarter_zip("0000000000-061", "31-FOO-2006")
    frames, bad = sec.parse_quarter(blob)
    assert frames["SUBMISSION"]["filing_date"].isna().all()
    assert bad["SUBMISSION.FILING_DATE"] == 2


def test_missing_required_column_raises():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("SUBMISSION.tsv", _tsv(["ACCESSION_NUMBER"], [["x"]]))
        z.writestr("REPORTINGOWNER.tsv", _tsv(OWN_COLS, []))
        z.writestr("NONDERIV_TRANS.tsv", _tsv(TR_COLS, []))
    with pytest.raises(ValueError, match="SUBMISSION lacks columns"):
        sec.parse_quarter(buf.getvalue())


def test_parse_original_reads_table_one():
    rows = sec.parse_original(ORIGINAL.format(d="2006-02-15"))
    assert [r["trans_code"] for r in rows] == ["P", "S", "F"]
    assert rows[0]["trans_shares"] == 100 and rows[0]["trans_pricepershare"] == 12.5
    assert rows[2]["trans_pricepershare"] is None
    with pytest.raises(ValueError):
        sec.parse_original("<html>no filing</html>")


FAKE_AGENT = "Test Client test-client@example.invalid"


def _no_http(*a, **k):
    raise AssertionError("an HTTP call was made")


@pytest.fixture
def agent(monkeypatch):
    monkeypatch.setattr(
        sec, "_load_env", lambda: None
    )  # never read the real .env in tests
    monkeypatch.setattr(sec, "PACER", sec._Pacer(rate=1000))
    monkeypatch.setenv(sec.ENV_VAR, FAKE_AGENT)
    return monkeypatch


def test_get_raises_refused_on_403_without_the_agent_value(agent):
    sent = {}

    def fake_get(url, headers, timeout):
        sent.update(headers)
        return SimpleNamespace(status_code=403)

    with pytest.raises(sec.Refused) as err:
        sec.get("https://www.sec.gov/x", SimpleNamespace(get=fake_get))
    assert sent["User-Agent"] == FAKE_AGENT
    assert FAKE_AGENT not in str(err.value) and "example.invalid" not in str(err.value)


def test_a_missing_agent_refuses_before_any_http_call(agent):
    agent.delenv(sec.ENV_VAR)
    with pytest.raises(sec.NoUserAgent, match="SEC_USER_AGENT is not set"):
        sec.get("https://www.sec.gov/x", SimpleNamespace(get=_no_http))
    agent.setenv(sec.ENV_VAR, "  ")
    with pytest.raises(sec.NoUserAgent, match="not set"):
        sec.fetch_quarter("2006q1", SimpleNamespace(get=_no_http))


@pytest.mark.parametrize(
    "bad", ["Test Client no-contact", "Tëst Client tëst@example.invalid"]
)
def test_a_malformed_agent_refuses_without_echoing_it(agent, bad):
    agent.setenv(sec.ENV_VAR, bad)
    with pytest.raises(sec.NoUserAgent) as err:
        sec.get("https://www.sec.gov/x", SimpleNamespace(get=_no_http))
    assert bad not in str(err.value) and "Client" not in str(err.value)


def test_ingest_writes_tables_codes_and_a_matching_readback(settings):
    m = ing.ingest_sec_insider(
        fetch_quarter=_fetch_quarter({"2006q1", "2006q2"}),
        fetch_issuer=_fetch_issuer,
        fetch_original=_fetch_original(),
        settings=settings,
        first="2006q1",
        last="2006q3",
    )
    assert m.status == "success"
    assert m.anomalies["tail_quarters_missing"] == 1
    assert (
        m.anomalies["readback_checked"] == 3 and m.anomalies["readback_mismatched"] == 0
    )
    assert m.outputs["rows_by_table"] == {
        "submission": 4,
        "reportingowner": 4,
        "nonderiv_trans": 8,
    }
    tr = ing.load_insider("nonderiv_trans", settings)
    assert set(tr["quarter"]) == {"2006q1", "2006q2"}
    two = ing.load_insider(
        "nonderiv_trans", settings, columns=["trans_code", "quarter"]
    )
    assert list(two.columns) == ["trans_code", "quarter"] and len(two) == len(tr)
    codes = ing.load_insider("issuer_sic", settings)
    assert codes["sic"].tolist() == [3571]


def test_readback_rounds_half_up_like_the_sec():
    """Golden case from the first ingest (2016 Q2 filing, 2026-12-12): the original reports 7.1750 a share and the
    SEC's flat file publishes 7.18; a float round of 7.175 gives 7.17 and flagged a false mismatch.
    """
    flat = [
        {
            "trans_code": "P",
            "trans_date": pd.Timestamp("2016-06-10"),
            "trans_shares": 22252.0,
            "trans_pricepershare": 7.18,
            "trans_acquired_disp_cd": "A",
        }
    ]
    original = [dict(flat[0], trans_pricepershare=float("7.1750"))]
    assert ing._rows(flat) == ing._rows(original)
    assert ing._rows([dict(flat[0], trans_pricepershare=7.165)]) != ing._rows(original)


def test_readback_counts_a_differing_price(settings):
    m = ing.ingest_sec_insider(
        fetch_quarter=_fetch_quarter({"2006q1"}),
        fetch_issuer=_fetch_issuer,
        fetch_original=_fetch_original(prices="12.75"),
        settings=settings,
        first="2006q1",
        last="2006q1",
        readback_per_year=1,
    )
    assert m.anomalies["readback_mismatched"] == 1


def test_a_missing_middle_quarter_fails_and_writes_nothing(settings):
    with pytest.raises(RuntimeError, match="not posted"):
        ing.ingest_sec_insider(
            fetch_quarter=_fetch_quarter({"2006q1", "2006q3"}),
            fetch_issuer=_fetch_issuer,
            fetch_original=_fetch_original(),
            settings=settings,
            first="2006q1",
            last="2007q2",
        )
    clean = settings.data_lake_root / "clean/official/positions/sec_insider/native"
    assert not list(clean.glob("table=*"))
    raw = settings.data_lake_root / "raw/official/positions/sec_insider/native"
    assert not list(raw.glob("quarter=*"))
    # the downloads before the failure are staged, and a rerun reads them instead of fetching again
    assert sorted(p.name for p in (raw / "_incoming").iterdir()) == [
        "2006q1_form345.zip"
    ]
    fetched = []

    def fetch(q):
        fetched.append(q)
        return _fetch_quarter({"2006q1", "2006q2"})(q)

    m = ing.ingest_sec_insider(
        fetch_quarter=fetch,
        fetch_issuer=_fetch_issuer,
        fetch_original=_fetch_original(),
        settings=settings,
        first="2006q1",
        last="2006q2",
    )
    assert m.status == "success" and fetched == ["2006q2"]
    assert not list((raw / "_incoming").iterdir())
    assert (raw / "quarter=2006q1" / "2006q1_form345.zip").exists()


def test_issuer_cache_resumes(tmp_path):
    calls = []

    def fetch(cik):
        calls.append(cik)
        return _fetch_issuer(cik)

    path = tmp_path / "cache.parquet"
    ing.issuer_codes([1, 2], path, fetch, save_every=1)
    ing.issuer_codes([1, 2, 3], path, fetch, save_every=1)
    assert calls == [1, 2, 3]


def test_verify_counts_issuers_by_integer_cik(settings):
    """Golden case from the first ingest: one issuer published as 0000320193 in one quarter and 320193 in another
    is one issuer with one SIC lookup, not two."""

    def fetch(q):
        issuer = {"2006q1": "0000320193", "2006q2": "320193"}[q]
        return (
            _quarter_zip(f"0000000000-{q[2:4]}{q[5]}", FILED[q], issuer=issuer),
            "test://" + q,
        )

    ing.ingest_sec_insider(
        fetch_quarter=fetch,
        fetch_issuer=_fetch_issuer,
        fetch_original=_fetch_original(),
        settings=settings,
        first="2006q1",
        last="2006q2",
    )
    report = v.verify(settings, today=date(2006, 9, 1))
    assert not any("SIC lookup" in f for f in report["fail"]), report["fail"]
    assert (
        report["stats"]["issuers"] == 1 and report["stats"]["issuer_cik_spellings"] == 2
    )


def test_verify_grades_a_clean_run_warn_and_a_tampered_file_fail(settings):
    ing.ingest_sec_insider(
        fetch_quarter=_fetch_quarter({"2006q1", "2006q2"}),
        fetch_issuer=_fetch_issuer,
        fetch_original=_fetch_original(),
        settings=settings,
        first="2006q1",
        last="2006q2",
    )
    report = v.verify(settings, today=date(2006, 9, 1))
    assert report["status"] == "WARN", report["fail"]
    assert report["stats"]["purchase_accessions_with_sic"] == 1.0
    raw = (
        settings.data_lake_root
        / "raw/official/positions/sec_insider/native/quarter=2006q1/2006q1_form345.zip"
    )
    raw.write_bytes(raw.read_bytes() + b"x")
    report = v.verify(settings, today=date(2006, 9, 1))
    assert report["status"] == "FAIL"
    assert any("sha256" in f for f in report["fail"])
