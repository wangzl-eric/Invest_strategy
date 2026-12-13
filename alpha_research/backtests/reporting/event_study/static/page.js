// Event-study page (G116). FIGURES: one Plotly figure per .plot, in order. DAYS: [iso date, label, closed, weekday].
const DAY = 864e5, FIRST = Date.parse(DAYS[0][0] + 'T00:00Z');
const at = v => (Date.parse(String(v).slice(0, 10) + 'T00:00Z') - FIRST) / DAY;
const plots = [...document.querySelectorAll('.plot')];
const phone = el => el.clientWidth < 520;
let busy = false;

// every day's label when there is room, else Mondays, else every few Mondays; a closed day's label is grey
function layoutFor(el, margin) {
  const right = phone(el) ? 12 : margin.r;
  const [a, b] = el.layout.xaxis.range.map(at);
  const room = (el.clientWidth - margin.l - right) / 10;
  let shown = DAYS.map((d, i) => i).filter(i => i >= a && i <= b);
  if (shown.length > room) shown = shown.filter(i => DAYS[i][3] === 0);
  const step = Math.ceil(shown.length / room);
  shown = shown.filter((_, k) => k % step === 0);
  return {
    'margin.r': right,
    dragmode: phone(el) ? false : 'zoom',
    'xaxis.tickvals': shown.map(i => DAYS[i][0]),
    'xaxis.ticktext': shown.map(i => DAYS[i][2] ? `<span style="color:#b0b0b0">${DAYS[i][1]}</span>` : DAYS[i][1]),
  };
}

async function fit(el, n, range) {
  const {data, layout} = FIGURES[n];
  if (range) await Plotly.relayout(el, {'xaxis.range': range.slice()});
  await Plotly.relayout(el, layoutFor(el, layout.margin));
  // on a phone the end labels would take a third of the width: the names above the chart stay
  const labels = data.flatMap((t, i) => t.meta === 'label' ? [i] : []);
  const color = labels.map(i => phone(el) ? 'rgba(0,0,0,0)' : data[i].textfont.color);
  if (labels.length) await Plotly.restyle(el, {'textfont.color': color}, labels);
}

async function fitAll(range) {
  if (busy) return;
  busy = true;
  try { for (const [n, el] of plots.entries()) await fit(el, n, range); } finally { busy = false; }
}

async function start() {
  const bytes = Uint8Array.from(atob(PLOTLY), c => c.charCodeAt(0));
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  const script = document.createElement('script');
  script.textContent = await new Response(stream).text();
  document.head.append(script);
  for (const [n, el] of plots.entries()) {
    const {data, layout} = structuredClone(FIGURES[n]);
    await Plotly.newPlot(el, data, layout, {
      responsive: true, doubleClick: 'reset', displaylogo: false, displayModeBar: phone(el) ? false : 'hover',
      showSendToCloud: false,  // Plotly's "Share chart" button would upload the book's positions
      modeBarButtonsToRemove: ['select2d', 'lasso2d', 'autoScale2d'],
    });
    el.on('plotly_relayout', e => {
      if (Object.keys(e).some(k => k.startsWith('xaxis.range') || k === 'xaxis.autorange')) fitAll(el.layout.xaxis.range);
    });
  }
  await fitAll();
  let waiting;
  addEventListener('resize', () => { clearTimeout(waiting); waiting = setTimeout(fitAll, 150); });
  document.body.dataset.ready = plots.length;
}

start().catch(err => {
  for (const el of plots) el.textContent = 'This chart needs a browser from 2023 or later (' + err + '). The pictures saved beside this page show the same lines.';
});
