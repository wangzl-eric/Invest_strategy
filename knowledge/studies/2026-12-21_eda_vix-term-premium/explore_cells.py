# flake8: noqa: E402
"""IDEA-108 的动手版探索：做空 VIX 期货赚的是什么、亏起来什么样。只做描述，不看信号之后的收益。"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 做空 VIX 期货，赚的钱是不是只是股票风险？（IDEA-108）
#
# **这一本存的时候没有带结果：点一次“全部运行”就会填满。**
#
# VIX 是标普期权价格里反推出的“未来一个月预期波动”。VIX 期货是对它将来数值的合约。问题一句话：
# 一直做空约一个月后到期的 VIX 期货，赚的是不是超过了“买同样股市风险的标普期货”？
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。
#
# ## 1. 参数（改完点“全部运行”）

# %%
END = "2025-09-30"  # 数据最后一天，只能往前改
K_DAYS = 30  # 做空多少天后到期的期货（两个月份按天数配比）
WEIGHT = 0.10  # 做空名义金额占账户的比例
TARGET_VOL = 0.10  # 比较时把两条收益都缩放到这个年化波动
CALM_DAY, STRESS_DAY = "2017-11-01", "2020-03-16"  # 看哪两天的期货曲线
DAY = "2021-06-15"  # 手工演算哪一天
HIGH_VIX, LOW_VIX = 25, 15  # 一个月的 VIX 均值高于、低于多少算动荡、平静
START, STOP = "2018-01-02", "2018-03-29"  # 最后一节放大看哪一段

# %%
import sys

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from alpha_research.quant_data.research import VX_RANKS_FROM
from alpha_research.quant_data.vix_term import cfe_sessions, monthly_settles
from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

sys.path.insert(0, str(HERE))
import checks  # isort: skip
import vxdata  # isort: skip

END = min(pd.Timestamp(END), pd.Timestamp("2025-09-30"))
E.names(
    {"short": "做空 VIX 期货", "es": "标普期货", "cm30": "30 天期货价格", "basis": "期货比 VIX 高多少"}
)
vx = vxdata.load_vx_monthly(END)
sessions = cfe_sessions(VX_RANKS_FROM, END)
d = vxdata.cm30(vx, sessions)
leg = d if K_DAYS == 30 else vxdata.cm_k(vx, sessions, K_DAYS)
es = vxdata.es_returns("2011-06-01", END).es_ret
nxt = sessions.searchsorted(es.index)  # 期货交易所休市日的标普收益，并到下一个交易日
es = (1 + es[nxt < len(sessions)]).groupby(sessions[nxt[nxt < len(sessions)]]).prod(
    min_count=1
) - 1
d["short"], d["es"] = leg.short_ret - leg.vx_cost.fillna(0), es
d["vix"] = vxdata.vix_close(END).reindex(d.index)
d["basis"] = d.cm30 / d.vix - 1
r = d[["short", "es"]].dropna()

# %% [markdown]
# ## 2. 这是什么东西：期货曲线
#
# **怎么看**：横轴是离到期还有几天，纵轴是期货价格；最左边的菱形是当天的 VIX 本身。一条是平静的日子，一条是慌乱的日子。
# **说明什么**：平静时越远越贵（叫升水），做空的人拿着合约等它一天天往下滑；慌乱时曲线倒过来，做空的人亏在这里。


# %%
def on_or_before(day):
    day = min(pd.Timestamp(day), END)
    return d.index[max(d.index.searchsorted(day, side="right") - 1, 0)]


settle = monthly_settles(vx, sessions)
fig = go.Figure()
for day, color, label in ((CALM_DAY, E.SLOTS[6], "平静"), (STRESS_DAY, E.SLOTS[7], "慌乱")):
    at = on_or_before(day)
    curve = settle.loc[at].dropna()
    days = (curve.index - at).days
    curve, days = curve[days > 0], days[days > 0]
    fig.add_scatter(
        x=days,
        y=curve.values,
        name=f"{label} {at.date()}",
        line=dict(width=2, color=color),
    )
    fig.add_scatter(
        x=[0],
        y=[d.vix[at]],
        mode="markers",
        marker=dict(symbol="diamond", size=11, color=color),
        showlegend=False,
    )
fig.update_layout(
    title="同一个市场，两种形状",
    xaxis_title="离到期的天数",
    yaxis_title="期货价格（点）",
    template="plotly_white",
    height=360,
)
fig.show()

# %% [markdown]
# ## 3. 价格本身，以及和股票比
#
# **怎么看**：第一张是固定剩余期限的期货价格。第二张把“做空它”和“买标普期货”都缩放到同样的波动，从一开始记净值。缩放用了整段数据，只为了画图好比。
# 夏普比率是每承担一份波动换到的收益，越高越好；最大回撤是从高点最多跌掉多少。**说明什么**：波动拉平之后，做空 VIX 没有比股票更划算，股市最差的月份里也一起挨打。

# %%
E.lines(d[["cm30"]], "30 天期 VIX 期货价格", "点")
scaled = r * (TARGET_VOL / (r.std() * np.sqrt(252)))
value = (1 + scaled).cumprod()
E.lines(value, "同样波动下的净值", "起点为 1")
month = scaled.groupby(scaled.index.to_period("M")).sum()
bad = month.es <= month.es.quantile(0.10)
stats = pd.DataFrame(
    {
        "夏普比率": scaled.mean() / scaled.std() * np.sqrt(252),
        "最大回撤 %": 100 * (value / value.cummax() - 1).min(),
        "股市最差十分之一月份的平均 %": 100 * month[bad].mean(),
        "其余月份的平均 %": 100 * month[~bad].mean(),
    }
)
E.table(stats, 2)

# %% [markdown]
# ## 4. 分布：尾巴有多肥
#
# **怎么看**：横轴是某天涨跌等于几个标准差（平常一天波动的大小），纵轴是天数，对数刻度，黑线是钟形曲线应有的天数。偏度为负表示大亏比大赚更狠。超出横轴的日子记在最边上一格。
# **说明什么**：做空 VIX 的左边拖着很长的尾巴，是“天天赚一点，偶尔亏很多”。

# %%
E.histograms(r, "每天收益的分布")
tails = pd.DataFrame(
    {
        "偏度": r.skew(),
        "最差一天 %": 100 * r.min(),
        "哪天最差": r.idxmin(),
        "最好一天 %": 100 * r.max(),
        "哪天最好": r.idxmax(),
    }
)
E.table(tails, 2)

# %% [markdown]
# ## 5. 什么时候一起跌
#
# **怎么看**：纵轴是离此前最高点跌了多少。下表是做空最惨的十天，旁边是同一天标普期货的涨跌。
# **说明什么**：最惨的日子几乎都是股市下跌的日子，保护不了股票，反而叠加。

# %%
E.lines(100 * (value / value.cummax() - 1), "同样波动下的回撤", "%")
worst = (100 * r.loc[r.short.nsmallest(10).index]).rename(
    columns={"short": "做空当天 %", "es": "标普当天 %"}
)
worst.index = worst.index.astype(str)
E.table(worst, 1)
print(f"两者同一天的相关系数 {r.corr().iloc[0, 1]:.2f}（零是无关，一是完全同步）")

# %% [markdown]
# ## 6. 不同环境（都是同一个月里的事）
#
# **怎么看**：每行是一类月份，数字是这类月份里两条收益的月平均和中位数（没有缩放，按名义金额算）。
# 衰退按 NBER，通胀按 CPI 同比，动荡、平静按当月 VIX 均值。**说明什么**：做空在动荡月里平均亏、在平静月里赚。这是事后分组，说的是“这种月份长什么样”，不能拿来预测；衰退只有两个月，那一行不能当规律。

# %%
m = r.groupby(r.index.to_period("M")).sum()
cpi = (
    E.monthly(E.fred("CPIAUCSL", start="2011-01-01", end=END))
    .pct_change(12)
    .reindex(m.index)
)
vol = d.vix.groupby(d.index.to_period("M")).mean().reindex(m.index)
rec = X.recession_months(X.nber_cycles(), m.index) == 1
groups = {
    "衰退月": rec,
    "非衰退月": ~rec,
    "通胀高于 4%": cpi > 0.04,
    "通胀 4% 以内": cpi <= 0.04,
    "动荡月": vol > HIGH_VIX,
    "中间": (vol <= HIGH_VIX) & (vol >= LOW_VIX),
    "平静月": vol < LOW_VIX,
}
by = pd.DataFrame(
    {
        k: {
            "月数": int(v.sum()),
            "做空平均 %": 100 * m.short[v].mean(),
            "做空中位数 %": 100 * m.short[v].median(),
            "标普平均 %": 100 * m.es[v].mean(),
        }
        for k, v in groups.items()
    }
).T.astype({"月数": int})
E.table(by, 1)

# %% [markdown]
# ## 7. 这张卡的信号：期货比 VIX 高多少
#
# **怎么看**：每点是一个月里“期货价除以 VIX 减一”的平均。零以上是升水，零以下是曲线倒挂。
# 下面是手工演算某一天：两个月份的价格按离到期天数加权成“固定 30 天”的价格，再和当天 VIX 相除。**说明什么**：大多数时间是升水，倒挂成串出现在慌乱时期。

# %%
basis = 100 * d.basis.groupby(d.index.to_period("M")).mean()
E.lines(basis.to_timestamp().rename("basis").to_frame(), "升水的月平均", "%", digits=1)
at = on_or_before(DAY)
x = d.loc[at]
print(
    f"{at.date()}：近月还有 {x.T1:.0f} 天、价格 {x.f1:.2f}，次月还有 {x.T2:.0f} 天、价格 {x.f2:.2f}"
    f"\n近月权重 = ({x.T2:.0f} - 30) / ({x.T2:.0f} - {x.T1:.0f}) = {x.w1:.2f}"
    f"\n30 天价格 = {x.w1:.2f} × {x.f1:.2f} + {1 - x.w1:.2f} × {x.f2:.2f} = {x.cm30:.2f}"
    f"\nVIX = {x.vix:.2f}，升水 = {x.cm30:.2f} / {x.vix:.2f} - 1 = {x.basis:+.1%}"
)

# %% [markdown]
# ## 8. 重算两项：升水常见吗、是不是近端最陡
#
# **怎么看**：第一张图每根柱是一年里升水的交易日占比。第二张表按离到期天数分档，算期货比 VIX 高多少。
# **说明什么**：升水是常态；越远越贵，但每多一天加价的速度在变慢，所以最陡的是近端。

# %%
share = (d.basis.dropna() > 0).groupby(d.basis.dropna().index.year).mean()
train = d.basis.loc[:"2021-12-31"].dropna()
fig = go.Figure(go.Bar(x=share.index, y=100 * share, marker_color=E.SLOTS[3]))
fig.update_layout(
    title=f"到 {train.index[-1]:%Y-%m} 为止，升水的日子占 {(train > 0).mean():.0%}",
    yaxis_title="占当年交易日 %",
    template="plotly_white",
    height=300,
)
fig.show()
long = settle.stack().rename("settle").reset_index()
long.columns = ["date", "expiry", "settle"]
long["T"] = (long.expiry - long.date).dt.days
long = long[long["T"] > 0].join(d[["vix", "basis"]], on="date").dropna()
long["档"] = pd.cut(
    long["T"],
    [0, 15, 30, 60, 90, 10_000],
    right=False,
    labels=["0-15 天", "15-30 天", "30-60 天", "60-90 天", "90 天以上"],
)
long["高出"] = 100 * (long.settle / long.vix - 1)
shape = (
    long.groupby(["档", np.where(long.basis > 0, "升水日", "倒挂日")], observed=False)["高出"]
    .mean()
    .unstack()
)
E.table(shape, 1, "期货比 VIX 高出的百分比（平均）")

# %% [markdown]
# ## 9. 重算一项：按这个仓位，几次大冲击亏多少
#
# **怎么看**：账户里按 `WEIGHT` 做空，每天调回同样比例。“期末”是整段结束时的盈亏，“最深”是中途最多亏到哪里。
# **说明什么**：看最深一列有没有超过一成的回撤线；超过了，仓位就得更小，收益也跟着缩水。

# %%
rows = {}
for key, (a, b) in checks.EPISODES.items():
    part = d.short.loc[a:b]
    if len(part):
        path = checks.book_path(part, WEIGHT)
        rows[f"{a} 到 {b}"] = {
            "期末 %": 100 * (path.iloc[-1] - 1),
            "最深 %": 100 * (path.min() - 1),
            "最差一天 %": 100 * WEIGHT * part.min(),
            "哪天": part.idxmin(),
        }
E.table(pd.DataFrame(rows).T, 1)

# %% [markdown]
# ## 10. 自己试
#
# 改第一格的 `START`、`STOP`、`WEIGHT`、`K_DAYS`，再全部运行。**怎么看**：上图是期货价格，下图是账户里这条仓位的净值。**说明什么**：价格跳一下，账户就掉一截，之后要很多个平静月份才补得回来。

# %%
part = d.loc[START : min(pd.Timestamp(STOP), END)]
fig = make_subplots(
    2,
    1,
    shared_xaxes=True,
    vertical_spacing=0.06,
    subplot_titles=["30 天期货价格（点）", "账户净值（起点为 1）"],
)
fig.add_scatter(
    x=part.index, y=part.cm30, line=dict(width=2, color=E.SLOTS[2]), row=1, col=1
)
fig.add_scatter(
    x=part.index,
    y=checks.book_path(part.short, WEIGHT),
    line=dict(width=2, color=E.SLOTS[0]),
    row=2,
    col=1,
)
fig.update_layout(title="放大看一段", template="plotly_white", height=460, showlegend=False)
fig.show()
