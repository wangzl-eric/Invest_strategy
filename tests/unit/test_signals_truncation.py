"""Truncation invariance over EVERY registered feature and signal (WP-2.1).

The PIT guard of EXECUTION_PLAN.md §2.6: a value at *t* must not change when
data after *t* is removed. The test is parametrised from the registries, so a
new ``@feature`` / ``@signal`` is covered the moment it is registered.

The synthetic sessions skip a weekday right after each cutoff (a market holiday,
or a closure nobody knew ahead), so a function that finds the sessions after *t*
among the bar dates after *t* fails here (the G69 pre-check case).

The same registry gets a second guard (2026-12-13, G123): a value that becomes
available on a day the market is closed must show on the next session. In the lake a
Friday VIX close is dated Saturday and a Friday futures settlement Sunday.
"""

import numpy as np
import pandas as pd
import pytest

from alpha_research.signals.bundle import KIND_FIELDS, SignalBundle
from alpha_research.signals.registry import Registered, features, signals

IDS = {
    "etf_bars": ["SPY", "TLT", "GLD", "EEM", "HYG"],
    "fred": ["DTB3", "T10Y2Y"],
    "macro_calendar": ["FOMC", "CPI", "NFP"],
    "futures_curve": ["CL", "GC"],
    "futures_range_vol": ["ES", "CL"],
    "futures_returns": ["CL", "ES", "GC"],
    "option_features": ["ES"],
    "treasury_auctions": ["2Y", "10Y", "30Y"],
    "treasury_auction_calendar": ["5Y", "10Y", "30Y"],
}
CUTOFFS = (180, 320, 450)  # row positions in the 520-session calendar


def _sessions(n: int) -> pd.DatetimeIndex:
    """``n`` weekdays from 2018-01-02, less the weekday right after each cutoff."""
    days = pd.bdate_range("2018-01-02", periods=n + len(CUTOFFS))
    gaps = [days[c + k + 1] for k, c in enumerate(sorted(CUTOFFS))]
    return days.drop(gaps)[:n]


def _synthetic_macro_calendar(idx: pd.DatetimeIndex, ids) -> dict:
    """Scheduled releases dated five weekdays ahead (as the ``macro_calendar`` kind keys
    them), with a release one and two sessions after every cutoff, so each truncated
    bundle holds releases it has dated but not yet seen (G69)."""
    n = len(idx)
    where = {
        "FOMC": list(range(12, n, 30)) + [c + 1 for c in CUTOFFS],
        "CPI": list(range(9, n, 21)) + [c + 2 for c in CUTOFFS],
        "NFP": list(range(3, n, 21)),
    }
    cols = {}
    for kind in ids:
        held = idx[sorted(set(where[kind]))]
        keys = held - pd.offsets.BDay(5)
        cols[kind] = pd.Series(
            (held - pd.Timestamp("1970-01-01")).days.astype(float), index=keys
        )
    return {"event_day": pd.DataFrame(cols).sort_index()}


def _synthetic_auction_calendar(idx: pd.DatetimeIndex, ids) -> dict:
    """Announcements every 15 sessions per tenor, each auction 2 to 4 weekdays later, so
    some auctions are announced before a cutoff and held after it (G65)."""
    day = pd.DataFrame(np.nan, index=idx, columns=ids)
    amt = day.copy()
    for j, tenor in enumerate(ids):
        for ann in idx[5 + 4 * j :: 15]:
            held = ann + pd.offsets.BDay(2 + j)
            day.loc[ann, tenor] = float((held - pd.Timestamp("1970-01-01")).days)
            amt.loc[ann, tenor] = 4.0e10
    return {"auction_day": day, "offering_amt": amt}


