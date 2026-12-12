"""The charts of the one-standard proposal (G121), drawn from the saved evidence.

    PYTHONPATH=. python scripts/g121_one_standard_page.py figures            # two PNGs in docs/calibration/
    PYTHONPATH=. python scripts/g121_one_standard_page.py page --out <file>  # the interactive page (Chinese)

``scripts/g121_one_standard.py evidence`` writes the numbers first. The page holds the Plotly
library, about 4.6 MB, so it stays out of git. Its last chart re-reads the recorded base book.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import g121_one_standard as g  # noqa: E402

TRIALS = ("1", "4", "13", "30")
REBALANCE_BPS = 5.0  # charged on the month-end trades of the 60/40 in figure 5
# "|" marks where a label may break on a phone
LEVER_ZH = {
    "now": "原样：20 年，|13 次试验",
    "trials_29": "算 29 次试验",
    "trials_4": "只算 4 次试验",
    "trials_1": "只算 1 次试验",
    "history_2x": "历史加倍，或者|多一个独立的市场",
    "history_43y": "43 年历史",
    "history_43y_29": "43 年历史，|算 29 次试验",
    "forward_1y": "再加 1 年|纸上交易",
    "forward_5y": "再加 5 年|纸上交易",
    "better": "账本更好：|真实夏普 0.6",
}
COLOR = {"signal": "#257de0", "gate": "#f47230", "book": "#00b894"}
# the lines of the base-book charts: the colour says which rules judge, the dash says the evidence tier
TODAY, ONE, RULE_A = "#f2a600", "#6a4ce2", "#8a8f98"
BOOK_LINES = {
    "one_doc": ("one standard, documented", "新标准，文献档", ONE, "solid"),
    "tier": ("today, documented (DX131)", "现在的规则，文献档", TODAY, "solid"),
    "one": ("one standard, novel", "新标准，新想法", ONE, "dot"),
    "today": ("today, novel", "现在的规则，新想法", TODAY, "dot"),
    "rule_a": ("rule A", "规则 A（未生效）", RULE_A, "solid"),
}
INK, MUTED, GRID = "#191919", "#666666", "#e8e8e8"
EDGES = (-0.2, 0.05, 0.15, 0.25, 0.35, 0.45, 0.55, 0.70, 0.90, 1.4)


def load() -> Dict[str, Any]:
    return json.loads(g.OUT.with_suffix(".json").read_text())


def pooled(cells: List[Dict[str, Any]], rule: str, trials: str) -> List[List[float]]:
    """Simulated ideas of about the same skill in one dot: [own-part Sharpe, pass rate, ideas]."""
    out = []
    for lo, hi in zip(EDGES, EDGES[1:]):
        c = [x for x in cells if lo <= x["own"] < hi]
        if c:
            n = sum(x["n"] for x in c)
            out.append(
                [
                    sum(x["own"] * x["n"] for x in c) / n,
                    sum(x[rule][trials] * x["n"] for x in c) / n,
                    n,
                ]
            )
    return out


# ---------------------------------------------------------------------------
# PNG for the repo pages
# ---------------------------------------------------------------------------


def figures(ev: Dict[str, Any]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Helvetica Neue", "Arial", "DejaVu Sans"],
            "font.size": 11,
            "axes.edgecolor": GRID,
            "axes.labelcolor": MUTED,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
        }
    )
    cells = ev["operating"]["cells"]

    def style(ax: Any) -> None:
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.tick_params(length=0)

    fig, axes = plt.subplots(1, 2, figsize=(11, 5.2), sharey=True)
    for ax, rule, title in (
        (axes[0], "today", "Today: the same skill, three different chances"),
        (axes[1], "one", "Proposed: one line for all three"),
    ):
        style(ax)
        for key, name in (
            ("gate", "switch (on/off)"),
            ("signal", "signal"),
            ("book", "book"),
        ):
            p = np.array(pooled(cells[key], rule, "1"))
            p = p[p[:, 0] <= 0.95]
            ax.plot(p[:, 0], 100 * p[:, 1], color=COLOR[key], lw=2, label=name)
            ax.scatter(
                p[:, 0],
                100 * p[:, 1],
                s=64,
                color=COLOR[key],
                edgecolor="white",
                lw=1.5,
                zorder=3,
            )
        if rule == "one":
            x = np.linspace(-0.05, 0.95, 60)
            years = ev["operating"]["years"]["book"]
            ax.plot(
                x,
                [100 * g.pass_probability(v, years, 1) for v in x],
                color=INK,
                lw=1.5,
                ls=(0, (6, 4)),
                label="the one formula",
                zorder=2,
            )
        ax.set_title(title, loc="left", fontsize=12.5, color=INK, pad=12)
        ax.set_xlabel(
            "skill of the idea: yearly return per unit of risk\nthat the simple alternative does not explain"
        )
        ax.set_ylim(0, 102)
        ax.set_yticks(range(0, 101, 20), [f"{v}%" for v in range(0, 101, 20)])
        ax.axvline(0, color="#bbbbbb", lw=1)
        ax.legend(frameon=False, loc="lower right", labelcolor=INK)
    axes[0].set_ylabel("chance to pass, one trial counted")
    coin = ev["operating"]["cells"]["gate"][0]["today"]["1"]
    axes[0].annotate(
        f"a coin-flip switch\npasses {100 * ev['operating']['gate_today']['1']['coin|0.75|0.0'][0]:.0f}% to {100 * coin:.0f}%",
        (-0.035, 47),
        (-0.085, 62),
        color=INK,
        fontsize=10.5,
        arrowprops={"arrowstyle": "-", "color": MUTED, "lw": 0.8},
    )
    fig.text(
        0.01,
        0.005,
        "Simulated markets (UP-26, UP-29 and new switches), novel ideas. Each dot pools ideas of about the same skill.",
        fontsize=9.5,
        color=MUTED,
    )
    fig.tight_layout(rect=(0, 0.035, 1, 1))
    _save(fig, "skill")

    rows = [r for r in ev["base_book"]["table"] if r["trials"] == 13]
    fig, ax = plt.subplots(figsize=(9.5, 5.4))
    style(ax)
    for k, (name, _, color, dash) in BOOK_LINES.items():
        x, y = [r["true_sharpe"] for r in rows], [100 * r[k] for r in rows]
        ls = "-" if dash == "solid" else (0, (1.5, 1.5))
        ax.plot(x, y, color=color, lw=2.2, ls=ls, label=name)
        ax.scatter(x, y, s=46, color=color, edgecolor="white", lw=1.2, zorder=3)
    for line, text in (
        (20, "20%, the pre-trial line until 2026-12-13"),
        (10, "10%, the line since then"),
    ):
        ax.axhline(line, color=MUTED, lw=1.5, ls=(0, (6, 4)), zorder=1)
        ax.text(1.005, line + 1.2, text, ha="right", color=MUTED, fontsize=10)
    ax.set_ylim(0, 92)
    ax.set_yticks(range(0, 91, 10), [f"{v}%" for v in range(0, 91, 10)])
    ax.set_xlabel(
        "true Sharpe over cash of the base book (unknown; the old book measured 0.52)"
    )
    ax.set_ylabel("chance to pass, 13 trials counted")
    ax.set_title(
        "What true Sharpe does a base book need to clear the pre-trial line?",
        loc="left",
        fontsize=12.5,
        color=INK,
        pad=12,
    )
    ax.legend(frameon=False, loc="upper left", labelcolor=INK)
    fig.text(
        0.01,
        0.005,
        f"Re-read of run {ev['base_book']['recorded']['run']}: {ev['base_book']['paths']:,} block-bootstrap paths of its "
        "recorded days. The new base book is not run.",
        fontsize=9.5,
        color=MUTED,
    )
    fig.tight_layout(rect=(0, 0.035, 1, 1))
    _save(fig, "base_book")


def _save(fig: Any, name: str) -> None:
    path = g.OUT.with_name(f"{g.OUT.name}_{name}.png")
    fig.savefig(path, dpi=150, metadata={"Software": None})
    print(f"wrote {path.relative_to(g.repo_root())}")


# ---------------------------------------------------------------------------
# The interactive page
# ---------------------------------------------------------------------------

IDEA_ZH = {
    20: "美元走弱就买非美|股票和新兴市场债",
    21: "VIX 跳升之后买股票",
    22: "持有期货贴水|最深的商品",
    23: "油价下跌就买股票",
    24: "信用债和股票|谁便宜就买谁",
    25: "股市对油价反应慢",
    26: "同一个月份的|涨跌会重复",
    27: "买过去五年|跌得多的国家股市",
    46: "国债拍卖前后的|国债 ETF",
    48: "60/40 里股票那|一半按趋势开关",
}


def _pct(x: float, d: int = 0) -> str:
    return f"{100 * x:.{d}f}%"


def table(
    head: Sequence[str], rows: Iterable[Sequence[Any]], wide: bool = False
) -> str:
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return (
        f'<div class="scroll"><table{" class=wide" if wide else ""}><thead><tr>'
        + "".join(f"<th>{h}</th>" for h in head)
        + f"</tr></thead><tbody>{body}</tbody></table></div>"
    )


def _growth(r: Any) -> float:
    """Compound return a year of a daily return series."""
    return float((1 + r).prod() ** (g.TD / len(r)) - 1)


def _mix_after_costs(f: Any) -> Any:
    """The 60/40 over cash, reset at each month's end with that trade charged, as on the two-scales page."""
    per = f.index.to_period("M")
    end = (1 + f[["spy", "ief"]].add(f["cash"], axis=0)).groupby(per).prod()
    end = end * [0.6, 0.4]
    traded = (end.div(end.sum(axis=1), axis=0) - [0.6, 0.4]).abs().sum(axis=1)
    charge = np.zeros(len(f))
    charge[np.flatnonzero(~per.duplicated())[1:]] = (
        traded.to_numpy()[:-1] * REBALANCE_BPS / 1e4
    )
    total = g.mix_monthly_reset(f) + f["cash"]
    return (1 + total) * (1 - charge) - 1 - f["cash"]


