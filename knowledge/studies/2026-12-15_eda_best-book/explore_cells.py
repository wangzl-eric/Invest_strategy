# flake8: noqa: E402
"""IDEA-095: how much of the book in stocks, computed again from the study's saved daily series (G258). Training years
to 2021 only. The forecast that used exchange data is shown only when run on this machine. Nothing is written."""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2])]

# %% [markdown]
# # 账本里股票该放多少：自己动手看
#
# 问题：现有账本只把很小一部分钱放在股票上。放到一成、两成、四成，换来的收益配得上多出来的风险吗？
#
# 账本就是我们一整套持仓规则算出来的每日收益。这一页用研究存下来的那几条每日收益重新算。
# 改了参数，从那一格往下按 Shift+Enter。之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。

# %% [markdown]
# ## 1. 参数
# `END` 数据截止日（只能往早改，这项研究只读到二零二一年底）。`VOL` 画图时把每条曲线调到的年化波动。
# `DAY` 手算哪一天。`SHARP` 三天跌幅超过平常波动的几倍算急跌。

# %%
import os

import numpy as np
import pandas as pd

from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as nb
from knowledge.shared.eda import withheld

END, DAY = "2021-12-31", "2018-02-08"
VOL = 0.10
SHARP = 1.5

assert END <= "2021-12-31", "这项研究只读到二零二一年底"
PUBLIC = os.environ.get(withheld.PUBLIC_BUILD) == "1"  # 放进公开仓库的那一份
read = lambda n: pd.read_csv(
    HERE / "results" / f"{n}.csv.gz", index_col="date", parse_dates=True
).loc[
    :END
]  # noqa: E731
daily, cand = read("daily"), read("candidate")
ret = pd.concat([daily, cand["candidate"]], axis=1)
cash = ret["cash"]
names = {"SPY": "股票 SPY", "60/40": "六四组合", "recorded": "现有账本", "candidate": "候选账本"}
sizes = {f"{z}|fixed|rest|off": f"股票放 {z}%" for z in (0, 10, 20, 40)}
nb.names({**names, **sizes})
four = list(names)
print(f"数据 {ret.index[0].date()} 到 {ret.index[-1].date()}，默认把波动调到每年 {VOL:.0%} 来比")

# %% [markdown]
# ## 2. 这是什么东西
# 现有账本：股票、国债、通胀资产、信用债、商品几类基金，按风险分钱，并按趋势减仓。候选账本是研究里挑出来的一种改法。
#
# 怎么看：原始仓位下的净值，起点设成一。
# 说明什么：股票涨得最多也摔得最狠；现有账本几乎是一条缓坡，因为它很多钱闲着。

# %%
wealth = (1 + ret[four]).cumprod()
nb.lines(wealth, f"原始仓位：股票到期末是起点的 {wealth.SPY.iloc[-1]:.1f} 倍", "起点 = 1")

# %% [markdown]
# ## 3. 账本里装了什么
# 怎么看：候选账本每年平均在各类资产上放了多少本金；黑点超过一就是借了钱。
# 说明什么：股票只是其中一块，仓位随趋势进出，不是固定的。

# %%
kinds = {
    "equity": "股票",
    "rates": "国债",
    "inflation": "通胀资产",
    "credit": "信用债",
    "commodity": "商品",
}
w = read("candidate_weights")
w = w.groupby(w.index.year).mean()
w.index = [f"{y % 100:02d}年" for y in w.index]
nb.names(kinds)
nb.stack(w, f"候选账本的持仓，股票年均最少 {w.equity.min():.0%}、最多 {w.equity.max():.0%}", "占本金")
nb.names({**names, **sizes})

# %% [markdown]
# ## 4. 分布
# 怎么看：横轴是日收益偏离平常几个标准差，柱子是天数（对数刻度），黑线是正态分布应该有的天数。
# 说明什么：几条都是厚尾（超额峰度正态是零），极端的坏日子比钟形曲线多得多。

