"""The IDEA-075 macro-announcement window signal and its calendar input (G69).

Known answers on hand-made calendars: each release lands in the open-to-open label its
release clock says (CPI and payrolls before the open, FOMC during the session), the NYSE's
published schedule (not the bars after ``t``) moves the window by sessions, a release on a
market holiday belongs to the next scheduled session, an unscheduled closure is not known
ahead, the score at ``t`` is the same when the bars after ``t`` are removed (the G69
pre-check case), the month-end control blanks the sessions it names, and the
``macro_calendar`` reader dates every scheduled release five weekdays ahead and drops
unscheduled actions.
"""

import numpy as np
import pandas as pd
import pytest

from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.library import macro_announcement as ma

EPOCH = pd.Timestamp("1970-01-01")


def _day(d: str) -> float:
    return float((pd.Timestamp(d) - EPOCH).days)


def _bundle(sessions, releases, clock=None, etfs=("SPY", "GLD")) -> SignalBundle:
    """Bars on ``sessions``; ``releases`` = {kind: [release dates]} keyed 5 weekdays ahead."""
    sessions = pd.DatetimeIndex(sessions)
    tr = pd.DataFrame(100.0, index=sessions, columns=list(etfs))
    cols = {}
    for kind, days in releases.items():
        held = pd.DatetimeIndex(days)
        cols[kind] = pd.Series([_day(d) for d in held], index=held - pd.offsets.BDay(5))
    cal = pd.DataFrame(cols).sort_index()
    return SignalBundle(
        research_clock=clock or sessions[-1],
        data={"etf_bars": {"tr_index": tr}, "macro_calendar": {"event_day": cal}},
    )


ALL = {
    "before_open": ["CPI", "NFP"],
    "during_session": ["FOMC"],
    "forward_calendar": "nyse_scheduled",
}


def _score(bundle, **params) -> pd.Series:
    out = ma.macro_announcement_window(bundle, {**ALL, **params})
    return out["SPY"]


@pytest.mark.unit
def test_release_clock_places_each_window():
    # 2024-06: CPI Wed 12th 08:30 and FOMC Wed 12th 14:00 (the same day), NFP Fri 7th
    sessions = pd.bdate_range("2024-06-03", "2024-06-21")
    b = _bundle(
        sessions,
        {"CPI": ["2024-06-12"], "NFP": ["2024-06-07"], "FOMC": ["2024-06-12"]},
    )
    s = _score(b)
    ones = set(s[s == 1].index.strftime("%Y-%m-%d"))
    # NFP Fri 7th: t = Wed 5th (label open Thu 6th -> open Fri 7th holds the 08:30 gap)
    # CPI Wed 12th: t = Mon 10th (label open Tue 11th -> open Wed 12th)
    # FOMC Wed 12th: t = Tue 11th (label open Wed 12th -> open Thu 13th holds 14:00)
    assert ones == {"2024-06-05", "2024-06-10", "2024-06-11"}
    assert (s.dropna().isin([0.0, 1.0])).all()


@pytest.mark.unit
def test_a_holiday_moves_the_window_by_sessions_not_weekdays():
    # CPI on Tue 2024-01-16 after the Monday holiday (no session on the 15th)
    sessions = pd.bdate_range("2024-01-08", "2024-01-19").drop(
        pd.Timestamp("2024-01-15")
    )
    b = _bundle(sessions, {"CPI": ["2024-01-16"], "NFP": [], "FOMC": []})
    s = _score(b)
    # two sessions before Tue 16th: Fri 12th (-1), Thu 11th (-2); the label of Thu 11th
    # runs open Fri 12th -> open Tue 16th, which holds the release gap
    assert list(s[s == 1].index.strftime("%Y-%m-%d")) == ["2024-01-11"]
    # the schedule places it, not the bars: a (wrong) bar on the holiday moves nothing
    wrong = _bundle(
        pd.bdate_range("2024-01-08", "2024-01-19"),
        {"CPI": ["2024-01-16"], "NFP": [], "FOMC": []},
    )
    s = _score(wrong)
    assert list(s[s == 1].index.strftime("%Y-%m-%d")) == ["2024-01-11"]


