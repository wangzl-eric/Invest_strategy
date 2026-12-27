# flake8: noqa: E402
"""IDEA-082 的动手版探索：在非农、通胀、议息公布日当天到期的期权跨式。只看卖出前一天就能看到的东西，不按公布日分组看盈亏。"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 公布数据那天到期的期权，是不是卖得特别贵？（IDEA-082）
#
# **这一本存的时候没有带结果：点一次“全部运行”就会填满。** 这说的是分隔线上面的探索部分（第一次运行要一两分钟）；下面的研究记录保留原来的输出。
#
# 跨式期权是同一行权价的一张认购加一张认沽。非农就业、通胀（CPI）、美联储议息这些公布日，事先就知道日期。
# 这张卡想在前一天卖出当天到期的标普期货期权跨式，赚“市场为那一下跳动多收的钱”。这里只看卖出那一刻能看到的价格。
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。
#
# ## 1. 参数（改完点“全部运行”）

# %%
END = "2025-09-30"  # 数据看到哪天，只能往前改
DAY = "2020-03-06"  # 第 2 节细看哪个公布日（取这天或之前最近的一个）
BASE_DAYS = 28  # “平常价格”取过去多少个日历天里的普通到期日
KINDS = ["NFP", "CPI", "FOMC"]  # 看哪几类公布日：非农、通胀、议息
HIGH_VOL = 0.25  # 前一天的 30 天隐含波动高于它算紧张
CHECK_START, CHECK_STOP = "2019-01-01", "2019-03-31"  # 第 8 节从原始结算价重算哪一段
START, STOP = "2022-01-01", "2022-12-31"  # 最后一节放大看哪一段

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
from core.paths import shared_root
from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

sys.path.insert(0, str(HERE))
import event_straddles as S  # isort: skip

END = min(pd.Timestamp(END), pd.Timestamp("2025-09-30"))
PUBLIC = os.environ.get("EDA_WALKTHROUGH_PUBLIC") == "1"


def draw(show, *a, **k):
    """交易所数据的结果不放进存下来的副本；自己运行时照常显示。"""
    if not PUBLIC:
        show(*a, **k)


E.names({"event": "公布日", "ordinary": "普通到期日", "es": "标普期货", "iv30": "30 天隐含波动"})
ENTRY = [
    "t",
    "t_prev",
    "parents_expiring",
    "parent",
    "status",
    "K",
    "F_prev",
    "T_days",
    "iv",
    "implied_move_bp",
    "cost1_bp",
    "event_type",
    "is_event",
]  # 只读卖出时能看到的列
places = [
    HERE / "data" / "event_straddles.csv",
    shared_root() / HERE.relative_to(ROOT) / "data" / "event_straddles.csv",
]
saved = next((path for path in places if path.exists()), None)
if saved is None:
    print("没有找到研究存下的表，从原始数据重建，要很久。")
    table = S.build()[ENTRY]
else:
    table = pd.read_csv(saved, usecols=ENTRY, keep_default_na=False, na_values=[""])
table = table[table.status == "ok"].copy()
table["event_type"] = table.event_type.fillna("")
for col in ("t", "t_prev"):
    table[col] = pd.to_datetime(table[col])
table = table[table.t <= END].sort_values("t").reset_index(drop=True)
plain = table[table.is_event == 0].set_index("t_prev").iv.sort_index()
table["baseline"] = [
    plain.loc[d - pd.Timedelta(days=BASE_DAYS) : d - pd.Timedelta(days=1)].median()
    for d in table.t_prev
]
table["premium"] = 100 * (table.iv - table.baseline)
chosen = table.event_type.str.split("+").apply(
    lambda kinds: any(k in KINDS for k in kinds)
)
events, ordinary = table[(table.is_event == 1) & chosen], table[table.is_event == 0]
curve = read_features("iv_cm")
curve["reference_date"] = pd.to_datetime(curve.reference_date)
curve = (
    curve.sort_values(["reference_date", "date"])
    .drop_duplicates("reference_date", keep="last")
    .set_index("reference_date")
    .loc[:END]
)
es = continuous_returns(continuous("ES", "2010-06-01", END))
es.index = pd.DatetimeIndex(es.index)

# %% [markdown]
# ## 2. 这是什么东西：一个公布日的前一天
#
# **怎么看**：图是公布日前一天、当天到期的期权在各个行权价上的价格：认购、认沽和两者之和。虚线是离期货价最近的行权价。
# 打印的几行是手工演算：两张价格加起来除以期货价，就是“市场认为这一下大概要动多少”。
# **说明什么**：只剩一天寿命的期权几乎没有别的价值，价格基本就是对那一下跳动的报价。

# %%
one = (
    events[events.t <= pd.Timestamp(DAY)].iloc[-1]
    if (events.t <= pd.Timestamp(DAY)).any()
    else events.iloc[0]
)
raw = lake.get_option_chain(one.parent, one.t_prev, one.t_prev, columns=S.COLS)
raw = raw[
    pd.to_datetime(raw.expiration, utc=True).dt.tz_localize(None).dt.normalize()
    == one.t
]
quote = raw.pivot_table(index="strike", columns="option_type", values="settle").dropna()
near = quote[(quote.index / one.F_prev - 1).map(abs) <= 0.04]
fig = go.Figure()
for y, name, color in (
    (near.C, "认购", E.SLOTS[4]),
    (near.P, "认沽", E.SLOTS[5]),
    (near.sum(axis=1), "两者之和", E.SLOTS[0]),
):
    fig.add_scatter(x=near.index, y=y, name=name, line=dict(width=2, color=color))
fig.add_vline(x=one.K, line_color=E.INK, line_dash="dot")
fig.update_layout(
    title=f"{one.t_prev.date()} 收盘：{one.t.date()}（{one.event_type}）到期的期权",
    xaxis_title="行权价",
    yaxis_title="指数点",
    template="plotly_white",
    height=360,
)
draw(fig.show)
call, put = quote.loc[one.K, "C"], quote.loc[one.K, "P"]
draw(
    print,
    f"期货 {one.F_prev:,.1f}，行权价 {one.K:,.0f}：认购 {call:.2f} + 认沽 {put:.2f} = {call + put:.2f} 点"
    f"\n除以期货价：这一下“值” {(call + put) / one.F_prev:.2%}；折成年化隐含波动 {one.iv:.1%}"
    f"\n过去 {BASE_DAYS} 天里普通到期日的隐含波动中位数 {one.baseline:.1%}，公布日多收 {one.premium:+.1f} 个百分点",
)

# %% [markdown]
# ## 3. 价格本身：标普期货，和每个到期日“值多少”
#
# **怎么看**：上图是标普期货（起点为 1）。下图每个点是一个到期日，纵轴是前一天跨式的价格占期货价的百分之几。橙色底下看蓝色：蓝色是公布日。
# **说明什么**：两种日子都跟着大环境涨落；同一时期里公布日常常偏高一些，但两团点分得并不开。

# %%
level = (1 + es).cumprod()
fig = make_subplots(
    2,
    1,
    shared_xaxes=True,
    vertical_spacing=0.08,
    subplot_titles=["标普期货", "卖出前一天的跨式价格（%）"],
)
fig.add_scatter(
    x=level.index,
    y=level,
    line=dict(width=1, color=E.SLOTS[2]),
    name="标普期货",
    row=1,
    col=1,
)
for part, name, color in ((ordinary, "普通到期日", E.SLOTS[1]), (events, "公布日", E.SLOTS[0])):
    fig.add_scatter(
        x=part.t,
        y=part.implied_move_bp / 100,
        mode="markers",
        marker=dict(size=4, color=color),
        name=name,
        row=2,
        col=1,
    )
fig.update_layout(template="plotly_white", height=560, title="价格和“定价的跳动”")
draw(fig.show)

# %% [markdown]
# ## 4. 分布：标普的单日涨跌，和公布日多收的钱
#
# **怎么看**：第一张是标普期货每天涨跌（所有交易日，不分组）；第二张是公布日比平常多收的隐含波动。纵轴是对数，黑线是同样均值和波动的正态分布。
# **说明什么**：单日涨跌的两头比钟形曲线肥得多，这正是卖期权怕的东西；多收的钱大多在零以上，右边拖得长。

# %%
for x, title, unit, color in (
    (100 * es.dropna(), "标普期货单日涨跌", "%", E.SLOTS[2]),
    (events.premium.dropna(), "公布日多收的隐含波动", "百分点", E.SLOTS[0]),
):
    width = x.std() / 4
    grid = np.arange(x.min(), x.max(), width / 2)
    bell = (
        len(x)
        * width
        / (x.std() * np.sqrt(2 * np.pi))
        * np.exp(-0.5 * ((grid - x.mean()) / x.std()) ** 2)
    )
    fig = go.Figure(
        [
            go.Histogram(x=x, xbins=dict(size=width), name="实际次数", marker_color=color),
            go.Scatter(x=grid, y=bell, name="正态分布", line=dict(color=E.INK)),
        ]
    )
    fig.update_layout(
        title=f"{title}：偏度 {x.skew():.2f}",
        xaxis_title=unit,
        yaxis=dict(type="log", title="次数", range=[-0.3, np.log10(len(x) / 3)]),
        template="plotly_white",
        height=340,
    )
    draw(fig.show)
ends = pd.concat([es.nsmallest(5), es.nlargest(5)])
draw(
    E.table,
    pd.DataFrame(
        {"标普期货当天 %": 100 * ends.values}, index=[str(d.date()) for d in ends.index]
    ),
    2,
    "跌得最狠和涨得最猛的五天",
)

# %% [markdown]
# ## 5. 股市回撤时，期权变贵了多少
#
# **怎么看**：上图是标普期货从高点回落多少，下图是逐日的 30 天隐含波动。表按卖出前一天的回撤深浅，看公布日的报价。
# **说明什么**：回撤深的时候，定价的跳动大得多；报价大说明市场也预期动得大，收得多不等于赚得多。

# %%
fall = 100 * (level / level.cummax() - 1)
fig = make_subplots(
    2,
    1,
    shared_xaxes=True,
    vertical_spacing=0.08,
    subplot_titles=["标普期货回撤 %", "30 天隐含波动 %"],
)
fig.add_scatter(
    x=fall.index, y=fall, line=dict(width=1, color=E.SLOTS[2]), row=1, col=1
)
fig.add_scatter(
    x=curve.index,
    y=100 * curve.atm_iv_30,
    line=dict(width=1, color=E.SLOTS[3]),
    row=2,
    col=1,
)
fig.update_layout(
    template="plotly_white", height=440, showlegend=False, title="回撤和隐含波动"
)
draw(fig.show)
deep = pd.cut(
    fall.reindex(events.t_prev).values,
    [-100, -15, -8, -3, 0.001],
    labels=["回撤超过 15%", "8% 到 15%", "3% 到 8%", "3% 以内"],
)
grouped = events.groupby(deep, observed=False)
draw(
    E.table,
    pd.DataFrame(
        {
            "公布日个数": grouped.size(),
            "定价的跳动 %": grouped.implied_move_bp.mean() / 100,
            "多收的百分点": grouped.premium.mean(),
        }
    ),
    2,
)

# %% [markdown]
# ## 6. 不同环境（都是卖出前就知道的事）
#
# **怎么看**：按组看公布日的平均报价。衰退按 NBER（事后认定），通胀用卖出时已经公布的上个月同比，紧张按前一天的一个月期隐含波动。
# **说明什么**：紧张的时候，报价的跳动明显更大。衰退里的公布日很少，那一行不能当规律。

# %%
months = pd.PeriodIndex(events.t, freq="M")
cpi = (
    E.monthly(E.fred("CPIAUCSL", start="2009-01-01", end=str(END.date())))
    .pct_change(12)
    .shift(1)
    .reindex(months)
)
cpi = pd.Series(cpi.values, index=events.index)
rec = pd.Series(
    X.recession_months(X.nber_cycles(), months).values == 1, index=events.index
)
iv30 = pd.Series(curve.atm_iv_30.reindex(events.t_prev).values, index=events.index)
groups = {
    "衰退": rec,
    "非衰退": ~rec,
    "通胀高于 4%": cpi > 0.04,
    "通胀 4% 以内": cpi <= 0.04,
    "紧张": iv30 > HIGH_VOL,
    "平静": iv30 <= HIGH_VOL,
}
by = pd.DataFrame(
    {
        k: {
            "个数": int(v.sum()),
            "定价的跳动 %": events.implied_move_bp[v].mean() / 100,
            "多收的百分点": events.premium[v].mean(),
            "中位数": events.premium[v].median(),
        }
        for k, v in groups.items()
    }
).T.astype({"个数": int})
draw(E.table, by, 2)

# %% [markdown]
# ## 7. 这张卡的信号多年来的样子
#
# **怎么看**：柱子是每年公布日平均多收多少隐含波动，三类公布日各一种颜色。改 `BASE_DAYS` 看看结论动不动。
# **说明什么**：后几年多收得不比早年少；早年个别类别有过负的年份。

# %%
fig = go.Figure()
for kind, color in zip(KINDS, (E.SLOTS[0], E.SLOTS[4], E.SLOTS[5])):
    part = events[events.event_type.str.contains(kind)]
    yearly = part.groupby(part.t.dt.year).premium.mean()
    fig.add_bar(x=yearly.index, y=yearly, name=kind, marker_color=color)
fig.update_layout(
    title="每年公布日多收的隐含波动", yaxis_title="百分点", template="plotly_white", height=360
)
draw(fig.show)

# %% [markdown]
# ## 8. 重算记录里的几项
#
# **怎么看**：前三行用研究的逐日表重算：公布日多收多少、两种日子定价的跳动、成本占跳动的多少。第四行看 30 天隐含波动在当天怎么变（这是同一天的事）。
# 最后几行从原始结算价把一小段时间重新算一遍，和研究的表对一下。**说明什么**：公布日确实卖得贵，过后隐含波动回落一点。

# %%
premium = events.premium.dropna()
draw(
    print,
    f"公布日多收：平均 {premium.mean():+.1f}，中位数 {premium.median():+.1f} 个百分点，高于零的占 {(premium > 0).mean():.0%}（共 {len(premium)} 个）",
)
draw(
    print,
    f"定价的跳动：公布日 {events.implied_move_bp.mean() / 100:.2f}%，普通到期日 {ordinary.implied_move_bp.mean() / 100:.2f}%",
)
draw(
    print,
    f"一倍成本占公布日定价跳动的比例（逐日算再平均）{(events.cost1_bp / events.implied_move_bp).mean():.1%}",
)
crush = {
    name: pd.Series(
        curve.atm_iv_30.reindex(part.t).values
        - curve.atm_iv_30.reindex(part.t_prev).values
    ).dropna()
    for name, part in (("公布日", events), ("普通到期日", ordinary))
}
draw(
    print,
    "30 天隐含波动当天变化（百分点）："
    + "，".join(
        f"{k} {100 * v.mean():+.2f}（下降的占 {(v < 0).mean():.0%}）"
        for k, v in crush.items()
    ),
)
futures = lake.get_futures_chain(
    ["ES"], "2010-06-01", END, columns=["instrument_id", "settle"]
)
rates = S.fred_rate("DFF", start="2010-05-01")
window = table[
    (table.t >= pd.Timestamp(CHECK_START))
    & (table.t <= min(pd.Timestamp(CHECK_STOP), END))
]
redo = [
    S.one_day(row.t, row.t_prev, row.parents_expiring.split(","), futures, rates)
    for row in window.itertuples()
]
redo = pd.DataFrame(
    [{k: r.get(k) for k in ("iv", "implied_move_bp")} for r in redo], index=window.index
)
if len(window):
    draw(
        print,
        f"从原始数据重算 {len(window)} 个到期日：和研究的表相差最大 {100 * (redo.iv - window.iv).abs().max():.4f} 个百分点（隐含波动），{(redo.implied_move_bp - window.implied_move_bp).abs().max():.4f} 个基点（定价跳动）",
    )

# %% [markdown]
# ## 9. 自己试
#
# 改第一格的 `START`、`STOP`。**怎么看**：每根柱子是一个到期日定价的跳动，蓝色是公布日。**说明什么**：公布日的柱子常常从周围冒出来。

# %%
start = min(pd.Timestamp(START), END - pd.Timedelta(days=60))
stop = max(min(pd.Timestamp(STOP), END), start + pd.Timedelta(days=40))
fig = go.Figure()
for part, name, color in ((ordinary, "普通到期日", E.SLOTS[1]), (events, "公布日", E.SLOTS[0])):
    cut = part[(part.t >= start) & (part.t <= stop)]
    fig.add_bar(
        x=cut.t,
        y=cut.implied_move_bp / 100,
        name=name,
        marker_color=color,
        width=86400000 * 0.9,
    )
fig.update_layout(
    title="逐个到期日定价的跳动",
    yaxis_title="期货价的 %",
    barmode="overlay",
    template="plotly_white",
    height=360,
)
draw(fig.show)
