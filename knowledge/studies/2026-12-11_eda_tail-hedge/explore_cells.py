# flake8: noqa: E402
"""IDEA-085: the two hedges of a 60/40 book, computed again cell by cell (G258). CME settles: built with --no-run."""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 股债组合的大跌，认沽和趋势减仓能不能分工挡住？自己动手看
#
# **这一本存的时候没有带结果：点一次“全部运行”就会填满。** 因为认沽价格是交易所数据，不能放进公开的副本。
#
# **问题**：股六债四的组合，慢跌靠“看趋势减仓”挡，快跌靠“每月买认沽”挡，这样分工划不划算？
#
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。这里的认沽是固定持仓，每月照买，不看任何信号。

# %% [markdown]
# ## 1. 参数
# 改完这一格，从这里往下重跑。`END` 只能往早改。改了参数以后图和表会变，文字和图标题说的仍是默认参数下的结果。

# %%
END = "2025-09-30"  # 数据截止日
MONEYNESS = 0.95  # 认沽的行权价是期货价格的几成
HEDGE_SHARE = 0.5  # 股票那一部分里，拿多大比例买认沽
DEPTH, FAST, SLOW = -0.10, 63, 126  # 跌多深算大跌；几个交易日内见底算快，超过几个算慢
LOOKBACK = 126  # 趋势看过去多少个交易日
ROLL = "2020-01-31"  # 手工演算哪一个月末的买入（2010-07 起）

# %% [markdown]
# ## 2. 这是什么东西
#
# **60/40** 是六成美国大盘股（基金 SPY）加四成中期国债（基金 IEF），每个月末调回原比例。**认沽**是一种期权：到期时指数低于约定价格（行权价），卖的人补差价；没跌到就作废，付出的保费拿不回来。这里每个月末买下个月到期的一份，拿到到期。
#
# 下面手工演算 `ROLL` 那一次。**怎么看**：图的横轴是行权价相当于期货价格的百分之几，纵轴是保费。**说明什么**：保得越紧（行权价越靠近现价），保费涨得越快。

# %%
import numpy as np
import pandas as pd
import plotly.graph_objects as go

sys.path.insert(0, str(HERE))
import checks  # isort: skip
from alpha_research.quant_data.lake import get_futures_chain, get_option_chain
from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E
from knowledge.shared.eda.data import load_etf_panel

END = min(END, "2025-09-30")
C = {"SPY": "#257de0", "60/40": "#f47230", "PUT": "#00b894", "加认沽": "#6a4ce2"}
N = {
    "SPY": "标普 500（SPY）",
    "60/40": "M-001 股债 60/40",
    "PUT": "认沽这条腿",
    "加认沽": "60/40 加认沽",
}
E.names(N, C)


def bar(table, title, unit):  # 一列一种颜色，整本一致
    fig = go.Figure(
        [
            go.Bar(
                x=table.index.astype(str),
                y=table[c],
                name=N.get(c, c),
                marker_color=C.get(c),
            )
            for c in table
        ]
    )
    fig.update_layout(
        title=title,
        yaxis_title=unit,
        template="plotly_white",
        height=340,
        showlegend=len(table.columns) > 1,
    )
    fig.show()


cols = [
    "session_date",
    "expiration",
    "underlying_id",
    "strike",
    "settle",
    "settle_conflict",
]
opts = pd.concat(
    get_option_chain(
        "EW", f"{y}-01-01", min(f"{y}-12-31", END), option_type="P", columns=cols
    )
    for y in range(2010, int(END[:4]) + 1)
)
opts["exp"] = (
    opts.expiration.dt.tz_convert("America/Chicago").dt.normalize().dt.tz_localize(None)
)
opts = opts[opts.settle.notna() & ~opts.settle_conflict.fillna(False).astype(bool)]
opts = opts[
    opts.date == opts.groupby(["exp", "reference_date"]).date.transform("min")
]  # 当天第一次公布的结算价
chains = dict(tuple(opts.groupby("exp")))
fut = checks._settle_rows(get_futures_chain("ES", "2010-05-01", END))
fut = (
    fut.drop_duplicates(["reference_date", "instrument_id"])
    .set_index(["reference_date", "instrument_id"])
    .settle
)
ends = pd.Series(sorted(x for x in chains if x <= pd.Timestamp(END)))
ends = ends.groupby(ends.dt.to_period("M")).min().tolist()  # 每个月末的到期日


