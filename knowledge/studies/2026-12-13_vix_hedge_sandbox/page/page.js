// FIGS: chart id -> {data, layout}. SHARED.days: the dates of the return curves. EP: one entry per alarm of the viewer.
const $ = id => document.getElementById(id);
const narrow = () => innerWidth < 620;
const config = {
  responsive: true, displaylogo: false, displayModeBar: false, doubleClick: 'reset', locale: 'zh-CN',
  showSendToCloud: false,  // Plotly's share button would upload the book's saved numbers
};
const CHINESE = {
  moduleType: 'locale', name: 'zh-CN', dictionary: {},
  format: {
    days: ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六'],
    shortDays: ['周日', '周一', '周二', '周三', '周四', '周五', '周六'],
    months: [...Array(12)].map((_, i) => `${i + 1}月`), shortMonths: [...Array(12)].map((_, i) => `${i + 1}月`),
    date: '%Y-%m-%d',
  },
};

async function draw(name) {
  const {data, layout} = structuredClone(FIGS[name]);
  for (const t of data) if (t.x === '@days') t.x = SHARED.days;
  if (narrow()) {
    layout.dragmode = false;  // a finger scrolls the page instead of zooming
    const x = layout.xaxis;
    if (x.title.text.length > 12) x.title.text = x.title.text.replace('，', '，<br>'), layout.margin.b += 16;
    if (data[0].orientation === 'h') Object.assign(x, {nticks: 4, tickangle: 0});
    if (data.length > 5) layout.height += 18 * data.length;  // the names stand one under another there
  }
  await Plotly.newPlot($(name), data, layout, config);
}

// every day's label when there is room, else Mondays, else every few Mondays; a closed day's label is grey
function ticks(el, days, margin) {
  const right = narrow() ? 12 : margin.r;
  const room = (el.clientWidth - margin.l - right) / 12;
  let shown = days.map((_, i) => i);
  if (shown.length > room) shown = shown.filter(i => days[i][3] === 0);
  const step = Math.max(1, Math.ceil(shown.length / room));
  shown = shown.filter((_, k) => k % step === 0);
  return {
    right, vals: shown.map(i => days[i][0]),
    text: shown.map(i => days[i][2] ? `<span style="color:#b0b0b0">${days[i][1]}</span>` : days[i][1]),
  };
}

async function show(n) {
  const e = EP[n];
  $('which-note').textContent = e.note;
  for (const [k, saved] of e.figs.entries()) {
    const el = $('v' + k), {data, layout} = structuredClone(saved);
    const t = ticks(el, e.days, layout.margin);
    layout.margin.r = t.right;
    Object.assign(layout.xaxis, {tickvals: t.vals, ticktext: t.text, fixedrange: true});
    layout.dragmode = false;
    // on a phone the end labels would take a third of the width: the names above the chart stay
    if (narrow()) for (const d of data) if (d.meta === 'label') d.textfont.color = 'rgba(0,0,0,0)';
    await Plotly.react(el, data, layout, config);
  }
}

// a link to a table inside a closed box opens the box first
function unfold(hash) {
  const box = hash && $(hash.slice(1))?.closest('details');
  if (box) { box.open = true; $(hash.slice(1)).scrollIntoView(); }
}
addEventListener('click', e => { const a = e.target.closest?.('a[href^="#"]'); if (a) unfold(a.hash); });

async function start() {
  const bytes = Uint8Array.from(atob(PLOTLY), c => c.charCodeAt(0));
  const script = document.createElement('script');
  script.textContent = await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
  document.head.append(script);
  Plotly.register(CHINESE);
  for (const name of Object.keys(FIGS)) await draw(name);
  const select = $('which');
  EP.forEach((e, i) => select.add(new Option(e.name, i)));
  select.value = EP.findIndex(e => e.first);
  select.addEventListener('change', () => show(+select.value));
  await show(+select.value);
  let wait;
  addEventListener('resize', () => { clearTimeout(wait); wait = setTimeout(() => show(+select.value), 200); });
  document.body.dataset.ready = 'yes';
}
start().catch(err => {
  console.error(err);
  for (const el of document.querySelectorAll('.plot')) if (!el.children.length) el.textContent = `这张图要用 2023 年以后的浏览器才能看（${err}）。表里有同样的数字。`;
});
