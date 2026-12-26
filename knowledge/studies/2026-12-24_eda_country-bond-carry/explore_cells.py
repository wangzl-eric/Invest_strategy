# flake8: noqa: E402
"""IDEA-098: bonds of different countries against each other, computed again cell by cell (G288, 2026-12-24).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-24_eda_country-bond-carry`` builds ``eda.ipynb`` from
these cells and runs them. The one look (run_looks.py) is read from its record in the last cell, not run again; nothing is written.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

# %% [markdown]
# # 各国国债互比：自己动手看
#
# 页面是结论，这一本让你换国家、换年份、换口径，看数字怎么变。改了参数那一格，从那里往下按 Shift+Enter。
#
# “陡的国家后来赚不赚”是正式检验，只做过一次。最后一节读它存下来的结果。请不要在这里换一种写法再算：看过结果再改，就不算证据了。

# %% [markdown]
# ## 1. 参数
# `COUNTRIES` 是排队的国家，`US_OFF` 是给美国斜率扣掉的口径差（百分点），`END` 是收益和名次的截止月。

# %%
import pandas as pd

from knowledge.shared.eda import explore_nb as nb

import checks as C  # isort: skip

COUNTRIES = C.ALL
US_OFF = 0.5
END = "2021-12"
CN = {
    "AU": "澳大利亚", "CA": "加拿大", "CH": "瑞士", "DE": "德国", "FR": "法国",
    "GB": "英国", "JP": "日本", "SE": "瑞典", "US": "美国",
}  # fmt: skip

ctx = C.build_context()
nb.names(
    {
        **CN,
        "gap": "最陡减最平",
        "steep": "在最陡一头",
        "flat": "在最平一头",
        "own_lag": "和自己上个月",
        "us_average": "和美国月平均",
        "us_month_end": "和美国月末",
        "gross": "本金的倍数",
    }
)


def by_date(f):
    f = f.copy()
    f.index = f.index.to_timestamp("M")
    return f


# %% [markdown]
# ## 2. 四条曲线的斜率
# 10 年期利率减 3 个月利率。零以下是倒挂：拿着长债倒贴。换成别的国家，改下面那一行的四个代码。

# %%
show = ["US", "JP", "DE", "GB"]
nb.lines(by_date(ctx.sl[show]), "名次会换：英国从最平走到不平，美国长期偏陡", "百分点")
print(ctx.sl.loc["2025-08", COUNTRIES].T.round(2).to_string())

# %% [markdown]
# ## 3. 最陡和最平差多少
# 到 2021 年的中位数是 1.63 个百分点。给美国扣掉 0.5 以后是 1.62，几乎不变：差距不靠美国的口径。

# %%
g = C.gap(ctx.sl[COUNTRIES])
adj = ctx.sl[COUNTRIES].copy()
adj["US"] = adj["US"] - US_OFF
print("中位数", round(g.loc[:END].median(), 2))
print("美国扣掉", US_OFF, "以后", round(C.gap(adj).loc[:END].median(), 2))
nb.lines(by_date(g.to_frame("gap")), "差距一段比一段窄", "百分点")

# %% [markdown]
# ## 4. 名次能维持多久，谁老在两头
# 一个月后名次的相关是 0.95，十二个月后 0.63。美国 0.62 的月份在最陡一头，日本 0.77 在最平一头。
# 给美国扣掉 0.5，它在最陡一头的时间掉到 0.49：名次比差距更怕口径变化。

# %%
s = ctx.sl.loc[:END, COUNTRIES]
print(C.rank_persistence(s, lags=(1, 3, 6, 12, 24, 36))["mean_rank_corr"])
st = C.stays(ctx)[["steep", "flat"]].astype(float)
nb.table(st, 2, "占月份的比例")
hi, lo = C.ends(adj.loc[:END])
seen = adj.loc[:END, "US"].notna()
print("扣掉以后，美国在最陡一头", round(hi.loc[seen, "US"].mean(), 2))
nb.bars(100 * st, "美国常在最陡，日本常在最平", "%")

# %% [markdown]
# ## 5. 哪些收益率是月平均，哪些是月末读数
# 月平均的变动会带着上个月的影子（七国平均 0.31），月末读数不会。瑞士是 -0.03，日本是 0，而且它们跟美国的月末更近（0.67 和 0.53）。其余七国相反。
# 所以算收益只用另外七国。

# %%
m = C.month_end_test(ctx)
t = pd.DataFrame({c: m[c] for c in C.ALL}).T[["own_lag", "us_average", "us_month_end"]]
print((t.astype(float) + 0.0).round(2).to_string())
print("七国平均", round(t.loc[C.AVG, "own_lag"].astype(float).mean(), 2))
nb.bars(t.astype(float), "瑞士和日本跟着美国的月末走，其余跟着月平均走", "相关")

# %% [markdown]
# ## 6. 久期抵消以后还剩多少
# 七国里共同的部分占 0.82，2002 到 2021 年，两边加起来要约 7.9 倍本金的国债才有一年 10% 的波动（所有分法的平均）。九国一起算是 8.2 倍，但里面有上一节说的假差异。

# %%
rows = {}
for name, cols in {
    "七国": C.AVG,
    "九国": C.ALL,
    "七国去掉美国": [c for c in C.AVG if c != "US"],
}.items():
    z = C.neutral_size(ctx, cols)
    rows[name] = {"common": z["common"], "vol": z["vol"], "gross": z["gross"]}
z = pd.DataFrame(rows).T
print(z.round(2).to_string())
nb.bars(z[["gross"]], "做到 10% 波动要几倍的国债", "倍")

# %% [markdown]
# ## 7. 坏月份里，各国国债谁多赚谁少赚
# 同一个月的数。股票和国债一起跌的月份，要看用谁的国债来挑：
# 用美国自己的，美国少赚 0.48%，可是股票涨、美国国债跌的月份也少赚 0.45%，所以那是挑法造成的；用七国平均来挑，只有 -0.07%。

# %%
b = C.bad_months(ctx)
lab = {
    "treasuries_and_stocks_fell": "股票跌、美国国债跌",
    "treasuries_fell_stocks_rose": "股票涨、美国国债跌",
    "mean_of_seven_and_stocks_fell": "股票跌、七国平均跌",
    "other_six_and_stocks_fell": "股票跌、其余六国跌",
}
w = pd.DataFrame({v: b[k]["by_country"] for k, v in lab.items()})
print({v: b[k]["months"] for k, v in lab.items()})
nb.table(w, 2, "比七国平均多赚多少（%，8 年久期）")
nb.bars(w.loc[["US"]].T, "美国落后，只在用美国国债来挑月份的时候", "当月，%")

# %% [markdown]
# ## 8. 只留七国，还是不是一个固定仓位
# 美国最陡、澳大利亚最平同时成立的月份：2002 年 4 月到 2021 年占 0.61，2009 年到 2018 年占 0.80。改 `cols` 试别的国家。

# %%
cols = C.AVG
for a, z in (("2002-04", "2021-12"), ("2009-01", "2018-12"), ("2022-01", "2025-08")):
    print(a, z, C.standing(ctx, cols, a, z))

# %% [markdown]
# ## 9. 那一次检验的结果
# 从存下来的记录里读，不重新算。七国名次相关 0.067，t 2.82；去掉美国 0.076，t 3.05。
# 换成钱：买最陡两国、卖最平两国，每边一份本金、8 年久期，一年 1.65%，没扣成本；2013 年到 2021 年是一年 -0.55%。
# 要做到一年 10% 的波动，两边加起来：全部 35 年 4.7 倍本金，2013 到 2021 年 9.0 倍。改 `A`、`Z` 只是换一段来读。

# %%
import json

look = json.loads((HERE / "p7_detail.json").read_text())
lines = {
    "七国": look["all_seven"],
    **{"去掉" + CN[c]: v for c, v in look["without"].items()},
}
print(
    pd.DataFrame(lines)
    .T[["ic", "t", "n"]]
    .astype(float)
    .round({"ic": 3, "t": 2, "n": 0})
    .to_string()
)
m = (
    pd.DataFrame(look["series"], index=look["series_columns"])
    .T[["carry", "yield_change", "total"]]
    .astype(float)
    * 8
)
A, Z = "2013-01", "2021-12"
print("全部，一年 %", (12 * m.mean()).round(2).to_dict())
print(A, Z, "一年 %", (12 * m.loc[A:Z].mean()).round(2).to_dict())
for k, x in {"全部": m["total"], f"{A} {Z}": m.loc[A:Z, "total"]}.items():
    print(k, "10% 波动要几倍本金，两边合计", round(20 / (x.std() * 12**0.5), 1))
y = m.groupby(m.index.str[:4])[["total"]].sum().rename(columns={"total": "买陡卖平"})
nb.bars(y, "35 年里 26 年是赚的，最后九年合起来是亏的", "一年，占本金的 %")

# %% [markdown]
# ## 10. 这个正数有多少是算术
# 排队用的是利差，收益里也有利差，所以利率完全乱动，相关也是正的。拆开看：利差贡献 0.094，后来的利率变动贡献 -0.037，合计 0.057（和收益本身比，不是和收益的名次比）。
# 只看名次，它和后来利率变动的相关是 -0.004。所以达标只说明利差没有被全部收回，不说明陡能预测涨跌。
# 换成钱，利率变动一年 -0.32%，误差 0.80 个百分点：吐回多少量不准。七国利率上升的 13 年里一年只赚 0.61%，下降的 22 年 2.25%。

# %%
v = json.loads((HERE / "second_reading.json").read_text())
print("只看后来的利率变动，名次相关", round(look["score_on_yield_change_alone"]["ic"], 3))
print(pd.DataFrame(v["rank_against_return_split"]).round(3).to_string())
e = pd.DataFrame(v["money_year"]).T
print((8 * e[["mean", "error"]]).round(2).to_string())
r, f = v["years_yields_rose"], v["years_yields_fell"]
print("利率上升", len(r["years"]), "年，一年 %", round(8 * r["money"], 2))
print("利率下降", f["count"], "年，一年 %", round(8 * f["money"], 2))
