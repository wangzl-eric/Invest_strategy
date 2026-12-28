"""The band and one style the home server puts over a saved page (G272). Every page here is made up."""

import json
import re
import shutil
import subprocess
import time

import pytest

from alpha_research.research_pack.home import layer, reports, server, state
from knowledge.shared import page_look

STUDY = "knowledge/studies/2026-12-16_eda_x"
EXPLORE = f"{STUDY}/2026-12-16_IDEA-301_测试货币_数据探索.html"
BACKTEST = f"{STUDY}/2026-12-17_IDEA-301_测试货币_回测.html"
BOOK = f"{STUDY}/eda.ipynb"


def made(body="<p>正文 1.23，不通过。</p>", head="", title="原来的标题", view=True):
    """A made-up page of the usual shape."""
    meta = '<meta name="viewport" content="width=device-width">' if view else ""
    return (
        f'<!doctype html>\n<html lang="zh"><head><meta charset="utf-8">{meta}<title>{title}</title>{head}</head>\n'
        f"<body>\n{body}\n</body></html>\n"
    )


def git(repo, *args):
    who = [
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@example.invalid",
        "-c",
        "commit.gpgsign=false",
    ]
    subprocess.run(["git", *who, *args], cwd=repo, check=True, capture_output=True)


@pytest.fixture
def app(tmp_path):
    """The server over a small repository and a reports folder, both made up."""
    repo, folder, data = tmp_path / "repo", tmp_path / "reports", tmp_path / "data"
    (folder / "2026-12-23_IDEA-301_测试货币_最差三段").mkdir(parents=True)
    data.mkdir()
    files = {
        reports.PAGE_KINDS: "explore:\n  - 一页老名字\nevent:\n  - 最差三段/\nhome:\n  - 研究主页\n",
        EXPLORE: made("<h1>探索</h1>"),
        BACKTEST: made("<h1>回测</h1>"),
        BOOK: json.dumps(
            {"cells": [], "metadata": {}, "nbformat": 4, "nbformat_minor": 5}
        ),
    }
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text, encoding="utf-8")
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--no-verify", "-m", "pages")
    for name, text in {
        "一页老名字.html": made(),
        "没有种类的一页.html": made(),
        "研究主页.html": made("旧主页"),
        "2026-12-23_IDEA-301_测试货币_最差三段/one.html": made(),
        "plain.txt": "text",
    }.items():
        (folder / name).write_text(text, encoding="utf-8")
    home = state.Home(repo, tmp_path / "none.db", ref="main", reports_dir=folder)
    return server.App(home, data, folder)


def get(app, path):
    status, kind, body = app.get(path)
    assert status == 200, (status, path)
    return kind, body.decode("utf-8")


def quoted(rel):
    from urllib.parse import quote

    return quote(rel)


# ------------------------------------------------------------------ the kinds
def test_the_looks_are_the_kinds():
    assert set(page_look.LOOKS) == set(reports.KINDS) | {reports.UNKNOWN.key}


@pytest.mark.parametrize(
    "name, key",
    [
        ("2026-12-01_IDEA-301_甲_数据探索.html", "explore"),
        ("2026-12-01_IDEA-301_甲_回测.en.html", "backtest"),
        ("2026-12-01_IDEA-301_甲_筛选.html", "screen"),
        ("2026-12-01_IDEA-301_甲_事件研究.html", "event"),
        ("2026-12-01_IDEA-301_甲_复核.html", "review"),
        ("2026-12-01_甲_数据核验.html", "data"),
        ("2026-12-01_甲_参考资料.html", "note"),
        (
            "sub/2026-12-01_甲_数据核验.zh.html",
            "data",
        ),  # the word wins over the list below
        ("研究主页.html", "home"),
        ("2026-12-01_老名字.html", "explore"),
        ("eda.ipynb", "explore"),
        ("2026-12-01_没有词.html", "unknown"),
    ],
)
def test_a_page_takes_its_kind_from_its_name_or_the_list(name, key):
    by_hand = {"explore": ["老名字"], "data": ["IDEA-301"], "home": ["研究主页"]}
    assert reports.page_kind(name, by_hand) == key


