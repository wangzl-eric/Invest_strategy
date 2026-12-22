"""The look proposed in the G272 plan, in one place: colours, type, the seven page kinds and the band on top of a page.

2026-12-23, researcher session page-design. A sketch for the plan and its sample pages: nothing in the repo imports it.
Step 1 of the plan moves it to ``knowledge/shared/page_look.py``, where the home server and every page builder read it.
"""

from __future__ import annotations

import html
import random
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote

FONT = "-apple-system,'PingFang SC','Hiragino Sans GB','Microsoft YaHei',sans-serif"
FIGURES = "'DIN Alternate','SF Pro Display',-apple-system,'PingFang SC',sans-serif"

# six base colours, one job each
BASE = {
    "paper": "#ffffff",  # the ground everything is read on
    "wash": "#f2f4f7",  # table heads, folds, the quiet areas
    "ink": "#18202c",  # text
    "soft": "#566173",  # notes under the text, never a result
    "rule": "#d5dbe4",  # lines between rows
    "link": "#1553a8",  # what can be clicked
}
# only what the owner has to do is amber; only a verdict is green or red
SIGNAL = {
    "you": "#8f4a00",
    "you-wash": "#ffefcc",
    "pass": "#17703f",
    "fail": "#ad2f27",
}
DARK = {
    "paper": "#12161d",
    "wash": "#1b212b",
    "ink": "#e6eaf0",
    "soft": "#9aa6b6",
    "rule": "#2e3745",
    "link": "#7db4ff",
    "you": "#ffc46b",
    "you-wash": "#3a2c10",
    "pass": "#6fce97",
    "fail": "#ff938a",
}

# key: name, what it is, what it is not, solid (a trading rule was tested), background, words, sign
KINDS: Dict[str, dict] = {
    "explore": dict(
        zh="数据探索",
        is_="看数据本身长什么样，想法有没有道理",
        isnt="页里若有收益曲线，只是示意，不是回测",
        solid=False,
        bg="#dcf0f6",
        ink="#07566f",
        sign="#0b7fa3",
    ),
    "backtest": dict(
        zh="回测",
        is_="把写好的规则放到过去的行情里算一遍",
        isnt="不是持仓，也不是投资建议",
        solid=True,
        bg="#2d2673",
        ink="#ffffff",
        sign="#a9a0f0",
    ),
    "screen": dict(
        zh="筛选",
        is_="一条规则过一遍固定门槛，记一次试验",
        isnt="不是完整的回测",
        solid=True,
        bg="#6151b3",
        ink="#ffffff",
        sign="#d6cffa",
    ),
    "event": dict(
        zh="事件研究",
        is_="放大看某段日子里怎么亏、怎么赚",
        isnt="不是新的检验",
        solid=False,
        bg="#f5e3ef",
        ink="#7b2459",
        sign="#a8437f",
    ),
    "review": dict(
        zh="复核",
        is_="回头检查已经做过的结果",
        isnt="不改原来的数字和结论",
        solid=False,
        bg="#e4eaf0",
        ink="#374c61",
        sign="#5d7488",
    ),
    "data": dict(
        zh="数据核验",
        is_="检查数据全不全、对不对",
        isnt="不看收益",
        solid=False,
        bg="#efe7de",
        ink="#5f4630",
        sign="#8b6c50",
    ),
    "note": dict(
        zh="参考资料",
        is_="综述、规则、清单和方法说明",
        isnt="不是哪张卡的检验结果",
        solid=False,
        bg="#ececec",
        ink="#424242",
        sign="#7a7a7a",
    ),
}

W, H = 460, 132  # the box a band's sign is drawn in


def _dots(
    n: int, w: float, h: float, r: Tuple[float, float], seed: int = 103
) -> List[Tuple[float, float, float]]:
    """A loose cloud that leans up to the right: many observations, no rule."""
    rnd = random.Random(seed)
    out = []
    while len(out) < n:
        x = w * rnd.betavariate(2.2, 1.6)
        y = h * (0.80 - 0.52 * x / w) + rnd.gauss(0, h * 0.20)
        if 3 < y < h - 3:
            out.append((round(x, 1), round(y, 1), round(rnd.uniform(*r), 1)))
    return out


