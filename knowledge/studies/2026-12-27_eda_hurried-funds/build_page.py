"""The Chinese exploration page of IDEA-117 (goal G315, 2026-12-28), from the saved tables of this folder.

Nothing is computed here but rounding. The page shows numbers made from CME settles, so it is written to ``data/``,
which git ignores; this file names no such number. No price after a report could be used is on the page.
Run: python knowledge/studies/2026-12-27_eda_hurried-funds/build_page.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

from knowledge.shared.book_chart import plotly_script
from knowledge.shared.eda.explore import page_head
from knowledge.shared.page_look import INK, LOOKS

HERE = Path(__file__).resolve().parent
OUT = HERE / "data" / "2026-12-28_IDEA-117_赶着交易的基金_数据探索.html"
BLUE, ORANGE, GREEN, GREY = (
    LOOKS[k].sign for k in ("explore", "event", "data", "note")
)
CN = {"energy": "能源", "metals": "金属", "grains": "谷物", "livestock": "牲畜"}
MARKETS = dict(CL="原油", NG="天然气", HO="取暖油", RB="汽油", BZ="布伦特", GC="黄金", SI="白银", HG="铜", PL="铂", PA="钯",
               ZC="玉米", ZS="大豆", ZW="小麦", ZM="豆粕", ZL="豆油", ZO="燕麦", ZR="稻谷", LE="活牛", HE="瘦猪", GF="小牛")  # fmt: skip
CONFIG = {
    "displaylogo": False,
    "responsive": True,
    "plotlyServerURL": "",
    "displayModeBar": False,
}
_n = {"图": 0, "表": 0}


def nm(x, k=2):
    return f"{round(x, k) + 0.0:.{k}f}".replace("-", "−")


def pct(x, k=0):
    return f"{100 * x:.{k}f}%".replace("-", "−")


def two(how, means):
    return (
        f"<p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>"
    )


def table(title, head, rows, how, means):
    _n["表"] += 1
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    top = f"<p class='cap'>表 {_n['表']}　{title}</p><div class='tw'><table><thead><tr>{h}</tr></thead>"
    return f"{top}<tbody>{b}</tbody></table></div>" + two(how, means)


def chart(title, fig, how, means, height=340, x="", y=""):
    _n["图"] += 1
    fig.update_layout(template="plotly_white", height=height, font=dict(family="PingFang SC, sans-serif", size=12, color=INK),
                      margin=dict(l=8, r=10, t=46, b=36), bargap=0.28,
                      legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom", traceorder="normal"))  # fmt: skip
    fig.update_xaxes(automargin=True, title=x or None)
    fig.update_yaxes(automargin=True, title=y or None)
    body = fig.to_html(full_html=False, include_plotlyjs=False, config=CONFIG)
    return f"<p class='cap'>图 {_n['图']}　{title}</p>{body}" + two(how, means)


def load():
    r = {x["check"]: x for x in json.loads((HERE / "eda_results.json").read_text())}

    def read(n):
        return pd.read_csv(
            HERE / "tables" / f"{n}.csv", keep_default_na=False, na_values=[""]
        )

    def mac(n):
        return pd.read_csv(HERE / "data" / f"{n}.tsv", sep="\t")

    return r, read, mac, json.loads((HERE / "tables/joint_falls.json").read_text())


def main():
    r, read, mac, jf = load()
    end = json.loads((HERE / "end_word.json").read_text())
    assert (
        end["IDEA-117"] == "worth a return"
        and jf["reading"] == jf["reading without 2013"] == "no clear side"
    ), "the words of this page no longer fit"
    who, over = r["who_takes_the_other_side"]["numbers"], r["hurry_is_over"]["numbers"]
    heavy = r["enough_pairs_beside_a_heavy_lean"]["numbers"]
    takers, waves, speak = read("takers"), read("waves"), read("speaking")
    ans = mac("answers").set_index(["row", "number"])["value"]
    v, moved = (
        ans["not_only_last_weeks_price", "to 2021"],
        ans["price_moves_with_funds", "share of pairs"],
    )
    cost = {c: ans["can_pay_cost", c] for c in [*CN, "mean"]}
    t = takers[
        (takers["sample"] == "legs")
        & (takers["window"] == "whole")
        & (takers["side"] == "both")
    ].set_index(
        "taker"
    )  # noqa: E731
    wave = waves[(waves["sample"] == "legs") & (waves["window"] == "whole")].set_index(
        "number"
    )
    s = speak[
        (speak["form"] == "funds")
        & (speak["clear at"] == 1)
        & (speak["window"] == "whole")
    ].set_index("class")
    inside, outside, se = (
        jf["mean Z, joint falls"],
        jf["mean Z, other months"],
        jf["standard error, joint falls"],
    )
    n_in, n_out = jf["months"]["joint falls"], jf["months"]["others"]

    box = f"""<div class='box'><ul>
