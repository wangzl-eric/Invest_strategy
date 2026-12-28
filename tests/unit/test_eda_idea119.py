"""IDEA-119 counting code (goal G316, 2026-12-28) on small made-up tables worked out by hand: no market data is read."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

FOLDER = (
    Path(__file__).resolve().parents[2]
    / "knowledge/studies/2026-12-28_eda_dollar-safe-asset"
)


def _load(name):
    spec = importlib.util.spec_from_file_location(name, FOLDER / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def code():
    """seen_years imports its neighbour by its short name; both leave sys.modules clean again."""
    sys.modules["count_months"] = months = _load("count_months")
    try:
        yield months, _load("seen_years")
    finally:
        sys.modules.pop("count_months", None)


def _months(n):
    return pd.period_range("1700-01", periods=n, freq="M")


def test_a_joint_fall_needs_both_and_is_filed_under_the_state(code):
    months, _ = code
    m = pd.DataFrame(
        {
            "shares": [-0.02, -0.01, 0.03, -0.04, -0.01],
            "treasuries": [-0.01, 0.01, -0.02, -0.01, -0.0001],
            "treasuries, coupon by days": [-0.01, 0.01, -0.02, -0.01, 0.0001],
            "rho": [np.nan, 0.2, 0.2, 0.1, -0.3],
        },
        index=_months(5),
    )
    c = months.counts(m, "1700-01", "1700-05")
    # both fell in January, April and May; January has no state yet, April is on, May is off
    assert c["joint falls"] == 3
    assert (c["state on"], c["state off"]) == (3, 1)
    assert (c["joint falls, state on"], c["joint falls, state off"]) == (1, 1)
    assert c["shares fell, Treasuries did not"] == 1
    # May is a fall only when the coupon is a twelfth of the year
    assert c[
        "joint falls only by convention: gone if the coupon runs by days, not a twelfth"
    ] == ["1700-05"]


def test_the_state_is_the_one_of_the_evening_before_the_month_begins(code):
    """Changing the last session of a month must not move the state used for the next month; the one before it must."""
    months, _ = code
    days = pd.bdate_range("1700-01-01", "1700-08-31")
    rng = np.random.default_rng(1)
    shares = pd.Series(100 * np.cumprod(1 + rng.normal(0, 0.01, len(days))), days)
    yields = pd.Series(0.05 + np.cumsum(rng.normal(0, 0.0005, len(days))), days)
    bills = pd.Series(0.03, days)
    june = days[days.month == 6]
    july = pd.Period("1700-07", "M")

    def state(day=None):
        s = shares.copy()
        if day is not None:
            s[day] *= 1.05
        return months.month_table(s, yields, bills).rho[july]

    assert np.isfinite(state())
    assert state(june[-1]) == state()
    assert state(june[-2]) != state()


def test_every_warning_uses_only_what_was_known_before_the_month(code):
    """Spoil everything from the first day of month t on: no warning for month t may change."""
    months, seen = code
    days = pd.bdate_range("1700-01-01", "1702-12-31")
    rng = np.random.default_rng(2)
    shares = pd.Series(100 * np.cumprod(1 + rng.normal(0, 0.01, len(days))), days)
    yields = pd.Series(0.05 + np.cumsum(rng.normal(0, 0.0005, len(days))), days)
    bills = pd.Series(0.03, days)
    funds = pd.Series(0.03 + np.cumsum(rng.normal(0, 0.0003, len(days))), days)
    cpi = pd.Series(np.cumprod(1 + rng.normal(0.003, 0.004, 36)), _months(36))
    t = pd.Period("1702-06", "M")

    def row(spoil):
        s, y, f, c = (x.copy() for x in (shares, yields, funds, cpi))
        if spoil:
            late = days >= t.start_time
            s[late] *= 0.5
            y[late] += 0.05
            f[late] += 0.05
            # the figure of the month before is not published yet either
            c[c.index >= t - 1] *= 1.5
        daily = pd.DataFrame({"y": y, "funds": f, "rho21": s.pct_change()})
        return seen.warnings_table(months.month_table(s, y, bills), daily, c).loc[t]

    pd.testing.assert_series_equal(row(False), row(True))


def test_shares_of_joint_falls_by_hand(code):
    _, seen = code
    idx = pd.period_range("2006-02", "2025-09", freq="M")
    on = pd.Series(False, idx)
    on.iloc[:4] = True
    both = pd.Series(False, idx)
    both.iloc[[0, 10]] = True
    got = seen.share_of_falls(pd.DataFrame({"w": on}), both)["w"]
    first = next(iter(got.values()))
    # four months on, one of them a fall; 191 months to 2021-12, so 187 off with one fall
    assert (first["on"], first["off"]) == ("1 of 4", "1 of 187")
    assert first["on, %"] == 25.0
