# 数据核验标准流程（Data Verification SOP）— 计划 v0.1

- 日期：2026-09-29
- 状态：**计划，待批准**。批准后按第 7 节分阶段实施
- 范围：进入 data lake、供研究和回测使用的全部数据集。首批覆盖 Databento CME 期货链和 ES 期权链，之后扩展到 yfinance ETF、FRED、VIX 指数
- 与现有代码的关系：扩展 `alpha_research/quant_data/qc.py`（目前只做 ETF 收盘价的 QC 预检），复用它的 `QCFinding` / `QCReport` 与 PASS / WARN / FAIL 语义，不另起一套

---

## 0. 为什么需要这份 SOP：已经在真实数据中发现的问题

以下问题都是在撰写本方案时，用真实数据或 SDK 源码验证过的，不是假设。

| # | 问题 | 证据 | 后果 |
|---|---|---|---|
| E1 | **个别结算价记录的会话日期（`ts_ref`）标错** | CLK0：2020-04-20 17:43:42 ET 收到的**最终**结算价记录（−37.63，`stat_flags=3`）的 `ts_ref` 是 **2020-04-17**。同一时段 CLM0 的记录日期都正确 | 现有逻辑"同一会话取最新的最终值"把 4/17 的正确最终值 18.27 覆盖成了 −37.63，4/20 只剩初步值。**这是一个静默的错误，没有任何报警** |
| E2 | **SDK 发现文件校验和不匹配时只发警告，不报错** | `databento/historical/api/batch.py` 中 sha256 不匹配时只调用 `warnings.warn(..., BentoWarning)`；我们的流程日志又过滤了 `BentoWarning` | 损坏的下载文件会被正常处理并入库。方案 A 下载后会删除原始文件，届时将无从追查 |
| E3 | **期限结构的排名由"当天有结算价的合约"推出** | `build_chain` 在已有数据的行里按到期日排序得到 rank | 如果某张合约缺失结算价，后面的合约会整体前移一位，曲线被错位标注。这是设计缺陷，目前还没在数据中观察到，但无法排除 |
| E4 | **Databento 会重新处理历史数据** | `get_dataset_condition`（GLBX.MDP3，2010-06-06 → 2026-09-27）返回的 5150 个日期中有 32 个是 `degraded`，而且它们的 `last_modified_date` 在 2026-08 到 2026-09 | 数据入库之后仍可能被供应商修改，必须有"修订监控"机制 |
| E5 | **删除类更新没有被应用** | 代码只保留 `update_action==1`，`==2`（删除）直接丢弃；2020-04 的样本中没有删除记录 | 如果历史中存在删除记录，已被撤回的数值会继续留在数据里。需要在全量数据上统计 |
| E7 | **CME 回收合约 ID** | E1D.OPT（2026 年 6–8 月）：ID 42993174 在 7/2 之前是 E1DN6 P6940，8/21 起是 E1DV6 P7475；3 个月内有 842 个 ID 对应过不止一个合约代码 | 如果每个 ID 只取最后一条合约定义，结算价就会记到错误的合约上。实测有 59 行日期早于合约自身的挂牌日。修复：每个"身份"=(ID, 合约代码, 到期日) 有自己的 [挂牌日, 到期日] 有效区间，每条记录只归属到当天有效的那个身份 |
| E8 | **理论结算价是占位价格** | E1D：`stat_flags=1`（最终 + 理论）的记录，一是挂牌后 32 秒发布的 0.00，二是前一晚发布的占位值。只有理论值的 1,676 行全部是 0.00，没有持仓量，和下一交易日实际结算价相差的中位数是 97 点 | 如果把它们当作最终值，会产生 1,374 条虚假的"最终值冲突"，甚至把 0.00 当成价格。修复：实际值优先；只有理论值时结算价设为空值（异常类型 `theoretical_only`） |
| E9 | **Databento 计数接口不适合核对 parent 代码的数据** | E1D：批量文件共 5,172,750 条，等于任务报告的 `record_count`；但计数接口只报 4,842,328 条，少了约 6%。流式接口也同样偏少，因为它们按请求开始时刻解析 parent，而批量任务包含了区间内新挂牌的合约 | 记录数核对改为和批量任务自身的 `record_count` 对比 |
| E10 | **旧协议时期（2010-06 至约 2015-11）的字段语义不同** | 结算价 `stat_flags` 只有 4/0（位 0 和位 1 都不用）；持仓量和成交量 100% 没有 `ts_ref`，次日美东 02:10/07:53/09:32 发布；周日还有重发记录 | 按新协议规则处理，2010–2015 年会被整批误杀：只有 185,538 行、91,927 条"只有理论值"、575,900 条记录缺少日期。修复：按数据判定旧格式（没有"实际"标记且存在未标记记录）；持仓量归到此前最近一次收到结算价的交易日（`inferred_session`）。修复后 260,269 行，2010 年起所有交易日齐全 |
| E11 | **同一结算价有两种价位** | ES 2020-03-02：清算价位 3065.10（flags 3）和交易价位 3065.00（flags 7）同时发布；旧格式时期是成对的 4/0，另外还有四舍五入后的单独 flags-0 记录 | 同一时间戳下选哪个等于随机，前后两个时期口径也不一致。修复：全时期统一使用清算价位（旧格式时期取成对记录中的 flags-0）。与 Yahoo 对比：CL/NG/SI/HG/谷物/NQ 完全相等的比例 ≥ 99.5%；ES 为 86%，差异就是两种价位的区别 |
| E12 | **合约到期时间被修正** | GCX1：到期时间 18:30 改为 17:30 UTC；SDA 12 月合约推迟一天。共 8 个 ID | 被拆成两个区间重叠的身份，1,994 条被判为歧义而丢弃，SDA 出现 2,018 行空值。修复：同一 (ID, 合约代码) 下到期日相差 30 天以内的视为同一身份，采用最新定义 |
| E13 | **"沿用"记录也会在当天上午出现，而股指到期日的最终结算恰好在上午** | CLH7 2016-12-05：周日 23:42 和周一 10:07（美东）各收到一条 53.52（上周五的价格），真实结算价是 19:05 的 53.76；ESU9 2019-09-20 的最终结算价 SOQ 3013.61 在 09:49 发布 | 一律排除中午前的记录，会误删 86 个到期日最终结算价；一律保留，又会产生 5 条虚假冲突。修复：中午前的结算价只有在当天之后还有新记录时才算沿用值 |
| E14 | **供应商标为 degraded 的日期确实缺数据** | 2014-06-12、2014-09-23/24/25：Databento 完全没有数据；2020-02-27、2020-06-30：有成交数据，但没有结算价统计记录 | 已知缺口，不能从 Databento 补回。报告中列为 WARN；回测时应视为缺失值，不能当作 0 收益（VA-003） |
| E15 | **仓库现有的 `get_data` 会静默截断 FRED 数据** | `get_data("DFF", start="2010-05-01")` 只返回 60 行（2026-06 至 07），没有任何警告 | 所有基于 `get_data` 的研究都可能拿到不完整的数据。已作为独立任务标记；本 SOP 的 L5 检验改为直接调用 FRED API |
| E16 | **期权在个别日期发布错误的"最终值"** | ES 期权 2016-08-22：1,924 张合约在 19:19 ET 收到错误的最终值 0.05，23:35 又重发了正确值；**2024-02-01：284 张合约 19:03 ET 已有正确最终值 25.75，第二天 08:47 ET 又收到一条错误的"最终值" 0.02** | "取最新值"在 2024-02-01 选中了 0.02，**284 个结算价是错的**。修复：同一交易日有多个不同的最终值时，选和当天初步实际值一致的那个（`final_conflict_resolved`）；只有找不到印证时才保留"取最新并标记" |
| E17 | **同一合约的代码写法变更** | ES 期权：2010 年 `EZH1 C0670` 改为 `ESH1 C0670`；2024 年 `ESZ5 C0800` 与 ` ESZ5 C800` 并存，两者挂牌和到期时间相同 | 被拆成两个身份，产生 10,236 条歧义记录。修复（**已被 E20 取代**）：同一 ID 下有效区间重叠的身份合并为一个 |
| E20 | **E17 的修复本身错了：挂牌日不是 ID 的分配日** | 期权核验（2026-09-30）发现 E1D 2024-03-01 深度实值看涨 C4555 结算 0.05。原始记录：ID 42382116 四个月内换了 5 个合约（`D1AG4 C17350` → `E1DJ4 C6800` → `D3AJ4 C19110` → `E1DK4 C4555` → `E2DM4 P5580`）；`E1DK4` 的挂牌日 03-15 是整个到期系列的挂牌日，而这个行权价 04-22 才拿到这个 ID。按"有效区间重叠即改名"，3 月的 `E1DJ4 C6800` 价格被贴到了 `E1DK4 C4555` 上 | 修复：身份按**定义的首次接收时间**时点分配——某个交易日只认当时已收到且未到期的定义；改名必须合约条款相同（类别、行权价、到期日 30 天内）且在旧合约到期前出现；到期日修订不回溯（E2DF5 2025-01-09 → 01-08）。期货重建结果与签字版完全一致；期权全部重新下载重建。回归测试用真实记录 `e1d_2024_recycle_*.csv` |
| E21 | **周末交易日** | GC 2011-08-07、CL 2014-02-23（周日），ES 期权 2023-07-15、2024-12-07（周六）：周五结算价重发并带周末 ts_ref，另有一条错误的 CLJ4 102.21 | 流程丢弃周末交易日（`weekend_session` 异常）；期货核验把周末交易日列为 FAIL（原来的日历检查只看纽交所开市日，漏掉了）。顺带修正了 GCZ1 2011-08-05 的持仓量（原值来自周日重发，现为周一早上正常发布的值） |
| E22 | **核验脚本自身的错误** | ① `exchange_calendars` 的 CMES 日历缺少耶稣受难日等真实交易日 → 改用已签字的 ES 期货交易日作参照；② 期权下界容差 1 tick 太紧：实测中位缺口正好 0.50（期权和期货各按 0.25 取整）→ 改为 2 tick + 2e-4×内在价值，在报告中注明是看过首轮结果后修改的 | 核验脚本的阈值修改必须写明原因，且大偏差（身份错误导致的数百点缺口）仍然失败 |
| E23 | **节假日电子盘交易的交易日归属** | 分钟线（2026-10-12）：独立日、劳动节、马丁·路德·金纪念日等节假日 CME 电子盘有半天交易但没有结算，按 CME 规定这些成交归入下一个交易日；按“芝加哥时间 + 7 小时”取日期会把它们记在节假日当天（每个品种约 95 天） | 流程把非交易日的 K 线顺延到下一交易日；交易日参照 = 已签字期货链 ∪ 交易所实际开市的降级日。**`exchange_calendars` 不能直接用作参照**：它把 CME 节假日的半天电子盘也算作交易日（第一次修复因此没有生效） |
| E24 | **门槛测错对象：近月合约 ≠ 活跃合约** | 分钟线核验第一轮：要求近月结算价 ≥ 99% 落在当天价格区间，黄金/白银/铜/SR3/SDA 只有 62–86%；这些天近月合约中位只有 2–7 个成交分钟，交易所按价差定结算价 | 门槛改为交易充分的合约日（≥ 60 个成交分钟，任意排名），排除股指到期日（SOQ）和降级日；实测 99.2–100%。研究中“近月”应以活跃合约为准（FUT-KI-4） |
| E18 | **成对的 0.00 占位价格** | ES 期权 2011-09-16：行权价 250 的看涨和看跌期权都是 0.00，而期货在 1211 | 不可能的价格会进入波动率曲面。修复：同一行权价的看涨和看跌期权同时为 0 时，两者都丢弃（`zero_pair_placeholder`）；只有一边为 0 的深度虚值期权保留 |
| E19 | **流程教训：更换 API key 会改变批量任务的归属** | 新 key 属于另一个 Databento 用户，旧任务全部 404；重建时删除输出目录，连 manifest 一起删掉了 | 已补上：manifest 在原始数据目录下保留一份带时间戳的历史副本；驱动脚本发现任务不可访问时会重新提交，并对服务器 5xx 错误重试 |
| E6 | **ES.OPT 只包含季度期权** | 2026-09-24 的 11 个到期日最近一个在 12-18（85 天后）；月度和周度期权在 EW、EW1–4、E1A 等其他 parent | 按 30 天期限做的研究（比如 VIX 复制、波动率风险溢价）数据不足。这属于数据范围的决策（见第 8 节） |

