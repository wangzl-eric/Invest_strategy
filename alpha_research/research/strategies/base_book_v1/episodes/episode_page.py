# 2026-12-13: created by researcher ml-lit-basis (lead goal G114, theme base-book). Reads saved stages; no new backtest.
"""The interactive page of the episode review, in Chinese for the owner: episodes.html.

    PYTHONPATH=. python alpha_research/research/strategies/base_book_v1/episodes/episode_page.py \
        --runs-dir <data/backtest_runs of the main checkout>

Run episode_review.py first: the numbers are its episodes.json and the re-read's reread.json. The event charts
are the team's event-study module (goal G116, PR #281; built with its commit 924f49ab, so this script runs on main
once that is merged), relabelled in Chinese, with one colour per holding on every chart. One file, no network: hover, zoom, hide a line, switch the scale, pick a stretch.
"""

from __future__ import annotations

import argparse
import base64
import gzip
import html
import importlib.util
import json
import re
from dataclasses import replace
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pandas as pd
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs

from alpha_research.backtests.reporting import event_study
from alpha_research.backtests.reporting.event_study import Mark, Phase, render

HERE = Path(__file__).resolve().parent
DRAWN = "2026-12-13"
INK, MUTED = "#1f2937", "#6b7280"
STREAM = {
    "book": ("底仓", "#000000"),
    "sixty_forty": ("60/40", "#D55E00"),
    "spy": ("SPY 买入持有", "#0072B2"),
}
SLEEVE = {  # the manifest's name, the review's name, the page's name and colour
    "equity": ("stocks", "股票", "#00b894"),
    "rates": ("Treasuries", "国债", "#ee7fac"),
    "inflation": ("TIPS", "TIPS", "#257de0"),
    "credit": ("credit and EM debt", "信用债和新兴债", "#f47230"),
    "commodity": ("commodities", "商品", "#f2a600"),
}
KIND = {
    "dash for cash": ("抢现金", "#257de0"),
    "rate shock": ("利率冲击", "#f47230"),
    "stock shock": ("股市冲击", "#00b894"),
    "crowded trade unwinds": ("拥挤交易散场", "#6a4ce2"),
}
TICKER = {  # one colour per holding on every event chart; every line is also named at its end
    **{"SPY": "#0072B2", "IWM": "#c08a5a", "EFA": "#a8443a", "EEM": "#7b3fa0"},
    **{"EWJ": "#6f8f2f", "SHY": "#7aa6c2", "IEF": "#5b5bd6", "TLT": "#1b9e9e"},
    **{"TIP": "#009E73", "LQD": "#E69F00", "HYG": "#8c6d31", "EMB": "#CC79A7"},
    **{"GLD": "#56B4E9", "SLV": "#7f8c8d", "USO": "#4d6a6d", "CPER": "#b5651d"},
    **{"DBA": "#88b04b", "GSG": "#2f4858"},
}
PHASES = {
    "the fall": "下跌段",
    "before the rebalance": "调仓之前",
    "after it": "调仓之后",
    "1 flight to quality:\nstocks fall, bonds rise": "避险：股票跌，债券涨",
    "2 dash for cash:\neverything is sold": "抢现金：什么都卖",
    "3 the Fed steps in:\nprices come back": "美联储出手：价格回升",
}
NAMES = {
    "2020-03": "2020 年 3 月：抢现金",
    "2006-05": "2006 年 5 到 6 月：黄金和新兴市场平仓潮",
    "2018-02": "2018 年 2 月：波动率突然炸开",
    "2013-05": "2013 年 5 到 6 月：美联储说要少买债",
    "2010-11": "2010 年 11 月：第二轮买债之后债券下跌",
    "2019-09": "2019 年 9 月：债券涨势掉头",
    "2024-10": "2024 年 10 到 11 月：第一次降息后收益率上升",
    "2008-09": "2008 年 9 到 10 月：雷曼倒闭",
    "2018-10": "2018 年 10 月：股票、信用债、原油一起跌",
    "2022-01": "2022 年 1 月：加息的担心刚开始",
    "2015-08": "2015 年 8 月：人民币贬值",
}
# English of the event-study module -> Chinese. An unknown title or name stops the build.
TITLES = (
    (r"The book \(net of costs\).*", "底仓（扣成本）、SPY 买入持有、60/40"),
    (r"(Equity|Rates|Inflation|Credit|Commodity): price.*", "{sleeve}：各只的价格（分红再投）"),
    (r"What the book held.*", "每一天拿着什么：各类资产占底仓的百分比"),
    (r"Running profit by holding.*", "亏在哪只上：从第一天收盘起累计，各条线加起来等于底仓"),
    (r"Implied volatility.*", "股市波动率：VIX（1 个月）和 VIX3M（3 个月）"),
    (r"Credit spread.*", "信用利差：穆迪 Baa 公司债收益率减 10 年期国债"),
    (r"10-year yields.*", "10 年期收益率：名义、实际、通胀补偿"),
    (r"Broad dollar index.*", "美元指数（越高美元越强）"),
    (r"WEEKLY by nature: new jobless claims.*", "初请失业金人数（每周一个数，不连线）"),
    (r"Federal debt and the TGA's closing balance.*", "联邦债务和财政部账户余额（每日）：数据湖里没有"),
    (r"WEEKLY: Treasury General Account.*", "财政部在美联储的账户（周均值，不连线）"),
    (r"WEEKLY: reserve balances.*", "银行在美联储的准备金（周均值，不连线）"),
    (r"Overnight reverse repo.*", "隔夜逆回购：一夜存在美联储的钱（每日）"),
    (r"WEEKLY: Fed total assets.*", "美联储总资产（每周三，不连线）"),
)
UNITS = {
    "weight, % of the book, linear scale": "占底仓的百分比，普通刻度",
    "index points": "点数，普通刻度",
    "percentage points": "百分点，普通刻度",
    "percent": "%，普通刻度",
    "index": "指数，普通刻度",
    "millions of claims": "百万人，普通刻度",
    "USD billion": "十亿美元，普通刻度",
    "USD trillion": "万亿美元，普通刻度",
    "": "",
}
LINES = {
    "the book": ("底仓", STREAM["book"][1]),
    "SPY buy and hold": STREAM["spy"],
    "60/40": STREAM["sixty_forty"],
    "Cash": ("现金", "#6b7280"),
    "interest minus costs": ("利息减成本", "#555555"),
    "VIX": ("VIX", None),
    "VIX3M": ("VIX3M", None),
    "Baa spread": ("Baa 利差", None),
    "nominal": ("名义", None),
    "breakeven": ("通胀补偿", None),
    "real (TIPS)": ("实际（TIPS）", None),
    "dollar": ("美元指数", None),
    "jobless claims": ("初请失业金", None),
    "TGA, week average": ("财政部账户", None),
    "reserves, week average": ("准备金", None),
    "ON RRP": ("隔夜逆回购", None),
    "Fed assets": ("美联储总资产", None),
}
GAP = "数据湖里没有这两个每日序列：联邦债务总额、财政部账户每天的收盘余额。两者在 fiscaldata.treasury.gov " "免费，入湖并签收之后才能画。"
GROUPS = (
    ("prices", "价格", True),
    ("positions", "持仓", True),
    ("loss", "亏损拆到每只", True),
    ("macro", "市场当时是什么样：波动率、利差、利率、美元", False),
    ("liquidity", "钱紧不紧：准备金、财政部账户、美联储资产", False),
)


def module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    out = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(out)
    return out


# ---------------------------------------------------------------------------
# text
# ---------------------------------------------------------------------------


def pc(x: float, digits: int = 1, sign: bool = False) -> str:
    """0.0123 -> 1.2%, with a true minus sign and no minus zero."""
    value = round(100 * x, digits) + 0.0
    return f"{value:{'+' if sign else ''}.{digits}f}%".replace("-", "−")


def num(x: float, digits: int = 2) -> str:
    return f"{round(x, digits) + 0.0:,.{digits}f}".replace("-", "−")


def date_zh(iso: str, year: bool = False) -> str:
    d = pd.Timestamp(iso)
    return (f"{d.year} 年 " if year else "") + f"{d.month} 月 {d.day} 日"


def esc(text: str) -> str:
    return html.escape(text, quote=False)


def whole_dates(x: Any) -> str:
    """A date in a cell never breaks over two lines (text only, not inside a tag)."""
    return re.sub(
        r"\d{4}-\d\d(?:-\d\d)?(?![^<]*>)", r'<span class="nb">\g<0></span>', str(x)
    )


def table(
    head: List[str], rows: List[List[str]], marks: Tuple[int, ...] = (), kind: str = ""
) -> str:
    """Text and dates to the left, numbers to the right."""

    def cell(x: str) -> str:
        date = re.match(r"^\d{4}-\d\d", x)
        right = not date and re.fullmatch(r"[−+\d.,%→/ ]+|—", x)
        if right:  # on a phone a line breaks after a slash or an arrow, not before it
            return f'<td class=n>{re.sub(r" (?=[/→] )", "&nbsp;", x)}</td>'
        return f"<td{' class=d' if date else ''}>{whole_dates(x)}</td>"

    body = "".join(
        f"<tr{' class=sum' if i in marks else ''}>{''.join(cell(x) for x in row)}</tr>"
        for i, row in enumerate(rows)
    )
    return f'<div class="scroll"><table{f" class={kind}" if kind else ""}><tr>{"".join(f"<th>{h}</th>" for h in head)}</tr>{body}</table></div>'


