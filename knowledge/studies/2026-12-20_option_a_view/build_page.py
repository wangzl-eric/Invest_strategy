# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G186).
"""The owner's page of option A. Reads results/option_a.json and cards.json only; every number in the text is one of theirs or named with its file.

Run: PYTHONPATH=.:knowledge/studies/2026-12-20_simulation_calibration python <this folder>/build_page.py
"""

from __future__ import annotations

import json
from pathlib import Path

from page_parts import BLUE, CSS, INK, lead_box, notation, pc, plot, tbl, vline

from knowledge.shared.book_chart import plotly_script

HERE = Path(__file__).resolve().parent
PAGE = HERE / "option_a.html"
R = json.loads((HERE / "results/option_a.json").read_text())
C = {c["id"]: c for c in R["cards"]}
G = R["g127"]
ORDER = ["058", "067", "076", "068", "077", "084", "083", "071", "069", "061", "070", "075", "081", "074", "086"]  # fmt: skip
UP, DOWN, UNSURE = ["058", "067"], ["076"], ["068"]
for k, c in C.items():  # the headline is checked against the numbers at every build
    moved = (c["old_side"], c["side"])
    assert (k in UP) == (moved == ("below", "at_or_above")), k
    assert (k in DOWN) == (moved == ("at_or_above", "below")), k
    assert (k in UNSURE) == (c["side"] == "cannot_say"), k

RANKING = "半衰期、不重叠 t、胜过各基准"
RANKING_M = "半衰期、不重叠 t、胜过其他基准"
TIMED = "半衰期、不重叠 t、对基准合并回归"
LEFT = {"058": RANKING, "061": RANKING, "067": RANKING, "068": RANKING_M, "069": RANKING_M, "083": RANKING_M, "084": RANKING_M,
        "070": "体制内的其他检查", "071": TIMED, "074": TIMED, "075": TIMED, "076": TIMED, "077": TIMED, "081": "—", "086": "无"}  # fmt: skip
REAL = {
    "058": "三次，都为正：t 2.97、1.32、1.71",
    "075": "三次，都为正：t 2.36、2.86、1.87",
    "074": "三次，都为正：t 6.71、6.14、2.57；<b>后来正式筛选没过</b>（IC 0.016，t 2.06）",
    "086": "正式检验<b>没过</b>（p 0.077，要 0.0168）",
    "069": "没看过；近亲 IDEA-056 正式筛选没过（t 0.85）",
    "067": "没看过收益；赌注够不够分散是真数据",
    "076": "没看过收益；三环里只有一环成立",
    "077": "没看过收益；<b>机制没有一环成立</b>",
    "084": "没看过收益；分数 56% 是各行业的固定高低",
    "083": "没看过收益；机制只在信用债（8 只）成立",
    "071": "没看过收益",
    "061": "没看过收益；持仓那一环 20 个里 19 个成立",
    "068": "没看过，数据都没跑",
    "070": "没看过，只露出过一个自相关 0.14",
    "081": "没看过；写下的效应就是亏钱",
}


def span(v: list) -> str:
    if v[0] == 0.0 and v[1] == 0.05:
        return "低于 5%"
    low, high = pc(v[0]), pc(v[1])
    return high if low == high else f"{low} 到 {high}"


def where(c: dict) -> str:
    text = {
        "below": "线下",
        "at_or_above": "<b>线上</b>",
        "cannot_say": "<b>说不出</b>",
    }[c["side"]]
    if c["id"] in UP:
        text = "↑ 线下 → <b>线上</b>"
    if c["id"] in DOWN:
        text = "↓ 线上 → <b>线下</b>"
    if any(0.08 <= v <= 0.12 for v in c["own"]) and c["side"] != "cannot_say":
        text += "（贴线）"
    return text


def gates(c: dict) -> str:
    if c["id"] == "086":
        return "显著（扣过成本）"
    if c["id"] == "081":
        return "扣成本后显著"
    return "显著、扣成本后显著" + ("、胜过动量" if "beats_momentum" in c else "")