**结论：**"取最新值""丢弃看不懂的记录"这类静默处理不可接受。每一层都需要独立的检查；发现冲突要**标记并隔离**，由人来决定怎么处理。

---

## 1. 原则

1. **未经核验不得使用**：数据集版本没有 PASS 或已确认的 WARN 报告时，`get_data` 和 review 流程拒绝读取。
2. **默认怀疑每一层**：供应商源数据、传输、我们自己的解析和构建代码都可能出错，所以每一层都有自己的检查，而不是只在最后看一眼结果。
3. **冲突不静默处理**：发现矛盾时标记、隔离、写入报告，禁止用"取最新""取第一个"掩盖。
4. **能用已知答案检验的，就用已知答案**：交易所规则中的恒等式（比如 ZQ 最终结算价等于 100 减去当月 EFFR 均值）和历史事件的真实数值，优先于统计阈值。
5. **一切可复现**：每个数据版本都有 manifest，记录文件哈希、记录数、供应商质量状态、代码版本和核验报告编号。
6. **例外必须登记**：合法的异常（比如 CL 的负价格）写进例外清单，注明理由、证据来源、复核人和日期；不能靠放宽阈值来绕过。
7. **核验器本身也要被测试**：对数据注入已知故障，确认每一项检查都能抓到（第 6 节）。

