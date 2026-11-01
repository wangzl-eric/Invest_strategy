"""Macro event calendar and the GDELT news archive (WP-1.5): parsing, the headline
date rule, availability, fail-closed ingest, and the facade gate, on synthetic
pages and files, never the network."""

from __future__ import annotations

import io
import zipfile

import pandas as pd
import pytest

from alpha_research.quant_data import lake as lake_reader
from alpha_research.quant_data import research, tracker
from alpha_research.quant_data import verify_events as ve
from alpha_research.quant_data.connectors import gdelt_gkg as gkg
from alpha_research.quant_data.connectors import macro_calendar as mc
from alpha_research.quant_data.pipelines import archive_news as an
from alpha_research.quant_data.pipelines import ingest_events as ie
from alpha_research.quant_data.qconfig import QuantDataSettings

NOW = pd.Timestamp("2026-11-01 12:00", tz="UTC")


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    return QuantDataSettings(
        data_lake_root=tmp_path / "lake",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "lake" / "x.duckdb",
    )


HISTORY_PAGE = """
<h5 class="panel-heading">January 29-30 Meeting - 2019</h5>
<a href="/newsevents/pressreleases/monetary20190130a.htm">Statement</a>
<h5 class="panel-heading">March 19-20 Meeting - 2019</h5>
<a href="/monetarypolicy/files/FOMC20190320SEPcompilation.pdf">SEP</a>
<a href="/newsevents/pressreleases/monetary20190320a.htm">Statement</a>
<h5 class="panel-heading">March 2 (unscheduled) Meeting - 2020</h5>
<a href="/newsevents/pressreleases/monetary20200303a.htm">Press Release</a>
<h5 class="panel-heading">March 17-18 (cancelled) Meeting - 2020</h5>
<a href="/monetarypolicy/fomcminutes20200315.htm">Minutes</a>
<h5 class="panel-heading">September 13 Conference Call - 2001</h5>
<a href="/boarddocs/press/general/2001/20010917/">Statement</a>
<h5 class="panel-heading">August 2 Meeting - 2005</h5>
<a href="/boarddocs/press/monetary/2005/20050809/default.htm">Statement</a>
"""

CALENDAR_PAGE = """
<h4><a id="1">2026 FOMC Meetings</a></h4>
<div class="fomc-meeting__month col"><strong>October</strong></div>
<div class="fomc-meeting__date col">27-28</div>
<a href="/newsevents/pressreleases/monetary20261028a.htm">HTML</a>
<div class="fomc-meeting__month col"><strong>Oct/Nov</strong></div>
<div class="fomc-meeting__date col">31-1</div>
<div class="fomc-meeting__month col"><strong>December</strong></div>
<div class="fomc-meeting__date col">8-9*</div>
<a href="/newsevents/pressreleases/monetary20261118a.htm">HTML</a>
<h4><a id="2">2025 FOMC Meetings</a></h4>
<div class="fomc-meeting__month col"><strong>January</strong></div>
<div class="fomc-meeting__date col">28-29</div>
"""


class TestCalendarParsing:
    def test_history_statements_across_link_layouts(self):
        rows = {str(r["date"].date()): r for r in mc.parse_fomc_history(HISTORY_PAGE)}
        assert list(rows) == [
            "2019-01-30",
            "2019-03-20",
            "2020-03-03",
            "2001-09-17",
            "2005-08-09",
        ]
        assert rows["2019-03-20"]["has_sep"] and not rows["2019-01-30"]["has_sep"]

    def test_unscheduled_actions_are_flagged(self):
        rows = {str(r["date"].date()): r for r in mc.parse_fomc_history(HISTORY_PAGE)}
        assert rows["2019-01-30"]["scheduled"]
        assert not rows["2020-03-03"]["scheduled"]
        assert not rows["2001-09-17"]["scheduled"]

    def test_calendar_uses_the_last_meeting_day_and_month(self):
        rows = mc.parse_fomc_calendar(CALENDAR_PAGE, 2026)
        days = {str(r["date"].date()): r for r in rows}
        assert days["2026-10-28"]["scheduled"]
        assert days["2026-11-01"]["scheduled"]  # a meeting spanning two months
        assert days["2026-12-09"]["has_sep"]  # the asterisk

    def test_calendar_page_link_outside_a_meeting_is_unscheduled(self):
        days = {
            str(r["date"].date()): r
            for r in mc.parse_fomc_calendar(CALENDAR_PAGE, 2026)
        }
        assert not days["2026-11-18"]["scheduled"]

    def test_calendar_skips_years_before_the_cut(self):
        assert all(
            r["date"].year == 2026 for r in mc.parse_fomc_calendar(CALENDAR_PAGE, 2026)
        )


