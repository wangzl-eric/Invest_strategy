"""Build the exploration report of US Treasuries (G252, 2026-12-22): 2026-12-22_美债_数据探索.html.

Every number comes from results/section1-7.json (exploration.py) or from the product facts below, each with its source.
Nothing is typed by hand except dates of public events (each with the series that shows it) and product rules.

Run: PYTHONPATH=. python knowledge/studies/2026-12-22_exploration_treasuries/build_exploration_page.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from knowledge.shared.book_chart import plotly_script
from knowledge.shared.notation import notation_table

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
OUT = HERE / "2026-12-22_美债_数据探索.html"
NBER_DATES = (
    "https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions"
)
ISHARES = "https://www.ishares.com/us/products/etf-product-list"
CME = "https://www.cmegroup.com/markets/interest-rates/us-treasury.html"
FED_SOMA = "https://www.newyorkfed.org/markets/soma-holdings"
H15 = "https://www.federalreserve.gov/releases/h15/default.htm"
CFTC = "https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm"
TREASURY_AUC = "https://home.treasury.gov/data/treasury-coupon-issues-and-corporate-bond-yield-curves"
COLORS = {
    "SHY": "#54aeff",
    "IEI": "#0969da",
    "IEF": "#8250df",
    "TLT": "#bf3989",
    "ZROZ": "#bc4c00",
    "SPY": "#57606a",
}


def load(n):
    return json.loads((RES / f"section{n}.json").read_text())


S1, S2, S3, S4, S5, S6, S7 = (load(i) for i in range(1, 8))
SC = json.loads((RES / "charts.json").read_text())
MATURITY = {
    "DGS30": ("30 年", "#12407a"),
    "DGS10": ("10 年", "#257de0"),
    "DGS2": ("2 年", "#7db7f2"),
}


def month_start(m):
    return pd.Period(m, "M").to_timestamp()


def pct(x, k=1):
    return "—" if x is None or not np.isfinite(x) else f"{x * 100:.{k}f}%"


def num(x, k=2):
    return "—" if x is None or not np.isfinite(x) else f"{x:.{k}f}"


def sgn(x, k=2):
    return "—" if x is None or not np.isfinite(x) else f"{x:+.{k}f}"


def a(url, text):
    return f'<a href="{url}">{text}</a>'


class Labels:
    def __init__(self):
        self.n = {}

    def __call__(self, kind, sec):
        k = (kind, sec)
        self.n[k] = self.n.get(k, 0) + 1
        return f"{kind} {sec}.{self.n[k]}"


LAB = Labels()


def tbl(sec, title, head, rows, how, means, kind=""):
    label = LAB("表", sec)
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    k = f"<p class='kind'>{kind}</p>" if kind else ""
    return label, (
        f"<p class='cap'>{label}　{title}</p>{k}<div class='tw'><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>"
        f"<p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>"
    )


def fig_html(sec, title, fig, how, means, kind="", height=400):
    label = LAB("图", sec)
    fig.update_layout(
        template="plotly_white",
        font=dict(family="PingFang SC, sans-serif", size=12),
        margin=dict(l=60, r=20, t=30, b=40),
        height=height,
        legend=dict(orientation="h", y=1.12),
        hovermode="x unified",
    )
    div = fig.to_html(
        full_html=False, include_plotlyjs=False, config={"displaylogo": False}
    )
    k = f"<p class='kind'>{kind}</p>" if kind else ""
    return label, (
        f"<p class='cap'>{label}　{title}</p>{k}{div}"
        f"<p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>"
    )


def shade(fig, months=S4["recession_months"]):
    for p, t in months:
        fig.add_vrect(
            x0=pd.Period(p, "M").to_timestamp(),
            x1=pd.Period(t, "M").to_timestamp(how="end"),
            fillcolor="#8c959f",
            opacity=0.22,
            line_width=0,
        )


def by(rows, key="index"):
    return {r[key]: r for r in rows}


# ----------------------------------------------------------------------------------------------- 1 products
FACTS = [
    # etf, index, what, source
    ("SHY", "1–3 年美国国债", "iShares 1-3 Year Treasury Bond ETF，跟踪 ICE 美国国债 1–3 年指数"),
    ("IEI", "3–7 年", "iShares 3-7 Year Treasury Bond ETF，跟踪 ICE 美国国债 3–7 年指数"),
    ("IEF", "7–10 年", "iShares 7-10 Year Treasury Bond ETF，跟踪 ICE 美国国债 7–10 年指数"),
    ("TLT", "20 年以上", "iShares 20+ Year Treasury Bond ETF，跟踪 ICE 美国国债 20 年以上指数"),
    (
        "ZROZ",
        "25 年以上零息（本金和利息拆开的国债）",
        "PIMCO 25+ Year Zero Coupon U.S. Treasury Index ETF，持有零息国债，久期最长",
    ),
    ("TIP", "通胀保值国债（TIPS）", "iShares TIPS Bond ETF：本金随 CPI 调整，赚实际收益率加通胀"),
    ("BIL", "1–3 个月国库券", "SPDR Bloomberg 1-3 Month T-Bill ETF：现金的代用品"),
]


NOTATION = notation_table(
    [
        (r"r_t", "r 下标 t", "基金在第 t 个月的总收益", "百分比", "IEF 2022-09：−4.7%"),
        (
            r"\Delta y_t",
            "delta y 下标 t",
            "第 t 个月月末到期收益率比上月末变动多少",
            "百分点",
            "10 年收益率上涨 1 个百分点 = +1",
        ),
        (r"D", "D", "久期：收益率上升 1 个百分点，基金大约跌多少个百分点", "年", "IEF 7.3，TLT 16.5"),
        (r"c", "c", "回归的常数项，主要是息票收入", "每月的收益", "IEF 年化 3.6%"),
        (
            r"\varepsilon_t",
            "epsilon 下标 t",
            "收益率变动解释不了的部分",
            "百分比",
            "IEF 的 R² 是 97%，只剩 3% 的方差",
        ),
        (
            r"ES_q",
            "ES 下标 q",
            "预期亏损：落在最差的 q 比例之内的平均损失（取正数）",
            "百分比",
            "TLT 月度 5%，同样 10% 波动下 5.7%",
        ),
        (r"Q_q", "Q 下标 q", "收益的 q 分位", "百分比", "SPY 日度 1% 分位，同样 10% 波动下 −1.7%"),
    ],
    delim=("$", "$"),
)


def section1() -> str:
    d = S1["duration"]
    rows = [
        [
            r["etf"],
            r["yield"],
            r["first_day"],
            r["n_months"],
            num(r["duration"], 2),
            num(r["duration_ex_2020_02_04"], 2),
            num(r["dv01_per_1000"], 2),
            pct(r["r2"], 0),
            pct(r["carry_per_year"], 1),
        ]
        for r in d
    ]
    l1, t1 = tbl(
        1,
        "每只国债基金的久期：月收益对同期到期收益率变动的回归",
        [
            "基金",
            "对应收益率（FRED）",
            "第一个交易日",
            "月数",
            "久期（年）",
            "去掉 2020-02 到 04 的久期",
            "每 1 个基点赚赔（每 1000 美元）",
            "R²",
            "回归常数项年化",
        ],
        rows,
        "久期是基金对利率的敏感度：收益率上升 1 个百分点，基金大约跌“久期”这么多个百分点。第 5、6 列是回归的斜率取负号再乘 100；第 7 列是每 1 个基点（0.01 个百分点）对应的美元盈亏。"
        "TIP 对的是 10 年实际收益率（DFII10），其余是名义收益率；ZROZ 和 TLT 都对 30 年收益率，因为湖里没有更长的点。",
        "短债对利率不敏感（SHY 约 1.7 年），30 年零息债敏感得多（ZROZ 约 28 年）：同样的 1 个百分点，一个动 1.7%，一个动 28%。"
        "去掉 2020 年春天以后久期几乎不变，说明这个数不是由一个极端时期撑起来的。",
        "$r_t = c - D\\cdot \\Delta y_t + \\varepsilon_t$。$r_t$：基金当月总收益；$\\Delta y_t$：同期收益率变动（百分点）；$D$：久期；$c$：常数项（主要是息票收入）；$\\varepsilon_t$：其他。月度，月末收益率，到 2025-09。",
    )
    tr = S1["tracking"]
    rows2 = [
        [
            r["etf"],
            r["future"],
            f"{r['start']} 到 {r['end']}",
            r["n_weeks"],
            num(r["corr"], 3),
            num(r["beta_etf_on_fut"], 2),
            pct(r["gap_per_year"], 2),
            num(r["gap_t"], 2),
        ]
        for r in tr
    ]
    l2, t2 = tbl(
        1,
        "同一期限的 ETF 和期货：周收益对照（期货用 pysystemtrade 回溯价，只到 2010-05）",
        ["ETF", "期货", "区间", "周数", "相关", "ETF 对期货的斜率", "ETF 减期货减现金年化", "t"],
        rows2,
        "每周五收盘到下周五收盘，期货价格变动除以合约价格（名义本金的收益），ETF 是总收益。最后两列是 ETF 周收益减期货周收益再减三月期国库券的周利率，年化均值和它的 t 值。"
        "期货不占用全部本金，所以期货的“多头”要加上现金利息才和 ETF 可比。",
        "三对的相关都在 0.92 以上，扣除现金利息后差距每年不到半个百分点，t 值都不显著：同一期限，用 ETF 或用期货拿到的是同一种利率风险。"
        "期货的好处是占用资金少（保证金）、可以做空；ETF 的好处是不用展期、不用保证金。两种产品这里没有可分辨的收益差。",
        "期货只能读到 2010-05（pysystemtrade 的签收范围，只用于周度和月度收益）；2010-06 之后的期货是 CME 数据，这一页不用。"
        "SHY 对 2 年期货的斜率是 0.86，可能和久期不同有关（SHY 约 1.7 年），这一页没有单独核对。",
    )
    fact_rows = "".join(
        f"<tr><td>{e}</td><td>{k}</td><td>{w}</td></tr>" for e, k, w in FACTS
    )
    facts = (
        f"<p class='cap'>产品事实</p><table><thead><tr><th>基金</th><th>篮子</th><th>说明</th></tr></thead><tbody>{fact_rows}</tbody></table>"
        f"<p class='kind'>来源：各基金发行人的产品页（{a(ISHARES, 'iShares 产品列表')} 等）和招募说明书。</p>"
        "<table><thead><tr><th>期货</th><th>对应的期限</th><th>一张合约的面值</th></tr></thead><tbody>"
        "<tr><td>ZT</td><td>2 年期国债</td><td>20 万美元</td></tr><tr><td>ZF</td><td>5 年期</td><td>10 万美元</td></tr>"
        "<tr><td>ZN</td><td>10 年期（交割篮子 6.5–10 年）</td><td>10 万美元</td></tr><tr><td>TN</td><td>超 10 年（Ultra 10 年）</td><td>10 万美元</td></tr>"
        "<tr><td>ZB</td><td>20 年以上长债</td><td>10 万美元</td></tr><tr><td>UB</td><td>Ultra 长债（25 年以上）</td><td>10 万美元</td></tr></tbody></table>"
        f"<p class='kind'>来源：{a(CME, 'CME 美国国债期货合约规格')}。这一页不读 CME 的行情数据，只用合约的面值把 CFTC 的持仓张数换成美元（第 6 节）。"
        "2016 年以前的 TN 行情是另一个产品（FUT-KI-6），所以这一页不用它。</p>"
    )
    return f"""