def readings(o: Dict[str, Any]) -> Dict[str, List[Tuple[str, str]]]:
    """Who sold and why, what the book held, whether it could have known; every number from episodes.json."""
    e = {row["id"]: row for row in o["episodes"]}
    stocks = ("SPY", "IWM", "EFA", "EEM", "EWJ")
    debt = ("LQD", "HYG", "EMB")

    def r(i: str, t: str) -> str:  # the size of a move; the text says up or down
        return pc(abs(e[i]["asset_returns"][t]))

    def m(i: str, k: str, at: int, digits: int = 2) -> str:
        return num(e[i]["market"][k][at], digits)

    def w(i: str, *names: str, after: bool = False) -> str:
        held = e[i]["weights_after" if after else "weights_before"]
        return pc(sum(held.get(n, 0.0) for n in names))

    def vol(i: str, t: str) -> str:
        v = e[i]["volatility"][t]
        return f"{pc(v['seen_at_rebalance'])} 变成 {pc(v['in_the_window'])}"

    def curve(i: str) -> Dict[str, Any]:
        return e[i]["market"]["vix_over_vix3m"]

    weak, slow = o["long"]["2013-05 to 2016-03"], o["long"]["2018 fourth quarter"]
    y22 = o["long"]["2022, January to October"]
    sold, held, knew, then = "谁在卖，为什么", "底仓拿着什么", "事前看得到吗", "之后"
    return {
        "2020-03": [
            (
                sold,
                "缺钱的基金和公司在卖一切卖得掉的东西，先卖的是好债：投资级信用债、TIPS、新兴市场债，然后轮到国债和黄金"
                f"（Haddad 等 2021；Vissing-Jorgensen 2021）。10 年期实际利率从 {m('2020-03', 'real_ten_year', 0)}% 升到 "
                f"{m('2020-03', 'real_ten_year', 1)}%，通胀补偿却从 {m('2020-03', 'breakeven', 0)}% 掉到 "
                f"{m('2020-03', 'breakeven', 1)}%。两个方向凑在一起，说明是抛售换现金，不是大家改了对通胀的看法。",
            ),
            (
                held,
                f"股票只剩 {w('2020-03', *stocks)}，趋势闸门已经减过。但 TIPS、信用债和新兴债合计 "
                f"{w('2020-03', 'TIP', *debt)}，仓位是按它们之前有多平静定的。年化波动率：TIP 从 {vol('2020-03', 'TIP')}，"
                f"LQD 从 {vol('2020-03', 'LQD')}，EMB 从 {vol('2020-03', 'EMB')}。",
            ),
            (
                knew,
                "这条规则看不到：债券的趋势还向上，而且它一个月才看一次。市场上有信号：VIX 从 "
                f"{date_zh(curve('2020-03')['first_inverted'])}起高过 VIX3M，3 月 2 日那次调仓所用的收盘价上，比值已经是 "
                f"{num(curve('2020-03')['at_last_rebalance'])}。",
            ),
            (
                then,
                f"4 月 1 日调仓把信用债和新兴债从 {w('2020-03', *debt)} 砍到 {w('2020-03', *debt, after=True)}，TIPS 从 "
                f"{w('2020-03', 'TIP')} 砍到 {w('2020-03', 'TIP', after=True)}，这时离低点已经两周。净值到 "
                f"{date_zh(e['2020-03']['recovered_on'])}才回到 3 月 6 日的水平。",
            ),
        ],
        "2008-09": [
            (
                sold,
                f"和 2020 年同一种卖法，发生在 9 月 15 日雷曼倒闭之后。TIP 跌 {r('2008-09', 'TIP')}，LQD 跌 "
                f"{r('2008-09', 'LQD')}，HYG 跌 {r('2008-09', 'HYG')}，EMB 跌 {r('2008-09', 'EMB')}；实际利率从 "
                f"{m('2008-09', 'real_ten_year', 0)}% 升到 {m('2008-09', 'real_ten_year', 1)}%，通胀补偿从 "
                f"{m('2008-09', 'breakeven', 0)}% 掉到 {m('2008-09', 'breakeven', 1)}%。Campbell、Shiller 和 Viceira（2009）"
                "把 TIPS 的一部分跌幅归到雷曼倒闭后的大额平仓上。",
            ),
            (
                held,
                f"危机已经走了一年，闸门早把股票减到 {w('2008-09', *stocks)}、LQD 和 HYG 减到 {w('2008-09', 'LQD', 'HYG')}，现金 "
                f"{w('2008-09', 'cash')}。剩下的是同一个坑的小号：TIPS {w('2008-09', 'TIP')}，EMB {w('2008-09', 'EMB')}。",
            ),
            (
                knew,
                f"9 月 2 日定仓时 VIX 还低于 VIX3M（比值 {num(curve('2008-09')['at_last_rebalance'])}），从 "
                f"{date_zh(curve('2008-09')['first_inverted'])}起高过它，比开始跌早四个交易日。",
            ),
            (
                then,
                f"10 月 1 日调仓把 TIPS 和 EMB 清零，现金升到 {w('2008-09', 'cash', after=True)}，10 月几乎没再亏。",
            ),
        ],
        "2006-05": [
            (
                sold,
                "借钱买商品和新兴市场的人在平仓，各国央行当时还在加息。黄金跌 "
                f"{r('2006-05', 'GLD')}，SPY 跌 {r('2006-05', 'SPY')}；国债反而涨（TLT 涨 {r('2006-05', 'TLT')}），Baa 利差几乎没动"
                f"（{m('2006-05', 'baa_spread', 0)} 到 {m('2006-05', 'baa_spread', 1)} 个百分点）。散掉的是一笔拥挤交易，信用和融资没出问题。",
            ),
            (
                held,
                f"2006 年能买的商品 ETF 只有黄金，商品那一份风险全压在它身上，仓位 {w('2006-05', 'GLD')}。一共亏 "
                f"{num(-100 * e['2006-05']['book'])} 个百分点，它占 {num(-100 * e['2006-05']['contribution']['GLD'])} 个。",
            ),
            (
                knew,
                f"看不到。黄金趋势很强，VIX 只有 {m('2006-05', 'vix', 0, 1)}。VIX3M 的数据从 2007 年 12 月才有。",
            ),
        ],
        "2010-11": [
            (
                sold,
                "11 月 3 日美联储宣布第二轮买债，收益率不降反升：10 年期从 "
                f"{m('2010-11', 'ten_year', 0)}% 到 {m('2010-11', 'ten_year', 1)}%，实际利率从 "
                f"{m('2010-11', 'real_ten_year', 0)}% 到 {m('2010-11', 'real_ten_year', 1)}%。16 只持仓全部下跌。",
            ),
            (
                held,
                f"现金只有 {w('2010-11', 'cash')}；TIPS {w('2010-11', 'TIP')}，信用债和新兴债 {w('2010-11', *debt)}。每只跌得都不算特别，"
                f"平均 {num(-e['2010-11']['against_model']['average_holding_move'], 1)} 个正常波动；亏得多，是因为全往一个方向走。",
            ),
            (knew, "VIX 一直没有高过 VIX3M。看波动率的警报这次不会响。"),
        ],
        "2013-05": [
            (
                sold,
                "5 月 22 日美联储主席说接下来几次会议可能减少买债。10 年期实际利率从 "
                f"{m('2013-05', 'real_ten_year', 0)}% 升到 {m('2013-05', 'real_ten_year', 1)}%。EMB 跌 {r('2013-05', 'EMB')}，TLT 跌 "
                f"{r('2013-05', 'TLT')}，TIP 跌 {r('2013-05', 'TIP')}，黄金跌 {r('2013-05', 'GLD')}；SPY 只跌 {r('2013-05', 'SPY')}。",
            ),
            (
                held,
                f"TIPS {w('2013-05', 'TIP')}，信用债和新兴债 {w('2013-05', *debt)}。"
                f"{pc(e['2013-05']['worst_holding_month']['share'], 0)} 的亏损发生在 5 月，6 月 3 日调仓才把 "
                f"{w('2013-05', 'cash', after=True)} 换成现金。",
            ),
            (
                knew,
                f"整段里 VIX 只有 {curve('2013-05')['inverted_sessions']} 天高过 VIX3M。这是第二种“全部一起跌”：利率上升，"
                "有久期的东西一起跌，没有恐慌。",
            ),
        ],
        "2015-08": [
            (
                sold,
                f"8 月 11 日人民币贬值，SPY 在 {e['2015-08']['sessions']} 个交易日里跌 {r('2015-08', 'SPY')}，国债涨（TLT 涨 "
                f"{r('2015-08', 'TLT')}）。",
            ),
            (
                held,
                f"之前一年半趋势都弱，现金 {w('2015-08', 'cash')}，股票只有 {w('2015-08', *stocks)}。亏得少，是因为本来就没拿多少。代价在别处："
                f"2013 年 5 月到 2016 年 3 月它亏 {pc(-weak['book'])}，60/40 同期赚 {pc(weak['sixty_forty'])}。",
            ),
            (
                knew,
                f"VIX 从 {date_zh(curve('2015-08')['first_inverted'])}起高过 VIX3M，离低点只剩三个交易日。",
            ),
        ],
        "2018-02": [
            (
                sold,
                "股市慢慢涨了很久。2 月 2 日的工资数据让人担心加息，2 月 5 日做空波动率的基金被迫买回。VIX 从 "
                f"{m('2018-02', 'vix', 0, 1)} 到 {m('2018-02', 'vix', 1, 1)}，SPY 跌 {r('2018-02', 'SPY')}，债券也没帮上忙（TLT 跌 "
                f"{r('2018-02', 'TLT')}）。",
            ),
            (
                held,
                f"股票 {w('2018-02', *stocks)}，十一段里最高，是按 SPY 当时的波动率定的；这一段里它从 {vol('2018-02', 'SPY')}。14 只持仓全部下跌。",
            ),
            (
                knew,
                f"VIX 从 {date_zh(curve('2018-02')['first_inverted'])}起高过 VIX3M，比最差的一天早一个交易日。2 月 1 日的调仓刚好没动股票。",
            ),
        ],
        "2018-10": [
            (
                sold,
                f"月初收益率上升，然后股票、信用债和原油一起跌（SPY 跌 {r('2018-10', 'SPY')}，TLT 跌 {r('2018-10', 'TLT')}）。",
            ),
            (
                held,
                f"现金 {w('2018-10', 'cash')}，HYG {w('2018-10', 'HYG')}，股票 {w('2018-10', *stocks)}。",
            ),
            (
                then,
                "11 月 1 日全部卖掉。11、12 月 SPY 再跌时它只有现金和短期国债：整个四季度到 12 月 24 日只亏 "
                f"{pc(-slow['book'], 2)}，60/40 亏 {pc(-slow['sixty_forty'])}。",
            ),
        ],
        "2019-09": [
            (
                sold,
                f"夏天的债券涨势七个交易日里掉头：10 年期从 {m('2019-09', 'ten_year', 0)}% 到 {m('2019-09', 'ten_year', 1)}%，SPY 涨 "
                f"{r('2019-09', 'SPY')}。这是债券获利了结，不是危机。",
            ),
            (
                held,
                f"几乎全在刚涨过的东西里：国债 {w('2019-09', 'SHY', 'IEF', 'TLT')}，TIPS {w('2019-09', 'TIP')}，信用债和新兴债 "
                f"{w('2019-09', *debt)}，现金 {w('2019-09', 'cash')}。趋势闸门在一段长涨之后开得最大。",
            ),
            (knew, "没有警报：下跌期间 VIX 一直低于 VIX3M。"),
        ],
        "2022-01": [
            (
                sold,
                f"美联储放话加息要更快，实际利率一个月里从 {m('2022-01', 'real_ten_year', 0)}% 升到 {m('2022-01', 'real_ten_year', 1)}%。",
            ),
            (
                held,
                f"现金已经 {w('2022-01', 'cash')}，亏得最多的还是 TIPS（仓位 {w('2022-01', 'TIP')}）。",
            ),
            (
                then,
                f"2 月 1 日闸门把现金提到 {w('2022-01', 'cash', after=True)}，之后一直在附近。1 到 10 月它赚 {pc(y22['book'])}，60/40 亏 "
                f"{pc(-y22['sixty_forty'])}。打垮 60/40 的那一年跌得够慢，一个月看一次也跟得上。",
            ),
        ],
        "2024-10": [
            (
                sold,
                f"9 月美联储第一次降息，之后收益率反而升：10 年期从 {m('2024-10', 'ten_year', 0)}% 到 {m('2024-10', 'ten_year', 1)}%，SPY 涨 "
                f"{r('2024-10', 'SPY')}。",
            ),
            (
                held,
                f"满仓，还借了 {pc(-e['2024-10']['weights_before']['cash'], 0)}，TIPS {w('2024-10', 'TIP')}。趋势涨了一年，它自己的年化波动率已到 "
                f"{pc(e['2024-10']['against_model']['book_volatility_seen'])}，是平均的两倍。所以这次亏损和它冒的风险相称，最差那个月只有 "
                f"{num(-e['2024-10']['against_model']['loss_in_normal_moves'], 1)} 个正常波动。它说明的是：闸门在长涨的末尾风险最大。",
            ),
        ],
    }


