# flake8: noqa: E402
"""IDEA-081 的动手版探索：卖本月跨式、买下月跨式的日历价差。只看开仓那天能看到的东西，不算这笔交易的盈亏。"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 卖“这个月”的波动、买“下个月”的波动，卖贵买便宜了吗？（IDEA-081）
#
# **这一本存的时候没有带结果：点一次“全部运行”就会填满。** 这说的是分隔线上面的探索部分（第一次运行要一分钟左右）；下面的研究记录保留原来的输出。
#
# 跨式期权是同一行权价的一张认购加一张认沽。日历价差是卖出本月到期的跨式，同时买进下月到期的跨式，买多少张由 vega 决定
# （vega 是波动变化一个百分点时期权价格变多少），让“整体波动涨跌”大致抵消。
# 这笔交易的盈亏研究里从来没有读过（那一次计次的检验还没有用掉），所以这里也不算盈亏。之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。
#
# ## 1. 参数（改完点“全部运行”）

# %%
END = "2025-09"  # 最后一个月，只能往前改
MONTH = "2020-03"  # 第 2 节细看哪个月的开仓日（2010-07 起）
RV_DAYS = 21  # 实际波动用过去多少个交易日
TICK = 0.25  # 每张期权每次交易的成本（指数点）
HIGH = 0.20  # 本月隐含波动高于它算紧张月
START, STOP = "2018-01-01", "2018-03-31"  # 最后一节逐日放大看哪一段

# %%
import os
import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from alpha_research.quant_data import lake
from alpha_research.quant_data.futures.continuous import continuous
from alpha_research.quant_data.futures.returns import continuous_returns
from alpha_research.quant_data.options.features import read_features
from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

sys.path.insert(0, str(HERE))
import calendars as C  # isort: skip

END = min(pd.Period(END, "M"), pd.Period("2025-09", "M"))
LAST = min(END.end_time.normalize(), pd.Timestamp("2025-09-30"))
PUBLIC = os.environ.get("EDA_WALKTHROUGH_PUBLIC") == "1"


def draw(show, *a, **k):
    """交易所数据的结果不放进存下来的副本；自己运行时照常显示。"""
    if not PUBLIC:
        show(*a, **k)


E.names(
    {
        "front": "本月到期（卖）",
        "back": "下月到期（买）",
        "gap": "本月隐含减过去实际",
        "slope": "下月减本月",
        "es": "标普期货",
    }
)
futures = lake.get_futures_chain(
    ["ES"], "2010-05-20", LAST, columns=["instrument_id", "settle"]
)
sessions = pd.DatetimeIndex(
    sorted(
        pd.to_datetime(futures.loc[futures.settle.notna(), "reference_date"]).unique()
    )
)
rates = C.fred_rate("DFF", start="2010-05-01")
es = continuous_returns(continuous("ES", "2010-05-20", LAST))
es.index = pd.DatetimeIndex(es.index)
rv = es.rolling(RV_DAYS).std() * np.sqrt(252)

entry_days = pd.DatetimeIndex(
    pd.Series(sessions).groupby(sessions.to_period("M")).first()
)
years = {}


def read_year(parent, lo, hi, columns=None):
    """一年的期权结算价一次读完、只留每月第一个交易日，比每天单独读快得多。"""
    year = pd.Timestamp(lo).year
    if year not in years:
        raw = lake.get_option_chain(
            parent,
            f"{year}-01-01",
            min(pd.Timestamp(f"{year}-12-31"), LAST),
            columns=columns,
        )
        years[year] = raw[pd.to_datetime(raw.reference_date).isin(entry_days)]
    have = years[year]
    return have[
        pd.to_datetime(have.reference_date).between(pd.Timestamp(lo), pd.Timestamp(hi))
    ].copy()


C.straddles.lake = SimpleNamespace(
    get_option_chain=read_year, get_futures_chain=lake.get_futures_chain
)


def entry(month):
    """一个月开仓那天（当月第一个交易日）能看到的全部数字；只读这一天和它之前的数据。"""
    day = sessions[sessions.to_period("M") == month][:1]
    near, far = (
        C.straddles._month_chain(m, day, futures, rates) for m in (month, month + 1)
    )
    quotes = [
        d.pivot_table(index="strike", columns="option_type", values="settle")[
            ["C", "P"]
        ].dropna()
        for d in (near, far)
    ]
    both = quotes[0].index.intersection(quotes[1].index).to_numpy()
    forward = near.forward.median()
    strike = float(both[np.lexsort((both, np.abs(both - forward)))[0]])
    a, b = (C._leg_series(d, strike, day, futures) for d in (near, far))
    out = {"day": day[0], "strike": strike, "forward": forward}
    for name, leg in (("front", a), ("back", b)):
        iv = float(np.nanmean([leg["ivc"].iloc[0], leg["ivp"].iloc[0]]))
        out[f"price_{name}"] = float(leg["V"].iloc[0])
        out[f"iv_{name}"] = iv
        out[f"T_{name}"] = float(leg["T"].iloc[0])
        out[f"vega_{name}"] = 2 * float(
            C.black76_vega(
                leg["F"].iloc[0], strike, leg["T"].iloc[0], leg["r"].iloc[0], iv
            )
        )
    return out


months = pd.period_range("2010-07", END, freq="M")
table = pd.DataFrame([entry(m) for m in months], index=months)
table["k"] = table.vega_front / table.vega_back
before = [sessions[sessions < d][-1] for d in table.day]  # 开仓前一个交易日
table["rv"] = rv.reindex(before).values
table["gap"] = 100 * (table.iv_front - table.rv)
table["slope"] = 100 * (table.iv_back - table.iv_front)
stamps = table.index.to_timestamp()

# %% [markdown]
# ## 2. 这是什么东西：某个月开仓那天
#
# **怎么看**：打印的是手工演算：卖一张本月跨式收多少、买下月跨式付多少、按 vega 比例 $k$ 买几张。图是这两个月的期权在各个行权价上的隐含波动。
# **说明什么**：本月那条线比下月高还是低，决定了这笔交易是不是“卖贵买便宜”。

# %%
month = min(pd.Period(MONTH, "M"), END)
row = table.loc[month]
debit = row.k * row.price_back - row.price_front
draw(
    print,
    f"开仓日 {row.day.date()}：期货 {row.forward:,.1f}，行权价 {row.strike:,.0f}"
    f"\n卖 1 张本月跨式收 {row.price_front:.2f} 点（还有 {row.T_front * 365:.0f} 天到期，隐含波动 {row.iv_front:.1%}）"
    f"\n买 {row.k:.2f} 张下月跨式付 {row.k:.2f} × {row.price_back:.2f} = {row.k * row.price_back:.2f} 点（还有 {row.T_back * 365:.0f} 天，隐含波动 {row.iv_back:.1%}）"
    f"\n净付出 {debit:.2f} 点（名义金额的 {debit / row.forward:.2%}）；k = 本月 vega {row.vega_front:.0f} ÷ 下月 vega {row.vega_back:.0f}"
    f"\n期权交易成本 4 × (1 + k) × {TICK} = {4 * (1 + row.k) * TICK:.2f} 点（名义金额的 {4 * (1 + row.k) * TICK / row.forward:.2%}，对冲成本另算）",
)
day = pd.DatetimeIndex([row.day])
fig = go.Figure()
for name, m, color in (("front", month, E.SLOTS[0]), ("back", month + 1, E.SLOTS[1])):
    chain = C.straddles._month_chain(m, day, futures, rates)
    side = chain[
        ((chain.option_type == "P") == (chain.strike < chain.forward))
        & (chain.strike / row.forward - 1).abs().le(0.10)
    ].sort_values("strike")
    vol = C.implied_vol(
        side.settle.values,
        side.forward.values,
        side.strike.values,
        side["T"].values,
        side.rate.values,
        side.option_type.values,
    )
    fig.add_scatter(
        x=side.strike, y=100 * vol, name=E.name(name), line=dict(width=2, color=color)
    )
fig.add_vline(x=row.strike, line_color=E.INK, line_dash="dot")
fig.update_layout(
    title=f"{row.day.date()}：两个到期月的隐含波动（虚线是选中的行权价）",
    xaxis_title="行权价",
    yaxis_title="年化 %",
    template="plotly_white",
    height=360,
)
draw(fig.show)

# %% [markdown]
# ## 3. 价格本身：两份跨式值多少钱
#
# **怎么看**：每个月开仓日两份跨式的价格，占名义金额的百分之几。灰色竖条是衰退期。**说明什么**：两条线几乎同涨同落，下月的更贵，因为时间更长。

# %%
price = pd.DataFrame(
    {
        "front": 100 * table.price_front / table.forward,
        "back": 100 * table.price_back / table.forward,
    }
).set_axis(stamps)
draw(E.lines, price, "开仓日的跨式价格", "名义金额的 %", 320, 2)

# %% [markdown]
# ## 4. 分布：下月减本月
#
# **怎么看**：横轴是开仓日“下月隐含波动减本月”（百分点，正数表示曲线向上），纵轴是月数；黑线是同样均值和波动的正态分布。偏度为负表示倒挂得厉害的时候比正向得厉害的时候更极端。
# **说明什么**：大多数月份下月略高；少数月份本月猛地高出来。

# %%
x = table.slope.dropna()
width = 0.5
grid = np.arange(x.min() - width, x.max() + width, width / 2)
bell = (
    len(x)
    * width
    / (x.std() * np.sqrt(2 * np.pi))
    * np.exp(-0.5 * ((grid - x.mean()) / x.std()) ** 2)
)
fig = go.Figure(
    [
        go.Histogram(x=x, xbins=dict(size=width), name="实际月数", marker_color=E.SLOTS[3]),
        go.Scatter(x=grid, y=bell, name="正态分布", line=dict(color=E.INK)),
    ]
)
fig.update_layout(
    title=f"下月减本月：偏度 {x.skew():.2f}",
    xaxis_title="百分点",
    yaxis_title="月数",
    template="plotly_white",
    height=340,
)
draw(fig.show)
ends = pd.concat([x.nsmallest(5), x.nlargest(5)])
draw(
    E.table,
    pd.DataFrame(
        {
            "下月减本月": ends.values,
            "本月隐含 %": 100 * table.iv_front.reindex(ends.index).values,
        },
        index=[str(m) for m in ends.index],
    ),
    1,
    "倒挂最深和向上最陡的月份",
)

# %% [markdown]
# ## 5. 股市回撤时，曲线变成什么样
#
# **怎么看**：上图是标普期货从高点回落多少，下图是同一天的“90 天隐含减 30 天隐含”（研究现成的逐日曲线字段）。两图看同一天。
# 表按当天回撤深浅分组。**说明什么**：回撤越深，曲线越平、越容易倒挂；本月这条腿也正是在这种时候最贵。

# %%
curve = read_features("iv_cm")
curve = curve.set_index(pd.to_datetime(curve.reference_date)).sort_index().loc[:LAST]
level = (1 + es).cumprod()
fall = 100 * (level / level.cummax() - 1)
both = pd.DataFrame({"es": fall, "slope": 100 * curve.term_slope}).dropna()
fig = make_subplots(
    2,
    1,
    shared_xaxes=True,
    vertical_spacing=0.08,
    subplot_titles=["标普期货回撤 %", "90 天隐含减 30 天隐含（百分点）"],
)
fig.add_scatter(
    x=both.index, y=both.es, line=dict(width=1, color=E.SLOTS[4]), row=1, col=1
)
fig.add_scatter(
    x=both.index, y=both.slope, line=dict(width=1, color=E.SLOTS[3]), row=2, col=1
)
fig.add_hline(y=0, line_color=E.INK, row=2, col=1)
fig.update_layout(
    template="plotly_white", height=460, showlegend=False, title="回撤和曲线形状"
)
draw(fig.show)
bucket = pd.cut(
    both.es,
    [-100, -15, -8, -3, 0.001],
    labels=["回撤超过 15%", "8% 到 15%", "3% 到 8%", "3% 以内"],
)
grouped = both.groupby(bucket, observed=False).slope
draw(
    E.table,
    pd.DataFrame(
        {
            "天数": grouped.size(),
            "曲线平均（百分点）": grouped.mean(),
            "倒挂天数占比 %": grouped.apply(lambda s: 100 * (s < 0).mean()),
        }
    ),
    2,
)

# %% [markdown]
# ## 6. 不同环境（都是开仓时就知道或同一时期的事）
#
# **怎么看**：按月分组，看两个量的平均：本月隐含减过去实际、下月减本月。紧张月按开仓日本月隐含波动划。
# **说明什么**：紧张月里曲线倒挂，本月隐含低于刚刚发生的实际波动，可卖的溢价没有了。衰退只有两个月，那一行不能当规律。

# %%
cpi = (
    E.monthly(E.fred("CPIAUCSL", start="2009-01-01", end=str(LAST.date())))
    .pct_change(12)
    .shift(1)
    .reindex(table.index)
)  # 开仓时能看到的上一个月通胀
rec = pd.Series(
    X.recession_months(X.nber_cycles(), table.index).values == 1, index=table.index
)
groups = {
    "衰退月": rec,
    "非衰退月": ~rec,
    "通胀高于 4%": cpi > 0.04,
    "通胀 4% 以内": cpi <= 0.04,
    "紧张月": table.iv_front > HIGH,
    "平静月": table.iv_front <= HIGH,
}
by = pd.DataFrame(
    {
        k: {
            "月数": int(v.sum()),
            "隐含减实际": table.gap[v].mean(),
            "下月减本月": table.slope[v].mean(),
            "倒挂占比 %": 100 * (table.slope[v] < 0).mean(),
        }
        for k, v in groups.items()
    }
).T.astype({"月数": int})
draw(E.table, by, 2)

# %% [markdown]
# ## 7. 这张卡的信号多年来的样子
#
# **怎么看**：上面那条是本月隐含减过去实际（想卖的溢价），下面那条是下月减本月（买卖两边的价差）。第 2 节那个月的“隐含减实际”在图下手工演算。
# **说明什么**：想卖的溢价常常跌到零下，不是每个月都有得卖。

# %%
for code, title in (("gap", "开仓日：本月隐含减过去实际"), ("slope", "开仓日：下月减本月")):
    draw(E.lines, table[[code]].set_axis(stamps), title, "百分点", 260, 1)
draw(
    print,
    f"{row.day.date()}：本月隐含 {row.iv_front:.1%} - 过去 {RV_DAYS} 天实际 {row.rv:.1%} = {row.gap:+.1f} 个百分点；下月减本月 {row.slope:+.1f}",
)

# %% [markdown]
# ## 8. 重算记录里的几项
#
# **怎么看**：从原始结算价重新算的四个数。改 `RV_DAYS`、`END` 试试。这里的实际波动是从期货价格现算的，研究当时读的现成字段有已知错误，
# 所以“隐含减实际”会和下面记录里的略有出入。**说明什么**：曲线多数时候向上；想卖的溢价很薄。

# %%
draw(
    print,
    f"本月隐含高于过去实际的月份 {(table.gap > 0).mean():.0%}，平均 {table.gap.mean():+.1f}，中位数 {table.gap.median():+.1f} 个百分点",
)
draw(
    print,
    f"下月高于本月的月份 {(table.slope > 0).mean():.0%}；倒挂 {(table.slope < 0).sum()} 个月，共 {len(table)} 个月",
)
draw(print, f"k 的中位数 {table.k.median():.3f}（{table.k.min():.2f} 到 {table.k.max():.2f}）")
yearly = table.groupby(table.index.year)[["gap", "slope"]].mean()
fig = go.Figure(
    [
        go.Bar(x=yearly.index, y=yearly.gap, name="本月隐含减过去实际", marker_color=E.SLOTS[2]),
        go.Bar(x=yearly.index, y=yearly.slope, name="下月减本月", marker_color=E.SLOTS[3]),
    ]
)
fig.update_layout(title="每年的平均", yaxis_title="百分点", template="plotly_white", height=320)
draw(fig.show)

# %% [markdown]
# ## 9. 自己试
#
# 改第一格的 `START`、`STOP`，逐日看一段时间里曲线怎样翻过来。**怎么看**：两条线是 30 天和 90 天的隐含波动；短的冲到长的上面就是倒挂。
# **说明什么**：短的那条跳得快、跳得高。

# %%
start = min(pd.Timestamp(START), LAST - pd.Timedelta(days=60))
stop = max(min(pd.Timestamp(STOP), LAST), start + pd.Timedelta(days=40))
part = curve.loc[start:stop]
pair = pd.DataFrame(
    {"30 天隐含": 100 * part.atm_iv_30, "90 天隐含": 100 * (part.atm_iv_30 + part.term_slope)}
)
draw(E.lines, pair, "逐日的短期和长期隐含波动", "年化 %", 360, 1)
