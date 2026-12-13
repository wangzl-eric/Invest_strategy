"""The EDA gate refuses a close without its failure review (owner 2026-12-13, G132)."""

import json

import pytest

from alpha_research.signals.ledger import SignalLedger
from knowledge.shared.eda import failure_review as F
from knowledge.shared.eda.scaffold import TEMPLATES

TEXT = "The trace link broke: spreads widened on 9 of 24 alarms, under the 60% line."
TABLE = """| protected | loss avoided | cost |
|---|---|---|
| credit and TIPS (chosen) | 1.7 | 1.9 |
| whole book | 2.4 | 3.1 |
"""


def review(skip=None, empty=None, scope=f"### Scope comparison\n\n{TABLE}"):
    parts = []
    for title in F.SECTIONS:
        if title != skip:
            parts.append(f"### {title}\n\n{'' if title == empty else TEXT}\n")
    return "\n".join([*parts, scope])


def eda(tail="", rec="close"):
    return f"## 8. Conclusion\n\nRecommendation: {rec}\nReason: r\n\n## 9. Failure review\n\n{tail}"


def test_complete_review_is_accepted():
    assert F.problems(eda(review())) == []


def test_bare_close_owes_everything():
    found = F.problems(eda())
    assert len(found) == 4
    for title in (*F.SECTIONS, F.SCOPE):
        assert any(title in f for f in found)


@pytest.mark.parametrize("title", F.SECTIONS)
def test_each_section_is_needed_and_must_hold_text(title):
    assert F.problems(eda(review(skip=title))) == [f"no '### {title}' section"]
    short = F.problems(eda(review(empty=title)))
    assert len(short) == 1 and title in short[0] and "empty" in short[0]


@pytest.mark.parametrize(
    "filler", ["TBD", "<!-- " + TEXT + " -->", "```\n" + TEXT + "\n```"]
)
def test_filler_does_not_count_as_text(filler):
    md = eda(review()).replace(TEXT, filler, 1)
    assert len(F.problems(md)) == 1


def test_an_empty_section_cannot_borrow_the_next_ones_text():
    md = eda(review(empty="Why, in the data").replace("### What", "#### What"))
    assert any("Why, in the data" in f for f in F.problems(md))


def test_headings_may_be_numbered_and_text_may_be_chinese():
    md = eda(review()).replace("### Where it failed", "### 9.1 **Where it failed**")
    assert F.problems(md) == []
    zh = "断在痕迹这一环：二十四次警报里只有九次利差走阔，低于六成的标准。"
    assert F.problems(eda(review()).replace(TEXT, zh)) == []


def test_scope_needs_an_alternative_or_a_reason():
    one_row = "\n".join(TABLE.splitlines()[:3])
    assert F.problems(eda(review(scope=f"### Scope comparison\n\n{one_row}\n")))
    blank = TABLE.replace("2.4 | 3.1", " | ")
    assert F.problems(eda(review(scope=f"### Scope comparison\n\n{blank}")))
    # a table elsewhere is not the comparison
    assert F.problems(eda(review(scope="") + "\n### Notes\n\n" + TABLE))
    waive = "Scope comparison: not applicable"
    assert "why" in F.problems(eda(review(scope=waive)))[0]
    why = " - the card protects one ETF and has one action, so nothing was assumed"
    assert F.problems(eda(review(scope=waive + why))) == []


@pytest.mark.parametrize("rec", ["spec", "conditioner", "narrow"])
def test_other_recommendations_owe_nothing(rec):
    assert F.problems(eda(rec=rec)) == []


@pytest.mark.parametrize("rec", ["close", "**close**", "Close.", "`close`"])
def test_close_is_read_however_it_is_written(rec):
    assert F.recommends_close(eda(rec=rec))


def test_template_is_undecided_and_its_prompts_are_not_answers():
    md = (TEMPLATES / "eda.md").read_text()
    assert not F.recommends_close(md) and F.problems(md) == []
    closed = md.replace("spec | conditioner | narrow | close", "close")
    assert len(F.problems(closed)) == 4


# ------------------------------------------------------------------ through the gate


def _gate(tmp_path, monkeypatch, test_db, card, md):
    from knowledge.shared.eda import gate as G

    monkeypatch.setattr(G, "REPO", tmp_path)
    name = "2026-12-14_eda_test_topic"
    folder = tmp_path / "knowledge" / "studies" / name
    folder.mkdir(parents=True)
    (folder / "study.yaml").write_text(f"kind: eda\ncard: {card}\n")
    (folder / "eda_plan.md").write_text("# plan\n")
    (folder / "eda.md").write_text(f"Predictive looks: 0\n\n{md}")
    (folder / "p7_looks.json").write_text(json.dumps([]))
    ideas = tmp_path / "IDEAS.md"
    ideas.write_text(
        f"### {card} · test\n*card:* role `risk`\n"
        f"*eda:* 2026-12-14 · [EDA folder](../studies/{name}/)\n"
    )
    res = G.gate(card, ledger=SignalLedger(session=test_db), ideas=ideas)
    return [f for f in res["findings"] if "failure review" in f["detail"]]


def test_gate_holds_a_bare_close_from_094(tmp_path, monkeypatch, test_db):
    (found,) = _gate(tmp_path, monkeypatch, test_db, "IDEA-094", eda())
    assert found["result"] == "hold" and F.SKILL in found["detail"]


def test_gate_accepts_a_reviewed_close(tmp_path, monkeypatch, test_db):
    (found,) = _gate(tmp_path, monkeypatch, test_db, "IDEA-094", eda(review()))
    assert found["result"] == "ok"


def test_gate_does_not_judge_earlier_cards(tmp_path, monkeypatch, test_db):
    assert _gate(tmp_path, monkeypatch, test_db, "IDEA-093", eda()) == []