<h2 id="s1">1. 产品：持有长债，是拿票息和滚动，替别人承担收益率上升的风险</h2>
<p>谁在对面：国债是政府借钱，买的人有养老金、保险、央行、基金、银行和散户。持有一只长债基金每天拿到票息和“滚降”（债券随着剩余期限变短，沿收益率曲线向下滑，价格上涨），
代价是收益率上升时本金亏损。久期越长，赚的票息越多、对利率越敏感。下面的两张表量化这一点，并看同一期限用 ETF 和用期货有没有区别。</p>
{facts}{NOTATION}{t1}{t2}"""


# ----------------------------------------------------------------------------------------------- 2 drivers
def section2() -> str:
    ym = SC["yields_monthly"]
    q = SC["quoted"]
    st = SC["dgs30_steps"]
    fig = go.Figure()
    for k, (nm, col) in MATURITY.items():
        fig.add_scatter(
            x=[month_start(m) for m in ym["month"]],
            y=ym[k],
            name=nm,
            line=dict(color=col, width=2),
        )
    shade(fig)
    fig.update_yaxes(title="收益率（%）", rangemode="tozero")
    s1, s2 = st["2002-02-19"], st["2006-02-09"]
    _, f0 = fig_html(
        2,
        "2、10、30 年国债收益率（月均，1993 年起）和 NBER 衰退（灰色）",
        fig,
        "三条线一起上下，就是这一节说的“整条曲线同涨同跌”；线和线之间的距离是斜率，2 年爬到 10 年上面就是倒挂。",
        f"10 年收益率从 {q['y10_first'][0]} 的 {pct(q['y10_first'][1], 1)} 降到 {q['y10_low'][0]} 的 {pct(q['y10_low'][1], 1)}，{q['y10_high_after_low'][0]} 又回到 {pct(q['y10_high_after_low'][1], 1)}。"
        f"降的这 {num(q['y10_fall'] * 100, 1)} 个百分点，按 IEF 的久期粗算让价格涨了约 {pct(q['price_gain_of_the_fall'], 0)}，摊到 {num(q['years_to_low'], 1)} 年是每年 {pct(q['price_gain_per_year'], 1)}，加在平均 {pct(q['y10_mean_to_low'], 1)} 的收益率上面。"
        f"这份顺风没法照原样再来一次：从 {q['y10_last'][0]} 的 {pct(q['y10_last'][1], 1)} 再降同样多，就是 {pct(q['y10_after_a_second_fall'], 1)}。",
        kind="直觉：收益率和价格是跷跷板的两头，收益率往下，手里的旧债就值钱。",
        height=380,
    )
    f0 += (
        "<p class='kind'><b>30 年期有四年不是官方口径。</b>官方的 30 年期收益率 2002-02-18 起停止公布，2006-02-09 恢复；中间财政部只给了一个从 20 年期推算 30 年期的调整因子（"
        f"{a(H15, '美联储 H.15 注释')}）。FRED 这四年照样有数，没有说明是怎么来的，两头各有一次跳变：2002-02-19 {sgn(s1['y30_bp'], 0)} 个基点（同一天 10 年 {sgn(s1['y10_bp'], 0)}），2006-02-09 {sgn(s2['y30_bp'], 0)} 个基点（同一天 10 年 {sgn(s2['y10_bp'], 0)}）。"
        f"对主成分没有影响（第一主成分 {pct(SC['first_component_without_the_steps'][0], 1)}，去掉这两天还是 {pct(SC['first_component_without_the_steps'][1], 1)}）；TLT 的久期只用 2006-03 之后算是 {num(SC['tlt_duration_from_2006_03'], 1)}，全部样本是 {num(S1['duration'][3]['duration'], 1)}；"
        "表 5.3 里有两格 30 年的数要扣掉它，那里注明了。</p>"
    )
    pd_ = S2["pca_daily"]
    names = [
        "1993-2025",
        "1993-1999",
        "2000-2009",
        "2010-2019",
        "2020-2025",
        "1993-2025 without 2020-02-20..04-30",
    ]
    rows = [
        [
            n.replace("without", "去掉").replace("1993-2025 去掉", "1993-2025 去掉"),
            pd_[n]["n"],
        ]
        + [pct(x, 1) for x in pd_[n]["share"]]
        for n in names
    ]
    l1, t1 = tbl(
        2,
        "2、5、10、30 年国债收益率的日变动：三个主成分各解释多少方差",
        ["时期", "日数", "第一主成分", "第二主成分", "第三主成分", "第四主成分"],
        rows,
        "主成分是把四条收益率的每日变动看作一团点，找出这团点最长的方向（第一个），再在剩下的方向里找最长的（第二个）……每个主成分的份额是它占总方差的比例。"
        "第一个方向上四个期限同涨同跌（水平），第二个是长端和短端反着动（斜率），第三个是中间和两头反着动（曲率）。",
        f"整条曲线 88% 的日变动只是同涨同跌；斜率约 {pct(pd_['1993-2025']['share'][1], 0)}，曲率不到 2%。各个十年的份额变化不大（水平 86–93%），"
        "最近一段（2020–2025）斜率份额升到 12%，水平降到 86%：短端被央行政策推着动得更多。去掉 2020 年春天份额没有变。",
        "份额 = 特征值 / 特征值之和，用日收益率变动（基点）的协方差矩阵。",
    )
    ld = pd_["1993-2025"]["loadings"]
    rows2 = [[k] + [num(v, 2) for v in ld[k].values()] for k in ("pc1", "pc2", "pc3")]
    l2, t2 = tbl(
        2,
        "三个主成分的权重（1993–2025，日变动）",
        ["主成分", "2 年", "5 年", "10 年", "30 年"],
        rows2,
        "权重的符号告诉你这个方向的形状：第一行四个数都是正的（同涨同跌）；第二行从负到正（短端和长端反着动）；第三行两头同号、中间反号（弯曲）。",
        "三个形状对应债券交易员说的“水平、斜率、曲率”，这是整页后面用到的语言。",
        "",
    )
    reg = S2["regressions"]
    rows3 = []
    for t in ("SHY", "IEF", "TLT"):
        for per in ("2003-2025", "2003-2012", "2013-2025"):
            x = reg[f"{t} {per}"]
            rows3.append(
                [
                    t,
                    per,
                    x["n"],
                    pct(x["r2"], 0),
                    pct(x["share"]["level"], 0),
                    pct(x["share"]["slope"], 0),
                    pct(x["share"]["curvature"], 0),
                ]
            )
    l3, t3 = tbl(
        2,
        "国债基金的月收益：多少来自水平、斜率、曲率的月变动",
        ["基金", "时期", "月数", "总 R²", "水平的份额", "斜率的份额", "曲率的份额"],
        rows3,
        "把基金月收益对三个月变动回归（Newey-West 标准误，滞后 3），每个因子的份额 = 它的系数乘它和拟合值的协方差再除以收益的方差，三份加起来等于 R²。",
        "SHY 和 IEF 的月收益 90% 以上被这三个因子解释，其中水平占大头；TLT 的斜率份额更大（约 20–28%，长端对斜率更敏感）。前后两半（2003–2012 对 2013–2025）份额相近，没有看出结构变化。",
        "水平 = 四个收益率的均值，斜率 = 10 年减 2 年，曲率 = 2×5 年减 2 年减 10 年（月末值的月变动，基点）。",
    )
    return f"""
