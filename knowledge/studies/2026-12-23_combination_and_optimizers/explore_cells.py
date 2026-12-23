# flake8: noqa: E402
"""Mixes of saved books, one member at a time (G281, 2026-12-23).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-23_combination_and_optimizers`` builds ``eda.ipynb``
from these cells and runs them. Saved series only: no screen, no spec, nothing written. The calculations come from
``study.py``, so that the notebook and the page cannot drift apart.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

# %% [markdown]
# # 第二个策略和优化器：换一个成员、换一个份额看
#
# 页面是结论，这一本是让你自己换着看的。全部从本机存下来的日收益现算。改了第 1 节，从那里往下按 Shift+Enter；全部重来点菜单 Run → Run All Cells。
#
# 只做描述：换着看出来的“最好”有运气的成分，不能当成检验结果。

# %% [markdown]
# ## 1. 选成员和份额
# `NEW` 可以是 `paper`（开关动量只做多，纸面）、`ls`（开关动量多空）、`SPY`、`M-020`（不减仓的底仓）；`SHARE` 是给它的风险份额；`WAY` 是定大小用的波动：`all past`、`3 years`、`1 year`、`fixed`（事后）。

# %%
import json

import pandas as pd

from knowledge.shared.eda import explore_nb as nb

import study as S  # isort: skip

NEW = "paper"
SHARE = 0.10
WAY = "all past"
P = S.Past(S.series())
nb.names({"base": "M-010 底仓单独", "mix": "底仓加新成员"}, colors={})

# %% [markdown]
# ## 2. 混合前后，2006-09 到 2025-09
# 都放到同样 10% 波动，已扣掉现金利息；回撤只看月末，每天看会更深。

# %%
base = P.mix({"M-010": 1.0}, WAY)
mix = P.mix({"M-010": 1 - SHARE, NEW: SHARE}, WAY)
two = pd.DataFrame({"base": S.ten(base), "mix": S.ten(mix)})
pd.DataFrame(
    {
        "夏普": {k: S.sharpe(v) for k, v in two.items()},
        "最大回撤（月末）": {k: S.drawdown(v) for k, v in two.items()},
        "差别的 t 值": {"mix": S.gap_t(mix, base)},
    }
).round(3)

# %% [markdown]
# ## 3. 每一段时间分开看
# 一段好、另一段坏，说明好处不稳。

# %%
pd.DataFrame(
    {
        p: {k: S.sharpe(v[a:b]) for k, v in two.items()}
        for p, (a, b) in S.PERIODS.items()
    }
).round(2)

# %% [markdown]
# ## 4. 份额从 0 到一半

# %%
curve = {s: S.sharpe(P.mix({"M-010": 1 - s, NEW: s}, WAY)) for s in S.SHARES}
pd.Series(curve, name="夏普").round(3).to_frame().T

# %% [markdown]
# ## 5. 八种分法，换一组成员看
# 读存好的结果，不重算。`SET`：`a` 开关动量两种加两本底仓，`a3` 去掉多空那种，`b` 大组（每张卡一个信号，做多和多空都要，加两本底仓），`b1` 大组里每张卡一个，`c` 五类资产。

# %%
SET, LOOK, RESET = "a", 3, "monthly"
rows = pd.DataFrame(
    json.loads((HERE / "results.json").read_text())["optimizers"]["rows"]
)
pick = rows[
    (rows["set"] == SET)
    & (rows["look"] == LOOK)
    & (rows["reset"] == RESET)
    & (rows["size"] == "units")
]
pick.pivot(index="method", columns="sample", values=["sharpe", "t"]).round(2)
