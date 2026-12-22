"""One band and one style over a saved page, added as the home server sends it; the file is never changed (G272).

Why on the server: the saved pages were made by many builders over months, and a page that is built again can lose its
numbers or the lead's box. The band says what kind of page it is (``reports.KINDS``), gives the ways back (研究主页 and the
card) and a door to the card's other page. The style sets one font, one scale of headings, one text and link colour, and
keeps a page from being wider than a phone. ``?raw=1`` gives the file as it is. Plan:
``docs/plans/2026-12-23_research_pages_redesign.md``, section 7.
"""

from __future__ import annotations

import html
import re
from typing import Sequence, Tuple

from alpha_research.research_pack.home import reports
from knowledge.shared import page_look

_NAMED = re.compile(
    r"^(?P<day>\d{4}-\d\d-\d\d)_(?P<card>IDEA-\d{3,})_(?P<short>.+?)_(?:"
    + "|".join(k.zh for k in reports.KINDS.values())
    + r")(?:[._](?:zh|en))?\.html$"
)
_CARD = re.compile(r"idea[-_ ]?0*(\d{1,4})(?!\d)", re.I)
_DAY = re.compile(r"^\d{4}-\d\d-\d\d")
# the page is searched and put together as bytes: a page of several MB is then not turned into text and back
_TITLE = re.compile(rb"<title[^>]*>(.*?)</title>", re.S)
_VIEWPORT = re.compile(rb"name=[\"']viewport", re.I)
# a band the page already has stands first in its body, or after the line this layer puts there (a band quoted in a
# script or in the words of a page is not one)
_BEFORE_BAND = re.compile(rb"(<body[^>]*>|classList\.add\('rp'\)</script>)$")

# Set on top of the page's own style. The prefix wins over plain element rules and leaves the page's classes alone. On a
# desk, text size, width and tables stay as the page has them, because its charts were laid out for them. No CSS variables
# here: old pages have their own --ink and --soft, and one box turned dark when this layer set --soft for itself. The phone
# rules are in place before the page draws its charts: a chart takes its phone form from window.innerWidth when it is drawn,
# and one thing wider than the screen makes that number large.
_NO_UPLOAD = (
    '<style>.modebar-btn[data-title^="Share chart"]{display:none!important}</style>'
)
_STYLE = """
html.rp{color-scheme:light;-webkit-text-size-adjust:100%}
html.rp body{font-family:%FONT%;color:%INK%;-webkit-font-smoothing:antialiased}
html.rp body :is(h1,h2,h3,h4,p,li,td,th,summary,button,select,input,figcaption,dt,dd){font-family:inherit}
html.rp body h1{font-size:28px;line-height:1.4;font-weight:700;letter-spacing:0}
html.rp body h2{font-size:21px;line-height:1.45;font-weight:700;letter-spacing:0}
html.rp body h3{font-size:17px;line-height:1.5;font-weight:700}
html.rp body a:not([class]){color:%LINK%}
html.rp body :focus-visible{outline:3px solid %LINK%;outline-offset:2px}
html.rp .rp-scroll{overflow-x:auto;max-width:100%;-webkit-overflow-scrolling:touch}
@media (max-width:760px){
 /* room for the coloured edge; the page's own margin and padding stay, so its charts keep their width */
 html.rp body{border-left:6px solid transparent;overflow-wrap:break-word}
 html.rp body h1{font-size:23px}
 html.rp body h2{font-size:19px}
 html.rp body table{display:block;max-width:100%;overflow-x:auto;-webkit-overflow-scrolling:touch}
 html.rp body :is(img,video){max-width:100%;height:auto}
 html.rp body pre{white-space:pre-wrap;overflow-wrap:anywhere}
 html.rp body :is(p,li,h1,h2,h3,code,a){overflow-wrap:anywhere}
 html.rp mjx-container[display="true"],html.rp mjx-container.rp-wide{display:block;max-width:100%;overflow-x:auto;overflow-y:hidden}
 html.rp mjx-assistive-mml{max-width:100%}
 html.rp body :is(#left,#right){float:none;width:auto;max-width:100%;margin-left:0}
 html.rp body :is(#left,#right,.container,figure) svg:not(.main-svg){max-width:100%;height:auto}
}
"""
# It takes the band out of the page's own column, and gives a table, picture or formula wider than the window a scroll of
# its own: when the page is there, when its formulas are set and when the window changes.
_SCRIPT = """(function(){
var b=document.querySelector('rp-band'),t;
if(b&&b.parentNode===document.body)document.documentElement.insertBefore(b,document.body);
function fit(){var W=document.documentElement.clientWidth+1;
 document.querySelectorAll('body table,body svg,body pre,body mjx-container').forEach(function(e){
  var p=e.parentElement;
  if(!p||e.closest('.rp-scroll,.js-plotly-plot,.plotly-graph-div,rp-band'))return;
  if(e.localName!=='mjx-container'&&e.closest('mjx-container'))return;
  var o=getComputedStyle(p).overflowX;
  if(o==='auto'||o==='scroll'||e.getBoundingClientRect().right<=W)return;
  if(e.localName==='mjx-container'){e.classList.add('rp-wide');return}
  var d=document.createElement('div');d.className='rp-scroll';p.insertBefore(d,e);d.appendChild(e)})}
addEventListener('load',function(){fit();var m=window.MathJax;
 if(m&&m.startup&&m.startup.promise)m.startup.promise.then(fit)});
addEventListener('resize',function(){clearTimeout(t);t=setTimeout(fit,200)})})()"""


