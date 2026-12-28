"""The nine known answers of eda_plan.md section 3 (number 8 stands in test_first_rows.py) and the five code joins."""

from importlib import import_module

import numpy as np
import pandas as pd
import pytest

B = import_module("knowledge.studies.2026-12-28_eda_four-commodity-premia.book")
S = import_module("knowledge.studies.2026-12-28_eda_four-commodity-premia.stage1")
M = pd.period_range("2000-01", periods=60, freq="M")


def frame(row, n=1):
    return pd.DataFrame([row] * n, index=M[:n])


def test_1_ranks_to_positions(monkeypatch):
    monkeypatch.setattr(B, "MIN_MARKETS", 3)
    w = B.weights(frame({"a": 5, "b": 1, "c": 3}), frame(dict.fromkeys("abc", 0.2)), True)  # fmt: skip
    assert w.iloc[0].tolist() == pytest.approx([5, -5, 0])


def test_under_twelve_markets_no_position():
    r = {str(i): i for i in range(11)}
    assert B.weights(frame(r), frame(dict.fromkeys(r, 0.2)), True).isna().all().all()


def test_2_trend_is_the_sign_of_twelve_months():
    r = pd.DataFrame({"up": [0.04 / 12] * 12, "down": [-0.04 / 12] * 12}, index=M[:12])
    t = B.trend_score(r)
    assert t.iloc[-1].tolist() == [1, -1] and t.iloc[:-1].isna().all().all()


def test_3_roll_yield():
    assert B.roll_yield(102, 100, 2) == pytest.approx(0.1188, abs=1e-4)
    assert B.curve_score(frame({"a": 0.1}, 10)).iloc[-1, 0] == pytest.approx(0.1)
    assert np.isnan(B.curve_score(frame({"a": 0.1}, 9)).iloc[-1, 0])


def test_4_lean():
    assert B.lean(60, 40) == pytest.approx(0.2)


def test_5_one_crash_gives_a_score_above_zero():
    r = pd.DataFrame({"a": [0.0] * 51 + [-0.1]})
    assert B.skew_score(r).iloc[-1, 0] > 0


def test_6_opposite_positions_cancel():
    n = B.net([frame({"a": 3.0}), frame({"a": -2.0})]) * 2
    assert B.gross(n).iloc[0] == pytest.approx(1)


def test_7_reports_are_used_28_days_late():
    d = pd.DatetimeIndex(["2020-03-03", "2020-03-04"])
    assert B.usable(d, pd.Timestamp("2020-03-31")).tolist() == [True, False]
    days = pd.date_range("2000-01-04", periods=60, freq="7D")
    x = pd.DataFrame({"a": 1.0}, index=days)
    x[days > pd.Timestamp("2000-12-31") - B.LATE] = 99.0
    s = B.hedger_score(x, [pd.Timestamp("2000-12-31")])
    assert s.iloc[0, 0] == pytest.approx(1.0)


def test_9_gross_positions():
    w = pd.DataFrame({"a": [0.6, -1.0, 0.5], "b": [-0.6, 0.8, 1.0]})
    assert B.gross(w).tolist() == pytest.approx([1.2, 1.8, 1.5])
    assert B.gross(w).mean() == pytest.approx(1.5) and B.gross(w).mean() <= 1.5


@pytest.mark.parametrize(
    "root, old", [("ZC", "002601"), ("ZS", "005601"), ("ZW", "001601"), ("HE", "054641"), ("RB", "111652")]
)  # fmt: skip
def test_five_markets_join_their_old_code(root, old):
    assert S.OLD_CODES[root] == old


def test_a_join_takes_the_larger_open_interest_and_keeps_every_day():
    d = pd.to_datetime(["1997-12-30", "1998-01-06", "1998-01-06", "1998-01-13"])
    r = pd.DataFrame({"day": d, "open_interest": [9, 9, 2, 9], "short": [60, 60, 0, 70], "long": [40, 40, 10, 30]})  # fmt: skip
    assert B.join_codes(r).tolist() == pytest.approx([0.2, 0.2, 0.4])


def test_fixed_share():
    ids = [str(i) for i in range(12)]
    same = pd.DataFrame([range(12)] * 24, columns=ids, index=M[:24])
    assert B.fixed_share(same) == pytest.approx(1)
    turn = pd.DataFrame([[(i + k) % 12 for i in range(12)] for k in range(24)], columns=ids, index=M[:24])  # fmt: skip
    assert B.fixed_share(turn) == pytest.approx(0, abs=1e-12)


def test_risk_and_whole_contracts():
    cov = pd.DataFrame(np.diag([0.04, 0.04]), index=["a", "b"], columns=["a", "b"])
    w = B.to_risk(pd.Series({"a": 1.0, "b": -1.0}), cov)
    assert w.tolist() == pytest.approx([0.35355, -0.35355], abs=1e-5)
    # 0.354 of 100,000 dollars is 35,355; a contract of 50,000 rounds to 1, one of 100,000 to none
    price, size = pd.Series({"a": 50.0, "b": 100.0}), {"a": 1000, "b": 1000}
    assert B.whole(w, price, size, 1e5).tolist() == pytest.approx([0.5, 0.0])


def test_the_small_contract_is_a_tenth_or_a_fifth():
    full, small = S.sizes()
    assert small["SI"] == full["SI"] / 5 and small["CL"] == full["CL"] / 10
    assert small["HE"] == full["HE"] and len(full) == 19
    assert sum(small[r] < full[r] for r in full) == 10
