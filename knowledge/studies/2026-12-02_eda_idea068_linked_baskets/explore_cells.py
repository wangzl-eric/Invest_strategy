# flake8: noqa: E402
"""IDEA-068: a fund and its linked funds, computed again cell by cell (G266, 2026-12-22).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-02_eda_idea068_linked_baskets`` builds ``eda.ipynb``
from these cells and runs them. Same-time description only: nothing a fund did later is read against anything known
before, no look is run, nothing is written. The calculations are imported from ``linked.py`` and ``survey.py``.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

# %% [markdown]
# # 关联的篮子：自己动手看
#
# 页面是结论，这一本让你换一只基金、换一个月末，看它的 5 只关联是谁、差了多少。改了参数那一格，从那里往下按 Shift+Enter。
#
# 只做描述：不看任何一只基金之后涨了多少。看那个是“偷看收益”，这张卡的两次额度已经用完。

# %% [markdown]
# ## 1. 参数
# `FUND` 是要看的基金，`END` 是数据截止日（只能往早改），`MONTH` 是要看的月末。

# %%
import numpy as np
import pandas as pd

import linked  # isort: skip
import survey  # isort: skip

END = "2025-09-30"
FUND = "KIE"
MONTH = "2020-04-30"

m = linked.load(END)
pd.DataFrame(
    {
        "基金数": [len(linked.UNIVERSE)],
        "第一天": [m.ret.index[0].date()],
        "最后一天": [m.ret.index[-1].date()],
    }
)

# %% [markdown]
# ## 2. 这一个月末，它的关联是谁，差了多少

# %%
t = max(x for x in m.links if x <= pd.Timestamp(MONTH))
members = m.links[t].get(FUND, [])
r21 = m.r21.loc[t]
row = pd.DataFrame({"最近 21 天收益": r21[[FUND] + members]}).rename(
    index={FUND: f"{FUND}（自己）"}
)
print(f"月末 {t.date()}：{FUND} 和它的关联基金")
row.style.format("{:+.1%}")

# %% [markdown]
# ## 3. 窗口越长相关越高吗
# 把 1、5、10、21 天的收益加在一起算这只基金和它（上一个月末选好的）关联篮子的相关。消息要几天才传到的话，数字应该往上爬。

# %%
ex = survey.ex_ante_linked(m)
own = m.ret[FUND]
peer = ex[FUND]
both = pd.concat([own, peer], axis=1, keys=["own", "linked"]).dropna()
out = {}
for k in (1, 2, 3, 5, 10, 21):
    b = linked.blocks(both.to_numpy(), k)
    out[k] = np.corrcoef(b[:, 0], b[:, 1])[0, 1]
pd.DataFrame({"相关": pd.Series(out)}).rename_axis("几天一段").style.format("{:.3f}")

# %% [markdown]
# ## 4. 事先定的九条，结果是什么

# %%
pd.read_json(HERE / "eda_results.json")[["check", "link", "status"]]
