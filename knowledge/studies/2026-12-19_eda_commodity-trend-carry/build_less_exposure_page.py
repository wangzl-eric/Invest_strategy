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
from knowledge.shared.table_fold import fold, short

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
        "TC": BookSpec("M-126 商品趋势+展期（跟趋势）", "19 个商品期货，按趋势和展期做多或做空，调到 10% 波动", GREEN, main=True, excess=True,
                       holds="19 个商品期货", differs="能做空"),
        "LO": BookSpec("M-125 商品只做多", "同样的品种、成本和缩放，一直做多", BROWN, dash="dash", excess=True, holds="19 个商品期货",
                       differs="只做多"),
        "A": BookSpec("M-135 做空 0.61 份商品只做多（替身）", "做空 0.61 份只做多，其余放国库券；对股债的敏感度和跟趋势一样", BLUE, dash="dot",
                      excess=True, holds="商品空头、国库券", differs="固定大小，没有择时"),
    }  # fmt: skip
    c1 = book_chart(
        d[list(specs1)].dropna(), specs1,
        marks=[("1997-07-01", "亚洲危机"), ("2000-09-01", "股市熊市"), ("2003-01-02", "商品牛市"), ("2008-07-01", "金融危机")],
        presets=[("全程", "1994-03-01"), ("2006 年起", "2006-01-03")], element_id="c1", fig_label="图 1", table_label="表 2",
        caption="1994-03-01 至 2011-05-31，每天，同一家数据。都是扣了成本的超额收益（不含国库券利息）。"
                "第二个替身“全放国库券”在图里就是 1.0 的水平线，所以没有另画。",
    )  # fmt: skip
    specs2 = {
        "BB_TC": BookSpec("M-131 简化版底仓：股、债、商品趋势+展期", "三腿各调到 10% 再等权，整体调到 10%", GREEN, main=True, excess=True),
        "BB_LO": BookSpec("M-130 简化版底仓：股、债、商品只做多", "同上，商品一腿是 LO", BROWN, dash="dash", excess=True),
        "BB_B": BookSpec("M-136 简化版底仓：股、债，商品一腿换成国库券", "同上，不拿商品", GREY, dash="dot", excess=True),
        "BB_A": BookSpec("M-137 简化版底仓：股、债，商品一腿换成做空 0.61 份商品", "同上，商品一腿是 股债敏感度一样的替身", BLUE, dash="dot", excess=True),
    }  # fmt: skip
    c2 = book_chart(
        d[list(specs2)].dropna(), specs2, presets=[("全程", "1994-06-01"), ("2006 年起", "2006-01-03")], element_id="c2",
        fig_label="图 4", table_label="表 10", include_style=False,
        caption="简化版底仓：标普 500、10 年国债、商品，三份等风险，整本调到 10% 波动。只换商品那一份。用了每天的价格，旧数。",
    )  # fmt: skip

    Q = J["quintiles"]
    qx = [f"第 {q['quintile']} 组<br>股债平均 {pct(q['m6040_pct'], 1)}" for q in Q]
    bar = lambda n, k, c: {"type": "bar", "name": n, "x": qx, "y": [q[k] for q in Q], "marker": {"color": c},  # noqa: E731
                           "hovertemplate": n + "：%{y:.2f}% / 月<extra></extra>"}  # fmt: skip
    f2 = fig("f2", [bar("跟趋势（趋势加展期）", "TC_pct", GREEN), bar("只做多", "LO_pct", BROWN), bar("做空 0.61 份只做多", "A_pct", BLUE)],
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
              "annotations": [{"x": real, "yref": "paper", "y": 0.95, "text": f"真的跟趋势：{pct(real)}", "showarrow": False,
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

    v_rows = [vrow("<b>股债敏感度一样的替身（判断用）</b>", "A"), vrow("<b>全放国库券（判断用）</b>", "B"), vrow("对齐总仓位", "C"),
              vrow("对齐净仓位", "D"), vrow("对齐下跌月的敏感度", "E")]  # fmt: skip
    S, S8, S5 = J["stats"]["full"], J["stats"]["without_2008"], J["stats"]["1994_2005"]
    st_rows = [[n, pct(S[k]["mean_pct"]), num(S[k]["sharpe"]), pct(S[k]["maxdd_pct"], 1), num(S[k]["calmar"]), num(S8[k]["sharpe"]),
                num(S8[k]["calmar"]), num(S5[k]["sharpe"]), num(S5[k]["calmar"])]
               for n, k in (("跟趋势（趋势加展期）", "TC"), ("只做多", "LO"), ("做空 0.61 份只做多（敏感度对齐）", "A"),
                            ("1.16 份只做多（总仓位对齐）", "C"), ("做空 0.08 份只做多（净仓位对齐）", "D"))]  # fmt: skip
    st_rows.insert(2, ["全放国库券", "0", "无", "0", "无", "无", "无", "无", "无"])
    bk, bt = J["books"], J["book_TC_better_share_of_draws"]
    bk_rows = [[n, num(bk[k]["full"]["sharpe"]), pct(bk[k]["full"]["maxdd_pct"], 1), num(bk[k]["full"]["calmar"]),
                num(bk[k]["without_2008"]["calmar"]), "—" if k == "TC" else f"{100 * bt[k]['share_draws_both']:.0f}%"]
               for n, k in (("跟趋势（趋势加展期）", "TC"), ("只做多", "LO"), ("国库券（不拿商品）", "B"), ("做空 0.61 份只做多", "A"))]  # fmt: skip
    fk, fs = J["fake_hedges_in_G163_rule"], w1["full_size_short_6040"]
    frow = lambda n, k, old, y: [n, pct(FR[k]["full"]["down"]["value"]), ft(FR[k]["full"]["down"]), ft(FR[k]["without_2008"]["down"]),  # noqa: E731
                                 pv(old["full"]["p"]), y]  # fmt: skip
    bl = FS["cme_6040"]["bills_minus_LO"]["down"]
    fk_rows = [
        frow("把只做多换成国库券", "bills_minus_LO", fk["bills_instead_of_LO"], "没过线"),
        frow("只拿一半只做多", "half_LO_minus_LO", fk["half_LO"], "没过线"),
        frow("小仓位做空股债（0.16 份，敏感度和跟趋势一样）", "small_short_minus_LO", fk["short_6040_at_TC_beta"], "没过线"),
        frow("大仓位做空股债（1.07 份，波动 10%；事后加的）", "big_short_minus_LO", fs, "<b>过线</b>"),
        ["把只做多换成国库券，<b>2011–2021 年</b>（事后，不参加判断）", pct(bl["value"]), ft(bl), "—", "没有算", "<b>过线</b>"]]  # fmt: skip
    # formula beside resampled, for every number that decides something
    V2 = {"full": "全段", "without_2008": "去掉 2008 年", "1994_2005": "1994–2005"}
    both = lambda n, x, p, unit=1: [n, pct(x["value"]) if unit else num(x["value"]), num(x["t"]), pv(x["p"]),  # noqa: E731
                                    f"{pct(x['ci90'][0])} 到 {pct(x['ci90'][1])}" if unit else f"{num(x['ci90'][0])} 到 {num(x['ci90'][1])}", pv(p)]  # fmt: skip
    g163 = J["G163_rule"]
    cmp_rows = [
        both("跟趋势减只做多，下跌月，全段（原来的规则）", FR["TC_minus_LO"]["full"]["down"], g163["p"])
    ]
    for v, n in (("A", "跟趋势减股债敏感度一样的替身"), ("B", "跟趋势减国库券")):
        cmp_rows += [both(f"{n}，下跌月，{V2[w]}", FV[v][w]["down"], V[v][w]["p"]) for w in V2]  # fmt: skip
    for v, n in (("A", "股债敏感度一样的替身"), ("B", "国库券")):
        cmp_rows.append(both(f"<b>下跌月额外多赚</b>，比{n}，全段", FV[v]["full"]["extra_in_down"], V[v]["full"]["p_shape"]))  # fmt: skip
    cmp_rows.append(both("跌得越深赚得越多，比股债敏感度一样的替身，全段", fa["curvature"], V["A"]["full"]["p_curvature"], 0))  # fmt: skip
    x10 = F10["A"]["full"]["extra_in_down"]
    cmp_rows.append(both("<b>下跌月额外多赚</b>，比股债敏感度一样的替身，但股债先调到 10% 波动（事后）", x10, 1.0)[:-1] + ["没有算"])  # fmt: skip
    ex = fa["extra_in_down"]

    two = [
        ["1994-03 到 2011-05", "pysystemtrade，82 / 207", pct(w1["TC"]["down_pct"]), pct(w1["LO"]["down_pct"]),
         pct(w1["TC"]["down_pct"] - w1["LO"]["down_pct"]), f"{pct(FV['B']['full']['down']['value'])}（{ft(FV['B']['full']['down'])}）",
         f"{pct(fa['down']['value'])}（{ft(fa['down'])}）", pct(w1["TC"]["all_pct"])],
        *[[lab, data, pct(q["TC"]["down_pct"]), pct(q["LO"]["down_pct"]), pct(q["TC"]["down_pct"] - q["LO"]["down_pct"]),
           f"{pct(q['B']['T_pct'])}（{ft(z['B']['down'])}）", f"{pct(q['A']['T_pct'])}（{ft(z['A']['down'])}）", pct(q["TC"]["all_pct"])]
          for lab, data, q, z in (
              ("2011-08 到 2021-12（<b>事后，不参加判断</b>）", "CME 结算价，34 / 125", seen, FS["cme_6040"]),
              ("同上，下跌月改成<b>底仓亏钱的月份</b>（事后，不参加判断）", "CME 结算价，56 / 125", P["seen_cme"]["R1"], FS["R1"]))],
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
    part_1 = short(
        tbl(
            [
                "年份",
                "数据，下跌月 / 全部",
                "跟趋势，下跌月",
                "只做多，下跌月",
                "两者之差（原来的规则）",
                "跟趋势比国库券",
                "跟趋势比替身",
                "跟趋势，全部月份",
            ],
            two,
            "表 1 · 跟趋势和只做多，两段年份（每月平均）",
            "看“跟趋势，下跌月”这一列：第一段明显是正的，第二段是 0，第三行是负的。两段来自两家数据，各算各的，没有拼接。后两行是看到第一段结果之后加的，不参加判断。"
            "底仓自己就拿着商品，所以它亏钱的月份里商品本来就容易跌。替身是股债敏感度和跟趋势一样的一个固定仓位，见第 1 节。t 是多赚的钱相当于平常晃动的几倍，p 是其实没有差别时碰巧这么好的机会。",
        ),
        [0, 2, 3, 4],
    )
    part_2 = short(
        tbl(
            [
                "和谁比",
                "拿几份只做多",
                "下跌月多赚，全段",
                "去掉 2008 年",
                "只看 1994–2005",
                "全部月份多赚",
                "下跌月额外多赚",
            ],
            v_rows,
            "表 3 · 跟趋势比替身多赚多少（每月平均）",
            "“下跌月额外多赚”= 下跌月多赚减去全部月份多赚，这才是保护。1994–2005 年只做多对股债的敏感度只有 0.16，要做空 1.34 份才能对齐，所以那一格很不稳。",
        ),
        [0, 2, 5, 6],
    )
    part_3 = fold(
        tbl(
            ["比什么（每月）", "数值", "t，公式", "p，公式", "90% 区间，公式", f"p，重抽（{NOT_A_BASIS}）"],
            cmp_rows,
            "表 4 · 每个差距的误差",
            "结论只看公式的几列。t 是多赚的钱相当于它碰巧会晃动的幅度的几倍，1.3 倍大约对应 10% 的线。最后一列是重抽出来的，不作依据；两种算法在 10% 的线上结论都一样。"
            "这些公式的数由另一个研究员先算，我用另一套写法从头重算，88 个能对上的数全部一致。最后一行是事后看的。",
        ),
        "表 4 · 点开看每个差距的误差",
    )
    part_4 = short(
        tbl(
            [
                "做法",
                "月均",
                "夏普",
                "最大回撤",
                "卡玛",
                "夏普，去掉 2008",
                "卡玛，去掉 2008",
                "夏普，1994–2005",
                "卡玛，1994–2005",
            ],
            st_rows,
            "表 5 · 各自单独拿",
            "各个替身按自己的大小拿，波动不同，所以最大回撤不能直接比，夏普和卡玛可以。这里按月算，图 1 下面的表按日算，所以回撤数字不同。",
        ),
        [0, 1, 2, 3, 4],
    )
    part_5 = tbl(
        ["假设真实的额外保护是每月", "一半机会看清", "八成机会看清", "我们有"],
        [
            [
                lab,
                *(
                    f"{need[k][q]['months']} 个月（{need[k][q]['years']:.0f} 年）"
                    for q in ("half_the_time", "80pct")
                ),
                "207 个月（17 年）",
            ]
            for lab, k in (
                (f"{pct(ex['value'], 2, False)}，就是看到的数", "true_extra_0.282"),
                ("0.50%，计划里写的大小", "true_extra_0.5"),
            )
        ],
        "表 7 · 要多少年才看得清",
        "“看清”是指单边 p 不超过 0.10。假设以后的月份和这 207 个月一样晃。",
    )
    part_6 = tbl(
        ["怎么错开", "过了原来的线", "赢两个替身（p 都不超过 0.10）", "比替身多赚，中位数", "不输给真的比例", "额外保护不输给真的比例"],
        pl_rows,
        "表 8 · 1,000 个错开时间的跟趋势",
        "表里的 p 也是重抽算的。相邻的错开很像，500 个大约只相当于 30 到 40 个独立样本。",
    )
    part_7 = short(
        tbl(
            ["商品一份", "夏普", "最大回撤", "卡玛", "卡玛，去掉 2008", f"重抽里跟趋势两样都更好（{NOT_A_BASIS}）"],
            bk_rows,
            f"表 11 · 简化版底仓（1994–2011，{J['book_months']} 个月）",
            "",
        ),
        [0, 1, 2, 3],
    )
    part_8 = tbl(
        ["数字", "种类", "时间", "来源"],
        [
            [
                "表 1 第一行、表 5、表 6、表 11 的平均数、夏普、回撤",
                "新运行，真实数据",
                when,
                "less_exposure.py → results/less_exposure.json",
            ],
            [
                "所有的 t、公式 p、90% 区间、表 7",
                "事后重算，真实数据加公式",
                when_f,
                "less_exposure_formula.py → results/less_exposure_formula.json；两个人各算一遍，一致",
            ],
            [
                f"重抽的 p、表 8、图 3、表 11 最后一列（{NOT_A_BASIS}）",
                "新运行，重抽或平移信号",
                when,
                "less_exposure.py → results/less_exposure.json",
            ],
            [
                "表 1 后两行、表 9 最后两行",
                "新运行，事后，不参加判断",
                "2026-12-20",
                "less_exposure_posthoc.py → results/less_exposure_posthoc.json",
            ],
            ["原来的 +1.15%、简化版底仓", "已记录，这次重算一致", "2026-12-19", "results/rest.json"],
            ["pysystemtrade 期货", "数据，核对过", "只读 1993-01 到 2011-05", "19 个商品、SP500、US10"],
            ["CME 结算价", "数据，核对过", "只读到 2021-12", "第一段只用 2010 年的价格换算成本单位"],
        ],
        "表 12 · 数字从哪来",
        "没有读留作最后检验的数据。",
    )
    body = f"""
<h1>商品跟着趋势做，是对冲，还是只是少拿了商品？（IDEA-105）</h1><section id="lead-note" class="note" style="border:1px dashed #bbb;padding:8px 14px;margin:14px 0">主管的读法：留给研究主管填写。</section>
<p class='note'>2026-12-20 · 只用 1994 到 2011 年的训练期数据，加上另一段已经看过的 2011–2021 年。2026-12-21 按月重算过，见上面。</p>
<div class='verdict'><p><b>不是对冲，它只是平时就赚得多。</b>所以这张卡该当成一个赚钱的来源来评，不能当保护来评。这张卡现在暂存。</p>
<ul style='margin:6px 0'>
<li><b>下跌月里确实赚钱。</b>1994–2011 年，股债亏钱的月份，跟趋势每月赚 {pct(w1['TC']['down_pct'], 2, False)}；和一个股债敏感度一样的替身比，每月多赚 {pct(fa['down']['value'], 2, False)}。但其中 {pct(fa['all']['value'], 2, False)} 是任何月份都有的。</li>
<li><b>额外的保护看不清。</b>下跌月额外多赚 {pct(ex['value'], 2, False)}，九成把握的范围是 {pct(ex['ci90'][0])} 到 {pct(ex['ci90'][1])}，包含 0。这是“没有看到”，不是“证明没有”：真有这么大，也要约 {need['true_extra_0.282']['half_the_time']['years']:.0f} 年数据才有一半机会看清，我们有 17 年。</li>
<li><b>2011–2021 年它自己不赚钱。</b>下跌月平均 {pct(seen['TC']['down_pct'])}，比只做多好，只是因为只做多亏了 {pct(abs(seen['LO']['down_pct']), 2, False)}。换成底仓亏钱的月份，它每月还亏 {pct(abs(P['seen_cme']['R1']['TC']['down_pct']), 2, False)}。这段是看过结果以后加的，不参加判断。</li></ul></div>

{part_1}

<h2>1. 怎么比</h2>
<p>原来的规则比的是跟趋势和只做多。担心在于：只做多跟着股票跌，谁少拿它谁就赢。所以这次让跟趋势和两个固定的替身比，两个都得赢：</p>
<ul><li><b>股债敏感度一样的替身：</b>做空 0.61 份只做多，其余放国库券。股债多涨 1%，跟趋势平均是 {num(J['betas']['TC_on_6040']['beta'])}%，只做多是 {num(J['betas']['LO_on_6040']['beta'])}%。只做多减到零，敏感度也只到 0；要对齐，得反过来做空。</li>
<li><b>全放国库券：</b>“少拿商品”的极限。</li></ul>
<p>跟趋势其实不是“少拿商品”：它的总仓位是只做多的 1.16 倍，多空抵消以后接近零（{num(J['exposure']['net']['TC'])} 对 {num(J['exposure']['net']['LO'])}），{100 * J['exposure']['share_of_days_TC_net_short']:.0f}% 的日子净做空。</p>
{c1}

<h2>2. 赢了替身，赢在哪里</h2>
{part_2}
<p>和股债敏感度一样的替身比，下跌月每月多赚 {pct(fa['down']['value'], 2, False)}，其中 <b>{pct(fa['all']['value'], 2, False)} 是任何月份都有的</b>，只有 {pct(ex['value'], 2, False)} 是下跌月额外的，分不清是不是运气（{ft(ex)}）。</p>
<p class='note'>直觉：一个人每月工资多 1.4 万，下雨天平均多 1.7 万。看得出他工资高，看不出他是不是雨伞。</p>
<p>和国库券比，额外的部分是 {pct(FV['B']['full']['extra_in_down']['value'], 2, False)}。它大多来自跟趋势和股债有一点反着走，做空 0.16 份股债就能得到：和那样一个小空头比，额外的部分只剩 {pct(FV['S']['full']['extra_in_down']['value'], 2, False)}。</p>
<p>换一种算法，额外的部分会大一点：把股债组合先调到 10% 波动再对齐，是 {pct(x10['value'], 2, False)}（{ft(x10)}），就过了 10% 的线。不过跌得最深的一组仍然不比第二组高（{pct(F10['A_quintiles_pct'][0])} 对 {pct(F10['A_quintiles_pct'][1])}）。计划写的是不调，这一条又是事后看的，所以判断不改；但它说明“没有看到”这句话不牢。</p>
{part_3}
{part_4}

<h2>3. 跌得越深，赚得越多吗？没有看到</h2>
{f2}<div class='note'>图 2 · 把 207 个月按股债涨跌分成五组，每组的平均收益。看绿柱：左边两组比中间高，但第 1 组没有明显高过第 2 组，最右边又翘起来。真正的对冲应该越往左越高。</div>
{short(tbl(["股债组合", "月数", "股债平均", "跟趋势", "只做多", "做空 0.61 份只做多", "跟趋势减替身（± 是误差）"], q_rows, "表 6 · 五组的平均（每月）"), [0, 3, 4, 6])}
<p>跌得最深的一组，跟趋势减替身是 {pct(Q[0]['TC_minus_A_pct'])}，比第二组的 {pct(Q[1]['TC_minus_A_pct'])} 还低；涨得最多的一组也有 {pct(Q[4]['TC_minus_A_pct'])}。用一条折线去拟合，也分不出“跌得越深赚得越多”（{ft(fa['curvature'])}）。</p>
<p><b>这是“没有看到”，不是“证明没有”。</b>要看清楚，需要多长的数据：</p>
{part_5}

<h2>4. 是不是碰巧：还没有答案</h2>
<p>当时的做法，是把趋势信号整体错开一段时间，再走一遍同样的流程，看碰巧能不能做到这么好。错开以后就不是真实发生的交易，<b>这类对照不再用（2026-12-20 已定）</b>。所以“不是碰巧”这一条，现在没有真实数据支持，也没有被否定。</p>
<p>只用真实数据的办法还没有跑：每个市场都按跟趋势自己的平均仓位一直拿着，看择时多带来多少。</p>
<details ontoggle="window.dispatchEvent(new Event('resize'))"><summary>当时的图和表，只留作记录，不作依据</summary>
<p>错开至少一年，价格、波动和成本不变，共 500 次，做了两种。</p>
{f3}<div class='note'>图 3 · 错开时间的信号，成绩怎么分布。绿线是真的跟趋势。</div>
{part_6}
</details>

<h2>5. 原来的规则，会不会放过假的对冲</h2>
{short(tbl(["假的对冲", "下跌月比只做多多赚", "整段", "去掉 2008 年", f"p，重抽（{NOT_A_BASIS}）", "原来的线"], fk_rows, "表 9 · 用真实数据试假的对冲（前四行 1994–2011 年）"), [0, 1, 2, 5])}
<ul><li><b>大仓位做空能骗过它。</b>1.07 份的股债空头，下跌月比只做多多赚 {pct(FR['big_short_minus_LO']['full']['down']['value'], 2, False)}，可是长期亏钱，全部月份平均每月亏 {pct(abs(FR['big_short_against_cash']['full']['all']['value']), 2, False)}。</li>
<li><b>少拿商品能不能骗过它，要看年份。</b>1994–2011 年不能，因为只做多在普通的下跌月并不亏，只有跌得最深的一组才亏（每月 {pct(Q[0]['LO_pct'])}）。2011–2021 年能：只做多下跌月每月亏 {pct(abs(seen['LO']['down_pct']), 2, False)}，什么都不拿就赢了。</li></ul>
<p>所以前一段挡住了它，是那段年份的运气，不是规则的本事。</p>

<h2>6. 放进简化版底仓（旧数，不再用）</h2>
<p>这一节用了每天的价格。按月重算后，跟趋势和只做多几乎一样：夏普 1.17 对 1.16，最大回撤 15.3% 对 17.4%。</p>
{c2}
{part_7}
<p>这只是一段历史，没有误差可算。好处是收益带来的：同样的做法在 2011–2021 年平均收益是零。</p>

<h2>7. 更正，和这些数字的边界</h2>
<ul>
<li><b>更正两份更早的报告。</b>我写过“好处主要是去掉了只做多里的股票敏感度”和“有一部分是必然的，因为只做多本来就常和股票一起跌”。1994–2011 年的数据不支持：去掉股票敏感度，解释不了下跌月多赚的 1.15%。2011–2021 年的数据才和那句话一致。</li>
<li><b>这不是新证据。</b>想法就是从这些月份挑出来的，所以多赚的数偏高。它只回答“是不是少拿商品”，不证明以后还会赚钱。</li>
<li><b>替身的大小是用整段数据估出来的</b>，当时的人不知道；公式的误差已经把这一点算进去。</li></ul>

<h2>8. 按计划的标准，和出处</h2>
<p><b>四条里两条做到，一条没看到，一条判不了。</b></p>
<ul><li>下跌月赢两个替身，整段和去掉 2008 年都过线：做到，碰巧的机会最大 {pv(max(FV[v][w]['down']['p'] for v in 'AB' for w in ('full', 'without_2008')))}。</li>
<li>放进底仓，最大回撤和卡玛都好过两个替身：做到，但只有一段历史，用的是旧数。</li>
<li>跌得越深、赚得越多：没看到。</li>
<li>不是碰巧：判不了，见第 4 节。</li></ul>
<p>计划里“赚钱的来源，不是对冲”这个名字要前两条加“不是碰巧”都做到。严格说，缺了最后一条，只能叫“分不清”。</p>
<details><summary>公式和符号</summary>
<p>TC 是跟趋势，LO 是只做多，M 是股债 60/40。前四行是比什么，后三行是误差、p 和要多少个月。</p>
<div class='formula'>$$L_m(s) = s\\,G_m - |s|\\,C_m, \\qquad s = \\frac{{\\beta_{{TC}}}}{{\\beta_{{LO}}}} \\ \\text{{(beta 对齐)}} \\quad \\text{{或}} \\quad s = 0 \\ \\text{{(国库券)}}$$
$$T(s) = \\text{{mean}}_{{M<0}}\\,[\\,TC_m - L_m(s)\\,]$$
$$T(s) = \\text{{mean}}_{{all}}\\,[\\,TC_m - L_m(s)\\,] + \\text{{下跌月额外多赚}}$$
$$TC_m - L_m(s) = a + b\\,M_m + c\\,\\max(-M_m, 0) + e_m$$
$$\\mathrm{{se}}^2 = \\frac{{1}}{{N^2}}\\Big[\\sum_m \\psi_m^2 + 2\\sum_{{k=1}}^{{5}}\\big(1-\\tfrac{{k}}{{6}}\\big)\\sum_m \\psi_m\\psi_{{m-k}}\\Big]$$
$$t = \\frac{{\\hat\\theta}}{{\\mathrm{{se}}}}, \\qquad p = 1 - \\Phi(t)$$
$$n = N\\Big(\\frac{{(1.28 + z_w)\\,\\mathrm{{se}}}}{{\\delta}}\\Big)^2$$</div>
{notation}
</details>
<details><summary>每个数字从哪来</summary>
<p>第一次运行时没有去掉开头三个空月，底仓表最后一列错成约 25%，卡玛也偏低一点；改正后全部重跑，其他数字和判断都没变。t 和 p 后来改用公式算，原来的数字没有变。</p>
{part_8}
</details>
"""  # noqa: E501,E122
    old = PAGE.read_text() if PAGE.exists() else ""
    box = re.search(r'<section id="lead-note" style.*?</section>', old, flags=re.S)
    if box:  # the lead has written in it: keep it
        body = re.sub(r'<section id="lead-note".*?</section>', lambda _: box.group(0), body, flags=re.S)  # fmt: skip
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>IDEA-105 是对冲，还是只是少拿了商品</title>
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
