# flake8: noqa: E402
"""IDEA-070: the winners-minus-losers spread and its on/off state, computed again month by month (G270, 2026-12-23).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-02_eda_idea070_factor_momentum_gate`` builds
``eda.ipynb`` from these cells and runs them. The state and description only: nothing a fund did after a month-end is
read against anything known at it, no look is run, nothing is written. The calculations are imported from
``spread.py``.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

# %% [markdown]
# # 动量停一停：自己动手看
#
# 页面是结论，这一本让你换一个月末，看开关是怎么定出来的。改了参数那一格，从那里往下按 Shift+Enter。
#
# 只看开关本身：不看任何一只基金在月末之后涨了多少。看那个是“偷看收益”，这张卡的两次额度已经用完。

# %% [markdown]
# ## 1. 参数
# `END` 是数据截止日（只能往早改），`MONTH_END` 是要看的月末。

# %%
import numpy as np
import pandas as pd

import checks  # isort: skip

END = "2025-09-30"
MONTH_END = "2009-04-30"

ctx = checks.build_context(END)
spread = checks.spread

# %% [markdown]
# ## 2. 这个月末的开关是怎么定的
# 先按**上个月末**的 12-1 动量把基金排名，取最高和最低的三分之一；再看这两组**过去 21 天**各涨了多少。赢家组涨得多就是“开”。

# %%
m = pd.Timestamp(MONTH_END)
top, bottom = ctx.members[m]
month = ctx.tr.pct_change(21, fill_method=None).loc[m]
print(f"名字数 {int(ctx.tab.n[m])}，每组 {int(ctx.tab.k[m])} 只")
print(f"赢家组平均 {month[top].mean():+.2%}，输家组平均 {month[bottom].mean():+.2%}")
print(f"差 F = {ctx.tab.F[m]:+.2%}，开关 {'开' if ctx.tab.G[m] == 1 else '关'}")
pd.DataFrame(
    {
        "赢家组": pd.Series(month[top].sort_values().to_numpy() * 100),
        "赢家代码": pd.Series(month[top].sort_values().index),
        "输家组": pd.Series(month[bottom].sort_values().to_numpy() * 100),
        "输家代码": pd.Series(month[bottom].sort_values().index),
    }
).round(2)

# %% [markdown]
# ## 3. 最差的十个月，和当时大盘在做什么

# %%
worst = ctx.tab.F.sort_values().head(10)
pd.DataFrame(
    {
        "价差 %": worst * 100,
        "大盘当月 %": ctx.mkt.spy_month[worst.index] * 100,
        "大盘过去一年 %": ctx.mkt.spy_year[worst.index] * 100,
    }
).round(1)

# %% [markdown]
# ## 4. 第一问：亏损月是不是只是大盘拐弯
# 按大盘过去一年涨或跌分两组，看价差和大盘当月回报的关系。

# %%
for up, name in ((True, "过去一年涨"), (False, "过去一年跌")):
    g = (ctx.mkt.spy_year > 0) == up
    x, y = ctx.mkt.spy_month[g], ctx.tab.F[g]
    beta = np.cov(x, y)[0, 1] / x.var()
    print(
        f"{name}：{g.sum()} 个月，关着 {(ctx.tab.G[g] == 0).mean():.0%}，"
        f"价差对大盘的斜率 {beta:+.2f}，解释 {np.corrcoef(x, y)[0, 1] ** 2:.0%}"
    )

# %% [markdown]
# ## 5. 关着的月份连成几段

# %%
lengths = spread.runs(ctx.tab.G == 0)
print(f"{len(lengths)} 段，平均 {np.mean(lengths):.2f} 个月，最长 {max(lengths)} 个月")
pd.Series(lengths).value_counts().sort_index().rename("段数").to_frame()

# %% [markdown]
# ## 6. 两次读取记下的结果（只读记录，不重算）

# %%
for look in ("P7-1", "P7-2"):
    rec = checks.recorded(look)
    print(
        look,
        f"排序相关 {rec['ic_mean']:+.4f}  t {rec['t']:.2f}  月数 {rec['n']}  账本第 {rec['ledger_id']} 行",
    )