def _curve(w: float, h: float) -> str:
    """One line with one fall in it: a rule followed through time."""
    pts = [0.86, 0.80, 0.83, 0.71, 0.66, 0.70, 0.55, 0.48, 0.52, 0.41, 0.36, 0.62, 0.70, 0.60, 0.51, 0.47, 0.36, 0.30, 0.33, 0.20, 0.13]  # fmt: skip
    step = w / (len(pts) - 1)
    return "M" + "L".join(f"{i * step:.1f} {p * h:.1f}" for i, p in enumerate(pts))


def sign(kind: str, w: float = W, h: float = H, small: bool = False) -> str:
    """The inside of a kind's sign, as SVG in a ``w`` by ``h`` box: dots for 数据探索, a line for 回测."""
    c = KINDS[kind]["sign"]
    t = 2 if small else 3
    line = (
        f'fill="none" stroke="{c}" stroke-width="{t}" stroke-linejoin="round" '
        'stroke-linecap="round"'
    )
    if kind == "explore":
        dots = (
            [(5, 13.5, 1.6), (9, 9, 1.6), (12, 14, 1.6), (15, 6.5, 1.6), (19, 10, 1.6), (22, 4.5, 1.6)]  # fmt: skip
            if small
            else _dots(76, w, h, (2.0, 4.6))
        )
        return "".join(
            f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>' for x, y, r in dots
        )
    if kind == "backtest":
        return f'<path d="{_curve(w, h)}" {line}/>'
    if kind == "screen":  # a bar to clear: most of it stays below
        y = h * 0.36
        dots = [(0.08, 0.70), (0.22, 0.58), (0.36, 0.82), (0.50, 0.17), (0.64, 0.64), (0.78, 0.76), (0.92, 0.55)]  # fmt: skip
        dots = dots[1::2] if small else dots
        r = 1.8 if small else 6
        return f'<path d="M0 {y:.1f}H{w}" {line}/>' + "".join(
            f'<circle cx="{a * w:.1f}" cy="{b * h:.1f}" r="{r}" fill="{c}"/>'
            for a, b in dots
        )
    if kind == "event":  # one stretch cut out of the line
        a, b = w * 0.40, w * 0.68
        return (
            f'<rect x="{a:.1f}" y="0" width="{b - a:.1f}" height="{h}" fill="{c}" opacity=".22"/>'
            f'<path d="{_curve(w, h)}" {line}/>'
        )
    if kind == "review":  # the same line drawn twice
        return (
            f'<path d="{_curve(w, h)}" {line} opacity=".45" transform="translate(0 {h * .16:.1f})"/>'
            f'<path d="{_curve(w, h)}" {line} stroke-dasharray="{2 if small else 9} {3 if small else 9}"/>'
        )
    if kind == "data":  # a table with a gap in it
        cols, rows = (5, 3) if small else (12, 4)
        gap = {(3, 1)} if small else {(4, 1), (5, 1), (9, 2)}
        cw, ch = w / cols, h / rows
        return "".join(
            f'<rect x="{i * cw + cw * .14:.1f}" y="{j * ch + ch * .18:.1f}" width="{cw * .72:.1f}" height="{ch * .64:.1f}" '
            + (
                f'fill="none" stroke="{c}" stroke-width="{1 if small else 2}"/>'
                if (i, j) in gap
                else f'fill="{c}" opacity=".75"/>'
            )
            for j in range(rows)
            for i in range(cols)
        )
    rows = [0.95, 0.7, 0.85] if small else [0.92, 0.70, 0.86, 0.55]  # lines of text
    gap = h / (len(rows) + 0.4)
    return "".join(
        f'<path d="M0 {gap * (i + .7):.1f}H{w * r:.1f}" {line} opacity=".7"/>'
        for i, r in enumerate(rows)
    )


