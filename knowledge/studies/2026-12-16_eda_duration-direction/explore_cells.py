# flake8: noqa: E402
"""IDEA-101: the bond, the three direction scores and the study's descriptive checks, computed again (G258, 2026-12-24).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-16_eda_duration-direction`` builds ``eda.ipynb``
from these cells and runs them. It reads the study's own loader (``checks.build_context``; FRED and yfinance ETF bars,
no futures). Description only: no later return is sorted by a score, no book is run, nothing is written. Data stop at
2021-12-31.
"""

import importlib.util
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 债券是该做多还是做空，能不能靠三个信号决定：自己动手看
#
# 问题只有一句：用国债价格自己的趋势、市场对加息的定价、通胀，能不能判断下个月该持有还是做空国债？
#
# 这一本让你换债券基金、换回看月数、换门槛、换一天，重新算一遍。改了第一个代码格里的参数，从那里往下按 Shift+Enter；全部重来点菜单 Run → Run All Cells。
#
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。

# %% [markdown]
# ## 1. 参数
# `BOND` 是看哪只国债基金（IEF 是 7 到 10 年期，TLT 是 20 年以上，SHY 是 1 到 3 年）。`START`、`END` 在 2006 年到 2021 年之间。
# `LOOKBACK` 是趋势回看几个月。`WIDE`、`EASE` 是“两年期收益率比政策利率高出多少算定价加息、低多少算定价降息”。`HOT` 是通胀多高算过热。`DATE` 是手算的那个月末。

# %%
import importlib.util

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

BOND = "IEF"
START = "2008-01-01"
END = "2021-12-31"
LOOKBACK = 12
WIDE, EASE = 0.50, -0.25  # 百分点
HOT = 4.0  # CPI 同比 %
DATE = "2013-05-31"

START = max(pd.Timestamp(START), pd.Timestamp("2006-01-01"))
END = min(pd.Timestamp(END), pd.Timestamp("2021-12-31"))
DATE = min(max(pd.Timestamp(DATE), START), END)

