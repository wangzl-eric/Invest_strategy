# EDA — IDEA-119 the dollar as the safe part when shares and Treasuries move together

*2026-12-28 · goal G316 · **检验没有运行。** 研究主管在打开封存数据以前叫停了这张卡 · 计划：[eda_plan.md](eda_plan.md) · 数月份：[months.json](months.json)（count_months.py） · 叫停以后重看用过的年份：[seen_years.json](seen_years.json)（seen_years.py） · 笔记本：[eda.ipynb](eda.ipynb)*

**结论：关掉一种做法，就是月底看一次信号、定下来拿一个月。** 2006 年 2 月以来，股票和国债（用基金 IEF）有 36 个月一起跌，美元在其中 28 个月是涨的。可是月底看一次信号，看不出下个月会不会一起跌，所以没有办法这样照着换。一个月里每天更新的信号没有试过，这里不说它行还是不行。封存的美元价格没有打开，换来换去的做法也没有算。

下面说的“同跌”，是一个月里股票（SPY，算股息）和十年期国债（算利息）都亏钱。“信号”是最近 63 个交易日里两样的日收益相关系数大于零，前一天晚上就能知道。

**看了哪些年。** 1993 到 2005 年只用了股票和国债，没有打开任何美元价格，这段美元期货继续封存。2006 年 2 月到 2025 年 9 月是想法的来源，早就看过，不能再当证据。

## 1. Economic logic

卡片的说法：股票和国债同涨同跌的时候，国债护不住股票，美元能，所以避险的那四成应该从国债换成美元，等两样分开再换回来。

这句话里有两件事。第一件是同跌的时候美元涨，在看过的年份里大体是这样：国债用基金 IEF 算，36 次里涨了 28 次，平均涨 1.48%，利息没算。下面的国债都用十年期收益率算，少一次，是 35 次。第二件是我们在上个月底就知道该换了，这一件在数据里看不到。在这种做法里，没有第二件，第一件就用不上。

## 2. Implications: results

<!-- eda-checks:start -->
| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `enough_months` | trace | there are enough joint falls to ask | fewer than 20 | holds — 20 if the coupon runs by days: 1998-07 is a fall by convention only | joint_falls 21 |
| `money_goes_where_rates_rise` | who | in joint falls US rates rise more than abroad | in fewer than half of the joint falls | undecided — not run: the lead stopped the card before the reserved years were opened |  |
| `state_marks_the_months` | pressure | joint falls are more frequent when the state is on (1993-06 to 2005-12) | not more frequent | holds — in this stretch only; see state_warns_in_the_seen_years | share_on 0.193, share_off 0.074 |
| `dollar_rises_in_joint_falls` (P7) | returns | the long dollar future earns when both fall | section 5, lines A to C | undecided — not run: the lead stopped the card before the reserved years were opened |  |
| `switch_beats_60_40` (P7) | returns | dollars in place of Treasuries while the state is on beats 60/40 | section 5, lines D to F | undecided — not run: the lead stopped the card before the reserved years were opened |  |
| `switch_beats_cash` (P7) | returns | the dollar, and not only leaving Treasuries, makes the difference | section 5, line D | undecided — not run: the lead stopped the card before the reserved years were opened |  |
| `switch_beats_always_dollar` (P7) | returns | the switch beats the same mix with dollars held all the time | section 5, lines D to F | undecided — not run: the lead stopped the card before the reserved years were opened |  |
| `state_comes_late` | failure:stock_bond_corr_positive | the 63-day window turns after the damage | shown, decides nothing | holds — seen years, 2006-02 to 2025-09 | joint_falls 35, state_off 24 |
| `others_raise_faster` | failure:other_central_banks | the dollar falls when others raise rates more than the US | shown, decides nothing | undecided — not run: the lead stopped the card before the reserved years were opened |  |
| `inflation_left_to_run` | failure:high_inflation | a central bank that lets inflation run weakens the dollar as well | cannot be read in these years | undecided — cannot be read in 1993 to 2005; not run: the lead stopped the card before the reserved years were opened |  |
| `share_crash` | failure:equity_bear | in a deep fall of shares Treasuries protect again and the switch has sold them | cannot be read in these years | undecided — cannot be read: the state was almost always off from 2000-09 to 2002-10; not run: the lead stopped the card before the reserved years were opened |  |
| `all_three_fall` | failure:trust_in_the_us | trust in the US itself is lost: all three fall | shown, decides nothing | undecided — seen years only; not run: the lead stopped the card before the reserved years were opened | seen_years_dollar_lost_over_1pct 1, months 2022-12 |

