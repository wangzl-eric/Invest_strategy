# flake8: noqa: E402
"""IDEA-114: the momentum factor by sessions left in the month, cell by cell (G290, 2026-12-24).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-23_eda_month-end-chasing`` builds ``eda.ipynb`` from
these cells and runs them. ``Mom`` 1963-2000 only. What came after a reading day is shown from the two saved looks alone;
no cell puts a past window beside a later return, and nothing is written.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

# %% [markdown]
# # 追涨看不看月末：自己动手看
#
# 页面是结论，这一本让你换日子、换年代，看因子本身长什么样。改了参数那一格，从那里往下按 Shift+Enter。
#
# “之后赚不赚”只能看已经存下来的两次检验。换一种窗口再算一次就是新的检验，这里没有做，也请不要在这里做。

# %% [markdown]
# ## 1. 参数
# `DAY` 是拿来举例的那一天，`FIRST`、`LAST` 是第五格和第六格看的年份（只能在 1963 到 2000 之间）。

# %%
import json

import numpy as np
import pandas as pd

from knowledge.shared.eda import explore_nb as nb

import checks  # isort: skip

DAY = "2000-11-15"
FIRST, LAST = 1963, 2000

ctx = checks.build_context()
ret, past = ctx.ret, ctx.past
one, two = ctx.looks["P7-1"], ctx.looks["P7-2"]
nb.names(
    {
        "Mom": "动量因子",
        "b": "数据里看到的",
        "story": "看月报追涨该有的样子",
        "diff": "月末减月中",
        "shared": "窗口里属于上个整月的比例",
        "P": "过去 21 天",
    }
)
print(len(ret), "个交易日", ret.index[0].date(), "到", ret.index[-1].date())

# %% [markdown]
# ## 2. 一个日子拆开看
# 过去 21 天里，有几天属于已经结束的那个月，有几天属于正在走的这个月。两个月的方向可以相反。

# %%
row = past.loc[DAY]
print("离月末还有", int(row["k"]), "个交易日；窗口里属于上个整月的比例", round(row["shared"], 2))
print("过去 21 天", f"{np.expm1(row['P']):+.1%}")
print("上个整月", f"{np.expm1(row['C']):+.1%}", "  这个月到今天", f"{np.expm1(row['B']):+.1%}")

# %% [markdown]
# ## 3. 日子不同，看到的“上个月”也不同
# 只数日历，不看收益。月末那天，窗口几乎全是刚结束的月；月中只有一半左右。

# %%
g = past[past["P"].notna() & (past["k"] <= 20)].groupby("k")["shared"].mean()
g.index = [f"{k}" for k in g.index]
nb.bars(g.to_frame(), "离月末还剩几天：窗口里属于上个整月的比例", "比例", 2)

# %% [markdown]
# ## 4. 两次检验存下来的结果
# 上一张：按离月末的天数看跟随度，和“看月报追涨”该有的样子放在一起，后者是个碗，数据不是。下一张表：站在月中，跟的是这个月到今天。

# %%
c = pd.DataFrame(one["curve"]).set_index("k")
c["story"] = c["predicted_share"] * one["end"]["b"]
c.index = [f"{k}" for k in c.index]
nb.bars(c[["b", "story"]], "跟随度，按离月末还剩几天（0 是月末）", "跟随度", 2, labels=False)
t = pd.DataFrame(
    {"上个整月": two["completed"], "这个月到今天": two["running"], "两者之差": two["diff"]}
)
nb.table(
    t.T[["b", "se", "t"]].rename(columns={"b": "跟随度", "se": "误差", "t": "是误差的几倍"}), 3
)
cuts = {
    "全部": one["diff"],
    "1963–1981": one["early"]["diff"],
    "1982–2000": one["late"]["diff"],
    "去掉季末月": one["no_quarter_ends"]["diff"],
    "去掉年末年初": one["no_year_turn"]["diff"],
    "空出一天": one["skip_first"]["diff"],
}
nb.table(
    pd.DataFrame(cuts)
    .T[["b", "se", "t"]]
    .rename(columns={"b": "月末减月中", "se": "误差", "t": "是误差的几倍"}),
    3,
)

# %% [markdown]
# ## 5. 每天的收益和正态分布比
# 刻度是对数的：正态分布到 4 个标准差就掉下悬崖，露在外面的就是厚尾。

# %%
r = ret[(ret.index.year >= FIRST) & (ret.index.year <= LAST)]
nb.histograms(r.to_frame("Mom"), "动量因子：每天的收益", columns=1)
print("最差五天\n", r.nsmallest(5).map("{:+.1%}".format).to_string())
print("最好五天\n", r.nlargest(5).map("{:+.1%}".format).to_string())

# %% [markdown]
# ## 6. 每个月、每年
# 换成一年 10% 的波动，只为了好比较。没扣成本。

# %%
m = (1 + r).groupby(r.index.to_period("M")).prod() - 1
m10 = m * 0.10 / (m.std() * np.sqrt(12))
year = ((1 + m10).groupby(m10.index.year).prod() - 1) * 100
year.index = [str(i) for i in year.index]
nb.bars(year.to_frame("Mom"), "每年的收益（10% 波动）", "%", labels=False)
print(
    "平均一年",
    f"{m10.mean() * 12:.1%}",
    " 夏普比率",
    round(m10.mean() / m10.std() * np.sqrt(12), 2),
)
w = (1 + m10).cumprod()
print("最大回撤", f"{(w / w.cummax().clip(lower=1) - 1).min():.1%}")

# %% [markdown]
# ## 7. 安静和不安静
# 过去三个月左右的波动，折成一年。2000 年是平常的三倍。

# %%
v = (past["vol63"] * np.sqrt(252) * 100).dropna().to_frame("Mom")
nb.lines(v, "动量因子的波动：平时很安静，2000 年突然变大", "一年 %", digits=1)

# %% [markdown]
# ## 8. 月末那天，过去一个月是赚是亏
# 只看过去。每个年代都有六成左右的月份是赢的，所以这个开关的松紧没有随年代变。

# %%
nb.table(
    checks.panel_p4(ctx).rename(
        columns={"months": "月数", "mean_past_month": "平均", "winning_share": "赢的比例"}
    ),
    3,
)
print(checks.panel_p8(ctx))

# %% [markdown]
# ## 9. 按月份看
# 一月平均是亏的，十二月最好。

# %%
b = m10.groupby(m10.index.month).mean() * 100
b.index = [f"{i} 月" for i in b.index]
nb.bars(b.to_frame("Mom"), "每个月份的平均收益（10% 波动）", "%", 1)

# %% [markdown]
# ## 10. 事先写好的规则怎么判
# 规则写成了代码，看数据之前就定好。

# %%
print(json.dumps(checks.decision(ctx), indent=1, ensure_ascii=False))
