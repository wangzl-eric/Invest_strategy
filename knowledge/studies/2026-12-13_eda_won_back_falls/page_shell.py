# 2026-12-13: written by researcher ml-lit-basis (IDEA-091 EDA, theme base-book).
"""The shell of page.html: table and number helpers, styles and the script. No text and no number of the study is here."""

from __future__ import annotations

import base64
import gzip
import html
import json
import re
from typing import Any, Dict, Sequence

from plotly.offline import get_plotlyjs


def pc(x: float, digits: int = 0) -> str:
    return f"{100 * x:.{digits}f}%".replace("-", "−")


def num(x: float, digits: int = 2) -> str:
    return f"{x:.{digits}f}".replace("-", "−")


def kind(cell: Any) -> str:
    """The class of a table cell: a number, a date or words."""
    text = re.sub(r"<[^>]+>", "", str(cell))
    if re.fullmatch(r"[−+]?[\d.,]+%?( ?(倍|个|次))?", text):
        return "n"
    return "d" if re.fullmatch(r"\d{4}-\d\d(-\d\d)?", text) else ""


def whole_dates(x: Any) -> str:
    """A date in a cell never breaks over two lines (text only, not inside a tag)."""
    return re.sub(
        r"\d{4}-\d\d(?:-\d\d)?(?![^<]*>)", r'<span class="nb">\g<0></span>', str(x)
    )


def table(
    head: Sequence[str],
    rows: Sequence[Sequence[Any]],
    bold: Sequence[int] = (),
    words: bool = False,
) -> str:
    """One table; `words` keeps every cell on the left, for a column that mixes numbers and phrases."""
    cells = "".join(f"<th>{h}</th>" for h in head)
    body = "".join(
        f"<tr{' class=sum' if i in bold else ''}>"
        + "".join(
            f'<td class="{"" if words else kind(c)}">{whole_dates(c)}</td>' for c in r
        )
        + "</tr>"
        for i, r in enumerate(rows)
    )
    return f'<div class="scroll"><table><thead><tr>{cells}</tr></thead><tbody>{body}</tbody></table></div>'


def packed(text: str) -> str:
    return base64.b64encode(gzip.compress(text.encode(), 9, mtime=0)).decode()


def document(title: str, body: str, data: Dict[str, Any]) -> str:
    body = re.sub(r"\n(?=[^<\n])", "", body)
    return (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{html.escape(title)}</title><style>{CSS}</style></head><body><main>{body}</main>"
        f'<script>const PLOTLY="{packed(get_plotlyjs())}",DATA="{packed(json.dumps(data, ensure_ascii=False))}";{JS}</script>'
        "</body></html>\n"
    )


CSS = """
body{font-family:system-ui,-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;margin:0;background:#f8fafc;color:#1f2937}
main{max-width:860px;margin:0 auto;padding:14px 16px 40px}
h1{font-size:23px;margin:8px 0 4px;text-wrap:balance}h2{font-size:19px;margin:34px 0 6px}h3{font-size:16px;margin:22px 0 4px}
p,li{font-size:15px;line-height:1.75;margin:6px 0}ul,ol{padding-left:22px;margin:6px 0}
.lead{font-weight:600}.hint,.meta{color:#4b5563;font-size:13.5px}
.formula{font-family:Georgia,"Times New Roman",serif;font-size:16.5px;text-align:center;margin:10px 0;overflow-x:auto}
figure{background:#fff;border:1px solid #e5e7eb;border-radius:8px;margin:8px 0;padding:8px;min-width:0}
figcaption{font-size:14px;font-weight:600;padding:2px 4px}.plot{width:100%}
.scroll{overflow-x:auto;margin:8px 0}
table{border-collapse:collapse;font-size:13.5px;background:#fff}th,td{border:1px solid #e5e7eb;padding:5px 9px;text-align:left}
th{background:#f1f5f9;font-weight:600;min-width:4.2em}td.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
td:first-child{min-width:7em}td.d{white-space:nowrap}tr.sum td{background:#f0fdfa}
details{margin:8px 0}summary{cursor:pointer;font-size:14px;font-weight:600;padding:4px 0}
button{font:inherit;font-size:14px;color:inherit;background:#fff;border:1px solid #cbd5e1;border-radius:8px;padding:7px 12px;cursor:pointer}
button[aria-pressed=true]{background:#1f2937;border-color:#1f2937;color:#fff}button:focus-visible{outline:2px solid #2563eb;outline-offset:2px}
.tabs{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}
.nb{white-space:nowrap}
@media(max-width:520px){table{font-size:12.5px}th,td{padding:4px 5px}th{min-width:2.7em}td:first-child{min-width:5.2em}}
"""

