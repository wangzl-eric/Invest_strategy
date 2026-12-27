# flake8: noqa: E402
"""IDEA-113 的动手版探索：标普500 的钱是夜里赚的还是白天赚的。只做描述，不记账。

价格只用 SPY（yfinance）一个来源。记录里算过的“隔夜账比全天持有多赚多少”是算次数的检验，这里不重算。
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 只在夜里持有标普500，是不是比一直拿着好？（IDEA-113）
#
# 这一本把标普500 基金（SPY）每天的涨跌切成两段：“夜里”是从收盘到第二天开盘，“白天”是从开盘到收盘。
# 然后看两段各长什么样、什么时候一起跌、买卖要花多少钱。
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。

# %% [markdown]
# ## 1. 参数（改完点“全部运行”）
# `END` 只能往早改。`PERIODS` 是分段看的年份。`COST_BP` 是买或卖一次花万分之几。

# %%
END = "2025-09-30"  # 数据看到哪天
PERIODS = [(1993, 1999), (2000, 2009), (2010, 2019), (2020, 2025)]  # 第 6 节分段
TARGET = 10  # 第 4 节：为了好比，都缩放到一年百分之几的波动
VOL_WIN = 63  # 用过去多少天算波动
DAY = "2020-03-16"  # 第 7 节手工算哪一天
COST_BP = 0.5  # 第 8 节：单边成本，万分之几
STALE_CENTS = 0.0  # 第 9 节：开盘价和昨收差几分钱以内算“没动”
EPISODE = ("2008-09-26", "2008-11-21")  # 第 10 节看哪一段

# %%
import numpy as np
import pandas as pd

from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

sys.path.insert(0, str(HERE))
import overnightdata as O  # isort: skip

END = min(pd.Timestamp(END), O.CUTOFF)
d = O.load(END).d  # SPY 每天的开盘、收盘、分红、现金利息
E.names(
    {"night": "夜里", "day": "白天", "all": "全天", "close": "SPY 收盘价", "w": "放大倍数"},
    colors={
        "night": E.SLOTS[0],
        "day": E.SLOTS[1],
        "all": E.INK,
        "close": E.GREY,
        "w": E.SLOTS[0],
    },
)
r = d[["rN", "rD", "rA"]].set_axis(["night", "day", "all"], axis=1)


def by_month(x):
    return (1 + x).groupby(x.index.to_period("M")).prod() - 1


# %% [markdown]
# ## 2. 这是什么东西：一天切成两段
# 除权日的分红归夜里，因为收盘时拿着的人才分得到。两段相乘正好等于全天。
#
# **怎么看**：第一张图是 SPY 的收盘价。第二张图是 1 块钱如果只拿夜里、只拿白天、一直拿着，各变成多少；纵轴是对数刻度。
# 不扣任何成本。
#
# **说明什么**：如果夜里那条线远远高过白天那条，就是“钱在夜里赚”。注意看差距是在哪些年拉开的。

# %%
E.lines(d[["close"]], "SPY 收盘价", unit="美元")
import plotly.graph_objects as go  # isort: skip

grown = (1 + r).cumprod()
fig = go.Figure()
for c, color in (("night", E.SLOTS[0]), ("day", E.SLOTS[1]), ("all", E.INK)):
    s = grown[c].resample("W").last()
    fig.add_scatter(
        x=s.index, y=s.round(3), name=E.name(c), line=dict(color=color, width=2)
    )
fig.update_layout(
    title="<b>1 块钱只拿一段，变成多少（不扣成本）</b>", template="plotly_white", height=380
)
fig.update_yaxes(type="log", title="元", tickvals=[0.5, 1, 2, 5, 10, 20, 50])
fig.show()

# %% [markdown]
# ## 3. 两段的涨跌长什么样
# **怎么看**：横轴是当天涨跌等于几个标准差（平常一天幅度的几倍），柱子是天数（对数刻度），黑线是正态分布应有的天数。
#
# **说明什么**：夜里平时很安静，但出大事时一下跳很远，而且向下的跳更多（偏度为负）。下面的表列出最差和最好的日子。

# %%
E.histograms(r, "每天涨跌的分布，和正态分布比", columns=3)
for c in r:
    print(
        f"{E.name(c)}：偏度 {r[c].skew():.2f}，超额峰度 {r[c].kurt():.1f}，一年波动 {r[c].std() * 252**0.5:.1%}"
    )
pick = {
    "最差的夜里": r.night.nsmallest(5),
    "最好的夜里": r.night.nlargest(5),
    "最差的白天": r.day.nsmallest(5),
    "最好的白天": r.day.nlargest(5),
}
E.table(
    pd.DataFrame(
        {k: [f"{str(i)[:10]}  {v:+.1%}" for i, v in s.items()] for k, s in pick.items()}
    )
)

# %% [markdown]
# ## 4. 什么时候一起跌
# 三段都缩放到一年 `10`% 的波动再比（用整段数据缩放，只为了好比）。夜里和全天扣掉现金利息；白天不占过夜资金，不扣。
# 都没有扣买卖成本。
#
# **怎么看**：小图是从之前最高点跌了多少。下面的表：夏普是“多冒一份波动换多少收益”，越高越好；最后一列是全天最差的
# 十分之一个月里这一段的平均。第二张表把夏普按 `PERIODS` 分段。
#
# **说明什么**：整段一起看，夜里比全天好；分段看，领先靠前面的年份，后面有的段落反过来。这里没扣成本，扣了以后是另一回事
# （第 8 节）。研究里真正的账是按过去的波动放大、扣成本的，结果在下面的记录里。

# %%
excess = r.sub(
    pd.DataFrame({"night": d.cash, "day": 0.0, "all": d.cash}, index=d.index)
)
level = excess / excess.std() / 252**0.5 * TARGET / 100
wealth = (1 + level).cumprod()
E.panels((wealth / wealth.cummax().clip(lower=1) - 1) * 100, "回撤（同样波动下）", unit="%")
mm = by_month(level) * 100
worst = mm["all"] <= mm["all"].quantile(0.10)
path = (1 + level).cumprod()
E.table(
    pd.DataFrame(
        {
            "一年赚（%，扣现金利息后）": level.mean() * 25200,
            "夏普": level.mean() / level.std() * 252**0.5,
            "最大回撤（%）": (path / path.cummax().clip(lower=1) - 1).min() * 100,
            "全天最差月份的平均（%）": mm[worst].mean(),
        }
    ),
    digits=2,
)
sharpe = {}
for a, b in PERIODS:
    part = level[(level.index.year >= a) & (level.index.year <= b)]
    if len(part):
        sharpe[f"{a}到{part.index.year.max()}"] = part.mean() / part.std() * 252**0.5
print("分段看夏普（扣现金利息后，不扣买卖成本）")
E.table(pd.DataFrame(sharpe).T.rename(columns=E.name), digits=2)

# %% [markdown]
# ## 5. 经济状态：衰退、通胀、市场紧张
# 只描述同一个月里发生了什么。“紧张的月份”是指当月全天波动排在最高的五分之一。
#
# **怎么看**：每组柱子是一段，深浅代表不同状态下的平均月收益。
#
# **说明什么**：如果某一段只在坏状态里亏，它的“好”就要打折扣。差别靠少数月份时不可靠，看下面打印的月数。

# %%
m = by_month(r) * 100
slump = X.recession_months(X.nber_cycles(), m.index) == 1
cpi = E.monthly(E.fred("CPIAUCSL", end=str(END.date())))
yoy = ((cpi / cpi.shift(12) - 1) * 100).reindex(m.index)
vol = r["all"].groupby(r.index.to_period("M")).std()
tense = vol >= vol.quantile(0.8)
states = {
    "经济衰退和平时": {"衰退": slump, "平时": ~slump},
    "通胀高低": {"低于2%": yoy < 2, "2%到3%": yoy.between(2, 3), "高于3%": yoy > 3},
    "市场紧张和平静": {"紧张": tense, "平静": ~tense},
}
for title, groups in states.items():
    E.bars(
        pd.DataFrame({k: m[v].mean() for k, v in groups.items()}),
        f"{title}：每一段的平均月收益",
        unit="%/月",
        digits=2,
    )
    print(title, "月数：", {k: int(v.sum()) for k, v in groups.items()})

# %% [markdown]
# ## 6. 研究里的核对，重算一遍：夜里比白天赚得多吗
# **怎么看**：上图每一年有两根柱子，蓝的是夜里，橙的是白天，纵轴是百分之几一年。表是按 `PERIODS` 分段的平均，单位是百分之几一年（简单平均，不扣成本）。
#
# **说明什么**：夜里领先主要来自早年。后面的年份两段差得很小，有些年份反过来。这不像一份一直都在的报酬。

# %%
yearly = r[["night", "day"]].groupby(r.index.year).mean() * 25200
fig = go.Figure()
for c, color in (("night", E.SLOTS[0]), ("day", E.SLOTS[1])):
    fig.add_bar(
        x=yearly.index, y=yearly[c].round(1), name=E.name(c), marker_color=color
    )
fig.update_layout(
    title="<b>一年平均：夜里和白天</b>", template="plotly_white", height=380, barmode="group"
)
fig.update_yaxes(title="%/年")
fig.show()
rows = {}
for a, b in PERIODS:
    part = r[(r.index.year >= a) & (r.index.year <= b)]
    if len(part):
        rows[f"{a}到{part.index.year.max()}"] = {
            "夜里": part.night.mean() * 25200,
            "白天": part.day.mean() * 25200,
            "夜里的波动": part.night.std() * 1587.45,
            "白天的波动": part.day.std() * 1587.45,
        }
E.table(pd.DataFrame(rows).T)
print(f"夜里比白天高的年份占 {(yearly.night > yearly.day).mean():.0%}，共 {len(yearly)} 年")

# %% [markdown]
# ## 7. 要放大多少倍，再手工算一天
# 夜里比全天安静。要和一直拿着冒一样的风险，夜里的仓位要放大，最多两倍。倍数 = 过去全天的波动 / 过去夜里的波动。
#
# **怎么看**：线是每天该放大几倍。下面是一天的手工算法，默认是 2020 年暴跌最凶的一个早上。
#
# **说明什么**：倍数常常顶到上限。放大之后，每天两次买卖的钱也跟着放大。

# %%
sigma = r[["all", "night"]].rolling(VOL_WIN).std()
w = np.minimum(O.CAP, sigma["all"] / sigma["night"]).dropna()
E.lines(pd.DataFrame({"w": w}), "夜里仓位要放大几倍", unit="倍")
day = d.index[max(d.index.searchsorted(pd.Timestamp(DAY), side="right") - 1, 1)]
prev = d.index[d.index.get_loc(day) - 1]
c0, o1, c1, div = d.close[prev], d.open[day], d.close[day], d["div"][day]
print(f"{prev.date()} 收盘 {c0:.2f}；{day.date()} 开盘 {o1:.2f}，收盘 {c1:.2f}，当天分红 {div:.2f}")
print(f"  夜里 = ({o1:.2f} + {div:.2f}) / {c0:.2f} - 1 = {d.rN[day]:+.2%}")
print(f"  白天 = {c1:.2f} / {o1:.2f} - 1 = {d.rD[day]:+.2%}")
print(f"  两段相乘 {(1 + d.rN[day]) * (1 + d.rD[day]) - 1:+.2%}，全天 {d.rA[day]:+.2%}")
used = d.index[max(d.index.get_loc(prev) - 1, 0)]  # 研究的写法：倍数只用到前一天再往前一天的数据
if used in w.index:
    sa, sn = sigma.loc[used, "all"], sigma.loc[used, "night"]
    print(f"倍数用到 {used.date()} 为止：全天波动 {sa:.3%} / 夜里波动 {sn:.3%}，封顶后 = {w[used]:.2f}")
    print(
        f"  放大后这一晚的账户涨跌 = {w[used]:.2f} × {d.rN[day]:+.2%} = {w[used] * d.rN[day]:+.2%}"
    )

# %% [markdown]
# ## 8. 买卖要花多少钱
# 只夜里持有，每天收盘买、开盘卖，一年买卖两百多个来回。这里只算钱花多少，不用任何收益。
#
# **怎么看**：柱子是一年花掉本金的百分之几，等于 2 × 放大倍数 × 单边成本 × 252。
#
# **说明什么**：单边成本改一点点，一年的花费就差很多。夜里多赚的部分要先盖过它。

# %%
cost = 2 * w * COST_BP / 10000 * 252 * 100
paid = cost.groupby(cost.index.year).mean()
E.bars(
    pd.DataFrame(
        {"一年成本": paid.set_axis([f"{y // 100}<br>{y % 100:02d}" for y in paid.index])}
    ),
    f"单边 {COST_BP} 个万分点时一年花多少",
    unit="%",
    labels=False,
)
print(
    f"整段平均：放大 {w.mean():.2f} 倍，顶到上限的天数占 {(w >= O.CAP).mean():.0%}，一年成本 {cost.mean():.1f}%"
)

# %% [markdown]
# ## 9. 另一项核对：开盘价是真的成交价吗
# 如果开盘价常常原样等于昨天收盘价，可能是没有真的成交，夜里那段就失真。早年最小价位粗，本来就常常相等。
#
# **怎么看**：深色柱是实际“没动”的天数占比，浅色柱是按当年最小价位估计该有的占比。
#
# **说明什么**：大多数年份两者差不多或很低。少数年份明显偏高，那些天的夜里收益被记成零，对“夜里赚钱”是不利的方向。

# %%
prev_close = d.close.shift(1)
still = (d.open - prev_close).abs() <= STALE_CENTS / 100 + 1e-6
expected = O.print_quality(d)["expected_share"]
quality = pd.DataFrame(
    {
        "实际占比": still.groupby(d.index.year).mean() * 100,
        "按最小价位该有的": expected.astype(float) * 100,
    }
)
E.bars(
    quality.set_axis([f"{y // 100}<br>{y % 100:02d}" for y in quality.index]),
    "开盘价等于昨收的天数占比",
    unit="%",
    labels=False,
)

# %% [markdown]
# ## 10. 自己试
# 改 `EPISODE`，看那一段里夜里和白天各亏了多少（按一倍仓位、不扣成本）。
# 也可以试 `("2001-09-10", "2001-09-21")` 或 `("2020-02-21", "2020-03-23")`；把 `COST_BP` 改成 `2`；
# 把 `VOL_WIN` 改成 `21`。这些都只是换个角度看，不是新的检验。

# %%
part = r.loc[EPISODE[0] : EPISODE[1]]
if part.empty:
    print("这段没有数据，换一个 EPISODE")
else:
    total = (1 + part).prod() - 1
    E.bars(
        pd.DataFrame({"这段累计": total * 100}),
        f"{part.index[0].date()} 到 {part.index[-1].date()}：各段累计涨跌",
        unit="%",
    )
    E.table(
        pd.DataFrame({"这段累计（%）": total * 100, "最差一天（%）": part.min() * 100}), digits=2
    )
