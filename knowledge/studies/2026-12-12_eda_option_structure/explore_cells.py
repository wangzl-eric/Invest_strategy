# flake8: noqa: E402
"""IDEA-088 的动手版探索：期权链上的几个指标是什么样子、有没有走在大跌前面。只做描述，不看之后的收益。"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 期权市场会不会比股价和 VIX 先动？（IDEA-088）
#
# **这一本存的时候没有带结果：点一次“全部运行”就会填满。** 这说的是分隔线上面的探索部分；下面的研究记录保留原来的输出。
#
# 问题只有一句：大跌之前，期权链（所有行权价、所有到期日的期权报价、持仓和成交）有没有比股价本身和 VIX 更早发出警报？
# 认沽期权是“跌了能赔钱给你”的保险，认购期权相反。之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。
#
# ## 1. 参数（改完点“全部运行”）

# %%
END = "2025-09-30"  # 数据最后一天，只能往前改
DAY = "2020-02-19"  # 手工演算哪一个交易日（2010-07 起）
MEASURE = "es_skew"  # 细看哪一个指标：es_skew, es_term, es_pc_oi, es_pc_vol, es_otm_put, ozb_pc_oi, ozb_pc_vol, ozb_skew
Z_WIN = 252  # 和过去多少个交易日比
Z_LINE = 1.5  # 高出均值几个标准差算报警
SPOT_DROP = 0.05  # 标普从高点跌这么多，算价格自己报警（国债取一半）
BEFORE = 63  # 大跌见顶前多少个交易日开始找报警
STEP = 5  # 第 8 节：用几个交易日的变化
STRESS = 0.67  # 股市波动排在这个分位以上算“动荡”
FALL_NO = 6  # 最后一节细看第几次标普大跌

# %%
import os
import sys

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from alpha_research.quant_data import lake
from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

sys.path.insert(0, str(HERE))
import build_measures as bm  # isort: skip
import checks  # isort: skip

END = min(pd.Timestamp(END), pd.Timestamp("2025-09-30"))
PUBLIC = os.environ.get("EDA_WALKTHROUGH_PUBLIC") == "1"


def draw(show, *a, **k):
    """交易所数据的结果不放进存下来的副本；自己运行时照常显示。"""
    if not PUBLIC:
        show(*a, **k)


N = {
    "es_skew": "偏斜",
    "es_term": "30 天 / 90 天波动",
    "es_pc_oi": "认沽/认购 持仓",
    "es_pc_vol": "认沽/认购 成交",
    "es_otm_put": "深虚值认沽占比",
    "ozb_pc_oi": "国债期权 持仓比",
    "ozb_pc_vol": "国债期权 成交比",
    "ozb_skew": "国债期权 偏斜",
}
COL = dict(zip(N, E.SLOTS))
E.names(
    {**N, "spy": "标普 500", "ief": "7-10 年国债", "vix": "VIX（对照）"},
    {**COL, "spy": E.INK, "ief": E.GREY, "vix": E.SOFT},
)
m = pd.read_csv(HERE / "data/measures.csv", index_col=0, parse_dates=True).loc[:END]


def zscore(x):
    past = x.rolling(Z_WIN, min_periods=Z_WIN // 2)
    return (x - past.mean()) / past.std()


z = m[list(N) + ["vix", "es_atm30", "ozb_iv", "ief_rv21", "spy_rv21"]].apply(zscore)
alarm = z >= Z_LINE
alarm["vix_alarm"] = alarm.vix | alarm.es_atm30
alarm["bond_alarm"] = alarm.ozb_iv | alarm.ief_rv21

# %% [markdown]
# ## 2. 这是什么东西：某一天的期权链
#
# **怎么看**：横轴是行权价除以当天的期货价，一以下的认沽是“跌了才赔”的保险；柱子是还没平仓的合约数（持仓）。**说明什么**：认沽的保险大多买在现价下方很远处，认购集中在现价附近和上方。
# 打印出来的几行是手工演算：认沽持仓除以认购持仓、成交同样相除、偏斜等于两翼波动率之差再除以平值波动率（波动率是期权价格反推出的预期波动幅度）。

# %%
day = min(pd.Timestamp(DAY), END)
fw = bm.es_forwards()
agg = bm.chain_month(bm.ES_PARENTS, day - pd.Timedelta(days=10), day, forwards=fw).tail(
    5
)
one = agg.iloc[-1]
session, placed = agg.index[-1], one.placed
v5 = agg[["put_vol", "call_vol", "otm_put_vol", "near_vol"]].sum()
draw(
    print,
    f"交易日 {session.date()}（持仓和成交要到 {placed.date()} 才公布）",
    f"\n持仓比 = {one.put_oi:,.0f} / {one.call_oi:,.0f} = {one.put_oi / one.call_oi:.2f}",
    f"\n最近五天成交比 = {v5.put_vol:,.0f} / {v5.call_vol:,.0f} = {v5.put_vol / v5.call_vol:.2f}",
    f"\n深虚值认沽占近月成交 = {v5.otm_put_vol / v5.near_vol:.2f}",
    f"\n研究存下的表在公布日记的持仓比：{m.es_pc_oi.reindex([placed]).iloc[0]:.2f}",
)
x = bm.read_features("iv_expiry")
x = x[pd.to_datetime(x.reference_date).dt.normalize() == session]
r = x.iloc[(x.tenor_days - 30).abs().argmin()]
draw(
    print,
    f"约 {r.tenor_days:.0f} 天到期：认沽翼 {r.iv_25p:.1%}，认购翼 {r.iv_25c:.1%}，平值 {r.atm_iv:.1%}"
    f"，偏斜 = {(r.iv_25p - r.iv_25c) / r.atm_iv:.2f}",
)
c = lake.get_option_chain(
    bm.ES_PARENTS,
    session,
    session + pd.Timedelta(days=10),
    columns=bm.COLS,
    pit_anchor="open_interest",
)
c = c[pd.to_datetime(c.reference_date) == session]
c = c.assign(s=session, exp=bm._local_day(c.expiration)).merge(fw, on=["s", "exp"])
c["kf"] = (c.strike / c.forward).round(2)
oi = c[c.kf.between(0.6, 1.3)].groupby(["kf", "option_type"]).open_interest.sum()
fig = go.Figure(
    [
        go.Bar(x=g.index, y=g.values, name=label, marker_color=color)
        for key, label, color in (("P", "认沽", E.SLOTS[0]), ("C", "认购", E.SLOTS[1]))
        for g in [oi.xs(key, level=1)]
    ]
)
fig.update_layout(
    title=f"{session.date()}：持仓按行权价排开",
    xaxis_title="行权价 / 期货价",
    yaxis_title="合约数",
    template="plotly_white",
    height=340,
    barmode="overlay",
)
fig.update_traces(opacity=0.7)
draw(fig.show)

# %% [markdown]
# ## 3. 八个指标这些年的样子
#
# **怎么看**：每格一个指标，数值越高表示越紧张；偏斜是认沽比认购贵多少，深虚值认沽占比是离现价很远的认沽占近月成交的份额；灰色竖条是美国衰退期（NBER 认定）。前五个来自标普期货期权，后三个来自国债期货期权。**说明什么**：有的指标像价格波动本身（长短期波动比），有的几乎自成一路（偏斜、持仓比）。


# %%
def stack(frame, title):
    fig = make_subplots(
        frame.shape[1],
        1,
        shared_xaxes=True,
        vertical_spacing=0.02,
        subplot_titles=[N[k] for k in frame],
    )
    for i, k in enumerate(frame, 1):
        fig.add_scatter(
            x=frame.index, y=frame[k], line=dict(width=1, color=COL[k]), row=i, col=1
        )
        E._recessions(fig, frame.index[0], frame.index[-1], row=i, col=1)
    fig.update_layout(
        title=title,
        height=130 * frame.shape[1] + 80,
        template="plotly_white",
        showlegend=False,
    )
    draw(fig.show)


stack(m[list(N)].rolling(5).mean(), "指标原值（五天平均）")

# %% [markdown]
# ## 4. 分布和尾巴
#
# **怎么看**：横轴是某天的值离自己平均几个标准差（平常波动的大小），纵轴是天数，对数刻度；黑线是同样宽度的钟形曲线应有的天数。偏度为正表示极端值多在高的一头。表里给出最高和最低的那一天。**说明什么**：两个成交比的极端值偏在高的一头；报警线用同一个倍数，但各指标越过这条线的频率并不一样。持仓比有几天掉到接近零，是认沽持仓那几天几乎没有录进来，是数据缺口，不是市场的事；它还会把之后一年的平常波动撑大，让持仓比在那一年里更难报警。

# %%
draw(E.histograms, m[list(N)].dropna(), "八个指标的分布")
table = pd.DataFrame(
    {
        "偏度": m[list(N)].skew(),
        "最高": m[list(N)].max(),
        "哪天最高": m[list(N)].idxmax(),
        "最低": m[list(N)].min(),
        "哪天最低": m[list(N)].idxmin(),
        "超过报警线的天数占比 %": 100 * alarm[list(N)][z[list(N)].notna()].mean(),
    }
)
draw(E.table, table, 2)

# %% [markdown]
# ## 5. 什么时候一起跌
#
# **怎么看**：纵轴是距离此前最高点跌了多少（回撤）。表里是标普跌幅超过一成、国债跌幅超过百分之五的每一次，从高点到低点。**说明什么**：股票和国债的大跌并不总在同一段时间。

# %%
px = m[["spy_tr", "ief_tr"]].set_axis(["spy", "ief"], axis=1)
draw(E.lines, 100 * (px / px.cummax() - 1), "回撤", "%")
first_z = z[["es_skew"]].first_valid_index()
falls = {
    a: checks.fall_table(px[a], thr, 1 - drop, first_z)
    for a, thr, drop in (("spy", 0.10, SPOT_DROP), ("ief", 0.05, SPOT_DROP / 2))
}
cols = {"peak": "高点", "trough": "低点", "depth": "跌幅 %", "sessions": "几个交易日"}
for a, f in falls.items():
    t = f.assign(depth=100 * f.depth, peak=f.peak.astype(str))[list(cols)].rename(
        columns=cols
    )
    draw(E.table, t.set_index("高点"), {"跌幅 %": 1}, E.name(a))

# %% [markdown]
# ## 6. 不同环境里指标高不高
#
# **怎么看**：每格是那一类日子里指标的平均标准分（零是和过去一年一样，正数更紧张）。衰退月按 NBER，通胀按 CPI 同比，动荡按标普近一个月波动的高低。只是同一天的分组平均。**说明什么**：动荡时偏斜反而偏低，因为整体波动抬高后，两翼相对没那么贵；长短期波动比则明显偏高。这段时间只有一次很短的衰退，那一列不能当规律。

# %%
month = m.index.to_period("M")
rec = X.recession_months(X.nber_cycles(), month.unique()).reindex(month).values == 1
cpi = E.monthly(E.fred("CPIAUCSL", start="2009-01-01", end=END)).pct_change(12)
hot = cpi.reindex(month).values > 0.04
storm = (m.spy_rv21 > m.spy_rv21.quantile(STRESS)).values
states = {
    "衰退月": rec,
    "非衰退月": ~rec,
    "通胀高于 4%": hot,
    "通胀 4% 以内": ~hot,
    "动荡": storm,
    "平静": ~storm,
}
by_state = pd.DataFrame(
    {k: z[v][list(N) + ["vix"]].mean() for k, v in states.items()}
).T
draw(E.heat, by_state.T, "各环境里的平均标准分", 2)

# %% [markdown]
# ## 7. 选一个指标细看
#
# **怎么看**：曲线是这个指标的标准分，虚线是报警线，浅色竖条是标普的大跌（高点到低点）。**说明什么**：报警有的落在大跌里面，有的落在风平浪静时，单看一次对上了不说明问题。
# 下面一行是手工演算：当天的值减去过去这段时间的平均，再除以标准差。

# %%
s = z[MEASURE]
fig = go.Figure(go.Scatter(x=s.index, y=s, line=dict(width=1, color=COL[MEASURE])))
for _, f in falls["ief" if MEASURE.startswith("ozb") else "spy"].iterrows():
    fig.add_vrect(x0=f.peak, x1=f.trough, fillcolor=E.SHADE, line_width=0)
fig.add_hline(y=Z_LINE, line_dash="dash", line_color=E.INK)
fig.update_layout(
    title=f"{N[MEASURE]}：标准分", yaxis_title="标准差的倍数", template="plotly_white", height=360
)
draw(fig.show)
past = m[MEASURE].loc[:day].tail(Z_WIN)
draw(
    print,
    f"{past.index[-1].date()}：({past.iloc[-1]:.3f} - {past.mean():.3f}) / {past.std():.3f}"
    f" = {(past.iloc[-1] - past.mean()) / past.std():.2f}",
)

# %% [markdown]
# ## 8. 重算一项：买认沽的人多了，认沽会变贵吗
#
# **怎么看**：每个点是一小段时间，横轴是认沽成交比的变化，纵轴是偏斜的变化（都用标准分）。相关系数在正一和负一之间，零表示没关系。**说明什么**：两者同向，认沽买得多的时候认沽也相对变贵；这是同一段时间的关系，不是预测。

# %%
d = z[["es_pc_vol", "es_skew"]].diff(STEP).iloc[::STEP].dropna()
fig = go.Figure(
    go.Scatter(
        x=d.es_pc_vol,
        y=d.es_skew,
        mode="markers",
        marker=dict(size=5, color=E.SLOTS[0]),
    )
)
fig.update_layout(
    title=f"同一段时间里的变化：相关系数 {d.corr().iloc[0, 1]:.2f}，{len(d)} 个点",
    xaxis_title="认沽/认购成交比的变化",
    yaxis_title="偏斜的变化",
    template="plotly_white",
    height=380,
)
draw(fig.show)

# %% [markdown]
# ## 9. 重算研究的主要一项：谁先报警
#
# **怎么看**：对每一次大跌，从见顶前一段时间起找第一次报警；正数表示比对照早几个交易日。“两个都抢先”指既早于价格自己跌到线、又早于波动率警报（股票用 VIX 或期权平值波动，国债用国债期权波动或实际波动）。**说明什么**：按默认参数，没有一个指标在大多数大跌里两个都抢先。
# 找报警的窗口很长，报警多的指标碰巧排在前面的机会也大，所以要连同“报警天数占比”一起看。


# %%
def leads(k):
    a = "ief" if k.startswith("ozb") else "spy"
    ref = alarm["bond_alarm" if a == "ief" else "vix_alarm"]
    rows = []
    for _, f in falls[a][falls[a].data].iterrows():
        window = slice(max(f.p - BEFORE, 0), f.t + 1)
        hit = np.flatnonzero(alarm[k].values[window])
        other = np.flatnonzero(ref.values[window])
        at = window.start + hit[0] if len(hit) else None
        rows.append(
            {
                "高点": f.peak,
                "第一次报警": m.index[at] if at is not None else pd.NaT,
                "比价格早几天": f.spot - at if at is not None else np.nan,
                "比波动率警报早几天": other[0] - hit[0] if len(hit) and len(other) else np.nan,
            }
        )
    return pd.DataFrame(rows).set_index("高点")


count = {}
for k in N:
    t = leads(k)
    both = (t["比价格早几天"] > 0) & (t["比波动率警报早几天"] > 0)
    count[k] = {
        "大跌次数": len(t),
        "两个都抢先": int(both.sum()),
        "没报警": int(t["第一次报警"].isna().sum()),
        "报警天数占比 %": 100 * alarm[k][z[k].notna()].mean(),
    }
draw(E.table, pd.DataFrame(count).T.astype({"大跌次数": int, "两个都抢先": int, "没报警": int}), 1)
lead_one = leads(MEASURE)
lead_one.index = lead_one.index.astype(str)
draw(E.table, lead_one, 0, N[MEASURE])

# %% [markdown]
# ## 10. 自己试
#
# 改第一格的 `FALL_NO`、`MEASURE`、`Z_LINE`，再全部运行。**怎么看**：上图是一次标普大跌前后五个指标的标准分，下图是标普离高点跌了多少。**说明什么**：看指标是在高点之前就抬头，还是价格跌了才跟上。

# %%
f = falls["spy"].iloc[min(max(FALL_NO, 1), len(falls["spy"])) - 1]
window = m.index[max(f.p - BEFORE, 0) : f.t + 22]
fig = make_subplots(
    2, 1, shared_xaxes=True, row_heights=[0.7, 0.3], vertical_spacing=0.04
)
for k in list(N)[:5]:
    fig.add_scatter(
        x=window,
        y=z.loc[window, k],
        name=N[k],
        line=dict(width=1.6, color=COL[k]),
        row=1,
        col=1,
    )
drop = 100 * (px.spy.loc[window] / px.spy.iloc[f.p] - 1)
fig.add_scatter(
    x=window, y=drop, name="标普离高点 %", line=dict(width=2, color=E.INK), row=2, col=1
)
fig.add_hline(y=Z_LINE, line_dash="dash", line_color=E.INK, row=1, col=1)
fig.add_vline(x=f.peak, line_color=E.GREY)
fig.update_layout(
    title=f"高点 {f.peak.date()} 的那次大跌", template="plotly_white", height=520
)
draw(fig.show)
