"""The charter check (G180, DX157) passes the draft and catches each planted fault."""

import importlib.util
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "check_methodology", ROOT / "scripts/check_methodology.py"
)
cm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cm)

CONFIG = yaml.safe_load(cm.CONFIG.read_text(encoding="utf-8"))
PRINCIPLE = "**P1. Say who pays.**\n*Why:* A reason.\n*Case:* IDEA-097 read 0.93.\n"
TERM = "- **GL-1 Look.** A read [cfg: gates]. *Example:* Rows 59 to 61. *(DX42 · check: the EDA check · open: O1)*"
RULE = "- **ID-1** Say why it should pay. *(DX16 · check: `scripts/check_strategy_thesis.py`)*"
BARE = "- **ID-2** Look for evidence against it. *(no decision row · **no check**)*"
SMALL = {
    "words": 200,
    "line_words": 40,
    "principles": 1,
    "definitions": 1,
    "stage_lines": 2,
    "lines_without_check": 1,
}


def page(*rules, principle=PRINCIPLE, term=TERM):
    return (
        f"# T\n\n## Principles\n\n{principle}\n## Glossary\n\n{term}\n\n## Idea (ID)\n\n"
        + "\n".join(rules)
        + "\n"
    )


def run(*rules, limits=None, **parts):
    return cm.check(page(*rules, **parts), CONFIG, limits={**SMALL, **(limits or {})})


def test_the_draft_charter_passes():
    assert cm.check(cm.CHARTER.read_text(encoding="utf-8"), CONFIG) == []


def test_a_good_page_passes():
    assert run(RULE, BARE) == []


@pytest.mark.parametrize(
    "line, words",
    [
        ("- **ID-3** No source or check.", "not a line with id"),
        ("Just a sentence on a stage page.", "not a line with id"),
        ("- **ID-3** Text. *(someone said so · **no check**)*", "source is neither"),
        ("- **ID-3** Text. *(DX1 · maybe)*", "names no check"),
        ("- **ED-3** Text. *(DX1 · check: x)*", "page of stage ID"),
        ("- **ID-1** Text. *(DX1 · check: x)*", "used twice"),
        ("- **ID-3** At least 10% chance. *(DX1 · check: x)*", "a number in the text"),
        (
            "- **ID-3** Text [cfg: gates.no_such_gate]. *(DX1 · check: x)*",
            "no such key",
        ),
        (
            "- **ID-3** Text [cfg: gates; gates.nothing]. *(DX1 · check: x)*",
            "no such key",
        ),
        ("- **ID-3** Text. *(DX1 · check: `scripts/no_such_file.py`)*", "no such path"),
        (
            "- **ID-3** Text. *(DX1 · check: `python -m alpha_research.no_such_module check`)*",
            "no such module",
        ),
        ("- **ID-3** Proposed: something new. *(DX1 · check: x)*", "a proposal needs"),
    ],
)
def test_a_faulty_stage_line_is_refused(line, words):
    problems = run(RULE, line)
    assert len(problems) == 1 and words in problems[0]


def test_a_proposal_that_says_what_holds_today_passes():
    line = "- **ID-3** In force today: this. Proposed: that. Waiting for the owner. *(DX1 · **no check** · open: O5)*"
    assert run(line) == []


def test_names_pointers_and_modules_may_hold_digits():
    good = "- **ID-3** From IDEA-063 on, beat a 60/40 as P6 says [cfg: gate_rules.review.sets]. *(DX26 · check: `python -m alpha_research.lineage check`)*"
    assert run(RULE, good) == []


@pytest.mark.parametrize(
    "parts, words",
    [
        (
            {"principle": "**P1. Pass at 10%.**\n*Why:* A reason.\n*Case:* One.\n"},
            "a number in the principle",
        ),
        ({"principle": "**P1. Say who pays.**\n*Case:* One.\n"}, "needs a *Why:* line"),
        ({"term": TERM.replace("A read", "At most 3 reads")}, "a number in the text"),
    ],
)
def test_a_faulty_principle_or_definition_is_refused(parts, words):
    problems = run(RULE, **parts)
    assert len(problems) == 1 and words in problems[0]


