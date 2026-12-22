"""G178 owner page in Chinese: 2026-12-20_IDEA-105_商品趋势加展期_复核.html from the saved results (no new statistic on returns).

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
from scipy.stats import norm

from knowledge.shared.book_chart import BookSpec, book_chart, plotly_script
from knowledge.shared.notation import notation_table

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checks as C  # noqa: E402
import less_exposure as L  # noqa: E402
import signoff_note  # noqa: E402

PAGE = HERE / "2026-12-20_IDEA-105_商品趋势加展期_复核.html"
GREEN, BROWN, BLUE, GREY = "#2ca02c", "#8c564b", "#1f77b4", "#7f7f7f"


NOT_A_BASIS = "不作依据"


def pct(x, n=2, sign=True):
    x = 0.0 if round(x, n) == 0 else x
    sign = sign and x != 0
    return f"{x:{'+' if sign else ''}.{n}f}%".replace("-", "−")


def num(x, n=2):
    x = 0.0 if round(x, n) == 0 else x
    return f"{x:.{n}f}".replace("-", "−")


def pv(x):
    return "小于 0.001" if x < 0.001 else f"{x:.3f}"


def ft(x):
    """t and p by formula."""
    return f"t {num(x['t'], 1)}，p {pv(x['p'])}"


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
    FF = json.loads((HERE / "results/less_exposure_formula.json").read_text())
    F1, FS = FF["first_window"], FF["seen_cme"]
    FV, FR, F10 = F1["versions"], F1["G163_rule"], F1["with_6040_scaled_to_10pct"]
    fa, need = FV["A"]["full"], F1["months_needed_one_sided_10pct"]
    when_f = FF["run_at"][:16].replace("T", " ")
    d = pd.read_csv(
        HERE / "results/less_exposure_daily.csv.gz", index_col=0, parse_dates=True
    )
    pl = pd.read_csv(HERE / "results/less_exposure_placebo.csv")
    V, A = J["versions"], J["versions"]["A"]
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
        fig_label="图 4", table_label="表 10", include_style=False,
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
                               "xanchor": "left", "xshift": 6, "font": {"color": "#333"}},
                              {"xref": "paper", "x": 0.02, "yref": "paper", "y": 0.95, "text": "信号被平移过，不作结论的依据", "showarrow": False,
                               "xanchor": "left", "font": {"color": "#b22222", "size": 15}}]})  # fmt: skip
    pt, pa = J["placebo"]["P-trend"], J["placebo"]["P-all"]
    sh = lambda x: f"{100 * x:.1f}%".replace(".0%", "%")  # noqa: E731
    pl_rows = [[n, sh(x["share_pass_G163_rule"]), sh(x["share_pass_A_and_B"]), pct(x["median"]["T_A"]),
                sh(x["share_at_or_above_real"]["T_A"]), sh(x["share_at_or_above_real"]["shape_A"])]
               for n, x in (("只有趋势错位（展期是真的）", pt), ("趋势和展期都错位（没有任何时机信息）", pa))]  # fmt: skip

    def vrow(name, v):
        f, e, y = (FV[v][w] for w in ("full", "without_2008", "1994_2005"))
        return [name, num(f["size"]), *(f"{pct(q['down']['value'])}（{ft(q['down'])}）" for q in (f, e, y)), pct(f["all"]["value"]),
                f"{pct(f['extra_in_down']['value'])}（{ft(f['extra_in_down'])}）"]  # fmt: skip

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
    frow = lambda n, k, old, y: [n, pct(FR[k]["full"]["down"]["value"]), ft(FR[k]["full"]["down"]), ft(FR[k]["without_2008"]["down"]),  # noqa: E731
                                 pv(old["full"]["p"]), y]  # fmt: skip
    bl = FS["cme_6040"]["bills_minus_LO"]["down"]
    fk_rows = [
        frow("把 LO 换成国库券", "bills_minus_LO", fk["bills_instead_of_LO"], "不通过"),
        frow("只拿一半 LO", "half_LO_minus_LO", fk["half_LO"], "不通过"),
        frow("小仓位做空股债（0.16 份，beta 和 TC 一样）", "small_short_minus_LO", fk["short_6040_at_TC_beta"], "不通过"),
        frow("大仓位做空股债（1.07 份，波动 10%；事后加的）", "big_short_minus_LO", fs, "<b>通过</b>"),
        ["把 LO 换成国库券，<b>2011–2021 年</b>（事后，不参加判定）", pct(bl["value"]), ft(bl), "—", "没有算", "<b>通过</b>"]]  # fmt: skip
    # formula beside resampled, for every number that decides something
    V2 = {"full": "全段", "without_2008": "去掉 2008 年", "1994_2005": "1994–2005"}
    both = lambda n, x, p, unit=1: [n, pct(x["value"]) if unit else num(x["value"]), num(x["t"]), pv(x["p"]),  # noqa: E731
                                    f"{pct(x['ci90'][0])} 到 {pct(x['ci90'][1])}" if unit else f"{num(x['ci90'][0])} 到 {num(x['ci90'][1])}", pv(p)]  # fmt: skip
    g163 = J["G163_rule"]
    cmp_rows = [
        both("TC 减 LO，下跌月，全段（原来的规则）", FR["TC_minus_LO"]["full"]["down"], g163["p"])
    ]
    for v, n in (("A", "TC 减 beta 对齐的对照"), ("B", "TC 减国库券")):
        cmp_rows += [both(f"{n}，下跌月，{V2[w]}", FV[v][w]["down"], V[v][w]["p"]) for w in V2]  # fmt: skip
    for v, n in (("A", "beta 对齐的对照"), ("B", "国库券")):
        cmp_rows.append(both(f"<b>下跌月额外多赚</b>，比{n}，全段", FV[v]["full"]["extra_in_down"], V[v]["full"]["p_shape"]))  # fmt: skip
    cmp_rows.append(both("弯曲 c，比 beta 对齐的对照，全段", fa["curvature"], V["A"]["full"]["p_curvature"], 0))  # fmt: skip
    x10 = F10["A"]["full"]["extra_in_down"]
    cmp_rows.append(both("<b>下跌月额外多赚</b>，比 beta 对齐的对照，但股债先调到 10% 波动（事后）", x10, 1.0)[:-1] + ["没有算"])  # fmt: skip
    ex = fa["extra_in_down"]

    two = [
        ["1994-03 到 2011-05", "pysystemtrade，82 / 207", pct(w1["TC"]["down_pct"]), pct(w1["LO"]["down_pct"]),
         pct(w1["TC"]["down_pct"] - w1["LO"]["down_pct"]), f"{pct(FV['B']['full']['down']['value'])}（{ft(FV['B']['full']['down'])}）",
         f"{pct(fa['down']['value'])}（{ft(fa['down'])}）", pct(w1["TC"]["all_pct"])],
        *[[lab, data, pct(q["TC"]["down_pct"]), pct(q["LO"]["down_pct"]), pct(q["TC"]["down_pct"] - q["LO"]["down_pct"]),
           f"{pct(q['B']['T_pct'])}（{ft(z['B']['down'])}）", f"{pct(q['A']['T_pct'])}（{ft(z['A']['down'])}）", pct(q["TC"]["all_pct"])]
          for lab, data, q, z in (
              ("2011-08 到 2021-12（<b>事后，不参加判定</b>）", "CME 结算价，34 / 125", seen, FS["cme_6040"]),
              ("同上，下跌月改成<b>底仓 R1 亏钱的月份</b>（事后，不参加判定）", "CME 结算价，56 / 125", P["seen_cme"]["R1"], FS["R1"]))],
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
        ("c", "c", "弯曲：股债每多跌 1%，差值额外多赚百分之几", "无", f"{num(fa['curvature']['value'])}（{ft(fa['curvature'])}）"),
        ("e_m", "e 下标 m", "回归解释不了的部分", "每月 %", "几乎全部波动都在这里"),
        (r"\hat\theta", "theta 帽", "要检验的那个平均数，例如下跌月多赚多少", "每月 %", f"beta 对齐：{pct(fa['down']['value'])}"),
        (r"\psi_m", "psi 下标 m", "第 m 个月把这个平均数往上或往下推了多少；全部加起来是 0", "%", f"2008 年 10 月：{pct(F1['contribution_2008_10_pct'], 1)}，beta 对齐"),
        ("k", "k", "两个月之间隔几个月，最多看 5 个月", "个月", "1 到 5"),
        ("N", "N", "一共多少个月", "个月", "207"),
        (r"\mathrm{se}", "标准误", "这个平均数靠碰巧会晃多少", "每月 %", f"{num(fa['down']['se'])}%"),
        ("t", "t", "平均数是标准误的几倍", "倍", f"{num(fa['down']['value'])} ÷ {num(fa['down']['se'])} = {num(fa['down']['t'])}"),
        (r"\Phi", "phi，正态累积概率", "标准正态数小于某个值的概率", "0 到 1", f"Φ({num(fa['down']['t'])}) = {norm.cdf(fa['down']['t']):.3f}"),
        ("p", "p", "真实差别是 0 时，碰巧做到这么好的概率", "概率", f"beta 对齐：{pv(fa['down']['p'])}"),
        (r"\delta", "delta", "假设真实的额外保护有多大", "每月 %", f"{num(ex['value'])}%，就是看到的数"),
        ("z_w", "z 下标 w", "想有 w 的把握看清时要加的倍数", "倍", "一半把握：0；八成把握：0.84"),
        ("n", "n", "要多少个月才看得清", "个月", f"一半把握：{need['true_extra_0.282']['half_the_time']['months']}"),
    ], delim=("$", "$"))  # fmt: skip

    css = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1080px;margin:24px auto;padding:0 16px;color:#222;line-height:1.7}
h1{font-size:24px}h2{font-size:19px;margin-top:34px;border-bottom:1px solid #ddd}table{border-collapse:collapse;font-size:13px;margin:6px 0 4px}
td,th{border:1px solid #ddd;padding:4px 8px;text-align:left}th{background:#f4f4f4}.cap{font-weight:600;margin:16px 0 2px}.note{font-size:12.5px;color:#666}
.verdict{background:#f6f6f2;border-left:4px solid #8c564b;padding:10px 14px}.formula{background:#f8f8f8;padding:4px 12px;overflow-x:auto}"""
    body = f"""
<h1>IDEA-105 是对冲，还是只是少拿了商品？</h1><section id="lead-note" class="note" style="border:1px dashed #bbb;padding:8px 14px;margin:14px 0">主管的读法：留给研究主管填写。</section>
<p class='note'>2026-12-20 · 研究员会话 spare-4 · G178 · 训练期沙盒：不是试验，不计数，没有模拟收益，没有读 2022 年以后的数据。计划 16:51 提交（d36b702f），脚本 16:53 提交，
第一次运行 16:55，修正底仓表后重跑 {when[11:]}（见第 7 节）。<b>独立检查 G182 之后改过文字</b>：t 和 p 改用公式算（{when_f[11:]}），重抽和平移信号的数字一律标明“{NOT_A_BASIS}”。原来的数字没有变。</p>
<div class='verdict'><b>结论：没有看到对冲的形状。</b>1994–2011 年，TC 比少拿商品好，但主要是因为它平时就赚得多。
<ul style='margin:6px 0'>
<li><b>赢在哪里（1994–2011 年）。</b>股债亏钱的月份里，TC 每月赚 {pct(w1['TC']['down_pct'])}（{ft(FV['B']['full']['down'])}），比 beta 对齐的对照多 {pct(fa['down']['value'])}（{ft(fa['down'])}）。其中 {pct(fa['all']['value'])} 是任何月份都有的。只做多也没亏（{pct(w1['LO']['down_pct'])}），所以原来的 +1.15% 里没有一分来自“少拿商品”。</li>
<li><b>额外的保护看不清。</b>下跌月额外多赚 {pct(ex['value'])}（{ft(ex)}），90% 区间是 {pct(ex['ci90'][0])} 到 {pct(ex['ci90'][1])}。这是“没有看到”，不是“证明没有”。就算真有 {pct(ex['value'], 2, False)}，也要约 {need['true_extra_0.282']['half_the_time']['years']:.0f} 年数据才有一半机会看清，我们有 17 年。</li>
<li><b>这一条对算法敏感（事后）。</b>把股债组合先调到 10% 波动再对齐 beta，额外部分变成 {pct(x10['value'])}（{ft(x10)}），就过了 10% 的线；不过跌得最深的一组仍然不比第二组高（{pct(F10['A_quintiles_pct'][0])} 对 {pct(F10['A_quintiles_pct'][1])}）。计划写的是不调，所以判定不改。</li>
<li><b>2011–2021 年（事后，不参加判定）：</b>同样的比较多 2.36%，但 TC 自己是 {pct(seen['TC']['down_pct'])}，差距全部来自只做多亏了 {pct(abs(seen['LO']['down_pct']), 2, False)}。换成底仓 R1 亏钱的月份，TC 每月<b>亏 {pct(abs(P['seen_cme']['R1']['TC']['down_pct']), 2, False)}</b>（{ft(FS['R1']['B']['down'])}）。</li>
<li><b>还缺一条证据。</b>“是不是配方碰巧”这一条，目前只有平移信号的数字，{NOT_A_BASIS}（第 4 节）。</li></ul>
<b>这意味着：</b>现在没有依据把 IDEA-105 当对冲来评，应当当收益来源来评。</div>

{tbl(["年份", "数据，下跌月 / 全部", "TC 下跌月", "LO 下跌月", "两者之差（原来的规则）", "TC 比国库券", "TC 比 beta 对齐的对照", "TC 全部月份"], two,
     "表 1 · 同一个差距，两种来源（每月平均；t 和 p 用公式算）",
     "看“TC 比国库券”这一列：第一段明显是正的，第二段是 0，第三行是负的。两段来自两家数据，各算各的，没有拼接。后两行是看到第一段结果之后加的，不参加判定。"
     "底仓 R1 自己就拿着商品，所以它亏钱的月份里商品本来就容易跌。")}

<h2>1. 怎么比</h2>
<p>原来的规则比的是 TC 和 LO。担心在于：LO 跟着股票跌，谁少拿它谁就赢。所以这次让 TC 和“固定拿 s 份 LO、其余放国库券”比。</p>
<p><b>意外的一点：少拿商品还不够。</b>TC 和股债的 beta 是 {num(J['betas']['TC_on_6040']['beta'])}，LO 是 {num(J['betas']['LO_on_6040']['beta'])}。LO 减到零，beta 也只到 0，到不了负数。
要和 TC 对齐，得<b>做空</b> 0.61 份 LO。因此用两个对照，TC 两个都得赢：</p>
<ul><li><b>beta 对齐：</b>做空 0.61 份 LO。</li><li><b>全放国库券：</b>“少拿”的极限。</li></ul>
<p>TC 其实不是“少拿商品”：它的总仓位是 LO 的 1.16 倍，净仓位接近零（{num(J['exposure']['net']['TC'])} 对 {num(J['exposure']['net']['LO'])}），{100 * J['exposure']['share_of_days_TC_net_short']:.0f}% 的日子是净空头。</p>
{c1}

<h2>2. 赢了对照，赢在哪里</h2>
{tbl(["对照", "拿几份 LO", "下跌月多赚，全段", "去掉 2008 年", "只看 1994–2005", "全部月份多赚", "下跌月额外多赚"], v_rows, "表 3 · TC 减对照（每月平均；t 和 p 用公式算）",
     "“下跌月额外多赚”= 下跌月多赚减去全部月份多赚，这才是保护。1994–2005 年 LO 对股债的 beta 只有 0.16，要做空 1.34 份才能对齐，所以那一格很不稳。")}
<p>和 beta 对齐的对照比，下跌月每月多赚 {pct(fa['down']['value'])}，其中 <b>{pct(fa['all']['value'])} 是任何月份都有的</b>（{ft(fa['all'])}），只有 {pct(ex['value'])} 是下跌月额外的，分不清是不是运气（{ft(ex)}）。</p>
<p class='note'>直觉：一个人每月工资多 1.4 万，下雨天平均多 1.7 万。看得出他工资高，看不出他是不是雨伞。</p>
<p>和国库券比，额外的部分是 {pct(FV['B']['full']['extra_in_down']['value'])}（{ft(FV['B']['full']['extra_in_down'])}）。它大多来自 TC 的小负 beta，做空 0.16 份股债就能得到：和那样一个小空头比，额外的部分降到 {pct(FV['S']['full']['extra_in_down']['value'])}（{ft(FV['S']['full']['extra_in_down'])}）。</p>
{tbl(["比什么（每月）", "数值", "t，公式", "p，公式", "90% 区间，公式", f"p，重抽（{NOT_A_BASIS}）"], cmp_rows, "表 4 · 公式和重抽并排",
     "结论只看公式的几列。直觉：t 就是“多赚的钱是它碰巧会晃动的幅度的几倍”，1.3 倍大约对应 10% 的线。两种算法在 10% 的线上结论都一样。"
     "这些公式数字由独立检查 G182（研究员会话 rf-team-g160-bond-state）先算，我用另一套写法从头重算，88 个能对上的数全部一致。最后一行是事后看的：它说明“没有看到”这句话不牢。")}
{tbl(["", "月均", "夏普", "最大回撤", "Calmar", "夏普，去掉 2008", "Calmar，去掉 2008", "夏普，1994–2005", "Calmar，1994–2005"], st_rows, "表 5 · 各自单独拿（月度）",
     "各个对照按自己的大小拿，波动不同，所以最大回撤不能直接比，夏普和 Calmar 可以。这里按月算，图 1 下面的表按日算，所以回撤数字不同。")}

<h2>3. 跌得越深，赚得越多吗？没有看到</h2>
{f2}<div class='note'>图 2 · 把 207 个月按股债涨跌分成五组，每组的平均收益。看绿柱：左边两组比中间高，但第 1 组没有明显高过第 2 组，最右边又翘起来。真正的对冲应该越往左越高。</div>
{tbl(["股债组合", "月数", "股债平均", "TC", "LO", "做空 0.61 份 LO", "TC 减对照（标准误）"], q_rows, "表 6 · 五组的平均（每月）")}
<p>跌得最深的一组，TC 减对照是 {pct(Q[0]['TC_minus_A_pct'])}，比第二组的 {pct(Q[1]['TC_minus_A_pct'])} 还低；涨得最多的一组也有 {pct(Q[4]['TC_minus_A_pct'])}。弯曲是 {num(fa['curvature']['value'])}（{ft(fa['curvature'])}），分不出和 0 的差别。</p>
<p><b>这是“没有看到”，不是“证明没有”。</b>要看清楚需要多长的数据，用第 8 节的公式算：</p>
{tbl(["假设真实的额外保护是每月", "一半机会看清", "八成机会看清", "我们有"],
     [[lab, *(f"{need[k][q]['months']} 个月（{need[k][q]['years']:.0f} 年）" for q in ("half_the_time", "80pct")), "207 个月（17 年）"]
      for lab, k in ((f"{pct(ex['value'], 2, False)}，就是看到的数", "true_extra_0.282"), ("0.50%，计划里写的大小", "true_extra_0.5"))],
     "表 7 · 要多少年才看得清", "“看清”是指单边 p 不超过 0.10。假设以后的月份和这 207 个月一样晃。")}

<h2>4. 是不是碰巧：还没有能用的答案</h2>
<p><b>这一节的数字都{NOT_A_BASIS}。</b>做法是把真实的趋势信号整体错开一段时间（至少一年），价格、波动和成本不变，再走一遍同样的流程，共 500 次。信号被平移过，就不是真实发生的交易，按 DX155 不能支持结论。</p>
<ul><li><b>所以计划里的 (b)“不是配方碰巧”，现在没有真实数据的支持。</b>它既不算做到，也不算没做到。</li>
<li><b>这类对照以后能不能用，是等您定的问题</b>（方法章程阅读页里的待定问题 O4，PR 360）。</li>
<li><b>有一个只用真实数据的替代办法，还没有跑：</b>每个市场都按 TC 自己的平均仓位一直拿着，看择时多带来多少。这是 G182 的建议。</li></ul>
<p>下面的图和表只留作记录。</p>
{f3}<div class='note'>图 3 · 错位信号的成绩分布（{NOT_A_BASIS}）。绿线是真的 TC。</div>
{tbl(["错位的做法", "通过原来的规则", "赢两个对照（p 都不超过 0.10）", "比对照多赚，中位数", "不输给真 TC 的比例", "额外保护不输给真 TC 的比例"], pl_rows, f"表 8 · 1,000 个错位的 TC（{NOT_A_BASIS}，只留作记录）",
     "表里的“通过”和“p”也是重抽算的。相邻的错位很像，500 个大约只相当于 30 到 40 个独立样本。")}

<h2>5. 原来的规则放不放过假对冲</h2>
{tbl(["假对冲", "下跌月比 LO 多赚", "公式，全段", "公式，去掉 2008", f"p，重抽（{NOT_A_BASIS}）", "原来的规则"], fk_rows, "表 9 · 用真实数据试假对冲（前四行 1994–2011）")}
<ul><li><b>大仓位做空能骗过它。</b>1.07 份的股债空头下跌月比 LO 多赚 {pct(FR['big_short_minus_LO']['full']['down']['value'])}，可是长期亏钱：和现金比，下跌月赚 {pct(FR['big_short_against_cash']['full']['down']['value'])}（t {num(FR['big_short_against_cash']['full']['down']['t'], 1)}），全部月份平均每月亏 {pct(abs(FR['big_short_against_cash']['full']['all']['value']), 2, False)}。</li>
<li><b>少拿商品能不能骗过它，要看年份。</b>1994–2011 年不能，因为 LO 在普通的下跌月并不亏，只有跌得最深的一组才亏（{pct(Q[0]['LO_pct'])}）。2011–2021 年能（事后）：LO 下跌月每月亏 {pct(abs(seen['LO']['down_pct']), 2, False)}，什么都不拿就赢了。</li></ul>
<p>所以前一段挡住了它，是那段年份的运气，不是规则的本事。</p>

<h2>6. 放进底仓</h2>
{c2}
{tbl(["商品一腿", "夏普", "最大回撤", "Calmar", "Calmar，去掉 2008", f"重抽里 TC 版两样都更好（{NOT_A_BASIS}）"], bk_rows, f"表 11 · 底仓代理（1994–2011，{J['book_months']} 个月）",
     "“两样”是最大回撤和 Calmar。TC 和 LO 两行和 G163 记录的一致。")}
<p>TC 版最好，也比不拿商品好。这只是一段历史，没有误差可算。好处是收益带来的：同一个 TC 在 2011–2021 年（事后，不参加判定）平均收益是零。</p>

<h2>7. 我要更正的，和这些数字的边界</h2>
<ul>
<li><b>更正 G163 和 G174。</b>我写过“好处主要是去掉了 LO 的股票 beta”和“有一部分是必然的，对照组本来就常和股票一起跌”。1994–2011 年的数据不支持。去掉 beta 只解释下跌月和其他月份之差（{pct(w1['TC']['down_minus_up_pct'] - w1['LO']['down_minus_up_pct'])} 里的 {pct(-w1['LO']['down_minus_up_pct'])}），不解释下跌月的 +1.15%。2011–2021 年的数据才和那句话一致（事后，不参加判定）。</li>
<li><b>这不是新证据。</b>想法就是从这些月份挑出来的，所以 +1.66% 偏高。它只回答“是不是少拿商品”，不证明 TC 以后还会赚钱。</li>
<li><b>beta 用全段数据估计</b>，当时的人不知道。对齐的大小 {num(fa['size'])} 也只是估计，公式的误差已经把这一点算进去。</li>
<li><b>修过一处错误。</b>第一次运行时没有去掉开头三个空月，底仓表最后一列错成约 25%，Calmar 也偏低一点。改正后全部重跑，其他数字和判定都没变。</li></ul>

<h2>8. 写法和符号</h2>
<p>前四行是比什么，后三行是误差、p 和要多少个月。</p>
<div class='formula'>$$L_m(s) = s\\,G_m - |s|\\,C_m, \\qquad s = \\frac{{\\beta_{{TC}}}}{{\\beta_{{LO}}}} \\ \\text{{(beta 对齐)}} \\quad \\text{{或}} \\quad s = 0 \\ \\text{{(国库券)}}$$
$$T(s) = \\text{{mean}}_{{M<0}}\\,[\\,TC_m - L_m(s)\\,]$$
$$T(s) = \\text{{mean}}_{{all}}\\,[\\,TC_m - L_m(s)\\,] + \\text{{下跌月额外多赚}}$$
$$TC_m - L_m(s) = a + b\\,M_m + c\\,\\max(-M_m, 0) + e_m$$
$$\\mathrm{{se}}^2 = \\frac{{1}}{{N^2}}\\Big[\\sum_m \\psi_m^2 + 2\\sum_{{k=1}}^{{5}}\\big(1-\\tfrac{{k}}{{6}}\\big)\\sum_m \\psi_m\\psi_{{m-k}}\\Big]$$
$$t = \\frac{{\\hat\\theta}}{{\\mathrm{{se}}}}, \\qquad p = 1 - \\Phi(t)$$
$$n = N\\Big(\\frac{{(1.28 + z_w)\\,\\mathrm{{se}}}}{{\\delta}}\\Big)^2$$</div>
{notation}
<p><b>运行前写定的标准，按今天能用的数字读。</b></p>
<ul><li>(a) 下跌月赢两个对照，全段和去掉 2008 年的 p 都不超过 0.10：<b>做到</b>，公式的 p 最大是 {pv(max(FV[v][w]['down']['p'] for v in 'AB' for w in ('full', 'without_2008')))}。</li>
<li>(b) 不是配方碰巧：<b>现在判不了</b>。运行时按平移信号算是做到，但那种数字{NOT_A_BASIS}。</li>
<li>(c) 底仓的最大回撤和 Calmar 都好过两个对照：<b>做到</b>，只有一段历史。</li>
<li>(d) 有保护的形状：<b>没看到</b>。</li></ul>
<p>计划里“收益来源，不是对冲”这个名字要 (a)(b)(c) 都做到，它是运行当时的判定。严格按今天的规则，(b) 没补上之前，计划里对应的是“分不清”，缺的就是 (b)。公式的误差是看过结果之后才换上去的，(a) 和 (d) 的判定没有因此改变。</p>
{tbl(["数字", "种类", "时间", "来源"], [
    ["表 1 第一行、表 5、表 6、表 11 的平均数、夏普、回撤", "新运行，真实数据", when, "less_exposure.py → results/less_exposure.json"],
    ["所有的 t、公式 p、90% 区间、表 7", "事后重算，真实数据加公式", when_f, "less_exposure_formula.py → results/less_exposure_formula.json；G182 先算，两边一致"],
    [f"重抽的 p、表 8、图 3、表 11 最后一列（{NOT_A_BASIS}）", "新运行，重抽或平移信号", when, "less_exposure.py → results/less_exposure.json"],
    ["表 1 后两行、表 9 最后两行", "新运行，事后，不参加判定", "2026-12-20", "less_exposure_posthoc.py → results/less_exposure_posthoc.json"],
    ["原来的 +1.15%、G163 的底仓代理", "已记录，这次重算一致", "2026-12-19", "G163，results/rest.json"],
    ["pysystemtrade 期货", "数据，WARN 签收（DX120）", "只读 1993-01 到 2011-05", "19 个商品、SP500、US10"],
    ["CME 结算价", "数据，已签收", "只读到 2021-12", "第一段只用 2010 年的价格换算成本单位"],
  ], "表 12 · 数字从哪来", "没有读预留登记表里的任何一段（RES-001 到 RES-004）。")}
"""  # noqa: E501,E122
    old = PAGE.read_text() if PAGE.exists() else ""
    box = re.search(r'<section id="lead-note" style.*?</section>', old, flags=re.S)
    if box:  # the lead has written in it: keep it
        body = re.sub(r'<section id="lead-note".*?</section>', lambda _: box.group(0), body, flags=re.S)  # fmt: skip
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>IDEA-105 是对冲，还是少拿了商品（G178）</title>
<style>{css}</style>{plotly_script()}
<script>window.MathJax={{tex:{{inlineMath:[['$','$']]}}}};</script><script async src='https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js'></script>
</head><body>{body}</body></html>
"""  # fmt: skip
    PAGE.write_text(signoff_note.add(page, "G178"))
    print(
        "wrote",
        PAGE,
        PAGE.stat().st_size // 1024,
        "KB",
        {"cost": cost_, "np": np.round([tc_, lo_, a_, m_], 4).tolist()},
    )


if __name__ == "__main__":
    main()
