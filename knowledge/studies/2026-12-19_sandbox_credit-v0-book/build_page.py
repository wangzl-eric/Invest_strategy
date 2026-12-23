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

HERE = Path(__file__).resolve().parent
R = HERE / "results"
G162 = HERE.parent / "2026-12-16_eda_credit-spread-hedged"
spec = importlib.util.spec_from_file_location("idea100_checks", G162 / "checks.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
ARMS = ["A", "B-HC", "B-V0", "B-V3"]
NAME = {
    "A": "M-070 R1（久期模块原样）",
    "B-HC": "M-117 R1，久期换成 HC",
    "B-V0": "M-133 R1，久期换成 V0",
    "B-V3": "M-134 R1，久期换成 V3",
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
                "R1 与三个换模块的版本（表 1、图 1）",
                "新跑（book.py，沙盒，不计数）；A 与 G144 存档差 5e-9，B-HC 与 G162 存档差 5e-11",
                "2026-12-19",
                "2021-12-31",
            ],
            [
                "V0、V3 单独的夏普 0.547、0.437",
                "G169 的记录（PR #345），重读",
                "2026-12-19",
                "2021-12-31",
            ],
            [
                "文献夏普（表 3）",
                "Asvanunt 和 Richardson（2017）正文：Exhibit 3 的说明（1988–2014）、摘要和 Exhibit 6（1936–2014）",
                "2026-12-19 读",
                "文献：1936–2014",
            ],
            ["检验期长度 1,231 天", "只数了日期，没读价格", "2026-12-19", "湖里最后一天 2026-11-27"],
            ["过线概率（表 3、表 4）", "新算（prior.py），没读任何市场数据", "2026-12-19", "—"],
        ],
        "表 0　每个数字从哪来",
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
            "Calmar",
            "夏普增益",
            "ρ（与 A）",
            "梯子的线 2·SE",
            "2011",
            "2015-16",
            "2020",
        ],
        rows,
        "表 1　R1 和三个换模块的版本，2010-01 至 2021-12（新跑，2026-12-19）",
        "超额收益（减三个月国库券），扣交易成本（R1 的成本模型），含趋势门控、STRESS 和回撤分级。崩盘段：2011-07-22..10-03，"
        "2015-08-17..2016-02-11，2020-02-19..03-23，各段的累计收益。梯子的线 = 2·√(2(1−ρ)/12)。",
    )
    t1b = tbl(
        ["账簿", "2008 窗口", "2018 Q4", "2008–2009 早期样本夏普", "早期最大回撤"],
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
        "表 1b　另外两个崩盘窗口和 2008–2009 早期样本（G144 的早期窗口，单独跑，不并入表 1）",
    )

    # ------------------------------------------------------------------ 图 1: book_chart
    ret = pd.DataFrame({k: daily[k] for k in ARMS}).loc[a0:a1]
    # display only: the references at R1's volatility, or they flatten the four books
    vol_a = ret["A"].std()
    k_spy, k_mix = vol_a / spy.std(), vol_a / mix.std()
    ret["SPY"], ret["6040"] = spy * k_spy, mix * k_mix
    specs = {
        "A": BookSpec("M-070 R1：五个模块按反波动加权，10% 水平，趋势门控", "G144 的 R1，原样重算", "#555555"),
        "B-HC": BookSpec(
            "M-117 R1，久期模块换成 HC（G162）", "HC：等风险，按 63 天波动放大到 10%", "#d62728"
        ),
        "B-V0": BookSpec(
            "M-133 R1，久期模块换成 V0（不缩放，各一半名义）",
            "V0：LQD、HYG 各 50%，按贝塔做空 IEF",
            "#2ca02c",
            main=True,
        ),
        "B-V3": BookSpec(
            "M-134 R1，久期模块换成 V3（多头上限 1 倍）", "V3：同 HC，多头名义 ≤ 1 倍", "#1f77b4"
        ),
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
        table_label="表 2",
        caption="2010-01 至 2021-12（训练期，DX136；2022 年以后的收益一天也没读）。超额收益（减三个月国库券），线性刻度，1 元的增长。"
        "四个 R1 版本扣交易成本；SPY、60/40 不扣。"
        f"SPY 和 60/40 事后各乘了一个常数（{k_spy:.2f}、{k_mix:.2f}），使波动等于 R1 的 {vol_a * 252**0.5 * 100:.1f}%，只为放在同一尺度上看；夏普不变，表 2 里它们的收益和回撤是缩小后的。"
        "持仓面板是 M-133（R1 换 V0）每个月末定下、下个月持有的目标仓位，占资本 %，"
        "在趋势门控之后、回撤分级和 STRESS 之前；IEF 为负 = 做空。",
    )

    # ------------------------------------------------------------------ 表 3/4: prior and power
    lab = {
        keys[0]: "中心：½ 投资级 + ½ 高收益，1988–2014 指数，ρ 0.7，扣基金费",
        keys[1]: "中心，不扣基金费",
        keys[2]: "低：只看投资级，1988–2014 指数",
        keys[3]: "高：投资级 1936–2014（作者拼接：1988-07 前 Ibbotson 长期公司债，之后 Barclays 投资级）",
        keys[4]: "高，扣 LQD 基金费",
        keys[5]: "不是先验：V0 训练期 2008-05..2021-12（从这些数据里看出来的）",
        keys[6]: "不是先验：V0 只有 LQD 的年份 2003-08..2008-04",
    }
    t3 = tbl(
        ["夏普来源", "S", "过线概率 P", "≥ 10%？"],
        [
            [
                lab[k],
                f"{mod[k]['sharpe']:.2f}",
                f"{mod[k]['P']:.3f}",
                "是" if mod[k]["P"] >= 0.10 else "否",
            ]
            for k in keys
        ],
        f"表 3　模块单独检验：2022-01-03 至 2026-11-27（{T:.2f} 年）t ≥ 2 的概率（新算，2026-12-19）",
        f"要到 10% 的线，真实夏普得有 {pr['sharpe_needed_for_line']:.3f}。文献原值（年化）：投资级 1988–2014 超额 0.50%、夏普 0.13；"
        "高收益 1988–2014 超额 2.48%、夏普 0.26；投资级 1936–2014 超额 1.37%、夏普 0.37。基金费：LQD 0.14%、HYG 0.49%（一年），V0 平均 0.315%。",
    )
    bb = pr["book"]
    t4 = tbl(
        ["账簿", "训练期增益 2010–2021", "检验期的线 2·SE", "按训练增益的 P", "先验增益", "按先验增益的 P"],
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
        f"表 4　放进账簿：{T:.2f} 年里 R1 的夏普增益超过 2 个标准误的概率（新算，2026-12-19）",
        "先验增益 = 训练期增益 × (中心先验夏普 0.19 ÷ V0 训练期夏普 0.55)：假设增益和模块的夏普成正比。",
    )

    # ------------------------------------------------------------------ 表 5: why the module choice washes out in the book
    t5 = tbl(
        [
            "账簿",
            "与 R1+HC 的日相关",
            "信用多头名义（平均）",
            "10% 分位",
            "90% 分位",
            "久期槽位权重（2010–2021 的范围）",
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
        "表 5　为什么在账簿里换哪个版本都差不多（描述，事后加的，不改结论）",
        "信用多头名义 = 账簿目标仓位里 LQD + HYG，占资本倍数，2010–2021 每个月末。槽位权重是 R1 每年按反波动给久期槽位的权重（模块收益流的倍数）。",
    )

    n_book = notation(
        [
            [
                "S<sub>A</sub>, S<sub>B</sub>",
                "S 下标 A、B",
                "R1 原样（A）和换了模块（B）的年化夏普",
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
    html = f"""<!DOCTYPE html><html lang="zh"><head><meta charset="utf-8"><title>G170 对冲信用 V0 放进账簿，和一个诚实的先验</title>
<style>{css}</style>{plotly_script()}</head><body>
<h1>G170　久期对冲信用（IDEA-100）：V0 放进账簿，以及 2022 年以后检验的把握</h1>
<p class='note'>2026-12-19 · 训练期沙盒，不计数（DX136），收益只读到 2021-12-31 · 计划先提交（57d46ab1）再跑 · 研究员会话写；“主管的读法”留给主管</p>
<div class='toc'><b>目录</b>　0. 数字从哪来（表 0）· 1. 结论 · 2. 放进账簿（表 1、图 1、表 2）· 3. 先验和把握（表 3、表 4）· 4. 为什么换哪个版本都差不多（表 5）· 5. 走哪条标准流程 · 6. 其他现象</div>
<h2>0. 数字从哪来</h2>{prov}
<h2>1. 结论</h2>
<div class='box'><p><b>2026-12-23 补记：</b>下面第一条理由（检验期里过线的概率低于 10%）已经是历史，这条线 2026-12-21 废除了。现在还站得住的是量出来的结果：换进账簿后夏普只多 0.10（0.56 到 0.66），事先定的线是 0.30；信用这一块单独看也分不清是不是运气（t 0.65）；2020 年 2 月 19 日到 3 月 23 日，换过的账簿亏 2.3%，不换只亏 0.4%。</p><p><b>建议关卡片：溢价是真的，但对 2022 年以后这段检验期来说太小。</b>用文献里的信用超额收益夏普（Asvanunt 和 Richardson 2017，可投资指数 1988–2014），按 V0 一半投资级、一半高收益的配比、扣基金费，先验夏普 {dec['central_sharpe']:.2f}；{T:.2f} 年里 t ≥ 2 的概率 P = {dec['central_P']:.3f}，低于 10% 的线。要过线，真实夏普得有 {pr['sharpe_needed_for_line']:.2f}。</p>
<p><b>这个结论取决于用哪个来源，要主管认可。</b>最长的历史（投资级 1936–2014，夏普 0.37）给出 P = {hi['P']:.3f}，扣 LQD 的费后 {hin['P']:.3f}，都刚过 10%。我没用它作中心：V0 一半是高收益债，1988 年以前的那段是长期、高评级公司债，买不到；同一条投资级序列在可投资的 1988–2014 只有 0.13。中心来源写在计划里、早于正式计算，但写计划时我已粗算过各候选的 P，所以这个选择不是盲选。</p>
<p><b>放进账簿也不够。</b>R1 把久期模块换成 V0：夏普 {A['sharpe']:.2f} → {v0['sharpe']:.2f}（+{v0['gain']:.2f}），最大回撤 {pc(A['max_dd'])} → {pc(v0['max_dd'])}，Calmar {A['calmar']:.2f} → {v0['calmar']:.2f}。和 HC（+{arms['B-HC']['gain']:.2f}）、V3（+{arms['B-V3']['gain']:.2f}）几乎一样，都只有梯子那条线（约 0.30）的三分之一。检验期只有 {T:.1f} 年，线升到 {bb['B-V0']['line_holdout']:.2f}，就算增益和训练期一样大，P 也只有 {bb['B-V0']['P_at_train_gain']:.3f}。</p></div>
<p><b>要注意。</b>三个版本放进账簿后日相关 0.99：账簿每年按反波动给槽位、再按 63 天波动放大到 10%，模块自己缩不缩放大体被账簿抵消（表 5，事后描述）。所以 G169 里 V0 单独跑胜过 HC（0.55 对 0.23），到账簿里不再是区别。三个换模块的版本在 2020 窗口都比 R1 多跌约 1.9 个百分点（{pc(A['crash']['2020'])} → {pc(v0['crash']['2020'])}）。</p>
<h2>2. 放进账簿</h2>
<p>完全照 G162 的换模块方法：A = R1 原样；B = 把久期模块（M-061）的收益流和持仓换成信用对，其他一概不动（反波动年度权重、10% 水平、1.5 倍总仓位上限、趋势门控只作用在多头腿上、IEF 空头跟着它对冲的腿缩、STRESS 报警时整对平仓、回撤分级、成本）。先检查：A 与 G144 存档每天差不超过 5e-9，B-HC 与 G162 存档差 5e-11，通过后才读。</p>
<div class='f'>g = S<sub>B</sub> − S<sub>A</sub>；　SE = √(2(1−ρ)/T)；　梯子的线：g ≥ 2·SE</div>{n_book}
{t1}{t1b}{c1}
<p class='note'>怎么看图 1（点“原样”看，下面的百分点都是原样的收益）：三条 R1 换模块的线（红、绿、蓝）走势几乎一样，多数时间在灰线（R1 原样）上方，差距主要来自 2012 年（三个版本各多赚 3.3–3.6 个百分点）、2016 年（1.5–1.9）和 2017 年（0.6–2.3），2014 年反而少赚 0.6–0.9；2020 年 2–3 月三条线一起比灰线多跌一截。持仓面板里 LQD 加 HYG 的年平均从 2018 年的 19% 到 2019 年的 71%，IEF 净仓位很小（平均 −3%）。</p>
<p><b>同样波动下：</b>四本账都调到 10% 波动后，三个换模块的版本 1 元变 2.08 到 2.11 元，R1 原样 1.85 元，SPY 2.72 元，60/40 3.61 元。换模块有一点好处，但离 60/40 还很远。</p>
<h2>3. 先验和把握</h2>
<p>先验不用训练期的 0.55（那是从这些数据里看出来的），用文献。Asvanunt 和 Richardson（2017）把公司债收益减去久期匹配的国债收益：1936–2014 投资级夏普 0.37（拼接序列）；可投资指数（Barclays，按关键期限久期匹配）1988–2014 投资级 0.13、高收益 0.26。V0 拿的就是这两只可投资基金，所以用后者，按一半一半、相关 0.6–0.8 合成（ρ 0.7 时 {pr['combo_by_rho']['0.7']['sharpe_gross']:.2f}），再扣基金费（ETF 收益已扣费，指数没扣）。年换手 0.63，交易成本一年约 0.02%，不改结果。</p>
<div class='f'>P = Φ(S·√T − 2)，T = 1231 ÷ 252 = {T:.2f} 年（2022-01-03 至 2026-11-27）；中心 P ≥ 0.10 → 停下告诉主管；否则建议关卡片</div>{n_p}
{t3}{t4}
<h2>4. 为什么换哪个版本都差不多</h2>{t5}
<p>V0 单独的波动比 HC 低，R1 的年度反波动权重就给它更大的槽位（0.15–0.49 对 HC 的 0.11–0.20），账簿再把总波动放大到 10%。结果三个账簿里信用多头平均都是资本的 0.41 倍。G169 找到的“平时杠杆太高”在账簿这一层又被加了回来；这是事后的描述，不是检验。</p>
<h2>5. 走哪条标准流程</h2>
<ul><li><b>signal.yaml（快速筛选，gate_rules 3）不合适。</b>筛选算的是一个分数对后续收益的 IC；V0 是固定权重，没有分数，IC 无从算起。</li>
<li><b>condition.yaml 也不合适。</b>它检验的是“用 X 给基础账簿 Y 的品种开关仓”，主指标是危机月均值或夏普，没有规则集（gate_rules 只给筛选）。“把 R1 的一个模块换掉”不是开关；R1 本身也写不成 condition 的 construct（它的代码在 G141/G144 的研究文件夹里，不在 runners 下）。</li>
<li><b>合适的是组合池的 manifest（review，规则集 2）</b>：把 R1+V0 写成一个权重合约的 runner，跑一次性评审，带成本。这要新代码（R1 移进 runners），值不值得做由主管定。既然 P 低于 10%，这一步现在不用做。G169 自定的“NW t ≥ 2、不扣成本”标准作废：门槛归主人定。</li></ul>
<h2>6. 其他现象（看到的，没检验，不改本次结论）</h2>
<ol><li>2011 窗口里 V0 账簿比 R1 还多赚（{pc(v0['crash']['2011'])} 对 {pc(A['crash']['2011'])}），HC 账簿持平。窗口里 V0 账簿的 IEF 空头较小（平均 −7% 对 HC 的 −11%），可能是一部分原因，没有拆开验证。</li>
<li>2018 Q4 三个账簿都比 R1 多跌约 0.6 个百分点。</li>
<li>没测过的一个想法：给信用对固定的名义仓位，不让 R1 按它自己的低波动加大槽位。这要新卡片，并且同样受检验期太短的限制。</li></ol>
</body></html>"""
    (HERE / "2026-12-19_IDEA-100_久期对冲信用利差_回测.html").write_text(
        html + "\n", encoding="utf-8"
    )
    print("wrote", HERE / "2026-12-19_IDEA-100_久期对冲信用利差_回测.html")


if __name__ == "__main__":
    main()
