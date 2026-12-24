# EDA — IDEA-115 profitable companies instead of the whole market

*2026-12-24 · goal G289 · 盈利因子 1993-01 到 2025-07，QUAL 2013-07-19 到 2025-09-30 · 计划：[eda_plan.md](eda_plan.md)，读数据以前提交（4596f897） ·
笔记本：[eda.ipynb](eda.ipynb) · 页面：[2026-12-24_IDEA-115_高盈利公司_数据探索.html](2026-12-24_IDEA-115_高盈利公司_数据探索.html)*

**事先约定只看一次的检验，已经做了**（2026-12-24，第二个读者在探索提交以后运行，账本第 111 行，见第 7 节）：2014-08 到 2021-12，QUAL 平均每年比同样风险的
标普 500 多 0.44 个百分点，t 0.50，什么都不支持。2022 年以后的领先不在检验里，也没有算平均；只有写检查时误印过一次 2022 年的合计，提交前已删。除第 7 节以外，图、表和笔记本里都没有 QUAL 平均、每年或累计的领先。

## 1. Economic logic

谁付钱：追故事、买彩票的人，把不赚钱的公司买贵了；很多基金不能卖空这些公司，所以价格能贵很久。恐慌时这些钱先撤，回到自己能养活自己的公司。
要赚到这笔钱，得站在他们对面：买赚钱的，同时卖空不赚钱的。

数据怎么说：这笔钱在长短两边都做的因子里看得到，在只能买的基金里几乎看不到。QUAL 每月涨跌的 96.9% 是大盘，盈利因子每多赚 1%，它只多涨 0.125%。
链条断在“痕迹”这一环：付钱的人还在，但 QUAL 没有站在他们对面。

## 2. Implications: results

> Which day: the monthly FRED series read by the survey are set by the month they describe (same-month facts, never a rule); `rates_rising` and the bill rate by the known day.

<!-- eda-checks:start -->
> **Chain links refuted:** fund_holds_the_factor (trace), softens_the_base_book (returns).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `short_side_is_story` | who | The unprofitable side behaves like lottery stocks: it swings more than the market and moves with small growth firms | factor's market beta zero or above, or correlation with small growth minus small value zero or above | holds | beta -0.21, corr_story -0.556, months 300, corr_story_from_2003 -0.302 |
| `gains_in_a_panic` | pressure | Money goes to earning firms when the market falls | mean or median of the factor after its beta at or below zero in the market's worst tenth of months | holds — percent a month | months 39, raw_mean 2.7, raw_median 2.23, raw_above 0.846, after_beta_mean 0.98, after_beta_median 0.768, after_beta_above 0.615 |
| `fund_holds_the_factor` | trace | QUAL is on the other side of the overpriced firms: its return over the market moves with the factor | loading below 0.15, or the factor adds less than 5 points to the R2 of the active return | **refuted** | months 144, loading 0.125, t 3.49, factor_adds_r2 0.0847, factor_alone_r2 0.0736, market_r2 0.969, beta 1.01 |
| `not_just_technology` | trace | What moves QUAL against the market is profitability, not large technology firms | technology explains more of the active return than the factor and the factor adds less than 5 points to it | holds | tech_alone_r2 0.01, factor_alone_r2 0.0736, both_r2 0.0829, factor_adds 0.0729, tech_loading_before_2015_09 0.0319, tech_loading_after 0.0333 |
| `pays_beyond_2000_02` | returns | The factor pays after the market is taken out, across decades | without 2000-01 to 2002-12 the mean is at or below 1% a year | holds — percent a year | whole 5.76, whole_t 3.78, without_2000_02 3.6, without_t 3.07, mean_1993-99 2.29, mean_2000-09 7.58, mean_2010-19 2.99, mean_2020-25 5.27 |
| `softens_the_base_book` | returns | It changes what the base book fears: QUAL loses less than SPY of the same beta in the book's worst months | QUAL loses as much or more in at least half of them | **refuted** — percent a month | worst_months 14, share_QUAL_better 0.5, QUAL -3, SPY_same_beta -3.11, both_fell_months 25, both_fell_share_QUAL_better 0.36, both_fell_QUAL -4.33, both_fell_SPY -4.02 |
| `qual_against_same_beta` (P7) | returns | QUAL earns more than SPY of the same beta (P7-1) | mean at or below zero | undecided — percent a year, 2014-08 to 2021-12, before costs; a t below 1 supports nothing (plan, section 5, rule 6) | mean 0.443, t 0.502, months 89 |
| `junk_rally` | failure:bear_rebound | After a deep fall the weakest firms jump most, so the factor loses in a junk rally | mean of the factor in junk-rally months zero or above | holds — percent a month; months: 1998-09, 2001-04, 2001-11, 2002-10, 2002-11, 2003-04, 2009-03, 2009-04, 2009-05, 2009-07, 2011-10, 2019-01, 2020-04, 2022-07, 2022-10, 2023-01 | months 16, mean -1.65, median -2.04, after_beta_mean 0.103, spring_2009_sum -2.19, proxy_months 16, proxy_mean -1.62 |
| `mania` | failure:mania (not measurable) | Firms without profits lead for a year or more | factor above zero over both fixed stretches | holds — cumulated percent | 1998-10..2000-02 -40.7, 2020-04..2021-01 -1.83 |
| `dear_quality` | failure:dear quality (not measurable) | The holder pays for quality in advance | nothing refutes it here: no valuation in the lake | undecided — no valuation of the fund or of the factor's two sides in the lake | QUAL_value_loading -0.0636, t -3.82 |
| `rates_up` | failure:rates_rising | Dear, large, profitable firms are marked down when long rates jump | QUAL above SPY of its beta in the same months | holds — percent a month | months 18, QUAL_less_SPY -0.0096, median -0.169, factor_months 51, factor 0.592 |
| `after_publication` | failure:post_2021 | Known and bought, the gap closes: the factor pays less after 2013 | larger after 2013-07 than before | holds — percent a year | before 6.36, before_t 3.19, after 3.5, after_t 1.71, from_2021 7.51, from_2021_t 1.73 |
<!-- eda-checks:end -->

