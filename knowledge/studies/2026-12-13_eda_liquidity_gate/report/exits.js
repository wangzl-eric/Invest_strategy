// The 28 exits of the pair, in Chinese. EXITS: one entry per exit, one value per calendar day, null = a closed day.
const DAY = 864e5;
const $ = id => document.getElementById(id);
const narrow = () => innerWidth < 620;
const iso = ms => new Date(ms).toISOString().slice(0, 10);
const config = {responsive: true, displaylogo: false, displayModeBar: false, doubleClick: 'reset', showSendToCloud: false};
const font = {family: 'system-ui,"PingFang SC",sans-serif', size: 12, color: '#666'};
const LINES = {mix: ['替身组合', '#191919', 2.5], core: ['核心底仓', '#f47230', 1.5], b6040: ['60/40', '#8d8d8d', 1.3], spy: ['SPY', '#257de0', 1.3]};

// one exit, day by day: a calendar axis, a dot on each trading day, nothing drawn across a closed day
function draw(t) {
  const small = narrow(), len = t.open.length, from = Date.parse(t.start);
  const x = t.open.map((_, i) => iso(from + i * DAY)), at = d => Math.round((Date.parse(d) - from) / DAY);
  // panels from top to bottom: height in pixels, rows of legend
  const rows = [[small ? 210 : 230, small && t.path.core ? 2 : 1], [85, 0], [85, 0], [110, 1]];
  const top = 24, bottom = 38, tall = rows.reduce((n, [h, l]) => n + h + 26 + 20 * l, 0), dom = [];
  let y = tall;
  for (const [h, l] of rows) { y -= 26 + 20 * l; dom.push([Math.max(0, (y - h) / tall), y / tall]); y -= h; }
  const trace = (ys, name, color, i, width = 1.6) => ({
    type: 'scatter', mode: 'lines+markers', connectgaps: false, x, y: ys, name, yaxis: i ? `y${i + 1}` : 'y', legend: i ? `legend${i + 1}` : 'legend',
    line: {color, width}, marker: {color, size: len > 90 ? 3 : 4.5}, hovertemplate: '%{y}',
  });
  const low = t.path.mix[at(t.low)];
  const data = [
    ...Object.entries(t.path).map(([k, v]) => trace(v, LINES[k][0], LINES[k][1], 0, LINES[k][2])),
    {type: 'scatter', mode: 'markers', x: [t.low], y: [low], name: '最低点', yaxis: 'y', legend: 'legend', marker: {color: '#ec4647', size: 12, symbol: 'triangle-down'}, hoverinfo: 'skip'},
    {...trace(t.curve, 'VIX ÷ VIX3M', '#191919', 1), showlegend: false},
    {...trace(t.dollar, '美元指数', '#008a17', 2), showlegend: false},
    trace(t.reading, '美元的读数', '#008a17', 3), trace(t.both, '美元和 VIX 曲线的平均', '#191919', 3),
  ];
  const edge = i => iso(from + (i - 1) * DAY) + ' 12:00', mid = i => x[i] + ' 12:00';
  const shapes = t.open.flatMap((o, i) => o ? [] : dom.map(([y0, y1]) => ({type: 'rect', yref: 'paper', y0, y1, x0: edge(i), x1: mid(i), fillcolor: '#fff', line: {width: 0}, layer: 'below'})));
  for (const [y0, y1] of dom) {
    shapes.push({type: 'rect', yref: 'paper', y0, y1, x0: t.on, x1: t.back, fillcolor: 'rgba(37,125,224,.10)', line: {width: 0}, layer: 'below'});
    for (const [d, color, dash] of [[t.low, '#ec4647', 'dot'], [t.on, '#191919', 'solid'], [t.back, '#191919', 'dash']]) shapes.push({type: 'line', yref: 'paper', y0, y1, x0: d, x1: d, line: {color, width: 1.5, dash}});
  }
  const level = (v, i, dash) => shapes.push({type: 'line', xref: 'paper', x0: 0, x1: 1, yref: i ? `y${i + 1}` : 'y', y0: v, y1: v, line: {color: '#666', width: 1, dash}});
  level(0, 0, 'solid'); level(1, 1, 'solid'); level(0.8, 3, 'solid'); level(0.5, 3, 'dot');
  const room = Math.max(4, Math.floor(($(`p${t.no}`).clientWidth - 70) / 46)), step = Math.max(1, Math.ceil(len / room / 7));
  const ticks = x.filter((d, i) => new Date(d + 'T00:00Z').getUTCDay() === 1 && Math.floor(i / 7) % step === 0);
  const axis = i => ({gridcolor: '#dfe3e8', zeroline: false, automargin: true, fixedrange: true, domain: dom[i], nticks: i ? 4 : 6});
  const legend = i => ({orientation: 'h', x: 0, xanchor: 'left', y: dom[i][1] + 1 / tall, yanchor: 'bottom', font: {size: 11.5, color: '#191919'}, bgcolor: 'rgba(0,0,0,0)', itemsizing: 'constant', tracegroupgap: 0});
  const head = (i, text) => ({xref: 'paper', yref: 'paper', x: 0, y: dom[i][1] + (20 * rows[i][1] + 2) / tall, xanchor: 'left', yanchor: 'bottom', text: `<b>${text}</b>`, showarrow: false, font: {size: 12, color: '#191919'}});
  const note = (d, text, xanchor) => ({x: d, y: 0, yref: 'paper', yanchor: 'bottom', xanchor, text, showarrow: false, font: {size: 11, color: '#191919'}, bgcolor: 'rgba(255,255,255,.85)'});
  const tag = (v, text) => ({xref: 'paper', x: 1, yref: 'y4', y: v, xanchor: 'right', yanchor: 'bottom', text, showarrow: false, font: {size: 10.5, color: '#666'}, bgcolor: 'rgba(255,255,255,.75)'});
  Plotly.react(`p${t.no}`, data, {
    template: 'none', height: tall + top + bottom, margin: {l: 48, r: 12, t: top, b: bottom}, font,
    hoverlabel: {bgcolor: '#fff', bordercolor: '#e7e7e7', font: {color: '#191919', size: 12}, align: 'left'},
    paper_bgcolor: '#fff', plot_bgcolor: '#f1f3f6', hovermode: 'x unified', hoversubplots: 'axis', dragmode: small ? false : 'zoom',
    showlegend: true, legend: legend(0), legend4: legend(3),
    xaxis: {type: 'date', range: [edge(0), mid(len - 1)], showgrid: false, anchor: 'y4', tickvals: ticks, ticktext: ticks.map(d => d.slice(5)), hoverformat: '%Y-%m-%d'},
    yaxis: {...axis(0), ticksuffix: '%'}, yaxis2: axis(1), yaxis3: axis(2), yaxis4: {...axis(3), range: [0, 1.06], tickvals: [0, 0.5, 0.8, 1]},
    shapes, annotations: [
      note(t.on, '报警', 'right'), note(t.back, '买回', 'left'),
      head(0, 'A　累计赚亏，报警日收盘 = 0'), head(1, 'B　VIX ÷ VIX3M，到 1 就是倒挂'), head(2, 'C　美元指数'), head(3, 'D　读数：以往有多大比例的日子更低'),
      tag(0.8, '美元到 0.80 才报警'), tag(0.5, '平均低于 0.50 买回'),
    ],
  }, config);
}