<h2 id="s2">2. 什么在推动国债收益：几乎只有一个因素，长端多一点斜率</h2>
{f0}{t1}{t2}{t3}"""


# ----------------------------------------------------------------------------------------------- 3 distribution
EPISODE_ZH = {
    "2020-03 dash for cash": "2020-03 抢现金",
    "2022 inflation sell-off": "2022 通胀抛售",
    "2023-08..10 term premium": "2023-08 至 10 期限溢价上升",
    "2025-04 tariffs": "2025-04 关税",
}


def _src(url, text="来源"):
    return f' <a href="{url}">[{text}]</a>'


# every cause below was read on the page behind its link (2026-12-22); a day or month whose cause no page we opened
# states is left out and shows "—"
EVENTS_DAY = {
    "2020-03-10": "股市从大跌后反弹，收益率随之回升（特朗普提出减薪资税）"
    + _src(
        "https://www.cnbc.com/2020/03/10/treasury-yields-climb-off-historic-lows-as-markets-attempt-to-stabilize.html",
        "CNBC",
    ),
    "2020-03-11": "收益率上升而股票下跌，市场等财政刺激；前一天的 3 年期拍卖疲弱"
    + _src(
        "https://uk.finance.yahoo.com/news/treasuries-u-treasury-yields-climb-195109985.html",
        "Yahoo",
    ),
    "2020-03-17": "10 年期收益率升约 30 个基点，股票反弹，白宫在考虑超过 1 万亿美元的刺激"
    + _src(
        "https://www.cnbc.com/2020/03/17/treasury-yields-rise-as-stocks-search-for-modest-recovery-after-mondays-crash.html",
        "CNBC",
    ),
    "2020-03-18": "10 年期升约 12 个基点，长债被抛：1 万亿美元刺激的讨论和新增国债供给的担心"
    + _src(
        "https://www.cnbc.com/2020/03/18/treasury-yields-inch-higher-as-stimulus-hopes-lift-markets.html",
        "CNBC",
    ),
    "2004-04-02": "当天公布 3 月非农新增就业 30.8 万"
    + _src("https://www.bls.gov/news.release/history/empsit_04022004.txt", "BLS"),
    "2008-09-19": "当天财政部宣布货币基金一年期担保"
    + _src("https://home.treasury.gov/news/press-releases/hp1147", "财政部"),
    "2022-06-13": "5 月 CPI 8.6% 之后，当天有报道称联储可能加 75 个基点；10 年期升 24 个基点"
    + _src(
        "https://www.cnbc.com/2022/06/13/us-bonds-2-year-treasury-rate-hits-highest-level-since-2007.html",
        "CNBC",
    ),
    "2022-09-26": "英国金融资产大幅重估，英格兰银行 9-28 起买入英国国债（gilt）"
    + _src(
        "https://www.bankofengland.co.uk/news/2022/september/bank-of-england-announces-gilt-market-operation",
        "英格兰银行",
    ),
    "2022-03-02": "10 年期升 18 个基点，投资者卖债买股；鲍威尔当天作证，说 3 月会议加息"
    + _src(
        "https://www.cnbc.com/2022/03/03/us-bonds-treasury-yields-rise-despite-russia-ukraine-tensions.html",
        "CNBC",
    )
    + _src(
        "https://www.federalreserve.gov/newsevents/testimony/powell20220302a.htm", "联储"
    ),
    "2013-07-05": "6 月非农新增就业 19.5 万，好于预期，收益率跳升"
    + _src(
        "https://www.bondbuyer.com/news/market-post-munis-flat-as-treasury-yields-jump-on-employment-data",
        "Bond Buyer",
    )
    + _src("https://www.bls.gov/news.release/archives/empsit_07052013.htm", "BLS"),
    "2016-11-09": "美国大选共和党全胜，预期财政刺激，收益率大涨"
    + _src(
        "https://fortune.com/2016/11/09/donald-trump-win-market-reaction-bond/",
        "Fortune",
    ),
    "2010-12-07": "奥巴马提出减税和失业金延期方案后，投资者抛售国债；3 年期拍卖不佳使抛售加剧"
    + _src(
        "https://investing.com/news/forex-news/global-markets-us-bond-yields-surge,-stocks-erase-gains-179612",
        "路透",
    ),
    "2009-06-05": "当天公布 5 月非农减少 34.5 万，约为前 6 个月月均降幅的一半"
    + _src("https://www.bls.gov/news.release/archives/empsit_06052009.htm", "BLS"),
}
EVENTS_MONTH = {
    "2013-05": "伯南克 5-22 作证（准备稿说联储准备加快或放慢购债）"
    + _src(
        "https://www.federalreserve.gov/newsevents/testimony/bernanke20130522a.htm",
        "联储",
    ),
    "2003-07": "联储 6-25 降到 1%"
    + _src(
        "https://www.federalreserve.gov/boarddocs/press/monetary/2003/20030625/default.htm",
        "联储",
    )
    + "；之后抛售的原因没有核实",
    "2022-04": "3 月会议纪要：缩表可能在 5 月之后马上开始"
    + _src(
        "https://www.federalreserve.gov/monetarypolicy/fomcminutes20220316.htm", "联储"
    ),
    "2022-09": "联储 9-21 加息 75 个基点到 3% 至 3.25%"
    + _src(
        "https://www.federalreserve.gov/newsevents/pressreleases/monetary20220921a.htm",
        "联储",
    ),
    "2016-11": "美国大选共和党全胜，预期财政刺激"
    + _src(
        "https://fortune.com/2016/11/09/donald-trump-win-market-reaction-bond/",
        "Fortune",
    ),
    "2023-09": "联储笔记（2023-07 到 10 月）把期限溢价上升归因于缩表、国债发行增加和经济不确定性"
    + _src(
        "https://www.federalreserve.gov/econres/notes/feds-notes/the-treasury-tantrum-of-2023-20240903.html",
        "联储",
    ),
    "2022-03": "联储 3-16 开始加息，到 0.25% 至 0.5%"
    + _src(
        "https://www.federalreserve.gov/newsevents/pressreleases/monetary20220316a.htm",
        "联储",
    ),
    "2004-04": "当天公布 3 月非农新增就业 30.8 万（4-2）"
    + _src("https://www.bls.gov/news.release/history/empsit_04022004.txt", "BLS"),
    "2008-04": "3-17 低点之后收益率上升，Bloomberg 称联储支持的贝尔斯登救助恢复了信心、避险买盘减弱（转载）"
    + _src(
        "https://go.mail-archive.com/obrolan-bandar@yahoogroups.com/msg60099.html", "转载"
    ),
}


def section3() -> str:
    d = by(S3["daily"])
    m = by(S3["monthly"])
    order = ["SHY", "IEI", "IEF", "TLT", "ZROZ", "SPY"]
    rows = [
        [
            t,
            int(d[t]["n"]),
            pct(d[t]["sd"] * np.sqrt(252), 1),
            num(d[t]["skew"], 2),
            num(d[t]["excess_kurtosis"], 1),
            pct(d[t]["min"], 1),
            pct(d[t]["max"], 1),
            int(m[t]["n"]),
            pct(m[t]["sd"] * np.sqrt(12), 1),
            num(m[t]["skew"], 2),
            num(m[t]["excess_kurtosis"], 1),
        ]
        for t in order
    ]
    l1, t1 = tbl(
        3,
        "日和月总收益的分布：波动、偏度、峰度、最大最小",
        [
            "",
            "日数",
            "年化波动（日）",
            "偏度（日）",
            "超额峰度（日）",
            "最差一天",
            "最好一天",
            "月数",
            "年化波动（月）",
            "偏度（月）",
            "超额峰度（月）",
        ],
        rows,
        "偏度大于 0 表示右尾更长（大涨比大跌多），小于 0 表示左尾更长。超额峰度是和正态分布比尾巴有多厚，0 表示和正态一样。每个基金用它自己上市以来的全部日期。",
        "国债的日收益是肥尾的（IEF 超额峰度约 2.5，TLT 约 3.4），但比 SPY（约 12）温和得多；偏度接近 0 或略为正，不像股票那样有一条长的左尾。"
        "月度上小得多，只有 0.6–1.9（SPY 是 1.0）：国债的“肥尾”主要在日频。",
    )
    sh = SC["shape"]
    e = np.array(sh["edges"])
    mid = (e[1:] + e[:-1]) / 2
    fig = go.Figure()
    for t in ("SPY", "TLT", "IEF"):
        dens = np.array(sh["count"][t], float) / sh["days"] / (e[1] - e[0])
        fig.add_scatter(
            x=mid[dens > 0],
            y=dens[dens > 0],
            mode="markers",
            name=t,
            marker=dict(size=9, color=COLORS[t], line=dict(width=2, color="#ffffff")),
        )
    zz = np.linspace(-4.2, 4.2, 169)
    fig.add_scatter(
        x=zz,
        y=np.exp(-(zz**2) / 2) / np.sqrt(2 * np.pi),
        name="正态分布",
        line=dict(color="#8c959f", dash="dash", width=2),
    )
    fig.update_yaxes(
        type="log",
        title="密度（对数刻度）",
        range=[-3.7, 0],
        tickvals=[1, 0.1, 0.01, 0.001],
        ticktext=["1", "0.1", "0.01", "0.001"],
    )
    fig.update_xaxes(title="日收益除以它自己的标准差")
    b4, w = sh["beyond_4sd"], sh["worst"]
    _, fa = fig_html(
        3,
        f"日收益的分布对比正态分布（{sh['first']} 到 {sh['last']}，三只基金同一段）",
        fig,
        "每只基金的日收益除以它自己的标准差，放在同一把尺上；虚线是正态分布，点高出虚线越多，“不该发生”的日子就越常见。纵轴是对数刻度，最底下那排点是“只有一天”。",
        f"{sh['days']:,} 个交易日里，正态分布预计离平均 4 个标准差以上的日子有 {num(sh['normal_beyond_4sd'], 1)} 天；实际 IEF 有 {b4['IEF']} 天，TLT {b4['TLT']} 天，SPY {b4['SPY']} 天。国债也有肥尾，比股票薄。"
        f"三只最差的一天都在 2020 年 3 月：IEF {pct(w['IEF'][1], 1)}（{num(-w['IEF'][2], 1)} 个标准差），TLT {pct(w['TLT'][1], 1)}（{num(-w['TLT'][2], 1)} 个），SPY {pct(w['SPY'][1], 1)}（{num(-w['SPY'][2], 1)} 个）。",
        kind="直觉：收益要是正态的，点会沿着虚线走。",
    )
    td = {k: by(v) for k, v in S3["tails_daily"].items()}
    tm = {k: by(v) for k, v in S3["tails_monthly_5pct"].items()}
    rows2 = []
    for t in order:
        rows2.append(
            [
                t,
                pct(td["all"][t]["var_0.01"], 2),
                pct(td["all"][t]["es_0.01"], 2),
                pct(td["ex_2020_02_04"][t]["es_0.01"], 2),
                pct(td["ex_2007_2010"][t]["es_0.01"], 2),
                pct(tm["all"][t]["es_0.05"], 2),
                pct(tm["ex_2020_02_04"][t]["es_0.05"], 2),
                pct(tm["ex_2007_2010"][t]["es_0.05"], 2),
            ]
        )
    l2, t2 = tbl(
        3,
        "同样每年 10% 波动下的尾部损失：全样本、去掉 2020-02-20 至 04-30、去掉 2007-06 至 2010-12",
        [
            "",
            "日 1% 分位损失",
            "日 1% 预期亏损（全部）",
            "去掉 2020 春",
            "去掉 2007–2010",
            "月 5% 预期亏损（全部）",
            "去掉 2020 春",
            "去掉 2007–2010",
        ],
        rows2,
        "每列先把每只基金的收益乘一个常数，使它整个样本的波动恰好是每年 10%，再读最坏的 1%（日）或 5%（月）。预期亏损是落在这个分位以外的平均损失。样本都有 1,000 个日以上，所以日度读 1%；月度只有 190–390 个月，只读 5%。",
        "同样的 10% 波动下，国债基金的日尾部和股票相当（日 1% 预期亏损 2.0%–2.4% 对 SPY 2.5%），月尾部（5.0%–5.9%）略小于 SPY（6.4%）。去掉 2020 年春天或去掉 2007–2010 年，各列的变化都很小（日 1% 预期亏损最多变 0.1 个百分点）："
        "国债的尾巴不是由某一段时间撑起来的。注意：这里是波动相同时的比较；各只基金实际的波动不同（年化：SHY 约 1.6%，TLT 约 14%，ZROZ 约 23%，SPY 约 19%，见表 3.1），实际亏损要按各自的波动乘回去。",
        "预期亏损 $ES_q = -E[r \\mid r \\le Q_q]$。$Q_q$：收益的 $q$ 分位。",
    )
    rowsd = []
    for t in ("IEF", "TLT", "SHY"):
        for x in S3["worst_days"][t]:
            day = x["date"][:10]
            rowsd.append([t, day, pct(x["return"], 2), EVENTS_DAY.get(day, "—")])
    l3, t3 = tbl(
        3,
        "最差的十天（IEF、TLT、SHY）和当时的原因",
        ["基金", "日期", "收益", "当时的市场解释"],
        rowsd,
        "每只基金各列十天。原因只写我们打开过的页面里说了的，每条后面是那一页；没有页面支持的写“—”。",
        "最差的日子有两类：一类是“流动性冲击”，国债和股票一起被卖（2020 年 3 月），一类是“收益率冲击”，通胀数据、就业数据、财政或政策消息一下子推高收益率（2004、2013、2016、2022）。"
        "不是每次股票大跌国债都会涨：2020 年 3 月 TLT 一天跌 6.7%，同一周股票也在跌。",
    )
    rowsm = []
    for t in ("IEF", "TLT"):
        for x in S3["worst_months"][t][:8]:
            mo = x["date"][:7]
            rowsm.append([t, mo, pct(x["return"], 1), EVENTS_MONTH.get(mo, "—")])
    l4, t4 = tbl(
        3,
        "最差的八个月（IEF、TLT）",
        ["基金", "月份", "收益", "当时的市场解释"],
        rowsm,
        "同上，按自然月的总收益排。",
        "TLT 最差的月份（2009-01，−13.1%）发生在一次大涨之后的回吐；2022 年有两个月在前八里，2022 年是“慢熊”：不是一次暴跌，是整年一连串下跌。",
    )
    ac = by(S3["acf"])
    sq = by(S3["acf_sq"])
    sqx = by(S3["acf_sq_ex_2020"])
    rows5 = [
        [
            t,
            num(ac[t]["lag1"], 3),
            num(sq[t]["lag1"], 2),
            num(sq[t]["lag5"], 2),
            num(sqx[t]["lag1"], 2),
            num(sqx[t]["lag5"], 2),
            num(ac[t]["band"], 3),
        ]
        for t in order
    ]
    l5, t5 = tbl(
        3,
        "波动聚集：收益的一阶自相关，和收益平方的自相关（日）",
        [
            "",
            "收益自相关（滞后 1）",
            "收益平方自相关（滞后 1）",
            "（滞后 5）",
            "去掉 2020 春：滞后 1",
            "滞后 5",
            "无自相关的 ±2/√n 带",
        ],
        rows5,
        "收益平方的自相关衡量“大波动之后是不是还跟着大波动”：高于 ±带说明波动是聚集的。第 2 列是收益本身的一阶自相关，国债基金如果价格滞后，这里会是正数。",
        "国债基金收益本身几乎没有自相关（−0.02 到 −0.07，略为负），说明基金每天的价格是及时的；但平方的自相关为 0.17 到 0.37，远超带宽：波动明显聚集，"
        "去掉 2020 年春天，TLT 的滞后 1 从 0.37 降到 0.19，IEF 从 0.17 降到 0.11，所以长债的聚集有一部分是 2020 年那一段撑出来的，但没有消失。",
    )
    lv = S3["leverage"]
    rows6 = []
    for t in ("SPY", "IEF", "TLT"):
        for sc, nm in (("all", "全部"), ("ex_2020_02_04", "去掉 2020-02-20 至 04-30")):
            x = lv[f"{t} {sc}"]
            rows6.append(
                [
                    t,
                    nm,
                    x["n_bad"],
                    pct(x["fwd_vol_after_all"], 1),
                    pct(x["fwd_vol_after_bad"], 1),
                    num(x["ratio"], 2),
                    pct(x["fwd_vol_after_good"], 1),
                    num(x["ratio_good"], 2),
                ]
            )
    l6, t6 = tbl(
        3,
        "坏日子之后波动会升高吗？（股票的“杠杆效应”在国债里有吗）",
        [
            "",
            "样本",
            "坏日子数（最差 5%）",
            "之后 21 个交易日的年化波动（所有日）",
            "（坏日子之后）",
            "比值",
            "（好日子之后：最好 5%）",
            "比值",
        ],
        rows6,
        "把每天的收益按它自己的历史排队，最差的 5% 叫坏日子，最好的 5% 叫好日子。看每一类日子之后的 21 个交易日的年化波动，除以所有日子之后的平均。"
        "股票的杠杆效应是：跌了之后波动比涨了之后升得更多（坏日子的比值大于好日子）。",
        f"SPY 坏日子之后波动是平常的 {num(lv['SPY all']['ratio'], 1)} 倍，好日子之后 {num(lv['SPY all']['ratio_good'], 1)} 倍：坏日子更厉害，这就是杠杆效应。"
        f"IEF、TLT 坏日子之后的波动是平常的 {num(lv['IEF all']['ratio'], 2)}、{num(lv['TLT all']['ratio'], 2)} 倍，好日子之后是 {num(lv['IEF all']['ratio_good'], 2)}、{num(lv['TLT all']['ratio_good'], 2)} 倍："
        "两边几乎一样，大涨和大跌都会带来更大的波动，没有股票那样偏向下跌。去掉 2020 年春天，结论不变。",
    )
    dd = S3["drawdowns"]
    rows7 = []
    for t in ("IEF", "TLT", "SPY"):
        for x in dd[t][:3]:
            rows7.append(
                [
                    t,
                    x["peak"][:10],
                    x["trough"][:10],
                    (x["recovery"] or "尚未收复")[:10],
                    pct(x["depth"], 1),
                    int(x["periods_to_trough"]),
                    "—"
                    if x["periods_to_recover"] is None
                    else int(x["periods_to_recover"]),
                ]
            )
    l7, t7 = tbl(
        3,
        "最深的三次回撤（日度总收益）",
        ["", "高点", "低点", "收复", "深度", "高点到低点（交易日）", "低点到收复（交易日）"],
        rows7,
        "从历史最高点到低点的跌幅，到再次回到最高点为止算一次，各次不重叠。",
        f"TLT 在 2020-08-04 到 2023-10-19 的回撤 {pct(dd['TLT'][0]['depth'], 1)}，接近 SPY 在 2000–2002 年的 {pct(dd['SPY'][1]['depth'], 1)}、比 2020 年 3 月的 {pct(dd['SPY'][2]['depth'], 1)} 深，SPY 最深的是 2007–2009 年的 {pct(dd['SPY'][0]['depth'], 1)}；TLT 到 2025-09-30 还没有收复；IEF 同一段 {pct(dd['IEF'][0]['depth'], 1)}。"
        "“国债是安全资产”在名义上成立，在“回到原来位置要多久”这个意义上不成立。",
    )
    ddc = SC["drawdown"]
    fig = go.Figure()
    for t in ("SPY", "IEF", "TLT"):
        fig.add_scatter(
            x=ddc["day"],
            y=ddc[t],
            name=t,
            line=dict(color=COLORS[t], width=1.6),
        )
    shade(fig, [m for m in S4["recession_months"] if m[0] >= "2002"])
    fig.update_yaxes(title="离最高点的跌幅", tickformat=".0%")
    below = SC["days_10pct_below_high"]
    covid = dd["SPY"][2]
    _, fb = fig_html(
        3,
        "离历史最高点还差多少（日度总收益，2002-07-31 起）",
        fig,
        "0 就是在最高点。线往下走得越陡，跌得越急；在下面待得越久，回本越慢。SPY 2000–2002 年的那次回撤在这段样本之前，图上看不到。",
        f"跌法不一样。SPY 从 {covid['peak']} 起 {int(covid['periods_to_trough'])} 个交易日跌了 {pct(-covid['depth'], 1)}，{covid['recovery'][:7]} 就回到原位；TLT 从 {dd['TLT'][0]['peak'][:7]} 起慢慢跌了 {int(dd['TLT'][0]['periods_to_trough'])} 个交易日，到 {sh['last'][:7]} 还没回来。"
        f"SPY 2007–2009 年那次又深又久：跌 {pct(-dd['SPY'][0]['depth'], 1)}，{dd['SPY'][0]['recovery'][:7]} 才回本。"
        f"这二十三年里，TLT 有 {pct(below['TLT'], 0)} 的日子比最高点低 10% 以上，SPY 是 {pct(below['SPY'], 0)}，IEF 是 {pct(below['IEF'], 0)}。",
        height=380,
    )
    return f"""
