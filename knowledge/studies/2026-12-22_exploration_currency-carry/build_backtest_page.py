"""The backtest page of IDEA-067 (G262): a re-read of the one recorded run, kept on this computer.

    PYTHONPATH=. python knowledge/studies/2026-12-22_exploration_currency-carry/build_backtest_page.py <out_dir>

No screen, no new trial, no new sort of returns by the gap: every number is from the recorded run's saved stages and
from the pre-registered share-risk read (share_risk_read.py). Every number on the page is computed from CME
settlements, so the page and its episode pages are written outside the repository: ``<out_dir>`` is the owner's reports
folder, where the home page finds the page by its name.
"""

from __future__ import annotations

import html
import importlib.util
import json
import sys
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "share_risk_read", HERE / "share_risk_read.py"
)
srr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(srr)

from alpha_research.backtests.reporting.event_study import book as es_book  # noqa: E402
from alpha_research.backtests.reporting.event_study import (  # noqa: E402
    panels as es_panels,
)
from alpha_research.backtests.reporting.event_study import (  # noqa: E402
    render as es_render,
)
from alpha_research.research_pack.stages import StageStore  # noqa: E402
from alpha_research.signals.bundle import load_bundle  # noqa: E402
from alpha_research.signals.evaluate import band_width, banded_held  # noqa: E402
from alpha_research.signals.spec import SignalInput, load_signal_manifest  # noqa: E402
from alpha_research.signals.store import run_dir  # noqa: E402
from knowledge.shared.book_chart import (  # noqa: E402
    BookSpec,
    book_chart,
    books_table,
    plotly_script,
)
from knowledge.shared.notation import notation_table  # noqa: E402
from knowledge.shared.table_fold import fold  # noqa: E402

FX = {
    "6A": "澳元",
    "6B": "英镑",
    "6C": "加元",
    "6E": "欧元",
    "6J": "日元",
    "6M": "墨西哥比索",
    "6N": "新西兰元",
    "6S": "瑞士法郎",
}
# the page stands in the owner's reports folder itself, where the home page looks for a card's pages
PAGE = "2026-12-23_IDEA-067_货币利差_回测.html"
EPISODES = "2026-12-23_IDEA-067_货币利差_最差三段"
RULE = "M-217 货币利差组合：利率高的多、低的空"
SHARE = "M-218 同样股票风险的标普持仓"
MOM = "M-219 八种货币的 12-1 动量组合"
LONG = "M-220 八种货币等风险全做多"
SPY = "M-002 SPY 买入持有（标普 500）"
MIX = "M-001 60/40 股债（SPY 60% + IEF 40%）"
PERIOD_ZH = {"all": "全部", "to 2021": "到 2021 年", "2022-2025": "2022–2025"}


def pct(x: float, d: int = 1) -> str:
    return "—" if x != x else f"{100 * x:+.{d}f}%"


def num(x: float, d: int = 2) -> str:
    return "—" if x != x else f"{x:+.{d}f}"


