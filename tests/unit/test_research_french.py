"""The Ken French entries of the research facade (G130): which file a series comes from, and when it counts as known."""

from __future__ import annotations

import pandas as pd
import pytest

from alpha_research.quant_data import research, tracker
from alpha_research.quant_data.qconfig import QuantDataSettings

FRENCH = "ken_french/factors/us/native"


@pytest.fixture
def lake(tmp_path, monkeypatch) -> QuantDataSettings:
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    days = pd.bdate_range("2024-01-01", "2024-02-29")
    months = pd.to_datetime(["2024-01-31", "2024-02-29"])
    tables = {
        "ff3_daily": (days, {"Mkt-RF": 0.001, "SMB": 0.002, "HML": 0.003, "RF": 0.0}),
        "ff3_monthly": (
            months,
            {"Mkt-RF": 0.01, "SMB": 0.02, "HML": 0.03, "RF": 0.004},
        ),
        "ff5_daily": (
            days,
            {
                "Mkt-RF": 0.9,
                "SMB": 0.9,
                "HML": 0.9,
                "RMW": 0.005,
                "CMA": 0.006,
                "RF": 0.9,
            },
        ),
        "ff5_monthly": (
            months,
            {
                "Mkt-RF": 0.9,
                "SMB": 0.9,
                "HML": 0.9,
                "RMW": 0.05,
                "CMA": 0.06,
                "RF": 0.9,
            },
        ),
        "mom_daily": (days, {"Mom": 0.007}),
        "mom_monthly": (months, {"Mom": 0.07}),
    }
    for name, (dates, series) in tables.items():
        rows = [
            pd.DataFrame({"date": dates, "series": s, "value": v})
            for s, v in series.items()
        ]
        path = (
            tmp_path / "lake" / "clean" / FRENCH / f"table={name}" / "part-000.parquet"
        )
        path.parent.mkdir(parents=True)
        pd.concat(rows).to_parquet(path, index=False)
    return QuantDataSettings(
        data_lake_root=tmp_path / "lake",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "lake" / "x.duckdb",
    )


@pytest.fixture
def signed(lake) -> QuantDataSettings:
    tracker.record("signoff", FRENCH, "test sign-off", status="WARN")
    return lake


@pytest.mark.parametrize("kind", ["french_daily", "french_monthly"])
def test_refused_without_a_signoff(lake, kind):
    with pytest.raises(research.UnverifiedDataError, match="no sign-off"):
        research.load(kind, ["Mkt-RF"], "2024-01-01", settings=lake)


@pytest.mark.parametrize("kind", ["french_daily", "french_monthly"])
def test_market_size_and_value_never_come_from_the_five_factor_file(signed, kind):
    out = research.load(
        kind, list(research.FRENCH_SOURCE), "2024-01-01", settings=signed
    )
    assert set(out["id"]) == set(research.FRENCH_SOURCE)
    assert out["value"].max() < 0.9
    assert not out.duplicated(["reference_date", "id"]).any()


def test_daily_bill_rate_is_rebuilt_from_the_monthly_file(signed):
    out = research.load("french_daily", ["RF"], "2024-01-01", settings=signed)
    by_month = (1 + out.set_index("reference_date")["value"]).groupby(
        lambda d: d.month
    ).prod() - 1
    assert by_month.tolist() == pytest.approx([0.004, 0.004])


def test_a_month_counts_as_known_at_the_end_of_the_second_month_after(signed):
    daily = research.load("french_daily", ["Mkt-RF"], "2024-01-01", settings=signed)
    known = daily.set_index("reference_date")["date"]
    assert known["2024-01-02"] == known["2024-01-31"] == pd.Timestamp("2024-03-31")
    assert known["2024-02-29"] == pd.Timestamp("2024-04-30")
    monthly = research.load("french_monthly", ["Mkt-RF"], "2024-01-01", settings=signed)
    assert list(monthly["date"]) == list(pd.to_datetime(["2024-03-31", "2024-04-30"]))


def test_the_clock_cuts_by_the_day_it_was_known(signed):
    out = research.load(
        "french_monthly",
        ["Mkt-RF"],
        "2024-01-01",
        research_clock="2024-03-31",
        settings=signed,
    )
    assert list(out["reference_date"]) == [pd.Timestamp("2024-01-31")]


def test_daily_returns_are_not_pivoted_on_the_day_they_were_known(signed):
    with pytest.raises(ValueError, match="reference_date"):
        research.load_wide("french_daily", ["Mkt-RF"], "2024-01-01", settings=signed)
    wide = research.load_wide(
        "french_monthly", ["Mkt-RF"], "2024-01-01", settings=signed
    )
    assert len(wide["value"]) == 2


def test_unknown_series(signed):
    with pytest.raises(KeyError, match="Mkt"):
        research.load("french_monthly", ["Mkt"], settings=signed)
