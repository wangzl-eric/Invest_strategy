# flake8: noqa: E402
"""IDEA-058, ETF form: skew of 18 ETFs, computed cell by cell from daily bars (G258). Description only."""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 爱“突然大跌”的资产，和爱“突然大涨”的资产：自己动手看偏度（IDEA-058，基金版）
#
# **问题**：股票、债券、信用债、通胀债、商品的基金里，过去一年最爱突然大跌的那些，和最爱突然大涨的那些，差别在哪里？
#
# **偏度**是一句话的意思：大涨和大跌哪一边更极端。负数表示偶尔的大跌比大涨狠，正数反过来。
#
# 这一本可以动手：改下面的参数，从那里往下按 Shift+Enter。之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。
#
# **翻一遍能看到三件事**（默认参数下）：
# 1. 整段数据里偏度最负的是新兴债（-1.97）和原油（-1.11），偏正的是短期国债（0.37）和高收益债（0.31）。
# 2. 大涨之后 5 天的成交量是平常的 1.84 倍，大跌之后是 2.02 倍：看不到“抢着买会大涨的东西”的痕迹。
# 3. 偏度排名和 63 天前比相关有 0.70，和 252 天前比只剩 0.20。

# %% [markdown]
# ## 1. 参数
# `FUND` 换基金（代号见第 2 节的表），`END` 只能往早改（最早大约到 `"2012-12-31"`），`WINDOW` 是算偏度看多少个交易日，`DAY` 是手算哪一天，`JUMP` 是几倍日常波动算“跳”，`AFTER` 是跳了之后看几天的成交量。

# %%
FUND = "USO"
END = "2025-09-30"
WINDOW = 252
DAY = "2020-12-31"
JUMP = 3
AFTER = 5

sys.path.insert(0, str(HERE))
import checks  # 这项研究自己的读数函数
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E
from knowledge.shared.eda.data import load_cash

END = min(END, "2025-09-30")
ctx = checks.build_context(END)
ret, logret = ctx.ret, ctx.logret
cash = load_cash(ret.index, clock=END)
excess = ret.sub(cash, axis=0)  # 现金利率之上的日收益

# %% [markdown]
# ## 2. 十八只基金整段的脾气
# 年收益是现金利率之上的简单年化；偏度和“超额峰度”（尾巴多厚，正态是零）用整段日收益的对数算，和研究一致（对数会把大跌拉长一点，所以比直接用百分比算出来的更偏负）；最差、最好那天写的是普通百分比。
# - **怎么看**：先看偏度的正负号，再看最差那一天有多大、发生在哪天。
# - **说明什么**：`CPER`（铜基金）最差的那天是一个已知的坏价格，第二天就弹回去了。一个坏点就能把偏度带偏，这正是偏度的弱点。

# %%
ZH = dict(SPY="美国大盘股", IWM="小盘股", EFA="发达股", EEM="新兴股", EWJ="日本股", SHY="短期国债", IEF="中期国债", TLT="长期国债", TIP="通胀保值债", LQD="公司债", HYG="高收益债", EMB="新兴债", GLD="黄金", SLV="白银", USO="原油", CPER="铜", DBA="农产品", GSG="商品篮子")  # fmt: skip
CLS = dict(equity="股票", rates="国债", inflation="通胀债", credit="信用债", commodity="商品")
E.names({**CLS, "up": "大涨之后", "down": "大跌之后", **ZH}, colors={FUND: "#1f3f77"})
info = pd.DataFrame({"类": {t: CLS[c] for t, c in ctx.classes.items()}, "第一天": ret.apply(lambda s: str(s.first_valid_index().date())), "年收益（%）": excess.mean() * 25200, "年波动（%）": ret.std() * 100 * 252**0.5, "偏度": logret.skew(), "超额峰度": logret.kurt(), "最差日（%）": ret.min() * 100, "哪天差": ret.idxmin().dt.strftime("%Y-%m-%d"), "最好日（%）": ret.max() * 100, "哪天好": ret.idxmax().dt.strftime("%Y-%m-%d")})  # fmt: skip
E.table(info.sort_values("偏度"), digits={"偏度": 2})

# %% [markdown]
# ## 3. 这是什么东西：一只基金拿到底
# - **怎么看**：含分红的累计倍数，起点是一。灰色竖条是美国经济衰退。
# - **说明什么**：同样叫“资产”，有的常年向上，有的常年向下（原油基金要不断换期货合约，换月会磨掉钱）。


# %%
def held(code):
    w = (1 + ret[code].dropna()).cumprod()
    E.lines(w.to_frame(code), f"{ZH[code]}（{code}）：期末是起点的 {w.iloc[-1]:.2f} 倍", "倍数", digits=2)  # fmt: skip


held(FUND)