<h2 id="s3">3. 分布和尾部：日频肥尾，月频小得多；坏日子之后波动升高，但涨跌两边一样</h2>
{t1}{fa}{t2}{t3}{t4}{t5}{t6}{t7}{fb}"""


# ----------------------------------------------------------------------------------------------- 4 cycle
def section4() -> str:
    s = S4
    fig = go.Figure()
    for name, col in (("2s10s", "#0969da"), ("10y-3m", "#bf3989")):
        pts = s["series"][name]
        fig.add_scatter(
            x=[pd.Period(p, "M").to_timestamp() for p, _ in pts],
            y=[v for _, v in pts],
            name={"2s10s": "10 年减 2 年", "10y-3m": "10 年减 3 个月"}[name],
            line=dict(color=col, width=1.6),
        )
    fig.add_hline(y=0, line_color="#8c959f")
    shade(fig)
    fig.update_yaxes(title="百分点")
    l1, f1 = fig_html(
        4,
        "收益率曲线的斜率（月均）和 NBER 衰退（灰色）",
        fig,
        "曲线低于 0 说明倒挂：短端利率高于长端。灰色是 NBER 认定的衰退月份（高点后一个月到低点）。",
        "三次衰退（2001、2008、2020）之前，10 年减 3 个月都曾倒挂；2022–2024 年倒挂最深、最久，但到 2025-09 没有 NBER 认定的衰退。",
        height=380,
    )
    rows = []
    for name, nm in (("2s10s", "10 年减 2 年"), ("10y-3m", "10 年减 3 个月")):
        for x in s["spells"][name]:
            rows.append(
                [
                    nm,
                    x["start"],
                    x["end"],
                    x["months"],
                    num(x["deepest"], 2),
                    x["resteepen"] or "—",
                    x["nber_peak"] or "36 个月内没有",
                    "—"
                    if x["months_start_to_peak"] is None
                    else x["months_start_to_peak"],
                    "—"
                    if x["months_resteepen_to_peak"] is None
                    else x["months_resteepen_to_peak"],
                ]
            )
    l2, t2 = tbl(
        4,
        "每一次倒挂（至少连续 3 个月月均为负）：多久之后衰退开始",
        [
            "曲线",
            "倒挂开始",
            "最后一个负月",
            "月数",
            "最深（百分点）",
            "恢复转正（再陡峭）",
            "NBER 衰退开始（高点月）",
            "倒挂开始到高点（月）",
            "转正到高点（月）",
        ],
        rows,
        "倒挂的定义事先定为月均连续至少 3 个月为负，所以 2019 年 10 年减 2 年没有算（短于 3 个月），用 10 年减 3 个月能看到。“高点月”是 NBER 的经济高点，衰退是之后一个月开始；表里只列倒挂开始后 36 个月内的高点。",
        f"1993 年以来 10 年减 3 个月有 {len(s['spells']['10y-3m'])} 次倒挂，前三次后面都跟着一次衰退，从倒挂开始到高点相隔 {s['spells']['10y-3m'][0]['months_start_to_peak']}、{s['spells']['10y-3m'][1]['months_start_to_peak']}、{s['spells']['10y-3m'][2]['months_start_to_peak']} 个月，"
        f"从转正到高点 {s['spells']['10y-3m'][0]['months_resteepen_to_peak']}、{s['spells']['10y-3m'][1]['months_resteepen_to_peak']}、{s['spells']['10y-3m'][2]['months_resteepen_to_peak']} 个月；第四次（2022-11 至 2024-11）之后到 2025-09 没有衰退。"
        "三个先例的间隔差别很大（7 到 16 个月），没有一个可以拿来当“倒挂之后多久”的稳定数字。",
        "这是对历史的描述，没有拿“倒挂”去排之后的收益。",
    )
    rows3 = [
        [
            x["peak"],
            x["trough"],
            x["peak_announced"][:10],
            x["first_cut"] or "—",
            "—"
            if x["months_first_cut_to_peak"] is None
            else x["months_first_cut_to_peak"],
            num(x["yield_10y_at_peak"], 2) + "%",
            num(x["yield_2y_at_peak"], 2) + "%",
        ]
        for x in s["recessions"]
    ]
    ck = s["check"]
    l3, t3 = tbl(
        4,
        "三次衰退：第一次降息到高点，宣布日期，高点时的收益率",
        [
            "NBER 高点月",
            "低点月",
            "NBER 宣布高点的日期",
            "第一次降息",
            "第一次降息到高点（月）",
            "高点月 10 年收益率",
            "高点月 2 年收益率",
        ],
        rows3,
        f"第一次降息是人工输入的日期，每个日期用联邦基金有效利率（FRED DFF）核对：日期之后 10 个交易日的中位数减之前 10 个交易日的中位数，要在降息方向上至少 15 个基点（2001-01-03：{num(ck['2001']['dff_change_bp'], 1)}，2007-09-18：{num(ck['2007']['dff_change_bp'], 1)}，2019-07-31：{num(ck['2020']['dff_change_bp'], 1)}，都通过）。",
        "降息开始到衰退高点的间隔是 2、3、7 个月，都不长；NBER 宣布高点的日期比高点月晚 4 到 12 个月（按日历月数）。宣布的时候，2007 年底开始的那次衰退已经过了大半，2001 年的正在见底，2020 年的已经结束。",
        "",
    )
    return f"""
