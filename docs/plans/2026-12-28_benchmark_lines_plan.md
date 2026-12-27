# One list of benchmark lines for every growth chart of the site (G307)

2026-12-28, base-book researcher (G307), at the owner's request by voice. Status: plan, being built.

**What the owner asked for (27 and 28 December, by voice, translated).** Benchmarks to compare with: the S&P 500, the
Nasdaq, the Dow, 60/40. A module: "in the back I can turn some time series on or off; in front I only see the few that
are on; adding one should be a couple of line changes in one place, across all cards", without an AI rebuilding pages.
All front-end reports get it. In every table two betas: to the real S&P 500, and to the S&P 500 at the same 10%
volatility.

**The idea.** A saved page carries its chart's numbers as JSON, and the browser computes the 10% volatility, the falls
and the table from them. So nothing is rebuilt: when the site sends a page, it adds the lines to that JSON. The file on
disk never changes (a second reader's record of it stays valid), and a change of the list shows on every page at the
next click.

These lines are for looking. What a strategy is *judged* against stays the rule of DX208 (`trivial_of`, G308).

## Facts the plan rests on (read by script on main at beff826c)

- 63 shared charts (`data-book-chart`) in the saved pages: 51 have the 10% switch, 12 have not (7 are v1 or v2, 5 have
  no switch because they are no contest or their returns are not above cash). 13 different copies of the drawing code.
- All 114 cards read on the running site: 26 have a chart, each compact, two lines, 10% switch open; 20 above cash without
  a cash line, 6 with one. No chart with one line only.
- `knowledge/shared/same_vol.py` already brings a saved chart to today's drawing code (`charts`, `_fragment`,
  `bc.chart_script(data, id)`), so doing that as a page is sent is nothing new.
- Prices: SPY and IEF are in the lake (`data_lake/clean/yfinance/bars/etf_us/1d/symbol=XXX/part-000.parquet`, columns
  `session_date`, `ret_total`). QQQ and DIA are not; they stay `off` until ingested, checked and signed off by the owner.
- PR 495 (page design) also edits `_DRAW_JS` (fonts, the `rows` and `top` lines of `shortTable`). Keep edits there small
  and on other lines.

## Changed while building (2026-12-28, after the research lead's checks; goal number is now G312)

- A line or the betas that cannot cover a chart are named in words under it. The 5 days of slack of section 2 is gone:
  prices must reach the chart's last weekday.
- A chart without the 10% switch is left byte for byte: no line and no beta (replaces section 2, step 4 there).
- The added lines carry （仅作对照） in the legend.
- Each line has a colour of its own (plum, ochre, teal). The S&P 500 was grey at first, and most cards draw their own comparison in grey.

## Files

| file | what |
|---|---|
| `knowledge/shared/benchmark_lines.yaml` | the list, new |
| `knowledge/shared/benchmark_lines.py` | reads the list and the prices, `on_page(blob)`, small command line, new |
| `knowledge/shared/book_chart.py` | drawing code: two beta columns, a line that starts hidden, the added lines' rows |
| `alpha_research/research_pack/home/server.py` | calls `on_page` where a page goes out |
| `alpha_research/research/lineage/models.yaml` | M-253 IEF, M-254 QQQ, M-255 DIA (kind benchmark), at the end |
| `tests/unit/test_benchmark_lines.py` | known answers, new |
| `docs/guides/benchmark_lines.md` | how to switch and add a line, new; one line each in `research_home_page.md`, `model_lineage.md`, `docs/repo_layout.md` |
| `alpha_research/research/tracker/…` | the entry of this PR |

Not touched: `home/curves.py`, `home/basket.py`, `home/page.py`, `home/friends.py`, `portfolio/basket.py` (other
sessions hold them), CLAUDE.md, skills, config, any saved page.

## 1. The list

