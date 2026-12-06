// ml_deliverable/1 page script (G51). Ported from G50's page.py; every book, run and asset comes from the payload.
// Packed data (G51c, pack.py): gzip in base-85 text; series as whole steps in zigzag varints, 0 for a blank.
const DIGIT = new Uint8Array(128);
for (let i = 0; i < 85; i++) DIGIT[B85.charCodeAt(i)] = i;
function b85(s) {
  // five digits for four bytes, big-endian; a last group of c digits gives c - 1 bytes
  const n = s.length, out = new Uint8Array(Math.floor(n / 5) * 4 + (n % 5 ? n % 5 - 1 : 0));
  let o = 0;
  for (let i = 0; i < n; i += 5) {
    let x = 0;
    for (let j = 0; j < 5; j++) x = x * 85 + (i + j < n ? DIGIT[s.charCodeAt(i + j)] : 84);
    const k = Math.min(4, n - i - 1);
    for (let j = 3; j >= 0; j--) { const b = x % 256; x = (x - b) / 256; if (j < k) out[o + j] = b; }
    o += k;
  }
  return out;
}
const un = async text => {
  const stream = new Blob([b85(text)]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Uint8Array(await new Response(stream).arrayBuffer());
};
function varints(bytes) {
  // arithmetic, not 32-bit shifts: a value can pass 2**31
  const out = [];
  let x = 0, mul = 1;
  for (let i = 0; i < bytes.length; i++) {
    const b = bytes[i];
    x += (b & 127) * mul;
    if (b & 128) mul *= 128; else { out.push(x); x = 0; mul = 1; }
  }
  return out;
}
function steps(v, at, m, ref, base) {
  // m codes from v[at.i]: the change since the last value (less base, the predicted change), or the difference from
  // ref; 0 is a blank (NaN)
  const q = new Float64Array(m);
  let prev = 0;
  for (let i = 0; i < m; i++) {
    const e = v[at.i++];
    if (!e) { q[i] = NaN; continue; }
    const c = (e - 1) % 2 ? -e / 2 : (e - 1) / 2;
    if (ref) q[i] = ref[i] + c; else { prev += c + (base ? base[i] : 0); q[i] = prev; }
  }
  return q;
}
function predicted(w, p, perC, perW, perP) {
  // pack.predicted: a contribution's change = floor(W[t-1] * (L[t] - L[t-1]) * per_c / (per_w * per_p)), all in
  // whole steps; every product is an exact integer below 2**53, so this matches the builder number for number
  const out = new Float64Array(w.length);
  for (let t = 1; t < w.length; t++) out[t] = Math.floor(w[t - 1] * (p[t] - p[t - 1]) * perC / (perW * perP));
  return out;
}
// KINDS rows are [field, steps per unit, kept as a log]
const values = (q, kind) => Array.from(q, x => (Number.isNaN(x) ? null : kind[2] ? Math.exp(x / kind[1]) : x / kind[1]));
async function series(text, field) {
  const v = varints(await un(text)), at = {i: 2};
  if (v[0] !== 1) throw new Error('packed series version ' + v[0]);
  return values(steps(v, at, v[1], null, null), KINDS.find(k => k[0] === field));
}
async function underlying(asset) {
  // one underlying's series from every run, and per run the slots that point at them
  const v = varints(await un(UNDER[asset])), at = {i: 2}, slots = [], raw = [], kinds = [], out = [];
  if (v[0] !== 1) throw new Error('packed series version ' + v[0]);
  for (let r = 0; r < v[1]; r++) { const s = v[at.i++]; slots.push(v.slice(at.i, at.i + s).map(x => x - 1)); at.i += s; }
  const count = v[at.i++];
  for (let s = 0; s < count; s++) {
    const m = v[at.i++], kind = v[at.i++], mode = v[at.i++];
    let q;
    if (mode === 1) q = steps(v, at, m, raw[v[at.i++]], null);
    else if (mode === 2) {
      // a cumulative contribution: its weight and the underlying's price come earlier in the blob
      const w = v[at.i++], p = v[at.i++];
      q = steps(v, at, m, null, predicted(raw[w], raw[p], KINDS[kind][1], KINDS[kinds[w]][1], KINDS[kinds[p]][1]));
    } else q = steps(v, at, m, null, null);
    raw.push(q);
    kinds.push(kind);
    out.push(values(q, KINDS[kind]));
  }
  return {slots, out};
}
function days(p) {
  // the first date and each next one's distance in days as one base-36 digit (or the plain list)
  if (Array.isArray(p)) return p;
  const out = [p.first];
  let t = Date.parse(p.first + 'T00:00:00Z');
  for (const ch of p.gaps) { t += parseInt(ch, 36) * 864e5; out.push(new Date(t).toISOString().slice(0, 10)); }
  return out;
}
const $ = id => document.getElementById(id);
const SCALE = [[0, '#e66101'], [0.25, '#f6a663'], [0.4974, '#fcd5ab'], [0.4975, '#e6e6e6'], [0.5025, '#e6e6e6'],
  [0.5026, '#bcd7ee'], [0.75, '#7aa8d2'], [1, '#2166ac']];
const run0 = Object.keys(PAGE)[0];
const state = {run: run0, book: PAGE[run0].books[0].id, asset: ''};
const cache = {};
const config = {responsive: true, displaylogo: false};
// a synthetic page writes its words across every chart (G51e), one mark per 600 px of height
const FAKE = typeof SOURCE !== 'undefined' && SOURCE === 'synthetic';
function marked(layout) {
  if (!FAKE) return layout;
  const n = Math.max(1, Math.round((layout.height || 450) / 600));
  const words = Array.from({length: n}, (_, i) => ({text: '假数据·不是研究结果', xref: 'paper', yref: 'paper',
    x: 0.5, y: 1 - (i + 0.5) / n, showarrow: false, textangle: -24, opacity: 0.22, name: 'synthetic-mark',
    font: {size: 46, color: '#b91c1c'}}));
  return Object.assign({}, layout, {annotations: (layout.annotations || []).concat(words)});
}
const draw = (el, traces, layout) => Plotly.react(el, traces, marked(layout), config);
const R = () => PAGE[state.run];
const color = (P, n) => (P.colors[n] || '#444444');
async function curves() {
  // equity per series, and its drawdown as stats.equity draws it: the peak is at least the start (1)
  const key = state.run + 'curves';
  if (!cache[key]) {
    const eq = {}, dd = {};
    for (const n of R().series) {
      eq[n] = await series(R().eq[n], 'equity');
      let peak = 1;
      dd[n] = eq[n].map(v => { if (v === null) return null; peak = Math.max(peak, v); return v / peak - 1; });
    }
    cache[key] = {eq, dd};
  }
  return cache[key];
}
async function heat(book) {
  const key = state.run + 'heat' + book, P = R();
  if (!cache[key]) {
    const d = new Int8Array((await un(P.heat[book])).buffer), nt = P.pos.length, k = P.tickers.length;
    // day after day, each underlying's change from the day before; an Int8Array adds them back with the same wrap
    const rows = P.tickers.map(() => new Int8Array(nt));
    for (let t = 0; t < nt; t++) for (let i = 0; i < k; i++) rows[i][t] = (t ? rows[i][t - 1] : 0) + d[t * k + i];
    const z = rows.map(row => Array.from(row));
    // z is a whole percent: of one equal slot (1/n of NAV) or of the book's largest weight
    const n = P.scale === 'slot' ? await series(P.neligible, 'count') : null;
    const unit = n ? n.map(c => 1 / (100 * c)) : P.pos.map(() => P.maxw[book]);
    const w = z.map(row => row.map((v, t) => v * unit[t]));
    cache[key] = {z, w};
  }
  return cache[key];
}
async function under(book, asset) {
  // inflated once per underlying (all runs in one blob); price, then this book's contribution, weight and outputs
  const U = R().under, key = 'under' + asset;
  if (!cache[key]) cache[key] = await underlying(asset);
  const {slots, out} = cache[key], mine = slots[U.run], got = {};
  U.names.forEach(([b, f], k) => { if (!b || b === book) got[f] = mine[k] < 0 ? null : out[mine[k]]; });
  return got;
}
const heatTrace = (x, z, w, extra) => Object.assign({type: 'heatmap', x: x, y: R().tickers, z: z, customdata: w,
  zmin: -100, zmax: 100, colorscale: SCALE, showscale: false,
  hovertemplate: '%{y} %{x}<br>' + R().heatText + ' %{z}%<br>权重约 %{customdata:.2%} NAV<extra></extra>'}, extra || {});
function groupMarks(yref) {
  const shapes = [], notes = [], P = R();
  let at = 0;
  P.groups.forEach(([name, count]) => {
    if (at) shapes.push({type: 'line', xref: 'paper', x0: 0, x1: 1, yref: yref, y0: at - 0.5, y1: at - 0.5,
      line: {color: '#111827', width: 1}});
    notes.push({xref: 'paper', x: 1.004, xanchor: 'left', yref: yref, y: P.tickers[at + Math.floor(count / 2)],
      text: name, textangle: 90, showarrow: false, font: {size: 11}});
    at += count;
  });
  return {shapes, notes};
}
const marker = (x, yref, y0, y1) => [{color: '#ffffff', width: 2.6}, {color: '#111827', width: 1.1, dash: 'dash'}]
  .map(line => ({type: 'line', xref: 'x', x0: x, x1: x, yref: yref, y0: y0, y1: y1, line: line}));
const yTickers = () => ({type: 'category', autorange: 'reversed', tickmode: 'array', tickvals: R().tickers,
  ticktext: R().tickers, tickfont: {size: R().tickers.length > 60 ? 8 : 10}, fixedrange: false});
const title = (text, y) => ({xref: 'paper', x: 0, xanchor: 'left', yref: 'paper', y: y, yanchor: 'bottom',
  text: text, showarrow: false, font: {size: 12}});
function eventShapes(doms, lineDoms, notes) {
  const shapes = [];
  R().events.forEach(e => {
    doms.forEach(dom => shapes.push({type: 'rect', xref: 'x', x0: e.peak, x1: e.trough, yref: 'paper',
      y0: dom[0], y1: dom[1], fillcolor: '#6b7280', opacity: 0.18, line: {width: 0}, layer: 'below'}));
    lineDoms.forEach(dom => [e.peak, e.trough].forEach(x => shapes.push(...marker(x, 'paper', dom[0], dom[1]))));
    notes.push({xref: 'x', x: e.peak, xanchor: 'left', yref: 'paper', y: e.id % 2 ? 0.998 : 0.986, yanchor: 'top',
      text: '<b>' + e.id + '</b>', showarrow: false, font: {size: 11}});
  });
  return shapes;
}
const xaxis = () => ({type: 'date', anchor: 'y3', domain: [0, 1], rangeslider: {visible: true, thickness: 0.035}});
// the per-underlying view's model outputs, one sub-panel per scale below the weights (U.panel, page.UNDER_PANEL):
// pixel height, title, and the axis for the values drawn there
const SUBPANELS = {
  prob: {height: 190, title: '模型概率与下注大小（0 到 1）', axis: v => ({dtick: 0.25, zeroline: false,
    range: [v.reduce((a, b) => Math.min(a, b), 0) - 0.04, v.reduce((a, b) => Math.max(a, b), 1) + 0.04]})},
  direction: {height: 100, title: '方向（+1 做多，−1 做空，0 不下注）', axis: () => ({range: [-1.4, 1.4],
    tickvals: [-1, 0, 1], ticktext: ['−1 空', '0', '+1 多'], zeroline: false})},
  vol: {height: 150, title: '年化波动', axis: () => ({rangemode: 'tozero', tickformat: '.0%'})},
};
async function stackedBook() {
  if ($('under-why')) $('under-why').hidden = true;
  const P = R(), {eq, dd} = await curves(), h = await heat(state.book);
  const name = n => P.names[n] + '（总敞口 ' + (100 * P.avg[n]).toFixed(P.avg[n] < 0.1 ? 1 : 0) + '%）';
  const line = (n, y, axis, legend) => ({type: 'scatter', mode: 'lines', x: P.closes, y: y, yaxis: axis, xaxis: 'x',
    name: name(n), legendgroup: n, showlegend: legend, visible: P.visible[n] ? true : 'legendonly',
    line: {color: color(P, n), width: P.bold.includes(n) ? 1.7 : 1.2},
    hovertemplate: axis === 'y' ? '%{x}<br>%{y:.3f}<extra>' + P.names[n] + '</extra>'
      : '%{x}<br>%{y:.1%}<extra>' + P.names[n] + '</extra>'});
  const traces = P.series.map(n => line(n, eq[n], 'y', true))
    .concat([heatTrace(P.pos, h.z, h.w, {xaxis: 'x', yaxis: 'y2'})])
    .concat(P.series.map(n => line(n, dd[n], 'y3', false)));
  const top = [0.775, 1], mid = [0.165, 0.755], low = [0.03, 0.145];
  const g = groupMarks('y2'), notes = g.notes;
  const shapes = g.shapes.concat(eventShapes([top, low], [mid], notes));
  notes.push(title('累计总收益（起点 = 1，对数坐标）', 1.0), title('仓位：' + P.names[state.book], mid[1]),
    title('回撤', low[1]));
  await draw($('stack'), traces, {height: 1750, margin: {l: 55, r: 30, t: 105, b: 35},
    template: 'plotly_white', legend: {orientation: 'h', y: 1.012, yanchor: 'bottom', x: 0, font: {size: 11}},
    hovermode: 'closest', xaxis: xaxis(), yaxis: {type: 'log', domain: top, title: {text: '净值'}},
    yaxis2: Object.assign(yTickers(), {domain: mid}), yaxis3: {domain: low, tickformat: '.0%'},
    shapes: shapes, annotations: notes});
}
async function stackedAsset() {
  const P = R(), U = P.under, u = await under(state.book, state.asset);
  const x = U.idx.map(k => P.closes[k]);
  // hover shows as many digits as the stored step (U.hover, from pack.KINDS)
  const hover = (f, unit) => '%{x}<br>%{y:' + U.hover[f] + '}' + (unit || '') + '<extra>' + (U.labels[f] || f) + '</extra>';
  const tr = (y, axis, name, c, extra) => Object.assign({type: 'scatter', mode: 'lines', x: x, y: y, yaxis: axis,
    xaxis: 'x', name: name, line: {color: c, width: 1.4}}, extra || {});
  const w = u.weight, entries = [], exits = [], flips = [];
  w.forEach((v, k) => {
    // a held weight is never rounded to zero (pack.KINDS keep), so every entry, exit and reversal at a sampled close
    // shows; a reversal goes from long to short (or back) with no flat close between
    const before = k ? w[k - 1] : 0;
    if (!before && v) entries.push(k);
    if (before && !v) exits.push(k);
    if (before * v < 0) flips.push(k);
  });
  const pick = (ks, y) => ({x: ks.map(k => x[k]), y: ks.map(k => y[k])});
  const traces = [tr(u.price, 'y', state.asset + ' 价格（起点 = 1）', '#111827', {hovertemplate: hover('price')}),
    tr(u.contrib, 'y2', '对' + P.names[state.book] + '的累计贡献', '#1b9e77', {hovertemplate: hover('contrib')}),
    tr(w, 'y3', '持有权重', '#2166ac', {line: {shape: 'hv', color: '#2166ac', width: 1.4},
      hovertemplate: hover('weight', ' NAV')}),
    Object.assign({type: 'scatter', mode: 'markers', yaxis: 'y3', xaxis: 'x', name: '进场',
      marker: {symbol: 'triangle-up', size: 8, color: '#2166ac'}}, pick(entries, w)),
    Object.assign({type: 'scatter', mode: 'markers', yaxis: 'y3', xaxis: 'x', name: '离场',
      marker: {symbol: 'x', size: 8, color: '#e66101'}}, pick(exits, w)),
    Object.assign({type: 'scatter', mode: 'markers', yaxis: 'y3', xaxis: 'x', name: '反手',
      marker: {symbol: 'diamond', size: 7, color: '#7b3294'}}, pick(flips, w))];
  const extra = U.extra[state.book], lacking = U.listed.filter(f => !extra.includes(f));
  const label = f => U.labels[f] || f;
  const palette = ['#7570b3', '#e7298a', '#a6761d', '#66a61e'];
  const subs = Object.keys(SUBPANELS).filter(p => extra.some(f => U.panel[f] === p));
  // with no model output the note's panel still needs one trace, or Plotly drops its axis and puts the dates under
  // the price panel
  if (!subs.length) traces.push({type: 'scatter', x: [], y: [], yaxis: 'y4', xaxis: 'x', showlegend: false,
    hoverinfo: 'skip'});
  const axisOf = Object.fromEntries(subs.map((p, i) => [p, 'y' + (4 + i)]));
  U.listed.forEach((f, k) => {
    if (!extra.includes(f)) return;
    const c = palette[k % palette.length], p = U.panel[f];
    // a weight-like field reads on the held weight's axis: the target weight dotted, a trade thin
    if (p === 'weight') {
      const line = f === 'target_weight' ? {shape: 'hv', color: '#6b7280', width: 1.1, dash: 'dot'}
        : {shape: 'hv', color: c, width: 0.9};
      traces.push(tr(u[f], 'y3', label(f), line.color, {line: line, hovertemplate: hover(f, ' NAV')}));
    } else traces.push(tr(u[f], axisOf[p], label(f), c, {line: {shape: p === 'direction' ? 'hv' : 'linear', color: c,
      width: 1.3}, hovertemplate: hover(f)}));
  });
  const missing = lacking.length ? '（本组合没有：' + lacking.map(label).join('、') + '）' : '';
  const named = p => { const fs = extra.filter(f => U.panel[f] === p); return fs.length > 1 ? '：' + fs.map(label).join('、') : ''; };
  const weights = '持有权重' + (extra.includes('target_weight') ? '（实线）与目标权重（点线）' : '')
    + (extra.includes('trade') ? '、' + label('trade') : '') + '（▲ 进场，× 离场，◆ 反手）';
  const panels = [[240, state.asset + '（' + P.assetNames[state.asset] + '）价格，起点 = 1'],
    [200, '累计贡献（超过现金，加起来等于组合）'], [210, weights]].concat(subs.length
    ? subs.map((p, i) => [SUBPANELS[p].height, SUBPANELS[p].title + named(p) + (i ? '' : missing)])
    : [[120, lacking.length ? '这个组合没有模型输出（' + lacking.map(label).join('、') + ' 只在别的组合里有）' : '没有保存模型输出']]);
  // domains from pixel heights, top down, with room for each title above its panel
  const gap = 44, pad = 28, plot = panels.reduce((s, p) => s + p[0], 0) + gap * (panels.length - 1) + pad;
  let top = plot;
  const doms = panels.map(([h]) => { const d = [(top - h) / plot, top / plot]; top -= h + gap; return d; });
  const notes = panels.map(([, t], i) => title(t, doms[i][1]));
  const shapes = eventShapes(doms, [], notes);
  const layout = {height: plot + 95, margin: {l: 60, r: 30, t: 60, b: 35},
    template: 'plotly_white', legend: {orientation: 'h', y: 1.02, yanchor: 'bottom', x: 0, font: {size: 11}},
    hovermode: 'x unified', xaxis: Object.assign(xaxis(), {anchor: 'y' + panels.length}),
    yaxis: {domain: doms[0], type: 'log'}, yaxis2: {domain: doms[1], tickformat: '.1%'},
    yaxis3: {domain: doms[2], tickformat: '.1%'},
    // the note's panel when there is no model output; a sub-panel below replaces it with its own axis
    yaxis4: {domain: doms[3], showticklabels: false, showgrid: false, zeroline: false}, shapes: shapes,
    annotations: notes};
  subs.forEach((p, i) => {
    const seen = extra.filter(f => U.panel[f] === p).flatMap(f => Array.from(u[f]).filter(Number.isFinite));
    layout['yaxis' + (4 + i)] = Object.assign({domain: doms[3 + i]}, SUBPANELS[p].axis(seen.length ? seen : [0]));
  });
  // the intuition line of each sub-panel drawn (DX85), under the chart
  const why = $('under-why');
  if (why) {
    why.hidden = !subs.length;
    why.querySelectorAll('[data-panel]').forEach(el => { el.hidden = !subs.includes(el.dataset.panel); });
  }
  await draw($('stack'), traces, layout);
}
const stacked = () => (state.asset ? stackedAsset() : stackedBook());
async function drawCase(c) {
  const P = R(), {eq} = await curves(), h = await heat(state.book);
  const x = P.closes.slice(c.lo, c.hi + 1);
  const band = {type: 'rect', xref: 'x', x0: P.closes[c.peak], x1: P.closes[c.trough], yref: 'paper', y0: 0, y1: 1,
    fillcolor: '#6b7280', opacity: 0.16, line: {width: 0}, layer: 'below'};
  const traces = P.series.map(n => ({type: 'scatter', mode: 'lines', x: x,
    y: eq[n].slice(c.lo, c.hi + 1).map(v => v / eq[n][c.lo]), name: P.names[n],
    visible: P.visible[n] ? true : 'legendonly',
    line: {color: color(P, n), width: P.bold.includes(n) ? 1.8 : 1.2}}));
  await draw($(state.run + 'line' + c.id), traces, {height: 330, margin: {l: 50, r: 20, t: 10, b: 30},
    template: 'plotly_white', shapes: [band], legend: {orientation: 'h', y: -0.12, font: {size: 11}},
    yaxis: {title: {text: '窗口起点 = 1'}}, xaxis: {type: 'date'}});
  const last = Math.min(c.hi + 1, P.pos.length), g = groupMarks('y');
  const cut = row => row.slice(c.lo, last);
  [c.peak, c.trough].forEach(k => g.shapes.push(...marker(P.closes[k], 'paper', 0, 1)));
  const tall = Math.max(360, 9 * P.tickers.length);
  await draw($(state.run + 'heat' + c.id), [heatTrace(P.pos.slice(c.lo, last), h.z.map(cut), h.w.map(cut))],
    {height: tall, margin: {l: 55, r: 30, t: 28, b: 30}, template: 'plotly_white', xaxis: {type: 'date'},
    yaxis: yTickers(), shapes: g.shapes, annotations: g.notes,
    title: {text: '窗口内仓位：' + P.names[state.book], font: {size: 12}}});
}
let observer = null;
function caseSection() {
  const P = R(), tall = Math.max(360, 9 * P.tickers.length);
  if (observer) observer.disconnect();
  $('cases').innerHTML = P.cases.map(c => '<div class="panel" id="' + state.run + 'case' + c.id + '" data-id="' + c.id
    + '"><h3 data-basis="' + c.basis + '">' + c.title + '</h3><p>' + c.note + '</p><ul>'
    + c.sentences.map(s => '<li>' + s + '</li>').join('') + '</ul>' + c.table
    + '<div id="' + state.run + 'line' + c.id + '" class="chart" data-basis="' + c.basis + '" style="min-height:330px"></div>'
    + '<div id="' + state.run + 'heat' + c.id + '" class="chart" data-basis="' + c.basis + '" style="min-height:' + tall
    + 'px"></div></div>').join('');
  const render = c => drawCase(c).catch(fail);
  if (!('IntersectionObserver' in window)) { P.cases.forEach(render); return; }
  observer = new IntersectionObserver(entries => entries.forEach(e => {
    if (!e.isIntersecting) return;
    observer.unobserve(e.target);
    render(P.cases.find(c => String(c.id) === e.target.dataset.id));
  }), {rootMargin: '600px'});
  P.cases.forEach(c => observer.observe($(state.run + 'case' + c.id)));
}
async function mlCharts() {
  const M = R().ml;
  if (!M) return;
  for (const [id, fig] of Object.entries(M.figures)) {
    if ($(id)) await draw($(id), fig.data, Object.assign({template: 'plotly_white'}, fig.layout));
  }
}
function assetSelectors() {
  const P = R();
  if (!P.under || !$('aclass')) return;
  const classes = P.groups.map(g => g[0]);
  $('aclass').innerHTML = '<option value="">整个组合</option>' + classes.map(c => '<option>' + c + '</option>').join('');
  $('asset').innerHTML = '';
  $('asset').disabled = true;
  $('aclass').onchange = e => {
    const c = e.target.value;
    if (!c) { state.asset = ''; $('asset').innerHTML = ''; $('asset').disabled = true; stacked().catch(fail); return; }
    const members = P.tickers.filter(t => P.assetClass[t] === c);
    $('asset').innerHTML = members.map(t => '<option value="' + t + '">' + t + ' ' + P.assetNames[t] + '</option>').join('');
    $('asset').disabled = false;
    state.asset = members[0];
    stacked().catch(fail);
  };
  $('asset').onchange = e => { state.asset = e.target.value; stacked().catch(fail); };
}
async function showRun() {
  const P = R();
  if (P.text) { Object.assign(P, JSON.parse(new TextDecoder().decode(await un(P.text)))); delete P.text; }
  if (!P.books.some(b => b.id === state.book)) state.book = P.books[0].id;
  state.asset = '';
  $('book').innerHTML = P.books.map(b => '<option value="' + b.id + '"' + (b.id === state.book ? ' selected' : '')
    + '>' + b.name + '</option>').join('');
  for (const k of ['stats', 'ml', 'derivation', 'sampled', 'controls']) if ($(k)) $(k).innerHTML = P.html[k] || '';
  $('eventlist').innerHTML = P.events.map(e => '<b>' + e.id + '</b> ' + e.name + '（' + e.peak + ' → ' + e.trough
    + '，SPY ' + (100 * e.spy_return).toFixed(1) + '%）').join('；');
  assetSelectors();
  await mlCharts();
  await stacked();
  caseSection();
}
function runButtons() {
  const el = $('runs'); el.innerHTML = '';
  if (Object.keys(PAGE).length < 2) return;
  Object.keys(PAGE).forEach(k => {
    const b = document.createElement('button'); b.textContent = PAGE[k].title;
    b.className = state.run === k ? 'on' : '';
    b.onclick = () => { state.run = k; runButtons(); showRun().catch(fail); };
    el.appendChild(b);
  });
}
function fail(err) {
  const el = $('loading') || $('stats');
  el.textContent = '页面出错：' + err + '。这个页面要用浏览器自带的 DecompressionStream 解压数据：'
    + 'Chrome / Edge 80+、Firefox 113+、Safari 16.4+ 都有，请换一个新一点的浏览器打开。';
}
// the run bar sticks just below the banner, whatever height the banner wraps to
function bannerHeight() {
  const b = $('source-banner');
  if (b) document.documentElement.style.setProperty('--banner-h', b.offsetHeight + 'px');
}
window.addEventListener('resize', bannerHeight);
bannerHeight();
(async () => {
  try {
    if (typeof DecompressionStream === 'undefined') throw new Error('这个浏览器没有 DecompressionStream');
    for (const P of Object.values(PAGE)) { P.closes = days(P.closes); P.pos = P.pos ? days(P.pos) : P.closes.slice(0, -1); }
    const code = new TextDecoder().decode(await un(PLOTLY));
    const s = document.createElement('script'); s.textContent = code; document.head.appendChild(s);
    $('book').onchange = e => { state.book = e.target.value; stacked().catch(fail); caseSection(); };
    runButtons();
    await showRun();
    $('loading').remove();
    document.body.dataset.ready = '1';
  } catch (err) { fail(err); }
})();