# ---------------------------------------------------------------------------
# charts
# ---------------------------------------------------------------------------


def panel_zh(panel: Any, base: pd.Timestamp) -> Any:
    """One panel of the event-study module, relabelled in Chinese with this page's colours."""
    title = None
    for pattern, zh in TITLES:
        found = re.fullmatch(pattern, panel.title)
        if found:
            name = found.group(1).lower() if found.groups() else ""
            title = zh.format(sleeve=SLEEVE[name][1] if name else "")
            break
    if title is None:
        raise KeyError(f"no Chinese for the panel title {panel.title!r}")
    day = f"{base.year} 年 {base.month} 月 {base.day} 日"
    unit = (
        f"{day}＝100，普通刻度"
        if panel.unit.startswith("level,")
        else f"占底仓 {day}价值的百分比，普通刻度"
        if panel.unit.startswith("% of the book's value")
        else UNITS[panel.unit]
    )

    def line_zh(line: Any) -> Any:
        ticker = line.label.split(" ")[0]
        rest = re.fullmatch(r"(\d+) (?:other holdings|others)", line.label)
        if rest:
            label, color = f"其余 {rest.group(1)} 只", None
        elif line.label in LINES:
            label, color = LINES[line.label]
        elif line.label.lower() in SLEEVE:
            _, label, color = SLEEVE[line.label.lower()]
        elif ticker in TICKER:
            label = line.label.replace(" (not held)", "（没拿）")
            color = TICKER[ticker]
        elif ticker in ("BIL", "SGOV"):
            label, color = line.label, None
        else:
            raise KeyError(f"no Chinese for the line {line.label!r}")
        return replace(line, label=label, color=color or line.color)

    return replace(
        panel,
        title=title,
        unit=unit,
        lines=[line_zh(x) for x in panel.lines],
        note=GAP
        if panel.note.startswith("Not in the lake")
        else "这一段没有数据。"
        if panel.note
        else "",
    )


def room_for_labels(fig: go.Figure) -> None:
    """The right margin from the widest end label; a Chinese letter is nearly twice as wide as a Latin one."""
    names = [t.text[0] for t in fig.data if t.meta == "label"]
    wide = max(
        (sum(11.5 if ord(c) > 0x2E80 else 6.6 for c in n) for n in names), default=0
    )
    fig.update_layout(margin_r=int(wide) + 14)


def layout(fig: go.Figure, height: int, **more: Any) -> go.Figure:
    fig.update_layout(
        template="none",
        height=height,
        font={
            "family": 'system-ui,-apple-system,"PingFang SC",sans-serif',
            "size": 12,
            "color": INK,
        },
        legend={"orientation": "h", "x": 0, "y": 1.0, "yanchor": "bottom"},
        margin={"l": 70, "r": 16, "t": 40, "b": 48},
        **more,
    )
    return fig


def by_sleeve(rows: List[Dict[str, Any]]) -> go.Figure:
    """As run: which sleeve lost the money in each stretch."""
    fig = go.Figure()
    y = [e["id"] for e in rows]
    for english, zh, color in SLEEVE.values():
        fig.add_trace(
            go.Bar(
                y=y,
                x=[round(100 * e["by_sleeve"][english], 3) for e in rows],
                name=zh,
                orientation="h",
                marker={"color": color, "line": {"color": "white", "width": 1.5}},
                hovertemplate=f"%{{y}} {zh}：%{{x:+.2f}} 个百分点<extra></extra>",
            )
        )
    layout(fig, 430, barmode="relative", bargap=0.3)
    fig.update_xaxes(title="亏掉的百分点（占底仓，按原样）", gridcolor="#e7e7e7", zerolinecolor=INK)
    fig.update_yaxes(type="category", autorange="reversed")
    return fig