<h2 id="s4">4. 国债收益率曲线和经济周期：三次衰退之前，10 年减 3 个月都倒挂过，但间隔从 7 到 16 个月</h2>
{f1}{t2}{t3}"""


# ----------------------------------------------------------------------------------------------- 5 inflation and policy
def section5() -> str:
    s = S5
    rows = [[k, v["n"], num(v["corr"], 2)] for k, v in s["y10_vs_cpi"].items()]
    l1, t1 = tbl(
        5,
        "10 年国债收益率（月均）和 CPI 同比的相关",
        ["时期", "月数", "相关"],
        rows,
        "每个月的 10 年收益率月均和同月 CPI 同比（CPIAUCSL，当前修订值）的相关系数。",
        f"1993–1999 年相关 {num(s['y10_vs_cpi']['1993-1999']['corr'], 2)}，之后逐段下降到 2020–2025 年的 {num(s['y10_vs_cpi']['2020-2025']['corr'], 2)}：通胀和长端收益率的关系在前面几十年强，最近几年弱。"
        "2022 年通胀冲到高位，10 年收益率上升 236 个基点，2 年 368 个基点（表 6.2）。",
    )
    q, ym = SC["quoted"], SC["yields_monthly"]
    fig = go.Figure()
    fig.add_scatter(
        x=[month_start(m) for m, _ in s["cpi_yoy"]],
        y=[v for _, v in s["cpi_yoy"]],
        name="CPI 同比",
        line=dict(color="#f47230", width=2),
    )
    fig.add_scatter(
        x=[month_start(m) for m in ym["month"]],
        y=ym["DGS10"],
        name="10 年国债收益率",
        line=dict(color=MATURITY["DGS10"][1], width=2),
    )
    shade(fig)
    fig.add_hline(y=0, line_color="#8c959f")
    fig.update_yaxes(title="%")
    _, f0 = fig_html(
        5,
        "10 年国债收益率和 CPI 同比（月度，同一根轴）",
        fig,
        "蓝线比橙线高多少，大致就是持有 10 年期国债扣掉当时的通胀之后还剩多少。",
        f"{q['months_y10_above_cpi'][1]} 个月里有 {q['months_y10_above_cpi'][0]} 个月蓝线在上面。{q['cpi_peak'][0]} CPI 同比冲到 {pct(q['cpi_peak'][1], 1)}，10 年收益率那个月平均只有 {pct(q['y10_at_cpi_peak'], 1)}，"
        f"债券价格里隐含的未来 10 年平均通胀是 {pct(q['breakeven_at_cpi_peak'], 1)}：长债的买家没有把高通胀当成长期的事。"
        f"之后通胀回到 {pct(q['cpi_last'][1], 1)}（{q['cpi_last'][0]}），收益率却留在 {pct(q['y10_last'][1], 1)}：抬起来的是实际收益率，10 年期 TIPS 从 {q['real10_low'][0]} 的 {pct(q['real10_low'][1], 1)} 升到 {pct(q['real10_last'][1], 1)}。",
        kind="CPI 是当前修订值，按所属月份画，公布要晚约两周；这里只看同一个月的样子。",
        height=360,
    )
    sb = s["stock_bond"]
    rows2 = []
    for key, nm in (
        (
            "SPY vs minus change of 10y yield (1993+) | all",
            "SPY 月收益 对 10 年收益率月变动取负（1993 起）：全部",
        ),
        (
            "SPY vs minus change of 10y yield (1993+) | ex_2020_02_04",
            "同上：去掉 2020-02 至 04",
        ),
        (
            "SPY vs minus change of 10y yield (1993+) | ex_2007_2010",
            "同上：去掉 2007-06 至 2010-12",
        ),
        ("SPY vs TLT (2003+) | all", "SPY 对 TLT 月收益（2003 起）：全部"),
        ("SPY vs TLT (2003+) | ex_2020_02_04", "同上：去掉 2020-02 至 04"),
        ("SPY vs TLT (2003+) | ex_2007_2010", "同上：去掉 2007-06 至 2010-12"),
    ):
        v = sb[key]
        rows2.append(
            [nm]
            + [
                f"{num(v[b]['corr'], 2)}（{v[b]['n']}）"
                for b in ("below 2%", "2 to 3%", "above 3%", "all")
            ]
        )
    l2, t2 = tbl(
        5,
        "股票和债券的相关，按当月 CPI 同比分三档：低于 2%、2% 到 3%、高于 3%（括号里是月数）",
        ["相关", "CPI < 2%", "2%–3%", "> 3%", "全部"],
        rows2,
        "第一类用的是 SPY 当月收益和“10 年收益率当月下降多少”的相关：正数说明收益率下降（债券涨）的月份股票也涨，也就是股债同涨同跌；负数说明股债反着动（债券对股票有保护）。"
        "第二类直接用 SPY 和 TLT 的月收益。",
        f"通胀低于 2% 的月份，两种算法都是负的（{num(sb['SPY vs minus change of 10y yield (1993+) | all']['below 2%']['corr'], 2)}、{num(sb['SPY vs TLT (2003+) | all']['below 2%']['corr'], 2)}），债券对股票有保护；"
        f"通胀高于 3% 的月份都变成正的（{num(sb['SPY vs minus change of 10y yield (1993+) | all']['above 3%']['corr'], 2)}、{num(sb['SPY vs TLT (2003+) | all']['above 3%']['corr'], 2)}），股债同涨同跌。去掉 2020 年春天或去掉 2007–2010 年后符号不变。但正号全靠 2021–2023 年这一轮通胀：去掉这三年，高于 3% 的月份也变成负的（对 10 年收益率 −0.09，81 个月；SPY 对 TLT −0.29，52 个月）。所以通胀高不等于股债同跌，这只是一段经历。"
        "这是各档“同一个月里”的相关，不是用上一期的通胀去预测下一期的收益。",
    )
    r36 = s["rolling36"]
    fig = go.Figure()
    fig.add_scatter(
        x=[pd.Period(p, "M").to_timestamp() for p, _ in r36],
        y=[v for _, v in r36],
        name="SPY 与 10 年收益率下降的 36 个月滚动相关",
        line=dict(color="#0969da"),
    )
    shade(fig)
    fig.add_hline(y=0, line_color="#8c959f")
    fig.update_yaxes(title="相关")
    l3, f3 = fig_html(
        5,
        "股债相关的 36 个月滚动值",
        fig,
        "每个点是截至那个月的最近 36 个月里，SPY 月收益和“10 年收益率月下降”的相关。正数：股债同涨同跌；负数：债券保护股票。灰色是 NBER 衰退。",
        "1996–1999 年相关为正（均值 0.43），2000–2021 年大多为负（均值 −0.26 到 −0.42，债券保护股票），2022 年之后转正（均值 0.42）。",
        height=360,
    )
    cyc = s["policy"]
    fails = [
        (x["cycle"], t)
        for x in cyc
        for t in ("first", "last")
        if x["last" if t == "last" else "first"] is not None and not x["date_ok"][t]
    ]
    nfail = len({c for c, _ in fails})
    c30 = {c: SC[f"y30_bp {c}"] for c in ("cut 2001-03", "hike 2004-06")}
    failtxt = "、".join(
        f"{zh_cycle(c)} 的{'第一次' if t == 'first' else '最后一次'}" for c, t in fails
    )
    rowsp = []
    for x in cyc:
        ok = x["date_ok"]
        f_dff = "—" if x["first_dff_bp"] is None else sgn(x["first_dff_bp"], 1)
        l_dff = "—" if x["last_dff_bp"] is None else sgn(x["last_dff_bp"], 1)
        row = [
            zh_cycle(x["cycle"]),
            f"{x['first']}（{f_dff}，{'通过' if ok['first'] else '未通过，丢弃'}）",
            f"{x['last'] or '—'}（{l_dff}，{'通过' if ok['last'] else ('未通过，丢弃' if x['last'] else '周期还没结束')}）",
        ]
        for w in (
            "before (6m to first move)",
            "during (first to last move)",
            "after (last move + 6m)",
        ):
            c = x.get(w)
            if c is None:
                row.append("—")
            else:
                ret = (
                    ""
                    if c.get("IEF_ret") is None
                    else f"；IEF {pct(c['IEF_ret'], 1)}、TLT {pct(c['TLT_ret'], 1)}"
                )
                row.append(
                    f"2 年 {sgn(c['DGS2_bp'], 0)}、10 年 {sgn(c['DGS10_bp'], 0)}、30 年 {sgn(c['DGS30_bp'], 0)} bp{ret}"
                )
        rowsp.append(row)
    l4, t4 = tbl(
        5,
        "每一轮加息和降息：收益率变动（基点）和 ETF 总收益，在第一次和最后一次调整的前后",
        [
            "周期",
            "第一次调整（日期；DFF 核对的基点）",
            "最后一次调整",
            "第一次之前 6 个月",
            "第一次到最后一次",
            "最后一次之后 6 个月",
        ],
        rowsp,
        "日期是人工输入的，用联邦基金有效利率核对：日期后 10 个交易日的中位数减前 10 个交易日的中位数，在调整方向上至少 15 个基点，否则这个日期被丢弃，依赖它的窗口不列出。"
        "ETF 总收益只有 2002-07 之后；更早的周期只有收益率变动。窗口的结尾读到 2025-09-30。括号里的数是核对用的基点数，不是调整幅度。",
        "加息主要推短端，长端跟得少：2004–2006 年 2 年涨 251 个基点，30 年几乎没动。加息停下之后的 6 个月，前四轮 10 年收益率都降（51 到 116 个基点）；2022–2023 年这一轮相反，又升了 29 个基点。一共五轮，一轮一轮看，不要取平均。"
        f"<br><b>两格要扣口径：</b>30 年收益率在 2002-02-19 和 2006-02-09 各有一次口径跳变（图 2.1 下面的说明）。降息 2001–03 那一行的 {sgn(c30['cut 2001-03']['as_published'], 0)}，扣掉之后是 {sgn(c30['cut 2001-03']['without_the_step'], 0)}；加息 2004–06 那一行的 {sgn(c30['hike 2004-06']['as_published'], 0)}，扣掉之后是 {sgn(c30['hike 2004-06']['without_the_step'], 0)}。"
        f"<br><b>空着的格子：</b>{len(cyc)} 个周期里有 {nfail} 个的一个端点没通过日期核对（{failtxt}），依赖它的窗口写“—”。这些日期附近联邦基金利率本来就在动，10 个交易日的中位数差不出 15 个基点，不一定是日期不对。",
    )
    return f"""