# %% [markdown]
# ## 4. 分布：尾巴有多厚，歪向哪边
# - **怎么看**：柱子是实际的天数，黑线是一样平均、一样宽的正态分布该有的天数。纵轴是对数刻度，两头稀少的天才看得见。
# - **说明什么**：黑线到不了的地方还有柱子，就是正态分布认为几乎不会发生的日子。哪边伸得远，偏度就是那个符号。


# %%
def spread(code):
    x = ret[code].dropna() * 100
    edges = np.linspace(x.min(), x.max(), 81)
    mid, width = (edges[:-1] + edges[1:]) / 2, edges[1] - edges[0]
    want = len(x) * width * np.exp(-0.5 * ((mid - x.mean()) / x.std()) ** 2) / (x.std() * (2 * np.pi) ** 0.5)  # fmt: skip
    fig = go.Figure(go.Bar(x=mid, y=np.histogram(x, edges)[0], name="实际", marker_color="#1f3f77"))  # fmt: skip
    fig.add_scatter(x=mid, y=np.where(want >= 0.5, want, np.nan), name="正态分布", mode="lines", line=dict(color=E.INK))  # fmt: skip
    title = f"{ZH[code]}：偏度 {logret[code].skew():.2f}；最差 {x.min():.1f}%（{x.idxmin():%Y-%m-%d}），最好 {x.max():.1f}%"
    fig.update_layout(title=title, xaxis_title="当日收益（%）", yaxis_title="天数（对数）", yaxis_type="log", template="plotly_white", height=380)  # fmt: skip
    fig.show()


spread(FUND)

# %% [markdown]
# ## 5. 什么时候一起跌
# 每一类取类内基金的简单平均（现金利率之上），再放大或缩小到一年波动 10% 才好比（用整段数据算一个倍数，只为展示）。从五类都有数据的月份起。
# - **怎么看**：第一张图是离前一个最高点差多少。第二张是相关系数，右边只算美股最差的那一成月份。
# - **说明什么**：看右边哪些格子变深：股市大跌时，跟着一起跌的是谁，反着走的是谁。

# %%
month = lambda s: (1 + s).resample("ME").prod(min_count=1) - 1  # noqa: E731
daily = pd.DataFrame({c: excess[[t for t in ret if ctx.classes[t] == c]].mean(axis=1, skipna=True) for c in CLS})  # fmt: skip
cls_m = month(daily).loc["2008-01-01":].dropna()
cls_m = cls_m * (0.10 / (cls_m.std() * 12**0.5))
wealth = (1 + cls_m).cumprod()
E.lines((wealth / wealth.cummax() - 1) * 100, "同样一年波动 10%：五类各自从高点回落多少", "%", digits=1)
spy = month(excess["SPY"]).reindex(cls_m.index)
bad = spy <= spy.quantile(0.10)
E.heat([("全部月份", cls_m.corr()), ("美股最差的月份", cls_m[bad].corr())], "股市大跌的月份里，五类之间的相关", digits=2, limit=1)  # fmt: skip
print(f"共 {len(cls_m)} 个月，其中美股最差的月份 {int(bad.sum())} 个")

# %% [markdown]
# ## 6. 不同状态下的平均月收益
# 只按“那个月是什么状态”分组求平均，单位是百分之几一个月，波动口径同上一节。衰退是美国经济研究局事后认定的。
# - **怎么看**：一行一个状态，最后一列是月数。
# - **说明什么**：比较股票、信用债那两列和国债那一列在衰退和熊市里的符号。月数少的行不要当真。

# %%
months = cls_m.index.to_period("M")
rec = np.zeros(len(cls_m), bool)
for _, c in X.nber_cycles().iterrows():
    rec |= (months > c["peak"]) & (months <= c["trough"])
cpi = E.monthly(E.fred("CPIAUCSL", end=END)).pct_change(12).reindex(months).to_numpy() * 100  # fmt: skip
flag = ctx.regimes.groupby(ctx.regimes.index.to_period("M")).mean()
any_day = ctx.regimes.groupby(ctx.regimes.index.to_period("M")).max()
bear = flag["equity_bear"].reindex(months).fillna(0).to_numpy() > 0.5
spike = any_day["vol_spike"].reindex(months).fillna(0).to_numpy() > 0
states = {"衰退": rec, "不衰退": ~rec, "通胀高于 3%": cpi > 3, "通胀不高于 3%": cpi <= 3, "股市处在熊市": bear, "股市不在熊市": ~bear, "当月出现过波动突增": spike, "当月没有": ~spike}  # fmt: skip
rows = {k: {**(cls_m[np.asarray(v)].mean() * 100).rename(CLS).to_dict(), "月数": int(np.sum(v))} for k, v in states.items()}  # fmt: skip
E.table(pd.DataFrame(rows).T.astype({"月数": int}), digits=2)

