# flake8: noqa: E402
"""IDEA-112: the market-wide breadth of insider buying, computed again cell by cell.

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-21_eda_insider-market-tilt`` puts these cells at
the top of ``eda.ipynb`` and runs them. Description only: filings to 2025-09-30, prices to 2021-12-31 as in the
study, nothing written. The filings are read and the breadth is counted with the study's own ``insiderdata.py``.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 全市场的内部人买入：自己动手看（IDEA-112）
#
# 问的是一句话：美国很多公司的高管和董事同时在买自家股票时，能不能当作股票该多拿一点的信号。
#
# 内部人是公司的高管和董事。他们买卖自家股票，几天内要向证监会报一张表。
#
# 这一本每一格都现算。改了参数，按 Shift+Enter；想全部重来，点菜单 Run → Run All Cells。读申报表的第一格要等半分钟左右。
#
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。这里只看信号长什么样，和同时、之前的市场发生了什么。
#
# 数据：美国证监会的内部人交易申报数据集；基金价格来自 Yahoo；现金利率和物价来自 FRED。股价只读到研究当时的截止日。

# %% [markdown]
# ## 1. 可以改的参数
# `FILINGS_END` 申报表读到哪天，`PRICE_END` 价格读到哪天，两个都只能往早改。`BUY_MONTHS` 往回数几个月的买入，`ACTIVE_MONTHS` 分母往回数几个月，`Z_MONTHS` 和过去多少个月比。`FUND` 看哪只股票基金（`"SPY"`、`"IWM"`、`"EFA"`、`"EEM"`、`"EWJ"`）。`DATE` 手算哪个月。`TARGET` 比较时把波动调到一年百分之几。`LOOKBACK` 看市场过去多少个交易日。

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

FILINGS_END, PRICE_END = "2025-09-30", "2021-12-31"
BUY_MONTHS, ACTIVE_MONTHS, Z_MONTHS = 3, 12, 36
FUND = "IWM"
DATE = "2020-03"
TARGET = 10.0
LOOKBACK = 126

FILINGS_END = str(min(pd.Timestamp(FILINGS_END), pd.Timestamp("2025-09-30")).date())
PRICE_END = str(min(pd.Timestamp(PRICE_END), pd.Timestamp("2021-12-31")).date())
LOOKBACK = max(5, abs(int(LOOKBACK)))  # 只往回看
spec = importlib.util.spec_from_file_location("idea112_data", HERE / "insiderdata.py")
I = importlib.util.module_from_spec(spec)
spec.loader.exec_module(I)  # 研究自己的读数和算法，这里只读不写
f4 = I.filings()  # 一行是一张内部人持股变动申报表
f4 = f4[f4["filing_date"] <= FILINGS_END]
days = D.load_etf_panel(["SPY"], start="2004-01-01", clock=FILINGS_END)["ret"].index
mk = I.market(PRICE_END)  # 基金的每日收益，只到价格截止日
names = {"buy": "买入", "sell": "卖出", "b": "买入面", "bS": "卖出面", "s": "买入面打分"}
funds = {"SPY": "SPY（美股大公司）", "IWM": "IWM（美股小公司）", "EFA": "EFA（发达市场）"}
funds.update({"EEM": "EEM（新兴市场）", "EWJ": "EWJ（日本）", "sleeve": "五只股票基金组合"})
colors = {
    "buy": "#257de0",
    "b": "#257de0",
    "sell": "#f47230",
    "bS": "#f47230",
    "s": E.INK,
}
colors.update({"SPY": "#9a7b4f", "IWM": "#2e9e6a", "sleeve": "#6a4ce2"})
E.names({**names, **funds}, colors=colors)
print(f"读到 {len(f4):,} 张申报表，涉及 {f4['cik'].nunique():,} 家公司；价格读到 {mk.days[-1].date()}")

# %% [markdown]
# ## 2. 这是什么东西
# 原料是一张张申报表。这里只算高管或董事用自己的钱在市场上买（或卖）股票的那些。
#
# **怎么看**：第一张是每个月有多少张买入表和卖出表。第二张是所选基金本身，一美元长到多少。灰色竖带是美国衰退。
#
# **说明什么**：多数月份卖出表比买入表多得多，因为高管的股票很多是公司发的，卖出来花钱很平常。自己掏钱买少见一些，更值得看。市场大跌的月份，买入表突然变多，有时超过卖出表。

# %%
od = f4[f4["od"]]
count = {
    k: od[od[k]].set_index("filing_date").resample("ME").size() for k in ("buy", "sell")
}
E.lines(pd.DataFrame(count), "高管和董事每个月交了几张申报表", "张", height=320, digits=0)
total = (1 + mk.ret[FUND].dropna()).cumprod().to_frame(FUND)
E.lines(total, f"{funds[FUND]}：一美元长到多少（含分红）", "美元", height=300)
bought = f4[f4["buy"]]
by_year = bought.groupby(bought["filing_date"].dt.year)["od"].mean()
late = bought[(bought["filing_date"] >= "2023-04-01") & bought["od"]]
said = late["aff10b5one"].astype(str).isin(["1", "0"]).sum()
planned = late["aff10b5one"].astype(str).eq("1").sum()
print(f"买入表里，高管或董事交的占 {bought['od'].mean():.0%}（最低的一年 {by_year.min():.0%}）")
if said:
    print(f"2023 年 4 月起表上多了“是否按事先定好的计划交易”一栏：打了勾的买入表占 {planned / said:.1%}")

# %% [markdown]
# ## 3. 信号长什么样，手算一个月
# **买入面**：最近几个月里，有高管或董事买过股票的公司，占最近一年交过申报表的公司多少。打分是把这个月的买入面和过去几年自己比：高出平均几个“平常的波动幅度”（标准差），最多算两个。
#
# **怎么看**：第一张两条线是买入面和卖出面。第二张是打分，零上表示比过去几年买得广。最下面是手算。每个月底只用上一个交易日为止交上来的表。
#
# **说明什么**：买入面平时起伏不大，市场大跌时跳高，这时卖出面往下走。打分跳上去以后，过几个月就落回来。

# %%
I.BUY_MONTHS, I.ACTIVE_MONTHS, I.Z_MONTHS = BUY_MONTHS, ACTIVE_MONTHS, Z_MONTHS
I.c084.ACTIVE_MONTHS = ACTIVE_MONTHS
d = I.breadth(f4, days)  # 研究自己的数法
E.lines(d[["b", "bS"]] * 100, "买入面和卖出面（每月底）", "占公司数的百分比", height=320, digits=1)
E.lines(d[["s"]], "买入面打分（和过去自己比，限在正负二之间）", "几个标准差", height=300)
hit = d.loc[d.index.to_period("M") == pd.Period(DATE, "M")]
if len(hit) and pd.notna(hit["s"].iloc[0]):
    t, prev = hit.index[0], hit["prev"].iloc[0]
    seen = f4[f4["filing_date"] <= prev]
    near = seen[seen["filing_date"] > prev - pd.DateOffset(months=BUY_MONTHS)]
    year = seen[seen["filing_date"] > prev - pd.DateOffset(months=ACTIVE_MONTHS)]
    buyers = near.loc[near["od"] & near["buy"], "cik"].nunique()
    active = year["cik"].nunique()
    past = d.loc[:t, "b"].tail(Z_MONTHS)
    z = (buyers / active - past.mean()) / past.std()
    print(f"{t.date()}：用到 {prev.date()} 为止的表")
    print(
        f"最近 {BUY_MONTHS} 个月买过的公司 {buyers:,} 家 / 最近 {ACTIVE_MONTHS} 个月交过表的公司 {active:,} 家 = {buyers / active:.1%}"
    )
    print(f"过去 {Z_MONTHS} 个月买入面平均 {past.mean():.1%}，标准差 {past.std():.1%}")
    print(
        f"打分 = ({buyers / active:.1%} - {past.mean():.1%}) / {past.std():.1%} = {z:+.2f}，限幅后 {np.clip(z, -2, 2):+.2f}"
    )
    print(f"研究的做法是股票仓位乘以 1 + 打分/4 = {1 + np.clip(z, -2, 2) / 4:.2f}")
    got_b, got_s = hit["b"].iloc[0], hit["s"].iloc[0]
    print(f"对一下研究自己的数法：买入面 {got_b:.1%}，打分 {got_s:+.2f}")
else:
    print(f"{DATE} 不在能打分的范围里：第一个能打分的月底是 {d['s'].first_valid_index().date()}")

# %% [markdown]
# ## 4. 分布
# **怎么看**：上图横轴是所选基金一个月比现金多赚多少，下图横轴是一个月的买入面。柱子是月数，黑线是同样宽的钟形曲线（正态分布）。偏度看哪边尾巴长，超额峰度衡量肥尾，钟形曲线是零。
#
# **说明什么**：股票收益左边尾巴长，大跌比大涨狠。买入面反过来，右边尾巴长：少数恐慌的月份里买的公司特别多。

# %%
month = ((1 + mk.ex).resample("ME").prod(min_count=1) - 1) * 100  # 每月比现金多赚，%
month["sleeve"] = ((1 + I.sleeve_excess(mk)).resample("ME").prod(min_count=1) - 1) * 100
two = {FUND: month[FUND].dropna(), "b": d["b"].dropna() * 100}
titles = [f"{funds[FUND]} 月收益（%）", "买入面（%）"]
fig = make_subplots(2, 1, subplot_titles=titles, vertical_spacing=0.14)
shape = {}
for i, (c, x) in enumerate(two.items(), start=1):
    edges = np.linspace(x.min() - 0.5, x.max() + 0.5, 45)
    mid = (edges[:-1] + edges[1:]) / 2
    cdf = [0.5 * (1 + math.erf(v)) for v in (edges - x.mean()) / x.std() / 2**0.5]
    fig.add_bar(
        x=mid.round(2),
        y=np.histogram(x, edges)[0],
        marker_color=colors.get(c, "#2e9e6a"),
        row=i,
        col=1,
    )
    fig.add_scatter(
        x=mid.round(2),
        y=(len(x) * np.diff(cdf)).round(2),
        line_color=E.INK,
        row=i,
        col=1,
    )
    row = {
        "月数": len(x),
        "平均": x.mean(),
        "中位数": x.median(),
        "偏度": x.skew(),
        "超额峰度": x.kurt(),
    }
    row.update(
        {
            "最低": x.min(),
            "是哪月": str(x.idxmin())[:7],
            "最高": x.max(),
            "哪一月": str(x.idxmax())[:7],
        }
    )
    shape[c] = row
fig.update_layout(height=520, showlegend=False, template="none", title="分布和钟形曲线")
fig.update_yaxes(title="月数")
fig.show(config={"displaylogo": False, "responsive": True})
E.table(pd.DataFrame(shape).T, digits=2)

# %% [markdown]
# ## 5. 什么时候一起跌
# 几条线调到同样的波动再比。调整的倍数用了整段数据，只为看图，实际做不到。
#
# **怎么看**：图是从前一个最高点跌了多少。表一里“最差月份”是美股最差的那十分之一个月，看各自平均亏多少。表二是研究事先选定的几段下跌：那段时间美股跌了多少，买入面之前多少、期间和之后一小段里最高到多少。
#
# **说明什么**：几只股票基金是一起跌的，换一只分散不了多少。每一段下跌里买入面都抬高了，但高低差很多。

# %%
cols = [c for c in dict.fromkeys(["SPY", FUND, "sleeve"])]
r = month[cols].dropna() / 100
same = r * (TARGET / 100 / (r.std() * 12**0.5))
wealth = (1 + same).cumprod()
dd = (wealth / wealth.cummax().clip(lower=1) - 1) * 100
E.lines(dd, f"从最高点回落（同样 {TARGET:.0f}% 波动，减现金）", "%", height=300, digits=1)
worst = r["SPY"] <= r["SPY"].quantile(0.1)
risk = pd.DataFrame(
    {
        "一年多赚（%）": same.mean() * 1200,
        "收益/波动": same.mean() / same.std() * 12**0.5,
        "最大回撤（%）": dd.min(),
        "最差月份平均（%）": same[worst].mean() * 100,
    }
)
E.table(risk, digits=2, caption=f"{r.index[0]:%Y-%m} 到 {r.index[-1]:%Y-%m}")
falls = {}
for k, (a, b) in I.EPISODES.items():
    part = mk.ret["SPY"].loc[a:b]
    if not len(part) or pd.Timestamp(b) > pd.Timestamp(PRICE_END):
        continue
    before = d.loc[: pd.Timestamp(a) - pd.Timedelta(days=1)]
    around = d.loc[a : pd.Timestamp(b) + pd.DateOffset(months=3), "b"]
    falls[f"{a} 到 {b}"] = {
        "美股这一段（%）": ((1 + part).prod() - 1) * 100,
        "之前的买入面（%）": before["b"].iloc[-1] * 100 if len(before) else np.nan,
        "最高到（%）": around.max() * 100,
        "最高在哪个月": str(around.idxmax())[:7] if around.notna().any() else "",
    }
E.table(pd.DataFrame(falls).T.infer_objects(), digits=1)

# %% [markdown]
# ## 6. 什么状态下内部人买得广
# 衰退由美国经济研究局事后认定。通胀高指物价同比超过百分之三。“过去涨跌”只用到当月月底为止的价格。
#
# **怎么看**：表里每一行是一类月份，给出月数、平均买入面和平均打分。下面的柱子按美股过去一段的涨跌从差到好分成三组。
#
# **说明什么**：衰退里、美股当月大跌时、过去跌得多的时候，内部人买得明显更广；通胀高低差别很小。打分从二〇〇九年底才有，所以衰退那一行的打分只来自最近一次衰退。这是“跌了才买”，不说明买完会怎样。

# %%
m = d[["b", "s"]].copy()
m.index = m.index.to_period("M")
m["b"] *= 100
rec = X.recession_months(X.nber_cycles(), m.index)
cpi = E.fred("CPIAUCSL", start="1993-01-01", end=FILINGS_END)
yoy = (cpi.pct_change(12) * 100).set_axis(cpi.index.to_period("M")).reindex(m.index)
tri = (1 + mk.ret["SPY"].dropna()).cumprod()
past = ((tri / tri.shift(LOOKBACK) - 1) * 100).reindex(d.index)
past.index = m.index
spy_month = month["SPY"].set_axis(month.index.to_period("M")).reindex(m.index)
bad = spy_month <= spy_month.quantile(0.1)
third = pd.qcut(past.dropna(), 3, labels=["过去最差的三分之一", "中间", "过去最好的三分之一"])
groups = {
    "衰退": rec == 1,
    "不在衰退": rec == 0,
    "通胀高": yoy > 3,
    "通胀不高": yoy <= 3,
    "美股当月在最差十分之一": bad,
    "其他有股价的月份": ~bad & spy_month.notna(),
}
groups.update({k: third.reindex(m.index) == k for k in third.cat.categories})
state = {
    k: {
        "月数": int(m.loc[f, "b"].count()),
        "买入面（%）": m.loc[f, "b"].mean(),
        "打分": m.loc[f, "s"].mean(),
    }
    for k, f in groups.items()
}
E.table(pd.DataFrame(state).T.astype({"月数": int}), digits=2)
bars = [state[k]["买入面（%）"] for k in third.cat.categories]
fig = go.Figure(
    go.Bar(x=list(third.cat.categories), y=np.round(bars, 2), marker_color=colors["b"])
)
fig.update_layout(
    height=320, template="none", title=f"按美股过去 {LOOKBACK} 天涨跌分组的平均买入面", yaxis_title="%"
)
fig.show(config={"displaylogo": False, "responsive": True})

# %% [markdown]
# ## 7. 研究的一个核对，从原始数据再算一遍
# 研究要先确认两件事：内部人是不是跌了才买，打分是不是只是价格换了个样子。办法是秩相关：两个量排名次，看名次走得多一致，一是完全同向，负一是完全反向。
#
# **怎么看**：改 `LOOKBACK` 重跑。图上每个点是一个月底：横轴是美股之前那段涨跌，纵轴是买入面。
#
# **说明什么**：关系是明显反向的，跌得越多买得越广。打分和价格也反向，但没有强到只是价格的翻版。

# %%
ends = d.index[d.index <= PRICE_END]
dd252 = (tri / tri.rolling(252, min_periods=252).max() - 1).reindex(ends)
look = d.loc[ends].assign(
    past=((tri / tri.shift(LOOKBACK) - 1) * 100).reindex(ends), dd=dd252
)


def rank_corr(a, b):
    z = look[[a, b]].dropna()
    return z[a].corr(z[b], method="spearman"), len(z)


pairs = {
    f"买入面 和 美股过去 {LOOKBACK} 天": ("b", "past"),
    f"打分 和 美股过去 {LOOKBACK} 天": ("s", "past"),
    "打分 和 美股离一年高点的距离": ("s", "dd"),
    "买入面 和 卖出面": ("b", "bS"),
}
for label, (a, b) in pairs.items():
    rho, n = rank_corr(a, b)
    print(f"{label}：秩相关 {rho:+.2f}（{n} 个月底）")
alike = d[["s", "s_num"]].dropna().corr().iloc[0, 1]
print(f"打分和“只数买入公司、不除以分母”的打分相关 {alike:.2f}")
z = look[["past", "b"]].dropna()
fig = go.Figure(
    go.Scatter(
        x=z["past"].round(2),
        y=(z["b"] * 100).round(2),
        mode="markers",
        text=z.index.strftime("%Y-%m"),
    )
)
fig.update_traces(
    marker_color=colors["b"],
    hovertemplate="%{text}<br>美股 %{x}%<br>买入面 %{y}%<extra></extra>",
)
fig.update_layout(height=380, template="none", title="跌得越多，买的公司越广")
fig.update_xaxes(title=f"美股过去 {LOOKBACK} 个交易日涨跌（%）")
fig.update_yaxes(title="买入面（%）")
fig.show(config={"displaylogo": False, "responsive": True})

# %% [markdown]
# ## 8. 自己试
# 在 `FROM`、`TO` 之间找买入面最高的几个月，看当时市场之前发生了什么。`TOP` 改看几个月。

# %%
FROM, TO, TOP = "2009-01", "2019-12", 8
pick = d.loc[FROM:TO].dropna(subset=["b"]).nlargest(TOP, "b")
if len(pick):
    before = ((tri / tri.shift(LOOKBACK) - 1) * 100).reindex(pick.index)
    from_high = ((tri / tri.rolling(252, min_periods=252).max() - 1) * 100).reindex(
        pick.index
    )
    out = pd.DataFrame(
        {
            "买入面（%）": pick["b"] * 100,
            "打分": pick["s"],
            "买过的公司": pick["buy"],
            f"美股之前 {LOOKBACK} 天（%）": before,
            "美股离一年高点（%）": from_high,
        }
    ).sort_index()
    out.index = out.index.strftime("%Y-%m")
    E.table(
        out,
        digits={"打分": 2, "买过的公司": 0},
        caption=f"{FROM} 到 {TO} 买入面最高的 {len(pick)} 个月",
    )
    print("打分空着，是历史还不够长；股价列空着，是超过了价格截止日。")
else:
    print("这段时间里没有数据")