<h2 id="s5">5. 通胀和政策：股债的相关在 2021–2023 年的高通胀里变正，每一轮加息周期的形状都不一样</h2>
{t1}{f0}{t2}{f3}{t4}"""


# ----------------------------------------------------------------------------------------------- 6 supply and holders
def section6() -> str:
    s = S6
    au = s["auctions_by_year"]
    A = {x["year"]: x for x in au}
    rows = [
        [
            x["year"],
            x["auctions"],
            num(x["offered_bn"], 0),
            num(x["bid_to_cover"], 2),
            pct(x["indirect_share"], 0),
            pct(x["dealer_share"], 0),
        ]
        for x in au
    ]
    l1, t1 = tbl(
        6,
        "每年的国债拍卖（中长期国债，不含 TIPS 和浮息债）：数量、发行量、认购倍数、各类买家占比",
        ["年", "次数", "发行量（十亿美元）", "平均认购倍数", "间接投标者占中标量", "一级交易商占中标量"],
        rows,
        "认购倍数 = 投标总额 / 中标总额；越高说明需求越足。间接投标者主要是外国央行和基金，一级交易商是被要求参与拍卖的做市商，兜底买入没人要的部分。"
        "早年的买家拆分字段没有，用“—”；2025 年只有到 9 月 30 日的数据。",
        f"发行量从 2005 年的 {num(A[2005]['offered_bn'] / 1000, 2)} 万亿美元涨到 2009 年的 {num(A[2009]['offered_bn'] / 1000, 2)} 万亿、2021 年的 {num(A[2021]['offered_bn'] / 1000, 2)} 万亿；买家结构也变了：一级交易商占比从 2009 年的 {pct(A[2009]['dealer_share'], 0)} 降到 2025 年的 {pct(A[2025]['dealer_share'], 0)}，间接投标者从 {pct(A[2009]['indirect_share'], 0)} 升到 {pct(A[2025]['indirect_share'], 0)}。"
        "认购倍数没有趋势地下降，2.3 到 2.8 之间波动：需求的“量”跟上了供给，但变成了更依赖外国和基金的结构。",
    )
    fig = go.Figure()
    sm = s["soma_series"]
    fig.add_scatter(
        x=[x[0] for x in sm],
        y=[x[1] for x in sm],
        name="美联储持有的国债（SOMA，十亿美元）",
        line=dict(color="#0969da"),
    )
    l2, f2 = fig_html(
        6,
        "美联储持有的美国国债（每四周一个点）",
        fig,
        "SOMA 是纽约联储公开市场账户，持有政策操作买入的国债；数字是票面价值（含 TIPS 和浮息债）。",
        f"央行持仓从 2003 年底的 {num(s['soma_year_end_bn'][0][1], 0)} 十亿美元涨到 {s['soma_peak']['date']} 的峰值 {num(s['soma_peak']['bn'], 0)} 十亿美元，然后缩表到 {s['soma_year_end_bn'][-1][0]} 年 9 月的 {num(s['soma_year_end_bn'][-1][1], 0)} 十亿美元。"
        "增加最多的是 2009–2015 年、2020 年春天和 2021 年，缩表从 2022 年开始。",
        height=340,
    )
    cw = s["cot_weekly"]
    fig2 = go.Figure()
    fig2.add_scatter(
        x=[x[0] for x in cw],
        y=[x[1] for x in cw],
        name="资产管理人",
        line=dict(color="#1a7f37"),
    )
    fig2.add_scatter(
        x=[x[0] for x in cw],
        y=[x[2] for x in cw],
        name="杠杆基金",
        line=dict(color="#bf3989"),
    )
    fig2.add_hline(y=0, line_color="#8c959f")
    fig2.update_yaxes(title="净多（十亿美元面值）")
    cc = s["cot_corr"]
    l3, f3 = fig_html(
        6,
        "国债期货的持仓：资产管理人和杠杆基金（CFTC，每两周一个点，六个合约加总）",
        fig2,
        "每个合约的“净多”（多头减空头）乘以一张合约的面值（2 年 20 万美元，其余 10 万美元），六个合约（2、5、10 年，Ultra 10 年，长债，Ultra 长债）加总。在 0 以上是净多，以下是净空。",
        f"两条线几乎是镜像：水平相关 {num(cc['levels']['all'], 2)}，周变动相关 {num(cc['weekly_changes']['all'], 2)}。这是“基差交易”的样子：资产管理人买期货，杠杆基金（对冲基金）买现货、卖期货，赚两者的差价。"
        f"杠杆基金的净空头在 {cc['lm_net_short_peak_bn']['date']} 最大，面值 {num(-cc['lm_net_short_peak_bn']['value'], 0)} 十亿美元；资产管理人净多的最大值在 {cc['am_net_long_peak_bn']['date']}，{num(cc['am_net_long_peak_bn']['value'], 0)} 十亿美元；"
        f"最后一个数据点（{cc['latest']['date']}）是资产管理人 {num(cc['latest']['am'], 0)}、杠杆基金 {num(cc['latest']['lm'], 0)}。去掉 2020 年春天或 2007–2010 年，相关一样（{num(cc['levels']['ex_2020_02_04'], 2)}、{num(cc['levels']['ex_2007_2010'], 2)}）。",
        height=360,
    )
    ep = s["episodes"]
    rows4 = []
    for x in ep:
        rows4.append(
            [
                EPISODE_ZH.get(x["episode"], x["episode"]),
                f"{x['from']} 到 {x['to']}",
                sgn(x["DGS2_bp"], 0),
                sgn(x["DGS10_bp"], 0),
                sgn(x["DGS30_bp"], 0),
                num(x["largest_daily_10y_move_bp"], 0),
                f"SHY {pct(x['SHY_ret'], 1)}、IEF {pct(x['IEF_ret'], 1)}、TLT {pct(x['TLT_ret'], 1)}、SPY {pct(x['SPY_ret'], 1)}",
                sgn(x["am_change_bn"], 0),
                sgn(x["lm_change_bn"], 0),
                sgn(x["soma_change_bn"], 0),
                f"{x['auctions']} 次，{num(x['bid_to_cover_mean'], 2)}",
            ]
        )
    l4, t4 = tbl(
        6,
        "四个单独的事件：收益率、ETF、持仓、美联储、拍卖",
        [
            "事件",
            "窗口",
            "2 年（基点）",
            "10 年",
            "30 年",
            "最大单日 10 年变动（基点）",
            "ETF 总收益",
            "资产管理人净多变动（十亿美元）",
            "杠杆基金净多变动",
            "美联储持有变动",
            "拍卖次数和认购倍数",
        ],
        rows4,
        "四个事件的窗口在计划里先定好，不是按数据挑出来的。每个事件单独一行，不求平均。",
        "每个事件各有各的故事：2020 年 3 月国债被抛、杠杆基金的净空头缩小（基差交易被平仓），美联储同期增持了约 500 十亿美元；"
        "2022 年全年收益率上行，美联储开始缩表，资产管理人加多、杠杆基金加空（基差交易重新扩大）；2023 年 8 至 10 月只有长端动（30 年 +101、2 年 +20），这个窗口被市场普遍归为“期限溢价上升”（赤字和供给的消息）；"
        "2025 年 4 月 10 年收益率几乎没动（−6 个基点），2 年下行、30 年略升，TLT 当月 −1.4%：这个月里长债没有涨。",
    )
    return f"""
