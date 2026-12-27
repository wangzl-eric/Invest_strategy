# flake8: noqa: E402
"""IDEA-105: the commodity markets, cell by cell, from pysystemtrade month-end prices (to 2010-05), CFTC and CPI."""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 商品仓位：一直做多，还是看趋势和曲线（IDEA-105）
#
# **问题**：在股债组合亏钱的月份里，商品按“趋势加持有收益”来拿（可做多也可做空），是不是比一直做多更好？
#
# 这一本可以动手：改下面的参数，从那里往下按 Shift+Enter。这里只看数据本身：价格、分布、同一个月里谁跟着谁动、信号长什么样。之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。
#
# **翻一遍能看到三件事**（默认参数下）：
# 1. 报价涨多少不等于拿着赚多少。WTI 原油报价是起点的 3.82 倍，一直拿着是 8.54 倍；黄金反过来，3.67 倍对 1.93 倍。
# 2. 几样东西都调到一年波动 10% 再比：股市最差的那一成月份里，能源、金属、农产品平均每月分别亏 0.73%、1.33%、1.56%，股债 60/40 亏 4.95%。
# 3. 做实物生意的人净卖出越多，曲线越偏向“近贵远便宜”：18 个品种里 14 个是这个方向，相关的中位数是 -0.11，不强。
#
# 数据：pysystemtrade（一份公开的期货历史）的月末价，从 1993 年 1 月到 2010 年 5 月。这份数据只验收到按周、按月使用，并且只到 2010 年 6 月之前。

# %% [markdown]
# ## 1. 参数
# `MARKET` 换品种（代号见第 2 节的表），`END` 只能往早改，`TREND_MONTHS` 是“趋势”回看几个月，`DAY` 是手算哪个月末（要早于 `END`）。

# %%
MARKET = "CRUDE_W"
END = "2010-05-31"
TREND_MONTHS = 12
DAY = "2008-06-30"

sys.path.insert(0, str(HERE))
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import signoff_reread as S  # 这项研究自己的月末读数函数

from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

assert END <= "2010-05-31", "END 只能往早改"
S.END = END

# %% [markdown]
# ## 2. 19 个品种
# 期货收益本身就是现金利率之上的收益。“近贵远便宜”指快到期的合约比远一点的贵：这时一直拿着、到期换到远月，会多赚一点。反过来就要倒贴。
#
# 注意：这份数据里小麦和玉米一直拿十二月合约，拿来比的是更早的九月合约。所以小麦那一列是零，只说明这两张合约之间没出现过“近贵远便宜”，不是说小麦从来没有过。

# %%
ZH = dict(CRUDE_W="WTI原油", BRENT_W="布伦特原油", GAS_US="天然气", HEATOIL="取暖油", GASOILINE="汽油", GOLD="黄金", SILVER="白银", COPPER="铜", PLAT="铂", PALLAD="钯", CORN="玉米", SOYBEAN="大豆", WHEAT="小麦", SOYMEAL="豆粕", SOYOIL="豆油", RICE="稻米", LIVECOW="活牛", LEANHOG="瘦肉猪", FEEDCOW="架子牛")  # fmt: skip
GROUP = dict(energy="能源", metals="金属", agriculture="农产品")
E.names({**GROUP, "mix": "股债 60/40", "quote": "合约报价", "held": "一直拿着（含换月）", "c": "近贵远便宜的品种占比", "t": "过去在涨的品种占比", **ZH}, colors={"mix": E.INK, MARKET: "#1f3f77"})  # fmt: skip
roots = list(ZH)
d = S.load(roots + ["SP500", "US10"])  # 每月一行：收益、报价、持有收益
ret, carry = d.ret[roots], d.carry[roots]
info = pd.DataFrame({"组别": {r: GROUP[S.pst.CLASS_OF[r]] for r in roots}, "第一个月": ret.apply(lambda s: str(s.first_valid_index())[:7]), "平均（%/年）": ret.mean() * 1200, "波动（%/年）": ret.std() * 100 * 12**0.5, "近贵远便宜的月份（%）": 100 * (carry > 0).sum() / carry.count()})  # fmt: skip
E.table(info)

