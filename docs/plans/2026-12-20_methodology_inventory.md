# 研究方法规则清单（G180，重塑方法论的第一步）

<!-- 2026-12-20: written by the researcher session of G180. Inventory only: no rule, gate, config or definition is changed. -->

> **主管的读法**（留给研究主管填写）

## 1. 给业主的摘要

**结论：规则确实是越加越长。去掉重复后一共 265 条，现在还有效的有 234 条，其中 46 条在别处有互相矛盾的说法，103 条没有任何程序检查。**

- **同一条规则到处写。** 92 条有效规则写在三个或更多地方，最多的写了 9 处。改一处，别处就成了旧话。
- **过时的规则还留着。** 21 条已被新决定替换，10 条没人再用，但文字大多还在。
- **有一本规则书不在清单上。** 研究员手册要求照做已停用的自动研究任务的提示词（约 7,800 词，在仓库外），里面还写着 20% 的事前线和每周三次试验。
- **大多数规则可以从十条原则推出来。** 我逐条归类：189 条能归到十条原则之一，45 条只是内部约定（第 6 节）。这是我的判断，可以逐条改。
- **合并不能自动做。** 26 条矛盾如果合并，会改变结果的含义，或改变由谁决定。第 5 节合成 10 个问题，要业主定。

形状今天已由业主定下（DX157）：一份短文件，决定变成历史，长度由程序限制。这里没有改任何规则、门槛、配置或定义。清单阶段没有写新文件；章程草稿随后写出，见 [怎么读](2026-12-20_methodology_reading.md)。

## 2. 怎么数的

读了这些：Notion 决定库 185 行（DX1 到 DX157，另有 28 条其他编号，只读）；研究哲学、CLAUDE.md、执行计划、门槛配置；`docs/guides/` 32 份指南（其中 14 份讲看板、券商接口和告警，没有研究规则）；7 个研究技能和工作方式技能；研究模板、预留窗口登记；6 份定过规则的设计文件；仓库外的研究员手册、报告格式和自动研究提示词；以及提交检查、命令行拒绝和审计的代码。

- **一行一条规则。** 同一规则写在几处，合成一行，"places" 记处数；所以没有单独的"重复"状态。
- **有效** = 最新决定仍支持它。**有矛盾** = 仍然有效，但另一处现行文字或代码说法不同。**已被替换** = 有更新的决定。**没人用** = 没有代码读它，也没有人照做。
- **有程序检查** = 不照做时有代码拒绝、报错，或由代码直接算出。只在本机提交时检查的也算，另在第 4.3 节说明。
- 行号对应主分支 `c0f83a32`。原文位置和说明在 [数据文件](2026-12-20_methodology_inventory.csv)。
- 185 行决定里，116 行定过本表的某条规则。其余 69 行是数据签收与采购、一次性的方向或试验选择、看板和工具、作息用量、外部材料，不是方法规则，不逐条列出。

**表 1. 现行规则的数量**

| 阶段 | 有效 | 原则 | 步骤 | 数字线 | 定义 | 报告格式 | 没有程序检查 |
|---|---|---|---|---|---|---|---|
| 想法与立论 | 16 | 5 | 6 | 3 | 2 | 0 | 6 |
| 探索分析 | 16 | 4 | 8 | 2 | 2 | 0 | 5 |
| 规格与事前检查 | 29 | 7 | 9 | 1 | 12 | 0 | 10 |
| 试验与结论 | 37 | 8 | 14 | 6 | 9 | 0 | 14 |
| 评审与门槛 | 28 | 5 | 7 | 13 | 3 | 0 | 4 |
| 组合 | 18 | 5 | 2 | 8 | 3 | 0 | 8 |
| 上线 | 9 | 5 | 2 | 2 | 0 | 0 | 6 |
| 数据 | 16 | 7 | 8 | 0 | 1 | 0 | 6 |
| 报告 | 31 | 3 | 5 | 1 | 1 | 21 | 17 |
| 团队流程 | 34 | 8 | 21 | 4 | 1 | 0 | 27 |
| **合计** | **234** | 57 | 82 | 40 | 34 | 21 | **103** |

## 3. 互相矛盾的地方

### 3.1 合并会改变含义的 26 条

**表 2. 合并前要先由业主定的矛盾**

| 题 | 两边的说法 | 涉及 |
|---|---|---|
| 训练年里能试几次 | 一边：每张卡最多三次预测查看，每次计数。另一边（DX136）：训练年随便试，不计数，只登记。计数代码（G133）没有合并，走后一条路的卡今天不能筛选 | R023、R031、R193 |
| 结论看哪段年份 | 筛选按全样本判；DX136 说只看 2022 年以后、只跑一次；描述性面板却已经可以读到 2025-09-30 | R025、R079、R083 |
| 只用真实数据（DX155、DX156） | 事前通过率、规则集校准、机器学习的对照、评审的置信区间和最终检查，仍然用人造市场或重抽样；把真实信号错开日期做对照，能不能留也没定 | R044、R081、R084、R100、R101、R107、R108、R121、R127、R139、R141 |
| 组合的风险目标 | 底仓历史回撤不超过 10%；别处写波动 10%、设计回撤 15% 到 20%、撑得住 25% 到 30% | R146、R147、R148 |
| 叠加层怎么算有用 | 一处说必须提高夏普，只降回撤不算；同一文件后写的一节说夏普、回撤、尾部一起看 | R157 |
| 正式评审几次 | 配置写三次，执行计划和两个技能写两次 | R131 |
| 波动率产品能不能用 | 决定说可以交易，配置仍把它们排除在核心池外 | R057 |
| 谁决定 | 数据签收：业主还是主管；不回复：等，还是五小时后按建议办；业主点名的目标：过不过事前线 | R045、R177、R232 |

### 3.2 只是旧文字没改的 20 条

按最新决定改文字即可，不改变结果。新文件生效时一起处理。

**表 3. 旧文字**

| id | 现行规则 | 哪里不一致 |
|---|---|---|
| R028 | 一张卡的探索分析最多跑两次 | 研究哲学（DX137）说要做到弄明白为止 |
| R039 | 正式试验前由第二个人按固定清单检查规格 | 立论指南写六项，技能和代码是七项 |
| R042 | 事前通过率至少 10% | CLAUDE.md、研究员手册的卡片表和自动研究提示词还写 20% |
| R046 | 研究数据到 2025-09-30 为止 | 快筛技能还写今天往前 18 个月；旧决定 D10 仍标为有效 |
| R050 | 新策略清单用评审规则集 4 | CLAUDE.md 写 2，照着写会被代码拒绝 |
| R074 | 每周最多一次正式试验 | 检查规格的技能和自动研究提示词写三次，团队设计写一到五次 |
| R105 | 机器学习结果要把样本内和样本外并排给出 | 仓库指南还只要样本外 |
| R134 | 佣金按券商的分级收费算 | 旧决定 D20 写固定收费，仍标为有效 |
| R145 | 主线是底仓，新信号看它给底仓加了什么 | 研究哲学的开头和执行计划还在讲单个策略的几条线 |
| R159 | 比较时统一到同样的波动和同样的回撤 | 机器学习页面要求用实际仓位，不缩放 |
| R162 | 报告短期和长期收益的比例，税不影响设计 | 没有报告在算，研究哲学第 6 节又按税调权重 |
| R176 | 只用核对并签收过的数据 | 数据规程说取数函数会拒绝未签收的数据，实际不会 |
| R190 | 不用 Stooq 数据 | DX121 准许存一份本地拷贝 |
| R214 | 有策略通过之前不做新的报告功能 | 后来按业主要求做了几个，没有决定宣布解冻 |
| R223 | 说法不一致时，以 Notion 最新决定为准 | 研究哲学的先后次序没有提 Notion；DX157 之后这条也会取消 |
| R226 | 谁做事谁更新 Notion | 研究员只能读，由主管写 |
| R228 | 一件事一个分支，从主分支开 | 执行计划还写从一个旧分支开 |
| R237 | 研究员用高档思考强度 | 手册里还有一段写研究步骤用最高档 |
| R239 | 用量由主管安排，到重置前用完 | 手册还让研究员自己看停工线 |
| R247 | 研究员照做自动研究提示词里的硬规则 | 提示词在仓库外，部分内容已过时 |

