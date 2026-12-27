# flake8: noqa: E402
"""IDEA-102 的动手版探索：期货上的趋势跟踪。只做描述，不看信号之后单个市场的收益，不记账。

价格是 CME 结算价，算出来的数不进公开仓库：这一本用 ``--no-run`` 存，读者自己点全部运行。
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 期货上“涨了就买、跌了就卖”，能在底仓亏钱时赚钱吗？（IDEA-102）
#
# **这一本存的时候没有带结果：点一次“全部运行”就会填满。** 这说的是分隔线上面的探索部分，读行情大约要一两分钟；下面的研究记录保留原来存好的内容。
#
# 期货是约定将来某天按今天定的价格买卖的合约，做多做空一样容易。“趋势跟踪”（英文简称 CTA）是按过去几个月的涨跌决定多空。
# “底仓”是长期拿着几类资产、只做多的那本账。要问的是：底仓亏钱的月份，这本期货账赚不赚。
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。
# 数据是芝加哥商品交易所的每日结算价，只读到 2021 年底。

# %% [markdown]
# ## 1. 参数（改完点“全部运行”）
# `MARKET` 换一个市场看，例如 `"ES"` 股指、`"ZN"` 十年美债、`"6J"` 日元、`"GC"` 黄金。`END` 只能往早改。

# %%
MARKET = "CL"  # 细看哪个市场（默认原油）
END = "2021-12-31"  # 数据看到哪天
SPEEDS = [(16, 64, 7.5), (32, 128, 5.3), (64, 256, 3.75)]  # 快线天数、慢线天数、放大倍数
DAY = "2014-10-01"  # 第 6 节手工算哪一天
VR_MONTHS = (3, 6, 12)  # 第 7 节看几个月的方差比
BAD = 0.0  # 第 8 节：底仓当月收益低于百分之几算“亏钱的月份”

# %%
import numpy as np
import pandas as pd

from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

sys.path.insert(0, str(HERE))
import checks as C  # isort: skip
import cta  # isort: skip

END = min(pd.Timestamp(END), pd.Timestamp(cta.END))
whole = cta.load()  # 41 个市场，这一步最慢
d = cta.Data(
    *(x.loc[:END] for x in (whole.ret, whole.price, whole.level, whole.carry)),
    {k: v[v <= END] for k, v in whole.rolls.items()},
    whole.cost_rate.loc[:END],
)
sig = cta.ann_vol(d.ret)  # 年化波动：最近大约 35 天每天涨跌的幅度，换算成一年
NAMES = dict(
    zip(
        cta.ROOTS,
        "标普500 纳斯达克100 罗素2000 道指 标普中盘 日经225 2年美债 5年美债 10年美债 超长10年美债 30年美债 超长30年美债 "
        "澳元 英镑 加元 欧元 日元 墨西哥比索 新西兰元 瑞郎 原油 天然气 取暖油 汽油 布伦特原油 黄金 白银 铜 铂 钯 "
        "玉米 大豆 小麦 硬红麦 豆粕 豆油 燕麦 糙米 活牛 瘦肉猪 育肥牛".split(),
    )
)
CLS = dict(zip(cta.CLASSES, ["股指", "国债", "外汇", "能源", "金属", "农产品"]))
E.names(
    {
        **NAMES,
        **CLS,
        "price": "实际结算价",
        "adj": "扣掉换月价差后的价",
        "cta": "期货趋势账",
        "r1": "M-070 底仓",
    },
    colors={
        **dict(zip(CLS, E.SLOTS)),
        "ES": E.SLOTS[6],
        "ZN": E.SLOTS[5],
        "GC": E.SLOTS[3],
        "CL": E.SLOTS[7],
        MARKET: E.SLOTS[0],
        "price": E.GREY,
        "adj": E.SLOTS[0],
        "cta": E.SLOTS[0],
        "r1": E.INK,
    },
)


def by_month(r):
    """日收益合成月收益；整月没有数据的记为空。"""
    return (1 + r).groupby(r.index.to_period("M")).prod(min_count=1) - 1


# %% [markdown]
# ## 2. 这是什么东西：一张期货合约和它的价格
# 合约会到期，拿着的人要换到下一张（换月）。两张合约价钱不同，直接接起来会有假的跳价。
#
# **怎么看**：一条是当时实际的结算价，一条把换月价差扣掉了；第二张图是“展期收益”：远月比近月便宜时为正，价格不动拿着多头也赚。
#
# **说明什么**：两条线之间的距离怎么变，就是换月累计赚了或赔了多少。只看报价会看错自己的盈亏。

# %%
both = pd.DataFrame({"price": d.price[MARKET], "adj": d.level[MARKET]}).dropna()
E.lines(both, f"{NAMES[MARKET]}：实际报价和扣掉换月价差后的价", unit="价格")
E.lines(
    d.carry[[MARKET]].dropna().rolling(21).mean().dropna() * 100,
    f"{NAMES[MARKET]}：一年的展期收益",
    unit="%/年",
)

# %% [markdown]
# ## 3. 每天的涨跌长什么样
# **怎么看**：横轴是当天涨跌等于几个标准差（平常一天幅度的几倍），柱子是天数（对数刻度），黑线是正态分布应有的天数。
#
# **说明什么**：柱子伸到黑线外面就是肥尾：大涨大跌比正态分布多。偏度为负表示大跌比大涨更狠。仓位要按肥尾来定。

# %%
show = [MARKET] + [x for x in ("ES", "ZN", "CL", "GC") if x != MARKET][:3]
E.histograms(d.ret[show], "每天涨跌的分布，和正态分布比", columns=2)
r = d.ret[MARKET].dropna()
m = by_month(r)
print(f"偏度：日 {r.skew():.2f}，月 {m.skew():.2f}；超额峰度：日 {r.kurt():.1f}")
pick = {
    "最差的5天": r.nsmallest(5),
    "最好的5天": r.nlargest(5),
    "最差的5个月": m.nsmallest(5),
    "最好的5个月": m.nlargest(5),
}
E.table(
    pd.DataFrame(
        {k: [f"{str(i)[:10]}  {v:+.1%}" for i, v in s.items()] for k, s in pick.items()}
    )
)

# %% [markdown]
# ## 4. 什么时候一起跌
# 这一节只看“一直做多”。每个市场先缩放到一年 10% 的波动（用整段数据缩放，只为了好比），再在六大类里取平均。
#
# **怎么看**：六张小图是从之前最高点跌了多少。下面的色块是股市最差的十分之一个月里，各类平均涨跌：红跌蓝涨。
#
# **说明什么**：股市大跌的月份里还是蓝色的那一类，才分散得了风险。

# %%
level = d.ret / d.ret.std() / 252**0.5 * 0.10
klass = pd.DataFrame(
    {c: level[rs].mean(axis=1) for c, rs in cta.CLASSES.items()}
).dropna()
klass = klass / klass.std() / 252**0.5 * 0.10
wealth = (1 + klass).cumprod()
E.panels((wealth / wealth.cummax() - 1) * 100, "各类资产做多时的回撤", unit="%")
km = by_month(klass) * 100
es = by_month(d.ret["ES"]).reindex(km.index)
worst = es <= es.quantile(0.10)
E.heat(
    pd.DataFrame({"全部月份": km.mean(), "股市最差的月份": km[worst].mean()}),
    "各类做多的平均月收益（%）",
    digits=2,
)

# %% [markdown]
# ## 5. 经济状态：衰退、通胀、市场紧张
# 只描述同一个月里发生了什么。“紧张的月份”是指当月股指期货波动排在最高的五分之一。
# 这段数据里的衰退只有 2020 年春天那一次，月份很少，别当规律。
#
# **怎么看**：每组柱子是一类资产，深浅代表不同状态下做多的平均月收益。
#
# **说明什么**：哪一类在坏状态里不亏，哪一类最怕通胀高或市场紧张。差别靠少数月份时不可靠，看下面打印的月数。

# %%
slump = X.recession_months(X.nber_cycles(), km.index) == 1
cpi = E.monthly(E.fred("CPIAUCSL", end=str(END.date())))
yoy = ((cpi / cpi.shift(12) - 1) * 100).reindex(km.index)
vol = d.ret["ES"].groupby(d.ret.index.to_period("M")).std().reindex(km.index)
tense = vol >= vol.quantile(0.8)
states = {
    "经济衰退和平时": {"衰退": slump, "平时": ~slump},
    "通胀高低": {"低于2%": yoy < 2, "2%到3%": yoy.between(2, 3), "高于3%": yoy > 3},
    "市场紧张和平静": {"紧张": tense, "平静": ~tense},
}
for title, groups in states.items():
    E.bars(
        pd.DataFrame({k: km[v].mean() for k, v in groups.items()}),
        f"{title}：各类做多的平均月收益",
        unit="%/月",
        digits=2,
        labels=False,
    )
    print(title, "月数：", {k: int(v.sum()) for k, v in groups.items()})

# %% [markdown]
# ## 6. 信号长什么样，再手工算一天
# 趋势打分：快均线减慢均线，除以价格每天的正常波动，再乘一个固定倍数，超过正负 20 截住。正数做多，负数做空。
#
# **怎么看**：第一张图是所选市场的趋势分和展期分。六张小图是每一类的平均趋势分，在零线上面表示整体偏多。
#
# **说明什么**：国债和股指多数年份偏多，和底仓拿的是同一个方向；这正是它帮不上底仓的一个线索。

# %%
trend = cta.trend_forecast(d, sig, SPEEDS)
carry = cta.carry_forecast(d, sig)
two = pd.DataFrame({"趋势分": trend[MARKET], "展期分": carry[MARKET]}).dropna()
E.lines(two.resample("ME").last(), f"{NAMES[MARKET]}：两种打分", unit="分")
alive = trend.where(cta.live(d))
E.panels(
    pd.DataFrame({c: alive[rs].mean(axis=1) for c, rs in cta.CLASSES.items()})
    .dropna()
    .resample("ME")
    .last(),
    "各类的平均趋势分：零线上是偏多",
    unit="分",
)
day = d.ret.loc[: max(pd.Timestamp(DAY), d.ret.index[0])].index[-1]
if not cta.live(d).loc[day, MARKET]:
    print(f"{NAMES[MARKET]} 到 {day.date()} 还没有满一年的行情，换一个 DAY")
else:
    lv, price, vol1 = (
        d.level[MARKET].ffill(),
        d.price[MARKET].ffill(),
        sig.loc[day, MARKET],
    )
    print(
        f"{day.date()} {NAMES[MARKET]}：价格 {price[day]:.2f}，年化波动 {vol1:.1%}，一天的正常价差 {price[day] * vol1 / 16:.3f}"
    )
    for fast, slow, scalar in SPEEDS:
        a = lv.ewm(span=fast, min_periods=fast).mean()[day]
        b = lv.ewm(span=slow, min_periods=slow).mean()[day]
        raw = scalar * (a - b) / (price[day] * vol1 / 16)
        print(
            f"  {fast}日均线 {a:.2f} 减 {slow}日均线 {b:.2f}，打分 {np.clip(raw, -20, 20):+.1f}"
        )
    score = cta.combined(trend, carry).loc[day, MARKET]
    peers = cta.CLASSES[cta.CLASS_OF[MARKET]]
    budget = cta.RISK / len(cta.CLASSES) / int(cta.live(d).loc[day, peers].sum())
    print(
        f"  均线用扣掉换月价差后的价。趋势分 {trend.loc[day, MARKET]:+.1f}，展期分 {carry.loc[day, MARKET]:+.1f}，合成 {score:+.1f}"
    )
    print(
        f"  仓位占本金 = {score:+.1f}/10 × 风险预算 {budget:.4f} ÷ {vol1:.3f} = {score / 10 * budget / vol1:+.1%}"
    )
    held = cta.run_book(d, cta.combined(trend, carry), sig, start=cta.book_start(whole))
    print(
        f"  账上实际拿着 {held.weights.loc[day, MARKET]:+.1%}（偏差不到一成就不动，省成本；这还是缩放到一年 10% 波动之前）"
    )


# %% [markdown]
# ## 7. 价格会不会接着走（方差比）
# 方差比：几个月合起来的涨跌有多散，除以单月的散度乘月数。大于 1 说明涨了容易接着涨，小于 1 说明容易退回来。
#
# **怎么看**：每组柱子是一类市场的中位数，深浅是合几个月看；下面的小表把几种月数放在一起取中位数，和记录里的算法一样。1 是分界。
#
# **说明什么**：趋势跟踪要靠“接着走”。这些年只有少数几类大于 1，其余更像来回震荡。

# %%
ret = d.ret.loc[cta.book_start(whole) :]
months = by_month(ret)
ratio = {
    c: {
        q: [
            C.vr_z(months[x].dropna().to_numpy(), q)[0]
            for x in rs
            if months[x].count() > 2 * q
        ]
        for q in VR_MONTHS
    }
    for c, rs in cta.CLASSES.items()
}
vr = pd.DataFrame(
    {
        f"{q}个月": {c: pd.Series(v[q], dtype=float).median() for c, v in ratio.items()}
        for q in VR_MONTHS
    }
)
E.bars(vr, "方差比：大于 1 才有延续", digits=2)
pooled = {
    c: pd.Series(sum(v.values(), []), dtype=float).median() for c, v in ratio.items()
}
E.table(pd.DataFrame({"几种月数合起来的中位数": pooled}), digits=2)


# %% [markdown]
# ## 8. 核心问题：底仓亏钱的月份，这本账赚不赚
# 期货账按研究开始前定死的规则现算（上面改均线不影响它），扣了交易成本，再缩放到一年 10% 的波动。
# 底仓用另一项研究存下的 M-070 日收益。两者都是扣掉现金利息后的收益，按同一个月对照。
#
# **怎么看**：柱子是两本账在底仓亏钱的月份和其他月份的平均月收益。下面第一张表把两本账都缩放到同样波动再比；缩放用整段数据，只为展示。
#
# **说明什么**：分散风险的账应当在底仓亏钱的月份为正。这本账在这些月份也亏，在底仓赚钱时才赚。

# %%
F = cta.combined(cta.trend_forecast(d, sig), carry)
book = cta.run_book(d, F, sig, start=cta.book_start(whole))
k = C.scale_ex_ante(book.net.loc[book.weights.index >= cta.book_start(whole)])
daily = (k * book.net).dropna()
r1 = pd.read_csv(
    ROOT / "knowledge/studies/2026-12-16_ladder-r1-r2-r4/results/ladder_daily.csv.gz",
    index_col=0,
    parse_dates=True,
)["R1"].loc[:END]
pair = pd.concat({"cta": by_month(daily), "r1": by_month(r1)}, axis=1).dropna() * 100
down = pair.r1 < BAD
E.bars(
    pd.DataFrame({"底仓亏钱的月份": pair[down].mean(), "其他月份": pair[~down].mean()}),
    "两本账的平均月收益",
    unit="%/月",
    digits=2,
)
same = pair * (10 / (pair.std() * 12**0.5))
tail = es.reindex(same.index)
tail = tail <= tail.quantile(0.10)
path = (1 + same / 100).cumprod()
E.table(
    pd.DataFrame(
        {
            "一年赚（%）": same.mean() * 12,
            "夏普": same.mean() / same.std() * 12**0.5,
            "最大回撤（%）": (path / path.cummax().clip(lower=1) - 1).min() * 100,
            "股市最差月份的平均（%）": same[tail].mean(),
        }
    ),
    digits=2,
)
print(
    f"共 {len(pair)} 个月，其中底仓亏钱 {int(down.sum())} 个月；两本账月度相关 {pair.cta.corr(pair.r1):.2f}"
)
part = (book.contrib.mul(k, axis=0)).loc[daily.index]
part = part.T.groupby(pd.Series(cta.CLASS_OF)).sum().T
part = part.groupby(part.index.to_period("M")).sum() * 100
ten = pair.r1.nsmallest(10).index
E.table(
    pair.loc[ten].join(part.loc[ten]),
    caption="底仓最差的十个月：两本账的收益，和期货账里每一类贡献了多少（%）",
    digits=1,
)

# %% [markdown]
# ## 9. 自己试
# 改 `MONTH`，看那个月期货账是谁赚谁亏。还可以：第 1 节换 `MARKET`；把 `SPEEDS` 改成 `[(8, 32, 10.6)]` 看打分变快多少；
# 把 `BAD` 改成 `-1.0`，只看底仓亏得多的月份。这些都只是换个角度看，不是新的检验。

# %%
MONTH = "2013-05"
span = daily.index.to_period("M")
MONTH = str(min(max(pd.Period(MONTH, "M"), span[0]), span[-1]))  # 超出数据范围就取最近的一个月
one = (book.contrib.mul(k, axis=0)).loc[MONTH].sum().dropna().sort_values() * 100
E.table(
    pd.DataFrame(
        {
            "亏得最多": [f"{NAMES[i]} {v:+.2f}" for i, v in one.head(6).items()],
            "赚得最多": [f"{NAMES[i]} {v:+.2f}" for i, v in one.tail(6)[::-1].items()],
        }
    ),
    caption=f"{MONTH}：各市场给期货账的贡献（%）",
)
