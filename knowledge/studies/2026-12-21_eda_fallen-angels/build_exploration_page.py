"""Build the exploration report of IDEA-110 and IDEA-111 (G245, 2026-12-22): 2026-12-22_IDEA-110_高收益信用与堕落天使_数据探索.html.

Sections 1-6 and 8 come from the saved numbers in results/exploration/*.json (exploration.py) and the product facts
below (each with its source). Section 7 holds the card's own sections, carried over word for word from the earlier
page (fallen_angels.html, last built by build_page.py on 2026-12-22): only their headings and the labels of their
figures and tables are renumbered (图 3 -> 图 7.3). The lead's box (section#lead-note) is carried over word for word.

Run: PYTHONPATH=. python knowledge/studies/2026-12-21_eda_fallen-angels/build_exploration_page.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from knowledge.shared.book_chart import plotly_script
from knowledge.shared.eda import explore as ex_page

HERE = Path(__file__).resolve().parent
RES = HERE / "results" / "exploration"
OUT = HERE / "2026-12-22_IDEA-110_高收益信用与堕落天使_数据探索.html"
LEGACY = HERE / "fallen_angels.html"
CARD_START = "<!-- card-sections:start -->"
CARD_END = "<!-- card-sections:end -->"
NBER_DATES = (
    "https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions"
)
NBER_ANN = "https://www.nber.org/research/business-cycle-dating/business-cycle-dating-committee-announcements"
COLORS = {
    "ANGL": "#0969da",
    "FALN": "#54aeff",
    "HYG": "#bf3989",
    "LQD": "#1a7f37",
    "IEF": "#8250df",
    "SPY": "#57606a",
}
# one hue per measure, kept across every chart of the page
SPREAD_COLORS = {
    "baa_aaa": "#0969da",
    "baa10y": "#bf3989",
    "baa_gs10": "#8c959f",
}
SPREAD_NAMES = {
    "baa_aaa": "Baa − Aaa（穆迪，全是公司债）",
    "baa10y": "Baa − 10 年国债（BAA10Y，1993 起）",
    "baa_gs10": "Baa − 10 年国债月均（1953–1969）",
}


def load(name):
    return json.loads((RES / f"{name}.json").read_text())


S2, S3, S4, S5, S6 = (load(f"section{i}") for i in (2, 3, 4, 5, 6))
#: ICE's high-yield spread as aggregates only: its values stay out of public files (G245 lead, 2026-12-22)
HY = load("hy_oas_aggregate")
#: Under every table and chart built from Moody's yields (sections 5 and 6): FRED tags them "Copyrighted: Citation
#: Required" and Moody's asks for its consent before its data are redistributed, so the page shows spreads only.
MOODYS = "数据：穆迪 Baa、Aaa 收益率，经 FRED（圣路易斯联储）；版权归穆迪"


def series(d, idx="months", val="values"):
    """A saved {months, values} block as a Series."""
    return pd.Series(d[val], index=d[idx])


def roll(t):
    """Rolling 36-month betas of one fund (figures 4.1 and 4.2)."""
    r = S4["rolling"][t]
    return pd.DataFrame({"SPY": r["SPY"], "IEF": r["IEF"]}, index=r["months"])


def span(s, a, b):
    """The min and max of a Series between two labels (inclusive)."""
    w = s[(s.index >= a) & (s.index <= b)]
    return w.min(), w.max()


# ----------------------------------------------------------------------------------------------- formatting
def pct(x, k=1):
    return "—" if x is None or not np.isfinite(x) else f"{x * 100:.{k}f}%"


def num(x, k=2):
    return "—" if x is None or not np.isfinite(x) else f"{x:.{k}f}"


def sgn(x, k=2):
    return "—" if x is None or not np.isfinite(x) else f"{x:+.{k}f}"


class Labels:
    def __init__(self):
        self.n = {}

    def __call__(self, kind, sec):
        k = (kind, sec)
        self.n[k] = self.n.get(k, 0) + 1
        return f"{kind} {sec}.{self.n[k]}"


LAB = Labels()
LP: list = []
LT: list = []


def tbl(sec, title, head, rows, how, means, kind=""):
    label = LAB("表", sec)
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    k = f"<p class='kind'>{kind}</p>" if kind else ""
    return label, (
        f"<p class='cap'>{label}　{title}</p>{k}<table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>"
        f"<p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>{source_line(sec)}"
    )


def source_line(sec) -> str:
    """The Moody's line under every table and chart of sections 5 and 6 (all built from Moody's yields)."""
    return f"<p class='kind'>{MOODYS}</p>" if sec in (5, 6) else ""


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
        full_html=False, include_plotlyjs=False, config=ex_page.PLOTLY_CONFIG
    )
    k = f"<p class='kind'>{kind}</p>" if kind else ""
    return label, (
        f"<p class='cap'>{label}　{title}</p>{k}{div}"
        f"<p class='how'><b>怎么看：</b>{how}</p><p class='means'><b>说明什么：</b>{means}</p>{source_line(sec)}"
    )


def a(url, text):
    return f'<a href="{url}">{text}</a>'


def rows_by(records, key="index"):
    return {r[key]: r for r in records}


# ----------------------------------------------------------------------------------------------- events (worst days)
def event_note(d: str) -> str:
    """What happened on or around a date (month or day), in a few words. Dates from public record."""
    m = d[:7]
    table = [
        ("2008-09", "雷曼破产（9-15），AIG 救助，货币基金跌破面值"),
        ("2008-10", "雷曼之后的全面抛售，信用市场冻结"),
        ("2008-11", "金融危机继续，花旗救助"),
        ("2009-02", "银行股再跌，经济数据最差"),
        ("2009-03", "美股见底（3-09）前后"),
        ("2010-05", "欧债危机、闪崩（5-06）"),
        ("2011-09", "欧债危机、美国被降级（8 月）之后"),
        ("2013-06", "缩减购债恐慌（taper tantrum）"),
        ("2014-12", "油价急跌，能源债下跌"),
        ("2015-08", "人民币贬值（8-11），全球抛售"),
        ("2015-12", "油价下跌、能源和金属降级潮；Third Avenue 高收益基金暂停赎回（12-10）"),
        ("2018-10", "四季度抛售开始"),
        ("2020-03", "新冠冲击、市场流动性危机；美联储 3-23 宣布买公司债"),
        ("2020-06", "疫情二次扩散的担忧，美股单日大跌（6-11）"),
        ("2022-01", "加息预期升温"),
        ("2022-04", "加息 50 个基点前，利率急升"),
        ("2022-06", "5 月 CPI 超预期（6-10 公布），加息 75 个基点"),
        ("2022-08", "鲍威尔 Jackson Hole 讲话后利率再升"),
        ("2022-09", "加息 75 个基点、英国养老金危机，利率创新高"),
        ("2023-02", "通胀数据偏强，利率回升"),
        ("2003-07", "国债收益率急升（2003 年夏的债市抛售）"),
        ("2004-04", "就业数据强劲，加息预期，国债抛售"),
        ("2025-04", "美国宣布关税（4-02）之后的抛售"),
    ]
    for k, v in table:
        if m == k:
            return v
    return "—"


# ----------------------------------------------------------------------------------------------- section 1
def section1() -> str:
    src = {
        "ecb": "https://www.ecb.europa.eu/press/financial-stability-publications/fsr/focus/2020/html/ecb.fsrbox202011_03~578f4f74dc.en.html",
        "ice": "https://vaneck.com/globalassets/home/ucits/etf/income/usfa/h0cf.pdf",
        "bbg": "https://data.bloomberglp.com/professional/sites/10/Bloomberg-Index-Publications-Fixed-Income-Index-Methodology.pdf",
        "faln_sp": "https://www.ishares.com/us/literature/summary-prospectus/sp-ishares-fallen-angels-usd-bond-etf-10-31.pdf",
        "angl_2020": "https://www.sec.gov/Archives/edgar/data/1137360/000113736020000076/angelsummaryproasrevised22.htm",
        "angl_2019": "https://www.sec.gov/Archives/edgar/data/1137360/000113736019000268/vvtfallenangelhighyieldbon.htm",
        "acw": "https://www.newyorkfed.org/medialibrary/media/research/conference/2010/cb/Ambrose_Cai_Helwege1.pdf",
        "angl_fs": "https://www.vaneck.com/us/en/investments/angel-high-yield-bond-etf-angl-fact-sheet.pdf",
        "angl_pg": "https://www.vaneck.com/us/en/investments/fallen-angel-high-yield-bond-etf-angl/",
        "faln_pg": "https://www.ishares.com/us/products/283855/ishares-fallen-angels-usd-bond-etf",
        "hyg_pg": "https://www.ishares.com/us/products/239565/ishares-iboxx-high-yield-corporate-bond-etf",
        "jnk_pg": "https://www.ssga.com/us/en/intermediary/etfs/state-street-spdr-bloomberg-high-yield-bond-etf-jnk",
        "lqd_pg": "https://www.ishares.com/us/products/239566/ishares-iboxx-investment-grade-corporate-bond-etf",
    }
    lab1, t1 = tbl(
        1,
        "五只信用 ETF 的基本情况",
        [
            "基金",
            "成立",
            "费率",
            "跟踪指数",
            "有效久期",
            "平均期限",
            "持仓数",
            "评级分布（占基金 %）",
            "最大行业",
            "截至 · 来源",
        ],
        [
            [
                "ANGL（VanEck）",
                "2012-04-10",
                "0.25%",
                "ICE 美国堕落天使高收益 10% 上限指数（H0CF）",
                "4.40 年",
                "9.15 年",
                "132",
                "BBB 3.5 · BB 63.5 · B 26.3 · CCC 5.0 · 无评级 1.2",
                "非必需消费 34.7%",
                f"2026-11-30 · {a(src['angl_fs'], '月报')}、{a(src['angl_pg'], '产品页')}",
            ],
            [
                "FALN（iShares）",
                "2016-06-14",
                "0.25%",
                "彭博美国高收益堕落天使 3% 上限指数",
                "4.38 年",
                "6.82 年",
                "160",
                "BBB 0.3 · BB 73.5 · B 21.4 · CCC 3.6 · 现金 1.1",
                "非必需消费 27.9%",
                f"2026-12-18 · {a(src['faln_pg'], '产品页')}",
            ],
            [
                "HYG（iShares）",
                "2007-04-04",
                "0.49%",
                "iBoxx 美元流动性高收益指数",
                "3.13 年",
                "4.22 年",
                "1,333",
                "BBB 0.5 · BB 60.5 · B 31.1 · CCC 6.7 · 其他 1.2",
                "非必需消费 17.5%",
                f"2026-12-18 · {a(src['hyg_pg'], '产品页')}",
            ],
            [
                "JNK（SPDR）",
                "2007-11-28",
                "0.40%（总费率；未找到净费率）",
                "彭博高收益高流动性指数",
                "3.19 年",
                "4.99 年",
                "1,152",
                "Baa3 0.0 · Ba 56.3 · B 37.2 · Caa 及以下 6.7",
                "非必需消费 15.9%",
                f"2026-12-18 · {a(src['jnk_pg'], '产品页')}",
            ],
            [
                "LQD（iShares）",
                "2002-07-22",
                "0.14%",
                "iBoxx 美元流动性投资级指数",
                "7.58 年",
                "12.59 年",
                "3,214",
                "AAA 1.3 · AA 12.1 · A 46.2 · BBB 39.9",
                "银行 22.5%",
                f"2026-12-18 · {a(src['lqd_pg'], '产品页')}",
            ],
        ],
        "每行一只基金，数字都是发行人网站当前公布的（不是 2025-09 的历史值）。评级分布各家口径不同：iShares 用三家评级的中间值，"
        "VanEck 用标普和穆迪中较低的一个（所以 ANGL 还有 3.5% 的 BBB），SPDR 用穆迪的写法。",
        "两只堕落天使基金的久期（约 4.4 年）比 HYG、JNK（约 3.2 年）长 1 年多，比 LQD（7.6 年）短；BB 占六到七成，"
        "比普通高收益基金更集中在高收益里最好的一档，行业也更集中。JNK 不在本页的数据里（湖里没有它的价格），只列事实。",
        kind="来源：各发行人网站，2026-12-18 到 2026-11-30 读取（研究员子任务，2026-12-22 对过原文）。",
    )
    lab2, t2 = tbl(
        1,
        "两个堕落天使指数的规则",
        ["", "ICE H0CF（ANGL 2020-02-28 起跟踪）", "彭博 BHYFTRUU（FALN）"],
        [
            ["入选", "发行时是投资级，现在平均评级（穆迪、标普、惠誉的平均）是高收益", "以前平均评级是投资级，现在是高收益（三家取中间值）"],
            [
                "规模和期限",
                "未偿 ≥ 2.5 亿美元；发行时期限 ≥ 18 个月，再平衡时剩余 ≥ 1 年；固定票息",
                "未偿 ≥ 1.5 亿美元；剩余期限 ≥ 1 年；固定票息",
            ],
            ["发行人上限", "单一发行人 10%", "单一发行人 3%"],
            [
                "规模不够时",
                "指数市值低于 500 亿美元时，从原始发行的高收益指数（H0HY）里补入已在指数中的发行人的高级债，补到 600 亿；回到 600 亿以上后先减半再移出",
                "—",
            ],
            ["再平衡", "每月最后一天；用最后一个工作日前 3 个工作日的信息", "彭博通用规则：大多数指数每月再平衡（未找到这个指数自己的文件）"],
            [
                "退出",
                "不再满足入选条件时月底移出：升回投资级、剩余期限不到 1 年、规模不够或违约。规则里没有“降级后多久必须移出”的时限（研究员的读法，原文没有明说）",
                "未核实",
            ],
        ],
        "左右对比两只基金跟踪的指数。规则是改写，原文见链接，ICE 的规则文件禁止转载，只链接不照抄。",
        "关键差别在“发行时是投资级”还是“以前是投资级”：彭博的口径更宽。ANGL 的 10% 上限比 FALN 的 3% 宽得多，"
        "持仓更集中（132 对 160 只）。2020-02-28 之前 ANGL 跟踪的旧指数（H0FA）有没有上限，没有读到它自己的规则，未核实。",
        kind=f"来源：{a(src['ice'], 'ICE H0CF 规则（2024-06-07）')}、{a(src['faln_sp'], 'FALN 摘要招募说明书（2026-02-27）')}、"
        f"{a(src['bbg'], '彭博固定收益指数方法（2026-01-08）')}、{a(src['angl_2020'], 'ANGL 2020-02-28 修订的摘要招募说明书')}。",
    )
    return f"""
