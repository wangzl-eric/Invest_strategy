# flake8: noqa: E402
"""The credit and funding exploration in cells (G279): the page's series computed again, with parameters to change.

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-23_exploration_credit-funding-vs-stocks`` builds
``eda.ipynb`` from these cells and runs them. Description only: no counted look, nothing written, no date before 1993
or after 2025-09-30, no return after an alarm or a signal. The rules for falls and alarms are imported from
``credit_funding.py``, so that the notebook and the page cannot drift apart.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 信用利差和资金面：和股票是不是一回事（可以动手的版本）
#
# 页面是结论，这一本是让你自己拨参数看的。每一格都从本机数据湖现算：改了参数，按 Shift+Enter 重算这一格；全部重来点菜单 Run → Run All Cells。
#
# 只做描述：对日期、看同一天和同一个月发生了什么。没有一格去算“警报响了以后股票赚多少”，那是另一种问题，要正式检验。
#
# 利差数据：穆迪 Baa、Aaa 收益率，经 FRED（圣路易斯联储）；版权归穆迪。这里只显示利差。

# %% [markdown]
# ## 1. 可以改的参数
# 改完这一格，从这里往下重跑。表里先看四种读数各自从哪天开始、平时在哪里、最高到过哪里。

# %%
import pandas as pd

from knowledge.shared.eda import explore as ex
from knowledge.shared.eda import explore_nb as nb

sys.path.insert(0, str(HERE))
import credit_funding as C  # the page's own rules: falls, alarms, crises, policy dates

FALL = 0.20  # 股市跌多少才算“大跌”
RISE = 0.80  # 利差比过去一年最低点高多少个百分点算警报
TIGHT = 20  # 贷款标准净收紧到多少（%）算警报
FUND = 0.50  # 隔夜利率比三个月国库券高多少个百分点（20 日平均）算警报
CREDIT = "HYG"  # 第 7 节拆开看的信用基金：HYG、SHYG、BKLN、LQD
LAGS = 6  # 往前看几个月的股票

nb.names(
    {
        "SPY": "标普 500",
        "HYG": "高收益债",
        "IEF": "中期国债",
        "spread": "信用利差",
        "loan": "贷款标准净收紧",
        "fund": "隔夜减国库券",
        "reserve": "准备金占银行资产",
    }
)
d = C.load()
spy = d["ret"]["SPY"].dropna()
spread = d["f"]["BAA10Y"].dropna()
loan = d["f"]["DRTSCILM"].dropna()
fund = (d["f"]["DFF"].reindex(d["f"]["DTB3"].index) - d["f"]["DTB3"]).dropna()
fund = fund.rolling(20, min_periods=20).mean().dropna()
bank = d["f"]["TLAACBW027SBOG"]
reserve = (
    d["f"]["WRESBAL"] / bank.reindex(d["f"]["WRESBAL"].index, method="ffill") / 10
).dropna()
reads = {"spread": spread, "loan": loan, "fund": fund, "reserve": reserve}
nb.table(
    pd.DataFrame(
        {
            "第一天": {k: v.index[0] for k, v in reads.items()},
            "中位数": {k: v.median() for k, v in reads.items()},
            "最低": {k: v.min() for k, v in reads.items()},
            "最高": {k: v.max() for k, v in reads.items()},
            "最高那天": {k: v.idxmax() for k, v in reads.items()},
            "最新": {k: v.iloc[-1] for k, v in reads.items()},
        }
    ),
    digits=2,
)

# %% [markdown]
# ## 2. 四条线走过的路
# 看什么：灰色是衰退。利差和贷款标准的尖峰是不是落在灰色里面或旁边；准备金那条线，是不是在出事以后才往上跳。

# %%
wealth = (1 + spy).cumprod()
nb.lines((wealth / wealth.cummax() - 1).mul(100).to_frame("SPY"), "标普 500 离最高点多远", "%")
nb.lines(spread.to_frame("spread"), "信用利差", "百分点")
nb.lines(loan.to_frame("loan"), "贷款标准：收紧的银行减放松的银行", "%")
nb.lines(fund.to_frame("fund"), "隔夜利率减三个月国库券，20 日平均", "百分点")
nb.lines(reserve.to_frame("reserve"), "准备金占银行总资产", "%")

# %% [markdown]
# ## 3. 股市的大跌
# 看什么：从最高点到最低点的日期和深度。把上面的 `FALL` 改小，就会多出几次“差一点”的下跌。

# %%
fall = C.falls(spy, FALL)
nb.table(
    pd.DataFrame(
        {
            "最高点": fall["peak"].dt.date.astype(str),
            "最低点": fall["trough"].dt.date.astype(str),
            "跌了%": fall["depth"] * 100,
        }
    ).set_index("最高点")
)

# %% [markdown]
# ## 4. 警报和大跌对日期
# 看什么：“离股市最高点几天”是正数，说明警报比股市最高点晚。空着的一行，是响了但没有碰上大跌。“当天已低于一年高点”是警报那天就看得到的数。这里没有警报之后的涨跌。

# %%
cycles = ex.nber_cycles()
cycles = cycles[cycles["peak"] >= pd.Period("1993-01", "M")]
year_low = wealth / wealth.rolling(C.YEAR, min_periods=1).max() - 1
cases = {
    "信用利差": (C.spread_alarms(spread, RISE), 0),
    "贷款调查": (C.level_alarms(loan, TIGHT, 3), 55),
    "隔夜减国库券": (C.level_alarms(fund, FUND, C.YEAR), 0),
}
for who, (alarms, lag) in cases.items():
    rows = C.match(alarms, fall, year_low, cycles, lag=lag)
    t = pd.DataFrame(
        {
            "看得到的那天": [r["known"] for r in rows],
            "碰上的大跌（最高点）": [r["fall"] or "" for r in rows],
            "离股市最高点几天": [r.get("days_after_high", float("nan")) for r in rows],
            "当天已低于一年高点%": [r["stock_dd_known"] * 100 for r in rows],
            "碰上衰退": ["是" if r["recession"] else "" for r in rows],
        }
    ).set_index("看得到的那天")
    nb.table(t, digits={"离股市最高点几天": 0}, caption=who)

# %% [markdown]
# ## 5. 同一个月，利差有多少就是股票
# 看什么：比例越高，两者越像一回事。三根柱子依次是：只用同月股票，加上个月的股票，再加 10 年期国债收益率。危机里的比例比平时高，但危机只有很少几个月。

# %%
month = pd.concat(
    [
        nb.monthly(spread).diff().rename("ds"),
        C.month_ret(spy).rename("SPY"),
        nb.monthly(d["f"]["DGS10"]).diff().rename("dy"),
        C.month_ret(spy).shift(1).rename("SPY1"),
    ],
    axis=1,
).dropna()
calm = C.without_crises(month)
groups = {"全部": month}
groups.update(
    {n: month.loc[pd.Period(a, "M") : pd.Period(b, "M")] for n, a, b in C.PERIODS}
)
groups["去掉两次危机"] = calm
groups["只看两次危机"] = month.drop(calm.index)
share = pd.DataFrame(
    {
        n: {
            "月数": len(x),
            "只用股票": C.reg(x["ds"], x[["SPY"]], 3)["r2"] * 100,
            "加上个月股票": C.reg(x["ds"], x[["SPY", "SPY1"]], 3)["r2"] * 100,
            "再加国债收益率": C.reg(x["ds"], x[["SPY", "SPY1", "dy"]], 3)["r2"] * 100,
        }
        for n, x in groups.items()
    }
).T
nb.bars(share[["只用股票", "加上个月股票", "再加国债收益率"]], "利差月变化能被解释的比例", "%", digits=0)
nb.table(share, digits=0)

# %% [markdown]
# ### 期限的影响：换成减 30 年期国债
# 看什么：穆迪的公司债离到期都在 20 年以上，平常减的却是 10 年期国债。两边期限接近以后，加上国债收益率还能多解释多少。2002 年 2 月到 2006 年 2 月没有正式的 30 年期国债收益率，这段不算。

# %%
s30 = (spread + d["f"]["DGS10"] - d["f"]["DGS30"]).dropna()
two = month.assign(ds30=nb.monthly(s30).diff()).dropna()
official = (two.index < pd.Period("2002-02", "M")) | (
    two.index > pd.Period("2006-02", "M")
)
two = two[official]
steps = {"同一个月的股票": ["SPY"], "再加上个月的股票": ["SPY", "SPY1"]}
steps["再加 10 年期国债收益率的变化"] = ["SPY", "SPY1", "dy"]
nb.table(
    pd.DataFrame(
        {
            n: {
                "月数": len(two),
                "减 10 年期国债": C.reg(two["ds"], two[c], 3)["r2"] * 100,
                "减 30 年期国债": C.reg(two["ds30"], two[c], 3)["r2"] * 100,
            }
            for n, c in steps.items()
        }
    ).T,
    digits=0,
)

# %% [markdown]
# ## 6. 股票先动，利差后跟
# 看什么：第一组是同一个月，往右是一个月前、两个月前的股票。柱子向下表示股票跌、利差走宽。只算“更早的股票”和“现在的利差”，反过来的方向没有算。

# %%
lag = pd.DataFrame(
    {
        ("同月" if k == 0 else f"{k} 个月前"): {
            "全部月份": C.corr(month["SPY"].shift(k), month["ds"]),
            "去掉两次危机": C.corr(month["SPY"].shift(k).reindex(calm.index), calm["ds"]),
        }
        for k in range(LAGS + 1)
    }
).T
nb.bars(lag, "更早的股票涨跌和本月利差变化的相关", "", digits=2)

# %% [markdown]
# ## 7. 信用基金扣掉股票和国债，还剩什么
# 看什么：“剩下的”是一年多赚或少赚多少，t 值在正负 2 以内就分不清是不是零。股票和国债的份数用整段历史算，当时的人不知道，所以只是描述。

# %%
funds = ["HYG", "SHYG", "BKLN", "LQD"]
cash = C.month_ret(d["cash"])
excess = pd.DataFrame(
    {c: C.month_ret(d["ret"][c]) for c in funds + ["SPY", "IEF"]}
).sub(cash, axis=0)
rows = {}
for c in funds:
    first = d["ret"][c].first_valid_index().to_period("M") + 1  # 第一个完整的月
    y = excess[c].loc[first:]
    for label, z in (("全部", y), ("去掉两次危机", C.without_crises(y))):
        r = C.slim(C.reg(z, excess[["SPY", "IEF"]], 3), 12)
        rows[f"{c}，{label}"] = {
            "月数": r["n"],
            "股票份数": r["beta"]["SPY"],
            "国债份数": r["beta"]["IEF"],
            "解释%": r["r2"] * 100,
            "剩下的，一年%": r["alpha_year"] * 100,
            "t 值": r["alpha_t"],
        }
nb.table(pd.DataFrame(rows).T, digits={"月数": 0, "股票份数": 2, "国债份数": 2, "解释%": 0})

# %% [markdown]
# ## 8. 剩下的部分，一年一年看
# 看什么：是不是靠一两年撑着。换一只基金，改第 1 节的 `CREDIT`。

# %%
first = d["ret"][CREDIT].first_valid_index().to_period("M") + 1
y = excess[CREDIT].loc[first:]
fit = C.reg(y, excess[["SPY", "IEF"]], 3)["coef"]
left = (y - fit["SPY"] * excess["SPY"] - fit["IEF"] * excess["IEF"]).dropna()
years = left.groupby(left.index.year).sum().mul(100)
years.index = [str(i) for i in years.index]
nb.bars(years.to_frame("剩下的"), f"{CREDIT} 比同等的股债搭配多赚或少赚", "%")

# %% [markdown]
# ## 9. 调到同样的波动再比
# 看什么：都放大或缩小到一年 10% 波动，再比夏普比率、最大回撤和股市最差十分之一月份的平均。放大倍数用整段历史算，只为了好比较，不是可以照做的仓位。

# %%
mix = (fit["SPY"] * excess["SPY"] + fit["IEF"] * excess["IEF"]).reindex(y.index)
both = pd.DataFrame(
    {"信用基金": y, "同等的股债搭配": mix, "标普 500": excess["SPY"], "中期国债": excess["IEF"]}
).dropna()
bad = both["标普 500"].rank(pct=True) <= 0.1
out = {}
for c in both:
    s = C.stat(both[c], "M")
    out[c] = {
        "每年%": s["mean10"] * 100,
        "夏普比率": s["sharpe"],
        "最大回撤%（按月底）": s["maxdd10"] * 100,
        "股市最差月份平均%": (both[c][bad] * s["scale"]).mean() * 100,
    }
nb.table(pd.DataFrame(out).T, digits={"夏普比率": 2})

# %% [markdown]
# ## 10. 央行出手和准备金
# 看什么：准备金占银行资产一年变了多少，和它同一时间过去一年的股票。两条线有时同向、有时反向，所以同一个读数在不同年份含义不同。

# %%
week = pd.DataFrame(
    {
        "准备金一年变化（百分点）": reserve.diff(52),
        "过去一年股票（%）": (wealth / wealth.shift(C.YEAR) - 1)
        .mul(100)
        .reindex(reserve.index, method="ffill"),
    }
).dropna()
nb.lines(week[["准备金一年变化（百分点）"]], "准备金占银行资产，一年变化", "百分点")
nb.table(
    pd.DataFrame(
        {
            "全部": {"相关": week.corr().iloc[0, 1], "周数": len(week)},
            "2010 年起": {
                "相关": week.loc["2010":].corr().iloc[0, 1],
                "周数": len(week.loc["2010":]),
            },
        }
    ).T,
    digits={"相关": 2, "周数": 0},
)
