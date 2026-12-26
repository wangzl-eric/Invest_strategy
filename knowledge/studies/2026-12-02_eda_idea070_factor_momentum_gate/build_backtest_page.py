"""The backtest page of IDEA-070 (G274): a re-read of the one recorded run (signal ledger row 108).

    PYTHONPATH=. python knowledge/studies/2026-12-02_eda_idea070_factor_momentum_gate/build_backtest_page.py

No screen, no new trial and no other rule or setting: every number comes from the recorded run's saved stages, read
with the engine's own book functions. The books the screen did not draw (top third of the funds scored that day, plain
momentum, all funds, SPY, 60/40) are the ones the plan listed before the run. The IC by the day of the month was read
AFTER the run; a later spec counts those 21 readings.
"""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import yaml

from alpha_research.backtests.reporting.event_study import book as es_book
from alpha_research.backtests.reporting.event_study import panels as es_panels
from alpha_research.backtests.reporting.event_study import render as es_render
from alpha_research.research_pack.stages import StageStore
from alpha_research.signals.bundle import load_bundle
from alpha_research.signals.evaluate import (
    adjusted_open,
    band_width,
    banded_held,
    held,
    measured_cost,
    open_to_open_returns,
    portfolio_returns,
    positions,
    scale_cost,
    screen_rules_for,
)
from alpha_research.signals.features.price import xs_rank
from alpha_research.signals.spec import SignalInput, load_signal_manifest
from alpha_research.signals.store import run_dir
from knowledge.shared.book_chart import BookSpec, book_chart, books_table, plotly_script
from knowledge.shared.notation import notation_table

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SPEC = (
    ROOT / "alpha_research/research/signals/momentum_after_gain_xs_idea070/signal.yaml"
)
LABELS = ROOT / "knowledge/shared/etf_labels.yaml"
END = "2025-09-30"
LATER = "2022-01-01"
PAGE = "2026-12-23_IDEA-070_动量停一停_回测.html"
EXPLORE = "2026-12-23_IDEA-070_动量停一停_数据探索.html"
EPISODES = "2026-12-23_IDEA-070_动量停一停_最差三段"
# the event-study pages are several MB each (77 funds), so they stay on the owner's computer, beside the copy of
# this page in the reports folder, and are not committed
REPORTS = Path.home() / "PA Investment/研究报告"

LS_GATE = "M-222 开关动量多空组合：赢家刚赢过才按 12-1 动量做多做空"
LS_PLAIN = "M-223 普通 12-1 动量多空组合（一直持有）"
LO_GATE = "M-224 开关动量只做多：当天有打分基金里最强的三分之一，停时拿国库券"
LO_PLAIN = "M-225 普通动量只做多：最强的三分之一，一直持有"
TOP25 = "M-226 开关动量固定前 25 只（筛选记录的账本）"
EW = "M-227 全部股票 ETF 等额持有"
SPY = "M-002 SPY 买入持有（标普 500）"
MIX = "M-001 60/40 股债（SPY 60% + IEF 40%）"
PERIODS = {
    "全部（2001-02 到 2025-09）": (None, None),
    "2001–2021": (None, "2021-12-31"),
    "2022–2025-09": (LATER, None),
}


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


def stats(r: pd.Series, spy: pd.Series) -> Dict[str, float]:
    """One book over one window; ``r`` and ``spy`` are daily returns above cash."""
    r = r.dropna()
    s = spy.reindex(r.index)
    vol = float(r.std() * np.sqrt(252))
    ann = float(r.mean() * 252)
    cagr = float((1 + r).prod() ** (252 / len(r)) - 1)
    k = 0.10 / vol
    cagr_v = float((1 + k * r).prod() ** (252 / len(r)) - 1)
    m_r = (1 + r).resample("ME").prod() - 1
    m_s = (1 + s).resample("ME").prod() - 1
    worst = m_s <= m_s.quantile(0.05)
    return {
        "ret": ann,
        "vol": vol,
        "sharpe": ann / vol,
        "dd": max_dd(r),
        "calmar": cagr / -max_dd(r),
        "k": k,
        "ret_v": k * ann,
        "dd_v": max_dd(k * r),
        "calmar_v": cagr_v / -max_dd(k * r),
        "beta": float(r.cov(s) / s.var()),
        "crash": float(m_r[worst].mean()),
    }


def ic_by_read_day(
    scores: pd.DataFrame, gated: pd.Series, plain: pd.Series
) -> Tuple[pd.DataFrame, pd.Series]:
    """Plain momentum's rank IC by whether the gate is on and by sessions left in the month.

    ``k`` counts on the run's score calendar: 0 is a month's last session. The sample's last
    days (2025-08, whose month goes on past the last labelled day) are counted on the full
    calendar, so 2025-08-28 is not a month-end.
    """
    month = scores.index.to_period("M")
    pos = pd.Series(range(len(scores)), index=scores.index).groupby(month).cumcount()
    k = pos.groupby(month).transform("max") - pos
    frame = pd.DataFrame(
        {
            "ic": plain,
            "on": plain.index.isin(gated.index),
            "k": k.reindex(plain.index),
        }
    )
    return frame, k


def on_off(frame: pd.DataFrame) -> pd.Series:
    by = frame.groupby(["k", "on"])["ic"].mean().unstack()
    return by[True] - by[False]


def nw_t_of_difference(frame: pd.DataFrame, lag: int = 42) -> float:
    """Newey-West t of the on-off difference (a regression of the daily IC on a gate dummy)."""
    x = np.column_stack([np.ones(len(frame)), frame["on"].astype(float)])
    y = frame["ic"].to_numpy()
    beta = np.linalg.lstsq(x, y, rcond=None)[0]
    u = x * (y - x @ beta)[:, None]
    s = u.T @ u
    for j in range(1, lag + 1):
        g = u[j:].T @ u[:-j]
        s += (1 - j / (lag + 1)) * (g + g.T)
    inv = np.linalg.inv(x.T @ x)
    return float(beta[1] / np.sqrt((inv @ s @ inv)[1, 1]))


