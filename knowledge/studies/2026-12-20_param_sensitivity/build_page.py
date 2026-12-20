# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G183).
"""The owner's page. Reads the saved files under results/ only.

Run: PYTHONPATH=.:knowledge/studies/2026-12-20_simulation_calibration python <this folder>/build_page.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from page_parts import BLUE, CSS, INK, MUTED, ORANGE, lead_box, notation, pc, plot, tbl

from knowledge.shared.book_chart import BookSpec, book_chart, books_table, plotly_script

HERE = Path(__file__).resolve().parent
PAGE = HERE / "parameter_sensitivity.html"
TEAL, RED = "#2a9d8f", "#c8102e"
RP = json.loads((HERE / "results/rp_trend_book_v1.json").read_text())
SEC = json.loads((HERE / "results/sector_rotation_v1.json").read_text())
EP = json.loads((HERE / "results/sector_episodes.json").read_text())
PARTS = (("whole", "整段"), ("first half", "前半段"), ("second half", "后半段"))
NAMES = {
    "trend": "趋势看多少天（9 个一起）",
    "vol_window": "算波动看几天（63）",
    "cov_window": "算相关性看几天（252）",
    "gate.cap": "趋势多强才拿满（2）",
    "gate.signals.0.params.vol_span": "趋势信号里的波动天数（36）",
    "max_weight": "单只上限（25%）",
    "vol_target": "目标波动（10%）",
    "gross_max": "总仓位上限（1.5 倍）",
    "drawdown_rules.recover_above": "回撤规则：回到多少才恢复（−5%）",
    "drawdown_rules.flat_days": "回撤规则：空仓几天（21）",
    "drawdown_rules.probation_days": "回撤规则：观察几天（21）",
    "mom_lookback": "动量看多少天（126）",
    "mom_skip": "跳过最近几天（21）",
    "rs_lookback": "短期强弱看几天（63）",
    "macro_window": "宏观变化看几天（63）",
    "tilt_scale": "偏离平均多远（0.6）",
}


def daily(name: str) -> pd.DataFrame:
    return pd.read_csv(HERE / f"results/{name}_daily.csv.gz", index_col=0, parse_dates=True)  # fmt: skip


def drawdowns(f: pd.DataFrame) -> dict:
    g = (1 + f.drop(columns="cash").add(f["cash"], axis=0)).cumprod()
    return (g / g.cummax() - 1).min().to_dict()


def name(d: dict, k: str) -> str:
    return "单个行业上限（20%）" if d is SEC and k == "max_weight" else NAMES[k]


def order(d: dict) -> list:
    """The numbers that move the book most, first."""
    return sorted(
        d["knobs"],
        key=lambda k: max(abs(v["difference"]) for v in d["knobs"][k]["whole"]["moved"].values()),
        reverse=True,
    )  # fmt: skip


def dots(ident: str, d: dict, top: float, title: str, note: str) -> str:
    """Three panels on one scale: the whole window and its halves. A row per number, a mark per setting."""
    keys = order(d)[::-1]
    rows, data, layout = (
        [name(d, k) for k in keys],
        [],
        {"annotations": [], "shapes": []},
    )
    marks = (
        ("0.5", "减半", "triangle-left", ORANGE, 12),
        ("0.8", "×0.8", "circle", "#b5b5b5", 8),
        ("1.2", "×1.2", "circle", "#7a7a7a", 8),
        ("2", "加倍", "triangle-right", TEAL, 12),
    )
    for i, (part, cn) in enumerate(PARTS):
        ax = "" if i == 0 else str(i + 1)
        chosen, flat = d["chosen"][part], d["basket"][part]
        for scale, label, symbol, color, size in marks:
            cells = [d["knobs"][k][part]["moved"][scale] for k in keys]
            data.append({"type": "scatter", "mode": "markers", "y": rows, "x": [c["sharpe"] for c in cells],
                         "xaxis": f"x{ax}", "yaxis": "y", "name": label, "legendgroup": label, "showlegend": i == 0,
                         "marker": {"symbol": symbol, "color": color, "size": size, "line": {"color": "#fff", "width": 1}},
                         "customdata": [[c["kept"] * 100, c["rho"]] for c in cells],
                         "hovertemplate": f"%{{y}}<br>{label}，{cn}：夏普 %{{x:.2f}}<br>剩 %{{customdata[0]:.0f}}%，和原来的相关性 %{{customdata[1]:.3f}}<extra></extra>"})  # fmt: skip
        lines = ((chosen, "原来的设定", BLUE, "solid"), (flat, "不带策略，平均拿", INK, "dot"), (chosen / 2, "红灯线：一半", RED, "dash"))  # fmt: skip
        for x, label, color, dash in lines:
            layout["shapes"].append({"type": "line", "xref": f"x{ax}", "yref": "paper", "x0": x, "x1": x, "y0": 0, "y1": 1,
                                     "line": {"color": color, "width": 1.6, "dash": dash}, "layer": "below"})  # fmt: skip
            if i == 0:
                data.append({"type": "scatter", "mode": "lines", "x": [None], "y": [rows[0]], "name": label,
                             "line": {"color": color, "width": 2, "dash": dash}})  # fmt: skip
        lo = i * 0.34
        layout[f"xaxis{ax}"] = {"domain": [lo, lo + 0.32], "range": [0, top], "gridcolor": "#eee", "zeroline": False,
                                "title": {"text": f"夏普，{cn}"}}  # fmt: skip
    layout["yaxis"] = {"automargin": True, "categoryorder": "array", "categoryarray": rows}  # fmt: skip
    layout["margin"] = {"l": 10, "r": 14, "t": 10, "b": 50}
    layout["legend"] = {"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0}
    html = plot(ident, data, layout, 170 + 34 * len(rows), title, note)
    bare = f"<div id='{ident}' class='chart'></div>"
    assert (
        bare in html
    )  # three panels need width: on a phone the chart scrolls sideways
    return html.replace(
        bare,
        f"<div class='wide'><div id='{ident}' class='chart' style='min-width:860px'></div></div>",
    )


def table(d: dict, dd: dict, label: str, note: str) -> str:
    rows = []
    same = {s.split(" = ")[0] for v in d["same_book"].values() for s in v if s.endswith("= x1")}  # fmt: skip
    for k in order(d):
        t = d["knobs"][k]
        w = t["whole"]["moved"]
        cell = [f"{w[s]['sharpe']:.2f}" + ("＊" if f"{k} x{s}" in same else "") for s in ("0.5", "0.8", "1.2", "2")]  # fmt: skip
        kept = [f"{100 * t[p]['worst_kept']:.0f}%" for p, _ in PARTS]
        deep = [pc(dd[f"{k} x{s}"]).replace("-", "−") for s in ("0.5", "2")]
        rows.append([name(d, k), *cell, f"<b>{kept[0]}</b>", kept[1], kept[2], f"{min(v['rho'] for v in w.values()):.3f}", " / ".join(deep)])  # fmt: skip
    head = ["动哪个数（原来是多少）", "减半", "×0.8", "×1.2", "加倍", "最差的还剩：整段", "前半段", "后半段", "相关性最低", "最深回撤：减半 / 加倍"]  # fmt: skip
    return tbl(head, rows, label, note)


def forward(d: dict, label: str) -> str:
    rows = []
    for f in d["choose_then_score"]:
        a, b = f["winner_in_out"], f["chosen_in_out"]
        who = f["winner"].rsplit(" x", 1)
        win = f"{name(d, who[0]).split('（')[0]} ×{who[1]}"
        rows.append([f"到 {f['choose_on'][1][:4]} 年底", f"{f['score_on'][0][:4]} 到 {f['score_on'][1][:4]}", win,
                     f"{a[0]:.2f} → <b>{a[1]:.2f}</b>", f"{b[0]:.2f} → <b>{b[1]:.2f}</b>", f"{a[1] - b[1]:+.2f}",
                     f"{f['winner_place_out']} / {d['different_settings']}"])  # fmt: skip
    head = ["用哪几年挑", "用哪几年考", "挑出来的第一名", "第一名：挑的年份 → 考的年份", "原来的：挑的年份 → 考的年份", "考的年份里差多少", "第一名后来排第几"]  # fmt: skip
    return tbl(head, [[str(c).replace("-", "−") if i != 1 else c for i, c in enumerate(r)] for r in rows], label)  # fmt: skip


STORY = {
    "2020": (
        "图 4　2020 年 2 月到 3 月：所有行业一起掉",
        "跌得最狠的是能源（−45%），但这本账只拿了 4.7%，所以亏最多的是拿得多的金融和科技。动量已经把能源减掉了，这一步是对的；可是剩下的钱还是全在股票里。"
        "整本账亏 {book}，平均拿亏 {basket}。24 种参数在同样的日子里亏 {lo} 到 {hi}：<b>调哪个参数都躲不开</b>。",
    ),
    "2018": (
        "图 5　2018 年 9 月到 12 月：慢慢跌了三个月，调了三次仓",
        "三次月底调仓，每次买卖加起来占整本账的两到三成。进场时拿得最多的是能源（14%），那是当时分数最高的；它这一段跌了 22%。到年底才换成医疗、必需消费和公用事业。"
        "整本账亏 {book}，平均拿亏 {basket}，24 种参数 {lo} 到 {hi}。",
    ),
    "2015": (
        "图 6　2015 年 8 月：两个星期跌 11%，比平均拿亏得多",
        "这是 2015 年那次回撤（5 月到 8 月，−13.1%）里最陡的一段。跌之前拿得最多的是金融（16%）、医疗（15%）和可选消费（14%），都是当时分数高的；公用事业只拿 2%。"
        "偏偏这几个跌得不比别人少，于是整本账亏 {book}，平均拿只亏 {basket}。24 种参数 {lo} 到 {hi}。",
    ),
}


def episode(key: str) -> str:
    e, (caption, text) = EP["episodes"][key], STORY[key]
    loss = e["loss"]
    say = text.format(book=pc(-loss["book"]), basket=pc(-loss["basket"]), lo=pc(-loss["range"][1]), hi=pc(-loss["range"][0]))  # fmt: skip
    js = json.dumps([e["prices"], e["loss_chart"]], ensure_ascii=False)
    return (
        f"<p class='cap'>{caption}</p><div class='two'><div><p class='note'>行业轮动、标普 500 和 60/40，第一天 = 100</p><div id='p{key}' class='chart'></div></div>"
        f"<div><p class='note'>谁亏的钱：亏最多的三个行业，和整本账（%）</p><div id='l{key}' class='chart'></div></div></div>"
        f"<script>(function(){{var f={js};['p{key}','l{key}'].forEach(function(id,i){{Plotly.newPlot(id,f[i].data,f[i].layout,{{displayModeBar:false,responsive:true,showSendToCloud:false}})}})}})()</script>"
        f"<p class='note'>{e['window'][0]} 到 {e['window'][1]}，每个交易日一个点；周末和假日留空，线断开。红底是从最高到最低。完整的五组图（价格、持仓、亏损、宏观、流动性）：<a href='{e['page']}'>{e['page'].split('/')[1]}</a></p>"
        f"<p><b>怎么读：</b>{say}</p>"
    )


def main() -> None:
    fr, fs = daily("rp_trend_book_v1"), daily("sector_rotation_v1")
    dr, ds = drawdowns(fr), drawdowns(fs)
    r, s = RP["chosen"]["whole"], SEC["chosen"]["whole"]
    own_r, own_s = (d["own_part"]["whole"] for d in (RP, SEC))
    years_r, years_s = (d["window"][2] / 252 for d in (RP, SEC))
    se_r, se_s = (1 / y**0.5 for y in (years_r, years_s))
    half = RP["knobs"]["trend"]["whole"]["moved"]["0.5"]
    cap = RP["knobs"]["gate.cap"]["whole"]["moved"]
    own_worst = {k: min(v["own_part"] for t in d["knobs"].values() for v in t["whole"]["moved"].values()) for k, d in (("r", RP), ("s", SEC))}  # fmt: skip
    gains = [f["winner_in_out"][1] - f["chosen_in_out"][1] for f in RP["choose_then_score"]]  # fmt: skip
    lo, hi = (f([v["sharpe"] for t in RP["knobs"].values() for v in t["whole"]["moved"].values()]) for f in (min, max))  # fmt: skip
    slo, shi = (f([v["sharpe"] for t in SEC["knobs"].values() for v in t["whole"]["moved"].values()]) for f in (min, max))  # fmt: skip

    held = pd.read_csv(HERE / "results/sector_holdings.csv.gz", index_col=0, parse_dates=True).reindex(fs.index).ffill()  # fmt: skip
    marks = pd.read_csv(HERE / "results/sector_benchmarks.csv.gz", index_col=0, parse_dates=True)  # fmt: skip
    curve = fs[["x1", "basket"]].add(fs["cash"], axis=0).join(marks)
    grow = ((1 + curve).prod() ** (252 / len(curve)) - 1).to_dict()
    specs = {
        "x1": BookSpec("M-080 行业轮动", "涨得好的行业多拿，每月调", BLUE, main=True, holds="11 个行业 ETF，永远满仓", differs="主账"),
        "basket": BookSpec("M-140 11 个行业平均拿", "每个行业一样多，每月调回", ORANGE, holds="同上", differs="不带任何策略；成本算法一样"),
        "SPY": BookSpec("M-002 SPY 买入持有", "只拿标普 500，不调仓", "#7a7a7a", dash="dot", holds="SPY", differs="不扣成本"),
        "6040": BookSpec("M-001 60/40 股债", "SPY 60%、IEF 40%，每月底调回", "#b5b5b5", dash="dash", holds="SPY、IEF", differs="不扣成本"),
    }  # fmt: skip
    chart = book_chart(
        curve, specs, cash=fs["cash"], holdings=held, holdings_book="x1", holdings_view="ticker",
        marks=[(SEC["halves_split"], "后半段 →")], fig_label="图 3", table_label="表 5", element_id="sector",
        caption="行业轮动和“平均拿”一起涨、一起跌。两本都扣了同样算法的成本",
    )  # fmt: skip

    rules = tbl(
        ["", "第一本：旧底仓（M-010）", "第二本：行业轮动（M-080）"],
        [
            ["拿什么", "18 只 ETF，分五袋：股票、国债、通胀挂钩债、公司债和新兴市场债、商品；多出来的放短债", "11 个美国行业 ETF，永远满仓，每月调"],
            ["怎么定仓位", "五袋的风险一样大，再乘上“趋势门”：趋势向下的那只减到 0", "涨得好的行业多拿一点，跌的少拿一点"],
            ["为什么可能赚", "五种资产各有各的坏年份，凑在一起稳；趋势门想躲开长熊市", "行业的好消息传得慢，涨过的还会涨一阵"],
            ["什么时候亏", "什么都一起跌，或者利率突然跳", "大盘跌的时候躲不掉；跌完反弹时，输家先涨"],
            ["原来的结论", "不过关（KILL），只是被强行登记", "不过关：回撤太深；当时也不许交易"],
        ],
        "表 1　两本账各是什么",
    )  # fmt: skip
    f_gate = "<div class='f'>旧底仓：w = w<sub>等风险</sub> × min(max(z, 0), c) ÷ c</div>" + notation(
        [
            ["w<sub>等风险</sub>", "等风险仓位", "还没看趋势时该拿多少：波动大的少拿，五袋风险一样", "占本金 %", "不是常数，每月重算"],
            ["z", "z", "趋势有多强：两种趋势信号的平均，正的是往上", "标准差的倍数", "SPY 在 2020-12-31：1.88"],
            ["c", "c", "趋势多强才拿满，表 2 里动的就是它", "标准差的倍数", "2"],
            ["min、max", "取小、取大", "趋势向下（z 小于 0）就是 0，强过 c 也只拿满", "—", "2020-12-31：SPY 拿 1.88÷2 = 94%，长期国债 TLT 拿 0%"],
        ]
    )  # fmt: skip
    f_sector = "<div class='f'>行业轮动：a = 0.5·z(动量) + 0.3·宏观 + 0.2·z(短期强弱)，　w = (1÷n) × (1 + k·a)，压在 0 到 20% 之间，再凑成 100%</div>" + notation(
        [
            ["a", "a", "这个行业的总分，0 是平均", "分", "金融 XLF 在 2020-12-31：0.96；地产 XLRE：−1.18"],
            ["z(·)", "z 分数", "和其他行业比，高出几个标准差", "标准差的倍数", "XLF 的动量 23.9%，z = 0.85"],
            ["动量", "动量", "往前 126 天到往前 21 天的涨幅，跳过最近一个月", "%", "XLF：23.9%"],
            ["宏观", "宏观", "收益率曲线变陡、通胀加快时，事先写定谁加分谁减分；最多 +1，最少 −1", "分", "XLF +1，XLRE −1"],
            ["短期强弱", "短期强弱", "最近 63 天的涨幅", "%", "XLF：22.9%"],
            ["n", "n", "有几个行业可选", "个", "11"],
            ["k", "k", "分数让仓位偏离平均多远", "—", "0.6"],
            ["w", "w", "最后拿多少", "占本金 %", "XLF 14.5%，XLRE 2.7%；平均是 9.1%"],
        ]
    )  # fmt: skip
    f_read = "<div class='f'>剩下多少 = S<sub>动过</sub> ÷ S<sub>原来</sub>，　误差 SE = √( 2(1 − ρ) ÷ T )</div>" + notation(
        [
            ["S<sub>原来</sub>、S<sub>动过</sub>", "夏普", "每年赚的（扣掉存短债的利息）除以每年的波动", "没有单位", f"旧底仓 {r:.2f}；趋势天数减半后 {half['sharpe']:.2f}"],
            ["剩下多少", "剩下多少", "动过以后还保住几成。低于 50% 或者变成负的，就亮红灯", "%", f"{half['sharpe']:.2f} ÷ {r:.2f} = {100 * half['kept']:.0f}%"],
            ["ρ", "柔", "两本账每天收益有多像", "−1 到 1", f"{half['rho']:.3f}"],
            ["T", "T", "多少年的数据", "年", f"{years_r:.1f}"],
            ["SE", "标准误", "就算两组一样好，光靠运气也会差这么多", "夏普", f"{half['se']:.2f}；实际差 {abs(half['difference']):.2f}，是 {abs(half['difference'] / half['se']):.1f} 倍"],
        ]
    )  # fmt: skip
    f_own = "<div class='f'>自己的本事 = (r − β·m) 的夏普</div>" + notation(
        [
            ["r", "r", "这本账每天的收益，扣掉利息", "%", f"行业轮动整段夏普 {s:.2f}"],
            ["m", "m", "同一批 ETF 平均拿，每天的收益，扣掉利息", "%", f"11 个行业平均拿，夏普 {SEC['basket']['whole']:.2f}"],
            ["β", "贝塔", "m 涨 1%，这本账跟着涨多少", "倍", f"行业轮动 {own_s['beta']:.2f}，旧底仓 {own_r['beta']:.2f}"],
            ["(r − β·m)", "剩下的", "减掉跟着大家涨跌的部分，才是策略自己赚的", "%", f"夏普：行业轮动 {own_s['ratio']:.2f}，旧底仓 {own_r['ratio']:.2f}"],
        ]
    )  # fmt: skip
    cv_r, cv_s = RP["cscv"], SEC["cscv"]
    fold_s = SEC["choose_then_score"][0]
    what_next = tbl(
        ["灯的状态", "什么时候", "现在的两本账"],
        [
            ["<b>照不到</b>（新加）", "不带策略、平均拿，也能保住一半以上的夏普。这时“没亮”什么都不说明", f"两本都是：旧底仓 {pc(RP['no_strategy_keeps'], 0)}，行业轮动 {pc(SEC['no_strategy_keeps'], 0)}"],
            ["<b>改看自己的本事</b>（新加）", "灯照不到的时候，同样的“剩不到一半”改用“自己的本事”来读；但它自己要先大过 1 倍误差，不然没有东西可查", f"旧底仓 {own_r['ratio']:.2f}，误差 {se_r:.2f}：能读，最差剩 {100 * own_worst['r'] / own_r['ratio']:.0f}%，不亮。行业轮动 {own_s['ratio']:.2f}，误差 {se_s:.2f}：<b>没有东西可查</b>"],
            ["亮 / 没亮 / 读不了", "和原来一样", "两本都没亮"],
        ],
        "表 6　我建议的改法",
        "这是看过两本账以后才想到的，所以只是提议，还没有写进工具里的灯。工具现在只多打印一行：平均拿能保住几成。",
    )  # fmt: skip
    page = f"""<!doctype html><html lang='zh'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>