class TestHeadlineDates:
    def test_cpi_keeps_the_release_not_the_seasonal_revision(self):
        kept = mc.primary_release_dates(
            pd.to_datetime(["2024-01-11", "2024-02-09", "2024-02-13"]), "CPI"
        )
        assert list(kept.strftime("%m-%d")) == ["01-11", "02-13"]

    def test_nfp_keeps_the_release_not_the_correction(self):
        kept = mc.primary_release_dates(
            pd.to_datetime(["2024-08-02", "2024-08-21", "2024-09-06"]), "NFP"
        )
        assert list(kept.strftime("%m-%d")) == ["08-02", "09-06"]

    def test_year_2000_cpi_keeps_the_first_date(self):
        kept = mc.primary_release_dates(
            pd.to_datetime(["2000-02-18", "2000-02-29"]), "CPI"
        )
        assert list(kept.strftime("%m-%d")) == ["02-18"]

    def test_release_rows_are_0830_et_across_daylight_saving(self):
        rows = mc.release_rows(["2024-01-11", "2024-07-11"], "CPI")
        assert list(rows["event_at"].dt.hour) == [13, 12]  # UTC
        assert rows["time_exact"].all()

    def test_statement_time_is_exact_only_for_recent_scheduled_meetings(self):
        rows = mc.fomc_rows(
            [
                {
                    "date": pd.Timestamp("2010-01-27"),
                    "scheduled": True,
                    "has_sep": False,
                },
                {
                    "date": pd.Timestamp("2020-03-15"),
                    "scheduled": False,
                    "has_sep": False,
                },
                {
                    "date": pd.Timestamp("2024-01-31"),
                    "scheduled": True,
                    "has_sep": False,
                },
            ]
        )
        assert list(rows["time_exact"]) == [False, False, True]


class TestAvailability:
    @staticmethod
    def _rows(*dates):
        return mc.release_rows(list(dates), "CPI")

    def test_past_event_is_known_when_it_happened(self):
        out = mc.with_availability(self._rows("2024-01-11"), None, NOW)
        assert (out["event_at_available_at"] == out["event_at"]).all()

    def test_future_event_is_known_when_first_received(self):
        out = mc.with_availability(self._rows("2026-12-10"), None, NOW)
        assert out["event_at_available_at"].iloc[0] == NOW

    def test_first_seen_survives_a_later_ingest(self):
        first = mc.with_availability(self._rows("2026-12-10"), None, NOW)
        later = NOW + pd.Timedelta(days=20)
        out = mc.with_availability(self._rows("2026-12-10"), first, later)
        assert out["first_seen_at"].iloc[0] == NOW


def _fetch_page(url: str) -> str:
    return CALENDAR_PAGE if url == mc.FED_CALENDAR_URL else HISTORY_PAGE


def _fetch_release(release_id: int) -> list[str]:
    return ["2024-01-11", "2024-02-09", "2024-02-13", "2026-12-10"]


class TestIngestEvents:
    def test_writes_each_event_and_records_it(self, settings):
        m = ie.ingest_events(
            fetch_release=_fetch_release,
            fetch_page=_fetch_page,
            pause=0,
            settings=settings,
            today="2026-11-01",
        )
        assert m.status == "success"
        got = {f["event"]: f["rows"] for f in m.files}
        assert got["CPI"] == 3 and got["NFP"] == 3
        assert tracker.read_events()[-1]["kind"] == "ingest"

    def test_a_failed_source_leaves_clean_untouched(self, settings):
        def broken(release_id):
            raise ConnectionError("down")

        with pytest.raises(ConnectionError):
            ie.ingest_events(
                fetch_release=broken,
                fetch_page=_fetch_page,
                pause=0,
                settings=settings,
                today="2026-11-01",
            )
        assert not list(settings.data_lake_root.glob("clean/**/*.parquet"))
        assert tracker.read_events()[-1]["status"] == "failed"

    def test_read_through_the_facade(self, settings):
        ie.ingest_events(
            fetch_release=_fetch_release,
            fetch_page=_fetch_page,
            pause=0,
            settings=settings,
            today="2026-11-01",
        )
        with pytest.raises(research.UnverifiedDataError, match="official/events"):
            research.load("events", ["CPI"], "2024-01-01", settings=settings)
        tracker.record("signoff", ie.EVENTS_ID.slug(), "test", status="WARN")
        out = research.load(
            "events",
            ["CPI", "FOMC"],
            "2024-01-01",
            research_clock="2024-03-01",
            settings=settings,
        )
        cpi = out[out["id"] == "CPI"]
        assert list(cpi["reference_date"].dt.strftime("%m-%d")) == ["01-11", "02-13"]
        assert out.attrs["verification"]

    def test_clock_hides_a_future_date_until_it_was_received(self, settings):
        ie.ingest_events(
            fetch_release=_fetch_release,
            fetch_page=_fetch_page,
            pause=0,
            settings=settings,
            today="2026-11-01",
        )
        tracker.record("signoff", ie.EVENTS_ID.slug(), "test", status="WARN")
        early = research.load(
            "events",
            ["CPI"],
            "2024-01-01",
            "2026-12-31",
            research_clock="2025-01-01",
            settings=settings,
        )
        assert pd.Timestamp("2026-12-10") not in set(early["reference_date"])


