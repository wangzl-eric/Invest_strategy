# 2026-12-16: created by researcher session spare-4 (lead goal G143). Builds the owner page from saved outputs only.
"""modules.html: what today's optimizer is (section 0), then one profile per module, in Chinese. Refits nothing.

    PYTHONPATH=. python <this folder>/build_page.py
"""

from __future__ import annotations

import html
import json
from pathlib import Path

import pandas as pd

from knowledge.shared.book_chart import BookSpec, book_chart, etf_labels, plotly_script
from knowledge.shared.notation import notation_table
from knowledge.shared.table_fold import fold

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
G142 = HERE.parent / "2026-12-16_eda_modular-book" / "results"
LAB = etf_labels()
MODS = ["EQ", "DURATION", "CREDIT", "COMMOD", "GOLD"]
#: the registry id of each module's return stream (alpha_research/research/lineage/models.yaml)
MODEL = {
    "EQ": "M-060",
    "DURATION": "M-061",
    "CREDIT": "M-062",
    "COMMOD": "M-063",
    "GOLD": "M-064",
    "TREND": "M-065",
    "STRESS": "M-066",
    "DD": "M-067",
}

CN = {
    "EQ": "股票",
    "DURATION": "国债（久期）",
    "CREDIT": "信用债",
    "COMMOD": "商品期货",
    "GOLD": "黄金白银",
    "TREND": "按趋势加减",
    "STRESS": "恐慌时换国债",
    "DD": "跌多了减仓",
    "LIMITS": "仓位上限",
    "VOLT": "按波动加减",
}
TICK = {
    "EQ": ["SPY", "IWM", "EFA", "EEM", "EWJ"],
    "DURATION": ["SHY", "IEF", "TLT", "TIP"],
    "CREDIT": ["LQD", "HYG", "EMB"],
    "COMMOD": ["USO", "CPER", "DBA", "GSG"],
    "GOLD": ["GLD", "SLV"],
}
COL = {
    "EQ": "#2f6fd0",
    "DURATION": "#2a9d8f",
    "CREDIT": "#8e6bbf",
    "COMMOD": "#c8553d",
    "GOLD": "#d4a017",
    "TREND": "#d62728",
    "STRESS": "#ff7f0e",
    "DD": "#e377c2",
}
SLEEVE = {
    "EQ": "equity",
    "DURATION": "rates",
    "CREDIT": "credit",
    "COMMOD": "commodity",
    "GOLD": "other",
}


# Which day: high_vol by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)
def p(x, d=1, sign=True):
    if x is None:
        return "—"
    return f"{100 * x:+.{d}f}%" if sign else f"{100 * x:.{d}f}%"


def n(x, d=2):
    return "—" if x is None else f"{x:.{d}f}"


def tick(t):
    return f"{t} {LAB[t]['label']}" if t in LAB else t


def table(rows, head, label, note="", cards=False):
    """One table. ``cards``: on a phone each row is a small card, with the column's name before each value."""
    th = "".join(f"<th>{html.escape(h)}</th>" for h in head)
    names = [f' data-h="{html.escape(h)}"' if cards else "" for h in head]
    body = "".join(
        "<tr>" + "".join(f"<td{h}>{c}</td>" for h, c in zip(names, r)) + "</tr>"
        for r in rows
    )
    nt = f'<p class="note">{note}</p>' if note else ""
    cap = f'<p class="cap">{label}</p>' if label else ""
    box = "tw cards" if cards else "tw"
    return f'{cap}<div class="{box}"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>{nt}'


def says(how, means):
    return f'<p class="how"><b>怎么看：</b>{how}</p><p><b>说明什么：</b>{means}</p>'


