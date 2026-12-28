# The research home page

*2026-12-21, goal G191. Design: [`docs/plans/2026-12-20_research_home_page_plan.md`](../plans/2026-12-20_research_home_page_plan.md).*

One local page where the owner sees the principles, every research card by stage, where the work goes, what the team is on
and what waits for them. It is served live, in Chinese, on this machine only.

```bash
make home        # the home page and the research browser on http://localhost:8765/
make research    # the same server, after rebuilding the browser, plus JupyterLab
```

## Always on (G223)

Since G223 (owner, 2026-12-21, by voice) the server is a launchd agent, `com.pa-investment.research-home`: started at
login, started again 30 s after it stops for any reason. It runs from the jobs checkout
(`~/PA Investment/Invest_strategy_jobs`, the clone of `docs/guides/earnings_watch.md`) through
`scripts/run_research_home.sh`, with the main checkout's data (`jobs_env` sets `IBKR_SHARED_ROOT`: the trial database,
`data/`, the reports folder), on Miniforge 3.12. `make home` (port 8765) is for when the agent is off; a second copy next to the agent
needs another port: `python -m alpha_research.research_pack home serve --port 8766`.

| What | Command |
|---|---|
| Install or refresh, from the jobs checkout | `bash "$HOME/PA Investment/Invest_strategy_jobs/scripts/setup_research_home.sh"` (stops if something else holds 8765) |
| Fast-forward the checkout after a merge, from anywhere | `bash scripts/setup_research_home.sh update` |
| Restart on the new code (`update` does not restart it) | `launchctl kickstart -k gui/$(id -u)/com.pa-investment.research-home` |
| Uninstall (the checkout and the data stay) | `bash scripts/setup_research_home.sh remove` |
| Log | `logs/research_home.log` and `logs/research_home.error.log` in the jobs checkout |

The server's own `git fetch origin main` (every 10 minutes, `home/gitsrc.py`) runs in the jobs checkout. It moves only
the remote-tracking ref `origin/main` and `FETCH_HEAD`, never HEAD or a tracked file, and the install and `update`
checks (on `main`, nothing tracked edited, no commit of its own) still hold.

| address | shows |
|---|---|
| `/` | the home page; an open page asks for changes every minute |
| `/embed` | the same page without its title bar, dark, for a frame in the IBKR Analytics app (G213, G272) |
| `/topic/IDEA-105` | one card's thread: its exploration and backtest pages, then every record about it, newest first |
| `/topic/IDEA-105/family` | the threads of all cards it grew from, or that grew from it, merged |
| `/findings` | the findings library (G247) |
| `/reading` | 研报探索: what was learned from research reports, from files kept on this computer only (G298, below) |
| `/reading/file/<path>` | the original PDF of one note's report (G298) |
| `/basket` | 策略篮子: tick saved strategies and see them held together (G278, below) |
| `/returns` | 收益分布: every saved strategy's daily returns, its t and its Sharpe ratio (G306, below); linked from the head of 卡片 |
| `/closeup` | 细看: what one strategy held and earned on the bad days (G309, below) |
| `/research_browser/index.html` | the research browser, at its old address |
| `/repo/<path>` | a committed report page or notebook, read from `origin/main`, with the band (below); a page left out of git for its size (an episode page) comes from the folder of the same name in the reports folder, so a committed page links to it with a relative link (G274) |
| `/reports/<name>` | a page of the owner's reports folder (`RESEARCH_REPORTS_DIR`), sub-folders too, with the band |

## The band on a saved page (G272, DX183)

*2026-12-23.* Every saved page the home server sends gets one band and one style on the way out: the pages of the reports
folder (`/reports/…`, sub-folders too), committed report pages and rendered notebooks (`/repo/…`). The file on disk is
never changed, and `?raw=1` sends it as it is. Rendered Markdown, tables, plain text and other files are not touched.
The server also adds the benchmark lines and two beta columns to every shared growth chart on the way out (G312,
[benchmark_lines.md](benchmark_lines.md)).

The band shows:

- what kind of page it is, in words, colour and sign: 数据探索, 回测, 筛选, 事件研究, 复核, 数据核验 or 参考资料
  (`home/reports.py`, `KINDS`; colours and signs in `knowledge/shared/page_look.py`), else a grey 「没写种类」;