**照计划的规则读。**

| 计划第 5 节的规则 | 结果 | 是否碰到 |
|---|---|---|
| 1. 基金几乎不含盈利因子 → 关闭 | 含量 0.125，事先定的线 0.15；另一条线（多解释 5 个百分点）是过的，8.5 | **碰到** |
| 2. 去掉 2000–2002 就没有了 → 关闭 | 还有 3.60% 一年，是误差的 3.07 倍 | 没碰到 |
| 3. 含量值不到半个百分点，或者不能让底仓少跌 → 收窄 | 0.48 个百分点（按扣掉大盘以后的平均算是 0.72，不碰线）；14 个月里好一半 | 后一半碰到，但规则 1 先到 |
| 4. 因子和基金都站得住，底仓怕的东西也变了 → 继续 | 不成立 | 没碰到 |
| 6. 检验做了以后：平均为正但 t 不到 1 → 什么都不支持 | 一年 +0.44，t 0.50 | **碰到** |

- **0.125 离 0.15 不到一个误差**（误差约 0.036），线又是自己定的。所以不能说“真正的含量一定低于 0.15”。但按 0.2 算，一年也只值 0.8 到 1.2 个百分点（用因子原来的平均，或扣掉大盘以后的平均），
  放进底仓不到 0.02 个百分点，建议不会变。
- **97% 本身不是理由。** 分散买大公司的基金大多有九成以上由大盘决定。关闭的理由是含量值的钱太少，加上那一次检验看不出多赚。
- **恐慌月份的好处，去掉 2000 到 2002 年就不牢靠。** 大盘最差的 39 个月里，扣掉大盘平均 +0.98%。去掉那三年剩 28 个月：按整段的跟随度（−0.21）扣，平均 −0.21%，中位数 −0.20%；
  按去掉那三年以后重新算的跟随度（−0.12）扣，平均 +0.55%，中位数 +0.72%，误差 0.33。符号随扣法变。检验按写好的规则是“成立”，意思要打折扣。
- **`rates_up` 几乎没有内容。** 18 个月平均 −0.01%，中位数 −0.17%：方向和说法一致，大小等于零。
- **`mania` 的“成立”几乎全靠 1998–2000 年**（−40.7%）；2020–21 年只有 −1.8%。

## 3. Standard panels

数字在 `results.json`（`survey.py` 算的）。因子的收益不占本金，不再减现金，没扣成本；大盘和基金都高出现金。

- **P1 signal and input audit：** 因子 391 个月、8,201 天，QUAL 3,069 天，没有缺口。因子每天的数连乘成月，和它自己的月数据最多差 0.17 个百分点。
  标普 500 基金和 French 的大盘，每月相关 0.987：一段比较里用了两家数据，大盘这一项对得上。