<li><b>这个想法的前半段站得住，值得问你要不要看一次收益。</b>四条能叫停它的线，一条也没有碰到。还没有看过任何收益，“值得看”不等于“能赚钱”。</li>
<li><b>基金赶着买卖时，生产商接走 {pct(who['PM'])}。</b>但这个平均数主要来自谷物（{pct(t.at['PM', 'grains'])}）和牲畜（{pct(t.at['PM', 'livestock'])}）。能源里生产商只接 {pct(t.at['PM', 'energy'])}，接得更多的是其他大户（{pct(t.at['OR', 'energy'])}）。</li>
<li><b>等我们能进场时，基金这一波基本做完了。</b>我们持有的那一周，基金只再走原来那一步的 {pct(over['C2'])}；25% 以上才算“还没完”。</li>
<li><b>成本不算拦路，谷物最紧。</b>一次来回平均 {pct(cost['mean'], 2)}，公开论文里的报酬是 0.30%。谷物要 {pct(cost['grains'], 2)}。买卖价差没有实测，所以只能说“没有被否定”。</li>
<li><b>机会不多：四类商品加起来一年 {nm(over['pairs'] / (800 / 52), 0)} 次。</b>论文说报酬集中在“基金的急，正好撞上生产商也站得很满”的时候，这种一年只有 {nm(heavy['both a year'], 0)} 次，低于事先定的 12 次。</li>
<li><b>股票和国债一起跌的 {n_in} 个月里，看不出基金统一站哪一边。</b>只有金属看得出在卖（{n_in} 个月里 {nm(n_in * jf['share of joint falls in which funds sold']['metals'], 0)} 个月），四类合起来 {nm(inside['all'])}，没到事先定的 −0.25。</li></ul></div>"""

    f1 = go.Figure()
    names = [
        ("PM", "生产商和贸易商", BLUE),
        ("SD", "掉期商", GREEN),
        ("OR", "其他大户", ORANGE),
        ("NR", "小户", GREY),
    ]
    for k, name, colour in names:
        f1.add_bar(x=[CN[c] for c in CN], y=[100 * t.at[k, c] for c in CN], name=name, marker_color=colour,
                   text=[pct(t.at[k, c]) if abs(t.at[k, c]) >= 0.08 else "" for c in CN], textposition="inside")  # fmt: skip
    f1.update_layout(barmode="relative")
    c1 = chart("基金赶着买卖的那一周，谁站在对面（占基金买卖量的百分比）", f1,
               "每根柱子是一类商品，四种颜色加起来是 100%。蓝色越高，越像“生产商在替基金接货”这个故事。",
               f"故事在谷物和牲畜里是真的，在能源和金属里只对一半。金属里掉期商接走 {pct(t.at['SD', 'metals'])}，他们背后是做指数和做对冲的客户，不是等着收报酬的生产商。",
               y="%")  # fmt: skip

    f2 = go.Figure()
    for (c, name), colour in zip(
        [*CN.items(), ("mean", "四类平均")], (BLUE, GREEN, ORANGE, GREY, INK)
    ):
        f2.add_scatter(x=["赶着交易的那周", "之后第 1 周", "第 2 周（我们持有）", "第 3 周", "第 4 周"],
                       y=[1, *(wave.at[f"C{h}", c] for h in range(1, 5))], name=name, mode="lines+markers",
                       line=dict(color=colour, width=4 if c == "mean" else 1.5))  # fmt: skip
    f2.add_hline(
        y=0.25, line_dash="dash", line_color=GREY, annotation_text="0.25：再高就算还没做完"
    )
    c2 = chart("基金这一波要走多久（赶着交易的那周算 1）", f2,
               "线掉到 0，说明基金停手了；一直在高处，说明还在继续；掉到负数，说明开始往回做。",
               f"第 1 周还走 {pct(over['C1'])}，到第 2 周只剩 {pct(over['C2'])}。牲畜慢一些，第 1 周还有 {pct(wave.at['C1', 'livestock'])}，但第 2 周也停了。")  # fmt: skip

    f3 = go.Figure()
    keys = [*CN, "all"]
    f3.add_bar(x=[*CN.values(), "四类平均"], y=[inside[c] for c in keys], name=f"一起跌的 {n_in} 个月", marker_color=ORANGE,
               error_y=dict(type="data", array=[se[c] for c in keys], color=INK, thickness=1.2))  # fmt: skip
    f3.add_bar(
        x=[*CN.values(), "四类平均"],
        y=[outside[c] for c in keys],
        name=f"其他 {n_out} 个月",
        marker_color=GREY,
    )
    f3.add_hline(y=-0.25, line_dash="dash", line_color=GREY, annotation_text="−0.25")
    c3 = chart("股票和国债一起跌的月份里，基金在买还是在卖", f3,
               "柱子朝下是在卖，−1 等于卖掉一个平常月份的量；平均低到 −0.25（虚线）才算基金在撤出。竖线是误差：竖线碰到 0，就分不清是不是碰巧。",
               f"金属在 {n_in} 个月里有 {nm(n_in * jf['share of joint falls in which funds sold']['metals'], 0)} 个月是卖的，是唯一明显的一类；其他三类的误差线都碰到 0。"
               f"去掉 2013 年，平均是 {nm(jf['mean Z, joint falls without 2013']['all'])}，也没过线，说法不变。")  # fmt: skip

    each = pd.DataFrame(jf["each month"]).T
    f4 = go.Figure(go.Heatmap(z=each[list(CN)].T.values, x=list(each.index), y=list(CN.values()), zmid=0, zmin=-2.5, zmax=2.5,
                              colorscale=[[0, "#b5432f"], [0.5, "#ffffff"], [1, "#0b7fa3"]], colorbar=dict(title="", thickness=10),
                              text=each[list(CN)].T.round(1).values, texttemplate="%{text}"))  # fmt: skip
    f4.update_xaxes(type="category")
    c4 = chart(f"每一个一起跌的月份，基金在每一类商品里做了什么", f4,  # noqa: F541
               "红色是卖，蓝色是买，颜色越深动作越大。一整列都红，才是“基金统一撤出商品”。",
               "很少有一整列同色。基金在这些月份没有统一动作，所以“一起跌时被迫卖商品”不能当成规律。金属那一行红得多一些，算一条线索。", height=300)  # fmt: skip

    by_in = jf["by market, joint falls"]
    order = sorted(by_in, key=by_in.get)
    f5 = go.Figure(go.Bar(x=[by_in[m] for m in order], y=[MARKETS[m] for m in order], orientation="h",
                          marker_color=[ORANGE if by_in[m] < 0 else BLUE for m in order]))  # fmt: skip
    c5 = chart("同样这些月份，分到每个市场", f5, "紫红色是基金平均在卖，蓝色是在买。",
               f"卖得最多的是{MARKETS[order[0]]}、{MARKETS[order[1]]}和{MARKETS[order[2]]}，买得最多的是{MARKETS[order[-1]]}和{MARKETS[order[-2]]}。"
               f"只有 {n_in} 个月，单个市场的数字只能当线索。", height=460)  # fmt: skip

    t1 = table("四类商品各有多少次机会（2010-06 到 2025-09）", ["", *CN.values(), "合计"], [
        ["一年能进场几次", *(nm(s.at[c, "pairs a year"], 1) for c in [*CN, "all"])],
        ["假如各市场互不相干，一年会有几次", *(nm(s.at[c, "speaking weeks a year, noise"], 1) for c in [*CN, "all"])]],
        "一次机会，要同一类里既有基金赶着买的，又有赶着卖的。第二行是各市场完全各走各的时候该有的次数。",
        "实际次数不到一半。原因是基金常把整类商品一起买、一起卖，类里面就没有一买一卖可做。基金的急多半是整类的，这一点对后面怎么设计很要紧。")  # fmt: skip

    word = {"holds": "成立", "refuted": "不成立", "undecided": "说不清"}
    rows = [("生产商接走一半以上吗", "能叫停", "who_takes_the_other_side", f"{pct(who['PM'])}；不算谷物 {pct(who['PM without grains'])}"),
            ("我们持有时，基金做完了吗", "能叫停", "hurry_is_over", f"还剩 {pct(over['C2'])}，2018 年以后 {pct(over['C2 from 2018'])}"),
            ("不只是上周价格的影子吗", "能叫停", "not_only_last_weeks_price", f"过去五周的价格解释了 {pct(v)}"),
            ("成本低于报酬的一半吗", "能叫停", "can_pay_cost", f"平均 {pct(cost['mean'], 2)}，能源 {pct(cost['energy'], 2)}，金属 {pct(cost['metals'], 2)}，谷物 {pct(cost['grains'], 2)}"),
            ("数据够不够全", "条件", "data_suffice", "四类每年都够"),
            ("同一周价格跟着基金走吗", "只写明", "price_moves_with_funds", f"{pct(moved)} 的时候是"),
            ("第 3、4 周基金不再加了吗", "只写明", "funds_keep_adding", f"{pct(r['funds_keep_adding']['numbers']['same way'])}，和扔硬币一样，说明停了"),
            ("第 1 周基金没有往回做吗", "只写明", "funds_do_not_undo_in_week_1", "没有往回做"),
            ("2021 年以后还是生产商在接吗", "只写明", "takers_since_2021", f"{pct(r['takers_since_2021']['numbers']['PM'])}；不算谷物只有 {pct(r['takers_since_2021']['numbers']['PM without grains'])}"),
            ("动荡的星期（VIX 高过 25）也做完了吗", "只写明", "hurry_in_violent_weeks", f"只有 {int(r['hurry_in_violent_weeks']['numbers']['pairs'])} 次，每一类都不到 20 次"),
            ("论文说有报酬的那一种，够常见吗", "只写明", "enough_pairs_beside_a_heavy_lean", f"一年 {nm(heavy['both a year'], 1)} 次，要 12 次")]  # fmt: skip
    t2 = table("十一个问题，线都在看数据之前定好", ["问题", "作用", "答案", "数字"],
               [[q, role, f"<b>{word[r[k]['status']]}</b>", number] for q, role, k, number in rows],
               "“能叫停”的四个问题，任何一个答案是“不成立”，这个想法就停。“只写明”的不会叫停，但必须摆在旁边。",
               "四个关键问题都成立，所以按事先写好的规则，结论是“值得看一次收益”。两个弱点也很清楚：能源和金属里接货的多半不是生产商，论文里真正有报酬的那种机会太少。")  # fmt: skip

    e61 = end["IDEA-061, from"]
    parts = [
        "<h2 id='s1'>1. 先看结论</h2>" + box,
        "<h2 id='s2'>2. 谁在赶，谁在接</h2><p>有些基金跟着规则走：信号一变，这周就必须卖或者买。它们急，对面的人就能要个好价钱。这一节看对面到底是谁。“赶”的意思是：这一周的买卖量，超过这个市场过去一年里平常的一周。</p>"
        + c1
        + t1,
        "<h2 id='s3'>3. 等我们能进场，这一波还在走吗</h2><p>持仓报告记的是星期二，通常星期五下午才公布。我们最早下星期一进场，拿一个星期左右。如果那时基金还在卖，我们就是在接飞刀。</p>"
        + c2,
        "<h2 id='s4'>4. 股票和国债一起跌的月份</h2><p>这里只看这些月份<b>里面</b>发生了什么。跌<b>之前</b>基金站在哪一边，没有看，这一问也不再做了：连这些月份里面都看不出统一的方向，十几个月也说不清。2022 年封存，没有放进来，而那一年恰好是一起跌最多的一年。</p>"
        + c3
        + c4
        + c5,
        "<h2 id='s5'>5. 每条线的结果</h2>" + t2,
        f"""<h2 id='s6'>6. 旁边那张卡：慢的那一种（IDEA-061）</h2><p>慢的意思是：不看这周谁在赶，看生产商是不是比自己平常站得更满。<b>它会动，但动得太慢。</b>四类加起来，一年只有 {nm(e61['episodes_a_year'], 0)} 次新的机会，事先定的线是 12 次。要靠它，得有更长的历史。所以它继续停着，只在四种报酬放在一起的那次检验里占一个位置。</p>""",
        """<h2 id='s7'>7. 我的建议</h2><ul><li><b>先不单独为它看收益。</b>规则允许看，但机会少，而且最像样的谷物成本也最紧。把它放进四种报酬的联合检验里，当成第二段（2010 到 2021 年）的一个成分。</li>
