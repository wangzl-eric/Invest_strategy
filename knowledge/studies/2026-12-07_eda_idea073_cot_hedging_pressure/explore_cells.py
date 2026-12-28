# flake8: noqa: E402
"""IDEA-073: CFTC positions and 14 ETFs, cell by cell (G258). The study below reads CME: built with --no-run."""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 套保的人付钱，买 ETF 的人能不能收到？自己动手看（IDEA-073）
#
# **这一本存的时候没有带结果：点一次“全部运行”就会填满。** 因为下面研究记录里用到了交易所的期货结算价，不能放进公开的副本。
#
# **问题**：做实物生意的公司在期货上卖出锁价，投机者接走另一边。如果这是在付钱，只买 ETF 的人有没有可能收到？
#
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。

# %% [markdown]
# ## 1. 参数
# `MARKET` 换基金（代号见第 3 节的表），`END` 只能往早改（最早大约到 `"2013-12-31"`），`WEEKS` 是套保分数平均多少周的周报，`DAY` 是手算哪个月末，`CHANGE_WEEKS` 是第 9 节看几周的持仓变化。第一次读数据要等一会儿。

# %%
MARKET = "GLD"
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
from knowledge.shared.eda.data import load_cash

END = min(END, "2025-09-30")
ctx = checks.build_context(END)

# %% [markdown]
# ## 2. 这是什么东西：一只基金，和它背后期货上的三类人
# 每个市场配一只拿着这种商品（或国债）的 ETF。持仓来自美国商品期货委员会的周报，老版本把人分成三类：
# **商业**（拿实物做生意的套保方）、**非商业**（大的投机者）、剩下的小交易者。单位是占全部未平仓合约的百分之几，正数是净买入。
# - **怎么看**：第一张是拿着这只基金的累计倍数。第二张三条线加起来总是零。
# - **说明什么**：商业和非商业两条线像照镜子：一边卖得多，另一边就买得多。

# %%
ZH = dict(GLD="黄金", SLV="白银", CPER="铜", PPLT="铂", PALL="钯", USO="原油", UNG="天然气", CORN="玉米", SOYB="大豆", WEAT="小麦", SHY="2年国债", IEI="5年国债", IEF="10年国债", TLT="长期国债")  # fmt: skip
KEY = {checks.ETFS[c]: checks.NAMES[c] for c in checks.CODES}  # 基金代号 -> 市场
NAME = {KEY[t]: ZH[t] for t in ZH}
GROUP = {t: "金属" for t in ["GLD", "SLV", "CPER", "PPLT", "PALL"]} | {t: "能源" for t in ["USO", "UNG"]} | {t: "农产品" for t in ["CORN", "SOYB", "WEAT"]} | {t: "国债" for t in ["SHY", "IEI", "IEF", "TLT"]}  # fmt: skip
ME = KEY[MARKET]
E.names({**NAME, "cn": "商业（套保方）", "nc": "非商业（投机者）", "small": "小交易者", "SPY": "美股"}, colors={ME: "#1f3f77", "cn": "#1f3f77", "nc": "#d9822b", "small": "#9aa0a6"})  # fmt: skip
wealth = (1 + ctx.ret[ME].dropna()).cumprod()
E.lines(wealth.to_frame(ME), f"{ZH[MARKET]}（{MARKET}）：期末是起点的 {wealth.iloc[-1]:.2f} 倍", "倍数", digits=2)  # fmt: skip
who = pd.DataFrame({"cn": ctx.cn[ME], "nc": ctx.nc[ME]}).dropna() * 100
who["small"] = -(who["cn"] + who["nc"])
E.lines(who, f"{ZH[MARKET]}期货：三类人的净持仓", "占未平仓合约 %", digits=0)

# %% [markdown]
# ## 3. 这些基金的脾气
# 套保分数 = (商业卖出 − 买入) ÷ (卖出 + 买入)，从 −1（全在买）到 +1（全在卖）。
# - **怎么看**：“净卖出的周数占比”接近一百，说明套保方几乎永远在卖；远低于一半，说明他们多数时候在买。
# - **说明什么**：国债这几行，“商业”多数时候是净买入，照卡片的说法付钱的反而是投机者。

# %%
hp = ctx.hp.loc["1990-01-01":]
mon = lambda x: checks._monthly(x)  # 月收益，当月少于 15 天不算（研究的口径）
m = ctx.ret_m.dropna(how="all")
info = pd.DataFrame({"类": {KEY[t]: GROUP[t] for t in ZH}, "基金": {KEY[t]: t for t in ZH}, "净卖出的周数占比（%）": (hp > 0).sum() / hp.notna().sum() * 100, "套保分数平均": hp.mean(), "年波动（%）": m.std() * 100 * 12**0.5, "偏度": m.skew(), "最差月（%）": m.min() * 100, "哪个月": m.idxmin().astype(str), "最好月（%）": m.max() * 100, "是哪个月": m.idxmax().astype(str)}).rename(index=NAME)  # fmt: skip
E.table(info.sort_values(["类", "套保分数平均"]), digits={"套保分数平均": 2, "偏度": 2})

