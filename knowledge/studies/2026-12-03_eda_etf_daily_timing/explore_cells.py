# flake8: noqa: E402
"""IDEA-071: the inputs of daily trend timing on the core ETFs, computed again cell by cell (G258). Description only:
no return is sorted by a signal, the VIX is never shown day by day in the saved copy, nothing is written."""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2])]

# %% [markdown]
# # 每只基金每天决定拿着还是换现金：原料长什么样
#
# 问题：价格走势有没有惯性、波动是不是扎堆，足够让我们对每只基金单独每天做决定吗？
#
# 交易所交易基金（ETF）就是能像股票一样买卖的一篮子资产。改了参数，从那一格往下按 Shift+Enter。
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。

# %% [markdown]
# ## 1. 参数
# `END` 数据截止日（只能往早改）。`TICKER` 单独细看的那只基金，`SHOW` 放在一起画的几只。`DAY` 手算哪一天。
# `SHORT`、`SLOW` 是两种回看的交易日数。`FAST` 是两条指数均线的长度：新价格权重大的那种平均。

# %%
import os

import numpy as np
import pandas as pd
import yaml

from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as nb
from knowledge.shared.eda import withheld
from knowledge.shared.eda.data import check_clock, load_etf_panel, load_fred

import checks  # isort: skip

END, DAY = "2025-09-30", "2020-02-27"
TICKER, SHOW = "SPY", ["SPY", "IEF", "GLD", "HYG"]
SHORT, SLOW = 21, 252
FAST = (16, 64)

check_clock(END)  # 晚于探索截止日会直接报错
PUBLIC = os.environ.get(withheld.PUBLIC_BUILD) == "1"  # 放进公开仓库的那一份
START = "2008-01-01"  # 研究的模型从这一年开始
listed = yaml.safe_load(
    (HERE.parents[2] / "config/universe/core_etfs.yaml").read_text()
)[
    "etfs"
]  # 研究用的名单
classes = pd.Series(
    {
        x["ticker"]: checks.asset_class(x["bucket"])
        for x in listed
        if x["role"] == "core"
    }
)
assert set(SHOW + [TICKER]) <= set(classes.index), "只能选名单里的基金"
ret = load_etf_panel(list(classes.index), start="2005-01-01", clock=END)["ret"]
price = (
    (1 + ret.fillna(0)).cumprod().where(ret.notna() | ret.shift(-1).notna())
)  # 含分红，起点为一
fred = load_fred(["VIXCLS", "VXVCLS", "DTB3"], start="2005-01-01", clock=END)
fred = fred.reindex(fred.index.union(ret.index)).ffill().reindex(ret.index)  # 先合并日期再往后带
kinds = {"equity_us_broad_style": "美股大盘与风格", "equity_us_sector_theme": "美股行业主题"}
kinds.update(
    {
        "equity_international": "海外股票",
        "rates": "国债",
        "credit": "信用债",
        "commodities": "商品",
    }
)
names = {"SPY": "美股大盘 SPY", "IEF": "中期国债 IEF", "GLD": "黄金 GLD", "HYG": "高收益债 HYG"}
label = lambda t: names.get(t, t)  # noqa: E731
nb.names({t: label(t) for t in SHOW})
print(f"{ret.shape[1]} 只基金，{ret.index[0].date()} 到 {ret.index[-1].date()}")
if "CPER" in SHOW + [TICKER]:
    print("注意：铜基金 CPER 在二零一四年十二月有一个已知的坏价格，这里没有改它。")

# %% [markdown]
# ## 2. 这是什么东西
# 怎么看：含分红的价格，从研究开始那天起算，起点设成一。
# 说明什么：股票长期向上但中间摔得深；国债和黄金走自己的路。

# %%
wealth = (1 + ret.loc[START:, SHOW]).cumprod()
nb.lines(wealth, f"{label(SHOW[0])} 到期末是起点的 {wealth[SHOW[0]].iloc[-1]:.1f} 倍", "起点 = 1")

# %% [markdown]
# ## 3. 分布
# 怎么看：横轴是日收益偏离平常几个标准差，柱子是天数（对数刻度），黑线是正态分布应该有的天数。
# 说明什么：哪一类都是厚尾（超额峰度正态是零），信用债尤其厚。

