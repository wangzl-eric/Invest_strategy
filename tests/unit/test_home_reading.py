"""研报探索 (G298): the column of research reports on the home page. Every note here is made up and says so."""

import argparse
import json
from datetime import datetime

import pytest
import yaml

from alpha_research.research_pack.home import cli, friends, page, reading, server
from alpha_research.research_pack.home.gitsrc import SGT
from core import paths

from .test_home_friends import everything, site  # noqa: F401 (the fixture)

pytestmark = pytest.mark.unit
NOW = datetime(2026, 12, 24, 15, 0, tzinfo=SGT)
MARK = "假的例子暗号九九"  # must never leave this computer


def note(n=1, **kw):
    base = dict(
        id=f"R-{n:04d}",
        library=f"media_{n}",
        file=f"reading/files/fake{n}.pdf",
        text=f"reading/files/fake{n}.txt",
        title=f"假的例子 原题{n} {MARK}",
        house="假的例子机构",
        date="2026-05-12",
        read=f"2026-12-{20 + n}",
        pages=34,
        kind="系统策略",
        topic=["趋势", "组合和仓位"],
        title_zh=f"假的例子：第{n}份讲什么",
        asks=f"假的例子：想回答什么 {MARK}",
        how=[{"zh": "假的例子：怎么做的", "p": 7}],
        found=[{"zh": "假的例子：发现了什么", "p": None}],
        trust=[{"zh": "假的例子：没有扣成本", "good": False}],
        use=[{"zh": "假的例子：对我们的用处", "lesson": "L-01", "idea": "A"}],
        verdict="有做法",
        why="假的例子：为什么留下",
    )
    base.update(kw)
    return base


def lesson(key="L-01", **kw):
    base = dict(
        id=key,
        topic="组合和仓位",
        zh=f"假的例子：做法{key} {MARK}",
        they="假的例子：他们怎么做",
        why="假的例子：为什么有道理",
        ours="假的例子：我们怎么做",
        where="alpha_research/research_pack/home/reading.py:10",
        next="值得试",
        next_zh="假的例子：下一步",
        doubts="假的例子：哪里可能不对",
        seen=["R-0001", "R-0002"],
    )
    base.update(kw)
    return base


def idea(key="A", **kw):
    base = dict(
        id=key,
        zh=f"假的例子：想法{key} {MARK}",
        who_pays="假的例子：付钱的人",
        stops="假的例子：停的条件",
        state="草稿",
        card=None,
        why="假的例子：原因",
        seen=["R-0001"],
    )
    base.update(kw)
    return base


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = (
        value if isinstance(value, str) else yaml.safe_dump(value, allow_unicode=True)
    )
    path.write_text(text, encoding="utf-8")


def fill(data):
    """A made-up private folder: two notes with their files, lessons, ideas, a skipped report and machine notes."""
    private, here = (
        data / "research_feed/private",
        data / "research_feed/private/reading",
    )
    for n in (1, 2):
        dump(here / f"reports/R-{n:04d}.yaml", note(n))
        dump(here / f"files/fake{n}.txt", MARK)
        (here / f"files/fake{n}.pdf").write_bytes(f"%PDF-fake-{n}".encode())
    dump(
        here / "lessons.yaml",
        [
            lesson("L-01", next="不用改"),
            lesson("L-02", next="值得试"),
            lesson("L-03", next="要你定"),
        ],
    )
    dump(
        here / "ideas.yaml",
        [idea("A", state="已成卡", card="IDEA-205"), idea("B", state="不做")],
    )
    dump(
        here / "skipped.yaml",
        {"media_8": {"zh": "假的例子：只是周报", "by": "研究员", "on": "2026-12-24"}},
    )
    catalog = {
        "media_1": {"title": "假的例子 细读过的", "day": "2026-12-23", "stem": "s1"},
        "media_8": {"title": f"假的例子 机器读过的 {MARK}", "day": "2026-12-23", "stem": "s8"},
        "media_9": {"title": "假的例子 还没有机器笔记", "day": "2026-12-23", "stem": "s9"},
        "media_10": {"title": "假的例子 只在目录里", "day": "2026-12-23"},
    }
    dump(private / "ideas/catalog.json", json.dumps(catalog, ensure_ascii=False))
    for stem in ("s1", "s8"):
        dump(private / f"ideas/reports/2026-12-23/{stem}.idea.md", MARK)
    return here