@pytest.mark.unit
def test_a_release_on_a_market_holiday_belongs_to_the_next_session():
    # payrolls on Good Friday 2021-04-02 (no session); the next session is Mon 5 April
    sessions = pd.bdate_range("2021-03-29", "2021-04-09").drop(
        pd.Timestamp("2021-04-02")
    )
    b = _bundle(sessions, {"CPI": [], "NFP": ["2021-04-02"], "FOMC": []})
    s = _score(b)
    # two sessions before Mon 5th: Thu 1st (-1), Wed 31 March (-2): label open Thu -> open Mon
    assert list(s[s == 1].index.strftime("%Y-%m-%d")) == ["2021-03-31"]


@pytest.mark.unit
def test_fomc_alone_variant_ignores_the_other_kinds():
    sessions = pd.bdate_range("2024-06-03", "2024-06-21")
    b = _bundle(
        sessions,
        {"CPI": ["2024-06-12"], "NFP": ["2024-06-07"], "FOMC": ["2024-06-12"]},
    )
    out = ma.macro_announcement_window(
        b,
        {
            "before_open": [],
            "during_session": ["FOMC"],
            "forward_calendar": "nyse_scheduled",
        },
    )
    s = out["SPY"]
    assert list(s[s == 1].index.strftime("%Y-%m-%d")) == ["2024-06-11"]


@pytest.mark.unit
def test_month_end_control_blanks_the_named_sessions():
    sessions = pd.bdate_range("2024-05-20", "2024-06-14")
    b = _bundle(sessions, {"CPI": [], "NFP": ["2024-06-07"], "FOMC": []})
    s = _score(b, month_end_last=3, month_end_first=2)
    # May 2024 ends Fri 31st: last three weekdays 29, 30, 31; June's first two are 3, 4.
    # t is blanked when its next weekday is one of them: t = 28, 29, 30, 31 May and 3 June
    blank = set(s[s.isna()].index.strftime("%Y-%m-%d"))
    assert blank == {
        "2024-05-28",
        "2024-05-29",
        "2024-05-30",
        "2024-05-31",
        "2024-06-03",
    }
    assert s.loc["2024-06-05"] == 1.0  # the payroll window is outside it
    off = _score(b, month_end_last=0, month_end_first=0)
    assert off.notna().all()


@pytest.mark.unit
def test_same_score_for_every_etf_and_nan_before_listing():
    sessions = pd.bdate_range("2024-06-03", "2024-06-21")
    b = _bundle(sessions, {"CPI": ["2024-06-12"], "NFP": [], "FOMC": []})
    tr = b.etf("tr_index").copy()
    tr.loc[:"2024-06-06", "GLD"] = np.nan  # GLD lists on the 7th
    b2 = SignalBundle(
        research_clock=b.research_clock,
        data={"etf_bars": {"tr_index": tr}, "macro_calendar": b.data["macro_calendar"]},
    )
    out = ma.macro_announcement_window(b2, ALL)
    assert out.loc[:"2024-06-06", "GLD"].isna().all()
    pd.testing.assert_series_equal(
        out.loc["2024-06-07":, "GLD"], out.loc["2024-06-07":, "SPY"], check_names=False
    )


@pytest.mark.unit
def test_a_release_after_the_last_bar_is_placed_from_the_schedule():
    # bars to Mon 10 June; CPI Wed 12th is dated (keyed 5 June) but after the last bar
    sessions = pd.bdate_range("2024-06-03", "2024-06-10")
    b = _bundle(sessions, {"CPI": ["2024-06-12"], "NFP": [], "FOMC": []})
    s = _score(b)
    assert list(s[s == 1].index.strftime("%Y-%m-%d")) == ["2024-06-10"]
    # a truncated bundle that has not yet dated it (clock before the key) does not see it
    early = b.truncate("2024-06-04")
    assert release_days_empty(early)


def release_days_empty(bundle) -> bool:
    return len(ma.release_days(bundle, ["CPI"])) == 0


@pytest.mark.unit
def test_the_score_at_t_does_not_read_bars_after_t():
    # payrolls Fri 2019-07-05 after the 4 July holiday, the pre-check's case: the held spec
    # placed this window among the bar dates, so at the clock of Tue 2nd (no bar yet on
    # Wed 3rd or Fri 5th) it fell on Wed 3rd, and in the full sample on Tue 2nd
    sessions = pd.bdate_range("2019-06-24", "2019-07-12").drop(
        pd.Timestamp("2019-07-04")
    )
    b = _bundle(sessions, {"CPI": ["2019-07-11"], "NFP": ["2019-07-05"], "FOMC": []})
    full = _score(b)
    for t in sessions:
        at_t = _score(b.truncate(t)).iloc[-1]
        assert at_t == full.loc[t], t
    # two scheduled sessions before Fri 5th: Wed 3rd (-1), Tue 2nd (-2)
    assert list(full[full == 1].index.strftime("%Y-%m-%d")) == [
        "2019-07-02",
        "2019-07-09",
    ]


