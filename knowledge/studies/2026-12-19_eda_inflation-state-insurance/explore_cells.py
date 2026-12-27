# flake8: noqa: E402
"""IDEA-104: the stock-bond correlation state, computed again from the lake cell by cell (G258, 2026-12-24).

``python -m knowledge.shared.eda notebook knowledge/studies/2026-12-19_eda_inflation-state-insurance`` builds
``eda.ipynb`` from these cells and runs them. Description only: no later return is sorted by the state or the vote,
no book is run, nothing is written. US data here start in 1993 (earlier years are reserved) and stop at 2021-12-31.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

# %% [markdown]
# # 股债一起涨跌的年代，债券还能不能当保险：自己动手看
#
# 问题只有一句：股票和国债同涨同跌的时候（通胀年代常见），要不要给手里的国债加一道“跌久了就先卖出”的保险？
#
# 这一本让你换一个国家、换一个窗口、换一天，重新算一遍。改了第一个代码格里的参数，从那里往下按 Shift+Enter；全部重来点菜单 Run → Run All Cells。
#
# 之后的收益不在这里看：那是算次数的检验，做过的结果在下面的记录里。

# %% [markdown]
# ## 1. 参数
# `MARKET` 是国家：US 美国、DE 德国、GB 英国、JP 日本、CA 加拿大、AU 澳大利亚、FR 法国、SE 瑞典。
# `START`、`END` 是数据起止日。日本的数从二〇〇五年左右才够算。这里只能从 1993 年起（更早的年份留给以后的检验），到 2021 年底为止（这项研究的终点）。
# `DAYS` 是美国算股债相关用的交易日数，`MONTHS` 是其他国家用的月数。`DATE` 是第 7 节手算的那一天。

# %%
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from core.paths import shared_path
from knowledge.shared.eda import explore as X
from knowledge.shared.eda import explore_nb as E

MARKET = "US"
START = "1993-01-01"
END = "2021-12-31"
DAYS = 252
MONTHS = 36
DATE = "2021-06-30"

START = max(pd.Timestamp(START), pd.Timestamp(E.FIRST))
END = min(pd.Timestamp(END), pd.Timestamp("2021-12-31"))
CN = dict(US="美国", DE="德国", GB="英国", JP="日本", CA="加拿大", AU="澳大利亚", FR="法国", SE="瑞典")
E.names({"bd": "10 年期国债", "stk": "股票", "y": "10 年期收益率", "s": "3 个月利率"})
print(f"看 {CN[MARKET]}，{START:%Y-%m-%d} 到 {END:%Y-%m-%d}")

# %% [markdown]
# ## 2. 这是什么东西
# 这里说的“国债仓位”是：一直拿着一张剩 10 年的国债。它每个月赚两样东西：利息减去短期利率，加上价格变动。
#
# $$r_m = \frac{y_{m-1}-s_{m-1}}{12} - D\,(y_m-y_{m-1})$$
#
# 符号说明：$y$ 是 10 年期收益率，$s$ 是 3 个月利率，$D$ 是久期（收益率升 1 个百分点，价格大约跌百分之几）。
#
# 怎么看：第一张图是收益率本身；下面的表用 `DATE` 所在的月份把公式手算一遍。说明什么：收益率往上走，这条仓位就亏。美国按日算再连乘，所以和用月末数字手算的略有出入。


# %%
def fred(series):
    return E.fred(series, str(START.date()), str(END.date()))


def duration(y):  # 面值发行的 10 年期国债的久期
    y = y.where(y != 0, 1e-6)
    return (1 - (1 + y / 2) ** -20) / y


def sleeve(f, per_year):
    return (f.y.shift() - f.s.shift()) / per_year - duration(f.y.shift()) * f.y.diff()


def load(code):
    """月度表（收益率、短期利率、股票和国债的超额收益）；美国另给日度表。"""
    if code == "US":
        d = (
            pd.concat({"y": fred("DGS10"), "s": fred("DTB3")}, axis=1).ffill().dropna()
            / 100
        )
        d["bd"] = sleeve(d, 252)
        k = pd.read_parquet(
            shared_path(
                "data_lake/clean/ken_french/factors/us/native", "table=ff3_daily"
            ),
            filters=[("date", ">=", START), ("date", "<=", END)],
        )
        d["stk"] = k[k.series == "Mkt-RF"].set_index("date")["value"]
        d = d.dropna()
        m = (1 + d[["stk", "bd"]]).resample("ME").prod() - 1
        return m.join(d[["y", "s"]].resample("ME").last()), d
    ids = dict(
        y=f"IRLTLT01{code}M156N", s=f"IR3TIB01{code}M156N", p=f"SPASTT01{code}M661N"
    )
    f = pd.concat({k: fred(v) for k, v in ids.items()}, axis=1)
    f[["y", "s"]] /= 100
    f["bd"] = sleeve(f, 12)
    f["stk"] = f.p.pct_change(fill_method=None) - f.s.shift() / 12
    f.index = f.index + pd.offsets.MonthEnd(0)
    return f[["y", "s", "stk", "bd"]].dropna(), None


m, d = load(MARKET)
E.lines(m[["y", "s"]] * 100, f"{CN[MARKET]}：长短利率，最后一个月 10 年期是 {m.y.iloc[-1]:.2%}", "%")
at = m.loc[: pd.Timestamp(DATE) + pd.offsets.MonthEnd(0)].tail(2)
a, b = at.iloc[0], at.iloc[1]
D = float(duration(at.y).iloc[0])
carry, price = (a.y - a.s) / 12, -D * (b.y - a.y)
# fmt: off
hand = {"上月末收益率%": a.y * 100, "上月末短期利率%": a.s * 100, "本月末收益率%": b.y * 100, "久期": D,
        "利息部分%": carry * 100, "价格部分%": price * 100, "手算合计%": (carry + price) * 100, "实际记的%": b.bd * 100}
# fmt: on
E.table(pd.DataFrame(hand, index=[f"{at.index[1]:%Y-%m}"]), digits=2)

# %% [markdown]
# ## 3. 月收益长什么样
# 怎么看：柱子是实际的月数，黑线是同样宽度的正态分布（钟形曲线）应该有的月数；横轴单位是“离平均几个标准差”。偏度为负表示大跌比大涨多；超额峰度大于零表示极端的月份比钟形曲线多。
#
# 说明什么：股票的左尾明显比右尾长。国债的尾巴轻得多，但坏月份一样会来，看表里的日期。

# %%
fig = make_subplots(1, 2, subplot_titles=["10 年期国债", "股票"], shared_yaxes=True)
rows = {}
for i, (c, color) in enumerate([("bd", E.SLOTS[0]), ("stk", E.SLOTS[1])]):
    x = m[c]
    z = (x - x.mean()) / x.std()
    fig.add_histogram(
        x=z,
        xbins=dict(start=-6, end=6, size=0.5),
        marker_color=color,
        showlegend=False,
        row=1,
        col=i + 1,
    )
    g = np.linspace(-4, 4, 81)
    fig.add_scatter(
        x=g,
        y=len(x) * 0.5 * np.exp(-g * g / 2) / np.sqrt(2 * np.pi),
        line=dict(color=E.INK),
        name="正态",
        showlegend=False,
        row=1,
        col=i + 1,
    )
    worst_, best_ = f"{x.idxmin():%Y-%m}", f"{x.idxmax():%Y-%m}"
    label = "10 年期国债" if c == "bd" else "股票"
    rows[label] = [x.skew(), x.kurt(), x.min() * 100, worst_, x.max() * 100, best_]
fig.update_layout(
    title=dict(
        text=f"<b>{CN[MARKET]}：股票月收益偏度 {m.stk.skew():.1f}，国债 {m.bd.skew():.1f}</b>",
        x=0,
        font=dict(size=15),
    ),
    template="none",
    height=340,
)
fig.update_yaxes(title_text="月数", col=1)
fig.update_xaxes(title_text="标准差倍数")
fig.show()
E.table(
    pd.DataFrame(rows, index=["偏度", "超额峰度", "最差月%", "哪个月", "最好月%", "哪个月 "]).T, digits=2
)

# %% [markdown]
# ## 4. 什么时候一起跌
# 怎么看：图是各自从前期高点回落了多少，灰底是美国经济衰退期。第一张表是股票最差的十个月里国债同月怎样；第二张表按十年数：股票下跌的月份里，国债同月也跌的占几成。
#
# 说明什么：默认的美国数据里，九十年代股票一跌、国债常常跟着跌；两千年以后少得多。这就是这张卡要分开对待的两种环境。

# %%
wealth = (1 + m[["bd", "stk"]]).cumprod()
dd = (wealth / wealth.cummax().clip(lower=1) - 1) * 100
E.lines(
    dd, f"{CN[MARKET]}：最深回落，国债 {dd.bd.min():.0f}%，股票 {dd.stk.min():.0f}%", "%", digits=1
)
worst = m.nsmallest(10, "stk")[["stk", "bd"]] * 100
worst.index = worst.index.strftime("%Y-%m")
E.table(worst, caption="股票最差的十个月，国债同月（%）")
ten = (m.index.year // 10 * 10).astype(str) + " 年代"
down = m[m.stk < 0]
E.table(
    pd.DataFrame(
        {
            "股票下跌月数": down.groupby(ten[m.stk < 0]).size(),
            "其中国债也跌的占比%": down.bd.lt(0).groupby(ten[m.stk < 0]).mean() * 100,
            "全部月份的股债相关": m.groupby(ten)[["stk", "bd"]].corr().xs("stk", level=1).bd,
        }
    ),
    digits={"股票下跌月数": 0, "其中国债也跌的占比%": 0, "全部月份的股债相关": 2},
)

# %% [markdown]
# ## 5. 放在宏观状态里看
# 怎么看：每一行是一类月份，只给这类月份的平均。衰退用美国官方划定的日期；通胀用美国 CPI 同比；紧张的月份指美股当月日波动排在最高的五分之一。看别的国家时，这三种分组仍是美国的，只当参照。
#
# 说明什么：股债相关是两者同向的程度，从负一到一。默认的美国数据里，紧张月份股票平均大跌、国债平均大涨，相关也比平静月份更负：那时国债多半在帮忙。这是同一个月的事实，当时未必知道。

# %%
cpi = E.fred("CPIAUCSL", E.FIRST, str(END.date()))
yoy = (cpi.pct_change(12) * 100).dropna()
yoy.index = yoy.index.to_period("M")
per = m.index.to_period("M")
rec = X.recession_months(X.nber_cycles(), per).to_numpy() == 1
inf = yoy.reindex(per).to_numpy()
us_k = pd.read_parquet(
    shared_path("data_lake/clean/ken_french/factors/us/native", "table=ff3_daily"),
    filters=[("date", ">=", START), ("date", "<=", END)],
)
vol = (
    us_k[us_k.series == "Mkt-RF"]
    .set_index("date")["value"]
    .resample("ME")
    .std()
    .reindex(m.index)
)
hot = (vol >= vol.quantile(0.8)).to_numpy()
# fmt: off
groups = {"全部月份": np.ones(len(m), bool), "衰退": rec, "不衰退": ~rec, "通胀低于 2%": inf < 2,
          "通胀 2% 到 4%": (inf >= 2) & (inf <= 4), "通胀高于 4%": inf > 4, "市场紧张": hot, "市场平静": ~hot}
# fmt: on
# fmt: off
tab = pd.DataFrame({k: {"月数": int(v.sum()), "股票年化%": m.stk[v].mean() * 1200, "国债年化%": m.bd[v].mean() * 1200,
                        "股债相关": m.stk[v].corr(m.bd[v])} for k, v in groups.items()}).T
# fmt: on
tab["月数"] = tab["月数"].astype(int)
E.table(tab, digits={"月数": 0, "股票年化%": 1, "国债年化%": 1, "股债相关": 2})
E.bars(
    tab[["股债相关"]],
    f"{CN[MARKET]}：紧张月份的股债相关是 {tab.股债相关['市场紧张']:.2f}，平静月份 {tab.股债相关['市场平静']:.2f}",
    "相关系数",
    digits=2,
)

# %% [markdown]
# ## 6. 这张卡看的信号：股债相关是不是大于零
# 怎么看：线是过去一段时间股票和国债收益的相关系数。大于零叫“通胀状态”，这时才考虑保险；小于零时国债本身就在对冲股票，一直拿着。
#
# 说明什么：美国在两千年前后从大多为正转为大多为负。在零附近时状态会来回翻几次，离零远的时候能持续好几年。


# %%
def state_rho(code, days=DAYS, months=MONTHS):
    mm, dd_ = load(code)
    x, n = (dd_, days) if dd_ is not None else (mm, months)
    return x.stk.rolling(n).corr(x.bd).dropna()


rho = state_rho(MARKET)
on = rho > 0
switches = int(on.astype(int).diff().abs().sum())
E.lines(
    rho.to_frame("股债相关"),
    f"{CN[MARKET]}：相关大于零的时间占 {on.mean():.0%}，换了 {switches} 次",
    "相关系数",
)

# %% [markdown]
# ## 7. 手算一天：那天规则会说什么
# 怎么看：先用窗口里的收益算相关系数（协方差除以两个标准差的乘积），再看国债过去 12 个整月累计是涨是跌。
#
# 说明什么：只有“相关大于零”并且“过去 12 个月在跌”同时成立，规则才让你离开国债。改 `DATE` 换一天试。

# %%
x, n = (d, DAYS) if d is not None else (m, MONTHS)
day = min(pd.Timestamp(DATE), END)
w = x.loc[:day].tail(n)
cov = ((w.stk - w.stk.mean()) * (w.bd - w.bd.mean())).sum() / (len(w) - 1)
r = cov / (w.stk.std() * w.bd.std())
past = m.bd.loc[:day].tail(12)  # 只用到那天为止走完的整月
total = (1 + past).prod() - 1
says = "先卖出国债" if r > 0 and total < 0 else "拿着国债"
# fmt: off
hand = {"窗口从": f"{w.index[0]:%Y-%m-%d}", "到": f"{w.index[-1]:%Y-%m-%d}", "股债相关": r, "国债过去12个月%": total * 100, "规则说": says}
# fmt: on
E.table(pd.DataFrame(hand, index=[f"{day:%Y-%m-%d}"]), digits=2)

# %% [markdown]
# ## 8. 从原始数据重算研究里的一项检查：各个十年的股债相关
# 怎么看：每行一个国家。带“年代”的几列是那十年里股债相关的平均（九十年代从攒够一个窗口算起，二零二零年代只有两年）；后面是处在通胀状态的时间占比、状态换了几次。
#
# 说明什么：这些国家的符号大体一起从正变负，日本几乎一直是负的。研究记录是从六十年代算起的，这里从九十年代起，所以占比和换的次数比记录里的小；两千和两千一十两个年代的平均才可以直接对照。

# %%
table = {}
for code in CN:
    s = state_rho(code)
    if s.empty:  # 日本的短期利率从 2002 年才有，截止日太早时没有数
        continue
    by = s.groupby(s.index.year // 10 * 10).mean()
    table[CN[code]] = {
        **{f"{k} 年代": v for k, v in by.items()},
        "通胀状态占比%": (s > 0).mean() * 100,
        "换了几次": int((s > 0).astype(int).diff().abs().sum()),
        "从哪年起": str(s.index[0].year),
    }
table = pd.DataFrame(table).T
E.table(
    table, digits={c: 2 for c in table.columns if "年代" in c} | {"通胀状态占比%": 0, "换了几次": 0}
)

# %% [markdown]
# ## 9. 自己试
# - 改 `WINDOWS`：窗口短，状态换得勤；窗口长，换得少、也更慢。
# - 把 `MARKET` 改成 `"DE"` 或 `"JP"`，从第 1 节往下重跑。
# - 把 `END` 改到 `"1999-12-31"`，只看九十年代。

# %%
WINDOWS = [126, 252, 504] if d is not None else [24, 36, 60]
unit = "天" if d is not None else "个月"
many = {f"{k} {unit}": state_rho(MARKET, days=k, months=k) for k in WINDOWS}
E.table(
    pd.DataFrame(
        {
            "通胀状态占比%": {k: (s > 0).mean() * 100 for k, s in many.items()},
            "换了几次": {
                k: int((s > 0).astype(int).diff().abs().sum()) for k, s in many.items()
            },
        }
    ),
    digits=0,
)
E.lines(pd.DataFrame(many).dropna(), f"{CN[MARKET]}：三种窗口下的股债相关", "相关系数")
