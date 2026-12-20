"""Known answers for the ALFRED vintage reader (G206): withdrawn values ('.') are kept and handled.

Fixture `tests/fixtures/alfred/withdrawn_rows.csv` holds real ALFRED rows, as received on 2026-12-21:
* DGORDER 1958-02: published 1999-08-04 (12,026), withdrawn in the vintage of 2001-05-25 (empty value);
* DGORDER 1992-02: 16 vintages, the series' current first month;
* INDPRO 1919-01: 31 vintages from 1927, blank in three of them (1928-01-27, 1971-08-16, 1999-08-17) and filled again after each.
Dropping the empty rows made the first verification run FAIL (2026-12-21); these tests pin the fix.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_research.quant_data.pipelines.ingest_alfred import (
    as_of,
    first_release,
    latest,
)
from alpha_research.quant_data.verify_alfred import check_series, real_time_from

FIXTURE = (
    Path(__file__).resolve().parents[1] / "fixtures" / "alfred" / "withdrawn_rows.csv"
)


def _series(sid: str) -> pd.DataFrame:
    f = pd.read_csv(FIXTURE, parse_dates=["date", "realtime_start"])
    return f[f["series_id"] == sid][["date", "realtime_start", "value"]].reset_index(
        drop=True
    )


@pytest.mark.unit
def test_withdrawn_month_is_not_current():
    last = latest(_series("DGORDER")).set_index("date")["value"]
    assert pd.Timestamp("1958-02-01") not in last.index
    assert last.loc[pd.Timestamp("1992-02-01")] == 114535.0


@pytest.mark.unit
def test_first_release_skips_blank_vintages():
    f = first_release(_series("DGORDER")).set_index("date")
    assert f.loc[pd.Timestamp("1958-02-01"), "value"] == 12026.0
    assert f.loc[pd.Timestamp("1958-02-01"), "realtime_start"] == pd.Timestamp(
        "1999-08-04"
    )
    g = first_release(_series("INDPRO")).set_index("date")
    assert g.loc[pd.Timestamp("1919-01-01"), "value"] == 83.0
    assert g.loc[pd.Timestamp("1919-01-01"), "realtime_start"] == pd.Timestamp(
        "1927-01-26"
    )


@pytest.mark.unit
def test_month_blank_then_filled_is_current():
    last = latest(_series("INDPRO")).set_index("date")["value"]
    assert last.loc[pd.Timestamp("1919-01-01")] == pytest.approx(4.8115)


@pytest.mark.unit
def test_no_false_repeat_across_blank_vintages():
    entry = {"series_id": "INDPRO", "observation_start": "1919-01-01"}
    out = check_series(_series("INDPRO"), entry, None, "2026-12-21")
    assert "vintage_without_change" not in out["fail"]
    assert "non_finite" not in out["fail"]
    assert out["withdrawn_rows"] == 3


@pytest.mark.unit
def test_blank_after_blank_is_a_repeat():
    # made-up rows, a code check with a known answer (DX156): two blank vintages in a row repeat nothing new
    obs = pd.DataFrame(
        {
            "date": pd.to_datetime(["2000-01-01"] * 3 + ["2000-02-01"]),
            "realtime_start": pd.to_datetime(
                ["2000-02-01", "2001-02-01", "2002-02-01", "2000-03-01"]
            ),
            "value": [1.0, np.nan, np.nan, 2.0],
        }
    )
    entry = {"series_id": "INDPRO", "observation_start": "2000-01-01"}
    out = check_series(obs, entry, None, "2026-12-21")
    assert out["fail"]["vintage_without_change"] == 1


@pytest.mark.unit
def test_real_time_from_first_vintage_rule():
    # every month in the fixture first appears in the series' first vintage or later ones: DGORDER 1992-02 in 1999
    assert real_time_from(_series("DGORDER")) is None


@pytest.mark.unit
def test_as_of_leaves_out_a_withdrawn_month():
    # G207: DGORDER 1958-02 was published 1999-08-04 and withdrawn in the vintage of 2001-05-25
    obs = _series("DGORDER")
    feb58 = pd.Timestamp("1958-02-01")
    assert as_of(obs, "2000-01-01").loc[feb58] == 12026.0
    assert feb58 not in as_of(obs, "2002-01-01").index
    assert (
        as_of(obs, "2002-01-01").loc[pd.Timestamp("1992-02-01")] == 119188.0
    )  # vintage of 2001-05-25


@pytest.mark.unit
def test_as_of_blank_then_filled():
    obs = _series("INDPRO")
    jan19 = pd.Timestamp("1919-01-01")
    assert as_of(obs, "1927-06-01").loc[jan19] == 83.0
    assert (
        jan19 not in as_of(obs, "1929-01-01").index
    )  # blank in the vintage of 1928-01-27
    assert as_of(obs, "1932-01-01").loc[jan19] == 82.0
