# 2026-12-16: created by researcher session spare-4 (lead goal G141). Builds the owner page from saved outputs only.
"""2026-12-16_IDEA-096_独立信号能否重建底仓_数据探索.html: the base book split into ten signals, the rebuild test and its diagnosis, in Chinese. Refits nothing.

    PYTHONPATH=. python <this folder>/build_page.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs

from knowledge.shared.book_chart import BookSpec, book_chart, etf_labels
from knowledge.shared.table_fold import short

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
TD = 252
PREMIA = {
    "EQ": ["SPY", "IWM", "EFA", "EEM", "EWJ"],
    "TERM": ["SHY", "IEF", "TLT"],
    "TIPS": ["TIP"],
    "CREDIT": ["LQD", "HYG", "EMB"],
    "COMMOD": ["USO", "CPER", "DBA", "GSG"],
    "GOLD": ["GLD", "SLV"],
}
OVER = ["TREND", "STRESS", "VOLT", "DD"]
ORDER = [*PREMIA, *OVER]
TICK = {
    t: f"{t} {v['label']}" for t, v in etf_labels().items()
}  # Chinese names from knowledge/shared/etf_labels.yaml
#: the registry id of each signal's return stream (alpha_research/research/lineage/models.yaml)
MODEL = {
    "EQ": "M-040",
    "TERM": "M-041",
    "TIPS": "M-042",
    "CREDIT": "M-043",
    "COMMOD": "M-044",
    "GOLD": "M-045",
    "TREND": "M-046",
    "STRESS": "M-047",
    "VOLT": "M-048",
    "DD": "M-049",
}

#: the short Chinese name of each signal; the code stays in brackets in table 1 only
NAME = {
    "EQ": "股票",
    "TERM": "国债",
    "TIPS": "通胀保值国债",
    "CREDIT": "信用",
    "COMMOD": "商品",
    "GOLD": "黄金",
    "TREND": "趋势减仓",
    "STRESS": "压力切换",
    "VOLT": "波动调仓",
    "DD": "回撤规则",
}

CN = {
    "EQ": "股票风险溢价（SPY、IWM、EFA、EEM、EWJ）",
    "TERM": "期限溢价（美国国债 SHY、IEF、TLT）",
    "TIPS": "实际利率（通胀保值国债 TIP）",
    "CREDIT": "信用溢价（LQD、HYG、EMB）",
    "COMMOD": "商品期货（原油、铜、农产品、综合商品）",
    "GOLD": "贵金属（黄金、白银）",
    "TREND": "趋势减仓（跌势时减持六个溢价）",
    "STRESS": "压力切换（VIX曲线深度倒挂：信用换国债）",
    "VOLT": "波动率择时（波动高时少持）",
    "DD": "回撤规则（-10%减半，-20%清仓）",
    "recorded": "现在的底仓（风险平价＋趋势，约2.5%波动）",
    "candidate": "候选（股票平均约占本金{stocks}：先按10%来定，压低风险后再整体放大；限额在趋势分数之后，加VIX线）",
    "SPY": "SPY 买入持有",
    "60/40": "60/40（SPY 60% + IEF 40%）",
}
SHORT = {"recorded": "现在的底仓", "candidate": "候选"}
COLORS = {
    "EQ": "#1f77b4",
    "TERM": "#2ca02c",
    "TIPS": "#17becf",
    "CREDIT": "#9467bd",
    "COMMOD": "#8c564b",
    "GOLD": "#bcbd22",
    "TREND": "#d62728",
    "STRESS": "#ff7f0e",
    "VOLT": "#7f7f7f",
    "DD": "#e377c2",
    "recorded": "#000000",
    "candidate": "#d62728",
    "SPY": "#aaaaaa",
    "60/40": "#555555",
}


def pct(x, d=1):
    return (
        "—"
        if x is None or (isinstance(x, float) and not np.isfinite(x))
        else f"{100 * x:.{d}f}%"
    )


def num(x, d=2):
    return (
        "—"
        if x is None or (isinstance(x, float) and not np.isfinite(x))
        else f"{x:.{d}f}"
    )


def table(rows: list[list], head: list[str], tid: str, title: str) -> str:
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for r in rows)
    return f'<div class="tcap" id="{tid}">{title}</div><div class="tw"><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def fig_div(fig: go.Figure, fid: str, title: str, note: str = "") -> str:
    fig.update_layout(
        template="plotly_white",
        font=dict(family="PingFang SC, Microsoft YaHei, sans-serif", size=12),
        margin=dict(l=60, r=20, t=40, b=40),
    )
    js = fig.to_json()
    return (
        f'<div class="fcap" id="{fid}">{title}</div><div id="{fid}_d" class="plot"></div>'
        f'<script>(function(){{var f={js};Plotly.newPlot("{fid}_d",f.data,f.layout,{{responsive:true}});}})();</script>'
        + (f'<div class="note">{note}</div>' if note else "")
    )


def entropy_bets(x: pd.DataFrame) -> float:
    """Effective bets of signals: exp of the entropy of their correlation matrix's eigenvalue shares (signals.eig_view)."""
    lam = np.linalg.eigvalsh(x.dropna().corr().to_numpy())
    share = lam[lam > 0] / lam.sum()
    return float(np.exp(-np.sum(share * np.log(share))))


