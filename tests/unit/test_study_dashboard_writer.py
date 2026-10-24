"""Tests for the study-dashboard report writer (knowledge/shared/study_dashboard/writer.py)."""

import json

import numpy as np
import pandas as pd
import pytest

from knowledge.shared.study_dashboard.writer import (
    EmbargoError,
    ReportWriter,
    clip_period_labels,
    flatten_facts,
)

pytestmark = pytest.mark.unit


def test_flatten_facts_long_shape():
    frame = flatten_facts(
        {
            "headline": {"vix_median": {"value": 17.6}},
            "corr_era": {"2003–2020": {"SPY_TLT": -0.42}},
        }
    )
    assert list(frame.columns) == ["table", "key", "field", "value"]
    assert frame.values.tolist() == [
        ["headline", "vix_median", "value", 17.6],
        ["corr_era", "2003–2020", "SPY_TLT", -0.42],
    ]


def test_facts_round_nan_and_manifest(tmp_path):
    rw = ReportWriter(tmp_path, digits=2)
    rw.facts(
        "facts",
        {"t": {"a": {"x": 1.23456, "y": np.nan, "d": "2020-03-16"}}},
        title="T",
        description="D",
    )
    manifest = json.loads(rw.close().read_text())
    out = pd.read_csv(tmp_path / "facts.csv")
    assert out["value"].tolist()[0] == "1.23" and pd.isna(out["value"].tolist()[1])
    assert (
        manifest["facts"]["rows"] == 3
        and manifest["facts"]["title"] == "T"
        and len(manifest["facts"]["sha256"]) == 64
    )


def test_facts_reject_duplicates(tmp_path):
    with pytest.raises(ValueError, match="duplicate"):
        ReportWriter(tmp_path).facts(
            "f", [("t", "k", "v", 1), ("t", "k", "v", 2)], title="T", description="D"
        )


def test_series_after_cutoff_raises(tmp_path):
    idx = pd.date_range("2025-03-07", "2025-03-28", freq="W-FRI")
    with pytest.raises(EmbargoError, match="2025-03-28"):
        ReportWriter(tmp_path).series(
            "weekly",
            pd.DataFrame({"vix": range(len(idx))}, index=idx),
            date_col="week",
            title="T",
            description="D",
        )
    assert not (tmp_path / "weekly.csv").exists()


def test_clip_period_labels_keeps_series_inside_cutoff(tmp_path):
    idx = clip_period_labels(
        pd.date_range("2025-03-07", "2025-03-28", freq="W-FRI"),
        pd.Timestamp("2025-03-25"),
    )
    assert idx.max() == pd.Timestamp("2025-03-25")
    ReportWriter(tmp_path).series(
        "weekly",
        pd.DataFrame({"vix": [1.0, 2, 3, 4]}, index=idx),
        date_col="week",
        title="T",
        description="D",
    )
    assert pd.read_csv(tmp_path / "weekly.csv")["week"].iloc[-1] == "2025-03-25"


def test_fact_date_after_cutoff_raises(tmp_path):
    with pytest.raises(EmbargoError):
        ReportWriter(tmp_path).facts(
            "f",
            {"episodes": {"2025-04-08": {"peak": 52.3}}},
            title="T",
            description="D",
        )


def test_table_date_column_checked_and_cutoff_can_be_disabled(tmp_path):
    late = pd.DataFrame({"peak_date": ["2025-04-08"], "peak": [52.3]})
    with pytest.raises(EmbargoError):
        ReportWriter(tmp_path).table("t", late, title="T", description="D")
    ReportWriter(tmp_path, cutoff=None).table("t", late, title="T", description="D")
    assert (tmp_path / "t.csv").exists()
