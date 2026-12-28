"""A Markdown report as an HTML page, same content (G224, owner decision DX173).

Every card shows one HTML report. Where a card's EDA or test exists only as Markdown, this turns that Markdown into the
page: format only, no number or sentence changed, the figures it references embedded, formulas drawn by MathJax (as the
other pages of the repo do).

A page whose Markdown is English opens with a Chinese front (G284, ``zh_front.py``): the answer and what was asked, then
the English original, folded and word for word the same. A figure the front shows is not embedded a second time. A page
this module did not make gets its front as one marked section and nothing else of it changes (:func:`put_front`).

The page is written beside the Markdown, under a standard name (``日期_IDEA-编号_短名_数据探索.html`` for an ``eda.md``,
``..._筛选.html`` for a spec's ``report.md``, ``..._回测.html`` for a pool's; G246), and carries the Markdown's file name and
SHA-256 in meta tags, and that of its front. So a later run finds its own page again, a changed Markdown is seen as stale (``home check
--reports``) and ``home pages --convert`` re-writes it. A page without those tags is somebody's own page and is never
overwritten.
"""

from __future__ import annotations

import base64
import collections
import hashlib
import html
import mimetypes
import posixpath
import re
import struct
import subprocess
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Callable, Dict, List, Optional, Sequence, Tuple
from urllib.parse import quote

import mistune
from mistune.renderers.html import HTMLRenderer

from knowledge.shared import page_look

if TYPE_CHECKING:
    from alpha_research.research_pack.home.zh_front import Front

GITHUB = "https://github.com/wangzl-eric/Invest_strategy"
MARK = "source-sha256"
_MARK = re.compile(rf'<meta name="{MARK}" content="([0-9a-f]{{64}})"')
SOURCE = "source-file"
_SOURCE = re.compile(rf'<meta name="{SOURCE}" content="([^"/]+)"')
FRONT = "front-sha256"
_FRONT = re.compile(rf'<meta name="{FRONT}" content="([0-9a-f]{{64}})"')
_SKIP = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|#|//)", re.I)


def digest(markdown: str) -> str:
    return hashlib.sha256(markdown.encode("utf-8")).hexdigest()


def converted_from(page_html: str) -> Optional[str]:
    """The SHA-256 a converted page was made from, or None for a page this module did not write."""
    m = _MARK.search(page_html[:4000])
    return m[1] if m else None


def source_of(page_html: str) -> Optional[str]:
    """The name of the Markdown file a converted page was made from, when the page says."""
    m = _SOURCE.search(page_html[:4000])
    return html.unescape(m[1]) if m else None


def front_of(page_html: str) -> Optional[str]:
    """The SHA-256 of the Chinese front a page carries, None when it carries none."""
    m = _FRONT.search(page_html[:4000]) or _SECTION.search(page_html)
    return m[1] if m else None


def is_copy_of_sibling(page: Path) -> bool:
    """True for a page this module made from the Markdown that still stands beside it, unchanged since (the page's
    stored SHA-256 is the Markdown's). Such a page is the Markdown in another format: its notation, if any, is the
    Markdown's, so the notation-table hook (``knowledge.shared.notation``) does not ask it for another (G224).
    """
    page = Path(page)
    try:
        text = page.read_text(encoding="utf-8", errors="replace")
        stored = converted_from(text)
        name = source_of(text)
        md = page.parent / name if name else page.with_suffix(".md")
        return (
            bool(stored)
            and md.is_file()
            and digest(md.read_text(encoding="utf-8")) == stored
        )
    except OSError:
        return False


def slug(text: str) -> str:
    """The anchor GitHub gives a heading, so that links inside the Markdown keep working."""
    plain = re.sub(r"<[^>]+>", "", html.unescape(text)).strip().lower()
    return re.sub(r"[^\w\- ]", "", plain).replace(" ", "-")


class _Renderer(HTMLRenderer):
    """Headings get GitHub's anchors; local images are embedded; local links go to the file on GitHub."""

    def __init__(self, folder: str, root: Optional[Path]):
        super().__init__(escape=False)
        self.folder, self.root = folder, root
        self.missing: List[str] = []
        self.above: Dict[str, str] = {}  # figures the front shows: repo path -> anchor
        self._seen: Dict[str, int] = {}

    def heading(self, text: str, level: int, **attrs) -> str:
        base = slug(text)
        n = self._seen.get(base, 0)
        self._seen[base] = n + 1
        anchor = base if n == 0 else f"{base}-{n}"
        return f'<h{level} id="{html.escape(anchor)}">{text}</h{level}>\n'

    def _repo_path(self, url: str) -> Optional[str]:
        if _SKIP.match(url):
            return None
        path = posixpath.normpath(
            posixpath.join(self.folder, url.split("#")[0].split("?")[0])
        )
        return None if path.startswith("..") else path

    def image(self, text: str, url: str, title: Optional[str] = None) -> str:
        path = self._repo_path(url)
        alt = html.escape(text)
        if path is None:
            return f'<img src="{html.escape(url)}" alt="{alt}">'
        if path in self.above:
            return f'<a href="#{self.above[path]}">（图：{alt}，见上面）</a>'
        if (
            self.root is None
        ):  # served from origin/main by the home server: the picture is another /repo/ file
            return f'<img src="/repo/{quote(path)}" alt="{alt}">'
        file = self.root / path
        if not file.is_file():
            self.missing.append(path)
            return (
                f'<span class="missing">[figure not found: {html.escape(path)}]</span>'
            )
        kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        data = base64.b64encode(file.read_bytes()).decode()
        cap = f' title="{html.escape(title)}"' if title else ""
        return f'<img src="data:{kind};base64,{data}" alt="{alt}"{cap}>'

    def link(self, text: str, url: str, title: Optional[str] = None) -> str:
        path = self._repo_path(url)
        if path is not None:
            tail = ("#" + url.split("#", 1)[1]) if "#" in url else ""
            here = self.root is None and path.startswith("knowledge/studies/")
            url = (
                f"/repo/{quote(path)}" if here else f"{GITHUB}/blob/main/{quote(path)}"
            ) + tail
        cap = f' title="{html.escape(title)}"' if title else ""
        return f'<a href="{html.escape(url)}"{cap}>{text}</a>'


