# flake8: noqa: E402
"""IDEA-086: the two trend gates of the 60/40, computed again cell by cell (G258). Description only: no return is
sorted by the gate or by anything known earlier, the gated book's return is never computed, nothing is written."""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2])]

# %% [markdown]
# # 股债两边装趋势门控：自己动手看
#
# 问题：60/40（六成股票、四成债券）最差的那些月份，能不能靠给两边各装一个“一路下跌就减仓”的开关（趋势门控）躲开？
#
# 改了参数，从那一格往下按 Shift+Enter。之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。

# %% [markdown]
# ## 1. 参数
# `END` 数据截止日（只能往早改）。`LEG` 手算用哪只：`SPY`（股票基金）或 `IEF`（中长期国债基金）。`DAY` 手算哪一天。
# `SPEEDS` 是均线交叉的快线天数，`LOOKBACKS` 是突破的回看天数，可选的值印在下面。

# %%
import numpy as np
import pandas as pd

from alpha_research.portfolio.combine import ew_z
from alpha_research.signals.bundle import load_bundle
from alpha_research.signals.library import trend
from alpha_research.signals.spec import SignalInput
from knowledge.shared.eda import data as D
from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as nb

import checks  # isort: skip

END, LEG, DAY = "2025-09-30", "SPY", "2007-10-31"
SPEEDS = [8, 16, 32, 64]
LOOKBACKS = [20, 40, 80, 160, 320]

clock = D.check_clock(END)  # 晚于探索截止日会直接报错
funds = [SignalInput(kind="etf_bars", ids=["SPY", "IEF"])]
bundle = load_bundle(funds, research_clock=clock, start="1993-01-01")
bars = bundle.data["etf_bars"]
px = bars["tr_index"][["SPY", "IEF"]].loc[:clock]
ret = bars["ret_total"][["SPY", "IEF"]].loc[:clock]
nb.names({"SPY": "股票 SPY", "IEF": "国债 IEF", "BOOK": "60/40"}, {"BOOK": nb.INK})
both = ret.dropna().assign(BOOK=checks.book_daily(ret))  # 两只都有数据的日子
monthly = (1 + both).groupby(both.index.to_period("M")).prod() - 1
first = both.index[0]
print(f"样本 {first.date()} 到 {both.index[-1].date()}，{len(monthly)} 个月")
print("均线快线可选", sorted(trend.EWMAC_SCALARS), "突破天数可选", sorted(trend.BREAKOUT_SCALARS))

# %% [markdown]
# ## 2. 这是什么东西
# `SPY` 跟踪标普五百指数，`IEF` 持有中长期美国国债。60/40 是六成前者、四成后者，每个月末调回这个比例。
#
# 怎么看：两条线是含分红的价格，起点都设成一。
# 说明什么：股票长期涨得多，中间有几段很深的下跌；国债涨得慢，2020 年以后自己也跌了一大段。

# %%
price = px.loc[first:] / px.loc[first:].iloc[0]
end = price.iloc[-1]
nb.lines(price, f"到期末股票是起点的 {end.SPY:.1f} 倍，国债是 {end.IEF:.1f} 倍", "起点 = 1")

# %% [markdown]
# ## 3. 分布
# 怎么看：横轴是日收益偏离平常几个标准差，柱子是天数（对数刻度），黑线是正态分布应该有的天数。
# 说明什么：两头的柱子远远伸出黑线，大涨大跌比钟形曲线多得多。超额峰度量的就是这个，正态分布是零；偏度小于零表示大跌比大涨更猛。

# %%
nb.histograms(both, "两头比正态分布多出很多天：收益是厚尾的", columns=3)
facts = {}
for c in both:
    facts[c] = {"偏度": both[c].skew(), "超额峰度": both[c].kurt()}
    for freq, x in (("天", both[c]), ("月", monthly[c])):
        for word, at in (("最差", x.idxmin()), ("最好", x.idxmax())):
            facts[c][f"{word}一{freq}（%）"] = 100 * x[at]
            facts[c][f"{word}一{freq}是"] = str(at)[:10]
nb.table(pd.DataFrame(facts), digits=1)

# %% [markdown]
# ## 4. 什么时候一起跌
# 回撤就是比之前最高点低多少。第二张图取 60/40 亏得最多的一批月份，拆成股票和国债各亏多少。
# 国债自己亏了、且占当月亏损至少 `BOND_SHARE`，算“国债带头”。
#
# 怎么看：第一张看谁跌得深、跌得久。第二张一根柱子一个月（横轴上面是年份后两位，下面是月份），蓝色股票、橙色国债，菱形是合计。
# 说明什么：默认参数下，绝大多数最差月份是股票带头；给国债装门控，能碰到的月份很少。

