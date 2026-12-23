# flake8: noqa: E402
"""The commodity-fund exploration in cells (G279): the page's series, computed again, with parameters to change.

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-23_exploration_commodity-funds`` builds ``eda.ipynb``
from these cells and runs them. Description only: same-year, same-month and same-day facts, no return after a state of the
curve, nothing written. Data stop at 2025-09-30, the energy contracts at 2024-04-05. The readers and the rules (a session
without volume joined to the next one, the full years, the yearly gap) come from ``exploration.py``, so that the notebook
and the page cannot drift apart. The energy prices appear as months and years, not as a daily series.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 商品基金：为什么拿着会亏（可以动手的版本）
#
# 页面是结论，这一本是让你自己拨参数看的。每一格都从本机数据现算：改了参数，按 Shift+Enter 重算这一格；全部重来点菜单 Run → Run All Cells。
#
# 只做描述：讲同一年、同一个月、同一天发生了什么，不拿今天的价差去猜明天的收益。基金数据到 2025 年 9 月；能源期货价到 2024 年 4 月 5 日，来源停更了。研究库里没有现货价，这里的“油价”“气价”都是最近一个月的期货价。

# %% [markdown]
# ## 1. 可以改的参数
# 改完这一格，从这里往下重跑。表里先看一眼：每只基金从哪天开始、一年赚多少、波动多大、最深跌过多少。

# %%
import numpy as np
import pandas as pd

from knowledge.shared.eda import explore_nb as nb

sys.path.insert(0, str(HERE))
import exploration as E  # the page's own readers and rules

FUNDS = ["USO", "UNG", "GSG", "DBA", "GLD", "SLV"]  # 要看的基金（最多八只）
AGAINST = ["SPY", "IEF"]  # 拿来对照的股票和国债
START = "2007-05"  # 共同的起点：最年轻的 UNG 从 2007-04 开始
WITHOUT = ("2020-02", "2020-05")  # 带“去掉”的那一版去掉的月份
CPI_CUTS = (2, 4)  # 物价同比涨幅分三组的两个分界（%）
WORST = 0.10  # 股票最差的几成月份
VOL = 0.10  # 比较时都调到一年多少波动

NAMES = {
    "USO": "原油 USO",
    "UNG": "天然气 UNG",
    "GSG": "一篮子 GSG",
    "DBA": "农产品 DBA",
    "GLD": "黄金 GLD",
    "SLV": "白银 SLV",
    "SPY": "美国股票 SPY",
    "IEF": "7-10 年国债 IEF",
    "USL": "原油 USL（12 个月份）",
    "DBO": "原油 DBO",
    "BNO": "布伦特油 BNO",
    "CPER": "铜 CPER",
    "price": "近月期货价",
    "fund": "基金",
}
nb.names(NAMES)
data = E.Data()
r = data.month[FUNDS + AGAINST].loc[START:]
cash = data.cash.reindex(r.index)
nb.table(
    pd.DataFrame(
        {
            "第一天": {t: data.day[t].first_valid_index() for t in FUNDS + AGAINST},
            "每年收益%": {t: 100 * (np.expm1(np.log1p(r[t]).mean() * 12)) for t in r},
            "波动%": {t: 100 * r[t].std() * np.sqrt(12) for t in r},
            "最深跌幅%": {t: 100 * E.max_fall(data.day[t].dropna()) for t in r},
        }
    )
)

# %% [markdown]
# ## 2. 每年比期货价落后多少
# 看什么：灰的（或浅的）是期货价一年的涨跌，深的是基金。基金更低，就是落后。落后的部分写成 $g=\ln(1+R)-\ln(P_1/P_0)-\ln(1+b)$，$R$ 是基金收益，$P$ 是近月期货价，$b$ 是短期国债利息；下表的“价差”是那一年每天“近月比下个月贵百分之几”平均后乘 12，负数就是下个月更贵。

# %%
lag = E.lag_by_year(data)
for t in ("USO", "UNG"):
    y = pd.DataFrame(lag[t]["rows"]).set_index("year")
    nb.bars(
        100 * y[["fund", "price"]],
        f"{NAMES[t]}和近月期货价，每年涨跌",
        "%",
        digits=0,
        labels=False,
    )
    nb.table(
        (100 * y[["gap", "slope"]]).rename(
            columns={"gap": "落后 g（百分点）", "slope": "价差（百分点）"}
        ),
        caption=f"{NAMES[t]}：落后和同一年的价差，相关 {y['gap'].corr(y['slope']):.2f}",
    )

# %% [markdown]
# ## 3. 同样是油，换月方式不同
# 看什么：四只基金同一段时间的收益。去掉 2020 年以后差距还剩多少，就是平时的差别。

# %%
OIL = ["USO", "DBO", "USL", "BNO"]
OIL_START = "2010-07"  # BNO 从 2010-06 开始
o = data.month[OIL].loc[OIL_START:]
nb.bars(
    pd.DataFrame(
        {
            "全部月份": 100 * np.expm1(np.log1p(o).mean() * 12),
            "去掉 2020 年": 100 * np.expm1(np.log1p(o[o.index.year != 2020]).mean() * 12),
        }
    ),
    f"每年收益，{OIL_START} 到 2025-09",
    "%",
)

# %% [markdown]
# ## 4. 一天的分布
# 看什么：柱子是真实的日子，线是同样宽的正态分布，纵轴每格十倍。伸出线外的就是极端日子；USO 的大多在 2020 年春天，黄金的散在各年。

# %%
nb.histograms(data.day[["USO", "UNG", "GSG", "GLD"]], "一天的涨跌相当于平时波动的几倍")

# %% [markdown]
# ## 5. 和物价
# 看什么：先看过去十二个月的物价涨幅和同一段时间的基金收益是不是同起同落（表里另列只算到 2020 年的数：国债的反向关系几乎全来自 2021 年以后），再看物价涨得快的月份里谁好谁坏。都是同时发生的事。每只先减去短期国债利息、调到同样波动，才好比较。

# %%
cpi = E.month_last(E.fred("CPIAUCSL"))
yoy = (100 * (cpi / cpi.shift(12) - 1)).rename("cpi")
twelve = 100 * (np.exp(np.log1p(data.month).rolling(12).sum()) - 1)
both = twelve[FUNDS + AGAINST].loc[pd.Period(START, "M") + 11 :].join(yoy).dropna()
nb.names({**NAMES, "cpi": "物价同比涨幅"})
by_day = both.set_axis(both.index.to_timestamp("M"))
nb.panels(by_day[["cpi"]], "物价比一年前涨了多少", "%", columns=1)
nb.panels(by_day[["GSG", "GLD"]], "过去十二个月的收益", "%", columns=2)
nb.table(
    pd.DataFrame(
        {
            "全部": both[FUNDS + AGAINST].corrwith(both["cpi"]),
            "只到 2020 年": both.loc[:"2020-12", FUNDS + AGAINST].corrwith(
                both.loc[:"2020-12", "cpi"]
            ),
        }
    ),
    digits=2,
    caption=f"十二个月收益和物价涨幅的相关（{len(both)} 个月，互相重叠）",
)

above = r.sub(cash, axis=0)
by_day_vol = data.day.loc[START:, r.columns].sub(
    data.cash_day.loc[START:], axis=0
).std() * np.sqrt(
    252
)  # 波动按每日收益算，和页面一样
even = above * VOL / by_day_vol
band = pd.cut(
    yoy.reindex(even.index),
    [-np.inf, *CPI_CUTS, np.inf],
    labels=[
        f"低于 {CPI_CUTS[0]}%",
        f"{CPI_CUTS[0]}% 到 {CPI_CUTS[1]}%",
        f"高于 {CPI_CUTS[1]}%",
    ],
)
nb.bars(
    1200 * even.groupby(band, observed=True).mean().T,
    "同一个月的收益按物价涨幅分组，折成一年",
    "%",
)
nb.table(band.value_counts().rename("月数").to_frame(), caption="每组几个月", digits=0)

# %% [markdown]
# ## 6. 股票最差的月份
# 看什么：同一个月里别的东西怎么样，都调到同样波动。平均和中位数差得远，说明靠个别月份。

# %%
spy = r["SPY"]
bad = even[spy <= spy.quantile(WORST)]
keep = ~((bad.index >= WITHOUT[0]) & (bad.index <= WITHOUT[1]))
nb.bars(
    pd.DataFrame(
        {
            "平均": 100 * bad.mean(),
            "中位数": 100 * bad.median(),
            "平均，去掉 2020 年春": 100 * bad[keep].mean(),
        }
    ),
    f"股票最差的 {len(bad)} 个月",
    "%",
)

# %% [markdown]
# ## 7. 每一年
# 看什么：没有调整波动的原始收益。商品的好年份很集中。

# %%
nb.heat(
    100 * pd.DataFrame({t: data.month[t].loc["2008":].add(1).groupby(lambda p: p.year).prod() - 1 for t in FUNDS + AGAINST}),  # fmt: skip
    "每年收益（%），2025 年到九月",
    digits=0,
    height=620,
)

# %% [markdown]
# ## 8. 什么时候近月比下个月贵
# 看什么：每年 12 个月底里有几成是“近月更贵”（缺货的样子）。原油连着几年有、连着几年没有；天然气零零散散，多在冬天。这里只数它出现了多少次，不看之后的收益：那是已经做完的测试。

# %%
seen = E.signal(data)
share = pd.DataFrame(
    {
        "原油": pd.Series(seen["CL"]["by_year"]),
        "天然气": pd.Series(seen["NG"]["by_year"]),
    }
).loc["1994":]
nb.bars(100 * share, "近月更贵的月底占几成", "%", digits=0, labels=False)