## 4. 其他发现

### 4.1 只写在一个地方的规则

- **仓库的规则文件里找不到的有 10 条**，只在决定记录或代码里：R056、R058、R088、R181、R219、R232、R239、R258、R261、R265。例如一次试验只用一家数据商（R181），最多日频、不用杠杆 ETF（R056），五小时默认（R232）。
- **只写在仓库外的有 26 条**（研究员手册、报告格式或自动研究提示词）：R004、R033、R045、R063、R084、R085、R086、R087、R105、R137、R146、R184、R189、R192、R193、R194、R195、R196、R204、R205、R206、R207、R208、R210、R241、R259。"只用真实数据"的四条（R084 到 R087）就在其中。

### 4.2 写在三处以上的规则

共 92 条。最多的是 R029（9 处）；R037（9 处）；R059（9 处）；R112（9 处）；R175（8 处）；R001（7 处）；R163（7 处）。机器学习流程指南和研究员手册几乎是同一份文字：指南 170 行实质内容里，137 行在手册里一字不差。手册后来加了一节，指南没有跟上（R105）。

### 4.3 业主说过、仍会被违反的规则

**表 4. 业主提过意见，程序管不住或只管住一部分**

| 业主要的 | 现在靠什么 | id |
|---|---|---|
| 说了开始就做完，不要每步停下来 | 只有文字 | R253 |
| 失败要查清楚，不要"否定，下一个" | 只有从 IDEA-094 起、探索分析关卡时有程序检查；筛选和评审失败没有 | R029 |
| 一个参数不行，不等于想法不行，要看相邻参数 | 只有文字 | R033 |
| 不要只看夏普 | 只有文字 | R091 |
| 每次回测放大看最差的三段 | 有工具，不做也没人拦 | R197 |
| 每个数字说明何时、怎样得出 | 只有文字 | R195 |
| 给业主看的页面用中文，图表编号 | 只有文字 | R205、R206 |
| 每个方法附上直觉 | 只有机器学习页面的生成器会检查 | R209 |
| 收益图用统一格式，公式附符号说明 | 有检查，但只在本机提交时跑，线上测试不跑 | R201、R204 |
| 不用人造市场当证据 | 只有文字 | R084 |
| 规则不要越加越长 | 只有文字（DX157 要求做成检查） | R265 |

线上测试只跑格式检查和单元测试。提交检查装在每台机器上，没装或跳过就不生效。

### 4.4 今天的两件事

