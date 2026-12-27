# flake8: noqa: E402
"""The fixed-tilt-or-changes exploration in cells (G260): the recorded books split again, with parameters to change.

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-22_exploration_change-not-level`` builds
``eda.ipynb`` from these cells and runs them. It reads the saved stages of the recorded runs and nothing after a run's
own clock. A diagnostic of recorded results: no screen, no trial, no counted look, no verdict changes. The books whose
signal reads CME futures curves are left out (``change_not_level.LOCAL``). The split is imported from
``change_not_level.py``, so that the notebook and the page cannot drift apart.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 固定偏向还是变化：账本的钱从哪来（可以动手的版本）
#
# 把一本账每天的收益拆成两份：**固定偏向**（一直按平均仓位拿着能赚多少）和**变化**（剩下的，也就是换仓位换来的）。两份相加等于原来的总收益。
#
# 这是对已经记录的结果做诊断，不是新检验：不记账，不改任何结论。读的是各次运行自己存下来的每日仓位和收益，需要本机的运行记录。信号用到期货曲线的两本不在这里（页面上有）。
#
# 固定偏向用的是整段样本的平均仓位，事后才知道，不是一个能照做的策略。策略池里的账本只在页面上，这里没有。

# %% [markdown]
# ## 1. 可以改的参数
# 改完这一格，从这里往下重跑。`BOOK` 是下面单独拆开看的那一本。

# %%
import contextlib
import io

import numpy as np
import pandas as pd

from knowledge.shared.eda import explore_nb as nb

sys.path.insert(0, str(HERE))
import change_not_level as C  # the page's own split

BOOK = "tsmom_12_1_track_a"  # 单独看的账本：换成表里任何一个代号
WORST_SHARE = 0.10  # “股市最差的月份”取多少比例
SKIP = []  # 第 5 节要去掉的时间段，例如 [("2008-06-01", "2009-02-28")]
TRIO = list(C.TRIO)  # 三本趋势账本

NAMES = {
    "tsmom_12_1_track_a": "多资产 12-1 动量",
    "ewmac_multi_track_a": "多资产均线趋势",
    "breakout_multi_track_a": "多资产突破趋势",
    "auction_cycle_ts_idea074_rs3": "国债拍卖周期 074",
    "bab_equity_xs_idea008": "股票低贝塔 008",
    "credit_equity_wedge_idea017": "信用与股票背离 017",
    "dollar_trend_idea051": "美元趋势 051",
    "duration_carry_ts_idea049": "久期利差·时序 049",
    "duration_carry_xs_idea049": "久期利差·截面 049",
    "issuance_mix_xs_idea005": "国债发行结构 005",
    "lt_reversal_country_idea062": "国家股市长期反转 062",
    "oil_beta_diffusion_idea055": "油价贝塔扩散 055",
    "oil_shock_idea054": "油价冲击 054",
    "rebalance_flow_6040_idea006": "60/40 再平衡资金流 006",
    "reserve_drain_idea016": "准备金抽水 016",
    "seasonality_xs_idea056": "季节性 056",
    "stock_bond_corr_regime_idea001": "股债相关状态 001",
    "stock_bond_hmm_regime_idea001": "股债隐状态模型 001",
    "trend_saturation_track_a_idea040": "趋势饱和 040",
    "vol_spike_idea052": "波动飙升后买股 052",
    "fixed": "固定偏向",
    "change": "变化",
    "total": "整本账",
}
nb.names(NAMES)

spy = pd.read_parquet(C.SPY_FILE).set_index("session_date")["ret_total"]
spy.index = pd.to_datetime(spy.index)
spy = spy.loc[:"2025-09-30"]

names = sorted({p.parts[-3] for p in C.RUNS.glob("*/*/scores.parquet")})
books = {}
for n in names:
    if n in C.LOCAL | C.LATER:
        continue
    m, run, W, R, err, cost = C.book(n)
    s, wbar = C.split(W, R)
    books[n] = {"W": W, "R": R, "s": s, "wbar": wbar, "cost": cost, "error": err}
print(f"{len(books)} 本账本；和记录的毛收益最大差 {max(b['error'] for b in books.values()):.0e}")

# %% [markdown]
# ## 2. 每本账拆成两份
# 看什么：单位是夏普（年化收益除以整本账的年化波动）。蓝色是固定偏向，橙色是变化。t 是按月算的，到两左右才值得当回事。

# %%
rows = {}
for n, b in books.items():
    s = b["s"]
    vol = s["total"].std() * np.sqrt(252)
    ann = s[["total", "fixed", "change"]].mean() * 252
    rows[n] = {
        "整本账": ann["total"] / vol,
        "固定偏向": ann["fixed"] / vol,
        "变化": ann["change"] / vol,
        "变化的 t": C.t_month(s["change"]),
        "扣成本后的变化": (ann["change"] - b["cost"].mean() * 252) / vol,
    }
table = pd.DataFrame(rows).T.sort_values("变化", ascending=False)
nb.table(table, digits=2)
import plotly.graph_objects as go

fig = go.Figure()
for col, colour in (("固定偏向", "#2a78d6"), ("变化", "#eb6834")):
    fig.add_bar(
        y=[nb.name(i) for i in table.index],
        x=table[col].round(3),
        name=col,
        orientation="h",
        marker_color=colour,
    )
fig.update_layout(
    template="none",
    barmode="relative",
    height=26 * len(table) + 130,
    title="每本账的夏普拆成两份",
    margin=dict(l=260, r=10, t=60, b=40),
    legend=dict(orientation="h"),
)
fig.update_yaxes(autorange="reversed")
fig.show()

# %% [markdown]
# ## 3. 单独看一本：它一直偏向什么
# 看什么：柱子是这本账平均拿着多少（正是做多，负是做空）。下面的线是仓位的月均值：离柱子的高度越远，“变化”越多。

# %%
one = books[BOOK]
weights = one["wbar"].sort_values(ascending=False).to_frame("平均仓位")
nb.bars(weights, f"{nb.name(BOOK)}：平均仓位", digits=2)
top = one["wbar"].abs().sort_values(ascending=False).index[:4]
monthly_w = one["W"][top].groupby(one["W"].index.to_period("M")).mean()
monthly_w.index = monthly_w.index.to_timestamp(how="end")
nb.lines(monthly_w, "平均仓位最大的几个资产：每月平均仓位", digits=2)

# %% [markdown]
# ## 4. 每一年的变化部分
# 看什么：蓝色是这一年换仓位帮了忙，红色是拖了后腿。单位是百分点。

# %%
yearly = pd.DataFrame(
    {
        n: books[n]["s"]["change"].groupby(books[n]["s"].index.year).sum() * 100
        for n in TRIO
        if n in books
    }
)
yearly.index = [str(y) for y in yearly.index]
nb.heat(yearly.T, "趋势账本的变化部分，逐年", digits=1)

# %% [markdown]
# ## 5. 股市最差的那些月份
# 看什么：每个格子是月均百分比。“去掉最大”是把最有利的那一个月拿走再算。

# %%
q = WORST_SHARE
rows = {}
for n in TRIO:
    if n not in books:
        continue
    s = books[n]["s"].copy()
    for a, b in SKIP:
        s = s[(s.index < a) | (s.index > b)]
    mon = s.groupby(s.index.to_period("M")).sum() * 100
    sm = (1 + spy.reindex(s.index).fillna(0)).groupby(s.index.to_period("M")).prod() - 1
    bad = sm <= sm.quantile(q)
    for c in ("total", "fixed", "change"):
        x = mon.loc[bad, c]
        rows[f"{nb.name(n)} · {nb.name(c)}"] = {
            "最差月份": x.mean(),
            "去掉最大": x.drop(x.idxmax() if x.mean() > 0 else x.idxmin()).mean(),
            "其他月份": mon.loc[~bad, c].mean(),
        }
    print(nb.name(n), "最差月份", int(bad.sum()), "个，其他", int((~bad).sum()), "个")
worst = pd.DataFrame(rows).T
nb.table(worst, digits=2)

# %% [markdown]
# ## 6. 五次大跌，一次一次看
# 看什么：别只看平均。数字是那一段里变化部分一共赚亏多少个百分点。

# %%
sells = pd.DataFrame(
    {
        n: {k: v["change"] for k, v in C.episodes(books[n]["s"]).items()}
        for n in TRIO
        if n in books
    }
)
nb.heat(sells.T, "五次股市大跌里，变化部分的合计（%）", digits=1)

# %% [markdown]
# ## 7. 是不是靠几个大月份
# 看什么：把最好的五个月拿掉，再把最好和最差各五个拿掉，看“变化”还剩多少夏普。

# %%
rows = {}
for n in dict.fromkeys(TRIO + [BOOK]):
    if n not in books:
        continue
    s = books[n]["s"]
    got = C.big_months(s["change"], s["total"].std() * np.sqrt(252))
    rows[n] = {
        "变化的夏普": got["change_sharpe"],
        "去掉最好五个月": got["without_best5"],
        "最好最差各去五个": got["without_best_worst5"],
    }
big = pd.DataFrame(rows).T
nb.table(big, digits=2)

# %% [markdown]
# ## 8. 换一种“固定偏向”的算法
# 看什么：第一列是页面的主算法。后两列先把每天的仓位按当天总仓位归一，再取平均：一种按等份算，一种放大到当天总仓位。结论对算法敏感的地方要小心。

# %%
rows = {}
for n in dict.fromkeys(TRIO + [BOOK]):
    if n not in books:
        continue
    b = books[n]
    s = b["s"]
    vol = s["total"].std() * np.sqrt(252)
    share, full = C.slot_tilts(b["W"], b["R"])
    rows[n] = {
        "变化（主算法）": s["change"].mean() * 252 / vol,
        "变化（按等份）": (s["total"] - share).mean() * 252 / vol,
        "变化（放大到总仓位）": (s["total"] - full).mean() * 252 / vol,
    }
tilts = pd.DataFrame(rows).T
nb.table(tilts, digits=2)

# %% [markdown]
# ## 接着可以自己试
# - 把 `BOOK` 换成 `"dollar_trend_idea051"` 或 `"auction_cycle_ts_idea074_rs3"`，看单独拆开的那几节怎么变。
# - 把 `SKIP` 填上两次危机，看第 5 节的平均还剩多少。
# - 把 `WORST_SHARE` 改成 `0.05` 或 `0.20`。