def curves() -> Dict[str, Any]:
    """The recorded base book, SPY and the 60/40 on the two common scales, weekly points.

    Definitions of the two-scales page (G109/G113): the excess is the compound return of the scaled stream
    minus that of cash, and Calmar is the compound return over the worst fall."""
    f = g._book_frame(g.OLD_BOOK)
    streams = {"book": f["book"], "mix": _mix_after_costs(f), "spy": f["spy"]}
    out: Dict[str, Any] = {"vol": {}, "dd": {}, "table": []}
    week = f.index.to_period("W-FRI")
    last = ~week.duplicated(keep="last")
    out["dates"] = [str(d.date()) for d in f.index[last]]
    for key, x in streams.items():
        vol = float(x.std(ddof=1) * np.sqrt(g.TD))
        k_vol = 0.10 / vol
        lo, hi = 0.01, 20.0
        for _ in range(60):
            mid = (lo + hi) / 2
            deep = g.max_drawdown((f["cash"] + mid * x).to_numpy()) < -0.10
            lo, hi = (lo, mid) if deep else (mid, hi)
        for scale, k in (("vol", k_vol), ("dd", lo)):
            level = (1 + f["cash"] + k * x).cumprod()
            peak = level.cummax().clip(lower=1.0)
            under = (level / peak - 1).groupby(week).min()
            out[scale][key] = {
                "level": [round(float(v), 4) for v in level[last]],
                "under": [round(100 * float(v), 2) for v in under],
            }
        cash = _growth(f["cash"])
        at_vol, at_dd = (_growth(f["cash"] + k * x) for k in (k_vol, lo))
        worst = g.max_drawdown((f["cash"] + k_vol * x).to_numpy())
        out["table"].append(
            {
                "key": key,
                "sharpe": float(x.mean() / x.std(ddof=1) * np.sqrt(g.TD)),
                "vol": vol,
                "k_vol": k_vol,
                "excess_vol": at_vol - cash,
                "dd_vol": worst,
                "calmar": at_vol / abs(worst),
                "k_dd": lo,
                "excess_dd": at_dd - cash,
            }
        )
    return out


