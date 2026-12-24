# EDA — IDEA-116 hold foreign instead of US shares after a dollar fall

*2026-12-24 · goal G297 · 五个国家的股票基金（EWA、EWC、EWG、EWQ、EWU）对 SPY，收益从 2006-05 到 2021-12，188 个月 · 一次看收益的检验，主管放行后只运行一次，
账本第 113 行 · 计划：[eda_plan.md](eda_plan.md)，运行以前提交（c95eb1b7） · 笔记本：[eda.ipynb](eda.ipynb) ·
页面：[2026-12-24_IDEA-116_美元跌后买外国股票_数据探索.html](2026-12-24_IDEA-116_美元跌后买外国股票_数据探索.html)*

单位：**每年几个百分点**，是比“国外平均比例相同、但从不换来换去”的固定搭配多赚的，已经去掉同一个月美国股市的影响。1.41 就是一年多赚本金的 1.41%。

> Which day: every state and the rule by the known day. The dollar index is the last Wednesday value at least ten days old; `dollar_rally`, `zero_rates` and the bill rate use the last value already published at the month-end.

**看了哪些年。** 只看了 2006 到 2021 年。这些年 IDEA-051 和别的研究早就看过，所以这次检验只能叫停这个想法，不能支持它。
留给第二次检验的年份（1978-09 到 1996-03）没有打开，也没有为它下载任何文件，继续保留。

## 1. Economic logic

卡片的说法：美元跌了以后，外国资金和更松的钱会在几个月里陆续流到别的国家，所以美国以外的富国股票会再涨一阵。
规则是：美元 13 周里跌了，下个月拿五个国家的股票，否则拿美国股票。

2006 到 2021 年，扣掉成本后这条规则每年多赚 1.41 个百分点。另一条规则根本不看美元，只问最近三个月谁涨得多，多赚 1.57。
计划要求美元在价格以外再多告诉我们一点东西，它没有做到，研究到此为止。

**这 1.41 里混着汇率。** 这些基金用美元计价。美元接着跌，外国股票一分没涨，它们也会赚。

**谁付钱。** 这五个国家没有找到一直在付钱的人。只有一段对得上：德国 1985 年到 1986 年初。它靠的是当时的公开报告，不是我们的数据（第 6 节）。

## 2. Implications: results

<!-- eda-checks:start -->
> **Chain links refuted:** seen_years (returns).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `foreign_buyers` | who | Foreign funds are net buyers of the five markets after a dollar fall | purchases do not rise | undecided — no flows by country in the lake; sources of the time: yes for Germany to early 1986, no for US buyers later in 1986 |  |
| `money_eases` | pressure | Short rates of the five fall against the US rate after a dollar fall | the gap does not move or widens | undecided — not computed: outside the outputs the plan allowed in the reserved years, which stay unread |  |
| `buying_lasts` | trace | The buying lasts for months | it stops in the same month | undecided — no flows by country in the lake |  |
| `history_complete` | trace | The files hold every month the rule needs, 1979-01 to 1996-03 | one of the five countries, a short rate or the US lacks a month, or one month has no fresh switch | undecided — not run: look 1 stopped the work |  |
| `index_matches_monthly` | trace | TWEX is the weekly form of the Fed's ten-currency index | its monthly mean is 1% or more away from TWEXMTHY in any month from 1978-09 to 1996-03 | undecided — not run: look 1 stopped the work |  |
| `direction_counts` | trace | The switch takes both sides often enough to compare them | one side holds fewer than a tenth of the months (said on the page; it stops nothing) | holds — look 1's months; early years not run: look 1 stopped the work | seen_months 188, seen_share_foreign 0.505, seen_switches 42, seen_spells 43 |
| `seen_years` (P7) | returns | On five funds the rule beats a fixed mix after costs and beats the three-month price rule (look 1) | not above zero after costs, or not better than the price rule | **refuted** | dollar_rule 0.0141, price_rule 0.0157 |
| `early_years` (P7) | returns | After a dollar fall the five beat the US next month, in local money above their own short rates (look 2) | one of the four conditions of section 4 fails | undecided — not run: look 1 stopped the work |  |
| `fast_dollar_rise` | failure:dollar_rally | A fast dollar rise helps foreign exporters while the rule holds US shares | the state never came in 2006 to 2021 | undecided — states only; no return in them was read | months_on 27, of 188, holding_the_five 1 |
| `bear_market` | failure:equity_bear | A bear market moves all shares together and leaves nothing to choose | the state never came in 2006 to 2021 | undecided — states only; no return in them was read | months_on 12, of 188, holding_the_five 4 |
| `no_room_to_ease` | failure:zero_rates | Rates near zero leave no room for easier money | the state never came in 2006 to 2021 | undecided — states only; no return in them was read | months_on 105, of 188, holding_the_five 49 |
| `exporters_profits` | failure:exporters_profits | Exporters' profits suffer more than the buying helps | b is clearly above zero in look 2 | undecided — no profit forecasts by country in the lake; look 2 not run: look 1 stopped the work |  |
| `funds_take_gains` | failure:funds_take_gains | Foreign funds cash in their currency gains and sell, as US investors did after mid-1986 | flows by country show no such sales | undecided — no flows by country in the lake |  |
| `money_does_not_follow` | failure:money_does_not_follow | A country's money does not follow the fall of the dollar index | its short rate falls after every fall of the index | undecided — not computed: outside the outputs the plan allowed in the reserved years, which stay unread |  |
| `own_price_trend` | failure:own_price_trend | It is the markets' own price trend under another name | b of equation (2) is at least half of b of equation (1), and look 1 beats the price rule | undecided — look 2 not run: look 1 stopped the work | above_zero_after_costs True, better_than_price_rule False |
<!-- eda-checks:end -->

