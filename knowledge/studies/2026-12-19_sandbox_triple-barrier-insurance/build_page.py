"""G165 page in Chinese: 2026-12-19_IDEA-103_三重障碍判持有_回测.html from the saved results of run_ml.py and diagnose.py (no new statistic).

Run: ``PYTHONPATH=. python knowledge/studies/2026-12-19_sandbox_triple-barrier-insurance/build_page.py``.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
from plotly.subplots import make_subplots

from alpha_research.backtests import afml
from knowledge.shared.book_chart import BookSpec, book_chart, books_table, plotly_script
from knowledge.shared.notation import notation_table

HERE = Path(__file__).resolve().parent
R = HERE / "results"
EP = ("2008-09-01", "2009-03-31")
FEAT_CN = {"corr_sb": "股债 63 天相关", "eq_dd": "股市从 1 年高点的回撤", "eq_vol": "股市 21 天波动", "z12": "12 个月那一票的强度",
           "z1": "1 个月那一票的强度", "y10": "十年期收益率水平", "dy63": "十年期收益率 63 天变化", "slope": "十年期减三个月国库券",
           "usdjpy63": "美元兑日元 63 天变化", "jgb_d3": "日本十年期国债收益率 3 个月变化"}  # fmt: skip
BAR_CN = {"1": "上", "-1": "下", "0": "到期"}
RULE_CN = {
    "logistic_filter": "逻辑回归 · 过滤",
    "logistic_size": "逻辑回归 · 定仓",
    "hgb_filter": "树模型 · 过滤",
    "hgb_size": "树模型 · 定仓",
}


def pc(x, k=1):
    return "—" if x is None else f"{x * 100:+.{k}f}%"


def tbl(head, rows, label, note=""):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    n = f"<p class='note'>{note}</p>" if note else ""
    return f"<p class='cap'>{label}</p><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>{n}"


def nt(rows):
    return notation_table(rows, delim=("$", "$"))


def episode(px, pos, made):
    """图 2 in the owner's event-study format: calendar axis, closed days blank, lines broken, nothing filled."""
    cal = pd.date_range(*EP, freq="D")
    sess = px.loc[EP[0] : EP[1]].index
    closed = [d for d in cal if d not in sess]
    base = pd.Timestamp("2008-08-29")
    books = [("plain", "M-103 60/40 代理", "#7f7f7f"), ("M110", "M-110 每日保险 A", "#2ca02c"),
             ("logistic_filter", "M-120 + 逻辑回归过滤", "#1f77b4"), ("hgb_filter", "M-121 + 树模型过滤", "#d62728")]  # fmt: skip
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08, row_heights=[0.6, 0.4],
                        subplot_titles=["60/40 代理的净值（2008-08-29 收盘 = 100，线性刻度，扣成本）",
                                        "债券一侧的仓位 x（蓝 = 持有，灰 = 空仓；过滤只能把蓝变灰，不能把灰变蓝）"])  # fmt: skip
    for c, n, col in books:
        g = (1 + px[c].loc[base : EP[1]]).cumprod()
        g = g / g.loc[base] * 100
        fig.add_trace(go.Scatter(x=cal, y=g.reindex(sess).reindex(cal), mode="lines+markers", marker={"size": 4}, line={"color": col},
                                 name=n, connectgaps=False, hovertemplate=n + "<br>%{x|%Y-%m-%d %a}：%{y:.1f}"), 1, 1)  # fmt: skip
    rows = [
        ("M110", "M-110"),
        ("logistic_filter", "M-120 逻辑回归过滤"),
        ("hgb_filter", "M-121 树模型过滤"),
    ]
    z = np.array([pos[c].reindex(sess).reindex(cal).to_numpy() for c, _ in rows])
    fig.add_trace(go.Heatmap(x=cal, y=[n for _, n in rows], z=z, zmin=0, zmax=1, showscale=False, xgap=1, ygap=2,
                             colorscale=[[0, "#cfcfcf"], [1, "#2f6fd0"]], hovertemplate="%{y}<br>%{x|%Y-%m-%d %a}：x = %{z}<extra></extra>"), 2, 1)  # fmt: skip
    shapes = [dict(type="rect", xref="x", yref="paper", x0=d - pd.Timedelta(hours=12), x1=d + pd.Timedelta(hours=12), y0=0, y1=1,
                   fillcolor="white", line={"width": 0}, layer="above", opacity=0.55) for d in closed]  # fmt: skip
    fig.update_layout(height=640, shapes=shapes, plot_bgcolor="#f7f7f7", legend={"orientation": "h", "y": -0.12},
                      margin={"t": 70, "l": 60, "r": 20, "b": 90},
                      title={"text": f"图 2 · 2008-09-01 至 2009-03-31：日历日 {len(cal)} 天，交易日 {len(sess)} 天，每条线 {len(sess)} 个点；休市日留白、线断开",
                             "font": {"size": 13}})  # fmt: skip
    fig.update_xaxes(
        tickformat="%m-%d<br>%a", dtick=7 * 24 * 3600 * 1000, tick0="2008-09-01"
    )
    foot = (f"来源：FRED（十年期构造）、Ken French 每日 Mkt−RF；run_ml.py，{made}（沙盒，不计数）。概率来自分组交叉验证的样本外预测。"
            "成本：仓位每变 1 个单位扣债券名义 2 个基点。仓位在可得后的下一个交易日生效。画图日期 2026-12-19。")  # fmt: skip
    return (
        f"<div id='ep' style='width:100%'></div><script>(function(){{var f={pio.to_json(fig)};Plotly.newPlot('ep',f.data,f.layout,"
        f"{{responsive:true}});}})();</script><p class='note'>{foot}</p>"
    )