*Post hoc (added after the plan; not primary evidence):*

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `state_warns_in_the_seen_years` | pressure | the state also marks them in the years the idea comes from, in both parts | on and off differ by less than 5 points in either part (line set after the count) | **refuted** — percent of months in which both fell | on_2006 12.5, off_2006 10.8, on_2022 32, off_2022 30 |
<!-- eda-checks:end -->

表里 undecided 是没有运行。`state_warns_in_the_seen_years` 是叫停以后才加的一行，它的 5 个百分点也是看过数以后才定的。

## 3. Standard panels

没有画。P1、P4、P8 都要用封存的美元期货，那段数据没有打开。

**时间上的两点。** 看相关系数的两种和看十年期利率的两种，用的都是当天晚上的十年期利率，市场上当天看得到，美联储第二天才登出来。通胀用的是后来修订过的数，不是当时公布的那一版。

## 4. Failure conditions

- **信号来得太晚：** 看过的年份里就是这样，35 次同跌有 24 次信号没有亮。
- **三样一起跌：** 看过的年份里，同跌的月份美元跌超过 1% 的只有 2022 年 12 月一次。
- **别国加息更快、放任通胀、股市大跌时国债重新有用：** 没有查。

## 5. Spec choices

没有。不会有检验规格、基金规则或门槛，底仓也不改。

## 6. Economic case

付钱的人说得通：混合基金按章程要拿着固定比例的国债，国债护不住的时候也得拿着。缺的是我们凭什么比他们早知道。一个月看一次的话，现有的几种预警都没有这个本事。

## 7. Predictive looks

Predictive looks: 0

以后的卡要算进去的次数：九种预警（对同跌的日期，没有按另外八种预警算过收益；按这张卡自己的信号，看过美元和国债的平均涨跌），再加固定拿两成美元的组合在用过的年份上的三段比较，国债用 IEF 和用十年期收益率各算了一遍。

## 8. Conclusion

Recommendation: close
Reason: This closes one form only: a switch set at the month's end and held for a month. With a state read once a month, joint falls are not told beforehand. In 2006 to 2021 both fell in 12.5% of the months with the state on and 10.8% with it off, since 2022 in 32% and 30%. By a rough sum over two different spans the money moved from Treasuries to dollars wins 53 points in the joint falls and gives back 54 in the other months (sums over the 83 months with the state on), so a pass would most likely have had to come from the dollar's climb of 1995 to 1997. RES-003 was not opened and the switch was not computed.
Concluded: 2026-12-28
Lead decision: close (lead, 2026-12-28), before the reserved years were opened. That the dollar rose in most joint falls since 2006 stands. It is a fact of the same month and gives no rule. This is no proof that a dollar part is useless, and a state updated during the month was not tested.

## 9. Failure review

### Where it failed

- **断在“上个月底就知道”这一环。** 信号一个月只看一次。亮着的月份，应该比没亮的时候更常同跌。2006 到 2021 年是 24 个月里 3 次（12.5%），没亮时 167 个月里 18 次（10.8%）。2022 年以后是 25 个月里 8 次（32%），没亮时 20 个月里 6 次（30%）。
- **两段合起来看会上当。** 合起来是 22% 对 13%，像是有用。其实只是 2022 年以后信号亮得多，同跌也多。两段各自看，看不出差别。不过亮着的月份少，十来个百分点的差别也排除不了。
- **粗算下来，赚的和还回去的差不多。** 假设美元像 2006 年以后那样，同跌的月份平均涨 1.48%，别的月份平均跌 0.15%；国债用 1993 到 2005 年信号亮着时的数，同跌的月份亏 1.85%，别的月份赚 0.65%。那么换过去的那一份钱，16 个同跌的月份一共多赚 53 个百分点，另外 67 个月一共少赚 54 个。这是拿两段年份拼起来的粗算，不是检验结果。

### Why, in the data

