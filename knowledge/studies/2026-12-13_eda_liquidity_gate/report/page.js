// IDEA-093 page, in Chinese. FIGS: name -> figure. CHOICES: chart -> choice -> figure. DAYS: one value per calendar day,
// null = a closed day. CASES: the stretches the day-by-day chart can show.
const DAY = 864e5;
const $ = id => document.getElementById(id);
const narrow = () => innerWidth < 620;
const config = {
  responsive: true, displaylogo: false, displayModeBar: false, doubleClick: 'reset',
  showSendToCloud: false,  // Plotly's share button would upload the page's numbers
};
const iso = ms => new Date(ms).toISOString().slice(0, 10);
const first = Date.parse(DAYS.start);
const at = d => Math.round((Date.parse(d) - first) / DAY);
const font = {family: 'system-ui,"PingFang SC",sans-serif', size: 12, color: '#666'};
const hover = {bgcolor: '#fff', bordercolor: '#e7e7e7', font: {color: '#191919', size: 12}, align: 'left'};
const signed = (v, n = 1) => `${v > 0 ? '+' : ''}${v.toFixed(n)}%`.replace('-', '−').replace(/^[+−](0\.0*%)$/, '$1');

async function plot(id, fig, calm = true) {
  const {data, layout} = structuredClone(fig);
  if (narrow() && calm) layout.dragmode = false;  // a finger scrolls the page instead of zooming
  if (narrow()) for (const a of layout.annotations ?? []) if (a.name === 'when') a.text = a.text.slice(0, 4);  // the year alone fits a phone
  await Plotly.react(id, data, layout, config);
}

function pick(group, act) {
  for (const i of document.querySelectorAll(`input[name=${group}]`)) i.addEventListener('change', () => act(i.value));
}
const chosen = group => document.querySelector(`input[name=${group}]:checked`).value;

// the recorded books, 60/40 and SPY: the tables of both scales for one window; the chart is book_chart's own
function curves() {
  for (const scale of ['vol10', 'dd10']) {
    const s = CURVES[`${scale}|${chosen('window')}`];
    $(`${scale}-table`).innerHTML = s.table;
  }
  for (const el of document.querySelectorAll('[data-window]')) el.hidden = el.dataset.window !== chosen('window');
  dispatchEvent(new Event('resize'));  // a chart drawn while hidden has no width
}