<h2 id="s1">1. 产品</h2>
<p><b>堕落天使是什么。</b>一家公司的债券被至少一家主要评级机构从投资级（BBB− 及以上）降到高收益（BB+ 及以下），
这只债就叫堕落天使（{a(src['ecb'], 'ECB《金融稳定评论》2020-11 专栏')}）。指数按三家评级的平均或中间值判断，
所以一家降级不一定就进指数。和直接以高收益发行的债相比，它们通常规模大、期限长、发行人原本是大公司。</p>
<p><b>谁被迫卖，谁买。</b>保险公司持有的债一旦落到高收益，按美国保险监管协会（NAIC）的资本规则要多占资本，
{a(src['acw'], 'Ambrose、Cai、Helwege（2010）')}发现保险公司在降级后明显加快卖出；只能持有投资级的基金和跟踪投资级指数的基金也要卖
（ECB 2020，指数基金不一定全部照指数复制）。资料没有点名买方；按机制，接手的是高收益基金、堕落天使基金和不受投资级约束的资金
（研究员的推断）。结局：按穆迪 20 年的数据（ECB 引用），约四分之一升回投资级，近一半留在高收益，12% 违约。</p>
<p><b>2020-02-28 的指数更换。</b>ANGL 从 ICE BofAML 美国堕落天使高收益指数（H0FA）换成 ICE 美国堕落天使高收益 10% 上限指数（H0CF），
{a(src['angl_2020'], '2020-02-28 修订的招募说明书')}写明了日期。新指数有 10% 的发行人上限和规模补足规则。
换指数之后正好是 2020 年 3 月的降级潮（福特、西方石油等大发行人降级），所以本页凡是跨过这个日期的 ANGL 数字，都包含了换指数的影响。</p>
{t1}
{t2}
<p class="kind">未核实：H0FA 在 2020 年以前有没有上限；FALN 指数的再平衡日、退出规则和降级后是否有时限；NAIC 的资本系数表（naic.org 拒绝自动读取，
VanEck 的 NAIC 说明页注明“不得公开分发”，本页不引用）。</p>"""


# ----------------------------------------------------------------------------------------------- section 2
def section2() -> str:
    etf = S2["etf"]
    lab, t = tbl(
        2,
        "ETF 价格数据：从哪天起，缺口和零成交日",
        [
            "基金",
            "第一天",
            "最后一天（截止 2025-09-30）",
            "交易日",
            "零成交日",
            "最后一个零成交日",
            "收益为零的日子",
            "缺收益的日子",
        ],
        [
            [
                r["ticker"],
                r["first"],
                r["last"],
                f"{r['days']:,}",
                r["zero_volume_days"],
                r["zero_volume_last"] or "—",
                r["zero_return_days"],
                r["missing_return_days"],
            ]
            for r in etf
        ],
        "每行一只基金在湖里的日线（yfinance，2026-12-22 所有者签收的 WARN 版本）。零成交日是那天一股都没成交，价格只是挂在那里；"
        "缺收益的一天是每只基金的第一天（没有前一天的价格）。",
        "ANGL 有 30 个零成交日，最后一个在 2014-10-07；FALN 36 个，最后一个在 2017-05-19。所以签收时规定 ANGL 2015 年前、"
        "FALN 2018 年前只用月度收益，本页日度的统计都从 2018-01 起（六只基金同一段）。HYG、LQD、IEF、SPY 没有零成交日。",
        kind="来源：数据湖 yfinance/etf_bars；签收限制 SL-010（2026-12-21）。",
    )
    names = {
        "BAA": "穆迪 Baa 公司债收益率（月均）",
        "AAA": "穆迪 Aaa 公司债收益率（月均）",
        "BAA10Y": "Baa 减 10 年国债（日度）",
        "GS10": "10 年国债收益率（月均）",
        "FEDFUNDS": "联邦基金有效利率（月均）",
        "USREC": "NBER 衰退月份（0/1）",
        "CPIAUCSL": "CPI（月度）",
        "UNRATE": "失业率",
        "INDPRO": "工业生产指数",
        "PAYEMS": "非农就业人数",
        "DFF": "联邦基金有效利率（日度）",
        "T10Y2Y": "10 年减 2 年国债",
        "VIXCLS": "VIX",
        "DRTSCILM": "银行收紧工商贷款标准的净比例（季度）",
        "BAMLH0A0HYM2": "ICE 美国高收益利差（OAS）",
    }
    new = {"BAA", "AAA", "GS10", "FEDFUNDS", "USREC", "DRTSCILM"}
    lab2, t2 = tbl(
        2,
        "宏观和利差序列",
        ["序列", "是什么", "第一期", "本页读到", "期数", "最长间隔（天）", "说明"],
        [
            [
                r["series"],
                names.get(r["series"], ""),
                r["first"],
                r["last"],
                f"{r['n']:,}",
                num(r["longest_gap_days"], 0),
                "；".join(
                    x
                    for x in [
                        (
                            "2026-12-22 新入湖（本任务），第二次核验通过，所有者 2026-12-23 签收"
                            if r["series"] in new
                            else ""
                        ),
                        ("只有最近 3 年" if r["series"] == "BAMLH0A0HYM2" else ""),
                    ]
                    if x
                ),
            ]
            for r in S2["fred"]
        ],
        "每行一个 FRED 序列。“本页读到”是截止 2025-09-30 时的最后一期。月度序列的间隔是 31 天，日度序列的间隔是周末和假日。",
        "长历史只有穆迪的 Baa 和 Aaa（1919 年起）。高收益利差（ICE OAS）在 FRED 上只保留最近三年，湖里从 2023-11-28 开始，"
        "所以本页不能画 1997 年以来的高收益利差，只能用 Baa 利差代替。USREC 和 NBER 的官方表在 1953 年以来的每个月都一致。",
        kind="来源：FRED（圣路易斯联储），数据湖 fred/macro/global/native；新序列 2026-12-22 入湖，按事先登记的发布滞后对齐。",
    )
    return f"""
