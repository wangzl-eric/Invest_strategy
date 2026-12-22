# flake8: noqa: E402
"""Which premia are thinning? The exploration of G249 in cells, with windows to change (2026-12-22).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-22_exploration_thinning-premia`` builds ``eda.ipynb``
from these cells and runs them. Description only: no counted look, nothing written. The calculations are imported from
``thinning_premia.py``, so that the notebook and the page cannot drift apart. The two books that read CME futures curves
(IDEA-053, 050) are left out: their numbers stay on the owner's computer.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 哪些溢价在变薄（可以动手的版本）
#
# 页面是结论，这一本是让你自己换时期看的。每一格都从本机数据湖现算：改了参数，按 Shift+Enter 重算这一格；全部重来点菜单 Run → Run All Cells。
#
# 只做描述，不拿今天的状态去预测明天的收益，不记账。数据到 2025 年 9 月。股票市场的收益和国债利率从 1993 年读起，更早的留给最后的检验；五个选股因子可以从 1926 或 1963 年看起。
#
# 收益都是扣成本前，选股因子也没扣借券卖空的费用；第 9 节的底仓模块和第 11 节的旧策略是扣成本后。读 CME 期货曲线的两本旧策略（商品展期 053、政策利率 050）只在本机的页面里，这里没有。

# %% [markdown]
# ## 1. 可以改的参数
# 改完这一格，从这里往下重跑。

# %%
import os

import numpy as np
import pandas as pd

from knowledge.shared.eda import explore_nb as nb
from knowledge.shared.eda import withheld

sys.path.insert(0, str(HERE))
import thinning_premia as T  # 和页面是同一份计算

RECENT = ("2017-01", "2025-09")  # “最近”从哪个月到哪个月，最晚 2025-09
BEFORE = ("1963-07", "2016-12")  # 第 3 节拿来比的“以前”
ROLL_YEARS = 5  # 第 4 节：滚动平均的年数
RELATED_MONTHS = 12  # 第 3 节：允许前后多少个月的收益互相有关
DROP_MONTHS = 12  # 第 5 节：去掉最差（最好）的连续多少个月
FUND, RATE = "IEF", "DGS10"  # 第 7 节：国债基金和对应的利率；也可以 SHY 配 DGS2，IEI 配 DGS5
FUND_WINDOWS = [
    ("2007-02", "2009-12"),
    ("2010-01", "2016-12"),
    ("2017-01", "2021-12"),
    ("2023-01", "2025-09"),
]
if FUND == "IEF":
    FUND_WINDOWS[0] = ("2002-08", "2009-12")  # IEF 2002 年就有
ROLL_MONTHS = 36  # 第 7 节：滚动窗口的月数

T.RECENT = RECENT  # 第 2 节最后一个窗口跟着这里走
nb.names(
    {
        "SMB": "规模",
        "HML": "价值",
        "Mom": "动量",
        "RMW": "盈利",
        "CMA": "投资",
        "SPY": "标普 500",
        "IEF": "十年国债",
        "vol_gap": "卖波动",
        "still": "利率不动时拿的",
        "moves": "利率变动带来的",
        "curve": "这个利率减 3 个月国库券",
        "am_long": "资管的长仓",
        "lev_short": "杠杆基金的空仓",
        "EQ": "股票",
        "TERM": "国债",
        "TIPS": "通胀国债",
        "CREDIT": "信用债",
        "COMMOD": "商品",
        "GOLD": "贵金属",
    },
    colors={
        "still": "#257de0",
        "moves": "#f47230",
        "curve": "#00b894",
        "am_long": "#6a4ce2",
        "lev_short": "#f2a600",
    },
)
print("参数已读入；从下一格开始往下跑")

# %% [markdown]
# ## 2. 五个选股因子：论文里、发表后、最近
#
# **怎么看**：每组三根柱，颜色从深到浅是首篇论文的样本期、发表后到 2016 年、最近。先看最浅的比最深的矮多少，再看表里的 t：绝对值不到 2，运气就能解释。
#
# 样本末到发表之间那一段只有一年半到五年，太短，不画。样本期没有一个是在论文自己的页面上读到的（见 papers_checked.md），想换就改 `T.PAPERS`。

# %%
fac = T.factors()  # 每月收益，小数
rows = {r["premium"]: r for r in T.table(fac)}
WINDOWS = {"a": "首篇论文的样本期", "c": "发表后到 2016 年", "d": "最近"}
nb.bars(
    pd.DataFrame(
        {
            label: {p: r[k]["mean"] for p, r in rows.items()}
            for k, label in WINDOWS.items()
        }
    ),
    "五个选股因子每年赚多少",
    "每年百分点，扣成本前",
)
nb.table(
    pd.DataFrame(
        {
            p: {
                "最近减论文期": r["change"]["diff"],
                "标准误": r["change"]["se"],
                "t": r["change"]["t"],
                "去掉最大一段后的 t": r["change"]["without"]["t"],
                "论文期的 t": r["a"]["t"],
                "最近的 t": r["d"]["t"],
                "最近的月数": r["d"]["n"],
            }
            for p, r in rows.items()
        }
    ).T.astype({"最近的月数": int}),
    digits={"最近减论文期": 1, "标准误": 1},
    caption="变化有多大（每年百分点），是不是超出运气",
)

# %% [markdown]
# ## 3. 自己挑两段时期来比
#
# **怎么看**：两列 t。第一列当每个月互不相干，第二列允许前后一年的收益互相有关。有一列不到 2，就别说“变薄了”。
#
# 试试把 `BEFORE` 改成 `("1993-01", "2006-12")`，或者把 `RECENT` 改成 `("2020-01", "2025-09")`，看结论会不会跟着变。

# %%
two = {}
for c in fac:
    a = fac[c].dropna().loc[BEFORE[0] : BEFORE[1]]
    b = fac[c].dropna().loc[RECENT[0] : RECENT[1]]
    gap_ab = 1200 * (b.mean() - a.mean())
    two[c] = {
        "以前": 1200 * a.mean(),
        "最近": 1200 * b.mean(),
        "差": gap_ab,
        "t，各月不相干": gap_ab / np.hypot(T.nw_se(a, 0), T.nw_se(b, 0)),
        f"t，前后 {RELATED_MONTHS} 个月有关": gap_ab
        / np.hypot(T.nw_se(a, RELATED_MONTHS), T.nw_se(b, RELATED_MONTHS)),
    }
nb.table(
    pd.DataFrame(two).T,
    digits={"以前": 1, "最近": 1, "差": 1, "t，各月不相干": 2}
    | {f"t，前后 {RELATED_MONTHS} 个月有关": 2},
    caption=f"{BEFORE[0]} 到 {BEFORE[1]}，对比 {RECENT[0]} 到 {RECENT[1]}（每年百分点，扣成本前）",
)

# %% [markdown]
# ## 4. 滚动平均：一段坏日子证明不了什么
#
# **怎么看**：每条线在零下面待过几次、多久。一个长期有效的溢价，隔些年也会有几年平均是负的。

# %%
roll = T.rolling(fac, ROLL_YEARS)
means = pd.DataFrame({c: roll[c]["mean"] for c in fac}).dropna(how="all")
means.index = means.index.to_timestamp()
nb.panels(means, f"过去 {ROLL_YEARS} 年平均每年赚多少", "每年百分点，扣成本前")
print(
    f"一个真有效、夏普 0.4 的溢价，过去 {ROLL_YEARS} 年平均为负的机会：{T.lose_chance(0.4, ROLL_YEARS):.0%}（按正态公式算）"
)

# %% [markdown]
# ## 5. 最近的亏，是一直在亏，还是集中在一年
#
# **怎么看**：三根柱从深到浅是全部月份、去掉最差的一年、最差和最好的一年都去掉。去掉一年就从负变正，说明“变薄”几乎全靠那一年；两头都去掉还是负，说明平常的月份也没赚。

# %%
one = pd.DataFrame(
    T.one_year(fac.loc[: RECENT[1]], since=RECENT[0], months=DROP_MONTHS)
).T
nb.bars(
    one[["mean", "without_worst", "without_both"]]
    .astype(float)
    .set_axis(["全部月份", "去掉最差的一年", "最差、最好的都去掉"], axis=1),
    f"{RECENT[0]} 以来，去掉一年以后还剩多少",
    "每年百分点，扣成本前",
)
nb.table(
    one[["worst_end", "worst_sum", "best_end", "best_sum"]].set_axis(
        ["最差一段的最后一个月", "合计 %", "最好一段的最后一个月", "合计 % "], axis=1
    ),
    digits=0,
    caption=f"最差和最好的连续 {DROP_MONTHS} 个月",
)

# %% [markdown]
# ## 6. 卖波动：价格没降，做的人在 2017 年最多
#
# 价格是每月第一个交易日的 VIX，减去之后 21 个交易日标普的实际波动。正的，就是卖保险的人那个月多收了钱。
#
# **怎么看**：第一张图（运行后才有）有没有一路往下走；第二张图是有多少人在做。一个溢价被抢薄，应该是第二张往上、第一张往下。

# %%
gap = T.vol_gap()
g12 = gap.rolling(12).mean().dropna()
g12.index = g12.index.to_timestamp()
if os.environ.get(withheld.PUBLIC_BUILD) == "1":  # the copy in the public repository
    print(f"{withheld.MARK}VIX 派生的曲线不放进公开仓库（Cboe 的条款）。运行这一格就能看到。")
else:
    nb.lines(
        g12.to_frame("vol_gap"),
        "VIX 减之后 21 个交易日的实际波动，过去 12 个月平均",
        "波动点",
        height=320,
        digits=1,
    )
vx = T.cftc("financial", "1170E1", {"lev_short": "lev_money_positions_short_all"})
nb.lines(
    (vx[["oi"]] / 1000).set_axis(["VIX 期货未平仓量"], axis=1),
    "VIX 期货未平仓量（CFTC 周报）",
    "千张",
    height=300,
    digits=0,
)
nb.table(
    pd.DataFrame(T.era_stats(gap, T.ERAS, plain=True))
    .assign(时期=lambda d: d["window"].str.replace("..", " 到 ", regex=False))
    .set_index("时期")[["n", "mean", "se", "t"]]
    .set_axis(["月数", "平均", "标准误", "t"], axis=1),
    caption="每个月平均多收几个波动点",
)

# %% [markdown]
# ## 7. 国债：利率不动的时候，还能多拿多少
#
# 国债基金比现金多赚的钱分两半。一半是利率自己涨跌带来的，来回的；另一半是利率不动时每年也能拿到的，这一半才像“价格”。做法是把每个月多赚的，对同一个月利率的变化做回归，截距就是后一半。
#
# **怎么看**：第一张图里蓝色那一段有没有越来越短。第二张图看原因：蓝线（利率不动时拿的）跟着绿线（曲线有多陡）走，曲线平了，借短钱买长债就没有利差。

# %%
parts = pd.DataFrame(T.still(FUND_WINDOWS, FUND, RATE))
parts.index = [f"{a[:4]}–{b[:4]}" for a, b in FUND_WINDOWS]
nb.stack(parts[["still", "moves"]], f"{FUND} 比现金每年多赚的，拆成两半", "每年百分点")
nb.table(
    parts[["still", "still_se", "moves", "total", "yield_start", "yield_end"]].set_axis(
        ["利率不动时拿的", "标准误", "利率变动带来的", "合计", "期初利率", "期末利率"],
        axis=1,
    ),
    digits={"期初利率": 2, "期末利率": 2},
    caption="每年百分点；利率是 %",
)

ends = pd.period_range(T.excess(FUND).index[1] + ROLL_MONTHS - 1, "2025-09", freq="M")
slide = pd.DataFrame(
    T.still([(str(m - ROLL_MONTHS + 1), str(m)) for m in ends], FUND, RATE)
)
curve = nb.monthly(nb.fred(RATE, end=T.END)) - nb.monthly(nb.fred("DTB3", end=T.END))
two_lines = pd.DataFrame(
    {
        "still": slide["still"].to_numpy(),
        "curve": curve.rolling(ROLL_MONTHS).mean().reindex(ends).to_numpy(),
    },
    index=ends.to_timestamp(),
)
nb.lines(
    two_lines,
    f"过去 {ROLL_MONTHS} 个月：利率不动时每年多拿的，和曲线有多陡",
    "每年百分点",
    digits=1,
)

# %% [markdown]
# ## 8. 国债期货的持仓：两条线是同一笔交易的两边
#
# **怎么看**：两条线几乎一起涨。资管用期货代替买债；对冲基金借钱买现券、卖期货，赚两者的差价（基差交易）。所以期货持仓变大，不能当成“来赚持有国债这份钱的人变多了”。

# %%
tn = T.cftc(
    "financial",
    "043602",
    {
        "am_long": "asset_mgr_positions_long_all",
        "lev_short": "lev_money_positions_short_all",
    },
)
nb.lines(
    100 * tn[["am_long", "lev_short"]].div(tn["oi"], axis=0),
    "十年期国债期货：两边各占未平仓量多少（CFTC 周报）",
    "%",
    digits=0,
)

# %% [markdown]
# ## 9. 底仓的六个模块
#
# **怎么看**：同一个模块三根柱的高低。每根柱只有五年左右，误差很大：表里的 t 大多不到 2，别为一根柱改权重。模块的记录到 2021 年底。

# %%
mod = T.module_monthly()
spans = {f"{a[:4]}–{b[:4]}": (a, b) for a, b in T.MODULE_ERAS}
nb.bars(
    pd.DataFrame(
        {
            k: {m: T.stats(mod[m].loc[a:b])["mean"] for m in mod}
            for k, (a, b) in spans.items()
        }
    ),
    "六个模块每年赚多少",
    "每年百分点，现金之上，扣成本后",
)
nb.table(
    pd.DataFrame(
        {
            k: {m: T.stats(mod[m].loc[a:b])["t"] for m in mod}
            for k, (a, b) in spans.items()
        }
    ),
    caption="同样三段的 t",
)

# %% [markdown]
# ## 10. 这些溢价是不是越来越像同一笔钱
#
# **怎么看**：两张图同一格的颜色有没有变深。卖波动和标普一直连在一起：股市一跌，卖保险的人也在亏。

# %%
corr = T.corr_panel(fac, gap)
nb.heat(
    [
        (k.split(" |")[0].replace("-", " 到 ", 1), pd.DataFrame(v["corr"]))
        for k, v in corr.items()
        if k.endswith("all months")
    ],
    "每月收益的相关系数",
    digits=2,
    limit=1,
    height=430,
)

# %% [markdown]
# ## 11. 我们自己的旧策略，扣成本以后
#
# 这些是当时存下来的每日收益，没有重跑。
#
# **怎么看**：最浅的柱（2017 年起）是不是比前面的矮。注意三本趋势其实很像，算不上三份独立的证据；有几本从一开始就不赚。空着的格是那段时期没有记录。

# %%
BOOKS = {
    "auction_cycle_ts_idea074_rs3": "国债拍卖周期（074）",
    "duration_carry_ts_idea049": "久期利差·时序（049）",
    "duration_carry_xs_idea049": "久期利差·截面（049）",
    "rebalance_flow_6040_idea006": "再平衡资金流（006）",
    "seasonality_xs_idea056": "季节性（056）",
    "bab_equity_xs_idea008": "股票低贝塔（008）",
    "lt_reversal_country_idea062": "国家长期反转（062）",
    "tsmom_12_1_track_a": "12-1 动量（多资产）",
    "ewmac_multi_track_a": "均线趋势（多资产）",
    "breakout_multi_track_a": "突破趋势（多资产）",
}
net = {label: T.book_returns(run)["net"] for run, label in BOOKS.items()}
BOOK_SPANS = {
    "到 2009 年": ("1990-01", "2009-12"),
    "2010 到 2016 年": ("2010-01", "2016-12"),
    "最近": RECENT,
}
nb.bars(
    pd.DataFrame(
        {
            k: {
                b: T.book_stats(r.loc[s:e]).get("sharpe", np.nan)
                for b, r in net.items()
            }
            for k, (s, e) in BOOK_SPANS.items()
        }
    ),
    "扣成本后的夏普",
    "夏普（没有单位）",
    digits=1,
    height=420,
)

# %% [markdown]
# ## 12. 接着可以看什么
#
# - 把第 1 节的 `FUND, RATE` 换成 `"SHY", "DGS2"`：短债在“利率不动时”拿的钱，是不是也没了？
# - 把 `RECENT` 的起点改成 2021 年：价值因子是不是又回来了？
# - 把 `T.PAPERS` 里某个因子的样本期改成你信的那一版，看“变薄”的结论稳不稳。
#
# 看到有意思的，先记在这一本里，告诉我是哪一格：看过的数字只能算线索，要拿没看过的数据另开一张卡去验。
