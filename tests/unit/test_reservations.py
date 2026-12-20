"""Reserved windows (G175): a new study's declared reads may not overlap a reservation without an exception."""

import copy
import datetime as dt

import pytest
import yaml

from knowledge.shared import reservations as rv
from knowledge.shared import study_registry as reg

FRED = "fred/macro/global/native"
FRENCH = "ken_french/factors/us/native"
PST = "pysystemtrade/futures_chain/pst/native"

# The register's first entry in short, kept here so releasing the real one does not change these tests.
G127 = {
    "id": "RES-001",
    "goal": "G127",
    "purpose": "the base book's one run",
    "reserved_by": "lead",
    "reserved_on": "2026-12-13",
    "from": "1970-01-01",
    "to": "1992-12-31",
    "until": "the run has written its result",
    "status": "active",
    "markets": {
        "us_stocks": {FRENCH: ["Mkt-RF"]},
        "us_treasury_yields": {FRED: ["DGS2", "DGS5", "DGS10"]},
        "commodity_futures": {PST: ["CORN", "GOLD"]},
    },
    "exceptions": [],
}
NEW = "2026-12-21_toy"


def _fred(series, start):
    return {"name": "FRED", "dataset": FRED, "series": series, "read_from": start}


def _french(start):
    return {"name": "F", "dataset": FRENCH, "series": ["Mkt-RF"], "read_from": start}


def _study(*inputs, cutoff="2021-12-31", **extra):
    return {"data_cutoff": cutoff, "inputs": list(inputs), **extra}


INSURANCE = (_fred(["DGS10", "DGS5", "DTB3"], "1962-01-02"), _french("1963-07-01"))
# The eight studies of December 2026 that read the reserved years, with the series and first years their own first
# commits state. Seven committed the plan before any result.
PLANNED_FIRST = {
    "eda_curve-steepener": (
        _fred(["DGS2", "DGS5", "DGS10", "DTB3", "DFF"], "1976-06-01"),
    ),
    "eda_duration-direction": (
        _fred(["DGS10", "DGS2", "DTB3", "DFF", "CPIAUCSL"], "1962-01-02"),
    ),
    "steepener-window-scan": (
        _fred(["DGS2", "DGS5", "DGS10", "DTB3", "DFF"], "1976-06-01"),
    ),
    "eda_duration-insurance": INSURANCE,
    "sandbox_bond-state": INSURANCE,
    "sandbox_triple-barrier-insurance": INSURANCE,
    "eda_inflation-state-insurance": INSURANCE,
}


@pytest.mark.parametrize("name", sorted(PLANNED_FIRST))
def test_replay_stops_the_seven_plans(name):
    study = _study(*PLANNED_FIRST[name])
    errors = rv.check_study(f"2026-12-21_{name}", study, [G127])
    assert len(errors) == len(study["inputs"])
    for e in errors:
        assert "RES-001" in e and "G127" in e and "ask the research lead" in e
    assert "DGS10" in errors[0] and "to 1992-12-31" in errors[0]


def test_replay_cannot_save_the_study_that_commits_with_results():
    """sandbox_daily-insurance: no study.yaml existed until its results did, so the refusal comes after the read."""
    before_first_commit = _study()  # nothing declared, nothing to refuse
    assert rv.check_study("2026-12-21_daily", before_first_commit, [G127]) == []
    assert rv.check_study("2026-12-21_daily", _study(*INSURANCE), [G127])


def test_an_understated_start_passes():
    """The other limit: the check reads the declaration, not the code."""
    assert rv.check_study(NEW, _study(_fred(["DGS10"], "1993-01-01")), [G127]) == []


def test_a_study_dated_before_the_rule_is_left_alone():
    undeclared = {"name": "FRED", "dataset": FRED}
    for study in (_study(undeclared), _study(*INSURANCE)):
        assert rv.check_study("2026-12-19_toy", study, [G127]) == []
    assert rv.check_study("2026-12-20_toy", _study(undeclared), [G127])


def _with_exception(**kw):
    res = copy.deepcopy(G127)
    res["exceptions"] = [
        {
            "id": "EXC-001",
            "study": NEW,
            "date": "2026-12-21",
            "reason": "the lead's reason",
            "from": "1970-01-01",
            "to": "1992-12-31",
            **kw,
        }
    ]
    return [res]


def test_an_exception_lets_its_study_through():
    study = _study(*INSURANCE, reservation_exception="EXC-001")
    assert rv.check_study(NEW, study, _with_exception()) == []
    # listed but not cited, cited but unknown, given to another study, too short
    assert rv.check_study(NEW, _study(*INSURANCE), _with_exception())
    assert "not in RESERVATIONS.yaml" in rv.check_study(NEW, study, [G127])[0]
    other = rv.check_study(NEW, study, _with_exception(study="2026-12-21_other"))
    assert "was given to 2026-12-21_other" in other[0] and len(other) == 3
    assert rv.check_study(NEW, study, _with_exception(to="1980-12-31"))


