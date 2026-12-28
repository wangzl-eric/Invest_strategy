"""The owner's page of the G311 rerun: what is taken from the result files, and where its numbers come from.

Committed files and made-up results only: no ledger, no lake.
"""

import html
import importlib.util
import json
import re
from pathlib import Path

import pytest

FOLDER = Path(__file__).resolve().parents[2] / "knowledge/studies/2026-12-27_rerun_all"

#: what a row of a test on licensed prices may hold
VENDOR_KEYS = {
    "test",
    "kind",
    "card",
    "date",
    "vendor",
    "from_saved_data",
    "then",
    "again",
    "today",
    "outcome_differs",
    "same_numbers",
}


def _builder():
    spec = importlib.util.spec_from_file_location(
        "g311_build_page", FOLDER / "build_page.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def builder():
    return _builder()


@pytest.fixture(scope="module")
def rows():
    return json.loads((FOLDER / "rows.json").read_text(encoding="utf-8"))["rows"]


@pytest.fixture(scope="module")
def page(builder):
    return builder.build()


def _made_up(vendor):
    """A result as ``rerun-all`` writes it, every number made up."""
    column = {"verdict": "PASS", "gate_verdict": "PASS", "net_sharpe": 1.2345678}
    now = {
        "status": "ok",
        "gates_today": "not all pass",
        "failed_gates": ["baselines"],
        "net_sharpe": 0.7654321,
        "max_drawdown_at_10_vol": -0.3456789,
        "rule_set": 4,
    }
    return {
        "test": "made_up",
        "kind": "screen",
        "idea": ["IDEA-999"],
        "vendor": vendor,
        "clock": "2025-01-31",
        "window": None,
        "recorded_rule_set": 3,
        "differs_from_record": ["a", "b"],
        "for_owner_why": ["now"],
        "columns": {
            "recorded": column,
            "again": dict(column, reason="from raw data"),
            "now": now,
        },
    }


@pytest.mark.unit
def test_a_licensed_test_keeps_words_only(builder):
    row = builder.row_of(_made_up(True), "2026-01-02")
    assert set(row) == VENDOR_KEYS
    assert row["today"] == {"status": "fail"}
    said = json.dumps({k: v for k, v in row.items() if k not in ("card", "date")})
    assert not re.search(r"\d", said)


@pytest.mark.unit
def test_another_test_keeps_its_numbers(builder):
    row = builder.row_of(_made_up(False), "2026-01-02")
    assert row["sharpe"] == {"recorded": 1.234568, "again": 1.234568, "now": 0.765432}
    assert row["today"] == {"status": "fail", "failed_gates": ["baselines"]}
    assert (row["numbers_moved"], row["outcome_differs"]) == (2, True)
    assert row["drawdown"] == {"recorded": None, "again": None, "now": -0.345679}
    assert "comparable" not in row and "primary" not in row


@pytest.mark.unit
def test_the_committed_rows_hold_no_number_of_a_licensed_test(builder, rows):
    licensed = [r for r in rows if r["vendor"]]
    assert {r["test"] for r in licensed} == builder._loader().VENDOR
    for row in licensed:
        assert set(row) <= VENDOR_KEYS
        assert set(row["today"]) == {"status"}


@pytest.mark.unit
def test_the_page_shows_no_number_in_a_licensed_row(page, rows):
    names = {r["card"] for r in rows if r["vendor"]}
    found = [
        tr
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S)
        if any(f"/topic/{card}'" in tr or f'/topic/{card}"' in tr for card in names)
    ]
    assert len(found) == 3
    for tr in found:
        cells = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
        # the name (with its card number), the day recorded and a day a card was closed may hold digits
        rest = re.sub(r"<[^>]+>", " ", " ".join(cells[2:]))
        rest = re.sub(r"\d{4}-\d{2}-\d{2}", " ", rest)
        assert not re.search(r"\d", rest), rest


