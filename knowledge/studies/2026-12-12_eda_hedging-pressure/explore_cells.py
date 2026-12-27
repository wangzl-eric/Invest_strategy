# flake8: noqa: E402
"""IDEA-061: CFTC positions and CME commodity prices, cell by cell (G258). CME settles: built with --no-run."""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 做实物生意的人在卖，谁在接？自己动手看套保持仓（IDEA-061）
#
# **这一本存的时候没有带结果：点一次“全部运行”就会填满。** 因为期货结算价是交易所数据，不能放进公开的副本。
#
# **问题**：矿场、农场、炼厂为了锁住卖价在期货上卖出，接下买单的投资者是不是因此被付钱？这一本只看前半句：持仓是不是这样，价格是什么脾气。
#
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。

# %% [markdown]
# ## 1. 参数
# `MARKET` 换品种（代号见第 3 节的表），`END` 只能往早改（最早大约到 `"2013-12-31"`），`WEEKS` 是套保分数平均多少周的周报，`DAY` 是手算哪个月末，`CHANGE_WEEKS` 是第 9 节看几周的持仓变化。第一次读数据要等一会儿。

# %%
MARKET = "CL"
END = "2025-09-30"
WEEKS = 52
DAY = "2020-06-30"
CHANGE_WEEKS = 1

sys.path.insert(0, str(HERE))
import checks  # 这项研究自己的读数函数
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

END = min(END, "2025-09-30")
checks.WINDOW_DAYS, checks.MIN_WEEKS = WEEKS * 7, WEEKS * 46 // 52
ctx = checks.build_context(END)
ROOTS, CLASSES = checks.ROOTS, checks.CLASSES

# %% [markdown]
# ## 2. 这是什么东西：价格，和谁拿着这张合约
# **套保方**是生产、加工、贸易这种商品的公司。**投机资金**是替客户买卖期货的基金。**掉期商**是把指数投资者的买单搬到期货上的银行。
# 持仓来自美国商品期货委员会的周报，单位是占全部未平仓合约的百分之几，正数是净买入。
# - **怎么看**：第一张是一直拿着这种期货的累计倍数。第二张四条线加起来（连同没画的一类）总是零。
# - **说明什么**：套保方和投机资金大体反着走：一边卖得多，另一边就买得多。掉期商在有的品种里也站在卖的一边。

# %%
ZH = dict(CL="WTI原油", NG="天然气", HO="取暖油", RB="汽油", BZ="布伦特原油", GC="黄金", SI="白银", HG="铜", PL="铂", PA="钯", ZC="玉米", ZS="大豆", ZW="小麦", ZM="豆粕", ZL="豆油", ZO="燕麦", ZR="稻米", LE="活牛", HE="瘦肉猪", GF="架子牛")  # fmt: skip
CLS = dict(energy="能源", metals="金属", grains="谷物油籽", livestock="牲畜")
WHO = dict(PM="套保方", MM="投机资金", SD="掉期商", NR="小交易者")
E.names({**CLS, **WHO, "ES": "美股期货", **ZH}, colors={MARKET: "#1f3f77"})
wealth = (1 + ctx.ret[MARKET].dropna()).cumprod()
E.lines(wealth.to_frame(MARKET), f"{ZH[MARKET]}：一直拿着，期末是起点的 {wealth.iloc[-1]:.2f} 倍", "倍数", digits=2)  # fmt: skip
who = pd.DataFrame({k: ctx.net[k][MARKET] for k in WHO}) * 100
E.lines(who.dropna(), f"{ZH[MARKET]}：各类人的净持仓", "占未平仓合约 %", digits=0)

# %% [markdown]
# ## 3. 这些品种的脾气
# 套保分数 = (套保方卖出 − 买入) ÷ (卖出 + 买入)，从 −1（全在买）到 +1（全在卖）。
# - **怎么看**：“净卖出的周数占比”接近一百，说明套保方几乎永远在卖。
# - **说明什么**：金属和牲畜几乎总是净卖出，能源里有的品种经常反过来。

# %%
m = ctx.mret
net_short = (ctx.hp > 0).sum() / ctx.hp.notna().sum() * 100
info = pd.DataFrame({"类": {r: CLS[CLASSES[r]] for r in ROOTS}, "净卖出的周数占比（%）": net_short, "套保分数平均": ctx.hp.mean(), "年波动（%）": m.std() * 100 * 12**0.5, "偏度": m.skew(), "最差月（%）": m.min() * 100, "哪个月": m.idxmin().astype(str), "最好月（%）": m.max() * 100, "是哪个月": m.idxmax().astype(str)}).rename(index=ZH)  # fmt: skip
E.table(info.sort_values(["类", "套保分数平均"]), digits={"套保分数平均": 2, "偏度": 2})