_spec = importlib.util.spec_from_file_location("idea101_checks", HERE / "checks.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)
ctx = C.build_context(clock=str(END.date()))  # 2005 年起；宏观数据按公布日记账
E.names({"IEF": "7-10 年国债", "TLT": "20 年以上国债", "SHY": "1-3 年国债", "TIP": "通胀保值债", "SPY": "股票",
         "DGS10": "10 年期收益率", "DGS2": "2 年期收益率", "DFF": "政策利率",
         "tr": "趋势", "pp": "加息定价", "inf": "通胀", "D": "三者平均"})  # fmt: skip
x = ctx.x.loc[START:END]  # 各基金每天比短期利率多赚的部分
print(f"看 {E.name(BOND)}，{START:%Y-%m-%d} 到 {END:%Y-%m-%d}，共 {len(x)} 个交易日")

# %% [markdown]
# ## 2. 这是什么东西
# 债券基金的价格和收益率反着走。第一张图是扣掉短期利率后的累计价值，从 1 开始；第二张是三条利率。
#
# 怎么看：收益率往下走的年份，债券价值往上爬。说明什么：这段时间大部分是债券牛市，中间有几次急跌。

# %%
wealth = (1 + x[list(dict.fromkeys([BOND, "TLT"]))]).cumprod()
E.lines(wealth, f"累计超额价值：{E.name(BOND)}最后是 {wealth[BOND].iloc[-1]:.2f} 倍", "倍")
rates = ctx.fred.loc[START:END, ["DGS10", "DGS2", "DFF"]].dropna()
E.lines(
    rates,
    f"利率：最后一天 10 年期 {rates.DGS10.iloc[-1]:.2f}%，政策利率 {rates.DFF.iloc[-1]:.2f}%",
    "%",
)

# %% [markdown]
# ## 3. 收益长什么样
# 怎么看：横轴是日收益除以自己的标准差，纵轴是天数（对数刻度），黑线是正态分布应该有的天数。黑线外的柱子就是厚尾，超额峰度大于零是同一个意思。
#
# 说明什么：债券有厚尾但比股票轻。下表给出最差的一天、一月和发生的时间。

# %%
cols = list(dict.fromkeys([BOND, "TLT", "SPY"]))
E.histograms(
    x[cols],
    f"日收益分布：{E.name(BOND)}超额峰度 {x[BOND].kurt():.1f}，股票 {x.SPY.kurt():.1f}",
    columns=3,
)
m = (1 + x).resample("ME").prod() - 1
# fmt: off
tails = {E.name(c): {"偏度（月）": m[c].skew(), "最差一天%": x[c].min() * 100, "哪一天": f"{x[c].idxmin():%Y-%m-%d}",
                     "最差一月%": m[c].min() * 100, "哪个月": f"{m[c].idxmin():%Y-%m}"} for c in cols}
# fmt: on
E.table(pd.DataFrame(tails).T, digits=2)

# %% [markdown]
# ## 4. 什么时候一起跌
# 怎么看：图是国债和股票各自从前期高点回落了多少，灰底是美国经济衰退。表是股票最差的十个月里国债怎样。
#
# 说明什么：股票大跌的月份里，国债有时能顶住一部分（表头数出几个）。这时做空国债，会把这层缓冲反过来。

# %%
w = (1 + m[[BOND, "SPY"]]).cumprod()
dd = (w / w.cummax().clip(lower=1) - 1) * 100
E.lines(
    dd,
    f"最深回落：{E.name(BOND)} {dd[BOND].min():.0f}%，股票 {dd.SPY.min():.0f}%",
    "%",
    digits=1,
)
worst = m.nsmallest(10, "SPY")[["SPY", BOND]] * 100
worst.index = worst.index.strftime("%Y-%m")
E.table(worst, caption=f"股票最差的十个月（%），其中国债上涨的有 {(worst[BOND] > 0).sum()} 个")

# %% [markdown]
# ## 5. 放在宏观状态里看
# 怎么看：每行是一类月份，只给同一个月的平均。衰退用美国官方划定的日期；通胀用 CPI 同比；紧张的月份指股票当月日波动排在最高的五分之一。
#
# 说明什么：这是当月的事实，当时未必知道；它只说明债券在什么环境里赚钱。

# %%
cpi = ctx.fred["CPIAUCSL"].loc[ctx.me]
yoy = (cpi / cpi.shift(12) - 1) * 100
yoy.index = yoy.index.to_period("M")
per = m.index.to_period("M")
rec = X.recession_months(X.nber_cycles(), per).to_numpy() == 1
inf = yoy.reindex(per).to_numpy()
vol = x.SPY.resample("ME").std()
hot = (vol >= vol.quantile(0.8)).to_numpy()
# fmt: off
groups = {"全部月份": np.ones(len(m), bool), "衰退": rec, "不衰退": ~rec, "通胀低于 2%": inf < 2,
          "通胀 2% 到门槛": (inf >= 2) & (inf <= HOT), "通胀高于门槛": inf > HOT, "市场紧张": hot, "市场平静": ~hot}
tab = pd.DataFrame({k: {"月数": int(v.sum()), "国债年化%": m[BOND][v].mean() * 1200, "股票年化%": m.SPY[v].mean() * 1200,
                        "股债相关": m.SPY[v].corr(m[BOND][v])} for k, v in groups.items()}).T
# fmt: on
E.table(tab, digits={"月数": 0, "国债年化%": 1, "股票年化%": 1, "股债相关": 2})

# %% [markdown]
# ## 6. 三个信号过去长什么样
# - 趋势：过去 `LOOKBACK` 个月涨记半分、跌记负半分，最近一个月同样再记一次。研究只用 7 到 10 年期国债（IEF）算趋势，换 `BOND` 不会改变这一项。
# - 加息定价：两年期收益率减政策利率。高于 `WIDE` 记 -1（市场在定价加息），低于 `EASE` 记 +1，其余 0。
# - 通胀：CPI 同比高于 `HOT` 且比半年前高，记 -1，其余 0。
#
# 怎么看：正数表示“拿着债券”，负数表示“做空”。最下面一格是三者平均。说明什么：趋势换得勤；加息定价一开就持续很久；通胀信号几乎一直是零。


# %%
def scores(lookback=LOOKBACK, wide=WIDE, ease=EASE, hot_line=HOT):
    me = ctx.me
    tr = C.trend_score(ctx.mret, lookback)
    g = (ctx.fred["DGS2"] - ctx.fred["DFF"]).loc[me]
    pp = pd.Series(np.select([g > wide, g < ease], [-1.0, 1.0], 0.0), index=me)
    pi = (ctx.fred["CPIAUCSL"].loc[me].pipe(lambda c: c / c.shift(12)) - 1) * 100
    infl = pd.Series(
        np.where((pi > hot_line) & (pi > pi.shift(6)), -1.0, 0.0), index=me
    )
    out = (
        pd.DataFrame({"tr": tr, "pp": pp, "inf": infl, "g": g, "pi": pi})
        .dropna()
        .loc[START:END]
    )
    out["D"] = out[["tr", "pp", "inf"]].mean(axis=1)
    return out


def runs(s):
    change = (np.sign(s) != np.sign(s).shift()).cumsum()
    return {"做多月份%": (s > 0).mean() * 100, "空仓月份%": (s == 0).mean() * 100, "做空月份%": (s < 0).mean() * 100,
            "一年换几次": (np.sign(s).diff().abs() > 0).sum() / (len(s) / 12), "最长连续几个月": s.groupby(change).size().max()}  # fmt: skip


S = scores()
gap = S.g.rename("gap")
fig = go.Figure(
    go.Scatter(
        x=gap.index, y=gap, name="两年期减政策利率", line=dict(color=E.SLOTS[6], width=2)
    )
)
for level in (WIDE, EASE):
    fig.add_hline(y=level, line=dict(color="#888888", dash="dot"))
fig.update_layout(title=dict(text=f"<b>两年期比政策利率高出多少：定价加息的月份占 {(S.pp < 0).mean():.0%}</b>", x=0, font=dict(size=15)),
                  template="none", height=300, yaxis_title="百分点")  # fmt: skip
fig.show()
fig = make_subplots(
    4,
    1,
    shared_xaxes=True,
    subplot_titles=[E.name(c) for c in ["tr", "pp", "inf", "D"]],
    vertical_spacing=0.07,
)
for i, c in enumerate(["tr", "pp", "inf", "D"]):
    fig.add_scatter(
        x=S.index,
        y=S[c],
        line=dict(color=E.SLOTS[i + 2], width=1.6, shape="hv"),
        row=i + 1,
        col=1,
    )
    for a, b in C.PERIODS.values():
        fig.add_vrect(
            x0=a,
            x1=str(pd.Period(b).end_time.date()),
            fillcolor=E.SHADE,
            line_width=0,
            layer="below",
            row=i + 1,
            col=1,
        )
fig.update_layout(title=dict(text=f"<b>灰底是四段利率上行：三者平均为负的月份占 {(S.D < 0).mean():.0%}</b>", x=0, font=dict(size=15)),
                  template="none", height=560, showlegend=False)  # fmt: skip
fig.show()
E.table(
    pd.DataFrame({E.name(c): runs(S[c]) for c in ["tr", "pp", "inf", "D"]}).T, digits=0
)

# %% [markdown]
# ## 7. 手算一个月末
# 怎么看：三个分数各按上面的规则算出来，平均就是方向。说明什么：改 `DATE`，就能看到规则当时会让你做什么。默认这一天是“缩减购债恐慌”开始的那个月。

# %%
day = S.loc[:DATE].index[-1] if len(S.loc[:DATE]) else S.index[0]
at = ctx.mret.loc[:day]
long_ret, one = (1 + at.tail(LOOKBACK)).prod() - 1, at.iloc[-1]
row = S.loc[day]
# fmt: off
hand = {f"过去 {LOOKBACK} 个月累计%": long_ret * 100, "最近一个月%": one * 100, "趋势分": row.tr,
        "两年期%": ctx.fred.DGS2.loc[day], "政策利率%": ctx.fred.DFF.loc[day], "相差": row.g, "加息定价分": row.pp,
        "CPI 同比%": row.pi, "通胀分": row["inf"], "三者平均": row.D}
# fmt: on
E.table(pd.DataFrame(hand, index=[f"{day:%Y-%m-%d}"]).T, digits=2)

# %% [markdown]
# ## 8. 从原始数据重算研究里的几项检查
# 一，趋势在不在。方差比：把连续 k 个月的收益加起来，看它的方差（波动的平方）是不是单月方差的 k 倍。等于 1 就是没有趋势，大于 1 是涨跌会延续。
#
# 二，零利率时加息定价是否哑火；三，通胀高时股债是否同向；四，四段利率上行里一直做多会怎样（债券按波动 10% 缩放）。
#
# 说明什么：方差比在 1 附近，超额收益本身看不出延续。四段里做多都亏，这是事后点名的时段，只能描述。

# %%
monthly_bond = ((1 + ctx.x[BOND]).resample("ME").prod() - 1).loc[START:END]
vr = {
    f"k = {k}": {"方差比": C._vr(monthly_bond, k)[0], "z 值": C._vr(monthly_bond, k)[1]}
    for k in (3, 6, 12)
}
E.table(
    pd.DataFrame(vr).T, digits=2, caption=f"{len(monthly_bond)} 个月；z 值绝对值小于 2 表示和 1 分不开"
)
zero = ctx.reg["zero_rates"].resample("ME").last().loc[START:END] > 0
pp_m = S.pp.set_axis(S.index.to_period("M")).reindex(zero.index.to_period("M"))
print(
    f"零利率的月份 {int(zero.sum())} 个，其中加息定价分为零的占 {(pp_m[zero.to_numpy()] == 0).mean():.0%}"
)
c = ctx.x[BOND].rolling(63).corr(ctx.x.SPY).resample("ME").last().loc[START:END]
on = (
    S["inf"].set_axis(S.index.to_period("M")).reindex(c.index.to_period("M")) == -1
).to_numpy()
E.table(
    pd.DataFrame(
        {
            "股债相关": [c[on].mean(), c[~on].mean()],
            "月数": [int(on.sum()), int((~on).sum())],
        },
        index=["通胀分为 -1", "其他月份"],
    ),
    digits={"股债相关": 2, "月数": 0},
)
scaled = (C.scale_ex_ante(ctx.x[BOND].dropna()) * ctx.x[BOND]).loc[START:END]
rows = {}
for key, (a, b) in C.PERIODS.items():
    seg = scaled.loc[a : str(pd.Period(b).end_time.date())]
    if len(seg):
        rows[f"{key}：{a} 到 {b}"] = {"一直做多（波动缩放后）%": ((1 + seg).prod() - 1) * 100}
if rows:
    E.table(pd.DataFrame(rows).T, digits=1)

# %% [markdown]
# ## 9. 自己试
# - 改 `LOOKBACKS` 看回看长短对换手的影响。
# - 改第 1 节的 `WIDE`、`EASE`、`HOT`，从那里往下重跑。
# - 把 `BOND` 换成 `TLT` 或 `SHY`。

# %%
LOOKBACKS = [6, 9, 12, 15, 18]
E.table(
    pd.DataFrame({f"回看 {k} 个月": runs(scores(lookback=k).tr) for k in LOOKBACKS}).T,
    digits=0,
)