# %% [markdown]
# ## 3. 这是什么东西：报价和“拿着它”是两回事
# - **怎么看**：两条线都从 1 出发。一条是当前合约的报价，一条是一直拿着期货、到期换月的累计倍数。
# - **说明什么**：两条线的差距就是换月赚到或赔掉的钱（拿着的那条是现金利率之上的收益）。报价涨了，拿着的人不一定赚到。


# %%
def price_and_holding(code):
    q = d.price[code].dropna()
    held = (1 + d.ret[code].reindex(q.index).fillna(0.0).iloc[1:]).cumprod()
    two = pd.DataFrame({"quote": q / q.iloc[0], "held": held.reindex(q.index).fillna(1.0)})  # fmt: skip
    a, b = two["quote"].iloc[-1], two["held"].iloc[-1]
    E.lines(two, f"{ZH[code]}：报价是起点的 {a:.2f} 倍，一直拿着是 {b:.2f} 倍", "倍数")


price_and_holding(MARKET)

# %% [markdown]
# ## 4. 分布：月收益有多“胖尾”
# - **怎么看**：柱子是实际的月数，黑线是一样平均、一样宽的正态分布应该有的月数。“偏度”看哪边尾巴长，负数是大跌比大涨狠。
# - **说明什么**：WTI 原油最差的一个月是 2008-10，跌 30.3%，正态分布几乎不给这么大的跌幅。“超额峰度”衡量两头有多厚，正态是 0；原油月收益是 1.2，有胖尾，但按月看不算极端。

# %%
grp = pd.DataFrame({g: ret[[r for r in rs if r in ret]].mean(axis=1) for g, rs in S.pst.CLASSES.items()}).dropna()  # fmt: skip
x = ret[MARKET].dropna() * 100
edges = np.arange(np.floor(x.min() / 4) * 4, x.max() + 4, 4)
mid = edges[:-1] + 2
want = len(x) * 4 * np.exp(-0.5 * ((mid - x.mean()) / x.std()) ** 2) / (x.std() * (2 * np.pi) ** 0.5)  # fmt: skip
fig = go.Figure(go.Bar(x=mid, y=np.histogram(x, edges)[0], name="实际", marker_color="#1f3f77"))  # fmt: skip
fig.add_scatter(x=mid, y=want, name="正态分布", mode="lines", line=dict(color=E.INK))
fig.update_layout(title=f"{ZH[MARKET]} 月收益：最差 {x.min():.1f}%，最好 {x.max():.1f}%", xaxis_title="当月收益（%）", yaxis_title="月数", template="plotly_white", height=360)  # fmt: skip
fig.show()
four = pd.concat([ret[MARKET], grp], axis=1) * 100
E.table(pd.DataFrame({"偏度": four.skew(), "超额峰度": four.kurt(), "最差月（%）": four.min(), "哪个月": four.idxmin().dt.strftime("%Y-%m"), "最好月（%）": four.max(), "是哪个月": four.idxmax().dt.strftime("%Y-%m")}), digits={"偏度": 2})  # fmt: skip

# %% [markdown]
# ## 5. 什么时候一起跌
# 这里的组别是组内品种的简单平均，不是卡片里按风险分配的做法。“股债 60/40”用同一份数据里的标普和十年期国债期货。为了好比，本节和下一节把几条线都放大或缩小到一年波动 10%（用整段数据算一个倍数，只为展示）。
# - **怎么看**：纵轴是离前一个最高点还差多少。几条线一起往下，就是一起亏。
# - **说明什么**：股债亏钱的月份里，商品和它的相关从 0.12 到 0.26 升到 0.28 到 0.35，但三类商品大约只有一半的时候跟着亏（能源 45%、金属 49%、农产品 54%）。

