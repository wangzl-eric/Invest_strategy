"""G168: the owner page of IDEA-104's EDA (Chinese) from the saved results. No new computation.

Reads eda_results.json, p7_looks.json, sandbox_log.jsonl and results/ (panels, data_quality, failure_review, us_daily).
Writes 2026-12-19_IDEA-104_通胀状态买保险_数据探索.html. Run: ``PYTHONPATH=. python knowledge/studies/2026-12-19_eda_inflation-state-insurance/build_page.py``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

from knowledge.shared.book_chart import BookSpec, book_chart, books_table, plotly_script
from knowledge.shared.notation import notation_table
from knowledge.shared.table_fold import fold, short

HERE = Path(__file__).resolve().parent
R = HERE / "results"
SEEN = ("US", "DE", "GB", "JP")
NAME = {
    "US": "美国",
    "DE": "德国",
    "GB": "英国",
    "JP": "日本",
    "CA": "加拿大",
    "AU": "澳大利亚",
    "FR": "法国",
    "SE": "瑞典",
    "CH": "瑞士",
    "NL": "荷兰",
}
SER = {"IRLTLT": "十年期国债收益率", "IR3TIB": "3 个月利率", "SPASTT": "股价指数"}
STATUS = {"holds": "成立", "refuted": "不成立", "undecided": "说不清"}
LINK = {
    "both_legs_lose": ("谁", "股债一起跌的年代里，60/40 最差的月份两边都亏", "三个国家里有两个，两种年代的占比差不到 10 个百分点"),
    "bond_bear_persistence": ("压力", "股债一起跌的年代里，国债跌得更久、更多", "并不比另一种年代更久"),
    "trend_by_state": ("痕迹", "国债的趋势只在股债一起跌的年代里有", "三个国家里有两个，趋势并不更强"),
    "book_by_state": ("收益", "保险在股债一起跌的年代赚钱，其余时间只花保费", "三个国家里有两个，那种年代里也不赚"),
    "vote_choice_state1": ("收益", "只看 12 个月就够了", "三个国家里有两个，看两种天数更好"),
    "switch_lag": ("担心：开得太晚", "熊市亏掉大半之前，开关就打开了", "多数熊市里，三分之二以上的亏损发生在打开之前"),
    "whipsaw_state1": ("担心：牛市里白付保费", "收益率在跌的时候，保费不大", "每年超过 1%"),
    "crash_while_flat": ("担心：股灾时手上没国债", "股灾时空着国债，不会亏太多", "比什么都不做多亏 2% 以上"),
    "short_bears_missed": ("担心：跌得太短", "短的下跌来不及躲", "没有一段短下跌躲掉一点"),
}  # fmt: skip


def pc(x, k=1):
    return "—" if x is None else f"{x * 100:+.{k}f}%"


def pp(x, k=1):
    return "—" if x is None else f"{x:+.{k}f}"


def tbl(head, rows, label, note=""):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    n = f"<p class='note'>{note}</p>" if note else ""
    return f"<p class='cap'>{label}</p><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>{n}"


def nt(rows):
    return notation_table(rows, delim=("$", "$"))


def when(log, event):
    t = [x["time"] for x in log if x["event"] == event]
    return t[-1][:16].replace("T", " ") if t else "—"


def main() -> None:
    res = {r["check"]: r for r in json.loads((HERE / "eda_results.json").read_text())}
    P = json.loads((R / "panels.json").read_text())
    Q = json.loads((R / "data_quality.json").read_text())
    log = [json.loads(x) for x in (HERE / "sandbox_log.jsonl").read_text().splitlines()]
    t_ctx, t_pan, t_dq = (
        when(log, "eda_context"),
        when(log, "sandbox_run_panels"),
        when(log, "data_quality_new_markets"),
    )
    n = {k: res[k]["numbers"] for k in res}
    bl, tr, bk, vc = (
        n["both_legs_lose"],
        n["trend_by_state"],
        n["book_by_state"],
        n["vote_choice_state1"],
    )
    sw, wh, cr, sb, bp = (
        n["switch_lag"],
        n["whipsaw_state1"],
        n["crash_while_flat"],
        n["short_bears_missed"],
        n["bond_bear_persistence"],
    )
    usd = bk["US"]["daily"]
    mon = pd.read_csv(R / "monthly.csv.gz", index_col=0, parse_dates=True)
    late = [b for b in sw["bears"] if b["bear"][:4] >= "1999"]
    off = [b for b in late if b["state_on_from"] is None]
    for b in off:
        a, e = b["bear"].split("..")
        w = mon.loc[a:e]
        c = b["market"]
        b["d12_saved"] = 100 * float((w[f"{c}_d12_A"] - w[f"{c}_plain"]).sum())
        b["bond_side"] = 100 * float(0.4 * w[f"{c}_bd"].sum())
    off_txt = "、".join(
        f"{NAME[b['market']]} {b['bear'].replace('..', '–')}" for b in off
    )
    off_save = "、".join(f"{b['d12_saved']:+.1f}" for b in off)
    off_loss = "、".join(f"{b['bond_side']:+.1f}" for b in off)
    g = {c: bk[c]["gain_by_state_pct"] for c in SEEN}

    # ---------------------------------------------------------------- figure 1: US books (daily)
    d = pd.read_csv(R / "us_daily.csv.gz", index_col=0, parse_dates=True)
    specs = {
        "plain": BookSpec("M-103 60/40 代理（不加保险）", "60% 美股（Ken French Mkt−RF）+ 40% 十年期国债（FRED 构造），每月初回到 60/40", "#7f7f7f",
                          dash="dash", excess=True, holds="股票、十年期国债", differs="基准"),
        "d12_A": BookSpec("M-118 60/40 + 只用 12 个月那票的保险 A（G164 变体）", "过去 252 个交易日债券超额收益为正才拿国债，不分年代", "#2ca02c",
                          excess=True, holds="股票、十年期国债", differs="不分年代，任何时候都看趋势"),
        "h1_2v_A": BookSpec("M-114 60/40 + 只在股债正相关时保险，两票 A（G160 事后 H1）", "反着走时一直拿国债；同涨同跌时 12 个月和 1 个月的趋势平均为正才拿",
                            "#9467bd", dash="dot", excess=True, holds="股票、十年期国债", differs="多看一个 1 个月的趋势"),
        "h1_12_A": BookSpec("M-119 60/40 + 只在股债正相关时保险，只用 12 个月 A（G168 H1-12）", "反着走时一直拿国债；同涨同跌时 12 个月的趋势为正才拿",
                            "#1f77b4", main=True, excess=True, holds="股票、十年期国债", differs="卡的做法"),
    }  # fmt: skip
    x = d["pos_h1_12_A"].ffill().fillna(1.0)
    hold = pd.DataFrame({"EQ": 60.0, "UST10": 40.0 * x}, index=d.index)
    c1 = book_chart(d[list(specs)], specs, holdings=hold, holdings_book="h1_12_A",
                    labels={"EQ": "美股市场（Ken French）", "UST10": "十年期国债（FRED 构造）"}, sleeves={"EQ": "equity", "UST10": "rates"},
                    marks=[("1973-01-02", "1973–74"), ("2000-01-03", "2000 起几乎一直反着走")],
                    presets=[("全程", "1963-01-02"), ("1982 起", "1982-01-04"), ("2000 起", "2000-01-03")],
                    element_id="c1", fig_label="图 1", table_label="表 2",
                    caption="美国 1963-01 至 2021-12，每天。收益是比三个月国库券多赚的部分，扣成本（仓位每变 1 个单位扣 2 个基点）。"
                            "最下面一格是卡的做法的持仓：股票 60%，国债最多 40%。美国是先看过结果的国家，这张图只是描述，不是证据。")  # fmt: skip

    # ---------------------------------------------------------------- tables
    t_src = tbl(["内容", "数字的性质", "生成时间（新加坡）", "读到"], [
        ["之前那份报告的收益（看两种天数、一直看 12 个月、两票、什么都不做；美、德、英、日）", "重跑同一段程序，和存下的收益逐项对比，一致到 8 位小数", t_ctx, "2021-12-31"],
        ["卡的做法和九项检查（表 1、表 3–8）", "新运行，在看过的国家上，<b>只是描述</b>", t_ctx, "2021-12-31"],
        ["表 16–18 和图 1", "新运行，描述", t_pan, "2021-12-31"],
        ["新国家的数据检查（表 15）", "新拉取的数据，只看序列自身的水平：覆盖、起止、缺月、跳动；没有算收益", t_dq, "参考月 2021-11"],
        ["两次检验（表 9、图 2 蓝点）", "正式记录的检验，各看一次", when(log, "p7_looks_counted"), "2021-12-31"],
        ["失败复盘（表 10–14、图 2 灰点）", "新运行，描述；只用美、德、英、日，新国家只引用表 9", when(log, "failure_review_seen_markets"), "2021-12-31"],
    ], "表 19 · 每个数字从哪来")  # fmt: skip

    rows = [[LINK[k][0], LINK[k][1], LINK[k][2], f"<b>{STATUS[r['status']]}</b>"] for k, r in res.items()]  # fmt: skip
    t_chk = tbl(["环节", "应该看到什么", "事先写定：怎样算不成立", "结果"], rows, "表 1 · 九项检查",
                "前五行是道理的每一环，后四行是担心的情况。只比有同涨同跌年代的三个国家：美国、德国、英国（日本 2005–21 年几乎一直反着走）。")  # fmt: skip

    t_bl = tbl(["市场", "反着走时：最差月份数", "反着走时：其中国债也跌", "同涨同跌时：最差月份数", "同涨同跌时：其中国债也跌"],
               [[NAME[c], bl[c]["state0"]["months"], pc(bl[c]["state0"]["share_bond_down"], 0)[1:], bl[c]["state1"]["months"],
                 pc(bl[c]["state1"]["share_bond_down"], 0)[1:] if bl[c]["state1"]["share_bond_down"] is not None else "—"] for c in SEEN],
               "表 3 · 60/40 最差的一成月份里，国债也亏的占多少", "看两列占比：三个国家方向都对，差 30 到 36 个百分点。事先写的是同涨同跌时至少 60%、反着走时最多 40%，只有德国两条都做到，所以记为“说不清”。")  # fmt: skip
    t_tr = tbl(["市场", "反着走时：方差比", "反着走时：趋势向下之后 3 个月 − 趋势向上之后", "同涨同跌时：方差比", "同涨同跌时：趋势向下之后 3 个月 − 趋势向上之后"],
               [[NAME[c], tr[c]["state0"]["vr12"] or "—", pp(tr[c]["state0"]["next3_after_down_minus_up_pct"], 2) + " 个百分点",
                 tr[c]["state1"]["vr12"] or "—", (pp(tr[c]["state1"]["next3_after_down_minus_up_pct"], 2) + " 个百分点") if tr[c]["state1"]["next3_after_down_minus_up_pct"] is not None else "—"]
                for c in SEEN],
               "表 4 · 国债的趋势，哪种年代更强", "方差比大于 1 = 有趋势（12 个月的波动大于 12 个单月加起来）。英国反了（1.41 对 1.53）；德国反着走时也 > 1。"
               "“趋势向下之后 − 趋势向上之后”是 12 个月的趋势为负之后 3 个月的国债超额收益，减去为正之后的；负数 = 跌了还会跌。这是在看过的国家上描述，不是预测检验。")  # fmt: skip
    t_bk = tbl(["市场", "什么都不做", "一直看 12 个月", "看两种天数", "<b>卡的做法</b>", "卡的做法，可以做空"],
               [[NAME[c]] + [f"{bk[c]['monthly'][k]['calmar']:.3f} / {pc(bk[c]['monthly'][k]['max_dd'])}" for k in ("plain", "d12_A", "h1_2v_A", "h1_12_A", "h1_12_B")] for c in SEEN]
               + [["美国（每日）"] + [f"{usd[k]['calmar']:.3f} / {pc(usd[k]['max_dd'])}" for k in ("plain", "d12_A", "h1_2v_A", "h1_12_A")] + ["—"]],
               "表 5 · 卡玛 / 最大回撤（每月，扣成本；美国另列每天）",
               "海外的卡玛很小，是因为股票腿是不含股息的价格指数减本国 3 个月利率，60/40 的超额收益被系统性压低。只比同一市场里各账本之间的差。")  # fmt: skip
    t_gs = short(
        tbl(
            [
                "账本",
                *[f"{NAME[c]} 反着走时" for c in SEEN],
                *[f"{NAME[c]} 同涨同跌时" for c in SEEN],
            ],
            [
                [nm]
                + [pp(g[c][k]["state0"]) for c in SEEN]
                + [pp(g[c][k]["state1"]) for c in SEEN]
                for k, nm in (
                    ("d12_A", "一直看 12 个月"),
                    ("both_A", "一直看两种天数"),
                    ("h1_2v_A", "看两种天数"),
                    ("h1_12_A", "<b>卡的做法</b>"),
                    ("h1_12_B", "卡的做法，可以做空"),
                )
            ],
            "表 6 · 比什么都不做多赚多少，按年代拆开（每月的差加起来，百分点）",
            "读法：反着走时，卡的做法等于什么都不做，所以反着走时一栏接近 0（只剩成本）。美国例外（−1.0）：表里按月初归类，开关在月中切换的月份会留下一点差。两行反着走时的差就是卡的做法省下的保费。",
        ),
        [0, 5, 6, 7],
    )
    t_vc = tbl(["市场", "卡的做法：同涨同跌时多赚", "卡的做法：每年换仓", "看两种天数：同涨同跌时多赚", "看两种天数：每年换仓"],
               [[NAME[c], pp(vc[c]["h1_12_A"]["state1_gain_pct"]) + " 个百分点", vc[c]["h1_12_A"]["switches_a_year"], pp(vc[c]["h1_2v_A"]["state1_gain_pct"]) + " 个百分点",
                 vc[c]["h1_2v_A"]["switches_a_year"]] for c in SEEN],
               "表 7 · 同涨同跌时，看一种天数还是两种")  # fmt: skip
    t_sw = tbl(["市场", "债券熊市", "月数", "国债累计亏损", "开关从哪个月开", "开之前亏掉的比例"],
               [[NAME[b["market"]], b["bear"], b["months"], f"{b['sleeve_loss_pct']:+.1f}%", b["state_on_from"] or "<b>整段都没开</b>",
                 "—" if b["share_before_switch"] is None else f"{max(b['share_before_switch'], 0):.0%}"] for b in sw["bears"]],
               "表 8 · 每段债券熊市里，开关是不是及时打开（熊市：至少 9 个月、收益率至少涨 1.25 个百分点）",
               f"{sw['n']} 段里平均 {sw['mean_share_clipped']:.0%} 的亏损发生在开关打开之前（事先的线是三分之一）。但 1999 年及以后开始的 {len(late)} 段里，有 {len(off)} 段开关整段都没开（{off_txt}），卡的做法在这几段里拿满了国债的亏损。")  # fmt: skip

    t_p1 = tbl(["市场", "频率", "样本", "持仓月数", "同涨同跌时的时间", "开关切换次数", "和之前那份报告一致"],
               [[NAME[c], {"daily": "每日", "monthly": "月度"}[P["P1"][c]["freq"]], " 至 ".join(P["P1"][c]["sample"]), P["P1"][c]["months"],
                 f"{P['P1'][c]['state1_share']:.0%}", P["P1"][c]["state_switches"], "✓" if all(P["P1"][c]["reproduced_g160"].values()) else "✗"] for c in SEEN],
               "表 16 · 看过的四个国家，数据多长",
               "四个国家的数据都检查过，没有缺月。")  # fmt: skip
    wins = list(P["P4"]["US"]["windows"])
    t_p4 = tbl(["市场", "窗口", "同涨同跌时时间", "什么都不做", "一直看 12 个月", "看两种天数", "卡的做法"],
               [[NAME[c], w, f"{v['state1_share']:.0%}"] + [f"{pc(v[k]['ret'])}（回撤 {pc(v[k]['dd'])}）" for k in ("plain", "d12_A", "h1_2v_A", "h1_12_A")]
                for c in SEEN for w, v in P["P4"][c]["windows"].items()],
               "表 17 · 事先列好的几段时间（" + "、".join(wins) + "）里，赚多少、最深跌多少（每月）")  # fmt: skip
    t_p8 = tbl(["市场", "和“一直看 12 个月”的保险收益", "和“一直看两种天数”", "和股票超额收益", "月数"],
               [[NAME[c], P["P8"][c]["d12"], P["P8"][c]["m110"], P["P8"][c]["eq"], P["P8"][c]["months"]] for c in SEEN],
               "表 18 · 卡的做法多赚的部分，和别的东西像不像（相关系数）",
               "0.86–0.97：在有过同涨同跌的三个国家里，卡的做法的收益差几乎就是“一直看 12 个月”的收益差；多出来的只是反着走时不付保费。")  # fmt: skip
    rows = []
    for c, v in Q["markets"].items():
        for sid, x in v["series"].items():
            warn = []
            if x["zero_prints"]:
                warn.append("坏值 0.00：" + "、".join(x["zero_prints"]))
            spikes = [m for m in x["one_month_spikes"] if m not in x["zero_prints"]]
            if spikes:
                warn.append("跳一个月就回来：" + "、".join(spikes))
            if x["unchanged_share_by_decade_over_15pct"]:
                warn.append(
                    "不变的月份多："
                    + "、".join(
                        f"{k} {val:.0%}"
                        for k, val in x["unchanged_share_by_decade_over_15pct"].items()
                    )
                )
            rows.append(
                [
                    NAME[c] + ("" if v["in_looks"] else "（退出）"),
                    f"{SER[sid[:6]]}（<code>{sid}</code>）",
                    x["first"],
                    x["last"],
                    x["months"],
                    x["missing_inside"],
                    len(x["jumps"]),
                    "；".join(warn) or "—",
                ]
            )
    t_dq = tbl(["市场", "序列", "起", "止（读到）", "月数", "缺月", "大跳动", "要留意的"], rows,
               "表 15 · 新国家的数据检查（利率一个月变动超过 1.5 个百分点、股价超过 20%，记为大跳动）",
               "荷兰：FRED 上没有 IRLTLT01NLM156N（拉取返回空），按计划退出。瑞士：3 个月利率 1999-07 才开始，晚于计划的 1995-01，退出。"
               "两处按缺失处理：澳大利亚 3 个月利率 1969-11（0.00，坏值）、法国股价 1982-03（−24.5% 后一个月 +27.7%，疑似坏值，没有用第二来源核实）。1987、2008-10、2020-03 的股价大跌和瑞典 1992 年克朗危机的利率跳升对得上已知事件；其余利率跳动多在 1970–90 年代的高利率时期，没有逐个核实。")  # fmt: skip

    # ---------------------------------------------------------------- the looks and the failure review
    LK = {x["look_id"]: x for x in json.loads((HERE / "p7_looks.json").read_text())}
    FR = json.loads((R / "failure_review.json").read_text())
    k1, k0 = LK["P7-1"], LK["P7-2"]
    b1, b0 = k1["slope"], k0["slope"]
    pwr, sc, cs, er = FR["power"], FR["same_code"], FR["case_split"], FR["eras"]["US_DE_GB"]  # fmt: skip

    old = sc["US_DE_GB"]
    t_p7 = short(tbl(["检验", "斜率 b（3 个月，百分点）", "t", "单边 p", "碰巧的概率（同类校正后）", "平均秩相关", "市场月数", "计划要求", "结果"], [
        ["<b>第一次：同涨同跌时</b>", f"{100 * b1:+.3f}", f"{k1['t']:.2f}", f"{k1['p_value']:.2f}", f"{k1['bh_adjusted_p']:.2f}", f"{k1['ic_mean']:+.3f}", k1["n"], "b > 0；t ≥ 1.65 才写规格，t < 1.0 关闭", "方向对，强度不够"],
        ["<b>第二次：反着走时</b>", f"{100 * b0:+.3f}", f"{k0['t']:.2f}", f"{k0['p_value']:.2f}", f"{k0['bh_adjusted_p']:.2f}", f"{k0['ic_mean']:+.3f}", k0["n"], "不显著为正，且没有第一次强", "满足"],
    ], "表 9 · 两次检验（加拿大、澳大利亚、法国、瑞典合起来，到 2021 年底）",
       f"看 t 这一列：两个都不到 1.65。“碰巧的概率”按同类想法一共 {k0['n_family_specs']} 个校正过。荷兰、瑞士数据不够，按计划退出，所以是 4 个国家。"), [0, 1, 2, 3, 8])  # fmt: skip
    bars = [("新国家 · 同涨同跌时（第一次，证据）", 100 * b1, 100 * b1 / k1["t"], "#1f77b4"), ("新国家 · 反着走时（第二次，证据）", 100 * b0, 100 * b0 / k0["t"], "#1f77b4"),
            ("美德英 · 同涨同跌时（描述）", old["state1"]["slope_pct"], old["state1"]["slope_pct"] / old["state1"]["t"], "#999999"),
            ("美德英 · 反着走时（描述）", old["state0"]["slope_pct"], old["state0"]["slope_pct"] / old["state0"]["t"], "#999999")][::-1]  # fmt: skip
    fig = {"data": [{"type": "scatter", "mode": "markers", "x": [x[1] for x in bars], "y": [x[0] for x in bars], "marker": {"size": 11, "color": [x[3] for x in bars]},
                     "error_x": {"type": "data", "array": [1.96 * x[2] for x in bars], "color": "#888", "thickness": 1.5},
                     "hovertemplate": "%{y}<br>斜率 %{x:.3f} 个百分点<br>95% 区间 ± %{error_x.array:.2f}<extra></extra>"}],
           "layout": {"height": 270, "margin": {"l": 215, "r": 20, "t": 10, "b": 45}, "plot_bgcolor": "#fff", "xaxis": {"title": {"text": "斜率 b：12 个月那票每高 1，之后 3 个月债券多赚的百分点"}, "zeroline": True, "zerolinecolor": "#333", "gridcolor": "#eee"}}}  # fmt: skip
    c2 = ("<p class='cap'>图 2 · 斜率和 95% 区间：新国家（蓝）和想法的来源市场（灰）</p><div id='c2'></div>"
          f"<script>Plotly.newPlot('c2',{json.dumps(fig['data'], ensure_ascii=False)},{json.dumps(fig['layout'], ensure_ascii=False)},{{displayModeBar:false,responsive:true}});</script>"
          "<p class='note'>看什么：同涨同跌时的点都在零右边，但新国家的区间盖住了零，也盖住了老国家的值，所以既不能说有，也不能说没有。灰点用和检验同一段代码算，是沙盒描述。</p>")  # fmt: skip
    ch = pwr["chance_t_ge_1_65"]
    t_pw = tbl(["如果真实的斜率是", "3 个月（百分点）", "第一次的 t 到 1.65 的机会"], [
        ["和老国家一样大", f"{pwr['seen_slope_pct']:.2f}", f"{ch['if_seen_size']:.0%}"], ["老国家的一半", f"{pwr['seen_slope_pct'] / 2:.2f}", f"{ch['if_half']:.0%}"],
        ["新国家上看到的大小", f"{100 * b1:.2f}", f"{ch['if_found_size']:.0%}"], ["零（没有效果）", "0.00", f"{ch['if_zero']:.0%}"],
    ], "表 10 · 这次检验能看见多大的效果（历史：这类算法 2026-12-21 起不再作为依据）",
       f"由记录的标准误（{pwr['se_p7_1_pct']:.2f} 个百分点）推算，正态近似。到 1.65 需要斜率 {pwr['slope_needed_for_t_1_65_pct']:.2f}，差不多就是老国家的大小；这张卡是看过老国家才写的，那个数字多半偏大。没有效果时 t 也有 {pwr['chance_t_ge_1_0']['if_zero']:.0%} 的机会超过 1.0。")  # fmt: skip
    t_era = tbl(["市场", "到 1981-12：斜率", "t", "1982 年起：斜率", "t"],
                [[nm, f"{e['to_1981']['slope_pct']:+.2f}", f"{e['to_1981']['t']:.2f}", f"{e['from_1982']['slope_pct']:+.2f}", f"{e['from_1982']['t']:.2f}"]
                 for nm, e in (("<b>美德英合并</b>", er), *((NAME[c], FR["eras"][c]) for c in ("US", "DE", "GB")))],
                "表 11 · 同涨同跌时的斜率，按收益率见顶前后切开（3 个月，百分点）", "描述。英国两段都接近零。")  # fmt: skip
    t_cs = tbl(["空仓段", "段数", "躲对", "空仓期间国债收益相加（百分点，负 = 省下）", "月数中位数"],
               [[nm, cs[k]["n"], cs[k]["won"], f"{cs[k]['sum_sleeve_pct']:+.1f}", f"{cs[k]['median_months']:.1f}"] for k, nm in
                (("all", "<b>全部</b>"), ("to_1981", "1981 年以前开始"), ("from_1982", "1982 年起开始"), ("six_months_or_more", "持续 6 个月以上"), ("under_six_months", "不到 6 个月"), ("US", "美国"), ("DE", "德国"), ("GB", "英国"))],
               "表 12 · 每一次空仓：对了多少、错了多少", "最大的几次：" + "、".join(f"{NAME[x['market']]} {x['start']}–{x['end']}（{x['sleeve_pct']:+.1f}%）" for x in sorted(FR["cases"], key=lambda x: x["sleeve_pct"])[:4])
               + "。国债收益是 100% 仓位的超额收益，不扣成本；美国这里用月度 36 个月相关，和图 1 的每日 252 日不同。")  # fmt: skip
    t_scope = tbl(["选择", *[f"{NAME[c]}：同涨同跌时 / 反着走时" for c in ("US", "DE", "GB")]],
                  [[nm] + [f"{pp(g[c][k]['state1'])} / {pp(g[c][k]['state0'])}" for c in ("US", "DE", "GB")] for k, nm in
                   (("h1_12_A", "<b>卡的做法：同涨同跌时看 12 个月，跌就空仓</b>"), ("h1_12_B", "同上，跌就做空"), ("h1_2v_A", "同涨同跌时看两种天数，跌就空仓"), ("d12_A", "不分年代，12 个月，跌就空仓"), ("both_A", "不分年代，看两种天数，跌就空仓"))],
                  "表 13 · 换一种做法，比什么都不做多赚多少（百分点，扣成本）", "数字和表 6 相同，重排成对比。没有一种做法在三个市场都明显更好：做空在美、德更好，在英国是亏的。")  # fmt: skip
    t_nb = tbl(["相关窗口（月）", "趋势窗口（月）", "往后看（月）", "票的形式", "同涨同跌时：斜率", "t", "反着走时：斜率", "t"],
               [[x["corr_months"], x["trend_months"], x["horizon"], {"sign": "正负号", "strength": "趋势强度"}[x["score"]], f"{x['state1']['slope_pct']:+.2f}", f"{x['state1']['t']:.2f}", f"{x['state0']['slope_pct']:+.2f}", f"{x['state0']['t']:.2f}"]
                for x in FR["neighbourhood"]],
               "表 14 · 换几种设定（美德英合起来；第一行是计划的设定）",
               "看什么：同涨同跌时的斜率在 10 种设定里都为正，所以弱不是因为参数恰好选错；但只有一种的 t 过 2。往后看的月数不同，斜率大小不能直接比，看 t。")  # fmt: skip

    # ---------------------------------------------------------------- notation
    n_state = nt([
        ["\\rho_m", "rho m", "股票和债券超额收益的相关系数：美国是过去 252 个交易日（每日），海外是过去 36 个月（月度）", "无单位，−1 到 +1", f"美国 1970 年代各月平均 {P['P4']['US']['by_decade']['1970s']['rho_mean']:+.2f}，2010 年代 {P['P4']['US']['by_decade']['2010s']['rho_mean']:+.2f}"],
        ["I_m", "I m", "状态：1 = 通胀状态（股债同涨同跌），0 = 对冲状态", "0 或 1", f"美国 1963–2021 有 {P['P1']['US']['state1_share']:.0%} 的时间是 1"],
        ["L_m", "L m", "12 个月那票：过去 12 个月债券超额收益的正负号", "+1 或 −1", f"美国 1994-10 生效的那一票：{int(mon.loc['1994-10-01', 'US_L']):+d}（债券熊市中，当时状态 {int(mon.loc['1994-10-01', 'US_state'])}）"],
        ["V_m", "V m", "1 个月那票：最近 1 个月的正负号", "+1 或 −1", "—"],
        ["x_{m+1}", "x m 加 1", "下一期债券一侧的仓位，占 40% 那一份的倍数；A 只有 0 或 1，B 可以是 −1", "倍", "状态 0：永远 1"],
        ["x^{\\text{H1-12}}_{m+1}", "x H1-12", "卡的规则（M-119）给的仓位：状态 1 里只看 12 个月那票", "0 或 1", f"美国 1994-10：{int(mon.loc['1994-10-01', 'US_L'] > 0)}"],
        ["x^{\\text{H1 两票}}_{m+1}", "x H1 两票", "事后版本 H1（M-114）给的仓位：状态 1 里看两票的平均", "0 或 1", "—"],
        ["\\mathbf 1[\\cdot]", "指示函数", "括号里成立取 1，不成立取 0", "—", "—"],
    ])  # fmt: skip
    n_vr = nt([
        ["\\mathrm{VR}_{12}", "VR 12", "方差比：12 个月累计收益的方差，除以 12 倍的单月方差", "无单位", f"美国状态 1：{tr['US']['state1']['vr12']}；状态 0：{tr['US']['state0']['vr12']}"],
        ["r^{bd}_m", "r bd m", "第 m 月十年期国债构造的超额收益：持有收益减短期利率，减久期乘收益率变化", "小数/月", "—"],
        ["\\operatorname{Var}", "方差", "数据离平均值有多散", "收益的平方", "—"],
    ])  # fmt: skip
    n_p7 = nt([
        ["b", "b", "斜率：12 个月那票每高 1，接下来 3 个月的债券超额收益平均高多少（先在每个市场里去掉平均值，再合起来）", "小数/票", f"第一次：{100 * b1:+.3f} 个百分点"],
        ["\\bar L_c,\\ \\bar r^{bd}_c", "L 拔、r 拔", "市场 c 自己的平均值：先减掉，只比同一市场里时间上的高低，不比市场之间", "票 / 小数", "—"],
        ["t", "t 统计量", "斜率除以它的标准误；标准误用 Driscoll–Kraay，同时照顾同月各市场的相关和 3 个月窗口的重叠", "无单位", f"第一次：{k1['t']:.2f}；写规格至少要 1.65"],
        ["r^{bd}_{m+2:m+4}", "r bd m 加 2 到 m 加 4", "第 m 月的数据在 m+2 月才用（月平均值 + 发布滞后），所以看的是 m+2 到 m+4 三个月", "小数", "—"],
    ])  # fmt: skip

    css = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1120px;margin:24px auto;padding:0 16px;color:#222;line-height:1.6}
h1{font-size:23px}h2{font-size:19px;margin-top:30px;border-bottom:1px solid #ddd}table{border-collapse:collapse;font-size:13px;margin:6px 0 4px}
td,th{border:1px solid #ddd;padding:4px 7px;text-align:left}th{background:#f4f4f4}.cap{font-weight:600;margin:14px 0 2px}.note{font-size:12px;color:#666}
.verdict{background:#f0f6ff;border-left:4px solid #1f77b4;padding:10px 14px}.formula{background:#f8f8f8;padding:8px 12px}
.disc{background:#fffbe6;border-left:4px solid #e0a800;padding:8px 14px}.toc{background:#f6f8fa;padding:8px 14px;font-size:13px}
.notation h3{font-size:14px;margin:8px 0 2px}.notation table{font-size:12.5px}"""
    body = f"""
<h1>只在股票和国债一起跌的年代才减国债，会更准吗？不够确定（IDEA-104）</h1>
<p class='note'>2026-12-19 · 美国、德国、英国、日本，加上四个没看过的国家，数据到 2021 年底。</p>
<div class='verdict'><p><b>在四个没看过的国家，方向对，但和碰巧分不开。所以收窄：不往下做。</b></p>
<p>想法是：股票和国债同涨同跌的年代，国债跌起来会一直跌，所以看过去 12 个月的趋势，跌就不拿国债；其余时间一直拿。在加拿大、澳大利亚、法国、瑞典，同涨同跌时，12 个月趋势向上之后的 3 个月，国债比趋势向下之后平均多赚 {200 * b1:.2f} 个百分点；t 是 {k1["t"]:.2f}，事先要求至少 1.65（t 是这个差相当于平常晃动的几倍）。</p>
<p><b>还有一个更坏的解释（第 8 节）。</b>在看过的国家里，这个趋势只在 1981 年以前、收益率长期上升的年代有用，1982 年以后就没了。“同涨同跌”可能只是在代表那个年代。这是线索，不是证明。</p></div>
<p class='note'>美国、德国、英国、日本是先看过结果才写的这张卡，所以这四个国家的数字只是描述，不能算证据；能算证据的只有第 7 节。2022 年的债券熊市没有读，留给以后。</p>

<h2>1. 经济链条</h2>
<ul>
<li><b>谁：</b>拿着长期国债当保险的人（平衡基金、养老金一类的机构）。在通胀年代里国债和股票一起跌，他们两头亏，往往卖得晚。</li>
<li><b>压力：</b>通胀年代里，通胀和政策利率的意外是一串一串来的，收益率一步步重新定价，国债的跌势更持久。</li>
<li><b>痕迹：</b>同涨同跌时国债超额收益有趋势（方差比大于 1，12 个月为负之后还会跌）；反着走时没有，国债在股灾里反而涨。</li>
<li><b>收益：</b>所以只在同涨同跌时打开的保险，应该比任何时候都开的保险少付保费，同时保住通胀熊市里的那部分。</li>
</ul>

<h2>2. 怎么做的</h2>
<p>先看股票和国债过去一段时间是同涨同跌，还是反着走。美国看过去 252 个交易日，其他国家看过去 36 个月。</p>
<ul><li><b>卡的做法：</b>股债同涨同跌时看 12 个月趋势，跌就不拿国债；其余时间一直拿。</li>
<li><b>看两种天数：</b>同上，但 12 个月和 1 个月的趋势各占一半。</li>
<li><b>一直看 12 个月：</b>不管同涨同跌还是反着走，任何时候趋势向下就不拿国债。</li></ul>
<p>美国每天算，扣成本；其他国家每月算，收益率、短期利率和股价都是月平均值，股价不含股息，当月的数据两个月以后才用。</p>
<details><summary>公式和符号</summary>
<p>同涨同跌记为状态 1（I = 1），反着走记为状态 0（I = 0）。上标 H1-12 是卡的做法，H1 两票是看两种天数；L 是 12 个月的趋势，V 是 1 个月的，向上记 +1，向下记 −1。</p>
<div class='formula'>$$\\rho_m=\\operatorname{{corr}}\\left(r^{{eq}},\\ r^{{bd}}\\right)_{{\\text{{过去 252 个交易日或 36 个月}}}},\\qquad I_m=\\mathbf 1[\\rho_m>0]$$</div>
<div class='formula'>$$x^{{\\text{{H1-12}}}}_{{m+1}}=\\begin{{cases}}\\mathbf 1[L_m>0] & I_m=1\\\\[2pt] 1 & I_m=0\\end{{cases}},\\qquad
x^{{\\text{{H1 两票}}}}_{{m+1}}=\\begin{{cases}}\\mathbf 1[\\tfrac12 L_m+\\tfrac12 V_m>0] & I_m=1\\\\[2pt] 1 & I_m=0\\end{{cases}}$$</div>
<div class='notation'>{n_state}</div>
<p>趋势有多强，用方差比（只用整整 12 个月都在同一种年代里的窗口）：</p>
<div class='formula'>$$\\mathrm{{VR}}_{{12}}=\\frac{{\\operatorname{{Var}}\\left(\\sum_{{k=0}}^{{11}} r^{{bd}}_{{m-k}}\\right)}}{{12\\,\\operatorname{{Var}}\\left(r^{{bd}}_m\\right)}}$$</div>
<div class='notation'>{n_vr}</div>
</details>

<h2>3. 道理的每一环，在数据里成不成立</h2>
{t_chk}

<h2>4. 收益曲线（美国，每日）</h2>
{c1}

<h2>5. 看过的四个国家，逐环细看（描述，不是证据）</h2>
<ul>
<li><b>“谁在亏”和“收益”两环方向都对。</b>股债 60/40 最差的月份里，同涨同跌时国债也在跌的，美国占 {bl['US']['state1']['share_bond_down']:.0%}、德国 {bl['DE']['state1']['share_bond_down']:.0%}、英国 {bl['GB']['state1']['share_bond_down']:.0%}；反着走时只有 {bl['US']['state0']['share_bond_down']:.0%}、{bl['DE']['state0']['share_bond_down']:.0%}、{bl['GB']['state0']['share_bond_down']:.0%}（表 3）。</li>
<li><b>“压力”和“痕迹”两环不整齐。</b>同涨同跌时国债跌得更多，但并不更久；英国的趋势强弱是反的（表 4）。</li>
<li><b>同涨同跌时只看 12 个月，三个国家都好过看两种天数</b>（表 7），换仓也少一半以上（美国每年 {vc['US']['h1_12_A']['switches_a_year']} 次对 {vc['US']['h1_2v_A']['switches_a_year']} 次）。</li>
<li><b>但比“一直看 12 个月”多出来的，几乎只有反着走时省下的保费。</b>美国每天算，两种做法的卡玛都是 {usd['h1_12_A']['calmar']:.3f}（什么都不做是 {usd['plain']['calmar']:.3f}）。</li>
</ul>
{t_bl}
{t_tr}
{t_bk}
{t_gs}
{t_vc}
<p><b>压力一环（成立）：</b>四个市场合起来，同涨同跌时开始的收益率上行段平均涨 {bp['pooled']['state1']['mean_rise_pp']:.2f} 个百分点，反着走时是 {bp['pooled']['state0']['mean_rise_pp']:.2f}；
但时长几乎一样（平均 {bp['pooled']['state1']['mean_months']} 对 {bp['pooled']['state0']['mean_months']} 个月，中位数 {bp['pooled']['state1']['median_months']} 对 {bp['pooled']['state0']['median_months']}）。
同涨同跌时大多在 2000 年以前，那时收益率本身高，同样的冲击涨的百分点更多，所以“走得更远”有一部分是收益率水平，不全是年代的缘故。</p>

<h2>6. 什么时候会失败</h2>
<p><b>最大的风险：熊市来了，开关整段没开。</b>1999 年及以后开始的 {len(late)} 段债券熊市里有 {len(off)} 段是这样（表 8）。卡的做法在这几段里等于什么都没做，60/40 的国债一侧分别亏 {off_loss.replace('-', '')} 个百分点；“一直看 12 个月”同样几段里分别少亏 {off_save.replace('+', '')} 个百分点。</p>
{t_sw}
<ul>
<li><b>同涨同跌时的牛市里来回付保费（说不清）：</b>收益率在跌的同涨同跌时月份里，卡的做法每年比什么都不做少赚 {wh['US']['cost_pct_a_year']:.2f}%（美国）、{wh['DE']['cost_pct_a_year']:.2f}%（德国）、{wh['GB']['cost_pct_a_year']:.2f}%（英国）。
事先的线：0.5% 以下算小，1% 以上算不成立；英国在中间。</li>
<li><b>同涨同跌时股灾时手上没国债（没有发生，手上没国债反而多赚）：</b>股票最差 5% 的月份落在同涨同跌的年代里，卡的做法反而多赚 {cr['US']['h1_minus_plain_pct']:.1f} 个百分点（美国）、{cr['DE']['h1_minus_plain_pct']:.1f}（德国）、{cr['GB']['h1_minus_plain_pct']:.1f}（英国）：那些股灾（1973–74、1987-10、1990-08）国债也在跌。</li>
<li><b>短的国债下跌 12 个月的趋势来不及（发生了）：</b>{sb['n']} 段短下跌里有 {sb['any_avoided']} 段躲掉了一部分，中位数是 0：大多数短下跌确实躲不掉，这是代价，不是否定。</li>
</ul>

<h2>7. 四个没看过的国家：方向对，太弱</h2>
<p>加拿大、澳大利亚、法国、瑞典，事先说好只看两次，2026-12-19 各看了一次，不会再看。两个可疑的数按缺失处理。</p>
<ul>
<li><b>第一次：</b>同涨同跌时，12 个月趋势能不能看出国债接下来 3 个月的收益。</li>
<li><b>第二次：</b>反着走时，同一个趋势能不能看出。如果和第一次一样强，分年代就没用。</li>
</ul>
<details><summary>公式和符号</summary>
<div class='formula'>$$r^{{bd}}_{{m+2:m+4}}-\\bar r^{{bd}}_{{c}}=b\\,\\left(L_m-\\bar L_c\\right)+\\varepsilon,$$</div>
<p>第一次检验只用 $I_m=1$ 的月份，第二次只用 $I_m=0$ 的月份。</p>
<div class='notation'>{n_p7}</div>
</details>
{t_p7}
{c2}
<p><b>怎么读：</b>两个方向都和卡写的一样，但都和零分不开。两种年代的差是 {pwr["gap_between_states"]["slope_pct"]:.2f} 个百分点，t 只有 {pwr["gap_between_states"]["t_if_independent"]:.2f}（由上面两行推算，不是新的检验）。</p>
<p><b>事先写死的规则：</b>第一次的 t 到 1.65 才往下做，不到 1.0 就关掉，中间就收窄。它是 {k1["t"]:.2f}，离 1.0 只差 {k1["t"] - 1:.2f}，不能当成“过线”。</p>

<h2>8. 失败复盘：为什么这么弱（只用看过的国家）</h2>
<p>四个新国家不再切分：再看一刀就是又一次检验。下面全部是美国、德国、英国的重新切分，是描述，不是证据。</p>
<p><b>① 断在哪一环：收益。</b>卡说“同涨同跌时趋势能看出国债的收益”，新国家上的差只有老国家的 {pwr["found_over_seen"]:.0%}，t {k1["t"]:.2f}，没到 1.65。</p>
{t_pw}
<p><b>② 为什么：“同涨同跌时”可能只是在代表收益率长期上升的年代。</b>同一个斜率，按收益率见顶的 1981-12 切开：之前 {er["to_1981"]["slope_pct"]:+.2f}（t {er["to_1981"]["t"]:.2f}），之后 {er["from_1982"]["slope_pct"]:+.2f}（t {er["from_1982"]["t"]:.2f}）。1982 年以后股债仍然同涨同跌的那些年里，三个国家上都看不到 12 个月的趋势的预测力。两点保留：切点是看到结果之后选的；两段之差的 t 约 {FR["eras"]["gap_t_if_independent"]:.1f}（假设两段独立），分不清是真的变了还是运气。</p>
{t_era}
<p><b>③ 逐段看：</b>同涨同跌时因为趋势向下而空仓的一共 {cs["all"]["n"]} 段，躲对（空仓期间国债确实亏钱）{cs["won"]["n"]} 段，躲错 {cs["lost"]["n"]} 段。
1981 年以前 {cs["to_1981"]["n"]} 段里对 {cs["to_1981"]["won"]} 段，1982 年以后 {cs["from_1982"]["n"]} 段里只对 {cs["from_1982"]["won"]} 段。躲对的通常更长（中位数 {cs["won"]["median_months"]:.0f} 个月，躲错的 {cs["lost"]["median_months"]:.1f} 个月），但进场时看不出来：进场时的 12 个月跌幅两组差不多（中位数 {cs["won"]["median_trend_at_start_pct"]:.1f}% 对 {cs["lost"]["median_trend_at_start_pct"]:.1f}%）。</p>
{t_cs}
<p><b>④ 斜率为正，也不等于保险赚钱。</b>趋势向下之后 3 个月，国债同涨同跌时平均是 {sc["US"]["state1"]["mean_next3_after_down_pct"]:+.2f}%（美国）、{sc["DE"]["state1"]["mean_next3_after_down_pct"]:+.2f}%（德国）、{sc["GB"]["state1"]["mean_next3_after_down_pct"]:+.2f}%（英国），接近零；差别主要来自趋势向上之后赚得多。空仓平均省不下多少，省下的集中在少数几次大熊市。</p>
<p><b>⑤ 别的选择会不会更好（同样的月份、同样的成本）：</b></p>
{t_scope}
{fold(t_nb, "表 14 · 点开看：换十种设定，同涨同跌时的斜率都为正，但只有一种的 t 过 2")}
<p><b>⑥ 该加什么（都是看到结果之后写的，没有检验）：</b></p>
<ul>
<li><b>换一个开关：</b>不用股债相关（它说的是国债能不能对冲），改用“政策利率或通胀在上升”（它说的是国债为什么会一直跌）。机制更直接，1999 年以后反着走时的熊市（表 8）也可能抓到。难处是案例少：1999 年以后持续的熊市在四个国家上只有 {len(late)} 段。</li>
<li><b>不用开关：</b>回到 IDEA-103 的“一直看 12 个月”。它在老国家上和卡的做法几乎一样，也不需要判断年代。这不是新假设。</li>
<li><b>要分清得要多少数据：</b>如果真实效果就是新国家上看到的这么大，要有一半的机会到 1.65，需要现在 {pwr["data_multiple_for_even_chance_if_found_size"]:.1f} 倍的数据。我判断很难凑到这么多独立的市场和年份。</li>
</ul>

<h2>9. 看到的，没有检验过</h2>
<ul>
<li>美国的年代几乎就是日历：1968–97 年几乎一直同涨同跌，2001 年以后几乎一直反着走。所以美国数据分不开“同涨同跌”和“那个年代”。</li>
<li>卡的做法在 2000 年以后几乎等于“一直拿国债”。这正是 2022 年要回答的问题：开关能不能在下一次通胀熊市开始前及时打开。</li>
<li>可以做空的版本在美国卡玛更高，但在英国同涨同跌时是亏的（表 6）；做空不稳定。</li>
</ul>

<h2>10. 接下来</h2>
<p>研究主管 2026-12-19 决定：收窄，不再花试验，卡保留并写明结果。“按年代开关国债保险”这条线停在这里。两条失败条件（熊市里开关一直没开；效果只出现在 1982 年以前）已补到卡上，注明是检验之后加的。“政策利率或通胀在上升”这个开关没有检验过，作为线索记在卡上。</p>

<h2>11. 数据和出处</h2>
<details><summary>数据检查、事先列好的时间段、每个数字从哪来</summary>
{t_dq}
{t_p1}
{t_p4}
{t_p8}
{t_src}
{books_table(specs, label="表 20 · 每本账是什么（图 1）")}
</details>
"""
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>IDEA-104 只在股债一起跌的年代减国债</title>
<style>{css}</style>{plotly_script()}
<script>window.MathJax={{tex:{{inlineMath:[['$','$']]}}}};</script><script async src='https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js'></script>
</head><body>{body}
</body></html>
"""
    out = HERE / "2026-12-19_IDEA-104_通胀状态买保险_数据探索.html"
    # the lead's own box is carried over word for word; only the lead writes it (tools/lead_note.py)
    old_page = out.read_text() if out.exists() else ""
    box = re.search(r'<section id="lead-note".*?</section>', old_page, flags=re.S)
    if box:
        page = page.replace("</h1>", "</h1>" + box.group(0), 1)
    out.write_text(page)
    print(
        "wrote", HERE / "2026-12-19_IDEA-104_通胀状态买保险_数据探索.html", len(page) // 1024, "KB"
    )


if __name__ == "__main__":
    main()
