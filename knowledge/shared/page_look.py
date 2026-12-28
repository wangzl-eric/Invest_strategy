"""How the owner's pages look (G272): the type, the two text colours and the band on top of a page that says what kind of
page it is.

The kinds themselves (their names, what a page of each shows and what it does not) are ``KINDS`` in
``alpha_research/research_pack/home/reports.py``. Here is only how each one looks, so that the home server and, later, the
page builders draw one band. Plan: ``docs/plans/2026-12-23_research_pages_redesign.md``.
"""

from __future__ import annotations

import html
import random
from typing import List, NamedTuple, Sequence, Tuple
from urllib.parse import quote

FONT = "-apple-system,'PingFang SC','Hiragino Sans GB','Microsoft YaHei',sans-serif"
INK = "#18202c"  # text
LINK = "#1553a8"  # what can be clicked

# How wide a page is on a computer (G294: the owner found every page too narrow). One place for the home page, the saved
# reports (``home/layer.py``), a converted page (``home/mdhtml.py``) and any page built later. Below ``WIDE_FROM`` nothing
# of this applies: a phone and a tablet keep the page they had.
WIDE_FROM = 1101  # px of the window
MOST = 1760  # px: the main column of a report grows to this, then stands in the middle
SIDE = "clamp(24px,2.5vw,56px)"  # the quiet margin at each side
GUTTER = f"max({SIDE},calc(50% - {MOST // 2}px))"  # a report's margin at each side
LINE = "48em"  # a line of running text: 48 Chinese characters of its own size
# a served report is a sheet on a desk (home/layer.py), with this much desk beside it on a computer; the words of its
# band start where the words on the sheet start
DESK_MARGIN = 16  # px
BAND_GUTTER = f"max(calc({SIDE} + {DESK_MARGIN}px),calc(50% - {MOST // 2}px))"
#: what the page builders so far wrap a page in; each fills the body, and the body alone keeps the margin
COLUMNS = (
    "main",
    ".container",
    ".wrap",
    ".page",
    "#zh-front",
    "details",
    "details.original>summary",
)
_SVG = "svg:not(mjx-container svg)"  # a formula in a line of text is no picture
_THINGS = f"div,section,table,img,{_SVG},canvas,figure,video,iframe,pre,details,input,select,button,script"


def wide_css(root: str = "html") -> str:
    """The width rule of a report. ``root`` stands before every selector: the layer puts its own class there, to win over
    the page's style.

    The main column fills the window up to ``MOST``. Charts, tables and rows of charts use all of it. Running text, and a
    box that holds nothing but text (the lead's box too), keep a line of ``LINE`` and start at the same left edge.
    """
    text = (
        # words and lists; one that holds a picture, a chart or a table takes the full column
        f":is(p,ul,ol,dl,blockquote,figcaption):not(:has({_THINGS}))"
    )
    box = (
        # a box of nothing but words; an empty one waits for its chart, which must see the full width
        f"div:not(:empty,.toc,.js-plotly-plot *,.plotly-graph-div,mjx-container *):not(:has({_THINGS}))",
        # 主管的读法: a title of 16 px and the words under it
        ':is(div,section):has(>div[style*="font-weight:600;font-size:16px"]):not(:has(table,img,svg,canvas))',
    )
    return (
        f"@media (min-width:{WIDE_FROM}px){{"
        f"{root} body{{box-sizing:border-box;width:auto!important;max-width:none!important;margin-left:0!important;"
        f"margin-right:0!important;padding-left:{GUTTER}!important;padding-right:{GUTTER}!important}}"
        f"{root} body :is({','.join(COLUMNS)}){{width:auto;max-width:none!important;margin-left:0!important;"
        "margin-right:0!important}"
        f"{root} body>:is(main,.container,.wrap,.page,#zh-front){{padding-left:0!important;padding-right:0!important}}"
        f"{root} body {text}{{max-width:{LINE}}}"
        # an item of a list that keeps the full column for a table in another item; a paragraph with a width of its own
        f"{root} body li:not(:has(div,section,table,img,{_SVG},canvas,figure,iframe,pre)){{max-width:{LINE}}}"
        f"{root} body p[style*='max-width']{{max-width:{LINE}!important}}"
        f"{root} body :is({','.join(box)}){{max-width:calc({LINE} + 40px)}}"
        # a table of contents: its links stand in as many columns as fit
        f"{root} body .toc{{max-width:none}}{root} body .toc:not(ol,ul)>:is(ol,ul){{max-width:none;columns:20em}}"
        "}"
    )