def test_the_list_of_kinds_beside_the_code_parses_and_its_keys_are_kinds():
    text = (state.PACKAGE_ROOT / reports.PAGE_KINDS).read_text(encoding="utf-8")
    by_hand = reports.kinds_by_hand(text)
    assert set(by_hand) <= set(reports.KINDS) | {reports.HOME_COPY}
    parts = [x for v in by_hand.values() for x in v]
    assert len(parts) == len(set(parts)) and all(parts)


def test_the_list_on_main_wins_and_the_copy_beside_the_code_stands_in(app, tmp_path):
    assert app.home.page_kinds(app.home.src.sha())["event"] == ["最差三段/"]
    bare = tmp_path / "bare"
    bare.mkdir()
    git(bare, "init", "-q", "-b", "main")
    git(bare, "commit", "-q", "--allow-empty", "--no-verify", "-m", "empty")
    other = state.Home(bare, tmp_path / "none.db", ref="main")
    assert "研究页面重做_方案" in other.page_kinds(other.src.sha())["note"]
    assert "研究页面重做_方案" in other.page_kinds("")["note"]


# ------------------------------------------------------------------ the page
SHAPES = {
    "usual": made(),
    "no doctype": made().replace("<!doctype html>\n", ""),
    "no head or body": "<meta charset='utf-8'><title>t</title><p>正文</p>",
    "no viewport": made(view=False),
    "no title": made().replace("<title>原来的标题</title>", ""),
    "a title only in a drawing": "<p>正文</p><svg><title>图里的</title></svg>",
    "a title with no end in the head": made().replace("</title>", "")
    + "<!-- </title> -->",
}


@pytest.mark.parametrize("shape", SHAPES)
def test_every_shape_of_page_keeps_its_words_and_gets_one_band(shape):
    text = SHAPES[shape]
    out = layer.dressed(
        text.encode(), "2026-12-01_IDEA-301_甲_数据探索.html", "explore"
    ).decode()
    assert out.count("<rp-band") == 1 and 'data-kind="explore"' in out
    assert len(re.findall(r'name="viewport"', out)) == 1
    assert len(re.findall(r"<title>[^<]*</title>", out.split("<svg>")[0])) == 1
    assert "<title>数据探索 甲（IDEA-301）</title>" in out
    body = (
        text.split("<body>\n")[1].split("</body>")[0]
        if "<body>" in text
        else "<p>正文</p>"
    )
    assert body in out  # the page's own words, byte for byte
    if "<svg>" in text:
        assert "<svg><title>图里的</title></svg>" in out


def test_the_only_change_is_what_was_put_in():
    text = made('<p>正文</p><script>var a="</head><body>";</script>')
    out = layer.dressed(text.encode(), "x_复核.html", "review").decode()
    out = re.sub(
        r'<link rel="icon"[^>]*>|<style>\s*html\.rp\{.*?</style>', "", out, 0, re.S
    )
    out = re.sub(
        r"<script>document.documentElement.classList.add\('rp'\)</script>.*?</script>",
        "",
        out,
        1,
        re.S,
    )
    assert out.replace("复核 原来的标题", "原来的标题") == text


def test_a_band_already_there_or_bytes_that_are_not_text_are_left_alone():
    once = layer.dressed(made().encode(), "a_回测.html", "backtest")
    assert layer.dressed(once, "a_回测.html", "backtest") == once
    raw = b"<html>\xff\xfe</html>"
    assert layer.dressed(raw, "a_回测.html", "backtest") == raw


def test_a_band_only_named_in_a_page_does_not_stop_the_band():
    quoted_band = made(
        '<script type="text/plain"><rp-band data-kind="x"></rp-band></script><p>正文</p>'
    )
    out = layer.dressed(quoted_band.encode(), "a_回测.html", "backtest").decode()
    assert out.count("<rp-band data-kind=") == 2 and 'data-kind="backtest"' in out


def test_a_page_of_no_kind_gets_the_grey_band_and_keeps_its_title(app):
    _, page = get(app, "/reports/" + quoted("没有种类的一页.html"))
    assert 'data-kind="unknown"' in page and "没写种类" in page
    assert "<title>原来的标题</title>" in page
    assert "#d9d9d9" in page and '<svg class="sign"' not in page


