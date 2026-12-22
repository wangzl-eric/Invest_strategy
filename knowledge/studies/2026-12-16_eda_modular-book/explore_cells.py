# flake8: noqa: E402
"""The exploration of the base book's six modules, in cells (G257, 2026-12-22, research lead).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-16_eda_modular-book`` puts these cells at the top of
``eda.ipynb`` and runs them. Description only: same-day and same-month facts of the training years (to 2021-12-31), no
counted look, nothing written. Every number in the text stands in an output of its section (``eda notebook`` checks it).
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 底仓的六个模块：数据探索（IDEA-096）
#
# 这一本可以动手：每一格都在现算。改了参数，按 Shift+Enter 重算这一格；想全部重来，点菜单 Run → Run All Cells，几秒钟就好。
#
# **先看六条**
#
# 1. **旧底仓怕的不是股灾，是债券也跟着跌的日子。** 股市最差的 5% 交易日里，它平均一天只亏 0.04%。它自己最差的 1% 交易日里，国债有 79% 的日子在跌，通胀国债和信用债都是 92%（第 7 节）。
# 2. **信用债的尾巴最肥，按波动率调仓位也压不住。** 日收益的超额峰度（衡量肥尾的数，正态分布是 0），信用债 38.0，股票 13.8。按前 63 天的波动率调匀以后，股票降到 3.7，信用债还有 23.9：它是从平静里直接跳下去的（第 4 节）。
# 3. **六个模块没有看上去那么分散。** 六个一起跌的日子有 198 天，如果互不相干，只该有 42 天。2018 年六个全年都亏（第 6 节）。
# 4. **衰退里撑住的是国债；压力切换的收益大半来自 2008 年。** 衰退月份国债一年赚 20.9%，股票、信用债、商品都亏。压力切换十五年合计赚 53.1%，其中 43.1% 来自 2008 年（第 9、13 节）。
# 5. **高通胀的月份股票模块亏钱，但这主要是 2008 年。** 通胀高于 3% 的月份，股票模块一年亏 7.3%；去掉 2008 年以后只亏 0.4%（第 10 节）。
# 6. **“股票跌、国债涨”不是定律，九十年代是反过来的。** 1994 到 1999 年，81% 的日子里，股票和国债过去一年的相关是正的，也就是一起涨、一起跌；2006 年 8 月以后只有 4%。底仓这十五年没有考过这一关（第 14 节）。
#
# **数据**：六个模块每天的收益是 2026-12-16 存下来的（`2026-12-16_eda_signal-decomposition/results/daily.csv.gz`）；通胀、利率、信用利差和 1993 年以来的 SPY 从本机数据湖现读。文字里的数字是 2026-12-22 算的。
#
# **范围**：2006-08 到 2021-12，也就是训练期。2022 年以后留给最后的检验，这里不看，所以 2022 年股债一起跌不在里面。全篇只描述当天和当月发生了什么，不拿今天的状态去预测明天的收益，不记账。

# %% [markdown]
# ## 1. 可以改的参数
#
# 改完这一格，从这里往下重跑。比如把 `START` 改成 `"2010-01-01"`，看没有 2008 年会怎样；把 `TAIL` 改成 `0.01`，只看最极端的日子。改了参数以后，下面的图和表会变，文字说的仍是默认参数下的结果。

# %%
import math

import numpy as np
import pandas as pd

from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

START, END = "2006-08-01", "2021-12-31"  # 看哪一段时间
TAIL = 0.05  # “最差的日子”取最差的百分之几
WINDOW = 63  # 滚动波动率看过去多少个交易日（63 天约一个季度）
TARGET = 10.0  # 比较尾部时，每一列先放大或缩小到一年多少 % 的波动

# %% [markdown]
# ## 2. 六个模块是什么
#
# 底仓不靠预测，靠长期持有几种有补偿的风险。每个模块拿几只 ETF，波动大的少拿、波动小的多拿（按过去 63 天波动率的倒数分权重），整段时间再乘同一个倍数，让一年的波动等于 10%，这样不同模块可以直接比。下面所有收益都已经减掉现金利率。

# %%
FILE = "knowledge/studies/2026-12-16_eda_signal-decomposition/results/daily.csv.gz"
daily = pd.read_csv(ROOT / FILE, index_col=0, parse_dates=True).loc[START:END]
daily = daily * 100  # 每天的收益，单位 %

PREMIA = ["EQ", "TERM", "TIPS", "CREDIT", "COMMOD", "GOLD"]
RULES = ["TREND", "STRESS", "DD"]
BOOKS = ["recorded", "candidate"]
E.names(
    {
        "EQ": "股票",
        "TERM": "国债",
        "TIPS": "通胀国债",
        "CREDIT": "信用债",
        "COMMOD": "商品",
        "GOLD": "贵金属",
        "TREND": "趋势减仓",
        "STRESS": "压力切换",
        "DD": "回撤规则",
        "VOLT": "波动率择时",
        "recorded": "M-010 旧底仓",
        "candidate": "M-030 候选底仓",
        "SPY": "标普 500（SPY）",
        "60/40": "M-001 股债 60/40",
        "其余": "其余",
    },
    colors={"recorded": E.INK, "candidate": E.GREY},
)
who = {
    "EQ": ["M-040", "SPY IWM EFA EEM EWJ", "经济变差时一起跌的风险"],
    "TERM": ["M-041", "SHY IEF TLT", "利率上升的风险"],
    "TIPS": ["M-042", "TIP", "实际利率上升的风险"],
    "CREDIT": ["M-043", "LQD HYG EMB", "企业违约、想卖卖不掉的风险"],
    "COMMOD": ["M-044", "USO CPER DBA GSG", "替生产商扛价格下跌的风险"],
    "GOLD": ["M-045", "GLD SLV", "没有利息，补偿最不确定；当保险拿"],
    "TREND": ["M-046", "对 18 只 ETF 都用", "趋势转弱就减仓"],
    "STRESS": ["M-047", "信用债换成国债", "VIX 期限结构深度倒挂时才动"],
    "DD": ["M-049", "整个组合", "从高点跌 10% 减半，跌 20% 清仓"],
    "recorded": ["M-010", "六个模块 + 趋势减仓 + 回撤规则", "正式记录里的旧底仓"],
    "candidate": ["M-030", "再加压力切换，股票约占 10%", "2022 年以后没通过，已否决"],
}
E.table(pd.DataFrame(who, index=["编号", "拿什么", "扛什么风险，或做什么"]).T)
print(f"{len(daily):,} 个交易日，{daily.index[0].date()} 到 {daily.index[-1].date()}")

# %% [markdown]
# ## 3. 每天的收益长什么样
#
# **怎么看**：每张小图是一个模块。横轴是当天收益等于几个标准差，纵轴是天数，用对数刻度，每往上一格多十倍。黑线是正态分布应该有的天数，柱子伸到黑线外面的部分就是肥尾。

# %%
r = daily[PREMIA + BOOKS]
z = (r - r.mean()) / r.std()
shape = pd.DataFrame(
    {
        "平均（%/年）": r.mean() * 252,
        "波动（%/年）": r.std() * 252**0.5,
        "偏度": r.skew(),
        "超额峰度": r.kurt(),
        "跌超 4 个标准差（天）": (z < -4).sum(),
        "涨超 4 个标准差（天）": (z > 4).sum(),
        "最差一天（%）": r.min(),
        "是哪天": r.idxmin().dt.strftime("%Y-%m-%d"),
    }
)
E.table(shape, digits={"偏度": 2, "最差一天（%）": 2})
normal = len(r) * math.erfc(4 / 2**0.5)
print(f"如果是正态分布，{len(r):,} 天里超过 4 个标准差的只该有 {normal:.2f} 天")
E.histograms(r, "每天收益的分布，和正态分布比")

# %% [markdown]
# **说明什么**：八条全都有肥尾。正态分布下 15 年里超过 4 个标准差的日子只该有 0.25 天，信用债有 18 天跌、19 天涨。超额峰度是衡量肥尾的数，正态分布是 0；信用债是 38.0，股票 13.8，国债 6.2。偏度看哪一边的尾巴更长，负的就是最大的几次跌比最大的几次涨更狠：信用债 -1.10 最偏，国债是正的 0.28，方向相反。

# %% [markdown]
# ## 4. 肥尾从哪里来：是危机，还是平静里突然跳
#
# 肥尾有两种来历。一种是波动率自己在变：危机里天天都大，平时天天都小，混在一起就成了肥尾，按波动率调仓位能压住。另一种是平静里突然一跳，调仓位来不及。
#
# **怎么看**：深色柱是全部日子的超额峰度，中间的柱去掉两次危机，浅色柱把每天的收益除以前 63 天的波动率（前一天收盘就知道）。浅色柱还高，说明是突然跳。

# %%
crisis = pd.Series(False, index=r.index)
crisis["2008-09-01":"2009-03-31"] = True
crisis["2020-02-20":"2020-04-30"] = True
known = r.rolling(WINDOW).std().shift(1)  # 前一天收盘时已经知道的波动率
even = (r / known).dropna()
fat = pd.DataFrame(
    {
        "全部日子": r.kurt(),
        "去掉两次危机": r[~crisis].kurt(),
        "按波动率调匀以后": even.kurt(),
    }
)
E.bars(fat, "超额峰度（正态分布是 0）")
print(f"两次危机一共 {int(crisis.sum())} 天")
worst = even["CREDIT"].nsmallest(8)
jumps = pd.DataFrame(
    {
        "等于平时的几倍": worst,
        "当天收益（%）": r.loc[worst.index, "CREDIT"],
        "之前的波动率（%/年）": known.loc[worst.index, "CREDIT"] * 252**0.5,
        "当天 SPY（%）": daily.loc[worst.index, "SPY"],
    }
)
jumps.index = jumps.index.strftime("%Y-%m-%d")
E.table(jumps, digits=2, caption="信用债跳得最狠的八天（“平时”是前 63 天的日波动率）")

# %% [markdown]
# **说明什么**：股票的肥尾大半来自波动率在变，调匀以后从 13.8 降到 3.7。信用债不一样，调匀以后还有 23.9。2020-03-09 那天它跌了 6.54%，而前一个季度的波动率一年只有 5.70%，这一跳等于平时一天的 18.22 倍。一种解释是流动性：平时风平浪静，是因为想卖的人还没来；大家一起要卖的时候没有足够的买家，价格一步到位。所以给信用债定仓位，不能只看它最近的波动率。

# %% [markdown]
# ## 5. 同样的波动，谁的坏日子更坏
#
# **怎么看**：把每一条都放大或缩小到一年 10% 的波动，再看最差的 1% 和 5% 的日子。“门槛”是说，只有这么多的日子亏得比它多；“以外平均亏”是越过门槛以后平均亏多少。两列差得越远，尾巴越长。

# %%
same = r / (r.std() * 252**0.5) * TARGET
tail = pd.DataFrame(
    {
        "1% 的门槛（%）": -same.quantile(0.01),
        "1% 以外平均亏（%）": -same[same <= same.quantile(0.01)].mean(),
        "5% 的门槛（%）": -same.quantile(0.05),
        "5% 以外平均亏（%）": -same[same <= same.quantile(0.05)].mean(),
    }
)
bell = TARGET / 252**0.5  # 正态分布下的同一组数，用来对照
tail.loc["正态分布"] = [2.326 * bell, 2.665 * bell, 1.645 * bell, 2.063 * bell]
E.table(tail, digits=2)

# %% [markdown]
# **说明什么**：1% 的门槛，信用债 1.83%，和股票的 1.91% 差不多；越过门槛以后，信用债平均亏 3.27%，股票 2.80%，正态分布只有 1.68%。只看门槛（也叫 VaR）会觉得信用债不比股票危险，看越过以后亏多少，它是六个里最重的。再看 5% 的门槛，信用债 0.68%，六个里最低：平时最安稳的，出事时最重。

# %% [markdown]
# ## 6. 一起跌的时候，还分不分散
#
# **怎么看**：左边是所有日子的相关系数，右边只看股市最差的 5% 的日子。蓝色是同涨同跌，红色是反着走。

# %%
bad = daily["SPY"] <= daily["SPY"].quantile(TAIL)
calm_corr, bad_corr = r[PREMIA].corr(), r.loc[bad, PREMIA].corr()
E.heat(
    [(f"所有日子（{len(r):,} 天）", calm_corr), (f"股市最差的日子（{int(bad.sum())} 天）", bad_corr)],
    "六个模块两两之间的相关系数",
    digits=2,
    limit=1,
)
pair = np.triu_indices(len(PREMIA), 1)
print(
    f"十五对的平均：所有日子 {calm_corr.to_numpy()[pair].mean():.2f}，股市最差的日子 {bad_corr.to_numpy()[pair].mean():.2f}"
)

down = r[PREMIA] < 0
alone = np.array([1.0])  # 如果六个模块互不相干，同一天有 0、1、…、6 个在跌的概率
for p in down.mean():
    alone = np.convolve(alone, [1 - p, p])
count = pd.DataFrame(
    {
        "实际": down.sum(axis=1).value_counts().reindex(range(7), fill_value=0),
        "如果互不相干": alone * len(r),
    }
)
count.index = [f"{k} 个" for k in count.index]
E.bars(count, "同一天有几个模块在跌", unit="天数", digits=0)

month = ((1 + daily / 100).groupby(daily.index.to_period("M")).prod() - 1) * 100
year = ((1 + daily / 100).groupby(daily.index.year).prod() - 1) * 100
E.heat(
    year.loc[2007:, PREMIA + BOOKS + ["SPY"]].T,
    "每一年的收益（%，已减现金）",
    digits=0,
    limit=30,
)
two = year.loc[year.index.isin([2008, 2018]), PREMIA + BOOKS + ["SPY", "cash"]].T
E.table(
    two.rename(index={"cash": "现金（没有减）"}).add_suffix(" 年"), caption="2008 年和 2018 年（%）"
)

# %% [markdown]
# **说明什么**：股票和国债在股市最差的日子里仍然反着走（-0.29），可是股票和信用债、股票和商品的相关从 0.49 升到 0.53 和 0.56。六个模块看着是六件事，里面有一条共同的线：六个一起跌的日子有 198 天，互不相干的话只该有 42 天；一起涨的日子有 315 天。最能说明问题的是 2018 年：美联储加息四次，现金一年给 1.9%，六个模块减掉现金以后全年都亏，拿什么都不如拿现金。

# %% [markdown]
# ## 7. 两个底仓最差的日子，是谁亏的
#
# **怎么看**：每根柱是旧底仓最差的一天，不同颜色是每个模块当天贡献了多少，黑色菱形是合计。

# %%
part = daily[[f"recorded|{c}" for c in PREMIA + ["TREND"]]].copy()
part.columns = PREMIA + ["TREND"]
part["其余"] = daily["recorded"] - part.sum(axis=1)  # 波动率和回撤规则，加上对不上的零头
day8 = daily["recorded"].nsmallest(8).index
E.stack(part.loc[day8], "旧底仓最差的八天，每个模块贡献多少", unit="%", digits=2)
look = daily.loc[day8, ["recorded", "SPY"] + PREMIA]
look.index = look.index.strftime("%Y-%m-%d")
E.table(look, digits=2, caption="同样这八天，每个模块自己涨跌多少（%）")

groups = {
    "股市最差的 5%": bad,
    "旧底仓最差的 1%": daily["recorded"] <= daily["recorded"].quantile(0.01),
    "候选底仓最差的 1%": daily["candidate"] <= daily["candidate"].quantile(0.01),
}
groups = {f"{k}（{int(g.sum())} 天）": g for k, g in groups.items()}
share = pd.DataFrame(
    {k: (daily.loc[g, PREMIA + ["SPY"]] < 0).mean() * 100 for k, g in groups.items()}
)
E.bars(share, "这些坏日子里，有百分之几的日子它在跌", unit="%", digits=0)
size = pd.DataFrame(
    {
        k: daily.loc[g, PREMIA + RULES + BOOKS + ["SPY"]].mean()
        for k, g in groups.items()
    }
)
E.table(size, digits=2, caption="这些坏日子里，平均一天涨跌多少（%）")

# %% [markdown]
# **说明什么**：股市最差的 195 天里，标普平均跌 3.13%，旧底仓只亏 0.04%，因为国债平均涨 0.83%。旧底仓自己最差的日子是另一种：2020-03-17 标普涨了 5.33%，它却亏 1.47%；那一周多大家抢现金，通胀国债天天跌，国债和信用债多数日子也跌。它最差的 1% 的日子里，标普只有 56% 在跌，通胀国债和信用债有 92% 在跌。候选底仓的股票多，最差的日子更像股灾，87% 的日子标普在跌。
#
# 所以想让旧底仓的尾巴更轻，加买股票保险用处不大，要管的是债券一起被卖的日子。

# %% [markdown]
# ## 8. 回撤有多深、多久才回来
#
# **怎么看**：每张小图是从之前的最高点跌了多少，0 表示正在新高。灰色竖条是美国经济衰退（NBER 认定）。

# %%
wealth = (1 + r / 100).cumprod()
E.panels((wealth / wealth.cummax() - 1) * 100, "从之前的最高点跌了多少", unit="%", columns=4)
deep = pd.DataFrame({c: X.drawdown_table(r[c] / 100, 1).iloc[0] for c in r}).T
E.table(
    pd.DataFrame(
        {
            "平均（%/年）": r.mean() * 252,
            "最深（%）": deep["depth"].astype(float) * 100,
            "从哪天": deep["peak"],
            "跌到哪天": deep["trough"],
            "哪天回来": deep["recovery"].map(
                lambda d: "还没有" if pd.isna(d) else str(d)[:10]
            ),
            "跌了多少个交易日": deep["periods_to_trough"].astype(int),
        }
    )
)

# %% [markdown]
# **说明什么**：六个模块波动一样大，回撤差很远。商品从 2008 年跌到 2020 年，最深 -57.6%，到 2021 年底也没回来；它平均一年还亏 2.0%，所以这不是尾巴，是长期没有补偿。信用债 -36.4%，跌得快，回来也快，一年四个月以后就到了新高。国债最深 -17.6%，出在 2016 年到 2018 年加息的时候。旧底仓最深 -7.3%，是 2020 年 3 月的八个交易日里跌出来的。

# %% [markdown]
# ## 9. 和经济周期的关系
#
# **怎么看**：深色柱是衰退月份的平均收益（换算成一年），中间的柱是其他月份。衰退从 NBER 认定的高点之后一个月算起，到低点那个月为止。

# %%
cycles = X.nber_cycles()
slump = X.recession_months(cycles, month.index) == 1
every = PREMIA + ["TREND", "STRESS"] + BOOKS + ["SPY"]
cycle = pd.DataFrame(
    {
        "衰退月份": month.loc[slump, every].mean() * 12,
        "其他月份": month.loc[~slump, every].mean() * 12,
    }
)
E.bars(cycle, "衰退月份和其他月份，平均一年赚多少", unit="%/年", height=400)
print(f"{len(month)} 个月里有 {int(slump.sum())} 个月是衰退")

rows = {}
for _, c in cycles[cycles["trough"] >= month.index[0]].iterrows():
    months = month.loc[c["peak"] + 1 : c["trough"], every]
    told = daily.loc[c["peak"].to_timestamp(how="end") : c["peak_announced"], "SPY"]
    rows[f"{c['peak']} 之后"] = {
        **(((1 + months / 100).prod() - 1) * 100).to_dict(),
        "几个月": len(months),
        "NBER 宣布": c["peak_announced"].strftime("%Y-%m-%d"),
        "宣布时 SPY 已经（%）": ((1 + told / 100).prod() - 1) * 100,
    }
E.table(pd.DataFrame(rows), caption="两次衰退，各自累计（%）")

# %% [markdown]
# **说明什么**：衰退月份里国债一年赚 20.9%，股票亏 10.3%，商品亏 18.9%，信用债亏 3.9%；旧底仓差不多打平（0.2%），标普亏 24.2%。这正是把几种风险放在一起的理由。
#
# 两件事要小心。一是只有两次衰退、20 个月，2007 年底开始的那次占了 18 个月，换一次衰退结果可能不同。二是 NBER 宣布得很晚：2007 年 12 月见顶，到 2008-12-01 才宣布，到那天收盘标普已经跌了 44.1%；2020 年那次 6 月才宣布，衰退 4 月就结束了。所以 NBER 的日期能用来回头看，不能用来做交易。

# %% [markdown]
# ## 10. 和通胀的关系
#
# **怎么看**：把月份按 CPI 同比分成三档，看每个模块平均一年赚多少。上图是全部月份，下图去掉 2008 年。

# %%
cpi = E.fred("CPIAUCSL")
cpi.index = cpi.index.to_period("M")
yoy = ((cpi / cpi.shift(12) - 1) * 100).reindex(month.index)
level = pd.cut(yoy, [-99, 2, 3, 99], labels=["通胀低于 2%", "2% 到 3%", "高于 3%"])
not2008 = month.index.year != 2008
shown = PREMIA + BOOKS + ["SPY"]
whole = month[shown].groupby(level, observed=True).mean().T * 12
part2008 = (
    month.loc[not2008, shown].groupby(level[not2008], observed=True).mean().T * 12
)
E.bars(whole, "全部月份：不同通胀下，平均一年赚多少", unit="%/年", height=380)
E.bars(part2008, "去掉 2008 年：不同通胀下，平均一年赚多少", unit="%/年", height=380)
months_in = pd.DataFrame(
    {
        "全部": level.value_counts(sort=False),
        "去掉 2008 年": level[not2008].value_counts(sort=False),
    }
)
E.table(months_in, caption="每一档有几个月")
high = yoy[yoy > 3]
print(
    "高于 3% 的年份和月数：",
    {int(y): int(n) for y, n in high.groupby(high.index.year).size().items()},
)
fed = E.fred("DFF")
fed = fed.groupby(fed.index.to_period("M")).mean().diff()  # 联邦基金利率，每月平均比上个月高多少
print(f"这 {len(high)} 个月里，联邦基金利率的月平均最多只升过 {fed[high.index].max():.2f} 个百分点")

# %% [markdown]
# **说明什么**：只看上图，好像通胀高的时候股票和信用债亏、国债赚。看下图就知道，这主要是 2008 年：33 个高通胀的月份里有 10 个在 2008 年。去掉它以后，股票模块从 -7.3% 变成 -0.4%，信用债从 -4.8% 变成 9.1%。所以这十五年说不清高通胀对底仓好不好。
#
# 更要紧的是没有出现过的情况：这 33 个月里，联邦基金利率的月平均最多只升过 0.02 个百分点，也就是说，美联储一次也没有加息。通胀高、同时又在加息，股票和债券可能一起跌，这段数据里没有这样的月份。

# %% [markdown]
# ## 11. 每个模块到底在赚什么钱：回归
#
# 把每个模块每月的收益，同时对四样东西做回归：标普当月涨跌、10 年国债收益率的变化、信用利差（Baa 企业债减 10 年国债）的变化、CPI 当月涨幅。
#
# **怎么看**：每个格子是“这个因子动一个标准差，模块当月跟着动百分之几”，蓝色是同向，红色是反向。最右边的表里，R² 是四个因子一共能解释多少；没解释的部分才是这个模块自己的东西。

# %%
ten, baa = E.monthly(E.fred("DGS10")), E.monthly(E.fred("BAA10Y"))
factor = pd.DataFrame(
    {
        "标普涨跌": month["SPY"],
        "10 年收益率变化": ten.diff(),
        "信用利差变化": baa.diff(),
        "CPI 月涨幅": (cpi / cpi.shift(1) - 1) * 100,
    }
).loc[month.index[0] : month.index[-1]]
fits = {
    c: X.ols_nw(month[c], factor, lags=3) for c in PREMIA + ["TREND", "STRESS"] + BOOKS
}
beta = pd.DataFrame({c: f["coef"] for c, f in fits.items()}).T[factor.columns]
tstat = pd.DataFrame({c: f["t"] for c, f in fits.items()}).T[factor.columns]
E.heat(beta * factor.std(), "因子动一个标准差，模块当月动多少（%）", digits=2)
E.table(
    beta.add_suffix("：系数")
    .join(tstat.add_suffix("：t"))
    .assign(**{"R²": {c: f["r2"] for c, f in fits.items()}}),
    digits=2,
    caption="系数的单位：标普 1%；收益率、利差 1 个百分点；CPI 1%。t 的绝对值大于 2 才算看得清",
)
E.table(
    pd.DataFrame({"一个标准差": factor.std(), "和标普涨跌的相关": factor.corr()["标普涨跌"]}),
    digits=2,
    caption="四个因子自己",
)
print("数据：穆迪 Baa 收益率，经 FRED（圣路易斯联储）；版权归穆迪")

# %% [markdown]
# **说明什么**：
#
# - **股票和国债各是一件事。** R² 都是 0.89：股票模块只跟标普走，国债模块只跟利率走。10 年期收益率升一个标准差（0.24 个百分点），国债模块当月亏 2.43%。
# - **信用债是三件事拼起来的**：利率（-2.15）、信用利差（-2.09）、股票（1.38）。它既不能当债看，也不能当股票看。
# - **通胀国债不只是利率**：还有通胀（0.53）和信用利差（-0.84）。信用利差拉大的月份它也跌，和第 7 节看到的一样，大家抢现金时它也被卖。
# - **商品一半像股票（1.02），一半跟通胀（0.99）。**
# - **贵金属最独立**：四个因子只解释了 0.15。
# - **旧底仓主要担利率的风险（-0.40），候选底仓主要担股票的风险（0.98）。**
#
# 信用利差和股票本来就一起动（相关 -0.62），所以这两样各占多少，别看得太细。这里也不说谁引起谁，只说同一个月里谁跟谁一起动。

# %% [markdown]
# ## 12. 波动会扎堆
#
# **怎么看**：每张小图是过去 63 天的波动率，换算成一年。如果波动率一直不变，它就是一条平线。

# %%
E.panels(
    (r.rolling(WINDOW).std() * 252**0.5).dropna(),
    f"过去 {WINDOW} 天的波动率",
    unit="%/年",
    columns=4,
)
swing = (r.rolling(WINDOW).std() * 252**0.5).dropna()
E.table(
    pd.DataFrame(
        {
            "最高（%/年）": swing.max(),
            "最高在": swing.idxmax().dt.strftime("%Y-%m-%d"),
            "最低（%/年）": swing.min(),
            "最低在": swing.idxmin().dt.strftime("%Y-%m-%d"),
        }
    )
)
cluster = X.acf_table(r, (1, 5, 21), squared=True)
cluster.columns = ["隔 1 天", "隔 5 天", "隔 21 天", "纯随机时的上限"]
E.table(cluster, digits=2, caption="波动的记忆：当天波动的大小（收益的平方），和几天以后的相关")

# %% [markdown]
# **说明什么**：每个模块平均都是 10%，可是这个平均是把很吵的日子和很静的日子混在一起。股票模块 2008 年 12 月是一年 39.0%，2017 年 11 月只有 2.5%。
#
# 波动会扎堆：今天波动大，明天和下一周多半还大。旧底仓隔 1 天的相关是 0.47，隔 5 天 0.31，隔 21 天只剩 0.01；股票隔 21 天还有 0.23。“按最近的波动率调仓位”的道理就在这里。它说的是波动的大小，不是涨跌的方向；而且像第 4 节里信用债那样从平静里一跳，它管不了。

# %% [markdown]
# ## 13. 三条规则在坏日子里做了什么
#
# **怎么看**：每一列是一年里这条规则加了多少、减了多少。蓝色是加，红色是减。

# %%
added = daily[RULES].groupby(daily.index.year).sum()
E.heat(added.T, "每条规则每年加减多少（%，按 10% 波动的模块算）", digits=1, limit=20)
use = pd.DataFrame(
    {
        "全部加起来（%）": daily[RULES].sum(),
        "其中 2008 年（%）": daily.loc[daily.index.year == 2008, RULES].sum(),
        "动过的天数": (daily[RULES].abs() > 1e-9).sum(),
        "股市最差的日子，平均一天（%）": daily.loc[bad, RULES].mean(),
        "其他日子，平均一天（%）": daily.loc[~bad, RULES].mean(),
    }
)
E.table(use, digits=2)

# %% [markdown]
# **说明什么**：
#
# - **趋势减仓像一份保险。** 股市最差的日子，它平均一天多赚 0.37%；其他日子，平均一天付 0.03%。十五年里付的比赚的多，合计 -36.5%，十六个年份里有十一个是负的。
# - **压力切换靠一次大赚。** 合计 53.1%，2008 年一年 43.1%；十五年里只动过 294 天。如果历史里没有 2008 年，它值不值得留要重新问。
# - **回撤规则动过三年，每年都亏**：2008 年 -3.4%，2009 年 -1.1%，2020 年 -8.6%。它跌完以后才减仓，反弹时仓位不在。它的用处是让回撤浅一点，这张表看不到那一面。

# %% [markdown]
# ## 14. 股票和国债的对冲，九十年代是反过来的
#
# 底仓能扛住股灾，靠的是股票跌的时候国债涨。这件事不是定律。训练期从 2006 年开始，所以这里往回看到 1993 年，用 SPY 的日收益和 10 年国债收益率的变化（取反，收益率下降等于国债涨）。
#
# **怎么看**：线是过去一年的相关系数。在 0 以下，国债能对冲股票；在 0 以上，两个一起涨、一起跌。

# %%
spy = E.etf_returns(["SPY"], end=END)["SPY"]
bond = -E.fred("DGS10", end=END).diff()
both = pd.concat({"股票": spy, "国债": bond}, axis=1, join="inner").dropna()
link = both["股票"].rolling(252).corr(both["国债"]).dropna()
E.lines(link.to_frame("过去一年的相关系数"), "股票和国债：过去一年的相关系数")
spans = {
    "1994 到 1999 年": ("1994", "1999"),
    "2000 年到 2006 年 7 月": ("2000", "2006-07"),
    "2006 年 8 月到 2021 年": ("2006-08", "2021"),
}
E.table(
    pd.DataFrame(
        {
            k: {
                "平均": link[a:b].mean(),
                "最高": link[a:b].max(),
                "最低": link[a:b].min(),
                "在 0 以上的日子（%）": (link[a:b] > 0).mean() * 100,
            }
            for k, (a, b) in spans.items()
        }
    ).T,
    digits={"平均": 2, "最高": 2, "最低": 2, "在 0 以上的日子（%）": 0},
)

# %% [markdown]
# **说明什么**：1994 到 1999 年，过去一年的相关平均是 0.34，81% 的日子在 0 以上；2006 年 8 月以后平均 -0.37，只有 4% 的日子在 0 以上。常见的解释是看市场在怕什么：怕通胀和加息，股票和国债一起跌；怕经济变差，股票跌、国债涨。底仓的训练期几乎全是后一种。
#
# 第 7 节那种债券也跟着跌的坏日子，在训练期里只有零星几天；换成九十年代那样的环境，可能会多得多。这十五年的回测回答不了底仓到时候会怎样。

# %% [markdown]
# ## 15. 自己试一试
#
# 改 `DAY` 看任何一天：左边一列是每个模块自己涨跌多少，右边两列是它给两个底仓各贡献多少。还可以试：
#
# - 第 1 节把 `TAIL` 改成 `0.01`，看最极端的日子里六个模块还分不分散；
# - 第 1 节把 `START` 改成 `"2010-01-01"`，看哪几条结论离不开 2008 年；
# - 第 14 节把 `"SPY"` 换成 `"IWM"`（小盘股）或 `"EEM"`（新兴市场），看股债对冲是不是一样。

# %%
DAY = "2020-03-18"  # 不是交易日就用最近的一个交易日

day = daily.index[daily.index.get_indexer([pd.Timestamp(DAY)], method="nearest")[0]]
one = daily.loc[day]
pieces = PREMIA + ["TREND", "VOLT", "STRESS", "DD"]
E.table(
    pd.DataFrame(
        {
            "自己涨跌（%）": one[pieces],
            "给旧底仓（%）": one[[f"recorded|{c}" for c in pieces]].to_numpy(),
            "给候选底仓（%）": one[[f"candidate|{c}" for c in pieces]].to_numpy(),
        }
    ),
    digits=2,
    caption=f"{day.date()}：SPY {one['SPY']:+.2f}%，旧底仓 {one['recorded']:+.2f}%，候选底仓 {one['candidate']:+.2f}%",
)

# %% [markdown]
# ## 16. 看完以后想弄明白的（只是观察到，没有检验）
#
# 1. **债券一起被卖的日子，事先有没有看得见的迹象？** 比如美元突然走强、短期借钱变贵。如果有，底仓该在那时候减债券，而不是去买股票保险。
# 2. **信用债定仓位，能不能不看波动率，改看利差的高低？** 第 4 节说明，平静不等于安全。这和 IDEA-111 想做的是同一件事。
# 3. **股票和债券一起跌的环境里，六个模块还剩几个是分散的？** 训练期里没有样本，要找更早的数据。
# 4. **没有 2008 年，压力切换还值不值得留？**
#
# 想做其中哪一条，先写成卡片，再按流程走。