# %%
r = ret.loc[START:]
nb.histograms(r[SHOW], "单只基金的日收益都是厚尾", columns=2)
shape = pd.DataFrame(
    {"年化波动（%）": r.std() * np.sqrt(252) * 100, "超额峰度": r.kurt(), "偏度": r.skew()}
)
by = shape.groupby(classes).median().rename(index=kinds)
by.insert(0, "基金数", classes.map(kinds).value_counts())
nb.table(by, digits={"基金数": 0, "年化波动（%）": 1, "超额峰度": 1, "偏度": 2})

# %% [markdown]
# ## 4. 什么时候一起跌
# 每一类里的基金等权放在一起，看比之前最高点低多少。
#
# 怎么看：线越低离前高越远。下面打印最差的几个月里，有多少比例的基金在跌。
# 说明什么：坏月份里大多数基金一起跌，一百多只并不等于一百多个独立的机会。
# 商品类里的铜基金 CPER 有一天已知的坏价格，这里照原样放着，没有改。

# %%
group = r.T.groupby(classes).mean().T.rename(columns=kinds)
nb.names({c: c for c in kinds.values()})
level = (1 + group).cumprod()
fall = 100 * (level / level.cummax() - 1)
nb.lines(
    fall,
    f"回撤最深的一类是{fall.min().idxmin()}（{fall.min().min():.0f}%）",
    "比前高低（%）",
    height=340,
    digits=1,
)
month = (1 + r).groupby(r.index.to_period("M")).prod(min_count=1) - 1
worst = month.mean(axis=1).nsmallest(5)
for m, v in worst.items():
    down = (month.loc[m].dropna() < 0).mean()
    print(f"{m}：全体平均 {100 * v:.1f}%，{down:.0%} 的基金在跌")

# %% [markdown]
# ## 5. 不同状态
# 事后分组：同一个月的状态配同一个月的收益。衰退和通胀数字当时要晚一些才公布。紧张月指股票当月波动最高的那一部分。
#
# 怎么看：色块是该状态下每一类的月均收益乘十二。
# 说明什么：股票和商品怕衰退与紧张月，国债常常相反。这是同一个月的描述，不代表事先能躲开。

# %%
INFLATION, HOT = (2.0, 3.0), 0.80  # 通胀同比的两道线（%）；波动高过这个分位算紧张月
gm = (1 + group).groupby(group.index.to_period("M")).prod() - 1
months = gm.index
cpi = nb.fred("CPIAUCSL", end=END)
yoy = 100 * (cpi / cpi.shift(12) - 1)
yoy.index = yoy.index.to_period("M")
yoy = yoy.reindex(months).ffill()
rec = X.recession_months(X.nber_cycles(), months) == 1
vol = r["SPY"].groupby(r.index.to_period("M")).std()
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
    pd.DataFrame({g: 1200 * gm[v].mean() for g, v in groups.items()}).T,
    "各状态下的年化平均收益（%）",
)
nb.table(pd.DataFrame({"月数": {g: int(np.sum(v)) for g, v in groups.items()}}), digits=0)

# %% [markdown]
# ## 6. 信号长什么样
# 慢趋势：过去 `SLOW` 个交易日涨了算向上。快趋势：短均线在长均线上面算向上。
# 倒挂：恐慌指数 `VIX`（股票一个月保险的价格）比三个月的还贵。
#
# 怎么看：第一张是有多少基金处在向上的状态；第二张是每年倒挂的时间占比。逐日的比值只在本机运行时画。
# 说明什么：上升状态的基金占比大起大落，它们常常一起转向；倒挂是短促的一阵一阵。

# %%
diff = (
    price.ewm(span=FAST[0], adjust=False).mean()
    - price.ewm(span=FAST[1], adjust=False).mean()
)
fast = np.sign(diff).where(price.notna())
slow = np.sign(price / price.shift(SLOW) - 1)
up = pd.DataFrame({"快趋势向上": (fast > 0).sum(axis=1) / fast.notna().sum(axis=1)})
up["慢趋势向上"] = (slow > 0).sum(axis=1) / slow.notna().sum(axis=1)
nb.names({c: c for c in up})
nb.lines(100 * up.loc[START:].resample("ME").mean(), "有多少基金处在上升状态（月均）", "%", digits=0)
ratio = (fred.VIXCLS / fred.VXVCLS).loc[START:].dropna()
inv = ratio > 1
runs = inv[inv].groupby((inv != inv.shift()).cumsum()[inv]).size()
year = inv.groupby(inv.index.year).mean()
title = f"每年倒挂的时间占比；一共 {len(runs)} 段，一段的中位长度 {runs.median():.0f} 天"
nb.bars(
    (100 * year).to_frame("倒挂").set_axis([f"{y % 100:02d}年" for y in year.index]),
    title,
    "%",
    digits=0,
)
if PUBLIC:
    print(f"{withheld.MARK}VIX 派生的逐日曲线不放进公开仓库（Cboe 的条款）。在本机运行这一格就能看到。")