def same_risk(rows: List[Dict[str, Any]]) -> go.Figure:
    """All three at 10% volatility: what each lost in the same stretch."""
    fig = go.Figure()
    y = [e["id"] for e in rows]
    for e in rows:
        ends = [100 * v for v in e["at_10pct_volatility"].values()]
        fig.add_trace(
            go.Scatter(
                x=[min(ends), max(ends)],
                y=[e["id"]] * 2,
                mode="lines",
                line={"color": "#d1d5db", "width": 3},
                hoverinfo="skip",
                showlegend=False,
            )
        )
    for key, symbol, size in (
        ("sixty_forty", "square", 10),
        ("spy", "diamond", 10),
        ("book", "circle", 12),
    ):
        name, color = STREAM[key]
        fig.add_trace(
            go.Scatter(
                x=[round(100 * e["at_10pct_volatility"][key], 3) for e in rows],
                y=y,
                name=name,
                mode="markers",
                marker={
                    "color": color,
                    "symbol": symbol,
                    "size": size,
                    "line": {"color": "white", "width": 1},
                },
                hovertemplate=f"%{{y}} {name}：%{{x:+.1f}}%<extra></extra>",
            )
        )
    layout(fig, 430)
    fig.update_xaxes(
        title="这一段的收益，%（三条都放大到 10% 年化波动率）", gridcolor="#e7e7e7", zerolinecolor=INK
    )
    fig.update_yaxes(type="category", autorange="reversed", gridcolor="#f3f4f6")
    return fig


def two_ways(rows: List[Dict[str, Any]]) -> go.Figure:
    """Volatility now over volatility seen, against the loss in normal moves."""
    fig = go.Figure()
    put = {
        **{
            "2013-05": "top center",
            "2010-11": "middle left",
            "2019-09": "bottom center",
        },
        **{"2024-10": "bottom center", "2022-01": "bottom right"},
    }
    for kind, (zh, color) in KIND.items():
        part = [e for e in rows if e["kind"] == kind]
        fig.add_trace(
            go.Scatter(
                x=[
                    round(e["against_model"]["volatility_now_over_seen"], 2)
                    for e in part
                ],
                y=[round(-e["against_model"]["loss_in_normal_moves"], 2) for e in part],
                text=[e["id"] for e in part],
                textposition=[put.get(e["id"], "middle right") for e in part],
                name=zh,
                mode="markers+text",
                marker={
                    "color": color,
                    "size": 12,
                    "line": {"color": "white", "width": 1},
                },
                hovertemplate="%{text}：波动率变成之前的 %{x:.1f} 倍，亏了 %{y:.1f} 个正常波动<extra></extra>",
            )
        )
    layout(fig, 400)
    fig.update_xaxes(
        title="持仓的波动率变成之前 63 个交易日的几倍（对数刻度）",
        type="log",
        range=[-0.25, 1.0],
        tickvals=[0.6, 0.8, 1, 1.5, 2, 3, 4, 6, 8],
        gridcolor="#e7e7e7",
    )
    fig.update_yaxes(title="亏了几个正常波动（普通刻度）", range=[0, 20], gridcolor="#e7e7e7")
    return fig


def studies(review: Any, runs_dir: Path) -> List[Dict[str, Any]]:
    """Every stretch's charts by group, and its calendar, from the event-study module."""
    book = event_study.load_run(runs_dir / review.RUN)
    moves = review.rebalances(book.weights)
    out = []
    for ep in review.EPISODES:
        start, end = pd.Timestamp(ep["start"]), pd.Timestamp(ep["end"])
        study = event_study.build(
            book,
            ep["start"],
            ep["end"],
            phases=[
                Phase(pd.Timestamp(a), pd.Timestamp(b), shade, PHASES[text])
                for a, b, shade, text in ep["phases"]
            ],
            marks=[Mark(d, "调仓") for d in moves if start < d <= end],
            drawn=DRAWN,
        )
        window = study.window
        closed = set(window.closed)
        groups: Dict[str, List[Dict[str, Any]]] = {}
        absent: Dict[str, int] = {}
        for section in study.sections:
            panels = section.panels
            if section.key in ("macro", "liquidity"):
                panels = panels[1:]  # the module repeats the book's own chart there
            for panel in panels:
                panel = panel_zh(panel, window.base)
                drawn = None
                if panel.lines:
                    tall = 430 if section.key in ("positions", "loss") else 300
                    fig = render.figure(panel, study, tall)
                    fig.update_xaxes(hoverformat="%Y-%m-%d")
                    room_for_labels(fig)
                    drawn = json.loads(fig.to_json())
                groups.setdefault(section.key, []).append(
                    {"title": panel.title, "note": panel.note, "figure": drawn}
                )
                for line in panel.lines:
                    gone = len(window.absent(line.values)) if line.joined else 0
                    if gone:
                        absent[line.label] = gone
        out.append(
            {
                "id": ep["id"],
                "groups": groups,
                "days": [
                    [
                        f"{d:%Y-%m-%d}",
                        f"{d.month}/{d.day} {'一二三四五六日'[d.weekday()]}",
                        int(d in closed),
                        d.weekday(),
                    ]
                    for d in window.calendar
                ],
                "said": (
                    f"日线，按日历排：{start:%Y-%m-%d} 到 {end:%Y-%m-%d}，{len(window.calendar)} 个日历日，"
                    f"{len(window.sessions)} 个交易日，每条线 {len(window.sessions)} 个点。休市日留空（白条、灰色日期），线在那里断开，没有补数。"
                    f"交易日缺数：{'；'.join(f'{k} 缺 {v} 天' for k, v in absent.items()) or '没有'}。"
                ),
                "key": "；".join(
                    f"{'红底' if p.shade == 'red' else '灰底'}：{p.label}，{p.start.month}/{p.start.day} 到 {p.end.month}/{p.end.day}"
                    for p in study.phases
                )
                + ("；竖虚线：当天开盘调仓。" if study.marks else "。"),
            }
        )
    return out


# ---------------------------------------------------------------------------
# page
# ---------------------------------------------------------------------------


def scale_rows(a: Dict[str, Any], review: Any) -> Dict[str, Any]:
    """The whole-history table on each scale, from reread.json."""
    line = a["scale_to_drawdown"]["maxdd_0.100_margin_0%"]
    blocks = {
        "maxdd": ({k: line[k] for k in STREAM}, "at_max_drawdown"),
        "vol": ({k: a["at_common_volatility"][k] for k in STREAM}, "at_volatility"),
        "run": ({k: {"k": 1.0, **a[k]} for k in STREAM}, "as_run"),
    }
    legs = {
        name: next(c for c in a["crash_legs"] if c["spy_peak"].startswith(month))
        for month, name in (
            ("2007-10", "SPY 2007–09 年那次跌"),
            ("2020-02", "2020 年 2–3 月"),
            ("2022-01", "2022 年"),
        )
    }
    out = {}
    for key, (x, block) in blocks.items():
        rows = [
            ["超出现金的收益乘以", *(f"{x[k]['k']:.2f}" for k in STREAM)],
            ["年化波动率", *(pc(x[k]["vol"]) for k in STREAM)],
            ["每年比现金多赚", *(pc(x[k]["excess_return_ann"], 2) for k in STREAM)],
            ["最大回撤", *(pc(x[k]["max_drawdown"]) for k in STREAM)],
            ["夏普（和倍数无关）", *(f"{a[k]['sharpe']:.2f}" for k in STREAM)],
            *(
                [name, *(pc(leg[block][k], 1, True) for k in STREAM)]
                for name, leg in legs.items()
            ),
        ]
        out[key] = {
            "k": {k: x[k]["k"] for k in STREAM},
            "table": table(["", *(STREAM[k][0] for k in STREAM)], rows),
        }
    inv, kd, kv = (
        a["invested"],
        line["book"]["k"],
        a["at_common_volatility"]["book"]["k"],
    )
    out["maxdd"]["note"] = (
        f"每条线超出现金的收益各乘一个固定倍数，让历史最大回撤刚好 10%（你定的线）。底仓要乘 {kd:.2f}，相当于平均投入 "
        f"{kd * inv['mean']:.1f} 倍资金、最多 {kd * inv['max']:.1f} 倍。这是事后比较，不是定仓办法。"
    )
    out["vol"]["note"] = (
        f"每条线都放大或缩小到 10% 年化波动率。底仓要乘 {kv:.2f}，平均投入 {kv * inv['mean']:.1f} 倍、最多 "
        f"{kv * inv['max']:.1f} 倍资金，实际做不到；这张图只用来比较同样日常波动下亏损的形状。"
    )
    out["run"]["note"] = "按 2026-11-04 那次运行的原样，没有放大。底仓一年只波动 2.5%，所以看上去很平。"
    return out


def left_over(e: Dict[str, Any], named: List[str]) -> float:
    """The book's return over the stretch minus the parts the table names."""
    return e["book"] - sum(e["contribution"].get(t, 0.0) for t in named)


def in_table(e: Dict[str, Any]) -> List[str]:
    """The holdings a stretch's table names: 0.4% of the book or more, before the fall or after."""
    was, now = e["weights_before"], e["weights_after"]
    both = {*was, *now} - {"cash"}
    big = [t for t in both if max(was.get(t, 0.0), now.get(t, 0.0)) >= 0.004]
    # the ticker breaks a tie, so two builds give the same page
    return sorted(big, key=lambda t: (e["contribution"].get(t, 0.0), t))


