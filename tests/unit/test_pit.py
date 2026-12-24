"""Tests for the point-in-time FRED layer (WP-1.2)."""
import pandas as pd
import pytest

from alpha_research.quant_data.pit import (
    H10,
    H41,
    PUBLICATION_LAG_DAYS,
    WeeklyRelease,
    apply_publication_lag,
    as_of_series,
    available_dates,
    get_publication_lag,
    hold_until_release,
)


def _macro_frame(series_id: str, dates, values=None):
    dates = pd.to_datetime(dates)
    values = values if values is not None else range(1, len(dates) + 1)
    return pd.DataFrame(
        {"date": dates, "series_id": series_id, "value": [float(v) for v in values]}
    )


@pytest.mark.unit
class TestPublicationLag:
    def test_cpi_shifted_56_days(self):
        """January CPI (reference 01-01) must be unavailable until the end of Feb (G209: 56 days)."""
        raw = _macro_frame("CPIAUCSL", ["2024-01-01"])
        shifted = apply_publication_lag(raw)
        assert shifted.loc[0, "date"] == pd.Timestamp("2024-01-01") + pd.Timedelta(
            days=56
        )
        assert shifted.loc[0, "reference_date"] == pd.Timestamp("2024-01-01")

    def test_market_series_shifted_one_day(self):
        raw = _macro_frame("T10Y2Y", ["2024-03-04"])
        shifted = apply_publication_lag(raw)
        assert shifted.loc[0, "date"] == pd.Timestamp("2024-03-05")

    def test_explicit_lag_override(self):
        raw = _macro_frame("T10Y2Y", ["2024-03-04"])
        shifted = apply_publication_lag(raw, lag_days=10)
        assert shifted.loc[0, "date"] == pd.Timestamp("2024-03-14")

    def test_values_unchanged(self):
        raw = _macro_frame("CPIAUCSL", ["2024-01-01", "2024-02-01"], [310.3, 311.0])
        shifted = apply_publication_lag(raw)
        assert list(shifted["value"]) == [310.3, 311.0]

    def test_unknown_daily_series_falls_back_to_one_day(self):
        dates = pd.bdate_range("2024-01-01", periods=30)
        lag = get_publication_lag("MYSTERY_DAILY", dates.to_series())
        assert lag == 1

    def test_unknown_monthly_series_falls_back_conservatively(self):
        dates = pd.date_range("2022-01-01", periods=24, freq="MS")
        lag = get_publication_lag("MYSTERY_MONTHLY", dates.to_series())
        assert lag == 45

    def test_unknown_series_without_dates_uses_default(self):
        assert get_publication_lag("MYSTERY") == 45

    def test_known_series_table_used(self):
        assert get_publication_lag("CPIAUCSL") == PUBLICATION_LAG_DAYS["CPIAUCSL"]

    def test_g245_credit_cycle_series_registered(self):
        """G245: the six FRED series of the credit exploration report carry their measured lags (ALFRED, the Fed's archive)."""
        for sid, lag in (
            ("BAA", 49),
            ("AAA", 49),
            ("GS10", 44),
            ("FEDFUNDS", 44),
            ("DRTSCILM", 55),
            ("USREC", 700),
        ):
            assert PUBLICATION_LAG_DAYS[sid] == lag, sid

    def test_oecd_mei_series_registered_at_45_days(self):
        """G166: the OECD MEI series ingested for G160 carry the 45 days of IRLTLT01JPM156N."""
        oecd = [
            "IRLTLT01JPM156N",
            "IRLTLT01DEM156N",
            "IRLTLT01GBM156N",
            "IR3TIB01DEM156N",
            "IR3TIB01GBM156N",
            "IR3TIB01JPM156N",
            "SPASTT01DEM661N",
            "SPASTT01GBM661N",
            "SPASTT01JPM661N",
        ]
        for sid in oecd:
            assert PUBLICATION_LAG_DAYS[sid] == 45, sid
        raw = _macro_frame("SPASTT01DEM661N", ["2021-01-01"], [100.0])
        assert apply_publication_lag(raw).loc[0, "date"] == pd.Timestamp("2021-02-15")

    @pytest.mark.parametrize(
        "series_id,lag",
        [
            ("CPIAUCSL", 56),
            ("CPILFESL", 56),
            ("PCEPI", 63),
            ("PCEPILFE", 63),
            ("INDPRO", 48),
            ("RSAFS", 48),
            ("HOUST", 51),
            ("PAYEMS", 40),
            ("UNRATE", 40),
            ("GDP", 121),
            ("GDPC1", 121),
            ("NCBEILQ027S", 177),
        ],
    )
    def test_statistical_release_lag_is_the_measured_one(self, series_id, lag):
        """G209: the lags of G207's measurement (PR 390): the largest delay since 2010 outside the shutdowns."""
        assert PUBLICATION_LAG_DAYS[series_id] == lag
        assert get_publication_lag(series_id) == lag

    @pytest.mark.parametrize(
        "series_id,reference,first_published",
        [
            # (series, reference date, the day ALFRED first published it): G207's measured maxima since 2010
            ("CPIAUCSL", "2015-01-01", "2015-02-26"),
            ("PCEPI", "2014-12-01", "2015-02-02"),
            ("INDPRO", "2011-12-01", "2012-01-18"),
            ("RSAFS", "2022-12-01", "2023-01-18"),
            ("HOUST", "2014-12-01", "2015-01-21"),
            ("PAYEMS", "2013-12-01", "2014-01-10"),
            ("GDP", "2012-10-01", "2013-01-30"),
            ("NCBEILQ027S", "2013-04-01", "2013-09-25"),
        ],
    )
    def test_the_worst_ordinary_month_is_not_visible_before_its_first_publication(
        self, series_id, reference, first_published
    ):
        """The month that sets each lag (an ordinary release, not a shutdown) shows on its real first-print day, not
        before. Under the old lags each was visible days early (CPI of 2015-01 on 2015-02-15, published 02-26).
        """
        raw = _macro_frame(series_id, [reference], [1.0])
        shown = apply_publication_lag(raw).loc[0, "date"]
        assert shown == pd.Timestamp(first_published)

    def test_a_shutdown_month_is_still_shown_early_and_the_lag_is_not_stretched(self):
        """G209 / G207: CPI of 2013-09 was published 2013-10-30 (the October 2013 shutdown, 59 days after its reference
        date). The 56-day lag shows it on 2013-10-27: three days early. A lag long enough for it would hold back every
        ordinary month's value by up to a month, so only the real first-print date can fix a shutdown month.
        """
        raw = _macro_frame("CPIAUCSL", ["2013-09-01"], [1.0])
        shown = apply_publication_lag(raw).loc[0, "date"]
        assert shown == pd.Timestamp("2013-10-27")
        assert shown < pd.Timestamp("2013-10-30")

    def test_bad_columns_raise(self):
        with pytest.raises(ValueError, match="columns"):
            apply_publication_lag(pd.DataFrame({"foo": [1]}))

    def test_empty_frame_passthrough(self):
        df = pd.DataFrame(columns=["date", "series_id", "value"])
        assert apply_publication_lag(df).empty


