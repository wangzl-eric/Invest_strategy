"""Tests for the lake read path (``quant_data.lake``).

Every test builds its own synthetic lake under ``tmp_path``, so the suite is
independent of whatever the real lake holds (and safe to run while a backfill is
mid-flight).
"""
from pathlib import Path

import pandas as pd
import pytest

from alpha_research.quant_data import lake
from alpha_research.quant_data.qconfig import QuantDataSettings


def _settings(root: Path) -> QuantDataSettings:
    return QuantDataSettings(
        data_lake_root=root,
        meta_db_url="sqlite:///:memory:",
        duckdb_path=root / "research.duckdb",
    )


def _write(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)


def _utc(stamp: str) -> pd.Timestamp:
    return pd.Timestamp(stamp, tz="UTC")


def _option_rows(session: str, *, asset: str, strikes=(4000.0, 4100.0)):
    """One session of a parent, settle known T+1 07:00 UTC, OI a day later."""
    day = pd.Timestamp(session)
    return pd.DataFrame(
        {
            "session_date": [day] * len(strikes),
            "asset": asset,
            "raw_symbol": [f"{asset} C{int(k)}" for k in strikes],
            "option_type": "C",
            "strike": list(strikes),
            "expiration": [_utc(f"{day.date()} 20:00")] * len(strikes),
            "settle": [10.0 + i for i in range(len(strikes))],
            "settle_available_at": [
                _utc(f"{(day + pd.Timedelta(days=1)).date()} 07:00")
            ]
            * len(strikes),
            "open_interest": [100 + i for i in range(len(strikes))],
            "open_interest_available_at": [
                _utc(f"{(day + pd.Timedelta(days=2)).date()} 14:00")
            ]
            * len(strikes),
        }
    )


@pytest.fixture()
def option_lake(tmp_path: Path) -> QuantDataSettings:
    """Two option parents, hive-partitioned by year/month, plus decoy files."""
    base = tmp_path / "clean" / "databento" / "options_chain"
    for asset, universe in (("EW1", "cme_ew1"), ("EW2", "cme_ew2")):
        for session in ("2024-01-15", "2024-02-15", "2024-03-15"):
            day = pd.Timestamp(session)
            _write(
                base
                / universe
                / "1d"
                / f"year={day.year}"
                / f"month={day.month:02d}"
                / "part-000.parquet",
                _option_rows(session, asset=asset),
            )
        # Bookkeeping siblings the globs must never pick up.
        _write(
            base
            / universe
            / "1d"
            / "_anomalies"
            / "year=2024"
            / "month=01"
            / "part-000.parquet",
            pd.DataFrame({"kind": ["prior_settle_carry"], "detail": ["excluded"]}),
        )
        (base / universe / "1d" / "_ingest_manifest.json").write_text("{}")
    return _settings(tmp_path)


@pytest.fixture()
def futures_lake(tmp_path: Path) -> QuantDataSettings:
    """One futures dataset partitioned by ``root=`` only."""
    base = tmp_path / "clean" / "databento" / "futures_chain" / "cme" / "1d"
    for root_code, settle in (("ZQ", 94.5), ("CL", 71.2)):
        days = pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04"])
        _write(
            base / f"root={root_code}" / "part-000.parquet",
            pd.DataFrame(
                {
                    "session_date": days,
                    "rank": [0, 0, 1],
                    "raw_symbol": f"{root_code}F4",
                    "settle": [settle, settle + 0.01, settle + 0.02],
                    "settle_available_at": [_utc(f"{d.date()} 23:30") for d in days],
                    "open_interest": [1000, 1100, 1200],
                    "open_interest_available_at": [
                        _utc(f"{(d + pd.Timedelta(days=1)).date()} 14:00") for d in days
                    ],
                }
            ),
        )
    return _settings(tmp_path)