---

## 2. 核验层级

| 层 | 目的 | 执行时机 | 失败处理 |
|---|---|---|---|
| **L0 传输完整性** | 下载的文件完整、没有缺失、没有损坏 | **下载时，删除原始文件之前** | FAIL：停止入库 |
| **L1 结构与类型** | 字段、类型、主键、取值范围、哨兵值 | 构建之后 | FAIL |
| **L2 完整性与日历** | 交易日齐全、合约序列连续、换月正确 | 构建之后 | FAIL / WARN |
| **L3 数值合理性** | 交易所规则、价格限制、无套利关系 | 构建之后 | FAIL / WARN |
| **L4 时点正确性（PIT）** | 每个值都归到正确的会话，发布时间可信，下游不会用到未来数据 | 构建之后 + 回测时 | FAIL |
| **L5 跨源对账** | 和独立来源、交易所恒等式对得上 | 构建之后（部分每月跑一次） | FAIL / WARN |
| **L6 已知答案测试** | 历史关键事件的真实数值能被复现 | 每次构建，同时作为单元测试 | FAIL |
| **L7 可复现与血缘** | 能重建、能追溯、能发现供应商的修订 | 每次构建 + 每月一次 | FAIL / WARN |

### L0 传输完整性（下载时执行）

| 检查 ID | 内容 | 级别 |
|---|---|---|
| L0.1 `checksum` | 独立重新计算 sha256，和批量任务 `list_files` 返回的哈希比对；**同时把 SDK 的校验失败警告升级为异常**（修复 E2） | FAIL |
| L0.2 `file_coverage` | 请求区间内每个月都有对应文件，文件数等于应有月数，没有 0 字节文件 | FAIL |
| L0.3 `record_count` | 每个文件读出的原始记录数等于 `metadata.get_record_count` 对同一查询返回的值 | FAIL |
| L0.4 `vendor_condition` | 保存逐日的 `get_dataset_condition`（状态 + `last_modified_date`）快照；`degraded` 日期列入报告，`missing` 或 `pending` 判为失败 | WARN / FAIL |
| L0.5 `manifest` | 每个月写一条 manifest：job id、文件名、sha256、字节数、原始 / 保留 / 输出记录数、供应商状态、git commit、包版本 | FAIL（写不出就不入库） |

