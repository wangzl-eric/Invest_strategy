"""The four sample pages of the G272 plan: the home page, one card, its 数据探索 and its 回测, in the proposed look.

2026-12-23, researcher session page-design. Every number and every sentence about a result is copied by code or word
for word from pages and result files that are already in the repo (card IDEA-103); the home page repeats what the real
one showed on 2026-12-22 at 23:54. Nothing here runs a test or a backtest. ``build_page.py`` puts the result into the
owner's page; nothing else imports this file.
"""

from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd
import plotly.graph_objects as go

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT)]

import look  # noqa: E402

from knowledge.shared.book_chart import BookSpec, book_chart  # noqa: E402

STUDIES = ROOT / "knowledge/studies"
EDA = STUDIES / "2026-12-16_eda_duration-insurance"
BOX = STUDIES / "2026-12-17_sandbox_daily-insurance"
CARD, NAME = "IDEA-103", "久期趋势买保险"

E = html.escape


# --------------------------------------------------------------------------- pieces copied from the saved pages


def saved(folder: Path) -> str:
    """The saved report of a study, as text."""
    return next(folder.glob("*_IDEA-103_*.html")).read_text("utf-8")


def lead_box(text: str) -> str:
    """The lead's box word for word, folded: its first paragraph stays in sight, the rest opens."""
    m = re.search(r'<section id="lead-note".*?</section>', text, re.S)
    parts = re.findall(r"<(p|ul|table|div)\b[^>]*>(.*?)</\1>", m[0], re.S)
    first = next(b for t, b in parts if t == "p" and "一句话" in b)
    rest = m[0].split(first, 1)[1].split("</p>", 1)[1].rsplit("</section>", 1)[0]
    rest = re.sub(r' style="[^"]*"', "", rest).replace("<table", '<div class="tbl"><table').replace("</table>", "</table></div>")  # fmt: skip
    when = re.search(r"研究主管写于 ([\d-]+ [\d:]+)|(20\d\d-\d\d-\d\d \d\d:\d\d)", m[0])
    stamp = f'<span class="note">{when[1] or when[2]}</span>' if when else ""
    return f'<details class="lead"><summary><b>主管的读法</b>{stamp}<span class="peek">{first}</span> </summary>{rest}</details>'


def table(text: str, caption: str) -> str:
    """The table that follows a caption, copied from the saved page; only its frame is new."""
    i = text.index(caption)
    t = re.search(r"<table\b.*?</table>", text[i:], re.S)[0]
    return '<div class="tbl">' + re.sub(r' (?:style|class)="[^"]*"', "", t) + "</div>"


def after(text: str, caption: str, tag: str) -> str:
    """The first ``tag`` with words after a caption, copied from the saved page: a note, a reading, an intuition."""
    rest = text[text.index(caption) :].split("</table>", 1)[1]
    return re.search(rf"<{tag}>(.*?)</p>", rest, re.S)[1].replace("\n", "").strip()


def read(how: str, says: str) -> str:
    return (
        f'<dl class="read"><dt>怎么看</dt><dd>{how}</dd><dt>说明什么</dt><dd>{says}</dd></dl>'
    )


# --------------------------------------------------------------------------- the two charts


def bears_chart(dark: bool = False) -> str:
    """The thirteen bears of table 2 and what version A paid out in each: dots, no curve."""
    eps = json.loads((EDA / "results/rest.json").read_text())["premium_payout"]["A"]["episodes"]  # fmt: skip
    ink, grid = ("#e6eaf0", "#2e3745") if dark else ("#2b2b2b", "#e6eaf0")
    rows = [
        (f"{a.replace('-', '.')} 到 {v['end'].replace('-', '.')}", v["payout"] * 100, "secular" in v["group"])
        for a, v in eps.items()
    ][::-1]  # fmt: skip
    f = go.Figure()
    for long, name, colour in ((True, "1965–81 长熊市，五段算一组", "#257de0"), (False, "1983 年以后，每段各算一组", "#f47230")):  # fmt: skip
        r = [x for x in rows if x[2] == long]
        f.add_bar(x=[x[1] for x in r], y=[x[0] for x in r], orientation="h", width=0.08, marker_color=colour, showlegend=False, hoverinfo="skip")  # fmt: skip
        f.add_scatter(x=[x[1] for x in r], y=[x[0] for x in r], mode="markers+text", name=name, marker=dict(size=13, color=colour), text=[f"{x[1]:.0f}%" for x in r], textposition="middle right", textfont=dict(size=13, color=ink), hovertemplate="%{y}<br>多赚 %{x:.1f}%<extra></extra>", cliponaxis=False)  # fmt: skip
    f.update_layout(
        autosize=True, height=452, margin=dict(l=8, r=44, t=34, b=56), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="PingFang SC, sans-serif", size=13, color=ink), legend=dict(orientation="h", x=0, y=1.0, xanchor="left", yanchor="bottom", itemclick=False, itemdoubleclick=False),
        xaxis=dict(range=[0, 74], ticksuffix="%", gridcolor=grid, zeroline=True, zerolinecolor=ink, fixedrange=True, title=dict(text="保险 A 的赔付<br>（10% 波动，日收益相加）", font=dict(size=13))),
        yaxis=dict(categoryorder="array", categoryarray=[x[0] for x in rows], automargin=True, fixedrange=True, ticks="", ticklabelstandoff=8),
    )  # fmt: skip
    return (
        f'<div id="bears"></div><script>(function(){{const f={f.to_json()};Plotly.newPlot("bears",f.data,f.layout,'
        "{responsive:true,displaylogo:false,displayModeBar:false})})()</script>"
    )