# The look of the strategy basket page (G293, look B, the owner's choice on 2026-12-24), since 2026-12-26 the look of
# every page (DX202): a white sheet on a tinted desk, with round slots cut through it. Its colours, corners, type sizes
# and spacing stand here once, as CSS variables; :func:`desk_parts` draws what the pages share with them. Text has a
# contrast of at least 4.5 to 1 against what it stands on, and nothing is smaller than 13 px.
DESK = {
    "--desk-ground": "#dbe4ee",
    "--desk-sheet": "#ffffff",
    "--desk-ink": INK,
    "--desk-ink2": "#4f5b6d",
    "--desk-accent": LINK,
    "--desk-accent-dark": "#0c3a75",
    "--desk-accent-soft": "#eef4fc",
    "--desk-fill": "#f1f4f8",  # a soft ground on a sheet: table heads, a block inside a tile
    "--desk-line": "#dbe4ee",  # a hairline between the rows of a table or a list
    "--desk-well": "#c4d0de",  # a slot's edge and a key that is not pressed
    "--desk-edge": "#b0c0d2",  # the dots of a scale
    "--desk-slot": "#dbe4ee",  # a slot has the desk's colour: it is cut through the sheet
    "--desk-warn": "#7a4100",
    "--desk-you": "#ffefcc",  # behind what waits on the owner
    "--desk-good": "#17703f",  # 通过
    "--desk-good-soft": "#e8f1ec",  # not see-through: a chip reads the same on the desk and on a sheet
    "--desk-bad": "#ad2f27",  # 没通过
    "--desk-bad-soft": "#f8ecec",
    "--desk-basket": "#1f5fbf",
    "--desk-basket-trail": "#a6c1e8",
    "--desk-pool": "#d97706",
    "--desk-corner-sheet": "36px",
    "--desk-corner-card": "28px",  # a row or a tile that stands on the desk
    "--desk-corner-key": "12px",
    "--desk-corner-round": "999px",
    "--desk-size-answer": "34px",
    "--desk-size-title": "30px",
    "--desk-size-head": "20px",
    "--desk-size-name": "17px",
    "--desk-size-text": "16px",
    "--desk-size-small": "14px",
    "--desk-size-figure": "32px",
    "--desk-gap-1": "4px",
    "--desk-gap-2": "8px",
    "--desk-gap-3": "14px",
    "--desk-gap-4": "20px",
    "--desk-gap-5": "28px",
    "--desk-gap-6": "36px",
    "--desk-list": "324px",  # the column of strategies on a computer
    "--desk-slot-height": "48px",
    "--desk-figure-font": "'Avenir Next',ui-rounded,-apple-system,'PingFang SC',sans-serif",
    "--desk-most": f"{MOST}px",
    "--desk-side": SIDE,
    "--desk-font": (
        '-apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", '
        '"Microsoft YaHei", sans-serif'
    ),
}
#: the colours that change on a dark ground (the dashboard's frame); every other variable stays
DESK_DARK = {
    "--desk-ground": "#0f1115",
    "--desk-sheet": "#181b1f",
    "--desk-ink": "#e6eaf0",
    "--desk-ink2": "#9aa6b6",
    "--desk-accent": "#7db4ff",
    "--desk-accent-dark": "#a9ccff",
    "--desk-accent-soft": "rgba(125,180,255,.12)",
    "--desk-fill": "#101216",
    "--desk-line": "#262a31",
    "--desk-well": "#2a2e35",
    "--desk-edge": "#3a404a",
    "--desk-slot": "#101216",
    "--desk-warn": "#ffc46b",
    "--desk-you": "#3a2c10",
    "--desk-good": "#6fce97",
    "--desk-good-soft": "#263832",
    "--desk-bad": "#ff938a",
    "--desk-bad-soft": "#3d2e30",
    "--desk-basket": "#7db4ff",
    "--desk-basket-trail": "#34507a",
    "--desk-pool": "#f59e0b",
}


