"""The record of mistakes and lessons (G280): lessons.yaml is sound, a bad entry is refused, the pages show all of it."""

import copy
import importlib.util
from collections import Counter
from datetime import date

import pytest

from knowledge.shared import lessons as lib

pytestmark = pytest.mark.unit
STUDY = lib.ROOT / "knowledge/studies/2026-12-23_audit_all_experiments"


@pytest.fixture(scope="module")
def record():
    return lib.load()


@pytest.fixture(scope="module")
def builder():
    spec = importlib.util.spec_from_file_location(
        "audit_build_page", STUDY / "build_page.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def changed(record, section="mistakes", at=1, **kw):
    out = copy.deepcopy(record)
    out[section][at].update(kw)
    return out


def test_the_record_is_sound(record):
    assert lib.problems(record) == []


@pytest.mark.parametrize(
    "kw, words",
    [
        ({"id": "E-01"}, "used twice"),
        ({"id": "X1"}, "wrong form"),
        ({"first_seen": "2026-13-40"}, "not a date"),
        ({"last_seen": date(2020, 1, 1)}, "before first_seen"),
        ({"zh_title": "长" * 21}, "at most 20"),
        ({"zh_found": ""}, "zh_found is missing"),
        ({"zh_what": "这张卡通过了。"}, "holds 通过"),
        ({"zh_what": "见 G280。"}, "a ticket number"),
        ({"zh_what": "改了 — 没改全。"}, "a long dash"),
        ({"group": "nowhere"}, "is not in groups"),
        ({"rule": "P99"}, "not a charter principle"),
        ({"examples": ["IDEA-999"]}, "no card or study IDEA-999"),
        ({"examples": ["2026-01-01_no_such_study"]}, "no card or study"),
        ({"examples": []}, "examples is empty"),
        ({"guard": ["tests/unit/test_not_there.py"]}, "no file"),
        ({"guard": ["python -m alpha_research.not_there check"]}, "no module"),
        ({"guard": ["python -m knowledge.shared.lessons nosuch"]}, "has no `nosuch`"),
        ({"guard": None}, "covers without a guard"),
        ({"covers": "most"}, "all or part"),
        ({"note": "x"}, "unknown key note"),
    ],
)
def test_a_bad_mistake_is_refused(record, kw, words):
    assert record["mistakes"][1]["guard"], "the case needs an entry with a guard"
    assert any(words in p for p in lib.problems(changed(record, **kw)))


def test_the_other_sections_are_checked_too(record):
    assert any(
        "no mistake E-99" in p
        for p in lib.problems(changed(record, "work", 0, because=["E-99"]))
    )
    assert any(
        "zh_use is missing" in p
        for p in lib.problems(changed(record, "markets", 0, zh_use=None))
    )
    short = copy.deepcopy(record)
    short["mistakes"] = short["mistakes"][:3]
    assert any("12 to 20 allowed" in p for p in lib.problems(short))
    assert lib.problems({"schema": "other"}) == ["schema is not lessons/1"]


def test_check_and_page_commands(record, tmp_path, capsys):
    assert lib.main(["check"]) == 0
    assert "lessons OK" in capsys.readouterr().out
    out = tmp_path / "page.html"
    assert lib.main(["page", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    for section in lib.SECTIONS:
        for e in record[section]:
            assert f'id="{e["id"]}"' in text and lib.esc(e["zh_title"]) in text


def test_the_committed_page_is_up_to_date(builder):
    """The answer box and the record; the card names in the long list may change without a rebuild."""
    audit, zh, fixes, data = builder.load()
    page = (STUDY / builder.NAME).read_text(encoding="utf-8")
    kinds = Counter(f["lesson"] for f in zh.values())
    again = "rebuild the page: build_page.py"
    assert builder.answer(audit, zh, fixes, data) in page, again
    assert lib.mistakes_html(data, kinds) in page, again
    assert lib.markets_html(data) in page and lib.work_html(data) in page, again
    assert all(lib.esc(text) in page for text in fixes.values()), again


def test_the_page_counts_come_from_the_files(builder):
    audit, zh, fixes, data = builder.load()
    assert builder.problems(audit, zh, fixes, data) == []
    text = builder.answer(audit, zh, fixes, data)
    assert f"找到 {len(audit['findings'])} 处" in text
    assert f"一共查了 {sum(g['checked'] for g in audit['groups'])} 项" in text
    kinds = Counter(f["lesson"] for f in zh.values())
    assert f"（{kinds['E-19']} 处）" in text


def test_a_correction_is_shown_and_an_unknown_one_refused(builder):
    audit, zh, _, data = builder.load()
    said = builder.answer(audit, zh, {"A03-3": "已改：卡片"}, data)
    assert "已改 1 处" in said and f"正在改 {len(zh) - 1} 处" in said
    assert "已改：卡片" in builder.full_list(audit, zh, {"A03-3": "已改：卡片"})
    assert builder.problems(audit, zh, {"A99-1": "已改：卡片"}, data) == [
        "A99-1: not a finding"
    ]
    assert (
        "starts with none of" in builder.problems(audit, zh, {"A03-3": "改了"}, data)[0]
    )
    fewer = {k: v for k, v in zh.items() if k != "A01-1"}
    assert "A01-1: no Chinese line" in builder.problems(audit, fewer, {}, data)


def test_a_sentence_that_no_longer_holds_stops_the_build(builder):
    audit, zh, fixes, data = builder.load()
    moved = {
        k: {**v, "lesson": "E-13" if v["lesson"] == "E-19" else v["lesson"]}
        for k, v in zh.items()
    }
    with pytest.raises(SystemExit, match="no longer holds"):
        builder.answer(audit, moved, fixes, data)


@pytest.fixture(scope="module")
def prevention():
    spec = importlib.util.spec_from_file_location(
        "audit_build_prevention_page", STUDY / "build_prevention_page.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_committed_prevention_page_is_up_to_date(prevention):
    page = (STUDY / prevention.NAME).read_text(encoding="utf-8")
    assert page == prevention.build()


def test_the_prevention_page_stops_on_a_charter_wording_it_does_not_know(
    prevention, monkeypatch
):
    monkeypatch.setitem(prevention.LATER, "P10", "another sentence")
    with pytest.raises(SystemExit, match="P10 does not say"):
        prevention.build()


def test_the_prevention_page_counts_stop_on_a_disagreement(prevention):
    audit, zh, done, state, data = prevention.load()
    n = prevention.numbers(audit, zh, done, state, data)
    assert n["corrected"] + n["waiting"] == n["found"] == len(audit["findings"])
    assert n["fully"] + n["partly"] + n["waiting"] == n["found"]
    wrong = dict(done)
    wrong[next(i for i, t in done.items() if t.startswith("已改："))] = "要请示：改"
    with pytest.raises(SystemExit):
        prevention.numbers(audit, zh, wrong, state, data)


def test_every_guard_has_a_step_and_an_unknown_one_stops_the_page(prevention, record):
    for entry in record["mistakes"]:
        assert prevention.steps(entry), entry["id"]
        assert entry["zh_blind"]
    with pytest.raises(SystemExit):
        prevention.steps({"guard": ["docs/guides/mistake_guards.md"]})