# %%
CRISIS_Q, BOND_SHARE, FROM = 0.10, 1 / 3, "2003-08"

wealth = (1 + both).cumprod()
fall = 100 * (wealth / wealth.cummax() - 1)
low = fall.min()
nb.lines(
    fall, f"最深回撤：股票 {low.SPY:.0f}%，国债 {low.IEF:.0f}%，60/40 {low.BOOK:.0f}%", "比前高低（%）"
)
mm = monthly.loc[pd.Period(FROM, "M") :]
worst = mm[mm.BOOK <= mm.BOOK.quantile(CRISIS_Q)]
legs = pd.DataFrame({"SPY": 60 * worst.SPY, "IEF": 40 * worst.IEF})
led = (legs.IEF < 0) & (legs.IEF / (100 * worst.BOOK) >= BOND_SHARE)
title = f"最差的 {len(worst)} 个月里，国债带头的有 {int(led.sum())} 个"
nb.stack(legs.set_axis(legs.index.strftime("%y<br>%m")), title, "对组合的贡献（%）")
print("国债带头的月份：", "、".join(str(x) for x in worst.index[led]) or "没有")

# %% [markdown]
# ## 5. 不同状态
# 事后分组：同一个月的状态配同一个月的收益。衰退和通胀数字当时要晚一些才公布，不能当信号用。
# 衰退按美国全国经济研究所划定；高通胀指消费价格同比高于上面那道线；紧张月指股票当月波动排在最高的那一部分。
#
# 怎么看：每格是该状态下月均收益乘十二，蓝正红负；下面的表给月数和股债相关（正数是常常同涨同跌）。
# 说明什么：默认参数下，衰退和紧张月里股票亏、国债赚；高通胀月里两边都赚得少，股债相关转成正数。

# %%
INFLATION, HOT = (2.0, 3.0), 0.80  # 通胀同比的两道线（%）；波动高过这个分位算紧张月

cpi = nb.fred("CPIAUCSL", end=END)
yoy = 100 * (cpi / cpi.shift(12) - 1)
yoy.index = yoy.index.to_period("M")
yoy = yoy.reindex(monthly.index)
rec = X.recession_months(X.nber_cycles(), monthly.index) == 1
vol = both.SPY.groupby(both.index.to_period("M")).std()
hot = vol > vol.quantile(HOT)
groups = {"全部": yoy.index == yoy.index, "衰退": rec, "扩张": ~rec}
groups.update({"低通胀": yoy < INFLATION[0], "中通胀": yoy.between(*INFLATION)})
groups.update({"高通胀": yoy > INFLATION[1], "平静月": ~hot, "紧张月": hot})
means = pd.DataFrame({k: 1200 * monthly[v].mean() for k, v in groups.items()}).T
nb.heat(means, "各状态下的年化平均收益（%）")
info = {
    k: [int(v.sum()), monthly[v].SPY.corr(monthly[v].IEF)] for k, v in groups.items()
}
nb.table(pd.DataFrame(info, index=["月数", "股债相关"]).T, digits={"月数": 0, "股债相关": 2})

# %% [markdown]
# ## 6. 门控长什么样
# 两类规则给趋势打分：均线交叉看短期均价比长期均价高多少，突破看价格在过去一段的高低之间偏哪头。
# 分数压成零到一的仓位：一是满仓，零是清空。
#
# 怎么看：上图股票，下图国债，线贴着零就是清空了（图上是抽点画的）。
# 说明什么：默认参数下，股票的两次长熊里门控大多贴着零；国债的门控常年来回跳。

# %%
ewm = trend.ewmac_multi(bundle, {"speeds": SPEEDS})
brk = trend.breakout_multi(bundle, {"lookbacks": LOOKBACKS})
gate = ew_z({"ewmac": ewm, "breakout": brk}, cap=2.0).clip(0, 2) / 2
g = gate.loc[first:, ["SPY", "IEF"]].dropna()
title = f"平均仓位：股票 {g.SPY.mean():.0%}，国债 {g.IEF.mean():.0%}"
nb.panels(g, title, "仓位", columns=1, digits=2)
share = {"清空的日子（%）": 100 * (g <= 0).mean(), "半仓以上的日子（%）": 100 * (g > 0.5).mean()}
nb.table(pd.DataFrame(share).T)
print(f"两边同时清空的日子占 {(g <= 0).all(axis=1).mean():.1%}")

