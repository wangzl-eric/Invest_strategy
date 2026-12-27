# flake8: noqa: E402
"""IDEA-087: the vol scale of the 60/40's equity leg, computed again cell by cell (G258). Description only: no return
is sorted by the scale or by anything known earlier, no scaled book's return is computed, nothing is written."""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2])]

# %% [markdown]
# # 股票仓位按波动缩放：自己动手看
#
# 问题：股市波动一大就少拿股票，能不能在急跌见底之前先退出来，补上趋势门控（一路下跌才减仓的开关）来不及的那几次？
#
# 改了参数，从那一格往下按 Shift+Enter。之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。

# %% [markdown]
# ## 1. 参数
# `END` 数据截止日（只能往早改）。`WINDOW` 用过去多少个交易日量波动。`MIN_DAYS` 至少攒多少个波动值才算中位数。
# `HOLD` 多久调一次仓（`"W"` 每周、`"D"` 每天、`"M"` 每月）。`LINE` 仓位降到几算“退出来了”。`DAY` 手算哪一天。

# %%
import numpy as np
import pandas as pd

from alpha_research.portfolio.combine import ew_z
from alpha_research.signals.bundle import load_bundle
from alpha_research.signals.features.price import realized_vol
from alpha_research.signals.library import trend
from alpha_research.signals.spec import SignalInput
from knowledge.shared.eda import data as D
from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as nb

import checks  # isort: skip

END, DAY = "2025-09-30", "2018-02-08"
WINDOW, MIN_DAYS = 21, 252
HOLD, LINE = "W", 0.5

clock = D.check_clock(END)  # 晚于探索截止日会直接报错
funds = [SignalInput(kind="etf_bars", ids=["SPY", "IEF"])]
bundle = load_bundle(funds, research_clock=clock, start="1993-01-01")
bars = bundle.data["etf_bars"]
px = bars["tr_index"][["SPY", "IEF"]].loc[:clock]
ret = bars["ret_total"][["SPY", "IEF"]].loc[:clock]
labels = {"SPY": "股票 SPY", "IEF": "国债 IEF", "rv": "过去一段的波动", "mid": "到当天为止的中位数"}
nb.names({**labels, "s": "股票仓位（缩放）"})
for c in ret:
    x = ret[c].dropna()
    print(f"{nb.name(c)}：{x.index[0].date()} 到 {x.index[-1].date()}")

# %% [markdown]
# ## 2. 这是什么东西
# `SPY` 是跟踪标普五百指数的股票基金，这张卡只缩放它；`IEF` 是中长期美国国债基金，是 60/40 里不动的那四成。
#
# 怎么看：含分红的价格，起点设成一。
# 说明什么：股票长期涨很多，但中间有几段又快又深的下跌，这张卡想对付的是其中急的那些。

# %%
price = px[["SPY"]] / px.SPY.dropna().iloc[0]
nb.lines(price, f"股票到期末是起点的 {price.SPY.iloc[-1]:.1f} 倍（含分红）", "起点 = 1")

# %% [markdown]
# ## 3. 分布
# 怎么看：横轴是日收益偏离平常几个标准差，柱子是天数（对数刻度），黑线是正态分布应该有的天数。
# 说明什么：股票两头的天数远多于钟形曲线，超额峰度（正态分布是零）很高；偏度小于零表示大跌比大涨更猛。

# %%
nb.histograms(ret, "股票的厚尾比国债重得多", columns=2)
monthly = (1 + ret).groupby(ret.index.to_period("M")).prod(min_count=1) - 1
facts = {}
for c in ret:
    facts[c] = {"偏度": ret[c].skew(), "超额峰度": ret[c].kurt()}
    for freq, x in (("天", ret[c]), ("月", monthly[c])):
        for word, at in (("最差", x.idxmin()), ("最好", x.idxmax())):
            facts[c][f"{word}一{freq}（%）"] = 100 * x[at]
            facts[c][f"{word}一{freq}是"] = str(at)[:10]
