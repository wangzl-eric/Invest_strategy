# flake8: noqa: E402
"""IDEA-065: the first two futures contracts of eight commodities, cell by cell (G258). CME: built with --no-run."""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 同一种商品，近的合约和远的合约，谁涨得多？自己动手看（IDEA-065）
#
# **这一本存的时候没有带结果：点一次“全部运行”就会填满。** 因为里面都是交易所的期货结算价，不能放进公开的副本。
#
# **问题**：过去一年里，最近的合约比第二近的合约多涨（或多跌）了多少，是不是留下了“有人急着在某个交割月买卖、接盘的人不够”的痕迹？
#
# 之后的收益不在这里看：那是算次数的检验。这张卡写过的检验没有跑过。

# %% [markdown]
# ## 1. 参数
# `MARKET` 换品种：`"CL"` 原油、`"NG"` 天然气、`"GC"` 黄金、`"SI"` 白银、`"HG"` 铜、`"ZC"` 玉米、`"ZS"` 大豆、`"ZW"` 小麦。
# `END` 只能往早改（最早大约到 `"2013-12-31"`），`WINDOW` 是分数回看多少个交易日，`DAY` 是手算哪一天，`ROLL_DAYS` 是第 9 节看换月前多少个交易日。

# %%
MARKET = "CL"
END = "2025-09-30"
WINDOW = 252
DAY = "2020-06-30"
ROLL_DAYS = 20

sys.path.insert(0, str(HERE))
import checks  # 这项研究自己的读数函数
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E
from knowledge.shared.eda.data import load_cash, load_etf_panel

END = min(END, "2025-09-30")
ctx = checks.build_context(END)
ROOTS = checks.ROOTS
MIN_DAYS = WINDOW * 230 // 252  # 窗口里至少要有这么多天两条腿都有价

# %% [markdown]
# ## 2. 这是什么东西：两条“腿”
# 期货有很多到期月份。**近腿**是一直拿着最近的那个合约、到期前换下一个；**次腿**是一直拿第二近的。
# 两条腿是同一种东西，价格通常一起走。它们的差别来自某个交割月的供求。
# - **怎么看**：第一张是两条腿各自的累计倍数。第二张是近腿倍数除以次腿倍数。
# - **说明什么**：第二张线往上，说明这段时间拿近的比拿远的划算；往下则相反。

# %%
ZH = dict(CL="原油", NG="天然气", GC="黄金", SI="白银", HG="铜", ZC="玉米", ZS="大豆", ZW="小麦")  # fmt: skip
GROUP = dict(CL="能源", NG="能源", GC="金属", SI="金属", HG="金属", ZC="农产品", ZS="农产品", ZW="农产品")  # fmt: skip
E.names({**ZH, "r1": "近腿", "r2": "次腿", "score": "基差动量分数", "mom": "一年动量", "SPY": "美股"}, colors={"r1": "#1f3f77", "r2": "#d9822b", "score": "#1f3f77", "mom": "#9aa0a6", MARKET: "#1f3f77"})  # fmt: skip
x = ctx.roots[MARKET]
both = x.r1.notna() & x.r2.notna()
legs = pd.DataFrame({"r1": x.r1[both], "r2": x.r2[both]})
wealth = (1 + legs).cumprod()
E.lines(wealth, f"{ZH[MARKET]}：近腿期末 {wealth['r1'].iloc[-1]:.2f} 倍，次腿 {wealth['r2'].iloc[-1]:.2f} 倍", "倍数", digits=2)  # fmt: skip
E.lines((wealth["r1"] / wealth["r2"]).to_frame(MARKET), "近腿累计除以次腿累计", "倍数", digits=3)  # fmt: skip

# %% [markdown]
# ## 3. 八个品种的脾气
# “两腿之差”就是近腿当天收益减次腿当天收益。
# - **怎么看**：比较近腿的波动和两腿之差的波动；最后一列是两条腿同时有价的天数占比。
# - **说明什么**：两腿之差比价格本身小得多：能源里还看得见，黄金、白银几乎是零。最后一列低的品种，分数常常算不出来。

# %%
d = ctx.d
m = ctx.r1_m
info = pd.DataFrame({"类": GROUP, "近腿年波动（%）": m.std() * 100 * 12**0.5, "两腿之差年波动（%）": d.std() * 100 * 252**0.5, "近腿月偏度": m.skew(), "最差月（%）": m.min() * 100, "哪个月": m.idxmin().astype(str), "最好月（%）": m.max() * 100, "是哪个月": m.idxmax().astype(str), "两腿都有价的天数占比（%）": d.notna().mean() * 100}).rename(index=ZH)  # fmt: skip
E.table(info, digits={"近腿月偏度": 2})

# %% [markdown]
# ## 4. 分布：两腿之差平时很小，偶尔很大
# - **怎么看**：柱子是实际的天数，黑线是一样平均、一样宽的正态分布该有的天数。纵轴用对数。
# - **说明什么**：两腿之差的图比价格那张“尖得多”：大多数日子几乎为零，少数日子远远超出黑线。分数里装的就是这些东西。


