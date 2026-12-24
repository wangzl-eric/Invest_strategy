"""The checks of what a conclusion may rest on (E-10 to E-15, G291): old mistakes put back must be refused."""

import subprocess
import time

import pytest
import yaml

from knowledge.shared import guards as g
from knowledge.shared.guards import conclude, reading

pytestmark = pytest.mark.unit

STUDY = "knowledge/studies/2026-12-07_eda_idea077_turn_of_month"
NEW = "knowledge/studies/2026-12-26_eda_new-idea"
PAGE = f"{NEW}/2026-12-26_IDEA-120_new-idea.html"
OLD_PAGE = f"{STUDY}/2026-12-07_IDEA-077_page.html"
CARD = "### IDEA-120 · a-new-idea\n*eda:* 2026-12-26 · **lead decision: close** (lead, 2026-12-26: it earned 0.2% after cost)\n"


@pytest.fixture
def repo(tmp_path):
    """A tiny repository; ``put`` writes files into it and gives a fresh reader."""
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)

    def put(**files):
        for path, text in files.items():
            where = tmp_path / path
            where.parent.mkdir(parents=True, exist_ok=True)
            where.write_text(text, encoding="utf-8")
        g._tracked.cache_clear()
        return g.Repo(root=tmp_path)

    yield put
    g._tracked.cache_clear()


def page(lead="今年赚 5.0%。", body="去掉 2020 年是 1.2%。", style="", section="细节"):
    return (
        f"<html><head><style>{style}</style></head><body><h1>一句话</h1><p>{lead}</p>\n"
        f"<h2>{section}</h2><p>{body} 因为组合拿着债券。每天都选 12 个月。它和现金一样算成本 0.10%。</p>\n"
        "<script>var made='simulated markets 0.20 power line';</script></body></html>"
    )


def hits(repo, kind):
    return list(conclude.GUARDS[kind](repo))


# ---------------------------------------------------------------------------- E-14: a reason that was abolished


E14_BACK = {
    # path: words that really stood on main on 2026-12-24
    f"{STUDY}/study.yaml": 'verdict: "Not powered: no chain link holds; P7-1 sees the effect 0.185 of the time"',
    f"{STUDY}/eda.md": "# T\n\n## 8. Conclusion\n\nRecommendation: close\nReason: The pass probability is 0.099.\n",
    f"{STUDY}/report.md": "# T\n\nThe read is 0.175, under the 0.20 line.\n\n## Method\n",
    f"{STUDY}/findings.yaml": 'findings:\n  - zh: "过关机会不到 1%，建议不跑。"\n',
    "knowledge/reports/IDEAS.md": "### IDEA-083 · x\n*eda:* closed · **power at the measured sample 0.194**, under 0.20\n",
    "knowledge/brain/VERDICTS.md": "### VERDICT-017 (x)\n\n**REJECTED at triage** (power read 0.03 against 0.20)\n",
    "alpha_research/research/card_reasons_zh.yaml": "IDEA-001:\n  zh: '关闭。检验力不够。'\n",
    "alpha_research/research/themes/x/close_memo.md": "# T\n\n104 ETFs are too few independent bets.\n",
    OLD_PAGE: page(lead="过关机会不到 1%，主人定的线是 10%。"),
}


@pytest.mark.parametrize("path", E14_BACK)
def test_an_abolished_reason_is_refused_wherever_a_conclusion_stands(repo, path):
    found = hits(repo(**{path: E14_BACK[path]}), "E-14")
    assert [h.path for h in found] == [path]
    assert found[0].line > 0 and "DX165" in found[0].fix


NOTE = "Note 2026-12-24: the pass chance below was abolished on 2026-12-21 (DX165) and is history."


@pytest.mark.parametrize(
    "path,text",
    [
        (
            f"{STUDY}/study.yaml",
            f'verdict: "close: 57 bp a year lost. {NOTE} It was 0.185"',
        ),
        (f"{STUDY}/eda.md", f"# T\n\n{NOTE}\n\n" + E14_BACK[f"{STUDY}/eda.md"]),
        (
            OLD_PAGE,
            page(lead="关闭。过关概率 12 月 21 日已取消，只是历史。")
            + page(section="结论", body="过关机会 1%。"),
        ),
        # plain descriptions, and a real test whose own numbers look alike
        (
            f"{STUDY}/study.yaml",
            'verdict: "ten signals are about six independent bets; p 0.11, line 0.10"',
        ),
        (
            f"{STUDY}/README.md",
            "# T\n\nNo recommendation and no power read changes.\n",
        ),
        (
            f"{STUDY}/eda.md",
            "# T\n\n## Method\n\nThe pass probability of 2026-12-07 was 0.099.\n",
        ),
    ],
)
def test_history_and_descriptions_pass(repo, path, text):
    assert hits(repo(**{path: text}), "E-14") == []