def stretch(e: Dict[str, Any], text: List[Tuple[str, str]], s: Dict[str, Any]) -> str:
    """One stretch: the reading, what it held and lost, and empty slots for its charts."""
    name = {t: SLEEVE[k][1] for k, v in SLEEVES_OF.items() for t in v}
    was, now = e["weights_before"], e["weights_after"]
    rows = [
        [
            t,
            name[t],
            pc(was.get(t, 0.0)),
            pc(now.get(t, 0.0)),
            pc(e["held_returns"][t], 1, True) if t in e["held_returns"] else "—",
            num(100 * e["contribution"].get(t, 0.0)),
        ]
        for t in in_table(e)
    ]
    rest = left_over(e, [r[0] for r in rows])
    rows += [
        ["现金", "", pc(was["cash"]), pc(now["cash"]), "—", "—"],
        ["利息、成本、复利和零头", "", "—", "—", "—", num(100 * rest)],
        ["底仓合计", "", "—", "—", "—", num(100 * e["book"])],
    ]
    a, b = e["loss_window"]
    zh, color = KIND[e["kind"]]
    parts = [
        f'<section class="stretch" id="s-{e["id"]}"><h3>{NAMES[e["id"]]}</h3>'
        f'<p class="meta"><span class="dot" style="background:{color}"></span>{zh}。{date_zh(a, True)}到 {date_zh(b)}，'
        f"{e['sessions']} 个交易日，底仓 {pc(e['book'], 2)}，SPY {pc(e['spy'], 1, True)}，60/40 {pc(e['sixty_forty'], 1, True)}。</p>"
    ]
    parts += [f"<p><b>{esc(k)}。</b>{esc(v)}</p>" for k, v in text]
    parts.append(
        table(
            [
                "持仓",
                "类别",
                f"{date_zh(a)}的仓位",
                f"{date_zh(e['next_rebalance'])}调仓后",
                "这段涨跌",
                "亏掉的百分点",
            ],
            rows,
            (len(rows) - 1,),
        )
    )
    parts.append(f'<p class="meta">{s["said"]}{s["key"]}</p>')
    for key, title, shown_at_once in GROUPS:
        slots = "".join(
            f'<figure><figcaption>{p["title"]}</figcaption>'
            + (
                f'<div class="plot" data-at="{e["id"]}|{key}|{i}"></div>'
                if p["figure"]
                else f'<p class="gap">{p["note"]}</p>'
            )
            + "</figure>"
            for i, p in enumerate(s["groups"][key])
        )
        alone = " one" if len(s["groups"][key]) == 1 else ""
        parts.append(
            f'<details class="group"{" open" if shown_at_once else ""}><summary>{title}</summary>'
            f'<div class="grid{alone}">{slots}</div></details>'
        )
    return "".join(parts) + "</section>"


SLEEVES_OF: Dict[str, List[str]] = {}


