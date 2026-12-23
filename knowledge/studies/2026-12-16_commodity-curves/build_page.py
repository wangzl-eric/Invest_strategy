"""G145 page: commodity_curves.html from the saved results only (curves.py writes them).

    python knowledge/studies/2026-12-16_commodity-curves/build_page.py

2026-12-24 (G280): the four charts are on today's shared book chart, drawn from the same parts_daily.csv.gz. Their lines
are one return and its parts, so they are marked as no contest and not brought to one volatility; the table has a Sharpe
for the fund's own total return only (the parts cannot be held, and most come from exchange settlements). The lead's box
of the saved page is carried over.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.book_chart import BookSpec, book_chart, plotly_script

HERE = Path(__file__).resolve().parent

# 2026-12-21 (G197): what on the page rests on data outside the pysystemtrade sign-off; kept here so a rebuild keeps it
SIGNOFF_NOTE = """<section id="signoff-note" style="border:1px solid #d4a72c;border-left:4px solid #bf8700;background:#fff8c5;padding:10px 14px;margin:14px 0;border-radius:6px;line-height:1.6"><b>2026-12-21 补注（<a href="../2026-12-19_eda_commodity-trend-carry/signoff_reread.md">重读记录</a>）</b><br><b>用了签收范围之外数据的：</b>原糖、咖啡、可可、棉花的曲线（pysystemtrade，2010-06 以后的每日价格），还有 DBA 拆成价格 +2.8% 和换月 −4.0% 的这一步，这四个品种占它拟合权重的 41%。<br><b>不靠这些数据的：</b>USO、CPER、GSG 的拆解，DBA 每年 −1.1% 的总数（基金自己的收益），和“升水加上接近零的利率”这个总结论。下面的数字都没有改。</section>"""

OUT = HERE / "results"
MODEL = {"USO": "M-090", "CPER": "M-091", "DBA": "M-092", "GSG": "M-093"}  # lineage ids
NOT_A_CONTEST = "红线是基金的实际总回报，另外四条是它拆出来的部分，取对数后加起来正好是红线，所以没有调到同样波动。"
ETF_NAME = {
    "USO": "USO 美国原油基金（WTI 近月期货）",
    "CPER": "CPER 铜基金（COMEX 铜期货）",
    "DBA": "DBA 农产品基金（谷物、软商品、牲畜期货）",
    "GSG": "GSG 综合商品基金（标普高盛商品指数期货，能源为主）",
}
PART = {
    "total": ("实际总回报（含费用）", "#c8553d", "solid", True),
    "spot": ("近月价格变化（现货的代理）", "#2f6fd0", "solid", False),
    "roll": ("换月收益（曲线：升水时为负）", "#8e6bbf", "solid", False),
    "bill": ("国库券利息（保证金之外的现金）", "#2a9d8f", "dash", False),
    "other": ("费用和其他（差额）", "#9aa5b1", "dash", False),
}
PART_DESC = {
    "total": "基金每天的含分红总回报，取对数后逐日相加",
    "spot": "持有的那个近月合约所在的价格水平怎么变：换月那天跳到新合约的价格，所以它就是“近月价格”的变化",
    "roll": "换月那天：旧合约价格 ÷ 新合约价格 取对数。远月更贵（升水 contango）就是负的，远月更便宜（贴水 backwardation）就是正的",
    "bill": "三个月国库券利率（DTB3）÷ 252，每个交易日一份；期货只要交保证金，其余的钱放在短债上",
    "other": "实际总回报减去上面三项：管理费、基金自己的换月日子和持仓（和近月不同）、拟合权重的误差",
}


def fund_chart(growth: pd.DataFrame, specs: dict, **kw) -> str:
    """The shared book chart of one fund and its parts, with a Sharpe for the fund itself only."""
    part = book_chart(
        growth, specs, kind="growth", same_vol="not-a-contest", not_a_contest=NOT_A_CONTEST, **kw
    )  # fmt: skip
    for a, b in (
        ("(isFinite(q.sharpe)?", "(b.key==='total'&&isFinite(q.sharpe)?"),
        ("(isFinite(q.sharpe_t)?", "(b.key==='total'&&isFinite(q.sharpe_t)?"),
    ):
        assert part.count(a) == 1, a
        part = part.replace(a, b)
    part, n = re.subn(
        r"；夏普 = .*?；t = ",
        "；夏普 = 每日收益减去三个月国库券利息，平均 × 252，除以它的标准差 × √252，只算基金的实际总回报，另外四条不能单独拿着，不算（记 —）；t = ",
        part,
    )
    assert n == 1
    part = part.replace(
        "l:NARROW?(K?38:46):62", "l:NARROW?58:62"
    )  # room for the axis name on a phone
    return re.sub(r"(图 \d) 里每本账", r"\1 里每条线", part)


def lead_box(page: Path) -> str:
    """The lead's note on the saved page, so that a rebuild keeps it."""
    m = page.is_file() and re.search(
        r'<section id="lead-note".*?</section>', page.read_text(encoding="utf-8"), re.S
    )
    return m[0] if m else ""


