# flake8: noqa: E402
"""IDEA-091: months whose fall is half won back, computed again cell by cell (G264, 2026-12-22).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-13_eda_won_back_falls`` builds ``eda.ipynb``
from these cells and runs them. Description only: no return of the book with the rule is computed, no later return is
grouped by the rule or by the kind of fall, nothing is written. The calculations are imported from ``falls.py``, so
that the checks, the notebook and the page cannot drift apart.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

# %% [markdown]
# # 跌后涨回的月份：自己动手看
#
# 页面是结论，这一本让你换一只基金、换一条“涨回多少才算”的线、换一个截止日，重新算一遍。改了第一个代码格里的参数，从那里往下按 Shift+Enter；全部重来点菜单 Run → Run All Cells。
#
# 只做描述：看波动和权重，不算“加上规则以后组合赚多少”，也不按规则给之后的收益分组。要算那些就是一次记账的检验，这里不做。

# %% [markdown]
# ## 1. 参数
# `END` 是数据截止日（只能往早改，探索用的数据到 2025-09-30 为止）；`SHARE` 是涨回多少才算“涨回”（卡片写的是一半）；`ASSET` 是后面讲月内大跌和波动回落时单独画的那一个。

# %%
import numpy as np
import pandas as pd

from knowledge.shared.eda import explore_nb as nb

import falls as F  # isort: skip

END = "2025-09-30"
SHARE = 0.5
ASSET = "SPY"

d = F.load(END)
nb.names(F.NAMES)
pd.DataFrame(
    {
        "第一天": [d.ret[t].first_valid_index().date() for t in F.ASSETS],
        "最后一天": [d.ret[t].last_valid_index().date() for t in F.ASSETS],
        "天数": [int(d.ret[t].count()) for t in F.ASSETS],
    },
    index=[F.NAMES[t] for t in F.ASSETS],
)

# %% [markdown]
# ## 2. 收益长什么样
# 每张小图是一个资产：横轴是日收益除以自己的标准差，纵轴是天数（对数刻度），黑线是正态分布应该有的天数。伸到黑线外面的柱子就是厚尾。

# %%
nb.histograms(d.ret[F.ASSETS].loc["2008-01-01":], "日收益的分布（2008 年起）")

# %% [markdown]
# ## 3. 月内的大跌长什么样
# 一个“月”是两次调仓之间的交易日。月内最深的回撤达到该资产自己的一个普通月（年化波动 ÷ √12）就算一次大跌。

# %%
months = {a: F.asset_months(d, a) for a in F.ASSETS}
rows = {}
for a, m in months.items():
    m = m[~m["discovery"]]
    big = m[m["falls"]]
    rows[F.NAMES[a]] = {
        "月份": len(m),
        "大跌的月份": len(big),
        "大跌月的跌幅中位数（%）": big["fall"].median() * 100,
        "最深（%）": big["fall"].max() * 100,
        "月末涨回够线的比例": (big["back"] >= SHARE).mean(),
    }
nb.table(
    pd.DataFrame(rows).T.astype({"月份": int, "大跌的月份": int}),
    digits=2,
    caption=f"各资产的月内大跌（涨回线 = {SHARE:.2f}）",
)
nb.lines(
    pd.DataFrame(
        {
            "月内最深回撤（%）": months[ASSET]["fall"] * 100,
            "一个普通月（%）": months[ASSET]["normal"] * 100,
        }
    ),
    f"{F.NAMES[ASSET]}：每个月内最深跌了多少",
    unit="%",
    digits=1,
)

# %% [markdown]
# ## 4. 底仓核心里，规则会碰到哪些月份
# 核心是底仓里按风险平价配的那一篮子 ETF。一个普通月是它按目标波动折到一个月的幅度。引出这个想法的几个“发现月”单独标出。

# %%
m = d.months[d.months["falls"]].copy()
m["涨回够线"] = np.where(m["back"] >= SHARE, "是", "否")
m["发现月"] = np.where(m["discovery"], "是", "")
out = m[["fall", "back", "n_fell", "涨回够线", "发现月"]].rename(
    columns={"fall": "月内最深（%）", "back": "月末涨回几成", "n_fell": "六个资产里跌了几个"}
)
out["月内最深（%）"] = out["月内最深（%）"] * 100
out["六个资产里跌了几个"] = out["六个资产里跌了几个"].astype(int)
out.index = out.index.date
nb.table(out, digits=2, caption="核心跌了一个普通月以上的全部月份")

# %% [markdown]
# ## 5. 决定结论的检查：去掉这个月，预测得更准吗
# 两个预测：原来的一年窗口，和去掉当月以后的一年窗口。和之后的实际波动比，看谁的误差小。事先写的线是超过一半的情况更准。

# %%
f = F.forecasts(END)
f = f[~f["discovery"]]
back = d.months.loc[f.index, "back"]
res = {}
for label, x in (("涨回够线", f[back >= SHARE]), ("其他大跌", f[back < SHARE])):
    s = F.shares(x)
    res[label] = {
        "下一季更准的比例": s["short"]["share"],
        "第 64–252 日更准的比例": s["long"]["share"],
        "两段平均": s["share"],
        "月份": s["short"]["n"],
    }
nb.bars(
    pd.DataFrame(res).T[["下一季更准的比例", "第 64–252 日更准的比例"]],
    "去掉当月以后预测更准的比例（线是 0.5）",
    digits=2,
)
nb.table(pd.DataFrame(res).T.astype({"月份": int}), digits=2)
nb.table(F.after_vs_window(d), digits=2, caption="之后的波动 ÷ 原来一年窗口的预测（大于 1 = 实际比预测高）")

# %% [markdown]
# 2008 年秋天和 2020 年 3 月单独看（年化波动，%）：

# %%
all_f = F.forecasts(END)
cases = all_f[all_f["discovery"]][
    ["usual", "without", "short_real", "long_real"]
].rename(
    columns={
        "usual": "原窗口预测",
        "without": "去掉当月的预测",
        "short_real": "下一季实际",
        "long_real": "第 64–252 日实际",
    }
)
cases.index = cases.index.date
nb.table(cases * 100, digits=1)

# %% [markdown]
# ## 6. 大跌以后波动多久才降下来
# 纵轴是 21 日波动除以大跌前一年的波动，横轴是大跌那个月末之后第几个交易日。三条线是各次的中位数和上下四分位。

# %%
ev = months[ASSET]
ev = ev[ev["falls"] & ~ev["discovery"]]
paths, table = F.vol_after(d, d.ret[ASSET], ev, ev["level"])
q = paths.quantile([0.25, 0.5, 0.75]).T
q.columns = ["下四分位", "中位数", "上四分位"]
import plotly.graph_objects as go

fig = go.Figure()
for c, dash in (("下四分位", "dot"), ("中位数", "solid"), ("上四分位", "dot")):
    fig.add_scatter(
        x=list(range(len(q))), y=q[c].round(3), name=c, line=dict(dash=dash, width=2)
    )
fig.add_hline(y=1.0, line=dict(color="#8a8a8a", width=1))
fig.update_layout(
    title=f"{F.NAMES[ASSET]}：大跌之后的波动 ÷ 大跌之前的波动（{len(paths)} 次）",
    xaxis_title="月末之后第几个交易日",
    template="none",
    height=360,
    legend=dict(orientation="h", y=1.05),
)
fig.show(config={"displaylogo": False, "responsive": True})

# %% [markdown]
# ## 7. 规则让仓位大多少
# 只看投资比例（不是收益）：有规则和没有规则的两条线，以及各自的波动。

# %%
book = F.book_risk(d)
nb.lines(
    pd.DataFrame({"现在": book["share_without"] * 100, "加上规则": book["share_with"] * 100}),
    "核心的投资比例（%）",
    unit="%",
    digits=0,
)
nb.table(
    pd.DataFrame(
        {"年化波动（%）": [book["vol"]["without"] * 100, book["vol"]["with"] * 100]},
        index=["现在", "加上规则"],
    ),
    digits=2,
)

# %% [markdown]
# ## 8. 衰退、通胀、利率急升时有多少次大跌

# %%
m = d.months[d.months["falls"] & ~d.months["discovery"]]
all_m = d.months[~d.months["discovery"]]
rows = {}
for label, col in (
    ("NBER 衰退", "nber"),
    ("通胀在上升", "cpi_rising"),
    ("利率急升", "rates_rising"),
    ("股市熊市", "equity_bear"),
):
    rows[label] = {
        "状态内：大跌月份占比": all_m[all_m[col] > 0]["falls"].mean(),
        "状态外：大跌月份占比": all_m[all_m[col] == 0]["falls"].mean(),
        "状态内：大跌次数": int((m[col] > 0).sum()),
    }
nb.table(pd.DataFrame(rows).T.astype({"状态内：大跌次数": int}), digits=2)

# %% [markdown]
# ## 9. 接下来可以自己问
# - 把 `SHARE` 改成 `0.33` 或 `0.67`，看第 5 节的两根柱子会不会达标。
# - 把 `ASSET` 改成 `TIP`、`HYG` 或 `GLD`，看第 6 节哪一个的波动降得慢。
# - 把 `END` 改到 `2019-12-31`，看没有 2020 年时第 5 节还剩多少。