def swatch(kind: str) -> str:
    """The small mark beside a page's name in every list."""
    k = KINDS[kind]
    return (
        f'<svg class="rp-sw" viewBox="0 0 28 20" width="28" height="20" aria-hidden="true"><rect width="28" height="20" fill="{k["bg"]}"/>'
        f'<svg x="1" y="1" width="26" height="18" viewBox="0 0 26 18">{sign(kind, 26, 18, small=True)}</svg></svg>'
    )


def favicon(kind: str) -> str:
    """The same mark for the browser tab, as a data address."""
    k = KINDS[kind]
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 28 28"><rect width="28" height="28" fill="{k["bg"]}"/>'
        f'<svg x="1" y="5" width="26" height="18" viewBox="0 0 26 18">{sign(kind, 26, 18, small=True)}</svg></svg>'
    )
    return "data:image/svg+xml," + quote(svg)


def variables(tokens: Optional[dict] = None) -> str:
    """The base colours as CSS variables."""
    return "".join(
        f"--{k}:{v};" for k, v in {**BASE, **SIGNAL, **(tokens or {})}.items()
    )


BAND_CSS = """
:host{display:block;font-family:%(font)s;-webkit-font-smoothing:antialiased}
*{box-sizing:border-box}
.edge{position:fixed;left:0;top:0;bottom:0;width:8px;z-index:2147483000}
.band{display:grid;grid-template-columns:auto minmax(0,1fr) minmax(0,380px);grid-template-rows:auto auto;column-gap:18px;row-gap:3px;padding:10px 28px 11px 36px}
.sign{grid-column:3;grid-row:1/-1;width:100%%;height:100%%;max-height:92px;align-self:center}
p{margin:0}
a{color:inherit}
a:focus-visible{outline:3px solid currentColor;outline-offset:2px}
.head{grid-column:1/3;display:flex;flex-wrap:wrap;align-items:center;gap:4px 30px;font-size:14px;line-height:1.5}
.way{display:flex;flex-wrap:wrap;gap:0 18px}
.way a{text-underline-offset:3px;text-decoration-thickness:1px;padding:2px 0;margin:-2px 0}
.kind{font-size:32px;line-height:1.3;font-weight:700;white-space:nowrap}
.is{font-size:15px;line-height:1.6;align-self:end;padding-bottom:4px}
.pair{display:flex;flex-wrap:wrap;align-items:center;gap:6px 10px;line-height:1.4}
.door{display:inline-flex;align-items:center;gap:8px;padding:3px 12px 3px 4px;text-decoration:none;border:1px solid transparent}
.door:hover{text-decoration:underline;text-underline-offset:3px}
.door svg{flex:none}
.here{padding:3px 0}
@media (max-width:760px){
 .edge{width:6px}
 .band{grid-template-columns:auto minmax(0,1fr);grid-template-rows:none;column-gap:14px;padding:10px 14px 12px 20px}
 .head{display:contents}
 .way,.pair,.is{grid-column:1/-1}
 .way{grid-row:1}
 .pair{grid-row:4;margin-top:5px}
 .kind{grid-row:2;font-size:28px}
 .sign{grid-column:2;grid-row:2;height:42px}
 .is{grid-row:3;font-size:14px;padding:0}
}
@media print{.edge{position:absolute}}
"""


def door(kind: str, href: str, words: Optional[str] = None) -> str:
    """A link to another page, wearing that page's kind."""
    k = KINDS[kind]
    edge = "rgba(255,255,255,.55)" if k["solid"] else k["sign"]
    return (
        f'<a class="door" href="{html.escape(href)}" style="background:{k["bg"]};color:{k["ink"]};border-color:{edge}">'
        f"{swatch(kind)}<span>{html.escape(words or k['zh'])}</span></a>"
    )