// readings through time, with the out spells of one gate shaded
const HUES = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17'];
let dates = null;
// over many years a line broken at every weekend is unreadable: gaps are joined until the view is under 500 days
const wide = () => {
  const r = $('signs').layout?.xaxis?.range;
  return !r || Date.parse(r[1]) - Date.parse(r[0]) > 500 * DAY;
};
function signs() {
  const group = $('group').value, gate = chosen('gate');
  if (!dates) dates = DAYS.open.map((_, i) => iso(first + i * DAY));
  const keys = DAYS.groups[group];
  const data = keys.map((k, i) => ({
    type: 'scatter', mode: 'lines', connectgaps: wide(), x: dates, y: DAYS.series[k], name: DAYS.names[k] + (i === 0 && group !== 'all' ? '（这一项）' : ''),
    line: {color: i === 0 ? '#191919' : HUES[i - 1], width: i === 0 ? 1.8 : 1}, opacity: i === 0 ? 1 : 0.85,
    visible: group === 'all' && i > 0 ? 'legendonly' : true, hovertemplate: '%{y:.2f}',
  }));
  const shapes = DAYS.spells[gate].map(([a, b]) => ({type: 'rect', yref: 'paper', y0: 0, y1: 1, x0: a, x1: b, fillcolor: '#cce3fd', line: {width: 0}, layer: 'below'}));
  for (const [y, dash] of [[0.8, 'solid'], [0.5, 'dot']]) shapes.push({type: 'line', xref: 'paper', x0: 0, x1: 1, y0: y, y1: y, line: {color: '#666', width: 1, dash}, layer: 'below'});
  const tag = (y, text) => ({xref: 'paper', x: 1, y, text, showarrow: false, xanchor: 'right', yanchor: 'bottom', font: {size: 11, color: '#666'}, bgcolor: 'rgba(255,255,255,.8)'});
  Plotly.react('signs', data, {
    template: 'none', height: narrow() ? 430 : 400, margin: {l: 46, r: 14, t: narrow() ? 110 : 60, b: 36}, font, hoverlabel: hover,
    paper_bgcolor: '#fff', plot_bgcolor: '#fff', hovermode: 'x unified', dragmode: narrow() ? false : 'zoom', uirevision: 'signs',
    showlegend: true, legend: {orientation: 'h', x: 0, y: 1.02, yanchor: 'bottom', font: {color: '#191919'}},
    xaxis: {type: 'date', showgrid: false, linecolor: '#b4b4b4', hoverformat: '%Y-%m-%d', tickformatstops: [{dtickrange: [null, 'M1'], value: '%Y-%m-%d'}, {dtickrange: ['M1', 'M6'], value: '%Y-%m'}, {dtickrange: ['M12', null], value: '%Y'}]},
    yaxis: {title: {text: '读数：以往有多大比例的日子更平静', font: {size: 11}}, range: [0, 1.02], gridcolor: '#e7e7e7', zeroline: false, fixedrange: true},
    shapes, annotations: [tag(0.8, '到 0.80 报警'), tag(0.5, '降到 0.50 以下买回')],
  }, config);
  const s = DAYS.spells[gate], out = s.reduce((n, r) => n + r[2], 0);
  $('signs-note').textContent = `蓝色的底：这条规则在外面的日子。2008 年 6 月到 2021 年底一共 ${s.length} 次报警，${out} 个交易日。拖动可以放大，双击还原。放大到 500 天以内时，休市日显示成断口。`;
}

