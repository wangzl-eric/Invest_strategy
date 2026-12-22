"""Tests for the point-in-time FRED layer (WP-1.2)."""
import pandas as pd
import pytest

from alpha_research.quant_data.pit import (
    PUBLICATION_LAG_DAYS,
    apply_publication_lag,
    as_of_series,
    get_publication_lag,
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
