# flake8: noqa: E402
"""Currency carry, the exploration of G244 in cells (2026-12-22).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-22_exploration_currency-carry`` builds ``eda.ipynb``
from these cells and runs them. Description only: no screen and no trial; no return sorted by the gap beyond the two places the
plan names. The per-currency split counts as one look used (the card says why). The calculations are imported from ``currency_carry.py``, so the notebook and the page cannot drift apart.
What is computed from CME settles is not saved into the committed notebook: the saved output says so, and the numbers
appear when the cell is run on the owner's Mac.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 货币利差赚的是什么钱（可以动手的版本）
#
# 页面是结论，这一本是让你自己改参数看的。每一格都从本机数据湖现算：改了参数，按 Shift+Enter 重算这一格；全部重来点菜单 Run → Run All Cells。在这里改参数不会改动页面用的文件。
#
# 8 个货币期货对美元，2010 年 6 月到 2025 年 9 月。只做描述：不按利差排序去算下一个月赚多少，那要所有者先同意。
#
# 公开保存的这一份里，凡是从 CME 结算价算出来的结果都不显示；在所有者的 Mac 上运行就能看到。CFTC 的持仓和 OECD 的利率可以直接显示。

# %%
import os
import tempfile

import pandas as pd
from IPython.display import display

from knowledge.shared.eda import withheld

sys.path.insert(0, str(HERE))
import currency_carry as C  # 和页面是同一份计算

C.DATA = pathlib.Path(tempfile.mkdtemp())  # 本笔记本的中间文件写到临时目录
PUBLIC = os.environ.get(withheld.PUBLIC_BUILD) == "1"


def show(make, what):
    """算出来再显示；公开保存的版本里只写一行说明。"""
    if PUBLIC:
        print(f"{withheld.MARK}{what}：由 CME 的结算价算出，公开副本里不显示；在这台 Mac 上运行本格可见。")
    else:
        display(make())


# %% [markdown]
# ## 1. 可以改的参数
# 改完这一格，从这里往下重跑。

# %%
C.TRAIN_END = "2021-12-31"  # 训练期最后一天
C.PAY_LINE = 0.02  # 利差至少多大才算“有得赚”（每年）
WORST = 0.05  # 股市最差的多大比例交易日

# %% [markdown]
# ## 2. 利差有多大
# 每个月底，利率最高的三种货币减最低的三种（年化）。“达线比例”是训练期里利差不低于上面那条线的月份占比。

# %%
show(
    lambda: pd.DataFrame(
        {k: v for k, v in C.link_a().items() if k in ("train", "later")}
    ),
    "各期利差",
)

# %% [markdown]
# ## 3. 期货里的利差和公开利率对得上吗
# 下表只用公开利率：各国 3 个月利率减美国 3 个月国库券，每年多少个百分点。

# %%
raw = C.fred("DTB3", *[f"IR3TIB01{c}M156N" for c in C.OECD.values()])
month = raw.groupby(raw.index.to_period("M")).mean()
public = pd.DataFrame(
    {C.NAMES[r]: month[f"IR3TIB01{c}M156N"] - month["DTB3"] for r, c in C.OECD.items()}
)
public = public.loc["2010-06":"2025-09"]
cut = pd.Period(C.TRAIN_END, "M")
display(
    pd.DataFrame(
        {"训练期": public.loc[:cut].mean(), "之后": public.loc[cut + 1 :].mean()}
    ).round(2)
)

# %%
show(
    lambda: pd.DataFrame(C.check_rates()).T[
        ["months", "correlation", "mean_difference"]
    ],
    "期货利差和公开利率的对照",
)

# %% [markdown]
# ## 4. 谁站在哪一边
# CFTC 每周持仓：净持仓占未平仓量的百分比，全期平均。正数是做多该货币。

# %%
pos = C.cot()
net = pos.groupby("root")[["lev", "dealer", "am"]].mean() * 100
net.index = [C.NAMES[r] for r in net.index]
display(net.rename(columns={"lev": "杠杆基金", "dealer": "交易商", "am": "资管"}).round(1))

# %%
show(lambda: pd.DataFrame(C.link_b()["all"]).T, "每周“利差高低”和“持仓多少”的排序相关")

# %% [markdown]
# ## 5. 股市最差的那些天
# 用上个月底的利差分组，看标普最差的那些交易日里两组当天的平均涨跌。

# %%
show(
    lambda: pd.DataFrame(
        {
            k: v
            for k, v in C.link_c(WORST).items()
            if k in ("all", "first_half", "second_half")
        }
    ),
    "股市最差交易日里两组货币的涨跌",
)

# %% [markdown]
# ## 6. 每种货币各自：收到的利差和汇率变动
# 百分比，每年。“收到”是持有期货拿到的利差，“汇率”是其余部分。这里不按利差高低排序。

# %%
show(
    lambda: pd.concat(
        {k: pd.DataFrame(v).T * 100 for k, v in C.split().items()}, axis=1
    )
    .rename(index=C.NAMES)
    .round(1),
    "各货币的分解",
)

# %% [markdown]
# ## 7. 这个排序有多爱变，像不像动量

# %%
show(
    lambda: pd.Series(
        {k: v for k, v in C.persistence().items() if not isinstance(v, dict)}
    ),
    "排序的稳定性和动量",
)
