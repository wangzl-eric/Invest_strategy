# flake8: noqa: E402
"""When is a sell-off over? The exploration of G248 in cells, with numbers to change (2026-12-22).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-22_exploration_selloff-end`` builds ``eda.ipynb``
from these cells and runs them. Description only: no counted look, nothing written except the insider series under
data/ (not committed). The calculations are imported from ``selloff_end.py``, so that the notebook and the page cannot
drift apart. Lines and levels of the VIX are left out of the saved copy (Cboe's terms).
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 抛售什么时候算结束（可以动手的版本）
#
# 页面是结论，这一本是让你改了门槛自己看的。每一格从本机数据湖现算：改了参数，按 Shift+Enter 重算这一格；全部重来点菜单 Run → Run All Cells。
#
# 只做描述：不统计任何标志之后的收益，不记账。数据 1993 年到 2025 年 9 月。页面上的结论用的是下面这组默认值，它们在看任何标志以前就定好了；改了再看，只能当看看，不能当结果。

# %% [markdown]
# ## 1. 可以改的参数
# 改完这一格，从这里往下重跑。

# %%
import json
import os

import pandas as pd

from knowledge.shared.eda import explore_nb as nb
from knowledge.shared.eda import withheld

sys.path.insert(0, str(HERE))
import selloff_end as S  # 和页面是同一份计算

S.FALL = 0.10  # 离一年高点跌多少算一次下跌
S.REBOUND = 0.10  # 反弹多少以后又破位算假底
S.FRAC = 1 / 3  # 从顶上回落几分之一算“过顶”
S.WIDEN = 1.00  # 信用利差走阔多少个百分点算一次
PICK = "2007-10"  # 第 3 节细看哪一次下跌（写高点的年月）

R = json.loads(json.dumps(S.results(), default=S._plain))
R["summary"] = S.summary(R)
FALLS = R["falls"]
D = S.load()
PUBLIC = os.environ.get(withheld.PUBLIC_BUILD) == "1"  # 放进公开仓库的那一份
nb.names({"price": "标普 500 离高点", "vix": "VIX", "spread": "信用利差"}, colors={})

# %% [markdown]
# ## 2. 每一次下跌
# 一行一次。跌幅是百分数，长度是交易日。

# %%
nb.table(
    pd.DataFrame(
        {
            "高点": [f["high"] for f in FALLS],
            "低点": [f["low"] for f in FALLS],
            "跌幅%": [f["depth"] * 100 for f in FALLS],
            "交易日": [f["length"] for f in FALLS],
            "类别": [f["cause"]["name"] for f in FALLS],
            "假底数": [len(f["false_lows"]) for f in FALLS],
        }
    ).set_index("高点")
)

# %% [markdown]
# ## 3. 细看一次
# 改第 1 节的 `PICK`。图是价格离高点多远；下面的表列出这次下跌里每个标志响的日子、离低点几个交易日（负的是提前）、响了以后有没有再创新低。

# %%
fall = next(f for f in FALLS if f["high"].startswith(PICK))
close = D["close"]
start, low = pd.Timestamp(fall["high"]), pd.Timestamp(fall["low"])
stop = close.index[min(close.index.get_loc(low) + 126, len(close) - 1)]
seg = (close[start:stop] / close[start] - 1) * 100
nb.lines(seg.to_frame("price"), f"{fall['high']} 起的下跌", "%", height=320, digits=1)
nb.table(
    pd.DataFrame(
        [
            {
                "标志": S.SIGNS[k],
                "日期": x["date"],
                "离低点交易日": x["from_low"],
                "比低点高%": x["above_pct"],
                "之后又创新低": "是" if x["lower_followed"] else "否",
            }
            for k, v in fall["signs"].items()
            for x in (v or [])
        ]
    ).set_index("标志")
)

# %% [markdown]
# 同一段时间的 VIX 和信用利差。VIX 这张图只在本机画。

# %%
if PUBLIC:
    print(f"{withheld.MARK}VIX 派生的曲线不放进公开仓库（Cboe 的条款）。运行这一格就能看到。")
else:
    nb.lines(
        D["vix"][start:stop].to_frame("vix"), "这次下跌里的 VIX", "点", height=300, digits=1
    )

# %%
nb.lines(
    D["spread"][start:stop].to_frame("spread"),
    "这次下跌里的信用利差（Baa 减十年国债）",
    "百分点",
    height=280,
    digits=2,
)

# %% [markdown]
# ## 4. 标志放在一起数
# 提前响过：见底前至少响过一次的下跌数。响错回数：见底前总共响了几回。后两列是低点后十个交易日内新响的下跌数和早响还挂着的下跌数。

# %%
s = R["summary"]["signs"]
nb.table(
    pd.DataFrame(
        {
            "有数据": [s[k]["falls"] for k in S.SIGNS],
            "提前响过": [s[k]["early_falls"] for k in S.SIGNS],
            "响错回数": [s[k]["early_firings"] for k in S.SIGNS],
            "低点后10天内": [s[k]["within10"] for k in S.SIGNS],
            "早响还挂着": [s[k]["standing"] for k in S.SIGNS],
        },
        index=list(S.SIGNS.values()),
    ),
    digits=0,
)

# %% [markdown]
# ## 5. 假底和真底
# 每一格是“这个低点之后十个交易日内新响了的个数 / 有数据的个数”。

# %%
nb.table(
    pd.DataFrame(
        {
            "假底上新响": [
                f"{s[k]['false']['fired']}/{s[k]['false']['n']}" for k in S.SIGNS
            ],
            "真底上新响": [f"{s[k]['true']['fired']}/{s[k]['true']['n']}" for k in S.SIGNS],
        },
        index=list(S.SIGNS.values()),
    )
)

# %% [markdown]
# 有假底的那几次下跌，每个低点当天的读数。放进公开仓库的那一份不带 VIX 一列。

# %%
cols = {"rv": "实际波动", "sector": "创新低行业数", "volume": "成交额倍数", "spread": "信用利差"}
if not PUBLIC:
    cols = {"vix": "VIX", **cols}
rows = []
for f in FALLS:
    if not f["false_lows"]:
        continue
    for x, kind in [(x, "假底") for x in f["false_lows"]] + [(f["true_low"], "真底")]:
        rows.append(
            {
                "低点": x["date"],
                "哪种": kind,
                **{name: x["level"][k] for k, name in cols.items()},
            }
        )
nb.table(pd.DataFrame(rows).set_index("低点"))

# %% [markdown]
# 同一次下跌里，新低和上一个低点比，读数变低的次数 / 能比的次数。

# %%
p = R["summary"]["pairs"]
names = {
    "vix": "VIX",
    "rv": "实际波动",
    "sector": "创新低行业数",
    "volume": "成交额倍数",
    "spread": "信用利差",
}
nb.table(
    pd.DataFrame(
        {
            "假底接假底": [f"{p[k]['false'][0]}/{p[k]['false'][1]}" for k in names],
            "假底接真底": [f"{p[k]['true'][0]}/{p[k]['true'][1]}" for k in names],
        },
        index=list(names.values()),
    )
)

# %% [markdown]
# “真底上创新低的行业更少”这条线索，换几种量法再数一遍。每一格是变小的次数 / 能比的次数。

# %%
c = R["clue"]
nb.table(
    pd.DataFrame(
        {
            "真底比上一个低点小": [f"{w['true'][0]}/{w['true'][1]}" for w in c["ways"]],
            "假底比上一个假底小": [f"{w['false'][0]}/{w['false'][1]}" for w in c["ways"]],
        },
        index=[w["name"] for w in c["ways"]],
    )
)

# %% [markdown]
# 再放回当天：从一个反弹过的低点往后，指数每次收盘再创新低时，近三个月最低的行业是不是比那个低点当天少。列出看得到它的每一天、离最终低点还有几个交易日、还要再跌多少。

# %%
nb.table(
    pd.DataFrame(
        [
            {
                "日期": x["date"],
                "上一个低点": g["from"],
                "这一段的低点后来是": "真底" if g["final"] else "假底",
                "离最终低点交易日": x["to_final"],
                "还要再跌%": x["still_to_fall"],
            }
            for g in c["legs"]
            for x in g["seen"]
        ]
    ).set_index("日期")
)

# %% [markdown]
# 联储宣布新买债计划的日子。负数是在最终低点之前。

# %%
nb.table(
    pd.DataFrame(
        [
            {
                "宣布日": x["announced"],
                "买什么": x["words"],
                "离最终低点交易日": x["from_low"],
                "之后又创新低": "是" if x["lower_followed"] else "否",
            }
            for x in R["purchases"]
        ]
    ).set_index("宣布日")
)

# %% [markdown]
# ## 6. 信用利差走阔

# %%
nb.table(
    pd.DataFrame(
        [
            {
                "起点": w["low_day"],
                "利差顶": w["peak_day"],
                "起点%": w["low"],
                "顶%": w["peak"],
            }
            for w in R["widenings"]
        ]
    ).set_index("起点"),
    digits=2,
)

# %% [markdown]
# 这一本不下结论。要不要把哪条线索做成卡，看页面第 9 节，由研究主管决定。