def main_table() -> str:
    rows = []
    for k in ORDER:
        c = C[k]
        ran = "<br><span class='note'>跑过</span>" if c["ran"] else ""
        rows.append([f"IDEA-{k}<br>{c['name']}{ran}", f"{pc(c['old'])}<br><span class='note'>{c['old_kind']}</span>",
                     f"<b>{span(c['own'])}</b>", where(c), gates(c), LEFT[k], REAL[k]])  # fmt: skip
    g, n = G["frozen +0.3, documented"], G["frozen +0.3, novel"]
    rows.append(["G127<br>简化底仓，1970–1992", "12.3%（文献档）<br>11.8%（新想法档）<br><span class='note'>假市场 2,000 条</span>",
                 f"<b>{pc(g['both'], 0)} / {pc(n['both'], 0)}<br>这个数不能用</b>，见第 5 节", "线上 → 线上，但不算数",
                 "超额显著、夏普过线", "回撤 10%、2 倍和 3 倍成本", "那些年的整本账没人看过"])  # fmt: skip
    return tbl(
        ["卡片", "旧数（哪来的）", "A 的公式数<br>（上限）", "相对 10% 线", "算进去的门", "没有公式、没算的门", "真实证据"],
        rows, "表 1　每张写过事前机会的卡：旧数和公式数",
        "两个数之间的“到”：换手或账本波动没有记录，取了最贵和最便宜两头。效应大小和折扣照卡片原文，没改。旧数取卡片最后写下、按现行规则的那个。"
        "没进表的：机会本来就是公式或手算的（IDEA-085、087、088、090、091、093、094、100、105、第一版底仓），和停下另有真实原因的（IDEA-064、065、066、073、079、082、089、097、101）。A 不改它们的边。",
    )  # fmt: skip


def chart() -> str:
    keys = [k for k in ORDER if k != "081"][::-1]
    names = [f"{k} {C[k]['name']}" for k in keys]
    bar = {
        "type": "bar", "orientation": "h", "y": names, "base": [100 * C[k]["own"][0] for k in keys],
        "x": [max(0.5, 100 * (C[k]["own"][1] - C[k]["own"][0])) for k in keys], "width": 0.45, "marker": {"color": BLUE},
        "name": "A 的公式数（上限；长条是成本两头）", "customdata": [[span(C[k]["own"]), pc(C[k]["old"])] for k in keys],
        "hovertemplate": "IDEA-%{y}<br>公式 %{customdata[0]}<br>旧数 %{customdata[1]}<extra></extra>",
    }  # fmt: skip
    dot = {
        "type": "scatter", "mode": "markers", "y": names, "x": [100 * C[k]["old"] for k in keys], "name": "旧数",
        "marker": {"size": 11, "color": "#fff", "symbol": "circle", "line": {"color": INK, "width": 2}},
        "customdata": [pc(C[k]["old"]) for k in keys], "hovertemplate": "IDEA-%{y}<br>旧数 %{customdata}<extra></extra>",
    }  # fmt: skip
    shape, label = vline(10.0, "10% 线")
    return plot(
        "sides", [bar, dot],
        {"shapes": [shape], "annotations": [label], "xaxis": {"title": {"text": "过关机会（%）"}, "range": [-2, 65]},
         "yaxis": {"categoryorder": "array", "categoryarray": names}},
        520, "图 1　圆圈是旧数，蓝条是公式数",
        "看圆圈和蓝条是不是在竖线的两边。只有 058、067（往上）和 076（往下）是；068 的蓝条横跨竖线。081 写的就是亏钱，没画。",
    )  # fmt: skip


