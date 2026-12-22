"""One band and one style over a saved page at the moment it is served; the file on the disk never changes.

2026-12-23, researcher session page-design (G272). A sketch for step 1 of the plan: it becomes
``alpha_research/research_pack/home/layer.py`` there. Nothing imports it now except the picture script beside it.
Tried on copies of all 136 saved pages: every word stays, every tab title names the kind.
"""

from __future__ import annotations

import html
import re
import sys
import unicodedata
from pathlib import Path
from typing import List, Optional, Tuple

import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import look  # noqa: E402

NAME = re.compile(
    r"^(\d{4}-\d\d-\d\d)_(?:(IDEA-\d{3,})_)?(.*?)(?:_(数据探索|回测|筛选|事件研究|复核|数据核验))?(?:\.(?:zh|en))?\.html$"
)
BY_WORD = {k["zh"]: key for key, k in look.KINDS.items()}

# Set on top of the page's own style. The prefix wins over plain element rules and leaves classes alone. Text size,
# width and tables stay as the page has them, because its charts and tables were laid out for them. No CSS variables here:
# old pages have their own --ink and --soft, and one box turned dark when this layer set --soft for itself.
HOUSE = """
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
 html.rp body{padding-left:max(18px,env(safe-area-inset-left));padding-right:14px}
 html.rp body h1{font-size:23px}
 html.rp body h2{font-size:19px}
 html.rp body :is(img,video){max-width:100%;height:auto}
 html.rp body pre{white-space:pre-wrap;overflow-wrap:anywhere}
 html.rp body :is(p,li,h1,h2,h3,code,a){overflow-wrap:anywhere}
 html.rp mjx-container[display="true"],html.rp mjx-container.rp-wide{display:block;max-width:100%;overflow-x:auto;overflow-y:hidden}
 html.rp mjx-assistive-mml{max-width:100%}
 html.rp body :is(#left,#right){float:none;width:auto;max-width:100%;margin-left:0}
 html.rp body :is(#left,#right,.container,figure) svg:not(.main-svg){max-width:100%;height:auto}
}
"""
# It takes the band out of the page's own column, and gives a table, picture or formula wider than the screen a scroll of
# its own: when the page is there, when its formulas are set, and when the window changes.
SCRIPT = """(function(){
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


def kinds_map(path: Path = HERE / "page_kinds.yaml") -> dict:
    """The kinds written down by hand for names that do not say one."""
    return yaml.safe_load(path.read_text("utf-8"))


def kind_of(name: str, by_hand: dict) -> Optional[str]:
    """The kind word in the name first, then the list by hand, else None: the band then says 未分类."""
    name = unicodedata.normalize("NFC", name)
    for word, key in BY_WORD.items():
        if word in name:
            return key
    return next((k for k, parts in by_hand.items() for x in parts if x in name), None)


def served(
    text: str,
    name: str,
    kind: str,
    card_name: str = "",
    others: Optional[List[Tuple[str, str]]] = None,
    missing: str = "",
) -> str:
    """The page as the browser gets it. A page that already carries a band goes out as it is."""
    if "<rp-band" in text:
        return text
    m = NAME.match(name)
    day, card, short = (m[1], m[2], m[3]) if m else ("", None, name.rsplit(".", 1)[0])
    band = look.band(
        kind, card, card_name or (short if card else ""), day, others, missing
    )
    css = HOUSE.replace("%FONT%", look.FONT)
    css = css.replace("%INK%", look.BASE["ink"]).replace("%LINK%", look.BASE["link"])
    title = f"<title>{html.escape(look.KINDS[kind]['zh'] + ' ' + short + (f'（{card}）' if card else ''))}</title>"
    head = f'<link rel="icon" href="{look.favicon(kind)}">'
    if not re.search(r"name=[\"']viewport", text, re.I):
        head += '<meta name="viewport" content="width=device-width,initial-scale=1">'
    text, had_title = re.subn(
        r"<title[^>]*>.*?</title>", lambda _: title, text, count=1, flags=re.S | re.I
    )
    head += "" if had_title else title
    head += f"<style>{css}</style>"
    top = f"<script>document.documentElement.classList.add('rp')</script>{band}<script>{SCRIPT}</script>"
    if re.search(r"</head>", text, re.I) and re.search(r"<body\b", text, re.I):
        text = re.sub(r"</head>", lambda x: head + x[0], text, count=1, flags=re.I)
        return re.sub(r"<body\b[^>]*>", lambda x: x[0] + top, text, count=1, flags=re.I)
    return f'<!doctype html><html lang="zh"><meta charset="utf-8">{head}{top}{text}'
