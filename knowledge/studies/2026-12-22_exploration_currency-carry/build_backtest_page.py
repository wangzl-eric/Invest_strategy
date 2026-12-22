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

    cols = ["账本", "时段", "账本年收益", "股票暴露 b", "其中股票风险部分", "扣掉后剩下", "剩下部分的 t"]
    main_table = table(cols, read_row("the rule", "利差组合（裁决用）"))
    beside = table(
        cols,
        read_row("the rule, worst-day exposure as b", "b 换成最差 5% 股市日的暴露")
        + read_row("the rule, costs 2x", "成本 2 倍")
        + read_row("the rule, costs 3x", "成本 3 倍")
        + read_row("without the peso", "去掉比索")
        + read_row("long leg", "只看多头腿")
        + read_row("short leg", "只看空头腿")
        + read_row("all eight long, equal risk", "八种全做多")
        + read_row("12-1 momentum, same eight", "同样八种的动量"),
    )

    sc = {name: scales(series[name]) for name in series}
    scale_table = table(
        ["账本", "年收益", "波动", "Sharpe", "最大回撤", "波动调到 10%：倍数 / 年收益 / 回撤", "回撤调到 10%：倍数 / 年收益"],
        [
            [html.escape(n), pct(s["ret"]), pct(s["vol"]).lstrip("+"), num(s["sharpe"]), pct(s["dd"]),
             f"{s['k_v']:.2f} / {pct(s['ret_v'])} / {pct(s['dd_v'])}", f"{s['k_d']:.2f} / {pct(s['ret_d'])}"]
            for n, s in sc.items()
        ],
    )  # fmt: skip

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
        "对股市的 b",
        "给组合贡献（每年）",
        "其中：固定持有就能拿到",
        "其中：调仓得来",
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
        ["段", "高点 → 低点", "收复", "组合跌幅", "同期股市超额收益", "亏得最多（点）", "赚的（点）"], ep_rows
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
    fail_table = table(["情形（事先写的“该失效”的时候）", "天数", "情形内平均 IC", "情形外", "差（t）"], fail_rows)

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
                "0.006 = 每天 0.6%",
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
        ["选择", "用了什么", "换一种", "扣股票风险后剩下（全部时段）"],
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
<title>IDEA-067 货币利差：回测</title>{plotly_script()}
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
<p><span class="tag">回测页 · 正式记录的一次试验</span> 只在这台电脑上，数字来自 CME 结算价，不进公开仓库</p>
<h1>IDEA-067 货币利差：买利率高的货币、卖利率低的货币</h1>
<div class="box">
<p><b>结论：没过。</b>扣掉成本后这个组合每年赚 {pct(full.book_year)}（超过现金的部分）。和它股票风险相同的一份标普持仓每年赚
{pct(full.share_year)}。扣掉这部分，组合剩下 <b>{pct(full.left_year)}</b>，t = {num(full.left_t)}。</p>
<p>决定结果的是运行前写下的附加条件（剩下部分 &gt; 0 且 t ≥ 1.645），{'通过' if passed else '没有通过'}。筛选本身的门槛全部通过
（排序相关 {ic:.4f}，t {ic_t:.2f}），账本按 DX52 记 PASS；账本不认附加条件，所以卡片要写 FAIL。</p>
<p>这不是“亏钱了”：组合是赚的，但赚得比白拿股票风险还少。</p>
</div>
{table(["数字从哪来", "性质", "生成时间", "数据到"],
       [["筛选记录 currency_carry_xs_idea067，spec ac91ec6be3b0", "今晚新跑的正式记录（仅此一次，n_trials 14）", "2026-12-23", "2025-09-30"],
        ["扣股票风险、分腿、逐货币、最差三段", "从这次记录保存的日收益重读，没有新回测", "2026-12-23", "2025-09-30"]])}

<h2>一、关键数字：账本赚的钱里有多少是股票风险</h2>
<p>表 1（裁决用）</p>{main_table}
{reads("看“扣掉后剩下”一列。要过关，全部时段这一行得是正数，t 至少 1.645。", f"剩下的是负数。到 2021 年明显为负（t {num(head.loc['to 2021'].left_t)}），2022 年以后转正但 t 只有 {num(head.loc['2022-2025'].left_t)}，分辨不出和零的区别。")}
<p>表 2（旁边列出，不用来挑选）</p>{beside}
{reads("同一张表换做法：换 b、加成本、去掉比索、拆多空两腿。看有没有哪一行的“剩下”明显为正。", "没有一行过线。成本几乎不影响（换手低）。去掉比索更差，说明结果不是被比索拖累的，反而靠它撑着。亏在多头腿：高利率货币给的钱抵不上它们带的股票风险；空头腿扣掉股票风险后略有剩余，但不够。")}

<h2>二、这个账是怎么构建的</h2>
<p>$$q_{{i,t}}=\\mathrm{{rank}}_i(g_{{i,t}})-\\overline{{\\mathrm{{rank}}}}_t,\\qquad
w_{{i,t}}\\propto \\frac{{q_{{i,t}}}}{{\\sigma_{{i,t}}}}\\ (\\text{{再减去横截面均值}}),\\qquad \\sum_i |w_{{i,t}}|=1,\\ \\sum_i w_{{i,t}}=0$$</p>
<p>裁决用的量：$$x_t=R_t-b\\,M_t,\\qquad t=\\bar x/\\mathrm{{se}}_{{NW(1)}}(\\bar x)$$</p>
<p>直觉：高利率货币的持有者每天收利差，平时稳，股市大跌时一起被抛（投资者把借来的低息货币还回去）。所以先要问：收的这份利差，
比承担的股票风险该得的多不多。每 21 个交易日调一次，次日开盘成交，单边 5bp，偏离不到平均仓位的 25% 不动。</p>
{notation}
{books_table(specs, "表 3")}