- **漏掉的多数离零很远。** 24 次漏掉的同跌，前一天晚上的相关系数从 -0.15 到 -0.70，其中 20 次低于 -0.20。别的线没有试过。
- **同跌多半只有一个月。** 35 次里有 30 次，上一个月并没有同跌。63 天的窗口说的是过去三个月，一个月又只看一次，等下次再看，这个月已经过去了。一个月里每天看会不会早一些，没有查。
- **2022 年最清楚。** 一共七次。1 月、2 月、4 月、6 月都漏了，前一天晚上的相关系数是 -0.42、-0.29、-0.15、-0.16；信号 7 月起才亮，第一次赶上同跌是 8 月，也只有 0.07。
- **美元帮上忙的时候，多半信号没亮。** 漏掉的 24 次里美元涨了 19 次，平均涨 1.54%；抓到的 11 次里涨了 9 次，平均涨 1.29%。涨得最多的 2008 年 10 月（8.0%），信号是 -0.70。
- **只有股票跌的时候，美元也常涨。** 国债没有一起跌的有 41 个月，美元涨了 27 个，平均涨 0.92%。所以同跌时美元涨，不是同跌才有的事：股票单独跌时也常涨。
- **有一段它像是有用的。** 1993 到 2005 年，信号亮着时 83 个月里同跌 16 次（19%），没亮时 68 个月里 5 次（7%），差距大约是误差的两倍。1998 年 7 月那次只差在利息怎么算，去掉它是 15 次。三段里只有这一段分得开，后面两段都没有重复出来。

### Scope comparison

事先定死的选择有两个：用什么当预警，要不要一直拿着美元。

**同样的 35 次同跌，换九种预警，都是一个月看一次。** 百分数是这种月份里有多少同跌，亮着应该明显比没亮高。

| 预警 | 2006 到 2021 年：亮 / 没亮 | 2022 年以后：亮 / 没亮 |
|---|---|---|
| **63 天相关系数大于零（这张卡）** | 12.5% / 10.8% | 32.0% / 30.0% |
| 十年期利率 63 天里升了 0.5 个百分点以上 | 10.5% / 11.0% | 36.4% / 29.4% |
| 十年期利率 63 天里升了 | 12.5% / 9.7% | 34.5% / 25.0% |
| 国债过去 12 个月不如现金 | 7.5% / 12.9% | 31.6% / 28.6% |
| 联邦基金利率 126 天里升了 0.75 个百分点以上 | 0.0% / 11.4% | 42.9% / 25.8% |
| 21 天相关系数大于零 | 16.7% / 9.9% | 26.9% / 36.8% |
| 上个月刚同跌过 | 4.8% / 11.8% | 28.6% / 32.3% |
| 通胀高于 4% | 10.5% / 11.0% | 42.1% / 23.1% |
| 通胀高于 3% | 10.3% / 11.2% | 38.7% / 14.3% |

- **一个月看一次，没有一种在两段里都管用。** 2022 年以前只有 21 天的相关系数看着有点用，亮着时多约 7 个百分点，可那只是 30 个月里的 5 次，2022 年以后又反过来了。
- **2022 年以后分得开的，说的是同一轮加息和通胀。** 一段行情证明不了一条规则。
- “国债不如现金”和“上个月同跌”用的是月底最后一个收盘，别的都是前一天晚上。

**一直拿两成美元，不看信号。** 60% 股票、20% 国债、20% 美元，对比 60/40。夏普都先扣掉现金利息，按月算；美元用广义美元指数，两国利差没有算进去，也没有扣成本。

| 年份 | 60/40 | 60/20/20 |
|---|---|---|
| 2006-02 到 2025-09 | 0.72 | 0.78 |
| 2006-02 到 2021-12 | 0.90 | 0.90 |
| 2022-01 到 2025-09 | 0.21 | 0.38 |

多出来的全部来自 2022 年以后。一直拿着就是多一种资产。这里只看了夏普，没有算回撤，跌得深的时候有没有帮上忙说不了。

### What to add

1. **每天收盘更新一次状态，用快和慢两种信号，看很多种资产。** 这是负责人 2026-12-28 指的方向。猜想的机制（没有量过）：市场怕的从“经济变差”变成“利率往上走”，股票和国债才会一起跌。设想是，这个转变会先在每天的价格里留下痕迹，利率、美元、商品、股票都有份。快信号看最近几天，早一点发现；慢信号看几个月，少一点误报。跌得比一周还久的，就有机会在半路上认出来。
   付钱的还是按章程死拿国债的基金，它们守的是比例，不管状态变没变。这个做法没有试过，不知道行不行。要另开一张新卡，先交计划再看数，并且在至少两段分开的年份里都管用才算数。
   一个月看一次的预警没有候选：九种在 2006 年以后的两段里都没有做到。
2. **封存的美元期货留着。** 这张卡没有看过 1993 到 2005 年的任何美元价格，留给用得上它的设计，比如上面这个做法最后的一次验证。
3. **一个月看一次的预警，不要在这些年份上再换窗口、换门槛。** 九种已经看过，再挑下去，挑出来的只会是 2022 年的样子。

以后的新卡是看过这些数才想出来的，要连到这张卡，并把第 7 节的次数算进去。
