
// FIGURES (gzip, base64): {charts: {name: figure}, groups: {key: {days, figures}}}. days: [iso, label, closed, weekday].
const DAY = 864e5, phone = el => el.clientWidth < 520;
const open = async text => {
  const bytes = Uint8Array.from(atob(text), c => c.charCodeAt(0));
  return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
};
const busy = new Set();
let figures;

// every day's label when there is room, else Mondays (for the long stretch, month starts), else every few of them
function axis(el, days, margin) {
  const first = Date.parse(days[0][0] + 'T00:00Z');
  const at = v => (Date.parse(String(v).slice(0, 10) + 'T00:00Z') - first) / DAY;
  const right = phone(el) ? 12 : margin.r;
  const [a, b] = el.layout.xaxis.range.map(at);
  const room = (el.clientWidth - margin.l - right) / 11;
  let shown = days.map((d, i) => i).filter(i => i >= a && i <= b);
  if (shown.length > room || days.length > 400) shown = shown.filter(i => days[i][3] === 0);
  const step = Math.max(1, Math.ceil(shown.length / room));
  shown = shown.filter((_, k) => k % step === 0);
  return {
    'margin.r': right, dragmode: phone(el) ? false : 'zoom', 'xaxis.tickvals': shown.map(i => days[i][0]),
    'xaxis.ticktext': shown.map(i => days[i][2] ? `<span style="color:#b0b0b0">${days[i][1]}</span>` : days[i][1]),
  };
}

async function fit(el, range) {
  const {days, figures: own} = figures.groups[el.dataset.group], {data, layout} = own[el.dataset.n];
  if (range) await Plotly.relayout(el, {'xaxis.range': range.slice()});
  await Plotly.relayout(el, axis(el, days, layout.margin));
  // on a phone the end labels would take a third of the width: the names above the chart stay
  const labels = data.flatMap((t, i) => t.meta === 'label' ? [i] : []);
  if (labels.length) await Plotly.restyle(el, {'textfont.color': labels.map(i => phone(el) ? 'rgba(0,0,0,0)' : data[i].textfont.color)}, labels);
}

// the daily charts of one stretch zoom together
async function together(key, range) {
  if (busy.has(key)) return;
  busy.add(key);
  try { for (const el of document.querySelectorAll(`.plot[data-group="${key}"][data-drawn]`)) await fit(el, range); } finally { busy.delete(key); }
}

async function draw(el) {
  if (el.dataset.started) return;
  el.dataset.started = 1;
  const key = el.dataset.group;
  const {data, layout} = structuredClone(key ? figures.groups[key].figures[el.dataset.n] : figures.charts[el.dataset.chart]);
  if (!key && phone(el) && layout.margin.l > 100) { layout.margin.l = 128; layout.yaxis.tickfont = {size: 9}; }
  el.style.height = layout.height + 'px'; // Plotly forgets the figure's height when the window changes size, and the box would collapse
  await Plotly.newPlot(el, data, layout, {
    responsive: true, doubleClick: 'reset', displaylogo: false, displayModeBar: phone(el) ? false : 'hover', showSendToCloud: false,
    modeBarButtonsToRemove: ['select2d', 'lasso2d', 'autoScale2d'],
  });
  if (key) {
    await fit(el);
    el.on('plotly_relayout', e => {
      if (Object.keys(e).some(k => k.startsWith('xaxis.range') || k === 'xaxis.autorange')) together(key, el.layout.xaxis.range);
    });
  } else if (phone(el)) await Plotly.relayout(el, {dragmode: false});
  el.dataset.drawn = 1;
}

async function start() {
  const [library, text] = await Promise.all([open(PLOTLY), open(FIGURES)]);
  const script = document.createElement('script');
  script.textContent = library;
  document.head.append(script);
  figures = JSON.parse(text);
  const near = new IntersectionObserver(seen => { for (const s of seen) if (s.isIntersecting) { near.unobserve(s.target); draw(s.target); } }, {rootMargin: '600px'});
  document.querySelectorAll('.plot').forEach(el => near.observe(el));
  let waiting;
  addEventListener('resize', () => { clearTimeout(waiting); waiting = setTimeout(() => Object.keys(figures.groups).forEach(k => together(k)), 200); });
  document.body.dataset.ready = 1;
}

start().catch(err => {
  for (const el of document.querySelectorAll('.plot')) el.textContent = 'This chart needs a browser from 2023 or later (' + err + ').';
});
