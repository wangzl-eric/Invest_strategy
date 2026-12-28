"""The home page and the thread pages as HTML (G191). No I/O here: everything comes from :mod:`state`.

The text is Chinese because the owner reads it. Whatever only a researcher needs (ids, run numbers, code and file names, the
English record) goes into one folded line per block, 出处（给研究员看）, written by :func:`_origin` (G284).
"""

from __future__ import annotations

import html
import logging
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Sequence, Tuple
from urllib.parse import quote, quote_plus

from alpha_research.research_pack.home import (
    bridge,
    curves,
    effort,
    figures,
    findings_view,
    pipeline,
    reading,
)
from alpha_research.research_pack.home import reports as reports_mod
from alpha_research.research_pack.home import state, wide, words
from alpha_research.research_pack.home.threads import Entry
from knowledge.shared import page_look

LOG = logging.getLogger(__name__)
GITHUB = "https://github.com/wangzl-eric/Invest_strategy"
BASE = "http://localhost:8765"
SECTIONS = (
    ("now", "现在"),
    ("ask", "等你决定"),
    ("pipe", "研究管线"),
    ("effort", "精力分布"),
    ("team", "团队"),
    ("topics", "研究主题"),
    ("rules", "原则"),
    ("src", "来源"),
)
SHOWN = 12  # rows of a list shown before the fold
STATUS_ZH = {
    "running": "在做",
    "review": "等审",
    "blocked": "卡住",
    "queued": "排队",
    "done": "完成",
}
BUCKET_NOTE = {
    "active": "正在做，或者在等一个决定（你的或主管的），或者已通过、等着进策略池。",
    "queued": "想法已经能检验，还没有人开始。",
    "done": "试验跑完、探索后关闭，或者初筛时关闭。最近的在上。",
    "held": "缺数据、缺工具，或者眼下没有下一步。每行写了原因。",
    "pool": "已经登记在策略池里。",
    "method": "讲方法的卡，用在别的研究里，本身不做试验。",
}

#: the colours only charts and figures use: c1-c4 lines, k1-k5 bars; and the one the shared look has no name for
_CHART_LIGHT = {
    "veil": "rgba(255,255,255,.92)",
    "c1": "#257de0",
    "c2": "#c2650f",
    "c3": "#00896b",
    "c4": "#6a4ce2",
    "k1": "#257de0",
    "k2": "#f47230",
    "k3": "#00b894",
    "k4": "#f2a600",
    "k5": "#8a94a6",
}
_CHART_DARK = {
    "veil": "rgba(24,27,31,.88)",
    "c1": "#4da6ff",
    "c2": "#fbbf24",
    "c3": "#34d399",
    "c4": "#a78bfa",
    "k1": "#4da6ff",
    "k2": "#fb923c",
    "k3": "#34d399",
    "k4": "#fbbf24",
    "k5": "#6b7280",
}
#: the page's short colour names and the shared variable each one is
_NAMES = (
    ("bg", "sheet"),
    ("bg2", "fill"),
    ("card", "sheet"),
    ("hover", "fill"),
    ("line", "well"),
    ("line2", "line"),
    ("tx", "ink"),
    ("tx2", "ink2"),
    ("tx3", "ink2"),
    ("blue", "accent"),
    ("blue2", "accent-dark"),
    ("green", "good"),
    ("red", "bad"),
    ("amber", "warn"),
    ("you", "you"),
    ("say", "accent-soft"),
)


def _tokens_css() -> str:
    """The colour names the pages draw with (--tx, --bg2, --blue …), each a colour of the shared look
    (:data:`page_look.DESK`, and :data:`page_look.DESK_DARK` in the dashboard's frame), and the two families of type.
    """
    dark = {**page_look.DESK, **page_look.DESK_DARK}
    fonts = {"r": "12px", "sans": "var(--desk-font)", "num": "var(--desk-figure-font)"}
    sets = (
        (".rh", page_look.DESK, {**_CHART_LIGHT, **fonts}),
        (".rh.rh-dark", dark, _CHART_DARK),
    )
    out = []
    for at, desk, own in sets:
        said = {**{name: desk[f"--desk-{d}"] for name, d in _NAMES}, **own}
        out.append(
            f"{at} {{ " + " ".join(f"--{k}: {v};" for k, v in said.items()) + " }\n"
        )
    return "".join(out)