# %% [markdown]
# ## 4. 分布：每天涨跌有多“胖尾”
# - **怎么看**：柱子是实际的天数，黑线是一样平均、一样宽的正态分布该有的天数。纵轴用对数，小柱子才看得见。
# - **说明什么**：两头超出黑线很多的柱子，就是正态分布认为几乎不会发生的日子。铜的基金 CPER 早年很冷清，有明显的坏报价，看它的最差日要留个心。


# %%
def spread(ticker):
    x = ctx.ret[KEY[ticker]].dropna() * 100
    edges = np.linspace(x.min(), x.max(), 61)
    mid, width = (edges[:-1] + edges[1:]) / 2, edges[1] - edges[0]
    want = len(x) * width * np.exp(-0.5 * ((mid - x.mean()) / x.std()) ** 2) / (x.std() * (2 * np.pi) ** 0.5)  # fmt: skip
    fig = go.Figure(go.Bar(x=mid, y=np.histogram(x, edges)[0], name="实际", marker_color="#1f3f77"))  # fmt: skip
    fig.add_scatter(x=mid, y=want, name="正态分布", mode="lines", line=dict(color=E.INK))
    fig.update_layout(title=f"{ZH[ticker]}（{ticker}）日收益：偏度 {x.skew():.2f}，两头比正态分布肥", xaxis_title="当日收益（%）", yaxis=dict(title="天数（对数）", type="log", range=[-0.5, None]), template="plotly_white", height=360)  # fmt: skip
    fig.show()
    ends = pd.concat([x.nsmallest(5), x.nlargest(5)])
    E.table(pd.DataFrame({"日期": ends.index.strftime("%Y-%m-%d"), "当日收益（%）": ends.to_numpy()}, index=["最差"] * 5 + ["最好"] * 5), digits=1)  # fmt: skip


spread(MARKET)

# %% [markdown]
# ## 5. 什么时候一起跌
# 每一类取类内基金的简单平均，先减去现金利率，再放大或缩小到一年波动 10% 才好比（用整段数据算一个倍数，只为展示）。
# - **怎么看**：第一张图是离前一个最高点差多少。第二张是相关系数，右边只算美股最差的那一成月份。
# - **说明什么**：看股市大跌时，几类是不是挤到一起，国债是不是走另一边。

# %%
cash = load_cash(ctx.ret.index, clock=END)
cash = (1 + cash).groupby(cash.index.to_period("M")).prod() - 1
full = m.loc["2011-10":].dropna()  # 从这里起 14 只基金都有数据
cls_m = pd.DataFrame({g: full[[KEY[t] for t in ZH if GROUP[t] == g]].mean(axis=1) for g in dict.fromkeys(GROUP.values())})  # fmt: skip
cls_m = cls_m.sub(cash.reindex(cls_m.index), axis=0)
cls_m.index = cls_m.index.to_timestamp(how="end")
cls_m = cls_m * (0.10 / (cls_m.std() * 12**0.5))
level = (1 + cls_m).cumprod()
E.lines((level / level.cummax() - 1) * 100, "同样一年波动 10%：四类基金各自从高点回落多少", "%", digits=1)
months = cls_m.index.to_period("M")
spy = (mon(ctx.etf["ret"][["SPY"]])["SPY"] - cash).reindex(months)
spy.index = cls_m.index
two = cls_m.assign(SPY=spy * (0.10 / (spy.std() * 12**0.5)))
bad = spy <= spy.quantile(0.10)
E.heat([("全部月份", two.corr()), ("美股最差的月份", two[bad].corr())], "股市大跌的月份里，四类基金和美股的相关", digits=2, limit=1)  # fmt: skip
print(f"共 {len(two)} 个月，其中美股最差的月份 {int(bad.sum())} 个")

# %% [markdown]
# ## 6. 不同状态下的平均月收益
# 只按“那个月是什么状态”分组求平均，单位是百分之几一个月，口径同上一节。
# - **怎么看**：一行一个状态，最后一列是月数。
# - **说明什么**：月数很少的行只能当故事看，不能当规律。

# %%
rec = np.zeros(len(cls_m), bool)
for _, c in X.nber_cycles().iterrows():
    rec |= (months > c["peak"]) & (months <= c["trough"])
cpi = E.monthly(E.fred("CPIAUCSL", end=END)).pct_change(12).reindex(months).to_numpy() * 100  # fmt: skip
state = (
    lambda k: ctx.in_state[k].reindex(months).fillna(False).to_numpy(bool)
)  # noqa: E731
states = {"衰退": rec, "不衰退": ~rec, "通胀高于 3%": cpi > 3, "通胀不高于 3%": cpi <= 3, "股市处在熊市": state("equity_bear"), "股市不在熊市": ~state("equity_bear"), "美元在急涨": state("dollar_rally"), "美元没有急涨": ~state("dollar_rally")}  # fmt: skip
rows = {k: {**(cls_m[np.asarray(v)].mean() * 100).to_dict(), "月数": int(np.sum(v))} for k, v in states.items()}  # fmt: skip
E.table(pd.DataFrame(rows).T.astype({"月数": int}), digits=2)

