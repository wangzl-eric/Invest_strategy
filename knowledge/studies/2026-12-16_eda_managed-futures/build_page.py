# flake8: noqa: E121, E122, E128 (the tables inside the page template follow the page, not the code)
"""IDEA-102 EDA page in Chinese (G161): 2026-12-17_IDEA-102_管理期货趋势展期_数据探索.html from the saved results (no look, no new statistic on returns).

Run: ``PYTHONPATH=. python knowledge/studies/2026-12-16_eda_managed-futures/build_page.py``.
Reads eda_results.json, results/{rest,failure_review}.json, results/daily.csv.gz and results/positions_weekly.csv.gz;
the cash line (DTB3) and two forecast examples are re-read from the lake to 2021-12-31.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

from knowledge.shared.book_chart import BookSpec, book_chart, plotly_script
from knowledge.shared.eda.data import load_cash
from knowledge.shared.notation import notation_table
from knowledge.shared.table_fold import fold, short

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cta  # noqa: E402

CN_ROOT = {
    "ES": "标普 500 E-mini", "NQ": "纳指 100 E-mini", "RTY": "罗素 2000", "YM": "道指 E-mini", "EMD": "标普中盘 400",
    "NKD": "日经 225（美元）", "ZT": "2 年美债", "ZF": "5 年美债", "ZN": "10 年美债", "TN": "超 10 年美债",
    "ZB": "30 年美债", "UB": "超长美债", "6A": "澳元", "6B": "英镑", "6C": "加元", "6E": "欧元", "6J": "日元",
    "6M": "墨西哥比索", "6N": "纽元", "6S": "瑞郎", "CL": "WTI 原油", "NG": "天然气", "HO": "取暖油", "RB": "汽油",
    "BZ": "布伦特原油", "GC": "黄金", "SI": "白银", "HG": "铜", "PL": "铂", "PA": "钯", "ZC": "玉米", "ZS": "大豆",
    "ZW": "芝加哥小麦", "KE": "堪萨斯小麦", "ZM": "豆粕", "ZL": "豆油", "ZO": "燕麦", "ZR": "糙米", "LE": "活牛",
    "HE": "瘦肉猪", "GF": "育肥牛",
}  # fmt: skip
SLEEVE = {"equity": "equity", "bonds": "rates", "fx": "other", "energy": "commodity", "metals": "commodity",
          "agriculture": "commodity"}  # fmt: skip
CN_CLASS = {
    "equity": "股指",
    "bonds": "美债",
    "fx": "外汇",
    "energy": "能源",
    "metals": "金属",
    "agriculture": "农产品",
}
CN_CHECK = {
    "slow_reaction": ("谁在动", "价格按月延续（方差比 > 1）"),
    "hedgers_pay_carry": ("压力", "商品套保方（COT 商业持仓）的方向和展期收益对得上"),
    "carry_persists": ("痕迹", "持有能赚多少（carry）变得很慢（这个月和上个月的相关 > 0.5）"),
    "costs_and_turnover": ("痕迹", "按我们的成本能交易（每年成本 < 2%）"),
    "book_vs_r1_down_months": ("收益", "R1 亏的月份里 CTA 和 R1 不同向"),
    "crisis_windows": ("收益", "四个股市危机窗口里赚钱"),
    "short_bonds_in_bond_bears": ("收益", "债熊时能做空美债（底仓做不到）"),
    "trendless_years": ("失效：无趋势", "没趋势的年份信号弱、账亏"),
    "reversals": ("失效：急反转", "波动突升后 10 天亏"),
    "crowding": ("失效：拥挤", "投机盘一起撤的时候亏"),
    "carry_crash": ("失效：避险", "高波动时 carry 亏"),
    "bear_rebound": ("失效：熊市反弹", "股市反弹时股指仍做空、亏"),
}
#: the numbers of each check in words
CN_NUMBERS = {
    "slow_reaction": "股指 {median_vr_by_class[equity]}，美债 {median_vr_by_class[bonds]}，外汇 {median_vr_by_class[fx]}，能源 {median_vr_by_class[energy]}，金属 {median_vr_by_class[metals]}，农产品 {median_vr_by_class[agriculture]}（大于 1 才算延续）",
    "hedgers_pay_carry": "相关的中位数 {median_corr}，{n_roots} 个品种",
    "carry_persists": "{n_roots} 个品种全部达标",
    "costs_and_turnover": "每年成本 {cost_pct_a_year}%，一年买卖的合约金额是本金的 {turnover_notional_a_year} 倍",
    "book_vs_r1_down_months": "{months} 个月里底仓亏了 {r1_down_months} 个月；和底仓的相关：全部月份 {corr_all}，亏钱月份 {corr_down}；底仓动 1，它动 {beta_all} 和 {beta_down}",
    "crisis_windows": "4 次里 3 次赚钱（{first_scaled_day} 起算）",
    "short_bonds_in_bond_bears": "3 段里只有 1 段大多在做空",
    "trendless_years": "—",
    "reversals": "{onsets} 次；之后 10 天平均 {mean_10d_after_onset_pct:+}%，平时 10 天 {mean_10d_all_pct:+}%",
    "crowding": "和投机盘仓位的相关中位数 {median_corr_noncomm_vs_book_weight}；他们一起撤的月份每个品种平均 {mean_root_month_contrib_bp_when_crowd_exits} 个基点，其余月份 {mean_root_month_contrib_bp_other:+} 个（{root_months} 个品种月）",
    "carry_crash": "高波动时折合每年 {annualised_on_pct:+}%，其余时间 {annualised_off_pct}%（{days_on} 天）",
    "bear_rebound": "反弹时折合每年 {annualised_on_pct}%，其余时间 {annualised_off_pct:+}%（{days_on} 天）",
}
CN_STATUS = {"holds": "成立", "refuted": "<b>不成立</b>", "undecided": "说不清"}


def tbl(head, rows, label, note=""):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    n = f"<p class='note'>{note}</p>" if note else ""
    return f"<p class='cap'>{label}</p><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>{n}"


def pct(x, nd=2, sign=True):
    return "—" if x is None else (f"{x:+.{nd}f}%" if sign else f"{x:.{nd}f}%")


def notation_rows(d: cta.Data, k_book: float) -> list:
    """符号说明 with real numbers for CL (WTI) at the 2014-07-31 close, the start of the oil collapse."""
    t = pd.Timestamp("2014-07-31")
    sig = cta.ann_vol(d.ret)
    tr, ca = cta.trend_forecast(d, sig), cta.carry_forecast(d, sig)
    F = cta.combined(tr, ca)
    e = cta.ewmac(d, sig, 16, 64, 7.5)
    s, p, c = (
        sig.loc[t, "CL"],
        d.price.loc[t, "CL"],
        d.carry.reindex(d.ret.index).ffill().loc[t, "CL"],
    )
    b = 0.10 / 6 / 5
    w = F.loc[t, "CL"] / 10 * b / s
    return [
        ("r_{i,t}", "r 下标 i、t", "品种 i 第 t 天的收益：持有合约结算价的日变化（换月日用新合约），CME 结算价", "小数（日）",
         f"CL 2014-07-31：{100 * d.ret.loc[t, 'CL']:+.2f}%"),
        (r"\sigma_{i,t}", "sigma", "品种 i 的年化波动：日收益的指数加权标准差（跨度 35 天）× 16", "年化",
         f"CL 2014-07-31：{100 * s:.1f}%"),
        (r"\text{EWSD}_{35}", "EWSD 35", "指数加权标准差，跨度 35 天（越近的日子权重越大）", "和输入同单位",
         f"CL 日收益的 EWSD：{100 * s / 16:.2f}%（× 16 得年化）"),
        (r"\text{EMA}_n", "EMA n", "n 天跨度的指数加权均线", "和输入同单位",
         f"CL 2014-07-31：EMA_16 − EMA_64 = {float((d.level['CL'].ffill().ewm(span=16).mean() - d.level['CL'].ffill().ewm(span=64).mean()).loc[t]):+.2f} 美元"),
        (r"H_0", "H 零", "原假设：CTA 账在 R1 下跌月里不赚钱（均值 ≤ 0）；p 小于 0.10 才拒绝", "—", "这次没有拒绝（p = 1.000）"),
        (r"P_{i,t}", "P", "品种 i 的价格：Panama 回调连续价（算趋势用）和持有合约的原价（算波动的价格单位用）", "价格",
         f"CL 原价 {p:.2f} 美元/桶"),
        (r"\text{EWMAC}_{f,s}", "EWMAC f s", "快慢均线差：P 的 f 天指数均线减 s 天指数均线，除以价格单位的日波动 P·σ/16，再乘标量（16/64 用 7.5）",
         "预测分（−20 到 20）", f"CL 2014-07-31，(16,64)：{e.loc[t, 'CL']:+.1f}"),
        (r"F^{\text{trend}}", "F 趋势", "三档速度 (16,64)、(32,128)、(64,256) 的 EWMAC 的平均，截在 ±20", "预测分",
         f"CL：{tr.loc[t, 'CL']:+.1f}"),
        (r"C_{i,t}", "C", "期限结构 carry：(ln 近月价 − ln 次月价) 按两合约到期天数年化，正 = 现货升水（backwardation）", "年化",
         f"CL：{100 * c:+.1f}%"),
        (r"F^{\text{carry}}", "F carry", "C/σ 的 90 天指数均线 × 30，截在 ±20", "预测分", f"CL：{ca.loc[t, 'CL']:+.1f}"),
        (r"F", "F", "合成预测：1.2 ×（0.6 F^trend + 0.4 F^carry），截在 ±20；没有次月合约那天只用 F^trend", "预测分",
         f"CL：{F.loc[t, 'CL']:+.1f}"),
        (r"b_i", "b", "品种 i 的风险预算：0.10 ÷ 活着的类别数 ÷ 该类里活着的品种数", "年化波动",
         f"能源 5 个品种、6 类：0.10 ÷ 6 ÷ 5 = {100 * b:.2f}%"),
        (r"w_{i,t}", "w", "品种 i 的名义仓位（占资本）：(F/10) × b/σ；变动小于 F=10 时仓位的 10% 不调（缓冲）", "倍资本",
         f"CL 目标 {100 * w:+.1f}%（缩放前）"),
        (r"k_m", "k", "月末 m 定、下个月用的缩放倍数：0.10 ÷ 账过去 63 天的年化波动（头两个月至少 21 天）", "倍",
         f"整本账 2014-07 月末：{k_book:.2f}"),
        (r"\bar c_{\text{down}}", "c 横 down", "CTA 账在 R1 亏钱的月份里的月均收益（对冲规则看的就是它）", "% 每月", "−1.218%（56 个月）"),
        (r"p", "p", "单边圆形块自助法 p 值：5 个月一块，2,000 次，每次重算 R1 的下跌月和 CTA 在其中的均值；p = 均值 ≤ 0 的次数占比",
         "概率", "1.000（线 0.10）"),
    ]  # fmt: skip


def main() -> None:
    res = {c["check"]: c for c in json.loads((HERE / "eda_results.json").read_text())}
    rest = json.loads((HERE / "results/rest.json").read_text())
    fr = json.loads((HERE / "results/failure_review.json").read_text())
    daily = pd.read_csv(HERE / "results/daily.csv.gz", index_col=0, parse_dates=True)
    pos = pd.read_csv(
        HERE / "results/positions_weekly.csv.gz", index_col=0, parse_dates=True
    )
    d = cta.load()
    cash = load_cash(daily.index, clock=cta.END)
    k_book = float(daily["book"].loc[:"2014-07-31"].tail(63).std() * 252**0.5)
    k_book = 0.10 / k_book if k_book else float("nan")
    hr, looks = rest["hedge_rule"], {x["look_id"]: x for x in rest["looks"]}

    # ---- figure 1: the CTA books against R1 ------------------------------------------------------------------------
    r1_desc = "底仓配置梯子 R1：五个模块按波动倒数配，ETF，总收益"
    specs1 = {
        "book": BookSpec("M-106 CTA 趋势加 carry（41 个 CME 品种）", "六类等风险，每个品种按预测分做多或做空，调到 10% 波动",
                         "#d62728", main=True, excess=True, holds="41 个 CME 期货", differs="能做空，有杠杆"),
        "trend": BookSpec("M-107 CTA 只用趋势", "三档 EWMAC，同样的配法和缩放", "#ff7f0e", excess=True),
        "carry": BookSpec("M-108 CTA 只用 carry", "期限结构 carry，同样的配法和缩放", "#9467bd", dash="dot", excess=True),
        "R1": BookSpec("M-070 底仓 R1（配置梯子）", r1_desc, "#7f7f7f", dash="dash", holds="ETF", differs="只做多"),
    }  # fmt: skip
    hold = pos.reindex(columns=cta.ROOTS)
    labels = {r: f"{r} {CN_ROOT[r]}" for r in cta.ROOTS}
    sleeves = {r: SLEEVE[cta.CLASS_OF[r]] for r in cta.ROOTS}
    marks = [(a, f"危机 {n}") for n, (a, _b) in {
        "2011-08": ("2011-07-22", ""), "2015-16": ("2015-08-17", ""), "2018-Q4": ("2018-10-01", ""),
        "2020-03": ("2020-02-19", "")}.items()]  # fmt: skip
    c1 = book_chart(
        daily[list(specs1)].dropna(subset=["book"]), specs1, holdings=hold, holdings_book="book", labels=labels,
        sleeves=sleeves, marks=marks, presets=[("全程", "2011-08-01"), ("2014 年起", "2014-01-02"), ("2018 年起", "2018-01-02")],
        cash=cash, element_id="c1", fig_label="图 1", table_label="表 2",
        caption="2011-08-01 至 2021-12-31（训练期），日度。CTA 三条是 CME 结算价的超额收益（期货不占现金），扣交易成本，"
                "每月按过去 63 天波动调到 10%（事前）；R1 是 ETF 总收益，表里的夏普减去 3 个月国库券。"
                "持仓是 M-106 每周五的名义仓位（% 资本），外汇放在“其他”；短端美债（ZT）名义最大，见表 15。",
    )  # fmt: skip

    # ---- figure 2: commodity side by side (§2c, never merged) --------------------------------------------------------
    specs2 = {
        "commodity": BookSpec("M-109 CTA 商品子账（23 个 CME 商品）", "同样的预测分，只做能源、金属、农产品，调到 10% 波动",
                              "#2ca02c", main=True, excess=True, holds="CME 商品期货", differs="能做空"),
        "COMMOD_10pct": BookSpec("M-063 底仓商品模块（调到 10% 波动）", "原油、铜、农产品、综合商品 ETF，按同样的事前办法调到 10%",
                                 "#8c564b", dash="dash", holds="商品 ETF", differs="只做多"),
    }  # fmt: skip
    c2 = book_chart(
        daily[list(specs2)].dropna(), specs2, marks=[("2014-06-02", "油价崩盘 →"), ("2016-02-29", "← 见底")],
        presets=[("全程", "2011-08-01"), ("油价崩盘", "2014-06-02")], cash=cash, element_id="c2", fig_label="图 2",
        table_label="表 8", include_style=False,
        caption="两本账来自两个数据源（CME 结算价 / ETF），只并排看、不合并。M-063 是先前算好的底仓模块，"
                "这里按 CTA 同样的事前办法调到 10% 波动。描述，不计入任何检验。",
    )  # fmt: skip

    # ---- tables ---------------------------------------------------------------------------------------------------
    pw = rest["power_from_plan"]
    rule_rows = [
        ["<b>规则：底仓亏钱的月份里，这本账的月均收益</b>", f"<b>{pct(hr['mean_down_pct'], 3)}</b>（{hr['r1_down_months']} 个月，共 {hr['months']} 个月）"],
        ["碰巧的可能（自助法 p，要不超过 0.10）", f"<b>{hr['p_one_sided']:.3f}：不达标</b>"],
        ["计划里算的误报率 / 查得出来的把握", f"{100 * pw['null: no premium, no hedge']:.0f}% / {100 * pw['hedge +0.50% a month in R1 down months']:.0f}%（每月 +0.5% 的对冲）"],
        ["久期模块亏钱的月份（利率上行）", f"{pct(rest['b_duration_down']['mean_pct'], 2)}（{rest['b_duration_down']['months']} 个月），其余月份 {pct(rest['b_duration_down']['mean_other_pct'], 2)}"],
        ["只看择时时趋势分的 t", f"-1.13（账本记 {looks['P7-1']['t']:.2f}）（计划预期 0.65–1.0）"],
        ["底仓上涨月 / 下跌减上涨", f"{pct(hr['mean_up_pct'], 3)} / {pct(hr['down_minus_up_pct'], 3)}（90% 区间 {hr['down_minus_up_90ci_pct'][0]:+.2f}% 到 {hr['down_minus_up_90ci_pct'][1]:+.2f}%）"],
    ]  # fmt: skip
    # 2026-12-24: the ledger's t of these looks counted trading days as rows. t and one-sided p with the right count are
    # copied from alpha_research/research/framework_audit/2026-12-22_g238_look_lag.md; the ledger is not rewritten.
    fixed = {
        "P7-1": ("-1.13", "0.87"),
        "P7-2": ("-0.77", "0.78"),
        "P7-3": ("-1.21", "0.89"),
    }
    shown = {k: f"{fixed[k][0]}（账本记 {looks[k]['t']:.2f}）" for k in fixed}
    look_rows = [[{"P7-1": "第一次", "P7-2": "第二次", "P7-3": "第三次"}[lid], q, f"{looks[lid]['slope']:.1e}", shown[lid], f"{looks[lid]['ic_mean']:+.3f}",
                  fixed[lid][1], looks[lid]["n"], looks[lid]["ledger_id"]]
                 for lid, q in (("P7-1", "趋势分"), ("P7-2", "carry 分"), ("P7-3", "合成分"))]  # fmt: skip
    cw = res["crisis_windows"]["numbers"]["return_and_maxdd_pct"]
    crisis_rows = [[n, a, b, pct(cw[n][0]), pct(cw[n][1])] for n, (a, b) in {
        "2011-08": ("2011-08-01*", "2011-10-03"), "2015-16": ("2015-08-17", "2016-02-11"),
        "2018-Q4": ("2018-10-01", "2018-12-24"), "2020-03": ("2020-02-19", "2020-03-23")}.items()]  # fmt: skip
    chk_rows = []
    for name, (link, imp) in CN_CHECK.items():
        c = res[name]
        chk_rows.append(
            [
                link,
                imp,
                CN_STATUS[c["status"]],
                CN_NUMBERS[name].format(**c.get("numbers", {})),
            ]
        )
    cs = rest["commodity_side_by_side"]["rows"]
    side_rows = [[lab, f(cs["cta_commodity_10pct"]), f(cs["commod_module_10pct"]), f(cs["commod_module_recorded"])]
                 for lab, f in (
                     ("R1 下跌的 56 个月，月均", lambda x: pct(x["mean_in_r1_down_pct"], 2)),
                     ("全程月均", lambda x: pct(x["mean_pct"], 2)), ("夏普", lambda x: f"{x['sharpe']:.2f}"),
                     ("最大回撤", lambda x: pct(x["maxdd_pct"], 1)),
                     ("油价崩盘 2014-06 到 2016-02，收益", lambda x: pct(x["oil_2014_06_2016_02_return_pct"], 1)),
                     ("油价崩盘，最大回撤", lambda x: pct(x["oil_maxdd_pct"], 1)))]  # fmt: skip
    cls_rows = [
        [CN_CLASS[c], f"{v:+.1f}"]
        for c, v in sorted(fr["class_sum_r1_down_pct"].items(), key=lambda x: x[1])
    ]
    sp = fr["split"]
    split_rows = [
        ["平均仓位（整段的平均名义仓位 × 收益）", f"{sum(sp['average_position']['all_months_pct_a_month'].values()):+.2f}%（股指 {sp['average_position']['all_months_pct_a_month']['equity']:+.2f}，美债 {sp['average_position']['all_months_pct_a_month']['bonds']:+.2f}）", f"{sp['average_position']['total_r1_down_pct']:+.1f}"],
        ["择时（仓位偏离平均的部分 × 收益）", f"{sum(sp['timing']['all_months_pct_a_month'].values()):+.2f}%（股指 {sp['timing']['all_months_pct_a_month']['equity']:+.2f}）", f"<b>{sp['timing']['total_r1_down_pct']:+.1f}</b>"],
    ]  # fmt: skip
    why = {"2011-09": "避险，做多美债赚（美债 +1.1）", "2013-05": "缩减恐慌：长期涨后做多美债（美债 −5.3）",
           "2019-09": "动量崩：农产品 −2.3、美债 −1.7、能源 −1.1", "2014-09": "做空商品、做多美元（金属 +1.9、外汇 +1.3）",
           "2014-07": "能源反转（−3.6）", "2018-02": "波动冲击前做多股指（股指 −3.2）", "2018-10": "做多股指和能源（−3.3、−2.6）",
           "2016-10": "到处小亏", "2020-02": "做多美债（+3.3）", "2016-05": "到处小亏"}  # fmt: skip
    case_rows = [[m, f"{v['R1_pct']:+.1f}", f"<b>{v['CTA_pct']:+.1f}</b>" if v["CTA_pct"] > 0 else f"{v['CTA_pct']:+.1f}", why[m]]
                 for m, v in fr["worst_r1_months"].items()]  # fmt: skip
    scope_rows = [[("<b>六类（计划）</b>" if n.startswith("plan") else
                    {"without bonds": "去掉美债", "without bonds and equity": "去掉美债和股指", "commodities only": "只做商品"}[n]),
                   f"{v['sharpe']:.2f}", pct(v["mean_r1_down_pct"]), pct(v["mean_r1_up_pct"]), f"{v['p']:.2f}", f"{v['corr_r1']:+.2f}"]
                  for n, v in fr["scopes"].items()]  # fmt: skip
    nb = rest["neighbours"]
    nb_rows = [[n.replace("alone", "单独").replace("faster", "更快").replace("slower", "更慢").replace("plan", "计划三档"),
                f"{v['trend_t']:.2f}" if "trend_t" in v else f"-1.13（账本记 {looks['P7-1']['t']:.2f}；第一次看收益）", f"{v['book_sharpe']:.2f}",
                pct(v["hedge_mean_down_pct"]), f"{v['hedge_p']:.2f}"] for n, v in nb.items()]  # fmt: skip
    lev = rest["leverage"]
    lev_rows = [[f"{r} {CN_ROOT[r]}", f"{v['median']:.2f}×", f"<b>{v['max']:.2f}×</b>" if v["max"] > 10 else f"{v['max']:.2f}×"]
                for r, v in list(lev["per_root"].items())[:8]]  # fmt: skip
    dq_rows = [[f"{k} / {v['cme']}", v["days"], " / ".join(f"{x:.2f}" for x in v["corr_lag_-1_0_+1"]), f"{v['mean_abs_diff_bp']:.1f}",
                f"{v['rolls_pst']} / {v['rolls_cme']} / {v['roll_dates_matched']}", f"{v['bad_prints_pst_only']} / {v['bad_prints_cme_only']}"]
               for k, v in rest["data_quality_pst"].items()]  # fmt: skip
    p4 = rest["panels"]

    css = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1080px;margin:24px auto;padding:0 16px;color:#222;line-height:1.6}
h1{font-size:24px}h2{font-size:19px;margin-top:32px;border-bottom:1px solid #ddd}table{border-collapse:collapse;font-size:13px;margin:6px 0 4px}
td,th{border:1px solid #ddd;padding:4px 8px;text-align:left}th{background:#f4f4f4}.cap{font-weight:600;margin:14px 0 2px}.note{font-size:12px;color:#666}
.verdict{background:#fff4f0;border-left:4px solid #d62728;padding:10px 14px}.formula{background:#f8f8f8;padding:8px 12px;font-family:Menlo,monospace;font-size:13px;white-space:pre-wrap}"""
    body = f"""
<h1>跟着趋势做期货，能不能在底仓亏钱时帮上忙？（IDEA-102）</h1>
<p class='note'>2026-12-17 · 数据只读到 2021 年底 · 计划写在读数据之前</p>
<div class='verdict'><b>结论：不能。底仓亏钱的月份，它多半也亏。</b>按事先定好的规则，建议关掉这张卡。在底仓（当时叫 R1）亏钱的 56 个月里，这本期货趋势账（CTA）月均
<b>{pct(hr['mean_down_pct'], 2)}</b>，这个数大于零只是碰巧的可能（自助法 p）是 {hr['p_one_sided']:.2f}（要 ≤ 0.10）；底仓赚钱的月份它月均 {pct(hr['mean_up_pct'], 2)}，月度相关 +0.45。（2026-12-24 注：自助法的 p 是把历史重抽样算出来的，不算证据；看真实历史就够：底仓亏钱的月份，这本账多半也亏。）
换任何一档速度、去掉美债或股指，下跌月均值都还是负的。<br>
CTA 账本身有一点溢价（夏普 {p4['P4']['variants']['book']['sharpe']:.2f}，扣成本），但来自<b>长期偏多的平均仓位</b>：这十年它平均做多美债（相当于本金的 2.3 倍）和股指，
和底仓拿的是同样的东西；真正的择时部分在底仓下跌月里亏了 {sp['timing']['total_r1_down_pct']:.1f} 个百分点。
唯一像对冲的是<b>商品子账</b>：油价崩盘期间 +34.1%，同期底仓商品模块 −34.1%（都调到 10% 波动）。
这段数据里<b>没有 2008 年</b>（CME 数据 2010-06 起），<b>2022 年没读</b>。</div>

<h2>1. 方法：账怎么搭</h2>
<p>41 个 CME 期货分六类：股指 6、美债 6、外汇 8、能源 5、金属 5、农产品 11（含活牛、瘦肉猪、育肥牛）。两种短期利率期货（ZQ、SR3）不用：零利率时几乎不动，按波动配会放到本金的 68 倍。</p>
<p>每个品种看快慢均线谁在上面，差得越明显仓位越大；再加上持有它能赚多少（近月比远月贵就有得赚，叫 carry）；整本账调到一年 10% 的波动。收盘算分，第二天持有。</p>
<details><summary>公式和符号</summary>
<div class='formula'>$$\\sigma_{{i,t}} = 16\\cdot\\text{{EWSD}}_{{35}}(r_i),\\qquad \\text{{EWMAC}}_{{f,s}} = \\frac{{\\text{{EMA}}_f(P_i) - \\text{{EMA}}_s(P_i)}}{{P_i\\,\\sigma_{{i,t}}/16}}\\times\\text{{标量}}$$
$$F^{{\\text{{trend}}}} = \\tfrac13\\big(\\text{{EWMAC}}_{{16,64}} + \\text{{EWMAC}}_{{32,128}} + \\text{{EWMAC}}_{{64,256}}\\big),\\qquad F^{{\\text{{carry}}}} = 30\\cdot\\text{{EMA}}_{{90}}\\!\\left(C_{{i,t}}/\\sigma_{{i,t}}\\right)$$
$$F = 1.2\\,(0.6\\,F^{{\\text{{trend}}}} + 0.4\\,F^{{\\text{{carry}}}}),\\qquad w_{{i,t}} = \\frac{{F}}{{10}}\\cdot\\frac{{b_i}}{{\\sigma_{{i,t}}}}$$</div>
<p>每个预测分截在 ±20。仓位变动小于“F = 10 时仓位”的 10% 就不调（缓冲）。成本：每次交易 1 个最小变动价位加 IBKR 每张手续费，换月算两次交易。
整本账每月末按过去 63 天波动调到 10%（$k_m$），下个月用，不看未来。事先定好的对冲规则：</p>
<div class='formula'>$$\\bar c_{{\\text{{down}}}} = \\text{{CTA 账在 R1 亏钱月份的月均收益}},\\quad H_0:\\ \\bar c_{{\\text{{down}}}} \\le 0,\\quad p \\le 0.10\\ \\text{{才写 spec}}$$</div>
{notation_table(notation_rows(d, k_book), delim=("$", "$"), note="例子是 WTI 原油（CL）在 2014-07-31 收盘的真实数字，那是油价崩盘开始的月份；CME 结算价。")}</details>
{tbl(["项", "数字"], [["账开始（每类至少 2 个品种有 256 天历史）", rest['panels']['P1']['book_start']], ["第一个有事前缩放的交易日", rest['panels']['P1']['first_scaled_day']],
     ["预测分在 ±20 上限的比例", f"{100 * rest['panels']['P1']['share_at_cap']:.1f}%"], ["未缩放账的实际波动", f"{rest['panels']['P1']['unscaled_book_vol_pct']:.1f}%"],
     ["缩放后实际波动", f"{rest['panels']['P1']['scaled_book_vol_pct']:.1f}%"], ["每年交易成本（缩放后）", f"{res['costs_and_turnover']['numbers']['cost_pct_a_year']:.2f}%"]],
    "表 1 · 账的基本数字")}

<h2>2. 账的走势</h2>
{c1}
<p>{tbl(["账", "月均", "夏普", "最大回撤"], [[n, pct(v['mean_pct'], 2), f"{v['sharpe']:.2f}", pct(v['maxdd_pct'], 1)] for n, v in
        (("合成（M-106）", p4['P4']['variants']['book']), ("只趋势（M-107）", p4['P4']['variants']['trend']), ("只 carry（M-108）", p4['P4']['variants']['carry']), ("商品子账（M-109）", p4['P4']['variants']['commodity']))],
        "表 3 · 四本账（月度，125 个月）", "carry 单独是亏的（夏普 −0.12，回撤 −43.7%）；合成账的收益几乎全来自趋势。")}</p>
<p>和别的东西的相关（月度）：R1 +0.45、SPY +0.04、IEF +0.32、底仓趋势模块 M-065 +0.50。月度 beta（Newey-West）：SPY 0.14（t 1.4），IEF 0.72（t 4.0）——
这本 CTA 账在这十年主要是一个久期敞口。SPY 最差的 13 个月（SPY 平均 −6.5%），CTA 月均 −0.37%。</p>

<h2>3. 对冲规则的结果</h2>
{tbl(["行", "数字"], rule_rows, "表 4 · 事先定好的规则（2011-08 到 2021-12）", "块长 5 个月、2,000 次、种子 20261216，都是事先定好的。计划窗口是 2011-06 起（127 个月，57 个下跌月）；账 2011-06-30 收盘才建第一笔仓，事前缩放要 21 天，所以从 2011-08 起。多一个下跌月也改不了符号：就算那个月 +5%，均值仍是 −1.11%。")}
{short(tbl(["哪一次", "看了什么", "斜率", "t", "一致程度（IC）", "碰巧的概率", "样本（品种-月）", "账本行"], look_rows, "表 5 · 三次看未来收益的检验",
     "月末打分，看之后 21 个交易日的收益；只看择时，不看平均仓位。一致程度 0 是瞎猜，1 是全对。三个都是负的。"), [0, 1, 3, 4, 5, 6])}
{tbl(["窗口", "开始", "结束", "收益", "最大回撤"], crisis_rows, "表 6 · 四个危机窗口（缩放后的账）", "* 窗口从 2011-07-22 开始，账从 2011-08-01 才有缩放。四个里三个赚钱；2018 年四季度亏 4.6%。")}

<h2>4. 经济链条与十二项检查</h2>
{tbl(["环节", "含义", "结果", "关键数字"], chk_rows, "表 7 · 十二项描述性检查",
     "“谁在动”这一环没成立，多数品种的涨跌没有按月延续：2011–2021 月度方差比只有美债（1.17）和能源（1.05）大于 1，股指 0.75、外汇 0.78、金属 0.80 是均值回归。急反转、高波动时持有收益亏钱，这两种担心的情况没有发生。")}

<h2>5. 商品子账和底仓商品模块并排</h2>
{c2}
{tbl(["2011-08 到 2021-12", "M-109 CTA 商品子账（CME，10%）", "M-063 底仓商品模块（ETF，调到 10%）", "M-063 原样"], side_rows, "表 9 · 商品并排",
     f"两本账月度相关 {rest['commodity_side_by_side']['corr_cta_vs_commod']:+.2f}。交叉检查：先前按另一种算法得到的商品部分和 M-063 相关 {rest['commodity_side_by_side']['crosscheck_g120_sleeve']['corr']:.2f}、"
     f"{100 * rest['commodity_side_by_side']['crosscheck_g120_sleeve']['same_sign_share']:.0f}% 的月份同号（{rest['commodity_side_by_side']['crosscheck_g120_sleeve']['months']} 个月），所以 M-063 就是底仓的商品部分。两个数据源，不合并。")}

<h2>6. 失败复盘</h2>
<p><b>哪里失败：</b>收益这一环。底仓下跌月里，这本账月均 −1.22%（碰巧的可能 1.00，要不超过 0.10）。决定结果的是“谁在动”：这十年只有美债和能源按月延续，三次查看（只看择时）都是负的。</p>
<p><b>为什么（数据里）：</b></p>
{tbl(["类别", "R1 下跌的 56 个月里合计（百分点）"], cls_rows, "表 10 · R1 下跌月里按类别的亏损", f"成本占其中 {fr['cost_r1_down_pct']:.1f} 个百分点。56 个月里 CTA 赚钱的只有 {fr['cta_positive_in_r1_down']} 个。")}
{fold(tbl(["部分", "所有月份，月均", "R1 下跌月合计（百分点）"], split_rows, "表 11 · 平均仓位和择时分开", "账的溢价是平均做多股指和美债，这在 R1 上涨月里赚；CTA 真正被期待的择时，在 R1 下跌月里亏。"), "表 11：平均仓位和择时分开")}
{tbl(["月份", "R1 %", "CTA %", "发生了什么"], case_rows, "表 12 · 底仓最差的 10 个月，逐个看",
     "赚钱的 3 次是避险（做多的美债涨）或已经在走的商品和美元趋势；亏钱的 7 次是 R1 因为“涨久了的市场掉头”而跌，而趋势账正好做多那个市场。10 个月太少，下不了更细的结论；要定，需要 2010 年以前的期货（2000–02、2008），单一数据源从头到尾。")}
{fold(tbl(["范围", "夏普", "R1 下跌月均", "R1 上涨月均", "规则 p", "和 R1 相关"], scope_rows, "表 13 · 范围对比：同样的月份、成本和缩放（不计入试验次数）", "去掉 R1 也拿的类别，相关降了，但下跌月均值没变正。"), "表 13：去掉几类再比")}
{fold(tbl(["速度", "趋势分的 t", "夏普", "R1 下跌月均", "规则 p"], nb_rows, "表 14 · 换快慢（不计入试验次数）", "没有一档达标；负结果不是参数挑的。第一次看收益以外几档的趋势分 t 也是按同一个错的行数算的，没有重算，只看正负号。"), "表 14：换快慢")}
<p><b>要补的逻辑（按先后，都要另写新卡，看过结果后写的）：</b>
① 同一套冻结设计放到 2010 年以前的期货上，单一数据源（pysystemtrade）从头到尾。趋势账出名的回报在 2000–02 和 2008，这段数据里没有；pysystemtrade 有表 16 的问题，只能单独用，不拼接；把握中等。
② 用商品趋势<b>替换</b>底仓的只做多商品部分，而不是在底仓旁边加一本 CTA：底仓下跌月里商品部分亏得最多（−27.3 个百分点，先前），趋势子账在油价崩盘里赚 34%；但整本账要单一数据源，这是底仓设计的问题；把握低到中等。
③ 不提择时上的修补：更快、更慢、更窄都还是负的，修 2013-05 或 2018-02 的规则只是在描述那两个月。</p>

<h2>7. 杠杆和数据质量</h2>
{tbl(["品种", "平时是本金的几倍（中位数）", "最大"], lev_rows, "表 15 · 金额最大的 8 个品种（只作说明）",
     f"整本账合起来，金额的中位数是本金的 {lev['gross_median']:.1f} 倍，最大 {lev['gross_max']:.1f} 倍。超过 10 倍的只有 ZT（最大 12.0 倍）。仓位大小不因这张表改。")}
{tbl(["pysystemtrade / CME", "天数", "相关 滞后 −1 / 0 / +1", "日收益平均绝对差（bp）", "换月 pst / CME / 同一天", "坏价 pst / CME"], dq_rows,
     "表 16 · 第二个数据源（pysystemtrade）对 CME，同样品种同样日期（单独看，不拼接）",
     "方向一致（同日相关 0.70–0.97），但不是同一个价：pysystemtrade 的日行是盘中快照（常在 23:00 UTC），不是结算价；白银错了一天（滞后 −1 相关 0.60、同日 0.32）；原油和谷物 pysystemtrade 每年只持一个合约（12 次换月对 139 或 58 次）。")}

<h2>8. 出处（给研究员看）</h2><details><summary>点开看</summary>
<p class='note'>计划在读数据之前提交，改过两次（商品并排 01:04:07；去掉 ZQ、SR3，主管决定，01:08:17）；三次看未来收益 01:09:16 记在信号账本里，之后才读账的收益。</p>
{tbl(["数字", "种类", "生成时间", "来源"], [
        ["三次看未来收益的检验", "新运行，计数", "2026-12-17 01:09", "记在信号账本里，p7_looks.json"],
        ["十二项检查", "新运行", "2026-12-17", "<code>eda run</code> → eda_results.json"],
        ["对冲规则、面板、商品并排、数据质量、邻域", "新运行，描述", "2026-12-17", "run_rest.py → results/rest.json"],
        ["失败复盘、范围对比", "新运行，沙盒", "2026-12-17", "failure_review.py → results/failure_review.json"],
        ["CME 结算价（41 个品种）", "数据", "湖内，2010-06 至 2021-12", "databento cme、cme_ext、cme_fx（核对过，有几处小问题，不影响结论）"],
        ["R1、M-063、久期模块", "已记录的结果", "G144 / G143", "ladder_daily.csv.gz、streams.csv.gz"],
        ["COT、FRED（VIX、DTB3）", "数据", "湖内，读到 2021-12-31", "cftc_cot、fred（核对过）"],
        ["pysystemtrade", "数据，只做质量对比", "湖内", "pysystemtrade/futures_chain/pst/native（核对过，有几处小问题，不影响结论）"],
    ], "表 17 · 每个数字从哪来")}
"""  # noqa: E501
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>IDEA-102 跟着趋势做期货：数据探索</title>
<style>{css}</style>{plotly_script()}
<script>window.MathJax={{tex:{{inlineMath:[['$','$']]}}}};</script><script async src='https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js'></script>
</head><body>{body}</details>
</body></html>"""
    (HERE / "2026-12-17_IDEA-102_管理期货趋势展期_数据探索.html").write_text(page)
    print(
        "wrote",
        HERE / "2026-12-17_IDEA-102_管理期货趋势展期_数据探索.html",
        len(page) // 1024,
        "KB",
    )


if __name__ == "__main__":
    main()