- **P2 linear relation：** QUAL 对大盘、盈利、大小、贵贱四项回归，144 个月（2013-08 到 2025-07）：盈利 0.125（3.5 倍误差），贵贱 −0.064（−3.8 倍），
  对大盘的跟随度单独算是 1.006。月份改成从第十个交易日算起是 0.126，每天的数据是 0.103，所以不是月末造成的。
- **P3 tails：** 因子月波动 2.68%，偏度 −0.39，超额峰度 9.5（大盘 1.10）。超过三倍波动的 8 个月全在 1999–2002 年；最差 2000-02，−18.9%，最好 2000-11，+13.0%。
- **P4 events, regimes and change over time：** 含量三年一算，在 0.05 到 0.28 之间；2018 到 2020 年高过 0.15，后来又掉下去。指数换规则以前（25 个月）0.206，以后（119 个月）0.118。
- **P8 redundancy：** 因子和小公司因子的相关 −0.55，便宜公司 +0.34，少投资的公司 +0.25，动量 +0.04，大盘 −0.35。
- **P5、P6：** 不用（没有排名，没有期货）。

**同样 10% 波动放在一起**（1993-01 到 2025-07，调整用的是整段波动，只为显示）

这张表不比高低，因为：盈利因子是多空组合、没扣成本、不能直接买，放在一起只为看形状。

| | 夏普比率 | 最大回撤 | 大盘最差一成月份的平均 |
|---|---|---|---|
| 大盘 | 0.59 | −38.2% | −5.33% |
| 盈利因子 | 0.42 | −44.3% | +2.91% |
| 盈利因子，扣掉大盘 | 0.66 | −42.5% | +1.13% |
| 同上，去掉 2000–2002 | 0.56 | −45.6%（前后两段接起来的，只作参考） | +0.87% |

最后一行的 +0.87% 就是上面那个 +0.55%（重新算跟随度，同样 28 个月）放大到 10% 波动以后的数。

**事后加的（不在计划里）：** 八次大盘下跌的对比、和债券黄金美元商品的相关、因子和信用利差谁先动、五只基金的含量对比、底仓里标普 500 基金占多少。
这些都是同一个月里的事，没有算过状态之后的收益。

**第二个读者加的（也是事后）：**

- **因子的另一段大赚是 2021 年一年（+27.3%）。** 去掉 2000–2002 年还有 3.60%，再去掉 2021 年是 2.93%（t 2.6）；2013-07 以后去掉 2021 年只有 1.92%（t 1.0）。
- **含量换一种取法。** 上面的“大小”取自三因子文件；换成和盈利因子同一个文件里的，含量 0.131（t 3.6），多解释 9.5 个百分点。还是在 0.15 以下。
- **改正一处读取。** 原来的 `reference_months` 把十年期国债收益率（DGS10）从 1991 年读起，1991、1992 年是留给别的检验的年份；用到的只有 1992 年 12 月一个数
  （算 1993 年 1 月的变动），没有印出来。现在从 1993 年读起，相关从 −0.143 变成 −0.146（390 个月）。

- 大盘跌 15% 以上有 8 次：因子原来的收益 7 次为正，扣掉大盘 6 次为正；2000–02 年一次就 +79.8%，2018 年底 −2.0%，2020 年春天 −8.6%。
- 通胀高于 3% 的 114 个月平均 +0.90%，其余 +0.31%，误差约 0.3；一共比了 14 组，不能当真。
- QUAL 上市后标普 500 跌 10% 以上有 6 次，它和同样风险的标普 500 比，3 次少跌、3 次多跌；2022 年 −27.3% 对 −24.3%。

## 4. Failure conditions

| 条件 | 看到了吗 | 数字 |
|---|---|---|
| 垃圾股反弹 | 看到，但几乎全是大盘涨得快 | 16 个月平均 −1.65%；扣掉大盘 +0.10%。2009 年春天三个月合计 −2.2% |
| 狂热 | 看到一次大的 | 1998-10 到 2000-02 −40.7%；2020-04 到 2021-01 −1.8% |
| 好公司已经太贵 | 看不了 | 手里没有估值；只知道 QUAL 略偏向贵的公司（−0.064） |
| 利率上升 | 几乎没有 | 18 个月平均 −0.01%，中位数 −0.17% |
| 论文发表以后变小 | 变小了 | 扣掉大盘一年 6.36% → 3.50%（1.7 倍误差），再去掉 2021 年是 1.92%（1.0 倍）；2021 年起 7.51%（1.7 倍误差），去掉 2021 年是 3.3%（0.8 倍） |

