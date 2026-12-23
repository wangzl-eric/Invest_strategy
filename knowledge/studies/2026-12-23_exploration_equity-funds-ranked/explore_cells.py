# flake8: noqa: E402
"""The equity-fund exploration in cells (G279): the same series as the page, computed again, with parameters to change.

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-23_exploration_equity-funds-ranked`` builds
``eda.ipynb`` from these cells and runs them. Description only: every comparison is inside one month, no return after a
score is read, no recorded spec is evaluated again, no date after 2025-09-30. The rules (whole months, groups, best and
worst third, crises) are imported from ``exploration.py``, so that the notebook and the page cannot drift apart.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 股票基金互相比（可以动手的版本）
#
# 页面是结论，这一本是让你自己拨参数看的。改了参数，按 Shift+Enter 重算这一格；全部重来点菜单 Run → Run All Cells。
#
# 只做描述：强弱都按当月自己的涨跌分，不看分数之后的收益。六张卡早已测试过，这里只读当时存下来的分数，不重做测试。

# %% [markdown]
# ## 1. 可以改的参数
# 改完这一格，从这里往下重跑。表里先看一眼：每只基金从哪月开始、一年波动多大。

# %%
import numpy as np
import pandas as pd

from knowledge.shared.eda import explore_nb as nb

sys.path.insert(0, str(HERE))
import exploration as E  # the page's own rules: whole months, groups, thirds, crises

START = "2001-01"  # 最早 1996-04
END = "2025-09"  # 最晚 2025-09
FUNDS = E.COUNTRY  # 要比的基金；也可以换成 E.CORE（12 只核心）或 E.LONG（13 只最老的）
ROLL = 36  # 滚动相关用几个月
SHARE = 3  # 前几分之一、后几分之一：3 是三分之一，5 是五分之一
DROP_CRISES = False  # True：去掉 2008-09 到 2009-03、2020-02 到 2020-04

assert "1996-04" <= START < END <= "2025-09", "数据只到 2025-09"
MORE = {
    "wide": "最强减最弱",
    "pool": "整个池子",
    "median": "中位",
    "pc1": "一起涨跌占几成",
    "corr": "两两相关的平均",
}
nb.names({**MORE, **E.NAMES, **{g: g for g in E.GROUPS}})

D = E.load()
r = E.between(D["f"][FUNDS], START, END)
groups = E.between(D["groups"], START, END)
pool = E.between(D["pool"], START, END)
if DROP_CRISES:
    r, groups, pool = (E.without_crises(x) for x in (r, groups, pool))


def dated(x):
    """月份换成月底那一天，画图用。"""
    x = x.copy()
    x.index = x.index.to_timestamp(how="end").normalize()
    return x


nb.table(
    pd.DataFrame(
        {
            "从哪月起": {t: str(r[t].first_valid_index()) for t in FUNDS},
            "月数": r.notna().sum(),
            "一年波动%": r.std() * np.sqrt(12) * 100,
            "和池子的相关": r.corrwith(pool),
        }
    ),
    {"一年波动%": 0, "和池子的相关": 2},
)

# %% [markdown]
# ## 2. 它们有多像
# 看什么：颜色越深越像。只用所有基金都有数据的月份。

# %%
nb.heat(r.dropna().corr(), f"月收益的相关（{len(r.dropna())} 个月）")

# %% [markdown]
# ## 3. 一起涨跌的成分
# 看什么：线越高，留给比强弱的越少。危机的月份进了窗口就跳上去，离开窗口才下来。

# %%
full = r[[t for t in FUNDS if t in E.LONG]].dropna()
roll = pd.DataFrame(
    {
        full.index[i - 1]: {
            "pc1": E.first_pc(full.iloc[i - ROLL : i]) * 100,
            "corr": E.mean_corr(full.iloc[i - ROLL : i].corr()) * 100,
        }
        for i in range(ROLL, len(full) + 1)
    }
).T
nb.lines(dated(roll), f"过去 {ROLL} 个月：{full.shape[1]} 只最老的基金", "%", digits=0)

# %% [markdown]
# ## 4. 同一个月里，最强的和最弱的差多少
# 看什么：强弱按这个月自己的涨跌分，所以永远是正数，不是哪个策略的收益。


# %%
def ends(x):
    """当月最强的一份减最弱的一份。"""
    x = x.dropna().sort_values()
    k = max(1, round(len(x) / SHARE))
    return x.iloc[-k:].mean() - x.iloc[:k].mean() if len(x) >= 6 else np.nan


wide = r.apply(ends, axis=1) * 100
nb.lines(
    dated(wide.rolling(12).mean().rename("wide").to_frame().dropna()),
    "最强减最弱，过去 12 个月平均",
    "百分点",
)
by = {
    "池子最差十分之一的月": pool <= pool.quantile(0.1),
    "其余的月": (pool > pool.quantile(0.1)) & (pool < pool.quantile(0.9)),
    "池子最好十分之一的月": pool >= pool.quantile(0.9),
    "衰退": D["rec"].reindex(pool.index),
    "不在衰退": ~D["rec"].reindex(pool.index),
}
nb.table(
    pd.DataFrame(
        {
            k: {
                "月数": int(v.sum()),
                "平均": wide[v].mean(),
                "中位": wide[v].median(),
            }
            for k, v in by.items()
        }
    ).T,
    {"月数": 0, "平均": 1, "中位": 1},
)

# %% [markdown]
# ## 5. 谁常在两头
# 看什么：前两列都高，说明它晃得大，不说明它强；和第三列对着看。

# %%
rank = r.rank(axis=1)
n = r.notna().sum(axis=1)
k = (n / SHARE).round()  # 两头取同样多的基金
gap = r.sub(r.mean(axis=1), axis=0)
nb.table(
    pd.DataFrame(
        {
            "在前面一份的月份%": rank.gt(n - k, axis=0).where(r.notna()).mean() * 100,
            "在后面一份的月份%": rank.le(k, axis=0).where(r.notna()).mean() * 100,
            "自己和池子的差，一年波动%": gap.std() * np.sqrt(12) * 100,
        }
    ).sort_values("在后面一份的月份%", ascending=False),
    0,
)

# %% [markdown]
# ## 6. 各组和宏观数字同一个月的关系
# 看什么：每组先减去池子平均，再和当月宏观数字的变动比。美元那一行有一部分是因为美元涨时池子多半在跌、美国基金跌得少，还有一部分只是汇率换算。第二张表先扣掉池子。

# %%
macro = E.between(E.macro(D), START, END)
nb.names({**MORE, **E.NAMES, **{g: g for g in E.GROUPS}, **{c: c for c in macro}})
rel = groups.sub(pool, axis=0)
nb.table(
    pd.DataFrame({g: macro.corrwith(rel[g]) for g in rel}),
    2,
    "相关系数",
)
both = pd.concat([macro["美元涨跌"].rename("u"), pool.rename("p")], axis=1).dropna()
usd = E.without_pool(both["u"], both["p"])
nb.table(
    pd.DataFrame(
        {
            "美元，原样": rel.corrwith(macro["美元涨跌"]),
            "美元，扣掉池子": {
                g: usd.corr(E.without_pool(rel[g].reindex(both.index), both["p"]))
                for g in rel
            },
        }
    ),
    2,
)

# %% [markdown]
# ## 7. 每年谁领先
# 看什么：连着几年同一个颜色，就是一轮。

# %%
year = (1 + groups).groupby(groups.index.year).prod() - 1
base = (1 + pool).groupby(pool.index.year).prod() - 1
nb.table(year.sub(base, axis=0).mul(100), 0, "比池子多涨几个百分点")

# %% [markdown]
# ## 8. 存下来的名次
# 看什么：换 CARD 看另一张卡（油价扩散、日历、长期反转）。只看名次，不看之后的收益。

# %%
CARD = "长期反转"
CARDS = {"油价扩散": "055", "日历": "056", "长期反转": "062"}

s = E.scores(CARDS[CARD])
s = s[s.notna().sum(axis=1) >= 6]
last = s.groupby(s.index.to_period("M")).last()
place = last.rank(axis=1, pct=True)
top = E.ends(last)[0]
steps = {k: place.corrwith(place.shift(k), axis=1).mean() for k in (1, 3, 6, 12)}
nb.table(pd.DataFrame({"名次的相关": steps}).rename(index=lambda k: f"隔 {k} 个月"), 2)
nb.table(
    pd.DataFrame(
        {"在前三分之一的月份%": top.mean() * 100, "有名次的月数": place.notna().sum()}
    ).sort_values("在前三分之一的月份%", ascending=False),
    0,
)
