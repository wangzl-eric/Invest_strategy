# flake8: noqa: E402
"""IDEA-060: the crude curve and the holder of an oil fund, cell by cell (2026-12-23).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-23_eda_crude-curve-holder`` puts these cells on
top of the checks. Same-day and same-month facts only; the arithmetic is imported from ``oil.py`` so that the
notebook, the checks and the page cannot drift apart.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

# %% [markdown]
# # 近月油便宜时，拿原油基金的人在付钱吗
#
# 页面是结论，这一本是让你换参数看的：改第 1 节，从那里往下按 Shift+Enter。
#
# 只看同一天、同一个月的事实。不要把某天的价差和**之后**的收益放在一起：那是计数的检验，这里没有放行。

# %% [markdown]
# ## 1. 参数
# `NEAR`、`FAR`：用第几个合约算价差（一到四）。`START`、`END`：看哪一段。`ROLL_DAYS`：仿 USO 换月时，到期前几个交易日换。

# %%
import numpy as np
import pandas as pd

from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as nb

import oil  # isort: skip

NEAR, FAR = 1, 2
START, END = "1993-02", "2024-03"
ROLL_DAYS = 8

m = oil.monthly().loc[START:END]
macro = oil.macro_happened().reindex(m.index)  # 按数字所指的月份，不按公布的日子
s = 100 * oil.slope(oil.nearby("CL"), NEAR, FAR)
slope = oil.month(s, "mean").reindex(m.index)
cheap = slope < 0
nb.names(
    {
        "slope": "近月比远月贵多少（%，每月）",
        "front": "油价变化",
        "roll": "换月",
        "bills": "利息",
        "rest": "费用和误差",
        "USO": "USO",
        "cheap": "近月便宜的月份（%）",
        "months": "月数",
        "n": "持续几个月",
    }
)
print(len(m), "个月，近月便宜的占", round(100 * cheap.mean(), 1), "%")

# %% [markdown]
# ## 2. 价差的历史和分布
# 零线以上：近月更贵，持有人收钱；以下：近月便宜，持有人付钱。2020 年 4 月截断，否则别的都看不见。

# %%
t = slope.clip(lower=-12).to_frame("slope")
t.index = t.index.to_timestamp(how="end").normalize()
nb.lines(t, "近远月价差，月平均", "%", height=320, digits=1)
nb.table(
    s.loc[START:END].describe(percentiles=[0.01, 0.1, 0.5, 0.9, 0.99]).to_frame("每天").T,
    digits=2,
)

# %% [markdown]
# ## 3. 正负号能维持多久

# %%
sp = oil.spells(pd.Series(np.where(cheap, "近月便宜", "近月更贵"), m.index))
long_ = sp[sp["n"] >= 6]
print(
    len(sp),
    "段；半年以上",
    len(long_),
    "段，占",
    round(100 * long_["n"].sum() / len(m)),
    "% 的时间",
)
nb.table(long_.set_index("start"))

# %% [markdown]
# ## 4. USO 每年的账：油价、换月、利息、费用
# 恒等式：四列相加等于 USO 的对数回报。只到它改规则之前。

# %%
split = 100 * oil.fund_split(ROLL_DAYS)
nb.table(split.groupby(split.index.year).sum())
nb.table((12 * split.mean()).to_frame("平均每年").T)
state = cheap.reindex(split.index).map({True: "近月便宜", False: "近月更贵"})
nb.table(split.groupby(state).mean(), digits=2, caption="同一个月，平均数")
nb.table(split.groupby(state).median(), digits=2, caption="同一个月，中位数")

# %% [markdown]
# ## 5. 和宏观一起看
# 每种环境下近月便宜的月份占多少。把 `groups` 改成你想看的切法。

# %%
ff = macro["DFF"].diff(6)
groups = {
    "衰退": macro["recession"] == 1,
    "不在衰退": macro["recession"] == 0,
    "通胀 1.5% 以下": macro["cpi_yoy"] <= 1.5,
    "通胀 1.5% 到 2.5%": macro["cpi_yoy"].between(1.5, 2.5, inclusive="right"),
    "通胀 2.5% 以上": macro["cpi_yoy"] > 2.5,
    "半年内降息": ff < -0.25,
    "半年内加息": ff > 0.25,
    "信用利差偏宽": macro["credit"] > macro["credit"].median(),
    "信用利差偏窄": macro["credit"] <= macro["credit"].median(),
}
nb.table(
    pd.DataFrame(
        {
            k: {"cheap": 100 * cheap[v].mean(), "months": int(v.sum())}
            for k, v in groups.items()
        }
    ).T,
    digits=0,
)

# %% [markdown]
# ## 6. 只差利息：把国库券利率加回去

# %%
net = 12 * slope + macro["DTB3"]
print(
    "近月便宜的月份：原来",
    round(100 * cheap.mean()),
    "%，加回利息后",
    round(100 * (net < 0).mean()),
    "%",
)
flip = cheap & (net >= 0)
print(
    "换月同月平均（%）：换了方向的月份",
    round(100 * m.loc[flip, "roll"].mean(), 2),
    "，其余近月便宜的月份",
    round(100 * m.loc[cheap & ~flip, "roll"].mean(), 2),
)
nb.table(flip.groupby(flip.index.year).sum().loc[lambda x: x > 0].to_frame("换了方向的月数"))

# %% [markdown]
# ## 7. 换一只基金：同一个月，USO 对 USL
# USL 波动小，直接比会显得它好。都缩放到一年 10% 波动、只看超过现金的部分；`gap` = USL 减 USO。

# %%
q = oil.near_or_far()
print("缩放后一年波动（%）", (100 * q[["USO", "USL"]].std() * 12**0.5).round(1).to_dict())
g = q["state"].map({"contango": "近月便宜", "backwardation": "近月更贵"})
nb.table(100 * q.groupby(g)[["USO", "USL", "gap"]].agg(["mean", "median"]), digits=2)
only = q[q["state"] == "contango"]["gap"]
nb.table(100 * only.groupby(only.index.year).sum().to_frame("近月便宜的月份，gap 合计"), digits=1)

# %% [markdown]
# ## 8. 别的能源品种和原油的正负号一致吗
# 只看价差，不算收益：取暖油和汽油的历史留着以后检验。

# %%
rows = {}
for p in ("HO", "RB", "NG"):
    o = oil.month(oil.slope(oil.nearby(p), NEAR, FAR), "mean").reindex(m.index).dropna()
    rows[p] = {
        "近月便宜（%）": 100 * (o < 0).mean(),
        "和原油一致（%）": 100 * ((o < 0) == cheap[o.index]).mean(),
        "months": len(o),
    }
nb.table(pd.DataFrame(rows).T, digits=0)

# %% [markdown]
# ## 9. 股票最差的月份

# %%
w = m.dropna(subset=["USO"])
w = w[w["SPY"] <= w["SPY"].quantile(0.1)]
gw = cheap.reindex(w.index).map({True: "近月便宜", False: "近月更贵"})
nb.table(100 * w.groupby(gw)[["SPY", "USO", "d_front", "roll"]].mean())
nb.table(gw.value_counts().to_frame("months"))

# %% [markdown]
# ## 10. eda.md 里其余的面板数
# 曲线的主成分、价差均值的断点、综合商品基金付不付同一笔钱、价差有多少能被别的东西解释。不含 2020 年 4 月的地方都去掉了那一个月。

# %%
from knowledge.shared.eda import panels as P

p4 = oil.nearby("CL").dropna()
print(P.curve_pca(p4[p4.min(axis=1) > 0])["explained"].round(3).to_dict())

full = oil.monthly()
calm = full["s_avg"].drop(pd.Period("2020-04", "M"))
q = calm.set_axis(calm.index.to_timestamp(how="end").normalize())
print("CUSUM", round(P.cusum(q)["stat"], 2))
b = P.mean_breaks(q, 3, 48)
print(b["breaks"])
print(b["segments"])

gsg = X.ols_nw(
    (full["GSG"] - full["cash"]).loc["2006-08":"2020-02"],
    full[["d_front", "roll"]].loc["2006-08":"2020-02"],
    3,
)
print(
    "GSG",
    {k: round(v, 2) for k, v in gsg["coef"].items()},
    "R2",
    round(gsg["r2"], 2),
    "n",
    gsg["n"],
)

mac = oil.macro_monthly().reindex(full.index)
others = pd.DataFrame(
    {
        "oil12": full["d_front"].rolling(12).sum(),
        "vol": oil.month(oil.rolled().rolling(63).std()),
        "spy12": full["SPY"].rolling(12).sum(),
        "cpi": mac["cpi_yoy"],
        "ip": mac["ip_yoy"],
        "credit": mac["credit"],
        "bills": mac["DTB3"],
    }
).reindex(calm.index)
print("R2, seven variables", round(X.ols_nw(calm, others, 6)["r2"], 2))
print(
    "R2, oil's trailing year alone",
    round(X.ols_nw(calm, others[["oil12"]], 6)["r2"], 2),
)
