"""IDEA-105 EDA page in Chinese (G163): 2026-12-19_IDEA-105_商品趋势加展期_数据探索.html from the saved results (no look, no new statistic on returns).

Run: ``PYTHONPATH=. python knowledge/studies/2026-12-19_eda_commodity-trend-carry/build_page.py``.
Reads eda_results.json, p7_looks.json, results/{rest,posthoc}.json and the saved daily series; the notation examples
(CRUDE_W at 2008-07-31) and the cash line (DTB3) are re-read from the lake, inside 1993-01..2011-05.
"""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path

import pandas as pd

from knowledge.shared.book_chart import BookSpec, book_chart, plotly_script
from knowledge.shared.eda.data import load_cash
from knowledge.shared.notation import notation_table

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
    "hedgers_short_backwardation": ("谁", "商业持仓越净空，曲线越现货升水（COT 对 carry 相关 < 0）"),
    "roll_cost_of_long_only": ("压力", "只做多在期货升水（contango）年份付展期成本"),
    "carry_persists": ("痕迹", "展期收益是慢变量（月末 carry 分一阶自相关 > 0.5）"),
    "slow_reaction": ("痕迹", "商品收益按月延续（月度方差比 > 1）"),
    "costs_and_turnover": ("痕迹", "按我们的成本能交易（TC 每年成本 < 2%）"),
    "d_in_stress_months": ("收益", "60/40 亏钱的月份里 TC 赢 LO（规则）"),
    "d_whole_window": ("收益", "整段里 TC 的夏普高于 LO"),
    "reversals": ("失效：急反转", "波动突升后 10 天 TC 输给 LO"),
    "inflation_boom": ("失效：通胀繁荣", "高通胀时 LO 赢 TC"),
    "risk_off_crash": ("失效：普跌", "股市回撤时 TC 仍做多、输给 LO"),
    "trendless_years": ("失效：无趋势", "趋势弱的年份 TC 赚得少"),
    "dollar_rally": ("失效：美元走强", "美元大涨时 TC 输给 LO"),
}
CN_STATUS = {"holds": "成立", "refuted": "<b>被否定</b>", "undecided": "未定"}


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
        "TC": BookSpec("M-126 商品趋势+展期（TC 臂）", "19 个 pysystemtrade 商品期货，按预测分做多或做空，三类等风险，调到 10% 波动",
                       "#2ca02c", main=True, excess=True, holds="19 个商品期货", differs="能做空"),
        "LO": BookSpec("M-125 商品只做多（LO 臂）", "同样的品种、风险预算、成本和缩放，预测分固定 +10", "#8c564b", dash="dash",
                       excess=True, holds="19 个商品期货", differs="只做多"),
        "trend": BookSpec("M-127 只做趋势", "TC 只留趋势分", "#ff7f0e", dash="dot", excess=True),
        "carry": BookSpec("M-128 只做展期", "TC 只留展期分", "#9467bd", dash="dot", excess=True),
        "P6040": BookSpec("M-129 60/40 期货代理（压力标签）", "0.6 标普 500 + 0.4 美国 10 年国债，同一供应商，调到 10% 波动", "#7f7f7f",
                          dash="dash", excess=True, holds="股指、国债期货"),
    }  # fmt: skip
    roots = list(w.columns)
    c1 = book_chart(
        daily[list(specs1)].dropna(subset=["TC", "LO"]), specs1, holdings=w, holdings_book="TC",
        labels={r: CN_ROOT.get(r, r) for r in roots}, sleeves={r: "commodity" for r in roots},
        marks=[("1997-07-01", "亚洲危机"), ("2000-09-01", "股市熊市"), ("2003-01-02", "商品牛市"), ("2008-07-01", "金融危机")],
        presets=[("全程", "1994-03-01"), ("2006 年起", "2006-01-03"), ("2009 年起", "2009-01-02")], cash=cash,
        element_id="c1", fig_label="图 1", table_label="表 2",
        caption="1994-03-01 至 2011-05-31，日度，pysystemtrade 一个数据源（DX146）。五条都是期货的超额收益（不占现金），扣交易成本，"
                "每月按过去 63 天波动调到 10%（事前）。持仓是 TC 臂每周五的名义仓位（% 资本），按品种。",
    )  # fmt: skip
    specs2 = {
        "BB_TC": BookSpec("M-131 底仓代理：股、债、商品趋势+展期", "标普 500、10 年国债、TC 臂各调到 10% 再等权，整体调到 10%", "#2ca02c",
                          main=True, excess=True, holds="股指、国债、商品期货"),
        "BB_LO": BookSpec("M-130 底仓代理：股、债、商品只做多", "同上，商品一腿是 LO 臂", "#8c564b", dash="dash", excess=True,
                          holds="股指、国债、商品期货", differs="商品只做多"),
    }  # fmt: skip
    c2 = book_chart(
        daily[list(specs2)].dropna(), specs2, presets=[("全程", "1994-03-01"), ("2006 年起", "2006-01-03")], cash=cash,
        element_id="c2", fig_label="图 2", table_label="表 7", include_style=False,
        caption="底仓的三腿简化版（描述，不是规则）：同一供应商，三腿等风险。只比较商品一腿换成 TC 时整本账变了什么。",
    )  # fmt: skip
    specs3 = {
        "TC": BookSpec("M-109 CTA 商品子账（CME，G161 已看过）", "G161 的 23 个 CME 商品品种，趋势+展期，调到 10%", "#2ca02c", main=True,
                       excess=True, holds="CME 商品期货", differs="能做空"),
        "LO": BookSpec("M-132 商品只做多（CME，已看过的窗口）", "同样 23 个品种，预测分 +10，调到 10%", "#8c564b", dash="dash", excess=True,
                       holds="CME 商品期货", differs="只做多"),
    }  # fmt: skip
    c3 = book_chart(
        seen[list(specs3)].dropna(), specs3, presets=[("全程", "2011-06-01"), ("油价崩盘", "2014-06-02")], cash=cash2,
        element_id="c3", fig_label="图 3", table_label="表 9", include_style=False,
        caption="CME 结算价，2011-06 至 2021-12：G161 已经读过这段，只作描述，不计数，不和图 1 拼接（DX146）。",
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
        "压力月 D 均值",
        "p（线 0.10）",
        "其余月 D 均值",
        "压力减其余（90% 区间）",
    ]
    rule_rows = [rule_row("<b>全程（规则）</b>", rule, True), rule_row("<b>去掉 2008 年（规则的一部分）</b>", ex08, True),
                 rule_row("只看 1993–2005（预设报告）", early)]  # fmt: skip
    look_rows = [[lid, q, f"{looks[lid]['slope']:.1e}", f"{looks[lid]['t']:.2f}", f"{looks[lid]['ic_mean']:+.3f}", f"{looks[lid]['p_value']:.4f}",
                  looks[lid]["n"], looks[lid]["ledger_id"], f"{ph['looks_missing_as_zero_sandbox'][lid]['t']:.2f}"]
                 for lid, q in (("P7-1", "趋势分"), ("P7-2", "展期分"), ("P7-3", "合成分"))]  # fmt: skip
    chk_rows = []
    for name, (link, imp) in CN_CHECK.items():
        c = res[name]
        keep = {
            k: v
            for k, v in c.get("numbers", {}).items()
            if not isinstance(v, (list, dict))
        }
        if name == "slow_reaction":
            keep = {"median_vr_by_class": c["numbers"]["median_vr_by_class"]}
        if name in ("d_in_stress_months", "d_whole_window"):
            keep = {"见": "表 4 / 表 2"}
        chk_rows.append(
            [
                link,
                imp,
                CN_STATUS[c["status"]],
                html.escape(", ".join(f"{k} {v}" for k, v in keep.items())),
            ]
        )
    cls_rows = [[CN_CLASS[k], pct(v["mean_D_down_pct"], 3), pct(v["mean_D_up_pct"], 3), pct(v["mean_D_all_pct"], 3)]
                for k, v in rest["by_class"].items()]  # fmt: skip
    arms = (("M-127 只趋势 − LO", rest["arms_vs_lo"]["trend"]), ("M-128 只展期 − LO", rest["arms_vs_lo"]["carry"]),
            ("M-126 合成 − LO", rest["arms_vs_lo"]["TC"]))  # fmt: skip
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
               for n, v in (("M-130 商品只做多", bb["LO"]), ("M-131 商品趋势+展期", bb["TC"]))]  # fmt: skip
    sc = rest["seen_cme"]
    seen_rows = [["R1（底仓梯子）亏钱的月份", sc["rule_on_R1_down"]["down_months"], pct(sc["rule_on_R1_down"]["mean_down_pct"], 3), f"{sc['rule_on_R1_down']['p']:.3f}"],
                 ["CME 60/40 代理（ES、ZN）亏钱的月份", sc["rule_on_cme_6040_down"]["down_months"], pct(sc["rule_on_cme_6040_down"]["mean_down_pct"], 3),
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
    body = f"""
<h1>IDEA-105 商品袋：趋势加展期 对 只做多 · EDA 结果</h1>
<p class='note'>2026-12-19 · 研究员会话 spare-4 · 目标 G163 · 只用 pysystemtrade 一个数据源（DX146），19 个商品期货，1993-01 至 2011-05 ·
1993 年以前不读（留给 G127），2011-06 以后的 CME 只作“已看过”的描述 · 计划在读任何数据之前提交：9fe20f3e，2026-12-19T03:06:00+08:00 ·
三次计数查看 03:08:10 记录（signal ledger 第 74–76 行）· 规则 03:12（标签修正后，见第 6 节）。</p>
<p class='note' id='g178-note' style='border-left:4px solid #8c564b;background:#f6f6f2;padding:8px 14px'><b>2026-12-20 更正（研究员，G178）：</b>这一页把好处说成“对冲形状”和“去掉了 LO 的股票 beta”，在这段数据里不成立。下跌月里 LO 每月赚 0.27%，TC 赚 1.42%：TC 赢在自己赚钱，没有看到额外的保护。数字不变，读法以 <a href='2026-12-20_IDEA-105_商品趋势加展期_复核.html'>新的一页</a> 为准。</p>
<div class='verdict'><b>结论：按预设规则通过，建议写 spec（由主管决定）。</b>问题是：底仓的商品袋改成“趋势加展期、能做空”（TC），在股债 60/40 亏钱的月份里是不是比只做多（LO）好。
在 1994-03 到 2011-05 的 {rule['down_months']} 个压力月里，TC 每月比 LO 多 <b>{pct(rule['mean_down_pct'], 2)}</b>（p = {rule['p']:.3f}）；
<b>去掉 2008 年</b>还多 {pct(ex08['mean_down_pct'], 2)}（p = {ex08['p']:.3f}），<b>只看 1993–2005</b> 多 {pct(early['mean_down_pct'], 2)}（p = {early['p']:.3f}）；
任意去掉一年，p 最大 {ph['max_p']:.3f}。其余月份 TC 每月少 {pct(abs(rule['mean_up_pct']), 2, False)}，所以这主要是<b>对冲形状</b>，不是整体更赚钱：
整段 D 月均只有 {pct(res['d_whole_window']['numbers']['mean_D_pct'], 2)}，夏普 {tc['sharpe']:.2f} 对 {lo['sharpe']:.2f}，最大回撤 {pct(tc['maxdd_pct'], 1)} 对 {pct(lo['maxdd_pct'], 1)}。
趋势单独就过线，展期单独差距也是正的但太吵、不过线：只做趋势 p = {rest['arms_vs_lo']['trend']['rule']['p']:.3f}，只做展期 p = {rest['arms_vs_lo']['carry']['rule']['p']:.3f}。
G161 已经看过的 CME 2011–2021 也是同一个方向（表 8，不计数）。</div>

<h2>1. 方法：两只臂怎么搭</h2>
<p>19 个 pysystemtrade 商品期货分三类：能源 5（WTI、布伦特、天然气、取暖油、汽油）、金属 5（黄金、白银、铜、铂、钯）、农产品 9（玉米、大豆、芝加哥小麦、豆粕、豆油、糙米、活牛、瘦肉猪、育肥牛）。计划写的堪萨斯小麦 KR_WHEAT 和燕麦 OATS 在湖里叫 REDWHEAT 和 OAT，按计划“名字对不上就列出并不用”的规则没有用，见表 10。
一个品种有了 256 天收益、并且过去 63 天里至少 20 天有远月价格，才进入（趋势和展期的输入都有）；每类至少 2 个品种的月份才计入。两只臂只差预测分：</p>
<div class='formula'>$$\\sigma_{{i,t}} = 16\\cdot\\text{{EWSD}}_{{35}}(r_i),\\qquad \\text{{EWMAC}}_{{f,s}} = \\frac{{\\text{{EMA}}_f(P_i) - \\text{{EMA}}_s(P_i)}}{{P_i\\,\\sigma_{{i,t}}/16}}\\times\\text{{标量}}$$
$$F^{{\\text{{trend}}}} = \\tfrac13\\big(\\text{{EWMAC}}_{{16,64}} + \\text{{EWMAC}}_{{32,128}} + \\text{{EWMAC}}_{{64,256}}\\big),\\qquad F^{{\\text{{carry}}}} = 30\\cdot\\text{{EMA}}_{{90}}\\!\\left(C_{{i,t}}/\\sigma_{{i,t}}\\right)$$
$$\\text{{TC：}}F = 1.2\\,(0.6\\,F^{{\\text{{trend}}}} + 0.4\\,F^{{\\text{{carry}}}}),\\qquad \\text{{LO：}}F = 10,\\qquad w_{{i,t}} = \\frac{{F}}{{10}}\\cdot\\frac{{b_i}}{{\\sigma_{{i,t}}}}$$
$$D_m = k_m^{{TC}} r_m^{{TC}} - k_m^{{LO}} r_m^{{LO}},\\qquad \\bar D_{{\\text{{down}}}} = \\text{{mean}}\\{{D_m : L_m < 0\\}},\\qquad H_0:\\ \\bar D_{{\\text{{down}}}} \\le 0$$</div>
<p>成本：每次交易 1 个最小变动价位加 IBKR 每张手续费（取对应 CME 品种的参数），换月算两次交易。每只臂每月末按过去 63 天波动调到 10%（$k_m$），下个月用。
<b>通过要两个都成立（数据前定）</b>：全程 p ≤ 0.10，<b>并且</b>去掉 2008 年 p ≤ 0.10——只靠 2008 年的通过不算通过。</p>
{notation_table(notation_rows(rule, k_tc), delim=("$", "$"), note="例子是 WTI 原油（CRUDE_W）2008-07-31 收盘的真实数字（pysystemtrade），那是油价从 147 美元掉头的月份。")}

<h2>2. 两只臂的走势</h2>
{c1}
<p>月度相关：LO 和 60/40 +{p['P8_corr']['LO']['6040']:.2f}、和标普 +{p['P8_corr']['LO']['SP500']:.2f}；TC 和 60/40 {p['P8_corr']['TC']['6040']:+.2f}、和标普 {p['P8_corr']['TC']['SP500']:+.2f}；TC 和 LO {p['P8_corr']['TC_vs_LO']:+.2f}。
D 对标普 500 和 10 年国债的月度 beta（Newey-West）：标普 {p['P2_D_on_SP500_US10']['SP500']['beta']:+.2f}（t {p['P2_D_on_SP500_US10']['SP500']['t']:.1f}），国债 {p['P2_D_on_SP500_US10']['US10']['beta']:+.2f}（t {p['P2_D_on_SP500_US10']['US10']['t']:.1f}），
常数 {100 * p['P2_D_on_SP500_US10']['const']['beta']:+.2f}% 每月（t {p['P2_D_on_SP500_US10']['const']['t']:.1f}）。读法：LO 带着股票 beta，TC 没有；D 的好处就是去掉了这个 beta。</p>

<h2>3. 规则与预设报告</h2>
{tbl(rule_head, rule_rows, "表 4 · 规则：压力月（60/40 代理亏钱的月份）里 D = TC − LO",
     "块长 6 个月、2,000 次、种子 20261219，都在数据前定。计划里的功效：真实差距 +0.5% 每月时两项都通过的概率 47.6%，没有差距时误报 8.1%（rule_power.json）。")}
{tbl(["60/40 最差的 10% 月份", "数字"], [["月数 / 门槛", f"{wd['months']} 个月，60/40 ≤ {pct(wd['threshold_pct'], 2)}"], ["D 均值", f"<b>{pct(wd['mean_D_pct'], 2)}</b>"],
     ["LO / TC 均值", f"{pct(wd['mean_LO_pct'], 2)} / {pct(wd['mean_TC_pct'], 2)}"], ["月份", ", ".join(wd["months_list"])]], "表 5 · 最差一成（预设报告）")}
{tbl(["事件", "LO", "TC", "60/40 代理"], ep_rows, "表 6 · 五段事件（缩放后，复利）", "1997–98 和 2008 下半年 LO 亏 20–25%、TC 赚；2003–07 商品牛市 LO 赚得多一倍——TC 不是在所有压力里都赢，它让出了牛市的一部分。")}
{tbl(["比较", "压力月 D 均值", "规则 p", "其余月 D 均值", "该臂夏普", "该臂最大回撤"], arm_rows, "表 6a · 趋势和展期分开（报告，不计数）", "趋势单独就过线；展期单独差距也为正但波动大、不过线，但它的计数查看 P7-2 是正的（t 2.14），按计划保留在合成里。")}
{tbl(["年份", "D 全年合计（百分点）", "去掉这一年的规则 p（事后，不计数）"], yr_rows, "表 6c · D 按年份，和去掉一年后的规则",
     "1998、2001、2008 三年贡献最大；18 年里有 10 年 TC 输给 LO，2002、2003、2005、2007、2009 每年输 12–20 个百分点。任意去掉一年 p 都 ≤ 0.04。2011 年只到 5 月。")}
{tbl(["类别", "压力月 D 均值", "其余月", "全部月"], cls_rows, "表 6b · 按类别（各臂的缩放贡献按类加总）", "农产品和能源贡献了压力月的大部分差距；金属两边差不多。")}

<h2>4. 三次计数查看（P7，训练期）</h2>
{tbl(["查看", "问题", "斜率", "t", "IC", "p", "样本（品种-月）", "ledger", "缺价当 0 的 t（沙盒）"], look_rows, "表 3 · 月末打分对下 21 个交易日的风险缩放收益，品种内（ts_momentum 家族）",
     f"三个都是正的。注意：前向收益要求 21 个连续有价的交易日，pysystemtrade 有些日子个别品种没有快照，所以只用了 {q['look_sample']['P7-1']} / {q['scored_root_months']} 个打分月；"
     "把缺价当 0 收益（沙盒，不计数）后样本 3,920，t 更高。记录的数字不改。")}

<h2>5. 经济链条与十二项检查</h2>
{tbl(["环节", "含义", "结果", "关键数字"], chk_rows, "表 11 · 十二项描述性检查（eda_results.json）",
     "四个失效条件里三个被否定（急反转、通胀繁荣、美元走强时 TC 反而赢得更多）；股市回撤时也是 TC 赢。“无趋势的年份”成立：趋势最弱的三分之一年份 TC 年均 +0.7%，其他年份 +14.6%。")}

<h2>6. 底仓代理和已看过的窗口</h2>
{c2}
{tbl(["底仓代理", "月均", "夏普", "最大回撤", "Calmar", "最差月"], bb_rows, "表 7a · 三腿等风险的底仓代理（报告）", "商品一腿换成 TC，最大回撤从 −21% 降到 −9%，夏普 1.09 → 1.34。")}
{c3}
{tbl(["CME 2011-08 到 2021-12（已看过）", "压力月", "D 均值", "p"], seen_rows, "表 8 · 已看过的窗口（描述，不计数）",
     "R1 里有底仓的商品模块，所以用 R1 当标签会天然偏向 TC；CME 60/40 代理没有这个问题，结论同向。")}

<h2>7. 数据和过程的说明</h2>
<p><b>标签修正。</b>第一次跑规则时，60/40 标签把任一腿没有价格的日子整天丢掉（4,691 天里 90 天，多是债市休市日，例如 2008-10-13 标普 +14.1%），
所以 2008 年 10 月读成 −17.4%（应约 −10%）。按计划的定义改回“没有价格那天那腿收益为 0”，和两只臂的做法一致。修正前的读数：全程 p 0.0145（79 个压力月），去掉 2008 年 0.035，1993–2005 0.0165——
修正前后都通过，方向和大小都没变。三次查看不用标签，不受影响。记录在 sandbox_log.jsonl。</p>
<p><b>读数据的顺序。</b>计划提交（03:06）后，先读了输入审计（品种日期、远月价填充、最大日收益、每笔成本、展期中位数）和查看的输入形状，然后 03:08 记录三次查看，之后才读两只臂的收益。</p>
{tbl(["品种", "湖里第一天", "进入日", "远月价填充"], fill_rows, "表 10 · 品种和展期数据（P1）",
     f"计划写的 KR_WHEAT、OATS 在湖里叫 REDWHEAT、OAT（计划的代码写错了）；按计划第 0 节的规则不用，读完数据后不再加进来，留给 spec。最后快照不在 23:00 UTC 的天数占 {100 * q['share_last_snapshot_not_23utc']:.1f}%；"
     f"活着的品种-日里只有趋势（远月价缺）的占 {100 * q['share_live_root_days_trend_only']:.0f}%；超过 10 倍标准差的日收益：{q['outliers_above_10sd']}。"
     "成本参数用对应 CME 品种的最小变动价位和手续费；pysystemtrade 价格与 CME 结算价的单位比在 0.99–1.11 之间（只用来换算成本，不进收益）。")}
{tbl(["数字", "种类", "生成时间", "来源"], [
        ["计划、功效模拟", "数据前", "2026-12-19 03:06（9fe20f3e）", "eda_plan.md、rule_power.json"],
        ["三次计数查看", "新运行，计数", "2026-12-19 03:08:10", "signal ledger 第 74–76 行，p7_looks.json"],
        ["十二项检查、规则", "新运行", "2026-12-19 03:12 后（标签修正后）", "<code>eda run</code> → eda_results.json；run_rest.py → results/rest.json"],
        ["去一年、缺价当 0", "新运行，事后，不计数", "2026-12-19 03:13", "posthoc.py → results/posthoc.json"],
        ["pysystemtrade 期货", "数据", "湖内，只读 1993-01 至 2011-05", "pysystemtrade/futures_chain/pst/native（WARN，DX120）"],
        ["CME 结算价", "数据，已看过的窗口", "湖内，2010-06 至 2021-12", "databento cme、cme_ext（已签收）"],
        ["R1", "已记录的结果", "G144", "ladder_daily.csv.gz"],
        ["COT、FRED（VIX、CPI、美元、DTB3）", "数据", "湖内，读 1993-01 至 2011-05", "cftc_cot、fred（已签收）"],
    ], "表 12 · 每个数字从哪来")}
"""  # noqa: E501
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>IDEA-105 商品趋势加展期 EDA</title>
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
