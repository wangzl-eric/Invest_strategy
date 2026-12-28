# EDA — IDEA-120 每天收盘看一次市场状态，用多种资产

**到现在为止：** 两个分开写的程序对上了，开关不乱跳。多种资产的版本平均离场 19.4% 的钱，只看自己趋势的版本 13.2%。计划写明离场更多就不能替换，所以多种资产这一版已经不能取代只看自己趋势的版本。还没有人看过任何收益。

**第二次检验的结果怎么用，看收益之前写下（2026-12-28）：** 多资产版平均拿出 19.4% 的钱，自己趋势版 13.2%，按写在前面的规则它已经不能替换第二步。所以第二眼不管多好看，都只写成“一条线索”，不升级、不换规格、不进 spec；要接着做就是新卡、新计划。计划不改，两次检验照计划一起跑一次。

计划：[eda_plan.md](eda_plan.md) · 用到的下跌：[falls.csv](falls.csv) · 数据检查：[audit.json](audit.json) · 表的原始数：[table.json](table.json)

## 1. 数据（P1）

SPY、IEF、HYG、GSG、GLD 从各自第一天到 2021-12-31 没有缺一个交易日，开盘价没有零或负数，收盘价最多连续两天没动。单日涨跌超过自己波动 8 倍的只有两天：SPY 2007-02-27，HYG 2008-09-15，都是真实的大跌日。2015-06-30 的股票快状态另外照公式算了一遍，两边都是 −0.845347。

## 2. 开关多久变坏一次（2006-08 到 2021-12，3,883 个交易日，不含收益）

怎么看：每年变坏超过两次就算太吵，要停。八个开关最多的是 1.23 次，都没有超过。

| 开关 | 每年变坏几次 | 变坏的天数占比 |
|---|---:|---:|
| 自己趋势，股票，快 | 0.91 | 10.3% |
| 自己趋势，股票，慢 | 0.45 | 14.0% |
| 自己趋势，国债，快 | 0.65 | 10.4% |
| 自己趋势，国债，慢 | 0.39 | 19.0% |
| 多种资产，股票，快 | 1.23 | 17.8% |
| 多种资产，股票，慢 | 0.65 | 24.0% |
| 多种资产，国债，快 | 0.84 | 11.1% |
| 多种资产，国债，慢 | 0.58 | 23.0% |

计划里写的是没有趋势时每年 0.5 到 1.5 次。两个慢开关（0.45 和 0.39）比这还少。

| 做法 | 平均离场的钱 | SPY 每年交易 | IEF 每年交易 |
|---|---:|---:|---:|
| 自己趋势，每天看 | 13.2% | 13.8 次 | 13.2 次 |
| 自己趋势，月底看 | 13.0% | 11.7 次 | 11.5 次 |
| 多种资产，每天看 | 19.4% | 13.8 次 | 13.5 次 |

两种状态有 1,182 天不一样（股票 718 天，国债 502 天）。交易次数里约 12 次是每个月底固定的调整。

## 3. 两个程序

第二个程序的作者只看过计划。八个开关、十种做法的每日收益、四种主要做法每天的仓位和每一笔交易都一致，最大的差别小于 $10^{-14}$。比较时只打印差别，没有打印收益。

## 4. 看收益之前写好的程序

算五条线、每次下跌的表和 IDEA-086 旧曲线的程序，在看收益之前就写好了：第一套 [looks.py](looks.py) 和 [saved_gate.py](saved_gate.py)，第二套 [second_looks.py](second_looks.py)。计划没有写死的读法，两套都照 [look_rules.md](look_rules.md)。

每条线都有手算的例子，有会过的，也有不会过的。两套在四组编出来的价格上（[made_up.py](made_up.py)，不是真的行情），每个数都一致。真的收益还没有打开。没有主管书面放行的提交号，两套程序都拒绝运行。两套对不上，就不记账，也不显示任何数。

## Implications: results

<!-- eda-checks:start -->
| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `volatility_rules_must_sell` | who | in a fall, a rule that holds 10% divided by volatility has to sell shares | SPY's volatility is higher at the low in fewer than 26 of 37 falls | undecided — not run: waits for the written release of the looks |  |
| `selling_takes_weeks` | pressure | that rule sells in steps | median 5 sessions or less until half of its cut is made | undecided — not run: waits for the written release of the looks |  |
| `share_witnesses_lose_together` | trace | SPY, HYG and GSG fall together in falls of 60/40 | all three together in half of the 37 falls or fewer | holds — known when the plan was written, not an open check | falls 37, all_three_fell 29 |
| `treasury_witnesses_agree` | trace | in falls of IEF gold falls and commodities rise | either in half of the 42 falls or fewer | holds — known when the plan was written, not an open check; gold is little more than a coin | falls 42, gold_fell 25, commodities_rose 33 |
| `sideways` | failure:sideways | without a trend each switch turns bad about once a year | a switch turns bad more than twice a year | holds — eight switches, 2006-08 to 2021-12; 0.5 to 1.5 was expected | fewest_a_year 0.39, most_a_year 1.23 |
<!-- eda-checks:end -->

## 7. Predictive looks

Predictive looks: 0