# %% [markdown]
# ## 4. 分布：月收益有多“胖尾”
# - **怎么看**：柱子是实际的月数，黑线是一样平均、一样宽的正态分布该有的月数。
# - **说明什么**：黑线到不了的地方还有柱子，就是正态分布认为几乎不会发生的月份。


# %%
def spread(code):
    x = ctx.mret[code].dropna() * 100
    edges = np.linspace(x.min(), x.max(), 25)
    mid, width = (edges[:-1] + edges[1:]) / 2, edges[1] - edges[0]
    want = len(x) * width * np.exp(-0.5 * ((mid - x.mean()) / x.std()) ** 2) / (x.std() * (2 * np.pi) ** 0.5)  # fmt: skip
    fig = go.Figure(go.Bar(x=mid, y=np.histogram(x, edges)[0], name="实际", marker_color="#1f3f77"))  # fmt: skip
    fig.add_scatter(x=mid, y=want, name="正态分布", mode="lines", line=dict(color=E.INK))
    title = f"{ZH[code]} 月收益：偏度 {x.skew():.2f}；最差 {x.min():.1f}%（{x.idxmin()}），最好 {x.max():.1f}%"
    fig.update_layout(title=title, xaxis_title="当月收益（%）", yaxis_title="月数", template="plotly_white", height=360)  # fmt: skip
    fig.show()


spread(MARKET)

# %% [markdown]
# ## 5. 什么时候一起跌
# 每一类取类内品种的简单平均（期货收益本身就是现金利率之上的收益），再放大或缩小到一年波动 10% 才好比（用整段数据算一个倍数，只为展示）。
# - **怎么看**：第一张图是离前一个最高点差多少。第二张是相关系数，右边只算美股最差的那一成月份。
# - **说明什么**：看右边的格子是不是整片变深：股市大跌时，各类商品是否挤到一起。

# %%
base = pd.DataFrame({c: ctx.ret[[r for r in ROOTS if CLASSES[r] == c]].mean(axis=1) for c in CLS})  # fmt: skip
month = lambda s: (1 + s).resample("ME").prod(min_count=1) - 1  # noqa: E731
cls_m = month(base).loc["2010-07-01":].dropna()
cls_m = cls_m * (0.10 / (cls_m.std() * 12**0.5))
level = (1 + cls_m).cumprod()
E.lines((level / level.cummax() - 1) * 100, "同样一年波动 10%：四类商品各自从高点回落多少", "%", digits=1)
es = month(ctx.es).reindex(cls_m.index)
two = cls_m.assign(ES=es * (0.10 / (es.std() * 12**0.5)))
bad = es <= es.quantile(0.10)
E.heat([("全部月份", two.corr()), ("美股最差的月份", two[bad].corr())], "股市大跌的月份里，几类商品和美股的相关", digits=2, limit=1)  # fmt: skip
print(f"共 {len(two)} 个月，其中美股最差的月份 {int(bad.sum())} 个")

# %% [markdown]
# ## 6. 不同状态下的平均月收益
# 只按“那个月是什么状态”分组求平均，单位是百分之几一个月，波动口径同上一节。
# - **怎么看**：一行一个状态，最后一列是月数。
# - **说明什么**：月数很少的行（例如衰退）只能当故事看，不能当规律。

# %%
months = cls_m.index.to_period("M")
rec = np.zeros(len(cls_m), bool)
for _, c in X.nber_cycles().iterrows():
    rec |= (months > c["peak"]) & (months <= c["trough"])
cpi = E.monthly(E.fred("CPIAUCSL", end=END)).pct_change(12).reindex(months).to_numpy() * 100  # fmt: skip
state = (
    lambda k: ctx.in_state[k].reindex(months).fillna(False).to_numpy(bool)
)  # noqa: E731
states = {"衰退": rec, "不衰退": ~rec, "通胀高于 3%": cpi > 3, "通胀不高于 3%": cpi <= 3, "股市处在熊市": state("equity_bear"), "股市不在熊市": ~state("equity_bear"), "美元在急涨": state("dollar_rally"), "美元没有急涨": ~state("dollar_rally")}  # fmt: skip
rows = {k: {**(cls_m[np.asarray(v)].mean() * 100).rename(CLS).to_dict(), "月数": int(np.sum(v))} for k, v in states.items()}  # fmt: skip
E.table(pd.DataFrame(rows).T.astype({"月数": int}), digits=2)

# %% [markdown]
# ## 7. 卡片的信号：套保分数这些年长什么样
# 信号是最近 `WEEKS` 周套保分数的平均，越高越“套保方急着卖”。周报晚七天才当作看得见。
# - **怎么看**：第一张是 `MARKET` 和它那一类中位数。第二张是各品种整段平均分。第三张是今天的排名和几个月前有多像。
# - **说明什么**：排名隔一年还很像，说明它更像品种的固定特征，而不是会变的天气。

