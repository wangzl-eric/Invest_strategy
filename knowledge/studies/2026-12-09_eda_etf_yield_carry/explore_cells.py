# flake8: noqa: E402
"""IDEA-083: the trailing distribution yield of the ETFs, computed again cell by cell.

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-09_eda_etf_yield_carry`` puts these cells at the
top of ``eda.ipynb`` and runs them. Levels, yields and trailing statistics only; no later return is read by yield.
Data to 2025-09-30, nothing written. The yield is built with the study's own ``checks.yield_frame``.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 分红高的基金，是不是更危险：自己动手看（IDEA-083）
#
# 问的是一句话：同一类资产里，过去一年分红高的那些基金，是不是在替别人扛更多风险。
#
# 股息率（这里叫分红率）就是过去十二个月发的现金，除以现在的价格。卡片把它当作“价格不动也能拿到的收益”。
#
# 这一本每一格都现算。改了参数，按 Shift+Enter；想全部重来，点菜单 Run → Run All Cells。
#
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。这里只看分红率本身，和当时已经看得到的东西。

# %% [markdown]
# ## 1. 可以改的参数
# `FUND` 第二到第五节看哪只基金（池子里任何一只，如 `"LQD"`、`"XLU"`、`"TLT"`）。`CLASS` 第七、第九节看哪一类。`END` 数据截止日，只能往早改。`DATE` 手算哪一天。`TARGET` 比较时把波动调到一年百分之几。`BETA_WIN` 第八节用。

# %%
import importlib.util
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from knowledge.shared.eda import data as D
from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

FUND, CLASS = "HYG", "credit"
END, DATE = "2025-09-30", "2021-12-31"
TARGET, BETA_WIN = 10.0, 252

spec = importlib.util.spec_from_file_location("idea083_checks", HERE / "checks.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)  # 只用研究自己的算法，这里不写任何文件
cmap = C._class_map()  # 每只基金归哪一类（研究事先定好的）
panel = D.load_etf_panel(list(cmap), clock=END)
close, ret = panel["close"].loc["2000-01-01":], panel["ret"].loc["2000-01-01":]
actions = C.load_actions(list(cmap))
actions = actions[actions["ex_date"] <= close.index[-1]]
dates = C.month_ends(close.index)
made = C.yield_frame(close, actions, dates)
yields = made["yield"]
groups = {}
for t, (c, _) in cmap.items():
    if c != "commodities":
        groups.setdefault(c, []).append(t)
ZH = {"credit": "信用债", "rates": "国债和房贷债", "equity_international": "非美股票"}
ZH |= {"equity_us_sector_theme": "美股行业主题", "equity_us_broad_style": "美股宽基和风格"}
colors = {"fund": "#6a4ce2", "SPY": E.GREY, "credit": "#f47230", "rates": "#22a06b"}
colors |= {"equity_international": "#257de0", "equity_us_sector_theme": "#c2378f"}
colors |= {"equity_us_broad_style": "#8a6d1d"}
E.names({"fund": FUND, "SPY": "SPY（美股大盘）", **ZH}, colors=colors)
print(f"池子里 {len(cmap)} 只，按分红率排名的 {sum(len(v) for v in groups.values())} 只（商品不排）")
print("每一类几只：", {ZH[c]: len(v) for c, v in groups.items()})

# %% [markdown]
# ## 2. 这是什么东西
# **怎么看**：第一张是市场上的成交价。第二张是把分红再投进去以后的总收益。第三张是这只基金每个月底的分红率。
#
# **说明什么**：高收益债基金的价格长期并不涨，赚的主要是分红；分红率跟着市场利率慢慢走，危机里因为价格掉下来而突然跳高。

# %%
E.lines(
    close[[FUND]].rename(columns={FUND: "fund"}), f"{FUND} 的价格（不含分红）", "美元", height=300
)
growth = (1 + ret[FUND].dropna()).cumprod()
E.lines(growth.to_frame("fund"), f"{FUND}：一美元长到多少（分红再投）", "美元", height=300)
own = (yields[FUND] * 100).dropna().to_frame("fund")
E.lines(own, f"{FUND} 过去十二个月的分红率（每月底）", "% 一年", height=300, digits=2)
now = own["fund"]
print(
    f"最低 {now.min():.2f}%，最高 {now.max():.2f}%（{now.idxmax():%Y-%m}），最后一个月 {now.iloc[-1]:.2f}%"
)

# %% [markdown]
# ## 3. 分布：一个月能赚亏多少
# **怎么看**：横轴是一个月的收益（减掉现金利息，再调到同样波动），柱子是月数。表里偏度为负表示大跌比大涨更狠，超额峰度衡量肥尾（钟形曲线是零）。
#
# **说明什么**：和美股大盘比，看这只基金的坏月份是不是更集中、更深。这正是“拿分红要扛什么”。

# %%
excess = ret[[FUND, "SPY"] if FUND != "SPY" else ["SPY"]].sub(
    D.load_cash(ret.index, clock=END), axis=0
)
excess["fund"] = excess[FUND]
month = (1 + excess[["fund", "SPY"]].dropna()).resample("ME").prod() - 1
same = month * (TARGET / 100 / (month.std() * 12**0.5))  # 倍数用整段算，只为比较
edges = np.arange(-20.5, 14.6, 1.0)
mid = (edges[:-1] + edges[1:]) / 2
for c in same:
    x = same[c] * 100
    z = (edges - x.mean()) / x.std() / 2**0.5
    bell = len(x) * np.diff([0.5 * (1 + math.erf(v)) for v in z])
    fig = go.Figure(
        go.Bar(x=mid, y=np.histogram(x, edges)[0], marker_color=colors[c], name="月数")
    )
    fig.add_scatter(x=mid, y=bell.round(2), line_color=E.INK, name="钟形曲线")
    fig.update_layout(
        template="none", height=300, title=f"{E.name(c)}：月收益分布", showlegend=False
    )
    fig.update_xaxes(title="一个月的收益（%）")
    fig.update_yaxes(title="月数")
    fig.show(config={"displaylogo": False, "responsive": True})
shape = {"月数": same.count(), "偏度": same.skew(), "超额峰度": same.kurt()}
shape["最差月（%）"], shape["是哪月"] = same.min() * 100, same.idxmin().dt.strftime("%Y-%m")
shape["最好月（%）"], shape["哪一月"] = same.max() * 100, same.idxmax().dt.strftime("%Y-%m")
E.table(pd.DataFrame(shape), digits=2)

# %% [markdown]
# ## 4. 什么时候一起跌
# **怎么看**：图是从最高点跌下来多少（同样波动、减现金）。表里“夏普”是每冒一份波动赚到多少；“股市最差月份”是美股最差的那十分之一月份里平均一个月赚亏多少。
#
# **说明什么**：分红高的这只和大盘是不是同时掉下去。同时掉，说明分红并不是白拿的。

# %%
wealth = (1 + same).cumprod()
down = (wealth / wealth.cummax().clip(lower=1) - 1) * 100
E.lines(down, "从最高点跌下来多少（同样波动）", "%")
bad = same.index.isin(month["SPY"][month["SPY"] <= month["SPY"].quantile(0.10)].index)
risk = pd.DataFrame({"夏普（年）": same.mean() / same.std() * 12**0.5})
risk["最深回撤（%）"] = down.min()
risk["股市最差月份平均（%）"] = same[bad].mean() * 100
risk["和美股的相关"] = same.corrwith(same["SPY"])
E.table(risk, digits=2)

# %% [markdown]
# ## 5. 每一类的分红率，和类内的分红差
# 分红差：每一类里，分红率最高的三分之一基金的平均，减去最低的三分之一的平均。
#
# **怎么看**：第一张是每类的中间分红率。第二张是类内分红差，越大说明“高的”和“低的”分得越开。
#
# **说明什么**：信用债的分红率一直明显高过股票。分红差在危机附近拉大，部分原因只是跌得多的基金分红率被动变高。最早几年非美股票那条线的高尖别当真：几只国家基金某一年发了特别大的一笔（多半是卖股票赚的钱，数据里记成分红），后来又把发钱的月份往后挪，中间有几个月显示为零。

# %%
medians = pd.DataFrame(
    {c: yields[t].median(axis=1) * 100 for c, t in groups.items()}
).dropna(how="all")
gaps = pd.DataFrame(
    {c: C._tercile_spread(yields, t) * 100 for c, t in groups.items()}
).dropna(how="all")
E.lines(medians, "每一类的中间分红率", "% 一年", digits=2)
E.lines(gaps, "类内分红差（高三分之一减低三分之一）", "百分点", digits=2)
whole = {
    "中间分红率（全部基金月，%）": {c: yields[t].stack().median() * 100 for c, t in groups.items()}
}
whole["平均分红差（百分点）"] = gaps.mean().to_dict()
E.table(pd.DataFrame(whole), digits=2)

# %% [markdown]
# ## 6. 不同状态下的平均
# **怎么看**：把月份分组。上表是这只基金和大盘当月平均收益（同样波动）；下表是当月底各类的类内分红差。CPI 是物价指数。衰退由美国经济研究局（NBER）事后认定。
#
# **说明什么**：卡片说风险一大，分红差应该拉宽。看下表里衰退和股市最差月份那两行是不是比其余月份大。

# %%
months = same.index.to_period("M")
cpi = E.fred("CPIAUCSL", end=END)
cpi.index = cpi.index.to_period("M")


def states(index):  # index: 月份
    rec = X.recession_months(X.nber_cycles(), index).to_numpy() == 1
    high = (cpi.pct_change(12) * 100).reindex(index).to_numpy() > 3
    stress = index.isin(months[bad])
    out = {"全部月份": rec | ~rec, "衰退月份": rec, "不是衰退": ~rec, "CPI 同比超过 3%": high}
    return out | {"CPI 同比不超过 3%": ~high, "股市最差的月份": stress, "其余月份": ~stress}


rows = {
    k: {"月数": int(v.sum()), **(same[v].mean() * 100)} for k, v in states(months).items()
}
E.table(pd.DataFrame(rows).T.astype({"月数": int}), digits=2, caption="当月平均收益（%）")
g = gaps[gaps.index >= same.index[0] - pd.Timedelta(days=31)]
rows = {
    k: {"月数": int(v.sum()), **g[v].mean()}
    for k, v in states(g.index.to_period("M")).items()
}
E.table(pd.DataFrame(rows).T.astype({"月数": int}), digits=2, caption="类内分红差（百分点）")

# %% [markdown]
# ## 7. 卡片的信号：同类里分红率排第几
# 做法：每个月底，每只基金算过去一年分红除以价格；同一类里从低到高排名，最低记 −0.5，最高记 +0.5。
#
# **怎么看**：表从分红率高到低。下面几行把其中一只的每一笔分红列出来，手算一遍。
#
# **说明什么**：分数高的一头是哪几种东西，一眼就能看出这个排名实际在赌什么。

# %%
day = yields.loc[:DATE].index[-1]
now = yields.loc[day, groups[CLASS]].dropna()
score = C.wc_centred(yields.loc[[day], groups[CLASS]], {CLASS: groups[CLASS]}).iloc[0]
table = pd.DataFrame(
    {"价格（美元）": close.loc[:day, now.index].iloc[-1], "分红率（%）": now * 100}
)
table["分数"] = score.reindex(now.index)
table["细类"] = [cmap[t][1] for t in table.index]
E.table(
    table.sort_values("分红率（%）", ascending=False),
    digits=2,
    caption=f"{ZH[CLASS]}，{day:%Y-%m-%d}",
)
pick = FUND if FUND in now.index else now.idxmax()
paid = actions[(actions["symbol"] == pick) & (actions["dividend"] > 0)]
paid = paid[(paid["ex_date"] > day - pd.Timedelta(days=365)) & (paid["ex_date"] <= day)]
price = close.loc[:day, pick].dropna().iloc[-1]
print(f"{pick}：过去一年 {len(paid)} 笔，每笔：", [round(float(v), 3) for v in paid["dividend"]])
print(
    f"合计 {paid['dividend'].sum():.3f} 美元 / 价格 {price:.2f} = {paid['dividend'].sum() / price:.2%}"
)
print(f"研究代码算出的分红率：{yields.loc[day, pick]:.2%}（拆过股的基金，以研究代码为准）")

# %% [markdown]
# ## 8. 复算一项检查：分红高的，下跌时跟大盘跟得更紧吗
# 下行贝塔：只看大盘下跌的那些天，大盘跌百分之一，这只基金平均跌百分之几。用过去 `BETA_WIN` 个交易日。每个月底看“分红率排名”和“下行贝塔排名”有多一致，再对所有月份取平均。
#
# **怎么看**：柱子为正，表示分红高的那头下跌时更敏感，和卡片说的一样；为负就是反过来。
#
# **说明什么**：只有信用债符合卡片的说法。美股两类是反的：分红高的是公用事业、必需消费、价值股这些更抗跌的东西。

# %%
rows = {}
for d in dates:
    end = ret.index.searchsorted(d, side="right")
    if end < 126:
        continue
    w = ret.iloc[max(0, end - BETA_WIN) : end]
    falls = w["SPY"] < 0
    if falls.sum() < min(60, BETA_WIN // 4):
        continue
    x = w.loc[falls, "SPY"]
    cov = w.loc[falls].apply(
        lambda c: c.cov(x) if c.notna().sum() >= 0.8 * len(x) else np.nan
    )
    rows[d] = cov / x.var()
beta = pd.DataFrame(rows).T.reindex(dates)
rho = {c: s.dropna().mean() for c, s in C.class_rhos(yields, beta, groups).items()}
fig = go.Figure(
    go.Bar(x=[ZH[c] for c in rho], y=[round(float(v), 3) for v in rho.values()])
)
fig.data[0].marker.color = [colors[c] for c in rho]
fig.update_layout(template="none", height=320, title="分红率排名和下行贝塔排名的相关（逐月平均）")
fig.update_yaxes(title="相关")
fig.show(config={"displaylogo": False, "responsive": True})
print("、".join(f"{ZH[c]} {v:+.2f}" for c, v in rho.items()))

# %% [markdown]
# ## 9. 自己试：这个排名会不会很快变
# 改 `A`、`B` 两个日期和 `CLASS`。每个点是一只基金，横轴是 `A` 那天的分红率，纵轴是 `B` 那天的。
#
# **怎么看**：点沿着斜线排，说明高的一直高、低的一直低。下面一行给出两天排名的相关。
#
# **说明什么**：相隔一年，多数基金的相对高低没怎么变，这个信号变得很慢。

# %%
A, B = "2020-12-31", "2021-12-31"
pair = pd.DataFrame({"a": yields.loc[:A].iloc[-1], "b": yields.loc[:B].iloc[-1]}) * 100
pair = pair.loc[groups[CLASS]].dropna()
if len(pair) < 3:
    print("这两个日期里这一类数据不够，换日期")
else:
    dots = go.Scatter(
        x=pair["a"].round(2),
        y=pair["b"].round(2),
        mode="markers+text",
        text=list(pair.index),
    )
    dots.textposition, dots.marker.color = "top center", colors[CLASS]
    top = float(pair.max().max()) * 1.1
    fig = go.Figure(dots)
    fig.add_shape(
        type="line", x0=0, y0=0, x1=top, y1=top, line=dict(dash="dot", color=E.GREY)
    )
    fig.update_layout(template="none", height=460, title=f"{ZH[CLASS]}：两天的分红率")
    fig.update_xaxes(title=f"{A} 的分红率（%）")
    fig.update_yaxes(title=f"{B} 的分红率（%）")
    fig.show(config={"displaylogo": False, "responsive": True})
    print(f"两天排名的相关 {pair['a'].rank().corr(pair['b'].rank()):.2f}，一共 {len(pair)} 只")
