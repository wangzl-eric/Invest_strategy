# flake8: noqa: E402
"""IDEA-111: the credit spread and the duration-hedged credit funds, computed again cell by cell.

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-21_eda_credit-cycle`` puts these cells at the top
of ``eda.ipynb`` and runs them. Same-month description only, month ends, data to 2025-09-30, nothing written. The
monthly returns and the percentile are built with the study's own ``state.py`` functions, without writing its files.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 信用利差和信用仓位：自己动手看（IDEA-111）
#
# 问的是一句话：底仓里的公司债，能不能按“利差现在宽还是窄”来决定拿多少。
#
# 利差是公司债比国债多给的利息。宽，说明市场要很高的补偿才肯拿公司债；窄，说明大家抢着拿。
#
# 这一本每一格都现算。改了参数，按 Shift+Enter；想全部重来，点菜单 Run → Run All Cells。
#
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。这里只看同一个月里发生了什么。
#
# 数据：穆迪 Baa、Aaa 收益率，经 FRED（圣路易斯联储）；版权归穆迪。

# %% [markdown]
# ## 1. 可以改的参数
# `FUND` 重点看哪只（`"LQD"` 投资级，`"HYG"` 高收益）。`END` 数据截止日，只能往早改。`WINDOW` 利差和过去多少个月比，`WIDE`、`TIGHT` 是“宽”和“窄”的线。`TARGET` 比较时把波动调到一年百分之几。`LOSS`、`BACK` 第 7 节用。

# %%
import importlib.util
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from knowledge.shared.eda import data as D
from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

FUND, END = "LQD", "2025-09-30"
WINDOW, WIDE, TIGHT = 120, 0.8, 0.2
TARGET = 10.0
LOSS, BACK = -5.0, 12

spec = importlib.util.spec_from_file_location("idea111_state", HERE / "state.py")
ST = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ST)  # 研究自己的读数和算法，这里只读不写
ends = pd.bdate_range("1993-01-01", END, freq="BME")
spread = D.load_fred(["BAA10Y"], on=ends, start="1993-01-01", clock=END)["BAA10Y"]
spread.index = spread.index.to_period("M")
pct = ST.percentile_state(spread, window=WINDOW, min_n=min(60, WINDOW))
panel = D.load_etf_panel(["LQD", "HYG", "IEF", "SPY"], start="2002-07-01", clock=END)
cash = D.load_cash(panel["ret"].index, clock=END)
excess = ST.monthly_excess(panel["ret"], cash) * 100  # 每月收益减现金，单位 %
beta, hedged = {}, pd.DataFrame()
for k in ("LQD", "HYG"):
    fit = excess[[k, "IEF"]].dropna().loc[:"2021-12"]
    beta[k] = np.polyfit(fit["IEF"], fit[k], 1)[0]
    hedged[k] = excess[k] - beta[k] * excess["IEF"]  # 扣掉跟着国债走的部分
hedged = hedged.dropna(how="all")
names = {"LQD": "LQD（投资级公司债）", "HYG": "HYG（高收益公司债）"}
more = {"spread": "Baa 利差", "pct": "利差在过去里的位置", "SPY": "SPY（美股）"}
E.names({**names, **more}, colors={"spread": E.INK, "pct": "#6a4ce2"})
print(f"扣国债时用的系数（只用到 2021 年底）：LQD {beta['LQD']:.2f}，HYG {beta['HYG']:.2f}")

# %% [markdown]
# ## 2. 这是什么东西
# 持有公司债，拿到的是国债利息加一份利差。把跟着国债走的部分扣掉，剩下的就是为“公司可能还不上、想卖卖不掉”拿的钱。
#
# **怎么看**：第一张是利差本身，越高市场越害怕。第二张是这只基金本身。第三张是两只基金扣掉国债部分以后、调到同样波动的累积。灰色竖带是美国衰退。
#
# **说明什么**：利差几年一轮，衰退里突然跳高。扣掉国债以后，两只基金大跌的时候正是利差跳高的时候。

# %%
level = spread.to_frame("spread")
level.index = level.index.to_timestamp(how="end").normalize()
E.lines(level, "Baa 公司债比十年国债多给多少（每月底）", "百分点", height=320)
total = (1 + panel["ret"][FUND]).resample("ME").prod().to_frame(FUND).cumprod()
E.lines(total, f"{FUND} 本身：一美元长到多少（含分红）", "美元", height=320)
pair = hedged[["LQD", "HYG"]].dropna()
same = pair * (TARGET / (pair.std() * 12**0.5))  # 倍数用整段算，只为比较
curve = (1 + same / 100).cumprod()
curve.index = curve.index.to_timestamp(how="end").normalize()
E.lines(curve, f"扣掉国债部分、减现金、同样 {TARGET:.0f}% 波动的累积", "倍")
top = spread.idxmax()
print(f"利差最低 {spread.min():.2f}，最高 {spread.max():.2f}（{top}），最新 {spread.iloc[-1]:.2f}")

# %% [markdown]
# ## 3. 分布：一个月能赚亏多少
# **怎么看**：横轴是一个月的收益（扣国债、同样波动），柱子是月数，黑线是同样宽的钟形曲线（正态分布）。偏度看哪边尾巴长，负数表示大跌比大涨更狠。超额峰度衡量肥尾，钟形曲线是零。
#
# **说明什么**：两只都是中间高、两头有钟形曲线解释不了的月份。最差和最好的月份都出在金融危机那几个月。

# %%
edges = np.arange(-17.25, 17.5, 0.5)
mid = (edges[:-1] + edges[1:]) / 2
fig = make_subplots(2, 1, subplot_titles=[E.name(c) for c in same], shared_xaxes=True)
for i, (c, color) in enumerate(zip(same, ["#257de0", "#f47230"]), start=1):
    x = same[c]
    z = (edges - x.mean()) / x.std() / 2**0.5
    bell = len(x) * np.diff([0.5 * (1 + math.erf(v)) for v in z])
    fig.add_bar(x=mid, y=np.histogram(x, edges)[0], marker_color=color, row=i, col=1)
    fig.add_scatter(x=mid, y=bell.round(2), line_color=E.INK, row=i, col=1)
fig.update_layout(height=480, showlegend=False, template="none", title="月收益分布和钟形曲线")
fig.update_xaxes(title="一个月的收益（%）", row=2, col=1)
fig.update_yaxes(title="月数")
fig.show(config={"displaylogo": False, "responsive": True})
shape = {"月数": same.count(), "偏度": same.skew(), "超额峰度": same.kurt()}
shape["最差月（%）"], shape["是哪月"] = same.min(), same.idxmin().astype(str)
shape["最好月（%）"], shape["哪一月"] = same.max(), same.idxmax().astype(str)
E.table(pd.DataFrame(shape), digits=2)

# %% [markdown]
# ## 4. 什么时候一起跌
# **怎么看**：图是从最高点跌下来多少（同样波动）。表里“夏普”是每冒一份波动赚到多少；“股市最差月份”是美股最差的那十分之一月份里平均赚亏多少。
#
# **说明什么**：两只基金一起跌，跌得最深的是金融危机，其次是加息那一年和疫情。股市最差的月份两只平均都在亏。

# %%
wealth = (1 + same / 100).cumprod()
down = (wealth / wealth.cummax().clip(lower=1) - 1) * 100
down.index = down.index.to_timestamp(how="end").normalize()
E.lines(down, "从最高点跌下来多少（扣国债、同样波动）", "%")
spy = excess["SPY"].reindex(same.index)
bad = same.index.isin(spy[spy <= spy.quantile(0.10)].index)
risk = pd.DataFrame({"夏普（年）": same.mean() / same.std() * 12**0.5})
risk["最深回撤（%）"] = down.min()
risk["股市最差月份平均（%）"] = same[bad].mean()
risk["和美股的相关"] = same.corrwith(spy)
print(f"股市最差的月份一共 {int(bad.sum())} 个；两只基金当月收益的相关 {same.corr().iloc[0, 1]:.2f}")
E.table(risk, digits=2)

# %% [markdown]
# ## 5. 不同状态下的平均
# **怎么看**：把月份分组，看每组当月平均收益（扣国债、同样波动）和当月底的利差。CPI 是物价指数。衰退由美国经济研究局（NBER）事后认定。
#
# **说明什么**：衰退月份、通胀高的月份、股市最差的月份，两只当月平均都在亏，股市最差的月份亏得最多；利差在衰退月份明显更高。

# %%
rec = X.recession_months(X.nber_cycles(), same.index) == 1
cpi = E.fred("CPIAUCSL", end=END)
cpi.index = cpi.index.to_period("M")
high = (cpi.pct_change(12) * 100).reindex(same.index) > 3
stress = pd.Series(bad, index=same.index)
groups = {"全部月份": rec | ~rec, "衰退月份": rec, "不是衰退": ~rec, "CPI 同比超过 3%": high}
groups |= {"CPI 同比不超过 3%": ~high, "股市最差的月份": stress, "其余月份": ~stress}
rows = {}
for k, sel in groups.items():
    g = same[sel]
    rows[k] = {"月数": len(g), **g.mean(), "spread": spread.reindex(g.index).mean()}
E.table(pd.DataFrame(rows).T.astype({"月数": int}), digits=2)

# %% [markdown]
# ## 6. 卡片的信号：利差在过去十年里排第几
# 做法：拿这个月底的利差，和它之前 `WINDOW` 个月底比，看有多大比例比它低。接近一是很宽，接近零是很窄。
#
# **怎么看**：线在上面的虚线以上是“宽”，在下面的虚线以下是“窄”。下面几行是挑一个月手算。
#
# **说明什么**：开头那几年几乎一直算宽（那时能比的历史短），之后只在几次危机前后出现；窄可以连续很久，多在后面这些年。

# %%
DATE = "2015-12"
pos = pct.dropna().to_frame("pct")
pos.index = pos.index.to_timestamp(how="end").normalize()
fig = go.Figure(go.Scatter(x=pos.index, y=pos["pct"].round(3), line_color="#6a4ce2"))
for y in (WIDE, TIGHT):
    fig.add_hline(y=y, line_dash="dot", line_color=E.GREY)
fig.update_layout(
    template="none", height=320, title="利差的位置（虚线是宽和窄的线）", yaxis_title="比例"
)
fig.show(config={"displaylogo": False, "responsive": True})
i = spread.index.get_loc(pd.Period(DATE, "M"))
past = spread.iloc[max(0, i - WINDOW) : i].dropna()
now = spread.iloc[i]
below = int((past < now).sum())
print(
    f"{DATE} 月底利差 {now:.2f}；之前 {len(past)} 个月底里有 {below} 个比它低，位置 {below}/{len(past)} = {below / len(past):.2f}"
)
years = {"宽": (pct >= WIDE).groupby(pct.index.year).sum()}
years["窄"] = (pct <= TIGHT).groupby(pct.index.year).sum()
years = pd.DataFrame(years)[pct.notna().groupby(pct.index.year).any()]
E.table(years[(years > 0).any(axis=1)].T, digits=0, caption="每年有几个月是宽、是窄")

# %% [markdown]
# ## 7. 复算一项检查：利差变宽，是不是在大跌之后
# 卡片的链条说：宽利差来自有人被迫卖出，不是市场平静地重新定价。检查办法：每个“宽”的月份，往前看 `BACK` 个月（连当月），有没有哪三个月里扣掉国债以后亏了超过 `LOSS`。两只基金有一只亏过就算。
#
# **怎么看**：第一行是宽的月份里有多大比例在亏过之后。表是那些前面没有亏过的宽月份。
#
# **说明什么**：大约六成在亏过之后，不到事先定的三分之二，所以算“没定论”。没有亏过的几段里，有的是数据刚开始、看不到之前的亏损。

# %%
h = hedged.loc["2002-08":]
loss = (h.rolling(3).sum() <= LOSS).any(axis=1)
after = loss.astype(float).rolling(BACK + 1, min_periods=1).max() == 1
wide = pct.reindex(h.index) >= WIDE
print(f"宽的月份 {int(wide.sum())} 个，其中 {after[wide].mean():.1%} 在亏过之后")
quiet = [str(m) for m in h.index[wide & ~after]]
table = pd.DataFrame({"年份": [m[:4] for m in quiet], "月": [m[5:] for m in quiet]})
E.table(table.groupby("年份")["月"].agg("、".join).to_frame("前面没有亏过的宽月份"))

# %% [markdown]
# ## 8. 自己试：利差动一下，当月赚亏多少
# 改 `FROM`、`TO` 换时间段，改第 1 节的 `FUND` 换基金。
#
# **怎么看**：每个点是一个月。横轴是这个月利差变了多少，纵轴是同一个月扣掉国债以后的收益。点往右下斜，说明利差变宽的月份在亏钱。
#
# **说明什么**：同一个月里两者反着走。这是记账上的关系，不能用来预测下个月。

# %%
FROM, TO = "2002-08", "2025-09"
# 这里要看“这个月里发生了什么”，所以利差按它所属的日期读（不是公布日期），才能和同一个月的收益对齐
own = E.fred("BAA10Y", start="1993-01-01", end=END).resample("ME").last()
own.index = own.index.to_period("M")
both = pd.DataFrame({"change": own.diff(), "ret": hedged[FUND]}).loc[FROM:TO].dropna()
if len(both) < 3:
    print("这一段时间里没有足够的数据，换一段")
else:
    slope = np.polyfit(both["change"], both["ret"], 1)[0]
    r = both.corr().iloc[0, 1]
    print(f"{len(both)} 个月：相关 {r:.2f}；利差变宽一个百分点的月份，{FUND} 平均变化 {slope:.1f}%")
    dots = go.Scatter(x=both["change"].round(2), y=both["ret"].round(2), mode="markers")
    dots.marker.color = {"LQD": "#257de0", "HYG": "#f47230"}[FUND]
    dots.text = [str(m) for m in both.index]
    fig = go.Figure(dots)
    fig.update_layout(template="none", height=420, title=f"{FUND}：利差变化和当月收益")
    fig.update_xaxes(title="当月利差变化（百分点）")
    fig.update_yaxes(title="当月收益（%）")
    fig.show(config={"displaylogo": False, "responsive": True})
