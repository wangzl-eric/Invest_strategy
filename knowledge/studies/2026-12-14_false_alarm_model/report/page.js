// The page of the false-alarm model. FIGS: ready Plotly figures, one for each <div class="plot" data-fig="...">.
const narrow = () => innerWidth < 620;
const config = {responsive: true, displaylogo: false, displayModeBar: false, showSendToCloud: false};
function draw(el) {
  const f = JSON.parse(JSON.stringify(FIGS[el.dataset.fig])), l = f.layout;
  if (narrow()) {
    l.margin.r = 6; l.font.size = 11;
    if (el.dataset.fig === 'auc') { l.yaxis.ticktext = l.yaxis.categoryarray.map(t => t.replace('：', '<br>')); l.yaxis.tickvals = l.yaxis.categoryarray; l.height = 520; }
    if (el.dataset.fig === 'depth') { l.annotations[0].text = '2008-09-10'; for (const a of l.annotations.slice(0, 2)) Object.assign(a, {yshift: 15, xshift: -22}); }
    if (el.dataset.fig === 'curve') { l.height = 700; l.yaxis.domain = [0.47, 0.88]; l.legend.y = 0.89; l.yaxis2.domain = [0, 0.31]; l.legend2.y = 0.32; }
  }
  Plotly.react(el, f.data, l, config);
}
async function start() {
  const bytes = Uint8Array.from(atob(PLOTLY), c => c.charCodeAt(0));
  const script = document.createElement('script');
  script.textContent = await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
  document.head.append(script);
  const plots = [...document.querySelectorAll('.plot')];
  plots.forEach(draw);
  let wait, was = narrow();
  addEventListener('resize', () => { clearTimeout(wait); wait = setTimeout(() => { if (narrow() !== was) { was = narrow(); plots.forEach(draw); } }, 200); });
  document.body.dataset.ready = 'yes';
}
start().catch(e => { for (const el of document.querySelectorAll('.plot')) el.textContent = `这张图需要 2023 年以后的浏览器（${e}）。数字在旁边的表里都有。`; });
