"""The friends' edition of the research home page (G283): what goes in, what never does, and the check. Made-up data."""

import json
import re
from datetime import datetime
from pathlib import Path

import pytest

from alpha_research.research_pack.home import (
    bridge,
    friends,
    friends_trim,
    page,
    pipeline,
    reports,
    state,
)
from alpha_research.research_pack.home.gitsrc import SGT

from .test_research_home import FILES, IDEAS, commit, git, make_db

pytestmark = pytest.mark.unit
NOW = datetime(2026, 12, 20, 20, 0, tzinfo=SGT)
SECRET_ASK = "要不要买这一份数据"
SECRET_TEAM = "研究员甲在做这件事"
SECRET_LINE = "only the owner reads this thread"


def study(card_id, dataset="yfinance/bars/etf_us/1d"):
    return (
        f"title: EDA {card_id}\nkind: eda\ncard: IDEA-{card_id}\ndate: 2026-12-10\nverdict: v\nnext_step: wait\n"
        f"inputs:\n  - name: bars\n    dataset: {dataset}\n"
    )


def finding(card_id, words):
    return (
        f"card: IDEA-{card_id}\nfindings:\n  - zh: {words}\n    product: [equity]\n    driver: [flow]\n"
        "    when: always\n    evidence: once\n    use: idea\n"
    )


def html_page(words, link=""):
    return f'<!doctype html><html><head><meta charset="utf-8"><title>t</title></head><body><p>{words}</p>{link}</body></html>'


A = "knowledge/studies/2026-12-10_eda_205"  # shown
B = "knowledge/studies/2026-12-10_eda_206"  # reads exchange data
PAGE_A = f"{A}/2026-12-10_IDEA-205_甲_数据探索.html"
PAGE_B = f"{B}/2026-12-10_IDEA-206_乙_数据探索.html"
SITE = {
    **FILES,
    pipeline.IDEAS: IDEAS,
    f"{A}/study.yaml": study("205"),
    f"{B}/study.yaml": study("206", "databento/futures_chain/cme/1d"),
    f"{A}/findings.yaml": finding("205", "甲的发现"),
    f"{B}/findings.yaml": finding("206", "乙的发现不能给人看"),
    PAGE_A: html_page(
        "甲页",
        '<a href="eda.ipynb">笔记本</a> <a href="https://github.com/wangzl-eric/Invest_strategy/pull/1">PR</a> '
        '<a href="https://example.org/paper">论文</a>',
    ),
    PAGE_B: html_page("乙页"),
}


@pytest.fixture
def site(tmp_path, monkeypatch):
    lead = tmp_path / "lead"
    monkeypatch.setenv("RESEARCH_LEAD_DIR", str(lead))
    bridge.set_ask(
        bridge.queue_path(),
        bridge.Ask(id="a1", question=f"IDEA-205 {SECRET_ASK}", since=NOW.date()),
    )
    bridge.set_goal(
        bridge.queue_path(),
        bridge.Goal(
            id="G9",
            who="r",
            status="running",
            line=SECRET_TEAM,
            kind="research",
            cards=["IDEA-205"],
        ),
    )
    bridge.add_note(
        bridge.notes_path(),
        bridge.Note(topic="IDEA-205", date=NOW.date(), who="lead", text=SECRET_LINE),
    )
    repo, kept = tmp_path / "repo", tmp_path / "kept"
    repo.mkdir()
    kept.mkdir()
    # a page that sits only in the reports folder, under the name a card page would have
    (kept / "2026-12-18_IDEA-207_丙_数据探索.html").write_text(
        html_page("只在文件夹里"), encoding="utf-8"
    )
    git(repo, "init", "-q", "-b", "main")
    commit(repo, SITE, "RF-TEAM G1: the cards (#2)")
    make_db(tmp_path / "l.db", [])
    return state.Home(
        repo, tmp_path / "l.db", ref="main", data=tmp_path / "data", reports_dir=kept
    )