<title>参数动一动，账还在不在（G183）</title><style>{CSS}.two{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}@media(max-width:720px){{.two{{grid-template-columns:1fr}}}}</style>{plotly_script()}</head><body>
<h1>参数动一动，账还在不在：工具做好了，先查了两本旧账（G183）</h1>{lead_box(PAGE)}
<p class='note'>2026-12-20 · 研究员会话写 · 真实 ETF 收益，全部停在 2021 年底 · 训练沙盒，不算试验 · 没有人造数据，没有随机重抽 · 只展示：不当关卡，不改任何旧结论</p>

<h2>1. 结论</h2><div class='box'>
<p><b>工具能用了。</b>写在策略文件里的每个数，藏在里层的也算，都减半、×0.8、×1.2、加倍各跑一遍。<b>写在代码里的数它动不到</b>（第 2 节）。两本旧账的持仓先要原样跑回来，才往下读；都跑回来了。</p>
<p><b>两本账都没亮灯。</b>旧底仓动了 11 个数，夏普在 {lo:.2f} 到 {hi:.2f}，原来是 {r:.2f}。行业轮动动了 6 个数，{slo:.2f} 到 {shi:.2f}，原来 {s:.2f}。</p>
<p><b>可是这盏灯有个大盲区。</b>行业轮动永远满仓拿股票。把策略整个扔掉，11 个行业平均拿，夏普还有 {SEC['basket']['whole']:.2f}，保住 {pc(SEC['no_strategy_keeps'], 0)}。<b>连没有策略都不亮的灯，没亮就不能说明策略没问题。</b>旧底仓也一样，平均拿能保住 {pc(RP['no_strategy_keeps'], 0)}。</p>
<p><b>所以我的建议：</b>先别拿它当关卡，只展示；并且加一种状态，叫“照不到”（表 6）。</p></div>
<div class='toc'><b>目录</b>　2 怎么做的（表 1）　3 旧底仓（图 1、表 2）　4 行业轮动（图 2、表 3）　5 挑参数有没有用（表 4）　6 行业轮动的收益曲线（图 3、表 5）　7 亏得最深的三次（图 4 到图 6）　8 灯怎么改（表 6）　9 顺便看到的　10 数从哪来（表 7）</div>