def growth_chart() -> str:
    """图 1 of the saved backtest again: same file, same books, three of its five curves."""
    px = pd.read_csv(BOX / "results/proxy_daily.csv.gz", index_col=0, parse_dates=True)
    specs = {
        "plain": BookSpec("M-103 60/40 代理（不加保险）", "60% 股票，40% 十年期国债，每月初回到 60/40", "#7f7f7f", dash="dash", excess=True, holds="股票、十年期国债", differs="基准"),
        "D_A": BookSpec("M-110 60/40 + 每日保险 A（G164）", "趋势分每天收盘后重算，下一个交易日照做；债券拿满或者清空", "#257de0", main=True, excess=True, holds="股票、十年期国债", differs="每天决定"),
        "D_B": BookSpec("M-111 60/40 + 每日保险 B（G164）", "同上，趋势分是 −1 时做空债券", "#f47230", excess=True, holds="股票、十年期国债", differs="可以做空"),
    }  # fmt: skip
    pos = _positions(px)
    hold = pd.DataFrame({"EQ": 60.0, "UST10": 40.0 * pos}, index=px.index)
    chart = book_chart(
        px[list(specs)], specs, holdings=hold, holdings_book="D_A",
        labels={"EQ": "美股市场（Ken French）", "UST10": "十年期国债（FRED 构造）"}, sleeves={"EQ": "equity", "UST10": "rates"},
        presets=[("全程", "1963-02-01"), ("1982 起", "1982-01-04"), ("2000 起", "2000-01-03")],
        element_id="c1", fig_label="图 1", table_label="表 1",
        caption="保险把 60/40 的最深回撤从“通胀型”那段（1968–74，股债一起跌）换到“通缩型”那段（2000–09，债券在涨）",
    )  # fmt: skip
    # step 6: the names of the curves stand beside their ends (above them on a phone), not 650 px lower down under the holdings
    below = "legend:{orientation:'h',x:0,y:H&&NARROW?-0.24:-0.06,yanchor:'top'}"
    assert chart.count(below) == 1
    beside = "legend:NARROW?{orientation:'h',x:0,y:1.01,yanchor:'bottom'}:{x:1.01,xanchor:'left',y:1,yanchor:'top'}"
    return chart.replace(below, beside)


def _positions(px: pd.DataFrame) -> pd.Series:
    """The saved daily position of version A, the way the study's own page reads it."""
    p = pd.read_csv(BOX / "results/positions_daily_A.csv", index_col=0, parse_dates=True).iloc[:, 0]  # fmt: skip
    return p.reindex(px.index.union(p.index)).ffill().reindex(px.index).fillna(1.0)


# --------------------------------------------------------------------------- the pages


def top(now: str = "今天") -> str:
    """The head every page of the site shares: where am I, find a card, five entries."""
    ent = "".join(
        f'<a href="#" data-go="{"home" if n == "今天" else ""}"{" aria-current=page" if n == now else ""}>{n}</a>'
        for n in ("今天", "卡片", "发现", "团队", "规则")
    )
    return (
        '<header class="top"><div class="bar"><a class="brand" href="#" data-go="home">研究主页</a>'
        '<div class="find"><input type="search" aria-label="找一张卡" placeholder="找一张卡：编号或名字" autocomplete="off"><ul class="hits"></ul></div>'
        f'<nav class="ent" aria-label="五个入口">{ent}</nav></div></header>'
    )


