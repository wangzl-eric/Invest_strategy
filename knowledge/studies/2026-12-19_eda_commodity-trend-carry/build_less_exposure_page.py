"""G178 owner page in Chinese: less_exposure.html from the saved results (no new statistic on returns).

Run: PYTHONPATH=. python knowledge/studies/2026-12-19_eda_commodity-trend-carry/build_less_exposure_page.py
A lead box already on the page is kept.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.book_chart import BookSpec, book_chart, plotly_script
from knowledge.shared.notation import notation_table

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checks as C  # noqa: E402
import less_exposure as L  # noqa: E402

PAGE = HERE / "less_exposure.html"
GREEN, BROWN, BLUE, GREY = "#2ca02c", "#8c564b", "#1f77b4", "#7f7f7f"


def pct(x, n=2, sign=True):
    return f"{x:{'+' if sign else ''}.{n}f}%".replace("-", "−")


def num(x, n=2):
    return f"{x:.{n}f}".replace("-", "−")


def pv(x):
    return "小于 0.001" if x < 0.001 else f"{x:.3f}"


def tbl(head, rows, cap="", note=""):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join(
        "<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows
    )
    return (f"<div class='cap'>{cap}</div>" if cap else "") + f"<table><tr>{h}</tr>{b}</table>" + (
        f"<div class='note'>{note}</div>" if note else "")  # fmt: skip


def fig(el, traces, layout):
    base = {"font": {"family": "PingFang SC, Helvetica Neue, sans-serif", "size": 13, "color": "#333"}, "paper_bgcolor": "#fff",
            "plot_bgcolor": "#fff", "margin": {"l": 60, "r": 20, "t": 20, "b": 60}, "height": 360,
            "legend": {"orientation": "h", "y": 1.12}}  # fmt: skip
    base.update(layout)
    return (f"<div id='{el}'></div><script>Plotly.newPlot('{el}',{json.dumps(traces, ensure_ascii=False)},"
            f"{json.dumps(base, ensure_ascii=False)},{{responsive:true,displayModeBar:false}});</script>")  # fmt: skip


def main() -> None:
    J = json.loads((HERE / "results/less_exposure.json").read_text())
    P = json.loads((HERE / "results/less_exposure_posthoc.json").read_text())
    d = pd.read_csv(
        HERE / "results/less_exposure_daily.csv.gz", index_col=0, parse_dates=True
    )
    pl = pd.read_csv(HERE / "results/less_exposure_placebo.csv")
    V, A, B = J["versions"], J["versions"]["A"], J["versions"]["B"]
    seen = P["seen_cme"]["cme_6040"]
    w1 = P["first_window"]
    when = J["run_at"][:16].replace("T", " ")

    # one real month for the notation table
    t = "2008-10-31"
    m6040 = C.month(L.pst.label_returns()["6040"].dropna().loc[d.index[0]:])  # fmt: skip
    tc_, lo_ = (float(C.month(d[c]).loc[t]) for c in ("TC", "LO"))
    m_ = float(m6040.loc[t])
    s_ = A["full"]["s"]
    S0 = L.setup()
    ten = S0["a"].F * 0.0 + 10.0
    _, cost, _, _ = L.arm(
        S0["a"].d, ten.fillna(10.0), S0["a"].sig, S0["ok"], S0["start"]
    )
    cost_ = float(L.monthly_sum(cost).loc[t])
    a_ = s_ * (lo_ + cost_) - abs(s_) * cost_

    specs1 = {
        "TC": BookSpec("M-126 商品趋势+展期（TC）", "19 个商品期货，按趋势和展期做多或做空，调到 10% 波动", GREEN, main=True, excess=True,
                       holds="19 个商品期货", differs="能做空"),
        "LO": BookSpec("M-125 商品只做多（LO）", "同样的品种、成本和缩放，一直做多", BROWN, dash="dash", excess=True, holds="19 个商品期货",
                       differs="只做多"),
        "A": BookSpec("M-135 做空 0.61 份商品只做多（beta 对齐的对照）", "LO 乘以 −0.61，其余放国库券；跟股债的 beta 和 TC 一样", BLUE, dash="dot",
                      excess=True, holds="商品空头、国库券", differs="固定大小，没有择时"),
    }  # fmt: skip
    c1 = book_chart(
        d[list(specs1)].dropna(), specs1,
        marks=[("1997-07-01", "亚洲危机"), ("2000-09-01", "股市熊市"), ("2003-01-02", "商品牛市"), ("2008-07-01", "金融危机")],
        presets=[("全程", "1994-03-01"), ("2006 年起", "2006-01-03")], element_id="c1", fig_label="图 1", table_label="表 2",
        caption="1994-03-01 至 2011-05-31，日度，pysystemtrade 一家数据。都是扣了成本的超额收益（不含国库券利息）。"
                "第二个对照“全放国库券”在图里就是 1.0 的水平线，所以没有另画。",
    )  # fmt: skip
    specs2 = {
        "BB_TC": BookSpec("M-131 底仓代理：股、债、商品趋势+展期", "三腿各调到 10% 再等权，整体调到 10%", GREEN, main=True, excess=True),
        "BB_LO": BookSpec("M-130 底仓代理：股、债、商品只做多", "同上，商品一腿是 LO", BROWN, dash="dash", excess=True),
        "BB_B": BookSpec("M-136 底仓代理：股、债，商品一腿换成国库券", "同上，不拿商品", GREY, dash="dot", excess=True),
        "BB_A": BookSpec("M-137 底仓代理：股、债，商品一腿换成做空 0.61 份商品", "同上，商品一腿是 beta 对齐的对照", BLUE, dash="dot", excess=True),
    }  # fmt: skip
    c2 = book_chart(
        d[list(specs2)].dropna(), specs2, presets=[("全程", "1994-06-01"), ("2006 年起", "2006-01-03")], element_id="c2",
        fig_label="图 4", table_label="表 6", include_style=False,
        caption="底仓的三腿简化版：标普 500、10 年国债、商品一腿，等风险，整本调到 10% 波动。只换商品一腿。",
    )  # fmt: skip

    Q = J["quintiles"]
    qx = [f"第 {q['quintile']} 组<br>股债平均 {pct(q['m6040_pct'], 1)}" for q in Q]
    bar = lambda n, k, c: {"type": "bar", "name": n, "x": qx, "y": [q[k] for q in Q], "marker": {"color": c},  # noqa: E731
                           "hovertemplate": n + "：%{y:.2f}% / 月<extra></extra>"}  # fmt: skip
    f2 = fig("f2", [bar("TC 趋势+展期", "TC_pct", GREEN), bar("LO 只做多", "LO_pct", BROWN), bar("做空 0.61 份 LO", "A_pct", BLUE)],
             {"barmode": "group", "bargap": 0.3, "bargroupgap": 0.08,
              "yaxis": {"title": {"text": "平均每月收益（%）"}, "gridcolor": "#eee", "zerolinecolor": "#999"}})  # fmt: skip
    q_rows = [[f"第 {q['quintile']} 组" + ("（跌得最深）" if q["quintile"] == 1 else "（涨得最多）" if q["quintile"] == 5 else ""), q["months"],
               pct(q["m6040_pct"]), pct(q["TC_pct"]), pct(q["LO_pct"]), pct(q["A_pct"]),
               f"{pct(q['TC_minus_A_pct'])}（±{q['TC_minus_A_se_pct']:.2f}）"] for q in Q]  # fmt: skip

    hist = lambda k, n, c: {"type": "histogram", "name": n, "x": pl[pl.kind == k].T_A.clip(-2, 3).round(3).tolist(), "opacity": 0.6,  # noqa: E731
                            "xbins": {"start": -2, "end": 3, "size": 0.1}, "marker": {"color": c},
                            "hovertemplate": "%{x}% / 月：%{y} 个<extra>" + n + "</extra>"}  # fmt: skip
    real = A["full"]["T_pct"]
    f3 = fig("f3", [hist("P-all", "趋势和展期都错位", GREY), hist("P-trend", "只有趋势错位", "#ff7f0e")],
             {"barmode": "overlay", "xaxis": {"title": {"text": "股债亏钱的月份里，比 beta 对齐的对照每月多赚（%）"}, "gridcolor": "#eee"},
              "yaxis": {"title": {"text": "个数（每种 500 个）"}, "gridcolor": "#eee"},
              "shapes": [{"type": "line", "x0": real, "x1": real, "yref": "paper", "y0": 0, "y1": 1, "line": {"color": GREEN, "width": 3}}],
              "annotations": [{"x": real, "yref": "paper", "y": 0.95, "text": f"真的 TC：{pct(real)}", "showarrow": False,
                               "xanchor": "left", "xshift": 6, "font": {"color": "#333"}}]})  # fmt: skip
    pt, pa = J["placebo"]["P-trend"], J["placebo"]["P-all"]
    sh = lambda x: f"{100 * x:.1f}%".replace(".0%", "%")  # noqa: E731
    pl_rows = [[n, sh(x["share_pass_G163_rule"]), sh(x["share_pass_A_and_B"]), pct(x["median"]["T_A"]),
                sh(x["share_at_or_above_real"]["T_A"]), sh(x["share_at_or_above_real"]["shape_A"])]
               for n, x in (("只有趋势错位（展期是真的）", pt), ("趋势和展期都错位（没有任何时机信息）", pa))]  # fmt: skip

    def vrow(name, v):
        f, e, y = V[v]["full"], V[v]["without_2008"], V[v]["1994_2005"]
        return [name, num(f["s"]), f"{pct(f['T_pct'])}（p {pv(f['p'])}）", f"{pct(e['T_pct'])}（p {pv(e['p'])}）",
                f"{pct(y['T_pct'])}（p {pv(y['p'])}）", pct(f["mean_all_pct"]), f"{pct(f['shape_part_pct'])}（p {pv(f['p_shape'])}）"]  # fmt: skip

    v_rows = [vrow("<b>对齐和股债的 beta（判定用）</b>", "A"), vrow("<b>全放国库券（判定用）</b>", "B"), vrow("对齐总仓位", "C"),
              vrow("对齐净仓位", "D"), vrow("对齐下跌月的 beta", "E")]  # fmt: skip
    S, S8, S5 = J["stats"]["full"], J["stats"]["without_2008"], J["stats"]["1994_2005"]
    st_rows = [[n, pct(S[k]["mean_pct"]), num(S[k]["sharpe"]), pct(S[k]["maxdd_pct"], 1), num(S[k]["calmar"]), num(S8[k]["sharpe"]),
                num(S8[k]["calmar"]), num(S5[k]["sharpe"]), num(S5[k]["calmar"])]
               for n, k in (("TC 趋势+展期", "TC"), ("LO 只做多", "LO"), ("做空 0.61 份 LO（beta 对齐）", "A"),
                            ("1.16 份 LO（总仓位对齐）", "C"), ("做空 0.08 份 LO（净仓位对齐）", "D"))]  # fmt: skip
    st_rows.insert(2, ["全放国库券", "0", "无", "0", "无", "无", "无", "无", "无"])
    bk, bt = J["books"], J["book_TC_better_share_of_draws"]
    bk_rows = [[n, num(bk[k]["full"]["sharpe"]), pct(bk[k]["full"]["maxdd_pct"], 1), num(bk[k]["full"]["calmar"]),
                num(bk[k]["without_2008"]["calmar"]), "—" if k == "TC" else f"{100 * bt[k]['share_draws_both']:.0f}%"]
               for n, k in (("TC 趋势+展期", "TC"), ("LO 只做多", "LO"), ("国库券（不拿商品）", "B"), ("做空 0.61 份 LO", "A"))]  # fmt: skip
    fk, fs = J["fake_hedges_in_G163_rule"], w1["full_size_short_6040"]
    fk_rows = [[n, pct(x["full"]["mean_down_pct"]), pv(x["full"]["p"]), pv(x["without_2008"]["p"]), y] for n, x, y in (
        ("把 LO 换成国库券", fk["bills_instead_of_LO"], "不通过"), ("只拿一半 LO", fk["half_LO"], "不通过"),
        ("小仓位做空股债（0.16 份，beta 和 TC 一样）", fk["short_6040_at_TC_beta"], "不通过"),
        ("大仓位做空股债（1.07 份，波动 10%；事后加的）", fs, "<b>通过</b>"))]  # fmt: skip

    two = [
        ["1994-03 到 2011-05", "pysystemtrade，82 / 207", pct(w1["TC"]["down_pct"]), pct(w1["LO"]["down_pct"]),
         pct(w1["TC"]["down_pct"] - w1["LO"]["down_pct"]), f"{pct(B['full']['T_pct'])}（p {pv(B['full']['p'])}）",
         f"{pct(A['full']['T_pct'])}（p {pv(A['full']['p'])}）", pct(w1["TC"]["all_pct"])],
        ["2011-08 到 2021-12（事后，看过的年份）", "CME 结算价，34 / 125", pct(seen["TC"]["down_pct"]), pct(seen["LO"]["down_pct"]),
         pct(seen["TC"]["down_pct"] - seen["LO"]["down_pct"]), f"{pct(seen['B']['T_pct'])}（p {pv(seen['B']['p'])}）",
         f"{pct(seen['A']['T_pct'])}（p {pv(seen['A']['p'])}）", pct(seen["TC"]["all_pct"], 2)],
    ]  # fmt: skip

    f = A["full"]
    notation = notation_table([
        ("TC_m", "TC 下标 m", "第 m 个月，趋势加展期的超额收益，已扣成本", "每月 %", f"2008 年 10 月：{pct(100 * tc_)}"),
        ("LO_m", "LO 下标 m", "第 m 个月，商品只做多的超额收益，已扣成本", "每月 %", f"2008 年 10 月：{pct(100 * lo_)}"),
        ("M_m", "M 下标 m", "第 m 个月，60/40 股债代理的收益；小于 0 就是下跌月", "每月 %", f"2008 年 10 月：{pct(100 * m_)}"),
        ("G_m", "G 下标 m", "LO 扣成本之前的收益", "每月 %", f"2008 年 10 月：{pct(100 * (lo_ + cost_))}"),
        ("C_m", "C 下标 m", "LO 当月的交易成本，永远是正数", "每月 %", f"2008 年 10 月：约 {pct(100 * cost_, 2, False)}"),
        ("s", "s", "对照里拿几份 LO，整段固定；负数是做空", "份", f"beta 对齐：{num(s_)}；全放国库券：0"),
        ("L_m(s)", "L 下标 m，括号 s", "对照：拿 s 份 LO，其余放国库券", "每月 %", f"s = {num(s_)} 时，2008 年 10 月：{pct(100 * a_)}"),
        (r"\beta_{TC}", "beta 下标 TC", "股债多涨 1%，TC 平均多涨百分之几", "无", num(J["betas"]["TC_on_6040"]["beta"])),
        (r"\beta_{LO}", "beta 下标 LO", "股债多涨 1%，LO 平均多涨百分之几", "无", num(J["betas"]["LO_on_6040"]["beta"])),
        ("T(s)", "T 括号 s", "下跌月里，TC 比对照平均多赚多少", "每月 %", f"beta 对齐：{pct(f['T_pct'])}"),
        (r"\text{mean}_{M<0}", "mean，下标 M 小于 0", "只在下跌月里取平均", "和输入相同", "207 个月里有 82 个下跌月"),
        (r"\text{mean}_{all}", "mean，下标 all", "在全部月份里取平均", "和输入相同", f"TC 减对照：{pct(f['mean_all_pct'])}"),
        ("a", "a", "回归的常数：股债不涨不跌时，TC 比对照多赚多少", "每月 %", "没有单独用它下结论"),
        ("b", "b", "差值跟着股债走的直线部分；对齐以后约等于 0", "无", "约 0"),
        ("c", "c", "弯曲：股债每多跌 1%，差值额外多赚百分之几", "无", f"{num(f['curvature_c'])}（p {pv(f['p_curvature'])}）"),
        ("e_m", "e 下标 m", "回归解释不了的部分", "每月 %", "几乎全部波动都在这里"),
        ("p", "p", "把月份按 6 个月一块重抽 2,000 次，平均值不大于 0 的比例", "概率", f"beta 对齐：{pv(f['p'])}"),
    ], delim=("$", "$"))  # fmt: skip

    css = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1080px;margin:24px auto;padding:0 16px;color:#222;line-height:1.7}
h1{font-size:24px}h2{font-size:19px;margin-top:34px;border-bottom:1px solid #ddd}table{border-collapse:collapse;font-size:13px;margin:6px 0 4px}
td,th{border:1px solid #ddd;padding:4px 8px;text-align:left}th{background:#f4f4f4}.cap{font-weight:600;margin:16px 0 2px}.note{font-size:12.5px;color:#666}
.verdict{background:#f6f6f2;border-left:4px solid #8c564b;padding:10px 14px}.formula{background:#f8f8f8;padding:4px 12px;overflow-x:auto}"""
    body = f"""
<h1>IDEA-105 是对冲，还是只是少拿了商品？</h1><section id="lead-note" class="note" style="border:1px dashed #bbb;padding:8px 14px;margin:14px 0">主管的读法：留给研究主管填写。</section>
<p class='note'>2026-12-20 · 研究员会话 spare-4 · G178 · 训练期沙盒：不是试验，不计数，没有模拟收益，没有读 2022 年以后的数据。计划 16:51 提交（d36b702f），脚本 16:53 提交，
第一次运行 16:55，修正底仓表后重跑 {when[11:]}（见第 7 节）。</p>
<div class='verdict'><b>结论：不是对冲。</b>按运行前写定的标准，结果是“比少拿商品好，但好在自己赚钱，不是跌得越深护得越多”。
<ul style='margin:6px 0'>
<li><b>1994–2011 年，它赢是因为自己赚钱。</b>股债亏钱的月份里，TC 每月赚 {pct(w1['TC']['down_pct'])}，只做多也没亏（{pct(w1['LO']['down_pct'])}）。把商品换成国库券，反而每月少赚 0.27%。所以原来的 +1.15% 里，没有一分来自“少拿商品”。</li>
<li><b>2011–2021 年，它赢只是因为没拿商品。</b>同样的比较多 2.36%，但 TC 自己是 {pct(seen['TC']['down_pct'])}，全部差距来自只做多亏了 {pct(abs(seen['LO']['down_pct']), 2, False)}。全放国库券也一样好。</li>
<li><b>两段都看不到“跌得越深，赚得越多”。</b></li></ul>
<b>这意味着：</b>别再把 IDEA-105 当对冲来评，应当当收益来源来评。而作为收益来源，它最近看过的十年平均每月 0.00%。</div>

{tbl(["年份", "数据，下跌月 / 全部", "TC 下跌月", "LO 下跌月", "两者之差（原来的规则）", "TC 比国库券", "TC 比 beta 对齐的对照", "TC 全部月份"], two,
     "表 1 · 同一个差距，两种来源（每月平均）",
     "看“TC 比国库券”这一列：第一段是正的，第二段是 0。两段来自两家数据，各算各的，没有拼接。第二段是看到第一段结果之后加的，不参加判定。")}

<h2>1. 怎么比</h2>
<p>原来的规则比的是 TC 和 LO。担心在于：LO 跟着股票跌，谁少拿它谁就赢。所以这次让 TC 和“固定拿 s 份 LO、其余放国库券”比。</p>
<p><b>意外的一点：少拿商品还不够。</b>TC 和股债的 beta 是 {num(J['betas']['TC_on_6040']['beta'])}，LO 是 {num(J['betas']['LO_on_6040']['beta'])}。LO 减到零，beta 也只到 0，到不了负数。
要和 TC 对齐，得<b>做空</b> 0.61 份 LO。因此用两个对照，TC 两个都得赢：</p>
<ul><li><b>beta 对齐：</b>做空 0.61 份 LO。</li><li><b>全放国库券：</b>“少拿”的极限。</li></ul>
<p>TC 其实不是“少拿商品”：它的总仓位是 LO 的 1.16 倍，净仓位接近零（{num(J['exposure']['net']['TC'])} 对 {num(J['exposure']['net']['LO'])}），{100 * J['exposure']['share_of_days_TC_net_short']:.0f}% 的日子是净空头。</p>
{c1}

<h2>2. 赢了对照，赢在哪里</h2>
{tbl(["对照", "拿几份 LO", "下跌月多赚，全段", "去掉 2008 年", "只看 1994–2005", "全部月份多赚", "下跌月额外多赚"], v_rows, "表 3 · TC 减对照（每月平均）",
     "“下跌月额外多赚”= 下跌月多赚减去全部月份多赚，这才是保护。1994–2005 年 LO 对股债的 beta 只有 0.16，要做空 1.34 份才能对齐，所以那一格很不稳。")}
<p>和 beta 对齐的对照比，下跌月每月多赚 {pct(f['T_pct'])}，其中 <b>{pct(f['mean_all_pct'])} 是任何月份都有的</b>，只有 {pct(f['shape_part_pct'])} 是下跌月额外的，而且分不清是不是运气（p {pv(f['p_shape'])}）。</p>
<p class='note'>直觉：一个人每月工资多 1.4 万，下雨天平均多 1.7 万。他不是雨伞，他只是工资高。</p>
<p>和国库券比，额外的部分是 {pct(B['full']['shape_part_pct'])}（p {pv(B['full']['p_shape'])}）。它大多来自 TC 的小负 beta，做空 0.16 份股债就能得到：和那样一个小空头比，额外的部分降到 {pct(J['reference']['TC_minus_short_6040']['shape_part_pct'])}（p {pv(J['reference']['TC_minus_short_6040']['p_shape'])}）。</p>
{tbl(["", "月均", "夏普", "最大回撤", "Calmar", "夏普，去掉 2008", "Calmar，去掉 2008", "夏普，1994–2005", "Calmar，1994–2005"], st_rows, "表 4 · 各自单独拿（月度）",
     "各个对照按自己的大小拿，波动不同，所以最大回撤不能直接比，夏普和 Calmar 可以。这里按月算，图 1 下面的表按日算，所以回撤数字不同。")}

<h2>3. 跌得越深，赚得越多吗？没有看到</h2>
{f2}<div class='note'>图 2 · 把 207 个月按股债涨跌分成五组，每组的平均收益。看绿柱：左边两组比中间高，但第 1 组没有明显高过第 2 组，最右边又翘起来。真正的对冲应该越往左越高。</div>
{tbl(["股债组合", "月数", "股债平均", "TC", "LO", "做空 0.61 份 LO", "TC 减对照（标准误）"], q_rows, "表 5 · 五组的平均（每月）")}
<p>跌得最深的一组，TC 减对照是 {pct(Q[0]['TC_minus_A_pct'])}，比第二组的 {pct(Q[1]['TC_minus_A_pct'])} 还低；涨得最多的一组也有 {pct(Q[4]['TC_minus_A_pct'])}。弯曲是 {num(f['curvature_c'])}（p {pv(f['p_curvature'])}），分不出和 0 的差别。
207 个月里只有 42 个月在最深一组，所以这是“没有看到”，不是“证明没有”。</p>

<h2>4. 是不是碰巧</h2>
<p>把真实的趋势信号整体错开一段时间（至少一年），价格、波动和成本不变，再走一遍同样的流程，共 500 次。信号错了位，就不该有本事。</p>
{f3}<div class='note'>图 3 · 错位信号的成绩分布。绿线是真的 TC，越靠右越难碰巧。</div>
{tbl(["错位的做法", "通过原来的规则", "赢两个对照（p 都不超过 0.10）", "比对照多赚，中位数", "不输给真 TC 的比例", "额外保护不输给真 TC 的比例"], pl_rows, "表 7 · 1,000 个错位的 TC",
     "相邻的错位很像，500 个大约只相当于 30 到 40 个独立样本，所以比例是粗的。")}
<ul><li><b>真信号确实有用：</b>只有 {sh(pt['share_at_or_above_real']['T_A'])} 的错位趋势做得到同样多。</li>
<li><b>赚的钱里约三分之一不靠趋势：</b>趋势错位、只留真展期，中位数仍有 {pct(pt['median']['T_A'])}，{sh(pt['share_pass_A_and_B'])} 能赢两个对照。</li>
<li><b>保护部分很普通：</b>{sh(pt['share_at_or_above_real']['shape_A'])} 的错位趋势有同样多的“额外保护”。</li></ul>

<h2>5. 原来的规则放不放过假对冲</h2>
{tbl(["假对冲", "下跌月比 LO 多赚", "p", "p，去掉 2008", "原来的规则"], fk_rows, "表 8 · 用真实数据试四个假对冲（1994–2011）")}
<p>G176 用模拟说“做空股票几乎总能通过”。真实数据同意，但只限大仓位：它下跌月多赚 {pct(fs['full']['mean_down_pct'])}，其他月份每月亏 {pct(abs(fs['full']['mean_up_pct']), 2, False)}。少拿商品这一类在这段数据里过不了，因为 LO 在普通的下跌月并不亏，只有跌得最深的一组才亏（{pct(Q[0]['LO_pct'])}）。</p>

<h2>6. 放进底仓</h2>
{c2}
{tbl(["商品一腿", "夏普", "最大回撤", "Calmar", "Calmar，去掉 2008", "重抽里 TC 版两样都更好"], bk_rows, f"表 9 · 底仓代理（1994–2011，{J['book_months']} 个月）",
     "“两样”是最大回撤和 Calmar。TC 和 LO 两行和 G163 记录的一致。")}
<p>TC 版最好，也比不拿商品好。但这是收益带来的：同一个 TC 在 2011–2021 年平均收益是零。</p>

<h2>7. 我要更正的，和这些数字的边界</h2>
<ul>
<li><b>更正 G163 和 G174。</b>我写过“好处主要是去掉了 LO 的股票 beta”和“有一部分是必然的，对照组本来就常和股票一起跌”。1994–2011 年的数据不支持。去掉 beta 只解释下跌月和其他月份之差（{pct(w1['TC']['down_minus_up_pct'] - w1['LO']['down_minus_up_pct'])} 里的 {pct(-w1['LO']['down_minus_up_pct'])}），不解释下跌月的 +1.15%。这句话在 2011–2021 年才成立。</li>
<li><b>这不是新证据。</b>想法就是从这些月份挑出来的，所以 +1.66% 偏高。它只回答“是不是少拿商品”，不证明 TC 以后还会赚钱。</li>
<li><b>beta 用全段数据估计</b>，当时的人不知道。p 值已经在每次重抽里重新估计大小；不重新估计的话都小于 0.001。</li>
<li><b>修过一处错误。</b>第一次运行时，底仓表没有去掉开头三个空月，重抽比例错成约 25%，Calmar 也偏低一点。改正后全部重跑，其他数字和判定都没变。</li></ul>

<h2>8. 写法和符号</h2>
<div class='formula'>$$L_m(s) = s\\,G_m - |s|\\,C_m, \\qquad s = \\frac{{\\beta_{{TC}}}}{{\\beta_{{LO}}}} \\ \\text{{(beta 对齐)}} \\quad \\text{{或}} \\quad s = 0 \\ \\text{{(国库券)}}$$
$$T(s) = \\text{{mean}}_{{M<0}}\\,[\\,TC_m - L_m(s)\\,]$$
$$T(s) = \\text{{mean}}_{{all}}\\,[\\,TC_m - L_m(s)\\,] + \\text{{下跌月额外多赚}}$$
$$TC_m - L_m(s) = a + b\\,M_m + c\\,\\max(-M_m, 0) + e_m$$</div>
{notation}
<p><b>运行前写定的标准。</b>(a) 下跌月赢两个对照，全段和去掉 2008 年的 p 都不超过 0.10：<b>做到</b>。(b) 在两种错位里都排前 10%：<b>做到</b>。(c) 底仓的最大回撤和 Calmar 都好过两个对照：<b>做到</b>。
(d) 有保护的形状：<b>没做到</b>。四条全做到才叫对冲；做到前三条，叫“收益来源，不是对冲”。</p>
{tbl(["数字", "种类", "时间", "来源"], [
    ["表 1 第一段、表 3 到 7、表 9", "新运行，真实数据", when, "less_exposure.py → results/less_exposure.json"],
    ["表 1 第二段、表 8 最后一行", "新运行，事后，不参加判定", "2026-12-20", "less_exposure_posthoc.py → results/less_exposure_posthoc.json"],
    ["原来的 +1.15%、G163 的底仓代理", "已记录，这次重算一致", "2026-12-19", "G163，results/rest.json"],
    ["pysystemtrade 期货", "数据，WARN 签收（DX120）", "只读 1993-01 到 2011-05", "19 个商品、SP500、US10"],
    ["CME 结算价", "数据，已签收", "只读到 2021-12", "第一段只用 2010 年的价格换算成本单位"],
  ], "表 10 · 数字从哪来", "没有读预留登记表里的任何一段（RES-001 到 RES-004）。")}
"""  # noqa: E501,E122
    old = PAGE.read_text() if PAGE.exists() else ""
    box = re.search(r'<section id="lead-note" style.*?</section>', old, flags=re.S)
    if box:  # the lead has written in it: keep it
        body = re.sub(r'<section id="lead-note".*?</section>', lambda _: box.group(0), body, flags=re.S)  # fmt: skip
    PAGE.write_text(f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>IDEA-105 是对冲，还是少拿了商品（G178）</title>
<style>{css}</style>{plotly_script()}
<script>window.MathJax={{tex:{{inlineMath:[['$','$']]}}}};</script><script async src='https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js'></script>
</head><body>{body}</body></html>
""")  # fmt: skip
    print(
        "wrote",
        PAGE,
        PAGE.stat().st_size // 1024,
        "KB",
        {"cost": cost_, "np": np.round([tc_, lo_, a_, m_], 4).tolist()},
    )


if __name__ == "__main__":
    main()
