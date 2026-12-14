"""Owner page and report tables of the daily futures flow table (G135, 2026-12-14).

    PYTHONPATH=. python docs/data/history/2026-12-14_cme_daily_flow/build_page.py

Reads the built table, its manifest and the recorded verification; computes no feature and reads
no feature against a return. Writes ``report.html`` (Chinese, for the owner) beside this file and
prints the ES roll dates for the Markdown report.
"""

from __future__ import annotations

import json
from pathlib import Path

import plotly.graph_objects as go
from plotly.offline import get_plotlyjs

from alpha_research.quant_data.futures import flow_features as ff
from alpha_research.quant_data.qconfig import QuantDataSettings

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
RUN = REPO / "data/verification" / ff.SLUG / "2026-12-14" / "report.json"
NAMES = {
    "ES": "标普 500",
    "NQ": "纳指 100",
    "RTY": "罗素 2000",
    "ZN": "十年期国债",
    "CL": "原油",
    "NG": "天然气",
    "GC": "黄金",
    "SI": "白银",
    "HG": "铜",
    "ZC": "玉米",
    "ZS": "大豆",
    "ZW": "小麦",
}
CLOCK = {
    "CL": "09:00–14:30",
    "NG": "09:00–14:30",
    "GC": "08:20–13:30",
    "SI": "08:25–13:25",
}
CLOCK |= {"HG": "08:10–13:00", "ZN": "08:20–15:00"}
CLOCK |= {r: "09:30–16:00" for r in ("ES", "NQ", "RTY")}
CLOCK |= {r: "09:30–14:15" for r in ("ZC", "ZS", "ZW")}
BLUE, ORANGE, GRAY = "#0969da", "#d1690e", "#8c959f"


def table_html(head: list[str], rows: list[list], caption: str) -> str:
    top = "".join(f"<th>{h}</th>" for h in head)
    body = "".join(
        "<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows
    )
    return (
        f'<p class="cap">{caption}</p><div class="scroll"><table><thead><tr>{top}</tr>'
        f"</thead><tbody>{body}</tbody></table></div>"
    )


def chart(fig: go.Figure, name: str, height: int) -> str:
    fig.update_layout(
        template="plotly_white",
        height=height,
        margin=dict(l=60, r=20, t=20, b=50),
        font=dict(family="PingFang SC, Microsoft YaHei, sans-serif", size=13),
        legend=dict(orientation="h", y=1.08),
    )
    return fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        div_id=name,
        config={"displaylogo": False, "responsive": True},
    )


