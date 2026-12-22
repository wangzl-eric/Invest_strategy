# flake8: noqa: E402
"""IDEA-090: the four bond funds against their own worst quarter, computed again cell by cell (G263, 2026-12-22).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-13_eda_stress_vol_sizing`` builds ``eda.ipynb``
from these cells and runs them. Description only: no return is sorted by anything known earlier, no return of a
resized book is computed, nothing is written. The calculations are imported from ``stress_vol.py``, so that the
checks, the notebook and the page cannot drift apart.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

# %% [markdown]
# # 慢债券按压力期波动定仓：自己动手看
#
# 页面是结论，这一本让你换一只基金、换一个分位、换一个截止日，重新算一遍。改了第一个代码格里的参数，从那里往下按 Shift+Enter；全部重来点菜单 Run → Run All Cells。
#
# 只做描述：不按事先知道的量给收益分组，不算改仓后组合的收益。要算那些就是一次记账的检验，这里不做。

# %% [markdown]
# ## 1. 参数
# `END` 是数据截止日（只能往早改，探索用的数据到 2025-09-30 为止）；`Q` 是看跳升倍数时取的分位；`FUND` 是第 3 节单独画的那只。

# %%
import numpy as np
import pandas as pd

from knowledge.shared.eda import explore_nb as nb

import stress_vol as S  # isort: skip

END = "2025-09-30"
Q = 0.95
FUND = "LQD"

d = S.load(END)
nb.names(S.NAMES)
pd.DataFrame(
    {
        "第一天": [d.ret[t].first_valid_index().date() for t in S.SEVEN],
        "最后一天": [d.ret[t].last_valid_index().date() for t in S.SEVEN],
        "天数": [int(d.ret[t].count()) for t in S.SEVEN],
    },
    index=[S.NAMES[t] for t in S.SEVEN],
)

# %% [markdown]
# ## 2. 收益长什么样
# 每张小图是一个资产：横轴是日收益除以自己的标准差，纵轴是天数（对数刻度），黑线是正态分布应该有的天数。伸到黑线外面的柱子就是厚尾。

# %%
daily = d.ret[S.SEVEN].loc[S.SINCE :]
nb.histograms(daily, "日收益的分布（2008 年起）")

# %%
rd = S.return_distribution(d)
rd = rd[rd.freq == "月"].assign(资产=lambda x: x.fund.map(S.NAMES))
nb.table(
    rd.set_index(["资产", "sample"])[["skew", "kurt", "p01", "p05"]]
    .rename(columns={"skew": "偏度", "kurt": "超额峰度", "p01": "最差 1%", "p05": "最差 5%"})
    .reset_index(level=1)
    .rename(columns={"sample": "样本"}),
    digits=3,
    caption="月收益，含和不含 2020 年春",
)

# %% [markdown]
# ## 3. 现在的波动离历史最差一季有多远
# `g = σ / S`：σ 是过去一季的波动，S 是到当天为止最差的一季。规则就是把原权重乘上 g。

# %%
nb.lines(
    pd.DataFrame({"σ 过去一季": d.sigma[FUND], "S 到当天最差的一季": d.stress[FUND]}).loc[
        S.SINCE :
    ],
    f"{S.NAMES[FUND]}：过去一季波动和它的历史最高（年化）",
    digits=3,
)
nb.panels(d.g[S.SEVEN].loc[S.SINCE :], "g = σ / S（规则留下的权重比例）", digits=2, columns=2)

# %% [markdown]
# ## 4. 决定结论的检查：接下来一个月波动跳多少
# `J` 是接下来 21 个交易日的波动除以今天的 σ。取每个资产月末 J 的第 `Q` 分位，再比四只债券基金的中位数和股票、国债、黄金的中位数。事先写的预期是前者至少高出四分之一。

# %%
j = d.jump.reindex(d.keep_j)[S.SEVEN]
top = j.quantile(Q)
four, liquid = top[S.FOUR].median(), top[S.LIQUID].median()
nb.bars(top.to_frame("J 的分位"), f"各资产 J 的第 {Q:.0%} 分位（倍）", digits=2)
nb.table(
    pd.DataFrame(
        {"四只中位": [four], "股票国债黄金中位": [liquid], "比值": [four / liquid]},
        index=[f"{Q:.0%} 分位"],
    ),
    digits=3,
)
nb.table(
    S.ratio_by_percentile(d)
    .rename(columns={"q": "分位", "four": "四只", "liquid": "另三个", "ratio": "比值"})
    .set_index("分位"),
    digits=3,
)

# %% [markdown]
# 下面两个月末单独拿出来：2008 年和 2020 年两次抢现金之前。

# %%
before_runs = d.jump.reindex(pd.to_datetime(["2008-08-29", "2020-02-28"]))[S.SEVEN]
before_runs.index = before_runs.index.date
nb.table(before_runs.T.rename(columns=str), digits=1, caption="这两个月末之后一个月的波动 ÷ 之前一季的波动")

# %% [markdown]
# ## 5. 同样波动下谁的最差月份更深
# 把每个资产放大到和标普一样的波动，再比最差 5% 月份的平均超额收益。

# %%
sv = S.same_vol(d)
worst = sv.pivot(index="fund", columns="sample", values="worst5_month").loc[S.SEVEN]
nb.bars(worst * 100, "和标普同样波动时，最差 5% 月份的平均超额收益（%）", digits=1)

# %% [markdown]
# ## 6. 衰退、通胀、利率急升时
# 每格是该状态下的月份算出的年化数。只是描述过去发生了什么：这些状态当时未必知道。

# %%
bs = S.by_state(d)
bs = bs[bs["sample"] == "含 2020 年春"]
for col, label in (("vol", "年化波动（%）"), ("ret", "年化平均收益（%）")):
    grid = (
        bs.assign(格=bs.kind + "·" + bs.state)
        .pivot(index="fund", columns="格", values=col)
        .loc[S.SEVEN]
        * 100
    )
    nb.heat(grid, label, digits=1)

# %% [markdown]
# ## 7. 放进组合里：只看权重和风险占比
# 现有的风险平价底仓（去掉 CPER 的十七只 ETF），乘上 g，省下的钱放短期国债。两本账只比权重和预测风险，不比收益。

# %%
book = S.rest_of_book(END)
for key, label in (("weights", "权重"), ("risk", "占预测风险的比例")):
    med = (
        book[key]
        .groupby("book")
        .median(numeric_only=True)
        .loc[["before", "after"]]
        .fillna(0.0)
    )
    med.index = ["现在", "加上规则"]
    nb.table((med * 100).T, digits=0, caption=f"各大类的{label}（%，各调仓日的中位数）")

# %% [markdown]
# ## 8. 接下来可以自己问
# - 把 `Q` 改成 `0.90` 或 `0.99`，看第 4 节的比值往哪边走。
# - 把 `FUND` 改成 `HYG`、`EMB` 或 `TIP`，看第 3 节的历史最高线什么时候定下来。
# - 把 `END` 改到 `2019-12-31`，看没有 2020 年时这些结论还剩多少。