def desk_css(root: str = ":root", dark: str = ".rh.rh-dark") -> str:
    """The variables of :data:`DESK` on ``root`` and those of :data:`DESK_DARK` on ``dark``, two CSS selectors."""
    rules = ((root, DESK), (dark, DESK_DARK))
    return "".join(
        f"{at} {{ " + " ".join(f"{k}: {v};" for k, v in said.items()) + " }\n"
        for at, said in rules
    )


#: the rules of :func:`desk_parts`; ``ROOT`` stands for the selector the variables are on
_PARTS = """
ROOT { background: var(--desk-ground); color: var(--desk-ink); font: var(--desk-size-text)/1.6 var(--desk-font);
  -webkit-font-smoothing: antialiased; font-variant-numeric: tabular-nums; }
ROOT a { color: var(--desk-accent); text-decoration: none; }
ROOT a:hover { color: var(--desk-accent-dark); text-decoration: underline; }
ROOT h1, ROOT h2, ROOT h3, ROOT h4 { color: var(--desk-ink); font-weight: 600; letter-spacing: -0.01em; margin: 0;
  line-height: 1.35; }
ROOT h3 { font-size: var(--desk-size-name); margin: 20px 0 8px; }
ROOT code { color: var(--desk-ink2); font-size: max(13px, 0.9em); }
ROOT small { color: var(--desk-ink2); font-size: 13px; font-weight: 500; margin-left: 3px; }
ROOT :focus-visible { outline: 3px solid var(--desk-accent); outline-offset: 2px; }

/* the header on the desk: the title, the live mark, the tabs as round keys and the search for a card */
ROOT .rh-top { background: var(--desk-ground); border-bottom: 0; }
ROOT .rh-brand, ROOT .rh-brand a { color: var(--desk-ink); font-size: var(--desk-size-name); font-weight: 600;
  white-space: nowrap; }
ROOT .rh-live { font-size: 13px; color: var(--desk-ink2); white-space: nowrap; }
ROOT .rh-live i { display: inline-block; width: 8px; height: 8px; border-radius: 50%; background: var(--desk-good);
  margin-right: 6px; vertical-align: 1px; }
ROOT .rh-live.rh-off i { background: var(--desk-ink2); }
ROOT .rh-stamp { font-size: 13px; color: var(--desk-ink2); }
ROOT .rh-tabs { display: flex; gap: 4px; overflow-x: auto; scrollbar-width: none; padding-bottom: 8px; }
ROOT .rh-tabs label, ROOT .rh-tabs a { display: inline-block; padding: 7px 14px; border-radius: var(--desk-corner-round);
  font-size: var(--desk-size-small); font-weight: 500; color: var(--desk-ink2); cursor: pointer; white-space: nowrap; }
ROOT .rh-tabs label:hover, ROOT .rh-tabs a:hover { color: var(--desk-ink); background: var(--desk-accent-soft);
  text-decoration: none; }
ROOT .rh-tabs a[aria-current] { background: var(--desk-sheet); color: var(--desk-accent); }
ROOT .rh-tabs a:focus-visible { outline-offset: -3px; }
ROOT .rh-tabs .rh-cnt { color: var(--desk-ink2); font-weight: 400; margin-left: 4px; }
ROOT .rh-find { margin: 0; }

/* inputs */
ROOT input[type=search], ROOT input[type=text], ROOT select { font: var(--desk-size-small)/1.5 var(--desk-font);
  min-height: 34px; color: var(--desk-ink); background: var(--desk-sheet); border: 1px solid var(--desk-well);
  border-radius: var(--desk-corner-round); padding: 4px 14px; }
ROOT select { padding: 4px 10px; }
ROOT .rh-find input { width: 13em; max-width: 100%; min-height: 28px; padding: 4px 10px; font-size: 13px;
  line-height: 1.2; }

/* sheets on the desk, and the tiles that stand on it */
ROOT .rh-panel, ROOT .rh-thead { background: var(--desk-sheet); border: 0; border-radius: var(--desk-corner-sheet); }
ROOT .rh-panel { padding: 26px 32px 28px; margin-bottom: var(--desk-gap-4); min-width: 0; }
ROOT .rh-phead { display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; margin-bottom: 14px; }
ROOT .rh-phead h2 { font-size: var(--desk-size-head); }
ROOT .rh-phead .rh-sub { font-size: var(--desk-size-small); color: var(--desk-ink2); margin: 0; }
ROOT .rh-sc { background: var(--desk-sheet); border: 0; border-radius: var(--desk-corner-card); }

/* one kind of key, with an edge under it; what a page is there to do is the blue one */
ROOT button.rh-copy, ROOT a.rh-mini, ROOT span.rh-mini { display: inline-flex; align-items: center; min-height: 34px;
  border: 0; border-radius: var(--desk-corner-key); font: 600 var(--desk-size-small)/1.5 var(--desk-font);
  white-space: nowrap; }
ROOT button.rh-copy { padding: 6px 16px; cursor: pointer; background: var(--desk-accent); color: var(--desk-sheet);
  box-shadow: 0 3px 0 var(--desk-accent-dark); margin-bottom: 3px; }
ROOT button.rh-copy:hover { background: var(--desk-accent-dark); }
ROOT a.rh-mini { padding: 4px 12px 4px 8px; background: var(--desk-sheet); color: var(--desk-accent);
  box-shadow: 0 3px 0 var(--desk-well); margin-bottom: 3px; }
ROOT a.rh-mini:hover { background: var(--desk-accent-soft); text-decoration: none; }
ROOT span.rh-mini.rh-none { padding: 4px 12px; font-weight: 400; color: var(--desk-ink2);
  border: 1px dashed var(--desk-edge); margin-bottom: 3px; }

/* a folded block opens with a soft key */
ROOT details { margin: 10px 0; }
ROOT summary { display: inline-block; max-width: 100%; vertical-align: top; min-height: 34px; padding: 6px 14px 6px 12px;
  border-radius: var(--desk-corner-key); background: var(--desk-accent-soft); color: var(--desk-accent-dark);
  font-size: var(--desk-size-small); font-weight: 600; line-height: 1.55; cursor: pointer; list-style: none; }
ROOT summary::-webkit-details-marker { display: none; }
ROOT summary::before { content: "▸"; display: inline-block; width: 14px; color: var(--desk-ink2); }
ROOT li summary { font-weight: 400; }  /* a fold of one line of a list is a small, light one */
ROOT details[open] > summary::before { content: "▾"; }
ROOT summary:hover { background: var(--desk-well); }
ROOT details > .rh-body { padding: 10px 2px 4px; }

/* tables */
ROOT table { width: 100%; border-collapse: collapse; font-size: var(--desk-size-small); }
ROOT th { color: var(--desk-ink2); font-weight: 500; font-size: 13px; text-align: left; padding: 8px 10px;
  border-bottom: 1px solid var(--desk-well); white-space: nowrap; background: var(--desk-fill); }
ROOT td { padding: 8px 10px; border-bottom: 1px solid var(--desk-line); vertical-align: top; }
ROOT tr:hover td { background: var(--desk-accent-soft); }

/* chips: a state is round, a result (通过, 没通过, 还没检验) a small square; colour only where it means something */
ROOT .rh-pill, ROOT .rh-tag { display: inline-flex; align-items: center; font-size: 13px; line-height: 20px;
  padding: 0 10px; border-radius: var(--desk-corner-round); border: 1px solid transparent; white-space: nowrap; }
ROOT .rh-pill { font-weight: 600; color: var(--desk-ink2); background: var(--desk-fill); }
ROOT.rh-dark .rh-pill { background: var(--desk-well); }  /* on a dark sheet the fill is too close to it */
ROOT .rh-tag { color: var(--desk-accent-dark); background: var(--desk-accent-soft); margin-right: 4px; }
ROOT .rh-tag.rh-rec { color: var(--desk-ink); border-color: var(--desk-ink2); }
ROOT .rh-pill.rh-blocked { color: var(--desk-ink); border-color: var(--desk-ink2); }
ROOT .rh-pill.rh-owner { color: var(--desk-warn); background: var(--desk-you); }
ROOT .rh-pill.rh-pass, ROOT .rh-pill.rh-fail, ROOT .rh-pill.rh-open { border-radius: 6px; }
ROOT .rh-pill.rh-pass { color: var(--desk-good); background: var(--desk-good-soft); }
ROOT .rh-pill.rh-fail { color: var(--desk-bad); background: var(--desk-bad-soft); }
ROOT .rh-pill.rh-open { background: transparent; border: 1px dashed var(--desk-ink2); }

ROOT input::placeholder { color: var(--desk-ink2); opacity: 1; }

/* notes: 怎么看 and 说明什么, plain words under what they explain */
ROOT .rh-read { font-size: var(--desk-size-small); color: var(--desk-ink2); margin: 10px 0 4px; }
ROOT .rh-read b { color: var(--desk-ink); font-weight: 600; }
ROOT .rh-mute { color: var(--desk-ink2); }
ROOT .rh-small { font-size: var(--desk-size-small); }
ROOT .rh-warn { color: var(--desk-ink); font-weight: 600; }

@media (max-width: 760px) {
  ROOT .rh-tabs { flex-wrap: wrap; overflow: visible; }
  ROOT .rh-tabs label, ROOT .rh-tabs a { display: inline-flex; align-items: center; min-height: 40px; font-size: 13px;
    padding: 6px 6px 7px; }  /* seven entries on one row */
  ROOT .rh-panel, ROOT .rh-thead { border-radius: 24px; }
  ROOT .rh-panel { padding: 18px 16px 20px; }
  /* a finger needs about 40 px: the tabs, the boxes, the keys and the folds are that high on a phone */
  ROOT input[type=search], ROOT input[type=text], ROOT select, ROOT .rh-find input { min-height: 40px; }
  ROOT button.rh-copy, ROOT a.rh-mini, ROOT span.rh-mini { min-height: 40px; }
  ROOT summary { min-height: 40px; padding-top: 9px; padding-bottom: 9px; }
}
"""