class TestVerifier:
    @staticmethod
    def _clean(dates, *, event="CPI", scheduled=True):
        rows = mc.release_rows(dates, "CPI").assign(scheduled=scheduled)
        return mc.with_availability(rows, None, NOW)

    def test_clean_month_passes(self):
        months = [f"2024-{m:02d}-13" for m in range(1, 13)]
        months = [str(pd.bdate_range(d, periods=1)[0].date()) for d in months]
        out = ve.check_event(self._clean(months), "CPI", 2026)
        assert not out["fail"] and not out["warn"]

    def test_short_year_warns(self):
        out = ve.check_event(self._clean(["2024-01-11"]), "CPI", 2026)
        assert out["warn"]["per_year"] == {2024: 1}

    def test_expected_short_year_is_quiet(self):
        out = ve.check_event(self._clean(["2025-01-14"]), "CPI", 2026)
        assert "per_year" not in out["warn"]

    def test_weekend_scheduled_release_fails(self):
        out = ve.check_event(self._clean(["2024-01-13"]), "CPI", 2026)
        assert out["fail"]["weekend"] == ["2024-01-13"]

    def test_available_after_event_fails(self):
        clean = self._clean(["2024-01-11"])
        clean["event_at_available_at"] += pd.Timedelta(days=1)
        assert ve.check_event(clean, "CPI", 2026)["fail"]["available_after_event"] == 1


def _gkg_line(
    i: int, url: str, themes: str, *, title: str = "", tone: str = "-1.5,2,3"
) -> str:
    fields = [""] * 27
    fields[0] = f"20261030000000-{i}"
    fields[1] = "20261030000000"
    fields[3] = "example.com"
    fields[4] = url
    fields[7] = themes
    fields[15] = tone
    fields[26] = f"<PAGE_TITLE>{title}</PAGE_TITLE>" if title else ""
    return "\t".join(fields)


