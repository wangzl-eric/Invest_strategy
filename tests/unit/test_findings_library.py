"""The findings library (G247, DX179): findings.yaml per concluded exploration, the registry rule, the home view."""

import re
from datetime import datetime
from types import SimpleNamespace

import pytest
import yaml

from alpha_research.research_pack.home import findings_view, page
from alpha_research.research_pack.home.gitsrc import SGT
from knowledge.shared import findings as lib
from knowledge.shared import study_registry as reg

pytestmark = pytest.mark.unit
STUDY = "2026-12-23_eda_toy"


def finding(**kw):
    base = dict(
        zh="信号在压力月后多赚每年 5.1%（t 3.51）。",
        where="§8 Conclusion",
        product=["credit"],
        driver=["flows"],
        who_pays="被迫卖出的持有人",
        when="after_stress",
        evidence="one_or_two_cases",
        use="condition",
    )
    base.update(kw)
    return base


def data(n=3, **kw):
    return {
        "study": STUDY,
        "card": "IDEA-120",
        "findings": [finding(**kw) for _ in range(n)],
    }


def test_a_well_formed_file_has_no_problem():
    assert lib.problems_in(data(), STUDY) == []


@pytest.mark.parametrize(
    "bad",
    [
        {"zh": "no chinese and no digit"},
        {"zh": "没有数字的一句话。"},
        {"zh": "数字 1 " + "长" * 200},
        {"when": "sometime"},
        {"evidence": "trust me"},
        {"use": "maybe"},
        {"product": ["crypto"]},
        {"driver": ["vibes"]},
    ],
)
def test_a_bad_field_is_named(bad):
    assert lib.problems_in(data(**bad), STUDY)


def test_a_missing_field_is_named():
    d = data()
    del d["findings"][0]["who_pays"]
    assert any("who_pays" in p for p in lib.problems_in(d, STUDY))


def test_too_few_or_too_many_findings():
    assert lib.problems_in(data(n=1), STUDY)
    assert lib.problems_in(data(n=lib.MAX_FINDINGS + 1), STUDY)


def test_wrong_study_or_card():
    d = data()
    d["study"], d["card"] = "other", "card-1"
    assert len(lib.problems_in(d, STUDY)) >= 2


@pytest.mark.parametrize(
    "zh",
    [
        "P7-1 的斜率为正（t 1.8）。",
        "排名 IC 是 0.04。",
        "调整后 BH 0.06，t 2.1。",
        "方差比 VR12 0.95。",
        "R1 的 56 个下跌月亏 1.2%。",
        "A 臂回撤 5.1%，F2 失败。",
        "Spearman 相关 −0.68，Newey-West 滞后 3。",
        "类内排序的自相关 0.63。",
        "8 个商品根里 6 个成立。",
        "先验 0.008，功效约 0.2。",
        "8 个根只有 4.8 个有效下注。",
        "斜率 1.47e-04（t 1.8）。",
        "通过概率只有 0.01。",
        "两本账本的相关 −0.21。",
        "门控的 28 次警报里 24 次是假的。",
        "债券袖在 9 个分组里 9 个为正。",
        "未签名的陡峭化亏了 44%。",
        "在 high_vol 里年赚 10%。",
        "一天 CM30 涨 99.6%。",
    ],
)
def test_words_the_owner_does_not_read_are_refused(zh):
    assert lib.refused_words(zh)
    assert any("zh uses" in p for p in lib.problems_in(data(zh=zh), STUDY))


def test_plain_sentences_pass_the_word_check():
    for zh in ("接近高点的排名和下个月收益几乎无关（相关 0.004，t 0.8）。", "根据 12 个月数据，6 个品种的排名变动达到 10%。"):
        assert lib.refused_words(zh) == []


def test_a_market_exploration_has_no_card_page_to_link():
    d = data()
    d["card"] = "market"
    assert lib.problems_in(d, STUDY) == []
    d["card"] = "markets"
    assert lib.problems_in(d, STUDY)


def make_root(tmp_path, name, concluded=True, with_file=False):
    folder = tmp_path / name
    folder.mkdir()
    eda = "# EDA\n## 8. Conclusion\n"
    if concluded:
        eda += "Recommendation: close\nReason: a reason.\nConcluded: 2026-12-23\n"
    else:
        eda += "Recommendation: \nReason: \nConcluded: \n"
    (folder / "eda.md").write_text(eda)
    if with_file:
        (folder / lib.FILE).write_text(yaml.safe_dump(data()))
    return folder


def test_a_concluded_new_exploration_needs_its_file(tmp_path):
    make_root(tmp_path, STUDY)
    assert lib.missing_for(tmp_path) == [STUDY]
    make_root(tmp_path, "2026-12-22_eda_old")  # dated before the rule: not asked for
    assert lib.missing_for(tmp_path) == [STUDY]
    make_root(tmp_path, "2026-12-24_eda_open", concluded=False)
    assert lib.missing_for(tmp_path) == [STUDY]


