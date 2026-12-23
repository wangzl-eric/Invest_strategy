# flake8: noqa: E402
"""The page "美股：什么时候少拿一点" in cells (G279): the same tables, computed again, with parameters to change.

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-23_exploration_when-to-hold-less-stock`` builds
``eda.ipynb`` from these cells and runs them. Description only: no return after a gauge, no counted look, nothing
written, no date before 1993 or after 2025-09-30. Every rule comes from ``shares.py``, so that the notebook and the page
cannot drift apart. VIX is read from FRED and shown as counts and shares only.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 美股：什么时候少拿一点（可以动手的版本）
#
# 页面是结论，这一本让你自己改参数看。每一格都从本机的数据现算：改了参数，按 Shift+Enter 重算这一格；全部重来点菜单 Run → Run All Cells。
#
# 只做描述：讲当天、当月发生了什么。不算“开关亮了以后股票涨跌多少”，那要另外做正式检验。恐慌指数的逐日数值有版权，这里只出现次数和比例。

# %% [markdown]
# ## 1. 可以改的参数
# 表里先看一眼：每只基金从哪天开始、一年波动多大。

# %%
import numpy as np
import pandas as pd

from knowledge.shared.eda import explore_nb as nb

sys.path.insert(0, str(HERE))
import shares as S  # the page's own rules: gauges, falls, phases, policy dates

DANGER = ["spike", "term", "rv_high", "trend", "drawdown"]  # 要放在一起比的开关
WORST = 0.10  # “最差的月份”取多少：0.10 就是最差的十分之一
SPLIT = "2020-01"  # 前后两段从哪个月分开
LAGS = [1, 5, 21, 63, 126, 252]  # 波动记忆看隔多少个交易日

FUNDS = {
    "SPY": "标普 500",
    "IWM": "美国小盘股",
    "EFA": "发达市场股票",
    "EEM": "新兴市场股票",
    "IEF": "七到十年期国债",
    "TLT": "二十年以上国债",
    "GLD": "黄金",
    "GSG": "大宗商品",
}
nb.names({**S.GAUGES, **FUNDS})
d = S.load()
g = S.gauges(d)
prices = {"SPY": d["spy"], **d["funds"]}
nb.table(
    pd.DataFrame(
        {
            "第一天": {k: v.first_valid_index() for k, v in prices.items()},
            "最后一天": {k: v.last_valid_index() for k, v in prices.items()},
            "一年波动%": {
                k: v.pct_change().std() * np.sqrt(252) * 100 for k, v in prices.items()
            },
        }
    )
)

# %% [markdown]
# ## 2. 开关什么时候亮
# 看什么：先看“亮着的日子”和“每次几天”。亮得短的开关，月末那天多半已经灭了，按月调仓的人看不到。

# %%
sw = S.switches(d, g)
rows = pd.DataFrame(sw["rows"]).set_index("key")
nb.table(
    pd.DataFrame(
        {
            "从哪天开始": rows["from"].astype(str).str[:10],
            "亮着的日子%": rows["share"] * 100,
            "亮过几次": rows["spells"],
            "每次几天": rows["mean_spell"],
            "月末亮着": rows["month_ends_on"],
            "月末总数": rows["month_ends"],
            "亮过的月份": rows["months_touched"],
            "其中月末已灭": rows["touched_not_at_end"],
        }
    )
)
by_year = pd.DataFrame(sw["year"]).astype(float) * 100
nb.heat(by_year[DANGER], "每年有百分之几的日子亮着", digits=0, limit=100, height=900)

# %% [markdown]
# ## 3. 它们说的是同一件事吗
# 看什么：挑一行，这个开关亮着的日子里，别的开关有百分之几的日子也亮着。最下面一行是平时的比例。

# %%
pair = pd.DataFrame(
    {
        b: {
            a: np.nan if a == b else g.loc[(g[a] == 1) & g[b].notna(), b].mean() * 100
            for a in DANGER
        }
        for b in DANGER
    }
)
pair.loc["平时"] = {b: g[b].mean() * 100 for b in DANGER}
nb.heat(pair, "一个亮着时，另一个也亮着的日子占比（%）", digits=0, limit=100, height=420)
together = g[DANGER].dropna()
count = together.sum(axis=1).value_counts().sort_index()
nb.table(
    pd.DataFrame({"天数": count.astype(int), "占比%": count / count.sum() * 100}).rename(
        index=lambda n: f"亮 {int(n)} 个"
    )
)

# %% [markdown]
# ## 4. 在每次下跌里，第一次亮是什么时候
# 看什么：从高点算起，亮的那天已经跌了百分之几。空格是一直没亮，或者那时还没有数据。

# %%
fs = S.falls(d["spy"])
t = S.timing(d, g, fs)
first = pd.DataFrame([x for x in t["rows"] if x["state"] == "on"])
first["high"] = first["high"].dt.strftime("%Y-%m-%d")
lost = first.pivot(index="high", columns="gauge", values="lost") * 100
lost = lost.reindex([f["high"].strftime("%Y-%m-%d") for f in fs])[DANGER]
lost.insert(0, "最后跌了", [f["depth"] * 100 for f in fs])
lost["跌了几天"] = [f["down_sessions"] for f in fs]
lost["爬回几天"] = [f["back_sessions"] for f in fs]
nb.table(lost, caption="第一次亮那天已经跌了多少（%）")
summary = pd.DataFrame(t["summary"]).T.loc[DANGER]
nb.table(
    pd.DataFrame(
        {
            "能读的下跌": summary["readable"].astype(int),
            "亮过": summary["came_on"].astype(int),
            "高点后几天（中位数）": summary["median_sessions"].astype(float),
            "那天已跌%（中位数）": summary["median_lost"].astype(float) * 100,
        }
    )
)

# %% [markdown]
# ## 5. 下跌途中、爬回来的路上、其余的日子
# 看什么：第一根高、后两根低，才是分得清的开关。低点在哪天要事后才知道，所以这张图只描述历史。

# %%
ph = S.phases(d, g, fs)
share = pd.DataFrame(ph["share"]).T[["fall", "climb", "other"]].astype(float) * 100
share.columns = ["下跌途中", "爬回原来的高点", "其余"]
nb.bars(share.loc[DANGER], "开关亮着的日子占比", "%", digits=0)

# %% [markdown]
# ## 6. 每天和每月的涨跌
# 看什么：两头的柱子高出黑线，就是肥尾。每天的尾巴很肥，每月的没那么肥，但偏向下跌。

# %%
r = d["ret"].dropna()
m = S.monthly(r)
nb.histograms(r.to_frame("SPY"), "每天的涨跌，横轴是几个标准差", columns=1)
nb.table(
    pd.DataFrame(
        {
            k: {
                "个数": len(x),
                "平均%": x.mean() * 100,
                "中位数%": x.median() * 100,
                "标准差%": x.std() * 100,
                "偏度": x.skew(),
                "三倍标准差以外": int(((x - x.mean()).abs() > 3 * x.std()).sum()),
            }
            for k, x in (("每天", r), ("每月", m))
        }
    ).T,
    digits=2,
)

# %% [markdown]
# ## 7. 波动有记忆，方向没有
# 看什么：第一根柱子是涨跌的大小，过了几个月还像；第二根是方向，隔一天就接近零。

# %%
nb.bars(
    pd.DataFrame(
        {
            "涨跌的大小": [r.abs().autocorr(k) for k in LAGS],
            "涨跌的方向": [r.autocorr(k) for k in LAGS],
        },
        index=[f"隔 {k} 天" for k in LAGS],
    ),
    "今天和以后某一天有多像",
    "相关",
    digits=2,
)

# %% [markdown]
# ## 8. 物价、美联储、衰退：同一个月里股票怎样
# 看什么：平均和中位数一起看。平均很低、中位数不低，说明是少数很坏的月份拖下来的。

# %%
mac = S.macro(d, fs)
groups = {"衰退中": mac["in_recession"], "衰退以外": mac["outside"]}
groups |= {f"物价同比 {k}": v for k, v in mac["cpi"].items()}
groups |= {f"美联储{k}": v for k, v in mac["fed"].items()}
nb.table(
    pd.DataFrame(
        {
            k: {
                "月数": int(v["n"]),
                "平均%": v["mean"] * 100,
                "中位数%": v["median"] * 100,
                "t 值": v["t"],
                "跌的月份%": v["down_share"] * 100,
            }
            for k, v in groups.items()
        }
    ).T,
    digits=2,
    caption="同一个月里，标普 500 比国库券多赚多少",
)
nb.table(
    pd.DataFrame(mac["recessions"])
    .set_index("peak")[
        [
            "high_vs_peak",
            "cut_vs_peak",
            "spread_vs_peak",
            "low_vs_peak",
            "trough_vs_peak",
        ]
    ]
    .rename(
        columns={
            "high_vs_peak": "股市高点",
            "cut_vs_peak": "第一次降息",
            "spread_vs_peak": "信用利差最高",
            "low_vs_peak": "股市低点",
            "trough_vs_peak": "衰退结束",
        }
    ),
    caption="离衰退开始几个月（负数是在它之前）。信用利差：穆迪 Baa、Aaa 收益率，经 FRED（圣路易斯联储）；版权归穆迪",
)

# %% [markdown]
# ## 9. 股票最差的月份里，别的东西怎样
# 看什么：国债那两行，分界以前是正的，以后是负的。改上面的 WORST 和 SPLIT，看结论变不变。

# %%
out = {}
for k, x in d["funds"].items():
    both = pd.concat([m, S.monthly(x.pct_change().dropna()).iloc[1:]], axis=1).dropna()
    both.columns = ["s", "x"]
    w = both.nsmallest(int(round(len(both) * WORST)), "s")
    before, after = w.x[w.index < SPLIT], w.x[w.index >= SPLIT]
    out[k] = {
        "和标普 500 的相关": both.s.corr(both.x),
        "分界前平均%": before.mean() * 100,
        "分界前月数": len(before),
        "分界后平均%": after.mean() * 100,
        "分界后月数": len(after),
    }
nb.table(pd.DataFrame(out).T, digits=2)

# %% [markdown]
# ## 10. 分年代，都调到一年 10% 的波动
# 看什么：夏普比率（每承担一份波动，比国库券多赚几份）和同样波动下的最大回撤。放大的倍数用了整段历史，只为比较。

# %%
dec = pd.DataFrame(S.decades(d)).set_index("name")
nb.table(
    pd.DataFrame(
        {
            "一年赚%": dec["ann_return"] * 100,
            "实际波动%": dec["vol"] * 100,
            "夏普比率": dec["sharpe"],
            "最大回撤%（10% 波动）": dec["maxdd"] * 100,
            "最差十分之一月份%（10% 波动）": dec["worst_tenth"] * 100,
        }
    ),
    digits=2,
)