@pytest.mark.unit
class TestDiscovery:
    def test_finds_datasets_without_a_hardcoded_list(self, option_lake):
        found = lake.datasets(settings=option_lake)
        assert {d.universe for d in found} == {"cme_ew1", "cme_ew2"}
        assert all(d.partition_keys == ("year", "month") for d in found)

    def test_partition_keys_inferred_per_dataset(self, futures_lake):
        (ds,) = lake.datasets(settings=futures_lake)
        assert ds.partition_keys == ("root",)
        assert ds.slug() == "databento/futures_chain/cme/1d"

    def test_glob_excludes_bookkeeping_siblings(self, option_lake):
        for ds in lake.datasets(settings=option_lake):
            names = [p.name for p in ds.files()]
            assert names, "dataset should expose its partitions"
            assert not any("_anomalies" in str(p) for p in ds.files())

    def test_filters_narrow_the_result(self, option_lake):
        assert len(lake.datasets(universe="cme_ew1", settings=option_lake)) == 1
        assert lake.datasets(kind="futures_chain", settings=option_lake) == []

    def test_empty_lake_is_not_an_error(self, tmp_path):
        assert lake.datasets(settings=_settings(tmp_path)) == []
        assert lake.coverage(settings=_settings(tmp_path)).empty


@pytest.mark.unit
class TestCoverage:
    def test_reports_rows_and_span_from_footers(self, option_lake):
        cov = lake.coverage(settings=option_lake)
        assert list(cov["slug"]) == [
            "databento/options_chain/cme_ew1/1d",
            "databento/options_chain/cme_ew2/1d",
        ]
        row = cov.iloc[0]
        assert row["files"] == 3
        assert row["rows"] == 6  # 3 sessions x 2 strikes
        assert row["start"] == pd.Timestamp("2024-01-15").date()
        assert row["end"] == pd.Timestamp("2024-03-15").date()
        assert row["partitions"] == "year/month"

    def test_does_not_count_anomaly_rows(self, option_lake):
        cov = lake.coverage(settings=option_lake)
        assert cov["rows"].sum() == 12


@pytest.mark.unit
class TestPartitionPruning:
    def test_date_range_selects_only_requested_months(self, option_lake):
        got = lake.get_option_chain(
            ["EW1"], "2024-02-01", "2024-02-29", settings=option_lake
        )
        assert set(got["reference_date"]) == {pd.Timestamp("2024-02-15")}

    def test_numeric_hive_keys_compare_numerically(self, option_lake):
        """year/month must be INTEGER — as VARCHAR this range would mis-sort."""
        got = lake.get_option_chain(
            ["EW1"], "2024-01-01", "2024-03-31", settings=option_lake
        )
        assert len(got) == 6

    def test_parents_default_to_every_option_universe(self, option_lake):
        got = lake.get_option_chain(
            None, "2024-01-01", "2024-03-31", settings=option_lake
        )
        assert set(got["asset"]) == {"EW1", "EW2"}


@pytest.mark.unit
class TestPredicatePushdown:
    def test_strike_and_type_filters(self, option_lake):
        got = lake.get_option_chain(
            ["EW1"],
            "2024-01-01",
            "2024-03-31",
            option_type="C",
            strikes=(4050, 4200),
            settings=option_lake,
        )
        assert set(got["strike"]) == {4100.0}

    def test_rank_filter_on_futures(self, futures_lake):
        got = lake.get_futures_chain(
            ["ZQ"], "2024-01-01", "2024-01-31", rank=1, settings=futures_lake
        )
        assert list(got["rank"]) == [1]

    def test_root_filter_on_futures(self, futures_lake):
        got = lake.get_futures_chain(
            ["CL"], "2024-01-01", "2024-01-31", settings=futures_lake
        )
        assert set(got["root"]) == {"CL"}

    def test_unknown_column_is_rejected_not_ignored(self, futures_lake):
        with pytest.raises(ValueError, match="unknown column"):
            lake.get_futures_chain(
                ["ZQ"],
                "2024-01-01",
                "2024-01-31",
                columns=["settle", "nope"],
                settings=futures_lake,
            )