def everything(root):
    return {
        p.relative_to(root).as_posix(): p.read_text(encoding="utf-8")
        for p in root.rglob("*")
        if p.is_file()
    }


def test_an_excluded_card_is_nowhere_but_in_the_record_of_what_was_left_out(
    site, tmp_path
):
    s, bad = friends.export(site, tmp_path / "out", NOW)
    assert bad == []
    assert (
        "IDEA-206" in s.cards_out
        and "IDEA-203" in s.cards_out
        and "IDEA-205" in s.cards
    )
    got = everything(tmp_path / "out")
    made = json.loads(got.pop("made.json"))
    assert made["cards_out"]["IDEA-206"].startswith(
        "every study of it reads exchange data"
    )
    assert made["cards_in"] == s.cards and made["pages"] == sum(
        n.endswith(".html") for n in got
    )
    assert not any("IDEA-206" in name for name in got)
    for name, text in got.items():
        assert (
            "乙的发现" not in text and "乙页" not in text and "card/IDEA-206" not in text
        ), name
    assert "甲的发现" in got["index.html"] and "甲的发现" in got["card/IDEA-205.html"]


def test_nothing_of_the_owner_or_the_team_is_written(site, tmp_path):
    friends.export(site, tmp_path / "out", NOW)
    got = everything(tmp_path / "out")
    for name, text in got.items():
        for secret in (
            SECRET_ASK,
            SECRET_TEAM,
            SECRET_LINE,
            "只在文件夹里",
            "等你决定",
            "来源</a>",
            "PR</a>",
        ):
            assert secret not in text, (name, secret)
    assert SECRET_ASK in page.fragment(
        site.view(NOW), page.Links()
    )  # the live page has it: the test can fail
    assert not any("IDEA-207_丙" in name for name in got)


def test_the_key_of_the_labels_keeps_every_word(site, tmp_path):
    # one sentence that addresses the owner took the words before it out of the key with it
    friends.export(site, tmp_path / "out", NOW)
    key = (tmp_path / "out" / "index.html").read_text(encoding="utf-8")
    assert "<dt></dt>" not in key and "<dt>待定</dt><dd>还在等一个决定</dd>" in key
    for word in ("通过", "没通过", "还没检验", "在做", "已结束"):
        assert f"<dt>{word}</dt>" in key
    assert friends_trim.trim("<p>主管决定：缩小范围再看，先不检验。</p>")[0] == "<p>决定：缩小范围再看，先不检验。</p>"


def test_links_stay_inside_and_pages_are_marked(site, tmp_path):
    s, bad = friends.export(site, tmp_path / "out", NOW)
    assert bad == [] and list(s.pages) == [PAGE_A]
    got = everything(tmp_path / "out")
    assert set(n for n in got if not n.endswith(".html")) == {
        "robots.txt",
        "_headers",
        "made.json",
    }
    assert (
        "Disallow: /" in got["robots.txt"]
        and "X-Robots-Tag: noindex" in got["_headers"]
    )
    assert all(friends.NOINDEX in t for n, t in got.items() if n.endswith(".html"))
    report = got["reports/" + PAGE_A.rsplit("/", 1)[-1]]
    assert 'href="../card/IDEA-205.html"' in report and 'href="../index.html"' in report
    assert (
        'href="eda.ipynb"' not in report
        and "github.com" not in report
        and "笔记本" in report
    )
    assert 'href="https://example.org/paper"' in report
    assert "Share chart" in report  # the rule that hides plotly's upload button
    assert "数据和结论截至 2026-12-20" in got["index.html"] and "不是投资建议" in got["index.html"]


