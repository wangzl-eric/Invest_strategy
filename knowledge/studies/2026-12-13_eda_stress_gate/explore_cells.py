# flake8: noqa: E402
"""IDEA-089: the VIX-inversion gate on four bond funds, computed again cell by cell (G258). Description only: no return
after an alarm is computed, the VIX is never shown day by day in the saved copy, nothing is written."""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2])]

# %% [markdown]
# # 恐慌指数曲线倒挂时撤出信用债基金：自己动手看
#
# 问题：市场突然怕起来、近一个月的保险比三个月的还贵时，先把信用债和抗通胀债基金换成现金，是不是来得及、又不常误报？
#
# 改了参数，从那一格往下按 Shift+Enter。之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。

# %% [markdown]
# ## 1. 参数
# `END` 数据截止日（只能往早改）。`DAY` 手算哪一天。
# `ENTRY` 连续几个收盘倒挂才离场，`EXIT` 连续几个收盘恢复正常才回来。`RATIO` 一个月与三个月的比值超过多少算倒挂。

# %%
import os

import numpy as np
import pandas as pd

from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as nb
from knowledge.shared.eda import withheld
from knowledge.shared.eda.data import check_clock, load_etf_panel, load_fred

import checks  # isort: skip

END, DAY = "2025-09-30", "2020-02-27"
ENTRY, EXIT = 2, 5
RATIO = 1.0

check_clock(END)  # 晚于探索截止日会直接报错
PUBLIC = os.environ.get(withheld.PUBLIC_BUILD) == "1"  # 放进公开仓库的那一份
FUNDS = checks.GATED
panel = load_etf_panel(FUNDS + ["SPY"], clock=END, start="2002-01-01")
cal = panel["ret"]["SPY"].dropna().index
ret = panel["ret"].reindex(cal)
fred = load_fred(["VIXCLS", "VXVCLS"], clock=END, start="2002-01-01")
curve = checks.visible(fred, cal, ["VIXCLS", "VXVCLS"])  # 每天收盘时看得到的最后一个值
start = max(ret["EMB"].first_valid_index(), curve.dropna().index[0])
ret, curve = ret.loc[start:], curve.loc[start:]
four = ret[FUNDS].mean(axis=1).rename("four")
print(f"数据 {start.date()} 到 {cal[-1].date()}")
print(f"默认：比值超过 {RATIO}，连续 {ENTRY} 天离场，连续 {EXIT} 天回来")

# %% [markdown]
# ## 2. 这是什么东西
# 四只基金：投资级公司债 `LQD`、高收益债 `HYG`、新兴市场美元债 `EMB`、抗通胀国债 `TIP`。它们欠投资者当天赎回，手里的债却不好卖。
#
# 怎么看：含分红的价格，起点设成一。另有一条是四只等权。
# 说明什么：平时走得慢而稳，偶尔一起急跌。

# %%
names = {"four": "四只等权", "LQD": "投资级公司债", "HYG": "高收益债", "EMB": "新兴市场债", "TIP": "抗通胀国债"}
nb.names({**names, "SPY": "股票 SPY"})
all5 = pd.concat([four, ret[FUNDS]], axis=1)
wealth = (1 + all5).cumprod()
nb.lines(wealth, f"四只等权到期末是起点的 {wealth.four.iloc[-1]:.2f} 倍", "起点 = 1")

# %% [markdown]
# ## 3. 分布
# 怎么看：横轴是日收益偏离平常几个标准差，柱子是天数（对数刻度），黑线是正态分布应该有的天数。
# 说明什么：信用债基金的尾巴远比钟形曲线厚，超额峰度（正态分布是零）很高：平时很安静，坏日子特别坏。

# %%
nb.histograms(ret[FUNDS], "四只基金都是厚尾", columns=2)
month = (1 + all5).groupby(all5.index.to_period("M")).prod() - 1
facts = pd.DataFrame(
    {
        "偏度": all5.skew(),
        "超额峰度": all5.kurt(),
        "最差一天（%）": 100 * all5.min(),
        "最差一天是": all5.idxmin().dt.strftime("%Y-%m-%d"),
        "最差一月（%）": 100 * month.min(),
        "最差一月是": month.idxmin().astype(str),
    }
)
nb.table(facts, digits=1)

