"""The causes file of the G311 rerun and its gate counter (committed files only, no ledger, no lake)."""

import copy
import importlib.util
import json
from pathlib import Path

import pytest

FOLDER = Path(__file__).resolve().parents[2] / "knowledge/studies/2026-12-27_rerun_all"


def _module(name):
    spec = importlib.util.spec_from_file_location(f"g311_{name}", FOLDER / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def loader():
    return _module("load_causes")


@pytest.mark.unit
def test_every_test_of_the_run_is_listed_once(loader):
    d = loader.load()
    listed = [t for part in d["came_back"].values() for t in part]
    assert len(listed) + len(d["causes"]) == 37
    assert loader.VENDOR <= set(listed)


@pytest.mark.unit
def test_a_number_of_a_licensed_test_is_refused(loader):
    d = loader.load()
    bad = copy.deepcopy(d)
    row = dict(bad["causes"][0], test="policy_path_zq_idea050", moved="net 0.1")
    bad["causes"][0] = row
    found = loader.problems(bad, d["counts"])
    assert any("licensed prices" in p for p in found)


@pytest.mark.unit
def test_the_counter_sets_refused_tests_apart():
    def row(test, status, failed, vendor=False):
        now = {"status": status, "failed_gates": failed}
        return {
            "test": test,
            "kind": "screen",
            "vendor": vendor,
            "columns": {"now": now},
        }

    rows = [
        row("a", "ok", []),
        row("b", "ok", ["fdr"]),
        row("c", "ok", ["fdr", "half_life"]),
        row("d", "refused", None),
        row("e", "ok", ["half_life"], vendor=True),
    ]
    got = _module("count").count(rows, "screen")
    assert (got["tests"], got["judged"], got["all_gates_pass"]) == (5, 4, 1)
    assert got["refused_before_the_test"] == ["d"]
    # the licensed one is in no count by gate, so that none can be got by subtraction
    assert got["counted_by_gate"] == 3
    assert got["fail_each_gate"] == {"fdr": 2, "half_life": 1}
    assert got["fail_exactly_one"] == 1
    assert got["fail_exactly_one_named"] == {"b": "fdr"}


@pytest.mark.unit
def test_the_short_books_are_counted_apart_from_the_gates():
    def row(kind, held):
        return {"kind": kind, "not_a_gate_etfs_held_short": held}

    rows = [row("screen", 3), row("screen", 0), row("condition", 0), row("review", 5)]
    got = _module("count").held_short(rows)
    assert got["screen"] == {"tests": 2, "with_an_etf_short": 1}
    assert got["screen_and_condition"] == {"tests": 3, "with_an_etf_short": 1}
    with pytest.raises(ValueError):
        _module("count").held_short([row("screen", None)])


@pytest.mark.unit
def test_the_june_steps_are_the_programs_numbers(loader):
    """The steps the page tells are rounded from june_steps.json, which june_steps.py writes with the repo's engine."""
    facts = loader.load()["page_numbers"]["611aceeb"]
    saved = json.loads((FOLDER / "june_steps.json").read_text(encoding="utf-8"))
    longer = saved["longer_history"]
    assert facts["steps"] == pytest.approx(
        [s["net_sharpe"] for s in saved["steps"]], abs=0.00055
    )
    assert facts["before_history_was"] == pytest.approx(
        longer["before"]["net_sharpe"], abs=0.0055
    )
    assert int(longer["from"][:4]) == facts["history_from"]
    assert int(longer["before"]["to"][:4]) == facts["history_was"] - 1
    # the added years do not change the years of the record
    assert longer["since"]["net_sharpe"] == saved["steps"][1]["net_sharpe"]
