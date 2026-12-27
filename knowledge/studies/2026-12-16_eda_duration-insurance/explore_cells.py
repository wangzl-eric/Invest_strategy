# flake8: noqa: E402
"""IDEA-103: the bond sleeve, its trend score and the dated bears, computed again from the lake (G258, 2026-12-24).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-16_eda_duration-insurance`` builds ``eda.ipynb``
from these cells and runs them. Description only: no later return is sorted by the score, no rule's book is run,
nothing is written. Data start in 1993 (earlier years are reserved) and stop at 2021-12-31.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 债券跌了一阵就先卖掉，算不算买保险：自己动手看
#
# 问题只有一句：国债自己的价格趋势，能不能让人在长达一年以上的债券熊市里少亏？
#
# 这一本让你换期限、换回看的月数、换熊市的定义、换一天，重新算一遍。改了第一个代码格里的参数，从那里往下按 Shift+Enter；全部重来点菜单 Run → Run All Cells。
#
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。

# %% [markdown]
# ## 1. 参数
# `MATURITY` 是看几年期的国债（10 或 5）。`START`、`END` 只能在 1993 年到 2021 年之间（更早的年份留给以后的检验）。
# `LOOKBACK` 是趋势回看几个月。`SEEN_LATER` 是收益率晚几天才看得到：研究当时按晚一天记账（算得分和划熊市时照此归月）。`ZIGZAG`、`MIN_MONTHS`、`MIN_RISE` 定义什么叫“长熊市”。`DATE` 是手算的那一天（超出所选年份时自动挪到范围里）。

# %%
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from core.paths import shared_path
from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

MATURITY = 10
START = "1993-01-01"
END = "2021-12-31"
LOOKBACK = 12
SEEN_LATER = 1  # 天
ZIGZAG = 0.75  # 收益率掉头多少个百分点才算一段结束
MIN_MONTHS = 9
MIN_RISE = 1.25  # 百分点
DATE = "1994-03-31"

START = max(pd.Timestamp(START), pd.Timestamp(E.FIRST))
END = min(pd.Timestamp(END), pd.Timestamp("2021-12-31"))
BOND = f"bd{MATURITY}"
first_full = START + pd.DateOffset(months=max(LOOKBACK, 1))  # 要先攒够回看的月数
DATE = min(max(pd.Timestamp(DATE), first_full), END)
E.names(
    {
        "bd10": "10 年期国债",
        "bd5": "5 年期国债",
        "stk": "股票",
        "y10": "10 年期收益率",
        "y5": "5 年期收益率",
        "bill": "3 个月利率",
    }
)
print(f"看 {MATURITY} 年期，{START:%Y-%m-%d} 到 {END:%Y-%m-%d}，回看 {LOOKBACK} 个月")

# %% [markdown]
# ## 2. 这是什么东西
# 一直拿着一张“剩 10 年（或 5 年）”的国债。每天赚利息减短期利率，再加价格变动：
#
# $$r_t = \frac{y_{t-1}-b_{t-1}}{252} - D\,(y_t-y_{t-1})$$
#
# 符号说明：$y$ 是国债收益率，$b$ 是 3 个月利率，$D$ 是久期（收益率升 1 个百分点，价格大约跌百分之几）。
#
# 怎么看：图是三条利率；下表把 `DATE` 前最后一个交易日按公式手算一遍。说明什么：利息部分每天很小，涨跌几乎全来自收益率的变动。


# %%
def fred(series):
    return E.fred(series, str(START.date()), str(END.date())) / 100


def duration(n, y):  # 面值发行的 n 年期国债的久期
    return (1 - (1 + y / 2) ** (-2 * n)) / y


y = pd.concat({"y10": fred("DGS10"), "y5": fred("DGS5"), "bill": fred("DTB3")}, axis=1)
y = y.dropna(subset=["y10", "y5"]).ffill().dropna()
r = pd.DataFrame(index=y.index)
for n in (10, 5):
    yy = y[f"y{n}"]
    r[f"bd{n}"] = (yy.shift() - y.bill.shift()) / 252 - duration(
        n, yy.shift()
    ) * yy.diff()
ff = pd.read_parquet(
    shared_path("data_lake/clean/ken_french/factors/us/native", "table=ff3_daily"),
    filters=[("date", ">=", START), ("date", "<=", END)],
)
r["stk"] = ff[ff.series == "Mkt-RF"].set_index("date")["value"]
r = r.dropna()


def monthly(frame):  # 按“看得到的那天”归到月份
    return (
        frame.set_axis(frame.index + pd.Timedelta(days=SEEN_LATER))
        .loc[:END]
        .resample("ME")
    )


m = (1 + r).resample("ME").prod() - 1  # 按成交日归月：和股票比较时用
seen = (1 + r[["bd10", "bd5"]]).pipe(monthly).prod() - 1  # 算得分时用
ym = monthly(y).last()

E.lines(y * 100, f"利率：最后一天 10 年期 {y.y10.iloc[-1]:.2%}，3 个月 {y.bill.iloc[-1]:.2%}", "%")
day = y.loc[:DATE].index[-1]
prev = y.loc[:day].iloc[-2]
today = y.loc[day]
D = duration(MATURITY, prev[f"y{MATURITY}"])
carry = (prev[f"y{MATURITY}"] - prev.bill) / 252
price = -D * (today[f"y{MATURITY}"] - prev[f"y{MATURITY}"])
# fmt: off
hand = {"前一天收益率%": prev[f"y{MATURITY}"] * 100, "前一天短期利率%": prev.bill * 100, "当天收益率%": today[f"y{MATURITY}"] * 100,
        "久期": D, "利息部分%": carry * 100, "价格部分%": price * 100, "当天超额收益%": (carry + price) * 100}
# fmt: on
E.table(pd.DataFrame(hand, index=[f"{day:%Y-%m-%d}"]), digits=3)

# %% [markdown]
# ## 3. 收益长什么样
# 怎么看：横轴是日收益除以自己的标准差，纵轴是天数（对数刻度），黑线是钟形的正态分布应该有的天数。伸到黑线外面的柱子就是“厚尾”：极端的日子比钟形曲线多。超额峰度大于零就是这个意思。
#
# 说明什么：国债也有厚尾，但比股票轻得多。下表给出最差的一天和一个月发生在什么时候。

# %%
cols = ["bd10", "bd5", "stk"]
E.histograms(
    r[cols], f"日收益分布：股票的超额峰度 {r.stk.kurt():.1f}，10 年期国债 {r.bd10.kurt():.1f}", columns=3
)
# fmt: off
tails = {E.name(c): {"偏度（月）": m[c].skew(), "最差一天%": r[c].min() * 100, "哪一天": f"{r[c].idxmin():%Y-%m-%d}",
                     "最差一月%": m[c].min() * 100, "哪个月": f"{m[c].idxmin():%Y-%m}"} for c in cols}
# fmt: on
E.table(pd.DataFrame(tails).T, digits=2)

# %% [markdown]
# ## 4. 什么时候一起跌
# 怎么看：图是国债和股票各自从前期高点回落了多少，灰底是美国经济衰退。表是股票最差的十个月里，国债同一个月怎样。
#
# 说明什么：股票大跌的月份，国债多数是涨的，也就是它在组合里当缓冲。所以“卖掉国债”这个动作本身有代价：可能正好在股灾前把缓冲拿掉。

# %%
wealth = (1 + m[[BOND, "stk"]]).cumprod()
dd = (wealth / wealth.cummax().clip(lower=1) - 1) * 100
E.lines(
    dd,
    f"最深回落：{E.name(BOND)} {dd[BOND].min():.0f}%，股票 {dd.stk.min():.0f}%",
    "%",
    digits=1,
)
worst = m.nsmallest(10, "stk")[["stk", BOND]] * 100
worst.index = worst.index.strftime("%Y-%m")
E.table(worst, caption=f"股票最差的十个月（%），其中国债上涨的有 {(worst[BOND] > 0).sum()} 个")

# %% [markdown]
# ## 5. 放在宏观状态里看
# 怎么看：每行是一类月份，只给平均。衰退用美国官方划定的日期；通胀用 CPI 同比；紧张的月份指股票当月日波动排在最高的五分之一。
#
# 说明什么：衰退和紧张的月份里国债平均赚得多、和股票反向。这是同一个月的事实，当时未必知道。

# %%
cpi = E.fred("CPIAUCSL", E.FIRST, str(END.date()))
yoy = (cpi.pct_change(12) * 100).dropna()
yoy.index = yoy.index.to_period("M")
per = m.index.to_period("M")
rec = X.recession_months(X.nber_cycles(), per).to_numpy() == 1
inf = yoy.reindex(per).to_numpy()
vol = r.stk.resample("ME").std()
hot = (vol >= vol.quantile(0.8)).to_numpy()
# fmt: off
groups = {"全部月份": np.ones(len(m), bool), "衰退": rec, "不衰退": ~rec, "通胀低于 2%": inf < 2,
          "通胀 2% 到 4%": (inf >= 2) & (inf <= 4), "通胀高于 4%": inf > 4, "市场紧张": hot, "市场平静": ~hot}
tab = pd.DataFrame({k: {"月数": int(v.sum()), "国债年化%": m[BOND][v].mean() * 1200, "股票年化%": m.stk[v].mean() * 1200,
                        "股债相关": m.stk[v].corr(m[BOND][v])} for k, v in groups.items()}).T
# fmt: on
tab["月数"] = tab["月数"].astype(int)
E.table(tab, digits={"月数": 0, "国债年化%": 1, "股票年化%": 1, "股债相关": 2})
E.bars(
    tab[["国债年化%"]],
    f"国债年化超额收益：紧张月份 {tab.loc['市场紧张', '国债年化%']:.1f}%，平静月份 {tab.loc['市场平静', '国债年化%']:.1f}%",
    "%",
)

# %% [markdown]
# ## 6. 信号：趋势得分过去长什么样
# 得分很简单：过去 `LOOKBACK` 个月累计是涨记半分、跌记负半分；最近一个月同样再记一次。合起来只有 -1、0、1 三个值。
#
# 怎么看：线是收益率，灰底是事后定出的长熊市（收益率长时间大幅上升）。圆点是得分为 -1 的月份，也就是两段都在跌。
#
# 说明什么：长熊市里圆点更密，但开头常常没有圆点，熊市外面也有零散的圆点：这就是保费。


# %%
def zigzag(s, thr):
    """月末收益率分段：从一个高点或低点反向走了 thr，上一段才算结束。"""
    legs, piv, ext, d = [], s.index[0], s.index[0], 0
    for t, v in s.items():
        if d == 0:
            if abs(v - s[piv]) >= thr:
                d, ext = (1 if v > s[piv] else -1), t
        elif d * (v - s[ext]) > 0:
            ext = t
        elif d * (s[ext] - v) >= thr:
            legs.append((piv, ext, d))
            piv, ext, d = ext, t, -d
    return legs + [(piv, ext, d or 1)]


def bear_list():
    s, out = ym.y10 * 100, []
    for a, b, d in zigzag(s, ZIGZAG):
        months = (b.to_period("M") - a.to_period("M")).n
        if d == 1 and months >= MIN_MONTHS and s[b] - s[a] >= MIN_RISE:
            out.append((a.to_period("M") + 1, b.to_period("M"), months, s[b] - s[a]))
    return out


def score(lookback):
    mr = seen[BOND]
    return (
        0.5 * np.sign(np.log1p(mr).rolling(lookback).sum()) + 0.5 * np.sign(mr)
    ).dropna()


S = score(LOOKBACK)
held = S.shift().dropna()  # 某个月手里的得分，是上个月末定的
bears = bear_list()
fig = go.Figure()
level = ym[f"y{MATURITY}"] * 100
fig.add_scatter(
    x=level.index,
    y=level,
    name="月末收益率",
    line=dict(color=E.SLOTS[3 if MATURITY == 10 else 4], width=2),
)
short = held[held < 0].index
fig.add_scatter(
    x=short,
    y=level.reindex(short),
    mode="markers",
    name="手里的得分是 -1",
    marker=dict(color="#222222", size=6),
)
for a, b, *_ in bears:
    fig.add_vrect(
        x0=a.to_timestamp(),
        x1=b.to_timestamp(how="end"),
        fillcolor=E.SHADE,
        line_width=0,
        layer="below",
    )
fig.update_layout(
    title=dict(
        text=f"<b>{MATURITY} 年期收益率：灰底 {len(bears)} 段长熊市，得分 -1 的月份占 {(held < 0).mean():.0%}</b>",
        x=0,
        font=dict(size=15),
    ),
    template="none",
    height=380,
    legend=dict(orientation="h", y=1.02, yanchor="bottom"),
    yaxis_title="%",
)
fig.show()
flips = (S.diff().abs() > 0).sum() / (len(S) / 12)
E.table(
    pd.DataFrame(
        {
            "得分 1": [(S == 1).mean() * 100],
            "得分 0": [(S == 0).mean() * 100],
            "得分 -1": [(S == -1).mean() * 100],
            "一年换几次": [flips],
        },
        index=["占月份%"],
    ),
    digits=1,
)

# %% [markdown]
# ## 7. 手算一个月末
# 怎么看：两段累计收益各看正负，加起来就是得分。做法甲只在得分大于零时拿着国债；做法乙按得分做多、空手或做空。
#
# 说明什么：改 `DATE` 换一个月末，就能看到规则当时会让你做什么。

# %%
at = seen[BOND].loc[:DATE]
long_ret, one = (1 + at.tail(LOOKBACK)).prod() - 1, at.iloc[-1]
s = 0.5 * np.sign(long_ret) + 0.5 * np.sign(one)
# fmt: off
hand = {f"过去 {LOOKBACK} 个月累计%": long_ret * 100, "最近一个月%": one * 100, "得分": s,
        "做法甲下月": "拿着" if s > 0 else "空手", "做法乙下月": {1: "做多", 0: "空手", -1: "做空"}[int(np.sign(s))]}
# fmt: on
E.table(pd.DataFrame(hand, index=[f"{at.index[-1]:%Y-%m-%d}"]), digits=2)

# %% [markdown]
# ## 8. 从原始数据重算研究里的几项检查
# 怎么看：第一行是两个期限的日收益相关（两种期限是否讲同一件事）。第二张表逐段列出长熊市，以及段内手里得分为 -1 的月份占比。第三张比较熊市里外的股债相关（过去 63 个交易日算，月末取值）。
#
# 说明什么：研究记录是从六十年代算起的，这里只从九十年代起。第一段熊市开头几个月还没有得分（要先攒够回看的月数），所以那一段的占比和记录不同。熊市是事后挑的，段内“拿着不动”必然吃亏，所以它只能描述，不能证明趋势有用。

# %%
print(f"10 年期和 5 年期日收益相关 {r.bd10.corr(r.bd5):.3f}（{len(r)} 个交易日）")
rows = {}
for a, b, months, rise in bears:
    seg = held[(held.index.to_period("M") >= a) & (held.index.to_period("M") <= b)]
    rows[str(a)] = {
        "到": str(b),
        "月数": months,
        "收益率上升（百分点）": rise,
        "得分 -1 的月份占比%": (seg < 0).mean() * 100,
    }
E.table(pd.DataFrame(rows).T, digits={"月数": 0, "收益率上升（百分点）": 2, "得分 -1 的月份占比%": 0})
c = r[BOND].rolling(63).corr(r.stk).resample("ME").last().dropna()
inside = pd.Series(False, index=c.index)
for a, b, *_ in bears:
    inside |= (c.index.to_period("M") >= a) & (c.index.to_period("M") <= b)
E.table(
    pd.DataFrame(
        {
            "股债相关": [c[inside].mean(), c[~inside].mean()],
            "月数": [int(inside.sum()), int((~inside).sum())],
        },
        index=["长熊市里", "其余时间"],
    ),
    digits={"股债相关": 3, "月数": 0},
)

# %% [markdown]
# ## 9. 自己试
# - 改 `LOOKBACKS`：回看短，换得更勤；回看长，反应更慢。
# - 把 `ZIGZAG` 改成 `0.5` 或 `1.0`，看长熊市的段数怎么变。
# - 把 `MATURITY` 改成 `5`，从第 1 节往下重跑。

# %%
LOOKBACKS = [3, 6, 12, 24]
rows = {}
for k in LOOKBACKS:
    sk = score(k)
    hk = sk.shift().dropna()
    mask = pd.Series(False, index=hk.index)
    for a, b, *_ in bears:
        mask |= (hk.index.to_period("M") >= a) & (hk.index.to_period("M") <= b)
    rows[f"回看 {k} 个月"] = {
        "熊市里": (hk[mask] < 0).mean() * 100,
        "熊市外": (hk[~mask] < 0).mean() * 100,
    }
both = pd.DataFrame(rows).T
E.bars(both, "得分为 -1 的月份占比：熊市里和熊市外", "%", digits=0)
E.table(both, digits=0)