#: the research pages' own rules, after the shared ones: where things stand and how the parts of each tab look
_PAGE_CSS = """
.rh { min-height: 100vh; text-align: left; }
.rh *, .rh *::before, .rh *::after { box-sizing: border-box; }
.rh p { margin: 6px 0; }
.rh ul, .rh ol { margin: 6px 0; padding-left: 20px; }
.rh .rh-n { text-align: right; white-space: nowrap; }
.rh .rh-nw { white-space: nowrap; }
.rh .rh-tabin, .rh .rh-sbx, .rh .rh-viewin { position: absolute; opacity: 0; pointer-events: none; }

/* where the header stands: title, live mark, read time and search on one row, the tabs under them */
.rh .rh-top { position: sticky; top: 0; z-index: 20; }
.rh .rh-top .rh-in { max-width: 1440px; margin: 0 auto; padding: 8px 32px 0; display: flex; flex-wrap: wrap;
  align-items: center; gap: 4px 16px; }
.rh .rh-stamp { flex: 1 1 260px; }
.rh .rh-tabs { flex: 1 0 100%; }
.rh-tab-css
.rh .rh-panes { max-width: 1440px; margin: 0 auto; padding: 14px 32px 64px; }
.rh .rh-pane { display: none; }
.rh .rh-pane.rh-solo { display: block; }

.rh .rh-body :is(a, p) { overflow-wrap: anywhere; } /* a run's long name must not push a phone sideways */
.rh .rh-body { overflow-wrap: break-word; }
.rh .rh-scroll { overflow-x: auto; }
.rh .rh-keys { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin: 0 0 10px; font-size: var(--desk-size-small); }
.rh .rh-words { display: grid; grid-template-columns: max-content 1fr; gap: 4px 14px; margin: 0; font-size: var(--desk-size-small); }
.rh .rh-words dt { font-weight: 600; }
.rh .rh-words dd { margin: 0; color: var(--tx2); }

/* the gallery's tiles and the basket */
.rh .rh-top2 { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 4px 6px; }
.rh .rh-top2 > span:last-child { display: inline-flex; gap: 4px; flex-wrap: wrap; }
.rh .rh-id { white-space: nowrap; font-size: 13px; color: var(--tx2); font-family: "JetBrains Mono", SFMono-Regular, Menlo, monospace; }
.rh .rh-go { font-size: var(--desk-size-small); margin-top: 4px; }

/* 今天 (G272): what waits on the owner stands on the desk, each thing on its own white card; what is new beside it,
   what runs below, both on white sheets */
.rh .rh-today { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 6fr); gap: 0 20px; align-items: start; }
.rh .rh-today > .rh-panel:first-child { background: transparent; border-radius: 0; padding: 8px 0 0; }
.rh .rh-today > .rh-panel:first-child .rh-phead { margin-bottom: 16px; }
.rh .rh-today > .rh-panel:first-child .rh-phead h2 { font-size: var(--desk-size-title); }
.rh ul.rh-waits, .rh ul.rh-fresh, .rh ul.rh-run { list-style: none; padding: 0; margin: 0; }
.rh li.rh-wait { background: var(--desk-sheet); border-radius: var(--desk-corner-card); padding: 16px 22px 14px; margin-bottom: 8px; }
.rh .rh-wtop { display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; }
.rh .rh-wt { font-size: var(--desk-size-name); font-weight: 600; line-height: 1.45; }
.rh .rh-since { font-size: 13px; line-height: 22px; color: var(--amber); background: var(--you); border-radius: var(--desk-corner-round); padding: 0 10px; white-space: nowrap; }
.rh .rh-wdo { display: flex; flex-wrap: wrap; gap: 6px 10px; align-items: center; margin-top: 10px; }
.rh .rh-wdo > a:not(.rh-mini) { display: inline-flex; align-items: center; min-height: 34px; padding: 4px 14px; border-radius: var(--desk-corner-key); background: var(--desk-sheet); box-shadow: 0 3px 0 var(--desk-well); margin-bottom: 3px; font-size: var(--desk-size-small); font-weight: 600; }
.rh .rh-wdo > a:not(.rh-mini):hover { background: var(--desk-accent-soft); text-decoration: none; }
.rh li.rh-wait details { margin: 0; }
.rh li.rh-wait details[open] { flex-basis: 100%; }
.rh li.rh-wait summary { min-height: 34px; font-size: var(--desk-size-small); }
.rh li.rh-wait details > .rh-body { padding: 8px 2px 0; }
.rh .rh-qs { display: grid; gap: 8px; }
.rh .rh-ask { background: var(--desk-sheet); border-radius: var(--desk-corner-card); padding: 14px 20px; }
.rh .rh-ask .rh-q, .rh li.rh-wait .rh-q { font-weight: 600; margin: 4px 0; }
.rh .rh-say { background: var(--desk-accent-soft); border-radius: var(--desk-corner-key); padding: 10px 14px; margin: 8px 0; }
.rh .rh-say span { display: block; font-size: 13px; color: var(--tx2); }
.rh .rh-say b { color: var(--blue2); }
.rh .rh-dflt { font-size: var(--desk-size-small); color: var(--tx2); }
.rh ul.rh-fresh li { padding: 4px 0; min-height: 28px; font-size: var(--desk-size-small); }
.rh ul.rh-fresh li.rh-day { font-size: 13px; font-weight: 600; color: var(--tx2); margin-top: 12px; border-bottom: 1px solid var(--desk-line); min-height: 0; }
.rh ul.rh-fresh li.rh-day:first-child { margin-top: 0; }
.rh ul.rh-fresh svg, .rh .rh-mini > svg { vertical-align: -5px; margin-right: 6px; }
.rh ul.rh-run { columns: 48em; column-gap: 40px; font-size: var(--desk-size-small); }
.rh ul.rh-run li { display: grid; grid-template-columns: minmax(0, 3fr) minmax(12em, 1fr) 17em; gap: 4px 16px; align-items: center; padding: 8px 0; border-bottom: 1px solid var(--desk-line); break-inside: avoid; }
.rh ul.rh-run .rh-rc b { margin-right: 6px; font-weight: 600; }
.rh .rh-where { display: flex; gap: 8px; align-items: center; color: var(--tx2); font-size: 13px; white-space: nowrap; }
.rh .rh-pages { display: flex; gap: 8px; flex-wrap: wrap; }
.rh ul.rh-run .rh-pages { justify-content: flex-end; }

/* a fold that stands on the desk is a white key */
.rh .rh-today > .rh-panel:first-child > details > summary, .rh .rh-p-gal > .rh-panel > details > summary,
.rh .rh-folds > details > summary, .rh .rh-view > details > summary { background: var(--desk-sheet); box-shadow: 0 3px 0 var(--desk-well); margin-bottom: 3px; }
.rh .rh-today > .rh-panel:first-child > details > summary:hover, .rh .rh-p-gal > .rh-panel > details > summary:hover,
.rh .rh-folds > details > summary:hover, .rh .rh-view > details > summary:hover { background: var(--desk-accent-soft); }

/* 卡片: what stands between the title and the cards, folded (G272): the labels and the market explorations */
.rh .rh-folds { display: flex; flex-wrap: wrap; align-items: flex-start; gap: 8px 12px; margin: 0 0 10px; }
.rh .rh-folds > details { margin: 0; min-width: 0; }
.rh .rh-folds > details[open] { flex: 1 1 100%; }
.rh #rh-view-list:checked ~ .rh-folds > .rh-mfold, .rh #rh-view-themes:checked ~ .rh-folds > .rh-mfold { display: none; }
/* the title and the three views on one line */
.rh .rh-p-gal > .rh-panel:has(> .rh-views) { display: flex; flex-wrap: wrap; align-items: center; column-gap: 16px; }
.rh .rh-p-gal > .rh-panel:has(> .rh-views) > * { flex: 1 1 100%; min-width: 0; }
.rh .rh-p-gal > .rh-panel:has(> .rh-views) > .rh-phead, .rh .rh-p-gal > .rh-panel:has(> .rh-views) > .rh-views { flex: 0 1 auto; }

/* 卡片: its title on the desk, the three views of one pane as one switch, chosen by radios (no script needed) */
.rh .rh-p-gal > .rh-panel { background: transparent; border-radius: 0; padding: 8px 0 0; }
.rh .rh-p-gal > .rh-panel > .rh-phead h2 { font-size: var(--desk-size-title); }
.rh .rh-views { display: inline-flex; flex-wrap: wrap; gap: 4px; margin: 0 0 14px; padding: 4px; background: var(--desk-well); border-radius: var(--desk-corner-round); }
.rh .rh-views label { font-size: var(--desk-size-small); font-weight: 600; padding: 5px 20px; border-radius: var(--desk-corner-round); cursor: pointer; color: var(--blue2); }
.rh .rh-views label:hover { background: var(--desk-accent-soft); }
.rh .rh-view { display: none; }
.rh #rh-view-cov:checked ~ .rh-v-cov, .rh #rh-view-list:checked ~ .rh-v-list, .rh #rh-view-themes:checked ~ .rh-v-themes { display: block; }
.rh #rh-view-cov:checked ~ .rh-views label[for=rh-view-cov], .rh #rh-view-list:checked ~ .rh-views label[for=rh-view-list],
.rh #rh-view-themes:checked ~ .rh-views label[for=rh-view-themes] { color: var(--tx); background: var(--desk-sheet); box-shadow: 0 1px 0 var(--desk-well); }
.rh #rh-view-cov:focus-visible ~ .rh-views label[for=rh-view-cov], .rh #rh-view-list:focus-visible ~ .rh-views label[for=rh-view-list],
.rh #rh-view-themes:focus-visible ~ .rh-views label[for=rh-view-themes] { outline: 3px solid var(--blue); outline-offset: 2px; }

.rh .rh-v-list > details { margin: 0 0 16px; padding: 18px 28px 22px; background: var(--desk-sheet); border-radius: var(--desk-corner-sheet); }
.rh .rh-v-list > details > summary { width: auto; min-height: 0; padding: 0; background: transparent; box-shadow: none; font-size: var(--desk-size-head); color: var(--tx); }
.rh .rh-v-list > details > summary:hover { background: transparent; color: var(--blue2); }
.rh .rh-v-list > details > .rh-body { padding: 12px 0 0; }
.rh .rh-v-themes > .rh-scroll { background: var(--desk-sheet); border-radius: var(--desk-corner-sheet); padding: 16px 28px 20px; }

/* 团队 and 规则 (G272): the title on the desk, what a tab says first in one large line, and each thing that runs now, or
   each principle of a charter, on a white card of its own; folded blocks are white keys side by side */
.rh .rh-p-team > .rh-panel, .rh .rh-p-rules > .rh-panel { background: transparent; border-radius: 0; padding: 8px 0 0; }
.rh .rh-p-team > .rh-panel > .rh-phead h2, .rh .rh-p-rules > .rh-panel > .rh-phead h2 { font-size: var(--desk-size-title); }
.rh .rh-p-team > .rh-panel > p.rh-lead { font-size: var(--desk-size-head); line-height: 1.55; margin: 0 0 16px; }
.rh .rh-p-team > .rh-panel > .rh-scroll table.rh-stack { display: block; }
.rh .rh-p-team > .rh-panel > .rh-scroll tbody { display: grid; gap: 8px; grid-template-columns: repeat(auto-fill, minmax(min(460px, 100%), 1fr)); }
.rh .rh-p-team > .rh-panel > .rh-scroll tr { display: grid; grid-template-columns: max-content minmax(0, 1fr); grid-template-rows: 1fr auto; gap: 10px 14px;
  align-items: center; padding: 16px 22px 14px; border: 0; background: var(--desk-sheet); border-radius: var(--desk-corner-card); }
.rh .rh-p-team > .rh-panel > .rh-scroll tr.rh-h { display: none; }
.rh .rh-p-team > .rh-panel > .rh-scroll td, .rh .rh-p-team > .rh-panel > .rh-scroll tr:hover td { padding: 0; border: 0; background: transparent; }
.rh .rh-p-team > .rh-panel > .rh-scroll td:first-child { grid-column: 1 / -1; align-self: start; }
.rh .rh-p-team > .rh-panel > details, .rh .rh-p-rules > .rh-panel > details { display: inline-block; vertical-align: top; margin: 0 8px 8px 0; }
.rh .rh-p-team > .rh-panel > details[open], .rh .rh-p-rules > .rh-panel > details[open] { display: block; margin-right: 0; }
.rh .rh-p-team > .rh-panel > details > summary, .rh .rh-p-rules > .rh-panel > details > summary { background: var(--desk-sheet);
  box-shadow: 0 3px 0 var(--desk-well); margin-bottom: 3px; }
.rh .rh-p-team > .rh-panel > details > summary:hover, .rh .rh-p-rules > .rh-panel > details > summary:hover { background: var(--desk-accent-soft); }
.rh .rh-p-team > .rh-panel > details > .rh-body, .rh .rh-p-rules > .rh-panel > details > .rh-body { margin-top: 8px; padding: 18px 28px 22px;
  background: var(--desk-sheet); border-radius: var(--desk-corner-sheet); }
.rh .rh-p-rules > .rh-panel > h3 { font-size: var(--desk-size-head); margin: 8px 0 4px; }
.rh .rh-p-rules > .rh-panel > p.rh-mute { margin: 0 0 12px; }
.rh .rh-rules > .rh-rule { margin: 0 0 8px; padding: 18px 24px 16px; background: var(--desk-sheet); border-radius: var(--desk-corner-card); }
.rh .rh-rules > .rh-rule > b { display: block; font-size: var(--desk-size-name); font-weight: 600; line-height: 1.55; }
.rh .rh-rules > .rh-rule p { font-size: var(--desk-size-small); }

/* the search for a card: each card it finds on a white card of its own */
.rh .rh-panel.rh-found { background: transparent; border-radius: 0; padding: 0; }
.rh ul.rh-hits { list-style: none; padding: 0; margin: 12px 0 0; display: grid; gap: 8px; grid-template-columns: repeat(auto-fill, minmax(min(460px, 100%), 1fr)); }
.rh ul.rh-hits li { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; padding: 14px 20px;
  background: var(--desk-sheet); border-radius: var(--desk-corner-card); }
.rh p.rh-hits { padding: 18px 24px; background: var(--desk-sheet); border-radius: var(--desk-corner-card); }
.rh .rh-found > p.rh-lead { font-size: var(--desk-size-head); margin: 0; }

/* the search for one card, on top of every page the server draws */
.rh .rh-thead > .rh-find { float: right; margin: 0 0 4px 12px; }

/* the strategy gallery: one card per idea card, its cover the curve of its recorded run */
.rh .rh-gtools { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; margin: 14px 0; }
.rh .rh-gtog, .rh #rh-gtog { display: none; }
.rh .rh-gtools input[type=search] { width: 310px; max-width: 100%; }
.rh .rh-gtools label { font-size: var(--desk-size-small); color: var(--tx2); }
.rh .rh-swt { display: inline-flex; align-items: center; gap: 6px; cursor: pointer; font-size: var(--desk-size-small); color: var(--tx2);
  border: 1px solid var(--line); border-radius: 6px; padding: 6px 10px; }
.rh .rh-p-gal .rh-swt { min-height: 34px; background: var(--desk-sheet); border-radius: var(--desk-corner-round); padding: 4px 14px; }
.rh .rh-swt::before { content: ""; width: 26px; height: 14px; border-radius: 7px; background: var(--line);
  box-shadow: inset 0 0 0 2px var(--line); transition: background .15s; }
.rh .rh-sbx:checked ~ .rh-gtools .rh-swt::before { background: var(--blue); box-shadow: inset -12px 0 0 2px var(--blue), inset 0 0 0 2px var(--blue); }
.rh .rh-sbx:focus-visible ~ .rh-gtools .rh-swt { outline: 3px solid var(--blue); outline-offset: 2px; }
.rh .rh-sbx:not(:checked) ~ .rh-gal .rh-sandbox .rh-cv > svg { display: none; }
.rh .rh-sbx:not(:checked) ~ .rh-gal .rh-sandbox .rh-cv .rh-hid { display: flex; }
.rh .rh-gcnt { font-size: 13px; color: var(--tx2); }
.rh .rh-gal { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(272px, 100%), 1fr)); gap: 14px; }
.rh .rh-sc { display: flex; flex-direction: column; color: var(--tx); }
.rh .rh-sc:hover { box-shadow: 0 3px 0 var(--desk-well); }
.rh .rh-sc.rh-hide { display: none; }
.rh .rh-sc > a.rh-go { display: flex; flex-direction: column; flex: 1 1 auto; margin: 0; border-radius: var(--desk-corner-card); color: var(--tx); text-decoration: none; }
.rh .rh-rpts { display: flex; flex-wrap: wrap; gap: 6px 14px; padding: 10px 18px 14px; border-top: 1px solid var(--desk-line);
  font-size: var(--desk-size-small); }
.rh .rh-tdoor { display: inline-flex; align-items: center; gap: 5px; }
.rh .rh-tdoor > svg { flex: none; }
.rh .rh-cv { position: relative; aspect-ratio: 260 / 111; background: var(--bg2); }
.rh .rh-cv:has(> svg.rh-tall) { aspect-ratio: auto; }  /* a drawing with a row per name is as tall as its names */
/* a drawing's labels are in its own units and grow with the cover: each step of width takes a smaller size */
.rh .rh-gal .rh-cv { container-type: inline-size; }
@container (min-width: 290px) { .rh .rh-gal .rh-cv .rh-ax { font-size: 11.7px; } }
@container (min-width: 330px) { .rh .rh-gal .rh-cv .rh-ax { font-size: 10.3px; } }
@container (min-width: 380px) { .rh .rh-gal .rh-cv .rh-ax { font-size: 8.9px; } }
@container (min-width: 440px) { .rh .rh-gal .rh-cv .rh-ax { font-size: 7.7px; } }
@container (min-width: 500px) { .rh .rh-gal .rh-cv .rh-ax { font-size: 6.8px; } }
.rh .rh-sc .rh-cv { margin: 6px 6px 0; border-radius: 20px; overflow: hidden; }
.rh .rh-cv svg { display: block; width: 100%; height: auto; }
.rh .rh-cvbig { aspect-ratio: auto; margin: 12px 0 6px; border: 1px solid var(--line2); border-radius: var(--desk-corner-key); overflow: hidden; }
.rh .rh-cv .rh-ax { fill: var(--tx2); font: 13px var(--sans); }
.rh .rh-cv .rh-gl { stroke: var(--line2); stroke-width: 1; }
.rh .rh-cv .rh-one { stroke: var(--line); stroke-width: 1; stroke-dasharray: 3 3; }
.rh .rh-cv .rh-bl { fill: none; stroke: var(--tx3); stroke-width: 1; }
.rh .rh-cv .rh-ln { fill: none; stroke: var(--c1); stroke-width: 1.7; stroke-linejoin: round; }
.rh .rh-cv .rh-fl { fill: none; stroke: currentColor; stroke-width: 1.4; stroke-linejoin: round; }
.rh .rh-cv .rh-fl.rh-fdash { stroke-dasharray: 5 3; }
.rh .rh-cv .rh-fref { stroke: var(--tx2); stroke-width: 1; stroke-dasharray: 3 2; }
.rh .rh-cv .rh-fb { fill: currentColor; }
.rh .rh-cv .rh-fband { fill: var(--line2); opacity: .6; }
.rh .rh-f0 { color: var(--tx3); } .rh .rh-f1 { color: var(--c1); } .rh .rh-f2 { color: var(--c2); }
.rh .rh-f3 { color: var(--c3); } .rh .rh-f4 { color: var(--c4); }
.rh .rh-cv .rh-shot { display: block; width: 100%; height: 100%; object-fit: contain; }
.rh.rh-dark .rh-cv .rh-shot { filter: invert(.92) hue-rotate(180deg); }
.rh .rh-sc .rh-cv .rh-shot { position: absolute; inset: 0; }
.rh .rh-cvbig > div { height: 100%; }
/* which drawing of a card's figure is shown goes by the box's own width, so its labels are never under 13 px */
.rh .rh-cvbig { container-type: inline-size; }
.rh .rh-atmid, .rh .rh-atnarrow, .rh .rh-attiny { display: none; }
@container (max-width: 759.98px) {
  .rh .rh-atwide { display: none; }
  .rh .rh-atmid { display: block; }
}
@container (max-width: 499.98px) {
  .rh .rh-atmid { display: none; }
  .rh .rh-atnarrow { display: block; }
}
@container (max-width: 299.98px) {
  .rh .rh-atnarrow { display: none; }
  .rh .rh-attiny { display: block; }
}
.rh .rh-cvpic { aspect-ratio: auto; margin: 12px 0 6px; border: 1px solid var(--line2); border-radius: var(--desk-corner-key); overflow: hidden; }
.rh .rh-cvpic .rh-shot { height: auto; max-height: 460px; }
.rh .rh-flg { display: flex; flex-wrap: wrap; gap: 2px 14px; font-size: 13px; color: var(--tx2); margin: 0 0 4px; }
.rh .rh-flg i { font-style: normal; margin-right: 4px; }
.rh .rh-cv .rh-neutral, .rh .rh-cv .rh-hid { position: absolute; inset: 0; display: flex; align-items: center;
  justify-content: center; text-align: center; padding: 12px 18px; font-size: 13px; color: var(--tx2); }
.rh .rh-cv .rh-hid { display: none; background: var(--bg2); }
.rh .rh-cv .rh-neutral b { display: block; color: var(--tx); font-size: var(--desk-size-small); font-weight: 600; margin-bottom: 2px; }
.rh .rh-cv .rh-sbl { position: absolute; left: 8px; top: 4px; font-size: 13px; line-height: 18px; font-weight: 600; color: var(--tx);
  background: var(--veil); border: 1px solid var(--tx2); border-radius: var(--desk-corner-round); padding: 0 9px; }
.rh .rh-cap1 { flex: none; }
.rh .rh-sc .rh-flg { gap: 1px 10px; margin: 0; }
.rh .rh-cv .rh-sbl.rh-xpl { color: var(--tx2); border-color: var(--line); }
.rh .rh-cv .rh-miss { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
  font-size: 13px; color: var(--tx2); padding: 12px; text-align: center; }
.rh .rh-sc .rh-in2 { padding: 12px 18px 14px; display: flex; flex-direction: column; gap: 6px; flex: 1 1 auto; }
.rh .rh-sc .rh-nm { font-size: var(--desk-size-text); font-weight: 600; line-height: 1.45; }
.rh .rh-sc .rh-earn { font-size: var(--desk-size-small); color: var(--tx2); }
.rh .rh-passn { font-size: var(--desk-size-small); line-height: 1.55; color: var(--tx2); margin: 4px 0; }
.rh .rh-passn.rh-wait { color: var(--tx); }
.rh .rh-edge { font-size: var(--desk-size-small); line-height: 1.55; color: var(--tx); background: var(--desk-fill); border-radius: var(--desk-corner-key); padding: 8px 12px; }
.rh .rh-edge span { display: block; }
.rh .rh-edge b { font-weight: 600; margin-right: 6px; }
.rh .rh-edge .rh-en { color: var(--tx2); }
.rh .rh-edge + .rh-scroll { margin-top: 10px; }
.rh .rh-nums { display: grid; grid-template-columns: 3fr 4fr 6fr; gap: 8px; margin-top: 2px; }
.rh .rh-nums div { font-size: 13px; color: var(--tx2); }
.rh .rh-nums b { display: block; font: 600 20px/1.3 var(--num); color: var(--tx); }
.rh .rh-nums b.rh-long { font-size: 14px; line-height: 1.85; }
.rh .rh-riv { font-size: 13px; line-height: 1.55; color: var(--tx2); }
.rh .rh-riv i { font-style: normal; margin-right: 4px; }
.rh .rh-prov { font-size: 13px; color: var(--tx2); overflow-wrap: anywhere; }
.rh h2.rh-gap { font-size: var(--desk-size-name); margin: 22px 0 8px; }

/* effort charts */
.rh .rh-charts { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.rh .rh-cpanel { background: var(--bg2); border-radius: var(--desk-corner-key); padding: 14px 16px; min-width: 0; }
.rh .rh-cpanel h3 { margin: 0 0 2px; font-size: var(--desk-size-small); }
.rh .rh-legend { display: flex; flex-wrap: wrap; gap: 4px 12px; font-size: 13px; color: var(--tx2); margin: 6px 0; }
.rh .rh-legend i { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 5px; vertical-align: -1px; }
.rh .rh-chart { position: relative; height: 210px; margin: 10px 0 44px 32px; } /* 44px: a week under a bar takes two lines */
.rh .rh-chart .rh-gl { position: absolute; left: 0; right: 0; border-top: 1px solid var(--line2); }
.rh .rh-chart .rh-gl span { position: absolute; left: -32px; top: -9px; width: 27px; text-align: right; font-size: 13px; color: var(--tx2); }
.rh .rh-chart .rh-cols { position: absolute; inset: 0; display: flex; gap: 8px; align-items: flex-end; border-bottom: 1px solid var(--line); }
.rh .rh-chart .rh-col { flex: 1; height: 100%; display: flex; align-items: flex-end; justify-content: center; gap: 3px; position: relative; }
.rh .rh-chart .rh-bar { width: 100%; max-width: 30px; display: flex; flex-direction: column-reverse; gap: 2px; position: relative; }
.rh .rh-chart .rh-seg { border-radius: 2px; min-height: 0; }
.rh .rh-chart .rh-bar > .rh-seg:last-child { border-radius: 4px 4px 2px 2px; }
.rh .rh-chart .rh-v { position: absolute; left: 50%; transform: translateX(-50%); bottom: 100%; margin-bottom: 3px; font-size: 13px; color: var(--tx2); }
.rh .rh-chart .rh-x { position: absolute; top: 100%; left: 0; right: 0; text-align: center; font-size: 13px; color: var(--tx2); margin-top: 6px; line-height: 1.25; }
.rh .rh-chart .rh-x b { color: var(--tx); font-weight: 600; }
.rh .rh-chart-gap { height: 0; }
.rh .rh-k1 { background: var(--k1); } .rh .rh-k2 { background: var(--k2); } .rh .rh-k3 { background: var(--k3); }
.rh .rh-k4 { background: var(--k4); } .rh .rh-k5 { background: var(--k5); }
.rh #rh-tip { position: fixed; z-index: 50; display: none; pointer-events: none; background: var(--hover); color: var(--tx);
  border: 1px solid var(--line); border-radius: 8px; padding: 5px 10px; font-size: 13px; }

/* team, lists, rules */
.rh .rh-cards ul { padding-left: 18px; }
.rh .rh-cards .rh-date { white-space: nowrap; }
.rh .rh-cards th:last-child { min-width: 132px; }
.rh .rh-rule { margin: 8px 0; }

/* a card's page (G272): the card itself on one large sheet, and under it each block on a sheet of its own. What the
   card says first, large: its title, its state and its result. */
.rh .rh-thead { padding: 26px 32px 30px; margin-bottom: var(--desk-gap-4); }
.rh .rh-idl { font-size: 13px; color: var(--tx2); }
/* no title, column name or fold key leaves one character alone on its line, and a paragraph does not end on one */
.rh :is(h1, h2, h3, h4, th, summary), .rh table.rh-fit td:first-child { text-wrap: balance; }
.rh :is(p, li, .rh-verdict, .rh-dsaid) { text-wrap: pretty; }
/* a card number never breaks at its hyphen */
.rh .rh-nb, .rh .rh-cards td:first-child > a, .rh a.rh-rc > b, .rh a.rh-fcard { white-space: nowrap; }
.rh .rh-thead h1 { font-size: var(--desk-size-title); line-height: 1.3; margin: 8px 0 12px; }
.rh .rh-thead .rh-keys { gap: 8px; margin: 0 0 12px; }
.rh .rh-thead .rh-keys .rh-pill { font-size: var(--desk-size-name); line-height: 26px; padding: 2px 16px; }
/* a link to another page of the site is a white key with an edge, as on the other pages */
.rh .rh-thead .rh-keys > a, .rh :is(.rh-tcols, .rh-side) .rh-blk p > b > a { display: inline-flex; align-items: center; min-height: 34px;
  padding: 4px 14px; border: 1px solid var(--desk-well); border-radius: var(--desk-corner-key); background: var(--desk-sheet);
  box-shadow: 0 2px 0 var(--desk-well); margin-bottom: 2px; font-size: var(--desk-size-small); font-weight: 600; }
.rh .rh-thead .rh-keys > a:hover, .rh :is(.rh-tcols, .rh-side) .rh-blk p > b > a:hover { background: var(--desk-accent-soft); text-decoration: none; }
.rh .rh-thead h2.rh-gap { font-size: var(--desk-size-head); margin: 28px 0 10px; }
.rh .rh-steps { display: flex; flex-wrap: wrap; gap: 4px; margin: 10px 0; }
.rh .rh-steps span { font-size: 13px; color: var(--tx2); padding: 4px 12px; background: var(--bg2); border-radius: 999px; }
.rh .rh-steps .rh-past { color: var(--tx); }
.rh .rh-steps .rh-skip { background: transparent; outline: 1px dashed var(--line); outline-offset: -1px; }
.rh .rh-steps .rh-here { color: var(--bg); background: var(--tx); font-weight: 600; }
.rh .rh-verdict { font-size: var(--desk-size-small); color: var(--tx2); }
.rh .rh-verdict b { color: var(--tx); }
.rh .rh-thead .rh-verdict { font-size: var(--desk-size-text); line-height: 1.7; color: var(--tx); }
/* the card's two pages (G272): side by side, one under the other on a phone; a missing one is a dashed outline */
.rh .rh-doors { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; margin: 12px 0; }
.rh .rh-door { position: relative; display: flex; gap: 10px; align-items: flex-start; padding: 14px 18px;
  border: 1px solid transparent; border-radius: var(--desk-corner-card); background: var(--bg2); }
.rh .rh-door:hover { border-color: var(--line); }
.rh .rh-door:focus-within { outline: 3px solid var(--blue); outline-offset: 2px; }
.rh .rh-door.rh-none, .rh .rh-door.rh-none:hover { border-style: dashed; border-color: var(--desk-edge); background: transparent; color: var(--tx2); }
.rh .rh-door > svg { flex: none; margin-top: 3px; }
.rh .rh-door.rh-none > svg { opacity: .35; }
.rh .rh-door > div { min-width: 0; }
.rh .rh-door p { margin: 0; }
.rh .rh-door .rh-dname { font-size: var(--desk-size-name); font-weight: 600; color: var(--tx); }
.rh .rh-door.rh-none .rh-dname { color: var(--tx2); }
.rh .rh-door .rh-dname a::after { content: ""; position: absolute; inset: 0; }
.rh .rh-door .rh-dmeta { font-size: 13px; color: var(--tx2); }
.rh .rh-door .rh-dsaid { margin-top: 3px; font-size: var(--desk-size-small); line-height: 1.6; color: var(--tx); }
.rh .rh-door .rh-dver { position: relative; z-index: 1; margin-top: 3px; font-size: 13px; }
.rh .rh-bcw { background: #fff; color: #222; border-radius: var(--desk-corner-card); padding: 16px 20px; margin: 12px 0 2px; }
.rh .rh-bcw a { color: #1553a8; }
.rh .rh-bcw th { font-size: 13px; color: #555; background: none; }
.rh .rh-bcw td { border-bottom-color: #e6e8ec; }
.rh .rh-bcw tbody th, .rh .rh-bcw tbody td { white-space: nowrap; }
.rh .rh-bcw tr:hover td { background: #f6f7f9; }
.rh .rh-bcw summary, .rh .rh-bcw summary:hover { color: #0c3a75; background: #eef4fc; }
.rh .rh-tmain .rh-bcw table { font-size: 13px; }
.rh .rh-tmain .rh-bcw th, .rh .rh-tmain .rh-bcw td { padding-left: 6px; padding-right: 6px; }
.rh .rh-tmain .rh-bcw input[type=text] { width: auto; min-height: 0; padding: 2px 8px; font-size: 13px; color: #222;
  background: #fff; border: 1px solid #c8c8c8; border-radius: 4px; }
.rh .rh-tmain table.rh-fit th { white-space: normal; vertical-align: bottom; }
.rh .rh-tmain table.rh-fit th, .rh .rh-tmain table.rh-fit td { padding-left: 6px; padding-right: 6px; }
.rh .rh-tmain table.rh-fit td:first-child { min-width: 8em; }
.rh .rh-tcols { display: grid; grid-template-columns: minmax(0, 1fr) 320px; gap: 0 var(--desk-gap-4); align-items: start; }
.rh .rh-tcols > div { min-width: 0; }
/* the sheets: the columns of a card's page, and the side column of the friends' card page */
.rh :is(.rh-tcols, .rh-side) .rh-blk { background: var(--desk-sheet); border-radius: var(--desk-corner-sheet); padding: 24px 32px 26px;
  margin-bottom: var(--desk-gap-4); min-width: 0; }
.rh :is(.rh-tcols, .rh-side) .rh-bhead { margin-bottom: 12px; }
.rh :is(.rh-tcols, .rh-side) .rh-bhead h2 { font-size: var(--desk-size-head); }
.rh :is(.rh-tcols, .rh-side) .rh-bhead .rh-sub { font-size: var(--desk-size-small); color: var(--tx2); margin: 4px 0 0; }
.rh :is(.rh-tcols, .rh-side) .rh-blk > :last-child { margin-bottom: 0; }
.rh ol.rh-tl { list-style: none; padding: 0; margin: 0; }
.rh li.rh-ev { display: grid; grid-template-columns: 44px 18px minmax(0, 1fr); gap: 0 10px; }
.rh li.rh-ev .rh-when { font-size: 13px; color: var(--tx2); text-align: right; padding-top: 2px; }
.rh li.rh-ev .rh-rail { position: relative; }
.rh li.rh-ev .rh-rail::before { content: ""; position: absolute; left: 8px; top: 0; bottom: 0; border-left: 1px solid var(--line); }
.rh li.rh-ev .rh-rail::after { content: ""; position: absolute; left: 3px; top: 5px; width: 9px; height: 9px; border-radius: 50%;
  background: var(--card); border: 2px solid var(--tx3); }
.rh li.rh-ev.rh-record .rh-rail::after { background: var(--tx2); border-color: var(--tx2); }
.rh li.rh-ev .rh-body { padding-bottom: 14px; min-width: 0; }
.rh li.rh-ev h4 { font-size: var(--desk-size-text); line-height: 1.5; margin: 0 0 4px; }
.rh li.rh-ev .rh-meta { display: flex; flex-wrap: wrap; gap: 4px 8px; font-size: 13px; color: var(--tx2); }
.rh li.rh-ev ul { font-size: var(--desk-size-small); color: var(--tx2); }

@media (max-width: 1100px) {
  .rh .rh-today { grid-template-columns: minmax(0, 1fr); }
  .rh .rh-charts, .rh .rh-tcols { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 640px) {
  .rh .rh-doors { grid-template-columns: 1fr; gap: 8px; }
}
@media (max-width: 760px) {
  .rh .rh-top .rh-in, .rh .rh-panes { padding-left: 12px; padding-right: 12px; }
  .rh .rh-top .rh-in { gap: 4px 12px; }
  .rh .rh-top .rh-find { flex: 1 1 8em; }
  .rh .rh-top .rh-find input { width: 100%; }
  .rh .rh-live:not(.rh-off) ~ .rh-stamp { display: none; }
  .rh .rh-today > .rh-panel:first-child { padding: 4px 0 0; }
  .rh .rh-today > .rh-panel:first-child .rh-phead h2, .rh .rh-p-gal > .rh-panel > .rh-phead h2 { font-size: 24px; }
  .rh li.rh-wait, .rh .rh-ask { border-radius: 22px; padding: 14px 16px 12px; }
  .rh .rh-p-team > .rh-panel > .rh-phead h2, .rh .rh-p-rules > .rh-panel > .rh-phead h2 { font-size: 24px; }
  .rh .rh-p-team > .rh-panel > p.rh-lead, .rh .rh-found > p.rh-lead { font-size: var(--desk-size-name); }
  .rh .rh-p-team > .rh-panel > .rh-scroll tr, .rh .rh-rules > .rh-rule, .rh ul.rh-hits li, .rh p.rh-hits { border-radius: 22px; padding: 14px 16px 12px; }
  .rh .rh-p-team > .rh-panel > details > .rh-body, .rh .rh-p-rules > .rh-panel > details > .rh-body { border-radius: 24px; padding: 14px 16px 16px; }
  .rh ul.rh-run li { grid-template-columns: 1fr; gap: 4px; }
  .rh ul.rh-run .rh-pages { justify-content: flex-start; }
  .rh .rh-views { display: flex; }
  .rh .rh-views label { display: flex; flex: 1 1 auto; align-items: center; justify-content: center; min-height: 40px;
    padding-left: 8px; padding-right: 8px; }
  .rh .rh-p-gal > .rh-panel:has(> .rh-views) > .rh-views { flex: 1 1 100%; }
  .rh #rh-gtog { display: inline-block; }
  .rh .rh-gtog { display: inline-flex; align-items: center; min-height: 40px; margin: 0 10px 10px 0; padding: 4px 14px 4px 12px;
    border-radius: var(--desk-corner-key); background: var(--desk-sheet); box-shadow: 0 3px 0 var(--desk-well);
    font-size: var(--desk-size-small); font-weight: 600; color: var(--desk-accent-dark); cursor: pointer; }
  .rh .rh-gtog::before { content: "▸"; display: inline-block; width: 14px; color: var(--desk-ink2); }
  .rh #rh-gtog:checked + .rh-gtog::before { content: "▾"; }
  .rh #rh-gtog:focus-visible + .rh-gtog { outline: 3px solid var(--blue); outline-offset: 2px; }
  .rh #rh-gtog:not(:checked) + .rh-gtog + .rh-gtools { display: inline-flex; margin: 0; vertical-align: middle; }
  .rh #rh-gtog:not(:checked) + .rh-gtog + .rh-gtools > :not(.rh-gcnt) { display: none; }
  .rh .rh-v-list > details, .rh .rh-v-themes > .rh-scroll { border-radius: 24px; padding: 14px 16px 16px; }
  /* a finger needs about 40 px (page_look has the tabs, boxes, keys and folds): the rows of a list of links are that
     high and the link fills them; a link on its own gets a wider reach that moves nothing around it */
  .rh ul.rh-fresh li:not(.rh-day) { display: flex; flex-wrap: wrap; align-items: center; column-gap: 8px; min-height: 40px;
    padding: 0; }
  .rh ul.rh-fresh li > svg { margin-right: 0; }
  .rh ul.rh-fresh li > a { display: inline-flex; align-items: center; min-height: 40px; }
  .rh ul.rh-run li > a.rh-rc { display: block; padding: 9px 0; }
  .rh .rh-rpts { padding-top: 2px; padding-bottom: 6px; }
  .rh .rh-rpts a { display: inline-flex; align-items: center; min-height: 40px; }
  .rh table.rh-stack td[data-h="报告"] { display: flex; flex-wrap: wrap; align-items: center; column-gap: 20px; }
  .rh table.rh-stack td[data-h="报告"] br { display: none; }
  .rh table.rh-stack td[data-h="报告"] a { display: inline-flex; align-items: center; min-height: 40px; }
  .rh li.rh-ev .rh-meta a, .rh .rh-brand a, .rh .rh-idl a, .rh p > a:only-child, .rh .rh-v-themes td a { display: inline-block;
    padding: 10px 6px; margin: -10px -6px; }
  .rh .rh-wdo > a:not(.rh-mini), .rh li.rh-wait summary, .rh .rh-p-gal .rh-swt, .rh .rh-thead .rh-keys > a,
  .rh .rh-tmain .rh-bcw input[type=text], .rh :is(.rh-tcols, .rh-side) .rh-blk p > b > a { min-height: 40px; }
  .rh .rh-v-list > details > summary { min-height: 40px; padding: 5px 0; }
  .rh :is(.rh-tcols, .rh-side) .rh-blk li > a { display: inline-block; padding: 10px 0; }
  .rh .rh-thead { padding: 16px 16px 18px; }
  .rh .rh-thead > .rh-find { float: none; margin: 0 0 10px; }
  .rh .rh-thead > .rh-find input { width: 100%; }
  .rh .rh-thead h1 { font-size: 24px; }
  .rh .rh-thead .rh-keys .rh-pill { font-size: var(--desk-size-text); }
  .rh :is(.rh-tcols, .rh-side) .rh-blk { border-radius: 24px; padding: 16px 16px 18px; }
  .rh .rh-bcw { padding: 10px 6px; }
  .rh li.rh-ev { grid-template-columns: 44px 18px minmax(0, 1fr); gap: 0 6px; }
  /* a table with sentences: each row a block, its cells under each other */
  .rh table.rh-stack, .rh table.rh-stack tbody { display: block; }
  .rh table.rh-stack tr { display: block; padding: 8px 0; border-bottom: 1px solid var(--line); }
  .rh table.rh-stack tr.rh-h { display: none; }
  .rh table.rh-stack td { display: block; padding: 2px 0; border: 0; text-align: left; white-space: normal; }
  .rh table.rh-stack td:empty { display: none; }
  .rh table.rh-stack td[data-h]::before { content: attr(data-h) "："; color: var(--tx2); font-size: 13px; }
  .rh table.rh-fit th { white-space: normal; vertical-align: bottom; }
  .rh table.rh-fit th, .rh table.rh-fit td { padding-left: 5px; padding-right: 5px; }
  .rh table.rh-fit td:first-child { min-width: 8em; }
  /* six weeks side by side: a date stays on one line, so 本周 keeps to the second line under its week */
  .rh .rh-cpanel { padding: 12px 10px; }
  .rh .rh-chart .rh-cols { gap: 3px; }
  .rh .rh-chart .rh-x { white-space: nowrap; }
}
@media (max-width: 360px) {
  /* the narrowest phones: a table of three books still fits its sheet */
  .rh table.rh-fit th, .rh table.rh-fit td, .rh .rh-tmain table.rh-fit th, .rh .rh-tmain table.rh-fit td {
    padding-left: 3px; padding-right: 3px; }
  .rh table.rh-fit td:first-child, .rh .rh-tmain table.rh-fit td:first-child { min-width: 6em; }
  /* no room for a date on one line there: it breaks at the dash, and the chart keeps room for three lines */
  .rh .rh-chart { margin-bottom: 62px; }
  .rh .rh-chart .rh-x { white-space: normal; }
}
"""