JS = """
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const phone = el => el.clientWidth < 520;
async function inflate(packed) {
  const bytes = Uint8Array.from(atob(packed), c => c.charCodeAt(0));
  return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
}
let D;
// when the window changes size Plotly takes the height of the box, not the layout's: pin the box first
async function draw(el, data, layout) {
  el.style.height = layout.height + 'px';
  await Plotly.react(el, data, {...layout, dragmode: phone(el) ? false : 'zoom'}, {responsive: true, doubleClick: 'reset',
    displaylogo: false, displayModeBar: phone(el) ? false : 'hover', modeBarButtonsToRemove: ['select2d', 'lasso2d', 'autoScale2d']});
}
// a row of buttons that swaps the figure under it: <div class="tabs" data-for="box"><button data-key="figure">
async function swap(tabs, key) {
  const {data, layout} = structuredClone(D.figures[key]);
  await draw(document.getElementById(tabs.dataset.for), data, layout);
  for (const b of tabs.querySelectorAll('button')) b.setAttribute('aria-pressed', b.dataset.key === key);
}
function path(x, cash, k) {
  let v = 1, high = 1;
  const grown = [], under = [];
  for (let i = 0; i < cash.length; i++) {
    v *= 1 + cash[i] + k * x[i]; high = Math.max(high, v);
    grown.push(+v.toFixed(5)); under.push(+((v / high - 1) * 100).toFixed(3));
  }
  return [grown, under];
}
async function history(scale) {
  const s = D.streams, traces = [];
  for (const [key, [name, color, width]] of Object.entries(D.names)) {
    const [grown, under] = path(s[key], s.cash, D.scales[scale].k[key]), line = {color, width};
    traces.push({x: s.date, y: grown, name, legendgroup: key, line, mode: 'lines', hovertemplate: name + ' %{y:.3f}<extra></extra>'});
    traces.push({x: s.date, y: under, name, legendgroup: key, showlegend: false, line, mode: 'lines', yaxis: 'y2', hovertemplate: name + ' %{y:.1f}%<extra></extra>'});
  }
  traces.push({x: s.date, y: path(s.cash, s.cash, 0)[0], name: '现金', line: {color: '#9a9a9a', width: 1.2, dash: 'dot'}, mode: 'lines', hovertemplate: '现金 %{y:.3f}<extra></extra>'});
  await draw($('#history'), traces, {
    height: 540, margin: {l: 56, r: 14, t: 50, b: 34}, hovermode: 'x',
    font: {family: 'system-ui,-apple-system,"PingFang SC",sans-serif', size: 12, color: '#1f2937'}, paper_bgcolor: '#fff', plot_bgcolor: '#fff',
    legend: {orientation: 'h', x: 0, y: 1, yanchor: 'bottom'},
    shapes: [{type: 'line', yref: 'paper', y0: 0, y1: 1, x0: '2022-01-01', x1: '2022-01-01', line: {color: '#6b7280', width: 1, dash: 'dash'}}],
    xaxis: {type: 'date', anchor: 'y2', gridcolor: '#f1f5f9', hoverformat: '%Y-%m-%d'},
    yaxis: {type: 'log', domain: [.4, 1], tickvals: [.5, .6, .8, 1, 1.25, 1.5, 2, 3, 4, 6], gridcolor: '#e7e7e7', title: {text: '1 元变成多少（对数刻度）', font: {size: 11}}},
    yaxis2: {domain: [0, .34], ticksuffix: '%', gridcolor: '#e7e7e7', title: {text: '离前高（普通刻度）', font: {size: 11}}},
  });
  $('#scale-note').textContent = D.scales[scale].note;
  $('#scale-table').innerHTML = D.scales[scale].table;
  for (const b of $$('#scales button')) b.setAttribute('aria-pressed', b.dataset.scale === scale);
}
async function start() {
  const [lib, data] = await Promise.all([inflate(PLOTLY), inflate(DATA)]);
  const script = document.createElement('script');
  script.textContent = lib; document.head.append(script);
  D = JSON.parse(data);
  for (const el of $$('.plot[data-fig]')) { const {data: traces, layout} = D.figures[el.dataset.fig]; await draw(el, traces, layout); }
  for (const tabs of $$('.tabs[data-for]')) {
    const buttons = [...tabs.querySelectorAll('button')];
    for (const b of buttons) b.onclick = () => swap(tabs, b.dataset.key);
    await swap(tabs, buttons[0].dataset.key);
  }
  if ($('#history')) {
    await history('maxdd');
    for (const b of $$('#scales button')) b.onclick = () => history(b.dataset.scale);
  }
  document.body.dataset.ready = 1;
}
start().catch(err => { for (const el of $$('.plot')) el.textContent = '这张图需要 2023 年以后的浏览器（' + err + '）。同一文件夹的 eda_assets 里有静态图。'; });
"""