<h2>三、收益曲线</h2>
<p>所有曲线都是超过现金的收益。利差组合和三本货币账扣了单边 5bp；SPY 和 60/40 不计成本。第一笔仓位 {read['first_position']}。
图一打开是“同样 10% 波动”：每本账乘一个固定倍数，冒的险一样大，再比谁赚得多；点“原样”看这些账本来的样子。</p>
{chart}
{reads("先看打开时的样子（同样 10% 波动）：利差组合要有价值，得比标普和 60/40 高，或者回撤明显更浅。同样股票风险的标普持仓就是标普乘一个倍数，所以在这一档它和标普那条线重合。再点“原样”，比利差组合和这条线：这是裁决用的比较。", f"冒一样大的险，利差组合一年 {pct(sc[RULE]['ret_v'])}，标普 {pct(sc[SPY]['ret_v'])}，60/40 {pct(sc[MIX]['ret_v'])}（日均收益 × 252，和表 5 同一口径；表 4 的“每年”是复利，所以略小）。原样看，利差组合长期在同样股票风险的标普持仓下面：同样的股票风险，直接拿标普赚得更多；2022 年以后追上来一段。")}
<p>表 5：两个同一把尺（事后比较，不是配仓规则；倍数大于 1 是加杠杆，期货保证金下可达）</p>{scale_table}
{reads("在“波动都调到 10%”和“回撤都调到 10%”两列里比年收益。", "两把尺下利差组合都远低于 SPY 和 60/40；它和股市的关系小，但它自己赚得太少。")}

<h2>四、失败复盘</h2>
<h3>Where it failed（断在哪一环）</h3>
<p>链条是：利差大 → 持有高息货币的人收钱 → 这钱超过了所担的股票风险。断在最后一环：剩下 {pct(full.left_year)}/年，t {num(full.left_t)}，
要求是 &gt; 0 且 t ≥ 1.645。排序本身和以后 21 天的相对涨跌是正相关的（IC {ic:.4f}），但这个相关落到组合里每年只值 {pct(full.book_year)}。</p>
<h3>Why, in the data（数据里为什么）</h3>
<p>表 6：逐货币，全部时段</p>{fx_all}
<p>表 7：到 2021 年</p>{fx_train}
<p>表 8：2022–2025</p>{fx_late}
{reads("“固定持有就能拿到”= 平均仓位 × 这种货币的平均收益；“调仓得来”= 剩下的部分。看组合的钱是不是集中在一两种货币、是固定仓位还是调仓赚的。", "合计一行：调仓得来的约为零，组合赚的钱等于固定持仓就能拿到的钱。其中做空日元一项占一多半，做多比索是第二项。多做的货币对股市的 b 高，做空的低，合起来就是组合的正股票暴露。所以筛选里显著的排序相关，读到的主要是日元和比索这十几年的单边涨跌。")}
<p>表 9：组合最差的三段</p>{ep_table}
<ul>{''.join(ep_links)}</ul>
{reads("每段看“同期股市超额收益”和“亏得最多”的货币。股市大跌时亏，是利差交易的老毛病；股市涨时也亏，说明是某种货币自己的行情。", "这是回看发现用的材料：任何据此改规则都要另立卡、在别的段上检验、算一次试验。")}
<h3>Scope comparison（假设里定死的选择）</h3>
{scope_table}
<h3>What to add（下一步能加什么）</h3>
<ol>
<li><b>当风险输入，不当收益来源（建议）。</b>利差高的货币跟股市一起跌，这件事两半时间都成立（数据探索页图 5）。底仓里如果放非美元资产，
可以用名次判断哪些在股市大跌时会多亏。不需要新试验；用法要另写进卡片。</li>
<li><b>更宽的货币截面（新兴市场期货）。</b>八种里利差大的主要只有比索一种，分散不开。要 CME 别的货币期货，先要数据签收，再立新卡、算新试验。先验低：
加进来的货币股票风险更大。</li>
<li><b>不建议</b>在 2010–2025 上再换阈值、换缩放或只在某种市况持有：这段数据已经看过，任何改动都是事后挑。更长的样本（2010 年以前）是保留段（RES-003），只有你能开。</li>
</ol>

<h2>五、事先写的“什么时候该失效”（不决定结果）</h2>
{fail_table}
{reads("这里的 IC 是排序和以后涨跌的相关。“情形内”低于“情形外”才说明论点说的失效条件对得上。", "只有零利率时期按预想偏弱；波动放大、加息、2021 年以后反而更强。论点里写的失效条件大多没有出现，这里的样本也小。")}

<h2>六、看到的其他现象（观察到，没有检验）</h2>
<ul>
<li>2022 年以后利差重新拉开，组合剩下部分转正（{pct(head.loc['2022-2025'].left_year)}，t {num(head.loc['2022-2025'].left_t)}）。45 个月，分辨不出。</li>
<li>空头腿扣掉股票风险后为正：低息货币（日元为主）这些年持续走弱。这是一段行情，不是可指望的报酬。</li>
</ul>

<h2>七、下一步</h2>
<p>卡片记 FAIL（主管写那一行）。这次完整检验代替了原来计划的三次看收益；不再在 2010–2025 上按利差排序看收益。建议把它留作风险输入。</p>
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