@pytest.fixture
def app(site, tmp_path):  # noqa: F811 (site is the imported fixture)
    reports = tmp_path / "reports"
    reports.mkdir()
    return server.App(site, tmp_path / "data", reports)


def shown(app, path="/reading"):
    status, _, body = app.get(path)
    assert status == 200, (path, body[:200])
    return body.decode()


# ------------------------------------------------------------------ reading the files
def test_the_three_forms_and_the_machine_notes_are_read(tmp_path):
    fill(tmp_path)
    s = reading.load(tmp_path)
    assert s.broken == []
    assert [n["id"] for n in s.notes] == ["R-0002", "R-0001"]  # newest read first
    assert [x["id"] for x in s.lessons] == ["L-03", "L-02", "L-01"]  # owner's first
    assert [x["id"] for x in s.ideas] == ["A", "B"]
    assert s.skipped == {"media_8": "假的例子：只是周报"}
    # not the one read in full, not the one without a machine note
    assert [r["library"] for r in s.machine] == ["media_8"]


def test_the_catalogue_is_read_again_when_it_changes(tmp_path):
    fill(tmp_path)
    assert len(reading.load(tmp_path).machine) == 1
    private = tmp_path / "research_feed/private"
    catalog = json.loads((private / "ideas/catalog.json").read_text(encoding="utf-8"))
    catalog["media_11"] = {"title": "假的例子 新来的", "day": "2026-12-24", "stem": "s11"}
    dump(private / "ideas/catalog.json", json.dumps(catalog, ensure_ascii=False))
    dump(private / "ideas/reports/2026-12-24/s11.idea.md", "假的例子")
    assert [r["library"] for r in reading.load(tmp_path).machine] == [
        "media_11",
        "media_8",
    ]


def test_the_page_shows_what_the_notes_say(app, tmp_path):
    fill(tmp_path / "data")
    text = shown(app)
    assert "细读 2 份，学到 3 条做法，留下 1 个想法；另外机器初读 1 份。" in text
    assert "只在这台电脑上看得到" in text
    for words in (
        "假的例子：他们怎么做",
        "假的例子：付钱的人",
        "假的例子：想回答什么",
        "第 7 页",
        "要打折",
        "机器初读",
        "看过以后没有细读：假的例子：只是周报",
        "看过以后决定不做的 1 个",
        "来自 2 份研报",
    ):
        assert words in text, words
    assert 'href="/topic/IDEA-205"' in text and 'href="#R-0001"' in text
    assert 'href="/reading/file/reading/files/fake1.pdf"' in text
    assert text.index('id="L-03"') < text.index('id="L-02"') < text.index('id="L-01"')
    assert text.index('id="R-0002"') < text.index('id="R-0001"')
    assert '<a aria-current="page" href="/reading">研报探索</a>' in text


def test_what_waits_for_the_owner_is_open_and_the_rest_says_its_next_step(
    app, tmp_path
):
    here = fill(tmp_path / "data")
    text = shown(app)
    assert '<details id="L-03" open>' in text
    assert '<details id="L-02">' in text and '<details id="L-01">' in text
    assert text.count("下一步：假的例子：下一步") == 3  # each said once
    assert "要你定 1 条，值得试 1 条，不用改 1 条。" in text
    # a point opens the original at its page; a use leads to its lesson and its idea
    assert 'href="/reading/file/reading/files/fake1.pdf#page=7"' in text
    assert 'href="#idea-A"' in text and 'id="idea-A"' in text
    dump(here / "reports/R-0001.yaml", note(1, file=None, verdict="两样都有"))
    text = shown(app)
    assert "fake1.pdf" not in text and '<span class="rh-rdp">第 7 页</span>' in text
    assert "有做法，也有想法" in text and "两样都有" not in text


