# flake8: noqa: E402
"""The S&P implied / realized volatility exploration in cells (G260): the page's series, with parameters to change.

``python -m knowledge.shared.eda notebook --no-run knowledge/studies/2026-12-22_eda_spx-vol-dynamics`` builds
``eda.ipynb`` **without outputs**: the ES series and the ES option features are derived from CME settles, so no number
of them is committed. Run All in JupyterLab fills it. Description only: no later return of a tradable asset is sorted by
something known before it; no date before 1993 or after 2025-09-30. Readers and rules are imported from
``explore_spx_vol.py``, so that the notebook and the page cannot drift apart.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 标普 500：隐含波动和实际波动（可以动手的版本）
#
# **仓库里的这一本没有任何输出**：一部分数据来自 CME 结算价算出的序列，数字不能进公开仓库。打开后点菜单 Run → Run All Cells，一次就填满（不到一分钟，读本机数据湖，什么都不写出去）。
#
# 只做描述：讲当天、当月、事件前后发生了什么，不拿今天的状态去预测明天的收益，不记账。“隐含”是期权价格里含的波动，“实际”是后来或之前真的走出来的波动，单位都是年化百分点。

# %% [markdown]
# ## 1. 可以改的参数
# 改完这一格，从这里往下重跑。表里先看一眼每条数据从哪天到哪天。

# %%
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from knowledge.shared.eda import explore_nb as nb

sys.path.insert(0, str(HERE))
import explore_spx_vol as X  # the page's own readers and event rules

START = "1993-01-01"  # VIX 和 SPY 从哪天看起（最早 1993-01-01）
END = "2025-09-30"  # 最晚 2025-09-30
TAIL_DAY = -0.03  # “大跌日”：标普期货一天跌超过这个比例
BEFORE, AFTER = 5, 60  # 大跌日前后各看几个交易日
SKIP = ("2020-02-20", "2020-04-30")  # 带“去掉”的那一版去掉的窗口

nb.names(
    {
        "vix": "VIX（隐含）",
        "rv_next": "之后一个月实际",
        "rv_past": "之前一个月实际",
        "iv": "期货期权隐含（30 天）",
        "slope": "90 天减 30 天",
        "skew": "看跌减看涨",
        "all": "全部",
        "without": "去掉那一段",
    }
)

vix = X.fred("VIXCLS", START).loc[:END].rename("vix")
spy_r = np.log1p(nb.etf_returns(["SPY"], start=START, end=END)["SPY"]).dropna()
es = X.es_daily().loc[:END]
es_implied = X.es_iv().loc[:END]
daily = es.join(es_implied)
daily["rv_past"] = X.past_rv(es["r"])
daily["rv_next"] = X.next_rv(es["r"])
have = daily.dropna(subset=["atm_iv_30"])

nb.table(
    pd.DataFrame(
        {
            "第一天": [
                vix.index.min(),
                spy_r.index.min(),
                es.index.min(),
                have.index.min(),
            ],
            "最后一天": [
                vix.index.max(),
                spy_r.index.max(),
                es.index.max(),
                have.index.max(),
            ],
        },
        index=["VIX", "SPY", "标普期货", "标普期货期权"],
    )
)

# %% [markdown]
# ## 2. VIX 和实际波动，三十年
# 看什么：两条线跳的时候是一起跳的；平静时 VIX 大多在上面。灰色是衰退。

# %%
long = pd.DataFrame({"rv_past": X.past_rv(spy_r), "rv_next": X.next_rv(spy_r)})
long["vix"] = vix.reindex(long.index)
nb.lines(long[["vix", "rv_next"]].dropna(), "VIX 和之后一个月的实际波动", "年化百分点", digits=1)

# %% [markdown]
# ## 3. 卖保险的人赚的差：隐含减之后实际
# 看什么：大多数月份是正的小柱子，偶尔一根很深的负柱子。表的两行是两套数据；“最差 5%”是最惨那些月份的平均。

# %%
month_long = long.loc[X.monthly_firsts(long.dropna(subset=["vix"]).index)]
month_es = have.loc[X.monthly_firsts(have.index)].rename(columns={"atm_iv_30": "iv"})


def gap_row(m, implied):
    g = X.level_and_gap(m.rename(columns={implied: "iv"}))
    return {
        "月数": g["months"],
        "隐含均值": g["iv_mean"],
        "之后实际均值": g["rv_next_mean"],
        "差的均值": g["gap_mean"],
        "差的中位数": g["gap_median"],
        "最差 5% 均值": g["worst5_mean"],
        "最差一个月": g["gap_min"],
        "买方占优的月份%": g["buyer_ahead_share"] * 100,
    }


gaps = pd.DataFrame(
    {
        "VIX 和 SPY": gap_row(month_long, "vix"),
        "VIX 和 SPY（去掉）": gap_row(X.without(month_long, ["2020-02-20..04-30"]), "vix"),
        "期货期权": gap_row(month_es, "iv"),
        "期货期权（去掉）": gap_row(X.without(month_es, ["2020-02-20..04-30"]), "iv"),
    }
).T
gaps["月数"] = gaps["月数"].astype(int)
nb.table(gaps)
monthly_gap = (month_long["vix"] - month_long["rv_next"]).dropna()
fig = go.Figure(
    go.Bar(x=monthly_gap.index, y=monthly_gap.round(2), marker_color="#257de0")
)
fig.update_layout(
    template="none",
    height=340,
    title="每个月月初：VIX 减去之后一个月的实际波动",
    margin=dict(l=50, r=10, t=50, b=40),
)
fig.show()
worst = monthly_gap.nsmallest(10)
nb.table(
    pd.DataFrame(
        {
            "VIX": month_long.loc[worst.index, "vix"],
            "之后实际": month_long.loc[worst.index, "rv_next"],
            "差": worst,
        }
    ).set_axis(
        pd.DatetimeIndex(worst.index).strftime("%Y-%m-%d")
    ),  # the date only
    caption="最差的十个月初",
)

# %% [markdown]
# ## 4. 大跌日前后，隐含和实际各走什么路
# 看什么：横轴零点是大跌日。隐含当天就跳上去然后往回落；之前一个月的实际波动慢慢爬上来。

# %%
X.TAIL_DAY = TAIL_DAY
events = X.events(es, es_implied.index.min())
atm = daily["atm_iv_30"].rename("iv")
windows = {
    "all": events,
    "without": events[(events.index < SKIP[0]) | (events.index > SKIP[1])],
}
around = {}
for label, ev in windows.items():
    a = X.paths(atm, ev.index, BEFORE, AFTER).mean(axis=1)
    b = X.paths(daily["rv_past"], ev.index, BEFORE, AFTER).mean(axis=1)
    around[label] = pd.DataFrame({"iv": a, "rv_past": b})
    fig = go.Figure()
    for col, colour in (("iv", "#257de0"), ("rv_past", "#f47230")):
        fig.add_scatter(
            x=around[label].index,
            y=around[label][col].round(2),
            name=nb.name(col),
            line=dict(color=colour),
        )
    fig.add_vline(x=0, line_dash="dot", line_color="#8a8a8a")
    fig.update_layout(
        template="none",
        height=320,
        title=f"大跌日前后的平均路径（{nb.name(label)}，{len(ev)} 个日子）",
        xaxis_title="离大跌日几个交易日",
        margin=dict(l=50, r=10, t=50, b=45),
        legend=dict(orientation="h"),
    )
    fig.show()

# %% [markdown]
# ## 5. 跳上去以后多久退一半
# 看什么：按月看，隐含和实际各自的“半衰期”，单位是月。去掉一段以后变化大，说明这个数靠那一段。

# %%
month_rv = 100 * np.sqrt(252 * (es["r"] ** 2).resample("MS").mean())
month_rv = month_rv[month_rv.index >= "2010-07-01"]
half = {}
for label, x in {"隐含": month_es["iv"], "实际": month_rv}.items():
    a = X.ar1_half_life(x)
    b = X.ar1_half_life(X.without(x.to_frame("x"), ["2020-02-20..04-30"])["x"])
    half[label] = {"半衰期（月）": a["half_life_months"], "半衰期（去掉）": b["half_life_months"]}
nb.table(pd.DataFrame(half).T, digits=2)

# %% [markdown]
# ## 6. 期限结构：远月减近月
# 看什么：线掉到零下面，说明近期的保险比远期贵（市场正在出事）。通常很快回到零上面。

# %%
term = daily.dropna(subset=["atm_iv_30", "atm_iv_90"])
slope = (term["atm_iv_90"] - term["atm_iv_30"]).rename("slope")
nb.lines(slope.to_frame(), "隐含波动：90 天减 30 天", "百分点", digits=2)
years = pd.DataFrame({"倒挂天数占比%": (slope < 0).groupby(slope.index.year).mean() * 100})
years.index = [str(y) for y in years.index]
nb.table(years, caption="每年倒挂的交易日占比")

# %% [markdown]
# ## 7. 偏斜：下跌的保险贵多少
# 看什么：线越高，看跌期权比看涨期权贵得越多。和隐含波动本身比一比，看它是不是跟着一起走。

# %%
skew = daily.dropna(subset=["atm_iv_30", "iv_25p_30", "iv_25c_30"])
skew = pd.DataFrame(
    {"skew": skew["iv_25p_30"] - skew["iv_25c_30"], "iv": skew["atm_iv_30"]}
)
nb.lines(skew[["skew"]], "25 delta 看跌减看涨的隐含波动", "百分点", digits=2)
skew["占隐含的比例"] = skew["skew"] / skew["iv"]
by_year = skew.groupby(skew.index.year)[["iv", "skew", "占隐含的比例"]].median()
by_year.index = [str(y) for y in by_year.index]
nb.table(by_year, digits={"iv": 1, "skew": 2, "占隐含的比例": 2}, caption="每年的中位数")

# %% [markdown]
# ## 8. 衰退前后
# 看什么：表里比较衰退月份和其他月份的 VIX、实际波动和两者的差。

# %%
from knowledge.shared.eda.explore import nber_cycles, recession_months

by_month = (
    long.dropna(subset=["vix"])
    .groupby(long.dropna(subset=["vix"]).index.to_period("M"))
    .mean()
)
in_recession = recession_months(nber_cycles(), by_month.index).astype(bool)
cycle = pd.DataFrame(
    {
        "衰退月份": by_month[in_recession][["vix", "rv_past"]].mean(),
        "其他月份": by_month[~in_recession][["vix", "rv_past"]].mean(),
    }
)
nb.table(cycle.T)

# %% [markdown]
# ## 接着可以自己试
# - 把 `TAIL_DAY` 改成 `-0.02` 或 `-0.05`，看第 4 节的路径形状变不变。
# - 把 `SKIP` 改成 `("2007-06-01", "2010-12-31")`，看去掉金融危机以后第 4 节。
# - 把 `START` 改成 `"2010-07-01"`，让 VIX 那一套和期货期权同一段时间，比第 3 节的两行。