PAGE_JS = """
const D = JSON.parse(document.getElementById('data').textContent);
const INK='#191919', MUTED='#666666', GRID='#e8e8e8';
const C={signal:'#257de0',gate:'#f47230',book:'#00b894'};
const N={signal:'信号',gate:'开关',book:'账本'};
const R=D.lines;
const phone=()=>window.innerWidth<640;
const base=(h)=>({height:h,dragmode:phone()?false:'zoom',margin:{l:48,r:14,t:30,b:60},paper_bgcolor:'#fff',plot_bgcolor:'#fff',font:{family:'-apple-system,"PingFang SC","Microsoft YaHei",sans-serif',size:13,color:INK},hoverlabel:{bgcolor:'#fff',bordercolor:'#ccc',font:{color:INK}},legend:{orientation:'h',y:-0.2,x:0}});
const ax=(t,e)=>Object.assign({title:{text:t,font:{color:MUTED,size:12}},gridcolor:GRID,zeroline:false,tickfont:{color:MUTED}},e||{});
const cfg={responsive:true,displaylogo:false,displayModeBar:phone()?false:'hover',modeBarButtonsToRemove:['lasso2d','select2d','autoScale2d']};
function skill(n){
  const T=[], p=phone();
  ['today','one'].forEach((rule,i)=>{
    const a=i?{xaxis:'x2',yaxis:'y2'}:{};
    ['gate','signal','book'].forEach(k=>{const d=D.skill[rule][k][n];
      T.push(Object.assign({x:d.map(v=>v[0]),y:d.map(v=>v[1]),customdata:d.map(v=>v[2]),mode:'lines+markers',name:N[k],legendgroup:k,showlegend:!i,line:{color:C[k],width:2},marker:{size:9,color:C[k],line:{color:'#fff',width:1.5}},hovertemplate:N[k]+'<br>本事 %{x:.2f}<br>过关机会 %{y:.0%}<br>模拟了 %{customdata} 个<extra></extra>'},a));});
    if(i)T.push(Object.assign({x:D.xs,y:D.formula[n],mode:'lines',name:'事前公式',line:{color:INK,width:1.5,dash:'dash'},hovertemplate:'公式<br>本事 %{x:.2f}<br>过关机会 %{y:.0%}<extra></extra>'},a));
  });
  const L=base(p?760:470), yr={range:[0,1.02],tickformat:'.0%'}, xr={range:[-0.12,1.3]}, xt='本事：替代品解释不了的年夏普';
  L.xaxis=ax(p?'':xt,Object.assign({domain:p?[0,1]:[0,.47],anchor:'y'},xr)); L.yaxis=ax('过关机会',Object.assign({domain:p?[.57,1]:[0,1]},yr));
  L.xaxis2=ax(xt,Object.assign({domain:p?[0,1]:[.53,1],anchor:'y2'},xr)); L.yaxis2=ax(p?'过关机会':'',Object.assign({domain:p?[0,.43]:[0,1],anchor:'x2'},yr));
  const tt=(t,x,y)=>({text:t,xref:'paper',yref:'paper',x:x,y:y,xanchor:'left',yanchor:'bottom',showarrow:false,font:{size:14,color:INK}});
  L.annotations=[tt('现在：三条线',0,1.01),tt('新标准：一条线',p?0:.53,p?.44:1.01)]; if(p)L.legend.y=-0.1;
  Plotly.react('skill',T,L,cfg);
}
function book(n){
  const T=Object.keys(R).map(k=>{const d=D.book[n][k];return {x:d.map(v=>v[0]),y:d.map(v=>v[1]),mode:'lines+markers',name:R[k][0],line:{color:R[k][1],width:2.2,dash:R[k][2]},marker:{size:8,color:R[k][1],line:{color:'#fff',width:1.5}},hovertemplate:R[k][0]+'<br>真实夏普 %{x:.2f}<br>过关机会 %{y:.1%}<extra></extra>'};});
  const L=base(phone()?520:470); L.xaxis=ax('底仓的真实夏普（比现金）',{range:[.18,1.03]}); L.yaxis=ax('过关机会',{range:[0,.95],tickformat:'.0%'});
  L.shapes=[.2,.1].map(y=>({type:'line',xref:'paper',x0:0,x1:1,y0:y,y1:y,layer:'below',line:{color:MUTED,width:1.5,dash:'dash'}}));
  L.annotations=[[.2,'20% 线，以前'],[.1,'10% 线，现在']].map(a=>({text:a[1],xref:'paper',x:1,xanchor:'right',y:a[0],yanchor:'bottom',showarrow:false,font:{size:12,color:MUTED}}));
  if(phone())L.legend.y=-0.2;
  Plotly.react('book',T,L,cfg);
}
function last(){
  const d=D.last.slice().reverse(), y=d.map(v=>v.date.slice(5)+'  '+v.name.replace('|','')), T=[];
  d.forEach((v,i)=>T.push({x:[v.lo,v.hi],y:[y[i],y[i]],mode:'lines',line:{color:'#c9c9c9',width:5},hoverinfo:'skip',showlegend:false}));
  T.push({x:d.map(v=>v.p),y:y,mode:'markers+text',text:d.map(v=>Math.round(v.p*100)+'%'),textposition:'top center',textfont:{size:11,color:INK},cliponaxis:false,showlegend:false,marker:{size:12,color:d.map(v=>v.written?'#257de0':'#fff'),line:{color:'#257de0',width:2.5}},customdata:d.map(v=>[v.written?'事前写下的':'现在补算，假设 IC 0.03',v.verdict==='FAIL'?'没过':'过',v.why]),hovertemplate:'%{y}<br>过关机会 %{x:.1%}（%{customdata[0]}）<br>当时结果：%{customdata[1]}<br>运气 %{customdata[2]}<extra></extra>'});
  const L=base(560); L.margin.l=phone()?150:270; L.margin.t=40; L.xaxis=ax('事前过关机会',{range:[0,.72],tickformat:'.0%'}); L.yaxis={tickfont:{size:phone()?10:12.5,color:INK},gridcolor:'#f3f3f3',automargin:false,ticklabelposition:'outside'};
  if(phone()){L.yaxis.tickvals=y;L.yaxis.ticktext=d.map(v=>v.name.replace('|','<br>'));}
  L.shapes=[.2,.1].map(x=>({type:'line',yref:'paper',y0:0,y1:1,x0:x,x1:x,layer:'below',line:{color:MUTED,width:1.5,dash:'dash'}}));
  L.annotations=[[.2,phone()?'20%':'20% 线，以前','left'],[.1,phone()?'10%':'10% 线，现在','right']].map(a=>({text:a[1],yref:'paper',y:1.01,yanchor:'bottom',x:a[0],xanchor:a[2],showarrow:false,font:{size:12,color:MUTED}}));
  Plotly.react('last',T,L,cfg);
}
function noise(k){
  const d=D.noise.slice().reverse(), y=d.map(v=>v.name.replace('|','')), T=[];
  d.forEach((v,i)=>T.push({x:[v[k+'_worthless'],v[k]],y:[y[i],y[i]],mode:'lines',line:{color:'#d5d5d5',width:4},hoverinfo:'skip',showlegend:false}));
  T.push({x:d.map(v=>v[k+'_worthless']),y:y,mode:'markers',name:'没本事的账本',marker:{size:11,color:'#fff',line:{color:MUTED,width:2}},hovertemplate:'%{y}<br>没本事的账本 %{x:.1%}<extra></extra>'});
  T.push({x:d.map(v=>v[k]),y:y,mode:'markers+text',name:'真账本（夏普 0.5）',text:d.map(v=>Math.round(v[k]*100)+'%'),textposition:'middle right',textfont:{size:12,color:INK},cliponaxis:false,marker:{size:13,color:'#00b894',line:{color:'#fff',width:1.5}},hovertemplate:'%{y}<br>真账本 %{x:.1%}<extra></extra>'});
  const L=base(500); L.margin.l=phone()?132:250; L.xaxis=ax('过关机会',{range:[phone()?-0.035:-0.015,.62],tickformat:'.0%'}); L.yaxis={tickfont:{size:phone()?11:13,color:INK},gridcolor:'#f3f3f3'};
  if(phone()){L.yaxis.tickvals=y;L.yaxis.ticktext=d.map(v=>v.name.replace('|','<br>'));}
  Plotly.react('noise',T,L,cfg);
}
function curves(s){
  const W={book:['老底仓','#00b894',2.5],mix:['60/40',INK,2],spy:['SPY 买入持有','#8a8f98',2]}, T=[];
  Object.keys(W).forEach(k=>{const d=D.curves[s][k];
    T.push({x:D.curves.dates,y:d.level,name:W[k][0],mode:'lines',line:{color:W[k][1],width:W[k][2]},hovertemplate:W[k][0]+' %{y:.2f}<extra></extra>'});
    T.push({x:D.curves.dates,y:d.under,yaxis:'y2',name:W[k][0],showlegend:false,mode:'lines',line:{color:W[k][1],width:1.3},hovertemplate:W[k][0]+' %{y:.1f}%<extra></extra>'});});
  const L=base(phone()?600:560); L.hovermode='x unified';
  L.xaxis={anchor:'y2',gridcolor:GRID,tickfont:{color:MUTED}}; L.yaxis=ax('1 元的增长（对数刻度）',{domain:[.36,1],type:'log',dtick:'D2'}); L.yaxis2=ax('从高点回落 %',{domain:[0,.28]});
  L.legend.y=-0.1; Plotly.react('curves',T,L,cfg);
}
const B={skill:[skill,[['1','算 1 次试验'],['4','4 次'],['13','13 次'],['30','30 次']],'1'],book:[book,[['13','算 13 次试验'],['29','29 次'],['21','21 次'],['10','10 次']],'13'],noise:[noise,[['one_doc','新标准，文献档'],['tier','现在，文献档'],['one','新标准，新想法'],['today','现在，新想法']],'one_doc'],curves:[curves,[['vol','都调到 10% 波动'],['dd','都调到最大回撤 10%']],'vol']};
document.querySelectorAll('.btns').forEach(el=>{const c=B[el.dataset.chart];
  c[1].forEach(v=>{const b=document.createElement('button');b.type='button';b.textContent=v[1];b.setAttribute('aria-pressed',v[0]===c[2]);b.onclick=()=>{c[2]=v[0];el.querySelectorAll('button').forEach(q=>q.setAttribute('aria-pressed',q===b));c[0](v[0]);};el.appendChild(b);});});
const all=()=>{Object.values(B).forEach(c=>c[0](c[2]));last();}; all();
let was=phone(); window.addEventListener('resize',()=>{if(phone()!==was){was=phone();all();}});
"""
PAGE_CSS = """
:root{color-scheme:light}*{box-sizing:border-box}
body{margin:0;background:#f6f6f4;color:#191919;font:16px/1.65 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif}
main{max-width:980px;margin:0 auto;padding:20px 16px 60px}
h1{font-size:26px;line-height:1.3;margin:8px 0 4px}h2{font-size:19px;margin:0 0 8px}
.sub,.note{color:#666;font-size:13.5px}.ask{border-left:4px solid #6a4ce2;padding:2px 0 2px 12px;margin-top:14px}h3{font-size:16px;margin:16px 0 4px}section{background:#fff;border-radius:10px;padding:18px 18px 14px;margin:16px 0}
p{margin:0 0 10px}ul{margin:0;padding-left:20px}li{margin:0 0 8px}code{font-size:.92em;overflow-wrap:anywhere}
.scroll{overflow-x:auto;margin:10px 0}table{border-collapse:collapse;font-size:13.5px;line-height:1.45;width:100%}
table.wide{min-width:760px}th,td{text-align:left;vertical-align:top;padding:7px 9px;border-bottom:1px solid #e8e8e8;font-variant-numeric:tabular-nums}
th{color:#666;font-weight:600}td:first-child,th:first-child{min-width:4.6em}.plot{width:100%;min-height:440px}
.btns{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}.btns button{font:inherit;font-size:13.5px;padding:6px 12px;border:1px solid #ccc;border-radius:8px;background:#fff;color:#191919;cursor:pointer}
.btns button[aria-pressed=true]{background:#191919;color:#fff;border-color:#191919}
"""


