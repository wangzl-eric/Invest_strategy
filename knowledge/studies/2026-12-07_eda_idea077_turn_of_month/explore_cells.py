# flake8: noqa: E402
"""IDEA-077: the turn of the month, its calendar, funding rate and trading volume, opened up for the reader (G258).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-07_eda_idea077_turn_of_month`` builds
``eda.ipynb`` from these cells and runs them. Description only: data to 2025-09-30, no return or yield change is
grouped by the calendar window, VIX is not read here, no look is run, nothing is written.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 月末缺钱、月初进钱，这件事看得见吗（IDEA-077）：自己动手看
#
# **问题**：机构在月末要付钱（养老金、赎回、工资），钱又在月初流回市场。这在资金价格和成交量里有没有痕迹？
#
# 研究里把一个月最后 4 个交易日加下个月头 3 个交易日叫**月末月初窗口**，窗口之前的 4 个交易日叫**之前的窗口**（要用钱的人得提前卖），剩下的叫**其他日子**。
#
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。所以这里只看日历、资金利率和成交量，不把收益按窗口分组。
#
# 改了参数那一格，从那里往下按 Shift+Enter；点菜单 Run → Run All Cells 全部重来，一分钟以内。

# %% [markdown]
# ## 1. 参数
# 截止日最晚到 2025-09-30，只能往早改；填月中的日期会退到上一个月底。改了参数以后图和表会变，下面文字说的仍是默认参数下的结果。

# %%
import numpy as np
import pandas as pd

sys.path.insert(0, str(HERE))
import checks as C

from knowledge.shared.eda import data as D
from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

FUND = "SPY"  # 看哪一只
END = "2025-09-30"  # 看到哪天
SHOW_TURN = "2008-09"  # 手算哪一个月末（写那个月）
BEFORE_END = 4  # 月末窗口包含本月最后几个交易日
AFTER_START = 3  # 再加下月头几个交易日
PRE_DAYS = 4  # 之前的窗口有几天
VOL_DAYS = 63  # “平常的成交量”用过去多少天的中位数
STRESS_SHARE = 0.2  # 当月波动最大的这一部分月份，算“动荡”

END = min(pd.Timestamp(END), pd.Timestamp("2025-09-30"))
END = pd.offsets.MonthEnd().rollback(END)  # 只看走完了的月份
panel = D.load_etf_panel(C.EQUITY, start=C.START, clock=END)  # 股票类 ETF
ret = panel["ret"].dropna(how="all")
sessions = ret.index
volume = panel["volume"].reindex(sessions).where(lambda v: v > 0)
relative = volume / volume.rolling(
    VOL_DAYS, min_periods=min(40, VOL_DAYS)
).median().shift(
    1
)  # 相对平常的几倍

months = sessions.to_period("M")
place = pd.Series(1, index=sessions).groupby(months).cumsum() - 1  # 本月第几天，从 0 数
count = pd.Series(1, index=sessions).groupby(months).transform("size")
from_end = place - (count - 1)  # 本月最后一天记 0，前一天记 -1
state = pd.Series(0.0, index=sessions)  # 0 其他日子
turn = pd.Series([None] * len(sessions), index=sessions, dtype=object)  # 属于哪个月末
late = from_end > -BEFORE_END
before = (from_end <= -BEFORE_END) & (from_end > -BEFORE_END - PRE_DAYS)
early = (place < AFTER_START) & ~late
state[late | early], state[before] = 1.0, -1.0
turn[late | before] = months[late | before].astype(str)
turn[early] = (months[early] - 1).astype(str)
FIRST = str(C.SCORE_START.date())

# %% [markdown]
# ## 2. 这是什么东西：基金本身
#
# **怎么看**：彩色线是这只基金含分红的净值，灰色底是美国经济衰退。直方图是每天涨跌的分布（对数刻度），黑线是正态分布。
#
# **说明什么**：大跌集中在少数几段时期，大涨大跌的天数比正态分布多得多。任何日历规律都要在这么大的噪声里被看出来。

# %%
one = ret[FUND].loc[FIRST:].dropna()
wealth = (1 + one).cumprod()
E.names({FUND: FUND})
E.lines(wealth.to_frame(FUND), f"{FUND}：含分红的净值（起点 1）", "净值")
E.histograms(100 * one.to_frame(FUND), "每天收益的分布，和正态分布比", columns=1)
deep = X.drawdown_table(one, 3)
E.table(
    pd.DataFrame(
        {
            "高点": [str(d)[:10] for d in deep["peak"]],
            "低点": [str(d)[:10] for d in deep["trough"]],
            "跌幅（%）": [100 * v for v in deep["depth"]],
        },
        index=[f"第 {i + 1} 深" for i in range(len(deep))],
    )
)
print(
    f"{FUND}：偏度 {one.skew():.2f}，超额峰度 {one.kurt():.1f}，最差一天 {100 * one.min():.1f}%（{one.idxmin().date()}）"
)

# %% [markdown]
# ## 3. 日历本身，和“钱的价格”
#
# **钱的价格**这里指美国银行之间借钱过夜的利率（联邦基金利率）。月末缺钱的话，它应该在月末那几天贵一点。基点是利率的小单位，一百个基点是一个百分点。
#
# **怎么看**：第一张柱图是两类窗口落在每月几号。第二张图是利率本身。
#
# **说明什么**：利率大部分时间只跟着央行走，零利率那几年几乎是一条平线，那时谈不上缺钱。

# %%
inside = state.loc[FIRST:]
dom = (
    pd.DataFrame({"t": inside == 1, "p": inside == -1}).groupby(inside.index.day).sum()
)
dom = dom[dom.sum(axis=1) > 0]
E.names({"t": "月末月初窗口", "p": "之前的窗口"}, colors={"t": E.SLOTS[0], "p": E.SLOTS[1]})
E.bars(dom.set_axis([f"{d}日" for d in dom.index]), "两类日子落在每月几号（交易日个数）", "天数", digits=0)
print(
    f"月末月初窗口占 {100 * (inside == 1).mean():.0f}% 的交易日，之前的窗口占 {100 * (inside == -1).mean():.0f}%"
)
rate = E.fred("DFF", start=C.START.strftime("%Y-%m-%d"), end=str(END.date()))
rate = rate.squeeze().reindex(sessions, method="ffill").loc[FIRST:]
E.names({"rate": "联邦基金利率"}, colors={"rate": E.SLOTS[2]})
E.lines(rate.to_frame("rate"), "美国隔夜利率", "%")

# %% [markdown]
# ## 4. 手算一个月末
#
# 相对成交量 = 当天成交量 ÷ 过去 `VOL_DAYS` 天成交量的中位数。月末利率差 = 本月最后 4 天的平均利率，减本月“其他日子”的平均利率。
#
# **说明什么**：默认这个月末是雷曼倒闭那个月：利率天天在跳，一个月的例子说明不了日历。

# %%
if SHOW_TURN not in set(turn.dropna()):
    SHOW_TURN = str(months[-1] - 1)
    print("填的月份不在数据里，改看", SHOW_TURN)
pick = turn[turn == SHOW_TURN].index
rows = pd.DataFrame(
    {
        "属于": ["月末月初" if state[d] == 1 else "之前" for d in pick],
        "离月末第几天": [
            int(from_end[d]) if d.strftime("%Y-%m") == SHOW_TURN else int(place[d]) + 1
            for d in pick
        ],
        "利率（%）": rate.reindex(pick).values,
        "相对成交量（倍）": relative.loc[pick, FUND].values,
    },
    index=[str(d.date()) for d in pick],
)
E.table(rows, digits={"利率（%）": 2, "相对成交量（倍）": 2, "离月末第几天": 0})
month_days = months == pd.Period(SHOW_TURN, "M")
last = rate.reindex(sessions[month_days & late.values]).mean()
rest = rate.reindex(sessions[month_days & (state.values == 0)]).mean()
print(
    f"{SHOW_TURN}：最后几天平均利率 {last:.3f}%，其他日子 {rest:.3f}%，差 {100 * (last - rest):+.1f} 个基点"
)

# %% [markdown]
# ## 5. 研究里的两条检查，再算一遍
#
# 直觉一：缺钱 → 月末利率贵。每个月末算一个利率差，看平均是不是明显大于零。**t 值**超过 2 左右，才不太像碰巧。零利率的月份单独放。
#
# 直觉二：大家在窗口里卖和买 → 成交应该多。每只基金算“窗口里的平均相对成交量 ÷ 其他日子的”，再取中间那只。
#
# **怎么看**：线是每年的数。表是整段的数。
#
# **说明什么**：两条痕迹都很弱：月末利率平均只高一点点，t 值不到 2；月末月初的成交和其他日子几乎一样多，之前的窗口反而少一些。

# %%
gap = {}
for m in months.unique():
    sel = months == m
    end_days, other = sessions[sel & late.values], sessions[sel & (state.values == 0)]
    if m >= pd.Period(FIRST, "M") and len(end_days) == BEFORE_END and len(other) >= 3:
        gap[sessions[sel][-1]] = 100 * (
            rate.reindex(end_days).mean() - rate.reindex(other).mean()
        )
gap = pd.Series(gap).dropna()
zero = (
    D.load_regimes(["zero_rates"], start=C.START, clock=END)["zero_rates"]
    .reindex(gap.index)
    .fillna(0)
    .astype(bool)
)


def volume_ratio(lo, hi, which):
    rv, st = relative.loc[lo:hi], state.loc[lo:hi]
    return (rv[st == which].mean() / rv[st == 0].mean()).dropna()


years = range(int(FIRST[:4]), END.year + 1)
yearly = pd.DataFrame(
    {
        "turn": {
            pd.Timestamp(f"{y}-06-30"): volume_ratio(
                f"{max(f'{y}-01-01', FIRST)}", f"{y}-12-31", 1
            ).median()
            for y in years
        },
        "pre": {
            pd.Timestamp(f"{y}-06-30"): volume_ratio(
                f"{max(f'{y}-01-01', FIRST)}", f"{y}-12-31", -1
            ).median()
            for y in years
        },
    }
)
E.names(
    {"turn": "月末月初 ÷ 其他日子", "pre": "之前的窗口 ÷ 其他日子"},
    colors={"turn": E.SLOTS[0], "pre": E.SLOTS[1]},
)
E.lines(yearly, "成交量的两个比值，一年一个点（全部股票 ETF 的中位数）", "倍", digits=3)
by_year = gap.groupby(gap.index.year).mean()
E.names({"bp": "月末利率差"}, colors={"bp": E.SLOTS[2]})
E.bars(
    pd.DataFrame({"bp": by_year.values}, index=by_year.index.astype(str)),
    "每年平均的月末利率差",
    "基点",
    digits=1,
)
out = gap[~zero]
whole_t, whole_p = volume_ratio(FIRST, str(END.date()), 1), volume_ratio(
    FIRST, str(END.date()), -1
)
nw = C.mean_nw(out, lags=1)  # t 值考虑了相邻月末有点像
print(f"零利率以外的月末 {len(out)} 个，平均利率差 {nw['mean']:+.2f} 个基点，t 值 {nw['t']:.2f}")
print(f"零利率的月末 {int(zero.sum())} 个，平均利率差 {gap[zero].mean():+.2f} 个基点")
print(
    f"成交量：月末月初 ÷ 其他 = {whole_t.median():.3f}，之前的窗口 ÷ 其他 = {whole_p.median():.3f}（{len(whole_t)} 只基金的中位数）"
)

# %% [markdown]
# ## 6. 状态：衰退、通胀、动荡的月份
#
# **怎么看**：按月末所在的月份分类，看月末利率差和成交量比值。
#
# **说明什么**：衰退和动荡的月份里利率差反而是负的：危机时利率本身在快速往下走，月末和月中一比就会这样，别把它当成日历规律。这张表的成交量比值是一个月一个月算了再平均，和上一节整段算的会差一点。

# %%
rv_long = relative.loc[FIRST:].stack().rename("rv").to_frame()
rv_long["state"] = state.reindex(rv_long.index.get_level_values(0)).to_numpy()
rv_long["turn"] = turn.reindex(rv_long.index.get_level_values(0)).to_numpy()
rv_long["month"] = rv_long.index.get_level_values(0).to_period("M").astype(str)
fund_level = rv_long.index.get_level_values(1)
inside_t = (
    rv_long[rv_long["state"] == 1]
    .groupby(["turn", fund_level[rv_long["state"] == 1]])["rv"]
    .mean()
)
others = (
    rv_long[rv_long["state"] == 0]
    .groupby(["month", fund_level[rv_long["state"] == 0]])["rv"]
    .mean()
)
inside_t.index.names = others.index.names = ["month", "fund"]
per_month = (inside_t / others).dropna().groupby(level="month").median()
idx = gap.index.to_period("M")
rec = X.recession_months(X.nber_cycles(), idx).astype(bool).values
cpi = E.monthly(E.fred("CPIAUCSL", end=str(END.date())))
yoy = (100 * (cpi / cpi.shift(12) - 1)).reindex(idx).values
vol = ret["SPY"].groupby(months).std().reindex(idx)
rough = (vol >= vol.quantile(1 - STRESS_SHARE)).values
volume_by_month = per_month.reindex(idx.astype(str)).values
z = zero.values
groups = {"全部月末": np.ones(len(idx), bool), "衰退": rec, "非衰退": ~rec, "通胀高于 4%": yoy > 4, "通胀不高于 4%": yoy <= 4, "动荡": rough, "平静": ~rough, "零利率": z, "非零利率": ~z}  # fmt: skip
E.table(
    pd.DataFrame(
        {
            "月数": {k: int(v.sum()) for k, v in groups.items()},
            "利率差（基点）": {k: gap.values[v].mean() for k, v in groups.items()},
            "成交量比值（按月）": {k: np.nanmean(volume_by_month[v]) for k, v in groups.items()},
        }
    ),
    digits={"月数": 0, "成交量比值（按月）": 3},
)

# %% [markdown]
# ## 7. 自己试
#
# - `SHOW_TURN = "2018-12"`：年末的钱是不是格外贵？
# - `BEFORE_END = 1`：只看每月最后一天，利率差和成交量变没变？
# - `FUND = "XLF"`，`VOL_DAYS = 126`。
# - `END = "2011-12-31"`：只看早年，规律更强吗？
#
# 下面一格看任意几只基金每年的成交量比值，改 `PICK`。

# %%
PICK = ["SPY", "IWM", "XLF"]
each = {}
for y in years:
    r = volume_ratio(max(f"{y}-01-01", FIRST), f"{y}-12-31", 1)
    each[pd.Timestamp(f"{y}-06-30")] = r.reindex(PICK)
E.names({t: t for t in PICK})
E.lines(pd.DataFrame(each).T, "月末月初 ÷ 其他日子的成交量，一年一个点", "倍")