def test_the_registry_holds_a_missing_and_a_broken_file(tmp_path):
    folder = make_root(tmp_path, STUDY)
    assert any(lib.FILE in e for e in reg._findings_errors(folder))
    (folder / lib.FILE).write_text(yaml.safe_dump(data()))
    assert reg._findings_errors(folder) == []
    (folder / lib.FILE).write_text("study: [unterminated")
    assert reg._findings_errors(folder)


def test_the_repo_files_are_all_well_formed():
    assert lib.check() == []
    assert len(lib.all_findings()) >= 100


# ------------------------------------------------------------------ the home view
def view(files, ended=()):
    rows = [SimpleNamespace(id=c, bucket="done", outcome="") for c in ended]
    return SimpleNamespace(
        now=datetime(2026, 12, 22, 12, 0, tzinfo=SGT),
        repo=SimpleNamespace(files=files, paths=list(files)),
        rows=rows,
    )


def files_for(*studies):
    out = {}
    for s, card in studies:
        d = data()
        d["study"], d["card"] = s, card
        d["findings"][1]["product"] = ["rates"]
        out[f"knowledge/studies/{s}/findings.yaml"] = yaml.safe_dump(
            d, allow_unicode=True
        )
    return out


def test_rows_read_every_finding_and_skip_a_broken_file():
    files = files_for((STUDY, "IDEA-120"), ("2026-12-24_eda_b", "IDEA-121"))
    files["knowledge/studies/2026-12-25_eda_c/findings.yaml"] = "study: [bad"
    rows = findings_view.rows(files)
    assert len(rows) == 6
    assert {r["card"] for r in rows} == {"IDEA-120", "IDEA-121"}


def test_the_findings_page_lists_each_finding_with_filters_and_links():
    v = view(files_for((STUDY, "IDEA-120")))
    html = findings_view.page_html(v, page.Links(""))
    assert html.count('rh-fitem"') == 3
    assert 'href="/topic/IDEA-120"' in html
    assert 'data-product="rates"' in html
    assert 'name="when" value="after_stress"' in html
    # the tab bar is the one of every other page, with this page marked
    assert '<a aria-current="page" href="/findings">发现</a>' in html


def test_the_page_sorts_by_use_newest_first_and_names_a_payer_only_when_there_is_one():
    files = files_for((STUDY, "IDEA-120"), ("2026-12-24_eda_b", "IDEA-121"))
    for path in files:
        d = yaml.safe_load(files[path])
        d["findings"][0]["use"], d["findings"][1]["use"], d["findings"][2]["use"] = (
            "none",
            "stand_alone",
            "none",
        )
        d["findings"][1]["who_pays"] = "无：描述"
        files[path] = yaml.safe_dump(d, allow_unicode=True)
    v = view(files)
    found = findings_view.rows(v.repo.files)
    ordered = findings_view.by_use(found)
    assert [f["use"] for f in ordered][:2] == ["stand_alone", "stand_alone"]
    assert ordered[0]["study"] == "2026-12-24_eda_b"  # newest study first inside a use
    html = findings_view.page_html(v, page.Links(""))
    assert (
        html.count("谁付出代价") == 4
    )  # the two stand-alone findings say 无 and show no payer
    assert "探索报告 §8" in html and "Conclusion" not in html


def test_a_finding_of_an_ended_card_is_not_offered_as_a_strategy_of_its_own():
    """The tag 可单独成策略 stood on findings of closed cards (G272, a reader's point on G292)."""
    files = files_for((STUDY, "IDEA-120"))
    for path in files:
        d = yaml.safe_load(files[path])
        for f in d["findings"]:
            f["use"] = "stand_alone"
        files[path] = yaml.safe_dump(d, allow_unicode=True)
    ended = view(files, ended=("IDEA-120",))
    for text in (
        findings_view.page_html(ended, page.Links("")),
        findings_view.card_block("IDEA-120", ended, page.Links("")),
    ):
        assert "可单独成策略" not in text and "卡已结束，没做成策略" in text
    open_card = findings_view.card_block("IDEA-120", view(files), page.Links(""))
    assert "可单独成策略" in open_card and "卡已结束" not in open_card


def test_a_card_page_lists_only_its_own_findings():
    v = view(files_for((STUDY, "IDEA-120"), ("2026-12-24_eda_b", "IDEA-121")))
    block = findings_view.card_block("IDEA-120", v, page.Links(""))
    assert block.count('rh-fitem"') == 3
    assert findings_view.card_block("IDEA-999", v, page.Links("")) == ""


def test_a_finding_shows_each_label_once():
    """IDEA-089: a finding on volatility, driven by volatility, showed 波动率 twice (G284)."""
    f = finding(product=["volatility"], driver=["volatility"])
    words = re.findall(r'rh-fchip [a-z]+">([^<]*)<', findings_view._chips(f))
    assert words.count("波动率") == 1 and len(words) == len(set(words))