# %%
mix = 0.6 * d.ret["SP500"] + 0.4 * d.ret["US10"]
all4 = grp.assign(mix=mix).dropna()
all4 = all4 * (0.10 / (all4.std() * 12**0.5))  # 都调到一年波动 10%
wealth = (1 + all4).cumprod()
fall = (wealth / wealth.cummax() - 1) * 100
E.lines(fall, f"同样一年波动 10%，回落最深时：能源 {fall['energy'].min():.0f}%，股债 60/40 {fall['mix'].min():.0f}%", "%", digits=1)  # fmt: skip
down = all4[all4["mix"] < 0]
E.heat([("全部月份", all4.corr()), ("股债亏钱的月份", down.corr())], "股债亏钱的月份里，几样东西靠得更近一点", digits=2, limit=1)  # fmt: skip
print(f"{len(all4)} 个月里股债亏钱 {len(down)} 个月；这些月份里各组同时也亏的比例（%）：")
print(((down[list(GROUP)] < 0).mean() * 100).rename(GROUP).round(0).to_string())

# %% [markdown]
# ## 6. 不同状态下的平均月收益
# 只按“那个月是什么状态”分组求平均：衰退是美国经济研究局事后认定的；通胀是当月消费物价比一年前涨了多少。
# - **怎么看**：每一行一个状态，数字是平均每月百分之几，最后一列是这种状态有几个月。
# - **说明什么**：股市最差的一成月份只有 21 个月，三类商品那时平均亏得比股债少得多。衰退月份四样都亏：能源 0.92%，股债 0.88%。月数少的行不要当真。

# %%
months = all4.index.to_period("M")
rec = np.zeros(len(all4), bool)
for _, c in X.nber_cycles().iterrows():
    rec |= (months > c["peak"]) & (months <= c["trough"])
cpi = E.monthly(E.fred("CPIAUCSL", end=END)).pct_change(12).reindex(months).to_numpy() * 100  # fmt: skip
spx = d.ret["SP500"].reindex(all4.index)
states = {"衰退": rec, "不衰退": ~rec, "通胀高于 3%": cpi > 3, "通胀不高于 3%": cpi <= 3, "股市最差的一成月份": spx <= spx.quantile(0.1), "其余月份": spx > spx.quantile(0.1), "股债亏钱": all4["mix"] < 0, "股债赚钱": all4["mix"] >= 0}  # fmt: skip
rows = {k: {**(all4[np.asarray(v)].mean() * 100).to_dict(), "月数": int(np.sum(v))} for k, v in states.items()}  # fmt: skip
E.table(pd.DataFrame(rows).T.astype({"月数": int}), digits=2)

# %% [markdown]
# ## 7. 卡片的两个信号这些年长什么样
# “持有收益”是近月比远月贵多少，折成一年；正数表示拿着会从换月里赚到。“趋势”是过去几个月涨了还是跌了。
# - **怎么看**：零线以上是正。第三张图数有多少品种同时为正。
# - **说明什么**：两个信号都会在很长时间里停在一边，换得不勤。

# %%
past = (1 + ret).rolling(TREND_MONTHS).apply(np.prod, raw=True) - 1  # 只用到当月为止
plus = 100 * (carry[MARKET] > 0).sum() / carry[MARKET].count()
E.lines(carry[[MARKET]] * 100, f"{ZH[MARKET]} 有 {plus:.0f}% 的月份持有收益是正的", "%", digits=1)
up = 100 * (past[MARKET] > 0).sum() / past[MARKET].count()
E.lines(past[[MARKET]] * 100, f"{ZH[MARKET]} 有 {up:.0f}% 的月份比 {TREND_MONTHS} 个月前高", "%", digits=1)  # fmt: skip
breadth = pd.DataFrame({"c": (carry > 0).sum(axis=1) / carry.count(axis=1), "t": (past > 0).sum(axis=1) / past.count(axis=1).replace(0, np.nan)}) * 100  # fmt: skip
E.lines(breadth.dropna(), "两个信号常常在许多品种上一起偏向一边", "%", digits=0)

