"""IDEA-105 EDA page in Chinese (G163): 2026-12-19_IDEA-105_商品趋势加展期_数据探索.html from the saved results (no look, no new statistic on returns).

Run: ``PYTHONPATH=. python knowledge/studies/2026-12-19_eda_commodity-trend-carry/build_page.py``.
Reads eda_results.json, p7_looks.json, results/{rest,posthoc}.json and the saved daily series; the notation examples
(CRUDE_W at 2008-07-31) and the cash line (DTB3) are re-read from the lake, inside 1993-01..2011-05.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

from knowledge.shared.book_chart import BookSpec, book_chart, plotly_script
from knowledge.shared.eda.data import load_cash
from knowledge.shared.notation import notation_table
from knowledge.shared.table_fold import short

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pst  # noqa: E402
import signoff_note  # noqa: E402

cta = pst.cta
CN_ROOT = {"CRUDE_W": "WTI 原油", "BRENT_W": "布伦特原油", "GAS_US": "天然气", "HEATOIL": "取暖油", "GASOILINE": "汽油",
           "GOLD": "黄金", "SILVER": "白银", "COPPER": "铜", "PLAT": "铂", "PALLAD": "钯", "CORN": "玉米", "SOYBEAN": "大豆",
           "WHEAT": "芝加哥小麦", "KR_WHEAT": "堪萨斯小麦", "SOYMEAL": "豆粕", "SOYOIL": "豆油", "OATS": "燕麦", "RICE": "糙米",
           "LIVECOW": "活牛", "LEANHOG": "瘦肉猪", "FEEDCOW": "育肥牛"}  # fmt: skip
CN_CLASS = {"energy": "能源", "metals": "金属", "agriculture": "农产品"}
CN_CHECK = {
    "hedgers_short_backwardation": ("谁", "生产商越是净卖出，近月越比远月贵（相关小于 0）"),
    "roll_cost_of_long_only": ("压力", "远月比近月贵的年份，只做多要付展期的钱"),
    "carry_persists": ("痕迹", "展期收益变得慢（这个月和上个月的相关大于 0.5）"),
    "slow_reaction": ("痕迹", "商品的涨跌会延续几个月（方差比大于 1）"),
    "costs_and_turnover": ("痕迹", "扣得起成本（跟趋势每年成本低于 2%）"),
    "d_in_stress_months": ("收益", "股债亏钱的月份里，跟趋势赢只做多"),
    "d_whole_window": ("收益", "整段里，跟趋势的夏普更高"),
    "reversals": ("失效：急反转", "波动突升后 10 天，跟趋势输给只做多"),
    "inflation_boom": ("失效：通胀繁荣", "高通胀时，只做多赢"),
    "risk_off_crash": ("失效：普跌", "股市回撤时，跟趋势还在做多，输给只做多"),
    "trendless_years": ("失效：无趋势", "趋势弱的年份，跟趋势赚得少"),
    "dollar_rally": ("失效：美元走强", "美元大涨时，跟趋势输给只做多"),
}
CN_STATUS = {"holds": "成立", "refuted": "<b>不成立</b>", "undecided": "说不清"}

CN_FAIL = {"holds": "<b>发生了</b>", "refuted": "没有发生", "undecided": "说不清"}


def says(name: str, x: dict) -> str:
    """The numbers of one check in a sentence."""
    on_off = (
        lambda when: f"{when}每年差 {x['D_annualised_on_pct']:+.1f}%，其他时候 {x['D_annualised_off_pct']:+.1f}%（{x['days_on']} 天）"
    )  # noqa: E731
    return {
        "hedgers_short_backwardation": lambda: f"{x['n_roots']} 个品种里，相关的中位数是 {x['median_corr']:.2f}",
        "roll_cost_of_long_only": lambda: f"远月更贵的年份，展期每年亏 {abs(x['roll_pct_a_year_in_contango_years']):.1f}%；所有年份平均每年亏 {abs(x['roll_pct_a_year_all']):.1f}%",
        "carry_persists": lambda: f"{100 * x['share_above_0.5']:.0f}% 的品种，这个月和上个月的相关高于 0.5",
        "slow_reaction": lambda: "方差比的中位数："
        + "，".join(f"{CN_CLASS[k]} {v:.2f}" for k, v in x["median_vr_by_class"].items())
        + "（大于 1 就是涨跌会延续）",
        "costs_and_turnover": lambda: f"成本每年：跟趋势 {x['TC']['cost_pct_a_year']:.1f}%，只做多 {x['LO']['cost_pct_a_year']:.1f}%",
        "d_in_stress_months": lambda: "见表 2",
        "d_whole_window": lambda: "见表 1",
        "reversals": lambda: f"{x['onsets']} 次波动突升，之后 10 天跟趋势平均多赚 {x['mean_10d_D_after_onset_pct']:.2f}%，平时是 {x['mean_10d_D_all_pct']:.2f}%",
        "inflation_boom": lambda: on_off("通胀高时"),
        "risk_off_crash": lambda: on_off("股市回撤时"),
        "trendless_years": lambda: f"趋势弱的年份，跟趋势平均每年 {x['TC_return_weak_vs_rest_pct'][0]:+.1f}%，其他年份 {x['TC_return_weak_vs_rest_pct'][1]:+.1f}%",
        "dollar_rally": lambda: on_off("美元大涨时"),
    }[name]()


def tbl(head, rows, label, note=""):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    n = f"<p class='note'>{note}</p>" if note else ""
    return f"<p class='cap'>{label}</p><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>{n}"


def pct(x, nd=2, sign=True):
    return "—" if x is None else (f"{x:+.{nd}f}%" if sign else f"{x:.{nd}f}%")


def notation_rows(rule: dict, k_tc: float) -> list:
    """符号说明 with real numbers for CRUDE_W at the 2008-07-31 close (the month oil turned)."""
    d = pst.load(["CRUDE_W"])
    t, r = pd.Timestamp("2008-07-31"), "CRUDE_W"
    sig = cta.ann_vol(d.ret)
    tr, ca = cta.trend_forecast(d, sig), cta.carry_forecast(d, sig).reindex_like(sig)
    F = cta.combined(tr, ca)
    e = cta.ewmac(d, sig, 16, 64, 7.5)
    s, p, c = (
        sig.loc[t, r],
        d.price.loc[t, r],
        d.carry.reindex(d.ret.index).ffill().loc[t, r],
    )
    b = 0.10 / 3 / 5
    return [
        ("r_{i,t}", "r 下标 i、t", "品种 i 第 t 天的收益：回调连续价的日变化 ÷ 前一天持有合约的价格（pysystemtrade）", "小数（日）",
         f"WTI 2008-07-31：{100 * d.ret.loc[t, r]:+.2f}%"),
        (r"\sigma_{i,t}", "sigma", "品种 i 的年化波动：日收益的指数加权标准差（跨度 35 天）× 16", "年化", f"WTI：{100 * s:.1f}%"),
        (r"\text{EWSD}_{35}", "EWSD 35", "指数加权标准差，跨度 35 天", "和输入同单位", f"WTI 日收益：{100 * s / 16:.2f}%"),
        (r"\text{EMA}_n", "EMA n", "n 天跨度的指数加权均线", "和输入同单位", "EMA_16、EMA_64 等"),
        (r"P_i", "P", "品种 i 的回调连续价（算趋势用）", "价格", f"WTI 持有合约原价 {p:.2f} 美元/桶"),
        (r"\text{EWMAC}_{f,s}", "EWMAC f s", "快慢均线差 ÷ 价格单位的日波动 P·σ/16 × 标量（16/64 用 7.5）", "预测分（±20）",
         f"WTI (16,64)：{e.loc[t, r]:+.1f}"),
        (r"F^{\text{trend}}", "F 趋势", "三档速度的 EWMAC 平均，截在 ±20", "预测分", f"WTI：{tr.loc[t, r]:+.1f}"),
        (r"C_{i,t}", "C", "展期收益：(ln 近月价 − ln 远月价) ÷ 两合约相差的年数；正 = 现货升水", "年化", f"WTI：{100 * c:+.1f}%"),
        (r"F^{\text{carry}}", "F carry", "C/σ 的 90 天指数均线 × 30，截在 ±20", "预测分", f"WTI：{ca.loc[t, r]:+.1f}"),
        (r"F", "F", "TC 臂的合成预测：1.2 ×（0.6 F^trend + 0.4 F^carry），截在 ±20", "预测分", f"WTI：{F.loc[t, r]:+.1f}"),
        (r"b_i", "b", "风险预算：0.10 ÷ 活着的类别数 ÷ 该类里活着的品种数", "年化波动", f"能源 5 个、3 类：{100 * b:.2f}%"),
        (r"w_{i,t}", "w", "名义仓位：(F/10) × b/σ；LO 臂 F 固定 +10", "倍资本",
         f"WTI：TC {100 * F.loc[t, r] / 10 * b / s:+.1f}%，LO {100 * b / s:+.1f}%（缩放前）"),
        (r"k_m", "k", "月末 m 定、下个月用的缩放：0.10 ÷ 臂过去 63 天的年化波动（开头至少 21 天）", "倍", f"TC 臂 2008-07 月末：{k_tc:.2f}"),
        (r"L_m", "L", "压力标签：同一供应商 60/40 期货代理（0.6 标普 500 + 0.4 美国 10 年国债）第 m 月的收益；L_m < 0 是压力月", "% 每月",
         f"{rule['down_months']} 个压力月 / {rule['months']} 个月"),
        (r"D_m", "D", "第 m 月 TC 臂减 LO 臂（都调到 10% 波动）", "% 每月", "2008-10：见表 6"),
        (r"\text{mean}\{\cdot\}", "mean", "花括号里那些月份的算术平均", "和输入同单位", "压力月 D 的平均，见下一行"),
        (r"\bar D_{\text{down}}", "D 横 down", "压力月里 D 的均值（规则的统计量）", "% 每月", f"{pct(rule['mean_down_pct'], 3)}"),
        (r"H_0", "H 零", "原假设：压力月里 TC 不赢 LO（D 横 down ≤ 0）", "—", f"拒绝（p = {rule['p']:.3f}）"),
        (r"p", "p", "单边圆形块自助法：6 个月一块，2,000 次，种子 20261219；每次重算压力月和其中 D 的均值，p = 均值 ≤ 0 的次数占比",
         "概率", f"{rule['p']:.3f}（线 0.10）"),
    ]  # fmt: skip


def main() -> None:
    res = {c["check"]: c for c in json.loads((HERE / "eda_results.json").read_text())}
    rest = json.loads((HERE / "results/rest.json").read_text())
    ph = json.loads((HERE / "results/posthoc.json").read_text())
    looks = {x["look_id"]: x for x in json.loads((HERE / "p7_looks.json").read_text())}
    daily = pd.read_csv(HERE / "results/daily.csv.gz", index_col=0, parse_dates=True)
    seen = pd.read_csv(
        HERE / "results/seen_cme_daily.csv.gz", index_col=0, parse_dates=True
    )
    w = (
        pd.read_csv(
            HERE / "results/weights_weekly.csv.gz", index_col=0, parse_dates=True
        )
        * 100
    )
    cash = load_cash(daily.index, clock="2021-12-31")
    cash2 = load_cash(seen.index, clock="2021-12-31")
    k_tc = 0.10 / float(daily["TC"].loc[:"2008-07-31"].tail(63).std() * 252**0.5)
    rule, ex08, early = (
        rest["rule_full"],
        rest["rule_without_2008"],
        rest["rule_1993_2005"],
    )
    p = rest["panels"]

    # ---- figure 1: the two arms -------------------------------------------------------------------------------------
    specs1 = {
        "TC": BookSpec("M-126 商品趋势+展期（跟趋势）", "19 个商品期货，按预测分做多或做空，三类等风险，调到 10% 波动",
                       "#2ca02c", main=True, excess=True, holds="19 个商品期货", differs="能做空"),
        "LO": BookSpec("M-125 商品只做多", "同样的品种、风险预算、成本，打分固定 +10", "#8c564b", dash="dash",
                       excess=True, holds="19 个商品期货", differs="只做多"),
        "trend": BookSpec("M-127 只做趋势", "只留趋势分", "#ff7f0e", dash="dot", excess=True),
        "carry": BookSpec("M-128 只做展期", "只留展期分", "#9467bd", dash="dot", excess=True),
        "P6040": BookSpec("M-129 60/40 期货代理（压力标签）", "0.6 标普 500 + 0.4 美国 10 年国债，同一供应商，调到 10% 波动", "#7f7f7f",
                          dash="dash", excess=True, holds="股指、国债期货"),
    }  # fmt: skip
    roots = list(w.columns)
    c1 = book_chart(
        daily[list(specs1)].dropna(subset=["TC", "LO"]), specs1, holdings=w, holdings_book="TC",
        labels={r: CN_ROOT.get(r, r) for r in roots}, sleeves={r: "commodity" for r in roots},
        marks=[("1997-07-01", "亚洲危机"), ("2000-09-01", "股市熊市"), ("2003-01-02", "商品牛市"), ("2008-07-01", "金融危机")],
        presets=[("全程", "1994-03-01"), ("2006 年起", "2006-01-03"), ("2009 年起", "2009-01-02")], cash=cash,
        element_id="c1", fig_label="图 1", table_label="表 1",
        caption="1994-03-01 至 2011-05-31，每天，同一个数据源。五条都是扣了成本的超额收益（不含现金利息），"
                "每月按过去 63 天波动调到 10%。持仓是跟趋势每周五的仓位（占资本的 %），按品种。",
    )  # fmt: skip
    specs2 = {
        "BB_TC": BookSpec("M-131 简化版底仓：股、债、商品趋势+展期", "标普 500、10 年国债、跟趋势各调到 10% 再等权，整体调到 10%", "#2ca02c",
                          main=True, excess=True, holds="股指、国债、商品期货"),
        "BB_LO": BookSpec("M-130 简化版底仓：股、债、商品只做多", "同上，商品一份是只做多", "#8c564b", dash="dash", excess=True,
                          holds="股指、国债、商品期货", differs="商品只做多"),
    }  # fmt: skip
    c2 = book_chart(
        daily[list(specs2)].dropna(), specs2, presets=[("全程", "1994-03-01"), ("2006 年起", "2006-01-03")], cash=cash,
        element_id="c2", fig_label="图 2", table_label="表 10", include_style=False,
        caption="简化版底仓：股、债、商品三份等风险，同一个数据源。只看商品一份换成跟趋势，整本账变了什么。用了每天的价格，旧数，不再用。",
    )  # fmt: skip
    specs3 = {
        "TC": BookSpec("M-109 商品趋势+展期（另一段数据）", "23 个商品品种，趋势加展期，调到 10%", "#2ca02c", main=True,
                       excess=True, holds="CME 商品期货", differs="能做空"),
        "LO": BookSpec("M-132 商品只做多（另一段数据）", "同样 23 个品种，打分固定 +10，调到 10%", "#8c564b", dash="dash", excess=True,
                       holds="CME 商品期货", differs="只做多"),
    }  # fmt: skip
    c3 = book_chart(
        seen[list(specs3)].dropna(), specs3, presets=[("全程", "2011-06-01"), ("油价崩盘", "2014-06-02")], cash=cash2,
        element_id="c3", fig_label="图 3", table_label="表 12", include_style=False,
        caption="2011-06 至 2021-12，交易所结算价。这段之前已经看过，只作描述，不和图 1 拼接。",
    )  # fmt: skip

    # ---- tables -----------------------------------------------------------------------------------------------------
    def rule_row(name, x, bold=False):
        b = (lambda s: f"<b>{s}</b>") if bold else (lambda s: s)
        return [name, f"{x['from']} 到 {x['to']}", f"{x['down_months']} / {x['months']}", b(pct(x["mean_down_pct"], 3)),
                b(f"{x['p']:.3f}"), pct(x["mean_up_pct"], 3),
                f"{x['down_minus_up_pct']:+.2f}%（{x['down_minus_up_90ci_pct'][0]:+.2f} 到 {x['down_minus_up_90ci_pct'][1]:+.2f}）"]  # fmt: skip

    rule_head = [
        "窗口",
        "月份",
        "压力月 / 全部",
        "压力月，两者之差",
        "p（线 0.10）",
        "其余月，两者之差",
        "压力减其余（90% 区间）",
    ]
    rule_rows = [rule_row("<b>整段</b>", rule, True), rule_row("<b>去掉 2008 年（也必须达标）</b>", ex08, True),
                 rule_row("只看 1993–2005 年", early)]  # fmt: skip
    look_rows = [[{"P7-1": "第一次", "P7-2": "第二次", "P7-3": "第三次"}[lid], q, f"{looks[lid]['slope']:.1e}", f"{looks[lid]['t']:.2f}", f"{looks[lid]['ic_mean']:+.3f}", f"{looks[lid]['p_value']:.4f}",
                  looks[lid]["n"], looks[lid]["ledger_id"], f"{ph['looks_missing_as_zero_sandbox'][lid]['t']:.2f}"]
                 for lid, q in (("P7-1", "趋势分"), ("P7-2", "展期分"), ("P7-3", "合成分"))]  # fmt: skip
    chk_rows = []
    for name, (link, imp) in CN_CHECK.items():
        c = res[name]
        chk_rows.append(
            [
                link,
                imp,
                (CN_FAIL if link.startswith("失效") else CN_STATUS)[c["status"]],
                says(name, c.get("numbers", {})),
            ]
        )
    cls_rows = [[CN_CLASS[k], pct(v["mean_D_down_pct"], 3), pct(v["mean_D_up_pct"], 3), pct(v["mean_D_all_pct"], 3)]
                for k, v in rest["by_class"].items()]  # fmt: skip
    arms = (("只看趋势，减只做多", rest["arms_vs_lo"]["trend"]), ("只看展期，减只做多", rest["arms_vs_lo"]["carry"]),
            ("两个合成（跟趋势），减只做多", rest["arms_vs_lo"]["TC"]))  # fmt: skip
    arm_rows = [[n, pct(v["rule"]["mean_down_pct"], 3), f"{v['rule']['p']:.3f}", pct(v["rule"]["mean_up_pct"], 3),
                 f"{v['stats']['sharpe']:.2f}", pct(v["stats"]["maxdd_pct"], 1)] for n, v in arms]  # fmt: skip
    ep_rows = [
        [n, pct(v["LO_pct"], 1), pct(v["TC_pct"], 1), pct(v["label_6040_pct"], 1)]
        for n, v in p["episodes"].items()
    ]
    yr = p["D_by_year_pct"]
    yr_rows = [
        [y, f"{v:+.1f}", f"{ph['leave_one_year_out'][y]['p']:.3f}"]
        for y, v in yr.items()
    ]
    wd = p["P3_worst_decile"]
    bb = rest["base_book_proxy"]
    bb_rows = [[n, pct(v["mean_pct"], 2), f"{v['sharpe']:.2f}", pct(v["maxdd_pct"], 1), f"{v['calmar']:.2f}", pct(v["worst_month_pct"], 1)]
               for n, v in (("商品只做多", bb["LO"]), ("商品跟趋势", bb["TC"]))]  # fmt: skip
    sc = rest["seen_cme"]
    seen_rows = [["底仓亏钱的月份", sc["rule_on_R1_down"]["down_months"], pct(sc["rule_on_R1_down"]["mean_down_pct"], 3), f"{sc['rule_on_R1_down']['p']:.3f}"],
                 ["股债 60/40 亏钱的月份", sc["rule_on_cme_6040_down"]["down_months"], pct(sc["rule_on_cme_6040_down"]["mean_down_pct"], 3),
                  f"{sc['rule_on_cme_6040_down']['p']:.3f}"]]  # fmt: skip
    q = rest["quality"]
    fill = q["carry_fill_by_root"]
    fill_rows = [
        [
            f"{r} {CN_ROOT[r]}",
            q["first_dates"][r],
            q["live_from"][r],
            f"{100 * fill[r]:.0f}%",
        ]
        for r in fill
    ]

    css = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1080px;margin:24px auto;padding:0 16px;color:#222;line-height:1.6}
h1{font-size:24px}h2{font-size:19px;margin-top:32px;border-bottom:1px solid #ddd}table{border-collapse:collapse;font-size:13px;margin:6px 0 4px}
td,th{border:1px solid #ddd;padding:4px 8px;text-align:left}th{background:#f4f4f4}.cap{font-weight:600;margin:14px 0 2px}.note{font-size:12px;color:#666}
.verdict{background:#f0f8f0;border-left:4px solid #2ca02c;padding:10px 14px}.formula{background:#f8f8f8;padding:8px 12px;font-family:Menlo,monospace;font-size:13px;white-space:pre-wrap}"""
    lo, tc = (
        res["d_whole_window"]["numbers"]["LO"],
        res["d_whole_window"]["numbers"]["TC"],
    )
    part_1 = short(
        tbl(
            rule_head,
            rule_rows,
            "表 2 · 压力月（股债 60/40 亏钱的月份）里，跟趋势减只做多",
            "看“压力月两者之差”一列：三行都是正的。p 的算法和参数在看数据之前定好，见出处。",
        ),
        [0, 2, 3, 4],
    )
    part_2 = tbl(
        ["60/40 最差的 10% 月份", "数字"],
        [
            ["月数 / 门槛", f"{wd['months']} 个月，60/40 ≤ {pct(wd['threshold_pct'], 2)}"],
            ["两者之差，平均", f"<b>{pct(wd['mean_D_pct'], 2)}</b>"],
            [
                "只做多 / 跟趋势，平均",
                f"{pct(wd['mean_LO_pct'], 2)} / {pct(wd['mean_TC_pct'], 2)}",
            ],
            ["月份", ", ".join(wd["months_list"])],
        ],
        "表 3 · 股债最差的一成月份",
    )
    part_3 = tbl(
        ["年份", "两者之差，全年合计（百分点）", "去掉这一年后的 p（事后算的）"],
        yr_rows,
        "表 6 · 每年差多少，和去掉这一年还达不达标",
        "1998、2001、2008 三年贡献最大；18 年里有 10 年跟趋势输给只做多，2002、2003、2005、2007、2009 年每年输 12 到 20 个百分点。任意去掉一年，p 都不超过 0.04。2011 年只到 5 月。",
    )
    part_4 = short(
        tbl(
            [
                "第几次看",
                "哪个分",
                "斜率",
                "t",
                "相关（IC）",
                "p",
                "样本（品种 × 月）",
                "记录号",
                "缺价当 0 时的 t",
            ],
            look_rows,
            "表 8 · 每个品种月末的打分，和它之后 21 个交易日的收益",
            f"三个都是正的：分越高，之后的收益越好。2026-12-24 更正：表里是当时记录的 t，误差算小了；算对以后，趋势分是 2.07，展期分是 1.61，合成分是 2.36，展期分单独看分不清是不是运气。之后的 21 天必须天天有价，数据里有些日子缺价，所以 {q['scored_root_months']} 个里只用了 {q['look_sample']['P7-1']} 个；"
            "把缺价的日子当成收益为 0，样本有 3,920 个，t 更高。相关（IC）是打分的名次和收益的名次有多一致，+0.05 左右已经算有用。",
        ),
        [1, 3, 4, 5],
    )
    part_5 = tbl(
        ["环节", "含义", "结果", "关键数字"],
        chk_rows,
        "表 9 · 十二项检查",
        "担心的几种情况，多数没有发生：急反转、通胀繁荣、美元走强时，跟趋势反而赢得更多；股市回撤时当时也是它赢（按月重算后这一条反过来了）。发生的是“没有趋势的年份”：趋势最弱的三分之一年份，跟趋势平均每年 +0.7%，其他年份 +14.6%。",
    )
    part_6 = tbl(
        ["2011-08 到 2021-12", "压力月", "两者之差", "p"],
        seen_rows,
        "表 13 · 另一段已经看过的数据（只作描述）",
        "底仓自己就拿着商品，所以按它亏钱的月份来分，天然偏向跟趋势；按股债 60/40 亏钱的月份来分没有这个问题，方向一样。",
    )
    part_7 = tbl(
        ["品种", "数据第一天", "进入日", "远月价填充"],
        fill_rows,
        "表 14 · 品种和展期数据",
        f"堪萨斯小麦和燕麦的代码在计划里写错了，按事先的规则不用，读完数据后也不再加进来。最后一笔价格不在 23:00（世界时）的天数占 {100 * q['share_last_snapshot_not_23utc']:.1f}%；"
        f"缺远月价、只能用趋势的占 {100 * q['share_live_root_days_trend_only']:.0f}%；超过 10 倍标准差的日收益：{'、'.join(f'{CN_ROOT[k]} {v} 次' for k, v in q['outliers_above_10sd'].items())}。"
        "成本参数用对应期货品种的最小变动价位和手续费。",
    )
    part_8 = tbl(
        ["数字", "种类", "生成时间", "来源"],
        [
            [
                "计划、事先的算法检查（历史）",
                "看数据之前",
                "2026-12-19 03:06",
                "eda_plan.md、rule_power.json",
            ],
            ["三次看未来收益的检验", "新运行，计数", "2026-12-19 03:08:10", "记在信号账本里，p7_looks.json"],
            [
                "十二项检查、表 2",
                "新运行",
                "2026-12-19 03:12 后（标签修正后）",
                "<code>eda run</code> → eda_results.json；run_rest.py → results/rest.json",
            ],
            [
                "去一年、缺价当 0",
                "新运行，事后，不计数",
                "2026-12-19 03:13",
                "posthoc.py → results/posthoc.json",
            ],
            [
                "pysystemtrade 期货",
                "数据",
                "湖内，只读 1993-01 至 2011-05",
                "pysystemtrade/futures_chain/pst/native（核对过，有几处小问题，不影响结论）",
            ],
            [
                "CME 结算价",
                "数据，已看过的窗口",
                "湖内，2010-06 至 2021-12",
                "databento cme、cme_ext（核对过）",
            ],
            ["底仓每天的收益", "已记录的结果", "2026-12-16", "ladder_daily.csv.gz"],
            [
                "COT、FRED（VIX、CPI、美元、DTB3）",
                "数据",
                "湖内，读 1993-01 至 2011-05",
                "cftc_cot、fred（核对过）",
            ],
        ],
        "表 15 · 每个数字从哪来",
    )
    body = f"""
<h1>底仓里的商品，改成跟着趋势做、也可以做空，会更好吗？（IDEA-105）</h1>
<p class='note'>2026-12-19 · 19 个商品期货，1993-01 至 2011-05，同一个数据源。</p>
<div class='verdict'><p><b>2026-12-21：下面是当时的说法。后来重读，好处变薄，也不是对冲；这张卡现在暂存。</b></p>
<p>当时的答案：60/40 组合（六成股票、四成国债）亏钱的月份里，跟趋势每月比只做多多赚 <b>{pct(rule['mean_down_pct'], 2, False)}</b>，事先定的线过了。</p>
<ul><li>从 1994-03 到 2011-05，股债 60/40 亏钱的月份有 {rule['down_months']} 个。去掉 2008 年还多 {pct(ex08['mean_down_pct'], 2, False)}，只看 1993–2005 年多 {pct(early['mean_down_pct'], 2, False)}。任意去掉一年，碰巧也能这么好的机会最多 {100 * ph['max_p']:.1f}%，线是 10%。</li>
<li>其余的月份，跟趋势每月少赚 {pct(abs(rule['mean_up_pct']), 2, False)}。所有月份平均只多 {pct(res['d_whole_window']['numbers']['mean_D_pct'], 2, False)}：夏普 {tc['sharpe']:.2f} 对 {lo['sharpe']:.2f}，最大回撤 {pct(abs(tc['maxdd_pct']), 1, False)} 对 {pct(abs(lo['maxdd_pct']), 1, False)}。</li>
<li>单看趋势就达标；单看展期差距也是正的，但晃得太厉害，不达标。</li>
<li>另一段已经看过的数据（2011–2021 年）是同一个方向（表 13，不算新证据）。</li></ul></div>

<h2>1. 两种做法怎么搭</h2>
<p>19 个商品期货分三类：能源 5（WTI、布伦特、天然气、取暖油、汽油）、金属 5（黄金、白银、铜、铂、钯）、农产品 9（玉米、大豆、芝加哥小麦、豆粕、豆油、糙米、活牛、瘦肉猪、育肥牛）。堪萨斯小麦和燕麦在数据里的名字对不上，按事先写的规则没有用（表 14）。</p>
<p>每个品种每天有一个打分：“只做多”的分永远是 +10；“跟趋势”的分由两样东西合成，涨势（快均线在慢均线上面多少）占六成，展期收益（近月比远月贵多少）占四成，可以是负数，负数就做空。其他都一样：同样的品种、同样的风险预算、同样的成本。</p>
<p>一个品种有了 256 天收益、并且过去 63 天里至少 20 天有远月价格，才进入；每类至少 2 个品种的月份才计入。</p>
<details><summary>公式和符号</summary>
<div class='formula'>$$\\sigma_{{i,t}} = 16\\cdot\\text{{EWSD}}_{{35}}(r_i),\\qquad \\text{{EWMAC}}_{{f,s}} = \\frac{{\\text{{EMA}}_f(P_i) - \\text{{EMA}}_s(P_i)}}{{P_i\\,\\sigma_{{i,t}}/16}}\\times\\text{{标量}}$$
$$F^{{\\text{{trend}}}} = \\tfrac13\\big(\\text{{EWMAC}}_{{16,64}} + \\text{{EWMAC}}_{{32,128}} + \\text{{EWMAC}}_{{64,256}}\\big),\\qquad F^{{\\text{{carry}}}} = 30\\cdot\\text{{EMA}}_{{90}}\\!\\left(C_{{i,t}}/\\sigma_{{i,t}}\\right)$$
$$\\text{{TC：}}F = 1.2\\,(0.6\\,F^{{\\text{{trend}}}} + 0.4\\,F^{{\\text{{carry}}}}),\\qquad \\text{{LO：}}F = 10,\\qquad w_{{i,t}} = \\frac{{F}}{{10}}\\cdot\\frac{{b_i}}{{\\sigma_{{i,t}}}}$$
$$D_m = k_m^{{TC}} r_m^{{TC}} - k_m^{{LO}} r_m^{{LO}},\\qquad \\bar D_{{\\text{{down}}}} = \\text{{mean}}\\{{D_m : L_m < 0\\}},\\qquad H_0:\\ \\bar D_{{\\text{{down}}}} \\le 0$$</div>
{notation_table(notation_rows(rule, k_tc), delim=("$", "$"), note="例子是 WTI 原油（CRUDE_W）2008-07-31 收盘的真实数字（pysystemtrade），那是油价从 147 美元掉头的月份。TC 是跟趋势，LO 是只做多，D 是两者之差。")}
</details>
<p>成本：每次交易 1 个最小变动价位，加每张手续费（取对应期货品种的参数），换月算两次交易。两种做法每月末都按过去 63 天的波动调到 10%，下个月用。</p>
<p>达标要两条都成立，看数据之前就定好：整段的 p 不超过 0.10，去掉 2008 年也不超过 0.10。只靠 2008 年不算达标。p 是其实没有差别时，碰巧也能看到这么大的机会。</p>

<h2>2. 两种做法的走势</h2>
{c1}
<p>只做多跟着股票走一点，跟趋势不跟：和标普 500 的月度相关，只做多是 {p['P8_corr']['LO']['SP500']:+.2f}，跟趋势是 {p['P8_corr']['TC']['SP500']:+.2f}；两种做法之间是 {p['P8_corr']['TC_vs_LO']:+.2f}。
标普 500 多涨 1%，两者之差平均少 {abs(p['P2_D_on_SP500_US10']['SP500']['beta']):.2f}%（t {p['P2_D_on_SP500_US10']['SP500']['t']:.1f}），国债的涨跌没有影响。当时由此说“好处就是去掉了股票的敏感度”，后来更正：下跌月里只做多每月也赚 0.27%，跟趋势赚 1.42%，它赢在自己赚钱。</p>

<h2>3. 股债亏钱的月份里，谁更好</h2>
{part_1}
{part_2}
{tbl(["事件", "只做多", "跟趋势", "股债 60/40"], ep_rows, "表 4 · 五段事件里各赚多少（都调到 10% 波动，复利）", "1997–98 年和 2008 年下半年，只做多亏 20% 到 25%，跟趋势赚钱。2003–07 年商品牛市，只做多赚得多一倍：跟趋势让出了牛市的一部分。")}
{tbl(["比较", "压力月，两者之差", "p", "其余月，两者之差", "夏普", "最大回撤"], arm_rows, "表 5 · 趋势和展期分开看", "单看趋势就达标。单看展期不达标；第 4 节里它对下个月的收益方向是对的，但误差算对以后分不清是不是运气（t 1.61，原记录 2.14）。按计划留在合成里。")}
{part_3}
{tbl(["类别", "压力月，两者之差", "其余月", "全部月"], cls_rows, "表 7 · 差距来自哪类商品", "农产品和能源贡献了压力月的大部分差距；金属两边差不多。")}

<h2>4. 打分能不能看出下个月的收益</h2>
{part_4}

<h2>5. 道理的每一环，在数据里成不成立</h2>
{part_5}

<h2>6. 放进简化版底仓，和另一段已经看过的数据</h2>
{c2}
{tbl(["简化版底仓", "月均", "夏普", "最大回撤", "卡玛", "最差月"], bb_rows, "表 11 · 简化版底仓：股、债、商品三份等风险（旧数，不再用）", "这张表用了每天的价格，是旧数，不再用。按月重算后，夏普从 1.16 到 1.17，几乎没有好处。")}
{c3}
{part_6}

<h2>7. 数据和出处</h2>
<details><summary>改过一处、品种表、每个数字从哪来</summary>
<p>改过一处：第一次算时，股债 60/40 里只要有一边没有价格，那天就整天丢掉（4,691 天里 90 天，多是债市休市日，例如 2008-10-13 标普涨 14.1%），所以 2008 年 10 月读成 −17.4%，应该约 −10%。按计划改回“没有价格那天，那一边收益为 0”。改之前的 p：整段 0.0145（79 个压力月），去掉 2008 年 0.035，1993–2005 年 0.0165。改之前和之后都达标，方向和大小都没变。</p>
<p>先后次序：计划写好以后，先看品种日期和缺价情况，再做第 4 节的三次检验，最后才读两种做法的收益。1993 年以前的数据没有读。</p>
<p>历史：计划里算过，真实差距每月 0.5% 时，两条都达标的机会是 47.6%；没有差距时误过的机会是 8.1%。这类算法 2026-12-21 起不再作为依据。p 用重抽算：6 个月一块，2,000 次，种子 20261219，都在看数据之前定好。</p>
{part_7}
{part_8}
</details>
"""  # noqa: E501
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>IDEA-105 底仓里的商品改成跟着趋势做</title>
<style>{css}</style>{plotly_script()}
<script>window.MathJax={{tex:{{inlineMath:[['$','$']]}}}};</script><script async src='https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js'></script>
</head><body>{body}
</body></html>"""
    (HERE / "2026-12-19_IDEA-105_商品趋势加展期_数据探索.html").write_text(
        signoff_note.add(page, "G163")
    )
    print(
        "wrote", HERE / "2026-12-19_IDEA-105_商品趋势加展期_数据探索.html", len(page) // 1024, "KB"
    )


if __name__ == "__main__":
    main()