def test_a_folder_that_holds_something_is_refused_and_kept(site, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "mine.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(ValueError, match="not an empty folder"):
        friends.export(site, out, NOW)
    assert everything(out) == {"mine.txt": "keep"}


@pytest.mark.parametrize(
    "planted, what",
    [
        ("see /Users/someone/x", "local path"),
        ("等你回复", "owner"),
        ("write to a.person@example.org", "e-mail"),
        ("open http://localhost:1", "localhost"),
        ("from Databento", "vendor"),
        ('<a href="gone.html">x</a>', "link leading nowhere"),
    ],
)
def test_the_check_fails_on_what_is_planted(tmp_path, planted, what):
    (tmp_path / "a.html").write_text(
        f"<p>fine</p>\n<p>{planted}</p>\n", encoding="utf-8"
    )
    bad = friends.leaks(tmp_path)
    assert bad and all(b.startswith("a.html") for b in bad)
    assert any(what in b for b in bad), bad


def test_the_check_names_the_line_and_skips_packed_bytes(tmp_path):
    (tmp_path / "a.html").write_text(
        '<img src="data:image/png;base64,tokenCME">\n\n<p>token</p>\n', encoding="utf-8"
    )
    assert [b.split(": ")[0] for b in friends.leaks(tmp_path)] == ["a.html:3"]


def test_a_page_that_draws_vix_or_quotes_the_owner_is_refused():
    assert friends.page_refusal("x/2026-12-14_IDEA-089_n_数据探索.html", "")
    assert friends.page_refusal(
        "x/y.html", "<figcaption>VIX divided by VIX3M, daily closes</figcaption>"
    )
    assert "owner" in friends.page_refusal("x/y.html", "<p>你定的口径</p>")
    assert friends.page_refusal("x/y.html", "<p>VIX 高的月份</p>") == ""


def test_what_reads_exchange_data_by_its_slug_not_by_its_words():
    def inputs(**kw):
        return {"inputs": [dict(name="n", **kw)]}

    assert friends.licensed_study(inputs(dataset="features/options/iv_cm/cme_es/1d"))
    assert friends.licensed_study(inputs(dataset="cboe/futures_chain/vx/1d"))
    assert friends.licensed_study(inputs(source="lake databento futures"))
    assert not friends.licensed_study(
        inputs(dataset="yfinance/bars/etf_us/1d", note="not the CME data")
    )
    assert not friends.licensed_study(
        inputs(dataset="official/prices/us/1d", source="price and notice pages")
    )
    assert friends.licensed_spec({"inputs": [{"kind": "futures_curve", "ids": ["CL"]}]})
    assert not friends.licensed_spec({"inputs": [{"kind": "fred", "ids": ["VIXCLS"]}]})


def test_a_reason_loses_only_the_sentences_that_address_the_owner():
    assert friends.clean_zh("收窄。要往下走，得先由你定两个口径。数字照记。") == "收窄。数字照记。"
    assert friends.clean_zh("没过。") == "没过。"


def test_the_command_exports_and_uploads_nothing(site, tmp_path, monkeypatch, capsys):
    from alpha_research.research_pack.__main__ import main as cli

    monkeypatch.setenv("IBKR_SHARED_ROOT", str(tmp_path))
    out = tmp_path / "cli"
    out.mkdir()
    (out / "x").write_text("x", encoding="utf-8")
    assert cli(["home", "export", str(out)]) == 1
    assert "not an empty folder" in capsys.readouterr().err


def test_plotly_is_written_once_and_only_the_library_itself_is_excused(tmp_path):
    library = friends.plotly_library()
    page_text = f'<head><script type="text/javascript">{library}</script></head><script>var a=1</script>'
    got = friends.shared_library(page_text, library, "../")
    assert f'src="../{friends.PLOTLY}"' in got and len(got) < 200 and "var a=1" in got
    (tmp_path / "assets").mkdir()
    (tmp_path / friends.PLOTLY).write_text(library, encoding="utf-8")
    assert friends.leaks(tmp_path) == []
    (tmp_path / friends.PLOTLY).write_text(library + "token", encoding="utf-8")
    assert friends.leaks(tmp_path)


def test_a_sign_off_that_was_given_is_not_the_owners_word_but_a_waiting_one_is():
    assert friends.page_refusal("x/y.html", "<p>所有者 2026-12-23 签收</p>") == ""
    assert friends.page_refusal("x/y.html", "<p>下载价格，所有者先签收</p>")
    assert friends.page_refusal("x/y.html", "<p>所有者 09:27 口头同意开跑</p>")


def test_a_principle_loses_the_case_of_a_card_that_is_not_here():
    from types import SimpleNamespace

    entry = {"en_hash": "h", "text": "先说清谁付钱。", "why": "理由。", "case": "IDEA-097 的数。"}
    view = SimpleNamespace(
        zh={"entries": {"P1": entry}}, blocks={"P1": SimpleNamespace(hash="h")}
    )
    out = friends._principles(view, {"IDEA-001"})
    assert "先说清谁付钱" in out and "理由" in out and "IDEA-097" not in out and "案例" not in out
    assert "IDEA-097" in friends._principles(view, {"IDEA-097"})


def test_a_card_page_hides_the_upload_button(site, tmp_path):
    friends.export(site, tmp_path / "out", NOW)
    cards = sorted((tmp_path / "out" / "card").glob("*.html"))
    assert cards
    for path in cards:
        assert 'data-title^="Share chart"' in path.read_text(encoding="utf-8")


def test_the_copy_loses_the_owners_sentences_labels_and_signatures_not_the_page():
    text = (
        "<style>a{color:#222}</style><div>研究主管写于 2026-01-01 10:00。下面是研究员的原页面，没有改动。</div>"
        "<p class='note'>2026-01-02 · 研究员会话 rf-team-x · 目标 G164（主人 2026-01-02：“先做日频”）· 卡 IDEA-103</p>"
        "<p><em>2026-01-03 (researcher etf-x, plan goal G3) · data</em></p>"
        "<p><b>结论在前。</b>真要改，先问你。模型 M-119 不变（DX142）。</p><p>要你一句话。</p><p>通过（你 1 月 2 日定的）。我审过；你看过以后再说。</p>"
        "<p>月度（G157 原样），PR #175。Addendum (G242, owner &quot;按建议&quot;; kept).</p>"
        '<h2 id="reproduce">Reproduce</h2><pre>jupyter lab x</pre><h2>end</h2>'
        '<script>var n={"desc":"A（G144）","cap":"图 G242 训练期"}</script>'
    )
    out, cuts = friends.trim(text, "IDEA-103")
    for gone in (
        "主人",
        "研究主管写于",
        "研究员",
        "G164",
        "G3)",
        "DX142",
        "PR #",
        "按建议",
        "jupyter",
        "先问你",
        "要你",
        "你 1 月",
        "你看过",
        "G144",
        "G242",
    ):
        assert gone not in out, gone
    for stays in (
        "color:#222",
        "卡 IDEA-103",
        "2026-01-03 · IDEA-103 · data",
        "结论在前。",
        "通过。我审过；",
        "模型 M-119 不变。",
    ):
        assert stays in out, stays
    assert (
        "（原样）" in out
        and "Addendum (kept)" in out
        and "<h2>end</h2>" in out
        and '"图 训练期"' in out
    )
    assert (
        any("要你一句话" in c for c in cuts) and friends.page_refusal("x/y.html", out) == ""
    )
    assert friends.page_refusal(
        "x/y.html", friends.trim('<script>var a="主人"</script>')[0]
    )


@pytest.mark.parametrize(
    "planted, what",
    [
        ("这件事由主管决定", "team"),
        ("研究员看过了", "team"),
        ("数据已经签收", "team"),
        ("Ask the owner first.", "team (english)"),
        ("Lead decision: close.", "team (english)"),
        ("The researcher ran it.", "team (english)"),
        ("做完 G170 再说", "working label"),
        ("see DX12 and UP-3 and PP-044", "working label"),
        ("merged as PR #12", "working label"),
        ("来自 CME 的数字", "exchange data"),
        ('<p title="the lead said so">x</p>', "team (english)"),
        ('<script>var a="\\u7814\\u7a76\\u5458"</script>', "team"),
        ('<script>var t={"name":"VIX","x":[]}</script>', "vix by date"),
    ],
)
def test_the_check_refuses_each_family_of_team_words(tmp_path, planted, what):
    (tmp_path / "a.html").write_text(f"<p>{planted}</p>\n", encoding="utf-8")
    assert any(f": {what}: " in b for b in friends.leaks(tmp_path))


def test_class_names_and_country_groups_are_not_team_words(tmp_path):
    (tmp_path / "a.html").write_text(
        '<style>.owner{}</style><p class="owner" data-st="owner">G10 货币，G20 国家，VIX 高于 25</p>',
        encoding="utf-8",
    )
    assert friends.leaks(tmp_path) == []


def test_words_that_say_who_decides_go_and_the_fact_stays():
    out, _ = friends.trim(
        "<p>主管决定：收窄。</p><p>Lead decision: close (lead, 2026-01-02)</p><p>（yfinance，已签收，带警告）</p>"
        '<p title="the lead&#x27;s close stands">等你决定</p><p>研究主管 2026-01-02 定：关闭。</p>'
        '<script>var n={"d":"\\u6263 G70 \\u5b9e\\u6d4b"}</script>'
    )
    for stays in (
        "决定：收窄",
        "Decision: close (2026-01-02)",
        "（yfinance）",
        "the close stands",
        "待定",
        "2026-01-02 定：关闭",
        "\\u6263\\u5b9e\\u6d4b",
    ):
        assert stays in out, stays


def test_a_page_edit_rewrites_drops_and_reports_what_it_cannot_find(monkeypatch):
    listed = {
        "p.html": [
            ["前半句<不在>", "x"],
            ["由主管定…算。", "到此为止。"],
            ["卡 甲", None],
        ]
    }
    monkeypatch.setattr(friends_trim, "edits", lambda: listed)
    out, done, missing = friends_trim.apply_edits(
        "<p>结论由<b>主管</b>定，别人不算。</p><table><tr><td>卡 甲</td><td>1</td></tr><tr><td>卡 乙</td></tr></table>",
        "p.html",
    )
    assert out == "<p>结论到此为止。</p><table><tr><td>卡 乙</td></tr></table>"
    assert len(done) == 2 and len(missing) == 1 and "不在" in missing[0]


def test_an_edit_that_is_no_longer_found_fails_the_export(site, tmp_path, monkeypatch):
    monkeypatch.setattr(
        friends_trim, "edits", lambda: {"index.html": [["从来没有的一句", ""]]}
    )
    _, bad = friends.export(site, tmp_path / "out", NOW)
    assert any("edit not found" in b for b in bad)


def test_every_listed_edit_still_fits_its_page():
    """A page of the repo whose wording changed under a listed edit used to stop the upload only after the merge
    (2026-12-24, eight places); this says so before the merge. Pages made at export time are not files: not seen here.
    """
    root = Path(__file__).resolve().parents[2]
    files = {
        p.name.replace("底仓", "分散组合"): p
        for top in ("alpha_research", "docs", "knowledge")
        for p in (root / top).glob("**/20*.html")
    }
    listed = friends_trim.edits()
    here = sorted(set(listed) & set(files))
    assert set(listed) - set(here) <= {"IDEA-060.html"}
    lost = []
    for name in here:
        text, _ = friends_trim.without_note(files[name].read_text(encoding="utf-8"))
        _, _, missing = friends_trim.apply_edits(text, name)
        lost += [f"{name}: {line}" for line in missing]
    assert not lost, "\n".join(lost)


def test_an_unknown_address_has_its_own_page(site, tmp_path):
    out = tmp_path / "out"
    _, bad = friends.export(site, out, NOW)
    assert bad == []
    text = (out / "404.html").read_text(encoding="utf-8")
    assert 'href="/"' in text and "noindex" in text


def test_a_figure_loses_the_named_panel_and_the_rest_share_the_height(monkeypatch):
    data = [
        {"name": "a", "x": [1], "y": [1], "xaxis": "x", "yaxis": "y"},
        {"name": "VIX", "x": [1], "y": [9], "xaxis": "x2", "yaxis": "y2"},
    ]
    layout = {
        "xaxis": {"matches": "x2", "showticklabels": False},
        "xaxis2": {},
        "yaxis": {"domain": [0.6, 1.0]},
        "yaxis2": {"domain": [0.0, 0.4]},
        "annotations": [
            {"text": "VIX"},
            {"text": "a title", "y": 0.8, "yref": "paper"},
        ],
        "height": 500,
    }
    script = f'<script>Plotly.newPlot("i", {json.dumps(data)}, {json.dumps(layout)}, {{}})</script>'
    monkeypatch.setattr(friends_trim, "edits", lambda: {"p.html": [{"figure": "VIX"}]})
    out, done, missing = friends_trim.apply_edits(script, "p.html")
    assert "VIX" not in out and "yaxis2" not in out and done and not missing
    assert '"domain":[0.0,1.0]' in out and '"showticklabels":true' in out
    assert '"y":0.5' in out  # the title moved with its panel


def test_the_leads_box_goes_whole_and_so_does_the_half_sentence_pointing_at_it():
    page = (
        '<section id="lead-note" class="x"><h2>内部</h2><p>我的决定</p></section>'
        "<p>办法换掉，见最上面的框。</p><p>检验要做。理由和做法写在最上面的框里。</p>"
    )
    out, cuts = friends_trim.trim(page)
    assert "lead-note" not in out and "内部" not in out and "框" not in out
    assert "办法换掉。" in out and "<p>检验要做。</p>" in out and cuts
    # a page without the box keeps its own words about other boxes
    assert friends_trim.trim("<p>见上面的框。</p>")[0] == "<p>见上面的框。</p>"


def test_broker_capital_and_our_book_are_said_in_neutral_words():
    said = (
        "<p>扣 IBKR Tiered 佣金（10 万美元本金）。引擎回放（本金 5 万美元），小账户逐笔回放。旧底仓和底仓。</p>"
        "<p>replayed at $50,000 with IBKR per-order fees, IBKR tiered fees apply.</p><td>ibkr_tiered + 5 bps</td>"
    )
    out = friends_trim.trim(said)[0]
    assert "券商分级佣金（10 万美元本金）" in out and "按较小本金逐笔回放" in out
    assert "分散组合（旧版）和分散组合。" in out
    assert "tiered broker commission + 5 bps" in out
    assert (
        "at a smaller capital with broker per-order fees, tiered broker commission apply"
        in out
    )
    assert not any(re.search(rx, out) for rx in friends.TEAM.values())


def test_a_study_on_the_eia_futures_keeps_its_pages_home():
    assert friends.HELD.search("eia/futures_chain/nymex_energy_nearby/1d")
    assert not friends.HELD.search("fred/macro/global/native")


def test_a_script_with_packed_bytes_still_has_its_escaped_words_rewritten():
    name = json.dumps("底仓核心")
    page = f'<script>Plotly.newPlot("i", [{{"y":{{"bdata":"AAAA"}},"name":{name}}}])</script>'
    out = friends_trim.trim(page)[0]
    assert '"bdata":"AAAA"' in out and json.dumps("分散组合核心") in out


def test_a_page_that_several_cards_open_says_so_on_the_card():
    class Pick:
        declared = True

        class page:
            card = ""

    class Got(dict):
        pass

    links = friends.FriendLinks(picks={"IDEA-001": Got({reports.EXPLORATION: Pick})})
    assert reports.SHARED_ZH in friends._whose(links, "IDEA-001", reports.EXPLORATION)
    assert friends._whose(links, "IDEA-001", reports.BACKTEST) == ""


def test_the_friends_edition_gets_no_benchmark_lines(site, tmp_path, monkeypatch):
    """The lines are made from exchange prices: only the live site adds them (G312). The export never asks."""
    from knowledge.shared import benchmark_lines

    asked = []
    monkeypatch.setattr(benchmark_lines, "on_page", asked.append)
    friends.export(site, tmp_path / "out", NOW)
    assert asked == []
    for path in (tmp_path / "out").rglob("*.html"):
        assert "网站加的参考线" not in path.read_text(encoding="utf-8")
