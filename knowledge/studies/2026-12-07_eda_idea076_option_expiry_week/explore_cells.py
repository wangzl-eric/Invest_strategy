# flake8: noqa: E402
"""IDEA-076: the option-expiration week, its calendar and its trading volume, opened up for the reader (G258).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-07_eda_idea076_option_expiry_week`` builds
``eda.ipynb`` from these cells and runs them. Description only: prices and volume to 2025-09-30, no return is grouped
by the calendar window, VIX is not read here, no look is run, nothing is written.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 期权到期那一周，股市有没有不一样（IDEA-076）：自己动手看
#
# **问题**：每个月第三个星期五股票期权到期。做市商为期权做的对冲要在那一周拆掉，这件事在数据里看得见吗？
#
# **期权**是“以约定价格买卖股票的权利”。卖给别人期权的做市商会同时买卖股票来抵掉风险，这叫**对冲**。期权到期，对冲就要拆掉。
#
# 研究里把到期日所在的那一周叫**到期周**，到期日之后的 5 个交易日叫**到期后一周**。
#
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。所以这里只看日历本身和成交量，不把收益按这两个周分组。
#
# 改了参数那一格，从那里往下按 Shift+Enter；点菜单 Run → Run All Cells 全部重来，一分钟以内。

# %% [markdown]
# ## 1. 参数
# 截止日最晚到 2025-09-30，只能往早改。改了参数以后图和表会变，下面文字说的仍是默认参数下的结果。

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
SHOW_MONTH = "2021-03"  # 手算哪一个月（2000-04 以后）
VOL_DAYS = 63  # “平常的成交量”用过去多少天的中位数
DAYS_AFTER = 5  # 到期后算几个交易日
STRESS_SHARE = 0.2  # 当月波动最大的这一部分月份，算“动荡”

END = min(pd.Timestamp(END), pd.Timestamp("2025-09-30"))
panel = D.load_etf_panel(C.EQUITY, start=C.START, clock=END)  # 股票类 ETF
ret = panel["ret"].dropna(how="all")
sessions = ret.index
volume = panel["volume"].reindex(sessions).where(lambda v: v > 0)
relative = volume / volume.rolling(
    VOL_DAYS, min_periods=min(40, VOL_DAYS)
).median().shift(
    1
)  # 相对平常的几倍
exp = C.expirations(sessions)
week = C.week_state(sessions, exp)
state = week["state"].where(week["state"] == 1, 0.0)  # 先只留到期周
month = week["month"].where(week["state"] == 1, None)
for _, r in exp.iterrows():  # 再按 DAYS_AFTER 标出到期后的日子
    after = sessions[r["pos"] + 1 : r["pos"] + 1 + DAYS_AFTER]
    after = after[state.loc[after].to_numpy() != 1]
    state.loc[after], month.loc[after] = -1, r["month"]
FIRST = str(C.SCORE_START.date())

# %% [markdown]
# ## 2. 这是什么东西：基金本身
#
# **怎么看**：彩色线是这只基金含分红的净值，灰色底是美国经济衰退。下面的直方图是每天涨跌的分布（对数刻度），黑线是正态分布。
#
# **说明什么**：这是“原料”：大跌集中在少数几段时期，大涨大跌的天数比正态分布多得多。到期周要在这么大的噪声里被看出来。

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
# ## 3. 日历本身
#
# 到期日是当月第三个星期五；那天休市就提前到上一个交易日。
#
# **怎么看**：第一张表是被节日挪动过的到期日。柱图是到期周和到期后的日子落在每月几号。
#
# **说明什么**：到期周总在每月中旬，到期后那一段在下旬。所以这个“信号”和“月中还是月末”分不开，做研究时要另外对照。

# %%
moved = exp[exp["moved"]]
E.table(
    pd.DataFrame(
        {"实际到期日": [str(d.date()) for d in moved["E"]]}, index=moved["month"].values
    )
)
inside = state.loc[FIRST:]
dom = (
    pd.DataFrame({"w": inside == 1, "a": inside == -1}).groupby(inside.index.day).sum()
)
dom = dom[dom.sum(axis=1) > 0]
E.names({"w": "到期周", "a": "到期后"}, colors={"w": E.SLOTS[0], "a": E.SLOTS[1]})
E.bars(dom.set_axis([f"{d}日" for d in dom.index]), "两类日子落在每月几号（交易日个数）", "天数", digits=0)
size = pd.Series(state.to_numpy(), index=month.to_numpy())  # 按到期月份数到期周的天数
lengths = size[size == 1].groupby(level=0).size().value_counts().sort_index()
print(
    f"到期日共 {len(exp)} 个；到期周有几个交易日："
    + "，".join(f"{k} 天的 {v} 个" for k, v in lengths.items())
)
print(
    f"到期周占 {100 * (inside == 1).mean():.0f}% 的交易日，到期后占 {100 * (inside == -1).mean():.0f}%"
)

# %% [markdown]
# ## 4. 手算一个月
#
# 相对成交量 = 当天成交量 ÷ 过去 `VOL_DAYS` 天成交量的中位数。到期周的平均除以到期后的平均，就是那个月的比值。信号在前一天收盘就知道了，因为日历是事先定好的。
#
# **说明什么**：默认这个月是一个季度到期月：到期那天和前一天成交明显高于平常，可是到期后那一周也不低，两周的比值离 1 很近。

# %%
pick = month[month == SHOW_MONTH].index
rows = pd.DataFrame(
    {
        "星期": ["一二三四五六日"[d.weekday()] for d in pick],
        "属于": ["到期周" if state[d] == 1 else "到期后" for d in pick],
        "成交量（百万股）": volume.loc[pick, FUND].values / 1e6,
        "相对平常（倍）": relative.loc[pick, FUND].values,
    },
    index=[str(d.date()) for d in pick],
)
E.table(rows, digits={"相对平常（倍）": 2})
w_mean, a_mean = (
    rows.loc[rows["属于"] == "到期周", "相对平常（倍）"].mean(),
    rows.loc[rows["属于"] == "到期后", "相对平常（倍）"].mean(),
)
print(f"{SHOW_MONTH}：到期周平均 {w_mean:.2f}，到期后平均 {a_mean:.2f}，比值 {w_mean / a_mean:.2f}")

# %% [markdown]
# ## 5. 研究里的两条检查，再算一遍：成交量
#
# 直觉：如果大家真的在到期时拆对冲，到期日和到期周的成交应该比平常多。每只基金算一个比值，再取全部基金中间那个（中位数），避免个别基金带偏。
#
# **怎么看**：线是每年的比值，1 表示没有差别。表是整段的数。
#
# **说明什么**：方向对，但幅度很小：到期日只比别的星期五多一点点，季度到期月明显一些；到期周比之后一周多几个百分点。


# %%
def day_ratio(lo, hi):
    """每只基金：到期日的相对成交量中位数 ÷ 其他星期五的。"""
    rv = relative.loc[lo:hi]
    is_e = rv.index.isin(exp["E"])
    is_q = rv.index.isin(exp.loc[exp["quarterly"], "E"])
    friday = (rv.index.day_of_week == 4) & ~is_e
    base = rv[friday].median()
    out = pd.DataFrame(
        {
            "all": rv[is_e].median() / base,
            "monthly": rv[is_e & ~is_q].median() / base,
            "quarter": rv[is_q].median() / base,
            "n": rv[is_e].notna().sum(),
        }
    )
    return out[out["n"] >= (12 if len(rv) > 260 else 6)].drop(columns="n")


def week_ratio(lo, hi):
    """每只基金：到期周平均相对成交量 ÷ 到期后的。"""
    rv, st = relative.loc[lo:hi], state.loc[lo:hi]
    return (rv[st == 1].mean() / rv[st == -1].mean()).dropna()


years = range(int(FIRST[:4]), END.year + 1)
series = pd.DataFrame(
    {
        "day": {
            pd.Timestamp(f"{y}-06-30"): day_ratio(f"{y}-01-01", f"{y}-12-31")[
                "all"
            ].median()
            for y in years
        },
        "week": {
            pd.Timestamp(f"{y}-06-30"): week_ratio(f"{y}-01-01", f"{y}-12-31").median()
            for y in years
        },
    }
)
E.names(
    {"day": "到期日 ÷ 其他星期五", "week": "到期周 ÷ 到期后"},
    colors={"day": E.SLOTS[3], "week": E.SLOTS[0]},
)
E.lines(series, "成交量的两个比值，一年一个点（全部股票 ETF 的中位数）", "倍", digits=3)
whole = day_ratio(FIRST, str(END.date()))
weekly = week_ratio(FIRST, str(END.date()))
E.table(
    pd.DataFrame(
        {
            "中位比值": [
                whole["all"].median(),
                whole["monthly"].median(),
                whole["quarter"].median(),
                weekly.median(),
            ],
            "大于 1 的基金占比（%）": [
                100 * (s > 1).mean()
                for s in (whole["all"], whole["monthly"], whole["quarter"], weekly)
            ],
        },
        index=["到期日（全部）", "到期日（非季度月）", "到期日（季度月）", "到期周 ÷ 到期后"],
    ),
    digits={"中位比值": 3, "大于 1 的基金占比（%）": 0},
)

# %% [markdown]
# ## 6. 状态：衰退、通胀、动荡的月份里成交量比值
#
# **怎么看**：每个月先算“到期周 ÷ 到期后”（各基金的中位数），再按月份类型求平均和中位数。
#
# **说明什么**：各类月份的比值都略高于 1，衰退、高通胀、动荡的月份并没有让它消失；差别最明显的是季度到期月和其他月。

# %%
rv_long = relative.loc[FIRST:].stack().rename("rv").to_frame()
rv_long["state"] = state.reindex(rv_long.index.get_level_values(0)).to_numpy()
rv_long["month"] = month.reindex(rv_long.index.get_level_values(0)).to_numpy()
rv_long = rv_long[rv_long["state"] != 0]
means = (
    rv_long.groupby(["month", rv_long.index.get_level_values(1), "state"])["rv"]
    .mean()
    .unstack("state")
)
by_month = (means[1.0] / means[-1.0]).dropna().groupby(level=0).median()
idx = pd.PeriodIndex(by_month.index, freq="M")
rec = X.recession_months(X.nber_cycles(), idx).astype(bool).values
cpi = E.monthly(E.fred("CPIAUCSL", end=str(END.date())))
yoy = (100 * (cpi / cpi.shift(12) - 1)).reindex(idx).values
vol = ret["SPY"].groupby(sessions.to_period("M")).std().reindex(idx)
rough = (vol >= vol.quantile(1 - STRESS_SHARE)).values
quarter = idx.month.isin([3, 6, 9, 12])
groups = {"全部月份": np.ones(len(idx), bool), "衰退": rec, "非衰退": ~rec, "通胀高于 4%": yoy > 4, "通胀不高于 4%": yoy <= 4, "动荡": rough, "平静": ~rough, "季度到期月": quarter, "其他月": ~quarter}  # fmt: skip
E.table(
    pd.DataFrame(
        {
            "月数": {k: int(v.sum()) for k, v in groups.items()},
            "平均比值": {k: by_month.values[v].mean() for k, v in groups.items()},
            "中位比值": {
                k: np.median(by_month.values[v]) if v.any() else np.nan
                for k, v in groups.items()
            },
        }
    ),
    digits={"月数": 0, "平均比值": 3, "中位比值": 3},
)

# %% [markdown]
# ## 7. 自己试
#
# - `FUND = "XLF"`（金融股），`SHOW_MONTH = "2008-09"`：出事的月份里日历还看得见吗？
# - `DAYS_AFTER = 3`：到期后只算三天。
# - `VOL_DAYS = 126`：换一个“平常”的定义，比值变不变？
# - `END = "2021-12-31"`：去掉每天都有期权到期的那几年。
#
# 下面一格看任意一只基金每年的到期日比值，改 `PICK`。

# %%
PICK = ["SPY", "IWM", "XLF"]
by_year = {}
for y in years:
    r = day_ratio(f"{y}-01-01", f"{y}-12-31")["all"]
    by_year[pd.Timestamp(f"{y}-06-30")] = r.reindex(PICK)
E.names({t: t for t in PICK})
E.lines(pd.DataFrame(by_year).T, "到期日 ÷ 其他星期五，一年一个点", "倍")