# %%
S = ctx.S[ctx.S.notna().sum(axis=1) >= checks.MIN_NAMES]
mates = [r for r in ROOTS if CLASSES[r] == CLASSES[MARKET]]
pair = pd.DataFrame({MARKET: S[MARKET], CLASSES[MARKET]: S[mates].median(axis=1)})
pair.index = pair.index.to_timestamp(how="end")
E.lines(pair.dropna(), f"{ZH[MARKET]} 的套保分数，和同类中位数", "分数", digits=2)
E.bars(S.mean().sort_values(ascending=False).rename(index=ZH).to_frame("平均分"), "整段平均的套保分数", "分数", digits=2)  # fmt: skip
auto = pd.Series({f"{k} 个月": pd.Series({t: checks.rank_corr(S.loc[t], S.loc[t - k]) for t in S.index if t - k in S.index}).mean() for k in (1, 3, 6, 12, 24)})  # fmt: skip
E.bars(auto.to_frame("排名相关"), f"隔一年，排名的平均相关还有 {auto['12 个月']:.2f}", "相关系数", digits=2)

# %% [markdown]
# ## 8. 手算一个月末
# 取 `DAY` 那个月末当时看得见的周报，先算最近一份的分数，再把窗口里的每周分数平均。

# %%
when = ctx.sessions[ctx.sessions <= pd.Timestamp(DAY) + pd.offsets.MonthEnd(0)][-1]
seen = ctx.hp[MARKET][checks.usable_from(ctx.hp.index) <= np.datetime64(when)]
win = seen[seen.index > seen.index[-1] - pd.Timedelta(days=checks.WINDOW_DAYS)].dropna()
row = ctx.rows[(ctx.rows["root"] == MARKET) & (ctx.rows["report_date"] == win.index[-1])].iloc[0]  # fmt: skip
print(f"月末 {when.date()}；看得见的最新一份周报记的是 {win.index[-1].date()} 的持仓")
print(f"套保方卖出 {row['pm_s']:,.0f} 张，买入 {row['pm_l']:,.0f} 张")
print(
    f"这一周的分数 = ({row['pm_s']:,.0f} − {row['pm_l']:,.0f}) ÷ ({row['pm_s']:,.0f} + {row['pm_l']:,.0f}) = {win.iloc[-1]:+.3f}"
)
print(
    f"最近 {len(win)} 周的平均 = {win.mean():+.3f}；研究的函数给出 {ctx.S.loc[when.to_period('M'), MARKET]:+.3f}"
)
now = ctx.S.loc[when.to_period("M")].dropna()
print(f"当时 {len(now)} 个有分数的品种里，从高到低排第 {int(now.rank(ascending=False)[MARKET])}")

# %% [markdown]
# ## 9. 复算一项检查：套保方卖的，是谁接走的
# 看每个品种持仓的周变化：套保方多卖一份，投机资金加掉期商接了几份。接近一表示几乎全由它们接。
# - **怎么看**：一根柱子一个品种。
# - **说明什么**：柱子普遍接近一，故事里“投机资金在接盘”这一步在持仓里看得见。这不等于它们因此赚钱。

# %%
took = {}
for r in ROOTS:
    d = pd.DataFrame({k: ctx.net[k][r] for k in ("PM", "MM", "SD")}).dropna().diff(CHANGE_WEEKS).dropna()  # fmt: skip
    took[r] = np.cov(-d["PM"], d["MM"] + d["SD"])[0, 1] / d["PM"].var()
took = pd.Series(took).sort_values(ascending=False)
E.bars(took.rename(index=ZH).to_frame("接走的比例"), f"套保方每变动一份，投机资金和掉期商接走的份数（中位数 {took.median():.2f}）", "份", digits=2)  # fmt: skip
curve = ctx.carry_m.loc["2010-07":]
link = pd.DataFrame({"套保分数平均": S.loc["2010-07":].mean(), "近贵远便宜的月份（%）": (curve > 0).sum() / curve.count() * 100})  # fmt: skip
print(f"各品种之间：套保分数平均 和 近贵远便宜月份占比 的排名相关 = {link.rank().corr().iloc[0, 1]:+.2f}")
E.table(
    link.rename(index=ZH).sort_values("套保分数平均", ascending=False), digits={"套保分数平均": 2}
)

# %% [markdown]
# 上面最后一张表是顺手的对照：故事说套保卖压越大，曲线越该“近贵远便宜”（拿着会从换月里赚）。看看分数高的那几个品种是不是这样：上面的排名相关是负的，就是反过来。
#
# ## 10. 自己试
# 把代号换成 `"GC"`、`"NG"`、`"ZC"` 或 `"LE"`，只跑这一格；或者改第 1 节的参数从头跑。

# %%
spread("GC")
E.lines(
    (pd.DataFrame({k: ctx.net[k]["GC"] for k in WHO}) * 100).dropna(),
    "黄金：各类人的净持仓",
    "占未平仓合约 %",
    digits=0,
)
