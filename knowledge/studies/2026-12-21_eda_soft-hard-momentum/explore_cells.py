# flake8: noqa: E402
"""IDEA-106: the survey score, the activity score and the gap, computed again cell by cell (G258, 2026-12-24).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-21_eda_soft-hard-momentum`` builds ``eda.ipynb``
from these cells and runs them. Description only: no return of a fund is read against the state, no look is run,
nothing is written. The vintage reader and the publication days are imported from ``state.py``.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

# %% [markdown]
# # 问卷转弱快过实际数据时，要不要把股票和信用债减半（IDEA-106）：自己动手看
#
# **问题**：企业和居民的问卷比实际经济数据更早转弱的时候，股票和信用债是不是就不值得满仓拿着？
#
# 名词：**软数据**是问卷（消费者信心、地区联储的制造业调查），**硬数据**是实际发生的量（就业、工业生产、零售、开工、订单）。**差**是软减硬。差小于门槛叫“状态打开”，卡上的做法是下个月只拿一半。
#
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。所以这一本不会把基金的收益和“状态”放在一起比。
#
# 改了参数那一格，从那里往下按 Shift+Enter；点菜单 Run → Run All Cells 全部重来，不到一分钟。

# %% [markdown]
# ## 1. 参数
# 改完这一格，从这里往下重跑。两个截止日只能往早改。价格和收益这项研究只读到 2021 年底，问卷和经济数据读到 2025 年 9 月。
# 改了参数以后图和表会变，下面文字说的仍是默认参数下的结果。

# %%
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import state as ST

from alpha_research.quant_data.pipelines.ingest_alfred import as_of
from knowledge.shared.eda import data as D
from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E
from knowledge.shared.eda.stats import ols_hac

FUND = "SPY"  # 看哪只基金：SPY（美股）、LQD（高等级公司债）、HYG（高收益债）、EMB（新兴市场债）
END = "2025-09-30"  # 问卷和经济数据看到哪天
RET_END = "2021-12-31"  # 价格和收益看到哪天
PRICE_START = "2000-08-01"  # 价格从哪天看起
WINDOW = 12  # 动量是几个月的变化（研究里试过 12 和 6）
THRESHOLD = 0.0  # 差小于它，状态打开（研究里试过 0 和 -0.5）
USE_MICHIGAN = True  # 软数据里要不要密歇根消费者信心
MONTH_END = "2008-06-30"  # 手算哪一个月末
STRESS_SHARE = 0.2  # 当月波动最大的这一部分月份，算“动荡”

END = min(pd.Timestamp(END), pd.Timestamp("2025-09-30"))
RET_END = min(pd.Timestamp(RET_END), END, pd.Timestamp("2021-12-31"))
CARRIERS = ["SPY", "LQD", "HYG", "EMB"]
E.names(
    {
        "SPY": "美股 SPY",
        "LQD": "高等级公司债 LQD",
        "HYG": "高收益债 HYG",
        "EMB": "新兴市场债 EMB",
        "S": "软数据得分（问卷）",
        "H": "硬数据得分（实际）",
        "G": "差（软减硬）",
    }
)
print(f"问卷和经济数据到 {END.date()}，价格和收益到 {RET_END.date()}")

# %% [markdown]
# ## 2. 这是什么东西：要减仓的四只基金
#
# **怎么看**：每条线是一只基金从它开始那天起投 100 元、分红再投，到现在值多少。灰色是美国经济衰退（由 NBER，美国认定衰退的机构，事后划定）。
#
# **说明什么**：卡上说的“减半”，减的就是这些东西的仓位。它们长期向上，所以少拿本身就要付代价：少拿的那部分收益没有了。

# %%
ret = D.load_etf_panel(CARRIERS, start=PRICE_START, clock=RET_END)["ret"]
level = pd.DataFrame({c: 100 * (1 + ret[c].dropna()).cumprod() for c in CARRIERS})
E.lines(level, "四只基金：100 元变成多少（分红再投）", "元", digits=0)
E.table(
    pd.DataFrame(
        {
            "从哪天起": [str(level[c].first_valid_index().date()) for c in CARRIERS],
            "期末值（元）": [level[c].dropna().iloc[-1] for c in CARRIERS],
            "年波动（%）": [100 * ret[c].std() * 252**0.5 for c in CARRIERS],
        },
        index=CARRIERS,
    )
)

# %% [markdown]
# ## 3. 分布：好日子和坏日子长什么样
#
# **怎么看**：第一组小图的横轴是当天收益等于几个标准差（标准差是“平常一天的波动”），纵轴是天数（对数刻度），黑线是正态分布应该有的天数。第二张是选定基金每个月的收益，黑线是同样宽度的正态分布。
#
# **说明什么**：柱子伸到黑线外面就是肥尾：大跌大涨比正态分布想的多得多。默认的美股按月看偏度是负的：最大的几次跌比最大的几次涨更狠。

# %%
E.histograms(ret, "每天收益的分布，和正态分布比", columns=2)
monthly = (1 + ret[FUND].dropna()).resample("ME").prod().sub(1) * 100
monthly = monthly[monthly.index <= RET_END]
width = monthly.std() / 3
grid = np.arange(monthly.min() - width, monthly.max() + width, width)
normal = np.exp(-0.5 * ((grid - monthly.mean()) / monthly.std()) ** 2)
normal *= len(monthly) * width / (monthly.std() * (2 * np.pi) ** 0.5)
fig = go.Figure(
    go.Histogram(
        x=monthly,
        xbins=dict(start=grid[0], end=grid[-1], size=width),
        name=E.name(FUND),
        marker_color="#257de0",
    )
)
fig.add_scatter(x=grid, y=normal, name="同样宽度的正态分布", line=dict(color=E.INK))
fig.update_layout(
    title=f"{E.name(FUND)}：每月收益的分布（偏度 {monthly.skew():.2f}）",
    xaxis_title="当月收益（%）",
    yaxis_title="月数",
    template="none",
    height=360,
    bargap=0.05,
    legend=dict(orientation="h"),
)
fig.show()


def shape(x):
    return {
        "个数": len(x),
        "平均（%）": x.mean(),
        "中位数（%）": x.median(),
        "偏度": x.skew(),
        "超额峰度": x.kurt(),
    }


daily = 100 * ret[FUND].dropna()
E.table(
    pd.DataFrame({"每天": shape(daily), "每月": shape(monthly)}).T,
    digits={"个数": 0, "平均（%）": 2, "中位数（%）": 2, "偏度": 2},
)


def extremes(x, fmt):
    lo, hi = x.nsmallest(5), x.nlargest(5)
    return pd.DataFrame(
        {
            "最差的时间": lo.index.strftime(fmt),
            "收益（%）": lo.values,
            "最好的时间": hi.index.strftime(fmt),
            "收益（%） ": hi.values,
        },
        index=range(1, 6),
    )


E.table(extremes(daily, "%Y-%m-%d"), digits=2, caption="最差和最好的五天")
E.table(extremes(monthly, "%Y-%m"), digits=2, caption="最差和最好的五个月")

# %% [markdown]
# ## 4. 什么时候一起跌
#
# **怎么看**：线在零就是在历史最高点；线在 -20 就是比之前最高点少了两成。
#
# **说明什么**：2008 年四只一起深跌：信用债在那时并不是股票的避风港。下面的表是选定基金最深的几次，从高点到低点、再到收复各用了多少个交易日。

# %%
wealth = (1 + ret.fillna(0)).cumprod().where(ret.notna())
dd = 100 * (wealth / wealth.cummax() - 1)
E.lines(dd, "比历史最高点低多少（下面越深，亏得越多）", "%", digits=1)
deep = X.drawdown_table(ret[FUND], n=5)
worst = pd.DataFrame(
    {
        "高点": [str(d)[:10] for d in deep["peak"]],
        "低点": [str(d)[:10] for d in deep["trough"]],
        "收复": ["还没有" if pd.isna(d) else str(d)[:10] for d in deep["recovery"]],
        "跌了（%）": [100 * float(x) for x in deep["depth"]],
        "到低点用了几天": [int(x) for x in deep["periods_to_trough"]],
    },
    index=range(1, len(deep) + 1),
)
E.table(worst, digits={"到低点用了几天": 0}, caption=f"{E.name(FUND)} 最深的几次回撤")

# %% [markdown]
# ## 5. 状态：衰退、通胀、动荡的月份里它怎么样
#
# **怎么看**：每一行是一类月份，把选定基金**那个月自己的**收益归到那个月的状态里（只是描述同一个月发生了什么，不是预测）。CPI 是消费价格比一年前涨了多少；“动荡”是美股当月每天的波动排在最大的那一部分。
#
# **说明什么**：衰退和动荡的月份平均是亏的，这正是想躲开的月份。难处在于：这些标签要到事后才知道。

# %%
spy = D.load_etf_panel(["SPY"], start=PRICE_START, clock=RET_END)["ret"]["SPY"]
vol = spy.groupby(spy.index.to_period("M")).std()
m = monthly.copy()
m.index = m.index.to_period("M")
rec = X.recession_months(X.nber_cycles(), m.index).astype(bool)
cpi = E.monthly(E.fred("CPIAUCSL", end=str(RET_END.date())))
yoy = 100 * (cpi / cpi.shift(12) - 1)
yoy = yoy.reindex(m.index)
rough = vol.reindex(m.index) >= vol.reindex(m.index).quantile(1 - STRESS_SHARE)
groups = {
    "全部月份": m.notna(),
    "衰退": rec,
    "不在衰退": ~rec,
    "通胀低于 2%": yoy < 2,
    "通胀 2% 到 4%": (yoy >= 2) & (yoy <= 4),
    "通胀高于 4%": yoy > 4,
    "动荡": rough,
    "平静": ~rough,
}
rows = {
    k: {
        "月数": int(v.sum()),
        "平均每月（%）": m[v].mean(),
        "中位数（%）": m[v].median(),
        "最差的月（%）": m[v].min(),
    }
    for k, v in groups.items()
}
by_state = pd.DataFrame(rows).T.astype({"月数": int})
E.table(by_state, digits=2, caption=f"{E.name(FUND)} 按同一个月的状态分组")
E.bars(
    by_state[["平均每月（%）"]],
    f"{E.name(FUND)}：按同一个月的状态分组的平均月收益",
    "% 每月",
    digits=2,
)

# %% [markdown]
# ## 6. 卡上的信号：问卷和实际数据各走各的
#
# 每个月末只用**那一天已经公布**的数字（之后的修改不许用）。每个序列先算 `WINDOW` 个月的变化，再看它在过去十年的变化里算大还是小（减平均、除以标准差，这叫 z 值：0 是平常，-1 是明显偏弱）。问卷的 z 值平均起来是软数据得分，实际数据的平均是硬数据得分。
#
# **怎么看**：第一组小图是每个序列自己的 z 值（疫情那几个月实际数据的变化大得离谱，把别的年份压扁了，用鼠标框选可以放大）；第二张是两个得分；第三张是差，橙色底的月份状态打开。
#
# **说明什么**：问卷的得分来回摆得很勤。2008 年和 2020 年两边都掉到很低；另一些时候问卷很弱、实际数据不弱（比如 2022 年），状态也打开。

# %%
SOFT = ([ST.MICHIGAN] if USE_MICHIGAN else []) + ST.REGIONAL
NAMES = {
    "UMCSENT": "密歇根消费者信心",
    "GACDFNA066MNFRBPHI": "费城联储 总体活动",
    "NOCDFNA066MNFRBPHI": "费城联储 新订单",
    "GACDINA066MNFRBNY": "纽约联储 总体活动",
    "NOCDINA066MNFRBNY": "纽约联储 新订单",
    "PAYEMS": "非农就业",
    "INDPRO": "工业生产",
    "RSAFS": "零售销售",
    "HOUST": "新屋开工",
    "DGORDER": "耐用品订单",
}
raw = ST.load_rows(SOFT + ST.HARD)
public = {}
for sid, obs in raw.items():
    p = ST.public_rows(sid, obs[obs.date <= END])  # 改成“公众哪天能看到”的日期
    public[sid] = p[p.realtime_start <= END]  # 再按这个日期截断
days = D.load_etf_panel(["SPY"], start="2000-08-01", clock=END)["ret"].index
ends = ST.month_ends(days, end=END)
z = pd.DataFrame(
    {
        sid: [ST.z_of(as_of(obs, t), WINDOW, sid in ST.HARD)[0] for t in ends]
        for sid, obs in public.items()
    },
    index=ends,
)
score = pd.DataFrame({"S": z[SOFT].mean(axis=1), "H": z[ST.HARD].mean(axis=1)})
score["G"] = score["S"] - score["H"]
on = score["G"] < THRESHOLD
if WINDOW == 12 and USE_MICHIGAN:  # 和研究当时存下来的差对一下
    saved = pd.read_csv(
        HERE / "results" / "state_monthly.csv.gz", index_col=0, parse_dates=True
    )
    off = (score["G"] - saved["G|w12_t0_mich"].reindex(score.index)).abs().max()
    print(f"和研究当时存下来的差相比，最大相差 {off:.4f}")
E.panels(z.rename(columns=NAMES), "每个序列的 z 值（0 是平常）", "z 值", columns=2)
E.lines(score[["S", "H"]], "软数据得分和硬数据得分", "z 值")
gap = go.Figure(
    go.Scatter(x=score.index, y=score["G"].round(3), name=E.name("G"), line_color=E.INK)
)
first = None
for t, flag in on.items():
    if flag and first is None:
        first = t
    if not flag and first is not None:
        gap.add_vrect(x0=first, x1=t, fillcolor="#f47230", opacity=0.22, line_width=0)
        first = None
if first is not None:
    gap.add_vrect(
        x0=first, x1=on.index[-1], fillcolor="#f47230", opacity=0.22, line_width=0
    )
gap.add_hline(y=THRESHOLD, line_dash="dot", line_color=E.GREY)
gap.update_layout(
    title=f"差（软减硬）：橙色是状态打开的月份，占 {on.mean():.0%}",
    yaxis_title="z 值之差",
    template="none",
    height=360,
    showlegend=False,
)
gap.show()

# %% [markdown]
# ## 7. 手算一个月末
#
# 选 `MONTH_END`。表里每一行照定义一步步算：那天看得到的最新月份、它的读数、`WINDOW` 个月前的读数、变化，过去十年同样长度的变化的平均和标准差，最后 z =（变化 − 平均）÷ 标准差。就业等实际数据的“变化”按百分比（对数差）算。
#
# **说明什么**：默认这个月末（2008 年年中）两边都弱，但问卷更弱，所以状态打开。换一个日期看看哪几个序列在拉动。
#
# 来源：表里的密歇根消费者信心是 University of Michigan, Surveys of Consumers 的读数，经 FRED 取得（`UMCSENT`）。

# %%
t = ends[ends <= max(pd.Timestamp(MONTH_END), ends[0])][-1]
table = {}
for sid, obs in public.items():
    v = as_of(obs, t).dropna()
    v = v.reindex(pd.date_range(v.index.min(), v.index.max(), freq="MS"))
    hard = sid in ST.HARD
    base = 100 * np.log(v) if hard else v
    change = base - base.shift(WINDOW)
    last = v.last_valid_index()
    past = change[last - pd.DateOffset(months=120) : last].iloc[:-1].dropna()
    table[NAMES[sid]] = {
        "最新月份": str(last.date())[:7],
        "当时读数": v[last],
        "几个月前读数": v.get(last - pd.DateOffset(months=WINDOW)),
        "变化": change[last],
        "过去平均": past.mean(),
        "过去标准差": past.std(),
        "z": (change[last] - past.mean()) / past.std(),
    }
hand = pd.DataFrame(table).T.infer_objects()
E.table(hand, digits={"z": 2}, caption=f"{t.date()} 这一天能看到的数字")
s_hand = hand["z"].iloc[: len(SOFT)].mean()
h_hand = hand["z"].iloc[len(SOFT) :].mean()
print(f"软 {s_hand:+.2f}，硬 {h_hand:+.2f}，差 {s_hand - h_hand:+.2f}；门槛 {THRESHOLD}")
print("状态打开" if s_hand - h_hand < THRESHOLD else "状态关闭")
print(f"和上面整段算的差相比，相差 {abs(s_hand - h_hand - score.loc[t, 'G']):.6f}")

# %% [markdown]
# ## 8. 研究里的两条检查，从原始数据再算一遍
#
# 第一条：**问卷是不是走在实际数据前面**。直觉：如果差今天很低，之后几个月硬数据得分应该往下走。做法是回归，因变量是硬数据得分在之后 k 个月的变化，自变量是今天的差和硬数据自己过去三个月的变化。反过来也算一次（差能不能反过来预测问卷）。t 值是“系数是它自己误差的几倍”，大约超过 2 才算不像碰巧。这里比的是经济数据，不是收益。
#
# 第二条：**状态是不是连得住**。如果打开一个月就关，跟着它买卖只是白付手续费。
#
# **怎么看**：“正向”那几行系数为正、t 值大于 2，就是问卷走在前面。“反向”那几行如果系数为正、t 值大，才说明是问卷在追实际数据。
#
# **说明什么**：默认参数下问卷确实领先实际数据，在 3 和 6 个月尤其清楚；反向的系数是负的。领先经济数据不等于能在股票上赚钱：股票市场看到问卷时不会等实际数据。

# %%
LEADS = (1, 3, 6)  # 看之后几个月


def lead(y_side, x, k):
    d = pd.concat(
        [y_side.shift(-k) - y_side, x, y_side - y_side.shift(3)], axis=1
    ).dropna()
    X_ = np.column_stack([np.ones(len(d)), d.iloc[:, 1], d.iloc[:, 2]])
    fit = ols_hac(d.iloc[:, 0].to_numpy(), X_, lags=k)
    return {
        "系数": fit["beta"][1],
        "t": fit["beta"][1] / fit["se"][1],
        "月数": len(d),
    }


res = {}
for k in LEADS:
    res[f"正向：差 → 之后 {k} 个月硬数据"] = lead(score["H"], score["G"], k)
    res[f"反向：负的差 → 之后 {k} 个月软数据"] = lead(score["S"], -score["G"], k)
res = pd.DataFrame(res).T.astype({"月数": int})
E.table(res, digits={"系数": 2, "t": 2, "月数": 0})

spells, cur = [], 0
for flag in on:
    cur = cur + 1 if flag else 0
    if cur == 1:
        spells.append(1)
    elif cur:
        spells[-1] = cur
flips = int((on.astype(int).diff().abs() > 0).sum())
E.table(
    pd.DataFrame(
        {
            "打开的月份占比（%）": [100 * on.mean()],
            "段数": [len(spells)],
            "一段的中位长度（月）": [float(np.median(spells)) if spells else 0.0],
            "最长一段（月）": [max(spells, default=0)],
            "每年开关次数": [flips / (len(on) / 12)],
        },
        index=["状态"],
    ),
    digits={"段数": 0, "最长一段（月）": 0},
)

# %% [markdown]
# ## 9. 自己试
#
# 改第 1 节的参数再全部重跑，比如：
#
# - `THRESHOLD = -0.5`：只有差得明显才算，打开的月份少多少？
# - `WINDOW = 6`：动量算得快一点，状态会不会变得来回跳？
# - `USE_MICHIGAN = False`：去掉消费者信心，2022 年状态还打开吗？
# - `FUND = "HYG"`：第 3、4、5 节换成高收益债。
# - `MONTH_END = "2020-03-31"`：手算疫情那个月。
#
# 下面一格列出任意一年每个月末的得分，改 `YEAR` 就行。

# %%
YEAR = 2022  # 想看哪一年
pick = score[score.index.year == YEAR].copy()
pick.index = pick.index.strftime("%Y-%m-%d")
pick["状态"] = np.where(pick["G"] < THRESHOLD, "打开", "关闭")
E.table(pick, digits=2)
