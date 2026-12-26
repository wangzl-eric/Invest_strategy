# flake8: noqa: E402
"""IDEA-115: profitable companies and the fund that buys them, cell by cell (G289, 2026-12-24).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-24_eda_profitable-companies`` builds ``eda.ipynb`` from
these cells and runs them. No cell gives QUAL's average, yearly or cumulated return over the market: that is the declared
look, run once (p7_detail.json). Same-month facts only; no return after a state; nothing is written.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

# %% [markdown]
# # 高盈利公司：自己动手看
#
# 页面是结论，这一本让你换基金、换年份，看“高盈利”到底有多少进了基金。改了参数那一格，从那里往下按 Shift+Enter。
#
# QUAL 平均每年比同样风险的大盘多赚多少，是事先约定只看一次的检验，已经做过，结果在页面第 8 节。请不要在这里换窗口再算。

# %% [markdown]
# ## 1. 参数
# `FUND` 可以换成 USMV（低波动）、SCHD（红利）、XLP（日用品）、XLK（科技）。`FIRST`、`LAST` 是算含量的月份，`YEARS` 是滚动几年。

# %%
import pandas as pd

from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as nb

import checks as C  # isort: skip

FUND = "QUAL"
FIRST, LAST = "2013-08", "2025-07"
YEARS = 3

ctx = C.build_context()
f, m = ctx.ff["RMW"], ctx.ff["Mkt-RF"]
beta, after = C.after_market(f, m)
nb.names(
    {
        "factor": "盈利因子",
        "after": "盈利因子，扣掉大盘",
        "market": "大盘",
        "fund": f"{FUND} 的含量",
        "QUAL": "高盈利 QUAL",
        "same": "同样风险的标普 500",
        "IEF": "7–10 年国债",
    }
)
print(len(f), "个月", f.index[0], "到", f.index[-1], "；大盘涨 1%，盈利因子平均动", round(beta, 2))

# %% [markdown]
# ## 2. 基金里有多少盈利因子
# “含量”：盈利因子多赚 1% 时，基金平均多涨百分之几。大盘、大小、贵贱的影响已经分开。

# %%
r = C.loading_table(ctx, FUND, window=(FIRST, LAST))
print(FUND, r["n"], "个月；大盘涨 1%，它平均涨", round(r["beta_alone"], 2), "%")
print("涨跌由大盘决定的比例", f"{r['r2_market']:.1%}")
nb.table(
    pd.DataFrame({"含量": r["coef"], "是误差的几倍": r["t"]}).rename(
        index={"SPY": "大盘", "RMW": "盈利", "SMB": "小公司", "HML": "便宜公司"}
    ),
    2,
)

# %% [markdown]
# ## 3. 五只基金放在一起
# 同样的月份。名字叫“高盈利”的，含量并不是最高。

# %%
rows = {}
for t in ["QUAL", "USMV", "SCHD", "XLP", "XLK"]:
    q = C.loading_table(ctx, t, window=(FIRST, LAST))
    rows[t] = {
        "盈利因子的含量": q["coef"]["RMW"],
        "是误差的几倍": q["t"]["RMW"],
        "跟大盘动多少": q["beta_alone"],
        "由大盘决定": q["r2_market"],
    }
nb.table(pd.DataFrame(rows).T, 2)

# %% [markdown]
# ## 4. 含量随时间怎么变
# 往回看几年算一次。看数据前定的线是 0.15。

# %%
x = pd.concat([ctx.mon["SPY"], ctx.ff[["RMW", "SMB", "HML"]]], axis=1).dropna()
roll = X.rolling_betas(ctx.mon[FUND], x, 12 * YEARS)["RMW"].dropna()
roll.index = roll.index.to_timestamp("M")
nb.lines(roll.to_frame("fund"), f"{FUND}：往回看 {YEARS} 年，盈利因子的含量", "含量", digits=2)

# %% [markdown]
# ## 5. 盈利因子每个月的收益，和正态分布比
# 刻度是对数的：露在曲线外面的就是厚尾。

# %%
d = pd.DataFrame({"factor": f, "after": after})
d.index = d.index.to_timestamp("M")
nb.histograms(d, "每个月的收益")
print("最差五个月\n", f.nsmallest(5).map("{:+.1%}".format).to_string())
print("最好五个月\n", f.nlargest(5).map("{:+.1%}".format).to_string())

# %% [markdown]
# ## 6. 每一年
# 扣掉大盘以后，每月相加。没扣成本。最后一年只到 7 月。

# %%
y = 100 * after.groupby(after.index.year).sum()
y.index = [str(i) for i in y.index]
nb.bars(y.to_frame("after"), "每年的收益", "%", labels=False)
cut = ~((f.index >= "2000-01") & (f.index <= "2002-12"))
_, rest = C.after_market(f[cut], m[cut])
nb.table(
    pd.DataFrame({"全部": C.mean_t(after), "去掉 2000–2002": C.mean_t(rest)}).T.rename(
        columns={
            "n": "月数",
            "mean": "平均一年 %",
            "vol": "波动 %",
            "sharpe": "夏普比率",
            "t": "是误差的几倍",
        }
    ),
    2,
)

# %% [markdown]
# ## 7. 大盘最差的那些月份
# 都是同一个月里的事。先看全部，再去掉 2000 到 2002 年。最后一行换成去掉那三年以后重新算的跟随度：符号都变了，说明这一点不牢靠。

# %%
bad = C.worst_tenth(m)
late = bad & cut
out = {}
for name, on in (("大盘最差一成", bad), ("去掉 2000–2002", late)):
    for lab, s in (("原来的", f), ("扣掉大盘", after)):
        v = C.state_row(s, on)
        out[f"{name}，{lab}"] = {
            "月数": v["n"],
            "平均 %": v["mean"],
            "中位数 %": v["median"],
            "赚钱的比例": v["above"],
        }
v = C.state_row(rest, bad[cut])
out["去掉 2000–2002，扣掉大盘（跟随度重新算）"] = {
    "月数": v["n"],
    "平均 %": v["mean"],
    "中位数 %": v["median"],
    "赚钱的比例": v["above"],
}
nb.table(pd.DataFrame(out).T, 2)

# %% [markdown]
# ## 8. 底仓最难受的月份
# 旧底仓 2014 年以后最差的 14 个月。看灰色和蓝色两根差多少，再看国债是不是也在跌。

# %%
b = C.book_months(ctx)
w = b[C.worst_tenth(b["book"])].sort_values("book")
t = w[["SPY_beta", "QUAL", "IEF"]].rename(columns={"SPY_beta": "same"})
t.index = [str(i) for i in t.index]
nb.bars(t, "旧底仓最差的 14 个月，由重到轻", "%", labels=False)
print("QUAL 比同样风险的标普 500 好的月份", int((w["QUAL"] > w["SPY_beta"]).sum()), "/", len(w))

# %% [markdown]
# ## 9. 盈利因子像什么
# 和其他选股因子同一个月的相关。最大的是小公司：被卖空的一边动起来像小公司。

# %%
c = pd.DataFrame(
    {
        "原来的": [f.corr(ctx.ff[k]) for k in ["Mkt-RF", "SMB", "HML", "CMA", "Mom"]],
        "扣掉大盘": [after.corr(ctx.ff[k]) for k in ["Mkt-RF", "SMB", "HML", "CMA", "Mom"]],
    },
    index=["大盘", "小公司", "便宜公司", "少投资的公司", "动量"],
)
nb.table(c.round(3) + 0.0, 2)

# %% [markdown]
# ## 10. 这份含量值多少钱
# 含量乘上盈利因子过去的平均，没有用到基金自己赚了多少。

# %%
load = r["coef"]["RMW"]
print("一年大约", round(load * 1200 * f.mean(), 2), "个百分点（股票那部分钱）")
print("改用扣掉大盘以后的平均", round(load * 1200 * after.mean(), 2), "个百分点")
print("含量按 0.2 算", round(0.2 * 1200 * f.mean(), 2), "个百分点")