def table(head: List[str], rows: List[List[str]]) -> str:
    h = "".join(f"<th>{html.escape(c)}</th>" for c in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="t"><table><tr>{h}</tr>{b}</table></div>'


def reads(look: str, means: str) -> str:
    return f'<p class="r"><b>怎么看：</b>{look}<br><b>说明什么：</b>{means}</p>'


def max_dd(r: pd.Series) -> float:
    v = (1 + r).cumprod()
    return float((v / v.cummax().clip(lower=1.0) - 1).min())


def k_for_dd(r: pd.Series, target: float = 0.10) -> float:
    lo, hi = 0.0, 50.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if -max_dd(mid * r) < target else (lo, mid)
    return lo


def scales(r: pd.Series) -> Dict[str, float]:
    vol = float(r.std() * np.sqrt(252))
    k_v, k_d = 0.10 / vol, k_for_dd(r)
    return {
        "ret": float(r.mean() * 252),
        "vol": vol,
        "sharpe": float(r.mean() * 252 / vol),
        "dd": max_dd(r),
        "k_v": k_v,
        "ret_v": float(k_v * r.mean() * 252),
        "dd_v": max_dd(k_v * r),
        "k_d": k_d,
        "ret_d": float(k_d * r.mean() * 252),
    }


def main(out: Path) -> Path:
    manifest = load_signal_manifest(srr.SPEC)
    folder = Path(run_dir(manifest))
    store = StageStore(folder)
    read = json.loads((HERE / "data" / "share_risk.json").read_text())
    rows = pd.DataFrame(read["rows"])
    books = srr.currency_books(folder)
    rule = books["the rule"]
    r_oo = store.get("04_eval", "open_to_open")
    weights = srr.positions(store.get("03_scores", "scores"), "cross_sectional")
    band = band_width(r_oo, srr.BAND)
    w_all = banded_held(
        weights.reindex(columns=r_oo.columns).fillna(0.0), srr.REBALANCE, band
    )
    held = w_all.shift(2).fillna(0.0)
    cost = w_all.diff().abs().shift(2).fillna(0.0) * srr.COST_BPS / 1e4
    by_fx = (held * r_oo.fillna(0.0) - cost).loc[rule.index]
    assert np.allclose(
        by_fx.sum(axis=1), rule, atol=1e-12
    ), "the holdings do not add up to the book"

    lake = load_bundle(
        [
            SignalInput(kind="etf_bars", ids=["SPY", "IEF"]),
            SignalInput(kind="fred", ids=["DTB3"]),
        ],
        research_clock=srr.END,
        start="2010-05-01",
    )
    etf = lake.etf("ret_total")
    spy_tot = etf["SPY"].dropna()
    rf = srr.risk_free_daily(lake, spy_tot.index)
    spy = (spy_tot - rf).reindex(rule.index).fillna(0.0)
    ief = (etf["IEF"].reindex(spy_tot.index) - rf).reindex(rule.index).fillna(0.0)
    month = rule.index.to_period("M")
    first_of_month = pd.Series(
        month != np.r_[month[:1] - 1, month[:-1]], index=rule.index
    )
    drift, mix = np.array([0.6, 0.4]), []
    for day, a, b_ in zip(rule.index, spy, ief):
        if first_of_month[day]:
            drift = np.array([0.6, 0.4])
        total = float(drift @ np.array([a, b_]))
        mix.append(total)
        drift = drift * (1 + np.array([a, b_])) / (1 + total)

    head = rows[(rows.book == "the rule")].set_index("period")
    b = float(head.loc["all", "b"])
    full = head.loc["all"]
    series = pd.DataFrame(
        {
            RULE: rule,
            SHARE: b * spy,
            MOM: books["12-1 momentum, same eight"].reindex(rule.index).fillna(0.0),
            LONG: books["all eight long, equal risk"].reindex(rule.index).fillna(0.0),
            SPY: spy,
            MIX: pd.Series(mix, index=rule.index),
        }
    )
    specs = {
        RULE: BookSpec(
            RULE,
            "按 3 个月利差排名、按波动缩放、多空相抵",
            "#1f5fbf",
            main=True,
            excess=True,
            holds="8 种 CME 货币期货",
            differs="主账",
        ),
        SHARE: BookSpec(
            SHARE,
            f"b = {b:.2f} 倍（SPY − 国库券），b 只用 2011–2021 估",
            "#e07b39",
            excess=True,
            holds="SPY",
            differs="只有股票风险，没有利差信号",
        ),
        MOM: BookSpec(
            MOM,
            "同样 8 种货币，按过去 12-1 个月涨幅排名",
            "#2a9d8f",
            excess=True,
            holds="8 种货币期货",
            differs="换成动量信号",
        ),
        LONG: BookSpec(
            LONG,
            "8 种全做多，每种按波动分风险",
            "#8e6bbf",
            excess=True,
            holds="8 种货币期货",
            differs="不排名",
        ),
        SPY: BookSpec(
            SPY,
            "超过国库券的部分，不计成本",
            "#555555",
            dash="dot",
            excess=True,
            holds="SPY",
            differs="参照",
        ),
        MIX: BookSpec(
            MIX,
            "超过国库券的部分，月初调回 60/40，不计成本",
            "#9a9a9a",
            dash="dash",
            excess=True,
            holds="SPY、IEF",
            differs="参照",
        ),
    }
    chart = book_chart(
        series,
        specs,
        holdings=held.loc[rule.index] * 100,
        holdings_book=RULE,
        labels=FX,
        marks=[("2022-01-01", "2022 起 →")],
        fig_label="图 1",
        table_label="表 4",
        same_vol="open",
        caption="超过现金的收益：1 元的增长、回撤、利差组合的持仓（占本金 %）",
    )

    # ---- tables ----
    def read_row(name: str, label: str) -> List[List[str]]:
        t = rows[rows.book == name]
        return [
            [label, PERIOD_ZH[p.period], pct(p.book_year), f"{p.b:.2f}", pct(p.share_year), pct(p.left_year),
             num(p.left_t)]
            for p in t.itertuples()
        ]  # fmt: skip

    cols = ["做法", "时段", "一年赚", "跟着股市动多少（b）", "其中股市给的", "扣掉后剩下", "剩下部分的 t"]
    main_table = table(cols, read_row("the rule", "利差组合"))
    others = (
        read_row("the rule, worst-day exposure as b", "换一种算法：只看股市最差那些天，组合跟着跌多少")
        + read_row("the rule, costs 2x", "成本 2 倍")
        + read_row("the rule, costs 3x", "成本 3 倍")
        + read_row("without the peso", "去掉比索")
        + read_row("long leg", "只看多头腿")
        + read_row("short leg", "只看空头腿")
        + read_row("all eight long, equal risk", "八种全做多")
        + read_row("12-1 momentum, same eight", "同样八种的动量")
    )
    beside = table(cols, [r for r in others if r[1] == PERIOD_ZH["all"]]) + fold(
        table(cols, others), "点开看分时段"
    )

    sc = {name: scales(series[name]) for name in series}
    scale_table = table(
        ["组合", "一年赚", "波动", "夏普", "最深跌"],
        [
            [
                html.escape(n),
                pct(s["ret"]),
                pct(s["vol"]).lstrip("+"),
                num(s["sharpe"]),
                pct(s["dd"]),
            ]
            for n, s in sc.items()
        ],
    )
    same_table = table(
        ["组合", "波动都是 10%：一年赚", "这时最深跌", "要乘几倍", "最深都跌 10%：一年赚", "要乘几倍"],
        [
            [
                html.escape(n),
                pct(s["ret_v"]),
                pct(s["dd_v"]),
                f"{s['k_v']:.2f}",
                pct(s["ret_d"]),
                f"{s['k_d']:.2f}",
            ]
            for n, s in sc.items()
        ],
    )

    spy_m = srr.share_excess(spy_tot.loc[rule.index[0] :], rf)

    def fx_rows(start, end) -> List[List[str]]:
        sl = slice(start, end)
        out_rows = []
        for root, name in FX.items():
            w, r, c = (
                held.loc[rule.index, root].loc[sl],
                r_oo.loc[rule.index, root].fillna(0.0).loc[sl],
                by_fx[root].loc[sl],
            )
            r_m = srr.monthly(r)
            both = pd.concat({"y": r_m, "x": spy_m}, axis=1).dropna()
            beta = both["y"].cov(both["x"]) / both["x"].var()
            static = 252 * w.mean() * r.mean()
            out_rows.append(
                [name, pct(w.mean(), 0), pct(252 * r.mean()), f"{beta:+.2f}", pct(252 * c.mean(), 2),
                 pct(static, 2), pct(252 * c.mean() - static, 2)]
            )  # fmt: skip
        total = by_fx.loc[sl].sum(axis=1)
        static_all = sum(
            252
            * held.loc[rule.index, k].loc[sl].mean()
            * r_oo.loc[rule.index, k].fillna(0).loc[sl].mean()
            for k in FX
        )
        out_rows.append(
            [
                "合计",
                "",
                "",
                "",
                pct(252 * total.mean(), 2),
                pct(static_all, 2),
                pct(252 * total.mean() - static_all, 2),
            ]
        )
        return out_rows

    fx_cols = [
        "货币",
        "平均仓位",
        "这种货币本身年收益",
        "跟着股市动多少（b）",
        "给组合赚了多少（每年）",
        "一直拿着就有的",
        "靠换仓赚的",
    ]
    fx_all = table(fx_cols, fx_rows(None, None))
    fx_train = table(fx_cols, fx_rows(None, srr.TRAIN_END))
    fx_late = table(fx_cols, fx_rows(srr.LATER, None))

    # ---- episodes: the three worst drawdown stretches, with the event-study tool ----
    prices = (
        (1 + r_oo.fillna(0.0)).cumprod().rename(columns=FX)
    )  # the whole sample: day one needs the day before
    eb = es_book.Book(
        name=RULE,
        net=rule,
        weights=held.loc[rule.index].rename(columns=FX),
        prices=prices,
        sleeves={"货币期货": list(FX.values())},
        about="八种货币按 3 个月利差排名，多高空低，按波动缩放",
        run="currency_carry_xs_idea067",
        made="2026-12-23",
        saved="2026-12-23",
        costs="单边 5bp，不交易带 25%",
        trading="每 21 个交易日调一次，次日开盘成交；价格线是持有合约的累计收益指数，不是现货汇率",
    )
    worst = es_book.worst_stretches(rule, 3)
    (out / EPISODES).mkdir(parents=True, exist_ok=True)
    ep_rows, ep_links = [], []
    for i, ep in enumerate(worst.to_dict(orient="records"), 1):
        peak, trough = pd.Timestamp(ep["peak"]), pd.Timestamp(ep["trough"])
        a = rule.index[max(rule.index.get_loc(peak) - 10, 0)]
        z = rule.index[min(rule.index.get_loc(trough) + 21, len(rule) - 1)]
        study = es_panels.build(
            eb,
            str(a.date()),
            str(z.date()),
            phases=[es_panels.Phase(peak, trough, "red", "高点到低点")],
        )
        written = es_render.write(study, out / EPISODES, pictures=False)
        window = es_book.Window.of(eb, str(peak.date()), str(trough.date()))
        loss = es_book.profit_by_holding(eb, window).iloc[-1].sort_values()
        stretch = slice(peak + pd.Timedelta(days=1), trough)
        depth = float((1 + rule.loc[stretch]).prod() - 1)
        shares_move = float((1 + spy.loc[stretch]).prod() - 1)
        link = written["page"].relative_to(out).as_posix()
        ep_links.append(
            f'<li><a href="{link}">第 {i} 段：{peak.date()} → {trough.date()} 的逐日价格、仓位、亏损分解</a></li>'
        )
        ep_rows.append(
            [f"第 {i} 段", f"{peak.date()} → {trough.date()}", str(ep["regained"]).replace("not yet", "尚未收复"), pct(depth), pct(shares_move),
             "，".join(f"{k} {v:+.1f}" for k, v in loss.head(3).items() if v < 0),
             "，".join(f"{k} {v:+.1f}" for k, v in loss.tail(2)[::-1].items() if v >= 0.05) or "—"]
        )  # fmt: skip
    ep_table = table(
        ["段", "高点 → 低点", "收复", "组合跌幅", "同一段股市涨跌（减现金）", "亏得最多（点）", "赚的（点）"], ep_rows
    )

    fail = (folder / "pack" / "failtest.md").read_text()
    fail_rows = []
    zh_proxy = {"vol_spike": "波动突然放大", "equity_bear": "股市熊市", "zero_rates": "零利率", "hiking_cycle": "快速加息",
                "post_2021": "2021 年以后"}  # fmt: skip
    for line in fail.splitlines():
        parts = [c.strip() for c in line.split("|")]
        if (
            len(parts) > 6
            and parts[2].strip("`") in zh_proxy
            and parts[3][:1].isdigit()
        ):
            fail_rows.append(
                [zh_proxy[parts[2].strip("`")], parts[3], parts[4], parts[5], parts[6]]
            )
    fail_table = table(["事先担心的情形", "天数", "这种时候的排序相关", "别的时候", "差（t）"], fail_rows)

    notation = notation_table(
        [
            (
                "g_{i,t}",
                "g i t",
                "货币 i 在 t 日的利差：CME 近远两个合约价格之差折成年率（等于该货币利率减美元利率）",
                "每年",
                "正 = 比美元利率高",
            ),
            (r"\mathrm{rank}", "rank", "把当天八种货币的利差从低到高排，这种货币排第几", "名次", "最低是 1，最高是 8"),
            ("q_{i,t}", "q i t", "利差在八种里的名次减去平均名次", "名次", "8 种时在 −3.5 到 +3.5"),
            (
                r"\sigma_{i,t}",
                "sigma i t",
                "货币 i 期货过去 252 个交易日的日收益标准差",
                "小数",
                "0.006 就是每天 0.6%",
            ),
            ("w_{i,t}", "w i t", "仓位占本金的比例，多头为正", "小数", "0.20 = 本金的 20% 做多"),
            ("b", "b", "组合月收益对股市超额收益的回归斜率，只用到 2021 年 12 月估", "倍", f"{b:.2f}"),
            ("R_t", "R t", "组合当月收益（期货收益本身就是超过现金的收益）", "小数", "0.01 = 1%"),
            ("M_t", "M t", "当月 SPY 收益减当月国库券收益", "小数", "0.02 = 2%"),
            (
                "x_t",
                "x t",
                "剩下的部分：组合当月收益减去同样股票风险的标普那一份",
                "小数",
                f"平均一年 {pct(full.left_year)}",
            ),
        ]
    )

    def left(name: str) -> str:
        return pct(rows[(rows.book == name) & (rows.period == "all")].left_year.iloc[0])

    scope_table = table(
        ["选择", "用了什么", "换一种", "扣掉股市那部分后剩下（全部时段）"],
        [
            [
                "做哪些货币",
                "8 种",
                "去掉比索",
                f"{left('the rule')} → {left('without the peso')}",
            ],
            ["两条腿", "多空都做", "只做多头 / 只做空头", f"{left('long leg')} / {left('short leg')}"],
            [
                "股票暴露怎么量",
                "月收益回归",
                "最差 5% 股市日",
                left("the rule, worst-day exposure as b"),
            ],
            ["排名用什么", "利差", "12-1 动量（同样八种）", left("12-1 momentum, same eight")],
            ["不排名", "排名多空", "八种全做多", left("all eight long, equal risk")],
        ],
    )

    passed = read["extra_condition_passes"]
    primary = json.loads((folder / "signal_eval.json").read_text())["primary"]
    ic, ic_t = primary["mean"], primary["tstat"]
    page = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>买高利率货币、卖低利率货币，能赚钱吗？没过：赚的还不如冒同样风险拿标普（IDEA-067）</title>{plotly_script()}
<script src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"></script>
<style>
body{{font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;max-width:1040px;margin:0 auto;padding:18px 14px 70px;color:#191919;line-height:1.65}}
h1{{font-size:23px}} h2{{font-size:18px;margin-top:34px;border-bottom:2px solid #1f5fbf;padding-bottom:4px}}
.tag{{display:inline-block;background:#1f5fbf;color:#fff;border-radius:4px;padding:1px 9px;font-size:13px}}
.box{{border:2px solid #b3372f;border-radius:8px;padding:6px 16px;background:#fdf6f5}}
.t{{overflow-x:auto}} table{{border-collapse:collapse;font-size:13px;margin:8px 0}} th,td{{border:1px solid #ddd;padding:4px 8px;text-align:left;white-space:nowrap}} th{{background:#f4f6fa}}
mjx-container[display="true"]{{overflow-x:auto;overflow-y:hidden}} .notation{{overflow-x:auto}} .notation td{{white-space:normal}}
.r{{font-size:13.5px;color:#444;background:#f7f7f7;border-radius:6px;padding:8px 12px}}
</style></head><body>
<p><span class="tag">回测</span> 2026-12-23 · 数据到 2025-09-30 · 只在本机看</p>
<h1>买高利率货币、卖低利率货币，能赚钱吗？没过：赚的还不如冒同样风险拿标普（IDEA-067）</h1>
<div class="box">
<p><b>结果：{'过了' if passed else '没过'}。</b>常规的统计检验过线了。但我们事先多加了一条：要比冒同样的股市风险拿标普赚得多。这一条{'也过了' if passed else '没过，所以不能用'}。</p>
<p>扣掉成本，这个组合每年比放现金多赚 {pct(full.book_year)}。拿一份跟着股市动得一样多的标普，每年多赚 {pct(full.share_year)}。两者相减，组合每年是 <b>{pct(full.left_year)}</b>。</p>
<p>它没有亏钱，只是赚得太少，不值得为它冒这份险。</p>
</div>

<h2>一、赚的钱里，有多少是股市给的</h2>
<p>表 1　利差组合：赚的钱拆成两块</p>{main_table}
{reads("看“扣掉后剩下”一列的“全部”那一行。要过关，得是正数，t 至少 1.645。b 是股市涨 1%，组合平均跟着涨百分之几；t 越大越不像运气。", f"剩下的是负数，没过。2022 年以后转正，但 t 只有 {num(head.loc['2022-2025'].left_t)}，分不清是本事还是运气。")}

<h2>二、这个组合是怎么建的</h2>
<p>$$q_{{i,t}}=\\mathrm{{rank}}_i(g_{{i,t}})-\\overline{{\\mathrm{{rank}}}}_t,\\qquad
w_{{i,t}}\\propto \\frac{{q_{{i,t}}}}{{\\sigma_{{i,t}}}}\\ (\\text{{再减去横截面均值}}),\\qquad \\sum_i |w_{{i,t}}|=1,\\ \\sum_i w_{{i,t}}=0$$</p>
<p>决定过不过的那个数，是扣掉股市那部分以后剩下的：$$x_t=R_t-b\\,M_t$$再看它离 0 有多远，算成 t：$$t=\\bar x/\\mathrm{{se}}_{{NW(1)}}(\\bar x)$$</p>
<p>拿着高利率货币，每天收一点利差，平时很稳；股市大跌时大家一起抛。所以要问：收的这份利差，比冒这份股市风险本来就该得的，多不多。
每 21 个交易日调一次，第二天开盘成交，每次买或卖扣 0.05%，仓位只差一点（不到平均仓位的四分之一）就不动。</p>
{notation}
{books_table(specs, "表 3")}

<h2>三、收益曲线</h2>
<p>所有曲线都是比放现金多赚的部分，从 {read['first_position']} 开始。货币组合扣了成本，标普和 60/40 没扣。
图一打开时是“同样 10% 波动”：把每条线放大或缩小到冒一样大的险，再比谁赚得多。点“原样”看本来的样子。</p>
{chart}
{reads("先看打开时的样子：利差组合要有价值，得比标普和 60/40 高，或者跌得明显更浅。“同样股票风险的标普持仓”在这一档和标普重合。再点“原样”，把利差组合和它比：过不过就看这个。", f"冒一样大的险，利差组合一年 {pct(sc[RULE]['ret_v'])}，标普 {pct(sc[SPY]['ret_v'])}，60/40 {pct(sc[MIX]['ret_v'])}。原样看，同样的股市风险，直接拿标普多数时候赚得更多；2022 年以后利差组合追上来一段。表 4 的“每年”按复利算，所以略小。")}
<p>表 2　换几种做法（只作对照，不拿来挑）</p>{beside}
{reads("一行一种做法，都是全部时段。看有没有哪一行的“扣掉后剩下”明显大于 0。", "没有一行过线。成本影响很小，因为换得少。去掉比索更差。钱亏在买进的那一头：高利率货币给的钱，抵不上它们跟着股市跌的风险；卖出的那一头略有剩余，但不够。")}
<p>表 5　原样，和放到同一把尺上比</p>{scale_table}
<p>表 5b　放到同一把尺上（事后算的，不是配仓办法）</p>{same_table}
{reads("在表 5b 里比两列“一年赚”。", "两种比法，利差组合都远不如标普和 60/40。它和股市的关系不大，可是自己赚得太少。")}

<h2>四、为什么没过</h2>
<h3>断在哪一步</h3>
<p>故事有三步：利差大；拿着高利率货币的人收到钱；这钱比冒的股市风险该得的多。断在第三步：扣掉以后每年是 {pct(full.left_year)}，t {num(full.left_t)}。
按利率排的名次，和以后 21 天谁涨得多，确实有一点关系（排序相关 {ic:.4f}；1 是全对，0 是没本事），可是放进组合里，每年只值 {pct(full.book_year)}。</p>
<h3>数据里为什么</h3>
<p>表 6　每个货币赚了多少，全部时段</p>{fx_all}
{fold("<p>表 7　到 2021 年</p>" + fx_train + "<p>表 8　2022–2025 年</p>" + fx_late, "点开看前后两段")}
{reads("先看最后一行“合计”，再看哪几个货币赚得最多。", "换仓几乎没赚到钱，组合赚的就是一直拿着同样仓位也能赚到的。一多半来自卖日元，第二是买比索。买进的货币跟着股市动得多，卖出的动得少，合起来组合就跟着股市走。所以检验看到的“本事”，主要是日元和比索这十几年一路走下来的行情。")}
<p>表 9　组合最差的三段</p>{ep_table}
<ul>{''.join(ep_links)}</ul>
{reads("看同一段时间股市怎样，和哪几个货币亏得最多。股市大跌时亏，是这类交易的老毛病；股市涨时也亏，就是货币自己的行情。", "这三段只用来找原因。如果据此改规则，要当成新想法，在别的时段上检验。")}
<h3>换几种做法会怎样</h3>
{scope_table}
<h3>下一步能做什么</h3>
<ol>
<li><b>当成风险提醒，不当赚钱的办法（建议）。</b>以后底仓要放外币资产时，利率越高的货币，越要当成多拿了股票。股市大跌时它们跟着跌，前后两半时间都是这样（<a href='2026-12-22_IDEA-067_货币利差_数据探索.html'>数据探索页</a>图 5）。</li>
<li><b>多加几个新兴市场货币。</b>八种里利差大的主要只有比索，分散不开。要先有别的货币期货的数据并核对好，再当新想法检验。把握不大：
加进来的货币更跟着股市跌。</li>
<li><b>不建议</b>在 2010–2025 年上再改规则：这段数据已经看过，怎么改都是事后挑。2010 年以前的数据还留着没看，要你同意才能用。</li>
</ol>

<h2>五、我们事先担心的情形，出现了吗</h2>
{fail_table}
{reads("“这种时候”比“别的时候”低，才说明担心对了。", "只有零利率的时候像预想的那样偏弱；波动放大、加息、2021 年以后反而更强。我们事先担心的情形，大多没有让它变差；它输，是因为一直就赚不过标普。")}

<h2>六、还看到了什么（没有检验）</h2>
<ul>
<li>2022 年以后利差重新拉开，扣掉股市那部分以后转正（{pct(head.loc['2022-2025'].left_year)}，t {num(head.loc['2022-2025'].left_t)}）。只有 45 个月，分不清是不是运气。</li>
<li>卖出的那一头扣掉股市那部分以后是正的，主要是日元这些年一直走弱。这是一段行情，不能指望它再来。</li>
</ul>

<h2>七、下一步</h2>
<p>这张卡已关闭。2010–2025 年的数据不再拿来试这个想法。留下的用处是一条风险提醒：以后底仓要放外币资产时，利率越高的货币，越要当成多拿了股票。</p>
<details><summary>数字的出处</summary>
<p>常规检验：排序相关 {ic:.4f}，t {ic_t:.2f}，记录里写的是过线。记录本身不认我们多加的那一条，所以卡片上写的是没过。多加的一条是：扣掉股市那部分以后大于 0，而且 t 至少 1.645。</p>
<p>正式记录 currency_carry_xs_idea067，spec ac91ec6be3b0，2026-12-23 跑的，只跑一次，试验次数按 14 次算。扣股市风险、分两头、逐个货币和最差三段，都是从这次记录保存的每日收益重读的，没有新跑回测。数字来自 CME 结算价，所以这一页不进公开的代码库。</p>
</details>
</body></html>
"""
    target = out / PAGE
    target.write_text(page, encoding="utf-8")
    print(f"written: {target}")
    for line in ep_rows:
        print(" | ".join(line))
    for block in (fx_rows(None, None), fail_rows):
        for line in block:
            print(" | ".join(line))
    for n, s in sc.items():
        print(n, {k: round(v, 4) for k, v in s.items()})
    return target


if __name__ == "__main__":
    main(Path(sys.argv[1]))