表里 undecided 是说不清：数据没有，或者第一次检验叫停以后没有再做。

**计划的两个条件**（计划第 4 节，两个都要满足）

| 条件 | 要求 | 结果 | 满足吗 |
|---|---|---|---|
| 1. 扣掉成本后多赚 | 大于零 | 每年 +1.41 个百分点 | 满足 |
| 2. 和看价格的规则比，同样的月份、同样的成本 | 大于 1.57 | 1.41 | **不满足：停** |

**第一次检验存下的数**（`look_one.json`）

| 规则 | $b$，每月 % | t（取小的） | 每年多赚 | 每年成本 | 扣掉成本后 | 在国外的月数 | 换过几次 |
|---|---|---|---|---|---|---|---|
| 美元 13 周里跌了 | 0.515 | 1.42 | 1.54 | 0.14 | **1.41** | 188 个月里 95 个 | 42 |
| 五国最近三个月比 SPY 涨得多 | 0.587 | 1.56 | 1.71 | 0.14 | **1.57** | 188 个月里 78 个 | 43 |

**怎么读这张表**

- **两条规则都和运气分不清。** 两个 t 都不到 1.65，也就是只做一次检验时单边 5% 的线。美元规则的单边 p 是 0.077，按同类检验的次数校正后是 0.26。
- **两条规则的差距很小。** 只差 0.16 个百分点，而每条规则自己的误差大约是 1.1 个（多赚的数除以 t：1.54 / 1.42 和 1.71 / 1.56）。
- **所以停下来是守规则，不是证明。** 运行以前就写好：打平或者更差就结束。因为这些年早就看过，美元得证明自己比单看价格多一点用处。
- **大部分环节没有查。** 手里没有分国家的资金流。要用早年数据的几项没有运行，因为第一次检验已经叫停。

## 3. Standard panels

计划第 8 节要求 P1、P4 和 P8。既然停了，就没有再画新图。

- **P1 信号和输入核对：** 指早年数据的两项检查，`history_complete` 和 `index_matches_monthly`。没有运行，第一次检验已经叫停。第一次检验的 188 个月，每个月都有信号。
- **P4 事件、状态和随时间的变化：** 只数了各种状态有几个月，见第 4 节。没有按状态算收益，计划不允许。
- **P8 是不是重复：** 已经在检验里。看价格的规则就是对照，美元没有胜过它。更严的那个对照（公式 2）属于第二次检验。
- **P2、P3、P5、P6：** 没有用，理由写在计划里。