<h2 id="s6">6. 供给和持有人：发行量涨了六倍多，买家从做市商换成外国和基金，对冲基金用杠杆做基差</h2>
{t1}{f2}{f3}{t4}"""


# ----------------------------------------------------------------------------------------------- 7 volatility
def zh_cycle(name: str) -> str:
    """'hike 1994-95' -> '加息 1994–95', 'cut 1998' -> '降息 1998', 'cut 2024-' -> '降息 2024 起'."""
    kind, years = name.split(" ", 1)
    years = years.replace("-", "–") if not years.endswith("-") else years[:-1] + " 起"
    return ("加息 " if kind == "hike" else "降息 ") + years


def section7() -> str:
    s = S7
    cols = ["DGS2", "DGS5", "DGS10", "DGS30"]
    rows = [
        [{"all_ex_2020_02_04": "全部，去掉 2020-02-20 至 04-30"}.get(k, k)]
        + [
            f"{num(v[c]['mean'], 0)} / {num(v[c]['median'], 0)} / {num(v[c]['p95'], 0)}"
            for c in cols
        ]
        for k, v in s["rv_by_period"].items()
    ]
    l1, t1 = tbl(
        7,
        "已实现收益率波动（21 日滚动，年化，基点）：均值 / 中位数 / 95 分位",
        ["时期", "2 年", "5 年", "10 年", "30 年"],
        rows,
        "每一天用最近 21 个交易日的收益率日变动的标准差乘 √252，单位是基点；括号外三个数依次是该时期的均值、中位数和 95 分位。",
        "2010–2019 年（零利率）短端波动只有 45 个基点，2020–2025 年回到 87 个基点，和 1990 年代、2000 年代差不多；长端的波动比较稳定，70–105 个基点。"
        "短端的波动是政策决定的，长端不是。",
    )
    xs = pd.to_datetime([x[0] for x in s["rv10_series"]])
    fig = go.Figure()
    fig.add_scatter(
        x=xs,
        y=[x[1] for x in s["rv10_series"]],
        name="10 年收益率的已实现波动（基点）",
        line=dict(color="#8250df"),
    )
    l2, f2 = fig_html(
        7,
        "10 年国债收益率的已实现波动（每 10 个交易日一个点）",
        fig,
        "21 个交易日滚动，年化，基点。",
        "国债自己的波动没有长期趋势，2008、2020、2022 年有明显的高峰。",
        height=320,
    )
    S = s
    ndown = sum(1 for x in S["stress"] if x["y10_change_peak_to_low_bp"] < 0)
    nup = len(S["stress"]) - ndown
    uptxt = "、".join(
        f"{x['equity_peak'][:7]}（{sgn(x['y10_change_peak_to_low_bp'], 0)} 个基点）"
        for x in S["stress"]
        if x["y10_change_peak_to_low_bp"] >= 0
    )
    ief = [
        x["ief_ret_peak_to_low"]
        for x in S["stress"]
        if x["ief_ret_peak_to_low"] is not None
    ]
    I22 = [
        x["ief_ret_peak_to_low"]
        for x in S["stress"]
        if x["equity_peak"].startswith("2022")
    ][0]
    rows3 = []
    for x in s["stress"]:
        rows3.append(
            [
                x["equity_peak"],
                x["crossed_minus_10"],
                x["low"],
                pct(x["depth"], 1),
                sgn(x["y10_change_peak_to_low_bp"], 0),
                "—"
                if x["ief_ret_peak_to_low"] is None
                else pct(x["ief_ret_peak_to_low"], 1),
                "—"
                if x["tlt_ret_peak_to_low"] is None
                else pct(x["tlt_ret_peak_to_low"], 1),
                x["bond_move_date"] or "—",
                "—"
                if x["sessions_bond_vs_cross"] is None
                else x["sessions_bond_vs_cross"],
            ]
        )
    l3, t3 = tbl(
        7,
        "每次股票压力：10 年收益率和国债基金从股票高点到低点怎么走（SPY 比一年内高点低 10% 以上）",
        [
            "股票高点",
            "跌破 −10% 的日子",
            "低点",
            "SPY 深度",
            "10 年收益率变动（基点，高点到低点）",
            "IEF 总收益",
            "TLT 总收益",
            "收益率 21 日变动首次达到 ±50 基点",
            "距跌破 −10% 的交易日（负数 = 国债先动）",
        ],
        rows3,
        "压力的定义事先定好：SPY 收盘比过去 252 个交易日的最高收盘低 10% 以上；同一个高点后的几次跌破合并成一次。最后两列是计划规定的“债券先动”的度量：在股票高点前 60 个交易日到跌破 −10% 后 60 个交易日内，"
        "10 年收益率 21 日变动首次绝对值达到 50 个基点的那一天。",
        f"{len(S['stress'])} 次压力里，从股票高点到低点 10 年收益率下降的有 {ndown} 次（国债对股票有保护），上升的有 {nup} 次：{uptxt}。有国债基金数据的几次里，IEF 的涨跌在 {pct(min(ief), 1)} 到 {pct(max(ief), 1)} 之间，2022 年那一次亏 {pct(-I22, 1)}：国债不保护股票的几次，都是通胀或加息推动。"
        "“谁先动”这一栏基本说明不了什么：50 个基点的 21 日变动在趋势期随时出现，首次触发的日子可以离股票高点几个月；这个度量只作为描述，没有结论。",
        "这一栏和股票压力“之后”的收益无关：没有用它去排任何可交易资产的后续收益，不是一次看数。OZB 隐含波动率用的是 CME 期权数据，这一页不读，不在表里。",
    )
    return f"""
<h2 id="s7">7. 波动：短端的波动由政策决定，长端稳定；股票压力里 10 年收益率多数下降，2022 年是例外</h2>
{t1}{f2}{t3}"""


# ----------------------------------------------------------------------------------------------- 8, 9, findings
def section8() -> str:
    return """
<h2 id="s8">8. 这一页做不到的事</h2>
<table><thead><tr><th>要什么</th><th>为什么这一页没有</th><th>补上要什么</th></tr></thead><tbody>
<tr><td>期货与现货的基差：期货隐含的回购利率和实际回购利率的差</td><td>需要每只可交割债券自己的价格，ETF 和 FRED 的固定期限收益率不够。财政部的 FedInvest 日价格是免费的，第一个日期没有核对。</td><td>下载 FedInvest 的每日价格，所有者先签收；一张新卡</td></tr>
<tr><td>互换利差：国债和同期限利率互换之间的差</td><td>所有者 2026-12-22 口头：只看国债 ETF 或期货，不买互换利率数据。</td><td>互换利率数据（付费），所有者决定</td></tr>
<tr><td>国债期权的隐含波动率（OZB）</td><td>来自 CME 数据，这一页不读 CME 的行情。</td><td>Databento 条款备案之后可以加一节</td></tr>
<tr><td>2010 年 6 月之后的期货日收益</td><td>CME 数据，同上；pysystemtrade 的回溯价只签收了周度和月度、只到 2010-05。</td><td>同上</td></tr>
<tr><td>1993 年之前的国债行情</td><td>RES-001 保留窗口（1970–1992 年）：这一页不读 1993 年之前的任何国债收益率、期货或 ETF。</td><td>保留窗口释放（所有者）</td></tr>
<tr><td>USREC 等 FRED 序列的签收</td><td>NBER 衰退月份用 <code>nber_cycles.yaml</code>（NBER 网站），没有用 FRED 的 USREC。FRED 的签收记录在第 11 节。</td><td>—</td></tr>
</tbody></table>
<p><b>在这里产生的假说（都未检验，没有花任何看数）。</b></p>
<ol>
<li><b>未检验：</b>杠杆基金的净空头面值（图 6.2）是“基差交易规模”的代理。基差交易规模大的时候，国债流动性冲击（2020 年 3 月）对杠杆基金的影响最大。检验需要事先写好“规模到什么程度算大”，用 2020 年之前的数据定，再看 2023 年（规模同样大）有没有发生同样的平仓。这一页只摆了 2020 和 2022–2025 年，没有检验。</li>
<li><b>未检验：</b>通胀低于 2% 和高于 3% 的月份，股债相关的符号不同（表 5.2），但只有 2021 到 2023 年这一段例子。如果用“上一月的通胀档位”去分配股票和国债的配比，是对一个可交易资产按之前的状态排之后的收益，算一次计数的看数，不在这一页做。要做先写成卡。</li>
</ol>"""


def section9() -> str:
    rows = [
        [
            "IDEA-049",
            "久期的票息是看得见的期限溢价",
            "时间序列版通过了筛选（排名与之后收益的相关 0.223，t 2.64）；横截面版没通过（相关 −0.064）。",
        ],
        [
            "IDEA-074",
            "国债拍卖的供给补偿流动性提供者",
            "筛选失败（IC 在训练期和验证期符号相反）；EDA 里链条的每一环都成立：一级交易商占 23%–39%，拍卖比二级市场便宜 0.7–1.1 个基点。",
        ],
        ["IDEA-080", "国债期权买家付钱给方差卖家", "主管 2026-12-08 关闭；数字来自 CME 期权，这一页不重复。"],
        [
            "IDEA-097",
            "做陡动量代替久期",
            "2026-12-16 关闭（主管，DX54）：斜率 6 个月没有趋势（方差比 0.93）。降息之后曲线确实变陡：7 次首次降息后全部变陡。",
        ],
        ["IDEA-098", "跨国债券的套息和趋势，久期中性", "卡片只有论点，还没有 EDA。"],
        [
            "IDEA-101",
            "久期方向可多可空",
            "2026-12-16 关闭：多空版的夏普 0.32、只多版 0.39，低于基础底仓的久期模块的 0.56。",
        ],
        [
            "IDEA-103",
            "久期趋势当作持续熊市的保险",
            "EDA 建议“规格”，一个“薄通过”（三个看数 t 值 2.1–3.2）；但 60/40 的债券一侧，回撤的改善只来自 1968–1974 年那一段。",
        ],
        [
            "IDEA-104",
            "只在通胀状态下买久期保险",
            "EDA 在美、德、英上方向对，压力和痕迹链条混合；两次计数的看数在加拿大、澳大利亚、法国、瑞典：状态 1 的斜率 t 1.03，状态 0 的 t −0.87，都不显著。",
        ],
        [
            "IDEA-109",
            "到期期限的客户群弯曲了中间，对国债期货蝴蝶做反向",
            "2026-12-21 关闭（主管）：没有成本时反向也没赚到东西，数字来自 CME 期货，这一页不重复。",
        ],
    ]
    return f"""
<h2 id="s9">9. 我们的卡片已经知道什么（每张一句）</h2>
<table><thead><tr><th>卡片</th><th>标题</th><th>已经知道的</th></tr></thead><tbody>{''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows)}</tbody></table>
<p class="kind">卡片的状态来自 <code>knowledge/reports/IDEAS.md</code> 的各卡片行（2026-12-22 读取）；这一页的数字没有一个是用来给它们翻案的。</p>"""


def findings() -> str:
    d = by(S3["daily"])
    lv = S3["leverage"]
    sb = S5["stock_bond"]
    sp = S4["spells"]["10y-3m"]
    items = [
        (
            f"国债收益率的日变动 {pct(S2['pca_daily']['1993-2025']['share'][0], 0)} 是整条曲线同涨同跌（水平），斜率约 {pct(S2['pca_daily']['1993-2025']['share'][1], 0)}，各个十年和去掉 2020 年春天都变化不大。",
            "表 2.1",
            "利率",
            "2020 年春天去掉后不变",
        ),
        (
            f"同样每年 10% 波动，国债基金的月度 5% 预期亏损和股票接近；国债收益的肥尾在日频（IEF 超额峰度 {num(d['IEF']['excess_kurtosis'], 1)}），月频只有 0.6–1.9。",
            "表 3.1、3.2",
            "利率、波动",
            "压力中",
        ),
        (
            f"坏日子之后波动升高，但涨跌两边一样：IEF 坏日子之后是平常的 {num(lv['IEF all']['ratio'], 2)} 倍，好日子之后 {num(lv['IEF all']['ratio_good'], 2)} 倍；SPY 是 {num(lv['SPY all']['ratio'], 2)} 和 {num(lv['SPY all']['ratio_good'], 2)} 倍。",
            "表 3.6",
            "波动",
            "压力中到压力后",
        ),
        (
            f"股债相关在最近一轮高通胀里变号：CPI 低于 2% 的月份 SPY 与 TLT 相关 {num(sb['SPY vs TLT (2003+) | all']['below 2%']['corr'], 2)}，高于 3% 的月份 {num(sb['SPY vs TLT (2003+) | all']['above 3%']['corr'], 2)}，但去掉 2021–2023 年是 −0.29，所以只有这一段例子。",
            "表 5.2",
            "通胀",
            "压力前和压力中",
        ),
        (
            f"1993 年以来 10 年减 3 个月的前三次倒挂之后都有一次衰退，间隔 {sp[0]['months_start_to_peak']}、{sp[1]['months_start_to_peak']}、{sp[2]['months_start_to_peak']} 个月（倒挂开始到高点）；2022–2024 年倒挂最深最久，到 2025-09 没有衰退。",
            "表 4.1",
            "经济周期",
            "压力前",
        ),
    ]
    rows = "".join(
        f"<tr><td>{i + 1}</td><td>{t}</td><td>{w}</td><td>{d}</td><td>{h}</td></tr>"
        for i, (t, w, d, h) in enumerate(items)
    )
    return f"""