def s(x: float, d: int = 1) -> str:
    return ("+" if x > 0 else "−" if x < 0 else "") + f"{abs(x):.{d}f}"


def table(head: list, rows: list, cls: str = "") -> str:
    h = "".join(f"<th>{c}</th>" for c in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="wrap"><table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def main() -> None:
    sm = json.loads((OUT / "summary.json").read_text())
    parts = pd.read_csv(OUT / "parts_daily.csv.gz", index_col=0, parse_dates=True)
    carry = pd.read_csv(OUT / "curve_daily.csv.gz", index_col=0, parse_dates=True)
    ecarry = pd.read_csv(OUT / "etf_carry_daily.csv.gz", index_col=0, parse_dates=True)
    if max(parts.index.max(), carry.index.max()) > pd.Timestamp("2021-12-31"):
        raise SystemExit("a row after 2021-12-31")
    T, names, fits = sm["table"], sm["names"], sm["fits"]
    A = "全部 2010-06 到 2021-12"

    # table 1: each fund, each part, % a year
    per = ["全部 2010-06 到 2021-12", "2010-2014", "2015-2016", "2017-2019", "2020-2021"]
    rows = []
    for t in ETF_NAME:
        for p in per:
            x = T[t][p]
            rows.append(
                [
                    t if p == per[0] else "",
                    p + ("（CPER 从 2011-11-16）" if t == "CPER" and p in per[:2] else ""),
                ]
                + [s(x[k]) for k in ("total", "spot", "roll", "bill", "other")]
            )
        rows.append(
            [
                "",
                f"自成立起（{T[t]['自成立起']['from']} 到 2021-12-31）",
                s(T[t]["自成立起"]["total"]),
                "",
                "",
                "",
                "",
            ]
        )
    t1 = table(["基金", "时期", "实际总回报", "近月价格", "换月（曲线）", "国库券", "费用和其他"], rows, "num")

    # charts: one book_chart per fund, each part's growth of 1
    charts = []
    for i, t in enumerate(ETF_NAME):
        d = parts[[f"{t}_{k}" for k in PART]].dropna()
        d.columns = list(PART)
        growth = np.exp(d.cumsum())
        specs = {
            k: BookSpec(
                f"{MODEL[t]} {t} {v[0]}",
                PART_DESC[k],
                v[1],
                dash=v[2],
                main=v[3],
                excess=k != "total",
            )
            for k, v in PART.items()
        }
        start = str(d.index[0].date())
        charts.append(
            fund_chart(
                growth,
                specs,
                cash=growth["bill"].pct_change().fillna(0.0),
                presets=[
                    ("全程", start),
                    ("从 2015 年起", "2015-01-01"),
                    ("从 2017 年起", "2017-01-01"),
                    ("从 2020 年起", "2020-01-01"),
                ],
                element_id=f"bc{i + 1}",
                fig_label=f"图 {i + 2}",
                table_label=f"表 {i + 4}",
                caption=f"{ETF_NAME[t]}：把每一部分单独当成一本账，1 元变成多少（{start} 到 2021-12-31）。各部分取对数后相加正好等于实际总回报",
                include_style=(i == 0),
            )
        )

    # figure 1: heatmap of the average curve by root and year
    roots = list(sm["yearly_curve"])
    years = sorted({y for r in roots for y in sm["yearly_curve"][r]})
    z = [[sm["yearly_curve"][r].get(y, {}).get("carry") for y in years] for r in roots]
    sh = [
        [sm["yearly_curve"][r].get(y, {}).get("contango_share") for y in years]
        for r in roots
    ]
    labels = [f"{r} {names[r]}" for r in roots]
    text = [[("" if v is None else f"{v:+.0f}") for v in row] for row in z]
    hover = [
        [
            (
                f"{labels[i]} {years[j]}<br>近月对次月：每年 {z[i][j]:+.1f}%<br>升水的交易日占 {100 * sh[i][j]:.0f}%"
                if z[i][j] is not None
                else ""
            )
            for j in range(len(years))
        ]
        for i in range(len(roots))
    ]
    heat = {
        "z": z,
        "x": years,
        "y": labels,
        "text": text,
        "hover": hover,
    }
    # figure 7: carry lines, 21-session average
    sm_carry = (100 * carry.rolling(21, min_periods=10).mean()).round(2)
    sm_e = (100 * ecarry.rolling(21, min_periods=10).mean()).round(2)
    lines = {
        "dates": [str(d.date()) for d in sm_carry.index],
        "roots": [
            {
                "name": f"{r} {names[r]}",
                "y": [None if np.isnan(v) else v for v in sm_carry[r]],
                "on": r in ("CL", "NG", "HG", "GC", "ZC", "COFFEE"),
            }
            for r in sm_carry
        ],
        "edates": [str(d.date()) for d in sm_e.index],
        "etfs": [
            {
                "name": ETF_NAME[c.split("_")[0]],
                "y": [None if np.isnan(v) else v for v in sm_e[c]],
            }
            for c in sm_e
        ],
    }

    # table 2: each root over the whole window
    rp = sm["root_parts"]
    rows2 = [
        [
            f"{r} {names[r]}",
            s(rp[r][A]["ex"]),
            s(rp[r][A]["spot"]),
            s(rp[r][A]["roll"]),
            f"{100 * sm['contango_share_all'][r]:.0f}%",
            "pysystemtrade"
            if r in ("SUGAR11", "COFFEE", "COCOA", "COTTON2")
            else "CME",
        ]
        for r in rp
    ]
    t2 = table(["期货", "持有近月、每年（扣现金前）", "近月价格", "换月", "升水的交易日", "数据"], rows2, "num")
    # table 3: fitted weights
    rows3 = []
    for t in ("DBA", "GSG"):
        w = {k: v for k, v in fits[t]["weights"].items() if v > 0.0005}
        rows3.append(
            [
                t,
                "，".join(
                    f"{names[k]} {100 * v:.0f}%"
                    for k, v in sorted(w.items(), key=lambda x: -x[1])
                ),
                f"{100 * fits[t]['sum']:.0f}%",
                f"{fits[t]['r2_weekly']:.2f}",
            ]
        )
    t3 = table(["基金", "拟合出来的期货权重（每周超额收益，非负最小二乘）", "合计", "R²（每周）"], rows3)

    u, c, d_, g = (T[k][A] for k in ("USO", "CPER", "DBA", "GSG"))
    br = sm["bill_rate"]
    cs = sm["contango_share_all"]
    concl = f"""
<div class="concl"><b>结论：钱主要亏在曲线上，但方向和直觉相反：是升水（contango，远月比近月贵），不是贴水（backwardation）。</b>
2010-06 到 2021-12，四只商品基金的近月价格其实都是涨的（每年 {s(u['spot'])}% 到 {s(c['spot'])}%），是换月把它吃掉了：
<ul>
<li><b>USO 原油</b> 每年 {s(u['total'])}%：近月油价几乎没动（{s(u['spot'])}%：2010-06-07 每桶 71.4 美元，2021-12-31 是 75.2 美元），换月每年 {s(u['roll'])}%，国库券 {s(u['bill'])}%，其余 {s(u['other'])}%（大部分在 2020-2021：{s(T['USO']['2020-2021']['other'])}%，那年 USO 自己改了持仓）。</li>
<li><b>GSG 综合商品</b> 每年 {s(g['total'])}%：价格 {s(g['spot'])}%，换月 {s(g['roll'])}%。</li>
<li><b>DBA 农产品</b> 每年 {s(d_['total'])}%：价格 {s(d_['spot'])}%，换月 {s(d_['roll'])}%。</li>
<li><b>CPER 铜</b>（2011-11 起）每年 {s(c['total'])}%：价格 {s(c['spot'])}%，换月 {s(c['roll'])}%，其余 {s(c['other'])}%（2011-2014 年和自己的指数偏离大）。</li>
</ul>
<b>还有一半原因是利率。</b>期货只占用保证金，其余的钱放在国库券上；2000-2007 年国库券每年给 {br['2000-2007']:.1f}%，2010-06 到 2021-12 只有 {br['2010-06 到 2021-12']:.1f}%。以前“商品期货长期能赚钱”的经验里，有一块就是这份利息，零利率年代它没了。
<br><b>升水是常态，不是例外。</b>按交易日算，WTI 原油 {100 * cs['CL']:.0f}% 的日子在升水，天然气 {100 * cs['NG']:.0f}%，铜 {100 * cs['HG']:.0f}%，玉米 {100 * cs['ZC']:.0f}%，芝加哥小麦 {100 * cs['ZW']:.0f}%，咖啡 {100 * cs['COFFEE']:.0f}%，黄金 {100 * cs['GC']:.0f}%。贴水只在供应紧的年份出现：原油 2014、2018、2021，原糖 2010-2011。最贵的两段是 2015-2016 年油价暴跌后的库存过剩（USO 换月每年 {s(T['USO']['2015-2016']['roll'])}%）和 2020 年疫情（原油近月对次月每年 {sm['yearly_curve']['CL']['2020']['carry']:+.0f}%）。
</div>"""
    reading = f"""
<ul>
<li><b>对底仓意味着什么（观察到的，没有检验过）：</b>只要是“一直做多一篮子商品期货”，在这样的曲线下每年先付 2% 到 12% 的换月成本，价格要涨得比这更快才赚钱；这十一年半价格每年只涨了 0.4% 到 4.7%。G141 里商品模块在 10% 波动下夏普 −0.20，和这个拆解一致。</li>
<li><b>可以换成按曲线持有：</b>只拿贴水的品种，或按“近月对次月”的斜率排序多贴水、少升水（carry，文献里有记录：Koijen 等 2018，Erb 与 Harvey 2006，Gorton、Hayashi 与 Rouwenhorst 2013）。这是一个新想法，要先写卡、做 EDA，算一次试验，这里没有测。它和 IDEA-067 不同：那张卡在 31 个期货里按 carry 多空排序（G64、G66 做过 EDA，研究员因为独立下注太少建议关闭）；这里说的是底仓的商品模块只在曲线不升水时持有。还有一个前提：CME 数据停在 2026-10 月下旬，要拿曲线做信号，先得有每天更新的曲线来源。</li>
<li><b>黄金单独看：</b>黄金期货的升水每年只有 {min(abs(v['carry']) for v in sm['yearly_curve']['GC'].values()):.1f}% 到 {max(abs(v['carry']) for v in sm['yearly_curve']['GC'].values()):.1f}%，大致等于利率，也就是资金成本，不是库存过剩；GLD 拿的是金条，不换月。它和原油、农产品不是一类东西。</li>
<li><b>换远一点的月份差别不大：</b>原油近月对第三个月的斜率只比近月对次月平一点（2016 年每年 {sm['yearly_curve']['CL']['2016']['carry13']:+.1f}% 对 {sm['yearly_curve']['CL']['2016']['carry']:+.1f}%，2020 年 {sm['yearly_curve']['CL']['2020']['carry13']:+.1f}% 对 {sm['yearly_curve']['CL']['2020']['carry']:+.1f}%）。</li>
</ul>"""
    method = f"""
<p><b>先说怎么拆。</b>一只商品基金拿的是期货，不是现货。拿着一个合约，它到期前要卖掉、换成下一个月的合约（换月）。所以基金的回报可以拆成四块，取对数后正好加起来：</p>
<p class="formula">实际总回报 = 近月价格的变化 + 换月收益 + 国库券利息 + 费用和其他</p>
<ul>
<li><b>近月价格</b>：一直盯着当时持有的那个近月合约的价格。没有真正的现货价，近月价格是常用的代理。例：WTI 近月 2010-06-07 每桶 71.4 美元，2021-12-31 是 75.2 美元，所以这十一年半“价格”几乎没贡献。</li>
<li><b>换月收益</b>：换月那天，旧合约价格 ÷ 新合约价格，取对数。比如旧合约 50 美元、新合约 51 美元（升水），这一次就亏 ln(50/51) ≈ −2%；一年换 12 次，曲线一直这样就是每年约 −24%。远月便宜（贴水）就反过来赚。</li>
<li><b>曲线斜率</b>（图 1、图 6）：近月对次月 = (ln 近月 − ln 次月) × 365 ÷ 两个到期日相隔的天数，年化。正数是贴水（做多赚），负数是升水（做多亏）。和主管给的 (F₁/F₂ − 1) × 12 ÷ 相隔月数是一回事，只是用对数、按天算（Koijen 等 2018 的 carry）。</li>
<li><b>国库券利息</b>：三个月国库券利率（DTB3）÷ 252，每个交易日一份，和复核用的现金一样。</li>
<li><b>费用和其他</b>：实际总回报减去前三项。包括管理费，基金自己的换月日子（USO 在到期前约两周、分四天换；2020 年 4 月以后分散到更远的月份），以及下面的近似误差。</li>
</ul>
<p><b>每只基金对应哪些期货。</b>USO 用 WTI 原油近月（平台的连续合约，按持仓量换月）。CPER 用 COMEX 铜的活跃月份（它的指数在几个近月里挑，近似）。DBA 和 GSG 的指数权重会变，这里用“风格分析”近似：拿基金每周的超额收益，对各期货每周的超额收益做非负最小二乘，得到一组权重（表 3），R² 分别是 {fits['DBA']['r2_weekly']:.2f} 和 {fits['GSG']['r2_weekly']:.2f}。GSG 里伦敦金属交易所的铝、锌、镍、铅不在数据里，它们落进“费用和其他”。</p>
<p><b>数据和时间。</b>CME 日结算价（已签收），从 2010-06-07 起，这是数据的第一天；所以 2008-2010 年不在拆解里（pysystemtrade 的数据能往前补，需要的话再做）。原糖、咖啡、可可、棉花不在 CME 数据里，ICE 的数据从 2018-12 才有、而且是收盘价不是结算价，所以用 pysystemtrade 的持有合约和下一个合约（2010-06 以后的每日价格不在签收范围内），来源混用。只读到 2021-12-31（这一族账本的训练期），2022 年以后一天也没读。这是描述性研究，没有试验，每次计算记在 <code>looks.jsonl</code>。</p>"""

    page = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>商品期货的曲线：训练期里商品基金为什么几乎没赚钱</title>
{plotly_script()}
<style>
body{{font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;max-width:1180px;margin:0 auto;padding:22px 22px 60px;color:#191919;line-height:1.65;font-size:15px}}
h1{{font-size:24px;margin:6px 0 4px}} h2{{font-size:19px;margin:34px 0 8px;border-bottom:1px solid #ddd;padding-bottom:4px}}
.note{{color:#5f5f5f;font-size:13.5px}} .cap{{font-weight:600;margin:16px 0 4px;font-size:14px}}
.concl{{background:#fff7f2;border-left:4px solid #c8553d;padding:10px 16px;margin:14px 0}}
.quote{{color:#444;border-left:3px solid #bbb;padding-left:10px}}
.formula{{font-size:16px;text-align:center;background:#f6f6f4;padding:8px;border-radius:4px}}
.wrap{{overflow-x:auto}} table{{border-collapse:collapse;font-size:13.5px;margin:4px 0}}
th,td{{border-bottom:1px solid #e4e4e4;padding:5px 9px;text-align:left;vertical-align:top}} th{{background:#f6f6f4}}
table.num td:nth-child(n+3){{text-align:right;font-variant-numeric:tabular-nums}}
code{{background:#f0f0ee;padding:1px 4px;border-radius:3px}}
@media(max-width:700px){{.bc-table th:first-child,.bc-table td:first-child{{min-width:130px}}}}
@media(max-width:520px){{body{{padding:14px 10px 40px}}h1{{font-size:20px}}}}
</style></head><body>
<h1>商品期货的曲线：训练期里商品基金为什么几乎没赚钱</h1>{lead_box(HERE / "commodity_curves.html")}{SIGNOFF_NOTE}
<!-- 这里留给主管的读法 -->
<p class="note">研究员 base-book-components，主管目标 G145，2026-12-16。描述性研究（不是试验），数据到 2021-12-31。方案 <code>plan.md</code> 在算任何拆解之前提交（4ffecaed）。所有数字是这次新算的（curves.py，2026-12-16 11:26）。</p>
<p class="quote">你的问题（语音，主管转述）：“你能帮我看一下商品期货的这个 curve…从零八年到二零二零年几乎就没怎么赚钱…是因为这个商品期货的 curve 是 backwardation。”</p>
{concl}

<h2>1. 怎么拆（先读这一节再看图）</h2>
{method}

<h2>2. 一张表：每只基金每年的回报拆成四块</h2>
<p class="cap">表 1　每年 %（对数，年化；四块相加 = 实际总回报，可能差 0.01 的四舍五入）。图下的表用复合的“每年”，所以数字略不同：USO 对数每年 −13.6% 等于复合每年 −12.7%</p>
{t1}
<p class="note">USO 的“费用和其他”在 2020-2021 是 {s(T['USO']['2020-2021']['other'])}%：2020 年 4 月原油近月跌到负价前后，USO 把持仓挪到更远的月份、还做了合股，和“拿近月”的模型差得远。CPER 在 2011-2014 的 {s(T['CPER']['2010-2014']['other'])}%：它早年规模小、成交稀（平台的数据例外表里记着 2012 年和 2014-2015 年的零成交日），也不是一直拿活跃月份。</p>
<p class="note">数据问题（主管 12-16 查出，已核对）：CPER 在 2014-12-04 和 2015-02-02 各有一个坏价，当天零成交、开高低收都一样，跌 −33.1% 和 −28.7%，第二天又涨回 +49.9% 和 +45.7%；同几天 COMEX 铜近月只动了 +1.5% 和 −0.2%。对数下两天几乎抵消，所以本页 CPER 的分解基本不受影响。按引擎的算法（拿存下来的仓位），它们对记录的底仓（run d8cba4eb）是 −1.1 个基点，对 G137 候选是 −4.0 个基点，都在 2015-02-02 这一天；2014-12-04 前后两本账都没拿 CPER。扫了数据湖里 114 只 ETF 和 6 只 VIX 产品，到 2025-09-30，没有别的坏价。已记进数据台账（ETF-KI-2、ETF-KI-7），数据本身没改，改不改由 owner 签。</p>

<h2>3. 曲线长什么样：每个品种、每一年</h2>
<p class="cap">图 1　近月对次月的斜率，每年平均（% 一年；蓝 = 贴水，做多赚；红 = 升水，做多亏；悬停看升水的交易日占比）</p>
<div id="heat"></div>
<p class="note">看法：红色占了大部分格子。天然气和瘦肉猪的升水很深，但它们的曲线有季节性（冬天的气、夏天的猪更贵），换月亏的一部分是季节价差，不全是“库存成本”。黄金和白银每年只有 −0.3% 到 −3.3%，大致是利率。</p>
<p class="cap">表 2　每个期货：一直拿近月并按时换月，2010-06 到 2021-12 每年多少（扣现金之前，%），拆成价格和换月</p>
{t2}

<h2>4. 每只基金：四块各自的 1 元增长</h2>
<p class="note">每张图把四块当成四本“账”：只拿价格那一块、只拿换月那一块……各自 1 元变成多少。红线是基金的实际总回报。起点可以调，下面的表跟着变。这五条线是同一份回报和它的四块，不比谁好，所以没有调到同样波动；表里只给实际总回报算夏普。看法：紫线（换月）在 USO、GSG、DBA 里几乎一路往下走，2015-2016 和 2020 年走得最陡；蓝线（价格）上下大起大落，十一年半下来是涨的（USO 几乎持平，CPER 涨得最多）。USO 的灰线在 2020 年 4 月先跳后落：那几天 USO 自己的换月和持仓和“拿近月”的模型不同步。</p>
<p class="note">图和图下面的表从第一天收盘算起，不含第一天当天的涨跌。所以 DBA 在这里是 −11.3%，按全部日子算是 −12.1%；另外三只差不到 0.1 个百分点。</p>
<p class="note">2026-12-24：图 2 到图 5 用同一份存下的每日收益重画，只多算了四只基金的夏普和 t，其他数字没有变。</p>
{''.join(charts)}

<h2>5. 曲线随时间怎么变</h2>
<p class="cap">图 6　近月对次月的斜率，21 个交易日平均（% 一年；0 以上贴水，0 以下升水）。点图例打开其他品种</p>
<div id="lines"></div>
<p class="cap">图 7　每只基金持有的曲线：按它对应的期货和权重加权的斜率（21 日平均）</p>
<div id="elines"></div>

<h2>6. DBA 和 GSG 拿的是什么（近似）</h2>
<p class="cap">表 3　风格分析拟合出来的权重，2010-06 到 2021-12</p>
{t3}
<p class="note">DBA 的指数大致是谷物、软商品、牲畜各一份，拟合出来接近（玉米、大豆、原糖、咖啡、可可、活牛各约 11%-14%）。GSG 能源占大约 {100 * sum(fits['GSG']['weights'][k] for k in ('CL', 'BZ', 'HO', 'RB', 'NG')):.0f}%，这和标普高盛指数以能源为主一致。权重是近似，合计不到 100% 的部分和缺的金属都落在“费用和其他”。</p>

<h2>7. 读法</h2>
{reading}
<p class="note">没做的：2008-2010 年（CME 数据从 2010-06 起）；按曲线持有的策略没有回测，它要先写卡、做 EDA，算一次试验。</p>

<script>
const H={json.dumps(heat, ensure_ascii=False)};
const NARROW=window.innerWidth<700;
Plotly.newPlot('heat',[{{type:'heatmap',z:H.z,x:H.x,y:H.y,text:H.text,texttemplate:'%{{text}}',hovertext:H.hover,hoverinfo:'text',
 colorscale:[[0,'#b2182b'],[0.35,'#ef8a62'],[0.5,'#f7f7f7'],[0.65,'#67a9cf'],[1,'#2166ac']],zmid:0,zmin:-40,zmax:40,colorbar:{{title:{{text:'% 一年'}}}}}}],
 {{height:NARROW?720:640,margin:{{l:NARROW?110:150,r:10,t:10,b:40}},xaxis:{{type:'category'}},yaxis:{{autorange:'reversed'}},font:{{family:'-apple-system,"PingFang SC",sans-serif',size:12}}}},{{responsive:true,displaylogo:false}});
const L={json.dumps(lines, ensure_ascii=False)};
Plotly.newPlot('lines',L.roots.map(r=>({{x:L.dates,y:r.y,name:r.name,mode:'lines',line:{{width:1.3}},visible:r.on?true:'legendonly',hovertemplate:'%{{y:.1f}}%'}})),
 {{height:NARROW?640:520,margin:{{l:50,r:10,t:10,b:40}},hovermode:'x unified',yaxis:{{title:{{text:'% 一年'}},zeroline:true,zerolinecolor:'#333',range:[-80,60]}},
  legend:{{orientation:'h',y:-0.12}},font:{{family:'-apple-system,"PingFang SC",sans-serif',size:12}}}},{{responsive:true,displaylogo:false}});
Plotly.newPlot('elines',L.etfs.map(r=>({{x:L.edates,y:r.y,name:r.name,mode:'lines',line:{{width:1.5}},hovertemplate:'%{{y:.1f}}%'}})),
 {{height:NARROW?520:420,margin:{{l:50,r:10,t:10,b:40}},hovermode:'x unified',yaxis:{{title:{{text:'% 一年'}},zeroline:true,zerolinecolor:'#333',range:[-60,30]}},
  legend:{{orientation:'h',y:-0.15}},font:{{family:'-apple-system,"PingFang SC",sans-serif',size:12}}}},{{responsive:true,displaylogo:false}});
</script>
</body></html>
"""
    (HERE / "commodity_curves.html").write_text(page)
    print("commodity_curves.html", round(len(page.encode()) / 1e6, 2), "MB")


if __name__ == "__main__":
    main()