<h2>2. 怎么做的</h2>
<p><b>道理：</b>一个真的规律，看 60 天和看 75 天该差不多。只有一个数特别好，旁边都不行，多半是碰巧挑中的。</p>
<ol><li><b>找出所有能动的数。</b>程序自己把策略文件里的参数表翻一遍，不由人挑。旧底仓 11 个，行业轮动 6 个。</li>
<li><b>一次只动一个</b>：减半、×0.8、×1.2、加倍。旧底仓的 9 个趋势天数是一件事，一起动。</li>
<li><b>先对账。</b>不动的那组，每天的持仓要和当初正式评审的一样。旧底仓 {RP['weights_check']['days']} 天最大差 {RP['weights_check']['largest_difference']:.0e}，行业轮动 {SEC['weights_check']['days']} 天最大差 {SEC['weights_check']['largest_difference']:.0e}。</li>
<li><b>同样的日子，同样的成本</b>，比夏普。整段看一次，前后两半再各看一次。</li>
<li><b>再考一次：</b>用前几年挑最好的，看它后三年怎么样。</li>
<li><b>一盏灯：</b>整段里，有哪个数动了以后夏普剩不到一半，或者变成负的，就亮。</li></ol>
<p><b>它动不到什么：</b>直接写在代码里的数。行业轮动有三个打分权重（长动量 0.5、宏观 0.3、短动量 0.2），还有通胀看一年的变化。旧底仓的趋势信号里有 Carver 书上的系数、正负 20 的上限、慢线是快线的 4 倍。
三个打分权重由另一位研究员补跑过 9 组（归零、减半、加倍；2026-12-21，G192，PR 374）：夏普 0.83 到 0.86，原来 0.85，读法不变。其余几个没有人动过，<b>不能当成查过了</b>。</p>
{rules}
{f_gate}{f_sector}
<p><b>走一遍：</b>旧底仓的趋势天数全部减半（8 天变 4 天，320 天变 160 天），其他不动。夏普从 {r:.2f} 变成 {half['sharpe']:.2f}，剩 {100 * half['kept']:.0f}%，离 50% 还远，不亮。</p>
{f_read}