CSS = (
    """
/* The research home page (G213). Every rule sits under .rh and every class starts rh- (the renderer adds the prefix), so
   the page can be mounted inside another app without touching it. Since 2026-12-26 it has the look of the strategy
   basket page (DX202): white sheets on a tinted desk, one blue, keys with an edge, the answer first. The colours, corners
   and sizes are page_look.DESK's, and the parts every page shares are page_look.desk_parts; here stand the layout and the
   parts of each tab. .rh-dark is the same page for /embed, which sits in the dark IBKR Analytics app: its grounds are
   that app's (dashboard/frontend/assets/custom.css). */
"""
    + _tokens_css()
    + page_look.desk_css(".rh", ".rh.rh-dark")
    + page_look.desk_parts(".rh")
    + _PAGE_CSS
)

SCRIPT = """
(function () {
  var root = document.getElementById('rh'), box = document.getElementById('rh-live'), last = box.innerHTML;
  var at = document.getElementById('rh-at');
  // an old address (a tab that became a view or a fold of another tab) still leads there (G272 step 4)
  var OLD = { list: ['gal', 'rh-view-list'], pipe: ['gal', 'rh-view-list'], themes: ['gal', 'rh-view-themes'],
              effort: ['team', 'rh-f-effort'], src: ['team', 'rh-f-src'] };
  function tabFromHash() {
    var k = (location.hash || '').replace('#', ''), r = k && document.getElementById('rh-t-' + k);
    if (r) { r.checked = true; return; }
    var old = OLD[k], tab = old && document.getElementById('rh-t-' + old[0]), to = old && document.getElementById(old[1]);
    if (!tab || !to) return;
    tab.checked = true;
    if (to.tagName === 'INPUT') to.checked = true; else { to.open = true; to.scrollIntoView(); }
  }
  tabFromHash(); window.addEventListener('hashchange', tabFromHash);
  function val(id) { var e = document.getElementById(id); return e ? e.value : ''; }
  function keep() {
    var open = {}; box.querySelectorAll('details[data-k]').forEach(function (d) { open[d.dataset.k] = d.open; });
    var f = { q: val('rh-q'), res: val('rh-fres'), st: val('rh-fst'), fam: val('rh-ffam'), sort: val('rh-fsort') };
    var cv = document.getElementById('rh-fcurve'), curve = !!(cv && cv.checked);
    var sbx = document.getElementById('rh-sbx'), shown = sbx ? sbx.checked : true;
    var gt = document.getElementById('rh-gtog'), tools = !!(gt && gt.checked);
    var view = box.querySelector('input[name=rh-view]:checked'), viewId = view ? view.id : '';
    return function () {
      var v2 = viewId && document.getElementById(viewId); if (v2) v2.checked = true;
      box.querySelectorAll('details[data-k]').forEach(function (d) { if (d.dataset.k in open) d.open = open[d.dataset.k]; });
      [['rh-q', f.q], ['rh-fres', f.res], ['rh-fst', f.st], ['rh-ffam', f.fam], ['rh-fsort', f.sort]].forEach(function (p) {
        var e = document.getElementById(p[0]); if (e && p[1]) e.value = p[1];
      });
      var s2 = document.getElementById('rh-sbx'); if (s2) s2.checked = shown;
      var c2 = document.getElementById('rh-fcurve'); if (c2) c2.checked = curve;
      var g2 = document.getElementById('rh-gtog'); if (g2) g2.checked = tools;
      filter();
    };
  }
  function tick() {
    if (document.hidden) return;
    fetch('/home/state').then(function (r) { if (!r.ok) throw r; return r.json(); }).then(function (s) {
      at.textContent = s.at; at.className = '';
      if (s.html !== last) { var back = keep(); last = s.html; box.innerHTML = s.html; back(); }
    }).catch(function () {
      at.className = 'rh-warn';
      if (at.textContent.indexOf('连不上') < 0) at.textContent += '（连不上服务，下面是这个时间的内容）';
    });
  }
  function filter() {
    var gal = box.querySelector('.rh-gal'); if (!gal) return;
    var words = val('rh-q').toLowerCase().split(/\\s+/).filter(Boolean), st = val('rh-fst'), fam = val('rh-ffam');
    var res = val('rh-fres'), cv = document.getElementById('rh-fcurve'), curve = !!(cv && cv.checked);
    var cards = Array.prototype.slice.call(gal.querySelectorAll('.rh-sc')), shown = 0;
    cards.forEach(function (c) {
      var hay = (c.getAttribute('data-q') || '').toLowerCase(), d = c.dataset;
      var ok = words.every(function (w) { return hay.indexOf(w) >= 0; })
        && (!fam || d.fam === fam)
        && (!res || d.out === res) && (!st || d.st === st) && (!curve || d.curve === '1');
      c.classList.toggle('rh-hide', !ok); if (ok) shown++;
    });
    var by = val('rh-fsort') || 'rank';
    cards.sort(function (a, b) {
      var da = a.dataset.date || '', db = b.dataset.date || '';
      if (by === 'rank' && a.dataset.rank !== b.dataset.rank) return a.dataset.rank - b.dataset.rank;
      return da < db ? 1 : da > db ? -1 : 0;
    }).forEach(function (c) { gal.appendChild(c); });
    var cnt = document.getElementById('rh-gcnt'); if (cnt) cnt.textContent = shown + ' / ' + cards.length + ' 张卡';
  }
  root.addEventListener('input', function (e) { if (e.target && /^rh-(q|fres|fst|ffam|fsort|fcurve)$/.test(e.target.id)) filter(); });
  root.addEventListener('change', function (e) { if (e.target && /^rh-(fres|fst|ffam|fsort|fcurve)$/.test(e.target.id)) filter(); });
  var tip = document.createElement('div'); tip.id = 'rh-tip'; root.appendChild(tip);
  function show(e) {
    var t = e.target.closest && e.target.closest('[data-tip]'); if (!t) return;
    tip.textContent = t.getAttribute('data-tip'); tip.style.display = 'block';
    var r = t.getBoundingClientRect(), w = tip.offsetWidth;
    tip.style.left = Math.max(6, Math.min(window.innerWidth - w - 6, r.left + r.width / 2 - w / 2)) + 'px';
    tip.style.top = Math.max(6, r.top - tip.offsetHeight - 8) + 'px';
  }
  function hide(e) { if (e.target.closest && e.target.closest('[data-tip]')) tip.style.display = 'none'; }
  root.addEventListener('pointerover', show); root.addEventListener('focusin', show);
  root.addEventListener('pointerout', hide); root.addEventListener('focusout', hide);
  if (box.dataset.live) { setInterval(tick, 60000); document.addEventListener('visibilitychange', tick); }
})();
"""

#: one click copies the recommended reply of a waiting question; only the live page has the buttons and this code
COPY_SCRIPT = """
(function () {
  var root = document.getElementById('rh');
  root.addEventListener('click', function (e) {
    var b = e.target.closest ? e.target.closest('button[data-copy]') : null;
    if (!b) return;
    var text = b.getAttribute('data-copy');
    if (!b.getAttribute('data-label')) b.setAttribute('data-label', b.textContent);
    function said(words) {
      b.textContent = words;
      clearTimeout(b._t);
      b._t = setTimeout(function () { b.textContent = b.getAttribute('data-label'); }, 2600);
    }
    function old() {
      var t = document.createElement('textarea'), ok = false;
      t.value = text; t.setAttribute('readonly', ''); t.style.position = 'fixed'; t.style.opacity = '0';
      document.body.appendChild(t); t.select();
      try { ok = document.execCommand('copy'); } catch (x) {}
      document.body.removeChild(t);
      said(ok ? '已复制，去聊天里粘贴' : '复制不了，请手动选中');
    }
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(function () { said('已复制，去聊天里粘贴'); }, old);
    } else old();
  });
})();
"""


def esc(x: Any) -> str:
    return html.escape(str(x), quote=True)


def a(url: str, text: str) -> str:
    """A link; anything that is not a web or local address comes out as plain text."""
    if not re.match(r"^(https?://|/|#)", url):
        return esc(text)
    new_tab = url.startswith(("http", "/lab?"))
    blank = ' target="_blank" rel="noopener"' if new_tab else ""
    return f'<a href="{esc(url)}"{blank}>{esc(text)}</a>'


@dataclass
class Links:
    """Where a link goes. ``base`` is '' on the server and the server's address in the static copy."""

    base: str = ""
    tests: FrozenSet[str] = frozenset()  # test pages of the research browser that exist
    reports: Sequence[str] = field(default_factory=tuple)  # newest first
    picks: Dict[str, "reports_mod.Reports"] = field(
        default_factory=dict
    )  # card -> its two pages and the related ones (DX178)
    reader: Optional[
        Callable[["reports_mod.Page"], str]
    ] = None  # set by the server, which can read the pages

    def said(self, p: "reports_mod.Page") -> str:
        """The page's own short answer for its door (G272); '' when it gives none or nothing can read it."""
        return self.reader(p) if self.reader else ""

    def topic(self, card: str, family: bool = False) -> str:
        return f"{self.base}/topic/{card}" + ("/family" if family else "")

    def repo(self, path: str) -> str:
        if path.endswith(".html"):
            return f"{self.base}/repo/{quote(path)}"
        return f"{GITHUB}/blob/main/{quote(path)}"

    def lab(self, path: str = "") -> str:
        """The same file in JupyterLab, already logged in (G256); without a file, JupyterLab's front page."""
        return f"{self.base}/lab?open={quote(path)}"

    def pr(self, n: int) -> str:
        return f"{GITHUB}/pull/{n}"

    def test(self, row: pipeline.Row) -> str:
        for t in reversed(row.trials):
            for kind in ("screen", "condition"):
                name = f"{kind}__{t.signal_id}.html"
                if name in self.tests:
                    return f"{self.base}/research_browser/tests/{name}"
        return ""

    def page(self, p: "reports_mod.Page") -> str:
        """The address of one report page: committed (read from main) or a copy in the owner's reports folder."""
        if p.where == "reports":
            return f"{self.base}/reports/{quote(p.path)}"
        return self.repo(p.path)

    def report(self, row: pipeline.Row, kind: str) -> str:
        """The card's exploration or backtest page (DX178), '' when it has none. Markdown is never offered as a report."""
        got = self.picks.get(row.id)
        got = got.get(kind) if got else None
        return self.page(got.versions.get("zh") or got.page) if got else ""

    def no_page(
        self,
        row: pipeline.Row,
        got: Optional["reports_mod.Reports"],
        kind: str,
        v: Optional["state.View"] = None,
    ) -> str:
        """The words that stand where the card has no page of one kind; the friends' edition changes them (G283)."""
        return _no_page(row, got, kind, v)

    def report_link(self, row: pipeline.Row, kind: str, title: str) -> str:
        """The titled link to that page, '' when there is none; a page kept only on this computer says so beside it."""
        href = self.report(row, kind)
        if not href:
            return ""
        got = self.picks[row.id].get(kind)
        note = _kept_here(got.versions.get("zh") or got.page)
        link = a(href, title)
        return f'<span>{link}<span class="mute">{note}</span></span>' if note else link


def _safe(what: str, draw: Callable[[], str]) -> str:
    """A piece of the page, or one red line where it should stand: a slip in one record never takes the page down."""
    try:
        return draw()
    except Exception as exc:
        LOG.exception("could not draw %s", what)
        return f'<p class="warn">{esc(what)}显示不出来（{type(exc).__name__}），别的内容不受影响。</p>'


def _no_ledger(v: Optional["state.View"]) -> str:
    """The line on top of every pane that counts, while the ledger cannot be read; '' else."""
    if v is None or not v.db_problem:
        return ""
    return '<p class="warn"><b>账本读不到：</b>试验次数、达标、通过和卡片状态现在都不准，先别看。</p>'


UNKNOWN = "账本读不到，不知道有没有检验"


def _explored(row: pipeline.Row) -> bool:
    """Whether the card's last exploration was run."""
    return bool(row.edas and row.edas[-1].run)


def _notebook(row: pipeline.Row, v: Optional["state.View"], links: Links) -> str:
    """A link to the notebook of the card's last exploration that has one, '' without."""
    from alpha_research.research_pack.home import outputs as out_mod

    for folder, items in reversed(v.outputs.get(row.id, []) if v else []):
        nb = out_mod.notebook(folder, [i.path for i in items])
        if nb:
            return a(links.lab(nb), "看笔记本") if links.lab(nb) else ""
    return ""


def _no_page(
    row: pipeline.Row,
    got: Optional["reports_mod.Reports"],
    kind: str,
    v: Optional["state.View"] = None,
) -> str:
    """The words that stand where a card has no page of one kind."""
    tested = bool(row.trials)
    if v and v.reports_missing and kind == reports_mod.BACKTEST:
        return "找不到研究报告文件夹，不知道有没有回测报告"
    if v and v.db_problem and kind == reports_mod.BACKTEST:
        return UNKNOWN
    if kind == reports_mod.EXPLORATION:
        if _explored(row):
            return "探索已做完，还没做成报告页"
        return "没有单独的探索分析" if tested or (got and got.backtest) else "还没有探索分析"
    return "检验做过了，回测报告还没有生成" if tested else _untested(row)


def _untested(r: pipeline.Row) -> str:
    """That a card has no formal test, said as it is: one that has ended will not get one (G292)."""
    if r.bucket != "done":
        return "还没做过正式检验"
    if r.stage == "idea":
        return "想法阶段就关闭了，没做检验"
    return f"{'探索后就' if r.edas else ''}关闭了，没做正式检验"


def _borrowed(row: pipeline.Row, pk: Any) -> str:
    """The card whose exploration page this card shows because it has none of its own yet; '' for its own page."""
    other = pk.page.card if pk else ""
    return other if other and other != row.id else ""


def _page_title(row: pipeline.Row, pk: Any, kind: str) -> str:
    """The words of the link to one of the card's two pages."""
    other = _borrowed(row, pk)
    if other and kind == reports_mod.EXPLORATION and not row.edas:
        return f"上一张卡的探索（{other}）"
    return reports_mod.KIND_ZH[kind] + (f"（和 {other} 同一页）" if other else "")


def _page_label(card: str, p: "reports_mod.Page") -> str:
    """The words of a link to a related page: what its name says, or the day of its folder."""
    m = reports_mod.NAME.match(p.name)
    if m:
        other = "" if m["card"] == card else f"（{m['card']}）"
        return f"{m['short'].replace('_', ' ')} · {m['type']}{other}"
    return re.sub(r"\.html$", "", p.name).replace("_", " ")


def _page_said(row: pipeline.Row, p: "reports_mod.Page") -> str:
    """Beside a related page of a recorded test: the day of the test and what it said; the page's own day when the ledger
    has no such test (a review)."""
    run = reports_mod.run_of(p)
    if not run or not p.kind:
        return ""
    t = next((t for t in row.trials if t.signal_id == run), None)
    said = f"{t.date} 检验，{_run_word(t.verdict)}" if t else p.day
    return f"（{said}）" if said else ""


#: beside a link to a page from the owner's reports folder: it opens on this computer and nowhere else (G244)
KEPT_HERE = "只在这台电脑上"


def _kept_here(p: "reports_mod.Page") -> str:
    return f"（{KEPT_HERE}）" if p.where == "reports" else ""


def _mark_of(p: "reports_mod.Page", kind: str) -> str:
    """The kind of a page as its name says it, else the kind of the door it stands behind."""
    said = reports_mod.page_kind(p.path, {})
    if said in page_look.LOOKS and said != "unknown":
        return said
    return "explore" if kind == reports_mod.EXPLORATION else "backtest"


def _doors(row: pipeline.Row, links: Links, v: Optional["state.View"] = None) -> str:
    """The card's two pages (DX178) side by side at the top of its page (G272): the exploration and the backtest, each with
    the mark of its kind and the answer the page itself gives, word for word; a missing one is a dashed outline that says
    why. A 中文 / English switch only when both versions of that page exist. Markdown is not listed.
    """
    got = links.picks.get(row.id)
    out = []
    for kind, title in reports_mod.KIND_ZH.items():
        pk = got.get(kind) if got else None
        if pk is None:
            lines = f'<p class="dname">{title}</p><p>{_no_page(row, got, kind, v)}</p>'
            if kind == reports_mod.EXPLORATION and _explored(row):
                nb = _notebook(row, v, links)
                lines += f"<p>{nb}</p>" if nb else ""
            mark = page_look.swatch(
                "explore" if kind == reports_mod.EXPLORATION else "backtest"
            )
            out.append(f'<div class="door none">{mark}<div>{lines}</div></div>')
            continue
        page = pk.versions.get("zh") or pk.page
        shape = _mark_of(page, kind)
        notes = [
            ""
            if shape in ("explore", "backtest")
            else f"这一页是{reports_mod.KINDS[shape].zh}",
            reports_mod.SHARED_ZH if pk.declared and not pk.page.card else "",
            pk.page.day,
            KEPT_HERE if page.where == "reports" else "",
        ]
        meta = "，".join(filter(None, notes))
        told = links.said(page)
        if (
            kind == reports_mod.BACKTEST
            and told.rstrip("。") == "检验达标"
            and result_key(row) == "fail"
        ):
            told = f"{_blocked_pass(row)}。"
        switch = (
            f'<p class="dver">{a(links.page(pk.versions["zh"]), "中文")} · {a(links.page(pk.versions["en"]), "English")}</p>'
            if pk.versions
            else ""
        )
        out.append(
            f'<div class="door">{page_look.swatch(shape)}<div>'
            f'<p class="dname">{a(links.page(page), _page_title(row, pk, kind))}</p>'
            + (f'<p class="dmeta">{meta}</p>' if meta else "")
            + (f'<p class="dsaid">{esc(told)}</p>' if told else "")
            + switch
            + "</div></div>"
        )
    return f'<div class="doors">{"".join(out)}</div>'


def _report_block(
    row: pipeline.Row, links: Links, v: Optional["state.View"] = None
) -> str:
    """The card's other pages and the research browser's page of its test; its two pages are the doors at the top."""
    got = links.picks.get(row.id)
    out = []
    if got and got.related:
        # the pages of recorded runs are never cut off by the limit: a failed screen stays in sight (G287)
        shown = [p for n, p in enumerate(got.related) if n < 8 or reports_mod.run_of(p)]
        cut = len(got.related) - len(shown)
        items = "".join(
            f"<li>{a(links.page(p), _page_label(row.id, p))}{_page_said(row, p)}{_kept_here(p)}</li>"
            for p in shown
        )
        more = f"<li class='mute'>还有 {cut} 页</li>" if cut else ""
        out.append(f"<ul class='small'>{items}{more}</ul>")
    if links.test(row):
        out.append(f"<p class='small'>{a(links.test(row), '试验明细（研究浏览器）')}</p>")
    if not out:
        return ""
    return (
        '<section class="blk"><div class="bhead"><h2>相关页面</h2></div>'
        + "".join(out)
        + "</section>"
    )


def _outputs_block(row: pipeline.Row, v: state.View, links: Links) -> str:
    """「数据探索的中间结果」(G232): the files of the card's EDA folders, each opens here; the notebook opens in JupyterLab."""
    found = v.outputs.get(row.id)
    if not found:
        return ""
    from alpha_research.research_pack.home import outputs as out_mod

    head = '<section class="blk"><div class="bhead"><h2>数据探索的中间结果</h2></div>'
    how = (
        "笔记本的前半本是现算的：改参数，按 Shift+Enter 重跑；后半本只读保存下来的结果。两半都不会写账本。"
        if any(out_mod.computes(items) for _, items in found)
        else "笔记本只读这些保存下来的结果，不重跑，也不会写账本。"
    )
    parts = [
        '<p class="small">下面每个文件都能点开看：正文、保存下来的结果、数据（表格只显示前 200 行，可下载整份）、做出数字的脚本。'
        f"{how}</p>"
    ]
    st = v.reading
    if st is not None and st.state in ("error", "missing"):
        parts.append(
            '<p class="small" style="color:#b00020"><b>JupyterLab 里的笔记本可能不是最新版：</b>'
            f"{esc(st.detail)}</p>"
        )
    mine = [
        m
        for m in (st.mine if st is not None else [])
        if any(m.startswith(folder + "/") for folder, _ in found)
    ]
    if mine:  # the owner changed a file that main changed too: both are there
        parts.append(
            '<p class="small">你在 JupyterLab 里改过的版本另存在这里，没有丢：'
            + "、".join(a(links.lab(m), m.rsplit("/", 1)[-1]) for m in mine)
            + "</p>"
        )
    for nth, (folder, items) in enumerate(found, start=1):
        rows = []
        for it in items:
            if not out_mod.openable(it.path) and not it.path.endswith(
                (".html", ".png")
            ):
                continue
            if it.absent:
                rows.append(
                    f'<li>{esc(it.name)} <span class="mute small">· {esc(it.note)}</span></li>'
                )
                continue
            rows.append(
                f"<li>{a(links.base + '/repo/' + quote(it.path), esc(it.name))} "
                f'<span class="mute small">{out_mod.kb(it.size)}'
                + (f" · {esc(it.note)}" if it.note else "")
                + "</span></li>"
            )
        nb = out_mod.notebook(folder, [i.path for i in items])
        lab = ""
        if nb:
            lab = (
                f'<p><b>{a(links.lab(nb), "在 JupyterLab 里打开笔记本")}</b>'
                '<span class="mute small">（点开就登录好了；要全部重跑，点菜单 Run → Run All Cells）</span></p>'
            )
        name = folder.rsplit("/", 1)[-1]
        which = f"<p><b>第 {nth} 份，{esc(name[:10])}</b></p>" if len(found) > 1 else ""
        parts.append(
            which
            + lab
            + _fold(
                "out-" + folder,
                f"这个文件夹里的 {len(rows)} 个文件",
                f'<p class="small mute">{esc(name)}</p><ul>{"".join(rows)}</ul>',
            )
        )
    return head + "".join(parts) + "</section>"


def _table(
    head: Sequence[str],
    rows: Sequence[Sequence[str]],
    nums: int = 99,
    stack: bool = False,
    fit: bool = False,
) -> str:
    """Cells are HTML already. Columns from ``nums`` on are numbers. ``stack``: on a phone each row becomes a block, its
    cells under each other with the column's name in front, so that a column of sentences keeps its width. ``fit``: a few
    columns of numbers with long names; on a phone the names wrap and no column stands outside the page.
    """

    def line(cells: Sequence[str], tag: str) -> str:
        return "".join(
            f"<{tag}{' class=n' if n >= nums else ''}"
            + (
                f' data-h="{esc(head[n])}"'
                if stack and tag == "td" and n and head[n]
                else ""
            )
            + f">{c}</{tag}>"
            for n, c in enumerate(cells)
        )

    body = "".join(f"<tr>{line(r, 'td')}</tr>" for r in rows)
    return (
        f'<div class="scroll"><table{" class=stack" if stack else " class=fit" if fit else ""}>'
        f'<tr class="h">{line(head, "th")}</tr>'
        f"{body}</table></div>"
    )