def main() -> None:
    settings = QuantDataSettings.from_env()
    t = ff.read_table(settings=settings)
    build = json.loads((ff.table_root(settings) / "_build_manifest.json").read_text())
    run = json.loads(RUN.read_text())
    checks = {c["name"]: c for c in run["checks"]}
    t["ok"] = t["ofi"].notna()
    es = t[t["root"] == "ES"].set_index("date")
    day = es.loc["2020-03-12"]

    # Worked example: minutes of one day, classified by the builder itself.
    bars = ff.load_bars("ES", settings=settings)
    bars = bars[
        (bars["trade_date"] == "2020-03-12") & (bars["contract"] == day["contract"])
    ]
    m = ff.classify(bars.sort_values("ts_event").assign(ts=bars["ts_event"]))
    m["clock"] = m["ts"].dt.tz_convert("America/New_York")
    m["net"] = 2 * m["buy"] - m["volume"]
    sigma = float(m["dp"].std())
    at = {
        x: m[m["clock"].dt.strftime("%m-%d %H:%M") == f"03-12 {x}"].iloc[0]
        for x in ("12:01", "15:59", "09:30")
    }

    # 图 2
    share = t.groupby(["root", t["date"].dt.month])["ok"].mean().unstack()
    share = 100 * share.loc[list(NAMES)]
    labels = [f"{r} {NAMES[r]}" for r in share.index]
    f1 = go.Figure(
        go.Heatmap(
            z=share.to_numpy(),
            x=[f"{k} 月" for k in share.columns],
            y=labels,
            zmin=0,
            zmax=100,
            colorscale=[[0, "#fff1e5"], [0.5, "#80ccff"], [1, "#0550ae"]],
            text=share.round(0).astype(int).to_numpy(),
            texttemplate="%{text}",
            colorbar=dict(title="%"),
            hovertemplate="%{y}，%{x}：%{z:.1f}% 的交易日有特征<extra></extra>",
        )
    )
    f1.update_yaxes(autorange="reversed")

    # 图 4
    rolls = es[es["rolled"]]
    f2 = go.Figure(
        go.Scatter(
            x=rolls.index,
            y=100 * rolls["volume_share"],
            mode="markers",
            marker=dict(color=BLUE, size=8),
            name="换月当天，新合约占三张合约总成交量的比例",
            customdata=rolls["contract"],
            hovertemplate="%{x|%Y-%m-%d} 换到 %{customdata}，占 %{y:.0f}%<extra></extra>",
        )
    )
    f2.add_hline(y=50, line_dash="dot", line_color=GRAY)
    f2.update_yaxes(title="新合约占比（%），线性坐标", range=[40, 100])

    # 图 3
    # Monthly medians, not the vendor's daily series: this page sits in a public repo.
    gc = t[t["root"] == "GC"].assign(month=lambda d: d["date"].dt.to_period("M"))
    by_month = gc.groupby(["month", "ok"])["volume"].median().reset_index()
    f3 = go.Figure()
    for flag, color, label in ((True, BLUE, "有特征的天"), (False, ORANGE, "特征留空的天")):
        g = by_month[by_month["ok"] == flag]
        f3.add_scatter(
            x=g["month"].dt.to_timestamp(),
            y=g["volume"],
            mode="markers",
            marker=dict(size=7, color=color),
            name=label,
            hovertemplate="%{x|%Y-%m}：中位数 %{y:,.0f} 手<extra></extra>",
        )
    f3.update_yaxes(title="日成交量（手），对数坐标", type="log")

    # 图 1
    half = m.groupby(m["clock"].dt.floor("30min"))["net"].sum()
    f4 = go.Figure(
        go.Bar(
            x=half.index.tz_localize(None),
            y=half.to_numpy(),
            marker_color=[BLUE if v > 0 else ORANGE for v in half],
            hovertemplate="%{x|%m-%d %H:%M} 起半小时：%{y:,.0f} 手<extra></extra>",
        )
    )
    f4.update_yaxes(title="净买量（手），线性坐标")
    f4.update_xaxes(title="纽约时间", tickformat="%m-%d %H:%M")

    def pct(x: float, digits: int = 2) -> str:
        return f"{100 * x:+.{digits}f}%"

    vwap = day["day_close"] * (1 + day["vwap_gap"])
    features = [
        ["signed_volume", "净买量", "每分钟成交量按价格涨跌分成买和卖，全天相加，买减卖。", f"{day['signed_volume']:,.0f} 手：估计卖方多出近 20 万手"],
        ["ofi", "买卖失衡", "净买量除以全天成交量，所以不同品种、不同年份能放在一起比。", f"{pct(day['ofi'], 1)}：每 100 手里卖方多 5 手左右"],
        ["vpin", "成交毒性", "把成交量切成等量的桶，看每一桶里买卖有多一边倒，不分方向，取最近 50 桶平均。", f"{day['vpin']:.2f}：平均每桶 27% 是单边量"],
        ["down_up_volume", "跌量比涨量", "价格下跌的分钟一共成交多少，除以上涨的分钟。", f"{day['down_up_volume']:.2f}：下跌的分钟多成交 11%"],
        ["vwap_gap", "均价减收盘", "当天平均成交价比收盘高多少。正数说明收盘低于大多数人的成交价。", f"{pct(day['vwap_gap'])}：平均成交在 {vwap:,.0f} 点，收盘 {day['day_close']:,.2f} 点"],
        ["last_hour_return", "最后一小时收益", "日盘结束前 60 分钟的涨跌。", pct(day["last_hour_return"])],
        ["last_hour_volume_share", "最后一小时量占比", "这 60 分钟占日盘成交量多少。", f"{100 * day['last_hour_volume_share']:.1f}%"],
        ["overnight_return", "隔夜收益", "昨天日盘收盘到今天日盘开盘，同一张合约。", pct(day["overnight_return"])],
        ["day_return", "日盘收益", "今天日盘开盘到收盘。", pct(day["day_return"])],
        ["realized_vol", "日内波动率", "用日盘里每 5 分钟的涨跌算当天波动，再换成一年的。", f"{100 * day['realized_vol']:.0f}%"],
        ["realized_vol_ratio", "波动率跳升", "今天的波动率除以前 20 个可用交易日的平均。", f"{day['realized_vol_ratio']:.2f} 倍"],
    ]  # fmt: skip
    feature_rows = [
        [f"<b>{b}</b><br><code>{a}</code>", c, d] for a, b, c, d in features
    ]

    usable = []
    for root in NAMES:
        g = t[t["root"] == root]
        detail = checks[f"coverage_{root}"]
        usable.append(
            [
                f"{root} {NAMES[root]}",
                f"{g['date'].min().date()}",
                f"{len(g):,}",
                f"{g['ok'].mean():.1%}",
                f"{detail['detail']['front_not_in_bars']:,}",
                detail["detail"]["partial_days"],
                CLOCK[root],
                detail["status"],
            ]
        )

    expiry = rolls.reset_index()[["date", "contract", "volume_share"]]
    per_year = expiry.groupby(expiry["date"].dt.year)["date"].apply(
        lambda s: "、".join(d.strftime("%m-%d") for d in s)
    )
    roll_rows = [[y, v] for y, v in per_year.items()]

    gaps = checks["sessions_without_a_row"]["detail"]
    silent = set(gaps["without_a_vendor_mark"])
    gap_rows = [
        [d, "、".join(r), "没有标记" if d in silent else "供应商已标记"]
        for d, r in gaps["dates"].items()
    ]
    partial = checks["vendor_degraded_rows"]["detail"]["blanked_as_partial"]
    n_partial = sum(len(v) for v in partial.values())

    hand = [c for n, c in checks.items() if n.startswith("by_hand")]
    worst = max(c["detail"]["largest_relative_gap"] for c in hand)
    settle = checks["day_close_against_settle_bp"]["detail"]["median"]
    clock = checks["row_complete_by_18_00_new_york"]["detail"]
    va7 = checks["va_007_days_not_doubled"]["detail"]
    check_rows = [
        ["来源", "分钟线和已签收的版本一致；15 个文件的校验码没有变", "PASS"],
        ["结构", f"{build['rows']:,} 行，每个品种每天一行，没有重复；数值都在定义允许的范围内", "PASS"],
        ["最后一天", "2026-10-26 只有半截，已丢掉；表到 2026-10-23", "PASS"],
        ["曾经翻倍的四天", f"成交量除以清算成交量，最大 {max(x['max'] for x in va7.values()):.2f}。如果还翻倍，会接近 2", "PASS"],
        ["手算", f"从供应商原始文件另写一套逐分钟循环，算了 {len(hand)} 天、每天 17 个数。和表的最大相对差 {worst:.0e}", "PASS"],
        ["不偷看未来", "把数据截到 2015-06 重算 ES 和 GC，{:,} 行和完整的表逐位相同".format(sum(x["rows"] for x in checks["no_look_ahead_truncation"]["detail"].values())), "PASS"],
        ["收盘价", f"日盘收盘和交易所结算价的差，各品种中位数 {min(settle.values()):.1f} 到 {max(settle.values()):.1f} 个基点", "PASS"],
        ["完成时间", f"没有一行晚于纽约 18:00；2016 年以来 {100 * clock['share_ending_by_17:01_since_2016']:.2f}% 在 17:01 前结束", "PASS"],
        ["换月", "ES 和 ZN 每个完整年份都是 4 次", "PASS"],
        ["缺交易日", f"{len(gap_rows)} 个日期有品种整天没有分钟线，原始文件里也没有", "WARN"],
        ["半天数据", f"{len(partial)} 个日期、{n_partial} 行只有部分分钟，特征留空", "WARN"],
        ["主力合约缺失", "黄金、白银、铜、大豆每年固定几个月，见表 4", "WARN"],
        ["偏短的交易日", "9 个普通交易日分钟数不到平时七成，有几个是 2020 年 3 月的熔断日。保留", "WARN"],
        ["成交量对照", "只有 NG 2017-08-31 一天高于清算成交量的 1.5 倍（1.76）。原始文件不像翻倍，原因没有查明", "WARN"],
        ["三个太薄的品种", "ZQ、SR3、SDA 按同一条线会是 FAIL。读表程序默认拒绝它们", "WARN"],
    ]  # fmt: skip
    counts = run["counts"]

    a, b, c = at["12:01"], at["15:59"], at["09:30"]
    made = "2026-12-14 22:02"
    provenance_table = table_html(
        ["内容", "类别", "产生于（新加坡时间）", "数据截至"],
        [
            [
                "1 分钟线，88,644,491 行",
                "已签收的旧数据（2026-10-28 签收，WARN）",
                "2026-10-27 入湖",
                "2026-10-23（完整日）",
            ],
            [f"日频特征表，{build['rows']:,} 行", "新计算，不是回测", made, "2026-10-23"],
            ["表 6 的核对结果", "新计算", made, "2026-10-23"],
            ["图 1 和第 2 节的例子", "新计算，只用 ES 2020-03-12 这一天", "2026-12-14 晚", "2020-03-12"],
        ],
        "表 1　每个数字是什么时候产生的",
    )
    example_table = table_html(
        ["时间（纽约）", "价格变动", "除以标准差", "归为买的比例", "成交量", "净买量"],
        [
            [
                "12:01",
                f"{a['dp']:+.2f} 点",
                f"{a['dp'] / sigma:+.2f}",
                f"{a['buy'] / a['volume']:.1%}",
                f"{a['volume']:,} 手",
                f"{a['net']:+,.0f} 手",
            ],
            [
                "15:59",
                f"{b['dp']:+.2f} 点",
                f"{b['dp'] / sigma:+.2f}",
                f"{b['buy'] / b['volume']:.1%}",
                f"{b['volume']:,} 手",
                f"{b['net']:+,.0f} 手",
            ],
            [
                "全天",
                "",
                "",
                "",
                f"{day['volume']:,.0f} 手",
                f"{day['signed_volume']:+,.0f} 手",
            ],
        ],
        "表 2　两分钟的算法，和全天的合计",
    )
    html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CME 期货分钟线降到日频：特征表验收</title>