def door(kind: str, words: str, go_to: str = "") -> str:
    d = look.door(kind, "#", words)
    return d.replace('<a class="door"', f'<a class="door" data-go="{go_to}"')


ASKS: List[Tuple[str, str, str, str]] = [
    ("签收信用债探索页要用的六个免费数据序列吗？", "签收", "12-22", "我核对过，可以签收。不回复会怎样：不签收，信用债探索页先不发。"),
    ("你帮我弄数据，先弄哪份？", "先弄个股", "12-22", "① 个股全历史（含退市股和财报）② ETF 每日份额和净值 ③ 高收益债利差 1996 年起 ④ 10 年美债期权。不回复会怎样：不买，等你回。"),
    ("要检验“只在议息日拿一天股票”，得改两处规则。改吗？", "都改", "12-22", "成本和其他门槛不变，过去 22 个检验的结论一个都不会变。不回复会怎样：都不改，等你回；议息日检验先不跑。"),
]  # fmt: skip
NEW: List[Tuple[str, str, str]] = [
    ("explore", "通胀保值债", "22:26"),
    ("explore", "类别内的动量", "21:43"),
    ("explore", "关联的篮子", "21:00"),
    ("explore", "跌后涨回的月份", "20:09"),
    ("explore", "按压力期波动定仓", "19:28"),
    ("review", "差一点没过的卡", "16:29"),
    ("explore", "美债", "11:47"),
]
RUNS: List[Tuple[str, str, str, bool, bool]] = [
    ("IDEA-096", "把底仓拆成互相独立的模块", "回测做完，未提升", True, True),
    ("IDEA-111", "一条信用周期规则：利差宽时多拿信用，有人被迫抛售时先换成国库券，利差窄时换到短久期和 BB 级", "数据探索做完", True, False),
    ("IDEA-106", "问卷数据的动能落后于实际活动数据时，减一半股票和信用仓位", "数据探索做完", True, False),
    ("IDEA-104", "只在通胀状态下才买久期保险", "数据探索做完", True, False),
    ("IDEA-058", "负偏度在各类资产里都有报酬", "数据探索做完", True, False),
    ("IDEA-067", "利率高的货币跑赢利率低的货币，赚的是市场恐慌时一起下跌的风险钱", "数据探索做完，页面只在这台电脑上", True, False),
    ("IDEA-069", "各只 ETF 的月份季节性，往后的年份会重复", "数据探索在做", False, False),
]  # fmt: skip


def home_page() -> str:
    asks = "".join(
        f'<article class="ask"><p class="q">{q}</p><div class="act"><button class="copy" type="button" data-copy="{a}">复制“{a}”</button>'
        f'<a href="#" data-go="">看材料</a><span class="since">{d} 开始等</span><details><summary>细节，和不回复会怎样</summary>{w}</details></div></article>'
        for q, a, d, w in ASKS
    )
    new = "".join(
        f'<li><a href="#" data-go="">{look.swatch(k)}<div><b>{n}</b><span>{look.KINDS[k]["zh"]}</span></div><time>{t}</time></a></li>'
        for k, n, t in NEW
    )
    runs = "".join(
        f'<tr><td><span class="id">{i}</span><a class="name" href="#" data-go="">{n}</a></td><td>{s}</td><td><div class="doors">'
        + (door("explore", "数据探索") if x else '<span class="none">还没有数据探索</span>')
        + (
            door("backtest", "回测")
            if b
            else '<span class="none">还没有回测</span>'
            if x
            else ""
        )
        + "</div></td></tr>"
        for i, n, s, x, b in RUNS
    )
    return top() + (
        '<main class="col home"><section aria-label="等你决定"><h2 class="you">等你决定<span>5 件，最久的从 12-22 开始等</span></h2>'
        f'{asks}<article class="ask"><p class="note" style="margin:0">另外 2 件在真主页上，样张里不放。</p></article></section>'
        '<section aria-label="新到的页"><h2>新到的页</h2><p class="day">今天，12 月 22 日</p>'
        f'<ul class="new">{new}</ul></section>'
        f'<section class="wide" aria-label="正在推进"><h2>正在推进<span>7 张卡</span></h2><table class="runs"><tbody>{runs}</tbody></table></section></main>'
    )


