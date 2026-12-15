# Literature basis for the ML research process

<!-- 2026-12-05: created by researcher ml-lit-basis for the research lead (owner decision DX83). Every citation was checked against its source on 2026-12-05. -->
<!-- 2026-12-06: DX87 entries by the research lead: the real AUC's zero point, the random-price reference, the timing term as the read of timing skill. -->

The ML process in [ml_research_process.md](ml_research_process.md) (DX69, DX79, DX80, DX82) is built from parts that
come from the literature: triple-barrier and meta-labels, uniqueness weights, purged validation, permutation
importance, shuffled-label controls, planted-signal power checks and shrinkage. How the parts are combined, and every
threshold and constant, is this repo's own design. The last sections list the numbers that have no literature behind
them, the known weaknesses, and the sources that could not be verified.

**How the sources were checked.** Each source was found on 2026-12-05 on the publisher, journal, NBER, SSRN, arXiv,
PubMed Central or author page. Authors, year, title and venue were confirmed, and the point we attribute to it was
confirmed in the full text where the text was readable, otherwise in the abstract; the "Checked" column says which.
*Advances in Financial Machine Learning* (AFML) was checked against the book's text (the copy the repo's
[chapter 7 note](../../knowledge/books/2026-06-17_advances_financial_ml/notes/ch07_notes.md) cites; the PDF is not in
git) and Wiley's contents listing. Of the 35 candidate sources from the lead's and the G55 researcher's lists, 33 are
confirmed (5 of them only in part: the point was checked against an abstract, a contents page or a secondary
description), 2 are corrected and none is dropped; one detail (a DOI) is dropped and three further sources found while
checking could not be verified (see the end).

