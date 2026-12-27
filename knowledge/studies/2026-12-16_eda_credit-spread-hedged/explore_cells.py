# flake8: noqa: E402
"""IDEA-100: the duration-hedged credit module (HC), computed again cell by cell.

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-16_eda_credit-spread-hedged`` puts these cells at
the top of ``eda.ipynb`` and runs them. Same-month description only, data to 2021-12-31 (the study's own end),
nothing written. The module is built with the study's own ``checks.build_hc``; the futures hedge is not read here.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 扣掉国债风险的公司债：自己动手看（IDEA-100）
#
# 问的是一句话：不想单独赌利率，只拿公司债比国债多付的那部分利差，值不值得放进底仓。
#
# 做法：买公司债基金，同时卖出一部分国债基金，让整个组合对利率涨跌基本不敏感。这个组合下面叫 HC。
#
# 这一本每一格都现算。改了参数，按 Shift+Enter；想全部重来，点菜单 Run → Run All Cells。
#
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。这份研究只读到 2021 年底，这里也一样。

# %% [markdown]
# ## 1. 可以改的参数
# `END` 数据截止日，只能往早改。`HEDGE_WIN` 用过去多少个交易日估“卖多少国债”，`VOL_WIN` 用过去多少个交易日估波动。`TARGET` 比较时把波动调到一年百分之几。`DATE` 第 6 节手算哪个月底。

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
from knowledge.shared.eda.stats import ols_hac

END = "2021-12-31"
HEDGE_WIN, VOL_WIN = 252, 63
TARGET = 10.0
DATE = "2019-12"

spec = importlib.util.spec_from_file_location("idea100_checks", HERE / "checks.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)  # 只用研究自己的算法，不读期货，不写文件
END = str(min(pd.Timestamp(END), pd.Timestamp("2021-12-31")).date())
panel = D.load_etf_panel(["LQD", "HYG", "IEF", "SPY"], clock=END)
ret = panel["ret"].loc[:END]
rf = D.load_cash(ret.index, clock=END)
hc = C.build_hc(ret, rf, win=HEDGE_WIN, volwin=VOL_WIN)
series = {"HC": hc.daily, "uLQD": hc.u["LQD"], "uHYG": hc.u["HYG"]}
series |= {k: ret[k] - rf for k in ("LQD", "HYG", "IEF", "SPY")}  # 减掉现金利息
daily = pd.DataFrame(series)
names = {"HC": "HC（扣国债后的组合）", "uLQD": "LQD 扣国债后", "uHYG": "HYG 扣国债后"}
names |= {"LQD": "LQD（投资级公司债）", "HYG": "HYG（高收益公司债）", "IEF": "IEF（中期国债）"}
names |= {"SPY": "SPY（美股）", "spread": "Baa 利差"}
colors = {"HC": "#6a4ce2", "uLQD": "#257de0", "uHYG": "#f47230", "IEF": "#22a06b"}
colors |= {"LQD": "#8fbdf0", "HYG": "#f9b898", "SPY": E.GREY, "spread": E.INK}
E.names(names, colors=colors)
sharpe = {
    k: daily[k].mean() / daily[k].std() * 252**0.5 for k in ("uLQD", "uHYG", "HC")
}
print("到", END, "为止的夏普：", {E.name(k): round(float(v), 2) for k, v in sharpe.items()})

# %% [markdown]
# ## 2. 这是什么东西
# 利差是公司债比国债多给的利息。基金价格里，利息和利率涨跌混在一起；扣掉国债部分以后，剩下的才是利差带来的。
#
# **怎么看**：第一张是利差本身。第二张是三只基金各自的累积（含分红）。第三张是扣掉国债以后的累积，各自调到同样波动；倍数用整段数据算，只为比较。
#
# **说明什么**：IEF 在股市大跌时往往涨，公司债在同样的时候跌得更难看；扣掉国债以后，危机里的坑就更深、更清楚。

# %%
level = D.load_fred(["BAA10Y"], start="1993-01-01", clock=END)["BAA10Y"]
E.lines(level.to_frame("spread"), "Baa 公司债比十年国债多给多少", "百分点", height=300)
raw = (1 + ret[["LQD", "HYG", "IEF"]]).cumprod()
E.lines(raw, "三只基金本身：一美元长到多少（从各自第一天起）", "美元", height=320)
month = daily.apply(lambda s: C.monthly(s.dropna()))  # 每月收益
pair = month[["HC", "uLQD", "uHYG"]].dropna()
same = pair * (TARGET / 100 / (pair.std() * 12**0.5))
E.lines((1 + same).cumprod(), f"扣国债以后、减现金、同样 {TARGET:.0f}% 波动的累积", "倍")
print("数据：穆迪 Baa、Aaa 收益率，经 FRED（圣路易斯联储）；版权归穆迪")

# %% [markdown]
# ## 3. 分布：一个月能赚亏多少
# **怎么看**：横轴是一个月的收益（同样波动），柱子是月数，黑线是同样宽的钟形曲线（正态分布）。偏度为负表示大跌比大涨更狠。超额峰度衡量肥尾，钟形曲线是零。
#
# **说明什么**：组合 HC 的左尾比右尾长得多，平时小赚，出事的月份一次亏很多。

# %%
edges = np.arange(-25.5, 25.6, 1.0)
mid = (edges[:-1] + edges[1:]) / 2
fig = make_subplots(3, 1, subplot_titles=[E.name(c) for c in same], shared_xaxes=True)
for i, c in enumerate(same, start=1):
    x = same[c] * 100
    z = (edges - x.mean()) / x.std() / 2**0.5
    bell = len(x) * np.diff([0.5 * (1 + math.erf(v)) for v in z])
    fig.add_bar(
        x=mid, y=np.histogram(x, edges)[0], marker_color=colors[c], row=i, col=1
    )
    fig.add_scatter(x=mid, y=bell.round(2), line_color=E.INK, row=i, col=1)
fig.update_layout(height=600, showlegend=False, template="none", title="月收益分布和钟形曲线")
fig.update_xaxes(title="一个月的收益（%）", row=3, col=1)
fig.update_yaxes(title="月数")
fig.show(config={"displaylogo": False, "responsive": True})
shape = {"月数": same.count(), "偏度": same.skew(), "超额峰度": same.kurt()}
shape["最差月（%）"], shape["是哪月"] = same.min() * 100, same.idxmin().dt.strftime("%Y-%m")
shape["最好月（%）"], shape["哪一月"] = same.max() * 100, same.idxmax().dt.strftime("%Y-%m")
E.table(pd.DataFrame(shape), digits=2)

# %% [markdown]
# ## 4. 什么时候一起跌
# **怎么看**：图是从最高点跌下来多少（同样波动，从三条线都有数据那天起）。表里“夏普”是每冒一份波动赚到多少（这里只算这一段，所以和第 1 节的数不一样）；“股市最差月份”是美股最差的那十分之一月份里，平均一个月赚亏多少。
#
# **说明什么**：三条线一起往下，扣掉国债并没有避开危机。HC 在股市最差的月份平均亏得很明显。

# %%
wealth = (1 + same).cumprod()
down = (wealth / wealth.cummax().clip(lower=1) - 1) * 100
E.lines(down, "从最高点跌下来多少（同样波动）", "%")
spy = month["SPY"].reindex(pair.index)
bad = spy <= month["SPY"].reindex(month["HC"].dropna().index).quantile(0.10)
risk = pd.DataFrame({"夏普（年）": same.mean() / same.std() * 12**0.5})
risk["最深回撤（%）"] = down.min()
risk["股市最差月份平均（%）"] = same[bad].mean() * 100
risk["和美股的相关"] = same.corrwith(spy)
print(f"股市最差的月份 {int(bad.sum())} 个，一共 {len(pair)} 个月")
hm = month["HC"].dropna()
worst = month["SPY"].reindex(hm.index) <= month["SPY"].reindex(hm.index).quantile(0.10)
print(
    f"HC 全部历史（不调波动）：最差的 {int(worst.sum())} 个股市月份平均 {hm[worst].mean():.2%}，其余月份 {hm[~worst].mean():.2%}"
)
E.table(risk, digits=2)

# %% [markdown]
# ## 5. 不同状态下的平均
# **怎么看**：把月份分组，看每组当月平均收益（同样波动，单位是百分之几一个月）。CPI 是物价指数。衰退由美国经济研究局（NBER）事后认定。
#
# **说明什么**：分得最开的是股市好坏。亏钱的那几组月数都很少，差别要打折看。

# %%
months = same.index.to_period("M")
rec = X.recession_months(X.nber_cycles(), months).to_numpy() == 1
cpi = E.fred("CPIAUCSL", end=END)
cpi.index = cpi.index.to_period("M")
high = (cpi.pct_change(12) * 100).reindex(months).to_numpy() > 3
stress = bad.to_numpy()
groups = {"全部月份": rec | ~rec, "衰退月份": rec, "不是衰退": ~rec, "CPI 同比超过 3%": high}
groups |= {"CPI 同比不超过 3%": ~high, "股市最差的月份": stress, "其余月份": ~stress}
rows = {k: {"月数": int(v.sum()), **(same[v].mean() * 100)} for k, v in groups.items()}
E.table(pd.DataFrame(rows).T.astype({"月数": int}), digits=2)

# %% [markdown]
# ## 6. 卡片的做法：卖多少国债
# 每个月底，看过去 `HEDGE_WIN` 个交易日里公司债基金跟着 IEF 动多少（回归斜率），下个月就卖掉这么多 IEF。斜率为负，意思是反过来要买一点。
#
# **怎么看**：线是每个月底估出来的比例。下面挑 `DATE` 这个月底手算一遍，两只基金按波动倒数分钱，再把整个组合调到目标波动。
#
# **说明什么**：LQD 的比例一般在一以下，危机里会突然变小；HYG 的比例常常是负的，说明高收益债和国债经常反着走。手算的最后几行还能看到：市场平静时，整个组合要放大好几倍才够到目标波动。

# %%
ratios = hc.h.rename(columns={"LQD": "uLQD", "HYG": "uHYG"})
E.lines(ratios, "卖出的国债比例（每一块钱公司债，卖几块 IEF）", "倍", height=320, digits=2)
if len(hc.h.loc[:DATE]) == 0:
    print(f"{DATE} 之前数据还不够长，换一个更晚的日期（最早 {hc.h.index[0].date()}）")
else:
    m = hc.h.loc[:DATE].index[-1]
    funds = list(hc.h.loc[m].dropna().index)  # 这一天数据够长的基金
    h = {}
    for k in funds:
        window = daily[[k, "IEF"]].loc[:m].dropna().iloc[-HEDGE_WIN:]
        h[k] = window.cov().iloc[0, 1] / window["IEF"].var()
    past = daily[funds + ["IEF"]].loc[:m].iloc[-VOL_WIN:]
    u = pd.DataFrame({k: past[k] - h[k] * past["IEF"] for k in h})
    share = (1 / u.std()) / (1 / u.std()).sum()
    scale = 0.10 / ((u @ share).std() * 252**0.5)
    print(f"月底 {m.date()}，国债比例用之前 {HEDGE_WIN} 个交易日")
    for k in h:
        print(
            f"  {k}：国债比例 {h[k]:.2f}，分到 {share[k]:.0%}，放大 {scale:.2f} 倍后持有 {scale * share[k]:.2f}"
        )
    print(f"  IEF：持有 {-scale * sum(share[k] * h[k] for k in h):.2f}（负数是卖出）")
    print(
        "研究代码在同一天算出的国债比例：",
        {k: round(float(v), 2) for k, v in hc.h.loc[m].dropna().items()},
    )

# %% [markdown]
# ## 7. 复算一项检查：扣完以后，还跟不跟利率走
# 办法：用每个月的收益对同月 IEF 的收益做回归，斜率就是“跟利率走多少”。改 `FROM`、`TO` 看某一段。
#
# **怎么看**：柱子是斜率，接近零就是扣干净了。事先定的线：组合的斜率绝对值超过零点四算失败。
#
# **说明什么**：整段里组合几乎不跟利率走；短一些的时间段里会偏开，因为比例是用过去估的。

# %%
FROM, TO = "2002-07", "2021-12"
slopes = {}
for k in ("LQD", "HYG", "HC"):
    j = month[[k, "IEF"]].dropna()
    j = j[j.index.to_period("M") >= pd.Period(FROM, "M")]
    j = j[j.index.to_period("M") <= pd.Period(TO, "M")]
    if len(j) < 12:
        continue
    A = np.column_stack([np.ones(len(j)), j["IEF"].to_numpy()])
    fit = ols_hac(j[k].to_numpy(), A, lags=3)
    slopes[k] = {"斜率": fit["beta"][1], "误差": fit["se"][1], "月数": len(j)}
if not slopes:
    print("这一段太短，至少要 12 个月")
else:
    t = pd.DataFrame(slopes).T.astype({"月数": int})
    fig = go.Figure(go.Bar(x=[E.name(k) for k in t.index], y=t["斜率"].round(3)))
    fig.data[0].marker.color = [colors[k] for k in t.index]
    fig.data[0].error_y = dict(type="data", array=(2 * t["误差"]).round(3))
    fig.update_layout(template="none", height=320, title="对 IEF 的斜率（竖线是两倍误差）")
    fig.update_yaxes(title="斜率")
    fig.show(config={"displaylogo": False, "responsive": True})
    E.table(t, digits={"斜率": 2, "误差": 2, "月数": 0})

# %% [markdown]
# ## 8. 自己试：一段大跌里，钱亏在哪条腿上
# 改 `A`、`B` 两个日期。组合有三条腿：买 LQD、买 HYG、卖 IEF。下面是每条腿和整个组合这一段的合计，组合不调波动。
#
# **怎么看**：负的柱子是亏钱的腿。
#
# **说明什么**：疫情那一段里，两只公司债亏钱，卖出的国债也在亏，三条腿一起亏。

# %%
A, B = "2020-02-19", "2020-03-23"
legs = hc.legs_ret.loc[A:B]
if len(legs) < 2:
    print("这一段没有数据，换两个日期")
else:
    total = {
        "uLQD": legs["LQD"],
        "uHYG": legs["HYG"],
        "IEF": legs["IEF short"],
        "HC": hc.daily.loc[A:B],
    }
    total = {k: ((1 + v).prod() - 1) * 100 for k, v in total.items()}
    labels = ["LQD 这条腿", "HYG 这条腿", "卖 IEF 这条腿", "整个组合"]
    fig = go.Figure(go.Bar(x=labels, y=[round(v, 2) for v in total.values()]))
    fig.data[0].marker.color = [colors[k] for k in total]
    fig.update_layout(template="none", height=320, title=f"{A} 到 {B} 的合计")
    fig.update_yaxes(title="%")
    fig.show(config={"displaylogo": False, "responsive": True})
    print("、".join(f"{n} {v:.1f}%" for n, v in zip(labels, total.values())))