// one exit or one squeeze, day by day: a calendar axis, a dot on each trading day, nothing drawn across a closed day
function stretch() {
  const group = $('which').value, t = CASES[group][+$('case').value], alarm = group !== 'squeeze', small = narrow();
  const on = at(t.on), back = at(t.back), from = Math.max(0, on - 21), to = Math.min(DAYS.open.length - 1, back + 21), len = to - from + 1;
  const x = Array.from({length: len}, (_, i) => iso(first + (from + i) * DAY));
  const open = DAYS.open.slice(from, to + 1), cut = s => s.slice(from, to + 1), dots = open.filter(Boolean).length;

  const price = Object.fromEntries(Object.keys(DAYS.price).map(k => [k, cut(DAYS.price[k]).map(v => v === null ? null : +(100 * v / DAYS.price[k][on]).toFixed(1))]));
  price['60/40'] = price.SPY.map((v, i) => v === null ? null : +(0.6 * v + 0.4 * price.IEF[i]).toFixed(1));
  // what each class added to the mix, compounded through the window and set to zero at the exit
  const classes = Object.keys(DAYS.classes), sum = Object.fromEntries(classes.map(k => [k, 0])), run = [];
  let value = 1, anchor = null;
  for (let i = from; i <= to; i++) {
    if (DAYS.part.stocks[i] === null) { run.push(null); continue; }
    const before = value;
    for (const k of classes) { sum[k] += before * DAYS.part[k][i]; value += before * DAYS.part[k][i] / 100; }
    run.push({...sum});
    if (i === on) anchor = {...sum, value};
  }
  const part = k => run.map(r => r === null ? null : +((r[k] - anchor[k]) / anchor.value).toFixed(2));
  const parts = Object.fromEntries(classes.map(k => [k, part(k)]));
  const whole = run.map((r, i) => r === null ? null : +classes.reduce((n, k) => n + parts[k][i], 0).toFixed(2));

  // panels from top to bottom, in pixels: room for a heading and its legend, then the plot
  const rows = [[small ? 250 : 270, small ? 3 : 1], [small ? 190 : 200, small ? 2 : 1], [80, 0], [95, 1], [78, 0]];
  const top = 26, bottom = 40, tall = rows.reduce((n, [h, l]) => n + h + 24 + 20 * l, 0), dom = [];
  let y = tall;
  for (const [h, l] of rows) { y -= 24 + 20 * l; dom.push([Math.max(0, (y - h) / tall), y / tall]); y -= h; }
  const legend = i => ({orientation: 'h', x: 0, xanchor: 'left', y: dom[i][1] + 1 / tall, yanchor: 'bottom', font: {size: 11.5, color: '#191919'}, bgcolor: 'rgba(0,0,0,0)', itemsizing: 'constant', tracegroupgap: 0});
  const trace = (ys, name, color, i, unit = '', width = 1.5) => ({
    type: 'scatter', mode: 'lines+markers', connectgaps: false, x, y: ys, name, yaxis: i ? `y${i + 1}` : 'y', legend: i ? `legend${i + 1}` : 'legend',
    line: {color, width}, marker: {color, size: len > 90 ? 3 : 5}, hovertemplate: `%{y}${unit}`,
  });
  const gates = Object.entries(DAYS.gates);
  const data = [
    ...Object.entries(price).map(([k, v]) => trace(v, k, DAYS.colors[k] ?? '#8d8d8d', 0)),
    trace(whole, '整本', '#ec4647', 1, '%', 2.5), ...classes.map(k => trace(parts[k], DAYS.classes[k][0], DAYS.classes[k][1], 1, '%')),
    {...trace(cut(DAYS.curve), 'VIX ÷ VIX3M', '#191919', 2), showlegend: false},
    trace(cut(DAYS.series.dollar), '美元指数', '#008a17', 3), trace(cut(DAYS.series.average), '五个信号平均', '#191919', 3),
    ...gates.map(([g, name], i) => ({type: 'scatter', mode: 'lines', connectgaps: false, showlegend: false, x, y: cut(DAYS.out[g]).map(v => v ? gates.length - i : null), name, yaxis: 'y5', line: {color: g === group ? '#191919' : '#8d8d8d', width: 8}, hovertemplate: '空仓'})),
  ];
  const missing = data.slice(0, -gates.length).reduce((n, s) => n + s.y.filter((v, i) => open[i] && v === null).length, 0);

  const edge = i => iso(Date.parse(x[0]) + (i - 1) * DAY) + ' 12:00', mid = i => x[i] + ' 12:00';
  const band = (i, color) => dom.map(([y0, y1]) => ({type: 'rect', yref: 'paper', y0, y1, x0: edge(i), x1: mid(i), fillcolor: color, line: {width: 0}, layer: 'below'}));
  const level = (v, i, dash) => ({type: 'line', xref: 'paper', x0: 0, x1: 1, yref: `y${i + 1}`, y0: v, y1: v, line: {color: '#666', width: 1, dash}});
  const shapes = open.flatMap((o, i) => o ? [] : band(i, '#fff'));
  for (const d of DAYS.squeeze_days) { const i = at(d) - from; if (i >= 0 && i < len) shapes.push(...band(i, 'rgba(236,70,71,.16)')); }
  for (const [d, dash] of [[t.on, 'solid'], [t.back, 'dash']]) for (const [y0, y1] of dom) shapes.push({type: 'line', yref: 'paper', y0, y1, x0: d, x1: d, line: {color: '#191919', width: 1.5, dash}});
  shapes.push(level(0, 1, 'solid'), level(1, 2, 'solid'), level(0.8, 3, 'solid'), level(0.5, 3, 'dot'));
  const room = Math.max(4, Math.floor(($('day-by-day').clientWidth - 80) / 46)), step = Math.max(1, Math.ceil(len / room / 7));
  const ticks = x.filter((d, i) => new Date(d + 'T00:00Z').getUTCDay() === 1 && Math.floor(i / 7) % step === 0);
  const axis = i => ({gridcolor: '#dfe3e8', zeroline: false, automargin: true, fixedrange: true, domain: dom[i]});
  const head = (i, text) => ({xref: 'paper', yref: 'paper', x: 0, y: dom[i][1] + (20 * rows[i][1] + 2) / tall, xanchor: 'left', yanchor: 'bottom', text: `<b>${text}</b>`, showarrow: false, font: {size: 12, color: '#191919'}});
  const note = (d, text, xanchor) => ({x: d, y: 0, yref: 'paper', yanchor: 'bottom', xanchor, text, showarrow: false, font: {size: 11, color: '#191919'}, bgcolor: 'rgba(255,255,255,.85)'});
  Plotly.react('day-by-day', data, {
    template: 'none', height: tall + top + bottom, margin: {l: 52, r: 14, t: top, b: bottom}, font, hoverlabel: hover,
    paper_bgcolor: '#fff', plot_bgcolor: '#f1f3f6', hovermode: 'x unified', hoversubplots: 'axis', dragmode: small ? false : 'zoom',
    showlegend: true, legend: legend(0), legend2: legend(1), legend4: legend(3),
    xaxis: {type: 'date', range: [edge(0), mid(len - 1)], showgrid: false, anchor: 'y5', tickvals: ticks, ticktext: ticks.map(d => d.slice(5)), hoverformat: '%Y-%m-%d'},
    yaxis: axis(0), yaxis2: {...axis(1), ticksuffix: '%'}, yaxis3: axis(2), yaxis4: {...axis(3), range: [0, 1.04], tickvals: [0, 0.5, 0.8]},
    yaxis5: {...axis(4), range: [-0.5, gates.length + 0.6], tickvals: gates.map((_, i) => gates.length - i), ticktext: gates.map(([, name]) => name), tickfont: {size: 11, color: '#191919'}},
    shapes, annotations: [
      note(t.on, alarm ? '收盘报警' : '第一天', 'right'), note(t.back, alarm ? '收盘后买回' : '最低收盘', 'left'),
      head(0, `A　含分红的价格，${alarm ? '报警日' : '第一天'} = 100`), head(1, `B　各类资产让替身组合赚或亏了多少，从${alarm ? '退出' : '第一天'}算起`),
      head(2, 'C　VIX ÷ VIX3M，到 1 就是倒挂'), head(3, 'D　读数：以往有多大比例的日子更平静'), head(4, 'E　每条规则空仓的日子'),
    ],
  }, config);
  $('case-title').textContent = `图 ${VIEW}-${t.no}　${t.news}：${x[0]} 到 ${x.at(-1)}，${len} 个日历日，${dots} 个交易日，每条线 ${dots} 个点${missing ? `，交易日缺 ${missing} 个值` : ''}`;
  if (!alarm) {
    $('case-text').textContent = t.note;
    $('case-table').innerHTML = '';
    return;
  }
  const b = t.before, p = t.paid, lost = t.fell < 0
    ? `又跌了 ${(-t.fell).toFixed(1)}%，第 ${t.to_low} 个交易日见底，到买回反弹 ${t.rose.toFixed(1)}%`
    : `没有再跌，到买回涨了 ${t.rose.toFixed(1)}%`;
  $('case-text').innerHTML = `<b>${t.kind}，整本 ${signed(p.whole)}。</b>报警那天收盘，替身组合已经比近 63 日的高点低 ${(-t.behind).toFixed(1)}%。退出以后${lost}。在外面 ${t.sessions} 个交易日，来回成本 ${t.cost.toFixed(2)}%。`
    + `报警前十个交易日：美元 ${signed(b.dollar)}，欧元 ${signed(b.euro)}，日元 ${signed(b.yen)}，黄金 ${signed(b.gold)}，IEF ${signed(b.treasuries)}，SPY ${signed(b.stocks)}。`;
  const head2 = ['这次退出赚或亏', ...classes.map(k => DAYS.classes[k][0]), '整本', '四只基金', '核心底仓', '趋势底仓'];
  const cells = [...classes.map(k => signed(p[k])), `<b>${signed(p.whole)}</b>`, `<b>${signed(p.credit_tips)}</b>`, ...t.books.map(v => v === null ? '' : signed(v))];
  $('case-table').innerHTML = `<div class="scroll"><table class="scopes"><thead><tr>${head2.map((h, i) => `<th${i ? ' class=n' : ''}>${h}</th>`).join('')}</tr></thead><tbody><tr><td>占整本，三倍成本</td>${cells.map(c => `<td class=n>${c}</td>`).join('')}</tr></tbody></table></div>`;
}