def test_a_report_in_a_folder_below_gets_the_band_and_the_way_to_its_card(app):
    rel = "2026-12-23_IDEA-301_测试货币_最差三段/one.html"
    _, page = get(app, "/reports/" + quoted(rel))
    assert 'data-kind="event"' in page
    assert 'href="/topic/IDEA-301"' in page and 'href="/"' in page
    assert "2026-12-23 做的" in page


def test_a_page_left_out_of_git_opens_from_the_committed_page_that_links_to_it(app):
    beside = "2026-12-23_IDEA-301_测试货币_最差三段/one.html"  # only in the reports folder
    study = BACKTEST.rsplit("/", 1)[0]
    _, page = get(app, "/repo/" + quoted(f"{study}/{beside}"))
    assert 'data-kind="event"' in page and 'href="/topic/IDEA-301"' in page
    raw = app.get("/repo/" + quoted(f"{study}/{beside}") + "?raw=1")[2]
    assert raw == (app.reports / beside).read_bytes()
    folder = beside.split("/")[0]
    for gone in (f"{folder}/two.html", "一页老名字.html", f"../{beside}"):
        assert app.get("/repo/" + quoted(f"{study}/{gone}"))[0] == 404


def test_a_card_page_has_a_door_to_the_other_page_only(app):
    _, page = get(app, "/repo/" + quoted(EXPLORE))
    assert 'data-kind="explore"' in page
    doors = re.findall(r'<a class="door" href="([^"]*)"', page)
    assert doors == ["/repo/" + quoted(BACKTEST)]
    _, page = get(app, "/repo/" + quoted(BACKTEST))
    doors = re.findall(r'<a class="door" href="([^"]*)"', page)
    assert doors == ["/repo/" + quoted(EXPLORE)]


