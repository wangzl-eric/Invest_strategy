# flake8: noqa: E402
"""IDEA-099: the easing-cycle steepener, computed again cell by cell (G279, 2026-12-23).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-23_eda_easing-steepener`` builds ``eda.ipynb`` from
these cells and runs them. FRED only, to 2021-12-31. No return after the state is read, no look is run, nothing is written.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

# %% [markdown]
# # 降息做陡曲线：自己动手看
#
# 页面是结论，这一本让你换借钱的利率、换确认降息的门槛，看数字怎么变。改了参数那一格，从那里往下按 Shift+Enter。
#
# 不看“确认降息之后赚不赚”：那是正式检验，这里没有做。

# %% [markdown]
# ## 1. 参数
# `CHEAPER` 是借钱比联邦基金利率便宜多少（百分点），`END` 是数据截止日（只能往早改）。

# %%
import pandas as pd

from knowledge.shared.eda import explore_nb as nb

import checks  # isort: skip

END = "2021-12-31"
CHEAPER = 0.10

ctx = checks.build_context(END)
nb.names(
    {
        "slope": "10 年减 3 个月",
        "gap": "国库券减隔夜利率",
        "slope_rise": "斜率升了多少",
        "steepener_paid": "仓位赚了多少",
        "slope_2s10s_rise": "2 年对 10 年：斜率",
        "steepener_2s10s_paid": "2 年对 10 年：仓位",
    }
)

# %% [markdown]
# ## 2. 斜率，和国库券比隔夜利率低多少
# 上图是大家都在看的斜率。下图是少有人看的那一半：国库券的收益率减联邦基金利率（月平均）。零以下就是买国库券要倒贴的钱。

# %%
print(
    ctx.y[["y3", "y2", "y10"]]
    .describe()
    .loc[["count", "min", "max"]]
    .round(2)
    .to_string()
)
nb.lines((ctx.y["y10"] - ctx.y["y3"]).to_frame("slope"), "每轮降息都从很平的地方开始变陡", "百分点")
gap = (ctx.y["y3"] - ctx.y["f365"]).to_frame("gap")
gap = gap.groupby(gap.index.to_period("M")).mean()
gap.index = gap.index.to_timestamp("M")
nb.lines(gap, "国库券大多数时候低于隔夜利率", "百分点")

# %% [markdown]
# ## 3. 从最平到最陡：斜率升了多少，仓位赚了多少
# 两头的日子都是事后挑的。五轮合计，斜率升 13.44，仓位赚 1.12；换成 2 年对 10 年，升 6.72，赚 5.84。两种仓位的波动不一样大，公平的比法在第 4 节。

# %%
t = checks.low_to_high(ctx, k=6)
cols = ["slope_rise", "steepener_paid", "slope_2s10s_rise", "steepener_2s10s_paid"]
print(t[cols].sum().round(2).to_string())
nb.table(t[cols], 2, "每一轮（个点）")
nb.bars(t[cols[:2]], "斜率升了很多，仓位没赚到", "个点")

# %% [markdown]
# ## 4. 换一个借钱的利率
# 便宜 0.10 个百分点，五轮合计从 1.12 变成 4.61。便宜 0.25 是 9.86。把 `CHEAPER` 改成别的数再看。真实的便宜多少，2018 年以前没有免费的公开数据。

# %%
u = checks.low_to_high(ctx, funding=ctx.y["f365"] - CHEAPER, k=6)
v = checks.low_to_high(ctx, funding=ctx.y["f365"] - 0.25, k=6)
print("便宜 0.25 之后", round(v["steepener_paid"].sum(), 2))
print(
    "原来",
    round(t["steepener_paid"].sum(), 2),
    " 便宜",
    CHEAPER,
    "之后",
    round(u["steepener_paid"].sum(), 2),
)
nb.table(u[cols[:2]], 2, f"借钱便宜 {CHEAPER} 个百分点")
# 同样 10% 波动，五段时间里平均一年赚多少：便宜 0.3 左右，3 个月和 2 年才打平
same = {c: checks.same_volatility(ctx, c) for c in (0.0, 0.1, 0.2, 0.3)}
print(
    pd.DataFrame(
        {
            c: {n: f"{v['a_year_at_10_vol']:.1%}" for n, v in d.items()}
            for c, d in same.items()
        }
    ).to_string()
)

# %% [markdown]
# ## 5. 真的降了息的季度，季初的国库券划算吗
# 19 个季度里 8 个划算，中位数 -0.109。正数说明市场低估了降息。1995–98 年五个全亏，2001 年以后 14 个里 8 个划算：结论主要靠前一段。

# %%
r = checks.bill_in_quarters_with_a_cut(ctx)
print({k: v for k, v in r.numbers.items() if k in ("n", "median", "mean", "positive")})
print(pd.DataFrame(r.numbers["split_at_2001"]).to_string())

# %% [markdown]
# ## 6. 确认降息的规则，靠不靠得住
# 半年里降了超过 0.75 个百分点才算。四轮能看到，1995–96 年看不到。1998 年刚好 0.79，只是运气。

# %%
print(
    checks.turning_points(ctx)[
        ["first_cut", "known", "funds_fall_when_known"]
    ].to_string()
)
r = checks.state_sees_the_cycles(ctx)
for k, v in r.numbers.items():
    print(k, v)
