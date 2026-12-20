"""G155 page in Chinese: window_scan.html from results/grid.json and results/daily.csv.gz (no new statistic).

Run: ``PYTHONPATH=. python knowledge/studies/2026-12-16_steepener-window-scan/build_page.py``.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.book_chart import BookSpec, book_chart, plotly_script
from knowledge.shared.notation import notation_table

HERE = Path(__file__).resolve().parent
PANELS = {
    "fred_full": "FRED 构造，1977-08 至 2021-12",
    "fred_recent": "FRED 构造，2010-06 至 2021-12",
    "futures": "ZT/ZN 期货，2010-10 至 2021-12",
}


def f(x, k=2, pct=False):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "—"
    return f"{x * 100:+.{k - 1}f}%" if pct else f"{x:+.{k}f}"


def tbl(head, rows, label, note=""):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    n = f"<p class='note'>{note}</p>" if note else ""
    return f"<p class='cap'>{label}</p><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>{n}"


def grid_rows(p, line):
    rows = []
    for L, x in p["rows"].items():
        g, n = x["gross"], x["net"]
        hit = "<b>过线</b>" if g["sharpe"] > line else ""
        rows.append(
            [
                f"{L} 天" + (" (M-095)" if L == "126" else ""),
                f"<b>{g['sharpe']:+.2f}</b>",
                f"{n['sharpe']:+.2f}",
                f"{g['t']:+.2f}",
                f(g["annual"], 2, True),
                f(g["max_dd"], 2, True),
                f(g["calmar"]),
                f(g["worst_month"], 2, True),
                f"{x['turnover_a_year']:.1f}",
                f"{x['cost_a_year'] * 100:.2f}%",
                f(x["ief_beta"]),
                f"{x['null_pct_best_of_seven'] * 100:.0f}%",
                hit,
            ]
        )
    a = p["always_steepener"]["gross"]
    rows.append(
        [
            "一直做陡 (M-094)",
            f"{a['sharpe']:+.2f}",
            "—",
            f"{a['t']:+.2f}",
            f(a["annual"], 2, True),
            f(a["max_dd"], 2, True),
            f(a["calmar"]),
            f(a["worst_month"], 2, True),
            "0",
            "—",
            f(p["always_steepener"]["ief_beta"]),
            "—",
            "",
        ]
    )
    return rows


def luck_fig(name, p, lk, eid):
    Ls = list(p["rows"])
    gross = [p["rows"][L]["gross"]["sharpe"] for L in Ls]
    net = [p["rows"][L]["net"]["sharpe"] for L in Ls]
    single = [lk["single_q95"][L] for L in Ls]
    x = [f"{L} 天" for L in Ls]
    data = [
        {
            "type": "bar",
            "x": x,
            "y": [round(v, 3) for v in gross],
            "name": "夏普（未扣成本）",
            "marker": {"color": "#d62728"},
        },
        {
            "type": "scatter",
            "mode": "markers",
            "x": x,
            "y": [round(v, 3) for v in net],
            "name": "夏普（扣成本）",
            "marker": {"color": "#222", "symbol": "diamond", "size": 9},
        },
        {
            "type": "scatter",
            "mode": "lines",
            "x": x,
            "y": [round(lk["best_of_seven_q95"], 3)] * len(x),
            "name": f"运气线：七选一最好的 95% 分位 {lk['best_of_seven_q95']:.2f}",
            "line": {"color": "#1f77b4", "dash": "dash", "width": 2},
        },
        {
            "type": "scatter",
            "mode": "lines",
            "x": x,
            "y": [round(v, 3) for v in single],
            "name": "单个窗口的 95% 分位（不算挑选）",
            "line": {"color": "#9ecae1", "dash": "dot", "width": 1.5},
        },
    ]
    layout = {
        "title": {"text": PANELS[name], "font": {"size": 14}},
        "height": 330,
        "margin": {"l": 50, "r": 10, "t": 40, "b": 40},
        "yaxis": {"title": "年化夏普", "zeroline": True},
        "legend": {"orientation": "h", "y": -0.18, "font": {"size": 11}},
        "hovermode": "x unified",
    }
    return (
        f"<div id='{eid}'></div>",
        f"Plotly.newPlot('{eid}',{json.dumps(data, ensure_ascii=False)},{json.dumps(layout, ensure_ascii=False)},{{responsive:true}});",
    )


def state_rows(r):
    rows = []
    for L in r["grid"]:
        a = r["periods"]["fred_full"]["rows"][str(L)]
        b = r["periods"]["fred_recent"]["rows"][str(L)]
        c = r["periods"]["futures"]["rows"][str(L)]
        rows.append(
            [
                f"{L} 天",
                f(a["sharpe_easing"]),
                f(a["sharpe_not_easing"]),
                f(a["sharpe_hiking"]),
                f(b["sharpe_easing"]),
                f(b["sharpe_not_easing"]),
                f(c["sharpe_easing"]),
                f(c["sharpe_not_easing"]),
            ]
        )
    a = r["periods"]["fred_full"]["rows"]["126"]
    b = r["periods"]["fred_recent"]["rows"]["126"]
    c = r["periods"]["futures"]["rows"]["126"]
    rows.append(
        [
            "天数",
            f"{a['days_easing']}",
            "其余",
            f"{a['days_hiking']}",
            f"{b['days_easing']}",
            "其余",
            f"{c['days_easing']}",
            "其余",
        ]
    )
    return rows


def notation_rows() -> list:
    """符号说明 rows (G158), real numbers at the 2019-07 month-end from G148's saved results (the same FRED
    slope this scan reads; no new data)."""
    g148 = HERE.parent / "2026-12-16_eda_curve-steepener" / "results"
    slope = pd.read_csv(g148 / "daily.csv.gz", index_col=0, parse_dates=True)[
        "slope"
    ].dropna()
    lv = pd.read_csv(
        g148 / "dv01_weights_monthly.csv.gz", index_col=0, parse_dates=True
    )
    m = slope.index[slope.index <= "2019-07-31"][-1]
    k = slope.index.get_loc(m)
    y2, y10 = lv.loc["2019-07-31", "DGS2"], lv.loc["2019-07-31", "DGS10"]
    ex = []
    for L in (21, 126, 252):
        back = slope.iloc[k - L]
        ex.append(
            f"L = {L}：{back:.2f} → {slope.loc[m]:.2f}，S = {int(np.sign(slope.loc[m] - back)):+d}"
        )
    return [
        (
            "s_m",
            "s 下标 m",
            "月末 m 那天的曲线斜率：10 年期国债收益率 DGS10 减 2 年期 DGS2（FRED 恒定期限）",
            "百分点",
            f"{m.date()}：{y10:.2f} − {y2:.2f} = {slope.loc[m]:.2f}",
        ),
        (
            "s_{m-L}",
            "s 下标 m 减 L",
            "月末 m 往前数 L 个交易日那天的斜率",
            "百分点",
            f"L = 126 时：s_(m−126) = {slope.iloc[k - 126]:.2f}",
        ),
        (
            "L",
            "L",
            "回看长度：拿今天的斜率和多少个交易日前比；扫描 21、42、63、84、126、189、252 七个值（G148 用的是 126）",
            "交易日",
            "21 ≈ 1 个月，126 ≈ 半年，252 ≈ 1 年",
        ),
        ("m", "m", "月末那个交易日；信号在这天定，从下一个交易日起持有整个下个月", "日期", f"{m.date()}"),
        (
            "S^L_m",
            "S 上标 L、下标 m",
            "回看 L 天的方向：斜率比 L 天前高记 +1（做陡：多 2 年、空 10 年，DV01 中性），低记 −1（做平）",
            "无单位",
            "；".join(ex),
        ),
    ]


def main() -> None:
    r = json.loads((HERE / "results" / "grid.json").read_text())
    d = pd.read_csv(HERE / "results" / "daily.csv.gz", index_col=0, parse_dates=True)
    uc = r["unit_cost"]
    lk = r["luck"]
    head = [
        "回看",
        "夏普",
        "扣成本夏普",
        "t",
        "年化",
        "最大回撤",
        "Calmar",
        "最差月",
        "年换向次数",
        "年成本",
        "IEF beta",
        "七选一零分布里的位置",
        "",
    ]
    figs, scripts, tables = [], [], []
    for i, name in enumerate(PANELS):
        div, js = luck_fig(name, r["periods"][name], lk[name], f"lk{i}")
        figs.append(div)
        scripts.append(js)
        p = r["periods"][name]
        tables.append(
            tbl(
                head,
                grid_rows(p, lk[name]["best_of_seven_q95"]),
                f"表 {i + 1} · {PANELS[name]}（{p['from']} 至 {p['to']}），10% 目标波动",
                f"运气线 {lk[name]['best_of_seven_q95']:.2f}（零分布中位数 {lk[name]['best_of_seven_q50']:.2f}）。"
                "“位置”= 随机符号的七选一最好夏普里，有多少比例低于这个窗口；95% 以上才算过线。"
                "IEF beta 是月度对 IEF 超额收益的回归，2002-08 起。",
            )
        )
    curves = pd.DataFrame(
        {"always": d["fred_full_always"], "m095": d["fred_full_126"]}
    ).dropna()
    specs = {
        "always": BookSpec(
            "M-094 陡峭化（一直持有）",
            "做多 2 年、做空 10 年，按 DV01 中性，10% 目标波动",
            "#7f7f7f",
            dash="dash",
        ),
        "m095": BookSpec(
            "M-095 陡峭化 × 126 天斜率方向",
            "月末斜率比 126 个交易日前高就做陡、低就做平，持有下个月；七个窗口里排第二",
            "#d62728",
            main=True,
        ),
    }
    c1 = book_chart(
        curves,
        specs,
        presets=[("全程", "1977-08-02"), ("2010-06 起", "2010-06-01")],
        element_id="c1",
        fig_label="图 4",
        table_label="表 5",
        caption="FRED 恒定期限构造，日度超额收益，未扣成本。没有画新的窗口：网格里没有平台，按计划不给任何窗口新的模型编号。"
        "点“2010-06 起”看近 12 年：M-095 的夏普掉到 0.27。",
    )
    state = tbl(
        [
            "回看",
            "全程：降息状态",
            "全程：其他",
            "全程：加息周期",
            "2010 起：降息状态",
            "2010 起：其他",
            "期货：降息状态",
            "期货：其他",
        ],
        state_rows(r),
        "表 6 · 按政策状态拆开的夏普（未扣成本；状态取前一天）",
        "降息状态 = 联邦基金利率 126 个交易日下降超过 0.75 个百分点；加息周期 = 上升超过 0.75。2010 年以后没有一天达到加息周期的线（2017–18 年每季度只加 25 bp），所以是“—”。"
        "2010 年以后降息状态只有 2019-11 至 2020-09 这一段，天数少，读法要谨慎。",
    )
    zt, zn = uc["ZT"], uc["ZN"]
    css = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1080px;margin:24px auto;padding:0 16px;color:#222;line-height:1.6}
h1{font-size:24px}h2{font-size:19px;margin-top:32px;border-bottom:1px solid #ddd}table{border-collapse:collapse;font-size:13px;margin:6px 0 4px}
td,th{border:1px solid #ddd;padding:4px 8px;text-align:left}th{background:#f4f4f4}.cap{font-weight:600;margin:14px 0 2px}.note{font-size:12px;color:#666}
.verdict{background:#fff4f0;border-left:4px solid #d62728;padding:10px 14px}.formula{background:#f8f8f8;padding:8px 12px}"""
    full = r["periods"]["fred_full"]["rows"]
    rec = r["periods"]["fred_recent"]["rows"]
    fut = r["periods"]["futures"]["rows"]
    body = f"""
<h1>陡峭化动量：回看窗口从 21 天到 252 天全扫一遍（G155）</h1>
<p class='note'>2026-12-16 · 研究员会话 base-book-components · 目标 G155 · 训练期沙盒（DX136）：数据只读到 2021-12-31，不计数、不下结论（verdict 归主管）·
网格、成本、运气线和读法写在 <code>plan.md</code>，在跑之前提交（8311d281，21:12:02）· 本页数字都是 2026-12-16 的新运行（<code>scan.py</code>），种类：沙盒描述。</p>

<div class='verdict'><b>读法：没有一个窗口站得住，建议干净的否定。不冻结任何窗口，也不做 2022 年以后的那一次运行。</b><br>
① 1977–2021 年七个窗口的夏普全是正的（{min(x['gross']['sharpe'] for x in full.values()):.2f} 到 {max(x['gross']['sharpe'] for x in full.values()):.2f}），都好过一直做陡（{r['periods']['fred_full']['always_steepener']['gross']['sharpe']:.2f}）。
但从七个里挑最好的，纯运气也能挑到 {lk['fred_full']['best_of_seven_q95']:.2f}（95% 分位）。过这条线的只有 63 天（{full['63']['gross']['sharpe']:.2f}）和 126 天（{full['126']['gross']['sharpe']:.2f}），中间的 84 天（{full['84']['gross']['sharpe']:.2f}）没过。
按事先写好的规则，这是“尖峰”，不是“平台”（平台要至少三个相邻窗口过线）。<br>
② 2010 年以后，也就是能用期货交易的年代，没有一个窗口过线：FRED 的运气线 {lk['fred_recent']['best_of_seven_q95']:.2f}，期货的 {lk['futures']['best_of_seven_q95']:.2f}，最好的都是 63 天（{rec['63']['gross']['sharpe']:.2f} 和 {fut['63']['gross']['sharpe']:.2f}）。
长窗口在期货上基本归零（189 天 {fut['189']['gross']['sharpe']:+.2f}，252 天 {fut['252']['gross']['sharpe']:+.2f}）。<br>
③ 主人问的短窗口：21 天全程 {full['21']['gross']['sharpe']:.2f}（扣成本 {full['21']['net']['sharpe']:.2f}），2010 年起 {rec['21']['gross']['sharpe']:.2f}，期货 {fut['21']['gross']['sharpe']:.2f}（扣成本 {fut['21']['net']['sharpe']:.2f}）。
42 天全程 {full['42']['gross']['sharpe']:.2f}。21 天的换向最多（一年约 11 次），成本吃掉三分之一。都在运气线下面。<br>
所以 G148 关卡不是“只试了 6 个月”造成的：换窗口，结果一样。</div>

<h2>1. 怎么做的</h2>
<p>信号和 G148 一模一样，只换回看长度 $L$：</p>
<div class='formula'>$$S^L_m=\\operatorname{{sign}}\\left(s_m-s_{{m-L}}\\right),\\qquad s=\\text{{DGS10}}-\\text{{DGS2}},\\qquad L\\in\\{{21,42,63,84,126,189,252\\}}\\ \\text{{个交易日}}$$</div>
{notation_table(notation_rows(), delim=("$", "$"), note="例子是 2019-07 月末（首次降息那天）的真实数字。")}
<p>月末 $m$ 看斜率比 $L$ 天前高还是低，高就做陡（多 2 年、空 10 年），低就做平，从下一个交易日起持有整个下个月。
交易的东西就是 G148 的 DV01 中性陡峭化，按事前 63 天波动缩放到 10%。<b>直觉：</b>两条腿 DV01 一样，利率整体平移 10 bp 时两边赚亏抵消，剩下的只有斜率；1977–2021 年一直做陡年化 {r['periods']['fred_full']['always_steepener']['gross']['annual'] * 100:.1f}%，最大回撤 {r['periods']['fred_full']['always_steepener']['gross']['max_dd'] * 100:.0f}%。</p>
<p><b>两套面板分开</b>（DX146）：FRED 恒定期限构造和 ZT/ZN 期货构造各自算自己的收益，从不拼接。期货的信号读的是 FRED 斜率，它是输入，不是价格。</p>
<p><b>成本：</b>每次改仓位，两条腿的名义本金都按仓库自己的期货成本（<code>FuturesTerms.from_spec</code>，UP-6/DX40）收费：每张 {zt['fee']} 美元手续费加 1 跳滑点。
ZT 每张 {zt['multiplier']:.0f} × 价格 {zt['price']:.0f}，一跳 1/256 点，合名义本金的 {zt['per_notional'] * 1e4:.2f} bp；ZN 每张 {zn['multiplier']:.0f} × {zn['price']:.0f}，一跳 1/64 点，合 {zn['per_notional'] * 1e4:.2f} bp。
<b>直觉：</b>10% 波动的陡峭化大约要本金 10 倍的 2 年期名义和 2.5 倍的 10 年期名义（1977–2021 中位数），所以一次从做陡翻到做平（仓位变 2）大约付 16 bp。FRED 构造按同样的数近似收费。月末调波动和换月不收费（七个窗口都一样）。</p>
<p><b>运气线：</b>假设斜率方向什么都预测不了。每个窗口换成随机的正负号，翻转频率和它实际的一样（21 天一个月翻 {lk['fred_full']['flip_rate']['21']:.2f} 次，252 天 {lk['fred_full']['flip_rate']['252']:.2f} 次），放在同一条陡峭化收益上；七个一起抽，记下最好的那个夏普，抽 2,000 次。
<b>直觉：</b>只看一个窗口，运气能给到 0.25–0.29（全程）；从七个里挑最好的，运气就能给到 {lk['fred_full']['best_of_seven_q95']:.2f}。2010 年以后只有 11 年，噪音更大，线升到 0.7 左右。</p>

<h2>2. 网格和运气线</h2>
<p>红柱是未扣成本的夏普，黑菱形是扣成本的，蓝虚线是七选一的运气线。看红柱有没有连成一片高过蓝线：没有。</p>
{figs[0]}{tables[0]}
{figs[1]}{tables[1]}
{figs[2]}{tables[2]}

<h2>3. 收益曲线</h2>
{c1}

<h2>4. 按政策状态拆开</h2>
{state}
<p><b>观察到的（没有检验）：</b>全程里，降息状态和其他时间的夏普差不多，所以 1977–2021 年的正收益不全是降息周期给的。加息周期里大部分窗口也是正的，
和 G148 表 6 说的“加息时月度斜率变化反转”看起来对不上；两者的期限不同（表 6 是相邻两个月，这里是按回看方向持有一个月），没有进一步拆。
2010 年以后，降息状态只有 2019-11 至 2020-09（197 天），七个窗口里五个在这段亏钱；天数太少，没有拆原因。</p>
<p><b>一处要更正的说法：</b>G148 页面把 IEF beta −0.65 写在 P7-1（动量方向）名下；那个数其实是一直做陡（M-094）的。这里的同一回归：M-094 {r['periods']['fred_full']['always_steepener']['ief_beta']:+.2f}，M-095 {full['126']['ief_beta']:+.2f}（全程）、{rec['126']['ief_beta']:+.2f}（2010 年起）。
按方向做以后，大部分利率水平暴露被抵消了。</p>

<h2>5. 失败复盘：哪一环、为什么</h2>
<p><b>哪一环：</b>“痕迹”——斜率的方向能不能延续到下个月。全程看是能的（七个窗口都正，单个窗口都过了它自己的 95% 分位），但强度不稳：
2010 年以后长窗口几乎归零，只有 21–84 天还剩 0.3–0.46，都在运气线下面。<b>为什么：</b>2010–2015 和 2020–21 年联邦基金利率贴着零，2 年期几乎不动，斜率只跟着 10 年期走（G148 的“零利率”检查）。
这时斜率的“趋势”主要是 10 年期的趋势，而 10 年期在这些年来回反复。</p>
<p><b>如果还要做（新卡、新计数，主管决定）：</b>短窗口（21–63 天）在近 12 年相对更好，和 G148 表 6“斜率变化延续一到两个月”一致；但它没过运气线，单独再试一次期望 t 只有 1.0–1.4（11.5 年、夏普 0.3–0.4），检验力不够。
我的建议是不开这张卡。</p>

<h2>6. 数据来源与时间</h2>
{tbl(["数字", "种类", "生成时间", "来源"], [
        ["网格、运气线、状态拆分、曲线", "新运行，沙盒描述，不计数", "2026-12-16 21:1x（G155）", "<code>scan.py</code> → results/grid.json、daily.csv.gz；sandbox_log.jsonl 三行（第一次的翻转频率算法有误、第二次修正、第三次加存运气分布），网格数字三次相同"],
        ["FRED 收益率、联邦基金利率", "数据", "湖内，读到 2021-12-31", "fred/macro/global/native（已签收）"],
        ["ZT、ZN 期货", "数据", "湖内，2010-06 至 2021-12", "databento CME（已签收 WARN）"],
        ["IEF", "数据", "湖内", "ETF 日线，只用来算 beta"],
        ["成本", "仓库参数", "—", "<code>alpha_research/backtests/native/futures.py</code> 的 FuturesTerms；价格 108、125 是写死的近似"],
    ], "表 7 · 每个数字从哪来")}
<p class='note'>没做的：2022 年以后的数据；新的数据；网格以外的维度（持有期、缩放、阈值都和 G148 一样）；任何计数查看或试验。</p>
"""
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>陡峭化动量：回看窗口扫描（G155）</title>
<style>{css}</style>{plotly_script()}
<script>window.MathJax={{tex:{{inlineMath:[['$','$']]}}}};</script><script async src='https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js'></script>
</head><body>{body}
<script>{''.join(scripts)}</script>
</body></html>
"""
    (HERE / "window_scan.html").write_text(page)
    print("wrote", HERE / "window_scan.html", len(page) // 1024, "KB")


if __name__ == "__main__":
    main()
