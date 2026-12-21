"""The home page and the thread pages as HTML (G191). No I/O here: everything comes from :mod:`state`.

The text is Chinese because the owner reads it. Quoted records stay in the language they were written in.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from typing import Any, Dict, FrozenSet, List, Sequence
from urllib.parse import quote

from alpha_research.research_pack.home import bridge, effort, pipeline, state
from alpha_research.research_pack.home.threads import Entry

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
    "active": "正在推进，或者报告写完在等主管决定。",
    "queued": "想法已经能检验，还没有人开始。",
    "done": "试验跑完、探索后关闭，或者初筛时关闭。最近的在上。",
    "held": "缺数据、缺工具，或者在等一个决定。每行写了在等什么。",
    "method": "讲方法的卡，用在别的研究里，本身不做试验。",
}

CSS = """
:root { --k1:#257de0; --k2:#f47230; --k3:#00b894; --k4:#f2a600; --k5:#a0a0a6; --warn:#8a6d00;
  --panel:#ffffff; --plane:#f6f6f4; --soft:#f1f1ef; --grid:#e7e7e7; --axis:#c2c2c2;
  --s-run:#0aac23; --s-lead:#2f5d8a; --s-owner:#d98a00; --s-stop:#8e8e93; --s-queue:#c2c2c7; --s-end:#c2c2c7;
  --owner-wash:#fff6e0; --say:#eaf1f8; }
@media (prefers-color-scheme: dark) { :root { --k1:#338ced; --k2:#e76624; --k3:#00a888; --k4:#d28e05;
  --k5:#77777d; --warn:#e0c060; --panel:#1c1c1f; --plane:#111113; --soft:#232327; --grid:#303030; --axis:#474747;
  --s-run:#0aac23; --s-lead:#7aa7d6; --s-owner:#fbb315; --s-stop:#8e8e93; --s-queue:#55555b; --s-end:#55555b;
  --owner-wash:#2e2715; --say:#1d2733; } }
body { font: 14px/1.6 -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Segoe UI", sans-serif;
  background: var(--plane); }
.top { position: sticky; top: 0; z-index: 5; background: var(--panel); border-bottom: 1px solid var(--line); }
.top .in { max-width: 1280px; margin: 0 auto; padding: 10px 24px 0; }
.top .row1 { display: flex; align-items: baseline; gap: 14px; flex-wrap: wrap; }
.top .brand { font-size: 17px; font-weight: 650; color: var(--fg); letter-spacing: .02em; }
.top .stamp { font-size: 12px; color: var(--mute); font-variant-numeric: tabular-nums; }
.live { display: inline-flex; align-items: center; gap: 5px; font-size: 12px; color: var(--mute); }
.live i { width: 7px; height: 7px; border-radius: 50%; background: var(--s-run); display: inline-block; }
.live.off i { background: var(--s-stop); }
.top nav.jump { display: flex; gap: 2px; overflow-x: auto; white-space: nowrap; margin-top: 6px; width: auto;
  height: auto; position: static; border: 0; padding: 0; background: none; }
.top nav.jump a { display: inline-block; border-radius: 0; color: var(--mute); font-size: 13px; padding: 6px 10px; border-bottom: 2px solid transparent; }
.top nav.jump a:hover { color: var(--fg); text-decoration: none; border-bottom-color: var(--accent); }
main.home { max-width: 1280px; margin: 0 auto; padding: 20px 24px 80px; }
.home h2 { font-size: 16px; font-weight: 650; margin: 0; letter-spacing: .02em; }
.home h3 { font-size: 14px; font-weight: 650; margin: 18px 0 6px; } .home h4 { font-size: 13px; margin: 14px 0 4px; }
.home p { margin: 6px 0; } ul { padding-left: 20px; }
section.blk { background: var(--panel); border: 1px solid var(--line); border-radius: 10px; padding: 18px 20px;
  margin: 0 0 18px; scroll-margin-top: 96px; }
section.bare { background: none; border: 0; padding: 0; }
.bhead { display: flex; align-items: baseline; gap: 10px; margin-bottom: 10px; flex-wrap: wrap; }
.bhead .sub { color: var(--mute); font-size: 12px; margin: 0; }
.mute { color: var(--mute); } .warn { color: var(--warn); } .small { font-size: 12.5px; }
.tag { display: inline-block; font-size: 11.5px; padding: 0 7px; border: 1px solid var(--line); border-radius: 999px;
  color: var(--mute); white-space: nowrap; line-height: 18px; }
.tag.rec { color: var(--fg); border-color: var(--mute); }
.home table { font-size: 13px; margin: 6px 0 10px; } .home th, .home td { padding: 7px 8px; }
.home th { white-space: nowrap; font-size: 12px; }
td.n, th.n { text-align: right; font-variant-numeric: tabular-nums; } td.nw { white-space: nowrap; }
.scroll { overflow-x: auto; }
.read { font-size: 12.5px; color: var(--mute); border-left: 2px solid var(--line); padding: 1px 0 1px 10px;
  margin: 8px 0 12px; } .read b { color: var(--fg); font-weight: 600; }
details { background: var(--panel); } details details { margin: 8px 0; }
summary { font-size: 13px; }
/* KPI tiles */
.tiles { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 12px; margin: 0 0 18px; }
.tile { background: var(--panel); border: 1px solid var(--line); border-radius: 10px; padding: 14px 16px 12px; }
.tile .tlab { font-size: 12px; color: var(--mute); }
.tile .val { font-size: 30px; font-weight: 600; line-height: 1.15; margin: 4px 0 6px; color: var(--fg); }
.tile .val small { font-size: 14px; font-weight: 500; color: var(--mute); margin-left: 4px; }
.tile .note { font-size: 12px; color: var(--mute); line-height: 1.5; }
.tile.hot { border-color: var(--s-owner); box-shadow: inset 0 3px 0 var(--s-owner); }
/* decisions */
.asks { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 12px; }
.ask { border: 1px solid var(--line); border-radius: 8px; padding: 12px 14px; background: var(--panel);
  display: flex; flex-direction: column; gap: 8px; }
.ask .meta { font-size: 12px; color: var(--mute); display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.ask .meta b { color: var(--fg); font-weight: 600; }
.ask .q { font-size: 14.5px; font-weight: 600; margin: 0; line-height: 1.5; }
.say { background: var(--say); border-radius: 6px; padding: 8px 10px; font-size: 13px; }
.say span { display: block; font-size: 11.5px; color: var(--mute); }
.say b { color: var(--fg); font-weight: 600; }
.ask .dflt { font-size: 12.5px; color: var(--mute); }
.ask .go { font-size: 13px; margin-top: auto; }
.qs { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 10px; }
.qs .ask { background: var(--soft); border-color: transparent; }
.qs .ask .q { font-size: 13.5px; }
/* status pills: a dot and a word; the colour never carries the meaning alone */
.pill { display: inline-flex; align-items: center; gap: 5px; font-size: 11.5px; line-height: 18px; padding: 0 8px;
  border-radius: 999px; border: 1px solid var(--line); color: var(--fg); white-space: nowrap; background: var(--panel); }
.pill::before { content: ""; width: 7px; height: 7px; border-radius: 50%; background: var(--dot, var(--s-stop)); }
.pill.run { --dot: var(--s-run); } .pill.lead { --dot: var(--s-lead); }
.pill.owner { --dot: var(--s-owner); background: var(--owner-wash); border-color: var(--s-owner); }
.pill.stop { --dot: var(--s-stop); } .pill.queue { --dot: var(--s-queue); color: var(--mute); }
.pill.end { --dot: var(--s-end); color: var(--mute); }
.pill.review { --dot: var(--s-lead); } .pill.blocked { --dot: var(--s-owner); } .pill.queued { --dot: var(--s-queue); }
.pill.running { --dot: var(--s-run); } .pill.done { --dot: var(--s-end); color: var(--mute); }
.keys { display: flex; gap: 8px; flex-wrap: wrap; margin: 0 0 10px; }
/* pipeline board */
.board { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 10px; align-items: start; }
.lane { background: var(--soft); border-radius: 8px; padding: 10px; min-width: 0; }
.lane > header { display: flex; justify-content: space-between; align-items: baseline; margin: 0 2px 8px;
  font-size: 13px; font-weight: 650; }
.lane > header .n { font-weight: 500; color: var(--mute); font-variant-numeric: tabular-nums; }
.lane .empty { font-size: 12px; color: var(--mute); padding: 4px 2px; }
.chips { display: flex; flex-direction: column; gap: 6px; }
a.chip { display: block; background: var(--panel); border: 1px solid var(--line); border-radius: 6px; padding: 7px 9px;
  color: var(--fg); } a.chip:hover { text-decoration: none; border-color: var(--accent); }
.chip .top2 { display: flex; justify-content: space-between; align-items: center; gap: 6px; }
.chip .id { font-size: 11.5px; color: var(--mute); font-variant-numeric: tabular-nums; }
.chip .nm { font-size: 12.5px; line-height: 1.45; margin-top: 3px; display: -webkit-box; -webkit-line-clamp: 2;
  -webkit-box-orient: vertical; overflow: hidden; }
.lane details { background: none; border: 0; margin: 8px 0 0; }
.lane details > summary { padding: 4px 2px; color: var(--mute); font-size: 12px; }
.lane details .chips { margin-top: 4px; }
/* charts (HTML columns, one scale per chart) */
.charts { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; }
.cpanel { border: 1px solid var(--line); border-radius: 8px; padding: 14px 16px 6px; min-width: 0; }
.cpanel h3 { margin: 0 0 2px; } .cpanel .sub { font-size: 12px; color: var(--mute); margin: 0 0 8px; }
.legend { display: flex; flex-wrap: wrap; gap: 4px 14px; font-size: 12px; color: var(--mute); margin: 4px 0 6px; }
.legend i { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 6px; vertical-align: -1px; }
.chart { position: relative; height: 200px; margin: 18px 0 6px 28px; }
.chart .gl { position: absolute; left: 0; right: 0; border-top: 1px solid var(--grid); }
.chart .gl.base { border-top-color: var(--axis); }
.chart .gl span { position: absolute; left: -28px; top: -8px; width: 22px; text-align: right; font-size: 11px;
  color: var(--mute); font-variant-numeric: tabular-nums; }
.chart .cols { position: absolute; inset: 0; display: flex; }
.chart .col { flex: 1; position: relative; display: flex; justify-content: center; align-items: flex-end; gap: 4px; }
.chart .x { position: absolute; top: 100%; left: 0; right: 0; text-align: center; font-size: 11px; color: var(--mute);
  padding-top: 4px; line-height: 1.3; font-variant-numeric: tabular-nums; }
.chart .x b { color: var(--fg); font-weight: 600; }
.chart .bar { position: relative; width: min(24px, 34%); display: flex; flex-direction: column-reverse; gap: 2px; }
.chart .seg { display: block; width: 100%; border-radius: 0; outline: none; }
.chart .bar > .seg:last-child { border-radius: 4px 4px 0 0; }
.chart .seg:hover, .chart .seg:focus { filter: brightness(1.12); }
.chart .v { position: absolute; bottom: 100%; left: 50%; transform: translateX(-50%); font-size: 11px;
  color: var(--fg); padding-bottom: 2px; font-variant-numeric: tabular-nums; white-space: nowrap; }
.chart .v.z { color: var(--mute); }
.chart-gap { height: 30px; }
.k1 { background: var(--k1); } .k2 { background: var(--k2); } .k3 { background: var(--k3); }
.k4 { background: var(--k4); } .k5 { background: var(--k5); }
#tip { position: fixed; z-index: 9; pointer-events: none; background: var(--fg); color: var(--bg); font-size: 12px;
  padding: 5px 8px; border-radius: 5px; display: none; white-space: nowrap; }
/* topics grid */
.search { display: flex; gap: 10px; align-items: center; margin: 0 0 10px; flex-wrap: wrap; }
.search input { font: inherit; font-size: 13px; padding: 6px 10px; border: 1px solid var(--line); border-radius: 6px;
  background: var(--panel); color: var(--fg); width: min(360px, 100%); }
.search .cnt { font-size: 12px; color: var(--mute); }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 10px; }
a.tcard { display: flex; flex-direction: column; gap: 4px; border: 1px solid var(--line); border-radius: 8px;
  padding: 10px 12px; color: var(--fg); background: var(--panel); }
a.tcard:hover { text-decoration: none; border-color: var(--accent); }
.tcard .meta { display: flex; justify-content: space-between; font-size: 11.5px; color: var(--mute);
  font-variant-numeric: tabular-nums; }
.tcard .nm { font-size: 13px; line-height: 1.45; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
  overflow: hidden; }
.tcard .ft { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; font-size: 11.5px; color: var(--mute);
  margin-top: auto; }
.hide { display: none !important; }
/* charter */
.rule { margin: 12px 0; } .rule b { font-size: 14px; } .rule p { margin: 2px 0 2px 28px; font-size: 13px; }
/* topic page */
.thead { display: flex; flex-direction: column; gap: 8px; margin-bottom: 18px; }
.thead h1 { font-size: 22px; margin: 0; line-height: 1.35; } .thead .idl { font-size: 13px; color: var(--mute); }
.steps { display: flex; gap: 0; flex-wrap: wrap; font-size: 12px; }
.steps span { padding: 3px 10px; border: 1px solid var(--line); margin-right: -1px; color: var(--mute); background: var(--panel); }
.steps span:first-child { border-radius: 6px 0 0 6px; } .steps span:last-child { border-radius: 0 6px 6px 0; }
.steps span.past { color: var(--fg); } .steps span.here { background: var(--accent); border-color: var(--accent); color: #fff; }
.verdict { font-size: 14px; background: var(--soft); border-radius: 8px; padding: 10px 12px; }
.tcols { display: grid; grid-template-columns: minmax(0, 1fr) 300px; gap: 18px; align-items: start; }
ol.tl { list-style: none; margin: 0; padding: 0; }
.ev { display: grid; grid-template-columns: 92px 18px minmax(0, 1fr); gap: 0 8px; }
.ev .when { font-size: 12px; color: var(--mute); text-align: right; padding-top: 2px; font-variant-numeric: tabular-nums; }
.ev .rail { position: relative; }
.ev .rail::before { content: ""; position: absolute; left: 8px; top: 0; bottom: 0; width: 2px; background: var(--line); }
.ev .rail::after { content: ""; position: absolute; left: 3px; top: 6px; width: 8px; height: 8px; border-radius: 50%;
  background: var(--panel); border: 2px solid var(--mute); }
.ev.record .rail::after { background: var(--accent); border-color: var(--accent); }
.ev .body { padding: 0 0 16px; min-width: 0; }
.ev .meta { font-size: 12px; color: var(--mute); display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
.ev h4 { margin: 2px 0; font-size: 14px; font-weight: 600; }
.ev p, .ev ul { margin: 2px 0; font-size: 13px; } .ev details { margin: 4px 0; }
.side section.blk { padding: 14px 16px; } .side ul { padding-left: 18px; margin: 4px 0; font-size: 13px; }
@media (max-width: 1100px) { .tiles { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .board { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
@media (max-width: 760px) {
  .top .in { padding: 8px 14px 0; } main.home { padding: 12px 12px 60px; }
  section.blk { padding: 14px 14px; border-radius: 8px; }
  .tiles { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; } .tile .val { font-size: 26px; }
  .board, .charts, .tcols { grid-template-columns: minmax(0, 1fr); }
  .asks, .qs, .grid { grid-template-columns: minmax(0, 1fr); }
  .ev { grid-template-columns: 70px 16px minmax(0, 1fr); }
  table.cards, table.cards tbody, table.cards tr, table.cards td { display: block; }
  table.cards tr.h { display: none; } table.cards tr { border-bottom: 1px solid var(--line); padding: 8px 0; }
  table.cards td { border: 0; padding: 1px 0; } table.cards td.date { color: var(--mute); font-size: 12px; }
  table.cards td:empty { display: none; }
}
"""

SCRIPT = """
(function () {
  var box = document.getElementById('live'), last = box.innerHTML, at = document.getElementById('at');
  function keep() {
    var open = {}; box.querySelectorAll('details[data-k]').forEach(function (d) { open[d.dataset.k] = d.open; });
    var q = document.getElementById('q'), typed = q ? q.value : '';
    return function () {
      box.querySelectorAll('details[data-k]').forEach(function (d) { if (d.dataset.k in open) d.open = open[d.dataset.k]; });
      var q2 = document.getElementById('q'); if (q2 && typed) { q2.value = typed; find(); }
    };
  }
  function tick() {
    if (document.hidden) return;
    fetch('/home/state').then(function (r) { if (!r.ok) throw r; return r.json(); }).then(function (s) {
      at.textContent = s.at; at.className = '';
      if (s.html !== last) { var back = keep(); last = s.html; box.innerHTML = s.html; back(); }
    }).catch(function () {
      at.className = 'warn';
      if (at.textContent.indexOf('连不上') < 0) at.textContent += '（连不上服务，下面是这个时间的内容）';
    });
  }
  function find() {
    var q = document.getElementById('q'); if (!q) return;
    var words = q.value.toLowerCase().split(/\\s+/).filter(Boolean), shown = 0, all = 0;
    document.querySelectorAll('a.tcard').forEach(function (c) {
      var hay = (c.getAttribute('data-q') || '').toLowerCase(), ok = words.every(function (w) { return hay.indexOf(w) >= 0; });
      c.classList.toggle('hide', !ok); all++; if (ok) shown++;
    });
    var more = document.getElementById('more'); if (more && words.length) more.open = true;
    var cnt = document.getElementById('cnt'); if (cnt) cnt.textContent = words.length ? ('找到 ' + shown + ' / ' + all + ' 张') : '';
  }
  document.addEventListener('input', function (e) { if (e.target && e.target.id === 'q') find(); });
  var tip = document.createElement('div'); tip.id = 'tip'; document.body.appendChild(tip);
  function show(e) {
    var t = e.target.closest && e.target.closest('[data-tip]'); if (!t) return;
    tip.textContent = t.getAttribute('data-tip'); tip.style.display = 'block';
    var r = t.getBoundingClientRect(), w = tip.offsetWidth;
    tip.style.left = Math.max(6, Math.min(window.innerWidth - w - 6, r.left + r.width / 2 - w / 2)) + 'px';
    tip.style.top = Math.max(6, r.top - tip.offsetHeight - 8) + 'px';
  }
  function hide(e) { if (e.target.closest && e.target.closest('[data-tip]')) tip.style.display = 'none'; }
  document.addEventListener('pointerover', show); document.addEventListener('focusin', show);
  document.addEventListener('pointerout', hide); document.addEventListener('focusout', hide);
  if (box.dataset.live) { setInterval(tick, 60000); document.addEventListener('visibilitychange', tick); }
})();
"""


def esc(x: Any) -> str:
    return html.escape(str(x), quote=True)


def a(url: str, text: str) -> str:
    """A link; anything that is not a web or local address comes out as plain text."""
    if not re.match(r"^(https?://|/|#)", url):
        return esc(text)
    blank = ' target="_blank" rel="noopener"' if url.startswith("http") else ""
    return f'<a href="{esc(url)}"{blank}>{esc(text)}</a>'


@dataclass
class Links:
    """Where a link goes. ``base`` is '' on the server and the server's address in the static copy."""

    base: str = ""
    tests: FrozenSet[str] = frozenset()  # test pages of the research browser that exist
    reports: Sequence[str] = field(default_factory=tuple)  # newest first

    def topic(self, card: str, family: bool = False) -> str:
        return f"{self.base}/topic/{card}" + ("/family" if family else "")

    def repo(self, path: str) -> str:
        if path.endswith(".html"):
            return f"{self.base}/repo/{quote(path)}"
        return f"{GITHUB}/blob/main/{quote(path)}"

    def pr(self, n: int) -> str:
        return f"{GITHUB}/pull/{n}"

    def test(self, row: pipeline.Row) -> str:
        for t in reversed(row.trials):
            for kind in ("screen", "condition"):
                name = f"{kind}__{t.signal_id}.html"
                if name in self.tests:
                    return f"{self.base}/research_browser/tests/{name}"
        return ""

    def report(self, row: pipeline.Row) -> str:
        page = self.test(row) if row.stage not in ("idea", "eda", "precheck") else ""
        return page or (self.repo(row.report) if row.report else "")


def _table(head: Sequence[str], rows: Sequence[Sequence[str]], nums: int = 99) -> str:
    """Cells are HTML already. Columns from ``nums`` on are numbers."""

    def line(cells: Sequence[str], tag: str) -> str:
        return "".join(
            f"<{tag} class=n>{c}</{tag}>" if n >= nums else f"<{tag}>{c}</{tag}>"
            for n, c in enumerate(cells)
        )

    body = "".join(f"<tr>{line(r, 'td')}</tr>" for r in rows)
    return f'<div class="scroll"><table><tr>{line(head, "th")}</tr>{body}</table></div>'


def _read(how: str, means: str) -> str:
    """The two lines under every chart and table (charter OP-8): how to read it, and what it says. Both are HTML."""
    return f'<p class="read"><b>怎么看：</b>{how}<br><b>说明什么：</b>{means}</p>'


def _fold(key: str, title: str, body: str, open_: bool = False) -> str:
    return (
        f'<details data-k="{esc(key)}"{" open" if open_ else ""}><summary>{title}</summary>'
        f'<div class="body">{body}</div></details>'
    )


# ---------------------------------------------------------------------------- sections
def _off_ledger(v: "state.View") -> str:
    """Runs the ledgers do not hold: the ones only a card records (counted in the tables). Runs entered late (G200) are in
    the ledgers and counted as ledger rows, on the day they ran."""
    parts = []
    if v.card_runs:
        each = "；".join(
            f"{t.card} {t.date[5:]} {'失败' if t.verdict == 'FAIL' else '通过'}"
            for t in sorted(v.card_runs, key=lambda t: t.date)
        )
        parts.append(f"表里算上了 {len(v.card_runs)} 次只记在卡片上、账本里没有的试验（研究文件夹里的一次性检验）：{each}。")
    return "".join(parts)


def waits(rows: Sequence[pipeline.Row]) -> List[pipeline.Row]:
    return [r for r in rows if "等主管决定" in r.verdict]


def _tile(label: str, value: str, note: str, hot: bool = False) -> str:
    return (
        f'<div class="tile{" hot" if hot else ""}"><div class="tlab">{label}</div>'
        f'<div class="val">{value}</div><div class="note">{note}</div></div>'
    )


def _now(v: state.View, links: Links) -> str:
    """The first row: five numbers, each with its label and one line under it."""
    active = v.bucket("active")
    lead, unrun = waits(active), [r for r in active if "没跑" in r.verdict]
    passed = [r for r in v.rows if any(t.verdict == "PASS" for t in r.trials)]
    trials = sum(len(r.trials) for r in v.rows)
    week, led = v.pr_weeks[0], v.ledger_weeks[0]
    done = sum(week[k] for k in effort.KINDS[:4])
    share = f"（已分类的 {week['research'] / done:.0%}）" if done else ""
    cap = v.budget["cap"]
    limit = f"本周上限 {cap} 次" if cap is not None else f"本周上限不知道（{esc(v.budget['why'])}）"
    asks = v.queue.waiting_on_owner if v.queue else []
    open_q = sum(
        q.get("status") == "open" for q in (v.zh.get("questions") or {}).values()
    )
    if not v.queue:
        ask_val, ask_note = "—", "主管的队列还没接上，不知道有几件"
    elif asks:
        first = min(x.since for x in asks)
        ask_val = str(len(asks))
        ask_note = f"最久的从 {first:%m-%d} 起等了 {(v.now.date() - first).days} 天"
    else:
        ask_val, ask_note = "0", "现在没有等你决定的事"
    tiles = [
        _tile(
            "推进中的卡",
            str(len(active)),
            f"{len(lead)} 张报告写完，等主管决定；{len(unrun)} 张计划写好，还没跑；"
            f"其余 {len(active) - len(lead) - len(unrun)} 张在按主管的决定改，或者正在做",
        ),
        _tile(
            "通过过试验的卡",
            str(len(passed)),
            f"全部卡一共记了 {trials} 次试验；"
            + (
                "、".join(
                    f"{a(links.topic(r.id), r.id)} 现在是“{esc(r.verdict)}”"
                    for r in passed
                )
                or "还没有"
            )
            + "",
        ),
        _tile(
            f"本周试验（{week['week']:%m-%d} 起）",
            str(led["trials"]) + (f"<small>/ {cap}</small>" if cap is not None else ""),
            f"预测性查看 {led['looks']} 次；{limit}",
        ),
        _tile(
            "本周合并的 PR",
            str(week["total"]),
            f"研究产出 {week['research']} 个{share}，流程与规则 {week['process']} 个，"
            f"数据 {week['data']} 个，工具 {week['tooling']} 个"
            + (f"，未分类 {week['unclassified']} 个" if week["unclassified"] else ""),
        ),
        _tile(
            "等你决定",
            ask_val,
            ask_note + (f"；方法章程另有 {open_q} 个问题没定" if open_q else ""),
            hot=bool(asks),
        ),
    ]
    return '<div class="tiles">' + "".join(tiles) + "</div>"


def _no_queue(v: state.View) -> str:
    if v.queue_problem == "missing":
        return '<p class="warn">没有队列文件。主管的工具还没有接上，这里要等它写出第一份文件才有内容。</p>'
    return f'<p class="warn">队列文件读不出来：{esc(v.queue_problem)}</p>'


def _old(v: state.View) -> str:
    if v.queue and v.now - v.queue.updated_at > state.QUEUE_OLD:
        return f'<p class="warn">队列文件是 {v.queue.updated_at.astimezone(state.SGT):%m-%d %H:%M} 写的，已经超过一天，可能不是现在的情况。</p>'
    return ""


CARD_ID = re.compile(r"IDEA-\d{3}")


def ordered_asks(v: state.View) -> List[bridge.Ask]:
    """Most useful first: the lead's rank where it gave one, then the longest waiting."""
    if not v.queue:
        return []
    return sorted(
        v.queue.waiting_on_owner,
        key=lambda x: (x.rank is None, x.rank or 0, x.since, x.id),
    )


def owner_cards(v: state.View) -> FrozenSet[str]:
    """Cards an open question for the owner names."""
    return frozenset(
        c
        for x in ordered_asks(v)
        for c in CARD_ID.findall(
            " ".join(filter(None, (x.question, x.reply, x.default, x.link)))
        )
    )


def _ask_card(x: bridge.Ask, v: state.View) -> str:
    days = (v.now.date() - x.since).days
    say = (
        f'<div class="say"><span>建议回复（主管的建议，照说即可）</span><b>“{esc(x.reply)}”</b></div>'
        if x.reply
        else ""
    )
    return (
        f'<article class="ask"><div class="meta"><b>{esc(x.id)}</b>'
        f"<span>从 {x.since:%m-%d} 开始等，已 {days} 天</span></div>"
        f'<p class="q">{esc(x.question)}</p>{say}'
        f'<div class="dflt">不回复会怎样：{esc(x.default or "一直等你")}</div>'
        + (f'<div class="go">{a(x.link, "看材料 →")}</div>' if x.link else "")
        + "</article>"
    )


def _ask(v: state.View) -> str:
    if v.queue:
        asks = ordered_asks(v)
        top = _old(v) + (
            '<div class="asks" data-drawn>'
            + "".join(_ask_card(x, v) for x in asks)
            + "</div>"
            + _read(
                "每张卡是一件等你回复的事，排在前面的更要紧（主管排的先后，没排的按等得久的在前）；"
                "蓝底的是主管建议的回复，照着说一句就行；“不回复会怎样”写了到时候默认怎么做，“看材料”是它的出处。",
                f"现在有 {len(asks)} 件，最久的从 {min(x.since for x in asks):%m-%d} 起等了 "
                f"{(v.now.date() - min(x.since for x in asks)).days} 天。",
            )
            if asks
            else "<p>现在没有等你决定的事。</p>"
        )
    else:
        top = _no_queue(v)
    qs = v.zh.get("questions") or {}
    open_q = [(k, q) for k, q in qs.items() if q.get("status") == "open"]
    settled = [(k, q) for k, q in qs.items() if q.get("status") != "open"]
    body = (
        '<div class="qs" data-drawn>'
        + "".join(
            f'<article class="ask"><div class="meta"><b>{esc(k)}</b><span>方法章程</span></div>'
            f'<p class="q">{esc(q["question"])}</p>'
            f'<div class="dflt">现在怎么做：{esc(q.get("today", ""))}</div></article>'
            for k, q in open_q
        )
        + "</div>"
    )
    if settled:
        body += (
            '<p class="mute small">已经定了的：'
            + "；".join(
                f"{esc(k)} {esc(q['question'])}→ {esc(q.get('decision', ''))}"
                for k, q in settled
            )
            + "</p>"
        )
    return (
        top
        + f"<h3>方法章程里还没定的 {len(open_q)} 个问题</h3>"
        + '<p class="mute small">定下来之前，按“现在怎么做”那一行执行。</p>'
        + body
        + _read(
            "每张卡一个问题；“现在怎么做”一行，是你还没回答时团队照着执行的做法；答了才会改。",
            f"方法章程里有 {len(open_q)} 个问题还没定，另有 {len(settled)} 个已经定了。",
        )
    )


def _old_rule(row: pipeline.Row) -> str:
    """DX165: a reason that quotes the abolished pass-chance line is marked as history, with today's state beside it."""
    tag = (
        f'<span class="tag" title="{esc(row.rule_why)}">历史</span>'
        if row.rule_why
        else '<span class="tag">历史</span>'
    )
    if row.old_rule == "stopped":
        return f"{tag} 曾因事前通过率被停，该规则已于 {pipeline.CHANCE_ABOLISHED} 取消（DX165）。当时的记录："
    if row.old_rule == "mentions":
        return f"{tag} 下面提到的事前通过率线已于 {pipeline.CHANCE_ABOLISHED} 取消（DX165），只是当时的记录："
    return ""


def _missing(row: pipeline.Row) -> str:
    """What the card still lacks, from its own last ``blocked by:`` line."""
    if not row.blocked:
        return ""
    return f'<br><span class="mute small">还缺：{esc(row.blocked)} <span class="tag">原文</span></span>'


def _why(row: pipeline.Row) -> str:
    if row.reason_zh:
        return _old_rule(row) + esc(row.reason_zh) + _missing(row)
    if not row.reason:
        return _missing(row)
    short = pipeline.plain(pipeline.strip_chance(row.reason))
    tag = "" if re.search(r"[\u4e00-\u9fff]", short) else ' <span class="tag">原文</span>'
    return _old_rule(row) + esc(short) + tag + _missing(row)


def _card_means(name: str, all_rows: Sequence[pipeline.Row], shown: int) -> str:
    n = len(all_rows)
    verdicts = [r.verdict for r in all_rows]
    if name == "active":
        waits_ = sum("等主管决定" in x for x in verdicts)
        unrun = sum("没跑" in x for x in verdicts)
        return f"{n} 张里，{waits_} 张报告写完在等主管决定，{unrun} 张计划写好还没跑，其余在按决定改或正在做。"
    if name == "queued":
        return f"{n} 张已经能检验，还没有人开始；它们是下一批研究的来源。"
    if name == "done":
        failed = sum(x.startswith("试验") for x in verdicts)
        closed = sum(x in ("已关闭", "初筛时关闭") for x in verdicts)
        passed = [r.id for r in all_rows if any(t.verdict == "PASS" for t in r.trials)]
        later = (
            f"通过过试验的有 {len(passed)} 张也在这里（{'、'.join(passed)}），通过之后被审查或评审挡下了；其余通过的在“推进中”或“暂缓”。"
            if passed
            else "通过过试验的不在这里，它们在“推进中”或“暂缓”。"
        )
        return f"{n} 张里，{failed} 张是试验没过，{closed} 张是探索后或初筛时关闭；{later}"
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
) -> str:
    out = [
        '<table class="cards"><tr class="h"><th>卡</th><th>走到哪一步</th>'
        + ("<th>为什么在这里</th>" if why else "")
        + "<th>最近</th><th>报告</th></tr>"
    ]
    for r in rows:
        url = links.report(r)
        out.append(
            f"<tr><td>{a(links.topic(r.id), r.id)}<br>{esc(r.zh or r.slug)}</td>"
            f"<td><b>{esc(r.verdict)}</b><br><span class='mute small'>{pipeline.STAGE_ZH[r.stage]}</span></td>"
            + (f"<td>{_why(r)}</td>" if why else "")
            + f'<td class="nw date">{esc(r.date[5:] if r.date[:4] == "2026" else r.date)}</td>'
            f'<td class="nw">{a(url, "看报告") if url else ""}</td></tr>'
        )
    means = (
        f"这 {len(rows)} 张是更早的，读法同上。"
        if rest
        else _card_means(name, all_rows or rows, len(rows))
    )
    return (
        "".join(out)
        + "</table>"
        + _read(
            "每行一张卡：第二列是它走到的最远一步和现在的结论，第三列是原因（引自记录，“原文”表示还没有中文），" "点卡号看它的全部往来。",
            means,
        )
    )


def _lists(v: state.View, links: Links) -> str:
    out = [f"<p>一共 {len(v.rows)} 张卡。点卡号看它的来龙去脉。</p>"]
    for name in ("active", "queued", "done", "held", "method"):
        rows = v.bucket(name)
        head = (
            f"<h3>{pipeline.LIST_ZH[name]}（{len(rows)}）</h3>"
            f'<p class="mute small">{BUCKET_NOTE[name]}</p>'
        )
        if not rows:
            out.append(head + "<p>没有。</p>")
        elif name in ("held", "method"):
            out.append(
                head
                + _fold(name, f"展开 {len(rows)} 张", _card_rows(rows, links, name=name))
            )
        else:
            out.append(head + _card_rows(rows[:SHOWN], links, name=name, all_rows=rows))
            if len(rows) > SHOWN:
                rest = rows[SHOWN:]
                out.append(
                    _fold(
                        name,
                        f"更早的 {len(rest)} 张",
                        _card_rows(rest, links, name=name, rest=True),
                    )
                )
    return "".join(out)


LANES = (
    ("想法", ("idea",)),
    ("探索分析", ("eda",)),
    ("筛选", ("precheck", "screen")),
    ("评审", ("adversarial", "review")),
    ("策略池", ("pool",)),
)
STATE_ZH = {
    "owner": "等你决定",
    "lead": "等主管决定",
    "run": "在做",
    "stop": "停住",
    "queue": "排队",
    "end": "已结束",
}


def card_state(r: pipeline.Row, owners: FrozenSet[str] = frozenset()) -> str:
    """One of STATE_ZH's keys: where the card stands, for the pill."""
    if r.bucket == "done":
        return "end"
    if r.id in owners:
        return "owner"
    if "等主管决定" in r.verdict:
        return "lead"
    if r.bucket == "active":
        return "run"
    if r.bucket == "queued":
        return "queue"
    return "stop"


def _pill(key: str, text: str = "") -> str:
    return f'<span class="pill {key}">{esc(text or STATE_ZH[key])}</span>'


def _chip(r: pipeline.Row, links: Links, owners: FrozenSet[str]) -> str:
    st = card_state(r, owners)
    return (
        f'<a class="chip" href="{esc(links.topic(r.id))}" title="{esc(r.zh or r.slug)} · {esc(r.verdict)}">'
        f'<div class="top2"><span class="id">{r.id}</span>{_pill(st)}</div>'
        f'<div class="nm">{esc(r.zh or r.slug)}</div></a>'
    )


def _board(v: state.View, links: Links) -> str:
    owners = owner_cards(v)
    live = [r for r in v.rows if r.bucket not in ("method", "done")]
    states = [card_state(r, owners) for r in live]
    lanes = []
    for name, stages in LANES:
        here = [r for r in live if r.stage in stages]
        ended = [r for r in v.rows if r.bucket == "done" and r.stage in stages]
        here.sort(key=lambda r: (list(STATE_ZH).index(card_state(r, owners)), r.id))
        moving = [r for r in here if card_state(r, owners) != "stop"]
        stopped = [r for r in here if card_state(r, owners) == "stop"]
        chips = (
            "".join(_chip(r, links, owners) for r in moving)
            or '<div class="empty">没有在动的卡</div>'
        )
        fold = "".join(
            f'<details data-k="lane-{stages[0]}-{key}"><summary>{label} {len(rs)} 张</summary>'
            f'<div class="chips">{"".join(_chip(r, links, owners) for r in rs)}</div></details>'
            for key, label, rs in (("stop", "停住的", stopped), ("end", "已结束的", ended))
            if rs
        )
        lanes.append(
            f'<section class="lane"><header><span>{name}</span><span class="n">{len(here)}</span></header>'
            f'<div class="chips">{chips}</div>{fold}</section>'
        )
    keys = '<div class="keys">' + "".join(_pill(k) for k in STATE_ZH) + "</div>"
    count = {k: states.count(k) for k in STATE_ZH}
    methods = sum(r.bucket == "method" for r in v.rows)
    ended_n = sum(r.bucket == "done" for r in v.rows)
    return (
        keys
        + '<div class="board" data-drawn>'
        + "".join(lanes)
        + "</div>"
        + _read(
            "每一列是一个阶段，卡片放在它走到的最远一步（筛选含预检，评审含对抗性审查）；小标签是它现在的状态，"
            "等你决定的排在最上面；列头的数字是这一列还没结束的卡（含停住的），停住的和已结束的折在列底。点卡片看它的全部往来。",
            f"{len(live)} 张卡还在管线里：{count['owner']} 张等你决定，{count['lead']} 张等主管决定，"
            f"{count['run']} 张在做，{count['stop']} 张停住（缺数据、缺工具或在等一个决定），{count['queue']} 张排队；"
            f"另有 {ended_n} 张已结束，{methods} 张方法卡不走管线。",
        )
        + _fold("pipe-lists", "按状态的完整清单（每张卡的原因和日期）", _lists(v, links))
        + _fold("pipe-stages", "表 4　卡片走到了哪一步", _stages(v))
        + _fold("pipe-pool", f"表 2　策略池（{len(v.pool)} 个）", _pool(v))
    )


def _stages(v: state.View) -> str:
    by_stage = {s_: sum(r.stage == s_ for r in v.rows) for s_ in pipeline.STAGES}
    methods = sum(r.stage == "idea" and r.bucket == "method" for r in v.rows)
    return _table(
        ["走到的最远一步", "卡数"],
        [[pipeline.STAGE_ZH[s], str(by_stage[s])] for s in pipeline.STAGES],
        1,
    ) + _read(
        "每行是一个阶段，数的是走到这一步、没有更远的卡；“正式评审”为 0 是因为评审过的都已登记进策略池。",
        f"{by_stage['idea']} 张卡还停在想法，其中 {methods} 张是方法卡、不会往下走，真正还没开始的是 {by_stage['idea'] - methods} 张；"
        f"{by_stage['eda']} 张做到了探索分析，"
        f"{by_stage['screen']} 张做到了筛选，进到策略池的只有 {by_stage['pool']} 张。",
    )


def _pool(v: state.View) -> str:
    if not v.pool:
        return "<p>策略池是空的。</p>"
    return _table(
        ["策略", "状态", "评审结论"],
        [
            [
                esc(r["strategy_id"]),
                esc(pipeline.POOL_ZH.get(r["state"], r["state"])),
                esc(pipeline.REVIEW_ZH.get(r["verdict"], r["verdict"] or "—")),
            ]
            for r in v.pool
        ],
    ) + _read(
        "每行一个登记过的策略；状态是它在生命周期里的位置，评审结论来自它最后一次评审。",
        f"策略池里 {len(v.pool)} 个："
        + "、".join(
            f"{sum(r['state'] == k for r in v.pool)} 个{zh}"
            for k, zh in pipeline.POOL_ZH.items()
        )
        + "。",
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
    led_rows = list(reversed(v.ledger_weeks))
    t_all = sum(w["trials"] for w in v.ledger_weeks)
    p_all = sum(w["passes"] for w in v.ledger_weeks)
    l_all = sum(w["looks"] for w in v.ledger_weeks)
    busiest = max(v.ledger_weeks, key=lambda w: w["trials"] + w["looks"])
    led = _table(
        ["周一是", "试验", "其中通过", "预测性查看"],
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
    hub_n = sum(p.at.date() >= first for p in v.prs) - git_n
    gh_note = (
        f"合并记录 {git_n} 个，加上 GitHub 的列表补上 {hub_n} 个（它们没有自己的合并提交，是随别的 PR 进了主分支）。"
        if not v.github_problem
        else f"GitHub 的列表没读到（{esc(v.github_problem)}），所以只数了合并记录里的 {git_n} 个，"
        "随别的 PR 进主分支的 PR 没算进来，数会偏少。"
    )
    fig1 = (
        f"这六周合并了 {total_} 个 PR（已分类 {classified} 个）。宽口径的研究产出 {done_['research']} 个，占已分类的"
        f" {done_['research'] / max(classified, 1):.0%}；严格口径只有 {strict_} 个，占 {strict_ / max(classified, 1):.0%}。"
        f"其余：流程与规则 {done_['process']} 个，数据 {done_['data']} 个，工具 {done_['tooling']} 个。"
        "PR 的个数不等于花的时间。"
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
            "每组两根柱是一周（周一起算，最右是本周）：蓝色是试验，即新设定的第一次运行，重跑不算；绿色是探索分析里计数的预测性查看。"
            "两种柱用同一个刻度，柱顶是次数，指上去看那一周的数。",
            f"六周里试验 {t_all} 次，通过 {p_all} 次，预测性查看 {l_all} 次；最忙的是 {busiest['week']:%m-%d} 那一周"
            f"（试验 {busiest['trials']} 次，查看 {busiest['looks']} 次）。{budget}",
        )
        + _fold(
            "led-table",
            "表 1　图 1 的数字",
            f'<p class="mute small">{_off_ledger(v) or "表里的试验都来自账本。"}</p>'
            + led
            + _read(
                "每行一周：试验是新设定的第一次运行，其中通过的单列，预测性查看是探索分析里计数的那种检验。",
                f"六周里试验 {t_all} 次，通过 {p_all} 次，预测性查看 {l_all} 次。{budget}",
            ),
        )
        + "</div>"
    )
    right = (
        '<div class="cpanel"><h3>图 2　每周合并的 PR，按类别</h3>'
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
            "每根柱是一周合并的 PR（最右是本周），柱顶是总数，颜色是类别，从下往上依次是研究产出、流程与规则、数据、工具、未分类；"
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
        + _fold("pr-detail", "研究占比的两个口径，和逐个 PR", _pr_detail(v, links))
    )


def _pr_detail(v: state.View, links: Links) -> str:
    weeks = v.pr_weeks
    first = weeks[-1]["week"]
    done_ = {k: sum(w[k] for w in weeks) for k in effort.KINDS}
    classified = sum(done_.values()) - done_["unclassified"]
    strict_ = sum(w["strict"] for w in weeks)
    inside = [p for p in v.prs if p.at.date() >= first]
    unknown = [p for p in inside if p.kind == "unclassified"]
    listed = "".join(
        f"<li>{a(links.pr(p.pr), f'PR {p.pr}')} {p.at:%m-%d} {esc(p.title)}</li>"
        for p in unknown
    )
    every = "".join(
        f"<h4>{effort.KIND_ZH[k]}</h4><ul class=small>"
        + "".join(
            f"<li>{a(links.pr(p.pr), f'PR {p.pr}')} {p.at:%m-%d} {esc(p.title)} <span class=mute>（{esc(p.why)}）</span></li>"
            for p in inside
            if p.kind == k and p.at.date() >= weeks[0]["week"]
        )
        + "</ul>"
        for k in effort.KINDS
        if weeks[0][k]
    )
    shares = _table(
        ["口径", "六周里的 PR", "占已分类的", "算进来的是"],
        [
            [
                "宽口径：研究产出",
                str(done_["research"]),
                f"{done_['research'] / max(classified, 1):.0%}",
                "标题和改动的文件都指向研究",
            ],
            [
                "严格口径",
                str(strict_),
                f"{strict_ / max(classified, 1):.0%}",
                "新写了卡片、探索分析、试验或评审",
            ],
        ],
        1,
    )
    not_strict = [p for p in inside if p.kind == "research" and not p.strict]
    outside = (
        "".join(
            f"<h4>{esc(effort.STRICT_OUT_ZH[k])}（{len(g)} 个）</h4><ul class=small>"
            + "".join(
                f"<li>{a(links.pr(p.pr), f'PR {p.pr}')} {p.at:%m-%d} {esc(p.title)}</li>"
                for p in g
            )
            + "</ul>"
            for k in ("title", "files")
            for g in [[p for p in not_strict if p.strict_out == k]]
            if g
        )
        or "<p>没有。</p>"
    )
    out = [
        "<h4>两个占比，并排</h4>",
        shares,
        _read(
            "宽口径看标题和文件指向哪一类；严格口径只数做出了卡片、探索分析、试验或评审的 PR。两个口径用的是同一批 PR。",
            f"同样的 {classified} 个已分类 PR，宽口径说研究占 {done_['research'] / max(classified, 1):.0%}，"
            f"严格口径说 {strict_ / max(classified, 1):.0%}。严格口径是下限：有些没算进去的 PR 也是真研究，"
            "比如没有卡片的研究、结题书。",
        ),
        _fold("pr-strict-rule", "严格口径怎么算", f"<p>{effort.STRICT_RULE_ZH}</p>"),
        _fold("pr-strict-out", f"宽口径算研究、严格口径不算的 {len(not_strict)} 个", outside),
        _fold("pr-rule", "怎么分的类", f"<p>{effort.RULE_ZH}</p>"),
        _fold("pr-list", f"本周 {weeks[0]['total']} 个 PR 逐个看", every or "<p>没有。</p>"),
    ]
    out.append(
        f"<p>六周里没能分类的 {len(unknown)} 个：</p><ul class=small>{listed}</ul>"
        if unknown
        else "<p>六周里的 PR 都分了类。</p>"
    )
    return "".join(out)


def _themes(v: state.View, links: Links) -> str:
    def row(t: Dict) -> List[str]:
        n = t["lists"]
        cards = "、".join(a(links.topic(c), c[5:]) for c in t["cards"]) or "—"
        return [
            esc(t["theme"]),
            "开着" if t["open"] else "已关",
            cards,
            str(n["active"]),
            str(n["done"]),
            str(t["trials"]),
            esc(t["moved"][5:]) or "—",
        ]

    head = ["主题", "状态", "卡片（IDEA-）", "推进中", "已完成", "试验", "最近"]
    live = [t for t in v.themes if t["open"]]
    shut = [t for t in v.themes if not t["open"]]
    loose = sum(not r.theme for r in v.rows if r.bucket != "method")
    how = "每行一个研究主题；后四列是它的卡片里推进中、已完成的张数、一共用了几次试验，和最近一次有动静的日期。"
    no_trial = sum(t["trials"] == 0 for t in live)
    return (
        _table(head, [row(t) for t in live], 3)
        + _read(
            how,
            f"{len(live)} 个主题开着，{no_trial} 个到现在一次试验也没有用；卡片多半停在探索分析。",
        )
        + _fold(
            "themes",
            f"已关的 {len(shut)} 个主题",
            _table(head, [row(t) for t in shut], 3)
            + _read(how, f"这 {len(shut)} 个主题已经关闭，不再有新的动作。"),
        )
        + f'<p class="mute small">另有 {loose} 张卡没有归入主题（方法卡不算）。</p>'
    )


def _team(v: state.View, links: Links) -> str:
    if not v.queue:
        return _no_queue(v)
    order = {s: n for n, s in enumerate(STATUS_ZH)}
    goals = sorted(v.queue.goals, key=lambda g: (order[g.status], g.id))

    def table(rows: Sequence[bridge.Goal]) -> str:
        blocked = sum(g.status == "blocked" for g in rows)
        kinds = "、".join(
            f"{effort.KIND_ZH[k]} {sum(g.kind == k for g in rows)} 个"
            for k in effort.KINDS[:4]
            if any(g.kind == k for g in rows)
        )
        return _table(
            ["目标", "谁", "状态", "做什么", "类别", "PR"],
            [
                [
                    f"<b>{esc(g.id)}</b>",
                    esc(g.who or "还没派"),
                    _pill(g.status, STATUS_ZH[g.status]),
                    esc(g.line) + "".join(" " + a(links.topic(c), c) for c in g.cards),
                    effort.KIND_ZH[g.kind],
                    a(links.pr(g.pr), str(g.pr)) if g.pr else "",
                ]
                for g in rows
            ],
        ) + _read(
            "每行一个目标：谁在做、现在的状态（在做、等审、卡住、排队、完成）、一句话说明，卡号可以点进它的往来，PR 可以点开。",
            f"这 {len(rows)} 个目标里 {blocked} 个卡住；按类别：{kinds or '—'}。",
        )

    now = [g for g in goals if g.status in ("running", "review", "blocked")]
    later = [g for g in goals if g.status == "queued"]
    past = [g for g in goals if g.status == "done"]
    out = _old(v) + (table(now) if now else "<p>现在没有人在做事。</p>")
    out += _fold("team-q", f"排队的 {len(later)} 个", table(later)) if later else ""
    out += _fold("team-d", f"做完的 {len(past)} 个", table(past)) if past else ""
    return out


def _tcard(r: pipeline.Row, links: Links, owners: FrozenSet[str]) -> str:
    st = card_state(r, owners)
    hay = " ".join((r.id, r.zh, r.slug, r.verdict, r.theme, STATE_ZH[st]))
    return (
        f'<a class="tcard" href="{esc(links.topic(r.id))}" data-q="{esc(hay)}">'
        f'<div class="meta"><span>{r.id}</span><span>{esc(r.date[5:] if r.date[:4] == "2026" else r.date)}</span></div>'
        f'<div class="nm">{esc(r.zh or r.slug)}</div>'
        f'<div class="ft">{_pill(st)}<span>{esc(r.verdict)}</span>'
        + (f'<span class="tag">{esc(r.theme)}</span>' if r.theme else "")
        + "</div></a>"
    )


def _topics(v: state.View, links: Links, live: bool = True) -> str:
    owners = owner_cards(v)
    rows = sorted(
        (r for r in v.rows if r.bucket != "method"),
        key=lambda r: (r.date, r.id),
        reverse=True,
    )
    search = (
        '<div class="search"><input id="q" type="search" placeholder="搜索：卡号、名字、主题或状态，例如 信用 或 等主管"'
        ' aria-label="搜索研究主题"><span class="cnt" id="cnt"></span></div>'
        if live
        else ""
    )
    return (
        "<p>每张卡一条线，像一封邮件的往来：最后的报告在最上面，往下是更早的试验、查看、决定和改动。"
        "从同一个想法长出来的几张卡，可以合在一起看。</p>"
        + search
        + '<div class="grid" data-drawn>'
        + "".join(_tcard(r, links, owners) for r in rows[:SHOWN])
        + "</div>"
        + f'<details id="more" data-k="topics"><summary>其余 {len(rows) - SHOWN} 张</summary>'
        f'<div class="body"><div class="grid">{"".join(_tcard(r, links, owners) for r in rows[SHOWN:])}</div></div></details>'
        + _read(
            "每格一张卡，最近有动静的在前：卡号和日期、它说的是什么、现在的状态和结论、所属主题；"
            + ("搜索框按卡号、名字、主题和状态找，空格分开的几个词要同时出现。" if live else "静态副本不能搜索。"),
            f"{len(rows)} 张卡（方法卡不算），前 {SHOWN} 张展开，其余折起来。",
        )
        + "<h3>表 3　按主题</h3>"
        + '<p class="mute small">来自各主题的 theme.yaml；“最近”是它的卡片最后一次有动静的日期。没有归入主题的卡不在表里。</p>'
        + _themes(v, links)
    )


def _rules(v: state.View, links: Links) -> str:
    return (
        "<h3>研究章程：怎么得到一个结果</h3>"
        + _research_charter(v, links)
        + "<h3>汇报章程：怎么讲一个结果</h3>"
        + _reporting_charter(v, links)
    )


def _status_zh(line: str) -> str:
    """The charter's status line in Chinese; anything else it says stays as written."""
    m = re.match(r"In force since (\d{4}-\d\d-\d\d)(?: \(([^)]*)\))?", line)
    return f"已生效，自 {m[1]} 起" + (f"（{m[2]}）" if m[2] else "") if m else line


def _check_zh(b: "state.charter.Block") -> str:
    """Whether a program checks the rule. The English file says "no check" fourteen times; P10 is about exactly that."""
    if not b.check:
        return ""
    if "no check" in b.check.lower():
        return '<br><span class="warn">没有程序检查</span>'
    return f'<br><span class="mute small">{esc(b.check)}</span>'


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

    out = [
        f'<p class="mute small">{esc(_status_zh(v.in_force))}　英文原文是准的：{a(links.repo(state.charter.CHARTER), "METHODOLOGY.md")}</p>'
    ]
    for i in [k for k in v.blocks if re.fullmatch(r"P\d+", k)]:
        e = entries.get(i) or {}
        out.append(
            f'<div class="rule"><b>{i[1:]}．{esc(e.get("text", ""))}</b>{stale(i)}'
            f'<p><span class="mute">为什么</span>　{esc(e.get("why", ""))}</p>'
            f'<p><span class="mute">案例</span>　{esc(e.get("case", ""))}</p></div>'
        )

    def source(i: str) -> str:
        b = v.blocks[i]
        op = (
            f'<br><span class="warn">还没定：{esc("、".join(b.open))}</span>'
            if b.open
            else ""
        )
        return esc(b.source or "—") + op + _check_zh(b)

    terms = [k for k in v.blocks if k.startswith("GL-")]
    out.append(
        _fold(
            "gl",
            f"名词表（{len(terms)} 个词）",
            _table(
                ["词", "意思", "例子", "出自"],
                [
                    [
                        f"<b>{esc(e.get('name', i))}</b>",
                        esc(e.get("text", "")) + stale(i),
                        esc(e.get("example", "")),
                        source(i),
                    ]
                    for i in terms
                    for e in [entries.get(i) or {}]
                ],
            )
            + _read(
                "每行一个词：它的意思、一个例子，最后一列是这个词出自哪些决定；“还没定”的词，旧做法继续有效。",
                f"章程一共定义了 {len(terms)} 个词，其中 {sum(bool(v.blocks[i].open) for i in terms)} 个还有没回答的问题。",
            ),
        )
    )
    groups: Dict[str, List[str]] = {}
    for i in v.blocks:
        if not re.fullmatch(r"P\d+", i) and not i.startswith("GL-"):
            groups.setdefault(i.rsplit("-", 1)[0], []).append(i)
    for g, ids in groups.items():
        title = state.charter.STAGE_ZH.get(g, g)
        out.append(
            _fold(
                f"st-{g}",
                f"{esc(title)}（{len(ids)} 条）",
                _table(
                    ["编号", "规则", "出自"],
                    [
                        [
                            i,
                            esc((entries.get(i) or {}).get("text", "")) + stale(i),
                            source(i),
                        ]
                        for i in ids
                    ],
                )
                + _read(
                    "每行一条规则，最后一列是它出自哪些决定。",
                    f"这一类有 {len(ids)} 条规则，其中 {sum(bool(v.blocks[i].open) for i in ids)} 条有没回答的问题，"
                    f"{sum('no check' in v.blocks[i].check.lower() for i in ids)} 条没有程序检查（原则 10 说要紧的事要有）。",
                ),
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
    for i in [k for k in v.reporting if re.fullmatch(r"R\d+", k)]:
        lines = v.reporting[i].text.splitlines()
        title = re.sub(r"^\*\*|\*\*$", "", lines[0])
        rest = "".join(_reporting_line(x) for x in lines[1:])
        out.append(f'<div class="rule"><b>{esc(title)}</b>{rest}</div>')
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
            esc(s.live),
            esc(s.as_of)
            + (f'<br><span class="warn">{esc(s.problem)}</span>' if s.problem else ""),
        ]
        for s in v.sources
    ]
    out = "<p>每次打开或刷新页面都重新读一遍，开着的页面每分钟自己更新。仓库里的内容以最近一次从 GitHub 抓取为准，服务每 10 分钟抓一次。</p>"
    problems = sum(bool(x.problem) for x in v.sources)
    out += _table(["来源", "新旧", "读到的版本"], rows) + _read(
        "“实时”是每次打开都重新读；“上次抓取为止”是以本机最近一次从 GitHub 抓取的为准；红色小字是读取时遇到的问题。",
        f"共 {len(v.sources)} 个来源，{problems} 个读取时有问题" + ("，见红字。" if problems else "。"),
    )
    if v.repo.borrowed:
        out += f'<p class="warn small">这些中文文件还没合并进主分支，用的是程序旁边的那份：{esc("、".join(p.rsplit("/", 1)[-1] for p in v.repo.borrowed))}</p>'
    out += (
        "<h3>别的入口</h3><ul>"
        + "".join(
            f"<li>{x}</li>"
            for x in (
                a(
                    f"{links.base}/research_browser/index.html",
                    "研究浏览器：每次试验的报告、中间步骤、复现笔记本",
                ),
                a("http://localhost:8888/lab", "JupyterLab（要先运行 make research）"),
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
                f"<li>{a(f'{links.base}/reports/{quote(n)}', n.rsplit('.', 1)[0])}</li>"
                for n in links.reports[:10]
            )
            + "</ul>"
        )
    return out


def _block(key: str, title: str, sub: str, body: str, bare: bool = False) -> str:
    head = (
        f'<div class="bhead"><h2>{title}</h2>'
        + (f'<p class="sub">{sub}</p>' if sub else "")
        + "</div>"
    )
    return f'<section class="blk{" bare" if bare else ""}" id="{key}">{head}{body}</section>'


def fragment(v: state.View, links: Links, live: bool = True) -> str:
    """Everything that changes. It holds no clock, so an unchanged page stays unchanged."""
    return "".join(
        [
            f'<section class="bare" id="now">{_now(v, links)}</section>',
            _block("ask", "等你决定", "最要紧的在前；照蓝底那句回复就行", _ask(v)),
            _block("pipe", "研究管线", f"一共 {len(v.rows)} 张卡；点卡片看它的来龙去脉", _board(v, links)),
            _block("effort", "精力分布", "最近六周，每周一起算", _effort(v, links)),
            _block("team", "团队在做什么", "来自主管的队列文件", _team(v, links)),
            _block("topics", "研究主题", "", _topics(v, links, live)),
            _block("rules", "原则", "", _rules(v, links)),
            _block("src", "数据从哪来", "", _sources(v, links)),
        ]
    )


def _top(stamp: str, live: bool, home_url: str = "") -> str:
    mark = (
        '<span class="live"><i></i>实时</span>'
        if live
        else '<span class="live off"><i></i>静态副本</span>'
    )
    jump = "".join(a(f"{home_url}#{k}", t) for k, t in SECTIONS)
    brand = a(home_url or "#now", "研究主页") if home_url else "研究主页"
    return (
        f'<header class="top"><div class="in"><div class="row1"><span class="brand">{brand}</span>{mark}'
        f'<span class="stamp">{stamp}</span></div><nav class="jump">{jump}</nav></div></header>'
    )


def _shell(title: str, top: str, body: str, base_css: str, script: str = "") -> str:
    return (
        '<!doctype html><html lang="zh"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{esc(title)}</title><style>{base_css}{CSS}</style></head><body>"
        f'{top}<main class="home">{body}</main>'
        + (f"<script>{script}</script>" if script else "")
        + "</body></html>"
    )


def home(v: state.View, links: Links, base_css: str, live: bool = True) -> str:
    at = f"{v.now:%Y-%m-%d %H:%M:%S}"
    stamp = (
        f'读取时间 <span id="at">{at}</span>，每分钟自动更新'
        if live
        else f"这是 {at} 的静态副本，不会更新。实时的在 {a(BASE, BASE)}"
    )
    return _shell(
        "研究主页",
        _top(stamp, live),
        f'<div id="live"{" data-live=1" if live else ""}>{fragment(v, links, live)}</div>',
        base_css,
        SCRIPT if live else "",
    )


# ---------------------------------------------------------------------------- threads
def _english(text: str) -> bool:
    return not re.search(r"[\u4e00-\u9fff]", text)


def _entry(e: Entry, links: Links, n: int, card: str = "") -> str:
    tag = (
        '<span class="tag rec">记录</span>'
        if e.kind == "record"
        else '<span class="tag">摘要</span>'
    )
    link = ""
    if e.link.startswith("pr:"):
        link = a(links.pr(int(e.link[3:])), f"PR {e.link[3:]}")
    elif e.link:
        url = e.link if e.link.startswith("http") else links.repo(e.link)
        link = a(url, "看出处")
    lines = [x for x in e.lines if x]
    long = sum(map(len, lines)) > 260
    body = (
        "<ul>" + "".join(f"<li>{esc(x)}</li>" for x in lines) + "</ul>" if lines else ""
    )
    if long:
        body = _fold(f"e{n}", "展开" + ("（英文原文）" if _english(lines[0]) else ""), body)
    who = f"<span>{esc(e.who)}写</span>" if e.who else ""
    where = a(links.topic(card), card) if card else ""
    day, _, clock = e.at.partition(" ")
    return (
        f'<li class="ev {e.kind}"><div class="when">{esc(day)}'
        + (f"<br>{esc(clock)}" if clock else "")
        + '</div><div class="rail"></div>'
        f'<div class="body"><div class="meta">{tag}{who}{where}{link}</div>'
        f"<h4>{esc(e.title)}</h4>{body}</div></li>"
    )


def topic(
    v: state.View, th: Dict[str, Any], links: Links, base_css: str, family: bool = False
) -> str:
    row: pipeline.Row = th["row"]
    reached = pipeline.STAGES.index(row.stage)
    steps = "".join(
        f'<span class="{"here" if n == reached else "past" if n < reached else ""}">{pipeline.STAGE_ZH[s]}</span>'
        for n, s in enumerate(pipeline.STAGES)
    )
    head = (
        f'<div class="thead"><div class="idl">{a(links.base + "/#topics", "← 研究主页")}　{row.id}'
        + (f"　主题 {esc(row.theme)}" if row.theme else "")
        + f"</div><h1>{esc(row.zh or row.slug)}</h1>"
        f'<div class="keys">{_pill(card_state(row, owner_cards(v)))}</div>'
        f'<div class="steps" aria-label="走到的最远一步：{pipeline.STAGE_ZH[row.stage]}">{steps}</div>'
        f'<div class="verdict"><b>{esc(row.verdict)}</b>'
        + (f"。{_why(row)}" if row.reason else "")
        + "</div>"
    )
    if row.reason and row.reason_zh:
        head += _fold("why", f"原文（{esc(row.reason_from)}）", f"<p>{esc(row.reason)}</p>")
    head += "</div>"
    reports = [(links.repo(p), p.rsplit("/", 1)[-1]) for p in th["pages"]]
    if links.test(row):
        reports.insert(0, (links.test(row), "试验的完整页面"))
    if row.report and not row.report.endswith(".html"):
        reports.append((links.repo(row.report), row.report.rsplit("/", 1)[-1] + "（英文）"))
    side = [
        '<section class="blk"><div class="bhead"><h2>最后的报告</h2></div>'
        + (
            "<ul>" + "".join(f"<li>{a(u, n)}</li>" for u, n in reports) + "</ul>"
            if reports
            else "<p>还没有报告。</p>"
        )
        + "</section>"
    ]
    fam = th["family"]
    if fam:
        listed = (
            "<ul>"
            + "".join(
                f"<li>{a(links.topic(r.id), r.id)} {esc(r.zh or r.slug)} <span class=mute>· {esc(r.verdict)}</span></li>"
                for r in fam
            )
            + "</ul>"
        )
        side.append(
            '<section class="blk"><div class="bhead"><h2>同一族</h2></div>'
            + _fold("fam", f"同一族的 {len(fam)} 张卡（由“受谁启发”和模型谱系连起来）", listed)
            + "<p>"
            + (
                a(links.topic(row.id), "只看这一张卡")
                if family
                else a(links.topic(row.id, True), "把全族的往来合在一起看")
            )
            + "</p></section>"
        )
    if th["decisions"]:
        side.append(
            '<section class="blk"><div class="bhead"><h2>提到的决定</h2></div><p class="small">提到的负责人决定：'
            + "、".join(f"{d}（{'、'.join(w)}）" for d, w in th["decisions"])
            + "</p></section>"
        )
    entries = th["entries"]
    records = sum(e.kind == "record" for _, e in entries)
    tl = [
        f'<section class="blk"><div class="bhead"><h2>往来（{len(entries)} 条）</h2>'
        f'<p class="sub">最新的在上。实心点是“记录”（账本、预检和合并留下的，{records} 条），空心点是“摘要”（有人写的，'
        f"{len(entries) - records} 条）。标题保留写的时候的语言。</p></div>"
    ]
    if v.notes_problem == "missing":
        tl.append('<p class="mute small">没有讨论记录文件，所以聊天里的讨论不在这里。</p>')
    elif v.notes_problem:
        tl.append(f'<p class="warn">讨论记录文件读不出来：{esc(v.notes_problem)}</p>')
    tl.append(
        '<ol class="tl">'
        + "".join(
            _entry(e, links, n, c if family else "") for n, (c, e) in enumerate(entries)
        )
        + "</ol></section>"
    )
    stamp = f"读取时间 {v.now:%Y-%m-%d %H:%M:%S}；刷新页面就重新读一遍"
    return _shell(
        f"{row.id} {row.zh}",
        _top(stamp, True, links.base + "/"),
        head
        + f'<div class="tcols"><div>{"".join(tl)}</div><div class="side">{"".join(side)}</div></div>',
        base_css,
    )
