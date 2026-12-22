# flake8: noqa: E402
"""IDEA-069: the calendar score of one fund, computed again cell by cell (G269, 2026-12-22).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-02_eda_idea069_calendar_seasonality`` builds
``eda.ipynb`` from these cells and runs them. The score and description only: nothing a fund did later is read against
anything known before, no look is run, nothing is written. The calculations are imported from ``season.py``.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

# %% [markdown]
# # 日历季节性：自己动手看
#
# 页面是结论，这一本让你换一只基金、换一个月末，看它的得分是怎么来的。改了参数那一格，从那里往下按 Shift+Enter。
#
# 只看得分本身：不看任何一只基金之后涨了多少。看那个是“偷看收益”，这张卡的两次额度已经用完。

# %% [markdown]
# ## 1. 参数
# `FUND` 是要看的基金，`END` 是数据截止日（只能往早改），`MONTH_END` 是要看的月末。

# %%
import numpy as np
import pandas as pd

import checks  # isort: skip

END = "2025-09-30"
FUND = "SPY"
MONTH_END = "2021-02-26"

ctx = checks.build_context(END)
season = checks.season

# %% [markdown]
# ## 2. 这只基金这一天的得分是怎么加起来的
# 每一行是一个往年：同一日期之后 21 个交易日的收益。最后一行是它们的平均，减掉平时的平均，就是得分。

# %%
logp = np.log(ctx.tr[FUND])
i = logp.index.get_loc(pd.Timestamp(MONTH_END))
n = int(season.years_used(ctx.tr).loc[MONTH_END, FUND])
same = pd.Series(
    {
        logp.index[i - k * season.YEAR].date(): logp.iloc[
            i - k * season.YEAR + season.WIN
        ]
        - logp.iloc[i - k * season.YEAR]
        for k in range(1, n + 1)
    }
)
score = ctx.s["Z"].loc[MONTH_END, FUND]
print(
    f"往年数 {n}，同期平均 {same.mean():+.2%}，平时平均 {same.mean() - score:+.2%}，得分 {score:+.2%}"
)
(same * 100).round(2).to_frame("同期 21 日收益（%）")

# %% [markdown]
# ## 3. 同一天 77 只基金的得分，和错开三个月的对照

# %%
row = (
    pd.DataFrame({k: ctx.s[k].loc[MONTH_END] for k in ("Z", "early", "late")})
    .dropna()
    .sort_values("Z")
)
print((row.std() * 100).round(2).to_string())
pd.concat([row.head(5), row.tail(5)]) * 100

# %% [markdown]
# ## 4. 这只基金每个月份和别的月份是否一样（训练期到 2021 年底，扣掉当月全体平均）

# %%
p = checks.month_effects(ctx.ret)
print(
    f"{FUND} 的 p 值 {p.get(FUND, float('nan')):.2f}；77 只里小于 0.05 的有 {(p < 0.05).sum()} 只"
)

# %% [markdown]
# ## 5. 离散度比值随时间

# %%
season.spread_ratio(ctx.s).ratio.rolling(12).median().plot(
    figsize=(9, 3), title="score spread / placebo spread"
)