**事后看的：两个信号有多像**（`switches.json`，知道结果以后才数，里面没有收益）

| 看价格的规则拿 | 美元规则拿国外 | 美元规则拿美国 | 合计 |
|---|---|---|---|
| 国外 | 59 | 19 | 78 |
| 美国 | 36 | 74 | 110 |
| 合计 | 95 | 93 | 188 |

188 个月里有 133 个月（71%）站在同一边。两条毫不相干的规则，在国外的月数也是 95 和 78 的话，碰巧站在同一边的大约有 94 个月（50%）。

## 4. Failure conditions

这里只数月份。没有看过任何一种状态下的收益。

| 条件 | 188 个月里有几个月 | 其中规则拿着五国的 |
|---|---|---|
| `dollar_rally`：美元急涨 | 27 | 1 |
| `equity_bear`：熊市 | 12 | 4 |
| `zero_rates`：美国利率接近零 | 105 | 49 |

- **美元急涨**有 27 个月，其中 26 个月规则拿着美国股票，本来就是这样设计的。这样做有没有代价，没有看。
- **熊市**只有 12 个月，太少，什么也说不了。
- **利率接近零**占了一半以上。这里只看了美国的利率，别国还有没有降息的空间没有查。如果没有，这些年就不是好的试验场。这是检验的局限，不是结果。
- **出口公司的利润、外国基金落袋、本国货币不跟着美元指数走：** 查不了，没有分国家的数据。
- **其实就是价格自己的趋势：** 最担心的就是这一条。第一次检验没有给出排除它的理由，因为看价格的规则至少一样好。能把两者分开的是第二次检验的公式 2。

## 5. Spec choices

没有。不会有检验规格、基金规则或门槛，底仓也不改。

## 6. Economic case

- **谁付钱：** 没有找到一直在付的人。**压力和痕迹：** 没有查。**收益：** 不比单看价格好。
- **唯一对得上的一段是德国。** 德国央行 1986 年的年报（51 到 53 页）说，外国人那年净买进 160 亿马克的德国股票，其中 65 亿在第一季度，“主要来自国内的投资者”。
  股价四月中旬见顶，年底比一年前高 5%。所以大约 95 亿是第一季度以后买的，而价格从四月中旬起在跌：晚来的买盘没有把价格托住。年报给的原因是马克自己涨了，要和外国竞争的公司利润受伤。
- **同一年也有反例：** 国际清算银行 1987 年的年报（45 页）说，美国投资者 1986 年年中以后净卖出外国股票，一部分原因是要把汇率上赚的钱落袋。不过年报说卖得最多的是日本股票，日本不在这五国里。
- 这些数字来自机器识别的扫描件，写这一页时又和识别出的原文对过。
- 怀疑的人会说：买得慢、又可以等的人，不算付钱的人。五个国家里没有听说谁是被迫的。

## 7. Predictive looks

Predictive looks: 1

2026-12-24 运行一次，数据截止 2021-12-31，归在 `macro_regime` 一类，按计划做单边检验。账本里放相关系数的那一栏，这里放的是 $b$。

| 检验 | 问题 | 统计量 | t | 单边 p | 同类校正后的 p | 样本 | 账本 |
|---|---|---|---|---|---|---|---|
| P7-1 | 美元跌了以后，五国下个月是不是胜过 SPY，扣掉成本，并且胜过看价格的规则 | $b$ 每月 0.515%；扣掉成本后每年 1.41 个百分点 | 1.42 | 0.077 | 0.26 | 188 个月 | 113 |
| P7-2 | 同一个问题，用本国货币，1979-01 到 1996-03 | 没有打开 | | | | | 无 |

**第二个人的核对（2026-12-24，结果出来以后）。** 他们照计划自己写程序，从数据湖里同一批清洗过的文件重算了第一次检验：扣掉成本后是 1.408 和 1.572，存下的是 1.409 和 1.571；
t 是 1.42 和 1.56；在国外的月份和换仓次数一样，两个条件的结论也一样。这只核对了算术，不是新的检验，账本没有加行。

