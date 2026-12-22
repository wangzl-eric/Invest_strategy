# flake8: noqa: E402
"""IDEA-072: the rank inside each asset class, computed again cell by cell (G267, 2026-12-22).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-03_eda_idea072_momentum_within_class`` builds
``eda.ipynb`` from these cells and runs them. Same-time description only: nothing a fund did later is read against
anything known before, no look is run, nothing is written. The calculations are imported from ``within.py``.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

# %% [markdown]
# # 类别内的动量：自己动手看
#
# 页面是结论，这一本让你换一类、换一个月末，看谁是赢家、它们带多少市场风险。改了参数那一格，从那里往下按 Shift+Enter。
#
# 只做描述：不看任何一只基金之后涨了多少。看那个是“偷看收益”，这张卡的两次额度已经用完。

# %% [markdown]
# ## 1. 参数
# `CLASS` 是六类之一：`equity_us_sector_theme`、`equity_international`、`equity_us_broad_style`、`commodities`、
# `rates`、`credit`。`MONTH` 是要看的月末。

# %%
import os

import pandas as pd

import within  # isort: skip

# 基金名单按研究库根目录的相对路径读取
os.chdir(ROOT)

CLASS = "rates"
MONTH = "2020-04-30"

m = within.load()
names = within.members(m.cls)[CLASS]
pd.DataFrame(
    {
        "基金数": [len(names)],
        "第一天": [m.ret.index[0].date()],
        "最后一天": [m.ret.index[-1].date()],
    }
)

# %% [markdown]
# ## 2. 这一个月末，类内名次是什么
# 12-1 收益、类内名次分（高是赢家），以及过去一年对 SPY 和 IEF 的敏感度。

# %%
t = max(x for x in m.ends if x <= pd.Timestamp(MONTH))
row = pd.DataFrame(
    {
        "12-1 收益": m.mom.loc[t, names],
        "类内名次分": m.z.loc[t, names],
        "对 SPY 敏感度": within.beta_to(m.ret, m.ret["SPY"], 252).loc[t, names],
        "对 IEF 敏感度": within.beta_to(m.ret, m.ret["IEF"], 252).loc[t, names],
    }
).dropna(subset=["12-1 收益"])
print(f"月末 {t.date()}")
row.sort_values("12-1 收益", ascending=False).style.format(
    {
        "12-1 收益": "{:+.1%}",
        "类内名次分": "{:+.2f}",
        "对 SPY 敏感度": "{:.2f}",
        "对 IEF 敏感度": "{:.2f}",
    }
)

# %% [markdown]
# ## 3. 名次和敏感度的相关，一年一年看
# 利率类默认看对 IEF 的敏感度，其余看 SPY。正数：赢家敏感度高；负数：赢家敏感度低。

# %%
bench = "IEF" if CLASS == "rates" else "SPY"
beta = within.beta_to(m.ret, m.ret[bench], 252).loc[m.ends, names]
z = m.z[names]
corr = z.rank(axis=1).corrwith(beta.where(z.notna()).rank(axis=1), axis=1).dropna()
corr.groupby(corr.index.year).mean().round(2).to_frame(f"和对 {bench} 敏感度的相关")

# %% [markdown]
# ## 4. 事先定的九条，结果是什么

# %%
pd.read_json(HERE / "eda_results.json")[["check", "link", "status"]]
