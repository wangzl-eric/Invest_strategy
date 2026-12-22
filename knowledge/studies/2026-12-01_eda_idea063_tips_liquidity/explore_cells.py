# flake8: noqa: E402
"""IDEA-063: TIPS against nominal Treasuries, cell by cell (G268, 2026-12-22).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-01_eda_idea063_tips_liquidity`` builds
``eda.ipynb`` from these cells and runs them. Same-time description only: nothing a fund did after a cheap month is
computed, no look is run, nothing is written. The calculations are imported from ``survey.py``.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

# %% [markdown]
# # 通胀保值债：自己动手看
#
# 页面是结论，这一本让你换基金、换时间段、换一段抛售自己看。改了参数那一格，从那里往下按 Shift+Enter。
#
# 只做描述：不看“便宜”之后涨了多少。那是偷看收益，这张卡一次也没看。

# %% [markdown]
# ## 1. 参数
# `FUND` 可选 TIP、IEF、TLT、SPY、HYG、EEM、GLD、USO；`START`、`END` 是看的时间段（到 2025-09）；`SQUEEZE` 是
# `2008-2009` 或 `2020`。

# %%
import os

import pandas as pd
import plotly.express as px

import survey  # isort: skip

# 宏观事件表按研究库根目录的相对路径读取
os.chdir(ROOT)

FUND = "SPY"
START, END = "2022-01", "2025-09"
SQUEEZE = "2008-2009"

panel = survey.load_etf_panel(survey.FUNDS, start="2003-12-01", clock=survey.CLOCK)
ret = panel["ret"]
yields = survey.obs_dated(
    survey.load_fred(
        ["DGS10", "DFII10", "T10YIE"], start="2003-01-01", clock=survey.CLOCK
    )
)
day = pd.DataFrame(
    {"名义": yields["DGS10"], "实际": yields["DFII10"], "补偿": yields["T10YIE"]}
).dropna()
month_end = day.groupby(day.index.to_period("M")).last()
total = (1 + ret.fillna(0)).groupby(ret.index.to_period("M")).prod() - 1
total.loc[START:END, [FUND]].join(month_end.diff()).tail()

# %% [markdown]
# ## 2. 这只基金跟实际利率走多少
# 当月回报（%）对当月实际利率和通胀补偿变化（百分点）的回归。`b_real` 是实际利率升 1 个点时它平均涨跌百分之几。

# %%
x = month_end.diff()[["实际", "补偿"]].rename(columns={"实际": "real", "补偿": "be"})
survey.monthly_reg(total[FUND].loc[START:END] * 100, x.loc[START:END])

# %% [markdown]
# ## 3. 一段抛售里三条利率怎么走
# 相对第一天的变化。

# %%
window = day.loc[slice(*survey.SQUEEZES[SQUEEZE])]
px.line(window - window.iloc[0], labels={"value": "百分点", "index": "", "variable": ""})

# %% [markdown]
# ## 4. 2026-12-01 事先定的九条，结果是什么

# %%
pd.read_json(HERE / "eda_results.json")[["check", "link", "status"]]