@pytest.mark.unit
class TestAsOfSeries:
    def test_value_not_visible_before_publication(self):
        """The look-ahead test: pre-publication dates must see the prior value."""
        raw = _macro_frame("CPIAUCSL", ["2024-01-01", "2024-02-01"], [100.0, 200.0])
        shifted = apply_publication_lag(raw)  # available 02-26 and 03-28 (56 days)

        index = pd.date_range("2024-02-10", "2024-04-01", freq="D")
        s = as_of_series(shifted, "CPIAUCSL", index)

        # Before the Jan print publishes (02-26): nothing known
        assert pd.isna(s.loc["2024-02-25"])
        # After Jan publishes, before Feb publishes: see Jan value only
        assert s.loc["2024-02-27"] == 100.0
        assert s.loc["2024-03-27"] == 100.0
        # After Feb publishes (03-28): see Feb value
        assert s.loc["2024-03-29"] == 200.0

    def test_missing_series_returns_empty(self):
        raw = apply_publication_lag(_macro_frame("T10Y2Y", ["2024-01-02"]))
        index = pd.date_range("2024-01-01", periods=5)
        s = as_of_series(raw, "NOPE", index)
        assert s.isna().all()


@pytest.mark.unit
def test_get_data_applies_pit_by_default(monkeypatch):
    """get_data(pit=True default) must availability-shift macro frames."""
    from alpha_research.quant_data import api

    raw = _macro_frame("CPIAUCSL", ["2024-01-01"], [310.0])

    monkeypatch.setattr(api, "_fetch_single", lambda info, s, e, src: raw.copy())

    out = api.get_data("CPIAUCSL", start="2024-01-01", end="2024-12-31")
    assert "reference_date" in out.columns
    assert out.loc[0, "date"] == pd.Timestamp(
        "2024-02-26"
    )  # reference date + 56 (G209)

    out_raw = api.get_data("CPIAUCSL", start="2024-01-01", end="2024-12-31", pit=False)
    assert out_raw.loc[0, "date"] == pd.Timestamp("2024-01-01")