nb.table(pd.DataFrame(facts), digits=1)

# %% [markdown]
# ## 4. 什么时候一起跌
# 回撤就是比之前最高点低多少。
#
# 怎么看：线越低离前高越远；两条线一起往下，就是股债一起亏。
# 说明什么：股票的大坑比国债深得多；2022 年两边一起掉了下去。

# %%
wealth = (1 + ret.dropna()).cumprod()
fall = 100 * (wealth / wealth.cummax() - 1)
low = fall.min()
nb.lines(fall, f"两只都有数据以来最深回撤：股票 {low.SPY:.0f}%，国债 {low.IEF:.0f}%", "比前高低（%）")

# %% [markdown]
# ## 5. 波动和仓位这些年的样子
# 波动就是最近一段日收益的标准差，换算成一年。仓位 = 历史中位数除以现在的波动，最多满仓。波动翻倍，仓位就减半。
#
# 怎么看：第一张两条线，波动高过中位数时就要减仓。第二张是实际拿着的仓位。
# 说明什么：波动大的日子扎堆出现，一阵一阵的；这张卡靠的就是这一点。

# %%
rv = realized_vol(px[["SPY"]], WINDOW).SPY
mid = rv.expanding(min_periods=MIN_DAYS).median()
s = (mid / rv).clip(upper=1.0).where(mid.notna())
if HOLD == "D":
    held = s
else:
    ok = s.dropna()
    ends = ok.groupby(ok.index.to_period(HOLD)).tail(1).index
    held = s.loc[ends].reindex(s.index).ffill()
both_vol = pd.DataFrame({"rv": 100 * rv, "mid": 100 * mid}).dropna()
nb.lines(
    both_vol,
    f"波动最高到过 {both_vol.rv.max():.0f}%，中位数在期末是 {both_vol['mid'].iloc[-1]:.1f}%",
    "年化（%）",
    digits=1,
)
h = held.dropna()
title = f"平均仓位 {h.mean():.0%}，低到 {LINE} 以下的日子占 {(h <= LINE).mean():.0%}"
nb.lines(h.to_frame("s"), title, "仓位")

# %% [markdown]
# ## 6. 不同状态
# 事后分组：同一个月的状态配同一个月的收益和平均仓位。衰退和通胀数字当时要晚一些才公布，不能当信号用。
# 紧张月指股票当月自己的波动排在最高的那一部分。
#
# 怎么看：色块是该状态下月均收益乘十二，蓝正红负；下面的表给月数和那些月里的平均仓位。
# 说明什么：默认参数下，股票亏钱的衰退月和紧张月里仓位确实更低，不过这是同一个月的描述，不代表事先躲得开。

# %%
INFLATION, HOT = (2.0, 3.0), 0.80  # 通胀同比的两道线（%）；波动高过这个分位算紧张月

months = held.dropna().index.to_period("M").unique()
cpi = nb.fred("CPIAUCSL", end=END)
yoy = 100 * (cpi / cpi.shift(12) - 1)
yoy.index = yoy.index.to_period("M")
yoy = yoy.reindex(months)
rec = X.recession_months(X.nber_cycles(), months) == 1
vol = ret.SPY.groupby(ret.index.to_period("M")).std().reindex(months)
hot = vol > vol.quantile(HOT)
groups = {"全部": yoy.index == yoy.index, "衰退": rec, "扩张": ~rec}
groups.update({"低通胀": yoy < INFLATION[0], "中通胀": yoy.between(*INFLATION)})
groups.update({"高通胀": yoy > INFLATION[1], "平静月": ~hot, "紧张月": hot})
m = monthly.reindex(months)
nb.heat(
    pd.DataFrame({k: 1200 * m[v].mean() for k, v in groups.items()}).T, "各状态下的年化平均收益（%）"
)
size = held.groupby(held.index.to_period("M")).mean().reindex(months)
info = {k: [int(v.sum()), 100 * size[v].mean()] for k, v in groups.items()}
nb.table(pd.DataFrame(info, index=["月数", "平均仓位（%）"]).T, digits={"月数": 0, "平均仓位（%）": 0})