def one_roll(roll, expiry, m):
    chain = chains[expiry]
    day = chain[chain.reference_date == roll]
    if day.empty:
        return None
    uid = day.underlying_id.mode()[0]
    f0, ft = fut.get((roll, uid)), fut.get((expiry, uid))
    if f0 is None or ft is None:  # 缺期货价就空着，不补
        return None
    k = day.strike.iloc[(day.strike - m * f0).abs().argmin()]
    held = chain[
        (chain.reference_date >= roll)
        & (chain.strike == k)
        & (chain.underlying_id == uid)
    ]
    marks = (
        held.drop_duplicates("reference_date")
        .set_index("reference_date")
        .settle.sort_index()
    )
    premium, payoff = day.settle[day.strike == k].iloc[0], max(k - ft, 0.0)
    marks.loc[expiry] = payoff
    row = dict(roll=roll, expiry=expiry, f0=f0, strike=k, ft=ft)
    row.update(premium=premium / f0, payoff=payoff / f0, net=(payoff - premium) / f0)
    return row, marks.sort_index().diff().iloc[1:] / f0, day


def roll_all(m):
    got = [
        one_roll(a, b, m)
        for a, b in zip(ends, ends[1:])
        if a >= pd.Timestamp("2010-06-01")
    ]
    got = [g for g in got if g]
    return (
        pd.DataFrame([g[0] for g in got]),
        pd.concat(g[1] for g in got).groupby(level=0).sum(),
    )


rolls, put_daily = roll_all(MONEYNESS)
row = rolls[rolls.roll <= pd.Timestamp(ROLL)].iloc[-1]
day = one_roll(row.roll, row.expiry, MONEYNESS)[2]
print(
    f"{row.roll.date()} 买入，{row.expiry.date()} 到期。期货 {row.f0:.0f} 点，行权价 {row.strike:.0f} 点，到期时 {row.ft:.0f} 点"
)
print(f"保费 {row.premium:.2%}，到期拿回 {row.payoff:.2%}，净得 {row.net:+.2%}（都相当于期货价格）")
curve = day.drop_duplicates("strike").set_index("strike").settle.sort_index() / row.f0
curve = (100 * curve).set_axis(100 * curve.index / row.f0).loc[75:100]
fig = go.Figure(go.Scatter(x=curve.index, y=curve, line=dict(width=2, color=C["PUT"])))
fig.update_layout(
    title="行权价越高，保费越贵",
    xaxis_title="行权价（期货价格的 %）",
    yaxis_title="保费（期货价格的 %）",
    template="plotly_white",
    height=320,
)
fig.show()

# %% [markdown]
# ## 3. 每个月都买，这些年是什么样
#
# **怎么看**：每根柱是一年里每月认沽净得（拿回减付出）的合计，单位是被保金额的百分之几。“拿回/付出”小于一，就是长期看买的人亏、卖的人赚。**说明什么**：大多数年份是负的；卖保险的人收钱承担崩盘风险。


# %%
ratio = rolls.payoff.mean() / rolls.premium.mean()
print(
    f"共 {len(rolls)} 次，拿回/付出 {ratio:.2f}，平均一年净得 {12 * rolls.net.mean():+.2%}，拿到过钱的次数占 {(rolls.payoff > 0).mean():.0%}"
)
bar(
    (100 * rolls.groupby(rolls.expiry.dt.year).net.sum()).rename("PUT").to_frame(),
    "认沽多数年份是净付出",
    "被保金额的 %",
)

# %% [markdown]
# ## 4. 分布：尾巴有多肥
#
# **怎么看**：横轴是某天涨跌等于几个标准差（平常一天波动的大小），纵轴是天数，对数刻度。黑线是同样宽度的正态分布（钟形曲线）应有的天数。偏度为负表示大跌比大涨更狠。**说明什么**：三条的极端日子都远多于钟形曲线；认沽的偏度是正的，大赚的日子比大亏的日子更猛。

# %%
ret = load_etf_panel(["SPY", "IEF"], clock=END)["ret"]
book = checks.book_daily(ret)
cash = (
    E.fred("DTB3", end=END).dropna().reindex(ret.index, method="ffill") / 100 / 252
).fillna(0)
first = rolls.roll.min() + pd.Timedelta(days=1)
put = put_daily.reindex(book.loc[first:].index).fillna(0)
daily = pd.DataFrame({"SPY": ret.SPY, "60/40": book, "PUT": put}).loc[first:]
E.histograms(daily, "每天涨跌的分布：比钟形曲线肥得多", columns=3)
shape = {"偏度": daily.skew(), "最差一天（%）": 100 * daily.min(), "哪天": daily.idxmin().dt.date}
shape.update({"最好一天（%）": 100 * daily.max(), "是哪天": daily.idxmax().dt.date})
E.table(pd.DataFrame(shape), digits=2)