<h2>3. 第一本：旧底仓</h2>
{dots("rp", RP, 1.0, "图 1　旧底仓：每个数动一动，夏普去了哪里", f"一行是一个参数，三格同一把尺。看三角形离红线有多远。整段 {RP['window'][0]} 到 {RP['window'][1]}，后半段从 {RP['halves_split']} 起。")}
{table(RP, dr, "表 2　旧底仓，11 个参数", "＊＝和原来一模一样：动了也没用。目标波动和总仓位往上动，会被风控上限挡住；三条回撤规则从来没触发过，因为这本账最深只跌 " + pc(-dr["x1"]) + "，没碰到 10% 那一档。所以这三个数在这些年里<b>查不了</b>，不是“查过没事”。")}
<p><b>怎么读：</b>最敏感的是“趋势多强才拿满”和“趋势看多少天”。拿满得越容易，夏普越高（{cap['0.5']['sharpe']:.2f}），但最深回撤也从 {pc(-dr['x1'])} 变成 {pc(-dr['gate.cap x0.5'])}；拿满得越难，夏普 {cap['2']['sharpe']:.2f}，回撤只有 {pc(-dr['gate.cap x2'])}。这是拿多拿少的取舍，不是谁更聪明。趋势天数只在前半段要紧，后半段四个点挤在一起。</p>

