# flake8: noqa: E402
"""Which premia are thinning? The exploration of G249 in cells (2026-12-22, researcher spare-1).

``python knowledge/studies/2026-12-22_exploration_thinning-premia/make_notebook.py`` turns these cells into ``eda.ipynb`` and runs it.
Description only: no counted look, nothing written. The books that read CME futures curves (IDEA-053, 050) are left out here.
"""

import sys
from pathlib import Path

HERE = (
    Path.cwd()
    if (Path.cwd() / "thinning_premia.py").exists()
    else Path(__file__).resolve().parent
)
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE))

# %% [markdown]
# # 哪些溢价在变薄：可以动手的一本
#
# 每一格都在现算。改了第一格的参数，从那一格起按 Shift+Enter 往下重算；想全部重来，点菜单 Run → Run All Cells。
# 所有收益都是**扣成本前**（股票因子还没扣卖空费），除非标题写“扣成本后”。
#
# **先看**：五个股票因子里四个在 2017 年以后比首篇论文的样本里少赚，但只有投资（CMA）的降幅超出两个标准误，去掉最大一段后也不到 2；
# 盈利（RMW）没降。卖波动的价格没降，量涨很多。国债是价降量涨，但窗口含 2022 年的加息。完整的话和图在本机的页面里。

# %% [markdown]
# ## 1 可以改的参数

import matplotlib.pyplot as plt

# %%
import numpy as np
import pandas as pd
import thinning_premia as T

T.MIN_N = 24  # 不到这么多个月的窗口，格子带星号（月）
T.NEAR_ZERO = 0.5  # 均值不到这么多（每年百分点），t 带星号
ROLL_YEARS = 5  # 滚动均值的年数
# 想看别的窗口，改 T.PAPERS 里每个溢价的样本起止和发表月份（样本期没有一个在论文自己的页面读到，见 papers_checked.md）

# %% [markdown]
# ## 2 五个股票因子，四个窗口（表 1）
#
# 每年百分点，扣成本前、未扣卖空费。变化＝(d) 减 (a)，标准误是两个标准误的平方和开方。

# %%
fac = T.factors()
rows = []
for r in T.table(fac):
    row = {"溢价": r["premium"]}
    for k in "abcd":
        row[f"{k} 均值 %/年"] = round(r[k]["mean"], 1)
        row[f"{k} t"] = round(r[k]["t"], 1)
        row[f"{k} 月数"] = r[k]["n"]
    row["变化 (d)-(a) 点/年"] = round(r["change"]["diff"], 1)
    row["标准误 点/年"] = round(r["change"]["se"], 1)
    row["去掉最大一段后的 t"] = round(r["change"]["without"]["t"], 2)
    rows.append(row)
pd.DataFrame(rows).set_index("溢价")

# %% [markdown]
# **怎么看**：先看“变化”除以“标准误”（也就是 t），绝对值不到 2 就分不清运气；再看最后一列，去掉最大一段后 t 还在不在。

# %% [markdown]
# ## 3 滚动均值（图 2）
#
# 过去 60 个月的均值（每年百分点），浅色带是正负两倍标准误。夏普 0.4 的溢价，五年均值为负的概率约一半以下：

# %%
print("夏普 0.4 的溢价五年均值为负的概率（正态公式）：", round(T.lose_chance(0.4, ROLL_YEARS), 3))
roll = T.rolling(fac, ROLL_YEARS)
fig, axes = plt.subplots(3, 2, figsize=(10, 8), sharex=False)
for ax, name in zip(axes.flat, fac.columns):
    d = roll[name].dropna()
    x = d.index.to_timestamp()
    ax.fill_between(x, d["lo"], d["hi"], alpha=0.2)
    ax.plot(x, d["mean"])
    ax.axhline(0, color="grey", lw=0.8)
    ax.set_title(f"{name}（每年百分点）", fontsize=9)
axes.flat[-1].axis("off")
plt.tight_layout()

# %% [markdown]
# ## 4 卖波动的价格（隐含减实现）
#
# 每月第一个交易日的 VIX 减未来 21 个交易日 SPY 的实现波动，单位是波动点。

# %%
gap = T.vol_gap()
eras = T.era_stats(gap, T.ERAS, plain=True)
pd.DataFrame(eras).set_index("window")[["n", "mean", "se", "t"]].round(2)

# %% [markdown]
# ## 5 价格旁边的量（CFTC 周报，周二持仓）
#
# 十年期国债期货里资管长仓和杠杆基金空仓占未平仓量的年均（%）；VIX 期货未平仓量（张）。

# %%
q = T.quantity_by_year()
pd.concat(
    {
        "10 年期：资管长仓 %OI": q["10-year note futures"]["am_long_pct_oi"],
        "10 年期：杠杆基金空仓 %OI": q["10-year note futures"]["lev_short_pct_oi"],
        "VIX 期货未平仓量（张）": q["VIX futures"]["open_interest_contracts"],
    },
    axis=1,
).round(1)

# %% [markdown]
# ## 6 溢价之间的相关（月度）

# %%
c = T.corr_panel(fac, gap)
pd.DataFrame(
    {
        k: {"月数": v["months"], "平均两两相关": round(v["mean_pairwise"], 3)}
        for k, v in c.items()
    }
).T

# %% [markdown]
# ## 7 扣成本后：我们记录的账本（不含读 CME 曲线的两本）
#
# 毛、净：每单位总敞口每年百分点；夏普无单位。每个账本只读保存下来的阶段，没有重跑。

# %%
T.LOCAL  # 这两本留在本机的页面里：IDEA-053、IDEA-050
out = []
for name, card in T.BOOKS.items():
    if name in T.LOCAL:
        continue
    r = T.book_returns(name)
    for lab, (a, b) in zip(
        ["到 2009-12", "2010 到 2016", "2017-01 到 2025-09"], T.BOOK_ERAS
    ):
        w = r.loc[a:b]
        g, n = T.book_stats(w["gross"]), T.book_stats(w["net"])
        if g.get("n"):
            out.append(
                {
                    "账本": card,
                    "时期": lab,
                    "毛 %/年": round(g["mean"], 2),
                    "净 %/年": round(n["mean"], 2),
                    "净夏普": round(n["sharpe"], 2),
                }
            )
pd.DataFrame(out).pivot(index="账本", columns="时期", values="净夏普")