def no_upload(blob: bytes) -> bytes:
    """``blob`` without plotly's "Share chart..." button: one rule at the end of its head, or of the page if it has none.

    plotly 4 puts that button on every chart; it uploads the chart, data and all, to Plotly Cloud, and some saved pages
    hold licensed prices that may not leave this machine.
    """
    at = _find(blob, b"</head>")
    at = at if at >= 0 else len(blob)
    return _spliced(blob, [(at, at, _NO_UPLOAD)])


def about(rel: str) -> Tuple[str, str, str]:
    """(day, card, the card's short name) as the page's path says them; '' for what it does not say."""
    parts = rel.split("/")[::-1]  # the file's own name first, then its folders
    named = _NAMED.match(parts[0])
    if named:
        return named["day"], named["card"], named["short"]
    day = next((m[0] for m in map(_DAY.match, parts) if m), "")
    found = next((m for m in map(_CARD.search, parts) if m), None)
    return day, f"IDEA-{int(found[1]):03d}" if found else "", ""


def _find(blob: bytes, needle: bytes, start: int = 0) -> int:
    """Where ``needle`` first stands outside a script, or -1."""
    while True:
        at = blob.find(needle, start)
        script = blob.find(b"<script", start, max(at, start))
        if at < 0 or script < 0:
            return at
        end = blob.find(b"</script>", script)
        if end < 0:
            return -1
        start = end + len(b"</script>")


def _has_band(blob: bytes) -> bool:
    at = blob.find(b"<rp-band")
    while at >= 0:
        if _BEFORE_BAND.search(blob[max(0, at - 300) : at].rstrip()):
            return True
        at = blob.find(b"<rp-band", at + 1)
    return False


def _spliced(blob: bytes, changes: Sequence[Tuple[int, int, str]]) -> bytes:
    """``blob`` with each (start, end, words) put in over that stretch, made in one copy."""
    view, parts, last = memoryview(blob), [], 0
    for start, end, new in sorted(changes):
        parts += [view[last:start], new.encode("utf-8")]
        last = end
    return b"".join([*parts, view[last:]])


def dressed(
    blob: bytes,
    rel: str,
    kind: str,
    doors: Sequence[Tuple[str, str, str]] = (),
    note: str = "",
) -> bytes:
    """The page as the browser gets it. ``rel`` is its path in the reports folder or the repo, ``kind`` a key from
    :func:`reports.page_kind`, ``doors`` the card's other pages as (kind, kind name, address), ``note`` one more line of
    trusted HTML. A page that already carries a band, or is not UTF-8, goes out as it is.
    """
    try:
        blob.decode("utf-8")  # only to see that it is UTF-8
    except UnicodeDecodeError:
        return blob
    if _has_band(blob):
        return blob
    k = reports.KINDS.get(kind, reports.UNKNOWN)
    day, card, short = about(rel)
    head_end = _find(blob, b"</head>")
    at = _find(blob, b"<title")
    limit = (
        head_end if head_end >= 0 else _find(blob, b"<svg")
    )  # a drawing has titles too
    old = _TITLE.match(blob, at) if at >= 0 and (limit < 0 or at < limit) else None
    if old and 0 <= limit < old.end():
        old = None  # a title that does not end in its place is left alone
    said = html.unescape(old[1].decode("utf-8")).strip() if old else ""
    stem = _DAY.sub("", rel.rsplit("/", 1)[-1].rsplit(".", 1)[0]).lstrip("_ ")
    if short:
        title = f"{k.zh} {short}（{card}）"
    elif k is reports.UNKNOWN or said.startswith(k.zh):
        title = said or stem
    else:
        title = f"{k.zh} {said or stem}"
    tag = f"<title>{html.escape(title)}</title>"
    head = f'<link rel="icon" href="{page_look.favicon(k.key)}">'
    if not _VIEWPORT.search(blob, 0, head_end if head_end >= 0 else len(blob)):
        head += '<meta name="viewport" content="width=device-width,initial-scale=1">'
    head += "" if old else tag
    style = _STYLE.replace("%FONT%", page_look.FONT)
    head += f"<style>{style.replace('%INK%', page_look.INK).replace('%LINK%', page_look.LINK)}</style>"
    line = f"{k.is_}；{k.isnt}。" if k.isnt else f"{k.is_}。"
    label = f"{card} {short}".strip()
    band = page_look.band(k.key, k.zh, line, card, label, day, doors, note)
    top = f"<script>document.documentElement.classList.add('rp')</script>{band}<script>{_SCRIPT}</script>"
    body = _find(blob, b"<body", head_end) if head_end >= 0 else -1
    changes = [(old.start(), old.end(), tag)] if old else []
    if body >= 0:
        opened = blob.find(b">", body) + 1
        changes += [(head_end, head_end, head), (opened, opened, top)]
    else:  # a page without a head or a body of its own
        changes.append(
            (0, 0, f'<!doctype html><html lang="zh"><meta charset="utf-8">{head}{top}')
        )
    return _spliced(blob, changes)
