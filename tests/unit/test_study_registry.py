"""Study registry (KNOW-4): study.yaml schema, embargo, ledger inputs, IDEAS links, INDEX sync."""

from pathlib import Path

import pytest
import yaml

from knowledge.shared import study_registry as reg

SID = "2025-01-10_toy_study"
LEDGER = [
    {
        "dataset": "yfinance/bars/etf_us/1d",
        "date": "2026-10-01",
        "kind": "ingest",
        "summary": "x",
    },
    {
        "dataset": "yfinance/bars/etf_us/1d",
        "date": "2026-10-02",
        "kind": "signoff",
        "status": "WARN",
        "summary": "x",
    },
    {
        "dataset": "fred/macro/global/native",
        "date": "2026-10-01",
        "kind": "ingest",
        "summary": "x",
    },
    {
        "dataset": "fred/macro/global/native",
        "date": "2026-10-03",
        "kind": "issue",
        "id": "FRED-KI-1",
        "summary": "x",
    },
    {
        "dataset": "bad/dataset",
        "date": "2026-10-04",
        "kind": "signoff",
        "status": "FAIL",
        "summary": "x",
    },
]


def _entry(**overrides):
    d = {
        "id": SID,
        "date": "2025-01-10",
        "title": "Toy study",
        "question": "Does x predict y?",
        "status": "complete",
        "data_cutoff": "2025-03-25",
        "inputs": [
            {
                "name": "ETFs",
                "dataset": "yfinance/bars/etf_us/1d",
                "check": "signed-off",
            },
            {"name": "VIX", "source": "yfinance live", "check": "unverified"},
        ],
        "report": "report/index.html",
        "ideas": ["IDEA-001"],
        "verdict": "No.",
        "next_step": "none",
    }
    d.update(overrides)
    return d


def _write(root: Path, entry: dict, name: str = SID) -> Path:
    folder = root / name
    (folder / "report").mkdir(parents=True, exist_ok=True)
    (folder / "report" / "index.html").write_text("<html></html>")
    (folder / "study.yaml").write_text(yaml.safe_dump(entry, sort_keys=False))
    return folder


@pytest.fixture
def root(tmp_path):
    r = tmp_path / "studies"
    r.mkdir()
    return r


LINKS = {"IDEA-001": {SID}, "IDEA-002": set()}


def _errors(root, entry, links=LINKS):
    _write(root, entry)
    study = reg.load(root / SID)
    return reg.validate(study, links, reg.ledger_state(LEDGER))


def test_valid_entry_passes_and_index_roundtrip(root):
    _write(root, _entry())
    (root / "_legacy").mkdir()  # not a study
    reg.write_index(root)
    r = reg.check_all(root, links=LINKS, state=reg.ledger_state(LEDGER))
    assert r.errors == [] and r.warnings == []
    index = (root / "INDEX.md").read_text()
    assert "[Toy study](2025-01-10_toy_study/)" in index
    assert "[IDEA-001](../reports/IDEAS.md#idea-001)" in index
    assert "lake `yfinance/bars/etf_us/1d`" in index


def test_index_out_of_sync_and_missing_yaml_fail(root):
    _write(root, _entry())
    (root / "2025-02-01_no_yaml").mkdir()
    r = reg.check_all(root, links=LINKS, state=reg.ledger_state(LEDGER))
    assert any("no study.yaml" in e for e in r.errors)
    assert any("INDEX.md is out of sync" in e for e in r.errors)


@pytest.mark.parametrize(
    "overrides, needle",
    [
        ({"id": "other"}, "≠ folder name"),
        ({"date": "2025-01-11"}, "≠ folder date"),
        ({"status": "done"}, "status `done`"),
        ({"verdict": ""}, "needs a `verdict`"),
        ({"status": "active", "next_step": ""}, "`next_step` is empty"),
        ({"data_cutoff": "2026-01-01"}, "after the exploratory cutoff"),
        ({"data_cutoff": "soon"}, "is not a date"),
        ({"report": "missing.html"}, "does not exist"),
        ({"ideas": ["IDEA-999"]}, "not in knowledge/reports/IDEAS.md"),
        ({"ideas": ["IDEA-002"]}, "does not link to ../studies/"),
        ({"ideas": []}, "IDEA-001 links to this study"),
        ({"ideas": ["idea-1", "IDEA-001"]}, "not an IDEA-NNN id"),
        ({"surprise": 1}, "unknown key `surprise`"),
        ({"inputs": []}, "non-empty list"),
    ],
)
def test_schema_errors(root, overrides, needle):
    r = _errors(root, _entry(**overrides))
    assert any(needle in e for e in r.errors), r.errors


def test_missing_required_key(root):
    entry = _entry()
    del entry["question"]
    assert any("missing `question`" in e for e in _errors(root, entry).errors)


def test_cutoff_override_allows_late_data(root):
    r = _errors(
        root, _entry(data_cutoff="2026-06-23", cutoff_override="pre-embargo bench")
    )
    assert r.errors == []