def _gkg_zip(lines: list[str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("x.gkg.csv", "\n".join(lines))
    return buffer.getvalue()


SAMPLE = [
    _gkg_line(1, "https://a.test/1", "ECON_INFLATION;TAX_FNCACT", title="Prices rise"),
    _gkg_line(2, "https://a.test/2", "SPORTS;TAX_FNCACT"),
    _gkg_line(3, "https://a.test/3", "ECON_STOCKMARKET;ECON_CENTRALBANK"),
]


class TestGkgParsing:
    def test_keeps_finance_rows_only(self):
        rows = gkg.parse_file(_gkg_zip(SAMPLE))
        assert list(rows["url"]) == ["https://a.test/1", "https://a.test/3"]

    def test_topics_title_and_tone(self):
        rows = gkg.parse_file(_gkg_zip(SAMPLE)).set_index("url")
        assert rows.loc["https://a.test/1", "topics"] == "inflation"
        assert rows.loc["https://a.test/1", "title"] == "Prices rise"
        assert rows.loc["https://a.test/1", "tone"] == -1.5
        assert rows.loc["https://a.test/3", "topics"] == "central_banks;equities"

    def test_enhanced_themes_carry_character_offsets(self):
        line = _gkg_line(1, "https://a.test/1", "").split("\t")
        line[8] = "ECON_OILPRICE,120;SPORTS,40"
        rows = gkg.parse_file(_gkg_zip(["\t".join(line)]))
        assert rows["topics"].iloc[0] == "oil"

    def test_short_lines_are_ignored(self):
        assert gkg.parse_file(_gkg_zip(["garbage", ""])).empty

    def test_finalize_keeps_the_first_batch_of_a_url(self):
        rows = pd.concat(
            [
                gkg.parse_file(_gkg_zip(SAMPLE)),
                gkg.parse_file(_gkg_zip(SAMPLE)).assign(stamp="20261030001500"),
            ]
        )
        out = gkg.finalize(rows, NOW)
        assert len(out) == 2
        assert (out["published_at"] == pd.Timestamp("2026-10-30", tz="UTC")).all()
        assert (out["published_at_available_at"] == NOW).all()

    def test_a_day_is_96_files(self):
        stamps = gkg.day_stamps("2026-10-30")
        assert len(stamps) == 96
        assert stamps[0] == "20261030000000" and stamps[-1] == "20261030234500"


class TestArchive:
    @staticmethod
    def _fetch(missing=()):
        content = _gkg_zip(SAMPLE)

        def fetch(stamp):
            if stamp in missing:
                return None
            return content

        return fetch

    def test_archives_a_day_with_a_receipt_time(self, settings):
        m = an.archive_day(
            "2026-10-30", fetch=self._fetch(), pause=0, settings=settings
        )
        assert m.status == "success" and m.outputs["rows"] == 2
        assert len(m.files) == 96 and m.files[0]["sha256"]
        assert tracker.read_events()[-1]["dataset"] == an.NEWS_ID.slug()

    def test_an_archived_day_is_not_rewritten(self, settings):
        an.archive_day("2026-10-30", fetch=self._fetch(), pause=0, settings=settings)
        again = an.archive_day(
            "2026-10-30", fetch=self._fetch(), pause=0, settings=settings
        )
        assert again.status == "skipped"

    def test_a_short_outage_is_tolerated_and_counted(self, settings):
        gaps = gkg.day_stamps("2026-10-30")[:3]
        m = an.archive_day(
            "2026-10-30", fetch=self._fetch(gaps), pause=0, settings=settings
        )
        assert m.anomalies["missing_files"] == 3

    def test_too_many_missing_files_writes_nothing(self, settings):
        gaps = gkg.day_stamps("2026-10-30")[:10]
        with pytest.raises(RuntimeError, match="missing"):
            an.archive_day(
                "2026-10-30", fetch=self._fetch(gaps), pause=0, settings=settings
            )
        assert not list(settings.data_lake_root.glob("clean/**/*.parquet"))
        assert tracker.read_events()[-1]["status"] == "failed"

    def test_catch_up_lists_only_missing_complete_days(self, settings, tmp_path):
        an.archive_day("2026-10-30", fetch=self._fetch(), pause=0, settings=settings)
        root = (
            settings.data_lake_root
            / "clean"
            / "gdelt"
            / "news"
            / "gkg_finance"
            / "native"
        )
        days = an.days_to_archive(root, pd.Timestamp("2026-11-01"), 3)
        assert [str(d.date()) for d in days] == ["2026-10-29", "2026-10-31"]

    def test_news_is_refused_until_it_is_signed_off(self, settings):
        an.archive_day("2026-10-30", fetch=self._fetch(), pause=0, settings=settings)
        with pytest.raises(research.UnverifiedDataError, match="gdelt/news"):
            research.load("news", ["inflation"], "2026-10-01", settings=settings)

    def test_exploratory_read_is_keyed_by_receipt_date(self, settings):
        an.archive_day("2026-10-30", fetch=self._fetch(), pause=0, settings=settings)
        out = research.load(
            "news",
            ["central_banks", "equities"],
            "2026-10-01",
            allow_unverified=True,
            settings=settings,
        )
        assert out["reference_date"].unique()[0] == pd.Timestamp("2026-10-30")
        assert (out["date"] > out["reference_date"]).all()
        assert sorted(out["id"]) == ["central_banks", "equities"]  # one row per topic

    def test_clock_before_receipt_sees_nothing(self, settings):
        an.archive_day("2026-10-30", fetch=self._fetch(), pause=0, settings=settings)
        out = research.load(
            "news",
            ["inflation"],
            "2026-10-01",
            "2026-11-30",
            research_clock="2026-10-31",
            allow_unverified=True,
            settings=settings,
        )
        assert out.empty


def test_lake_discovers_both_datasets(settings):
    ie.ingest_events(
        fetch_release=_fetch_release,
        fetch_page=_fetch_page,
        pause=0,
        settings=settings,
        today="2026-11-01",
    )
    an.archive_day(
        "2026-10-30", fetch=lambda s: _gkg_zip(SAMPLE), pause=0, settings=settings
    )
    slugs = {d.slug() for d in lake_reader.datasets(settings=settings)}
    assert {ie.EVENTS_ID.slug(), an.NEWS_ID.slug()} <= slugs
