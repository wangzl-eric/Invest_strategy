# flake8: noqa: E402
"""IDEA-110: fallen-angel funds against HYG, computed again cell by cell.

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-21_eda_fallen-angels`` puts these cells at the top of
``eda.ipynb`` and runs them. Same-month description only, month returns, data to 2025-09-30, nothing written. The
monthly frame is built with the study's own ``state.py`` functions, without writing its files.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 堕落天使基金和普通高收益债基金：自己动手看（IDEA-110）
#
# 问的是一句话：把底仓里的高收益债基金 HYG 换成只买“堕落天使”的 ANGL，多赚的那一点是哪里来的。
#
# “堕落天使”是指原来是投资级、后来被降到高收益级的债券。
#
# 这一本每一格都现算。改了参数，按 Shift+Enter；想全部重来，点菜单 Run → Run All Cells。
#
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。这里只看同一个月里发生了什么。

# %% [markdown]
# ## 1. 可以改的参数
# `FUND` 看哪只堕落天使基金（`"ANGL"` 或 `"FALN"`），`OLD` 和谁比（`"HYG"` 或 `"LQD"`），`START` 从哪个月看起，`END` 数据截止日（只能往早改），`TAIL` 股市最差的月份取多少，`TARGET` 比较时把波动调到一年百分之几。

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

FUND, OLD = "ANGL", "HYG"
START, END = "2012-05", "2025-09-30"
TAIL = 0.10
TARGET = 10.0

spec = importlib.util.spec_from_file_location("idea110_state", HERE / "state.py")
ST = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ST)  # 研究自己的读数和算法，这里只读不写
panel = D.load_etf_panel(ST.TICKERS, start="2012-01-01", clock=END)
cash = D.load_cash(panel["ret"].index, clock=END)
ret = panel["ret"].dropna(axis=1, how="all")  # 到 END 为止还没有数据的基金不进表
excess = ST.monthly_excess(ret, cash) * 100  # 每月收益减现金，单位 %
total = (1 + ret).resample("ME").prod(min_count=1).sub(1).to_period("M") * 100
excess, total = excess.loc[START:], total.where(excess.notna()).loc[START:]
E.names(
    {
        "ANGL": "ANGL（堕落天使）",
        "FALN": "FALN（堕落天使，另一只指数）",
        "HYG": "HYG（普通高收益债）",
        "LQD": "LQD（投资级公司债）",
        "IEF": "IEF（中期国债）",
        "HYBB": "HYBB（只买 BB 级）",
        "SPY": "SPY（美股）",
        "diff": "堕落天使减对照",
        "clock": "降级潮的钟",
    },
    colors={"clock": E.INK},
)

# %% [markdown]
# ## 2. 这是什么东西
# 投资级的债被降级以后，很多持有人按规定必须卖。堕落天使基金在月底接下这些债，靠票息和价格回升赚钱。
#
# 比较两只基金，先减掉现金利率，再让两只的波动一样大（一年 10%）。通俗说：让两个人冒一样大的风险，再看谁赚得多。倍数用整段时间算，只为比较，不能当交易规则。
#
# **怎么看**：第一张是这只基金本身，投一美元、分红再投。第二张是同样风险下两只基金的累积。第三张是每年差几个百分点，柱子在零下就是输了。灰色竖带是美国衰退。
#
# **说明什么**：同样冒一份风险，堕落天使仍走在前面，但差距不是每年都有，大头在少数几年。

# %%
price = (1 + total[[FUND]].dropna() / 100).cumprod()
price.index = price.index.to_timestamp(how="end").normalize()
E.lines(price, f"{FUND}：一美元长到多少（含分红）", "美元")
pairs = excess[[FUND, OLD]].dropna()
same = pairs * (TARGET / (pairs.std() * 12**0.5))  # 同样波动，减现金，单位 %
curve = (1 + same / 100).cumprod()
curve.index = curve.index.to_timestamp(how="end").normalize()
E.lines(curve, f"同样 {TARGET:.0f}% 波动、减现金以后的累积（从 {pairs.index[0]} 起）", "倍")
year = same.groupby(same.index.year).apply(lambda g: ((1 + g / 100).prod() - 1) * 100)
gap = (year[FUND] - year[OLD]).rename("diff").to_frame()
E.bars(gap, f"每年 {FUND} 减 {OLD}，同样波动（首尾两年不一定是整年）", "百分点")
starts = panel["ret"].apply(lambda s: s.first_valid_index())[["ANGL", "FALN", "HYBB"]]
print("几只基金在数据里的第一天：", {k: str(v.date()) for k, v in starts.dropna().items()})

# %% [markdown]
# ## 3. 分布：每个月的收益长什么样
# **怎么看**：横轴是一个月赚亏百分之几（同样波动、减现金），柱子是有多少个月落在那里。黑线是“同样平均、同样宽的正态分布”应该有多少个月，也就是钟形曲线。偏度看哪边尾巴长，负数表示大跌比大涨更狠。
#
# **说明什么**：两只基金的尾巴都比钟形曲线长，最差的月份是同一个月。两者之差小得多，但也有钟形曲线解释不了的大月份。

# %%
cols = same.copy()
cols["diff"] = same[FUND] - same[OLD]
edges = np.arange(-18.25, 18.5, 0.5)
mid = (edges[:-1] + edges[1:]) / 2
fig = make_subplots(3, 1, subplot_titles=[E.name(c) for c in cols], shared_xaxes=True)
for i, (c, color) in enumerate(zip(cols, ["#257de0", "#00b894", "#8a8a8a"]), start=1):
    x = cols[c]
    z = (edges - x.mean()) / x.std() / 2**0.5
    cdf = np.array([0.5 * (1 + math.erf(v)) for v in z])
    fig.add_bar(
        x=mid, y=np.histogram(x, bins=edges)[0], marker_color=color, row=i, col=1
    )
    bell = (len(x) * np.diff(cdf)).round(2)
    fig.add_scatter(x=mid, y=bell, line=dict(color=E.INK, width=1.5), row=i, col=1)
fig.update_layout(height=620, showlegend=False, template="none", title="月收益分布和钟形曲线（黑线）")
fig.update_xaxes(title="一个月的收益（%）", row=3, col=1)
fig.update_yaxes(title="月数")
fig.show(config={"displaylogo": False, "responsive": True})
shape = pd.DataFrame(
    {
        "月数": cols.count(),
        "偏度": cols.skew(),
        "超额峰度": cols.kurt(),
        "最差月（%）": cols.min(),
        "是哪月": cols.idxmin().astype(str),
        "最好月（%）": cols.max(),
        "哪一月": cols.idxmax().astype(str),
    }
)
E.table(shape, digits=2)
print("不调波动时各自的最差月（%）：", excess[[FUND, OLD]].min().round(2).to_dict())

# %% [markdown]
# ## 4. 什么时候一起跌
# **怎么看**：图是从前面最高点跌下来多少（同样波动、减现金），越往下越深。表里“夏普”是每冒一份波动赚到多少，越大越好；“股市最差月份”是美股最差的那些月里这只基金平均赚亏多少。
#
# **说明什么**：两条回撤几乎同时发生。股市差的月份两只都跌，换基金没有换掉这一层风险。

# %%
wealth = (1 + same / 100).cumprod()
down = (wealth / wealth.cummax().clip(lower=1) - 1) * 100
down.index = down.index.to_timestamp(how="end").normalize()
E.lines(down, "从最高点跌下来多少（同样波动、月底数据）", "%")
spy = excess["SPY"].reindex(same.index)
bad = spy[spy <= spy.quantile(TAIL)].index
is_bad = same.index.isin(bad)
risk = pd.DataFrame(
    {
        "夏普（年）": same.mean() / same.std() * 12**0.5,
        "最深回撤（%）": down.min(),
        "股市最差月份平均（%）": same[is_bad].mean(),
        "和美股的相关（全部）": same.corrwith(spy),
        "和美股的相关（最差月份）": same[is_bad].corrwith(spy[is_bad]),
    }
)
print(f"股市最差的月份一共 {int(is_bad.sum())} 个")
E.table(risk, digits=2)
raw = (1 + excess[[FUND, OLD]].dropna() / 100).cumprod()
print(
    "不调波动时的最深回撤（%）：",
    ((raw / raw.cummax().clip(lower=1) - 1).min() * 100).round(1).to_dict(),
)

# %% [markdown]
# ## 5. 不同状态下的平均
# **怎么看**：把月份分成几组，看每组里当月平均收益（同样波动、减现金）。CPI 是物价指数，这里分“同比超过 3%”和“不超过”。衰退由美国经济研究局（NBER）事后认定。
#
# **说明什么**：衰退月份太少，这一组说明不了什么。物价高的月份里两只基金平均都不赚钱，两者之差也接近零。

# %%
rec = X.recession_months(X.nber_cycles(), same.index)
cpi = E.fred("CPIAUCSL", end=END)
cpi.index = cpi.index.to_period("M")
high = (cpi.pct_change(12) * 100).reindex(same.index) > 3
groups = {
    "全部月份": pd.Series(True, index=same.index),
    "衰退月份": rec == 1,
    "不是衰退": rec == 0,
    "CPI 同比超过 3%": high,
    "CPI 同比不超过 3%": ~high,
    "股市最差的月份": pd.Series(is_bad, index=same.index),
    "其余月份": pd.Series(~is_bad, index=same.index),
}
use = same.assign(diff=same[FUND] - same[OLD])
rows = {k: use[v.astype(bool)] for k, v in groups.items()}
by = pd.DataFrame({k: g.mean() for k, g in rows.items()}).T
by.insert(0, "月数", [len(g) for g in rows.values()])
E.table(by, digits={"月数": 0, FUND: 2, OLD: 2, "diff": 2})

# %% [markdown]
# ## 6. 卡片的信号：降级潮的钟
# 卡片的说法是：降级潮开始后的两年里，堕落天使多赚。信号很简单：事先定两波潮的起始月，之后 24 个月记 +1，其余记 -1。两波是能源公司那次和 2020 年那次。
#
# **怎么看**：台阶线在上面就是“潮后两年”。下面两行是拿一个月手算一遍。
#
# **说明什么**：整段历史里只有两个台阶，样本其实只有两次。两波的起始月是事先凭记忆里的公开报道定的，当时不一定看得出来。

# %%
DATE = "2020-03"
clock = ST.wave_clock(excess.index)
line = clock.to_frame("clock")
line.index = line.index.to_timestamp(how="end").normalize()
E.lines(line, "降级潮的钟：+1 是潮开始后的 24 个月", "+1 或 -1", height=280, digits=0)
when = pd.Period(DATE, "M")
for name, first in ST.WAVES.items():
    k = (when - pd.Period(first, "M")).n
    print(
        f"{DATE} 离 {name}（{first}）开始 {k} 个月：", "在 24 个月以内" if 0 < k <= ST.POST else "不在"
    )
print(
    f"所以 {DATE} 记 {int(ST.wave_clock(pd.PeriodIndex([when]))[when]):+d}；+1 的月数一共 {int((clock == 1).sum())} 个"
)

# %% [markdown]
# ## 7. 扣掉评级和久期以后还剩什么
# 堕落天使基金买的 BB 级债多、期限长，这两样本来就会带来差别。做法是一条回归：用同一个月的 HYG、投资级债、国债去解释它，解释不了的那部分叫残差。通俗说：同样的风险拼一个组合，看它比拼出来的多赚还是少赚。
#
# `CONTROLS` 是拿哪些基金去拼，`FIT_END` 是拼法只用到哪个月为止。
#
# **怎么看**：每根柱子是一个月的残差，橙色带是两次降级潮的月份，灰带是衰退。下面的表是降级潮那几个月残差加起来是多少；“超过对照”是把平时的平均（截距）加回去。
#
# **说明什么**：卡片原来以为降级潮那几个月它会比对照跌得多，算出来两次合计都是正的，也就是没有“先跌”。

# %%
CONTROLS = ["HYG", "LQD", "IEF"]
FIT_END = "2021-12"
d = excess[[FUND] + CONTROLS].dropna()
train = d.loc[:FIT_END]
A = np.column_stack([np.ones(len(train)), train[CONTROLS]])
beta = np.linalg.lstsq(A, train[FUND].to_numpy(), rcond=None)[0]
fitted = beta[0] + d[CONTROLS].to_numpy() @ beta[1:]
resid = d[FUND] - fitted
E.table(
    pd.DataFrame({"系数": beta}, index=["截距（%/月）"] + [E.name(c) for c in CONTROLS]),
    digits=2,
)
show = resid.to_frame("diff")
show.index = show.index.to_timestamp(how="end").normalize()
fig = go.Figure(go.Bar(x=show.index, y=show["diff"].round(2), marker_color="#8a8a8a"))
for _, c in X.nber_cycles().iterrows():
    if c["trough"] >= d.index[0] and c["peak"] < d.index[-1]:
        fig.add_vrect(
            x0=c["peak"].to_timestamp(how="end"),
            x1=c["trough"].to_timestamp(how="end"),
            line_width=0,
            fillcolor=E.SHADE,
        )
for a, b in ST.WAVE_MONTHS.values():
    first, last = pd.Period(a, "M"), pd.Period(b, "M")
    if first <= d.index[-1]:
        fig.add_vrect(
            x0=first.to_timestamp(),
            x1=last.to_timestamp(how="end"),
            line_width=0,
            fillcolor="rgba(244,114,48,0.20)",
        )
fig.update_layout(
    title=f"{FUND} 每个月解释不了的部分（残差）", yaxis_title="%", template="none", height=340
)
fig.show(config={"displaylogo": False, "responsive": True})
one = d.loc[when] if when in d.index else d.iloc[-1]
parts = [beta[0]] + list(beta[1:] * one[CONTROLS].to_numpy())
print(
    f"手算 {one.name}：{FUND} 当月 {one[FUND]:.2f}% 减去拼出来的 "
    + " + ".join(f"{p:.2f}" for p in parts)
    + f" = {one[FUND] - sum(parts):.2f}%"
)
wave = {}
for name, (a, b) in ST.WAVE_MONTHS.items():
    s = resid.loc[a:b]
    if len(s):
        wave[f"{name} {a} 到 {b}"] = {
            "月数": len(s),
            "残差合计（%）": s.sum(),
            "超过对照合计（%）": s.sum() + beta[0] * len(s),
        }
E.table(pd.DataFrame(wave).T, digits={"月数": 0, "残差合计（%）": 2, "超过对照合计（%）": 2})

# %% [markdown]
# ## 8. 自己试
# 换两只基金和一段时间，看同一个月里两者差多少。可以选 `"ANGL"` `"FALN"` `"HYG"` `"HYBB"` `"LQD"` `"EMB"` `"IEF"` `"SPY"`。比如 ANGL 对 HYBB，看多赚的是不是只因为 BB 级债多。

# %%
A_FUND, B_FUND = "ANGL", "HYBB"
FROM, TO = "2020-11", "2025-09"
pair = excess.reindex(columns=[A_FUND, B_FUND]).loc[FROM:TO].dropna()
if len(pair) < 3:
    print("这一段时间里两只基金没有共同的数据，换一对或换时间")
else:
    g = pair[A_FUND] - pair[B_FUND]
    print(f"{len(g)} 个月，{A_FUND} 减 {B_FUND} 平均每月 {g.mean():.2f}%")
    print(f"最差 {g.min():.2f}%（{g.idxmin()}），最好 {g.max():.2f}%（{g.idxmax()}）")
    print(f"两者当月收益的相关系数 {pair.corr().iloc[0, 1]:.2f}")
    level = pair * (TARGET / (pair.std() * 12**0.5))  # 画图前先调到同样波动
    line = (level / 100 + 1).cumprod()
    line.index = line.index.to_timestamp(how="end").normalize()
    E.lines(line, f"{A_FUND} 和 {B_FUND}：同样波动、减现金以后的累积", "倍", height=320)
