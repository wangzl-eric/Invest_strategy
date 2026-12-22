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
STATUS = {"holds": "成立", "refuted": "被否定", "undecided": "未定"}
LINK = {"who": "谁", "pressure": "压力", "trace": "痕迹", "returns": "收益"}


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
        "d12_A": BookSpec("M-118 60/40 + 只用 12 个月那票的保险 A（G164 变体）", "过去 252 个交易日债券超额收益为正才持有债券，不看状态", "#2ca02c",
                          excess=True, holds="股票、十年期国债", differs="不看状态，任何时候都保险"),
        "h1_2v_A": BookSpec("M-114 60/40 + 只在股债正相关时保险，两票 A（G160 事后 H1）", "相关 ≤ 0 时一直持有债券；> 0 时 12 个月、1 个月两票平均为正才持有",
                            "#9467bd", dash="dot", excess=True, holds="股票、十年期国债", differs="状态 1 里多一票（1 个月）"),
        "h1_12_A": BookSpec("M-119 60/40 + 只在股债正相关时保险，只用 12 个月 A（G168 H1-12）", "相关 ≤ 0 时一直持有债券；> 0 时 12 个月那票为正才持有",
                            "#1f77b4", main=True, excess=True, holds="股票、十年期国债", differs="主账（卡 IDEA-104 的规则）"),
    }  # fmt: skip
    x = d["pos_h1_12_A"].ffill().fillna(1.0)
    hold = pd.DataFrame({"EQ": 60.0, "UST10": 40.0 * x}, index=d.index)
    c1 = book_chart(d[list(specs)], specs, holdings=hold, holdings_book="h1_12_A",
                    labels={"EQ": "美股市场（Ken French）", "UST10": "十年期国债（FRED 构造）"}, sleeves={"EQ": "equity", "UST10": "rates"},
                    marks=[("1973-01-02", "1973–74"), ("2000-01-03", "2000 起几乎都是状态 0")],
                    presets=[("全程", "1963-01-02"), ("1982 起", "1982-01-04"), ("2000 起", "2000-01-03")],
                    element_id="c1", fig_label="图 1", table_label="表 5",
                    caption="美国 1963-01 至 2021-12（训练期，DX136），每日。超额收益（相对三个月国库券），扣成本（仓位每变 1 个单位扣 2 个基点）。"
                            "持仓面板是 M-119 的目标权重：股票 60%，债券 40% × x。这是看过 G160 的市场上的描述，不是证据。")  # fmt: skip

    # ---------------------------------------------------------------- tables
    t_src = tbl(["内容", "数字的性质", "生成时间（新加坡）", "读到"], [
        ["G160 的收益（H1 两票、只用 12 个月、两票、不加保险；美、德、英、日）", "重跑 G160 的函数，和它 2026-12-19 存下的收益逐项对比，一致到 8 位小数（复现，不是新结果）", t_ctx, "2021-12-31"],
        ["H1-12（M-119）和九项检验（表 3、表 6–11）", "新运行，沙盒，不计数（DX136）；在看过的市场上，<b>只是描述</b>", t_ctx, "2021-12-31"],
        ["标准面板 P1、P4、P8（表 12–14）和图 1", "新运行，沙盒，描述", t_pan, "2021-12-31"],
        ["新市场的数据检查（表 15）", "新拉取的数据，只看序列自身的水平：覆盖、起止、缺月、跳动；没有算收益", t_dq, "参考月 2021-11"],
        ["两次 P7 预测检验（表 16、图 2 蓝点）", "<b>正式记录的计数检验</b>，主人签收数据（DX152）后各跑一次", when(log, "p7_looks_counted"), "2021-12-31"],
        ["失败复盘（表 17–21、图 2 灰点）", "新运行，沙盒，描述；只用美、德、英、日，新市场只引用表 16", when(log, "failure_review_seen_markets"), "2021-12-31"],
    ], "表 1 · 数字从哪来")  # fmt: skip

    rows = []
    for k, r in res.items():
        lk = r["link"]
        lk = LINK.get(
            lk, "失败条件 " + lk.split(":", 1)[-1] if lk.startswith("failure:") else lk
        )
        rows.append(
            [
                f"<code>{k}</code>",
                lk,
                r["implication"],
                r["refuted_if"],
                f"<b>{STATUS[r['status']]}</b>",
            ]
        )
    t_chk = tbl(["检验", "链条环节", "推论（计划里写的）", "什么算否定（事先写定）", "结果"], rows,
                "表 3 · 九项描述性检验（eda_plan.md 第 2 节，2026-12-19 02:59 提交，早于任何数据）",
                "“有状态 1 数据的市场”= 美国、德国、英国（日本 2005–21 几乎全在状态 0，只有 1 个月在状态 1）。")  # fmt: skip

    t_bl = tbl(["市场", "状态 0：最差月份数", "状态 0：其中债券也跌", "状态 1：最差月份数", "状态 1：其中债券也跌"],
               [[NAME[c], bl[c]["state0"]["months"], pc(bl[c]["state0"]["share_bond_down"], 0)[1:], bl[c]["state1"]["months"],
                 pc(bl[c]["state1"]["share_bond_down"], 0)[1:] if bl[c]["state1"]["share_bond_down"] is not None else "—"] for c in SEEN],
               "表 6 · 谁在亏：60/40 最差 10% 的月份里，债券超额收益也为负的比例", "事先写的“预期”是状态 1 ≥ 60%、状态 0 ≤ 40%，只有德国两条都满足；方向三个市场都对，差距 30–36 个百分点。按事先的规则记为“未定”。")  # fmt: skip
    t_tr = tbl(["市场", "状态 0：VR12", "状态 0：跌票后 3 个月 − 涨票后", "状态 1：VR12", "状态 1：跌票后 3 个月 − 涨票后"],
               [[NAME[c], tr[c]["state0"]["vr12"] or "—", pp(tr[c]["state0"]["next3_after_down_minus_up_pct"], 2) + " 个百分点",
                 tr[c]["state1"]["vr12"] or "—", (pp(tr[c]["state1"]["next3_after_down_minus_up_pct"], 2) + " 个百分点") if tr[c]["state1"]["next3_after_down_minus_up_pct"] is not None else "—"]
                for c in SEEN],
               "表 7 · 痕迹：债券在状态 1 里是不是更有趋势", "VR12 > 1 = 有趋势（12 个月的波动大于 12 个单月加起来）。英国反了（1.41 对 1.53）；德国状态 0 也 > 1。"
               "“跌票后 − 涨票后”是 12 个月那票为负之后 3 个月的债券超额收益，减去为正之后的；负数 = 跌了还会跌。这是在看过的市场上描述，不是预测检验。")  # fmt: skip
    t_bk = tbl(["市场", "不加保险", "只用 12 个月 A（任何时候都保险）", "H1 两票 A", "<b>H1-12 A（卡的规则）</b>", "H1-12 B"],
               [[NAME[c]] + [f"{bk[c]['monthly'][k]['calmar']:.3f} / {pc(bk[c]['monthly'][k]['max_dd'])}" for k in ("plain", "d12_A", "h1_2v_A", "h1_12_A", "h1_12_B")] for c in SEEN]
               + [["美国（每日）"] + [f"{usd[k]['calmar']:.3f} / {pc(usd[k]['max_dd'])}" for k in ("plain", "d12_A", "h1_2v_A", "h1_12_A")] + ["—"]],
               "表 8 · 收益：Calmar / 最大回撤（月度，扣成本；美国另列每日）",
               "海外的 Calmar 很小，是因为股票腿是不含股息的价格指数减本国 3 个月利率，60/40 的超额收益被系统性压低。只比同一市场里各账本之间的差。")  # fmt: skip
    t_gs = tbl(["账本", *[f"{NAME[c]} 状态 0" for c in SEEN], *[f"{NAME[c]} 状态 1" for c in SEEN]],
               [[nm] + [pp(g[c][k]["state0"]) for c in SEEN] + [pp(g[c][k]["state1"]) for c in SEEN]
                for k, nm in (("d12_A", "只用 12 个月 A"), ("both_A", "两票一直用 A（M-110 的月度对应）"), ("h1_2v_A", "H1 两票 A"), ("h1_12_A", "<b>H1-12 A</b>"), ("h1_12_B", "H1-12 B"))],
               "表 9 · 比不加保险多赚多少，按当月用的状态拆开（月度差相加，百分点）",
               "读法：H1 在状态 0 等于不加保险，所以状态 0 一栏接近 0（只剩成本）。美国例外（−1.0）：表里按月初的状态归类，状态在月中切换的月份会留下一点差。两行状态 0 的差就是 H1 省下的保费。")  # fmt: skip
    t_vc = tbl(["市场", "H1-12：状态 1 多赚", "H1-12：每年换仓", "H1 两票：状态 1 多赚", "H1 两票：每年换仓"],
               [[NAME[c], pp(vc[c]["h1_12_A"]["state1_gain_pct"]) + " 个百分点", vc[c]["h1_12_A"]["switches_a_year"], pp(vc[c]["h1_2v_A"]["state1_gain_pct"]) + " 个百分点",
                 vc[c]["h1_2v_A"]["switches_a_year"]] for c in SEEN],
               "表 10 · 状态 1 里用一票还是两票")  # fmt: skip
    t_sw = tbl(["市场", "债券熊市", "月数", "债券累计亏损", "状态从哪个月开", "开之前亏掉的比例"],
               [[NAME[b["market"]], b["bear"], b["months"], f"{b['sleeve_loss_pct']:+.1f}%", b["state_on_from"] or "<b>整段都没开</b>",
                 "—" if b["share_before_switch"] is None else f"{max(b['share_before_switch'], 0):.0%}"] for b in sw["bears"]],
               "表 11 · 失败条件 1：状态是不是在熊市亏钱之前就开了（持续的债券熊市，G157 的定义：至少 9 个月、收益率至少涨 1.25 个百分点）",
               f"{sw['n']} 段里平均 {sw['mean_share_clipped']:.0%} 的亏损发生在状态打开之前（事先的线是三分之一）。但 1999 年及以后开始的 {len(late)} 段里，有 {len(off)} 段状态整段都没开（{off_txt}），H1 在这几段里拿满了债券的亏损。")  # fmt: skip

    t_p1 = tbl(["市场", "频率", "样本", "持仓月数", "状态 1 的时间", "状态切换次数", "复现 G160"],
               [[NAME[c], {"daily": "每日", "monthly": "月度"}[P["P1"][c]["freq"]], " 至 ".join(P["P1"][c]["sample"]), P["P1"][c]["months"],
                 f"{P['P1'][c]['state1_share']:.0%}", P["P1"][c]["state_switches"], "✓" if all(P["P1"][c]["reproduced_g160"].values()) else "✗"] for c in SEEN],
               "表 12 · P1 输入和信号审计（看过的四个市场）",
               "美国的输入（FRED DGS10、DTB3 已签收，Ken French 抽查过）在 G157、G164 审过；德、英、日的三个序列在 G160 审过（无缺月）。")  # fmt: skip
    wins = list(P["P4"]["US"]["windows"])
    t_p4 = tbl(["市场", "窗口", "状态 1 时间", "不加保险", "只用 12 个月 A", "H1 两票 A", "H1-12 A"],
               [[NAME[c], w, f"{v['state1_share']:.0%}"] + [f"{pc(v[k]['ret'])}（回撤 {pc(v[k]['dd'])}）" for k in ("plain", "d12_A", "h1_2v_A", "h1_12_A")]
                for c in SEEN for w, v in P["P4"][c]["windows"].items()],
               "表 13 · P4 命名窗口（计划里事先列的：" + "、".join(wins) + "）：窗口内累计收益和窗口内最大回撤（月度）")  # fmt: skip
    t_p8 = tbl(["市场", "和“只用 12 个月”的保险收益", "和“两票一直用”（IDEA-103 M-110）", "和股票超额收益", "月数"],
               [[NAME[c], P["P8"][c]["d12"], P["P8"][c]["m110"], P["P8"][c]["eq"], P["P8"][c]["months"]] for c in SEEN],
               "表 14 · P8 冗余：H1-12 每月比不加保险多赚的部分，和别的东西的相关系数",
               "0.86–0.97：在有状态 1 的三个市场里，H1-12 的收益差几乎就是“只用 12 个月”的收益差；状态只决定了状态 0 里不付保费。")  # fmt: skip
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
                    f"<code>{sid}</code>",
                    x["first"],
                    x["last"],
                    x["months"],
                    x["missing_inside"],
                    len(x["jumps"]),
                    "；".join(warn) or "—",
                ]
            )
    t_dq = tbl(["市场", "序列", "起", "止（读到）", "月数", "缺月", "大跳动", "WARN"], rows,
               "表 15 · 新市场的数据检查（只看水平，读到参考月 2021-11；规则同 G160：利率单月变动 > 1.5 个百分点、股价单月 > 20% 记为跳动）",
               "荷兰：FRED 上没有 IRLTLT01NLM156N（拉取返回空），按计划退出，三个序列都没入湖。瑞士：3 个月利率 1999-07 才开始，晚于计划的 1995-01，退出。"
               "两处按缺失处理（主人 2026-12-19 决定，DX152）：澳大利亚 3 个月利率 1969-11（0.00，坏值）、法国股价 1982-03（−24.5% 后一个月 +27.7%，疑似坏值，没有用第二来源核实）。1987、2008-10、2020-03 的股价大跌和瑞典 1992 年克朗危机的利率跳升对得上已知事件；其余利率跳动多在 1970–90 年代的高利率时期，没有逐个核实。完整摘要：data_validation.md。")  # fmt: skip

    # ---------------------------------------------------------------- the looks and the failure review
    LK = {x["look_id"]: x for x in json.loads((HERE / "p7_looks.json").read_text())}
    FR = json.loads((R / "failure_review.json").read_text())
    k1, k0 = LK["P7-1"], LK["P7-2"]
    b1, b0 = k1["slope"], k0["slope"]
    pwr, sc, cs, er = FR["power"], FR["same_code"], FR["case_split"], FR["eras"]["US_DE_GB"]  # fmt: skip
    t_look, t_fr = when(log, "p7_looks_counted"), when(log, "failure_review_seen_markets")  # fmt: skip
    old = sc["US_DE_GB"]
    t_p7 = tbl(["检验", "斜率 b（每票，3 个月，百分点）", "t", "单边 p", "BH 调整后 p", "平均秩相关", "市场月数", "计划要求", "结果"], [
        ["<b>P7-1 状态 1</b>", f"{100 * b1:+.3f}", f"{k1['t']:.2f}", f"{k1['p_value']:.2f}", f"{k1['bh_adjusted_p']:.2f}", f"{k1['ic_mean']:+.3f}", k1["n"], "b > 0；t ≥ 1.65 才写规格，t < 1.0 关闭", "方向对，强度不够"],
        ["<b>P7-2 状态 0</b>", f"{100 * b0:+.3f}", f"{k0['t']:.2f}", f"{k0['p_value']:.2f}", f"{k0['bh_adjusted_p']:.2f}", f"{k0['ic_mean']:+.3f}", k0["n"], "不显著为正，且没有 P7-1 强", "满足"],
    ], "表 16 · 两次计数检验（加拿大、澳大利亚、法国、瑞典，合并，到 2021-12-31）",
       f"记录的正式结果，{t_look} 各跑一次，家族 ts_momentum（BH 调整时这一族有 {k0['n_family_specs']} 个规格）。荷兰、瑞士按计划退出，所以是 4 个市场，不是计划里的 6 个。")  # fmt: skip
    bars = [("新市场 · 状态 1（P7-1，证据）", 100 * b1, 100 * b1 / k1["t"], "#1f77b4"), ("新市场 · 状态 0（P7-2，证据）", 100 * b0, 100 * b0 / k0["t"], "#1f77b4"),
            ("美德英 · 状态 1（描述）", old["state1"]["slope_pct"], old["state1"]["slope_pct"] / old["state1"]["t"], "#999999"),
            ("美德英 · 状态 0（描述）", old["state0"]["slope_pct"], old["state0"]["slope_pct"] / old["state0"]["t"], "#999999")][::-1]  # fmt: skip
    fig = {"data": [{"type": "scatter", "mode": "markers", "x": [x[1] for x in bars], "y": [x[0] for x in bars], "marker": {"size": 11, "color": [x[3] for x in bars]},
                     "error_x": {"type": "data", "array": [1.96 * x[2] for x in bars], "color": "#888", "thickness": 1.5},
                     "hovertemplate": "%{y}<br>斜率 %{x:.3f} 个百分点<br>95% 区间 ± %{error_x.array:.2f}<extra></extra>"}],
           "layout": {"height": 270, "margin": {"l": 215, "r": 20, "t": 10, "b": 45}, "plot_bgcolor": "#fff", "xaxis": {"title": {"text": "斜率 b：12 个月那票每高 1，之后 3 个月债券多赚的百分点"}, "zeroline": True, "zerolinecolor": "#333", "gridcolor": "#eee"}}}  # fmt: skip
    c2 = ("<p class='cap'>图 2 · 斜率和 95% 区间：新市场（蓝）和想法的来源市场（灰）</p><div id='c2'></div>"
          f"<script>Plotly.newPlot('c2',{json.dumps(fig['data'], ensure_ascii=False)},{json.dumps(fig['layout'], ensure_ascii=False)},{{displayModeBar:false,responsive:true}});</script>"
          "<p class='note'>看什么：状态 1 的点都在零右边，但新市场的区间盖住了零，也盖住了老市场的值，所以既不能说有，也不能说没有。灰点用和检验同一段代码算，是沙盒描述。</p>")  # fmt: skip
    ch = pwr["chance_t_ge_1_65"]
    t_pw = tbl(["如果真实的斜率是", "每票 3 个月（百分点）", "P7-1 的 t 到 1.65 的机会"], [
        ["和老市场一样大", f"{pwr['seen_slope_pct']:.2f}", f"{ch['if_seen_size']:.0%}"], ["老市场的一半", f"{pwr['seen_slope_pct'] / 2:.2f}", f"{ch['if_half']:.0%}"],
        ["新市场上看到的大小", f"{100 * b1:.2f}", f"{ch['if_found_size']:.0%}"], ["零（没有效果）", "0.00", f"{ch['if_zero']:.0%}"],
    ], "表 17 · 这次检验能看见多大的效果",
       f"由记录的标准误（{pwr['se_p7_1_pct']:.2f} 个百分点）推算，正态近似。到 1.65 需要斜率 {pwr['slope_needed_for_t_1_65_pct']:.2f}，差不多就是老市场的大小；这张卡是看过老市场才写的，那个数字多半偏大。没有效果时 t 也有 {pwr['chance_t_ge_1_0']['if_zero']:.0%} 的机会超过 1.0。")  # fmt: skip
    t_era = tbl(["市场", "到 1981-12：斜率", "t", "1982 年起：斜率", "t"],
                [[nm, f"{e['to_1981']['slope_pct']:+.2f}", f"{e['to_1981']['t']:.2f}", f"{e['from_1982']['slope_pct']:+.2f}", f"{e['from_1982']['t']:.2f}"]
                 for nm, e in (("<b>美德英合并</b>", er), *((NAME[c], FR["eras"][c]) for c in ("US", "DE", "GB")))],
                "表 18 · 状态 1 里的斜率，按收益率见顶前后切开（每票 3 个月，百分点）", "描述。英国两段都接近零。")  # fmt: skip
    t_cs = tbl(["空仓段", "段数", "躲对", "空仓期间债券收益相加（百分点，负 = 省下）", "月数中位数"],
               [[nm, cs[k]["n"], cs[k]["won"], f"{cs[k]['sum_sleeve_pct']:+.1f}", f"{cs[k]['median_months']:.1f}"] for k, nm in
                (("all", "<b>全部</b>"), ("to_1981", "1981 年以前开始"), ("from_1982", "1982 年起开始"), ("six_months_or_more", "持续 6 个月以上"), ("under_six_months", "不到 6 个月"), ("US", "美国"), ("DE", "德国"), ("GB", "英国"))],
               "表 19 · 状态 1 里每一次空仓：对了多少、错了多少", "最大的几次：" + "、".join(f"{NAME[x['market']]} {x['start']}–{x['end']}（{x['sleeve_pct']:+.1f}%）" for x in sorted(FR["cases"], key=lambda x: x["sleeve_pct"])[:4])
               + "。债券收益是 100% 仓位的超额收益，不扣成本；美国这里用月度 36 个月相关，和图 1 的每日 252 日不同。逐段清单在 results/failure_review.json。")  # fmt: skip
    t_scope = tbl(["选择", *[f"{NAME[c]}：状态 1 / 状态 0" for c in ("US", "DE", "GB")]],
                  [[nm] + [f"{pp(g[c][k]['state1'])} / {pp(g[c][k]['state0'])}" for c in ("US", "DE", "GB")] for k, nm in
                   (("h1_12_A", "<b>卡的规则：状态 1 里看 12 个月，跌就空仓</b>"), ("h1_12_B", "同上，跌就做空"), ("h1_2v_A", "状态 1 里看两票，跌就空仓"), ("d12_A", "不看状态，12 个月，跌就空仓"), ("both_A", "不看状态，两票，跌就空仓"))],
                  "表 20 · 同样的事件，换一种做法：比不加保险多赚多少（百分点，月度差相加，扣成本）", "数字和表 9 相同，重排成对比。没有一种做法在三个市场都明显更好：做空在美、德更好，在英国是亏的。")  # fmt: skip
    t_nb = tbl(["相关窗口（月）", "趋势窗口（月）", "往后看（月）", "票的形式", "状态 1：斜率", "t", "状态 0：斜率", "t"],
               [[x["corr_months"], x["trend_months"], x["horizon"], {"sign": "正负号", "strength": "趋势强度"}[x["score"]], f"{x['state1']['slope_pct']:+.2f}", f"{x['state1']['t']:.2f}", f"{x['state0']['slope_pct']:+.2f}", f"{x['state0']['t']:.2f}"]
                for x in FR["neighbourhood"]],
               "表 21 · 参数邻域（美德英合并；第一行是计划的设定）",
               "看什么：状态 1 的斜率在 10 种设定里都为正，所以弱不是因为参数恰好选错；但只有一种的 t 过 2。往后看的月数不同，斜率大小不能直接比，看 t。")  # fmt: skip

    # ---------------------------------------------------------------- notation
    n_state = nt([
        ["\\rho_m", "rho m", "股票和债券超额收益的相关系数：美国是过去 252 个交易日（每日），海外是过去 36 个月（月度）", "无单位，−1 到 +1", f"美国 1970 年代各月平均 {P['P4']['US']['by_decade']['1970s']['rho_mean']:+.2f}，2010 年代 {P['P4']['US']['by_decade']['2010s']['rho_mean']:+.2f}（P4 面板）"],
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
        ["b", "b", "斜率：12 个月那票每高 1，接下来 3 个月的债券超额收益平均高多少（先在每个市场里去掉平均值，再合起来）", "小数/票", f"P7-1：{100 * b1:+.3f} 个百分点"],
        ["\\bar L_c,\\ \\bar r^{bd}_c", "L 拔、r 拔", "市场 c 自己的平均值：先减掉，只比同一市场里时间上的高低，不比市场之间", "票 / 小数", "—"],
        ["t", "t 统计量", "斜率除以它的标准误；标准误用 Driscoll–Kraay，同时照顾同月各市场的相关和 3 个月窗口的重叠", "无单位", f"P7-1：{k1['t']:.2f}；写规格至少要 1.65"],
        ["r^{bd}_{m+2:m+4}", "r bd m 加 2 到 m 加 4", "第 m 月的数据在 m+2 月才用（月平均值 + 发布滞后），所以看的是 m+2 到 m+4 三个月", "小数", "—"],
    ])  # fmt: skip

    css = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1120px;margin:24px auto;padding:0 16px;color:#222;line-height:1.6}