def desk_parts(root: str = ".rh") -> str:
    """The parts every page shares, drawn with the variables of :data:`DESK`, which must stand on ``root``
    (:func:`desk_css`): the desk and its header (title, live mark, tabs as round keys, the card search), sheets and tiles,
    keys, folded blocks, tables, chips, inputs, notes and the focus ring. A page keeps its own layout. ``root`` stands
    before every selector; the class names are the home server's (``rh-``), a page without them gets the rules on
    elements."""
    return _PARTS.replace("ROOT", root)


class Look(NamedTuple):
    ground: str  # the band's background
    words: str  # its text
    sign: str  # the drawing, and the strip at the left while scrolling
    solid: bool  # a solid ground: a trading rule was tested (回测, 筛选)


#: kind key (``reports.KINDS`` and ``unknown``) -> how it looks. No green, red or amber: none reads as a verdict.
LOOKS = {
    "explore": Look("#dcf0f6", "#07566f", "#0b7fa3", False),
    "backtest": Look("#2d2673", "#ffffff", "#a9a0f0", True),
    "screen": Look("#6151b3", "#ffffff", "#d6cffa", True),
    "event": Look("#f5e3ef", "#7b2459", "#a8437f", False),
    "review": Look("#e4eaf0", "#374c61", "#5d7488", False),
    "data": Look("#efe7de", "#5f4630", "#8b6c50", False),
    "note": Look("#ececec", "#424242", "#7a7a7a", False),
    "unknown": Look("#d9d9d9", "#262626", "#6b6b6b", False),
}

