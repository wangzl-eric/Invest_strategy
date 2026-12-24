# 2026-12-19: created for G170. The owner page 2026-12-19_IDEA-100_久期对冲信用利差_回测.html, in Chinese, from saved results only (no new run).
"""Build ``2026-12-19_IDEA-100_久期对冲信用利差_回测.html`` from ``results/`` (SPY and 60/40 read from the lake to 2021-12-31 with G162's loader).

    DATA_LAKE_ROOT=... PYTHONPATH=. python <this folder>/build_page.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pandas as pd

from knowledge.shared.book_chart import BookSpec, book_chart, plotly_script
from knowledge.shared.table_fold import short

HERE = Path(__file__).resolve().parent
R = HERE / "results"
G162 = HERE.parent / "2026-12-16_eda_credit-spread-hedged"
spec = importlib.util.spec_from_file_location("idea100_checks", G162 / "checks.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
ARMS = ["A", "B-HC", "B-V0", "B-V3"]
NAME = {
    "A": "底仓原样",
    "B-HC": "换成信用，放大到 10% 波动",
    "B-V0": "换成信用，不放大（各拿一半）",
    "B-V3": "换成信用，放大但最多 1 倍",
}
CRASH = ["2008", "2011", "2015-16", "2018Q4", "2020"]


def pc(x, k=1):
    return "—" if x is None else f"{x * 100:+.{k}f}%"


def tbl(head, rows, label, note=""):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    n = f"<p class='note'>{note}</p>" if note else ""
    return f"<p class='cap'>{label}</p><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>{n}"


def notation(rows) -> str:
    h = "".join(f"<th>{x}</th>" for x in ["符号", "读法", "意思（白话）", "单位", "例子（真实数据）"])
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<section class='notation'><h3>符号说明</h3><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></section>"


def main() -> None:
    bk = json.loads((R / "book.json").read_text())
    pr = json.loads((R / "prior.json").read_text())
    daily = pd.read_csv(R / "book_daily.csv.gz", index_col=0, parse_dates=True)
    hold = pd.read_csv(
        R / "book_holdings.csv.gz", index_col=[0, 1], parse_dates=["date"]
    )
    arms = bk["arms"]
    A = arms["A"]
    ctx = C.build_context()
    rf = ctx.rf
    a0, a1 = "2010-01-01", "2021-12-31"
    spy = ctx.spy.loc[a0:a1]
    mix = (0.6 * ctx.ret["SPY"] + 0.4 * ctx.ret["IEF"] - rf).loc[a0:a1]
    corr = daily[["B-HC", "B-V0", "B-V3"]].corr()
    hv0 = hold.loc["B-V0"].loc[a0:a1]
    pair_long = {
        k: hold.loc[k].loc[a0:a1][["LQD", "HYG"]].sum(axis=1) for k in ARMS[1:]
    }
    fw = bk["family_weights"]
    yrs = [str(y) for y in range(2010, 2022)]
    T = pr["holdout"]["years"]
    mod = pr["module"]
    dec = pr["decision"]
    keys = list(mod)

    # ------------------------------------------------------------------ 表 0: provenance
    prov = tbl(
        ["数字", "种类", "算出时间", "数据读到"],
        [
            [
                "底仓和三个换过的版本（表 1、图 1）",
                "新跑，不算试验；底仓和第一个版本都和上次存的结果一样（每天差不到一亿分之一）",
                "2026-12-19",
                "2021-12-31",
            ],
            [
                "信用这一块单独的夏普：不放大 0.547，最多 1 倍 0.437",
                "同一张卡复核页的记录，重读",
                "2026-12-19",
                "2021-12-31",
            ],
            [
                "论文里的夏普（表 5）",
                "Asvanunt 和 Richardson（2017）正文：Exhibit 3 的说明（1988–2014）、摘要和 Exhibit 6（1936–2014）",
                "2026-12-19 读",
                "文献：1936–2014",
            ],
            ["检验期长度 1,231 天", "只数了日期，没读价格", "2026-12-19", "最后一天 2026-11-27"],
            ["达标概率（表 5、表 6，历史）", "没读任何市场数据", "2026-12-19", "—"],
        ],
        "表 7　每个数字从哪来",
    )

    # ------------------------------------------------------------------ 表 1: the book view
    rows = []
    for k in ARMS:
        v = arms[k]
        rows.append(
            [
                NAME[k],
                f"{v['sharpe']:.2f}",
                pc(v["max_dd"]),
                f"{v['calmar']:.2f}",
                "—" if k == "A" else f"{v['gain']:+.2f}",
                "—" if k == "A" else f"{v['rho']:.3f}",
                "—" if k == "A" else f"{v['line']:.2f}",
            ]
            + [pc(v["crash"][c]) for c in ["2011", "2015-16", "2020"]]
        )
    t1 = tbl(
        [
            "账簿",
            "夏普",
            "最大回撤",
            "卡玛",
            "夏普多了多少",
            "和底仓的相关",
            "事先定的线",
            "2011",
            "2015-16",
            "2020",
        ],
        rows,
        "表 1　底仓和三个换过的版本，2010 至 2021 年",
        "看“夏普多了多少”和“事先定的线”两列：没有一个够得着。收益是比三个月国库券多赚的部分，扣交易成本。后三列是三次大跌里的累计收益：2011-07-22 至 10-03，"
        "2015-08-17 至 2016-02-11，2020-02-19 至 03-23。底仓的卡玛在别的页上写 0.29，这里写 0.30，是同一本账，算法略有不同。",
    )
    t1b = tbl(
        ["账簿", "2008 年大跌", "2018 年四季度", "2008–2009 年夏普", "2008–2009 年最深跌"],
        [
            [
                NAME[k],
                pc(arms[k]["crash"]["2008"]),
                pc(arms[k]["crash"]["2018Q4"]),
                f"{arms[k]['early']['sharpe']:.2f}",
                pc(arms[k]["early"]["max_dd"]),
            ]
            for k in ARMS
        ],
        "表 2　另外两次大跌和 2008–2009 年（单独跑，不并入表 1）",
    )

    # ------------------------------------------------------------------ 图 1: book_chart
    ret = pd.DataFrame({k: daily[k] for k in ARMS}).loc[a0:a1]
    # display only: the references at R1's volatility, or they flatten the four books
    vol_a = ret["A"].std()
    k_spy, k_mix = vol_a / spy.std(), vol_a / mix.std()
    ret["SPY"], ret["6040"] = spy * k_spy, mix * k_mix
    specs = {
        "A": BookSpec("M-070 R1：五个模块按反波动加权，10% 水平，趋势门控", "底仓原样，重算", "#555555"),
        "B-HC": BookSpec("M-117 R1，久期模块换成 HC", "投资级和高收益债风险各半，放大到 10% 波动", "#d62728"),
        "B-V0": BookSpec(
            "M-133 R1，久期模块换成 V0（不缩放，各一半名义）",
            "LQD、HYG 各拿一半，做空 IEF 抵掉利率",
            "#2ca02c",
            main=True,
        ),
        "B-V3": BookSpec("M-134 R1，久期模块换成 V3（多头上限 1 倍）", "同上一个，但最多拿 1 倍", "#1f77b4"),
        "SPY": BookSpec(
            "M-002 SPY 买入持有（超额收益，缩到 R1 的波动）",
            "SPY 总收益减三个月国库券，不扣成本",
            "#7f7f7f",
            dash="dash",
        ),
        "6040": BookSpec(
            "M-001 60/40（SPY 60% + IEF 40%，超额收益，缩到 R1 的波动）",
            "每日再平衡，减三个月国库券，不扣成本",
            "#bbbbbb",
            dash="dot",
        ),
    }
    for k in specs:
        specs[k].excess = True
    marks = [("2011-07-22", "2011"), ("2015-08-17", "2015-16"), ("2020-02-19", "2020")]
    c1 = book_chart(
        ret,
        specs,
        holdings=(hv0 * 100)
        .reindex(ret.index.union(hv0.index))
        .ffill()
        .shift(1)
        .reindex(ret.index)
        .dropna(how="all"),
        holdings_book="B-V0",
        marks=marks,
        presets=[
            ("全程 2010", "2010-01-04"),
            ("2015 起", "2015-01-02"),
            ("2019 起", "2019-01-02"),
        ],
        element_id="c1",
        fig_label="图 1",
        table_label="表 3",
        caption="2010-01 至 2021-12，1 元的增长；2022 年以后的收益一天也没读。收益是比三个月国库券多赚的部分。"
        "底仓的四个版本扣交易成本；SPY、60/40 不扣。"
        f"SPY 和 60/40 事后各乘了一个常数（{k_spy:.2f}、{k_mix:.2f}），使波动等于底仓的 {vol_a * 252**0.5 * 100:.1f}%，只为放在同一尺度上看；夏普不变，表 3 里它们的收益和回撤是缩小后的。"
        "最下面一格是“不放大”那个版本每个月末定下、下个月拿的仓位，占资本 %；IEF 为负是做空。",
    )

    # ------------------------------------------------------------------ 表 3/4: prior and power
    lab = {
        keys[0]: "中间：一半投资级、一半高收益，1988–2014，扣基金费",
        keys[1]: "中间，不扣基金费",
        keys[2]: "低：只看投资级，1988–2014 指数",
        keys[3]: "高：投资级 1936–2014（1988 年前后是两个来源接起来的）",
        keys[4]: "高，扣 LQD 基金费",
        keys[5]: "只作对照：不放大版本自己的 2008-05 至 2021-12",
        keys[6]: "只作对照：只有 LQD 的年份，2003-08 至 2008-04",
    }
    t3 = tbl(
        ["夏普来自哪里", "夏普", "达标的机会", "到不到 10%"],
        [
            [
                lab[k],
                f"{mod[k]['sharpe']:.2f}",
                f"{mod[k]['P']:.3f}",
                "是" if mod[k]["P"] >= 0.10 else "否",
            ]
            for k in keys
        ],
        f"表 5　信用这一块单独检验：2022-01-03 至 2026-11-27（{T:.2f} 年）t 到 2 的机会（历史）",
        f"要到 10% 的线，真实夏普得有 {pr['sharpe_needed_for_line']:.3f}。文献原值（年化）：投资级 1988–2014 超额 0.50%、夏普 0.13；"
        "高收益 1988–2014 超额 2.48%、夏普 0.26；投资级 1936–2014 超额 1.37%、夏普 0.37。基金费：LQD 0.14%、HYG 0.49%（一年），各拿一半平均 0.315%。",
    )
    bb = pr["book"]
    t4 = tbl(
        ["账簿", "2010–2021 年夏普多了", "检验期的线", "按这个增益，达标的机会", "按论文估的增益", "按它达标的机会"],
        [
            [
                NAME[k],
                f"{bb[k]['gain_train_2010_2021']:+.2f}",
                f"{bb[k]['line_holdout']:.2f}",
                f"{bb[k]['P_at_train_gain']:.3f}",
                f"{bb[k]['gain_prior']:+.3f}",
                f"{bb[k]['P_at_prior_gain']:.3f}",
            ]
            for k in ("B-V0", "B-V3")
        ],
        f"表 6　放进底仓：{T:.2f} 年里增益达标的机会（历史）",
        "按论文估的增益 = 2010–2021 年的增益 × (0.19 ÷ 0.55)：假设增益和信用这一块的夏普成正比。",
    )

    # ------------------------------------------------------------------ 表 5: why the module choice washes out in the book
    t5 = tbl(
        [
            "账簿",
            "和“放大到 10% 波动”的相关",
            "平均拿多少信用债（资本的倍数）",
            "少的时候",
            "多的时候",
            "底仓分给这一块的比例",
        ],
        [
            [
                NAME[k],
                f"{corr.loc[k, 'B-HC']:.3f}",
                f"{pair_long[k].mean():.2f}",
                f"{pair_long[k].quantile(0.1):.2f}",
                f"{pair_long[k].quantile(0.9):.2f}",
                f"{min(fw[k][y]['DURATION'] for y in yrs):.2f}–{max(fw[k][y]['DURATION'] for y in yrs):.2f}",
            ]
            for k in ARMS[1:]
        ],
        "表 4　为什么换哪个版本都差不多（看过结果后加的，不改结论）",
        "拿多少信用债 = LQD 加 HYG 占资本的倍数，2010–2021 年每个月末；少的时候、多的时候是第 10% 和第 90% 的月份。",
    )

    n_book = notation(
        [
            [
                "S<sub>A</sub>, S<sub>B</sub>",
                "S 下标 A、B",
                "底仓原样（A）和换过的版本（B）一年的夏普",
                "—",
                f"A {A['sharpe']:.2f}，B-V0 {arms['B-V0']['sharpe']:.2f}",
            ],
            [
                "g",
                "g",
                "夏普增益 S<sub>B</sub> − S<sub>A</sub>",
                "—",
                f"B-V0：{arms['B-V0']['gain']:+.2f}",
            ],
            ["ρ", "rho", "A 和 B 日超额收益的相关", "—", f"B-V0：{arms['B-V0']['rho']:.3f}"],
            ["T", "T", "样本年数；训练 12 年，检验期 1,231 ÷ 252", "年", f"12.0；{T:.2f}"],
            [
                "SE",
                "S E",
                "两个高度相关的夏普之差的标准误 √(2(1−ρ)/T)",
                "—",
                f"训练 {arms['B-V0']['se']:.3f}；检验期 {bb['B-V0']['se_holdout']:.3f}",
            ],
        ]
    )
    n_p = notation(
        [
            ["P", "P", "真实夏普是 S 时，检验期 t ≥ 2 的概率", "概率", f"中心：{dec['central_P']:.3f}"],
            [
                "Φ",
                "大写 phi",
                "标准正态分布的累积概率",
                "—",
                f"Φ({dec['central_sharpe'] * T ** 0.5 - 2:.3f}) = {dec['central_P']:.3f}",
            ],
            ["S", "S", "先验的年化夏普（文献，不是训练期）", "—", f"{dec['central_sharpe']:.2f}"],
            [
                "ρ<sub>IH</sub>",
                "rho I H",
                "投资级与高收益信用超额收益的相关（文献没给，取 0.6–0.8）",
                "—",
                "0.7",
            ],
        ]
    )

    css = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1100px;margin:24px auto;padding:0 16px;color:#222;line-height:1.6}
h1{font-size:22px}h2{font-size:18px;margin-top:28px;border-bottom:1px solid #ddd}table{border-collapse:collapse;margin:6px 0;font-size:13px}
td,th{border:1px solid #ddd;padding:4px 8px;vertical-align:top}th{background:#f6f6f6}.cap{font-weight:600;margin:14px 0 2px}.note{font-size:12.5px;color:#555}
.box{background:#f4f8ff;border-left:4px solid #1f77b4;padding:8px 14px}.toc{background:#fafafa;border:1px solid #eee;padding:8px 14px;font-size:13.5px}
.notation h3{font-size:14px;margin:8px 0 2px}.notation table{font-size:12.5px}.f{background:#fff;padding:6px 10px;font-family:Menlo,monospace;font-size:13.5px}"""
    v0 = arms["B-V0"]
    hi, hin = mod[keys[3]], mod[keys[4]]
    html = f"""<!DOCTYPE html><html lang="zh"><head><meta charset="utf-8"><title>IDEA-100 公司债的溢价放进底仓</title>
<style>{css}</style>{plotly_script()}</head><body>
<h1>公司债比国债多赚的那点钱，放进底仓有用吗？太小（IDEA-100）</h1>
<p class='note'>2026-12-19 · 2010 至 2021 年，2022 年以后没有读。</p>
<div class='box'><p><b>放进底仓，夏普只多 {v0['gain']:.2f}（{A['sharpe']:.2f} 到 {v0['sharpe']:.2f}），事先定的线是 0.30，所以关掉。</b></p>
<p>做法是买公司债、做空同样久期的国债，只留下公司债比国债多给的那点利差，用它换掉底仓里管久期的那一块。</p>
<p>信用这一块单独看，要分写法。放大到 10% 波动的，分不清是不是运气（t 0.65；t 是平均收益相当于平常晃动的几倍，2 以上才算看得清）。不放大的，2003 年 8 月到 2021 年 t 是 2.19（这两个 t 值见同一张卡的数据探索页，只算利差）。2020 年 2 月 19 日到 3 月 23 日，换过的底仓亏 2.3%，不换只亏 0.4%。只算到 3 月 18 日就反过来：换过的亏 3.5% 到 3.7%，不换亏 4.3%。</p>
<p>三种写法（不放大、放大但最多 1 倍、放大到 10% 波动）放进底仓以后几乎一样，都只有那条线的三分之一。最深跌从 {pc(A['max_dd'])[1:]} 变成 {pc(v0['max_dd'])[1:]}，卡玛从 {A['calmar']:.2f} 变成 {v0['calmar']:.2f}。</p></div>
<h2>1. 放进底仓</h2>
<p>底仓有五块，这里只把管久期的那一块换成“买公司债、做空国债”，其他一概不动：每年怎么分、总波动放大到 10%、总仓位最多 1.5 倍、趋势向下就减仓、跌多了就降档、成本，都一样。</p>
<details><summary>公式和符号</summary>
<div class='f'>g = S<sub>B</sub> − S<sub>A</sub>；　SE = √(2(1−ρ)/T)；　事先定的线：g ≥ 2·SE（夏普差要大于误差的两倍）</div>{n_book}
</details>
{short(t1, [0, 1, 2, 3, 4, 6])}{t1b}{c1}
<p class='note'>怎么看图 1（点“原样”看，下面的百分点都是原样的收益）：换过的三条线（红、绿、蓝）走势几乎一样，多数时间在灰线（底仓原样）上方，差距主要来自 2012 年（三个版本各多赚 3.3–3.6 个百分点）、2016 年（1.5–1.9）和 2017 年（0.6–2.3），2014 年反而少赚 0.6–0.9；2020 年 2–3 月三条线一起比灰线多跌一截。持仓面板里 LQD 加 HYG 的年平均从 2018 年的 19% 到 2019 年的 71%，IEF 净仓位很小（平均 −3%）。</p>
<p><b>同样波动下：</b>四本账都调到 10% 波动后，换过的三个版本 1 元变 2.08 到 2.11 元，底仓原样 1.85 元，SPY 2.72 元，60/40 3.61 元。换了有一点好处，但离 60/40 还很远。</p>
<h2>2. 为什么换哪个版本都差不多</h2>{t5}
<p>底仓每年按波动分钱：谁的波动低，就多分给谁；然后再把总波动放大到 10%。“不放大”那个版本自己波动低，分到的就多（0.15–0.49，对 0.11–0.20）。结果三个版本平均都拿资本 0.41 倍的信用债，自己放不放大被底仓抵消了。</p>
<p>所以单独看时，“不放大”明显好过“放大到 10% 波动”（夏普 0.55 对 0.23），放进底仓就没有区别。三个版本在 2020 年的大跌里都比底仓多跌约 1.9 个百分点（{pc(A['crash']['2020'])} → {pc(v0['crash']['2020'])}，算到 3 月 23 日；只算到 3 月 18 日，反而少跌 0.6 到 0.8 个）。这是看过结果后的描述，不是检验。</p>
<h2>3. 看到的，没有检验过</h2>
<ol><li>2011 年那次大跌里，“不放大”的版本比底仓还多赚（{pc(v0['crash']['2011'])} 对 {pc(A['crash']['2011'])}），“放大到 10% 波动”的持平。前者做空的国债较少（平均 7%，对 11%），可能是一部分原因，没有拆开验证。</li>
<li>2018 年四季度，三个版本都比底仓多跌约 0.6 个百分点。</li>
<li>没测过的一个想法：给这一块固定的仓位，不让底仓因为它波动低就多分。这要写成新卡。</li></ol>
<h2>4. 接下来</h2>
<p>这张卡关闭，不再往下做。要在底仓里换一块，标准做法是把整个底仓写成一个正式的策略再评审，那要新代码；增益只有线的三分之一，不值得。</p>
<h2>5. 当时的另一条理由（历史）</h2>
<p>当时还算过：2022 年以后只有 {T:.1f} 年，这点溢价有多大机会达标。算出来低于 10%，所以当时建议不再检验。这条 10% 的线 2026-12-21 取消了，下面只留作记录。</p>
<details><summary>点开看当时怎么算的</summary>
<p><b>当时的理由：溢价是真的，但对 2022 年以后这段检验期来说太小。</b>用文献里的信用超额收益夏普（Asvanunt 和 Richardson 2017，可投资指数 1988–2014），按一半投资级、一半高收益、扣基金费，估出的夏普是 {dec['central_sharpe']:.2f}；{T:.2f} 年里 t ≥ 2 的概率 P = {dec['central_P']:.3f}，低于 10% 的线。要到这条线，真实夏普得有 {pr['sharpe_needed_for_line']:.2f}。</p>
<p><b>这个理由取决于用哪个来源。</b>最长的历史（投资级 1936–2014，夏普 0.37）给出 P = {hi['P']:.3f}，扣 LQD 的费后 {hin['P']:.3f}，都刚过 10%。我没用它：这里一半是高收益债，1988 年以前的那段是长期、高评级公司债，买不到；同一条投资级序列在可投资的 1988–2014 只有 0.13。选哪个来源写在计划里、早于正式计算，但写计划时已经粗算过，所以不是盲选。</p>
<p>夏普不用自己量出来的 0.55，用论文的。Asvanunt 和 Richardson（2017）把公司债收益减去久期匹配的国债收益：1936–2014 投资级夏普 0.37（拼接序列）；可投资指数（Barclays，按关键期限久期匹配）1988–2014 投资级 0.13、高收益 0.26。这里拿的就是这两只可投资基金，所以用后者，按一半一半、相关 0.6–0.8 合成（ρ 0.7 时 {pr['combo_by_rho']['0.7']['sharpe_gross']:.2f}），再扣基金费（ETF 收益已扣费，指数没扣）。年换手 0.63，交易成本一年约 0.02%，不改结果。</p>
<div class='f'>P = Φ(S·√T − 2)，T = 1231 ÷ 252 = {T:.2f} 年（2022-01-03 至 2026-11-27）；</div>{n_p}
{t3}{t4}
</details>
<h2>6. 出处</h2>
<details><summary>每个数字从哪来</summary>{prov}</details>
</body></html>"""
    (HERE / "2026-12-19_IDEA-100_久期对冲信用利差_回测.html").write_text(
        html + "\n", encoding="utf-8"
    )
    print("wrote", HERE / "2026-12-19_IDEA-100_久期对冲信用利差_回测.html")


if __name__ == "__main__":
    main()