## 5. Spec choices

不写检验规格。真要写，下面几处要先定：比较对象必须是同样风险的标普 500，不是标普 500 本身；跟随度用前一天能知道的过去一年；含量按月算，也要按每月第十个交易日再算一次。
那一次检验已经做过（第 7 节），不能换个窗口再做。

## 6. Economic case

含量乘上因子的平均：0.125 × 3.87% ≈ 0.48% 一年，只算股票那部分钱，没扣成本，用的是 1993 年以来的平均；只用 2013-08 以后的平均是 0.45%。
比较对象是同样风险的标普 500，所以更对得上的是扣掉大盘以后的平均：0.125 × 5.76% ≈ 0.72%。两个数都写，范围 0.5 到 0.7。

- 60% 股票、40% 国债的组合：全部换掉，一年约 0.29 到 0.43 个百分点。
- 底仓（M-010，记录里的持仓）：标普 500 基金平均占 1.7% 的钱，一年约 0.008 到 0.012 个百分点；前一个数按 10% 波动放大后约 0.036。
- 底仓 2014 年以后最差的 14 个月里，12 个月国债在跌。换一只股票基金碰不到这个问题。

## 7. Predictive looks

Predictive looks: 1

P7-1，账本第 111 行，训练期到 2021-12-31，按提交过的计划原样运行一次（计划 4596f897，程序 709bf7e0，都没有改过）。另写一段程序从原始价格重算，结果相同。

问的是：每个月底用过去 252 个交易日的跟随度，QUAL 下个月比同样风险的标普 500 多赚多少。没扣买卖成本，差额按原来的波动。

| | |
|---|---|
| 月数 | 89（2014-08 到 2021-12） |
| 平均 | 每月 +0.037%，一年 +0.44 个百分点（误差 0.88） |
| t | 0.50；Newey-West 三期 0.56；单边 p 0.31，家族校正后 0.51（10 个） |
| 差额的波动 | 一年 2.4% |
| 每年 | 2014 +0.8 · 2015 +4.1 · 2016 −2.7 · 2017 +2.2 · 2018 −1.3 · 2019 +2.4 · 2020 −1.0 · 2021 −1.2 |
| 去掉哪一年会变 | 去掉 2015 年是 −0.12；去掉别的任何一年都还是正的，最高 +0.94（去掉 2016 年，t 0.95） |
| 累计差额最深的回落 | −4.3% |
| 标普 500 最差的 9 个月 | 平均每月 −0.07% |

读法是计划第 5 节第 6 条：平均为正但 t 不到 1，什么都不支持。它也没有证明多赚是零：误差 0.88，一年 0.5 到 0.7 个百分点在这么短的时间里本来就看不出来。

## 8. Conclusion

Recommendation: close
Reason: 买不赚钱公司的人确实付了钱（因子扣掉大盘 1993 年以来一年 5.8%，去掉 2000–2002 年还有 3.6%），但只能买的 QUAL 有 97% 是大盘，含量 0.125，一年约值 0.5 到 0.7 个百分点，放进底仓约 0.01；底仓最差的 14 个月里它好一半、差一半；那一次检验（2014-08 到 2021-12）一年 +0.44，t 0.50，去掉 2015 年就是负的。
Concluded: 2026-12-24

Lead decision: close (lead, 2026-12-24). The buyers of unprofitable companies do pay, but a fund that can only buy collects little of it: QUAL holds about an eighth of the factor, worth 0.5 to 0.7 points a year on the stock money and about 0.01 in the base book, and it fell a little more than SPY in spring 2020 and in 2022. The one declared look supports nothing (+0.44 points a year, t 0.50, negative without 2015). The base book does not change. The loading of 0.125 is less than one standard error below the line of 0.15 that the plan drew, so the close does not rest on that line: at 0.2 the swap would still be worth under 0.02 points in the book. Neither idea in section 9 is carded now: the second needs data the lake does not have, the first has the same weakness until someone shows that the S&P 600 fund holds more of the factor than QUAL does.

**什么时候重开：** 拿到“大公司里赚钱的那一边”单独的收益（French 库的大小×盈利组合，免费，库里还没有），而且它扣掉大盘以后在 2000–2002 年以外也赚钱；
或者底仓将来放很多股票，半个百分点变得值得。

