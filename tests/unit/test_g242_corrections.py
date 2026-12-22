"""G242 corrections (2026-12-22): one window costs two one-way trades, and the third Friday is the third Friday."""

import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]


def load(path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod  # a dataclass in the script looks its module up here
    spec.loader.exec_module(mod)
    return mod


def test_one_window_is_two_one_way_trades():
    curves = load("scripts/g242_curves.py", "g242_curves")
    idx = pd.date_range("2024-01-01", periods=8, freq="B")
    hold = pd.DataFrame({"A": [0, 0, 1, 1, 1, 0, 0, 0.0]}, index=idx)
    t = curves.one_way_trades(hold)
    assert t["A"].tolist() == [0, 0, 1, 0, 1, 0, 0, 0]
    assert t.sum().sum() == 2


def test_a_one_row_window_is_an_entry_and_an_exit_on_the_same_row():
    curves = load("scripts/g242_curves.py", "g242_curves2")
    hold = pd.DataFrame(
        {"A": [0, 1, 0, 0.0]}, index=pd.date_range("2024-01-01", periods=4, freq="B")
    )
    assert curves.one_way_trades(hold)["A"].tolist() == [0, 2, 0, 0]


def test_two_windows_are_four_trades_and_a_window_at_the_edges_is_closed():
    curves = load("scripts/g242_curves.py", "g242_curves3")
    hold = pd.DataFrame(
        {"A": [1, 1, 0, 1, 0, 1.0]},
        index=pd.date_range("2024-01-01", periods=6, freq="B"),
    )
    assert curves.one_way_trades(hold).sum().sum() == 6


def test_expiration_is_the_third_friday_in_every_month_2000_to_2025():
    checks = load(
        "knowledge/studies/2026-12-07_eda_idea076_option_expiry_week/checks.py",
        "idea076_checks",
    )
    sessions = pd.bdate_range(
        "1999-12-01", "2025-12-31"
    )  # every weekday is a session here
    got = checks.expirations(sessions).set_index("month")["E"]
    want = pd.date_range("2000-01-01", "2025-09-30", freq="WOM-3FRI")
    assert len(want) == 309
    for d in want:
        assert got[str(d.to_period("M"))] == d, d
    assert got["2000-09"] == pd.Timestamp("2000-09-15")  # the old code gave 2000-09-22
