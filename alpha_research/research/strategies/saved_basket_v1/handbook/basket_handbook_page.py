"""The words and charts of the handbook of the saved basket (G307). The page is Chinese; code is English.

Every number in a sentence comes from ``numbers.json`` (``n``), except the model ids, the years, the 10% the curves are
drawn at, the publication lags typed in ``LAGS`` (read from the runs' own stage data) and what the cards say of a record. Every sentence that says one
thing is higher, lower, better or worse than another stands behind ``claim``, so that it breaks when the number turns.
"""

from __future__ import annotations

import html

import pandas as pd
import plotly.graph_objects as go
import yaml
from plotly.subplots import make_subplots

from knowledge.shared import page_look
from knowledge.shared.book_chart import BookSpec, book_chart, books_table, plotly_script
from knowledge.shared.guards.fair_book import rival_line

ORANGE, BLUE, INK, GREY = "#f47230", "#257de0", "#1f2937", "#8c8c8c"
TITLE = "存下来最好的篮子：说明书"

SHORT = {
    "IDEA-070.long": "070 动量停一停",
    "IDEA-016.long": "016 央行的钱变多变少",
    "IDEA-017.long": "017 公司债贵了就买股票",
    "IDEA-049.ls": "049 国债的持有收益",
    "IDEA-049.long": "049 国债的持有收益",
    "IDEA-051.ls": "051 美元走弱买海外",
    "IDEA-051.long": "051 美元走弱买海外",
    "IDEA-086": "086 股票带开关的 60/40",
}
COLOR = {
    "070": "#257de0",
    "016": "#f47230",
    "017": "#1a9e73",
    "049": "#7a5ac8",
    "051": "#c99700",
    "086": "#d0393a",
}
BOOKS = ("saved", "buy_only", "sixty", "spy")
BOOK_WORDS = {
    "saved": "照存的篮子",
    "buy_only": "只买不卖",
    "sixty": "60/40",
    "spy": "标普 500",
    "m010": "旧底仓",
}

# who pays, why it lasts, when it stops: the research lead's words (plan, section 5), corrected and completed from the
# strategies' own cards, specs, reports and saved holdings after the second person's read (2026-12-28)
CARDS = (
    (
        "070",
        "070 动量停一停",
        True,
        "买 77 只股票基金里过去一年最强的三分之一；上个月强的没赢过弱的，就停一停。停的时候卖不干净，手里平均还留着两成多。",
        "反应慢、涨一点就先卖的人。",
        "消息传得慢，后来的人又追着买。",
        "强弱换得很快的时候；熊市刚过、行情突然反弹的时候。",
        "检验达标（2026-12-22）。可是第二天复查发现，停一停这个开关没带来好处：和一直拿着的动量一样。只买不卖的这本账自己也不强，大半跟着股市走。不用卖空。你说过新底仓先不放它（DX213）。",
    ),
    (
        "016",
        "016 央行的钱变多变少",
        False,
        "银行的准备金比银行的资产长得快，就把六只基金（美股大小盘、海外、新兴市场、两只国债）各买六分之一；不然全放现金。",
        "只看央行总数变没变的人，总数不动他们以为没事，其实钱在变紧。",
        "要两组数放在一起算才看得见。",
        "央行重新扩表的时候；加息主导行情的时候；财政部的存款大进大出的时候。",
        "不达标（2026-11-05）：没赢过六只平均拿，效果也主要在前半段。不用卖空。",
    ),
    (
        "017",
        "017 公司债贵了就买股票",
        False,
        "看两样东西各自在过去十年里算不算贵：公司债（比国债多给的利息越少越贵）和股票（美国非金融公司的股票总市值比上 GDP）。公司债更贵就拿标普 500，股票更贵就拿两只公司债基金。",
        "保险、养老金、指数基金，利差再窄也得买公司债。",
        "规定管着，他们不能换成股票。",
        "衰退里股票跌得比公司债多；央行自己买公司债。",
        "不达标（2026-11-09）：它说该买谁，和后来谁涨得多对不上。原来的账还有个毛病：两只公司债基金分数总是一样，打平就谁也不买；12 月 27 日改正了，现在打平就各买一半，三分之二的日子拿公司债，三分之一的日子拿标普。不用卖空。",
    ),
    (
        "049",
        "049 国债的持有收益",
        None,
        "五只长短不同的国债基金，各看两样：比三个月国库券多给的利息，加上放久了期限变短带来的涨价。两样加起来按风险算，高的多拿，是负的就卖空。只买不卖的那版：是正的几只平均拿。",
        "想长期借固定利率的人，多付一点给愿意担利率风险的人。",
        "利率和通胀突然上来的风险总得有人担，担的人要收钱。",
        "通胀突然上来；央行大买国债；股票国债一起跌。",
        "按时间看的这一版达标（2026-10-28）；几只之间比高低的那一版不达标。照存的样子有时要卖空国债基金，现在的规矩不许；只买不卖的那版不用。",
    ),
    (
        "051",
        "051 美元走弱买海外",
        False,
        "美元过去三个月在跌，就买海外股票和新兴市场债；在涨就卖空它们。",
        "借了美元的海外企业和银行，美元一涨他们就得赶紧减仓。",
        "美元涨跌很慢，一走就是很久；很多用美元算账的人又把汇率当噪音。",
        "美国自己出坏消息，美元和全球股市一起跌的时候；加息的时候。",
        "不达标（2026-11-08）：美元跌不跌，和这些基金后来涨不涨几乎没关系。原来的账还把美元指数早看了几天，12 月 24 日改正了，这里用的是改正后的。照存的样子要卖空，现在的规矩不许；只买不卖的那版不用。",
    ),
    (
        "086",
        "086 股票带开关的 60/40",
        False,
        "债券四成不动；股票看走势放，走势越好放得越多，最多六成，转坏就减，最少是零，其余放现金。",
        "慢跌里卖得太晚的人；代价是行情来回折腾的时候反复吃小亏。",
        "跌得慢的时候，大家总是卖得晚，对冲的人照规矩卖、不看价钱，所以慢跌会接着跌。",
        "几天就跌完的急跌；跌完马上弹回来；股票国债一起跌。",
        "不达标（2026-12-11）：坏月份里比 60/40 少亏一点，可是差得不够大，分不清是不是运气。不用卖空。",
    ),
)

# publication lags, read from the runs' own stage data (the day a value is used on, after its reference date)
LAGS = (
    "016：银行准备金（WRESBAL）用参照日后 2 天的数（周四放假的那几周其实早了一个交易日，12 月 23 日以后按每周发布日算，存好的结果没有重跑），银行总资产（TLAACBW027SBOG）10 天后，国库券利率（DTB3）1 天后。",
    "017：公司债利差（BAA10Y）1 天后；股市总值（NCBEILQ027S）170 天后，GDP 120 天后（做那几次检验时的规矩，12 月 21 日以后改成 177 和 121）。",
    "049：三个月到三十年的五个国债收益率（DTB3、DGS2、DGS5、DGS10、DGS30）1 天后。这个 1 天靠财政部自己当天发布；照着真做、从 FRED 读，要晚一个交易日。",
    "051：原来的账把美元指数（DTWEXBGS）按 1 天后用，早了几天；改正后的账按美联储每周发布的时间：一周的数，下周二收盘才能用。",
)

#: how the volatility of a basket is measured here, for the note under the shared chart
HOW_MEASURED = "把错开的那半天也算进去了"

#: what each strategy's own trades were charged, read from the runs' own settings (``signal_eval.json``,
#: ``condition_eval.json``)
COSTS = "各条自己的买卖都扣了成本，用的是它那次检验的算法：016、017、049、051 每次买卖扣万分之五，070 按每只基金量出来的成本扣，086 扣 IBKR 的手续费再加万分之五。"


# text columns read from the left
EXTRA_CSS = (
    ".tw.words td,.tw.books td{text-align:left;white-space:normal}.tw.words th,.tw.books th{text-align:left}"
    ".tw.col2 td:nth-child(2){text-align:left;white-space:normal;min-width:9em}.tw.col2 th:nth-child(2){text-align:left}"
    "@media(max-width:600px){.tw.books td:first-child,.bc-scroll .bc-table td:first-child{min-width:9em}"
    ".tw.books td:nth-child(n+2){min-width:7em}.tw.col2 th:nth-child(n+3){min-width:4.5em}}"
)

#: how "times the capital" is counted all over the page: the way the limit of the whole account counts
COUNTED = "买的加卖的；几条策略里有的买、有的卖空同一只基金，先互相抵掉；现金基金不算"


def esc(x) -> str:
    return html.escape(str(x))


def nm(x: float, d: int = 2) -> str:
    return f"{x:.{d}f}".replace("-", "−")


def pc(x: float, d: int = 1) -> str:
    return f"{100 * x:.{d}f}%".replace("-", "−")


def sg(x: float, d: int = 1) -> str:
    """A part of a fall or of a year, in points of the capital."""
    return f"{100 * x:+.{d}f}".replace("-", "−")


def day(x) -> str:
    return str(x)[:10]


def table(head, rows, cap: str = "", also: str = "") -> str:
    top = "".join(f"<th>{h}</th>" for h in head)
    body = "".join(
        "<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows
    )
    said = f"<p class='cap'>{cap}</p>" if cap else ""
    return (
        f"{said}<div class='tw{' ' + also if also else ''}'><table><thead><tr>{top}</tr></thead>"
        f"<tbody>{body}</tbody></table></div>"
    )


def two(how: str, means: str) -> str:
    return (
        f"<p class='how'><b>怎么看</b>　{how}</p><p class='means'><b>说明什么</b>　{means}</p>"
    )