### L1 结构与类型

| 检查 ID | 内容 | 级别 |
|---|---|---|
| L1.1 `schema` | 列名、列顺序、数据类型和约定一致（参见 `CHAIN_COLUMNS` / `OPTION_CHAIN_COLUMNS`） | FAIL |
| L1.2 `primary_key` | 期货 `(session_date, root, rank)` 和 `(session_date, instrument_id)` 唯一；期权 `(session_date, instrument_id)` 唯一；主键无空值 | FAIL |
| L1.3 `sentinel` | 任何数值列出现 `UNDEF_PRICE` / `UNDEF_STAT_QUANTITY`（i64 最大值）即失败，必须先转成空值 | FAIL |
| L1.4 `enum_domain` | `stat_type`、`option_type ∈ {C,P}`、`instrument_class`、`stat_flags` 的取值都在已知范围内 | FAIL |
| L1.5 `deletes` | 统计各统计类型下 `update_action==2` 的记录数；大于 0 且代码没有正确应用删除时判为失败（修复 E5） | FAIL |
| L1.6 `timezone` | 时间戳一律为 UTC；`session_date` 是没有时区的交易日 | FAIL |

### L2 完整性与日历

| 检查 ID | 内容 | 级别 |
|---|---|---|
| L2.1 `session_calendar` | 实际交易日和 `exchange_calendars`（CMES / NYMEX / CBOT / COMEX / CFE）对比：缺失的交易日列出来；日历上没有、数据里却出现的交易日判为失败 | WARN / FAIL |
| L2.2 `cross_section_consensus` | 某个品种缺了一个交易日，而大多数品种在那天都有数据，判为失败（弥补交易所日历在各品种之间的差异） | FAIL |
| L2.3 `contract_sequence` | **rank 由合约定义推出**：当天所有存续的单月合约按到期日排序得到期望序列，实际数据必须和期望序列一一对应，缺失的合约应该留空，而不是让后面的合约前移（修复 E3） | FAIL |
| L2.4 `roll_continuity` | rank 0 的合约只在到期日之后变更，每次变更正好前移一位 | FAIL |
| L2.5 `option_grid` | 每个交易日、每个到期日：看涨和看跌期权都有，行权价数量不低于阈值，行权价间距符合合约规格 | WARN |
| L2.6 `coverage` | 起止日期符合请求（沿用 `qc.py` 的逻辑） | FAIL / WARN |

### L3 数值合理性

**期货**

| 检查 ID | 内容 | 级别 |
|---|---|---|
| L3.1 `price_domain` | 结算价 ≤ 0 判为失败，除非在例外清单里（比如 CLK0 在 2020-04-20 的 −37.63） | FAIL |
| L3.2 `tick_conformity` | 结算价是交易最小变动价位或清算最小变动价位的整数倍（参考 `stat_flags` bit2） | WARN |
| L3.3 `price_limits` | 当天的变动不超过交易所的涨跌限制（`statistics` 里的 17 和 18 类记录）；另外用稳健 z 分数（相对滚动 MAD）找异常跳变 | FAIL / WARN |
| L3.4 `theoretical_settle` | 统计 `stat_flags` bit1=0（理论结算价）的占比；rank 0 或 1 出现理论价格要报警 | WARN |
| L3.5 `stale_settle` | 流动性好的合约连续 N 天结算价完全相同 | WARN |
| L3.6 `oi_volume` | 持仓量和成交量是非负整数；持仓量出现异常跳变要报警 | FAIL / WARN |
| L3.7 `curve_shape` | 相邻合约的价差比率在合理范围内（阈值按品种校准） | WARN |