def test_a_note_in_a_new_report_covers_only_its_own_paragraph(repo):
    text = (
        f"# T\n\n{NOTE}\n\n## Conclusion\n\nClosed: the pass probability is 0.05.\n\n"
    )
    assert len(hits(repo(**{f"{NEW}/eda.md": text}), "E-14")) == 1


# ------------------------------------------------------------------------------- E-15: made-up markets as evidence


@pytest.mark.parametrize(
    "words",
    [
        "closed: the tree model failed its planted test (12 of 100)",
        "closed: it fires in 0/20 synthetic worlds",
        "closed: the book averaged -1.22% a month (bootstrap p 1.00)",
        "关闭：在合成世界里也只看到两成",
    ],
)
def test_a_made_up_market_is_refused(repo, words):
    assert (
        len(hits(repo(**{f"{STUDY}/study.yaml": f'verdict: "{words}"'}), "E-15")) == 1
    )


@pytest.mark.parametrize(
    "words",
    [
        "closed: 24 of 28 alarms were false in the real history",
        "the made-up markets are no evidence (DX155); the real history lost 1.49% each",
        "the code check on synthetic prices returns the known answer",
    ],
)
def test_real_history_and_code_checks_pass(repo, words):
    assert hits(repo(**{f"{STUDY}/study.yaml": f'verdict: "{words}"'}), "E-15") == []


# ------------------------------------------------------------------------------------ E-11: how few cases it rests on


def test_a_finding_on_two_cases_says_so(repo):
    said = 'findings:\n  - zh: "{}"\n    evidence: one_or_two_cases\n'
    path = f"{STUDY}/findings.yaml"
    assert (
        len(
            hits(
                repo(**{path: said.format("降级潮之后的 24 个月里每年多赚 5.1%。")}),
                "E-11",
            )
        )
        == 1
    )
    assert (
        hits(
            repo(**{path: said.format("两次降级潮之后的 24 个月里每年多赚 5.1%。")}),
            "E-11",
        )
        == []
    )


# --------------------------------------------------------------------------------- E-10 to E-13: the second reader


ANSWERS = {
    "E-09": ("它和现金一样算成本 0.10%", "对手也扣了成本，天数和波动都一样。"),
    "E-10": ("每天都选 12 个月", "没有按构造必然成立的数，天数是写死的。"),
    "E-11": ("去掉 2020 年是 1.2%", "去掉最好的 2020 年还剩 1.2%。"),
    "E-12": ("细节", "没有看过结果以后才选的分组，计划写在前面。"),
    "E-13": ("因为组合拿着债券", "这句是解释，没有持仓数据可以量。"),
}


def record(repo_, target=PAGE, **change):
    marks = {target: reading._targets(repo_)[target][3]}
    answers = {
        k: {"quote": q, "answer": a}
        for k, (q, a) in {**ANSWERS, **change.pop("answers", {})}.items()
    }
    answers["E-12"]["quote"] = change.pop("e12", "今年赚 5.0%")
    one = {
        "author": "writer",
        "read_by": "reader",
        "on": "2026-12-26",
        "words": marks,
        "answers": answers,
        **change,
    }
    return yaml.safe_dump({"schema": reading.SCHEMA, "readings": [one]})


def told(repo_):
    return [
        (h.kind, h.what)
        for k in ("E-10", "E-11", "E-12", "E-13")
        for h in hits(repo_, k)
    ]


def test_a_new_page_without_a_reader_is_refused_and_with_one_it_passes(repo):
    r = repo(**{PAGE: page()})
    (one,) = told(r)
    assert one[0] == "E-10" and "has no second reader" in one[1]
    assert told(repo(**{f"{NEW}/{reading.RECORD}": record(r)})) == []