def build(runs_dir: Path) -> str:
    review = module("episode_review", HERE / "episode_review.py")
    o = json.loads((HERE / "episodes.json").read_text())
    a = json.loads((HERE.parent / "reread/reread.json").read_text())["runs"][review.RUN]
    for key, (english, _, _) in SLEEVE.items():
        SLEEVES_OF[key] = review.SLEEVES[english]
    rows = sorted(o["episodes"], key=lambda e: e["book"])
    by = {e["id"]: e for e in rows}
    worst, y22 = by["2020-03"], o["long"]["2022, January to October"]
    others = [-e["book"] for e in rows if e["id"] != "2020-03"]
    t10 = worst["at_10pct_volatility"]
    one = [e for e in rows if e["worst_holding_month"]["share"] > 0.995]
    least = min(e["worst_holding_month"]["share"] for e in rows)
    tips = [e for e in rows if next(iter(e["contribution"])) == "TIP"]
    held = [e["weights_before"]["TIP"] for e in tips]
    rates = [
        e["against_model"]["volatility_now_over_seen"]
        for e in rows
        if e["kind"] == "rate shock"
    ]
    slow = [e for e in rows if e["sessions_to_recover"] >= 2 * e["sessions"]]
    back = [e["sessions_to_recover"] for e in slow if e["id"] != "2013-05"]
    quick = sorted(e["id"][:4] for e in rows if e not in slow)
    y10 = y22["at_10pct_volatility"]
    bear = o["long"]["2008-07 to 2009-06"]
    b10 = bear["at_10pct_volatility"]
    leg = next(c for c in a["crash_legs"] if c["spy_peak"].startswith("2007-10"))
    rose = {
        kind: [
            e["market"]["vix"][1] - e["market"]["vix"][0]
            for e in rows
            if e["kind"] == kind
        ]
        for kind in ("rate shock", "dash for cash")
    }
    above = {
        e["id"]: e["market"]["vix_over_vix3m"]["inverted_sessions"]
        for e in rows
        if e["kind"] == "rate shock"
    }
    few = [above[k] for k in ("2013-05", "2022-01", "2024-10")]
    if not above["2010-11"] == above["2019-09"] == 0 < min(few):
        raise ValueError("the sentence on the VIX curve in rate shocks no longer holds")
    gap = o["skipped_rebalances"]
    stale = gap["stale_sessions_of_all"]
    if any(n for part in ("falls", "long") for n, _ in stale[part].values()):
        raise ValueError("a stretch now falls in a month without a rebalance")
    back06, tenth = (
        stale["2006-05, start of the fall to the new high"],
        stale["tenth-deepest fall"],
    )
    rest = max(abs(100 * left_over(e, in_table(e))) for e in rows)
    zh_sleeve = {english: zh for english, zh, _ in SLEEVE.values()}
    s = review.benchmarks(runs_dir)
    event = studies(review, runs_dir)
    of = {x["id"]: x for x in event}
    text = readings(o)
    scales = scale_rows(a, review)
    data = {
        "streams": {
            "date": [f"{d:%Y-%m-%d}" for d in s["book"].index],
            **{
                k: [round(float(v), 7) for v in s[k]]
                for k in ("book", "sixty_forty", "spy", "cash")
            },
        },
        "scales": scales,
        "stretches": [[e["id"], *e["loss_window"]] for e in rows],
        "figures": {
            "sleeves": json.loads(by_sleeve(rows).to_json()),
            "risk": json.loads(same_risk(rows).to_json()),
            "ways": json.loads(two_ways(rows).to_json()),
        },
        "events": {
            x["id"]: {
                "days": x["days"],
                **{g: [p["figure"] for p in ps] for g, ps in x["groups"].items()},
            }
            for x in event
        },
    }
    compare = table(
        [
            "哪一段",
            "类型",
            "跌的日子（交易日数）",
            "底仓",
            "同为 10% 波动率：底仓 / 60/40 / SPY",
            "现金：跌前 → 调仓后",
            "落在同一个持仓月",
            "几个交易日回到原高点",
        ],
        [
            [
                f'<a href="#s-{e["id"]}" data-go="{e["id"]}">{e["id"]}</a>',
                KIND[e["kind"]][0],
                f"{e['loss_window'][0]} 到 {e['loss_window'][1][5:]}（{e['sessions']}）",
                pc(e["book"], 2),
                " / ".join(
                    pc(e["at_10pct_volatility"][k])
                    for k in ("book", "sixty_forty", "spy")
                ),
                f"{pc(e['weights_before']['cash'], 0)} → {pc(e['weights_after']['cash'], 0)}",
                pc(e["worst_holding_month"]["share"], 0),
                f"{e['sessions_to_recover']:,}",
            ]
            for e in rows
        ],
    )
    longer = table(
        [
            "从哪天到哪天（交易日数）",
            "原样：底仓 / 60/40 / SPY",
            "同为 10% 波动率：底仓 / 60/40 / SPY",
            "平均现金",
            "亏得最多的一类（百分点）",
        ],
        [
            [
                f"{x['window'][0]} 到 {x['window'][1]}（{x['sessions']:,}）",
                " / ".join(pc(x[k]) for k in ("book", "sixty_forty", "spy")),
                " / ".join(
                    pc(x["at_10pct_volatility"][k])
                    for k in ("book", "sixty_forty", "spy")
                ),
                pc(x["mean_cash_weight"], 0),
                f"{zh_sleeve[least_]} {num(100 * x['by_sleeve'][least_])}",
            ]
            for x in o["long"].values()
            for least_ in [min(zh_sleeve, key=x["by_sleeve"].get)]
        ],
    )
    model = table(
        [
            "哪一段（只看最差的持仓月）",
            "底仓亏了几个正常波动",
            "每只平均跌了几个自己的正常波动",
            "互相抵消后预计剩多少风险",
            "波动率变成之前的几倍",
            "下跌的持仓",
        ],
        [
            [
                e["id"],
                num(-k["loss_in_normal_moves"], 1),
                num(-k["average_holding_move"], 1),
                pc(k["risk_kept_after_offsets"], 0),
                num(k["volatility_now_over_seen"], 1),
                f"{k['fell'][1]} 只里 {k['fell'][0]} 只",
            ]
            for e in rows
            for k in (e["against_model"],)
        ],
    )
    chips = "".join(
        f'<button type="button" data-go="{e["id"]}"><span class="dot" style="background:{KIND[e["kind"]][1]}"></span>'
        f'{e["id"]}<small>{pc(e["book"], 2)}</small></button>'
        for e in rows
    )
    provenance = table(
        ["什么", "种类", "哪天做的", "数据到"],
        [
            [
                f"底仓的收益、仓位、价格：rp_trend_book_v1，运行 {review.RUN}",
                "重读旧运行存下来的数据，没有新回测",
                f"运行 {review.MADE}，重读 {review.READ}",
                "2025-03-25",
            ],
            ["SPY 和 60/40（扣同样的成本）", "用湖里的价格算的", review.READ, "2025-03-25"],
            ["波动率、利差、利率、美元、美联储资产", "湖里的 FRED 数据，按观察日期画", review.READ, "2024-11-15"],
            ["新版底仓 base_book_v1", "只有设计，没有跑过", "没有跑", "没有跑"],
        ],
        kind="wide",
    )
    body = f"""
<h1>旧版底仓亏得最狠的十一段，逐日看</h1>
<p class="lead">这是重读 2026-11-04 的旧运行，没有新回测，也不算试验。新版底仓 base_book_v1 还没有跑过。</p>
<h2>结论</h2>
<p>旧版底仓最深的几次亏损，多数是<b>两次月度调仓之间</b>的冲击：跌完大半才轮到下一次调仓，趋势闸门来不及减仓。2020 年 3 月自成一档：
{worst["sessions"]} 个交易日亏 {pc(-worst["book"], 2)}，是它平时波动的 {num(-worst["against_model"]["loss_in_normal_moves"], 0)} 倍。另外十段各亏
{pc(min(others))} 到 {pc(max(others))}。慢跌伤它少得多：2022 年 1 到 10 月，两者都按 10% 波动率算，它亏 {pc(-y10["book"])}，60/40 亏 {pc(-y10["sixty_forty"])}，因为闸门早把
{pc(y22["mean_cash_weight"], 0)} 的钱换成了现金。</p>
<p>把握有多大：这十一段是因为亏得多才挑出来的。它们能说明发生了什么、提示可能的原因，不能证明任何改法有用。</p>
<p>旧运行有一处毛病，后来才发现（目标 G126）：{gap["monthly_decisions"]} 次月度调仓里跳过了 {len(gap["months"])} 次，都在 2006 年 8 月到 2012 年 5 月之间，每次都因为一只新上市的 ETF 历史太短。下面十一段和更长的几段没有一天落在那些月份，读出来的结论不变。受影响的是两个次要的数：2006 年那段爬回原高点的时间（{back06[1]} 个交易日里有 {back06[0]} 个），和第十深的那次下跌（{tenth[1]} 个里有 {tenth[0]} 个）。</p>
{provenance}
<h2>撑住结论的几个数</h2>
<ul>
<li><b>风险一样时，2020 年 3 月底仓亏得是 60/40 的两倍多。</b>三条线都按 10% 年化波动率算，底仓亏 {pc(-t10["book"])}，60/40 亏 {pc(-t10["sixty_forty"])}，SPY 亏 {pc(-t10["spy"])}。</li>
<li><b>亏损挤在一个持仓月里。</b>十一段里有 {len(one)} 段全部落在同一个持仓月，其余的也至少有 {pc(least, 0)}。一个月看一次的闸门管不到。</li>
<li><b>TIPS 一只 ETF 在 {len(tips)} 段里亏得最多</b>，每次占底仓的 {pc(min(held), 0)} 到 {pc(max(held), 0)}。</li>
<li><b>亏法有两种。</b>2020 年 3 月，持仓的波动率变成之前 63 个交易日的 {num(worst["against_model"]["volatility_now_over_seen"], 1)} 倍。五次利率冲击只有 {num(min(rates), 1)} 到 {num(max(rates), 1)} 倍：幅度普通，只是全往一个方向走。</li>
</ul>
<div class="grid">
<figure><figcaption>哪类资产亏掉的（按原样，底仓一年波动 2.6%）</figcaption><div class="plot" data-fig="sleeves"></div></figure>
<figure><figcaption>同样的日常波动下，谁亏得多（都按 10% 年化波动率）</figcaption><div class="plot" data-fig="risk"></div></figure>
</div>
<p class="hint">右图看黑点：在灰线左端，说明同样风险下底仓亏得比 60/40 和 SPY 都多，上面七段都是。2008 和 2015 年闸门早就减过仓，黑点就到了右边。</p>
<p class="hint">图上可以悬停看数（手机上点一下）、拖动放大、双击还原，点图例隐藏一条线。点下表的年月，跳到那一段的逐日图。</p>
{compare}
<h3>更长的几段</h3>
<p class="hint">逐日图装不下的慢跌和弱年份。看中间一列：同样风险下，2018 年底和 2022 年它比 60/40 好得多；2013 到 2016 年 60/40 在涨，它在亏。</p>
{longer}
<h2>学到什么</h2>
<ol>
<li><b>“全部一起跌”有两种，要用不同的办法。</b>抢现金（2008、2020）：缺钱的人卖一切卖得掉的，波动率几天里翻几倍，VIX 高过 VIX3M；2020 年那次到美联储出手才停。利率冲击（2010、2013、2019、2022、2024）：利率上升，有久期的东西一起跌，每只的幅度都普通。这五次下跌里 VIX 最多升 {num(max(rose["rate shock"]), 0)} 个点，两次抢现金各升 {num(min(rose["dash for cash"]), 0)} 个点。看波动率的警报是给第一种准备的，管不了第二种。</li>
<li><b>趋势闸门只防慢跌。</b>它一个月看一次，看的是两周到一年多的趋势。同样风险下，2008 年秋天、2015 年 8 月、2018 年底和 2022 年它都比 60/40 亏得少得多。一个月之内跌完的，它来不及。</li>
<li><b>按最近的波动率定仓，会把最多的钱放在之前最平静的东西上。</b>2020 年 3 月就是 TIPS、信用债和新兴债。我的理解：它们底下的债平时成交少，看着平静，直到所有人同时要卖。</li>
<li><b>新版底仓还带着三个同样的弱点。</b>base_book_v1 的核心也按 63 个交易日定仓，也是一个月调一次，也让 TIPS 一只 ETF 单独占一类、约七分之一的风险。它的趋势分仓可以做空，慢跌时有用，八个交易日里帮不上。</li>
</ol>
<figure><figcaption>两种亏法：波动率炸开，还是全往一个方向走</figcaption><div class="plot" data-fig="ways"></div></figure>
<p class="hint">“一个正常波动”是按调仓前 63 个交易日算出的、同样天数里的一个标准差。往右，是每只都比平时跳得多，仓位定大了；靠左但不低，是每只幅度普通，指望互相抵消却没有抵消。</p>
{model}
<h2>观察（都没有检验）</h2>
<ul>
<li><b>TIPS 一只 ETF 扛了一整类的风险。</b>各类风险只是目标相等，而且是按名字，不是按敞口：TIP 就是实际利率的久期，国债那一类里已经有了。要不要把 TIPS 并进国债类，该在跑 base_book_v1 之前按经济道理定，不能看着这十一段定。来源：十一段的亏损拆分。</li>
<li><b>闸门在一段长涨的末尾开得最大</b>（跌前现金：2010 年 {pc(by["2010-11"]["weights_before"]["cash"], 0)}，2019 年 {pc(by["2019-09"]["weights_before"]["cash"], 0)}，2020 年 {pc(by["2020-03"]["weights_before"]["cash"], 0)}，2024 年还借了 {pc(-by["2024-10"]["weights_before"]["cash"], 0)}）。底仓是带着最大的仓位走到转折点的。来源：跌前仓位表。</li>
<li><b>十一段里有 {len(slow)} 段，爬回原高点用的时间至少是下跌的两倍</b>：{min(back)} 到 {max(back)} 个交易日，2013 年那次 {by["2013-05"]["sessions_to_recover"]:,} 个。例外是 {" 和 ".join(quick)} 年那两段，闸门早就减过仓。来源：底仓净值。</li>
<li><b>有数据的十段里，只有 2020 年在上一次调仓时 VIX 就已经高过 VIX3M</b>；2008、2015 和 2018 年两次在开始跌的前后七个交易日内翻过去；2013、2022 和 2024 年下跌期间只有 {min(few)} 到 {max(few)} 天，2010 和 2019 年一天也没有。来源：FRED 的 VIX 和 VIX3M 收盘。</li>
<li><b>原样看亏得少，一部分是因为下注小。</b>底仓只冒了 60/40 大约四分之一的风险。2008 年 7 月到 2009 年 6 月它亏 {pc(-bear["book"])}，60/40 亏 {pc(-bear["sixty_forty"])}；同样按 10% 波动率算是 {pc(-b10["book"])} 对 {pc(-b10["sixty_forty"])}，好不了多少。这一段从底仓自己的高点截到低点，所以偏向 60/40；按 SPY 那次下跌的起止（2007 年 10 月到 2009 年 3 月），底仓是{"赚" if leg["as_run"]["book"] > 0 else "亏"}的。来源：上面的“更长的几段”和下面整段历史的表。</li>
</ul>
<h2>下一步</h2>
<ul>
<li>从这里出来两张卡，检验计划都写在读数据之前。IDEA-090：信用债、新兴债和 TIPS 按压力时的波动率定仓。IDEA-091：到调仓时已经涨回一半的那次下跌，不算进底仓一年的风险窗口，所以不因它砍仓。</li>
<li>VIX 曲线的压力闸门是 IDEA-089（目标 G118），利率冲击和 2014 到 2016 那段弱年份是 IDEA-092（目标 G119），由别的研究员做。</li>
<li>2020 年 3 月是这些想法的来处，所以不能拿它来判断想法对不对。图只画到下一次调仓后七个交易日以内（跌得更久的画到跌完），再往后发生了什么正是 IDEA-091 要检验的。</li>
<li>新版底仓要等配仓程序的修复（G126）合并后才能跑。照旧规则，它会跳过 21 次月度调仓（G126 数的）。</li>
</ul>
<h2>底仓怎么做的</h2>
<p>五类资产、18 只 ETF：股票（SPY、IWM、EFA、EEM、EWJ），国债（SHY、IEF、TLT），TIPS（TIP），信用债和新兴债（LQD、HYG、EMB），商品（GLD、SLV、USO、CPER、DBA、GSG）。闲钱放短期国债 ETF。</p>
<ul>
<li><b>一类之内</b>：每只的权重和它的波动率成反比，w<sub>i</sub> ∝ 1/σ<sub>i</sub>，σ<sub>i</sub> 用最近 63 个交易日算。波动率低一半的拿两倍的钱，让每只带来一样的风险。</li>
<li><b>五类之间</b>：目标是每类占全仓风险的份额相同，用 252 个交易日的波动和相关性算，不让哪一种危机说了算。但单只最多 25% 这条上限会把它改掉：不加趋势闸门时，实际是股票 30%、信用债和新兴债 25%、商品 22%、TIPS 14%、国债 9%。</li>
<li><b>大小</b>：目标是 10% 年化波动率，但最多投入 1.5 倍资金，单只最多 25%。实际先碰到的是 1.5 倍这条线。</li>
<li><b>趋势闸门</b>：每只再乘 clip(z<sub>i</sub>, 0, 2)/2。z<sub>i</sub> 是 8 到 320 个交易日的均线和突破信号的平均。跌势里的 ETF 归零，钱换成短期国债。平均只有 {pc(a["invested"]["mean"], 0)} 的资金投在短期国债以外，所以它一年只波动 2.5%，不是 10%。</li>
<li><b>交易</b>：一个月一次，用到当天收盘为止的数据定仓，下一个交易日开盘成交。</li>
</ul>
<p class="hint">危机里它会怎样：慢跌时闸门把跌的东西清掉，亏得少；从平静里突然来的冲击，它正满着仓。</p>
<h2>整段历史：和 60/40、SPY 比</h2>
<p>夏普：底仓 {a["book"]["sharpe"]:.2f}，60/40 {a["sixty_forty"]["sharpe"]:.2f}，SPY {a["spy"]["sharpe"]:.2f}。底仓和 60/40 的差距在运气范围内：光靠运气，二十年里这个差距就有 {a["sharpe_difference_vs_6040"]["daily_memmel"]["se"]:.2f} 左右的起伏。</p>
<div class="tabs" id="scales"><button type="button" data-scale="maxdd">最大回撤都是 10%</button><button type="button" data-scale="vol">波动率都是 10%</button><button type="button" data-scale="run">原样</button></div>
<p class="hint" id="scale-note"></p>
<figure><figcaption>1 元变成多少（对数刻度），下面是离前高跌了多少</figcaption><div class="plot" id="history"></div></figure>
<p class="hint">红条是这十一段。竖线左边是训练期（到 2021 年底），右边是验证期。</p>
<div id="scale-table"></div>
<h2>一段一段看</h2>
<p class="hint">按亏损从大到小排。每段先写谁在卖、底仓拿着什么、事前看不看得到，再是仓位和亏损表，然后是逐日图。</p>
<div class="chips" id="chips">{chips}</div>
{"".join(stretch(e, text[e["id"]], of[e["id"]]) for e in rows)}
<h2>假设和做法</h2>
<ul>
<li><b>成本和成交</b>：底仓已扣 IBKR Tiered 佣金和 5 个基点滑点，一个月调一次，用到当天收盘的数据定仓，次日开盘成交。SPY 一次买入后不动；60/40 是 60% SPY 加 40% IEF，每月第一个交易日调回。两者都含分红。整段历史和各张表里，两者扣同样的成本，60/40 每年因此少 {a["sixty_forty_cost_bps_a_year"]:.1f} 个基点；逐日图里的 60/40 和 SPY 不扣，一段之内看不出差别。</li>
<li><b>用哪条收益</b>：逐段分析用向量化引擎的收益，只有它存了每天的仓位。整段历史用整数股重放（10 万美元），那是这次运行的正式数字。2020 年 3 月两者分别是 {pc(worst["book"], 2)} 和 {pc(worst["book_replay"], 2)}。</li>
<li><b>放大到 10%</b>：整个历史乘一个固定倍数（逐段表里底仓 3.9 倍，60/40 0.9 倍，SPY 0.5 倍），是事后比较，不是定仓办法。</li>
<li><b>亏损拆分</b>：表里是每天的仓位乘当天涨跌再相加。漏掉的复利、利息、成本、开盘成交和不到 0.4% 的持仓合计最多 {num(rest)} 个百分点，列在“利息、成本、复利和零头”那一行。逐日图按引擎自己的算法拆，和底仓收益完全对得上。</li>
<li><b>为什么是这十一段</b>：底仓从高点算起最深的十次下跌里，除了第十次（2008 年 3 到 5 月，{pc(o["deepest_falls"][9]["depth"], 2)}）都有逐日图，或在“更长的几段”里。2015 年 8 月、2018 年 10 月和 2022 年 1 月不在前十，是研究主管要求一起看的。</li>
<li><b>图</b>：逐日图由团队的事件图模块画（G116），日历排列，只在交易日有点。</li>
</ul>
<p class="meta">Campbell, Shiller &amp; Viceira (2009), Understanding inflation-indexed bond markets, Brookings Papers on Economic Activity, Spring 2009. Haddad, Moreira &amp; Muir (2021), When selling becomes viral, Review of Financial Studies 34(11). Vissing-Jorgensen (2021), The Treasury market in spring 2020 and the response of the Federal Reserve, Journal of Monetary Economics 124. 政策公告和公司事件的日期来自公开记录，不在数据湖里。</p>
<p class="meta">来源：运行 {review.RUN}（{review.MADE}）存下来的数据，{DRAWN} 重读并画图，没有新回测。英文版和每个数字的出处：同一文件夹的 episodes.md、episodes.json。</p>
"""
    body = re.sub(
        r"\n(?=[^<\n])", "", body
    )  # a line break inside a sentence would show as a space
    return (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>旧版底仓亏得最狠的十一段</title><style>{CSS}</style></head><body><main>{body}</main>"
        f'<script>const PLOTLY="{packed(get_plotlyjs())}",DATA="{packed(json.dumps(data, ensure_ascii=False))}";{JS}</script>'
        "</body></html>\n"
    )