async function start() {
  const bytes = Uint8Array.from(atob(PLOTLY), c => c.charCodeAt(0));
  const script = document.createElement('script');
  script.textContent = await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
  document.head.append(script);
  const by = Object.fromEntries(EXITS.map(t => [t.no, t])), drawn = new Set();
  const see = new IntersectionObserver(list => {  // a chart is drawn when it comes near the screen
    for (const e of list) if (e.isIntersecting && !drawn.has(e.target.dataset.no)) { drawn.add(e.target.dataset.no); draw(by[e.target.dataset.no]); }
  }, {rootMargin: '1200px'});
  const cards = [...document.querySelectorAll('.exit')];
  for (const c of cards) see.observe(c);
  const show = kind => {
    for (const c of cards) c.hidden = kind !== 'all' && c.dataset.kind !== kind;
    for (const r of document.querySelectorAll('tr[data-kind]')) r.hidden = kind !== 'all' && r.dataset.kind !== kind;
    $('shown').textContent = `现在显示 ${cards.filter(c => !c.hidden).length} 次。`;
  };
  for (const i of document.querySelectorAll('input[name=kind]')) i.addEventListener('change', () => show(i.value));
  for (const a of document.querySelectorAll('a[href^="#e"]')) a.addEventListener('click', () => {  // a link to a hidden chart shows it
    if ($(a.getAttribute('href').slice(1)).hidden) { document.querySelector('input[name=kind][value=all]').checked = true; show('all'); }
  });
  show('all');
  let wait;
  addEventListener('resize', () => { clearTimeout(wait); wait = setTimeout(() => drawn.forEach(no => $(`e${no}`).hidden || draw(by[no])), 200); });
  document.body.dataset.ready = 'yes';
}
start().catch(e => {
  for (const el of document.querySelectorAll('.plot')) el.textContent = `这张图需要 2023 年以后的浏览器（${e}）。数字在每张图下面的一行字和表里都有。`;
});