@pytest.mark.parametrize(
    "kind,change,says",
    [
        ("E-10", {"read_by": "Writer "}, "wrote the page and read it too"),
        ("E-10", {"read_by": ""}, "has no name"),
        ("E-10", {"on": ""}, "no day"),
        ("E-10", {"answers": {"E-09": ("它和现金一样算成本 0.10%", "")}}, "empty"),
        ("E-11", {"answers": {"E-11": ("去掉 2020 年是 1.2%", "没有")}}, "empty"),
        (
            "E-11",
            {"answers": {"E-11": ("去掉 2020 年是 1.2%", "去掉最好的一年结论也不变。")}},
            "no number",
        ),
        (
            "E-13",
            {"answers": {"E-13": ("因为组合拿着债券", ANSWERS["E-10"][1])}},
            "copy",
        ),
        ("E-12", {"e12": "页面上没有的一句话"}, "not on the page"),
        ("E-12", {"e12": ""}, "no sentence"),
        ("E-13", {"answers": {"E-13": ("今年赚 5.0%", ANSWERS["E-13"][1])}}, "same"),
    ],
)
def test_a_reading_that_is_none_is_refused(repo, kind, change, says):
    r = repo(**{PAGE: page()})
    found = told(repo(**{f"{NEW}/{reading.RECORD}": record(r, **change)}))
    assert [k for k, _ in found] == [kind], found
    assert says in found[0][1]


@pytest.mark.parametrize(
    "after",
    [
        page(lead="今年赚 6.0%。"),
        page(lead="今年赚 5.0%，可以买。"),
        page().replace("因为组合拿着债券", "因为别人被迫卖"),
    ],
)
def test_a_page_changed_after_the_reading_is_read_again(repo, after):
    r = repo(**{PAGE: page()})
    repo(**{f"{NEW}/{reading.RECORD}": record(r)})
    (one,) = told(repo(**{PAGE: after}))
    assert one[0] == "E-10" and "changed after it was read" in one[1]


def test_a_second_reading_takes_over_from_the_older_one(repo):
    # the page changed, its findings file did not: the older reading must not be held against the new quotes
    found = f"{NEW}/findings.yaml"
    r = repo(
        **{PAGE: page(), found: "findings:\n  - {zh: 2020 年以后没有再看, evidence: stat}\n"}
    )

    def both(**change):
        said = yaml.safe_load(record(r, **change))
        said["readings"][0]["words"][found] = reading._targets(r)[found][3]
        return said["readings"][0]

    first = both()
    r = repo(**{PAGE: page(lead="今年赚 6.0%。")})
    second = both(e12="今年赚 6.0%")
    said = yaml.safe_dump({"schema": reading.SCHEMA, "readings": [first, second]})
    assert told(repo(**{f"{NEW}/{reading.RECORD}": said})) == []


def test_style_scripts_and_the_build_time_do_not_matter(repo):
    r = repo(**{PAGE: page(lead="今年赚 5.0%。生成于 2026-12-26 09:00")})
    repo(**{f"{NEW}/{reading.RECORD}": record(r)})
    after = page(lead="今年赚 5.0%。生成于 2026-12-27 10:30", style="p{color:red}")
    assert told(repo(**{PAGE: after.replace("var made", "var other")})) == []


def test_the_command_prepares_the_record_and_keeps_answers_only_for_words(repo, capsys):
    r = repo(**{PAGE: page()})
    root, where = r.root, r.root / NEW / reading.RECORD
    assert reading.main([str(root / PAGE), "--author", "writer"], root=root) == 0
    assert "numbers" in capsys.readouterr().out
    empty = told(repo())
    assert {k for k, _ in empty} == {"E-10", "E-11", "E-12", "E-13"}
    where.write_text(record(r), encoding="utf-8")
    repo(**{PAGE: page(lead="今年赚了 5.0%。").replace("今年赚了 5.0%", "今年赚 5.0%了")})
    same = [str(root / PAGE), "--same", "--by"]
    assert reading.main([*same, "writer", "--why", "one word, no number"], root) == 1
    assert reading.main([*same, "reader", "--why", "typo"], root) == 1
    assert reading.main([*same, "reader", "--why", "one word, no number"], root) == 0
    assert told(repo()) == []
    repo(**{PAGE: page(lead="今年赚 7.0%。")})
    assert reading.main([*same, "reader", "--why", "one word, no number"], root) == 1