def main() -> None:
    res = json.loads((R / "ml.json").read_text())
    A, B, Cc = res["A"], res["B"], res["C"]
    dg = json.loads((R / "diagnose.json").read_text())
    px = pd.read_csv(R / "proxy_daily.csv.gz", index_col=0, parse_dates=True)
    pos = pd.read_csv(R / "positions_daily.csv.gz", index_col=0, parse_dates=True)
    pr = pd.read_csv(R / "oos_probs_base.csv.gz", index_col=0, parse_dates=True)
    pnl = pd.read_csv(R / "panel_base.csv.gz", index_col=0, parse_dates=True)
    log = [json.loads(x) for x in (HERE / "sandbox_log.jsonl").read_text().splitlines()]
    t_of = {x["event"]: x["time"][:19].replace("T", " ") for x in log}
    base = Cc["cells"]["1.0x21"]
    pl, m110 = Cc["plain"], Cc["M110"]
    lf, hf = base["logistic_filter"]["net"], base["hgb_filter"]["net"]
    lg, hg = B["logistic"], B["hgb"]
    luck = Cc["luck_best_of_9"]
    filt = [
        (k, r, v["net"])
        for k, c in Cc["cells"].items()
        for r, v in c.items()
        if r.endswith("filter")
    ]
    sizes = [
        (k, r, v["net"])
        for k, c in Cc["cells"].items()
        for r, v in c.items()
        if r.endswith("size")
    ]
    best = max(filt, key=lambda t: t[2]["calmar"])

    def rng_k(xs, k):
        return min(x[2][k] for x in xs), max(x[2][k] for x in xs)

    def rng_cal(xs):
        return rng_k(xs, "calmar")

    def rng_w(xs):
        v = [x[2]["windows"]["2008"]["ret"] for x in xs]
        return min(v), max(v)

    aucs = [
        (k, v["logistic"]["auc_oos"], v["hgb"]["auc_oos"])
        for k, v in B["cells"].items()
    ]

    # worked example: the event of 2008-10-22 (saved features and out-of-sample probabilities)
    ex_d = pd.Timestamp("2008-10-22")
    ex, exp_ = pnl.loc[ex_d], pr.loc[ex_d]
    keep = afml.past_quantile_keep(
        pr["logistic"].to_numpy(),
        np.zeros(len(pr), int),
        np.ones(len(pr)),
        pr["p0"].to_numpy(),
    )
    ex_keep = bool(keep[pr.index.get_loc(ex_d)])
    ex_size = float(afml.bet_size(np.array([exp_["logistic"]]))[0])

    specs = {
        "plain": BookSpec("M-103 60/40 代理（不加保险）", "60% 股票（Ken French Mkt−RF）+ 40% 十年期（FRED 构造），每月初回到 60/40", "#7f7f7f",
                          dash="dash", excess=True, holds="股票、十年期国债", differs="基准"),
        "M110": BookSpec("M-110 60/40 + 每日保险 A（G164）", "两票都说涨才持有债券，每天决定", "#2ca02c", excess=True,
                         holds="股票、十年期国债", differs="G164 的结果，本页的主信号"),
        "logistic_filter": BookSpec("M-120 + 逻辑回归过滤（G165）", "M-110 说持有时，再问模型：这次持有会赚吗？概率排在过去 30% 以下就不持有",
                                    "#1f77b4", main=True, excess=True, holds="股票、十年期国债", differs="只能减少持有，不能增加"),
        "hgb_filter": BookSpec("M-121 + 树模型过滤（G165）", "同上，模型换成浅层梯度提升树", "#d62728", excess=True,
                               holds="股票、十年期国债", differs="同上"),
    }  # fmt: skip
    hold = pd.DataFrame(
        {
            "EQ": 60.0,
            "UST10": 40.0 * pos["logistic_filter"].reindex(px.index).fillna(1.0),
        },
        index=px.index,
    )
    c1 = book_chart(px[list(specs)], specs, holdings=hold, holdings_book="logistic_filter",
                    labels={"EQ": "美股市场（Ken French）", "UST10": "十年期国债（FRED 构造）"}, sleeves={"EQ": "equity", "UST10": "rates"},
                    marks=[("1968-11-29", "1968–74"), ("2000-03-24", "2000–09"), ("2008-01-02", "2008")],
                    presets=[("全程", "1963-02-01"), ("1968–74", "1968-11-29"), ("1982 起", "1982-01-04"), ("2000–09", "2000-03-24"), ("2008", "2008-01-02")],
                    element_id="c1", fig_label="图 1", table_label="表 7",
                    caption="1963-02 至 2021-12（训练期，DX136）。超额收益（相对三个月国库券），扣成本（2 个基点一次换仓）。持仓面板是 M-120 的目标权重："
                            "股票 60%，债券 40% × x（月内漂移不画）。过滤用的是分组交叉验证的样本外概率：这是对拟合的描述，不是逐年向前的回测。")  # fmt: skip

    t_src = tbl(["数字", "种类", "生成时间", "数据到"], [
        ["计划 plan.md", "设计，提交并推送在任何模型运行之前", "2026-12-19 00:05:06（aa4160cd）", "—"],
        ["阶段 A：事件、标签、特征（表 2）", "新运行，沙盒，描述", t_of.get("stage_A", ""), "2021-12-31"],
        ["阶段 B：AUC、F1、对照、重要性（表 3–5）", "新运行，沙盒，不计数", t_of.get("stage_B", ""), "2021-12-31"],
        ["阶段 C：策略层（表 6–9、图 1、图 2）", "新运行，沙盒，不计数", t_of.get("stage_C", ""), "2021-12-31"],
        ["失败复盘的拆分（表 10）", "新运行，描述", t_of.get("diagnose", ""), "2021-12-31"],
        ["FRED DGS10、DTB3、DEXJPUS、IRLTLT01JPM156N", "数据，点时（日本国债按月、晚 45 天）", "湖内", "2021-12-31"],
        ["Ken French 每日 Mkt−RF", "数据（主人 2026-12-13 签收 WARN，DX135）", "湖内", "2021-12-31"],
    ], "表 1 · 每个数字从哪来、什么时候做的")  # fmt: skip

    t_A = tbl(["项目", "数值"], [
        ["事件（M-110 持有期间的入场 + CUSUM 事件）", f"{A['labelled']}，第一个 {A['first']}"],
        ["每十年的事件数", "、".join(f"{k}s {v}" for k, v in A["per_decade"].items())],
        ["先碰到哪条线（上 = 止盈，下 = 止损，0 = 到期）", "、".join(f"{BAR_CN[k]} {v:.0%}" for k, v in A["barrier_share"].items())],
        ["标签 = 1（持有赚钱）的比例，按十年", "、".join(f"{k}s {v:.0%}" for k, v in A["meta_by_decade"].items())],
        ["持有天数中位数", f"{A['held_median']:.0f} 天"],
        ["平均唯一度 / 有效样本数", f"{A['uniqueness_mean']:.2f} / {A['ess']:.0f}"],
        ["AUC 的标准误（有效样本，AUC = 0.5 处）", f"{B['auc_se_at_0.5']:.3f}：AUC 要到约 {0.5 + 2 * B['auc_se_at_0.5']:.2f} 才看得出来"],
    ], "表 2 · 阶段 A：事件和标签（基准格：止盈 = 止损 = 1 倍，持有期 21 天）")  # fmt: skip

    t_B = tbl(["模型", "样本内 AUC", "样本外 AUC", "打乱标签 95% 区间", "随机价格参考", "F1（p ≥ 0.5）", "F1（永远说 1）", "Brier", "Brier（只用基准率）"],
              [[n, f"{m['auc_in']:.3f}", f"<b>{m['auc_oos']:.3f}</b>", f"{m['shuffle_q025']:.3f}–{m['shuffle_q975']:.3f}（均值 {m['shuffle_mean']:.3f}）",
                f"{B['random_price'][k]['mean']:.3f}（{B['random_price'][k]['q025']:.3f}–{B['random_price'][k]['q975']:.3f}）", f"{m['f1_oos']:.3f}",
                f"{m['f1_always_1']:.3f}", f"{m['brier_oos']:.4f}", f"{m['brier_base_rate']:.4f}"] for k, n, m in (("logistic", "逻辑回归", lg), ("hgb", "树模型", hg))],
              "表 3 · 阶段 B：模型自己的标签上，样本内和样本外并排（分组交叉验证 5 组，清洗 + 隔离 21 天）",
              f"打乱标签 {50} 次、随机价格 {B['random_price']['logistic']['draws']} 次（把十年期的日收益打乱顺序，主信号、事件、标签和用到债券的特征全部重算）。"
              "随机价格参考在 0.50，说明标签和特征的窗口重叠没有造出假的 AUC。")  # fmt: skip

    imp_rows = [[FEAT_CN[c], f"{B['importance']['logistic'][c]:+.3f}", f"{B['importance_shuffled']['logistic'][c]:+.3f}",
                 f"{B['importance']['hgb'][c]:+.3f}", f"{B['importance_shuffled']['hgb'][c]:+.3f}"] for c in B["importance"]["logistic"]]  # fmt: skip
    t_imp = tbl(["特征", "逻辑回归：AUC 下降", "同上，打乱标签时", "树模型：AUC 下降", "同上，打乱标签时"], imp_rows,
                "表 4 · 样本外置换重要性：把一个特征在测试组里打乱，AUC 掉多少",
                "打乱标签那一列是噪声的大小（只抽了一次，每个特征重复 2 次），比它大很多才算。两种模型都排在前面的只有收益率水平和期限利差。")  # fmt: skip
    sb = B["sub_1990"]
    t_sub = tbl(["1990 年以后的事件", "事件数", "逻辑回归 样本外 AUC", "树模型 样本外 AUC"],
                [["只用 8 个基本特征", sb["core"]["events"], f"{sb['core']['logistic']['auc_oos']:.3f}", f"{sb['core']['hgb']['auc_oos']:.3f}"],
                 ["加上美元兑日元和日本国债", sb["ext"]["events"], f"{sb['ext']['logistic']['auc_oos']:.3f}", f"{sb['ext']['hgb']['auc_oos']:.3f}"]],
                "表 5 · 历史短的特征：只在 1990 年以后的同一批事件上比较（日本国债从 1989 年才有）",
                "加了这两个之后两个模型的 AUC 都变低：没有帮助。")  # fmt: skip

    def cell_row(k):
        c = Cc["cells"][k]
        v = B["cells"][k]
        out = [
            k.replace("x", " 倍 · ") + " 天",
            f"{v['base_rate']:.0%}",
            f"{v['logistic']['auc_oos']:.3f}",
            f"{v['hgb']['auc_oos']:.3f}",
        ]
        for r in ("logistic_filter", "hgb_filter", "logistic_size"):
            n = c[r]["net"]
            out.append(
                f"{n['calmar']:.3f} / {pc(n['dd_2000_09'])} / {pc(n['windows']['2008']['ret'])}"
            )
        out.append(
            f"{c['rotation_null']['calmar_median']:.3f} / {c['rotation_null']['calmar_q95']:.3f}"
        )
        return out

    t_nb = tbl(["标签格（障碍倍数 · 持有期）", "标签 = 1", "AUC 逻辑", "AUC 树", "逻辑·过滤：Calmar / 2000–09 回撤 / 2008", "树·过滤", "逻辑·定仓", "随机过滤 Calmar 中位 / 95%"],
               [cell_row(k) for k in Cc["cells"]],
               f"表 6 · 邻域：9 个标签格 × 两个模型 × 两种用法（净成本）。对比：M-110 Calmar {m110['calmar']:.3f}、2000–09 回撤 {pc(m110['dd_2000_09'])}、2008 {pc(m110['windows']['2008']['ret'])}；"
               f"不加保险 {pl['calmar']:.3f}、{pc(pl['dd_2000_09'])}、{pc(pl['windows']['2008']['ret'])}",
               f"随机过滤：把逻辑回归的“留 / 不留”序列整体平移一个随机位置（留的次数和连续长度都不变），{N_ROT} 次。9 格里最好的那格的运气线：95% 分位 {luck['q95']:.3f}，"
               f"中位数 {luck['median']:.3f}；真实最好的过滤 {best[2]['calmar']:.3f}（{best[0]}，{RULE_CN[best[1]]}）。")  # fmt: skip

    def st(n, m, extra=""):
        return [n, f"{m['sharpe']:.3f}", f"{m['calmar']:.3f}", pc(m["max_dd"]), pc(m["dd_1968_74"]), pc(m["dd_2000_09"]), pc(m["windows"]["2008"]["ret"]),
                f"{m['1982-2021']['calmar']:.3f}", f"{m.get('diff_t_nw10', 0):+.2f}", f"{m['trading']['switches_per_year']:.1f}" + extra]  # fmt: skip

    t_st = tbl(["", "夏普", "Calmar", "最大回撤", "1968–74 回撤", "2000–09 回撤", "2008 年", "1982–2021 Calmar", "比不加的收益差 t", "每年换仓"],
               [st("M-103 60/40（不加）", pl), st("M-110 每日保险 A", m110), st("M-120 逻辑回归 · 过滤", lf), st("M-121 树模型 · 过滤", hf),
                st("逻辑回归 · 定仓", base["logistic_size"]["net"]), st("树模型 · 定仓", base["hgb_size"]["net"])],
               "表 8 · 基准格（1 倍 · 21 天）的策略层，净成本",
               f"2 倍成本：M-120 Calmar {base['logistic_filter']['net2x']['calmar']:.3f}，M-121 {base['hgb_filter']['net2x']['calmar']:.3f}；毛：{base['logistic_filter']['gross']['calmar']:.3f}、{base['hgb_filter']['gross']['calmar']:.3f}。"
               f"本页 60/40 从 1963-02-01 算起，所以不加保险的 Calmar 是 {pl['calmar']:.3f}（G164 从 1963-01-02 算起，0.112；每天的收益完全一样）。")  # fmt: skip

    W = {"1968-74": "1968–74 回撤段", "2000-09": "2000–09 回撤段", "2008": "2008 全年"}
    t_dg = tbl(["时期", "M-110 空仓的天数比例", "十年期在空仓日的超额收益合计", "在持有日的合计", "逻辑回归过滤多砍掉的天数（那几天十年期合计）", "树模型同上"],
               [[W[w], f"{v['share_flat']:.0%}", pc(v["bond_sum_on_flat_days"]), pc(v["bond_sum_on_held_days"]),
                 f"{v['logistic_filter_cut_days']}（{pc(v['logistic_filter_bond_sum_on_cut_days'])}）", f"{v['hgb_filter_cut_days']}（{pc(v['hgb_filter_bond_sum_on_cut_days'])}）"] for w, v in dg.items()],
               "表 10 · 失败复盘：钱是在哪些天输掉的（十年期不加杠杆的日超额收益，简单相加）",
               "M-110 的 2000–09 和 2008 比不加保险差，差在“空仓的那些天债券在涨”。过滤只能把持有改成空仓，所以它碰不到这部分。")  # fmt: skip
    wins = [
        ("1968-74", "1968-11-29", "1974-10-03"),
        ("2000-09", "2000-03-24", "2009-03-09"),
        ("2008", "2008-01-01", "2008-12-31"),
    ]

    def wv(c, a, b):
        s = px[c].loc[a:b]
        e = (1 + s).cumprod()
        return f"{pc(float(e.iloc[-1] - 1))}（{pc(float((e / e.cummax() - 1).min()))}）"

    t_case = tbl(["时期", "M-103 不加", "M-110", "M-120 逻辑过滤", "M-121 树过滤"],
                 [[W[w], *(wv(c, a, b) for c in ("plain", "M110", "logistic_filter", "hgb_filter"))] for w, a, b in wins],
                 "表 9 · 三段事件：窗口里的累计收益（括号里是窗口内最大回撤），净成本")  # fmt: skip

    n_lab = nt([
        ["\\tau", "tau", "事件日：M-110 持有期间的入场日，或十年期累计涨跌超过 2 倍日波动的那天（CUSUM）", "日期", "2008-10-22"],
        ["P_t", "P 下标 t", "十年期的超额收益指数（每天乘 1 + r）", "指数", "—"],
        ["\\sigma_\\tau", "sigma 下标 tau", "事件日的日波动（对数收益的指数加权标准差，半衰约 35 天）", "% / 天", "—"],
        ["H", "H", "持有期（竖线）：21 个交易日；邻域 10、21、63", "天", "21"],
        ["k", "k", "障碍倍数：止盈和止损都放在 k × σ × √H 处；邻域 0.5、1、2", "倍", "1"],
        ["t_1", "t 下标 1", "先碰到上线、下线或竖线的那天", "日期", "2008-10-22 这次：先碰到上线"],
        ["y_\\tau", "y 下标 tau", "元标签：从 τ 到 $t_1$ 赚钱记 1，否则 0", "0 或 1", f"2008-10-22：{int(ex['meta'])}（收益 {pc(ex['ret'])}）"],
        ["\\bar u_\\tau", "u 拔", "唯一度：这个标签的日子平均和几个别的标签重叠，取 1/重叠数的平均；做样本权重", "0–1", f"平均 {A['uniqueness_mean']:.2f}"],
    ])  # fmt: skip
    n_pos = nt([
        ["p_\\tau", "p 下标 tau", "模型给的“这次持有会赚钱”的概率，样本外（这组事件没进训练）", "0–1", f"2008-10-22：逻辑回归 {exp_['logistic']:.3f}，树 {exp_['hgb']:.3f}"],
        ["q^{0.3}_{<\\tau}", "q 上标 0.3", "τ 之前所有事件概率的 30% 分位：只用过去", "0–1", "—"],
        ["m_\\tau", "m 下标 tau", "乘数：过滤用 1 或 0；定仓用 $2N(z)-1$（不小于 0）", "0–1", f"2008-10-22：过滤 {int(ex_keep)}，定仓 {ex_size:.2f}"],
        ["z", "z", "$(p-0.5)/\\sqrt{p(1-p)}$", "—", f"p {exp_['logistic']:.3f} → z {(exp_['logistic'] - 0.5) / np.sqrt(exp_['logistic'] * (1 - exp_['logistic'])):.2f}"],
        ["N(\\cdot)", "N", "标准正态分布的累积概率", "—", "N(0) = 0.5"],
        ["x^{A}_t", "x 上标 A", "M-110 的仓位（两票都说涨记 1）", "0 或 1", "2008-10-22：1"],
        ["x_t", "x 下标 t", "最终的债券仓位：$x^A_t$ 乘以最近一次事件定下的 $m$；在可得后的下一个交易日生效", "0–1", f"2008-10-23 起：{int(ex_keep)}"],
    ])  # fmt: skip
    n_auc = nt([
        ["\\text{AUC}", "AUC", "随便拿一个赚钱的事件和一个不赚钱的事件，模型给前者更高概率的机会；0.5 = 瞎猜", "0–1", f"样本外 {lg['auc_oos']:.3f}"],
        ["\\text{F1}", "F1", "说“会赚”的那些里猜对的比例，和真赚的里被说中的比例，两者的调和平均", "0–1", f"{lg['f1_oos']:.3f}"],
        ["\\text{Brier}", "Brier", "概率和 0/1 结果之差的平方的平均，越小越好", "—", f"{lg['brier_oos']:.4f}"],
    ])  # fmt: skip

    css = """body{font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;max-width:1120px;margin:24px auto;padding:0 16px;color:#222;line-height:1.6}
h1{font-size:23px}h2{font-size:19px;margin-top:30px;border-bottom:1px solid #ddd}table{border-collapse:collapse;font-size:13px;margin:6px 0 4px}
td,th{border:1px solid #ddd;padding:4px 7px;text-align:left}th{background:#f4f4f4}.cap{font-weight:600;margin:14px 0 2px}.note{font-size:12px;color:#666}
.verdict{background:#fff4f0;border-left:4px solid #d62728;padding:10px 14px}.formula{background:#f8f8f8;padding:8px 12px}
.disc{background:#fffbe6;border-left:4px solid #e0a800;padding:8px 14px}.toc{background:#f6f8fa;padding:8px 14px;font-size:13px}
.notation h3{font-size:14px;margin:8px 0 2px}.notation table{font-size:12.5px}"""
    fc, sc_ = rng_cal(filt), rng_cal(sizes)
    f00, f08 = rng_k(filt, "dd_2000_09"), rng_w(filt)
    body = f"""
<h1>三重障碍元标签：给每日久期保险加一个“这次持有值不值”的模型（G165）</h1>
<p class='note'>2026-12-19 · 研究员会话 rf-team-g164-daily-insurance · 目标 G165（主人 2026-12-17：“之后优化可以用那个 Triple Bar 去做优化”）· 卡 IDEA-103 ·
数据只到 2021-12-31（训练期沙盒，DX136）· 全部是沙盒运行，不计数，不是试验 · 计划 <code>plan.md</code> 在任何模型运行之前提交并推送（2026-12-19 00:05:06，aa4160cd）。</p>
<div class='disc'><b>事先说明：</b>主信号（M-110）和要看的三段（1968–74、2000–09、2008）都是看过 G157、G164 在同一段 1963–2021 数据上的结果之后定的，
所以这里找到的任何过滤都可能是贴着这几段拟合的。这里没有一个数字是证据。概率来自分组交叉验证的样本外预测，图 1 是对拟合的描述，不是逐年向前的回测。</div>
<div class='toc'><b>目录：</b>结论 · 1. 怎么做的（公式 1–3、符号说明）· 2. 阶段 A：事件和标签（表 2）· 3. 阶段 B：模型自己的成绩（表 3–5）·
4. 从模型到仓位（公式 2、一个真实例子）· 5. 收益曲线（图 1、表 7）· 6. 邻域（表 6）· 7. 统计和三段事件（表 8、表 9、图 2）· 8. 失败复盘（表 10）· 9. 观察 · 10. 接下来 · 表 1 数字从哪来 · 表 11 每本账是什么</div>
<div class='verdict'><b>结论：不行。模型有一点点本事，但这个用法解决不了问题。过滤保住了 1968–74，却拿不回 2000–09 和 2008，因为那两段亏在“该持有时空仓”，而元标签只能把持有改成空仓。</b><br>
① <b>模型层：样本外刚刚高过噪声。</b>样本外 AUC 逻辑回归 {lg['auc_oos']:.3f}、树模型 {hg['auc_oos']:.3f}；打乱标签的 95% 上沿是 {lg['shuffle_q975']:.3f} 和 {hg['shuffle_q975']:.3f}，
随机价格参考 {B['random_price']['logistic']['mean']:.3f}。样本内是 {lg['auc_in']:.3f} 和 {hg['auc_in']:.3f}：树模型明显过拟合。F1 比“永远说会赚”还低，Brier 比只用基准率还差，所以概率本身不可信。
本事几乎全来自十年期收益率水平和期限利差（表 4），也就是年代，而不是危机状态；股市回撤这个“避险”特征样本外没有用，股债相关只在树模型里有一点（AUC 降 {B['importance']['hgb']['corr_sb']:.3f}）。9 个标签格 AUC 在 {min(a for _, a, _ in aucs):.3f} 到 {max(max(a, b) for _, a, b in aucs):.3f}，持有期越长越高。<br>
② <b>策略层：没比 M-110 好。</b>18 个过滤版本（9 格 × 两个模型） Calmar {fc[0]:.3f} 到 {fc[1]:.3f}（M-110 {m110['calmar']:.3f}，不加 {pl['calmar']:.3f}），定仓更差（{sc_[0]:.3f} 到 {sc_[1]:.3f}）。
最好的那格 {best[2]['calmar']:.3f}，和随机过滤的运气线（{luck['q95']:.3f}）一样高。<br>
③ <b>要问的那个问题：</b>1968–74 回撤每个过滤版本都还是 {pc(lf['dd_1968_74'])}（保住了，本来就是 M-110 空仓）；2000–09 回撤 {pc(f00[0])} 到 {pc(f00[1])}（M-110 {pc(m110['dd_2000_09'])}，不加 {pc(pl['dd_2000_09'])}）；
2008 年 {pc(f08[0])} 到 {pc(f08[1])}（M-110 {pc(m110['windows']['2008']['ret'])}，不加 {pc(pl['windows']['2008']['ret'])}）。<br>
④ <b>为什么（表 10）：</b>2000–09 那段 M-110 有 {dg['2000-09']['share_flat']:.0%} 的天数空仓，十年期在这些天合计涨了 {pc(dg['2000-09']['bond_sum_on_flat_days'])}；2008 年空仓 {dg['2008']['share_flat']:.0%}，这些天涨了 {pc(dg['2008']['bond_sum_on_flat_days'])}。
过滤只能多砍持有日，碰不到空仓日。要修的是主信号的“空仓”判断，不是它的“持有”判断。</div>
{t_src}
<h2>1. 怎么做的</h2>
<p>① 主信号就是 G164 的每日保险 A（M-110）：两票都说涨才持有十年期。② 在它持有的日子里找事件：每次入场，加上十年期累计涨跌超过 2 倍日波动的那天（CUSUM 过滤，AFML 2.5）。
③ 每个事件用三条线打标签（AFML 3）：上面止盈、下面止损、右边到期，先碰到哪条算哪条；最后赚钱记 1。④ 用 8 个事先写进计划的特征（每个都有文献理由和预期方向，见 plan.md）训练两个模型：逻辑回归和浅层树。
⑤ 分组交叉验证：按日期分 5 组，训练集里和测试集标签重叠的去掉（清洗），测试集后 21 天也去掉（隔离），每个事件的概率都来自没见过它的模型。
⑥ 和三种参考比：打乱标签 50 次、把十年期的日收益打乱顺序重做 20 次（随机价格）、永远说“会赚”。⑦ 用概率去过滤或定仓，放回 60/40，和 M-110、不加保险比；9 个标签格都做；随机过滤做运气线。⑧ 失败后拆分钱是在哪些天输的。</p>
<p class='cap'>公式 1 · 三重障碍和元标签</p>
<div class='formula'>$$t_1=\\min\\left\\{{t>\\tau:\\ \\left|\\ln\\frac{{P_t}}{{P_\\tau}}\\right|\\ge k\\,\\sigma_\\tau\\sqrt{{H}}\\right\\}}\\wedge(\\tau+H),\\qquad y_\\tau=\\mathbf{{1}}\\left[\\frac{{P_{{t_1}}}}{{P_\\tau}}-1>0\\right],\\qquad \\text{{权重}}=\\bar u_\\tau$$</div>
{n_lab}
<p><b>直觉：</b>不是问“下个月涨不涨”，而是问“这次拿着，先碰到止盈还是先碰到止损”。基准格里止盈止损在 1 × σ × √21 处，日波动 0.4% 时大约 ±1.8%。重叠的标签共享同一段收益，所以用唯一度降权，{A['labelled']} 个事件只相当于约 {A['ess']:.0f} 个独立的。</p>
<h2>2. 阶段 A：事件和标签</h2>
{t_A}
<h2>3. 阶段 B：模型在自己的标签上的成绩</h2>
<p class='cap'>公式 3 · 三个指标</p>
<div class='formula'>$$\\text{{AUC}}=\\Pr\\left(p_i>p_j\\mid y_i=1,\\ y_j=0\\right),\\qquad \\text{{F1}}=\\frac{{2\\cdot\\text{{精确率}}\\cdot\\text{{召回率}}}}{{\\text{{精确率}}+\\text{{召回率}}}},\\qquad \\text{{Brier}}=\\frac1n\\sum_i (p_i-y_i)^2$$</div>
{n_auc}
{t_B}
{t_imp}
{t_sub}
<h2>4. 从模型到仓位</h2>
<p class='cap'>公式 2 · 乘数和最终仓位</p>
<div class='formula'>$$m_\\tau^{{\\text{{过滤}}}}=\\mathbf{{1}}\\left[p_\\tau\\ge q^{{0.3}}_{{<\\tau}}\\right],\\qquad m_\\tau^{{\\text{{定仓}}}}=\\max\\left(2N(z)-1,\\,0\\right),\\quad z=\\frac{{p_\\tau-0.5}}{{\\sqrt{{p_\\tau(1-p_\\tau)}}}},\\qquad x_t=x^{{A}}_t\\cdot m_{{\\tau(t)}}$$</div>
{n_pos}
<p><b>一个真实例子（2008-10-22 的事件）：</b>那天股债 63 天相关 {ex['corr_sb']:.2f}、股市从高点回撤 {pc(ex['eq_dd'])}、股市波动 {ex['eq_vol']:.0%}、12 个月那一票强度 {ex['z12']:.2f}、1 个月 {ex['z1']:.2f}、
十年期 {ex['y10']:.2f}%、63 天变化 {ex['dy63']:+.2f}、期限利差 {ex['slope']:.2f}。逻辑回归的样本外概率 {exp_['logistic']:.3f}，高过之前的 30% 分位，过滤留下（m = {int(ex_keep)}）；定仓 m = {ex_size:.2f}。
M-110 当时持有（x^A = 1），所以从下一个交易日起债券仓位 {int(ex_keep)}（定仓版 {ex_size:.2f}）。这次标签是 1：{int(ex['held'])} 天后碰到上线，赚 {pc(ex['ret'])}。</p>
<h2>5. 收益曲线</h2>
{c1}
<h2>6. 邻域：9 个标签格</h2>
{t_nb}
<p><b>读法：</b>AUC 是一个平台（每格都在 0.54–0.60），持有期越长越高；但策略层每格都落在随机过滤的范围里，2000–09 和 2008 没有一格比 M-110 好很多。“6 个月 / 1 个月”那种尖峰这里没有，平的是“没用”。</p>
<h2>7. 统计和三段事件</h2>
{t_st}
{t_case}
{episode(px, pos, t_of.get('stage_C', ''))}
<p><b>读法（图 2）：</b>灰的格子（空仓）三条几乎一样：过滤偶尔多砍几天（2008 年逻辑回归 {dg['2008']['logistic_filter_cut_days']} 天，树 {dg['2008']['hgb_filter_cut_days']} 天），但 M-110 自己空仓的那些天（9 月底、10 月中、11 月初、2009 年 1–3 月）过滤一天也补不回来。</p>
<h2>8. 失败复盘</h2>
{t_dg}
<p><b>哪里失败：</b>策略层。模型层有一点点（AUC 刚过噪声），用法却错了地方。<b>数据里的原因：</b>M-110 在 2000–09 和 2008 的损失来自空仓日的债券上涨（表 10）；元标签只看“持有”事件，天生只能减仓。
而且模型的本事来自收益率水平和期限利差，这是“高息年代持有更常赚钱”，不是“危机里债券避险”。<b>该加什么（按先验排序）：</b>
① 反过来给“空仓”打标签：M-110 要清仓时问模型“这次清仓能躲过亏损吗？”，不能就保持持有；避险特征（股市回撤、股债负相关）正好该在这里起作用。先验：中低。
② G160 的状态门（文献定的债券熊市状态），直接决定什么时候允许清仓。先验：中。③ 不再做“持有一侧”的元标签：这一条已经排除了。</p>
<h2>9. 观察（没有检验，只是看到的）</h2>
<ul>
<li>标签 = 1 的比例按十年变化很大（表 2），模型抓到的可能就是这个年代差异：收益率水平高的年代持有更常赚钱。</li>
<li>持有期 63 天的 AUC 最高（0.575–0.595）：短的标签更像噪声。</li>
<li>树模型样本内 0.73、样本外 0.57：这么少的有效样本（约 {A['ess']:.0f}）不适合树。</li>
<li>美元兑日元和日本国债在 1990 年以后没有帮助（表 5）。</li>
</ul>
<h2>10. 接下来</h2>
<p>不建议继续在“持有一侧”做元标签。如果主管同意，下一步是上面的 ①（给清仓打标签，同样的沙盒、同样的特征、计划先提交），或者直接等 G160 的状态门结果再决定。</p>
{books_table(specs, "表 11")}
<p class='note'>回测，不是持仓，也不是投资建议。所有数字是超额收益（相对三个月国库券），60/40 代理不加杠杆。</p>
"""
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>三重障碍元标签：每日久期保险（G165）</title>
<style>{css}</style>{plotly_script()}
<script>window.MathJax={{tex:{{inlineMath:[['$','$']]}}}};</script><script async src='https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js'></script>
</head><body>{body}
</body></html>
"""
    (HERE / "2026-12-19_IDEA-103_三重障碍判持有_回测.html").write_text(page)
    print(
        "wrote", HERE / "2026-12-19_IDEA-103_三重障碍判持有_回测.html", len(page) // 1024, "KB"
    )


N_ROT = 200

if __name__ == "__main__":
    main()