def main(reports: Path = REPORTS) -> Path:
    manifest = load_signal_manifest(SPEC)
    folder = Path(run_dir(manifest))
    store = StageStore(folder)
    result = json.loads((folder / "signal_eval.json").read_text())
    scores = store.get("03_scores", "scores")
    r_oo = store.get("04_eval", "open_to_open")
    rf = store.get("04_eval", "risk_free_daily")
    rf = rf["rf"] if isinstance(rf, pd.DataFrame) else rf
    universe = list(r_oo.columns)
    scores = scores.reindex(columns=universe)

    # ---- the engine's costing of this spec ----
    rules = screen_rules_for(manifest)
    cost_bps, _ = measured_cost(
        universe, rules, "etf", result["cost_bps_one_way"] or 5.0
    )
    band = band_width(r_oo, rules.no_trade_band)
    rb = manifest.rebalance_days

    def run(weights: pd.DataFrame, self_fin: bool, cost=cost_bps) -> pd.DataFrame:
        return portfolio_returns(
            weights,
            r_oo,
            rf,
            rebalance_days=rb,
            cost_bps=cost,
            band=band,
            self_financing=self_fin,
        )

    def held_of(weights: pd.DataFrame) -> pd.DataFrame:
        w = weights.reindex(columns=universe).fillna(0.0)
        return banded_held(w, rb, band)

    # plain momentum on the same days: the screen's baseline, from the feature the run saved
    mom = store.get("02_features", "momentum_12_1").reindex(
        index=scores.index, columns=universe
    )
    plain = xs_rank(mom)

    def top_third(sc: pd.DataFrame) -> pd.DataFrame:
        """The strongest third of the funds scored that day, equal weight (none scored: all cash)."""
        n = sc.notna().sum(axis=1)
        top = sc.rank(axis=1, ascending=False, method="first").le(n // 3, axis=0)
        return positions(top.astype(float).where(sc.notna()), "time_series")

    spy_book = r_oo["SPY"] - rf
    lake = load_bundle(
        [SignalInput(kind="etf_bars", ids=["SPY", "IEF"])],
        research_clock=END,
        start="1999-01-01",
    )
    ief_oo = open_to_open_returns(adjusted_open(lake, ["SPY", "IEF"]))
    ief = ief_oo["IEF"].reindex(r_oo.index) - rf

    weights = {
        LS_GATE: (positions(scores, "cross_sectional"), True),
        LS_PLAIN: (positions(plain, "cross_sectional"), True),
        LO_GATE: (top_third(scores), False),
        LO_PLAIN: (top_third(plain), False),
        TOP25: (
            positions(
                (scores.rank(axis=1, ascending=False) <= len(universe) // 3)
                .astype(float)
                .where(scores.notna()),
                "time_series",
            ),
            False,
        ),
        EW: (
            positions(plain.notna().astype(float).where(plain.notna()), "time_series"),
            False,
        ),
    }
    books = {name: run(w, sf) for name, (w, sf) in weights.items()}
    costs2 = {
        name: run(w, sf, scale_cost(cost_bps, 2.0)) for name, (w, sf) in weights.items()
    }

    # the rebuilt books must be the recorded ones
    for name, stage in (
        (LS_GATE, "portfolio_signal"),
        (TOP25, "portfolio_top_25"),
        (LS_PLAIN, "baseline_portfolio_momentum_12_1"),
    ):
        saved = store.get("05_portfolio", stage)["net"]
        mine = books[name]["net"].reindex(saved.index)
        assert np.allclose(
            mine, saved, atol=1e-10
        ), f"{name} is not the recorded {stage}"

    start = books[LS_GATE].index[0]
    index = books[LS_GATE].index

    def on_index(s: pd.Series) -> pd.Series:
        return s.reindex(index).fillna(0.0)

    # 60/40 reset each month, above cash
    month = index.to_period("M")
    first_of_month = pd.Series(month != np.r_[month[:1] - 1, month[:-1]], index=index)
    drift, mix = np.array([0.6, 0.4]), []
    for day, a, b in zip(index, on_index(spy_book), on_index(ief)):
        if first_of_month[day]:
            drift = np.array([0.6, 0.4])
        total = float(drift @ np.array([a, b]))
        mix.append(total)
        drift = drift * (1 + np.array([a, b])) / (1 + total)

    net = pd.DataFrame({name: on_index(b["net"]) for name, b in books.items()})
    net2 = pd.DataFrame({name: on_index(b["net"]) for name, b in costs2.items()})
    net[SPY] = on_index(spy_book)
    net[MIX] = pd.Series(mix, index=index)
    net2[SPY], net2[MIX] = net[SPY], net[MIX]
    spy = net[SPY]

    # ---- specs for the two charts ----
    def spec(name, desc, color, holds, differs, **kw) -> BookSpec:
        return BookSpec(
            name, desc, color, excess=True, holds=holds, differs=differs, **kw
        )

    specs = {
        LS_GATE: spec(
            LS_GATE,
            "开关开时按 12-1 动量排名多强空弱；停时目标空仓",
            "#1f5fbf",
            "77 只股票 ETF，多空相抵",
            "这张卡检验的规则",
            main=True,
        ),
        LS_PLAIN: spec(LS_PLAIN, "同一个排名，一直持有", "#e07b39", "同 77 只，多空相抵", "没有开关"),
        LO_GATE: spec(
            LO_GATE,
            "开关开时拿最强的三分之一，停时目标是国库券",
            "#1f5fbf",
            "股票 ETF 或国库券",
            "能实际持有的版本",
            main=True,
        ),
        LO_PLAIN: spec(LO_PLAIN, "最强的三分之一，一直持有", "#e07b39", "股票 ETF", "没有开关"),
        TOP25: spec(
            TOP25, "开关开时固定拿前 25 只（早年不足 25 只时等于全部）", "#8e6bbf", "股票 ETF 或国库券", "引擎记录里的那本"
        ),
        EW: spec(EW, "当天有动量值的基金全部等额持有", "#2a9d8f", "股票 ETF", "不排名"),
        SPY: spec(SPY, "超过国库券的部分，不计成本", "#555555", "SPY", "参照", dash="dot"),
        MIX: spec(
            MIX, "超过国库券的部分，月初调回 60/40，不计成本", "#9a9a9a", "SPY、IEF", "参照", dash="dash"
        ),
    }
    ls_names = [LS_GATE, LS_PLAIN]
    lo_names = [LO_GATE, LO_PLAIN, TOP25, EW, SPY, MIX]
    labels = {
        k: v["label"]
        for k, v in yaml.safe_load(LABELS.read_text()).items()
        if isinstance(v, dict) and "label" in v
    }

    held_lo = held_of(weights[LO_GATE][0]).shift(2).reindex(index).fillna(0.0) * 100
    held_lo = held_lo.loc[:, held_lo.abs().sum() > 0]
    held_ls = held_of(weights[LS_GATE][0]).shift(2).reindex(index).fillna(0.0) * 100
    held_ls = held_ls.loc[:, held_ls.abs().sum() > 0]

    marks = [(LATER, "2022 起 →")]
    chart_ls = book_chart(
        net[ls_names],
        {n: specs[n] for n in ls_names},
        holdings=held_ls,
        holdings_book=LS_GATE,
        labels=labels,
        holdings_view="sleeve",
        marks=marks,
        same_vol="open",
        element_id="bcls",
        fig_label="图 1",
        table_label="表 1",
        caption="多空组合（扣费后）：1 元的增长、回撤、开关组合的持仓（占本金 %，空头为负）",
    )
    chart_lo = book_chart(
        net[lo_names],
        {n: specs[n] for n in lo_names},
        holdings=held_lo,
        holdings_book=LO_GATE,
        labels=labels,
        holdings_view="sleeve",
        marks=marks,
        same_vol="open",
        element_id="bclo",
        fig_label="图 2",
        table_label="表 3",
        caption="只做多的几本账（超过现金，扣费后）：增长、回撤、开关只做多账本持有的股票（占本金 %；到 100% 之间的空白是国库券）",
        include_style=False,
    )

    # ---- the tables of plan section 4 ----
    all_names = ls_names + lo_names
    st_all = {n: stats(net[n], spy) for n in all_names}
    st_all2 = {n: stats(net2[n], spy) for n in all_names}
    short = {
        LS_GATE: "开关多空",
        LS_PLAIN: "普通多空",
        LO_GATE: "开关只做多",
        LO_PLAIN: "普通只做多",
        TOP25: "开关前 25 只",
        EW: "全部等额",
        SPY: "SPY",
        MIX: "60/40",
    }

    def off_days(name: str) -> pd.Series:
        """Days on which a gated book's target is all cash (the gate, as traded)."""
        w = weights[name][0].reindex(columns=universe).fillna(0.0)
        return held(w, rb).shift(2).reindex(index).fillna(0.0).abs().sum(axis=1) < 1e-12

    def bills_share(name: str, sl: slice) -> str:
        if name in (SPY, MIX, EW, LS_PLAIN, LO_PLAIN):
            return "—"
        return f"{100 * off_days(name).loc[sl].mean():.0f}%"

    def period_table(label: str) -> str:
        sl = slice(*PERIODS[label])
        rows = []
        for n in all_names:
            a = stats(net[n].loc[sl], spy.loc[sl])
            b = stats(net2[n].loc[sl], spy.loc[sl])
            rows.append(
                [
                    short[n],
                    pct(a["ret"]),
                    pct(a["vol"]).lstrip("+"),
                    num(a["sharpe"]),
                    num(b["sharpe"]),
                    pct(a["dd"]),
                    num(a["calmar"]),
                    f"{a['beta']:+.2f}",
                    pct(a["crash"]),
                    bills_share(n, sl),
                ]
            )
        head = [
            "账本",
            "年收益",
            "波动",
            "夏普",
            "夏普（成本 2 倍）",
            "最大回撤",
            "卡玛",
            "对标普的敏感度",
            "SPY 最差 5% 月份里月均",
            "开关关着的时间",
        ]

        def part(columns: List[int]) -> str:
            return table(
                [head[i] for i in columns], [[r[i] for i in columns] for r in rows]
            )

        return (
            part([0, 1, 3, 5, 7])
            + "<details><summary>其余几列：波动、成本翻倍、卡玛、最差的月份（点开）</summary>"
            + part([0, 2, 4, 6, 8, 9])
            + "</details>"
        )

    vol_table = table(
        ["账本", "调到 10% 要乘的倍数", "年收益", "最大回撤", "卡玛", "夏普（不随倍数变）"],
        [
            [
                short[n],
                f"{s['k']:.2f}",
                pct(s["ret_v"]),
                pct(s["dd_v"]),
                num(s["calmar_v"]),
                num(s["sharpe"]),
            ]
            for n, s in st_all.items()
        ],
    )

    # same beta as each long-only book: b x SPY above cash
    beta_rows = []
    for n in (LO_GATE, LO_PLAIN, TOP25, EW):
        s = st_all[n]
        same = s["beta"] * float(spy.mean() * 252)
        beta_rows.append(
            [
                short[n],
                f"{s['beta']:.2f}",
                pct(s["ret"]),
                pct(same),
                pct(s["ret"] - same),
            ]
        )
    beta_table = table(["账本", "对标普的敏感度", "年收益（超现金）", "同样 β 的 SPY（超现金）", "差"], beta_rows)

    years = sorted(set(index.year))
    year_rows = []
    for y in years:
        sl = slice(f"{y}-01-01", f"{y}-12-31")
        year_rows.append(
            [
                str(y)
                + ("（2 月起）" if y == years[0] else "（到 9 月）" if y == years[-1] else "")
            ]
            + [
                pct(float((1 + st_all[n]["k"] * net[n].loc[sl]).prod() - 1))
                for n in all_names
            ]
        )
    year_table = table(["年份"] + [short[n] for n in all_names], year_rows)

    # ---- the gate by the day of the month ----
    ic_on = store.get("04_eval", "ic_daily_primary")["rank_ic"]
    ic_all = store.get("04_eval", "baseline_ic_momentum_12_1")["rank_ic"]
    assert np.allclose(
        ic_all.reindex(ic_on.index), ic_on, atol=1e-12
    ), "gate-on IC is not plain momentum's"
    frame, _ = ic_by_read_day(scores, ic_on, ic_all)
    last21 = frame[frame.k <= 20]
    halves = {
        "全部": last21,
        "2001–2012": last21.loc[:"2012-12-31"],
        "2013–2025": last21.loc["2013-01-01":],
    }
    curves = {name: on_off(z) for name, z in halves.items()}
    fig = go.Figure()
    for (name, y), color, width in zip(
        curves.items(), ("#1f5fbf", "#e07b39", "#2a9d8f"), (3.2, 1.4, 1.4)
    ):
        fig.add_trace(
            go.Scatter(
                x=list(y.index),
                y=[round(float(v), 4) for v in y],
                name=name,
                mode="lines+markers",
                line=dict(color=color, width=width),
            )
        )
    fig.add_hline(y=0, line_color="#888", line_width=1)
    fig.add_annotation(
        x=0,
        y=float(curves["全部"].loc[0]),
        text="数据探索页只读了这一天",
        showarrow=True,
        ax=70,
        ay=170,
    )
    fig.update_layout(
        height=440,
        margin=dict(l=55, r=10, t=60, b=55),
        template="plotly_white",
        legend=dict(orientation="h", y=1.18, x=0),
        xaxis=dict(title="离月末还有几个交易日（0 = 月末）", dtick=2),
        yaxis=dict(title="排名准确度：开 减 关"),
    )
    chart_day = fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        config={"responsive": True, "displayModeBar": False},
    )

    def on_off_row(label: str, mask: pd.Series) -> List[str]:
        z = frame[mask.reindex(frame.index)]
        a, b = z.ic[z.on].mean(), z.ic[~z.on].mean()
        return [
            label,
            num(float(a), 3),
            num(float(b), 3),
            num(float(a - b), 3),
            f"{int(z.on.sum())} / {int((~z.on).sum())}",
        ]

    day_rows = [
        on_off_row("全部交易日（记录值）", frame.k >= 0),
        on_off_row("当月最后一天", frame.k == 0),
        on_off_row("当月最后五天", frame.k < 5),
        on_off_row("离月末 13 到 18 天", frame.k.between(13, 18)),
    ]
    day_table = table(["读开关的日子", "开时的准确度", "关时的准确度", "开减关", "开 / 关的天数"], day_rows)
    t_all = nw_t_of_difference(frame)
    day_all = frame.ic[frame.on].mean() - frame.ic[~frame.on].mean()

    # ---- the recorded gates ----
    prim = result["primary"]
    base = result["baselines"]
    fdr = result["fdr"]
    ic_on_mean, ic_plain_mean = float(prim["mean"]), float(ic_all.mean())
    mom_alpha = base["momentum_12_1"]["spanning"]["alpha_annual"]
    mom_t = base["momentum_12_1"]["spanning"]["alpha_tstat"]
    iv = base["inverse_vol"]
    gate_rows = [
        [
            "碰巧的概率（按同类试过 14 次放大以后）",
            f"{fdr['bh_adjusted_p']:.4f}",
            "≤ 0.067",
            "过（把这张卡自己先前看过的那几次也算进去，是 0.0518，仍低于 0.067）",
        ],
        ["排名准确度高于普通 12-1 动量", f"{ic_on_mean:.4f} 对 {ic_plain_mean:.4f}", "更高", "过"],
        [
            "扣掉普通动量能解释的部分以后还剩多少",
            f"每年 {pct(mom_alpha)}，和零分不开（t {mom_t:.2f}）",
            "大于 0",
            "过（但几乎是零）",
        ],
        [
            "排名准确度高于按波动倒数",
            f"{ic_on_mean:.4f} 对 {iv['ic_mean']:.4f}；剩下的部分 t {iv['spanning']['alpha_tstat']:.2f}",
            "更高，而且剩下的部分大于 0",
            "过",
        ],
        ["排名准确度高于全部等额", "等额没有排序，无仓位", "—", "过"],
        ["排名准确度的半衰期", f"{result['decay']['half_life_days']:.1f} 天", "≥ 5 天", "过"],
        [
            "不重叠样本的 t",
            f"{prim['tstat_nonoverlap']:.2f}（{prim['n_nonoverlap']} 个）",
            "≥ 1.282",
            "过",
        ],
    ]
    gate_table = table(["门槛（筛选规则第 3 套）", "这次的数", "要求", "结果"], gate_rows)

    # ---- three worst stretches of the recorded book, with the event-study tool ----
    prices = (1 + r_oo.fillna(0.0)).cumprod()
    w_ls = held_of(weights[LS_GATE][0]).shift(2).reindex(index).fillna(0.0)
    names_zh = {t: f"{t} {labels.get(t, '')}".strip() for t in universe}
    eb = es_book.Book(
        name=LS_GATE,
        net=net[LS_GATE],
        weights=w_ls.loc[:, w_ls.abs().sum() > 0].rename(columns=names_zh),
        prices=prices.rename(columns=names_zh),
        sleeves={"股票 ETF": [names_zh[t] for t in universe]},
        about="12-1 动量排名多空，只在过去 21 天赢家跑赢输家时持有",
        run="momentum_after_gain_xs_idea070",
        made="2026-12-23",
        saved="2026-12-23",
        costs="每只 ETF 实测单边 3–14bp，不交易带为平均仓位的 25%",
        trading="每 5 个交易日读一次，次日开盘成交；价格线是含分红的开盘价累计指数",
    )
    worst = es_book.worst_stretches(net[LS_GATE], 3)
    plain_rows = [
        [
            f"{r['peak']} → {r['trough']}",
            str(r["regained"]).replace("not yet", "尚未收复"),
            pct(
                float(
                    (
                        1
                        + net[LS_PLAIN].loc[
                            pd.Timestamp(r["peak"])
                            + pd.Timedelta(days=1) : pd.Timestamp(r["trough"])
                        ]
                    ).prod()
                    - 1
                )
            ),
            pct(
                float(
                    (
                        1
                        + net[LS_GATE].loc[
                            pd.Timestamp(r["peak"])
                            + pd.Timedelta(days=1) : pd.Timestamp(r["trough"])
                        ]
                    ).prod()
                    - 1
                )
            ),
        ]
        for r in es_book.worst_stretches(net[LS_PLAIN], 3).to_dict(orient="records")
    ]
    plain_table = table(["高点 → 低点", "收复", "普通多空", "开关多空同期"], plain_rows)
    (reports / EPISODES).mkdir(parents=True, exist_ok=True)
    ep_rows, ep_links = [], []
    for i, ep in enumerate(worst.to_dict(orient="records"), 1):
        peak, trough = pd.Timestamp(ep["peak"]), pd.Timestamp(ep["trough"])
        a = index[max(index.get_loc(peak) - 10, 0)]
        z = index[min(index.get_loc(trough) + 21, len(index) - 1)]
        study = es_panels.build(
            eb,
            str(a.date()),
            str(z.date()),
            phases=[es_panels.Phase(peak, trough, "red", "高点到低点")],
        )
        written = es_render.write(study, reports / EPISODES, pictures=False)
        window = es_book.Window.of(eb, str(peak.date()), str(trough.date()))
        loss = es_book.profit_by_holding(eb, window).iloc[-1].sort_values()
        sl = slice(peak + pd.Timedelta(days=1), trough)

        def total(n: str) -> str:
            return pct(float((1 + net[n].loc[sl]).prod() - 1))

        link = written["page"].relative_to(reports).as_posix()
        ep_links.append(
            f'<li><a href="{link}">第 {i} 段：{peak.date()} → {trough.date()} 的逐日价格、仓位、亏损分解</a></li>'
        )
        ep_rows.append(
            [
                f"第 {i} 段",
                f"{peak.date()} → {trough.date()}",
                str(ep["regained"]).replace("not yet", "尚未收复"),
                total(LS_GATE),
                total(LS_PLAIN),
                total(SPY),
                "，".join(
                    f"{'利息减成本' if k == es_book.RESIDUAL else k} {v:+.1f}"
                    for k, v in loss.head(3).items()
                    if v < 0
                ),
            ]
        )
    ep_table = table(
        ["段", "高点 → 低点", "收复", "开关多空", "普通多空同期", "SPY 同期（超现金）", "亏得最多（点）"], ep_rows
    )

    lo_worst = es_book.worst_stretches(net[LO_GATE], 3)
    lo_rows = [
        [
            f"{r['peak']} → {r['trough']}",
            str(r["regained"]).replace("not yet", "尚未收复"),
            pct(r["depth %"] / 100),
            pct(
                float(
                    (
                        1
                        + net[LO_PLAIN].loc[
                            pd.Timestamp(r["peak"])
                            + pd.Timedelta(days=1) : pd.Timestamp(r["trough"])
                        ]
                    ).prod()
                    - 1
                )
            ),
            pct(
                float(
                    (
                        1
                        + net[SPY].loc[
                            pd.Timestamp(r["peak"])
                            + pd.Timedelta(days=1) : pd.Timestamp(r["trough"])
                        ]
                    ).prod()
                    - 1
                )
            ),
        ]
        for r in lo_worst.to_dict(orient="records")
    ]
    lo_ep_table = table(["高点 → 低点", "收复", "开关只做多", "普通只做多同期", "SPY 同期"], lo_rows)

    fail = (SPEC.parent / "failtest.md").read_text()
    zh_proxy = {
        "high_vol": "VIX 高于 25",
        "equity_bear": "SPY 比一年高点低 20% 以上",
        "post_2021": "2021 年以后",
    }
    fail_rows = []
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
    assert fail_rows, "no fail-test rows read"
    fail_table = table(["事先写的“该失效”的情形", "天数", "情形内平均准确度", "情形外", "差（t）"], fail_rows)

    notation = notation_table(
        [
            (
                "m_{i,t}",
                "m i t",
                "基金 i 的 12-1 动量：过去 252 个交易日到 21 个交易日前的总回报",
                "小数",
                "0.20 = 涨了 20%",
            ),
            ("U_t", "U t", "21 天前动量最强的三分之一基金，过去 21 个交易日的等额平均回报", "小数", "0.02 = 涨 2%"),
            ("D_t", "D t", "21 天前动量最弱的三分之一基金，过去 21 个交易日的等额平均回报", "小数", "0.01 = 涨 1%"),
            ("F_t", "F t", "赢家减输家：U 减 D", "小数", "+0.01 = 赢家多赚 1%"),
            ("G_t", "G t", "开关：F 大于零为 1，否则 0", "0 或 1", "1 = 今天持有"),
            ("q_{i,t}", "q i t", "动量名次减去平均名次", "名次", "77 只时在 −38 到 +38"),
            ("w_{i,t}", "w i t", "仓位占本金的比例，多头为正", "小数", "0.02 = 本金的 2%"),
            (
                r"\mathrm{IC}_t",
                "I C t",
                "排名准确度：t 日的动量名次和以后 21 天超额回报名次的秩相关",
                "−1 到 +1",
                f"全部日子平均 {ic_plain_mean:.3f}",
            ),
            ("k", "k", "读开关的那天离月末还有几个交易日", "交易日", "0 = 当月最后一天"),
            (
                r"\beta",
                "beta",
                "账本日收益对 SPY（超现金）日收益的回归斜率",
                "倍",
                f"{st_all[TOP25]['beta']:.2f}",
            ),
            (
                "k_v",
                "k v",
                "把一本账调到每年 10% 波动要乘的倍数 = 10% 除以它的波动",
                "倍",
                f"{st_all[LS_GATE]['k']:.2f}",
            ),
        ]
    )

    gate_beta = st_all[TOP25]
    gap_top25 = gate_beta["ret"] - gate_beta["beta"] * float(spy.mean() * 252)
    s_g, s_p = st_all[LS_GATE], st_all[LS_PLAIN]
    lo_gap = {
        n: st_all[n]["ret"] - st_all[n]["beta"] * float(spy.mean() * 252)
        for n in (LO_GATE, LO_PLAIN)
    }
    lo_flat = bills_share(LO_GATE, slice(None, None))
    left = {}
    for n, frame_ in ((LS_GATE, held_ls), (LO_GATE, held_lo)):
        left[n] = float(frame_.abs().sum(axis=1)[off_days(n)].mean()) / 100
    on_gross = {}
    for n, frame_ in ((LS_GATE, held_ls), (LO_GATE, held_lo)):
        on_gross[n] = float(frame_.abs().sum(axis=1)[~off_days(n)].mean()) / 100
    n_wins = sum(
        float((1 + st_all[LS_GATE]["k"] * net[LS_GATE].loc[str(y)]).prod())
        > float((1 + st_all[LS_PLAIN]["k"] * net[LS_PLAIN].loc[str(y)]).prod())
        for y in years
    )
    lo_wins = sum(
        float((1 + st_all[LO_GATE]["k"] * net[LO_GATE].loc[str(y)]).prod())
        > float((1 + st_all[LO_PLAIN]["k"] * net[LO_PLAIN].loc[str(y)]).prod())
        for y in years
    )
    late_g = stats(net[LS_GATE].loc[LATER:], spy.loc[LATER:])
    late_p = stats(net[LS_PLAIN].loc[LATER:], spy.loc[LATER:])

    page = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>IDEA-070 动量停一停：回测</title>{plotly_script()}
<script src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"></script>
<style>
body{{font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;max-width:1040px;margin:0 auto;padding:18px 14px 70px;color:#191919;line-height:1.65}}
h1{{font-size:23px}} h2{{font-size:18px;margin-top:34px;border-bottom:2px solid #1f5fbf;padding-bottom:4px}} h3{{font-size:15.5px}}
.tag{{display:inline-block;background:#1f5fbf;color:#fff;border-radius:4px;padding:1px 9px;font-size:13px}}
.box{{border:2px solid #b3372f;border-radius:8px;padding:6px 16px;background:#fdf6f5}}
.t{{overflow-x:auto}} table{{border-collapse:collapse;font-size:13px;margin:8px 0}} th,td{{border:1px solid #ddd;padding:4px 8px;text-align:left;white-space:nowrap}} th{{background:#f4f6fa}}
mjx-container[display="true"]{{overflow-x:auto;overflow-y:hidden}} .notation{{overflow-x:auto}} .notation td{{white-space:normal}}
.r{{font-size:13.5px;color:#444;background:#f7f7f7;border-radius:6px;padding:8px 12px}}
</style></head><body>
<p><span class="tag">回测页 · 正式记录的一次试验</span> 这一页只重读那一次正式检验存下的结果，没有再跑</p>
<h1>IDEA-070 动量停一停：赢家刚赢过才按动量持有</h1>
<div class="box">
<p><b>检验达标，单独不强。开关没有让动量变好。</b></p>
<p>扣费后，开关版多空组合每单位风险赚的（夏普 {num(s_g['sharpe'])}）和一直持有的普通动量（{num(s_p['sharpe'])}）一样。（夏普 = 每冒一份波动赚多少，同一段时间标普大约 0.47；卡玛 = 每年收益 ÷ 最大回撤。）
能实际持有的版本（固定前 25 只）比同样市场风险的标普每年少赚约 {abs(100 * gap_top25):.0f} 个百分点；一直持有的普通只做多反而多赚约 {100 * lo_gap[LO_PLAIN]:.1f} 个百分点。</p>
<p>数据探索里看到的好处来自“月末那一天读开关”：月中读，效果反过来。</p>
</div>
{table(["数字从哪来", "性质", "生成时间", "数据到"],
       [["这一次正式检验的记录", "正式检验，只跑了一次；同类想法到这次一共算了 14 次", "2026-12-23", "2025-09-30"],
        ["两组账本、逐年、最差三段", "从这次记录保存的分数和收益重建；多空组合和前 25 只与记录逐日相同", "2026-12-23", "2025-09-30"],
        ["按读开关的日子分的准确度（图 3）", "运行之后才看的；以后立新规则要把这 21 个读数计入", "2026-12-23", "2025-09-30"]])}
<p>配套：<a href="{EXPLORE}">数据探索页</a>（运行前做的）。</p>

<h2>一、账本长什么样</h2>
<p>所有曲线都是超过现金的收益、扣过成本（SPY 和 60/40 不计成本）。打开时是“同样 10% 波动”：每本账乘一个固定倍数，冒的险一样大再比；点“原样”看本来的样子。</p>
{books_table({n: specs[n] for n in all_names}, "表 0")}
<h3>多空组合：开关版对普通动量</h3>
{chart_ls}
{reads("比两条线的终点和回撤深度。开关版要有价值，得在同样波动下明显更高，或回撤明显更浅。", f"两条线的单位风险收益几乎一样（{num(s_g['sharpe'])} 对 {num(s_p['sharpe'])}）。开关版的回撤浅一些（同样 10% 波动下 {pct(s_g['dd_v'])} 对 {pct(s_p['dd_v'])}），但两个都深，而且年收益几乎一样低。2022 年以后开关版明显更差：夏普 {num(late_g['sharpe'])}，普通版 {num(late_p['sharpe'])}。")}
<h3>只做多的几本账</h3>
{chart_lo}
{reads("先看开关只做多这条粗线，跟普通只做多比（差别只有开关），再跟 SPY 和 60/40 比（同样波动下谁高）。下面的持仓图掉到两成左右的地方就是停手的时间；停手时股票没有卖光，开着时有时超过 100%（见第八节）。", f"同样 10% 波动下，开关只做多一年 {pct(st_all[LO_GATE]['ret_v'])}，普通只做多 {pct(st_all[LO_PLAIN]['ret_v'])}，SPY {pct(st_all[SPY]['ret_v'])}，60/40 {pct(st_all[MIX]['ret_v'])}（日均收益 × 252）。普通只做多比同样市场风险的标普每年多赚 {pct(lo_gap[LO_PLAIN])}（基金有幸存者偏差），加上开关变成 {pct(lo_gap[LO_GATE])}：开关在 {lo_flat} 的时间里关着，错过的比躲开的多。")}
<p>表 4：扣掉同样市场风险的那一份（超过现金部分，全部时段）</p>{beta_table}
{reads("“同样 β 的 SPY”是只靠承担一样多的股市风险就能拿到的钱。“差”是选基金和开关额外带来的。", "两本开关账本的“差”是负的；一直持有的普通只做多是正的。开关让能实际持有的版本变差了。")}

<h2>二、为什么：开关在月末读看着有用，月中读反过来</h2>
<p>开关开的日子里，组合持有的就是普通动量排名。所以要问的只是：开的日子，动量排名是不是比关的日子准。全部日子平均：开 {num(float(frame.ic[frame.on].mean()), 3)}，关 {num(float(frame.ic[~frame.on].mean()), 3)}，
差 {num(float(day_all), 3)}，考虑重叠后的 t 只有 {t_all:.1f}。</p>
{chart_day}
<p><b>图 3</b>：按读开关那天离月末还有几个交易日分组，开时的排名准确度减关时的。横轴 0 是当月最后一天。</p>
{reads("线在零上方 = 那天读开关是有用的；零下方 = 反着的（停手时反而更准）。三条线看两半时间形状像不像。", "离月末 10 天以内读（含刚过上个月末的 19–20 天处）为正，月中（离月末 12 到 18 天）读为负，2001–2012 和 2013–2025 两段都是这个形状。数据探索页按月末读，看到的是 21 种读法里最好的一两天。这是运行后才看到的，不能据此改成“只在月末读”再说它达标：那是一条新规则，要把这 21 个读数计入次数。后来用 1963 到 2000 年美国个股的动量再查（IDEA-114），月末读并不比月中读更准。")}
<p>表 5</p>{day_table}
{reads("比“开减关”这一列。", "月末附近是正的，月中是反的；正式检验每 5 天读一次，各种读数日混在一起，平均下来接近零。")}

<h2>三、门槛表：检验为什么达标</h2>
<p>表 6</p>{gate_table}
{reads("逐行比“这次的数”和“要求”。", f"门槛里和普通动量比的那一项只要求剩下的部分大于零：{pct(mom_alpha)} 一年、t {mom_t:.2f} 就够了。筛选是在问“排序有没有信息、是不是不比普通动量差”，不是问“开关值不值得多做”。按规则记达标，账本保留；要不要做是另一个判断。")}

<h2>四、表格：两段时间、两种成本、最差的月份</h2>
<p>表 7：全部时段</p>{period_table("全部（2001-02 到 2025-09）")}
<p>表 8：2001–2021</p>{period_table("2001–2021")}
<p>表 9：2022–2025-09</p>{period_table("2022–2025-09")}
{reads("比同一张表里开关版和普通版两行；再看成本翻倍后 夏普掉多少，SPY 最差月份里谁亏得少。", "两段时间里开关都没有带来好处，2022 年以后两对账本开关版都更差。开关多空成本翻倍后 夏普掉得最多。股市最差的月份里开关只做多比普通只做多亏得少，主要因为它承担的市场风险（β）小得多。")}
<p>表 10：都调到每年 10% 波动（全部时段，各账本用自己的固定倍数）</p>{vol_table}
{reads("倍数大于 1 是加杠杆。比年收益、回撤、卡玛。", "同样风险下，开关多空的回撤比普通多空浅几个点，但两者年收益都远低于 SPY 和 60/40。")}
<p>表 11：逐年收益（超过现金，都按表 10 的倍数调到 10% 波动）</p>{year_table}
{reads("横着比同一年的开关版和普通版。", f"{len(years)} 年里开关多空赢普通多空 {n_wins} 年，开关只做多赢普通只做多 {lo_wins} 年。多空这一对看不出稳定的好处；只做多这一对开关多数年份落后。")}

<h2>五、最差的三段</h2>
<h3>开关多空组合（筛选记录的账本）</h3>
<p>表 12</p>{ep_table}
<ul>{''.join(ep_links)}</ul>
<p>表 13：反过来，普通多空最差的三段里开关版如何</p>{plain_table}
{reads("两张表一起看：只看表 12 会偏向普通版（段是按开关版最差挑的），只看表 13 会偏向开关版。点链接看每天的价格、仓位和哪只基金亏的。", "开关版自己最差的三段里，普通版同期亏得也多或更多；它把深坑变浅了一些，但没有把长期收益变高。逐日明细页只放在本机的研究报告文件夹，不进仓库。这里看到的任何改进想法都是事后发现的，要另立卡、算新试验。")}
<h3>开关只做多</h3>
<p>表 14</p>{lo_ep_table}
{reads("比同一段里的普通只做多和 SPY。", "最深的回撤来自股市整体下跌。2008 年开关版少亏一些；2020 年春天开关一次也没关（两本亏得一样）；2001–2002 反而多亏。")}

<h2>六、事先写的“什么时候该失效”（不决定结果）</h2>
<p>表 15</p>{fail_table}
{reads("“情形内”低于“情形外”，说明论点说的失效条件对得上。", "论点里写的前两个失效条件都应验了：高波动（VIX 高于 25）和熊市里排名准确度为负，差异显著；2021 年以后偏弱，但不显著。")}

<h2>七、构建方法和符号</h2>
<p><b>一句话：</b>过去一个月赢家跑赢输家，就按排名持有；否则停手。</p>
<details><summary>公式（点开）</summary><p>$$F_t=U_t-D_t$$</p><p>$$G_t=1\\{{F_t>0\\}}$$</p><p>$$w_{{i,t}}=G_t\\,\\frac{{q_{{i,t}}}}{{\\sum_j |q_{{j,t}}|}}$$</p></details>
<p>直觉：动量常常“一阵一阵”的，所以只在最近一个月赢家确实在赢的时候持有排名。77 只股票 ETF，2001-02 开始时只有 22 只有数据，之后逐步增加；
每 5 个交易日读一次，次日开盘成交；每只 ETF 按实测单边成本收费，偏离目标不到平均仓位的 25% 不动。</p>
{notation}

<h2>八、这些数字的局限</h2>
<ul>
<li>基金是今天还活着的那些，关掉的不在里面，结果偏乐观。</li>
<li>ETF 行情有一个已知的小问题，涉及其中 10 只（含 EEM、EFA）；ETF 行情和国库券利率核对过，有几处小问题，不影响结论。</li>
<li>筛选评判的是多空排名和固定前 25 只；卡片原本想的“只做多前三分之一、停时拿国库券”是本页另外画的，不是门槛评判过的账本。</li>
<li>2021 年以后的数据在数据探索里已经部分看过（开关换向次数、动量差的均值），只能算弱证据。</li>
<li><b>停手时账本并没有空仓。</b>引擎的“不交易带”规定偏离目标不到平均仓位的 25% 就不动，目标变成零时每只基金只卖到带的边缘：开关关着的日子里，多空账本平均还留着 {100 * left[LS_GATE]:.0f}% 的总仓位，只做多账本还留着 {100 * left[LO_GATE]:.0f}%。同一个机制下，开关开着时新仓位叠在没卖掉的旧仓位上，总仓位平均 {100 * on_gross[LO_GATE]:.0f}%（只做多，略带杠杆）。记录的账本就是这样算的，本页没有换一种算法重跑。排名准确度（门槛的主指标）不受影响。</li>
<li>按真实下单算一遍（只买整数股，本金 5 万美元），两本都算超过现金的部分：开关多空 夏普 0.05、最大回撤 −19.6%；前 25 只 夏普 0.04、最大回撤 −56.8%。同样口径，不按整数股算是 0.20 和 0.23。（2026-12-23 更正：原先前 25 只写的 0.12 含现金利息，和多空不是一个口径。）</li>
</ul>
<p><b>逐股回放为什么差这么多。</b>筛选的规则只调到“不交易带”的边缘，所以开关关掉以后还有约四分之一的仓位没卖。对前 25 只那本，这些没卖掉的仓位扣费前每年赚了约 2 个百分点；逐股回放会全部卖掉，没有这一块。其余的差是小账户的交易成本。所以前 25 只那本和同样市场风险的标普比，筛选的账本每年少赚约 2 个百分点，逐股回放少约 4 个百分点。多空那本的剩余仓位没有赚钱，它的差几乎都是成本。</p>
<p>和现金比的时候要知道：这一页扣掉的现金利息只有国库券利率的约七成（利率除以 360，只算交易日）。按全额扣，SPY 的 夏普是 0.44，不是 0.47；只做多的几本账也会低一点。</p>

<h2>九、下一步</h2>
<p>可以入池：和旧底仓放在一起已经算过（2026-12-23 的组合研究，233 个月）：给它一成风险，旧底仓的夏普从 0.59 变成 0.594（用它的逐股回放是 0.574），没有明显变好；要不要做正式评审等你定。月末追涨那个问题 2026-12-24 查过（IDEA-114，1963 到 2000 年）：上个完整自然月并不比最近几天更有用，不支持“追涨按自然月行动”。</p>
</body></html>
"""
    target = HERE / PAGE
    target.write_text(page, encoding="utf-8")
    print(f"written: {target}  ({target.stat().st_size / 1e6:.1f} MB)")
    for p in sorted((reports / EPISODES).iterdir()):
        print(f"  {p.name}  {p.stat().st_size / 1e6:.1f} MB")
    for n in all_names:
        print(
            short[n],
            {
                k: round(v, 4)
                for k, v in st_all[n].items()
                if k in ("ret", "sharpe", "dd", "beta", "dd_v", "ret_v")
            },
            "2x",
            round(st_all2[n]["sharpe"], 3),
        )
    print("late", round(late_g["sharpe"], 3), round(late_p["sharpe"], 3))
    for row in day_rows + gate_rows + beta_rows + ep_rows + lo_rows + fail_rows:
        print(" | ".join(row))
    for name, y in curves.items():
        print(name, " ".join(f"{v:+.3f}" for v in y))
    print(
        "on-off all days",
        round(float(day_all), 4),
        "t",
        round(t_all, 2),
        "first day",
        start.date(),
    )
    return target


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else REPORTS)