<h2>4. 第二本：行业轮动</h2>
<p><b>为什么挑它：</b>评审过的账里，它和旧底仓最不像：资产、信号、成本算法都不同。另一本（波动高时的行业反转）夏普是负的，没有东西可以“剩一半”。</p>
{dots("secdots", SEC, 1.3, "图 2　行业轮动：所有的点都挤在黑虚线旁边", f"黑虚线是不带策略、11 个行业平均拿。整段 {SEC['window'][0]} 到 {SEC['window'][1]}，后半段从 {SEC['halves_split']} 起。横轴比图 1 长一点。")}
{table(SEC, ds, "表 3　行业轮动，6 个参数", "行业上限加倍（40%）和 ×1.2（24%）是同一本账：没有行业碰得到。")}
<p><b>怎么读：</b>看上去平得不得了，其实是因为大盘在扛。它每天的收益和“平均拿”的相关性是 {fs['x1'].corr(fs['basket']):.3f}。</p>
{f_own}
<p><b>减掉大盘以后：</b>行业轮动自己的本事只有 {own_s['ratio']:.2f}，而 {years_s:.0f} 年数据的误差是 {se_s:.2f}，和零分不开。前半段是 {SEC['own_part']['first half']['ratio']:.2f}，后半段 {SEC['own_part']['second half']['ratio']:.2f}。动一动参数，它在 {own_worst['s']:.2f} 到 {max(v['own_part'] for t in SEC['knobs'].values() for v in t['whole']['moved'].values()):.2f} 之间晃。<b>这本账的问题不是参数挑得太巧，是没看出有什么本事。</b></p>

