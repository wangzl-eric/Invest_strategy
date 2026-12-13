"""Known answers for the VIX / VIX3M ratio (2026-12-13, G123).

FRED values are keyed by the day they become available: a Friday close is dated Saturday.
The ratio used to take the trading sessions first and fill after, so Friday's row was lost
and Monday still showed Thursday's close. The dates here go through the real PIT shift.
"""

import pandas as pd
import pytest

from alpha_research.quant_data.pit import apply_publication_lag
from alpha_research.signals.bundle import SignalBundle
from alpha_research.signals.library.stress import vix_term_ratio

pytestmark = pytest.mark.unit

HOLIDAY = pd.Timestamp("2020-02-17")  # Presidents' Day, a Monday: no session, no close
SESSIONS = pd.bdate_range("2020-02-03", "2020-02-21").drop(HOLIDAY)
VIX = pd.Series([10.0 + i for i in range(len(SESSIONS))], index=SESSIONS)  # one a close
VIX3M = 20.0


def _bundle(vix: pd.Series = VIX) -> SignalBundle:
    raw = pd.concat(
        pd.DataFrame({"date": s.index, "series_id": k, "value": s.to_numpy()})
        for k, s in {"VIXCLS": vix, "VXVCLS": vix * 0 + VIX3M}.items()
    )
    pit = apply_publication_lag(raw)
    fred = pit.pivot(index="date", columns="series_id", values="value")
    bars = pd.DataFrame({"SPY": 100.0}, index=SESSIONS)
    return SignalBundle(
        research_clock=SESSIONS[-1],
        data={"etf_bars": {"tr_index": bars}, "fred": {"value": fred}},
    )


def _vix_seen_on(day: str, **kw) -> float:
    return float(vix_term_ratio(_bundle(**kw), {})["VIX_TERM"].loc[day] * VIX3M)


def test_monday_shows_the_friday_close():
    friday = float(VIX.loc["2020-02-07"])
    assert _vix_seen_on("2020-02-10") == pytest.approx(friday)


def test_tuesday_after_a_monday_holiday_shows_the_friday_close():
    friday = float(VIX.loc["2020-02-14"])
    assert _vix_seen_on("2020-02-18") == pytest.approx(friday)


def test_every_session_shows_the_session_before():
    """One-day publication lag: the close of a session is read on the next one, no earlier."""
    ratio = vix_term_ratio(_bundle(), {})["VIX_TERM"]
    assert list(ratio.index) == list(SESSIONS)
    pd.testing.assert_series_equal(
        ratio * VIX3M, VIX.shift(1), check_names=False, check_freq=False
    )


def test_a_friday_close_is_not_seen_on_friday():
    spike = VIX.copy()
    spike.loc["2020-02-07"] = 80.0
    assert _vix_seen_on("2020-02-07", vix=spike) == pytest.approx(VIX.loc["2020-02-06"])
    assert _vix_seen_on("2020-02-10", vix=spike) == pytest.approx(80.0)