@pytest.mark.parametrize(
    "inp, needle",
    [
        (
            {"name": "x", "dataset": "nope/ds", "check": "signed-off"},
            "not in the data ledger",
        ),
        (
            {"name": "x", "dataset": "fred/macro/global/native", "check": "signed-off"},
            "has no sign-off",
        ),
        (
            {"name": "x", "dataset": "fred/macro/global/native", "check": "verified"},
            "has no verification",
        ),
        (
            {"name": "x", "source": "web", "check": "signed-off"},
            "only a lake `dataset`",
        ),
        ({"name": "x", "source": "web", "check": "eyeballed"}, "check `eyeballed`"),
        (
            {
                "name": "x",
                "source": "web",
                "dataset": "fred/macro/global/native",
                "check": "unverified",
            },
            "exactly one of",
        ),
        ({"source": "web", "check": "unverified"}, "missing `name`"),
        (
            {"name": "x", "source": "web", "check": "unverified", "url": "u"},
            "unknown key `url`",
        ),
    ],
)
def test_input_errors(root, inp, needle):
    r = _errors(root, _entry(inputs=[inp]))
    assert any(needle in e for e in r.errors), r.errors


def test_failed_signoff_warns(root):
    r = _errors(
        root,
        _entry(inputs=[{"name": "x", "dataset": "bad/dataset", "check": "signed-off"}]),
    )
    assert r.errors == [] and any("FAIL" in w for w in r.warnings)


def test_ledger_status_and_open_issues():
    state = reg.ledger_state(
        LEDGER
        + [
            {
                "dataset": "fred/macro/global/native",
                "date": "2026-10-05",
                "kind": "resolve",
                "id": "FRED-KI-1",
                "summary": "x",
            }
        ]
    )
    assert (
        reg.ledger_status("yfinance/bars/etf_us/1d", state)
        == "signed off WARN 2026-10-02"
    )
    assert (
        reg.ledger_status("fred/macro/global/native", state)
        == "ingested 2026-10-01, not verified"
    )
    assert "open issues FRED-KI-1" in reg.ledger_status(
        "fred/macro/global/native", reg.ledger_state(LEDGER)
    )
    assert reg.ledger_status("nope", state) == "not in the data ledger"


def test_ideas_link_to_missing_study_folder(root):
    _write(root, _entry())
    reg.write_index(root)
    r = reg.check_all(
        root,
        links={**LINKS, "IDEA-002": {"2024-01-01_gone"}},
        state=reg.ledger_state(LEDGER),
    )
    assert any("2024-01-01_gone" in e for e in r.errors)


def test_cutoff_matches_dashboard_writer():
    from knowledge.shared.study_dashboard.writer import EXPLORATORY_CUTOFF

    assert reg.EXPLORATORY_CUTOFF == EXPLORATORY_CUTOFF.date()


def test_repo_registry_is_clean():
    """The real knowledge/studies/ passes — same as the pre-commit hook."""
    r = reg.check_all()
    assert r.errors == [], r.errors


def test_cli(capsys):
    assert reg.main(["list"]) == 0
    assert "2026-10-18_vix_cross_asset" in capsys.readouterr().out
    assert reg.main(["show", "2026-10-18_vix_cross_asset"]) == 0
    assert "ledger now:" in capsys.readouterr().out
    assert reg.main(["show", "nope"]) == 1
    assert reg.main(["check"]) == 0


def test_literature_kind_needs_reading_list(root):
    entry = _entry(kind="literature")
    errs = _errors(root, entry).errors
    assert any("reading_list.md" in e for e in errs)
    (root / SID / "reading_list.md").write_text("# Reading list\n")
    study = reg.load(root / SID)
    assert reg.validate(study, LINKS, reg.ledger_state(LEDGER)).errors == []


def test_unknown_kind_fails(root):
    assert any("not in" in e for e in _errors(root, _entry(kind="essay")).errors)


@pytest.mark.parametrize(
    "day, files, status, refused",
    [
        ("2026-12-23", ["exploration_plan.md"], "complete", True),
        ("2026-12-23", ["exploration_plan.md", "findings.yaml"], "active", True),
        ("2026-12-23", ["exploration_plan.md", "explore_cells.py"], "complete", True),
        (
            "2026-12-23",
            ["exploration_plan.md", "explore_cells.py", "eda.ipynb"],
            "complete",
            False,
        ),
        ("2026-12-23", ["exploration_plan.md"], "active", False),  # no results yet
        (
            "2026-12-23",
            ["eda_plan.md"],
            "complete",
            False,
        ),  # a card's study has its own rules
        ("2026-12-22", ["exploration_plan.md"], "complete", False),
    ],
)
def test_a_market_exploration_leaves_a_notebook(tmp_path, day, files, status, refused):
    folder = tmp_path / f"{day}_exploration_x"
    folder.mkdir()
    for name in files:
        (folder / name).write_text("x\n")
    got = reg._notebook_errors(folder, status)
    assert bool(got) == refused, got
