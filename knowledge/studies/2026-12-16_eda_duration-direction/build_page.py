"""IDEA-101 page in Chinese (G156): 2026-12-16_IDEA-101_久期方向可多可空_数据探索.html from the saved results (no new statistic).

Run: ``PYTHONPATH=. python knowledge/studies/2026-12-16_eda_duration-direction/build_page.py``.
Reads results/rest.json, results/book.json, results/book_daily.csv.gz and eda_results.json.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from knowledge.shared.book_chart import BookSpec, book_chart, plotly_script

HERE = Path(__file__).resolve().parent
R = HERE / "results"
PERIOD_CN = {
    "R-1": "R-1 2009",
    "R-2": "R-2 2013 缩减恐慌",
    "R-3": "R-3 2016 下半年",
    "R-4": "R-4 2017-09 至 2018-10",
}


NOTATION_HEAD = ["符号", "读法", "意思（白话）", "单位", "例子（真实数据）"]


def notation(rows) -> str:
    """符号说明 table right under a formula (owner, 2026-12-16): one row per symbol, examples from saved values."""
    h = "".join(f"<th>{x}</th>" for x in NOTATION_HEAD)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<section class='notation'><h3>符号说明</h3><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></section>"


# Examples: saved scores (results/scores_monthly.csv) and IEF's monthly excess returns recomputed from the same lake data.
NOTATION_D = [
    ["$D_m$", "D 下标 m", "方向：第 m 个月月末定下、下个月照着做的债券仓位比例。三个分的平均；A 只用大于 0 的部分（否则空仓），B 小于 0 时做空", "比例，−1 到 +1",
     "2013-06：(−1 + 0 + 0) ÷ 3 = −1/3；2019-08：(+1 + 1 + 0) ÷ 3 = +2/3"],
    ["$m$", "下标 m", "第 m 个月的月末（最后一个交易日），分数在这天收盘后算好", "月", "2013-06 指 2013-06-28；2019-08 指 2019-08-30"],
    ["$S^{\\text{tr}}_m$", "S 上标 tr", "趋势分（tr = trend 趋势）：12 个月和 1 个月的涨跌各投半票", "−1、0、+1", "2013-06：−1（两票都跌）；2019-08：+1（两票都涨）"],
    ["$S^{\\text{pp}}_m$", "S 上标 pp", "政策路径分（pp = policy path 政策路径）：$g_m$ 高于 0.50 记 −1（市场在等加息），低于 −0.25 记 +1（在等降息），其余记 0", "−1、0、+1",
     "2013-06：0（$g$ = 0.27）；2019-08：+1（$g$ = −0.59）"],
    ["$g_m$", "g 下标 m", "2 年期国债收益率减联邦基金利率，月末值", "百分点", "2013-06：0.27；2019-08：−0.59"],
    ["$S^{\\text{inf}}_m$", "S 上标 inf", "通胀分（inf = inflation 通胀）：CPI 同比高于 4% 且比 6 个月前高记 −1，否则 0", "−1、0", "2013-06：0（CPI 同比 1.4%）；2019-08：0（1.8%）"],
    ["$R_{m-11:m}$", "R 下标 m−11 到 m", "IEF 过去 12 个月（第 m−11 个月到第 m 个月）的超额收益，按月复利；超额 = 减去国库券收益", "%", "2013-06：−3.6%；2019-08：+11.3%"],
    ["$R_m$", "R 下标 m", "IEF 第 m 个月当月的超额收益", "%", "2013-06：−2.6%；2019-08：+3.8%"],
    ["$\\operatorname{sign}(\\cdot)$", "取正负号", "正数记 +1，负数记 −1，零记 0", "—", "sign(−3.6%) = −1；sign(+11.3%) = +1"],
    ["$\\tfrac12$、$\\tfrac13$", "二分之一、三分之一", "每一票的权重：趋势分里两票各占一半，方向里三个分各占三分之一", "—", "2013-06 趋势分：½ × (−1) + ½ × (−1) = −1"],
]  # fmt: skip


def pc(x, k=1):
    return "—" if x is None else f"{x * 100:+.{k}f}%"


def nm(x, k=2):
    return "—" if x is None else f"{x:+.{k}f}"


def tbl(head, rows, label, note=""):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    n = f"<p class='note'>{note}</p>" if note else ""
    return f"<p class='cap'>{label}</p><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>{n}"


def main() -> None:
    rest = json.loads((R / "rest.json").read_text())
    bk = json.loads((R / "book.json").read_text())
    d = pd.read_csv(R / "book_daily.csv.gz", index_col=0, parse_dates=True)
    looks, pp = rest["looks"], rest["per_period"]
    s, vm, pr = bk["stats"], bk["stats_vol_matched"], bk["paired"]
    names = {
        "R1": "R1（M-070）",
        "A": "A 做多/空仓（M-098）",
        "B": "B 做多/做空（M-099）",
        "B stress": "B，费率 +0.50%",
    }

    look_rows = [
        [k, {"P7-1": "趋势分（12 个月 + 1 个月符号）", "P7-2": "政策路径（2 年减联邦基金利率）", "P7-3": "通胀（CPI 同比 > 4% 且上升）"}[k],
         nm(v["ic_mean"], 3), nm(v["t"]), f"{v['p_value']:.2f}", f"{v['bh_adjusted_p']:.2f}", v["n"], v["ledger_id"]]
        for k, v in looks.items()
    ]  # fmt: skip
    pp_rows = []
    for c, lab in (
        ("always", "一直做多"),
        ("tr", "趋势"),
        ("pp", "政策路径"),
        ("inf", "通胀"),
        ("D", "综合 D"),
    ):
        if c == "always":
            r = pp["tr"]
            row = (
                [lab]
                + [pc(r[p]["always_long"]) for p in PERIOD_CN]
                + [
                    pc(r["outside (annual)"]["always_long"]),
                    nm(pp["always_long"]["sharpe"]),
                ]
            )
        else:
            r = pp[c]
            row = (
                [lab]
                + [pc(r[p]["score"]) for p in PERIOD_CN]
                + [pc(r["outside (annual)"]["score"]), nm(r["whole"]["sharpe"])]
            )
        pp_rows.append(row)
    stat_rows = [
        [names[k], f"<b>{nm(x['sharpe'])}</b>", nm(x["t"]), pc(x["annual"], 2), pc(x["vol"], 2), pc(x["max_dd"], 2), nm(x["calmar"]),
         pc(x["worst_month"], 2), nm(x["skew_monthly"]), pc(x["worst_1pct_days"], 2),
         "—" if k == "R1" else f"{pr[k]['d_sharpe']:+.2f}（SE {pr[k]['se']:.3f}）", "—" if k == "R1" else f"{vm[k]['max_dd'] * 100:+.2f}% / {vm[k]['calmar']:.2f}"]
        for k, x in s.items()
    ]  # fmt: skip
    rise = bk["rising"]
    rise_rows = [
        [names[k]] + [pc(rise[p][k], 2) for p in PERIOD_CN]
        for k in ("R1", "A", "B", "B stress")
    ]
    g = bk["guard"]
    bull = bk["bull"]
    bull_rows = [
        [names[k]] + [pc(bull[p][k], 1) for p in bull] for k in ("R1", "A", "B")
    ]
    lose = bk["dur_losing_months"]
    nb = bk["neighbourhood"]
    lk = bk["luck"]
    nb_rows = [
        [f"{L} 个月" + ("（计划值）" if L == 12 else ""), nm(nb[f"A{L}"]["sharpe"]), pc(nb[f"A{L}"]["max_dd"], 1), nm(lk["real_gain"][f"A{L}"]),
         nm(nb[f"B{L}"]["sharpe"]), pc(nb[f"B{L}"]["max_dd"], 1), nm(lk["real_gain"][f"B{L}"])]
        for L in (6, 9, 12, 15, 18)
    ]  # fmt: skip

    specs = {
        "R1": BookSpec(
            "M-070 R1 底仓（久期模块带趋势闸门）",
            "五个模块按波动倒数配，久期模块由原来的趋势闸门决定做多或空仓",
            "#7f7f7f",
            dash="dash",
        ),
        "A": BookSpec(
            "M-098 R1 + 久期方向 A（做多/空仓）",
            "久期模块的闸门换成 IDEA-101 综合分：D > 0 持有，否则清零",
            "#1f77b4",
        ),
        "B": BookSpec(
            "M-099 R1 + 久期方向 B（做多/做空）",
            "同 A，D < 0 时用合成 -1 倍 IEF、TLT 基金做空",
            "#d62728",
            main=True,
        ),
    }
    c1 = book_chart(
        d[["R1", "A", "B"]].dropna(),
        specs,
        presets=[
            ("全程", "2010-01-04"),
            ("2013 起", "2013-01-02"),
            ("2016 起", "2016-01-04"),
        ],
        element_id="c1",
        fig_label="图 1",
        table_label="表 4",
        caption="2010-01 至 2021-12（训练期，DX136），日度超额收益（相对现金），已扣基准的交易成本，含回撤档位和 VIX 警报。三条曲线的事前杠杆相同，A、B 没有重新加杠杆。",
    )
    css = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1080px;margin:24px auto;padding:0 16px;color:#222;line-height:1.6}
h1{font-size:24px}h2{font-size:19px;margin-top:32px;border-bottom:1px solid #ddd}table{border-collapse:collapse;font-size:13px;margin:6px 0 4px}
td,th{border:1px solid #ddd;padding:4px 8px;text-align:left}th{background:#f4f4f4}.cap{font-weight:600;margin:14px 0 2px}.note{font-size:12px;color:#666}
.verdict{background:#fff4f0;border-left:4px solid #d62728;padding:10px 14px}.formula{background:#f8f8f8;padding:8px 12px}
.notation h3{font-size:14px;margin:8px 0 2px}.notation table{font-size:12.5px}"""
    t_nb = tbl(
        ["趋势回看", "A 夏普", "A 回撤", "A 夏普增益（快速法）", "B 夏普", "B 回撤", "B 夏普增益（快速法）"],
        nb_rows,
        f"表 8 · 趋势分的长回看换成 6–18 个月（R1 夏普 {s['R1']['sharpe']:.2f}，回撤 {s['R1']['max_dd'] * 100:.1f}%）",
        f"运气线：方向换成随机序列（三态，翻转频率和每个回看一样），抽 {lk['draws']} 次，记五个回看里最好的夏普增益。95% 分位 A {lk['line']['A']['q95']:+.2f}、B {lk['line']['B']['q95']:+.2f}，中位数 {lk['line']['A']['q50']:+.2f}、{lk['line']['B']['q50']:+.2f}。"
        "真实的增益全都低于中位数：没有平台，也没有尖峰，什么都没有。",
    )
    t_src = tbl(
        ["数字", "种类", "生成时间", "来源"],
        [
            [
                "十一项检查",
                "新运行",
                "2026-12-16 21:36",
                "<code>eda run</code> → eda_results.json",
            ],
            [
                "P7-1、P7-2、P7-3",
                "新运行，计数查看",
                "2026-12-16 21:37",
                "signal ledger 第 62–64 行，p7_looks.json",
            ],
            [
                "上行期拆分、面板、2008 年前描述",
                "新运行，描述",
                "2026-12-16 21:37",
                "run_rest.py → results/rest.json",
            ],
            [
                "R1、A、B、压力、邻域、运气线",
                "新运行，沙盒，不计数",
                "2026-12-16 21:39–21:40",
                "book.py → results/book.json；R1 和 G144 保存的结果在 8 位小数上完全一致",
            ],
            [
                "ETF 日线（IEF、TLT、SHY、TIP、SPY 及底仓各 ETF）",
                "数据",
                "湖内，到 2021-12-31",
                "yfinance 总收益（已签收）；合成 −1 倍基金由同一序列构造（DX146）",
            ],
            [
                "FRED DGS2、DGS10、DTB3、DFF、CPIAUCSL",
                "数据",
                "湖内，点时",
                "fred/macro/global/native（已签收）",
            ],
            [
                "ZN 期货",
                "数据",
                "湖内，2010-06 起",
                "databento CME（已签收 WARN），只用于 instruments_agree",
            ],
        ],
        "表 9 · 每个数字从哪来",
    )
    body = f"""
<h1>IDEA-101 久期方向（做多还是做空）：EDA 和底仓叠加测试（G156）</h1>
<p class='note'>2026-12-16 · 研究员会话 base-book-components · 目标 G156 · 数据只读到 2021-12-31（训练期，DX136）·
计划 <code>eda_plan.md</code> 13:34 提交，叠加测试的修订（§8）21:34:51 提交并推送（e921648f），第一次读数据是 21:36:31 · 三次计数查看在 21:37:12（signal ledger 第 62–64 行）·
叠加测试、邻域和运气线是沙盒运行，不计数 · 本页数字都是 2026-12-16 的新运行。</p>

<div class='verdict'><b>结论：建议关闭这张卡。这个方向分既不会挑多空，放进底仓还让底仓变差。</b><br>
① <b>三次计数查看的 IC 全是负的</b>：趋势 {looks['P7-1']['ic_mean']:+.3f}，政策路径 {looks['P7-2']['ic_mean']:+.3f}，通胀 {looks['P7-3']['ic_mean']:+.3f}。2008–2021 年 IEF 的月度超额收益按 12 个月没有趋势（方差比 0.95）。<br>
② <b>放进 R1：</b>把久期模块的趋势闸门换成这个方向分后，A（只做多或空仓）夏普 {s['A']['sharpe']:.2f}，B（可以做空）{s['B']['sharpe']:.2f}，都不如 R1 的 {s['R1']['sharpe']:.2f}。
差距分别是 {pr['A']['d_sharpe'] / pr['A']['se']:.1f} 和 {pr['B']['d_sharpe'] / pr['B']['se']:.1f} 个标准误。最大回撤从 {s['R1']['max_dd'] * 100:.1f}% 加深到 {s['A']['max_dd'] * 100:.1f}% 和 {s['B']['max_dd'] * 100:.1f}%。
波动几乎一样，所以差距不是杠杆造成的。<br>
③ <b>不是参数没选对：</b>趋势回看从 6 个月到 18 个月，A 的夏普都在 0.39–0.41，B 都在 0.30–0.33，全部低于 R1。
用随机方向（翻转频率相同）替换，五选一最好的夏普增益，中位数是 {lk['line']['A']['q50']:+.2f}（A）和 {lk['line']['B']['q50']:+.2f}（B）；真实的增益是 −0.09 到 −0.18，比随机还差。<br>
④ <b>加息段也没守住：</b>A、B 在四段利率上行期里只有两段比 R1 好（守门规则要求至少三段）。原因是 R1 的久期本来就有趋势闸门，而且只占五个模块之一，上行期里 R1 只亏 1–2%。代价出在债券牛市段：2014-01 至 2016-07，R1 赚 {bull['2014-01..2016-07']['R1'] * 100:+.1f}%，B 亏 {bull['2014-01..2016-07']['B'] * 100:.1f}%。<br>
<b>对主人问题的回答：</b>这个窗口里，R1 原来的趋势闸门（只做多或空仓）就是比这个“多空都做”的方向分更好的那一层。做空久期还丢掉了危机时的对冲：股票最差的 17 个月里，一直做多 IEF 平均每月赚 2.8%。</div>

<h2>1. 方向分怎么算（计划 §0，数据之前定好）</h2>
<div class='formula'>$$D_m=\\tfrac13\\left(S^{{\\text{{tr}}}}_m+S^{{\\text{{pp}}}}_m+S^{{\\text{{inf}}}}_m\\right),\\qquad S^{{\\text{{tr}}}}_m=\\tfrac12\\operatorname{{sign}}(R_{{m-11:m}})+\\tfrac12\\operatorname{{sign}}(R_m)$$</div>
{notation(NOTATION_D)}
<p><b>政策路径：</b>2 年期减联邦基金利率高于 0.50 记 −1（市场定价了大约两次加息），低于 −0.25 记 +1，其余记 0。<b>通胀：</b>CPI 同比高于 4% 且比 6 个月前高，记 −1。
<b>直觉：</b>三个分各投一票，票数加起来定方向。但趋势分一半时间是 0（12 个月和 1 个月的方向不一致），政策分在零利率年代常常是 −1：2009 年 2 年期比联邦基金利率高 0.5–1.0 个百分点，而债券在涨。</p>
<p><b>叠加在 R1 上（计划 §8）：</b>月末时，R1 久期模块四只 ETF（SHY、IEF、TLT、TIP）的趋势闸门换成方向：A 是 D &gt; 0 就照 R1 的权重持有，否则清零；B 在 D &lt; 0 时把 IEF、TLT 的仓位换成同一数据源合成的 −1 倍基金（费率 0.95%，另跑一次 +0.50%），SHY、TIP 清零。
其他模块、杠杆、成本、回撤档位都不变。<b>为什么要换掉闸门而不是乘上去：</b>闸门在 0 到 1 之间，乘上去永远做不了空；而且闸门本身就是趋势，再乘一次趋势等于算两遍。</p>

<h2>2. 三次计数查看（P7，2008-01 至 2021-12，IEF 10% 波动）</h2>
{tbl(["查看", "分数", "IC", "NW t", "p", "BH 调整 p", "月数", "ledger 行"], look_rows, "表 1 · 下个月收益对月末分数", "检验力：一只债券 168 个月，真 IC 0.05 时期望 t 只有 0.65。但这里三个 IC 的符号都是反的，不是检验力不够的问题。")}
{tbl(["分数", "R-1 2009", "R-2 2013", "R-3 2016 下半年", "R-4 2017-18", "上行期以外（年化）", "全程夏普"], pp_rows, "表 2 · 单独做 IEF（10% 波动）：四段上行期和其余时间", "每个分在上行期里都比一直做多亏得少，因为那时它们空仓或做空。但上行期一共只有 40 个月，其余 128 个月一直做多每年赚 12.8%，这些分大多没拿到。“在上行期里赢”这条守门规则分不出好的方向和单纯空仓，所以最后由 IC 和底仓测试来判断。")}

<h2>3. 放进 R1：收益曲线</h2>
{c1}
{tbl(["底仓", "夏普", "t", "年化", "波动", "最大回撤", "Calmar", "最差月", "月度偏度", "最差 1% 天均值", "夏普变化（配对 SE）", "按 R1 波动缩放后：回撤 / Calmar"], stat_rows, "表 5 · R1、A、B，2010–2021，相对现金的超额收益", "配对 SE = √(2(1−ρ)/12)，ρ 是和 R1 的日度相关（A 0.976，B 0.965）。最后一列把每本书按同一个常数缩放到 R1 的实际波动，只用于展示。")}

<h2>4. 什么时候帮了、什么时候亏了</h2>
{tbl(["底仓"] + list(PERIOD_CN.values()), rise_rows, "表 6 · 四段利率上行期，底仓收益", f"R-1 取自同一规则的 2008–09 单独运行。守门规则：A 在 {g['A']['beats_in']}/4 段好过 R1，去掉最好一段后合计 {g['A']['sum_without_best'] * 100:+.2f}%；B 是 {g['B']['beats_in']}/4，{g['B']['sum_without_best'] * 100:+.2f}%。都没过。")}
<p><b>R1 久期模块亏钱的月份</b>（144 个月里 {lose['months']} 个，模块本身合计亏 {lose['dur_module_sum'] * 100:.1f}%）：R1 整本书在这些月合计 {pc(lose['R1'])}，A {pc(lose['A'])}，B {pc(lose['B'])}。B 在这些月少亏了 1.8 个百分点，但这些不够弥补下面的牛市段。</p>
{tbl(["底仓"] + list(bull.keys()), bull_rows, "表 7 · 债券牛市段（计划里按公开记录定好），底仓收益：叠加放弃了什么")}

<h2>5. 参数邻域和运气线</h2>
{t_nb}

<h2>6. 失败复盘：哪一环、为什么</h2>
<p><b>哪一环：</b>“痕迹”。“压力”这一环是成立的：2 年期高出联邦基金利率 0.5 以上之后，67% 的月份联邦基金利率在 12 个月内上升；10 年期也跟着 2 年期走（季度 t 2.0）。但债券的超额收益没有跟着分数的方向走。</p>
<p><b>为什么：</b>2008–2021 年是一个长牛市，中间夹着四段 6–14 个月的抛售，每段之后都完全反转。按符号做的规则，只有在利率上升持续得比回看期更长时才赚钱。
2008 年以前的 FRED 历史（只描述，不计数）里，趋势分的夏普是 0.68，一直做多是 −0.05，钱几乎都来自 1977–81 年的长熊市。这个窗口里没有那样的熊市。</p>
<p><b>如果还要做（新卡，主管决定）：</b>只针对“持续上升”的规则，比如 10 年期 12 个月上升超过 1 个百分点且政策利率在升，先验低（约 10%）。这个窗口几乎测不了，要用 1962–2007 做发现、2022 年以后做留出。
另一个更便宜的问题：R1 原来的闸门到底贡献多少（R1 对比久期模块不加闸门），沙盒跑一次就够。<b>暂时不建议做空久期。</b></p>

<h2>7. 数据来源与时间</h2>
{t_src}
<p class='note'>偏离计划（详见 eda.md）：conundrum 检查改用 2015-12 至 2018-12 的首末次加息区间（hiking_cycle 在这期间从未触发）；R1 一致性检查按保存文件的 8 位小数比较（计划写的 1e-10 比文件精度还细）；P6（ZN 跨期价差）没跑（用量 88%）。</p>
"""
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>IDEA-101 久期方向：EDA 和底仓叠加（G156）</title>
<style>{css}</style>{plotly_script()}
<script>window.MathJax={{tex:{{inlineMath:[['$','$']]}}}};</script><script async src='https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js'></script>
</head><body>{body}
</body></html>
"""
    (HERE / "2026-12-16_IDEA-101_久期方向可多可空_数据探索.html").write_text(page)
    print(
        "wrote",
        HERE / "2026-12-16_IDEA-101_久期方向可多可空_数据探索.html",
        len(page) // 1024,
        "KB",
    )


if __name__ == "__main__":
    main()
