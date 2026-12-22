# flake8: noqa: E402
"""The cards that nearly passed, one recorded run at a time (G233, 2026-12-22).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-22_near-miss-review`` builds ``eda.ipynb`` from
these cells and runs them. Recorded results only: no screen, no spec, no counted look, nothing written. The
calculations are imported from ``near_miss.py``, so that the notebook and the page cannot drift apart.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

# %% [markdown]
# # 差一点没过的卡：换一个运行看
#
# 页面是结论，这一本是让你换一张卡、换分段看的。全部从本机记录下来的运行结果现算：改了第 1 节，从那里往下按 Shift+Enter；全部重来点菜单 Run → Run All Cells。
#
# 只做描述：按日期切开一本记录下来的账不是新检验，切出来的结果不能当成筛选结论。

# %% [markdown]
# ## 1. 选哪个运行
# `RUN` 改成下面表里的任意一个名字；`SPLITS` 是分段的起止日期，可以随便改。

# %%
import numpy as np
import pandas as pd

from knowledge.shared.eda import explore_nb as nb

import near_miss as M  # isort: skip

pd.DataFrame(
    [(run, card, zh) for run, (card, _, zh, _) in M.CARDS.items()],
    columns=["run", "卡", "做法"],
).set_index("run")

# %%
RUN = "cond_trend_gate_6040_equity_leg"
SPLITS = [
    ("到 2007-09", None, "2007-09-30"),
    ("2007-10 到 2009-03", "2007-10-01", "2009-03-31"),
    ("2009-04 到 2012", "2009-04-01", "2012-12-31"),
    ("2013 到 2019", "2013-01-01", "2019-12-31"),
    ("2020 到 2021", "2020-01-01", "2021-12-31"),
    ("2022 到末尾", "2022-01-01", None),
]
s = M.series(RUN)
nb.names({"book": "这本账", "alt": "同样波动的朴素对照", "adv": "累计领先（对数点）"}, colors={})

# %% [markdown]
# ## 2. 两本账和领先
# 领先是每天的对数收益差（乘一百记成对数点）逐日相加；对照 = k × 朴素做法 + (1 − k) × 现金，k 让两本账波动一样。

# %%
growth = pd.DataFrame(
    {"book": (1 + s["book"]).cumprod(), "alt": (1 + s["alt"]).cumprod()}
)
nb.lines(growth, "1 元的增长", "元", height=320, digits=2)
nb.lines(s["adv"].cumsum().to_frame("adv"), "累计领先", "对数点", height=260, digits=1)

# %% [markdown]
# ## 3. 分段和逐年

# %%
nb.table(
    pd.DataFrame(
        [
            (label, s["adv"][a:b].sum(), len(s["adv"][a:b]) / 252)
            for label, a, b in SPLITS
        ],
        columns=["时段", "领先（对数点）", "年数"],
    ).set_index("时段"),
    digits=1,
)

# %%
nb.table(
    s["adv"].groupby(s["adv"].index.year).sum().to_frame("领先（对数点）").rename_axis("年"),
    digits=1,
)

# %% [markdown]
# ## 4. 夏普、回撤、Calmar、尾部
# 把 `SINCE` 改成任意日期，看两本账的前后关系变不变。

# %%
SINCE = "2009-04-01"
spy = M.spy_index()
rows = {}
for name, start in (("全期", None), (f"从 {SINCE} 起", SINCE)):
    for key, label in (("book", "这本账"), ("alt", "朴素对照")):
        rows[f"{name}：{label}"] = M.stats(s[key][start:], s["rf"], spy)
nb.table(pd.DataFrame(rows).T.astype(float), digits=2)