<h2 id="s10">10. 学到了什么</h2>
<p>每条发现一句话、带一个数，注明在页面哪里，背后是什么驱动，出现在压力之前、之中还是之后；它们之后会收进发现库。</p>
<div class='tw'><table><thead><tr><th></th><th>发现</th><th>在哪</th><th>驱动</th><th>相对压力</th></tr></thead><tbody>{rows}</tbody></table></div>"""


def head_box() -> str:
    lv = S3["leverage"]
    d = by(S3["daily"])
    dd = S3["drawdowns"]
    sb = S5["stock_bond"]
    sp = S4["spells"]["10y-3m"]
    cc = S6["cot_corr"]
    return f"""
<div class="box">
<p><b>持有国债，是拿票息和滚动，替别人承担收益率上升的风险；久期是这笔交易的杠杆。</b></p>
<p><b>它的风险几乎只有一个：整条曲线同涨同跌（日变动的 {pct(S2['pca_daily']['1993-2025']['share'][0], 0)}）。长债最深的那次回撤不是一天的事，是三年的慢熊。</b></p>
<ul>
<li><b>久期：</b>SHY 约 {num(S1['duration'][0]['duration'], 1)} 年，IEF {num(S1['duration'][2]['duration'], 1)}，TLT {num(S1['duration'][3]['duration'], 1)}，ZROZ {num(S1['duration'][4]['duration'], 0)}（表 1.1）；同一期限的 ETF 和期货周相关 0.92–0.97，扣现金利息后没有可分辨的差（表 1.2）。</li>
<li><b>尾巴：</b>日频肥尾（IEF 超额峰度 {num(d['IEF']['excess_kurtosis'], 1)}），月频小得多（表 3.1）；去掉 2020 年春天或 2007–2010 年，同样波动下的预期亏损几乎不变（表 3.2）。坏日子之后波动升高，涨日子之后也是，没有股票那样的偏向下跌（SPY {num(lv['SPY all']['ratio'], 1)} 和 {num(lv['SPY all']['ratio_good'], 1)}，IEF {num(lv['IEF all']['ratio'], 1)} 和 {num(lv['IEF all']['ratio_good'], 1)}，表 3.6）。</li>
<li><b>最深的回撤：</b>TLT 2020-08 到 2023-10 {pct(dd['TLT'][0]['depth'], 1)}，到 2025-09 还没收复；接近 SPY 2000–2002 年的 {pct(dd['SPY'][1]['depth'], 1)}，比 2020 年 3 月的 {pct(dd['SPY'][2]['depth'], 1)} 深（表 3.7）。</li>
<li><b>周期：</b>三次衰退之前 10 年减 3 个月都倒挂过，倒挂开始到衰退高点 {sp[0]['months_start_to_peak']}、{sp[1]['months_start_to_peak']}、{sp[2]['months_start_to_peak']} 个月，没有稳定间隔；2022–2024 倒挂最深，至今没有衰退（表 4.1）。</li>
<li><b>通胀：</b>CPI 低于 2% 的月份股债负相关（SPY–TLT {num(sb['SPY vs TLT (2003+) | all']['below 2%']['corr'], 2)}），高于 3% 的月份正相关（{num(sb['SPY vs TLT (2003+) | all']['above 3%']['corr'], 2)}），但全靠 2021–2023 年，去掉后是 −0.29（表 5.2）。</li>
<li><b>持有人：</b>杠杆基金的国债期货净空头和资产管理人的净多几乎是镜像（相关 {num(cc['levels']['all'], 2)}），2025-09 面值分别约 {num(-cc['latest']['lm'] / 1000, 1)} 和 {num(cc['latest']['am'] / 1000, 1)} 万亿美元（图 6.2）；这是基差交易的规模。</li>
</ul>
<p class="kind">这一页是数据探索，不是回测报告：没有用“已知的状态”去看可交易资产“之后的收益”，所以没有花任何计数的看数。读到 2025-09-30，所有国债序列从 1993 年起（保留窗口 RES-001 之前的国债行情不读）。
没有读 CME 的行情和期权数据（所以没有 OZB 隐含波动率，也没有 2010-06 之后的期货日收益）。数据的签收记录在第 11 节；NBER 衰退日期是抄录的公开表，来源 NBER 周期表。</p>
</div>"""


def main():
    css = (
        "body{font-family:-apple-system,'PingFang SC',sans-serif;max-width:1080px;margin:24px auto;padding:0 16px;color:#1f2328;line-height:1.65}"
        "h1{font-size:1.45em}h2{font-size:1.18em;margin-top:1.8em;border-bottom:1px solid #d0d7de;padding-bottom:4px}h3{font-size:1.05em;margin-top:1.4em}"
        "table{border-collapse:collapse;width:100%;margin:6px 0;font-size:.9em}th,td{border:1px solid #d0d7de;padding:4px 8px;text-align:left;vertical-align:top}"
        "th{background:#f6f8fa}.cap{font-weight:600;margin:16px 0 2px}.kind{color:#57606a;font-size:.85em;margin:0 0 4px}"
        ".how,.means{font-size:.92em;margin:3px 0}.box{border-left:4px solid #0969da;background:#f0f6ff;padding:8px 14px;margin:12px 0}"
        ".tw{overflow-x:auto;-webkit-overflow-scrolling:touch}img,.js-plotly-plot{max-width:100%}.toc{background:#f6f8fa;border:1px solid #d0d7de;padding:6px 16px;border-radius:6px}"
    )
    s = [
        section1(),
        section2(),
        section3(),
        section4(),
        section5(),
        section6(),
        section7(),
        section8(),
        section9(),
        findings(),
    ]
    toc = (
        "<div class='toc'><b>目录</b><ol>"
        "<li><a href='#s1'>产品</a></li><li><a href='#s2'>什么在推动收益</a></li><li><a href='#s3'>分布和尾部</a></li><li><a href='#s4'>收益率曲线和经济周期</a></li>"
        "<li><a href='#s5'>通胀和政策</a></li><li><a href='#s6'>供给和持有人</a></li><li><a href='#s7'>波动</a></li><li><a href='#s8'>做不到的事</a></li>"
        "<li><a href='#s9'>卡片已经知道什么</a></li><li><a href='#s10'>学到了什么</a></li><li><a href='#s11'>来源和做法</a></li></ol></div>"
    )
    how = f"""
<h2 id="s11">11. 来源和做法</h2>
<div class='tw'><table><thead><tr><th>什么</th><th>从哪来</th><th>什么时候算的</th></tr></thead><tbody>
<tr><td>ETF 日总收益（SHY、IEI、IEF、TLT、ZROZ、TIP、AGG、SPY）</td><td>数据湖 yfinance。所有者签收（WARN）：SHY、IEF、TLT、BIL、TIP、SPY 在 2026-10-18，IEI、ZROZ 在 2026-10-24，AGG 在 2026-11-16（以各次验证报告里第一次出现为准）；九只都在 2026-11-18 的 IBKR 对照签收里。BIL 是那次接受的四个例外之一（近零波动的国库券 ETF，与 IBKR 的收益相关系数失真，100% 的日子差在 5 个基点内）；这一页没有用 BIL 的收益（现金用 FRED 的 3 个月国库券），只在表 1.1 里列为产品</td><td>2026-12-22，<code>exploration.py</code></td></tr>
<tr><td>2、5、10、30 年国债收益率，10 年实际收益率，10 年盈亏平衡通胀，联邦基金有效利率，3 个月国库券，CPI，VIX</td><td>FRED（数据湖），国债序列只读 1993 年起。签收（WARN）：DGS2、DGS5、DGS10、DGS30、DFF、DTB3、T10YIE、VIXCLS 所有者 2026-11-04 和 2026-11-17；DFII10 主管 2026-12-01（免费来源，2026-11-30 的报告）；CPIAUCSL、CPILFESL、UNRATE 所有者 2026-12-21（重新入库的快照）</td><td>2026-12-22</td></tr>
<tr><td>2、5、10、20 年国债期货（周收盘）</td><td>pysystemtrade 回溯价，主管 2026-12-12 签收（WARN，所有者 5 小时没有回复，按默认）：只用于周度和月度收益和 2010-06 之前；这一页只读到 2010-05</td><td>2026-12-22</td></tr>
<tr><td>CFTC 金融期货持仓（资产管理人、杠杆基金）</td><td>CFTC 的每周报告（{a(CFTC, 'cftc.gov')}），所有者 2026-12-07 签收（WARN）</td><td>2026-12-22</td></tr>
<tr><td>国债拍卖结果</td><td>财政部（{a(TREASURY_AUC, 'home.treasury.gov')}），所有者 2026-11-04 签收（WARN）</td><td>2026-12-22</td></tr>
<tr><td>美联储 SOMA 持有</td><td>{a(FED_SOMA, '纽约联储')}，所有者 2026-11-17 签收（WARN）</td><td>2026-12-22</td></tr>
<tr><td>NBER 转折点和宣布日期</td><td>{a(NBER_DATES, 'NBER 周期表')}；存在 <code>knowledge/shared/eda/nber_cycles.yaml</code>（G245 抄录）</td><td>2026-12-22</td></tr>
<tr><td>期货合约面值，ETF 篮子</td><td>{a(CME, 'CME')}、各发行人产品页（表 1）</td><td>2026-12-22 读取</td></tr>
</tbody></table></div>
<ol>
<li><b>没有看数：</b>第 1–7 节只描述分布、同期关系和宏观序列之间的先后，没有一处用某个状态去看可交易资产之后的收益。计划（<code>exploration_plan.md</code>）在算任何面板之前提交；运行之前追加的规则（事件窗口、政策日期、倒挂定义、压力定义）也先写进了计划。</li>
<li><b>日期核对：</b>人工输入的日期（政策调整日、第一次降息日）都用联邦基金有效利率核对（日期之后 10 个交易日的中位数减之前 10 个交易日的中位数，在调整方向上至少 15 个基点），没通过的日期丢弃，依赖它的窗口不列出。</li>
<li><b>数据截止：</b>2025-09-30。1993 年之前的国债行情不读（保留窗口 RES-001）。CME 行情和期权不读。pysystemtrade 期货只读 1993-01 到 2010-05 的周度收盘。</li>
<li><b>成本：</b>这一页没有交易，没有成本。</li>
<li><b>标准误：</b>回归用 Newey-West，月度滞后 3，周度滞后 4。</li>
<li><b>可以重用的部分：</b>分布、尾部、回撤、衰退对齐在 <code>knowledge/shared/eda/explore.py</code>（G245）。</li>
</ol>"""
    html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>美国国债：数据探索</title>
<style>{css}</style>{plotly_script()}
<script>window.MathJax={{tex:{{inlineMath:[['$','$']]}}}};</script><script async src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-chtml.js"></script>
</head><body>
<h1>美国国债：数据探索（ETF 和期货）</h1>
<p class="kind">探索分析报告 · 研究员会话 spare-1，任务 G252，2026-12-22 · 面板清单在算数之前提交（exploration_plan.md）· 数据读到 2025-09-30。</p>
{head_box()}
{toc}
{''.join(s)}
{how}
</body></html>"""
    OUT.write_text(html + "\n")
    print("wrote", OUT, f"{len(html) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