W, H = 460, 132  # the box a band's sign is drawn in
_CURVE = (0.86, 0.80, 0.83, 0.71, 0.66, 0.70, 0.55, 0.48, 0.52, 0.41, 0.36, 0.62, 0.70, 0.60, 0.51, 0.47, 0.36, 0.30, 0.33, 0.20, 0.13)  # fmt: skip


def _dots(
    n: int, w: float, h: float, r: Tuple[float, float]
) -> List[Tuple[float, float, float]]:
    """A loose cloud that leans up to the right: many observations, no rule."""
    rnd = random.Random(103)  # the same picture on every page
    out: List[Tuple[float, float, float]] = []
    while len(out) < n:
        x = w * rnd.betavariate(2.2, 1.6)
        y = h * (0.80 - 0.52 * x / w) + rnd.gauss(0, h * 0.20)
        if 3 < y < h - 3:
            out.append((round(x, 1), round(y, 1), round(rnd.uniform(*r), 1)))
    return out


def _curve(w: float, h: float) -> str:
    """One line with one fall in it: a rule followed through time."""
    step = w / (len(_CURVE) - 1)
    return "M" + "L".join(f"{i * step:.1f} {p * h:.1f}" for i, p in enumerate(_CURVE))


def sign(kind: str, w: float = W, h: float = H, small: bool = False) -> str:
    """The inside of a kind's sign, as SVG in a ``w`` by ``h`` box: dots for 数据探索, a line for 回测; none if unknown."""
    if kind == "unknown":
        return ""
    c = LOOKS[kind].sign
    t = 2 if small else 3
    line = f'fill="none" stroke="{c}" stroke-width="{t}" stroke-linejoin="round" stroke-linecap="round"'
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
        r = 1.8 if small else 6
        return f'<path d="M0 {y:.1f}H{w}" {line}/>' + "".join(
            f'<circle cx="{a * w:.1f}" cy="{b * h:.1f}" r="{r}" fill="{c}"/>'
            for a, b in (dots[1::2] if small else dots)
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
    """The small mark beside a page's name."""
    return (
        '<svg class="rp-sw" viewBox="0 0 28 20" width="28" height="20" aria-hidden="true">'
        f'<rect width="28" height="20" fill="{LOOKS[kind].ground}"/>'
        f'<svg x="1" y="1" width="26" height="18" viewBox="0 0 26 18">{sign(kind, 26, 18, small=True)}</svg></svg>'
    )


def favicon(kind: str) -> str:
    """The same mark for the browser tab, as a data address."""
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 28 28">'
        f'<rect width="28" height="28" fill="{LOOKS[kind].ground}"/>'
        f'<svg x="1" y="5" width="26" height="18" viewBox="0 0 26 18">{sign(kind, 26, 18, small=True)}</svg></svg>'
    )
    return "data:image/svg+xml," + quote(svg)


