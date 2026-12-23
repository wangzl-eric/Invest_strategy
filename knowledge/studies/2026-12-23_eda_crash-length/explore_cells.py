# flake8: noqa: E402
"""IDEA-009 in cells: the falls and what each protection did over the same days, computed again, with parameters.

2026-12-23: session explore-idea009 (goal G279). ``python -m knowledge.shared.eda notebook <folder>`` builds ``eda.ipynb``
from these cells. Description only: no look, nothing written, no date before 1993 or after 2025-09-30. The rules (a fall,
the days of each book, the scaling) are imported from ``crash_length.py``, so the notebook and the page cannot drift apart.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 股市跌得越久，保护赚得越多吗（可以动手的版本）
#
# 页面是结论，这一本是让你自己拨参数看的。每一格都从本机数据湖和存下来的组合收益现算：改了参数，按 Shift+Enter 重算；全部重来点菜单 Run → Run All Cells。
#
# 只做描述：高点和低点是事后才知道的，它们只用来圈出日子，不是信号；这里没有任何一格拿某天的状态去看以后的收益。

# %% [markdown]
# ## 1. 可以改的参数
# 改完这一格，从这里往下重跑。

# %%
import numpy as np
import pandas as pd

from knowledge.shared.eda import explore_nb as nb

sys.path.insert(0, str(HERE))
import crash_length as C

END = "2025-09-30"  # 最晚 2025-09-30
FAST = 63  # 不超过这么多个交易日算短跌
SLOW = 127  # 不少于这么多个交易日算长跌
SHOW = ["IEF", "TLT", "GLD", "USD", "slow", "faster"]  # 要看的保护
DROP = None  # 去掉哪一次下跌再算，例如 "2022-01-03"；None = 都留着

nb.names(
    {
        **C.NAMES,
        "SPY": "标普 500",
        "sessions": "交易日数",
        "depth": "跌幅 %",
        "fast": "短跌",
        "middle": "中等",
        "slow_fall": "长跌",
        "gap": "长跌减短跌",
        "rank": "和长度的次序相关",
    }
)
C.FAST, C.SLOW = FAST, SLOW
d = C.load(END)
k = C.multiples(d)
rows = [C.one_fall(d, f, k) for f in d.falls]
used = [r for r in rows if r["vol10"]["slow"] is not None and r["high"] != DROP]
nb.table(
    pd.DataFrame(
        {
            "低点": [r["low"] for r in rows],
            "sessions": [r["sessions"] for r in rows],
            "depth": [r["depth"] for r in rows],
            "类别": [
                {"fast": "短跌", "middle": "中等", "slow": "长跌"}[r["kind"]] for r in rows
            ],
        },
        index=[r["high"] for r in rows],
    ),
    caption="1993 年以来标普 500 从一年高点跌掉 10% 以上的每一次（总回报，按高点日期）",
)

# %% [markdown]
# ## 2. 同一段日子，每种保护赚了多少
# 每一行是一次下跌。所有保护都放大或缩小到一年 10% 的波动，减去现金利息，这样才能放在一起比。
#
# 看两列趋势：在最长的三次（2007、2015、2022）是正的，在 2018 年 1 月和 2025 年是负的。国债那两列看不出长短的规律，只有 2022 年特别差。

# %%
pay = pd.DataFrame(
    {c: [r["vol10"][c] for r in used] for c in SHOW},
    index=[f"{r['high'][:7]}（{r['sessions']} 天）" for r in used],
)
nb.heat(pay, "每次下跌里各种保护的收益（%，10% 波动，减现金）", limit=35)

# %% [markdown]
# ## 3. 长和短差多少，去掉一次会怎样
# 长跌平均减短跌平均。趋势和美元为正，但原因不同：美元从第一天就涨，趋势要等转身；国债在零附近，去掉 2022 年或 2007 年那次就会换方向。把上面的 `DROP` 改成 "2022-01-03" 再跑一遍就能看到。

# %%
claims = pd.DataFrame({c: C.gap(used, c) for c in SHOW}).T
claims = claims.rename(columns={"slow": "slow_fall"})
nb.bars(
    claims[["slow_fall", "middle", "fast"]],
    "三类下跌里的平均收益（%，10% 波动，减现金）",
    unit="%",
)
nb.table(
    claims[["slow_fall", "middle", "fast", "gap", "rank"]],
    digits={"rank": 2, "slow_fall": 1, "middle": 1, "fast": 1, "gap": 1},
)

# %% [markdown]
# ## 4. 规则什么时候才转过来
# 每次下跌里，趋势组合手里的股票从净多变成净空，用了多少个交易日。空格表示直到最低点都没有转。

# %%
turns = pd.DataFrame(
    {
        "sessions": [r["sessions"] for r in used],
        "slow": [r["books"]["slow"]["turn_held"] for r in used],
        "faster": [r["books"]["faster"]["turn_held"] for r in used],
    },
    index=[r["high"] for r in used],
).astype(float)
nb.table(turns, digits=0, caption="从高点到股票仓位转为净空的交易日数")

# %% [markdown]
# ## 5. 慢趋势组合的收益从哪类资产来
# 每根柱子把一次下跌里的收益拆成几类资产。2015 和 2022 年的大头是能源、铜和农产品，不是做空股票。

# %%
parts = pd.DataFrame(
    [r["books"]["slow"]["classes_vol10"] for r in used],
    index=[r["high"] for r in used],
)
nb.names(
    {**C.NAMES, "SPY": "标普 500"},
    colors=dict(zip(parts.columns, nb.SLOTS)),
)
nb.stack(parts, "慢趋势组合在每次下跌里的收益，按资产拆开（百分点，10% 波动）")
nb.table(parts)

# %% [markdown]
# ## 5b. 转身值多少
# 假如从见顶那天起仓位一动不动，同样这些日子会怎样。真实收益减去它，就是转身值多少：2007 和 2022 年两次很大，短跌里几乎是零，2015 年也是零（做空油和农产品的仓位在见顶以前就有了）。

# %%
second = C.second_look(d, used, k)["falls"]
still = pd.DataFrame(
    {
        "真实": {h: x["total"] for h, x in second.items()},
        "一动不动": {h: x["all_already_held"] for h, x in second.items()},
        "其中能源、铜和农产品": {h: x["goods_already_held"] for h, x in second.items()},
    }
)
still["转身值多少"] = still["真实"] - still["一动不动"]
nb.table(still, digits=1, caption="慢趋势组合，百分点，10% 波动，每天的收益直接相加")

# %% [markdown]
# ## 6. 国债：看不出长短的规律，更像是看原因
# 每次下跌里 10 年期利率变了多少（基点，一个基点是万分之一），旁边是下跌开始那个月的通胀。

# %%
cause = pd.DataFrame(
    {
        "sessions": [r["sessions"] for r in rows],
        "通胀 %": [r["cpi"] for r in rows],
        "10 年利率变化（基点）": [r["yields_bp"]["DGS10"] for r in rows],
    },
    index=[r["high"] for r in rows],
)
nb.table(cause, digits={"通胀 %": 1, "10 年利率变化（基点）": 0})

# %% [markdown]
# ## 7. 日收益的分布
# 横轴是几个标准差，竖轴是天数（对数刻度）。黑线是同样宽窄的正态分布该有的天数，柱子伸到黑线外面的部分就是肥尾。

# %%
nb.names(C.NAMES)
nb.histograms(
    d.ex.loc[C.COMMON[0] : C.COMMON[1], SHOW], "各种保护的日收益分布", span=8, columns=3
)

# %% [markdown]
# ## 8. 大跌以外的日子付出多少
# 把一年 10% 波动下的平均收益，分成大跌里面的日子和其他日子（都折成一年）。

# %%
cost = pd.DataFrame(C.outside(d, rows, k)).T.loc[SHOW + ["SPY"], ["inside", "outside"]]
cost.columns = ["大跌里面", "其他日子"]
nb.names({**C.NAMES, "SPY": "标普 500"})
nb.bars(cost, "一年平均收益（%，10% 波动，减现金）", unit="%")