def test_a_definition_needs_an_example():
    problems = run(
        RULE, term="- **GL-1 Look.** A read with no example. *(DX42 · **no check**)*"
    )
    assert "not a line with id" in problems[0] and problems[1] == "no definitions found"


def test_a_new_rule_must_replace_an_old_one():
    third = "- **ID-3** One more rule. *(DX1 · check: x)*"
    assert any(p.startswith("stage lines: 3, limit 2") for p in run(RULE, BARE, third))
    assert run(RULE, third) == []


def test_lines_without_a_check_are_capped():
    second = "- **ID-3** One more. *(DX1 · **no check**)*"
    assert any(
        p.startswith("lines without check: 2, limit 1") for p in run(BARE, second)
    )


def test_a_second_principle_or_definition_is_over_the_limit():
    two = PRINCIPLE + "\n" + PRINCIPLE.replace("P1", "P2")
    assert any(p.startswith("principles: 2") for p in run(RULE, principle=two))
    assert any(
        p.startswith("definitions: 2")
        for p in run(RULE, term=TERM + "\n" + TERM.replace("GL-1", "GL-2"))
    )


@pytest.mark.parametrize("limit", ["words", "line_words"])
def test_length_limits(limit):
    assert run(RULE, BARE, limits={limit: 5})


def test_chinese_characters_count_as_words():
    assert cm.count_words("先说 who pays") == 4


def test_command_line(tmp_path, capsys):
    assert cm.main([]) == 0
    bad = tmp_path / "bad.md"
    bad.write_text(page("- nothing"), encoding="utf-8")
    assert cm.main([str(bad)]) == 1
    assert "FAIL" in capsys.readouterr().out


# --- the reporting charter (G194, DX166): the same check, its own limits, no definitions


def reporting(text=None, **limits):
    text = text or cm.REPORTING.read_text(encoding="utf-8")
    return cm.check(text, CONFIG, limits={**cm.REPORTING_LIMITS, **limits})


def test_the_reporting_draft_passes():
    assert reporting() == []


def test_a_reporting_page_needs_no_glossary_but_still_needs_principles_and_lines():
    found = reporting("# T\n\n## Principles\n")
    assert found == ["no principles found", "no stage lines found"]


def test_one_more_reporting_line_is_refused():
    text = cm.REPORTING.read_text(encoding="utf-8").replace(
        "## EDA report (EA)",
        "- **OP-11** One more rule. *(DX1 · **no check**)*\n\n## EDA report (EA)",
    )
    found = " | ".join(reporting(text))
    assert "stage lines: 22, limit 21" in found
    assert "lines without check: 12, limit 11" in found


def test_a_reporting_principle_needs_its_case():
    text = cm.REPORTING.read_text(encoding="utf-8").replace(
        "*Case:* The parameter", "The parameter"
    )
    assert any(p.startswith("R1: needs a *Why:* line") for p in reporting(text))


def test_every_inventoried_reporting_rule_has_a_place():
    import csv

    plans, text = ROOT / "docs/plans", cm.REPORTING.read_text(encoding="utf-8")
    rows = {}
    for name in ("inventory", "mapping"):
        path = plans / f"2026-12-21_reporting_{name}.csv"
        with path.open(encoding="utf-8", newline="") as f:
            rows[name] = {r["id"]: r for r in csv.DictReader(f)}
    assert set(rows["inventory"]) == set(rows["mapping"])
    for row in rows["mapping"].values():
        assert row["where"]
        if row["goes_to"] == "line":
            assert f"- **{row['where']}** " in text
        if row["goes_to"] == "dropped":
            assert row["detail"]


def test_the_command_checks_both_charters(capsys):
    assert cm.main([]) == 0
    said = capsys.readouterr().out
    assert "METHODOLOGY.md" in said and "REPORTING.md" in said