<h2 id="s2">2. 数据</h2>
<p><b>Baa 利差不是高收益利差。</b>Baa 是投资级里最低的一档（BBB），比堕落天使高一级。所以 Baa 利差能说明“信用风险的价格”整体怎么随经济周期变化，
但说不出高收益债自己的利差有多宽、违约风险溢价有多大。ICE 的高收益利差（BAMLH0A0HYM2）在 FRED 上只保留三年，不能拼接，本页也不拼接。
联储的 Gilchrist–Zakrajšek 利差（1973 年起，用个券算的）是更好的长序列，本页没有下载，等主管问过条款再说。</p>
<p><b>两段保留窗口。</b>RES-001 把 1970-01 到 1992-12 的国债收益率留作别的研究的检验段，本页不读。所以 1993 年以前的长历史一律用 Baa − Aaa
（两边都是公司债，不用国债），Baa − 10 年国债只从 1993-01 起读，1953–1969 段只在图 5.1 里画出。</p>
<p><b>六个新序列的核验。</b>第一次核验没通过，错在我们自己的核验程序，不在数据：
一是它对百分比序列只认 −20 到 100，而 DRTSCILM（银行收紧贷款标准的净比例，“收紧的银行占比减放松的占比”）本来就可以在 −100 到 +100 之间，
有 8 个季度（放松最多时，最低 −32.4）被判为超出范围；二是这次只入湖了六个序列，三个参照值（失业率、10 年国债）不在这次的清单里，程序没有去湖里读，
把它们当成了没通过。主管决定把“净比例”序列的范围放到 −100 到 100、让参照值和恒等式检查到湖里读别的序列、读不到的记为“没跑”而不算通过，
并加了两个 DRTSCILM 参照值（2008-10 是 83.6，2020-07 是 71.2）。第二次核验通过（参照值 5 个全对）。主管另外拿已经签收的数据核对过这六个序列：Baa 减 10 年国债月均收益率（BAA − GS10）和 BAA10Y 的月均
在 491 个月里相差不超过 0.014 个百分点；GS10 和 DGS10 的月均在 1993 年以来 407 个月里相差不超过 0.005；FEDFUNDS 和 DFF 的月均在 869 个月里
相差不超过 0.005；USREC 和 NBER 的表在 1953-08 以来 880 个月全部一致；六个序列都没有缺月、重复或空值；AAA 没有第二个来源，
DRTSCILM 用美联储发布里的两个值核对。两次的报告都保留；所有者 2026-12-23 签收，这一页在签收之后才发出。</p>
<p><b>版权。</b>穆迪的 Baa、Aaa 收益率和 BAA10Y 在 FRED 上标着“有版权，需注明出处”，穆迪的声明要求转载前取得它的同意。
所以本页只画利差，不列两档收益率本身；第 5、6 节每张图表下面都注明“{MOODYS}”。ICE 的高收益利差同样不能转载，本页只给它的汇总数（图 5.1）。</p>
{t}
{t2}"""


# ----------------------------------------------------------------------------------------------- section 3
def section3() -> str:
    ets = ["ANGL", "FALN", "HYG", "LQD", "IEF", "SPY"]
    dd = rows_by(S3["dist_daily_common"])
    dm = rows_by(S3["dist_monthly_common"])
    HY3 = ("ANGL", "FALN", "HYG")
    wd, wm = S3["windows"]["daily_common"], S3["windows"]["monthly_common"]
    # figure 3.1: share of days by z-score against the normal curve, log scale
    fig = go.Figure()
    for t in ["ANGL", "HYG", "SPY"]:
        h = S3["hist_daily_common_z"][t]
        e = np.array(h["edges"])
        c = np.array(h["count"], float)
        mid = (e[1:] + e[:-1]) / 2
        dens = c / c.sum() / (e[1] - e[0])
        fig.add_trace(
            go.Scatter(
                x=mid[dens > 0],
                y=dens[dens > 0],
                mode="markers",
                name=t,
                marker=dict(
                    size=9, color=COLORS[t], line=dict(width=2, color="#ffffff")
                ),
            )
        )
    zz = np.linspace(-8, 8, 321)
    fig.add_trace(
        go.Scatter(
            x=zz,
            y=np.exp(-(zz**2) / 2) / np.sqrt(2 * np.pi),
            name="正态分布",
            line=dict(color="#8c959f", dash="dash", width=2),
        )
    )
    fig.update_yaxes(
        type="log",
        title="密度（对数刻度）",
        range=[-3.1, 0],
        tickvals=[1, 0.1, 0.01, 0.001],
        ticktext=["1", "0.1", "0.01", "0.001"],
    )
    fig.update_xaxes(title="日收益除以它自己的标准差（z）")
    _, f1 = fig_html(
        3,
        "日收益分布对比正态分布（2018-01 到 2025-09）",
        fig,
        "横轴把每只基金的日收益除以它自己的标准差，三只基金放在同一把尺上；纵轴是对数刻度，越往两边越能看出尾部。虚线是正态分布。"
        "两边每个点大多只有一两天（一天约 0.003），最底下那排点就是“只有一天”。",
        f"中间部分三只都比正态更尖，两边远高于虚线：正态分布下 6 个标准差的一天几乎不会发生，ANGL 在这 {wd[2]:,} 天里有好几天。"
        "ANGL 左尾最长，最差一天是 2020-03-18 的 −9.3%，约 15 个标准差。",
        kind="直觉：如果收益是正态的，点应该沿着虚线走；点高出虚线越多，“百年一遇”的日子就越常见。",
    )
    lab_d, t_d = tbl(
        3,
        "日收益和月收益的形状",
        ["基金", "日 标准差", "日 偏度", "日 超额峰度", "月 标准差", "月 偏度", "月 超额峰度", "月 Jarque-Bera"],
        [
            [
                t,
                pct(dd[t]["sd"], 2),
                num(dd[t]["skew"]),
                num(dd[t]["excess_kurtosis"], 1),
                pct(dm[t]["sd"], 2),
                num(dm[t]["skew"]),
                num(dm[t]["excess_kurtosis"], 1),
                num(dm[t]["jarque_bera"], 0),
            ]
            for t in ets
        ],
        f"日度用 {wd[0]} 到 {wd[1]} 的 {wd[2]:,} 个交易日，月度用 {wm[0]} 到 {wm[1]} 的 {wm[2]} 个月，六只基金同一段。"
        "偏度为负表示左尾更长（大跌比大涨多）；超额峰度是比正态分布多出来的“尖和厚”，正态为 0。Jarque-Bera 大于 6 就不像正态。",
        f"ANGL 的日超额峰度 {num(dd['ANGL']['excess_kurtosis'], 0)}、偏度 {num(dd['ANGL']['skew'], 1)}，比 SPY（{num(dd['SPY']['excess_kurtosis'], 0)}、{num(dd['SPY']['skew'], 1)}）"
        f"厚得多；到了月度，三只高收益基金的偏度都在 {num(max(dm[t]['skew'] for t in HY3), 1)} 到 {num(min(dm[t]['skew'] for t in HY3), 1)}，SPY 只有 {num(dm['SPY']['skew'], 1)}，IEF 和 LQD 的月收益接近正态。"
        "高收益债的“平时稳、偶尔大跌”在月度上也还在。",
        kind="符号：偏度 = 三阶标准化矩；超额峰度 = 四阶标准化矩 − 3；JB = n/6·(偏度² + 超额峰度²/4)。",
    )
    tdd = rows_by(S3["tails_daily_common_10vol"])
    tdx = rows_by(S3["tails_daily_common_10vol_ex_covid"])
    ku = S3["kurt_daily_common"]
    lm = S3["tails_monthly_long_vs_spy_10vol"]
    cw = S3["covid_window"]

    def mcell(t, lab):
        if t == "SPY":
            return "—"
        r = lm[t][lab]
        return f"{pct(r['es5'], 1)} / {pct(r['es5_spy'], 1)}"

    lab_t, t_t = tbl(
        3,
        f"尾部：全部日子和去掉 2020-02-20 到 04-30 的 {cw['days']} 天（同样 10% 年化波动）",
        [
            "基金",
            "日 超额峰度 全部",
            "去掉 50 天",
            "日 1% 预期亏损 全部",
            "去掉 50 天",
            "日 5% 预期亏损 全部",
            "去掉 50 天",
            "月 5% 预期亏损 / SPY 同月 全部",
            "去掉 2020-02 到 04",
            "月度样本",
        ],
        [
            [
                t,
                num(ku[t]["all"], 1),
                num(ku[t]["ex_covid"], 1),
                pct(tdd[t]["es_0.01"], 2),
                pct(tdx[t]["es_0.01"], 2),
                pct(tdd[t]["es_0.05"], 2),
                pct(tdx[t]["es_0.05"], 2),
                mcell(t, "all"),
                mcell(t, "ex_covid"),
                "—" if t == "SPY" else f"{lm[t]['first']} 起 {lm[t]['all']['n']} 个月",
            ]
            for t in ets
        ],
        f"日度六只基金同一段（{wd[0]} 到 {wd[1]}，{wd[2]:,} 天），“去掉 50 天”是拿掉 2020-02-20 到 04-30 的 {cw['days']} 个交易日。"
        "每一栏先把基金按那一段的波动乘一个常数，调成每年 10% 的波动（事后调的，不是交易规则）。预期亏损是最差 1% 或 5% 那些日子（月份）的平均亏损。"
        "月度一栏用每只基金自己的长样本（第一个完整月起），旁边是 SPY 在同样月份、同样调到 10% 波动的数字；"
        "5% 的月份数够多（HYG 221 个月里约 11 个），1% 只是一两个月的平均，所以月度只给 5%。",
        f"厚尾几乎全来自那几周：去掉 50 天，ANGL 的日超额峰度从 {num(ku['ANGL']['all'], 0)} 降到 {num(ku['ANGL']['ex_covid'], 1)}，"
        f"比 SPY（{num(ku['SPY']['ex_covid'], 1)}）还低；日 1% 预期亏损从 {pct(tdd['ANGL']['es_0.01'], 2)} 降到 {pct(tdx['ANGL']['es_0.01'], 2)}，"
        f"和 SPY（{pct(tdx['SPY']['es_0.01'], 2)}）差不多。月度长样本里，同样波动下 HYG 最差 5% 月份平均亏 {pct(lm['HYG']['all']['es5'], 1)}，"
        f"SPY 同月 {pct(lm['HYG']['all']['es5_spy'], 1)}；LQD {pct(lm['LQD']['all']['es5'], 1)} 对 {pct(lm['LQD']['all']['es5_spy'], 1)}；"
        f"ANGL {pct(lm['ANGL']['all']['es5'], 1)} 对 {pct(lm['ANGL']['all']['es5_spy'], 1)}。所以同样波动下信用的尾巴和股票差不多，"
        "信用特有的是少数几周的急跌急涨：2020 年 3 月跌得最深，月底前已经弹回四成多（表 3.7）。",
        kind="直觉：一只基金的峰度可以被一个事件撑起来。去掉 50 天、峰度从 48 掉到 7，说明“肥尾”说的是一次流动性事件，"
        "不是每年都会来的常态。月度 ANGL 从 2012-05（第一个完整月）算是 161 个月；从 2012-06 算是 160 个月、6.4% 对 6.1%。",
    )

    # worst days and months

    def worst_rows(kind):
        src = S3["worst_days"] if kind == "d" else S3["worst_months"]
        out = []
        for i in range(10):
            row = [str(i + 1)]
            for t in ["ANGL", "HYG", "LQD", "SPY"]:
                r = src[t][i]
                d = r["date"] if kind == "d" else r["month"]
                row.append(
                    f"{d}　{pct(r['return'], 1)}<br><span class='kind'>{event_note(d)}</span>"
                )
            out.append(row)
        return out

    _, t_wd = tbl(
        3,
        "最差的 10 天",
        ["", "ANGL（2015 起）", "HYG（2007 起）", "LQD（2002 起）", "SPY（2002 起）"],
        worst_rows("d"),
        "每只基金在湖里可用的全段（ANGL 只用 2015 年起的日度），按日收益从低到高排。小字是当时发生了什么。",
        "ANGL 最差的 10 天里有 6 天在 2020 年 3 月；HYG 和 LQD 最差的日子在 2008 年 9–10 月，其次才是 2020 年 3 月。"
        "2008 年 ANGL 还不存在，所以“ANGL 最差一天”只代表 2015 年以来。",
    )
    _, t_wm = tbl(
        3,
        "最差的 10 个月",
        ["", "ANGL（2012-05 起）", "HYG", "LQD", "SPY"],
        worst_rows("m"),
        "月收益是当月日总收益连乘。ANGL 从 2012-05 起（月度可以用全段）。",
        "ANGL 最差 10 个月里 2022 年占 4 个（加息），2020-03 一个就是 −13.9%。LQD 最差的几个月一半是利率（2003-07、2022、2023-02），"
        "说明投资级公司债的大跌多半来自利率，高收益债的大跌多半来自信用和股市。",
    )
    # rolling vol
    rv = S3["rolling_vol"]
    fig = go.Figure()
    for t in ["ANGL", "HYG", "LQD", "SPY"]:
        fig.add_trace(
            go.Scatter(
                x=rv["dates"],
                y=[None if v is None else v * 100 for v in rv[t]],
                name=t,
                line=dict(color=COLORS[t], width=2),
            )
        )
    fig.update_yaxes(title="过去 63 个交易日的年化波动（%）")
    rv_hyg = series(S3["rolling_vol"], "dates", "HYG").dropna()
    rv_angl = series(S3["rolling_vol"], "dates", "ANGL").dropna()
    _, f2 = fig_html(
        3,
        "波动聚集：过去 3 个月的波动",
        fig,
        "每条线是过去 63 个交易日的日收益标准差乘 √252，每周取一个点。ANGL 2015 年起（签收限制）。",
        f"高波动一来就持续几个月：HYG 在 {rv_hyg.idxmax()[:7]} 到 {pct(rv_hyg.max(), 0)}，ANGL 在 {rv_angl.idxmax()[:7]} 到 "
        f"{pct(rv_angl.max(), 0)}（3 月那几周还在 63 天的窗口里），平时（中位数）HYG {pct(rv_hyg.median(), 1)}、ANGL {pct(rv_angl.median(), 1)}。"
        "表 3.5 的平方收益自相关是同一件事的数字版。",
        height=380,
    )
    ac = rows_by(S3["acf_daily"])
    acs = rows_by(S3["acf_daily_sq"])
    acm = rows_by(S3["acf_monthly"])
    _, t_ac = tbl(
        3,
        "自相关：价格是否滞后，波动是否聚集",
        ["基金", "日收益 滞后 1", "滞后 2", "滞后 5", "平方日收益 滞后 1", "滞后 10", "滞后 21", "月收益 滞后 1"],
        [
            [
                t,
                sgn(ac[t]["lag1"]),
                sgn(ac[t]["lag2"]),
                sgn(ac[t]["lag5"]),
                sgn(acs[t]["lag1"]),
                sgn(acs[t]["lag10"]),
                sgn(acs[t]["lag21"]),
                sgn(acm[t]["lag1"]),
            ]
            for t in ets
        ],
        f"今天的收益和 k 天前的相关系数。日度没有相关时，±{num(ac['ANGL']['band'], 3)} 以内都是噪声；月度是 ±{num(acm['ANGL']['band'], 2)}。"
        "平方收益的自相关衡量“今天波动大，明天是不是也大”。",
        f"LQD（{sgn(ac['LQD']['lag1'])}）和 FALN（{sgn(ac['FALN']['lag1'])}）日收益滞后 1 天正相关，SPY 是 {sgn(ac['SPY']['lag1'])}："
        "公司债不是每只每天都成交，基金的价格要几天才追上，这就是“价格滞后”。所以日度的贝塔会低估债券基金对股票的真实敏感度（见表 4.2）。"
        "平方收益在所有基金上都显著为正：波动会聚集。",
    )
    dw = S3["drawdowns_monthly_own"]
    rows = []
    for t in ["ANGL", "FALN", "HYG", "LQD", "IEF", "SPY"]:
        for i, r in enumerate(dw[t][:3]):
            rows.append(
                [
                    t if i == 0 else "",
                    r["peak"][:7],
                    r["trough"][:7],
                    (r["recovery"] or "未回到")[:7],
                    pct(r["depth"]),
                    r["periods_to_trough"],
                    "—"
                    if r["periods_to_recover"] is None
                    else int(r["periods_to_recover"]),
                ]
            )
    _, t_dd = tbl(
        3,
        "最深的三次回撤（月度，各自全段）",
        ["基金", "高点", "低点", "回到高点", "深度", "高点到低点（月）", "低点到回本（月）"],
        rows,
        "用月收益连乘算净值，从前一个高点跌到低点的幅度。每只基金用它在湖里的全段，所以 HYG 和 LQD 包括 2008 年，ANGL 和 FALN 不包括。",
        "按月末算，ANGL 最深的一次是 2022 年（−18.1%），比 2020 年新冠（−14.6%）深；按每天算正好反过来（表 3.7）。"
        "LQD 2020-12 开始的回撤到 2025-09 还没回本。HYG 2008 年跌了 30%，一年后回本。",
    )
    ddv = S3["drawdowns_daily_vs_month_end"]
    rows = []
    for t in ["ANGL", "FALN", "HYG", "LQD"]:
        r20, r22 = ddv[f"{t}_2020"], ddv[f"{t}_2022"]
        rows.append(
            [
                t,
                f"{pct(r20['daily_depth'])}（{r20['daily_trough']}）",
                pct(r20["month_end_depth"]),
                pct(r20["recovered_by_2020_03_31"], 0),
                f"{pct(r22['daily_depth'])}（{r22['daily_trough']}）",
                pct(r22["month_end_depth"]),
            ]
        )
    _, t_ddv = tbl(
        3,
        "2020 和 2022：每天算的回撤和月末算的回撤",
        ["基金", "2020 每天（低点）", "2020 月末", "到 2020-03-31 收回", "2022 每天（低点）", "2022 月末"],
        rows,
        "总收益净值从之前最高点到这一段最低点的跌幅。“每天”看每个交易日，“月末”只看每个月最后一天。"
        "“到 2020-03-31 收回”是到 3 月底已经涨回了跌幅的多少。ANGL 2015 年起、FALN 2018 年起用日度（签收限制）。",
        f"按每天算，2020 年比 2022 年深：ANGL {pct(ddv['ANGL_2020']['daily_depth'])} 对 {pct(ddv['ANGL_2022']['daily_depth'])}，"
        f"HYG {pct(ddv['HYG_2020']['daily_depth'])} 对 {pct(ddv['HYG_2022']['daily_depth'])}。只有 LQD 两种算法都是 2022 年更深（利率）。"
        f"2020 年的低点在 3 月 19–23 日，到 3 月底 ANGL 已经收回 {pct(ddv['ANGL_2020']['recovered_by_2020_03_31'], 0)}，"
        "所以月末的数字把它藏起来了。2022 年是慢慢跌下去的，每天和月末差不多。",
        kind="直觉：同一段历史，看日线还是月线，会得出“哪次更糟”相反的答案。急跌急涨的流动性事件只有日线看得见。",
    )
    return f"""