**检验的结果为正也不能证明这张卡**，因为 QUAL 和大盘不同的部分有 84% 既不是盈利因子，也不是大小和贵贱。

## 9. Failure review

### Where it failed

断在“痕迹”一环，`fund_holds_the_factor`：QUAL 对盈利因子的含量 0.125，事先定的线是 0.15（2013-08 到 2025-07，144 个月，3.5 倍误差）。大盘一项就解释了 96.9%。
第二处是 `softens_the_base_book`：底仓最差的 14 个月，QUAL 平均 −3.00%，同样风险的标普 500 −3.11%，好坏各 7 个月；股债一起跌的 25 个月里只有 36% 更好（−4.33% 对 −4.02%）。
因子本身没有失败。
第三处是 `qual_against_same_beta`：没有被推翻，也没有得到支持（t 0.50）。

### Why, in the data

- **少了卖空的一边。** 盈利因子动起来像“大公司减小公司”（和小公司因子相关 −0.55），也和小成长股反着走（−0.56）。QUAL 只买大中型公司，那一边它够不着。这是推断：数据只给两边相减的一个数，没有分开的收益。
- **逐次看下跌。** QUAL 对同样风险的标普 500：2015 年 −9.7% 对 −12.9%，2018 年初 −9.9% 对 −10.0%，2025 年 −18.0% 对 −18.6%，这三次少跌；2018 年底 −20.3% 对 −19.2%，2020 年 −34.1% 对 −33.4%，2022 年 −27.3% 对 −24.3%，这三次多跌。
  三对三，分不出规律。2015 年那次在指数换规则前后，当时含量也高（0.21，但只有 25 个月）。
- **因子自己的避险也不牢靠。** 恐慌月份扣掉大盘的收益，去掉 2000–2002 年是 −0.21% 或 +0.55%，看跟随度怎么算；2018 年底和 2020 年春天两次都是亏的。所以就算基金含量更高，也不能指望它在下一次恐慌里救底仓。
- **底仓怕的是别的。** 最差 14 个月里 12 个月国债在跌；标普 500 基金只占底仓的 1.7%。

### Scope comparison

卡片一开始就选定了 QUAL。同样 144 个月，换成别的基金看同一把尺子。“好”是说在标普 500 最差的 14 个月里，比同样风险的标普 500 好。

| 基金 | 盈利因子含量（几倍误差） | 跟大盘动多少 | 由大盘决定 | 最差 14 个月的差：平均 / 中位数 | 好的比例 |
|---|---|---|---|---|---|
| 高盈利 QUAL（选定的） | 0.125（3.5） | 1.01 | 97% | −0.07% / −0.11% | 43% |
| 低波动 USMV | 0.174（2.8） | 0.72 | 79% | +0.31% / +0.39% | 57% |
| 红利 SCHD | 0.207（3.1） | 0.87 | 79% | +0.44% / +0.03% | 50% |
| 日用品 XLP | 0.379（3.8） | 0.59 | 48% | +0.77% / +1.08% | 64% |
| 科技 XLK | 0.037（0.4） | 1.13 | 82% | +0.17% / −0.53% | 43% |

别的基金含量更高，但它们首先是跟大盘动得少的股票，那是低风险股票的想法（IDEA-008，已经检验、不达标），不是这张卡的理由。14 个月也太少，不能拿来挑基金。
换尺子也一样：指数换规则以前 0.206，以后 0.118；到 2019 年 0.190，2020 年起 0.093。

### What to add

两个都没有检验过，是看了结果以后才想到的，算新想法，不能算这张卡的延续。

1. **小公司里用有盈利门槛的基金。** 标普小盘 600（IJR）对罗素 2000（IWM）。付钱的是把亏钱小公司当彩票的人，他们主要在小公司里，不用卖空也能避开。两只基金的价格都在手里。推翻它：两只基金的差距，跟着盈利因子动得不比 QUAL 的 0.125 多。标普 600 的盈利规则是凭一般了解写的，要先核对原文。
2. **先把大公司单独拿出来看。** 免费的大小×盈利组合，1993 年起，大公司里赚钱的一边对同样风险的大盘。它回答“不卖空到底剩多少”，不受基金年头短的限制。推翻它：去掉 2000–2002 年就没有了。需要下载，手里没有。
