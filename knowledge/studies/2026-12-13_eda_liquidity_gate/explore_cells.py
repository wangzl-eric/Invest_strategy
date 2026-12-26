# flake8: noqa: E402
"""IDEA-093: the five signs of a run for dollars, computed again cell by cell (G258). Description only: no return is
sorted by a sign or an alarm, nothing after 2021 is read, the VIX is never shown day by day in the saved copy."""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2])]

# %% [markdown]
# # 大家同时抢美元的时候：自己动手看
#
# 问题：很多人同一天急着换现金时，股票、债券、黄金会一起跌；把几个迹象合起来看，能不能比只看波动率指数更少误报？
#
# 改了参数，从那一格往下按 Shift+Enter。之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。

# %% [markdown]
# ## 1. 参数
# `END` 数据截止日（只能往早改，这项研究只看到 2021 年底）。`DAY` 手算哪一天。
# `LOSS`、`BREADTH` 怎样算一次“挤兑”。`OUT_AT`、`BACK_AT` 读数到多高离场、低到多少回来。
# 读数是“比过去多少天高”：越接近一，说明过去比它低的日子越多。

# %%
import os

import numpy as np
import pandas as pd

from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as nb
from knowledge.shared.eda import withheld
from knowledge.shared.eda.data import load_fred

import liq_inputs as li  # isort: skip
import liq_rules as sq  # isort: skip

END, DAY = "2021-12-31", "2020-03-06"
LOSS, BREADTH = 0.04, 4
OUT_AT, BACK_AT = 0.80, 0.50

assert END <= str(li.SEEN_END.date()), "2022 年以后这项研究只数过次数，不打开"
PUBLIC = os.environ.get(withheld.PUBLIC_BUILD) == "1"  # 放进公开仓库的那一份
b = li.bars(pd.Timestamp(END))
fred = load_fred(li.SIGNAL_FRED, on=b.days, start=li.FIRST, clock=END)
one, per_fund = sq.indicators(b.panel, b.ex, fred)
pct, five, average = sq.readings(one, per_fund)
H = sq.H
print(f"尺子组合 {len(sq.UNIVERSE)} 只基金，波动目标 {sq.TARGET:.0%}；往后看的长度 {H} 个交易日")
print(f"默认：读数到 {OUT_AT} 离场，低于 {BACK_AT} 回来；跌到 {LOSS:.0%} 且 {BREADTH} 类一起跌算挤兑")

# %% [markdown]
# ## 2. 这是什么东西：一把尺子
# 尺子组合：股票、国债、抗通胀国债、信用债、商品五类，风险各占一样多，整体放到固定的波动。它不是策略，只用来量“一起跌”。
#
# 怎么看：扣掉现金利息后的累计值，起点为零；细线是各类资产贡献了多少。
# 说明什么：长期看五类是轮流出力的，只有少数几段全部同时向下。

# %%
names = {"mix": "整本组合", "stocks": "股票", "treasuries": "国债", "inflation": "抗通胀国债"}
names.update({"credit": "信用债", "commodities": "商品"})
nb.names(names)
w = sq.mix_weights(b.ex[sq.UNIVERSE], sq.SLEEVES)
held = w.shift(1) * b.ex[sq.UNIVERSE]  # 前一天收盘定的权重，乘当天超过现金的收益
parts = pd.DataFrame(
    {k: held[v].sum(axis=1, min_count=1) for k, v in sq.SLEEVES.items()}
)
parts = parts.loc[li.SEEN[0] : END]
mix = parts.sum(axis=1).rename("mix")
total = 100 * pd.concat([mix, parts], axis=1).cumsum()
nb.lines(total, f"整本组合超过现金累计 {total.mix.iloc[-1]:.0f}%", "累计（%）", height=420, digits=1)

# %% [markdown]
# ## 3. 分布
# 怎么看：横轴是日收益偏离平常几个标准差，柱子是天数（对数刻度），黑线是正态分布应该有的天数。
# 说明什么：左边的尾巴比钟形曲线长，偏度小于零就是大跌比大涨猛。

