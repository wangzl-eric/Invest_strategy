# flake8: noqa: E402
"""IDEA-084: insider buying breadth by sector and industry, computed again cell by cell.

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-09_eda_idea084_insider_buying_by_industry`` puts
these cells at the top of ``eda.ipynb`` and runs them. Description only, data to 2025-09-30, nothing written. The
filings, the issuer-to-fund map and the breadth use the study's own ``checks.py`` functions; no look is run.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 各行业的内部人买入：自己动手看（IDEA-084）
#
# 问的是一句话：一个行业里很多公司的高管和董事都在买自家股票，是不是说明这个行业被卖过头了。
#
# 内部人是公司的高管和董事。这里把上市公司按行业归到二十三只美国行业基金名下，逐只看。
#
# 这一本每一格都现算。改了参数，按 Shift+Enter；想全部重来，点菜单 Run → Run All Cells。读申报表的第一格要等半分钟左右。
#
# 之后的收益不在这里看：那是算次数的检验，这张卡当时没有跑。这里只看信号长什么样，和同时、之前的市场发生了什么。
#
# 数据：美国证监会的内部人交易申报数据集和公司行业代码；基金价格来自 Yahoo；现金利率和物价来自 FRED。

# %% [markdown]
# ## 1. 可以改的参数
# `END` 数据截止日，只能往早改。`BUY_MONTHS` 往回数几个月的买入，`ACTIVE_MONTHS` 分母往回数几个月。`FUND` 重点看哪只行业基金（代码见下面的表）。`DATE` 手算哪个月。`TRAILING` 看基金过去多少个交易日。`TARGET` 比较时把波动调到一年百分之几。

# %%
import importlib.util
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from alpha_research.quant_data import research
from alpha_research.quant_data.pipelines.ingest_sec_insider import load_insider
from knowledge.shared.eda import data as D
from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

END = "2025-09-30"
BUY_MONTHS, ACTIVE_MONTHS = 3, 12
FUND = "KBE"
DATE = "2008-12"
TRAILING = 63
TARGET = 10.0

END = str(min(pd.Timestamp(END), pd.Timestamp("2025-09-30")).date())
TRAILING = max(5, abs(int(TRAILING)))  # 只往回看
spec = importlib.util.spec_from_file_location("idea084_checks", HERE / "checks.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)  # 研究自己的读数和算法，这里只读不写
C.BUY_MONTHS, C.ACTIVE_MONTHS = BUY_MONTHS, ACTIVE_MONTHS
ETFS = list(C.UNIVERSE)
assert FUND in ETFS, f"FUND 要从这些里选：{ETFS}"

research.check_verified([C.SEC_DATASET, C.ETF_DATASET])
sub = load_insider("submission", columns=C.SUB_COLS)
sub = sub[sub["filing_date"].ge(C.FILINGS_START) & sub["filing_date"].le(END)]
own = load_insider("reportingowner", columns=C.OWN_COLS)
trans = load_insider("nonderiv_trans", columns=C.TRANS_COLS)
for col in ("trans_code", "trans_acquired_disp_cd"):
    trans[col] = trans[col].astype("category")
filings = C.form4_filings(sub, own, C.form4_rows(sub, trans))  # 一行是一张申报表
filings["filing_date"] = pd.to_datetime(filings["filing_date"])
del sub, own, trans
groups = C.issuer_groups(load_insider("issuer_sic"), C.load_sic_map())  # 公司归到哪只基金
panel = D.load_etf_panel(ETFS + ["SPY"], start="2005-01-01", clock=END)
ret, close = panel["ret"], panel["close"]
cash = D.load_cash(ret.index, clock=END)

ZH = "XLK 科技,XLF 金融,XLE 能源,XLV 医疗,XLI 工业,XLY 可选消费,XLP 必需消费,XLU 公用事业,XLB 原材料,IYR 房地产,VOX 通信"
ZH += ",SMH 芯片,IGV 软件,KBE 银行,KIE 保险,XBI 生物科技,IHI 医疗器械,XHB 住宅建造,XRT 零售,ITA 军工航空,IYT 运输,XOP 油气开采,OIH 油田服务"
names = {k: f"{k}（{v}）" for k, v in (p.split() for p in ZH.split(","))}
names.update({"SPY": "SPY（美股大盘）", "all": "二十三只平均"})
colors = {FUND: "#257de0", "SPY": "#9a7b4f", "all": E.INK}
E.names(names, colors=colors)
print(
    f"读到 {len(filings):,} 张申报表；能归到行业的公司 {groups['sector'].notna().sum():,} 家，归不进去的 {groups['sector'].isna().sum():,} 家"
)

# %% [markdown]
# ## 2. 这是什么东西
# 一头是行业基金的价格，一头是归在它名下的公司交来的申报表。
#
# **怎么看**：第一张是所选基金和大盘，一美元长到多少。第二张是归在这只基金名下的公司，高管和董事每个月交了几张买入表。表里是每只基金名下有多少家公司。
#
# **说明什么**：买入表一阵一阵地来，大跌时扎堆。公司归类用的是今天的行业代码，改过行的公司会放错地方。

# %%
total = (1 + ret[[FUND, "SPY"]]).cumprod()
E.lines(total, f"{names[FUND]} 和大盘：一美元长到多少（含分红）", "美元", height=320)
column = "sector" if FUND in C.SECTORS else "industry"
members = groups.index[groups[column] == FUND]
mine = filings[filings["od"] & filings["buy"] & filings["cik"].isin(members)]
monthly = mine.set_index("filing_date").resample("ME").size().to_frame(FUND)
E.lines(monthly, f"{names[FUND]}名下公司每个月的买入申报", "张", height=300, digits=0)
size = pd.concat([groups["sector"].value_counts(), groups["industry"].value_counts()])
E.table(pd.DataFrame({"名下公司数": size.reindex(ETFS).astype(int)}), digits=0)

# %% [markdown]
# ## 3. 买入面和打分，手算一个月
# **买入面**：这个行业里最近几个月有高管或董事买过股票的公司，占最近一年交过表的公司多少。**打分**：把二十三只基金的买入面排个名次，最广的打正零点五，最窄的打负零点五。
#
# **怎么看**：图里一条是所选行业，一条是二十三个行业的平均。下面是手算：分子、分母和除出来的数，再看它在当月排第几。每个月底只用上一个交易日为止交上来的表。
#
# **说明什么**：买入面的高低主要是各行业自己的习惯不同，大跌时大家一起抬高。

# %%
sessions = close["SPY"].dropna().index
dates = C.score_dates(sessions, end=END)  # 每个月底，和它的上一个交易日
br = C.breadth(filings, groups, dates)
b = br.b[ETFS]
live = close.reindex(dates.index)[ETFS].notna()
score = C.centred_rank(b, live)
E.lines(
    pd.DataFrame({FUND: b[FUND], "all": b.mean(axis=1)}) * 100,
    "买入面（每月底）",
    "占公司数的百分比",
    height=340,
    digits=1,
)
hit = dates.loc[dates.index.to_period("M") == pd.Period(DATE, "M")]
if len(hit):
    t, prev = hit.index[0], hit["prev"].iloc[0]
    theirs = filings[
        filings["od"] & filings["cik"].isin(members) & (filings["filing_date"] <= prev)
    ]
    near = theirs[
        theirs["buy"]
        & (theirs["filing_date"] > prev - pd.DateOffset(months=BUY_MONTHS))
    ]
    year = theirs[theirs["filing_date"] > prev - pd.DateOffset(months=ACTIVE_MONTHS)]
    top, bottom = near["cik"].nunique(), year["cik"].nunique()
    print(f"{t.date()}：用到 {prev.date()} 为止的表")
    if bottom:
        print(
            f"{names[FUND]}：买过的公司 {top:,} 家 / 交过表的公司 {bottom:,} 家 = {top / bottom:.1%}"
        )
    rank = b.loc[t].where(live.loc[t]).rank(ascending=False)
    print(
        f"研究的数法给出 {b.loc[t, FUND]:.1%}，在有数的 {int(rank.count())} 只里从高到低排第 {rank[FUND]:.0f}，打分 {score.loc[t, FUND]:+.2f}"
    )
    one = pd.DataFrame(
        {"买过的公司": br.n_buy.loc[t, ETFS], "交过表的公司": br.n_active.loc[t, ETFS]}
    )
    one["买入面（%）"], one["打分"] = b.loc[t] * 100, score.loc[t]
    E.table(
        one.sort_values("打分", ascending=False),
        digits={"买过的公司": 0, "交过表的公司": 0, "打分": 2},
    )
else:
    print(f"{DATE} 不在范围里：第一个能算的月底是 {dates.index[0].date()}")

# %% [markdown]
# ## 4. 分布
# **怎么看**：上图横轴是所选基金一个月比现金多赚多少，下图横轴是买入面（二十三只基金所有月份放在一起）。黑线是同样宽的钟形曲线（正态分布）。偏度看哪边尾巴长，超额峰度衡量肥尾，钟形曲线是零。
#
# **说明什么**：基金收益左边尾巴长。买入面右边尾巴长：有少数月份，某些行业里买的公司特别多。

# %%
excess = ret.sub(cash, axis=0)
month = ((1 + excess).resample("ME").prod(min_count=1) - 1) * 100  # 每月比现金多赚，%
pooled = (b * 100).stack().dropna()
two = {FUND: month[FUND].dropna(), "all": pooled}
fig = make_subplots(
    2, 1, subplot_titles=[f"{names[FUND]} 月收益（%）", "买入面（%）"], vertical_spacing=0.14
)
shape = {}
for i, (key, x) in enumerate(two.items(), start=1):
    edges = np.linspace(x.min() - 0.5, x.max() + 0.5, 45)
    mid = (edges[:-1] + edges[1:]) / 2
    cdf = [0.5 * (1 + math.erf(v)) for v in (edges - x.mean()) / x.std() / 2**0.5]
    color = colors[FUND] if key == FUND else "#8a8f98"
    fig.add_bar(
        x=mid.round(2), y=np.histogram(x, edges)[0], marker_color=color, row=i, col=1
    )
    fig.add_scatter(
        x=mid.round(2),
        y=(len(x) * np.diff(cdf)).round(2),
        line_color=E.INK,
        row=i,
        col=1,
    )
    label = names[FUND] if key == FUND else "买入面（所有基金、所有月份）"
    row = {
        "个数": len(x),
        "平均": x.mean(),
        "中位数": x.median(),
        "偏度": x.skew(),
        "超额峰度": x.kurt(),
    }
    row.update({"最低": x.min(), "最高": x.max()})
    shape[label] = row
fig.update_layout(height=520, showlegend=False, template="none", title="分布和钟形曲线")
fig.update_yaxes(title="个数")
fig.show(config={"displaylogo": False, "responsive": True})
E.table(pd.DataFrame(shape).T.astype({"个数": int}), digits=2)
r = month[FUND].dropna()
print(
    f"最差的月份 {r.idxmin():%Y-%m}（{r.min():.1f}%），最好的月份 {r.idxmax():%Y-%m}（{r.max():.1f}%）"
)

# %% [markdown]
# ## 5. 什么时候一起跌
# 三条线调到同样的波动再比，调整的倍数用了整段数据，只为看图。`CRISIS` 里是两段大跌的前后两个月底。
#
# **怎么看**：图是从前一个最高点跌了多少。表里“最差月份”是大盘最差的那十分之一个月。最后几行数一数大跌前后，有几个行业的买入面抬高了。
#
# **说明什么**：行业基金彼此走得很像，大盘跌时一起跌。大跌时几乎每个行业的内部人都在买，名次之间的差别是买得多和更多的差别。

# %%
CRISIS = [("2008-09", "2008-12"), ("2020-02", "2020-03")]
basket = excess[ETFS].mean(axis=1)  # 二十三只每天各拿一样多
daily = pd.DataFrame({FUND: excess[FUND], "SPY": excess["SPY"], "all": basket}).dropna()
r = (1 + daily).resample("ME").prod() - 1
same = r * (TARGET / 100 / (r.std() * 12**0.5))
wealth = (1 + same).cumprod()
dd = (wealth / wealth.cummax().clip(lower=1) - 1) * 100
E.lines(dd, f"从最高点回落（同样 {TARGET:.0f}% 波动，减现金）", "%", height=300, digits=1)
worst = r["SPY"] <= r["SPY"].quantile(0.1)
risk = pd.DataFrame(
    {
        "一年多赚（%）": same.mean() * 1200,
        "收益/波动": same.mean() / same.std() * 12**0.5,
        "最大回撤（%）": dd.min(),
        "最差月份平均（%）": same[worst].mean() * 100,
    }
)
E.table(risk, digits=2, caption=f"{r.index[0]:%Y-%m} 到 {r.index[-1]:%Y-%m}")
link = month[ETFS].corr().to_numpy()
print(f"二十三只基金月收益两两相关的平均数 {link[np.triu_indices_from(link, 1)].mean():.2f}")
months = b.index.to_period("M")
for before, after in CRISIS:
    x = b[months == pd.Period(before, "M")]
    y = b[months == pd.Period(after, "M")]
    if len(x) and len(y):
        change = y.iloc[0] - x.iloc[0]
        print(
            f"{before} 到 {after}：{int(change.notna().sum())} 个行业里 {int((change > 0).sum())} 个买入面抬高"
        )

# %% [markdown]
# ## 6. 什么状态下买得广，行业之间差得多不多
# 熊市指大盘比一年高点低两成以上。衰退由美国经济研究局事后认定。通胀高指物价同比超过百分之三。
#
# **怎么看**：每一行是一类月份。“买入面”是二十三个行业的平均，“行业差距”是当月二十三个数的标准差，也就是彼此拉开多远。
#
# **说明什么**：熊市和衰退里大家买得都更广。行业之间的差距也大一些，可是跟抬高的水平比，并没有拉得更开。

# %%
m = pd.DataFrame({"level": b.mean(axis=1) * 100, "gap": b.std(axis=1) * 100})
regime = D.load_regimes(["equity_bear"], start="2005-01-01", clock=END)["equity_bear"]
bear = regime.reindex(sessions).ffill().reindex(m.index).fillna(0).astype(int)
m.index = m.index.to_period("M")
bear.index = m.index
rec = X.recession_months(X.nber_cycles(), m.index)
cpi = E.fred("CPIAUCSL", start="1993-01-01", end=END)
yoy = (cpi.pct_change(12) * 100).set_axis(cpi.index.to_period("M")).reindex(m.index)
spy_month = month["SPY"].set_axis(month.index.to_period("M")).reindex(m.index)
bad = spy_month <= spy_month.quantile(0.1)
flags = {
    "熊市": bear == 1,
    "不是熊市": bear == 0,
    "衰退": rec == 1,
    "不在衰退": rec == 0,
    "通胀高": yoy > 3,
    "通胀不高": yoy <= 3,
    "大盘当月在最差十分之一": bad,
    "其他月份": ~bad,
}
state = {
    k: {
        "月数": int(f.sum()),
        "买入面（%）": m.loc[f, "level"].mean(),
        "行业差距（百分点）": m.loc[f, "gap"].mean(),
    }
    for k, f in flags.items()
}
for row in state.values():
    row["差距 / 买入面"] = row["行业差距（百分点）"] / row["买入面（%）"]
E.table(pd.DataFrame(state).T.astype({"月数": int}), digits=2)

# %% [markdown]
# ## 7. 打分这些年长什么样
# 研究的关键发现是：名次几乎不怎么换。`LAG` 是隔几个月比一次名次。
#
# **怎么看**：第一张图每一行是一只基金，红色是当月买得广的，蓝色是买得窄的。第二张图数每只基金有多少比例的月份排在前三分之一、后三分之一。
#
# **说明什么**：一整行常年同一个颜色，说明打分主要是行业的固定习惯，不是“这个行业现在不一样了”。“固定部分”是打分的起伏里，由各基金常年平均名次解释的那一份。

# %%
LAG = 12
LAG = max(1, abs(int(LAG)))
order = score.mean().sort_values().index.tolist()
heat = go.Heatmap(
    z=score[order].T.round(2).to_numpy(),
    x=score.index,
    y=[names[c] for c in order],
    colorscale="RdBu",
    reversescale=True,
    zmid=0,
    colorbar=dict(title="打分"),
)
fig = go.Figure(heat)
fig.update_layout(
    height=620, template="none", title="谁买得广、谁买得窄（每月底的打分）", margin=dict(l=150)
)
fig.show(config={"displaylogo": False, "responsive": True})
pct = score.rank(axis=1, pct=True)
seen = pct.notna().sum()
up, down = pct.ge(2 / 3).sum() / seen * 100, pct.le(1 / 3).sum() / seen * 100
fig = go.Figure()
fig.add_bar(
    y=[names[c] for c in order],
    x=up[order].round(1),
    orientation="h",
    name="在前三分之一",
    marker_color="#b2182b",
)
fig.add_bar(
    y=[names[c] for c in order],
    x=-down[order].round(1),
    orientation="h",
    name="在后三分之一",
    marker_color="#2166ac",
)
fig.update_layout(
    height=620,
    template="none",
    barmode="relative",
    title="常年在前还是在后（负数表示后三分之一）",
    margin=dict(l=150),
)
fig.update_xaxes(title="占月份的百分比")
fig.show(config={"displaylogo": False, "responsive": True})
print(f"打分里的固定部分：{C.between_share(score):.0%}")
again = C.row_spearman(score.iloc[LAG:], score.shift(LAG).iloc[LAG:]).mean()
print(f"当月名次和 {LAG} 个月前名次的相关（逐月算再平均）：{again:.2f}")

# %% [markdown]
# ## 8. 研究的一个核对，从原始数据再算一遍
# 要确认内部人是不是跌了才买。每只基金先减掉自己的平均，再看买入面和它过去那段涨跌的秩相关：一是完全同向，负一是完全反向。
#
# **怎么看**：改 `TRAILING` 重跑。图上每个点是所选基金的一个月底，横轴是过去那段涨跌，纵轴是买入面。
#
# **说明什么**：合在一起是反向的，跌完以后买得比自己平常广。关系看得清，但不紧。

# %%
tr = C.total_return_index(ret[ETFS])
past = (tr / tr.shift(TRAILING) - 1).reindex(dates.index) * 100
res = C.pooled_within_spearman(b, past)
print(
    f"二十三只合在一起的秩相关 {res['rho']:+.3f}（{res['n']:,} 个基金月）；单只基金的中位数 {res['median_per_etf']:+.3f}"
)
z = pd.DataFrame({"past": past[FUND], "b": b[FUND] * 100}).dropna()
fig = go.Figure(
    go.Scatter(
        x=z["past"].round(2),
        y=z["b"].round(2),
        mode="markers",
        text=z.index.strftime("%Y-%m"),
    )
)
fig.update_traces(
    marker_color=colors[FUND],
    hovertemplate="%{text}<br>基金 %{x}%<br>买入面 %{y}%<extra></extra>",
)
fig.update_layout(height=380, template="none", title=f"{names[FUND]}：之前涨跌和买入面")
fig.update_xaxes(title=f"基金过去 {TRAILING} 个交易日涨跌（%）")
fig.update_yaxes(title="买入面（%）")
fig.show(config={"displaylogo": False, "responsive": True})

# %% [markdown]
# ## 9. 自己试
# 和别的行业比，不如和自己比？`A`、`B` 选两只基金，`OWN_MONTHS` 是“自己平常”往回看多少个月。
#
# **怎么看**：第一张是两只基金原来的买入面，高低常年分开。第二张减掉了各自过去的平均，零上表示比自己平常买得广。
#
# **说明什么**：减掉习惯以后，两条线回到同一个起点，剩下的是一阵一阵的变化。这只是看形状，没有拿它去试收益。

# %%
A, B = "KBE", "SMH"
OWN_MONTHS, FROM, TO = 36, "2008-01", "2025-09"
OWN_MONTHS = max(6, abs(int(OWN_MONTHS)))
pair = b[list(dict.fromkeys([A, B]))] * 100
E.names(names, colors={A: "#257de0", B: "#f47230", "SPY": "#9a7b4f", "all": E.INK})
raw = pair.loc[FROM:TO]
own_way = (
    (pair - pair.rolling(OWN_MONTHS, min_periods=OWN_MONTHS).mean())
    .loc[FROM:TO]
    .dropna(how="all")
)
if len(raw) and len(own_way):
    E.lines(raw, "原来的买入面", "%", height=300, digits=1)
    E.lines(own_way, f"减掉自己过去 {OWN_MONTHS} 个月的平均", "百分点", height=300, digits=1)
else:
    print("这段时间里没有数据")