@pytest.mark.unit
class TestWeeklyReleases:
    """G286: H.10 and H.4.1 are dated by the Fed's release calendar. The expected days are ALFRED's first-publication
    days plus one, because both releases come out after the New York close."""

    @pytest.mark.parametrize(
        "week,published",
        [
            # an ordinary week: Monday to Friday come out together on the next Monday
            (("2026-12-14", "2026-12-18"), "2026-12-21"),
            # Columbus Day on the release Monday: Tuesday
            (("2026-10-05", "2026-10-09"), "2026-10-13"),
            # year end: the week of Christmas on Monday 2025-12-29, the week of New Year on Monday 2026-01-05
            (("2025-12-22", "2025-12-26"), "2025-12-29"),
            (("2025-12-29", "2026-01-02"), "2026-01-05"),
            # year end with New Year's Day observed on the release Monday (2023-01-02)
            (("2022-12-26", "2022-12-30"), "2023-01-03"),
        ],
    )
    @pytest.mark.parametrize("series_id", ["DTWEXBGS", "DEXUSEU", "DEXJPUS", "DEXUSUK"])
    def test_h10_week_is_usable_the_day_after_its_release(
        self, series_id, week, published
    ):
        days = pd.bdate_range(*week)
        shown = apply_publication_lag(_macro_frame(series_id, days))
        assert (
            shown["date"] == pd.Timestamp(published) + pd.Timedelta(days=1)
        ).all(), shown
        assert shown["reference_date"].tolist() == list(days)

    @pytest.mark.parametrize(
        "wednesday,published",
        [
            ("2026-12-16", "2026-12-17"),  # an ordinary Thursday
            ("2026-11-25", "2026-11-27"),  # Thanksgiving: Friday
            ("2025-12-31", "2026-01-02"),  # New Year's Day on the Thursday
        ],
    )
    @pytest.mark.parametrize("series_id", ["WALCL", "WRESBAL", "TREAS5T10"])
    def test_h41_level_is_usable_the_day_after_its_release(
        self, series_id, wednesday, published
    ):
        shown = apply_publication_lag(_macro_frame(series_id, [wednesday]))
        assert shown.loc[0, "date"] == pd.Timestamp(published) + pd.Timedelta(days=1)

    @pytest.mark.parametrize(
        "wednesday,usable",
        [
            (
                "1979-03-07",
                "1979-03-13",
            ),  # an ordinary week: Monday's H.10, then Tuesday
            ("1985-10-09", "1985-10-16"),  # Columbus Day on the Monday: a day later
            ("1996-01-10", "1996-01-17"),  # Martin Luther King Day on the Monday
        ],
    )
    def test_twex_week_follows_h10(self, wednesday, usable):
        """G297: the old G-10 index, weekly, dated its Wednesday."""
        shown = apply_publication_lag(_macro_frame("TWEX", [wednesday]))
        assert shown.loc[0, "date"] == pd.Timestamp(usable)
        assert shown.loc[0, "reference_date"] == pd.Timestamp(wednesday)

    @pytest.mark.parametrize(
        "month,usable",
        [("1979-01-01", "1979-02-15"), ("1996-02-01", "1996-03-17")],
    )
    def test_twexmthy_month_waits_for_next_months_release(self, month, usable):
        """G297: the month's average is not known in its month, nor in the first days of the next one."""
        shown = apply_publication_lag(_macro_frame("TWEXMTHY", [month]))
        assert shown.loc[0, "date"] == pd.Timestamp(usable)

    def test_a_reader_sees_last_week_until_tuesdays_close_then_fridays_value(self):
        """The week's five values share one availability date: the latest day wins, whatever the row order."""
        days = pd.bdate_range("2026-12-07", "2026-12-18")
        raw = _macro_frame("DTWEXBGS", days).sample(frac=1, random_state=3)
        s = as_of_series(
            apply_publication_lag(raw),
            "DTWEXBGS",
            pd.bdate_range("2026-12-15", "2026-12-23"),
        )
        assert s.loc["2026-12-15":"2026-12-21"].eq(5.0).all()  # Friday 12-11
        assert s.loc["2026-12-22":].eq(10.0).all()  # Friday 12-18
        shuffled = apply_publication_lag(raw).sample(frac=1, random_state=5)
        pd.testing.assert_series_equal(s, as_of_series(shuffled, "DTWEXBGS", s.index))

    def test_never_early_and_never_later_than_the_stated_wait(self):
        days = pd.bdate_range("1971-01-04", "2029-12-31")
        for rule, ref in ((H10, days), (H41, days[days.day_of_week == 2])):
            released = rule.release_dates(ref)
            assert (released > ref).all() and (released.day_of_week < 5).all()
            assert (released.day_of_week >= rule.weekday).all()
            assert (rule.available(ref) - ref).days.max() == rule.max_days

    @pytest.mark.parametrize(
        "series_id,lag",
        [
            ("DGS10", 1),
            ("DTB3", 1),
            ("DFF", 1),
            ("VIXCLS", 1),
            ("T10Y2Y", 1),
            ("ICSA", 5),
            ("TLAACBW027SBOG", 10),
            ("CPIAUCSL", 56),
        ],
    )
    def test_other_series_do_not_move(self, series_id, lag):
        """Also over the holiday weeks in which the weekly releases move."""
        ref = pd.to_datetime(["2026-10-09", "2026-11-25", "2025-12-31"])
        assert get_publication_lag(series_id) == lag
        assert list(available_dates(series_id, ref)) == list(
            ref + pd.Timedelta(lag, "D")
        )

    def test_an_unregistered_daily_series_keeps_the_fallback(self):
        days = pd.bdate_range("2024-01-01", periods=30)
        assert list(available_dates("MYSTERY_DAILY", days)) == list(
            days + pd.Timedelta(days=1)
        )

    def test_a_release_rule_has_no_single_lag(self):
        for sid in ("DTWEXBGS", "WALCL", "DTWEXAFEGS"):
            with pytest.raises(ValueError, match="available_dates"):
                get_publication_lag(sid)
        rules = {
            k for k, v in PUBLICATION_LAG_DAYS.items() if isinstance(v, WeeklyRelease)
        }
        assert {"DTWEXBGS", "DEXUSEU", "DEXJPUS", "WALCL", "TREAST"} <= rules

    def test_hold_until_release_takes_the_later_date_and_leaves_fixed_lags_alone(self):
        df = pd.DataFrame(
            {
                "date": pd.to_datetime(["2026-12-18", "2026-12-31", "2026-12-18"]),
                "reference_date": pd.to_datetime(
                    ["2026-12-17", "2026-12-18", "2026-12-17"]
                ),
                "series_id": ["DTWEXBGS", "DTWEXBGS", "DGS10"],
                "value": [1.0, 2.0, 3.0],
            }
        )
        out = hold_until_release(df).set_index("value")["date"]
        assert out[1.0] == pd.Timestamp("2026-12-22")  # stored a day after: held
        assert out[2.0] == pd.Timestamp(
            "2026-12-31"
        )  # stored later than the rule: kept
        assert out[3.0] == pd.Timestamp("2026-12-18")  # fixed lag: as stored
