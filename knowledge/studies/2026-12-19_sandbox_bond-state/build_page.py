"""G160 page in Chinese: 2026-12-19_IDEA-103_久期趋势买保险_回测.html from the saved results of run_state.py and post_hoc_h1.py (no new statistic).

Run: ``PYTHONPATH=. python knowledge/studies/2026-12-19_sandbox_bond-state/build_page.py``.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio

from knowledge.shared.book_chart import BookSpec, book_chart, books_table, plotly_script
from knowledge.shared.notation import notation_table

HERE = Path(__file__).resolve().parent
R = HERE / "results"
NB = [
    "corr126",
    "corr252",
    "corr252_c+10",
    "corr252_c-10",
    "corr504",
    "corr756",
    "corr36m",
    "corr252_ma",
    "cpi3",
    "cpi4",
]
TK = [("T1 1968-74", "T1 1968–74 窗口内最大回撤"), ("T2 2000-09", "T2 2000–09 窗口内最大回撤"),
      ("T3 2008", "T3 2008 全年收益"), ("2008-09..2009-03", "2008-09 至 2009-03 回撤")]  # fmt: skip


def pc(x, k=1):
    return "—" if x is None else f"{x * 100:+.{k}f}%"


def tbl(head, rows, label, note=""):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    n = f"<p class='note'>{note}</p>" if note else ""
    return f"<p class='cap'>{label}</p><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>{n}"


def nt(rows):
    return notation_table(rows, delim=("$", "$"))


def ok(b):
    return "✓" if b else "✗"


def rho_figure(rw: pd.Series, rm: pd.Series) -> str:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=rw.index, y=rw, mode="lines", name="过去 252 个交易日（每周五取值，主规则）", line={"color": "#1f77b4"},
                             hovertemplate="%{x|%Y-%m-%d}：ρ = %{y:.2f}<extra></extra>"))  # fmt: skip
    fig.add_trace(go.Scatter(x=rm.index, y=rm, mode="markers", name="过去 36 个月（月度收益，邻域）", marker={"size": 3, "color": "#ff7f0e"},
                             hovertemplate="%{x|%Y-%m}：ρ = %{y:.2f}<extra></extra>"))  # fmt: skip
    fig.add_hline(y=0, line={"color": "#444", "width": 1})
    for a, b, t in [
        ("1968-01-01", "1974-12-31", "T1"),
        ("2000-01-01", "2009-12-31", "T2"),
    ]:
        fig.add_vrect(
            x0=a,
            x1=b,
            fillcolor="#ffd8a8",
            opacity=0.3,
            line_width=0,
            annotation_text=t,
            annotation_position="top left",
        )
    fig.update_layout(height=380, margin={"t": 50, "l": 60, "r": 20, "b": 60}, legend={"orientation": "h", "y": -0.18},
                      title={"text": "图 2 · 美国股债相关系数 ρ（Ken French Mkt−RF 与 FRED 十年期构造的每日超额收益），1962–2021；ρ > 0 = 状态 1（通胀状态）",
                             "font": {"size": 13}},
                      yaxis={"title": "相关系数（无单位，−1 到 +1）"}, xaxis={"title": "日期"})  # fmt: skip
    js = pio.to_json(fig)
    return (f"<div id='rho' style='width:100%'></div><script>(function(){{var f={js};Plotly.newPlot('rho',f.data,f.layout,"
            "{responsive:true});})();</script><p class='note'>来源：本研究 run_state.py 存下的 rho252_weekly.csv、rho36m_monthly.csv（2026-12-19 新运行，沙盒）。"
            "按市场日计算；规则里用的是它在 FRED 发布次日的值，再下一个交易日生效。橙色底 = 检验窗口 T1、T2。</p>")  # fmt: skip


def main() -> None:
    s = json.loads((R / "state.json").read_text())
    h = json.loads((R / "post_hoc_h1.json").read_text())
    px = pd.read_csv(R / "state_daily.csv.gz", index_col=0, parse_dates=True)
    hx = pd.read_csv(R / "post_hoc_h1_daily.csv.gz", index_col=0, parse_dates=True)
    rw = pd.read_csv(R / "rho252_weekly.csv", index_col=0, parse_dates=True).iloc[:, 0]
    rm = pd.read_csv(R / "rho36m_monthly.csv", index_col=0, parse_dates=True).iloc[:, 0]
    log = [json.loads(x) for x in (HERE / "sandbox_log.jsonl").read_text().splitlines()]
    made = [x["time"] for x in log if x["event"] == "sandbox_run"][-1][:19].replace(
        "T", " "
    )
    made_h = [x["time"] for x in log if x["event"] == "sandbox_run_post_hoc"][-1][
        :19
    ].replace("T", " ")
    A = json.loads((R / "abroad.json").read_text())
    made_a = [x["time"] for x in log if x["event"] == "sandbox_run_abroad"][-1][
        :19
    ].replace("T", " ")
    nrun = len(log)
    pl, B, V, lk = s["plain"], s["baselines"], s["variants"], s["luck"]
    mA, mB = V["corr252"]["A"], V["corr252"]["B"]
    dA, dB, d12 = B["D_A"], B["D_B"], B["D_12_A"]
    hB = h["h1_corr252_B"]
    st = V["corr252"]["state"]
    gainA = max(V[k]["A"]["calmar"] for k in NB if V[k]["form"] == "ret") - pl["calmar"]
    gainB = max(V[k]["B"]["calmar"] for k in NB if V[k]["form"] == "ret") - pl["calmar"]
    t2gap = [
        (V[k]["A"]["tests"]["T2 2000-09"]["dd"] - pl["tests"]["T2 2000-09"]["dd"]) * 100
        for k in NB
        if k.startswith("corr") and k != "corr252_ma"
    ]

    specs = {
        "plain": BookSpec("M-103 60/40 代理（不加保险）", "60% 美股（Ken French Mkt−RF）+ 40% 十年期国债（FRED 构造），每月初回到 60/40", "#7f7f7f",
                          dash="dash", excess=True, holds="股票、十年期国债", differs="基准"),
        "D_A": BookSpec("M-110 60/40 + 每日保险 A（G164，底稿）", "两票（12 个月、1 个月）平均为正才持有债券，每天决定", "#2ca02c", excess=True,
                        holds="股票、十年期国债", differs="不看状态，两票一直都用"),
        "corr252_A": BookSpec("M-112 60/40 + 看股债相关的每日保险 A（G160 主规则）", "股债相关 > 0 时用两票，否则只用 12 个月那票；0 或 1",
                              "#1f77b4", main=True, excess=True, holds="股票、十年期国债", differs="主账"),
        "corr252_B": BookSpec("M-113 60/40 + 看股债相关的每日保险 B（G160）", "同 M-112，分数 −1 时做空债券", "#d62728", excess=True,
                              holds="股票、十年期国债", differs="可以做空"),
        "h1_corr252_B": BookSpec("M-115 60/40 + 只在股债正相关时开的保险 B（G160 事后 H1）", "相关 ≤ 0 时一直持有债券；> 0 时用两票，可做空",
                                 "#9467bd", dash="dot", excess=True, holds="股票、十年期国债", differs="看过 M-112 的结果后才写，不是事先定的"),
    }  # fmt: skip
    ret = pd.concat(
        [px[["plain", "D_A", "corr252_A", "corr252_B"]], hx[["h1_corr252_B"]]], axis=1
    )
    p = pd.read_csv(R / "positions_main_A.csv", index_col=0, parse_dates=True).iloc[
        :, 0
    ]
    x = p.reindex(ret.index.union(p.index)).ffill().reindex(ret.index).fillna(1.0)
    hold = pd.DataFrame({"EQ": 60.0, "UST10": 40.0 * x}, index=ret.index)
    c1 = book_chart(ret[list(specs)], specs, holdings=hold, holdings_book="corr252_A",
                    labels={"EQ": "美股市场（Ken French）", "UST10": "十年期国债（FRED 构造）"}, sleeves={"EQ": "equity", "UST10": "rates"},
                    marks=[("1968-01-02", "T1 起"), ("2000-01-03", "T2 起")],
                    presets=[("全程", "1963-01-02"), ("1968 起", "1968-01-02"), ("2000 起", "2000-01-03")],
                    element_id="c1", fig_label="图 1", table_label="表 6",
                    caption="1963-01 至 2021-12（训练期，DX136）。都是相对三个月国库券的超额收益，扣成本（仓位每变 1 个单位扣 2 个基点，做空每年 0.50%）；"
                            "持仓面板是 M-112 的目标权重：股票 60%，债券 40% × x（每月初回到 60/40，月内漂移不画）。基准是不加保险的 60/40 代理（同样无成本可扣）。"
                            "SPY 和 IEF 在 1993/2002 之前没有，所以这里的 60/40 用的是同一来源的代理。")  # fmt: skip

    t_src = tbl(["数字", "种类", "生成时间", "数据到"], [
        ["G164 的底稿（M-110、M-111、只用 12 个月）", "重跑 G164 的函数，和它 2026-12-17 存下的每日收益逐日对比（一致到 8 位小数）", made, "2021-12-31"],
        ["主规则 M-112/M-113 与 10 个邻域、运气线（表 5、7、8，图 1、2）", "新运行，沙盒，不计数（DX136）", made, "2021-12-31"],
        ["H1：M-114/M-115（表 9）", "新运行，沙盒，<b>看过主规则结果之后</b>写的", made_h, "2021-12-31"],
        ["规则和检验（plan.md）", "设计，在任何数据之前提交并推送（b7579cb6，2026-12-19 00:08）", "2026-12-19 00:08", "—"],
        ["德国、英国、日本的独立检验（表 10–13，图 3）", "新运行，沙盒；8 个 FRED / OECD 序列 2026-12-19 经主管同意写湖（训练期沙盒专用，未签收）", made_a, "参考月 2021-11"],
    ], "表 1 · 每个数字从哪来、什么时候做的")  # fmt: skip

    lit = tbl(["文献", "说了什么", "对状态的符号", "时间上"], [
        ["Campbell, Sunderam &amp; Viceira (2017, CFR)", "债券的股票 beta 随“通胀和实体经济的协方差”变：通胀年代为正，2000 年前后转负", "股债同向 = 债券是通胀赌注，不是对冲", "状态持续多年"],
        ["Campbell, Pflueger &amp; Viceira (2020, JPE)", "股债相关的正负跟货币政策体制和供给冲击走", "同上", "体制级，年为单位"],
        ["Ilmanen (2003, JFI)", "通胀高时相关高；股市大波动时相关低（逃向安全）", "正相关 ↔ 通胀驱动", "慢变；股灾日把它往下拉"],
        ["Baele, Bekaert &amp; Inghelbrecht (2010, RFS)", "宏观变量解释不了多少日度相关，流动性和避险因素更重要", "提醒别直接用宏观变量开关", "—"],
        ["Baele, Bekaert, Inghelbrecht &amp; Wei (2020, RFS)", "避险日：债涨股跌、股市波动高，不到 2% 的交易日，平均债比股多 2.7%，资金流进国债（2014 工作论文：VIX 升、日元瑞郎美元升）", "避险日把滚动相关往负拉 → 我们的“对冲状态”", "当天的，标记状态，不是预测"],
        ["Ranaldo &amp; Söderlind (2010, RoF)", "美股跌、美债涨、汇率波动升时，瑞郎、日元兑美元升（1993 年起）", "日元升 ↔ 避险", "当天的"],
        ["Brixton 等 (2023, JPM，AQR)", "长期相关由“通胀不确定性相对增长不确定性”决定，不是通胀水平；解释长期变化约 70%，海外类似，短期解释不了", "通胀不确定性占上风时为正", "只管长期"],
        ["Molenaar, Sénéchal, Swinkels &amp; Wang (2024, FAJ)", "1875 年起的数据：通胀、实际利率、政府信用解释相关；长期稳定后突然切换；1960 年代以来高通胀配正相关", "同上；没有给出通胀的数字门槛", "状态持续多年、切换突然"],
        ["Pagan &amp; Sossounov (2003)；Bry &amp; Boschan (1971)", "牛熊市定日期：拐点、最短阶段、最小幅度", "—", "G157 的债券熊市定义（0.75 个百分点、≥ 9 个月、≥ 1.25 个百分点）照这个思路，原样沿用"],
    ], "表 3 · 文献：什么决定“股灾里债券是不是对冲”")  # fmt: skip
    own = tbl(["主人提的指标（12-17 语音）", "文献", "结论"], [
        ["美元兑日元", "Ranaldo &amp; Söderlind 2010；Baele 等 2014 工作论文", "符号有依据（避险时日元升），但只是<b>当天</b>的；1971 年以前日元钉在 360，覆盖不了 1968–74。<b>不进规则</b>"],
        ["日本国债收益率（日本给全球融资）", "套息交易崩盘（Brunnermeier, Nagel &amp; Pedersen 2008）：日元融资成本由日本利率决定，不是汇率水平", "没有文献给出它对<b>美国</b>股债状态的符号和时点。<b>不进规则</b>；日本十年期用在第 6 节当独立市场。2024 年 8 月套息平仓在探索截止日之后，不读"],
        ["黄金", "Baur &amp; Lucey 2010；Baur &amp; McDermott 2010（股灾里短暂避险）；Erb &amp; Harvey 2013（实用期限内抗通胀弱）", "两种状态里都涨，分不开；1968/71 年前官价固定。<b>不进规则</b>"],
        ["原油", "Kilian 2009；Kilian &amp; Park 2009：供给推动的油价上涨伤股市，需求推动的不伤", "不拆供需，油价涨跌的符号含糊。<b>不进规则</b>（拆分可做新卡）"],
        ["钱是否逃进美债", "Baele 等 2020（避险日）", "有依据；避险日正是让滚动股债相关变负的那些天。<b>通过相关系数进入规则</b>，不单独当触发器"],
        ["CPI 通胀水平", "Ilmanen 2003；Molenaar 等 2024；Brixton 等 2023（不确定性比水平更重要）", "符号有依据，门槛没有。<b>只当邻域</b>（3%、4%，事先写定）"],
    ], "表 4 · 主人提的指标逐个过同一条线：有没有文献支持符号和时点")  # fmt: skip

    n_rho = nt([
        ["\\rho_t", "rho t", "过去 252 个交易日里，股票和债券每天超额收益的相关系数", "无单位，−1 到 +1", "2008-10-10：−0.55；1973-06-29：+0.15"],
        ["r^{eq}_s", "r eq s", "第 s 天美股相对国库券的超额收益（Ken French Mkt−RF）", "小数/天", "—"],
        ["r^{bd}_s", "r bd s", "第 s 天十年期国债构造的超额收益：持有收益减国库券，减久期乘收益率变化", "小数/天", "—"],
        ["t-251{:}t", "t 减 251 到 t", "包括今天在内的最近 252 个两边都开市的交易日（约一年）", "交易日", "—"],
        ["I_t", "I t", "状态：1 = 通胀状态（股债同涨同跌），0 = 对冲状态", "0 或 1", "2008-10-10：0；1973-06-29：1"],
        ["\\mathbf 1[\\cdot]", "指示函数", "括号里成立取 1，不成立取 0", "—", "—"],
    ])  # fmt: skip
    n_s = nt([
        ["S_t", "S t", "第 t 天的保险分数；决定下一个交易日债券拿多少", "−1、−½、0、½、1", "2008-10-10：G164 是 0，本规则是 +1"],
        ["R^{252}_t", "R 252 t", "十年期过去 252 个交易日（约 12 个月）的累计超额收益", "小数", "2008-10-10：+7.95%"],
        ["R^{21}_t", "R 21 t", "过去 21 个交易日（约 1 个月）的累计超额收益", "小数", "2008-10-10：−1.54%"],
        ["\\operatorname{sign}", "取正负号", "正数取 +1，负数取 −1，零取 0", "—", "sign(+7.95%) = +1"],
        ["x^A_{t+1},\\ x^B_{t+1}", "x A、x B", "下一个交易日债券一侧的仓位：A 只有 0 或 1，B 就是分数本身（负数 = 做空）", "倍（占 40% 那一份）", "2008-10-13：A 1，B 1"],
    ])  # fmt: skip

    def trow(name, v):
        t = v["tests"]
        vd = v.get("verdict") or {}
        return [name] + [f"{pc(t[k]['dd'] if k != 'T3 2008' else t[k]['ret'])}" + (f" {ok(vd.get(k[:2]))}" if vd and k[:2] in ("T1", "T2", "T3") else "") for k, _ in TK] + [
            f"{v['calmar']:.3f}", pc(v["max_dd"]), f"{v['1982-2021']['calmar']:.3f}", f"{v['sharpe']:.3f}", f"{v.get('diff_t_nw10', 0):+.2f}"]  # fmt: skip

    head = (
        ["账本"]
        + [c for _, c in TK]
        + ["Calmar 1963–2021", "最大回撤", "Calmar 1982–2021", "夏普", "收益差 t"]
    )
    t_test = tbl(head, [trow("M-103 60/40 代理（不加保险）", pl), trow("M-110 每日 A（G164）", dA), trow("M-111 每日 B（G164）", dB),
                        trow("G164 只用 12 个月 · A", d12), trow("<b>M-112 主规则 A</b>", mA), trow("M-113 主规则 B", mB)],
                 "表 5 · 事先定的检验（plan.md §3）：主规则对底稿和不加保险（净成本）",
                 "窗口内最大回撤 = 窗口第一天起算的最深跌幅（同一起点，比较公平）。✓/✗ 是对不加保险的检验：T1、T2 要更浅，T3 要不差于（2008 年收益和 2008-09 至 2009-03 回撤）。"
                 "收益差 t = 每天比不加保险多赚的平均值除以标准误（Newey–West，10 天）。")  # fmt: skip

    def nrow(k):
        v = V[k]
        out = [
            v["label"] + ("（主规则）" if k == "corr252" else ""),
            f"{v['state']['share_state1']:.0%}",
            str(v["state"]["n_switches"]),
        ]
        for r in "AB":
            a = v[r]
            out += [
                f"{a['calmar']:.3f}",
                pc(a["max_dd"]),
                " ".join(ok(a["verdict"][t]) for t in ("T1", "T2", "T3")),
            ]
        out += [pc(v["A"]["tests"]["T2 2000-09"]["dd"])]
        return out

    t_nb = tbl(["状态定义", "状态 1 的时间", "切换次数", "A Calmar", "A 最大回撤", "A T1 T2 T3", "B Calmar", "B 最大回撤", "B T1 T2 T3", "A 的 T2 回撤"],
               [nrow(k) for k in NB],
               f"表 7 · 邻域：相关窗口、门槛、信号形式、CPI 替代状态，共 {len(NB)} 个 × A、B（净成本；不加保险 Calmar {pl['calmar']:.3f}，T2 回撤 {pc(pl['tests']['T2 2000-09']['dd'])}）",
               f"运气线：把每个状态序列换成随机的两状态序列（每日切换概率、状态 1 的时间比例都一样），两票用真的，记 {lk['n_variants']} 个（收益形式的）状态里 Calmar 比不加保险高出最多的那个，"
               f"抽 {lk['draws']} 次（种子 {lk['seed']}）。95% 分位：A {lk['A']['q95']:+.3f}，B {lk['B']['q95']:+.3f}；中位数 A {lk['A']['median']:+.3f}，B {lk['B']['median']:+.3f}。"
               f"真实的最好：A {gainA:+.3f}，B {gainB:+.3f}。")  # fmt: skip

    yrs = list(range(2000, 2010))
    w = px.loc["2000-01-01":"2009-12-31", ["plain", "corr252_A", "D_12_A", "D_A"]]
    y = (1 + w).groupby(w.index.year).prod() - 1
    t_yr = tbl(["年份", "不加保险", "M-112 主规则 A 比不加", "只用 12 个月 A 比不加", "M-110 每日 A 比不加"],
               [[str(a), pc(y.loc[a, "plain"]), pc(y.loc[a, "corr252_A"] - y.loc[a, "plain"]), pc(y.loc[a, "D_12_A"] - y.loc[a, "plain"]),
                 pc(y.loc[a, "D_A"] - y.loc[a, "plain"])] for a in yrs],
               "表 8 · T2 为什么没过：2000–2009 每年比不加保险多赚 / 少赚多少（60/40 代理，净成本，百分点）")  # fmt: skip

    def hrow(n, v):
        return [n, pc(v["tests"]["T1 1968-74"]["dd"]), pc(v["tests"]["T2 2000-09"]["dd"]), pc(v["tests"]["T3 2008"]["ret"]),
                " ".join(ok(v["verdict"][t]) for t in ("T1", "T2", "T3")), f"{v['calmar']:.3f}", pc(v["max_dd"]), f"{v['1982-2021']['calmar']:.3f}"]  # fmt: skip

    t_h1 = tbl(["H1 版本（事后）", "T1 回撤", "T2 回撤", "2008 年", "T1 T2 T3", "Calmar", "最大回撤", "1982–2021 Calmar"],
               [hrow(f"过去 {n} 日相关 · {r}", h[f"h1_corr{n}_{r}"]) for n in (126, 252, 504, 756) for r in "AB"],
               f"表 9 · 事后 H1：相关 ≤ 0 时债券一直持有，> 0 时用两票（看过表 5 才写，不是证据；不加保险：T2 {pc(pl['tests']['T2 2000-09']['dd'])}，Calmar {pl['calmar']:.3f}，1982–2021 {pl['1982-2021']['calmar']:.3f}）",
               "H1 在 2000–09 几乎全程是状态 0，所以和不加保险一模一样：T2 打平（不是“更浅”），按事先的规则仍算没过。")  # fmt: skip

    am = pd.read_csv(R / "abroad_monthly.csv", index_col=0, parse_dates=True)
    figa = go.Figure()
    for c, col in (("DE", "#1f77b4"), ("GB", "#d62728"), ("JP", "#2ca02c")):
        x = am[f"{c}_rho36"].dropna()
        figa.add_trace(
            go.Scatter(
                x=x.index,
                y=x,
                mode="lines",
                name=A[c]["name"],
                line={"color": col},
                hovertemplate=A[c]["name"] + " %{x|%Y-%m}：ρ = %{y:.2f}<extra></extra>",
            )
        )
    figa.add_hline(y=0, line={"color": "#444", "width": 1})
    figa.update_layout(
        height=340,
        margin={"t": 50, "l": 60, "r": 20, "b": 50},
        legend={"orientation": "h", "y": -0.2},
        title={
            "text": "图 3 · 德国、英国、日本：过去 36 个月股票与十年期国债月度超额收益的相关（参考月）",
            "font": {"size": 13},
        },
        yaxis={"title": "相关系数（无单位）"},
        xaxis={"title": "参考月"},
    )
    fig3 = (
        f"<div id='rhoa' style='width:100%'></div><script>(function(){{var f={pio.to_json(figa)};Plotly.newPlot('rhoa',f.data,"
        "f.layout,{responsive:true});})();</script><p class='note'>来源：run_abroad.py 存下的 abroad_monthly.csv（FRED 上的 OECD MEI 月度序列）。"
        "日本的 3 个月利率 2002-04 才开始，所以日本只有 2005 年起的相关。</p>"
    )
    t_chk = tbl(
        ["序列", "从", "到（训练期内）", "月数", "中间缺月", "范围", "跳动检查", "跳动的月份", "级别"],
        [
            [
                sid,
                k["first"],
                k["last"],
                k["months"],
                k["missing_inside"],
                f"{k['min']} 到 {k['max']}",
                k["jump_rule"],
                "、".join(f"{d}（{v:+.2f}）" for d, v in k["jumps"]) or "无",
                k["level"],
            ]
            for c in A
            for sid, k in A[c]["checks"].items()
        ],
        "表 10 · 海外数据的基本检查（训练期沙盒用，WARN 级，不是签收）",
        "跳动都对得上已知事件：德国 1981-03 3 个月利率 +2.9 个百分点（央行特别伦巴德利率）、英国 1973-08 +3.8（最低贷款利率上调）、英国股价 1975-02 +43.8%（1974 年股灾后的反弹）、"
        "各国 1987-11、2008-10、2020-03 的股灾。没有改动、没有补值。任何计数或最终运行之前都要主人签收。",
    )
    dec_cols = ["1970s", "1980s", "1990s", "2000s", "2010s"]
    t_dec = tbl(
        ["国家", "样本（持仓月）"] + [f"{d} 均值 / 为正的月份" for d in dec_cols] + ["状态 1 的时间"],
        [
            [
                A[c]["name"],
                f"{A[c]['sample'][0]} 至 {A[c]['sample'][1]}（{A[c]['months']} 个月）",
            ]
            + [
                (
                    f"{A[c]['rho_by_decade'][d]['mean']:+.2f} / {A[c]['rho_by_decade'][d]['share_pos']:.0%}"
                    if d in A[c]["rho_by_decade"]
                    else "—"
                )
                for d in dec_cols
            ]
            + [f"{A[c]['share_state1']:.0%}"]
            for c in A
        ],
        "表 11 · 问题 1：各国 36 个月股债相关是不是 1970 年代为正、2000 年后为负",
    )
    bk = [
        ("plain", "不加保险"),
        ("both_A", "一直两票 A"),
        ("long12_A", "只用 12 个月 A"),
        ("rule_A", "<b>状态规则 A</b>"),
        ("h1_A", "事后 H1 A"),
        ("both_B", "一直两票 B"),
        ("long12_B", "只用 12 个月 B"),
        ("rule_B", "<b>状态规则 B</b>"),
        ("h1_B", "事后 H1 B"),
    ]
    t_ab = tbl(
        ["账本"] + [f"{A[c]['name']} Calmar / 最大回撤" for c in A],
        [
            [n]
            + [
                f"{A[c]['books'][k]['calmar']:.3f} / {pc(A[c]['books'][k]['max_dd'])}"
                for c in A
            ]
            for k, n in bk
        ],
        "表 12 · 问题 2：状态规则是否同时好过“一直两票”和“只用 12 个月”（本地 60/40，月度，超额收益，扣成本）",
        "Calmar 很小是因为股票腿是不含股息的价格指数减本国 3 个月利率：几十年里股息每年约 3–4%，都没算进去，所以 60/40 的超额收益被系统性压低。只比较同一国家里各账本之间的差，不和美国比水平。",
    )
    t_bs = tbl(
        [
            "账本",
            *[f"{A[c]['name']} 状态 0 月份" for c in A],
            *[f"{A[c]['name']} 状态 1 月份" for c in A],
        ],
        [
            [n]
            + [pc(A[c]["by_state"][k]["state0"]) for c in A]
            + [pc(A[c]["by_state"][k]["state1"]) for c in A]
            for k, n in (
                ("both_A", "一直两票 A"),
                ("long12_A", "只用 12 个月 A"),
                ("rule_A", "状态规则 A"),
                ("h1_A", "事后 H1 A"),
            )
        ],
        "表 13 · 比不加保险多赚 / 少赚多少，按当月规则用的状态拆开（月度差相加，百分点）",
        "读法：“状态规则”在状态 1 等于“一直两票”，在状态 0 等于“只用 12 个月”。假设要求状态 1 里两票好过只用 12 个月；德国、英国都是反的。",
    )
    css = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1120px;margin:24px auto;padding:0 16px;color:#222;line-height:1.6}
h1{font-size:23px}h2{font-size:19px;margin-top:30px;border-bottom:1px solid #ddd}table{border-collapse:collapse;font-size:13px;margin:6px 0 4px}
td,th{border:1px solid #ddd;padding:4px 7px;text-align:left}th{background:#f4f4f4}.cap{font-weight:600;margin:14px 0 2px}.note{font-size:12px;color:#666}
.verdict{background:#fff4f0;border-left:4px solid #d62728;padding:10px 14px}.formula{background:#f8f8f8;padding:8px 12px}
.disc{background:#fffbe6;border-left:4px solid #e0a800;padding:8px 14px}.toc{background:#f6f8fa;padding:8px 14px;font-size:13px}
.notation h3{font-size:14px;margin:8px 0 2px}.notation table{font-size:12.5px}"""
    body = f"""
<h1>久期保险什么时候该听“一个月那一票”：用股债相关定状态（G160，1963–2021 训练期沙盒）</h1>
<p class='note'>2026-12-19 · 研究员会话 rf-team-g160-bond-state · 目标 G160 · 卡 IDEA-103 · 数据只到 2021-12-31（训练期沙盒，DX136）·
沙盒运行共 {nrun} 条记录在 <code>sandbox_log.jsonl</code>，不计数，不是试验 · 规则和检验在任何数据之前提交（plan.md，2026-12-19 00:08）。</p>
<div class='disc'><b>事先说明：</b>这个假设是从 G164 的数据里看出来的（G164 里“只用 12 个月”那一行 2008 年和不加保险一样）。所以在美国 1963–2021 上，本页不可能确认它；
文献只负责把“状态怎么定”在看数据之前固定下来。能算证据的只有两样：第 6 节的海外独立检验（还没跑，等数据）和以后一次性的 2022 年起的检验。</div>
<div class='toc'><b>目录：</b>结论 · 1. 文献（表 3、表 4）· 2. 怎么做的（公式 1–2 和符号说明，图 2）· 3. 检验结果（表 5）· 4. 收益曲线（图 1、表 6）·
5. 邻域和运气线（表 7）· 6. 失败复盘：哪里没过、为什么、加什么（表 8、表 9）· 7. 海外独立检验（表 10–13，图 3）· 8. 观察 · 9. 接下来 · 表 1 数字从哪来 · 表 2 每本账是什么</div>
<div class='verdict'><b>结论：事先写定的规则过了 3 项里的 2 项，T2 差 {abs(t2gap[1]):.2f} 个百分点没过；而且这个状态在美国数据里没有带来“只用 12 个月那一票”之外的任何东西。</b><br>
① <b>T1 过、T3 过、T2 没过。</b>主规则 A（M-112）：1968–74 窗口回撤 {pc(mA['tests']['T1 1968-74']['dd'])}（不加保险 {pc(pl['tests']['T1 1968-74']['dd'])}）✓；
2008 年 {pc(mA['tests']['T3 2008']['ret'])}，和不加保险一样（G164 每日 A 是 {pc(dA['tests']['T3 2008']['ret'])}）✓；2000–09 窗口回撤 {pc(mA['tests']['T2 2000-09']['dd'])}，比不加保险的 {pc(pl['tests']['T2 2000-09']['dd'])} 深 ✗（表 5）。
全程 Calmar {mA['calmar']:.3f}（G164 每日 A {dA['calmar']:.3f}，不加 {pl['calmar']:.3f}），最大回撤 {pc(mA['max_dd'])}。<br>
② <b>是“这个设定”没过，还是“这个想法”没过？</b>相关窗口 126–756 日、门槛 −0.1 到 +0.1、36 个月月度相关，7 个版本全是同一个样子：T1 ✓、T3 ✓、T2 深 {min(abs(g) for g in t2gap):.2f} 到 {max(abs(g) for g in t2gap):.2f} 个百分点 ✗。是一个平台，不是尖峰；
用 CPI 定状态或换成均线信号的版本连 T3 也没过（表 7）。<br>
③ <b>状态本身没有信息量。</b>把状态换成随机序列（同样的切换频率和时间比例），A 的 Calmar 提升中位数就有 {lk['A']['median']:+.3f}，真实最好的才 {gainA:+.3f}（95% 分位 {lk['A']['q95']:+.3f}）。
原因在图 2：美国的股债相关 1968–1997 全程为正、2001–2021 几乎全程为负，规则实际上就是“2000 年前用两票，之后只用 12 个月”。而“一直只用 12 个月”在 T1 上的回撤是同一个数（{pc(d12['tests']['T1 1968-74']['dd'])}），Calmar 还略高（{d12['calmar']:.3f}）：
一个月那一票在 1968–74 的最深回撤里根本没起作用。<br>
④ <b>T2 输在哪：不是 2008，是 2000–07 的保费。</b>12 个月那一票在 1999-06 到 2000-06 清空了债券（1999 年债券熊市的尾巴），正好错过 2000 年股市见顶后债券的上涨（2000 年少赚 1.7 个百分点），
2002–07 债券震荡时又反复进出，每年少赚 0.6–1.6 个百分点（表 8）。60/40 的高点因此停在 2000-03，回撤从那里一路算到 2009-03。<br>
<b>一句话：</b>在美国 60 年里，“股债相关的状态”和“2000 年前后”是一回事，所以这里分不出状态规则和日历；要知道它有没有用，得看海外和 2022 年以后。<br>
⑤ <b>海外（第 7 节）也没帮上：</b>德国、英国的相关和文献说的一样（1970 年代 100% 的月份为正，2000 年后大多为负），可状态规则在两国都没有同时好过“一直两票”和“只用 12 个月”（表 12）；
更要紧的是，<b>在状态 1（通胀状态）里，一个月那一票反而让两国都少赚</b>：德国少 {(A['DE']['by_state']['long12_A']['state1'] - A['DE']['by_state']['rule_A']['state1']) * 100:.1f} 个百分点、英国少 {(A['GB']['by_state']['long12_A']['state1'] - A['GB']['by_state']['rule_A']['state1']) * 100:.1f}（表 13）。
假设的核心一环（“通胀状态里一个月那票有用”）在海外被否定；只有“对冲状态里别保险”（事后 H1）在三国都不亏或几乎不亏（日本 Calmar 0.062 对不加保险 0.064）。这是月度平均数据的粗检验，方向可信，幅度不精确。</div>
{t_src}
{books_table(specs, "表 2")}
<h2>1. 文献</h2>
<p>门槛：一个指标要进规则，得有论文支持它的<b>符号</b>（在哪个方向表示“债券不对冲”）和<b>时点</b>（事先能不能知道）。表 3 是股债相关体制的文献，表 4 把主人 12-17 提到的指标逐个过这条线。</p>
{lit}
{own}
<p><b>选择：</b>状态直接读过去一年的股债相关系数本身。它是表 3 每篇论文都在解释的那个量；0 是天然的分界，不用拟合任何门槛；文献说它一旦进入某个体制会持续多年（Campbell 等 2017、2020；Molenaar 等 2024），这就是“过去一年能代表下个月”的依据。
已知弱点：体制切换时它会滞后（Molenaar 等：切换是突然的）。</p>
<h2>2. 怎么做的</h2>
<p>① 先重跑 G164 的每日底稿，和它存下的每日收益逐日对比（一致才往下做）。② 债券构造、60/40 拼法、时点、成本全部沿用 G157/G164（直接导入代码）。③ 只改分数：每天算过去 252 个交易日股债超额收益的相关系数；为正时用 G164 的两票，否则只用 12 个月那票。
④ 相关用到的债券收益要第二天才由 FRED 发布，所以相关值记在发布日，再下一个交易日生效（和分数一样，没有偷看）。⑤ 事先定的三项检验（plan.md §3）和事先列的 10 个邻域（plan.md §4）一次跑完；运气线 400 次。
⑥ 看完结果后做失败复盘，事后版本 H1 单独标出。⑦ 样本：1963-01 至 2021-12 共 {len(px)} 个交易日；状态 1 的时间 {st['share_state1']:.0%}，切换 {st['n_switches']} 次（多数在 1963–67 和 1998–2007，相关在 0 附近来回）。</p>
<p class='cap'>公式 1 · 状态</p>
<div class='formula'>$$\\rho_t=\\operatorname{{corr}}\\left(r^{{eq}}_{{t-251:t}},\\ r^{{bd}}_{{t-251:t}}\\right),\\qquad I_t=\\mathbf 1[\\rho_t>0]$$</div>
{n_rho}
<p class='cap'>公式 2 · 分数和仓位</p>
<div class='formula'>$$S_t=\\begin{{cases}}\\tfrac12\\operatorname{{sign}}(R^{{252}}_t)+\\tfrac12\\operatorname{{sign}}(R^{{21}}_t) & I_t=1\\\\[2pt] \\operatorname{{sign}}(R^{{252}}_t) & I_t=0\\end{{cases}},\\qquad x^A_{{t+1}}=\\mathbf 1[S_t>0],\\quad x^B_{{t+1}}=S_t$$</div>
{n_s}
<p><b>算一遍（2008-10-10，雷曼之后第四周）：</b>过去 252 日股债相关 ρ = −0.55 &lt; 0，所以 I = 0（对冲状态）。十年期过去 12 个月 +7.95%、过去 1 个月 −1.54%。
G164 的分数是 ½·(+1) + ½·(−1) = 0，A 清空债券；本规则在 I = 0 时只看 12 个月那票，S = sign(+7.95%) = +1，A 继续持有债券。这就是 2008 年本规则和不加保险一样的原因。
反过来，1973-06-29 ρ = +0.15，I = 1，两票都用，和 G164 一样。成本、60/40 每月初再平衡与 G164 相同：仓位每变 1 个单位扣 2 个基点，做空每年 0.50%。</p>
<p><b>直觉：</b>股债同涨同跌（通胀主导）时，债券的短期下跌往往是熊市的开头，一个月那一票有用；股债反向（增长主导、逃向安全）时，债券的短期下跌多半是危机里的噪音，一个月那一票会在最需要对冲的几周把债券卖掉。</p>
{rho_figure(rw, rm)}
<p><b>读法（图 2）：</b>美国的相关 1968–1997 每一周都是正的（平均 +0.34），2001–2021 只有 6% 的周是正的（平均 −0.34）；1963–67 和 1998–2000 在 0 附近来回。所以 T1 窗口全程是状态 1、T2 窗口几乎全程是状态 0。</p>
<h2>3. 检验结果</h2>
{t_test}
<h2>4. 收益曲线</h2>
{c1}
<h2>5. 邻域和运气线：先看邻居，再说是否</h2>
{t_nb}
<p><b>读法：</b>相关系数的 7 个版本给出几乎一样的结果（A Calmar 0.127–0.129，T1 ✓ T3 ✓ T2 ✗），换窗口、换门槛都不改变结论，所以是平台；没过的那项（T2）每个版本都差一点点。
CPI 版本（3%、4%）和均线版本更差：它们在 2008 年仍处在“用两票”或信号形式更灵敏，T3 也没过。B 的最好版本（门槛 −0.1）Calmar 提升 {gainB:+.3f}，刚过运气线 95% 分位（{lk['B']['q95']:+.3f}），但它 T2 更差（{pc(V['corr252_c-10']['B']['tests']['T2 2000-09']['dd'])}）。
A 的最好提升 {gainA:+.3f} 低于运气线：随机的状态序列能做得一样好，因为 Calmar 的提升主要来自“2000 年后少用一个月那票”，而随机状态也会在相当一部分时间里关掉它。</p>
<h2>6. 失败复盘</h2>
<p><b>想法和为什么可能有效：</b>一个月那一票在股债同跌的通胀熊市里提前卖债（帮忙），在债券对冲股灾时把债卖在危机中途（帮倒忙）；用股债相关的正负区分两种情况，只在前一种里听它。</p>
<p><b>哪里没过：</b>T2，2000–09 窗口回撤 {pc(mA['tests']['T2 2000-09']['dd'])} 对不加保险 {pc(pl['tests']['T2 2000-09']['dd'])}。T1 和 T3 都过了，所以“2008 年别卖债”这一环是对的。</p>
{t_yr}
<p><b>为什么，在数据里（表 8）：</b>亏的不是 2008（那年 0），而是 2000（−1.7 个百分点）和 2002–07（每年 −0.6 到 −1.6）。2000–09 几乎全是状态 0，状态 0 里规则仍然听 12 个月那一票；
1999 年债券熊市让 12 个月那票在 2000 年上半年仍是“跌”，规则空着债券时股市见顶、债券开始涨；2003–07 债券在区间里震荡，12 个月那票来回翻，每次都付保费。
所以真正的问题是：<b>在对冲状态里，连 12 个月那一票也在付保费，而那段时间没有需要保险的债券熊市。</b></p>
<p><b>事先固定、没比较过的选择：</b>“状态 0 时只用 12 个月”是 G164 给的；另一个自然的选项是“状态 0 时干脆不保险”（债券一直持有）。看完上面的结果后把它当事后版本 H1 跑了（表 9），明确标为事后。</p>
{t_h1}
<p><b>要加什么（按先验从高到低）：</b></p>
<ol>
<li><b>H1：保险只在通胀状态开（M-114/M-115）。</b>机制：股债反向时，债券熊市对 60/40 的伤害被股票的上涨抵掉一部分，保险不值得付保费。表 9：T1 ✓、T3 ✓、T2 打平；B 版本 Calmar {hB['calmar']:.3f}、最大回撤 {pc(hB['max_dd'])}，
1982–2021 Calmar {hB['1982-2021']['calmar']:.3f}（不加 {pl['1982-2021']['calmar']:.3f}），是 IDEA-103 系列里第一个在 1982–2021 几乎不吃亏的。先验约 0.3：同样是在看过美国数据之后写的，只能靠海外和 2022+ 检验。</li>
<li><b>H2：状态由长期（36 个月或更长）的相关定，加一个滞后带，减少 1998–2007 那种在 0 附近的来回。</b>表 7 显示窗口长短对美国结果几乎没影响，先验约 0.15。</li>
<li><b>H3：用文献里的“通胀不确定性相对增长不确定性”（Brixton 等 2023）代替滚动相关，让状态能提前于相关转向。</b>需要 CPI 和工业生产的波动，FRED 有；先验约 0.15，数据够。</li>
</ol>
<p><b>守则：</b>H1–H3 都是新的派生想法，同一族计数；本页的主规则不重跑；只用训练期数据；美国一个市场里体制只切换了一次（约 1998–2000），<b>样本里独立的体制切换太少，美国数据说不清</b>，这正是第 7 节海外检验的用处。</p>
<h2>7. 海外独立检验（德国、英国、日本）</h2>
<p><b>怎么做的：</b>德国 <code>IRLTLT01DEM156N</code>、英国 <code>IRLTLT01GBM156N</code>、日本 <code>IRLTLT01JPM156N</code> 的长期国债收益率（FRED 上的 OECD MEI 月度）构造十年期超额收益：上月收益率减本国 3 个月利率（<code>IR3TIB01*156N</code>）的 1/12，减十年期面值债久期乘收益率月变化。
股票配同一来源的 OECD 股价指数 <code>SPASTT01*661N</code> 减 3 个月利率：同一家供应商、同一个月度日历（DX146，不拼接），本币计价所以相关不是汇率效应，覆盖 1970 年代。
规则按 plan.md §5 冻结：36 个月相关 > 0 用两票（12 个月、1 个月），否则只用 12 个月；60/40 每月再平衡，成本同美国。</p>
<p><b>时点：</b>这些序列在点时表里没有登记的发布滞后（<code>pit.py</code> 这次不改，主管另开）。写湖时按日本十年期已登记的 45 天存可得日期；研究代码再保守一点：参考月 m 的值从 m+2 月第一天才用，所以 m 月的持仓只用到 m−2 月的数据。
<code>get_data</code> 的代码表不认识这些 OECD 代码，所以是通过数据湖的点时读取函数（<code>load_fred</code>，G157 读 DGS10 用的同一个）读的。</p>
<p class='disc'><b>注意（主管 2026-12-19 的条件）：</b>OECD MEI 的长期收益率、3 个月利率和股价都是<b>月平均</b>，SPASTT01 是<b>不含股息</b>的价格指数。所以海外 60/40 的股票腿少了股息，月平均又把收益、回撤和相关都抹平了一些。
第 7 节只是“规则在别的市场方向对不对”的粗检验，不是精确的回撤比较。数据只供训练期沙盒；任何计数或最终运行之前都要主人签收。</p>
{t_chk}
{fig3}
{t_dec}
<p><b>问题 1 的读法：</b>德国 1970 年代每个月都为正（均值 +{A['DE']['rho_by_decade']['1970s']['mean']:.2f}），2000 年代一个月都不为正；英国正相关一直持续到 1990 年代，2000 年代一半一半，2010 年代大多为负。和美国、和文献说的体制一致。
日本只有 2005 年起的数据（3 个月利率 2002-04 才有），全程负相关，所以日本只能看对冲状态。</p>
{t_ab}
{t_bs}
<p><b>问题 2 的读法：</b>状态规则 A 在德国 Calmar {A['DE']['books']['rule_A']['calmar']:.3f}，低于只用 12 个月的 {A['DE']['books']['long12_A']['calmar']:.3f}；在英国 {A['GB']['books']['rule_A']['calmar']:.3f}，也低于 {A['GB']['books']['long12_A']['calmar']:.3f}；在日本和只用 12 个月完全一样（全程状态 0）。没有一国同时好过两个对照，<b>问题 2 的答案是否</b>。
拆开看（表 13），失败的地方和美国一样明确：通胀状态里加上一个月那票，本该多赔，实际是多付（德国、英国都少赚）；对冲状态里，任何保险都在付保费（德国 −7.7、英国 −5.0、日本 −1.8 个百分点），只有不保险（H1）不亏。
事后 H1 在德国是 Calmar 最好的（B {A['DE']['books']['h1_B']['calmar']:.3f}，不加 {A['DE']['books']['plain']['calmar']:.3f}），英国把最大回撤从 {pc(A['GB']['books']['plain']['max_dd'])} 压到 {pc(A['GB']['books']['h1_A']['max_dd'])} 而 Calmar 不变，日本和不加保险几乎一样。</p>
<h2>8. 观察（没有检验，只是看到的）</h2>
<ul>
<li>美国 1968–74 最深回撤里，一个月那一票对 A 的回撤没有任何作用（有它、没它都是 {pc(d12['tests']['T1 1968-74']['dd'])}）；它的作用在 B（做空）上和 1977–81 的急跌里。</li>
<li>保险的成本大头在 2000–07：债券处在大牛市里的震荡段，任何趋势票都在付保费。这和 G156/IDEA-101 在 2008–2021 看到的一致。</li>
<li>1963–67 和 1998–2000 相关在 0 附近，正是通胀体制的进出口；以相关定状态在切换期会来回翻（主规则这两段切换 {st['n_switches']} 次里的大多数）。</li>
<li>B 的事后 H1 版本最大回撤 {pc(hB['max_dd'])}，最深的一段落在 1968–74 窗口（不加保险是 {pc(pl['max_dd'])}）；2000–09 它和不加保险完全一样，因为那段几乎全是状态 0。</li>
</ul>
<h2>9. 接下来</h2>
<p>① 冻结的状态规则（M-112/M-113）在美国和海外都没过，建议不再往这个方向调。② 建议把 H1（M-114/M-115，“只在股债正相关时保险”）开成 IDEA-103 的派生卡：它在美国、德国、英国不亏、日本几乎不亏，德国、英国还压低了最大回撤；状态 1 里用“只用 12 个月”还是两票，按表 13 应先比较前者。
③ 2022 年起股债相关重新转正（Brixton 等 2023 讨论过），是这个状态规则真正的样本外检验；按 DX136 只在主人同意后跑一次。G165（三重障碍）在平行会话里做，本页没有读它的结果。</p>
<p class='note'>回测，不是持仓，也不是投资建议。所有数字是超额收益（相对三个月国库券），60/40 代理不加杠杆。事件研究工具（G116）读的是正式回测的 run_id，这个沙盒代理没有，所以本页的分段复盘用的是表 5 的窗口和表 8 的逐年拆分；G164 的图 2 已画过 2008-09 至 2009-03 的逐日仓位。</p>
"""
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>久期保险的状态规则（G160）</title>
<style>{css}</style>{plotly_script()}
<script>window.MathJax={{tex:{{inlineMath:[['$','$']]}}}};</script><script async src='https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js'></script>
</head><body>{body}
</body></html>
"""
    (HERE / "2026-12-19_IDEA-103_久期趋势买保险_回测.html").write_text(page)
    print(
        "wrote", HERE / "2026-12-19_IDEA-103_久期趋势买保险_回测.html", len(page) // 1024, "KB"
    )


if __name__ == "__main__":
    main()