def band(
    kind: str,
    card: Optional[str] = None,
    card_name: str = "",
    made: str = "",
    others: Optional[List[Tuple[str, str]]] = None,
    missing: str = "",
    home: str = "/",
    card_href: Optional[str] = None,
) -> str:
    """The band on top of every page: what kind it is, what it is not, whose card, and the way on.

    It sits in a shadow root, so no rule of the page below reaches it and none of its own leaks out.
    """
    k = KINDS[kind]
    way = f'<a href="{html.escape(home)}">研究主页</a>'
    if card:
        href = card_href or f"/topic/{card}"
        way += f'<a href="{html.escape(href)}">{html.escape(card)} {html.escape(card_name)}</a>'
    if made:
        way += f"<span>{html.escape(made)} 做的</span>"
    pair = "".join(door(o, h) for o, h in others or [])
    if pair:
        pair = f'<span class="here">同一张卡的另一页：</span>{pair}'
    if missing:
        pair += f'<span class="here">{html.escape(missing)}</span>'
    css = BAND_CSS % {"font": FONT}
    return (
        f'<rp-band data-kind="{kind}"><template shadowrootmode="open"><style>{css}'
        f".band{{background:{k['bg']};color:{k['ink']}}}.edge{{background:{k['sign'] if not k['solid'] else k['bg']}}}</style>"
        '<div class="edge" aria-hidden="true"></div><header class="band">'
        f'<svg class="sign" viewBox="0 0 {W} {H}" preserveAspectRatio="xMaxYMid meet" aria-hidden="true">{sign(kind)}</svg>'
        f'<div class="head"><nav class="way" aria-label="回去的路">{way}</nav>'
        + (f'<nav class="pair" aria-label="这张卡的其他页">{pair}</nav>' if pair else "")
        + "</div>"
        f'<p class="kind">{k["zh"]}</p><p class="is">{k["is_"]}；{k["isnt"]}。</p>'
        "</header></template></rp-band>"
    )


# --------------------------------------------------------------------------- the shell of a new page