@pytest.mark.unit
class TestPointInTime:
    def test_date_is_availability_and_session_is_preserved(self, option_lake):
        got = lake.get_option_chain(
            ["EW1"], "2024-01-01", "2024-01-31", settings=option_lake
        )
        # settle published 2024-01-16 07:00 UTC == 02:00 ET on 2024-01-16
        assert set(got["date"]) == {pd.Timestamp("2024-01-16")}
        assert set(got["reference_date"]) == {pd.Timestamp("2024-01-15")}

    def test_date_is_never_before_the_session(self, option_lake):
        got = lake.get_option_chain(
            ["EW1"], "2024-01-01", "2024-03-31", settings=option_lake
        )
        assert (got["date"] >= got["reference_date"]).all()

    def test_later_arriving_values_are_masked(self, option_lake):
        got = lake.get_option_chain(
            ["EW1"], "2024-01-01", "2024-01-31", settings=option_lake
        )
        assert got["settle"].notna().all()
        assert got["open_interest"].isna().all()

    def test_anchoring_on_open_interest_unmasks_it(self, option_lake):
        got = lake.get_option_chain(
            ["EW1"],
            "2024-01-01",
            "2024-01-31",
            pit_anchor="open_interest",
            settings=option_lake,
        )
        assert got["open_interest"].notna().all()
        assert got["settle"].notna().all()
        assert set(got["date"]) == {pd.Timestamp("2024-01-17")}

    def test_masking_keeps_columns_numeric(self, option_lake):
        got = lake.get_option_chain(
            ["EW1"], "2024-01-01", "2024-01-31", settings=option_lake
        )
        assert got["open_interest"].dtype != object

    def test_pit_false_returns_session_dates_and_warns(self, option_lake, caplog):
        with caplog.at_level("WARNING"):
            got = lake.get_option_chain(
                ["EW1"], "2024-01-01", "2024-01-31", pit=False, settings=option_lake
            )
        assert "session_date" in got.columns
        assert "date" not in got.columns
        assert got["open_interest"].notna().all()
        assert any("pit=False" in r.message for r in caplog.records)

    def test_requested_columns_are_widened_to_keep_pit_correct(self, futures_lake):
        got = lake.get_futures_chain(
            ["ZQ"],
            "2024-01-01",
            "2024-01-31",
            columns=["settle"],
            settings=futures_lake,
        )
        assert {"date", "reference_date", "settle"} <= set(got.columns)

    def test_rows_with_no_availability_at_all_are_dropped(self):
        frame = pd.DataFrame(
            {
                "session_date": pd.to_datetime(["2024-01-02", "2024-01-03"]),
                "settle": [1.0, 2.0],
                "settle_available_at": [pd.NaT, _utc("2024-01-04 07:00")],
                "open_interest": [10, 20],
                "open_interest_available_at": [pd.NaT, _utc("2024-01-05 14:00")],
            }
        )
        out = lake.apply_availability(frame)
        assert len(out) == 1
        assert out.loc[0, "reference_date"] == pd.Timestamp("2024-01-03")

    def test_anchor_falls_back_when_primary_never_arrived(self):
        """A theoretical-only settle still has an OI availability to key on."""
        frame = pd.DataFrame(
            {
                "session_date": pd.to_datetime(["2024-01-02"]),
                "settle": [float("nan")],
                "settle_available_at": [pd.NaT],
                "open_interest": [10],
                "open_interest_available_at": [_utc("2024-01-03 14:00")],
            }
        )
        out = lake.apply_availability(frame)
        assert out.loc[0, "date"] == pd.Timestamp("2024-01-03")


@pytest.mark.unit
class TestSurfaceAndScan:
    def test_surface_is_one_session_across_parents(self, option_lake):
        surface = lake.get_option_surface("2024-02-15", settings=option_lake)
        assert set(surface["asset"]) == {"EW1", "EW2"}
        assert set(surface["reference_date"]) == {pd.Timestamp("2024-02-15")}

    def test_generic_scan_applies_filters(self, option_lake):
        got = lake.scan(
            kind="options_chain",
            start="2024-01-01",
            end="2024-03-31",
            filters={"asset": "EW2"},
            settings=option_lake,
        )
        assert set(got["asset"]) == {"EW2"}

    def test_scan_of_absent_kind_returns_empty(self, option_lake):
        assert lake.scan(
            kind="bars", start="2024-01-01", end="2024-03-31", settings=option_lake
        ).empty