def trend_timing(f: pd.DataFrame, dia: dict) -> pd.Series:
    """The trend step's timing part, mean of the six premia, as in diagnose.py: the cut minus holding the average score."""
    score = {n: dia["trend_split"][n]["mean_score_notional"] for n in PREMIA}
    return sum(f[f"T|{n}"] - (score[n] - 1) * f[n] for n in PREMIA) / len(PREMIA)


def main() -> None:
    dec = json.loads((RES / "decomposition.json").read_text())
    dia = json.loads((RES / "diagnosis.json").read_text())
    f = pd.read_csv(RES / "daily.csv.gz", index_col="date", parse_dates=True)
    sup = pd.read_csv(RES / "supported.csv.gz", index_col="date", parse_dates=True)
    pos = pd.read_csv(RES / "positions.csv.gz", parse_dates=["date"])
    bw = pd.read_csv(
        RES / "book_weights.csv.gz", index_col=[0, 1], parse_dates=["date"]
    )
    c = dec["info"]["c"]
    st = dec["signals"]
    rb = dec["rebuild"]
    sr = dia["supported_rebuild"]
    pca = dec["pca"]
    w0, w1 = dec["window"]
    # numbers of limit_check.py (saved series, 2026-12-27): shares held, trend scores, the 1.5x limit
    chk = json.loads(
        (
            HERE.parent / "2026-12-16_eda_modular-book/results/limit_check.json"
        ).read_text()
    )
    lim, score = chk["limit"], chk["trend_score"]
    CN["candidate"] = CN["candidate"].format(
        stocks=pct(chk["candidate_held"]["stocks_mean"], 0)
    )

    # ---------------------------------------------------------------- figure 1: growth charts (knowledge.shared.book_chart, G139)
    ref = {
        "SPY": BookSpec(
            "M-002 标普500 买入持有", "SPY 买入持有，不调波动", "#8c8c8c", dash="dash", holds="SPY"
        ),
        "60/40": BookSpec(
            "M-001 60/40 股债",
            "SPY 60%、IEF 40%，月末再平衡",
            "#555555",
            dash="dot",
            holds="SPY、IEF",
        ),
    }
    book_spec = {
        "recorded": BookSpec(
            "M-010 旧底仓（风险平价＋趋势）",
            "rp_trend_book_v1：18 只 ETF 分五组，组内波动倒数、组间等风险，趋势减仓，回撤分级",
            "#000000",
            main=True,
            holds="18 只 ETF",
            differs="主账",
        ),
        "candidate": BookSpec(
            "M-030 底仓加 VIX 线（候选底仓）",
            "候选：其余按配置器×3.66，股票 1/σ，趋势减仓、25% 单只和 1.5 倍总仓位上限在分数之后，VIX 深度倒挂线，回撤分级",
            "#d62728",
            main=True,
            holds="18 只 ETF",
            differs="主账",
        ),
    }
    rebuilds = {
        "plan": (
            "M-052 信号的预先登记重建（按计划拼的，不达标）",
            "十个信号乘账本规则算出的常数再相加（含波动率择时，压力切换作用在全部信用上）",
            "#1f77b4",
            "dot",
        ),
        "supported": ("诊断后的重建（溢价＋趋势）", "事后：六个溢价＋趋势减仓，按账本自己的平均仓位", "#2ca02c", "dash"),
    }

    def book_fig(b: str, eid: str, label: str, first: bool) -> str:
        sup_name = (
            ("M-054 " if b == "candidate" else "M-053 ")
            + rebuilds["supported"][0]
            + ("＋压力切换" if b == "candidate" else "")
        )
        specs = {
            b: book_spec[b],
            "plan": BookSpec(
                rebuilds["plan"][0],
                rebuilds["plan"][1],
                rebuilds["plan"][2],
                dash="dot",
                differs="重建，不是账本",
            ),
            "supported": BookSpec(
                sup_name,
                rebuilds["supported"][1],
                rebuilds["supported"][2],
                dash="dash",
                differs="重建，不是账本（事后）",
            ),
            **ref,
        }
        for s in specs.values():
            s.excess = True  # returns above cash already
        rets = pd.DataFrame(
            {
                b: f[b],
                "plan": f[f"{b}_rebuilt"],
                "supported": sup[f"{b}_supported"].reindex(f.index),
                "SPY": f["SPY"],
                "60/40": f["60/40"],
            }
        )
        return book_chart(
            rets,
            specs,
            holdings=bw.loc[b] * 100.0,
            holdings_book=b,
            element_id=eid,
            fig_label=label,
            table_label=f"{label} 附表",
            include_style=first,
            caption=f"{book_spec[b].name}和它的两个重建：超过现金的收益，每日；" "下方持仓是月末目标（% 资本），次日开盘成交",
        )

    sig_spec = {
        k: BookSpec(
            f"{MODEL[k]} {CN[k]}",
            ("收益来源，调到每年10%波动" if k in PREMIA else "风险覆盖，作用在10%波动的溢价上"),
            COLORS[k],
        )
        for k in ORDER
    }
    for s in (*sig_spec.values(), *ref.values()):
        s.excess = True  # returns above cash already
    f1 = (
        book_fig("recorded", "bc1a", "图 1a", True)
        + book_fig("candidate", "bc1b", "图 1b", False)
        + book_chart(
            pd.DataFrame(
                {**{k: f[k] for k in PREMIA}, "SPY": f["SPY"], "60/40": f["60/40"]}
            ),
            {**{k: sig_spec[k] for k in PREMIA}, **ref},
            element_id="bc1c",
            fig_label="图 1c",
            table_label="图 1c 附表",
            include_style=False,
            caption="六个收益来源（溢价）：超过现金的收益，每个调到训练期每年10%波动；纯收益流，不画持仓",
        )
        + book_chart(
            pd.DataFrame({k: f[k] for k in OVER}),
            {k: sig_spec[k] for k in OVER},
            element_id="bc1d",
            fig_label="图 1d",
            table_label="图 1d 附表",
            include_style=False,
            caption="四个风险覆盖：“加上这条规则”减“不加”的日收益，作用在10%波动的溢价上；纯收益流，不画持仓",
        )
        + "<p><b>同样波动下：</b>原样看标普涨得最多，那是因为它波动大。调到同样 10% 波动后，图 1a、1c 里 60/40 最好（1 元变 3.01 元，标普 2.25 元）；图 1b 里最好的是诊断后的重建（3.16 元），不过它是看过结果才定的，只能参考。</p>"
    )

    # ---------------------------------------------------------------- tables
    thesis = {
        "EQ": f"持股者承担衰退和崩盘时的损失，扛不住的人付钱给扛得住的人。训练期在10%波动下每年超额 {pct(st['EQ']['excess'])}，2008 年 {pct(st['EQ']['2008'])}。",
        "TERM": f"持有久期承担利率上升和通胀的风险；2006-2021 收益率一路下行，又是股灾时的避险资产。每年 {pct(st['TERM']['excess'])}，2008 年 {pct(st['TERM']['2008'])}，这个窗口偏顺风。",
        "TIPS": f"实际利率久期加通胀保护，实际利率下行或通胀预期上升时赚钱。每年 {pct(st['TIPS']['excess'])}，但和期限溢价相关 {num(dec['corr']['all']['TERM']['TIPS'])}，大半是同一个赌注。",
        "CREDIT": f"违约和流动性风险在衰退时兑现，受资本约束的银行和保险在最差时卖出。每年 {pct(st['CREDIT']['excess'])}，2008-09 到 11 月 {pct(st['CREDIT']['2008-09 to 2008-11'])}。",
        "COMMOD": f"替生产者承担价格风险（对冲压力），主要靠展期收益。训练期每年 {pct(st['COMMOD']['excess'])}，最深回撤 {pct(st['COMMOD']['max_dd'])}：长期贡献最弱，和文献一致。",
        "GOLD": f"不是现金流溢价，是实际利率下行、美元走弱或系统受疑时的对冲资产。每年 {pct(st['GOLD']['excess'])}，金价从约640涨到约1800美元（2006 年 8 月到 2021 年底），算窗口运气，不算溢价。",
        "TREND": f"卖出已经跌了几个月的东西（时间序列动量），代价是错过一部分反弹。照计划的写法它每年 {pct(st['TREND']['excess'])}，其中大部分是“平均只持有约{pct(score['mean_of_six'], 0)}的溢价”（最少的商品约{pct(score['lowest'], 0)}，最多的国债约{pct(score['highest'], 0)}；按旧底仓自己的仓位加权是约{pct(score['by_book_size'], 0)}），择时部分夏普只有 {num(dia['trend_split']['TREND timing, mean of six']['sharpe'])}，但 2008 年 +{pct(dia['trend_split']['TREND timing, mean of six']['2008'])}。",
        "STRESS": f"VIX曲线深度倒挂时信用和国债会分道扬镳几周，规则卖掉被迫卖出的资产、买进被抢购的资产。只在 {pct(st['STRESS']['active_days'], 0)} 的交易日有仓位，2008 年 {pct(st['STRESS']['2008'])}，2020-03 {pct(st['STRESS']['2020-03'])}。",
        "VOLT": f"波动会聚集而期望收益跟不上，所以波动高时少持应该提高单位风险收益。训练期这个版本每年 {pct(st['VOLT']['excess'])}（夏普 {num(st['VOLT']['sharpe'])}），没有体现文献里的好处。",
        "DD": f"止损只在亏损会延续时才赚钱。在10%波动的溢价组合上它每年 {pct(st['DD']['excess'])}，左尾更短但付了反弹的钱（2020-03 {pct(st['DD']['2020-03'])}）。",
    }
    kind = {**{k: "收益来源（相加）" for k in PREMIA}, **{k: "风险覆盖（相乘）" for k in OVER}}
    t1 = [[f"<b>{NAME[k]}</b>（{k}）", CN[k], kind[k], thesis[k]] for k in ORDER]
    t2 = []
    for k in [*ORDER, "recorded", "candidate"]:
        x = st[k] if k in st else dec["books"][k]
        t2.append(
            [
                CN[k],
                pct(x["excess"]),
                pct(x["vol"]),
                num(x["sharpe"]),
                pct(x["max_dd"]),
                num(x["calmar"]),
                num(x["skew_monthly"]),
                pct(x["worst_month"]),
                num(x["beta_spy"]),
                num(x["beta_6040"]),
                pct(x["2008"]),
                pct(x["2008-09 to 2008-11"]),
                pct(x["2015-08"]),
                pct(x["2018 Q4"]),
                pct(x["2020-03"]),
            ]
        )
    pair_text = {
        (
            "TERM",
            "TIPS",
        ): "同一个赌注：实际利率久期。建议合并成一个“久期”信号，或把 TIP 对国债正交化，只留盈亏平衡通胀那一部分（正交后夏普见右）。",
        ("CREDIT", "STRESS"): "机械关系：压力切换就是在警报期卖信用，不是同一个溢价。保留为作用在信用上的覆盖。",
        ("EQ", "TREND"): "机械关系：照计划写法，趋势＝“卖掉被减的那部分溢价”，所以和溢价负相关。建议把趋势写成纯择时部分（见第 8 节）。",
        ("CREDIT", "TREND"): "同上：趋势减仓里信用占比大。",
        ("COMMOD", "TREND"): "同上：商品平均只持有约20%，趋势减仓的空头部分主要在商品。",
        ("GOLD", "TREND"): "同上。",
    }
    t3 = [
        [
            f"{NAME[p['first']]} 与 {NAME[p['second']]}",
            num(p["corr"]),
            num(p["orthogonal"]["sharpe"]),
            pct(p["orthogonal"]["excess"]),
            pair_text.get((p["first"], p["second"]), ""),
        ]
        for p in dec["pairs"]
    ]
    lo = pd.DataFrame(pca["loadings"])
    reading = [
        "风险偏好轴：所有溢价一边，趋势／压力切换在另一边（“持有风险” 对 “保险”）",
        "利率轴：国债和TIP 对 股票和商品（避险久期 对 增长资产）",
        "实物资产轴：黄金、商品和压力切换 对 信用和波动择时",
        "回撤规则和波动择时自成一轴（两种按亏损／波动减仓的规则）",
        "回撤规则与波动择时的另一组合（剩余的覆盖规则）",
    ]
    t4 = [
        [
            f"PC{i + 1}",
            pct(pca["share"][i]),
            pct(pca["cumulative"][i]),
            "、".join(
                f"{NAME[k]} {lo.loc[k, f'PC{i + 1}']:+.2f}"
                for k in lo[f"PC{i + 1}"].abs().sort_values(ascending=False).index[:4]
            ),
            reading[i],
        ]
        for i in range(5)
    ]
    t5 = []
    for b in ("recorded", "candidate"):
        r = rb[b]
        t5.append(
            [
                CN[b],
                "计划的重建（预先定的规则）",
                num(r["r2_daily"]),
                num(r["r2_monthly"]),
                pct(r["tracking_error"]),
                f"{pct(r['residual_mean'], 2)}（账本 {pct(r['book_mean'], 2)}）",
                "<b>不达标</b>",
            ]
        )
        s = sr[b]
        ok = s["r2_daily"] >= 0.9 and abs(s["residual_mean_share"]) <= 0.25
        t5.append(
            [
                CN[b],
                "诊断后的重建（事后）",
                num(s["r2_daily"]),
                num(s["r2_monthly"]),
                pct(s["tracking_error"]),
                f"{pct(s['attribution']['residual']['mean'], 2)}（占账本 {pct(s['residual_mean_share'], 0)}）",
                "达到同一条线（事后，不改结论）" if ok else "还是不达标：重建里没有限额",
            ]
        )
    t6 = []
    for b in ("recorded", "candidate"):
        a = sr[b]["attribution"]
        for k, v in a.items():
            t6.append(
                [
                    CN[b] if k == "EQ" else "",
                    CN.get(k, "残差（账本减重建，对不上的部分）"),
                    pct(v["mean"], 2),
                    pct(v["share_of_mean"], 0),
                    pct(v["share_of_variance"], 0),
                ]
            )
    t7 = []
    for b in ("recorded", "candidate"):
        g = dec["regression"][b]
        coef = g["no_const"]["coef"]
        t7.append(
            [
                CN[b],
                num(g["no_const"]["r2"]),
                num(g["const"]["r2"]),
                f"{pct(g['const']['coef']['const'] * TD, 2)}（t={num(g['const']['t']['const'], 1)}）",
                "，".join(f"{NAME[k]} {coef[k]:.2f}" for k in ORDER),
                num(g["no_const"]["unexplained"]["sharpe"]),
                pct(g["no_const"]["unexplained"]["max_dd"]),
            ]
        )
    lad = dia["candidate_ladder"]
    names_lad = {
        "no limit": "无任何限额",
        "stocks at most 40% of the risk": "＋股票不超过风险的40%",
        "and 25% per ETF": "＋单只ETF不超过25%",
        "and 1.5 times the capital": "＋总仓位不超过1.5倍",
        "and half at -10%, out at -20%": "＋回撤规则（＝候选）",
    }
    t8 = [
        [
            names_lad[k],
            num(v["r2_daily_vs_rebuild"]),
            num(v["r2_without_stress"]),
            num(v["r2_stress_on_scored_credit"]),
            pct(v["book_mean"]),
            num(v["gross_mean"]),
        ]
        for k, v in lad.items()
    ]
    # what the last three limits take from the book, and how much of the residual is there before them (G302)
    capped = lad["stocks at most 40% of the risk"]["book_mean"]
    last = lad["and half at -10%, out at -20%"]["book_mean"]
    gap = sr["candidate"]["attribution"]["residual"]["mean"]
    if not gap < last - capped < 0:
        raise SystemExit("the limits take more than the whole residual")
    corrections = [
        [
            "账本层面的波动目标",
            "现在的底仓：k=min(10%/预测波动, 1.5/总仓位)，1.5倍总仓位一直是约束，所以实际是“总仓位目标”，趋势减仓后只剩约2.5%波动。候选：<b>没有</b>随时间变的账本波动目标，只乘一个常数 K=3.66。",
        ],
        ["限额在趋势分数之后", "只对候选成立；现在的底仓是<b>先</b>限额（25%单只）再乘趋势分数。"],
        [
            "VIX/VIX3M ≥1.10 时信用换IEF 20天",
            "只在候选里，现在的底仓没有。准确规则：先有一个收盘 ≥1（警报之间隔21个交易日），10个交易日内第一次 ≥1.10 时触发，持续20天；买入的IEF与卖出的信用63日波动相同；2008-06-06 起。",
        ],
        [
            "月末再平衡，25%交易带",
            "训练期回测<b>没有</b>交易带：月末目标按固定权重持有到下个月末。25%交易带是筛选和逐笔回放时的设置，这里只出现在周度调仓的变体中。",
        ],
        [
            "扣除基准测算的分ETF成本",
            "基准（bench）用的是复核的统一成本模型：IBKR Tiered（10万美元）+ 每边5bp，不是规则集3的分ETF成本表。本研究用同一模型，以便重建一一对应。",
        ],
        ["趋势分数跌势时减仓", "对，而且是部分减仓：弱上涨时分数在0到1之间，也会减。平均下来股票只持有约41%，商品约20%。"],
    ]

    # ---------------------------------------------------------------- figures
    def heat(m: dict, title: str):
        x = pd.DataFrame(m).loc[ORDER, ORDER]
        return go.Heatmap(
            z=x.values,
            x=[NAME[k] for k in ORDER],
            y=[NAME[k] for k in ORDER],
            zmin=-1,
            zmax=1,
            colorscale="RdBu",
            reversescale=True,
            text=np.round(x.values, 2),
            texttemplate="%{text}",
            hovertemplate="%{y} 与 %{x}：%{z:.2f}<extra></extra>",
            name=title,
        )

    views = [
        ("all", "全训练期"),
        ("high_vol|on", "VIX>25 的日子"),
        ("high_vol|off", "其余日子"),
        ("equity_drawdown|on", "SPY 距一年高点跌超10%"),
        ("equity_drawdown|off", "其余（SPY）"),
    ]
    f2 = go.Figure([heat(dec["corr"][k], n) for k, n in views])
    for i, tr_ in enumerate(f2.data):
        tr_.visible = i == 0
    f2.update_layout(
        height=560,
        yaxis=dict(autorange="reversed"),
        updatemenus=[
            dict(
                type="buttons",
                direction="right",
                x=0,
                y=1.12,
                buttons=[
                    dict(
                        label=n,
                        method="update",
                        args=[{"visible": [j == i for j in range(len(views))]}],
                    )
                    for i, (_, n) in enumerate(views)
                ],
            )
        ],
    )
    alt = dia["pca_trend_timing"]
    f3 = go.Figure(
        [
            go.Bar(
                x=[f"PC{i + 1}" for i in range(10)],
                y=pca["share"],
                name="计划的写法（趋势＝被减掉的部分）",
            ),
            go.Bar(
                x=[f"PC{i + 1}" for i in range(10)], y=alt["share"], name="事后：趋势只留择时部分"
            ),
            go.Scatter(
                x=[f"PC{i + 1}" for i in range(10)],
                y=pca["cumulative"],
                name="前 n 个合计（计划写法）",
                mode="lines+markers",
            ),
        ]
    )
    f3.update_layout(
        height=380, yaxis=dict(title="解释的方差比例", tickformat=".0%"), barmode="group"
    )
    f4 = go.Figure(
        go.Heatmap(
            z=lo.iloc[:, :5].values,
            x=list(lo.columns[:5]),
            y=[NAME[k] for k in lo.index],
            zmin=-0.8,
            zmax=0.8,
            colorscale="RdBu",
            reversescale=True,
            text=np.round(lo.iloc[:, :5].values, 2),
            texttemplate="%{text}",
        )
    )
    f4.update_layout(height=420, yaxis=dict(autorange="reversed"))
    pcr = go.Figure(
        [
            go.Scatter(
                x=[f"前{i + 1}个" for i in range(10)],
                y=dec["pc_regression"][b]["r2_cumulative"],
                name=f"{SHORT[b]}（计划写法）",
                mode="lines+markers",
            )
            for b in ("recorded", "candidate")
        ]
        + [
            go.Scatter(
                x=[f"前{i + 1}个" for i in range(10)],
                y=alt[f"{b}_r2_cumulative"],
                name=f"{SHORT[b]}（趋势只留择时）",
                mode="lines+markers",
                line=dict(dash="dot"),
            )
            for b in ("recorded", "candidate")
        ]
    )
    pcr.update_layout(
        height=360, yaxis=dict(title="账本日收益被前 n 个主成分解释的 R²", range=[0, 1])
    )

    f5 = go.Figure()
    vis = []
    for b in ("recorded", "candidate"):
        y = f[b].dropna()
        for nm, s_ in (
            ("每日差：账本 − 计划重建", y - f[f"{b}_rebuilt"].reindex(y.index)),
            ("每日差：账本 − 诊断重建", y - sup[f"{b}_supported"].reindex(y.index)),
        ):
            f5.add_trace(
                go.Scatter(
                    x=y.index,
                    y=s_,
                    name=nm,
                    mode="lines",
                    line=dict(width=0.7),
                    legendgroup=b,
                )
            )
            vis.append(b)
    for i, tr_ in enumerate(f5.data):
        tr_.visible = vis[i] == "recorded"
    f5.update_layout(
        height=380,
        yaxis=dict(title="日收益差", tickformat=".2%"),
        updatemenus=[
            dict(
                type="buttons",
                direction="right",
                x=0,
                y=1.15,
                buttons=[
                    dict(
                        label=SHORT[b],
                        method="update",
                        args=[{"visible": [v == b for v in vis]}],
                    )
                    for b in ("recorded", "candidate")
                ],
            )
        ],
    )
    f6 = go.Figure(
        [
            go.Bar(
                x=[names_lad[k] for k in lad],
                y=[lad[k]["r2_stress_on_scored_credit"] for k in lad],
                name="溢价＋趋势＋压力切换（作用在趋势分数后的信用上）",
            ),
            go.Bar(
                x=[names_lad[k] for k in lad],
                y=[lad[k]["r2_without_stress"] for k in lad],
                name="溢价＋趋势",
            ),
            go.Bar(
                x=[names_lad[k] for k in lad],
                y=[lad[k]["r2_daily_vs_rebuild"] for k in lad],
                name="溢价＋趋势＋压力切换（作用在全部信用上）",
            ),
        ]
    )
    f6.add_hline(y=0.9, line_dash="dash", annotation_text="通过线 0.90")
    f6.update_layout(
        height=400, barmode="group", yaxis=dict(title="日收益 R²", range=[-0.1, 1])
    )
    ts_ = dia["trend_split"]
    f7 = go.Figure(
        [
            go.Bar(
                x=list(PREMIA),
                y=[ts_[n]["static"] for n in PREMIA],
                name="静态部分：平均只持有趋势分数那么多",
            ),
            go.Bar(
                x=list(PREMIA),
                y=[ts_[n]["timing"] for n in PREMIA],
                name="择时部分：何时减、何时加",
            ),
        ]
    )
    f7.update_layout(
        height=360,
        barmode="group",
        yaxis=dict(title="每年（作用在10%波动的溢价上）", tickformat=".1%"),
    )

    # ---------------------------------------------------------------- page
    tmpl = (HERE / "page_template.html").read_text()
    pr = dia["trend_split"]["TREND timing, mean of six"]
    fill = {
        "WINDOW": f"{w0} 到 {w1}",
        "NSESS": str(dec["sessions"]),
        "PCA80": str(pca["for_80"]),
        "PCA90": str(pca["for_90"]),
        "BETS": num(pca["entropy_bets"], 1),
        "PART": num(pca["participation"], 1),
        "MEUCCI": num(pca["meucci_equal_risk"], 1),
        "P_PCA80": str(dec["pca_premia_only"]["for_80"]),
        "P_BETS": num(dec["pca_premia_only"]["entropy_bets"], 1),
        "R_BETS": num(entropy_bets(f[[*PREMIA, "TREND"]]), 1),
        "R_A_BETS": num(
            entropy_bets(f[list(PREMIA)].assign(TT=trend_timing(f, dia))), 1
        ),
        "A_PCA80": str(alt["for_80"]),
        "A_PCA90": str(alt["for_90"]),
        "A_BETS": num(alt["entropy_bets"], 1),
        "L_HELD": pct(lim["held_mean"], 0),
        "L_WANT": num(lim["wanted_mean"], 0),
        "L_OVER": pct(lim["months_over_limit"], 0),
        "L_VOL": pct(lim["vol_with_limit"], 0),
        "REC_R2": num(rb["recorded"]["r2_daily"]),
        "CAND_R2": num(rb["candidate"]["r2_daily"]),
        "REC_SR2": num(sr["recorded"]["r2_daily"]),
        "REC_SGAP": pct(sr["recorded"]["attribution"]["residual"]["mean"], 2),
        "REC_SSHARE": pct(abs(sr["recorded"]["residual_mean_share"]), 0),
        "CAND_SR2": num(sr["candidate"]["r2_daily"]),
        "CAND_NL": num(lad["no limit"]["r2_stress_on_scored_credit"]),
        "CAND_GAP": pct(sr["candidate"]["attribution"]["residual"]["mean"], 2),
        "LIM_FROM": pct(capped, 2),
        "LIM_TO": pct(last, 2),
        "LIM_COST": num(100 * (capped - last)),
        "GAP_SIZE": num(100 * -gap),
        "GAP_BEFORE": num(100 * (last - capped - gap)),
        "SCORE_ALARM": pct(dia["credit_score_on_alarm_days"], 0),
        "TT_SR": num(pr["sharpe"]),
        "TT_2008": pct(pr["2008"]),
        "TT_2020": pct(pr["2020-03"]),
        "REC_MEAN": pct(dec["books"]["recorded"]["excess"], 2),
        "CAND_MEAN": pct(dec["books"]["candidate"]["excess"], 2),
        "REC_PREM": pct(
            sum(sr["recorded"]["attribution"][k]["mean"] for k in PREMIA), 2
        ),
        "REC_TREND": pct(sr["recorded"]["attribution"]["TREND"]["mean"], 2),
        "CAND_PREM": pct(
            sum(sr["candidate"]["attribution"][k]["mean"] for k in PREMIA), 2
        ),
        "CAND_TREND": pct(sr["candidate"]["attribution"]["TREND"]["mean"], 2),
        "CAND_STRESS": pct(sr["candidate"]["attribution"]["STRESS"]["mean"], 2),
        "TERM_TIPS": num(dec["corr"]["all"]["TERM"]["TIPS"]),
        "PC10_TREND": num(dia["pc10_loadings"]["TREND"]),
        "C_EQ": num(c["EQ"]),
        "C_TERM": num(c["TERM"]),
        "REG_REC": num(dec["regression"]["recorded"]["no_const"]["r2"]),
        "REG_CAND": num(dec["regression"]["candidate"]["no_const"]["r2"]),
        "STRESS_DAYS": str(dec["info"]["stress_days"]),
        "DDK": num(dec["info"]["dd_bundle_k"]),
        "DDG": num(dec["info"]["dd_bundle_gross"]),
        "T1": table(
            t1, ["代码", "信号（是什么）", "类型", "两句话的直觉（训练期数字）"], "t1", "表 1　十个信号：是什么、赚的是什么"
        ),
        "T2": short(
            table(
                t2,
                [
                    "信号或账本",
                    "每年超额",
                    "波动",
                    "夏普",
                    "最深回撤",
                    "卡玛",
                    "月度偏度",
                    "最差月",
                    "对SPY β",
                    "对60/40 β",
                    "2008",
                    "2008-09至11",
                    "2015-08",
                    "2018 Q4",
                    "2020-03",
                ],
                "t2",
                "表 2　训练期统计（四条规则算的是加上它多出来的部分）",
            ),
            [0, 1, 3, 4, 10, 14],
        ),
        "T3": table(
            t3,
            ["一对信号", "日相关", "后者正交化后夏普", "正交化后每年", "是不是同一个赌注，建议"],
            "t3",
            "表 3　相关系数绝对值超过0.5的信号对",
        ),
        "T4": table(
            t4, ["主成分", "解释方差", "累计", "最大的载荷", "经济含义（我的读法）"], "t4", "表 4　前五个主成分"
        ),
        "T5": table(
            t5,
            [
                "账本",
                "重建方式",
                "日 R²",
                "月 R²",
                "跟踪误差/年",
                "残差均值/年",
                "结论（线：每天像的程度≥0.90 且残差均值≤账本均值的25%）",
            ],
            "t5",
            "表 5　重建检验",
        ),
        "T6": table(
            t6, ["账本", "部分", "每年贡献", "占账本均值", "占账本方差"], "t6", "表 6　收益归因（诊断后的重建，事后）"
        ),
        "T7": table(
            t7,
            ["账本", "R²（无常数）", "R²（有常数）", "常数项/年", "载荷（信号都在10%波动）", "残差夏普", "残差最深回撤"],
            "t7",
            "表 7　统计回归：账本日收益对十个信号",
        ),
        "T8": table(
            t8,
            [
                "候选加到哪一步",
                "R²（压力切换作用在全部信用）",
                "R²（不含压力切换）",
                "R²（压力切换作用在趋势后的信用）",
                "该步账本每年超额",
                "平均总仓位",
            ],
            "t8",
            "表 8　诊断：候选一层层加上限额，重建还剩多少",
        ),
        "T9": table(corrections, ["主管的描述", "代码里实际是"], "t9", "表 9　对主管描述的更正"),
        "F2": fig_div(
            f2,
            "f2",
            "图 2　十个信号的相关系数（按钮切换：全期、压力日、平静日）",
            "日收益相关。压力日有两种：波动高（VIX 收盘高于 25，"
            + str(dec["regime_days"]["high_vol"])
            + " 天）和股市回撤（SPY 距一年高点跌超 10%，"
            + str(dec["regime_days"]["equity_drawdown"])
            + " 天）。",
        ),
        "F3": fig_div(f3, "f3", "图 3　主成分：每个方向解释多少方差（两种写法）"),
        "F4": fig_div(f4, "f4", "图 4　前五个主成分的载荷（计划写法）"),
        "F4B": fig_div(pcr, "f4b", "图 5　两本账能被前 n 个主成分解释多少"),
        "F5": fig_div(
            f5, "f6", "图 6　重建检验：每天账本减重建的差（按钮切换两本账）", "两本账和两个重建的增长、回撤和持仓见图 1a、图 1b。"
        ),
        "F6": fig_div(f6, "f7", "图 7　诊断：候选每加一层限额，信号能解释的部分"),
        "F7": fig_div(f7, "f8", "图 8　趋势减仓拆成两部分：静态少持 与 择时"),
        "F1": f1,
        "WE": worked_example(pos, c),
    }
    html = tmpl
    for k, v in fill.items():
        html = html.replace("{{" + k + "}}", v)
    if "{{" in html:
        raise SystemExit(
            "a placeholder is left: " + html[html.index("{{") : html.index("{{") + 30]
        )
    html = html.replace("/*PLOTLY*/", get_plotlyjs())
    (HERE / "2026-12-16_IDEA-096_独立信号能否重建底仓_数据探索.html").write_text(
        html, encoding="utf-8"
    )
    print(
        "2026-12-16_IDEA-096_独立信号能否重建底仓_数据探索.html",
        round(len(html.encode()) / 1024),
        "KB",
    )