# %%
both = pd.concat([mix, parts], axis=1)
nb.histograms(both, "各类资产和整本组合都有厚尾", columns=3)
month = both.groupby(both.index.to_period("M")).sum()
facts = pd.DataFrame(
    {
        "偏度": both.skew(),
        "超额峰度": both.kurt(),
        "最差一天（%）": 100 * both.min(),
        "最差一天是": both.idxmin().dt.strftime("%Y-%m-%d"),
        "最差一月（%）": 100 * month.min(),
        "最差一月是": month.idxmin().astype(str),
    }
)
nb.table(facts, digits=1)

# %% [markdown]
# ## 4. 什么时候一起跌
# 怎么看：上图是组合比前面最高点低多少。下图是组合最差的几个月里，每一类各亏了多少。
# 说明什么：最深的坑在 2008 年秋天，2020 年春天掉得很快；最差的月份里常常好几类一起在零线下。

# %%
WORST = 8  # 看最差的几个月
value = (1 + mix).cumprod()
fall = 100 * (value / value.cummax() - 1)
nb.lines(
    fall.to_frame("mix"), f"整本组合最深回撤 {fall.min():.0f}%", "比前高低（%）", height=300, digits=1
)
bad = month.nsmallest(WORST, "mix").sort_index()
labels = [f"{m.year % 100:02d}年{m.month}月" for m in bad.index]
five_down = int((bad[list(sq.SLEEVES)] < 0).sum(axis=1).ge(BREADTH).sum())
title = f"最差的 {WORST} 个月里，有 {five_down} 个月至少 {BREADTH} 类一起亏"
nb.stack((100 * bad[list(sq.SLEEVES)]).set_axis(labels), title, "当月贡献（%）")

# %% [markdown]
# ## 5. 不同状态
# 事后分组：同一个月的状态配同一个月的收益。衰退和通胀数字当时要晚一些才公布。紧张月指股票当月波动最高的那一部分。
#
# 怎么看：色块是该状态下月均收益乘十二，蓝正红负。
# 说明什么：衰退月和紧张月里股票、信用和商品一起变红，国债是主要的缓冲。

# %%
INFLATION, HOT = (2.0, 3.0), 0.80  # 通胀同比的两道线（%）；波动高过这个分位算紧张月
months = month.index
cpi = nb.fred("CPIAUCSL", end=END)
yoy = 100 * (cpi / cpi.shift(12) - 1)
yoy.index = yoy.index.to_period("M")
yoy = yoy.reindex(months)
rec = X.recession_months(X.nber_cycles(), months) == 1
spy = b.panel["ret"]["SPY"].loc[li.SEEN[0] : END]
vol = spy.groupby(spy.index.to_period("M")).std()
hot = vol > vol.quantile(HOT)
groups = {
    "全部": yoy.index == yoy.index,
    "衰退": rec,
    "扩张": ~rec,
    "低通胀": yoy < INFLATION[0],
}
groups.update(
    {"中通胀": yoy.between(*INFLATION), "高通胀": yoy > INFLATION[1], "紧张月": hot, "平静月": ~hot}
)
nb.heat(
    pd.DataFrame({k: 1200 * month[v].mean() for k, v in groups.items()}).T,
    "各状态下的年化平均收益（%）",
)
nb.table(pd.DataFrame({"月数": {k: int(np.sum(v)) for k, v in groups.items()}}), digits=0)

# %% [markdown]
# ## 6. 挤兑是怎么认出来的
# 某天起往后几天，组合大跌、多数类别一起跌、美元走强、信用利差变宽，四条都满足就记一天。这是事后给日子贴标签，不是信号。
# 离得近的日子并成一次。
#
# 怎么看：一行一次挤兑，深度是那段里组合最多跌了多少。
# 说明什么：默认门槛下次数很少，想靠这么几次证明哪个开关有用，几乎办不到。