# %% [markdown]
# ## 7. 卡片的信号：套保分数这些年长什么样
# 信号是最近 `WEEKS` 周套保分数的平均。周报晚七天才当作看得见。
# - **怎么看**：第一张是 `MARKET` 和它那一类的中位数。第二张是各市场整段平均分。第三张是今天的排名和几个月前有多像。
# - **说明什么**：黄金、铂这些贵金属总在高处，国债靠下；排名隔一年还很像，说明这个排序很大一部分是固定的偏向。

# %%
rolled = ctx.hp.rolling(f"{WEEKS * 7}D", min_periods=WEEKS * 46 // 52).mean()
last = ctx.sessions.to_series().groupby(ctx.sessions.to_period("M")).max()  # 每月最后一个交易日
S = rolled.reindex(pd.DatetimeIndex(last) - checks.USE_LAG, method="ffill")
S.index = last.index
S = S.loc["2006-06":]
S = S[S.notna().sum(axis=1) >= checks.MIN_NAMES]
mates = [KEY[t] for t in ZH if GROUP[t] == GROUP[MARKET]]
pair = pd.DataFrame({ME: S[ME], "同类中位数": S[mates].median(axis=1)})
pair.index = pair.index.to_timestamp(how="end")
E.lines(pair.dropna(), f"{ZH[MARKET]}的套保分数，和{GROUP[MARKET]}类的中位数", "分数", digits=2)
E.bars(S.mean().sort_values(ascending=False).rename(index=NAME).to_frame("平均分"), "整段平均的套保分数", "分数", digits=2)  # fmt: skip
auto = pd.Series({f"{k} 个月": checks.rank_autocorr(S, k).mean() for k in (1, 3, 6, 12, 24)})  # fmt: skip
E.bars(auto.to_frame("排名相关"), f"隔一年，排名的平均相关还有 {auto['12 个月']:.2f}", "相关系数", digits=2)

# %% [markdown]
# ## 8. 手算一个月末
# 取 `DAY` 那个月末当时看得见的周报，先算最近一份的分数，再把窗口里的每周分数平均。

# %%
when = last[last <= pd.Timestamp(DAY) + pd.offsets.MonthEnd(0)].iloc[-1]
seen = ctx.hp[ME][ctx.hp.index <= when - checks.USE_LAG].dropna()
win = seen[seen.index > seen.index[-1] - pd.Timedelta(days=WEEKS * 7)]
code = [c for c in checks.CODES if checks.NAMES[c] == ME][0]
row = ctx.legacy[(ctx.legacy["market_code"] == code) & (ctx.legacy["report_date"] == win.index[-1])].iloc[0]  # fmt: skip
short, long_ = row["commercial_positions_short_all"], row["commercial_positions_long_all"]  # fmt: skip
print(f"月末 {when.date()}；看得见的最新一份周报记的是 {win.index[-1].date()} 的持仓")
print(f"商业卖出 {short:,.0f} 张，买入 {long_:,.0f} 张")
print(
    f"这一周的分数 = ({short:,.0f} − {long_:,.0f}) ÷ ({short:,.0f} + {long_:,.0f}) = {win.iloc[-1]:+.3f}"
)
now = S.loc[when.to_period("M")].dropna()
print(f"研究自己的函数给出 {ctx.score_m.loc[when.to_period('M'), ME]:+.3f}（它固定用 52 周）")
print(f"最近 {len(win)} 周的平均 = {win.mean():+.3f}；当时 {len(now)} 个市场里从高到低排第 {int(now.rank(ascending=False)[ME])}")  # fmt: skip

# %% [markdown]
# ## 9. 复算一项检查：投机者是不是站在另一边
# 每个市场，把商业净持仓的变化和非商业净持仓的变化求相关。接近负一，说明一边卖多少、另一边几乎就买多少。
# - **怎么看**：一根柱子一个市场，越往下越像照镜子。
# - **说明什么**：接盘的人看得见。这不等于他们因此赚钱，也不说明只买 ETF 能收到。

# %%
mirror = {}
for k in ctx.cn.columns:
    both = pd.DataFrame({"c": ctx.cn[k], "n": ctx.nc[k]}).loc["1990-01-01":].dropna()
    gap = both.index.to_series().diff(CHANGE_WEEKS).dt.days
    d = both.diff(CHANGE_WEEKS)[gap.le(CHANGE_WEEKS * 7 + 3)]
    mirror[k] = d["c"].corr(d["n"])
mirror = pd.Series(mirror).sort_values()
E.bars(mirror.rename(index=NAME).to_frame("相关系数"), f"两类人持仓变化的相关（中位数 {mirror.median():.2f}）", "相关系数", digits=2)  # fmt: skip

# %% [markdown]
# ## 10. 自己试
# 把代号换成 `"SLV"`、`"UNG"`、`"CORN"` 或 `"TLT"`，只跑这一格；或者改第 1 节的参数从头跑。

# %%
spread("TLT")