def needs() -> str:
    rows = [
        ["IDEA-058 为负偏度收钱", span(C["058"]["own"]),
         "一份新规格；它自己的真实读数里，去掉持有收益和动量以后只剩 t 1.32，规格要先说明靠哪一部分。筛选要读的 172 个月里，127 个月的答案已经看过"],
        ["IDEA-067 跨资产持有收益", span(C["067"]["own"]), "EDA 没做完，收益一次没看过。标准误是借 058 的，自己看过才算自己的"],
        ["IDEA-084 内部人按行业买入", span(C["084"]["own"]), "它在坟场：先要有新的机制说法，因为分数 56% 是行业的固定高低，不是内部人的新消息"],
        ["IDEA-077 月末月初", span(C["077"]["own"]) + "，贴线", "它在坟场：机制没有一环成立，样本里也没看过收益。按一律 5 个基点的成本算是 "
         + pc(C["077"]["own_at_flat_5bp"]) + "，就在线下"],
    ]  # fmt: skip
    return tbl(
        ["卡片", "公式数", "还缺什么"], rows, "表 2　在线上、没跑过的四张：离跑还差什么",
        "每张还都要：按公式写的 prior 文件（工具还没改，见第 7 节）、另一个人做的跑前检查、主管点头。074 和 086 已经跑过，都没过；再跑要算新的一次试验。",
    )  # fmt: skip


def errors() -> str:
    rows = []
    for k, n in (("058", 38), ("067", 31)):
        c = C[k]
        rows.append(
            [
                f"IDEA-{k}",
                f"<b>{span(c['own'])}</b>",
                span(c["own_by_independent"]),
                span(c["own_by_count"]),
            ]
        )
    rows.append(
        [
            "IDEA-061",
            f"<b>{span(C['061']['own'])}</b>",
            "—",
            span(C["061"]["own_by_count"]),
        ]
    )
    return tbl(
        ["卡片", "真实读数的标准误（表 1 用的）", "假设每个期货都互不相关", "按真实的分散程度粗算"], rows,
        "表 3　换一个标准误，公式数变成多少",
        "058 那次读数，127 个月的标准误是 0.0125。38 个期货分四类排名，就算全都互不相关，光凭运气也该有 0.0152。真数比这个极限还小，多半是那段时间碰巧安静。"
        "所以 058 的 25% 到 30% 偏高，更稳的说法是 9.5% 到 22%，有可能就在线下。067 没有自己的读数，借的是 058 的。",
    )  # fmt: skip


def worked() -> str:
    c = C["058"]
    se0, se = 0.037137 / 2.96749, c["se"]
    e, bar, cost = c["expected_t"], c["own_bar"], c["cost"]
    lo, hi = c["own"]

    def m(x: float) -> str:
        return f"{x:.2f}".replace("-", "−")

    table = notation([
        ["e", "效应", "事前写下的、打过折的排名相关（IC）：排名和下个月涨跌有多一致", "无", "0.015（卡片原文；看过的真实值是 0.037，<b>不用它</b>）"],
        ["SE", "标准误", "只靠运气，IC 会晃多大", "同 e", f"{se:.4f}"],
        ["E", "期望的 t", "效应是运气晃动的几倍", "倍", f"{e:.2f}"],
        ["z", "显著线", "检验要求的倍数。同族试得越多，线越高", "倍", f"{bar:.2f}（这一族记录了 4 次，加这次 5 次）"],
        ["c", "成本", "一年的成本折成几个 t", "倍", f"{cost['low']:.2f} 到 {cost['high']:.2f}"],
        ["Φ", "正态分布", "标准正态里小于某个数的占比", "占比", f"Φ({m(e - bar)}) = {hi:.3f}"],
        ["P", "过关机会", "真有这么大的效应时，检验看得出来的机会", "占比", f"{lo:.3f} 到 {hi:.3f}"],
    ])  # fmt: skip
    return f"""
<div class='f'>E = e / SE　　　P = Φ( E − max( z , 1.645 + c ) )</div>
<p>意思：效应有几个“运气”那么大，减去检验要求的几个，剩下的换成机会。两道门同用一份数据，所以一起过就是过高的那道。</p>
{table}
<ol>
<li><b>效应。</b>卡片写的 IC 是 0.015，来自论文，已经打过折。</li>
<li><b>标准误，来自真实数据。</b>它真看过一次：IC 0.0371，t 2.97，所以标准误是 0.0371 / 2.97 = {se0:.4f}，127 个月。正式筛选有 172 个月，标准误缩小成 {se0:.4f} × √(127/172) = {se:.4f}。</li>
<li><b>期望的 t。</b>0.015 / {se:.4f} = {e:.2f}。</li>
<li><b>显著线。</b>只试一次要 1.5 左右。这一族已经试过 4 次，按规则算出来是 {bar:.2f}。</li>
<li><b>成本。</b>排名每月留住 0.85，换成一年换手 {cost['turnover'][0]:.1f} 倍，每边 5 个基点，一年 {1e4 * cost['cost_a_year'][0]:.0f} 个基点。账本波动没有记录，取 10% 和 3% 两头，c 是 {cost['low']:.2f} 到 {cost['high']:.2f}。扣成本后的线是 {1.645 + cost['low']:.2f} 到 {1.645 + cost['high']:.2f}。</li>
<li><b>机会。</b>取高的那道线：{e:.2f} − {bar:.2f} = {m(e - bar)}，Φ 是 {pc(hi)}；{e:.2f} − {1.645 + cost['high']:.2f} = {m(e - 1.645 - cost['high'])}，Φ 是 {pc(lo)}。</li>
</ol>
<p>旧数 5.9% 差在哪：旧表拿 12 只股票 ETF 的假市场代替它的 38 个期货，把它当成分散得很差。真实的期货分散得多，但没有表 1 那么多，见表 3。</p>"""