@pytest.mark.unit
def test_an_unscheduled_closure_is_not_known_ahead():
    # 11-14 September 2001: two scheduled sessions before the CPI of Tue 18th is Fri 14th,
    # a day without a bar, so the window is lost; Mon 10th is not a window, as its clock
    # could not know the closure
    sessions = pd.bdate_range("2001-08-27", "2001-09-28").drop(
        pd.bdate_range("2001-09-11", "2001-09-14")
    )
    b = _bundle(sessions, {"CPI": ["2001-09-18"], "NFP": [], "FOMC": []})
    assert (_score(b) == 1).sum() == 0
    # payrolls Fri 2025-01-10 after the closure of Thu 9th keep the scheduled window, Wed 8th
    sessions = pd.bdate_range("2024-12-30", "2025-01-17").drop(
        pd.DatetimeIndex(["2025-01-01", "2025-01-09"])
    )
    b = _bundle(sessions, {"CPI": [], "NFP": ["2025-01-10"], "FOMC": []})
    s = _score(b)
    assert list(s[s == 1].index.strftime("%Y-%m-%d")) == ["2025-01-08"]


@pytest.mark.unit
def test_scheduled_sessions_are_weekdays_less_regular_holidays():
    s = ma.scheduled_sessions("2024-01-01", "2024-12-31")
    assert len(s) == 252
    for off in ("2024-01-15", "2024-03-29", "2024-06-19", "2024-07-04", "2024-12-25"):
        assert pd.Timestamp(off) not in s
    # unscheduled closures stay in: nobody knew them ahead
    for adhoc in ("2001-09-11", "2004-06-11", "2012-10-29", "2018-12-05", "2025-01-09"):
        assert pd.Timestamp(adhoc) in ma.scheduled_sessions(adhoc, adhoc)


@pytest.mark.unit
def test_forward_calendar_must_be_the_published_schedule():
    sessions = pd.bdate_range("2024-06-03", "2024-06-21")
    b = _bundle(sessions, {"CPI": ["2024-06-12"], "NFP": [], "FOMC": []})
    with pytest.raises(ValueError, match="forward_calendar"):
        ma.macro_announcement_window(b, {"before_open": ["CPI"], "during_session": []})
    with pytest.raises(ValueError, match="forward_calendar"):
        ma.macro_announcement_window(b, {**ALL, "forward_calendar": "bar_dates"})


@pytest.mark.unit
def test_unknown_kind_is_refused():
    sessions = pd.bdate_range("2024-06-03", "2024-06-21")
    b = _bundle(sessions, {"CPI": ["2024-06-12"]})
    with pytest.raises(KeyError, match="NFP"):
        ma.macro_announcement_window(b, ALL)


@pytest.mark.unit
def test_reader_dates_scheduled_releases_five_weekdays_ahead(monkeypatch):
    from alpha_research.quant_data import lake, research

    rows = pd.DataFrame(
        {
            "date": pd.to_datetime(["2020-03-03", "2020-04-29", "2020-03-11"]),
            "reference_date": pd.to_datetime(
                ["2020-03-03", "2020-04-29", "2020-03-11"]
            ),
            "scheduled": [False, True, True],
            "event": ["FOMC", "FOMC", "CPI"],
        }
    )
    seen = {}

    def fake_scan(**kw):
        seen.update(kw)
        return rows[rows["event"].isin(kw["filters"]["event"])].copy()

    monkeypatch.setattr(lake, "scan", fake_scan)
    out = research._read_macro_calendar(
        ["FOMC", "CPI"], pd.Timestamp("2020-01-01"), pd.Timestamp("2020-04-30"), None
    )
    assert seen["end"] == pd.Timestamp("2020-04-30") + pd.Timedelta(
        days=research.MACRO_CALENDAR_SCAN_DAYS
    )
    got = {
        (r.id, r.reference_date.strftime("%Y-%m-%d")): r.date.strftime("%Y-%m-%d")
        for r in out.itertuples()
    }
    # the unscheduled 3 March 2020 action is dropped; the others are dated 5 weekdays ahead
    assert got == {
        ("FOMC", "2020-04-29"): "2020-04-22",
        ("CPI", "2020-03-11"): "2020-03-04",
    }
    assert set(out["event_day"]) == {_day("2020-04-29"), _day("2020-03-11")}