Step codes (A1 to A6, B1 to B7, C1 to C10) are those of the process guide. "G55 plan" means
`knowledge/studies/2026-12-04_afml_two_model/plan.md` on the G55 branch (draft PR #208); its sections are cited by
step number or letter.

## 直觉理解 (plain-words intuition, DX85)

<!-- 2026-12-05: added by the research lead on the owner's word (DX85): every method comes with its intuition. Written in Chinese for the owner; numbers are from the G55 plan and its control files. -->
<!-- 2026-12-06: researcher afml-etf-meta (G55) added IC and the drop-a-group refit; numbers from the G55 plan s.12 AH and AR. -->

每个方法先用白话说清楚：它在量什么、为什么这样做、我们自己的一个数字。技术细节和出处在后面的表里。

**标签**

- **三重障碍标签。** 对每个入场日画三条线：上线、下线（各等于这只 ETF 一个月的正常波幅，$1\sigma\sqrt{21}$）和 21 个交易日的期限。先碰上线记 +1，先碰下线记 −1，到期都没碰记 0。它不问"21 天后涨没涨"，而问"先赚到一个月的正常波幅，还是先亏掉这么多"，更接近真实持仓的止盈和止损。
- **L-cash（相对现金）。** 线画在"超过现金利息的累计收益"上。长期上涨的 ETF 更容易先碰上线，各 ETF 的上碰率大约在 39% 到 63% 之间。模型只要认出"这是一只长期上涨的 ETF"就能得分，不需要会择时。
- **L-drift（相对自身漂移）。** 先扣掉这只 ETF 自己的长期平均涨幅再画线，于是每只 ETF 的上碰率都接近 50%。模型只有判断出"现在比它平时好还是差"才得分。好比评价一个学生，不看绝对分数（好学生总是高分），看他这次比自己平时高还是低。
- **漂移为什么要收缩。** 一只年波动 20% 的 ETF，即使有 16 年数据，平均涨幅的估计误差也有约 5%/年，和涨幅本身一样大。所以不能全信它自己的历史，要往同类的平均值靠：5 年历史的 ETF 只信自己 17%，20 年的信 44%（权重 $T/(T+25)$）。

**模型和权重**

- **两个模型。** 模型一判断方向（做多、做空或不动）。模型二不判断方向，只判断"模型一这一次靠不靠谱"，靠谱就多下注，不靠谱就少下或不下。像一个分析师出观点，另一个人决定给多少额度。
- **从概率到仓位，$m = 2\Phi(z) - 1$。** 把"模型二认为这次会对的概率"换成仓位大小。概率 50% 时仓位为 0；按 AFML 的公式，60% 对应约 16% 的仓位，75% 对应约 44%。把握越大仓位越大，但不会因为一点点把握就满仓。
- **唯一性权重。** 每天都发一个存续 21 天的标签，相邻标签用的几乎是同一段行情，信息是重复的。重复的要打折：一个标签和另外 20 个标签重叠，就只算约 1/21 个独立样本。折算后全样本的有效样本量约 2.65 万（计划 A6）。
- **清洗和禁入期。** 训练集里凡是和测试期在时间上重叠的标签都删掉，测试期之后再空出一段。否则模型等于提前看过一部分考题。
- **两种模型都同意才算数。** 逻辑回归只会画直线，树模型能画弯线。思路完全不同的两种模型得出同一结论，才不太可能是某个模型自己的怪癖。

**对照**

- **AUC。** 随机抽一个"后来涨了"的样本和一个"后来跌了"的样本，模型给前者打分更高的概率。0.5 等于抛硬币，1 等于全对。我们的对照线 0.49 到 0.51，就是"和抛硬币分不出来"的范围。
- **IC（信息系数）。** 特征和后来结果的相关系数（按排序算）。IC 0.05 的意思是特征只稍微领先结果，单看一次几乎看不出来，要靠大量样本累积。G55 逐 ETF 的有效样本约 2.65 万，IC 0.05 的假信号 20 次全找到；日期层面 2006–2021 只有约 192 个互不重叠的 21 日窗口，IC 0.10 也只找到 15 次和 14 次。
- **负对照（打乱标签）。** 把标签的时间顺序打乱，让特征和结果之间不可能有真实关系，再把整条流程原样跑一遍。这时正确读数应该是 0.5。读出 0.55 就说明流程自己在作弊（某处偷看了未来）。好比体检前先拿一杯清水去化验，化验出糖就是仪器有问题。
- **为什么按块打乱。** 行情有连续性，同一个月里的标签彼此相似。逐日打乱会把这种连续性也打碎，对照就比真实数据"容易"。所以按 21 天整块搬动，块内保持原样。
- **为什么 AUC 在"ETF × 年"内算。** 把不同 ETF、不同年份的打分混在一起排名，会把"哪只 ETF、哪一年整体偏高"也算进预测能力里。前两版负对照就栽在这里：一个只知道各 ETF 历史上碰率的预测器，本应读 0.5，合并计算却读 0.444。只在同一只 ETF 的同一年内比较，这个假象就消失了。好比比较各班学生成绩时先在班内排名，否则比的是哪个班的卷子容易。
- **`etf_effect` 为什么不进对照模型。** 这一列是"这只 ETF 过去标签的上碰率"，本身就是用标签造出来的。标签打乱后它仍然带着打乱后的标签信息，会把零点拉偏。所以对照里拿掉它，另用代码检查证明它从不使用未来的标签。
- **为什么真实 AUC 不拿 0.5 当零点（DX87）。** 在同一只 ETF、同一年里比较前后两个样本时，前一个样本“之后 21 天”的走势，正好落在后一个样本“过去 21 到 252 天”的特征里。前一个样本涨了，后一个样本的过去收益就偏高。所以哪怕价格是纯随机游走，按过去 63 天收益打分也读 0.365，反过来打分读 0.635。好比两场考试共用了一部分题目，两场的分数自然连在一起，不能再当作两次独立的考试。打乱标签的负对照切断了标签和走势的联系，看不见这个偏移，所以它只查泄漏。
- **随机价格参照线（DX87）。** 把每天所有 ETF 的涨跌一起乘同一个随机的正负号：每天波动多大不变，方向变成抛硬币，过去的走势对以后不再有任何信息，而上面说的重叠照样存在。把真实数据上拟合好的模型原样拿去给这些假世界打分，读出的 AUC 就是这个模型自己的零点。合成数据上，一个没有任何本事的树模型在数据本身读 0.585，在 10 个假世界里平均读 0.586。真实 AUC 和这条线比，不和 0.5 比。
- **植入信号对照。** 往数据里加一列我们自己造的、强度已知的假信号，看流程能不能找出来。强度 IC 0.05 的假信号 20 次里找到 20 次，说明这个强度的真信号不会被漏掉；强度为 0 的 20 次里误报 0 次，说明流程不会无中生有。日期层面 IC 0.10 的只找到 15 次和 14 次，低于 16 次的线，所以"市场状态"类的读数一律标"低于检出能力"。好比验钞机出厂前先拿真钞和假钞各试 20 张。
- **每侧至少 2.5 个标准误（抽多少次）。** 抽样次数少，平均值自己就会晃。线到 0.5 的距离是 0.01，要求它至少是平均值晃动幅度的 2.5 倍，否则流程即使没问题也常常因为运气出线。抽 20 次时只有 1.5 倍，抽 60 次时是 2.6 倍。

**特征重要性**

- **样本外置换重要性。** 把某一列特征的值打乱，看模型在没见过的数据上成绩掉多少。掉得多，说明模型真的在用它。必须在样本外量：在纯噪声数据上，树模型在样本内 20 次里有 20 次把一列噪声读成"有用"，样本外是 0 次和 2 次。
- **噪声带（B5）。** 在标签被打乱的世界里，每个特征也会偶然显得"有点用"。先量出这种偶然的范围，真实结果超出这个范围才算数。
- **按族一起读。** 高度相关的特征会互相替代：打乱其中一个，模型改用另一个，成绩几乎不掉，看起来两个都不重要。所以相关的特征先作为一族一起打乱（A4 里有 31 对相关系数在 0.7 以上）。
- **整组拿掉重训（消融）。** 把一组特征整组拿掉、重新训练，看样本外成绩掉多少。和打乱不同，重训时模型可以改用别的特征补上，所以掉得少，可能是这组没用，也可能是别的特征替代了它。G55 里种入 IC 0.05 的周期信号，拿掉周期族重训，20 次里只检出 0 次和 1 次；种入 IC 0.05 的季节信号 S1，拿掉它重训，检出 20 次和 16 次。

**结果评估**

- **静态倾斜和择时（Lo 分解）。** 组合赚钱有两个来源：一直多拿长期上涨的资产（倾斜），或者在对的时候加仓、减仓（择时）。前者买指数就能得到，后者才是模型的本事，所以要分开报。
- **会不会择时，读组合的择时项（DX87）。** 仓位在 t 日收盘定好，乘的是 t+1 日的收益，不拿两个样本互相比，所以没有上面说的重叠。G55 里打乱标签后，择时部分的夏普均值是 0.03 到 0.05（线是 0.25）。“模型有没有择时本事”以它和它的区间为准，AUC 只作描述。
- **和同敞口、同贝塔的基准比。** 一个平均七成仓位做多的策略，在牛市里本来就该赚钱。要和"同样仓位的 SPY 加现金"比，才知道模型有没有多做出什么。
- **不只看夏普。** 夏普高但偶尔大亏的策略，和夏普略低但回撤小的策略，前者未必更好。所以夏普和最大回撤、Calmar、尾部指标一起报。

<!-- 2026-12-06: entries below added by researcher ml-deliverable-builder (G51) for the shared builder's panels; numbers are G50's trend books, from the builder's rebuild of G50's saved outputs. -->

- **叠放图。** 把累计收益、每只资产的仓位和回撤画在同一条时间轴上，一眼能看出什么时候赚、当时拿着什么、亏在哪一段。G50 的趋势门控组合平均只用七成仓位，所以它的曲线比 SPY 低并不说明它差，要和回撤、Calmar 一起看。
- **β 和尾部。** β 量组合跟着 SPY 走多少：β 0.13 意味着 SPY 跌 10%，组合平均只跟跌约 1.3%。平均意义上的 β 会掩盖崩盘时的表现，所以还要看 SPY 最差 5% 的日子和每一段大跌：G50 的趋势门控（HGB）在 2020 年新冠崩盘那一段亏了 22%，同期 SPY 跌了 34%。
- **和正态模型比。** 假设每天的涨跌互相独立、呈钟形分布，用组合自己的波动和夏普模拟一万遍，看真实的最大回撤排在第几。排在 90% 左右或更高，说明真实的尾部比钟形分布肥，或者亏损会连成串：SPY 的 −55% 排在约 89%，99% 的单日预期亏损（ES）是正态模型的 1.67 倍。
- **关键事件案例。** 只用 SPY 自己的价格找出每一段跌超 15% 的行情，再看每个组合在下跌前、下跌中和反弹时各做了什么。事件先定、后看组合，所以挑不出对自己有利的时段：2006 到 2025 年按这条规则共找到 10 段。
- **F1。** 模型说"会涨"的信号里有多少真涨了是精确率，真涨的里面模型抓到了多少是召回率，F1 是两者的调和平均。F1 没有天然的零点：三类各占约三分之一时，乱猜的宏 F1 也有约 0.33，所以它总和"打乱标签"及"只知道各 ETF 测试年之前的类别份额"两个参照放在一起读。
- **校准。** 模型说"有六成把握"的那些信号，应该真有约六成做对。下注大小直接由这个概率算出（概率 75% 对应约 44% 的仓位），概率系统性偏高就会系统性地下注过大；AUC 只看排序，量不出这一点，所以另画可靠性曲线，报 Brier 分数和对数损失。
- **逐只标的。** 选一只 ETF，看它的价格、它对组合的累计贡献、模型给它的仓位和仓位背后的概率。所有标的的贡献加起来正好等于组合超过现金的收益（104 只 ETF 就是 104 条贡献曲线相加），所以能看出盈亏来自哪几只、哪几段。

<!-- 2026-12-06: entries below added by researcher ml-deliverable-builder (G51b); the 0.22 / 0.21 readings are G55's smoke run on synthetic random walks (not a result), the 0.25 line and the 39%-63% shares are from the G55 plan and the entries above. -->

- **基率参照为什么一年内不变。** 参照预测器只知道"这只 ETF 在测试年开始前已经结束的标签里，涨、平、跌各占多少"，一整年用同一组数，所以在"ETF × 年"这一层里它给每个事件的分数都一样，AUC 按构造正好是 0.5。若改用"截至当天的滚动份额"，同一层里先出现的跌会拉低后面事件的分数，正好和还没出现的标签反着走：G55 在合成随机游走上读出 0.22（L-cash）和 0.21（L-drift），远低于 0.5，却不是任何信号。
- **组合层面的对照。** 把整条流程用在打乱的标签上，组合层面的读数也该落在线以内：G55 的计划里，打乱标签后择时部分的夏普要低于 0.25 才算流程干净，读到 0.25 以上就说明流程本身能造出收益。读数、线和抽了多少次放在一张表里，过没过由构造器按线来算，不用人去读。
- **各次运行并排。** 同一个模型换一种标签或者换一次运行，数字放进同一张表，才看得出差别从哪里来。L-cash 里长期上涨的 ETF 先碰上线的比例可达 63%，L-drift 把它拉回到 50% 左右；两种标签的 AUC、择时部分和大跌时的净敞口并排放，才分得清模型的分数有多少只是认出了漂移。

<!-- 2026-12-06: entries below added by researcher ml-deliverable-builder (G51d, PP-127) for the per-underlying view's model-output sub-panels, one per scale; the q-to-m numbers use AFML's m = 2Φ(z) − 1 as in 从概率到仓位 above. -->

- **模型输出：概率与下注大小。** 模型一概率、模型二概率 q 和由 q 算出的下注大小 m 都在 0 到 1 之间，所以放在同一格。概率 0.5 等于抛硬币，这时 m 为 0；按 AFML 的公式，q = 0.60 换成 m ≈ 0.16，q = 0.75 换成 m ≈ 0.44。
- **模型输出：方向。** +1 做多，−1 做空，0 不下注。方向只说押哪边，押多少看上一格的下注大小。方向不经过 0 直接翻边时，持有权重也从正变负（比如从 +0.7% 变成 −0.7%）或反过来，权重图上那一周标一个 ◆ 反手。
- **模型输出：年化波动。** 用过去一段日收益算出、换成一年尺度的波动：年化 20% 相当于每天大约 ±1.3% 的典型涨跌（20% ÷ √252）。它和概率不在一个量级，所以单独一格；按波动定仓位时，波动从 20% 升到 40%，同样的风险预算下仓位减半。

<!-- 2026-12-16: entries below added by researcher ml-lit-basis (G140, allocator literature); sources and pages in knowledge/studies/2026-12-16_allocator_literature/review.md. -->

**配置器（把几个信号合成一本账，G140）**

- **等风险（ERC）。** 让每个信号对整本账波动的贡献一样大，而不是投一样多的钱。一个年波动 3% 的久期利差信号和一个 16% 的股票信号放在一起，等钱时股票贡献了几乎全部风险；等风险时低波动的那个要拿到约 5 倍的钱。
- **分散乘数（Carver 的 FDM）。** 几个相关性不高的信号平均之后，合成信号的波动会变小，乘一个数把它放回原来的尺度，公式是 $1/\sqrt{w^\top H w}$。7 个信号、两两相关 0.2、等权时乘数约 1.78；Carver 把它封顶在 2.5，负相关按 0 算（Systematic Trading 第 132、297 页）。
- **对"谁更好"的估计要收缩。** 16 年月度数据里，一个 IC 0.05 的信号，它的权重倾斜只该保留约三分之一（Grinold & Kahn 表 11.4 的公式 $T\cdot IC^2/(1+T\cdot IC^2)$，其中 $T=195$ 个月，得 0.33）；只看最近 12 个月时只该保留 3%。
- **预测组合之谜。** 理论上按表现加权更好，实际中等权常常赢，因为估计权重本身的误差吃掉了好处（Smith & Wallis 2009）。
- **配对夏普差的标准误。** 两本账一起涨跌（相关 0.9）时，16 年里它们夏普差的标准误约 0.11；完全不相关时约 0.35。所以"新配置器比旧的好 0.1"在我们的数据里几乎看不出来。
- **对称正交化（Löwdin / Klein & Chow）。** 把几个相关的信号变成互不相关的版本，同时让每个新信号尽量像原来那个，因此还能叫原来的名字；主成分（PCA）也能去相关，但第一主成分往往是"所有东西一起涨"，失去经济含义。

## Labels

| Step in our process | Source | What we take from it | What we changed | Checked |
|---|---|---|---|---|
| Triple-barrier labels L-cash and L-drift (G55 plan step 2; A2) | López de Prado, M. (2018). *Advances in Financial Machine Learning*. Wiley. ISBN 978-1-119-48208-6. Sections 3.3, 3.4, 4.6. | An event is labelled by the first of three barriers touched: an upper and a lower barrier set from a volatility estimate, and a time limit. The label depends on the whole path. | Barriers sit on the cumulative excess return over cash (L-cash), or over cash plus the ETF's drift (L-drift), not on the price; closes only; symmetric $\pm 1\,\sigma_{t_0}\sqrt{21}$ with a 21-session limit. A time-out is labelled 0: AFML allows this but prefers the sign of the return, and section 4.6 advises dropping neutral labels. | 2026-12-05, book text 3.3, 3.4, 4.6; Wiley contents |
| L-drift: the ETF's own past mean is the line the path is measured against (DX73) | Brown, S. J. & Warner, J. B. (1985). Using daily stock returns: the case of event studies. *Journal of Financial Economics* 14(1), 3–31. https://doi.org/10.1016/0304-405X(85)90042-X. Brown, S. J. & Warner, J. B. (1980). Measuring security price performance. *Journal of Financial Economics* 8(3), 205–258. https://econpapers.repec.org/RePEc:eee:jfinec:v:8:y:1980:i:3:p:205-258 | "Mean adjusted returns": an event-window return minus the security's own average return over an estimation window before the event (days −244 to −6). In their simulations this simple model detected a 1% abnormal return about as often as the market model (75.6% against 80.4%). | The mean uses all data before $t_0$, is taken in Sharpe units and shrunk toward the class (rows below), and enters a barrier label rather than an abnormal-return test. | 2026-12-05, 1985: full text (author-hosted PDF). 1980: bibliographic record and the authors' own summary of it in the 1985 paper |
| Why the drift is taken out: a static tilt is not timing (A4, C3; G55 plan step 9.6) | Lo, A. W. (2008). Where do alphas come from? A new measure of the value of active investment management. *Journal of Investment Management* 6(3). https://web.mit.edu/Alo/www/Papers/active.html | A portfolio's expected return splits into a static part (average weights times average returns) and a dynamic part (the sum of covariances between weights and returns); only the dynamic part is timing. | Applied per ETF and asset class to the books; L-drift is built so that its label carries no static part. | 2026-12-05, abstract (author page; journal listing) |
| The historical mean is the bar a timing signal must beat (A5, C2) | Welch, I. & Goyal, A. (2008). A comprehensive look at the empirical performance of equity premium prediction. *Review of Financial Studies* 21(4), 1455–1508. https://doi.org/10.1093/rfs/hhm014. Campbell, J. Y. & Thompson, S. B. (2008). Predicting excess stock returns out of sample: can anything beat the historical average? *Review of Financial Studies* 21(4), 1509–1531. https://doi.org/10.1093/rfs/hhm055 | Welch and Goyal: the usual predictors of the equity premium do not beat the historical mean out of sample. Campbell and Thompson: with sign restrictions many do, by a small but economically meaningful margin. | Each ETF's past mean is a mandatory no-model baseline (A5); in L-drift it is also the line the label is measured against. | 2026-12-05, abstracts (RePEc, NBER, Harvard DASH) |
| Time-series momentum and its net long position (feature family A, primary rule, C4) | Moskowitz, T. J., Ooi, Y. H. & Pedersen, L. H. (2012). Time series momentum. *Journal of Financial Economics* 104(2), 228–250. https://doi.org/10.1016/j.jfineco.2011.11.003. Goyal, A. & Jegadeesh, N. (2018). Cross-sectional and time-series tests of return predictability: what is the difference? *Review of Financial Studies* 31(5), 1784–1824. https://ideas.repec.org/a/oup/rfinst/v31y2018i5p1784-1824..html. Huang, D., Li, J., Wang, L. & Zhou, G. (2020). Time series momentum: is it there? *Journal of Financial Economics* 135(3), 774–794. https://doi.org/10.1016/j.jfineco.2019.08.004 | Moskowitz, Ooi and Pedersen: an asset's own past 12-month excess return predicts its next return across 58 futures and forwards; the effect lasts about a year, then partly reverses. Goyal and Jegadeesh: for single stocks, most of the gap between time-series and cross-sectional strategies comes from the time-varying net long position of the time-series one. Huang et al.: asset by asset there is little evidence of time-series momentum, and a strategy built on historical sample means does about as well. | The primary rule (G52 tsmom) and feature family (A) follow Moskowitz et al.; the other two papers are why L-cash results are read against drift (L-drift), net exposure (C4) and the static tilt (C3). | 2026-12-05, Moskowitz et al.: abstract (AQR page), [repo note](../../knowledge/papers/paper_notes_moskowitz_tsmom_2012.md); the other two: abstracts (RePEc, SMU, WashU) |
| The drift estimate is noisy; estimate it in σ units (L-drift's $\hat\mu$) | Merton, R. C. (1980). On estimating the expected return on the market: an exploratory investigation. *Journal of Financial Economics* 8(4), 323–361. https://doi.org/10.1016/0304-405X(80)90007-0 (NBER Working Paper 444) | The accuracy of a mean-return estimate depends only on the calendar length of the sample; a variance estimate improves with finer sampling. Over realistic spans the sample mean is nearly useless while the variance is well estimated. | The mean is shrunk in Sharpe units and multiplied back by the ETF's own pre-$t_0$ standard deviation, the part that is estimated well. | 2026-12-05, full text, appendix (NBER working paper) |
| Shrink each ETF's drift toward its class (L-drift, $w = T/(T+T_0)$) | James, W. & Stein, C. (1961). Estimation with quadratic loss. *Proceedings of the Fourth Berkeley Symposium on Mathematical Statistics and Probability* 1, 361–379. https://projecteuclid.org/euclid.bsmsp/1200512173. Efron, B. & Morris, C. (1975). Data analysis using Stein's estimator and its generalizations. *Journal of the American Statistical Association* 70(350), 311–319. https://doi.org/10.1080/01621459.1975.10479864. Jorion, P. (1986). Bayes-Stein estimation for portfolio analysis. *Journal of Financial and Quantitative Analysis* 21(3), 279–292. https://ideas.repec.org/a/cup/jfinqa/v21y1986i03p279-292_01.html | When three or more means are estimated together, shrinking each toward a common value beats the separate sample means in total squared error (James and Stein); Efron and Morris give the empirical-Bayes reading with data examples; Jorion applies it to expected returns in portfolio choice. | The target is the asset-class mean, and the weight uses a constant $T_0$ fixed in advance rather than one estimated from the data. | 2026-12-05, records and abstracts (Project Euclid, JASA, Cambridge) |
| $T_0 = 25$ years: the standard error of a Sharpe ratio | Lo, A. W. (2002). The statistics of Sharpe ratios. *Financial Analysts Journal* 58(4), 36–52. https://doi.org/10.2469/faj.v58.n4.2453 | Under IID returns the estimated Sharpe ratio has standard error $\sqrt{(1+\mathrm{SR}^2/2)/T}$; serial correlation changes how it annualises. | For a small Sharpe ratio this is about $1/\sqrt{T}$ with $T$ in years, which with an assumed spread of 0.2 gives $T_0 = 1/0.2^2$ (see "Our own choices"). | 2026-12-05, full text (eq. 9) |

## Models and weights

| Step in our process | Source | What we take from it | What we changed | Checked |
|---|---|---|---|---|
| Two models: model one sets the side, model two the size (G55 plan steps 4 and 5; DX79 section 2) | AFML sections 3.6, 3.7. Joubert, J. F. (2022). Meta-labeling: theory and framework. *Journal of Financial Data Science* 4(3), 31–44. https://www.pm-research.com/content/iijjfds/4/3/31 (also SSRN 4032018) | Meta-labeling: a second model learns whether to act on a first model's side, which gives a bet / no-bet label and a probability to size with. Joubert sets out the framework and tests its parts in a controlled experiment. | Model one is itself an ML model with three classes; model two trains only on model one's out-of-sample signals (nested walk-forward); it can size a bet down to zero but never flips the side. | 2026-12-05, AFML: book text. Joubert: journal and SSRN listings and the SSRN abstract (full text paywalled) |
| Uniqueness weights for model one; effective sample size (A1, A6) | AFML sections 4.2 to 4.5 | Labels that overlap in time share returns and are not IID. A label's average uniqueness is the mean over its life of one over the number of concurrent labels. | We also read the sum of uniqueness as the effective sample size; AFML uses the mean uniqueness to set the sample fraction in bagging. Repo concept: [effective sample size](../../knowledge/brain/concepts/CONCEPT-005-effective-sample-size.md). | 2026-12-05, book text |
| Return-attribution weights for model two | AFML section 4.6 | Weight a label by the absolute sum of the returns attributed to it, each day's return divided by the number of concurrent labels. AFML notes this does not work with a neutral class. | Simple excess (or drift-adjusted) returns divided by $\sigma_{t_0}$ instead of log returns, normalised to mean 1; used only for the binary model two, whose labels have no neutral class. | 2026-12-05, book text |
| From probability to bet size; averaging active bets (G55 plan step 5; DX79 section 2) | AFML sections 10.3, 10.4 | Size $m = 2\Phi(z) - 1$ from a test statistic $z$ of the predicted probability; the position is the average size of all bets still active. | $m = 0$ when $q \le 0.5$, so model two never flips a side; no size discretisation (AFML 10.5), weekly trading instead; equal-risk scaling with a 5% volatility floor is ours. | 2026-12-05, book text (the formula for $z$ is an image in our copy; the plan's $z = (q-0.5)/\sqrt{q(1-q)}$ follows its snippet 10.1) |
| Purge and embargo in validation (B1) | AFML chapter 7 | k-fold cross-validation leaks when labels overlap; drop training labels that overlap the test period and embargo the period after it. Repo note: [chapter 7](../../knowledge/books/2026-06-17_advances_financial_ml/notes/ch07_notes.md). | Annual expanding walk-forward with a 21-session gap; purged 5-fold cross-validation only inside the importance reads. | 2026-12-05, book text and repo note |
| `etf_effect`: one shrunk target-encoding column instead of 104 ETF dummies (G55 plan step 3 H) | Micci-Barreca, D. (2001). A preprocessing scheme for high-cardinality categorical attributes in classification and prediction problems. *ACM SIGKDD Explorations* 3(1), 27–32. https://doi.org/10.1145/507533.507538 | Replace a category with many levels by its target statistic, blended with a prior, with more weight on the level's own value the more observations it has. | Prior = the ETF's asset-class value; weight $n/(n+k)$ with $n$ the summed uniqueness of finished labels and $k = 300$ fixed in advance; only labels that ended before $t$. | 2026-12-05, bibliographic record and a secondary description (Pargent et al., arXiv 2104.00629); the original's weight function was not checked |
| `etf_effect`: target leakage and ordered statistics (B1, B4) | Prokhorenkova, L., Gusev, G., Vorobev, A., Dorogush, A. V. & Gulin, A. (2018). CatBoost: unbiased boosting with categorical features. *Advances in Neural Information Processing Systems 31*. https://arxiv.org/abs/1706.09516 | A target statistic $(\sum_j y_j + a\,p)/(n + a)$ that includes the example's own label leaks the target and shifts the feature's distribution between training and test; computing it only from earlier examples ("ordered" statistics, natural when data are ordered in time) avoids this. Their prior weight $a$ plays the role of our $k$. | The order is calendar time and a label counts only after it ends ($t_1 < t$); a code check and a tamper test enforce it. | 2026-12-05, full text, section 3 |
| Two model types, one linear and one tree (B6) | Gu, S., Kelly, B. & Xiu, D. (2020). Empirical asset pricing via machine learning. *Review of Financial Studies* 33(5), 2223–2273. https://doi.org/10.1093/rfs/hhaa009 | Linear, tree and neural models compared on the same data; all methods agree on the same dominant predictors. | The rule that a read counts only when logistic regression and gradient-boosted trees agree is ours. | 2026-12-05, abstract (RePEc, NBER) |

## Controls

| Step in our process | Source | What we take from it | What we changed | Checked |
|---|---|---|---|---|
| Noise world and planted signals: measure false detections and power before any real read (B2, B3) | Brown & Warner (1985), above | Simulation on random securities and dates, with and without a known abnormal return added on the event day, counting how often a method rejects with no effect and how often it detects a known one. | A synthetic feature of known IC (0, 0.05, 0.10) on the real labels, 20 draws per cell, lines fixed in advance (16/20 and 2/20). | 2026-12-05, full text (sections 2 and 3) |
| (same) | Harvey, C. R. & Liu, Y. (2020). False (and missed) discoveries in financial economics. *Journal of Finance* 75(5), 2503–2553. https://doi.org/10.1111/jofi.12951 | A double bootstrap with a planted truth: a chosen share of strategies keep their mean, the rest are set to zero, and a test's false discoveries and misses are counted. Current methods lack power to find outperforming managers. | We plant in features, not in strategy returns, and the true share is set by us, not estimated in sample. | 2026-12-05, arXiv abstract and HTML text |
| (same) | AFML section 8.6; López de Prado, M. (2020). *Machine Learning for Asset Managers*. Cambridge University Press (Elements in Quantitative Finance). ISBN 978-1-108-79289-9. Appendix A | Importance methods tested on synthetic data with informative, redundant and noise features (AFML); "Testing on Synthetic Data" (MLAM appendix A). | The synthetic feature is planted on real labels, not on a fully synthetic dataset. | 2026-12-05, AFML: book text; MLAM: publisher's contents page only |
| Negative control: shuffled labels through the whole walk-forward (B4) | Ojala, M. & Garriga, G. C. (2010). Permutation tests for studying classifier performance. *Journal of Machine Learning Research* 11, 1833–1863. https://www.jmlr.org/papers/v11/ojala10a.html | Test 1: permute the labels and rerun the whole cross-validated fit; p-value $= (\#\{\text{null runs at least as good}\} + 1)/(k+1)$; its Monte Carlo standard deviation is at most $1/(2\sqrt{k})$; they use 100 to 1,000 permutations. | Labels move in 21-session blocks because of serial dependence; we test the null centre (a mean inside a band), not a p-value; 60 draws. | 2026-12-05, full text |
| (same) | Lipsitch, M., Tchetgen Tchetgen, E. & Cohen, T. (2010). Negative controls: a tool for detecting confounding and bias in observational studies. *Epidemiology* 21(3), 383–388. https://doi.org/10.1097/EDE.0b013e3181d61eeb | A negative control repeats the analysis where the hypothesised mechanism cannot act but the sources of bias remain; a non-null result signals bias without saying which kind. | Shuffled labels keep each ETF's base rate and the block structure but break the link to the features. | 2026-12-05, full text (PubMed Central) |
| Block shuffles of labels; month-block bootstrap intervals (B4, B5, DX79 importance) | Künsch, H. R. (1989). The jackknife and the bootstrap for general stationary observations. *Annals of Statistics* 17(3), 1217–1241. https://doi.org/10.1214/aos/1176347265. Politis, D. N. & Romano, J. P. (1994). The stationary bootstrap. *Journal of the American Statistical Association* 89(428), 1303–1313. https://doi.org/10.1080/01621459.1994.10476870 | Resample blocks of consecutive observations, of fixed length or of random geometric length, to keep serial dependence; consistent when the block length grows more slowly than the sample. | Fixed 21-session label blocks moved together for all ETFs (without replacement in design 1, with replacement in designs 2 and 3); calendar-month blocks for importance intervals; block length not tuned. | 2026-12-05, abstracts (Project Euclid, library record) |
| AUC within ETF and test year (B4, C1; DX82) | Parker, B. J., Günter, S. & Bedo, J. (2007). Stratification bias in low signal microarray studies. *BMC Bioinformatics* 8, 326. https://doi.org/10.1186/1471-2105-8-326 | With no signal, cross-validated AUC can fall far below 0.5 (they report values under 0.3) when test predictions are pooled across folds: training and test class shares move against each other and shift the scores from fold to fold. Averaging per-fold AUCs avoids it. | Our folds are test years and the shift comes from an expanding-window score that absorbs earlier test years; we also stratify by ETF. | 2026-12-05, full text (PubMed Central) |
| (same) | Forman, G. & Scholz, M. (2010). Apples-to-apples in cross-validation studies: pitfalls in classifier performance measurement. *ACM SIGKDD Explorations* 12(1), 49–57. https://doi.org/10.1145/1882471.1882479 | $\mathrm{AUC}_{merge}$ (scores pooled across folds) silently requires scores calibrated across folds; $\mathrm{AUC}_{avg}$ (AUC per fold, averaged) does not. For F1 they recommend pooling the true-positive, false-positive and false-negative counts across folds. | A weighted average: each stratum by the uniqueness of its $\pm 1$ events. F1 from the pooled confusion matrix, as they recommend. | 2026-12-05, full text |
| (same) | Janes, H. & Pepe, M. S. (2008). Adjusting for covariates in studies of diagnostic, screening, or prognostic markers: an old concept in a new setting. *American Journal of Epidemiology* 168(1). https://doi.org/10.1093/aje/kwn099. Janes, H. & Pepe, M. S. (2009). Adjusting for covariate effects on classification accuracy using the covariate-adjusted receiver operating characteristic curve. *Biometrika* 96(2), 371–382. https://doi.org/10.1093/biomet/asp002 | Accuracy studies should adjust for covariates that shift the marker. The covariate-adjusted ROC curve averages covariate-specific ROC curves weighted by the covariate's distribution among cases; its AUC is the matching weighted average of stratum AUCs. | Strata are ETF × test year (a covariate and a time split), weighted by uniqueness rather than by the distribution of cases. | 2026-12-05, 2008: abstract. 2009: bibliographic record and search excerpts of the PubMed Central text (the page itself was blocked for our reader) |
| (same) | Airola, A., Pahikkala, T., Waegeman, W., De Baets, B. & Salakoski, T. (2011). An experimental comparison of cross-validation techniques for estimating the area under the ROC curve. *Computational Statistics & Data Analysis* 55(4), 1828–1844. https://doi.org/10.1016/j.csda.2010.11.018 | Cross-validation schemes give AUC estimates with different biases on small samples; leave-pair-out is close to unbiased. | Not used directly; one more reason to read an AUC only next to its shuffled-label and base-rate references. | 2026-12-05, abstract (RePEc, University of Turku repository) |
| Stop rules written before the run; no retuning after a failed control; look log (B7, C7, C8) | Arnott, R., Harvey, C. R. & Markowitz, H. (2019). A backtesting protocol in the era of machine learning. *Journal of Financial Data Science* 1(1), 64–74. https://doi.org/10.3905/jfds.2019.1.064 | Seven categories: an ex-ante economic foundation; multiple testing ("keep track of what is tried"); data and sample choice; cross-validation ("out of sample is not really out of sample"); model dynamics ("refrain from tweaking the model"); complexity; research culture. | Turned into numbered stop rules, the look log and the one-real-read rule. | 2026-12-05, full text |

## Importance

| Step in our process | Source | What we take from it | What we changed | Checked |
|---|---|---|---|---|
| Out-of-sample permutation importance (DX79 section 1, C1) | Breiman, L. (2001). Random forests. *Machine Learning* 45(1), 5–32. https://doi.org/10.1023/A:1010933404324 | Permute one variable in the out-of-bag data and measure how much the error rises. | Out-of-sample folds of purged cross-validation instead of out-of-bag data; log loss; any model. | 2026-12-05, full text, section 10 |
| (same) | AFML sections 8.3, 8.4 | Mean decrease accuracy: out of sample, any classifier, purged and embargoed cross-validation. Correlated features share importance (substitution effects); impurity importance (MDI) is in-sample. | Read by feature family first, correlated features read as a pair; month-block bootstrap intervals. | 2026-12-05, book text |
| Families and pairs instead of single correlated features (DX79 section 1) | Strobl, C., Boulesteix, A.-L., Kneib, T., Augustin, T. & Zeileis, A. (2008). Conditional variable importance for random forests. *BMC Bioinformatics* 9, 307. https://doi.org/10.1186/1471-2105-9-307. López de Prado (2020), *Machine Learning for Asset Managers*, chapter 6 "Feature Importance Analysis" | Strobl et al. (2008): permutation importance favours correlated predictors; permuting within groups of the other variables (conditional importance) corrects it. López de Prado (2020) chapter 6: feature importance analysis. | Families are fixed in advance by meaning (G55 plan step 3), not found by clustering; no conditional permutation. | 2026-12-05, Strobl: abstract (PubMed Central, BMC). MLAM: publisher's contents page only; that chapter 6 treats clustered importance comes from secondary descriptions and was not checked in the book |
| Importance on shuffled labels gives the noise band (B5) | Altmann, A., Toloşi, L., Sander, O. & Lengauer, T. (2010). Permutation importance: a corrected feature importance measure. *Bioinformatics* 26(10), 1340–1347. https://doi.org/10.1093/bioinformatics/btq134 | PIMP: permute the response $s$ times, refit, collect each feature's null importances, then fit a normal, lognormal or gamma distribution (or use them directly) for a p-value. They run $s$ = 50 to 100 and report gains already at $s$ = 10. | 20 block shuffles and an empirical band, no fitted distribution. | 2026-12-05, full text |
| No in-sample or impurity importance as a headline (DX79 section 1) | Strobl, C., Boulesteix, A.-L., Zeileis, A. & Hothorn, T. (2007). Bias in random forest variable importance measures: illustrations, sources and a solution. *BMC Bioinformatics* 8, 25. https://doi.org/10.1186/1471-2105-8-25 | Random-forest importance is biased toward predictors with more categories or different scales, through biased split selection and bootstrap sampling with replacement. | — | 2026-12-05, abstract (PubMed Central, BMC) |

## Evaluation

| Step in our process | Source | What we take from it | What we changed | Checked |
|---|---|---|---|---|
| Every number next to its references: shuffled-label value, no-model baselines (C2, A5) | Ojala & Garriga (2010); Welch & Goyal (2008); Campbell & Thompson (2008); Huang et al. (2020); Brown & Warner (1985), all above | A score means something only against a null run of the same pipeline and against the simplest benchmark (the historical or own mean). | Several references side by side (noise world, shuffled labels, base-rate predictor, past mean, buy and hold, equal weight, the primary rule alone, a random gate) and no single test. | See above |
| Fixed tilt against timing (C3) | Lo (2008), above | Static and dynamic parts of expected return. | Applied per ETF, side, year and asset class. | See above |
| Compare at equal exposure and beta (C4) | Goyal & Jegadeesh (2018), above | A time-series strategy's edge can be its net long position. | Exposure- and beta-matched baselines (owner, 2026-12-04). | See above |
| Sharpe with its error, the tail and the number of trials (C5, C8) | Lo (2002), above. Bailey, D. H. & López de Prado, M. (2014). The deflated Sharpe ratio: correcting for selection bias, backtest overfitting and non-normality. *Journal of Portfolio Management* 40(5), 94–107. https://doi.org/10.3905/jpm.2014.40.5.094 | A Sharpe ratio carries estimation error and serial-correlation effects (Lo); deflate it for the number of trials and non-normal returns (Bailey and López de Prado). | ML studies count every look in the look log; the deflated Sharpe ratio is applied by the repo's review gate, not inside an ML study. | 2026-12-05, Lo: full text; Bailey and López de Prado: abstract (SSRN) |
| Power before the read; what the study can say (A6, C10) | Harvey & Liu (2020), above | Missed discoveries matter as much as false ones; low power hides real effects. | Power read from planted signals of the study's own data (B3). | See above |

## Our own choices, no literature behind the number

| Choice | Where | Where it came from |
|---|---|---|
| AUC band 0.49 to 0.51 for the negative control | B4; G55 plan step 8 | Written in the plan on 2026-12-04, before any data; the plan gives no derivation. It stayed the same through all three designs. With the spread seen in design 1 (standard deviation 0.030 across draws) and 20 draws, the band's edge sat only 1.5 standard errors from 0.5. |
| Timing-Sharpe line, absolute mean at most 0.25 | B4; G55 plan step 8 | No derivation in the plan. |
| Instrument check band 0.495 to 0.505 | B4; G55 plan item AA | Set with design 2 (owner-approved); no derivation. Under design 3 the base-rate predictor reads exactly 0.5 by construction (its score is constant within a stratum; 120 of 120 draws, plan item AN). |
| Detection lines 16/20 and 2/20 | B3; G55 plan step 8, taken from G52 plan section 6 | G52 wrote 16/20 as "80% detection", the common power convention (no source checked); 2/20 has no stated basis. With 20 draws a pipeline with exactly 80% power passes 16/20 only 63% of the time, and one with a 5% false-detection rate fails 2/20 7.5% of the time (binomial arithmetic). |
| $k = 300$ | `etf_effect`; G55 plan step 3 (H) | An assumed true spread of 0.06 in (up rate minus down rate) within a class and a variance of at most 1 for a $\pm1$ label give $1/0.06^2 \approx 280$, rounded to 300; the plan says this matches $T_0 = 25$ years at about 12 independent labels a year. The form $n/(n+k)$ is standard (Micci-Barreca; CatBoost's prior weight); the 0.06 is an assumption written before any data, not an estimate. |
| $T_0 = 25$ years, and $w = 0$ below 3 years | L-drift; G55 plan step 2 | The standard error of an annual Sharpe ratio is about $1/\sqrt{T}$ (Lo 2002, IID, small Sharpe) and the plan assumes a within-class spread of true Sharpe ratios of 0.2, so $1/0.2^2 = 25$. The 3-year floor has no stated basis. |
| Barriers $\pm 1\,\sigma\sqrt{21}$ and a 21-session vertical barrier | G55 plan step 2 | Fixed in the plan without a stated basis. 21 sessions is about a month, and $\sigma\sqrt{21}$ is one month of the ETF's own volatility, so the barriers are equally hard to reach across ETFs (AFML 3.3's reason for volatility-scaled barriers). $\sigma$ is G49's EWMA with span 100 and at least 60 observations. |
| 60 shuffles in the negative control | B4; G55 plan items AA, AL | Raised from 20 to 60 with design 2; the plan gives no reason. With a standard deviation of 0.030, 60 draws give a standard error of 0.0039, so the band's half-width (0.01) is 2.6 standard errors. |
| 20 shuffles for B5 | B5; G55 plan item AL (4) | The first 20 of the same 60 shuffles; the plan gives no reason (B5 on these 20 was estimated at about 10.8 hours of machine time). |
| Each side of the band must be at least 2.5 standard errors of the mean across draws | B4 (DX82, reworded by DX84) | Written into the guide with DX82; no derivation. The first wording ("the band is at least 2.5 standard errors wide") did not say full width or half-width: as the full width, 20 draws already met it (3.0 standard errors); as the half-width, a standard deviation of 0.030 across draws needs about 57 draws, and the 60 that were run give 2.6. DX84 (2026-12-05) fixed the wording to the half-width, the reading the 60 draws followed. |
| AUC within ETF and test year | B4, C1 (DX82) | From G55's diagnosis (plan items Y, Z, AB and the AC addendum): pooling an ETF's test years lets an expanding-window score absorb earlier years, so a predictor that knows only past hit rates reads 0.44 with no leak. Per-fold and covariate-adjusted AUCs are in the literature (Parker et al.; Forman and Scholz; Janes and Pepe); the choice of strata and the uniqueness weights are ours. |
| The real AUC is read against a random-price reference; timing skill is read on the book's timing term | B4, C1, C2 (DX87); G55 plan items AV, AX | From G55's test on random walks (plan AV): within ETF and test year an earlier event's label window is a later event's feature window, so a fixed 63-day momentum score reads 0.365 with no predictability. The sign-flip worlds (one random sign a day, shared by all ETFs) and scoring them with the fitted model unchanged are our own construction; no source has been checked for them. The split into a static and a timing part is Lo (2008), above. |
| `etf_effect` left out of the negative control's model | B4 (DX82); G55 plan item AL (2) | A feature built from past labels that updates within a stratum can pull the null centre below 0.5 by itself (plan AC addendum; not measured). It is covered instead by a code check and a tamper test, and the full model's shuffled-label value is reported with no line. No paper prescribes this. |
| Shrink the Sharpe ratio, then scale by the ETF's volatility | L-drift; G55 plan section 12 A | Shrinking mean returns toward the class mean would impose the bond class's drift on short bonds with about 1% volatility (worked example in the plan), so the shrinkage is done in σ units and multiplied back by the ETF's own pre-$t_0$ σ. Parts are in the literature (Merton: the mean is imprecise and the variance precise; Stein-type shrinkage); shrinking Sharpe ratios toward a peer mean has no checked source. |
| L-drift as a label | DX73; G55 plan step 2 | No paper defines it. It combines the triple barrier (AFML 3.4), the mean-adjusted returns of event studies (Brown and Warner), Stein-type shrinkage of that mean (James and Stein, Efron and Morris, Jorion) and the static-against-timing split (Lo 2008), with the historical mean as the bar a timing signal must beat (Welch and Goyal; Campbell and Thompson; Huang et al.). |
| Other constants with a stated prior but no source | G55 plan steps 3 and 5 | The scale check 0.8 to 1.25 (no basis given); variance-ratio shrinkage $T_{21} = 5$ and $T_{63} = 15$ years and seasonality shrinkage $Y_0 = 20$ years (the same prior-spread logic as $T_0$); the 5% volatility floor in sizing (keeps short bonds with about 1% volatility from filling the book, plan section 12 B); weekly trading. |

## Known weaknesses

- **AFML's methods have few independent tests.** The triple barrier, meta-labeling, uniqueness weights and purged
  cross-validation were introduced in a practitioner book; AFML itself says it found the triple barrier nowhere in the
  literature and that no book or paper had discussed meta-labeling before it. We found no independent peer-reviewed
  test of the combination we use (barriers on excess or drift-adjusted paths, a three-class side model, a meta-label
  size model).
- **The public evidence on meta-labeling is thin, not shown to be mixed.** The published work we could verify comes from
  the method's own proponents (Joubert 2022 and follow-ups by the same group, whose records we could not confirm at the
  publisher). We could not verify an independent test either way, so we cannot call the evidence mixed; we can only
  call it thin and one-sided. Our G49 and G52 results are the repo's own evidence.
- **The negative control went through three designs.** Design 1 (block permutation, 20 draws) failed on one row (L-drift
  logistic, 0.4886). Design 2 (block bootstrap with replacement, 60 draws) stopped at its instrument check (0.444 and
  0.446). Design 3 (DX82: AUC within ETF and test year, `etf_effect` out of the control's model) is the one in force.
  Each redesign after a failure raises the chance that some design passes by luck or is fitted to pass (a
  forking-paths risk). What limits it: the line (0.49 to 0.51) never moved; each design was written and timestamped
  before its draws; the cause was separated on synthetic data first; designs 2 and 3 needed the owner; the failed
  results stay in the record; no real read happens before the controls pass. What remains: under design 3 the
  instrument check passes by construction, so it confirms the statistic, not the pipeline; and the control no longer
  covers the full model (the full model's shuffled value has no line).
- **20 shuffles are few.** Ojala and Garriga use 100 to 1,000 permutations, and the Monte Carlo standard deviation of a
  permutation p-value can reach $1/(2\sqrt{k})$, about 0.11 at $k = 20$. Altmann et al. ran 50 to 100, though they
  report gains from as few as 10 because they fit a distribution to the null importances. Our B5 band is empirical:
  with 20 values its 95% edges are close to the extremes, so feature-level calls near the band are unreliable. The
  same small count makes the 16/20 and 2/20 lines coarse (see the table above).
- **The AUC literature assumes independent cases.** Parker et al., Forman and Scholz and Janes and Pepe work with
  independent samples. Our strata hold overlapping labels and few events per ETF and year; the variance of the
  uniqueness-weighted stratified AUC is not derived, and strata lacking a class are skipped, which selects strata.
- **The random-price reference is incomplete.** In a sign-flip world VIX, the BAA spread and the dollar keep their
  real values and no longer match the world's own price path, so the part of the offset a model takes through them is
  not in the reference (G55 plan AX). The timing term has no such gap; it is the main read of timing skill (DX87).
- **The shuffled-label null keeps each ETF's base rate.** It is a base-rate null, not pure noise; importance bands for
  the asset-class and `etf_effect` families include base-rate information (G55 plan, B5 note).
- **Calibration has no checked source here.** DX79 asks for calibration wherever a probability sets the size; the
  natural source (Meyer, Barziy and Joubert 2023) could not be verified.
- **A neutral class.** AFML advises dropping neutral (time-out) labels and prefers labelling a time-out by the sign of
  its return; model one keeps a 0 class.

## Corrections to the from-memory lists

- "Goyal and Welch (2008)": the *Review of Financial Studies* paper's author order is Welch and Goyal.
- Strobl et al. (2007) show importance biased toward predictors with more categories or different scales, not a general
  in-sample bias; the in-sample point belongs to AFML 8.3 (impurity importance against out-of-sample permutation
  importance).
- "The public evidence on meta-labeling is mixed": not supported by any source we could verify (see above).
- "20 shuffles is far fewer than the permutation-importance literature uses": true against Ojala and Garriga and against
  Altmann et al.'s own runs, but Altmann et al. report gains from 10 permutations with a fitted null; our weakness is
  the empirical band as much as the count.
- Merton (1980) says more than "the mean is hard to estimate": the accuracy of the mean depends only on the calendar
  span, not on how often the data are sampled, while the variance improves with sampling frequency.
- Brown and Warner (1985) are a closer source for planted-signal power checks than Harvey and Liu: they add a known
  abnormal return to random securities and dates and count detections and false rejections.

## Not verified

- **Joubert (2022) DOI.** Secondary sources give two different DOIs; none is given here. The journal URL and SSRN
  listing are confirmed.
- **Meyer, M., Barziy, I. & Joubert, J. F. (2023). "Meta-labeling: calibration and position sizing", *Journal of
  Financial Data Science* 5(2).** Found only in a wiki draft and a code-repository mirror; the publisher page was not
  reached. Not used.
- **Singh, A. & Joubert, J. F., "Does meta-labeling add to signal efficacy?"** A Hudson & Thames white paper, not peer
  reviewed; only a search excerpt of its abstract was read. Not used.
- **An SSRN preprint (2026) on meta-labeling for intraday futures trend following.** One search summary described
  contract-dependent results; a second search did not find it and SSRN refused automated reading. Not cited.
- **Moskowitz, Ooi and Pedersen (2012), beyond the abstract.** The journal, SSRN and CORE copies refused automated
  reading, so nothing beyond the abstract is attributed to the paper here; the repo note has more.