# %%
def spread(code, what):
    one = ctx.roots[code]
    s = one.r1 if what == "近腿" else one.r1 - one.r2
    s = s.dropna() * 100
    edges = np.linspace(s.min(), s.max(), 61)
    mid, width = (edges[:-1] + edges[1:]) / 2, edges[1] - edges[0]
    want = len(s) * width * np.exp(-0.5 * ((mid - s.mean()) / s.std()) ** 2) / (s.std() * (2 * np.pi) ** 0.5)  # fmt: skip
    count = np.histogram(s, edges)[0]
    fig = go.Figure(go.Bar(x=mid, y=count, name="实际", marker_color="#1f3f77"))  # fmt: skip
    fig.add_scatter(
        x=mid,
        y=np.where(want >= 0.3, want, np.nan),
        name="正态分布",
        mode="lines",
        line=dict(color=E.INK),
    )
    fig.update_layout(title=f"{ZH[code]} {what}日收益：偏度 {s.skew():.2f}，最差 {s.min():.1f}%，最好 {s.max():.1f}%", xaxis_title="当日（%）", yaxis=dict(title="天数（对数）", type="log", range=[-0.5, np.log10(count.max()) + 0.3]), template="plotly_white", height=360)  # fmt: skip
    fig.show()
    ends = pd.concat([s.nsmallest(5), s.nlargest(5)])
    E.table(pd.DataFrame({"日期": ends.index.strftime("%Y-%m-%d"), f"{what}（%）": ends.to_numpy()}, index=["最差"] * 5 + ["最好"] * 5), digits=2)  # fmt: skip


spread(MARKET, "近腿")
spread(MARKET, "两腿之差")

# %% [markdown]
# ## 5. 什么时候一起跌
# 每一类取类内品种近腿收益的简单平均，再放大或缩小到一年波动 10% 才好比（用整段数据算一个倍数，只为展示）。
# - **怎么看**：第一张图是离前一个最高点差多少。第二张是相关系数，右边只算美股最差的那一成月份。
# - **说明什么**：看股市大跌时，几类商品是不是挤到一起。

# %%
base = m.dropna()
cls_m = pd.DataFrame({g: base[[r for r in ROOTS if GROUP[r] == g]].mean(axis=1) for g in dict.fromkeys(GROUP.values())})  # fmt: skip
months = cls_m.index
cls_m = cls_m * (0.10 / (cls_m.std() * 12**0.5))
cls_m.index = months.to_timestamp(how="end")
level = (1 + cls_m).cumprod()
E.lines((level / level.cummax() - 1) * 100, "同样一年波动 10%：三类商品各自从高点回落多少", "%", digits=1)
spy = load_etf_panel(["SPY"], clock=END)["ret"]["SPY"].dropna()
extra = spy - load_cash(spy.index, clock=END)  # 现金利率之上
spy_m = checks._monthly(extra, "prod").reindex(months)
spy_m.index = cls_m.index
two = cls_m.assign(SPY=spy_m * (0.10 / (spy_m.std() * 12**0.5)))
bad = spy_m <= spy_m.quantile(0.10)
E.heat([("全部月份", two.corr()), ("美股最差的月份", two[bad].corr())], "股市大跌的月份里，三类商品和美股的相关", digits=2, limit=1)  # fmt: skip
print(f"共 {len(two)} 个月，其中美股最差的月份 {int(bad.sum())} 个")

# %% [markdown]
# ## 6. 不同状态下
# 按“那个月是什么状态”分组。左边几列是三类商品的平均月收益（百分之几一个月，口径同上一节），
# “两腿之差的大小”是当月八个品种两腿之差（取正数）的平均。
# - **怎么看**：一行一个状态，最后一列是月数。
# - **说明什么**：卡片担心后来两腿之差会变小；看最后两行是变大还是变小。

# %%
periods = cls_m.index.to_period("M")
rec = np.zeros(len(cls_m), bool)
for _, c in X.nber_cycles().iterrows():
    rec |= (periods > c["peak"]) & (periods <= c["trough"])
cpi = E.monthly(E.fred("CPIAUCSL", end=END)).pct_change(12).reindex(periods).to_numpy() * 100  # fmt: skip
state = (
    lambda k: ctx.in_state[k].reindex(periods).fillna(False).to_numpy(bool)
)  # noqa: E731
size = ctx.d_m.abs().mean(axis=1).reindex(periods).to_numpy() * 100
states = {"衰退": rec, "不衰退": ~rec, "通胀高于 3%": cpi > 3, "通胀不高于 3%": cpi <= 3, "股市处在熊市": state("equity_bear"), "股市不在熊市": ~state("equity_bear"), "2021 年以前": ~state("post_2021"), "2021 年起": state("post_2021")}  # fmt: skip
rows = {k: {**(cls_m[np.asarray(v)].mean() * 100).to_dict(), "两腿之差的大小（%）": np.nanmean(size[np.asarray(v)]), "月数": int(np.sum(v))} for k, v in states.items()}  # fmt: skip
E.table(pd.DataFrame(rows).T.astype({"月数": int}), digits=2)