_CSS = """
:host{display:block;font-family:%(font)s;-webkit-font-smoothing:antialiased}
*{box-sizing:border-box}
.edge{position:fixed;left:0;top:0;bottom:0;width:8px;z-index:2147483000}
.band{display:grid;grid-template-columns:auto minmax(0,1fr) minmax(0,380px);grid-template-rows:auto auto;column-gap:18px;row-gap:3px;padding:10px 28px 11px 36px}
.sign{grid-column:3;grid-row:1/-1;width:100%%;height:100%%;max-height:92px;align-self:center}
p{margin:0}
a{color:inherit;text-underline-offset:3px}
a:focus-visible{outline:3px solid currentColor;outline-offset:2px}
.head{grid-column:1/3;grid-row:1;display:flex;flex-wrap:wrap;align-items:center;gap:4px 30px;font-size:14px;line-height:1.5}
.way{display:flex;flex-wrap:wrap;gap:0 18px}
.way a{text-decoration-thickness:1px;padding:2px 0;margin:-2px 0}
.way form{margin:-3px 0}
.way input{font:13px %(font)s;color:#18202c;background:#fff;border:1px solid #d5dbe4;border-radius:4px;padding:1px 8px;width:13em;min-height:24px}
.kind{grid-column:1;grid-row:2;font-size:32px;line-height:1.3;font-weight:700;white-space:nowrap}
.is{grid-column:2;grid-row:2;font-size:15px;line-height:1.6;align-self:end;padding-bottom:4px}
.pair{display:flex;flex-wrap:wrap;align-items:center;gap:6px 10px;line-height:1.4}
.door{display:inline-flex;align-items:center;gap:8px;padding:3px 12px 3px 4px;text-decoration:none;border:1px solid transparent}
.door:hover{text-decoration:underline}
.door svg{flex:none}
.here{padding:3px 0}
.say{grid-column:1/3;font-size:15px;line-height:1.6;margin-top:4px}
.say a{display:inline-block;padding:1px 0;font-weight:600}
/* the words of the band start where the page under it starts (G294) */
@media (min-width:%(from)spx){.band{padding-left:max(36px,%(gutter)s);padding-right:max(28px,%(gutter)s)}}
@media (max-width:760px){
 .edge{width:6px}
 .band{grid-template-columns:auto minmax(0,1fr);grid-template-rows:none;column-gap:14px;padding:10px 14px 12px 20px}
 .head{display:contents}
 .way,.pair,.is,.say{grid-column:1/-1}
 .way{grid-row:1}
 .kind{grid-row:2;font-size:28px}
 .sign{grid-column:2;grid-row:2;height:42px}
 .is{grid-row:3;font-size:14px;padding:0}
 .pair{grid-row:4;margin-top:5px}
 .say{grid-row:5;font-size:14px}
}
@media print{.edge{position:absolute}}
"""
#: the band over such a sheet (``band(sheet=True)``), on top of the style above, which stays as it is: the builders of the
#: handbooks write that one into their saved pages
_SHEET_CSS = (
    ".band{padding:10px 32px 11px 40px}"
    f"@media (min-width:{WIDE_FROM}px){{.band{{padding-left:{BAND_GUTTER};padding-right:{BAND_GUTTER}}}}}"
    "@media (max-width:760px){.band{padding:10px 14px 12px 16px}.way{row-gap:6px}}"
)