<h2 id="s3">3. 分布</h2>
<p>先看收益长什么样。直觉：如果一只基金的收益接近正态，标准差就够描述它的风险；如果尾巴很厚，同样的标准差下坏日子会更坏。</p>
{f1}
{t_d}
{t_t}
{t_wd}
{t_wm}
{f2}
{t_ac}
{t_dd}
{t_ddv}"""


# ----------------------------------------------------------------------------------------------- section 4
def section4() -> str:
    F = S4["fits"]

    def line(f):
        return [
            num(f["coef"]["SPY"]),
            num(f["t"]["SPY"], 1),
            num(f["coef"].get("IEF", np.nan)),
            num(f["t"].get("IEF", np.nan), 1),
            num(f["r2"]),
            num(f["share"]["SPY"]),
            str(f["n"]),
        ]

    rows = []
    for t in ["ANGL", "FALN", "HYG", "LQD"]:
        for k, name in (("all", "全部月份"), ("calm", "平静月份"), ("stress", "压力月份")):
            rows.append([t if k == "all" else "", name] + line(F[t][k]))
        if t == "ANGL":
            rows.append(["", "换指数前（到 2020-02）"] + line(F[t]["before_2020_02"]))
            rows.append(["", "换指数后（2020-03 起）"] + line(F[t]["after_2020_02"]))
    _, t1 = tbl(
        4,
        "月收益对 SPY 和 IEF 的回归",
        ["基金", "样本", "SPY 贝塔", "t", "IEF 贝塔", "t", "R²", "其中 SPY 解释的部分", "月数"],
        rows,
        "每个月基金的收益 = 常数 + a × SPY 当月收益 + b × IEF 当月收益 + 误差，标准误用 Newey-West（滞后 3 个月）。"
        f"“压力月份”是当月 VIX 某天收在 30 以上，或 SPY 某天比 252 日高点低 20% 以上（共 {S4['stress_months']} 个月）。"
        "“其中 SPY 解释的部分”把 R² 拆开，SPY 和 IEF 两部分相加等于 R²。",
        f"高收益基金的月收益六成能用股票和国债解释，几乎全是股票：ANGL 的 R² {num(F['ANGL']['all']['r2'])}，其中 SPY 占 {num(F['ANGL']['all']['share']['SPY'])}。"
        f"压力月份 SPY 贝塔从 {num(F['ANGL']['calm']['coef']['SPY'])} 升到 {num(F['ANGL']['stress']['coef']['SPY'])}，IEF 贝塔从 {num(F['ANGL']['calm']['coef']['IEF'])} 降到 "
        f"{num(F['ANGL']['stress']['coef']['IEF'])}（t {num(F['ANGL']['stress']['t']['IEF'], 1)}）：平时国债涨时它也涨一点，危机里这层保护没有了。"
        f"LQD 反过来，主要是利率（IEF 贝塔 {num(F['LQD']['all']['coef']['IEF'])}）。",
        kind="直觉：贝塔 0.5 表示 SPY 一个月跌 10%，这只基金平均跌 5%。同期回归只描述两者一起怎么动，不说明谁领先谁。",
    )
    fig = go.Figure()
    for t in ["ANGL", "FALN", "HYG", "LQD"]:
        r = S4["rolling"][t]
        fig.add_trace(
            go.Scatter(
                x=r["months"], y=r["SPY"], name=t, line=dict(color=COLORS[t], width=2)
            )
        )
    fig.update_yaxes(title="对 SPY 的贝塔（过去 36 个月）")
    ra, rh, rl = roll("ANGL"), roll("HYG"), roll("LQD")
    a1, a2 = span(ra["SPY"], "2022-01", "2023-02"), span(
        ra["SPY"], "2023-03", "2024-12"
    )
    h1, h2 = span(rh["SPY"], "2022-01", "2023-02"), span(
        rh["SPY"], "2023-03", "2024-12"
    )
    l22, l23 = span(rl["IEF"], "2022-01", "2022-12"), span(
        rl["IEF"], "2023-03", "2025-09"
    )
    _, f1 = fig_html(
        4,
        "滚动 36 个月对 SPY 的贝塔",
        fig,
        "每个点是截至那个月的过去 36 个月里，基金对 SPY 和 IEF 同时回归得到的 SPY 系数。",
        "股票贝塔不是常数，是压力月份撑起来的：2008–2009 和 2020 年进入窗口时 HYG 和 ANGL 的贝塔都升高。"
        f"2022-01 到 2023-02 窗口里还有 2020 年 3 月，ANGL 的 SPY 贝塔在 {num(a1[0])}–{num(a1[1])}；3 月移出窗口后"
        f"（2023-03 到 2024-12）降到 {num(a2[0])}–{num(a2[1])}，2025-09 是 {num(ra['SPY'].iloc[-1])}。"
        f"HYG 同样：{num(h1[0])}–{num(h1[1])}，{num(h2[0])}–{num(h2[1])}，{num(rh['SPY'].iloc[-1])}。",
        height=360,
    )
    fig = go.Figure()
    for t in ["ANGL", "FALN", "HYG", "LQD"]:
        r = S4["rolling"][t]
        fig.add_trace(
            go.Scatter(
                x=r["months"], y=r["IEF"], name=t, line=dict(color=COLORS[t], width=2)
            )
        )
    fig.update_yaxes(title="对 IEF 的贝塔（过去 36 个月）")
    _, f2 = fig_html(
        4,
        "滚动 36 个月对 IEF 的贝塔",
        fig,
        "同一个回归里 IEF 的系数，和图 4.1 分开画，是为了每张图只有一把尺。",
        f"LQD 的利率贝塔从 {num(rl['IEF'].min())}（{rl['IEF'].idxmin()}）到 {num(rl['IEF'].max())}（{rl['IEF'].idxmax()}），"
        f"2022 年 {num(l22[0])}–{num(l22[1])}，3 月移出窗口后 {num(l23[0])}–{num(l23[1])}；"
        "高收益基金的利率贝塔时正时负，危机窗口里接近零甚至为负：利率下跌（国债涨）的时候，信用利差往往在扩大，两者抵消。",
        height=360,
    )
    D, W = S4["daily_fits"], S4["weekly_fits"]
    rows = []
    for t in ["ANGL", "FALN", "HYG", "LQD"]:
        m = F[t]["all"]
        rows.append(
            [
                t,
                num(D[t]["coef"]["SPY"]),
                num(W[t]["coef"]["SPY"]),
                num(m["coef"]["SPY"]),
                num(D[t]["coef"]["IEF"]),
                num(W[t]["coef"]["IEF"]),
                num(m["coef"]["IEF"]),
            ]
        )
    _, t2 = tbl(
        4,
        "日度、周度、月度回归的贝塔",
        ["基金", "SPY 日", "SPY 周", "SPY 月", "IEF 日", "IEF 周", "IEF 月"],
        rows,
        "日度和周度用 2018-01 到 2025-09，月度用各自全段。周是周三到周三。",
        "ANGL 的股票贝塔从日度 0.38 到月度 0.46：价格滞后让短频率的贝塔偏小（表 3.5）。按日度数据对冲高收益债的股票风险，会对冲不够。",
    )
    return f"""
