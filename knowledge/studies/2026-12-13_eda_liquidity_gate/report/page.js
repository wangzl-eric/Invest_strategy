// IDEA-093 page. FIGS: name -> {data, layout}. SIGNS and EP hold values on calendar days; null = a closed day.
const DAY = 864e5;
const $ = id => document.getElementById(id);
const narrow = () => innerWidth < 620;
const config = {
  responsive: true, displaylogo: false, displayModeBar: false, doubleClick: 'reset',
  showSendToCloud: false,  // Plotly's share button would upload the page's numbers
};
const iso = ms => new Date(ms).toISOString().slice(0, 10);
const word = ms => new Date(ms).toLocaleDateString('en-GB', {day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC'});
const font = {family: 'system-ui,sans-serif', size: 12, color: '#666'};
const hover = {bgcolor: '#fff', bordercolor: '#e7e7e7', font: {color: '#191919', size: 12}, align: 'left'};

async function plot(id, fig, calm = true) {
  const {data, layout} = structuredClone(fig);
  if (narrow() && calm) layout.dragmode = false;  // a finger scrolls the page instead of zooming
  if (narrow()) for (const a of layout.annotations ?? []) if (a.name === 'when') a.text = a.text.slice(-4);  // the year alone fits a phone
  await Plotly.react(id, data, layout, config);
}

function pick(group, act) {
  for (const i of document.querySelectorAll(`input[name=${group}]`)) i.addEventListener('change', () => act(i.value));
}
const chosen = group => document.querySelector(`input[name=${group}]:checked`).value;

// the recorded books, 60/40 and SPY on one scale and one window
function curves() {
  for (const scale of ['vol10', 'dd10']) {
    const s = CURVES[`${scale}|${chosen('window')}`];
    plot(scale, s.figure);
    $(`${scale}-table`).innerHTML = s.table;
  }
  for (const el of document.querySelectorAll('[data-window]')) el.hidden = el.dataset.window !== chosen('window');
}

// readings through time, with the out spells of one gate shaded
const HUES = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17'];
let days = null;
// over many years a line broken at every weekend is unreadable: gaps are joined until the view is under 500 days
const wide = () => {
  const r = $('signs').layout?.xaxis?.range;
  return !r || Date.parse(r[1]) - Date.parse(r[0]) > 500 * DAY;
};
function signs() {
  const group = $('group').value, gate = chosen('gate'), first = Date.parse(SIGNS.start);
  if (!days) days = SIGNS.series.average.map((_, i) => iso(first + i * DAY));
  const keys = SIGNS.groups[group];
  const data = keys.map((k, i) => ({
    type: 'scatter', mode: 'lines', connectgaps: wide(), x: days, y: SIGNS.series[k], name: SIGNS.names[k] + (i === 0 && group !== 'all' ? ' (the sign)' : ''),
    line: {color: i === 0 ? '#191919' : HUES[i - 1], width: i === 0 ? 1.8 : 1}, opacity: i === 0 ? 1 : 0.85,
    visible: group === 'all' && i > 0 ? 'legendonly' : true, hovertemplate: '%{y:.2f}',
  }));
  const shapes = SIGNS.spells[gate].map(([a, b]) => ({type: 'rect', yref: 'paper', y0: 0, y1: 1, x0: a, x1: b, fillcolor: '#cce3fd', line: {width: 0}, layer: 'below'}));
  for (const [y, dash] of [[0.8, 'solid'], [0.5, 'dot']]) shapes.push({type: 'line', xref: 'paper', x0: 0, x1: 1, y0: y, y1: y, line: {color: '#666', width: 1, dash}, layer: 'below'});
  const tag = (y, text) => ({xref: 'paper', x: 1, y, text, showarrow: false, xanchor: 'right', yanchor: 'bottom', font: {size: 11, color: '#666'}, bgcolor: 'rgba(255,255,255,.8)'});
  Plotly.react('signs', data, {
    template: 'none', height: narrow() ? 430 : 400, margin: {l: 46, r: 14, t: narrow() ? 110 : 60, b: 36}, font, hoverlabel: hover,
    paper_bgcolor: '#fff', plot_bgcolor: '#fff', hovermode: 'x unified', dragmode: narrow() ? false : 'zoom', uirevision: 'signs',
    showlegend: true, legend: {orientation: 'h', x: 0, y: 1.02, yanchor: 'bottom', font: {color: '#191919'}},
    xaxis: {type: 'date', showgrid: false, linecolor: '#b4b4b4', hoverformat: '%a %-d %b %Y'},
    yaxis: {title: {text: 'reading: share of earlier days that were calmer', font: {size: 11}}, range: [0, 1.02], gridcolor: '#e7e7e7', zeroline: false, fixedrange: true},
    shapes, annotations: [tag(0.8, 'out at 0.80'), tag(0.5, 'back under 0.50')],
  }, config);
  const s = SIGNS.spells[gate], out = s.reduce((n, r) => n + r[2], 0);
  $('signs-note').textContent = `Shaded: the days this gate is out, ${s.length} alarms, ${out} sessions, June 2008 to December 2021. Drag to zoom, double-click to reset. Under 500 days the closed days show as gaps.`;
}

// one squeeze, day by day: a calendar axis, a dot on each trading day, nothing drawn across a closed day
function episode(n) {
  const t = EP.list[n], first = Date.parse(t.start), len = t.open.length;
  const x = t.open.map((_, i) => iso(first + i * DAY));
  const at = d => Math.round((Date.parse(d) - first) / DAY);
  const edge = i => iso(first + (i - 1) * DAY) + ' 12:00', mid = i => iso(first + i * DAY) + ' 12:00';
  const shapes = t.open.flatMap((o, i) => o ? [] : [{type: 'rect', yref: 'paper', y0: 0, y1: 1, x0: edge(i), x1: mid(i), fillcolor: '#fff', line: {width: 0}, layer: 'below'}]);
  for (const d of t.squeeze_days) shapes.push({type: 'rect', yref: 'paper', y0: 0, y1: 1, x0: edge(at(d)), x1: mid(at(d)), fillcolor: 'rgba(236,70,71,.13)', line: {width: 0}, layer: 'below'});
  for (const [d, dash] of [[t.first, 'solid'], [t.low, 'dash']]) shapes.push({type: 'line', yref: 'paper', y0: 0, y1: 1, x0: d, x1: d, line: {color: '#191919', width: 1.5, dash}});
  const small = narrow(), dots = t.open.filter(Boolean).length;
  const trace = (k, color, yaxis, name = k) => ({type: 'scatter', mode: 'lines+markers', connectgaps: false, x, y: t.series[k], name, yaxis, line: {color, width: 1.5}, marker: {color, size: len > 80 ? 3 : 5}, hovertemplate: '%{y}'});
  const gates = Object.entries(EP.gates);
  const away = gates.map(([g, name], i) => ({type: 'scatter', mode: 'lines', connectgaps: false, showlegend: false, x, y: t.out[g].map(v => v ? gates.length - i : null), name, yaxis: 'y4', line: {color: '#191919', width: 8}, hovertemplate: 'in cash'}));
  const data = [...Object.entries(EP.colors).map(([k, c]) => trace(k, c, 'y')), trace('dollar', '#008a17', 'y2', 'broad dollar'), trace('spread', '#ec4647', 'y3', 'Baa spread'), ...away];
  const room = Math.max(4, Math.floor(($('episode').clientWidth - 80) / 52)), step = Math.max(1, Math.ceil(len / room / 7));
  const ticks = x.filter((d, i) => new Date(d + 'T00:00Z').getUTCDay() === 1 && Math.floor(i / 7) % step === 0);
  const axis = domain => ({gridcolor: '#dfe3e8', zeroline: false, automargin: true, fixedrange: true, domain});
  const head = (y, text) => ({xref: 'paper', yref: 'paper', x: 0, y, xanchor: 'left', yanchor: 'bottom', text, showarrow: false, font: {size: 12, color: '#191919'}});
  const note = (d, text, xanchor) => ({x: d, y: 1, yref: 'paper', yanchor: 'bottom', xanchor, text, showarrow: false, font: {size: 11, color: '#191919'}});
  Plotly.react('episode', data, {
    template: 'none', height: small ? 700 : 720, margin: {l: 52, r: 14, t: small ? 108 : 78, b: 40}, font, hoverlabel: hover,
    paper_bgcolor: '#fff', plot_bgcolor: '#f1f3f6', hovermode: 'x unified', hoversubplots: 'axis', dragmode: small ? false : 'zoom',
    showlegend: true, legend: {orientation: 'h', x: 0, y: 1.04, yanchor: 'bottom', font: {color: '#191919'}},
    xaxis: {type: 'date', range: [edge(0), mid(len - 1)], showgrid: false, anchor: 'y4', tickvals: ticks, ticktext: ticks.map(d => new Date(d + 'T00:00Z').toLocaleDateString('en-GB', {day: 'numeric', month: 'short', timeZone: 'UTC'})), hoverformat: '%a %-d %b %Y'},
    yaxis: axis([0.57, 0.955]), yaxis2: axis([0.37, 0.51]), yaxis3: axis([0.19, 0.31]),
    yaxis4: {...axis([0, 0.13]), range: [0.4, gates.length + 0.6], tickvals: gates.map((_, i) => gates.length - i), ticktext: gates.map(([, name]) => name.replace('the ', '')), tickfont: {size: 11, color: '#191919'}},
    shapes, annotations: [
      note(t.first, 'first squeeze day', 'right'), note(t.low, small ? 'lowest close' : 'lowest close of the mix', 'left'),
      head(0.955, 'total return, first squeeze day = 100'), head(0.51, 'broad dollar, same day = 100'), head(0.31, 'Baa spread over ten-year Treasuries, points'), head(0.13, 'days each gate kept the book in cash'),
    ],
  }, config);
  $('episode-title').textContent = `${t.name}: ${word(first)} to ${word(first + (len - 1) * DAY)}, ${len} calendar days, ${dots} trading days`;
  $('episode-note').textContent = t.note;
}

async function start() {
  const bytes = Uint8Array.from(atob(PLOTLY), c => c.charCodeAt(0));
  const script = document.createElement('script');
  script.textContent = await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
  document.head.append(script);
  for (const name of Object.keys(FIGS)) await plot(name, FIGS[name]);
  const select = $('which');
  EP.list.forEach((t, i) => select.add(new Option(`${word(Date.parse(t.first))}: ${t.name}`, i)));
  select.value = EP.list.length - 1;
  select.addEventListener('change', () => episode(+select.value));
  episode(+select.value);
  signs();
  $('signs').on('plotly_relayout', () => {
    if ($('signs').data[0].connectgaps !== wide()) Plotly.restyle('signs', {connectgaps: wide()});
  });
  $('group').addEventListener('change', signs);
  pick('gate', signs);
  curves();
  pick('window', curves);
  let wait;
  addEventListener('resize', () => { clearTimeout(wait); wait = setTimeout(() => episode(+select.value), 200); });
  document.body.dataset.ready = 'yes';
}
start().catch(e => {
  for (const el of document.querySelectorAll('.plot')) el.textContent = `This chart needs a browser from 2023 or later (${e}). The tables on this page hold the same numbers.`;
});
