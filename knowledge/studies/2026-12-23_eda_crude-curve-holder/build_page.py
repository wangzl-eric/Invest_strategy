"""The Chinese exploration page of IDEA-060. Every number in the text is computed here from oil.py.

2026-12-23. Same-day and same-month description only: no later return is read.
Usage (repo root): python knowledge/studies/2026-12-23_eda_crude-curve-holder/build_page.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import oil  # noqa: E402

from knowledge.shared.book_chart import plotly_script  # noqa: E402
from knowledge.shared.eda import explore as ex  # noqa: E402
from knowledge.shared.eda.data import load_cash, load_fred, load_regimes  # noqa: E402
from knowledge.shared.notation import notation_table  # noqa: E402
from knowledge.shared.page_look import INK  # noqa: E402

OUT = HERE / "2026-12-23_IDEA-060_原油基金换月_数据探索.html"
BLUE, ORANGE, GREEN, GREY = "#257de0", "#f47230", "#00b894", "#8c959f"
CON, BAK = "近月便宜", "近月更贵"
ZH = {"contango": CON, "backwardation": BAK}
COLOR = {"contango": ORANGE, "backwardation": BLUE}
CONFIG = {
    "displaylogo": False,
    "displayModeBar": False,
    "responsive": True,
    "plotlyServerURL": "",
}
CSS = (
    "body{max-width:940px}.box li{margin:7px 0}.math{overflow-x:auto;font-size:1.08em;margin:10px 0}"
    ".wide{overflow-x:auto;max-width:100%}.notation{overflow-x:auto}.small{color:#57606a;font-size:.86em}"
    ".how{color:#57606a}"
    "@media(max-width:500px){td,th{padding:4px 5px;font-size:12px}}"
)
_fig, _tab, _toc = [0], [0], []


def h2(title):
    n = len(_toc) + 1
    _toc.append((n, title))
    return f"<h2 id='s{n}'>{n}　{title}</h2>"


def table(title, head, rows):
    _tab[0] += 1
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return (
        f"<p class='cap'>表 {_tab[0]}　{title}</p><div class='wide'><table>"
        f"<thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>"
    )


def chart(title, fig, how, means, height=340, legend=True, top=16):
    _fig[0] += 1
    fig.update_layout(
        template="plotly_white",
        font=dict(family="PingFang SC, sans-serif", size=12, color=INK),
        margin=dict(l=8, r=12, t=max(top, 40) if legend else top, b=36),
        height=height,
        showlegend=legend,
        legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom"),
    )
    fig.update_yaxes(automargin=True)
    fig.update_xaxes(automargin=True)
    div = fig.to_html(full_html=False, include_plotlyjs=False, config=CONFIG)
    return (
        f"<p class='cap'>图 {_fig[0]}　{title}</p>{div}<p class='how'><b>怎么看：</b>{how}</p>"
        f"<p class='means'><b>说明什么：</b>{means}</p>"
    )


def pc(x, k=1, sign=True):
    x = round(100 * float(x), k) + 0.0
    return (f"{x:+.{k}f}%" if sign else f"{x:.{k}f}%").replace("-", "−")


def pt(x, k=1):
    """A log return as percentage points (they add up)."""
    return f"{round(100 * float(x), k) + 0.0:+.{k}f}".replace("-", "−")


def num(x, k=2):
    return f"{round(float(x), k) + 0.0:.{k}f}".replace("-", "−")


def shade(fig, start="1993-01", **kw):
    for _, c in ex.nber_cycles().iterrows():
        if c["trough"] > pd.Period(start, "M"):
            fig.add_vrect(
                x0=(c["peak"] + 1).start_time,
                x1=c["trough"].end_time,
                fillcolor=GREY,
                opacity=0.22,
                line_width=0,
                **kw,
            )


def bar(x, y, name, color, k=1, **kw):
    return go.Bar(
        x=x,
        y=y,
        name=name,
        marker_color=color,
        hovertemplate="%{x}：%{y:." + str(k) + "f}<extra>" + name + "</extra>",
        **kw,
    )


def mathml(rows):
    """One displayed formula, drawn by the browser itself (no script from outside)."""
    return (
        f"<div class='math'><math xmlns='http://www.w3.org/1998/Math/MathML' display='block'>"
        f"<semantics><mrow>{rows[0]}</mrow><annotation encoding='application/x-tex'>{rows[1]}"
        "</annotation></semantics></math></div>"
    )


def sub(a, b):
    return f"<msub><mi>{a}</mi><mi>{b}</mi></msub>"


class Numbers:
    """Everything the page quotes, computed once."""

    def __init__(self):
        self.p = oil.nearby()
        self.m = oil.monthly()
        self.s = oil.slope(self.p)
        self.fr = oil.macro_happened().reindex(self.m.index)
        self.known = oil.macro_monthly().reindex(self.m.index)
        self.f = oil.funds()
        self.ret = self.f["ret"]
        self.split = oil.fund_split()
        self.stf = self.m["state"].reindex(self.split.index)
        self.sp = oil.spells(self.m["state"])
        self.year = self.m.groupby(self.m.index.year)
        r = self.ret
        self.sim = pd.DataFrame(
            {
                c: (1 + r[c].dropna())
                .groupby(r[c].dropna().index.to_period("M"))
                .prod()
                - 1
                for c in oil.FUNDS
            }
        )
        self.cash = (1 + load_cash(r.index)).groupby(r.index.to_period("M")).prod() - 1

    def total(self, fund, year):
        return (1 + self.ret[fund].loc[str(year)].dropna()).prod() - 1

    def front(self, year):
        a = self.p[1].loc[:f"{year - 1}-12"].dropna().iloc[-1]
        b = self.p[1].loc[:f"{year}-12"].dropna().iloc[-1]
        return a, b, b / a - 1


def conclusion(n):
    a = 12 * n.split.mean()
    m, sp = n.m, n.sp
    share = (m["state"] == "contango").mean()
    long_ = sp[sp["n"] >= 6]
    past = m["d_front"].rolling(12).sum()
    rho = m["s_avg"].corr(past, method="spearman")
    low = m[n.fr["cpi_yoy"] <= 1.5]
    g = n.split.groupby(n.stf)["roll"]
    con = n.stf == "contango"
    tank = con & oil.full_tank_months(n.split.index)
    roll = n.split["roll"]
    rec = n.fr["recession"] == 1
    cheap = m["state"] == "contango"
    uso = oil.same_volatility(
        n.sim.loc["2008-01":"2025-09", ["USO", "SPY"]], n.cash
    ).loc["USO", "sharpe"]
    return (
        "<div class='box'><b>先看结论</b><ul>"
        f"<li><b>“近月便宜、远月贵时，拿原油基金的人在付钱”这句话是对的，但它是一道算术题，不是一个发现。</b>"
        f"2006 年 5 月到 2020 年 3 月，美国最大的原油基金 USO 平均每年 {pt(a['USO'])} 个百分点，其中油价本身 {pt(a['front'])}，"
        f"换月 {pt(a['roll'])}，利息 {pt(a['bills'])}，费用和误差 {pt(a['rest'])}。换月这一块，看当时的期货价格就能算出来。</li>"
        f"<li><b>这笔账单很大，也很不均匀。</b>近月便宜的月份，基金同月平均被换月拿走 {pc(-g.mean()['contango'], 1, False)}，中位数只有 {pc(-g.median()['contango'], 1, False)}。"
        f"2008 年底到 2009 年年中、2015–2016 年这 {int(tank.sum())} 个月，占了全部换月损失的 {pc(roll[tank].sum() / roll[con].sum(), 0, False)}；去掉它们，其余 {int((con & ~tank).sum())} 个月平均每月还是要付 {pc(-roll[con & ~tank].mean(), 1, False)}。</li>"
        f"<li><b>近月便宜还是更贵，一旦形成就能维持很久，所以真正独立的例子很少。</b>1993 年以来 {len(m)} 个月里，{pc(share, 0, False)} 的月份近月便宜。"
        f"其中 {len(long_)} 段半年以上的行情占了 {pc(long_['n'].sum() / len(m), 0, False)} 的时间，最长一段 {int(sp['n'].max())} 个月。</li>"
        f"<li><b>近月便宜多半出现在油价跌过、通胀低的时候。</b>过去 12 个月油价跌得越多，近月越便宜（排序相关 {num(rho)}，1 = 完全同步）；"
        f"通胀不到 1.5% 的 {len(low)} 个月里，{pc((low['state'] == 'contango').mean(), 0, False)} 是近月便宜。经济衰退里也多一些（{pc(cheap[rec].mean(), 0, False)}，平时 {pc(cheap[~rec].mean(), 0, False)}），但只有三次衰退。</li>"
        "<li><b>建议：收窄。</b>只当作“拿原油基金这个月要付多少保管费”的提醒，给真的持有原油基金的组合看；不当成单独赚钱的办法，"
        "也不推广到汽油和天然气。看之前先把国库券利息加回去。它能不能让组合更好，这一页没有检验。"
        f"还要提防一个假象：USO 从 2008 年起本来就没赚到超过现金的钱（夏普比率 {num(uso)}，即每承担 1 份波动倒亏 {num(-uso)} 份），任何“少拿原油”的规矩事后看都会显得好。</li>"
        "</ul></div>"
    )


def sec_what(n):
    p = n.p
    days = [
        ("2009-01-15", "2009-01-15 油罐快满", ORANGE),
        ("2016-01-15", "2016-01-15 供给过剩", "#b8860b"),
        ("2022-06-08", "2022-06-08 缺油", BLUE),
        ("2024-03-28", "2024-03-28 小幅缺油", GREEN),
    ]
    fig = go.Figure()
    for d, name, c in days:
        row = p.loc[d]
        fig.add_trace(
            go.Scatter(
                x=["近月", "第 2 个月", "第 3 个月", "第 4 个月"],
                y=100 * row.to_numpy() / row[1],
                name=name,
                mode="lines+markers",
                line=dict(color=c, width=2),
                hovertemplate="%{x}：%{y:.1f}<extra>" + name + "</extra>",
            )
        )
    fig.update_yaxes(title="近月价格 = 100")
    j = p.loc["2009-01-15"]
    v = n.f["close"] * n.f["volume"]
    usd = (v.loc["2025-01":].mean() / 1e6).round(1)
    a, b, chg = n.front(2009)
    y = n.split.groupby(n.split.index.year).sum()
    yrs = list(range(2007, 2024))
    f2 = go.Figure()
    f2.add_trace(bar(yrs, [100 * n.front(k)[2] for k in yrs], "近月油价涨跌", GREY))
    f2.add_trace(bar(yrs, [100 * n.total("USO", k) for k in yrs], "USO 基金总回报", BLUE))
    f2.update_yaxes(title="当年涨跌（%）")
    f2.update_xaxes(dtick=2)
    lag = [k for k in yrs if n.total("USO", k) < n.front(k)[2]]
    formula = mathml(
        (
            f"{sub('R', 't')}<mo>=</mo><mi>Δ</mi>{sub('P', 't')}<mo>+</mo>{sub('Y', 't')}<mo>+</mo>{sub('I', 't')}<mo>−</mo>{sub('F', 't')}",
            r"R_t=\Delta P_t+Y_t+I_t-F_t",
        )
    ) + mathml(
        (
            f"{sub('s', 't')}<mo>=</mo><mfrac><msubsup><mi>C</mi><mi>t</mi><mn>1</mn></msubsup><msubsup><mi>C</mi><mi>t</mi><mn>2</mn></msubsup></mfrac><mo>−</mo><mn>1</mn>",
            r"s_t=\frac{C^1_t}{C^2_t}-1",
        )
    )
    note = notation_table(
        [
            (
                "R",
                "基金回报",
                "这段时间基金的总回报",
                "百分点（对数，可以相加）",
                f"2009 年：{pt(y.loc[2009, 'USO'])}",
            ),
            ("ΔP", "油价变化", "近月期货价格的涨跌", "百分点", f"2009 年：{pt(y.loc[2009, 'front'])}"),
            (
                "Y",
                "换月收益",
                "卖掉快到期的合约、买下一个合约带来的得失",
                "百分点",
                f"2009 年：{pt(y.loc[2009, 'roll'])}",
            ),
            ("I", "利息", "保证金放在国库券里赚的利息", "百分点", f"2009 年：{pt(y.loc[2009, 'bills'])}"),
            (
                "F",
                "费用和误差",
                "管理费，加上换月日期、收盘时刻对不齐的误差",
                "百分点",
                f"2009 年：{pt(-y.loc[2009, 'rest'])}（负数 = 误差帮了忙）",
            ),
            (
                "s",
                "近远月价差",
                "近月比第 2 个月贵多少；大于零 = 近月更贵",
                "%，一个月",
                f"2009-01-15：{pc(j[1] / j[2] - 1)}",
            ),
            (
                "C¹, C²",
                "两个合约",
                "近月和第 2 个月的结算价",
                "美元/桶",
                f"2009-01-15：{j[1]:.2f} 和 {j[2]:.2f}",
            ),
            ("t", "时间", "哪一天、哪个月或哪一年", "—", "2009 年"),
        ],
        delim=("", ""),
    )
    return (
        h2("这是什么东西") + "<p>普通人没有油罐，想买原油，只能买原油期货基金。基金买的是快到期的期货合约。合约到期前必须卖掉，换成下一个月的，"
        "否则就要真的去收一船油。这一步叫<b>换月</b>。</p>"
        f"<p>油多的时候，近月便宜、远月贵（行话叫升水）：差价就是租油罐的钱加利息。油缺的时候反过来，"
        f"近月贵、远月便宜（行话叫贴水）：有人急着要现货，愿意多付钱。</p>"
        f"<p><b>一个真实的例子。</b>2009 年 1 月 15 日，近月合约 {j[1]:.2f} 美元，下一个月 {j[2]:.2f} 美元。拿着 100 美元近月合约的人"
        f"等于有 {100 / j[1]:.2f} 桶油；换到下一个月，同样的钱只剩 {100 / j[2]:.2f} 桶，少了 {pc(1 - j[1] / j[2], 0, False)}。"
        f"钱没有当场亏掉，但以后油价要涨得更多才能回本。那一年近月油价从 {a:.2f} 涨到 {b:.2f} 美元，涨了 {pc(chg, 0, False)}，USO 只涨了 {pc(n.total('USO', 2009), 0, False)}。</p>"
        f"<p><b>谁在拿：</b>想用原油对冲通胀、或者赌油价反弹的个人和机构。2025 年前九个月 USO 平均每天成交约 {usd['USO'] / 100:.1f} 亿美元；"
        f"跟踪布伦特油的 BNO 约 {100 * usd['BNO']:.0f} 万，综合商品基金 GSG 约 {100 * usd['GSG']:.0f} 万，会挑合约月份的 DBO 约 {100 * usd['DBO']:.0f} 万，"
        f"把钱摊在 12 个月份上的 USL 只有约 {100 * usd['USL']:.0f} 万。<b>谁在收：</b>有油罐的人，买现货存起来，同时卖出远月期货，差价归他。</p>"
        + chart(
            "油多时价格往上翘，油缺时往下弯：四个日子的原油期货价格",
            fig,
            "横轴是合约离到期多远，纵轴把近月价格定为 100。往上走 = 远月更贵，往下走 = 近月更贵。",
            f"2009 年 1 月，第 4 个月比近月贵 {pc(p.loc['2009-01-15'][4] / p.loc['2009-01-15'][1] - 1, 0, False)}；2022 年 6 月反过来便宜 {pc(1 - p.loc['2022-06-08'][4] / p.loc['2022-06-08'][1], 0, False)}。拿基金的人在前一种日子付钱，在后一种日子收钱。",
        )
        + chart(
            f"{len(yrs)} 年里有 {len(lag)} 年 USO 跑输油价本身",
            f2,
            "每年两根：灰色是近月油价当年涨跌，蓝色是基金当年总回报（含利息、扣费用）。蓝色比灰色矮，就是被换月和费用拿走了。",
            f"差得最远的是 2009 年（油价 {pc(n.front(2009)[2], 0)}，基金 {pc(n.total('USO', 2009), 0)}）和 2016 年（{pc(n.front(2016)[2], 0)} 对 {pc(n.total('USO', 2016), 0)}）。"
            f"2022 年近月更贵，基金反而多赚：{pc(n.front(2022)[2], 0)} 对 {pc(n.total('USO', 2022), 0)}。"
            "从 2020 年春天起 USO 改成分散持有几个月份的合约，所以之后和近月的差距不能全算在换月头上。",
        )
        + "<p>把上面的话写成一行账：</p>"
        + formula
        + note
        + "<p class='small'>第一行是恒等式：右边四项加起来必然等于左边。价格如果一直不动，拿一个月的换月收益就等于月初的近远月价差。"
        "所以“近月便宜时持有人付钱”不需要统计来证明。需要证明的是另一件事：油价会不会刚好涨回来补上这笔钱。</p>"
    )


def normal_counts(edges, x):
    from scipy.stats import norm

    return len(x) * np.diff(norm.cdf(edges, x.mean(), x.std()))


def sec_dist(n):
    x = 100 * n.ret["USO"].dropna()
    edges = np.arange(-13, 13.01, 0.5)
    c, _ = np.histogram(x.clip(-12.99, 12.99), edges)
    mid = (edges[1:] + edges[:-1]) / 2
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=mid,
            y=c,
            name="USO 每天的涨跌",
            marker_color=BLUE,
            hovertemplate="%{x:.2f}%：%{y} 天<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=mid,
            y=normal_counts(edges, x),
            name="同样宽度的正态分布",
            mode="lines",
            line=dict(color=ORANGE, width=2),
            hovertemplate="%{x:.2f}%：%{y:.1f} 天<extra></extra>",
        )
    )
    fig.update_xaxes(title="当天涨跌（%，超过 13% 的并入最边上）")
    fig.update_yaxes(title="天数（对数刻度）", type="log", range=[-0.3, 3.1])
    w, b = x.nsmallest(5), x.nlargest(5)
    d = ex.distribution_summary(n.ret[["USO", "USL", "GSG", "SPY"]])
    z = x.std()
    far = int((x.abs() > 5 * z).sum())
    s = n.s
    glut = ((s.index >= "2008-12") & (s.index < "2009-04")) | (
        (s.index >= "2020-03") & (s.index < "2020-06")
    )
    dd = ex.drawdown_table(n.ret["USO"].dropna(), 1).iloc[0]
    rows = [
        [
            z_,
            f"{int(d.loc[c_, 'n'])}",
            pc(n.ret[c_].dropna().std() * 252**0.5, 0, False),
            num(d.loc[c_, "skew"], 1),
            num(d.loc[c_, "excess_kurtosis"], 1),
            pc(d.loc[c_, "min"]),
            pc(d.loc[c_, "max"]),
        ]
        for c_, z_ in (
            ("USO", "USO 原油（近月）"),
            ("USL", "USL 原油（12 个月份）"),
            ("GSG", "GSG 综合商品"),
            ("SPY", "SPY 美国大盘股"),
        )
    ]
    return (
        h2("分布：平时什么样，最坏什么样")
        + chart(
            "USO 的极端日子比正态分布多得多，下跌的尾巴更长",
            fig,
            "柱子是真实天数，橙线是同样平均、同样波动的正态分布应有的天数。纵轴每一大格差十倍，这样才看得见两边的少数日子。",
            f"波动超过平常五倍的日子有 {far} 天，正态分布下 {len(x)} 天里一天都不该有。"
            f"最坏的五天：{'、'.join(f'{k.date()}（{num(v, 1)}%）' for k, v in w.items())}。最好的五天：{'、'.join(f'{k.date()}（+{v:.1f}%）' for k, v in b.items())}。大多挤在 2020 年春天。",
        )
        + table(
            "几只基金每天涨跌的形状（各自从上市到 2025-09-30）",
            ["基金", "天数", "一年波动", "偏度", "超额峰度", "最坏一天", "最好一天"],
            rows,
        )
        + "<p class='small'>偏度小于零 = 大跌比大涨更极端；超额峰度大于零 = 极端日子比正态分布多。"
        f"USO 从 {dd['peak'].date()} 的高点到 {dd['trough'].date()} 跌了 {pc(-dd['depth'], 0, False)}，到 2025-09-30 还没有回到高点。</p>"
        f"<p><b>近远月价差自己的分布。</b>近月便宜本来应该有上限：差价一旦超过租罐加利息，就有人买现货存起来套利。近月变贵没有上限，因为没人能把未来的油借到今天用。"
        f"数据大体如此：去掉 2008-12 至 2009-03 和 2020-03 至 2020-05 这两段，偏度是 {num(s[~glut].skew(), 1)}，最便宜的 1% 日子在 {pc(s[~glut].quantile(0.01))} 以下，最贵的 1% 在 {pc(s[~glut].quantile(0.99))} 以上。"
        f"但油罐真满的时候上限会破：2020 年 4 月 20 日近月收在 {num(n.p.loc['2020-04-20', 1])} 美元，持有人倒贴钱请人把油拿走。全部日子里最便宜的 1%，有 {pc(pd.Series(glut, s.index)[s.nsmallest(int(len(s) * 0.01)).index].mean(), 0, False)} 落在这两段。</p>"
    )


def sec_time(n):
    m = n.m
    x = m.index.to_timestamp() + pd.Timedelta(days=14)
    y = 100 * m["s_avg"]
    fig = go.Figure()
    for st in ("backwardation", "contango"):
        k = m["state"] == st
        fig.add_trace(
            go.Bar(
                x=x[k],
                y=y[k].clip(-12),
                customdata=y[k],
                name=ZH[st] + ("（持有人付）" if st == "contango" else "（持有人收）"),
                marker_color=COLOR[st],
                marker_line_width=0,
                width=32 * 86400000,
                hovertemplate="%{x|%Y-%m}：%{customdata:.1f}%<extra></extra>",
            )
        )
    shade(fig)
    fig.update_yaxes(title="近月比第 2 个月贵多少（%）")
    fig.add_annotation(
        x="2020-04-15",
        y=-12,
        text=f"2020-04 实际 {num(y[pd.Period('2020-04', 'M')], 0)}%",
        showarrow=False,
        xanchor="right",
        xshift=-8,
        font=dict(size=11),
    )
    sh = n.year["share_cont"].mean().loc[1993:2023]
    era = sh.loc[2005:2017]
    sp = n.sp[n.sp["n"] >= 6]
    lab = [
        f"{a.strftime('%Y-%m')} 至 {b.strftime('%Y-%m')}"
        for a, b in zip(sp["start"], sp["end"])
    ]
    f3 = go.Figure(
        go.Bar(
            y=lab,
            x=sp["n"],
            orientation="h",
            marker_color=[COLOR[s] for s in sp["state"]],
            text=[f"{ZH[s]} {k}" for s, k in zip(sp["state"], sp["n"])],
            textposition="auto",
            hovertemplate="%{y}：%{x} 个月<extra></extra>",
        )
    )
    f3.update_yaxes(autorange="reversed", type="category")
    f3.update_xaxes(title="持续几个月")
    end = m["s_end"] < 0
    same = (end == end.shift()).iloc[1:].mean()
    g = n.s.groupby(n.s.index.to_period("M"))
    major = m["share_cont"] > 0.5
    agree = {}
    for k in (5, 10, 15):
        d = g.nth(k - 1) < 0
        d.index = d.index.to_period("M")
        agree[k] = (d.reindex(m.index) == major).mean()
    short = (n.sp["n"] <= 3).sum()
    return (
        h2("近月便宜还是更贵，能维持多久")
        + chart(
            "近月便宜和近月更贵，各自成片出现（1993-02 至 2024-03，月平均；灰条 = 美国经济衰退）",
            fig,
            "零线以上是近月更贵，拿基金的人收钱；零线以下是近月便宜，拿基金的人付钱。",
            f"{pc((m['s_avg'].abs() <= 0.03).mean(), 0, False)} 的月份，两边都在 3% 以内。最深的四段是 1998 年、2008 年底到 2009 年、2016 年初、2020 年春天。1996 年春天近月贵得最多，单日到过 {pc(n.s.max(), 0, False)}。"
            f"2005–2017 年正是原油基金上市、最受欢迎的十几年，除了 {'、'.join(str(k) for k in era.index[era < 0.5])} 年，每年都有一半以上的日子近月便宜。",
        )
        + chart(
            f"{len(sp)} 段长行情占了 {pc(sp['n'].sum() / len(m), 0, False)} 的时间",
            f3,
            "只列维持半年以上的段，用当月的平均价差判断近月便宜还是更贵。数字是月数。",
            f"最长的一段近月便宜从 2008-10 到 2013-06，{int(sp['n'].max())} 个月。另外还有 {short} 段不超过三个月，是价差贴着零来回跳。"
            f"所以 {len(m)} 个月的数据，真正独立的“大例子”只有十几个，2014 年以来只有 {int((sp['start'] >= pd.Period('2014-01', 'M')).sum())} 个。",
            430,
            legend=False,
        )
        + f"<p>月底看到近月便宜（或更贵），下个月底有 {pc(same, 0, False)} 的机会还是一样。哪天看差别不大：和当月多数日子相比，月底看结果相同的占 {pc((end == major).mean(), 0, False)}，"
        f"第 5、10、15 个交易日看分别是 {pc(agree[5], 0, False)}、{pc(agree[10], 0, False)}、{pc(agree[15], 0, False)}。"
        f"换成近月对第 4 个月，月底看有 {pc(((m['s14_end'] < 0) == end).mean(), 0, False)} 的月份结果相同。</p>"
    )


def sec_lag(n):
    f, st = n.split, n.stf
    parts = [
        ("front", "油价变化", GREY),
        ("roll", "换月", ORANGE),
        ("bills", "利息", GREEN),
        ("rest", "费用和误差", "#7a6fd0"),
    ]
    fig = make_subplots(rows=1, cols=2, shared_yaxes=True, horizontal_spacing=0.06)
    fig.update_xaxes(title="平均数", col=1)
    fig.update_xaxes(title="中位数", col=2)
    for i, how in enumerate(("mean", "median"), 1):
        g = getattr(f.groupby(st), how)() * 100
        for k, z, c in parts:
            fig.add_trace(
                bar(
                    [CON, BAK],
                    [g.loc["contango", k], g.loc["backwardation", k]],
                    z,
                    c,
                    2,
                    showlegend=i == 1,
                    legendgroup=k,
                ),
                1,
                i,
            )
    fig.update_yaxes(title="同一个月里（百分点）", col=1)
    v = f["USO"].var()
    share = {k: f[k].cov(f["USO"]) / v for k, _, _ in parts}
    mean, med = f.groupby(st).mean(), f.groupby(st).median()
    y = n.year[["d_front", "roll"]].sum().loc[1994:2023] * 100
    f2 = go.Figure()
    ys = n.year["s_avg"].mean()
    f2.add_trace(
        bar(y.index, y["roll"], "换月", [ORANGE if ys[k] < 0 else BLUE for k in y.index])
    )
    f2.update_yaxes(title="当年换月收益（百分点）")
    same = (np.sign(y["roll"]) == np.sign(ys.loc[y.index])).mean()
    odd = y.index[np.sign(y["roll"]) != np.sign(ys.loc[y.index])]
    off, far = len(odd), pc(ys.loc[odd].abs().max(), 1, False)
    q = oil.near_or_far()
    gm, gd = q.groupby("state")["gap"].mean(), q.groupby("state")["gap"].median()
    kc = q["state"] == "contango"
    by = q.loc[kc, "gap"].groupby(q.index[kc].year).sum()
    big = by[[2009, 2016, 2020]].sum() / by.sum()
    r = ex.ols_nw(
        (n.m["GSG"] - n.m["cash"]).loc["2006-08":"2020-02"],
        n.m[["d_front", "roll"]].loc["2006-08":"2020-02"],
        3,
    )
    return (
        h2("基金落后油价多少，哪些是换月，哪些是油价")
        + "<p>这里只比较<b>同一个月</b>：这个月近月便宜还是贵，基金这个月落后还是领先。这是记账，不是预测。</p>"
        + chart(
            "近月便宜的月份，换月平均拿走 1.4 个百分点；一般的月份只有一半",
            fig,
            f"左右两张图用同一把尺子。每组四根柱子加起来约等于 USO 当月的回报（左图准确相加，中位数不能相加）。2006-05 至 2020-03，近月便宜 {int((st == 'contango').sum())} 个月，近月更贵 {int((st == 'backwardation').sum())} 个月。",
            f"换月：近月便宜时平均 {pt(mean.loc['contango', 'roll'], 2)}、中位数 {pt(med.loc['contango', 'roll'], 2)}；近月更贵时平均 {pt(mean.loc['backwardation', 'roll'], 2)}。"
            f"油价那一根平均是 {pt(mean.loc['contango', 'front'], 2)}，中位数却是 {pt(med.loc['contango', 'front'], 2)}：平均数被 2008 年底和 2020 年 3 月的几次暴跌拉低了，不能读成“近月便宜时油价会跌”。",
        )
        + f"<p><b>短看油价，长看换月。</b>一个月一个月地看，USO 的起伏有 {pc(share['front'], 0, False)} 来自油价，换月只占 {pc(share['roll'], 0, False)}。"
        f"可是油价有涨有跌会抵消，换月多数年份都在亏，加起来每年 {pt(12 * f['roll'].mean())} 个百分点，比油价本身的 {pt(12 * f['front'].mean())} 还多。</p>"
        + chart(
            f"30 年里有 {int((y['roll'] < 0).sum())} 年换月在亏钱，最厉害的都在油多的时候",
            f2,
            "一直拿第 2 个月合约的人，每年换月得失的合计。橙色 = 当年平均近月便宜，蓝色 = 当年平均近月更贵。",
            f"{pc(same, 0, False)} 的年份，柱子方向和颜色一致，这是算术决定的。不一致的 {off} 年，平均价差都不到 {far}。1996 年赚 {num(y.loc[1996, 'roll'], 0)} 点，2020 年亏 {num(-y.loc[2020, 'roll'], 0)} 点。",
            300,
            legend=False,
        )
        + f"<p><b>换一只基金有没有用？这份数据看不出和近远月价差有关。</b>USL 把钱平摊在 12 个月份上，波动比 USO 小，直接比涨跌会显得它好。都缩放到一年 10% 波动、只看超过现金的部分："
        f"近月便宜的 {int(kc.sum())} 个月，USL 同月平均比 USO 多 {num(100 * gm['contango'], 1)} 个百分点（中位数 {num(100 * gd['contango'], 1)}）；近月更贵的 {int((~kc).sum())} 个月，也多 {num(100 * gm['backwardation'], 1)}（中位数 {num(100 * gd['backwardation'], 1)}）。"
        f"而且近月便宜时的好处有 {pc(big, 0, False)} 来自 2009、2016、2020 三年。USL 每天只成交几十万美元，大一点的单子进不去。（2007-12 至 2024-03，按整段时间缩放，只为了比较。）</p>"
        f"<p><b>综合商品基金也付这笔钱。</b>同月里，原油换月每亏 1 个百分点，GSG 约亏 {num(r['coef']['roll'])} 个；油价每跌 1 个，GSG 约跌 {num(r['coef']['d_front'])} 个（{r['n']} 个月）。两个数差不多，"
        "因为 GSG 大半是能源。</p>"
    )


def sec_macro(n):
    m, fr = n.m, n.fr
    con = m["state"] == "contango"
    ff = fr["DFF"].diff(6)
    groups = [
        ("经济衰退中", fr["recession"] == 1),
        ("不在衰退", fr["recession"] == 0),
        ("通胀 1.5% 以下", fr["cpi_yoy"] <= 1.5),
        ("通胀 1.5%–2.5%", (fr["cpi_yoy"] > 1.5) & (fr["cpi_yoy"] <= 2.5)),
        ("通胀 2.5%–3.5%", (fr["cpi_yoy"] > 2.5) & (fr["cpi_yoy"] <= 3.5)),
        ("通胀 3.5% 以上", fr["cpi_yoy"] > 3.5),
        ("半年内在降息", ff < -0.25),
        ("半年内没动", ff.abs() <= 0.25),
        ("半年内在加息", ff > 0.25),
        ("信用利差偏宽", fr["credit"] > fr["credit"].median()),
        ("信用利差偏窄", fr["credit"] <= fr["credit"].median()),
    ]
    sh = [100 * con[k].mean() for _, k in groups]
    cnt = [int(k.sum()) for _, k in groups]
    fig = go.Figure(
        go.Bar(
            y=[f"{a}（{c} 个月）" for (a, _), c in zip(groups, cnt)],
            x=sh,
            orientation="h",
            marker_color=[BLUE] * 2 + [ORANGE] * 4 + [GREEN] * 3 + ["#7a6fd0"] * 2,
            text=[f"{v:.0f}%" for v in sh],
            textposition="auto",
            hovertemplate="%{y}：%{x:.0f}%<extra></extra>",
        )
    )
    base = 100 * con.mean()
    cyc = ex.nber_cycles()
    cyc = cyc[cyc["peak"] > pd.Period("1993-02", "M")]
    rec_txt = "，".join(
        f"{(c.peak + 1).year} 年那次 {(c.trough - c.peak).n} 个月里 {int(con[c.peak + 1 : c.trough].sum())} 个月近月便宜"
        for c in cyc.itertuples()
    )
    fig.add_vline(x=base, line=dict(color=INK, width=1, dash="dash"))
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title="近月便宜的月份占比（%）", range=[0, 100])
    ap = pd.Period("2020-04", "M")
    s = m["s_avg"].drop(ap)
    lags = list(range(-12, 13))
    f2 = go.Figure()
    top = {}
    for k, z, c in (
        ("cpi_yoy", "通胀（同比）", ORANGE),
        ("ip_yoy", "工业产出（同比）", BLUE),
        ("credit", "信用利差", GREEN),
    ):
        v = [s.corr(fr[k].shift(-h).reindex(s.index), method="spearman") for h in lags]
        top[k] = (lags[int(np.argmax(np.abs(v)))], v[int(np.argmax(np.abs(v)))], v[12])
        f2.add_trace(
            go.Scatter(
                x=lags,
                y=v,
                name=z,
                mode="lines",
                line=dict(color=c, width=2),
                hovertemplate="%{x} 个月：%{y:.2f}<extra>" + z + "</extra>",
            )
        )
    f2.add_hline(y=0, line=dict(color=INK, width=1))
    f2.add_vline(x=0, line=dict(color=GREY, width=1, dash="dash"))
    f2.update_xaxes(title="错开几个月（右边 = 价差在先）", dtick=3)
    f2.update_yaxes(title="和近远月价差的排序相关")
    f3 = make_subplots(rows=1, cols=3, shared_yaxes=True, horizontal_spacing=0.06)
    for i, c in enumerate(cyc.itertuples(), 1):
        k = range(-12, 25)
        v = [100 * m["s_avg"].get(c.peak + h, np.nan) for h in k]
        f3.add_trace(
            go.Scatter(
                x=list(k),
                y=np.clip(v, -12, None),
                customdata=v,
                mode="lines",
                line=dict(color=BLUE, width=2),
                hovertemplate="第 %{x} 个月：%{customdata:.1f}%<extra></extra>",
            ),
            1,
            i,
        )
        f3.add_vrect(
            x0=0.5,
            x1=(c.trough - c.peak).n + 0.5,
            fillcolor=GREY,
            opacity=0.22,
            line_width=0,
            row=1,
            col=i,
        )
        f3.add_hline(y=0, line=dict(color=INK, width=1), row=1, col=i)
    f3.update_yaxes(title="近月比第 2 个月贵多少（%）", col=1)
    f3.update_xaxes(dtick=12, range=[-13, 25])
    for i, c in enumerate(cyc.itertuples(), 1):
        f3.update_xaxes(title=f"{(c.peak + 1).year} 年（月）", col=i)
    bill = fr["DTB3"]
    real = m["s_avg"].corr(fr["DFII10"], method="spearman")
    usd = s.corr(fr["usd_yoy"], method="spearman")
    past = m["d_front"].rolling(12).sum()
    agree = ((m["s_avg"] > 0) == (past > 0))[past.notna()].mean()
    net = 12 * m["s_avg"] + bill / 100
    flip = con & (net >= 0)
    rf, ro = 100 * m.loc[flip, "roll"], 100 * m.loc[con & ~flip, "roll"]
    o = pd.DataFrame(
        {
            "a": past,
            "b": oil.month(oil.rolled().rolling(63).std()),
            "c": m["SPY"].rolling(12).sum(),
            "d": n.known["cpi_yoy"],
            "e": n.known["ip_yoy"],
            "f": n.known["credit"],
            "g": bill,
        }
    )
    r2 = ex.ols_nw(m["s_avg"].drop(ap), o.drop(ap), 6)["r2"]
    q = cyc.iloc[1]
    return (
        h2("和宏观的关系")
        + chart(
            "通胀低的时候，近月几乎总是便宜",
            fig,
            f"每根柱子是那种环境下近月便宜的月份占比，括号里是月数，虚线是全部月份的平均（{base:.0f}%）。越往右，拿原油基金付钱的时候越多。衰退和通胀都按发生的月份算，不按公布的日子。",
            f"通胀 1.5% 以下时 {sh[2]:.0f}% 的月份近月便宜，2.5% 以上只有四成左右。衰退中 {sh[0]:.0f}%，不在衰退 {sh[1]:.0f}%，差一些，但三次衰退一共只有 {cnt[0]} 个月：{rec_txt}。"
            f"降息和加息时都是一半左右；不动的时候高一些，其中很多是 2009–2015 年利率停在零附近、油又多的月份。",
            420,
            legend=False,
        )
        + chart(
            "近远月价差和通胀差不多同时动，谁也没有明显走在前面",
            f2,
            "横轴把两条序列错开。零点是同月；左边是宏观数字在先，右边表示今天的价差对上几个月后的宏观数字。纵轴越远离零，两者越同步。都按数字所指的月份算。不含 2020 年 4 月。",
            f"和通胀的相关在错开 {top['cpi_yoy'][0]} 个月时最高（{num(top['cpi_yoy'][1])}），同月就有 {num(top['cpi_yoy'][2])}。差得很少，不能算预告：油价同时推动两者。"
            f"信用利差是反向的（同月 {num(top['credit'][2])}）：信用紧的时候近月便宜。",
            320,
        )
        + chart(
            "三次衰退，近月都是在衰退开始之后才变得最便宜",
            f3,
            "横轴是离衰退开始几个月，零点是衰退前的最后一个月，灰条是衰退。2020 年那张图在 −12% 处截断，4 月实际低得多。",
            f"2001 年几乎没反应，最低点只有 {pc(m['s_avg'].loc['2001-03':'2002-06'].min())}，而且在衰退结束之后。2008 年最低点在 2009-01，比衰退开始晚 {(pd.Period('2009-01', 'M') - q.peak).n} 个月。2020 年只用了两个月。三次里没有一次是价差先跌到底、衰退后开始，不能拿它预告衰退。",
            320,
            legend=False,
        )
        + "<ul>"
        f"<li><b>实际利率</b>（10 年期通胀保值国债收益率，2003 年起）：排序相关 {num(real)}，没有关系。</li>"
        f"<li><b>国库券利率</b>：4% 以上时近月便宜的月份占 {pc(con[bill >= 4].mean(), 0, False)}，1% 以下时占 {pc(con[bill < 1].mean(), 0, False)}。利息越高，存油成本越高，近月本该更便宜；数据却相反：油多还是油缺，影响比利息大得多。</li>"
        f"<li><b>利息要加回来。</b>远月贵出来的部分有一块只是利息，而基金的保证金正好也在赚这份利息。加回去之后，近月便宜的月份从 {pc(con.mean(), 0, False)} 降到 {pc((net < 0).mean(), 0, False)}，"
        f"有 {int(flip.sum())} 个月换了方向，其中 2023 年 {int(flip.loc['2023-01':'2023-12'].sum())} 个月。"
        f"这些月份换月同月平均只亏 {num(-rf.mean(), 1)} 个百分点，其余近月便宜的月份亏 {num(-ro.mean(), 1)} 个：它们本来就离零很近，算不上在付保管费。</li>"
        f"<li><b>美元</b>（2006 年起）：过去一年美元涨得多时近月更便宜（排序相关 {num(usd)}）。</li>"
        f"<li><b>油价趋势</b>：近月贵还是便宜，和“过去 12 个月油价涨没涨”有 {pc(agree, 0, False)} 的月份一致。油价趋势、油价波动、股票、通胀、产出、信用利差、利率七样加在一起，解释了价差起伏的 {pc(r2, 0, False)}（不含 2020-04）。"
        "剩下的一大半解释不了，可能是库存，而库存我们没有。</li></ul>"
    )


def sec_eras(n):
    m = n.m
    eras = [("1993-02", "2003-12"), ("2004-01", "2013-12"), ("2014-01", "2024-03")]
    lab = ["1993–2003", "2004–2013", "2014–2024-03"]
    fig = go.Figure()
    for k, z, c in (("d_front", "油价变化", GREY), ("roll", "换月", ORANGE)):
        fig.add_trace(bar(lab, [1200 * m.loc[a:b, k].mean() for a, b in eras], z, c))
    fig.update_yaxes(title="平均每年（百分点）")
    long = pd.DataFrame(
        {
            "C2": np.expm1(m["rolled"]) + n.cash.reindex(m.index),
            "SPY": n.sim["SPY"].reindex(m.index),
        }
    )
    rows = []
    for (a, b), z in zip(eras + [("1993-02", "2024-03")], lab + ["全部"]):
        t = oil.same_volatility(long.loc[a:b], n.cash)
        rows.append(
            [z, pc((m.loc[a:b, "state"] == "contango").mean(), 0, False)]
            + [
                f"{num(t.loc['C2', 'sharpe'])} / {num(t.loc['SPY', 'sharpe'])}",
                f"{pc(t.loc['C2', 'drawdown'], 0)} / {pc(t.loc['SPY', 'drawdown'], 0)}",
                f"{pc(t.loc['C2', 'bad_months'])} / {pc(t.loc['SPY', 'bad_months'])}",
            ]
        )
    w = n.sim.loc["2008-01":"2025-09"].drop(columns=["BNO", "XOP"])
    names = {
        "USO": "USO 原油",
        "USL": "USL 原油（12 个月份）",
        "DBO": "DBO 原油（挑月份）",
        "GSG": "GSG 综合商品",
        "XLE": "XLE 能源股",
        "SPY": "SPY 美国大盘股",
        "IEF": "IEF 7–10 年国债",
        "GLD": "GLD 黄金",
    }
    t = oil.same_volatility(w, n.cash)
    r2 = [
        [
            names[k],
            pc(t.loc[k, "excess"]),
            num(t.loc[k, "sharpe"]),
            pc(t.loc[k, "drawdown"], 0),
            pc(t.loc[k, "bad_months"]),
        ]
        for k in names
    ]
    a, b = w.loc[:"2021-12"], w.loc["2022-01":]
    ta, tb = oil.same_volatility(a, n.cash), oil.same_volatility(b, n.cash)
    v = [1200 * m.loc[a:b, "roll"].mean() for a, b in eras]
    return (
        h2("不同时期")
        + "<p>原油的波动是股票的两倍多，直接比回报不公平。下面两张表都把每条序列按整段时间缩放到<b>一年波动 10%</b>（事后缩放，只为了比较），看超过现金的部分。"
        "夏普比率 = 一年超过现金的回报 ÷ 一年波动。最大回撤 = 从高点到低点最多跌多少，算的时候把现金利息加回来了，两边一样。</p>"
        + chart(
            "换月从 1993–2003 年的收入，变成了之后二十年的支出",
            fig,
            "灰色是近月油价平均每年的变化，橙色是换月平均每年的得失（一直拿第 2 个月合约）。两根相加约等于持有人超过现金的回报。",
            f"换月三段分别是 {num(v[0], 1)}、{num(v[1], 1)}、{num(v[2], 1)} 点。2004–2013 年油价平均每年涨 {num(1200 * m.loc[eras[1][0]:eras[1][1], 'd_front'].mean(), 0)} 点，被换月吃掉大半。第三段的油价起点是 2013 年底的近 100 美元，所以灰色为负。",
            300,
        )
        + table(
            "一直拿第 2 个月原油合约，对美国大盘股（同为 10% 波动；斜杠前是原油，后是 SPY）",
            ["时期", "近月便宜的月份", "夏普比率", "最大回撤", "股票最差十分之一月份的平均"],
            rows,
        )
        + table(
            "几只能买到的基金，2008-01 至 2025-09（同为 10% 波动；平均每年和夏普比率是超过现金的部分）",
            ["基金", "平均每年", "夏普比率", "最大回撤", "股票最差十分之一月份的平均"],
            r2,
        )
        + f"<p><b>怎么读：</b>三只原油基金近 18 年几乎没赚到超过现金的钱，USO 最差（2020 年春天以前它只拿近月合约）；分散到 12 个月份好一点，但也只是打平（夏普 {num(t.loc['USL', 'sharpe'])}）。同期能源股是 {num(t.loc['XLE', 'sharpe'])}。"
        f"分两段看，2008–2021 年 USO 是 {num(ta.loc['USO', 'sharpe'])}，2022 年以后是 {num(tb.loc['USO', 'sharpe'])}。后一段只有 {len(b)} 个月，其中 2022 年九成的日子近月更贵。"
        f"股票最差的 {int(t.loc['USO', 'bad_n'])} 个月里，原油基金平均都在跌，没有起到保护作用。</p>"
    )


def sec_cross(n):
    s = np.log1p(n.sim.loc["2006-05":"2025-09"])
    usd = np.log(load_fred(["DTWEXBGS"], on=n.ret.index)["DTWEXBGS"].dropna())
    s["USD"] = oil.month(usd).diff()
    names = [
        ("SPY", "股票"),
        ("IEF", "国债"),
        ("USD", "美元"),
        ("GLD", "黄金"),
        ("GSG", "商品"),
        ("XLE", "能源股"),
    ]
    bad = s["SPY"] <= s["SPY"].quantile(0.1)
    a = [s["USO"].corr(s[k]) for k, _ in names]
    b = [s.loc[bad, "USO"].corr(s.loc[bad, k]) for k, _ in names]
    two = pd.PeriodIndex(["2008-10", "2020-03"], freq="M")
    less = s.loc[bad].drop(two)
    c2 = less["USO"].corr(less["SPY"])
    fig = go.Figure()
    fig.add_trace(bar([z for _, z in names], a, f"全部 {len(s)} 个月", GREY, 2))
    fig.add_trace(
        bar([z for _, z in names], b, f"股票最差的 {int(bad.sum())} 个月", ORANGE, 2)
    )
    fig.update_yaxes(title="和 USO 的月度相关", range=[-0.8, 1])
    m = n.m.dropna(subset=["USO"])
    w = m[m["SPY"] <= m["SPY"].quantile(0.1)]
    g = 100 * np.expm1(w.groupby("state")["USO"].agg(["mean", "median"]))
    c = w["state"].value_counts()
    return h2("和别的东西的关系") + chart(
        "股票最差的月份，原油和股票靠得更近，但这几乎全来自两个月",
        fig,
        "相关为 1 = 完全同步，0 = 没关系，负数 = 反着走。灰色是所有月份，橙色只看股票跌得最惨的月份（2006-05 至 2025-09）。",
        f"和股票的相关从 {num(a[0])} 升到 {num(b[0])}。可是去掉 2008 年 10 月和 2020 年 3 月，剩下 {len(less)} 个月只有 {num(c2)}：遇上全球需求突然崩掉，原油和股票一起跌；普通的股票下跌不一定。和国债是 {num(a[1])} 和 {num(b[1])}；和美元 {num(a[2])}：原油用美元标价，美元涨时油价多半跌。",
        330,
    ) + f"<p>在股票最差的月份里（到 2024-03，共 {len(w)} 个），近月便宜的 {c['contango']} 个月 USO 同月平均 {num(g.loc['contango', 'mean'], 0)}%、中位数 {num(g.loc['contango', 'median'], 0)}%；近月更贵的 {c['backwardation']} 个月平均 {num(g.loc['backwardation', 'mean'], 0)}%。" "差别主要来自 2008 年 10、11 月和 2020 年 3 月。是需求崩掉同时压低了股票、油价和近月合约，三件事一起发生，分不出谁先谁后。</p>" + failures(
        n
    )


def failures(n):
    """The four ways the card says it can fail, each beside what the data show (same month only)."""
    m, days = n.m, n.ret.index
    reg = load_regimes(["equity_bear", "dollar_rally"]).reindex(days)
    st = reg["equity_bear"]
    on = st.index[(st == 1) & (st.index <= m.index[-1].end_time)]
    first = [d for i, d in enumerate(on) if i == 0 or (d - on[i - 1]).days > 182]
    sl = [100 * n.s.loc[:d].iloc[-1] for d in first]
    txt = "、".join(f"{d.date()}（{num(v, 1)}%）" for d, v in zip(first, sl))

    def split(name):
        k = m[
            reg[name].groupby(days.to_period("M")).mean().reindex(m.index) > 0.5
        ].groupby("state")["d_front"]
        return 100 * k.mean(), 100 * k.median(), k.size()

    bm, bd, bn = split("equity_bear")
    dm, dd, dn = split("dollar_rally")
    c, b = "contango", "backwardation"
    y14 = m.loc["2014-07":"2014-10"]
    up = np.expm1(m["d_front"]) >= 0.1
    rows = [
        [
            "需求突然崩掉，近月更贵的时候跌得最狠",
            f"一半像，一半不像。2014 年 7 月到 10 月近月一直更贵，油价跌了 {pc(-np.expm1(y14['d_front'].sum()), 0, False)}，换月只补回 {num(100 * y14['roll'].sum(), 1)} 个百分点。"
            f"可是股票熊市里正相反：近月便宜的 {bn[c]} 个月油价平均 {num(bm[c], 1)}%（中位数 {num(bd[c], 1)}%），近月更贵的 {bn[b]} 个月 {num(bm[b], 1)}%（中位数 +{num(bd[b], 1)}%）",
            "没有定论：4 次熊市",
        ],
        [
            "美元大涨，不管价差怎样油价都跌",
            f"是这样。美元半年涨超过 5% 的月份里，近月便宜的 {dn[c]} 个月油价平均 {num(dm[c], 1)}%，近月更贵的 {dn[b]} 个月 {num(dm[b], 1)}%",
            "会失效：价差挡不住",
        ],
        [
            "供给突然断了，近月还便宜，油价就大涨，躲开的人错过",
            f"会发生。近月油价单月涨超过 10% 的 {int(up.sum())} 个月里，{int((up & (m['state'] == c)).sum())} 个月近月是便宜的，比如 2009 年 3 月和 5 月、2020 年 5 月。没有供给数据，分不清是不是供给引起的",
            "会失效，原因量不出",
        ],
        [
            "近月便宜只是因为大家预计油价会涨回来",
            "分不清。最便宜的时候都在油价大跌之后，“油罐满”和“等反弹”两种说法都对得上。要有库存数据才能分开",
            "没有数据",
        ],
    ]
    return (
        "<p><b>这个想法什么时候会错。</b>事先写下了四种情况，逐条对照（都只看同一个月）：</p>"
        + table("四种会失效的情况", ["情况", "数据怎么说", "结论"], rows)
        + f"<p class='small'>股票熊市 = 美国股票比一年高点低 20% 以上，这段历史有 {len(first)} 次。头一天的近远月价差：{txt}，只有 {sum(v > 0 for v in sl)} 次近月还更贵；不过那时股票已经跌了两成，这一天本身就晚。油价的平均数是对数涨跌。</p>"
    )


def sec_data(n):
    p = n.p
    zero = (n.f["volume"][["USO", "USL", "DBO", "BNO", "GSG"]] == 0).sum()
    days = n.ret["SPY"].loc["1993-02":"2024-04-05"].dropna().index
    miss = p.reindex(days).isna().sum()
    ag = {}
    for q in ("HO", "RB", "NG"):
        x = pd.concat(
            [oil.month(oil.slope(oil.nearby(q)), "mean"), n.m["s_avg"]], axis=1
        ).dropna()
        ag[q] = ((x.iloc[:, 0] < 0) == (x.iloc[:, 1] < 0)).mean()
    rb = oil.slope(oil.nearby("RB"))
    rbm = (rb < 0).groupby(rb.index.month).mean()
    return (
        h2("数据从哪来、哪里有问题")
        + table(
            "用了什么",
            ["数据", "来源", "读了哪一段", "要注意"],
            [
                [
                    "原油期货第 1 到第 4 个月结算价",
                    "美国能源信息署（EIA）",
                    "1993-01-04 至 2024-04-05",
                    f"EIA 已停止更新，之后没有这份数据。按美股交易日算，近月缺 {miss[1]} 天、第 2 个月缺 {miss[2]} 天，直接跳过，没有补",
                ],
                [
                    "取暖油、汽油、天然气期货",
                    "EIA",
                    "1993（汽油 2005-10）至 2024-04-05",
                    "只看近远月价差，没有算收益；取暖油和汽油没有第二个来源核对",
                ],
                [
                    "USO、USL、DBO、BNO、GSG、XLE、SPY、IEF、GLD 每日总回报",
                    "雅虎财经",
                    "各自上市至 2025-09-30",
                    f"USL 有 {zero['USL']} 天、BNO 有 {zero['BNO']} 天没有成交",
                ],
                [
                    "通胀、利率、美元、工业产出、实际利率；衰退日期",
                    "圣路易斯联储 FRED；衰退日期来自美国国家经济研究局（NBER）",
                    "1993 至 2025-09-30",
                    "描述当时发生了什么，所以按数字所指的月份对齐；真要做成信号，得改用公布的日子",
                ],
                [
                    "信用利差",
                    "Baa 减 Aaa 公司债收益率",
                    "1993 至 2024-03",
                    "数据：穆迪 Baa、Aaa 收益率，经 FRED（圣路易斯联储）；版权归穆迪",
                ],
            ],
        )
        + "<ul>"
        "<li><b>没有原油现货价，用近月期货代替。</b>文中的“油价”都是近月期货价。</li>"
        "<li><b>没有原油库存。</b>“油多”“油缺”是从价格反推的，没有直接看油罐。这是最大的缺口。</li>"
        "<li><b>卡片原来想用一年的价差。</b>这份数据只有四个月份，最远只能看三个月，所以用了近月对第 2 个月，再用近月对第 4 个月核对。</li>"
        "<li><b>USO 的换月是仿出来的。</b>假设它在到期前 8 个交易日一次换完，和 USO 实际月度回报的吻合度（R²）是 "
        f"{np.corrcoef(n.split[['front', 'roll', 'bills']].sum(axis=1), n.split['USO'])[0, 1] ** 2:.3f}。试过 6、8、10、12 天，挑了最吻合的一个。2020 年 4 月以后 USO 改了规则，不再拆分。</li>"
        "<li><b>2020-04-20 近月是负价格。</b>这一天的价差没有正常含义；凡是会被它带偏的相关，都注明了不含 2020 年 4 月。</li>"
        f"<li><b>别的能源品种不跟原油同步。</b>每月近月贵还是便宜，和原油一致的比例：取暖油 {pc(ag['HO'], 0, False)}，天然气 {pc(ag['NG'], 0, False)}，汽油 {pc(ag['RB'], 0, False)}（和抛硬币差不多）。汽油有很强的季节：2 月 {pc(rbm[2], 0, False)} 的日子近月便宜，8 月是 {pc(rbm[8], 0, False)}。</li>"
        "<li>1993 年以前的数据留给以后做检验，没有打开。</li></ul>"
    )


def sec_ideas():
    return (
        h2("能衍生的想法") + "<p>只是想法，都没有检验。</p><ul>"
        "<li><b>一直拿远一些的合约，不看价差。</b>想要原油的人，不必跟着价差进出，这样不会错过突然的上涨。<b>谁付：</b>挤在近月合约里的基金持有人。"
        "<b>什么会推翻它：</b>同样波动下，去掉 2009、2016、2020 三年之后远月基金不再比近月好（上面的数已经离这个结果不远），或者买卖差价把好处吃光。</li>"
        "<li><b>用库存分清“保管费”和“预期上涨”。</b>近月便宜有两种原因：油罐满，或者大家预计油价会回升。前一种要付钱，后一种会被涨价补回来。<b>谁付：</b>油罐满的时候还拿着近月的人。"
        "<b>什么会推翻它：</b>同样的价差下，库存高和库存低的月份看不出任何差别。需要先拿到 EIA 每周库存。</li></ul>"
    )


def sec_unknown():
    return (
        h2("还不知道的")
        + "<ul><li><b>先看近月便宜还是更贵、再决定拿不拿，会不会更好。</b>这一页只记同一个月的账，故意没有看之后的收益。以前有一份记录在案的复现看过 1985–2024 年：上个月底近月更贵的，下个月比近月便宜的多赚 2.5%，差别来自换月，油价本身没有差别。只看 2010–2024 年，差别缩到每月 1.1%，和零分不开（t 值 0.8，一般要到 2 才算分得开）。"
        "那段历史已经被看过，不能再当作新的证据。</li>"
        "<li><b>看价差，比不看价差、一直少拿一些原油，好在哪里。</b>近 18 年原油基金本来就没赚钱，近月便宜的月份又占了多数，躲开它们差不多就是少拿原油。以后要检验，对照的应该是“平均拿得一样多、但不看价差”的组合，不是“一直拿满”的组合。</li>"
        "<li><b>近月便宜时，油价会不会涨回来补上这笔钱。</b>有名的反对意见就是这一条。没有库存数据，分不清。</li>"
        "<li><b>2024 年 4 月以后近远月价差是什么样。</b>这份数据停了。真要用，先得找到一个每天更新的来源。</li>"
        "<li><b>下一次油罐装满会不会像 2020 年。</b>那样的例子 31 年里只有两个。</li></ul>"
        "<p class='small'>2026-12-23 完成。所有描述到 2025-09-30 为止；用到原油期货的到 2024-03 为止。回报都含派息。拆分用对数收益（可以相加），年度涨跌用普通百分比。</p>"
    )


def build():
    n = Numbers()
    head = conclusion(n)
    body = [
        sec_what(n),
        sec_dist(n),
        sec_time(n),
        sec_lag(n),
        sec_macro(n),
        sec_eras(n),
        sec_cross(n),
        sec_data(n),
        sec_ideas(),
        sec_unknown(),
    ]
    toc = (
        "<div class='toc'><b>目录</b><br>"
        + "　".join(f"<a href='#s{k}'>{k} {t}</a>" for k, t in _toc)
        + "</div>"
    )
    page = (
        ex.page_head("IDEA-060 原油基金换月 · 数据探索", plotly_script(), CSS)
        + "<h1>近月油便宜时，拿原油基金的人在付钱吗（IDEA-060）· 数据探索</h1>"
        "<p class='kind'>2026-12-23 · 原油期货 1993–2024 年，基金到 2025-09-30 · 这是探索，只描述，不是回测</p>"
        + head
        + toc
        + "".join(body)
        + "</body></html>"
    )
    OUT.write_text(page + "\n")
    return OUT


if __name__ == "__main__":
    out = build()
    print(
        out.name,
        f"{out.stat().st_size / 1024:.0f} KB",
        _fig[0],
        "charts",
        _tab[0],
        "tables",
    )