def _read(how: str, means: str) -> str:
    """The two lines under every chart and table (charter OP-8): how to read it, and what it says. Both are HTML. Of
    several tables with the same columns on one page only the first says how to read them: ``how`` is '' for the rest.
    """
    first = f"<b>怎么看：</b>{how}<br>" if how else ""
    return f'<p class="read">{first}<b>说明什么：</b>{means}</p>'


def _origin(key: str, parts: Sequence[str], what: str = "") -> str:
    """出处: everything of one block that only a researcher needs, in one folded line; '' when there is nothing.
    ``parts`` are HTML, one paragraph each; ``what`` says what is inside."""
    said = "".join(f'<p class="small">{p}</p>' for p in parts if p)
    return (
        _fold(f"org-{key}", ORIGIN + (f"：{what}" if what else ""), said) if said else ""
    )


ORIGIN = "出处（给研究员看）"


def _fold(key: str, title: str, body: str, open_: bool = False, ident: str = "") -> str:
    """One folded block. ``ident``: an id an old address can open (the script's OLD map)."""
    return (
        f'<details data-k="{esc(key)}"'
        + (f' id="{ident}"' if ident else "")
        + f'{" open" if open_ else ""}><summary>{title}</summary>'
        f'<div class="body">{body}</div></details>'
    )


# ---------------------------------------------------------------------------- sections
def _off_ledger(v: "state.View") -> str:
    """Runs the ledgers do not hold: the ones only a card records (counted in the tables). Runs entered late (G200) are in
    the ledgers and counted as ledger rows, on the day they ran."""
    if not v.card_runs:
        return ""
    each = "；".join(
        f"{t.card} {t.date[5:]} {pipeline.RUN_ZH.get(t.verdict, t.verdict)}"
        for t in sorted(v.card_runs, key=lambda t: t.date)
    )
    return f"表里算上了 {len(v.card_runs)} 次只记在卡片上、账本里没有的试验（研究文件夹里的一次性检验）：{each}。"


def waits(rows: Sequence[pipeline.Row]) -> List[pipeline.Row]:
    return [r for r in rows if pipeline.LEAD_REVIEWS in r.verdict]


PICKED = "已通过，可以进策略池：先算它和池里策略的相关，再总评审，最后你定"


def _moving(
    rows: Sequence[pipeline.Row], owners: FrozenSet[str], asked: int = 0
) -> str:
    """What the cards in hand are doing, each counted once by its state. ``asked``: :func:`asked_count`, said beside
    the waiting cards where it is more than they are, so that the two numbers cannot be read as one.
    """
    n = Counter(card_state(r, owners) for r in rows)
    doing = [r for r in rows if card_state(r, owners) == "run"]
    notes = [
        said.format(k)
        for k, said in (
            (sum("没跑" in r.verdict for r in doing), "{} 张计划写好，还没跑"),
            (len(waits(doing)), "{} 张" + pipeline.LEAD_REVIEWS),
        )
        if k
    ]
    parts = [
        f"{n[k]} 张{text}"
        for k, text in (("owner", STATE_ZH["owner"]), ("pick", PICKED))
        if n[k]
    ]
    if n["owner"] and asked > n["owner"]:
        parts[0] += f"（{STATE_ZH['owner']}的事一共 {asked} 件）"
    if n["run"]:
        parts.append(
            ("其余 " if parts else "")
            + f"{n['run']} 张{STATE_ZH['run']}"
            + (f"（{'；'.join(notes)}）" if notes else "")
        )
    return "；".join(parts) or "现在没有在推进的卡"


def _passed(rows: Sequence[pipeline.Row], links: Links) -> str:
    """Which cards passed and where each stands, for the tile."""
    if not rows:
        return "还没有"
    if len(rows) > 3:
        n = sum(r.stage == "pool" for r in rows)
        return f"{len(rows) - n} 张{STATE_ZH['pick']}，{n} 张{STATE_ZH['pool']}"
    return "，".join(
        f"{a(links.topic(r.id), r.id[5:])} "
        + (
            STATE_ZH["pick"]
            if r.stage != "pool"
            else f"{STATE_ZH['pool']}，{r.review_zh}"
            if r.review_zh
            else STATE_ZH["pool"]
        )
        for r in rows
    )


def _no_queue(v: state.View) -> str:
    if v.queue_problem == "missing":
        return '<p class="warn">没有队列文件。主管的工具还没有接上，这里要等它写出第一份文件才有内容。</p>'
    return f'<p class="warn">队列文件读不出来：{esc(v.queue_problem)}</p>'


def _old(v: state.View) -> str:
    if v.queue and v.now - v.queue.updated_at > state.QUEUE_OLD:
        return f'<p class="warn">队列文件是 {v.queue.updated_at.astimezone(state.SGT):%m-%d %H:%M} 写的，已经超过一天，可能不是现在的情况。</p>'
    return ""


def ordered_asks(v: state.View) -> List[bridge.Ask]:
    """Most useful first: the lead's rank where it gave one, then the longest waiting. A card that waits for the owner and
    has no question in the lead's file gets one from its own record, so the two can never disagree (G284).
    """
    if not v.queue:
        return []
    asked = state.asked(v.queue)
    own = [
        _own_ask(r, v)
        for r in v.rows
        if r.owner_waits and r.bucket != "done" and r.id not in asked
    ]
    return sorted(
        [*v.queue.waiting_on_owner, *own],
        key=lambda x: (x.rank is None, x.rank or 0, x.since, x.id),
    )


def asked_count(v: state.View) -> int:
    """How many things wait for the owner: the one number every page gives for them (G272)."""
    try:
        return len(ordered_asks(v))
    except Exception:  # the list itself then says what is broken
        LOG.exception("the waiting things could not be counted")
        return 0


def _own_ask(r: pipeline.Row, v: state.View) -> bridge.Ask:
    """The question of a card that waits for the owner: written beside its reason (``ask:``), else a plain one."""
    try:
        since = datetime.fromisoformat(r.date).date()
    except ValueError:
        since = v.now.date()
    said = r.ask or {}
    return bridge.Ask(
        id=f"card-{r.id}",
        title=str(said.get("title") or f"{r.zh or r.slug}（{r.id}）"),
        question=str(said.get("question") or "这张卡在等你决定，要定什么写在卡片页上。"),
        since=since,
        default=said.get("default"),
        reply=said.get("reply"),
    )


def _waiting_for(r: pipeline.Row, v: Optional[state.View]) -> Optional[bridge.Ask]:
    """The question a waiting card waits on: the one of the lead's file that names it, else the one written beside its
    reason; None for a card that does not wait.
    """
    if v is None or card_state(r, owner_cards(v)) != "owner":
        return None
    queued = v.queue.waiting_on_owner if v.queue else []
    named = sorted(
        (x for x in queued if r.id in state.named(x)),
        key=lambda x: (x.rank is None, x.rank or 0, x.since),
    )
    return named[0] if named else (_own_ask(r, v) if r.ask else None)


def _choice(r: pipeline.Row, v: Optional[state.View]) -> str:
    """Under 等你决定: what is to be chosen and the reply that settles it (G292)."""
    x = _waiting_for(r, v)
    if x is None:
        return ""
    reply = f"　回复“{esc(x.reply)}”" if x.reply else ""
    return f'<div class="passn wait">{esc(words.plain(x.title or x.question))}{reply}</div>'


def _whole_question(r: pipeline.Row, v: state.View) -> str:
    """Under the reason on the page of a waiting card: the whole question, where the line by the label is its title."""
    x = _waiting_for(r, v)
    if x is None or not x.title or x.question == x.title:
        return ""
    return f'<div class="verdict"><b>要你选什么</b>。{esc(words.plain(x.question))}</div>'


def owner_cards(v: state.View) -> FrozenSet[str]:
    """Cards an open question for the owner names."""
    return state.asked(v.queue)


def _waited(x: bridge.Ask, v: state.View) -> str:
    days = (v.now.date() - x.since).days
    return f"等了 {days} 天" if days > 0 else "今天起在等"


def _copy_button(reply: str) -> str:
    """One click copies the reply the lead recommends; it is pasted in the chat, and nothing here records it."""
    label = f"复制“{reply}”" if len(reply) <= 12 else "复制建议回复"
    return f'<button type="button" class="copy" data-copy="{esc(reply)}">{esc(label)}</button>'


#: stands once, beside the first copy button: the two reading lines belong under charts, not under a list
COPY_HOW = '<span class="mute small">点复制，到聊天里粘贴发出。</span>'


def _wait_row(
    x: bridge.Ask, v: state.View, links: Links, live: bool, how: bool = False
) -> str:
    go = a(x.link, "看材料") if x.link else ""
    if not go and x.id.startswith("card-"):
        go = a(links.topic(x.id[5:]), "看这张卡")
    say = (
        f'<div class="say"><span>建议回复（主管的建议，照说即可）</span><b>“{esc(x.reply)}”</b></div>'
        if x.reply
        else ""
    )
    do = (
        _copy_button(x.reply) + (COPY_HOW if how else "") if live and x.reply else ""
    ) + go
    full = (
        f'<p class="q">{esc(words.plain(x.question))}</p>{say}'
        f'<div class="dflt">不回复会怎样：{esc(words.plain(x.default or "一直等你"))}</div>'
    )
    short = x.id.removeprefix(
        "card-"
    )  # the fold's key must not repeat a card id in the page
    do += _fold(f"ask-{short}", "看全文", full)
    return (
        '<li class="wait">'
        f'<div class="wtop"><b class="wt">{esc(words.plain(x.title or x.question))}</b>'
        f'<span class="since">{_waited(x, v)}</span></div>'
        f'<div class="wdo">{do}</div>'
        "</li>"
    )


def _waiting(v: state.View, links: Links, live: bool = True) -> str:
    """What waits on the owner, one line each, most useful first; then the open questions of the charter, folded."""
    if not v.queue:
        return _no_queue(v) + _open_questions(v)
    asks = ordered_asks(v)
    if not asks:
        return _old(v) + "<p>现在没有等你决定的事。</p>" + _open_questions(v)
    said = next((x.id for x in asks if live and x.reply), None)
    rows = "".join(_wait_row(x, v, links, live, x.id == said) for x in asks)
    return _old(v) + f'<ul class="waits">{rows}</ul>' + _open_questions(v)


def _open_questions(v: state.View) -> str:
    """The method charter's open questions, folded: they block nothing, so they do not push the other lists down."""
    qs = v.zh.get("questions") or {}
    open_q = [q for q in qs.values() if q.get("status") == "open"]
    settled = [(k, q) for k, q in qs.items() if q.get("status") != "open"]
    body = (
        '<p class="mute small">定下来之前，按“现在怎么做”那一行执行。</p>'
        + '<div class="qs" data-drawn>'
        + "".join(
            f'<article class="ask"><p class="q">{_rule_zh(q["question"])}</p>'
            f'<div class="dflt">现在怎么做：{_rule_zh(q.get("today", ""))}</div></article>'
            for q in open_q
        )
        + "</div>"
        + _read(
            "每张卡一个问题；“现在怎么做”一行，是你还没回答时团队照着执行的做法；答了才会改。",
            f"方法章程里有 {len(open_q)} 个问题还没定，另有 {len(settled)} 个已经定了。",
        )
    )
    if settled:
        body += _fold(
            "settled",
            f"已经定了的 {len(settled)} 个",
            '<ul class="small">'
            + "".join(
                f"<li>{_rule_zh(q['question'])}<br><b>定成：</b>{_rule_zh(q.get('today', ''))}"
                f"<span class=mute>（{_day_of(q.get('decision', ''))}）</span></li>"
                for _, q in settled
            )
            + "</ul>"
            + _origin(
                "settled",
                [f"{esc(k)}：{esc(q.get('decision', ''))}" for k, q in settled],
            ),
        )
    return _fold("open-questions", f"方法章程里还没定的 {len(open_q)} 个问题", body)


# ---------------------------------------------------------------------------- 新到的页
#: rows of 新到的页 that stand open; the older ones fold
FRESH_SHOWN = 8


def _fresh_day(day: str, today: date) -> str:
    if day == today.isoformat():
        return "今天"
    if day == (today - timedelta(days=1)).isoformat():
        return "昨天"
    return day[5:]


def _fresh_rows(
    items: Sequence["reports_mod.Arrived"], v: state.View, links: Links
) -> str:
    out, day = [], ""
    for x in items:
        if x.day != day:
            day = x.day
            out.append(f'<li class="day">{_fresh_day(day, v.now.date())}</li>')
        kind = reports_mod.KINDS.get(x.kind, reports_mod.UNKNOWN)
        card = f" {a(links.topic(x.card), x.card)}" if x.card else ""
        kept = (
            f' <span class="mute small">{KEPT_HERE}</span>'
            if x.where == "reports"
            else ""
        )
        out.append(
            f"<li>{page_look.swatch(kind.key)}{a(links.page(x), f'{kind.zh}　{x.title}')}{card}{kept}</li>"
        )
    return '<ul class="fresh">' + "".join(out) + "</ul>"


def _fresh(v: state.View, links: Links, live: bool = True) -> str:
    """What arrived on main and in the reports folder in the last week, newest first; no list is kept by hand. A static
    copy lists only the committed pages: it cannot open the others."""
    if v.arrived is None:
        return '<p class="warn">新到的页这次列不出来，别的内容不受影响。</p>'
    items = [x for x in v.arrived if live or x.where == "repo"]
    if not items:
        return "<p>最近一周没有新的页。</p>"
    head, rest = items[:FRESH_SHOWN], items[FRESH_SHOWN:]
    return _fresh_rows(head, v, links) + (
        _fold("fresh-older", f"更早的 {len(rest)} 页", _fresh_rows(rest, v, links))
        if rest
        else ""
    )


def _day_of(text: Any) -> str:
    """The first date of a decision's line; the line itself when it has none."""
    m = re.search(r"20\d\d-\d\d-\d\d", str(text))
    return m[0] if m else esc(text)


def _old_rule(row: pipeline.Row) -> str:
    """DX165: after a reason that quotes the abolished pass-chance line, one sentence that the line is history."""
    if row.old_rule not in pipeline.RULE_MARKS:
        return ""
    said = row.reason_zh or ""
    day = re.sub(r"^\d{4}-0?(\d+)-0?(\d+)$", r"\1 月 \2 日", pipeline.CHANCE_ABOLISHED)
    if row.old_rule == "stopped":
        words = f"以前还因为“事前通过率”停过，那条规则已在 {day}取消。"
    elif re.search("作废|废除|取消", said):
        return ""
    else:
        words = f"{'文中' if '通过率' in said else '原文里'}提到的事前通过率已经作废。"
    tip = f' title="{esc(row.rule_why)}"' if row.rule_why else ""
    return f' <span class="tag"{tip}>历史</span>{words}'


def _missing(row: pipeline.Row, fold: bool = True) -> str:
    """What an open card still lacks: the Chinese line written beside its reason (``lacks:``), else its own last
    ``blocked by:`` line. An English line is folded, or left to the page's 出处 (``fold`` off).
    """
    if not row.blocked or row.bucket == "done":
        return ""
    said = row.lacks or ("" if _english(row.blocked) else row.blocked)
    if said:
        return f'<br><span class="mute small">还缺：{esc(words.plain(said))}</span>'
    if not fold:
        return '<br><span class="mute small">还缺数据或工具，见出处里的英文记录</span>'
    return _fold(
        f"lack-{row.id}", "还缺数据或工具，见英文原文", f'<p class="small">{esc(row.blocked)}</p>'
    )


def _unread(row: pipeline.Row) -> str:
    """The card's own files that could not be read, in red, on every place the card shows."""
    if not row.unread:
        return ""
    return f'<div class="warn small">{esc("；".join(row.unread))}</div>'


def _why(row: pipeline.Row, fold: bool = True) -> str:
    """Why the card stands where it stands, in Chinese; a reason that has no Chinese yet is folded as it was written."""
    if row.reason_zh:
        years = (
            f'<br><span class="mute small">逐股回放的数字算的是 {esc(row.replay[0])} 到 {esc(row.replay[1])}。</span>'
            if row.replay[0]
            else ""
        )
        return (
            esc(words.plain(pipeline.after_verdict(row.verdict, row.reason_zh)))
            + _old_rule(row)
            + years
            + _missing(row, fold)
        )
    if not row.reason:
        return _missing(row, fold)
    short = words.plain(
        pipeline.plain(pipeline.strip_chance(row.reason), 1200)
    )  # whole: nothing is cut with "…"
    if not _english(short):
        said = esc(short)
    elif fold:
        said = _fold(f"why-{row.id}", "原因还没写成中文，见英文原文", f"<p>{esc(short)}</p>")
    else:
        said = "原因还没写成中文，见出处里的英文记录。"
    return said + _old_rule(row) + _missing(row, fold)


def _card_means(
    name: str,
    all_rows: Sequence[pipeline.Row],
    shown: int,
    owners: FrozenSet[str] = frozenset(),
    asked: int = 0,
) -> str:
    n = len(all_rows)
    if name == "active":
        return f"{n} 张里，{_moving(all_rows, owners, asked)}。"
    if name == "pool":
        return f"{n} 张卡的策略已经登记在策略池里；它们各自的评审结论见下面的“策略池”。"
    if name == "queued":
        return f"{n} 张已经能检验，还没有人开始；它们是下一批研究的来源。"
    if name == "done":
        tested = sum(bool(x.trials) for x in all_rows)
        said = (
            "有几张的记录读不出来，结果现在说不准；"
            if any(x.unsure for x in all_rows)
            else f"都标“没通过”：{tested} 张做过正式检验，{n - tested} 张没做就关闭了；"
        )
        cleared = [r.id for r in all_rows if any(t.verdict == "PASS" for t in r.trials)]
        later = (
            f"检验达标、后来被别的条件或复查挡下的有 {len(cleared)} 张（{'、'.join(cleared)}），也算没通过；"
            if cleared
            else ""
        ) + f"通过的卡不在这里，它们在“推进中”或“{pipeline.LIST_ZH['pool']}”。"
        return f"{n} 张{said}{later}"
    if name == "held":
        return f"{n} 张暂时不能往前走；每行的原因就是它在等什么。"
    return f"{n} 张是方法卡，不单独做试验，它们的结论用在别的研究里。"


def _card_rows(
    rows: Sequence[pipeline.Row],
    links: Links,
    why: bool = True,
    name: str = "",
    all_rows: Sequence[pipeline.Row] = (),
    rest: bool = False,
    owners: FrozenSet[str] = frozenset(),
    how: bool = True,
    asked: int = 0,
) -> str:
    out = []
    for r in rows:
        got = links.picks.get(r.id)
        both = "<br>".join(
            filter(
                None,
                (
                    links.report_link(
                        r, k, _page_title(r, got.get(k) if got else None, k)
                    )
                    for k in reports_mod.KIND_ZH
                ),
            )
        )
        out.append(
            [
                f"{a(links.topic(r.id), r.id)}<br>{esc(r.zh or r.slug)}{_unread(r)}",
                f"{_pill(card_state(r, owners))}{_outcome_pill(r)}<br><span class='mute small'>{pipeline.STAGE_ZH[r.stage]}</span>",
                *([esc(verdict_said(r)) + _why(r)] if why else []),
                f'<span class="date">{esc(r.date[5:] if r.date[:4] == "2026" else r.date)}</span>',
                both,
            ]
        )
    head = ["卡", "走到哪一步", *(["为什么在这里"] if why else []), "最近", "报告"]
    means = (
        f"这 {len(rows)} 张是更早的。"
        if rest
        else _card_means(name, all_rows or rows, len(rows), owners, asked)
    )
    return _table(head, out, stack=True).replace(
        "<table class=stack>", '<table class="cards stack">'
    ) + _read(
        "每行一张卡：先是它的状态和结果，下面一行小字是走到哪一步；再是原因、最近一次有动静的日期和报告。点卡号看它的来龙去脉。" if how else "",
        means,
    )


def _lists(v: state.View, links: Links) -> str:
    owners = owner_cards(v)
    out = [f"<p>一共 {len(v.rows)} 张卡。点卡号看它的来龙去脉。</p>"]
    told = False  # the way to read the table stands once, under the first of them
    for name in ("active", "pool", "queued", "done", "held", "method"):
        rows = [r for r in v.rows if group(r, owners) == name]
        rows.sort(key=lambda r: (r.date, r.id), reverse=True)
        out.append(
            f"<h3>{pipeline.LIST_ZH[name]}（{len(rows)}）</h3>"
            f'<p class="mute small">{BUCKET_NOTE[name]}</p>'
        )
        if not rows:
            out.append("<p>没有。</p>")
            continue
        folded = name in ("held", "method")
        shown = rows if folded else rows[:SHOWN]
        table = _card_rows(
            shown,
            links,
            name=name,
            all_rows=rows,
            owners=owners,
            how=not told,
            asked=asked_count(v),
        )
        told = told or not folded
        out.append(_fold(name, f"展开 {len(rows)} 张", table) if folded else table)
        rest = rows[len(shown) :]
        if rest:
            out.append(
                _fold(
                    name,
                    f"更早的 {len(rest)} 张",
                    _card_rows(rest, links, name=name, rest=True, how=False),
                )
            )
    return "".join(out)


LANES = (
    ("想法", ("idea",)),
    ("探索", ("eda",)),
    ("检验", ("precheck", "screen")),
    ("总评审", ("adversarial", "review")),
    ("策略池", ("pool",)),
)
STATE_ZH = {  # the order a board lists them in
    k: words.STATE[k]
    for k in ("owner", "pick", "pool", "run", "stop", "queue", "end", "method")
}
LIVE = tuple(k for k in STATE_ZH if k != "method")  # a method card is in no lane
GROUP_OF = {"stop": "held", "queue": "queued", "pool": "pool", "end": "done"}


def card_state(r: pipeline.Row, owners: FrozenSet[str] = frozenset()) -> str:
    """One of STATE_ZH's keys: where the card stands, for the pill."""
    if r.bucket == "done":
        return "end"
    if r.bucket == "method":
        return "method"
    if r.id in owners or r.owner_waits:
        return "owner"
    if r.outcome == "pass":
        return "pool" if r.stage == "pool" else "pick"
    if pipeline.LEAD_REVIEWS in r.verdict or r.bucket == "active":
        return "run"
    if r.bucket == "queued":
        return "queue"
    return "stop"


def group(r: pipeline.Row, owners: FrozenSet[str] = frozenset()) -> str:
    """The list a card is counted in, one of ``pipeline.GROUPS``: the same on every tab, and read off its pill."""
    st = card_state(r, owners)
    return "method" if st == "method" else GROUP_OF.get(st, "active")


def _pill(key: str, text: str = "") -> str:
    return f'<span class="pill {key}">{esc(text or STATE_ZH[key])}</span>'


STAGE_WORD = {s: name for name, stages in LANES for s in stages}
_RUN_ORDER = {"owner": 0, "pick": 1, "run": 2}
#: rows of 正在推进 that stand open
RUN_SHOWN = 8