def _door(kind: str, name: str, href: str) -> str:
    """A link to another page, wearing that page's kind."""
    look = LOOKS[kind]
    edge = "rgba(255,255,255,.55)" if look.solid else look.sign
    return (
        f'<a class="door" href="{html.escape(href)}" style="background:{look.ground};color:{look.words};border-color:{edge}">'
        f"{swatch(kind)}<span>{html.escape(name)}</span></a>"
    )


def band(
    kind: str,
    name: str,
    about: str,
    card: str = "",
    card_label: str = "",
    day: str = "",
    doors: Sequence[Tuple[str, str, str]] = (),
    note: str = "",
    find: str = "",
    sheet: bool = False,
) -> str:
    """The band, as HTML for the top of the body.

    ``name`` and ``about`` are the kind's words; ``card`` and ``card_label`` make the way to the card's thread; ``doors``
    are the card's other pages as (kind key, kind name, address); ``note`` is one more line of trusted HTML; ``find`` is
    the address of the server's search for a card, '' for a page no server answers (G272); ``sheet`` spaces the band for
    the sheet under it (look B over a saved page). It sits in a shadow root: no rule of the page reaches it and none of its
    own leaks out.
    """
    look = LOOKS[kind]
    way = '<a href="/">研究主页</a>'
    if card:
        way += f'<a href="/topic/{html.escape(card)}">{html.escape(card_label or card)}</a>'
    if day:
        way += f"<span>{html.escape(day)} 做的</span>"
    if find:
        way += (
            f'<form role="search" action="{html.escape(find)}" method="get">'
            '<input type="search" name="q" placeholder="找卡：编号或名字" aria-label="找卡：编号或名字"></form>'
        )
    pair = "".join(_door(*d) for d in doors)
    if pair:
        pair = f'<span class="here">同一张卡的另一页：</span>{pair}'
    edge = look.ground if look.solid else look.sign
    drawn = sign(kind)
    picture = (
        f'<svg class="sign" viewBox="0 0 {W} {H}" preserveAspectRatio="xMaxYMid meet" aria-hidden="true">{drawn}</svg>'
        if drawn
        else ""
    )
    return (
        f'<rp-band data-kind="{kind}"><template shadowrootmode="open"><style>{_CSS % {"font": FONT, "from": WIDE_FROM, "gutter": GUTTER}}{_SHEET_CSS if sheet else ""}'
        f".band{{background:{look.ground};color:{look.words}}}.edge{{background:{edge}}}</style>"
        f'<div class="edge" aria-hidden="true"></div><header class="band">{picture}'
        f'<div class="head"><nav class="way" aria-label="回去的路">{way}</nav>'
        + (f'<nav class="pair" aria-label="这张卡的其他页">{pair}</nav>' if pair else "")
        + "</div>"
        f'<p class="kind">{html.escape(name)}</p><p class="is">{html.escape(about)}</p>'
        + (f'<p class="say">{note}</p>' if note else "")
        + "</header></template></rp-band>"
    )
