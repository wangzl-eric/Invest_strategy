# flake8: noqa: E402
"""IDEA-058, futures form: skew of the CME roots, computed cell by cell (G258). CME settles: built with --no-run."""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 哪种期货爱“突然大涨”，哪种爱“突然大跌”？自己动手看偏度（IDEA-058）
#
# **这一本存的时候没有带结果：点一次“全部运行”就会填满。** 因为期货结算价是交易所数据，不能放进公开的副本。
#
# **问题**：在同一类期货里（商品、股指、国债、外汇），过去一年最爱突然大跌的那些，和最爱突然大涨的那些，有什么不一样？
#
# **偏度**是一句话的意思：大涨和大跌哪一边更极端。负数表示偶尔的大跌比大涨狠，正数反过来。
#
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。

# %% [markdown]
# ## 1. 参数
# `MARKET` 换品种（代号见第 2 节的表），`END` 只能往早改（最早大约到 `"2013-12-31"`），`WINDOW` 是算偏度看多少个交易日，`DAY` 是手算哪个月末，`LAG_MONTHS` 是和几个月前比排名，`COT_DAYS` 是持仓周报晚几天可见。第一次读数据要等一会儿。

# %%
MARKET = "CL"
END = "2025-09-30"
WINDOW = 252
DAY = "2020-12-31"
LAG_MONTHS = 12
COT_DAYS = 7

sys.path.insert(0, str(HERE))
import checks  # 这项研究自己的读数函数
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

END = min(END, "2025-09-30")
ctx = checks.build_context(END)
ROOTS, MIN_OBS = checks.ROOTS, WINDOW * 230 // 252

# %% [markdown]
# ## 2. 这些期货，以及它们整段的脾气
# 表里是每个品种整段日收益：一年波动多大、偏度、尾巴多厚（超额峰度，正态是零）、最差和最好的一天。期货收益本身就是现金利率之上的收益。
# - **怎么看**：先看偏度那一列的正负号，再看最差那一天有多大、发生在哪天。
# - **说明什么**：同一类里的品种脾气也不一样，所以才能在类内排名。

# %%
ZH = dict(CL="WTI原油", NG="天然气", HO="取暖油", RB="汽油", BZ="布伦特原油", GC="黄金", SI="白银", HG="铜", PL="铂", PA="钯", ZC="玉米", ZS="大豆", ZW="小麦", ZM="豆粕", ZL="豆油", ZO="燕麦", ZR="稻米", LE="活牛", HE="瘦肉猪", GF="架子牛", ES="标普500", NQ="纳指100", YM="道指", EMD="美股中盘", NKD="日经", ZT="美债2年", ZF="美债5年", ZN="美债10年", ZB="美债长期", UB="美债超长")  # fmt: skip
ZH.update({"6E": "欧元", "6J": "日元", "6B": "英镑", "6A": "澳元", "6C": "加元", "6S": "瑞郎", "6N": "纽元", "6M": "墨西哥比索"})  # fmt: skip
CLS = dict(commodity="商品", equity="股指", rates="国债", fx="外汇")
E.names({**CLS, "small": "小交易者", "spec": "投机机构", **ZH}, colors={MARKET: "#1f3f77"})
ret = ctx.ret
info = pd.DataFrame({"类": {r: CLS[ctx.classes[r]] for r in ROOTS}, "第一天": ret.apply(lambda s: str(s.first_valid_index().date())), "年波动（%）": ret.std() * 100 * 252**0.5, "偏度": ret.skew(), "超额峰度": ret.kurt(), "最差日（%）": ret.min() * 100, "哪天差": ret.idxmin().dt.strftime("%Y-%m-%d"), "最好日（%）": ret.max() * 100, "哪天好": ret.idxmax().dt.strftime("%Y-%m-%d")}).rename(index=ZH)  # fmt: skip
E.table(info.sort_values(["类", "偏度"]), digits={"偏度": 2})