def _labels(fold: str = "labels") -> str:
    """The two labels a card can carry, every word of them, with a fold that says what each means (G292)."""
    states = "".join(_pill(k) for k in LIVE)
    results = "".join(_pill(k, words.RESULT[k]) for k in words.RESULT)
    return _fold(
        fold,  # its own on each tab, so that opening one leaves the other as it was
        "一张卡最多两个标签：状态和结果。每个词是什么意思",
        f'<div class="keys">状态 {states}　结果 {results}</div>'
        + '<dl class="words">'
        + "".join(f"<dt>{esc(w)}</dt><dd>{esc(m)}</dd>" for w, m in words.MEANS.items())
        + "</dl>",
    )


def _mini_door(r: pipeline.Row, kind: str, links: Links) -> str:
    name = reports_mod.KINDS[
        "explore" if kind == reports_mod.EXPLORATION else "backtest"
    ].zh
    href = links.report(r, kind)
    if not href:
        return f'<span class="mini none">还没有{name}</span>'
    got = links.picks[r.id].get(kind)
    mark = page_look.swatch(_mark_of(got.versions.get("zh") or got.page, kind))
    return f'<a class="mini" href="{esc(href)}">{mark}{name}</a>'


def _running(v: state.View, links: Links) -> str:
    """正在推进: the cards in hand, one row each with its two pages; the others are counted, with the way to them."""
    if v.db_problem:
        return "<p>账本读不到，数不出来。通过的卡—</p>"
    owners = owner_cards(v)
    active = [r for r in v.rows if group(r, owners) == "active"]
    active.sort(key=lambda r: (_RUN_ORDER.get(card_state(r, owners), 9), r.id))
    rows = [
        "<li>"
        f'<a class="rc" href="{esc(links.topic(r.id))}"><b>{r.id}</b> {esc(r.zh or r.slug)}</a>'
        f'<span class="where">{_pill(card_state(r, owners))}<span>{STAGE_WORD.get(r.stage, "")}</span></span>'
        f'<span class="pages">{_mini_door(r, reports_mod.EXPLORATION, links)}{_mini_door(r, reports_mod.BACKTEST, links)}</span>'
        "</li>"
        for r in active
    ]
    n = Counter(group(r, owners) for r in v.rows)
    passed = [r for r in v.rows if r.outcome == "pass"]
    passes = f"通过的卡：{_passed(passed, links)}。" if passed else "现在还没有通过的卡。"
    others = (
        f'<p class="mute small">另有 {n["held"]} 张{STATE_ZH["stop"]}、{n["pool"]} 张{STATE_ZH["pool"]}、{n["done"]} 张{STATE_ZH["end"]}，'
        '<a href="#list">完整清单在“卡片”里</a>。</p>'
    )
    if not rows:
        return f"<p>现在没有在推进的卡。</p><p>{passes}</p>{others}"
    listed = '<ul class="run">' + "".join(rows[:RUN_SHOWN]) + "</ul>"
    if len(rows) > RUN_SHOWN:
        listed += _fold(
            "run-more",
            f"另外 {len(rows) - RUN_SHOWN} 张在推进",
            '<ul class="run">' + "".join(rows[RUN_SHOWN:]) + "</ul>",
        )
    return (
        f'<p class="mute full">推进中 {len(active)} 张：{_moving(active, owners, asked_count(v))}。</p>'
        + listed
        + f"<p>{passes}</p>"
        + others
    )


def _week_line(v: state.View) -> str:
    """The two weekly counts that stood in tiles on the first page: trials and merged changes."""
    week, led = v.pr_weeks[0], v.ledger_weeks[0]
    done = sum(week[k] for k in effort.KINDS[:4])
    part = week["research"] / done if done else None
    share = "" if part is None else "一半以上是研究" if part > 0.5 else f"{part:.0%} 是研究"
    cap = v.budget["cap"]
    if v.db_problem:
        trials = "账本读不到，本周试验次数数不出来。"
    else:
        over = (
            f"，超了 {led['trials'] - cap} 次"
            if cap is not None and led["trials"] > cap
            else ""
        )
        limit = f"上限 {cap} 次{over}" if cap is not None else "上限不知道"
        trials = f"本周做了 {led['trials']} 次试验，{limit}。"
    merged = f"本周合并了 {week['total']} 个改动（PR）" + (f"，{share}" if share else "")
    return f'<p class="lead">{trials}{merged}。</p>'


def _stages(v: state.View) -> str:
    owners = owner_cards(v)
    by_stage = {s_: sum(r.stage == s_ for r in v.rows) for s_ in pipeline.STAGES}
    ideas = Counter(card_state(r, owners) for r in v.rows if r.stage == "idea")
    waiting = ideas.pop("queue", 0)
    said = [
        f"{ideas.pop(k)} 张{text}"
        for k, text in ((k, STATE_ZH[k]) for k in ("method", "stop", "end"))
        if ideas.get(k)
    ]
    said += [f"{n} 张{STATE_ZH[k]}" for k, n in ideas.items() if n]
    return _table(
        ["走到的最远一步", "卡数"],
        [[pipeline.STAGE_ZH[s], str(by_stage[s])] for s in pipeline.STAGES],
        1,
    ) + _read(
        "每行是一个阶段，数的是走到这一步、没有更远的卡。“总评审”为 0，是因为评审过的都已登记进策略池。",
        f"{by_stage['idea']} 张停在想法："
        + "，".join([*said, f"真正排队等开始的 {waiting} 张"])
        + f"。{by_stage['eda']} 张做到了{pipeline.STAGE_ZH['eda']}，"
        f"{by_stage['screen']} 张做到了{pipeline.STAGE_ZH['screen']}，进到策略池的只有 {by_stage['pool']} 张。",
    )


def _strategy_zh(v: state.View, sid: str) -> str:
    """A strategy's name in Chinese, from the model it is in the lineage registry; its code when there is none."""
    m = next((m for m in v.models.values() if m["strategy"] == sid), None)
    if not m or _english(m["name"]):
        return sid
    name = re.sub(r"（[^（）]*[a-z]+_[^（）]*）", "", m["name"]).replace("＋", "加")
    return name + (f"（来自 {m['card']}）" if m["card"] else "")


def _pool(v: state.View) -> str:
    if v.db_problem:
        return "<p>账本读不到，不知道策略池里有什么。</p>"
    if not v.pool:
        return "<p>策略池是空的。</p>"

    def verdict(r: Dict) -> str:
        said = pipeline.REVIEW_ZH.get(r["verdict"], r["verdict"] or "—")
        return said + ("，后来退役" if r["state"] == "retired" and r["verdict"] else "")

    return (
        _table(
            ["策略", "状态", "评审结论"],
            [
                [
                    esc(_strategy_zh(v, r["strategy_id"])),
                    esc(pipeline.POOL_ZH.get(r["state"], r["state"])),
                    esc(verdict(r)),
                ]
                for r in v.pool
            ],
            stack=True,
        )
        + _read(
            "每行一个登记过的策略；状态是它现在的位置，评审结论来自它最后一次评审。",
            f"策略池里 {len(v.pool)} 个："
            + "、".join(
                f"{sum(r['state'] == k for r in v.pool)} 个{zh}"
                for k, zh in pipeline.POOL_ZH.items()
            )
            + "。",
        )
        + _origin(
            "pool",
            [
                f"{esc(_strategy_zh(v, r['strategy_id']))}：{esc(r['strategy_id'])}，记录里写 {esc(r['verdict'] or '—')}"
                for r in v.pool
            ],
        )
    )


def _nice(top: int) -> int:
    """The axis top: the smallest 1, 2 or 5 times a power of ten at or above the largest value."""
    top = max(top, 1)
    step = 1
    while True:
        for m in (1, 2, 5):
            if m * step >= top:
                return m * step
        step *= 10