# %% [markdown]
# ## 7. 卡片的信号：基差动量分数
# 分数 = 过去 `WINDOW` 个交易日近腿累计收益 − 同样那些天次腿累计收益。只有两条腿都有价的天数够多才算。
# - **怎么看**：第一张是 `MARKET` 的分数，第二张是它自己的一年价格动量，第三张是这个月的排名和几个月前有多像。
# - **说明什么**：分数和动量不是一回事。隔一个月排名很像，隔一年就几乎没关系了。白银和铜因为缺价，常常没有分数。
# - 原油在二零二一年四月有一根很高的尖峰，不是当时出了什么事：一年的窗口刚好从二零二零年四月油价崩盘的低点算起，之后的反弹全算进去了。


# %%
def score_of(one):
    ok = one.r1.notna() & one.r2.notna()
    total = lambda r: np.expm1(
        np.log1p(r.where(ok, 0.0).fillna(0.0)).rolling(WINDOW).sum()
    )  # noqa: E731
    return (total(one.r1) - total(one.r2)).where(ok.astype(float).rolling(WINDOW).sum() >= MIN_DAYS)  # fmt: skip


daily = pd.DataFrame({r: score_of(ctx.roots[r]) for r in ROOTS})
S = pd.DataFrame({r: checks._month_end(daily[r].loc[ctx.roots[r].r1.index]) for r in ROOTS})  # fmt: skip
mom = ctx.daily[MARKET]["mom"]
own = daily[MARKET].dropna().to_frame("score") * 100
if len(own):
    E.lines(own, f"{ZH[MARKET]}：基差动量分数", "%", digits=1)
else:
    print(f"{ZH[MARKET]}缺价的天数太多，一天分数都算不出来")
E.lines(mom.dropna().to_frame("mom") * 100, f"{ZH[MARKET]}：一年价格动量（作对照）", "%", digits=0)

panel = S[S.notna().sum(axis=1) >= checks.MIN_ROOTS]
auto = pd.Series({f"{k} 个月": checks.rank_autocorr(panel, k).mean() for k in (1, 3, 6, 12)})  # fmt: skip
E.bars(auto.to_frame("排名相关"), f"排名隔一个月相关 {auto['1 个月']:.2f}，隔一年 {auto['12 个月']:.2f}", "相关系数", digits=2)  # fmt: skip

# %% [markdown]
# ## 8. 手算一天
# 取 `DAY`（或它之前最近的交易日），把窗口里每天的收益连乘起来。

# %%
upto = x.r1.loc[: pd.Timestamp(DAY)].index[-WINDOW:]
ok = both.reindex(upto)
one = (1 + x.r1.reindex(upto)[ok]).prod() - 1
second = (1 + x.r2.reindex(upto)[ok]).prod() - 1
print(
    f"窗口 {upto[0].date()} 到 {upto[-1].date()}，两条腿都有价的天数 {int(ok.sum())}，至少要 {MIN_DAYS}"
)
print(f"近腿累计 {one:+.2%}，次腿累计 {second:+.2%}，差 = {one - second:+.2%}")
got = daily[MARKET].loc[upto[-1]]
print("函数给出的分数：" + (f"{got:+.2%}" if np.isfinite(got) else "空的（天数不够）"))
now = daily.ffill(limit=5).loc[: upto[-1]].iloc[-1].dropna()
E.table(pd.DataFrame({"分数（%）": now.sort_values(ascending=False) * 100}).rename(index=ZH), digits=1)  # fmt: skip

# %% [markdown]
# ## 9. 复算一项检查：到期前，持仓是不是集中搬走
# 对每个合约，看它不再是近腿之前的 `ROLL_DAYS` 个交易日里，未平仓合约少了几成；再取中位数。
# - **怎么看**：一根柱子一个品种。
# - **说明什么**：到期前一大块持仓要换月，说明“按日历办事的需求”是有的。可是到期本身就会这样，这说明不了谁付钱给谁。

# %%
moved = {}
for r, one in ctx.roots.items():
    front, left = one.legs["front"], []
    for contract in front.dropna().unique():
        last = np.flatnonzero((front == contract).to_numpy())[-1]
        if last == len(front) - 1 or last < ROLL_DAYS or contract not in one.oi.columns:
            continue
        now_oi, before = one.oi[contract].iloc[last], one.oi[contract].iloc[last - ROLL_DAYS]  # fmt: skip
        if np.isfinite(now_oi) and np.isfinite(before) and before > 0:
            left.append(1 - now_oi / before)
    moved[r] = np.median(left) * 100
moved = pd.Series(moved).sort_values(ascending=False)
E.bars(moved.rename(index=ZH).to_frame("减少（%）"), f"换月前 {ROLL_DAYS} 个交易日里，近月持仓的中位减少幅度", "%", digits=0)  # fmt: skip

# %% [markdown]
# ## 10. 自己试
# 把代号换成 `"NG"`、`"GC"`、`"ZW"` 或 `"HG"`，只跑这一格；或者改第 1 节的参数从头跑。

# %%
spread("NG", "两腿之差")
