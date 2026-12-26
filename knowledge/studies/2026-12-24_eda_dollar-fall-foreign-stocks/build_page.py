"""The Chinese exploration page of IDEA-116 (G297, 2026-12-24), from look_one.json (run_looks.py) and switches.json
(switches.py, after the result). Nothing is computed here but rounding and the standard error of a gain: gain / t.

No return by month, by state or by country, no curve, nothing of the reserved years: the plan forbids them. The lead's
box (section#lead-note) is carried over word for word if the page has one. Run:
PYTHONPATH=. python knowledge/studies/2026-12-24_eda_dollar-fall-foreign-stocks/build_page.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

from knowledge.shared.book_chart import plotly_script
from knowledge.shared.eda.explore import page_head
from knowledge.shared.page_look import INK, wide_css

HERE = Path(__file__).resolve().parent
OUT = HERE / "2026-12-24_IDEA-116_美元跌后买外国股票_数据探索.html"
ONE = json.loads((HERE / "look_one.json").read_text())
SW = json.loads((HERE / "switches.json").read_text())
A, B = ONE["dollar_rule"], ONE["price_rule"]
BLUE, ORANGE, HOME, GREY = "#257de0", "#f47230", "#e9edf2", "#7c8794"
LINE = 1.65  # one-sided 5% line of a single test
CONFIG = {"displaylogo": False, "responsive": True, "plotlyServerURL": "", "displayModeBar": False}  # fmt: skip


def nm(x, k=2):
    return f"{x:.{k}f}".replace("-", "−")


def pts(x):
    return nm(100 * x)


def spread(r):
    """1.65 standard errors of the yearly gain; the error is gain / t (cost taken as known)."""
    return LINE * r["gain"] / r["t"]


def two(how, means):
    return (
        f"<p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>"
    )


def chart(title, fig, how, means, height, left=8):
    fig.update_layout(
        template="plotly_white",
        height=height,
        showlegend=False,
        font=dict(family="PingFang SC, sans-serif", size=12, color=INK),
        margin=dict(l=left, r=12, t=16, b=40),
    )
    div = fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        config=CONFIG,
        div_id=f"chart{title[2]}",
    )
    return f"<p class='cap'>{title}</p>{div}" + two(how, means)


def conclusion():
    return (
        "<h2 id='s1'>1. 先看结论</h2><div class='box'><ul>"
        "<li><b>停，按事先写死的规则。</b>想法是：美元跌了一个季度（13 周）以后，下个月拿五个富国的股票，不拿美国股票。运行前写好了两个条件：扣掉成本要赚钱；还要比一条根本不看美元的简单规则赚得多。第一条做到了，第二条没有。</li>"
        f"<li><b>数字：</b>看美元，每年比固定搭配（国外的平均比例一样，但从不换来换去）多赚 {pts(A['gain_net'])} 个百分点；只看“谁最近三个月涨得多”，多赚 {pts(B['gain_net'])} 个百分点。10 万美元的股票，一年分别是 {100000 * A['gain_net']:,.0f} 和 {100000 * B['gain_net']:,.0f} 美元。在这些月份里，看不出美元告诉了我们价格以外的东西。</li>"
        f"<li><b>这不是证明“没有用”。</b>两个数都和运气分不清，彼此只差 {nm(100 * (B['gain_net'] - A['gain_net']))} 个百分点。停下来，是因为规则事先这样写，不是因为证明了什么。</li>"
        "<li><b>现在怎么办：</b>这个想法不再做，长期持有的那组基金（底仓）什么都不用改。本来留给第二次检验的 1979 到 1996 年没有打开，以后的检验还能用；也没有下载任何数据。</li></ul></div>"
    )


def rule():
    row = "".join(
        f"<tr><td>{name}</td><td>{pts(r['gain'])}</td><td>{pts(r['cost'])}</td><td><b>{pts(r['gain_net'])}</b></td>"
        f"<td>{nm(r['t'])}</td><td>{SW['months_abroad'][k]}</td><td>{r['switches']}</td></tr>"
        for name, r, k in (
            ("看美元：13 周里跌了，就去国外", A, "dollar_rule"),
            ("看价格：国外最近三个月涨得多，就去国外", B, "price_rule"),
        )
    )
    return (
        "<h2 id='s2'>2. 两条规则，同样的月份，同样的成本</h2>"
        "<p>“国外”是五只在美国上市的基金，各占五分之一：澳大利亚、加拿大、德国、法国、英国。“国内”是标普 500 基金 SPY。每个月底看一次，下个月只拿其中一边，钱一直在股市里。</p>"
        "<p class='cap'>表 1　2006 年 5 月到 2021 年 12 月，188 个月</p><div class='tw'><table><thead><tr><th>规则</th><th>每年多赚</th><th>成本</th><th>扣掉成本后</th><th>t</th><th>有几个月在国外</th><th>换过几次</th></tr></thead>"
        f"<tbody>{row}</tbody></table></div>"
        + two(
            "前三列是每年几个百分点。“多赚”是和固定搭配比：国外的平均比例一样，但从不换来换去。股市整体涨跌的那一份已经去掉。"
            f"<b>t</b> 是多赚的数除以它自己的误差，例如 {100 * A['gain']:.3f} 除以 {100 * A['gain'] / A['t']:.3f} 得 {nm(A['t'])}；只做一次检验时，常用的线是 {LINE}，到了才算和运气分得开。<span class='ph'>手机上可以左右滑动这张表。</span>",
            f"两条规则的 t 都不到 {LINE}。换仓的成本差不多，每年都是 {pts(A['cost'])} 个百分点，不是成本决定了结果。",
        )
    )


def pictures():
    names = ["看美元", "看价格"]
    g = [100 * r["gain_net"] for r in (A, B)]
    e = [100 * spread(r) for r in (A, B)]
    fig = go.Figure(
        go.Bar(
            y=names,
            x=g,
            orientation="h",
            width=0.66,
            marker_color=[BLUE, ORANGE],
            error_x=dict(type="data", array=e, color="#444", thickness=1.6, width=6),
            customdata=[[nm(v - s), nm(v + s)] for v, s in zip(g, e)],
            hovertemplate="%{y}：每年多赚 %{x:.2f} 个百分点<br>范围 %{customdata[0]} 到 %{customdata[1]}<extra></extra>",
        )
    )
    for n, v in zip(names, g):
        fig.add_annotation(x=v / 2, y=n, text=f"<b>{nm(v)}</b>", showarrow=False, yshift=12, font=dict(color="#fff", size=13))  # fmt: skip
    fig.update_yaxes(autorange="reversed", automargin=True)
    fig.update_xaxes(title="扣掉成本后，每年多赚几个百分点", zeroline=True, zerolinecolor="#555", zerolinewidth=1.5)  # fmt: skip
    c1 = chart(
        "图 1　两条规则都多赚一点，但都和零分不清",
        fig,
        f"柱子是扣掉成本后每年多赚的。黑线是不确定的范围：上下各 {LINE} 个误差，误差就是表 1 里的“每年多赚”除以 t。",
        f"看美元的范围是 {nm(g[0] - e[0])} 到 {nm(g[0] + e[0])}，看价格的是 {nm(g[1] - e[1])} 到 {nm(g[1] + e[1])}，都包着零，也几乎完全重叠。差的 {nm(g[1] - g[0])} 个百分点，比每条规则自己的误差（大约 {nm(100 * A['gain'] / A['t'], 1)}）小得多，所以也不能说“看价格”真的更好。",
        230,
    )
    m = pd.period_range(SW["first_month"], SW["last_month"], freq="M")
    s = {k: [int(c) for c in v] for k, v in SW["held_abroad"].items()}
    a, b = s["dollar_rule"], s["price_rule"]
    z = [a, [2 * v for v in b], [3 * (x != y) for x, y in zip(a, b)]]
    words = [
        ["国外" if v else "国内" for v in a],
        ["国外" if v else "国内" for v in b],
        ["不一样" if x != y else "一样" for x, y in zip(a, b)],
    ]
    fig = go.Figure(
        go.Heatmap(
            x=[str(p) + "-15" for p in m],
            y=["看美元", "看价格", "不一样"],
            z=z,
            zmin=0,
            zmax=3,
            colorscale=[
                [0, HOME],
                [0.25, HOME],
                [0.25, BLUE],
                [0.5, BLUE],
                [0.5, ORANGE],
                [0.75, ORANGE],
                [0.75, GREY],
                [1, GREY],
            ],  # fmt: skip
            showscale=False,
            ygap=8,
            customdata=[
                [f"{p.year} 年 {p.month} 月　{w}" for p, w in zip(m, row)] for row in words
            ],  # fmt: skip
            hovertemplate="%{y}<br>%{customdata}<extra></extra>",
        )
    )
    fig.update_yaxes(autorange="reversed", automargin=True, showgrid=False)
    fig.update_xaxes(type="date", showgrid=False, nticks=7)
    n, na, nb = len(a), sum(a), sum(b)
    chance = (
        na * nb + (n - na) * (n - nb)
    ) / n  # same side by accident, from the two counts
    c2 = chart(
        "图 2　十个月里有七个月，两条规则站在同一边",
        fig,
        "一格是一个月，从 2006 年 5 月到 2021 年 12 月。有颜色是拿国外，浅灰是拿国内；第三行的深灰是两条规则不一样的月份。这张图里没有收益。",
        f"188 个月里有 {SW['same_side']} 个月一样（两边都在国外 {SW['both_abroad']} 个月，都在国内 {SW['both_us']} 个月）。只有看美元的在国外的有 {SW['only_dollar_abroad']} 个月，只有看价格的有 {SW['only_price_abroad']} 个月。两条毫不相干的规则，碰巧一样的大约只有 {chance:.0f} 个月。这不奇怪：美元一跌，外国基金折成美元就涨，两条规则看到的有一部分是同一件事。这张图是知道结果以后才数的。",
        230,
    )
    return "<h2 id='s3'>3. 两张图</h2>" + c1 + c2


def formula():
    w = SW["months_abroad"]["dollar_rule"]
    return (
        "<h2 id='s4'>4. “每年多赚”是怎么算的</h2>"
        "<div class='math'><math xmlns='http://www.w3.org/1998/Math/MathML' display='block'><semantics><mrow><mi>G</mi><mo>=</mo><mn>12</mn><mo>·</mo><mi>w</mi><mo>·</mo>"
        "<mo stretchy='false'>(</mo><mn>1</mn><mo>−</mo><mi>w</mi><mo stretchy='false'>)</mo><mo>·</mo><mi>b</mi></mrow>"
        "<annotation encoding='application/x-tex'>G=12\\,w(1-w)\\,b</annotation></semantics></math></div>"
        f"<p class='kind'><b>符号说明：</b><i>G</i> 是每年多赚几个百分点；12 是一年的月数；<i>w</i> 是在国外的月份占多少，这里是 {w}/188，约 {nm(A['share_foreign'], 3)}；"
        f"<i>b</i> 是规则说“去国外”的月份，国外减国内的收益比其他月份平均高多少，已经去掉股市整体的影响，这里是每月 {nm(100 * A['b'], 3)}%。"
        f"代进去：12 × {nm(A['share_foreign'], 3)} × {nm(1 - A['share_foreign'], 3)} × {nm(100 * A['b'], 3)} = {pts(A['gain'])}。直觉：两边月份越是一半一半，换仓能用上的机会越多；全在一边，<i>G</i> 就是零。</p>"
    )


def who():
    return (
        "<h2 id='s5'>5. 谁在付钱</h2>"
        "<p><b>没有找到一直在付钱的人。</b>原来的说法是：美元跌了，外国股票折成美元很好看，各国基金慢慢跟着买，几个月里把价格推高；先卖给他们的人付钱。可是没有人是被迫买的。</p>"
        "<p><b>只有德国 1985 年到 1986 年初这一段对得上。</b>德国央行 1986 年的年报说，外国人那年净买进 160 亿马克的德国股票，其中 65 亿在第一季度，主要是从德国人手里买的。但股价四月中旬就见顶了，之后外国人还在买，价格却在跌："
        "马克一直涨，要和外国竞争的德国公司利润受了伤。所以就连这一段，晚来的买盘也没有一直把价格推上去。</p>"
        "<p class='kind'>这一段来自当时的公开报告，不是用我们的数据算的。</p>"
    )


def limits():
    return (
        "<h2 id='s6'>6. 这个结果没有说什么</h2><ul>"
        "<li><b>没有说新兴市场。</b>只看了五个富国。</li>"
        "<li><b>没有说 1979 到 1996 年。</b>那些年没有打开，继续留给以后的检验。</li>"
        f"<li><b>没有证明美元没有用。</b>误差大约是每年 {nm(100 * A['gain'] / A['t'], 1)} 个百分点，小于 {nm(100 * spread(A), 1)} 个百分点的好处，188 个月里本来就看不出来。</li>"
        "<li><b>没有发现一条新规则。</b>“看价格”只是一把尺子。谁想做它，要另开一张卡，并把这一次算进试过的次数。</li>"
        f"<li><b>{pts(A['gain_net'])} 里混着汇率。</b>这些基金用美元计价，美元接着跌，外国股票一分没涨它们也会赚。</li>"
        "<li><b>美元指数是后来补算的。</b>这个指数 2019 年才公布，更早的数是事后算出来的，当时的人看到的是另一个相近的指数。</li></ul>"
    )


def again():
    return (
        "<h2 id='s7'>7. 要再试，得先有什么</h2>"
        "<p><b>一个不得不动手的付钱人。</b>例如新兴市场里借了美元的公司：美元涨，按本国货币算债就变重，只能收缩；美元跌，才喘得过气。"
        "要查它，需要很多新兴市场用本国货币算的长期股票收益，还要各国有多少美元债、哪天公布的。这两样手里都没有，只有少数几个市场的股指期货，最早从 2011 年开始。</p>"
        "<p>换个周数、换几个国家、换一段年份再试，都不算新想法，不做。</p>"
    )


def made():
    return (
        "<h2 id='s8'>8. 这些数字是怎么来的</h2><ul>"
        "<li><b>什么时候：</b>2026 年 12 月 24 日。规则、国家、月份和停止条件先写好、先提交，然后只运行一次（账本第 113 行）。2021 年以后的月份没有看。</li>"
        "<li><b>数据：</b>六只基金含分红的价格来自雅虎；美元指数和三个月国库券利率来自圣路易斯联储的公开数据库（FRED）。月底只用十天以前的美元指数，按现在的发布日程，那时已经公布。</li>"
        "<li><b>第二个人核对过：</b>他们照写好的计划自己另写程序，用同一批价格和指数文件重算了一遍。扣掉成本后得到 1.41 和 1.57，t 是 1.42 和 1.56，在国外的月数和换仓次数完全一样，两个条件的结论也一样。</li>"
        "<li><b>试过几次：</b>连同早先那张美元卡（IDEA-051）的 12 个版本和一次改正重算，到这里一共 14 次。</li></ul>"
    )


def main():
    parts = [conclusion(), rule(), pictures(), formula(), who(), limits(), again(), made()]  # fmt: skip
    old = OUT.read_text() if OUT.exists() else ""
    box = re.search(r'<section id="lead-note".*?</section>', old, flags=re.S)
    lead = box.group(0) if box else "<!-- lead-note: the research lead writes this box -->"  # fmt: skip
    css = (
        ".ph{display:none}.math{overflow-x:auto;margin:10px 0}.tw{overflow-x:auto;-webkit-overflow-scrolling:touch}.how{color:#57606a}.box li{margin:7px 0}"
        "@media (max-width:760px){.ph{display:inline}.tw table{display:table;width:max-content;max-width:none}.tw td,.tw th{max-width:11em}}"
    )
    html = (
        page_head("IDEA-116 美元跌后买外国股票 · 数据探索", plotly_script(), css + wide_css())  # fmt: skip
        + "<h1>美元跌了以后，该换成外国股票吗（IDEA-116）· 数据探索</h1>"
        + lead
        + "<p class='kind'>2026-12-24 · 五个富国的股票基金对标普 500 · 2006 年 5 月到 2021 年 12 月 · 已关闭</p>"
        + "".join(parts)
        + "</body></html>"
    )
    OUT.write_text(html + "\n")
    print(OUT.name, f"{OUT.stat().st_size / 1e6:.1f} MB", "lead box:", bool(box))


if __name__ == "__main__":
    main()