**期权**（每个交易日、每个到期日）

| 检查 ID | 内容 | 级别 |
|---|---|---|
| L3.8 `bounds` | 0 ≤ C ≤ F·DF，0 ≤ P ≤ K·DF；不低于内在价值（容差取决于行使方式，先查合约规格确认是美式还是欧式） | FAIL |
| L3.9 `monotonic_strike` | 看涨期权随行权价递减，看跌期权随行权价递增（容差 1 个最小变动价位） | FAIL |
| L3.10 `convexity` | 蝶式价差 ≥ −1 个最小变动价位 | FAIL |
| L3.11 `parity_forward` | 用平价关系从各行权价推出的隐含远期，在同一到期日内离散度低于阈值，并且和标的期货结算价的差异低于阈值 | FAIL / WARN |
| L3.12 `implied_vol` | Black-76 隐含波动率可解，落在 [1%, 300%] 之间；波动率微笑上没有单点尖峰 | WARN |
| L3.13 `calendar` | 同一在值程度下，时间价值随到期时间单调不减 | WARN |

### L4 时点正确性（PIT）

| 检查 ID | 内容 | 级别 |
|---|---|---|
| L4.1 `ts_ref_monotonic` | 同一合约、同一统计类型下，按接收时间排序时，会话日期不能倒退；**倒退的记录会被标记，不参与结算价的选择**（修复 E1） | FAIL（标记）+ 隔离 |
| L4.2 `final_conflict` | 同一合约、同一会话有多个价格不同的最终值时判为失败，不允许静默取最新（修复 E1） | FAIL |
| L4.3 `available_after_session` | `settle_available_at` 不早于该品种的结算时间；持仓量的 `available_at` 晚于会话日 | FAIL |
| L4.4 `as_of_contract` | 提供 `as_of(df, decision_ts)` 工具函数：把 `available_at` 晚于决策时点的值屏蔽掉。用期货和期权数据作信号的策略必须通过它取数，并用单元测试保证不会读到决策时点之后的值 | FAIL |
| L4.5 `decision_policy` | 默认规则：t 日的数据在 t+1 日执行时使用；如果要在当天使用，只能用决策时点之前已经发布的初步值，并且必须在策略的 manifest 里声明 | 规则 |

### L5 跨源对账

| 检查 ID | 内容 | 类型 | 级别 |
|---|---|---|---|
| L5.1 `zq_identity` | 每张到期的 ZQ 合约，最终结算价 = 100 − 当月每日 EFFR 的日历日均值（FRED `DFF`），容差 0.5bp（首轮校准时确认交易所的取整规则） | **交易所恒等式** | FAIL |
| L5.2 `sr3_identity` | 每张到期的 SR3 合约，最终结算价 = 100 − 参考季度内 SOFR 的复利值（FRED `SOFR`），容差 0.5bp | **交易所恒等式** | FAIL |
| L5.3 `yahoo_continuous` | 在非换月日，把 rank 0 结算价和 yfinance 连续合约（`CL=F`、`NG=F`、`GC=F`、`SI=F`、`HG=F`、`ZC=F`、`ZS=F`、`ZW=F`、`ZN=F`、`ES=F`）的收盘价对比：看绝对差的中位数、落在 0.5% 以内的比例、日收益的相关性 | 独立来源 | WARN |
| L5.4 `index_basis` | ES rank 0 和 SPX 收盘价（`^GSPC`）：日收益相关性 ≥ 0.995，基差落在持有成本的合理区间 | 独立来源 | WARN |
| L5.5 `vix_replication` | 用 ES 期权结算价按 VIX 方法论计算 30 天方差，和 `^VIX` 收盘比较差异的分布（需要月度到期的期权，见第 8 节） | 端到端 | WARN |
| L5.6 `etf_second_source` | ETF 价格：yfinance 湖和 IBKR 日线历史（`TRADES` 与 `ADJUSTED_LAST`，只读、只取历史数据）比较。每个代码取最近 2 年全部交易日 + 更早的 60 个随机抽样日（固定种子），只比较 IBKR 有数据的区间（早于 IBKR 第一根 K 线的日子只计数）：① 未复权收盘价（湖里按自身拆股比例换到 IBKR 的拆股复权口径）看绝对差的中位数和落在 0.5% 以内的比例，超差日 ≥ 5 天且占比 > 5%（不计公司行为前后 2 个交易日）判 FAIL；最近窗口内有任何超差（含公司行为边缘），或更早抽样日中非事件超差占比 > 5%，判 WARN；② 复权日收益和 `ADJUSTED_LAST` 比：非事件日 5bp 以内的比例 < 80% 判 FAIL、< 95% 判 WARN；相关性只在最近窗口里算，且只在湖里日收益标准差 ≥ 0.1% 时才作为门槛（< 0.99 FAIL，< 0.999 WARN；短债类基金收益太小，舍入误差主导相关性）；③ 用 IBKR 复权/未复权之比的跳变推出除息日，和湖里的分配日对比，从 IBKR 第一次复权调整起算（更早的除息日 IBKR 没有调整，只计数），只在比值平稳（非事件日跳变中位数 ≤ 2e-5）时检查，否则报“未检查”，只判 WARN；IBKR 没有某个代码的数据判 WARN。请求限速（每 10.5 秒最多一次），原始响应缓存在共享根目录 `data/ibkr_cache/`（不进 git）。需要先登录 IB Gateway/TWS，命令：`python -m alpha_research.quant_data.verify_etf --ibkr-crosscheck [--symbols ...] [--sample N] [--port 4001]`，报告写到 `data/verification/yfinance/bars/etf_us/<日期>/ibkr_crosscheck.{json,md}`，并在数据台账记一条 `verify`（不记签字）。连不上时给出提示直接退出，什么都不写。操作步骤见 `docs/guides/IBKR_SETUP_GUIDE.md` 的 L5.6 一节（Stooq 自 2026-10 起用浏览器验证挡住脚本下载，已删除） | 独立来源 | FAIL / WARN |
| L5.7 `retrieval_path` | 随机抽几个月，比较批量下载和流式接口的结果；已经做过一次，80/80 行一致 | 检验我们自己的代码 | FAIL |