# %% [markdown]
# ## 4. 什么时候一起跌
# 回撤就是比之前最高点低多少。
#
# 怎么看：线越低离前高越远。
# 说明什么：2008 年秋天是最深的坑，2020 年春天掉得最急，2022 年是慢慢磨下去的。

# %%
fall = 100 * (wealth / wealth.cummax() - 1)
nb.lines(fall, f"四只等权最深回撤 {fall.four.min():.0f}%", "比前高低（%）", height=320, digits=1)

# %% [markdown]
# ## 5. 不同状态
# 事后分组：同一个月的状态配同一个月的收益。衰退和通胀数字当时要晚一些才公布。紧张月指股票当月波动最高的那一部分。
#
# 怎么看：色块是该状态下月均收益乘十二；下面的表是这些月里有百分之几的交易日曲线倒挂。
# 说明什么：倒挂的日子集中在衰退月和紧张月，这时高收益债和新兴市场债在亏。这是同一个月的描述，不代表事先能躲开。

# %%
INFLATION, HOT = (2.0, 3.0), 0.80  # 通胀同比的两道线（%）；波动高过这个分位算紧张月
months = month.index
cpi = nb.fred("CPIAUCSL", end=END)
yoy = 100 * (cpi / cpi.shift(12) - 1)
yoy.index = yoy.index.to_period("M")
yoy = yoy.reindex(months).ffill()
rec = X.recession_months(X.nber_cycles(), months) == 1
vol = ret["SPY"].groupby(ret.index.to_period("M")).std()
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
up = (curve.VIXCLS / curve.VXVCLS > RATIO).groupby(curve.index.to_period("M")).mean()
info = {k: [int(np.sum(v)), 100 * up[v].mean()] for k, v in groups.items()}
nb.table(
    pd.DataFrame(info, index=["月数", "倒挂天数占比（%）"]).T, digits={"月数": 0, "倒挂天数占比（%）": 0}
)

# %% [markdown]
# ## 6. 信号长什么样
# 恐慌指数 `VIX` 是给股票买一个月保险的价格。平时它比三个月的便宜；反过来就叫倒挂，说明大家急着现在就买保护。
# 离场：连续几个收盘倒挂。回来：连续几个收盘恢复正常。
#
# 怎么看：柱子是每年有多少时间倒挂、多少时间按规则在场外。逐日的曲线只在本机运行时画。
# 说明什么：倒挂扎堆出现；有些年份几乎没有，紧张的年份占很大一块。

# %%
ratio = curve.VIXCLS / curve.VXVCLS
unit = pd.DataFrame(
    {"VIXCLS": curve.VIXCLS / RATIO, "VXVCLS": curve.VXVCLS}
)  # 比值超过 RATIO 才算倒挂
out = checks.gate_state(unit, ENTRY, EXIT)
alarms = checks.spells(out)
year = lambda i: [f"{y % 100:02d}年" for y in i]  # noqa: E731
share = pd.DataFrame(
    {
        "倒挂": (ratio > RATIO).groupby(ratio.index.year).mean(),
        "在场外": out.groupby(out.index.year).mean(),
    }
)
nb.bars(
    (100 * share).set_axis(year(share.index)),
    "每年倒挂和离场的时间占比",
    "%",
    digits=0,
    labels=False,
)
count = alarms.on.dt.year.value_counts().reindex(share.index, fill_value=0)
nb.bars(
    count.to_frame("次数").set_axis(year(count.index)),
    f"一共响过 {len(alarms)} 次",
    "次",
    digits=0,
)
if PUBLIC:
    print(f"{withheld.MARK}VIX 派生的逐日曲线不放进公开仓库（Cboe 的条款）。在本机运行这一格就能看到。")
else:
    nb.lines(ratio.to_frame("一个月 / 三个月"), "比值高过一的地方就是倒挂", "倍")

# %% [markdown]
# ## 7. 手算一天
# 取 `DAY` 当天或之前最后一个交易日。规则只看那天收盘时已经知道的值：每行印的是前一个交易日收盘的指数，不是当天的。下面几行用到恐慌指数本身，只在本机运行时打印。

# %%
t = curve.loc[:DAY].index[-1]
if PUBLIC:
    print(f"{withheld.MARK}{t.date()} 前后几天的两个指数和开关状态只在本机运行时打印。")