def worked_example(pos: pd.DataFrame, c: dict) -> str:
    """TREND on the stock sleeve at one month-end, with the saved numbers."""
    d = pd.Timestamp("2008-06-30")
    u = pos[(pos["what"] == "EQ") & (pos["date"] == d)].set_index("ticker")["value"]
    g = pos[(pos["what"] == "EQ|gate") & (pos["date"] == d)].set_index("ticker")[
        "value"
    ]
    rows = "".join(
        f"<tr><td>{TICK[t]}</td><td>{u[t]:.3f}</td><td>{g.get(t, 0):.2f}</td><td>{c['EQ'] * u[t]:.3f}</td><td>{c['EQ'] * u[t] * g.get(t, 0):.3f}</td><td>{-c['EQ'] * u[t] * (1 - g.get(t, 0)):.3f}</td></tr>"
        for t in u.index
    )
    tot = (c["EQ"] * u * g.reindex(u.index).fillna(0)).sum()
    return (
        f"<p>2008-06-30 收盘，每只股票基金的权重 u<sub>i</sub>（按 63 日波动倒数，合计 1）和趋势分数 g<sub>i</sub> 如下。常数 c={c['EQ']:.3f} 把股票放到训练期 10% 波动。"
        f"股票原来持有 c·u<sub>i</sub>；趋势之后持有 c·u<sub>i</sub>·g<sub>i</sub>，合计 {tot:.3f}；趋势减仓在股票上的仓位就是两者之差 −c·u<sub>i</sub>·(1−g<sub>i</sub>)：一个空头，"
        f"7 月 1 日开盘成交，持有到 7 月末。</p><div class='tw'><table><thead><tr><th>ETF</th><th>u<sub>i</sub></th><th>g<sub>i</sub></th><th>原来的仓位 c·u<sub>i</sub></th><th>趋势后 c·u<sub>i</sub>·g<sub>i</sub></th><th>趋势减掉的</th></tr></thead><tbody>{rows}</tbody></table></div>"
    )


if __name__ == "__main__":
    main()
