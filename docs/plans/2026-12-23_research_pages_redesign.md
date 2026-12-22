# One look, one path, and page kinds you can tell apart (G272)

<!-- 2026-12-23: written by researcher session page-design (lead goal G272). A plan: nothing on the live site and nothing in a page builder has changed. -->

**What I recommend.** One light look for everything the owner reads, dark only inside `/embed`. Every page opens with a
band that says which of seven kinds it is. 数据探索 is a light band full of dots, 回测 a solid dark band with one line.
Seven steps. The first puts the band on all 136 old pages while they are served, without touching a file, and is the only
one I would start before Saturday 2026-12-26 19:00.

- Page for the owner, in Chinese, with pictures and a sample to click through:
  [`2026-12-23_研究页面重做_方案.html`](2026-12-23_research_pages_redesign/2026-12-23_研究页面重做_方案.html)
- Beside it, the code the steps start from: `look.py` (colours, type, band, shell), `layer.py` (what the server adds to
  an old page), `page_kinds.yaml` (the 46 pages whose name does not say their kind), `samples.py` (the four sample pages),
  `build_page.py` (the owner's page and its pictures), `measure.py` (the first five rows of the table in section 10).
- Written in the order of the lead's brief, section 3. The steps are in section 11, open choices in section 12.

## 1. The look

**One idea carries it: dots and a line.** An exploration looks at many points; a backtest follows one line. The mark
stands on the band, on the door that leads to the page, in every list and on the browser tab, always beside the word.
Everything around it stays quiet: white paper, thin rules, no shadows, no rounded cards, no gradients.

**Colours.** Six for the page, three signals. Kind colours are in section 2.

| Name | Light | Its one job | Dark, for `/embed` |
|---|---|---|---|
| paper | `#ffffff` | ground of every page and every chart | `#12161d` |
| wash | `#f2f4f7` | the lead's box, table heads | `#1b212b` |
| ink | `#18202c` | text, key numbers | `#e6eaf0` |
| soft | `#566173` | dates, notes, the comparison in a table | `#9aa6b6` |
| rule | `#d5dbe4` | lines between things | `#2e3745` |
| link | `#1553a8` | what can be clicked | `#7db4ff` |
| you | `#8f4a00` on `#ffefcc` | only what waits on the owner | `#ffc46b` on `#3a2c10` |
| pass | `#17703f` | only the word of a passed gate | `#6fce97` |
| fail | `#ad2f27` | only the word of a failed gate | `#ff938a` |

Every other status is plain words. Today amber, blue, green, purple and red all mean a status and the reader has to learn
which. Contrast: text on every ground is 5.7 to 16.4 to 1, the marks at least 3.6 to 1.

**Type.** The system font with PingFang SC for all text. Key numbers in DIN Alternate, which macOS and iOS already have:
narrow figures that stand apart from the text without being huge. Sizes: page title 28 (23 on a phone), section 21, small
section 17, body 16 on 1.75, tables and interface 14 to 15, notes 13, key numbers 26 to 30, the kind word 32.

**Space and width.** Text runs 40 to 44 characters wide (about 700 px), charts and tables up to 1,080 px. Left aligned
throughout; numbers right aligned in tables. Below 760 px everything is one column.

**Boxes and tables.** One box only, the lead's, on the wash. A table has a washed head and a thin rule under each row.
Something folded says in words what opens.

**Charts.** Colours of `knowledge/shared/eda/explore_nb.py` in their order: `#257de0 #f47230 #00b894 #f2a600 #ee7fac
#008a17 #6a4ce2 #ec4647`. One scale per chart, a series keeps its colour through the page, `"PingFang SC"` in the
figure too, one copy of plotly in the file. The caption says what the chart shows, then 怎么看 and 说明什么. In `book_chart`
two things change place. The controls go under the picture: today they push the curve off the first screen. The names of the
curves stand beside the line ends (above the chart on a phone): today they stand 650 px lower, under the holdings.

**Light or dark: light.** 136 saved pages hold charts drawn on white. In a dark page they stay white boxes, and
recolouring them would touch saved results. The reports are long Chinese text, which reads better dark on light. And
today's step from the dark home page to a white report is what makes it feel like two sites. The dark set exists only
because `/embed` sits in the dark IBKR Analytics app. The owner's page shows both.

**What the second pass changed.** The first draft read like any dashboard. Changed:

| First draft | Now | Why |
|---|---|---|
| tiles with a big number and a small label | a number at the start of a sentence; for a backtest a two-row table, the book above its comparison | a number without its comparison says nothing here |
| rounded cards with a soft shadow | flat bands and doors whose ground carries the kind | the shape should tell something |
| a coloured pill per kind | dots, a line, a bar, with light or solid ground | works in grey and for a colour-blind reader |
| small capitals over headings, arrows, middle dots | gone | they said nothing |
| one accent colour everywhere | amber only for "you decide" | the eye should go there first |
| numbers beside the chart on both kinds | beside it on 数据探索, above it at full width on 回测 | the three-panel growth chart was squeezed to 430 px with an empty column next to it |
| a floating 目录 button on the phone | part of the page there, floating only on a desk | it covered words |

**Wireframes.**

```text
home, 1280                                    a card, 1280
+------------------------------------------+  +------------------------------------------+
| 研究主页 [find a card]  今天 卡片 发现 团队 规则 |  | 研究主页 [find a card]                    |
+--------------------------+---------------+  +------------------------------------------+
| 等你决定 (amber)          | 新到的页       |  | name; the verdict, once, one sentence    |
|  question                |  :·: 数据探索   |  | +----------------+ +-------------------+ |
|  [复制“签收”] 看材料       |  /\/ 回测      |  | | 数据探索  .:·:. | | 回测      __/\/  | |
|  question ...            |  ...          |  | | its conclusion | | its conclusion   | |
+--------------------------+---------------+  | +----------------+ +-------------------+ |
| 正在推进  card | where it is | [door][door] |  | other pages; where it comes from; history|
+------------------------------------------+  +------------------------------------------+

数据探索, 1280                                 回测, 1280
+------------------------------------------+  +##########################################+
| band, light: kind, is / is not   .:·:·.  |  |# band, solid: kind, is / is not   _/\_/ #|
+------------------------------------------+  +##########################################+
| title                                    |  | title                                    |
| [the lead's box, first paragraph open]   |  | [the lead's box, first paragraph open]   |
| the answer, one or two sentences         |  | the answer, one or two sentences         |
| 9 组    what it means   |  first chart    |  |            max drawdown   2008   Calmar  |
| 6 个月  what it means   |  dots           |  | the book      -37.3%    -22.3%   0.121   |
| 60%    what it means   |  怎么看 说明什么  |  | comparison    -41.1%    -18.6%   0.112   |
| -22.8% what it means   |                 |  | growth, drawdown, holdings at full width |
+------------------------------------------+  +------------------------------------------+
```

On a phone each of these is one column in the same order; the lead's box is one line that opens.

## 2. The kinds

Seven, closed. **A solid ground means a trading rule was tested**, a light one means it was not. That is the difference the
owner asked for, and it holds without colour.

| Kind | Mark | Band | It is | It is not | Pages |
|---|---|---|---|---|---|
| 数据探索 | many dots | light, teal | 看数据本身长什么样，想法有没有道理 | 页里若有收益曲线，只是示意，不是回测 | 66 |
| 回测 | one line with one fall | **solid**, indigo | 把写好的规则放到过去的行情里算一遍 | 不是持仓，也不是投资建议 | 17 |
| 筛选 | a bar and dots, most below it | **solid**, violet | 一条规则过一遍固定门槛，记一次试验 | 不是完整的回测 | 22 |
| 事件研究 | a line with one stretch shaded | light, plum | 放大看某段日子里怎么亏、怎么赚 | 不是新的检验 | 6 |
| 复核 | the same line drawn twice | light, slate | 回头检查已经做过的结果 | 不改原来的数字和结论 | 7 |
| 数据核验 | a table with a gap | light, brown | 检查数据全不全、对不对 | 不看收益 | 5 |
| 参考资料 | lines of text | light, grey | 综述、规则、清单和方法说明 | 不是哪张卡的检验结果 | 12 |

- None of these is green, red or amber, so none reads as pass, fail or waiting.
- The brief's wording for the first two was narrower ("no performance", "with costs"). It would have been false on old
  pages: explorations made before DX178 do carry sketch curves, and two tear sheets never mention costs. The sentences
  above are true on every page they will stand on.
- **The 46 pages without a kind in their name** are assigned in `page_kinds.yaml`: 12 数据探索, 8 回测, 5 事件研究, 4 复核,
  4 数据核验, 12 参考资料, and one saved copy of the home page, which sends the reader to the live one. I opened the
  doubtful ones. One stays arguable: IDEA-094's page tries a model in the training sandbox. I put it under 数据探索.
- A page nobody has assigned gets a grey band 未分类, and `home check --reports` names it. It never guesses.

## 3. Where the kind shows

| Place | How |
|---|---|
| Top of every page | the band: way back (研究主页, the card), kind, is / is not, the card's other page as a door |
| While scrolling | a strip of 8 px at the left edge in the kind's colour (6 px on a phone) |
| On a card | two doors side by side with the page's own conclusion. A missing page is a dashed outline: 还没有回测 |
| In every list (new pages, running cards, search, findings) | the mark, 28 by 20 px, and the word |
| Browser tab | the mark as icon; the title starts with the kind: 回测 久期趋势买保险（IDEA-103） |

## 4. The order of a page

The first screen at 1280 by 800 holds the band, the title, the lead's box, the answer, the key numbers and the start of
the first chart. After it the order of the draft charter (OP-1) goes on unchanged.

| Kind | Key numbers | First chart |
|---|---|---|
| 数据探索 | two to four, each a sentence | the picture the answer rests on; dots or bars, never a growth curve |
| 回测 | the book and its comparison, two or three measures, one line on period, costs and whether it counts as a trial | the growth chart of `book_chart`, full width |
| 筛选 | the gates: the line, the value, met or not | value against the line |
| 事件研究 | loss, days, the largest contributor | prices and positions of the stretch |
| 复核 | old figure, new figure, difference | both on one scale |
| 数据核验 | PASS / WARN / FAIL per check, rows, period | coverage over time |
| 参考资料 | none needed | none needed; the contents list takes its place |

**Conflicts with the draft reporting charter (PR #375). Named, not decided:**

1. **OP-3** puts the table of sources directly under the conclusion. That table is 200 to 400 px high and pushes the chart
   off the first screen. The samples fold it behind one line, 这些数字从哪来、什么时候算的, under the first chart.
2. **OP-4** wants 怎么做的 before the first chart, and **OP-5** wants holdings, formulas and intuition before any curve. The
   brief wants one chart on the first screen. The samples show the first chart with one line on what was done, and the
   method next.
3. **LB-1** puts the lead's box under the title. It often runs one to two screens. The samples keep it there with the first
   paragraph open and the rest folded, one line on a phone. Old pages keep it whole.
4. **OP-2** wants a contents box at the top. The samples make it a button in the margin that is always in reach.
5. **OP-7** says every result carries its EDA and its return curve. DX178 came later and splits them over two pages.
6. **OP-2 against SR-1**: every page in Chinese, but tools write the screen report and nobody edits it. The 22 筛选 pages
   are English. Step 6 lets the tool write the frame in Chinese and leaves the gate names.

## 5. The path

Measured on the live site on 2026-12-22 at 1280 by 800 and 375 by 812. "Screens" is how far to scroll.

| Journey | Now | After |
|---|---|---|
| What waits on me | on the first screen, but five questions and seven older ones (at 23:54) scroll inside one panel; the reply has to be typed | first screen, one line each; **one click copies the reply** |
| What is new today | **nowhere**: no list of new pages exists | first screen, no click; on a phone the list starts at the bottom of the first screen |
| Open a card's exploration | 2 clicks for a card on the board, 3 for any other; then a small link in the right column, on a phone **2.6 screens down** | 1 click from the home lists; any card: type its number, 2 clicks. Both doors on the first screen, phone too |
| Open its backtest | the same, 2.6 screens down | the same as above |
| Compare findings across cards | 1 click, then a list 25 screens long (46 on a phone) with the filters only at its top | 1 click; filters stay in reach; groups folded with their count, three screens at the start; each finding links to its page by its mark |

The layout that follows:

- **Five entries instead of nine**: 今天, 卡片 (today's 策略卡片, 管线清单 and 研究主题 as filters of one list), 发现, 团队
  (精力分布, 团队, 来源), 规则 (原则). And one search box for a card's number or name, on every page of the site.
- **今天** is the home page: 等你决定 left, 新到的页 right, 正在推进 below as rows with their two doors.
- **新到的页** comes from git: report pages added on `origin/main`, by day, newest first, plus new files in the reports
  folder. It needs no list to keep by hand.
- **A card**: the name, the verdict once, the two doors, then everything else. The history folds to its latest three.

## 6. The effects

All of them answer a click or a hover, take at most 0.3 s, and are off under "reduce motion". Nothing moves on load.

| Effect | What it helps to see |
|---|---|
| `复制“签收”` turns into 已复制，去聊天里粘贴 for 2.6 s | that it worked, and that the approval still has to be sent in the chat |
| a question opens in place | the details belong to this question; the list stays where it was |
| a door on a card grows into the band of the page it opens | this is the same thing, larger; back is the way you came |
| 目录 opens in the margin and jumps | where you are in a long page |
| a line under a link or door on hover, a 3 px frame on keyboard focus | what can be clicked |

The growing door uses the browser's own page transitions (`@view-transition`), with no library. A browser without them
simply changes the page.

A script clicked everything in the four samples, at both widths: 52 links, 3 copy buttons, 10 folds and 9 chart buttons.
Of the links, 35 lead to pages that are not among the four, and say so. Two rules came out of it:

- **目录 closes first, then the page jumps.** On a phone it stands in the page, above the text. The other way round the
  reader lands 114 px below the heading.
- **Every link is at least 24 px high for a finger.** The band's links were 21; they have 2 px more above and below, taken
  back by a margin, so nothing moves (checked on the samples and on 12 old pages at both widths).

## 7. The old pages, without rewriting 136 files

**The server adds the band and one style layer when it sends a page** at `/reports/…` or `/repo/…`. `layer.py` is that
code. It gives the house font, one scale of headings, one text colour, the link colour, a visible focus, a tab title and
icon, and fixes for the phone. It leaves text size, width, tables and charts alone, because the pages were laid out for them.

Tried on copies of all 136 pages, with the layer as it stands here:

| Check | Result |
|---|---|
| Words on the page, band aside, equal to the file's | 136 of 136 |
| Words as drawn at 375 px | the same on 106; on 30 only axis ticks and chart legends differ, because the chart now gets the phone's width |
| Colour of every element, before and after | only near-black text and link blues are replaced, on all 136; no green, red, amber or white |
| Kind in the tab title | 136 of 136 |
| Time per page | 3 to 17 ms in the middle over five runs; at most 44 ms on a quiet Mac, 188 ms on a busy one with the reading of the file |
| Added size | 6 to 11 KB on pages of up to 7.8 MB |
| Pages that do not fit a 375 px screen | 74 before (31 drawn for a desk and shrunk, 43 scroll sideways), **0 after** |
| Different looks on screen (font, title, section heads, ground) | 27 before, 7 after |
| Pages with a script error of their own | 9 before, the same 9 after |

What could break, and what the check showed:

- **Page shapes.** 6 files have no doctype, 3 have no head or body, 31 no viewport line, one no title. The layer handles
  each; fixtures of all four go into the tests.
- **Names of colours.** Old pages define `--ink` and `--soft` too. When the layer set these names, the boxes of one page
  (底仓 2014 到 2018 年为什么横盘) turned dark. So the layer writes plain colours and sets no variable; a test keeps it so.
- **Something of the page's own sticks to the top** in 19 files. The band scrolls away, so they do not meet. That is why
  the kind stays visible as an edge at the left and not as a bar at the top.
- **Formulas, tear sheets and wide tables** were what stuck out on the phone. They now scroll inside their own place.
- **The lead's box** is written into the file by `lead_note.py`. The layer never writes to a file, so the box stays as it is.
- **Hashes, pre-commit and `report_names.yaml`** read files, not served pages. Nothing changes for them.
- **Opened as a file or from an email, an old page has no band.** So `show_report.py` should open
  `http://localhost:8765/reports/<name>` (the lead's tool, outside the repo). New pages carry the band in the file.
- **Four pages are unfilled templates**: where a number should stand they print its field name, like `{{in1}}`, 23 to 164
  times on screen. They belong to IDEA-089, 093 (two) and 094, whose finished pages of 2026-12-14 stand beside them. The band would
  make them look official. The lead decides whether they leave the folder. `page_kinds.yaml` still lists them; those four
  lines go when the files do.
- `?raw=1` still sends the file as it is.

## 8. The new pages

One shell, `knowledge/shared/page_look.py` (from `look.py`): the head with the style, the band, the first screen, a figure
with its caption and two lines, a table, the contents list, the free place for the lead's box. Every builder calls it and
stops writing its own `<style>`. A page built with it carries its band, so the server sends it as it is.

| Builder | Makes | Step |
|---|---|---|
| `knowledge/shared/eda/explore.py`, `eda/notebook.py` | 数据探索 pages, notebook pages | 5 |
| `knowledge/studies/*/build_page.py` (42) | one page each; saved, not rebuilt. A new study starts from a template that calls the shell | 5 |
| `research_pack/home/mdhtml.py` | 筛选 pages, older EDA pages from Markdown | 6 |
| `backtests/reporting/ml_deliverable/page.py`, `legacy.py` | ML results pages (回测) | 6 |
| `backtests/reporting/event_study/render.py` | 事件研究 | 6 |
| `knowledge/shared/book_chart.py` | the growth chart: style, place of the controls and of the curve names; no number | 6 |
| `research/strategies/base_book_v1/…/episode_page.py`, `prior_page.py`, `research/themes/tail-hedge/share_page.py` | base-book pages, each made once; they take the shell when next rebuilt | 6 |
| `research_pack/home/outputs.py`, `findings_view.py`, `research_pack/index.py` | served notebooks, 发现, the old browser | 1, 4, 6 |

A page that holds the lead's box is never rebuilt without putting the box back. The shell refuses to overwrite a file that
contains `id="lead-note"` unless the new text contains it too.

## 9. What stands on the home page

| Now | After |
|---|---|
| tile 等你决定 and panel 等你决定 | the panel only |
| tiles 推进中, 通过过试验, 本周试验, 本周合并 PR | 正在推进 as rows; the counts of trials and PRs move to 团队 |
| the verdict twice on a card | once, under the name |
| card IDEA-103 says 未回测 and links a 回测报告 further down (a sandbox run is not in the ledger) | the door says it: the page with its date and conclusion, or 还没有回测 |
| sentences cut at two lines with "…" | never cut; a long name wraps |
| `NOT_PROMOTED`, `FORCED`, `dataset: …` | the Chinese words the code already has in `threads.py` and `pipeline.py` |
| empty pipeline columns at full height | gone with the board; the stage is a word in the row |
| white scroll bars inside dark panels | no inner scrolling |
| nine tabs | five entries, section 5 |
| the seven open questions of the methodology charter among the asks | folded under the five that block something |

**The copy button** copies the sentence the lead recommends. It is not an approval: it says 去聊天里粘贴, and the server
records nothing.

## 10. How we know it worked

`python -m alpha_research.research_pack home measure` (step 7) prints this table from the live server. Until then
`measure.py` beside the owner's page prints the first five rows, before and after the layer: `words` takes 20 seconds,
`screen` a few minutes. The other five were read once off the live home page and card IDEA-103. The numbers are those of
2026-12-22, 136 pages.

| Measure | Before | Target |
|---|---|---|
| Pages that name their kind in the first 260 characters | 29 of 136 | all |
| Pages that link back to the home page | 1 | all |
| Pages with a viewport line | 105 | all |
| Pages that do not fit a 375 px screen | 74 | 0 |
| Different looks on screen (font, title, section heads, ground) | 27 | 7 on old pages, 1 on new ones |
| Clicks to a running card's report from home | 2 | 1 |
| Screens to the two reports on a card, phone | 2.6 | 0 |
| Places that list the new pages | 0 | 1 |
| Characters typed to answer a question | the whole reply | 0 |
| Home page load | 0.32 s | not above 0.5 s |

**No number may change.** Three tests: the words of a served page, band aside, equal the file's; for a rebuilt page the
sorted list of all numbers in the text and in the chart data equals the old page's; and the pages in git keep their hash
unless a step names them.

## 11. The steps

One step, one pull request. The lead merges. After a merge that touches `home/`, the lead restarts the service on :8765.

**Step 1. The band on every old page. Medium. Before Saturday.**
The owner sees: every report opens with its kind, in one font, with a way back to the card, to the other page and home; the
tab names the kind; on the phone nothing hangs over the edge.
Files: new `knowledge/shared/page_look.py`, `home/layer.py`, `alpha_research/research/page_kinds.yaml`; `home/server.py`
(`_file` for `/reports/`, `_repo` for pages), `home/reports.py` (the seven kinds in one place), `home/outputs.py` (its own
bar goes), `docs/guides/research_home_page.md`.
Tests: new `tests/unit/test_page_layer.py` (words equal, all page shapes, raw copy, unknown kind, a page that has a band,
no CSS variable set, contrast of every colour pair, links at least 24 px high); `test_research_home.py`,
`test_card_reports.py`, `test_home_lab_link.py`. Then `measure.py words` and `measure.py screen` over the real folder: no
word changed, every kind named, no page wider than a phone.
The lead: `show_report.py` opens the http address.

**Step 2. The home page turns light. Small. After Saturday, or before it if usage is left.**
The owner sees: no more jump from dark to white; no cut sentences, no white scroll bars, no English status words, the
verdict once.
Files: `home/page.py` (its colour tokens and the few fixed colours), `docs/guides/research_home_page.md`.
Tests: `test_research_home.py`; new: no `line-clamp`, no English status in the page, `/embed` still dark.

**Step 3. The card with two doors. Medium.**
The owner sees: on opening a card, at once the exploration and the backtest, each with its own conclusion, or that one is
missing. On the phone both without scrolling.
Files: `home/page.py` (`topic`, `_scard`), `home/reports.py` (reads the page's first `结论：` sentence; none found, none
shown), guide.
Tests: `test_research_home.py`, `test_card_reports.py`: every sentence on a door occurs word for word in the page.

**Step 4. 今天: what waits, what is new, what runs. Medium.**
The owner sees: the new first page with the copy button, the list of new pages, the running cards with their doors, the
search and five entries; 发现 with filters that stay.
Files: `home/page.py` (`_now`, `_ask`, `_board`, `TABS`), `home/findings_view.py`, `home/gitsrc.py` (new pages by day), guide.
Tests: `test_research_home.py`, `test_findings_library.py`; new: old tab addresses still lead somewhere.

**Step 5. New explorations in the new order. Medium.**
The owner sees: the next 数据探索 page looks like the sample.
Files: `knowledge/shared/page_look.py` (the shell), `eda/explore.py`, `eda/notebook.py`, `knowledge/studies/TEMPLATE.md`,
skill and guide of the EDA step.
Tests: `test_eda_explore.py`, `test_eda_explore_notebook.py`; new: the lead's box is never lost.

**Step 6. The other builders. Large; two or three pull requests.**
6a `mdhtml.py`: 筛选 in Chinese frames, old EDA pages. 6b `book_chart.py` (controls under the picture, curve names beside
the line ends, colours) and `event_study/render.py`. 6c ML pages.
Tests: `test_book_chart.py`, `test_event_study.py`, `test_ml_deliverable.py`; for each, one saved page rebuilt and its
numbers compared. Guides: `event_study.md`, `ml_deliverable_builder.md`.

**Step 7. The check, and the growing door. Small.**
The owner sees: the door opens into the page. The lead sees: `home check --reports` fails on a page without a kind, and
`home measure` prints section 10.
Files: `home/cli.py`, `home/layer.py`, guide.

**Before Saturday: step 1 only.** It changes all 136 pages at once, touches no file, and its code exists and was tried on
every one of them. Steps 3 and 4 change what the owner uses every day, so they should not be stopped halfway by the limit.

`CLAUDE.md` needs one line for the new check in step 7. The brief keeps me out of that file, so that line is the lead's.
No new dependency, no scheduled job, no change to `.pre-commit-config.yaml` in any step.

## 12. Where I was unsure

| Question | Chosen | The other choice |
|---|---|---|
| Light or dark | light | dark everywhere, with every chart recoloured as it is served; more work, and it touches how results look |
| Kinds: is 筛选 its own | yes, solid like 回测 | part of 回测; but it is a gate with a fixed line, and the owner sees 22 of them |
| Kind stays visible while scrolling | a coloured edge | a slim bar at the top; it would collide with 19 old pages |
| The lead's box on new pages | first paragraph open, rest folded | whole, as on the old pages; then no chart on the first screen |
| A title that asks the question in plain words | yes, on new pages: the two pages of a card often share one short name, and the question tells them apart | keep titles with study numbers, like 1963–2021 长历史 EDA（G157） |
| Search | matches number and name, in the page, no server | full text over the reports; later, if it is missed |
| The seven charter questions on the home page | folded | on their own page |

## 13. What I did not check

- Safari. The pictures come from Chrome's engine. The band uses a feature Safari has had since 16.4; step 1 should be
  opened once in Safari on the Mac and on the phone.
- The pages inside `/embed` in the running app; I read the code but did not start the app.
- Printing.
- A screen reader. Keyboard focus I did check: every link and field of the sample shows its 3 px frame.
- Whether the owner finds it beautiful. The sample is there to find out before step 2.
