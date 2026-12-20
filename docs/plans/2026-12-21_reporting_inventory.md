# 报告规则清单（G194 第一步）

<!-- 2026-12-21: written by the researcher session of G194, before any charter text. Inventory only: no rule is changed. -->

## 1. 结论

**报告规则现在有效的有 113 条，64 条没有任何程序检查。59 条只写在仓库外的文件或笔记里，仓库里看不到。**

- **写法是一条一条往后加的。** 报告格式文件 162 行，按日期排，不按读者要找什么排。
- **同一条写在很多地方。** 55 条写在两处以上，22 条写在三处以上；最多的一条（每个方法配一句直觉和一个真实数字）写了 7 处。
- **8 条有矛盾，3 条已被替换但文字还在。** 见第 3 节。
- **41 条没有决定编号。** 多数是业主口头说的，只记了日期。
- **最新的一条几乎没有页面做到。** 仓库里 61 个网页，写过“怎么看”或“怎么读”的 11 个，有“说明什么”字样的 0 个。这条是今天才定的，旧页面不算错。

## 2. 怎么数的

读了：报告格式文件、研究员手册（都在仓库外）、方法论章程的报告一节、`CLAUDE.md`、工作方式技能、`docs/guides/` 里讲报告的六份指南、策略文件夹模板、以及检查程序的代码。主管的笔记里有 4 条别处没有，也列了进来。

一行一条规则；同一条写在几处，合成一行，`stated_in` 列出每一处。行号对应今天的文件。“有检查”指不照做时程序会拒绝，或由共用工具直接画好；只管一部分的，写明管哪一部分。没有列：读外部报告的摘要格式、数据验收报告、看板。

**表 1. 现在有效的规则**

| 部分 | 条数 | 没有检查 |
|---|---:|---:|
| 开头 | 9 | 9 |
| 必须有的部分 | 5 | 3 |
| 先说是什么 | 3 | 0 |
| 怎么比 | 9 | 5 |
| 数从哪来 | 8 | 6 |
| 图表 | 16 | 4 |
| 语言、编号、公式 | 8 | 5 |
| 怎么做的 | 3 | 2 |
| 主管的读法 | 8 | 8 |
| 失败和关闭 | 4 | 2 |
| 最差的几段 | 3 | 2 |
| 机器学习页 | 13 | 1 |
| 筛选和评审报告 | 6 | 2 |
| 主题结束 | 1 | 0 |
| 会话报告和回话 | 7 | 6 |
| 每日邮件 | 7 | 7 |
| 不能写的 | 3 | 2 |
| **合计** | **113** | **64** |

## 3. 矛盾和过时的

**表 2. 8 条有矛盾的**

| 编号 | 规则 | 和什么矛盾 |
|---|---|---|
| W014 | An idea still at the EDA stage has no return curve: show the baseline it would be judged against and the power. | DX136 lets an idea be fitted and drawn in the train sandbox; the charter's GL-9 already says 'outside the sandbox' |
| W023 | The first number of any book report is the book against a 60/40 at the same volatility, after costs. | same place claimed by the raw Sharpe and by the conclusion |
| W025 | The benchmark is the one the manifest declares; equal weight only when none is declared. | DX122 asks for SPY and 60/40 on every return chart; DX69 for SPY and equal weight on ML pages |
| W045 | Curves, drawdown, holdings and the table are daily; a coarser chart still computes drawdown from daily data. | ML pages may keep weekly points to stay under the size limit if the page says so (G51c) |
| W088 | Feature importance carries a 95% interval from resampled months. | DX155 asks for the spread across real folds instead; open O4 |
| W096 | A strategy folder holds exactly four documents: briefing, research log, backtest report, PM review. | the same guide adds the professional report as a fifth |
| W097 | No new reporting features are built until a strategy passes. | lifted for ML pages by DX69; the event-study, book-chart and lineage tools came later on request; no row ends the freeze |
| W115 | Which ETFs a holding rule binds is never marked on a page; counts only. | the rule it protected no longer constrains research (DX144); the list itself stays private |

**表 3. 3 条已被替换的**

| 编号 | 规则 | 被什么替换 |
|---|---|---|
| W049 | Event charts use a trading-day axis. | replaced the same evening by the calendar axis |
| W073 | The neighbour scan carries a luck line from random signals or a block bootstrap. | replaced on 2026-12-20: no line from random signals or resampling; show in sample beside out of sample |
| W113 | Each result, or each run, gets its own email. | replaced by DX129 |