# %%
nb.histograms(ret[four], "股票和账本都是厚尾", columns=2)
month = (1 + ret[four]).groupby(ret.index.to_period("M")).prod() - 1
facts = pd.DataFrame(
    {
        "偏度": ret[four].skew(),
        "超额峰度": ret[four].kurt(),
        "最差一天（%）": 100 * ret[four].min(),
        "最差一天是": ret[four].idxmin().dt.strftime("%Y-%m-%d"),
        "最差一月（%）": 100 * month.min(),
        "最差一月是": month.idxmin().astype(str),
    }
).rename(index=names)
nb.table(facts, digits=1)

# %% [markdown]
# ## 5. 同样的波动下，什么时候一起跌
# 为了公平，把每条曲线超过现金的部分乘上一个固定倍数，让年化波动都等于 `VOL`。回撤是比之前最高点低多少。
#
# 怎么看：线越低离前高越远。
# 说明什么：二零零八年股票和六四组合掉得深得多。二零二零年三月现有账本也急跌一下，因为它放大了好几倍。账本的浅坑常常拖很久。

# %%
excess = ret.drop(columns="cash").sub(cash, axis=0)
k = VOL / (excess.std() * np.sqrt(252))
total = excess.mul(k, axis=1).add(cash, axis=0)
level = (1 + total).cumprod()
fall = 100 * (level / np.maximum(level.cummax(), 1.0) - 1)
deep = -fall[four].min()
nb.lines(
    fall[four],
    f"同样波动下最深回撤：股票 {deep.SPY:.0f}%，现有账本 {deep.recorded:.0f}%",
    "比前高低（%）",
    height=320,
)
print("各自要乘的倍数：" + "，".join(f"{names[c]} {k[c]:.1f} 倍" for c in four))

# %% [markdown]
# ## 6. 不同状态
# 事后分组：同一个月的状态配同一个月的收益。衰退和通胀数字当时要晚一些才公布。紧张月指股票当月波动最高的那一部分。
#
# 怎么看：色块是该状态下超过现金的月均收益乘十二（同样波动下）。
# 说明什么：股票怕衰退和紧张月；账本在这些月份里受的伤轻得多。这是同一个月的描述，不代表事先能躲开。

# %%
INFLATION, HOT = (2.0, 3.0), 0.80  # 通胀同比的两道线（%）；波动高过这个分位算紧张月
over = (1 + total[four]).groupby(total.index.to_period("M")).prod() - 1
over = over.sub((1 + cash).groupby(cash.index.to_period("M")).prod() - 1, axis=0)
months = over.index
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
heat = pd.DataFrame({g: 1200 * over[v].mean() for g, v in groups.items()}).T.rename(
    columns=names
)
nb.heat(heat, "各状态下超过现金的年化收益（%）")
nb.table(pd.DataFrame({"月数": {g: int(np.sum(v)) for g, v in groups.items()}}), digits=0)

# %% [markdown]
# ## 7. 这张卡的问题：股票放多少
# 夏普：超过现金的收益除以波动，每承担一份风险赚多少。卡玛：同样的收益除以最深回撤。
# 这里只换股票的大小，不加止损和趋势打分。
#
# 怎么看：往右股票越多；两组柱子都要不低于现有账本才算值得。
# 说明什么：默认参数下，一点股票不放最吃亏，放一成就和现有账本差不多；再往上加，每份风险赚得越来越少。

# %%
rows = {**sizes, "recorded": "现有账本", "60/40": "六四组合", "SPY": "股票 SPY"}
mean, sd = excess.mean(), excess.std()
score = pd.DataFrame(
    {
        "夏普": mean / sd * np.sqrt(252),
        "卡玛": k * mean * 252 / (deep_all := -fall.min() / 100),
        "最深回撤（%）": -100 * deep_all,
        "最差一月（%）": 100
        * ((1 + total).groupby(total.index.to_period("M")).prod() - 1).min(),
        "原始波动（%）": 100 * sd * np.sqrt(252),
        "原始超额年化（%）": 100 * 252 * mean,
    }
).loc[list(rows)]
score.index = list(rows.values())
nb.bars(
    score[["夏普", "卡玛"]],
    f"股票一点不放夏普 {score.夏普.iloc[0]:.2f}，放一成 {score.夏普.iloc[1]:.2f}，放四成 {score.夏普.iloc[3]:.2f}",
    "比值",
    digits=2,
)
nb.table(
    score,
    digits={"夏普": 2, "卡玛": 2, "最深回撤（%）": 1, "最差一月（%）": 1, "原始波动（%）": 1, "原始超额年化（%）": 1},
)