# %% [markdown]
# ## 5. 什么时候一起跌：回撤和历次大跌
#
# **回撤**是离之前最高点跌了多少。**怎么看**：线越深越难受，灰色底是美国经济衰退（认定衰退的机构叫 NBER）。表按固定规则列大跌：从历史最高点算起。**说明什么**：快跌和慢跌都有，最深最久的是慢跌。只从历史新高起算，两次新高之间的另一次急跌会漏掉。

# %%
checks.DEPTH, checks.FAST, checks.SLOW = DEPTH, FAST, SLOW
spy = (1 + ret.SPY.dropna()).cumprod()
falls = checks.catalogue(spy)
level = pd.DataFrame({"SPY": spy, "60/40": (1 + book).cumprod()})
E.lines(100 * (level / level.cummax() - 1), "组合的回撤比股票浅，但也会深跌", "%")
ZH = {"fast": "快", "middle": "中", "slow": "慢"}
show = falls.assign(depth=100 * falls.depth, bucket=falls.bucket.map(ZH)).set_index(
    "peak"
)
show.index = show.index.astype(str)
E.table(
    show[["trough", "depth", "sessions", "bucket"]].set_axis(
        ["低点", "跌幅（%）", "几个交易日见底", "快慢"], axis=1
    )
)

# %% [markdown]
# ## 6. 状态：衰退、通胀、动荡的月份
#
# 只把同一个月的收益按同一个月的状况分组看平均，不预测。通胀是消费者物价比一年前涨了多少；“动荡”是那个月股票每天波动排在最高的三分之一。**怎么看**：柱是每组平均一个月的收益。**说明什么**：股票在动荡月平均是亏的，平静月赚得多；认沽两种月份付出的钱差不多。衰退月太少，不能下结论。

# %%
m = pd.DataFrame(
    {"SPY": checks.monthly(ret.SPY.dropna()), "60/40": checks.monthly(book)}
)
m["PUT"] = rolls.set_index(rolls.expiry.dt.to_period("M")).net
m = m.dropna()
cpi = (
    E.monthly(E.fred("CPIAUCSL", start="2008-01-01", end=END))
    .pct_change(12)
    .reindex(m.index)
)
vol = ret.SPY.groupby(ret.index.to_period("M")).std().reindex(m.index)
rec = pd.Series(False, index=m.index)
for _, c in X.nber_cycles().iterrows():
    rec |= (m.index > c.peak) & (m.index <= c.trough)
calm = vol < vol.quantile(2 / 3)
groups = {
    "衰退月": rec,
    "非衰退月": ~rec,
    "通胀高于 4%": cpi > 0.04,
    "通胀 4% 以内": cpi <= 0.04,
    "动荡月": ~calm,
    "其余月份": calm,
}
avg = pd.DataFrame({k: 100 * m[v].mean() for k, v in groups.items()}).T
bar(avg, "股票好坏看动荡不动荡，认沽两边付得差不多", "平均每月 %")
E.table(
    avg.assign(月数=[int(v.sum()) for v in groups.values()]),
    digits={"SPY": 2, "60/40": 2, "PUT": 2, "月数": 0},
)

# %% [markdown]
# ## 7. 趋势信号长什么样，什么时候转向
#
# 信号是股票过去 `LOOKBACK` 个交易日的总收益减同期现金利息，低于零就该减仓。**怎么看**：线在零下面是“减仓”的日子。表里是每次大跌从高点起第几个交易日信号转负，“来得及”只是说见底前转了向。**说明什么**：慢跌都来得及，快跌有的来不及。

# %%
ctx = type("Ctx", (), {})()
ctx.ret, ctx.cash, ctx.cat, checks.LOOKBACKS = ret, cash, falls, (LOOKBACK,)
state = 100 * checks.trend_state(ctx, LOOKBACK).dropna().loc["1995":]
E.lines(state.rename("SPY").to_frame(), "趋势信号大多数时间在零上面（股票减现金）", "%")
at = state.loc[:ROLL].index[-1]
window = spy.loc[:at].iloc[-LOOKBACK - 1 :]
own, money = (
    window.iloc[-1] / window.iloc[0] - 1,
    (1 + cash.loc[window.index[1] : at]).prod() - 1,
)
print(f"手工算 {at.date()}：股票 {own:+.2%}，现金 {money:+.2%}，相减 {own - money:+.2%}")
lag = checks.latency_table(ctx).set_index("peak")
lag.index = lag.index.astype(str)
lag = lag.assign(bucket=lag.bucket.map(ZH))[
    ["bucket", "sessions", f"lag{LOOKBACK}", f"in_time{LOOKBACK}"]
]
E.table(lag.set_axis(["快慢", "几天见底", "第几天转负", "见底前转了吗"], axis=1), digits=0)