h1{font-size:23px}h2{font-size:19px;margin-top:30px;border-bottom:1px solid #ddd}table{border-collapse:collapse;font-size:13px;margin:6px 0 4px}
td,th{border:1px solid #ddd;padding:4px 7px;text-align:left}th{background:#f4f4f4}.cap{font-weight:600;margin:14px 0 2px}.note{font-size:12px;color:#666}
.verdict{background:#f0f6ff;border-left:4px solid #1f77b4;padding:10px 14px}.formula{background:#f8f8f8;padding:8px 12px}
.disc{background:#fffbe6;border-left:4px solid #e0a800;padding:8px 14px}.toc{background:#f6f8fa;padding:8px 14px;font-size:13px}
.notation h3{font-size:14px;margin:8px 0 2px}.notation table{font-size:12.5px}"""
    body = f"""
<h1>IDEA-104 的 EDA：久期保险只在股债正相关（通胀）状态里打开（G168，1963–2021 训练期）</h1>
<p class='note'>2026-12-19 · 研究员会话 rf-team-g160-bond-state · 目标 G168 · 卡 IDEA-104 · 数据只到 2021-12-31（训练期沙盒，DX136）·
计划 eda_plan.md 在任何数据之前提交（2026-12-19 02:59）· 沙盒运行 {sum(not x.get('counted_look') and x['event'] != 'lead_verification_disclosure' for x in log)} 条，不计数；计数的预测检验 2 次，{t_look} 运行。记录在 <code>sandbox_log.jsonl</code>。</p>
<div class='disc'><b>事先说明：</b>IDEA-104 是看过 G160 的结果之后才写的卡。美国、德国、英国、日本这四个市场 G160 都看过，所以本页这四个市场的数字<b>只是描述</b>，
不能算证据。能算证据的只有第 7 节在 4 个没看过的市场（加拿大、澳大利亚、法国、瑞典）上的两次预测检验（表 16）。第 8 节的复盘也只用看过的市场，是看到结果之后写的。
2022 年的债券熊市不读，留给以后一次性的检验。</div>
<div class='toc'><b>目录：</b>结论 · 1. 经济链条 · 2. 怎么做的（公式和符号说明）· 3. 九项检验（表 3）· 4. 收益曲线（图 1、表 5）· 5. 链条逐环（表 6–10）·
6. 失败条件（表 11）· 7. 两次预测检验：结果（表 16、图 2、表 15）· 8. 失败复盘（表 17–21）· 9. 标准面板（表 12–14）· 10. 观察 · 11. 接下来 · 表 1 数字从哪来 · 表 2 每本账是什么</div>
<div class='verdict'><b>结论：新市场上的两次检验方向对，但太弱，不能写规格。P7-1（状态 1）t = {k1["t"]:.2f}，P7-2（状态 0）t = {k0["t"]:.2f}。按事先写死的规则，建议是 narrow（缩小，不写规格）。</b><br>
<b>失败复盘（第 8 节）指向一个更坏的解释：</b>在看过的市场上，状态 1 里的预测力只出现在 1981 年以前、收益率长期上升的年代（斜率 {er["to_1981"]["slope_pct"]:+.2f}，t {er["to_1981"]["t"]:.2f}）；1982 年以后是 {er["from_1982"]["slope_pct"]:+.2f}（t {er["from_1982"]["t"]:.2f}）。
“股债正相关”可能只是在代表那个年代，不是趋势的原因；但两段之差的 t 约 {FR["eras"]["gap_t_if_independent"]:.1f}，这是线索，不是证明。我的看法：这张卡不值得再花一次试验；要继续，应该换状态的定义，写成新卡。<br>
<b>看过的四个市场上的描述（不是证据）：</b><br>
① <b>“谁在亏”和“收益”两环，美、德、英方向都对；“压力”和“痕迹”两环不整齐。</b>压力：状态 1 的债券下跌幅度更大，但并不更久，美国反而更短（平均 {bp['by_market']['US']['state1']['mean_months']} 对 {bp['by_market']['US']['state0']['mean_months']} 个月）；痕迹：英国的方差比是反的（状态 1 {tr['GB']['state1']['vr12']}，状态 0 {tr['GB']['state0']['vr12']}）。60/40 最差的月份里，状态 1 有 {bl['US']['state1']['share_bond_down']:.0%}/{bl['DE']['state1']['share_bond_down']:.0%}/{bl['GB']['state1']['share_bond_down']:.0%}
（美/德/英）的月份债券也在跌，状态 0 只有 {bl['US']['state0']['share_bond_down']:.0%}/{bl['DE']['state0']['share_bond_down']:.0%}/{bl['GB']['state0']['share_bond_down']:.0%}（表 6）；
12 个月那票为负之后 3 个月，债券在状态 1 里平均再少赚 {abs(tr['US']['state1']['next3_after_down_minus_up_pct']):.2f}/{abs(tr['DE']['state1']['next3_after_down_minus_up_pct']):.2f}/{abs(tr['GB']['state1']['next3_after_down_minus_up_pct']):.2f} 个百分点（表 7）；
H1-12 在状态 1 比不加保险多赚 {g['US']['h1_12_A']['state1']:+.1f}/{g['DE']['h1_12_A']['state1']:+.1f}/{g['GB']['h1_12_A']['state1']:+.1f} 个百分点（表 9）。<br>
② <b>状态 1 里只用 12 个月那票，三个市场都好过两票</b>（表 10），换仓也少一半以上（美国每年 {vc['US']['h1_12_A']['switches_a_year']} 次对 {vc['US']['h1_2v_A']['switches_a_year']} 次）。这和 G160 表 13 一致。<br>
③ <b>但 H1-12 比“只用 12 个月”多出来的，几乎只有状态 0 里省下的保费</b>：美国 {g['US']['h1_12_A']['state0'] - g['US']['d12_A']['state0']:.1f}、德国 {g['DE']['h1_12_A']['state0'] - g['DE']['d12_A']['state0']:.1f}、英国 {g['GB']['h1_12_A']['state0'] - g['GB']['d12_A']['state0']:.1f}、日本 {g['JP']['h1_12_A']['state0'] - g['JP']['d12_A']['state0']:.1f} 个百分点（整个样本加起来）。
两者的收益差相关 {P['P8']['US']['d12']}/{P['P8']['DE']['d12']}/{P['P8']['GB']['d12']}（表 14）；美国每日 Calmar {usd['h1_12_A']['calmar']:.3f} 对 {usd['d12_A']['calmar']:.3f}，一样（不加保险 {usd['plain']['calmar']:.3f}）。<br>
④ <b>最大的风险在失败条件 1：</b>1999 年及以后开始的 {len(late)} 段债券熊市里有 {len(off)} 段，状态整段都没开（表 11：{off_txt}）。
H1 在这几段里等于不加保险，60/40 的债券一侧分别亏 {off_loss} 个百分点；“只用 12 个月”在同样几段里分别少亏 {off_save} 个百分点。<br>
⑤ <b>新市场：</b>6 个里 4 个能用（荷兰在 FRED 上没有长期收益率，瑞士 3 个月利率 1999 年才开始，都按事先的规则退出）；检查为 WARN，有一个坏值（澳大利亚 1969-11 的 3 个月利率 = 0.00）和一个疑似坏值（法国 1982-03 的股价），主人已签收，两个都按缺失处理（DX152）。</div>

<h2>1. 经济链条</h2>
<ul>
<li><b>谁：</b>把长久期当对冲拿着的人（平衡基金、负债驱动的机构）。在通胀状态里债券和股票一起跌，他们两头亏，往往卖得晚。</li>
<li><b>压力：</b>通胀状态里，通胀和政策利率的意外是一串一串来的，收益率一步步重新定价，债券的跌势更持久。</li>
<li><b>痕迹：</b>状态 1 里债券超额收益有趋势（VR12 > 1，12 个月为负之后还会跌）；状态 0 里没有，债券在股灾里反而涨。</li>
<li><b>收益：</b>所以只在状态 1 打开的保险，应该比任何时候都开的保险少付保费，同时保住通胀熊市里的那部分。</li>
</ul>

<h2>2. 怎么做的</h2>
<p>状态（和 G160 一样，代码直接导入）：</p>
<div class='formula'>$$\\rho_m=\\operatorname{{corr}}\\left(r^{{eq}},\\ r^{{bd}}\\right)_{{\\text{{过去 252 个交易日或 36 个月}}}},\\qquad I_m=\\mathbf 1[\\rho_m>0]$$</div>
<p>卡的规则 H1-12，和事后版本 H1 两票：</p>
<div class='formula'>$$x^{{\\text{{H1-12}}}}_{{m+1}}=\\begin{{cases}}\\mathbf 1[L_m>0] & I_m=1\\\\[2pt] 1 & I_m=0\\end{{cases}},\\qquad
x^{{\\text{{H1 两票}}}}_{{m+1}}=\\begin{{cases}}\\mathbf 1[\\tfrac12 L_m+\\tfrac12 V_m>0] & I_m=1\\\\[2pt] 1 & I_m=0\\end{{cases}}$$</div>
<div class='notation'>{n_state}</div>
<p>趋势有多强，用方差比（只用整整 12 个月都在同一个状态里的窗口）：</p>
<div class='formula'>$$\\mathrm{{VR}}_{{12}}=\\frac{{\\operatorname{{Var}}\\left(\\sum_{{k=0}}^{{11}} r^{{bd}}_{{m-k}}\\right)}}{{12\\,\\operatorname{{Var}}\\left(r^{{bd}}_m\\right)}}$$</div>
<div class='notation'>{n_vr}</div>
<p>美国是每日账本（G164 的 60/40 代理，扣成本）；海外是月度，长期收益率、3 个月利率、股价指数都是 OECD 的月平均值，股价不含股息，第 m 月的数据 m+2 月才用（G160 的做法）。</p>

<h2>3. 九项检验</h2>
{t_chk}

<h2>4. 收益曲线（美国，每日）</h2>
{c1}

<h2>5. 链条逐环</h2>
{t_bl}
{t_tr}
{t_bk}
{t_gs}
{t_vc}
<p><b>压力一环（bond_bear_persistence，成立）：</b>四个市场合起来，状态 1 开始的收益率上行段平均涨 {bp['pooled']['state1']['mean_rise_pp']:.2f} 个百分点，状态 0 的 {bp['pooled']['state0']['mean_rise_pp']:.2f}；
但时长几乎一样（平均 {bp['pooled']['state1']['mean_months']} 对 {bp['pooled']['state0']['mean_months']} 个月，中位数 {bp['pooled']['state1']['median_months']} 对 {bp['pooled']['state0']['median_months']}）。
状态 1 大多在 2000 年以前，那时收益率本身高，同样的冲击涨的百分点更多，所以“走得更远”有一部分是收益率水平，不全是状态。</p>

<h2>6. 失败条件</h2>
{t_sw}
<ul>
<li><b>状态 1 的牛市里来回付保费（rates_falling，未定）：</b>收益率在跌的状态 1 月份里，H1-12 每年比不加保险少赚 {wh['US']['cost_pct_a_year']:.2f}%（美国）、{wh['DE']['cost_pct_a_year']:.2f}%（德国）、{wh['GB']['cost_pct_a_year']:.2f}%（英国）。
事先的线：0.5% 以下算小，1% 以上算否定；英国在中间。</li>
<li><b>状态 1 里股灾时手上没债券（equity_drawdown，成立）：</b>股票最差 5% 的月份落在状态 1 的，H1-12 反而多赚 {cr['US']['h1_minus_plain_pct']:+.1f}/{cr['DE']['h1_minus_plain_pct']:+.1f}/{cr['GB']['h1_minus_plain_pct']:+.1f} 个百分点：那些股灾（1973–74、1987-10、1990-08）债券也在跌。</li>
<li><b>短的债券下跌 12 个月那票来不及（rates_rising，成立）：</b>{sb['n']} 段短下跌里有 {sb['any_avoided']} 段躲掉了一部分，中位数是 0：大多数短下跌确实躲不掉，这是代价，不是否定。</li>
</ul>

<h2>7. 两次预测检验：结果</h2>
<p>只在没看过的市场上做（加拿大、澳大利亚、法国、瑞典），计划里声明了两次（第三次不用）。主人 2026-12-19 22:53 签收数据（DX152，两个坏值按缺失处理）之后，{t_look} 各跑了一次，记入信号台账第 {k1["ledger_id"]}、{k0["ledger_id"]} 行，不会再跑。</p>
<ul>
<li><b>P7-1：</b>状态 1 里，12 个月那票能不能预测债券接下来 3 个月的超额收益（各市场先去均值再合起来的斜率）。</li>
<li><b>P7-2：</b>状态 0 里，同一票能不能预测。如果和 P7-1 一样强，状态就没用。</li>
</ul>
<div class='formula'>$$r^{{bd}}_{{m+2:m+4}}-\\bar r^{{bd}}_{{c}}=b\\,\\left(L_m-\\bar L_c\\right)+\\varepsilon,$$</div>
<p>第一次检验只用 $I_m=1$ 的月份，第二次只用 $I_m=0$ 的月份。</p>
<div class='notation'>{n_p7}</div>
{t_p7}
{c2}
<p><b>怎么读：</b>两个方向都和卡写的一样（状态 1 为正，状态 0 不为正），但都和零分不开。P7-1 的斜率 {100 * b1:.2f} 意味着：涨票之后的 3 个月比跌票之后平均多赚 {200 * b1:.2f} 个百分点。
两个状态的斜率相差 {pwr["gap_between_states"]["slope_pct"]:.2f} 个百分点，近似的 t 只有 {pwr["gap_between_states"]["t_if_independent"]:.2f}（由上面两行推算，假设两次检验互相独立，不是新的检验）。</p>
<p><b>按事先写死的规则：</b>P7-1 的 t = {k1["t"]:.2f}，在 1.0（以下 = close）和 1.65 之间，P7-2 没有 P7-1 强 → <b>narrow</b>，关卡之前必须先做失败复盘（第 8 节）。离 1.0 只差 {k1["t"] - 1:.2f}，不能当成“通过”。</p>
{t_dq}

<h2>8. 失败复盘：为什么这么弱（只用看过的市场）</h2>
<p>4 个新市场不再切分：再看一刀就是又一次预测检验。下面全部是美、德、英（日本没有状态 1 的月份）上的重新切分，沙盒，描述，不是证据，{t_fr} 运行。</p>
<p><b>① 断在哪一环：收益。</b>卡说“状态 1 里趋势能预测债券”，新市场上的斜率只有老市场的 {pwr["found_over_seen"]:.0%}，t {k1["t"]:.2f}，没到 1.65。</p>
{t_pw}
<p><b>② 为什么：“状态 1”可能只是在代表收益率长期上升的年代。</b>同一个斜率，按收益率见顶的 1981-12 切开：之前 {er["to_1981"]["slope_pct"]:+.2f}（t {er["to_1981"]["t"]:.2f}），之后 {er["from_1982"]["slope_pct"]:+.2f}（t {er["from_1982"]["t"]:.2f}）。1982 年以后股债仍然同涨同跌的那些年里，三个市场上都看不到 12 个月那票的预测力。两点保留：切点是看到结果之后选的；两段之差的 t 约 {FR["eras"]["gap_t_if_independent"]:.1f}（假设两段独立），分不清是真的变了还是运气。</p>
{t_era}
<p><b>③ 逐段看：</b>状态 1 里因为跌票而空仓的一共 {cs["all"]["n"]} 段，躲对（空仓期间债券确实亏钱）{cs["won"]["n"]} 段，躲错 {cs["lost"]["n"]} 段。
1981 年以前 {cs["to_1981"]["n"]} 段里对 {cs["to_1981"]["won"]} 段，1982 年以后 {cs["from_1982"]["n"]} 段里只对 {cs["from_1982"]["won"]} 段。躲对的通常更长（中位数 {cs["won"]["median_months"]:.0f} 个月，躲错的 {cs["lost"]["median_months"]:.1f} 个月），但进场时看不出来：进场时的 12 个月跌幅两组差不多（中位数 {cs["won"]["median_trend_at_start_pct"]:.1f}% 对 {cs["lost"]["median_trend_at_start_pct"]:.1f}%）。</p>
{t_cs}
<p><b>④ 斜率为正，也不等于保险赚钱。</b>跌票之后 3 个月，债券在状态 1 里平均是 {sc["US"]["state1"]["mean_next3_after_down_pct"]:+.2f}% / {sc["DE"]["state1"]["mean_next3_after_down_pct"]:+.2f}% / {sc["GB"]["state1"]["mean_next3_after_down_pct"]:+.2f}%（美/德/英），接近零；差别主要来自涨票之后赚得多。空仓平均省不下多少，省下的集中在少数几次大熊市。</p>
<p><b>⑤ 别的选择会不会更好（同样的月份、同样的成本）：</b></p>
{t_scope}
{t_nb}
<p><b>⑥ 该加什么（都是看到结果之后写的，没有检验）：</b></p>
<ul>
<li><b>换状态的定义：</b>不用股债相关（它说的是债券能不能对冲），改用“政策利率或通胀在上升”（它说的是债券为什么会一直跌）。机制更直接，1999 年以后状态 0 里的熊市（表 11）也可能抓到。算同一族的新试验；难处是案例少：1999 年以后持续的熊市在四个市场上只有 {len(late)} 段。</li>
<li><b>不加状态：</b>回到 IDEA-103 的“只用 12 个月”。它在老市场上和 H1-12 几乎一样，也不需要状态判断。这不是新假设。</li>
<li><b>要分清得要多少数据：</b>如果真实效果就是新市场上看到的这么大，要有一半的机会到 1.65，需要现在 {pwr["data_multiple_for_even_chance_if_found_size"]:.1f} 倍的数据。我判断很难凑到这么多独立的市场和年份。</li>
</ul>

<h2>9. 标准面板</h2>
{t_p1}
{t_p4}
{t_p8}

<h2>10. 观察（看到的，没有检验过）</h2>
<ul>
<li>美国的状态几乎就是日历：1968–97 几乎一直是状态 1，2001 年以后几乎一直是状态 0（G160）。所以美国数据分不开“状态”和“年代”。</li>
<li>H1-12 在 2000 年以后几乎等于“一直持有债券”。表 11 里状态没开的 {len(off)} 段熊市它都没有保险；“只用 12 个月”在这几段里减了仓，少亏 {off_save} 个百分点。这正是 2022 年要回答的问题：状态能不能在下一次通胀熊市开始前及时打开。</li>
<li>B（可做空）版本在美国 Calmar 更高，但在英国状态 1 里是亏的（表 9）；做空不稳定。</li>
</ul>

<h2>11. 接下来</h2>
<p>研究主管 2026-12-19 决定：① <b>narrow</b>，不写规格，不再花试验，卡保留并写明结果；② 久期保险的“状态规则”这条线停在这里，“只用 12 个月那票”继续当描述性的基准；③ “政策利率或通胀在上升”这个状态不单开新卡，作为没检验过的线索记在 IDEA-104，并在 IDEA-099 留指引，两者都要先写死“状态从哪天算起”；④ 两条失败条件（整段债熊里状态一直关着，表 11；效果只出现在 1982 年以前，表 18）已补到卡上，注明是检验之后加的。2022 年以后的数据没有读过。</p>
<p class='note'>回测，不是持仓，也不是投资建议。所有数字是超额收益（相对短期利率），60/40 代理不加杠杆。事件研究工具（G116）读正式回测的 run_id，这个沙盒代理没有，所以分段复盘用的是表 13 的命名窗口和表 11 的熊市逐段拆分。</p>
{t_src}
{books_table(specs, label="表 2 · 每本账是什么（图 1）")}
"""
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>IDEA-104 EDA：只在通胀状态开的久期保险（G168）</title>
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