<h2 id="s4">4. 和股票、利率的关系</h2>
<p>问题：买高收益债，买到的有多少只是股票风险？</p>
{t1}
{f1}
{f2}
{t2}"""


# ----------------------------------------------------------------------------------------------- section 5
def shade(fig, cycles, x0="1919-01"):
    for c in cycles:
        p = pd.Period(c["peak"], "M") + 1
        if str(p) < x0:
            continue
        fig.add_vrect(
            x0=str(p) + "-01",
            x1=str(pd.Period(c["trough"], "M")) + "-28",
            fillcolor="#d0d7de",
            opacity=0.5,
            line_width=0,
        )


def ann_lag(c, which):
    d = c[f"{which}_announced"]
    if not d:
        return None
    return (pd.Period(d[:7], "M") - pd.Period(c[which], "M")).n


def section5() -> str:
    cyc = S5["cycles"]
    global LP, LT
    LP = [ann_lag(c, "peak") for c in cyc if c["peak_announced"]]
    LT = [ann_lag(c, "trough") for c in cyc if c["trough_announced"]]
    ser = S5["series"]
    nt_rows = []
    for r in S5["nber_timing"]:
        c = next(x for x in cyc if x["peak"] == r["peak"])
        later = (
            f"更高的一次在 {r['later_high_month']}（{num(r['later_high'])}）"
            if r.get("later_high_month")
            else "没有"
        )
        nt_rows.append(
            [
                f"{r['peak']} → {r['trough']}",
                "Baa − Aaa" if r["spread"] == "baa_aaa" else "BAA10Y",
                f"{r['widest_month']}（{num(r['widest'])}）",
                a(NBER_ANN, c["peak_announced"]),
                f"{int(r['announced_minus_widest']):+d}"
                if r["announced_minus_widest"]
                else "0",
                num(r.get("at_announcement")),
                later,
            ]
        )
    _, t0 = tbl(
        5,
        "衰退里利差最宽的月和 NBER 宣布衰退开始的月",
        [
            "衰退（高点 → 低点）",
            "利差",
            "衰退里最宽的月（值）",
            "NBER 宣布开始",
            "宣布月 − 最宽月（月）",
            "宣布那个月的利差",
            "结束后两年里有没有更宽",
        ],
        nt_rows,
        f"最宽的月在 NBER 定的高点到低点之间找（月均，百分点）。正数表示宣布的时候利差已经过了这次衰退里的最宽处。"
        f"1980 年起才有公告（{a(NBER_ANN, 'NBER 公告列表')}）。前三次用 Baa − Aaa（1970–1992 的国债利差留作别的研究的检验段），后三次用 BAA10Y。"
        "最后一栏看低点之后 24 个月（下一次衰退开始之前）利差有没有超过衰退里的最宽处。",
        "六次里有五次，NBER 宣布衰退开始的那个月，利差已经在衰退里的最宽处或者过了它（+1、+3、+1、0、+2 个月）；"
        "1981–82 年是例外，宣布在 1982-01，利差到 1982-09 才最宽（−8）。"
        "但 1980 和 2001 两次，衰退过后利差又宽到更高（1981-01、2002-10）。",
        kind="直觉：衰退被官方确认的时候，利差通常已经宽到头了。这里只是描述六次，不求平均，也不是一条规则。",
    )
    fig = go.Figure()
    for k in ["baa_aaa", "baa_gs10", "baa10y"]:
        s = ser[k]
        mo = s["months"]
        x = [m + "-15" for m in mo]
        y = s["values"]
        if k == "baa_gs10":
            # 1953-1969 only (1993+ is drawn as BAA10Y)
            keep = [i for i, m in enumerate(mo) if m < "1970-01"]
            x, y = [x[i] for i in keep], [y[i] for i in keep]
        fig.add_trace(
            go.Scatter(
                x=x,
                y=y,
                name=SPREAD_NAMES[k],
                line=dict(color=SPREAD_COLORS[k], width=2 if k != "baa_gs10" else 1.5),
            )
        )
    shade(fig, cyc)
    fig.update_yaxes(title="利差（百分点）")
    fig.update_xaxes(range=["1953-01-01", "2025-10-01"])
    _, f1 = fig_html(
        5,
        "信用利差和 NBER 衰退（灰色）",
        fig,
        "灰色是 NBER 定的衰退月份（高点之后一个月到低点）。蓝线 Baa − Aaa 是两档公司债收益率之差，1919 年起都有；红线 Baa − 10 年国债 1993 年起。"
        "ICE 的高收益利差不画：湖里只有 2023-11 以来，而且它的数值不能放进公开的文件，下面只给一个汇总数。1970–1992 年的国债利差留作别的研究的检验段，不画。",
        "每次衰退前后利差都变宽，但宽多少差别很大：2008 年 Baa − Aaa 到 3.4、BAA10Y 到 6.0，2001 年只到 1.4 和 3.3。"
        "也有很多次变宽没有衰退（1998、2011、2015–16、2022，见 5.4 节）。利差高不等于衰退，衰退一定伴随利差变宽。"
        f"高收益利差（ICE）和它们一起动：{HY['first_month']} 到 {HY['last_month']} 的 {HY['baa10y']['n_months']} 个月变化，"
        f"和 BAA10Y 的相关 {num(HY['baa10y']['corr_monthly_changes'])}，和 Baa − Aaa {num(HY['baa_aaa']['corr_monthly_changes'])}。",
        height=440,
    )

    # aligned on starts and ends

    def aligned(key, title, measure, which):
        d = S5[f"align_{which}_{key}"]
        fig = go.Figure()
        offs = list(range(-36, 37))
        keys = list(d.keys())
        n = len(keys)
        for i, k in enumerate(keys):
            shade_c = 0.25 + 0.75 * (i / max(n - 1, 1))
            col = (
                f"rgba(9,105,218,{shade_c:.2f})"
                if key == "baa_aaa"
                else f"rgba(191,57,137,{shade_c:.2f})"
            )
            fig.add_trace(
                go.Scatter(x=offs, y=d[k], name=k, line=dict(color=col, width=2))
            )
        fig.add_vline(x=0, line_dash="dash", line_color="#57606a")
        fig.update_xaxes(
            title=f"离 NBER {'衰退开始（高点）' if which == 'peak' else '衰退结束（低点）'}的月数"
        )
        fig.update_yaxes(title=f"{measure}（百分点）")
        return fig

    _, f2 = fig_html(
        5,
        "Baa − Aaa 对齐在每次衰退开始（1953 年以来 11 次）",
        aligned("baa_aaa", "", "Baa − Aaa", "peak"),
        "每条线是一次衰退，横轴 0 是 NBER 定的高点月份（衰退从下一个月开始），左边是衰退前 36 个月，右边是之后 36 个月。颜色越深越近。",
        "多数线在 0 之前已经离开低点，但离开的时间从几个月到几年不等（表 5.2）；真正陡的上升大多发生在衰退开始之后。",
        height=420,
    )
    _, f3 = fig_html(
        5,
        "Baa − Aaa 对齐在每次衰退结束",
        aligned("baa_aaa", "", "Baa − Aaa", "trough"),
        "同上，横轴 0 是 NBER 定的低点（衰退最后一个月）。",
        "利差最宽多在衰退结束前后几个月：经济最差的时候利差最宽，之后随复苏收窄。2001 年是例外，利差在衰退结束后又宽了一年（会计丑闻、违约高峰在 2002 年）。",
        height=420,
    )
    _, f4 = fig_html(
        5,
        "BAA10Y 对齐在 1993 年以来三次衰退的开始",
        aligned("baa10y", "", "BAA10Y", "peak"),
        "同图 5.2，换成 Baa − 10 年国债，只有三次。",
        "2007 年那条最清楚：衰退前 10 个月在低点，开始时已宽 1 个百分点，之后又宽了 3.5 个百分点。",
        height=380,
    )

    def rec_rows(key, lead_key):
        lead = {r["peak"]: r for r in S5[lead_key]}
        out = []
        for r in S5[key]:
            c = next(x for x in cyc if x["peak"] == r["peak"])
            la, lb = ann_lag(c, "peak"), ann_lag(c, "trough")
            ld = lead.get(r["peak"], {})
            fw = ld.get("final_widening_months_before_peak")
            out.append(
                [
                    f"{r['peak']} → {r['trough']}",
                    f"{ld['low_month']}（{num(ld['low'])}）"
                    if ld.get("low_month")
                    else "—（上一次低点 1949-10 不在表里）",
                    str(ld.get("low_months_before_peak", "—")),
                    (
                        "0（开始时没在变宽）"
                        if not ld.get("final_widening_start")
                        else str(int(fw))
                    )
                    if ld
                    else "—",
                    num(r.get("at_peak")),
                    f"{r.get('widest_month', '—')}（{num(r.get('widest'))}）",
                    sgn(r.get("widest_vs_trough"), 0)
                    if r.get("widest_vs_trough") is not None
                    else "—",
                    num(r.get("at_trough")),
                    (a(NBER_ANN, c["peak_announced"]) + f"（{la} 个月后）")
                    if c["peak_announced"]
                    else "—（1979 年前没有公告）",
                    (a(NBER_ANN, c["trough_announced"]) + f"（{lb} 个月后）")
                    if c["trough_announced"]
                    else "—",
                ]
            )
        return out

    head = [
        "衰退（高点 → 低点）",
        "上次衰退结束以来的最低月",
        "低点在开始前几个月",
        "最后一段变宽从开始前几个月起",
        "开始时",
        "最宽的月（高点到低点后 6 个月）",
        "最宽月离结束（月）",
        "结束时",
        "NBER 宣布开始",
        "NBER 宣布结束",
    ]
    _, t1 = tbl(
        5,
        "每次衰退的 Baa − Aaa",
        head,
        rec_rows("recession_table_baa_aaa", "recession_lead_baa_aaa"),
        f"月均利差，百分点。“最低月”在上一次衰退结束（NBER 低点）到这次开始之间找，不用固定的回看窗口。"
        "“最后一段变宽”是开始前那一段连续的、利差高于 12 个月前的月份，从第几个月起算。"
        f"“最宽月离结束”为负表示在 NBER 的低点之前。宣布日期来自 {a(NBER_ANN, 'NBER 公告列表')}，转折点来自 {a(NBER_DATES, 'NBER 周期表')}；"
        "括号里是转折点月份到宣布月份之间隔了几个月。",
        "利差的低点在衰退开始前 8 到 70 个月，最后一段变宽从开始前 0 到 14 个月起，两种算法都很散：利差在衰退开始之前没有稳定的领先。"
        "开始时利差往往只比低点高一点（2001 年 0.86，低点 0.55）。最宽的月在结束前 9 个月到结束后 6 个月之间，平均靠近结束。"
        f"NBER 宣布开始要等 {min(LP)} 到 {max(LP)} 个月，宣布结束要等 {min(LT)} 到 {max(LT)} 个月（表 5.1）。",
        kind="为什么不用“开始前 36 个月”：36 个月是我们定的窗口，不是市场的。1981-07 那次，36 个月会跨过 1980 年的衰退；"
        "旧版本 33–35 个月的答案其实是碰到了窗口的边。",
    )
    _, t2 = tbl(
        5,
        "1993 年以来三次衰退的 BAA10Y",
        head,
        rec_rows("recession_table_baa10y", "recession_lead_baa10y"),
        "同表 5.2，换成 Baa − 10 年国债（日度取月均）。2001 年那次的最低月从 1993-01 找起（1991–1992 在检验段里，不读）。",
        "低点在开始前 75、10、24 个月，最后一段变宽从 11、4、0 个月前起。只有三次，而且三次各不相同，不能当规律。",
    )

    # widenings without recession: equal space for the four named episodes

    def ep(key, a0, b0):
        s = pd.Series(
            ser[key]["values"], index=pd.PeriodIndex(ser[key]["months"], freq="M")
        )
        w = s[
            (s.index >= pd.Period(a0, "M")) & (s.index <= pd.Period(b0, "M"))
        ].dropna()
        hi = w.idxmax()
        lo = w[w.index <= hi].idxmin()
        return lo, w[lo], hi, w[hi]

    eps = [
        (
            "1998：俄罗斯违约、LTCM",
            "1997-07",
            "1999-06",
            "俄罗斯 8 月违约、长期资本管理公司 9 月被救，美联储秋天连降三次息。股票很快收复，没有衰退。利差变宽来自全球流动性和对冲基金去杠杆，不是美国企业自己变差。",
        ),
        (
            "2011：欧债危机、美国降级",
            "2011-01",
            "2012-12",
            "8 月标普把美国从 AAA 降级，欧洲银行和主权债危机加深。国债被买，收益率大跌，两条利差都宽了 0.7–0.8，但 BAA10Y 涨得慢，2011-09 只比 12 个月低点高 0.73（表 5.5）。",
        ),
        (
            "2015–16：油价暴跌、能源降级潮",
            "2014-06",
            "2016-06",
            "油价从 2014 年中的 100 多美元跌到 2016 年初不到 30 美元，能源和金属公司大批降级，就是 IDEA-110 的第一次降级潮。工业生产萎缩，但整体经济没有衰退。",
        ),
        (
            "2022：通胀和加息",
            "2021-07",
            "2023-06",
            "CPI 到 9%，美联储一年加息 4 个多百分点。国债收益率和 Baa 收益率一起涨，两条利差都只宽了约 0.5–0.6；"
            "ANGL 和 LQD 大跌主要来自利率（表 3.4、表 3.6）。没有衰退，失业率一直在 3.5% 附近。",
        ),
    ]
    rows = []
    for name, a0, b0, story in eps:
        lo1, v1, hi1, w1 = ep("baa_aaa", a0, b0)
        lo2, v2, hi2, w2 = ep("baa10y", a0, b0)
        rows.append(
            [
                name,
                f"{lo1}（{num(v1)}）→ {hi1}（{num(w1)}），{sgn(w1 - v1)}",
                f"{lo2}（{num(v2)}）→ {hi2}（{num(w2)}），{sgn(w2 - v2)}",
                story,
            ]
        )
    _, t3 = tbl(
        5,
        "没有衰退的四次利差变宽",
        ["事件", "Baa − Aaa：低 → 高", "BAA10Y：低 → 高", "当时发生了什么"],
        rows,
        "每次在一个事先说明的窗口里找最宽的月，再找它之前的最低月。和表 5.2 的衰退比，看大小。",
        "按这四个窗口，两条利差宽的幅度相近：2011 年 Baa − Aaa +0.71、BAA10Y +0.83，2022 年 +0.52 和 +0.59。"
        "BAA10Y 的数本来就比 Baa − Aaa 大，所以两条要放在同一把尺上比（表 5.5）。没有衰退的 1998 和 2015–16，BAA10Y 宽了 +1.15 和 +1.37，"
        "和 2001 年衰退前那一次（+1.29，表 5.5）一样大：只看幅度分不出有没有衰退。",
        kind="窗口：1998 = 1997-07 到 1999-06；2011 = 2011-01 到 2012-12；2015–16 = 2014-06 到 2016-06；2022 = 2021-07 到 2023-06。",
    )
    wq = S5["widenings_q90_since_1993"]
    kind_zh = {
        "in recession": "衰退中",
        "before recession": "衰退前 12 个月内",
        "after recession": "衰退结束后 12 个月内",
        "none": "没有衰退",
    }
    rule_rows = []
    for name, lab in (("baa10y", "BAA10Y"), ("baa_aaa", "Baa − Aaa")):
        for r in wq[name]["episodes"]:
            rule_rows.append(
                [
                    f"{lab}（门槛 {num(wq[name]['threshold'])}）",
                    f"{r['first']}–{r['last']}",
                    f"{r['low_month']} → {r['peak_month']}",
                    sgn(r["rise"]),
                    kind_zh[r["kind"]],
                ]
            )

    def count(name):
        k = [r["kind"] for r in wq[name]["episodes"]]
        return (
            sum(x in ("in recession", "before recession") for x in k),
            k.count("after recession"),
            k.count("none"),
        )

    cb, ca = count("baa10y"), count("baa_aaa")
    _, t4 = tbl(
        5,
        "两条利差用同一把尺找出的变宽（1993 年以来）",
        ["利差（门槛）", "满足的月份", "低 → 高", "升幅（百分点）", "和衰退的关系"],
        rule_rows,
        "每条利差用它自己的尺：利差比过去 12 个月最低点高出多少，取 1993 年以来这个升幅最大的 10% 的月份，相隔 12 个月以上算另一次。"
        "这个 10% 是看过这些事件之后定的，不是事先定的规则，只用来把两条利差放在同一把尺上比。"
        "“衰退前”是 12 个月内有一次衰退开始，“衰退后”是一次衰退结束后 12 个月内开始。",
        f"BAA10Y 找出 {sum(cb)} 次：衰退前或衰退中 {cb[0]} 次，衰退刚结束后 {cb[1]} 次，没有衰退 {cb[2]} 次（1998、2015–16）；"
        f"Baa − Aaa 找出 {sum(ca)} 次：{ca[0]} 次、{ca[1]} 次、{ca[2]} 次（2011–12、2015–16、2022）。"
        f"2011 和 2022 只在 Baa − Aaa 上过门槛，而且都很勉强：BAA10Y 2011-09 涨了 {num(wq['baa10y']['rise_2011_09'])}、"
        f"2022 年最多 {num(wq['baa10y']['rise_2022_max'])}，门槛 {num(wq['baa10y']['threshold'])}；Baa − Aaa 2022 年 "
        f"{num(wq['baa_aaa']['rise_2022_max'])}，门槛 {num(wq['baa_aaa']['threshold'])}。"
        f"Baa − Aaa 还漏掉了 2000–01 年衰退前的那一次。没有衰退的变宽：BAA10Y {sum(cb)} 次里 {cb[2]} 次，Baa − Aaa {sum(ca)} 次里 {ca[2]} 次。"
        "两条是各数一遍，同一次抛售（如 2015–16）两边都算，所以不把两边加起来。",
        kind="旧版本用两个不同的固定门槛（0.75 和 0.40），说“BAA10Y 漏掉 2011 和 2022，Baa − Aaa 抓到了”；"
        "那个差别有一部分来自门槛本身（2011 年 BAA10Y 差 0.02 没过 0.75），这里换成同一把尺。",
    )

    # lead-lag

    def ll_fig(key):
        fig = go.Figure()
        names = {
            "ip_yoy": "工业生产同比",
            "payrolls_yoy": "非农就业同比",
            "unrate_chg12": "失业率 12 个月变化",
        }
        cols = {
            "ip_yoy": "#0969da",
            "payrolls_yoy": "#1a7f37",
            "unrate_chg12": "#bf3989",
        }
        for k, nm in names.items():
            d = S5["lead_lag"][f"{key}__{k}"]
            fig.add_trace(
                go.Scatter(
                    x=[r["lag"] for r in d],
                    y=[r["corr"] for r in d],
                    name=nm,
                    mode="lines+markers",
                    line=dict(color=cols[k], width=2),
                    marker=dict(size=8),
                )
            )
        fig.add_vline(x=0, line_dash="dash", line_color="#57606a")
        fig.add_hline(y=0, line_color="#8c959f")
        fig.update_xaxes(title="k（月）：正数表示利差变化领先经济数据 k 个月")
        fig.update_yaxes(title="相关系数", range=[-0.7, 0.7])
        return fig

    ll = S5["lead_lag"]

    def peak(k):
        d = pd.DataFrame(ll[k]).set_index("lag")["corr"]
        i = int(d.abs().idxmax())
        return i, d[i], d[0]

    lx = S5["lead_lag_ex_2007_2010"]

    def peak_x(k):
        d = pd.DataFrame(lx[k]).set_index("lag")["corr"]
        i = int(d.abs().idxmax())
        return i, d[i], d[0]

    xi1, xc1, xz1 = peak_x("baa_aaa__ip_yoy")
    xi2, xc2, xz2 = peak_x("baa10y__ip_yoy")
    i1, c1, z1 = peak("baa_aaa__ip_yoy")
    i2, c2, z2 = peak("baa10y__ip_yoy")
    i3, c3, _ = peak("baa_aaa__unrate_chg12")
    i4, c4, _ = peak("baa_aaa__payrolls_yoy")
    _, f5 = fig_html(
        5,
        "Baa − Aaa 的 12 个月变化领先经济多少个月（1955–2025）",
        ll_fig("baa_aaa"),
        "每个点是“利差这个月比一年前宽了多少”和“k 个月后经济数据同比”的相关系数，k 从 −24 到 +24。最高点在 k > 0 就是利差领先。"
        "经济数据用现在的修订值，不是当时公布的值（这里只描述两者怎么一起动）。",
        f"和工业生产的负相关在 k = {i1} 最强（{num(c1)}，同月 {num(z1)}），和失业率变化在 k = {i3}（{num(c3)}），和就业在 k = {i4}（{num(c4)}）："
        f"利差变宽之后几个月，生产放缓、失业上升。领先只有几个月，而且相关只有 0.4–0.5。去掉 2007-06 到 2010-12 再算，和工业生产最强的相关在 k = {xi1}（{num(xc1)}，同月 {num(xz1)}）。",
        height=380,
    )
    _, f6 = fig_html(
        5,
        "BAA10Y 的 12 个月变化领先经济多少个月（1994–2025）",
        ll_fig("baa10y"),
        "同图 5.5，换成 Baa − 10 年国债，1994 年起。",
        f"和工业生产的相关在 k = {i2} 最强（{num(c2)}，同月 {num(z2)}），但这主要是 2008 年：去掉 2007-06 到 2010-12，最强的变成 k = {xi2}（{num(xc2)}，同月 {num(xz2)}），"
        "几乎是同时动。这一段只有三次衰退，不能说利差领先经济五个月。",
        height=380,
    )
    lags_p = [ann_lag(c, "peak") for c in cyc if c["peak_announced"]]
    lags_t = [ann_lag(c, "trough") for c in cyc if c["trough_announced"]]
    return f"""