# %% [markdown]
# ## 8. 急跌日长什么样，手算一天
# 卡里想加的止损只在急跌日做决定：最近三天合计跌幅超过平常三天波动的 `SHARP` 倍。平常波动用这三天之前的六十三天算。
#
# 怎么看：柱子是每年有多少个急跌日。下面把 `DAY` 那天一步步算出来。
# 说明什么：急跌日成串出现，在动荡的年份多，平静的年份也不为零。

# %%
NORMAL, DAYS = 63, 3
lr = np.log1p(ret["SPY"])
normal = lr.rolling(NORMAL, min_periods=NORMAL).std().shift(DAYS)
depth = -lr.rolling(DAYS).sum() / (normal * np.sqrt(DAYS))
sharp = (depth >= SHARP)[depth.notna()]
count = sharp.groupby(sharp.index.year).sum()
nb.bars(
    count.to_frame("急跌日").set_axis([f"{y % 100:02d}年" for y in count.index]),
    f"一共 {int(sharp.sum())} 个急跌日",
    "天",
    digits=0,
)
t = ret.loc[:DAY].index[-1]
print(
    f"{t.date()} 最近 {DAYS} 天的对数收益："
    + "，".join(f"{100 * v:.2f}%" for v in lr.loc[:t].tail(DAYS))
)
print(
    f"合计 {100 * lr.loc[:t].tail(DAYS).sum():.2f}%；平常一天的波动 {100 * normal.loc[t]:.2f}%，乘以根号三是 {100 * normal.loc[t] * np.sqrt(DAYS):.2f}%"
)
print(f"相除得 {depth.loc[t]:.2f} 倍，{'超过' if depth.loc[t] >= SHARP else '没超过'} {SHARP} 倍")

# %% [markdown]
# ## 9. 波动能不能事先猜到
# 研究的另一半：股票接下来一个月有多颠，只看收盘价能猜个大概吗？三条线分别是之后一个月实际的波动（记在猜的那一天，所以它本来就走在前面）、
# 最近约三个月的标准差、只用收盘价拟合的模型。第三种用日内数据的模型只在本机运行时画。
#
# 怎么看：预测线离实际线越近越好。下表的误差分数叫 QLIKE：越小越准，猜得太低比猜得太高罚得重。
# 说明什么：没有一种能提前看到冲击；冲击来过之后模型比标准差跟得快。

# %%
v = read("spy_vol").dropna()
if v.empty:
    print("波动预测从二零一一年才开始有，这个截止日之前没有数据。")
else:
    lines = {"came": "实际", "std63": "三个月标准差", "closes": "收盘价模型"}
    if PUBLIC:
        print(f"{withheld.MARK}用交易所日内数据拟合的那一条不放进公开仓库。在本机运行这一格就能看到。")
    else:
        lines["both"] = "收盘价加日内数据"
    nb.names(lines)
    nb.lines(
        v[list(lines)].rename(columns=lines).resample("W").last(),
        "冲击总是先到，预测后跟",
        "年化波动（%）",
        height=320,
    )
    ratio = v[[c for c in lines if c != "came"]].rdiv(v["came"], axis=0) ** 2
    loss = (ratio - np.log(ratio) - 1).mean().rename(lines)
    nb.table(loss.to_frame("QLIKE 误差（越小越准）"), digits=3)

# %% [markdown]
# ## 10. 自己试
# - `VOL = 0.07`：只改画图的尺度，夏普不会变，回撤和倍数会变。
# - `END = "2007-12-31"`：没有金融危机时，股票放得多看起来怎样。
# - `SHARP = 2.0`：急跌日少掉多少。`DAY = "2020-02-27"`：手算疫情那几天。