**以后的卡要算进去的次数：** IDEA-051 申报的 12 个版本、它的一次改正重算、再加这一次，一共 14 次。

## 8. Conclusion

Recommendation: close
Reason: The plan went on only if the dollar rule gained after costs and beat a three-month price rule on the same months. It gained 1.41 points a year (t 1.42) and the price rule 1.57 (t 1.56), five funds against SPY, 2006-05 to 2021-12, so the second condition fails and look 2 is not opened.
Concluded: 2026-12-24
Lead decision: close (lead, 2026-12-24). On five funds, 2006 to 2021, the dollar told us nothing that prices did not. This follows the rule written down before the run and is no proof that there is no effect: both t values are below 1.65 and the two rules are closer than the noise. It says nothing about emerging markets and nothing about 1979 to 1996, which stay unread. The price rule was the yardstick and is not a discovery: whoever wants it needs a new card that counts this look.

## 9. Failure review

### Where it failed

- **决定结果的是收益这一环的第二个条件：** 美元要比价格做得更好。线是每年 1.57 个百分点，规则做到 1.41。
- **第一个条件满足了：** 扣掉 0.14 的成本，1.41 还是大于零。成本没有决定什么，两条规则付的都是 0.14。
- **前面一环从一开始就弱：** 计划里已经写明，没有找到美元跌了以后非买不可的人。

### Why, in the data

- **两条规则常常说同一件事。** 188 个月里有 133 个月站在同一边，毫不相干的话大约是 94 个月。不一样的时候，只有美元规则在国外的有 36 个月，只有看价格的在国外的有 19 个月。
  美元一跌，外国基金折成美元的价格同时就涨，所以“美元跌了”和“五国涨得多”有一部分是同一件事看了两次。占多大一部分，没有算。
- **美元要多出来的好处，只能来自另外 55 个月。** 按存下的数，合起来每年反而少 0.16 个百分点，这个差和零分不开。是哪几个月决定的，没有看，计划不允许拆开结果。
- **对这么大的效果来说，年份太短。** 误差大约是 1.1 个百分点，188 个月里，每年不到 1.8 个百分点的好处和零分不开。两条规则都不到。
- **想法需要的环境也许不够多。** 188 个月里有 105 个月美国利率接近零。如果别国也这样，就没有多少变松的空间；别国的利率没有查。
- **没有逐段去看最差的时候。** 这张卡的计划不允许画收益曲线、列月份或按年份拆开。这是这次复盘的局限。

### Scope comparison

想法事先定死的选择有：用什么触发（美元）、13 周、五个富国、用美元计价的基金。只比较了第一项，因为计划只允许一条规则和一把尺子。月份、基金和成本都一样。

| 用什么触发 | 扣掉成本后，每年几个百分点 | t | 在国外的月数 | 换过几次 |
|---|---|---|---|---|
| **美元 13 周里跌了（这张卡）** | **1.41** | **1.42** | 95 | 42 |
| 五国最近三个月比 SPY 涨得多 | 1.57 | 1.56 | 78 | 43 |

这不是排名，两者只差 0.16 个百分点。没有试过别的周数、国家或基金，也不该在这些年份上再试。

### What to add

1. **一个不得不动手的付钱人。** 机制：新兴市场里借了美元的公司，美元一涨，按本国货币算的债就变重，只能收缩；美元跌了才喘得过气。付钱的是被迫卖出或收缩的公司，还有借钱给它们的人。
   国际清算银行第 695 号工作论文在新兴经济体的投资里看到了这一面。什么能推翻它：美元跌了以后，美元债多的国家，股票并不比美元债少的国家好。
   **要的数据：** 很多新兴市场用本国货币算的长期股票收益，还有各国的美元债和它们公布的日期。数据湖里两样都没有，只有少数几个市场的股指期货，最早从 2011 年开始（只看了日期）；用美元计价的基金又会像这次一样把汇率混进来。
2. **在这些数据上没有别的可做。** 换周数、换国家、把年份拉长，都是把同一个想法再挑一遍。看价格的规则也不是候选，它是当尺子选的，t 只有 1.56。

以后的新卡是看过这个结果才想出来的，要连到这张卡，并把这次检验算进次数。
