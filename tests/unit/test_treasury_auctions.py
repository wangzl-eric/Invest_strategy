"""US Treasury auction results: connector, ingest, facade kind, verifier (IDEA-005)."""

from __future__ import annotations

import pandas as pd
import pytest

from alpha_research.quant_data import research, tracker
from alpha_research.quant_data import verify_fred as vf
from alpha_research.quant_data import verify_treasury_auctions as vt
from alpha_research.quant_data.connectors import treasury_auctions as ta
from alpha_research.quant_data.pipelines import ingest_treasury_auctions as it
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.signals.spec import SignalInput


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_TRACKER_DIR", str(tmp_path / "tracker"))
    return QuantDataSettings(
        data_lake_root=tmp_path / "lake",
        meta_db_url=f"sqlite:///{tmp_path / 'meta.db'}",
        duckdb_path=tmp_path / "lake" / "x.duckdb",
    )


def record(**kw) -> dict:
    """One auctions_query record as received (strings, "null" for missing)."""
    base = {k: "null" for k in ta.VALUES}
    base.update(
        cusip="91282CLW9",
        security_type="Note",
        security_term="10-Year",
        original_security_term="10-Year",
        reopening="No",
        inflation_index_security="No",
        floating_rate="No",
        cash_management_bill_cmb="No",
        announcemt_date="2024-10-30",
        auction_date="2024-11-05",
        issue_date="2024-11-15",
        maturity_date="2034-11-15",
        offering_amt="42000000000",
        total_tendered="118607775700",
        total_accepted="52207159000",
        comp_accepted="41821963300",
        noncomp_accepted="178052500",
        fima_noncomp_accepted="0",
        soma_accepted="10207143200",
        primary_dealer_accepted="6157382000",
        direct_bidder_accepted="9879001300",
        indirect_bidder_accepted="25785580000",
        bid_to_cover_ratio="2.580000",
        high_yield="4.3470",
    )
    base.update({k: str(v) for k, v in kw.items()})
    return base


def cmb(day: str, cusip: str, amount: float) -> dict:
    return record(
        cusip=cusip,
        security_type="Bill",
        security_term="42-Day",
        original_security_term="42-Day",
        cash_management_bill_cmb="Yes",
        announcemt_date=day,
        auction_date=day,
        issue_date=day,
        maturity_date="2025-12-31",
        offering_amt=amount,
        total_accepted=amount,
        comp_accepted=amount,
        noncomp_accepted=0,
        soma_accepted=0,
        primary_dealer_accepted=amount,
        direct_bidder_accepted=0,
        indirect_bidder_accepted=0,
        high_yield="null",
        high_discnt_rate="4.2",
    )


RECORDS = [
    record(),
    record(  # pre-2008: no bidder breakdown, no SOMA
        cusip="912810FT0",
        security_type="Bond",
        security_term="30-Year",
        original_security_term="30-Year",
        announcemt_date="2006-02-01",
        auction_date="2006-02-09",
        issue_date="2006-02-15",
        maturity_date="2036-02-15",
        offering_amt="14000000000",
        total_accepted="14841330000",
        comp_accepted="null",
        noncomp_accepted="null",
        fima_noncomp_accepted="null",
        soma_accepted="null",
        primary_dealer_accepted="null",
        direct_bidder_accepted="null",
        indirect_bidder_accepted="null",
        high_yield="4.5300",
    ),
    cmb("2024-11-07", "912797AA1", 10e9),
    cmb("2024-11-07", "912797AA2", 5e9),
]


class TestTenor:
    @pytest.mark.parametrize(
        "kw, want",
        [
            ({"security_term": "9-Year 10-Month"}, "10Y"),
            ({"security_term": "2-Year", "original_security_term": "5-Year"}, "2Y"),
            ({"security_term": "29-Year 9-Month"}, "30Y"),
            ({"security_term": "3-Year 6-Month"}, "4Y"),  # a tie rounds up
            (
                {"security_term": "4-Year 4-Month", "inflation_index_security": "Yes"},
                "TIPS5Y",
            ),
            ({"security_term": "1-Year 10-Month", "floating_rate": "Yes"}, "FRN2Y"),
            ({"security_type": "Bill", "security_term": "13-Week"}, "BILL13W"),
            (
                {
                    "security_type": "Bill",
                    "security_term": "42-Day",
                    "cash_management_bill_cmb": "Yes",
                },
                "CMB",
            ),
        ],
    )
    def test_sector_is_the_remaining_term(self, kw, want):
        assert ta.tenor_of(record(**kw))[0] == want

    def test_remaining_term_in_years(self):
        assert ta.tenor_of(record(security_term="9-Year 10-Month"))[1] == pytest.approx(
            9 + 10 / 12
        )

    def test_unknown_bill_term_raises(self):
        with pytest.raises(ValueError):
            ta.tenor_of(record(security_type="Bill", security_term="42-Day"))