def _synthetic_bundle(n: int = 520, seed: int = 7) -> SignalBundle:
    rng = np.random.default_rng(seed)
    idx = _sessions(n)
    data = {}
    for kind, fields in KIND_FIELDS.items():
        ids = IDS[kind]
        if kind == "macro_calendar":
            # draws no random numbers, so the other kinds' frames are unchanged
            data[kind] = _synthetic_macro_calendar(idx, ids)
            continue
        frames = {}
        for f in fields:
            if kind == "etf_bars" and f not in ("volume",):
                rets = rng.normal(0.0003, 0.01, (n, len(ids)))
                vals = 100 * np.exp(np.cumsum(rets, axis=0))
            else:
                vals = rng.normal(0, 1, (n, len(ids))).cumsum(axis=0)
            frame = pd.DataFrame(vals, index=idx, columns=ids)
            frame.iloc[:40, 0] = np.nan  # a late-inception instrument
            frames[f] = frame
        data[kind] = frames
    data["treasury_auction_calendar"] = _synthetic_auction_calendar(
        idx, IDS["treasury_auction_calendar"]
    )
    return SignalBundle(research_clock=idx[-1], data=data)


#: kinds the lake dates on days the market is closed: 2010-07 to 2025-09 about a fifth of
#: the rows of each (a Friday FRED value is dated Saturday, a Friday settlement Sunday)
OFF_SESSION_KINDS = ("fred", "futures_curve", "option_features")


def _available_after_each_session(bundle: SignalBundle, *, on: str) -> SignalBundle:
    """``bundle`` with each row of OFF_SESSION_KINDS available after its own session: dated
    the next calendar day (``on="calendar_day"``, as the lake does) or the next session
    (``on="session"``). No session lies between the two dates, so a signal must give the
    same scores on both."""
    sessions = bundle.calendar
    dates = {
        "calendar_day": sessions[:-1] + pd.Timedelta(days=1),
        "session": sessions[1:],
    }[on]
    data = {k: dict(v) for k, v in bundle.data.items()}
    for kind in OFF_SESSION_KINDS:
        data[kind] = {f: x.iloc[:-1].set_axis(dates) for f, x in data[kind].items()}
    return SignalBundle(research_clock=bundle.research_clock, data=data)


def _assert_closed_days_kept(fn) -> None:
    """``fn(bundle)`` does not lose a value that became available on a closed day."""
    bundle = _synthetic_bundle()
    as_dated = fn(_available_after_each_session(bundle, on="calendar_day"))
    as_seen = fn(_available_after_each_session(bundle, on="session"))
    assert int(as_seen.notna().sum().sum()) > 0, "vacuous: no values"
    pd.testing.assert_frame_equal(
        as_dated, as_seen, atol=1e-12, rtol=0, check_freq=False
    )


def _assert_prefix_equal(full: pd.DataFrame, trunc: pd.DataFrame, cutoff) -> None:
    assert trunc.index.max() <= cutoff
    common = full.index.intersection(trunc.index)
    left, right = full.loc[common], trunc.loc[common]
    assert int(right.notna().sum().sum()) > 0, "vacuous: no values before the cutoff"
    pd.testing.assert_frame_equal(left, right, atol=1e-12, rtol=0, check_freq=False)


FEATURES = features()
SIGNALS = signals()


def test_registries_are_populated():
    assert {"trailing_return", "realized_vol", "ts_zscore", "xs_rank"} <= set(FEATURES)
    assert {"tsmom_12_1", "xsmom_12_1"} <= set(SIGNALS)


@pytest.mark.unit
@pytest.mark.parametrize("name", sorted(FEATURES))
@pytest.mark.parametrize("cut", CUTOFFS)
def test_feature_truncation_invariance(name, cut):
    entry: Registered = FEATURES[name]
    bundle = _synthetic_bundle()
    cutoff = bundle.calendar[cut]
    frame = bundle.get(*entry.source)
    full = entry.fn(frame, **entry.example_params)
    trunc = entry.fn(bundle.truncate(cutoff).get(*entry.source), **entry.example_params)
    _assert_prefix_equal(full, trunc, cutoff)