def test_an_exploration_that_keeps_its_bytes_opens_with_the_front_that_waits(app):
    study = "knowledge/studies/2026-12-13_eda_y"
    page = f"{study}/report/2026-12-14_IDEA-302_旧图_数据探索.html"
    own = made(f"<main><h1>An old page</h1><p>{'word another thing ' * 40}</p></main>")
    front = "<!-- of: 0123456789ab -->\n# 中文标题\n\n结论：没有。\n\n![线](figures/a.png)\n"
    for rel, text in {page: own, f"{study}/eda_zh.md": front}.items():
        (app.home.src.repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (app.home.src.repo / rel).write_text(text, encoding="utf-8")
    git(app.home.src.repo, "add", "-A")
    git(app.home.src.repo, "commit", "-q", "--no-verify", "-m", "an old page")
    _, got = get(app, "/repo/" + quoted(page))
    fold = got.index('<details class="original"')
    assert 'data-kind="explore"' in got
    assert (
        got.index("</rp-band>") < got.index("结论：没有") < fold < got.index("An old page")
    )
    assert f'src="/repo/{study}/figures/a.png"' in got
    assert "英文原文（2026-12-14 写的" in got  # the day in the page's name, not its folder's
    assert get(app, "/repo/" + quoted(page) + "?raw=1")[1] == own
    # a second exploration page beside it: nobody can tell which one the front is about
    second = page.replace("旧图", "另一页")
    (app.home.src.repo / second).write_text(own, encoding="utf-8")
    git(app.home.src.repo, "add", "-A")
    git(app.home.src.repo, "commit", "-q", "--no-verify", "-m", "a second page")
    assert "结论：没有" not in get(app, "/repo/" + quoted(page))[1]


def test_a_notebook_says_it_only_shows_and_leads_to_the_one_that_runs(app):
    _, page = get(app, "/repo/" + quoted(BOOK))
    assert 'data-kind="explore"' in page
    assert page.count(f'href="/lab?open={BOOK}"') == 1 and "这一页只能看，不能跑" in page
    _, raw = get(app, "/repo/" + quoted(BOOK) + "?raw=1")
    assert "<rp-band" not in raw and json.loads(raw)["cells"] == []


def test_raw_gives_the_file_as_it_is_and_other_files_are_not_touched(app):
    on_disk = (app.reports / "一页老名字.html").read_bytes()
    assert app.get("/reports/" + quoted("一页老名字.html") + "?raw=1")[2] == on_disk
    assert app.get("/reports/" + quoted("一页老名字.html"))[2] != on_disk
    assert (app.reports / "一页老名字.html").read_bytes() == on_disk
    assert app.get("/reports/plain.txt")[2] == b"text"
    assert (
        app.get("/repo/" + quoted(EXPLORE) + "?raw=1")[2]
        == made("<h1>探索</h1>").encode()
    )


def test_the_saved_copy_of_the_home_page_sends_the_reader_to_the_live_one(app):
    _, page = get(app, "/reports/" + quoted("研究主页.html"))
    assert 'content="0;url=/"' in page and "旧主页" not in page
    assert "旧主页" in get(app, "/reports/" + quoted("研究主页.html") + "?raw=1")[1]


def test_a_band_that_cannot_be_made_leaves_the_page(app, monkeypatch):
    def boom(*a, **k):
        raise KeyError("boom")

    monkeypatch.setattr(layer, "dressed", boom)
    _, page = get(app, "/reports/" + quoted("一页老名字.html"))
    assert page == made().replace("</head>", layer._NO_UPLOAD + "</head>")


def test_no_page_the_server_sends_shows_plotly_s_upload_button(app):
    rule = '.modebar-btn[data-title^="Share chart"]{display:none!important}'
    own = made(
        '<rp-band data-kind="note"></rp-band>'
    )  # a page that brings its own band
    (app.reports / "自带色带_回测.html").write_text(own, encoding="utf-8")
    (app.data / "research_browser").mkdir()
    (app.data / "research_browser/index.html").write_text(made(), encoding="utf-8")
    old = "/reports/" + quoted("一页老名字.html")
    for path in (
        old,
        "/reports/" + quoted("自带色带_回测.html"),
        "/repo/" + quoted(BACKTEST),
        "/repo/" + quoted(BOOK),
        "/research_browser/index.html",
    ):
        assert get(app, path)[1].count(rule) == 1, path
    for path in (old, "/research_browser/index.html"):
        assert rule not in get(app, path + "?raw=1")[1], path
    assert layer.no_upload(b"<p>no head</p>").endswith(b"</style>")


def test_the_live_pages_of_the_home_have_no_band(app):
    for path in ("/", "/embed", "/home/state", "/findings"):
        assert "<rp-band" not in get(app, path)[1], path


# ------------------------------------------------------------------ where the card stands (G284)
IDEAS = "knowledge/reports/IDEAS.md"
CARD = "# Ideas\n\n### {card} · a-made-up-card\n\n`signal` · **status: {status}** · **10/15**\n\n"


def _with_cards(app, status):
    path = app.home.src.repo / IDEAS
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(CARD.format(card="IDEA-301", status=status), encoding="utf-8")
    git(app.home.src.repo, "add", "-A")
    git(app.home.src.repo, "commit", "-q", "--no-verify", "-m", "cards")


def test_the_band_says_where_the_card_stands_today_as_its_own_page_does(app):
    _with_cards(app, "graveyard")
    v = app.home.view()
    row = next(r for r in v.rows if r.id == "IDEA-301")
    said = server.page.stands(row)  # the two labels of the card's own page
    assert said.startswith("已结束")
    _, page = get(app, "/repo/" + quoted(EXPLORE))
    assert f"这张卡现在：{said}。" in page
    assert '<a href="/topic/IDEA-301">看原因和后来的事</a>' in page


def test_no_card_or_no_records_leaves_the_line_out_and_keeps_the_band(app, monkeypatch):
    _, page = get(app, "/reports/" + quoted("一页老名字.html"))  # no card in its name
    assert "<rp-band" in page and "这张卡现在" not in page
    _, page = get(app, "/repo/" + quoted(EXPLORE))  # main knows no such card
    assert "<rp-band" in page and "这张卡现在" not in page

    def boom(*a, **k):
        raise RuntimeError("no records")

    monkeypatch.setattr(app.home, "view", boom)
    _, page = get(app, "/repo/" + quoted(EXPLORE))
    assert 'data-kind="explore"' in page and "这张卡现在" not in page


# ------------------------------------------------------------------ tables on a small screen (G284)
def test_the_page_s_script_is_whole_and_reads_numbers_and_words_apart(tmp_path):
    """The script runs as it is sent; what it does to a table is looked at in a browser, not here."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    found = re.search(r"NUM=(/.*?/);", layer._SCRIPT)[1]
    probe = (
        f"new Function({json.dumps(layer._SCRIPT)});const N={found};"
        "const yes=['0.42','−14.3%','2008','1,204','0.3 ~ 0.5','+2.1%/−3.0%'],no=['共 8 次','—','R1','夏普 0.4'];"
        "if(!yes.every(x=>N.test(x))||no.some(x=>N.test(x)))process.exit(1)"
    )
    (tmp_path / "probe.js").write_text(probe, encoding="utf-8")
    subprocess.run([node, str(tmp_path / "probe.js")], check=True)


def test_two_legends_that_lie_over_each_other_are_parted_on_a_phone(tmp_path):
    """The books' names go below the holdings' names, the chart grows by as much, and a chart that will not part is left."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    names = re.search(
        r"function names\(e\).*?(?=\nfunction legends)", layer._SCRIPT, re.S
    )
    probe = """
    let calls=[],innerWidth=375;const window={Plotly:{relayout:(e,u)=>{calls.push(u);return {then(){}}}}},charts=()=>{};
    %s
    const box=(top,height)=>({getBoundingClientRect:()=>({top,height,bottom:top+height})});
    const chart=(books,held)=>({_fullLayout:{height:1000,legend:{y:-0.24},_size:{h:600}},on(){},
      querySelector:s=>s.includes('legend2')?box(...held):box(...books)});
    const over=chart([800,120],[700,150]),apart=chart([900,120],[700,150]);
    names(apart);if(calls.length)process.exit(1);
    names(over);if(calls.length!==1||calls[0].height!==1068||Math.abs(calls[0]['legend.y']+0.24+68/600)>1e-9)process.exit(2);
    names(over);names(over);names(over);if(calls.length!==2)process.exit(3);
    innerWidth=1280;names(chart([800,120],[700,150]));if(calls.length!==2)process.exit(4);
    """
    (tmp_path / "probe.js").write_text(probe % names[0], encoding="utf-8")
    subprocess.run([node, str(tmp_path / "probe.js")], check=True)