@pytest.mark.parametrize(
    "inp, cutoff, refused",
    [
        (_fred(["DTB3", "CPIAUCSL"], "1954-01-04"), "2021-12-31", False),  # not held
        (_fred(["dgs10"], "1992-12-31"), "2021-12-31", True),  # last day, other case
        (_fred(["DGS10"], "1962-01-02"), "1969-12-31", False),  # ends before
        ({**_fred(["DGS10"], "1962-01-02"), "read_to": "1969-12-31"}, "2021-12-31", False),
        (_fred("all", "1990-01-01"), "2021-12-31", True),
        ({"name": "x", "dataset": "yfinance/bars/etf_us/1d", "series": "all", "read_from": "1990-01-01"}, "2021-12-31", False),
        # a file outside the lake is matched by its codes
        ({"name": "saved curves", "source": "another study", "series": ["Mkt-RF"], "read_from": "1963-07-01"}, "2021-12-31", True),
        ({"name": "papers", "source": "reading_list.md", "read_from": "none"}, "2021-12-31", False),
    ],
)  # fmt: skip
def test_overlap_rules(inp, cutoff, refused):
    assert bool(rv.check_study(NEW, _study(inp, cutoff=cutoff), [G127])) is refused


def test_a_released_window_is_open():
    res = {**G127, "status": "released", "released_on": "2027-01-10"}
    assert rv.check_study(NEW, _study(*INSURANCE), [res]) == []


@pytest.mark.parametrize(
    "inp, needle",
    [
        ({"name": "x", "dataset": FRED, "series": ["DGS10"]}, "`read_from` must be"),
        ({**_fred(["DGS10"], "none")}, "`read_from` must be"),
        ({"name": "x", "dataset": FRED, "read_from": "1993-01-01"}, "`series` must"),
        (_fred(["10-year yield"], "1993-01-01"), "`series` must"),
        (_fred([], "1993-01-01"), "`series` must"),
        ({"name": "x", "source": "web", "series": "all", "read_from": "1993-01-01"}, "`series` must"),
        ({**_fred(["DTB3"], "1993-01-01"), "read_to": "2024-01-01"}, "after data_cutoff"),
        ({**_fred(["DTB3"], "1993-01-01"), "read_to": "1992-01-01"}, "before `read_from`"),
    ],
)  # fmt: skip
def test_declaration_errors(inp, needle):
    errors = rv.check_study(NEW, _study(inp), [G127])
    assert any(needle in e for e in errors), errors


@pytest.mark.parametrize(
    "change, needle",
    [
        ({"id": "R1"}, "not RES-NNN"),
        ({"to": "1960-01-01"}, "`to` is before"),
        ({"from": "soon"}, "must be dates"),
        ({"status": "open"}, "not active or released"),
        ({"status": "released"}, "needs `released_on`"),
        ({"markets": {"us_stocks": {}}}, "names no dataset"),
        ({"markets": {"us_stocks": {FRENCH: "Mkt-RF"}}}, "needs a list of series"),
        ({"extra": 1}, "unknown key"),
        ({"exceptions": [{"id": "EXC-001"}]}, "an exception needs exactly"),
    ],
)
def test_a_broken_register_entry_is_reported(tmp_path, change, needle):
    path = tmp_path / rv.REGISTER
    path.write_text(yaml.safe_dump({"reservations": [{**G127, **change}]}))
    good, errors = rv.load(path)
    assert good == [] and any(needle in e for e in errors), errors


def test_a_missing_or_unreadable_register_is_an_error(tmp_path):
    path = tmp_path / rv.REGISTER
    assert "missing" in rv.load(path)[1][0]
    path.write_text("reservations: [")
    assert "not valid YAML" in rv.load(path)[1][0]


def test_the_real_register_is_valid():
    good, errors = rv.load(reg.STUDIES / rv.REGISTER)
    assert errors == []
    assert {r["id"] for r in good} >= {"RES-001", "RES-002", "RES-003", "RES-004"}
    assert rv.datasets(good) <= set(reg.ledger_state())


def test_the_registry_check_refuses_an_overlap(tmp_path):
    """End to end: the command pre-commit runs reports it, and an old folder beside it stays clean."""
    (tmp_path / rv.REGISTER).write_text(yaml.safe_dump({"reservations": [G127]}))
    for day in ("2026-12-19", "2026-12-21"):
        folder = tmp_path / f"{day}_toy"
        folder.mkdir()
        entry = {
            "id": folder.name,
            "date": day,
            "title": "Toy",
            "question": "?",
            "status": "active",
            "data_cutoff": "2021-12-31",
            "inputs": [{**_fred(["DGS10"], "1962-01-02"), "check": "unverified"}],
            "report": None,
            "ideas": [],
            "verdict": "",
            "next_step": "none",
        }
        (folder / "study.yaml").write_text(yaml.safe_dump(entry))
    reg.write_index(tmp_path)
    state = {FRED: {}}
    errors = reg.check_all(tmp_path, links={}, state=state).errors
    assert len(errors) == 1 and errors[0].startswith("2026-12-21_toy/study.yaml")
    assert "RES-001" in errors[0]


def test_a_new_eda_folder_is_refused_until_its_reads_are_declared(tmp_path):
    from knowledge.shared.eda.scaffold import new_eda

    folder = new_eda("IDEA-070", "x", root=tmp_path, date=dt.date(2026, 12, 21))
    study = yaml.safe_load((folder / "study.yaml").read_text())
    errors = rv.check_study(folder.name, study, [G127])
    assert any("`read_from`" in e for e in errors)
    assert any("`series`" in e for e in errors)