### L6 已知答案测试（黄金样本）

每一项同时写成单元测试，下面这组 CL 数值已用原始记录核实：

| 样本 | 期望值 |
|---|---|
| CLK0 结算价 2020-04-16 / 04-17 / 04-20 / 04-21 | 19.87 / **18.27** / **−37.63** / 10.01 |
| CLM0 结算价 2020-04-17 / 04-20 / 04-21 / 04-22 | 25.03 / 20.43 / 11.57 / 13.78 |
| `^VIX` 收盘 2020-03-16 | 82.69 |
| L5.1 / L5.2 的每一个到期合约 | 由交易所恒等式给出 |

规则：**以后每发现一个数据异常，都要为它新增一个黄金样本**，作为回归测试。

### L7 可复现与血缘

| 检查 ID | 内容 | 频率 |
|---|---|---|
| L7.1 `lineage` | registry 数据版本关联 manifest（L0.5）和核验报告编号 | 每次 |
| L7.2 `determinism` | 随机重新下载一个月并重建，输出的 Parquet 内容哈希应当一致 | 每次抽 1 个月 |
| L7.3 `vendor_revision_watch` | 重新查询 `get_dataset_condition`，凡是 `last_modified_date` 晚于我们入库时间的日期，重新入库并重新核验（对应 E4） | 每月 |
| L7.4 `run_lineage` | review 流程在回测结果里写入 `data_lineage.json`，记录用到的数据版本和核验报告编号 | 每次回测 |

---

## 3. 流程

```
下载（逐月）
  └─ L0（校验和 / 文件覆盖 / 记录数 / 供应商状态 / manifest）  ← 必须在删除原始文件之前完成
       └─ 构建（归并统计数据：处理删除记录，排除日期倒退的记录，检测最终值冲突）
            └─ L1 → L2 → L3 → L4
                 └─ L5 → L6
                      └─ 生成报告 → 定状态 PASS / WARN / FAIL → 写回 registry
                           └─ 使用门槛：get_data 和 review 只读取 PASS 或已确认 WARN 的版本
```

