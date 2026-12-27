# flake8: noqa: E402
"""IDEA-097: yields, the slope, the DV01-matched steepener and the study's descriptive checks, again (G258, 2026-12-24).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-16_eda_curve-steepener`` builds ``eda.ipynb``
from these cells and runs them. FRED, yfinance ETF bars and the Ken French market factor; no futures data are read.
Description only: no later return is sorted by the signal or a state, nothing is written. Data start in 1993 (earlier
years are reserved) and stop at 2021-12-31.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 收益率曲线变陡有没有“惯性”，能不能顺着它下注：自己动手看
#
# 问题只有一句：长短期利率的差过去半年在变大，下个月是不是还会变大，能不能因此持有“做陡”的头寸？
#
# 这一本让你换利差、换回看天数、换一天，重新算一遍。改了第一个代码格里的参数，从那里往下按 Shift+Enter；全部重来点菜单 Run → Run All Cells。
#
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。

# %% [markdown]
# ## 1. 参数
# `SPREAD` 选哪条利差（`2s10s` 是 10 年减 2 年，`2s5s` 是 5 年减 2 年，`3m10y` 是 10 年减 3 个月）。`START`、`END` 在 1993 年到 2021 年之间。
# `LOOKBACK` 是信号回看多少个交易日。利率按公布日记账，比实际晚一天（手算那节的日期也是公布日）。`EASING` 是“政策利率半年降了多少算降息期”。`DATE` 是手算的那一天。

# %%
import importlib.util

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from core.paths import shared_path
from knowledge.shared.eda import data as D
from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

SPREAD = "2s10s"
START = "1993-01-01"
END = "2021-12-31"
LOOKBACK = 126
EASING = 0.75  # 百分点
DATE = "2001-01-31"

START = max(pd.Timestamp(START), pd.Timestamp(E.FIRST))
END = min(pd.Timestamp(END), pd.Timestamp("2021-12-31"))
DATE = min(max(pd.Timestamp(DATE), START + pd.DateOffset(months=12)), END)
SHORT, LONG, N_SHORT, N_LONG = {"2s10s": ("DGS2", "DGS10", 2, 10), "2s5s": ("DGS2", "DGS5", 2, 5),
                                "3m10y": ("DTB3", "DGS10", 0.25, 10)}[SPREAD]  # fmt: skip
_spec = importlib.util.spec_from_file_location("idea097_checks", HERE / "checks.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)

days = (
    D.load_fred(["DGS10"], start=E.FIRST, clock=str(END.date()))["DGS10"].dropna().index
)
ids = ["DGS2", "DGS5", "DGS10", "DTB3", "DFF"]
fred = D.load_fred(
    ids, on=days, start=E.FIRST, clock=str(END.date())
).dropna()  # 按公布日记账
y = fred / 100
dur = {
    k: pd.Series(C.par_duration(n, y[k]), index=y.index)
    for k, n in ((SHORT, N_SHORT), (LONG, N_LONG))
}
lag = y.shift()
leg = {
    k: (lag[k] - lag.DTB3) / 252 - dur[k].shift() * y[k].diff() for k in (SHORT, LONG)
}
steep = (leg[SHORT] / dur[SHORT].shift() - leg[LONG] / dur[LONG].shift()).dropna()
scaled = (C.scale_ex_ante(steep) * steep).dropna().loc[START:END]  # 缩放到年波动 10%
slope = (fred[LONG] - fred[SHORT]).loc[START:END]
ff = pd.read_parquet(shared_path("data_lake/clean/ken_french/factors/us/native", "table=ff3_daily"),
                     filters=[("date", ">=", START), ("date", "<=", END)])  # fmt: skip
stk = ff[ff.series == "Mkt-RF"].set_index("date")["value"]
E.names({"steep": "做陡头寸", "stk": "股票", "DGS2": "2 年期收益率", "DGS5": "5 年期收益率", "DGS10": "10 年期收益率",
         "DTB3": "3 个月利率", "DFF": "政策利率", "slope": f"利差 {SPREAD}"})  # fmt: skip
print(f"利差 {SPREAD}，{slope.index[0]:%Y-%m-%d} 到 {slope.index[-1]:%Y-%m-%d}")

# %% [markdown]
# ## 2. 这是什么东西
# 利差就是长期利率减短期利率。“做陡”是买入短期债、卖出长期债，两边对利率整体涨跌的敏感度配平，只赚利差变大。
#
# 怎么看：第一张是利率，第二张是利差。说明什么：利差大起大落，主要跟着央行降息和加息走。

# %%
E.lines(
    fred.loc[START:END, list(dict.fromkeys([SHORT, LONG, "DFF"]))],
    f"利率：政策利率最后是 {fred.DFF.loc[:END].iloc[-1]:.2f}%",
    "%",
)
E.lines(
    slope.to_frame("slope"),
    f"利差 {SPREAD}：最低 {slope.min():.2f}，最高 {slope.max():.2f} 个百分点",
    "百分点",
)

# %% [markdown]
# ## 3. 收益长什么样
# 怎么看：横轴是日收益除以自己的标准差，纵轴是天数（对数刻度），黑线是正态分布应该有的天数。黑线外的柱子是厚尾。
#
# 说明什么：做陡头寸也有厚尾，比股票轻一些：多数日子很平静，偶尔一天跳得很大。

# %%
on_day = scaled.set_axis(scaled.index - pd.Timedelta(days=1))  # 收益记回利率实际变动的那天
both = pd.concat({"steep": on_day, "stk": stk}, axis=1, sort=True).dropna()
E.histograms(
    both, f"日收益分布：做陡头寸超额峰度 {both.steep.kurt():.1f}，股票 {both.stk.kurt():.1f}", columns=2
)
m = (1 + both).resample("ME").prod() - 1
# fmt: off
tails = {E.name(c): {"偏度（月）": m[c].skew(), "最差一天%": both[c].min() * 100, "哪一天": f"{both[c].idxmin():%Y-%m-%d}",
                     "最好一天%": both[c].max() * 100, "哪天": f"{both[c].idxmax():%Y-%m-%d}", "最差一月%": m[c].min() * 100,
                     "哪个月": f"{m[c].idxmin():%Y-%m}"} for c in both}
# fmt: on
E.table(pd.DataFrame(tails).T, digits=2)

# %% [markdown]
# ## 4. 什么时候一起跌
# 怎么看：图是做陡头寸和股票各自从前期高点回落了多少，灰底是美国经济衰退。表是股票最差的十个月里做陡头寸怎样。
#
# 说明什么：股灾常伴随降息，做陡在这些月份常常是赚的；但它自己也有很深、很长的回落。

# %%
w = (1 + m).cumprod()
dd = (w / w.cummax().clip(lower=1) - 1) * 100
E.lines(dd, f"最深回落：做陡头寸 {dd.steep.min():.0f}%，股票 {dd.stk.min():.0f}%", "%", digits=1)
worst = m.nsmallest(10, "stk")[["stk", "steep"]] * 100
worst.index = worst.index.strftime("%Y-%m")
E.table(worst, caption=f"股票最差的十个月（%），其中做陡头寸赚钱的有 {(worst.steep > 0).sum()} 个")

# %% [markdown]
# ## 5. 放在宏观状态里看
# 怎么看：每行是一类月份，给同一个月利差变了多少、头寸赚了多少。降息期指政策利率半年降超过 `EASING`，加息期指半年升超过它。
#
# 说明什么：利差在降息期明显变大、在加息期明显变小；这是同一个月的事实，央行接下来怎么走当时并不知道。

# %%
ds = slope.resample("ME").last().diff()
dff_change = (fred.DFF - fred.DFF.shift(126)).resample("ME").last().reindex(m.index)
cpi = E.fred("CPIAUCSL", E.FIRST, str(END.date()))
yoy = (cpi.pct_change(12) * 100).dropna()
yoy.index = yoy.index.to_period("M")
per = m.index.to_period("M")
rec = X.recession_months(X.nber_cycles(), per).to_numpy() == 1
inf = yoy.reindex(per).to_numpy()
vol = both.stk.resample("ME").std()
hot = (vol >= vol.quantile(0.8)).to_numpy()
# fmt: off
groups = {"全部月份": np.ones(len(m), bool), "衰退": rec, "不衰退": ~rec, "降息期": (dff_change < -EASING).to_numpy(),
          "加息期": (dff_change > EASING).to_numpy(), "通胀高于 4%": inf > 4, "通胀不高于 4%": inf <= 4,
          "市场紧张": hot, "市场平静": ~hot}
change = ds.reindex(m.index)
tab = pd.DataFrame({k: {"月数": int(v.sum()), "利差月均变化（百分点）": change[v].mean(), "做陡年化%": m.steep[v].mean() * 1200,
                        "股票年化%": m.stk[v].mean() * 1200} for k, v in groups.items()}).T
# fmt: on
E.table(tab, digits={"月数": 0, "利差月均变化（百分点）": 3, "做陡年化%": 1, "股票年化%": 1})

# %% [markdown]
# ## 6. 信号：过去半年利差的方向
# 规则：月末看利差比 `LOOKBACK` 个交易日前高还是低。高了做陡，低了反着做（做平）。
#
# 怎么看：线是利差，圆点是信号为“做陡”的月末。说明什么：信号一段一段地持续，也会在原地来回翻。


# %%
def signal(lookback):
    s = (fred[LONG] - fred[SHORT]).dropna()
    chg = s - s.shift(lookback)
    return np.sign(chg.loc[C.month_ends(s.index)]).dropna().loc[START:END]


def runs(s):
    change = (s != s.shift()).cumsum()
    return {
        "做陡月份%": (s > 0).mean() * 100,
        "换方向次数": int((s.diff().abs() > 0).sum()),
        "最长连续几个月": s.groupby(change).size().max(),
    }


S = signal(LOOKBACK)
up = S[S > 0].index
fig = go.Figure(
    go.Scatter(
        x=slope.index,
        y=slope,
        name=f"利差 {SPREAD}",
        line=dict(color=E.SLOTS[7], width=1.8),
    )
)
fig.add_scatter(
    x=up,
    y=slope.reindex(up),
    mode="markers",
    name="信号是做陡",
    marker=dict(color="#222222", size=5),
)
fig.update_layout(title=dict(text=f"<b>信号为做陡的月末占 {(S > 0).mean():.0%}</b>", x=0, font=dict(size=15)),
                  template="none", height=360, yaxis_title="百分点", legend=dict(orientation="h", y=1.02, yanchor="bottom"))  # fmt: skip
fig.show()
E.table(pd.DataFrame({f"回看 {LOOKBACK} 天": runs(S)}).T, digits=0)

# %% [markdown]
# ## 7. 手算一天
# 怎么看：利差现在是多少、半年前是多少，差值的正负就是信号。下面两行是做陡头寸两条腿各买多少：久期越短，要买的金额越大。
#
# 说明什么：改 `DATE` 就能看到规则当时让你做什么。

# %%
s = (fred[LONG] - fred[SHORT]).loc[:DATE]
day, before = s.index[-1], s.index[-1 - LOOKBACK]
d_s, d_l = dur[SHORT].loc[day], dur[LONG].loc[day]
# fmt: off
hand = {"利差现在": s.loc[day], f"{LOOKBACK} 个交易日前（{before:%Y-%m-%d}）": s.loc[before], "差值": s.loc[day] - s.loc[before],
        "短端久期": d_s, "长端久期": d_l, "短端买入金额（相对值）": 1 / d_s, "长端卖出金额（相对值）": 1 / d_l}
# fmt: on
E.table(pd.DataFrame(hand, index=[f"{day:%Y-%m-%d}"]).T, digits=3)
print("信号：" + ("做陡" if s.loc[day] > s.loc[before] else "做平"))

# %% [markdown]
# ## 8. 从原始数据重算研究里的几项检查
# 一，利差有没有惯性。方差比：连续 k 个月利差变化的方差（波动的平方），是不是单月方差的 k 倍。等于 1 就是没有惯性，小于 1 是会往回走。
#
# 二，短端是不是跟着政策利率走（用不重叠的半年变化做回归，系数就是“政策利率动 1，它动多少”）。三，零利率时利差是否只由长端决定（R² 是短端变化能解释利差变化的比例）。四，做陡头寸是否不受利率整体涨跌影响（对 IEF 的 beta）。
#
# 说明什么：有没有惯性要看从哪年算起。这里从九十年代起，十二个月的方差比明显大于 1；研究记录从七十年代算起，看的半年方差比说没有惯性。
# 零利率时短端几乎解释不了利差的变化。头寸对 IEF 有明显的负 beta，并不是只赌曲线。前两项的数和研究记录不同，因为起点不同；beta 也和记录不同：记录把利率公布日和基金交易日直接对齐，差了一天，周五的变动公布在周六，也就对不上、丢掉了；这里先把收益记回变动当天。

# %%
ms = (
    (fred[LONG] - fred[SHORT])
    .loc[C.month_ends(fred.index)]
    .loc[START:END]
    .diff()
    .dropna()
)
vr = {f"k = {k}": {"方差比": C._vr(ms, k)[0], "z 值": C._vr(ms, k)[1]} for k in (3, 6, 12)}
E.table(pd.DataFrame(vr).T, digits=2, caption=f"{len(ms)} 个月；z 值绝对值小于 2 表示和 1 分不开")
me = fred.loc[C.month_ends(fred.index)].loc[START:END]
six = me[["DGS2", "DGS10", "DFF"]].iloc[::6].diff().dropna()
betas = {
    E.name(c): {"对政策利率的系数": np.polyfit(six.DFF, six[c], 1)[0]}
    for c in ("DGS2", "DGS10")
}
E.table(pd.DataFrame(betas).T, digits=2, caption=f"{len(six)} 个不重叠的半年")
reg = D.load_regimes(["zero_rates"], start=E.FIRST, clock=str(END.date()))["zero_rates"]
zero = reg.reindex(fred.index).ffill().fillna(0).loc[me.index] > 0
dsl, dsh = (me[LONG] - me[SHORT]).diff(), -me[SHORT].diff()
E.table(pd.DataFrame({"R²": [dsl[zero].corr(dsh[zero]) ** 2, dsl[~zero].corr(dsh[~zero]) ** 2], "月数": [int(zero.sum()), int((~zero).sum())]},
                     index=["零利率时", "其他时间"]), digits={"R²": 3, "月数": 0})  # fmt: skip
etf = D.load_etf_panel(["IEF", "SPY"], start=E.FIRST, clock=str(END.date()))["ret"]
cash = (fred.DTB3 / 100 / 252).shift().reindex(etf.index).fillna(0)
j = (
    pd.concat([on_day.rename("steep"), etf.sub(cash, axis=0)], axis=1, sort=True)
    .dropna()
    .loc["2002-07-31":]
)
mj = (1 + j).resample("ME").prod() - 1
if len(mj) > 12:
    E.table(pd.DataFrame({"beta": [np.polyfit(mj[c], mj.steep, 1)[0] for c in ("IEF", "SPY")]}, index=["对 IEF", "对股票 SPY"]),
            digits=2, caption=f"月度，{len(mj)} 个月")  # fmt: skip

# %% [markdown]
# ## 9. 自己试
# - 改 `LOOKBACKS` 看回看长短对换手的影响。
# - 把 `SPREAD` 换成 `2s5s` 或 `3m10y`，从第 1 节往下重跑。
# - 把 `EASING` 改成 `0.25` 或 `1.5`，看降息期的月数和表里的数怎么变。

# %%
LOOKBACKS = [63, 126, 189, 252]
E.table(pd.DataFrame({f"回看 {k} 天": runs(signal(k)) for k in LOOKBACKS}).T, digits=0)