def _sentence(folder: Path) -> str:
    """The page's own conclusion, first bold sentence, word for word."""
    m = re.search(r"<b>结论：(.*?)</b>", saved(folder), re.S)
    return " ".join(re.sub(r"(?<=[^\x00-\x7f])\s*\n\s*", "", m[1]).split())


def big(kind: str, words: str, made: str, go_to: str) -> str:
    k = look.KINDS[kind]
    edge = k["bg"] if k["solid"] else k["sign"]
    return (
        f'<a class="big" href="#" data-go="{go_to}" style="background:{k["bg"]};color:{k["ink"]};border:1px solid {edge}">'
        f'<span class="k">{k["zh"]}</span><svg viewBox="0 0 460 132" aria-hidden="true">{look.sign(kind)}</svg><span class="s">{words}</span><span class="d">{made} 做的</span></a>'
    )


def card_page() -> str:
    log = [
        ("12-22 10:49", "数据探索页换成了标准文件名；改了卡片（PR 425）"),
        ("12-21 06:06", "记录更正，改了卡片（PR 386）"),
        ("12-19 02:55", "引出一张新卡：IDEA-104 只在通胀状态下才买久期保险（PR 344）"),
    ]
    rows = "".join(f"<li><time>{t}</time><span>{w}</span></li>" for t, w in log)
    return top("卡片") + (
        f'<main class="col"><h1>用久期趋势给长期债券熊市买保险</h1><p class="note" style="margin:0 0 10px">{CARD}</p>'
        '<p class="say"><b>停住。</b>按事先的规则勉强通过，但 2022 年以后的数据回答不了“保险有没有用”；先暂存，作为后续状态规则的对照。</p>'
        f'<div class="two">{big("explore", _sentence(EDA), "2026-12-17", "explore")}{big("backtest", _sentence(BOX), "2026-12-17", "backtest")}</div>'
        f'<h3>这张卡的其他页</h3><div class="doors" style="flex-wrap:wrap">{door("backtest", "三重障碍判持有，2026-12-19")}{door("backtest", "久期趋势买保险，2026-12-19")}<a class="none" style="border-style:solid;color:var(--link)" href="#" data-go="">在 JupyterLab 里打开笔记本</a></div>'
        "<h2>从哪来，引出了什么</h2><p>从 IDEA-101 的趋势分来，引出了 IDEA-104：只在通胀状态下才买久期保险。</p>"
        f'<h2>往来<span>11 条，最新的在上</span></h2><ul class="log">{rows}</ul><details class="fold"><summary>再早的 8 条</summary><p class="note">样张里不放。</p></details></main>'
    )


def explore_page(dark: bool = False) -> str:
    t = saved(EDA)
    b = look.band("explore", CARD, NAME, "2026-12-17", [("backtest", "#backtest")], card_href="#card", home="#home")  # fmt: skip
    nums = [
        ("9 组", "互相独立的熊市，保险在每一组里都是赔付"),
        ("6 个月", "熊市开始后，趋势分平均要等这么久才第一次翻成做空"),
        ("60%", "去掉 1965–81 那一组，赔付只收回保费的六成"),
        ("−22.8%", "2008 年 60/40 加上保险 A 的收益；不加是 −18.6%"),
    ]
    li = "".join(f"<li><b>{a}</b><span>{w}</span></li>" for a, w in nums)
    return b + (
        f'<main class="col"><h1>长期国债跌几年的时候，按趋势离场像不像一份保险</h1>{lead_box(t)}<p class="answer">{_sentence(EDA)}</p>'
        f'<div class="first"><div><ul class="nums">{li}</ul><p class="how">十年期国债，1963 到 2021 年，训练期。数据来自 FRED，2026-12-16 算的。</p></div>'
        f'<figure><figcaption>图 1　13 段熊市里保险都有赔付，大头在 1981 年以前</figcaption>{bears_chart(dark)}'
        + read("一行是一段债券熊市，点越靠右，赔付越多。这张图画的就是表 1 里“A 的赔付”那一列。", "保费很贵，钱主要来自一段。1965–81 长熊市一组赔了 +246%（A）和 +414%（B），之后每组只有 +4% 到 +43%。")
        + "</figure></div>"
        f'<details class="fold"><summary>这些数字从哪来、什么时候算的</summary>{table(t, "表 9 · 每个数字从哪来")}</details>'
        + toc([("s1", "1. 熊市先定好，再看收益"), ("s2", "2. 三次计数查看")])
        + f'<h2 id=s1>1. 熊市先定好，再看收益</h2><figcaption>表 1　持续熊市：在读任何策略收益之前，只按月末十年期收益率定好</figcaption>{table(t, "表 2 · 持续熊市")}<p class="note">{after(t, "表 2 · 持续熊市", "p class=.note.")}</p>'
        f'<h2 id=s2>2. 三次计数查看</h2><figcaption>表 2　月末趋势分和十年期国债之后的超额收益</figcaption>{table(t, "表 1 · 三次计数查看")}<p>{after(t, "表 1 · 三次计数查看", "p")}</p>'
        '<p class="note">样张到这里。后面各节照搬原页，数字和文字都不改。</p></main>'
    )  # fmt: skip