class Page:
    def __init__(self, n: dict, s, b) -> None:
        self.n, self.s, self.b = n, s, b
        self.claim = b.hb.claim
        self.figures = 0
        self.tables = 0
        self.s1 = n["s1_summary"]["table"]
        self.w = n["window"]

    def tab(self, title: str) -> str:
        self.tables += 1
        return f"表 {self.tables}　{title}"

    def tab_number(self) -> str:
        self.tables += 1
        return f"表 {self.tables}"

    def stamp(self) -> str:
        return f"重读存好的结果，不是新回测。{self.n['made_on']} 做，数据到 {self.w['last']}。"

    def chart(
        self,
        title: str,
        fig: go.Figure,
        how: str,
        means: str,
        height: int,
        note: str = "",
        top: int = 10,
    ) -> str:
        self.figures += 1
        fig.update_layout(
            template="plotly_white",
            height=height,
            font=dict(family=page_look.FONT, size=13, color=page_look.INK),
            margin=dict(l=8, r=10, t=top, b=8),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        fig.update_xaxes(automargin=True)
        fig.update_yaxes(automargin=True)
        inner = fig.to_html(
            full_html=False,
            include_plotlyjs=False,
            div_id=f"g{self.figures}",
            config=dict(
                displaylogo=False,
                responsive=True,
                displayModeBar=False,
                showSendToCloud=False,
            ),
        )
        return (
            f"<figure><figcaption><b>图 {self.figures}　{title}</b><span>{note}{self.stamp()}</span></figcaption>"
            f"{inner}</figure>{two(how, means)}"
        )

    # 1 -----------------------------------------------------------------------------------------------------------------

    def first(self, second: str) -> str:
        n, s1 = self.n, self.s1
        s8, s9 = n["s8_how_sure"], n["s9_with_sixty"]
        sm = n["s1_summary"]
        sv, bo, sx, sp, old = (
            s1[k] for k in ("saved", "buy_only", "sixty", "spy", "m010")
        )
        y20, w20 = n["s2_by_year"]["years"]["2020"], s8["without_years"]["2020"]
        w17 = s8["without_years"]["2017"]
        late = s8["spans"]["2022_2025"]
        falls = n["s6_falls"]["falls"]["saved"]
        ex = n["s3_holdings"]["exposure"]
        loan = n["s11_loan"]
        after = sm["sharpe_after_loan"]
        ahead = n["s2_by_year"]["ahead"]["saved"]
        five = n["s6_falls"]["the_month"]["2018-02"]
        on = ex["saved"]["on"]["2018-02-05"]
        usual = ex["saved"]["columns"]["held"]["mean"]
        crowded = ex["saved"]["crowded"]
        both = s8["without_years"]["2017_2020"]
        with_spy = {v: x["half_with_spy"] for v, x in s9["versions"].items()}
        gap_err = s8["gap_one_error"]["saved"]["sixty"]
        sizing = n["s3_holdings"]["strategies"]["saved"]["IDEA-016.long"]
        bottom = next(
            f
            for f in n["s6_falls"]["falls"]["buy_only"]
            if day(f["first"]) == "2021-11-10"
        )
        f1, f2 = falls[0], falls[1]
        gap_buy = sx["sharpe"] - bo["sharpe"]
        gap_buy_err = s8["gap_one_error"]["buy_only"]["sixty"]
        self.claim(abs(sv["sharpe"] - sx["sharpe"]) < gap_err / 4, "照存的和 60/40 打平")
        self.claim(0.02 < gap_buy < gap_buy_err, "只买不卖的比 60/40 低一点，在一次误差以内")
        self.claim(
            abs(late["saved"]) < 0.05 and late["buy_only"] < -0.1,
            "2022 年以后照存的跟放现金差不多，只买不卖的不如放现金",
        )
        self.claim(
            crowded["in_a_row"]
            and crowded["first"] <= f1["first"] <= ex["saved"]["day_of_most"]
            and ex["saved"]["day_of_most"] <= crowded["last"] <= f1["bottom"]
            and 25
            < (pd.Timestamp(crowded["last"]) - pd.Timestamp(crowded["first"])).days
            < 31,
            "最深的一跌碰上拿得最多的四个星期",
        )
        head = "这个篮子和 60/40 打平；换成不用卖空的版本，还低一点。2022 年以后，照你存的样子跟放现金差不多，不卖空的版本不如放现金。照你存的样子，最深的那一跌，正好碰上它拿得最多的那四个星期。"
        self.claim(
            all(
                {k[5:8] for k in x} == {"070", "049", "086"}
                for x in n["s12_sources"]["whole_shares_replayed"].values()
            ),
            "只买整股的只有 070、049、086 三条",
        )
        there = sm["basket_page"]
        page_said = there["table"]
        rows = [
            ["夏普"] + [nm(s1[k]["sharpe"]) for k in (*BOOKS, "m010")],
            ["夏普，小账户只买整股"]
            + [
                nm(sm["whole_shares_sharpe"]["saved"]),
                nm(sm["whole_shares_sharpe"]["buy_only"]),
                "—",
                "—",
                "—",
            ],
            ["平均每年赚（超过现金利息）"] + [pc(s1[k]["a_year"]) for k in (*BOOKS, "m010")],
            ["最深的跌"] + [pc(s1[k]["max_dd"]) for k in (*BOOKS, "m010")],
            ["最差的一个月"] + [pc(s1[k]["worst_month"]) for k in (*BOOKS, "m010")],
            ["beta，对真实的标普"] + [nm(s1[k]["beta_real"]) for k in (*BOOKS, "m010")],
            ["beta，对放到 10% 波动的标普"]
            + [nm(s1[k]["beta_at_10"]) for k in (*BOOKS, "m010")],
            ["扣借款利息后的夏普（短国债基金 SHY 也算借来买的）"]
            + [
                nm(after["saved"]["with_shy"]),
                nm(after["buy_only"]["with_shy"]),
                nm(s9["sixty"]["sharpe_after_loan"]["with_shy"]),
                "不用借",
                "—",
            ],
            ["扣借款利息后的夏普（SHY 当现金，不算）"]
            + [
                nm(after["saved"]["without_shy"]),
                nm(after["buy_only"]["without_shy"]),
                nm(s9["sixty"]["sharpe_after_loan"]["without_shy"]),
                "不用借",
                "—",
            ],
            ["存篮子那页写的夏普"] + [nm(page_said[k]["sharpe"]) for k in BOOKS] + ["—"],
            ["存篮子那页写的最深的跌"] + [pc(page_said[k]["max_dd"]) for k in BOOKS] + ["—"],
        ]
        t = table(
            ["", "照存的篮子", "只买不卖", "60/40", "标普 500", "旧底仓"],
            rows,
            cap=self.tab("同样 10% 波动、同样的日子，五本账放在一起"),
            also="wide",
        )
        how = (
            f"每一本账都放大或缩小到一年 10% 的波动，扣掉现金利息，再比。夏普：每冒一份风险赚多少。平均每年赚是按复利算的，夏普用的是每天涨跌的简单平均，所以两行差一点。"
            f"beta：标普涨 1%，这本账跟着涨多少；一个对真实的标普，一个对放到 10% 波动的标普。"
            f"借钱买基金，要比现金利息多付 {pc(loan['spread'])} 一年，这就是“扣借款利息后”。“小账户只买整股”只有 070、049、086 三条这样重走过，另外三条还是纸面的。“—”是这一页没有算。"
        )
        means = (
            f"照存的样子是 {nm(sv['sharpe'])}，60/40 是 {nm(sx['sharpe'])}，差 {nm(sv['sharpe'] - sx['sharpe'], 3)}；这个差的一次正常误差是 {nm(gap_err)}，所以分不出谁好。"
            f"只买不卖是 {nm(bo['sharpe'])}；扣完利息是 {nm(after['buy_only']['with_shy'])} 到 {nm(after['buy_only']['without_shy'])}，比 60/40 和标普都低。"
            f"表里的旧底仓 {nm(sm['old_base_book']['held_at_one_multiple'])} 是按记录、一直放同一个倍数算的；存篮子那页上叫“现有池子”的那一行是 {nm(sm['old_base_book']['resized_each_month_as_the_pool_line'])}，"
            "那是每个月按过去三年重新调大小算的。两个都是旧底仓。"
        )
        self.claim(
            after["buy_only"]["without_shy"]
            < s9["sixty"]["sharpe_after_loan"]["without_shy"]
            and after["buy_only"]["without_shy"] < sp["sharpe"],
            "扣完利息比 60/40 和标普都低",
        )
        old_page = sm["old_page_when_kept"]
        swings, whole = there["swings"], there["whole_shares_sharpe"]
        self.claim(
            swings["saved"] > 0.105
            and page_said["saved"]["sharpe"] > sv["sharpe"]
            and page_said["saved"]["max_dd"] < sv["max_dd"],
            "存篮子那页把照存的篮子量小了",
        )
        self.claim(
            abs(swings["buy_only"] - 0.10) < 0.002
            and page_said["sixty"]["sharpe"] == sx["sharpe"]
            and page_said["spy"]["sharpe"] == sp["sharpe"],
            "只买不卖差得少，60/40 和标普两页一样",
        )
        old = (
            "<p><b>和存篮子那页对不上，有两个原因。</b>一是量波动的办法。那页量 60/40，是直接看每天的涨跌；量篮子，是先看每条策略每天抖多少，再按它们每个月一起动的程度合起来。"
            f"两种办法不一样，照存的篮子就被量小了：那页以为它一年抖 10%，按每天的涨跌量、把错开的那半天也算进去（第 12 节），是 {pc(swings['saved'])}。所以那页写夏普 {nm(page_said['saved']['sharpe'])}、最深跌 {pc(page_said['saved']['max_dd'])}，"
            f"这里是 {nm(sv['sharpe'])} 和 {pc(sv['max_dd'])}；小账户只买整股，那页是 {nm(whole['saved'])}，这里是 {nm(sm['whole_shares_sharpe']['saved'])}。只买不卖那一版差得少，那页 {nm(page_said['buy_only']['sharpe'])}，这里 {nm(bo['sharpe'])}。"
            "这一页所有的账都用同一种办法量（算法在第 12 节）。</p>"
            f"<p class='small'>二是旧曲线。你 12 月 27 日存它的时候，那页写的是夏普 {nm(old_page['paper'])}（小账户只买整股 {nm(old_page['whole_shares'])}）、最深跌 {pc(old_page['max_dd'])}。"
            "那时 017 的两只公司债基金分数打平就谁也不买，而它们一直打平；现在两页都用改正后的曲线。</p>"
        )
        self.claim(
            y20["saved"] > y20["sixty"]
            and w20["saved"] < w20["sixty"]
            and w20["saved"] < w20["spy"],
            "去掉 2020 年就落后",
        )
        self.claim(
            abs(w17["saved"] - w17["sixty"]) < gap_err / 4
            and w20["saved"] - w20["sixty"] < 2 * (w17["saved"] - w17["sixty"]),
            "去掉 2017 年还是差不多，主要靠的是 2020 年",
        )
        self.claim(
            both["saved"] < both["sixty"] and both["saved"] < both["spy"],
            "两年都去掉就落后",
        )
        self.claim(
            late["saved"] < late["spy"] and late["buy_only"] < late["sixty"],
            "2022 以后落后",
        )
        self.claim(f1["depth"] < 0 and f2["depth"] < 0, "两次最深的跌是跌")
        self.claim(
            f1["by_strategy"]["IDEA-016.long"] == min(f1["by_strategy"].values()),
            "2018 年 2 月亏得最多的是 016",
        )
        self.claim(
            f2["by_strategy"]["IDEA-049.ls"] == min(f2["by_strategy"].values()),
            "2020 年 3 月亏得最多的是 049",
        )
        self.claim(
            sizing["size_in_2018-02"] > sizing["size_median"]
            and on["held"] > loan["limit"]
            and sizing["gross_on_2018-02-05"] - sizing["gross_mean"]
            > (on["held"] - usual) / 2,
            "2018 年 2 月放得比平常大，超过上限，多出来的一大半是 016",
        )
        m20 = n["s5_each_year"]["saved"]["months_of_2020"]
        quarter = ("2020-01", "2020-02", "2020-03")
        self.claim(
            all(m20[m]["IDEA-016.long"] == 0 for m in quarter)
            and m20["2020-04"]["IDEA-016.long"] > 0,
            "016 四月才买回",
        )
        self.claim(
            m20["2020-02"]["IDEA-051.ls"] > 0
            and m20["2020-03"]["IDEA-051.ls"] > 0
            and sum(m20[m]["IDEA-049.ls"] for m in quarter) > 0,
            "051 和 049 在一季度赚",
        )
        part = lambda f, k: nm(-100 * f["by_strategy"][k], 1)  # noqa: E731
        loan_sixty = s9["sixty"]["sharpe_after_loan"]
        self.claim(
            all(
                after[v][how] < loan_sixty[how]
                for v in ("saved", "buy_only")
                for how in ("with_shy", "without_shy")
            ),
            "扣掉借款利息两版都比 60/40 低",
        )
        points = [
            f"和 60/40 打平。夏普（每冒一份风险赚多少）照存是 {nm(sv['sharpe'])}，60/40 是 {nm(sx['sharpe'])}；这个差的一次正常误差是 {nm(gap_err)}，所以分不出谁好。"
            f"只买不卖是 {nm(bo['sharpe'])}，低一点，也在误差以内。要借钱才能放到这么大：扣掉借款利息，照存是 {nm(after['saved']['with_shy'])} 到 {nm(after['saved']['without_shy'])}，"
            f"只买不卖是 {nm(after['buy_only']['with_shy'])} 到 {nm(after['buy_only']['without_shy'])}，都比 60/40 的 {nm(loan_sixty['with_shy'])} 低。",
            f"能打平，主要靠 2020 年。这一年照存的篮子赚了 {pc(y20['saved'], 0)}（60/40 是 {pc(y20['sixty'], 0)}）：051 在二三月靠做空赚钱，049 在一季度靠国债赚钱，016 从四月起重新买进股票基金和国债基金。"
            f"去掉 2020 年，它是 {nm(w20['saved'])}，60/40 是 {nm(w20['sixty'])}，标普是 {nm(w20['spy'])}。只去掉 2017 年，还是差不多（{nm(w17['saved'])}、{nm(w17['sixty'])}、{nm(w17['spy'])}）；"
            f"两年都去掉是 {nm(both['saved'])}、{nm(both['sixty'])}、{nm(both['spy'])}。"
            f"{n['s2_by_year']['count']} 个日历年里，它有 {ahead['sixty']} 年赢过 60/40，{ahead['spy']} 年赢过标普。",
            f"2022 年以后，照存的跟放现金差不多，只买不卖的不如放现金。2022 年到 {self.w['last']}，夏普照存 {nm(late['saved'])}，只买不卖 {nm(late['buy_only'])}，60/40 {nm(late['sixty'])}，标普 {nm(late['spy'])}。"
            f"只买不卖那一版从 {day(bottom['first'])} 跌到 {day(bottom['bottom'])}，跌了 {pc(-bottom['depth'])}，到数据结束还没回到原来的高点；其中 049 占了 {part(bottom, 'IDEA-049.long')} 个点。"
            "那一段股票和国债一起跌，只买不卖这一版里没有一条赚钱。",
            f"照存的样子，最深的两次跌都很快：{day(f1['first'])} 到 {day(f1['bottom'])}，{f1['sessions']} 个交易日跌 {pc(-f1['depth'])}（同样 10% 波动的标普跌 {pc(-f1['over_the_same_days']['spy'])}）；"
            f"{day(f2['first'])} 到 {day(f2['bottom'])}，{f2['sessions']} 个交易日跌 {pc(-f2['depth'])}。2018 年那一次，篮子正拿着很多东西：2018-02-05 是本金的 {nm(on['held'])} 倍（怎么数见第 3 节；股票买的减卖的 {nm(on['shares'])} 倍），"
            f"平时平均 {nm(usual)} 倍，我们整本账的上限是 {nm(loan['limit'], 1)} 倍。比平时多出来的 {nm(on['held'] - usual)} 倍里，016 一条占 {nm(sizing['gross_on_2018-02-05'] - sizing['gross_mean'])} 倍："
            f"工具给过去三年不怎么抖的策略更多的钱，016 那三年 {pc(1 - five['share_of_past_days_with_a_return']['IDEA-016.long'], 0)} 的日子什么也没拿，看起来很稳。"
            f"亏的 {pc(-f1['depth'])} 里，016 占 {part(f1, 'IDEA-016.long')} 个点。2020 年 3 月则是 049 占 {part(f2, 'IDEA-049.ls')} 个点。",
            f"它的好处是跟股市走得不一样。按月看，和标普的相关是 {nm(sv['corr_spy_monthly'])}，只买不卖那一版 {nm(bo['corr_spy_monthly'])}；60/40 是 {nm(sx['corr_spy_monthly'])}。"
            f"和标普各放一半，夏普是 {nm(with_spy['saved']['sharpe'])}，篮子单独是 {nm(sv['sharpe'])}，标普单独是 {nm(sp['sharpe'])}（只买不卖那一版：各放一半 {nm(with_spy['buy_only']['sharpe'])}，单独 {nm(bo['sharpe'])}）。"
            f"但它是 {s8['mixes_looked_at']} 个组合里最好的一个，这些数都要打折扣。",
        ]
        self.claim(
            with_spy["saved"]["sharpe"] > sv["sharpe"] > sp["sharpe"]
            and with_spy["buy_only"]["sharpe"] > bo["sharpe"]
            and sv["corr_spy_monthly"]
            < bo["corr_spy_monthly"]
            < sx["corr_spy_monthly"],
            "和股市走得不一样，各放一半更好",
        )
        self.claim(all(v <= 0 for v in bottom["by_strategy"].values()), "只买那版没有一条赚钱")
        items = "".join(f"<li>{p}</li>" for p in points)
        chosen = (
            "<p>先说一句：这一页的数是事后挑出来的，挑了两次（六条策略是看着这些年挑的，篮子又是从 "
            f"{s8['mixes_looked_at']} 个组合里挑最好的），所以篮子的成绩多半偏好看。这里没有一个是没见过的数据上的检验。</p>"
        )
        self.claim(all(x["above_1.5"] > 0.25 for x in ex.values()), "两版都常常超过上限")
        explain = (
            "<p>先认两个名字。<b>照存</b>是你存的那个样子：049 和 051 两条有时要卖空，按现在的规矩（基金只买不卖）做不了。"
            "<b>只买不卖</b>是同一个篮子，这两条换成不卖空的版本。"
            f"两版放到 10% 波动，都常常超过我们整本账 {nm(loan['limit'], 1)} 倍的上限（照存 {pc(ex['saved']['above_1.5'], 0)} 的日子，只买不卖 {pc(ex['buy_only']['above_1.5'], 0)}），所以原样都还不能做。"
            "<b>一次正常的误差</b>是换一段运气，这个数常见会偏多少；差别比它小，就分不出谁好。</p>"
        )
        return (
            f"<h2 id='s1'>1. 先说结论</h2>{chosen}<p class='lead'>{head}</p>{explain}<p class='small'>{second}</p>"
            f"<ol>{items}</ol>{t}{two(how, means)}{old}"
        )

    # 2 -----------------------------------------------------------------------------------------------------------------

    def same_risk(self) -> str:
        n, cur = self.n, self.s.curves
        cash = self.s.cash
        specs = {
            "M-256": BookSpec(
                "M-256 存下来最好的篮子：六条策略",
                "六条策略按大小配在一起，照存的样子（两条要卖空）",
                ORANGE,
                main=True,
                holds="股票、国债、公司债基金，现金；有卖空",
                differs="主账",
                vol_times=n["s1_summary"]["vol_times"]["saved"],
                vol_how=HOW_MEASURED,
            ),
            "M-257": BookSpec(
                "M-257 同一个篮子，只买不卖",
                "049 和 051 换成只买不卖的版本，其余不变",
                BLUE,
                holds="股票、国债、公司债基金，现金",
                differs="没有卖空",
                vol_times=n["s1_summary"]["vol_times"]["buy_only"],
                vol_how=HOW_MEASURED,
            ),
            "M-001": BookSpec(
                "M-001 60/40 股债（SPY 60% + IEF 40%）",
                "一直拿六成股票（SPY）和四成国债（IEF，七到十年期）",
                INK,
                dash="dash",
                holds="SPY、IEF",
                differs="没有挑策略",
            ),
            "M-002": BookSpec(
                "M-002 SPY 买入持有（标普 500）",
                "只拿标普 500 基金，不调仓",
                GREY,
                holds="SPY",
                differs="只有股票，只作参照",
            ),
        }
        cols = dict(zip(specs, BOOKS))
        returns = pd.DataFrame({k: cur[v] + cash for k, v in cols.items()})
        frag = book_chart(
            returns,
            specs,
            cash=cash,
            same_vol="only",
            element_id="bc1",
            fig_label="图 " + str(self.figures + 1),
            table_label="表 " + str(self.tables + 1),
            caption="同样 10% 波动，照存的篮子和 60/40 终点差不多，路上不一样；只买不卖落在后面",
        )
        self.figures += 1
        self.tables += 1
        grew = (1 + cur).prod()
        self.claim(
            abs(grew["saved"] / grew["sixty"] - 1) < 0.05
            and grew["buy_only"] < 0.95 * grew["sixty"],
            "照存和 60/40 终点差不多，只买落后",
        )
        # months, not days: a day of the basket holds two half days of other dates, so its days alone look too calm
        month = cur.index.to_period("M")
        by_month = (1 + cur[["saved", "sixty"]]).groupby(month).prod() - 1
        by_month.index = pd.DatetimeIndex(cur.index.to_series().groupby(month).last())
        line = rival_line(
            by_month["saved"],
            by_month["sixty"],
            who="M-001 60/40 股债（SPY 60%、IEF 40%）",
            why="最常见、谁都能照着做的简单组合",
            cost="各条策略自己的买卖都扣了成本，调大小的小买卖（篮子每月调各条，六四每天拉回）两边都没有收",
            rival_cost="各条策略自己的买卖都扣了成本，调大小的小买卖（篮子每月调各条，六四每天拉回）两边都没有收",
            cash="3 个月国库券利息",
            rival_cash="3 个月国库券利息",
            per_year=12,
        )
        years = n["s2_by_year"]["years"]
        words = dict(zip(BOOKS, ("照存", "只买不卖", "60/40", "标普 500")))
        first, last = (pd.Timestamp(self.w[k]) for k in ("first", "last"))
        part = {
            str(first.year): f"（{first.month} 月起）",
            str(last.year): f"（到 {last.month} 月 {last.day} 日）",
        }
        rows = [
            [y + part.get(y, "")]
            + [pc(r[k]) for k in BOOKS]
            + [words[max(BOOKS, key=lambda k: r[k])]]
            for y, r in years.items()
        ]
        ahead = n["s2_by_year"]["ahead"]
        yt = table(
            ["年", "照存", "只买不卖", "60/40", "标普 500", "这一年最高"],
            rows,
            cap=self.tab("每个日历年赚了多少（超过现金的部分，同样 10% 波动）"),
            also="short wide",
        )
        s = self.s1
        self.claim(
            abs(s["saved"]["sharpe"] - s["sixty"]["sharpe"])
            < n["s8_how_sure"]["gap_one_error"]["saved"]["sixty"] / 4,
            "照存和 60/40 打平",
        )
        lead = f"同样颠簸，照存的篮子夏普 {nm(s['saved']['sharpe'])}，和 60/40 的 {nm(s['sixty']['sharpe'])} 打平；只买不卖的 {nm(s['buy_only']['sharpe'])}，低一点。"
        self.claim(s["buy_only"]["sharpe"] < s["sixty"]["sharpe"], "只买不卖低一点")
        count = n["s2_by_year"]["count"]
        self.claim(
            all(
                0.35 * count < ahead[v][k] < count / 2 for v in ahead for k in ahead[v]
            ),
            "赢的年数不到一半",
        )
        means = (
            f"{n['s2_by_year']['count']} 个年份里（头尾两年不完整），照存的篮子赢 60/40 {ahead['saved']['sixty']} 年、赢标普 {ahead['saved']['spy']} 年；"
            f"只买不卖赢 60/40 {ahead['buy_only']['sixty']} 年、赢标普 {ahead['buy_only']['spy']} 年。赢的年数不到一半。"
        )
        return (
            f"<h2 id='s2'>2. 一样颠簸的时候，谁赚得多</h2><p class='lead'>{lead}</p>{frag}"
            f"<p class='small'>{self.stamp()}</p>{two('图 1 上面是每一块钱长成多少，下面是从高点跌了多少；可以换起始日期。四条线都已放大或缩小到一年 10% 的波动。手机上，表往左滑还有几列。', means)}"
            "<p class='small'>篮子里五条的账从开盘算到开盘，086 的账从收盘算到收盘，同一个日期的涨跌错开了半天，直接把每天的数加起来会显得比真的稳。所以量篮子的波动时，把错开的那半天也算进去（算法在第 12 节）。</p>"
            "<p class='small'>下面这一句是核对用的：两边的日子、成本、现金利息、波动一样。不一样的有两样：篮子要借钱（第 11 节），篮子是从好多个组合里挑出来的，60/40 没有挑过。里面两个百分比是按每个月的涨跌量的波动，不是收益，所以都不到 10%；起点写的是第一个月的月底。</p>"
            f"<p class='small'>{esc(line)}</p>"
            f"{yt}<div class='tw wide books'>{books_table(specs, self.tab_number())}</div>"
        )

    # 3 -----------------------------------------------------------------------------------------------------------------

    def holdings(self) -> str:
        n = self.n
        st = n["s3_holdings"]["strategies"]
        ex = n["s3_holdings"]["exposure"]
        what = {
            "070": "77 只股票基金里最强的一批",
            "016": "六只基金各六分之一，或现金",
            "017": "公司债基金，或标普 500",
            "049": "长短不同的国债基金",
            "051": "海外股票和新兴市场债",
            "086": "四成债；股票零到六成，其余现金",
        }
        rows = []
        for num in ("070", "016", "017", "049", "051", "086"):
            a = next(k for k in st["saved"] if k.startswith(f"IDEA-{num}"))
            c = next(k for k in st["buy_only"] if k.startswith(f"IDEA-{num}"))
            x, y = st["saved"][a], st["buy_only"][c]
            rows.append(
                [
                    SHORT[a],
                    what[num],
                    pc(x["share_of_days_holding"], 0),
                    f"{nm(x['size_mean'])}",
                    pc(y["share_of_days_holding"], 0),
                    f"{nm(y['size_mean'])}",
                ]
            )
        t = table(
            ["策略", "买什么", "照存：有持仓的日子", "照存：平均几倍", "只买：有持仓的日子", "只买：平均几倍"],
            rows,
            cap=self.tab("六条策略各买什么、放多大"),
            also="wide col2",
        )
        sv = ex["saved"]
        self.claim(
            sv["above_1.5"] > 0.5 and sv["columns"]["held"]["mean"] > 1.5,
            "大部分日子超过上限",
        )
        e = self.s.exposure
        fig = make_subplots(
            rows=2,
            cols=1,
            shared_xaxes=True,
            vertical_spacing=0.09,
            subplot_titles=("照存的样子", "只买不卖"),
        )
        for row, v in ((1, "saved"), (2, "buy_only")):
            f = e[v]
            for col, name, color, width in (
                ("held", "总共拿着几倍", INK, 1.3),
                ("shares", "股票（买的减卖的）", ORANGE, 1.3),
                ("treasuries", "国债（买的减卖的，不含 SHY）", BLUE, 1.0),
            ):
                fig.add_trace(
                    go.Scatter(
                        x=f.index,
                        y=f[col].round(3),
                        name=name,
                        legendgroup=col,
                        showlegend=row == 1,
                        mode="lines",
                        line=dict(color=color, width=width),
                        hovertemplate="%{y:.2f} 倍<extra>" + name + "</extra>",
                    ),
                    row=row,
                    col=1,
                )
            fig.add_hline(
                y=n["s11_loan"]["limit"],
                line=dict(color="#d0393a", dash="dash", width=1.2),
                row=row,
                col=1,
            )
            fig.add_vline(
                x="2018-02-05",
                line=dict(color="#888", dash="dot", width=1),
                row=row,
                col=1,
            )
        hi = max(e[v]["held"].max() for v in e)
        fig.add_annotation(
            x="2018-02-05",
            y=hi + 0.05,
            text="2018-02",
            showarrow=False,
            xanchor="left",
            row=1,
            col=1,
        )
        lo = min(e[v][["shares", "treasuries"]].min().min() for v in e)
        fig.update_yaxes(range=[min(lo, 0) - 0.1, hi + 0.2], title_text="本金的倍数")
        fig.update_layout(
            legend=dict(orientation="h", y=-0.08, x=0), hovermode="x unified"
        )
        how = (
            f"纵轴是这一天拿着本金的几倍。红色虚线是 {nm(n['s11_loan']['limit'], 1)} 倍，是我们整本账的上限。"
            f"黑线是总共拿着几倍，按上限自己的数法：{COUNTED}。橙线是股票，蓝线是国债（不含短国债基金 SHY），都是买的减卖的。两张图用同一个纵轴。"
        )
        bo, top = ex["buy_only"], sv["crowded"]
        self.claim(
            top["in_a_row"]
            and top["first"][:7] == "2018-01"
            and top["last"] < "2018-02-15",
            "拿得最多的是 2018 年 1 月到 2 月初，一天不落",
        )
        means = (
            f"照存的篮子平均拿本金的 {nm(sv['columns']['held']['mean'])} 倍，{pc(sv['above_1.5'], 0)} 的日子超过 {nm(n['s11_loan']['limit'], 1)} 倍；"
            f"只买不卖平均 {nm(bo['columns']['held']['mean'])} 倍，{pc(bo['above_1.5'], 0)} 的日子超过。"
            f"照存最高的一天是 {sv['day_of_most']}，{nm(sv['columns']['held']['most'])} 倍；"
            f"超过 {nm(top['level'], 0)} 倍的一共 {top['days']} 个交易日，就是 {top['first']} 到 {top['last']}，中间一天不落。"
        )
        other = n["s1_summary"]["basket_page"]["sizes_times"]
        self.claim(other["saved"] < 0.97 and 1 < other["buy_only"] < 1.02, "倍数一小一大")
        sizes = (
            "<p>大小是怎么定的：每个月，工具回头看过去三年，抖得越厉害的策略给得越少，还看几条之间是不是一起抖；"
            "最后整个篮子一起放大或缩小，让它一年波动 10%。"
            f"最后这一步，这一页用的是新的量法（第 1 节），所以照存的倍数比存篮子那页小 {pc(1 - other['saved'], 0)}，只买不卖的大 {pc(other['buy_only'] - 1, 0)}。</p>"
            "<p>它的盲点：工具只看过去三年这条策略抖不抖，不看它今天拿着多少东西。一条过去三年多半空仓的策略看起来很稳，会被放得很大。</p>"
        )
        return (
            f"<h2 id='s3'>3. 它买什么，怎么配</h2><p class='lead'>照存的篮子平均拿着本金 {nm(sv['columns']['held']['mean'])} 倍的东西，超过上限 {nm(n['s11_loan']['limit'], 1)} 倍；只买不卖平均 {nm(bo['columns']['held']['mean'])} 倍，也有 {pc(bo['above_1.5'], 0)} 的日子超过。</p>"
            f"{t}<p class='small'>“几倍”是这条策略被放到它本身的几倍，按 {self.w['months']} 个月平均；“有持仓的日子”是策略里有任何基金的日子。</p>"
            + sizes
            + self.chart("拿得最多的是 2018 年 1 月到 2 月初", fig, how, means, 580, top=30)
        )

    # 4 -----------------------------------------------------------------------------------------------------------------

    def cards(self) -> str:
        out = []
        for num, name, ok, does, who, why, stop, record in CARDS:
            mark = (
                "<span class='mark'>达标</span>"
                if ok
                else "<span class='mark no'>不达标</span>"
                if ok is False
                else "<span class='mark'>时间版达标</span>"
            )
            lines = "".join(
                f"<p><i>{label}</i>{words}</p>"
                for label, words in (("谁付钱", who), ("为什么一直有", why), ("什么时候停", stop))
                if words
            )
            out.append(
                f"<div class='card' style='border-top-color:{COLOR[num]}'><h3>{name}{mark}</h3>"
                f"{'<p>' + does + '</p>' if does else ''}{lines}<p class='ours'><i>记录</i>{record}</p></div>"
            )
        corr = self.n["s4_six"]["saved"]["corr_monthly_of_parts"]
        keys = list(corr)
        head = [""] + [k[5:8] for k in keys]
        rows = [[SHORT[a]] + [nm(corr[a][b]) for b in keys] for a in keys]
        t = table(
            head, rows, cap=self.tab("六条每个月的涨跌，相关是多少（照存的样子，按放进篮子的大小算）"), also="wide"
        )
        k = lambda a: next(x for x in keys if x[5:8] == a)  # noqa: E731
        self.claim(
            corr[k("070")][k("049")] < 0
            and corr[k("070")][k("051")] < 0
            and corr[k("070")][k("017")] > 0.5,
            "070 和 049、051 反向，和 017 同向",
        )
        means = f"070 和 017 走得最像（{nm(corr[k('070')][k('017')])}）；070 和 049（{nm(corr[k('070')][k('049')])}）、和做空的 051（{nm(corr[k('070')][k('051')])}）反着走。"
        return (
            "<h2 id='s4'>4. 六条策略：谁付钱，为什么一直有，什么时候停</h2>"
            "<p class='lead'>六条不是一回事：有几条走得很像，也有几条反着走。</p>"
            f"<div class='cards'>{''.join(out)}</div>{t}{two('1 是完全一起动，0 是互不相干，负数是反着动。', means)}"
        )

    # 5 -----------------------------------------------------------------------------------------------------------------

    def each_year(self) -> str:
        n = self.n
        by = n["s5_each_year"]["saved"]["by_year"]
        years = list(by)
        keys = list(by[years[0]])
        fig = go.Figure()
        for k in keys:
            fig.add_trace(
                go.Bar(
                    x=years,
                    y=[round(100 * by[y][k], 2) for y in years],
                    name=SHORT[k],
                    marker_color=COLOR[k[5:8]],
                    hovertemplate="%{y:.1f} 个点<extra>" + SHORT[k] + "</extra>",
                )
            )
        total = [sum(by[y].values()) for y in years]
        fig.add_trace(
            go.Scatter(
                x=years,
                y=[round(100 * v, 2) for v in total],
                name="六条加起来",
                mode="markers",
                marker=dict(color=INK, size=9, symbol="circle"),
                hovertemplate="%{y:.1f} 个点<extra>合计</extra>",
            )
        )
        fig.update_layout(
            barmode="relative", legend=dict(orientation="h", y=-0.14, x=0), bargap=0.3
        )
        fig.update_yaxes(title_text="点（超过现金，占本金）")
        fig.update_xaxes(tickangle=-60, type="category")
        best = max(range(len(years)), key=lambda i: total[i])
        worst = min(range(len(years)), key=lambda i: total[i])
        self.claim(years[best] == "2020", "最好的一年是 2020")
        grew = n["s2_by_year"]["years"]["2020"]["saved"]
        self.claim(grew > total[best] > 0, "2020 年按复利比直接相加多")
        means = (
            f"赚得最多的是 {years[best]}（六条合计 {sg(total[best])} 个点），最差的是 {years[worst]}（{sg(total[worst])} 个点）。"
            f"{years[-1]} 年只到 {self.w['last']}。"
        )
        rows = []
        for v, label in (("saved", "照存"), ("buy_only", "只买不卖")):
            for k, s in n["s5_each_year"][v]["strategies"].items():
                rows.append(
                    [
                        f"{SHORT[k]}（{label}）",
                        sg(s["part_a_year"]),
                        f"{s['worst_year']}：{sg(s['worst_year_part'])}",
                        nm(s["alone_sharpe"]),
                        pc(s["alone_max_dd"]),
                    ]
                )
        t = table(
            ["策略", "每年贡献（点）", "最差的一年（点）", "单独放到 10%：夏普", "单独放到 10%：最深跌"],
            rows,
            cap=self.tab("每条策略给篮子带来多少，单独拿又怎么样（单独拿的都调到同样 10% 波动）"),
            also="wide",
        )
        alone = n["s5_each_year"]["saved"]["strategies"]
        self.claim(
            all(
                s["alone_sharpe"] < self.s1[v]["sharpe"]
                for v in ("saved", "buy_only")
                for s in n["s5_each_year"][v]["strategies"].values()
            ),
            "单条都比不上篮子",
        )
        return (
            "<h2 id='s5'>5. 每一条每年赚了多少</h2>"
            "<p class='lead'>没有一条单独拿能比得上篮子。</p>"
            + self.chart(
                "每年的钱从哪条来",
                fig,
                f"一根柱子是一年；颜色是策略，向上是赚、向下是亏；黑点是六条加起来。这里是每天的数直接相加，不滚复利，所以和第 2 节的年表不一样：2020 年这里是 {nm(100 * total[best], 1)} 个点，那里是 {pc(grew)}。",
                means,
                460,
                note="照存的样子。",
            )
            + t
            + "<p class='small'>单独拿，也是每个月按过去三年调一次大小，再整段放到 10% 波动。夏普最高的是 086，也只有 "
            f"{nm(max(s['alone_sharpe'] for s in alone.values()))}。</p>"
        )

    # 6 -----------------------------------------------------------------------------------------------------------------

    def falls(self) -> str:
        n = self.n
        falls = n["s6_falls"]["falls"]["saved"]
        parts = self.s.parts["saved"]
        cur = self.s.curves
        days = cur.index
        out = ["<h2 id='s6'>6. 最深的三次跌</h2>"]
        self.claim(falls[0]["depth"] < falls[1]["depth"] < falls[2]["depth"], "三次按深度排")
        lead = (
            f"三次是 {pc(-falls[0]['depth'])}（{falls[0]['first'][:7]}）、{pc(-falls[1]['depth'])}（{falls[1]['first'][:7]}）、"
            f"{pc(-falls[2]['depth'])}（{falls[2]['first'][:7]}）；前两次几天就跌完，第三次拖了一年多。"
        )
        self.claim(
            falls[0]["sessions"] < 30
            and falls[1]["sessions"] < 30
            and falls[2]["sessions"] > 250,
            "两快一慢",
        )
        out.append(f"<p class='lead'>{lead}</p>")
        why = {
            "2018-01-29": self._why_2018,
            "2020-03-10": self._why_2020,
            "2021-11-10": self._why_2021,
        }
        for f in falls:
            a, z = day(f["first"]), day(f["bottom"])
            i, j = days.get_loc(pd.Timestamp(a)), days.get_loc(pd.Timestamp(z))
            lo, hi = max(i - 5, 0), min(j + 6, len(days))
            window = days[lo:hi]
            value = (1 + cur.loc[window, "saved"]).cumprod()
            start = days[i]
            before = window < start
            value = value / (value[before].iloc[-1] if before.any() else 1.0)
            prior = value.shift(1).fillna(1.0)
            contrib = parts.loc[window].mul(prior, axis=0)
            contrib.loc[window[before]] = 0.0
            cum = contrib.cumsum()
            spy = (1 + cur.loc[window, "spy"]).cumprod()
            spy = spy / (spy[before].iloc[-1] if before.any() else 1.0)
            fig = go.Figure()
            for k in parts.columns:
                fig.add_trace(
                    go.Scatter(
                        x=window,
                        y=(100 * cum[k]).round(2),
                        name=SHORT[k],
                        mode="lines",
                        line=dict(color=COLOR[k[5:8]], width=1.4),
                    )
                )
            total = (value - 1) * 100
            total[before] = (value[before] - 1) * 100
            fig.add_trace(
                go.Scatter(
                    x=window,
                    y=total.round(2),
                    name="篮子",
                    mode="lines",
                    line=dict(color=INK, width=3),
                )
            )
            fig.add_trace(
                go.Scatter(
                    x=window,
                    y=((spy - 1) * 100).round(2),
                    name="标普 500",
                    mode="lines",
                    line=dict(color=GREY, width=2, dash="dash"),
                )
            )
            fig.update_traces(hovertemplate="%{y:.1f}")
            fig.add_vline(x=z, line=dict(color="#d0393a", dash="dot", width=1.2))
            fig.update_layout(
                legend=dict(orientation="h", y=-0.16, x=0), hovermode="x unified"
            )
            fig.update_yaxes(title_text="从高点起的涨跌（%）")
            fig.update_xaxes(tickformat="%Y-%m" if f["sessions"] > 100 else "%m-%d")
            h = f["held_the_day_before"]
            worst = sorted(f["by_strategy"].items(), key=lambda kv: kv[1])[:2]
            self.claim(worst[0][1] < 0, "亏得最多的确实是亏")
            over = f["over_the_same_days"]
            how = "从跌之前的高点开始算，画到最低点后几天。彩色线是每条策略带来的亏赚，加起来就是黑线的篮子。红色点线是最低点。"
            means = (
                f"亏得最多的是 {SHORT[worst[0][0]]}（{sg(worst[0][1])} 个点）和 {SHORT[worst[1][0]]}（{sg(worst[1][1])} 个点）。"
                f"同样这些天，只买不卖 {pc(over['buy_only'])}，60/40 {pc(over['sixty'])}，标普 {pc(over['spy'])}。"
                f"跌之前一天（{h['day']}）篮子拿着本金的 {nm(h['held'])} 倍；买的减卖的，股票 {nm(h['shares'])} 倍，国债 {nm(h['treasuries'])} 倍，SHY {nm(h['shy'])} 倍。"
                f"{'回到原来的高点是在 ' + day(f['back']) + '。' if f['back'] else '到数据结束还没回到原来的高点。'}"
            )
            out.append(
                f"<h3>{a} 到 {z}：{f['sessions']} 个交易日跌 {pc(-f['depth'])}</h3>"
                + why[a](f)
                + self.chart(
                    f"{a[:4]} 年这一次，每条亏了多少", fig, how, means, 440, note="照存的样子。"
                )
            )
        return "".join(out)

    def _why_2018(self, f: dict) -> str:
        n = self.n
        ex = n["s3_holdings"]["exposure"]["saved"]
        on = ex["on"]["2018-02-05"]
        month = n["s6_falls"]["the_month"]["2018-02"]
        st = n["s3_holdings"]["strategies"]["saved"]["IDEA-016.long"]
        w = month["volatility_past_36_months"]["IDEA-016.long"]
        now = month["volatility_in_the_month"]["IDEA-016.long"]
        flat = 1 - month["share_of_past_days_with_a_return"]["IDEA-016.long"]
        more = st["gross_on_2018-02-05"] - st["gross_mean"]
        out = n["s8_how_sure"]["without_each"]["saved"]["IDEA-016.long"]
        self.claim(now > 3 * w and flat > 0.8, "016 看起来稳是因为空仓")
        self.claim(
            more > (on["held"] - ex["columns"]["held"]["mean"]) / 2,
            "多出来的一大半是 016",
        )
        self.claim(
            out["over_the_days_of_the_first_fall"] > f["depth"] > out["max_dd"],
            "没有 016，那一次浅一些，最深的一次更深",
        )
        self.claim(on["held"] > n["s11_loan"]["limit"], "超过上限")
        self.claim(st["size_in_2018-02"] > st["size_median"] * 3, "放得远大于平常")
        sizing = n["s6_falls"]["sizing_of_016"]
        keys = list(sizing)
        fig = make_subplots(
            rows=2,
            cols=1,
            shared_xaxes=True,
            vertical_spacing=0.14,
            subplot_titles=("016 被放到几倍", "过去三年里，它有持仓的日子占多少"),
        )
        fig.add_trace(
            go.Scatter(
                x=keys,
                y=[round(sizing[k]["size_saved"], 3) for k in keys],
                name="放到几倍",
                line=dict(color=COLOR["016"], width=2),
                hovertemplate="%{y:.2f} 倍<extra>放到几倍</extra>",
            ),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=keys,
                y=[
                    round(100 * sizing[k]["share_of_past_36_months_with_a_return"], 1)
                    for k in keys
                ],
                name="有持仓的日子",
                line=dict(color=GREY, width=1.8),
                hovertemplate="%{y:.0f}%<extra>有持仓的日子</extra>",
            ),
            row=2,
            col=1,
        )
        for row in (1, 2):
            fig.add_vline(
                x="2018-02",
                line=dict(color="#888", dash="dot", width=1),
                row=row,
                col=1,
            )
        fig.update_layout(showlegend=False, hovermode="x unified")
        fig.update_yaxes(title_text="倍", range=[-0.08, 2], row=1, col=1)
        fig.update_yaxes(title_text="%", range=[-4, 104], row=2, col=1)
        held = [sizing[k]["share_of_past_36_months_with_a_return"] for k in keys]
        size = [sizing[k]["size_saved"] for k in keys]
        few = [s for s, h in zip(size, held) if h < 0.25]
        many = [s for s, h in zip(size, held) if h >= 0.5]
        few_mean, many_mean = sum(few) / len(few), sum(many) / len(many)
        self.claim(few_mean > 3 * many_mean, "越少拿东西，被放得越大")
        small = self.chart(
            "016 越少拿东西，被放得越大",
            fig,
            "上面是工具每个月给 016 放到几倍；下面是过去三年里它手上有东西的日子占多少。虚线是 2018 年 2 月。下面越低，上面越高。",
            f"2018 年 2 月它被放到 {nm(st['size_in_2018-02'])} 倍；{self.w['months']} 个月里（不管那时有没有持仓）的中位数是 {nm(st['size_median'])} 倍，平均 {nm(st['size_mean'])}，最高 {nm(st['size_most'])}。"
            f"过去三年里有持仓的日子不到四分之一的那 {len(few)} 个月，平均放到 {nm(few_mean)} 倍；占一半以上的那 {len(many)} 个月，平均 {nm(many_mean)} 倍。",
            420,
            top=30,
        )
        return (
            f"<p>2018 年 2 月前后的两个星期，是整段里最深的一跌。那时篮子拿得特别多：2018-02-05 是本金的 {nm(on['held'])} 倍，股票（买的减卖的）{nm(on['shares'])} 倍；"
            f"整段平均是 {nm(ex['columns']['held']['mean'])} 倍和 {nm(ex['columns']['shares']['mean'])} 倍，我们整本账的上限是 {nm(n['s11_loan']['limit'], 1)} 倍。</p>"
            f"<p>比平均多出来的 {nm(on['held'] - ex['columns']['held']['mean'])} 倍里，016 一条占 {nm(more)} 倍。过去三年它 {pc(flat, 0)} 的日子什么也没拿，按过去三年算一年只抖 {pc(w)}，看起来很稳，"
            f"于是被放大到 {nm(st['size_in_2018-02'])} 倍（中位数是 {nm(st['size_median'])} 倍）；可是这个月它实际按一年算抖了 {pc(now, 0)}。"
            f"要是没有 016，同样这些天跌 {pc(-out['over_the_days_of_the_first_fall'])}；不过那样最深的一跌会换到 {day(out['max_dd_first'])[:7]}，{pc(-out['max_dd'])}（第 8 节）。</p>"
            "<p>改法有一种（这里没有算）：大小看一条策略今天实际拿着多少，不只看它过去三年抖不抖。改规矩要你点头。</p>" + small
        )

    def _why_2020(self, f: dict) -> str:
        n = self.n
        m = n["s6_falls"]["march_2020"]["saved"]
        size = f["held_the_day_before"]["by_strategy"]["IDEA-049.ls"]["size"]
        self.claim(
            m["2020-03-13"]["treasuries"] > m["2020-03-12"]["treasuries"] * 1.5,
            "国债仓位从 03-13 起变大",
        )
        self.claim(f["ief_itself"] < 0, "这几天国债基金也在跌")
        return (
            f"<p>这几天国债也在跌：七到十年的国债基金 IEF 自己跌了 {pc(-f['ief_itself'])}。拿着国债的 049 亏得最多，它当时被放到本身的 {nm(size)} 倍。"
            f"跌之前一天的持仓不代表这几天的大部分时间：到 03-12 国债是本金的 {nm(m['2020-03-12']['treasuries'])} 倍（旁边还做空 SHY {nm(-m['2020-03-12']['shy'])} 倍），"
            f"从 03-13 起是 {nm(m['2020-03-13']['treasuries'])} 倍。</p>"
        )

    def _why_2021(self, f: dict) -> str:
        n = self.n
        b = next(
            x
            for x in n["s6_falls"]["falls"]["buy_only"]
            if day(x["first"]) == day(f["first"])
        )
        others = [v for k, v in f["by_strategy"].items() if k != "IDEA-051.ls"]
        self.claim(
            f["by_strategy"]["IDEA-051.ls"] > 0
            and all(v < 0 for v in others)
            and b["depth"] < f["depth"],
            "只有 051 赚，只买更深",
        )
        return (
            f"<p>2022 年股票和国债一起跌，别的五条都亏，只有做空的 051 赚了 {sg(f['by_strategy']['IDEA-051.ls'])} 个点。"
            f"只买不卖那一版没有这个空头，跌得更深：{pc(-b['depth'])}，到数据结束还没回到原来的高点。</p>"
        )

    # 7 -----------------------------------------------------------------------------------------------------------------

    def bad_times(self) -> str:
        bad = self.n["s7_bad_times"]
        names = {
            "spy_ten_worst": "标普最差的十个月",
            "shares_and_treasuries_fell": "股票和国债同时跌的月份",
            "shares_treasuries_and_dollar_fell": "股票、国债、美元一起跌的月份",
        }
        cols = ("saved", "buy_only", "sixty", "spy")
        rows = []
        for k, label in names.items():
            x = bad[k]
            count = "" if k == "spy_ten_worst" else f"（{x['months']} 个月）"
            rows.append([f"{label}{count}：平均每月"] + [pc(x["mean"][c]) for c in cols])
            rows.append([f"{label}：简单加起来"] + [pc(x["total"][c]) for c in cols])
            rows.append([f"{label}：亏钱的月数"] + [str(x["lost"][c]) for c in cols])
        t = table(
            ["", "照存", "只买不卖", "60/40", "标普 500"],
            rows,
            cap=self.tab("三种坏月份里各本账怎么样（超过现金，10% 波动）"),
            also="wide",
        )
        ten = bad["spy_ten_worst"]["list"]
        t2 = table(
            ["月", "照存", "只买不卖", "60/40", "标普 500"],
            [[m] + [pc(r[c]) for c in cols] for m, r in ten.items()],
            cap=self.tab("标普最差的十个月，逐个看"),
            also="short",
        )
        a, b = bad["spy_ten_worst"], bad["shares_and_treasuries_fell"]
        self.claim(
            a["mean"]["saved"] > a["mean"]["sixty"]
            and a["mean"]["saved"] > a["mean"]["spy"],
            "股市差的月份它好",
        )
        self.claim(
            b["mean"]["saved"] < 0 and b["lost"]["saved"] > 0.8 * b["months"], "股债同跌它也亏"
        )
        c3 = bad["shares_treasuries_and_dollar_fell"]
        self.claim(c3["mean"]["saved"] > c3["mean"]["sixty"], "三样一起跌它比 60/40 少亏")
        own = bad["own_worst_month"]
        self.claim(
            own["saved"] < own["spy"] - 0.05
            and own["spy"] > max(r["spy"] for r in ten.values()),
            "自己最差的一个月，标普只小跌，不在标普最差的十个月里",
        )
        self.claim(b["lost"]["sixty"] == b["months"], "60/40 每个月都亏")
        lead = "标普最差的十个月，它亏得少；股票和国债一起跌的月份，它帮不上；它自己最差的一个月，标普只小跌。"
        means = (
            f"标普最差的十个月，照存平均每月 {pc(a['mean']['saved'])}，60/40 {pc(a['mean']['sixty'])}；"
            f"股票和国债同时跌的 {b['months']} 个月，照存平均 {pc(b['mean']['saved'])}，有 {b['lost']['saved']} 个月在亏；60/40 平均 {pc(b['mean']['sixty'])}，{b['lost']['sixty']} 个月全亏。"
            f"三样一起跌只有 {c3['months']} 个月，数太少，看一眼就好：照存 {pc(c3['mean']['saved'])}，60/40 {pc(c3['mean']['sixty'])}。"
            f"它自己最差的一个月是 {own['month']}：照存 {pc(own['saved'])}，那个月标普 {pc(own['spy'])}（第 6 节第一次跌）。"
        )
        return (
            "<h2 id='s7'>7. 坏时候</h2>"
            f"<p class='lead'>{lead}</p>{t}{two('“平均每月”越高越好；“亏钱的月数”越少越好。“简单加起来”是把这些月的数直接相加，不是复利。跌不跌，看月底比上个月底低没低，连分红算；美元用美联储的广义美元指数，按数字自己的日期。只数完整的月份。', means)}{t2}"
        )

    # 8 -----------------------------------------------------------------------------------------------------------------

    def how_sure(self) -> str:
        s = self.n["s8_how_sure"]
        band = s["band"]
        order = ["saved", "buy_only", "sixty", "spy", "m010"]
        fig = go.Figure()
        for k in order:
            b = band[k]
            fig.add_trace(
                go.Scatter(
                    x=[b["sharpe"]],
                    y=[BOOK_WORDS[k]],
                    mode="markers",
                    marker=dict(
                        size=11,
                        color={
                            "saved": ORANGE,
                            "buy_only": BLUE,
                            "sixty": INK,
                            "spy": GREY,
                            "m010": "#999",
                        }[k],
                    ),
                    error_x=dict(
                        type="data",
                        symmetric=False,
                        array=[b["high_95"] - b["sharpe"]],
                        arrayminus=[b["sharpe"] - b["low_95"]],
                        thickness=2,
                    ),
                    showlegend=False,
                    hovertemplate=f"{b['sharpe']:.2f}（{b['low_95']:.2f} 到 {b['high_95']:.2f}）<extra></extra>",
                )
            )
        fig.add_vline(x=0, line=dict(color="#999", width=1))
        fig.update_yaxes(autorange="reversed")
        fig.update_xaxes(title_text="夏普（点和 95% 范围）")
        self.claim(
            band["saved"]["low_95"] < band["sixty"]["sharpe"] < band["saved"]["high_95"]
            and band["sixty"]["low_95"]
            < band["saved"]["sharpe"]
            < band["sixty"]["high_95"],
            "范围互相盖住",
        )
        chart = self.chart(
            "几条线的范围大半叠在一起",
            fig,
            "点是这段时间算出来的夏普，横线是“换一段运气，大概会落在哪里”的范围。两条横线叠得越多，越分不出谁好。",
            f"照存的篮子和 60/40 的差是 {nm(band['saved']['sharpe'] - band['sixty']['sharpe'], 3)}，这个差的一次正常误差是 {nm(s['gap_one_error']['saved']['sixty'])}，所以分不出谁好。单看一个夏普，{nm(self.w['months'] / 12, 1)} 年的数据，误差约 {nm(s['one_over_root_years'])}。",
            300,
        )
        self.claim(
            abs(band["saved"]["sharpe"] - band["sixty"]["sharpe"])
            < s["gap_one_error"]["saved"]["sixty"] / 4,
            "差远小于误差",
        )
        periods = [
            ("整段", s["all_years"]),
            ("前半段 2009–2016", s["spans"]["2009_2016"]),
            ("后半段 2017–2025", s["spans"]["2017_2025"]),
            ("2009–2021", s["spans"]["2009_2021"]),
            ("2022–2025", s["spans"]["2022_2025"]),
            ("去掉 2020", s["without_years"]["2020"]),
            ("去掉 2017", s["without_years"]["2017"]),
            ("去掉 2017 和 2020", s["without_years"]["2017_2020"]),
        ]
        t1 = table(
            ["时间", "照存", "只买不卖", "60/40", "标普 500"],
            [[label] + [nm(v[k]) for k in BOOKS] for label, v in periods],
            cap=self.tab("换一段时间，夏普怎么变"),
            also="short",
        )
        w = s["without_years"]["2017_2020"]
        self.claim(w["saved"] < w["sixty"] and w["saved"] < w["spy"], "去掉两年输给两个对手")
        # how the swing is measured decides the Sharpe a little: the same series by stretches of days and by months
        ways = [
            ("一天（这一页的办法）", s["all_years"]),
            ("五天", s["by_stretch"]["5_days"]),
            ("十天", s["by_stretch"]["10_days"]),
            ("二十一天", s["by_stretch"]["21_days"]),
            ("一个月", s["by_stretch"]["months"]),
        ]
        ahead = [v["saved"] - v["sixty"] for _, v in ways]
        behind = [v["buy_only"] - v["sixty"] for _, v in ways]
        self.claim(
            min(ahead) < 0 < max(ahead) < s["gap_one_error"]["saved"]["sixty"] / 3
            and max(behind) < -0.03,
            "换量法，照存的和 60/40 有高有低，只买的一直低",
        )
        t_ways = table(
            ["看多久的涨跌算波动", "照存", "只买不卖", "60/40", "标普 500"],
            [[label] + [nm(v[k]) for k in BOOKS] for label, v in ways],
            cap=self.tab("换一种量波动的办法，夏普怎么变"),
            also="short",
        ) + (
            f"<p>不管看多久，照存的篮子减 60/40 都在 {nm(min(ahead))} 到 +{nm(max(ahead))} 之间，等于打平；只买不卖一直低 {nm(-max(behind))} 到 {nm(-min(behind))}。</p>"
        )
        w_each = s["without_each"]
        rows = [
            [
                "六条都在",
                nm(self.s1["saved"]["sharpe"]),
                pc(self.s1["saved"]["max_dd"]),
                nm(self.s1["buy_only"]["sharpe"]),
                pc(self.s1["buy_only"]["max_dd"]),
            ]
        ]
        for k in w_each["saved"]:
            c = k.replace(".ls", ".long")
            a, b = w_each["saved"][k], w_each["buy_only"][c]
            rows.append(
                [
                    f"去掉 {SHORT[k]}",
                    nm(a["sharpe"]),
                    pc(a["max_dd"]),
                    nm(b["sharpe"]),
                    pc(b["max_dd"]),
                ]
            )
        t2 = table(
            ["", "照存：夏普", "照存：最深跌", "只买：夏普", "只买：最深跌"],
            rows,
            cap=self.tab("一次拿掉一条，再配一次（同样 10% 波动）"),
            also="wide",
        )
        no016 = w_each["saved"]["IDEA-016.long"]
        sv = self.s1["saved"]
        self.claim(
            no016["max_dd"] < sv["max_dd"]
            and 0 < sv["sharpe"] - no016["sharpe"] < no016["gap_one_error"],
            "去掉 016 夏普低一点、在一次误差以内，跌得更深",
        )
        higher, lowest = {}, {}
        for v in ("saved", "buy_only"):
            each = w_each[v]
            higher[v] = [
                k for k, x in each.items() if x["sharpe"] > self.s1[v]["sharpe"]
            ]
            lowest[v] = min(each, key=lambda k: each[k]["sharpe"])
        no070 = {v: w_each[v]["IDEA-070.long"] for v in w_each}
        self.claim(
            all(x == ["IDEA-070.long"] for x in higher.values())
            and all(
                no070[v]["sharpe"] - self.s1[v]["sharpe"] < no070[v]["gap_one_error"]
                for v in no070
            ),
            "只有拿掉 070 夏普会高一点，也没超过一次误差",
        )
        self.claim(
            lowest == {"saved": "IDEA-049.ls", "buy_only": "IDEA-049.long"},
            "拿掉 049 掉得最多",
        )
        self.claim(
            self.n["s5_each_year"]["saved"]["months_of_2020"]["2020-03"][
                "IDEA-016.long"
            ]
            == 0
            and day(no016["max_dd_first"])[:7] == "2020-03",
            "换到 2020 年 3 月，那时 016 空着",
        )
        self.claim(
            no016["the_others_without_it"] > no016["the_others_with_it"],
            "没有 016，别的几条被放得更大",
        )
        after = s["after_shares_and_treasuries"]
        t3 = table(
            ["", "照存", "只买不卖"],
            [
                ["扣掉股票和国债以后，每年还剩"]
                + [pc(after[v]["alpha_a_year"]) for v in ("saved", "buy_only")],
                ["这个数的 t 值"] + [nm(after[v]["alpha_t"]) for v in ("saved", "buy_only")],
                ["对标普的 beta"]
                + [nm(after[v]["beta_spy"]) for v in ("saved", "buy_only")],
                ["对国债基金（IEF）的 beta"]
                + [nm(after[v]["beta_ief"]) for v in ("saved", "buy_only")],
                ["股票和国债能解释的部分"]
                + [pc(after[v]["r2"], 0) for v in ("saved", "buy_only")],
            ],
            cap=self.tab("把跟着股票、国债走的部分拿掉"),
        )
        self.claim(
            after["saved"]["alpha_t"] > 2 > after["buy_only"]["alpha_t"],
            "照存的 t 过 2，只买的不到 2",
        )
        said_there = self.n["s1_summary"]["basket_page"]["table"]["saved"]["sharpe"]
        self.claim(said_there > sv["sharpe"], "挑的时候看到的夏普偏高")
        looks = (
            f"<p>看过 {s['mixes_looked_at']} 个组合才挑到它。t 值是“这个数离零有几个误差”，通常超过 2 才算有点把握；"
            f"照存的 {nm(after['saved']['alpha_t'])} 超过 2，只买的 {nm(after['buy_only']['alpha_t'])} 不到。可是挑过这么多个，两个 t 都偏高；"
            f"而且挑的时候看的是存篮子那页的夏普，那页给它的数本身就高了 {nm(said_there - sv['sharpe'])}（第 1 节）。"
            f"在那 {s['mixes_looked_at']} 个之后，又看了五个加 60/40 的（第 9 节，为了回答你的问题，算法是看到数字之前定好的；其中一个是旧底仓），和两个加标普的（第 1 节第 5 条，后来补的，照同样的办法算）。没有试别的比例。</p>"
        )
        return (
            "<h2 id='s8'>8. 这个平均数有多可靠</h2>"
            "<p class='lead'>说不准。整段时间的夏普差，比一次运气能造出来的小得多。</p>"
            f"{chart}{t1}{t_ways}{t2}"
            f"<p>拿掉 049，夏普掉得最多，两版分别只剩 {nm(w_each['saved']['IDEA-049.ls']['sharpe'])} 和 {nm(w_each['buy_only']['IDEA-049.long']['sharpe'])}。"
            f"拿掉以后夏普反而高一点的只有 070（{nm(no070['saved']['sharpe'])} 和 {nm(no070['buy_only']['sharpe'])}），差别没超过一次误差（{nm(no070['saved']['gap_one_error'])} 和 {nm(no070['buy_only']['gap_one_error'])}），不能据此说它没用。</p>"
            f"<p>拿掉 016 躲不开大跌：夏普从 {nm(sv['sharpe'])} 变成 {nm(no016['sharpe'])}（一次误差 {nm(no016['gap_one_error'])}），最深的跌从 {pc(sv['max_dd'])} 变成 {pc(no016['max_dd'])}，换到了 {day(no016['max_dd_first'])[:7]}。"
            f"那个月 016 本来就空着；没有它，别的五条被放得更大（大小加起来从 {nm(no016['the_others_with_it'])} 倍变成 {nm(no016['the_others_without_it'])} 倍）。</p>"
            f"{t3}{looks}"
        )

    # 9 -----------------------------------------------------------------------------------------------------------------

    def with_sixty(self) -> str:
        n = self.n
        s9, s1 = n["s9_with_sixty"], self.s1
        sm = n["s1_summary"]["sharpe_after_loan"]
        sx = s9["sixty"]
        v = s9["versions"]
        err = v["buy_only"]["half"]["gap_one_error"]
        err_saved = v["saved"]["half"]["gap_one_error"]
        gap = v["saved"]["half"]["gap_to_sixty_after_loan"]["with_shy"]
        self.claim(
            v["saved"]["half"]["sharpe"] > s1["saved"]["sharpe"]
            and v["buy_only"]["half"]["sharpe"] > s1["buy_only"]["sharpe"],
            "加 60/40 好一点",
        )
        self.claim(
            abs(v["buy_only"]["half"]["gap_to_sixty_after_loan"]["without_shy"])
            < err / 5
            and abs(v["buy_only"]["half"]["gap_to_sixty_after_loan"]["with_shy"])
            < err / 5,
            "只买不卖的扣利息后跟 60/40 一样",
        )
        before = v["saved"]["half"]["gap_to_sixty"]
        self.claim(
            0 < gap < err_saved and abs(before - err_saved) < 0.03,
            "照存的各半，扣利息前领先跟一次误差差不多，扣利息后比它小",
        )
        title = "加上 60/40 会好一点；可是只买不卖的那一版，扣掉利息以后，跟只拿 60/40 一样。"
        cells = []
        cats = [
            (
                "只买不卖：篮子单独",
                s1["buy_only"]["sharpe"],
                sm["buy_only"]["with_shy"],
                sm["buy_only"]["without_shy"],
                s1["buy_only"]["max_dd"],
                n["s2_by_year"]["years"]["2022"]["buy_only"],
            ),
            (
                "只买不卖：各放一半",
                v["buy_only"]["half"]["sharpe"],
                v["buy_only"]["half"]["sharpe_after_loan"]["with_shy"],
                v["buy_only"]["half"]["sharpe_after_loan"]["without_shy"],
                v["buy_only"]["half"]["max_dd"],
                v["buy_only"]["half"]["year_2022"],
            ),
            (
                "只买不卖：当第七条",
                v["buy_only"]["seventh"]["sharpe"],
                v["buy_only"]["seventh"]["sharpe_after_loan"]["with_shy"],
                v["buy_only"]["seventh"]["sharpe_after_loan"]["without_shy"],
                v["buy_only"]["seventh"]["max_dd"],
                v["buy_only"]["seventh"]["year_2022"],
            ),
            (
                "只拿 60/40",
                sx["sharpe"],
                sx["sharpe_after_loan"]["with_shy"],
                sx["sharpe_after_loan"]["without_shy"],
                sx["max_dd"],
                sx["year_2022"],
            ),
            (
                "照存：篮子单独",
                s1["saved"]["sharpe"],
                sm["saved"]["with_shy"],
                sm["saved"]["without_shy"],
                s1["saved"]["max_dd"],
                n["s2_by_year"]["years"]["2022"]["saved"],
            ),
            (
                "照存：各放一半",
                v["saved"]["half"]["sharpe"],
                v["saved"]["half"]["sharpe_after_loan"]["with_shy"],
                v["saved"]["half"]["sharpe_after_loan"]["without_shy"],
                v["saved"]["half"]["max_dd"],
                v["saved"]["half"]["year_2022"],
            ),
            (
                "照存：当第七条",
                v["saved"]["seventh"]["sharpe"],
                v["saved"]["seventh"]["sharpe_after_loan"]["with_shy"],
                v["saved"]["seventh"]["sharpe_after_loan"]["without_shy"],
                v["saved"]["seventh"]["max_dd"],
                v["saved"]["seventh"]["year_2022"],
            ),
        ]
        for name, a, b, c, dd, y22 in cats:
            cells.append([name, nm(a), nm(c), nm(b), pc(dd), pc(y22)])
        t = table(
            ["做法", "夏普", "扣利息（SHY 当现金）", "扣利息（SHY 也算借）", "最深跌", "2022 年"],
            cells,
            cap=self.tab("篮子、60/40、两种合在一起的做法（同样 10% 波动）"),
            also="wide",
        )
        fig = go.Figure()
        names = [c[0] for c in cats]
        fig.add_trace(
            go.Bar(
                y=names,
                x=[round(c[1], 3) for c in cats],
                name="扣利息前",
                orientation="h",
                marker_color="#9bbbe8",
                text=[nm(c[1]) for c in cats],
                textposition="inside",
                insidetextanchor="start",
            )
        )
        fig.add_trace(
            go.Bar(
                y=names,
                x=[round(c[2], 3) for c in cats],
                name="扣借款利息后（SHY 也算借）",
                orientation="h",
                marker_color=BLUE,
                text=[nm(c[2]) for c in cats],
                textposition="inside",
                insidetextanchor="start",
            )
        )
        fig.add_vline(
            x=sx["sharpe_after_loan"]["with_shy"],
            line=dict(color=INK, dash="dash", width=1.2),
            layer="below",
        )
        fig.update_layout(
            barmode="group", bargap=0.25, legend=dict(orientation="h", y=-0.1, x=0)
        )
        fig.update_yaxes(autorange="reversed")
        fig.update_xaxes(range=[0, 1.2], title_text="夏普")
        chart = self.chart(
            "扣完利息，只买不卖的各放一半和只拿 60/40 一样高",
            fig,
            "每种做法两根：浅色是扣利息前，深色是扣借款利息后。虚线是只拿 60/40 扣利息后的数。",
            f"只买不卖的各放一半扣利息后是 {nm(v['buy_only']['half']['sharpe_after_loan']['with_shy'])}，只拿 60/40 是 {nm(sx['sharpe_after_loan']['with_shy'])}。"
            f"照存的各放一半，扣利息前领先 {nm(before)}，跟一次正常的误差（{nm(err_saved)}）差不多；扣利息后只领先 {nm(gap)}，比它小。而且它要卖空，按现在的规矩（基金只买不卖）做不了。",
            520,
        )
        half = s9["old_base_book"]
        y22s = [v[x]["half"]["year_2022"] for x in ("saved", "buy_only")]
        y22 = n["s2_by_year"]["years"]["2022"]
        self.claim(
            all(
                y < alone < 0 and abs(y - sx["year_2022"]) < 0.01
                for y, alone in zip(y22s, (y22["saved"], y22["buy_only"]))
            ),
            "2022 年两边一起亏，各放一半亏得比篮子多、和 60/40 差不多",
        )
        self.claim(
            half["sharpe"] < sx["sharpe"]
            and half["sharpe_after_loan"] < sx["sharpe_after_loan"]["with_shy"],
            "旧底仓各半仍不如 60/40",
        )
        corr_b = s1["buy_only"]["corr_sixty_monthly"]
        corr_s = s1["saved"]["corr_sixty_monthly"]
        self.claim(corr_b > corr_s, "只买不卖的和 60/40 更像")
        why = (
            f"<p>为什么帮得这么少，可能是因为 60/40 的大半早就在篮子里了：086 就是带开关的 60/40，049 拿国债，070 拿股票，016 有持仓的时候股票和国债都拿，017 三分之一的日子拿标普。两边每个月的涨跌本来就一起动，"
            f"相关是照存 {nm(corr_s)}、只买 {nm(corr_b)}。</p>"
            f"<p>2022 年两边一起亏：照存 {pc(y22['saved'])}，只买 {pc(y22['buy_only'])}，60/40 {pc(sx['year_2022'])}。各放一半也躲不开：照存 {pc(y22s[0])}，只买 {pc(y22s[1])}，"
            "都比单独拿篮子亏得多，和只拿 60/40 差不多。因为合在一起平时抖得小，要再放大一点才到 10% 波动。</p>"
            f"<p>旧底仓照这个办法，和 60/40 各放一半，这段时间是 {nm(half['sharpe'])}，扣利息后 {nm(half['sharpe_after_loan'])}（SHY 当现金）；只拿 60/40 是 {nm(sx['sharpe'])}，扣利息后 {nm(sx['sharpe_after_loan']['with_shy'])}。</p>"
        )
        owner = (
            "<p class='small'>你问的原话（2026-12-28，语音）：「如果你把60-40这个策略当做一个策略，然后和我的这个底仓 combine 会不会更好？」"
            "两种做法都是看到任何数字之前定好的：各放一半，是篮子和 60/40 各放到 10% 波动、每天各占一半相加，整段再用一个固定倍数调回 10%；"
            "当第七条，是把 60/40 当成第七条策略，和另外六条一起让工具配大小。没有再试别的比例。</p>"
        )
        self.claim(
            v["buy_only"]["seventh"]["sharpe"] < v["buy_only"]["half"]["sharpe"],
            "只买不卖的当第七条不如各半",
        )
        means = (
            f"只买不卖的各放一半扣利息后是 {nm(v['buy_only']['half']['sharpe_after_loan']['with_shy'])}，只拿 60/40 是 {nm(sx['sharpe_after_loan']['with_shy'])}。"
            f"当第七条策略反而不如各放一半（只买不卖的 {nm(v['buy_only']['seventh']['sharpe'])} 对 {nm(v['buy_only']['half']['sharpe'])}）。"
        )
        how = "夏普看高低；最深跌和 2022 年是亏的百分比，越接近零越好。扣利息的两列，差别在短国债基金 SHY 算不算借钱买的。"
        return (
            f"<h2 id='s9'>9. 加上 60/40 会不会更好</h2><p class='lead'>{title}</p>{owner}{t}"
            f"{two(how, means)}{chart}{why}"
        )

    # 10 ----------------------------------------------------------------------------------------------------------------

    def missing(self) -> str:
        short = self.n["s10_what_is_missing"]["shorts"]["saved"]
        fall = self.n["s6_falls"]["falls"]["saved"][2]["by_strategy"]
        self.claim(
            day(self.n["s6_falls"]["falls"]["saved"][2]["first"]) == "2021-11-10"
            and [k for k, v in fall.items() if v > 0] == ["IDEA-051.ls"],
            "2022 只有做空的 051 赚钱",
        )
        ex = self.n["s3_holdings"]["exposure"]
        limit = self.n["s11_loan"]["limit"]
        over = {v: ex[v]["above_1.5"] for v in ex}
        self.claim(over["saved"] > over["buy_only"] > 0.25, "两版都常常超过上限")
        said_there = self.n["s1_summary"]["basket_page"]["table"]["saved"]["sharpe"]
        items = [
            "定大小的时候，看一条策略今天实际拿着多少，不只看它过去三年抖不抖。这样 016 空仓很久以后重新买进，应该就不会一下子被放得很大（还没算过）。",
            f"整本账守住上限。{nm(limit, 1)} 倍是我们已有的规矩，这个篮子没有按它配：照存有 {pc(over['saved'], 0)} 的日子超过，只买不卖有 {pc(over['buy_only'], 0)}。",
            f"049 和 051 照存的样子有时要卖空，按现在的规矩（基金只买不卖）做不了。换成只买不卖就不用卖空了，夏普从 {nm(self.s1['saved']['sharpe'])} 降到 {nm(self.s1['buy_only']['sharpe'])}；可是放到 10% 波动，还是常常超过上限，原样还不能做。",
            "它缺一个在股票和国债一起跌的时候能赚钱、账户里又买得到的东西。2022 年那一次只有做空的 051 赚钱。",
        ]
        return (
            "<h2 id='s10'>10. 它缺什么，该改什么</h2>"
            "<p class='lead'>缺的是股票和国债一起跌时能赚、账户里又能买的那一块，和一个对总大小的上限。</p>"
            f"<ol>{''.join(f'<li>{i}</li>' for i in items)}</ol>"
            "<p>第 1、2、4 条都还没有算过。算一次就是再试一次，要你点头。</p>"
            f"<p>工具也有一处该改：存篮子那页量篮子的波动，和量 60/40 用的不是同一种办法，照存的篮子在那页上夏普高了 {nm(said_there - self.s1['saved']['sharpe'])}（第 1 节）。改不改由你定，改之前，那页上篮子和 60/40 的数不能直接比。</p>"
            f"<p class='small'>还有一样这里没收钱：卖空要向别人借来卖，借的费用没有算。照存的样子平均卖空本金的 {nm(short['mean'])} 倍，最多 {nm(short['most'])} 倍。</p>"
        )

    # 11 ----------------------------------------------------------------------------------------------------------------

    def loan(self) -> str:
        n = self.n
        borrow = n["s11_loan"]
        sx = n["s9_with_sixty"]["sixty"]
        rows = []
        for v, label in (("saved", "照存"), ("buy_only", "只买不卖")):
            for key, how in (("with_shy", "SHY 也算借"), ("without_shy", "SHY 当现金")):
                x = borrow[v][key]
                rows.append(
                    [
                        f"{label}，{how}",
                        f"{nm(x['mean'])}（最多 {nm(x['max'])}）",
                        nm(x["borrowed_mean"]),
                        pc(x["cost_a_year"], 2),
                        f"{nm(x['sharpe_before'])} → {nm(x['sharpe_after'])}",
                    ]
                )
        rows.append(
            [
                "只拿 60/40",
                nm(sx["money"]["with_shy"]["mean"]),
                nm(sx["money"]["with_shy"]["borrowed_mean"]),
                pc(sx["money"]["with_shy"]["cost_a_year"], 2),
                f"{nm(sx['sharpe'])} → {nm(sx['sharpe_after_loan']['with_shy'])}",
            ]
        )
        t = table(
            ["", "买基金的钱（本金的倍数）", "平均借多少倍", "一年利息", "夏普：扣利息前 → 后"],
            rows,
            cap=self.tab("放到 10% 波动，要借多少钱"),
            also="wide",
        )
        how = f"“买基金的钱”只算买进来的（现金基金不算）。超过本金 1 倍的部分要借，按比国库券利息高 {pc(borrow['spread'])} 算。"
        a, c = borrow["saved"]["with_shy"], borrow["buy_only"]["with_shy"]
        means = (
            f"借钱这一项让照存的夏普从 {nm(a['sharpe_before'])} 掉到 {nm(a['sharpe_after'])}（SHY 也算借），"
            f"只买不卖从 {nm(c['sharpe_before'])} 掉到 {nm(c['sharpe_after'])}。"
        )
        self.claim(
            a["sharpe_after"] < a["sharpe_before"]
            and c["sharpe_after"] < c["sharpe_before"],
            "扣利息后更低",
        )
        less = borrow["saved"]["netted"]
        self.claim(
            0 < less["sharpe_after"] - a["sharpe_after"] < 0.01
            and abs(borrow["buy_only"]["netted"]["sharpe_after"] - c["sharpe_after"])
            < 1e-9,
            "互相抵掉以后，照存的只好一点点，只买不卖的不变",
        )
        return (
            "<h2 id='s11'>11. 要借多少钱</h2>"
            f"<p class='lead'>照存的样子平均要借本金的 {nm(borrow['saved']['with_shy']['borrowed_mean'])} 倍，一年多付约 {pc(borrow['saved']['with_shy']['cost_a_year'])}（短国债基金 SHY 也算借）。</p>"
            f"{t}{two(how, means)}"
            "<p class='formula'>一年利息 = 利差 × 平均借的倍数；借的倍数 = 每天（买基金的钱 − 1）大于 0 的部分，再平均。</p>"
            "<p class='small'>符号说明：利差是借钱比国库券利息多付的那部分（"
            + pc(borrow["spread"])
            + "）；“1”是本金本身。</p>"
            f"<p class='small'>借款是一条一条算的，一条卖空、另一条买进同一只基金，没有互相抵。抵掉的话借得少一点，照存扣利息后的夏普从 {nm(a['sharpe_after'], 3)} 变成 {nm(less['sharpe_after'], 3)}；只买不卖没有卖空，不变。</p>"
        )

    # 12 ----------------------------------------------------------------------------------------------------------------

    def sources(self) -> str:
        src = self.n["s12_sources"]
        clocks = src["clocks"]
        opens = [
            k
            for k in (
                "IDEA-070.long",
                "IDEA-016.long",
                "IDEA-017.long",
                "IDEA-049.ls",
                "IDEA-051.ls",
            )
            if clocks[k] == "open"
        ]
        self.claim(len(opens) == 5 and clocks["IDEA-086"] == "close", "五条开盘，086 收盘")
        lags = "".join(f"<li>{x}</li>" for x in LAGS)
        told = [
            "五次检验原来扣现金利息，是把一年的利率除以 360、每个交易日扣一份；一年只有约 252 个交易日，所以只扣到约七成。这一页把剩下的也扣了，这里的数都扣了全部利息。",
            "最后那个把整段调到 10% 波动的倍数用到了整段数据。它不改变扣借款利息前的夏普；会改变最深的跌、拿着的钱和借的钱，扣利息后的夏普也跟着变。",
            "这些数里每个月给各条重定大小是不收钱的；卖空的钱按国库券利息收钱、不付借券费。真实的成本会更高。",
            "一次跌从高点的第二天开始数（2018-01-29），高点本身是 2018-01-26。",
        ]
        times = self.n["s1_summary"]["vol_times"]["saved"]
        self.claim(times > 1.05, "只把同一天的数相加会显得更稳")
        ruler = (
            "<p>波动怎么量。五条策略的账从开盘算到开盘：“今天”那一行，是从昨天开盘到今天开盘；086、60/40 和标普按收盘价算，“今天”是从昨天收盘到今天收盘。"
            "所以昨天白天的涨跌，在开盘那组记在今天，在收盘那组记在昨天。只把同一个日期的数相加，会漏掉两组一起涨跌的那半天，"
            f"照存的篮子看着一年只抖 {pc(0.10 / times)}；把错开的半天补上，才是 10%。</p>"
            "<p class='formula'>一年的波动 = √[ 252 ×（开盘组的方差 + 收盘组的方差 + 2 × 同一天的协方差 + 2 × 错开一天的协方差）]</p>"
            "<p class='small'>符号说明：开盘组是那五条从开盘算到开盘的策略，按各自大小加起来；收盘组是 086（合进 60/40 或标普的时候，它们也在这一组）；方差是一组每天的涨跌抖得多厉害；协方差是两组一起涨跌的程度；"
            "“错开一天”是开盘组今天那一行和收盘组昨天那一行配对；252 是一年大约有多少个交易日。60/40 和标普只有收盘组，就是平常的算法。"
            "存篮子那页的办法是：每条策略用自己每天的波动，两条之间一起动的程度用每个月的涨跌去量，再合起来。这一页的办法有第二个人用自己写的程序核对过。</p>"
        )
        return (
            "<h2 id='s12'>12. 这些数怎么来的</h2>"
            "<p class='lead'>只读存好的结果，没有新回测；017 和 051 用了改正后的曲线。</p>"
            "<ul>"
            f"<li>窗口：{self.w['first']} 到 {self.w['last']}，{self.w['days']} 个交易日，{self.w['months']} 个月；大小看过去三年，从 {self.w['sizes_read_from']} 读起。</li>"
            "<li>六条都在开盘成交；五条的账从开盘算到开盘，086 的账按收盘价记。</li>"
            "<li>017 和 051 改正后的曲线来自 <code>knowledge/studies/2026-12-24_what_gets_in/</code>，两条原来的判定不变。</li>"
            f"<li>{COSTS}</li>"
            "<li>各条之间调大小的买卖不收钱；大小只用过去的月份；六条是事后挑的。</li>"
            "</ul>"
            f"{ruler}"
            "<p>各条用的数据，隔多久才能用（从各次检验自己存下来的数据里读出来的）：</p>"
            f"<ul>{lags}</ul>"
            "<p>第二个人提出的四点：</p>"
            f"<ul>{''.join(f'<li>{x}</li>' for x in told)}</ul>"
        )

    def terms(self) -> str:
        words = [
            (
                "夏普",
                f"每冒一份风险赚多少（超过现金利息的年均收益除以波动）。这段时间标普 500 是 {nm(self.s1['spy']['sharpe'])}，拿它当尺子。",
            ),
            (
                "小账户只买整股",
                "小账户买不了零点几股。这一行是把同一套买卖交给一个小账户，只买整数股、付 IBKR 的手续费，再走一遍的结果。只有 070、049 和 086 这样重走过，016、017、051 还是纸面的。",
            ),
            ("10% 波动", "按常见的算法，大约三年里有两年，收益落在平均数上下 10 个点以内。"),
            ("最深的跌", "从某个高点往下，最多跌了百分之几。"),
            ("beta", "标普涨 1%，这本账平均跟着涨多少。"),
            ("一次正常的误差", "换一段运气，这个数常见会偏多少。差别小于它，就分不出谁好。"),
            ("t 值", "一个数离零有几个误差。超过 2 通常才算有点把握。"),
            (
                "照存 / 只买不卖",
                "照存是你存的那个样子，里面有卖空；只买不卖是把两条卖空的换成只买的版本。两版放到 10% 波动都常常超过整本账的上限，原样都还不能做。",
            ),
            ("倍数", f"拿着的东西是本金的几倍。怎么数：{COUNTED}。1 是刚好用完自己的钱；超过 1，就要借钱买，或者有卖空。"),
            ("SHY", "一到三年期的国债基金，很像现金。"),
        ]
        return "<h2 id='terms'>词的意思</h2>" + table(
            ["词", "意思"], [list(x) for x in words], also="wraps words"
        )