# %% [markdown]
# ## 3. 这是什么东西：一直拿着一种期货
# 快到期就换到下一个合约，收益连起来，从一开始算累计倍数。
# - **怎么看**：纵轴是倍数，起点是一。灰色竖条是美国经济衰退。
# - **说明什么**：拿着期货赚多少，和商品现货价格涨多少不是一回事。


# %%
def held(code):
    w = (1 + ret[code].dropna()).cumprod()
    E.lines(w.to_frame(code), f"{ZH[code]}：一直拿着，期末是起点的 {w.iloc[-1]:.2f} 倍", "倍数", digits=2)  # fmt: skip


held(MARKET)

# %% [markdown]
# ## 4. 分布：尾巴有多厚，歪向哪边
# - **怎么看**：柱子是实际的天数，黑线是一样平均、一样宽的正态分布该有的天数。纵轴是对数刻度，两头稀少的天才看得见。
# - **说明什么**：黑线到不了的地方还有柱子，就是正态分布认为几乎不会发生的日子。左右哪边伸得远，偏度就是那个符号。


# %%
def spread(code):
    x = ret[code].dropna() * 100
    edges = np.linspace(x.min(), x.max(), 81)
    mid, width = (edges[:-1] + edges[1:]) / 2, edges[1] - edges[0]
    want = len(x) * width * np.exp(-0.5 * ((mid - x.mean()) / x.std()) ** 2) / (x.std() * (2 * np.pi) ** 0.5)  # fmt: skip
    fig = go.Figure(go.Bar(x=mid, y=np.histogram(x, edges)[0], name="实际", marker_color="#1f3f77"))  # fmt: skip
    fig.add_scatter(x=mid, y=np.where(want >= 0.5, want, np.nan), name="正态分布", mode="lines", line=dict(color=E.INK))  # fmt: skip
    title = f"{ZH[code]}：偏度 {x.skew():.2f}；最差 {x.min():.1f}%（{x.idxmin():%Y-%m-%d}），最好 {x.max():.1f}%"
    fig.update_layout(title=title, xaxis_title="当日收益（%）", yaxis_title="天数（对数）", yaxis_type="log", template="plotly_white", height=380)  # fmt: skip
    fig.show()


spread(MARKET)

# %% [markdown]
# ## 5. 什么时候一起跌
# 每一类取类内品种的简单平均，再放大或缩小到一年波动 10% 才好比（用整段数据算一个倍数，只为展示）。
# - **怎么看**：第一张图是离前一个最高点差多少。第二张是相关系数，右边只算美股最差的那一成月份。
# - **说明什么**：看右边的格子比左边深还是浅：股市大跌时，哪一类跟着走，哪一类不跟。

# %%
daily = pd.DataFrame({c: ret[[r for r in ROOTS if ctx.classes[r] == c]].mean(axis=1) for c in CLS})  # fmt: skip
month = lambda s: (1 + s).resample("ME").prod(min_count=1) - 1  # noqa: E731
cls_m = month(daily).loc["2010-07-01":].dropna()
cls_m = cls_m * (0.10 / (cls_m.std() * 12**0.5))
wealth = (1 + cls_m).cumprod()
E.lines((wealth / wealth.cummax() - 1) * 100, "同样一年波动 10%：四类各自从高点回落多少", "%", digits=1)
es = month(ret["ES"]).reindex(cls_m.index)
bad = es <= es.quantile(0.10)
E.heat([("全部月份", cls_m.corr()), ("美股最差的月份", cls_m[bad].corr())], "股市大跌的月份里，四类之间的相关", digits=2, limit=1)  # fmt: skip
print(f"共 {len(cls_m)} 个月，其中美股最差的月份 {int(bad.sum())} 个")