<h2>5. 挑参数有没有用</h2>
{forward(RP, "表 4　旧底仓：用前面的年份挑，用后三年考")}
<p><b>怎么读：</b>四次里，费力挑出来的第一名，比原来的设定在后三年平均只多 {sum(gains) / 4:.2f}，而且三次是少的。等于没用。</p>
<p>行业轮动从 2013 年才开始，只够考一次：第一名（{name(SEC, fold_s['winner'].rsplit(' x', 1)[0]).split('（')[0]} ×{fold_s['winner'].rsplit(' x', 1)[1]}）后三年夏普 {fold_s['winner_in_out'][1]:.2f}，原来的 {fold_s['chosen_in_out'][1]:.2f}，在 {SEC['different_settings']} 组里排第 {fold_s['winner_place_out']}。</p>
<p><b>第二个数（CSCV）：</b>把真实的日子切成 8 块，一半挑、一半考，70 种切法全做。第一名掉到中间以下的：旧底仓 {pc(cv_r['share_below_middle'], 0)}，行业轮动 {pc(cv_s['share_below_middle'], 0)}。全凭运气大约是一半。行业轮动比运气还差，说明它参数的排名留不住。这些切法互相重叠，只看个大概。</p>
<p class='note'>这不是真正的“样本外”：两本账都是今年设计的，设计的人见过这些年份。只有“挑”这一步没有偷看后面。DSR（只展示）：旧底仓我们的写法 {RP['dsr']['ours']:.2f}、论文写法 {RP['dsr']['published']:.2f}；行业轮动 {SEC['dsr']['ours']:.2f}、{SEC['dsr']['published']:.2f}。论文写法松得多，因为各组太像。</p>

