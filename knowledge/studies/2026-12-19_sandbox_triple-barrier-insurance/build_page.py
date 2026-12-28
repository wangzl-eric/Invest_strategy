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
from knowledge.shared.table_fold import short

HERE = Path(__file__).resolve().parent
R = HERE / "results"
EP = ("2008-09-01", "2009-03-31")
FEAT_CN = {"corr_sb": "股债 63 天相关", "eq_dd": "股市从 1 年高点跌了多少", "eq_vol": "股市 21 天波动", "z12": "12 个月趋势的强度",
           "z1": "1 个月趋势的强度", "y10": "十年期收益率水平", "dy63": "十年期收益率 63 天变化", "slope": "十年期减三个月国库券",
           "usdjpy63": "美元兑日元 63 天变化", "jgb_d3": "日本十年期国债收益率 3 个月变化"}  # fmt: skip
BAR_CN = {"1": "上", "-1": "下", "0": "到期"}
RULE_CN = {
    "logistic_filter": "逻辑回归，只决定拿不拿",
    "logistic_size": "加逻辑回归，决定拿多少",
    "hgb_filter": "树模型，只决定拿不拿",
    "hgb_size": "加树模型，决定拿多少",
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
    books = [("plain", "什么都不做", "#7f7f7f"), ("M110", "每日保险", "#2ca02c"),
             ("logistic_filter", "每日保险加逻辑回归", "#1f77b4"), ("hgb_filter", "每日保险加树模型", "#d62728")]  # fmt: skip
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08, row_heights=[0.6, 0.4],
                        subplot_titles=["60/40 的净值（2008-08-29 收盘 = 100，扣成本）",
                                        "国债拿不拿（蓝 = 拿着，灰 = 空着；模型只能把蓝变灰，不能把灰变蓝）"])  # fmt: skip
    for c, n, col in books:
        g = (1 + px[c].loc[base : EP[1]]).cumprod()
        g = g / g.loc[base] * 100
        fig.add_trace(go.Scatter(x=cal, y=g.reindex(sess).reindex(cal), mode="lines+markers", marker={"size": 4}, line={"color": col},
                                 name=n, connectgaps=False, hovertemplate=n + "<br>%{x|%Y-%m-%d %a}：%{y:.1f}"), 1, 1)  # fmt: skip
    rows = [
        ("M110", "每日保险"),
        ("logistic_filter", "加逻辑回归"),
        ("hgb_filter", "加树模型"),
    ]
    z = np.array([pos[c].reindex(sess).reindex(cal).to_numpy() for c, _ in rows])
    fig.add_trace(go.Heatmap(x=cal, y=[n for _, n in rows], z=z, zmin=0, zmax=1, showscale=False, xgap=1, ygap=2,
                             colorscale=[[0, "#cfcfcf"], [1, "#2f6fd0"]], hovertemplate="%{y}<br>%{x|%Y-%m-%d %a}：x = %{z}<extra></extra>"), 2, 1)  # fmt: skip
    shapes = [dict(type="rect", xref="x", yref="paper", x0=d - pd.Timedelta(hours=12), x1=d + pd.Timedelta(hours=12), y0=0, y1=1,
                   fillcolor="white", line={"width": 0}, layer="above", opacity=0.55) for d in closed]  # fmt: skip
    fig.update_layout(height=640, shapes=shapes, plot_bgcolor="#f7f7f7", legend={"orientation": "h", "y": -0.12},
                      margin={"t": 70, "l": 60, "r": 20, "b": 90},
                      title={"text": "图 2 · 2008-09-01 至 2009-03-31，每天",
                             "font": {"size": 13}})  # fmt: skip
    fig.update_xaxes(
        tickformat="%m-%d<br>%a", dtick=7 * 24 * 3600 * 1000, tick0="2008-09-01"
    )
    foot = (f"来源：FRED（十年期构造）、Ken French 每日 Mkt−RF；{made[:10]} 生成。每个概率都来自没见过那段时间的模型。"
            "换一次仓扣 2 个基点，下一个交易日生效。休市日留白。")  # fmt: skip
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
    best_l, best_h = (
        max((x for x in filt if x[1] == r), key=lambda t: t[2]["calmar"])
        for r in ("logistic_filter", "hgb_filter")
    )

    def rng_k(xs, k):
        return min(x[2][k] for x in xs), max(x[2][k] for x in xs)

    def rng_cal(xs):
        return rng_k(xs, "calmar")

    def rng_w(xs):
        v = [x[2]["windows"]["2008"]["ret"] for x in xs]
        return min(v), max(v)

    fc = rng_cal(filt)
    f00, f08 = rng_k(filt, "dd_2000_09"), rng_w(filt)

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
        "M110": BookSpec("M-110 60/40 + 每日保险 A", "12 个月和 1 个月的趋势都向上才拿国债，每天决定", "#2ca02c", excess=True,
                         holds="股票、十年期国债", differs="没有模型"),
        "logistic_filter": BookSpec("M-120 + 逻辑回归过滤", "每日保险说拿着时，再问模型：这次拿着会赚吗？概率排在过去最低的三成就不拿",
                                    "#1f77b4", main=True, excess=True, holds="股票、十年期国债", differs="模型只能让它少拿，不能多拿"),
        "hgb_filter": BookSpec("M-121 + 树模型过滤", "同上，模型换成浅层梯度提升树", "#d62728", excess=True,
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
                    element_id="c1", fig_label="图 1", table_label="表 2",
                    caption="1963-02 至 2021-12。收益是比三个月国库券多赚的部分，扣成本（换一次仓 2 个基点）。最下面一格是加逻辑回归以后的仓位："
                            "股票 60%，国债最多 40%。每个概率都来自没见过那段时间的模型，但训练用到了后面的年份，所以这不是逐年向前的回测。")  # fmt: skip

    t_src = tbl(["数字", "种类", "生成时间", "数据到"], [
        ["计划", "看到任何结果之前写定", "2026-12-19 00:05:06", "—"],
        ["机会和答案（表 6）", "新运行", t_of.get("stage_A", ""), "2021-12-31"],
        ["模型的成绩（表 3、4、6）", "新运行，不算试验", t_of.get("stage_B", ""), "2021-12-31"],
        ["放回组合（表 7–9、图 1、图 2）", "新运行，不算试验", t_of.get("stage_C", ""), "2021-12-31"],
        ["亏在哪些天（表 10）", "新运行，描述", t_of.get("diagnose", ""), "2021-12-31"],
        ["美国十年期和三个月国库券、美元兑日元、日本十年期（FRED：DGS10、DTB3、DEXJPUS、IRLTLT01JPM156N）", "数据，按当时能看到的日期（日本国债晚 45 天）", "—", "2021-12-31"],
        ["Ken French 每日 Mkt−RF", "数据（核对过，有几处小问题，不影响结论）", "—", "2021-12-31"],
    ], "表 11 · 每个数字从哪来、什么时候做的")  # fmt: skip

    t_A = tbl(["项目", "数值"], [
        ["一共多少次机会", f"{A['labelled']}，第一个 {A['first']}"],
        ["每十年多少次", "、".join(f"{k}s {v}" for k, v in A["per_decade"].items())],
        ["先碰到哪条线（上 = 止盈，下 = 止损）", "、".join(f"{BAR_CN[k]} {v:.0%}" for k, v in A["barrier_share"].items())],
        ["拿着赚钱的比例，按十年", "、".join(f"{k}s {v:.0%}" for k, v in A["meta_by_decade"].items())],
        ["拿多少天（中位数）", f"{A['held_median']:.0f} 天"],
        ["重叠程度 / 相当于多少次独立的机会", f"{A['uniqueness_mean']:.2f} / {A['ess']:.0f}"],
        ["猜对的本事要多高才看得出来", f"{B['auc_se_at_0.5']:.3f} 是误差的大小，要到约 {0.5 + 2 * B['auc_se_at_0.5']:.2f} 才算"],
    ], "表 6 · 有多少次机会，结果怎么样（止盈止损 1 倍，最多拿 21 天）")  # fmt: skip

    t_B = short(
        tbl(
            [
                "模型",
                "猜对的本事：见过的数据",
                "猜对的本事：没见过的数据",
                "打乱答案后的范围",
                "随机价格",
                "F1",
                "F1（永远说会赚）",
                "概率误差",
                "概率误差（只报平均）",
            ],
            [
                [
                    n,
                    f"{m['auc_in']:.3f}",
                    f"<b>{m['auc_oos']:.3f}</b>",
                    f"{m['shuffle_q025']:.3f}–{m['shuffle_q975']:.3f}（均值 {m['shuffle_mean']:.3f}）",
                    f"{B['random_price'][k]['mean']:.3f}（{B['random_price'][k]['q025']:.3f}–{B['random_price'][k]['q975']:.3f}）",
                    f"{m['f1_oos']:.3f}",
                    f"{m['f1_always_1']:.3f}",
                    f"{m['brier_oos']:.4f}",
                    f"{m['brier_base_rate']:.4f}",
                ]
                for k, n, m in (("logistic", "逻辑回归", lg), ("hgb", "树模型", hg))
            ],
            "表 3 · 模型猜得准不准：见过的数据和没见过的数据并排",
            f"看第二、三列：0.50 是瞎猜。树模型在见过的数据上好很多，没见过的就掉下来，是学过头了。F1 是“说会赚的里猜对多少”和“真赚的里猜中多少”的折中，越高越好；两个模型都不如永远说会赚。打乱答案 {50} 次、随机价格 {B['random_price']['logistic']['draws']} 次（把十年期的日收益打乱顺序，其余全部重算）。"
            "（这类对照 2026-12-20 起不再用，只留作记录。）",
        ),
        [0, 1, 2, 5, 6],
    )

    imp_rows = [[FEAT_CN[c], f"{B['importance']['logistic'][c]:+.3f}", f"{B['importance_shuffled']['logistic'][c]:+.3f}",
                 f"{B['importance']['hgb'][c]:+.3f}", f"{B['importance_shuffled']['hgb'][c]:+.3f}"] for c in B["importance"]["logistic"]]  # fmt: skip
    t_imp = tbl(["线索", "逻辑回归：少了它差多少", "同上，打乱答案时", "树模型：少了它差多少", "同上，打乱答案时"], imp_rows,
                "表 4 · 哪条线索有用：把它打乱，猜对的本事掉多少",
                "打乱答案那一列是碰巧的大小，比它大很多才算。两种模型都排在前面的只有收益率水平和长短期利差。")  # fmt: skip
    sb = B["sub_1990"]
    t_sub = tbl(["1990 年以后的机会", "多少次", "逻辑回归猜对的本事", "树模型猜对的本事"],
                [["只用 8 条基本线索", sb["core"]["events"], f"{sb['core']['logistic']['auc_oos']:.3f}", f"{sb['core']['hgb']['auc_oos']:.3f}"],
                 ["加上美元兑日元和日本国债", sb["ext"]["events"], f"{sb['ext']['logistic']['auc_oos']:.3f}", f"{sb['ext']['hgb']['auc_oos']:.3f}"]],
                "表 5 · 加上美元兑日元和日本国债有没有用（日本国债从 1989 年才有）",
                "加了这两个之后两个模型都更差：没有帮助。")  # fmt: skip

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
            out.append(f"{n['calmar']:.3f}")
        out.append(
            f"{c['rotation_null']['calmar_median']:.3f} / {c['rotation_null']['calmar_q95']:.3f}"
        )
        return out

    t_nb = short(
        tbl(
            [
                "止盈止损几倍 · 最多拿几天",
                "拿着赚钱的比例",
                "猜对的本事：逻辑回归",
                "猜对的本事：树模型",
                "卡玛：逻辑回归",
                "卡玛：树模型",
                "卡玛：逻辑回归决定拿多少",
                "随机对照的卡玛：中位 / 95%",
            ],
            [cell_row(k) for k in Cc["cells"]],
            f"表 7 · 换 9 种设定，卡玛是多少（扣成本）。对比：每日保险 {m110['calmar']:.3f}；"
            f"什么都不做 {pl['calmar']:.3f}",
            f"18 个版本里，2000–09 年最深跌都在 {pc(f00[0])} 到 {pc(f00[1])}，2008 年都在 {pc(f08[0])} 到 {pc(f08[1])}，没有一个比每日保险好很多。随机对照（2026-12-20 起不再用，只留作记录）：把逻辑回归“拿 / 不拿”的顺序整体挪一个随机位置，{N_ROT} 次，每次记 9 种设定里最好的那个：95% 分位 {luck['q95']:.3f}，"
            f"中位数 {luck['median']:.3f}。逻辑回归真实最好的是 {best_l[2]['calmar']:.3f}（{best_l[0].replace('x', ' 倍 · ')} 天），随机也能到。"
            f"树模型最好的 {best_h[2]['calmar']:.3f}（{best_h[0].replace('x', ' 倍 · ')} 天）略高于 {luck['q95']:.3f}，但树模型没有单独做这个对照。",
        ),
        [0, 1, 2, 3, 4, 5],
    )

    def st(n, m, extra=""):
        return [n, f"{m['sharpe']:.3f}", f"{m['calmar']:.3f}", pc(m["max_dd"]), pc(m["dd_1968_74"]), pc(m["dd_2000_09"]), pc(m["windows"]["2008"]["ret"]),
                f"{m['1982-2021']['calmar']:.3f}", f"{m.get('diff_t_nw10', 0):+.2f}", f"{m['trading']['switches_per_year']:.1f}" + extra]  # fmt: skip

    t_st = short(
        tbl(
            [
                "做法",
                "夏普",
                "卡玛",
                "最大回撤",
                "1968–74 最深跌",
                "2000–09 最深跌",
                "2008 年",
                "1982–2021 卡玛",
                "比什么都不做多赚的 t",
                "每年换仓",
            ],
            [
                st("什么都不做", pl),
                st("每日保险", m110),
                st("加逻辑回归，只决定拿不拿", lf),
                st("加树模型，只决定拿不拿", hf),
                st("加逻辑回归，决定拿多少", base["logistic_size"]["net"]),
                st("加树模型，决定拿多少", base["hgb_size"]["net"]),
            ],
            "表 8 · 放回 60/40 以后（止盈止损 1 倍，最多拿 21 天，扣成本）",
            f"成本加倍：逻辑回归卡玛 {base['logistic_filter']['net2x']['calmar']:.3f}，树模型 {base['hgb_filter']['net2x']['calmar']:.3f}；不扣成本：{base['logistic_filter']['gross']['calmar']:.3f}、{base['hgb_filter']['gross']['calmar']:.3f}。"
            f"本页 60/40 从 1963-02-01 算起，所以什么都不做的卡玛是 {pl['calmar']:.3f}（另一份报告从 1963-01-02 算起，是 0.112；每天的收益完全一样）。表 8 没有调到同样波动，几行的风险不一样大；比好坏只看夏普。同样波动的比较在页首的图。",
        ),
        [0, 1, 2, 3, 4, 5, 6],
    )

    W = {"1968-74": "1968–74", "2000-09": "2000–09", "2008": "2008 全年"}
    t_dg = tbl(["时期", "每日保险空仓的天数比例", "空仓那些天，国债一共涨了", "拿着那些天，一共涨了", "逻辑回归又多空了几天（那几天国债涨跌）", "树模型同上"],
               [[W[w], f"{v['share_flat']:.0%}", pc(v["bond_sum_on_flat_days"]), pc(v["bond_sum_on_held_days"]),
                 f"{v['logistic_filter_cut_days']}（{pc(v['logistic_filter_bond_sum_on_cut_days'])}）", f"{v['hgb_filter_cut_days']}（{pc(v['hgb_filter_bond_sum_on_cut_days'])}）"] for w, v in dg.items()],
               "表 10 · 钱是在哪些天输掉的（十年期国债每天比国库券多赚的部分，简单相加）",
               "每日保险在 2000–09 和 2008 年比什么都不做差，差在空仓的那些天国债在涨。模型只能把“拿着”改成“空着”，所以碰不到这部分。")  # fmt: skip
    wins = [
        ("1968-74", "1968-11-29", "1974-10-03"),
        ("2000-09", "2000-03-24", "2009-03-09"),
        ("2008", "2008-01-01", "2008-12-31"),
    ]

    def wv(c, a, b):
        s = px[c].loc[a:b]
        e = (1 + s).cumprod()
        return f"{pc(float(e.iloc[-1] - 1))}（{pc(float((e / e.cummax() - 1).min()))}）"

    t_case = tbl(["时期", "什么都不做", "每日保险", "加逻辑回归", "加树模型"],
                 [[W[w], *(wv(c, a, b) for c in ("plain", "M110", "logistic_filter", "hgb_filter"))] for w, a, b in wins],
                 "表 9 · 三段时间里各赚多少（括号里是最深跌），扣成本")  # fmt: skip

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
    body = f"""
<h1>用机器学习判断“这次该不该拿国债”，能少亏吗？不能（IDEA-103）</h1>
<p class='note'>2026-12-19 · 美国 1963–2021 年 · 你要求用三重障碍法试一次。</p>
<div class='verdict'><p><b>不能。它只能让你少拿国债，可是亏钱恰恰亏在“该拿着的时候空着”。</b></p>
<p>底子是一条每日规则：国债 12 个月和 1 个月的趋势都向上才拿国债。模型在规则说“拿着”时再问一句：这次拿着会赚吗？不像会赚就不拿。</p>
<p>模型猜对的本事只比瞎猜好一点：0.56 到 0.57，瞎猜是 0.50。它主要认出了“哪个年代”，没认出危机。</p>
<p>2000–09 年，每日规则有 {dg['2000-09']['share_flat']:.0%} 的天数空着国债，那些天国债一共涨了 {pc(dg['2000-09']['bond_sum_on_flat_days'])[1:]}；2008 年空着 {dg['2008']['share_flat']:.0%}，那些天涨了 {pc(dg['2008']['bond_sum_on_flat_days'])[1:]}（表 10）。模型碰不到这些天。18 个版本的卡玛在 {fc[0]:.3f} 到 {fc[1]:.3f}，没有模型是 {m110['calmar']:.3f}，什么都不做是 {pl['calmar']:.3f}。</p>
<p class='note'>这条规则和要看的三段时间都是看过同一段数据之后定的，所以这里没有一个数字能算证据。</p></div>
<h2>1. 收益曲线</h2>
{books_table(specs, "表 1")}
{c1}
<h2>2. 模型猜得准不准</h2>
<p>“猜对的本事”是这样量的：随便拿一次赚钱的机会和一次不赚钱的机会，模型给前者更高概率的比例。0.50 就是瞎猜，1 是全对。</p>
{t_B}
{t_imp}
{t_sub}
<details><summary>三个指标的公式和符号</summary>
<p class='cap'>公式 3 · 三个指标</p>
<div class='formula'>$$\\text{{AUC}}=\\Pr\\left(p_i>p_j\\mid y_i=1,\\ y_j=0\\right),\\qquad \\text{{F1}}=\\frac{{2\\cdot\\text{{精确率}}\\cdot\\text{{召回率}}}}{{\\text{{精确率}}+\\text{{召回率}}}},\\qquad \\text{{Brier}}=\\frac1n\\sum_i (p_i-y_i)^2$$</div>
{n_auc}
</details>
<h2>3. 怎么做的</h2>
<ul>
<li>规则拿着国债的日子里，国债涨跌累计超过平时两倍的日子才算一次机会；每次刚开始拿也算一次。</li>
<li>每次机会画三条线：上面止盈，下面止损，右边到期。先碰到哪条算哪条，最后赚钱就记 1。</li>
<li>两个模型（逻辑回归和浅层树）用 8 条事先写定的线索去猜会不会赚。</li>
<li>按日期分成 5 段，每段的概率都来自没见过它的模型；前后重叠的日子去掉。</li>
<li>概率排在过去最低的三成就不拿，再放回 60/40，和没有模型时比。</li>
</ul>
<p>止盈止损在平常一个月的波动处，日波动 0.4% 时大约 ±1.8%。很多机会的时间互相重叠，{A['labelled']} 次只相当于约 {A['ess']:.0f} 次独立的。</p>
{t_A}
<p><b>一个真实例子（2008-10-22 的事件）：</b>那天股票和国债过去 63 天的相关是 {ex['corr_sb']:.2f}、股市从高点跌了 {pc(ex['eq_dd'])[1:]}、股市波动 {ex['eq_vol']:.0%}、12 个月趋势的强度 {ex['z12']:.2f}、1 个月 {ex['z1']:.2f}、
十年期 {ex['y10']:.2f}%、63 天变化 {ex['dy63']:+.2f}、长短期利差 {ex['slope']:.2f}。逻辑回归说赚钱的机会是 {exp_['logistic']:.3f}，高过之前的 30% 分位，所以留着；如果让它决定拿多少，是 {ex_size:.2f}。
每日保险当时拿着国债，所以下一个交易日继续拿。结果是赚的：{int(ex['held'])} 天后碰到上线，赚 {pc(ex['ret'])}。</p>
<details><summary>公式和符号</summary>
<p class='cap'>公式 1 · 三重障碍和元标签</p>
<div class='formula'>$$t_1=\\min\\left\\{{t>\\tau:\\ \\left|\\ln\\frac{{P_t}}{{P_\\tau}}\\right|\\ge k\\,\\sigma_\\tau\\sqrt{{H}}\\right\\}}\\wedge(\\tau+H),\\qquad y_\\tau=\\mathbf{{1}}\\left[\\frac{{P_{{t_1}}}}{{P_\\tau}}-1>0\\right],\\qquad \\text{{权重}}=\\bar u_\\tau$$</div>
{n_lab}
<p class='cap'>公式 2 · 乘数和最终仓位</p>
<div class='formula'>$$m_\\tau^{{\\text{{过滤}}}}=\\mathbf{{1}}\\left[p_\\tau\\ge q^{{0.3}}_{{<\\tau}}\\right],\\qquad m_\\tau^{{\\text{{定仓}}}}=\\max\\left(2N(z)-1,\\,0\\right),\\quad z=\\frac{{p_\\tau-0.5}}{{\\sqrt{{p_\\tau(1-p_\\tau)}}}},\\qquad x_t=x^{{A}}_t\\cdot m_{{\\tau(t)}}$$</div>
{n_pos}
</details>
<h2>4. 换 9 种设定，结论不变</h2>
{t_nb}
<p>猜对的本事每种设定都在 0.54 到 0.60，拿得越久越高；但放回组合以后，每种都和随机的差不多（随机对照只做了逻辑回归）。</p>
<h2>5. 放回组合以后，三段时间各怎么样</h2>
{t_st}
{t_case}
{episode(px, pos, t_of.get('stage_C', ''))}
<p>怎么看图 2：灰的格子（空着国债）三行几乎一样。模型偶尔多空几天（2008 年逻辑回归 {dg['2008']['logistic_filter_cut_days']} 天，树模型 {dg['2008']['hgb_filter_cut_days']} 天），但规则自己空着的那些天（9 月底、10 月中、11 月初、2009 年 1 到 3 月），模型一天也补不回来。</p>
<h2>6. 亏在哪里，该加什么</h2>
{t_dg}
<p>模型有一点点本事，用法却错了地方。规则在 2000–09 和 2008 年的损失来自空着国债的那些天；模型只看“拿着”的时候，天生只能减仓。</p>
<p>而且它的本事来自收益率水平和长短期利差，说的是“利息高的年代拿着更常赚钱”，不是“危机里国债能避险”。</p>
<p>可以试的：反过来，在规则要清仓时问模型“这次清仓能躲过亏损吗”，不能就继续拿着。把握不大。只在“拿着”这一侧加模型，这条路已经排除。</p>
<h2>7. 看到的，没有检验过</h2>
<ul>
<li>拿着赚钱的比例，每个十年差很多（表 6）。模型抓到的可能就是这个年代差异。</li>
<li>最多拿 63 天时猜对的本事最高（0.575–0.595）：拿得越短越像噪声。</li>
<li>树模型在见过的数据上是 0.73，没见过的只有 0.57：独立的机会这么少（约 {A['ess']:.0f} 次），不适合树模型。</li>
</ul>
<h2>8. 接下来</h2>
<p>不再往“拿着”这一侧加模型。“清仓时问模型”没有做，留作想法。用股票和国债是不是一起跌来决定，已经在同一张卡的另一页试过，也不行。</p>
<h2>9. 出处</h2>
<details><summary>每个数字从哪来</summary>{t_src}</details>
<p class='note'>回测，不是持仓，也不是投资建议。所有数字是超额收益（相对三个月国库券），60/40 不加杠杆。</p>
"""
    page = f"""<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>IDEA-103 用机器学习判断这次该不该拿国债</title>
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