def test_words_of_a_note_are_text_and_never_markup(app, tmp_path):
    here = fill(tmp_path / "data")
    dump(
        here / "reports/R-0001.yaml",
        note(1, title_zh="<img src=x onerror=alert(1)>", asks='假的例子 class=x "y"'),
    )
    text = shown(app)
    assert "<img src=x" not in text and "&lt;img src=x" in text
    assert "假的例子 class=x &quot;y&quot;" in text


def test_an_empty_folder_says_so_in_one_line_each(app, tmp_path):
    (tmp_path / "data/research_feed/private/reading").mkdir(parents=True)
    text = shown(app)
    for words in ("还没有学到的做法。", "还没有留下的想法。", "还没有细读的研报。"):
        assert words in text
    assert "没写好" not in text


# ------------------------------------------------------------------ broken files
def test_a_broken_file_shows_one_plain_line_and_nothing_fails(app, tmp_path):
    here = fill(tmp_path / "data")
    dump(here / "reports/R-0003.yaml", "id: [unterminated")
    short = note(4)
    del short["verdict"]
    dump(here / "reports/R-0004.yaml", short)
    dump(here / "reports/R-0005.yaml", note(5, kind="没见过的类型", topic="趋势"))
    dump(here / "reports/R-0006.yaml", note(7))  # the id of another file
    dump(here / "reports/R-0008.yaml", "- only a list\n")
    dump(here / "reports/R-0009.yaml", "date: 2026-13-45\n")  # no such day
    dump(here / "lessons.yaml", [lesson("L-01"), lesson("L-02", next="也许"), "x"])
    dump(here / "ideas.yaml", "a: mapping\n")
    dump(here / "skipped.yaml", {"media_8": {"by": "研究员"}})
    dump(tmp_path / "data/research_feed/private/ideas/catalog.json", "{half")
    s = reading.load(tmp_path / "data")
    names = [which for which, _ in s.broken]
    assert names == [
        "R-0003.yaml",
        "R-0004.yaml",
        "R-0005.yaml",
        "R-0006.yaml",
        "R-0008.yaml",
        "R-0009.yaml",
        "lessons.yaml 第 2 条",
        "lessons.yaml 第 3 条",
        "ideas.yaml",
        "skipped.yaml 的 media_8",
        "catalog.json",
    ]
    said = dict(s.broken)
    assert said["R-0004.yaml"] == "缺 verdict"
    assert said["R-0005.yaml"] == "kind、topic 的写法或用词不对"
    text = shown(app)
    assert f"有 {len(names)} 处笔记没写好" in text
    for which in names:
        assert text.count(f"<li>{which}：") == 1
    assert "假的例子：第2份讲什么" in text and 'id="L-01"' in text  # the good ones stay
    assert "假的例子：第4份讲什么" not in text


# ------------------------------------------------------------------ the original file
def test_the_route_serves_only_a_pdf_that_a_note_names(app, tmp_path):
    here = fill(tmp_path / "data")
    private = tmp_path / "data/research_feed/private"
    status, kind, body = app.get("/reading/file/reading/files/fake1.pdf")
    assert (status, kind, body) == (200, "application/pdf", b"%PDF-fake-1")

    (here / "files/nobody.pdf").write_bytes(b"%PDF-nobody")
    (tmp_path / "data/research_feed/outside.pdf").write_bytes(b"%PDF-outside")
    (here / "files/link.pdf").symlink_to(tmp_path / "data/research_feed/outside.pdf")
    refused = {
        3: "../outside.pdf",
        4: str(tmp_path / "data/research_feed/outside.pdf"),
        5: "reading/files/link.pdf",  # points out of the folder
        6: "reading/files/fake1.txt",  # named, but no PDF
        7: "reading/files/gone.pdf",
    }
    for n, rel in refused.items():
        dump(here / f"reports/R-{n:04d}.yaml", note(n, file=rel))
    for rel in [
        *refused.values(),
        "reading/files/nobody.pdf",  # no note names it
        "reading/files/../files/fake1.pdf",
        "reading/files/%2e%2e/files/fake1.pdf",
        "",
    ]:
        status, _, body = app.get("/reading/file/" + rel)
        assert status == 404 and b"%PDF" not in body, rel
    assert (private / "reading/files/fake1.txt").is_file()
    assert "没有可以打开的原文文件" in shown(app)  # and the page offers no dead link
    assert 'href="/reading/file/reading/files/link.pdf"' not in shown(app)