<li><b>如果只看一次，先看谷物和牲畜，还是四类都看，要在看之前定。</b>现在知道生产商只在这两类里真的接货；看完收益再挑，就不算数了。</li>
<li><b>要你决定的只有一件：</b>能不能拿基金的仓位，去对报告公布以后的价格。</li></ul>""",
        """<h2 id='s8'>8. 怎么算的</h2><ul><li>仓位来自美国商品期货交易委员会每周的分类持仓报告，20 个芝商所商品，2010-06 到 2025-09。凡是用到价格的，只到 2021 年底。</li>
<li>一次机会：同一类商品里，买基金卖得最急的那个，卖基金买得最急的那个。四类各占一样的分量，免得谷物七个市场说了算。</li>
<li>“一起跌”：标普 500 基金（SPY）和 7 到 10 年国债基金（IEF）从上个月最后一个持仓日到这个月最后一个持仓日，总收益都是负的。仓位的变化也是在这同两天之间算的。第一次算用的是整月，差了几天，2026-12-28 改正，月份从 14 个变成 12 个，说法没变。</li>
<li>计划在看数据之前写好并上传；动荡星期那一行第一次运行没有答案，因为次数不够，线没有动。</li>
<li>重要的数字由两套分开写的程序各算一遍。第一次对出四处小差别，都是计划里一句话能有两种读法；读法统一以后，对过的数字每一位都一样，结论也从没变过。</li></ul>""",
    ]
    css = ".tw{overflow-x:auto}.how{color:#57606a}.box li{margin:7px 0}@media (max-width:760px){.tw table{display:table;width:max-content;max-width:none}.tw td,.tw th{max-width:11em}}"
    heads = ("先看结论", "谁在赶，谁在接", "这一波还在走吗", "一起跌的月份", "每条线的结果", "慢的那一种", "我的建议", "怎么算的")
    toc = (
        "<div class='toc'>"
        + " · ".join(f"<a href='#s{i}'>{i}. {h}</a>" for i, h in enumerate(heads, 1))
        + "</div>"
    )
    kind = "2026-12-28 · 数据探索，只看仓位和成本 · 没有看过任何报告公布以后的价格 · 数据到 2025-09，用到价格的到 2021 · 含芝商所价格算出的数，只留在这台电脑上"
    html = page_head("IDEA-117 赶着交易的基金 · 数据探索", plotly_script(), css)
    html += (
        f"<h1>基金赶着买卖商品时，站在对面有没有道理（IDEA-117）</h1><p class='kind'>{kind}</p>"
        + parts[0]
        + toc
        + "".join(parts[1:])
        + "</body></html>"
    )
    OUT.write_text(html + "\n")
    print(OUT, f"{OUT.stat().st_size / 1e6:.1f} MB", _n)


if __name__ == "__main__":
    main()