# %% [markdown]
# ## 7. 卡片的信号：过去一年的偏度这些年长什么样
# 信号是偏度取负号，再在十八只之间排名：过去越爱突然大跌，排得越高。
# - **怎么看**：第一张图是 `FUND` 和美股过去 `WINDOW` 天的偏度。第二张是每只基金有多少日子排在信号最高的三分之一。第三张是排名和从前比有多像。
# - **说明什么**：台阶状的突然跳动，多半是一个极端日子进出计算窗口。第三张图里隔得越久越不像，说明排名不是固定名单。

# %%
skew = logret.rolling(WINDOW, min_periods=WINDOW * 200 // 252).skew()
E.lines(
    skew[list(dict.fromkeys([FUND, "SPY"]))].dropna(),
    f"过去 {WINDOW} 个交易日的偏度",
    "偏度",
    digits=2,
)
place = (-skew).rank(axis=1, pct=True)
top = ((place > 2 / 3).sum() / place.notna().sum() * 100).sort_values(ascending=False)
E.bars(top.rename(index=ZH).to_frame("日子占比"), "排在信号最高三分之一的日子占比", "%", digits=0)
keep = checks.P.rank_persistence(-skew, lags=(21, 63, 126, 252))["mean_rank_corr"]
E.bars(keep.rename(index=lambda k: f"{k} 天").to_frame("排名相关"), f"和 63 个交易日前比，排名的平均相关是 {keep[63]:.2f}", "相关系数", digits=2)  # fmt: skip

# %% [markdown]
# ## 8. 手算一天
# 取 `DAY` 之前 `WINDOW` 个日收益（用对数收益，和研究一致）：每天减去平均、除以标准差、立方，加起来，再乘一个小样本修正。
# 立方让大的日子占很大分量，所以最后一行看最大的一天占了多少。

# %%
r = logret[FUND].loc[:DAY].dropna().iloc[-WINDOW:]
n, mean, sd = len(r), r.mean(), r.std()
cubes = ((r - mean) / sd) ** 3
mine = n / ((n - 1) * (n - 2)) * cubes.sum()
peers = (-skew.loc[: r.index[-1]].iloc[-1]).dropna()
print(
    f"{r.index[0]:%Y-%m-%d} 到 {r.index[-1]:%Y-%m-%d} 共 {n} 天，日均 {mean:.4%}，标准差 {sd:.3%}"
)
print(
    f"偏度 = {n} / ({n - 1} × {n - 2}) × 立方和 {cubes.sum():.1f} = {mine:.3f}；软件直接算 {r.skew():.3f}"
)
print(
    f"信号 = 负的偏度 = {-mine:+.3f}；{len(peers)} 只里从高到低排第 {int(peers.rank(ascending=False)[FUND])}"
)
size = (r - mean).abs() ** 3
print(f"最大的一天是 {size.idxmax():%Y-%m-%d}（对数收益 {r[size.idxmax()]:+.1%}），占立方绝对值总和的 {size.max() / size.sum():.0%}")  # fmt: skip

# %% [markdown]
# ## 9. 复算一项检查：大涨之后，大家抢着买吗
# 卡片的故事是：喜欢“彩票”的人看到大涨会追进来，成交量应该放大。这里把十八只基金所有的大涨日和大跌日合在一起看成交量。
# “异常成交量”是当天成交量除以之前 63 天的中位数，1 表示和平常一样。
# - **怎么看**：横轴是跳的当天和之后第几天，两种柱子分别是大涨之后和大跌之后。
# - **说明什么**：故事成立，应当是大涨那根更高。实际是大跌之后的成交量更大。

# %%
vol = ctx.panel["volume"].where(ctx.panel["volume"] > 0)
sigma = ret.rolling(252, min_periods=126).std().shift(1)  # 当天就知道的日常波动
abn = vol / vol.rolling(63, min_periods=40).median().shift(1)
jumps = {"up": ret > JUMP * sigma, "down": ret < -JUMP * sigma}
path = pd.DataFrame({k: {f"第 {d} 天": abn.shift(-d)[j].stack().mean() for d in range(AFTER + 1)} for k, j in jumps.items()})  # fmt: skip
E.bars(path, f"超过 {JUMP} 倍日常波动的日子之后的异常成交量", "倍", digits=2)
after = abn[::-1].rolling(AFTER, min_periods=AFTER).mean()[::-1].shift(-1)  # 之后几天的平均
a, b = (after[jumps[k]].stack().dropna() for k in ("up", "down"))
t = (a.mean() - b.mean()) / np.sqrt(a.var() / len(a) + b.var() / len(b))
print(f"大涨 {len(a)} 次，之后 {AFTER} 天平均 {a.mean():.2f} 倍；大跌 {len(b)} 次，{b.mean():.2f} 倍；相差 {a.mean() - b.mean():+.2f}（t 值 {t:.1f}）")  # fmt: skip

# %% [markdown]
# ## 10. 自己试
# 把代号换成 `"SPY"`、`"TLT"`、`"HYG"` 或 `"GLD"`，只跑这一格；或者改第 1 节的参数从头跑。

# %%
spread("HYG")
held("HYG")
