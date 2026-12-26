"""Every page of the research site fills the window on a computer (G294). Read from the style sheets, no browser."""

import re
import subprocess

import pytest

from alpha_research.research_pack import index
from alpha_research.research_pack.home import (
    basket,
    findings_view,
    layer,
    mdhtml,
    page,
    wide,
)
from core.paths import repo_root
from knowledge.shared import page_look

ROOT = repo_root()
CAP = re.compile(r"(?<![-\w])(?:max-)?width:\s*(\d+)px")
#: what holds only words, or one formula: it keeps a readable line on purpose
WORDS = {"p", "blockquote", ".note", ".concl", "ol.toc", "ol.steps", "ul.txtlist", ".f"}


def rules(css):
    """(selector, declarations) of a style sheet outside its media blocks."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"@media[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", css)
    return re.findall(r"([^{}]+)\{([^{}]*)\}", css)


def caps(css, low=700):
    """The selectors a sheet holds at a width between ``low`` and the shared one."""
    out = set()
    for names, body in rules(css):
        got = CAP.search(body)
        if got and low <= int(got.group(1)) < page_look.MOST:
            out |= {n.strip() for n in names.split(",")}
    return out


def test_the_home_tabs_and_the_card_page_have_no_cap_left_on_a_wide_screen():
    held = caps(page.CSS) | caps(findings_view.CSS) | caps(basket.CSS)
    freed = re.search(r"([^{}]+)\{ max-width: none;", wide.CSS).group(1)
    assert held == {
        ".rh .rh-top .rh-in",
        ".rh .rh-panes",
    }, "a new cap: free it in home/wide.py"
    assert all(h in freed for h in held)
    assert wide.CSS in page.CSS
    assert not caps(index.CSS)


def test_a_phone_and_a_tablet_keep_their_page():
    for css in (wide.CSS, page_look.wide_css()):
        assert rules(css) == [] or all(not names.strip() for names, _ in rules(css))
        assert set(re.findall(r"min-width:\s*(\d+)px\)", css)) >= {
            str(page_look.WIDE_FROM)
        }
        assert (
            min(int(n) for n in re.findall(r"@media \(min-width:\s*(\d+)px\)", css))
            > 1100
        )


def test_every_committed_page_is_capped_only_by_what_the_shared_rule_frees():
    names = subprocess.run(
        ["git", "ls-files", "-z", "*.html"], cwd=ROOT, capture_output=True, check=True
    ).stdout
    free = {"body", *page_look.COLUMNS}
    lost = {}
    for rel in filter(None, names.decode("utf-8").split("\0")):
        if any(part in rel for part in layer.NOT_WIDE) or not (ROOT / rel).exists():
            continue
        text = (ROOT / rel).read_text(encoding="utf-8", errors="replace")
        held = set().union(
            *map(caps, re.findall(r"<style[^>]*>(.*?)</style>", text, re.S)), set()
        )
        held = {h.replace("#zh-front+", "") for h in held} - free - WORDS
        if held:
            lost[rel] = held
    assert (
        not lost
    ), "add the wrapper to page_look.COLUMNS, or the page to layer.NOT_WIDE with its reason"


@pytest.mark.parametrize(
    "rel, wants",
    [("a/2026-12-24_IDEA-301_试_回测.html", True), ("a/研究页面重做_方案.html", False)],
)
def test_a_dressed_report_gets_the_shared_rule_unless_it_is_left_out(rel, wants):
    blob = b"<!doctype html><html><head><title>t</title></head><body><main><p>x</p></main></body></html>"
    got = layer.dressed(blob, rel, "backtest").decode("utf-8")
    assert (page_look.wide_css("html.rp") in got) is wants
    assert (f"innerWidth<{page_look.WIDE_FROM}" in got) is wants
    assert not re.search(r"%(WIDE|LINE|FONT|INK|LINK)%", got)


def test_a_page_converted_from_now_on_is_wide_by_itself():
    assert page_look.wide_css() in mdhtml.render("# 标题\n\n正文", "a/b.md", None)[0]
    assert all(reason for reason in layer.NOT_WIDE.values())


def test_the_words_of_a_report_use_the_right_half_too():
    """A line stays short, so the words of a wide report stand in two columns and beside their picture (G294)."""
    blob = b"<!doctype html><html><head><title>t</title></head><body><main><p>x</p></main></body></html>"
    got = layer.dressed(blob, "a/2026-12-24_IDEA-301_x_backtest.html", "backtest")
    left = layer.dressed(blob, "a/研究页面重做_方案.html", "backtest")
    wants = f"function cols(late){{if(innerWidth<{page_look.WIDE_FROM})return;"
    assert wants.encode() in got and wants.encode() not in left
    assert b"k.length===1||h>9*l" in got, "a few short paragraphs stay whole"
    outside = " ".join(names for names, _ in rules(layer._STYLE))
    assert not re.search(r"rp-(cols|box|side|in)\b", outside), "a phone keeps its page"


def test_what_is_said_under_a_curve_stands_apart_from_it():
    got = page._beside(
        '<div class="bcw">c</div><p class="read">r</p><p class="mute small">m</p>'
    )
    assert got == (
        '<div class="tfig"><div class="bcw">c</div></div>'
        '<div class="tnote"><p class="read">r</p><p class="mute small">m</p></div>'
    )
    assert (
        page._beside("only") == '<div class="tfig">only</div><div class="tnote"></div>'
    )
