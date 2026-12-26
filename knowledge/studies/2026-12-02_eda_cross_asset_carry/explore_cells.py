# flake8: noqa: E402
"""IDEA-067：39 个期货品种的持有收益，一格一格看（G258）。只做描述。CME 数据：用 --no-run 生成。

不按持有收益排组算之后的收益，不碰记过账的那一版（只做货币的 currency_carry_xs_idea067）。
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 价格不动，光拿着能得到多少？39 个期货的持有收益（IDEA-067）
#
# **这一本存的时候没有带结果：点一次“全部运行”就会填满。** 因为里面都是交易所的期货结算价，不能放进公开的副本。
# 下面的研究记录保留原来存好的内容。
#
# **问题**：在同一类期货里，持有收益高的会不会跑赢？这一本只看“持有收益”本身长什么样、稳不稳。
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。
#
# **持有收益**的直觉：近的合约比远的贵，多头拿着远的、等它慢慢变成近的，价格不动也能赚到差价；反过来就要倒贴。

# %% [markdown]
# ## 1. 参数（改完点“全部运行”）
# `MARKET` 是要细看的品种代码：例如 `6A` 澳元、`6J` 日元、`CL` 原油、`GC` 黄金、`ZC` 玉米、`ES` 标普、`ZQ` 联邦基金。
# `END` 只能往早改。第一次读数据要一分钟左右。

# %%
MARKET = "6A"  # 细看哪个品种
END = "2025-09-30"  # 数据看到哪天
DAY = "2023-06-30"  # 手工算哪一天
MONTH = "2025-09"  # 最后一格看哪个月的排名
CARRY_MONTHS = 12  # 打分用过去几个月的持有收益取平均
VOL_WIN = 252  # 再除以过去多少天的波动
GAP_N = 3  # 货币里：最高几个减最低几个

# %%
import json

import numpy as np
import pandas as pd

from alpha_research.quant_data.futures.continuous import (
    build_continuous,
    label_contracts,
    load_chain,
)
from alpha_research.quant_data.futures.curve_features import curve_features
from alpha_research.quant_data.futures.returns import continuous_returns
from alpha_research.quant_data.futures.spec import get_spec
from knowledge.shared.eda import data as D
from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

sys.path.insert(0, str(HERE))
import checks as C  # isort: skip

END = D.check_clock(min(pd.Timestamp(END), pd.Timestamp("2025-09-30")))
CLASS_NAMES = {
    "energy": "能源",
    "metals": "金属",
    "agriculture": "农产品",
    "livestock": "牲畜",
    "equity": "股指",
    "rates": "利率",
    "fx": "货币",
}
chains, carry_day, ret_day, ret_old, classes = {}, {}, {}, {}, {}
for root in C.ROOTS:  # 研究用的 39 个品种
    prices, liquidity = load_chain(root, C.START, END)
    spec = get_spec(root)
    built = build_continuous(prices, liquidity, spec)
    curve = curve_features(prices, liquidity, spec)
    chains[root] = (prices, curve)
    classes[root] = spec.asset_class
    day_dated = continuous_returns(built).dropna()  # 记在赚到它的那个交易日
    published = continuous_returns(built, dated="available").dropna()  # 研究当时的记法（按公布日）
    c = curve["carry"]
    c = c[~c.index.duplicated(keep="last")].sort_index()
    # 公布日可能落在下个月，和研究一样按公布日截到 END
    ret_day[root], ret_old[root], carry_day[root] = (
        day_dated[:END],
        published[:END],
        c[:END],
    )
assert MARKET in chains, f"MARKET 只能是这些：{list(chains)}"
classes = pd.Series(classes)
E.names({k: v for k, v in CLASS_NAMES.items() if k in set(classes)})
print(f"读到 {len(chains)} 个品种，到 {END.date()}")

# %% [markdown]
# ## 2. 这是什么东西：价格，和一天的曲线
# 第一张图是 `MARKET` 最近那个合约的结算价。第二张图是一块钱一直拿着它（到期前换到下一个合约）变成多少。
# 第三张图是 `DAY` 那天各个到期月的价格，这就是“曲线”。
#
# **怎么看**：曲线往右下走，近的贵、远的便宜，持有收益为正；往右上走就为负。
#
# **说明什么**：价格图和持有收益图可以走得很不一样，差别就是换合约时得到或付出的那一份。

# %%
import plotly.graph_objects as go  # isort: skip

prices, curve = chains[MARKET]
lab = label_contracts(prices.dropna(subset=["settle"]))
lab = lab.sort_values("date").drop_duplicates(
    ["reference_date", "contract"], keep="last"
)
legs = curve.dropna(subset=["front", "next"]).drop_duplicates(
    "reference_date", keep="last"
)
front = legs.merge(
    lab, left_on=["reference_date", "front"], right_on=["reference_date", "contract"]
)
E.lines(
    front.set_index("reference_date")[["settle"]].rename(columns={"settle": "近月结算价"}),
    f"{MARKET} 近月结算价",
)
E.lines(
    pd.DataFrame({"一直拿着": (1 + ret_day[MARKET]).cumprod()}),
    f"{MARKET} 一块钱一直拿着多头，换月后变成多少（不含现金利息）",
    unit="元",
)
day = legs.reference_date[legs.reference_date <= pd.Timestamp(DAY)].max()
if pd.isna(day):
    day = legs.reference_date.min()
on_day = lab[
    (lab.reference_date == day) & (lab.expiration.dt.tz_localize(None) > day)
].sort_values("expiration")
fig = go.Figure(
    go.Scatter(
        x=on_day.expiration.dt.date,
        y=on_day.settle,
        mode="lines+markers",
        line_color=E.SLOTS[0],
    )
)
fig.update_layout(
    title=f"<b>{MARKET} 在 {day.date()} 的曲线</b>", template="plotly_white", height=330
)
fig.update_xaxes(title="合约到期日")
fig.update_yaxes(title="结算价")
fig.show()

# %% [markdown]
# ## 3. 涨跌的分布
# 拿 `MARKET` 和同一类的另外两个品种比。
#
# **怎么看**：横轴是当天涨跌等于几个标准差，柱子是天数（对数刻度），黑线是正态分布应有的天数。偏度为负表示向下的
# 大跳比向上的多；超额峰度越大，特别极端的日子越多。
#
# **说明什么**：持有收益高的品种常被说成“慢慢赚、突然亏”，这里可以直接看尾巴是不是这样。

# %%
mates = [MARKET] + [
    r for r in classes[classes == classes[MARKET]].index if r != MARKET
][:2]
three = pd.DataFrame({r: ret_day[r] for r in mates})
E.histograms(three, f"{'、'.join(mates)} 每天涨跌的分布", columns=3)
for r in mates:
    s = ret_day[r]
    print(f"{r}：偏度 {s.skew():.2f}，超额峰度 {s.kurt():.1f}，一年波动 {s.std() * 252**0.5:.2%}")
s = ret_day[MARKET]
pick = {"最差的日子": s.nsmallest(5), "最好的日子": s.nlargest(5)}
E.table(
    pd.DataFrame(
        {k: [f"{str(i)[:10]}  {v:+.1%}" for i, v in x.items()] for k, x in pick.items()}
    )
)

# %% [markdown]
# ## 4. 什么时候一起跌
# 每一类做一个“篮子”：类里所有品种平均地拿多头（不挑持有收益高低）。都缩放到一年 `10`% 的波动再比
# （用整段数据缩放，只为了好比）。
#
# **怎么看**：小图是从之前最高点跌了多少。夏普是每担一份波动换来多少收益。表里最后一列是股票（SPY）最差的十分之一个月里，这个篮子的平均。
#
# **说明什么**：如果好几类在股市大跌时一起跌，它们就不算互相独立的下注。

# %%
daily = pd.DataFrame(ret_day).sort_index()
monthly = (1 + daily).groupby(daily.index.to_period("M")).prod(min_count=1) - 1
baskets = monthly.T.groupby(classes).mean().T[list(E._names)]
level = baskets / baskets.std() / 12**0.5 * 0.10
wealth = (1 + level).cumprod()
dd = (wealth / wealth.cummax().clip(lower=1) - 1) * 100
E.panels(dd.set_axis(dd.index.to_timestamp("M")), "各类篮子的回撤（同样波动下）", unit="%", columns=4)
spy = E.etf_returns(["SPY"], end=str(END.date()))["SPY"]
spy_m = (1 + spy).groupby(spy.index.to_period("M")).prod() - 1
spy_m = spy_m.reindex(level.index)
bad = spy_m <= spy_m.quantile(0.10)
E.table(
    pd.DataFrame(
        {
            "夏普": level.mean() / level.std() * 12**0.5,
            "最大回撤（%）": dd.min(),
            "股市最差月份的平均（%）": level[bad].mean() * 100,
        }
    ).rename(index=E.name),
    digits=2,
)
print(f"股市最差的月份有 {int(bad.sum())} 个，一共 {len(level)} 个月")

# %% [markdown]
# ## 5. 经济状态
# 只描述同一个月里发生了什么。“紧张的月份”是股票当月波动最高的五分之一。“利率接近零”按研究里的定义。
#
# **怎么看**：第一组图是每类篮子在不同状态下的平均月收益。最后的表是货币的“差距”：持有收益最高的 `GAP_N` 个
# 减最低的 `GAP_N` 个，取各状态里的中间值。
#
# **说明什么**：2010 年以后的衰退月份非常少，那一组不要当真。利率接近零时货币之间的差距小一些，能拿的也就少一些。

# %%
cpi = E.monthly(E.fred("CPIAUCSL", end=str(END.date())))
yoy = ((cpi / cpi.shift(12) - 1) * 100).reindex(monthly.index)
slump = X.recession_months(X.nber_cycles(), monthly.index) == 1
vol = spy.groupby(spy.index.to_period("M")).std().reindex(monthly.index)
tense = vol >= vol.quantile(0.8)
states = {
    "经济衰退和平时": {"衰退": slump, "平时": ~slump},
    "通胀高低": {"低于2%": yoy < 2, "2%到3%": yoy.between(2, 3), "高于3%": yoy > 3},
    "市场紧张和平静": {"紧张": tense, "平静": ~tense},
}
for title, groups in states.items():
    E.bars(
        pd.DataFrame({k: baskets[v].mean() * 100 for k, v in groups.items()}).rename(
            index=E.name
        ),
        f"{title}：各类篮子的平均月收益",
        unit="%/月",
        digits=2,
    )
    print(title, "月数：", {k: int(v.sum()) for k, v in groups.items()})

fx = [r for r in classes.index if classes[r] == "fx"]
carry_m = pd.DataFrame(
    {r: C._month_end_carry(carry_day[r]) for r in C.ROOTS}
).sort_index()
rows_m = carry_m[fx].dropna(thresh=2 * GAP_N)
gap = (
    rows_m.apply(lambda x: x.nlargest(GAP_N).mean() - x.nsmallest(GAP_N).mean(), axis=1)
    * 100
)
zero = D.load_regimes(["zero_rates"], start=C.START, clock=END)["zero_rates"]
zero = zero.groupby(zero.index.to_period("M")).mean().reindex(gap.index) > 0.5
E.table(
    pd.DataFrame(
        {
            "差距的中间值（%/年）": [gap[zero].median(), gap[~zero].median()],
            "月数": [int(zero.sum()), int((~zero).sum())],
        },
        index=["利率接近零", "其他时候"],
    ),
    digits=2,
)

# %% [markdown]
# ## 6. 信号这些年长什么样
# **怎么看**：第一张图是每一类里处在中间那个品种的持有收益（过去 `CARRY_MONTHS` 个月平均，百分之几一年）。
# 色块图每格是一个品种一年的平均，蓝色为正、红色为负。
#
# **说明什么**：很多品种常年一个颜色。颜色不变，排名就不变，这个“信号”更像一组长期固定的持仓。

# %%
carry_avg = carry_m.rolling(CARRY_MONTHS, min_periods=max(CARRY_MONTHS - 2, 1)).mean()
med = (carry_avg.T.groupby(classes).median().T * 100)[list(E._names)]
E.lines(
    med.set_axis(med.index.to_timestamp("M")).rename(columns=E.name),
    "每一类的持有收益（中间那个品种）",
    unit="%/年",
    height=420,
)
in_class = [r for k in E._names for r in C.ROOTS if classes[r] == k]  # 色块图按类排
by_year = (carry_m.groupby(carry_m.index.year).mean() * 100).T.loc[in_class]
by_year.index = [f"{r}（{E.name(classes[r])}）" for r in by_year.index]
E.heat(by_year, "每个品种每年的平均持有收益（%/年）", limit=20)

# %% [markdown]
# ## 7. 手工算一天
# 持有收益 = ln(近的价格 / 下一个价格) × 365 / 两个合约到期日相差的天数。打分 = 过去几个月持有收益的平均 /
# 过去一年的波动。波动大的品种，同样的持有收益打分低。
#
# **怎么看**：下面照着公式把 `DAY` 那天算一遍，“持有收益”那行应当和“程序算的”那行一样；最后一行是月末的打分。
# 近的合约不一定是最早到期的那张：没什么人交易的月份会跳过。

# %%
row = legs[legs.reference_date == day].iloc[-1]
price = lab[lab.reference_date == day].set_index("contract")["settle"]
f1, f2 = price[row["front"]], price[row["next"]]
gap_days = row["tenor_next"] - row["tenor_front"]
print(f"{day.date()} {MARKET}")
print(f"  近的 {row['front']}：{f1:.6g}（还有 {row['tenor_front']:.0f} 天到期）")
print(f"  下一个 {row['next']}：{f2:.6g}（还有 {row['tenor_next']:.0f} 天到期）")
print(
    f"  持有收益 = ln({f1:.6g} / {f2:.6g}) × 365 / {gap_days:.0f} = {np.log(f1 / f2) * 365 / gap_days:+.2%} 一年"
)
print(f"  程序算的：{row['carry']:+.2%}")
month = day.to_period("M")
sigma = (
    ret_old[MARKET].rolling(VOL_WIN, min_periods=VOL_WIN * 230 // 252).std()
    * 252**0.5
)
sigma = sigma[sigma.index.to_period("M") <= month]
if month in carry_avg.index and len(sigma.dropna()):
    a, v = carry_avg.loc[month, MARKET], sigma.iloc[-1]
    if np.isfinite(a) and np.isfinite(v):
        print(
            f"  {month} 月末打分 = 过去 {CARRY_MONTHS} 个月平均 {a:+.2%} / 一年波动 {v:.2%} = {a / v:+.2f}"
        )
    else:
        print(f"  {month} 月末这个品种有持有收益的月份不够，研究里不给它打分")

# %% [markdown]
# ## 8. 研究里的核对（一）：每个品种是不是长期偏在一边
# **怎么看**：柱子是这个品种有百分之几的月份，平均持有收益落在它更常见的那个符号上。研究定的线是七成。
# 下面同时打印研究当时记下的个数。
#
# **说明什么**：高过这条线的品种，方向几乎是固定的。

# %%
vols = pd.DataFrame(
    {
        r: ret_old[r].rolling(VOL_WIN, min_periods=VOL_WIN * 230 // 252).std()
        for r in C.ROOTS
    }
)
vol_m = C._month_end(vols.sort_index().ffill(limit=5)) * 252**0.5
score = (carry_avg / vol_m.reindex(carry_avg.index))[C.ROOTS]
panel = score[score.notna().sum(axis=1) >= C.MIN_SCORED]
signs = np.sign(carry_avg.reindex(panel.index)).replace(0, np.nan)
share = (
    pd.concat([(signs > 0).sum(), (signs < 0).sum()], axis=1).max(axis=1)
    / signs.count()
)
share = share.dropna().sort_values(ascending=False)
fig = go.Figure(
    go.Bar(x=share.index, y=(share * 100).round(0), marker_color=E.SLOTS[0])
)
fig.add_hline(y=70, line_dash="dash", line_color=E.INK)
fig.update_layout(title="<b>持有收益停在同一边的月份占比</b>", template="plotly_white", height=340)
fig.update_yaxes(title="%")
fig.show()
saved = {
    x["check"]: x["numbers"]
    for x in json.loads((HERE / "eda_results.json").read_text())
}
print(f"这次重算：{len(share)} 个品种里有 {int((share >= 0.7).sum())} 个过七成")
old = saved["carry_keeps_its_sign"]
print(f"研究记录（默认参数）：{old['scored_roots']} 个里有 {old['roots_at_0_7']} 个")

# %% [markdown]
# ## 9. 研究里的核对（二）：排名换得快不快，是不是动量换个名字
# 排名自相关：这个月的名次和几个月前的名次有多像，`1` 是完全没变。动量：过去一年的涨跌。
#
# **怎么看**：左边的柱子越高，名次越不动。“和动量像不像”是两种名次在同一个月里的相关，取中间值。
#
# **说明什么**：名次隔一个月几乎不变，所以样本里真正不同的局面很少。

# %%
lags = {f"隔 {h} 个月": C.rank_autocorr(panel, h).mean() for h in (1, 3, 6, 12)}
E.bars(pd.DataFrame({"名次相关": lags}), "打分排名和几个月前比，有多像", digits=2)
own = pd.DataFrame(
    {
        r: np.expm1(
            np.log1p(ret_old[r])
            .rolling(VOL_WIN, min_periods=VOL_WIN * 230 // 252)
            .sum()
        )
        for r in C.ROOTS
    }
)
mom = C._month_end(own.sort_index().ffill(limit=5))
like = pd.Series(
    {t: C.rank_corr(panel.loc[t], mom.loc[t]) for t in panel.index if t in mom.index}
).median()
print(f"打分的月数：{len(panel)}。和动量像不像（名次相关的中间值）：{like:.2f}")
print(f"研究记录（默认参数）：隔 1 个月 {saved['score_lasts_a_month']['rank_autocorr_1m']:.2f}，")
print(f"  隔 12 个月 {saved['ranks_move_between_roots']['rank_autocorr_12m']:.2f}，")
print(f"  和动量 {saved['score_is_not_momentum']['median_rank_corr']:.2f}")

# %% [markdown]
# ## 10. 自己试：某个月，每一类里谁排第一
# 改 `MONTH`（例如 `2016-03`、`2022-12`），看那个月末各类里的打分。再把 `CARRY_MONTHS` 改成 `1`，看排名乱多少；
# 把 `MARKET` 换成 `CL` 或 `6J`。这些只是换个角度看，不是新的检验。

# %%
m = min(max(pd.Period(MONTH, "M"), panel.index.min()), panel.index.max())
now = pd.DataFrame(
    {
        "类": classes[C.ROOTS].map(E.name),
        "持有收益平均（%/年）": carry_avg.loc[m, C.ROOTS] * 100,
        "打分": score.loc[m],
    }
).dropna()
now["类内第几"] = now.groupby("类")["打分"].rank(ascending=False).astype(int)
print(f"{m} 月末")
E.table(now.sort_values(["类", "类内第几"]), digits=2)