@pytest.mark.unit
def test_the_counts_of_the_conclusion_are_the_counts_of_the_rows(page, rows):
    met = [r for r in rows if r["then"] == "PASS"]
    lost = [r for r in met if r["today"]["status"] != "pass"]
    gained = [r for r in rows if r["then"] != "PASS" and r["today"]["status"] == "pass"]
    moved = [r for r in rows if r["again"] != r["then"]]
    differs = [r for r in rows if r["outcome_differs"]]
    first = page[page.index("一、先说结论") : page.index("二、每一条检验")]
    for words in (
        f"能重算的 {len(rows)} 条存档检验",
        f"{len(rows) - len(moved)} 条结论和记录一样",
        f"变成达标的有 {len(gained)} 条",
        f"当时达标的 {len(met)} 条里，今天不达标的有 {len(lost)} 条",
        f"不一样的一共 {len(differs)} 条",
    ):
        assert words in first, words


@pytest.mark.unit
def test_every_decimal_on_the_page_comes_from_a_file(builder, page, rows):
    """A number with a decimal point is a result or a threshold, never typed into a sentence."""
    sources = [r for row in rows for r in (row.get("sharpe") or {}).values()]
    # a drawdown is shown in percent; a conditional test's own measure as it is
    sources += [
        100 * v
        for row in rows
        for v in (row.get("drawdown") or {}).values()
        if v is not None
    ]
    sources += [row["primary"]["value"] for row in rows if "primary" in row]
    made = builder.Page()

    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, float):
            sources.append(x)

    walk(made.num)
    walk(made.config["gates"])
    walk(made.config["gate_rules"])
    walk(made.config["quick_screen"])
    allowed = {f"{abs(v):.{k}f}" for v in sources if v is not None for k in (1, 2, 3)}
    allowed |= {f"{abs(v):.4f}" for v in sources if v is not None}
    text = re.sub(r"<style>.*?</style>", " ", page, flags=re.S)
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    said = set(re.findall(r"(?<![\w.])\d+\.\d+(?![\w.])", text))
    assert said and said <= allowed, sorted(said - allowed)


@pytest.mark.unit
def test_every_page_number_stands_in_the_words_of_its_cause(builder):
    d = builder._loader().load()
    words = {}
    for row in d["causes"] + d["outcomes"] + d["third_column"]:
        words[row["test"]] = words.get(row["test"], "") + " ".join(
            str(v) for v in row.values()
        )
    words["lessons"] = " ".join(x["evidence"] for x in d["lessons"])
    spelled = {1: "One", 5: "five", 7: "Seven"}
    for test, numbers in d["page_numbers"].items():
        for name, value in numbers.items():
            for v in value if isinstance(value, list) else [value]:
                forms = {str(v), f"{v:.2f}"} if isinstance(v, float) else {str(v)}
                forms |= {f"{v:.3f}"} if isinstance(v, float) else {spelled.get(v, "")}
                assert any(
                    f and re.search(rf"(?<![\d.]){re.escape(f)}(?!\d)", words[test])
                    for f in forms
                ), (test, name, v)


@pytest.mark.unit
def test_a_sentence_that_no_longer_holds_stops_the_build(builder):
    made = builder.Page()
    lost = made.by["momentum_after_gain_xs_idea070"]
    lost["today"] = {"status": "pass"}
    with pytest.raises(SystemExit, match="no longer holds"):
        made.answer()


@pytest.mark.unit
def test_the_left_out_entries_are_counted_from_the_run(builder, page):
    made = builder.Page()
    data = json.loads((FOLDER / "rows.json").read_text(encoding="utf-8"))
    assert sum(made.left_out.values()) == len(data["left_out"])
    assert f"另有 {len(data['left_out'])} 条没有算" in page


@pytest.mark.unit
def test_no_count_by_gate_holds_a_licensed_test(builder, page):
    screen = builder.Page().counts["screen"]
    assert screen["counted_by_gate"] == screen["judged"] - screen["licensed_data_tests"]
    assert all(
        v <= screen["counted_by_gate"] for v in screen["fail_each_gate"].values()
    )
    gates = page[page.index("四、按今天的规则") : page.index("五、这对我们的做法")]
    assert f"/ {screen['judged']}<" not in gates


@pytest.mark.unit
def test_a_closed_card_that_passes_says_so(builder, page):
    made = builder.Page()
    assert "关闭" in made.why("currency_carry_xs_idea067")
    made.card_text = made.card_text.replace("counted as a FAIL", "left open")
    with pytest.raises(SystemExit, match="no longer holds"):
        made.why("currency_carry_xs_idea067")