def backtest_page() -> str:
    t = saved(BOX)
    b = look.band("backtest", CARD, NAME, "2026-12-17", [("explore", "#explore")], card_href="#card", home="#home")  # fmt: skip
    rows = [("加每日保险 A", "−37.3%", "−22.3%", "0.121"), ("不加保险", "−41.1%", "−18.6%", "0.112")]  # fmt: skip
    tr = "".join(f'<tr{" class=ref" if i else ""}>' + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for i, r in enumerate(rows))  # fmt: skip
    return b + (
        f'<main class="col"><h1>保险改成每天决定，比每月决定好多少</h1>{lead_box(t)}<p class="answer">{_sentence(BOX)}</p>'
        f'<div class="facts"><table class="vs"><thead><tr><th></th><th>最大回撤</th><th>2008 年</th><th>Calmar</th></tr></thead><tbody>{tr}</tbody></table>'
        '<p class="how">60% 股票、40% 十年期国债，1963-02 到 2021-12，训练期沙盒，不算一次试验。都是相对三个月国库券的超额收益，每次换仓扣 2 个基点。A 每年换仓 12 次。</p></div>'
        f"<figure>{growth_chart()}"
        + read("三层共用一根时间轴：上面是 1 元变成多少，中间是从最高点跌了多少，下面是当时拿着什么。改起点，三层和表一起重算。", "Calmar 变好全靠最大回撤落在哪一段：不加保险时最深的是 1968-11 至 1974-10（-41.1%），每日 A 把它压到 −37.0%（就是 1973–74 只剩股票的那一截），可 2000-03 至 2009-03 那段从 −33.6% 加深到 −37.3%，成了新的最深回撤。")
        + "</figure>"
        f'<details class="fold"><summary>这些数字从哪来、什么时候算的</summary>{table(t, "表 1 · 每个数字从哪来")}</details>'
        + toc([("s1", "1. 只换决策频率，三档成本")])
        + "<h2 id=s1>1. 只换决策频率，三档成本</h2>"
        f'<figcaption>表 2　月度、每周、每日</figcaption>{table(t, "表 5 · 只换决策频率")}'
        + read("每一行是同一条规则，只是多久决定一次不同。", after(t, "表 5 · 只换决策频率", "p").replace("<b>读法：</b>", ""))
        + '<p class="note">样张到这里。后面各节照搬原页，数字和文字都不改。</p></main>'
    )  # fmt: skip


def toc(items: List[Tuple[str, str]]) -> str:
    links = "".join(f'<a href="#{i}" data-at="{i}">{E(w)}</a>' for i, w in items)
    return f'<details class="toc"><summary>目录</summary><nav>{links}<a href="#" data-at="">回到最上面</a></nav></details>'


# --------------------------------------------------------------------------- the clickable sample