# %%
out = li.described(["DTWEXBGS", "BAA10Y"], pd.Timestamp(END))
at_usd = sq.on_sessions(out["DTWEXBGS"], b.days)
at_baa = sq.on_sessions(out["BAA10Y"], b.days)
move_usd = sq.on_sessions(sq.ordinary_move(out["DTWEXBGS"], log=True), b.days)
move_baa = sq.on_sessions(sq.ordinary_move(out["BAA10Y"], log=False), b.days)
tag = sq.d1_days(
    sq.sleeve_results(w, b.ex, sq.SLEEVES),
    np.log(at_usd.shift(-H) / at_usd),
    move_usd,
    at_baa.shift(-H) - at_baa,
    move_baa,
    breadth=BREADTH,
    loss=LOSS,
)
inside = b.days[b.days >= li.SEEN[0]]
tag = tag.reindex(inside).fillna(False)
tag.iloc[-H:] = False  # 末尾几天看不到完整的后续
falls = sq.all_falls(tag, w.loc[inside], sq.growth(b.ex[sq.UNIVERSE]).loc[inside])
rows = [(inside[f.first], inside[f.last], 100 * f.depth) for f in falls]
print(f"挤兑日 {int(tag.sum())} 天，并成 {len(falls)} 次（{li.SEEN[0].year} 年到截止日）")
nb.table(
    pd.DataFrame(rows, columns=["第一天", "最后一天", "深度（%）"], index=range(1, len(rows) + 1)),
    digits=1,
)

# %% [markdown]
# ## 7. 五个读数这些年的样子
# 五个迹象：买保护的价格（VIX 曲线）、美元与短期资金、信用利差、债券基金自己好不好卖、本该安全的资产是不是也在跌。
# 每个迹象先换成“比自己过去多少天高”，越高越紧张。
#
# 怎么看：四张小图是不含波动率指数的四个读数，每个点是一个月的平均。含它的读数和开关状态只在本机运行时画。
# 说明什么：单个读数常常自己冒高；信用和债券基金这两个在 2008 年秋天和 2020 年春天明显冲高，另外两个没那么整齐。
# 数据：穆迪 Baa、Aaa 收益率，经 FRED（圣路易斯联储）；版权归穆迪。

# %%
signs = {"protection": "买保护（VIX 曲线）", "dollars": "美元与短期资金", "credit_sign": "信用"}
signs.update({"fund_liquidity": "债券基金好不好卖", "safe_assets": "安全资产也在跌"})
signs.update({"vix": "只看 VIX 曲线", "pair": "VIX 加美元", "five": "五个读数的平均"})
nb.names(signs)
read = five.rename(columns={"credit": "credit_sign"}).loc[
    average.first_valid_index() : END
]
calm = (
    read[["dollars", "credit_sign", "fund_liquidity", "safe_assets"]]
    .resample("ME")
    .mean()
)
nb.panels(calm, "四个读数（按月平均）：多数时间在中间来回", "读数", columns=2, digits=2)
rank = read.corr(method="spearman").to_numpy()[np.triu_indices(read.shape[1], 1)]
print(f"五个读数两两之间的秩相关平均 {rank.mean():.2f}：不是一个东西量了五遍")
curve = fred["VIXCLS"] / fred["VXVCLS"]  # 三十天和三个月的 VIX 之比，当天收盘能看到的是前一天的值
win = read.index
pair_mean = pct.loc[win, ["vix_curve", "dollar"]].mean(axis=1, skipna=False)
gates = pd.DataFrame(
    {
        "vix": sq.vix_gate(curve.loc[win]),
        "pair": sq.switch(
            (curve.loc[win] >= 1) & (pct.loc[win, "dollar"] >= OUT_AT),
            pair_mean < BACK_AT,
        ),
        "five": sq.switch(average.loc[win] >= OUT_AT, average.loc[win] < BACK_AT),
    }
)
if PUBLIC:
    print(f"{withheld.MARK}含 VIX 的读数和开关的逐日曲线不放进公开仓库（Cboe 的条款）。在本机运行这一格就能看到。")
