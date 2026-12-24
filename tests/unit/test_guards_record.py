"""E-19 and E-20 (goal G291): the old mistakes are put back in a tiny repository and must be refused.

Each test writes the wrong text as it once stood, expects the check to name it, then writes the right text and expects
silence. The last tests look at the real repository: the list of numbers is in step with the recorded files, and the
list of places that may stay does not grow.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Callable, Dict, List

import pytest

from knowledge.shared.guards import Hit, Repo, _tracked, known, record, record_numbers

STUDY = "knowledge/studies/2026-12-19_eda_oil"
PAGE = f"{STUDY}/2026-12-19_IDEA-105_商品_数据探索.html"
LAG_ROW = "| IDEA-105 P7-2 | 21 | 201 | 2.14 | **1.61** | 21 → 1 | 0.016 → 0.053 | 0.046 → 0.124 | 1.61 |\n"
LOOK = {"card": "IDEA-105", "look_id": "P7-2", "ic_mean": 0.0807, "t": 2.1387, "p_value": 0.0162, "bh_adjusted_p": 0.046, "n": 201}  # fmt: skip
MODELS = "- {id: M-010, short: 旧底仓, name: 旧底仓：风险平价＋趋势门控}\n- {id: M-070, short: 底仓, name: R1 五族底仓}\n"


def _card(words: str = "", status: str = "graveyard") -> str:
    return f"### IDEA-105 · oil\n\n**status: {status}**\n\n{words}\n"


@pytest.fixture
def say(tmp_path: Path) -> Callable[..., List[Hit]]:
    """Write files into a small repository of one card and return what the two checks answer."""
    base = {
        record_numbers.LAG: LAG_ROW,
        record.MODELS: MODELS,
        f"{STUDY}/p7_looks.json": json.dumps([LOOK]),
        f"{STUDY}/study.yaml": "card: IDEA-105\n",
        f"{STUDY}/eda.md": "# Oil\n\nLead decision: close (lead, 2026-12-20)\n",
        record.IDEAS: _card(),
    }
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)

    def answer(**files: str) -> List[Hit]:
        names: Dict[str, str] = {
            "page": PAGE, "card": record.IDEAS, "eda": f"{STUDY}/eda.md", "study": f"{STUDY}/study.yaml",
            "reason": record.REASONS, "numbers": record_numbers.LIST,
        }  # fmt: skip
        for path, words in {
            **base,
            **{names.get(k, k): v for k, v in files.items()},
        }.items():
            (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / path).write_text(words, encoding="utf-8")
        _tracked.cache_clear()
        repo = Repo(root=tmp_path)
        hits = [h for check in record.GUARDS.values() for h in check(repo)]
        _tracked.cache_clear()
        return hits

    return answer


def _one(hits: List[Hit], kind: str, words: str) -> None:
    assert [h.kind for h in hits] == [kind], hits
    assert words in hits[0].what and hits[0].fix


def test_a_clean_repository_is_silent(say) -> None:
    assert say() == []


@pytest.mark.parametrize(
    "words",
    [
        "Its counted look is positive (P7-2, t 2.14).",
        "Looks P7-1/2/3 t 2.48 / 2.14 / 3.15.",
        "Look P7-2 has $t$ = 2.14 on 201 months.",
        "| P7-2 | carry | 2.14 | 0.016 |",
        "| carry | +0.081 | 2.14 | 0.016 |",  # the look is named by its IC only
    ],
)
def test_a_t_that_was_corrected_elsewhere(say, words) -> None:
    _one(say(card=_card(words)), "E-19", "P7-2 t 2.14")
    assert say(card=_card(words + " Corrected: 1.61.")) == []


def test_a_page_with_the_old_t_and_a_note_over_the_table(say) -> None:
    row = "<tr><td>P7-2</td><td>2.14</td><td>0.016</td></tr>"
    _one(say(page=f"<table>\n{row}\n</table>"), "E-19", "P7-2 t 2.14")
    note = "<p>更正：P7-2 的 t 从 2.14\n改为 1.61</p>\n"
    assert say(page=f"{note}<table>\n{row}\n</table>") == []
    _one(say(page=f"{note}<p>展期有用（t 2.14）</p>"), "E-19", "2.14")  # prose is mended


def test_an_ic_with_the_t_of_something_else(say) -> None:
    _one(say(card=_card("Carry has IC 0.081 (t 3.40).")), "E-19", "IC 0.081 with t 3.40")  # fmt: skip
    _one(say(card=_card("Carry has IC 0.081 (t 1.61, p 0.30).")), "E-19", "p 0.30")  # fmt: skip
    assert say(card=_card("Carry has IC 0.081 (t 1.61, BH p 0.124).")) == []
    assert say(card=_card("Another series has IC 0.055 (t 3.40).")) == []  # not ours


def test_words_that_were_corrected(say) -> None:
    rows = 'corrected:\n- {card: IDEA-105, was: "trades 6% more", now: "5%", source: eda.md}\n'
    built = {
        "IDEA-105": {
            "P7-2": {"ic": 0.0807, "t": 1.61, "p": [0.016, 0.046, 0.053, 0.124], "old_t": 2.14, "from": f"{STUDY}/p7_looks.json"}  # fmt: skip
        }
    }
    numbers = rows + "cards: " + json.dumps(built)
    _one(
        say(numbers=numbers, card=_card("The week trades 6% more.")),
        "E-19",
        "trades 6% more",
    )
    assert say(card=_card("The week trades 5% more.")) == []
    assert say(card=_card('"trades 6% more" is 5% on the right calendar.')) == []
    _one(say(numbers=numbers.replace("1.61", "2.14")), "E-19", "differ")


def test_a_box_whose_number_the_page_does_not_give(say) -> None:
    body = "".join(f"<p>第 {i} 段</p>" for i in range(30))
    page = "<p>扣成本后夏普 {}，回撤小。</p>" + body + "<p>1. 结果</p><p>夏普 0.42</p>"
    _one(say(page=page.format("0.61")), "E-19", "0.61")
    assert say(page=page.format("0.42")) == [] and say(page=page.format("0.4")) == []


def test_decision_lines_and_status(say) -> None:
    line = "Lead decision: close (lead, 2026-12-20)\n"
    _one(say(eda="Lead decision: stop it\n"), "E-19", "stop")
    _one(say(eda=line + "\n" + line), "E-19", "second line")
    assert say(eda="Lead decision: pending\n") == []
    _one(say(eda=line, card=_card(status="unvalidated")), "E-19", "unvalidated")
    _one(say(eda=line.replace("close", "narrow"), card=_card()), "E-19", "graveyard")
    reason = "IDEA-105:\n  zh: '{}。钱不够付成本。'\n"
    _one(say(eda=line, card=_card(), reason=reason.format("缩小范围")), "E-19", "缩小范围")  # fmt: skip
    assert say(reason=reason.format("已关闭")) == []


@pytest.mark.parametrize(
    "words",
    [
        "A spec needs a cost for fills; the lead decides.",
        "The run waits for the lead.",
        "规则给出的是关闭，等主管决定。",
    ],
)
def test_waiting_for_a_decision_that_was_taken(say, words) -> None:
    assert [h.kind for h in say(card=_card(words))] == ["E-19"]
    assert say(card=_card("The lead closed it on 2026-12-20.")) == []
    assert say(eda="Lead decision: pending\n", card=_card(words)) == []  # still open


def test_an_open_question_of_another_kind_is_no_wait(say) -> None:
    words = "It needs hourly bars, an ingest the lead decides) and the lead decides whether to buy."
    assert say(card=_card(words)) == []


def test_files_and_commands_that_are_gone(say) -> None:
    _one(say(study=f"card: IDEA-105\ninput: {STUDY}/old.csv\n"), "E-19", "old.csv")
    assert say(study=f"card: IDEA-105\ninput: {STUDY}/p7_looks.json\n") == []
    _one(say(card=_card("Run `python -m knowledge.shared.nothing`.")), "E-19", "nothing")  # fmt: skip
    _one(say(card=_card("See [the page](../studies/gone.md).")), "E-19", "gone.md")


def test_model_names(say) -> None:
    curve = '<script>{"name":"M-010 %s"}</script><p>1</p>'
    _one(say(page=curve % "现在的底仓"), "E-20", "现在的底仓")
    _one(say(page=curve % "一直拿着黄金"), "E-20", "一直拿着黄金")
    assert say(page=curve % "旧底仓：风险平价＋趋势") == []
    _one(say(page="<td>M-999 新模型组合</td>"), "E-20", "M-999")
    both = "<td>M-010 旧底仓、底仓</td><td>M-070 旧底仓、底仓</td>"
    _one(say(page=both), "E-20", "M-010, M-070")
    assert say(page="<p>M-010 去年赚得比别的都多，见下图</p>") == []  # a sentence


def test_page_names_and_the_name_of_the_book(say) -> None:
    _one(say(**{f"{STUDY}/report.html": "<p>x</p>"}), "E-20", "report.html")
    assert say(**{f"{STUDY}/report.html": "<p>x</p>", record.KINDS: "explore: [oil/report.html]"}) == []  # fmt: skip
    _one(say(page="<p>底仓跌了</p><p>基础组合的权重</p>"), "E-20", "基础组合")
    assert say(page="<p>底仓跌了</p><p>底仓的权重</p>") == []


def test_the_list_of_numbers_is_in_step() -> None:
    assert list(record._list_in_step(Repo())) == []


def test_no_number_from_exchange_settles_is_on_the_list() -> None:
    cards = record_numbers.build(Repo())
    assert record_numbers.VENDOR & set(cards)
    for card in record_numbers.VENDOR & set(cards):
        assert all(set(x) == {"from"} for x in cards[card].values()), card


def test_the_known_places_do_not_grow() -> None:
    most = {"E-19": 10, "E-20": 3}  # 10th: IDEA-066, stopped by the owner after a close
    assert {k: len(v) for k, v in known().items() if k in most and len(v) > most[k]} == {}  # fmt: skip


# ---------------------------------------------------------------- the attack of 2026-12-24: mistakes that got through


def test_a_box_that_stands_in_section_one(say) -> None:
    # the page of 2026-12-24 opens with "一、先说结论"; its box ends at section two, and section three is no box
    def of(box: str) -> str:
        rows = "".join(f"<p>第 {i} 段，讲怎么来的。</p>" for i in range(8))
        return (
            f"<h1>x</h1><h2>一、先说结论</h2><p>这条规则的夏普 {box}。</p>{rows}"
            f"<h2>二、图</h2><p>按月算，夏普 0.31。</p><h2>三、细账</h2><p>另一本账的夏普 0.77。</p>{rows}"
        )

    top = [h for h in say(page=of("0.31")) if "top of the page" in h.what]
    assert not top
    top = [h for h in say(page=of("0.55")) if "top of the page" in h.what]
    assert len(top) == 1 and "0.55" in top[0].what


def test_a_model_id_that_is_not_registered_anywhere_on_the_page(say) -> None:
    hits = say(page="<h1>x</h1><p>对照是 M-998 等权组合。</p>")
    assert any(h.kind == "E-20" and "M-998" in h.what for h in hits)