REF = {
    "SPY": BookSpec(
        "M-002 标普500 买入持有",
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


#: every symbol of the page: how to read it, what it means, a real number
NOTATION = [
    ("w_{i,t}", "w 下标 i、t", "第 t 天 ETF i 最后拿多少，占资本", "占资本", "单只最多 0.25"),
    ("u_{i,t}", "u 下标 i、t", "组内怎么分：波动小的多拿", "比例，组内加起来是 1", "股票组里 SPY 平均约四分之一"),
    ("v_{i,t}", "v 下标 i、t", "和 u 是同一个东西，上面那个框里的公式用 v 写", "比例", "同上"),
    (
        "\\hat\\sigma_{i,t}",
        "西格玛帽",
        "过去 63 天的波动（下标是 j 或“账”时，是那一项或整本账的波动）",
        "年化 %",
        "模块每月末按它调到 10%",
    ),
    ("\\sigma_k", "西格玛 下标 k", "模块 k 的波动", "年化 %", "同上"),
    ("N_s", "N 下标 s", "第 s 组拿多少钱，让五组冒的险一样大", "占资本", "趋势分之前国债平均约 38%，股票约 12%"),
    ("b_k", "b 下标 k", "模块 k 拿多少钱，意思同 N", "占资本", "同上"),
    ("\\Sigma", "西格玛（大写）", "各组收益一起涨跌的表（协方差），用过去 252 天，往简单形状收缩", "无", "五组就是 5 × 5 的表"),
    ("k_t", "k 下标 t", "整本账放大几倍，总仓位最多 1.5 倍", "倍", "放大后趋势分之前平均总仓位 1.12 倍"),
    ("s_t", "s 下标 t", "上面那个框里的放大倍数，和 k 一样（在 R3 里 s 是夏普听几成）", "倍", "R3：收缩 90%，只听一成"),
    (
        "z_{i,t}",
        "z 下标 i、t",
        "趋势预测：九个快慢信号的平均，正是涨势、负是跌势；上面一横表示平均",
        "无，常见 −2 到 2",
        "−1 就空仓，2 就拿满",
    ),
    ("\\bar z_i", "z 上面一横", "九个信号的平均，同上", "无", "同上"),
    ("g_{i,t}", "g 下标 i、t", "趋势分：把 z 截在 0 到 2 再除以 2", "0 到 1", "训练期平均 0.36"),
    ("x_{i,t}", "x 下标 i、t", "乘趋势分之前的仓位", "占资本", "全部加起来平均 1.12"),
    ("D_t", "D 下标 t", "回撤分级：平时 1，跌 10% 变 0.5，跌 20% 变 0", "1、0.5 或 0", "底仓训练期一直是 1"),
    ("a_k", "a 下标 k", "模块 k 在趋势分之前的总资金", "占资本", "等于 D × s × b"),
    ("u^{EQ}_t", "u 上标 EQ", "股票组内的分法；EQ 是股票", "比例", "乘 0.2427，让股票平均占 10% 资本"),
    ("f_t", "f 下标 t", "股票要不要砍一点，把它的风险压到 40% 以下", "0 到 1", "训练期平均 0.75"),
    ("K", "K", "候选整本账乘的固定倍数（上面那个框里 K 是模块的个数）", "倍", "3.66"),
    ("w^{(2)}_j", "w 上标 2", "R2 给模块 j 的权重，R3 从它出发", "比例", "没有运行"),
    (
        "\\widehat{SR}_j",
        "SR 帽 下标 j",
        "模块 j 过去的夏普；上面一横是五个模块的平均",
        "无",
        "训练期久期 0.51，股票 0.35",
    ),
    ("W_t", "W 下标 t", "账户现在的净值", "元", "从 100 跌到 95 时，W = 95"),
    ("M_t", "M 下标 t", "净值的历史高点", "元", "上一行里 M = 100，(95 − 90) ÷ 95 = 0.053"),
    (
        "g_j(z_t;\\theta_j)",
        "g 下标 j，西塔",
        "R5 按市场状态加减仓的系数；西塔是要估的参数，每族 2 到 3 个",
        "倍",
        "没有运行",
    ),
    (
        "\\mathrm{clip}(z,0,2)",
        "clip",
        "截住：低于下限算下限，高于上限算上限",
        "无",
        "z = 2.6 算 2，z = −1 算 0",
    ),
]


LADDER_LINK = '<a href="../2026-12-16_ladder-r1-r2-r4/2026-12-16_IDEA-096_底仓拆独立模块_回测.html">阶梯那一页</a>'


def main() -> None:
    r = json.loads((RES / "profile.json").read_text())
    st = pd.read_csv(RES / "streams.csv.gz", index_col=0, parse_dates=True)
    mh = pd.read_csv(
        RES / "module_holdings.csv.gz", index_col=[0, 1], parse_dates=["date"]
    )
    bm = pd.read_csv(
        RES / "book_modules.csv.gz", index_col=[0, 1], parse_dates=["date"]
    )
    r0 = json.loads((G142 / "r0.json").read_text())
    F, O, R, E = r["features"], r["overlays"], r["roles"], r["rule_evidence"]
    # the deepest fall of each saved step: A1 has no trend score, A2 has it, the book has every later step too
    steps = pd.read_csv(G142 / "r0_daily.csv.gz", index_col=0, parse_dates=True).fillna(
        0.0
    )

    def deepest(col):
        grown = (1.0 + steps[col]).cumprod()
        return float((grown / grown.cummax().clip(lower=1.0) - 1.0).min())

    # the Treasury block holds two parts that are scaled already, so its second multiplier is not its size
    held = mh.loc["DURATION"].abs().sum(axis=1)
    held = held[held > 0]
    FX, MULT = r["fixed_features"], r["multiplier"]
    cor = r["corr"]
    bind = r["limits_bind"]
    rec, cand = R["recorded"], R["candidate"]
    ra, ca = r0["recorded"]["attribution"], r0["candidate"]["attribution"]
    K = E["candidate_K"]
    sfac = E["candidate_stock_factor_mean"]
    nid = [0]
    # how far the credit module was scaled up, at the month-ends the text names (G302: the peak was not before 2020-03)
    up = mh.loc["CREDIT"].sum(axis=1)
    if up.idxmax().strftime("%Y-%m") != "2018-08":
        raise SystemExit("the credit module was not largest in August 2018")
    feb = up[up.index.strftime("%Y-%m") == "2020-02"].iloc[0]

    def chart(
        cols: dict,
        specs: dict,
        caption: str,
        label: str,
        holdings=None,
        hb=None,
        labels=None,
        sleeves=None,
        view=None,
        **kw,
    ):
        nid[0] += 1
        if nid[0] <= 10:
            for s in specs.values():
                s.excess = True  # returns above cash already
        return book_chart(
            pd.DataFrame(cols),
            specs,
            holdings=holdings,
            holdings_book=hb,
            holdings_view=view,
            labels=labels,
            sleeves=sleeves,
            element_id=f"m{nid[0]}",
            fig_label=label,
            table_label=f"{label} 附表",
            include_style=nid[0] == 1,
            caption=caption,
            **kw,
        )

    # ------------------------------------------------------------------------------------------------ section 0
    mod_labels = {k: CN[k] for k in MODS}
    names = {
        "recorded": ("旧底仓（风险平价＋趋势）", "18 只基金分五组，每组冒一样大的险；趋势弱就少拿，跌多了减仓"),
        "candidate": (
            "底仓加 VIX 线（候选底仓）",
            "股票多拿一些，整体放大 3.66 倍，趋势弱就少拿，有仓位上限，恐慌时把信用债换成国债",
        ),
    }
    sec0_charts = []
    for i, b in enumerate(("recorded", "candidate")):
        specs = {
            b: BookSpec(
                f"{'M-010' if b == 'recorded' else 'M-030'} {names[b][0]}",
                names[b][1],
                "#000000" if b == "recorded" else "#d62728",
                main=True,
                holds="18 只 ETF，按模块汇总",
                differs="主账",
            ),
            **REF,
        }
        sec0_charts.append(
            chart(
                {b: st[b], "SPY": st["SPY"], "6040": st["60/40"]},
                specs,
                f"{names[b][0]}：比现金多赚多少；下面是钱放在哪几块",
                f"图 0.{i + 1}",
                holdings=bm.loc[b][MODS] * 100.0,
                hb=b,
                labels=mod_labels,
                sleeves=SLEEVE,
            )
        )
    share_rows = [
        [
            CN[k],
            p(rec[k]["capital_mean"], 1, False),
            p(rec[k]["risk_share"], 0, False),
            p(cand[k]["capital_mean"], 1, False),
            p(cand[k]["risk_share"], 0, False),
        ]
        for k in MODS
    ]
    share_rows.append(
        [
            "合计（剩下的是现金）",
            p(rec["_total"]["capital_mean"], 1, False),
            "100%",
            p(cand["_total"]["capital_mean"], 1, False),
            "100%",
        ]
    )
    rp, eqm = (
        E["risk_parity_vs_equal_money"]["rp"],
        E["risk_parity_vs_equal_money"]["equal"],
    )
    iv = E["inverse_vol_vs_equal_inside"]
    reason_rows = [
        [
            "同一块里，波动小的多买",
            "每只基金冒一样大的险，不让波动大的那只说了算",
            f"和平均分钱差不多，只有国债明显更好（夏普 {n(iv['TERM']['iv']['sharpe'])} 对 {n(iv['TERM']['equal']['sharpe'])}），因为钱多放在短债上",
            "有证据",
        ],
        [
            "每一块冒一样大的险",
            "不猜哪一块更好，衰退和涨价都扛一部分",
            f"比平均分钱好：夏普 {n(rp['sharpe'])} 对 {n(eqm['sharpe'])}，最深跌 {p(rp['max_dd'], 0)} 对 {p(eqm['max_dd'], 0)}。但它靠国债，那些年利率一路往下，是顺风",
            "有证据，顺风占多少说不清",
        ],
        [
            "候选：股票多拿，风险不超过 40%",
            "股票的报酬最厚，风险平价却只给它很少",
            f"实际上股票平均占了 {p(cand['EQ']['risk_share'], 0, False)} 的风险，因为 40% 是在后面几步之前量的",
            "只有一部分证据",
        ],
        [
            "候选：整体放大 3.66 倍",
            "把整本账放大到每年约 10% 的波动",
            "这个倍数是看过整段历史以后才定的，当时的人不可能知道",
            "没有证据",
        ],
        [
            "趋势弱就少拿",
            "一直在跌的东西，被迫卖的人还在卖，先让开；代价是错过一部分反弹",
            f"平时每年 {p(O['TREND']['calm_years_mean'], 2)}，四次大跌一共 {p(O['TREND']['falls_sum'])}。加上它，底仓最深跌从 {p(deepest('recorded|A1'), 1)} 减到约 {p(deepest('recorded'), 0)}；候选从 {p(deepest('candidate|A1'), 1)} 减到 {p(deepest('candidate|A2'), 1)}，减到 {p(deepest('candidate'), 1)} 还靠仓位上限和恐慌时换国债",
            "有证据",
        ],
        [
            "候选：恐慌时把信用债换成国债",
            "恐慌指数短期远高于长期时，公司债和国债会分开走几周",
            f"{O['STRESS']['on_days']} 个交易日里起作用，候选每年 {p(ca['A4 + STRESS (deep VIX line)']['mean'], 2)}；警报次数很少",
            "有证据，次数少",
        ],
        [
            "单只最多 25%，总仓位最多 1.5 倍",
            "风险上限，不是用来赚钱的",
            f"底仓每年 {p(ra['A3 + 25% cap before the score']['mean'], 2)}，候选 {p(ca['A3 + 25% per ETF and 1.5x gross after the score']['mean'], 2)}",
            "花多少有数，好处没量过",
        ],
        [
            "跌多了减仓",
            "守住你定的 10% 回撤线",
            f"底仓一次都没碰到；候选每年 {p(ca['A5 + DD tiers = R0']['mean'], 2)}。四次大跌一共 {p(O['DD']['falls_sum'])}：跌完才减，又错过反弹",
            "有证据：这些年是花钱的",
        ],
    ]
    ladder = [
        ["第一级", "只看波动大小分钱，不看各块是不是一起涨跌", "$w_j \\propto 1/\\hat\\sigma_j$", "5 个"],
        [
            "第二级（当时的默认）",
            "每一块冒一样大的险，股票不再单独加码",
            "$w_j(\\Sigma w)_j = \\tfrac{1}{5}\\,w^\\top\\Sigma w$",
            "15 个",
        ],
        [
            "第三级",
            "在第二级上，过去表现好的多给一点，但只听一成",
            "$w_j = w^{(2)}_j\\,[1 + s(\\widehat{SR}_j - \\overline{SR})]$，$s$ 收缩 90%",
            "5 个",
        ],
        [
            "第四级",
            "在第二级上，跌得越多仓位越小，一点一点减",
            "$w_t \\propto (W_t - 0.9\\,M_t)/W_t$",
            "1 个",
        ],
        [
            "第五级",
            "在第二级上，按市场状态加减；最灵活，也最容易学到碰巧的东西",
            "$w_{j,t} = w_j\\,g_j(z_t;\\theta_j)$",
            "10 到 15 个",
        ],
    ]

    # ------------------------------------------------------------------------------------------------ module profiles
    order = ["EQ", "DURATION", "CREDIT", "COMMOD", "GOLD", "TREND", "STRESS", "DD"]
    others = ["EQ", "DURATION", "CREDIT", "COMMOD", "GOLD", "TREND", "STRESS", "DD"]

    def feat_rows(k):
        rows = [("只用当时以前的波动定大小（图里这条）", F[k])]
        if k in FX:
            rows.append(("看过整段历史再定大小（只作比较）", FX[k]))
        return [
            [
                lab,
                n(x["sharpe"]),
                p(x["excess"]),
                p(x["vol"], 1, False),
                p(x["max_dd"]),
                n(x["calmar"]),
                n(x["skew_monthly"]),
                p(x["worst_month"]),
                p(x["up_months"], 0, False),
                n(x["beta_spy"]),
                n(x["beta_6040"]),
            ]
            for lab, x in rows
        ]

    feat_head = [
        "",
        "夏普",
        "每年比现金多赚",
        "波动",
        "最深跌多少",
        "每年收益 ÷ 最大回撤（卡玛）",
        "偏度（负：偶尔大跌）",
        "最差的月份",
        "上涨的月份",
        "跟着 SPY 走的程度（贝塔）",
        "跟着 60/40 走的程度",
    ]
    ep_head = [
        "2008 全年",
        "2008 年 9 到 11 月",
        "2013 年 5 月到 6 月（利率突然上升）",
        "2015-08",
        "2018 年底",
        "2020-03",
    ]
    ep_keys = ["2008", "2008-09 到 11 月", "2013 缩减恐慌", "2015-08", "2018 Q4", "2020-03"]

    def corr_rows(k):
        return [
            [lab] + [n(cor[w][k][o]) if o != k else "—" for o in others]
            for lab, w in (
                ("全部日子", "all"),
                (f"市场紧张的日子（{cor['stress_days']} 天）", "stress"),
                ("平静的日子", "calm"),
            )
        ]

    def role_rows(k):
        rows = []
        for b, lab, rr in (("recorded", "底仓", rec), ("candidate", "候选", cand)):
            if k in rr:
                rows.append(
                    [
                        lab,
                        p(rr[k]["capital_mean"], 1, False),
                        f"{p(rr[k]['capital_min'], 0, False)} 到 {p(rr[k]['capital_max'], 0, False)}",
                        p(rr[k]["return_gross"], 2),
                        p(rr[k]["risk_share"], 0, False),
                    ]
                )
        return rows

    # three lines a module: what it buys, what it earns, when it loses; then what its chart shows
    what = {
        "EQ": (
            "美国大盘、小盘、发达市场、新兴市场和日本五只股票基金，波动小的多买，SPY 平均约四分之一。",
            f"股票会跌得很深，敢拿着的人有报酬。每年比现金多赚 {p(F['EQ']['excess'], 1, False)}。",
            f"衰退、借钱变难、股票和债券一起跌。2008 年 {p(F['EQ']['2008'])}，最深跌 {p(F['EQ']['max_dd'])}。",
            "长期比现金赚得多，但跌起来很深。",
        ),
        "DURATION": (
            "三只美国国债基金（1 到 3 年、7 到 10 年、20 年以上）和一只通胀保值国债基金，钱大多在短债。",
            f"把钱借给国家更久，多拿一点利息；股票大跌时还常常涨。每年比现金多赚 {p(F['DURATION']['excess'], 1, False)}，但那些年利率一路往下。",
            f"利率突然上升、物价大涨。2013 年 5 月到 6 月 {p(F['DURATION']['2013 缩减恐慌'])}；2008 年是 {p(F['DURATION']['2008'])}。",
            f"和股票多半反着走（相关 {n(cor['all']['DURATION']['EQ'])}），所以它和股票放在一起有用。",
        ),
        "CREDIT": (
            "好公司的债、信用差一些的公司的债、新兴市场的美元债，三只基金。",
            f"公司可能还不上钱，最差的时候银行和保险被迫卖，敢买的人有报酬。每年比现金多赚 {p(F['CREDIT']['excess'], 1, False)}，夏普 {n(F['CREDIT']['sharpe'])}。",
            f"和股票一起跌。2020 年 3 月一个月 {p(F['CREDIT']['2020-03'])}，2008 年 {p(F['CREDIT']['2008'])}。",
            f"按波动定大小，对它是危险的：平静时会放大，中间的数是 {n(MULT['CREDIT']['median'], 1)} 倍，2018 年 8 月最高，{n(MULT['CREDIT']['max'], 1)} 倍；2020 年 3 月大跌开始时是 {n(feb, 1)} 倍，不是最高，但仍比平时多。如果大小一直不变，夏普是 {n(FX['CREDIT']['sharpe'])}，跟着波动调只有 {n(F['CREDIT']['sharpe'])}：大跌前波动小，它拿得比平时多；更要紧的是大跌后波动大，它拿得少，错过了反弹。",
        ),
        "COMMOD": (
            "原油、铜、农产品、综合商品四只基金。",
            f"本该赚生产商为了锁定价格付出的钱，但这些年没有赚到，每年 {p(F['COMMOD']['excess'])}。",
            f"东西太多卖不掉（2014 到 2016 年的原油）、衰退。最深跌 {p(F['COMMOD']['max_dd'])}。",
            "五块里只有它是亏钱的。",
        ),
        "GOLD": (
            "黄金和白银两只基金，黄金为主。",
            f"没有人付利息给它；扣掉物价的利率往下、美元变弱、大家不信任金融系统时它涨。每年比现金多赚 {p(F['GOLD']['excess'], 1, False)}。",
            f"扣掉物价的利率往上。最深跌 {p(F['GOLD']['max_dd'])}。",
            f"和股票几乎没有关系（相关 {n(cor['all']['GOLD']['EQ'])}），这是拿它的理由。",
        ),
        "TREND": (
            f"每只基金有一个 0 到 1 的趋势分，涨得稳就高，跌就低，按分数拿，剩下的放现金。平均只有 {n(O['TREND']['score_mean'])}，{p(O['TREND']['zero_share'], 0, False)} 的时间是 0。",
            f"它不是用来赚钱的，是保险。加减本身每年 {p(F['TREND']['excess'], 2)}，2008 年 {p(F['TREND']['2008'])}。",
            f"大跌以后的快速反弹里亏得最多。事先还担心几天就跌完的崩盘它来不及反应，这些年没有看到：2015 年 8 月、2018 年底、2020 年 3 月它都小赚（{p(F['TREND']['2015-08'])}、{p(F['TREND']['2018 Q4'])}、{p(F['TREND']['2020-03'])}）。",
            f"平时花得很少（每年 {p(O['TREND']['calm_years_mean'], 2)}），四次大跌一共补回 {p(O['TREND']['falls_sum'])}。",
        ),
        "STRESS": (
            f"恐慌指数短期比三个月的高出一成时，把信用债换成 7 到 10 年的国债，拿 20 个交易日。只有 {p(O['STRESS']['on_share'], 0, False)} 的日子在用。",
            f"它是信用债的保险。2020 年 3 月 {p(F['STRESS']['2020-03'])}，2008 年 {p(F['STRESS']['2008'])}（那时信用债已经拿得很少）。",
            f"国债也一起跌，或者警报来晚了。平静的年份每年 {p(O['STRESS']['calm_years_mean'], 2)}。",
            "好处大多来自 2020 年 3 月这一次。",
        ),
        "DD": (
            "整本账从高点跌 10% 就减半，跌 20% 就清仓；涨回来以后先等 21 天，再试 21 天。",
            f"它不赚钱，是守住你定的回撤线。{p(O['DD']['on_share'], 0, False)} 的交易日在减仓。",
            f"跌得快、弹得也快的时候：跌完才减，反弹又不在场。四次大跌一共 {p(O['DD']['falls_sum'])}。",
            "这些年它是花钱的。只有跌得又长又慢，它才会有用。",
        ),
    }

    def lines(k):
        buys, earns, loses, _ = what[k]
        if k in MODS:
            names3 = ("买什么", "赚什么钱", "什么时候亏")
        else:
            names3 = ("做什么", "有什么用", "什么时候不灵")
        return "".join(
            f'<p class="what3"><b>{a}：</b>{b}</p>'
            for a, b in zip(names3, (buys, earns, loses))
        )

    def share_panel(k, i):
        traces, rows = [], []
        for b, lab, col in (
            ("recorded", "底仓", "#000000"),
            ("candidate", "候选", "#d62728"),
        ):
            x = bm.loc[b][k] * 100.0
            traces.append(
                {
                    "x": [d.strftime("%Y-%m-%d") for d in x.index],
                    "y": [round(v, 2) for v in x],
                    "name": lab,
                    "type": "scatter",
                    "mode": "lines",
                    "line": {"color": col, "shape": "hv", "width": 1.5},
                    "hovertemplate": "%{x}<br>" + lab + "：%{y:.1f}%<extra></extra>",
                }
            )
            rows.append(
                [
                    lab,
                    f"{x.min():.1f}%",
                    f"{x.median():.1f}%",
                    f"{x.max():.1f}%",
                    f"{x.mean():.1f}%",
                ]
            )
        lay = {
            "height": 260,
            "margin": {"l": 55, "r": 10, "t": 10, "b": 35},
            "yaxis": {"title": {"text": "占这本账的钱 %"}, "rangemode": "tozero"},
            "xaxis": {"type": "date"},
            "legend": {"orientation": "h", "y": 1.12},
        }
        div = (
            f'<p class="cap">图 {i}s　{CN[k]}在两本账里各占多少钱</p>'
            f'<div id="sh{k}"></div><script>Plotly.newPlot("sh{k}",{json.dumps(traces, ensure_ascii=False)},'
            f"{json.dumps(lay, ensure_ascii=False)},{{responsive:true,displaylogo:false}});</script>"
        )
        return div + table(rows, ["哪本账", "最少", "中间", "最多", "平均"], f"表 {i}s　{CN[k]}占多少钱")

    sections = []
    for i, k in enumerate(order, start=1):
        is_prem = k in MODS
        specs = {
            k: BookSpec(
                f"{MODEL[k]} {CN[k]}",
                "每个月末按过去 63 天的波动调大小，目标是每年 10%"
                if is_prem
                else "用这条规则减去不用，五块都先调到每年 10% 的波动",
                COL[k],
                main=True,
                holds="、".join(TICK.get(k, [])) or "—",
                differs="单独一块",
            ),
            **REF,
        }
        hold, hb = None, None
        if k in mh.index.get_level_values(0):
            h = mh.loc[k] * 100.0
            hold, hb = h.loc[:, (h.abs() > 1e-9).any()], k
        cap_extra = "；下面是买了哪些基金" if hold is not None else ""
        if k == "TREND":
            cap_extra = "；下面是比平时多拿或少拿多少"
        ch = chart(
            {k: st[k], "SPY": st["SPY"], "6040": st["60/40"]},
            specs,
            f"{CN[k]}单独看，比现金多赚多少" + cap_extra,
            f"图 {i}",
            holdings=hold,
            hb=hb,
            view="ticker",  # a module's own ETFs, not one category block (G143 fix)
        ) + says(
            "粗线是这一块。先选“同样波动”，再和 60/40 比；下面一格看它从高点跌了多少。",
            what[k][3],
        )
        ov = ""
        if k == "TREND":
            ov = table(
                [
                    [
                        n(O["TREND"]["score_mean"]),
                        p(O["TREND"]["zero_share"], 0, False),
                        p(O["TREND"]["cut_mean"], 0, False),
                        f"{n(r['turnover']['TREND']['monthly_score_change'])} / 月",
                        p(O["TREND"]["calm_years_mean"], 2),
                        p(O["TREND"]["falls_sum"]),
                    ]
                ],
                ["平均趋势分", "分数是 0 的时间", "平均减掉多少", "分数每月变多少", "平静的年份每年", "四次大跌一共"],
                f"表 {i}c　多久用一次，花多少，省多少",
                f"平静的年份：{'、'.join(map(str, O['calm_years']))}（全年没有一天标普离一年高点跌超过 10%）。四次大跌：2008 年 9 到 11 月、2015 年 8 月、2018 年底、2020 年 3 月。",
            )
        elif k == "STRESS":
            ov = table(
                [
                    [
                        f"{O['STRESS']['on_days']} 天（{p(O['STRESS']['on_share'], 1, False)}）",
                        p(O["STRESS"]["credit_score_on_alarm_days"], 0, False),
                        p(O["STRESS"]["calm_years_mean"], 2),
                        p(O["STRESS"]["falls_sum"]),
                    ]
                ],
                ["在用的交易日", "警报那天候选还剩多少信用债", "平静的年份每年", "四次大跌一共"],
                f"表 {i}c　多久用一次，花多少，省多少",
                "这里按全部信用债算；候选里那时只剩约三成信用债，所以对候选每年只有 "
                + p(ca["A4 + STRESS (deep VIX line)"]["mean"], 2)
                + "。",
            )
        elif k == "DD":
            ov = table(
                [
                    [
                        p(O["DD"]["on_share"], 0, False),
                        p(O["DD"]["calm_years_mean"], 2),
                        p(O["DD"]["falls_sum"]),
                        "一次都没用到",
                        p(ca["A5 + DD tiers = R0"]["mean"], 2),
                    ]
                ],
                ["在减仓的交易日", "平静的年份每年", "四次大跌一共", "在底仓里", "在候选里每年"],
                f"表 {i}c　多久用一次，花多少，省多少",
            )
        turn = ""
        if is_prem:
            mm = MULT[k]
            lead = "这一块放大几倍"
            if k == "DURATION":
                lead = "这一块总共拿本金的几倍"
                mm = {"min": held.min(), "median": held.median(), "max": held.max()}
            digits = (2, 1, 1) if k == "DURATION" else (2, 2, 2)
            turn += f'<p class="note">{lead}：最少 {mm["min"]:.{digits[0]}f}，中间 {mm["median"]:.{digits[1]}f}，最多 {mm["max"]:.{digits[2]}f}。实际波动是每年 {p(F[k]["vol"], 1, False)}，比 10% 高，因为波动突然变大时，要到下个月末才减下来。</p>'
            turn += share_panel(k, i)
            t = r["turnover"][k]
            turn += f'<p class="note">这一块里每月换掉 {p(t["monthly"], 1, False)}，相当于一只基金平均拿 {t["holding_months"]:.0f} 个月。</p>'
        role = ""
        if is_prem:
            role = table(
                role_rows(k),
                ["哪本账", "平均占多少钱", "最少到最多", "每年赚多少（没扣成本）", "占整本账的风险"],
                f"表 {i}d　在两本账里各占多少",
            )
        else:
            role_txt = {
                "TREND": f"两本账都用：底仓每年 {p(ra['A2 + TREND timing']['mean'], 2)}，候选 {p(ca['A2 + TREND timing']['mean'], 2)}。平均几乎是零，但每天的波动里它占四到五成多；平均持仓占得更多。",
                "STRESS": f"只有候选用，每年 {p(ca['A4 + STRESS (deep VIX line)']['mean'], 2)}。底仓没有它。",
                "DD": f"两本账都有：底仓一次都没用到，候选每年 {p(ca['A5 + DD tiers = R0']['mean'], 2)}。",
            }[k]
            role = f"<p>{role_txt}</p>"
        numbers = "".join(
            [
                table(feat_rows(k), feat_head, f"表 {i}a　主要数字（2006-08 到 2021-12）"),
                table([[p(F[k][x]) for x in ep_keys]], ep_head, f"表 {i}b　几次大行情里赚多少"),
                table(
                    corr_rows(k),
                    ["", *[CN[o] for o in others]],
                    f"表 {i}e　和其他几块是不是一起涨跌（1 是完全一起，−1 是完全相反）",
                    "市场紧张的日子：恐慌指数收盘高于 25，或者标普离一年高点跌超过 10%。",
                ),
                ov,
                turn,
                role if is_prem else "",
            ]
        )
        sections.append(
            f"""<h2 id="m{k}">{i}. {CN[k]}</h2>
{lines(k)}{"" if is_prem else role}
{ch}
{fold(numbers, "展开看数字")}"""
        )
    # limits
    i = len(order) + 1
    lspecs = {
        "LIMITS|recorded": BookSpec(
            "M-050 里的仓位上限（底仓，单只最多 25%）",
            "用上限减去不用，底仓",
            "#555555",
            main=True,
            differs="规则",
        ),
        "LIMITS|candidate": BookSpec(
            "M-051 里的仓位上限（候选，单只最多 25%，总仓位最多 1.5 倍）",
            "用上限减去不用，候选",
            "#d62728",
            main=True,
            differs="规则",
        ),
    }
    lch = chart(
        {k: st[k] for k in lspecs},
        lspecs,
        "仓位上限让每本账多赚或少赚多少",
        f"图 {i}",
        same_vol="not-a-contest",
        not_a_contest="两条线各是一本账里用上限减去不用的差，不是比谁好",
    )
    lrows = [
        [
            "底仓",
            p(bind["recorded"]["etf_cap_share"], 0, False),
            "—",
            n(bind["recorded"]["gross_before_score"]),
            n(bind["recorded"]["gross_after_score"]),
            p(ra["A3 + 25% cap before the score"]["mean"], 2),
            p(O["LIMITS|recorded"]["falls_sum"], 2),
        ],
        [
            "候选",
            p(bind["candidate"]["etf_cap_share"], 0, False),
            p(bind["candidate"]["gross_cap_share"], 0, False),
            n(bind["candidate"]["gross_before_score"]),
            n(bind["candidate"]["gross_after_score"]),
            p(ca["A3 + 25% per ETF and 1.5x gross after the score"]["mean"], 2),
            p(O["LIMITS|candidate"]["falls_sum"], 2),
        ],
    ]
    lnum = table(
        lrows,
        [
            "哪本账",
            "碰到单只 25% 的月份",
            "碰到总仓位 1.5 倍的月份",
            "趋势分之前的总仓位（倍）",
            "趋势分之后",
            "每年赚多少",
            "四次大跌一共",
        ],
        f"表 {i}a　多常碰到上限，花多少",
    )
    lsay = says(
        "往下走，说明上限让这本账少赚了。",
        f"底仓几乎每个月都有一只基金碰到 25%，但砍掉的很少，每年 {p(ra['A3 + 25% cap before the score']['mean'], 2)}。候选先放大 3.66 倍，{p(bind['candidate']['gross_cap_share'], 0, False)} 的月份碰到 1.5 倍，每年 {p(ca['A3 + 25% per ETF and 1.5x gross after the score']['mean'], 2)}。",
    )
    sections.append(
        f"""<h2 id="mLIMITS">{i}. 仓位上限</h2>
<p class="what3"><b>做什么：</b>单只基金最多占 25%，整本账最多 1.5 倍，超出的放回现金。这是你定的风险上限，不是用来赚钱的。</p>
{lch}
{lsay}
{fold(lnum, "展开看数字")}
"""
    )
    v = F["VOLT"]
    sections.append(
        f"""<h2 id="mVOLT">{i + 1}. 按波动加减（没有用，只作说明）</h2>
<p>波动比平时高就少拿，低就多拿。有研究说这样更划算，但这些年夏普 {n(v['sharpe'])}，每年 {p(v['excess'], 2)}，所以两本账都没有用它。</p>"""
    )

    # ------------------------------------------------------------------------------------------------ summary table
    role_line = {
        "EQ": "敢扛大跌的报酬",
        "DURATION": "借得久的利息，股票大跌时常常涨",
        "CREDIT": "公司可能还不上钱的报酬，和股票一起跌",
        "COMMOD": "本该赚生产商付的钱，这些年亏",
        "GOLD": "和股票几乎没有关系",
        "TREND": "保险：跌的时候先让开",
        "STRESS": "信用债的保险",
        "DD": "守住你定的回撤线，这些年花钱",
    }
    summ = []
    for k in order:
        x = F[k]
        rr = (
            (
                p(rec[k]["capital_mean"], 0, False)
                + " / "
                + p(rec[k]["risk_share"], 0, False)
            )
            if k in rec
            else {"TREND": "用", "STRESS": "不用", "DD": "有，没用到"}[k]
        )
        cc = (
            (
                p(cand[k]["capital_mean"], 0, False)
                + " / "
                + p(cand[k]["risk_share"], 0, False)
            )
            if k in cand
            else {"TREND": "用", "STRESS": "用", "DD": "有"}[k]
        )
        summ.append(
            [
                f'<a href="#m{k}">{CN[k]}</a>',
                role_line[k],
                n(x["sharpe"]),
                p(x["excess"]),
                p(x["max_dd"]),
                p(x["2008"]),
                n(cor["all"][k]["EQ"]) if k != "EQ" else "—",
                rr,
                cc,
            ]
        )
    summ.append(
        [
            f'<a href="#mLIMITS">{CN["LIMITS"]}</a>',
            "你定的风险上限，不是用来赚钱的",
            "—",
            f"{p(ra['A3 + 25% cap before the score']['mean'], 2)} / {p(ca['A3 + 25% per ETF and 1.5x gross after the score']['mean'], 2)}",
            "—",
            "—",
            "—",
            "用",
            "用",
        ]
    )
    summ.append(
        [
            f'<a href="#mVOLT">{CN["VOLT"]}</a>',
            "没有用，只作说明",
            n(v["sharpe"]),
            p(v["excess"]),
            p(v["max_dd"]),
            p(v["2008"]),
            "—",
            "不用",
            "不用",
        ]
    )

    prov = [
        ["两本账的每日收益；上限、恐慌时换国债、跌多了减仓各赚多少", "从前一份归因研究保存的结果里读"],
        ["按波动加减的收益；一块里面怎么分钱；趋势分", "从更早一份研究保存的结果里读"],
        ["五块按当时以前的波动调大小后的每日收益；三条规则用在这五块上", "这次新算，只用到 2021-12-31"],
        ["看过整段历史再定大小的那一行（表 1a 到 5a 第二行）", "读保存的结果，只作比较"],
        ["各块的特点、相关、换手，占多少钱、多少风险", "这次新算，只是描述"],
        ["0.5 节的五级做法", f"当天已经试过，见{LADDER_LINK}，没有一种明显更好；这一页不重算"],
    ]
    toc = " ".join(f'<a href="#m{k}">{CN[k]}</a>' for k in [*order, "LIMITS", "VOLT"])
    formulas = f"""<ol>
<li>一块里面：$u_{{i,t}} = \\dfrac{{1/\\hat\\sigma_{{i,t}}}}{{\\sum_{{j\\in s}} 1/\\hat\\sigma_{{j,t}}}}$，$\\hat\\sigma$ 是过去 63 天的每日波动。</li>
<li>块和块之间：$N_s(\\Sigma N)_s = \\tfrac{{1}}{{5}}N^\\top\\Sigma N$，$\\Sigma$ 用过去 252 天估。</li>
<li>放大：$k_t = \\min(0.10/\\hat\\sigma_{{\\text{{账}}}},\\ 1.5/\\text{{总仓位}})$。</li>
<li>趋势分：$w_{{i,t}} = g_{{i,t}}\\,x_{{i,t}}$，$g_{{i,t}} = \\tfrac{{1}}{{2}}\\,\\mathrm{{clip}}(z_{{i,t}}, 0, 2)$，$z$ 是九个快慢趋势信号的平均（8 到 64 天的均线，20 到 320 天的突破）。</li>
<li>候选的股票：$0.2427\\,u^{{EQ}}_t \\times f_t$，$f_t \\le 1$，平均 {n(sfac)}；整体乘 $K = {K:.2f}$。</li>
</ol>{notation_table(NOTATION, delim=("$", "$"))}"""
    source = f"""{table(prov, ["数字从哪来", "怎么得到的"], "")}
<ul class="note">
<li>扣了成本：盈透证券分级佣金（按 10 万美元算），每边再加万分之五的滑点。月末收盘决定，第二天开盘成交，拿到下个月末。</li>
<li>两本账借钱付现金利率加 1.5%；一块单独看时只付现金利率。写着“没扣成本”的数没有扣。</li>
<li>一块单独看时，每个月末按过去 63 天的波动调大小，目标是每年 10%，所以它占的钱会变。</li>
<li>研究编号 G143，2026-12-16。代码在同一个文件夹：profile.py 算数，build_page.py 做这一页。</li>
</ul>"""
    body = f"""
<h1>底仓的钱是怎么分的？没有优化器，是几条固定规则一步步决定的</h1>
<!-- 主管的读法 goes here (lead) -->
<div class="warn">2026-12-16 · 用历史数据模拟，不是真实持仓 · 只看 2006-08 到 2021-12 · 收益都是比现金多赚的部分</div>
<p>两本账是现在的<b>底仓</b>，和股票拿得更多的<b>候选</b>。你问得对：这些规则有的有证据（每块冒一样大的险、趋势分、恐慌时换国债），有的没有，或者是花钱的（整体放大 3.66 倍、跌多了减仓）。</p>
{table(summ, ["哪一块", "是干什么的", "夏普", "每年比现金多赚", "最深跌多少", "2008 年", "和股票的相关", "底仓：占多少钱 / 多少风险", "候选：占多少钱 / 多少风险"], "表 B　每一块一行", "<b>占多少风险</b>：整本账每天的涨跌里，有多少来自这一块。<b>夏普</b>：每冒一份险赚多少，越高越好。前五块是买的东西，都先调到每年约 10% 的波动；后面几行是规则，数字是用它减去不用它。", cards=True)}
<p class="toc">跳到：<a href="#s0">0. 钱怎么分</a> {toc}</p>

<h2 id="s0">0. 钱是怎么一步步分的</h2>
<p>没有哪一步去算“哪一块过去赚得多就多给”。按下面几条规则重算，和两本账的实际走势几乎一样；之前那份归因表也不是新的优化器，只是把这些旧规则按块重写了一遍。</p>
<h3>0.1 底仓：五步</h3>
<ol>
<li><b>一块里面，波动小的多买。</b>一共五组：股票 5 只，国债 3 只，通胀保值国债 1 只，信用债 3 只，商品 6 只（含黄金白银）。</li>
<li><b>每组冒一样大的险。</b>国债波动小，所以钱最多，平均约 {p(r0['recorded']['notional_mean']['TERM'], 0, False)}；股票只有 {p(r0['recorded']['notional_mean']['EQ'], 0, False)}。</li>
<li><b>整体放大，再设上限。</b>目标是每年 10% 的波动，总共最多 1.5 倍，单只最多 25%。这一步以后平均 {n(bind['recorded']['gross_before_score'])} 倍。</li>
<li><b>趋势弱的少拿。</b>每只基金乘一个 0 到 1 的趋势分，平均 {n(O['TREND']['score_mean'])}，减掉的放现金。之后平均只剩 {n(bind['recorded']['gross_after_score'])} 倍，<b>也就是平均一半是现金</b>。</li>
<li><b>跌多了减仓。</b>从高点跌 10% 减半，跌 20% 清仓。这些年一次都没用到。</li>
</ol>
<h3>0.2 候选：有四处不同</h3>
<ol>
<li><b>股票单独多拿。</b>先按平均占 10% 的钱来定，再把它的风险压到 40% 以下（平均乘 {n(sfac)}）；整体放大、设上限以后，平均约占 {p(cand['EQ']['capital_mean'], 0, False)}。</li>
<li><b>整体放大 {K:.2f} 倍。</b>这个倍数是看过整段历史以后定的。趋势分之前平均 {n(bind['candidate']['gross_before_score'])} 倍，之后 {n(bind['candidate']['gross_after_score'])} 倍。</li>
<li><b>上限放在趋势分之后。</b>{p(bind['candidate']['etf_cap_share'], 0, False)} 的月份有基金碰到 25%，{p(bind['candidate']['gross_cap_share'], 0, False)} 的月份碰到 1.5 倍。<b>也就是说，候选账实际上大多由仓位上限决定，不由它自己的规则决定。</b></li>
<li><b>恐慌时把信用债换成国债</b>，拿 20 天。一共 {O['STRESS']['on_days']} 个交易日在用。</li>
</ol>
{fold(formulas, "点开看公式和符号")}
<h3>0.3 两本账走得怎么样，钱在各块之间怎么挪</h3>
{sec0_charts[0]}
{says("黑线是底仓。先选“同样波动”再和 60/40 比；最下面一格是钱放在哪几块。", "同样的波动下，1 元变成 2.32 元，60/40 是 3.01 元，标普是 2.25 元。钱大多在国债，股票常常很少。")}
{sec0_charts[1]}
{says("红线是候选，看法一样。", "同样的波动下，1 元变成 2.54 元，比底仓好，还是不如 60/40。后面单独看每一块，也没有一块赢过 60/40。")}
{table(share_rows, ["哪一块", "底仓：占多少钱", "底仓：占多少风险", "候选：占多少钱", "候选：占多少风险"], "表 0.1　每一块平均占多少钱、多少风险")}
{says("占的钱和占的风险常常差很多：国债钱多，但每一块钱的风险小。", "底仓的风险 45% 在国债，股票只有 14%；候选反过来，46% 在股票。这是平均数，每个月不同：股票在底仓里从 0 到 19%，在候选里从 0 到 79%。")}
<h3>0.4 每条规则有没有道理</h3>
{table(reason_rows, ["规则", "为什么这样做", "这些年的结果", "有没有证据"], "表 0.2　规则的理由和证据", cards=True)}
<h3>0.5 当时想换掉的规则（当天已经试过，见阶梯那一页，没有一种明显更好）</h3>
<p>现在的规则是起点。想法是一级一级试，每一级都要明显比上一级好、而且跌得不更深，才换上去。2026-12-16 当天五级都试过了，结果见{LADDER_LINK}。</p>
{fold(table(ladder, ["哪一级", "改什么", "公式", "要从数据里估几个数"], "表 0.3　五级做法"), "点开看五级做法")}
{''.join(sections)}
<h2>出处</h2>
{fold(source, "数字从哪来，怎么算的")}
<script>document.querySelectorAll("details").forEach(function(d){{d.addEventListener("toggle",function(){{
d.querySelectorAll(".js-plotly-plot").forEach(function(g){{Plotly.Plots.resize(g)}})}})}});</script>
"""
    page = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>底仓的钱是怎么分的</title>
{plotly_script()}
<script>window.MathJax={{tex:{{inlineMath:[['$','$']]}}}};</script>
<script defer src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-chtml.js"></script>
<style>
body{{font-family:"PingFang SC","Microsoft YaHei",sans-serif;max-width:1180px;margin:0 auto;padding:14px;color:#222;line-height:1.6}}
h1{{font-size:22px;margin:8px 0}}h2{{font-size:18px;border-bottom:2px solid #ddd;padding-bottom:4px;margin-top:34px}}h3{{font-size:15px;margin-top:20px}}
table{{border-collapse:collapse;font-size:12.5px;margin:6px 0}}td,th{{border:1px solid #ddd;padding:4px 6px;vertical-align:top}}
th{{background:#f4f4f4}}.tw{{overflow-x:auto}}.cap{{font-weight:bold;margin-top:16px}}.note{{font-size:12px;color:#666}}
.warn{{background:#fff6e5;border:1px solid #f0c36d;padding:8px 12px;border-radius:6px}}.what{{background:#f7f9fc;border:1px solid #cdd8ea;padding:8px 12px;border-radius:6px}}
.toc a{{margin-right:10px}}.how{{color:#555;font-size:13px}}.what3{{margin:4px 0}}
details{{margin:10px 0}}summary{{cursor:pointer;color:#1f5fbf}}
@media(max-width:640px){{.cards table,.cards tbody,.cards tr,.cards td{{display:block;width:auto}}.cards thead{{display:none}}
.cards tr{{border:1px solid #ddd;border-radius:6px;margin:8px 0;padding:6px 8px}}.cards td{{border:0;padding:2px 0}}
.cards td:first-child{{font-weight:bold}}.cards td:not(:first-child)::before{{content:attr(data-h) "：";color:#666}}}}
</style></head><body>{body}</body></html>"""
    (HERE / "modules.html").write_text(page, encoding="utf-8")
    print("modules.html", round(len(page.encode()) / 1024), "KB")


if __name__ == "__main__":
    main()