else:
    nb.lines(
        pd.DataFrame({"protection": read.protection, "five": average.loc[win]}),
        "含波动率指数的读数",
        "读数",
    )
    nb.panels(gates.astype(float), "三个开关什么时候在场外（一 = 场外）", "场外", columns=1, digits=0)

# %% [markdown]
# ## 8. 手算一天
# 取 `DAY` 当天或之前最后一个交易日。FRED 的值要过后才看得到：多数晚一天，美元指数每周才公布一次。
#
# 以美元为例：拿当时看得到的美元指数往回算涨幅，再数过去有多少天比它小。

# %%
t = read.loc[:DAY].index[-1]
v = one["dollar"].loc["1993":t].dropna()
x, past = v.iloc[-1], v.iloc[:-1]
rank_t = ((past < x).sum() + 0.5 * (past == x).sum()) / len(past)
print(f"{t.date()}：美元指数过去 {H} 个交易日的变化 {100 * x:.2f}%（对数）")
print(
    f"过去 {len(past)} 天里有 {int((past < x).sum())} 天比它小，读数 {rank_t:.2f}（表里的值 {pct.dollar.loc[t]:.2f}）"
)
print(
    f"四个不含 VIX 的读数："
    + "，".join(f"{nb.name(c)} {read.loc[t, c]:.2f}" for c in read.columns[1:])
)
if PUBLIC:
    print(f"{withheld.MARK}VIX 曲线的值、五个读数的平均和开关状态只在本机运行时打印。")
else:
    print(f"VIX 曲线比值 {curve.loc[t]:.2f}，平均读数 {average.loc[t]:.2f}")
    print(
        "开关："
        + "，".join(f"{nb.name(c)}{'在场外' if gates.loc[t, c] else '在场内'}" for c in gates)
    )

# %% [markdown]
# ## 9. 这些开关响得多不多
# 只数信号本身：一年响几次、一次多长、多少时间在场外。不看响完之后涨跌。
#
# 怎么看：表里一行一个开关；柱子是每年在场外的时间占比。
# 说明什么：默认参数下，加上美元条件后响得比只看曲线略少；五个读数的平均很少响，次数太少，说明不了什么。
# 美元指数现在按每周的公布日算，当时的记录按第二天就能看到算，所以后两个开关的次数和下面的记录略有不同。

# %%
years = len(win) / 252
table, spells = {}, {c: sq.spells(gates[c]) for c in gates}
for c, s in spells.items():
    row = [len(s), len(s) / years, s.sessions.median(), 100 * gates[c].mean()]
    table[c] = row
heads = ["次数", "每年几次", "一次多长（交易日，中位数）", "场外时间（%）"]
nb.table(
    pd.DataFrame(table, index=heads).T,
    digits={heads[0]: 0, heads[1]: 1, heads[2]: 0, heads[3]: 1},
)
v_on = spells["vix"]
for c in ("pair", "five"):
    also = np.mean(
        [gates[c].iloc[a.on : a.on + a.sessions].any() for a in v_on.itertuples()]
    )
    print(f"只看曲线的 {len(v_on)} 次里，{also:.0%} 的时间段内“{nb.name(c)}”也响过")
share = 100 * gates.groupby(gates.index.year).mean()
share.index = [f"{y % 100:02d}年" for y in share.index]
nb.bars(share, "每年在场外的时间", "%", digits=0, labels=False)

# %% [markdown]
# ## 10. 自己试
# - `LOSS = 0.03` 或 `0.05`：第 6 节的挤兑次数变多还是变少。
# - `BREADTH = 3`：只要三类一起跌就算。
# - `OUT_AT = 0.70`、`BACK_AT = 0.60`：开关响得更勤还是更少。
# - `DAY = "2008-10-10"` 或 `"2018-02-08"`：换一天手算。
# - `END = "2015-12-31"`：只看到那一年为止。