def test_without_the_folder_there_is_no_page_and_no_file(app, tmp_path):
    private = tmp_path / "data/research_feed/private"
    (private / "other").mkdir(parents=True)
    (private / "other/x.pdf").write_bytes(b"%PDF-x")
    for path in ("/reading", "/reading/file/other/x.pdf", "/reading/file/x.pdf"):
        assert app.get(path)[0] == 404, path
    assert reading.original(tmp_path / "data", "other/x.pdf") is None


# ------------------------------------------------------------------ the menu
LIVE = ("/", "/embed", "/topic/IDEA-205", "/findings", "/basket")


def test_the_entry_follows_the_findings_on_every_live_page(app, tmp_path):
    for path in LIVE:
        assert "研报探索" not in shown(app, path), path
    (tmp_path / "data/research_feed/private/reading").mkdir(parents=True)
    for path in LIVE:
        text = shown(app, path)
        assert text.count('href="/reading">研报探索</a>') == 1, path
        assert text.split('href="/reading"')[0].endswith("发现库</a><a "), path


def test_a_saved_copy_has_no_entry(app, tmp_path):
    fill(tmp_path / "data")
    assert "研报探索" in shown(app, "/")  # the server offers it, and only the server
    v = app.home.view(NOW)
    assert "研报探索" not in page.home(v, app.links(page.BASE, v), live=False)
    # made outside a request, after one: the offer does not stay
    assert "研报探索" not in page.home(v, app.links("", v))


def test_the_friends_edition_holds_neither_page_nor_link_nor_word(app, tmp_path):
    fill(tmp_path / "data")
    live = shown(app)
    assert MARK in live and "研报探索" in live  # the test can fail
    with reading.offered(tmp_path / "data"):  # even while a live page is being made
        s, bad = friends.export(app.home, tmp_path / "out", NOW)
    assert bad == []
    got = everything(tmp_path / "out")
    assert got and not any("reading" in name.lower() for name in got)
    for name, text in got.items():
        for never in (MARK, "假的例子", "研报探索", "/reading", "research_feed"):
            assert never not in text, (name, never)


# ------------------------------------------------------------------ the command
def command(*argv):
    parser = argparse.ArgumentParser()
    cli.add_parser(parser.add_subparsers())
    return cli.run(parser.parse_args(["home", "reading", *argv]))


def test_the_commands_exit_codes(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(paths, "shared_path", lambda *p: tmp_path.joinpath(*p))
    assert command("--check") == 2 and command() == 2  # no folder: not checked
    here = fill(tmp_path / "data")
    capsys.readouterr()
    assert command("--check") == 0
    out = capsys.readouterr().out
    assert "notes 2, lessons 3, ideas 2" in out and "OK: 0 problem(s)" in out

    dump(here / "lessons.yaml", [lesson(where="docs/guides/no_such_file.md:3 的那一段")])
    assert command() == 0  # without --check it only tells
    assert command("--check") == 1
    out = capsys.readouterr().out
    assert "GONE   L-01: docs/guides/no_such_file.md" in out

    dump(here / "lessons.yaml", [lesson(where=None, seen=["R-0077"])])
    dump(here / "reports/R-0003.yaml", "id: [unterminated")
    assert command("--check") == 1
    out = capsys.readouterr().out
    assert "BROKEN R-0003.yaml" in out and "R-0077" in out
    assert MARK not in out and "假的例子" not in out  # ids and field names only