# %% [markdown]
# ## 6. 不同状态下的平均月收益
# 只按“那个月是什么状态”分组求平均，单位是百分之几一个月，波动口径同上一节。衰退是美国经济研究局事后认定的。
# - **怎么看**：一行一个状态，最后一列是月数。
# - **说明什么**：衰退在这段数据里只有很短的一次，那一行不能当规律。

# %%
months = cls_m.index.to_period("M")
rec = np.zeros(len(cls_m), bool)
for _, c in X.nber_cycles().iterrows():
    rec |= (months > c["peak"]) & (months <= c["trough"])
cpi = E.monthly(E.fred("CPIAUCSL", end=END)).pct_change(12).reindex(months).to_numpy() * 100  # fmt: skip
bear = ctx.in_state["equity_bear"].reindex(months).fillna(False).to_numpy(bool)
spike = ctx.any_day["vol_spike"].reindex(months).fillna(False).to_numpy(bool)
states = {"衰退": rec, "不衰退": ~rec, "通胀高于 3%": cpi > 3, "通胀不高于 3%": cpi <= 3, "股市处在熊市": bear, "股市不在熊市": ~bear, "当月出现过波动突增": spike, "当月没有": ~spike}  # fmt: skip
rows = {k: {**(cls_m[np.asarray(v)].mean() * 100).rename(CLS).to_dict(), "月数": int(np.sum(v))} for k, v in states.items()}  # fmt: skip
E.table(pd.DataFrame(rows).T.astype({"月数": int}), digits=2)

# %% [markdown]
# ## 7. 卡片的信号：过去一年的偏度，类内排名
# 信号是偏度取负号：过去越爱突然大跌，分越高。然后只在同一类里排名：分最高的权重最大、是正数，最低的是负数，中间的接近零。
# - **怎么看**：第一张图是 `MARKET` 和它那一类中位数的偏度。第二张是同类每个品种有多少月份排在类内最高的三分之一。
# - **说明什么**：如果排名只是固定名单，第二张图会非常两极。

# %%
skew_d = pd.DataFrame({r: ctx.roots[r].ret.rolling(WINDOW, min_periods=MIN_OBS).skew() for r in ROOTS})  # fmt: skip
skew_m = checks._month_end(skew_d, ctx.sessions)
rank = checks.within_class_rank(-skew_m, ctx.classes)
rank = rank[rank.notna().sum(axis=1) >= checks.MIN_SCORED]
mates = [r for r in ROOTS if ctx.classes[r] == ctx.classes[MARKET]]
two = pd.DataFrame({MARKET: skew_d[MARKET], ctx.classes[MARKET]: skew_d[mates].median(axis=1)})  # fmt: skip
E.lines(two.dropna(), f"{ZH[MARKET]} 过去 {WINDOW} 个交易日的偏度，和同类中位数", "偏度", digits=2)
top = ((rank >= 1 / 6).sum() / rank.notna().sum() * 100).sort_values(ascending=False)
E.bars(
    top[top.index.isin(mates)].rename(index=ZH).to_frame("月份占比"),
    f"{CLS[ctx.classes[MARKET]]}这一类：排在类内最高三分之一的月份占比",
    "%",
    digits=0,
)

# %% [markdown]
# ## 8. 手算一个月末
# 取 `DAY` 那个月末之前的一段日收益，自己算一遍偏度：每天减去平均、除以标准差、立方，加起来，再乘一个小样本修正。
# 立方让大的日子占很大分量，所以最后一行看最大的一天占了多少。