```yaml
# 参考线清单（G312）：网站上每张增长图都会带上的几条线。只是用来看的；一条策略和谁比输赢，按 DX208 的规则定。
# 开关只改一个词。show: on = 打开页面就画；click = 图例里有名字，点一下才画；off = 不出现。
# 加一条线：先在 alpha_research/research/lineage/models.yaml 登记一个编号，再在这里加一行。价格要先入库、签收。
# 看清单：python -m knowledge.shared.benchmark_lines        改完先查：python -m knowledge.shared.benchmark_lines check
betas: on        # 每张表最后加两列贝塔：对真实标普、对调到同样波动的标普
max_drawn: 6     # 一张图一打开最多画几条线；超过的参考线要点名字才画
lines:
  - {model: M-002, made_of: {SPY: 1.0}, show: on, color: "#9c2f73"}
  - {model: M-001, made_of: {SPY: 0.6, IEF: 0.4}, show: on, color: "#b08a3e"}
  - {model: M-253, made_of: {IEF: 1.0}, show: click, color: "#45a89e"}
  - {model: M-254, made_of: {benchmark_etf/QQQ: 1.0}, show: off, color: "#5f8f3f"}   # 价格还没签收
  - {model: M-255, made_of: {benchmark_etf/DIA: 1.0}, show: off, color: "#7a5a44"}   # 价格还没签收
```

YAML reads a bare `on` / `off` as true / false: accept both forms. `check` refuses: an unregistered or repeated model, a
word other than the three, weights that do not add to 1, a colour that is not `#rrggbb`, a line that is `on` or `click`
without prices in the lake (only where the lake exists).

## 2. `benchmark_lines.py`

- Name on the chart: `"{id} {short or name}"` from the registry. Drawn as a thin dotted line (`dash: "dot"`, width 1.4):
  solid is a strategy, dashed is the page's own comparison, dotted is a line the site added.