# %% [markdown]
# ## 8. 重算一项：组合最差的月份落在哪一种下跌里
#
# **怎么看**：取组合从 2002 年起最差的一成月份，按它和哪一次大跌重叠归类。**说明什么**：认沽擅长的快跌只占一小部分。改 `DEPTH`、`FAST`、`SLOW` 看结论稳不稳。

# %%
mb = checks.monthly(book.loc["2002-08-01":])
worst = mb[mb <= mb.quantile(0.10)]
label = []
for p in worst.index:
    hit = falls[(falls.peak <= p.end_time) & (falls.trough >= p.start_time)]
    label.append(ZH[hit.bucket.iloc[0]] + "跌" if len(hit) else "不在任何大跌里")
share = 100 * pd.Series(label).value_counts(normalize=True).reindex(
    ["快跌", "中跌", "慢跌", "不在任何大跌里"]
).fillna(0)
bar(share.rename("60/40").to_frame(), "最差的月份多半不是快跌", "占最差月份的 %")
print(f"一共 {len(worst)} 个最差月份")
E.table(share.rename("占比（%）").to_frame(), digits=0)

# %% [markdown]
# ## 9. 重算一项：加了认沽的组合，和同样波动的原组合比
#
# 两条都先减现金利息，再各乘一个倍数让一年波动都是 10%（倍数用了整段历史，只为展示）。**怎么看**：夏普比率是每承担一份波动换到多少超额收益，越高越好；回撤越浅越好；最后一列是股市最差一成月份里平均每月亏多少。**说明什么**：保费花出去了，同样波动下并不比少拿一点好。

# %%
base = book.loc[first:]
two = pd.DataFrame({"60/40": base, "加认沽": base + 0.6 * HEDGE_SHARE * put})
ex = two.sub(cash.reindex(two.index), axis=0)
same = ex * (0.10 / (ex.std() * 252**0.5))
down = 100 * ((1 + same).cumprod() / (1 + same).cumprod().cummax() - 1)
spy_m = checks.monthly(ret.SPY.loc[two.index])
bad = spy_m[spy_m <= spy_m.quantile(0.10)].index
res = {"夏普比率": same.mean() / same.std() * 252**0.5, "最深回撤（%）": down.min()}
res["股市最差月份（%/月）"] = 100 * same.apply(checks.monthly).loc[bad].mean()
E.table(pd.DataFrame(res), digits=2)
E.lines(down, "同样波动下，加认沽的回撤并没有更浅", "%")
shrunk = cash.reindex(two.index) + two["加认沽"].std() / base.std() * ex["60/40"]
mine = checks.monthly(base)
gap = (checks.monthly(two["加认沽"]) - checks.monthly(shrunk)).loc[
    mine[mine <= mine.quantile(0.10)].index
]
t = gap.mean() / gap.std() * len(gap) ** 0.5
print(
    f"当时记录的比法（原组合缩到同样波动）：组合最差的 {len(gap)} 个月里，加认沽平均每月相差 {gap.mean():+.2%}，t 值 {t:.2f}（绝对值大于 2 左右才不像碰巧）"
)

# %% [markdown]
# ## 10. 自己试
#
# 换几档行权价：改 `TRY` 里的数再跑这一格。第 1 节的 `MONEYNESS` 改了，上面的图表都跟着变。
#
# **怎么看**：每一行是一档。**说明什么**：看有没有哪一档“拿回/付出”大于一。

# %%
TRY = [0.90, 0.95, 0.98]
rows = {}
for level in TRY:
    t = roll_all(level)[0]
    rows[f"行权价 {level:.0%}"] = {
        "一年付出（%）": 1200 * t.premium.mean(),
        "一年净得（%）": 1200 * t.net.mean(),
        "拿回/付出": t.payoff.mean() / t.premium.mean(),
    }
E.table(pd.DataFrame(rows).T, digits=2)