<h2>6. 行业轮动的收益曲线</h2>
{chart}{books_table(specs, "表 5 附　每本账是什么")}
<p><b>怎么读：</b>蓝线和橙线涨跌都在一起。九年下来行业轮动每年多赚 {pc(grow["x1"] - grow["basket"])}（{pc(grow["x1"])} 对 {pc(grow["basket"])}），这点差距小到分不清是本事还是运气，第 4 节算过。它最深跌 {pc(-ds['x1'])}，平均拿 {pc(-ds['basket'])}。旧底仓的曲线在上一页（G177，图 2），这里没有重画。</p>
<p class='note'>扣成本：成交金额的 0.05%，每月最后一天收盘成交，仓位只用到当天为止的数据。SPY 和 60/40 含分红，不扣成本。</p>

<h2>7. 亏得最深的三次，放大看</h2>
{"".join(episode(k) for k in STORY)}
<p><b>三次合起来（看到的，没有检验过）：</b>三次都是大盘在跌，行业之间挪来挪去帮不上忙。2015 年 8 月它还多亏了一些，因为它手里正是分数最高的那几个。要躲这种跌，得有一条“少拿股票”的规则，这本账没有，动参数也动不出来。</p>

<h2>8. 这盏灯怎么改</h2>
{what_next}
<p><b>对那个还没定的问题（灯亮了要不要挡住最后一跑）：</b>我的建议没变，先只展示，现在理由更硬：两本账都照不到，拿它当关卡，拦不住人，还会让人误以为查过了。</p>