<h2 id="s5">5. 利差和经济周期</h2>
<p>NBER（美国国家经济研究局）的商业周期委员会给美国经济定“高点”和“低点”，高点之后一个月到低点就是衰退。它定得很晚：1980 年以来宣布衰退开始平均要等
{np.mean(lags_p):.0f} 个月（{min(lags_p)} 到 {max(lags_p)}），宣布结束要等 {np.mean(lags_t):.0f} 个月（{min(lags_t)} 到 {max(lags_t)}）。所以下面同时给出转折点和宣布的日期。</p>
{t0}
{f1}
{f2}
{f3}
{f4}
{t1}
{t2}
<h3 id="s5-4">5.4 没有衰退的变宽</h3>
{t3}
{t4}
<h3 id="s5-5">5.5 利差领先经济吗</h3>
{f5}
{f6}"""


# ----------------------------------------------------------------------------------------------- section 6
def section6() -> str:
    names = {
        "cpi_yoy": "CPI 同比",
        "unrate": "失业率",
        "fedfunds": "联邦基金利率",
        "curve_10y2y": "10 年减 2 年",
        "vix": "VIX",
    }

    def row(label, f, cols):
        return [label, str(f["n"]), num(f["r2"])] + [
            f"{sgn(f['coef'][c], 3)}（t {num(f['t'][c], 1)}）<br><span class='kind'>1 个标准差：{sgn(f['one_sd_effect'][c])}</span>"
            if c in f["coef"]
            else "—"
            for c in cols
        ]

    cols = ["cpi_yoy", "unrate", "fedfunds", "curve_10y2y", "vix"]
    f = S6["baa10y_1993"]
    rows = [
        row("水平，1993–2025", f, cols),
        row("12 个月变化，1994–2025", S6["baa10y_1993_changes"], cols),
    ]
    for k, v in S6["baa10y_by_decade"].items():
        rows.append([f"水平，{k}"] + row("", v, cols)[1:])
    _, t1 = tbl(
        6,
        "BAA10Y 对通胀、就业、政策利率、曲线和 VIX 的回归",
        ["样本", "月数", "R²"] + [names[c] for c in cols],
        rows,
        "月均利差 = 常数 + 各变量当月值 × 系数 + 误差，Newey-West 滞后 12 个月。每格是系数（t），下面小字是“这个变量高一个标准差，利差高多少百分点”。"
        "第二行用 12 个月变化代替水平：几个变化很慢的序列放在一起，水平回归的 R² 容易虚高，变化回归更可信。",
        f"1993 年以来能解释利差的主要是 VIX：VIX 高一个标准差（约 {num(f['sd']['vix'], 0)} 点），利差高 {num(f['one_sd_effect']['vix'])} 个百分点（t {num(f['t']['vix'], 1)}），"
        f"变化回归里也一样（{num(S6['baa10y_1993_changes']['one_sd_effect']['vix'])}）。通胀和政策利率的系数是负的：通胀高、利率高的月份利差反而窄"
        "（推断：那多半是经济好的时候，表里没有检验这一点）。分年代看系数并不稳定：失业率在 1990 年代是负的，2010 年代是正的；曲线只在 2010 年以后显著。"
        "一句话：利差主要跟风险情绪走，跟通胀的关系随年代变。",
        kind="直觉：一个标准差的效果让单位不同的变量可以比大小。系数只描述同月一起怎么动，不说明因果。",
    )
    lcols = ["cpi_yoy", "unrate", "fedfunds"]
    rows = [
        row("水平，1955–2025", S6["baa_aaa_1955"], lcols),
        row("12 个月变化", S6["baa_aaa_1955_changes"], lcols),
    ]
    for k, v in S6["baa_aaa_by_decade"].items():
        rows.append([f"水平，{k}"] + row("", v, lcols)[1:])
    _, t2 = tbl(
        6,
        "长历史：Baa − Aaa 对通胀、失业率和政策利率（1955 年起，按十年）",
        ["样本", "月数", "R²"] + [names[c] for c in lcols],
        rows,
        "只用不含国债的三个变量，所以可以读 1970–1992 年（保留窗口只限国债收益率）。VIX 1990 年才有，这里不放。",
        f"七十年里最稳的关系是失业率：失业率高 1 个百分点，Baa − Aaa 平均宽 {num(S6['baa_aaa_1955']['coef']['unrate'])}（t {num(S6['baa_aaa_1955']['t']['unrate'], 1)}），"
        "1975–84 年最强（0.36）。通胀的系数在 1955–84 年是正的（高通胀年代利差宽），1985 年以后变成负的或零。2005 年以后 R² 掉到 0.13–0.14："
        "这三个宏观变量对近二十年的利差已经说明不了多少，剩下的是风险情绪和金融危机。",
    )
    case = S6["case_2022"]
    cs = pd.DataFrame(case).set_index("month")
    sba = series(S5["series"]["baa_aaa"])
    ca23 = span(cs["baa_aaa"], "2023-01", "2023-12")
    months = [r["month"] + "-15" for r in case]
    fig = make_subplots(
        rows=4,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.04,
        subplot_titles=["利差（百分点）", "CPI 同比（%）", "联邦基金利率（%）", "VIX"],
    )
    fig.add_trace(
        go.Scatter(
            x=months,
            y=[r["baa10y"] for r in case],
            name="BAA10Y",
            line=dict(color=SPREAD_COLORS["baa10y"], width=2),
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=months,
            y=[r["baa_aaa"] for r in case],
            name="Baa − Aaa",
            line=dict(color=SPREAD_COLORS["baa_aaa"], width=2),
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=months,
            y=[r["cpi_yoy"] for r in case],
            name="CPI 同比",
            line=dict(color="#57606a", width=2),
            showlegend=False,
        ),
        row=2,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=months,
            y=[r["fedfunds"] for r in case],
            name="联邦基金利率",
            line=dict(color="#57606a", width=2),
            showlegend=False,
        ),
        row=3,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=months,
            y=[r["vix"] for r in case],
            name="VIX",
            line=dict(color="#57606a", width=2),
            showlegend=False,
        ),
        row=4,
        col=1,
    )
    _, f1 = fig_html(
        6,
        "2022 年：通胀和加息时利差怎么走（2021-01 到 2023-12）",
        fig,
        "四个小图共用时间轴，各用各的尺（一个图一把尺）。上图两条都是利差，单位相同。",
        f"通胀从 {num(cs['cpi_yoy'].iloc[0], 1)}%（2021-01）升到 {num(cs['cpi_yoy'].max(), 1)}%（{cs['cpi_yoy'].idxmax()}），"
        f"政策利率从 {num(cs.loc['2022-01', 'fedfunds'], 1)}% 升到 {num(cs['fedfunds'].max(), 1)}%；"
        f"BAA10Y 只从 {num(cs.loc['2022-01', 'baa10y'])}（2022-01）升到 {num(cs['baa10y'].max())}（{cs['baa10y'].idxmax()}），"
        f"2023-12 回到 {num(cs.loc['2023-12', 'baa10y'])}；Baa − Aaa 从 {num(cs.loc['2022-01', 'baa_aaa'])} 升到 {num(cs['baa_aaa'].max())}"
        f"（{cs['baa_aaa'].idxmax()}），2023 年还在 {num(ca23[0], 1)}–{num(ca23[1], 1)}，之后才回落："
        f"2023-12 {num(sba['2023-12'])}、2024-06 {num(sba['2024-06'])}、2024-12 {num(sba['2024-12'])}（图 5.1 的序列）。"
        "这次信用没有出大事，跌的是利率：ANGL 2022 年的回撤（表 3.6）主要是久期。",
        height=620,
    )
    return f"""