- **FAIL**：这个数据版本进入**隔离**状态（registry 标为 `quarantined`），不会被任何读取接口返回。
- **WARN**：报告里必须写上确认说明（谁、什么时候、理由），之后才能使用。
- **首次入库的数据集**：由你审阅报告摘要并签字后才能使用。
- **例外清单** `config/data_exceptions.yaml`：字段包括 `dataset`、`key`（合约和日期）、`check_id`、`justification`、`evidence`（来源链接或原始记录）、`reviewer`、`date`。
- **供应商异常日志** `docs/data/vendor_anomalies.md`：记录每个疑似供应商端的问题（比如 E1），包括原始记录、我们的处理方式、是否已向供应商报告。
- **频率**：每次增量更新跑 L0–L4 和 L5 的一部分；每月跑一次完整的 L5–L7 和修订监控。
- **手动下载的文件**（G106，2026-12-12）：pysystemtrade、Ken French、AQR、Cboe 的文件由人在你同意后下载，放进 `data_lake/inbox/<source>/`；代码只读本地文件夹，不联网。入库、核验（每项 PASS / WARN / FAIL）和签收的命令见 `docs/guides/local_file_ingest.md`。首次入库同样要你签收。
- **VIX 期货和 VIX 类 ETF**（G117，2026-12-13）：Cboe 的逐合约结算价（`cboe/futures_chain/vx/1d`）和六只产品的 Yahoo 日线（`yfinance/bars/vix_etp/1d`，单独一份数据集、单独签收）互相核对：用结算价重算标普 VIX 期货指数，再和产品的日收益比较，拆股比例或杠杆日期写错就会露出来。Cboe 的文件和由它算出的序列都不提交、不外发。
- **Comparison-line funds** (G312, DX217, 2026-12-28): QQQ and DIA from Yahoo, a dataset of their own (`yfinance/bars/benchmark_etf/1d`, its own sign-off), display data only. `verify_benchmark_etf` adds to the ETF checks: the same sessions as SPY, `ret_total` rebuilt, the split and first trading days, and calendar-year returns against the funds' prospectuses (PASS up to 0.25 points, WARN up to 1.00, FAIL above). Dividends are summed by fiscal year against the distributions per unit in the SEC filings (FAIL above 0.015 a share), and the ex-date spacing and count are listed for review: the price checks use the vendor's own dividend list and do not see a missing or doubled row. No second price vendor day by day.
- **ETF dividend gaps** (G313, 2026-12-28; `yfinance/bars/etf_us/1d`): Yahoo's dividend list loses and doubles rows, and the total-return check cannot see it because it reads the same list. `alpha_research/quant_data/dividend_calendar.py` judges each fund by its own payment calendar (the rule is in words in its docstring): a payment missing where the calendar expects one; two of like size within 12 days; a fund that stopped (last payment more than 400 days before its last price); a fund too short to judge (fewer than 6 payments, which also catches a list that vanished). `verify_etf` compares what it finds with `docs/data/known/etf_us_dividend_gaps.csv` (kinds `missing`, `doubled`, `stopped`, `short`): a new finding, a too short fund without its `short` row included, is FAIL `dividend_gap_new`; a listed gap is WARN `dividend_gap_known`, also when the rule does not find it today; a listed row whose place in the vendor's list has changed is WARN `dividend_gap_gone`; a listed short fund says nothing. The report's line says how many known rows are found today and how many only carried on, and names listed funds that were not checked. `ingest_etf_bars` prints the new findings of the funds it just wrote and counts them in its ledger event, without changing its exit code. A FAIL informs: no data is removed or held back, and reads go by the owner's sign-off. **When a lost payment rings:** 24 days after its usual day if the fund also paid near that day one and two years before; otherwise only when the payment two years after has arrived (and the one a year after is there). One lost payment can be two rows. **What stays unseen:** a wrong amount, a day wrong by less than 24 days, a lost special payment, one of two payments within 24 days of each other, a loss in a fund's first year, and the second of the same payment lost two years running. A new row is looked up in two public sources, then added to the file as `vendor_error`, `real` or `open`; a new ETF with fewer than 6 payments gets a `short` row. A damaged list file is refused with its line (the verifier stops; the ingest says the check FAILED). The lake is corrected only on the owner's word. History: `docs/data/history/2026-12-28_etf_dividend_gaps.md`.

## 4. 报告

- 路径：`data/verification/{provider}/{kind}/{universe}/{version}/report.json` 和 `report.md`
- 内容：总体状态、每项检查的计数、主要问题（最多 50 条，附上合约和日期）、degraded 日期、用到的例外条目、manifest 哈希、代码版本
- 实现：扩展 `QCFinding`，加上 `dataset`、`key`、`check_id` 三个字段，保留原有字段以兼容现有调用

## 5. 容差初始值（首轮全量运行后校准）

| 检查 | 初始值 | 校准方法 |
|---|---|---|
| L3.3 跳变 z 分数 | 稳健 z > 8 报 WARN | 看全历史的分布，目标误报率低于 0.1% |
| L3.7 相邻合约价差 | 按品种分位数设定（1% / 99%） | 用全历史数据 |
| L3.11 平价远期离散度 | 5bp | 首轮统计后确定 |
| L5.1 / L5.2 恒等式 | 0.5bp | 确认交易所取整规则后收紧 |
| L5.3 和 Yahoo 的差异 | 非换月日 95% 的日子在 0.5% 以内 | 首轮统计后确定 |
| L5.6 ETF 和 IBKR 的差异 | 收盘价 0.5%（超差 > 5% 且 ≥ 5 天判 FAIL）；收益 5bp（95% / 80%）、相关性 0.999 / 0.99 | 2026-11-18 首轮全量（114 个代码）后校准：除 QUAL 外所有分歧都在 IBKR 的早期历史，于是各项只比较 IBKR 实际覆盖的区间，旧抽样日按比例判；相关性只看最近窗口且要求日收益标准差 ≥ 0.1%。同一批缓存重算结果从 40 PASS / 70 WARN / 4 FAIL 变成 86 / 27 / 1，剩下的 FAIL 是 QUAL（湖里缺 2026-10-23 之后的 4 拆 1） |
| L2.5 行权价数量下限 | 20 | 看历史分位数 |