<h2>9. 顺便看到的（没有检验过）</h2>
<ul><li>旧底仓里，趋势门收得越松，夏普越高（{cap['2']['sharpe']:.2f} → {r:.2f} → {cap['0.5']['sharpe']:.2f}），前后两半都是这个方向。趋势门在这些年换来的是浅回撤，不是更高的夏普。</li>
<li>行业轮动的信用利差那条规则，从来没工作过：我们的数据里，高收益债利差 2023 年 10 月以前一天都没有，当初正式评审时也没有。所以它跑的一直是“动量加两条宏观”。</li></ul>

<h2>10. 数是什么时候、怎么来的</h2>
{tbl(["数字", "种类", "何时", "数据到"], [
        ["图 1、图 2，表 2 到表 4，表 6", "新跑，真实数据，训练沙盒。计划先提交（4c3ef028），工具后提交（3507d548）", "2026-12-20 20:49", "2021-12-31"],
        ["图 3、表 5", "同一次跑出来的每日收益；持仓来自正式评审 dbc75d7c（2026-11-07）", "2026-12-20", "2021-12-31"],
        ["图 4 到图 6", "正式评审 dbc75d7c 存下的每日数据重读，没有新回测", "2026-12-20", "2021-12-31"],
        ["第 2 节，三个打分权重的 9 组", "新跑，另一位研究员做的复核（G192），看过结果以后加的，训练沙盒，不算试验", "2026-12-21", "2021-12-31"],
        ["表 6 的改法、“平均拿保住几成”", "看过结果以后才加的", "2026-12-20", "—"],
    ], "表 7　时间和种类")}
<p class='note'>第二本账第一次没跑起来，因为缺上面说的利差数据。怎么处理，我写在计划的修改里，是跑之前写的；但提交被检查拦下，我跑完才发现，所以顺序只能靠我说，版本记录证明不了。读法、参数和年份都没有改。
表 2 到表 4 的夏普、剩几成、自己的本事、挑和考、70 种切法，后来又用另一段代码从存下的每日收益重算过，最大差不到 0.0001。同样的跑了三遍，数字一样。旧底仓 {r:.2f} 和上一页的 0.61 差一点，因为这次最慢的设定晚两个月才开始，大家都从那天算起。</p>
</body></html>
"""
    PAGE.write_text(page)
    print(len(page) // 1024, "KB", MUTED)


if __name__ == "__main__":
    main()
