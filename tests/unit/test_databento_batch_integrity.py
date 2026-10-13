"""Fault-injection tests for SOP L0 (verified Databento batch downloads).

Each test injects one transport/completeness fault and asserts the ingest
refuses to continue. Offline: the Databento client is a fake that serves
files from memory.
"""

from __future__ import annotations

import hashlib
import warnings
from pathlib import Path

import pytest

from alpha_research.quant_data.io.databento_batch import (
    IngestIntegrityError,
    IngestManifest,
    check_file_coverage,
    check_record_count,
    data_files_by_month,
    download_verified,
    expected_months,
    file_window,
    interior_gaps,
    summarize_condition,
)

GOOD = b"dbn-bytes-for-august"
NAME = "glbx-mdp3-20260801-20260831.statistics.dbn.zst"


def _meta(content: bytes) -> dict:
    return {
        "size": len(content),
        "hash": "sha256:" + hashlib.sha256(content).hexdigest(),
    }


class _FakeBatch:
    def __init__(
        self,
        served: dict[str, bytes],
        listed: dict[str, dict],
        sdk_warning: str | None = None,
    ):
        self.served, self.listed, self.sdk_warning = served, listed, sdk_warning
        self.downloads = 0

    def list_files(self, job_id):
        return [{"filename": n, **m} for n, m in self.listed.items()]

    def download(self, job_id, output_dir, filename_to_download):
        self.downloads += 1
        path = Path(output_dir) / job_id / filename_to_download
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.served[filename_to_download])
        if self.sdk_warning:
            warnings.warn(self.sdk_warning)
        return [path]


class _FakeClient:
    def __init__(self, batch):
        self.batch = batch


def test_good_download_passes(tmp_path):
    client = _FakeClient(_FakeBatch({NAME: GOOD}, {NAME: _meta(GOOD)}))
    out = download_verified(client, "JOB", tmp_path, [NAME])
    assert out[NAME].read_bytes() == GOOD


def test_corrupted_byte_is_rejected(tmp_path):
    bad = b"dbn-bytes-for-augusT"  # same size, one byte flipped
    client = _FakeClient(_FakeBatch({NAME: bad}, {NAME: _meta(GOOD)}))
    with pytest.raises(IngestIntegrityError, match="sha256"):
        download_verified(client, "JOB", tmp_path, [NAME])


def test_truncated_file_is_rejected(tmp_path):
    client = _FakeClient(_FakeBatch({NAME: GOOD[:-3]}, {NAME: _meta(GOOD)}))
    with pytest.raises(IngestIntegrityError, match="size"):
        download_verified(client, "JOB", tmp_path, [NAME])


def test_sdk_checksum_warning_is_escalated(tmp_path):
    batch = _FakeBatch(
        {NAME: GOOD},
        {NAME: _meta(GOOD)},
        sdk_warning=f"Downloaded file failed checksum validation: {NAME}",
    )
    with pytest.raises(IngestIntegrityError, match="SDK checksum"):
        download_verified(_FakeClient(batch), "JOB", tmp_path, [NAME])


def test_verified_local_copy_is_reused_and_bad_one_replaced(tmp_path):
    batch = _FakeBatch({NAME: GOOD}, {NAME: _meta(GOOD)})
    client = _FakeClient(batch)
    download_verified(client, "JOB", tmp_path, [NAME])
    download_verified(client, "JOB", tmp_path, [NAME])
    assert batch.downloads == 1  # second call reused the verified file
    (tmp_path / "JOB" / NAME).write_bytes(b"corrupted-on-disk!!!")
    download_verified(client, "JOB", tmp_path, [NAME])
    assert batch.downloads == 2 and (tmp_path / "JOB" / NAME).read_bytes() == GOOD


def test_file_not_in_job_is_rejected(tmp_path):
    client = _FakeClient(_FakeBatch({}, {}))
    with pytest.raises(IngestIntegrityError, match="not in job"):
        download_verified(client, "JOB", tmp_path, [NAME])