<h2 id="s6">6. 通胀和政策</h2>
{t1}
{t2}
<h3 id="s6-3">6.3 2022 年单独看</h3>
{f1}
{lending_standards()}"""


def lag(k: int) -> str:
    """A signed lag with the page's minus sign."""
    return f"{k:+d}".replace("-", "−") if k else "0"


def chg(name, q):
    """The 4-quarter change of a quarterly spread of panel 6d at quarter q."""
    sq = S6["lending_standards"]["spreads"][name]
    s = pd.Series(sq["values"], index=sq["quarters"])
    return float(s[q] - s[str(pd.Period(q, "Q") - 4)])


def lending_standards() -> str:
    """Panel 6d: bank lending standards (DRTSCILM) against both spreads, by quarter, description only."""
    L = S6["lending_standards"]
    qx = [pd.Period(q, "Q").start_time.strftime("%Y-%m-%d") for q in L["quarters"]]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.06)
    fig.add_trace(
        go.Scatter(
            x=qx, y=L["drtscilm"], name="DRTSCILM", line=dict(color="#57606a", width=2)
        ),
        row=1,
        col=1,
    )
    for name, lab in (("baa10y", "BAA10Y"), ("baa_aaa", "Baa − Aaa")):
        sq = L["spreads"][name]
        fig.add_trace(
            go.Scatter(
                x=[
                    pd.Period(q, "Q").start_time.strftime("%Y-%m-%d")
                    for q in sq["quarters"]
                ],
                y=sq["values"],
                name=lab,
                line=dict(color=SPREAD_COLORS[name], width=2),
            ),
            row=2,
            col=1,
        )
    shade(fig, S5["cycles"], x0="1990-01")
    fig.update_yaxes(title="收紧的净比例（%）", row=1, col=1)
    fig.update_yaxes(title="季度平均利差（百分点）", row=2, col=1)
    ex = L["extremes"]
    peaks = dict((q, v) for q, v in ex["peaks_over_40"])
    _, f1 = fig_html(
        6,
        "银行收紧工商贷款标准的净比例和两条利差（1990 年起，按季度）",
        fig,
        "上图是美联储高级信贷员调查（SLOOS）：说收紧大中型企业工商贷款标准的银行占比，减说放松的占比；FRED 把一次调查记在它那个季度的第一天，"
        "问的是过去三个月。下图是同一季度三个月的利差平均。两个小图各用各的尺，灰色是 NBER 衰退。",
        f"每次衰退前后银行都大幅收紧：1990 年 {num(peaks['1990Q2'], 1)}、2001 年 {num(peaks['2001Q1'], 1)}、2008 年最高 {num(ex['max'][1], 1)}"
        f"（{ex['max'][0]}）、2020 年 {num(peaks['2020Q3'], 1)}，利差也在同一段变宽。2023 年是例外：硅谷银行之后银行收紧到 "
        f"{num(peaks['2023Q3'], 1)}（2023Q3），没有衰退，BAA10Y 反而比一年前窄了 {num(-chg('baa10y', '2023Q3'))}。"
        f"最松是 {ex['min'][0]} 的 {num(ex['min'][1], 1)}。",
        height=520,
    )
    rows = []
    for name, lab, start in (
        ("baa_aaa", "Baa − Aaa", "1990Q2"),
        ("baa10y", "BAA10Y", "1993Q1"),
    ):
        for form, fz in (("level", "利差水平"), ("chg4", "利差 12 个月变化")):
            a, b = L["summary"][f"{name}_{form}"], L["summary"][f"{name}_{form}_ex"]
            rows.append(
                [
                    f"{lab}（{start} 起）",
                    fz,
                    f"{num(a['corr_0'])}（{a['n_0']} 季）",
                    f"k = {lag(a['best_lag'])}：{num(a['corr_best'])}",
                    f"{num(b['corr_0'])}（{b['n_0']} 季）",
                    f"k = {lag(b['best_lag'])}：{num(b['corr_best'])}",
                ]
            )
    s_b, s_a = L["summary"]["baa10y_chg4"], L["summary"]["baa_aaa_chg4"]
    s_bx, s_ax = L["summary"]["baa10y_chg4_ex"], L["summary"]["baa_aaa_chg4_ex"]
    s_bl, s_blx = L["summary"]["baa10y_level"], L["summary"]["baa10y_level_ex"]
    _, t1 = tbl(
        6,
        "贷款标准和利差的先后：相关系数（1990 年起，按季度）",
        [
            "利差",
            "和什么比",
            "同一季度（全部）",
            "最强的 k（全部）",
            "同一季度（去掉 2007Q2–2010Q4）",
            "最强的 k（去掉）",
        ],
        rows,
        "每格是 DRTSCILM 第 t 季和利差第 t + k 季的相关系数，k 在 −8 到 +8 个季度里找绝对值最大的。k 为正是贷款标准先动，k 为负是利差先动。"
        "“去掉”两栏把 2007-06 到 2010-12 所在的季度（2007Q2–2010Q4）从两边都拿掉，看 2008 年那一次有多重。",
        f"银行收紧和利差变宽是同时的，贷款标准不领先：和利差 12 个月变化的相关在 k = {lag(s_b['best_lag'])} 最强（BAA10Y {num(s_b['corr_best'])}、"
        f"Baa − Aaa {num(s_a['corr_best'])}），而调查问的本来就是过去三个月，所以 k = −1 大体就是同一段时间。去掉 2008 年那一段，相关还在"
        f"（{num(s_bx['corr_best'])}、{num(s_ax['corr_best'])}）；和利差水平的相关掉得更多（BAA10Y 同一季度 {num(s_bl['corr_0'])} → {num(s_blx['corr_0'])}）。",
        kind="描述性 · 2026-12-22 运行 · 季度数据到 2025Q3 · 没有读任何可交易资产之后的收益。"
        "符号说明：t 是季度；k 是相隔的季度数；利差第 t + k 季是那一季三个月的平均（或它比四个季度前的变化）。",
    )
    return f"""
<h3 id="s6-4">6.4 银行贷款标准（6d）</h3>
{f1}
{t1}"""


# ----------------------------------------------------------------------------------------------- section 7 (carried over)
def section7(old_page: str) -> str:
    if CARD_START in old_page:
        return old_page[
            old_page.index(CARD_START) : old_page.index(CARD_END) + len(CARD_END)
        ]
    body = old_page[old_page.index("<h2>1. 结论（研究员）</h2>") : old_page.rindex("</body>")]
    kind = re.search(
        r'<p class="kind">研究员会话 rf-team-g162-credit-hedge，任务 G225[^<]*</p>', old_page
    )
    body = re.sub(
        r"<h2>(\d+)\. ([^<]*)</h2>",
        lambda m: f'<h3 id="s7-{m.group(1)}">7.{m.group(1)} {m.group(2)}</h3>',
        body,
    )
    body = re.sub(r"(图|表) ?(\d+)", lambda m: f"{m.group(1)} 7.{m.group(2)}", body)
    body = body.replace("见第 1 节", "见 7.1 节")
    return (
        f'{CARD_START}\n<h2 id="s7">7. 和这张卡有关的检查</h2>\n'
        '<p class="kind">下面是 IDEA-110 自己的检查，原样搬自之前的页面（fallen_angels.html，2026-12-22 版）：数字一个没改，'
        "只把节号和图表编号改成 7.x。这一节里有计数的看数（7.5），其余各节没有。</p>\n"
        f"{kind.group(0) if kind else ''}\n{body}\n{CARD_END}"
    )


