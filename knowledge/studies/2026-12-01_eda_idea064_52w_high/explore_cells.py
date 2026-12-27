# flake8: noqa: E402
"""IDEA-064: how close each equity ETF sits to its own 52-week high, opened up for the reader (G258, 2026-12-24).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-01_eda_idea064_52w_high`` builds the walkthrough
from these cells and runs them. Description only: prices and volume to 2025-09-30, no later return is read against the
score, no look is run, nothing is written.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 价格靠近自己一年高点的股票 ETF（IDEA-064）：自己动手看
#
# **问题**：一只股票类 ETF 离过去一年的最高价有多近，这件事能说明什么？它是一个新东西，还是老熟人换了名字？
#
# 研究里把这个数叫**接近度**：今天的价格除以过去 252 个交易日（大约一年）的最高价。等于 1 就是今天创了一年新高。老熟人指两个常见的排名：**动量**（过去一年涨得多不多，跳过最近一个月）和**低波动**（平时晃得小不小）。
#
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。
#
# 改了参数那一格，从那里往下按 Shift+Enter；点菜单 Run → Run All Cells 全部重来，一分钟以内。

# %% [markdown]
# ## 1. 参数
# 截止日最晚到 2025-09-30，只能往早改。改了参数以后图和表会变，下面文字说的仍是默认参数下的结果。

# %%
import numpy as np
import pandas as pd

sys.path.insert(0, str(HERE))
import checks as C

from knowledge.shared.eda import data as D
from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

FUND = "SMH"  # 看哪一只（半导体 SMH；也可以换 SPY、XLU、EWJ、KWEB 等名单里的任意一只）
END = "2025-09-30"  # 看到哪天
WINDOW = 252  # “一年高点”往回看多少个交易日
NEAR_LINE = 0.98  # 离高点 2% 以内算“贴着高点”
MONTH_END = "2020-03-31"  # 手算哪一个月末
MOM_SKIP = 21  # 动量跳过最近多少天
STRESS_SHARE = 0.2  # 当月波动最大的这一部分月份，算“动荡”

END = min(pd.Timestamp(END), pd.Timestamp("2025-09-30"))
panel = D.load_etf_panel(C.UNIVERSE, start=C.START, clock=END)
ret, close = panel["ret"], panel["close"]
price, splits = C.split_adjusted_price(close, ret)  # 只把拆股造成的跳跃抹平，分红下跌保留
near = price / price.rolling(WINDOW, min_periods=WINDOW).max()
month_end = pd.DatetimeIndex(
    ret.index.to_series().groupby(ret.index.to_period("M")).max().values
)
FIRST = C.SAMPLE_START

# %% [markdown]
# ## 2. 这是什么东西：价格和它的一年高点
#
# **怎么看**：彩色线是这只 ETF 的价格，灰线是过去一年的最高价。两条线贴在一起就是“在高点附近”。灰色底是美国经济衰退。
#
# **说明什么**：涨势里价格长时间贴着高点；一次大跌以后，高点要过很久才会降下来，这段时间接近度一直偏低。

# %%
dollars = (
    price[FUND] * close[FUND].dropna().iloc[-1] / price[FUND].dropna().iloc[-1]
)  # 换回美元，比例不变
line = pd.DataFrame(
    {FUND: dollars, "过去一年最高价": dollars.rolling(WINDOW, min_periods=WINDOW).max()}
)
E.names(
    {FUND: FUND, "过去一年最高价": "过去一年最高价"}, colors={FUND: E.SLOTS[0], "过去一年最高价": E.GREY}
)
E.lines(line.dropna(), f"{FUND}：价格和过去一年最高价（价格已抹平拆股）", "价格（美元）")

# %% [markdown]
# ## 3. 分布和一起跌
#
# **怎么看**：直方图是每天收益等于几个标准差（对数刻度），黑线是正态分布应有的天数。回撤图是比自己历史最高点低多少。
#
# **说明什么**：这些基金都有肥尾，而且大跌往往在同一时间：接近度这个数在大跌时会一起掉下去。

# %%
SHOW = list(dict.fromkeys([FUND, "SPY", "XLU", "EEM"]))
some = ret[SHOW].loc[FIRST:]
E.names({t: t for t in SHOW})
E.histograms(100 * some, "每天收益的分布，和正态分布比", columns=2)
wealth = (1 + some.fillna(0)).cumprod().where(some.notna())
E.panels(100 * (wealth / wealth.cummax() - 1), "比历史最高点低多少（含分红）", "%", columns=2)
E.table(
    pd.DataFrame(
        {
            "偏度": some.skew(),
            "超额峰度": some.kurt(),
            "最差一天（%）": 100 * some.min(),
            "是哪天": some.idxmin().dt.strftime("%Y-%m-%d"),
            "最好一天（%）": 100 * some.max(),
            "最大回撤（%）": 100 * (wealth / wealth.cummax() - 1).min(),
        }
    ),
    digits={"偏度": 2},
)

# %% [markdown]
# ## 4. 接近度这些年长什么样（全部股票 ETF 一起看）
#
# **怎么看**：第一张图是名单里“中间那一只”的接近度，以及最低四分之一和最高四分之一的分界。第二张图是贴着高点的基金占多少。
#
# **说明什么**：平静的上涨年份，很多基金同时挤在高点附近，排名分不出高低；2008、2020、2022 这样的年份，接近度整体塌下去，彼此差距拉大。

# %%
m = near.reindex(month_end).dropna(how="all")  # 从第一只基金满一年价格的那个月末起
q = pd.DataFrame(
    {
        "q25": m.quantile(0.25, axis=1),
        "q50": m.median(axis=1),
        "q75": m.quantile(0.75, axis=1),
    }
)
E.names(
    {"q25": "下四分位", "q50": "中位数", "q75": "上四分位"},
    colors={"q25": E.SLOTS[1], "q50": E.SLOTS[0], "q75": E.SLOTS[2]},
)
E.lines(q, "月末的接近度：全部股票 ETF 的三条分位线", "接近度", digits=2)
share = 100 * (m >= NEAR_LINE).sum(axis=1) / m.notna().sum(axis=1)
E.names({"share": "贴着高点的基金占比"}, colors={"share": E.SLOTS[0]})
E.lines(share.to_frame("share"), "月末贴着一年高点的基金占比", "%", digits=0)

# %% [markdown]
# ## 5. 状态：衰退、通胀、动荡和熊市里
#
# **怎么看**：按月末所在的状态分组求平均。“熊市”指当天大盘（SPY）比自己历史高点低超过两成。“高低差”是上四分位减下四分位，越大排名越有区分度。
#
# **说明什么**：衰退和动荡的月份里接近度很低、贴着高点的基金很少，彼此差距更大；平静时期反过来。熊市里接近度也低，但彼此差距和平时差不多。

# %%
idx = m.index.to_period("M")
rec = X.recession_months(X.nber_cycles(), idx).astype(bool).values
cpi = E.monthly(E.fred("CPIAUCSL", end=str(END.date())))
yoy = (100 * (cpi / cpi.shift(12) - 1)).reindex(idx).values
vol = ret["SPY"].groupby(ret.index.to_period("M")).std().reindex(idx)
rough = (vol >= vol.quantile(1 - STRESS_SHARE)).values
spy = (1 + ret["SPY"].fillna(0)).cumprod()
bear = ((spy / spy.cummax() - 1).reindex(m.index) <= -0.2).values
spread = q["q75"] - q["q25"]
groups = {"全部月末": np.ones(len(m), bool), "衰退": rec, "非衰退": ~rec, "通胀高于 4%": yoy > 4, "通胀不高于 4%": yoy <= 4, "动荡": rough, "平静": ~rough, "熊市": bear, "非熊市": ~bear}  # fmt: skip
E.table(
    pd.DataFrame(
        {
            "月数": {k: int(v.sum()) for k, v in groups.items()},
            "中位接近度": {k: q["q50"].values[v].mean() for k, v in groups.items()},
            "高低差": {k: spread.values[v].mean() for k, v in groups.items()},
            "贴着高点的占比（%）": {k: share.values[v].mean() for k, v in groups.items()},
        }
    ),
    digits={"月数": 0, "中位接近度": 2, "高低差": 3},
)

# %% [markdown]
# ## 6. 手算一个月末
#
# 接近度 = 当天价格 ÷ 过去一年最高价。下面把这一只的两个数取出来除一下，再看它当天在全部基金里排在哪。
#
# **说明什么**：默认日期是 2020 年 3 月底，全市场刚大跌完：排在最前面的是跌得少的（医疗、必需消费、瑞士，还有中国和日本），排在最后的是油气类。这就是这张卡担心的“反弹时吃亏”。

# %%
t = month_end[month_end <= pd.Timestamp(MONTH_END)][-1]
past = dollars.loc[:t].tail(WINDOW)  # 按最近一天的股数折算的价格
today = near.loc[t].dropna()
print(
    f"{FUND}，{t.date()}：当天价格 {past.iloc[-1]:.2f}，过去 {WINDOW} 天最高 {past.max():.2f}（{past.idxmax().date()}）"
)
print(
    f"接近度 = {past.iloc[-1]:.2f} / {past.max():.2f} = {past.iloc[-1] / past.max():.3f}；上面整段算的是 {today.get(FUND, np.nan):.3f}"
)
print(
    f"当天有 {len(today)} 只基金有分数，{FUND} 从高到低排第 {int((today > today.get(FUND, np.nan)).sum()) + 1}"
)
order = today.sort_values(ascending=False)
pick = pd.concat([order.head(6), order.tail(6)])
E.table(pd.DataFrame({"接近度": pick}), digits={"接近度": 3}, caption="最高的 6 只和最低的 6 只")

# %% [markdown]
# ## 7. 研究里的一条检查，再算一遍：它是不是老熟人换了名字
#
# 直觉：每个月末把全部基金按接近度排一次名，再按动量、低波动、和股市的联动（**beta**：股市涨跌 1%，它跟着动多少）各排一次。两个排名越像，相关越接近 1。
#
# **怎么看**：线是每个月末的排名相关。表里“剩下自己的部分”是另外三个排名解释不掉的份额。
#
# **说明什么**：接近度大约一半像动量、一半像低波动，自己独有的部分不到一半。和手上已有的动量、低波动有很多重叠。

# %%
total = (1 + ret.fillna(0)).cumprod().where(close.notna())
mom = (total.shift(MOM_SKIP) / total.shift(WINDOW) - 1).where(near.notna())
calm = (1 / ret.rolling(63, min_periods=50).std()).where(near.notna())
beta = (
    ret.rolling(252, min_periods=126)
    .cov(ret["SPY"])
    .div(ret["SPY"].rolling(252, min_periods=126).var(), axis=0)
)
others = {"mom": mom, "calm": calm, "beta": beta.where(near.notna())}
corr = pd.DataFrame(
    {k: C.row_spearman(m, v.reindex(m.index)) for k, v in others.items()}
).dropna()
E.names(
    {"mom": "和动量", "calm": "和低波动", "beta": "和 beta"},
    colors={"mom": E.SLOTS[3], "calm": E.SLOTS[4], "beta": E.SLOTS[5]},
)
E.lines(corr, "每个月末：接近度排名和另外三个排名的相关", "排名相关", digits=2)
left = []
for t_ in corr.index:
    table = (
        pd.DataFrame({"near": m.loc[t_], **{k: v.loc[t_] for k, v in others.items()}})
        .dropna()
        .rank(pct=True)
    )
    A = np.column_stack([np.ones(len(table)), table[list(others)].to_numpy()])
    y = table["near"].to_numpy()
    res = y - A @ np.linalg.lstsq(A, y, rcond=None)[0]
    left.append(res.var() / y.var())
E.table(
    pd.DataFrame({"平均排名相关": corr.mean()}).rename(
        index={"mom": "和动量", "calm": "和低波动", "beta": "和 beta"}
    ),
    digits={"平均排名相关": 2},
)
print(f"剩下自己的部分 {np.mean(left):.2f}（{len(left)} 个月末的平均）")

# %% [markdown]
# ## 8. 创新高那天，成交有没有变多
#
# 这是研究里“持有人盯着高点”的痕迹。**异常成交额**：当天成交额比前 63 天的中位数高多少（用对数，0.1 大约是高一成）。大涨大跌的日子成交本来就多，所以按当天涨跌幅大小分成十组，组内比较。这里只看当天的成交，不看以后的价格。
#
# **怎么看**：每组两根柱：创新高的日子和其他日子。
#
# **说明什么**：涨跌很小的头两组是反过来的。从第三组起，同样幅度的日子里，创新高那天成交大多更多，涨跌越大差得越多。

# %%
dollar = close * panel["volume"].where(panel["volume"] > 0)
abn = np.log(dollar / dollar.rolling(63, min_periods=40).median().shift(1)).loc[FIRST:]
high = price > price.shift(1).rolling(WINDOW, min_periods=WINDOW).max()
fresh = C._fresh(high).loc[FIRST:]  # 前 21 天没创过新高，今天创了
size = ret.abs().loc[FIRST:].rank(pct=True)
group = np.ceil(size * 10).clip(1, 10)
cells = (
    pd.DataFrame({"abn": abn.stack(), "group": group.stack(), "fresh": fresh.stack()})
    .replace([np.inf, -np.inf], np.nan)
    .dropna()
)
bars = cells.groupby(["group", "fresh"])["abn"].mean().unstack()
bars = bars.set_axis([f"第{int(g)}组" for g in bars.index]).rename(
    columns={False: "other", True: "new"}
)[["new", "other"]]
E.names({"new": "创新高当天", "other": "其他日子"}, colors={"new": E.SLOTS[0], "other": E.GREY})
E.bars(bars, "异常成交额：按当天涨跌幅从小到大分十组", "对数差", digits=2)
print(
    f"创新高的 ETF·天 {int(cells['fresh'].sum()):,}，其他 {int((~cells['fresh'].astype(bool)).sum()):,}"
)

# %% [markdown]
# ## 9. 自己试
#
# - `FUND = "XLU"`（公用事业）对比 `"SMH"`（半导体）：谁更常贴着高点？
# - `WINDOW = 126`：改成半年高点，和动量的相关怎么变？
# - `MONTH_END = "2021-02-26"`：题材最热的时候，排在前面的是谁？
# - `NEAR_LINE = 0.95`：放宽“贴着高点”的线。
#
# 下面一格画任意几只基金的接近度，改 `PICK`。

# %%
PICK = ["SMH", "XLU", "KWEB"]
E.names({t: t for t in PICK})
E.lines(near[PICK].reindex(month_end).loc[FIRST:], "月末接近度", "接近度", digits=2)