else:
    last = curve.loc[:t].tail(max(ENTRY, EXIT) + 1)
    for d, row in last.iterrows():
        sign = "倒挂" if ratio.loc[d] > RATIO else "正常"
        print(
            f"{d.date()}：一个月 {row.VIXCLS:.2f} / 三个月 {row.VXVCLS:.2f} = {ratio.loc[d]:.2f}，{sign}"
        )
    print(f"{t.date()} 按规则{'在场外' if out.loc[t] else '在场内'}")

# %% [markdown]
# ## 8. 响的时候已经跌了多少
# 从响铃前一个月左右的最高收盘价算到响铃那天收盘。只看响铃之前，不看之后。
#
# 怎么看：一根柱子一次响铃，横轴是第几次，越往下说明响得越晚。下面打印跌得最多的几次是哪天。
# 说明什么：默认参数下，多数时候响铃前只跌了一点；少数几次响的时候已经跌掉好几个百分点。

# %%
BACK = 21  # 往回找最高点的交易日数
level = (1 + four).cumprod()
already = pd.Series(
    {
        a.on: 100 * (level.loc[a.on] / level.loc[: a.on].iloc[-BACK - 1 : -1].max() - 1)
        for a in alarms.itertuples()
    }
).dropna()
title = f"响铃时四只等权已经跌了（中位数 {already.median():.1f}%，平均 {already.mean():.1f}%）"
order = [str(i) for i in range(1, len(already) + 1)]
nb.bars(already.to_frame("已经跌了").set_axis(order), title, "%", labels=False)
for d, v in already.nsmallest(5).items():
    print(f"{d.date()} 响铃时已经跌了 {-v:.1f}%")

# %% [markdown]
# ## 9. 这个开关响得多不多
# 只数次数和时间，不看收益。表里每一行是一种过滤：几个收盘倒挂离场、几个收盘正常回来。
#
# 怎么看：找到当前参数那一行，和相邻几行比。
# 说明什么：离场要求的天数越少，响得越勤；回场要求的天数越多，次数变少，在场外反而更久。默认这一组一年响两三次。
# 最后一行和恐慌指数到三十的那天比先后，从第一个倒挂的收盘往后找，所以 `ENTRY` 改成一时这个占比一定是百分之百。

# %%
years = (curve.index[-1] - curve.index[0]).days / 365.25
grid = {}
for k in sorted({1, 2, 3, ENTRY}):
    for m in sorted({3, 5, 10, EXIT}):
        s = checks.gate_state(unit, k, m)
        a = checks.spells(s)
        grid[f"{k} 天离场，{m} 天回来"] = [
            len(a),
            len(a) / years,
            100 * s.mean(),
            a.sessions.median(),
        ]
heads = ["次数", "每年几次", "场外时间（%）", "一次多长（中位数，天）"]
nb.table(
    pd.DataFrame(grid, index=heads).T,
    digits={heads[0]: 0, heads[1]: 1, heads[2]: 1, heads[3]: 0},
)
pos = {d: i for i, d in enumerate(curve.index)}
again = sum(
    pos[b] - pos[a] <= checks.WHIPSAW
    for a, b in zip(alarms.off[:-1], alarms.on[1:])
    if pd.notna(a)
)
print(f"当前参数：{len(alarms)} 次，回场后 {checks.WHIPSAW} 个交易日内又离场 {again} 次")
first = []
for a in alarms.itertuples():
    i = pos[a.on]
    seg = curve.VIXCLS.iloc[
        max(0, i - (ENTRY - 1)) : pos[a.off] + 1 if pd.notna(a.off) else None
    ]
    if (seg > 30).any():
        first.append(curve.index.get_loc(seg[seg > 30].index[0]) >= i)
print(f"恐慌指数到过 30 的 {len(first)} 次里，开关不晚于它的占 {np.mean(first):.0%}")

# %% [markdown]
# ## 10. 自己试
# - `ENTRY = 1` 或 `3`，`EXIT = 10`：看第 6 节和第 9 节的次数怎么变。
# - `RATIO = 1.05`：要倒挂得更明显才算。
# - `DAY = "2008-09-16"` 或 `"2018-02-06"`：在本机运行看那几天的两个指数。
# - `END = "2019-12-31"`：没有疫情之后的数据，响过几次。
