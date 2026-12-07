"""IDEA-074 auction-cycle signal (G65): window placement, the announcement rule, clipping,
the month-end and payroll controls, and point-in-time behaviour on a hand-built calendar."""

import numpy as np
import pandas as pd
import pytest

from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.library import auction_cycle as AC

EPOCH = pd.Timestamp("1970-01-01")


def _auctions(*pairs):
    return pd.DataFrame(
        {
            "announced": [pd.Timestamp(a) for a, _ in pairs],
            "auction": [pd.Timestamp(h) for _, h in pairs],
        }
    )


def _bundle(sessions, calendar, etfs=("TLT",), clock=None):
    day = pd.DataFrame(np.nan, index=sessions, columns=sorted(calendar))
    amt = day.copy()
    for tenor, rows in calendar.items():
        for ann, held, size in rows:
            day.loc[pd.Timestamp(ann), tenor] = float((pd.Timestamp(held) - EPOCH).days)
            amt.loc[pd.Timestamp(ann), tenor] = size
    px = pd.DataFrame(100.0, index=sessions, columns=list(etfs))
    return SignalBundle(
        research_clock=clock or sessions[-1],
        data={
            "etf_bars": {"tr_index": px},
            "treasury_auction_calendar": {"auction_day": day, "offering_amt": amt},
        },
    )


SESSIONS = pd.bdate_range("2024-10-01", "2024-11-29")


def test_window_before_and_after_an_announced_auction():
    # announced Wed 2024-10-30 for Tue 2024-11-05: -1 on the weekdays from the
    # announcement up to the auction (5 weekdays back is Tue 10-29, before it was known)
    col = pd.Series(
        AC.cycle_column(SESSIONS, _auctions(("2024-10-30", "2024-11-05")), 5),
        index=SESSIONS,
    )
    assert col.loc["2024-10-29"] == 0.0  # not yet announced
    assert (col.loc["2024-10-30":"2024-11-04"] == -1.0).all()
    assert (col.loc["2024-11-05":"2024-11-11"] == 1.0).all()  # auction day + 4 sessions
    assert col.loc["2024-11-12"] == 0.0
    assert col.loc[:"2024-10-28"].eq(0).all()


def test_early_announcement_is_capped_at_the_window():
    col = pd.Series(
        AC.cycle_column(SESSIONS, _auctions(("2024-10-21", "2024-11-05")), 5),
        index=SESSIONS,
    )
    assert col.loc["2024-10-28"] == 0.0  # six weekdays before the auction
    assert (col.loc["2024-10-29":"2024-11-04"] == -1.0).all()


def test_two_tenors_overlap_and_clip():
    col = pd.Series(
        AC.cycle_column(
            SESSIONS,
            _auctions(("2024-10-22", "2024-10-28"), ("2024-10-22", "2024-10-29")),
            5,
        ),
        index=SESSIONS,
    )
    assert col.loc["2024-10-25"] == -1.0  # -2 clipped
    assert col.loc["2024-10-28"] == 0.0  # +1 from the first, -1 from the second
    assert col.loc["2024-10-29"] == 1.0  # +2 clipped
    assert col.loc["2024-11-04"] == 1.0  # the second auction's fifth session
    assert col.loc["2024-11-05"] == 0.0


def test_a_holiday_in_the_window_shortens_it_by_one_session():
    sessions = SESSIONS.drop(pd.Timestamp("2024-11-01"))  # a missing session
    col = pd.Series(
        AC.cycle_column(sessions, _auctions(("2024-10-25", "2024-11-05")), 5),
        index=sessions,
    )
    assert col.loc["2024-10-29"] == -1.0  # weekdays to the auction count the holiday
    assert col.loc["2024-10-28"] == 0.0
    assert int((col == -1).sum()) == 4


def test_month_end_control_marks_the_sessions_before_the_window():
    s = pd.bdate_range("2025-09-22", "2025-10-08")
    marked = pd.Series(AC.month_end_sessions(s, 3, 2), index=s)
    want = ["2025-09-25", "2025-09-26", "2025-09-29", "2025-09-30", "2025-10-01"]
    assert list(marked[marked].index.strftime("%Y-%m-%d")) == want


@pytest.mark.parametrize(
    "month, release",
    [
        ("2024-03", "2024-03-08"),  # the first Friday (the 1st) is too early
        ("2024-11", "2024-11-01"),
        ("2024-12", "2024-12-06"),
        ("2025-01", "2025-01-10"),  # January: the rule's 3rd moves a week later
        ("2021-01", "2021-01-08"),
        ("2025-07", "2025-07-03"),  # Independence Day on the Friday
        ("2020-07", "2020-07-02"),  # observed on Friday the 3rd
        ("2021-07", "2021-07-02"),
    ],
)
def test_payroll_rule_matches_published_release_days(month, release):
    got = AC.payroll_days(pd.Timestamp(month), pd.Timestamp(month))
    assert list(got.strftime("%Y-%m-%d")) == [release]


def test_payroll_control_marks_the_two_sessions_before_the_release():
    s = pd.bdate_range("2024-12-02", "2024-12-10")
    marked = pd.Series(AC.payroll_sessions(s), index=s)
    assert list(marked[marked].index.strftime("%Y-%m-%d")) == [
        "2024-12-04",
        "2024-12-05",
    ]


def test_signal_applies_controls_filters_small_offerings_and_masks_untraded():
    cal = {
        "30Y": [("2024-11-06", "2024-11-13", 2.5e10)],
        "20Y": [("2024-11-12", "2024-11-19", 2.5e7)],  # below min_offering: skipped
    }
    bundle = _bundle(SESSIONS, cal, etfs=("TLT", "IEF"))
    params = {
        "buckets": {"TLT": ["20Y", "30Y"], "IEF": ["10Y"]},
        "window": 5,
        "min_offering": 1.0e8,
        "month_end_last": 3,
        "month_end_first": 2,
        "payroll": True,
    }
    out = AC.treasury_auction_cycle(bundle, params)
    assert (out.loc["2024-11-06":"2024-11-12", "TLT"] == -1.0).all()
    assert (out.loc["2024-11-13":"2024-11-19", "TLT"] == 1.0).all()  # no 20Y cycle
    assert out["IEF"].dropna().eq(0).all()  # no auction of its tenor
    assert out.loc["2024-10-29":"2024-10-31"].isna().all().all()  # month-end window
    assert out.loc[["2024-11-28", "2024-11-29"]].isna().all().all()
    assert out.loc[["2024-11-26", "2024-11-27"]].isna().all().all()
    assert out.loc[["2024-10-02", "2024-10-03"]].isna().all().all()  # payroll 10-04
    no_ctl = AC.treasury_auction_cycle(
        bundle, {**params, "month_end_last": 0, "month_end_first": 0, "payroll": False}
    )
    assert no_ctl.notna().all().all()


def test_score_before_an_auction_does_not_change_when_later_data_is_cut():
    cal = {"30Y": [("2024-11-06", "2024-11-13", 2.5e10)]}
    full = _bundle(SESSIONS, cal)
    cut = full.truncate("2024-11-08")  # announced, not yet held
    p = {"buckets": {"TLT": ["30Y"]}, "window": 5, "payroll": False}
    a = AC.treasury_auction_cycle(full, p)
    b = AC.treasury_auction_cycle(cut, p)
    pd.testing.assert_frame_equal(a.loc[b.index], b, check_freq=False)
    assert (b.loc["2024-11-06":"2024-11-08", "TLT"] == -1.0).all()
