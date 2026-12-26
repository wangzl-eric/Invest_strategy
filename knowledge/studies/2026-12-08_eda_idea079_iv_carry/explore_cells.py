# flake8: noqa: E402
"""IDEA-079 的动手版探索：每月卖一次跨式期权、每天对冲，赚多少、亏起来什么样。只做描述，不看信号之后的收益。"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 每个月卖一份标普期权跨式，能稳定收到钱吗？（IDEA-079）
#
# **这一本存的时候没有带结果：点一次“全部运行”就会填满。** 这说的是分隔线上面的探索部分（第一次运行要一分钟左右）；下面的研究记录保留原来的输出。
#
# 跨式期权是同一行权价的一张认购加一张认沽。卖出它，市场不动时赚权利金，大涨大跌都赔。
# 每天用期货把方向风险对冲掉后，剩下赚的就是“市场预期的波动比实际波动贵多少”。之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。
#
# 这项研究只读到 2021 年底的盈亏，之后的盈亏是留着没看的检验段，所以这里的盈亏也停在 2021 年底；波动本身可以看到 2025 年 9 月。
#
# ## 1. 参数（改完点“全部运行”）

# %%
PNL_END = "2021-12"  # 盈亏算到哪个月，只能往前改
END = "2025-09-30"  # 波动数据看到哪天，只能往前改
COST_X = 1.0  # 交易成本放大几倍（0 表示不算成本）
MONTH = "2020-03"  # 第 2 节细看哪个月（2010-08 起，不晚于 PNL_END）
DAY = "2020-02-28"  # 第 7 节手工演算哪一天
RV_DAYS = 21  # 实际波动用过去多少个交易日
TARGET_VOL = 0.10  # 比较时缩放到这个年化波动
STORM = 0.20  # 当月实际波动高于它算动荡月
START, STOP = "2018-01", "2020-12"  # 最后一节放大看哪一段

# %%
import os
import sys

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
import straddles as S  # isort: skip

PNL_END = min(pd.Period(PNL_END, "M"), pd.Period("2021-12", "M"))
END = min(pd.Timestamp(END), pd.Timestamp("2025-09-30"))
PUBLIC = os.environ.get("EDA_WALKTHROUGH_PUBLIC") == "1"


def draw(show, *a, **k):
    """交易所数据的结果不放进存下来的副本；自己运行时照常显示。"""
    if not PUBLIC:
        show(*a, **k)


E.names({"straddle": "卖跨式（已对冲）", "es": "标普期货", "iv": "期权隐含的波动", "rv": "过去实际的波动"})
table = S.build(S.FIRST_MONTH, PNL_END)
t = table[table.status == "ok"].set_index(
    pd.PeriodIndex(table[table.status == "ok"].month, freq="M")
)
pnl = (t.pi_gross_bp - COST_X * (t.pi_gross_bp - t.pi_net1_bp)) / 100  # 占名义金额的百分比
r = pd.DataFrame({"straddle": pnl, "es": t.es_ret_bp / 100}) / 100

# %% [markdown]
# ## 2. 这是什么东西：一个月里发生了什么
#
# **怎么看**：上图是认购、认沽的价格和两者之和；中图是标普期货；下图是这笔交易逐日累计的盈亏。月初卖出，月末前一天平仓。
# 打印的几行是手工演算。**说明什么**：市场大幅移动时，一条腿涨得比另一条腿跌得多，对冲也追不上，亏损就出来了。

# %%
month = min(pd.Period(MONTH, "M"), PNL_END)
row = t.loc[month]
days = S._sessions(str(month.start_time.date()), str(month.end_time.date()))
days = days[days <= pd.Timestamp(row.X)]
fut = lake.get_futures_chain(
    ["ES"],
    days[0] - pd.Timedelta(days=7),
    days[-1],
    columns=["instrument_id", "settle"],
)
chain = S._month_chain(
    month,
    days,
    fut,
    S.fred_rate("DFF", start=str((days[0] - pd.Timedelta(days=40)).date())),
)
legs = chain[chain.strike == row.K]
px = (
    legs.pivot_table(index="reference_date", columns="option_type", values="settle")
    .reindex(days)
    .ffill()
)
F = legs.groupby("reference_date").forward.last().reindex(days).ffill()
left = legs.groupby("reference_date")["T"].last().reindex(days).interpolate()
rate = legs.groupby("reference_date").rate.last().reindex(days).ffill()
hedge = 0.0
for kind in ("C", "P"):
    vol = pd.Series(
        S.implied_vol(px[kind].values, F.values, row.K, left.values, rate.values, kind),
        index=days,
    ).ffill()
    hedge = hedge + S.black76_delta(F.values, row.K, left.values, vol.values, kind)
hedge = pd.Series(np.nan_to_num(hedge), index=days)
step = -px.sum(axis=1).diff() + hedge.shift(1) * F.diff()
fig = make_subplots(
    3,
    1,
    shared_xaxes=True,
    vertical_spacing=0.07,
    subplot_titles=["期权价格（指数点）", "标普期货", "累计盈亏（指数点，未扣成本）"],
)
for y, name, color, at in (
    (px.C, "认购", E.SLOTS[4], 1),
    (px.P, "认沽", E.SLOTS[5], 1),
    (px.sum(axis=1), "两者之和", E.SLOTS[0], 1),
    (F, "期货", E.SLOTS[1], 2),
    (step.fillna(0).cumsum(), "累计盈亏", E.INK, 3),
):
    fig.add_scatter(
        x=days, y=y, name=name, line=dict(width=2, color=color), row=at, col=1
    )
fig.update_layout(title=f"{month}：行权价 {row.K:.0f}", template="plotly_white", height=560)
draw(fig.show)
draw(
    print,
    f"卖出日 {row.E}：期货 {row.F_E:,.1f}，离它最近的行权价 {row.K:,.0f}；认购 {px.C.iloc[0]:.2f} + 认沽 {px.P.iloc[0]:.2f}"
    f" = 收到 {row.premium_pts:.2f} 点（名义金额的 {row.premium_bp / 100:.2f}%）"
    f"\n首日要持有的对冲：{hedge.iloc[0]:+.2f} 张期货"
    f"\n整月毛盈亏 {row.pnl_pts:+.1f} 点，成本 {row.cost1_pts:.2f} 点，净 {row.pi_net1_bp / 100:+.2f}%",
)

# %% [markdown]
# ## 3. 价格本身：权利金有多贵
#
# **怎么看**：每点是一个月初卖出时收到的钱，占名义金额的百分之几。灰色竖条是衰退期。**说明什么**：权利金在慌乱时很贵，平静时很薄；贵不等于好卖。

# %%
premium = (t.premium_bp / 100).set_axis(t.index.to_timestamp())
draw(E.lines, premium.rename("straddle").to_frame(), "每月收到的权利金", "名义金额的 %", digits=2)

# %% [markdown]
# ## 4. 分布：尾巴有多肥
#
# **怎么看**：横轴是一个月的盈亏（名义金额的百分之几），纵轴是月数；黑线是同样均值和波动的正态分布（钟形曲线）应有的月数。偏度为负表示大亏比大赚狠。
# **说明什么**：多数月份小赚，左边有几根孤零零的柱子，那就是卖保险付赔款的月份。

# %%
x = pnl.dropna()
width = 0.25
grid = np.arange(x.min() - width, x.max() + width, width)
bell = (
    len(x)
    * width
    / (x.std() * np.sqrt(2 * np.pi))
    * np.exp(-0.5 * ((grid - x.mean()) / x.std()) ** 2)
)
fig = go.Figure(
    [
        go.Histogram(x=x, xbins=dict(size=width), name="实际月数", marker_color=E.SLOTS[0]),
        go.Scatter(x=grid, y=bell, name="正态分布", line=dict(color=E.INK)),
    ]
)
fig.update_layout(
    title=f"每月盈亏：偏度 {x.skew():.2f}",
    xaxis_title="名义金额的 %",
    yaxis_title="月数",
    template="plotly_white",
    height=340,
)
draw(fig.show)
ends = pd.concat([x.nsmallest(5), x.nlargest(5)])
draw(
    E.table,
    pd.DataFrame({"盈亏 %": ends, "同月标普 %": 100 * r.es.reindex(ends.index)}),
    2,
    "最差和最好的五个月",
)

# %% [markdown]
# ## 5. 什么时候一起跌
#
# **怎么看**：两条收益都缩放到同样的波动再比（缩放用了整段数据，只为画图好比）。上图是净值，下图是回撤。夏普比率是每份波动换到的收益。
# **说明什么**：卖跨式最大的几次亏损多数撞上股市下跌，回撤也比同样波动的股票深。

# %%
scaled = r * (TARGET_VOL / (r.std() * np.sqrt(12)))
value = (1 + scaled).cumprod().set_axis(r.index.to_timestamp())
draw(E.lines, value, "同样波动下的净值", "起点为 1")
draw(E.lines, 100 * (value / value.cummax().clip(lower=1) - 1), "同样波动下的回撤", "%", 300)
bad = r.es <= r.es.quantile(0.10)
stats = pd.DataFrame(
    {
        "夏普比率": scaled.mean() / scaled.std() * np.sqrt(12),
        "最大回撤 %": 100 * (value / value.cummax().clip(lower=1) - 1).min().values,
        "股市最差十分之一月份的平均 %": 100 * scaled[bad].mean(),
        "其余月份的平均 %": 100 * scaled[~bad].mean(),
    }
)
draw(E.table, stats, 2)

# %% [markdown]
# ## 6. 不同环境（都是同一个月里的事）
#
# **怎么看**：按这个月本身的情况分组，看这个月赚亏多少（百分之几）。动荡、平静按这个月里标普期货实际波动的大小。
# **说明什么**：实际波动大的月份正是赔钱的月份；这是事后分组，开仓时并不知道这个月会不会动荡。

# %%
es = continuous_returns(continuous("ES", "2010-06-01", END))
es.index = pd.DatetimeIndex(es.index)
realised = (es.groupby(es.index.to_period("M")).std() * np.sqrt(252)).reindex(t.index)
cpi = (
    E.monthly(
        E.fred(
            "CPIAUCSL",
            start="2009-01-01",
            end=str(min(PNL_END.end_time, END).date()),
        )
    )
    .pct_change(12)
    .reindex(t.index)
)
rec = X.recession_months(X.nber_cycles(), t.index) == 1
groups = {
    "衰退月": rec,
    "非衰退月": ~rec,
    "通胀高于 4%": cpi > 0.04,
    "通胀 4% 以内": cpi <= 0.04,
    "动荡月": realised > STORM,
    "平静月": realised <= STORM,
}
by = pd.DataFrame(
    {
        k: {
            "月数": int(v.sum()),
            "平均 %": pnl[v].mean(),
            "中位数 %": pnl[v].median(),
            "赚钱的月份占比 %": 100 * (pnl[v] > 0).mean(),
        }
        for k, v in groups.items()
    }
).T.astype({"月数": int})
draw(E.table, by, 2)

# %% [markdown]
# ## 7. 这张卡的信号：隐含波动比实际波动贵多少
#
# **怎么看**：隐含波动是期权价格反推出的预期波动；实际波动是过去一段日子标普期货真的波动了多少（都折成一年）。下面是某一天的手工演算。
# **说明什么**：隐含多数时候略高于实际；市场刚大跌完，实际会反超隐含。

# %%
iv = read_features("iv_cm")
iv = iv.set_index(pd.to_datetime(iv.reference_date)).sort_index()
iv = iv[iv.index <= END]
rv = es.rolling(RV_DAYS).std() * np.sqrt(252)
vols = pd.DataFrame(
    {"iv": 100 * iv.atm_iv_30, "rv": 100 * rv.reindex(iv.index)}
).dropna()
draw(E.lines, vols, "隐含波动和实际波动", "年化 %", digits=1)
at = vols.index[max(vols.index.searchsorted(pd.Timestamp(DAY), side="right") - 1, 0)]
draw(
    print,
    f"{at.date()}：隐含 {vols.iv[at]:.1f}% - 过去 {RV_DAYS} 天实际 {vols.rv[at]:.1f}% = {vols.iv[at] - vols.rv[at]:+.1f} 个百分点",
)

# %% [markdown]
# ## 8. 重算两项：隐含常常高于实际吗、认沽是不是更贵
#
# **怎么看**：第一行算隐含高于实际的日子占多少、平均高多少；第二行算“认购减认沽”的波动差在零以下的日子占多少（零以下表示认沽更贵）。改 `RV_DAYS` 试试。
# 这里的实际波动是从期货价格重新算的，研究当时读的现成字段有已知错误，所以两边的数会略有出入。**说明什么**：认沽一直更贵；平值处隐含高于实际的幅度并不大。

# %%
gap = vols.iv - vols.rv
skew = iv.rr25_30.dropna()
draw(
    print,
    f"隐含高于实际的日子 {(gap > 0).mean():.0%}，平均高 {gap.mean():+.1f} 个百分点，中位数 {gap.median():+.1f}（共 {len(gap)} 天）",
)
draw(print, f"认沽比认购贵的日子 {(skew < 0).mean():.0%}，平均差 {100 * skew.mean():+.1f} 个百分点")
yearly = gap.groupby(gap.index.year).mean()
fig = go.Figure(go.Bar(x=yearly.index, y=yearly, marker_color=E.SLOTS[2]))
fig.update_layout(
    title="每年的平均差（隐含减实际）", yaxis_title="百分点", template="plotly_white", height=300
)
draw(fig.show)

# %% [markdown]
# ## 9. 自己试
#
# 改第一格的 `START`、`STOP`、`COST_X`，再全部运行。**怎么看**：每根柱是一个月的盈亏，旁边是同一个月标普期货的涨跌（两者单位都是百分之几，但尺子不同，看方向就好）。
# **说明什么**：找出亏得最深的柱子，对照那个月股市发生了什么。

# %%
part = slice(START, min(pd.Period(STOP, "M"), PNL_END))
fig = make_subplots(
    2,
    1,
    shared_xaxes=True,
    vertical_spacing=0.08,
    subplot_titles=["卖跨式当月盈亏 %", "标普期货当月涨跌 %"],
)
for at, (key, color) in enumerate((("straddle", E.SLOTS[0]), ("es", E.SLOTS[1])), 1):
    s = 100 * r[key].loc[part]
    fig.add_bar(x=s.index.to_timestamp(), y=s, marker_color=color, row=at, col=1)
fig.update_layout(title="逐月对照", template="plotly_white", height=460, showlegend=False)
draw(fig.show)