def test_a_new_decision_needs_a_reader_and_an_old_one_does_not(repo):
    old = CARD.replace("2026-12-26", "2026-12-23").replace("120", "119")
    r = repo(**{reading.CARDS: old + CARD})
    (one,) = told(r)
    assert "IDEA-120 has no second reader" in one[1]
    quotes = ["lead decision", "after cost", "it earned 0.2%", "(lead, 2026", ": close"]
    answers = {k: (q, ANSWERS[k][1]) for k, q in zip(ANSWERS, quotes)}
    said = record(r, target="IDEA-120", answers=answers, e12="(lead, 2026-12-26")
    where = f"alpha_research/research/second_reader/{reading.RECORD}"
    assert told(repo(**{where: said})) == []


def test_an_older_page_stays_on_the_known_list_until_its_words_change(repo):
    r = repo(**{OLD_PAGE: page()})
    known = {"E-10": reading.start_rows(r)}
    assert len(known["E-10"]) == 1
    restyled = repo(**{OLD_PAGE: page(style="p{color:red}")})
    assert g.fresh(hits(restyled, "E-10"), known) == []
    changed = repo(**{OLD_PAGE: page(lead="今年赚 9.0%。")})
    assert len(g.fresh(hits(changed, "E-10"), known)) == 1


def test_the_start_list_takes_older_pages_only_and_keeps_the_other_kinds(repo):
    where = "knowledge/shared/guards/known/conclude.yaml"
    r = repo(**{OLD_PAGE: page(), PAGE: page(), where: "E-14:\n  a#1: a reason\n"})
    assert reading.main(["--start"], root=r.root) == 0
    said = yaml.safe_load((r.root / where).read_text("utf-8"))
    assert [k.split("#")[0] for k in said["E-10"]] == [OLD_PAGE]
    assert said["E-14"] == {"a#1": "a reason"}


# --------------------------------------------------------------------------------------------- the repository itself


# The known list may only get shorter: lower a number here when a place leaves it, never raise one.
# E-10: 124 older pages, and since the attack of 2026-12-24 64 older findings.yaml that never had a second reader
MOST_KNOWN = {"E-10": 187, "E-14": 2, "E-15": 3}
LIST = "knowledge/shared/guards/known/conclude.yaml"


def rows(text):
    said = yaml.safe_load(text) or {}
    return {(kind, key) for kind, places in said.items() for key in places or {}}


def test_the_known_list_cannot_grow():
    here = rows((g.ROOT / LIST).read_text("utf-8"))
    for kind in {k for k, _ in here}:
        assert sum(k == kind for k, _ in here) <= MOST_KNOWN.get(kind, 0), kind


def test_no_known_place_was_swapped_for_another():
    """The count could stay the same while a changed page takes the row of one that left: compare with main."""

    def git(*args):
        return subprocess.run(
            ["git", *args], cwd=g.ROOT, capture_output=True, text=True
        )

    base = git("merge-base", "HEAD", "origin/main").stdout.strip()
    before = git("show", f"{base}:{LIST}") if base else None
    if before is None or before.returncode:
        pytest.skip("main has no known list yet, or is not here")
    assert rows((g.ROOT / LIST).read_text("utf-8")) - rows(before.stdout) == set()


def test_the_checks_stay_fast():
    """Eight seconds is the limit on the owner's Mac; CI machines are slower and get three times that."""
    start = time.process_time()
    repo = g.Repo()
    for check in conclude.GUARDS.values():
        list(check(repo))
    assert time.process_time() - start < 24


# ---------------------------------------------------------------- the attack of 2026-12-24: mistakes that got through


@pytest.mark.parametrize(
    "kind, words",
    [
        ("E-14", "检出概率只有 6%，所以不检验，关闭。"),
        ("E-15", "用电脑随机生成 500 条价格，只有 12 条过关，所以关闭。"),
    ],
)
def test_the_same_reason_in_other_words(repo, kind, words):
    assert hits(repo(**{PAGE: page(lead=words)}), kind)


def test_an_old_way_that_is_called_history_passes(repo):
    words = "按旧办法估的达标机会是 6%，这个办法 2026-12-21 停用，现在只作历史。"
    assert not hits(repo(**{PAGE: page(lead=words)}), "E-14")


def test_the_findings_of_a_study_need_a_reader_too(repo):
    # IDEA-103: "nine out of nine bear markets" stood in findings.yaml, which no page reader ever opened
    found = f"{NEW}/findings.yaml"
    text = "findings:\n  - {zh: 九次债券熊市里九次都赔付, evidence: stat}\n"
    assert [h.path for h in hits(repo(**{found: text}), "E-10")] == [found]