SHELL_CSS = """
*{box-sizing:border-box}
html{color-scheme:light;-webkit-text-size-adjust:100%%}
html[data-look=dark]{color-scheme:dark}
body{margin:0;background:var(--paper);color:var(--ink);font:400 16px/1.75 %(font)s;-webkit-font-smoothing:antialiased;line-break:strict}
button,input,select{font:inherit;color:inherit}
.col{max-width:1144px;margin:0 auto;padding:0 28px 96px 36px}
h1{font-size:28px;line-height:1.4;font-weight:700;margin:16px 0 8px;text-wrap:balance}
h2{font-size:21px;line-height:1.45;font-weight:700;margin:52px 0 10px;text-wrap:balance}
h3{font-size:17px;line-height:1.5;font-weight:700;margin:26px 0 6px}
p{margin:0 0 12px;max-width:44em}
a{color:var(--link);text-underline-offset:3px;text-decoration-thickness:1px}
:focus-visible{outline:3px solid var(--link);outline-offset:2px}
.note{font-size:13px;line-height:1.7;color:var(--soft);max-width:60em}
summary{cursor:pointer}
/* the answer, its numbers, one chart */
.answer{font-size:19px;line-height:1.65;font-weight:600;max-width:none;margin:0 0 12px}
.first{display:grid;grid-template-columns:minmax(300px,348px) minmax(0,1fr);gap:0 40px;align-items:start}
.nums{list-style:none;margin:0;padding:0;border-bottom:1px solid var(--rule)}
.nums li{display:grid;grid-template-columns:96px minmax(0,1fr);gap:16px;align-items:baseline;border-top:1px solid var(--rule);padding:11px 0;font-size:15px;line-height:1.6}
.nums b{font:700 30px/1.1 %(figures)s;white-space:nowrap}
/* a tested book is read against its comparison: one row each, the same measure above itself */
.facts{display:grid;grid-template-columns:minmax(0,600px) minmax(0,1fr);gap:0 48px;align-items:end;margin:0 0 18px}
.vs{border-collapse:collapse;width:100%%;border-bottom:1px solid var(--rule)}
.vs th{font-size:15px;line-height:1.45;font-weight:400;color:var(--soft);text-align:right;padding:0 0 5px 10px}
.vs td{border-top:1px solid var(--rule);padding:5px 0 3px 10px;text-align:right;font:700 28px/1.2 %(figures)s;white-space:nowrap}
.vs td:first-child{text-align:left;padding-left:0;font:600 16px/1.5 %(font)s}
.vs .ref td{color:var(--soft)}
.how{font-size:14px;line-height:1.7;color:var(--soft);margin:12px 0 0}
.facts .how{margin:0}
/* a chart: its message, the picture, how to read it, what it says */
figure{margin:0}
figcaption{font-size:16px;line-height:1.55;font-weight:600;margin:0 0 2px}
.read{display:grid;grid-template-columns:auto minmax(0,1fr);gap:3px 16px;margin:8px 0 6px;font-size:15px;line-height:1.7;max-width:48em}
.read dt{font-weight:600;white-space:nowrap}
.read dd{margin:0}
/* the growth chart of book_chart: the picture first, its controls under it */
.book-chart{display:flex;flex-direction:column}
.book-chart>*{order:3}
.book-chart>.bc-cap:first-child{order:0}
.book-chart>[id$=_fig]{order:1}
.book-chart>.bc-ctl{order:2}
.col .bc-cap{font-size:16px;line-height:1.55;margin:0 0 2px;max-width:none}
.col .bc-ctl{font-size:14px}
.col .bc-ctl :is(button,input){font-size:14px;border:1px solid var(--soft);border-radius:0;background:var(--paper);padding:2px 10px}
.col .bc-ctl button.on{background:var(--ink);color:var(--paper);border-color:var(--ink)}
.col .bc-note{color:var(--soft)}
.col .bc-table :is(th,td){border-color:var(--rule)}
/* the lead's words: one box, its first paragraph always in sight on a desk */
.lead{background:var(--wash);padding:9px 18px 10px;margin:0 0 14px;font-size:15px;line-height:1.65}
.lead p{max-width:none}
.lead>summary{list-style:none;display:grid;grid-template-columns:auto auto minmax(0,1fr);gap:0 14px;align-items:baseline}
.lead>summary::-webkit-details-marker{display:none}
.lead>summary::after{content:"展开全文";color:var(--link);text-decoration:underline;text-underline-offset:3px}
.lead[open]>summary::after{content:"收起"}
.lead .peek{grid-column:1/-1;grid-row:2}
.lead>:not(summary){margin-top:12px}
.fold{border-top:1px solid var(--rule);border-bottom:1px solid var(--rule);margin:14px 0 -1px;padding:9px 0;font-size:15px}
.fold>summary{color:var(--link)}
.fold>:not(summary){margin-top:10px}
.tbl{overflow-x:auto;margin:0 0 8px}
.tbl table{border-collapse:collapse;width:100%%;font-size:14.5px;line-height:1.55;font-variant-numeric:tabular-nums}
.tbl th{background:var(--wash);font-weight:600;text-align:left;padding:8px 12px;vertical-align:bottom}
.tbl td{border-bottom:1px solid var(--rule);padding:7px 12px;vertical-align:top}
.toc{position:fixed;right:20px;bottom:20px;z-index:60;font-size:15px;background:var(--paper);border:1px solid var(--ink)}
.toc>summary{list-style:none;padding:8px 18px;font-weight:600}
.toc>summary::-webkit-details-marker{display:none}
.toc nav{display:grid;padding:4px 18px 12px;max-width:300px;max-height:60vh;overflow:auto;border-top:1px solid var(--rule)}
.toc nav a{color:var(--ink);text-decoration:none;padding:5px 0;line-height:1.5}
.toc nav a:hover{text-decoration:underline}
/* the home page and a card */
.top{border-bottom:1px solid var(--rule)}
.bar{max-width:1144px;margin:0 auto;padding:12px 28px 0 36px;display:grid;grid-template-columns:auto minmax(200px,380px) 1fr;gap:0 32px;align-items:center}
.brand{font-size:20px;font-weight:700;color:var(--ink);text-decoration:none}
.find{position:relative;margin:0 0 10px}
.find input{width:100%%;background:var(--paper);border:1px solid var(--soft);border-radius:0;padding:7px 12px;font-size:15px}
.find input::placeholder{color:var(--soft);opacity:1}
.hits{position:absolute;left:0;right:0;top:100%%;z-index:50;background:var(--paper);border:1px solid var(--soft);border-top:0;margin:0;padding:4px 0;list-style:none}
.hits:empty{display:none}
.hits a{display:block;padding:7px 12px;color:var(--ink);text-decoration:none;font-size:15px;line-height:1.5}
.hits a:is(:hover,:focus){background:var(--wash)}
.ent{display:flex;gap:4px 26px;justify-self:end}
.ent a{color:var(--ink);text-decoration:none;padding:6px 0 9px;border-bottom:3px solid transparent}
.ent a:hover{border-color:var(--rule)}
.ent a[aria-current]{border-color:var(--ink);font-weight:600}
.home{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,432px);gap:0 64px}
.home h2{margin-top:28px}
.home .wide{grid-column:1/-1}
h2 span{font-size:14px;font-weight:400;color:var(--soft);margin-left:12px}
.you{color:var(--you)}
.ask{border-top:1px solid var(--rule);padding:13px 0 14px}
.ask .q{font-size:17px;line-height:1.6;font-weight:600;margin:0 0 9px}
.act{display:flex;flex-wrap:wrap;gap:8px 20px;align-items:center;font-size:14.5px}
.act .since{color:var(--soft)}
.copy{background:var(--you-wash);color:var(--you);border:1px solid var(--you);border-radius:0;padding:5px 14px;font-weight:600;cursor:pointer}
.copy:hover{background:var(--you);color:var(--paper)}
.act details{flex-basis:100%%}
.act details>summary{color:var(--link);width:max-content}
.day{font-size:14px;color:var(--soft);margin:14px 0 2px}
.new{list-style:none;margin:0;padding:0}
.new a{display:grid;grid-template-columns:28px minmax(0,1fr) auto;gap:0 14px;align-items:center;padding:8px 0;border-top:1px solid var(--rule);color:var(--ink);text-decoration:none}
.new a:hover b{text-decoration:underline;text-underline-offset:3px}
.new b{font-weight:600}
.new span{font-size:14px;color:var(--soft);margin-left:10px}
.new time{font-size:14px;color:var(--soft);font-variant-numeric:tabular-nums}
.runs{width:100%%;border-collapse:collapse}
.runs td{border-top:1px solid var(--rule);padding:10px 24px 10px 0;vertical-align:middle;line-height:1.55}
.runs td:last-child{padding-right:0;width:1%%}
.runs td:nth-child(2){font-size:15px;white-space:nowrap}
.runs .id{font-size:14px;color:var(--soft);margin-right:12px;white-space:nowrap}
.runs a.name{color:var(--ink);text-decoration:none;padding:2px 0}
.runs a.name:hover{text-decoration:underline}
.doors{display:flex;gap:8px}
.door{display:inline-flex;align-items:center;gap:8px;padding:3px 12px 3px 4px;text-decoration:none;border:1px solid transparent;font-size:14px;line-height:1.4;white-space:nowrap}
.door:hover{text-decoration:underline;text-underline-offset:3px}
.door svg{flex:none}
.none{display:inline-flex;align-items:center;padding:4px 12px;border:1px dashed var(--soft);color:var(--soft);font-size:14px;line-height:1.4;white-space:nowrap}
.say{font-size:17px;line-height:1.75;max-width:46em}
.two{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin:22px 0 10px}
.big{position:relative;display:grid;grid-template-rows:auto 1fr auto;gap:6px;min-height:232px;padding:16px 22px 14px;text-decoration:none;overflow:hidden}
.big .k{font-size:28px;line-height:1.3;font-weight:700}
.big .s{font-size:16px;line-height:1.7;max-width:30em;margin-top:24px}
.big .d{font-size:14px;line-height:1.5}
.big svg{position:absolute;right:18px;top:14px;width:210px;height:60px}
.big:hover .k{text-decoration:underline;text-underline-offset:5px;text-decoration-thickness:2px}
.log{list-style:none;margin:0;padding:0}
.log li{display:grid;grid-template-columns:92px minmax(0,1fr);gap:0 18px;border-top:1px solid var(--rule);padding:9px 0}
.log time{color:var(--soft);font-variant-numeric:tabular-nums}
@media (max-width:760px){
 body{line-height:1.7}
 .col{padding:0 16px 88px 20px}
 h1{font-size:23px;margin-top:16px}
 h2{font-size:19px;margin-top:40px}
 .answer{font-size:17px}
 .first,.facts,.home,.two{grid-template-columns:minmax(0,1fr)}
 .first{gap:22px 0}
 .nums li{grid-template-columns:84px minmax(0,1fr);gap:12px;padding:9px 0}
 .nums b{font-size:26px}
 .vs td{font-size:22px}
 .vs td:first-child{font-size:15px;white-space:normal}
 .facts .how{margin-top:12px}
 .lead{padding:9px 14px}
 .lead:not([open]) .peek{display:none}
 .read{grid-template-columns:minmax(0,1fr)}
 .read dd{margin-bottom:4px}
 .tbl table{min-width:660px}
 .toc{position:static;margin:26px 0 0;border-color:var(--rule)}
 .toc nav{max-width:none;max-height:none}
 .bar{grid-template-columns:auto minmax(0,1fr);gap:0 16px;padding:10px 16px 0 20px}
 .find{margin-bottom:6px}
 .ent{grid-column:1/-1;justify-self:stretch;justify-content:space-between;gap:4px 8px}
 .home h2{margin-top:22px}
 .home .wide{grid-column:auto}
 .runs,.runs :is(tbody,tr,td){display:block;width:auto}
 .runs tr{border-top:1px solid var(--rule);padding:10px 0 12px}
 .runs td,.runs td:last-child{border:0;padding:0;width:auto}
 .runs td:nth-child(2){white-space:normal;margin:2px 0 7px;color:var(--soft)}
 .two{gap:12px;margin-top:16px}
 .big{min-height:0;padding:12px 16px}
 .big .k{font-size:25px}
 .big svg{width:150px;height:44px;top:10px;right:12px}
 .big .s{font-size:15px;margin-top:10px}
}
/* a door opens into the page it leads to; only as the answer to a click */
rp-band{view-transition-name:rp-band}
::view-transition-group(rp-band){animation-duration:.28s}
::view-transition-old(root),::view-transition-new(root){animation-duration:.18s}
@media (prefers-reduced-motion:reduce){
 ::view-transition-group(*),::view-transition-old(*),::view-transition-new(*){animation:none!important}
}
"""


def _mix(a: str, b: str, share: float) -> str:
    """``share`` of colour ``a`` in colour ``b``."""
    x, y = (tuple(int(c[i : i + 2], 16) for i in (1, 3, 5)) for c in (a, b))
    return "#" + "".join(f"{round(p * share + q * (1 - share)):02x}" for p, q in zip(x, y))  # fmt: skip


def dark_kinds() -> Dict[str, dict]:
    """The seven kinds on a dark ground, for ``/embed`` only: the open ones deep and tinted, the ruled ones bright."""
    out = {}
    for key, k in KINDS.items():
        s = k["sign"] if not k["solid"] else k["bg"]
        out[key] = dict(
            k,
            bg=_mix(s, "#ffffff", 0.78) if k["solid"] else _mix(s, DARK["paper"], 0.34),
            ink="#ffffff" if k["solid"] else _mix(s, "#ffffff", 0.30),
            sign=_mix(k["sign"], "#ffffff", 0.45),
        )
    return out


def shell_css(look: str = "light") -> str:
    """The whole style of a new page; ``look`` is "light" except inside the dark app."""
    tokens = variables(DARK if look == "dark" else None)
    return f":root{{{tokens}}}" + SHELL_CSS % {"font": FONT, "figures": FIGURES}
