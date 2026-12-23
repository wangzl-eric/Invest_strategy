# flake8: noqa: E402
"""The page "US Treasuries, how long to hold" in cells (G279): the same series, computed again, with parameters to change.

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-23_exploration_treasury-maturity`` builds
``eda.ipynb`` from these cells and runs them. Description only: no return after a signal or a state, no recorded screen
run again (its saved readings are read), nothing before 1993 or after 2025-09-30. The rules are imported from
``maturity.py``, so that the notebook and the page cannot drift apart.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 美国国债：拿多长（可以动手的版本）
#
# 页面是结论，这一本是让你自己拨参数看的。改了参数，按 Shift+Enter 重算这一格；全部重来点菜单 Run → Run All Cells。
#
# 只做描述：讲同一段时间里发生了什么，不拿今天的读数去算以后的收益。三张卡（005、049、050）早就检验过，这里只读当时存下来的读数，不重新检验。
# 050 的期货信号不能放在这里，用“政策利率减 2 年期”代替，它不是那张卡的信号。

# %% [markdown]
# ## 1. 可以改的参数
# 改完这一格，从这里往下重跑。表里是算出来的四只债券：每个月末按当天利率买一只新债，一个月后按那天的曲线重新定价。

# %%
import numpy as np
import pandas as pd

from knowledge.shared.eda import explore_nb as nb

sys.path.insert(0, str(HERE))
import maturity as M  # the page's own rules: the computed bonds, the states, the windows

FIRST, LAST = "1993-02", "2025-09"  # 看哪一段：最早 1993-02，最晚 2025-09
CURVE_DAY = "2010-12-31"  # 工作例子用哪一天的曲线（交易日，1993 年以后）
FALLS = dict(M.FALLS)  # 三次大跌的搜索窗口
INFLATION = (2.0, 3.0)  # 通胀分三档的两条线，%

nb.names(
    {
        "2": "2 年期",
        "5": "5 年期",
        "10": "10 年期",
        "30": "30 年期",
        "carry": "049 持有收益",
        "policy": "050 的替代",
        "supply": "005 供给",
        "trend": "趋势",
        "coupon": "票息减现金",
        "roll": "滚动",
        "move": "利率变化",
    },
    colors={"2": "#8fcbdc", "5": "#3d9cb8", "10": "#0b6884", "30": "#06323f"},
)
d = M.Data()
excess = d.excess.loc[FIRST:LAST].rename(columns=str)
nb.table(
    pd.DataFrame(
        {
            "比现金每年多赚%": excess.mean() * 1200,
            "每年波动%": excess.std() * np.sqrt(12) * 100,
            "夏普比率": excess.mean() / excess.std() * np.sqrt(12),
            "同样波动下最大回撤%": {
                k: 100 * M.drawdown(M.to10(excess[k].dropna()))[0] for k in excess
            },
        }
    ),
    digits=2,
)

# %% [markdown]
# ## 2. 一天的曲线能付多少
# 看什么：假如曲线一年不动，票息和滚动各多赚多少；“垫子”是所有利率一起上升几个百分点会把它吃光。把 `CURVE_DAY` 换成 2023-06-30 看倒挂的样子。

# %%
row = dict(d.curve_daily.loc[CURVE_DAY])
nb.table(
    pd.DataFrame(M.still_curve_year(row))
    .T.rename(index=str)
    .rename(
        columns={
            "yield": "收益率%",
            "yield_one_shorter": "短一年的收益率%",
            "coupon": "票息减现金",
            "roll": "滚动",
            "cushion": "垫子（百分点）",
        }
    ),
    digits=2,
    caption=f"{CURVE_DAY} 的曲线",
)

# %% [markdown]
# ## 3. 钱从哪来
# 看什么：票息和滚动买入那天就看得见；利率变化是事后才知道的。30 年期有四成来自利率下行。

# %%
parts = pd.DataFrame(
    {
        str(m): 1200 * t.loc[FIRST:LAST, ["roll", "move"]].mean()
        for m, t in d.bonds.items()
    }
).T
parts.insert(
    0,
    "coupon",
    {
        str(m): 1200 * (t["coupon"] - t["cash"]).loc[FIRST:LAST].mean()
        for m, t in d.bonds.items()
    },
)
nb.bars(parts, "每年比现金多赚的钱，拆成三块", "%", digits=2)

# %% [markdown]
# ## 4. 每个年代，每一份波动赚多少
# 看什么：2020 年以前短端领先，之后短端垫底。

# %%
by_period = pd.DataFrame(
    {
        name: {
            k: x.mean() / x.std() * np.sqrt(12)
            for k, x in d.excess.loc[a:b].rename(columns=str).items()
        }
        for name, (a, b) in M.PERIODS.items()
    }
).T
nb.bars(by_period, "夏普比率，按年代", "", digits=2)

# %% [markdown]
# ## 5. 一个月的涨跌长什么样
# 看什么：四个期限放到同样 10% 的波动以后，尾巴朝哪边。单位是标准差的倍数还是百分点，看横轴。

# %%
nb.histograms(100 * M.to10(excess), "每月收益，同样 10% 波动（%）", width=1.5, span=12)

# %% [markdown]
# ## 6. 同一个月里的宏观
# 看什么：加息还是降息，分得开债券的好坏；通胀高低分得没那么清。全是同一个月的事，周期的起止事后才知道。
# 第二张表把每一轮分开：降息的好处大半来自 2001–2003 和 2007–2008 两轮。

# %%
cpi = d.cpi.reindex(d.months)
flags = {
    "加息周期": d.fed() == "hike",
    "降息周期": d.fed() == "cut",
    "按兵不动": d.fed() == "hold",
    f"通胀低于 {INFLATION[0]:g}%": cpi < INFLATION[0],
    "通胀在中间": (cpi >= INFLATION[0]) & (cpi <= INFLATION[1]),
    f"通胀高于 {INFLATION[1]:g}%": cpi > INFLATION[1],
    "衰退": d.rec == 1,
}
z = M.to10(excess)
same = pd.DataFrame(
    {
        n: 1200 * z[["2", "30"]][f.reindex(z.index).fillna(False).to_numpy(bool)].mean()
        for n, f in flags.items()
    }
).T
nb.bars(same, "同一个月里比现金多赚多少（折成一年）", "%", digits=0)
rounds = {
    f"{kind} {a[:7]} → {b[:7]}": {
        "月数": len(z[a[:7] : b[:7]]),
        **(100 * z[a[:7] : b[:7]].sum()),
    }
    for kind, spans in (("加息", M.HIKES), ("降息", M.CUTS))
    for a, b in spans
}
nb.table(pd.DataFrame(rounds).T, digits=0, caption="每一轮里，同样波动下每月收益直接相加（%）")

# %% [markdown]
# ## 7. 三张卡的读数
# 看什么：线在零以上就是说“拿长”。049 几乎总在上面，050 的替代大半在下面。每条线各用各的单位，只看正负和拐点。

# %%
signals = M.direction_frame(d)
ends = signals.groupby(signals.index.to_period("M")).tail(1).loc["2003":"2025-03"]
nb.panels(ends / ends.std(), "四个读数，除以各自的标准差", "", columns=2)

# %% [markdown]
# ## 8. 它们多常说同一件事
# 看什么：两两方向相同的月末占百分之几。50% 左右就是互不相干；049 和 050 的替代只有一成多，它们是同一条曲线的正反面。
#
# 这里只数四个读数都有的月末；页面上“说拿长的月份”按各自的全部月末算，所以会差一个百分点上下，换向次数也略有不同。

# %%
up = ends.dropna() > 0
agree = pd.DataFrame({a: {b: 100 * (up[a] == up[b]).mean() for b in up} for a in up})
nb.table(agree, digits=0, caption=f"{len(up)} 个月末，方向相同的比例（%）")
nb.table(
    pd.DataFrame(
        {
            "说拿长的月份%": 100 * up.mean(),
            "换向次数": (up != up.shift()).sum() - 1,
        }
    ),
    digits=0,
)

# %% [markdown]
# ## 9. 三次大跌
# 看什么：1994 和 2022 年短端利率升得更多，换期限没有用；2013 年短端没动。

# %%
rows = {}
for name, (a, b) in FALLS.items():
    w = d.curve["DGS10"].loc[a:b]
    low = min(w.index, key=lambda m: w[m] - w.loc[m:].max())
    high = w.loc[low:].idxmax()
    x = M.to10(d.excess)
    x = x[(x.index > low) & (x.index <= high)]
    rows[f"{low} → {high}"] = {
        "2 年期升": d.curve.loc[high, "DGS2"] - d.curve.loc[low, "DGS2"],
        "30 年期升": d.curve.loc[high, "DGS30"] - d.curve.loc[low, "DGS30"],
        **{f"{m} 年期亏%": 100 * ((1 + x[m]).prod() - 1) for m in M.TENORS},
    }
nb.table(pd.DataFrame(rows).T, digits=1, caption="利率升几个百分点；同样 10% 波动下各亏多少")

# %% [markdown]
# ## 10. 股债相关和通胀，一年一个数
# 看什么：通胀低于 2% 的年份几乎都反向；高于 2% 就分不清了。

# %%
years = pd.DataFrame(M.panel_years(d)["rows"]).set_index("year")
years["group"] = np.where(years["cpi"] < 2, "通胀低于 2%", "通胀 2% 以上")
nb.table(
    years.groupby("group")["corr"].agg(
        年数="size", 反向的年数=lambda v: int((v <= 0).sum()), 平均相关="mean"
    ),
    digits=2,
)