# %% [markdown]
# ## 8. 手算一个月末
# 先算持有收益和过去几个月的涨跌，再照研究的月度算法打分。分数在 -20 到 +20 之间：+10 相当于平常的做多仓位（“一直做多”永远是 +10），负数是做空。持有收益分用的是过去一段日子的平滑平均，再除以波动，所以它的正负可以和下面当月那个持有收益不一样。

# %%
_, raw = S.month_end_rows([MARKET])
day = pd.Timestamp(DAY) + pd.offsets.MonthEnd(0)
r = raw.set_index("month").loc[day]
own, other = (int(r[c]) // 100 for c in ("price_contract", "carry_contract"))
years = ((other // 100 - own // 100) * 12 + other % 100 - own % 100) / 12
print(f"{day.date()}：拿着的合约 {own} 价 {r['price']:.2f}，拿来比的合约 {other} 价 {r['carry']:.2f}")
print(f"两者到期相隔 {years * 12:+.0f} 个月（负号：比的那个更早到期）")
print(f"持有收益 = ln({r['price']:.2f} / {r['carry']:.2f}) / ({years:+.3f} 年) = {np.log(r['price'] / r['carry']) / years:+.1%} 一年")  # fmt: skip
print(f"过去 {TREND_MONTHS} 个月的涨跌 = {past.loc[day, MARKET]:+.1%}")
sig, trend, cscore = S.signals(d, S.VOL)  # 波动率、趋势分、持有收益分
T, C = trend.loc[day, MARKET], cscore.loc[day, MARKET]
print(f"趋势分 {T:+.1f}（三种快慢的均线差除以价格波动，再取平均），持有收益分 {C:+.1f}")
print(f"合成 = 1.2 × (0.6 × {T:+.1f} + 0.4 × {C:+.1f}) = {1.2 * (0.6 * T + 0.4 * C):+.1f}，超过 ±20 按 20 算")  # fmt: skip
print("对照：“一直做多”那一边永远打 +10 分")

# %% [markdown]
# ## 9. 复算一项检查：套保的人卖得越多，曲线越是近贵远便宜吗
# “商业持仓”是拿这种商品做生意的人（生产商、贸易商）在期货上的净头寸，来自美国商品期货委员会的周报。负数是净卖出。
# 两样东西取同一个月末。如果是套保方在付钱，相关应该是负的。记录里的那一版用的是每天的数据、读到 2011 年 5 月，数字会略有不同。`LAG_DAYS` 是周报晚几天可见，`USE_SCORE` 选持有收益分还是原始的持有收益。

# %%
LAG_DAYS = 7
USE_SCORE = True

S.C.COT_LAG = pd.Timedelta(days=LAG_DAYS)
net = S.C.cot_monthly(ret.index) * 100  # 商业净头寸占未平仓量的百分比
other = cscore[roots] if USE_SCORE else carry
pairs = {k: pd.concat([net[k], other[k]], axis=1).dropna() for k in net}
corr = pd.Series({k: p.iloc[:, 0].corr(p.iloc[:, 1]) for k, p in pairs.items() if len(p) >= 24}).sort_values()  # fmt: skip
E.bars(corr.to_frame("相关"), f"{len(corr)} 个品种里 {(corr < 0).sum()} 个相关为负", "相关系数", digits=2)  # fmt: skip
print(f"{len(corr)} 个品种，相关的中位数 {corr.median():.2f}，其中负的 {(corr < 0).sum()} 个")
if MARKET in net:
    E.lines(net[[MARKET]].dropna(), f"{ZH[MARKET]}：商业持仓的净头寸", "占未平仓量 %", digits=0)

# %% [markdown]
# ## 10. 自己试
# 把第 1 节的 `MARKET` 改成 `"GOLD"`、`"GAS_US"` 或 `"CORN"` 再从头跑；或者只在下面这一格换代号。

# %%
price_and_holding("GOLD")