# %%
day = (pd.Timestamp(DAY) + pd.offsets.MonthEnd(0)).to_period("M")
r = ctx.roots[MARKET].ret.loc[: ctx.ends[day]].iloc[-WINDOW:]
n, mean, sd = len(r), r.mean(), r.std()
cubes = ((r - mean) / sd) ** 3
mine = n / ((n - 1) * (n - 2)) * cubes.sum()
peers = (-skew_m.loc[day, mates]).dropna()
place = int(peers.rank()[MARKET])
print(
    f"{r.index[0]:%Y-%m-%d} 到 {r.index[-1]:%Y-%m-%d} 共 {n} 天，日均 {mean:.4%}，标准差 {sd:.3%}"
)
print(
    f"偏度 = {n} / ({n - 1} × {n - 2}) × 立方和 {cubes.sum():.1f} = {mine:.3f}；软件直接算 {r.skew():.3f}"
)
print(f"信号 = 负的偏度 = {-mine:+.3f}；同类 {len(peers)} 个里从低到高排第 {place}")
print(f"类内权重 = ({place} - ({len(peers)} + 1) / 2) / ({len(peers)} - 1) = {(place - (len(peers) + 1) / 2) / (len(peers) - 1):+.3f}")  # fmt: skip
size = (r - mean).abs() ** 3
print(f"最大的一天是 {size.idxmax():%Y-%m-%d}（{r[size.idxmax()]:+.1%}），占立方绝对值总和的 {size.max() / size.sum():.0%}")  # fmt: skip

# %% [markdown]
# ## 9. 复算一项检查：偏度是不是一种长期脾气
# 把这个月末的类内排名和几个月前的比。相关接近一，表示名单几乎不变；接近零，表示早就换了人。
# - **怎么看**：横轴是隔了几个月。隔得短时两段数据大部分重叠，相关高是机械的。
# - **说明什么**：要看隔满十二个月（两段不重叠）那一根。它低，说明“某品种天生爱大跌”这个说法站得不牢。

# %%
lags = sorted({1, 3, 6, 12, 24, LAG_MONTHS})
auto = pd.Series({f"{k} 个月": checks.rank_autocorr(rank, k).mean() for k in lags})
E.bars(auto.to_frame("排名相关"), f"隔 {LAG_MONTHS} 个月：类内排名的平均相关是 {auto[f'{LAG_MONTHS} 个月']:.2f}", "相关系数", digits=2)  # fmt: skip

# %% [markdown]
# ## 10. 复算另一项检查：爱大涨的商品，是小交易者在拿吗
# 卡片的故事是：喜欢“彩票”的小交易者追捧爱突然大涨的品种。美国商品期货委员会的周报里能看到十种商品上小交易者和投机机构的净多头占比。
# - **怎么看**：纵轴是每个月末在这些商品上，偏度和净多头占比的排名相关，按年平均。故事成立应当是正的。
# - **说明什么**：线长期在零下方，就是反过来的：净多头更多压在爱大跌的品种上。

# %%
checks.USE_LAG = pd.Timedelta(days=COT_DAYS)
cot = checks._cot_share(ctx.clock)
names = list(checks.COT.values())
ends = ctx.ends.reindex(rank.index)
shares = {k: checks._at_month_ends(v, ends)[names] for k, v in (("small", cot.small), ("spec", cot.spec))}  # fmt: skip
link = pd.DataFrame({k: checks._monthly_corr(skew_m.loc[rank.index, names], v, min_names=8) for k, v in shares.items()})  # fmt: skip
year = link.groupby(link.index.year).mean()
year.index = pd.to_datetime([f"{y}-06-30" for y in year.index])
E.lines(year, "偏度和净多头占比的相关（按年平均）", "相关系数", digits=2)
print(
    f"共 {len(link)} 个月；中位数：小交易者 {link['small'].median():+.2f}，投机机构 {link['spec'].median():+.2f}"
)
E.table(pd.DataFrame({"偏度中位数": skew_m.loc[rank.index, names].median(), "小交易者净多（%）": shares["small"].median() * 100, "投机机构净多（%）": shares["spec"].median() * 100}).rename(index=ZH), digits={"偏度中位数": 2})  # fmt: skip

# %% [markdown]
# ## 11. 自己试
# 把代号换成 `"NG"`、`"GC"`、`"ES"` 或 `"6J"`，只跑这一格；或者改第 1 节的 `MARKET` 从头跑。

# %%
spread("NG")
held("NG")