<style>
body{{font-family:"PingFang SC","Microsoft YaHei",sans-serif;max-width:940px;margin:0 auto;padding:20px 16px 60px;line-height:1.75;color:#1f2328;background:#fff}}
h1{{font-size:25px;line-height:1.35}} h2{{font-size:20px;margin-top:44px;border-bottom:1px solid #d0d7de;padding-bottom:6px}}
table{{border-collapse:collapse;width:100%;font-size:14px}} th,td{{border-bottom:1px solid #d0d7de;padding:7px 9px;text-align:left;vertical-align:top}}
th{{background:#f6f8fa}} .scroll{{overflow-x:auto}} .cap{{font-weight:600;margin:24px 0 6px}} code{{font-size:12.5px;color:#57606a}}
.note{{color:#57606a;font-size:14px}} .toc{{background:#f6f8fa;border-radius:6px;padding:10px 18px;font-size:14.5px}}
</style><script>{get_plotlyjs()}</script></head><body>
<h1>CME 期货分钟线降到日频：特征表验收</h1>
<p class="note">研究员 env-arm64，任务 G135。本页只讲数据，没有看任何特征和收益的关系，也没有策略，所以没有回测曲线。数据截至 2026-10-23。</p>

<h2 id="s1">1. 结论</h2>
<p><b>表可以用，建议按 WARN 签收 12 个品种，另外 3 个不用。</b>核对 {counts['PASS']} 项通过、{counts['WARN']} 项 WARN、没有 FAIL。
六个交易日从原始文件手算，和程序的结果一致。</p>
<p><b>最大的弱点是黄金、白银、铜和大豆每年有固定的空档。</b>我们买的分钟线只含最近到期的三张合约。黄金 8、9 月真正在交易的是 12 月合约，
它不在这三张里。这些天特征留空，没有用别的合约代替。标普、纳指、罗素、十年期国债、原油、天然气、玉米和小麦没有这个问题。</p>
<p><b>买卖方向是估计出来的。</b>数据里没有买一卖一价，也没有成交方向。“买量”是从每分钟的价格涨跌推断的。</p>

{provenance_table}

<div class="toc"><b>目录</b><br>
<a href="#s1">1. 结论</a>（表 1）　<a href="#s2">2. 怎么做的</a>（表 2、图 1）　<a href="#s3">3. 十一个特征</a>（表 3）<br>
<a href="#s4">4. 哪些品种、哪些月份能用</a>（图 2、表 4、图 3）　<a href="#s5">5. 换月</a>（图 4、表 5）<br>
<a href="#s6">6. 查了什么</a>（表 6、表 7）　<a href="#s7">7. 弱点</a>　<a href="#s8">8. 顺带看到的</a>　<a href="#s9">9. 需要你决定的</a></div>

<h2 id="s2">2. 怎么做的</h2>
<p><b>第一步，定“一天”。</b>用 CME 的交易日：从前一天纽约 18:00 到当天 17:00，约 23 小时。节假日的夜盘并入下一个交易日。</p>
<p><b>第二步，选合约。</b>每天取成交量最大的那张，只能往后换，不能换回去。</p>
<p><b>第三步，算特征。</b>“成交了什么”用全天 23 小时，“什么时候成交的”用日盘。日盘时间每个品种不同，见表 4。</p>
<p><b>第四步，什么时候知道。</b>一行要到纽约 17:00 才完整，2016 年以前是 17:15 或 17:30。<b>美股 16:00 收盘时还不完整，
所以不能拿当天这一行去做当天收盘的交易</b>，最早用在当晚 18:00 期货重新开盘，或者第二天开盘。谷物在 14:20 就完整了。</p>
<p><b>例子：怎么估计谁在买。</b>做法叫批量成交量分类（AFML 第 19 章）。直觉是：一分钟里价格涨得越多，这分钟的成交就越像是买方推动的。
拿 ES 在 2020-03-12 的两分钟来算。那天一分钟的价格变动，标准差是 {sigma:.2f} 点。</p>
{example_table}
<p>12:01 只跌了半点，几乎算买卖各半。15:59 跌了近 10 点，几乎全算卖。比例用的是正态分布的累计概率。把当天 {int(day['n_bars']):,} 分钟加起来，就是表 3 的净买量。</p>
<p class="cap">图 1　ES 2020-03-12 每半小时的净买量</p>
{chart(f4, "fig1", 360)}
<p class="note">蓝色是买方多，橙色是卖方多。15:59 这一分钟就占了全天净卖量的 {b['net'] / day['signed_volume']:.0%}，所以日度数字可能由很少几分钟决定。</p>
<p><b>成交毒性（VPIN）。</b>一桶的大小是前 20 个可用交易日平均成交量的 1/50。那天一桶是 {day['vpin_bucket']:,.0f} 手，全天装满 {int(day['n_buckets'])} 桶，取最后 50 桶平均。</p>

<h2 id="s3">3. 十一个特征</h2>
{table_html(["特征", "一句话解释", "ES 在 2020-03-12"], feature_rows, "表 3　每个特征的意思和一个真实的数")}
<p class="note">另外还有开高低收、成交量、分钟数、合约代码和几个质量标记。公式写在代码文件开头。</p>

<h2 id="s4">4. 哪些品种、哪些月份能用</h2>
<p class="cap">图 2　有特征的交易日占比，按品种和月份（%）</p>
{chart(f1, "fig2", 470)}
<p class="note">深色是齐全，浅色是空档。黄金缺 8、9 月；白银和铜缺 9 月和 12 月；大豆 6、7 月缺一部分。</p>
{table_html(["品种", "开始", "行数", "有特征", "主力合约不在数据里（行）", "只有半天数据（行）", "日盘（纽约）", "结果"], usable, "表 4　每个品种的可用程度")}
<p class="cap">图 3　黄金：我们数据里成交量最大的那张合约，一天成交多少（每月的中位数）</p>
{chart(f3, "fig3", 400)}
<p class="note">橙色点每年夏天往下掉：留空的天中位数 {gc[~gc['ok']]['volume'].median():,.0f} 手，有特征的天 {gc[gc['ok']]['volume'].median():,.0f} 手。这说明那时市场已经在做 12 月合约，我们的数据里却没有它。把这些点当成黄金市场会得出错误的信号。</p>

<h2 id="s5">5. 换月</h2>
<p>规则是当天成交量最大的合约。我先试过用前一天的成交量来选，结果换月当天会留在快到期的旧合约上，最差时只占总成交量的 4%（黄金 2018-01-30），所以改成当天。</p>
<p class="cap">图 4　ES 每次换月当天，新合约占多少成交量</p>
{chart(f2, "fig4", 360)}
{table_html(["年份", "换月日期"], roll_rows, f"表 5　ES 的 {len(rolls)} 次换月日期")}
<p class="note">都落在到期那一周的周一或前一周的周五附近，每个完整年份 4 次。</p>

<h2 id="s6">6. 查了什么</h2>
{table_html(["检查", "结果", "评级"], check_rows, f"表 6　核对结果（{sum(counts.values())} 项归成 {len(check_rows)} 行）")}
{table_html(["日期", "没有分钟线的品种", "供应商"], gap_rows, "表 7　整天没有分钟线的日期")}
<p>2012-09-12、2014-10-03 和 2014-12-31 是新发现的：供应商没有标记，原始文件里确实没有。我没有补数据，这些天就没有行。缺口后一天的隔夜收益也留空，因为它会跨好几天。</p>
<p><b>2020-02-27 和 02-28 要特别记住。</b>十年期国债、原油、金属和谷物这两天只有部分分钟，特征留空。股指期货（ES、NQ、RTY）是完整的。</p>

<h2 id="s7">7. 弱点</h2>
<ul>
<li><b>方向是估计。</b>没有真实的成交方向可以对照，所以我没法说估得有多准。</li>
<li><b>停牌和熔断之后的第一分钟会失真。</b>2020-03-12 的 09:30 一分钟变动 {c['dp']:+.2f} 点，{c['volume']:,} 手几乎全算成卖。2020-03-16 这类熔断日的分钟数也只有平时的一半左右。</li>
<li><b>黄金、白银、铜有约两成的天没有特征。</b>跨过空档时，“前 20 天”取的是空档之前的天，最长会隔两个月。</li>
<li><b>提前收盘的日子</b>没有最后一小时的两个特征，ES 有 {int((es['ok'] & es['last_hour_return'].isna()).sum())} 天。</li>
<li><b>换月那一天</b>，成交分在两张合约上。ES 新合约只占 {100 * rolls['volume_share'].min():.0f}% 到 {100 * rolls['volume_share'].max():.0f}%，净买量会偏小，VPIN 也受影响。</li>
<li><b>数据不再更新</b>，停在 2026-10-23。研究可以用，实盘还不行。</li>
</ul>

<h2 id="s8">8. 顺带看到的（只是观察，没有检验）</h2>
<ul>
<li>日度净买量可以由最后一分钟决定，见图 1。以后做研究时，可以考虑把收盘那几分钟单独拿出来看。</li>
<li>仓库里另一张表（range_vol，2026-11-01 建）的隔夜跳空没有处理缺口：2014-06-16 那行其实跨了几天。它也没有标出 2020-02-27 这种半天数据。我没有动它，列为后续。</li>
</ul>

<h2 id="s9">9. 需要你决定的</h2>
<p><b>是否签收：按 WARN 签收 12 个品种，ZQ、SR3、SDA 不用。</b>我建议签收。签收之前，任何研究都不会读这张表。</p>
<p class="note">以后再说也可以：要不要付费补黄金、白银、铜和大豆缺的合约。我没有查价格，也没有买任何东西。不补的话，第一轮研究用股指、国债和原油不受影响；黄金每年缺 8、9 月。</p>
</body></html>
"""
    (HERE / "report.html").write_text(html, encoding="utf-8")
    print((HERE / "report.html").stat().st_size)
    for year, dates in per_year.items():
        print(f"| {year} | {dates.replace('、', ', ')} |")


if __name__ == "__main__":
    main()