function fill_cases(n) {
  const group = $('which').value, select = $('case');
  select.replaceChildren(...CASES[group].map((t, i) => new Option(`${VIEW}-${t.no}　${t.on}　${group === 'squeeze' ? '' : `${t.kind} ${signed(t.paid.whole)}　`}${t.news}`, i)));
  select.value = n ?? 0;
  stretch();
}

async function start() {
  const bytes = Uint8Array.from(atob(PLOTLY), c => c.charCodeAt(0));
  const script = document.createElement('script');
  script.textContent = await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
  document.head.append(script);
  for (const s of document.querySelectorAll('script.late')) {  // book_chart's scripts wait for Plotly
    const run = document.createElement('script');
    run.textContent = s.textContent;
    s.replaceWith(run);
  }
  for (const t of document.querySelectorAll('table.chain,table.source')) {  // on a phone each row becomes a card: page.css
    const heads = [...t.tHead.rows[0].cells].map(c => c.textContent);
    for (const r of t.tBodies[0].rows) [...r.cells].forEach((c, i) => { c.dataset.head = heads[i]; });
  }
  for (const name of Object.keys(FIGS)) await plot(name, FIGS[name]);
  for (const name of Object.keys(CHOICES)) {
    await plot(name, CHOICES[name][chosen(name)]);
    pick(name, v => plot(name, CHOICES[name][v]));
  }
  $('which').addEventListener('change', () => fill_cases());
  $('case').addEventListener('change', stretch);
  for (const [id, move] of [['previous', -1], ['next', 1]]) {
    $(id).addEventListener('click', () => {
      const n = CASES[$('which').value].length;
      $('case').value = (+$('case').value + move + n) % n;
      stretch();
    });
  }
  fill_cases(CASES.pair.length - 1);
  for (const a of document.querySelectorAll('a[data-case]')) {  // a number in the tables opens that chart
    a.addEventListener('click', () => {
      const [group, n] = a.dataset.case.split(':');
      $('which').value = group;
      fill_cases(+n);
    });
  }
  const unfold = () => {  // a link may point into a closed block
    const el = location.hash && $(decodeURIComponent(location.hash.slice(1)));
    if (!el) return;
    for (let d = el.closest('details'); d; d = d.parentElement.closest('details')) d.open = true;
    const window_of = el.closest('[data-window]')?.dataset.window;  // or into the window that is not shown
    if (window_of && window_of !== chosen('window')) {
      document.querySelector(`input[name=window][value="${window_of}"]`).checked = true;
      curves();
    }
    el.scrollIntoView();
  };
  addEventListener('hashchange', unfold);
  signs();
  $('signs').on('plotly_relayout', () => {
    if ($('signs').data[0].connectgaps !== wide()) Plotly.restyle('signs', {connectgaps: wide()});
  });
  $('group').addEventListener('change', signs);
  pick('gate', signs);
  curves();
  pick('window', curves);
  for (const d of document.querySelectorAll('details')) {  // a chart drawn while its block was closed has no width
    d.addEventListener('toggle', () => { if (d.open) for (const el of d.querySelectorAll('.plot')) Plotly.Plots.resize(el); });
  }
  let wait;
  addEventListener('resize', () => { clearTimeout(wait); wait = setTimeout(stretch, 200); });
  unfold();
  document.body.dataset.ready = 'yes';
}
start().catch(e => {
  for (const el of document.querySelectorAll('.plot')) el.textContent = `这张图需要 2023 年以后的浏览器（${e}）。同样的数字在页面的表里都有。`;
});