# %% [markdown]
# ## 7. 手算一天
# 取 `DAY` 当天或之前最后一个交易日，只用那天和更早的价格。指数移动平均就是“越近的日子算得越重”的均价。
# 每类规则先取各档分数的平均，再除以这类分数到当天为止的平均绝对值（股票和国债合在一起算），两类才好相加。

# %%
t = px.loc[:DAY].index[-1]
p = px[LEG].loc[:t].dropna()
fast = SPEEDS[0]
short = p.ewm(span=fast, min_periods=fast).mean().iloc[-1]
slow = p.ewm(span=4 * fast, min_periods=4 * fast).mean().iloc[-1]
sigma = p.pct_change().ewm(span=36, min_periods=36).std().iloc[-1] * p.iloc[-1]
k = trend.EWMAC_SCALARS[fast]
print(f"{t.date()} {LEG}：快线 {short:.2f}，慢线 {slow:.2f}，一天的价格波动 {sigma:.2f}")
print(f"第一档分数 = (快线 - 慢线) / 波动 × {k} = {(short - slow) / sigma * k:.2f}")
parts = {f"均线 {s} 天对 {4 * s} 天": trend.ewmac(px, s).loc[t, LEG] for s in SPEEDS}
parts.update({f"突破 {n} 天": trend.breakout(px, n).loc[t, LEG] for n in LOOKBACKS})
nb.table(pd.DataFrame({"分数": parts}), digits=2)
ratios = []
for label, score in (("均线交叉", ewm), ("突破", brk)):
    usual = score.abs().mean(axis=1).expanding(min_periods=63).mean().loc[t]
    ratios.append(score.loc[t, LEG] / usual)
    top = score.loc[t, LEG]
    print(f"{label}：各档平均 / 10 = {top:.3f}，除以平常绝对值 {usual:.3f} = {ratios[-1]:.3f}")
z = np.mean(ratios)
print(f"合成分 {z:.3f}，仓位 = 压到 0 和 2 之间再除以 2 = {np.clip(z, 0, 2) / 2:.3f}")
print(f"和第 6 节同一天的值核对：{gate.loc[t, LEG]:.3f}")

# %% [markdown]
# ## 8. 大跌时门控多快清空
# 找出每只基金从高点往下的大跌，数两个天数：高点到最低点，高点到门控清空。最低点在哪是事后才知道的。
#
# 怎么看：每组两根柱子，浅色比深色矮就是见底前清空了。单位是交易日。浅色比深色高出很多，是那次大跌早过去了才清空。
# 说明什么：默认参数下，股票拖得久的下跌门控都赶上了，很急的下跌只赶上一部分。

# %%
OFF = 0.0  # 仓位不高于这个数算清空
DEPTH = {"SPY": -0.10, "IEF": -0.05}  # 跌多深算一次大跌

cols = ["见顶到见底（天）", "见顶到清空（天）"]
for leg in ("SPY", "IEF"):
    line = gate[leg].dropna()
    rows = {}
    for e in checks.catalogue(px[leg], DEPTH[leg]).itertuples():
        if e.peak < line.index[0]:
            continue
        off = line[(line.index > e.peak) & (line <= OFF)].index
        days = len(line.loc[e.peak : off[0]]) - 1 if len(off) else np.nan
        won = "是" if len(off) and off[0] < e.trough else "否"
        rows[f"{e.peak:%y}年{e.peak.month}月"] = [
            100 * e.depth,
            int(e.sessions),
            days,
            won,
        ]
    out = pd.DataFrame(rows, index=["跌幅（%）", *cols, "赶在见底前"]).T
    ok = int((out["赶在见底前"] == "是").sum())
    title = f"{nb.name(leg)}：{len(out)} 次大跌，见底前清空 {ok} 次"
    nb.bars(out[cols].astype(float), title, "交易日", digits=0, labels=False)
    nb.table(out, digits={"跌幅（%）": 1, cols[0]: 0, cols[1]: 0})

# %% [markdown]
# ## 9. 自己试
# - `SPEEDS = [2, 4]`、`LOOKBACKS = [10, 20]`：门控变快。看第 6 节清空的日子和第 8 节赶上的次数怎么变。
# - `LEG = "IEF"`、`DAY = "2022-03-31"`：手算国债在加息开头的仓位。
# - `OFF = 0.25`（减到四分之一就算退出）：急跌能多赶上几次？
# - `CRISIS_Q = 0.05`：更极端的月份里，国债带头的还有几个？
# - `END = "2021-12-31"`：没有 2022 年以后，最差月份和股债相关是什么样？