阈值每次调整都要在研究日志里记录理由：本 PR 在 `alpha_research/research/tracker/` 下的条目文件（G220；旧的 `STRATEGY_TRACKER.md` 已冻结）。

## 6. 测试核验器本身（故障注入）

对一份干净的数据样本逐一注入下列故障，断言对应的检查能抓到：

| 注入的故障 | 应触发的检查 |
|---|---|
| 某行的会话日期改成前一个交易日（复现 E1） | L4.1 / L4.2 |
| 删掉 rank 1 这张合约的某一天数据 | L2.3（不能出现 rank 前移） |
| 结算价乘以 100 | L3.3 |
| 插入 i64 最大值 | L1.3 |
| 复制一行 | L1.2 |
| 把 `available_at` 改到会话日之前 | L4.3 |
| 期权某个行权价的价格让单调性被破坏 | L3.9 |
| 篡改下载文件的 1 个字节 | L0.1 |
| 少一个月的文件 | L0.2 |

故障注入测试属于 `tests/unit/`，离线运行，每次提交都跑。

## 7. 实施计划

**进度（2026-09-29）**：方案已批准。P0 的代码和测试已完成：
- E1 / E5 / L1.3：`clean_statistics`（`connectors/databento_futures.py`）。CL 2020-04 的黄金样本通过，唯一的异常正是那条日期标错的记录
- E3：rank 由合约定义推出，缺失合约留空，不再整体前移
- E2 / L0.1–L0.5：`io/databento_batch.py`，包括独立的 sha256 和大小校验、SDK 校验警告升级为异常、逐月文件覆盖、记录数核对、`condition.json` 快照、manifest。两条入库流程都已接入
- 13 个 L0 故障注入测试 + 36 个 connector 测试，全部通过；执行流程写成了 `data-verify` skill

P0 ⑥ 已完成（2026-09-29）：期货全量回补后又经历 4 轮"核验 → 发现问题 → 修复 → 本地重建"（E10–E14）。当前版本的核验报告在 `data/verification/databento/futures_chain/cme/2026-09-29/`，状态 **WARN**，等待你签字。其中 ZQ 恒等式 107/107 通过，CL 黄金样本通过，Yahoo 独立来源对比通过。报告由 `scripts/verify_futures_chain.py` 生成，它就是 P1 核验命令行工具的原型。

| 阶段 | 内容 | 前置条件 |
|---|---|---|
| **P0（立即；阻塞 ES 期权回补）** | ① 校验和强制执行（E2）；② 归并逻辑：排除日期倒退的记录、检测最终值冲突、应用删除记录、拦截哨兵值（E1、E5）；③ rank 由合约定义推出（E3）；④ 两个入库流程都写 manifest 并保存供应商状态快照（L0.4、L0.5）；⑤ 把 CL 2020-04 写成黄金样本测试；⑥ 用已保留的期货原始文件重建期货链，并统计全历史中日期倒退、最终值冲突、删除记录的数量 | 无 |
| **P1** | 建立 `quant_data/verify/` 模块和命令行入口；期货链的 L1、L2、L4；生成报告；registry 状态 | P0 |
| **P2** | 期货的 L3；L5.1 / L5.2 交易所恒等式；L5.3 / L5.4 独立来源对比 | P1 |
| **P3**（已开始，2026-09-29） | ES 季度期权已入库但**未放行**：成对 0.00 占位价格（4,925 行不可能的价格）、2016/2024 年集中出现的最终值冲突（疑似回收 ID 的新合约记录，需要按接收时刻归属身份）、身份歧义 10,236 条，都待处理。原计划内容：期权的 L3（无套利检查、平价远期、隐含波动率）；L5.5 VIX 复制（需要先决定期权范围） | P1 + 第 8 节决策 |
| **P4** | ETF（yfinance 对比 Stooq）、FRED（修订与发布时间）、VIX 指数的核验；review 流程的使用门槛；回测结果的血缘记录 | P1 |
| **P5** | 完整的故障注入测试集；每月修订监控自动化 | P2–P4 |

## 8. 待你决策

1. **ES 期权的范围**（按 statistics 全历史的计费体积）：只要季度的 ES.OPT（46GB）；加上 **EW3**（第 3 周周五到期，推测对应标准月度到期日，需以 CME 合约规格确认，49.5GB）和 **EW**（月末，58.7GB）；还是再加上周度期权（EW1/2/4 共约 55GB，E1A–E1D 等每个 5–9GB）。做 30 天期限的研究至少需要月度期权。按方案 A 逐月处理，磁盘峰值仍然只有几 GB。
2. **E1（CLK0 日期错误）要不要向 Databento 报告？** 需要用你的账户提交工单。我可以把原始记录整理好。
3. **ETF 的第二数据源用 Stooq 可以吗？**
4. **首次入库的数据集，由你审阅报告后签字放行**，你同意这个流程吗？