@pytest.mark.unit
@pytest.mark.parametrize("name", sorted(SIGNALS))
@pytest.mark.parametrize("cut", CUTOFFS)
def test_signal_truncation_invariance(name, cut):
    entry: Registered = SIGNALS[name]
    bundle = _synthetic_bundle()
    assert set(entry.inputs) <= set(bundle.data), f"{name} needs {entry.inputs}"
    cutoff = bundle.calendar[cut]
    full = entry.fn(bundle, dict(entry.example_params))
    trunc = entry.fn(bundle.truncate(cutoff), dict(entry.example_params))
    _assert_prefix_equal(full, trunc, cutoff)


@pytest.mark.unit
def test_guard_catches_a_lookahead_feature():
    """The check has teeth: a feature peeking one row ahead fails it."""
    bundle = _synthetic_bundle()
    cutoff = bundle.calendar[CUTOFFS[0]]

    def peek(px):
        return px.shift(-1) / px - 1.0

    full = peek(bundle.etf("tr_index"))
    trunc = peek(bundle.truncate(cutoff).etf("tr_index"))
    with pytest.raises(AssertionError):
        _assert_prefix_equal(full, trunc, cutoff)


@pytest.mark.unit
def test_guard_catches_sessions_read_from_later_bars():
    """The check has teeth for calendars too: the G69 pre-check held a signal that placed
    each release window two sessions before the release, counting sessions among the bar
    dates (weekdays after the last bar). Across the holiday after a cutoff it moves."""
    bundle = _synthetic_bundle()
    cutoff = bundle.calendar[CUTOFFS[0]]

    def two_sessions_before_each_release(b):
        sessions = b.calendar
        tail = pd.bdate_range(sessions[-1] + pd.offsets.BDay(1), periods=10)
        ext = sessions.append(tail)
        day = b.get("macro_calendar", "event_day")["CPI"].dropna()
        released = pd.Timestamp("1970-01-01") + pd.to_timedelta(
            day.to_numpy(), unit="D"
        )
        t = ext.searchsorted(pd.DatetimeIndex(released)) - 2
        flag = np.zeros(len(sessions))
        flag[t[(t >= 0) & (t < len(sessions))]] = 1.0
        return pd.DataFrame({"SPY": flag}, index=sessions)

    full = two_sessions_before_each_release(bundle)
    trunc = two_sessions_before_each_release(bundle.truncate(cutoff))
    with pytest.raises(AssertionError):
        _assert_prefix_equal(full, trunc, cutoff)


@pytest.mark.unit
def test_closed_day_dates_are_in_the_synthetic_rows():
    bundle = _available_after_each_session(_synthetic_bundle(), on="calendar_day")
    for kind in OFF_SESSION_KINDS:
        frame = next(iter(bundle.data[kind].values()))
        off = ~frame.index.isin(bundle.calendar)
        assert 0.15 < off.mean() < 0.25, (kind, off.mean())


@pytest.mark.unit
@pytest.mark.parametrize("name", sorted(SIGNALS))
def test_signal_keeps_values_available_on_closed_days(name):
    """Every signal, whatever inputs it declares: ``vix_term_ratio`` read FRED undeclared."""
    entry: Registered = SIGNALS[name]
    _assert_closed_days_kept(lambda b: entry.fn(b, dict(entry.example_params)))


@pytest.mark.unit
def test_guard_catches_rows_cut_to_the_calendar_before_they_are_carried():
    """The check has teeth: the G123 bug. Friday's value is dated Saturday; taking the
    sessions first drops that row, and Monday shows Thursday's value."""

    def sessions_first(b):
        return b.macro()[["DTB3"]].reindex(b.calendar).ffill()

    def carry_first(b):
        m, cal = b.macro()[["DTB3"]], b.calendar
        return m.reindex(cal.union(m.index)).ffill().reindex(cal)

    _assert_closed_days_kept(carry_first)
    with pytest.raises(AssertionError):
        _assert_closed_days_kept(sessions_first)