def test_small_print_is_lifted_to_13_px_and_charts_and_formulas_are_left_alone(
    tmp_path,
):
    node = shutil.which("node")
    if not node:
        pytest.skip("no node here")
    start = layer._SCRIPT.index("function small(){")
    code = layer._SCRIPT[
        start : layer._SCRIPT.index("\n", layer._SCRIPT.index("k.forEach", start))
    ]
    probe = """
    function px(v){return parseFloat(v)||0}
    function el(size,inside){return {size:size,style:{},closest:function(s){return inside&&s.indexOf(inside)>=0}}}
    var els=[el(12),el(12.5),el(13),el(16),el(10,'svg'),el(9,'sup'),el(11,'mjx-container')];
    var nodes=els.map(function(e){return {textContent:'字',parentElement:e}});nodes.push({textContent:' ',parentElement:el(8)});
    var i=0,document={body:{},createTreeWalker:function(){return {nextNode:function(){return nodes[i++]||null}}}};
    function getComputedStyle(e){return {fontSize:e.size+'px'}}
    %s
    small();
    var got=els.map(function(e){return e.style.fontSize||''}).join();
    if(got!=='13px,13px,,,,,'){console.error(got);process.exit(1)}
    """
    (tmp_path / "probe.js").write_text(probe % code, encoding="utf-8")
    subprocess.run([node, str(tmp_path / "probe.js")], check=True)