def _chart(
    cols: Sequence[str],
    series: Sequence[tuple],
    values: Sequence[Sequence[int]],
    stacked: bool,
    unit: str,
) -> str:
    """Columns on one scale, oldest week on the left. ``series`` is (css class, name); ``values[week][series]``.

    Stacked: one bar per week, its total above it. Grouped: one bar per series, each with its value. Every segment
    carries its week, name and value for hover and keyboard focus (and a title for the static copy).
    """
    top = _nice(max((sum(w) if stacked else max(w)) for w in values) if values else 1)
    ticks = sorted({0, top // 2 if top % 2 == 0 else top, top}) if top > 1 else [0, 1]
    grid = "".join(
        f'<div class="gl{" base" if t == 0 else ""}" style="bottom:{100 * t / top:.2f}%"><span>{t}</span></div>'
        for t in ticks
    )

    def seg(k: str, name: str, n: int, week: str) -> str:
        tip = f"{week} · {name} {n} {unit}"
        return (
            f'<span class="seg {k}" style="flex:{n} 1 0" tabindex="0" data-tip="{esc(tip)}"'
            f' title="{esc(tip)}"></span>'
        )

    out = []
    for label, w in zip(cols, values):
        week = label.replace("<b>", "").replace("</b>", "").replace("<br>", " ")
        if stacked:
            total = sum(w)
            segs = "".join(
                seg(k, name, n, week) for (k, name), n in zip(series, w) if n
            )
            bars = (
                f'<div class="bar" style="height:{100 * total / top:.2f}%">{segs}'
                f'<span class="v{" z" if not total else ""}">{total}</span></div>'
            )
        else:
            bars = "".join(
                f'<div class="bar" style="height:{100 * n / top:.2f}%">{seg(k, name, n, week) if n else ""}'
                f'<span class="v{" z" if not n else ""}">{n}</span></div>'
                for (k, name), n in zip(series, w)
            )
        out.append(f'<div class="col">{bars}<div class="x">{label}</div></div>')
    return (
        f'<div class="chart" data-drawn role="img" aria-label="{esc("、".join(n for _, n in series))}">'
        f'{grid}<div class="cols">{"".join(out)}</div></div><div class="chart-gap"></div>'
    )


def _legend(series: Sequence[tuple]) -> str:
    return (
        '<div class="legend">'
        + "".join(f'<span><i class="{k}"></i>{esc(n)}</span>' for k, n in series)
        + "</div>"
    )


def _effort(v: state.View, links: Links) -> str:
    weeks = v.pr_weeks
    first, last = weeks[-1]["week"], v.now.date()
    span = f"{first:%Y-%m-%d} 到 {last:%Y-%m-%d}"
    labels = [
        f"{w['week']:%m-%d}" + ("<br><b>本周</b>" if n == 0 else "")
        for n, w in reversed(list(enumerate(weeks)))
    ]
    led_labels = [
        f"{w['week']:%m-%d}" + ("<br><b>本周</b>" if n == 0 else "")
        for n, w in reversed(list(enumerate(v.ledger_weeks)))
    ]
    keys = list(zip(("k1", "k2", "k3", "k4", "k5"), effort.KINDS))
    pr_series = [(c, effort.KIND_ZH[k]) for c, k in keys]
    done_ = {k: sum(w[k] for w in weeks) for k in effort.KINDS}
    total_ = sum(done_.values())
    classified = total_ - done_["unclassified"]
    strict_ = sum(w["strict"] for w in weeks)
    cap = v.budget["cap"]
    budget = (
        f"本周用了 {v.budget['used']} 次，上限 {cap} 次。"
        if cap is not None
        else f"本周用了 {v.budget['used']} 次。上限不知道：{esc(v.budget['why'])}。"
    )
    if v.db_problem:
        budget = "账本读不到，不知道本周用了几次。"
    led_rows = list(reversed(v.ledger_weeks))
    t_all = sum(w["trials"] for w in v.ledger_weeks)
    p_all = sum(w["passes"] for w in v.ledger_weeks)
    l_all = sum(w["looks"] for w in v.ledger_weeks)
    busiest = max(v.ledger_weeks, key=lambda w: w["trials"] + w["looks"])
    led = _table(
        ["周一是", "试验", "其中达标", "预测性查看"],
        [
            [f"{w['week']:%m-%d}", str(w["trials"]), str(w["passes"]), str(w["looks"])]
            for w in v.ledger_weeks
        ],
        1,
    )
    table = _table(
        ["周一是", *[effort.KIND_ZH[k] for k in effort.KINDS], "合计", "其中严格口径"],
        [
            [
                f"{w['week']:%m-%d}",
                *[str(w[k]) for k in effort.KINDS],
                str(w["total"]),
                str(w["strict"]),
            ]
            for w in weeks
        ],
        1,
    )
    git_n = sum(p.source == "git" and p.at.date() >= first for p in v.prs)
    gh_note = (
        ""
        if not v.github_problem
        else f"GitHub 的列表没读到（{esc(v.github_problem)}），所以只数了合并记录里的 {git_n} 个，"
        "随别的改动一起合并的没算进来，数会偏少。"
    )
    fig1 = (
        f"这六周合并了 {total_} 个改动（已分类 {classified} 个）。宽口径的研究产出 {done_['research']} 个，占已分类的"
        f" {done_['research'] / max(classified, 1):.0%}；严格口径只有 {strict_} 个，占 {strict_ / max(classified, 1):.0%}。"
        f"其余：流程与规则 {done_['process']} 个，数据 {done_['data']} 个，工具 {done_['tooling']} 个。"
        "改动的个数不等于花的时间。"
    )
    trial_series = [("k1", "试验"), ("k3", "预测性查看")]
    left = (
        '<div class="cpanel"><h3>图 1　每周的试验和预测性查看</h3>'
        f'<p class="sub">{span}，来自信号账本和策略试验账本；按新加坡时间的周一到周日。</p>'
        + _legend(trial_series)
        + _chart(
            led_labels,
            trial_series,
            [[w["trials"], w["looks"]] for w in led_rows],
            False,
            "次",
        )
        + _read(
            "每组两根柱是一周（周一起算，最右是本周）：蓝色是试验，即新设定的第一次运行，重跑不算；绿色是探索里计数的预测性查看。"
            "两种柱用同一个刻度，柱顶是次数，指上去看那一周的数。",
            f"六周里试验 {t_all} 次，达标 {p_all} 次，预测性查看 {l_all} 次；最忙的是 {busiest['week']:%m-%d} 那一周"
            f"（试验 {busiest['trials']} 次，查看 {busiest['looks']} 次）。{budget}",
        )
        + _fold(
            "led-table",
            "表 1　图 1 的数字",
            f'<p class="mute small">{_off_ledger(v) or "表里的试验都来自账本。"}</p>'
            + led
            + _read(
                "每行一周：试验是新设定的第一次运行，其中检验达标的单列（达标不等于通过），预测性查看是探索里计数的那种检验。",
                f"六周里试验 {t_all} 次，达标 {p_all} 次，预测性查看 {l_all} 次。{budget}",
            ),
        )
        + "</div>"
    )
    if v.db_problem:  # zeros here would read as weeks without a trial
        left = (
            '<div class="cpanel"><h3>图 1　每周的试验和预测性查看</h3>'
            '<p class="warn">账本读不到，这张图和表 1 现在画不出来。</p></div>'
        )
    right = (
        '<div class="cpanel"><h3>图 2　每周合并的改动，按类别</h3>'
        f'<p class="sub">{span}；来自合并记录。{gh_note}</p>'
        + _legend(pr_series)
        + _chart(
            labels,
            pr_series,
            [[w[k] for k in effort.KINDS] for w in reversed(weeks)],
            True,
            "个",
        )
        + _read(
            "每根柱是一周合并的改动（最右是本周），柱顶是总数，颜色是类别，从下往上依次是研究产出、流程与规则、数据、工具、未分类；"
            "蓝色越高，精力越多花在研究本身。各周用同一个刻度，指上去看每一段的数。",
            fig1,
        )
        + _fold(
            "pr-table",
            "图 2 的数字",
            table
            + _read(
                "同图 2 的数字版，最后两列是各类相加和其中严格口径的研究。",
                "用来核对图上的读数；两者一定一致，因为出自同一份合并记录。",
            ),
        )
        + "</div>"
    )
    return (
        '<div class="charts">'
        + left
        + right
        + "</div>"
        + _fold("pr-detail", "研究占比的两个算法", _pr_detail(v, links))
    )


def _pr_detail(v: state.View, links: Links) -> str:
    """The research share counted two ways. The single merges are on GitHub: a list here would only repeat it."""
    weeks = v.pr_weeks
    first = weeks[-1]["week"]
    done_ = {k: sum(w[k] for w in weeks) for k in effort.KINDS}
    classified = sum(done_.values()) - done_["unclassified"]
    strict_ = sum(w["strict"] for w in weeks)
    wide, narrow = (
        f"{n / max(classified, 1):.0%}" for n in (done_["research"], strict_)
    )
    every = f"{GITHUB}/pulls?q=" + quote_plus(f"is:pr is:merged merged:>={first}")
    unknown = done_["unclassified"]
    return (
        _table(
            ["口径", "六周里的改动", "占已分类的", "算进来的是"],
            [
                ["宽口径：研究产出", str(done_["research"]), wide, "标题和改动的文件都指向研究"],
                ["严格口径", str(strict_), narrow, "新写了卡片、探索、试验或评审"],
            ],
            1,
            stack=True,
        )
        + _read(
            "宽口径看标题和文件指向哪一类；严格口径只数做出了卡片、探索、试验或评审的改动。两个口径用的是同一批。",
            f"同样的 {classified} 个已分类的改动，宽口径说研究占 {wide}，严格口径说 {narrow}。严格口径是下限：有些没算进去的也是真研究，"
            "比如没有卡片的研究、结题书。",
        )
        + "<p>"
        + (f"六周里没能分类的有 {unknown} 个。" if unknown else "六周里的改动都分了类。")
        + f"逐个合并的记录在 {a(every, 'GitHub')}。</p>"
        + _origin("pr-rule", [effort.RULE_ZH, effort.STRICT_RULE_ZH], "怎么分的类")
    )


def _themes(v: state.View, links: Links) -> str:
    owners = owner_cards(v)
    lists = {r.id: group(r, owners) for r in v.rows}

    def row(t: Dict) -> List[str]:
        ended = sum(lists[c] == "done" for c in t["cards"])
        cards = "、".join(a(links.topic(c), c[5:]) for c in t["cards"]) or "—"
        return [
            esc(t["zh"] or t["theme"]),
            cards,
            str(len(t["cards"]) - ended),
            str(ended),
            "—" if v.db_problem else str(t["trials"]),
            esc(t["moved"][5:]) or "—",
        ]

    head = ["主题", "卡片（IDEA-）", "还开着", "已结束", "试验", "最近"]
    # A theme is over when it is closed on file or when every card in it has ended; nobody has to edit it by hand.
    ended = {
        t["theme"]
        for t in v.themes
        if t["cards"] and all(lists[c] == "done" for c in t["cards"])
    }
    live = [t for t in v.themes if t["open"] and t["theme"] not in ended]
    shut = [t for t in v.themes if not t["open"] or t["theme"] in ended]
    due = sum(t["open"] for t in shut)
    loose = sum(not r.theme for r in v.rows if r.bucket != "method")
    how = (
        "每行一个研究主题。“还开着”是在做、停着和排队的卡，加上“已结束”就是这个主题的全部卡；"
        "“试验”是一共用了几次；“最近”是这个主题里最后一次有动静的日期。"
    )
    no_trial = sum(t["trials"] == 0 for t in live)
    used = "账本读不到，不知道各用了几次试验。" if v.db_problem else f"{no_trial} 个到现在一次试验也没有用；卡片多半停在探索。"
    still = [c for t in shut for c in t["cards"] if lists[c] == "active"]
    closed = (
        f"这 {len(shut)} 个主题已经结束"
        + (f"，其中 {due} 个的卡都关了，结题的总结还没写" if due else "，不再开新卡")
        + (f"；其中 {len(still)} 张卡还在推进（{'、'.join(still)}）。" if still else "。")
    )
    return (
        _table(head, [row(t) for t in live], 2, stack=True)
        + _read(
            how,
            f"{len(live)} 个主题开着，{used}",
        )
        + _fold(
            "themes",
            f"已结束的 {len(shut)} 个主题",
            _table(head, [row(t) for t in shut], 2, stack=True) + _read("", closed),
        )
        + f'<p class="mute small">另有 {loose} 张卡没有归入主题（方法卡不算）。</p>'
        + _origin(
            "themes",
            [
                "、".join(
                    f"{esc(t['zh'])} {esc(t['theme'])}" for t in v.themes if t["zh"]
                )
            ],
            "主题的英文代号",
        )
    )


def _who_zh(who: str) -> str:
    """The lead or a researcher; the names of the sessions mean nothing to a reader."""
    if not who or who == "待派":
        return "还没派"
    return "主管" if who in ("lead", "主管", "研究主管") else "研究员"


def _team(v: state.View, links: Links) -> str:
    if not v.queue:
        return _no_queue(v)
    order = {s: n for n, s in enumerate(STATUS_ZH)}
    goals = sorted(v.queue.goals, key=lambda g: (order[g.status], g.id))

    def note(g: bridge.Goal) -> str:
        parts = [_who_zh(g.who), esc(g.id)]
        parts += [a(links.pr(g.pr), f"PR {g.pr}")] if g.pr else []
        parts += [a(links.topic(c), c) for c in g.cards]
        return f'<br><span class="mute small">{" · ".join(parts)}</span>'

    def table(rows: Sequence[bridge.Goal], how: bool) -> str:
        blocked = sum(g.status == "blocked" for g in rows)
        kinds = "、".join(
            f"{effort.KIND_ZH[k]} {sum(g.kind == k for g in rows)} 个"
            for k in effort.KINDS[:4]
            if any(g.kind == k for g in rows)
        )
        return _table(
            ["做什么", "状态", "种类"],
            [
                [
                    esc(words.plain(g.line)) + note(g),
                    _pill(g.status, STATUS_ZH[g.status]),
                    effort.KIND_ZH[g.kind],
                ]
                for g in rows
            ],
            stack=True,
        ) + _read(
            "每行一件事，下面一行小字是谁在做、编号和相关的卡，都可以点开。" if how else "",
            f"这 {len(rows)} 件里 {blocked} 件卡住；按种类：{kinds or '—'}。",
        )

    now = [g for g in goals if g.status in ("running", "review", "blocked")]
    later = [g for g in goals if g.status == "queued"]
    past = [g for g in goals if g.status == "done"]
    out = _old(v) + (table(now, True) if now else "<p>现在没有人在做事。</p>")
    if later:
        out += _fold("team-q", f"排队的 {len(later)} 件", table(later, not now))
    if past:
        out += _fold("team-d", f"做完的 {len(past)} 件", table(past, not (now or later)))
    return out


def _rule_cards(cards: Sequence[str]) -> str:
    """Principles of a charter, each on a card of its own; on a wide page they stand in two columns (G272)."""
    return f'<div class="rules">{"".join(cards)}</div>' if cards else ""


def _rules(v: state.View, links: Links) -> str:
    out = "<h3>研究章程：怎么得到一个结果</h3>" + _research_charter(v, links)
    if v.reporting:  # nothing to show while the file is not on the main branch
        out += "<h3>汇报章程：怎么讲一个结果</h3>" + _reporting_charter(v, links)
    return out


def _status_zh(line: str) -> str:
    """The charter's status line in Chinese; anything else it says stays as written."""
    m = re.match(r"In force since (\d{4}-\d\d-\d\d)(?: \(([^)]*)\))?", line)
    return f"已生效，自 {m[1]} 起" + (f"（{m[2]}）" if m[2] else "") if m else line


def _check_zh(b: "state.charter.Block") -> str:
    """Whether a program checks the rule: 有 or 没有. P10 is about exactly that, so 没有 stands out. '' for a block that
    has no line about it."""
    if not b.check:
        return ""
    if "no check" not in b.check.lower():
        return "有"
    return '<span class="warn">没有</span>'


_CODE_NOTE = re.compile(
    r"(?<=`split\.train_end`)（还没有配置键）|（((?:配置里?的?|见|还没有配置键|和|或|[、，；\s]|`[^`]*`)+)）|(?<=[^（])（(还没有配置键)）"
)


#: what a file or a setting named inside a rule is, in ordinary words
_WORDS = {
    "signal.yaml": "检验的设定",
    "condition.yaml": "条件检验的设定",
    "manifest.yaml": "策略清单",
    "split.train_end": "2021 年底",
}
_BARE = re.compile(r"`([^`]*)`")


def _plain_rule(text: str) -> Tuple[str, str]:
    """(the rule as the reader gets it, the code it named): brackets that hold only code or config names go, a command
    or a file inside a sentence becomes the word for what it is, 负责人 is 你, and a decision's id goes with the code.
    """
    codes: List[str] = []

    def bracket(m: "re.Match") -> str:
        if m[0] == "（还没有配置键）":
            return ""
        if "`" not in m[0]:
            return m[0]
        codes.append((m[1] or m[2]).replace("`", ""))
        return ""

    def bare(m: "re.Match") -> str:
        said = m[1]
        codes.append(said)
        card = re.search(r"idea(\d{3})(_rs(\d))?", said)
        if said in _WORDS:
            return _WORDS[said]
        if said.startswith("python -m") or said.endswith(".py"):
            return "程序"
        if said.endswith(".md"):
            return "说明文件"
        if said.endswith(".yaml"):
            return "名单文件"
        if card:
            return f"IDEA-{card[1]} 的" + (f"第 {card[3]} 套规则设定" if card[2] else "旧设定")
        if said in FAMILY_ZH:
            return f"“{FAMILY_ZH[said]}”这一类"
        return "配置" if re.search(r"[_.]", said) else said

    said = _BARE.sub(bare, _CODE_NOTE.sub(bracket, text))
    said = re.sub(r"（DX\d+(?:、DX\d+)*）|按 DX\d+ 的决定：", "", said)
    said = re.sub(r"(?<=[\u4e00-\u9fff，。、]) (?=[\u4e00-\u9fff“])", "", said)
    return said.replace("负责人", "你"), "；".join(dict.fromkeys(codes))


def _rule_zh(text: Any) -> str:
    return esc(_plain_rule(str(text))[0])


def _research_charter(v: state.View, links: Links) -> str:
    entries = v.zh.get("entries") or {}
    if not v.blocks:
        return '<p class="warn">读不到章程文件。</p>'

    def stale(i: str) -> str:
        e = entries.get(i)
        if not e:
            return f' <span class="warn">（还没有中文，原文：{esc(v.blocks[i].text)}）</span>'
        if e.get("en_hash") != v.blocks[i].hash:
            return ' <span class="warn">（英文原文已改，中文还没跟上）</span>'
        return ""

    def said(i: str, key: str = "text") -> str:
        return _rule_zh((entries.get(i) or {}).get(key, ""))

    since = re.search(r"since (20\d\d-\d\d-\d\d)", v.in_force)
    original = a(links.repo(state.charter.CHARTER), "以英文原文为准")
    out = [
        f'<p class="mute small">从 {since[1]} 起按这份执行。{original}。</p>'
        if since
        else f'<p class="mute small">{esc(_status_zh(v.in_force))}。{original}。</p>'
    ]
    out.append(
        _rule_cards(
            [
                f'<div class="rule"><b>{i[1:]}．{said(i)}</b>{stale(i)}'
                f'<p><span class="mute">为什么</span>　{said(i, "why")}</p>'
                f'<p><span class="mute">案例</span>　{said(i, "case")}</p></div>'
                for i in v.blocks
                if re.fullmatch(r"P\d+", i)
            ]
        )
    )

    def undecided(i: str) -> str:
        return (
            '<br><span class="warn small">这一条还有问题没定</span>' if v.blocks[i].open else ""
        )

    def source(i: str) -> str:
        """The rule's id, its decisions, its open questions, its English check and the code its text names."""
        b, name = v.blocks[i], (entries.get(i) or {}).get("name", "")
        codes = _plain_rule((entries.get(i) or {}).get("text", ""))[1]
        parts = [
            b.source,
            f"还没定：{'、'.join(b.open)}" if b.open else "",
            b.check,
            codes,
        ]
        return f"{esc(i)} {esc(name)}：" + esc("；".join(p for p in parts if p) or "—")

    terms = [k for k in v.blocks if k.startswith("GL-")]
    out.append(
        _fold(
            "gl",
            f"名词表（{len(terms)} 个词）",
            _table(
                ["词", "意思", "例子"],
                [
                    [
                        f"<b>{esc((entries.get(i) or {}).get('name', i))}</b>",
                        said(i) + stale(i) + undecided(i),
                        said(i, "example"),
                    ]
                    for i in terms
                ],
                stack=True,
            )
            + _read(
                "每行一个词：它的意思和一个例子。写着“还有问题没定”的，旧做法继续有效。",
                f"章程一共定义了 {len(terms)} 个词，其中 {sum(bool(v.blocks[i].open) for i in terms)} 个还有没回答的问题。",
            )
            + _origin("gl", [source(i) for i in terms]),
        )
    )
    groups: Dict[str, List[str]] = {}
    for i in v.blocks:
        if not re.fullmatch(r"P\d+", i) and not i.startswith("GL-"):
            groups.setdefault(i.rsplit("-", 1)[0], []).append(i)
    for n, (g, ids) in enumerate(groups.items()):
        title = state.charter.STAGE_ZH.get(g, g)
        without = sum("没有" in _check_zh(v.blocks[i]) for i in ids)
        out.append(
            _fold(
                f"st-{g}",
                f"{esc(title)}（{len(ids)} 条）",
                _table(
                    ["规则", "有没有程序检查"],
                    [
                        [said(i) + stale(i) + undecided(i), _check_zh(v.blocks[i])]
                        for i in ids
                    ],
                    stack=True,
                )
                + _read(
                    "" if n else "每行一条规则；右边是有没有程序替人检查它。原则 10 说，要紧的计算和规则由程序检查。",
                    f"这一类有 {len(ids)} 条规则，{without} 条没有程序检查，{sum(bool(v.blocks[i].open) for i in ids)} 条还有问题没定。",
                )
                + _origin(f"st-{g}", [source(i) for i in ids]),
            )
        )
    return "".join(out)


def _reporting_line(line: str) -> str:
    """One *Why:* or *Case:* line of a principle, as written."""
    label = (
        "为什么"
        if line.startswith("*Why:*")
        else "案例"
        if line.startswith("*Case:*")
        else ""
    )
    text = re.sub(r"^\*[A-Za-z]+:\* ?", "", line)
    return f'<p><span class="mute">{label}</span>　{esc(text)}</p>'


def _reporting_charter(v: state.View, links: Links) -> str:
    """The reporting charter, as written: English, marked as a draft while it is one."""
    if not v.reporting:
        return '<p class="warn">汇报章程还没有合并进主分支。合并之后，这里会显示它，并标明草稿。</p>'
    draft = v.reporting_status.lower().startswith("draft")
    status = "草稿，还没有生效" if draft else esc(_status_zh(v.reporting_status))
    out = [
        f'<p><span class="tag rec">{status}</span> '
        f'<span class="mute small">目前只有英文原文，没有翻译。{a(links.repo(state.charter.REPORTING), "REPORTING.md")}</span></p>'
    ]
    cards = []
    for i in [k for k in v.reporting if re.fullmatch(r"R\d+", k)]:
        lines = v.reporting[i].text.splitlines()
        title = re.sub(r"^\*\*|\*\*$", "", lines[0])
        rest = "".join(_reporting_line(x) for x in lines[1:])
        cards.append(f'<div class="rule"><b>{esc(title)}</b>{rest}</div>')
    out.append(_rule_cards(cards))
    groups: Dict[str, List[str]] = {}
    for i in v.reporting:
        if not re.fullmatch(r"R\d+", i):
            groups.setdefault(i.rsplit("-", 1)[0], []).append(i)
    for g, ids in groups.items():
        title = state.charter.REPORTING_STAGE_ZH.get(g, g)
        out.append(
            _fold(
                f"rp-{g}",
                f"{esc(title)}（{len(ids)} 条）",
                _table(
                    ["编号", "规则（原文）", "出自"],
                    [
                        [
                            i,
                            esc(v.reporting[i].body),
                            esc(v.reporting[i].source or "—")
                            + (
                                f'<br><span class="warn">还没定：{esc("、".join(v.reporting[i].open))}</span>'
                                if v.reporting[i].open
                                else ""
                            ),
                        ]
                        for i in ids
                    ],
                )
                + _read(
                    "每行一条汇报规则，最后一列是它出自哪些决定。",
                    f"这一类有 {len(ids)} 条规则，" + ("整份章程还是草稿，随时会改。" if draft else "已经生效。"),
                ),
            )
        )
    return "".join(out)


def _sources(v: state.View, links: Links) -> str:
    rows = [
        [
            esc(s.name),
            esc(s.as_of),
            f'<span class="warn">{esc(s.problem)}</span>' if s.problem else "没有",
        ]
        for s in v.sources
    ]
    out = "<p>每次打开或刷新页面都重新读一遍，开着的页面每分钟自己更新。仓库里的内容以最近一次从 GitHub 抓取为准，每 10 分钟抓一次。</p>"
    problems = sum(bool(x.problem) for x in v.sources)
    out += _table(["内容", "多新", "有没有问题"], rows, stack=True) + _read(
        "每行是这个页面读的一样东西：它现在有多新，读的时候有没有问题。黄色小字就是问题。",
        f"共 {len(v.sources)} 个来源，{problems} 个读取时有问题" + ("，见黄字。" if problems else "。"),
    )
    if v.repo.borrowed:
        out += '<p class="warn small">有些中文说明还没合并，用的是程序旁边的那份，名单在下面的出处里。</p>'
    out += _origin(
        "src",
        [f"{esc(s.name)}：{esc(s.live)}，{esc(s.detail)}" for s in v.sources if s.detail]
        + (
            [
                "还没合并的中文文件："
                + esc("、".join(p.rsplit("/", 1)[-1] for p in v.repo.borrowed))
            ]
            if v.repo.borrowed
            else []
        ),
    )
    out += (
        "<h3>别的入口</h3><ul>"
        + "".join(
            f"<li>{x}</li>"
            for x in (
                a(
                    f"{links.base}/research_browser/index.html",
                    "研究浏览器：每次试验的报告、中间步骤、复现笔记本",
                ),
                a(links.lab(), "JupyterLab：打开和重跑笔记本，点开就登录好了"),
                a(
                    f"{GITHUB}/blob/main/alpha_research/research/RESEARCH_INDEX.md",
                    "GitHub 上的研究目录",
                ),
                a(
                    "https://app.notion.com/p/40004b45ecf38194bb98f74957bc80a7",
                    "Notion 项目中心",
                ),
            )
        )
        + "</ul>"
    )
    if links.reports:
        out += (
            "<h3>报告文件夹里最新的几份</h3><ul>"
            + "".join(
                f"<li>{a(f'{links.base}/reports/{quote(n)}', n.rsplit('.', 1)[0].replace('_', ' '))}</li>"
                for n in _by_day(links.reports)[:10]
            )
            + "</ul>"
        )
    return out


def _by_day(names: Sequence[str]) -> List[str]:
    """Report files by the day in their name, newest first; the ones without a day last, in the order they came."""
    dated = [n for n in names if re.match(r"20\d\d-\d\d-\d\d", n)]
    dated.sort(key=lambda n: n[:10], reverse=True)
    return dated + [n for n in names if n not in dated]


TABS = (
    ("over", "今天"),
    ("gal", "卡片"),
    ("team", "团队"),
    ("rules", "规则"),
)


def tab_css(key: str) -> str:
    """The rules of one tab chosen by a radio: its key is lit and its pane shows."""
    chosen, focused = f".rh #rh-t-{key}:checked ~", f".rh #rh-t-{key}:focus-visible ~"
    label = f".rh-top label[for=rh-t-{key}]"
    return (
        f"{chosen} {label} {{ color: var(--desk-accent); background: var(--desk-sheet); }}\n"
        f"{focused} {label} {{ outline: 3px solid var(--desk-accent); outline-offset: -3px; }}\n"
        f"{chosen} .rh-panes .rh-p-{key} {{ display: block; }}"
    )


CSS = CSS.replace(".rh-tab-css", "\n".join(tab_css(k) for k, _ in TABS))
CSS += wide.CSS  # on a computer the page fills the window (G294)
_OWN = ("rh-", "bc-", "book-chart")
_CLASS = re.compile(r"""\bclass=(?:"([^"]*)"|'([^']*)'|([\w-]+))""")


def scope(text: str) -> str:
    """Every class of the page gets the rh- prefix, so nothing collides with a page it is mounted in (G213). The shared book
    chart keeps its own names: it brings its own style sheet, and renamed classes lost it (G275).
    """

    def one(m: "re.Match") -> str:
        names = (m.group(1) or m.group(2) or m.group(3) or "").split()
        return (
            'class="'
            + " ".join(n if n.startswith(_OWN) else "rh-" + n for n in names)
            + '"'
        )

    return _CLASS.sub(one, text)


# ---------------------------------------------------------------------------- the strategy gallery
FAMILY_ZH = {
    "ts_momentum": "时序动量",
    "xs_momentum": "截面动量",
    "carry": "套息",
    "value": "价值",
    "defensive_vol": "防御与波动",
    "macro_regime": "宏观状态",
    "flow_positioning": "资金流与持仓",
    "rates_curve": "利率曲线",
    "credit": "信用",
    "process": "方法",
}
EARNS_ZH = {
    "risk premium": "赚的是风险溢价：替别人承担一种风险",
    "mispricing": "赚的是定价错误：有人系统性地出错价",
    "both": "风险溢价和定价错误都有",
}
_FAMILY = re.compile(r"family `(\w+)`")
_EARNS = re.compile(r"\*What it earns:\*\s*\**\s*(risk premium|mispricing|both)", re.I)


def card_facts(v: state.View) -> Dict[str, Tuple[str, str]]:
    """card -> (family, the one line of what it earns, in Chinese), from the IDEAS cards."""
    out = {}
    for cid, (_, text) in pipeline.cards(v.repo.files.get(pipeline.IDEAS, "")).items():
        fam = _FAMILY.search(text)
        earn = _EARNS.search(text)
        out[cid] = (
            fam.group(1) if fam else "",
            EARNS_ZH.get(earn.group(1).lower(), "") if earn else "",
        )
    return out


TRIED = "没做过正式检验，探索时试算过"
TRIED_LONG = "没做过正式检验，所以没有检验的曲线。探索时试算过，见“回测报告”，不算检验结果。"


def _tried(r: pipeline.Row, links: Links) -> bool:
    """Whether a card without a recorded run has a backtest page all the same: a trial run on the training period."""
    got = links.picks.get(r.id)
    return bool(got and got.backtest)


def _neutral(
    r: pipeline.Row, tried: bool = False, lost: bool = False
) -> Tuple[str, str]:
    """The words on a cover with no recorded run: the stage and why there is no curve. ``tried``: a backtest page hangs
    there; ``lost``: the ledger cannot be read, so nobody knows whether there is a run.
    """
    head, why = _stage_words(r)
    if lost:
        return head, UNKNOWN
    return head, TRIED if tried else why


def _stage_words(r: pipeline.Row) -> Tuple[str, str]:
    done = r.bucket == "done"
    if r.stage == "eda":
        concluded = any(e.concluded for e in r.edas) if r.edas else False
        if done and r.verdict not in ("", "已关闭"):
            head = f"探索做完，{r.verdict}"
        elif done:
            head = "探索做完后关闭" if concluded else "探索没做完就关闭"
        elif concluded and "缩小范围" in r.verdict:
            head = "探索做完，先缩小范围"
        else:
            head = "探索做完了" if concluded else "正在做探索"
        return (head, "没做正式检验" if done else "还没做过正式检验")
    if r.stage == "precheck":
        why = "关闭了，没做正式检验" if done else "还没做过正式检验"
        return (f"{pipeline.STAGE_ZH['precheck']}写好了", why)
    if r.stage == "idea":
        if done:
            return ("想法阶段就关闭了", "没有做检验")
        word = {
            "queued": STATE_ZH["queue"],
            "held": STATE_ZH["stop"],
            "active": STATE_ZH["run"],
        }.get(r.bucket, "")
        return ("还只是想法" + (f"（{word}）" if word else ""), "还没开始")
    return (pipeline.STAGE_ZH.get(r.stage, r.stage), "账本里没有它的运行，所以没有曲线")


def _foot(r: pipeline.Row, f: Optional[figures.Figure], tried: bool, lost: bool) -> str:
    """The one line under a tile without a recorded run: whether the idea was ever tested. A cover of words has said it."""
    if lost:
        return UNKNOWN if f else ""
    if not f:
        return ""
    if r.stage == "idea" and r.bucket != "done":
        return "还没开始"
    if f.growth or tried:
        said = _untested(r) if r.bucket == "done" else "没做过正式检验"
        return f"{said}；图是探索时的试算"
    return _untested(r)


def _rank(
    r: pipeline.Row, c: Optional["curves.Cover"], f: Optional[figures.Figure]
) -> int:
    """The gallery's default order: in the pool, passed, a run with its curve, a run without, an exploration's figure,
    words only."""
    if r.stage == "pool":
        return 0
    if r.outcome == "pass":
        return 1
    if c:
        return 2 if c.curve else 3
    return 4 if f else 5


def _figure_cover(f: figures.Figure) -> str:
    """The main figure of a card's exploration as its cover (G277)."""
    said = esc(f"{figures.LABEL}：{figures.short(f)}")
    drawn = (
        f'<img class="shot" src="{f.thumb}" alt="{said}" title="{said}">'
        if f.thumb
        else figures.svg(f)
    )
    return drawn + f'<span class="sbl xpl">{figures.LABEL}</span>'


def _both_widths(draw) -> str:
    """Drawings for a small phone, a phone, a narrow column and a wide one, the one that fits the box shown (the
    stylesheet's @container rules): a drawing squeezed to a column would draw its labels under 13 px.
    """
    return (
        f'<div class="cv cvbig"><div class="atwide">{draw(760, 220)}</div>'
        f'<div class="atmid">{draw(500, 220)}</div><div class="atnarrow">{draw(300, 220)}</div>'
        f'<div class="attiny">{draw(260, 220)}</div></div>'
    )


def _keys(keys) -> str:
    """The colour key under a picture with two or more lines."""
    return (
        '<div class="flg">'
        + "".join(
            f'<span><i class="{tone}">{sign}</i>{esc(name)}</span>'
            for tone, sign, name in keys
        )
        + "</div>"
        if keys
        else ""
    )


def _shorts(v: Optional["state.View"]) -> Dict[str, str]:
    """model id -> the short name its line carries in a legend."""
    return {k: m["short"] for k, m in v.models.items()} if v else {}


def _figure_block(
    f: figures.Figure, card: str, short: Optional[Dict[str, str]] = None
) -> Tuple[str, str]:
    """(the cover's figure on the card's own page: larger, with its caption and what each colour stands for; what it was
    multiplied by, for the page's 出处)."""
    said = (
        figures.caption(f.title)
        if not (f.own or f.growth) and figures.caption(f.title)
        else ""
    )
    said = said + figures.remarks(f) if said else figures.short(f)
    keys = figures.keys(f, short)
    mults = "，".join(
        f"{figures.brief(s.name, short)} ×{k:.2f}" for s, k in zip(f.series, f.mults)
    )
    other = figures.lender(f, card)
    drawn = (
        f'<div class="cv cvpic"><img class="shot" src="{f.picture}" alt="{figures.LABEL}"></div>'
        if f.picture
        else _both_widths(lambda w, h: figures.svg(f, w, h))
    )
    shared = figures.shared(f, card)
    return (
        drawn
        + _keys(keys[:8])
        + f'<p class="mute small">{figures.LABEL}。{esc(said)}。'
        + (
            f"图来自上一张卡 {other} 的{figures.where(f)}，画的不一定是这张卡的品种"
            if other
            else f"图来自{shared}的{figures.where(f)}，画的不一定是这张卡的品种"
            if shared
            else f"图来自这张卡的{figures.where(f)}"
        )
        + ("，每日收益就是那一页的，只调了波动。</p>" if f.mults else "，数字没有重算。</p>"),
        f"探索图的放大倍数：{esc(mults)}" if mults else "",
    )


def _days(text: str) -> str:
    """A day or a month stays whole on one line: it would break at its hyphen (``text`` is escaped already)."""
    return re.sub(
        r"(?<![A-Za-z0-9_/.-])(20\d\d-\d\d(?:-\d\d)?)(?![A-Za-z0-9_-])",
        r'<span class="nb">\1</span>',
        text,
    )


def _pct(x: Optional[float]) -> str:
    return "—" if x is None else f"{x * 100:.1f}%"


def _svg(c: "curves.Cover", lo: float, hi: float, w: int = 260, h: int = 111) -> str:
    """The cover: growth of 1 on one log scale shared by every card; the thin grey line is what it has to beat."""
    import math

    pl, pr, pt, pb = 34, 8, 10, 20
    span = [datetime.fromisoformat(d) for d in c.span]
    t0, t1 = span[0].toordinal(), max(span[1].toordinal(), span[0].toordinal() + 1)

    def x(d: str) -> float:
        return pl + (w - pl - pr) * (datetime.fromisoformat(d).toordinal() - t0) / (
            t1 - t0
        )

    def y(val: float) -> float:
        val = min(max(val, lo), hi)
        return pt + (h - pt - pb) * (
            1 - (math.log(val) - math.log(lo)) / (math.log(hi) - math.log(lo))
        )

    ticks = [t for t in (0.25, 0.5, 1, 2, 4, 8) if lo <= t <= hi]
    grid = "".join(
        f'<line class="{"one" if t == 1 else "gl"}" x1="{pl}" x2="{w - pr}" y1="{y(t):.1f}" y2="{y(t):.1f}"/>'
        f'<text class="ax" x="{pl - 4}" y="{y(t) + figures.GLYPH * 0.35:.1f}" text-anchor="end">{t:g}</text>'
        for t in ticks
    )

    def path(pts) -> str:
        return " ".join(f"{x(d):.1f},{y(val):.1f}" for d, val in pts)

    bench = f'<polyline class="bl" points="{path(c.bench)}"/>' if c.bench else ""
    end = c.curve[-1][1]
    title = (
        f"{c.card}，{c.date} 的{c.kind_zh}：{c.span[0]} 到 {c.span[1]}，1 元变成 {end:.2f} 元"
        + (f"；对照变成 {c.bench[-1][1]:.2f} 元" if c.bench else "")
        + ("（超过现金的部分，都调到每年 10% 波动）" if c.same_vol else "")
    )
    return (
        f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)}">'
        f"<title>{esc(title)}</title>{grid}{bench}"
        f'<polyline class="ln" points="{path(c.curve)}"/>'
        f'<text class="ax" x="{pl}" y="{h - figures.FOOT}">{c.span[0][:4]}</text>'
        f'<text class="ax" x="{w - pr}" y="{h - figures.FOOT}" text-anchor="end">{c.span[1][:4]}</text></svg>'
    )