- one line on what that kind is and is not;
- the way back to 研究主页, and to the card when the file or a folder above it names one;
- a door to the card's other page (exploration and backtest), when there is one;
- where the card stands today (「这张卡现在：已结束，没通过。」, the card page's two labels), with the link to the card's page: a page keeps the words of
  the day it was made, the band says what came after (G284). It is read from the same card list as the home page;
- on a notebook page, that it only shows, with the link to run it in JupyterLab.

The kind of a page comes from the suffix of its name (`…_回测.html`, DX177), then from `eda.ipynb`, then from a fragment
of its path in `alpha_research/research/page_kinds.yaml` (read from `origin/main`; the copy beside the code until main
has one). The saved copy of the home page (`研究主页.html`) sends the reader to the live one.

The style sets one font, one scale of headings (30, 20 and 17 px; 23 and 19 on a phone) and one text and link colour. On
a phone (up to 760 px) it keeps 6 px free on the left for the coloured edge, lets long words break, and gives a table,
code block or formula wider than the screen a scroll of its own, so a page is not wider than the phone. It is in the page
before the charts draw: `book_chart` takes its phone form from `window.innerWidth` at that moment.

**Look B over a saved page (G272 step 4, 2026-12-28).** A saved page stands as one white sheet on the tinted desk, under
the band of its kind (spaced for the sheet, `page_look.band(sheet=True)`), which still runs across the whole window: corners of 36 px (24 on a phone), 16 px of desk at each
side (6 on a phone), at most 1,760 px wide plus its own margins. Table lines and head cells, note boxes, folds and the
converted Markdown front get the shapes and colours of `page_look.DESK`; a verdict's green and red stay, and a wide table
or formula scrolls inside the sheet. The band's script lifts print smaller than 13 px, also in tables a page draws in its
first moments (charts, formulas, sub and sup keep their sizes; so does a table that a page draws anew on a later click). All of it is in the one style block and the one script, so words,
numbers and order do not change and `?raw=1` sends the file as it is. Three sorts of page get the band and the type but no
sheet: one that draws a desk of its own (a style of its own names `--desk-ground`), one in `NOT_WIDE`, and one with a dark
look of its own (a `<style>` names `prefers-color-scheme`; a script that only names it, as the chart library does, is not
one). The last gets the house text colours only where the browser is light: in the dark, its own colours stand. A page that
carries a band of its own (the two handbooks) is not touched at all. Two things a style cannot say are left to the script:
a box with a bar down its left keeps square corners on that side, and a table whose head cells have no room at the left
gets no fill behind them. The desk takes 16 px of the column on each side, and the script counts them back when it decides
which boxes fill the column and where long text stands in two columns, so a page lays out as it did without the desk.

**Width on a computer (G294, 2026-12-24).** From 1,101 px of window on, every page fills it, with 24 to 56 px of quiet
margin at each side: more room means more columns, and a line of running text stays at most 48 characters of its own size
long. The numbers and the rule stand once, in `knowledge/shared/page_look.py` (`WIDE_FROM`, `MOST`, `LINE`, `wide_css`).

- A report's main column grows to 1,760 px, then stands in the middle; charts, tables and rows of charts take all of it, and
  paragraphs, lists and the lead's box start at the same left edge. The band adds the rule when it serves the page, so old
  files need no edit; `home/mdhtml.py` writes it into a page it converts.
- The band's script draws each Plotly chart again at the new width, also one with a width in its layout and one in a fold
  when it opens. A saved picture grows to 1.25 times its own size at most.
- Words use the right half too: a box of words fills the column, five lines of running text or more stand in two columns
  (a few short paragraphs, up to nine lines together, stay whole),
  and the words under a small picture stand beside it (function `cols` in `home/layer.py`; the order of the page stays).
- The home page and the card pages have their columns in `home/wide.py`: the card page puts the curve beside the two
  reports, what the curve says and the comparison.
- A page the rule would harm goes into `NOT_WIDE` in `home/layer.py` with its reason. A new page wraps its content in one of
  `page_look.COLUMNS` or in the body itself; `tests/unit/test_page_width.py` fails on a committed page with another cap.

**Tables, symbols and charts (G284, 2026-12-23).** A script of the band works on the shown page only, never on the file:

- a table wider than its box gets the line 「← 左右滑动看全表 →」 above it, and its first column stays in place;
- a column of words stands on the left, a number does not break over two lines;
- a chart's box is as tall as the chart, so a chart never lies over the 怎么看 line under it;
- on a phone the names of the curves go below the names of the holdings where the two legends lay over each other, and
  the chart grows by as much;
- on a phone the symbol table of `knowledge/shared/notation.py` is one block per symbol. A page built from today on has
  this in its own style; an older one gets it from the band.

A new page cuts a wide table itself: `knowledge/shared/table_fold.py` (`short`) shows the columns that carry the answer
and folds the whole table under them.

The band changes no number, verdict or word of a page, and no box 主管的读法. What it sets in the head is the title
(`<kind> <card>`), the favicon and, where a page had none, the phone viewport. A page that carries a band of its own, or
is not UTF-8, gets no band. If adding the band fails, the page goes out without one and the server log says why.

**No upload button.** plotly 4 puts "Share chart..." in the toolbar of every chart: it uploads the chart, with its data,
to Plotly Cloud, and some pages hold licensed prices. The server hides it on every HTML page it sends from the reports
folder, main and the data folders (`research_browser`, `backtest_runs`, `signal_runs`), with one CSS rule. `?raw=1` and
a page opened straight from disk still show it. New charts from `book_chart` have it switched off (`showSendToCloud`).

## What the page may say (G284, 2026-12-23)

The page is read by one person who does not work in the code. The rules below are in the code, so a new card follows them
without anyone touching the page:

- **One folded line for researchers.** Run ids, model and row numbers, file and code names, PR titles and every English original
  go into one fold per block, 出处（给研究员看） (`page._origin`). Nothing of that kind stands in the open text.
- **One word for one thing (G292, 2026-12-24).** The words are data in `alpha_research/research/words_zh.yaml` (word,
  meaning, `not:` the old words it replaces; `not_in_texts:` the same for a word that study pages written earlier still
  hold, which `home check` does not refuse there yet). The pages read their labels and the key on the board from it, so a
  word is changed there and nowhere else.
- **Every card but a method card says exactly one result** (通过, 没通过, 还没检验; `page.result_key`), beside one **state**
  (等你决定, 在做, 排队, 停着, 可以入池, 已在策略池, 已结束, 方法卡). The tile, the card's page, the pipeline list, the basket
  and the filters all read it from that one function. No result is shown only where the ledger or the card's own records
  cannot be read, and `home check --reports` names such a card.
- **The recorded verdict is not a third label** (`page.verdict_said`). What the two labels already say (已关闭, 等条件,
  先放着, 可以放进策略池, …) is left out; the rest (the lead's narrowing, how many trials missed) is a plain sentence before
  the reason, on the card's page and in the pipeline list, where the step the card reached stands small under the labels.
- **达标 and 不达标 are what one recorded test said,** in a sentence or a table cell, never a label. A card with no
  recorded test may not use them in its reason (refused by `home check --reports`). A run that cleared its own test on a
  card that did not pass is never only 检验达标: the tile says 检验达标 with 但… under it (`page._result`), and the caption
  under the chart and the backtest door say 检验达标，但…，所以没通过 (`page._blocked_pass`; the reason in at most 12
  characters).
- The key is a fold above the cards on 卡片 (and on the friends' edition's covers): the two labels, then what each word
  means (`page._labels`).
- **等你决定 never stands alone.** Beside it: one sentence on what is to be chosen and the reply that settles it, on the
  tile and on the card page (`page._choice`), from the question in the lead's file that names the card, else from the card's
  `ask:` with its `reply:`. The card's page also shows the whole question under the reason (`page._whole_question`), which
  the one line only names. `home check --reports` refuses a waiting card that has neither.
- **The old words are refused.** `home check --reports` (pre-commit) reads `cards_zh.yaml`, `card_reasons_zh.yaml`, the
  studies' `findings.yaml` and `eda_zh.md`, and the visible text of every study page, and names the place and the word to
  write. A phrase that only looks like one (越过线) stands under `allowed:`. A record string (an English file, a fingerprint's
  source) keeps its words; the page shows the new ones (`words.plain`), and so it does for a Chinese card reason and for
  the lead's questions, which may be older than the word list (正式评审 reads 总评审).
- **The numbers belong to the picture.** Sharpe and drawdown under a chart are those of the lines drawn, at 10% volatility. The number
  before the scaling is said once, with the multiple that explains the difference.
- **怎么看 stands once** where several tables of one kind follow each other; 说明什么 stands under each. The lists of
  今天 carry neither: the two lines belong under a chart or a table.
- **A question for the owner is on 今天.** A card whose reason waits for the owner and has no question in the lead's file
  gets one from its own record (`page.ordered_asks`), so the count on top and the list always agree. An id of ours is never the title.
- **A phone shows every word.** A table of sentences becomes one block per row (`_table(..., stack=True)`), the tabs wrap,
  nothing is cut off.
- **The charters stay as written.** `page._plain_rule` changes only what is shown of a rule: 负责人 becomes 你, a command or a file name
  becomes the word for what it is, a decision number goes to the fold.

A reason that quotes a replay number (the word 回放) gets one more line, with the months that replay covers: they are
read from the run on the cover, `stages/05b_native/native.json` (`window`), and nothing is typed by hand.

What a person writes once, all optional, in `card_reasons_zh.yaml` beside `zh` and `of` (checked by `charter.reason_problems`):

| key | says | shown |
|---|---|---|
| `short` | at most 12 characters: what stopped a card whose test cleared | under 检验达标, as 但… |
| `how` | at most 14 characters: what a pass turned out to rest on, once that was measured | after 为什么过 on the card's small picture |
| `lacks` | in Chinese, what an open card still needs | 还缺：… in place of the English `blocked by:` line |
| `ask` | `title`, `question`, `default`, `reply`: what the reason leaves with the owner and the words that settle it | the question on 今天, without it a plain one; `title` and `reply` beside 等你决定 |

A theme's Chinese name is `zh:` in its `theme.yaml`; a model's short name is `short:` in the lineage registry (at most 12 characters).

## The look (look B, since 2026-12-26, DX202)

The look of the basket page is the look of every page: a tinted desk with white sheets on it, large round corners, one
accent, air instead of lines, details folded. The whole description is section 1 of
[`docs/plans/2026-12-23_research_pages_redesign.md`](../plans/2026-12-23_research_pages_redesign.md). Every colour, size and
corner is a variable of `DESK` in `knowledge/shared/page_look.py` (`DESK_DARK` in the dashboard's frame); the parts every
page shares (header, sheets, keys, folds, tables, chips, inputs, notes, focus ring) are `page_look.desk_parts()`. Change
a colour there, not in a rule of `page.CSS`; `page.CSS` keeps only its layout, and its short names (`--tx`, `--line`, …)
are read from the same variables. Steps 1 to 3 (G272) gave it to the shared parts, 今天, 卡片, each card's page, 团队,
规则, 发现库, 研报探索 and the card search, and step 4 to the served reports (above); the page builders follow in step 5.

On 团队, 规则, 发现库 and 研报探索 the title of a section stands on the desk and each thing under it (what runs now, a
principle of a charter, a finding, a lesson, an idea, a report) on a white card of its own; a folded block that stands on
the desk is a white key. On a computer 团队's running work and a charter's principles stand in two columns.

A card's page is one large sheet with the card itself (name, state and result, reason, its two reports, the steps it
walked, its curve and what is strong and weak about it) and under it one sheet for each block: the history, the related
pages, the exploration's files, the findings and the family. On a computer the blocks stand in two columns, shared by
height and in their order, on a phone under each other. Where a column is too narrow for one line per book, the chart's
table turns to one line per number (`book_chart(tall_table=...)`). A phone cannot always hold a column per book: the
chart draws that form with narrow cells, a model id in one piece, and, where it still does not fit, keeps the first
column in view and writes above the table that it goes on. The same chart stands on `/basket`.

Colour says three things only:

- **amber**: it waits on the owner (the mark 等你决定, how long each question has waited);
- **green**: a passed gate (the word 通过 on a card);
- **red**: a failed gate (the word 没通过).

Every other status is a plain word in a round chip; 卡住 has a dark outline. A result is a small square, a state is
round. Charts keep their own colours, which the text under them names (blue the book, grey the baseline, orange the
pool).

**Sizes** are `DESK`'s: the answer of a page 34 px and a large figure 32, its title 30, a sheet's head 20, a name 17,
text 16, small text 14, and 13 is the smallest (table heads, tags, stamps, chart labels). On the pages that have the
look (steps 1 to 3) nothing a reader reads is smaller than 13 px, at any width from 320 px up.

**On a phone** (760 px and below) what a finger touches is about 40 px high: the tabs, the search box, the keys, the
folds, the view switch, the date box and line names of a growth chart, and the rows of a list of links. A link that
stands alone gets a wider reach that moves nothing around it. A card number beside its name in a table row stays a small
link.

A card's cover whose bars carry names beside them is drawn taller when the names need it (a line each), and a card
page's large figure is drawn at four widths, the narrowest for a phone 320 px wide.

**Tests hold the look** (`tests/unit/test_research_home.py`, `test_home_figures.py`): the style sheets write no colour of
their own (the book chart's white card apart), no size under 13 px, every class on the page has a rule, the results and
等你决定 keep their own look, a day on a cover stays whole, every number and name of a small chart shows in full, and no
page is wider than a window of 320, 375 or 1440 px (this last one is skipped where no headless browser is installed, as
in CI). The colour check reads the sheets of the home page, 发现库 and 研报探索; 收益分布's keys carry the colours of the
lines they name, so only its sizes are checked.

**Dark is for the dashboard's frame.** `/embed` sits in the dark IBKR Analytics app, so it is served with the dark set
(`.rh.rh-dark`, the same names, `DESK_DARK`). A page opened by a click inside that frame (a card, 发现库, 策略篮子) turns
dark by a small script (`page._FRAMED`); the static copy and the friends' edition have none.

**Nothing is cut.** No `line-clamp`, no `…`, no scrolling inside a panel: a long name wraps and the page scrolls. A test
holds it (`test_no_sentence_is_cut`).

**The result is always a label.** A card page draws the state and the result under its title, with the note on what a
pass does not mean right below, and then the reason.

## Layout (G213; six entries since G272 step 4, 2026-12-24)

*2026-12-21, goal G213: the rendering was redrawn; every number and every source stayed as in G191. 2026-12-24, G272 step 4
(DX183): the nine tabs became six entries (the plan's five and 策略篮子, which came to main after the plan), and the first
page answers what waits, what is new and what runs. No number or verdict changed.*

It fills the window. A fixed top bar holds the title, the read time, a mark (实时 on the server, 静态副本 in the static
copy), the search for a card (live pages only) and the entries. 今天, 卡片, 团队 and 规则 are tabs: radio buttons and CSS,
so they work in the static copy too, and the live refresh keeps the chosen one. 策略篮子 and 发现 stand beside 卡片 as
links to pages of their own. A link such as `/#gal` opens a tab; the old addresses `/#list`, `/#pipe`, `/#themes`,
`/#effort` and `/#src` open the view or fold that took their content. On a window narrower than 760 px the fixed bar is
two lines (title, mark and search; then the entries), the live page leaves out the read time, and columns stand under each
other.

- **今天**, the first page:
  - **等你决定**, one row per question, the most useful first (the lead's `rank` where it gave one, then the longest
    waiting): the title, how long it has waited, **复制“回复”** (copies the reply the lead recommends, to paste into the
    chat; the server records nothing and it is not an approval; live page only; beside the first button, one line says
    how to use it), 看材料 or 看这张卡, and 看全文 (the question, the suggested reply and what happens without one). A card that waits for the owner without a question in the
    lead's file is listed too (above). The heading carries their number (`page.asked_count`), and where more things
    wait than cards, the line of 正在推进 says both, so the two cannot be read as one count: 1 张等你决定（等你决定的事一共
    5 件）. The charter's open questions are one fold below: they block nothing.
  - **新到的页** beside it: the report pages that reached `origin/main` in the last 7 days, by the day they arrived, newest
    first; eight shown, the rest folded. A page that was only renamed or moved keeps its first day; a commit that brings a
    page more than three days after the day in its name counts by that day. New files of this computer's reports folder are
    listed too, marked 只在这台电脑上 (not a byte-for-byte copy of a committed file); a static copy leaves them out. No list
    is kept by hand.
  - **正在推进** below: the cards in hand, one row each with what it waits for, how far it got and its two report doors,
    the state beside the name, in more than one column on a wide window; eight rows, the rest folded. The others are counted, with the link to the full list.
- **卡片**, one list of cards in three views: **封面** (the gallery, one card per IDEAS card, method cards left out; see
  "Strategy cards" below), **清单** (each card's reason and date, the stage counts (table 4) and the pool (table 2); a
  state has one name and one count on every page, `page.group`, read off the card's pill: 推进中 (等你决定, 可以入池 and
  在做), 已在策略池, 排队, 停着, 已结束, 方法卡) and **主题** (the themes table, table 3). Above the views stand two folds
  side by side (`page._folds`): the key to the two labels, the state and the result, which says what each word means, and,
  on 封面 only, the market explorations. On a phone the search and filters of 封面 are folded too. A cover is at least
  272 px wide, and the labels of its chart stay between 13 and 16 px however wide it is (`@container` steps in `page.CSS`). A card's state is one of 等你决定 (an open question names it, or its own reason
  waits for the owner), 在做 (someone works on it, or the lead is checking it), 可以入池 (passed, not in the pool yet),
  已在策略池, 停着, 排队 and 已结束; each is a word in a round chip, so colour never carries the meaning alone.
- **团队**: the week's trials (with the weekly cap when the lead's plan file gives one) and merged PRs, then the queue's
  table with the status as a pill. Two folds follow: **精力分布** (figure 1, trials and predictive looks, table 1; figure 2,
  merged PRs by kind, stacked; hover or keyboard focus on a bar gives its week, kind and value) and **数据从哪来** (the
  saved runs the covers come from, the reports folder, every file the page could not read, and report pages whose name no
  button can find).
- **规则** shows the charters ("Charters and reading lines" below).

**The search** takes a card's number (70, 070, IDEA-070) or part of its name: one hit opens the card's page, several are
listed with where each stands. It is on the top bar of the home page, card pages, 发现 and 策略篮子, and in the band of a
saved report page. The server answers it (`/find`); a static copy and the friends' edition have none.

A topic page uses the same top bar, with the tabs as links back to the home page. It shows the card's pill, the
verdict pill of its cover run, the seven stages with the one reached marked (an earlier stage without a record has a dashed
border and says 没有做这一步), and the verdict.
Merges that changed nothing about the card's state or results are counted in one line, 另有 N 次整理 (`Entry.tidy`); every other
entry has one Chinese title made from what happened (建卡, 写好探索计划, 检验一次：不达标), and the record as it was written is in the fold. Where the card's cover
has a curve with a lineage id, the shared book chart (`knowledge.shared.book_chart`, G139) of the same saved run follows, on a light
panel, with 怎么看 and 说明什么 under it. Then comes the thread as a vertical timeline, by date from new to old; within
a day the entries without a time come first: the owner's own decision (`*pool pick:*`), the lead's, the rest, and last the
exploration they were made on. A lead's close that the owner's later pick overrules says so. A filled dot is a record and a hollow dot is a summary. The card's reason
stands once, at the head of the page; on the family page another card's reason stands under the event it was written for,
and under none when it names a later day or the event said something else (G284). The report, family and decisions sit in a
side column, which moves under the timeline on a phone.

### Two pages per card (G246, owner decision DX178; before it: one report per card, G224, DX173)

*2026-12-22.* The owner's words, by voice: “我希望把数据探索和报告分开。就是数据探索，应该是一个发散性的探索，然后报告它应该是根据卡片所描述的策略的一个精准的回测报告。” A card has two separate owner pages.

| Page | File type in the name | What it holds |
|---|---|---|
| **探索分析报告** (exploration) | `数据探索` | A report of its own, broader than the card, that teaches the product and the data set: the product (how it works, who is on the other side), the data, the return distribution and tails, the relation to stocks and rates, the macro picture (business cycle with NBER start, end and announcement dates, inflation, policy; regressions explained in words), the checks tied to the card, and what we learned. Facts that do not serve the card belong here too. The model is IDEA-110's page (G245). |
| **回测报告** (backtest) | `回测` or `筛选` | The exact backtest of the strategy the card describes: rule, instruments, costs, benchmark, curve, drawdowns, sensitivity, worst stretches. A difference from the card's rule is stated at the top. |

Rules:

- A card that stopped at the exploration has no backtest report, and the home page says so in words
  (**没有回测：停在探索分析**, with the card's verdict line). A card with a recorded test and no exploration page says
  **没有单独的探索分析**. An exploration page is never labelled 报告 alone. A sketch curve inside an exploration says
  示意组合，不是回测报告.
- Exploration is free to look at description, same-period relations and lead-lag between macro series. A read of a
  tradable asset's later return given an earlier state is still a counted look.
- One page of each kind per card. A Chinese and an English version exist only as translations of the same page.
  Markdown files are the researchers' working record, never a second report for the owner. The page is in Simplified
  Chinese.

**Names (DX177).** `日期_IDEA-编号_短名_类型.html`: the day the page was made, the card, a short name, and one of
`数据探索`, `回测`, `筛选`, `事件研究`, `复核` (`.zh` / `.en` may precede `.html`). 事件研究 and 复核 pages, and every other
page of a card, are listed on the card under 相关页面. A page that looks again at several cards sits in a study
folder whose `study.yaml` lists them in `reviews:`; each of those cards then lists it, with no card edit (G233). Method pages keep their own names. Pages renamed by G246 are
listed in `alpha_research/research/report_names.yaml` (old path: new path); the running server answers an old report
address with the new page. The frozen strategy tracker and earlier tracker entries keep the old names.

**Which page a card shows** (`home/reports.py`): a page whose name carries the card, in a study or spec folder or
committed elsewhere; a copy in the owner's reports folder only when nothing is committed. Another card's page counts
only when `alpha_research/research/card_reports.yaml` names it for this card. So does the page of a whole market, whose
name has no card number (`日期_短名_数据探索.html`, G279): one page can be the exploration of several cards, a line for
each; without a line it is only a related page. The same file decides when a card has two
pages of one kind:

```yaml
IDEA-103:
  backtest: <repo path>        # exploration: <repo path> the same way
```

**The button opens the run on the cover (G287, 2026-12-24).** `curves.choose` names one recorded run for a card's cover, and
`reports.follow` puts the 回测报告 button on the page of that same run. A page says its run by its folder: a formal review's own
folder (`pool/<strategy>/runs/<run>/`), or the spec's. The page of a formal review comes before the page of a screen, which
tests one idea in the book. Every other page stays under 相关页面, with the day of its test and 达标 or 不达标; the limit of eight
lines never cuts a recorded test. Two exceptions: a page chosen in `card_reports.yaml` that names no run (a study's own page of
the test) stays on the button, and when the run on the cover has no page the button keeps the old one and the check below
names it. The check also names a line of `card_reports.yaml` that chooses the page of another run: the button passes it over. Until that day IDEA-037 showed the curve of its formal review and opened a screen of another book, which had failed.

The card tile and the 清单 view's table show the two links, on the tile each behind the small mark of its page's kind.

**On the card's page the two are two doors (G272 step 3, 2026-12-24, DX183).** Under the card's name and verdict stand
探索分析报告 and 回测报告 side by side (one under the other on a phone), each with the mark of its kind, its day, a 中文 /
English switch only when both versions of that page exist, and the page's own short answer: the lead's 「一句话：」 line,
else the first paragraph that opens with 「结论：」, there the sentence that starts with 结果 when one does
(`reports.conclusion`). The words are the page's, never cut or rewritten; a page with neither shows none. A missing page is
a dashed door that says why. The side column keeps only 相关页面 (the other pages, and the research browser's page of the
test). The server reads each page as it serves it (an old exploration with its Chinese front) and remembers the sentence
until `main` or the file moves. The friends' edition has its own card page, without doors. The history below shows its latest three
events (`page.RECENT_EVENTS`); the older ones wait in one fold, 更早的 N 条.

**A card that has only Markdown** gets its page made from it: `python -m alpha_research.research_pack home pages
--convert` writes `eda.md` as `…_数据探索.html` and a spec's `report.md` as `…_筛选.html` (a pool spec's as `…_回测.html`)
beside it. The page opens with a **Chinese front** (next section) and keeps the English original word for word in a fold
below it: no number or sentence is changed (the converter checks that every word and number of the Markdown is on the page
and fails loudly if not), figures are embedded, formulas are drawn by MathJax, links to files go to GitHub. A bare `|`
inside a table cell is escaped on the way, so the table keeps its columns; the Markdown stays as it is. The page carries
the Markdown's file name, its SHA-256 and the SHA-256 of its front, so a change of either makes it stale; the command
refreshes it, and never overwrites a page without that mark. `research_pack build`, `research_pack sync` and `knowledge.shared.eda` (when it
writes a concluded `eda.md`) make or refresh the page themselves. A hand-written conclusion in `eda.md` is the one case a
tool cannot see: the check below names it.

#### The Chinese front of a page (G284, 2026-12-23)

The owner reads Chinese pages. English that a tool wrote or that was committed before stays as the record, under
`英文原文（<day> 写的，原样放在这里）`, or, when the file holds a dated correction, or a dated line that paused or dropped the card, from after that day (G291, G299),
`英文原文（<day> 写的，后来加过带日期的更正，最近一次 <day>）`. The first `<day>` is the day in the page's name (else its
folder's), and never later than the day git first had the Markdown (G302, 2026-12-27): a page named for the day it was
renamed does not say the text was written then. Pages already on file change only when they are written again.
What stands above it comes from one of these:

| page | where its front comes from |
|---|---|
| a screen or condition test (`report.md`) | written by `alpha_research/research_pack/home/zh_front.py` from the saved report: the answer (检验不达标 with the reason, or 检验达标, never 通过), the rule, a table of the gates with what each one asks, the main result, the books, the pictures with 怎么看. Nothing is computed |
| a formal review (`pool/<strategy>/runs/<run>/report.md`) | written by the same module (`review_front`, G287) from the numbers the review saved: the answer, what was missed, the chart of the card's cover, a table of every gate and stop line (问的是什么, 要求, 实际, 过没过), costs, parameters, sub-periods, and codes in the fold 出处. See "The page of a formal review" below |
| an exploration (`eda.md`) | `eda_zh.md` in the same folder, written by hand (format in `knowledge/studies/TEMPLATE.md`) |
| a page a script or a person built (it has no `source-sha256`) | its `eda_zh.md`, or for an old `index.html` a `zh_front.md` beside it. It goes in as one marked section, `<section id="zh-front">`, replaced on the next run; nothing else of the page changes, the lead's box included. Its English part is folded too: on a page built from `eda.md` what follows the first heading, on any other page all of it, unless the page holds a lead's box |
| a tear sheet in an exploration folder (`tearsheet*.html`) | one fixed Chinese line on top; the rest stays English |

- **A spec that reads exchange data gets words only**, no number and no picture of its results. The tool finds these from
  the spec's `inputs` (a kind that is not on its open list, itself or through a signal a condition uses), so a new kind of
  input is closed until someone adds it to `OPEN_KINDS`. For an exploration it reads `inputs` in `study.yaml`.
- **A new gate, book, baseline or picture name** has to get its Chinese words in `zh_front.py`. The unit test
  `tests/unit/test_home_zh_front.py` goes over every saved report and names the ones that are missing. A new
  `signal_fn` also gets its line in `RULES`, a new condition folder in `GATES_OF`: what the rule does, in one or two
  sentences.
- **An old page that may not be edited** (`unchanged` in `report_names.yaml`: its growth chart is older than the shared
  book chart, G139) keeps its bytes. Its front stays in `eda_zh.md`; the home server puts it over the page as it sends the
  page out (`mdhtml.over_closed`, like the band), so a copy opened from the folder has no front. The check names it as a
  warning until the chart is redrawn.
- **A picture more than five times as wide as it is high** (a row of small charts) keeps its height in the front and slides
  sideways. Better is a picture of ordinary shape.
- Files whose name contains `template` are moulds of a build script. They are never listed as a page to read.

#### The page of a formal review (G287, 2026-12-24)

`research_pack build <manifest> --run <run>` and `home pages --convert` make it, with no hand work, for a review whose run has
an entry in the lineage registry (`run:` in `alpha_research/research/lineage/models.yaml`). It goes beside the review's
`report.md` as `<day of the review>_IDEA-NNN_<short name of the book>总评审_回测.html` (a page written before 2026-12-24
keeps its name, 正式评审).

- **Two small files hold its numbers.** The review saves its results under `data/backtest_runs/<run>/`, which is not in git.
  `home/review_data.py` copies what the page shows into `review_page.json` (gates, costs, parameters, sub-periods) and
  `review_page_daily.csv.gz` (daily returns of the book, the mix and cash) beside the report. Nothing is run again. On a
  computer without the saved run the committed files stand, so the check that a page is up to date works in CI.
- **One chart.** `curves.chart` draws the card's own page and this page from the same `Cover`, so they cannot differ.
- **Exchange data.** A review with a futures input gets words only and neither file.
- **A stop line is said first.** When the gates alone say KILL, whatever the recorded verdict (FORCED), the answer reads
  该放弃或者重做 and not "fill the gaps and review again". What was hit is told in the words of its failure, never by the name of
  the gate, which is its good outcome.
- **The rule beside what it did.** The page says the volatility asked for and reached, and whether the drawdown rule ever acted:
  the chart is at 10% volatility, so its falls are deeper than the ones the rule looks at.
- **New words.** A new strategy needs an entry in `REVIEWED` (what it is, its rule, how it relates to the card), a new parameter one
  in `KNOBS`, a failed data check one in `DATA_FAULTS` (or in `KNOWN_FAULTS`, when the data tracker has the cause), a new gate its case in `_review_gate` (all in `home/zh_front.py`). The unit test names what is missing.
- The notebook and `report.md` of the pack stay as they are; the report is the fold at the end of the page.

**Checks** (a new card or test cannot land without its pages): `python -m alpha_research.research_pack home check
--reports` fails when a card with a concluded EDA (`eda.md` states its recommendation) has no exploration page, when a
card with a recorded test (a spec folder with `report.md`) has no backtest or screen page, when a card has two pages of
one kind and `card_reports.yaml` does not choose, when a committed page of a card has a name outside the pattern, when a
converted page is older than its Markdown or its Chinese front, or when any card has no Chinese line in
`alpha_research/research/cards_zh.yaml`. Since G284 it also fails when an `eda_zh.md` was written for an older `eda.md`
(its first line carries the hash), when a front has a number that neither `eda.md` nor `eda_results.json` has (rounding,
percent and basis points are understood), when the front of an exploration on exchange data has a measured number, when the
结果 column of its table says anything but 成立, 不成立 or 说不清, and when a concluded English `eda.md` in a folder dated
2026-12-24 or later has no `eda_zh.md`; older ones are printed as `WARN`. It runs as the pre-commit hook
`check-card-reports` and as check 8 of the process audit (`python -m alpha_research.audit`). It reads the working tree,
never the owner's reports folder. Since G287 it also fails when a
registered formal review has no page, and when a card's cover draws one run while its button opens the page of another. The
second needs the shared ledger; without one (CI), or with an empty one, it is skipped with the line `not compared`, and so are
the Chinese reasons. It does not yet check what an exploration page contains: that list becomes a check after
the owner has seen the model page (G245). The two credit folders are named by G245 and are exempt from the name pattern
until then.

**The research browser's test pages** (`data/research_browser/tests/`, git-ignored) are built from the saved stages,
with no backtest, no trial and no re-run: `python -m alpha_research.research_pack index --browser-only` writes only that
folder, never `RESEARCH_INDEX.md` (a full build took about 25 s on 2026-12-21). The server runs it in a background thread
when `origin/main` moves and the last build took under two minutes (otherwise once a night, from 03:00 SGT); a failed
build leaves the old pages and is shown in the 数据从哪来 table on 团队.

### An EDA's intermediate outputs and a notebook to step through (G232)

*2026-12-22, owner request.* Every concluded EDA has a **walkthrough notebook** and its saved files reachable from its
card's page, block 「数据探索的中间结果」. Where a study keeps both notebooks and has `explore_cells.py`, the button there opens
the computed one, `eda_walkthrough.ipynb` (G271). The files are folded, and the folder's name with them (G284).

- **The notebook** (`eda.ipynb`, or `eda_walkthrough.ipynb` beside a notebook someone worked in): one section per `eda.md`
  section with the text as written, and under it the saved outputs of that step as tables and Plotly charts
  (`eda_results.json`, `p7_looks.json`, and **every other data file of the folder, whatever subfolder it sits in**:
  `data/`, `results/` and others; G254). **Read-only**: it loads files and shows them. No cell runs a predictive look, an
  `eda_check` or a `run_*.py`, or writes the signal ledger, a trial or the lake. The last cell is a commented re-run with
  the warning that looks are counted. It is executed once when built, so it opens with outputs (about 370 KB each); in
  JupyterLab *Run All* redraws it from the same files. Nothing is cut without a word: beyond 40 tables of one file, 60
  rows of one table or 25 files the notebook says how much is left and how to see it (`W.show_file(HERE / '<file>',
  everything=True)`). At most 10 curves and 10 bar charts are drawn; a curve of daily returns is their running sum, and
  its title says so. A chart is saved as data and drawn by JupyterLab's own Plotly extension: a chart saved as a script
  stays blank there until its cell is run (G254). Git-ignored inputs are loaded only if present, with a one-line note
  otherwise.
- **Vendor rows are withheld** (`knowledge/shared/eda/withheld.py`, the one list; the repository is public). A file on it
  (contract-level CME option values, per-session CME futures returns, daily series built on Cboe's VIX family) shows in
  the SAVED notebook only its name, row count, column names, date range and one Chinese line saying the rows are not in
  the public copy because of the data terms; run on this Mac, the same cell shows the rows. The build sets the withhold
  for its own kernel, and `home check --reports` fails a saved notebook that shows rows of a listed file. A new EDA whose
  data file holds vendor rows adds a line to the list; summary statistics and per-episode results are not listed. **A
  table outside `data/`** (for example in `results/`) of a study whose `study.yaml` names an input from Databento or Cboe
  gets the same treatment without a line in the list (G254); JSON results are shown. The `/repo/` viewer on this Mac still
  opens the files themselves. **Six of them are git-ignored (G236, owner 2026-12-22)** and marked `local_only` in the
  list: the contract-level CME tables of IDEA-079 to 082. They are absent in CI, a fresh clone, the jobs clone and the
  reading clone, so each listed file's row count, column names and date range are stored in `withheld_meta.py` (a test
  compares them with the file where it is here) and neither the build nor the check reads the file. With the file absent
  the cell prints the stored summary and says in Chinese that it stays on the owner's Mac, and the card page lists it
  without a link and with the same line.
- **VIX lines are refused** (2026-12-22, G248): the same check reads the saved charts of `eda.ipynb` /
  `eda_walkthrough.ipynb` in every study folder, concluded or not, and fails a trace whose name or chart title says VIX
  or VIX3M and has more than 60 points (the CFTC open interest of VIX futures is public and passes). Leave such a cell out
  of the saved copy with `os.environ.get(withheld.PUBLIC_BUILD)`. Hand-made notebooks and saved tables are not read.
- **Make or refresh it:** `python -m knowledge.shared.eda notebook <folder>` (`--all` is the re-runnable backfill of every
  concluded EDA, `--force` remakes a fresh one). `eda run` and `eda fill` make it themselves once `eda.md` is concluded.
  A scaffold notebook of `eda new` is replaced; a notebook someone has worked in never is.
- **An exploration that computes (G257, owner 2026-12-22: the notebook "has no EDA in it").** A study may hold
  `explore_cells.py`, its exploration as a script in cells: `# %%` starts a code cell, `# %% [markdown]` a text cell.
  `eda notebook` puts those cells **first** and the saved study below a divider. They compute from the study's saved
  series and the lake, so the reader changes a parameter in section 1 and runs them again; every parameter the text
  invites the reader to change is tried before the page ships. What it covers: how the returns are distributed, where the
  fat tails come from, what falls together and when, drawdowns, NBER recessions, inflation, a regression on the drivers,
  volatility clustering, one cell to play with. The rules do not change: same-day and same-month description only, no
  later return conditioned on a state of today (that is a counted look), data to 2025-09-30 (or the study's own earlier
  end), nothing written, no daily value of a series whose terms forbid it. `explore_nb.py` has the tables and charts
  (`E.lines`, `E.panels`, `E.histograms`, `E.bars`, `E.stack`, `E.heat`, `E.table`): one colour per series throughout, one
  axis per chart, Chinese names from `E.names`. **Every number in the text must stand in an output of its section** (or in
  a parameter): the build fails otherwise and `home check --reports` reads the committed notebook the same way. It
  catches a number that no longer matches its chart, not one that stands there with another meaning. An edit of
  `explore_cells.py` makes the notebook stale; format the file with black before building. First one:
  `2026-12-16_eda_modular-book`. A folder without the file keeps its read-only notebook, byte for byte.
- **A market exploration leaves a notebook too (G260, 2026-12-22).** A study with `exploration_plan.md` and no card
  holds `explore_cells.py` (first picture, then numbers; the parameters a reader changes on top) and the `eda.ipynb`
  built from it; it needs no `eda.md`. The home page's market line and the findings page link it as 动手版
  (`/lab?open=...`). Where a cell reads vendor or CME-derived numbers, the notebook is committed without outputs
  (`--no-run`) and says so in its first cell. `study_registry check` refuses a concluded exploration dated
  2026-12-23 or later without the two files.
- **The check:** `eda check` holds a concluded EDA whose notebook is missing or older than `eda.md`, `eda_results.json` or
  `p7_looks.json`; `home check --reports` (pre-commit and process audit check 8) names every such folder with the command
  that makes it, and also a notebook that leaves out a saved file in git or shows an older version of one (G254: fifteen
  of forty-one left files out). A merge conflict in an `eda.ipynb`: take either side, then `eda notebook --force
  <folder>`.
- **On the card's page:** the folder's committed files, each with its size and one line, every one opens from
  `origin/main`: Markdown rendered, `.py` / `.txt` plain text, a notebook rendered read-only (nbconvert), a table
  (`.csv`, `.csv.gz`, `.jsonl`) as its first 200 rows with `?raw=1` for the whole file.
- **One click into JupyterLab, logged in (G256):** 「在 JupyterLab 里打开笔记本」 on a card's page, and the line in the band of a
  read-only notebook page, go to `/lab?open=<path>` on the home server (`home/lab.py`). It reads the record that the
  running JupyterLab writes about itself (`jpserver-*.json` in Jupyter's runtime folder, readable by the owner's account
  only), checks that this JupyterLab serves the reading clone and answers, and sends the browser to the file with the key
  in the address, which JupyterLab turns into its login cookie. JupyterLab's login stays on. The key goes only to a click
  on the home page or to an address the reader opens (the browser says which, `Sec-Fetch-Site`); a link on another site
  ends on a small page with a button to click. A file that is not in the reading clone and a JupyterLab that is not
  running are said in words, the second with the line that starts it. `http://localhost:8765/lab?open=<path>` works from
  a chat, an email or a bookmark on this Mac, and `/lab` alone opens JupyterLab's front page. Limit: any program on this
  Mac that can reach port 8765 can ask for the same address, so the home page is for one person's machine and listens on
  127.0.0.1 only. Never put it on a network. Links between the page and JupyterLab always go through `/lab`, never to
  port 8888 directly (a test holds this).
- **JupyterLab, always on:** it serves the
  **reading clone** `~/PA Investment/Invest_strategy_read` (`RESEARCH_READING_CLONE`). The launchd agent
  `com.pa-investment.research-lab` (`scripts/run_research_lab.sh`, `scripts/setup_research_lab.sh install|update|remove`,
  installed from the jobs clone like the home agent) serves it with `IBKR_SHARED_ROOT` pointing at the main checkout so
  lake reads work. The clone fast-forwards to `origin/main` every 10 minutes and after each fetch of the home server
  (`home sync-reading`). **Your changes never stop it and are never lost (G254):** a file you changed that main did not
  touch stays as you left it; one that main changed too is first saved beside it as `<name>_我的改动_<date>_<time>`, and the
  card's page links to that copy; a notebook you only opened (JupyterLab rewrites its metadata) needs no copy. Before G254
  the clone waited until it was clean, and opening four notebooks on 2026-12-22 stopped it. It never resets, stashes or
  deletes, and a clone with commits of its own is left alone and named in red on the page. To work on a notebook for
  longer, save it under your own name. No research-pack save hook runs there, and nothing is ever run from or written into
  the main checkout or the jobs clone. JupyterLab's token is printed in `logs/research_lab.error.log` of the jobs clone.

### Replay notebooks run to the end in the reading clone (G255)

A replay notebook opened in JupyterLab from the reading clone no longer stops at the first stage whose recomputation
differs from the saved one: it shows a small Chinese table (which step, saved against today's, how many rows or keys
differ, the largest difference, the first date) with the likely cause, says 记录在案的结论不变, and continues with today's
data. Everywhere a result is recorded (build, rerun, `research_pack check`, CI) the check stays strict. Mechanism, the
switch `RESEARCH_PACK_ON_MISMATCH` and the date-unit rule: `docs/guides/research_pack.md` ("Replaying in the owner's
reading clone"). The JupyterLab start script and the running kernel are not touched: a notebook picks the new behaviour
up when it is next run after the reading clone has synced.

### Strategy cards

The cover of a card is the return curve of one recorded run, read from the files that run saved. No run is computed
again. A card with no recorded run gets no curve: its cover is the main figure of its own exploration (below).

**A new card reaches the page by script (owner, DX188, 2026-12-23).** Nobody edits the page, a list of covers or a list of
pages. What is written once, in its normal place, and what the page takes from it:

| committed or recorded | on the page |
|---|---|
| the card in `knowledge/reports/IDEAS.md` and its Chinese line in `cards_zh.yaml` | the card, its stage, its colour; the cover says the stage in words |
| the study folder (`study.yaml` with the card, then `eda.md`, the page, `eda.ipynb`) | the stage, the exploration button, the notebook, the cover figure |
| a row of `signal_ledger` and the files the run saved | the curve, Sharpe and drawdown, 达标 or 不达标 |
| `report.md` of the spec folder and its backtest page | the backtest button |
| the decision on the card and its Chinese reason in `card_reasons_zh.yaml` | the reason, 已结束 / 没通过 / 可以入池 |

The server fetches `origin/main` every 10 minutes and reads the ledger at each request, so no restart is needed. One exception: a
registry entry in a form that only newer code reads (`:excess`, G278) shows 曲线文件缺失 until the server runs that code. After such a merge update
and restart at once (the commands above).
`home check --reports` (pre-commit) refuses a missing page, Chinese line or notebook. What the hook cannot see, a Chinese
reason that no longer fits because the ledger moved, stands in red in the table of 来源 with the card's id, and so does a
page or notebook that could not be read. `test_a_new_card_reaches_the_page_by_itself` walks a made-up card through all stages.

- **At the same volatility (G275, 2026-12-23; DX160, DX162; since DX206, 2026-12-27, the one yardstick: the deepest fall stands beside it and is no target).** Both lines are the daily return above cash, each times one
  number that brings it to 10% volatility a year, so the two carry the same risk and the steeper line has the higher
  Sharpe. Until then the covers drew the saved returns as they were: 14 of the 24 with a line to beat compared two books at
  different volatility, up to 3.5 times apart. A screen's saved series are above cash already; a condition test uses the bill
  rate its run saved; a review and a late run use DTB3 from the lake, and without a lake they are drawn as saved, with
  nothing saying 10%. A late run whose curve the registry marks `:excess` is above cash already and needs no lake (G278).
  The line under the cover gives both multiples. The chart on a card's own page opens the same way and
  has the button 原样 for the saved returns.
- **Every page, not only the cover (G276, 2026-12-23).** A growth or drawdown chart that compares lines opens with every line at
  the same 10% volatility a year, says each line's multiple under it and keeps the saved lines behind the button 原样:
  `book_chart` does it by itself, `python -m knowledge.shared.same_vol apply <page> --chart N [--cash | --excess]` does it to a saved page
  (its builder makes the same call), and `book_chart check` refuses a page dated 2026-12-23 or later without it. Lines that are
  no contest (parts of one return, two rules on two books) are marked with the reason: `same_vol leave <page> --chart N --why "..."`.
  The chart's start date (起点) is a text box that reads year-month-day in every browser (a date field shows the
  browser's own order): 2010-01-01, 2010/1/1, 2010-1 and 2010 are read, a date outside the data becomes its first or
  last day, anything else keeps the present start. Pages saved before 2026-12-24 keep their date field.
  The strategy basket's chart has neither the button nor the multiples (`same_vol="only"`, G278): its curves come in at 10%
  volatility already, and the basket's table 每条占多少 gives each strategy's multiple.

- **Which run.** `curves.choose` picks, among the runs that name the card in `signal_ledger` (screens and condition
  tests, never looks or clock re-runs) and `experiment_ledger`: the run in the strategy pool first, then a formal
  review, then a screen or condition test, then a row recorded late; within that a PASS first, then the run whose
  folder holds the card's backtest page, so that the cover and the report show the same run, then the newest. Until
  2026-12-22 (G233) the newest came right after a PASS: IDEA-047's cover showed the comparator of its own gate, and
  IDEA-001's a later gate that its report is not about.
- **What is drawn.** The growth of 1, month-end points, on one log scale shared by every card, with a dashed line at 1:
  - a screen draws the signal book after costs (`stages/05_portfolio/portfolio_signal.parquet`, `net`) against the
    ETFs that have a score that day, held equally (`portfolio_equal_weight.parquet`). For a signal that scores on few
    days (IDEA-006, IDEA-074) that line is out of the market on the other days, so it is not the always-invested
    equal weight the verdict compares with (`baseline_portfolio_equal_weight.parquet`); the note says so;
  - a condition test draws the gated book (`returns_gated.parquet`) against the ungated one
    (`returns_ungated.parquet`) at the recorded `vol_match.k`, with the idle money `1 - k` at the bill rate the run
    saved: the pair the test itself compared. Until 2026-12-22 (G233) the line left out that interest and stood too
    low, most of all on IDEA-086 (`k` 0.46: 22 log points of lead drawn, 1.9 recorded);
  - a review draws `equity_curve.parquet`. Reviews saved only the numbers of the mix they compared with
    (`benchmark_portfolio.json`); its line is made from the closes and the bill rate the same run saved, and drawn only when
    its Sharpe and volatility are the recorded ones (IDEA-037, 60/40, 0.61). Else the card says the recorded Sharpe in words.
- **First day with a position (G277, 2026-12-23).** The lines, the 10% and the numbers under the cover start on the book's
  first return above cash that is not 0, on the tile and on the card's page. A screen saves years before its first trade; in
  the 10% they lifted the later years above it (IDEA-017: drawdown −57.2% before, −49.5% now). More than a month of such days
  is said on the tile: 从第一次有持仓的那天算起. The recorded Sharpe and drawdown stay as recorded.
- **强在 / 弱在 (owner, 2026-12-23, G282).** Under a card's name one sentence says what is strong and what is weak about the
  run on its cover. `home/strengths.py` writes it from the saved daily returns, so a new run gets it without anyone typing.
  It reads four numbers against the S&P 500 (SPY) over the run's own days, both above cash and both at 10% volatility: the
  Sharpe ratio (0.15 apart counts as different), the maximum drawdown (at most 80% of SPY's counts as smaller), the
  correlation of the monthly returns, and the average month in SPY's worst tenth of months (gains, flat, about half, falls).
  A book that earns no more than cash is not praised for standing still. A screen's cover is its long-short book: when the
  long-only book of the same run still falls with the market, the sentence says so. A card that is 通过 also gets 为什么过,
  what its own passed test found. The card's page shows the numbers behind the sentence. It describes one history and is no
  test; a sandbox run gets no sentence, and without SPY's file in the lake the page only lacks the sentence.
- **The numbers.** Under the cover: Sharpe and maximum drawdown of the drawn line, the comparison line's below them (对照),
  and what the run's own test said (达标 or 不达标), then its date and kind. The recorded numbers are on the card's own page, in 出处; where a recorded
  Sharpe was not net of cash, the page gives both.
- **A late run's curve (G237).** A row recorded late keeps only numbers in its study's `sandbox_log.jsonl`. When its
  lineage entry (`models.yaml`) has a `curve` (`<committed .csv/.csv.gz>#<column>[:excess][@<from>:<to>]`, see
  `docs/guides/model_lineage.md`), the cover reads that saved column, with the line to beat from
  the same file (the entry whose `run` is `<run>#对照`). `:excess` says that the file holds returns above cash already (IDEA-096), so the bill
  rate is not taken off again (G278). The note under the chart says whether the line is net of cash, and when a
  recorded number is on another basis it says so with the raw line's own number: IDEA-095's holdout Sharpe 0.15 is above
  cash (the raw line reads 0.68) while its recorded maximum drawdown −9.63% is on the raw line. Chart fragments for the
  option-structure EDAs (IDEA-079 to 082) are not drawn: those curves are held for the data terms.
- **No curve.** A run whose files are missing or unreadable shows 曲线文件缺失 and why (a late row with no registered `curve`). A card with no run
  shows the main figure of its exploration (`home/figures.py`, G277): the first Plotly chart of its exploration page that can
  be drawn, else that page's first saved picture, else the first chart of its studies' notebooks, newest study first (never a
  notebook's saved picture: small and in English, G284). A page
  names another chart as its main one with `data-cover` on the chart's element or on a saved picture's `<img>`;
  `data-cover="一句中文"` also gives the cover its caption, and `data-cover="none"` leaves the card its words. A figure that is
  not a growth curve keeps its own scale. Every cover says
  探索图，不是检验结果, and is redrawn from the page's own numbers; a notebook template's bars of a saved table do not
  count. With no figure at all the cover says the stage in words, for example 探索做完了 / 还没做过正式检验. A card without a recorded
  run that has a backtest page (a trial run on the training period) says 没做过正式检验，探索时试算过 and keeps the link. On 2026-12-23: 66
  cards without a run, 38 with a figure, 28 with words (23 of them ideas nobody has explored). A page that is only in the
  reports folder is drawn on the local page and never written into the repository.
- **An exploration's growth curve is drawn like a run's cover (owner, 2026-12-23).** Each line is its return above cash times
  one number that brings it to 10% volatility a year, from the strategy's first day with a position; the strategy (the line
  its page draws thickest) is blue, a line its page draws grey stays grey, and the caption says 同样 10% 波动. Cash comes off
  first: the cash line saved with the chart, else the lake's bill rate. A book whose idle money earned nothing (IDEA-076, 077)
  is scaled as saved and the caption says 没有扣现金利息. A plain chart marked `data-same-vol="open"` is taken as it is; a
  shared book chart keeps its saved values in the page and scales them in the browser, so its cover is scaled here too.
- **What is never a cover, by rule.** A picture of the abolished chance to pass (DX165), told by the words around it or its
  file name, marked or not. Unless the page names it: a picture that shows only the books an idea is compared with, a sheet
  taller than 0.8 of its width, a thin strip. The next one takes its place, else words.
- **Words under every cover.** A colour key when there are two or more lines; a caption always, and when the small drawing
  leaves out a line of its figure, which ones it kept. A card that borrows another card's page (IDEA-099, 107) says so.
- **Training sandbox.** A run that is a sandbox fit and not a trial carries the label 试算，不是检验结果 on its
  cover, and the switch 显示试算的曲线 hides those curves. No such cover exists on 2026-12-21: every late row is
  a trial. Whether sandbox curves are shown at all is open question Q8 of the reporting charter draft.
- **Order and filters.** Pool first, then cards that passed, then cards with a curve, then a run without one, then an exploration's
  figure, then words, newest first in each. In the live page, a search box, a filter for the result (通过, 没通过,
  还没检验), one for the state, one for the family, a tick box for 有回测曲线 and the order run in the page. The static copy
  has no script.
- **Model ids.** Every curve on the page is a model in the lineage registry (G146). The covers' screens and condition
  tests were entered by G213 as M-150 to M-191, two more by G233 (M-213 to M-216), each with its `run`, and its
  comparison as `run: <run>#对照`
  (`docs/plans/2026-12-21_g213_home_redesign/register_cover_models.py`). A run that has no id yet is drawn on the
  topic page as the cover's curve in large, with a line that says so (G277); the shared chart takes over once the
  bare run has its entry. `lineage check` refuses an entry `<run>#…` whose bare run has none.

### 通过: the card, not the test (owner, DX186, 2026-12-23)

通过 on the page means one thing: the strategy may go into the strategy pool, or is in it. It is said of a card, never of a
run. Until that day a green 通过 stood on every card with a recorded PASS, closed ones included, and the owner could not
tell what had passed. `pipeline.Row.outcome` holds it:

| Card | On the page | From |
|---|---|---|
| A book of the card is in the pool (not retired) | 通过 · 已在策略池 | the `strategy_pool` table |
| The owner said so | 通过 · 可以入池 | the card's line `*pool pick:* YYYY-MM-DD · <one sentence>` |
| Ended without either, with or without a formal test | 没通过 · 已结束 | the ledger, the lead's close, a no-go review |
| Open, and every recorded run missed its test | 没通过 · its state | the ledger |
| The newest run cleared its test, nobody has decided | 还没检验 · 在做, the sentence 检验达标，主管在复核能不能入池 | the ledger |
| Open, never tested | 还没检验 · its state | |
| The ledger or the card's records cannot be read | no result label | |

- **The test's own words.** What one run's test said is 达标 or 不达标 (`pipeline.RUN_ZH`), on the cover, in the timeline
  and in the weekly table. A cleared test is not enough: IDEA-049 and IDEA-067 cleared theirs and are 没通过, because a
  review and a condition written before the run turned them down. The ledger, `signal_eval.json` and the gates are untouched.
- **The line stands until something later speaks against it:** a failed run, a lead's close, a no-go review or the status
  `graveyard` or `screened-fail`. A close of the same day does not (IDEA-070: the lead closed it in the morning, the owner
  counted it as passed at nine). `scripts/check_ideas_integrity.py` refuses the line without a PASS on a `*screen:*` line,
  on a card that has been turned down, or twice on one card.
- **It is not a promotion.** The formal review and `pool promote` stay as they are; the owner decides both.
- **What 通过 does not say stands beside it (G287, 2026-12-24).** 通过 only says that the card may go into the pool. The formal
  review before paper trading is another step, and a card can have the one without the other. `pipeline.pass_note` writes one
  sentence from the pool entry's state and verdict, never by card number: for a candidate whose verdict is not PASS it says that
  the review is not cleared and why (`NOT_CLEARED`; with the numbers of the review beside its report, `review_page.json`, how many
  of its gates were missed), for a card picked for the pool that it is not in it and has not been
  reviewed. A cleared review, and an entry on paper or live, gets none. It stands right under the label on the tile, on the
  card's page and in the friends' edition. A verdict FORCED reads 总评审不达标, no longer 评审没做完: the run was made, its
  pre-conditions were not met.

### The strategy basket (G278, owner by voice, 2026-12-23; one rule and one answer since G293, 2026-12-24)

`/basket` (「策略篮子」 in the menu, right after 「策略卡片」) asks one question, the page's own title: 再放一条策略，值不值？ The owner
ticks strategies like a cart; the answer, the numbers and the curve follow at once. Everything on it is in sample.
Plan and reasons: [`docs/plans/2026-12-23_strategy_basket.md`](../plans/2026-12-23_strategy_basket.md).

**Look B** (the owner chose it on 2026-12-24, 「用 B」): a desk with one white sheet. On the left the shelf of strategies,
on the right the answer. Its colours, sizes and corners are named once in `knowledge/shared/page_look.py`; since 2026-12-26 (DX202) the
rest of the site takes the same look, step by step (see "The look" above).

| On the shelf, in this order | From |
|---|---|
| 池子里的 | `strategy_pool`, everything not retired, each read by its own run; its line says how far it has come (候选, 模拟盘, 实盘) and what is left to say |
| 通过了，还没进池子的 | the cards the page calls 通过 (`Row.outcome`, above); there is no second rule |
| 没通过，但能帮池子分散 | the three ticks, below. A description, not a gate |
| 现在的底仓 | the book the team works from, `BASE` in `home/basket.py`: M-020, no gate. Its line says what it is, the old base book without its trend gate and its drawdown cut. Under this tier stands one line about the new base book, from the record `home/basket_notes.yaml` (tier → `zh` and the `card` it links); change it when a version passes or a new one is drafted or run |
| 恢复成现有池子 | a link, always there |
| 没通过或还没检验的 | every other card whose recorded run saved its daily returns, by the one run that stands on its cover, behind a switch that is off, each with one reason |

A new run, a card that passes and a new pool entry come onto the shelf by themselves: it reads the same records as the covers
do. A strategy is three lines: its name, what it earns in a few words, and one line about what it does to the present pool,
`最深回撤 a → b，一起动 c`. The line holds no answer chip: an answer is given when a strategy is ticked. A long-short ETF book,
and a book whose saved weights are lost (nobody can tell whether it sold short), can only be compared: the account holds ETFs
long only. A run recorded late (IDEA-095, IDEA-096) is read from the daily returns that the registry names, so its line says
只有每日收益. The first visit has the pool ticked (a member in the form that can be held); a passed card's own page has the link
「放进篮子看」 (`/basket?card=IDEA-0NN#rh-bkout`), which ticks that card too and opens at the result. A card that is in the pool
has no such link. A book that cannot be read stays on the shelf and says why; when the ledger itself cannot be read, the shelf
says 这里不全 and why.

**The three ticks** (`portfolio/basket.py:three_ticks`, `home/basket.py:fits_of`), each against the present pool, over the
years the two share, with the whole-share replay where one is saved and it covers the years:

1. **动得不一样:** the monthly correlation with the pool member it moves with most is below
   `gates.candidate_to_paper.max_abs_correlation` in size, read from the committed factory config. It is never typed here.
2. **回撤不加深:** both at 10% volatility, the deepest fall with it is no deeper over the whole period, and in neither half of
   the period more than 1 point deeper (`SLACK`).
3. **收益不拖累:** each unit of risk earns at least as much with it.

**A book with a gate is read beside the method without it** (G293, 2026-12-28). A condition test saves both books of one
run. Under a gated book of the group (加了门控的账) a second line, 不加门控时：, gives the three ticks of the book without the gate,
against the same pool, above the same bill rate and from its own replay; where only one of the two has a replay the line
says which basis it is read on. A tick both have is not the gate's doing. The ranking is unchanged.

A card stands in the group when one of its books has all three. The book that takes most off the deepest fall stands for the
card, the largest such gain first. The line under the group says how it was picked and that a card is not passed by it:
从 N 份账里按同一段历史挑出来的，有运气成分；卡片还是没通过，放进策略池前要单独检验一次 (N: the books that could be judged;
卡片还没有通过 when not every one failed). An address that names a book of the closed list opens
with that list open, so that a kept basket stays whole. A book in the closed list says its one reason: 只作比较 (cannot be held), 跟着池子一起动
or 和池子反着动得太紧 (tick 1), 回撤会更深 (tick 2), 收益会被拖低 (tick 3), 算不了, 读不出它的账, or the words of a known fault.
Without a pool, the limit or the list of known faults there is no group, and the page says which of the three is missing. A
card opens by its 说明 button, open already when a book ticked under it is in the basket, and says from which month to which
month the two were compared. A book that cannot be held says 它要卖空 ETF, and 能放的是只买不卖空的那本 where
its run saved one.

**A run that may not leave this computer.** When the folder of its spec holds `WITHHELD.md`, its line on the shelf, every
result that uses it and its line on the kept list say 「只在本机看，不要外传（交易所授权）」. That is read from the folder, there is
no list to keep. The picture that the chart's own camera button saves does not carry the words. A line without the mark is not
free to leave for that reason, and the shelf says so.

**What a result says,** from the top, on the white sheet:

- one sentence: 「X」加进来，看得出有帮助 / 看得出有害 / 看不出有帮助, the words of the test's answer and nothing else; a card that did
  not pass is 先不能加, a book that cannot be held 只能比较，不能加. With several newcomers it answers for the basket as a
  whole, 整个篮子合起来，看得出有帮助 / 看得出有害 / 看不出有帮助, read the same way and on the worse of paper and whole shares
  (`Result.whole`); the line under it counts the newcomers whose card has not passed and those that can only be compared;
- one line under it, what the newcomer still earns beyond the pool a year, with two errors:
  扣掉跟着池子动的部分，它每年 x，误差 ±y。A second sentence follows when the pool with it earns less for each unit of risk
  although the answer is "helps": only a small part of it is worth holding;
- three rails, 每冒一份风险赚多少 (夏普 small behind it), 最多跌多少 and 股市大跌时，平均每月: a knob for the basket and an orange
  notch for the present pool, to the right is better, the two numbers beside each rail. Every Sharpe ratio on the page is of
  returns above cash (扣掉现金利息), each line at 10% volatility. Where the whole-share replay speaks, the first rail's small
  words say so (夏普，按整股买卖), as the tables below start from paper, and how many of the books have no replay and stand
  in it with their paper returns (（3 条按纸面）); a knob off the end of its rail carries an arrow;
- up to a few short remarks: few months to compare, a book that can only be compared (with its reason when the headline
  speaks of more than one newcomer), paper much better than the replay, two books of one idea ticked together. Where the
  pool is one strategy, the first remark says why its figure here is not the one its own record has (G293, 2026-12-28):
  the page sizes it again every month from its past 36 months, and the same saved series held at one size over the same
  months has the second figure, worked out when the page is served;
- the chart, with its own start-month control (its caption says that every line stands at 10% volatility; the names
  over it are buttons at every width: a click hides a line in both panels, a second brings it back, hiding the last one
  shows all (G301), and the labels at the lines' ends and the fill follow the lines shown), and two thin
  bars, 钱怎么分 and 风险怎么分; the switch 算上相关性 from three strategies on; 恢复成现有池子, which restores the way of
  sharing too, and 存下这个篮子, with a link to the baskets saved before;
- four closed blocks at the end. **拆开看这个篮子** (G293 follow-up, 2026-12-27) takes apart whatever basket is on the
  page; it is worked out only while it is open (`?part=deep`, a read), so ticking stays fast while it is closed. It has
  four parts, each with one sentence on what to look at: **去掉它以后** (the basket without each strategy in turn, over the
  same days and by the same rule: Sharpe, also in whole shares where a saved replay covers the years, and deepest fall,
  each gap in Sharpe with two errors beside it. A row is marked 夏普掉得最多 or 夏普反而更高 only where its paper gap is
  0.05 or more and, where whole shares are counted, they say the same: the same row falls most there too, or stands
  higher there too. A row whose books have no replay counts its paper figure in the whole-share column; a row that
  cannot be counted in whole shares gets no mark. A book that may only be compared says so; these baskets are not
  counted in 看过几个篮子; the sentence names the first of the days every row uses and says that unticking a strategy
  may move them), **每一年** (each calendar year beside 旧底仓, losing
  years marked), **最深的三次下跌** (from the high to the low and back, and each strategy's part in points, which add up
  to the fall; a fall already under way on the first day says 已经在跌 under that date)
  and **股票和国债一起跌的月份** (whole months with SPY and IEF total return both below zero: how many, and what the basket
  and 旧底仓 did in them). Everything stands on the saved books at 10% volatility, like the chart (a review's book is
  already whole shares, the rest are paper, and the small print names them; 旧底仓 is scaled to 10% over the basket's
  own window, so its numbers change a little from basket to basket); a book whose numbers may not leave this computer
  is named at its head. **危机时期** (G293, the owner's question of 2026-12-27) shows how the basket came through bad
  stretches beside 旧底仓 and the S&P 500 at the same 10% volatility. It is a display: nothing passes or fails by it. It is
  worked out when its fold is opened (`?part=crisis`, a read), with one sentence at its head made from the numbers. The
  stretches are those of `alpha_research/portfolio/bad_times.py` and the holdings those of `portfolio/held.py` (G309:
  the rules stand there, none here); what the page computes itself is in `portfolio/basket_periods.py`. A stretch the
  basket does not cover whole is left out and said so, never cut. The S&P beside the basket is close to close, as every
  book's day is (below, **Days end at the close**).
  **股灾**: every fall of SPY (total return) of 10% or more from the highest close of the last 252 sessions, from that
  high to the lowest close before a new such high (a rule, not a typed list of dates; the last one may be 还没走完). Each
  fall has its sessions, the basket, 旧底仓, the S&P at 10%, SPY itself and IEF, and opens to each strategy's part in
  points (money-weighted, adding up to the basket's figure) and what each held going in. **股、债、美元一起跌的月份**: whole months
  with SPY, IEF and the broad dollar index (DTWEXBGS, month end against month end, the dollar by the day its value could
  first be read) all down; it says how many months shares and Treasuries fell together, so the two blocks can be told
  apart. **恐慌指数高过 25 的日子，前后各 10 个交易日**: their share of the basket's days, in whole tenths only (约三成: a finer figure
  beside the number of days would give away a VIX date, so a fund without a price on some of them is named with no
  count); a year's pace (252 times the mean day) and volatility inside and outside; and the old base book's own whole
  record split at 2009-09, sized after the fact, with the S&P over the same days. **经济衰退**: NBER's months (FRED USREC;
  announced much later, used only to look back), whole-stretch totals, never yearly rates; a recession the basket does
  not cover is shown from the strategies' own records, each sized after the fact over its own record, with the S&P over
  the same days. **Holdings** are said by class of fund, as parts of the strategy's own money, before the
  basket's share and before the scaling to 10%, only where the run's saved holdings give back its saved daily series to
  1e-9; otherwise 持仓没有存下来，对不上，所以不写, and a book of futures has no classes. VIX values, the days above 25 and the holdings
  are read when the page is served; none is kept in the repository. 全部数字 holds every table and the list of kept baskets. Its
  first table gives two betas to the S&P 500 (owner, 2026-12-27): against the S&P as it is, and against the S&P held at the
  same 10% volatility, month by month, by the same arithmetic as the shared chart's table below it, so that the two read
  alike; the S&P's own is 1. Beside the S&P's own first
  stands the money it holds at that volatility, the reason it is not 1.
  这些数怎么来的 holds the simple hurdle (它自己每份风险至少要赚 x 才值得放，它赚 y), the paper figure where the replay is lower, the sizes
  chosen with the whole period known (事后定大小), the volatility the basket really had, how each number is made and the
  count of baskets looked at. From the sixth basket on, that count also stands beside the answer.

**What it computes** (`alpha_research/portfolio/basket.py`, pure functions):

- **One rule, 风险平分,** and one switch, 算上相关性 (equal risk contribution), which appears from three strategies on: with two
  the two give the same sizes, and the page says so. 最分散 and 等本金 left the menu on 2026-12-24 (G293): with two strategies
  three of the four old choices gave the same answer to the last digit, 等本金 gave IDEA-070 93% of the risk only because its saved
  book is larger, and 最分散 looks for what moves least together without asking whether it earns. A kept basket or bookmark that
  names one of them opens with 风险平分 and is marked 旧办法 (`OLD`, `RENAMED`).
- **Only what was known** (`basket`). At each month end: each strategy's volatility from its own last 36 months (`WINDOW`),
  the correlations from all the months before, shrunk towards 0 as before (Ledoit-Wolf), then the factor that brings the
  forecast of the whole to 10%; held for the next month. A strategy's history before the common start is used for its size.
  No other window is tried. A strategy that held only cash for the whole window cannot be sized and is held at 0 that month,
  and the page says for how many months. Fewer than 48 common months: nothing is computed, and the page says why.
  事后定大小 (`hindsight`) is the same rule told the whole period, shown small beside the answer.
- **The basket, the pool and SPY at 10% volatility** (DX160, DX162) over the months that are sized: the common years of the
  ticked strategies and the pool after the first 36 months. Each book counts from the first day it holds something, as on its
  cover (`curves.held`, G277). The volatility the walk really had is reported (目标 10%，实际 x%). The table 每条占多少
  gives each strategy's multiple of its saved size; above 3 times, one plain line says so (要借钱放大到 x 倍; 要靠保证金放大到
  for a self-financing book, which needs margin, not a loan). The page no longer adds the multiples up.
- **Worth adding?** (`against_pool`, `beyond_pool`, `seen`) The newcomer's monthly returns are regressed on the pool's; the
  intercept, a year, is what it gives beyond the part that moves with the pool, with its Newey-West error. A t above 1.65 reads
  看得出有帮助, below -1.65 看得出有害, between 看不出来. Beside it the simple hurdle: a small position raises the pool's Sharpe
  only if the newcomer's Sharpe is above its correlation with the pool times the pool's Sharpe. Example: a pool at 0.4 and a
  correlation of 0.35 ask for 0.14. The second table of each newcomer stands four columns, the pool, 放一小份 (one part of it
  to nine of the pool), 放进去以后 (its share by the rule) and itself, and says both its share of the money and of the risk.
  These words describe what is seen; they are not a gate (通过 and the pool stay the owner's).
- **On paper and share by share.** Where the run has a saved replay (`stages/05b_native/native_returns_<book>.parquet`: whole
  shares, the next open, IBKR's commissions, slippage), the basket is worked out once more with every usable replay in place
  of its book, and **the worse of the two answers** for each newcomer and for the large Sharpe figure. A book without a replay
  says 没有回放; one with more than ten days missing, or one that hardly moves, is not used, and the page says so. What comes
  off a replay is the interest its idle money was credited, plus what the bill-rate bullet below takes off the saved book. The
  replay of a screen or a condition test is a diagnostic: it changes no verdict. A formal review is judged by its replay (D7),
  and what a review of today saves as its curve is that replay. The curves, the hurdle's chart columns and the correlations use
  the saved returns.
- **Correlations** by month: all months, SPY's worst tenth, and after the part that moves with SPY is taken out; by day too,
  for reference. In SPY's worst months the page counts first in how many of them both lost money.
- **A closer look** (`without`, `sharpe_gap_error`, `yearly`, `parts` with `deepest_falls`, `both_fell`). Without a
  strategy: the others sized by the same rule over the same days; a set that cannot be held says why. How sure a gap in
  Sharpe is: each month's return over its own book's volatility, one book's minus the other's, and the Newey-West error
  of the mean of that difference times sqrt(12); the page shows two of them (the same convention as 值不值得加). A fall runs from a high to the first
  day back at it, and each strategy's part of a day is weighed by the money held that day, so the parts add up to the
  fall exactly. A fall that began with the first day shown has no high in these days, and the table says so. A month counts only when the basket holds all of it and both SPY and IEF lost money over it.
- **Bad stretches** (`share_falls`, `seen_falls`, `held_by_class`, `held_over`, `all_fell`, `near_fear`, `recessions`,
  `money_weighted`). Every window holds the days after the close of its first date up to the close of its last. Weights
  are read the way the engine reads them (a row with nothing keeps the last target; an empty cell in a row is nothing held),
  and what was held through a day is the target of the close of the session before.
- **Days end at the close** (DX218, G314; accounting only, no trade moves). A screen trades at the open of the day
  after its decision and keeps its book from one open to the next; every page marks that book at each close instead
  (`portfolio/at_close.py`: the same trades at the same opens and the same costs, the holdings valued at the close; the
  growth over the run is the run's own, proven against its saved series). So a volatility is one thing everywhere, the
  days' standard deviation times the square root of 252, and the S&P 500 and 60/40 are read close to close. A book that
  cannot be marked is shown nowhere beside others and its cover says why; `home check` counts them and fails when a
  screen's book beside others is not the marked series (skipped, with a line saying so, without the ledger). The bars a
  book is marked with must be the run's own: `open x tr_index / close` has to give back the open-to-open return each run
  saved, fund by fund, or the book is refused (more than 0.05% of a fund's days off by 1 bp, or one day off by 10 bp;
  measured: real bars give it back exactly; a day that is right and still far goes into `at_close.LISTED` with its
  reason). Two more refusals, for every fund of the run, held or not: a day on which the run saved a return and the bars
  give none, and a day whose open or close lies outside that day's low and high (1e-6 of rounding; bars without a low
  and a high are refused; real bars have neither, 0 days). The second is what holds the closes. What it cannot see: a
  close that is wrong at the source and stays inside the day's range. A book a study booked again (`basket_faults.yaml`) is never read without the study's days
  (`corrected.NeedsCorrectedDays`). The marked series
  is cached in `data/at_close_cache` (`RESEARCH_AT_CLOSE_CACHE` moves it). The recorded numbers in a test's report stay
  as recorded, booked from open to open; the pages say so once, in their details (`at_close.SAID`). The second handbook
  (`strategies/saved_basket_v1`) is built from the same marked series.
- **All of the bill rate.** A screen recorded from screen rule set 4 on takes all of it itself (DTB3 / 252 a session), and
  nothing more comes off. A screen recorded before takes only 70% (DTB3 / 360; G6) off the books that owe it, which are all
  but the long-short one of a cross-sectional signal and the books of a futures run; reviews, conditions, M-020 and SPY give
  up all of it. The page takes the rest off such a screen, worked out from the run's own saved scores, so that all stand on
  one footing, and its Sharpe is therefore a little lower here than in its own report. When the saved scores do not give the
  saved book back, the result says so by name. Under screen rule set 3 the paper book also keeps a little of a fund whose
  target is zero (the no-trade band), and the page says so by name beside a replay; from set 4 on a zero is sold in full.
- **Days here, months in the study of the weightings.** The page 「组合和优化器」 (G281) mixes the same saved books, and the
  Sharpe ratios it compares are by months; this page counts days, as a card's cover does. The paragraph in the closed block
  says so, with the pool's ratio over the same years both ways (`sharpe_by_months`, full months only), and links to that page.
- Intervals and t by formula, nothing simulated or resampled (DX155, DX156). Nothing after 2025-09-30, no strategy run again
  or extended. The numbers of this page are its own description: no number here is a record of a trial.

**A run with a known fault** (`home/basket_faults.yaml`): `run` (`signal_id@spec_hash`) and `zh` (what is wrong, the words of
its reason); such a run is offered nowhere. `fixed` (a time with its offset) brings it back when the run is computed again
after that time (`stages_v<n>`). `corrected` (book → a committed CSV or CSV.gz with `date`, `net`, `exposure`) brings back a
curve that a study computed again: only those books, with no replay, the rest of the bill rate taken off the money held. Then
`note` stands on the strategy's line and `told` in its details, and the card's recorded verdict does not change. All files of
one run are read, or the run stays out. First use: IDEA-051 (its dollar index was read a few days early). Second:
IDEA-017 (2026-12-27, G302: the two credit funds share one score, and the saved best-one book bought neither). Every book of
the run that should stay on the page is named, also one the fault did not touch. The sentence on the card
(`home/strengths.py`) reads the corrected long-only book too. The card's cover (`home/curves.py`) draws the corrected `signal`
book when it differs from the saved one, and says so beside its numbers with the Sharpe ratio recorded then (G302).

**What moved on 2026-12-24 (G293).** Old: one size for each strategy, read from all the years at once, from 2005-09. New: sizes
month by month from what was known, so the first 36 months only set the first sizes and the walk starts in 2008-09; 事后定大小
is the same years with one size. Curves at 10% volatility, saved curves to 2025-03-25 as the page reads them; only baskets
with public data are listed. A figure in brackets is the whole-share replay.

| Basket (IDEA cards) | Old: per unit of risk, deepest fall | New: per unit of risk, deepest fall | New, sized once (事后定大小) |
|---|---|---|---|
| the pool member alone (M-010) | 0.52, −25.9% | 0.38, −27.7% | 0.46 |
| M-010 + 070 long only | 0.46 (0.38), −27.6% | 0.36 (0.29), −32.9% | 0.44 |
| M-010 + 070 long-short | 0.50 (0.38), −23.6% | 0.49 (0.37), −16.6% | 0.45 |
| 070 long only + 070 long-short | 0.30 (0.09), −39.7% | 0.36 (0.16), −21.3% | 0.30 |
| 070 long only alone | 0.22 (0.07), −34.4% | 0.21 (0.09), −33.0% | 0.26 |
| M-010 + 017 long only | 0.71, −17.5% | 0.59, −17.4% | 0.68 |
| M-010 + 070 long only + M-020 | 0.44 (0.40), −28.2% | 0.31 (0.27), −34.7% | 0.41 |
| M-010 + M-020 | 0.48, −27.3% | 0.32, −32.7% | 0.43 |
| M-010 + 070 long only + 086 + 051 long-short, 算上相关性 (from 2006-04, new from 2009-05) | 0.69 (0.61), −15.7% | 0.73 (0.66), −22.7% | 0.72 |

Why they differ, in two steps. From the old column to 事后定大小 is the years: the first three, mostly calm, are gone, so
the autumn of 2008 now falls at the very start of the walk. From 事后定大小 to the new column is the sizes: they now follow the
volatility that was known at each month end, instead of one size read from all the years. The row "M-010 + 017 long only"
was made with the book that stood empty when the two credit funds tied; it has not been made again since the correction of 2026-12-27. The last row has a third step: IDEA-051's curve is the corrected one now (its dollar index was read a few days early) and has no replay, so the bracket holds it on paper. With the old curve the new method would give 0.75 (0.67) and a deepest fall of −15.9%. The other two rules of the old menu (最分散, 等本金) are gone: kept baskets that name them are read by
风险平分 and marked 旧办法.

**存下的篮子.** 「存下这个篮子」 adds the basket, with the date and the numbers shown, to the owner's own list; a click on its name
opens it again. The list shows today's numbers, worked out again from the saved series each time (a dash where a strategy
has left the shelf), never the ones a line saved: older lines were measured another way, and the page says so. A line is
never rewritten. The list has the Sharpe on paper and the one by the replays side by side. It registers nothing and promotes
nothing: a candidate goes through the review, paper and live take the owner's word. The list is one file,
`data/strategy_baskets/baskets.jsonl` (`RESEARCH_BASKETS_FILE` puts it elsewhere), only ever appended to. Its own folder, or one
it has to create, carries a `.gitignore`, since a line can hold numbers of data whose licence is open; a folder that is there
already gets none, so name one outside the repository. The same file counts the different baskets that were looked at, each
tick line of the shelf (the pool with that book) included, and the page shows the count: the best of many looks good by luck, so the count goes into
the trial count of a card that is written from a basket. One strategy ticked by itself counts too, as the pool with that
strategy; of two strategies the two ways are one basket. Only the pool itself is not counted. The address holds the ticks, so a
bookmark opens the same basket.

Any number of baskets can be kept, none pushes another out, and the button says so (可以存很多个，互不顶掉): beside it stand
还没存 while the basket on screen is not on the list, and 已存 N 个, which jumps to the list. A kept line holds a mark of
each curve it was computed from (`curves`, a hash of the daily returns up to its last day). Where a strategy of it has
another curve now (a corrected one, or a new run), the list says 存的时候用的是旧曲线. A line the page before this one kept
has no marks; it says so where one of its strategies has a corrected curve now, since that page had none.

**Speed.** The chart library is a file of its own (`/assets/plotly-<version>.min.js`, kept by the browser for a year), and a
tick or the switch changes the results in place (`?part=1`) without reloading the page (the start date redraws the chart
in the browser), and 拆开看这个篮子 and 危机时期 are asked for by themselves (`?part=deep`, `?part=crisis`) when their folds are opened,
for the basket then ticked, and again at each tick while they are open. The server keeps each
read by its file's stamp, and after it fetches a new commit it builds this page once in the background, so the owner's first
visit is not the slow one (that build records no look). Without the script the
form still works: tick, then 算一下 (no chart).

**Taking a picture of it.** Pictures of `/basket` are taken from a server of one's own with `RESEARCH_BASKETS_FILE` set to a scratch file,
never from the live page: opening that one counts as a look of the owner's.

### 收益分布: the shape of every strategy's returns (G306, owner by voice, 2026-12-27)

`/returns`, and a folded block 收益分布 on the page of every card that has a saved daily series. Display only: no
strategy is run again, nothing is written, no gate or verdict hangs on a number here, nothing is simulated or resampled.
Every number is worked out when the page is served, so a new card appears by itself and no number of a strategy stands
in code. It is not in the friends' edition, which builds its own pages and has neither the address nor the block.

- **Which series.** The saved books the strategy basket offers (`basket.Desk.cards`: the run on each card's cover, 只买
  and 有买有卖 apart) and the base book. A card without one says nothing. Yardsticks: S&P 500 and 60/40 from the base
  book study's file (after costs, above cash, to 2025-09-30).
- **Definitions** are in `alpha_research/portfolio/return_shape.py`: each series times one number so that its daily
  volatility is 10% a year (`average a year`, t, the pictures); Newey-West standard error at
  `spanning.newey_west_lags` (a book near the line can change side with another lag); the red line at 1.645 standard
  errors, a two-sided 10% level, a drawing and not a rule. A mean left of the mirror line is titled 平均在亏, no
  stronger: with this many books about two lie there by luck.
- **The sentence on big losses** reads the deeper bars too: below -3% and below -4%, the days counted against the bell
  curve's. At either depth, at least twice the bell curve's days (taken as at least 1) and at least 3 days more make it
  say the big losses are far more frequent, and the deepest such depth is printed. (Below -2% the same "far more" is
  twice and 3 more.)
- **The basket page reads another Sharpe ratio off the same book**, and `/returns` says so near the top: `/basket`
  sets each book's size again every month from the 36 months before it, starts after those 36 months, and where a
  whole-share replay is saved reads the book that way too and keeps the lower of the two (`portfolio/basket.py`).
- **t after S&P 500** (`spanning.spanning_alpha`, the lake's SPY above cash, close to close, cut to the strategy's
  days): every book's day ends at the close (above), so one S&P 500 serves them all.
- **Days aside** are days with no position, from what the run saved (`shapes.holdings`: a screen's book built again from
  its saved scores by the screen's own functions, and used only when it gives the saved turnover back; a review's
  weights; a condition test's targets). Where a run saved nothing of it, a day with a return of 0 counts as aside, and
  the book's block says in one line that no daily positions were saved (and, where it has such days, that their count
  is not the exact one). `portfolio/held.py`, a second calculation that proves holdings against the saved series, was
  run beside it on 2026-12-27: on every book it can prove, the counts agree day by day, except for a book whose curve a study corrected, where
  `held.py` can only prove the uncorrected run and the page rightly reads the corrected days.
- **夏普 and correlations** (owner: they matter): above cash and after costs; with the old base book (M-010) on the days
  both have; correlations from calendar months, the same months both sides.
- **The page**, in this order, with links to each part at the top: what to look at, how many strategies would pass the
  line by luck alone and what t asks of the daily returns; one row a strategy against one red line, in the order of t,
  a card that passed marked 通过 (only on the book the basket page says can be held, `basket.Item.held`); Sharpe against the correlation with the old base book, with the line
  Sharpe = correlation x the base book's Sharpe (above it a small addition raises the mix's Sharpe), all dots on one
  stretch of days, chosen by `return_shape.common_window`, those without it named; small pictures; a table that sorts by
  any column in either direction (folded on a phone). Under each picture one sentence of how to read it, the rest folded.
  A click opens one strategy's pictures: days with the bell curve, the big losses, the two bell curves of the average,
  months. `?open=<key>` opens one directly, and `/topic/IDEA-NNN#shp` opens a card's block.
- **On a card's page** the pictures are asked for when the block is opened (`/returns?part=card&card=IDEA-NNN`), so the
  page itself is not slower.
- **Code and tests.** `home/shapes.py` (reading and drawing), one route in `server.py`, the `extra` block of
  `page.topic`; `tests/unit/test_home_returns.py` and `tests/unit/test_return_shape.py`. The server makes the books
  when it starts and when main moves.

### 细看: one strategy on the bad days (G309, owner by voice, 2026-12-27)

`/closeup` takes one strategy at a time (a button each) and answers: what did it hold, and what did it earn, in
recessions, when VIX was high, when shares fell, and in the months when shares, Treasuries and the dollar all fell.
Display only: saved daily series and holdings, no strategy run again, nothing written, nothing of it in the repository or
in the friends' edition.

- **Which strategies:** `home/closeup.yaml`, one line each: `key` (the book on the basket's desk), `card`, `simple`
  (`sixty_forty` where it may buy share funds and Treasuries, `equal_shares` otherwise). Add one only if it holds no
  exchange data.
- **On the page, in order:** the card's one result and the list's `note` (where the card's name and the saved book
  differ); for a long-only book, that the page reads that one and the card draws the other; what 简单组合 is where it is
  equal shares (every fund it may buy, back to equal each day); that everything below is in sample; one sentence with the
  answer; a line under it with the simple portfolio's own totals and the days outside the kinds that have a number;
  Sharpe, what is left a year after taking off what moves with the simple portfolio (the intercept, with its t; 每年反而少
  when it is negative) beside the plain difference at equal volatility, the two betas, the monthly correlations, the
  deepest fall, and two sentences on why the second cell has two numbers; the red-line picture of `/returns`; the window,
  what was multiplied and who pays costs; what the fund codes stand for; the four blocks. Every sentence is written by
  rule from the numbers.
- **Words by rule:** a total within half a point of zero is neither a gain nor a loss. Two totals under 3 points apart,
  read as they are printed, are 差不多, everywhere (`closeup.compare`): the answer, the count line of each block (好 a 次，
  差不多 b 次，差 c 次) and 说明什么. 说明什么 decides on the book's own total after costs: within half a point it names what
  lost and what made it back and credits neither; otherwise one class of fund is called the main one (主要) only where
  it is more than half of all that was gained, or lost. Funds of Treasury bills count as one in 变动最大的. A book that may
  hold more than 30 funds is told by class. A column with no number on any row is not drawn, and a kind of bad day that
  never happened in the record's years is said not to have happened. The two bases of 占本金 are written in the table
  heads: holdings as saved, earnings at 10% volatility. Costs: the strategy and the old base book pay them; 60/40, the
  S&P 500 and the equal shares do not.
- **The address:** `?s=` takes a book's key or a card's id; anything else is said to be unknown and the first of the
  list is shown. A list that cannot be read costs `/basket` one red line, not the fold it stands in. The kept page is
  made again when main, a curve, the list, a lake file it reads or the card's result moves.
- **The four rules** are `alpha_research/portfolio/bad_times.py` (the same ones `/basket`'s 危机时期 uses). Totals over a
  stretch, never a yearly rate; a stretch a record does not hold to its end is left out and said, never cut.
- **Holdings** appear only where `portfolio/held.py` gives the saved series back to 1e-9; otherwise the page says so and
  shows results only.
- **VIX** is read from the local lake when the page is served. No VIX value and no list of its dates goes into the
  repository, a test or a pull request; the share of days is said as a rounded tenth, with no count beside it.
- **Links** to it stand on the card page of each listed card and at the foot of 危机时期 on `/basket`.
- **Where it differs from `/returns`** (that page reads a strategy only on the days the old base book also has, and
  another S&P 500 series) the page says both numbers and why.
- **Code and tests:** `home/closeup.py`, one route in `server.py`; `tests/unit/test_closeup.py`.

### Mounting it in the IBKR Analytics app

The page is one fragment that can sit inside another page. Every class starts with `rh-` (`page.scope` adds it), the
CSS is scoped under `.rh`, and the script touches only `#rh…` ids. `/embed` serves the same page without its title, for
a frame in a Dash tab.

The IBKR Analytics app has that tab (G214): **研究**, the last tab of `dashboard/frontend/app.py`, frames
`RESEARCH_HOME_URL` (an environment variable, as `API_BASE_URL` is; default `http://localhost:8765/embed`, the port
`make home` serves). Before it draws the frame, it opens a connection to that host and port, which loads no page. When
nothing answers, the tab says 研究主页没有在运行 and gives the one command, `make home`, instead of an empty frame. The
tab is not rebuilt by the app's refresh timer, so the frame keeps its own tab and scroll. The dashboard imports nothing
from the research code for it (`dashboard/frontend/components/research_tab.py`).

## What is live and what is not

Each request reads the sources again. Nothing is built beforehand.

| source | used for | as fresh as |
|---|---|---|
| git objects of `origin/main` (cards, EDAs, specs, pre-checks, themes, tracker, charter, merged PRs) | pipeline, PR chart, threads, principles | the last `git fetch`; the server fetches every 10 minutes |
| `signal_ledger` and `strategy_pool`, opened read-only | trials, looks, the pool | now |
| `signal_ledger` and `experiment_ledger` (read-only), with the files each run saved under `data/signal_runs/` and `data/backtest_runs/` | the strategy cards' covers and the topic page's curve | when the ledger or `main` moves |
| the same files, with SPY's and the Treasury bill's saved prices, cut at 2025-09-30 | the strategy basket | a screen's book, SPY and the bill rate: when the file changes; the book of a review, a condition test or a late run: when the ledger or `main` moves |
| exploration pages (in `main`, or only in the reports folder) and the studies' notebooks | the covers of cards without a run | a file is read again when its content changes |
| `gh pr list --state merged` (read, never written) | the merged PRs that have no merge commit of their own on `main` (they came in through another PR) | the last read; the server reads it every 10 minutes (the list without files, then once the files of the PRs `main` does not show), and says so when `gh` is missing or signed out |
| the lead's `queue.json`, `topic_notes.json`, `plan/current.json` | team, waiting on the owner, discussions, the weekly trial cap | when the lead last wrote them |

The page reads commits, not the working tree, because the main checkout can be weeks behind and hold someone's
uncommitted files. The last table of the page says which version of each source it read.

## How a card is placed

`alpha_research/research_pack/home/pipeline.py` holds the rules. The stage is the furthest one with a record: idea, EDA,
pre-check, screen, adversarial review, formal review, pool. The list comes from the newest decision:

| list | holds |
|---|---|
| in progress | a running goal names the card, or an EDA, spec or go from the last 14 days still leads somewhere; a card the lead narrowed needs a running goal or a spec that waits for its run |
| queued | testable, nobody has started |
| done | trial failed, closed, refused by the review, or closed at triage (also when the triage line's first bold words say something else) |
| held | waits for data, an instrument or a decision, or is open and has not moved for 14 days |
| method cards | used inside other work, never tested alone |

**The lead's decision** is read from three places, in this order, and the card's latest EDA takes the first that has one:
the `Lead decision:` field of its `eda.md` (often left at "pending"), a dated statement on the card that starts with a
decision word and is not older than the EDA (`2026-12-02 (lead): closed at triage …`, `Lead, 2026-12-19: not run …`), and
the `lead` column of the card table in the close memo of a closed theme. Two EDAs of one card are ordered by their
conclusion date, then by the commit that added their `eda.md`, never by folder name. A run that only the card records
as a trial (a study-folder holdout: `a trial: FAIL` on the card's `*holdout:*` line) is shown with the card and counted in
the weekly trial tables with a note; it does not close the card by itself.

**A closed card that is reopened** gets a dated line on the card, `*reopened:* 2026-12-22 (research lead, G244): why`. From
then on the page shows 「重新打开，还没检验」 with that reason (or its spec, once one is written) and no longer the old close,
until something newer closes the card: an EDA's conclusion, the lead's dated `closed`, or a failed run. On the same day the
close stands. Change the card's entry in `card_reasons_zh.yaml` with it.

**The pass-chance line is abolished (DX165, 2026-12-21).** A reason that quotes a pass or detection chance and its line is
marked as history ("以前还因为“事前通过率”停过，那条规则已在 12 月 21 日取消"), and the card's current state is the one its other
records give. A parenthesis that only carries the number is dropped. The text cannot tell a card stopped by the chance
from one that failed on the evidence and only mentions it, so a card marks itself in `card_reasons_zh.yaml`
(`rule: mentions` and a written `why`); the page then says "提到的事前通过率已经作废" and drops the mark when the English
record changes. `home check` validates the keys.

**Runs entered late.** A run that counted as a trial or a look and has no ledger row is entered afterwards by
`python -m alpha_research.signals ledger-late` (G200). The page reads those rows from both ledgers (`signal_ledger` for a
look, `experiment_ledger` with `recorded_late = 1` for a book trial; other `experiment_ledger` rows are not read) and dates
each by `ran_at`, the day the run was made, not by `created_at`, the day it was written. A late book trial counts as one
trial; a run a card also records (IDEA-095's holdout) is counted once. A database without the late columns still reads.

Every held or done card shows its reason. The reason is quoted from a record, to the end of its paragraph, and a closed card
quotes the newest close: a dated `*closed:*` line on the card wins over an older EDA. An open card that still lacks an input
(its last `blocked by:` line, unless that line says none or names a gate) has a fold under the reason with that line; a
closed card has none. `card_reasons_zh.yaml` holds a Chinese line
for it with the fingerprint of the record it sums up. When the record changes, the page drops the Chinese line and shows
the record. The pre-commit check (`home check --reports`) refuses a commit that leaves a stopped, narrowed or open card without a
Chinese line, or with one that sums up an older record, and prints the fingerprint to set (G265). Reasons read from the shared
database are left out, so a screen recorded by another branch does not stop this one.

The research-or-process split of merged PRs is in `home/effort.py`: first the title, then the files touched. The page
prints the rule and lists what it could not classify. It counts PRs, not hours. Two shares of "research" stand side by
side: the broad one (title and files point to research) and the strict one (the PR writes a new card, or adds or changes
an EDA, a screen spec or report, a pool manifest or an adversarial-review proposal; checks, charters, re-renders and lead
boxes never count). The page prints both rules and lists what the strict share leaves out.

### When something cannot be read (2026-12-23)

One broken file never takes the page down.

- **A YAML file with a slip** (`study.yaml`, `signal.yaml`, `condition.yaml`, a pool manifest, `theme.yaml`, `findings.yaml`,
  the lineage registry, `card_reports.yaml`, `report_names.yaml`, the Chinese files) reads as empty. Its card says in red what
  could not be read, 来源 lists the file with the line and what the page lacks without it, and every other card stays.
  `pipeline.read_yaml` is the one reader.
- **A card whose record breaks its placing** stands under 停着 with 记录读不出来. A tile, a table or a pane that cannot be
  drawn is one red line; the log has the full error.
- **The ledger.** While it cannot be read, a red line stands on top of every tab that counts, the counts read “—”, and no
  card is called untested.
- **A saved run.** One odd file costs its own card the curve. A run recorded within the last day whose files are not all
  there yet says 曲线文件还没写好，稍后自动再读 and is read again on the next view.
- **A page with a chart that cannot be read** (cut off while it was written) is named in 来源, also when a notebook's figure
  took its place.

### The findings library (G247, owner decision DX179)

*2026-12-22.* `/findings` (link 「发现」 in the top bar of the home page and of every card page) lists every finding of every
concluded exploration: one sentence each, filters by product, driver, when, evidence and use, each linking to its card and to
the study's exploration page (`..._数据探索.html`, else `eda.md` on GitHub), with the small mark of that page's kind.
Since G272 step 4 the filters are one row of drop-down boxes that stays on screen; the findings are grouped by use with a
count per group (N / M 条 while filtering), three shown per group and the rest folded; the group without a use is folded. A card's own page has the block 「这张卡的发现」 with its findings.
A finding tagged 可单独成策略 whose card has since ended without a pass is shown as 卡已结束，没做成策略
(`findings_view.as_shown`), so that no ended card looks like a strategy still to be had; its `findings.yaml` keeps its word.
The findings are the `findings.yaml` files of the study folders, read from `origin/main` like every other file; the view is
`alpha_research/research_pack/home/findings_view.py` and `page.py` only calls it for the link and the card's list. The
file format and its check are `knowledge/shared/findings.py` (`python -m knowledge.shared.findings check|list`); the rule
that a concluded exploration dated 2026-12-23 or later needs one is in `study_registry check`. The 41 explorations
concluded by 2026-12-22 were filled in once, from their conclusions, chain tables and failure reviews, with numbers copied
and nothing recomputed.

**Market explorations (G259, 2026-12-22).** An exploration of a whole market belongs to no card, so no card page leads to it.
The page lists them itself, in a fold above the strategy cards and in the block 「整个市场的探索」 at the top of `/findings`:
every `日期_短名_数据探索.html` without a card number under `knowledge/studies/`, then those that exist only in the owner's reports
folder, marked 「只在这台电脑上」 (a page with exchange numbers is never committed). The file name is all that puts a page there.
The study of such a page names it in its `findings.yaml` (`page: <file name>`), so its findings open the page; it also keeps a
short `README.md` with what may be public (`report: README.md` in `study.yaml`).

**A card's page kept on this computer (G244, 2026-12-22).** `card_reports.yaml` may name such a page by its file name when a
study of the card names the same file in its `findings.yaml` (`page:`); the card then opens it from the owner's reports
folder, marked 「只在这台电脑上」, and lists the committed page as related. Where the file is not in the folder, the card shows
the committed page.

### 研报探索: notes on research reports (G298)

*2026-12-24, owner by voice.* A column of the live page, right after 发现 (top bar of the home page, the card pages,
`/findings` and `/basket`). It keeps two things from research reports, ways of working (做法) and ideas (想法), with one
note for each report read in full. The reports are licensed, so this column is the one part of the home page whose words
are **not** in the repository.

**Code.** `alpha_research/research_pack/home/reading.py` reads the files and makes the page; `server.py` only routes to
it, `cli.py` adds the command and `page.py` only adds the menu entry.

**The files.** All under `data/research_feed/private/reading/` of the main checkout (git-ignored, read at every page load,
never built, committed or exported). Without that folder there is no menu entry and `/reading` answers 404.

| file | holds |
|---|---|
| `reports/R-NNNN.yaml` | one report read in full. `id` (the file's name), `library`, `file`, `text` (both relative to `data/research_feed/private/`, or empty), `title`, `house`, `date`, `read`, `pages`, `kind` (系统策略, 方法, 市场机制, 市场观点), `topic` (one or two), `title_zh`, `asks`, `how` and `found` (lists of `zh`, `p`), `trust` (`zh`, `good`), `use` (`zh`, `lesson`, `idea`), `verdict` (有做法, 有想法, 两样都有, 没有可用的), `why` |
| `lessons.yaml` | the ways of working: `id`, `topic`, `zh`, `they`, `why`, `ours`, `where` (repository files looked at), `next` (不用改, 值得试, 已经在改, 要你定), `next_zh`, `doubts`, `seen` (report ids) |
| `ideas.yaml` | the ideas: `id`, `zh`, `who_pays`, `stops`, `state` (草稿, 检查中, 已成卡, 不做), `card` (`IDEA-NNN` or empty), `why`, `seen` |
| `skipped.yaml` | library id to `zh` (why a report was looked at and not read in full), `by`, `on` |

The topics are 趋势, 持有收益, 波动率, 跨资产, 组合和仓位, 检验方法, 资金流和日历, 宏观, 机器学习, 成本和执行, 市场机制 and 股票选择. The
words are fixed in `home/reading.py` (`NOTE`, `LESSON`, `IDEA`). The daily feed's machine notes
(`data/research_feed/private/ideas/`) are listed beside the notes as 机器初读, title and date only, without a verdict.

**The page.** The head says what the column is and how it differs from 数据探索. 学到的做法: one row per lesson with its sentence
and its next step; it opens to 他们怎么做, 为什么有道理 and 我们现在怎么做 side by side (stacked on a phone) and the reports it came
from; 要你定 first and open from the start, then 值得试. 留下的想法: state, who pays, when it stops, card and reports, in the order
of the file (the most promising first); those with the state 不做 are folded. 每份研报: newest read first; filters by topic,
只看有用的 and 包括机器初读; a row opens to the note, 打开原文, and a page number that opens the original at that page (so `p` is the
page of the PDF file, not the printed one). It carries no chart and no number of ours: what a note says is the report's claim.

**What must never leave the computer:** every word of a report and of these notes. No title, house name, sentence, number
or picture of a report goes into the repository (code, tests, guide, commit message), Notion, an e-mail or a web search.
The menu entry is offered only while the live server makes a page, so the static copy (`home build`) and the friends'
edition hold neither the page nor a link to it. `/reading/file/<path>` serves a file only when it is a PDF, lies inside
`data/research_feed/private/` and a note names it; anything else is 404. Tests use made-up notes only
(`tests/unit/test_home_reading.py`).

**A broken note never takes the page down.** A file or an entry that is not in the form (a missing field, an unknown
word, a file that cannot be parsed) is left out and named in one line at the top of the page.

```bash
python -m alpha_research.research_pack home reading --check
```

It prints the counts, every broken note, and every lesson whose `where` names a file the checkout no longer has, with ids
and field names only, never the words of a note. Exit 0: nothing wrong; 1: a broken note or a gone file; 2: there is no
folder to check. Without `--check` it prints the same and exits 0 (2 without the folder). It is a local command: CI has no
notes to check.

## Files to keep up

| when | do |
|---|---|
| a card is added | add its Chinese line to `alpha_research/research/cards_zh.yaml` with `of:` set by `home stamp IDEA-NNN` (without one the page shows the slug) |
| a new exploration concludes in English | write `eda_zh.md` beside `eda.md`, then `home pages --convert` |
| an `eda.md` changes | read its `eda_zh.md` again, set the `of:` line to the hash the check prints, then `home pages --convert` |
| a dated line `Note, YYYY-MM-DD: …` is added to a screen's `report.md` | give it its Chinese words in `NOTES` of `home/zh_front.py`, then `home pages --convert` (a unit test names a missing one) |
| a screen brings a new signal, gate, book or picture | give it its Chinese words in `home/zh_front.py`, then `home pages --convert` |
| a formal review was recorded | give its run an entry in the lineage registry, then `research_pack build <manifest> --run <run>` (or `home pages --convert`): it makes the page the card opens |
| a card's statement (its slug) changes | translate it again in `cards_zh.yaml`, then `home stamp IDEA-NNN`; until then the page shows the slug and `home check` fails |
| a saved page's name does not end in a kind (`_回测.html`) | add a fragment of its path to `alpha_research/research/page_kinds.yaml`, else its band is grey 「没写种类」 |
| a card stops or its reason changes | add or update its entry in `card_reasons_zh.yaml` (`home check --reports` refuses the commit without it) |
| the team works from another base book | change `BASE` in `home/basket.py`; the owner says which |
| a mistake is found that changed a number, a comparison or a conclusion | update its kind in `alpha_research/research/lessons.yaml` (`last_seen`, the example; a new kind only when none fits), then the two steps under "The record of mistakes" below |
| a line of `METHODOLOGY.md` changes | translate it in `methodology_zh.yaml`, then `python -m alpha_research.research_pack home stamp <ID>` |

`python -m alpha_research.research_pack home check` fails when a charter id has no Chinese entry, when the English
changed after its translation, when a card statement changed after its Chinese line was written, or when a line names a
card that does not exist. A unit test runs the same check in CI. `METHODOLOGY.md` is the authority.

**Merge order.** Two open PRs edit `METHODOLOGY.md`: #376 (GL-10, GL-13, SP-1) and #368 (GL-18). Whichever of them merges,
`home check` fails on the lines it changed until they are translated again and stamped, so the PR that merges second must
bring the new Chinese with it, or the unit suite on `main` goes red.

### The record of mistakes (G280, 2026-12-23)

`alpha_research/research/lessons.yaml` holds one entry per kind of mistake (at most 20), what was learned about markets and
how to work because of it. `python -m knowledge.shared.lessons check` refuses a wrong date, a repeated id, a text over its
limit, an example that is no card or study, and a guard whose file or command does not exist. The page the owner reads is
built from it and from the check of every experiment: `python knowledge/studies/2026-12-23_audit_all_experiments/build_page.py`.
How each kind is stopped from now on is the owner's page 防错方案, built by `build_prevention_page.py` in the same
folder (`docs/guides/mistake_guards.md`). What is corrected goes into `fixes.yaml` in that folder, one line per finding id. `tests/unit/test_lessons.py` fails when
the page is older than its files. The check is not in pre-commit yet.

## Charters and reading lines

The 原则 section shows both charters. The research charter (`METHODOLOGY.md`) is in Chinese from `methodology_zh.yaml`. The
reporting charter (`alpha_research/research/REPORTING.md`) is shown as written, in English, with its status line in
Chinese (草稿 while it is a draft); until the file is on `main` the page does not mention it. A Chinese version of it needs its own
file and check, and is not built yet.

Under every chart, table, board and card grid stand two lines (reporting charter OP-8): 怎么看 (how to read it) and 说明什么
(what it says, with the numbers of that moment). 怎么看 is left out where the table just above has the same columns. A drawn element other than a table carries `data-drawn`;
`tests/unit/test_research_home.py` counts the lines against the tables and those elements, so a new one without its two
lines fails CI.

## The lead's two files

They live in `~/.claude/research-lead/team/` (`RESEARCH_LEAD_DIR` moves the parent), outside the repo. The schema is
`home/bridge.py`. A file that does not match it is reported on the page with the reason and is not half-read. No account
data and nothing personal goes in either.

```bash
H="python -m alpha_research.research_pack home"
$H queue G191 --who spare-1 --status running --kind tooling --line "研究主页" --pr 373 --card IDEA-105
$H ask DX-170 --title "买个股数据" --question "..." --default "五小时后按建议做" --reply "同意" --rank 1 --link https://...
$H ask DX-170 --drop                     # answered
$H note IDEA-105 --who 主管 --text "..."  # append one discussion note to the card's thread
$H check-bridge
```

```json
{"schema_version": 1, "updated_at": "2026-12-21T09:00:00+08:00",
 "goals": [{"id": "G191", "who": "spare-1", "status": "running", "line": "研究主页", "kind": "tooling", "pr": 373, "cards": []}],
 "waiting_on_owner": [{"id": "DX-170", "question": "...", "since": "2026-12-21", "default": "...", "reply": "同意", "rank": 1, "link": "https://..."}]}
```

`title` (optional, a few Chinese words) stands over the question. `reply` (optional) is the answer the lead recommends, in words the owner can say back; the page highlights it. `rank` (optional)
orders the questions, 1 first; unranked ones follow, the longest waiting first.

`status` is `running`, `queued`, `review`, `blocked` or `done`; `kind` is `research`, `process`, `data` or `tooling`.

In a thread, a filled dot marks what a system left behind (ledger row, pre-check, merged PR) and a hollow dot what a person
or an agent wrote (an EDA's conclusion, a tracker entry, a discussion note). Chat and Notion are not scraped, so a
discussion shows only once someone writes a note.

## Safety

The server listens on 127.0.0.1 and answers only requests addressed to localhost. Of `data/` it serves
`research_browser/`, `backtest_runs/` and `signal_runs/`, and of `research_feed/private/` only a PDF that a 研报探索 note
names (above). The earlier `python -m http.server --directory data` served
the whole folder, the account reports included.

**One write route (G278).** A POST to `/basket/look`, `/basket/keep` or `/basket/drop` appends at most two lines to the strategy basket's
file (keeping a basket counts as a look too; a repeat adds none); it is the first thing that a page can make the server write. It is taken only from a page of this server: the `Origin` must be the server's own
address and the header `X-Research-Home: basket` must be there, which another site cannot send without asking first, and that
question gets no answer. The body is JSON of at most 2 KB with exactly two entries, the strategies and the weighting; for
a look and for keeping, each strategy must be on the shelf. The numbers written are worked out by the server, never taken from the page. No shell, no other
file but that folder's own `.gitignore`, no change to `strategy_pool` or the ledgers. The page records a look when it is opened, so `/basket` tells the browser not to
show it inside another site's frame (`frame-ancestors`: this computer only).

## Static copy

`python -m alpha_research.research_pack home build [--out FILE]` writes one self-contained file, by default
`研究主页.html` in the reports folder. It does not update, and its links to threads need the server.

## Friends' edition (G283)

A static copy the owner may show to friends: strategy cards, their exploration and backtest pages, the findings and the
principles. Owner by voice, 2026-12-23. **The command uploads nothing and creates nothing online**, and nothing leaves
this computer before the owner has seen the folder and said yes.

```bash
python -m alpha_research.research_pack home export <folder>          # <folder>: empty, or not there yet
python -m alpha_research.research_pack home export <folder> --ref HEAD   # default ref: origin/main
```

It writes `index.html` (tabs 策略卡片, 发现库, 原则), `card/IDEA-NNN.html`, `reports/<page>.html`, `robots.txt`
(`Disallow: /`), `_headers` (Cloudflare Pages: `X-Robots-Tag: noindex`, `nosniff`, `Referrer-Policy: same-origin`) and
`made.json` (commit, time, pages, cards in, cards out with the reason). Every link is relative, so the folder works from
any address and from disk. It never writes into a folder that holds something and never deletes. Exit 1: the check found
something; the files are then not to be shown.

**What goes in** is an allow-list (`home/friends.py`, `select`): the cards that are not method cards and are not left out
below; the exploration and backtest page of each, only when committed on the ref (a page kept only in the reports folder
never goes in); the market explorations; the findings of the studies that go in; the principles P1 to P10.

**What stays out**

- The pages and findings of a study that reads the EIA's energy futures (`HELD`), until it is decided whether those
  numbers may be passed on. The card stays; `made.json` lists the pages under `pages_held`.
- 研报探索 (G298): the page, its link and every word of its notes. The export has its own header and reads nothing of
  `data/research_feed/`.
- Everything that waits for the owner, the team, the queue, effort, themes, threads, pull requests, sources,
  intermediate files, JupyterLab, notebooks and repository links.
- A study that names a Databento, CME, Cboe or ICE dataset in its `study.yaml` (the dataset slug decides, not the
  words), and the studies listed in `ALSO_OUT` that say there that they read such data. A run whose spec reads futures
  chains. A card whose run is out, whose curve comes from such a study, or whose every own study is out (a card with no
  study of its own: every study that lists it). A fixed list, `ALWAYS_OUT`.
- A page that draws VIX, VIX3M or VVIX day by day (`VIX_PAGES`, and captions that say so), and a page where a word for
  the owner is left after the trimming below (for example in a chart's own text). The command prints each as `refused`.
- In a card's Chinese reason, the sentences that address the owner or point at this computer. Card text quoted in
  English (原文) is not shown.

**Trimmed in the copy only** (`home/friends_trim.py` and `home/friends_edits.yaml`; the repository's pages are never
changed):

- A sentence that addresses or quotes the owner is dropped, not the page; where a bracket or a phrase holds the words,
  only that goes.
- The words that say who did or decides something go, in Chinese and English: 研究主管, 主管, 研究员, 负责人, "the lead",
  "Lead decision", "(lead, <day>)". A decision stays, as 决定 / Decision with its day; 主管在复核 becomes 还没定.
- A sign-off goes (所有者 <day> 签收, 已签收); the fact about the data stays.
- Working labels (goal, decision, pull request and process numbers) go where they stand in brackets, after a comma or
  in a chart line's name; the lead box's closing line, HTML comments and the Reproduce sections go.
- The lead's box on a report page (`id="lead-note"`) is dropped whole on every page, with the half sentence that points
  at it; the page's own conclusion stays.
- The broker is not named ("券商分级佣金", "tiered broker commission"); the capital of the first live replay is said
  without its amount (a backtest's design amount stays as an assumption); our own book is "分散组合".
- Repeated patterns are rules in the code. A single sentence, a table row or a chart panel is an entry of
  `friends_edits.yaml` under the page's file name. **An entry that is no longer found fails the export**: the page
  changed, so somebody reads it again and updates the entry. A panel entry (`{figure: VIX}`) takes one trace and its
  panel out of a Plotly chart (values of the volatility index by date are never shown).

Every dropped or changed piece is written to `<folder>.cuts.txt`, beside the folder and not in it. Read it before the
upload. The command refuses a folder whose cuts file is already there.

A finding that names a card left out for its data is dropped, and so is a principle's 案例 when it is taken from a card
that is not there or from a futures history; the principle and its reason stay. plotly's library is written once, as
`assets/plotly.min.js`; only that file, byte for byte the installed library, is excused from the `token` and e-mail
rules (its own source holds both). Older report pages still load MathJax from `cdn.jsdelivr.net`, as they did before.

**The check** reads every written file again and fails on: a local path, `localhost` or a local port, `token`,
`api_key`, an e-mail address, JupyterLab, a repository link, a link to a card that is left out, a link that leads
nowhere in the folder, a file over 25 MiB, more than 20,000 files. In what a reader can see (text, tooltips, chart
text; not class names or packed bytes) it also fails on: words that address the owner, 所有者, 主人, 签收, 负责人, 主管,
研究员, "owner", "the lead", "Lead decision", "researcher", goal / DX / UP / PP numbers and pull request numbers (G10 and
G20 are country groups), `Databento`, `CME`, `Cboe`, and a chart trace named VIX. A harmless hit goes into `ALLOWED`
(empty today), one entry with the words around it and why; no rule is ever switched off.

`404.html` is one line and a link to the start page: without it Cloudflare Pages answers every unknown address with
`index.html`.

**Going online** (`home/friends_publish.py`; owner by voice, 2026-12-23: a script keeps it up to date, first upload only
after their yes):

```bash
python -m alpha_research.research_pack home publish --dry-run   # export, check, look at the login page; uploads nothing
python -m alpha_research.research_pack home publish --release   # once, after the owner has seen it and said yes
python -m alpha_research.research_pack home publish             # after every merge that went live
```

One round exports `origin/main` into a fresh folder, runs the check above, and compares the files with what is online:
nothing new, nothing uploaded. Before an upload it asks the main address from outside, without a login: every answer
must send the visitor to the Cloudflare login page. Then a page with nothing on it goes to a trial address and is asked
the same way, so that no page of ours is ever the first thing behind an untested door. After the upload the main address
and the upload's own address are asked again; if one hands out a page, the empty page replaces the main address at once
and the command says which upload has to be removed by hand. A refusal keeps the old version online, prints why and ends
with exit code 1. Until `--release` was given once the command only says "not released yet".

The project name, the address, the path of the upload tool, the release mark, the log and the last two exported folders
are kept outside the repo in `~/.claude/research-lead/cloudflare/` (`friends.json`, `friends_state.json`,
`friends_publish.log`, `sites/`). The token and the account number are read from `.env` of the main checkout, go to the
upload tool's environment only and are never printed. Who may read the site is decided in Cloudflare (Zero Trust →
Access → Applications), by the owner; friends' e-mail addresses are never written into this repo.

**When a page or a card is added:** nothing to do; the next export takes it, and the check reads it. When a study reads
licensed data without naming it as a dataset, add it to `ALSO_OUT`.