# ----------------------------------------------------------------------------------------------- section 8 and top
def section8() -> str:
    ku = S3["kurt_daily_common"]
    lm = S3["tails_monthly_long_vs_spy_10vol"]
    ddv = S3["drawdowns_daily_vs_month_end"]
    F = S4["fits"]["ANGL"]
    nt = S5["nber_timing"]
    pos = sum(1 for r in nt if r["announced_minus_widest"] >= 0)
    lx = pd.DataFrame(S5["lead_lag_ex_2007_2010"]["baa10y__ip_yoy"]).set_index("lag")[
        "corr"
    ]
    la = pd.DataFrame(S5["lead_lag"]["baa10y__ip_yoy"]).set_index("lag")["corr"]
    lows = [r["low_months_before_peak"] for r in S5["recession_lead_baa_aaa"]]
    findings = [
        (
            f"高收益债的“肥尾”几乎全来自 2020-02-20 到 04-30 的 50 个交易日：去掉它们，ANGL 日超额峰度从 {num(ku['ANGL']['all'], 0)} 降到 "
            f"{num(ku['ANGL']['ex_covid'], 1)}（SPY {num(ku['SPY']['ex_covid'], 1)}），同样 10% 波动下月度 5% 预期亏损 ANGL "
            f"{pct(lm['ANGL']['all']['es5'], 1)}、SPY 同月 {pct(lm['ANGL']['all']['es5_spy'], 1)}。",
            "表 3.2",
            "流动性（资金流）、波动",
            "压力中",
        ),
        (
            f"看日线和看月线，“哪次更糟”答案相反：ANGL 2020 年每天算跌 {pct(ddv['ANGL_2020']['daily_depth'])}、月末算 "
            f"{pct(ddv['ANGL_2020']['month_end_depth'])}，2022 年是 {pct(ddv['ANGL_2022']['daily_depth'])} 和 {pct(ddv['ANGL_2022']['month_end_depth'])}；"
            f"2020 年 3 月底前已收回 {pct(ddv['ANGL_2020']['recovered_by_2020_03_31'], 0)}。",
            "表 3.7",
            "2020 年是流动性，2022 年是利率",
            "压力中和刚过后",
        ),
        (
            f"压力月份 ANGL 更像股票、国债的保护消失：SPY 贝塔 {num(F['stress']['coef']['SPY'])}（平静月份 {num(F['calm']['coef']['SPY'])}），"
            f"IEF 贝塔 {num(F['stress']['coef']['IEF'])}（平静月份 {num(F['calm']['coef']['IEF'])}）。",
            "表 4.1",
            "波动、商业周期",
            "压力中",
        ),
        (
            f"1980 年以来六次衰退里有 {pos} 次，NBER 宣布衰退开始的那个月，利差已经在这次衰退的最宽处或者过了它（+1、−8、+3、+1、0、+2 个月）。",
            "表 5.1",
            "商业周期",
            "压力中到压力后",
        ),
        (
            f"利差在衰退开始前没有稳定的领先：Baa − Aaa 的低点离衰退开始 {min(lows)} 到 {max(lows)} 个月；BAA10Y 变化和工业生产的相关在 k = +5 最强"
            f"（{num(la[5])}），去掉 2007-06 到 2010-12 后最强在 k = {int(lx.abs().idxmax())}（{num(lx[int(lx.abs().idxmax())])}）。",
            "表 5.2、图 5.6",
            "商业周期",
            "压力前",
        ),
    ]
    rows = "".join(
        f"<tr><td>{i + 1}</td><td>{t}</td><td>{w}</td><td>{d}</td><td>{h}</td></tr>"
        for i, (t, w, d, h) in enumerate(findings)
    )
    return f"""
<h2 id="s8">8. 学到了什么</h2>
<p>每条发现一句话、带一个数，注明在页面哪里、背后是什么驱动、出现在压力之前、之中还是之后。这些发现之后会收进发现库，和别的卡的发现放在一起读。</p>
<table><thead><tr><th></th><th>发现</th><th>在哪</th><th>驱动</th><th>相对压力</th></tr></thead><tbody>{rows}</tbody></table>
<p><b>在这里产生的假说（都未检验，没有花任何看数）。</b></p>
<ol>
<li><b>未检验：</b>2020 年 3 月信用基金的急跌急涨（表 3.7）有一部分是基金价格相对它持有的债券（净值）先折价、再收回，而不是债券本身的价值变化。
这一页看不到净值；要检验，需要基金每天的净值（不在湖里）、一张新卡和事先写好的计划。</li>
<li><b>未检验：</b>信用基金的股票贝塔在压力月份升高、利率贝塔消失，所以“信用 + 国债”组合的分散效果正好在最需要的时候变小。可以用基础底仓（base book）的历史回撤去查。</li>
<li><b>未检验：</b>堕落天使基金比 HYG 多出来的回撤主要来自久期，按久期对冲（卖 IEF）之后两者的尾部会接近。这和第 7.8 节“加回 IEF 之后超出对照约为零”一致，但还没有作为一次检验做过。</li>
</ol>"""


def widening_counts():
    """(in or before a recession, after one, none) for each spread of table 5.5."""
    out = []
    for name in ("baa10y", "baa_aaa"):
        k = [r["kind"] for r in S5["widenings_q90_since_1993"][name]["episodes"]]
        out.append(
            (
                sum(x in ("in recession", "before recession") for x in k),
                k.count("after recession"),
                k.count("none"),
            )
        )
    return out


def head_box() -> str:
    cb, ca = widening_counts()
    F = S4["fits"]["ANGL"]
    ku = S3["kurt_daily_common"]
    lm = S3["tails_monthly_long_vs_spy_10vol"]
    return f"""
<div class="box">
<p><b>持有高收益债，拿的是利差：一部分用来赔违约，剩下的是为“坏时候和股票一起亏”收的钱。</b></p>
<p><b>它的尾巴是少数几周没人接手：2020 年 3 月那 50 天去掉之后，同样波动下它的尾部和股票差不多。</b></p>
<p><b>等衰退被官方确认的时候，利差通常已经宽到头了。</b></p>
<ul>
<li><b>尾巴：</b>去掉 2020-02-20 到 04-30，ANGL 日超额峰度从 {num(ku['ANGL']['all'], 0)} 降到 {num(ku['ANGL']['ex_covid'], 1)}；
同样每年 10% 的波动，月度 5% 预期亏损 HYG {pct(lm['HYG']['all']['es5'], 1)} 对 SPY {pct(lm['HYG']['all']['es5_spy'], 1)}、ANGL {pct(lm['ANGL']['all']['es5'], 1)} 对 {pct(lm['ANGL']['all']['es5_spy'], 1)}（表 3.2）。
2020 年按每天算比 2022 年深，按月末算正好相反（表 3.7）。</li>
<li><b>大半是股票风险：</b>ANGL 月收益 {num(F['all']['r2'] * 100, 0)}% 的波动能用 SPY 和 IEF 解释，几乎全来自 SPY；压力月份股票贝塔 {num(F['stress']['coef']['SPY'])}，平静月份 {num(F['calm']['coef']['SPY'])}，国债的保护在压力月份消失（表 4.1）。</li>
<li><b>利差和周期：</b>1980 年以来六次衰退里五次，NBER 宣布衰退开始时利差已经在最宽处或过了它（表 5.1）；但利差在衰退开始前没有稳定的领先，
低点离开始 8 到 70 个月，和工业生产的领先去掉 2008 年后只剩 1 个月（表 5.2、图 5.6）。
用同一把尺，1993 年以来 BAA10Y 有 {sum(cb)} 次明显变宽，其中 {cb[2]} 次后来没有衰退；Baa − Aaa 有 {sum(ca)} 次，其中 {ca[2]} 次没有衰退
（表 5.5）。两条各数一遍，同一次抛售（如 2015–16）两边都算，所以不加总。</li>
<li><b>和通胀的关系不稳：</b>1993 年以来利差主要跟 VIX 走，通胀系数为负；2022 年通胀到 9%，两条利差都只宽了约 0.5（表 6.1、图 6.1）。</li>
<li><b>卡片本身：</b>IDEA-110 已由主管关闭，它自己的检查原样放在第 7 节。</li>
</ul>
<p class="kind">这一页是数据探索，不是回测报告：第 1–6 节和第 8 节只描述数据和同期关系，没有用“已知的状态”去看“之后的收益”，所以没有花任何计数的看数。
读到 2025-09-30。高收益利差湖里只有 2023-11 以来，长历史一律用穆迪 Baa 利差，它比高收益高一档，不能代表高收益本身。
新入湖的六个 FRED 序列已由所有者在 2026-12-23 签收（检查全部通过；都是今天的修订后数值，只用来描述）。</p>
</div>"""


def main():
    old = OUT.read_text() if OUT.exists() else LEGACY.read_text()
    lead = re.search(r"<section id=\"lead-note\"[\s\S]*?</section>", old)
    lead_html = lead.group(0) if lead else ""
    s1, s2, s3, s4, s5, s6 = (
        section1(),
        section2(),
        section3(),
        section4(),
        section5(),
        section6(),
    )
    s7 = section7(old)
    s8 = section8()
    toc = (
        "<div class='toc'><b>目录</b><ol>"
        "<li><a href='#s1'>产品</a>：表 1.1–1.2</li><li><a href='#s2'>数据</a>：表 2.1–2.2</li>"
        "<li><a href='#s3'>分布</a>：图 3.1–3.2，表 3.1–3.7</li><li><a href='#s4'>和股票、利率的关系</a>：图 4.1–4.2，表 4.1–4.2</li>"
        "<li><a href='#s5'>利差和经济周期</a>：图 5.1–5.6，表 5.1–5.5</li><li><a href='#s6'>通胀和政策</a>：图 6.1–6.2，表 6.1–6.3</li>"
        "<li><a href='#s7'>和这张卡有关的检查</a>（原 IDEA-110 页面）</li><li><a href='#s8'>学到了什么</a></li><li><a href='#s9'>来源和做法</a></li></ol></div>"
    )
    how = f"""
<h2 id="s9">9. 来源和做法</h2>
<table><thead><tr><th>什么</th><th>从哪来</th><th>什么时候算的</th></tr></thead><tbody>
<tr><td>ETF 日收益（ANGL、FALN、HYG、LQD、IEF、SPY）</td><td>数据湖 yfinance，所有者 2026-12-22 签收（WARN）</td><td>2026-12-22，<code>exploration.py</code></td></tr>
<tr><td>Baa、Aaa、10 年国债、联邦基金利率、NBER 衰退月份</td><td>FRED，2026-12-22 新入湖（G245），第二次核验通过（滞后按 ALFRED 和美联储发布日实测）；所有者 2026-12-23 签收。{MOODYS}</td><td>2026-12-22</td></tr>
<tr><td>BAA10Y、CPI、失业率、工业生产、就业、VIX、10 年减 2 年</td><td>FRED，数据湖已签收的版本</td><td>2026-12-22</td></tr>
<tr><td>NBER 转折点和宣布日期</td><td>{a(NBER_DATES, 'NBER 周期表')}（2023-03-14 更新）、{a(NBER_ANN, 'NBER 公告列表')}；存在 <code>knowledge/shared/eda/nber_cycles.yaml</code></td><td>2026-12-22 抄录</td></tr>
<tr><td>产品事实</td><td>各发行人网站、ICE 和彭博的指数规则、SEC 上的招募说明书（链接见第 1 节）</td><td>2026-12-22 读取</td></tr>
<tr><td>第 7 节</td><td>之前的 IDEA-110 页面，原样搬入</td><td>2026-12-22（G225、G240）</td></tr>
</tbody></table>
<ol>
<li><b>没有看数：</b>第 1–6 节只描述分布、同期关系和宏观序列与利差之间的先后关系，没有一处用某个状态去看可交易资产之后的收益。计划
（<code>exploration_plan.md</code>）在算任何一个面板之前提交；后来加的面板列在计划第 9 节。</li>
<li><b>日期：</b>宏观序列和利差按它们描述的月份对齐（参照期），不是按公布那天：这里问的是“在日历上它们怎么一起动、在 NBER 转折点前后在哪里”，
什么时候能知道转折点由宣布日期单独给出。经济数据用现在的修订值。</li>
<li><b>数据截止：</b>2025-09-30。日度统计都从 2018-01 起（ANGL 2015 年前、FALN 2018 年前只能用月度），月度比较用 2016-07 起六只基金都有的月份。</li>
<li><b>标准误：</b>回归和均值都用 Newey-West 标准误，月度滞后 3（基金）或 12（宏观），日度 5，周度 4。</li>
<li><b>可以重用的部分：</b>分布、尾部、回撤、滚动贝塔、先后相关、衰退对齐和变宽表都在 <code>knowledge/shared/eda/explore.py</code>，有单元测试，下一张卡可以直接用。</li>
</ol>"""
    head = ex_page.page_head("IDEA-110 / IDEA-111 美国高收益信用和堕落天使债：数据探索", plotly_script())
    html = f"""{head}
<h1>美国高收益信用和堕落天使债：数据探索（IDEA-110、IDEA-111）</h1>
{lead_html}
<p class="kind">探索分析报告 · 研究员会话 rf-team-g162-credit-hedge，任务 G245，2026-12-22。面板清单在算数之前提交（exploration_plan.md）。数据读到 2025-09-30。</p>
{head_box()}
{toc}
{s1}
{s2}
{s3}
{s4}
{s5}
{s6}
{s7}
{s8}
{how}
</body></html>"""
    OUT.write_text(html + "\n")
    print("wrote", OUT, f"{len(html) / 1e6:.1f} MB")
    # every number of the reading lines against its key (check_numbers.py, claims.py); a mismatch fails the build
    from check_numbers import check

    if check():
        raise SystemExit(1)


if __name__ == "__main__":
    main()