def result_key(r: pipeline.Row) -> str:
    """The card's one result, of words.RESULT's keys (DX186, G292). Every card but a method card has exactly one: 通过 by
    its outcome; 没通过 once it has ended, with or without a formal test, or while every recorded run of an open one
    missed; 还没检验 (还没有结论) for the other open cards. '' for a method card, and where the records could not be
    read: nothing is claimed then.
    """
    if r.outcome:
        return r.outcome
    if r.bucket == "method" or r.unsure:
        return ""
    if r.bucket == "done":
        return "fail"
    ran = [t.verdict for t in r.trials]
    return "fail" if ran and "PASS" not in ran else "open"


def _outcome_pill(r: pipeline.Row) -> str:
    key = result_key(r)
    return _pill(key, words.RESULT[key]) if key else ""


#: recorded verdicts that say no more than the card's two labels do (G292); a page leaves them out
_SAID_BY_LABELS = frozenset(
    ("已关闭", "初筛时关闭", "等条件", "还没开始", "不做试验", "主管决定：先放着", "通过：可以放进策略池", "策略池：候选")
)
#: the others, where the record's short form reads better as a sentence
_AS_SAID = {
    "设定已写，没跑": "检验设定写好了，还没跑",
    "计划已写，没跑": "探索计划写好了，还没跑",
    "重新打开，还没检验": "重新打开了",
}


def verdict_said(r: pipeline.Row) -> str:
    """What the card's recorded verdict adds to its two labels, as plain sentences before its reason; often nothing.
    ``r.verdict`` itself keeps its words.
    """
    head, _, off = r.verdict.partition("；另有 ")
    if head in _SAID_BY_LABELS:
        head = ""
    elif head.startswith(
        "主管决定："
    ):  # the colon stays: the friends' edition drops the lead by it
        if r.trials:  # it was tested: what is put off is another test
            head = head.replace("先不检验", "先不做新的检验")
    elif head.startswith("挑错复查："):
        head = head.replace("：", "的结论是", 1)
    elif head.startswith("策略池："):
        head = head.replace("策略池：", "在策略池里是", 1) + "阶段"
    elif head.startswith("建议"):
        head = f"探索{head}"
    head = _AS_SAID.get(head, head)
    return "".join(f"{x}。" for x in (head, off and f"另有 {off}") if x)


def stands(r: pipeline.Row, owners: FrozenSet[str] = frozenset()) -> str:
    """The card's two labels in words, for a place that takes no pills (a hover line, the family list, a page's band)."""
    state_zh = STATE_ZH[card_state(r, owners)]
    key = result_key(r)
    return f"{state_zh}，{words.RESULT[key]}" if key else state_zh


def _blocked_pass(r: pipeline.Row) -> str:
    """The whole of it for a card that did not pass although a run of it cleared its own test: never only 检验达标."""
    return f"检验达标，但{words.plain(r.short or '被别的条件挡下')}，所以没通过"


def _pass_note(r: pipeline.Row) -> str:
    """What 通过 means and that the formal review is still to clear, right under the pill it explains (G287)."""
    return f'<div class="passn">{esc(r.pass_zh)}</div>' if r.pass_zh else ""


def _run_word(verdict: str) -> str:
    """What one recorded run's own test said: 达标, 不达标 … never 通过."""
    return pipeline.RUN_ZH.get(verdict, verdict)


_EDGE_CLASS = {"为什么过": "ep", "强在": "eg", "弱在": "ew"}


def _edge_line(c: Optional["curves.Cover"], lead: bool = True) -> str:
    """What is strong and what is weak about the card's own run, in one sentence written by a script (G282). ``lead``:
    say first what it is compared with; on the card's page the heading says it."""
    if c is None or c.edge is None:
        return ""
    said = "".join(
        f'<span class="{_EDGE_CLASS.get(label, "en")}">'
        + (f"<b>{label}</b>" if label else "")
        + f"{esc(words)}</span>"
        for label, words in c.edge.parts
    )
    first = '<span class="en">和标普 500 比：</span>' if lead else ""
    return f'<div class="edge">{first}{said}</div>'


def _edge_block(c: Optional["curves.Cover"]) -> str:
    """The same sentence on the card's own page, with the numbers it was read from."""
    if c is None or c.edge is None:
        return ""
    f, also = c.edge.facts, c.edge.long_only

    def ratio(x):
        return "—" if x is None else f"{x:.2f}"

    def month(x):
        return "—" if x is None else f"{x * 100:+.1f}%"

    def up(b):
        return f"{b.up} / {b.n}" if b.n else "—"

    books = [("这本账", f)] + ([("同一次运行的只做多版本", also)] if also else [])
    rows = [
        ["夏普"] + [ratio(b.sharpe) for _, b in books] + [ratio(f.mkt_sharpe)],
        ["最大回撤"] + [_pct(b.dd) for _, b in books] + [_pct(f.mkt_dd)],
        ["和标普 500 的月度相关"] + [ratio(b.corr) for _, b in books] + ["—"],
    ]
    if f.n:
        rows += [
            [f"标普 500 最差的 {f.n} 个月，平均一个月"]
            + [month(b.worst) for _, b in books]
            + [month(f.mkt_worst)],
            ["那些月份里有几个月是涨的"] + [up(b) for _, b in books] + ["—"],
        ]
    return (
        '<h2 class="gap">和标普 500 比，强在哪、弱在哪</h2>'
        + _edge_line(c, lead=False)
        + _table(["", *[name for name, _ in books], "标普 500"], rows, 1, fit=True)
        + _read(
            "前三行看赚得多不多、跌得深不深、和标普 500 同不同步"
            + ("，后两行看标普大跌时它跟不跟着跌" if f.n else "")
            + "。每一列都扣掉现金、调到每年 10% 波动，用同一段日子，所以能直接比。",
            "这是历史表现，不是检验；达不达标看上面的检验结果。",
        )
    )


def _said(verdict: str) -> str:
    """The same as a sentence. A forced run was reviewed without having cleared its gates."""
    if verdict == "FORCED":
        return "总评审还没达标"
    if verdict == "NOT_PROMOTED":
        return f"这次试的做法不比更简单的好，所以{_run_word(verdict)}"
    return f"检验{_run_word(verdict)}"


def _result(r: pipeline.Row, c: "curves.Cover") -> Tuple[str, str]:
    """(the run's result in a word or two, one small line under it), the third number of a tile. It never contradicts
    the pill above it: a run that cleared its own test on a card that did not pass says so under it (DX186).
    """
    if c.verdict == "FORCED":
        in_pool = r.stage == "pool"
        return (
            _run_word(c.verdict),
            f"{STATE_ZH['pool']}，但还不能上模拟盘" if in_pool else "要补一次总评审",
        )
    if c.verdict == "NOT_PROMOTED":
        return _run_word(c.verdict), "不比更简单的做法好"
    if c.verdict == "PASS" and r.outcome == "fail":
        return "检验达标", "但" + words.plain(r.short or "被别的条件挡下")
    return _run_word(c.verdict), "检验"


def _rival(c: "curves.Cover") -> str:
    """What the grey line is, without the word 对照."""
    return c.bench_zh.partition("：")[2] or c.bench_short or "比较对象"


def _drawn(card: str, draw: Callable[[], str]) -> str:
    """A cover's picture, or '' when it cannot be drawn: the card then keeps its words."""
    try:
        return draw()
    except Exception:
        LOG.exception("no picture drawn for %s", card)
        return ""


def _broken(r: pipeline.Row, links: Links, exc: Exception) -> str:
    """The tile of a card whose own record broke its drawing: its number, its link and why, in place of the rest."""
    return (
        f'<div class="sc" data-q="{r.id}" data-st="" data-fam="" data-date="" data-out="" data-rank="9" data-curve="0">'
        f'<a class="go" href="{esc(links.topic(r.id))}"><div class="in2"><div class="top2"><span class="id">{r.id}</span>'
        f'</div><p class="warn small">这张卡显示不出来（{type(exc).__name__}），别的卡不受影响。</p></div></a></div>'
    )


def _tile_of(r: pipeline.Row, *args, **kw) -> str:
    try:
        return _scard(r, *args, **kw)
    except Exception as exc:
        LOG.exception("no tile drawn for %s", r.id)
        return _broken(r, args[2], exc)


def _scard(
    r: pipeline.Row,
    c: Optional["curves.Cover"],
    f: Optional[figures.Figure],
    links: Links,
    owners: FrozenSet[str],
    facts,
    lo: float,
    hi: float,
    v: Optional["state.View"] = None,
) -> str:
    st = card_state(r, owners)
    fam, earn = facts.get(r.id, ("", ""))
    tried, lost = _tried(r, links), bool(v and v.db_problem)
    shot = _drawn(r.id, lambda: _figure_cover(f)) if f and not c else ""
    f = f if shot else None
    if c and c.curve:
        cover = (
            _drawn(r.id, lambda: _svg(c, lo, hi))
            or '<div class="miss">这次运行的曲线画不出来</div>'
        )
        if c.sandbox:
            cover += '<span class="sbl">试算，不是检验结果</span><div class="hid">试算的曲线已隐藏</div>'
    elif c:
        cover = f'<div class="miss">{esc(c.problem)}</div>'
    elif f:
        cover = shot
    else:
        head, why = _neutral(r, tried, lost)
        cover = f'<div class="neutral"><div><b>{esc(head)}</b>{esc(why)}</div></div>'
    if c:
        # the numbers belong to the picture: at 10% volatility, above cash; the recorded ones are on the card's page
        dd = c.drawn_dd if c.same_vol else c.max_dd
        ratio = c.sharpe if c.drawn_sharpe is None else c.drawn_sharpe
        big, small = _result(r, c)
        nums = (
            '<div class="nums">'
            f'<div><b>{"—" if ratio is None else f"{ratio:.2f}"}</b>夏普</div>'
            f'<div><b class="{"neg" if dd is not None and dd < 0 else ""}">{_pct(dd)}</b>最大回撤</div>'
            f'<div><b class="{"long" if len(big) > 4 else ""}">{esc(big)}</b>{esc(small)}</div></div>'
        )
        if c.same_vol and c.bench:
            theirs = "—" if c.bench_sharpe is None else f"{c.bench_sharpe:.2f}"
            nums += (
                f'<div class="riv"><i class="f0">■</i>对照（{esc(_rival(c))}）：'
                f"夏普 {theirs}，最大回撤 {_pct(c.bench_dd)}</div>"
            )
        elif c.told:
            nums += f'<div class="riv">{_days(esc(c.told))}</div>'
        nums += (
            f'<div class="prov">{_days(c.date)} {c.kind_zh}'
            + ("，试算" if c.sandbox else "")
            + ("，都按 10% 波动画" if c.same_vol else "")
            + "</div>"
        )
    else:
        said = [_foot(r, f, tried, lost), f"最近 {r.date}" if r.date else ""]
        nums = f'<div class="prov">{_days(esc(" · ".join(filter(None, said))))}</div>'
        if f:
            told = figures.tile(f)
            nums = (
                _keys(figures.keys(f, _shorts(v)))
                + f'<div class="prov cap1" title="{esc(told)}">图：{_days(esc(told))}</div>'
                + nums
            )
    hay = " ".join(
        (
            r.id,
            r.zh,
            r.slug,
            r.verdict,
            r.theme,
            STATE_ZH[st],
            words.RESULT.get(result_key(r), ""),
            FAMILY_ZH.get(fam, fam),
            c.run if c else "",
            c.edge.text if c and c.edge else "",
        )
    )
    pills = _pill(st) + _outcome_pill(r)
    return (
        f'<div class="sc{" sandbox" if c and c.sandbox else ""}" data-q="{esc(hay)}" '
        f'data-st="{st}" data-fam="{esc(fam)}" data-date="{esc(r.date)}" data-out="{result_key(r)}" data-rank="{_rank(r, c, f)}" data-curve="{int(bool(c and c.curve))}">'
        f'<a class="go" href="{esc(links.topic(r.id))}"><div class="cv">{cover}</div><div class="in2">'
        f'<div class="top2"><span class="id">{r.id}</span><span>{pills}</span></div>'
        + _pass_note(r)
        + _choice(r, v)
        + f'<div class="nm">{esc(r.zh or r.slug)}</div>'
        + _edge_line(c)
        + (f'<div class="earn">{esc(earn)}</div>' if earn else "")
        + (
            f'<div class="earn">{esc(FAMILY_ZH.get(fam, fam))}</div>'
            if fam and not earn
            else ""
        )
        + nums
        + _unread(r)
        + "</div></a>"
        + _tile_reports(r, links, v)
        + "</div>"
    )


def _tile_reports(
    row: pipeline.Row, links: Links, v: Optional["state.View"] = None
) -> str:
    """The same two entries as the card page, under the tile. A missing page is named only when it should be there: the
    exploration was run, or the card was tested. That a card was never tested stands in the tile's own line.
    """
    got = links.picks.get(row.id)
    parts = []
    for kind in reports_mod.KIND_ZH:
        pk = got.get(kind) if got else None
        link = links.report_link(row, kind, _page_title(row, pk, kind))
        if link:
            shape = _mark_of(pk.versions.get("zh") or pk.page, kind)
            link = f'<span class="tdoor">{page_look.swatch(shape)}{link}</span>'
        due = (
            _explored(row)
            if kind == reports_mod.EXPLORATION
            else bool(
                row.trials
                or (v and (v.db_problem or v.reports_missing) and (got or row.edas))
            )
        )
        if link:
            parts.append(link)
        elif due:
            parts.append(
                f'<span class="mute">{links.no_page(row, got, kind, v)}</span>'
            )
            if kind == reports_mod.EXPLORATION and _notebook(row, v, links):
                parts.append(f"<span>{_notebook(row, v, links)}</span>")
    return f'<div class="rpts">{"".join(parts)}</div>' if parts else ""


def gallery_rows(v: state.View) -> List[pipeline.Row]:
    """Every card but the method cards, in the default order (:func:`_rank`), newest first within each."""
    rows = [r for r in v.rows if r.bucket != "method"]

    rows.sort(key=lambda r: r.date or "", reverse=True)
    rows.sort(key=lambda r: _rank(r, v.covers.get(r.id), v.figures.get(r.id)))
    return rows


def _folds(v: state.View, links: Links, labels: str) -> str:
    """What stands between the title of 卡片 and its cards, folded (G272): the two labels and the market explorations."""
    return (
        '<div class="folds">'
        + _labels(labels)
        + _safe("整个市场的探索", lambda: findings_view.market_line(v, links))
        + "</div>"
    )


def _gallery(v: state.View, links: Links, live: bool = True, key: bool = True) -> str:
    """The covers. ``key``: with the two folds over them; 卡片 has those above its three views instead (G272)."""
    owners = owner_cards(v)
    facts = card_facts(v)
    rows = gallery_rows(v)
    cov = v.covers
    cvs = [cov[r.id] for r in rows if r.id in cov and cov[r.id].curve]
    lo, hi = curves.scale(cvs)
    fams = sorted({facts.get(r.id, ("", ""))[0] for r in rows} - {""})
    sandbox = [r for r in rows if r.id in cov and cov[r.id].sandbox]
    tools = (
        '<div class="gtools">'
        + (
            '<input id="rh-q" type="search" placeholder="搜索：卡号、名字、主题、状态或运行" aria-label="搜索策略卡片">'
            '<label>结果 <select id="rh-fres"><option value="">全部</option>'
            + "".join(
                f'<option value="{k}">{esc(w)}</option>'
                for k, w in words.RESULT.items()
            )
            + "</select></label>"
            '<label>状态 <select id="rh-fst"><option value="">全部</option>'
            + "".join(f'<option value="{k}">{STATE_ZH[k]}</option>' for k in LIVE)
            + "</select></label>"
            '<label><input type="checkbox" id="rh-fcurve"> 有回测曲线</label>'
            '<label>类别 <select id="rh-ffam"><option value="">全部</option>'
            + "".join(
                f'<option value="{esc(f)}">{esc(FAMILY_ZH.get(f, f))}</option>'
                for f in fams
            )
            + "</select></label>"
            '<label>排序 <select id="rh-fsort"><option value="rank">通过的在前</option>'
            '<option value="date">最近有动静的在前</option></select></label>'
            if live
            else ""
        )
        + ('<label class="swt" for="rh-sbx">显示试算的曲线</label>' if sandbox else "")
        + f'<span class="gcnt" id="rh-gcnt">{len(rows)} 张卡</span></div>'
    )
    return (
        _folds(v, links, "labels-gal") if key else ""
    ) + '<p class="read full"><b>怎么看：</b>蓝线是这本账，灰线是对照，都按 10% 波动画，越陡越好。' "左上角写着“探索图”的不是检验结果。“通过”只给能进策略池的。</p>" + (
        '<input type="checkbox" class="sbx" id="rh-sbx" checked>' if sandbox else ""
    ) + (
        '<input type="checkbox" class="viewin" id="rh-gtog"><label class="gtog" for="rh-gtog">搜索、筛选和排序</label>'
        if live
        else ""
    ) + tools + '<div class="gal" data-drawn>' + "".join(
        _tile_of(
            r, cov.get(r.id), v.figures.get(r.id), links, owners, facts, lo, hi, v=v
        )
        for r in rows
    ) + "</div>" + _fold(
        "gal-more", "更多说明", _gallery_notes(v, rows, lo, hi, sandbox, live)
    )


def _gallery_notes(
    v: state.View,
    rows: Sequence[pipeline.Row],
    lo: float,
    hi: float,
    sandbox: Sequence[pipeline.Row],
    live: bool,
) -> str:
    """The long way to read the gallery, folded under it: the line over the cards says what is needed first."""
    run = [r for r in rows if r.id in v.covers]
    drawn = [r for r in run if v.covers[r.id].curve]
    return _read(
        "有正式检验的卡，封面是那次运行保存下来的收益曲线：超过现金的部分，1 元长成多少。所有卡用同一把尺子，"
        f"纵轴从 {lo:g} 到 {hi:g}，越往上刻度越密；横轴是那次运行自己的起止年份。"
        "两条线冒的险一样大，所以越陡夏普越高。没有检验过的卡，封面是探索页里的图，尺子是那张图自己的；连图也没有的，写它走到哪一步。"
        "“强在”“弱在”由脚本从每日收益算：和标普 500 比赚得多少、跌得多深、同不同步，标普最差的那十分之一月份里跟不跟着跌。它说的是历史，不是检验。"
        "检验达标、但被别的条件或复查挡下的，也写“没通过”。"
        f"{STATE_ZH['pool']}的和通过的排在最前，然后是有曲线的，再是有探索图的。"
        + ("可以按结果、状态、类别和有没有回测曲线筛，按最近动静排。" if live else "静态副本不能筛选和搜索。")
        + ("右上的开关隐藏试算的曲线。" if sandbox else ""),
        "账本读不到，有几张通过、几张检验过，现在说不准。"
        if v.db_problem
        else f"{len(rows)} 张卡（方法卡不算）里，"
        + "，".join(
            f"{sum(result_key(r) == k for r in rows)} 张{w}"
            for k, w in words.RESULT.items()
        )
        + f"。{len(run)} 张有正式检验，其中 {len(drawn)} 张画出了曲线"
        + (
            f"，{len(run) - len(drawn)} 张没有保存每天的收益（封面写“{curves.MISSING}”）"
            if len(run) > len(drawn)
            else ""
        )
        + (f"；试算的曲线有 {len(sandbox)} 条" if sandbox else "")
        + f"。其余 {len(rows) - len(run)} 张没有正式检验，其中 {len(v.figures)} 张的封面是探索图。",
    )


def _today_panel(title: str, sub: str, body: str) -> str:
    said = f'<p class="sub">{sub}</p>' if sub else ""
    return f'<section class="panel"><div class="phead"><h2>{title}</h2>{said}</div>{body}</section>'


def _today(v: state.View, links: Links, live: bool = True) -> str:
    """The first page: what waits on the owner, what is new, what runs."""
    n = asked_count(v)
    return (
        '<div class="today">'
        + _today_panel(
            "等你决定" + (f"（{n} 件）" if n else ""),
            "最要紧的在前",
            _safe("等你决定", lambda: _waiting(v, links, live)),
        )
        + _today_panel(
            "新到的页", "最近一周，最新的在上", _safe("新到的页", lambda: _fresh(v, links, live))
        )
        + "</div>"
        + _today_panel("正在推进", "", _safe("正在推进", lambda: _running(v, links)))
    )


#: the three views of 卡片: the covers, the lists and the themes
VIEWS = (("cov", "封面"), ("list", "清单"), ("themes", "主题"))


def _cards(v: state.View, links: Links, live: bool = True) -> str:
    """卡片: one list of cards in three views (G272 step 4); the old tabs 管线清单 and 研究主题 are two of them."""
    lost = bool(v.db_problem)
    lists = (
        "<p class=mute>每张卡在哪一步、为什么。</p>"
        + _fold(
            "pipe-lists",
            "按状态的完整清单（每张卡的原因和日期）",
            _safe("清单", lambda: _lists(v, links)),
            True,
        )
        + _fold(
            "pipe-stages",
            "卡片走到了哪一步",
            _safe("卡片走到了哪一步", lambda: _stages(v)),
            True,
        )
        + _fold(
            "pipe-pool",
            "策略池" + ("" if lost else f"（{len(v.pool)} 个）"),
            _safe("策略池", lambda: _pool(v)),
            True,
        )
    )
    views = {
        "cov": _safe("策略卡片", lambda: _gallery(v, links, live, key=False)),
        "list": lists,
        "themes": "<p class=mute>同一个方向的卡放在一起；点卡号看它的来龙去脉。</p>"
        + _safe("研究主题", lambda: _themes(v, links)),
    }
    return (
        "".join(
            f'<input type="radio" class="viewin" name="rh-view" id="rh-view-{k}"{" checked" if n == 0 else ""} aria-label="{t}">'
            for n, (k, t) in enumerate(VIEWS)
        )
        + '<nav class="views" aria-label="卡片的看法">'
        + "".join(f'<label for="rh-view-{k}">{t}</label>' for k, t in VIEWS)
        + "</nav>"
        + _folds(v, links, "labels")
        + "".join(f'<div class="view v-{k}">{views[k]}</div>' for k, _ in VIEWS)
    )


def _pane(key: str, body: str, title: str = "", sub: str = "") -> str:
    head = (
        f'<div class="phead"><h2>{title}</h2>'
        + (f'<p class="sub">{sub}</p>' if sub else "")
        + "</div>"
        if title
        else ""
    )
    inner = f'<section class="panel">{head}{body}</section>' if title else body
    return f'<section class="pane p-{key}" id="rh-{key}">{inner}</section>'


