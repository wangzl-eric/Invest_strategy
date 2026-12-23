// IDEA-089 page. FIGS: name -> {data, layout, variants}. EP: closes on calendar days; null = a closed day.
const DAY = 864e5;
const $ = id => document.getElementById(id);
const narrow = () => innerWidth < 620;
const config = {
  responsive: true, displaylogo: false, displayModeBar: false, doubleClick: 'reset',
  showSendToCloud: false,  // Plotly's share button would upload the book's saved numbers
};
const signed = (v, n = 2) => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(n);
const iso = ms => new Date(ms).toISOString().slice(0, 10);
const word = ms => new Date(ms).toLocaleDateString('en-GB', {day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC'});

const PHONE = {
  payoff: {'xaxis.tickfont.size': 8, 'margin.b': 70},
  after: {'margin.r': 8, 'xaxis.range': [-1.2, 2.5]},
  timeline: {annotations: []},
};

async function draw(name) {
  const el = $(name), {data, layout} = structuredClone(FIGS[name]);
  if (narrow()) layout.dragmode = false;  // a finger scrolls the page instead of zooming
  await Plotly.newPlot(el, data, layout, config);
  if (narrow() && PHONE[name]) await Plotly.relayout(el, PHONE[name]);
}

function pick(group, act) {
  for (const i of document.querySelectorAll(`input[name=${group}]`)) i.addEventListener('change', () => act(i.value));
}

function timing(key) {
  const v = FIGS.payoff.variants[key], at = FIGS.payoff.discovery;
  Plotly.restyle('payoff', {y: [v.y], 'marker.color': [v.color], hovertext: [v.text]}, [0]);
  Plotly.relayout('payoff', {'annotations[0].y': v.y[at]});
  $('payoff-note').textContent = v.note;
}

function horizon(h) {
  const v = FIGS.after.variants[h];
  Plotly.restyle('after', {x: [v.other]}, [0]);
  Plotly.restyle('after', {x: [v.after], 'error_x.array': [v.se], hovertext: [v.text]}, [1]);
}

// one alarm, day by day: a calendar axis, a dot on each trading day, nothing drawn across a closed day
const LINES = [
  ['LQD', '#257de0'], ['HYG', '#f47230'], ['EMB', '#00b894'], ['TIP', '#f2a600'],
  ['SPY', '#191919'], ['60/40', '#8c8c8c'], ['TLT', '#ee7fac'], ['GLD', '#008a17'],
];
function episode(n) {
  const t = EP.trips[n], first = Date.parse(EP.start), last = EP.series.VIX.length - 1;
  const at = d => Math.round((Date.parse(d) - first) / DAY);
  const on = at(t.on), off = at(t.off);
  const a = Math.max(0, on - 14), b = Math.min(last, off + 14);
  const x = [], open = [];
  for (let i = a; i <= b; i++) { x.push(iso(first + i * DAY)); open.push(EP.series.SPY[i] !== null); }
  const at12 = i => iso(first + i * DAY) + ' 12:00';
  const edge = i => iso(first + (i - 1) * DAY) + ' 12:00';
  const shapes = [];
  for (let i = a; i <= b; i++) if (!open[i - a]) shapes.push({type: 'rect', yref: 'paper', y0: 0, y1: 1, x0: edge(i), x1: at12(i), fillcolor: '#ffffff', line: {width: 0}, layer: 'below'});
  for (const [i, dash] of [[on, 'solid'], [off, 'dash']]) shapes.push({type: 'line', yref: 'paper', y0: 0, y1: 1, x0: iso(first + i * DAY), x1: iso(first + i * DAY), line: {color: '#191919', width: 1.5, dash}});
  const note = (i, text, anchor) => ({x: iso(first + i * DAY), y: 1, yref: 'paper', yanchor: 'bottom', xanchor: anchor, text, showarrow: false, font: {size: 11, color: '#191919'}});
  const small = narrow(), days = b - a + 1, dots = open.filter(Boolean).length;
  const size = days > 90 ? 3 : 5;
  const trace = (name, y, color, axis, extra = {}) => ({type: 'scatter', mode: 'lines+markers', connectgaps: false, x, y, name, line: {color, width: 1.5}, marker: {color, size}, hovertemplate: '%{y:.1f}', yaxis: axis, ...extra});
  const cut = k => EP.series[k].slice(a, b + 1);
  const data = [
    trace('VIX', cut('VIX'), '#ec4647', 'y'),
    trace('VIX3M', cut('VIX3M'), '#6a4ce2', 'y'),
    ...LINES.map(([k, color]) => {
      const base = EP.series[k][on];
      return trace(k, cut(k).map(v => v === null ? null : 100 * v / base), color, 'y2', k === 'TLT' || k === 'GLD' ? {visible: 'legendonly'} : {});
    }),
  ];
  const room = Math.max(4, Math.floor(($('episode').clientWidth - 80) / (small ? 44 : 52)));
  const step = Math.max(1, Math.ceil(days / room / 7)) * 7;
  const ticks = x.filter((d, i) => new Date(d + 'T00:00Z').getUTCDay() === 1 && Math.floor((a + i) / 7) % (step / 7) === 0);
  const axis = title => ({title: {text: title, font: {size: 11, color: '#666'}}, gridcolor: '#dfe3e8', zeroline: false, automargin: true, fixedrange: true});
  Plotly.react('episode', data, {
    template: 'none', height: small ? 560 : 600, margin: {l: 52, r: 14, t: 74, b: 40}, font: {family: 'system-ui,sans-serif', size: 12, color: '#666'},
    paper_bgcolor: '#fff', plot_bgcolor: '#f1f3f6', hovermode: 'x unified', hoversubplots: 'axis', dragmode: small ? false : 'zoom',
    legend: {orientation: 'h', x: 0, y: 1.05, yanchor: 'bottom', font: {color: '#191919'}},
    hoverlabel: {bgcolor: '#fff', bordercolor: '#e7e7e7', font: {color: '#191919', size: 12}},
    xaxis: {type: 'date', range: [edge(a), at12(b)], showgrid: false, anchor: 'y2', tickvals: ticks, ticktext: ticks.map(d => new Date(d + 'T00:00Z').toLocaleDateString('en-GB', {day: 'numeric', month: 'short', timeZone: 'UTC'})), hoverformat: '%a %-d %b %Y'},
    yaxis: {...axis('VIX and VIX3M, closes'), domain: [0.66, 1]},
    yaxis2: {...axis('total return, close of the alarm day = 100'), domain: [0, 0.60]},
    shapes, annotations: [note(on, 'out', 'right'), note(off, 'back in', 'left')],
  }, config);
  $('episode-title').textContent = `${t.event}: ${word(first + a * DAY)} to ${word(first + b * DAY)}, ${days} calendar days, ${dots} trading days, ${dots} dots per line`;
  const low = t.low < 0 ? `At worst the four funds were down ${Math.abs(t.low).toFixed(1)}% (${word(Date.parse(t.low_on))}), ${t.low_to_off} sessions before the gate let them back in.` : 'The four funds never closed below the level at which the gate sold them.';
  $('episode-note').textContent = `Out for ${t.sessions} sessions. ${low} Stepping out was worth ${signed(t.gross)}% on the four funds before cost, and ${signed(t.book, 0)} bp of NAV on the base book, which held ${t.weight}% in them.`;
}

async function start() {
  const bytes = Uint8Array.from(atob(PLOTLY), c => c.charCodeAt(0));
  const script = document.createElement('script');
  script.textContent = await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
  document.head.append(script);
  for (const s of document.querySelectorAll('script.late')) {  // book_chart's script waits for Plotly
    const run = document.createElement('script');
    run.textContent = s.textContent;
    s.replaceWith(run);
  }
  for (const name of Object.keys(FIGS)) await draw(name);
  const select = $('which');
  EP.trips.forEach((t, i) => select.add(new Option(`${word(Date.parse(t.on))}: ${t.event} (${signed(t.gross)}%)`, i)));
  select.value = EP.trips.findIndex(t => t.on === '2020-02-26');
  select.addEventListener('change', () => episode(+select.value));
  episode(+select.value);
  pick('timing', timing);
  pick('horizon', horizon);
  let wait;
  addEventListener('resize', () => { clearTimeout(wait); wait = setTimeout(() => episode(+select.value), 200); });
  document.body.dataset.ready = 'yes';
}
start().catch(e => {
  for (const el of document.querySelectorAll('.plot')) el.textContent = `This chart needs a browser from 2023 or later (${e}). The tables on this page hold the same numbers.`;
});