class TestCleanRows:
    def test_types_and_schema(self):
        out = ta.clean_rows(RECORDS)
        assert list(out.columns) == list(ta.COLUMNS)
        assert out["offering_amt"].dtype == float
        assert out.loc[out["cusip"] == "912810FT0", "soma_accepted"].isna().all()

    def test_announced_values_known_at_the_announcement(self):
        row = ta.clean_rows(RECORDS[:1]).iloc[0]
        assert row["offering_amt_available_at"] == pd.Timestamp(
            "2024-10-30 20:00", tz="UTC"
        )
        assert row["total_accepted_available_at"] == pd.Timestamp(
            "2024-11-05 21:00", tz="UTC"  # 16:00 EST after the DST change
        )

    def test_revisions_count_changed_and_deleted(self):
        old = ta.clean_rows(RECORDS)
        new = ta.clean_rows([record(high_yield="4.4"), *RECORDS[1:3]])
        rev = ta.revisions(old, new)
        assert rev["revised"] == 1 and rev["deleted"] == 1


class TestIngest:
    def test_writes_partitions_and_records_it(self, settings):
        m = it.ingest_treasury_auctions(
            fetch=lambda: RECORDS, settings=settings, today="2026-11-04"
        )
        assert m.status == "success"
        assert {f["security_type"]: f["rows"] for f in m.files} == {
            "Bill": 2,
            "Bond": 1,
            "Note": 1,
        }
        assert tracker.read_events()[-1]["kind"] == "ingest"

    def test_a_failed_fetch_leaves_clean_untouched(self, settings):
        def broken():
            raise ConnectionError("down")

        with pytest.raises(ConnectionError):
            it.ingest_treasury_auctions(
                fetch=broken, settings=settings, today="2026-11-04"
            )
        assert not list(settings.data_lake_root.glob("clean/**/*.parquet"))
        assert tracker.read_events()[-1]["status"] == "failed"

    def test_second_ingest_diffs_the_previous_snapshot(self, settings):
        it.ingest_treasury_auctions(
            fetch=lambda: RECORDS, settings=settings, today="2026-11-04"
        )
        m = it.ingest_treasury_auctions(
            fetch=lambda: [record(high_yield="4.4"), *RECORDS[1:]],
            settings=settings,
            today="2026-11-05",
        )
        assert m.anomalies == {"revised_auctions": 1, "deleted_auctions": 0}
        assert m.request["previous_snapshot"] == "ingest=2026-11-04"


