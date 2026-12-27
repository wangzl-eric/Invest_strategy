# flake8: noqa: E402
"""IDEA-066: the two-year bear state and what a momentum rank holds inside it, opened up for the reader (G258).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-02_eda_idea066_bear_gate_momentum`` builds the
walkthrough from these cells and runs them. Description only: prices to 2025-09-30, no later return is read against the
state or the rank, the conditional test that was written is not evaluated, no look is run, nothing is written.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 股市两年累计下跌时，要不要关掉动量（IDEA-066）：自己动手看
#
# **问题**：当大盘过去两年总的是亏的，“追涨”的那批基金和“落后”的那批基金，手里拿的风险是不是换了个样？
#
# **动量**：按过去一年的涨幅给基金排名（跳过最近一个月）。前三分之一叫赢家，后三分之一叫输家。**开关**：大盘基金 SPY 过去两年（504 个交易日）总回报低于零，就叫“熊市状态”，动量关掉。**beta**：股市涨跌 1%，这只基金跟着动多少。
#
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。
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
from knowledge.shared.eda.stats import ols_hac

END = "2025-09-30"  # 看到哪天
BEAR_WINDOW = 504  # 开关回看多少个交易日
MOM_LOOK = 252  # 动量回看多少天
MOM_SKIP = 21  # 动量跳过最近多少天
BETA_WINDOW = 252  # beta 用过去多少天估
MONTH_END = "2009-03-31"  # 手算哪一个月末
STRESS_SHARE = 0.2  # 当月波动最大的这一部分月份，算“动荡”

END = min(pd.Timestamp(END), pd.Timestamp("2025-09-30"))
panel = D.load_etf_panel(C.UNIVERSE, start=C.START, clock=END)
ret, close = panel["ret"], panel["close"]
total = (1 + ret.fillna(0)).cumprod().where(ret.notna() | close.notna())  # 含分红的净值
spy = total["SPY"]
two_year = spy / spy.shift(BEAR_WINDOW) - 1
month_end = C.month_ends(ret.index)
mom = (total.shift(MOM_SKIP) / total.shift(MOM_LOOK) - 1).reindex(month_end)
ranked = mom.notna().sum(axis=1) >= C.MIN_NAMES
state = two_year.reindex(month_end)
bear = (state < 0).astype(float).where(state.notna() & ranked).dropna()  # 1 = 熊市状态

# %% [markdown]
# ## 2. 这是什么东西：大盘和它的两年回报
#
# **怎么看**：第一张图是 SPY 含分红的净值。第二张是它过去两年的总回报，掉到零以下就是开关关掉的时候。灰色底是美国经济衰退。
#
# **说明什么**：两年回报跌到零以下很少见，一来就是连着很多个月。2008 年那次，它比衰退开始得晚，结束得也晚；2020 年那次急跌，两年回报只短暂跌到零下，月末看的开关没有关。

# %%
E.names(
    {"spy": "SPY 净值", "two": "过去两年总回报"}, colors={"spy": E.SLOTS[0], "two": E.SLOTS[1]}
)
E.lines(spy.dropna().to_frame("spy"), "SPY：含分红的净值（起点 1）", "净值")
E.lines(
    (100 * two_year).dropna().to_frame("two"), "SPY 过去两年的总回报：低于零就是熊市状态", "%", digits=1
)

# %% [markdown]
# ## 3. 分布和一起跌
#
# **怎么看**：直方图是每天收益等于几个标准差（对数刻度），黑线是正态分布应有的天数。下面的表是大盘历史上最深的几次下跌。
#
# **说明什么**：大盘、小盘、新兴市场和金融股都有肥尾。两年状态真正要抓的是那种跌了很久的下跌，几周就跌完的急跌它不一定赶得上。

# %%
SHOW = ["SPY", "IWM", "EEM", "XLF"]
E.names({t: t for t in SHOW})
E.histograms(100 * ret[SHOW].loc["2002-01-01":], "每天收益的分布，和正态分布比", columns=2)
deep = X.drawdown_table(ret["SPY"].dropna(), 5)
E.table(
    pd.DataFrame(
        {
            "高点": [str(d)[:10] for d in deep["peak"]],
            "低点": [str(d)[:10] for d in deep["trough"]],
            "跌幅（%）": [100 * v for v in deep["depth"]],
            "跌了几天": [int(v) for v in deep["periods_to_trough"]],
        },
        index=[f"第 {i + 1} 深" for i in range(len(deep))],
    ),
    digits={"跌了几天": 0},
)

# %% [markdown]
# ## 4. 开关这些年的样子
#
# **怎么看**：一行是一段连续关掉的时期。“刚关时比高点低”是开关第一次关掉那天 SPY 已经从高点跌了多少。最后一列是关掉的月份里，过去三个月仍在下跌的占多少。
#
# **说明什么**：关掉的时间几乎全部来自两段长熊市。证据只有两次，这是这张卡最大的弱点。

# %%
off = bear[bear == 1].index
spells = C._spells(bear)
below = 100 * (spy / spy.cummax() - 1)
down = spy / spy.shift(63) - 1 < 0
E.table(
    pd.DataFrame(
        {
            "从": [str(d.date())[:7] for d in spells["first"]],
            "到": [str(d.date())[:7] for d in spells["last"]],
            "几个月": spells["months"].astype(int).values,
            "刚关时比高点低（%）": [below.loc[d] for d in spells["first"]],
            "过去三个月仍在跌（%）": [
                100 * down.reindex(bear.loc[a:b].index).mean()
                for a, b in zip(spells["first"], spells["last"])
            ],
        },
        index=[f"第 {i + 1} 段" for i in range(len(spells))],
    ),
    digits={"几个月": 0, "过去三个月仍在跌（%）": 0},
)
print(f"有开关值的月末 {len(bear)} 个，其中关掉 {len(off)} 个，分 {len(spells)} 段")

# %% [markdown]
# ## 5. 手算一个月末
#
# 开关 = 当天净值 ÷ 两年前净值 − 1，看正负。再把当天的赢家和输家列出来，配上各自的 beta。
#
# **说明什么**：默认日期是 2009 年 3 月底：开关关着；赢家是跌得少、beta 低的，输家是跌得惨、beta 高的。这时照旧追涨，等于押股市继续跌。

# %%
beta = ret.rolling(BETA_WINDOW, min_periods=BETA_WINDOW // 2).cov(ret["SPY"])
beta = beta.div(
    ret["SPY"].rolling(BETA_WINDOW, min_periods=BETA_WINDOW // 2).var(), axis=0
)
t = month_end[month_end <= pd.Timestamp(MONTH_END)][-1]
now, then = spy.loc[t], spy.shift(BEAR_WINDOW).loc[t]
print(
    f"{t.date()}：SPY 净值 {now:.3f}，{BEAR_WINDOW} 天前 {then:.3f}，两年回报 {100 * (now / then - 1):+.1f}%"
)
print("开关：关（熊市状态）" if now / then < 1 else "开关：开")
today = (
    pd.DataFrame({"动量（%）": 100 * mom.loc[t], "beta": beta.loc[t]})
    .dropna()
    .sort_values("动量（%）", ascending=False)
)
third = len(today) // 3
E.table(
    pd.concat([today.head(5), today.tail(5)]),
    digits={"beta": 2},
    caption="动量最高和最低的各 5 只",
)
print(
    f"{len(today)} 只基金；前三分之一平均 beta {today['beta'].head(third).mean():.2f}，后三分之一 {today['beta'].tail(third).mean():.2f}"
)

# %% [markdown]
# ## 6. 研究里的一条检查，再算一遍：熊市状态里，动量押的是什么
#
# 直觉：赢家的平均 beta 减去输家的平均 beta。负数表示这个组合整体在赌股市下跌。
#
# **怎么看**：线是每个月末的差。表里比较开关关着和开着的月份。**t 值**：差别是噪声的话，它通常落在 ±2 以内（这里考虑了相邻月份很像）。
#
# **说明什么**：熊市状态里赢家的 beta 比输家低，方向和卡片说的一样，但和平时的差别不大，t 值不到 2，不能算确定。

# %%
top, bottom = C._terciles(mom)
gap = (
    beta.reindex(month_end).where(top).mean(axis=1)
    - beta.reindex(month_end).where(bottom).mean(axis=1)
).reindex(bear.index)
gap = gap.dropna()
on = bear.reindex(gap.index)
E.names({"gap": "赢家 beta 减输家 beta"}, colors={"gap": E.SLOTS[3]})
E.lines(gap.to_frame("gap"), "每个月末：赢家和输家的 beta 之差", "beta 之差")
fit = ols_hac(
    gap.to_numpy(), np.column_stack([np.ones(len(on)), on.to_numpy()]), lags=6
)
E.table(
    pd.DataFrame(
        {
            "月数": [int((on == 1).sum()), int((on == 0).sum())],
            "平均 beta 之差": [gap[on == 1].mean(), gap[on == 0].mean()],
        },
        index=["开关关着", "开关开着"],
    ),
    digits={"月数": 0, "平均 beta 之差": 2},
)
print(f"关着减开着 {fit['beta'][-1]:+.2f}，t 值 {fit['beta'][-1] / fit['se'][-1]:.2f}")

# %% [markdown]
# ## 7. 状态：衰退、通胀、动荡的月份
#
# **怎么看**：每一类月份里，开关关着的占比，和赢家减输家的平均 beta 差。
#
# **说明什么**：开关和衰退、动荡有重叠，但不是一回事：不少衰退或动荡的月份它还开着。

# %%
idx = gap.index.to_period("M")
rec = X.recession_months(X.nber_cycles(), idx).astype(bool).values
cpi = E.monthly(E.fred("CPIAUCSL", end=str(END.date())))
yoy = (100 * (cpi / cpi.shift(12) - 1)).reindex(idx).values
vol = ret["SPY"].groupby(ret.index.to_period("M")).std().reindex(idx)
rough = (vol >= vol.quantile(1 - STRESS_SHARE)).values
groups = {"全部月末": np.ones(len(gap), bool), "衰退": rec, "非衰退": ~rec, "通胀高于 4%": yoy > 4, "通胀不高于 4%": yoy <= 4, "动荡": rough, "平静": ~rough}  # fmt: skip
E.table(
    pd.DataFrame(
        {
            "月数": {k: int(v.sum()) for k, v in groups.items()},
            "开关关着（%）": {k: 100 * on.values[v].mean() for k, v in groups.items()},
            "平均 beta 之差": {k: gap.values[v].mean() for k, v in groups.items()},
        }
    ),
    digits={"月数": 0, "开关关着（%）": 0, "平均 beta 之差": 2},
)

# %% [markdown]
# ## 8. 自己试
#
# - `BEAR_WINDOW = 252`：改成看一年，关掉的段数变多还是变少？急跌赶得上吗？
# - `MONTH_END = "2020-03-31"`：那一天开关是开是关？赢家和输家的 beta 呢？
# - `MOM_LOOK = 126`：半年动量押的风险一样吗？
# - `END = "2021-12-31"`：只看研究里算次数那两条用的年份。
#
# 下面一格比较几种回看长度下开关关掉的月份，改 `WINDOWS`。

# %%
WINDOWS = [252, 504, 756]
many = {}
for w in WINDOWS:
    r = (spy / spy.shift(w) - 1).reindex(bear.index)
    many[f"{w} 天"] = {
        "关掉的月数": int((r < 0).sum()),
        "段数": len(C._spells((r < 0).astype(float))),
    }
E.table(pd.DataFrame(many).T, digits=0)