def fragment(v: state.View, links: Links, live: bool = True) -> str:
    """Everything that changes, one pane per tab. It holds no clock, so an unchanged page stays unchanged."""
    lost = _no_ledger(v)
    team = (
        _safe("本周", lambda: _week_line(v))
        + _safe("团队", lambda: _team(v, links))
        + _fold(
            "team-effort",
            "精力分布（最近六周，每周一起算）",
            _safe("精力分布", lambda: _effort(v, links)),
            ident="rh-f-effort",
        )
        + _fold(
            "team-src",
            "数据从哪来",
            _safe("来源", lambda: _sources(v, links)),
            ident="rh-f-src",
        )
    )
    return scope(
        "".join(
            [
                _pane("over", lost + _today(v, links, live)),
                _pane(
                    "gal",
                    lost + _cards(v, links, live),
                    "卡片",
                    # the way to 收益分布 (G306); the friends' edition builds its own head and has no such page
                    "每个想法一张卡。每条策略的收益分布、夏普和跟底仓的相关性，放在一页看："
                    + a(links.base + "/returns", "收益分布"),
                ),
                _pane("team", lost + team, "团队在做什么"),
                _pane("rules", _safe("原则", lambda: _rules(v, links)), "规则"),
            ]
        )
    )


def _find_box(action: str) -> str:
    """The search for one card by its number or a piece of its name; the server answers it (``/find``)."""
    return (
        f'<form class="find" role="search" action="{esc(action)}" method="get">'
        '<input type="search" name="q" placeholder="找卡：编号或名字" aria-label="找卡：编号或名字"></form>'
    )


def _top(
    stamp: str,
    live: bool,
    home_url: str = "",
    tabs: bool = True,
    embed: bool = False,
    findings: str = "",
    on_findings: bool = False,
    basket: str = "",
    on_basket: bool = False,
    on_reading: bool = False,
    find: str = "",
) -> str:
    """The top bar. ``find``: the address the search for a card posts to; '' in a copy that no server answers."""
    mark = (
        '<span class="live"><i></i>实时</span>'
        if live
        else '<span class="live off"><i></i>静态副本</span>'
    )
    brand = a(home_url, "研究主页") if home_url else "研究主页"

    def own(url: str, name: str, here: bool) -> str:
        """The link to a page of its own, marked when it is the page being read."""
        link = a(url, name)
        return link.replace("<a ", '<a aria-current="page" ', 1) if here else link

    nav = ""
    for k, t in TABS:
        nav += f'<label for="rh-t-{k}">{t}</label>' if tabs else a(f"{home_url}#{k}", t)
        if k != "gal":
            continue
        # the strategy basket (G278) and the findings library (G247) stand beside the cards they come from
        if basket:
            nav += own(basket, "策略篮子", on_basket)
        if findings:  # the findings library (G247)
            nav += own(findings, "发现", on_findings)
        nav += reading.nav(findings, on_reading)  # 研报探索 (G298): this computer only
    search = _find_box(find) if find else ""
    return scope(
        '<header class="top"><div class="in">'
        + ("" if embed else f'<span class="brand">{brand}</span>')
        + f'{mark}<span class="stamp">{stamp}</span>{search}'
        f'<nav class="tabs" aria-label="页面">{nav}</nav></div></header>'
    )


def _radios() -> str:
    return "".join(
        f'<input type="radio" class="rh-tabin" name="rh-tab" id="rh-t-{k}"{" checked" if n == 0 else ""} aria-label="{t}">'
        for n, (k, t) in enumerate(TABS)
    )


#: a page reached by a click inside the dashboard's frame (/embed) keeps the frame's dark look
_FRAMED = (
    "<script>if(window.top!==window.self){document.getElementById('rh').className+=' rh-dark';"
    "document.documentElement.style.colorScheme='dark';"
    "document.documentElement.style.background=document.body.style.background='"
    + page_look.DESK_DARK["--desk-ground"]
    + "'}</script>"
)


def _shell(
    title: str,
    inner: str,
    script: str = "",
    head: str = "",
    dark: bool = False,
    framed: bool = True,
) -> str:
    """One page. Light; ``dark`` is for /embed (why: the comment at the top of ``CSS``). ``framed``: a light page turns
    dark by itself inside a frame; off for a saved copy and for the friends' edition, which nothing frames.
    """
    ground = (page_look.DESK_DARK if dark else page_look.DESK)["--desk-ground"]
    scheme = "dark" if dark else "light"
    root = '<div class="rh rh-dark" id="rh">' if dark else '<div class="rh" id="rh">'
    root += _FRAMED if framed and not dark else ""
    return (
        '<!doctype html><html lang="zh"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{esc(title)}</title><style>html,body{{margin:0;background:{ground};color-scheme:{scheme}}}{CSS}</style>"
        f"{head}</head><body>{root}{inner}</div>"
        + (f"<script>{script}</script>" if script else "")
        + "</body></html>"
    )


def home(
    v: state.View,
    links: Links,
    base_css: str = "",
    live: bool = True,
    embed: bool = False,
) -> str:
    """The page. ``embed``: for a frame inside the IBKR Analytics app, without the title (the app has its own)."""
    at = f"{v.now:%Y-%m-%d %H:%M:%S}"
    stamp = (
        f'读取时间 <span id="rh-at">{at}</span>，每分钟自动更新'
        if live
        else f"这是 {at} 的静态副本，不会更新。实时的在 {a(BASE, BASE)}"
    )
    return _shell(
        "研究主页",
        _radios()
        + _top(
            stamp,
            live,
            embed=embed,
            findings=("" if live else BASE) + "/findings",
            basket=("" if live else BASE) + "/basket",
            find="/find" if live else "",
        )
        + f'<div class="rh-panes" id="rh-live"{" data-live=1" if live else ""}>{fragment(v, links, live)}</div>',
        SCRIPT + COPY_SCRIPT if live else "",
        dark=embed,
        framed=live,
    )


def found(v: state.View, links: Links, said: str, hits: Sequence[pipeline.Row]) -> str:
    """The answer to a search that did not name one card (G272 step 4)."""
    owners = owner_cards(v)
    listed = "".join(
        f'<li><a href="{esc(links.topic(r.id))}"><b>{r.id}</b> {esc(r.zh or r.slug)}</a> '
        f"{_pill(card_state(r, owners))}</li>"
        for r in hits
    )
    told = (
        f'<p class="lead">“{esc(said)}”对得上 {len(hits)} 张卡：</p><ul class="hits">{listed}</ul>'
        if hits
        else f'<p class="hits">没有找到“{esc(said)}”。卡号（如 70、IDEA-070）或名字里的几个字都可以。</p>'
    )
    body = (
        f'<div class="thead"><div class="idl">{a(links.base + "/", "← 研究主页")}</div>'
        f"<h1>找卡：{esc(said)}</h1></div>"
        f'<section class="panel found">{told}</section>'
    )
    stamp = f"读取时间 {v.now:%Y-%m-%d %H:%M:%S}；刷新页面就重新读一遍"
    top = _top(
        stamp,
        True,
        links.base + "/",
        tabs=False,
        findings=links.base + "/findings",
        basket=links.base + "/basket",
        find=links.base + "/find",
    )
    return _shell(
        "找卡",
        f'{top}<div class="rh-panes"><div class="rh-pane rh-solo">{scope(body)}</div></div>',
    )


# ---------------------------------------------------------------------------- threads
def _english(text: str) -> bool:
    return not re.search(r"[\u4e00-\u9fff]", text)


#: how many events of a card's history stand open; the older ones fold (G272 step 3, plan section 5)
RECENT_EVENTS = 3


def _entry(
    e: Entry, links: Links, n: int, card: str = "", year: str = "", said: str = ""
) -> str:
    """One event of the history. ``said``: what the head of the page has told already, it does not stand here again."""
    link = ""
    if e.link.startswith("pr:"):
        link = a(links.pr(int(e.link[3:])), "看改动")
    elif e.link:
        url = e.link if e.link.startswith("http") else links.repo(e.link)
        link = a(url, "看出处")
    lines = [x for x in e.lines if x and x != said and not _english(x)]
    body = (
        "<ul>" + "".join(f"<li>{esc(x)}</li>" for x in lines) + "</ul>" if lines else ""
    )
    if sum(map(len, lines)) > 260:
        body = _fold(f"e{n}", "展开", body)
    who = f"<span>{esc(e.who)}写</span>" if e.who else ""
    where = a(links.topic(card), card) if card else ""
    day = e.at[:10]
    return (
        f'<li class="ev {e.kind}"><div class="when">{esc(day[5:] if day[:4] == year else day)}</div><div class="rail"></div>'
        f'<div class="body"><h4>{esc(e.title)}</h4>{body}'
        f'<div class="meta">{who}{where}{link}</div></div></li>'
    )


def _thread_origin(
    entries: Sequence[Tuple[str, Entry]],
    links: Links,
    said: Sequence[str] = (),
    decisions: Sequence[Tuple[str, Sequence[str]]] = (),
    family: bool = False,
) -> str:
    """The records behind the thread, one line each: day, time, the text as it was written, link. A paragraph that was
    recorded twice stands once (``said``: the ones the head of the page has shown already).
    """

    def key(text: str) -> str:
        return re.sub(r"\W+", "", pipeline.plain(text)).lower()[:120]

    seen = {key(x) for x in said if x}
    rows = []
    for card, e in entries:
        texts = [e.source, *(x for x in e.lines if _english(x))]
        fresh = []
        for x in texts:
            if x and key(x) not in seen:
                seen.add(key(x))
                fresh.append(esc(x))
        url = (
            links.pr(int(e.link[3:]))
            if e.link.startswith("pr:")
            else e.link
            if e.link.startswith("http")
            else links.repo(e.link)
            if e.link
            else ""
        )
        if not fresh and e.tidy:
            continue
        name = f"PR {e.link[3:]}" if e.link.startswith("pr:") else e.link
        rows.append(
            f"{esc(e.at)}{' ' + card if family else ''}　"
            + "；".join([*fresh, *([a(url, name)] if url else [])])
        )
    if decisions:
        rows.append("提到的决定：" + "、".join(f"{d}（{'、'.join(w)}）" for d, w in decisions))
    return _origin("thread", rows, "英文记录、编号和每次合并")


def _lines(block: str) -> int:
    """About how many lines a block of a card's page takes with its folds closed, its own padding included; 0 for none."""
    if not block:
        return 0
    shown = re.sub(r"<details.*?</details>", "<p>▸</p>", block, flags=re.S)
    pieces = (
        re.sub(r"<[^>]+>", "", p).strip()
        for p in re.split(r"</(?:p|li|h2|h3|h4|div|summary)>", shown)
    )
    return 2 + sum(1 + len(p) // 40 for p in pieces if p)


def _two_columns(history: str, blocks: List[str]) -> Tuple[str, str]:
    """The two columns under a card. The history opens the left one, and the first of the other blocks move under it
    while that makes the columns more even. Their order stays, so a phone shows them one under another as before.
    """
    tall = [_lines(history)] + [_lines(b) for b in blocks]
    moved = min(
        range(len(blocks) + 1),
        key=lambda k: abs(sum(tall[: k + 1]) - sum(tall[k + 1 :])),
    )
    return history + "".join(blocks[:moved]), "".join(blocks[moved:])


def topic(
    v: state.View,
    th: Dict[str, Any],
    links: Links,
    base_css: str = "",
    family: bool = False,
    extra: str = "",
) -> str:
    row: pipeline.Row = th["row"]
    reached = pipeline.STAGES.index(row.stage)

    def step(n: int, s: str) -> str:
        """Only a stage with a record is marked as walked; one that was passed over says so."""
        name = pipeline.STAGE_ZH[s]
        if n == reached:
            return f'<span class="here">{name}</span>'
        if n > reached:
            return f"<span>{name}</span>"
        if s in row.steps:
            return f'<span class="past">{name}</span>'
        return f'<span class="skip" title="没有做这一步">{name}</span>'

    steps = "".join(step(n, s) for n, s in enumerate(pipeline.STAGES))
    cover = v.covers.get(row.id)
    theme = next((t["zh"] or t["theme"] for t in v.themes if row.id in t["cards"]), "")
    why = esc(verdict_said(row)) + _why(row, fold=False)
    search = _find_box(links.base + "/find")
    head = f'<div class="thead tmain">{search}<div class="ttext"><div class="idl">{a(links.base + "/#gal", "← 研究主页")}　<span class="nb">{row.id}</span>' + (
        f"　主题：{esc(theme)}" if theme else ""
    ) + f"</div><h1>{esc(row.zh or row.slug)}</h1>" f'<div class="keys">{_pill(card_state(row, owner_cards(v)))}' + _outcome_pill(
        row
    ) + (
        a(f"{links.base}/basket?card={row.id}#rh-bkout", "放进篮子看")
        if row.outcome == "pass" and row.stage != "pool"
        else ""
    ) + "</div>" + _pass_note(
        row
    ) + _choice(
        row, v
    ) + (
        f'<div class="verdict">{why}</div>' if why else ""
    ) + _whole_question(
        row, v
    ) + '</div><div class="tfacts">' + _safe(
        "报告", lambda: _doors(row, links, v)
    ) + f'<div class="steps" aria-label="走到的最远一步：{pipeline.STAGE_ZH[row.stage]}">{steps}</div>' + _unread(
        row
    ) + _no_ledger(
        v
    )
    try:
        chart, plotly, more = _topic_curve(
            row,
            cover,
            v.figures.get(row.id),
            _tried(row, links),
            bool(v.db_problem),
            _shorts(v),
        )
    except Exception as exc:
        LOG.exception("no chart drawn for %s", row.id)
        chart, plotly, more = (
            f'<p class="warn small">这张卡的图画不出来（{type(exc).__name__}），别的内容不受影响。</p>',
            "",
            [],
        )
    head += f"</div>{_beside(chart)}" + '<div class="tmore">'
    head += _drawn(row.id, lambda: _edge_block(cover))
    first = f"结论出自：{esc(words.plain(row.reason_from))}。" if row.reason_from else ""
    record = [
        first + esc(words.plain(row.reason)) if row.reason else first,
        f"还缺的东西，英文原文：{esc(row.blocked)}"
        if row.blocked and row.bucket != "done"
        else "",
        f"主题代号：{esc(row.theme)}" if row.theme else "",
        *more,
    ]
    head += _origin("head", record, "英文记录、运行编号、放大倍数" if more else "英文记录")
    head += "</div></div>"
    side = [
        _safe("相关页面", lambda: _report_block(row, links, v)),
        _safe("数据探索的中间结果", lambda: _outputs_block(row, v, links)),
        _safe(
            "发现", lambda: findings_view.card_block(row.id, v, links)
        ),  # the card's own findings (G247)
    ]
    fam = th["family"]
    if fam:
        listed = (
            "<ul>"
            + "".join(
                f"<li><span class=nb>{a(links.topic(r.id), r.id)}</span> {esc(r.zh or r.slug)} <span class=mute>· {stands(r, owner_cards(v))}</span></li>"
                for r in fam
            )
            + "</ul>"
        )
        side.append(
            '<section class="blk"><div class="bhead"><h2>同一族</h2></div>'
            + _fold("fam", f"从同一个想法长出来的 {len(fam)} 张卡", listed)
            + "<p>"
            + (
                a(links.topic(row.id), "只看这一张卡")
                if family
                else a(links.topic(row.id, True), "把全族的往来合在一起看")
            )
            + "</p></section>"
        )
    entries = th["entries"]
    listed_ = [(c, e) for c, e in entries if e.title and not e.tidy]
    kept = sum(e.tidy for _, e in entries)
    tl = [
        f'<section class="blk"><div class="bhead"><h2>往来（{len(listed_)} 条）</h2>'
        '<p class="sub">从新到旧。实心点是系统记的，空心点是人写的。</p></div>'
    ]
    if v.notes_problem and v.notes_problem != "missing":
        tl.append(f'<p class="warn">讨论记录文件读不出来：{esc(v.notes_problem)}</p>')
    events = [
        _entry(e, links, n, c if family else "", str(v.now.year), row.reason_zh)
        for n, (c, e) in enumerate(listed_)
    ]
    older = events[RECENT_EVENTS:]
    tl.append(
        f'<ol class="tl">{"".join(events[:RECENT_EVENTS])}</ol>'
        + (
            _fold(
                "older", f"更早的 {len(older)} 条", f'<ol class="tl">{"".join(older)}</ol>'
            )
            if older
            else ""
        )
        + (f'<p class="mute small">另有 {kept} 次整理（不影响结论）。</p>' if kept else "")
        + _thread_origin(
            entries, links, (row.reason, row.blocked), th["decisions"], family
        )
        + "</section>"
    )
    stamp = f"读取时间 {v.now:%Y-%m-%d %H:%M:%S}；刷新页面就重新读一遍"
    left, right = _two_columns("".join(tl), side)
    body = scope(
        head
        + extra  # a full-width block the server hands in (收益分布, G306)
        + f'<div class="tcols"><div>{left}</div><div class="side">{right}</div></div>'
    )
    return _shell(
        f"{row.id} {row.zh}",
        _top(
            stamp,
            True,
            links.base + "/",
            tabs=False,
            findings=links.base + "/findings",
            basket=links.base + "/basket",
        )
        + f'<div class="rh-panes"><div class="rh-pane rh-solo">{body}</div></div>',
        head=plotly,
    )


def _scaled(k: Optional[float]) -> str:
    """放大 4.03 倍 / 缩小到 0.61 倍, the multiple that took a book to 10% volatility."""
    if k is None:
        return ""
    return f"放大 {k:.2f} 倍" if k >= 1 else f"缩小到 {k:.2f} 倍"


def _numbers_said(c: "curves.Cover") -> str:
    """The sentence under the curve: the numbers of the line as it is drawn, and what they were before scaling."""
    if not c.same_vol or c.drawn_sharpe is None:
        ratio = "—" if c.sharpe is None else f"{c.sharpe:.2f}"
        return f"夏普 {ratio}，最大回撤 {_pct(c.max_dd)}。"
    said = f"按 10% 波动算，夏普 {c.drawn_sharpe:.2f}，最大回撤 {_pct(c.drawn_dd)}"
    if c.max_dd is not None and c.mult is not None:
        less = "" if c.above_cash else "扣掉现金和"
        word = "放大" if c.mult >= 1 else "缩小"
        said += f"；{word}之前是 {_pct(c.max_dd)}，差别来自{less}{_scaled(c.mult)}"
    return said + "。" + ("放大之前的数是从保存的每日收益读出来的。" if c.dd_read else "")


def _run_origin(c: "curves.Cover") -> List[str]:
    """What a researcher wants to know about the drawn run: its id, its record and what the lines were multiplied by."""
    ratio = "—" if c.sharpe is None else f"{c.sharpe:.2f}"
    basis = f"（{esc(c.sharpe_basis)}）" if c.sharpe_basis else ""
    out = [
        f"运行 {esc(c.run)}，{c.date} 的{c.kind_zh}，记录里写 {esc(c.verdict)}：夏普 {ratio}{basis}，最大回撤 {_pct(c.max_dd)}"
        + ("（记录里没有，从保存的每日收益读的）" if c.dd_read else "")
        + "。"
    ]
    if c.kind == "screen":
        from alpha_research.portfolio.at_close import SAID  # pandas: only here

        out.append(SAID)
    lines = [
        (f"{c.model} {c.model_name}".strip(), c.mult),
        (f"{c.bench_model} {c.bench_name}".strip(), c.bench_mult)
        if c.bench
        else ("", None),
    ]
    names = [
        esc(name) + (f" ×{k:.2f}" if k is not None else "") for name, k in lines if name
    ]
    if names:
        out.append("图上的线：" + "；".join(names) + "。")
    return out


def _beside(chart: str) -> str:
    """The curve, and apart from it what is said under it: a wide window shows the words beside the curve (G294)."""
    cut = re.search(r'<p class="(?:read|mute small)">', chart)
    at = cut.start() if cut else len(chart)
    return f'<div class="tfig">{chart[:at]}</div><div class="tnote">{chart[at:]}</div>'


def _topic_curve(
    row: pipeline.Row,
    c: Optional["curves.Cover"],
    f: Optional[figures.Figure] = None,
    tried: bool = False,
    lost: bool = False,
    short: Optional[Dict[str, str]] = None,
) -> Tuple[str, str, List[str]]:
    """(the topic page's curve, the chart's script, the lines for the page's 出处): the shared book chart (G139) of the
    same recorded run as the card's cover; for a card without a run its exploration's main figure and why there is no
    curve."""
    if c is None:
        head, why = _neutral(row, lost=lost)
        said = TRIED_LONG if tried and not lost else f"没有回测曲线：{esc(head)}，{esc(why)}。"
        more: List[str] = []

        def picture() -> str:
            drawn, mults = _figure_block(f, row.id, short)
            more.append(mults)
            return drawn

        return (
            (_drawn(row.id, picture) if f else "")
            + f'<p class="mute small">{said}</p>',
            "",
            [m for m in more if m],
        )
    origin = _run_origin(c)
    when_ = f"{c.date} 的{c.kind_zh}"
    passed_run = c.verdict == "PASS" and result_key(row) == "fail"
    result = _blocked_pass(row) if passed_run else _said(c.verdict)
    if not c.curve or c.daily is None:
        return (
            f'<p class="warn small">{when_}：{esc(c.problem)}。{_numbers_said(c)}{esc(result)}。</p>',
            "",
            origin,
        )
    late = f"图和数字从第一次有持仓的那天算起（{c.traded_from}），之前没有交易。" if c.traded_from else ""
    late += f"{c.mended}。" if c.mended else ""
    if not c.model:
        # the shared chart refuses a curve without a lineage id; a new run is drawn as its cover until it has one (G277)
        return (
            _both_widths(lambda w, h: _svg(c, *curves.scale([c]), w=w, h=h))
            + _read(
                "蓝线是这本账"
                + ("，灰线是对照" if c.bench else "")
                + ("，都按 10% 波动画，越陡越好。" if c.same_vol else "。"),
                f"{esc(result)}。{_numbers_said(c)}{late}",
            )
            + '<p class="mute small">这次运行还没登记编号，先画静态的小图；登记后这里自动换成能改起点的图。</p>',
            "",
            [*origin, esc(c.note)],
        )
    try:
        from knowledge.shared.book_chart import plotly_script

        frag, beside = curves.chart(c)
        gone = (
            ""
            if c.bench_daily is None or beside
            else '<p class="warn small">这次运行有对照，但它还没登记编号，所以这里没画。</p>'
        )
    except (KeyError, ValueError, ImportError) as exc:
        return (
            f'<p class="warn small">{when_}的曲线画不出来：{esc(exc)}</p>',
            "",
            origin,
        )
    if c.note:
        origin.append(esc(c.note.replace("灰线", "灰虚线")))
    # what the grey line is, in a few words; how it was made and its recorded numbers are in the page's 出处
    note = f"灰虚线是对照：{_rival(c)}。" if beside else c.note
    read = _read(
        "上图是 1 元长成多少，下图是从最高点跌了多少。蓝线是这本账"
        + ("，灰虚线是对照" if beside else "")
        + "。改起点，下面的表跟着重算。",
        f"{esc(result)}。{_numbers_said(c)}{late}",
    )
    under = f'<p class="mute small">{when_}，和卡片封面是同一次。{esc(note)}{"" if note.endswith("。") or not note else "。"}</p>'
    return f'<div class="bcw">{frag}</div>{gone}{read}{under}', plotly_script(), origin