def page(ev: Dict[str, Any], out: Path) -> None:
    from plotly.offline import get_plotlyjs

    o, b, z = ev["operating"], ev["base_book"], ev["base_book"]["noise"]
    r0, need, made = b["recorded"], b["needed"], ev["made"]
    cur = curves()
    at = {(round(r["true_sharpe"], 2), r["trials"]): r for r in b["table"]}
    half = {n: at[0.5, n] for n in g.BOOK_TRIALS}
    seen, won, now = z["measured"], z["measured"]["when_passed"], z["levers"][0]
    lever = {x["lever"]: x for x in z["levers"]}
    even = z["years_for_even_chance"]["documented"]

    def coin(rule: str, n: str = "1") -> List[float]:
        return sorted(v[0] for c, v in o[rule][n].items() if c.startswith("coin"))

    guess_now = coin("gate_today")
    guess_one = max(coin("gate_one") + coin("gate_one_shield"))

    skill = {
        rule: {k: {n: pooled(o["cells"][k], rule, n) for n in TRIALS} for k in COLOR}
        for rule in ("today", "one")
    }
    xs = [round(-0.1 + 0.02 * i, 2) for i in range(71)]
    formula = {
        n: [round(g.pass_probability(x, o["years"]["book"], int(n)), 4) for x in xs]
        for n in TRIALS
    }
    last = []
    for t in ev["trials_reread"]:
        if t["row"] in IDEA_ZH:
            p = t["written"] if t["written"] is not None else t["computed"]["0.03"]
            last.append(
                {
                    "name": IDEA_ZH[t["row"]],
                    "date": t["date"],
                    "p": p,
                    "lo": t["computed"]["0.02"] if t["written"] is None else p,
                    "hi": t["computed"]["0.05"] if t["written"] is None else p,
                    "written": t["written"] is not None,
                    "verdict": t["verdict"],
                    "reading": t["reading"],
                    "why": f"{t['claim_p']:.3f} × {t['count']} = {min(1, t['p_times_trials']):.2f}",
                }
            )
    data = {
        "skill": skill,
        "xs": xs,
        "formula": formula,
        "last": last,
        "lines": {k: v[1:] for k, v in BOOK_LINES.items()},
        "book": {
            str(n): {
                k: [
                    [round(r["true_sharpe"], 3), r[k]]
                    for r in b["table"]
                    if r["trials"] == n
                ]
                for k in BOOK_LINES
            }
            for n in g.BOOK_TRIALS
        },
        "curves": {k: cur[k] for k in ("dates", "vol", "dd")},
        "noise": [dict(x, name=LEVER_ZH[x["lever"]]) for x in z["levers"]],
    }

    gate4, shield = (
        next(t for t in ev["trials_reread"] if t["row"] == i) for i in (4, 48)
    )
    stop20 = sum(x["p"] < 0.20 for x in last)
    stop10 = sum(x["p"] < 0.10 for x in last)
    same = sum(t["verdict"] == t["reading"] for t in ev["trials_reread"])
    name = {"book": "老底仓（2026-11-04 那次回测）", "mix": "60/40", "spy": "SPY 买入持有"}
    screens = [t for t in ev["verdicts"]["trials"] if t["kind"].startswith("signal")]
    set1 = sum(t["rules"] == "screen set 1" for t in screens)
    switches = len(ev["verdicts"]["trials"]) - len(screens)

    def skill_rows() -> List[List[str]]:
        out_ = []
        for label, kind, key in (
            ("瞎猜的开关，一半时间开着", "gate", "coin|0.5|0.0"),
            ("瞎猜的开关，四分之三时间开着", "gate", "coin|0.75|0.0"),
            ("没本事的信号", "signal", "0.0"),
            ("没本事的账本", "book", "0.0"),
            ("真信号（预测力 IC 0.03）", "signal", "0.03"),
            ("真账本（预测力 IC 0.05）", "book", "0.05"),
        ):
            for rule, w in (("today", "现在"), ("one", "新标准")):
                out_.append(
                    [label, w]
                    + [_pct(o[f"{kind}_{rule}"][n][key][0], 1) for n in TRIALS]
                )
        return out_

    def reach(k: str, line: str) -> str:
        v = need[f"{k}|13|{line}"]
        return "到不了" if v is None else f"{v:.2f}"

    parts = [
        f"""<h1>一个标准：信号、开关、底仓用同一把尺</h1>
<p class="sub">提案，等你决定。G121 · {made} · 没有改任何门槛，没有跑任何正式试验</p>
<section><h2>结论</h2>
<p><b>底仓的问题，你这两天的两个决定已经解决了一大半</b>（事前线降到 10%，长度检查跟着文献档放松）。一本表现像老底仓、真实夏普 0.5 的账本，只要够得上“文献档”，现在的规则下过关机会是 {_pct(half[13]['tier'])}（算 13 次试验）或 {_pct(half[29]['tier'])}（算 29 次），都高于 10% 线。够不上文献档，就只有 {_pct(half[13]['today'])} 和 {_pct(half[29]['today'])}。所以底仓不需要自己的一套规则，它现在缺的是文献笔记（G125 在写）。</p>
<p><b>但还剩三处双标。</b>完全瞎猜的开关，只试一次就有 {_pct(guess_now[0])} 到 {_pct(guess_now[-1])} 的机会过关。真实数据也是这样：把两个已记录的趋势开关整体挪开至少一年，择时的本事就没了，它们还有 {_pct(gate4['moved_pass_today'])} 和 {_pct(shield['moved_pass_today'])} 的机会过关，而这条线本来只想放过 7%。文献档只给账本用，信号和开关没有。三类东西被问的问题不一样，门槛也不一样。</p>
<p><b>建议：所有新想法只问同样的四个问题。</b>同样的本事，过关机会就一样。瞎猜的开关最多 {_pct(guess_one)}（新想法，只试一次）。在模拟市场里算 13 次试验，没本事的账本混过去的机会和现在差不多（{_pct(o['book_one']['13']['0.0'][0], 1)} 对 {_pct(o['book_today']['13']['0.0'][0], 1)}），真有本事的翻倍（{_pct(o['book_one']['13']['0.05'][0])} 对 {_pct(o['book_today']['13']['0.05'][0])}）。</p>
<p><b>有三处会变松，要你知道：</b></p>
<ul>
<li>只算 1 次试验时，没本事的新想法账本有 {_pct(o['book_one']['1']['0.0'][0], 1)} 的机会过关，现在是 {_pct(o['book_today']['1']['0.0'][0], 1)}。</li>
<li>文献档的信号也用 20% 的运气上限。算 13 次试验时，没本事的信号有 {_pct(o['signal_one_doc']['13']['0.0'][0], 1)} 的机会过关，现在是 {_pct(o['signal_today']['13']['0.0'][0], 1)}。</li>
<li>文献档的开关如果声明“我是来少亏的”，第一次试有 {_pct(coin('gate_one_shield_doc')[-1])} 的机会靠瞎猜过关，算 13 次试验是 {_pct(coin('gate_one_shield_doc', '13')[-1])}。这比现在的 {_pct(guess_now[-1])} 低得多，但文献档要是给错了，这里的代价最大。</li>
</ul>
<p><b>它救不了老底仓。</b>老底仓在每一套规则下都过不了。</p>
<p><b>你说得对，噪音太大。</b>真实夏普 0.5 的账本，二十年量出来从 {seen['low']:.2f} 到 {seen['high']:.2f} 都正常。事前线降到 10%，只是让更多想法去试，不会让真的更容易过关。真正有用的是更长或更宽的数据，以及把账本本身做得更好（图 4）。</p>
<p class="ask"><b>要你定的一件事：</b>以后所有新想法都用这一个标准，同时撤掉规则 A？回“采用”（我的建议）或“维持现状”。你回“采用”之后我们才写配置，配置还要你再批一次。已经记录的结论一个都不改。</p>
<p>另外两件小事，我建议这样定，不同意再告诉我：</p>
"""
        + table(
            ["问题", "建议", "为什么，代价是什么"],
            [
                [
                    "底仓算几次试验？",
                    "试过的、看过的都算，只升不降。新底仓算 29 次",
                    f"这样才诚实，但有代价：文献档下要真实夏普 {need['tier|29|0.10']:.2f} 才够 10% 线，按 13 次算只要 {need['tier|13|0.10']:.2f}",
                ],
                [
                    "要不要更长的历史？",
                    "做，用你已经同意的免费数据源",
                    "新标准下，它让真账本更容易过关，又不让没本事的跟着进来。放松门槛做不到后一半",
                ],
            ],
        )
        + table(
            ["数字从哪来", "性质", "什么时候做的", "数据到"],
            [
                [
                    "图 1",
                    "模拟市场，不是真数据",
                    f"旧模拟 11-17 到 12-07，开关是 {made[5:]} 新做的",
                    "不适用",
                ],
                ["图 2", "重读已记录试验的保存结果，没有新回测", made, "2025-03 到 2025-09"],
                [
                    "图 3、图 4",
                    f"重读老底仓 {r0['run']}，把它的交易日打乱重排 {b['paths']:,} 次；图 4 再把历史加长或改试验次数",
                    f"回测 2026-11-04，重读 {made}",
                    r0["to"],
                ],
                ["图 5", "重读老底仓保存的日收益", f"回测 2026-11-04，重读 {made}", r0["to"]],
                ["新底仓", "只有设计，没有跑", "没跑", "没跑"],
            ],
        )
        + "</section>",
        """<section><h2>新标准是什么</h2>
<p>步骤对谁都一样：先写清楚为什么赚钱，再看数据（EDA），再写下过关机会（至少 10%），只跑一次，然后问四个问题。“文献档”指至少两篇互相独立的样本外研究找到过同一个机制，笔记要先放进仓库。其他都算新想法。</p>"""
        + table(
            ["问题", "过关线（大家一样）", "信号", "开关", "账本（含底仓）"],
            [
                [
                    "1 是不是运气？",
                    "p × 已试次数 ≤ 6.7%，文献档 ≤ 20%",
                    "看预测力（IC）",
                    "看开关带来的好处",
                    "看简单替代品解释不了的收益",
                ],
                [
                    "2 比我本来就能拿的多什么？",
                    "扣成本后阿尔法 t ≥ 1.645",
                    "比同一批 ETF 的等权、反波动、动量",
                    "比不装开关的同一本账",
                    "比 SPY、IEF、自己那些 ETF 的等权（60/40 包含在内）",
                ],
                ["3 成本翻倍还领先吗？", "是", "是", "是", "是"],
                [
                    "4 亏得受得了吗？",
                    "同样波动下，最大回撤不超过替代品的 1.25 倍",
                    "只展示",
                    "比不装开关的同一本账",
                    "比 60/40",
                ],
            ],
            wide=True,
        )
        + f"""<p>第 1 问的直觉：抛 13 枚硬币，总有一枚看起来很神。试得越多，门槛就要越高。</p>
<p>开关和账本可以事先声明“我是来少亏的”，而不是“我是来多赚的”。那第 1 问看最差的月份，对照组放在同样的平均仓位；第 2 问只要求没有明显把收益让掉。</p>
<p>PSR、DSR、长度检查、夏普 0.3、2022 年前后对比这些照样写在报告里，但不再决定过不过。原因：在 {o['n']['book']:,} 次模拟评审里（只算 1 次试验），除了 2022 年前后对比，它们没有单独挡下过任何一本账；而 2022 年前后对比挡掉真账本和挡掉没本事的账本一样多。试验次数多的时候 DSR 会起作用，这个活由第 1 问接手。</p></section>""",
        """<section><h2>图 1　同样的本事，过关机会差多少</h2>
<p>横轴是这个想法真正的本事：扣掉“简单替代品”之后，每承担一份风险一年能多赚多少。纵轴是过关机会。看左图三条线离得多远，再看右图它们是不是合成一条。</p>
<div class="btns" data-chart="skill"></div><div id="skill" class="plot tall"></div>
<p class="note">都按新想法算。每个点把本事差不多的模拟想法合在一起。虚线是事前估计过关机会的公式。</p>"""
        + table(["想法", "标准"] + [f"算 {n} 次试验" for n in TRIALS], skill_rows())
        + f"""<p>为什么瞎猜的开关能过：现在比的是最差的那些月份，并且把两本账调到同样的波动。开关一半时间空仓，平均仓位低，最差的月份自然亏得少，这不是本事。把对照组也放到同样的平均仓位，这个好处就消失了：挪开的那两个真实开关，过关机会降到 {_pct(gate4['moved_pass_same_exposure'])} 和 {_pct(shield['moved_pass_same_exposure'])}（各挪 400 次，误差约 3 个百分点）。</p></section>""",
        f"""<section><h2>图 2　最近十次试验：20% 线和 10% 线各会挡下几个</h2>
<p>20% 线（12 月 13 日以前）会挡下 {stop20} 个，10% 线（12 月 13 日起，只管新想法）挡下 {stop10} 个。十个最后都没过，所以在这十次里，20% 线能省下 {stop20} 次试验，没有错过任何东西。</p>
<div id="last" class="plot"></div>
<p class="note">实心点是事前写下的概率，空心点是现在按 IC 0.03 补算的。灰线是假设 IC 从 0.02 到 0.05 时概率的范围：这个数很依赖你假设它有多强。</p>"""
        + table(
            [
                "日期",
                "想法",
                "事前过关机会",
                "20% 线",
                "10% 线",
                "当时结果",
                "新标准会怎么说",
                "运气：p × 试验次数（新想法要 ≤ 0.067）",
            ],
            [
                [
                    x["date"][5:],
                    x["name"].replace("|", ""),
                    _pct(x["p"]) + ("（写下的）" if x["written"] else "（补算）"),
                    "跑" if x["p"] >= 0.2 else "<b>挡下</b>",
                    "跑" if x["p"] >= 0.1 else "<b>挡下</b>",
                    "没过" if x["verdict"] == "FAIL" else "过",
                    "没过" if x["reading"] == "FAIL" else "过",
                    x["why"],
                ]
                for x in last
            ],
            wide=True,
        )
        + f"""<p>把全部 {len(ev['trials_reread'])} 次有结论的试验都这样重读，{same} 次和当时的结论一样。不一样的是久期利差信号：当时过了，新标准下差一点（阿尔法 t 1.55，要 1.645）。它在 12 月 1 日起生效的规则下也一样过不了。已记录的结论不改。</p>
<p>要说清楚的一点：60/40 的趋势开关（最后一行）按它申报的 4 次试验算，运气这一问能过（{shield['claim_p']:.3f} × {shield['declared']} = {shield['claim_p'] * shield['declared']:.3f}）；按“计数只升不降”的 {shield['count']} 次算就过不了。要是当初申报成文献档，上限是 0.20，它也能过。它当时申报的是新想法，没过的也不重跑。</p></section>""",
        """<section><h2>图 3　底仓要有多高的真实夏普才过线</h2>
<p>真实夏普没人知道；老底仓在历史上量出来是 0.52。颜色是哪套规则，实线是文献档，点线是新想法。看每条线在哪里穿过 20% 和 10%。</p>
<div class="btns" data-chart="book"></div><div id="book" class="plot"></div>
<p class="note">一本表现像老底仓的账本：21 天一段，打乱重排它的历史，再把平均收益调到横轴的夏普。所有检查都算进去。下面第一张表按 13 次试验算。</p>"""
        + table(
            ["规则", "真实夏普 0.4", "0.5", "0.6", "0.7", "过 20% 线要", "过 10% 线要"],
            [
                [v[1]]
                + [_pct(at[s, 13][k], 1) for s in (0.4, 0.5, 0.6, 0.7)]
                + [reach(k, line) for line in ("0.20", "0.10")]
                for k, v in BOOK_LINES.items()
            ],
            wide=True,
        )
        + "<p>真实夏普 0.5 时，试验次数怎么影响过关机会：</p>"
        + table(
            ["算几次试验", "现在，新想法", "现在，文献档", "新标准，新想法", "新标准，文献档"],
            [
                [w] + [_pct(half[n][k], 1) for k in ("today", "tier", "one", "one_doc")]
                for n, w in (
                    (10, "10 次（老底仓自己申报的）"),
                    (13, "13 次（新底仓草稿写的）"),
                    (21, "21 次（配置里写的算法）"),
                    (29, "29 次（加上 G120 看过的 16 个变体）"),
                )
            ],
        )
        + f"""<ul>
<li><b>是不是文献档，比算几次更重要。</b>真实夏普 0.5 时，文献档在每一种次数下都过 10% 线；新想法在现在的规则下都过不了。</li>
<li><b>对底仓来说，新标准和现在的规则差不多</b>（文献档，{_pct(half[13]['one_doc'])} 对 {_pct(half[13]['tier'])}）。用一个标准的理由是开关、信号和怎么计数，不是底仓。</li>
<li>主管给你看的 30.8% 和这里的 {_pct(half[13]['tier'], 1)} 是同一本账。30.8% 只算三项运气检查，这里把阿尔法、成本、回撤和 2022 年前后对比也算进去了。</li>
<li>规则 A 有一条要求：60/40 最差的那些月份里，底仓平均不能亏。老底仓在那些月份平均每月亏 {abs(100 * r0['rule_a']['worst_months']):.2f}%（扣掉现金利息）。这是它的脾气，夏普再高也改不了，所以像它的账本几乎过不了规则 A。</li>
</ul></section>""",
        f"""<section><h2>图 4　噪音大的时候，什么管用</h2>
<p>同一本账本（真实夏普 {z['true_sharpe']}，算 13 次试验），每次只改一样东西。实心点是它的过关机会，空心点是一本什么都不多赚的账本。看实心点往右走多远，同时空心点有没有跟着走。</p>
<div class="btns" data-chart="noise"></div><div id="noise" class="plot"></div>
<p class="note">空心点往右走，说明门槛变松了，运气也更容易进来。</p>"""
        + table(
            ["改什么", "交易日", "试验次数", "新标准，文献档：真的", "没本事的", "现在，文献档：真的", "没本事的"],
            [
                [x_name, f"{x['sessions']:,}", x["trials"]]
                + [
                    _pct(x[k], 1)
                    for k in ("one_doc", "one_doc_worthless", "tier", "tier_worthless")
                ]
                for x_name, x in (
                    (LEVER_ZH[x["lever"]].replace("|", ""), x) for x in z["levers"]
                )
            ],
            wide=True,
        )
        + f"""<ul>
<li><b>数据加倍最划算：</b>真账本从 {_pct(now['one_doc'])} 到 {_pct(lever['history_2x']['one_doc'])}，没本事的还是 1% 左右。现在的规则下，没本事的也会跟着从 {_pct(now['tier_worthless'], 1)} 升到 {_pct(lever['history_2x']['tier_worthless'], 1)}，因为 DSR 把单纯持有市场赚的钱也算成本事。</li>
<li><b>把账本做得更好也很管用：</b>多一个独立的收益来源，真实夏普从 0.5 到 0.6，机会从 {_pct(now['one_doc'])} 到 {_pct(lever['better']['one_doc'])}。</li>
<li><b>少算试验次数是在放松门槛，</b>真的和没本事的一起往右走。只有真的少试了才可以少算。</li>
<li>想要五成把握，文献档下这样一本账本要 {even['13']:.0f} 年数据（算 13 次试验），算 29 次要 {even['29']:.0f} 年。</li>
</ul>
<h3>噪音在每一步做了什么</h3>"""
        + table(
            ["步骤", "噪音在这里做什么", "这本账本的数字"],
            [
                [
                    "EDA 预看",
                    "真的效应，在训练期里常常看不出来",
                    f"{z['look_years']:.0f} 年训练期，{_pct(z['look'])} 的机会看得出",
                ],
                [
                    "事前线",
                    "它读的是“跑了能过的机会”；噪音让真账本的这个数也很低",
                    f"现在的规则：文献档 {_pct(now['tier'])}，新想法 {_pct(now['today'])}",
                ],
                [
                    "只跑一次",
                    "量出来的夏普 = 真实夏普 ± 运气",
                    f"20 次里 19 次落在 {seen['low']:.2f} 到 {seen['high']:.2f}",
                ],
                [
                    "过关检查",
                    "门槛高，真的进不来；门槛低，运气混进来",
                    f"新标准，文献档：真的 {_pct(now['one_doc'], 1)}，没本事的 {_pct(now['one_doc_worthless'], 1)}",
                ],
                [
                    "过关之后",
                    "能过的都是运气好的那几次，数字会虚高",
                    f"过关时平均量到 {won['one_doc']:.2f}，真实只有 {z['true_sharpe']}",
                ],
            ],
        )
        + """<h3>纸上交易能帮多少</h3>
<p>新数据没有被挑选过，所以最干净，但是很慢。</p>"""
        + table(
            ["单看纸上交易", "真账本（夏普 0.5）过关", "真账本到头来是亏的", "没收益的账本到头来是赚的"],
            [
                [
                    f"{x['years']} 年",
                    _pct(x["real_passes"]),
                    _pct(x["real_loses"]),
                    _pct(x["worthless_gains"]),
                ]
                for x in z["forward_alone"]
            ],
        )
        + """</section>""",
        f"""<section><h2>图 5　被判的是什么：老底仓的收益曲线</h2>
<p>老底仓持有 18 只 ETF，分五类（股票、国债、抗通胀债、信用债、商品）。每只的权重 = 让五类风险相等的权重 × 趋势系数（0 到 1）× 杠杆（目标波动 10%，总仓位不超过 1.5 倍）；被趋势系数减掉的部分放现金。直觉是：五类资产各有各的坏日子，所以不押一类；趋势负责在长跌里减仓。</p>
<div class="btns" data-chart="curves"></div><div id="curves" class="plot tall"></div>
<p class="note">纵轴：1 元的增长，对数刻度；下图是从高点回落多少。每周一个点，回落取当周最深。老底仓已扣佣金（IBKR 阶梯价）和每笔 5 个基点滑点，每月调仓，次日开盘成交，只用前一天收盘以前的数据。60/40 是 SPY 60%、IEF 40%，月末调回，调仓按 {REBALANCE_BPS:g} 个基点扣费。SPY 买入后一直持有，没有费用。</p>"""
        + table(
            [
                "",
                "夏普",
                "原本的波动",
                "都调到 10% 波动：年超额",
                "最大回撤",
                "Calmar（年收益 ÷ 最大回撤）",
                "倍数",
                "都调到最大回撤 10%：年超额",
                "倍数",
            ],
            [
                [
                    name[x["key"]],
                    f"{x['sharpe']:.2f}",
                    _pct(x["vol"], 1),
                    _pct(x["excess_vol"], 1),
                    _pct(x["dd_vol"], 1),
                    f"{x['calmar']:.2f}",
                    f"{x['k_vol']:.2f}",
                    _pct(x["excess_dd"], 1),
                    f"{x['k_dd']:.2f}",
                ]
                for x in cur["table"]
            ],
            wide=True,
        )
        + """<p>年超额是复利年收益减去现金的复利年收益，和“两个口径”那一页（G113）算法相同。老底仓调到 10% 波动要放大 4 倍，总仓位平均约 1.9 倍、最高约 4.3 倍本金，做不到；这里只用来比较。</p></section>""",
        """<section><h2>现在的规则：各问什么，从什么时候起</h2>
<p>从配置、代码和版本历史里读出来的，不是凭记忆。</p>"""
        + table(
            ["步骤", "信号", "开关", "账本"],
            [
                ["先看数据再写规格（11-30 起）", "要", "要", "不要求"],
                [
                    "事前写下过关机会（12-01 起；12-13 起至少 10%）",
                    "要",
                    "要",
                    "要（12-12 起），但工具还写不了",
                ],
                [
                    "是不是运气（10-01 起）",
                    "调整后 p ≤ 6.7%",
                    "调整后 p ≤ 6.7%",
                    "DSR ≥ 0.95，文献档 0.80；长度检查以前一律 95%，DX131 起跟着档位走",
                ],
                [
                    "比替代品多什么",
                    "时间序列信号：阿尔法 t ≥ 1.645；横截面信号：IC 要比每个替代品高",
                    "不问",
                    "阿尔法 t ≥ 1.96，替代品里没有国债",
                ],
                ["成本翻倍", "只展示", "不问", "夏普要大于 0"],
                ["亏损", "不问", "不问", "最大回撤 30%；纯多头的账本可以和基准比"],
            ],
            wide=True,
        )
        + f"""<p><b>已有的结论是按哪套判的：</b>{len(screens)} 次信号筛选里 {set1} 次用第 1 套规则，{len(screens) - set1} 次用第 3 套（国债拍卖）。{switches} 次开关测试没有规则集。{len(ev['verdicts']['books'])} 次账本评审全部用第 1 套。第 2 套到现在没有判过任何东西。逐行的表在仓库的 <code>docs/calibration/G121_one_standard.md</code>。</p>
<h3>同样的东西判得不一样，同一个数字意思不一样</h3>
<ul>
<li><b>20%</b> 以前有三个意思：记分指标、预检时的提醒、能不能上场的条件。12 月 13 日起统一成一条 10% 线。</li>
<li><b>10%</b> 现在有五个意思：目标波动、减仓线、你的回撤线、报告的刻度、评审第 2 套里允许多亏的余量。</li>
<li><b>试验次数会变小。</b>宏观择时那一族先后按 12、12、16、12、8、24 次算；60/40 那一族先 12 后 4。配置里写了怎么数，但没有代码在读它。</li>
<li><b>同一本底仓有四种数法：</b>10、13、21、29。</li>
<li><b>“数据预看”反而会降低门槛。</b>国债拍卖那个信号，记录的调整后 p 是 0.035；如果把六次预看都当普通试验算，是 0.212。当时它因为别的检查没过，结论不受影响。</li>
</ul></section>""",
        f"""<section><h2>观察（看到了，没有检验）</h2><ul>
<li>两个趋势开关在最差的月份里确实择时择对了：把开关的时间路径整体挪开，原来的路径比 {_pct(gate4['rank_same_exposure'], 1)} 和 {_pct(shield['rank_same_exposure'], 1)} 的挪动版本好（各挪 400 次）。但它们不多赚钱，只是少亏。</li>
<li>老底仓的好坏取决于拿什么比。只和 SPY、等权比，它过运气这一关（{r0['p_saved_times']['10']:.3f}）；加上 IEF 就不过（{r0['p_times']['10']:.2f}）。它的长处里有不少就是持有国债。</li>
<li>DSR 用的“N 次里最好的一次”公式比精确值高，等于多要 0.05 的夏普。</li>
</ul>
<p class="note">要记住的限制：这个标准是我看过所有已记录的结果之后写的；过关机会来自模拟市场，真实市场的尾部更厚；新底仓不一定像老底仓。</p></section>""",
    ]
    doc = (
        '<!DOCTYPE html><html lang="zh"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{html.escape('一个标准：信号、开关、底仓用同一把尺（G121 提案）')}</title><style>{PAGE_CSS}</style>"
        f"<script>{get_plotlyjs()}</script></head><body><main>{''.join(parts)}</main>"
        f'<script type="application/json" id="data">{json.dumps(data, ensure_ascii=False)}</script>'
        f"<script>{PAGE_JS}</script></body></html>"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc)
    print(f"wrote the page, {out.stat().st_size / 1e6:.1f} MB")


def main(argv: Optional[Sequence[str]] = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("figures", help="the two PNGs")
    p = sub.add_parser("page", help="the interactive page")
    p.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    if args.cmd == "figures":
        figures(load())
    else:
        page(load(), args.out)


if __name__ == "__main__":
    main()