def test_a_finding_links_to_the_exploration_page_when_main_has_it():
    files = files_for((STUDY, "IDEA-120"))
    v = view(files)
    v.repo.paths += [f"knowledge/studies/{STUDY}/{STUDY[:10]}_IDEA-120_toy_数据探索.html"]
    html = findings_view.page_html(v, page.Links(""))
    assert "_IDEA-120_toy_%E6%95%B0%E6%8D%AE%E6%8E%A2%E7%B4%A2.html" in html
    assert "eda.md" not in html


def test_market_explorations_are_listed_although_no_card_leads_to_them():
    v = view(files_for((STUDY, "market")))
    committed = f"{STUDY[:10]}_美债_数据探索.html"
    v.repo.paths += [f"knowledge/studies/{STUDY}/{committed}"]
    local = "2020-01-02_标普500_隐含波动_数据探索.html"
    links = page.Links(
        "",
        reports=(
            local,
            committed,  # the owner's copy of a committed page is not a second page
            "2020-01-02_IDEA-120_toy_数据探索.html",  # a card's page: the card leads to it
            "2020-01-02_六个序列_数据核验.html",  # not an exploration
        ),
    )
    got = findings_view.market_pages(v, links)
    assert [x["name"] for x in got] == ["美债", "标普500 隐含波动"]
    assert got[0]["href"].startswith("/repo/knowledge/studies/")
    assert got[1]["href"].startswith("/reports/2020-01-02_")

    line = findings_view.market_line(v, links)
    assert line.count("<a ") == 2 and line.count("只在这台电脑上") == 1
    html = findings_view.page_html(v, links)
    assert "整个市场的探索" in html
    n = len(findings_view.rows(v.repo.files))
    assert f"{n} 条发现" in html and "来自 0 张卡和 1 个市场探索" in html


def test_a_page_kept_on_the_owners_computer_is_tied_to_its_study_by_its_findings_file():
    local = "2020-01-02_标普500_隐含波动_数据探索.html"
    v = view(files_for((STUDY, "market")))
    path = f"knowledge/studies/{STUDY}/findings.yaml"
    v.repo.files[path] = v.repo.files[path].replace(
        "card: market", f"card: market\npage: {local}"
    )
    v.repo.paths += [f"knowledge/studies/{STUDY}/README.md"]
    here = page.Links("", reports=(local,))
    (row,) = findings_view.market_pages(v, here)
    assert row["study"] == STUDY and row["local"]
    html = findings_view.page_html(v, here)
    n = len(findings_view.rows(v.repo.files))
    assert f"{n} 条发现　·　只在这台电脑上" in html
    # each finding (its exploration's name and its 出处) and the list
    assert html.count('href="/reports/2020-01-02_') == 2 * n + 1
    # another computer has no such page: the study's text on GitHub instead of a dead link
    assert f"{STUDY}/README.md" in findings_view.page_html(v, page.Links(""))


@pytest.mark.parametrize("bad", ["数据探索.html", "a/2020-01-02_x_数据探索.html", 3])
def test_the_page_line_names_an_exploration_page(bad):
    assert lib.problems_in({**data(), "page": bad}, STUDY)
    good = {**data(), "page": "2020-01-02_x_数据探索.html"}
    assert not lib.problems_in(good, STUDY)


def test_no_market_exploration_no_block():
    v = view(files_for((STUDY, "IDEA-120")))
    assert findings_view.market_line(v, page.Links("")) == ""
    html = findings_view.page_html(v, page.Links(""))
    assert "整个市场的探索" not in html and "来自 1 张卡。" in html


def test_the_server_answers_findings(tmp_path):
    from alpha_research.research_pack.home import server

    assert server._TOPIC.match("/topic/IDEA-001")  # routes unchanged
    assert findings_view.findings_paths(
        [
            "a.py",
            f"knowledge/studies/{STUDY}/findings.yaml",
            "knowledge/studies/x/other.yaml",
        ]
    ) == [f"knowledge/studies/{STUDY}/findings.yaml"]


def test_a_market_exploration_with_a_notebook_links_it_in_jupyterlab():
    v = view(files_for((STUDY, "market")))
    committed = f"{STUDY[:10]}_美债_数据探索.html"
    v.repo.paths += [f"knowledge/studies/{STUDY}/{committed}"]
    links = page.Links("")
    assert "笔记本</a>" not in findings_view.page_html(v, links)
    v.repo.paths += [f"knowledge/studies/{STUDY}/eda.ipynb"]
    text = findings_view.page_html(v, links)
    n = len(findings_view.rows(v.repo.files))
    assert text.count("笔记本</a>") == n + 1 and "/lab?open=knowledge/studies/" in text
    # the strip above the cards holds the pages only (G284)
    assert "/lab?open=" not in findings_view.market_line(v, links)