class TestCoverageAndCounts:
    FILES = {
        "glbx-mdp3-20100606-20100630.statistics.dbn.zst": {},
        "glbx-mdp3-20100701-20100731.statistics.dbn.zst": {},
        "glbx-mdp3-20100701-20100731.definition.dbn.zst": {},
        "manifest.json": {},
        "condition.json": {},
    }

    def test_months_mapped_per_schema(self):
        assert data_files_by_month(self.FILES, "statistics") == {
            "2010-06": "glbx-mdp3-20100606-20100630.statistics.dbn.zst",
            "2010-07": "glbx-mdp3-20100701-20100731.statistics.dbn.zst",
        }
        assert list(data_files_by_month(self.FILES, "definition")) == ["2010-07"]

    def test_expected_months_end_exclusive(self):
        assert expected_months("2010-06-06", "2010-08-01") == ["2010-06", "2010-07"]
        assert expected_months("2026-08-01", "2026-09-26") == ["2026-08", "2026-09"]

    def test_missing_month_fails(self):
        by_month = data_files_by_month(self.FILES, "definition")
        with pytest.raises(IngestIntegrityError, match="missing"):
            check_file_coverage(by_month, "2010-06-06", "2010-08-01", "definition")

    def test_record_count_mismatch_fails(self):
        check_record_count(144, 144, "ok")
        with pytest.raises(IngestIntegrityError, match="143"):
            check_record_count(144, 143, "defs")

    def test_file_window_is_inclusive_of_last_day(self):
        s, e = file_window("glbx-mdp3-20260901-20260925.statistics.dbn.zst")
        assert str(s.date()) == "2026-09-01" and str(e.date()) == "2026-09-26"


def test_condition_summary_lists_degraded_days():
    cond = [
        {
            "date": "2026-08-28",
            "condition": "available",
            "last_modified_date": "2026-08-29",
        },
        {
            "date": "2026-08-29",
            "condition": "degraded",
            "last_modified_date": "2026-08-30",
        },
    ]
    s = summarize_condition(cond)
    assert s["counts"] == {"available": 1, "degraded": 1}
    assert s["not_available"][0]["date"] == "2026-08-29"


def test_manifest_round_trip(tmp_path):
    m = IngestManifest(dataset="GLBX.MDP3", request={"start": "2026-08-01"})
    m.add_file("JOB", NAME, _meta(GOOD), n_records=3)
    m.status = "success"
    p = m.write(tmp_path / "_ingest_manifest.json")
    text = p.read_text()
    assert '"status": "success"' in text and NAME in text and "git_sha" in text


def test_leading_gap_allowed_for_product_inception_but_not_interior_gap():
    files = {
        "glbx-mdp3-20160101-20160131.statistics.dbn.zst": {},
        "glbx-mdp3-20160201-20160229.statistics.dbn.zst": {},
        "glbx-mdp3-20160401-20160430.statistics.dbn.zst": {},
    }
    by_month = data_files_by_month(files, "statistics")
    with pytest.raises(
        IngestIntegrityError, match="2016-03"
    ):  # interior gap still fails
        check_file_coverage(
            by_month, "2015-11-01", "2016-05-01", "s", allow_leading_gap=True
        )
    by_month.pop("2016-04")
    leading = check_file_coverage(
        by_month, "2015-11-01", "2016-03-01", "s", allow_leading_gap=True
    )
    assert leading == ["2015-11", "2015-12"]
    with pytest.raises(IngestIntegrityError):  # strict mode (futures) still fails
        check_file_coverage(by_month, "2015-11-01", "2016-03-01", "s")


def test_interior_gap_passes_only_when_proven_empty():
    files = {
        "glbx-mdp3-20170501-20170531.statistics.dbn.zst": {},
        "glbx-mdp3-20170801-20170831.statistics.dbn.zst": {},
    }
    by_month = data_files_by_month(files, "statistics")
    gaps = interior_gaps(by_month, "2017-04-01", "2017-09-01")
    assert gaps == ["2017-06", "2017-07"]  # leading 2017-04 is not interior
    with pytest.raises(IngestIntegrityError, match="2017-07"):  # half proven
        check_file_coverage(
            by_month,
            "2017-04-01",
            "2017-09-01",
            "s",
            allow_leading_gap=True,
            allowed_gaps=["2017-06"],
        )
    check_file_coverage(
        by_month,
        "2017-04-01",
        "2017-09-01",
        "s",
        allow_leading_gap=True,
        allowed_gaps=gaps,
    )