def second_reader_line(text) -> str:
    checked = "主要的数字第二个人用另写的程序重算过，都对得上；"
    if text is None:
        return checked + "这一页的话还没有第二个人读过。"
    last = yaml.safe_load(text)["readings"][-1]
    return checked + f"这一页的话，第二个人在 {last['on']} 从头读过一遍。"


def page(n: dict, s, b, second) -> str:
    p = Page(n, s, b)
    body = "".join(
        [
            p.first(second_reader_line(second)),
            p.same_risk(),
            p.holdings(),
            p.cards(),
            p.each_year(),
            p.falls(),
            p.bad_times(),
            p.how_sure(),
            p.with_sixty(),
            p.missing(),
            p.loan(),
            p.sources(),
            p.terms(),
        ]
    )
    band = page_look.band(
        "review",
        "复核",
        "回头检查已经做过的结果。不改原来的数字和结论。",
        card="",
        day=n["made_on"],
    )
    css = b.first_css() % {"font": page_look.FONT} + EXTRA_CSS
    return (
        '<!doctype html>\n<html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{TITLE}</title>"
        f"<style>{page_look.desk_css()}{css}{page_look.wide_css()}</style>{plotly_script()}</head>"
        f"<body>{band}<main><div class='inside'><h1>{TITLE}</h1>"
        f"<p class='small'>只用已经存好的结果写成，没有新回测。{n['made_on']} 做，数据到 {n['window']['last']}。同样比较的账都放到一年 10% 波动，夏普都先扣掉现金利息。</p>"
        f"{body}</div></main></body></html>\n"
    )
