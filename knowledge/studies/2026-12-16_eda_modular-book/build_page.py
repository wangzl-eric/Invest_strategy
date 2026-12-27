# 2026-12-16: created by researcher session spare-4 (lead goal G142). Builds the owner page from saved outputs only.
"""2026-12-16_IDEA-096_底仓拆独立模块_数据探索.html: the plan in brief, R0 and the chain checks, and the ladder not yet run, in Chinese. Refits nothing.

    PYTHONPATH=. python <this folder>/build_page.py
"""

from __future__ import annotations

import html
import json
from pathlib import Path

import pandas as pd

from knowledge.shared.book_chart import BookSpec, book_chart, books_table, plotly_script

HERE = Path(__file__).resolve().parent
G141 = HERE.parent / "2026-12-16_eda_signal-decomposition" / "results"


def pct(x, d=1):
    return "—" if x is None else f"{100 * x:+.{d}f}%"


def table(rows, head, label):
    th = "".join(f"<th>{html.escape(h)}</th>" for h in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<p class="cap">{label}</p><div class="tw"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def main() -> None:
    r = json.loads((HERE / "results" / "r0.json").read_text())
    f4 = json.loads((HERE / "results" / "f4_own_date.json").read_text())["own_date"]
    # limit_check.py: arithmetic on the saved series, 2026-12-27
    chk = json.loads((HERE / "results" / "limit_check.json").read_text())
    lim, tr = chk["limit"], chk["trend_step_at_10"]
    d = pd.read_csv(HERE / "results" / "r0_daily.csv.gz", index_col=0, parse_dates=True)
    f = pd.read_csv(G141 / "daily.csv.gz", index_col="date", parse_dates=True)
    bw = pd.read_csv(
        G141 / "book_weights.csv.gz", index_col=[0, 1], parse_dates=["date"]
    )
    ref = {
        "SPY": BookSpec(
            "M-002 SPY 买入持有",
            "SPY 买入持有，不调波动",
            "#8c8c8c",
            dash="dash",
            holds="SPY",
            differs="参照",
        ),
        "6040": BookSpec(
            "M-001 60/40 股债",
            "SPY 60%、IEF 40%，月末再平衡",
            "#555555",
            dash="dot",
            holds="SPY、IEF",
            differs="参照",
        ),
    }
    names = {
        "recorded": (
            "M-010 旧底仓：风险平价＋趋势门控",
            "旧底仓：18 只 ETF，组间等风险，趋势减仓，回撤分级",
        ),
        "candidate": (
            "M-030 候选底仓：股票加重的风险平价",
            "其余按配置器×3.66，股票 1/σ，趋势减仓，限额在分数之后，VIX 深度倒挂线，回撤分级",
        ),
    }
    figs, specs_all = [], {}
    for i, b in enumerate(("recorded", "candidate")):
        specs = {
            b: BookSpec(
                f"{'M-010' if b == 'recorded' else 'M-030'} {names[b][0]}",
                names[b][1],
                "#000000" if b == "recorded" else "#d62728",
                main=True,
                holds="18 只 ETF",
                differs="主账",
            ),
            "R0": BookSpec(
                ("M-050 模块重建的旧底仓（R0）" if b == "recorded" else "M-051 模块重建的候选底仓（R0）"),
                "五个溢价族×账本自己的仓位，加趋势、限额、压力切换、回撤规则；不拟合任何权重",
                "#1f77b4",
                dash="dot",
                holds="同账本的 18 只 ETF",
                differs="重建，不是账本",
            ),
            "A1": BookSpec(
                "M-055 溢价族按平均趋势分持有（不择时）",
                "同 R0 的仓位，但每只 ETF 一直按训练期平均趋势分持有",
                "#2ca02c",
                dash="dash",
                holds="同上",
                differs="去掉趋势择时、限额和规则",
            ),
            **ref,
        }
        for s in specs.values():
            s.excess = True  # returns above cash already
        rets = pd.DataFrame(
            {
                b: d[b],
                "R0": d[f"{b}|R0"],
                "A1": d[f"{b}|A1"],
                "SPY": f["SPY"],
                "6040": f["60/40"],
            }
        )
        figs.append(
            book_chart(
                rets,
                specs,
                holdings=bw.loc[b] * 100.0,
                holdings_book=b,
                element_id=f"bc{i + 1}",
                fig_label=f"图 {i + 1}",
                table_label=f"图 {i + 1} 附表",
                include_style=i == 0,
                caption=f"{names[b][0]}、它的模块重建 R0 和“不择时”的对照：超过现金的收益，每日；下方是账本的月末目标持仓（% 资本），次日开盘成交",
            )
        )
        specs_all.update({k: v for k, v in specs.items() if k not in specs_all})
    specs_all["R0"].holds = "同各自账本"
    specs_all["R0"].differs = "重建，不是账本；图 2 里是候选底仓的重建，M-051"
    rr, rc = r["recorded"], r["candidate"]
    ev = [
        [
            "每天涨跌像的程度（R²，1 是完全一样）",
            f"<b>{rr['r0']['r2']:.3f}</b>",
            f"<b>{rc['r0']['r2']:.3f}</b>",
            "≥ 0.95",
        ],
        ["相关系数", f"{rr['r0']['corr']:.3f}", f"{rc['r0']['corr']:.3f}", ""],
        ["每年差多少", pct(rr["r0"]["te"], 2), pct(rc["r0"]["te"], 2).lstrip("+"), ""],
        [
            "平均每年的差",
            pct(rr["r0"]["resid_mean"], 2),
            pct(rc["r0"]["resid_mean"], 2),
            "",
        ],
        [
            "平均的差占账本收益",
            f"{100 * abs(rr['r0']['resid_share']):.0f}%",
            f"{100 * abs(rc['r0']['resid_share']):.0f}%",
            "≤ 25%",
        ],
        [
            "对照：账本自己的仓位用同一套程序再算",
            f"{rr['reference']['r2']:.3f}",
            f"{rc['reference']['r2']:.3f}",
            "",
        ],
        [
            "对照：用九块的收益做回归，像的程度",
            f"{r['chain']['P2']['recorded']['r2']:.3f}",
            f"{r['chain']['P2']['candidate']['r2']:.3f}",
            "",
        ],
        [
            "达标了吗",
            "<b>达标</b>" if rr["pass"] else "不达标",
            "<b>达标</b>" if rc["pass"] else "不达标",
            "",
        ],
    ]
    step_cn = {
        "A1": "A1 五块，按平均仓位拿着",
        "A2": "A2 ＋趋势择时（分数高于/低于平均的部分）",
        "A3": "A3 ＋限额（底仓：分数前单只 25%；候选：分数后单只 25%、总仓位 1.5 倍）",
        "A4": "A4 ＋压力切换（VIX 深度倒挂，信用换国债）",
        "A5": "A5 ＋回撤规则 ＝ R0",
    }
    attr = []
    for key, cn in step_cn.items():
        cells = [cn]
        for b in ("recorded", "candidate"):
            a = r[b]["attribution"]
            k = next((x for x in a if x.startswith(key)), None)
            s2 = r[b]["steps_r2"].get(k) if k else None
            cells += [
                pct(a[k]["mean"], 2) if k else "（无此环节）",
                f"{s2:.2f}" if s2 is not None else "—",
            ]
        attr.append(cells)
    attr.append(
        [
            "残差（账本 − R0）",
            pct(rr["attribution"]["residual (book - R0)"]["mean"], 2),
            "",
            pct(rc["attribution"]["residual (book - R0)"]["mean"], 2),
            "",
        ]
    )
    attr.append(
        ["账本每年超额", pct(rr["r0"]["book_mean"], 2), "", pct(rc["r0"]["book_mean"], 2), ""]
    )
    c = r["chain"]
    chain_rows = [
        [
            "C1 谁承担风险",
            "2008-09 到 11 月：股票、信用、商品亏，国债赚",
            f"股票 {pct(c['C1']['EQ'])}，信用 {pct(c['C1']['CREDIT'])}，商品 {pct(c['C1']['COMMOD'])}，国债 {pct(c['C1']['TERM'])}；TIP {pct(c['C1']['TIPS'])}",
            "成立（通胀保值国债在 2008 年也亏）",
        ],
        [
            "C2 压力",
            "股市回撤日：股票、信用更差，国债更好",
            f"每年：股票 {pct(c['C2']['EQ']['on'])} 对 {pct(c['C2']['EQ']['off'])}；国债 {pct(c['C2']['TERM']['on'])} 对 {pct(c['C2']['TERM']['off'])}",
            "成立",
        ],
        [
            "C3 痕迹",
            "回撤月末趋势分更低",
            f"{c['C3']['score_drawdown']:.2f} 对 {c['C3']['score_other']:.2f}",
            "成立",
        ],
        [
            "C4 收益",
            "训练期溢价被支付",
            f"六个溢价平均（各占六分之一）每年 {pct(c['C4']['bundle']['excess'])}（t {c['C4']['bundle']['t']:.1f}）；六个里五个为正，商品 {pct(c['C4']['COMMOD']['excess'])}",
            "成立",
        ],
        [
            "F1 股债同跌",
            "股债正相关时溢价之间相关更高、六个平均的夏普更低",
            f"平均相关 {c['F1']['corr_on']:.2f} 对 {c['F1']['corr_off']:.2f}；夏普 {c['F1']['bundle_sharpe_on']:.2f} 对 {c['F1']['bundle_sharpe_off']:.2f}",
            "发生了",
        ],
        [
            "F2 利率全面上升",
            "利率上升期国债和 TIP 一起亏",
            f"每年：国债 {pct(c['F2']['TERM']['on'])}，TIP {pct(c['F2']['TIPS']['on'])}，都高于其他日子",
            "<b>没有发生</b>：标出来的是“已经涨完”的 63 天，之后债券反弹；2006 到 2021 年看不到这种失败",
        ],
        [
            "F3 熊市后急涨",
            "趋势模块在反弹日亏",
            f"每年 {pct(c['F3']['on'])}（t {c['F3']['t_on']:.1f}），其他日子 {pct(c['F3']['off'])}",
            "发生了",
        ],
        [
            "F4 快速崩盘",
            "波动突升日趋势模块没有保护",
            f"突升当天，折成每年 {pct(f4['spike_mean'])}（t {f4['spike_t']:.1f}）",
            f"没有发生：当天趋势模块帮了忙。2026-12-23 更正：原先写 {pct(c['F4']['spike_mean'])}（t {c['F4']['spike_t']:.1f}）、“支持”，是把 VIX 晚读了一天",
        ],
        [
            "F5 危机太少",
            "训练期独立压力段只有几个",
            f"{c['F5']['spells']} 段（{'、'.join(x[:7] for x in c['F5']['starts'])}）",
            "如预期（≤ 10）",
        ],
    ]
    ladder = [
        [
            "R0",
            "原样拼回去：账本自己的规则",
            "0",
            "否（检查，不是试验）",
            f"<b>已运行，达标</b>（R² {rr['r0']['r2']:.3f} / {rc['r0']['r2']:.3f}）",
        ],
        ["R1", "每块按波动倒数分钱", "5 个波动率（窗口 252 固定）", "否", "未运行"],
        ["R2（默认）", "按族等风险贡献，用收缩后的协方差；久期族内两个等风险", "5 个波动率＋10 个相关", "否", "未运行"],
        ["R3", "R2 按收缩后的夏普倾斜（收缩 90% 到等权）", "5 个夏普", "否", "未运行"],
        ["R4", "R2 ＋ 账本波动目标 ＋ 连续回撤底线（α = 0.90）", "1 个窗口", "是（要做安慰剂）", "未运行"],
        ["R5", "R2 ＋ 按状态择时每个族", "每族 2-3 个：10 到 15", "是（要做安慰剂）", "未运行"],
    ]
    prov = [
        ["R0、A1-A5、管道对照（r0.py）", "新跑，训练期，沙盒，不是试验", "2026-12-16", "2021-12-31"],
        [
            "链条和失败条件 C1-C4、F1-F5、P2（r0.py）",
            "重读 G141 保存的十个信号日收益＋regimes.py 状态",
            "2026-12-16",
            "2021-12-31",
        ],
        ["已记录底仓的日收益", "重读保存的日收益（G134 基准）", "2026-12-14", "2021-12-31"],
        ["候选的日收益", "重读保存的日收益（G137 candidate.csv.gz）", "2026-12-15", "2021-12-31"],
        ["阶梯 R1-R5", "这一页只写了设计；当天在另一页跑了", "2026-12-16", "—"],
        [
            "1.5 倍上限下的波动、同样 10% 波动下有没有择时（limit_check.py）",
            "用保存的每日收益和月末仓位算，不是回测",
            "2026-12-27",
            "2021-12-31",
        ],
    ]
    body = f"""
<h1>底仓能不能拆成几块积木再原样拼回去？能（IDEA-096）</h1>
<!-- 主管的读法 goes here (lead) -->
<p><b>2026-12-27 你定的两件事：</b>第一，整个底仓按 10% 波动来做，和别的组合比，也都放在 10% 波动上比（你的原话：“整个底仓，反正波动我是想控制在10%”）。我们的理解是，趋势打分减仓以后，再把仓位放大回去；现在减完只剩约 2.5%，所以要放大约 4 倍。第二，借钱买的国债不单独设上限，整本账最多 1.5 倍这条不变（你的原话：“不设上限”）。下一版底仓照这两条设计，旧底仓的记录不改。</p>
<p><b>两条一起用，还到不了 10%。</b>旧底仓减仓以后平均只拿本金的 {100 * lim['held_mean']:.0f}%，乘 4 就是约 {lim['wanted_mean']:.0f} 倍，{100 * lim['months_over_limit']:.0f}% 的月份会超过 1.5 倍。超过就放不满，波动只到约 {100 * lim['vol_with_limit']:.0f}%。这是拿存下的每日收益算的，没有另扣多借钱、多换仓的成本。这时怎么办，设计下一版时再定。</p>
<div class="warn">这是用过去行情算的，不是持仓。2026-12-16 做的，数据到 2021 年底。拼好之后换分钱办法的结果，见同一张卡的回测页。</div>
<p class="note">假设：扣成本，IBKR Tiered（按10万美元）＋每边 5bp 滑点；月末收盘决定、次日开盘成交；目标权重持有到下个月末；杠杆按现金＋1.5% 付利息。收益都是超过现金的部分。</p>
<h2>1. 结论</h2>
<p><b>拼得回去，两本账都达标。</b>把底仓拆成股票、国债、信用、商品、黄金几块，再按原来的仓位和规则拼起来，没有为了拼得像去调任何权重。每天的涨跌和原来几乎一样：像的程度（R²，1 是完全一样）现在的底仓 <b>{rr['r0']['r2']:.3f}</b>，候选 <b>{rc['r0']['r2']:.3f}</b>（线是 0.95，计划里先写好）。和原来差多少：每年 {100 * rr['r0']['te']:.2f}% 和 {100 * rc['r0']['te']:.2f}%。</p>
<p><b>收益从哪来</b>：现在的底仓每年 {pct(rr['r0']['book_mean'], 2)} 里，五块（一直按平均仓位拿着）{pct(rr['attribution']['A1 families at their average trend score']['mean'], 2)}，趋势择时 {pct(rr['attribution']['A2 + TREND timing']['mean'], 2)}，回撤规则 0（训练期从没触发）。候选 {pct(rc['r0']['book_mean'], 2)} 里，五块 {pct(rc['attribution']['A1 families at their average trend score']['mean'], 2)}，限额 {pct(rc['attribution']['A3 + 25% per ETF and 1.5x gross after the score']['mean'], 2)}，压力切换 {pct(rc['attribution']['A4 + STRESS (deep VIX line)']['mean'], 2)}，回撤规则 {pct(rc['attribution']['A5 + DD tiers = R0']['mean'], 2)}。</p>
<p><b>趋势择时几乎不改变平均收益，却让每天的走势很不一样</b>（每天的波动里它占四到五成多，平均持仓占得更多）：一直按平均趋势分持有（不择时）的版本，像的程度只有 {rr['steps_r2']['A1 families at their average trend score']:.2f} 和 {rc['steps_r2']['A1 families at their average trend score']:.2f}，加上择时就到 {rr['steps_r2']['A2 + TREND timing']:.2f}（底仓）。回撤上，不择时、也没加仓位上限和别的规则的版本，最深回撤底仓 −10.3%（账本 −7.3%），候选 −34.7%（账本 −13.3%；只加上趋势打分是 −25.6%，再减到 −13.3% 还靠仓位上限和恐慌时换国债），平均收益却差不多（图 1、图 2 下面的表）。都调到 10% 波动再比，底仓最深跌 {100 * -tr['book']['max_dd']:.0f}%，不择时的版本跌 {100 * -tr['without_timing']['max_dd']:.0f}%，夏普几乎一样（{tr['book']['sharpe']:.2f} 对 {tr['without_timing']['sharpe']:.2f}）。所以趋势规则的用处是改变走势、少跌一点，不是多赚；它要单独算一块。</p>
<p><b>赚钱的道理在这段时间成立。事先担心的情况里，有两种没有看到</b>（表 4）：一是利率全面上升时国债会亏；二是急跌时趋势规则来不及保护，波动突然升高的那些天它反而帮了忙（这一条 12 月 23 日更正过）。没有看到，不等于以后不会发生。如果按这段时间谁赚得多就多给谁钱（第 3 级，R3），就是在押利率一直往下。</p>
<h2>2. 计划（读数据之前写好）</h2>
<ul>
<li><b>有哪几块</b>：股票；国债（普通国债和通胀保值国债，两者相关 0.70，合成一块，不把它减去普通国债的部分，因为那样就变成买一个卖一个了）；信用；商品；黄金白银。趋势、压力切换、回撤规则是叠加在上面的规则；按波动调仓的规则没有用。</li>
<li><b>先原样拼回去（R0）</b>：每本账用自己的规则（现在的底仓：分数前单只 25% 上限；候选：分数后的单只 25%、总仓位 1.5 倍和 VIX 线），达标的要求：像的程度至少 0.95，平均每年的差不超过账本收益的 25%。不达标也只找原因，不去调规则。</li>
<li><b>再换分钱的办法，一级比一级复杂（R1 到 R5，表 5）</b>：2010 到 2021 年每年一个测试年；夏普比低一级高出误差的 2 倍以上，而且回撤和卡玛不更差，才往上走。</li>
</ul>
<h2>3. 拼回去的结果</h2>
{table(ev, ["", "现在的底仓", "另一本候选底仓", "线"], "表 1　拼回去的和原来的比")}
<p class="note">差在哪：现在的底仓一部分是“管道”（账本自己的目标仓位过这个引擎就有 0.29% 跟踪误差：现金放在 BIL 基金而不是按现金利率、成交细节），一部分是“模块写法”（每组写成波动倒数单位×组仓位，而不是账本组内带上限的分配）。候选那本，算法本身是精确的，差别全在写法，我读作组内分配的差别经由限额和警报放大，没有单独验证。</p>
{figs[0]}
{figs[1]}
<p><b>同样波动下：</b>原样看标普涨得最多，那是因为它波动大。调到同样 10% 波动后，图 1、图 2 里都是 60/40 最好（1 元变 3.01 元，标普 2.25 元）；底仓是 2.32 元，候选是 2.54 元，都比不上 60/40。</p>
{books_table(specs_all, "表 2　图里每条线是什么")}
{table(attr, ["环节（依次加上）", "底仓：每年贡献", "底仓：加到这步有多像", "候选：每年贡献", "候选：加到这步有多像"], "表 3　每加一块多出来的收益（按固定顺序加）")}
<h2>4. 经济链条和失败条件（只描述当时，不是预测）</h2>
{table(chain_rows, ["哪一条", "应该看到", "看到了什么", "结论"], "表 4　道理的每一环和担心的情况")}
<p class="note">另外看到、没有检验：趋势模块在没有波动突升的慢速回撤日均值为负（每年 {pct(f4['slow_drawdown_mean'])}，t {f4['slow_t']:.1f}），和教科书相反，可能是长回撤里的反弹日。</p>
<h2>5. 分钱的办法，一级比一级复杂</h2>
{table(ladder, ["哪一级", "规则", "要从数据里估的数", "随时间变吗", "写这页时"], "表 5　从 R0 到 R5 怎么分钱")}
<p>后来：五级都跑了，结果见同一张卡的回测页。</p>
<h2>6. 出处（给研究员看）</h2>
<details><summary>点开看</summary>
{table(prov, ["数字从哪来", "种类", "做于", "数据到"], "表 6　每个数字从哪来")}
<p class="note">代码：r0.py（R0、归因、链条和失败条件）、build_page.py（本页，只读保存的结果）。每次运行都记在 sandbox_log.jsonl，包括一次因代码错误（组间相加时列不重合，仓位全成了 0）作废的运行。</p></details>
"""
    page = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>IDEA-096 底仓拆成几块积木再拼回去</title>
{plotly_script()}
<style>
body{{font-family:"PingFang SC","Microsoft YaHei",sans-serif;max-width:1180px;margin:0 auto;padding:14px;color:#222;line-height:1.6}}
h1{{font-size:22px;margin:8px 0}}h2{{font-size:18px;border-bottom:2px solid #ddd;padding-bottom:4px;margin-top:30px}}
table{{border-collapse:collapse;font-size:12.5px;margin:6px 0}}td,th{{border:1px solid #ddd;padding:4px 6px;vertical-align:top}}
th{{background:#f4f4f4}}.tw{{overflow-x:auto}}.cap{{font-weight:bold;margin-top:16px}}.note{{font-size:12px;color:#666}}
.warn{{background:#fff6e5;border:1px solid #f0c36d;padding:8px 12px;border-radius:6px}}
</style></head><body>{body}</body></html>"""
    (HERE / "2026-12-16_IDEA-096_底仓拆独立模块_数据探索.html").write_text(page, encoding="utf-8")
    print(
        "2026-12-16_IDEA-096_底仓拆独立模块_数据探索.html", round(len(page.encode()) / 1024), "KB"
    )


if __name__ == "__main__":
    main()