ROUTER = """
const back=t=>t.split('<~/script').join('<'+'/script').split('<~!--').join('<'+'!--');
const PAGES=Object.fromEntries([...document.querySelectorAll('script[data-page]')].map(s=>[s.dataset.page,back(s.textContent)]));
const CARDS=JSON.parse(document.getElementById('cards').textContent);
const stage=document.getElementById('stage'), still=matchMedia('(prefers-reduced-motion:reduce)');
let toast=0, told=0;
function put(name){
  if(stage.setHTMLUnsafe) stage.setHTMLUnsafe(PAGES[name]);
  else { stage.innerHTML=PAGES[name]; stage.querySelectorAll('template[shadowrootmode]').forEach(t=>{t.parentNode.attachShadow({mode:'open'}).append(t.content);t.remove()}) }
  document.title={home:'研究主页',card:'IDEA-103 久期趋势买保险',explore:'数据探索 久期趋势买保险',backtest:'回测 久期趋势买保险'}[name];
  scrollTo(0,0);
  stage.querySelectorAll('script').forEach(s=>{const n=document.createElement('script');n.textContent=s.textContent;s.replaceWith(n)});
  const b=stage.querySelector('rp-band'); if(b&&b.shadowRoot) b.shadowRoot.addEventListener('click',click);
}
function go(name,from){
  if(!document.startViewTransition||still.matches) return put(name);
  if(from&&from.classList.contains('big')) from.style.viewTransitionName='rp-band';
  document.startViewTransition(()=>put(name));
}
function click(e){
  const c=e.target.closest('[data-copy]');
  if(c){ (navigator.clipboard?navigator.clipboard.writeText(c.dataset.copy):Promise.reject()).catch(()=>{}); const was=c.textContent; c.textContent='已复制，去聊天里粘贴'; clearTimeout(toast); toast=setTimeout(()=>c.textContent=was,2600); return }
  const a=e.target.closest('a'); if(!a) return;
  if('at' in a.dataset){ e.preventDefault(); const t=a.dataset.at?document.getElementById(a.dataset.at):stage; a.closest('details').open=false; t.scrollIntoView({behavior:still.matches?'auto':'smooth'}); return }
  const to=a.dataset.go!==undefined?a.dataset.go:(a.getAttribute('href')||'').replace('#','');
  e.preventDefault(); if(PAGES[to]) go(to,a); else if(a.hasAttribute('href')) tell('样张只有四页，没有放这一页。');
}
function tell(text){ const p=document.getElementById('tell'); p.textContent=text; p.hidden=false; clearTimeout(told); told=setTimeout(()=>p.hidden=true,2600) }
document.addEventListener('click',click);
document.addEventListener('input',e=>{ if(!e.target.closest('.find')) return;
  const q=e.target.value.trim().toLowerCase(), box=e.target.parentNode.querySelector('.hits');
  box.innerHTML=q?CARDS.filter(c=>(c[0]+c[1]).toLowerCase().includes(q)).slice(0,6).map(c=>`<li><a href="#" data-go="${c[0]==='IDEA-103'?'card':''}">${c[0]}　${c[1]}</a></li>`).join('')||'<li><a>没有这张卡</a></li>':'' });
put(location.hash.slice(1)in PAGES?location.hash.slice(1):(window.START||'home'));
"""


def prototype(style: str = "light") -> str:
    """One HTML document that holds the four pages and moves between them on a click."""
    import plotly.offline as po

    dark = style == "dark"
    if dark:
        look.KINDS.update(look.dark_kinds())
    pages: Dict[str, str] = {
        "home": home_page(), "card": card_page(), "explore": explore_page(dark), "backtest": backtest_page(),
    }  # fmt: skip
    cards = [[i, n] for i, n, *_ in RUNS] + [[CARD, "用久期趋势给长期债券熊市买保险"], ["IDEA-063", "通胀保值债"], ["IDEA-072", "类别内的动量"], ["IDEA-068", "关联的篮子"]]  # fmt: skip
    held = "".join(f'<script type="text/plain" data-page="{k}">{raw(v, "~")}</script>' for k, v in pages.items())  # fmt: skip
    names = json.dumps(cards, ensure_ascii=False).replace("</", "<\\/")
    return (
        f'<!doctype html><html lang="zh-CN" data-look="{style}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>研究主页</title><style>{look.shell_css(style)}</style><script>{po.get_plotlyjs()}</script></head><body><div id=stage></div>"
        '<p id="tell" role="status" hidden style="position:fixed;left:50%;bottom:84px;transform:translateX(-50%);z-index:70;margin:0;padding:10px 16px;'
        'width:max-content;max-width:86vw;background:var(--ink);color:var(--paper);font-size:16px"></p>'
        f'{held}<script type="application/json" id="cards">{names}</script><script>{ROUTER}</script></body></html>'
    )


def raw(text: str, mark: str) -> str:
    """A document that waits inside a script tag as plain text, so that the check of growth charts can read it.

    Its own script ends and comments carry a mark until the browser takes it out again.
    """
    return text.replace("</script", f"<{mark}/script").replace("<!--", f"<{mark}!--")


if __name__ == "__main__":  # python samples.py <file.html> [dark]
    Path(sys.argv[1]).write_text(prototype(*sys.argv[2:3]), "utf-8")