def packed(text: str) -> str:
    return base64.b64encode(gzip.compress(text.encode(), 9, mtime=0)).decode()


CSS = """
body{font-family:system-ui,-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;margin:0;background:#f8fafc;color:#1f2937}
main{max-width:1280px;margin:0 auto;padding:14px 16px 40px}
h1{font-size:23px;margin:8px 0 4px;text-wrap:balance}h2{font-size:19px;margin:34px 0 6px}h3{font-size:17px;margin:20px 0 2px}
p,li{font-size:15px;line-height:1.75;margin:6px 0}ul,ol{padding-left:22px;margin:6px 0}
.lead{font-weight:600}.hint,.meta{color:#4b5563;font-size:13.5px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,540px),1fr));gap:10px}.grid.one{grid-template-columns:1fr}
figure{background:#fff;border:1px solid #e5e7eb;border-radius:8px;margin:8px 0;padding:8px;min-width:0}
figcaption{font-size:14px;font-weight:600;padding:2px 4px}.plot{width:100%;min-height:120px}
.gap{background:#f3f4f6;border-radius:6px;padding:18px 14px;color:#4b5563;font-size:13.5px}
.scroll{overflow-x:auto;margin:8px 0}
table{border-collapse:collapse;font-size:13.5px;background:#fff}th,td{border:1px solid #e5e7eb;padding:5px 9px;text-align:left}
th{background:#f1f5f9;font-weight:600}td.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}td.d,td a{white-space:nowrap}
th{min-width:3.6em}.wide th{min-width:9em}.nb{white-space:nowrap}
@media(max-width:520px){table{font-size:12.5px}th,td{padding:4px 5px}th,.wide th{min-width:2.7em}td.n,td.d{white-space:normal}}
tr.sum td{font-weight:700;border-top:2px solid #9ca3af}
button{font:inherit;font-size:14px;color:inherit;background:#fff;border:1px solid #cbd5e1;border-radius:8px;padding:7px 12px;cursor:pointer}
button[aria-pressed=true]{background:#1f2937;border-color:#1f2937;color:#fff}button:focus-visible,a:focus-visible,summary:focus-visible{outline:2px solid #2563eb;outline-offset:2px}
.tabs,.chips{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}.chips small{margin-left:6px;opacity:.75;font-variant-numeric:tabular-nums}
.dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px}
details.group{margin:10px 0}summary{cursor:pointer;font-weight:600;font-size:15px;padding:6px 0}
a{color:#1d4ed8}
"""

