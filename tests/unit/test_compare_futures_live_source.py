"""scripts/compare_futures_live_source.py (RF-TEAM G9): candidate source vs signed chain."""

import importlib.util
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "compare_futures_live_source",
    ROOT / "scripts" / "compare_futures_live_source.py",
)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

pytestmark = pytest.mark.unit

SESSIONS = pd.to_datetime(["2026-08-17", "2026-08-18", "2026-08-19"])


def _target():
    """CL front leg that changes contract on the second session."""
    return pd.DataFrame(
        {
            "session_date": SESSIONS,
            "root": "CL",
            "contract": ["CLU2026", "CLV2026", "CLV2026"],
            "leg": "front",
            "settle": [90.00, 89.50, 89.80],
            "serial": False,
            "roll": [False, True, False],
        }
    )


def _candidate(settles):
    frame = _target()[mod.KEYS].copy()
    frame["settle"] = settles
    return frame


def test_identical_candidate_agrees_everywhere():
    leg = mod.compare(_target(), _candidate([90.00, 89.50, 89.80]), {"CL": 0.01})[
        "legs"
    ][0]
    assert (leg["present"], leg["agree"], leg["match_rate"]) == (3, 3, 1.0)
    assert leg["max_abs_diff_ticks"] == 0.0
    assert (leg["roll_sessions"], leg["roll_sessions_agree"]) == (1, 1)
    assert leg["missing_sessions"] == []


def test_difference_in_ticks_and_missing_session_are_reported():
    candidate = _candidate([90.00, 89.47, 89.80]).drop(index=2)
    leg = mod.compare(_target(), candidate, {"CL": 0.01})["legs"][0]
    assert (leg["present"], leg["agree"]) == (2, 1)
    assert leg["match_rate"] == 0.5
    assert leg["max_abs_diff_ticks"] == 3.0
    assert leg["roll_sessions_agree"] == 0
    assert leg["missing_sessions"] == ["2026-08-19"]


def test_wrong_units_show_in_the_ratio():
    leg = mod.compare(_target(), _candidate([9000, 8950, 8980]), {"CL": 0.01})["legs"][
        0
    ]
    assert leg["agree"] == 0
    assert leg["median_ratio"] == 100.0


def test_candidate_session_the_chain_lacks_is_listed():
    candidate = _candidate([90.00, 89.50, 89.80])
    later = candidate.copy()
    later.loc[len(later)] = [pd.Timestamp("2026-08-22"), "CL", "CLV2026", 89.5]
    # Outside the target window: ignored. Inside it: listed.
    assert mod.compare(_target(), later, {"CL": 0.01})["extra_candidate_sessions"] == {}
    target = _target().drop(index=1)
    extra = mod.compare(target, candidate, {"CL": 0.01})["extra_candidate_sessions"]
    assert extra == {"CL": ["2026-08-18"]}


def test_duplicate_candidate_rows_are_refused():
    candidate = _candidate([90.00, 89.50, 89.80])
    doubled = pd.concat([candidate, candidate.iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="two rows"):
        mod.compare(_target(), doubled, {"CL": 0.01})


def test_candidate_without_the_columns_is_refused(tmp_path):
    path = tmp_path / "candidate.csv"
    path.write_text("date,settle\n2026-08-17,90\n")
    with pytest.raises(ValueError, match="session_date, root, contract"):
        mod.read_candidate(path)


def test_target_rows_marks_leg_changes_and_serial_months():
    curve = pd.DataFrame(
        {
            "reference_date": SESSIONS,
            "front": ["SIU2026", "SIZ2026", "SIZ2026"],
            # SIV is a listed serial month: silver's active months exclude October.
            "next": ["SIZ2026", None, "SIV2026"],
        },
        index=SESSIONS,
    )
    prices = pd.DataFrame(
        {
            "date": SESSIONS.repeat(3),
            "reference_date": SESSIONS.repeat(3),
            "raw_symbol": ["SIU6", "SIZ6", "SIV6"] * 3,
            "expiration": pd.to_datetime(
                ["2026-09-28", "2026-12-29", "2026-10-28"] * 3, utc=True
            ),
            "settle": range(9),
        }
    )
    rows = mod.target_rows("SI", curve, prices, "2026-08-18", "2026-08-19")
    front = rows[rows["leg"] == "front"]
    assert list(front["contract"]) == ["SIZ2026", "SIZ2026"]
    # The change is seen against the session before the window.
    assert list(front["roll"]) == [True, False]
    assert list(front["settle"]) == [4, 7]
    nxt = rows[rows["leg"] == "next"]
    assert list(nxt["session_date"]) == [SESSIONS[2]]
    assert list(nxt["serial"]) == [True]
    # A change across a session without a next leg is still a change.
    assert list(nxt["roll"]) == [True]


@pytest.mark.parametrize("argv", [[], ["candidate.csv", "--targets-only"]])
def test_cli_needs_exactly_one_mode(argv):
    with pytest.raises(SystemExit) as exc:
        mod.main(argv)
    assert exc.value.code == 2