else:
    nb.names({"ratio": "一个月 / 三个月"})
    nb.lines(ratio.to_frame("ratio"), "比值高过一就是倒挂", "倍")

# %% [markdown]
# ## 7. 手算一天
# 取 `DAY` 当天或之前最后一个交易日，对 `TICKER` 把两个趋势和近期波动一步步算出来。只用那天收盘为止的价格。
#
# 怎么看：最后一行是两个趋势各自的读数。
# 说明什么：快趋势先转向，慢趋势要等很久，两个读数可以打架。

# %%
p = price[TICKER].loc[:DAY].dropna()
t = p.index[-1]
short_ma, long_ma = (p.ewm(span=n, adjust=False).mean().iloc[-1] for n in FAST)
past = p.iloc[-1] / p.iloc[-1 - SLOW] - 1
vol21 = ret[TICKER].loc[:t].tail(21).std() * np.sqrt(252)
print(f"{label(TICKER)}，{t.date()}")
print(
    f"短均线 {short_ma:.3f} - 长均线 {long_ma:.3f} = {short_ma - long_ma:+.3f}，快趋势{'向上' if short_ma > long_ma else '向下'}"
)
print(f"过去 {SLOW} 个交易日涨跌 {100 * past:+.1f}%，慢趋势{'向上' if past > 0 else '向下'}")
print(f"最近一个月的年化波动 {100 * vol21:.1f}%")

# %% [markdown]
# ## 8. 研究里的三条检查，从原始价格重算
# 两种趋势同向的天数占比；每只基金一年转向几次（每转一次就要花一次手续费）；这个月波动大的，下个月是不是还大
# （秩相关：只比大小顺序的相关系数）。
#
# 怎么看：第一张一根柱子是一年；下面是中位数。
# 说明什么：默认参数下两种趋势多数时间同向，波动明显扎堆；慢趋势转向并不比快趋势少。

# %%
short = np.sign(price / price.shift(SHORT) - 1)
both = short.notna() & slow.notna()
agree = (short == slow).where(both).loc[START:]
share = agree.stack().mean()
by_year = agree.stack().groupby(level=0).mean().groupby(lambda d: d.year).mean()
nb.names({"同向": "同向"})
title = f"两种趋势同向的天数占 {share:.1%}"
nb.bars(
    (100 * by_year).to_frame("同向").set_axis([f"{y % 100:02d}年" for y in by_year.index]),
    title,
    "%",
    digits=0,
)
for text, sign in (("快趋势", fast), ("慢趋势", slow)):
    s = sign.loc[START:]
    flips = (s != s.shift()).where(s.notna() & s.shift().notna()).sum()
    years = s.notna().sum() / 252
    print(f"{text}每年转向次数（中位数）{(flips / years).where(years >= 1).median():.1f}")
rv = (
    (ret.rolling(21, min_periods=15).std() * np.sqrt(252))
    .loc[START:]
    .resample("ME")
    .last()
)
rho = pd.Series(
    {
        c: rv[c].corr(rv[c].shift(-1), method="spearman")
        for c in rv
        if rv[c].count() > 24
    }
)
print(f"本月波动和下月波动的秩相关（中位数）{rho.median():.3f}")
cash = (fred.DTB3 / 100 / 252).ffill()
ex = np.log1p(ret.sub(cash, axis=0).loc[START : min(END, "2021-12-31")])
wins = ex.rolling(10, min_periods=10).sum()
rise = (wins > 0).where(wins.notna()).mean()
print(f"任意连续两周跑赢现金的比例（不分任何信号，中位数）{rise.median():.3f}")

# %% [markdown]
# ## 9. 自己试
# - `TICKER = "TLT"`，`DAY = "2022-03-31"`：长债下跌途中两个趋势怎么说。
# - `SHORT, SLOW = 63, 252` 或 `FAST = (8, 32)`：同向占比和转向次数怎么变。
# - `SHOW = ["IWM", "EEM", "TLT", "USO"]`：换几只看厚尾和走势。
# - `END = "2019-12-31"`：没有疫情和加息那几年。