class TestFacade:
    @pytest.fixture
    def lake(self, settings):
        it.ingest_treasury_auctions(
            fetch=lambda: RECORDS, settings=settings, today="2026-11-04"
        )
        return settings

    def test_refused_until_signed_off(self, lake):
        with pytest.raises(research.UnverifiedDataError, match="official/auctions"):
            research.load("treasury_auctions", ["10Y"], "2000-01-01", settings=lake)

    def test_amounts_per_tenor_and_day(self, lake):
        tracker.record("signoff", it.AUCTIONS_ID.slug(), "test", status="WARN")
        out = research.load(
            "treasury_auctions",
            ["10Y", "30Y", "CMB"],
            "2000-01-01",
            research_clock="2025-01-01",
            settings=lake,
        )
        by = out.set_index("id")
        assert by.loc["CMB", "offering_amt"] == 15e9  # two CMBs on one day sum
        assert by.loc["CMB", "n_auctions"] == 2
        assert by.loc["10Y", "public_accepted"] == pytest.approx(42_000_015_800)
        assert pd.isna(by.loc["30Y", "public_accepted"])  # no SOMA before 2008
        assert by.loc["10Y", "date"] == pd.Timestamp("2024-11-05")

    def test_clock_hides_results_not_yet_released(self, lake):
        tracker.record("signoff", it.AUCTIONS_ID.slug(), "test", status="WARN")
        out = research.load(
            "treasury_auctions",
            ["10Y"],
            "2000-01-01",
            "2025-01-01",
            research_clock="2024-11-04",
            settings=lake,
        )
        assert out.empty

    def test_signal_input_kind(self):
        assert SignalInput(kind="treasury_auctions", ids=["10y"]).ids == ["10Y"]

    def test_calendar_known_at_the_announcement(self, lake):
        # G65: an auction is in the calendar from its announcement day, before it is held
        tracker.record("signoff", it.AUCTIONS_ID.slug(), "test", status="WARN")
        out = research.load(
            "treasury_auction_calendar",
            ["10Y", "30Y"],
            "2000-01-01",
            research_clock="2024-11-01",
            settings=lake,
        )
        by = out.set_index("id")
        assert by.loc["10Y", "date"] == pd.Timestamp("2024-10-30")
        assert by.loc["10Y", "reference_date"] == pd.Timestamp("2024-11-05")
        held = pd.Timestamp("1970-01-01") + pd.Timedelta(
            days=by.loc["10Y", "auction_day"]
        )
        assert held == pd.Timestamp("2024-11-05")
        assert by.loc["10Y", "offering_amt"] == 42e9
        assert by.loc["30Y", "date"] == pd.Timestamp("2006-02-01")

    def test_calendar_hides_unannounced_and_cash_bills(self, lake):
        tracker.record("signoff", it.AUCTIONS_ID.slug(), "test", status="WARN")
        before = research.load(
            "treasury_auction_calendar",
            ["10Y"],
            "2024-01-01",
            research_clock="2024-10-29",
            settings=lake,
        )
        assert before.empty  # announced 2024-10-30
        cmbs = research.load(
            "treasury_auction_calendar",
            ["CMB"],
            "2024-01-01",
            research_clock="2024-12-31",
            settings=lake,
        )
        assert cmbs.empty  # cash-management bills are not coupon auctions
        assert SignalInput(kind="treasury_auction_calendar", ids=["5y"]).ids == ["5Y"]


class TestVerifier:
    def test_clean_rows_pass(self):
        fail, stats = vt.check_rows(ta.clean_rows(RECORDS))
        assert fail == {} and stats["breakdown_from"] == "2024-11-05"

    def test_broken_total_identity_fails(self):
        fail, _ = vt.check_rows(ta.clean_rows([record(soma_accepted="10207000000")]))
        assert "L1_total_identity" in fail

    def test_known_source_error_is_reported_not_failed(self):
        bad = record(
            cusip="912795L66",
            auction_date="2009-01-26",
            announcemt_date="2009-01-22",
            issue_date="2009-01-29",
            maturity_date="2009-04-30",
            primary_dealer_accepted="6147382000",
        )
        fail, stats = vt.check_rows(ta.clean_rows([bad]))
        assert "L1_bidder_identity" not in fail
        assert stats["known_source_errors"]

    def test_schedule_ignores_small_value_tests(self):
        months = [
            record(cusip=f"C{m:02d}", auction_date=f"2015-{m:02d}-10")
            for m in range(1, 13)
        ]
        test = record(cusip="T", auction_date="2015-06-21", offering_amt="25000000")
        clean = ta.clean_rows([*months, test])
        clean = clean[clean["tenor"] == "10Y"]
        warn = vt.check_schedule(clean, 2016)
        assert "10Y 2015" not in warn and "2Y 2015" in warn

    def test_second_source_mismatch_is_listed(self):
        clean = ta.clean_rows(RECORDS[:1])

        def td(cusip):
            return [
                {
                    "competitiveAuctionCloseDate": "2024-11-05T00:00:00",
                    "offeringAmount": "42000000000",
                    "grandTotalParAwarded": "52207159000",
                    "somaNoncompetitiveParAwarded": "10207143200",
                    "highYield": "4.350",
                }
            ]

        out = vt.second_source(clean, fetch=td, pause=0)
        assert [m["field"] for m in out["mismatches"]] == ["high_yield"]
        assert out["values_compared"] == 4

    def test_golden_reads_the_press_release_values(self):
        g = {x["cusip"]: x["pass"] for x in vt.golden(ta.clean_rows(RECORDS))}
        assert g["91282CLW9"] and g["912810FT0"]
        assert not g["91282CBP5"]  # not in this fixture


class TestH41Identity:
    def test_buckets_sum_to_the_total(self):
        days = pd.to_datetime(["2024-01-03", "2024-01-10"])

        def s(v):
            return pd.DataFrame({"date": days, "value": v})

        frames = {b: s([1.0, 2.0]) for b in vf.H41_BUCKETS}
        frames["TREAST"] = s([6.0, 12.0 + 7.0])
        out = vf.h41_identity(frames)
        assert out["weeks"] == 2 and out["within_tolerance"] == 0.5
