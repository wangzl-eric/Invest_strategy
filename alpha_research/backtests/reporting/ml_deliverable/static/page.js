// ml_deliverable/1 page script (G51). Ported from G50's page.py; every book, run and asset comes from the payload.
const un = async b64 => {
  const bytes = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Uint8Array(await new Response(stream).arrayBuffer());
};
const $ = id => document.getElementById(id);
const SCALE = [[0, '#e66101'], [0.25, '#f6a663'], [0.4974, '#fcd5ab'], [0.4975, '#e6e6e6'], [0.5025, '#e6e6e6'],
  [0.5026, '#bcd7ee'], [0.75, '#7aa8d2'], [1, '#2166ac']];
const run0 = Object.keys(PAGE)[0];
const state = {run: run0, book: PAGE[run0].books[0].id, asset: ''};
const cache = {};
const config = {responsive: true, displaylogo: false};
const R = () => PAGE[state.run];
const color = (P, n) => (P.colors[n] || '#444444');
async function floats(kind) {
  const key = state.run + kind;
  if (!cache[key]) {
    cache[key] = {};
    for (const n of R().series) cache[key][n] = Array.from(new Float32Array((await un(R()[kind][n])).buffer));
  }
  return cache[key];
}
async function heat(book) {
  const key = state.run + 'heat' + book, P = R();
  if (!cache[key]) {
    const flat = new Int8Array((await un(P.heat[book])).buffer), nt = P.pos.length;
    const z = P.tickers.map((_, i) => Array.from(flat.subarray(i * nt, (i + 1) * nt)));
    // z is a whole percent: of one equal slot (1/n of NAV) or of the book's largest weight
    const unit = P.scale === 'slot' ? P.neligible.map(n => 1 / (100 * n)) : P.pos.map(() => P.maxw[book]);
    const w = z.map(row => row.map((v, t) => v * unit[t]));
    cache[key] = {z, w};
  }
  return cache[key];
}
async function under(book, asset) {
  const key = state.run + 'u' + book + asset, U = R().under;
  if (!cache[key]) {
    const flat = new Float32Array((await un(U.books[book][asset])).buffer), m = U.idx.length;
    const out = {};
    // price, contribution and weight, then the model outputs this book has (others are left blank)
    U.fields.concat(U.extra[book]).forEach((f, k) => { out[f] = Array.from(flat.subarray(k * m, (k + 1) * m)); });
    cache[key] = out;
  }
  return cache[key];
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
async function stackedBook() {
  const P = R(), eq = await floats('eq'), dd = await floats('dd'), h = await heat(state.book);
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
  await Plotly.react($('stack'), traces, {height: 1750, margin: {l: 55, r: 30, t: 105, b: 35},
    template: 'plotly_white', legend: {orientation: 'h', y: 1.012, yanchor: 'bottom', x: 0, font: {size: 11}},
    hovermode: 'closest', xaxis: xaxis(), yaxis: {type: 'log', domain: top, title: {text: '净值'}},
    yaxis2: Object.assign(yTickers(), {domain: mid}), yaxis3: {domain: low, tickformat: '.0%'},
    shapes: shapes, annotations: notes}, config);
}
async function stackedAsset() {
  const P = R(), U = P.under, u = await under(state.book, state.asset);
  const x = U.idx.map(k => P.closes[k]);
  const doms = [[0.76, 1], [0.52, 0.72], [0.27, 0.48], [0.03, 0.23]];
  const tr = (y, axis, name, c, extra) => Object.assign({type: 'scatter', mode: 'lines', x: x, y: y, yaxis: axis,
    xaxis: 'x', name: name, line: {color: c, width: 1.4}, hovertemplate: '%{x}<br>%{y:.4f}<extra>' + name + '</extra>'},
    extra || {});
  const w = u.weight, entries = [], exits = [];
  w.forEach((v, k) => {
    const before = k ? w[k - 1] : 0;
    if (Math.abs(before) < 1e-12 && Math.abs(v) > 1e-12) entries.push(k);
    if (Math.abs(before) > 1e-12 && Math.abs(v) < 1e-12) exits.push(k);
  });
  const pick = (ks, y) => ({x: ks.map(k => x[k]), y: ks.map(k => y[k])});
  const traces = [tr(u.price, 'y', state.asset + ' 价格（起点 = 1）', '#111827'),
    tr(u.contrib, 'y2', '对' + P.names[state.book] + '的累计贡献', '#1b9e77', {hovertemplate: '%{x}<br>%{y:.2%}<extra>累计贡献</extra>'}),
    tr(w, 'y3', '持有权重', '#2166ac', {line: {shape: 'hv', color: '#2166ac', width: 1.4},
      hovertemplate: '%{x}<br>%{y:.2%} NAV<extra>持有权重</extra>'}),
    Object.assign({type: 'scatter', mode: 'markers', yaxis: 'y3', xaxis: 'x', name: '进场',
      marker: {symbol: 'triangle-up', size: 8, color: '#2166ac'}}, pick(entries, w)),
    Object.assign({type: 'scatter', mode: 'markers', yaxis: 'y3', xaxis: 'x', name: '离场',
      marker: {symbol: 'x', size: 8, color: '#e66101'}}, pick(exits, w))];
  const extra = U.extra[state.book], lacking = U.listed.filter(f => !extra.includes(f));
  const label = f => U.labels[f] || f;
  const palette = ['#7570b3', '#e7298a', '#a6761d', '#66a61e'];
  U.listed.forEach((f, k) => { if (extra.includes(f)) traces.push(tr(u[f], 'y4', label(f), palette[k % palette.length])); });
  const outputs = extra.length ? '仓位背后的模型输出：' + extra.map(label).join('、')
    + (lacking.length ? '（本组合没有：' + lacking.map(label).join('、') + '）' : '')
    : (lacking.length ? '这个组合没有模型输出（' + lacking.map(label).join('、') + ' 只在别的组合里有）' : '没有保存模型输出');
  const notes = [title(state.asset + '（' + P.assetNames[state.asset] + '）价格，起点 = 1', doms[0][1]),
    title('累计贡献（超过现金，加起来等于组合）', doms[1][1]), title('持有权重（▲ 进场，× 离场）', doms[2][1]),
    title(outputs, doms[3][1])];
  const shapes = eventShapes(doms, [], notes);
  await Plotly.react($('stack'), traces, {height: 1100, margin: {l: 60, r: 30, t: 60, b: 35},
    template: 'plotly_white', legend: {orientation: 'h', y: 1.02, yanchor: 'bottom', x: 0, font: {size: 11}},
    hovermode: 'x unified', xaxis: Object.assign(xaxis(), {anchor: 'y4'}),
    yaxis: {domain: doms[0], type: 'log'}, yaxis2: {domain: doms[1], tickformat: '.1%'},
    yaxis3: {domain: doms[2], tickformat: '.1%'}, yaxis4: {domain: doms[3]},
    shapes: shapes, annotations: notes}, config);
}
const stacked = () => (state.asset ? stackedAsset() : stackedBook());
async function drawCase(c) {
  const P = R(), eq = await floats('eq'), h = await heat(state.book);
  const x = P.closes.slice(c.lo, c.hi + 1);
  const band = {type: 'rect', xref: 'x', x0: P.closes[c.peak], x1: P.closes[c.trough], yref: 'paper', y0: 0, y1: 1,
    fillcolor: '#6b7280', opacity: 0.16, line: {width: 0}, layer: 'below'};
  const traces = P.series.map(n => ({type: 'scatter', mode: 'lines', x: x,
    y: eq[n].slice(c.lo, c.hi + 1).map(v => v / eq[n][c.lo]), name: P.names[n],
    visible: P.visible[n] ? true : 'legendonly',
    line: {color: color(P, n), width: P.bold.includes(n) ? 1.8 : 1.2}}));
  await Plotly.react($(state.run + 'line' + c.id), traces, {height: 330, margin: {l: 50, r: 20, t: 10, b: 30},
    template: 'plotly_white', shapes: [band], legend: {orientation: 'h', y: -0.12, font: {size: 11}},
    yaxis: {title: {text: '窗口起点 = 1'}}, xaxis: {type: 'date'}}, config);
  const last = Math.min(c.hi + 1, P.pos.length), g = groupMarks('y');
  const cut = row => row.slice(c.lo, last);
  [c.peak, c.trough].forEach(k => g.shapes.push(...marker(P.closes[k], 'paper', 0, 1)));
  const tall = Math.max(360, 9 * P.tickers.length);
  await Plotly.react($(state.run + 'heat' + c.id), [heatTrace(P.pos.slice(c.lo, last), h.z.map(cut), h.w.map(cut))],
    {height: tall, margin: {l: 55, r: 30, t: 28, b: 30}, template: 'plotly_white', xaxis: {type: 'date'},
    yaxis: yTickers(), shapes: g.shapes, annotations: g.notes,
    title: {text: '窗口内仓位：' + P.names[state.book], font: {size: 12}}}, config);
}
let observer = null;
function caseSection() {
  const P = R(), tall = Math.max(360, 9 * P.tickers.length);
  if (observer) observer.disconnect();
  $('cases').innerHTML = P.cases.map(c => '<div class="panel" id="' + state.run + 'case' + c.id + '" data-id="' + c.id
    + '"><h3>' + c.title + '</h3><p>' + c.note + '</p><ul>' + c.sentences.map(s => '<li>' + s + '</li>').join('')
    + '</ul>' + c.table + '<div id="' + state.run + 'line' + c.id + '" style="min-height:330px"></div>'
    + '<div id="' + state.run + 'heat' + c.id + '" style="min-height:' + tall + 'px"></div></div>').join('');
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
    if ($(id)) await Plotly.react($(id), fig.data, Object.assign({template: 'plotly_white'}, fig.layout), config);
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
  el.textContent = '页面出错：' + err + '。需要支持 DecompressionStream 的浏览器（Chrome 80+、Safari 16.4+）。';
}
(async () => {
  try {
    const code = new TextDecoder().decode(await un(PLOTLY));
    const s = document.createElement('script'); s.textContent = code; document.head.appendChild(s);
    $('book').onchange = e => { state.book = e.target.value; stacked().catch(fail); caseSection(); };
    runButtons();
    await showRun();
    $('loading').remove();
    document.body.dataset.ready = '1';
  } catch (err) { fail(err); }
})();
