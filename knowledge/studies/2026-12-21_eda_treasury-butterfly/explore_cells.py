# flake8: noqa: E402
"""IDEA-109 的动手版探索：国债期货蝶式（2、5、10 年）。只做描述，不算仓位之后的盈亏，不记账。

价格是 CME 结算价，算出来的数不进公开仓库：这一本用 ``--no-run`` 存，读者自己点全部运行。
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 五年期国债相对两年和十年太贵或太便宜时，会不会自己回来？（IDEA-109）
#
# **这一本存的时候没有带结果：点一次“全部运行”就会填满。** 这说的是分隔线上面的探索部分；下面的研究记录保留原来存好的内容。
#
# “蝶式”是三条腿的交易：买中间的 5 年期，同时卖两头的 2 年和 10 年期。
# 配好比例以后，利率整体上下（水平）和长短端拉开收窄（斜率）都不影响它，只剩下中间鼓起还是凹下（曲率）。
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。
# 这一本只看到 2021 年底：之后有两年留给最后一次检验。

# %% [markdown]
# ## 1. 参数（改完点“全部运行”）
# `FACTOR_WINDOW` 是定比例用多少个交易日，`Z_WINDOW` 是判断贵贱和多长的过去比。`END` 只能往早改。

# %%
END = "2021-12-31"  # 数据看到哪天
TENORS = (2, 5, 10)  # 三条腿的年限（这一项是说明，不用改）
FACTOR_WINDOW = 252  # 用过去多少天定三条腿的比例
Z_WINDOW = 252  # 贵贱打分和过去多少天比
DAY = "2013-06-19"  # 第 7 节手工算哪一天
VR_DAYS = (5, 20, 60)  # 第 8 节合几天看方差比
TICK = 1.0  # 第 10 节：买卖一次多花几个最小价位。记录里按整个收（偏高）

# %%
import numpy as np
import pandas as pd

from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

sys.path.insert(0, str(HERE))
import checks as C  # isort: skip

F = C.flydata
END = min(pd.Timestamp(END), pd.Timestamp("2021-12-31"))
R, info = F.cme_legs(END)  # 三个合约的每日收益、结算价、换月日
legs = list(F.LEGS)
weights = F.fly_weights(R, FACTOR_WINDOW)  # 每天的比例：只用当天和以前的数据
d = R.join(weights)
d["r_fly"] = d["ZF"] + d["a"].shift(1) * d["ZT"] + d["b"].shift(1) * d["ZN"]
vol63 = d["r_fly"].rolling(63).std() * 252**0.5
d["k"] = F.TARGET_VOL / vol63  # 放大几倍，让蝶式一年波动 5%
d["r_tilde"] = d["k"].shift(1) * d["r_fly"]
d["P"] = d["r_tilde"].cumsum()
past = d["P"].rolling(Z_WINDOW)
d["z"] = (d["P"] - past.mean()) / past.std()
d["q"] = -d["z"].clip(-2, 2).shift(1) / 2  # 仓位：越贵越做空，隔一天才动手
E.names(
    {
        "ZT": "2年期货",
        "ZF": "5年期货",
        "ZN": "10年期货",
        "fly": "蝶式（买中间）",
        "cash": "现货收益率的蝶式",
        "DGS2": "2年收益率",
        "DGS5": "5年收益率",
        "DGS10": "10年收益率",
        "SPY": "美股",
        "z": "贵贱打分",
        "q": "仓位",
    },
    colors={
        "ZT": E.SLOTS[1],
        "ZF": E.SLOTS[2],
        "ZN": E.SLOTS[3],
        "DGS2": E.SLOTS[1],
        "DGS5": E.SLOTS[2],
        "DGS10": E.SLOTS[3],
        "fly": E.SLOTS[0],
        "SPY": E.GREY,
        "z": E.INK,
        "q": E.SLOTS[0],
    },
)


def by_month(r):
    """日收益合成月收益；整月没有数据的记为空。"""
    return (1 + r).groupby(r.index.to_period("M")).prod(min_count=1) - 1


# %% [markdown]
# ## 2. 这是什么东西：三个收益率和中间的鼓包
# 收益率曲线是“借多久、一年付多少利息”。中间那一点可以比两头连线高或低。
#
# **怎么看**：第一张图是三个期限的收益率。第二张图是两倍的 5 年减去 2 年和 10 年（单位 bp，万分之一）：
# 高表示 5 年收益率偏高，也就是 5 年债偏便宜。第三张图是三个期货当时的结算价。
#
# **说明什么**：鼓包一直在动，而且能在一个水平停很多年。“回到原位”只能指回到最近一段的平均。

# %%
y = pd.DataFrame(
    {s: E.fred(s, end=str(END.date())) for s in [f"DGS{n}" for n in TENORS]}
)
y = y.loc[R.index[0] :].dropna()
E.lines(y, "美国国债收益率", unit="%")
E.lines(
    pd.DataFrame({"cash": (2 * y["DGS5"] - y["DGS2"] - y["DGS10"]) * 100}),
    "现货的鼓包：两倍的5年减去2年和10年",
    unit="bp",
)
E.panels(
    R[[f"px_{x}" for x in legs]].set_axis(legs, axis=1),
    "三个国债期货的结算价（点）",
)

# %% [markdown]
# ## 3. 三条腿怎么配：拿掉水平和斜率
# 做法叫主成分分析：从过去一年的三列日收益里，找出最主要的两种一起动的方式，再挑比例让蝶式对这两种都不反应。
#
# **怎么看**：第一张图是买 1 份 5 年时要配多少份 2 年和 10 年（负数是卖）。第二张图是为了让波动够大要放大几倍。
# 第三张图是三个合约的全部涨跌里，三种动法各占多少。
#
# **说明什么**：第三种动法就是蝶式，它只占很小的一点。要让它有像样的波动，就得放大很多倍，成本也跟着放大。

# %%
E.lines(
    d[["a", "b"]].set_axis(["ZT", "ZN"], axis=1).dropna(), "买1份5年时，另两条腿的份数", unit="份"
)
E.lines(d[["k"]].set_axis(["fly"], axis=1).dropna(), "放大倍数", unit="倍")
share = weights[["pc1_share", "pc2_share"]].dropna().mean() * 100
E.bars(
    pd.DataFrame(
        {"占全部波动": [share.iloc[0], share.iloc[1], 100 - share.sum()]},
        index=["水平", "斜率", "蝶式"],
    ),
    "三种动法各占多少（%）",
    unit="%",
    digits=2,
)

# %% [markdown]
# ## 4. 每天的涨跌长什么样
# **怎么看**：横轴是当天涨跌等于几个标准差（平常一天幅度的几倍），柱子是天数（对数刻度），黑线是正态分布应有的天数。
#
# **说明什么**：柱子伸到黑线外面就是肥尾。下面的表列出蝶式最差和最好的日子，看看它们是不是挤在几次政策转向里。

# %%
daily = d[["r_tilde"] + legs].set_axis(["fly"] + legs, axis=1).dropna()
E.histograms(daily, "每天涨跌的分布，和正态分布比", columns=2)
r = daily["fly"]
m = by_month(r)
print(f"蝶式偏度：日 {r.skew():.2f}，月 {m.skew():.2f}；超额峰度：日 {r.kurt():.1f}")
pick = {
    "最差的5天": r.nsmallest(5),
    "最好的5天": r.nlargest(5),
    "最差的5个月": m.nsmallest(5),
    "最好的5个月": m.nlargest(5),
}
E.table(
    pd.DataFrame(
        {k: [f"{str(i)[:10]}  {v:+.2%}" for i, v in s.items()] for k, s in pick.items()}
    )
)

# %% [markdown]
# ## 5. 什么时候一起跌
# 这里的“蝶式”是一直买着中间、不挑时候。和 10 年期货、美股比之前，三者都缩放到一年 10% 的波动
# （用整段数据缩放，只为了好比）。
#
# **怎么看**：小图是从之前最高点跌了多少。色块是美股最差的十分之一个月里各自的平均月收益：红跌蓝涨。
#
# **说明什么**：蝶式应该和股市、利率都没什么关系。可是股市最差的月份里它平均是亏的，对冲没有做得那么干净。

# %%
spy = E.etf_returns(["SPY"], start=str(daily.index[0].date()), end=str(END.date()))[
    "SPY"
]
three = daily[["fly", "ZN"]].join(spy.rename("SPY")).dropna()
level = three / three.std() / 252**0.5 * 0.10
wealth = (1 + level).cumprod()
E.panels((wealth / wealth.cummax().clip(lower=1) - 1) * 100, "回撤（都按一年10%波动）", unit="%")
mm = by_month(level) * 100
worst = mm["SPY"] <= mm["SPY"].quantile(0.10)
E.heat(
    pd.DataFrame({"全部月份": mm.mean(), "美股最差的月份": mm[worst].mean()}),
    "平均月收益（%，都按一年10%波动）",
    digits=2,
)
print(
    "月度相关：蝶式和10年期货",
    round(float(mm.fly.corr(mm.ZN)), 2),
    "，和美股",
    round(float(mm.fly.corr(mm.SPY)), 2),
)

# %% [markdown]
# ## 6. 经济状态：衰退、通胀、市场紧张
# “紧张的月份”是指当月美股波动排在最高的五分之一。衰退在这段数据里只有 2020 年春天那一次，别当规律。
#
# **怎么看**：第一组柱子是蝶式在放大之前一年波动多大，代表鼓包抖得多厉害。第二组是打分离零多远，代表偏离有多大。
#
# **说明什么**：理论说套利资金紧张时偏离会更大。用股市紧张来分，紧张的月份并没有抖得更厉害，偏离也没有更大。
# 衰退那两个月抖得厉害得多，可月数太少。

# %%
months = by_month(daily["fly"]).index
slump = X.recession_months(X.nber_cycles(), months) == 1
cpi = E.monthly(E.fred("CPIAUCSL", end=str(END.date())))
yoy = ((cpi / cpi.shift(12) - 1) * 100).reindex(months)
vol = spy.groupby(spy.index.to_period("M")).std().reindex(months)
tense = vol >= vol.quantile(0.8)
states = {
    "衰退": slump,
    "平时": ~slump,
    "通胀低于2%": yoy < 2,
    "通胀不低于2%": yoy >= 2,
    "市场紧张": tense,
    "市场平静": ~tense,
}
day_month = d.index.to_period("M")
size = {}
for label, flag in states.items():
    days = day_month.isin(months[flag.to_numpy()])
    size[label] = {
        "蝶式放大前一年波动（%）": d.loc[days, "r_fly"].std() * 252**0.5 * 100,
        "打分离零多远": d.loc[days, "z"].abs().mean(),
        "月数": int(flag.sum()),
    }
size = pd.DataFrame(size).T
E.bars(size[["蝶式放大前一年波动（%）"]], "各种状态下鼓包抖得多厉害", unit="%", digits=2)
E.bars(size[["打分离零多远"]], "各种状态下偏离有多大", unit="标准差", digits=2)
E.table(size.assign(月数=size["月数"].astype(int)), digits=2)

# %% [markdown]
# ## 7. 信号长什么样，再手工算一天
# 打分：蝶式的累计收益减去过去一段的平均，再除以这段的标准差。高表示中间偏贵。仓位和打分反着来。
#
# **怎么看**：上图打分在零上是贵、零下是便宜；下图仓位，正数是买中间。
#
# **说明什么**：打分经常一偏就偏很久，越偏仓位越重。这正是“以为会回来、结果继续走”时亏钱的方式。
# 下面打印的是一天的手工算法，默认这天在 2013 年债市抛售中间；改 `DAY` 看别的日子。

# %%
E.lines(d[["P"]].set_axis(["fly"], axis=1).dropna() * 100, "蝶式累计收益（放大后，简单相加）", unit="%")
E.lines(d[["z"]].dropna(), "贵贱打分", unit="标准差")
E.lines(d[["q"]].dropna(), "按打分应该拿的仓位", unit="份")

day = d.index[max(d.index.searchsorted(pd.Timestamp(DAY), side="right") - 1, 0)]
if pd.isna(d.loc[day, "z"]):
    print(f"{day.date()} 还没攒够过去的数据，打分从 {d['z'].first_valid_index().date()} 起")
else:
    window = d.loc[:day, "P"].tail(Z_WINDOW)
    a, b, k, z = d.loc[day, ["a", "b", "k", "z"]]
    q = -np.clip(z, -2, 2) / 2
    print(f"{day.date()}：三条腿按 2年 {a:+.2f} 份、5年 +1 份、10年 {b:+.2f} 份，整个放大 {k:.1f} 倍")
    print(
        f"  累计收益现在 {window.iloc[-1]:+.4f}，过去 {Z_WINDOW} 天平均 {window.mean():+.4f}，标准差 {window.std():.4f}"
    )
    print(
        f"  打分 = ({window.iloc[-1]:+.4f} - {window.mean():+.4f}) / {window.std():.4f} = {z:+.2f}"
    )
    print(f"  下一个收盘要拿的仓位 = -打分（超过正负 2 截住）/ 2 = {q:+.2f} 份")
    print(
        f"  换成名义本金：5年期货 {q * k:+.1f} 倍本金，2年 {q * k * a:+.1f} 倍，10年 {q * k * b:+.1f} 倍"
    )

# %% [markdown]
# ## 8. 研究里的核对，重算一遍：鼓包到底回不回来
# 方差比：几天合起来的涨跌有多散，除以单日散度乘天数。小于 1 说明涨了容易退回来。
# 半衰期：偏离缩小一半要几天；那一年看不出往回走就留空。
#
# **怎么看**：柱子低于 1 越多，回头越明显。表里逐年看半衰期稳不稳。
#
# **说明什么**：整段看是有回头的，但每一年快慢差很多。有回头不等于用这个打分能赚到钱。

# %%
ratio = {f"{n}天": C.variance_ratio(d["r_tilde"], n) for n in VR_DAYS}
E.bars(pd.DataFrame({"方差比": ratio}), "方差比：小于 1 是会回头", digits=2)
half = C.half_life_by_year(d["P"])
E.table(pd.DataFrame({"半衰期（天）": half}).astype(float), digits=0)

# %% [markdown]
# ## 9. 另两项核对：比例配干净了吗，期货蝶式和现货鼓包是一回事吗
# 第一项：每一年用 10 年期货、10 年减 2 年两列去解释蝶式，能解释的份额越低越干净。
# 第二项：期货蝶式每天的涨跌，和现货鼓包反向变化的相关。
#
# **怎么看**：第一张图柱子越矮越好。第二张图越接近 1，说明期货做的就是现货上看到的那个东西。
#
# **说明什么**：比例每天按过去一年算，市场一变就不干净；期货和现货的关系很弱，因为期货背后交割的是另外期限的券。

# %%
x = d.dropna(subset=["r_tilde"])
r2 = {}
for year, g in x.groupby(x.index.year):
    A = np.column_stack([np.ones(len(g)), g["ZN"], g["ZN"] - g["ZT"]])
    resid = g["r_tilde"] - A @ np.linalg.lstsq(A, g["r_tilde"], rcond=None)[0]
    r2[str(year)] = 100 * (1 - resid.var() / g["r_tilde"].var())
E.bars(pd.DataFrame({"能被水平和斜率解释（%）": r2}), "蝶式还剩多少水平和斜率", unit="%", digits=0)
cash = -(2 * y["DGS5"] - y["DGS2"] - y["DGS10"]).diff()
both = pd.concat(
    [d["r_fly"].rename("fly"), cash.rename("cash")], axis=1, sort=True
).dropna()
by_year = both.groupby(both.index.year).apply(lambda g: g.fly.corr(g.cash))
E.bars(
    pd.DataFrame({"相关": by_year.set_axis(by_year.index.astype(str))}),
    "期货蝶式和现货鼓包的相关，逐年",
    digits=2,
)
print(f"整段每天的相关 {both.fly.corr(both.cash):.2f}")

# %% [markdown]
# ## 10. 做这个仓位要花多少钱
# 只看仓位自己变了多少，不看赚亏。每变一次要付买卖价差和手续费，换月时两边都要付。
#
# **怎么看**：第一张图是一年买卖了本金的多少倍，第二张图是一年付掉本金的百分之几。记录里说的买卖量只数 5 年那条腿。
#
# **说明什么**：三条腿又放大很多倍，买卖量极大。回头那点收益要先盖过这笔钱。

# %%
live = d["q"].shift(1).notna()
traded, cost = 0.0, 0.0
for leg, ratio_leg in (("ZF", 1.0), ("ZT", d["a"]), ("ZN", d["b"])):
    exposure = d["q"] * d["k"] * ratio_leg
    px = d[f"px_{leg}"]
    one = TICK * F.HALF_TICK[leg] / px + F.FEE / (px / 100 * F.FACE[leg])
    trade = exposure.diff().abs() + 2 * exposure.abs() * d[f"roll_{leg}"].astype(float)
    traded = traded + trade.shift(1).fillna(0.0)
    cost = cost + (one * trade).shift(1).fillna(0.0)
year = d.index[live].year.astype(str)
turn = traded[live].groupby(year).mean() * 252
paid = cost[live].groupby(year).mean() * 252 * 100
E.bars(pd.DataFrame({"买卖量（本金的倍数）": turn}), "一年买卖量（三条腿合计，含换月）", unit="倍", digits=0)
E.bars(pd.DataFrame({"成本（%）": paid}), "一年成本", unit="%", digits=1)
five = (d["q"] * d["k"]).diff().abs()[live].mean() * 252
total = traded[live].mean() * 252
print(
    f"平均每年：三条腿合计买卖本金的 {total:.0f} 倍（只数 5 年那条腿 {five:.0f} 倍），成本 {cost[live].mean() * 25200:.1f}%"
)


# %% [markdown]
# ## 11. 自己试
# 把 `Z_WINDOW` 改成 `63`，看打分和成本怎么变；把 `FACTOR_WINDOW` 改成 `504`，看比例是不是更稳；
# 把 `TICK` 改成 `0.5`，看成本少多少。下面这张表是任意一个月里三个合约和蝶式各走了多少，改 `MONTH` 换月份。
# 这些都只是换个角度看，不是新的检验。

# %%
MONTH = "2013-06"
span = daily.index.to_period("M")
MONTH = str(min(max(pd.Period(MONTH, "M"), span[0]), span[-1]))  # 超出数据范围就取最近的一个月
one_month = by_month(daily).loc[MONTH] * 100
E.table(pd.DataFrame({"当月收益（%）": one_month}), digits=2, caption=f"{MONTH}：蝶式是放大后的")