JS = """
const DAY = 864e5, $ = s => document.querySelector(s), $$ = (s, at = document) => [...at.querySelectorAll(s)];
const iso = v => Date.parse(String(v).slice(0, 10) + 'T00:00Z');
const phone = el => el.clientWidth < 520;
const config = el => ({responsive: true, doubleClick: 'reset', displaylogo: false, displayModeBar: phone(el) ? false : 'hover',
  showSendToCloud: false, modeBarButtonsToRemove: ['select2d', 'lasso2d', 'autoScale2d']});
async function inflate(packed) {
  const bytes = Uint8Array.from(atob(packed), c => c.charCodeAt(0));
  return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
}
let D;
// when the window changes size Plotly takes the height of the box, not the layout's: pin the box first
async function draw(el, data, layout) {
  el.style.height = layout.height + 'px';
  await Plotly.react(el, data, layout, config(el));
}

// --- the event charts: every day's label when there is room, else Mondays; a closed day's label is grey
function dates(el, figure, days) {
  const right = phone(el) ? 12 : figure.layout.margin.r, first = iso(days[0][0]);
  const [a, b] = el.layout.xaxis.range.map(v => (iso(v) - first) / DAY);
  const room = (el.clientWidth - figure.layout.margin.l - right) / 11;
  let shown = days.map((d, i) => i).filter(i => i >= a && i <= b);
  if (shown.length > room) shown = shown.filter(i => days[i][3] === 0);
  const step = Math.ceil(shown.length / Math.max(room, 1));
  shown = shown.filter((_, k) => k % step === 0);
  return {'margin.r': right, dragmode: phone(el) ? false : 'zoom', 'xaxis.tickvals': shown.map(i => days[i][0]),
    'xaxis.ticktext': shown.map(i => days[i][2] ? `<span style="color:#b0b0b0">${days[i][1]}</span>` : days[i][1])};
}
let zooming = false;
async function fit(el, range) {
  const [id, group, at] = el.dataset.at.split('|'), figure = D.events[id][group][at];
  if (range) await Plotly.relayout(el, {'xaxis.range': range.slice()});
  await Plotly.relayout(el, dates(el, figure, D.events[id].days));
  const labels = figure.data.flatMap((t, i) => t.meta === 'label' ? [i] : []);  // on a phone the legend names the lines
  if (labels.length) await Plotly.restyle(el, {'textfont.color': labels.map(i => phone(el) ? 'rgba(0,0,0,0)' : figure.data[i].textfont.color)}, labels);
}
async function drawEvent(el) {
  if (el.dataset.drawn) return;
  el.dataset.drawn = 1;
  const [id, group, at] = el.dataset.at.split('|'), {data, layout} = structuredClone(D.events[id][group][at]);
  await draw(el, data, layout);
  await fit(el);
  el.on('plotly_relayout', async e => {  // zoom one chart, and every chart of the stretch follows
    if (zooming || !Object.keys(e).some(k => k.startsWith('xaxis.range') || k === 'xaxis.autorange')) return;
    zooming = true;
    try { for (const other of $$('.plot[data-drawn]', el.closest('.stretch'))) await fit(other, el.layout.xaxis.range); } finally { zooming = false; }
  });
}
async function drawOpen(section) {
  for (const group of $$('details.group[open]', section)) for (const el of $$('.plot', group)) await drawEvent(el);
}
async function show(id, jump) {
  for (const s of $$('.stretch')) s.hidden = s.id !== 's-' + id;
  for (const b of $$('#chips button')) b.setAttribute('aria-pressed', b.dataset.go === id);
  if (jump) $('#chips').scrollIntoView({block: 'start'});
  await drawOpen($('#s-' + id));
}

// --- the whole history on the chosen scale
function path(r, cash, k) {
  let v = 1, high = 1;
  const grown = [], under = [];
  for (let i = 0; i < r.length; i++) {
    v *= 1 + cash[i] + k * (r[i] - cash[i]); high = Math.max(high, v);
    grown.push(+v.toFixed(5)); under.push(+((v / high - 1) * 100).toFixed(3));
  }
  return [grown, under];
}
const NAMES = {book: ['底仓', '#000000', 2.2], sixty_forty: ['60/40', '#D55E00', 1.6], spy: ['SPY 买入持有', '#0072B2', 1.4]};
async function history(scale) {
  const el = $('#history'), s = D.streams, traces = [], low = {};
  for (const [key, [name, color, width]] of Object.entries(NAMES)) {
    const [grown, under] = path(s[key], s.cash, D.scales[scale].k[key]);
    low[key] = Math.min(...under);
    const line = {color, width};
    traces.push({x: s.date, y: grown, name, legendgroup: key, line, mode: 'lines', hovertemplate: name + ' %{y:.3f}<extra></extra>'});
    traces.push({x: s.date, y: under, name, legendgroup: key, showlegend: false, line, mode: 'lines', yaxis: 'y2', hovertemplate: name + ' %{y:.1f}%<extra></extra>'});
  }
  traces.push({x: s.date, y: path(s.cash, s.cash, 1)[0], name: '现金', line: {color: '#9a9a9a', width: 1.2, dash: 'dot'}, mode: 'lines', hovertemplate: '现金 %{y:.3f}<extra></extra>'});
  const bands = D.stretches.map(([, a, b]) => ({type: 'rect', yref: 'paper', y0: 0, y1: 1, x0: a, x1: b, fillcolor: '#fca5a5', opacity: .45, line: {width: 0}, layer: 'below'}));
  const split = {type: 'line', yref: 'paper', y0: 0, y1: 1, x0: '2022-01-01', x1: '2022-01-01', line: {color: '#6b7280', width: 1, dash: 'dash'}};
  await draw(el, traces, {
    height: 560, margin: {l: 56, r: 14, t: 36, b: 34}, hovermode: 'x', dragmode: phone(el) ? false : 'zoom',
    font: {family: 'system-ui,-apple-system,"PingFang SC",sans-serif', size: 12, color: '#1f2937'}, paper_bgcolor: '#fff', plot_bgcolor: '#fff',
    legend: {orientation: 'h', x: 0, y: 1, yanchor: 'bottom'}, shapes: [...bands, split],
    xaxis: {type: 'date', anchor: 'y2', gridcolor: '#f1f5f9', hoverformat: '%Y-%m-%d'},
    yaxis: {type: 'log', domain: [.4, 1], tickvals: [.5, .6, .8, 1, 1.25, 1.5, 2, 3, 4, 6, 8], gridcolor: '#e7e7e7', title: {text: '1 元变成多少（对数刻度）', font: {size: 11}}},
    yaxis2: {domain: [0, .34], ticksuffix: '%', gridcolor: '#e7e7e7', title: {text: '离前高（普通刻度）', font: {size: 11}}},
  });
  el.dataset.low = JSON.stringify(low);
  $('#scale-note').textContent = D.scales[scale].note;
  $('#scale-table').innerHTML = D.scales[scale].table;
  for (const b of $$('#scales button')) b.setAttribute('aria-pressed', b.dataset.scale === scale);
}

async function start() {
  const [lib, data] = await Promise.all([inflate(PLOTLY), inflate(DATA)]);
  const script = document.createElement('script');
  script.textContent = lib; document.head.append(script);
  D = JSON.parse(data);
  for (const el of $$('.plot[data-fig]')) {
    const {data: traces, layout} = D.figures[el.dataset.fig];
    await draw(el, traces, {...layout, dragmode: phone(el) ? false : 'zoom'});
  }
  await history('maxdd');
  for (const b of $$('#scales button')) b.onclick = () => history(b.dataset.scale);
  for (const b of $$('[data-go]')) b.onclick = e => { e.preventDefault(); show(b.dataset.go, b.tagName === 'A'); };
  for (const g of $$('details.group')) g.ontoggle = () => { if (g.open && D) drawOpen(g.closest('.stretch')); };
  await show(D.stretches[0][0], false);
  let waiting;
  addEventListener('resize', () => { clearTimeout(waiting); waiting = setTimeout(async () => { for (const el of $$('.stretch:not([hidden]) .plot[data-drawn]')) await fit(el); }, 150); });
  document.body.dataset.ready = 1;
}
start().catch(err => { for (const el of $$('.plot')) el.textContent = '这张图需要 2023 年以后的浏览器（' + err + '）。同一文件夹里有静态图片。'; });
"""


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--runs-dir", type=Path, required=True)
    out = HERE / "episodes.html"
    out.write_text(build(ap.parse_args().runs_dir), encoding="utf-8")
    print(f"{out.name}: {out.stat().st_size / 1024:,.0f} KB")