**只用真实数据（DX155、DX156）。** 有 11 条规则受影响（表 2 第三行）。[G177](https://github.com/wangzl-eric/Invest_strategy/pull/359) 已查过影响：29 个已记录的试验，没有一个结论是由人造数据判的。但有四张卡（IDEA-071、076、077、081）没有动用真实试验就关了，理由是人造或重抽样数据算出的把握太低。评审里唯一进入门槛的重抽样数字，是最终运行后的符号检查，至今没有最终运行。研究员手册已经写上新规则，上面的旧章节却没有删，这正是"往后加"的样子。

**10% 事前线（DX130）。** 线是业主定的，但和它比较的通过率是从人造市场的表里读的。所以数字没变，尺子已经不能用。怎么换是 G177 的问题，还没定；换尺子会改变哪些想法能过线，不能当成文字整理。

## 5. 要业主定的问题

这些都不在本清单里改。每题先定，再写进新文件。

1. 训练年的尝试：计数、只登记，还是两条路并存？（含 G133 是否合并）
2. 结论只看 2022 年以后，还是继续看全样本？描述性面板还能不能读 2022 年以后？
3. 人造市场的通过率表换成什么？（G177）
4. 评审里的重抽样区间、最终检查，以及机器学习的对照，停用、只展示还是替换？（G177）
5. 组合风险用哪一个目标：回撤 10%，还是波动 10%？
6. 只降低回撤的叠加层算不算有用？
7. 正式评审最多两次还是三次？
8. 波动率产品进不进核心池？旧的交易限制名单和 30 天持有期，代码里还在执行（R054）；拿掉会改变组合回测的结果。
9. 底仓和新信号用同一标准（R137）：门槛配置要不要跟着改？
10. 谁决定：主管能签收哪些数据，五小时默认不适用于哪些事，业主点名的目标要不要过事前线？

## 6. 新文件的形状：还没定的部分

DX157 已定的不再列选项。下面只谈三件没定的事：哪十条原则，放多少内容，长度限制怎么查。

### 6.1 十条候选原则

措辞只是候选。"条数"是表里归到这一条的有效规则。

| | 原则 | 条数 | 遇到新情况怎么判 |
|---|---|---|---|
| P1 | 先说清谁付钱、什么时候会失效，再看数据 | 9 | 说不出付钱的人，就不测 |
| P2 | 先写下规则和及格线，再看结果；看过之后不放松 | 17 | 结果出来后才想到的，只能当新想法 |
| P3 | 用来找想法的数据，不能再用来证明它；留给证明的数据只看一次 | 16 | 看过就算用掉 |
| P4 | 每次尝试都留下记录；结果越靠调参数，越不可信 | 31 | 换一点参数就不行，当作过拟合 |
| P5 | 只用真实的、核对过的、当天就能知道的数据；缺了就停 | 18 | 不编、不补、不换数据商 |
| P6 | 和最简单的替代品在同样风险下比，扣掉成本，回撤和尾部一起看 | 21 | 放进整个组合后没有改善，就不算有用 |
| P7 | 失败要查到是哪一环、为什么，再决定下一步 | 6 | 没查清不能关 |
| P8 | 真能照着交易的才算数 | 21 | 成交、成本、资金、数据来源有一项做不到，就只算研究 |
| P9 | 钱、风险、门槛、上线和删除由业主定，其余主管定了就报告 | 23 | 分不清就问业主 |
| P10 | 每个数字都能追到来源，读者第一眼看到结论 | 27 | 追不到来源的数字不写 |

**用过去的决定试一下：** DX155（不用人造市场）和 DX146（一次试验一家数据商）都能从 P5 推出。DX52（通过的不重测）能从 P3 推出，DX126（底仓和信号同一标准）能从 P6 推出。**推不出来的**是具体数字（例如 10%）和谁做哪件事；这两类仍要业主或主管定，但只改配置或团队手册，不在方法文件里加一条。

### 6.2 放多少内容

每个阶段一页，共十页。数字只写在 `factory_config.yaml`：40 条数字线里，29 条已经在那里，其余 11 条要移进去或删掉。改配置要业主同意。

**表 5. 三种篇幅**

| | 甲：厚 | 乙：中（建议） | 丙：薄 |
|---|---|---|---|
| 新文件里有 | 十条原则，加全部 194 条非数字规则 | 十条原则，加 137 条研究规则 | 十条原则，每阶段只写输入、产出和谁决定 |
| 规则正文约 | 3,444 个英文词 | 2,494 个英文词 | 几百词 |
| 移到别处 | 数字进配置 | 数字进配置；21 条报告格式进报告指南；36 条内部约定进团队手册 | 除原则外全部进操作指南 |
| 去掉 | 31 条已替换或没人用的 | 同左；搬走的规则在原处只留一个链接 | 同左；137 条研究规则不再是规则，只是做法 |
| 风险 | 仍然长，过几个月又会加回去 | 要维护三个地方的分工 | 很多具体要求没有出处，容易各做各的 |

我建议乙。现在一个研究员要读的六份规则文件（CLAUDE.md、研究哲学、执行计划、研究员手册、报告格式、自动研究提示词）合计约 29,800 词，乙的正文加上决定编号和检查名，估计四千到五千词。中文写会按字数另算。

每条规则一行，写明三样东西：规则、来自哪个决定、谁检查。决定记录只当历史，旧行标上"已并入"。

### 6.3 长度限制怎么查

一个脚本，同时放进提交检查和线上单元测试：

1. **总长**：全文不超过上限；每个阶段页也有上限。超过就拒绝。
2. **条数只减不增**：规则条数不能比主分支多。要加一条，就得在同一次改动里合并或删掉一条。
3. **每条都有出处**：没有决定编号或检查名的行，拒绝。没有程序检查的要明写"只有文字"，这个数目也不能增加。
4. **没有数字线**：正文里出现门槛数字就拒绝，只能引用配置里的名字。
5. **别处不再写规则**：指南和手册引用规则编号；机器能查编号是否存在，查不出换了说法的重复，这一点仍要靠人看。

**要业主给的一个数：** 上限。若选乙，我建议 140 条、5,000 个英文词（写中文则约 9,000 字），写完初稿按实际长度再收紧。

### 6.4 下一步

按 DX157，下一步是写初稿和一张对照表：234 条有效规则，每条要么进新文件，要么写明搬到哪里、为什么去掉。第 5 节的问题没有答案前，初稿照现行说法写，并标出"待定"。

## 7. The table

Every rule, one row, grouped by stage. `places` counts the files that state the rule; `from` is the candidate principle of section 6.1 (`house rule` = a convention that follows from none, `-` = not live). `enforced by` names the check, or `note only`. The exact places with line numbers and a note on each row that is not plainly in force are in [the CSV](2026-12-20_methodology_inventory.csv).

### 想法与立论 (idea and thesis, 19 rows, 16 live)

| id | rule | status | kind | decision | places | enforced by | from |
|---|---|---|---|---|---|---|---|
| R001 | Every alpha, conditioner or risk idea states first why it should pay: the economic reason, whether it earns a mispricing or a risk premium, who is on the other side, and when it fails. | in force | principle | DX16 | 7 | check_strategy_thesis (pre-commit, unit test); signals screen / condition and review run refuse a spec without it | P1 |
| R002 | Each failure condition of the thesis names a regime measure from regimes.py, or says why it cannot be measured. | in force | procedure | DX16 | 3 | check_strategy_thesis; IDEAS integrity check | P1 |
| R003 | Evidence against an idea is looked for and written down, not only evidence for it. | in force | principle | - | 4 | note only | P1 |
| R004 | A new alpha card names a payer who must trade or a risk that is paid for, and works over weeks to months; a model fit or a predictor with no payer is not carded as alpha. | in force | principle | DX35 | 1 | note only | P1 |
| R005 | Outside reports are used for their mechanism only: a card is written in our own words and the source text never enters the repo. | in force | principle | - | 3 | note only | house rule |
| R006 | A card carries fixed fields: how it trades today, evidence tier, family, data status, role, and a one-line sketch specific enough to code. | in force | definition | - | 1 | check_ideas_integrity (pre-commit, unit test) | house rule |
| R007 | Evidence is 'documented' only with at least two independent out-of-sample studies of the same mechanism, noted in knowledge/papers; everything else is 'novel'. The tier is fixed before the first run. | in force | definition | D10, DX131 | 3 | signal ledger refuses a changed tier; that the studies exist is note only | P1 |
| R008 | The family of an idea is chosen by its economics (what it would move with), never to escape the count of earlier tests in its real family. | in force | principle | - | 1 | note only | P4 |
| R009 | At most three cards are selected or in screening at once. | in force | threshold | D15 | 3 | check_ideas_integrity (the 3 is typed in the script; the config key is not read) | house rule |
| R010 | The idea queue ranks cards by a weighted score and shows one as ready at 0.55 or more; the score sorts, it does not decide. | in force | threshold | - | 2 | ideas queue CLI | house rule |
| R011 | An idea that cannot be tested still gets a card, and the card names the exact missing dataset or instrument. | in force | procedure | DX28, DX37 | 3 | note only | P5 |
| R012 | A failed idea may stay as an input (conditioner, risk, method) if its card cites the evidence for the new use. | in force | procedure | - | 1 | check_ideas_integrity (role line required) | P7 |
| R013 | An idea that starts from a recorded result is a derived card in the same family, so it is counted with its parent. | in force | procedure | DX14 | 6 | ideas fork writes the link; not forking is note only | P4 |
| R014 | A scan for new ideas starts from a stated angle, finds on one set of data and confirms on another, uses a fixed list of statistics and takes out at most three candidates. | in force | procedure | DX45, DX48 | 2 | note only | P3 |
| R015 | Every card names the card, report, paper or study that inspired it, and the links must exist. | in force | procedure | - | 2 | check_lineage (pre-commit, unit test) | P10 |
| R016 | A researcher has at most two cards waiting for an EDA. | in force | threshold | DX54 | 2 | lead deliverable --level card refuses a third; lead team shows it | house rule |
| R017 | Cards written by the autopilot must be testable now. | replaced | procedure | DX28 | 1 | note only | - |
| R018 | An idea in the graveyard rests 90 days before it may come back. | dead | threshold | - | 2 | note only | - |
| R019 | Every card and spec carries construction, style and asset axes. | dead | procedure | - | 1 | note only | - |

### 探索分析 (EDA, 17 rows, 16 live)

| id | rule | status | kind | decision | places | enforced by | from |
|---|---|---|---|---|---|---|---|
| R020 | An alpha, conditioner or risk card from IDEA-063 on gets an EDA before its spec. | in force | procedure | DX42, DX106 | 5 | pre-check item 7 (eda check); the recorded screen needs that pre-check | P1 |
| R021 | The EDA plan is committed before any data is loaded: one testable implication per link of the chain (who, pressure, trace, returns) and per failure condition. | in force | procedure | DX42 | 5 | eda check (git history, chain coverage) | P2 |
| R022 | Three panels are always done (inputs, events and regimes, redundancy with known factors); the plan says which others apply. | in force | procedure | DX42 | 4 | partly: the scaffold creates the three headings, eda check reads only the statement on the others | house rule |
| R023 | A card gets at most three predictive looks, each declared in the plan, never repeated, and counted as a test. | contradicted | threshold | DX42 | 4 | predictive.run_look; eda check | P4 |
| R024 | A predictive look reads the training years only, to 2021-12-31. | in force | definition | DX52 | 3 | predictive.run_look; eda check | P3 |
| R025 | Descriptive panels may read data up to 2025-09-30. | contradicted | definition | DX42, DX52 | 3 | eda/data.py CutoffError | P3 |
| R026 | Anything thought of after the results are seen is marked post hoc, changes no verdict and is not evidence. | in force | principle | DX80 | 6 | partly: the research pack keeps such cells in a labelled addendum | P2 |
| R027 | The EDA ends in one recommendation (spec, conditioner, narrow or close) with a reason; the lead decides, and a spec waits for that line. | in force | procedure | DX54 | 2 | lead deliverable --level eda / spec; the recorded screen does not read it | P9 |
| R028 | A card's EDA gets at most two runs; after that the answer is 'inconclusive'. | contradicted | threshold | DX42 | 2 | note only | house rule |
| R029 | A failure is traced in the data before an idea is closed: which link failed and by what number, why case by case, and what refined idea follows. | in force | principle | DX136, DX137 | 9 | eda check refuses a close from IDEA-094 on; after a screen or review it is note only | P7 |
| R030 | Choices the hypothesis fixed by assumption (what is protected, which assets, which action) are compared on the same events. | in force | procedure | DX136 | 3 | eda check asks for the heading 'Scope comparison' | P7 |
| R031 | On data to 2021-12-31 an idea may be fitted and re-tried without limit and without counting, if every run is logged and shown. | contradicted | procedure | DX136 | 2 | note only | P4 |
| R032 | The rule that picks the variant to carry forward is written before its returns are read. | in force | principle | DX136 | 1 | note only | P2 |
| R033 | One failed setting is not a negative about the idea: the neighbouring values are scanned on the training years, and the close names the setting and shows its neighbours. | in force | principle | DX155 | 2 | note only | P7 |
| R034 | The best of N variants is compared with a luck line from random signals or a block bootstrap. | replaced | procedure | - | 2 | note only | - |
| R035 | Every dated study has a study.yaml with its question, status, data cutoff, inputs and their check status, linked cards, verdict and next step. | in force | procedure | - | 2 | study registry check (pre-commit, unit test) | P10 |
| R098 | ML stage A reads the training window only and pairs no feature with a label; it reports sample size, label shares, each feature, no-model baselines and the smallest edge it could detect. | in force | procedure | DX80 | 2 | note only | P3 |

### 规格与事前检查 (spec and pre-trial, 34 rows, 29 live)

| id | rule | status | kind | decision | places | enforced by | from |
|---|---|---|---|---|---|---|---|
| R036 | Write the rules, parameters and pass lines down, committed and pushed, before the result is seen. | in force | principle | DX18, DX29 | 5 | pre-check: a clear needs a committed and pushed spec, and any later edit voids it | P2 |
| R037 | Count every variant considered, also the ones dropped unrun; the ledger can raise the declared number, never lower it. | in force | principle | D9 | 9 | review takes the larger of ledger and manifest; pre-check item 2; eda check | P4 |
| R038 | The trial count behind the deflated Sharpe is the larger of the declared floor and the recorded strategy specs, plus every screened spec of each signal family used. | in force | definition | D9 | 2 | review ledger | P4 |
| R039 | Before a recorded trial a second agent with a fresh context checks the spec against a fixed list; it can hold, never rewrite. | contradicted | procedure | DX29 | 5 | signals screen / condition refuse without a clear pre-check | P2 |
| R040 | A held spec is corrected as a new spec, and the held variant counts. | in force | procedure | DX29 | 3 | spec hash and file bytes are checked; the count is note only | P4 |
| R041 | Before a trial the expected effect, its source and the chance of passing are written down. | in force | procedure | DX21, DX23, DX44 | 5 | pre-check item 4; lead deliverable --level spec asks for prior.json; the recorded screen does not | P2 |
| R042 | A trial needs a written pass chance of at least 10%, one line for signals, conditioners and the base book. | contradicted | threshold | DX130, DX126 | 4 | lead prior prints the judgement (POWERED_MIN 0.10); the screen does not read it | P2 |
| R043 | A trial needs a written pass chance of at least 20%. | replaced | threshold | DX44, DX126 | 4 | recorded priors keep it | - |
| R044 | The pass chance is read from tables of planted signals in simulated markets, one table per rule set. | contradicted | procedure | DX44 | 4 | lead prior, lead power | P5 |
| R045 | A goal the owner names is tested even when its chance of passing is under the line. | contradicted | principle | - | 1 | note only | P9 |
| R046 | Studies, EDAs, screens and non-final reviews end at 2025-09-30; later data is for the single final run. | contradicted | definition | DX42 | 6 | signals screen, review, EDA loader, study registry | P3 |
| R047 | Exploratory work stops at 2025-03-25. | replaced | definition | DX2 | 0 | note only | - |
| R048 | The last 18 months before today are closed to research (rolling embargo). | replaced | definition | D10 | 3 | fallback in code when no cutoff is set | - |
| R049 | A new screen spec declares the current screen rule set, which is 3. | in force | definition | DX50, DX51, DX95 | 5 | signals screen refuses another value | house rule |
| R050 | A new strategy manifest declares the current review rule set, which is 4. | contradicted | definition | DX131 | 3 | review refuses another value for a new spec | house rule |
| R051 | How results are judged changes only by a new numbered rule set on the owner's word; a recorded spec keeps its set and its verdict. | in force | principle | DX50 | 4 | unit test pins each set value by value | P2 |
| R052 | Research trades one pool of ETFs, one per theme (104 and cash), listed in the repo. | in force | definition | DX38 | 3 | universe check in screen and review | P8 |
| R053 | The core pool holds 40 to 60 ETFs. | replaced | definition | D3, DX22 | 1 | note only | - |
| R054 | An ETF is tradable only if it is on the compliance list, and one off the list is held at least 30 days. | replaced | definition | D3, DX38 | 6 | still enforced in the screen, native engine, replay and pool promotion | - |
| R055 | ETFs are held long only; a short position needs futures or options. | in force | definition | D3 | 5 | note only (the config key is not read) | P8 |
| R056 | Research is at most daily, and leveraged ETFs are not used. | in force | definition | DX144 | 0 | note only | P8 |
| R057 | VIX futures, VIX options and VIX ETPs may be traded in research. | contradicted | definition | DX125 | 1 | note only | P8 |
| R058 | Non-US government bond futures may be traded in research. | in force | definition | DX143 | 0 | note only | P8 |
| R059 | Weights and scores at date t use only data known at t, and are returned unshifted; the engine applies the delay. | in force | principle | D6 | 9 | engine applies the shift (at least one bar); native engine hides future rows; truncation test on every registered signal; pre-check item 1 | P5 |
| R060 | Decide after the close, fill at the next open. | in force | definition | D11 | 3 | review engine and native replay | P8 |
| R061 | A futures book decides on one settle and fills at the next settle. | in force | definition | DX40 | 2 | review refuses another convention | P8 |
| R062 | A screen is judged at one horizon, declared in advance, out of 1, 5, 21 or 63 days. | in force | definition | - | 3 | spec validation; only the declared horizon enters the verdict | P2 |
| R063 | When a gate is tested on a signal that bets both ways, the spec names in advance a random gate that keeps the same share of longs and of shorts. | in force | procedure | DX98 | 1 | note only | P6 |
| R064 | A test must ask the thesis's own question: matching horizon, scope, universe and sign. | in force | principle | DX29 | 1 | pre-check item 3 (judgement of the checker) | P1 |
| R099 | ML training data is separated from test data by at least the label horizon plus a gap, and scaling is fitted on training data only. | in force | procedure | D17, DX80 | 3 | shared fold code (afml) with unit tests; use is note only | P3 |
| R100 | Before a real ML read the pipeline is run on pure noise and on a planted signal, and the noise band and detection rate are used to read the real numbers. | contradicted | procedure | DX80 | 2 | note only | P4 |
| R101 | A control with shuffled labels must come out at its zero point, with enough draws that each side is 2.5 standard errors wide. | contradicted | procedure | DX78, DX82, DX84 | 4 | note only | P4 |
| R102 | Stop rules are written before the run; a failed control stops it, with no retuning. | in force | principle | DX80 | 2 | note only | P2 |
| R103 | Model settings stay fixed; tuning happens only inside the training window, scored on the label, with every run counted. | in force | procedure | DX89 | 1 | note only | P4 |

### 试验与结论 (trial and verdict, 40 rows, 37 live)

| id | rule | status | kind | decision | places | enforced by | from |
|---|---|---|---|---|---|---|---|
| R065 | A screen passes only if its one-sided p-value, corrected for every test in the family, is at most 0.067. | in force | threshold | D10 | 5 | signals screen | P4 |
| R066 | A time-series signal must beat the simple baselines together: the alpha of one joint regression has t above 1.645. | in force | threshold | DX50, DX51 | 4 | signals screen | P6 |
| R067 | A cross-sectional signal must beat each simple baseline on mean IC and have a positive alpha against it. | in force | definition | D10 | 3 | signals screen | P6 |
| R068 | The t-stat on non-overlapping observations must be at least 1.282. | in force | threshold | DX51 | 3 | signals screen | P4 |
| R069 | The IC t-stat uses an error correction whose length follows the signal's own persistence, never below the horizon. | in force | definition | DX51 | 3 | signals screen | P4 |
| R070 | The signal's predictive power must last at least one rebalance period (IC half-life). | in force | threshold | D10 | 3 | signals screen | P8 |
| R071 | Screen books trade inside a band of 25% of an equal slot and pay each ETF's measured cost, at least 2 bp, 5 bp when unmeasured; a line at twice the cost is shown and does not judge. | in force | definition | DX95 | 4 | signals screen | P8 |
| R072 | Screens charge a flat 5 bp for every ETF. | replaced | definition | - | 1 | replays of specs recorded under sets 1 and 2 | - |
| R073 | A recorded trial runs only on a slot the lead wrote for that spec. | in force | procedure | DX53 | 2 | note only | P9 |
| R074 | At most one trial a week. | contradicted | threshold | DX49, DX130 | 2 | plan schema allows 1 to 5; the screen does not count | P4 |
| R075 | Up to three trials a night, later three a week. | replaced | threshold | DX11, DX23 | 2 | note only | - |
| R076 | The verdict is what the code records, and a fail is a result. | in force | principle | - | 3 | ledger and card are written by the program | P2 |
| R077 | No second spec, tweak or re-run to rescue a failed test, and no picking the best of several. | in force | principle | DX18, DX52 | 5 | partly: the code refuses a re-run only after a PASS; a tweak is a new hash | P4 |
| R078 | A recorded pass is never screened again; a later clock is a diagnostic outside every count. | in force | procedure | DX52 | 5 | signals screen / condition refuse; clock-rerun writes the diagnostic | P3 |
| R079 | Results are read on fixed calendar parts: training to 2021-12-31, validation from 2022 to the cutoff, test after it for the final run only. | contradicted | definition | DX43 | 2 | screen and review reports | P3 |
| R080 | The validation years are reported beside the training years; a sign flip is flagged, not judged. | in force | definition | DX43 | 1 | screen report | P3 |
| R081 | Four diagnostics are shown and never counted: shifted-signal control, effective number of tests, shifted windows, named crisis windows. | contradicted | procedure | DX43 | 1 | signals report | P4 |
| R082 | A re-run of a recorded pass at a new date counts as a test. | replaced | definition | DX42 | 0 | note only | - |
| R083 | An idea fitted on the training years is confirmed once: one frozen design, one run on 2022 onward, power written first; those years open once per family. | contradicted | procedure | DX136 | 2 | note only | P3 |
| R084 | Evidence and pre-trial numbers come from real data only: no made-up markets, no resampling. | contradicted | principle | DX155 | 1 | partly: the ledgers refuse simulated rows | P5 |
| R085 | Made-up data with a known answer may check that code is right, and nothing else. | in force | principle | DX156 | 1 | note only | P5 |
| R086 | Splitting real history into parts used in turn as in-sample and out-of-sample counts as real data. | in force | definition | DX156 | 1 | note only | P5 |
| R087 | Overfitting is judged by how much the result depends on its parameters, in sample beside out of sample. | in force | principle | DX155 | 1 | partly: the review computes ±20% and ±40%; nothing judges it | P4 |
| R088 | Simulated results can never be written into the trial or signal ledger. | in force | procedure | - | 0 | refuse_simulated in both ledgers | P5 |
| R089 | A net Sharpe above 1.5 is treated as a sign of error or overfitting. | in force | threshold | - | 2 | note only (the config key is not read) | P4 |
| R090 | Stop and look when a backtest gets better with costs, beats equal weight by far with longs only, or works only with unshifted macro data. | in force | principle | - | 1 | note only | P4 |
| R091 | Judge on Sharpe together with maximum drawdown, Calmar and the tail, against a baseline with the same exposure and beta; never on Sharpe alone. | in force | principle | DX107 | 3 | note only | P6 |
| R092 | After the run the thesis's failure conditions are checked against the recorded result; this changes no verdict. | in force | procedure | DX16 | 5 | research_pack build runs it; check refuses a stale one | P1 |
| R093 | Every recorded test ships a replayable notebook and a report from saved stages; numbers move only through a logged re-run, and a flipped verdict waits for the owner. | in force | procedure | DX14 | 4 | research-pack guard (pre-commit); audit check 5 | P10 |
| R094 | After a pass a fresh agent audits the code and reproduces the headline number. | in force | procedure | DX29, DX41 | 1 | note only | P10 |
| R095 | A pass is attacked before it becomes a proposal, ending in go or no-go. | in force | procedure | D16 | 5 | lead deliverable --level proposal asks for the file | P1 |
| R096 | A conditional test names its primary measure in advance; maximum drawdown is shown and never the primary one. | in force | definition | - | 1 | condition spec validation | P2 |
| R097 | An ML study runs in three stages in order: look at the data, validate the model, read the result once. | in force | procedure | DX80, D17 | 3 | note only | P2 |
| R104 | An ML read counts only when a linear model and a tree model agree. | in force | definition | DX80 | 2 | note only | P4 |
| R105 | Model quality is shown in sample beside out of sample, to tell a weak model from an overfit one. | contradicted | procedure | DX97 | 1 | note only | P4 |
| R106 | Whether a model can time the market is read on the timing part of the book's return; AUC only describes. | in force | definition | DX87 | 4 | note only | P6 |
| R107 | An AUC is compared with the same model on prices whose daily signs are drawn at random. | contradicted | procedure | DX87 | 3 | page builder has the panel | P6 |
| R108 | Feature importance carries a 95% interval from resampled months. | contradicted | procedure | DX79 | 2 | page builder has the field | P4 |
| R109 | Before concluding, an ML result is split into fixed tilt and timing, long and short, year and asset class, at equal exposure. | in force | procedure | DX80 | 2 | note only | P7 |
| R110 | One real read per plan; every look is logged, and data once read counts as seen. | in force | principle | DX80 | 2 | note only | P3 |

### 评审与门槛 (review and gates, 34 rows, 28 live)

| id | rule | status | kind | decision | places | enforced by | from |
|---|---|---|---|---|---|---|---|
| R111 | A strategy enters the pool through one command that runs the same data checks, backtest, replay and statistics for all. | in force | procedure | - | 4 | the review registers the pool entry | house rule |
| R112 | Gate values live in one file, only the owner changes them, and a strategy may tighten them but never loosen them. | in force | principle | D10 | 9 | manifest loosening is refused by code; editing the config file itself is note only | P9 |
| R113 | A line is never relaxed after seeing what it blocks. | in force | principle | - | 3 | note only | P2 |
| R114 | A strategy must beat the simplest alternative, equal weight on the same assets and costs. | in force | principle | - | 3 | review runs the baseline; spanning gate reads it | P6 |
| R115 | Gate: probability that the true Sharpe is above zero at least 0.90. | in force | threshold | - | 1 | review | P4 |
| R116 | Gate: deflated Sharpe confidence at least 0.80 for a documented idea, 0.95 for a novel one. | in force | threshold | D10 | 3 | review | P4 |
| R117 | Gate: the history must be long enough for the number of trials, read at the evidence tier's own confidence. | in force | threshold | DX131 | 3 | review (set 4) | P4 |
| R118 | Gate: alpha against the benchmark, equal weight and every active strategy has t of at least 1.96. | in force | threshold | D10 | 2 | review | P6 |
| R119 | Gate: Sharpe stays above zero at twice the cost. | in force | threshold | - | 1 | review | P8 |
| R120 | Gate: correlation with any active strategy is at most 0.4. | in force | threshold | D10 | 2 | review | P6 |
| R121 | Gate, final run only: the result after the cutoff keeps the sign of the result before it. | contradicted | threshold | D10 | 1 | review --final | P3 |
| R122 | Kill: net Sharpe below 0.3. | in force | threshold | D10 | 2 | review | P6 |
| R123 | Kill: drawdown beyond 30%; for a book that never shorts, only if it also lost 10 points more than buy and hold since the same peak. | in force | threshold | DX51 | 2 | review | P6 |
| R124 | Kill: validation Sharpe below half the training Sharpe. | in force | threshold | DX43 | 2 | review | P3 |
| R125 | Kill: Sharpe below zero at three times the cost. | in force | threshold | - | 1 | review | P8 |
| R126 | Every numeric parameter is moved by 20% and 40% each way and the results are shown. | in force | procedure | - | 3 | review computes it; no gate reads it | P4 |
| R127 | The Sharpe carries a confidence interval from a block bootstrap. | contradicted | procedure | - | 3 | review computes it; shown only | P4 |
| R128 | Results are split into rolling walk-forward segments. | replaced | procedure | DX43 | 3 | review still computes the old columns | - |
| R129 | Promotion numbers come from a whole-share replay with real fees at $100k; the fast backtest only screens. | in force | definition | D7, D14 | 4 | review | P8 |
| R130 | A gap of more than 0.15 Sharpe between fast backtest and replay makes the verdict provisional; more than 0.10 between $50k and $100k is flagged. | in force | threshold | - | 2 | review | P8 |
| R131 | A hypothesis version gets at most three formal reviews. | contradicted | threshold | - | 2 | review refuses a fourth without a written override | P4 |
| R132 | The final run on data after the cutoff happens once. | in force | procedure | DX42, DX43 | 3 | note only: the code records a final run and does not refuse a second | P3 |
| R133 | Returns are measured above cash (3-month bill), idle cash earns a bill fund's return, and borrowing costs cash plus 1.5%. | in force | definition | D13 | 2 | review and replay | P6 |
| R134 | Commissions follow IBKR's tiered plan. | contradicted | definition | D20 | 1 | review cost model | P8 |
| R135 | Every report states that closed ETFs are missing from the data and what that bias means. | in force | procedure | - | 1 | partly: the screen report prints the line; the review does not | P5 |
| R136 | Any override of a gate or a data failure is written down with its reason. | in force | procedure | - | 2 | review and pool ask for a reason and store it | P10 |
| R137 | One standard: the base book meets the same gates and the same pre-trial line as any new signal. | in force | principle | DX126, DX135 | 1 | note only | P6 |
| R138 | A base book is judged by its own rule: not worse than 60/40 on return, better in the tail. | replaced | definition | DX117 | 0 | note only | - |
| R139 | Gate values are tried on simulated markets before they are proposed. | contradicted | procedure | DX50 | 2 | planted / gate_calibration tools | P5 |
| R140 | A changed line must be logged before the next strategy's formal run. | replaced | procedure | - | 1 | note only | - |
| R141 | The programme stops alpha trials on 2027-06-30 or at the 40th screen unless something has passed; what happens then is read from the planted-signal tests. | contradicted | principle | DX25 | 1 | note only | P9 |
| R142 | At most two rounds of revision per review. | dead | threshold | - | 1 | note only | - |
| R143 | The share of false discoveries is reviewed every quarter, and promotion freezes above 25%. | dead | threshold | - | 1 | note only | - |
| R144 | Three sanity checks on the trend track against managed-futures funds. | dead | threshold | - | 3 | note only | - |

### 组合 (book, 18 rows, 18 live)

| id | rule | status | kind | decision | places | enforced by | from |
|---|---|---|---|---|---|---|---|
| R145 | The main line is a base book of documented premia with fixed textbook parameters; a new signal is judged by what it adds to that book. | contradicted | principle | DX107 | 1 | note only | P6 |
| R146 | The base book is designed so that its historical maximum drawdown stays inside 10%, and the volatility follows from that. | contradicted | threshold | DX108 | 1 | note only | P9 |
| R147 | The portfolio aims at 10% volatility. | contradicted | threshold | D12 | 4 | allocator default | P9 |
| R148 | The portfolio is designed for a 15-20% drawdown and must survive 25-30%. | contradicted | threshold | - | 1 | note only | P9 |
| R149 | Three or four streams that move differently (pairwise correlation under 0.4) beat many that move together. | in force | principle | - | 2 | review's correlation gate | P6 |
| R150 | Inside a strategy signals are combined simply (equal weight or shrunk to it); across strategies by equal risk with a shrunk covariance. | in force | definition | D12 | 3 | allocator | P4 |
| R151 | Mean-variance optimisation is only a challenger, never the default. | in force | principle | D12 | 2 | note only | P4 |
| R152 | Gross exposure is at most 1.5 times capital. | in force | threshold | D12, DX142 | 3 | portfolio construction code refuses more | P9 |
| R153 | No strategy carries more than 40% of portfolio risk. | in force | threshold | D12 | 3 | allocator | P9 |
| R154 | At a 10% portfolio loss exposure is halved; at 20% everything is closed and the owner reviews. | in force | threshold | D13 | 3 | allocator and book runners | P9 |
| R155 | A strategy that loses 15% is reviewed. | in force | threshold | D13 | 2 | note only (the config key is not read) | P9 |
| R156 | A position smaller than 1% of capital away from its target is not traded. | in force | threshold | DX12 | 2 | replay | P8 |
| R157 | An overlay must add Sharpe (at least 0.15); cutting drawdown alone is not enough. | contradicted | principle | - | 1 | note only | P6 |
| R158 | The first number of any book report is the book against a 60/40 at the same volatility, after costs. | in force | principle | DX26 | 1 | partly: the review computes the line; nothing orders the report | P6 |
| R159 | Every stream is compared on two common scales: 10% volatility and 10% drawdown. | contradicted | procedure | DX118 | 2 | note only | P6 |
| R160 | A new ETF joins the book only after 126 returns; until then the others in its group carry its weight. | in force | definition | - | 1 | allocator | P8 |
| R161 | Design capital is $100k, first live about $50k, and results are also shown at $25k. | in force | definition | D14 | 2 | replay | P8 |
| R162 | The short-term and long-term gain mix is reported; taxes do not steer the design. | contradicted | procedure | D19 | 1 | note only | house rule |

### 上线 (promotion and live, 12 rows, 9 live)

| id | rule | status | kind | decision | places | enforced by | from |
|---|---|---|---|---|---|---|---|
| R163 | Only the owner promotes a strategy. | in force | principle | D8, DX11 | 7 | pool promote needs a reason; it cannot tell who runs it | P9 |
| R164 | A strategy moves candidate, paper, live, retired; it can step back, and retired is final. | in force | procedure | D1 | 2 | pool refuses an illegal step | P9 |
| R165 | No paper trading until a strategy has passed unforced and the owner promotes it. | in force | principle | DX31 | 1 | note only | P9 |
| R166 | If nothing passes by February 2027 a placeholder portfolio runs the paper loop. | replaced | procedure | D18, DX24 | 1 | note only | - |
| R167 | A signal whose input has no live source may be tested, flagged, but cannot go to paper. | in force | principle | DX27 | 2 | note only: the pool code does not check inputs | P8 |
| R168 | Promotion needs every instrument on the local tradable list. | replaced | procedure | D3 | 1 | pool promote refuses without the list | - |
| R169 | A futures book is research only and stays a candidate. | in force | procedure | DX40 | 1 | manifest loader and pool promote | P8 |
| R170 | Paper trading tests operations, not performance. | in force | principle | - | 2 | note only | P8 |
| R171 | Paper to live: 20 unattended days, 60 paper days, volatility within 25% of design, returns inside the backtest's band, no unexplained break. | in force | threshold | - | 2 | note only (no code reads the values yet) | P8 |
| R172 | Live capital goes in at 25%, 50%, then 100%. | in force | threshold | - | 2 | note only (the config key is not read) | P9 |
| R173 | A strategy is demoted by rules written when it was registered, not by feel. | in force | principle | - | 1 | note only | P2 |
| R174 | At most two promotion decisions a week and one strategy entering paper at a time. | dead | threshold | D15 | 1 | note only | - |

### 数据 (data, 16 rows, 16 live)

| id | rule | status | kind | decision | places | enforced by | from |
|---|---|---|---|---|---|---|---|
| R175 | Macro data is used from the day it was published, never from the day it describes. | in force | principle | - | 8 | research loader and get_data shift by default; pit=False only logs a warning | P5 |
| R176 | Research reads only data that has been checked and signed off at PASS or WARN. | contradicted | principle | - | 4 | quant_data.research refuses unsigned data | P5 |
| R177 | The owner signs off data; the lead may sign free data that shows warnings and no failure. | contradicted | procedure | DX44, DX104 | 4 | tracker signoff records who signed | P9 |
| R178 | Conflicting or odd records are flagged and set aside, never settled silently by taking the latest; real exceptions are registered. | in force | principle | - | 2 | partly: verifiers per dataset | P5 |
| R179 | A dataset passes checks from transfer to known historical values, and the checker itself is tested on planted faults. | in force | procedure | - | 2 | verify scripts per dataset | P5 |
| R180 | A gap is never filled with substitute data: stop and name what is missing. | in force | principle | DX37 | 1 | note only | P5 |
| R181 | One test uses one data vendor from start to end; a second vendor only in a separate data check. | in force | principle | DX146 | 0 | note only | P5 |
| R182 | Years of a market held back for a named test are listed in one register, and a study that would read them is refused. | in force | procedure | - | 3 | study registry check, on what the plan declares; signal and condition specs are not covered | P3 |
| R183 | The owner buys data; Claude says what is needed and checks it. The cap is $50 a month. | in force | principle | DX22, DX30 | 4 | note only | P9 |
| R184 | Missing data is gathered into one weekly list for the owner, with a ranked menu of data that could be had. | in force | procedure | DX37, DX109 | 1 | note only | house rule |
| R185 | Every ingest, check, sign-off and known problem is recorded in the data ledger by the command, never by hand. | in force | procedure | - | 3 | check-data-tracker (pre-commit only, not in CI) | P10 |
| R186 | Data whose licence forbids sharing stays out of the repo; only aggregate numbers are shown. | in force | principle | - | 2 | the lake is git-ignored; the rest is note only | house rule |
| R187 | Closed-day values are carried to the next session before series are joined, and a blank is never read as zero. | in force | procedure | - | 2 | eda run refuses such a line; unit tests scan the repo and every signal | P5 |
| R188 | Missing bars, stale prices and extreme returns stop a review unless forced with a reason. | in force | procedure | - | 3 | review | P5 |
| R189 | One session writes to the data lake at a time. | in force | procedure | DX53 | 1 | note only | house rule |
| R190 | Stooq is not a data source. | contradicted | definition | D2, DX1 | 1 | note only | house rule |

### 报告 (reporting, 32 rows, 31 live)

| id | rule | status | kind | decision | places | enforced by | from |
|---|---|---|---|---|---|---|---|
| R191 | A report opens with the conclusion and how sure it is, then three to five key numbers, what was learned even from a fail, other patterns, and the next step. | in force | reporting style | DX113 | 2 | note only | P10 |
| R192 | Every result carries both its EDA and a return curve with drawdown against baselines. | in force | reporting style | DX113 | 1 | note only | P10 |
| R193 | An idea's own return curve is drawn only from a recorded test. | contradicted | principle | DX113 | 1 | note only | P4 |
| R194 | A pattern noticed on the way is marked 'observed, not tested' and changes nothing. | in force | reporting style | DX113 | 1 | note only | P2 |
| R195 | Every number says when it was made, of what kind (recorded run, re-read, new run, design not run) and to what date its data goes. | in force | reporting style | DX122 | 1 | note only | P10 |
| R196 | Every return chart shows SPY and 60/40, names its axis and scale, and states costs, fills, rebalancing and how benchmarks are built. | in force | reporting style | DX122 | 1 | partly: the book chart builder has the fields | P6 |
| R197 | After every backtest its three worst stretches are read day by day: prices, positions, loss by holding, and why. | in force | procedure | DX122 | 4 | note only | P7 |
| R198 | A bad stretch is a source of ideas, not evidence: a change it suggests is tested on the other stretches and counted. | in force | principle | DX122 | 3 | note only | P3 |
| R199 | Episode charts come from the shared tool: calendar axis, a dot per trading day, closed days blank, lines broken. | in force | reporting style | DX123 | 3 | the tool fixes the format; a hand-drawn chart is not detected | P10 |
| R200 | A strategy report opens with its raw Sharpe against cash, return and drawdown, beside a SPY holding of the same beta. | in force | reporting style | DX93 | 5 | screen, condition, review and ML reports write it | P6 |
| R201 | Every return curve for the owner is one interactive figure: growth, drawdown, holdings, a start-date control, and a table that follows it. | in force | reporting style | - | 3 | check-book-chart on new and changed pages (pre-commit only, not in CI) | P10 |
| R202 | Every model a curve is drawn for is in the registry, with its parent, and curves start with its id. | in force | procedure | - | 2 | check-lineage; the chart builder refuses an unknown name | P10 |
| R203 | Books are named by what they hold, never by a rank or a code. | in force | reporting style | - | 2 | lineage check refuses a rank-only name | P10 |
| R204 | Every formula on an owner page has a table right under it: symbol, how to read it, meaning, unit, real example. | in force | reporting style | - | 2 | check-book-chart (pre-commit only) | P10 |
| R205 | Pages for the owner are in Chinese. | in force | reporting style | - | 1 | note only | P10 |
| R206 | Sections, charts and tables are numbered and referred to by number. | in force | reporting style | - | 1 | note only | P10 |
| R207 | The lead's reading sits in a box under the title, and a section says how the work was done, with a worked example for any unusual method. | in force | reporting style | - | 2 | note only | P10 |
| R208 | Before any number the report says what the thing holds, the formula of its weights, and why it should earn. | in force | reporting style | DX118 | 1 | note only | P10 |
| R209 | Every method or statistic comes with one or two plain sentences of intuition and a real number. | in force | reporting style | DX85 | 7 | ML page panels only; elsewhere note only | P10 |
| R210 | Curves and holdings are daily, and every ticker has a Chinese label. | in force | reporting style | - | 1 | note only | P10 |
| R211 | Charts the owner reads are interactive pages; a picture is only the fallback. | in force | reporting style | - | 2 | note only | P10 |
| R212 | One email a day holds everything, with final reports only and a separate file of observations. | in force | procedure | DX129 | 2 | note only | house rule |
| R213 | Each result, or each run, gets its own email. | replaced | procedure | DX13, DX18, DX100 | 1 | note only | - |
| R214 | No new reporting features are built until a strategy passes. | contradicted | procedure | DX21 | 3 | note only | house rule |
| R215 | An ML backtest ships one page: model quality, the way from model to position, an interactive chart, statistics and event cases, built from saved outputs. | in force | reporting style | DX69, DX79 | 4 | page builder schema; lead deliverable --level backtest | P10 |
| R216 | An ML page says whether its data is real or made up, and each table whether it is a real read or a control. | in force | reporting style | - | 2 | page builder refuses a page without it | P5 |
| R217 | Key events are SPY falls of 15% or more, fixed from SPY alone before any strategy chart is drawn. | in force | definition | DX69 | 3 | page builder computes them from SPY | P2 |
| R218 | An ML page is one file of at most 10,000 KB. | in force | threshold | DX69 | 4 | page builder and lead deliverable | house rule |
| R219 | The report's benchmark is the one the manifest declares; equal weight only when none is declared. | in force | reporting style | DX20 | 0 | report code | P6 |
| R220 | A count, a state or an absence is checked before it is claimed; what could not be confirmed is written as such. | in force | principle | - | 2 | note only | P10 |
| R221 | When a theme ends the researcher writes a closing memo and a plain-language report of the path taken. | in force | procedure | DX54 | 2 | lead deliverable --level final | P10 |
| R222 | Replies use the owner's language, read alone on a phone, and end on one decision with a recommended default. | in force | reporting style | - | 1 | note only | P10 |

### 团队流程 (team process, 43 rows, 34 live)

| id | rule | status | kind | decision | places | enforced by | from |
|---|---|---|---|---|---|---|---|
| R223 | When sources disagree, the newest decision in Notion wins. | contradicted | principle | DX3 | 2 | note only | house rule |
| R224 | A change of process also changes every guide, skill, template and index that describes it, in the same piece of work. | in force | principle | DX81 | 2 | note only | house rule |
| R225 | Research work gets a dated entry in the strategy tracker. | in force | procedure | - | 6 | note only | P10 |
| R226 | Work status, decisions and goals are read from and written to Notion by whoever does the work. | contradicted | procedure | DX3 | 1 | session start hook prints a reminder | house rule |
| R227 | Only the lead or the owner merges, when checks are green; a researcher never merges. | in force | procedure | DX4, DX53 | 4 | note only | P9 |
| R228 | One work item, one worktree from main, one pull request with the item's id. | contradicted | procedure | - | 2 | note only | house rule |
| R229 | A merged branch is deleted without asking; nothing else is. | in force | procedure | DX33 | 1 | note only | P9 |
| R230 | A pull request has at most about 400 changed lines, and new modules 70% test coverage. | in force | threshold | - | 1 | note only | house rule |
| R231 | Gates, kill lines, risk limits, trial counting, spending, data purchases, promotion and deletion are the owner's, and silence is never a yes for them. | in force | principle | DX32, DX44, DX104 | 6 | note only | P9 |
| R232 | If the owner does not answer in five hours the lead acts on its own recommendation and reports it. | contradicted | procedure | DX104 | 0 | note only | P9 |
| R233 | The default after no answer is 72 hours, later 48. | replaced | procedure | DX32, DX44 | 1 | note only | - |
| R234 | One lead plans the week, picks directions and decides on EDAs; the owner can overturn it. | in force | procedure | DX44, DX104 | 4 | lead next reads the plan and its schema | P9 |
| R235 | The team's output is measured by trials per week whose pass chance cleared the line. | in force | definition | DX44 | 2 | lead scoreboard | house rule |
| R236 | One researcher per theme; with none free the lead starts a new session, and a finished one is kept for the next theme. | in force | procedure | DX53, DX56, DX128 | 2 | note only | house rule |
| R237 | Researchers run at high effort. | contradicted | procedure | DX94, DX133, DX141 | 2 | note only | house rule |
| R238 | Researchers run at maximum effort, or explore at high and finish at maximum. | replaced | procedure | DX77, DX91, DX110 | 1 | note only | - |
| R239 | The lead paces usage so that the weekly allowance is used up by the reset, with at most three sessions at once. | contradicted | procedure | DX134, DX151 | 0 | note only | house rule |
| R240 | Fixed usage lines, or none at all, decide when researchers stop. | replaced | procedure | DX55, DX90, DX111, DX124 | 2 | note only | - |
| R241 | An assignment stops at three hours at a clean point and reports what is left. | in force | threshold | DX53 | 1 | note only | house rule |
| R242 | Work moves through five fixed levels (card, EDA, spec, screen, proposal), each with a checklist. | in force | procedure | DX54 | 3 | lead deliverable | house rule |
| R243 | Each researcher finishes at least one EDA a week. | in force | threshold | DX54 | 2 | lead team shows it | house rule |
| R244 | A researcher's report has a fixed head of three lines and fixed parts, and repeats the owner's words. | in force | procedure | DX53, DX55 | 2 | note only | house rule |
| R245 | A script compares cards, ledger, index, pull requests and checkout and reports red or green; it stops nothing. | in force | procedure | DX32, DX34 | 2 | alpha_research.audit, run by hand | house rule |
| R246 | Account data, credentials and private lists never enter the repo. | in force | principle | - | 3 | gitleaks (pre-commit only) for credentials; the rest is note only | house rule |
| R247 | Researchers apply the hard rules of the paused autopilot's prompt in full. | contradicted | procedure | DX53 | 2 | note only | house rule |
| R248 | The autopilot runs on a schedule, one goal per run, and falls back to its own order of goals when there is no plan. | dead | procedure | DX11, DX13, DX17, DX18 | 2 | note only | - |
| R249 | A Saturday task syncs pull requests and writes the weekly review. | replaced | procedure | DX3 | 1 | note only | - |
| R250 | An assistant sends a daily list of what waits on the owner. | replaced | procedure | DX39 | 0 | note only | - |
| R251 | A team of role agents challenges each idea under per-role protocols. | dead | procedure | D16 | 2 | note only | - |
| R252 | The methodology lives in one file called PLAYBOOK.md. | dead | procedure | D16 | 4 | note only | - |
| R253 | Once the owner says go, the agreed chain runs to the end without stopping between steps. | in force | principle | DX4 | 3 | note only | house rule |
| R254 | Before a plan the owner's decisions are asked together, up to four at a time, with a recommended option first. | in force | procedure | - | 1 | note only | house rule |
| R255 | A claim that something works is proved by running the real thing on its real path. | in force | principle | - | 1 | note only | P10 |
| R256 | Code that every strategy runs through is checked for side effects before it is changed. | in force | procedure | - | 1 | note only | house rule |
| R257 | When a convention matters it gets a check, not only a note. | in force | principle | DX81 | 2 | note only | house rule |
| R258 | Process changes that serve no research result are frozen. | in force | procedure | DX107 | 0 | note only | house rule |
| R259 | A card number comes from the lead; a researcher never picks one. | in force | procedure | DX53 | 1 | note only | house rule |
| R260 | A researcher starts one helper agent at a time. | in force | procedure | DX53 | 2 | note only | house rule |
| R261 | The task queue the owner reads is a Notion page kept by the lead. | in force | procedure | DX149 | 0 | note only | house rule |
| R262 | One strategy is in formal review at a time. | in force | threshold | D15 | 2 | note only (the config key is not read) | house rule |
| R263 | A weekly loop picks the most binding constraint in a fixed order. | dead | threshold | - | 1 | note only | - |
| R264 | A fresh reviewer checks the lead's weekly plan, new sessions and theme stops, and can hold them. | in force | procedure | DX53 | 1 | note only | house rule |
| R265 | All rules in force live in one short document with a length limit a program checks; a new rule replaces or merges an old one, and decision records are history. | in force | principle | DX157 | 0 | note only | house rule |
