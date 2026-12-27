# flake8: noqa: E402
"""IDEA-080 的动手版探索：每月卖一次 30 年期国债期货的跨式期权、每天对冲。只做描述，不看信号之后的收益。"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 卖美国长期国债的波动，能像卖保险一样收到钱吗？（IDEA-080）
#
# **这一本存的时候没有带结果：点一次“全部运行”就会填满。** 这说的是分隔线上面的探索部分（第一次运行要一分钟左右）；下面的研究记录保留原来的输出。
#
# 跨式期权是同一行权价的一张认购加一张认沽。卖出它，市场不动时赚权利金，大涨大跌都赔。这里的标的是 30 年期国债期货。
# 每天用期货把方向风险对冲掉，剩下赚的就是“市场预期的波动比实际波动贵多少”。之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。
# 这项研究只读到 2021 年底的盈亏，之后是留着没看的检验段，所以盈亏停在 2021 年底；波动本身可以看到更晚。
# 一“期”是从一个期权到期日到下一个到期日，大约一个月。
#
# ## 1. 参数（改完点“全部运行”）

# %%
REBUILD = False  # True：整张逐期表从原始结算价重算（要两三分钟）；False：用研究算好的表
PNL_END = "2021-12-31"  # 盈亏算到哪天，只能往前改
END = "2025-09-30"  # 波动数据看到哪天，只能往前改
COST_X = 1.0  # 交易成本放大几倍（0 表示不算成本）
CYCLE = "2020-03-09"  # 第 2 节细看包含这一天的那一期
DAY = "2020-02-28"  # 第 7 节手工演算离这天最近的一次开仓打分
RV_DAYS = 21  # 实际波动用过去多少个交易日
TARGET_VOL = 0.10  # 比较时缩放到这个年化波动
STORM = 0.12  # 当期国债实际波动高于它算动荡期
EVENTS = ["FOMC", "CPI", "NFP"]  # 第 8 节算哪些公布日：议息、通胀、非农
START, STOP = "2020-01-01", "2020-05-31"  # 最后一节逐日放大看哪一段

# %%
import os
import sys

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from alpha_research.quant_data import lake
from alpha_research.quant_data.futures.continuous import continuous
from alpha_research.quant_data.futures.returns import continuous_returns
from core.paths import shared_root
from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

sys.path.insert(0, str(HERE))
import checks as C  # isort: skip
import daily_vol as D  # isort: skip
import straddles as S  # isort: skip

END = min(pd.Timestamp(END), pd.Timestamp("2025-09-30"))
PNL_END = min(pd.Timestamp(PNL_END), pd.Timestamp("2021-12-31"), END)
PUBLIC = os.environ.get("EDA_WALKTHROUGH_PUBLIC") == "1"


def draw(show, *a, **k):
    """交易所数据的结果不放进存下来的副本；自己运行时照常显示。"""
    if not PUBLIC:
        show(*a, **k)


def expiries(start, end):
    """期权到期日清单；只读到 END 为止的记录。"""
    seen = []
    for year in range(pd.Timestamp(start).year, END.year + 1):
        got = lake.get_option_chain(
            "OZB",
            f"{year}-01-01",
            min(pd.Timestamp(f"{year}-12-31"), END),
            columns=["expiration"],
        )
        seen.append(pd.to_datetime(got.expiration, utc=True).unique())
    days = pd.DatetimeIndex(np.unique(np.concatenate(seen))).tz_convert(
        "America/Chicago"
    )
    days = days.tz_localize(None).normalize().unique()
    return pd.Series(days[days <= END]).sort_values()


futures_all = getattr(S, "_all", None) or S.zb_futures
S._all = futures_all
S.zb_futures = lambda start, end: futures_all(start, min(pd.Timestamp(end), END))
S.expiries, S.TRAIN_END = expiries, PNL_END
S.RV_WINDOW, S.RV_MIN = RV_DAYS, min(15, RV_DAYS)
E.names(
    {
        "straddle": "卖国债跨式（已对冲）",
        "bond": "国债期货",
        "es": "标普期货",
        "iv": "期权隐含的波动",
        "rv": "过去实际的波动",
    }
)

futures = S.zb_futures("2010-03-01", END)
places = [
    HERE / "data" / "cycles.csv",
    shared_root() / HERE.relative_to(ROOT) / "data" / "cycles.csv",
]
saved = next((path for path in places if path.exists()), None)
table = S.build(END) if REBUILD or saved is None else pd.read_csv(saved)
table = table[table.status == "ok"].copy()
for col in ("S", "E", "X", "e_m"):
    table[col] = pd.to_datetime(table[col])
table = table[table.X <= END].set_index("S")
table.loc[
    table.X > PNL_END, ["pi_gross_bp", "pi_net1_bp", "zb_ret_bp", "pnl_pts"]
] = np.nan
table["rv_S"] = [
    S.realised_vol(futures, row.underlying, day) for day, row in table.iterrows()
]  # 从期货结算价现算
done = table.dropna(subset=["pi_gross_bp"])
pnl = (
    done.pi_gross_bp - COST_X * (done.pi_gross_bp - done.pi_net1_bp)
) / 100  # 占名义金额的百分比

# %% [markdown]
# ## 2. 这是什么东西：一期里发生了什么
#
# **怎么看**：上图是认购、认沽的价格和两者之和；中图是国债期货；下图是这笔交易逐日累计的盈亏。期初卖出，下一个到期日前一天平仓。
# 打印的几行是手工演算。**说明什么**：期货猛涨或猛跌时，一条腿涨得比另一条腿跌得多，对冲追不上，就亏钱。

# %%
row = done.iloc[max(done.E.searchsorted(pd.Timestamp(CYCLE), side="right") - 1, 0)]
days = pd.DatetimeIndex(sorted(futures.session_date.unique())).difference(
    S.MISSING_SESSIONS
)
days = days[(days >= row.E) & (days <= row.X)]
raw = S.option_rows(pd.Timestamp(row.e_m), row.name, row.X)
chain, _ = S.prep(raw)
chain["reference_date"] = pd.to_datetime(chain.reference_date)
F = (
    futures[futures.raw_symbol == row.underlying]
    .groupby("session_date")
    .settle.last()
    .reindex(days)
    .ffill()
)
legs = chain[chain.strike == row.K]
px = (
    legs.pivot_table(index="reference_date", columns="option_type", values="settle")
    .reindex(days)
    .ffill()
)
left = (
    legs.groupby("reference_date")["T"]
    .median()
    .reindex(days)
    .interpolate()
    .bfill()
    .ffill()
)
dtb3 = (
    S.fred_rate("DTB3", start="2010-01-01")
    .set_index("date")["rate"]
    .sort_index()
    .loc[:END]
)
rate = pd.Series(
    {
        t: S.session_state(
            chain[chain.reference_date == t], F[t], left[t], dtb3.loc[:t].iloc[-1]
        )["rate"]
        for t in days
    }
)
hedge = 0.0
for kind in ("C", "P"):
    vol = pd.Series(S._iv(px[kind], F, row.K, left, rate, kind), index=days).ffill()
    hedge = hedge + S.black76_delta(F.values, row.K, left.values, vol.values, kind)
hedge = pd.Series(np.nan_to_num(hedge), index=days)
step = -px.sum(axis=1).diff() + hedge.shift(1) * F.diff()
fig = make_subplots(
    3,
    1,
    shared_xaxes=True,
    vertical_spacing=0.07,
    subplot_titles=["期权价格（点）", "国债期货", "累计盈亏（点，未扣成本）"],
)
for y, name, color, at in (
    (px.C, "认购", E.SLOTS[4], 1),
    (px.P, "认沽", E.SLOTS[5], 1),
    (px.sum(axis=1), "两者之和", E.SLOTS[0], 1),
    (F, "国债期货", E.SLOTS[1], 2),
    (step.fillna(0).cumsum(), "累计盈亏", E.INK, 3),
):
    fig.add_scatter(
        x=days, y=y, name=name, line=dict(width=2, color=color), row=at, col=1
    )
fig.update_layout(
    title=f"{row.E.date()} 到 {row.X.date()}：行权价 {row.K:g}",
    template="plotly_white",
    height=560,
)
draw(fig.show)
draw(
    print,
    f"卖出日 {row.E.date()}：期货 {row.F_E:.2f}，离它最近的行权价 {row.K:g}；认购 {px.C.iloc[0]:.3f} + 认沽 {px.P.iloc[0]:.3f}"
    f" = 收到 {row.premium_pts:.3f} 点（名义金额的 {row.premium_bp / 100:.2f}%）"
    f"\n首日要持有的对冲：{hedge.iloc[0]:+.2f} 张期货"
    f"\n整期毛盈亏 {row.pnl_pts:+.2f} 点，成本 {row.cost1_pts:.2f} 点，净 {row.pi_net1_bp / 100:+.2f}%",
)

# %% [markdown]
# ## 3. 价格本身：期货和权利金
#
# **怎么看**：上图是国债期货近月价格（换月处有小跳口），下图是每期开仓收到的权利金占名义金额的百分之几。灰色竖条是衰退期。
# **说明什么**：权利金跟着波动走，慌乱时贵、平静时薄。

# %%
front = futures[futures["rank"] == 0].groupby("session_date").settle.last()
draw(E.lines, front.rename("bond").to_frame(), "30 年期国债期货近月价格", "点", 300, 1)
premium = (table.premium_bp / 100).set_axis(table.E)
draw(E.lines, premium.rename("straddle").to_frame(), "每期开仓收到的权利金", "名义金额的 %", 300, 2)

# %% [markdown]
# ## 4. 分布：尾巴有多肥
#
# **怎么看**：横轴是一期的盈亏（名义金额的百分之几），纵轴是期数；黑线是同样均值和波动的正态分布（钟形曲线）应有的期数。偏度为负表示大亏比大赚狠。
# **说明什么**：扣掉成本后，平均几乎正好是零，而左边还拖着一条长尾巴。

# %%
width = 0.25
grid = np.arange(pnl.min() - width, pnl.max() + width, width)
bell = (
    len(pnl)
    * width
    / (pnl.std() * np.sqrt(2 * np.pi))
    * np.exp(-0.5 * ((grid - pnl.mean()) / pnl.std()) ** 2)
)
fig = go.Figure(
    [
        go.Histogram(
            x=pnl, xbins=dict(size=width), name="实际期数", marker_color=E.SLOTS[0]
        ),
        go.Scatter(x=grid, y=bell, name="正态分布", line=dict(color=E.INK)),
    ]
)
fig.update_layout(
    title=f"每期盈亏：偏度 {pnl.skew():.2f}",
    xaxis_title="名义金额的 %",
    yaxis_title="期数",
    template="plotly_white",
    height=340,
)
draw(fig.show)
ends = pd.concat([pnl.nsmallest(5), pnl.nlargest(5)])
worst = pd.DataFrame(
    {"盈亏 %": ends.values, "同期国债期货 %": done.zb_ret_bp.reindex(ends.index).values / 100},
    index=[f"{d.date()} 开仓打分" for d in ends.index],
)
draw(E.table, worst, 2, "最差和最好的五期")

# %% [markdown]
# ## 5. 什么时候一起跌
#
# **怎么看**：卖跨式、直接持有国债期货、直接持有标普期货，三条都缩放到同样的波动再比（缩放用了整段数据，只为画图好比）。夏普比率是每份波动换到的收益。
# **说明什么**：卖国债跨式不是买国债的替身：股市最差的那些月份里国债期货在涨，卖跨式却在亏。

# %%
es = continuous_returns(continuous("ES", "2010-06-01", PNL_END))
es.index = pd.DatetimeIndex(es.index)
same = pd.DataFrame(
    {
        "straddle": pnl / 100,
        "bond": done.zb_ret_bp.reindex(pnl.index) / 1e4,
        "es": [
            (1 + es[(es.index > a) & (es.index <= b)]).prod() - 1
            for a, b in zip(done.E, done.X)
        ],
    }
).set_axis(done.X)
scaled = same * (TARGET_VOL / (same.std() * np.sqrt(12)))
value = (1 + scaled).cumprod()
fall = 100 * (value / value.cummax().clip(lower=1) - 1)
draw(E.lines, value, "同样波动下的净值", "起点为 1")
draw(E.lines, fall, "同样波动下的回撤", "%", 300)
bad = same.es <= same.es.quantile(0.10)
stats = pd.DataFrame(
    {
        "夏普比率": scaled.mean() / scaled.std() * np.sqrt(12),
        "最大回撤 %": fall.min(),
        "股市最差十分之一月份的平均 %": 100 * scaled[bad].mean(),
        "其余月份的平均 %": 100 * scaled[~bad].mean(),
    }
)
draw(E.table, stats, 2)

# %% [markdown]
# ## 6. 不同环境（都是同一期里的事）
#
# **怎么看**：按这一期本身的情况分组，看这一期赚亏多少（百分之几）。动荡、平静按这一期里国债期货实际波动的大小。
# **说明什么**：国债动荡的那些期是赔钱的；这是事后分组，开仓时并不知道；衰退只有两期，那一行不能当规律。

# %%
bond = C.zb_daily(PNL_END).dlog  # 同一张合约的日对数涨跌，换月不会跳
realised = pd.Series(
    [
        bond[(bond.index > a) & (bond.index <= b)].std() * np.sqrt(252)
        for a, b in zip(done.E, done.X)
    ],
    index=done.index,
)
months = pd.PeriodIndex(done.E, freq="M")
cpi = (
    E.monthly(E.fred("CPIAUCSL", start="2009-01-01", end=str(PNL_END.date())))
    .pct_change(12)
    .reindex(months)
)
cpi = pd.Series(cpi.values, index=done.index)
rec = pd.Series(
    X.recession_months(X.nber_cycles(), months).values == 1, index=done.index
)
groups = {
    "衰退期": rec,
    "非衰退期": ~rec,
    "通胀高于 4%": cpi > 0.04,
    "通胀 4% 以内": cpi <= 0.04,
    "动荡期": realised > STORM,
    "平静期": realised <= STORM,
}
by = pd.DataFrame(
    {
        k: {
            "期数": int(v.sum()),
            "平均 %": pnl[v].mean(),
            "中位数 %": pnl[v].median(),
            "赚钱的期数占比 %": 100 * (pnl[v] > 0).mean(),
        }
        for k, v in groups.items()
    }
).T.astype({"期数": int})
draw(E.table, by, 2)

# %% [markdown]
# ## 7. 这张卡的信号：隐含波动比实际波动贵多少
#
# **怎么看**：每期开仓前一天打一次分：期权价格反推出的预期波动，减去过去一段日子国债期货真实的波动（都折成一年）。下面是一次手工演算。
# **说明什么**：两条线几乎贴在一起，差值忽正忽负。

# %%
vols = pd.DataFrame({"iv": 100 * table.iv_S, "rv": 100 * table.rv_S}).dropna()
draw(E.lines, vols, "开仓前一天的隐含波动和实际波动", "年化 %", 320, 1)
at = vols.index[max(vols.index.searchsorted(pd.Timestamp(DAY), side="right") - 1, 0)]
draw(
    print,
    f"{at.date()}：隐含 {vols.iv[at]:.2f}% - 过去 {RV_DAYS} 天实际 {vols.rv[at]:.2f}% = {vols.iv[at] - vols.rv[at]:+.2f} 个百分点",
)

# %% [markdown]
# ## 8. 重算两项：隐含常常高于实际吗、公布日是不是波动更大
#
# **怎么看**：第一行算打分为正的比例和平均差。第二行把“公布日”占全部交易日的比例，和它们占全部波动（涨跌平方和）的比例摆在一起；后者更大，说明公布日动得比平常多。
# 改 `RV_DAYS`、`EVENTS` 试试。**说明什么**：隐含只比实际高一点点。公布日合起来动得比平常多一些，主要靠非农，议息日并不突出；大部分波动发生在别的日子。

# %%
gap = (vols.iv - vols.rv).dropna()
daily = C.zb_daily(END).loc["2010-07-01":END]
calendar = C.load_calendar(END)
flag = (
    pd.DataFrame({k: C.on_sessions(calendar[k], daily.index) for k in EVENTS}).sum(
        axis=1
    )
    > 0
)
square = daily.dlog**2
draw(
    print,
    f"打分为正 {(gap > 0).mean():.0%}，平均 {gap.mean():+.2f} 个百分点，中位数 {gap.median():+.2f}（共 {len(gap)} 期）",
)
draw(
    print,
    f"{'、'.join(EVENTS)} 公布日占交易日 {flag.mean():.1%}，占全部波动 {square[flag].sum() / square.sum():.1%}",
)
each = {
    k: square[C.on_sessions(calendar[k], daily.index) == 1].mean()
    / square[~flag].mean()
    for k in EVENTS
}
fig = go.Figure(go.Bar(x=list(each), y=list(each.values()), marker_color=E.SLOTS[2]))
fig.add_hline(y=1, line_color=E.INK)
fig.update_layout(
    title="公布日的波动是普通日的几倍（涨跌平方的平均）", yaxis_title="倍", template="plotly_white", height=300
)
draw(fig.show)

# %% [markdown]
# ## 9. 自己试
#
# 改第一格的 `START`、`STOP`，逐日看一段时间里隐含和实际怎样打架。**怎么看**：两条线都是年化波动；实际那条是过去一段日子算出来的，所以总是慢半拍。
# **说明什么**：默认这一段里，期权的隐含波动先跳上去，实际波动过些天才升上来；之后隐含很快回落，实际还停在高处。

# %%
start = min(pd.Timestamp(START), END - pd.Timedelta(days=60))
stop = max(min(pd.Timestamp(STOP), END), start + pd.Timedelta(days=40))
zoom = D.build(start, stop)
zoom = zoom[zoom.status == "ok"].set_index("date").loc[start:stop]
draw(
    E.lines,
    pd.DataFrame({"iv": 100 * zoom.iv, "rv": 100 * zoom.rv21}),
    "逐日：最近到期期权的隐含波动和 21 天实际波动",
    "年化 %",
    360,
    1,
)
