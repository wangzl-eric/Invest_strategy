# G307: a handbook of the owner's best saved basket. Plan, 2026-12-28 (numbers with the corrected 017 and 051)

Author: base-book researcher session (G307). Builder: a Sonnet helper, from this plan. The research lead merges.

**The numbers of parts 1, 2, 8 and 9 are on the basket page's ruler. Part 10 replaces them on the page. The sizes of parts 2, 8 and 9 are replaced by part 11, and so is the name "the version that can be bought": the page calls it buy only (只买不卖).**

**What the owner asked (by voice, 2026-12-28):**
> 「然后关于我存的那个篮子，你能看一下吗？就是那个最好的那个篮子，然后也做一个类似的说明书，可以吗？」

"类似的" = like 《底仓说明书》 (`alpha_research/research/strategies/base_book_v1/handbook/`, PR 500). Same skeleton, same look, same rules.

## 1. Which basket

The best of the baskets the owner kept, by the Sharpe ratio. Six strategies, `equal_risk` (算上相关性), sizes from the past 36 months, 2009-09-01 to 2025-03-25,
187 months. Keys: `IDEA-070.long, IDEA-016.long, IDEA-017.long, IDEA-049.ls, IDEA-051.ls, IDEA-086`.
**Numbers the build must give back** (difference at most 0.0005, else it stops), on main 5d6bd395 with the corrected 017 and 051; three programs agree (the basket
page, the research lead's, mine): Sharpe 0.9386, deepest fall -0.2192, worst month -0.1418, beta to the S&P 500 0.2554.
When the owner kept it on 2026-12-27 the page said 0.905 and -23.1%: strategy 017 still bought nothing whenever its two credit funds tied, which was always. Say so once,
in one sentence, so that the two numbers do not puzzle the owner.

Beside it, everywhere: **the version that can be bought** (049 and 051 long only),
**60/40** (M-001, the rival of DX208) and **the S&P 500** (M-002, for display), all at 10% a year. The old base book M-010 in the first table only.

The owner's file `data/strategy_baskets/baskets.jsonl` is never opened by the build. The six keys and the four numbers above are typed into `build_basket_handbook.py`.

## 2. What the page has to say (one person, two of my scripts, with the corrected 017 and 051; no second reader yet)

All after costs, above cash, at 10% a year, 2009-09-01 to 2025-03-25. The build computes every number again.

| | basket as saved | can be bought | 60/40 | S&P 500 |
|---|---|---|---|---|
| Sharpe | 0.94 | 0.80 | 0.86 | 0.78 |
| Sharpe, small account in whole shares (the basket page's replay) | 0.87 | 0.74 | | |
| a year | 9.3% | 7.9% | 8.5% | 7.5% |
| deepest fall | -21.9% | -22.8% | -22.3% | -20.9% |
| worst month | -14.2% | -11.6% | -7.8% | -6.8% |
| beta, real S&P / at 10% | 0.26 / 0.44 | 0.36 / 0.61 | 0.60 / 1.03 | 0.58 / 1 |
| Sharpe after the loan's spread (1.5 points, SHY counted / not) | 0.82 / 0.85 | 0.74 / 0.75 | no loan | no loan |

When the owner kept the basket the page showed 0.84 in whole shares and 0.91 on paper; the page says in one sentence that those were the old curves.
The basket mixes strategies that trade at the open with one that trades at the close, so its plain daily volatility reads too low: every Sharpe ratio and
volatility of a basket is counted with the tool's `vol_times` (1.015 as saved, 1.100 buy only). Without it the Sharpe ratios would read 0.953 and 0.883; do not quote those.

1. **Hardly better than 60/40.** 0.94 against 0.86; one error of such a Sharpe over 15.6 years is about 0.25. The version that can be bought, after the loan, is below both
   60/40 and the S&P 500.
2. **The lead comes from 2020** (+52%: shares funds bought in April by 016, the short positions of 051 in February and March, Treasuries of 049). Without 2020: 0.81
   against 0.89 (60/40) and 0.83 (S&P). Without 2017: 0.83, 0.82, 0.73. Ahead of 60/40 in 8 of 17 calendar years, of the S&P 500 in 7.
3. **Nothing earned since 2022.** 2022 to 2025-03: Sharpe 0.00 as saved, -0.26 for the version that can be bought, 0.02 for 60/40, 0.28 for the S&P 500. The version that can be
   bought fell 22.8% from 2021-11-10 to 2022-10-21 and was not back at its old level by 2025-03-25. That is the year when shares and Treasuries fell together: the
   basket has no part that earns then (049 lost 9.1 points of the 22.8). This is the owner's own question of 2026-12-27, so it stands among the first five points.
4. **The two deepest falls as saved took ten and eight trading days**: 2018-01-29 to 02-09 -21.9% (S&P 500 at the same volatility -5%), 2020-03-10 to 03-19 -21.3%.
   In February 2018 the reason is the way sizes are set, not bad luck. The tool gives more money to a strategy that moved little over the past 36 months. Strategy 016
   had held nothing on 92% of those days, so it looked calm (1.7% a year against 12% in the month itself) and got 1.74 times the capital (the tool's own size for it: median 0.32
   and mean 0.49 over all 187 months, most 1.85). On 2018-02-05 the basket held **4.45 times the capital, 2.6 times of it shares** (net; no split by country: many of 070's funds are foreign),
   against an average of 2.2 and 0.5; the limit of our whole book is 1.5. 016 lost 9.0 of the 21.9 points, 017 3.6, 086 3.0, 051 2.8, 070 2.5, 049 1.0.
   In March 2020 it was 049 (10.4 of 21.3 points): this one strategy was held at 1.24 times its own size in the week when everything was sold for cash. The basket as a whole held
   0.63 times the capital in Treasuries up to 03-12 (SHY short 0.57 beside it) and 1.18 from 03-13: show the change, the evening before the fall is not what was held for most of it.
5. **What it is good for: it moves differently from shares.** Monthly correlation with the S&P 500 0.40. On monthly returns (the parts and the S&P 500 end their day at different
   hours, so a daily mix would look too calm): basket 1.00, S&P 0.89, 60/40 0.95, half basket and half S&P 1.13; can be bought 0.88 (correlation 0.57), half and half 1.00.
   What is left after shares and Treasuries (simple regression on SPY and IEF): 5.0% a year, t 2.54; can be bought: 2.3%, t 1.49. But it is the best of 94 mixes looked at, so
   read both t as too high.
6. **Two of the six cannot be held as saved** (ETFs are bought only, DX163): 049 is short Treasury funds, 051 short foreign share funds.
7. **It holds 2.2 times the capital on average** (sum of long and short, cash funds in it; 2.1 without), above 1.5 on 97% of days (89% without cash funds; limit of the whole
   book: 1.5). Can be bought: 1.5 times on average (1.4), above 1.5 on 47% of days (32%). Money in funds, longs only, SHY in, cash funds out: 1.75 and 1.36 on average.
   **All sizes are AFTER the last factor that brings the drawn curve to 10%** (`path * TARGET / vol_before`). My first numbers were before it; the research lead found it on
   2026-12-28 with a program of their own. A test must hold this: holdings times size times fund returns, less costs, gives the drawn curve back.
8. **016 does not add to the Sharpe any more** (0.943 without it, 0.939 with it; the difference is far inside one error, 0.085), but without it the deepest fall is -26.1%.
   Without the others: 070 0.92, 017 0.89, 086 0.85, 049 0.81, 051 0.80.

Points a year from each: 070 0.9, 016 1.8, 017 1.7, 049 1.9, 051 1.3, 086 1.8.

Headline (01): **这个篮子赢 60/40 只赢一点点，换成真能买的那一版就赢不了了；2022 年以后它没赚到钱。照存的样子，最深的那一跌是定大小的办法造成的。**

## 3. Files (branch `claude/rf-team-g307-basket-handbook`, from a fresh origin/main)

New folder `alpha_research/research/strategies/saved_basket_v1/handbook/`:

- `build_basket_handbook.py`: steps `data` (reads the desk and the proved holdings on this Mac, writes the two csv files), `numbers` (csv files -> `numbers.json`), `page`.
- `basket_handbook_page.py`: the words and charts.
- `daily.csv.gz`: day; the eight strategy returns above cash (six as saved, 049.long, 051.long); `r_m001`, `spy_tr`, `cash`, M-010 (`replay`), copied from the first
  handbook's file; written with `mtime=0`. `exposure.csv.gz`: day x (version, group): shares (one group for every share fund), Treasuries without SHY, SHY, credit (HYG, LQD, EMB), cash funds (BIL, SGOV);
  a fund in no list stops the build with its name; plus gross, money in funds, shorts,
  and each strategy's own size (times held, gross of its book).
- `numbers.json`, `README.md`, `second_reader.yaml` (by a second person, after the page is final), page `2026-12-28_存的篮子说明书_复核.html`.

Also: `tests/unit/test_saved_basket_handbook.py`; model **M-256** 「存下来最好的篮子：六条策略，不带旧底仓」 and **M-257** 「同一个篮子，只买不卖」 at the end of
`alpha_research/research/lineage/models.yaml` (M-253 to M-255 belong to the benchmark list; parent M-228; form of the neighbours); research tracker entry
(`python -m alpha_research.research_tracker new G307 ...`); one line in `docs/repo_layout.md` only if the first handbook has one there.
Do **not** touch: `alpha_research/portfolio/*`, `alpha_research/research_pack/home/*`, `knowledge/shared/*`, the first handbook, IDEAS.md, CLAUDE.md, config.

Reuse, do not write twice: `alpha_research.portfolio.basket` (`align, basket, numbers, parts, deepest_falls, without, yearly, both_fell, sharpe_gap_error`),
`alpha_research.portfolio.held` (`book_file, held`), `alpha_research.portfolio.bad_times`, `home.basket` only to read the desk (`_at_target`, `market`; see
`facts*.py`), and the first handbook's helpers imported by file path (`claim`, `falls`, `leverage_need`, `without_best_year`, `table`, `two`, `pc`, `nm`, `Page.chart`, `CSS`).
If a helper needs a change to be used, copy the few lines and say so in the README. The researcher's fact scripts (scratch, outside the repo) give the pattern and the numbers to meet. `facts3.py` shows how the
holdings of the corrected 017 and 051 are taken from the study's own functions (`tied_books.share_equally`, `correct_051.scores_twice`) and proved against the study's files.

## 4. The page, section by section

Same type, colours, table and chart style as the first handbook; look B; 1440 and 375 px. Each chart: title that says the finding, 怎么看, 说明什么. Every number from `numbers.json`; every
sentence with a direction behind `claim(...)`. Plain spoken Chinese; every term explained at first use; 夏普都先扣掉现金利息.

1. **先说结论.** Headline of part 2, five points (hardly better; what can really be bought; nothing since 2022; February 2018 and why; what it is good for), the table of part 2.
   Under it one line: 这一页的数还没有第二个人核过 until the record exists (the builder looks for `second_reader.yaml`).
2. **一样颠簸的时候，谁赚得多.** Growth, drawdown and start-date control with `knowledge.shared.book_chart` (names begin with M-256, M-257, M-001, M-002). Then a small table by calendar year:
   basket, 60/40, S&P, who was ahead. One sentence with the count of years.
3. **它买什么，怎么配.** First the six strategies in one table (name, what it buys in plain words, share of days it holds something, average size). Then **the key chart**:
   by day, shares and Treasuries held as a multiple of the capital, the total as a line, the 1.5 limit as a dashed line, February 2018 marked. As saved and can-be-bought in two panels, one scale.
   Then how sizes are set, in three plain sentences, with the blind spot: 工具只看过去三年这条策略抖不抖，不看它今天拿着多少东西.
4. **六条策略：谁付钱，为什么一直有，什么时候停.** One card each; words in part 5. Correlation table of the six (monthly).
5. **每一条每年赚了多少.** Stacked bars by year and strategy, the basket's year as a dot; table: part of the return a year, worst year, alone at 10% (Sharpe, deepest fall).
6. **最深的三次跌.** 2018-01-29 to 02-09; 2020-03-10 to 03-19; 2021-11-10 to 2023-03-16 (-18.1%; for the version that can be bought this is the deepest one, -22.8%, and not back yet). Each: a day by day (or month by month) chart of the basket, its parts and the S&P; what it held the evening before;
   which strategy lost how much; one paragraph why. For 2018 a second small chart: size of 016 and the share of the past 36 months in which it held anything.
7. **坏时候.** The ten worst months of the S&P 500; the months when shares and Treasuries both fell; the months when the dollar fell too (`bad_times`). One table: basket, can be bought, 60/40, S&P.
   Read `months_all_down` as it stands (its exact-zero flaw belongs to G309).
8. **这个平均数有多可靠.** Mean with its error band; first half, second half; without 2020, without 2017; without each strategy; what is left after shares and Treasuries; 看过 94 个组合才挑到它.
   No resampling, no computed pass chance, no deflated Sharpe invented here.
9. **它缺什么，该改什么.** Four points, each one sentence of why and one of what: (a) size by what is held today, not only by how calm the strategy was; (b) a limit on the whole;
   (c) the two legs that cannot be bought: 049 with Treasury futures, 051 long only or left out; (d) a part that earns when shares and Treasuries fall together. Say plainly: 这些还没有算过，算一次就是再试一次，要你点头.
10. **要借多少钱.** Money in funds, borrowed money, the loan at bill rate + 1.5 points, Sharpe before and after (method of the first handbook's section 10, SHY counted and not).
11. **这些数怎么来的.** Sources, dates, what is provisional, what nobody has checked, 017 and 051 are the corrected curves
    of `knowledge/studies/2026-12-24_what_gets_in/` (their verdicts stand); four of the six trade at the open, 086 at the close; trading between the strategies is not charged; sizes use past months only; choosing the six was done with hindsight.

## 5. Words for the six cards (mine; the builder may shorten, not add)

- **070 动量停一停.** 买 77 只股票基金里过去一年最强的三分之一；只有上个月强的还在赢弱的，才拿。谁付钱：反应慢、涨一点就先卖的人。为什么一直有：消息传得慢，后来的人又追着买。什么时候停：强弱换得很快的时候；熊市刚过、行情突然反弹的时候。
  记录：检验达标（2026-12-22）；可是只买不卖的这本账自己并不强，大半还是跟着股市走。能买。你说过新底仓先不放它（DX213）。
- **016 央行的钱变多变少.** 银行的准备金比银行的资产长得快，就把六只基金（美股大小盘、海外、新兴市场、两只国债）各买六分之一；不然全放现金。谁付钱：只看央行总数变没变的人，总数不动他们以为没事，其实钱在变紧。为什么一直有：要两组数放在一起算才看得见。
  什么时候停：加息主导行情的时候；财政部的存款大进大出的时候。记录：不达标（2026-11-05），效果主要在前半段。能买。
- **017 公司债贵了就买股票.** 谁付钱：保险、养老金、指数基金，利差再窄也得买公司债。为什么一直有：规定管着，他们不能换成股票。什么时候停：衰退里股票跌得比公司债多；央行自己买公司债。
  记录：不达标（2026-11-09）。原来的账有个毛病：两只公司债基金分数总是一样，打平就谁也不买；12 月 27 日改正了，现在打平就各买一半，三分之二的日子拿公司债，三分之一的日子拿标普。能买。
- **049 国债的持有收益.** 五只长短不同的国债基金，票息加上“快到期会涨一点”的那份，按风险算，高的多拿。谁付钱：想长期借固定利率的人，多付一点给愿意担利率风险的人。什么时候停：通胀突然上来；央行大买国债；股票国债一起跌。
  记录：按时间看的这一版达标（2026-10-28）；几只之间比高低的那一版不达标。照存的样子不能买，它要卖空短的国债基金；只买不卖的那版能买。
- **051 美元走弱买海外.** 美元过去三个月在跌，就买海外股票和新兴市场债；在涨就卖空它们。谁付钱：借了美元的海外企业和银行，美元一涨他们就得赶紧减仓。什么时候停：美国自己出坏消息美元才跌的时候；加息的时候。
  记录：不达标（2026-11-08）；原来的账把美元指数早看了几天，12 月 24 日改正了，这里用的是改正后的。照存的样子不能买；只买不卖的那版能买。
- **086 60/40，股票那边装开关.** 债券四成不动，股票六成看走势，走势转坏就把股票换成现金。谁付钱：慢跌里卖得太晚的人；代价是行情来回折腾的时候反复吃小亏。什么时候停：几天就跌完的急跌；跌完马上弹回来；股票国债一起跌。
  记录：不达标（2026-12-11，临时）。能买。

Words (`alpha_research/research/words_zh.yaml`): a test result is 达标 or 不达标, never 过线; 通过 only for what may go into the pool.

## 6. Tests (all from the saved csv files, so they run on CI)

The four numbers of part 1; parts add up to the basket on every day (1e-9); exposures of a hand-made book of two strategies and three days; the first fall is 2018-01-29 to 2018-02-09 and its parts add up to it;
the loan on a hand-made series; no day after 2025-03-25 in either file; `numbers` run twice gives the same bytes; the saved page equals the built page (a lead's box allowed, as in the first handbook's test);
no digit typed in a sentence outside `numbers.json` and the typed list of sources. Plant three mistakes in a scratch copy (a strategy's size shifted by a month, one part left out, the loan's rate halved) and say which test stops each.

## 7. Order and limits

Data step, numbers, tests, page, pictures (1440 and 375), README, tracker, registry, then stop: no push, no PR, no merge. Two or three small commits with hooks, never `--no-verify`.
Every Python, pytest and browser command through the queue. `RESEARCH_BASKETS_FILE` set to a scratch path. Only saved returns are read; no recorded run, no new look, no other mix than the two above. Nothing after 2025-09-30.
No VIX value, no CME or Cboe number (none of the six uses them). The page is Chinese; code, README and commits are English.

## 8. From the research lead, 2026-12-28 (agreed, order of the February part)

- Order: what the owner sees (two weeks in February 2018 made the deepest fall), why (016 looked calm because it was out of the market), how large (times the
  capital, how much of it shares), then our own limit of 1.5 for the whole book. A change of the rule is the owner's word: describe it, at most one alternative in
  words, compute none.
- Beside every Sharpe the three rivals over the same months (S&P 500, 60/40, the version that can be bought) and the number after the loan. What the owner can act on
  is 0.80 before and 0.75 after the loan, not 0.94.
- In sample twice: the strategies were chosen on these years and the basket is the best of 94 looked at. One sentence at the top, no p value. The count and the date
  may stand in the repo; no clock times of the owner's saves, nothing of the owner's list beyond this one basket.
- The second reader recomputes the sizes on 2018-02-05 and the numbers without 2020 from the saved series (Sonnet).
- G302 is on main (PR 502, 5d6bd395): 017 long and 051 come corrected through the home page's own reader. The lead's run: 0.939, -21.9%, on 2018-02-05 4.4 times without BIL,
  2.4 of it shares (mine 2.6, with every share fund of 070). The 4.45 above counts 0.03 of cash funds; without them it is 4.42.
- One more case of the same sizing rule: the old base book alone, over the months of this page (2009-09 to 2025-03-25), reads 0.40 when the tool re-sizes it each month by
  its own past 36 months and 0.49 when it is held at one multiple. (0.42 and 0.52, told in the chat, are from 2009-05 on: this page uses its own window only.)
- "Usual size" of 016 on the page = the median of the size the tool set in each of the 187 months, whether or not the strategy held anything (0.32). Say so in the
  sentence. (The lead's 0.30 is over the months in which it held something and 0.14 counts the other months as 0: do not mix them.)
- The row 现有池子 of the basket page is the old base book re-sized each month by its past 36 months (0.40 on this page's window), not the old base book as recorded (0.49).
  The owner has met both under one name: where the page names the old base book, one sentence says which of the two it is. Confirmed by the lead's own program
  (0.518 and 0.417).
- Optimizer comparisons (G281) after the two repairs: 430 made, 4 better, 51 worse.

## 9. After stage 1, 2026-12-28 (data and numbers are built; this part is for the page)

**Two things the page must say because the numbers leave them out.** Sizes and the loan are counted strategy by strategy, without netting one strategy's short against another's
long (netted: 2.13 instead of 2.21 on average, the same 4.45 on 2018-02-05: one sentence). The loan is charged on what is bought only; nothing is charged for borrowing what is sold
short (0.33 of the capital on average, 1.65 at most, as saved): under what is missing.

**New section, between 8 and 9: 加上 60/40 会不会更好.** The owner's words, 2026-12-28, by voice:
> 「我觉得准确率和质量一定是最优先级的。然后，如果你把60-40这个策略当做一个策略，然后和我的这个底仓 combine 会不会更好？」

Two ways, both fixed before any number was seen, for both versions of the basket:

- **half** (各放一半): half of the basket at 10% and half of 60/40 at 10%, added day by day; volatility of the sum with the seven parts as sleeves (`bk._volatility`, 60/40 on the
  close clock); one constant factor to 10%.
- **seventh** (当第七条策略): 60/40 above cash as a seventh column in `bk.basket(..., "equal_risk", clocks)`, from the same first common day.

Block `s9_with_sixty` of `numbers.json`, per version and way: Sharpe, a year, deepest fall with dates, worst month, 2020, 2022, without 2020, the spans of section 8, beta real and at 10%,
Sharpe after the loan (SHY counted and not), money in funds (mean, share above 1.5), gap to 60/40 with one error (`sharpe_gap_error`), correlation of the months of basket and 60/40;
for the seventh also its average size. The loan of the seventh way needs each strategy's own money in funds: the `data` step writes `money:<strategy>` and `shy:<strategy>`
(longs per unit of the strategy, without BIL and SGOV; SHY apart) into `exposure.csv.gz`.

Numbers to meet (difference at most 0.0005). Two programs of mine, the second without the tool's code, and a second person (Sonnet, 2026-12-28, own program, from the saved run files, without
having seen a result) all give them:

| | saved, half | saved, seventh | can be bought, half | can be bought, seventh | 60/40 alone |
|---|---|---|---|---|---|
| Sharpe | 1.0374 | 1.0156 | 0.9001 | 0.8416 | 0.8643 |
| after the loan, SHY not counted | 0.9642 | 0.9200 | 0.8621 | 0.7894 | 0.8614 |
| after the loan, SHY counted | 0.9484 | 0.8944 | 0.8561 | 0.7794 | 0.8614 |
| deepest fall | -0.2087 | -0.2157 | -0.2289 | -0.2253 | -0.2230 |
| 2022 | -0.1859 | -0.1494 | -0.1881 | -0.1730 | -0.1838 |

What it says: the basket is better with 60/40 than without. But the version that can be bought, half and half and after the loan, earns per unit of risk exactly what 60/40 earns alone
(0.86 and 0.86), and 2022 is no better. As saved the half and half is 0.10 ahead of 60/40 after the loan (on the page's one ruler 0.06, section 11), less than one error (0.12 by the tool's formula, 0.14 by the second person's), and it needs short positions that may not be held.
Why so little: 60/40 is in the basket already (086 is a 60/40 with a switch, 049 and 016 hold Treasuries, 070 and 017 shares), so the months of the two move together at 0.70; and the year
that hurts one hurts the other. One table, one bar chart (Sharpe before and after the loan: basket, 60/40, half, seventh; can-be-bought first), no growth curve, so no new model id.
Say in section 8 that these four mixes were looked at after the 94, to answer the owner's question. **No further mix.**

Later on 2026-12-28: two more were added, half and half with the S&P 500 in both versions (1.03 and 0.88), because section 1 item 5 told Sharpe ratios of another
measure (monthly). The page now has one measure, and six mixes were looked at after the 94 (`MIXES_AFTER = 6`).

**What the second person confirmed and what they objected to (2026-12-28).** Confirmed to four decimals, both versions: Sharpe, a year, deepest fall, worst month, 2020, 2022, without 2020, the
spans, both betas, the loan both ways, the sizes of February 2018, 4.42 times the capital and 2.58 net shares on 2018-02-05, the old base book. To be said on the page, one sentence each:

- The five screens had taken off only 70% of the bill rate; the basket page takes off the rest, so these numbers are after the full rate (with the files as saved the Sharpe would read 0.953 and 0.833).
- The last factor to 10% knows the whole period. It does not change a Sharpe ratio; it does change the deepest fall, the money held and the loan.
- Re-sizing the strategies every month is free in these numbers, and what is sold short earns the bill rate and pays no fee: real costs would be higher.
- A fall is counted from the day after the top (2018-01-29); the top itself was 2018-01-26.

## 10. One ruler for every book, 2026-12-28 (what the page shows)

Superseded the same day by section 12 (DX218). Kept as the record of what was shown then.

**Found** by the second person's program, written before they had seen mine. The basket tool measures the volatility of a basket whose strategies trade at different hours with each
strategy's daily volatility and the correlations of their months (`_volatility` in `alpha_research/portfolio/basket.py`). 60/40 and the S&P 500 alone are measured by their days. So the
basket and its rival stood on two rulers. By days, with the half day added that open and close trades share, the saved basket's "10%" line swings 10.68% a year, the buy-only one 9.91%.

**The one ruler, by days.** O = the sum of the strategies that trade at the open, C = the sum of those that trade at the close. A day of O runs from the open before to this open: it shares the
trading hours with C's day before and the night with C's day of the same date. Variance a day = var(O) + var(C) + 2 cov(O_t, C_t) + 2 cov(O_t, C_t-1). On one clock this is the plain
volatility of the days. Everything on the page is on it: curves, falls, years, points, sizes, holdings, loans. Compared books must swing the same (DX203, DX206). The tool's monthly sizing
of the strategies against each other stays; only the last constant changes (0.9361 as saved, 1.0095 buy only). Section 1 shows the basket page's numbers beside the page's and says why.

The table of part 2 on the one ruler, two programs agreeing to four decimals:

| | basket as saved | can be bought | 60/40 | S&P 500 |
|---|---|---|---|---|
| Sharpe | 0.88 | 0.81 | 0.86 | 0.78 |
| a year | 8.7% | 8.0% | 8.5% | 7.5% |
| deepest fall | -20.6% | -23.0% | -22.3% | -20.9% |
| worst month | -13.3% | -11.7% | -7.8% | -6.8% |
| beta, real S&P / at 10% | 0.24 / 0.41 | 0.36 / 0.62 | 0.60 / 1.03 | 0.58 / 1 |
| Sharpe after the loan's spread (SHY counted / not) | 0.78 / 0.80 | 0.75 / 0.76 | 0.86 | no loan |
| half and half with 60/40; after the loan (SHY counted / not) | 1.00; 0.92 / 0.94 | 0.91; 0.87 / 0.87 | | |

**What changes in the words.** The saved basket is level with 60/40 (0.01 ahead; one error of the gap is 0.21), not a little better; the version that can be bought is a little below it; after the
loan both are. Read from longer stretches the picture is the same (5 days 0.88 and 0.90, 10 days 0.93 and 0.92, 21 days 0.98 and 0.95, months 1.00 and 0.95). Point 8 of part 2 falls: without
016 the basket is 0.82 and without 070 it is 0.90.

**The months in which the dollar fell too** are dated by the dollar index's own days: 2009-10, 2011-06, 2015-06, 2020-10, 2022-02, 2022-12, six of the 29 whole months in which shares and
Treasuries both fell. The first handbook dates them by the days of publication, up to eight days later (five months: 2009-10, 2020-10, 2021-01, 2022-01, 2022-12), and says so on its page.

The basket tool itself is not changed here: a change of its ruler changes what a result means, so it is the owner's word.

## 11. After the second person read every sentence, 2026-12-28 (what the page shows)

**One count of sizes.** The page had counted sizes strategy by strategy (2.07 times the capital on average). The limit of 1.5 counts another way: bought plus sold, one fund netted over
the six strategies, cash funds left out (`allocator.py`). The page now has that one count everywhere:

| | basket as saved | buy only |
|---|---|---|
| average | 1.87 | 1.38 |
| most | 4.14 on 2018-02-01 | 3.34 on 2018-02-01 |
| days above 1.5 | 77% | 34% |

Above 4 on 20 sessions in a row, 2018-01-11 to 2018-02-08. Of the 2.27 above the average on 2018-02-05, strategy 016 is 1.48. The loan stays counted strategy by strategy; netted first,
the saved basket's Sharpe after the loan is 0.784 instead of 0.780.

**The name.** "The version that can be bought" was wrong: it needs no short positions, but at 10% volatility it too is above the 1.5 limit on a third of the days. It is called buy only
(只买不卖), and the page says at the top that neither version may be held as it is.

**Sentences that said too much, now corrected** (each checked against the card or the run):

- 070: its switch adds nothing to plain momentum (card, 2026-12-23); it keeps a little over 20% while the switch is off.
- 016: failed because it was no better than equal weights or inverse volatility, and its link with later returns faded in the second half.
- 017: two gauges, not one; the recorded run bought nothing whenever its two credit funds tied.
- 086: the switch moves shares only, the 40% of Treasuries stays; it trades at the next open, only its account is valued at the close.
- Whole shares were replayed for 070, 049 and 086 only.
- Half and half with 60/40 as saved is 0.14 ahead of 60/40 before the loan, about one error (0.12 by the tool's formula, 0.14 by another), and 0.06 after it.
- The basket's own worst month is 2018-02 (-13.3%), a month in which the S&P 500 at the same volatility lost 2.2%.

**Second reading, the same day.** The second person recomputed the count of sizes, the days above 4 times, 016's part, the loan with one fund netted, 070's days with the switch off, 016's
size month by month, the basket's worst month and the error of the half and half with a program of their own, before seeing the page's numbers: all agree. Five sentences were corrected:

- What 017 and 016 hold (shares on a third of the days; shares and Treasuries when it is on), in the reason why 60/40 helps so little.
- The line on the fair rival names what is not alike: the basket has to borrow, and it was picked, 60/40 was not.
- The two halves with the S&P 500 were added later, not fixed beforehand; the ways with 60/40 were.
- What stays sold short is counted netted like every other size: 0.27 on average, 1.50 at most (strategy by strategy 0.31 and 1.54).
- The last factor to 10% leaves the Sharpe before the loan alone, not the one after it.

The row of the small account in whole shares was computed again with the second person's sizing code: 0.850 and 0.770 on the one ruler, 0.871 and 0.743 on the basket page's. Without 016 the
deepest fall is 23.07% with the history from 2006-09-06, the first common day of the six; from the five others' own first day (2006-05-08) it would be 23.20%.

## 12. The ruler was replaced, 2026-12-28 (DX218)

Every strategy's day is now marked at the close, and a volatility is one thing everywhere: the standard deviation of the
daily returns above cash times the square root of 252. The ruler for two clocks of section 10 is gone, from the handbook
and from the shared chart and basket modules. The page was rebuilt and every sentence with a number read again against
`numbers.json`. With the interest on cash taken off the Sharpe ratio of the saved basket is 0.86 (was 0.88), the
buy-only one 0.78 (was 0.81), 60/40 0.86; the window ends one session earlier, 2025-03-24. A second
person then recounted the numbers and read the words (`second_reader.yaml` beside the page).
