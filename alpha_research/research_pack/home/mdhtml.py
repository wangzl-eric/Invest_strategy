"""A Markdown report as an HTML page, same content (G224, owner decision DX173).

Every card shows one HTML report. Where a card's EDA or test exists only as Markdown, this turns that Markdown into the
page: format only, no number or sentence changed, the figures it references embedded, formulas drawn by MathJax (as the
other pages of the repo do). English stays English: it is the English version, and a Chinese one is a later item.

The page is written beside the Markdown (``eda.md`` -> ``eda.html``) and carries the Markdown's SHA-256 in a meta tag, so
that a changed Markdown is seen as stale (``home check --reports``) and ``home pages --convert`` re-writes it. A page
without that tag is somebody's own page and is never overwritten.
"""

from __future__ import annotations

import base64
import collections
import hashlib
import html
import mimetypes
import posixpath
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote

import mistune
from mistune.renderers.html import HTMLRenderer

GITHUB = "https://github.com/wangzl-eric/Invest_strategy"
MARK = "source-sha256"
_MARK = re.compile(rf'<meta name="{MARK}" content="([0-9a-f]{{64}})"')
_SKIP = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|#|//)", re.I)


def digest(markdown: str) -> str:
    return hashlib.sha256(markdown.encode("utf-8")).hexdigest()


def converted_from(page_html: str) -> Optional[str]:
    """The SHA-256 a converted page was made from, or None for a page this module did not write."""
    m = _MARK.search(page_html[:4000])
    return m[1] if m else None


def is_copy_of_sibling(page: Path) -> bool:
    """True for a page this module made from the Markdown that still stands beside it, unchanged since (the page's
    stored SHA-256 is the Markdown's). Such a page is the Markdown in another format: its notation, if any, is the
    Markdown's, so the notation-table hook (``knowledge.shared.notation``) does not ask it for another (G224).
    """
    page = Path(page)
    md = page.with_suffix(".md")
    try:
        stored = converted_from(page.read_text(encoding="utf-8", errors="replace"))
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

_MATHJAX = (
    '<script>window.MathJax={tex:{inlineMath:[["\\\\(","\\\\)"]],displayMath:[["$$","$$"]]},svg:{fontCache:"global"}};</script>'
    '<script async src="https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-svg.js"></script>'
)


def render(
    markdown: str, repo_path: str, root: Optional[Path]
) -> Tuple[str, List[str]]:
    """``(page, missing figures)`` for the Markdown file at ``repo_path`` (relative to ``root``)."""
    folder = repo_path.rsplit("/", 1)[0] if "/" in repo_path else ""
    renderer = _Renderer(folder, root)
    md = mistune.create_markdown(
        renderer=renderer,
        plugins=[
            "table",
            "strikethrough",
            "footnotes",
            "math",
            "task_lists",
            "def_list",
            "url",
        ],
    )
    body = md(markdown)
    first = re.search(r"^#\s+(.+)$", markdown, re.M)
    title = html.escape(first[1].strip() if first else repo_path.rsplit("/", 1)[-1])
    src = f"{GITHUB}/blob/main/{quote(repo_path)}"
    note = (
        f'<div class="note">这一页是 <a href="{src}">{html.escape(repo_path)}</a> 原样转成的网页：格式变了，'
        "一个数字、一句话都没改，图已嵌进来，仍是英文。</div>"
    )
    page = (
        '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        f'<meta name="{MARK}" content="{digest(markdown)}">\n<title>{title}</title>\n'
        f"<style>{CSS}</style>\n{_MATHJAX}\n</head>\n<body>\n<main>\n{note}\n{body}\n</main>\n</body>\n</html>\n"
    )
    return page, renderer.missing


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


def target(md_path: str) -> str:
    """``eda.md`` -> ``eda.html``, beside it."""
    return md_path[: -len(".md")] + ".html"


def convert(md_path: str, root: Path, force: bool = False) -> Tuple[str, List[str]]:
    """Write the page for one Markdown file under ``root``. Returns ``(state, missing figures)``: state is ``written``,
    ``fresh`` (already made from this very Markdown), or ``kept`` (a page of somebody's own stands there).
    """
    src, out = root / md_path, root / target(md_path)
    text = src.read_text(encoding="utf-8")
    if out.exists():
        old = converted_from(out.read_text(encoding="utf-8", errors="replace"))
        if old is None and not force:
            return "kept", []
        if old == digest(text):
            return "fresh", []
    page, missing = render(text, md_path, root)
    out.write_text(page, encoding="utf-8")
    return "written", missing


def source_for(
    card: str, paths: List[str], files: Dict[str, str], root: Path
) -> Optional[str]:
    """The one Markdown file that becomes the card's page: the newest of its concluded EDAs' ``eda.md`` and its specs'
    ``report.md``, by the time git last changed it. None when the card has neither."""
    from alpha_research.research_pack.home import pipeline, reports

    have = set(paths)
    found = [
        f"{e.folder}/eda.md" for e in pipeline._edas(files, {}).get(card, []) if e.run
    ]
    _, specs, _ = reports.own_folders(card, files)
    found += [f"{s}/report.md" for s in specs if f"{s}/report.md" in have]
    found = [f for f in found if f in have]
    return max(found, key=lambda f: (_last_change(root, f), f), default=None)


def _last_change(root: Path, path: str) -> str:
    import subprocess

    out = subprocess.run(
        ["git", "-C", str(root), "log", "-1", "--format=%cI", "--", path],
        capture_output=True,
        text=True,
    ).stdout.strip()
    return out or "9999"  # not committed yet: the newest


def plan(
    root: Path, paths: List[str], files: Dict[str, str]
) -> List[Tuple[str, str, str]]:
    """``(card, markdown path, why)`` for every card that needs its page made or made again: it has a concluded EDA or a
    recorded test, and no HTML report (``missing``), or its report is a converted page of a Markdown that changed
    since (``stale``)."""
    from alpha_research.research_pack.home import reports

    choices = reports.declared(files.get(reports.OVERRIDES, ""))
    out = []
    for card in sorted(reports.tested_cards(files, paths)):
        got = reports.pick(
            card, reports.candidates(card, paths, files), choices.get(card)
        )
        if got is None:
            md = source_for(card, paths, files, root)
            if md:
                out.append((card, md, "missing"))
            continue
        page = root / got.page.path
        made = (
            converted_from(page.read_text(encoding="utf-8", errors="replace")[:4000])
            if page.is_file()
            else None
        )
        md = got.page.path[: -len(".html")] + ".md"
        if (
            made
            and (root / md).is_file()
            and made != digest((root / md).read_text(encoding="utf-8"))
        ):
            out.append((card, md, "stale"))
    return out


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