- `growth(made_of)`: growth of 1 from total returns (`ret_total`), on the days all symbols have, set back to the weights
  every day (as `curves._mix` and the handbook's `r_m001`). Root of the lake: `IBKR_SHARED_ROOT`, else the repo root.
  A bare symbol is a fund of `etf_us`; another dataset is named, `benchmark_etf/QQQ`. Cache by file time.
- `on_dates(line, dates)`: that growth at each date of the chart, last value carried over a day without trading, 1 at the
  first date. `None` if the prices start after the chart's first date or end more than 5 days before its last. **Nothing
  after the chart's last day goes into a page.**
- `on_page(blob: bytes) -> bytes`:
  1. `b'data-book-chart="v3"'` not in the page, or everything off: return the same object.
  2. Page left as it is if its `<title>` says 假数据; a chart is left as it is if it is not v3, a line has no stated basis
     (`sharpe` missing or `raw`), a line has gaps (`null`), a name contains 示例, it has fewer than two lines, or an
     element it needs is missing (`_start`, `_fig`, `_tab`, `_from`). Parse as `same_vol.charts` does (`var D=` and
     `raw_decode`; end at `</script></div>`), shared charts only.
  3. Lines are added only where the chart has `same_vol`. Skipped: a model the chart already has (name starts with the
     id), and a line that is the same as one in the chart (correlation of daily returns above cash 0.998 or more).
     Basis: with `cash` in the page the total growth and `"sharpe":"cash"`; without it growth above cash
     (`same_vol.cash_growth(dates)`) and `"sharpe":"excess"`.
     Entry: `{"key":"ref_m002","name":…,"desc":…,"sharpe":…,"y":bc._round(…),"line":{…},"ref":1}` and `"hide":1` for
     `click`, or once the chart would open with more than `max_drawn` lines.
  4. Betas: `data["market"] = {"y": SPY's growth above cash on the chart's dates}` (the chart's own cash if it has one),
     also where no line is added (a chart marked no contest). No SPY for those dates: no beta columns.
  5. Page text: in a compact chart the names (`<div class="bc-key">…</div>` before the figure) are written again with
     `bc._line_key(data)`, and 两条线都 in the `_say` paragraph (text and `data-on`) becomes 每条线都. After the table's
     `<div class="bc-scroll" id="…_tab"></div>` come one or two notes (section 4). The script is
     `bc.chart_script(data, id)`. Everything else in the page stays byte for byte.
- Command line: no argument prints the list with the first and last price day; `check`; `show M-253 on` changes the one
  word and keeps the comments; `page IN.html OUT.html` writes a copy with the lines, for a page that is mailed.

## 3. The drawing code (`book_chart.py`)

`_CORE_JS`, exported with the others:

```js
/* the return of each calendar month above cash, from point i on (the first and the last may be part of a month) */
function months(dates,y,cash,i,basis){var c=cash&&basis!=='excess',out=[],g=1,j;
  for(j=i+1;j<y.length;j++){g*=y[j]/y[j-1]-(c?cash[j]/cash[j-1]-1:0);
    if(j===y.length-1||dates[j+1].slice(0,7)!==dates[j].slice(0,7)){out.push(g-1);g=1;}}return out;}
/* how much a moves when m moves by one: covariance over variance */
function slope(a,m){var x=mean(a),z=mean(m),c=0,v=0;for(var j=0;j<a.length;j++){c+=(a[j]-x)*(m[j]-z);v+=(m[j]-z)*(m[j]-z);}return c/v;}
/* the two betas of a line: as it is drawn against the real index; and both at the target volatility */
function betas(dates,b,cash,m,i,target,scaled){var s=i+born(b.y,cash,i,b.sharpe),real=months(dates,m,null,s,'excess');
  if(real.length<12)return [NaN,NaN];
  var up=months(dates,atVol(b.y,cash,i,b.sharpe,target,b.vt).y,null,s,'excess');
  return [slope(scaled?up:months(dates,b.y,cash,s,b.sharpe),real),slope(up,months(dates,atVol(m,null,s,'excess',target).y,null,s,'excess'))];}
```

`_DRAW_JS`:

- after `VIS`: a book with `hide` starts at `'legendonly'`; `shown(b)` is true for the page's own lines and for an added
  line that is visible.
- both tables get two columns at the end when `D.market` exists: 贝塔：真实标普 and 贝塔：同波动标普, two decimals, — if fewer
  than 12 months. Both follow the start date; the first follows the 原样 switch, the second never does.
- an added line that is not shown has no table row and no multiple in the `_mult` sentence.
- if a chart has an added line: `GD.on('plotly_restyle', function(){draw(S);})` after the first draw, so the table
  follows a click in the legend.

`_line_key`: dotted swatch for `dot`; an added line's button has class `bc-ref`; a hidden one starts with
`aria-pressed="false"` and `bc-off`, and the hint then reads 点名字显示或藏起一条线，灰色的现在没画。 No strike-through on
`bc-ref` (style sent with the notes). A chart without added lines draws exactly as before.

## 4. The words on the page

After the table, one paragraph each, only for what was really added (names from the list):

> 图例里标着“仅作对照”的细点线，是网站加的参考线，不在报告原件里。打开就画的是{一直拿标普 500、60/40 股债}；点名字才画的是{一直拿美债}。用 ETF 含分红的每日收益算，没扣交易成本，只画到这张图的最后一天。

> 贝塔：标普 500 涨 1%，它平均跟着涨百分之几（按月算，都先减掉现金利息）。前一列拿真实的标普比；后一列把两边都调到一年 10% 波动再比，所以标普自己正好是 1。

## 5. `server.py`

A module function `_lined(blob)`: `benchmark_lines.on_page(blob)`, and on any exception the page as it was with one line
on stderr (a line is never a reason to lose the page). Called in `_html` (cards), in `_dressed` (reports, repo pages) and
for HTML under `DATA_DIRS`. `?raw=1` stays the file as it is.

## 6. Tests with known answers

1. The real list passes `check`; `on` / `off` read as booleans still work.
2. Everything off: the same bytes. A page without a shared chart: the same object.
3. `slope([.02,-.01,.03],[.01,-.02,.04])` = 0.666667 (0.0012 / 0.0018 by hand); `months` on a hand-made series that
   crosses two month ends.
4. In a chart made from hand-made prices the S&P's second beta is 1 to 1e-6 and its first is 10% over its own volatility
   (to 1%); a book of half S&P, half cash has 0.5 at its own scale and 1 at the same volatility.
5. 60/40 set back every day over three days, worked by hand.
6. Skips: model already there; the same line under another id; no contest (betas, no lines); `raw`; 示例; 假数据; dates
   before the prices; the seventh line starts hidden; no value after the chart's last day.
7. The page's own books are the same in the JSON before and after.
8. Compact: as many name buttons as lines, the hidden one `aria-pressed="false"`; the whole script passes `node --check`.
9. Server: cards and reports get the lines, `?raw=1` does not, an exception gives the page as it was.
10. With the lake (skipped without it): 60/40 and SPY on the handbook's days equal `r_m001` and `spy_tr` of
    `handbook/daily.csv.gz` to 1e-9.

Then in a real browser: every saved chart draws without a script error, at 1440 and 375 px; seconds before and after for
the largest page (5.4 MB).

## Later

QQQ and DIA after the data check and the owner's sign-off (one word each). The basket page's own number table has one
beta: its second belongs to the session of PR 498. Old pages whose growth charts are not the shared chart, and v1 / v2
charts, keep their picture; the report of this PR says how many.