def build() -> str:
    g, neg, f = (
        G["frozen +0.3, documented"],
        G["measured -0.23, documented"],
        R["g127_made_up"],
    )
    plain = {k: C[k]["plain_bar"] for k in ("061", "083", "069")}
    when = tbl(
        ["什么", "哪一种", "哪天做的", "数据到"],
        [["公式数（表 1、表 2、图 1）", "新算，只用公式", R["made"][:16].replace("T", " "), "读数最晚到 2021-12-31"],
         ["真实读数（t、IC）", "以前记录的，没重跑", "2026-12-07 到 12-12", "2021-12-31"],
         ["074、086 的正式结果", "记录在案的检验", "2026-12-08、12-12", "2025-09-30"],
         ["旧数", "旧的，假市场或重抽", "2026-12-02 到 12-13", "—"]],
        "表 5　每个数是什么、什么时候做的", "每个公式数都用另一套代码从原始文件重算过，最大差 0.006 个百分点。方法先写好、提交，再算；但我事先知道旧数，心里也估过几张卡，不算全盲。",
    )  # fmt: skip
    change = tbl(
        ["现在", "改成"],
        [["去假市场的表里查一个数", "按公式算，印出数字、算了哪些门、没算哪些门，并写明“上限”"],
         ["只要写效应", "效应、标准误、成本都要写来源，少一样就拒绝"],
         ["显著线在表的列里，最多到 7 次", "从试验记录里现算，不许手填"],
         ["一个数", "没有记录的输入给两头；10% 线落在中间就写“说不出”，不放行"],
         ["底仓这类整本账手填", "先拒绝，等量出真实的剩余波动"]],
        "表 4　事前机会那个命令要改什么（只是计划）",
        "会碰到：命令本身、计分板、卡片和规格的检查、两份技能说明、一份指南、四个测试文件。不碰：筛选、审查、所有门槛、已经写好的 prior、试验记录。细节和风险在同一文件夹的 lead_prior_plan.md。",
    )  # fmt: skip
    return f"""<!doctype html><html lang='zh'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>
<title>选 A 以后是什么样：10% 线改用公式（G186）</title><style>{CSS}</style>{plotly_script()}</head><body>
<h1>选 A 以后是什么样：10% 线改用公式（G186）</h1>{lead_box(PAGE)}
<div class='box'><p><b>15 张卡里，两张从线下到线上（IDEA-058、IDEA-067），一张从线上到线下（IDEA-076），一张说不出（IDEA-068，成本没记录）。其余 11 张不变边。</b></p>
<p>A 从 2026-12-20 起生效（DX161）。机会按公式算：事前写下的效应、真实数据的标准误、显著和扣成本后显著一起算。没有公式的门写出来，所以每个数都是<b>上限</b>。10% 没变。</p>
<p><b>到了线上只表示“没被拦下”。</b>这页不重开任何卡，不跑任何检验，也不建议重开哪一张。</p>
<p><b>往上的两张都不牢。</b>它们的标准误都来自 058 那一次真实读数，而那个数偏小。按分散的赌注个数粗算，058 是 {span(C["058"]["own_by_count"])}，10% 线正好在中间；067 是 {span(C["067"]["own_by_count"])}，在线下（表 3）。</p>
<p>有两件事要先定：<b>标准误取哪个、显著线用哪一条</b>（第 3 节）。</p></div>
<p class='toc'>1 每张卡（表 1、图 1）　2 线上的四张还差什么（表 2）　3 两个选择会改变结论（表 3）　4 算一遍：IDEA-058　5 G127 的数为什么不能用　6 A 看不见什么　7 命令要改什么（表 4）　8 每个数的来历（表 5）</p>
<h2>1　每张卡</h2>{main_table()}{chart()}
<p>077 和 084 的旧数本来就在 10% 以上。它们当时停在 20% 的旧线上，不是 A 放出来的。</p>
<h2>2　线上的四张还差什么</h2>{needs()}
<h2>3　两个选择会改变结论</h2>
<h3>标准误取哪个</h3>
{errors()}
<h3>显著线用哪一条</h3>
<p>同一族试得越多，碰运气过关越容易，所以正式检验会把线抬高。IDEA-061 那一族记了 12 次，线从 1.645 抬到 {C['061']['own_bar']:.2f}。表 1 用的就是每张卡自己的这条线，因为正式跑的时候用的是它。</p>
<p>如果一律用普通的 5%（1.645），IDEA-061 变成 {span(plain['061'])}，IDEA-083 变成 {span(plain['083'])}，两张都到线上；IDEA-069 变成说不出（{span(plain['069'])}）。DX161 没写是哪条。<b>我建议用每张卡自己的线。</b></p>
<h2>4　算一遍：IDEA-058</h2>{worked()}
<h2>5　G127 的数为什么不能用</h2>
<p>同样的假设，公式给 {pc(g['both'], 0)}，旧的假市场给 12.3%。差得太多，不是少算几道门能解释的：单看“超额显著”这一道，公式期望的 t 是 {g['alpha_t']:.2f}，假市场里平均只有 {f['alpha_t']:.2f}。</p>
<p>公式把四块的权重当成固定的，成本只扣了期货展期。真跑起来权重每月在变，调仓要付钱，跟基准比剩下的波动也更大。这两样各占多少，我没有拆开。四块的风险占比还是在假市场里量的。</p>
<p>换成真实量到的股债相关 −0.23，结果是 {pc(neg['both'], 0)}，几乎不动，所以问题不在相关性。<b>G177 里我推荐过用这条公式给 G127 写事前机会，现在收回。</b>要用，得先在真实收益上量出一本类似的账剩下多少波动。G127 照旧等着，这个数不放行它。</p>
<h2>6　A 看不见什么</h2>
<ul><li>没有公式的门它不算。IDEA-074 的公式数是 {pc(C['074']['own'][0], 0)}，真跑没过。</li>
<li>效应大小还是人估的。估大一倍，机会就大很多；公式不会替人打折。</li>
<li>它只说“如果效应真有这么大，检验看不看得出来”，不说效应真的有。</li></ul>
<h2>7　命令要改什么</h2>{change}
<p>动手之前要先定四件：标准误取哪个（我建议两个都算、取低的）；显著线用哪一条；成本没记录时是不是一律不放行；整本账是不是先拒绝。改好的代码单独开一个 PR，等老板点头才合并，因为它是跑前那道关的一部分。</p>
<h2>8　每个数的来历</h2>{when}
</body></html>
"""


if __name__ == "__main__":
    PAGE.write_text(build())
    print(PAGE, len(PAGE.read_text()) // 1024, "KB")
