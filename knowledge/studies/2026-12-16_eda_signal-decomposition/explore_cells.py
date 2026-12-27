# flake8: noqa: E402
"""IDEA-096: the base book's six premia built again from ETF bars, and how independent they are (G258, 2026-12-24).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-16_eda_signal-decomposition`` builds ``eda.ipynb``
from these cells and runs them. Description only, training years to 2021-12-31: no overlay is applied to a return, no
later return is read against a signal of today, no look is run, nothing is written.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 底仓能不能拆成几个独立、说得清经济道理的信号（IDEA-096）：自己动手看
#
# **问题**：这个底仓里，到底有几份互相独立的赌注？
#
# 名词：**溢价**是长期持有某类风险资产拿到的、超过现金的回报。**一篮子**指同一类的几只 ETF，波动大的少拿、波动小的多拿（权重按波动率的倒数）。
#
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。这一本不拿任何今天的信号去挑之后的收益。
#
# 改了参数那一格，从那里往下按 Shift+Enter；点菜单 Run → Run All Cells 全部重来，不到一分钟。

# %% [markdown]
# ## 1. 参数
# 只能看训练期，到 2021 年底，截止日只能往早改。改了参数以后图和表会变，下面文字说的仍是默认参数下的结果。

# %%
import numpy as np
import pandas as pd

from alpha_research.backtests.runners.allocator_book import trend_gate
from alpha_research.backtests.strategies.manifest import load_manifest
from alpha_research.portfolio import allocator as al
from knowledge.shared.eda import data as D
from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

START = "2006-08-01"  # 从哪天看起
END = "2021-12-31"  # 看到哪天
VOL_WINDOW = 63  # 一篮子里按过去多少天的波动定权重
SLEEVE = "CREDIT"  # 手算哪一篮子：EQ、TERM、TIPS、CREDIT、COMMOD、GOLD
MONTH_END = "2008-09-30"  # 手算哪一个月末
ONLY_BAD_DAYS = False  # True：第 8 节只用股市最差的那些日子算相关
BAD_SHARE = 0.1  # “股市最差的日子”取最差的几成（0.1 是一成）
STRESS_SHARE = 0.2  # 当月波动最大的这一部分月份，算“动荡”

END = min(pd.Timestamp(END), pd.Timestamp("2021-12-31"))

# %% [markdown]
# ## 2. 这是什么东西：六篮子 ETF
#
# **怎么看**：表里是每一篮子拿什么、扛什么风险。图是每一篮子超过现金的部分累计起来的净值，为了能比较，都放大或缩小到一年 10% 的波动（这个倍数用了整段数据，只为画图）。灰色是美国经济衰退。
#
# **说明什么**：国债、通胀国债、信用债这几条长期向上，商品长期向下。这些是用原始 ETF 价格现算的，没有扣交易费用；和研究当时扣过费用的序列几乎一致（见图下面的对照表）。

# %%
book = load_manifest(
    ROOT / "alpha_research/research/pool/rp_trend_book_v1/manifest.yaml"
)
SLEEVES = {"EQ": book.params["sleeves"]["equity"], "TERM": book.params["sleeves"]["rates"], "TIPS": ["TIP"], "CREDIT": book.params["sleeves"]["credit"], "COMMOD": ["USO", "CPER", "DBA", "GSG"], "GOLD": ["GLD", "SLV"]}  # fmt: skip
CN = {
    "EQ": "股票",
    "TERM": "国债",
    "TIPS": "通胀国债",
    "CREDIT": "信用债",
    "COMMOD": "商品",
    "GOLD": "贵金属",
}
RISK = {"EQ": "经济变差时下跌", "TERM": "利率上升", "TIPS": "实际利率上升", "CREDIT": "违约和卖不掉", "COMMOD": "替生产商扛跌价", "GOLD": "没有利息，当保险拿"}  # fmt: skip
E.names(CN)
E.table(
    pd.DataFrame({"ETF": {k: " ".join(v) for k, v in SLEEVES.items()}, "扛什么风险": RISK})
)
members = [t for v in SLEEVES.values() for t in v]
ret = D.load_etf_panel(members, start="1993-01-01", clock=END)["ret"]
cash = D.load_cash(ret.index, clock=END)
price = (1 + ret.fillna(0)).cumprod().where(ret.notna())
month_end = ret.index.to_series().groupby(ret.index.to_period("M")).max()
weights, unit = {}, {}
for k, tickers in SLEEVES.items():
    w = al.inverse_vol_sleeve(price, tickers, VOL_WINDOW).loc[month_end.values]
    weights[k] = w
    held = w.reindex(ret.index).ffill().shift(1)  # 月末定权重，第二天起持有
    unit[k] = (held * ret[tickers]).sum(axis=1, min_count=1) - cash * held.sum(axis=1)
unit = pd.DataFrame(unit).loc[START:END].dropna()
prem = unit * (0.10 / (unit.std() * 252**0.5))  # 每一篮子放到一年 10% 的波动
E.lines(100 * (1 + prem).cumprod(), "六篮子超过现金的净值（起点 100，波动都调到 10%）", "净值", digits=0)
saved = pd.read_csv(
    HERE / "results" / "daily.csv.gz", index_col=0, parse_dates=True
).loc[START:END]
E.table(
    pd.DataFrame(
        {
            "和当时存的序列的相关": {k: prem[k].corr(saved[k]) for k in SLEEVES},
            "现算（%/年）": {k: 100 * 252 * prem[k].mean() for k in SLEEVES},
            "当时存的（%/年）": {k: 100 * 252 * saved[k].mean() for k in SLEEVES},
        }
    ),
    digits={"和当时存的序列的相关": 3},
)

# %% [markdown]
# ## 3. 分布：六篮子的好日子和坏日子
#
# **怎么看**：横轴是当天收益等于几个标准差，纵轴是天数（对数刻度），黑线是正态分布应该有的天数。表里“超额峰度”衡量肥尾，正态分布是 0；偏度是负的表示大跌比大涨更狠。
#
# **说明什么**：六篮子都有肥尾，信用债最重：它平时很安静，出事时一步跳得很远。

# %%
E.histograms(100 * prem, "每天收益的分布，和正态分布比", columns=3)
monthly = (1 + prem).resample("ME").prod() - 1
shape = pd.DataFrame(
    {
        "夏普": prem.mean() / prem.std() * 252**0.5,
        "偏度（月）": monthly.skew(),
        "超额峰度（日）": prem.kurt(),
        "最差一天（%）": 100 * prem.min(),
        "是哪天": prem.idxmin().dt.strftime("%Y-%m-%d"),
        "最差一个月（%）": 100 * monthly.min(),
        "是哪月": monthly.idxmin().dt.strftime("%Y-%m"),
    }
)
E.table(shape, digits={"夏普": 2, "偏度（月）": 2})

# %% [markdown]
# ## 4. 什么时候一起跌
#
# **怎么看**：每张小图是一篮子比自己的历史最高点低多少。右边那一列表是股市最差的十分之一个月里，各篮子平均一个月赚亏多少。
#
# **说明什么**：2008 年秋天股票、信用债、商品、通胀国债一起深跌，国债是少数站住的。分散主要靠国债，不是靠篮子的个数。

# %%
wealth = (1 + prem).cumprod()
dd = 100 * (wealth / wealth.cummax().clip(lower=1) - 1)
E.panels(dd, "比历史最高点低多少（波动都调到 10%）", "%", columns=3)
spy_month = (1 + ret["SPY"].loc[prem.index]).resample("ME").prod() - 1
worst = spy_month <= spy_month.quantile(0.1)
E.table(
    pd.DataFrame(
        {
            "最大回撤（%）": dd.min(),
            "股市最差月份里平均（%/月）": 100 * monthly[worst].mean(),
            "全部月份平均（%/月）": 100 * monthly.mean(),
        }
    ),
    digits={"全部月份平均（%/月）": 2, "股市最差月份里平均（%/月）": 2},
)
print(f"股市最差的月份共 {int(worst.sum())} 个")

# %% [markdown]
# ## 5. 状态：衰退、通胀、动荡的月份里各篮子怎么样
#
# **怎么看**：每个格子是那一类月份里这一篮子的平均月收益（按同一个月归类，只是描述），蓝色赚、红色亏。
#
# **说明什么**：衰退和动荡的月份，股票和商品平均在亏，国债赚得最多。通胀高于 4% 的月份很少，别在这么少的月份上下结论。

# %%
m = monthly.set_axis(monthly.index.to_period("M"))
rec = X.recession_months(X.nber_cycles(), m.index).astype(bool)
cpi = E.monthly(E.fred("CPIAUCSL", end=str(END.date())))
yoy = (100 * (cpi / cpi.shift(12) - 1)).reindex(m.index)
vol = ret["SPY"].groupby(ret.index.to_period("M")).std().reindex(m.index)
rough = vol >= vol.quantile(1 - STRESS_SHARE)
groups = {"全部月份": m.iloc[:, 0].notna(), "衰退": rec, "通胀低于 2%": yoy < 2, "通胀 2% 到 4%": (yoy >= 2) & (yoy <= 4), "通胀高于 4%": yoy > 4, "动荡": rough, "平静": ~rough}  # fmt: skip
table = pd.DataFrame({k: 100 * m[v].mean() for k, v in groups.items()}).T
E.heat(table, "各类月份里的平均月收益（%）", digits=2)
E.table(
    pd.DataFrame({"月数": {k: int(v.sum()) for k, v in groups.items()}}), digits={"月数": 0}
)

# %% [markdown]
# ## 6. 信号这些年长什么样
#
# 底仓里有两样会动的东西：篮子内部的权重（按波动定），和每只 ETF 的**趋势分**（0 表示下跌趋势、全部让给现金，1 表示强上涨趋势、满仓；底仓用它乘权重）。
#
# **怎么看**：第一张图是 `SLEEVE` 那一篮子里各只 ETF 的权重。第二组小图是每一篮子里趋势分的平均。
#
# **说明什么**：权重变得慢，趋势分变得快。2008 年秋天多数篮子的趋势分掉到接近零，国债没有。

# %%
gate = trend_gate(price, None, book.params["gate"])
E.lines(
    100 * weights[SLEEVE].loc[START:END].dropna(how="all"),
    f"{CN[SLEEVE]}篮子里每只 ETF 的权重",
    "%",
    digits=0,
)
score = pd.DataFrame({k: gate[v].mean(axis=1) for k, v in SLEEVES.items()}).loc[
    month_end.values
]
E.panels(score.loc[START:END], "每一篮子的平均趋势分（0 到 1）", "趋势分", columns=3, digits=2)

# %% [markdown]
# ## 7. 手算一个月末
#
# 权重 = 每只 ETF 过去 `VOL_WINDOW` 天的波动率取倒数，再除以倒数之和。下面照这个定义一步步算，和上面整段算的比一下。
#
# **说明什么**：默认日期在 2008 年 9 月底：信用债篮子里波动最小的那只拿得最多。

# %%
t = month_end[month_end <= pd.Timestamp(MONTH_END)].iloc[-1]
last = ret.loc[:t, SLEEVES[SLEEVE]].tail(VOL_WINDOW)
sigma = last.std() * 252**0.5
inverse = 1 / sigma
hand = pd.DataFrame(
    {
        "波动率（%/年）": 100 * sigma,
        "波动率的倒数": inverse,
        "权重（%）": 100 * inverse / inverse.sum(),
        "上面整段算的（%）": 100 * weights[SLEEVE].loc[t],
        "当天趋势分": gate.loc[t, SLEEVES[SLEEVE]],
    }
)
print(f"{CN[SLEEVE]}篮子，{t.date()} 收盘时能算的数（过去 {VOL_WINDOW} 天）")
E.table(hand, digits={"波动率的倒数": 2, "当天趋势分": 2})

# %% [markdown]
# ## 8. 研究里的一条检查，从原始价格再算一遍：几份独立的赌注
#
# 直觉：把六条序列的相关性压成几个“共同成分”。如果六条完全互不相关，有效赌注数是 6；如果其实都是同一件事，是 1。算法：相关矩阵的特征值各占多大比例 p，有效数 = exp(−Σ p·ln p)。
#
# **怎么看**：热图里蓝色同涨同跌，红色反向。表里是每个成分解释多少波动。
#
# **说明什么**：默认参数下，六篮子大约相当于四到五份独立赌注；国债和通胀国债高度相关，很像同一个赌注（利率）。当时记录的数字在下面存下来的结果里。

# %%
x = prem
if ONLY_BAD_DAYS:
    spy = ret["SPY"].loc[prem.index]
    x = prem[spy <= spy.quantile(BAD_SHARE)]
corr = x.corr()
E.heat(corr, f"六篮子两两相关（{len(x):,} 天）", digits=2)
lam = np.sort(np.linalg.eigvalsh(corr.to_numpy()))[::-1]
p = lam / lam.sum()
E.table(
    pd.DataFrame(
        {"解释的波动（%）": 100 * p, "累计（%）": 100 * p.cumsum()},
        index=[f"第 {i} 个成分" for i in range(1, 7)],
    )
)
bets = float(np.exp(-(p * np.log(p)).sum()))
print(f"有效赌注数 {bets:.2f}（6 条序列）；国债和通胀国债的相关 {corr.loc['TERM', 'TIPS']:.2f}")

# %% [markdown]
# 再看旧底仓（M-010）本身：把它每天的收益（研究当时存的）对这六篮子做回归。**R²** 是底仓的日常波动里能被六篮子同一天的涨跌说明的比例，1 是全部。
#
# **说明什么**：只用六篮子、权重固定，说不完底仓：底仓还会按趋势加减仓。加上趋势减仓以后能说明多少，见下面的记录。

# %%
y = saved["recorded"].reindex(prem.index).dropna()
A = np.column_stack([np.ones(len(y)), prem.loc[y.index].to_numpy()])
coef = np.linalg.lstsq(A, y.to_numpy(), rcond=None)[0]
r2 = 1 - ((y - A @ coef) ** 2).sum() / ((y - y.mean()) ** 2).sum()
print(f"M-010 旧底仓对六篮子的回归，R² = {r2:.3f}")
E.bars(
    pd.DataFrame({"回归系数": coef[1:]}, index=list(SLEEVES)),
    "旧底仓在各篮子上的系数（篮子波动 10%）",
    "系数",
    digits=3,
)

# %% [markdown]
# ## 9. 自己试
#
# 改第 1 节的参数再全部重跑：
#
# - `ONLY_BAD_DAYS = True`：股市大跌的日子里，还剩几份独立赌注？
# - `START = "2010-01-01"`：没有 2008 年，相关和回撤差多少？
# - `VOL_WINDOW = 252`：权重用一年的波动定，会稳很多。
# - `SLEEVE = "COMMOD"`、`MONTH_END = "2014-12-31"`：手算油价暴跌时的商品篮子。
#
# 下面一格画任意两篮子的滚动相关，改 `PAIR`。

# %%
PAIR = ("EQ", "TERM")  # 任意两个
roll = prem[PAIR[0]].rolling(252).corr(prem[PAIR[1]]).dropna()
E.lines(roll.to_frame("corr"), f"{CN[PAIR[0]]}和{CN[PAIR[1]]}过去一年的相关", "相关系数")
