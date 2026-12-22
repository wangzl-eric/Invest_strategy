# flake8: noqa: E402
"""The Treasury exploration in cells (G260): the same series as the page, computed again, with parameters to change.

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-22_exploration_treasuries`` builds ``eda.ipynb`` from
these cells and runs them. Description only: no counted look, nothing written, no date before 1993 (CPI the same) or
after 2025-09-30. The rules that fix the episode windows, the policy dates and the spells are imported from
``exploration.py``, so that the notebook and the page cannot drift apart.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 美债：产品、驱动、尾部、周期（可以动手的版本）
#
# 页面是结论，这一本是让你自己拨参数看的。每一格都从本机数据湖现算：改了参数，按 Shift+Enter 重算这一格；全部重来点菜单 Run → Run All Cells。
#
# 只做描述：讲当天、当月、当时发生了什么，不拿今天的状态去预测明天的收益，不记账。数据从 1993 年读到 2025 年 9 月；1993 年以前有一部分留给最后的检验，读数函数会直接拒绝。期货对照、供给和持仓两节在页面上，这里没有重做。
#
# 页面上的 CPI 从 1992 年读起（为了算出 1993 年的同比），这里统一从 1993 年读起，所以同比从 1994 年才有。

# %% [markdown]
# ## 1. 可以改的参数
# 改完这一格，从这里往下重跑。表里先看一眼：每只基金从哪天开始、一年波动多大、最深跌过多少。

# %%
import numpy as np
import pandas as pd

from knowledge.shared.eda import explore as ex
from knowledge.shared.eda import explore_nb as nb

sys.path.insert(0, str(HERE))
import exploration as E  # the page's own rules: windows, policy dates, spells

START = "1993-01-01"  # 最早 1993-01-01
END = "2025-09-30"  # 最晚 2025-09-30
FUNDS = ["SHY", "IEI", "IEF", "TLT", "ZROZ"]  # 要看的国债基金
STOCKS = "SPY"  # 拿来对照的股票基金
WITHOUT = E.COVID  # 带“去掉”的那一版去掉的窗口
ROLL_DAYS = 21  # 滚动波动率的天数
ROLL_MONTHS = 36  # 滚动相关的月数
LAGS_NW = 3  # 回归标准误的滞后月数

NAMES = {
    "SHY": "1-3 年国债",
    "IEI": "3-7 年国债",
    "IEF": "7-10 年国债",
    "TLT": "20 年以上国债",
    "ZROZ": "长期零息国债",
    "SPY": "标普 500",
    "DGS2": "2 年利率",
    "DGS5": "5 年利率",
    "DGS10": "10 年利率",
    "DGS30": "30 年利率",
    "DFF": "联邦基金利率",
    "2s10s": "10 年减 2 年",
    "3m10s": "10 年减 3 个月",
}
BLUE, ORANGE, GREEN, AMBER = "#257de0", "#f47230", "#00b894", "#f2a600"
nb.names(
    NAMES,
    colors={  # 利率图里的线要分得开
        "DGS2": BLUE,
        "DGS5": AMBER,
        "DGS10": ORANGE,
        "DGS30": GREEN,
        "DFF": "#2b2b2b",
        "2s10s": BLUE,
        "3m10s": ORANGE,
    },
)

daily = nb.etf_returns(FUNDS + [STOCKS], start=START, end=END)
monthly_r = (1 + daily).groupby(daily.index.to_period("M")).prod(min_count=1) - 1
monthly_r = monthly_r.where(daily.notna().groupby(daily.index.to_period("M")).any())


def rate(sid):
    """一条 FRED 序列（按它说的那一天，只用来描述）。"""
    return nb.fred(sid, start=START, end=END)


def month_end(s):
    return s.groupby(s.index.to_period("M")).last()


summary = pd.DataFrame(
    {
        "第一天": {t: daily[t].first_valid_index() for t in daily},
        "年化收益%": {t: daily[t].dropna().mean() * 252 * 100 for t in daily},
        "年化波动%": {t: daily[t].dropna().std() * np.sqrt(252) * 100 for t in daily},
        "最深回撤%": {
            t: ex.drawdown_table(daily[t].dropna(), 1)["depth"].iloc[0] * 100
            for t in daily
        },
    }
)
nb.table(summary)

# %% [markdown]
# ## 2. 利率走过的路
# 看什么：长短端大多一起走；分开的时候，短端跟着政策利率，长端不一定跟。灰色是衰退。

# %%
yields = pd.concat(
    [rate(k) for k in ("DGS2", "DGS10", "DGS30", "DFF")], axis=1, sort=True
)
nb.lines(yields.ffill(limit=5).dropna(), "国债利率和政策利率", "%")

# %% [markdown]
# ## 3. 倒挂
# 看什么：线在零下面就是倒挂。表里是每一段连续倒挂（按月均值）从哪月到哪月、最深多少个百分点。

# %%
spread = pd.concat(
    [
        (rate("DGS10") - rate("DGS2")).rename("2s10s"),
        (rate("DGS10") - rate("DTB3")).rename("3m10s"),
    ],
    axis=1,
    sort=True,
).dropna()
nb.lines(spread, "长端减短端", "百分点")
by_month = spread.groupby(spread.index.to_period("M")).mean()
spells = pd.DataFrame(
    [
        {
            "利差": nb.name(c),
            "开始": str(x["start"]),
            "结束": str(x["end"]),
            "月数": x["months"],
            "最深": x["depth"],
        }
        for c in by_month
        for x in E.spells(by_month[c])
    ]
)
nb.table(spells.set_index("利差"), digits={"最深": 2}, caption="每一段倒挂")

# %% [markdown]
# ## 4. 利率动一点，基金动多少（久期）
# 看什么：越长的基金，同样的利率变化亏赚越多。第二根柱子是去掉 2020 年 2-4 月再算一次。

# %%
MATCH = {"SHY": "DGS2", "IEI": "DGS5", "IEF": "DGS10", "TLT": "DGS30", "ZROZ": "DGS30"}
rows = {}
for t, sid in MATCH.items():
    if t not in daily:
        continue
    d = pd.concat(
        [monthly_r[t].rename("r"), month_end(rate(sid)).diff().rename("dy")],
        axis=1,
        sort=True,
    ).dropna()
    keep = (d.index < pd.Period(WITHOUT[0][:7], "M")) | (
        d.index > pd.Period(WITHOUT[1][:7], "M")
    )
    fit, fit_without = ex.ols_nw(d["r"], d[["dy"]], LAGS_NW), ex.ols_nw(
        d["r"][keep], d[["dy"]][keep], LAGS_NW
    )
    rows[t] = {
        "月数": fit["n"],
        "久期": -fit["coef"]["dy"] * 100,
        "久期（去掉）": -fit_without["coef"]["dy"] * 100,
        "R²": fit["r2"],
        "不动时一年赚%": fit["coef"]["const"] * 1200,
    }
duration = pd.DataFrame(rows).T
duration["月数"] = duration["月数"].astype(int)
nb.table(duration, digits={"久期": 2, "久期（去掉）": 2, "R²": 2, "不动时一年赚%": 2})
nb.bars(duration[["久期", "久期（去掉）"]], "利率升 1 个百分点，价格跌百分之几")

# %% [markdown]
# ## 5. 曲线是怎么动的（主成分）
# 看什么：第一行是“整条曲线一起平移”占掉多少；下面三行是每种动法里各期限的方向。换时间段，看哪一种变大了。

# %%
ys = pd.concat(
    [rate(k) for k in ("DGS2", "DGS5", "DGS10", "DGS30")], axis=1, sort=True
).dropna()
dy = ys.diff().dropna() * 100  # 基点
PERIODS = {
    "全部": (START, END),
    "1993-1999": ("1993-01-01", "1999-12-31"),
    "2000-2009": ("2000-01-01", "2009-12-31"),
    "2010-2019": ("2010-01-01", "2019-12-31"),
    "2020 起": ("2020-01-01", END),
}
share, loads = {}, {}
for label, (a, b) in PERIODS.items():
    w, v = np.linalg.eigh(np.cov(dy.loc[a:b].to_numpy().T))
    order = np.argsort(w)[::-1]
    w, v = w[order], v[:, order]
    v = v * np.sign(v[:, [0]].sum(axis=0))  # 平移那一项取正
    v[:, 1] *= 1 if v[-1, 1] > v[0, 1] else -1  # 陡峭那一项取长端为正
    share[label] = dict(zip(["平移", "陡峭", "弯曲"], w[:3] / w.sum() * 100))
    if label == "全部":
        loads = {
            name: dict(zip(dy.columns, v[:, i]))
            for i, name in enumerate(["平移", "陡峭", "弯曲"])
        }
share = pd.DataFrame(share)
nb.heat(share, "三种动法各解释多少（%）", digits=1)
nb.heat(pd.DataFrame(loads).T, "全部时间：每种动法里各期限的方向", digits=2)

# %% [markdown]
# ## 6. 一天能跌多狠：和正态分布比
# 看什么：柱子超出黑线的部分就是肥尾。横轴是“几个标准差”。

# %%
nb.histograms(
    daily[[t for t in ("SHY", "IEF", "TLT", STOCKS) if t in daily]], "每天收益落在几个标准差"
)
dist = ex.distribution_summary(daily)
beyond = {
    c: int(((daily[c] - daily[c].mean()).abs() > 3 * daily[c].std()).sum())
    for c in daily
}
normal = {c: daily[c].count() * 0.0027 for c in daily}
nb.table(
    pd.DataFrame(
        {
            "偏度": dist["skew"],
            "超额峰度": dist["excess_kurtosis"],
            "超过三个标准差的天数": pd.Series(beyond),
            "正态应有": pd.Series(normal),
        }
    ),
    digits={"偏度": 2, "超额峰度": 1, "超过三个标准差的天数": 0, "正态应有": 1},
)

# %% [markdown]
# ## 7. 最坏的那些天
# 看什么：日子是不是扎堆在同一两个时期。扎堆的话，“历史上最坏”其实只考过那么几次。

# %%
worst = pd.DataFrame(
    {
        nb.name(t): [
            f"{d:%Y-%m-%d}  {v * 100:.1f}%"
            for d, v in daily[t].dropna().nsmallest(10).items()
        ]
        for t in ("IEF", "TLT", STOCKS)
        if t in daily
    }
)
worst.index = range(1, len(worst) + 1)
nb.table(worst, caption="各自最坏的十天")

# %% [markdown]
# ## 8. 波动是成堆来的
# 看什么：利率的滚动波动率（一年多少个基点）高起来以后会待很久。表里分年代看平均水平。

# %%
rate_vol = (dy.rolling(ROLL_DAYS).std() * np.sqrt(252)).dropna()
nb.lines(rate_vol[["DGS2", "DGS10", "DGS30"]], "利率的滚动波动率", "基点/年", digits=0)
by_decade = pd.DataFrame(
    {
        label: rate_vol.loc[a[:4] : b[:4]].mean()
        for label, (a, b) in PERIODS.items()
        if label != "全部"
    }
)
nb.table(by_decade, digits=0, caption="各年代的平均波动（基点/年）")

# %% [markdown]
# ## 9. 股票跌的时候，国债帮不帮忙
# 看什么：线在零上面，说明股票和国债价格同向（不对冲）。表里按当时的通胀高低分开算月度相关。

# %%
y10 = month_end(rate("DGS10"))
stock_vs_bond = monthly_r[STOCKS].rolling(ROLL_MONTHS).corr(-y10.diff()).dropna()
stock_vs_bond.index = stock_vs_bond.index.to_timestamp(how="end")
nb.lines(stock_vs_bond.rename("股票和 10 年国债价格的滚动相关").to_frame(), "股债相关", "相关系数")
cpi = month_end(rate("CPIAUCSL"))
inflation = ((cpi / cpi.shift(12) - 1) * 100).dropna()
band = pd.cut(inflation, [-10, 2, 3, 20], labels=["通胀低于 2%", "2% 到 3%", "高于 3%"])
pair = pd.concat(
    [monthly_r[STOCKS].rename("s"), (-y10.diff()).rename("b"), band.rename("band")],
    axis=1,
    sort=True,
).dropna()
corr_by_cpi = pd.DataFrame(
    {
        str(k): {"相关": g["s"].corr(g["b"]), "月数": len(g)}
        for k, g in pair.groupby("band", observed=True)
    }
).T
corr_by_cpi["月数"] = corr_by_cpi["月数"].astype(int)
nb.table(corr_by_cpi, digits={"相关": 2}, caption="按通胀分档的股债月度相关")

# %% [markdown]
# ## 10. 加息和降息的时候
# 看什么：每一轮从第一次动到最后一次动，三只基金各赚亏多少。日期是页面上手填、再用联邦基金利率核过的。

# %%
dff = rate("DFF")
rows = {}
for label, (first, last) in E.POLICY.items():
    sign = 1 if label.startswith("hike") else -1
    ok = all(sign * E.dff_move_bp(dff, d) >= 15 - 1e-9 for d in (first, last) if d)
    a, b = pd.Timestamp(first), pd.Timestamp(last or END)
    if not ok or a > pd.Timestamp(END):
        continue
    cycle = label.replace("hike", "加息").replace("cut", "降息")
    rows[cycle] = {}
    for t in ("SHY", "IEF", "TLT"):
        x = daily[t][
            (daily.index > a) & (daily.index <= min(b, pd.Timestamp(END)))
        ].dropna()
        rows[cycle][t] = (
            ((1 + x).prod() - 1) * 100
            if len(x) > 20 and daily[t].first_valid_index() <= a
            else np.nan
        )
policy = pd.DataFrame(rows).T
nb.heat(policy, "每一轮从第一次到最后一次的累计收益（%）", digits=1)

# %% [markdown]
# ## 接着可以自己试
# - 把 `END` 改成 `"2021-12-31"`，看没有 2022 年时，第 9 节的股债相关和第 1 节的最深回撤是什么样。
# - 把 `WITHOUT` 换成 `E.GFC`，看第 4 节去掉金融危机以后久期变不变。
# - 在 `FUNDS` 里只留两只，图会更清楚。