# %% [markdown]
# ## 7. 手算一天
# 取 `DAY` 当天或之前最后一个交易日，只用那天和更早的价格。当天算出的仓位，和手里实际拿着的（上次调仓定的）不一定一样。

# %%
t = px.loc[:DAY].index[-1]
r = np.log(px.SPY.loc[:t]).diff().iloc[-WINDOW:]
now = r.std() * np.sqrt(252)
past = rv.loc[:t].dropna()
print(
    f"{t.date()}：过去 {WINDOW} 天日收益的标准差 {r.std():.4f}，乘 {np.sqrt(252):.2f} 得年化 {now:.1%}"
)
print(f"到这天为止 {len(past)} 个波动值的中位数 {past.median():.1%}")
print(
    f"当天算出的仓位 = {past.median():.4f} / {now:.4f}，最多 1，得 {min(1, past.median() / now):.2f}"
)
print(f"手里实际拿着的仓位（按 HOLD 定的调仓日）：{held.loc[t]:.2f}；第 5 节同一天的波动核对 {rv.loc[t]:.1%}")

# %% [markdown]
# ## 8. 大跌时谁先退出来
# 找出股票每次从高点往下的大跌。数三个天数：高点到最低点，高点到仓位降到 `LINE`，高点到趋势门控清空。最低点在哪是事后才知道的。
#
# 怎么看：后两根柱子比第一根矮，就是见底前退出来了。单位是交易日。很高的柱子是那次大跌早过去了才触线。
# 说明什么：默认参数下，趋势门控漏掉的那几次急跌，波动缩放也是到最低点或之后才退到线上，补不上缺口。

# %%
ewm = trend.ewmac_multi(bundle, {})
brk = trend.breakout_multi(bundle, {})
gate = (ew_z({"ewmac": ewm, "breakout": brk}, cap=2.0).clip(0, 2) / 2).SPY.dropna()
line = held.dropna()
cols = ["见顶到见底（天）", "到缩放触线（天）", "到门控清空（天）"]
rows = {}
for e in checks.catalogue(px.SPY).itertuples():
    if e.peak < line.index[0]:
        continue
    days, won = [], []
    for x, hit in ((line, line <= LINE), (gate, gate <= 0)):
        off = x[(x.index > e.peak) & hit].index
        days.append(len(x.loc[e.peak : off[0]]) - 1 if len(off) else np.nan)
        won.append("是" if len(off) and off[0] < e.trough else "否")
    speed = {"fast": "急", "middle": "中", "slow": "慢"}[e.bucket]
    rows[f"{e.peak:%y}年{e.peak.month}月"] = [speed, int(e.sessions), *days, *won]
names = ["快慢", *cols, "缩放赶上", "门控赶上"]
out = pd.DataFrame(rows, index=names).T
fast = out[out["快慢"] == "急"]
missed = fast[fast["门控赶上"] == "否"]
title = f"急跌 {len(fast)} 次：门控漏掉 {len(missed)} 次，其中缩放补上 {int((missed['缩放赶上'] == '是').sum())} 次"
nb.bars(out[cols].astype(float), title, "交易日", digits=0, labels=False, height=400)
nb.table(out, digits={c: 0 for c in cols})

# %% [markdown]
# ## 9. 自己试
# - `HOLD = "D"`：每天调仓。看第 8 节门控漏掉的急跌，缩放能不能早一点。
# - `WINDOW = 5` 或 `63`：量波动用更短或更长的一段，第 5 节的线和第 8 节的次数怎么变。
# - `LINE = 0.75`：减掉四分之一就算退出。
# - `DAY = "2020-02-28"`：疫情急跌开头那一周手算一次。
# - `END = "2019-12-31"`：没有疫情和之后的数据，中位数和平均仓位差多少。
