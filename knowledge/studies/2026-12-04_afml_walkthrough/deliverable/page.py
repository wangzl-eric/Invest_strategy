# 2026-12-04: created by researcher afml-etf-meta, assignment G50 (owner decision DX69). Reads saved results only.
"""Build deliverable.html: stacked chart, statistics and event case studies for both primaries.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_walkthrough/deliverable/page.py

Reads the tables build.py wrote, events.json and G49's saved positions.npz. No market data is read here.
"""

from __future__ import annotations

import base64
import gzip
import html
import json
from pathlib import Path

import build  # the sibling module: names, groups, equity
import numpy as np
import pandas as pd
import plotly
from plotly.offline import get_plotlyjs

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
OUT = HERE / "deliverable.html"
MAX_KB = 10_000


def b64gz(raw: bytes) -> str:
    return base64.b64encode(gzip.compress(raw, 9, mtime=0)).decode()


def pct(x, digits=1, sign=False) -> str:
    if not np.isfinite(x):
        return "—"
    return f"{x:+.{digits}%}" if sign else f"{x:.{digits}%}"


def num(x, digits=2) -> str:
    return "—" if not np.isfinite(x) else f"{x:.{digits}f}"


def table(head: list, rows: list) -> str:
    h = "".join(f"<th>{html.escape(c)}</th>" for c in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="scroll"><table><thead><tr>{h}</tr></thead><tbody>{body}</tbody></table></div>'


def stats_table(stats: pd.DataFrame) -> str:
    head = [
        "组合",
        "夏普（超额）",
        "Sortino",
        "年化收益",
        "波动率",
        "最大回撤",
        "Calmar",
        "日胜率",
        "平均总敞口",
        "平均净敞口",
        "扣费前夏普",
        "年交易成本",
        "笔胜率",
    ]
    rows = []
    for r in stats.to_dict("records"):
        spy = r["book"] == "spy"
        rows.append(
            [
                build.NAME[r["book"]],
                f"<b>{num(r['sharpe'])}</b>",
                num(r["sortino"]),
                pct(r["annual_return"]),
                pct(r["volatility"]),
                pct(r["max_drawdown"]),
                num(r["calmar"]),
                pct(r["hit_rate_days"]),
                pct(r["avg_gross"]),
                pct(r["avg_net"], sign=True),
                num(r["sharpe"] if spy else r["sharpe_before_costs"]),
                "0（不扣）" if spy else pct(r["cost_per_year"], 2),
                pct(r.get("trade_hit_rate", np.nan)),
            ]
        )
    return table(head, rows)


def case_table(cases: pd.DataFrame, event: int) -> str:
    head = ["组合", "事件前 收益", "事件前 最大回撤", "期间 收益", "期间 最大回撤", "事件后 收益", "事件后 最大回撤"]
    t = cases[cases["event"] == event].set_index("book")
    rows = []
    for name in build.SERIES:
        r = t.loc[name]
        rows.append(
            [build.NAME[name]]
            + [
                pct(r[f"{s}_{k}"], sign=k == "return")
                for s in ("before", "during", "after")
                for k in ("return", "max_drawdown")
            ]
        )
    return table(head, rows)


def window_note(e: dict, sessions_after: int) -> str:
    text = (
        f"窗口 {e['window_start']} → {e['window_end']}；高点 {e['peak']}，低点 {e['trough']}"
        f"（{e['sessions']} 个交易日）。"
    )
    if e["clipped_end"]:
        text += f"<b>窗口在事件序列末尾 2025-09-29 被截断：低点后只有 {sessions_after} 个交易日。</b>"
    if e["clipped_start"]:
        text += "<b>窗口在样本外起点 2006-01-03 被截断。</b>"
    if e["open"]:
        text += "这一段到数据末尾还没有确认见底。"
    return text


def primary_payload(primary: str, order: np.ndarray, events: dict) -> dict:
    folder = HERE / primary
    frame = pd.read_csv(folder / "daily_actual.csv.gz")
    stats = pd.read_csv(folder / "stats.csv")
    cases = pd.read_csv(folder / "cases.csv")
    facts = json.loads((folder / "case_facts.json").read_text(encoding="utf-8"))
    z = np.load(STUDY / "data" / primary / "positions.npz")
    eq, dd = {}, {}
    for name in build.SERIES:
        e, d = build.equity(frame[f"{name}__total"].to_numpy())
        eq[name] = b64gz(np.concatenate([[1.0], e]).astype("<f4").tobytes())
        dd[name] = b64gz(np.concatenate([[0.0], d]).astype("<f4").tobytes())
    heat = {
        name: b64gz(np.ascontiguousarray(z[name][:, order].T).tobytes())
        for name in build.BOOKS
    }
    blocks = []
    for e, fact in zip(events["events"], facts["events"]):
        i, j = fact["segments"]["during"]
        lo, hi = fact["window"]
        blocks.append(
            {
                "id": e["id"],
                "title": f"{e['id']}. {e['name']}（SPY {e['spy_return']:+.1%}）",
                "note": window_note(e, hi - j),
                "sentences": fact["sentences"],
                "table": case_table(cases, e["id"]),
                "lo": lo,
                "peak": i,
                "trough": j,
                "hi": hi,
            }
        )
    avg = {r["book"]: r["avg_gross"] for r in stats.to_dict("records")}
    return {
        "title": build.PRIMARY_NAME[primary],
        "gate": facts["best_gate"],
        "eq": eq,
        "dd": dd,
        "heat": heat,
        "avg": avg,
        "stats": stats_table(stats),
        "cases": blocks,
        "tear": f"tearsheet_{primary}_{facts['best_gate']}.html",
    }


CSS = """
body{font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;margin:0;background:#f8fafc;color:#111827}
main{max-width:1280px;margin:0 auto;padding:14px}
h1{font-size:22px;margin:6px 0}h2{font-size:17px;margin:26px 0 6px}h3{font-size:15px;margin:18px 0 4px}
p,li{font-size:13px;line-height:1.6;margin:5px 0}
.warn{background:#fef3c7;border:1px solid #f59e0b;border-radius:8px;padding:10px 14px}
.panel{background:#fff;border:1px solid #e5e7eb;border-radius:8px;padding:8px;margin:8px 0}
button{padding:6px 12px;margin:0 6px 6px 0;border:1px solid #cbd5e1;border-radius:6px;background:#fff;cursor:pointer;font-size:13px}
button.on{background:#111827;color:#fff;border-color:#111827}
select{padding:5px;font-size:13px;margin-right:12px}
.scroll{overflow-x:auto}table{border-collapse:collapse;font-size:12px;width:100%;background:#fff}
th,td{border:1px solid #e5e7eb;padding:4px 7px;text-align:right;white-space:nowrap}th{background:#f1f5f9}
td:first-child,th:first-child{text-align:left}
.sw{display:inline-block;width:14px;height:12px;margin:0 4px 0 12px;vertical-align:-1px;border:1px solid #9ca3af}
.bar{position:sticky;top:0;background:#f8fafc;padding:8px 0 2px;z-index:5;border-bottom:1px solid #e5e7eb}
"""

BODY = """<main>
<h1>AFML 元标签走通演示：G49 交付包（回测，不是持仓，不是建议）</h1>
<div class="warn">
<p><b>回测，不是持仓，不是建议。</b>描述性读数，用的是看过的数据（含 2022-01 到 2025-09）。没有卡、没有试验、没有通过或不通过。</p>
<p><b>仓位口径：</b>按实际仓位，不加杠杆、不缩放；现金赚 T-bill；成本和融券费与 G49 相同（NAV 10 万美元、IBKR 阶梯费率 + 5 基点滑点）。做空是研究持仓。这里画的是加最短持有期（DX38）之前的仓位；104 只里 __HOLD__ 只带持有期。</p>
<p><b>基准：</b>SPY 总回报、一直持有、不扣成本；等权持有 = 同一批 ETF 各 1/N、总敞口 100%、扣同样的成本。</p>
<p><b>读之前要知道：</b>这些组合的敞口远低于 100%，收益曲线低主要是因为大部分钱是现金；比好坏看夏普和回撤，不看曲线高低。“按概率定大小”的组合单子很小（趋势上中位数约 20 美元），几乎每单都撞到最低佣金，扣费后的夏普主要反映这一点，不反映挑得好不好。</p>
</div>
<div class="bar">
<span id="primaries"></span>
<label style="font-size:13px">热力图显示哪个组合 <select id="book"></select></label>
<span style="font-size:12px"><span class="sw" style="background:#2166ac"></span>做多<span class="sw" style="background:#e66101"></span>做空<span class="sw" style="background:#e6e6e6"></span>空仓（含尚未上市或历史不足的）。颜色深浅 = 这只 ETF 那一份 1/N 用掉多少</span>
</div>
<p id="loading">正在解压数据和画图（几秒钟）……</p>
<h2>1. 叠放图</h2>
<p><b>看什么：</b>上面板是起点为 1 的累计总收益（对数坐标），中间是每只 ETF 的仓位，下面是回撤。灰色竖带（带编号）是 SPY 从高点跌超 15% 的每一段；热力图上用两条黑虚线标同样的起止。框选任一面板放大，三个面板一起动；双击还原。图例可点开定大小的两条。</p>
<div class="panel"><div id="stack"></div></div>
<p id="eventlist"></p>
<h2>2. 统计量</h2>
<p><b>看什么：</b>先看夏普和最大回撤，再看平均总敞口（回撤小有多少来自少下注）。夏普、Sortino 用超额收益（减去 T-bill）；年化、波动、回撤、Calmar 用总收益。</p>
<div id="stats"></div>
<p id="tear"></p>
<h2>3. 关键事件案例</h2>
<p><b>看什么：</b>每个事件窗口 = 高点前 63 个交易日到低点后 126 个交易日。曲线在窗口起点归 1；灰带是高点到低点。三句话对每个事件用同一套事先写定的量。热力图跟随上方的组合选择。2008 年的三段窗口互相重叠。</p>
<div id="cases"></div>
<p>方案（plan.md 第 20 节）、代码（build.py、page.py、events.py）、事件（events.json）和结果表在同一个文件夹；中文报告见 report.md 附录。</p>
</main>"""

JS = r"""
const un = async b64 => {
  const bytes = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Uint8Array(await new Response(stream).arrayBuffer());
};
const $ = id => document.getElementById(id);
const BOOKS = ['primary', 'gate_logistic', 'gate_hgb', 'sized_logistic', 'sized_hgb'];
const SERIES = BOOKS.concat(['spy', 'equal_weight']);
const COLOR = {primary: '#111827', gate_logistic: '#1b9e77', gate_hgb: '#7570b3', sized_logistic: '#66c2a5',
  sized_hgb: '#b3a9e0', spy: '#d62728', equal_weight: '#8c8c8c'};
const SCALE = [[0, '#e66101'], [0.25, '#f6a663'], [0.4974, '#fcd5ab'], [0.4975, '#e6e6e6'], [0.5025, '#e6e6e6'],
  [0.5026, '#bcd7ee'], [0.75, '#7aa8d2'], [1, '#2166ac']];
const state = {primary: 'trend', book: 'primary'};
const cache = {};
const config = {responsive: true, displaylogo: false};
async function floats(p, kind) {
  const key = p + kind;
  if (!cache[key]) {
    cache[key] = {};
    for (const n of SERIES) cache[key][n] = Array.from(new Float32Array((await un(PAGE[p][kind][n])).buffer));
  }
  return cache[key];
}
async function heat(p, book) {
  const key = p + 'heat' + book;
  if (!cache[key]) {
    const flat = new Int8Array((await un(PAGE[p].heat[book])).buffer), nt = D.pos.length;
    const z = D.tickers.map((_, i) => Array.from(flat.subarray(i * nt, (i + 1) * nt)));
    const w = z.map(row => row.map((v, t) => v / D.neligible[t]));
    cache[key] = {z, w};
  }
  return cache[key];
}
const heatTrace = (x, z, w, extra) => Object.assign({type: 'heatmap', x: x, y: D.tickers, z: z, customdata: w,
  zmin: -100, zmax: 100, colorscale: SCALE, showscale: false,
  hovertemplate: '%{y} %{x}<br>这一份用掉 %{z}%<br>实际权重约 %{customdata:.2f}% NAV<extra></extra>'}, extra || {});
function groupMarks(yref) {
  const shapes = [], notes = [];
  let at = 0;
  D.groups.forEach(([name, count]) => {
    if (at) shapes.push({type: 'line', xref: 'paper', x0: 0, x1: 1, yref: yref, y0: at - 0.5, y1: at - 0.5,
      line: {color: '#111827', width: 1}});
    notes.push({xref: 'paper', x: 1.004, xanchor: 'left', yref: yref, y: D.tickers[at + Math.floor(count / 2)],
      text: name, textangle: 90, showarrow: false, font: {size: 11}});
    at += count;
  });
  return {shapes, notes};
}
const marker = (x, yref, y0, y1) => [{color: '#ffffff', width: 2.6}, {color: '#111827', width: 1.1, dash: 'dash'}]
  .map(line => ({type: 'line', xref: 'x', x0: x, x1: x, yref: yref, y0: y0, y1: y1, line: line}));
const yTickers = () => ({type: 'category', autorange: 'reversed', tickmode: 'array', tickvals: D.tickers,
  ticktext: D.tickers, tickfont: {size: 8}, fixedrange: false});
async function stacked() {
  const p = state.primary, P = PAGE[p];
  const eq = await floats(p, 'eq'), dd = await floats(p, 'dd'), h = await heat(p, state.book);
  const line = (n, y, axis, legend) => ({type: 'scatter', mode: 'lines', x: D.closes, y: y, yaxis: axis, xaxis: 'x',
    name: D.names[n] + '（总敞口 ' + (100 * P.avg[n]).toFixed(P.avg[n] < 0.1 ? 1 : 0) + '%）', legendgroup: n,
    showlegend: legend, visible: n.startsWith('sized') ? 'legendonly' : true,
    line: {color: COLOR[n], width: n === 'primary' || n === 'spy' ? 1.7 : 1.2},
    hovertemplate: axis === 'y' ? '%{y:.3f}<extra>' + D.names[n] + '</extra>'
      : '%{y:.1%}<extra>' + D.names[n] + '</extra>'});
  const traces = SERIES.map(n => line(n, eq[n], 'y', true))
    .concat([heatTrace(D.pos, h.z, h.w, {xaxis: 'x', yaxis: 'y2'})])
    .concat(SERIES.map(n => line(n, dd[n], 'y3', false)));
  const total = 1750, top = [0.775, 1], mid = [0.145, 0.755], low = [0, 0.125];
  const g = groupMarks('y2'), shapes = g.shapes, notes = g.notes;
  D.events.forEach(e => {
    [top, low].forEach(dom => shapes.push({type: 'rect', xref: 'x', x0: e.peak, x1: e.trough, yref: 'paper',
      y0: dom[0], y1: dom[1], fillcolor: '#6b7280', opacity: 0.18, line: {width: 0}, layer: 'below'}));
    [e.peak, e.trough].forEach(x => shapes.push(...marker(x, 'paper', mid[0], mid[1])));
    notes.push({xref: 'x', x: e.peak, xanchor: 'left', yref: 'paper', y: e.id % 2 ? 0.998 : 0.986, yanchor: 'top',
      text: '<b>' + e.id + '</b>', showarrow: false, font: {size: 11}});
  });
  const title = (text, y) => ({xref: 'paper', x: 0, xanchor: 'left', yref: 'paper', y: y, yanchor: 'bottom',
    text: text, showarrow: false, font: {size: 12}});
  notes.push(title('累计总收益（起点 = 1，对数坐标）', 1.0), title('仓位：' + D.names[state.book], mid[1]),
    title('回撤', low[1]));
  await Plotly.react($('stack'), traces, {height: total, margin: {l: 55, r: 30, t: 105, b: 35}, template: 'plotly_white',
    legend: {orientation: 'h', y: 1.012, yanchor: 'bottom', x: 0, font: {size: 11}}, hovermode: 'closest',
    xaxis: {type: 'date', anchor: 'y3', domain: [0, 1]},
    yaxis: {type: 'log', domain: top, title: {text: '净值'}},
    yaxis2: Object.assign(yTickers(), {domain: mid}),
    yaxis3: {domain: low, tickformat: '.0%'},
    shapes: shapes, annotations: notes}, config);
}
async function drawCase(c) {
  const p = state.primary, P = PAGE[p], eq = await floats(p, 'eq'), h = await heat(p, state.book);
  const x = D.closes.slice(c.lo, c.hi + 1);
  const band = {type: 'rect', xref: 'x', x0: D.closes[c.peak], x1: D.closes[c.trough], yref: 'paper', y0: 0, y1: 1,
    fillcolor: '#6b7280', opacity: 0.16, line: {width: 0}, layer: 'below'};
  const traces = SERIES.map(n => ({type: 'scatter', mode: 'lines', x: x,
    y: eq[n].slice(c.lo, c.hi + 1).map(v => v / eq[n][c.lo]), name: D.names[n],
    visible: n.startsWith('sized') ? 'legendonly' : true,
    line: {color: COLOR[n], width: n === 'primary' || n === 'spy' ? 1.8 : 1.2}}));
  await Plotly.react($(p + 'line' + c.id), traces, {height: 330, margin: {l: 50, r: 20, t: 10, b: 30},
    template: 'plotly_white', shapes: [band], legend: {orientation: 'h', y: -0.12, font: {size: 11}},
    yaxis: {title: {text: '窗口起点 = 1'}}, xaxis: {type: 'date'}}, config);
  const last = Math.min(c.hi + 1, D.pos.length), g = groupMarks('y');
  const cut = row => row.slice(c.lo, last);
  [c.peak, c.trough].forEach(k => g.shapes.push(...marker(D.closes[k], 'paper', 0, 1)));
  await Plotly.react($(p + 'heat' + c.id), [heatTrace(D.pos.slice(c.lo, last), h.z.map(cut), h.w.map(cut))],
    {height: 960, margin: {l: 55, r: 30, t: 28, b: 30}, template: 'plotly_white', xaxis: {type: 'date'},
    yaxis: yTickers(), shapes: g.shapes, annotations: g.notes,
    title: {text: '窗口内仓位：' + D.names[state.book], font: {size: 12}}}, config);
}
let observer = null;
function caseSection() {
  const p = state.primary, P = PAGE[p];
  if (observer) observer.disconnect();
  $('cases').innerHTML = P.cases.map(c => '<div class="panel" id="' + p + 'case' + c.id + '" data-id="' + c.id + '">'
    + '<h3>' + c.title + '</h3><p>' + c.note + '</p><ul>' + c.sentences.map(s => '<li>' + s + '</li>').join('')
    + '</ul>' + c.table + '<div id="' + p + 'line' + c.id + '" style="min-height:330px"></div>'
    + '<div id="' + p + 'heat' + c.id + '" style="min-height:960px"></div></div>').join('');
  const render = c => drawCase(c).catch(fail);
  if (!('IntersectionObserver' in window)) { P.cases.forEach(render); return; }
  observer = new IntersectionObserver(entries => entries.forEach(e => {
    if (!e.isIntersecting) return;
    observer.unobserve(e.target);
    render(P.cases.find(c => String(c.id) === e.target.dataset.id));
  }), {rootMargin: '600px'});
  P.cases.forEach(c => observer.observe($(p + 'case' + c.id)));
}
async function showPrimary() {
  const P = PAGE[state.primary];
  $('stats').innerHTML = P.stats;
  $('tear').innerHTML = 'quantstats 完整 tear sheet（G49 报告里最好的门控 ' + D.names[P.gate] + ' 对 SPY）：<a href="'
    + P.tear + '">' + P.tear + '</a>。它只能用一个常数无风险利率（整段平均），夏普和上表略有出入，以上表为准。';
  await stacked();
  caseSection();
}
function primaryButtons() {
  const el = $('primaries'); el.innerHTML = '';
  Object.keys(PAGE).forEach(k => {
    const b = document.createElement('button'); b.textContent = PAGE[k].title;
    b.className = state.primary === k ? 'on' : '';
    b.onclick = () => { state.primary = k; primaryButtons(); showPrimary().catch(fail); };
    el.appendChild(b);
  });
}
function fail(err) {
  const el = $('loading') || $('stats');
  el.textContent = '页面出错：' + err + '。需要支持 DecompressionStream 的浏览器（Chrome 80+、Safari 16.4+）。';
}
(async () => {
  try {
    const code = new TextDecoder().decode(await un(PLOTLY));
    const s = document.createElement('script'); s.textContent = code; document.head.appendChild(s);
    $('book').innerHTML = BOOKS.map(b => '<option value="' + b + '">' + D.names[b] + '</option>').join('');
    $('book').onchange = e => { state.book = e.target.value; stacked().catch(fail); caseSection(); };
    $('eventlist').innerHTML = D.events.map(e => '<b>' + e.id + '</b> ' + e.name + '（' + e.peak + ' → ' + e.trough
      + '，SPY ' + (100 * e.spy_return).toFixed(1) + '%）').join('；');
    primaryButtons();
    await showPrimary();
    $('loading').remove();
  } catch (err) { fail(err); }
})();
"""


def main(out: Path = OUT) -> float:
    events = json.loads((HERE / "events.json").read_text(encoding="utf-8"))
    z = np.load(STUDY / "data" / "trend" / "positions.npz")
    tickers = list(z["tickers"])
    groups = build.ticker_groups()
    shown = [t for _, members in groups for t in members]
    assert sorted(shown) == sorted(tickers)
    order = np.array([tickers.index(t) for t in shown])
    frame = pd.read_csv(HERE / "trend" / "daily_actual.csv.gz")
    positions = list(frame["position_date"])
    shared = {
        "pos": positions,
        "closes": positions + [frame["date"].iloc[-1]],
        "tickers": shown,
        "groups": [[g, len(m)] for g, m in groups],
        "neligible": [int(v) for v in z["n_eligible"]],
        "names": build.NAME,
        "events": [
            {k: e[k] for k in ("id", "name", "peak", "trough", "spy_return")}
            for e in events["events"]
        ],
    }
    payload = {p: primary_payload(p, order, events) for p in build.PRIMARY_NAME}
    hold = json.loads((STUDY / "data" / "trend" / "hold.json").read_text())

    def dumps(obj) -> str:
        return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace(
            "</", "<\\/"
        )

    page = (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>G49 交付包（回测，不是持仓，不是建议）</title>"
        f"<style>{CSS}</style></head><body>"
        f"{BODY.replace('__HOLD__', str(hold['panel_etfs_with_hold']))}"
        f'<script>const PLOTLY="{b64gz(get_plotlyjs().encode())}";'
        f"const D={dumps(shared)};const PAGE={dumps(payload)};{JS}</script></body></html>\n"
    )
    out.write_text(page, encoding="utf-8")
    size = len(page.encode()) / 1024
    print(f"{out.name} {size:.0f} KB, plotly {plotly.__version__}")
    assert size <= MAX_KB, size
    return size


if __name__ == "__main__":
    main()