def _strip(file: Path) -> bool:
    """A picture over five times as wide as it is high: a row of small charts nobody can read at the width of a page."""
    with file.open("rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return False
    wide, high = struct.unpack(">II", head[16:24])
    return wide > 5 * high


class _FrontRenderer(_Renderer):
    """The Chinese front: its own anchors, a mark on every figure, and links to the home page left alone."""

    def heading(self, text: str, level: int, **attrs) -> str:
        return super().heading(text, level).replace('id="', 'id="zh-', 1)

    def image(self, text: str, url: str, title: Optional[str] = None) -> str:
        path, n = self._repo_path(url), len(self.missing)
        img = super().image(text, url, title)
        if path is None or len(self.missing) > n:
            return img
        self.above.setdefault(path, f"zh-fig-{len(self.above) + 1}")
        img = img.replace("<img ", f'<img id="{self.above[path]}" ', 1)
        file = self.root / path if self.root else None
        return f'<span class="wide">{img}</span>' if file and _strip(file) else img

    def link(self, text: str, url: str, title: Optional[str] = None) -> str:
        if url.startswith("/topic/"):
            return f'<a href="{html.escape(url)}">{text}</a>'
        return super().link(text, url, title)


CSS = """
:root{color-scheme:light;--ink:#191919;--ink2:#666;--line:#e7e7e7;--wash:#f6f7f9;--blue:#257de0}
*{box-sizing:border-box}
body{font-family:system-ui,-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;margin:0;background:#fff;
color:var(--ink);line-height:1.6;font-size:16px}
main{max-width:980px;margin:0 auto;padding:28px 20px 60px}
.note{background:var(--wash);border:1px solid var(--line);border-radius:6px;padding:10px 14px;font-size:14px;
color:var(--ink2);margin-bottom:24px}
h1{font-size:28px;line-height:1.25;margin:0 0 12px}
h2{font-size:22px;margin:32px 0 10px;border-bottom:1px solid var(--line);padding-bottom:4px}
h3{font-size:18px;margin:24px 0 8px}h4{font-size:16px}
a{color:var(--blue)}
table{border-collapse:collapse;display:block;overflow-x:auto;margin:12px 0}
th,td{border:1px solid var(--line);padding:5px 9px;text-align:left;vertical-align:top;font-size:14px}
th{background:var(--wash)}
code{background:var(--wash);padding:1px 4px;border-radius:3px;font-size:.92em}
pre{background:var(--wash);padding:12px;overflow-x:auto;border-radius:6px}pre code{background:none;padding:0}
blockquote{border-left:3px solid var(--line);margin:12px 0;padding:2px 14px;color:var(--ink2)}
img{max-width:100%;height:auto}
.missing{color:#b42318}
"""

#: the front's own look; on a phone a wide table of words becomes one card a row
FRONT_CSS = """
#zh-front{line-height:1.75;font-size:16px;max-width:940px;margin:0 auto}
#zh-front h1{font-size:26px;line-height:1.35;margin:0 0 10px}
#zh-front h2{font-size:20px;margin:26px 0 8px}
#zh-front h3{font-size:17px;margin:20px 0 6px}
#zh-front p{margin:8px 0}
#zh-front .answer{font-size:18px;font-weight:600;background:#eef4fd;border-left:4px solid #1553a8;padding:10px 14px;margin:12px 0}
#zh-front table{border-collapse:collapse;display:block;overflow-x:auto;margin:10px 0}
#zh-front th,#zh-front td{border:1px solid #e7e7e7;padding:5px 9px;text-align:left;vertical-align:top;font-size:15px}
#zh-front th{background:#f6f7f9;white-space:nowrap}
#zh-front :is(td.yes,td.no,td.unsure){font-weight:600;white-space:nowrap}
#zh-front td.yes{color:#1a7f37}
#zh-front td.no{color:#b42318}
#zh-front td.unsure{color:#5f5f5f}
#zh-front img{display:block;max-width:100%;height:auto;margin:10px 0}
#zh-front .wide{display:block;overflow-x:auto;margin:10px 0}
#zh-front .wide img{max-width:none;height:280px;margin:0}
#zh-front summary,details.original>summary{cursor:pointer;color:#1553a8}
details.original{border-top:1px solid #e7e7e7;margin-top:32px;padding-top:14px}
details.original>summary{font-size:16px;font-weight:600;padding:8px 0}
#zh-front+details.original>summary{max-width:940px;margin:0 auto}
body>#zh-front{padding-top:20px}
@media(max-width:600px){
#zh-front h1{font-size:22px}
#zh-front table.stack,#zh-front table.stack tbody{display:block;overflow:visible}
#zh-front table.stack thead{display:none}
#zh-front table.stack tr{display:flex;flex-wrap:wrap;gap:2px 10px;border:1px solid #e7e7e7;border-radius:6px;padding:8px 10px;margin:0 0 8px}
#zh-front table.stack td{border:0;padding:0;font-size:15px;flex:1 1 100%}
#zh-front table.stack td.short{flex:0 1 auto}
#zh-front table.stack td:first-child{font-weight:600;flex:1 1 60%;max-width:none;order:-2}
#zh-front table.stack :is(td.yes,td.no,td.unsure){order:-1;flex:0 0 auto;min-width:0;margin-left:auto}
#zh-front table.stack td[data-th]:not(:first-child):not(.yes):not(.no):not(.unsure)::before{content:attr(data-th) "：";color:#666}
}
"""

_MATHJAX = (
    '<script>window.MathJax={tex:{inlineMath:[["\\\\(","\\\\)"]],displayMath:[["$$","$$"]]},svg:{fontCache:"global"}};</script>'
    '<script async src="https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-svg.js"></script>'
)


_PLUGINS = [
    "table",
    "strikethrough",
    "footnotes",
    "math",
    "task_lists",
    "def_list",
    "url",
]
_RULE = re.compile(r"^\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?\s*$")
_PIPE = re.compile(r"(?<!\\)\|")
_WIDE_PIPE = re.compile(r"(?:(?<=\s)|^)\|(?=\s|$)")


def _fit(row: str, n: int) -> str:
    """A table row with exactly ``n`` cells: a bare ``|`` inside a cell (``|r|``) becomes a character, a short row gets
    empty cells. A row this cannot settle is left as it is."""
    text = row.strip()
    inner = text[1:] if text.startswith("|") else text
    if inner.endswith("|") and not inner.endswith("\\|"):
        inner = inner[:-1]
    cells = _PIPE.split(inner)
    if len(cells) > n:
        wide = _WIDE_PIPE.split(
            inner
        )  # a border has a space (or the row's end) on both sides
        if len(wide) != n:
            pair = re.sub(r"\|([^|\n]{1,60}?)\|", "\0\\1\0", inner)
            wide = _PIPE.split(pair)
        if len(wide) != n:
            return row
        cells = [_PIPE.sub("&#124;", c).replace("\0", "&#124;") for c in wide]
    cells += [" "] * (n - len(cells))
    return "|" + "|".join(cells) + "|"


def _safe_tables(markdown: str) -> str:
    """The Markdown with every table row at the width of its header, so that one stray ``|`` does not break the table (the
    file itself is not touched)."""
    lines, fence = markdown.split("\n"), False
    i = 0
    while i < len(lines):
        if lines[i].lstrip().startswith("```"):
            fence = not fence
        rule = lines[i + 1] if i + 1 < len(lines) else ""
        if not fence and "|" in lines[i] and "|" in rule and _RULE.match(rule):
            n = len(_PIPE.split(rule.strip().strip("|")))
            j = i
            while j < len(lines) and "|" in lines[j] and lines[j].strip():
                if j != i + 1:
                    row = lines[j].strip().strip("|")
                    if len(_PIPE.split(row)) != n:
                        lines[j] = _fit(lines[j], n)
                j += 1
            i = j
            continue
        i += 1
    return "\n".join(lines)


#: the words of a 结果 column, each with its colour
_STATE = {
    "达标": "yes",
    "不达标": "no",
    "过": "yes",
    "没过": "no",
    "成立": "yes",
    "不成立": "no",
    "说不清": "unsure",
}


def _label_tables(body: str) -> str:
    """In the front: each cell knows its column's name, a table of words may become cards on a phone, and the word of a
    result gets its colour."""

    def table(m: "re.Match[str]") -> str:
        t = m[0]
        names = [
            re.sub(r"<[^>]+>", "", h)
            for h in re.findall(r"<th[^>]*>(.*?)</th>", t, re.S)
        ]
        longest = 0

        def row(r: "re.Match[str]") -> str:
            nonlocal longest
            k = -1

            def cell(c: "re.Match[str]") -> str:
                nonlocal k, longest
                k += 1
                word = re.sub(r"<[^>]+>", "", c[2]).strip()
                longest = max(longest, len(word))
                name = names[k] if k < len(names) else ""
                state = _STATE.get(word)
                state = state or ("short" if len(word) <= 12 else None)
                cls = f' class="{state}"' if state else ""
                return f'<td{c[1]}{cls} data-th="{html.escape(name)}">{c[2]}</td>'

            return re.sub(r"<td([^>]*)>(.*?)</td>", cell, r[0], flags=re.S)

        t = re.sub(r"<tr>.*?</tr>", row, t, flags=re.S)
        return (
            t.replace("<table>", '<table class="stack">', 1)
            if longest > 14 and len(names) > 2
            else t
        )

    return re.sub(r"<table>.*?</table>", table, body, flags=re.S)


def render_front(
    front: "Front", folder: str, root: Optional[Path]
) -> Tuple[str, List[str], Dict[str, str]]:
    """``(html, missing figures, figures shown)`` of a Chinese front."""
    from alpha_research.research_pack.home import zh_front

    renderer = _FrontRenderer(folder, root)
    body = mistune.create_markdown(renderer=renderer, plugins=_PLUGINS)(
        _safe_tables(front.text)
    )
    body = re.sub(
        r"<p>(结论[：:].*?)</p>", r'<p class="answer">\1</p>', body, count=1, flags=re.S
    )
    body = _label_tables(body)
    if front.draw:  # a formal review: the chart of the card's cover (G287)
        drawn = f'<div class="bcw">{front.draw()}</div>'
        body = re.sub(
            re.escape(zh_front.CHART) + '[^"]*"></div>', lambda m: drawn, body, count=1
        )
    return body, renderer.missing, renderer.above


def render(
    markdown: str,
    repo_path: str,
    root: Optional[Path],
    front: Optional["Front"] = None,
    day: str = "",
) -> Tuple[str, List[str]]:
    """``(page, missing figures)`` for the Markdown file at ``repo_path`` (relative to ``root``), with its Chinese
    ``front`` above it when there is one; ``day`` is the day the original was written.
    """
    from alpha_research.research_pack.home import zh_front

    folder = repo_path.rsplit("/", 1)[0] if "/" in repo_path else ""
    renderer = _Renderer(folder, root)
    top, missing = "", []  # type: str, List[str]
    if front:
        top, missing, renderer.above = render_front(front, folder, root)
    body = mistune.create_markdown(renderer=renderer, plugins=_PLUGINS)(
        _safe_tables(markdown)
    )
    first = re.search(r"^#\s+(.+)$", markdown, re.M)
    title = first[1].strip() if first else repo_path.rsplit("/", 1)[-1]
    src = f"{GITHUB}/blob/main/{quote(repo_path)}"
    english = zh_front.mostly_english(markdown)
    note = (
        f'<div class="note">这一页是 <a href="{src}">{html.escape(repo_path)}</a> 转成的网页。转的时候只变了格式，'
        f"数字和句子照抄，图已嵌进来{'，仍是英文' if english else ''}。</div>"
    )
    marks = (
        f'<meta name="{MARK}" content="{digest(markdown)}">\n'
        f'<meta name="{SOURCE}" content="{html.escape(repo_path.rsplit("/", 1)[-1])}">\n'
    )
    css, lang, script = CSS, "en" if english else "zh-CN", ""
    if front and front.draw:
        from knowledge.shared.book_chart import plotly_script

        script = plotly_script() + "\n"
    if front:
        title, lang, css = front.title, "zh-CN", CSS + FRONT_CSS
        marks += f'<meta name="{FRONT}" content="{digest(front.text)}">\n'
        body = (
            f'<section id="zh-front" lang="zh-CN">\n{top}</section>\n'
            f'<details class="original" lang="{"en" if english else "zh-CN"}">'
            f"<summary>{_original(english, day, markdown)}</summary>\n{note}\n{body}\n</details>"
        )
    else:
        body = f"{note}\n{body}"
    page = (
        f'<!doctype html>\n<html lang="{lang}">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        f"{marks}<title>{html.escape(title)}</title>\n"
        f"<style>{css}{page_look.wide_css()}</style>\n{script}{_MATHJAX}\n</head>\n<body>\n<main>\n{body}\n</main>\n</body>\n</html>\n"
    )
    return page, missing + renderer.missing


#: a dated note put into a report after it was written: "Correction, 2026-12-23", "(note, 2026-12-23)",
#: "2026-12-23 补记", "Paused (lead, 2026-12-27)", "dropped the card for good on 2026-12-27"
_LATER = re.compile(
    r"(?:correct(?:ion|ed)|note|updated?|added|re-?read|paused|dropped|更正|改正|补记|补充)[^\n]{0,40}?(20\d\d-\d\d-\d\d)"
    r"|(20\d\d-\d\d-\d\d)[^\n]{0,12}?(?:correct(?:ion|ed)|note|update|更正|改正|补记|补充)",
    re.I,
)


def later_note(markdown: str, day: str) -> str:
    """The day of the last dated note that came into ``markdown`` after ``day``, or an empty string."""
    days = [a or b for a, b in _LATER.findall(markdown)]
    return max((d for d in days if day and d > day), default="")


def _original(english: bool, day: str, markdown: str = "") -> str:
    """The line of the folded original. It must not say "nothing changed" of a text that got a dated note later."""
    when = f"{day} 写的，" if day else ""
    note = later_note(markdown, day)
    kept = f"后来加过带日期的更正，最近一次 {note}" if note else "原样放在这里"
    return f"{'英文原文' if english else '原文'}（{when}{kept}）"


# ------------------------------------------------- the front of a page this module did not make

_SECTION = re.compile(
    r'<section id="zh-front"[^>]*data-front="([0-9a-f]{64})"[^>]*>.*?</section><!-- /zh-front -->\n?',
    re.S,
)
_BUILT = re.compile(r'<meta name="built-by"[^>]*>')
_NOTE = re.compile(r'<div class="note">这一页是.*?</div>\n?', re.S)
TEARSHEET_LINE = "这是程序自动出的英文成绩单，只列一个组合的收益、回撤和波动，不下结论。它属于哪张卡、说明什么，看那张卡的报告。"


def put_front(
    page: str,
    front: "Front",
    folder: str,
    root: Optional[Path],
    day: str = "",
    fold: bool = True,
) -> Tuple[str, List[str]]:
    """``page`` with its Chinese front as one marked section at the top, in the place of an earlier one. Nothing else of the
    page changes, but for one thing: its English part is folded as on a converted page, once. Where a script built the
    page from an ``eda.md`` (``built-by``) that is what follows the first heading, so the lead's box stays open; on a page
    somebody made it is all of it, unless it holds a lead's box. ``fold=False`` leaves it open (a tear sheet).
    """
    body, missing, _ = render_front(front, folder, root)
    section = (
        f'<section id="zh-front" lang="zh-CN" data-front="{digest(front.text)}">'
        f"<style>{FRONT_CSS}</style>\n{body}</section><!-- /zh-front -->\n"
    )
    page = _SECTION.sub("", page, count=1)
    if _BUILT.search(page[:4000]) and '<details class="original"' not in page:
        start, end = page.find('<h1 id="'), page.rfind("</main>")
        if 0 < start < end and zh_words_low(page[start:end]):
            # the line that says what the English text is stands with it
            note = _NOTE.search(page[:start])
            said = note[0] if note else ""
            page = (
                f'{page[:start].replace(said, "", 1)}<details class="original" lang="en">'
                f"<summary>{_original(True, day)}</summary>\n{said}{page[start:end]}</details>\n{page[end:]}"
            )
    at = re.search(r"<main[^>]*>\n?", page) or re.search(r"<body[^>]*>\n?", page)
    if at:
        cut = at.end()
    else:  # a page without a body tag: after what belongs to its head
        head = re.match(
            r"(?:\s*(?:<!doctype[^>]*>|<html[^>]*>|<head[^>]*>.*?</head>|<meta[^>]*>|<link[^>]*>|<title>.*?</title>"
            r"|<style[^>]*>.*?</style>|<!--.*?-->))*\s*",
            page,
            re.S | re.I,
        )
        cut = head.end() if head else 0
    if fold and '<details class="original"' not in page and "lead-note" not in page:
        ends = [n for n in (page.rfind(x) for x in ("</main>", "</body>")) if n > cut]
        end = ends[0] if ends else len(page)
        if zh_words_low(page[cut:end]):
            page = (
                f'{page[:cut]}<details class="original" lang="en" ontoggle="{_REDRAW}">'
                f"<summary>{_original(True, day)}</summary>\n{page[cut:end]}</details>\n{page[end:]}"
            )
    return page[:cut] + section + page[cut:], missing


#: a chart drawn while its fold was shut has no width: opening the fold tells the page to fit its charts again
_REDRAW = "window.dispatchEvent(new Event('resize'))"
_NOT_TEXT = re.compile(r"<(script|style)\b.*?</\1>|<!--.*?-->|<[^>]+>", re.S | re.I)


def zh_words_low(page_part: str) -> bool:
    from alpha_research.research_pack.home import zh_front

    return zh_front.mostly_english(_NOT_TEXT.sub(" ", page_part))


def over_closed(
    rel: str, page: str, paths: Sequence[str], read: Callable[[str], str]
) -> str:
    """An exploration page as the home server sends it out. One that has to keep its bytes (:func:`closed_to_edits`) cannot
    carry its front, so the server puts the ``eda_zh.md`` that waits in the study's folder over it, as it does with the
    band; the file is not changed. Every other page comes back as it is: it carries its front itself, there is none, or
    the study has more than one exploration page."""
    from alpha_research.research_pack.home import reports, zh_front

    if not rel.endswith("_数据探索.html") or front_of(page) or converted_from(page):
        return page
    here = posixpath.dirname(rel)
    for study in (here, posixpath.dirname(here)):
        if f"{study}/eda_zh.md" not in paths:
            continue
        near = (study, f"{study}/report")
        pages = [
            p
            for p in paths
            if p.endswith("_数据探索.html") and posixpath.dirname(p) in near
        ]
        if pages != [rel]:
            return page
        front = zh_front.front_of_text(read(f"{study}/eda_zh.md"), "eda_zh")
        day = reports._day(posixpath.basename(rel)) or reports._day(rel)
        return put_front(page, front, study, None, day)[0]
    return page


def _tokens(text: str) -> "collections.Counter[str]":
    return collections.Counter(re.findall(r"\d+(?:[.,]\d+)*|[^\W\d_]+", text))


def lost_words(markdown: str, page: str) -> Dict[str, int]:
    """Words and numbers of the Markdown that the page does not show (format only: this must be empty).

    Left out of the Markdown side: link and image targets, image alt text, HTML comments, raw tags, footnote markers, list numbers and
    the language word after a code fence, which a page does not display as text."""
    md = re.sub(r"<!--.*?-->", "", markdown, flags=re.S)
    md = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", md)
    md = re.sub(r"\]\([^)]*\)", "]", md)
    md = re.sub(r"^(\s*```+)[^\n`]*$", r"\1", md, flags=re.M)
    md = re.sub(r"\[\^[^\]]+\]", "", md)  # footnote markers: the page numbers them
    md = re.sub(r"^\s*\d+[.)]\s", "", md, flags=re.M)  # an ordered list's own numbers
    md = re.sub(
        r"</?[A-Za-z][^>]*>", "", md
    )  # raw HTML tags and their attributes are not text
    page = re.sub(  # the Chinese front is not the original: only what stands below it counts
        r'<section id="zh-front".*?</section>\s*(?=<details class="original")',
        "",
        page,
        count=1,
        flags=re.S,
    )
    body = re.search(r"<main>(.*)</main>", page, re.S)
    text = re.sub(
        r'<div class="note">.*?</div>',
        "",
        body[1] if body else page,
        count=1,
        flags=re.S,
    )
    text = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<img[^>]*>", "", text)))
    return dict((_tokens(md) - _tokens(text)).most_common())


def short_name(line: str) -> str:
    """The short name of a page, from a card's Chinese line: its first clause, at most 16 characters."""
    head = re.split(r"[，。、：；（(,.:;—]", line.strip())[0]
    return re.sub(r'[\s/\\_?*<>|"\'`$#%&\[\]{}]+', "", head)[:16]


def _card_of(folder: str, root: Path) -> str:
    """The card a study or spec folder belongs to, '' when its yaml names none."""
    from alpha_research.research_pack.home import reports

    for name in (
        "study.yaml",
        "signal.yaml",
        "condition.yaml",
        "manifest.yaml",
        "manifest_snapshot.yaml",  # the folder of one review of a pool strategy
    ):
        file = root / folder / name
        if file.is_file():
            data = reports._yaml(file.read_text(encoding="utf-8"))
            ids = [data.get("card")]
            for key in ("ideas", "idea_ids"):
                ids += list(data.get(key) or [])
            got = next((str(i) for i in ids if str(i or "").startswith("IDEA-")), "")
            if got:
                return got
    return ""


def review_short(folder: Path, root: Path) -> str:
    """The short name of the page of a formal review: the book's short name in the lineage registry (the card's Chinese
    line while it has none), and what was done with it."""
    from alpha_research.research_pack.home import curves, reports, review_data

    models = review_data.named_runs(review_data.registry(root))
    entry = models.get(folder.name)
    if entry:
        book = curves.short_model(entry)
    else:
        zh = root / "alpha_research/research/cards_zh.yaml"
        lines = reports._yaml(zh.read_text(encoding="utf-8")) if zh.is_file() else {}
        card = _card_of(folder.relative_to(root).as_posix(), root)
        line = lines.get(card)
        book = short_name(str(line.get("zh", ""))) if isinstance(line, dict) else ""
    return f"{short_name(book) or folder.parent.parent.name}总评审"


def _first_day(root: Path, path: str) -> str:
    """The day git first had the file; today while it is not committed."""
    out = subprocess.run(
        ["git", "-C", str(root), "log", "--diff-filter=A", "--format=%cs", "--", path],
        capture_output=True,
        text=True,
    ).stdout.split()
    return out[-1] if out else date.today().isoformat()


def target(md_path: str, root: Path) -> str:
    """Where the page of this Markdown goes: the page already made from it; else a standard name beside it
    (``日期_IDEA-编号_短名_类型.html``); else, where the folder names no card, the same name with ``.html``.
    """
    from alpha_research.research_pack.home import pipeline, reports, review_data

    if is_front(md_path):
        own = page_of_front(root / md_path, root)
        return (
            own.relative_to(root).as_posix()
            if own
            else md_path[: -len(".md")] + ".html"
        )
    if md_path.endswith(".html"):
        return md_path  # a page of somebody's own that gets a line of its own
    folder, _, name = md_path.rpartition("/")
    plain = md_path[: -len(".md")] + ".html"
    here = root / folder
    for page in sorted(here.glob("*.html")):
        if source_of(page.read_text(encoding="utf-8", errors="replace")[:4000]) == name:
            return page.relative_to(root).as_posix()
    kind = "数据探索" if name == "eda.md" else ""
    if name == "report.md":
        kind = "回测" if "/pool/" in md_path else "筛选"
    card = _card_of(folder, root) if folder else ""
    if not kind or not card or (root / plain).is_file():
        return plain
    if review_data.RUN.match(folder + "/"):
        # one page a review: the day of the review, and the book it reviewed
        day = review_data.load(here).get("reviewed") or _first_day(root, md_path)
        return f"{folder}/{day}_{card}_{review_short(here, root)}_{kind}.html"
    zh = root / "alpha_research/research/cards_zh.yaml"
    lines = reports._yaml(zh.read_text(encoding="utf-8")) if zh.is_file() else {}
    entry = lines.get(card)
    short = short_name(str(entry.get("zh", ""))) if isinstance(entry, dict) else ""
    ideas = root / pipeline.IDEAS
    if not short and ideas.is_file():
        short = pipeline.cards(ideas.read_text(encoding="utf-8")).get(card, ("", ""))[0]
    day = reports._day(folder) or _first_day(root, md_path)
    return f"{folder}/{day}_{card}_{short or card}_{kind}.html"


def convert(md_path: str, root: Path, force: bool = False) -> Tuple[str, List[str]]:
    """Write the page for one Markdown file under ``root``. Returns ``(state, missing figures)``: state is ``written``,
    ``fresh`` (already made from this very Markdown and this very front), or ``kept`` (a page of somebody's own stands
    there and has no front to put in). An ``eda_zh.md`` or ``zh_front.md`` is the front of the page it stands beside.
    """
    from alpha_research.research_pack.home import review_data, zh_front

    src = root / md_path
    if src.name == "report.md" and review_data.RUN.match(md_path):
        # the saved numbers of the review first; without them (another computer) the files already there stand
        review_data.collect(src.parent, root)
    if _is_tearsheet(md_path):
        return _front_into(src, _tearsheet_front(), root)
    if is_front(md_path):
        page = page_of_front(src, root)
        return (
            _front_into(page, zh_front.written_front(src), root)
            if page
            else ("kept", [])
        )
    out = root / target(md_path, root)
    text, front = src.read_text(encoding="utf-8"), zh_front.front_for(md_path, root)
    if out.exists():
        old_page = out.read_text(encoding="utf-8", errors="replace")
        old = converted_from(old_page)
        if old is None and not force:
            return _front_into(out, front, root) if front else ("kept", [])
        if old == digest(text) and front_of(old_page) == _digest_of(front):
            return "fresh", []
    page_html, missing = render(
        text, md_path, root, front, _written(out, root, md_path)
    )
    out.write_text(page_html, encoding="utf-8")
    return "written", missing


def is_front(path: str) -> bool:
    """A hand-written Chinese front: ``eda_zh.md`` of an exploration, ``zh_front.md`` of an ``index.html``."""
    return path.rsplit("/", 1)[-1] in ("eda_zh.md", "zh_front.md")


def _is_tearsheet(path: str) -> bool:
    """A generated tear sheet in a card's exploration folder: it stays English and gets one Chinese line on top."""
    return bool(
        re.search(r"^knowledge/studies/[^/]*_eda_.*/tearsheet[^/]*\.html$", path)
    )


def _tearsheet_front() -> "Front":
    from alpha_research.research_pack.home.zh_front import Front

    return Front("英文成绩单", TEARSHEET_LINE + "\n")


def _digest_of(front: Optional["Front"]) -> Optional[str]:
    return digest(front.text) if front else None


def _written(page: Path, root: Path, source: str = "") -> str:
    """The day in a page's name, else in its folder's. A page can be named for the day it was renamed or rebuilt, so
    with ``source`` (its Markdown) the day is never later than the day git first had that file.
    """
    from alpha_research.research_pack.home import reports

    day = reports._day(page.name) or reports._day(page.relative_to(root).as_posix())
    if day and source and (root / source).is_file():
        return min(day, _first_day(root, source))
    return day


def _front_into(page: Path, front: "Front", root: Path) -> Tuple[str, List[str]]:
    """Put a front into a page this module did not make."""
    if closed_to_edits(page, root):
        return "kept", []
    text = page.read_text(encoding="utf-8")
    if front_of(text) == digest(front.text):
        return "fresh", []
    # the front's pictures are named from the folder of the Markdown, which is the study's own folder
    folder = page.parent
    if not (folder / "eda.md").is_file() and (folder.parent / "eda.md").is_file():
        folder = folder.parent
    new, missing = put_front(
        text,
        front,
        folder.relative_to(root).as_posix(),
        root,
        _written(page, root),
        fold=not _is_tearsheet(page.relative_to(root).as_posix()),
    )
    page.write_text(new, encoding="utf-8")
    return "written", missing


def closed_to_edits(page: Path, root: Path) -> bool:
    """True for an old page the growth-chart rule (G139) lets stand only byte for byte (``unchanged`` in
    ``report_names.yaml``): a front may not go in before its chart is redrawn with the shared book chart.
    """
    from alpha_research.research_pack.home import reports

    names = root / reports.RENAMES
    if not names.is_file():
        return False
    listed = reports._yaml(names.read_text(encoding="utf-8")).get("unchanged") or {}
    return page.relative_to(root).as_posix() in listed


def page_of_front(zh_file: Path, root: Path) -> Optional[Path]:
    """The page a hand-written front belongs to: for ``zh_front.md`` the ``index.html`` beside it; for ``eda_zh.md`` the
    page made from ``eda.md``, else the one exploration page of the study's folder or of its ``report`` folder.
    """
    here = zh_file.parent
    if zh_file.name == "zh_front.md":
        return here / "index.html" if (here / "index.html").is_file() else None
    if (here / "eda.html").is_file():
        return here / "eda.html"
    pages = [p for d in (here, here / "report") for p in sorted(d.glob("*_数据探索.html"))]
    made = [p for p in pages if source_of(_top(p)) == "eda.md"]
    return next(iter(made or pages), None)


def _top(page: Path) -> str:
    with page.open(encoding="utf-8", errors="replace") as f:
        return f.read(4000)


def source_for(
    card: str, paths: List[str], files: Dict[str, str], root: Path, kind: str
) -> Optional[str]:
    """The Markdown file that becomes the card's page of one kind: the newest ``eda.md`` of its concluded EDAs
    (exploration) or ``report.md`` of its specs (backtest), by the time git last changed it. None when there is none.
    """
    from alpha_research.research_pack.home import pipeline, reports

    have = set(paths)
    if kind == reports.EXPLORATION:
        found = [
            f"{e.folder}/eda.md"
            for e in pipeline._edas(files, {}).get(card, [])
            if e.run
        ]
    else:
        _, specs, _ = reports.own_folders(card, files)
        found = [f"{s}/report.md" for s in specs]
    found = [f for f in found if f in have]
    return max(found, key=lambda f: (_last_change(root, f), f), default=None)


def _last_change(root: Path, path: str) -> str:
    out = subprocess.run(
        ["git", "-C", str(root), "log", "-1", "--format=%cI", "--", path],
        capture_output=True,
        text=True,
    ).stdout.strip()
    return out or "9999"  # not committed yet: the newest


def plan(
    root: Path, paths: List[str], files: Dict[str, str]
) -> List[Tuple[str, str, str]]:
    """``(card, markdown path, why)`` for every page that needs to be made or made again: the card has a concluded EDA or
    a recorded test and no page of that kind (``missing``), or a page is a converted copy of a Markdown that changed
    since, or its Chinese front did (``stale``)."""
    from alpha_research.research_pack.home import reports

    choices = reports.declared(files.get(reports.OVERRIDES, ""))
    out: List[Tuple[str, str, str]] = []
    seen = set()
    for card, kinds in sorted(reports.required(files, paths).items()):
        got = reports.card_reports(
            card, reports.candidates(card, paths, files), choices.get(card)
        )
        for kind in kinds:
            pk = got.get(kind)
            if pk is None:
                md = source_for(card, paths, files, root, kind)
                if md:
                    out.append((card, md, "missing"))
                continue
            page = root / pk.page.path
            if not page.is_file():
                continue
            seen.add(pk.page.path)
            md = _stale_source(page, root)
            if md:
                out.append((card, md, "stale"))
    # a formal review has a page of its own, whichever page the card shows (G287)
    for md in reports.reviews(files, paths):
        folder = md.rpartition("/")[0]
        if not list((root / folder).glob("*.html")):
            card = _card_of(folder, root) or "-"
            out = [t for t in out if t[1] != md] + [(card, md, "missing")]
    # the pages no card shows first (a second EDA, an old study page) go stale like the others
    for path in paths:
        shown = reports._usable(path) or _is_tearsheet(path)
        if path in seen or not shown or not (root / path).is_file():
            continue
        md = _stale_source(root / path, root)
        if md:
            out.append((_card_of(path.rsplit("/", 1)[0], root) or "-", md, "stale"))
    return out


def _stale_source(page: Path, root: Path) -> Optional[str]:
    """The Markdown a page has to be made again from: the text it was made from or its Chinese front changed since. None
    for a page that is up to date, and for a page of somebody's own that has no front to carry.
    """
    from alpha_research.research_pack.home import zh_front

    own = page.relative_to(root).as_posix()
    if _is_tearsheet(own):
        text = page.read_text(encoding="utf-8", errors="replace")
        return None if front_of(text) == digest(_tearsheet_front().text) else own
    top = _top(page)
    made, name = converted_from(top), source_of(top)
    if made:
        md = page.parent / name if name else page.with_suffix(".md")
        if not md.is_file():
            return None
        rel = md.relative_to(root).as_posix()
        same = made == digest(md.read_text(encoding="utf-8")) and front_of(
            top
        ) == _digest_of(zh_front.front_for(rel, root))
        return None if same else rel
    for zh in (
        page.parent / "zh_front.md",
        page.parent / "eda_zh.md",
        page.parent.parent / "eda_zh.md",
    ):
        if zh.is_file() and page_of_front(zh, root) == page:
            if closed_to_edits(page, root):
                return None  # named by ``home check --reports``, not stale: it cannot be made again by this tool
            text = page.read_text(encoding="utf-8", errors="replace")
            same = front_of(text) == digest(zh_front.written_front(zh).text)
            return None if same else zh.relative_to(root).as_posix()
    return None


def refresh(md: Path) -> str:
    """For the tools that write a report: make (or make again) the page beside the Markdown, so a researcher needs no extra
    step. Never raises: a report is not lost because its page could not be made. Returns the state, or the reason it
    was skipped (``outside`` the repository, ``failed: ...``)."""
    root = Path(__file__).resolve().parents[3]
    try:
        rel = Path(md).resolve().relative_to(root).as_posix()
    except ValueError:
        return "outside"
    try:
        state, missing = convert(rel, root)
        return state if not missing else f"{state}, figures missing: {missing}"
    except Exception as exc:  # noqa: BLE001
        return f"failed: {exc}"