def test_a_box_that_filled_its_column_still_does_when_the_desk_takes_its_margins(
    tmp_path,
):
    """The desk takes 32 px from the column: a box just under the rule's 80% was just over it and stopped short."""
    node = shutil.which("node")
    if not node:
        pytest.skip("no node here")
    script = layer._SCRIPT.replace("%WIDE%", "1101")
    room = script[
        script.index("function room(e){") : script.index("function prose(e){")
    ]
    start = script.index("function cols(late){")
    cols = script[
        start : script.index("\n document.querySelectorAll('body :is(p,ul", start)
    ]
    probe = """
    function px(v){return parseFloat(v)||0}
    %s
    %s}
    function own(){return true}
    function style(o){return Object.assign({display:'block',columnCount:'auto',paddingLeft:'0px',paddingRight:'0px',
      maxWidth:'none',float:'none',borderLeftWidth:'0px',backgroundColor:'rgba(0, 0, 0, 0)'},o)}
    var BUSY='table',R={},desk,added,box,innerWidth=1101;
    var document={documentElement:R,querySelectorAll:function(){return [box]}};
    function getComputedStyle(e){return e===R?style({paddingRight:desk+'px'}):e.s}
    function run(pad){desk=pad;added=[];box={offsetWidth:820,offsetHeight:40,childNodes:[],closest:function(){return null},
      parentElement:{clientWidth:1046-2*pad,s:style({})},classList:{add:function(c){added.push(c)}},
      s:style({maxWidth:'784px',borderLeftWidth:'4px'})};cols();return added.join()}
    var got=[run(16),run(0)];box=null;
    if(got[0]!=='rp-box'||got[1]!=='rp-box'){console.error(got);process.exit(1)}
    """
    (tmp_path / "probe.js").write_text(probe % (room, cols), encoding="utf-8")
    subprocess.run([node, str(tmp_path / "probe.js")], check=True)


def test_a_box_with_a_bar_keeps_it_straight_and_a_table_with_no_head_room_gets_no_fill(
    tmp_path,
):
    node = shutil.which("node")
    if not node:
        pytest.skip("no node here")
    script = layer._SCRIPT
    code = script[script.index("function boxes(){") : script.index("function room(e){")]
    probe = """
    function px(v){return parseFloat(v)||0}
    function el(s){var c=[];return {s:s,c:c,classList:{add:function(n){c.push(n)}}}}
    var bar=el({borderLeftWidth:'4px',borderTopWidth:'0px'}),framed=el({borderLeftWidth:'4px',borderTopWidth:'1px'}),
        plain=el({borderLeftWidth:'0px',borderTopWidth:'0px'});
    function table(pad){var t=el({});t.querySelector=function(){return pad===null?null:{s:{paddingLeft:pad}}};return t}
    var bare=table('0px'),roomy=table('7px'),headless=table(null);
    var document={querySelectorAll:function(sel){return sel==='body table'?[bare,roomy,headless]:[bar,framed,plain]}};
    function getComputedStyle(e){return e.s}
    %s
    boxes();
    var got=[bar,framed,plain,bare,roomy,headless].map(function(e){return e.c.join()}).join('|');
    if(got!=='rp-bar|||rp-bare||'){console.error(got);process.exit(1)}
    """
    (tmp_path / "probe.js").write_text(probe % code, encoding="utf-8")
    subprocess.run([node, str(tmp_path / "probe.js")], check=True)
    style = style_of(made())
    assert "table:where(:not(.rp-bare))" in style and ".rp-bar{" in style


def test_a_notation_table_saved_before_gets_the_phone_blocks_too():
    out = layer.dressed(made().encode(), "a_回测.html", "backtest").decode()
    assert "html.rp body .notation td:nth-child(2)::before" in out
    assert "左右滑动看全表" in out


# ------------------------------------------------------------------ look B over a saved page (G272, DX202)
def style_of(page, rel="a_回测.html"):
    out = layer.dressed(page.encode(), rel, "backtest").decode()
    return re.search(r"<style>(\s*html\.rp\{.*?)</style>", out, re.S)[1]


def test_a_saved_page_is_a_sheet_on_the_desk_and_its_band_lines_up_with_it():
    out = layer.dressed(made().encode(), "a_回测.html", "backtest").decode()
    style = style_of(made())
    assert f"html.rp{{background:{page_look.DESK['--desk-ground']};" in style
    assert "border-radius:36px" in style and "display:flow-root" in style
    assert f"html.rp body{{color:{page_look.INK}}}" in style
    assert not re.search(r"%[A-Z0-9]+%", style)  # every stand-in was filled
    assert (
        page_look.BAND_GUTTER in out
    )  # the band's words start where the sheet's words start
    assert f"margin:0 -{page_look.DESK_MARGIN}px {page_look.DESK_MARGIN}px" in style


@pytest.mark.parametrize(
    "head, rel",
    [
        (
            "<style>:root{--desk-ground:#dbe4ee}</style>",
            "a_复核.html",
        ),  # draws a desk of its own
        (
            "<style>@media (prefers-color-scheme:dark){body{color:#e6edf3}}</style>",
            "a_复核.html",
        ),
        ("", "研究页面重做_方案.html"),  # left out of the width rule
    ],
)
def test_a_page_with_a_look_of_its_own_keeps_it(head, rel):
    style = style_of(made(head=head), rel)
    assert "html.rp{background:" not in style and "border-radius:36px" not in style


def test_a_dark_look_of_the_page_s_own_stands_in_the_dark():
    """The house ink on the dark ground of such a page could not be read."""
    style = style_of(
        made(
            head="<style>@media (prefers-color-scheme:dark){body{background:#0d1117}}</style>"
        )
    )
    assert (
        f"@media (prefers-color-scheme:light){{html.rp body{{color:{page_look.INK}}}"
        in style
    )
    assert style.count(f"html.rp body{{color:{page_look.INK}}}") == 1


def test_a_script_that_only_names_a_dark_scheme_is_no_dark_look():
    """The chart library in most pages names one in a sheet that it writes itself: those pages get the sheet too."""
    words = "@media (prefers-color-scheme:light){.m{}} --desk-ground"
    assert "html.rp{background:" in style_of(
        made(f'<script>var css="{words}";</script><p>正文</p>')
    )


# ------------------------------------------------------------------ the look
def _luminance(colour):
    rgb = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a, b):
    high, low = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize("key", page_look.LOOKS)
def test_the_words_the_sign_and_the_edge_can_be_read(key):
    look = page_look.LOOKS[key]
    assert contrast(look.words, look.ground) >= 4.5
    assert contrast(look.sign, look.ground) >= 3 or look.solid
    edge = look.ground if look.solid else look.sign
    assert contrast(edge, "#ffffff") >= 3


def test_text_and_links_can_be_read_on_white():
    assert contrast(page_look.INK, "#ffffff") >= 7
    assert contrast(page_look.LINK, "#ffffff") >= 4.5
    desk = page_look.DESK  # a table's head and a fold's line on a saved page
    assert contrast(desk["--desk-ink2"], desk["--desk-fill"]) >= 4.5
    assert contrast(desk["--desk-accent-dark"], desk["--desk-accent-soft"]) >= 4.5


def test_no_css_variable_is_set_or_read():
    """Old pages define --ink and --soft of their own: a band that set them turned one of their boxes dark."""
    css = (
        layer._STYLE
        + layer._WORDS
        + layer._DESK
        + page_look._CSS
        + page_look._SHEET_CSS
    )
    css += "".join(f".band{{background:{x.ground}}}" for x in page_look.LOOKS.values())
    assert not re.search(r"(?<![\w-])--[\w-]+\s*:", css)
    assert "var(" not in css


# ------------------------------------------------------------------ speed
def test_a_large_page_is_dressed_fast():
    script = "<script>" + "var a='</head><title>';\n" * 200_000 + "</script>"
    text = made("<p>x</p>" * 20_000, head=script).encode()
    assert len(text) > 4_000_000
    start = time.perf_counter()
    out = layer.dressed(text, "2026-12-01_IDEA-301_甲_回测.html", "backtest")
    assert (
        time.perf_counter() - start < 1.0
    )  # a few ms here; the bound catches a slow loop
    assert b"<title>\xe5\x9b\x9e\xe6\xb5\x8b" in out
