"""The Chinese page "what got into the strategy basket, what did not, and what each really earns" (G296, owner, 2026-12-24).

    python knowledge/studies/2026-12-24_what_gets_in/correct_051.py           # results/: IDEA-051 with the release dates
    python knowledge/studies/2026-12-24_what_gets_in/correct_017.py           # results/: IDEA-017 with ties sharing the place
    python knowledge/studies/2026-12-24_what_gets_in/build_page.py            # write the page from the files here
    python knowledge/studies/2026-12-24_what_gets_in/build_page.py --refresh  # read the saved series and the ledger again

Descriptive only: saved daily series and the signal ledger are read again; no signal, screen, condition test, review or look
is run, and nothing after 2025-09-30 is read. Two cards' books are accounting corrections: IDEA-051 read the dollar index
before it was published (``correct_051.py``), and IDEA-017's long-only book bought neither of two funds with one score
(``correct_017.py``, G302, 2026-12-27); run those first if their files are missing. ``cards.json`` is the hand-read table of
63 cards (two readers, one judge);
``numbers.json`` is written by ``--refresh``. In a comparison both sides have cash taken off and stand at 10% yearly
volatility. No number of a card on exchange data is read or written; the books of IDEA-047, IDEA-052 and IDEA-074 are
counted and never drawn, as in the study of 2026-12-23. A sentence of the page that no longer holds stops the build.
"""

from __future__ import annotations

import argparse
import glob
import json
import math
import os
import sqlite3
from collections import Counter
from pathlib import Path

import numpy as np
import plotly.graph_objects as go
import yaml
from plotly.subplots import make_subplots

from knowledge.shared import lessons as L
from knowledge.shared.book_chart import plotly_script
from knowledge.shared.page_look import INK

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
NAME = "2026-12-24_全部策略_哪类更容易进_复核.html"
TITLE = "进了策略篮子的和没进的：各自赚的是什么"
END = "2025-09-30"
FROM = "2005-08-01"  # the earliest day any compared series is needed: the base book starts in September 2005

#: book shown -> (saved run, short name). One long-only book per card that can really be held.
SCREENS = {
    "IDEA-001": ("stock_bond_corr_regime_idea001", "股债相关择时"),
    "IDEA-005": ("issuance_mix_xs_idea005", "国债发行结构"),
    "IDEA-006": ("rebalance_flow_6040_idea006", "月末调仓"),
    "IDEA-008": ("bab_equity_xs_idea008", "低风险股票"),
    "IDEA-016": ("reserve_drain_idea016", "央行缩表停住"),
    "IDEA-017": ("credit_equity_wedge_idea017", "信用债还是股票"),
    "IDEA-040": ("trend_saturation_track_a_idea040", "趋势仓位拥挤"),
    "IDEA-049": ("duration_carry_ts_idea049", "国债期限择时"),
    "IDEA-051": ("dollar_trend_idea051", "美元走弱买海外"),
    "IDEA-052": ("vol_spike_idea052", ""),
    "IDEA-054": ("oil_shock_idea054", "油价冲击"),
    "IDEA-055": ("oil_beta_diffusion_idea055", "按油价挑国家"),
    "IDEA-056": ("seasonality_xs_idea056", "日历月规律"),
    "IDEA-062": ("lt_reversal_country_idea062", "长期跌多了反弹"),
    "IDEA-070": ("momentum_after_gain_xs_idea070", "赚钱后才追涨"),
    "IDEA-074": ("auction_cycle_ts_idea074_rs3", ""),
}
GATES = {
    "IDEA-036": ("cond_thresh_disp_gate_track_a_rp", "触发点距离开关"),
    "IDEA-047": ("cond_vix_term_gate_equity_rp", ""),
    "IDEA-048": ("cond_vol_blend_track_a_rp", "快慢波动开关"),
    "IDEA-086": ("cond_trend_gate_6040_equity_leg", "60/40 加趋势开关"),
}
LADDER = "knowledge/studies/2026-12-16_ladder-r1-r2-r4/results/ladder_daily.csv.gz"  # IDEA-096, no recorded test
NOT_DRAWN = ("IDEA-047", "IDEA-052", "IDEA-074")
#: recorded tests of cards on exchange data: no number is read. 067 counts as riding on stocks, by its card's words.
NO_NUMBER = {
    "policy_path_zq_idea050": None,
    "commodity_carry_xs_idea053": None,
    "currency_carry_xs_idea067": True,
}
LONG_SHORT = ("IDEA-006", "IDEA-017", "IDEA-049", "IDEA-051")
#: IDEA-051's recorded run read the dollar index before it was published; its books come from correct_051.py's files
DOLLAR = "dollar_trend_idea051"
#: IDEA-017's recorded long-only book bought neither of two funds that tied for its one place; correct_017.py's file has both
CREDIT = "credit_equity_wedge_idea017"
CORRECTED = {
    DOLLAR: {
        "long_flat": "results/idea051_corrected.csv.gz",
        "signal": "results/idea051_corrected_long_short.csv.gz",
    },
    CREDIT: {"top_1": "results/idea017_corrected.csv.gz"},
}

SOURCES = {
    "trend_momentum": "趋势动量",
    "carry_paid_to_hold": "拿着就有息",
    "macro_timing": "宏观择时",
    "forced_flows_calendar": "被迫交易和日历",
    "alarm_or_switch_on_a_book": "给组合加开关",
    "value_low_risk": "价值和低风险",
    "relative_mispricing": "相对便宜",
    "volatility_premium": "卖波动",
    "structure_of_the_book": "组合搭法",
}
FAMILIES = {
    "ts_momentum": "单个品种的趋势",
    "xs_momentum": "排名动量",
    "carry": "持有利息",
    "rates_curve": "利率曲线",
    "equity_risk_parity": "股票组合加开关",
    "multi_asset_risk_parity": "多资产组合加开关",
    "balanced_6040": "60/40 加开关",
    "macro_regime": "宏观状态",
    "flow_positioning": "资金流和仓位",
    "value": "价值",
    "defensive_vol": "低风险股票",
}
REASONS = {
    "met": "达标（进了）",
    "no_prediction": "没看到能用的预测力",
    "hidden_exposure": "主要是股票或国债",
    "too_small_after_costs": "有一点，盖不住成本",
    "alarm_late_or_false": "警报太晚或老误报",
    "one_episode": "只靠一段时间",
    "data_missing": "缺数据，还没法判断",
    "already_in_the_book": "底仓里已经有了",
    "fund_does_not_catch_it": "道理对，基金装不进去",
    "reason_not_borne_out": "看得到关系，但说的理由不成立",
}
BLUE, ORANGE, TEAL, PALE, SOFT = "#257de0", "#f47230", "#00b894", "#d5dbe4", "#566173"


# ---------------------------------------------------------------- reading the saved series (--refresh only)


def refresh() -> None:
    """numbers.json from the saved daily series and the ledger in the main checkout (IBKR_SHARED_ROOT)."""
    import pandas as pd

    from alpha_research.signals import evaluate as ev

    shared = Path(os.environ.get("IBKR_SHARED_ROOT", str(ROOT)))
    runs, lake = shared / "data/signal_runs", shared / "data_lake/clean"

    def clip(s):
        s.index = pd.to_datetime(s.index)
        return s.sort_index().loc[FROM:END].dropna()

    def column(path, col):
        return clip(pd.read_parquet(path)[col].astype(float))

    rate = pd.read_parquet(
        lake / "fred/macro/global/native/series_id=DTB3/part-000.parquet"
    )
    rate = clip(pd.Series(rate["value"].astype(float).values, index=rate["date"]))

    def cash_off(s):
        r = rate.reindex(rate.index.union(s.index)).ffill().reindex(s.index)
        return s - r / 100 / 252

    def etf(sym):
        x = pd.read_parquet(
            lake / f"yfinance/bars/etf_us/1d/symbol={sym}/part-000.parquet",
            columns=["session_date", "ret_total"],
        )
        x = pd.Series(x["ret_total"].astype(float).values, index=x["session_date"])
        return cash_off(clip(x))

    def stage(sig, rel):
        found = glob.glob(str(runs / sig / "*" / "stages" / rel))
        assert len(found) == 1, (sig, rel, found)
        return Path(found[0])

    def rest_of_cash(sig, book):
        """A screen took 70% of the bill rate off a book that holds money. The rest is taken off here, with what the book
        held rebuilt from the run's own scores; used only if that gives the saved gross series back to 1e-9.
        """
        saved_at = stage(sig, f"05_portfolio/portfolio_{book}.parquet")
        st, saved = saved_at.parents[1], pd.read_parquet(saved_at)
        told = json.loads((st.parent / "signal_eval.json").read_text())
        roo = pd.read_parquet(st / "04_eval/open_to_open.parquet")
        rf = pd.read_parquet(st / "04_eval/risk_free_daily.parquet").iloc[:, 0]
        sc = pd.read_parquet(st / "03_scores/scores.parquet")
        sc = sc.reindex(index=roo.index, columns=roo.columns)
        if book == "signal":
            w = ev.positions(sc, told["scope"], told["kind"])
        else:
            w = ev.long_only_book(sc, told["scope"], len(roo.columns))[1]
        w = w.reindex(columns=roo.columns).fillna(0.0)
        slot = (told.get("no_trade_band") or {}).get("fraction_of_equal_slot")
        days = told["rebalance_days"]
        if slot:
            w = ev.banded_held(w, days, ev.band_width(roo, slot))
        else:
            w = ev.held(w, days)
        w = w.shift(2)
        gross = (w * roo.sub(rf, axis=0)).sum(axis=1, min_count=1).reindex(saved.index)
        assert float((gross - saved["gross"]).abs().max()) < 1e-9, (sig, book)
        money = w.where(roo.notna()).sum(axis=1).reindex(saved.index)
        return unpaid(money, rf)

    def unpaid(money, rf):
        """The part of the bill rate a screen did not take off the money a book holds."""
        out = money * rf.reindex(money.index) * (360 / 252 - 1)
        out.index = pd.to_datetime(out.index)
        return out

    def screen(sig, book=None, recorded=False):
        if book is None:
            found = [
                Path(p).stem[len("portfolio_") :]
                for p in glob.glob(str(runs / sig / "*/stages/05_portfolio/*.parquet"))
                if Path(p).name.startswith(("portfolio_long_flat", "portfolio_top_"))
            ]
            assert len(found) == 1, (sig, found)
            book = found[0]
        mended = CORRECTED.get(sig, {}).get(book)
        if mended and not recorded:
            f = pd.read_csv(HERE / mended, index_col="date", parse_dates=True)
            rf = pd.read_parquet(stage(sig, "04_eval/risk_free_daily.parquet"))
            less = unpaid(f["exposure"], rf.iloc[:, 0])
            net = clip(f["net"].copy())
            return net - less.reindex(net.index)
        raw = column(stage(sig, f"05_portfolio/portfolio_{book}.parquet"), "net")
        if book == "signal":
            told = json.loads(
                (stage(sig, "05_portfolio").parents[1] / "signal_eval.json").read_text()
            )
            if told["scope"] != "time_series":  # a long-short book: no money held
                return raw
        return raw - rest_of_cash(sig, book).reindex(raw.index)

    def gate(sig):
        return cash_off(
            column(stage(sig, "05_portfolio/returns_gated.parquet"), "value")
        )

    base = cash_off(
        column(shared / "data/backtest_runs/d8cba4eb/daily_returns.parquet", "returns")
    )
    spy, ief = etf("SPY"), etf("IEF")

    def monthly(f):
        return np.expm1(np.log1p(f).groupby(f.index.to_period("M")).sum())

    def fit(y, X, lags=6):
        """Least squares with intercept; Newey-West errors, Bartlett weights."""
        Z = np.column_stack([np.ones(len(y)), np.asarray(X, float)])
        y = np.asarray(y, float)
        A = np.linalg.inv(Z.T @ Z)
        b = A @ (Z.T @ y)
        g = Z * (y - Z @ b)[:, None]
        M = g.T @ g
        for k in range(1, lags + 1):
            G = g[k:].T @ g[:-k]
            M = M + (1 - k / (lags + 1)) * (G + G.T)
        V = A @ M @ A
        return float(1200 * b[0]), float(b[0] / math.sqrt(V[0, 0]))

    def ten(x, names):
        """Common days, by month, every series at 10% yearly volatility."""
        x = x.loc[x[x.abs() > 1e-9].index[0] :]
        f = pd.concat({"x": x, **names}, axis=1).dropna()
        m = monthly(f)
        sharpe = m.mean() / m.std() * math.sqrt(12)
        return f, m / (m.std() * math.sqrt(12)) * 0.10, sharpe

    def measure(x):
        f, z, sharpe = ten(x, {"base": base, "spy": spy, "ief": ief})
        three, h = ["base", "spy", "ief"], len(z) // 2
        cut = {
            "all": z,
            "half1": z.iloc[:h],
            "half2": z.iloc[h:],
            "no_best5": z.drop(z["x"].nlargest(5).index),
        }
        both = z[(z["spy"] < 0) & (z["ief"] < 0)]["x"]
        return dict(
            first=str(f.index[0].date())[:7],
            last=str(f.index[-1].date())[:7],
            sharpe=round(float(sharpe["x"]), 3),
            corr_spy=round(float(z["x"].corr(z["spy"])), 3),
            corr_ief=round(float(z["x"].corr(z["ief"])), 3),
            left={
                k: [round(v, 3) for v in fit(q["x"], q[three])] for k, q in cut.items()
            },
            both_fell=dict(
                n=len(both),
                pct=round(100 * float(both.mean()), 3),
                t_simple=round(
                    float(both.mean() / both.std() * math.sqrt(len(both))), 2
                ),
                share_up=round(float((both > 0).mean()), 3),
            ),
        )

    series = {c: screen(sig) for c, (sig, _) in SCREENS.items()}
    series |= {c: gate(sig) for c, (sig, _) in GATES.items()}
    ladder = pd.read_csv(ROOT / LADDER, index_col=0)["R5"]
    series["IDEA-096"] = clip(ladder.astype(float))  # saved above cash already
    names = {c: n for c, (_, n) in (SCREENS | GATES).items()}
    names["IDEA-096"] = "底仓拆成模块"
    measured = {c: measure(s) for c, s in series.items()}
    books = {
        c: dict(label=names[c], **m)
        for c, m in sorted(measured.items())
        if c not in NOT_DRAWN
    }
    hidden = [c for c, m in measured.items() if c != "IDEA-070"]
    high = [
        c
        for c in hidden
        if max(measured[c]["corr_spy"], measured[c]["corr_ief"]) >= 0.6
    ]

    f, z, sharpe = ten(base, {"spy": spy, "ief": ief})
    h = len(z) // 2
    both = z[(z["spy"] < 0) & (z["ief"] < 0)]
    old = dict(
        first=str(f.index[0].date())[:7],
        last=str(f.index[-1].date())[:7],
        sharpe={k: round(float(v), 3) for k, v in sharpe.items()},
        corr_spy=round(float(z["x"].corr(z["spy"])), 3),
        corr_ief=round(float(z["x"].corr(z["ief"])), 3),
        left={
            k: [round(v, 3) for v in fit(q["x"], q[["spy", "ief"]])]
            for k, q in (("all", z), ("half1", z.iloc[:h]), ("half2", z.iloc[h:]))
        },
        both_fell=dict(
            n=len(both), **{k: round(100 * float(both[k].mean()), 3) for k in both}
        ),
    )

    long_short = {}
    for c in LONG_SHORT:
        m = measure(screen(SCREENS[c][0], "signal"))
        long_short[c] = {
            k: m[k] for k in ("first", "last", "sharpe", "corr_ief", "left")
        }
    # 051 as its run recorded it, so that the page can say what stood there before
    dollar_recorded = {
        book: {
            k: v
            for k, v in measure(screen(DOLLAR, book, recorded=True)).items()
            if k in ("first", "last", "sharpe", "left")
        }
        for book in CORRECTED[DOLLAR]
    }
    credit_recorded = {
        k: v
        for k, v in measure(screen(CREDIT, recorded=True)).items()
        if k in ("first", "last", "sharpe", "corr_spy", "left")
    }
    m = measure(gate("cond_sbcorr_gate_6040_bond_leg"))
    bond_gate = {k: m[k] for k in ("first", "last", "corr_spy", "left")}

    # the recorded tests: does each one ride on the S&P 500 or on Treasuries, and what form had it
    db = shared / "ibkr_analytics.db"
    con = sqlite3.connect(f"file:{str(db).replace(' ', '%20')}?mode=ro", uri=True)
    rows = con.execute(
        "select id, signal_id, family, verdict, idea_ids, created_at from signal_ledger "
        "where verdict in ('PASS', 'FAIL') order by id"
    ).fetchall()
    con.close()
    trend = ("tsmom_12_1_track_a", "ewmac_multi_track_a", "breakout_multi_track_a")
    others = {
        "cond_trend_gate_equity_rp": gate,
        "cond_rv_stress_gate_equity_rp": gate,
        "cond_sbcorr_gate_6040_bond_leg": gate,
        "stock_bond_hmm_regime_idea001": screen,
        "duration_carry_xs_idea049": screen,
        **{s: screen for s in trend},
    }
    by_signal = {sig: c for c, (sig, _) in (SCREENS | GATES).items()}
    tests = []
    for key, sig, family, verdict, card, day in rows:
        if sig in NO_NUMBER:
            rides = NO_NUMBER[sig]
        else:
            m = measured[by_signal[sig]] if sig in by_signal else None
            m = m or measure(others[sig](sig))
            rides = bool(max(m["corr_spy"], m["corr_ief"]) >= 0.6)
        if sig.startswith("cond_"):
            form = "switch"
        else:
            said = glob.glob(str(runs / sig / "*/signal_eval.json"))
            scope = json.loads(Path(said[0]).read_text())["scope"]
            form = "ranking" if scope == "cross_sectional" else "timing"
        tests.append(
            dict(
                id=key,
                card=card,
                day=day[:10],
                family=family,
                met=verdict == "PASS",
                form=form,
                rides=rides,
            )
        )
    out = dict(
        books=books,
        base=old,
        high=dict(n=len(high), of=len(hidden)),
        long_short=long_short,
        dollar_recorded=dollar_recorded,
        credit_recorded=credit_recorded,
        bond_gate=bond_gate,
        tests=tests,
    )
    (HERE / "numbers.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )


# ---------------------------------------------------------------- the page


def need(holds: bool, words: str) -> None:
    if not holds:
        raise SystemExit(f"a sentence on the page no longer holds: {words}")


def sg(x: float, k: int = 1) -> str:
    """A signed number with a true minus sign; zero carries no sign."""
    if round(x, k) == 0:
        return f"{0:.{k}f}"
    return f"{x:+.{k}f}".replace("-", "−")


def nm(x: float, k: int = 2) -> str:
    return f"{x:.{k}f}".replace("-", "−")


def two(how: str, means: str) -> str:
    return (
        f"<p class='note'><b>怎么看：</b>{how}</p>"
        f"<p class='note'><b>说明什么：</b>{means}</p>"
    )


def card(c: str) -> str:
    return L.card_link(c)


def months(a: dict) -> str:
    return f"{a['first']} 到 {a['last']}"


def draw(
    fig: go.Figure, title: str, height: int, legend_y: float = 1.0, **layout
) -> str:
    fig.update_layout(
        template="plotly_white",
        height=height,
        font=dict(family="PingFang SC, sans-serif", size=13, color=INK),
        margin=dict(l=8, r=12, t=40 if legend_y == 1.0 else 66, b=8),
        legend=dict(orientation="h", x=0, y=legend_y, yanchor="bottom"),
        hoverlabel=dict(font=dict(family="PingFang SC, sans-serif")),
        **layout,
    )
    fig.update_xaxes(automargin=True, title_font_size=13, fixedrange=True)
    fig.update_yaxes(automargin=True, title_font_size=13, fixedrange=True)
    config = dict(
        displayModeBar=False, responsive=True, displaylogo=False, plotlyServerURL=""
    )
    return f"<p class='cap'>{title}</p>" + fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        config=config,
        div_id=f"fig{title.split()[1]}",
    )


def counts(tests: list, key) -> dict:
    """group -> (tests, met)."""
    out: dict = {}
    for t in tests:
        n, m = out.get(key(t), (0, 0))
        out[key(t)] = (n + 1, m + t["met"])
    return out


def chart_tests(tests: list, cards: dict) -> str:
    top = counts(tests, lambda t: cards[t["card"]]["source"])
    low = counts(tests, lambda t: t["family"])
    need(set(low) == set(FAMILIES), "the families of the ledger")
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        row_heights=[len(SOURCES), len(FAMILIES)],
        vertical_spacing=0.09,
        subplot_titles=("看到结果以后分的类", "测试之前写好的家族"),
    )
    for row, got, names in ((1, top, SOURCES), (2, low, FAMILIES)):
        keys = sorted(
            names, key=lambda k: (-got.get(k, (0, 0))[1], -got.get(k, (0, 0))[0])
        )
        y = [names[k] for k in keys]
        n = [got.get(k, (0, 0))[0] for k in keys]
        m = [got.get(k, (0, 0))[1] for k in keys]
        for label, x, colour in (
            ("达标", m, TEAL),
            ("不达标", [a - b for a, b in zip(n, m)], PALE),
        ):
            fig.add_trace(
                go.Bar(
                    x=x,
                    y=y,
                    orientation="h",
                    name=label,
                    marker_color=colour,
                    showlegend=row == 1,
                    legendgroup=label,
                    hovertemplate="%{y}：" + label + " %{x} 次<extra></extra>",
                ),
                row=row,
                col=1,
            )
        for name, a, b in zip(y, n, m):
            fig.add_annotation(
                x=a,
                y=name,
                text=f" {b}/{a}" if a else " 没测过",
                showarrow=False,
                xanchor="left",
                font=dict(size=12, color=INK if b else SOFT),
                row=row,
                col=1,
            )
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(range=[0, 9], dtick=1)
    fig.update_xaxes(title_text="正式测试次数", row=2, col=1)
    return draw(
        fig,
        "图 1　31 次正式测试，两种分法（2026-10-24 到 12-22 记下的）",
        660,
        legend_y=1.045,  # above the panel title, which a phone centres under the legend
        barmode="stack",
    )


#: where a card's number stands beside its dot in figure 2, so that no two of them meet on a phone
BESIDE = {
    "IDEA-008": "top center",
    "IDEA-016": "middle left",
    "IDEA-017": "middle right",
    "IDEA-036": "bottom right",
    "IDEA-037": "top center",
    "IDEA-040": "top right",
    "IDEA-049": "middle left",
    "IDEA-051": "bottom center",
    "IDEA-056": "bottom center",
    "IDEA-062": "top left",
    "IDEA-070": "middle left",
    "IDEA-086": "bottom center",
    "IDEA-096": "bottom center",
}


def chart_corr(numbers: dict, names: dict) -> str:
    fig = go.Figure()
    base = numbers["base"]
    points = {"IDEA-037": ("M-010 旧底仓", base)}
    points |= {c: (b["label"], b) for c, b in numbers["books"].items()}
    for inside, label, colour, size in (
        (False, "没进", BLUE, 11),
        (True, "进了", ORANGE, 15),
    ):
        keys = [c for c in points if (c in ("IDEA-037", "IDEA-070")) == inside]
        fig.add_trace(
            go.Scatter(
                x=[points[c][1]["corr_spy"] for c in keys],
                y=[points[c][1]["corr_ief"] for c in keys],
                mode="markers+text",
                text=[
                    "\u2002055" if c == "IDEA-055" else c[5:] for c in keys
                ],  # 055 clears the dot of 008
                textposition=[BESIDE.get(c, "middle right") for c in keys],
                textfont=dict(size=12, color=INK if inside else SOFT),
                name=label,
                marker=dict(color=colour, size=size, line=dict(color="#fff", width=1)),
                customdata=[
                    [f"{c} {points[c][0]}", names[c], months(points[c][1])]
                    for c in keys
                ],
                hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]}<br>和标普 %{x:.2f}，和国债 %{y:.2f}"
                "<br>%{customdata[2]}<extra></extra>",
            )
        )
    for axis in ("x", "y"):
        fig.add_shape(
            type="line",
            line=dict(color=SOFT, width=1, dash="dash"),
            **(
                dict(x0=0.6, x1=0.6, y0=-0.3, y1=1.05)
                if axis == "x"
                else dict(x0=-0.45, x1=1.12, y0=0.6, y1=0.6)
            ),
        )
    fig.update_xaxes(range=[-0.45, 1.12], title_text="和标普 500 的相关")
    fig.update_yaxes(range=[-0.3, 1.05], title_text="和 7 到 10 年美债的相关")
    return draw(fig, "图 2　每本账跟股票、跟国债走多少（按月）", 520)


def chart_left(numbers: dict, names: dict) -> str:
    rows = [
        (c, f"{c[5:]} {b['label']}", b["left"]["all"], months(b), "")
        for c, b in numbers["books"].items()
    ]
    base = numbers["base"]
    rows.append(
        (
            "IDEA-037",
            "037 旧底仓",
            base["left"]["all"],
            months(base),
            "<br>它自己就是底仓，所以只扣股票和国债",
        )
    )
    rows.sort(key=lambda r: r[2][0])
    fig = go.Figure()
    for inside, label, colour in ((False, "没进", BLUE), (True, "进了", ORANGE)):
        part = [r for r in rows if (r[0] in ("IDEA-037", "IDEA-070")) == inside]
        band = [1.96 * abs(r[2][0] / r[2][1]) for r in part]
        fig.add_trace(
            go.Scatter(
                x=[r[2][0] for r in part],
                y=[r[1] for r in part],
                mode="markers",
                name=label,
                marker=dict(color=colour, size=10),
                error_x=dict(array=band, color=colour, thickness=1.6, width=4),
                customdata=[
                    [
                        names[r[0]],
                        r[3],
                        nm(r[2][1], 1),
                        sg(r[2][0] - b),
                        sg(r[2][0] + b),
                        r[4],
                    ]
                    for r, b in zip(part, band)
                ],
                hovertemplate="<b>%{y}</b><br>%{customdata[0]}<br>每年 %{x:+.1f} 个点（t %{customdata[2]}）"
                "<br>区间 %{customdata[3]} 到 %{customdata[4]}<br>%{customdata[1]}%{customdata[5]}<extra></extra>",
            )
        )
    fig.add_vline(x=0, line=dict(color=INK, width=1))
    fig.update_yaxes(
        categoryorder="array", categoryarray=[r[1] for r in rows], tickfont_size=12
    )
    fig.update_xaxes(title_text="每年多出几个点（按 10% 波动）", zeroline=False)
    return draw(fig, "图 3　扣掉底仓、标普和国债以后还剩多少", 640)


def table(head: list, rows: list, widths: list, fold: str = "stack") -> str:
    ths = "".join(f'<th style="width:{w}">{h}</th>' for h, w in zip(head, widths))
    said = ["class=who"]  # on a phone a stacked cell says its column's name above it
    said += [f'data-h="{h.replace("<br>", "、")}"' for h in head[1:]]
    body = "".join(
        "<tr>" + "".join(f"<td {a}>{c}</td>" for a, c in zip(said, r)) + "</tr>"
        for r in rows
    )
    return f'<div class="wide"><table class="{fold}"><thead><tr>{ths}</tr></thead><tbody>{body}</tbody></table></div>'


def answer(numbers: dict, cards: dict) -> str:
    tests = numbers["tests"]
    met = [t for t in tests if t["met"]]
    two_groups = [
        t
        for t in tests
        if cards[t["card"]]["source"] in ("trend_momentum", "carry_paid_to_hold")
    ]
    need(len(tests) == 31 and len(met) == 4, "31 tests, 4 met")
    need(
        len(two_groups) == 9 and all(t in two_groups for t in met),
        "all four in trend and carry, 9 tests",
    )
    need(len({t["family"] for t in met}) == 4, "the four met sit in four families")
    need(
        counts(tests, lambda t: t["family"])["ts_momentum"] == (3, 0),
        "plain trend 0 of 3",
    )
    top = sorted(
        (c for c in numbers["books"] if c != "IDEA-070"),
        key=lambda c: -numbers["books"][c]["left"]["all"][0],
    )[:4]
    need(set(top) == {"IDEA-006", "IDEA-049", "IDEA-086", "IDEA-051"}, "the top four")
    best = max(numbers["books"][c]["left"]["all"][1] for c in top)
    need(best < 1.96, "no t reaches 2 among the four")
    high = numbers["high"]
    need(high["n"] > high["of"] / 2, "most of the books not in ride on stocks or bonds")
    return (
        "<p class='one'>哪一类更容易进，现在证明不了，只有一条线索：4 次达标都在“趋势”和“拿着就有息”两类里。"
        f"没进的，{high['of']} 本账里 {high['n']} 本明显跟着股票或国债走。</p>"
        '<ol class="answer">'
        "<li><b>哪一类更容易进：有线索，没有证明。</b>31 次正式测试，4 次达标（2026-10-24 到 12-22）。"
        "按我们看到结果以后分的类，“趋势”和“拿着就有息”9 次里 4 次，其他几类 22 次里一次也没有。"
        "按测试之前就写好的家族分，4 次散在 4 个家族里，看不出哪一类更容易。</li>"
        "<li><b>进来的两个都用到了趋势，也都有明显的弱点。</b>037（旧底仓）是五类资产分散着拿，跌势里少拿一点；"
        "股票和国债一起跌时它也跌。070 是追涨排名，拿在手里大部分是股票的涨跌。</li>"
        f"<li><b>没进的，多数跟着股票或国债走。</b>能真拿着的 {high['of']} 本账里，{high['n']} 本和标普或国债的相关至少 0.6。"
        "扣掉底仓、股票和国债以后，剩得最多的是 "
        f"{card('IDEA-006')}、{card('IDEA-049')}、{card('IDEA-086')}、{card('IDEA-051')}，t 最高 {best:.1f}，"
        "不能确定不是运气（2005-09 到 2025-03）。</li>"
        "<li><b>可以先聊两个还开着的方向。</b>一是跟急着换仓的商品基金做对手。它和 061 是近亲，061 你说过先不做，"
        "所以动手前会先问你。（12 月 27 日补记：你说 061 可以看一眼；不看收益的那一眼做到一半先停着。）二是短期利率正在追上来的货币。理由和反对的理由都在第七节。</li></ol>"
        "<p class='note'><b>几个词：</b>t 是“这点收益有多不像运气”的打分，大于 2 才算大致站得住。"
        "相关在 −1 和 1 之间，1 是完全一起涨跌。夏普是每担一份波动，比现金多赚多少。"
        "“达标”说的是一次测试过了它事先写好的线。“账”是一张卡照规则拿基金、存下来的每日收益。"
        "“拿着就有息”是靠利差、票息这类拿着就能收的钱。</p>"
    )


def the_two(numbers: dict) -> str:
    b, k = numbers["base"], numbers["books"]["IDEA-070"]
    both = b["both_fell"]
    need(abs(b["sharpe"]["x"] - 0.59) < 0.006, "base book Sharpe 0.59")
    return (
        f'<div class="item"><p class="t">{card("IDEA-037")} 旧底仓　在策略池里，是候选</p>'
        f"<p>五类资产分散着拿，跌势里少拿一点。{months(b)}，夏普 {nm(b['sharpe']['x'])}，同期标普 "
        f"{nm(b['sharpe']['spy'])}。扣掉标普和国债以后，每年还剩 {nm(b['left']['all'][0], 1)} 个点（按 10% 波动），"
        f"t {nm(b['left']['all'][1], 1)}，不能确定不是运气。哪部分来自分散、哪部分来自减仓，没有分开量过。</p>"
        f"<p><b>弱点：</b>股票和国债一起跌时它也跟着跌。这样的 {both['n']} 个月里平均每月 {sg(both['x'])}%，"
        f"同样波动的标普 {sg(both['spy'])}%，国债 {sg(both['ief'])}%（{months(b)}）。</p>"
        "<p><b>正式评审还差三条：</b>扣掉试验次数后的可信度 0.71，要 0.95；历史 4,921 天，要 10,732 天；"
        "2013-06 以后分六段看，平均夏普 0.25，是全程 0.52 的 0.48 倍，要 0.50 倍（2005-09 到 2025-03，按天算，所以和上面按月算的 0.59 不同）。</p>"
        "<p class='note'>达标的不是整本底仓，是“跌势里减股票”这个开关，而且测在另一个股票组合上。"
        "换成跟着 60/40 股债组合涨跌一样多的再比，好处没有了（每月 −0.04%，t −0.2，2004-05 到 2025-04）。</p></div>"
        f'<div class="item"><p class="t">{card("IDEA-070")} 上个月追涨赚了钱才继续追　12 月 23 日定的，可以进策略池</p>'
        "<p>买过去一年涨得多的基金，上个月这样做亏了钱就先停。排名达标：和下个月涨跌的相关 0.047，t 2.68（2001-02 到 2025-09）。但普通追涨已经有 0.040，"
        "“赚钱以后才追”多出来的是 −0.005，t −0.81，这条新规则的好处没有证明。</p>"
        f"<p><b>弱点：</b>只做多拿在手里大部分是股票的涨跌：和标普相关 {nm(k['corr_spy'])}。扣掉底仓、标普和国债以后"
        f"每年 {sg(k['left']['all'][0])} 个点，t {nm(k['left']['all'][1], 1)}；按整股算更差，−3.9 个点，t −2.5（{months(k)}）。</p></div>"
        f"<p>{card('IDEA-049')} 和 {card('IDEA-067')} 当时也达标，再看一眼没站住，所以没进。"
        "049 的信号和后面涨跌的相关是 0.223，可是一直拿着国债就有 0.180，只多 0.043（t 0.74，2003-01 到 2025-04）；"
        "拿在手里的夏普 0.361，直接拿 IEF 是 0.365。"
        "067 扣掉股票风险以后没有剩下东西，各国利率的次序几乎不变，大部分时间等于拿着同几种货币。</p>"
    )


def inside_what(numbers: dict, names: dict) -> str:
    drawn = {c: b for c, b in numbers["books"].items() if c != "IDEA-070"}
    high = [c for c, b in drawn.items() if max(b["corr_spy"], b["corr_ief"]) >= 0.6]
    all_high = numbers["high"]
    need(len(high) > len(drawn) / 2, "most books left out ride on stocks or bonds")
    return chart_corr(numbers, names) + two(
        "一个点是一本只做多、真能拿着的账。越靠右越像标普，越靠上越像 7 到 10 年美债，虚线是 0.6。"
        "点旁边是卡号，鼠标放上去（手机上点一下）有名字和时段。多数时段是 2005-09 到 2025-03。",
        f"画出的 {len(drawn)} 本没进的里，{len(high)} 本至少跟股票或国债中的一样到了 0.6。"
        f"连同没画的 3 本，是 {all_high['of']} 本里 {all_high['n']} 本。进了的 070 也在右边。"
        "没画的：047、052 用了 VIX，074 有阅读限制，三本只计数。050、053、067 用交易所数据，不在任何一张图里。",
    )


def what_is_left(numbers: dict, names: dict) -> str:
    drawn = dict(numbers["books"])
    above = [c for c, b in drawn.items() if b["left"]["all"][1] >= 1.96]
    below = [c for c, b in drawn.items() if b["left"]["all"][1] <= -1.96]
    need("IDEA-070" in below, "070 is surely below zero")
    need(
        not above and numbers["base"]["left"]["all"][1] < 1.96,
        "no drawn book is surely above zero",
    )
    ls, gate = numbers["long_short"], numbers["bond_gate"]
    six = drawn["IDEA-006"]["both_fell"]
    need(gate["left"]["all"][1] > 1.96, "the bond gate is above 2")
    was = numbers["dollar_recorded"]
    now_ls, was_ls = ls["IDEA-051"]["left"]["all"], was["signal"]["left"]["all"]
    need(now_ls[1] < 2 < was_ls[1], "051 long-short fell below 2 with the right dates")
    need(
        nm(was["long_flat"]["sharpe"]) == "0.58"
        and drawn["IDEA-051"]["sharpe"] < was["long_flat"]["sharpe"],
        "051 recorded at 0.58 and lower once corrected",
    )
    need(ls["IDEA-049"]["left"]["all"][1] > 1.96, "049 long-short is above 2")
    need(ls["IDEA-006"]["sharpe"] < 0 and ls["IDEA-017"]["sharpe"] < 0, "both below 0")
    need(six["share_up"] < 0.5, "006 up in under half of those months")
    credit, credit_was = drawn["IDEA-017"], numbers["credit_recorded"]
    need(
        credit["left"]["all"][1] < 1 < credit_was["left"]["all"][1],
        "017 keeps little once tied funds share the place",
    )
    said = {
        "IDEA-006": f"t 1.39（2002-09 到 2025-03）。又买又卖的版本夏普 {nm(ls['IDEA-006']['sharpe'])}，扣完三样每年 "
        f"{sg(ls['IDEA-006']['left']['all'][0])} 个点。剩下的钱不像是预测来的。",
        "IDEA-049": "信号和后面涨跌的相关 0.223，一直拿着国债就有 0.180，只多 0.043（t 0.74，2003-01 到 2025-04）。",
        "IDEA-086": "和跟着标普涨跌一样多的股债组合比，最差月份每月反而差 0.68%（t −2.34）。"
        "和平均拿同样多股票、但从不减仓的组合比，每月好 0.68%（t 2.04），这一条事先没写进测试（2003-05 到 2025-09）。",
        "IDEA-051": "信号和后面涨跌的相关是负的（−0.038，t −0.64，2006-04 到 2025-03），跟碰运气分不开。美元指数每周才公布，测试当成第二天就知道。",
        "IDEA-017": "信号没分出股票和公司债谁会赢：偏向股票和偏向公司债的日子里，之后股票跑赢的机会都是 67%"
        "（相关 −0.104，t −1.60，2003-09 到 2025-03）。又买又卖的版本夏普 "
        f"{nm(ls['IDEA-017']['sharpe'])}（{months(ls['IDEA-017'])}）。",
    }
    order = sorted(said, key=lambda c: -drawn[c]["left"]["all"][0])
    need(
        list(said) == order
        and order
        == sorted(
            (c for c in drawn if c != "IDEA-070"),
            key=lambda c: -drawn[c]["left"]["all"][0],
        )[:5],
        "the table holds the five that keep the most, largest first",
    )
    rows = []
    for c, words in said.items():
        b = drawn[c]
        cell = {k: f"{sg(v[0])}（{nm(v[1], 1)}）" for k, v in b["left"].items()}
        rows.append(
            [
                f"{card(c)} {b['label']}<span class='ex'>{months(b)}，夏普 {nm(b['sharpe'])}</span>",
                cell["all"],
                f"{cell['half1']}<br>{cell['half2']}",
                cell["no_best5"],
                words,
            ]
        )
    return (
        chart_left(numbers, names)
        + two(
            "点是每年多出来的收益，横线是大约 95% 的区间。横线整段在 0 右边，才算大致不是运气。"
            "按 10% 波动算，多数时段 2005-09 到 2025-03。一张卡只画一本账；037 自己就是底仓，只扣标普和国债。",
            f"没有一本整段在 0 右边。有 {len(below)} 本整段在 0 左边（含进了的 070），扣掉三样以后是负的。" "靠右的几本只能当线索。",
        )
        + f"<p class='note'><b>改过两本账。第一本：</b>{card('IDEA-051')} 原来的检验把美元指数看早了几天，这里用的是改正后的；"
        f"原来记的是夏普 {nm(was['long_flat']['sharpe'])}。改正后是 {nm(drawn['IDEA-051']['sharpe'])}，"
        f"扣掉三样每年 {sg(drawn['IDEA-051']['left']['all'][0])} 个点，t {nm(drawn['IDEA-051']['left']['all'][1], 1)}"
        f"（{months(drawn['IDEA-051'])}）。当时没达标的结论不变。</p>"
        + f"<p class='note'><b>第二本，2026-12-27 改的：</b>{card('IDEA-017')} 只买分数最高的一只，可是两只公司债基金的分数永远一样，"
        "并列时旧账两只都没买，258 次调仓里有 155 次空着。现在并列的各买一半。"
        f"夏普从 {nm(credit_was['sharpe'])} 变成 {nm(credit['sharpe'])}，和标普的相关从 {nm(credit_was['corr_spy'])} 变成 "
        f"{nm(credit['corr_spy'])}，扣掉三样从每年 {sg(credit_was['left']['all'][0])} 个点（t {nm(credit_was['left']['all'][1], 1)}）"
        f"变成 {sg(credit['left']['all'][0])} 个点（t {nm(credit['left']['all'][1], 1)}，{months(credit)}）。"
        "原来它排第一，现在是表里最后一本。当时没达标的结论不变。</p>"
        + "<p class='t'>剩得最多的几本，和它们自己的测试说了什么</p>"
        + table(
            ["账本", "每年剩几个点（t）", "前一半<br>后一半", "去掉最好 5 个月", "它自己的测试"],
            rows,
            ["20%", "11%", "11%", "11%", "47%"],
        )
        + "<p class='note'>前一半、后一半是把每本账自己的月份对半分，分界大约在 2015 年。"
        f"这张表偏好看：是从画出的 {len(drawn) - 1} 本没进的里，事后挑出最高的五本。五本没有一本的 t 到 2。"
        "006 一个月只拿几天，10% 波动是放大以后的样子。它在股债同跌的 "
        f"{six['n']} 个月里平均 {sg(six['pct'])}%，t {nm(six['t_simple'], 1)}，不到一半的月份是正的"
        f"（{months(drawn['IDEA-006'])}），能不能补底仓的缺，没有证明。</p>"
        "<p class='note'><b>没画的里还有两本 t 过了 2，也不能当好消息：</b>001 的国债开关（t "
        f"{nm(gate['left']['all'][1], 1)}）和标普的相关是 {nm(gate['corr_spy'])}，一年只多 "
        f"{nm(gate['left']['all'][0], 1)} 个点（{months(gate)}）。"
        f"049 又买又卖的版本每年 {sg(ls['IDEA-049']['left']['all'][0])} 个点（t {nm(ls['IDEA-049']['left']['all'][1], 1)}，"
        f"{months(ls['IDEA-049'])}），它不能直接拿着，又是从很多版本里挑出来的。</p>"
        f"<p class='note'>051 又买又卖的版本改正以后是每年 {sg(now_ls[0])} 个点，t {nm(now_ls[1], 2)}，不到 2"
        f"（{months(ls['IDEA-051'])}）。原来记的账上是 {sg(was_ls[0])}，t {nm(was_ls[1], 1)}。</p>"
    )


def pattern(numbers: dict, cards: dict) -> str:
    tests = numbers["tests"]
    how = counts(tests, lambda t: cards[t["card"]]["how"])
    form = counts(tests, lambda t: t["form"])
    rides = counts(tests, lambda t: t["rides"])
    events = counts(tests, lambda t: cards[t["card"]]["events"])
    need(rides[True] == (23, 3) and rides[False] == (6, 1), "23/3 ridden, 6/1 not")
    need(rides[None] == (2, 0), "two without numbers")
    many = [c for c in cards.values() if c["events"] == "many_dates"]
    need(len(many) == 9 and events["many_dates"][0] == 2, "nine many-dates, two tested")

    def cell(t):
        return f"{t[1]} / {t[0]}"

    blocks = [
        (
            "怎么拿",
            [
                ("有时拿有时不拿", how["switches_on_and_off"]),
                ("一直拿着", how["always_held"]),
                ("只拿几天", how["single_days"]),
            ],
            "看不出区别。次数太少，也不能说一定没有区别。",
        ),
        (
            "测试的形式",
            [
                ("几个品种排名", form["ranking"]),
                ("单个品种择时", form["timing"]),
                ("给组合加开关", form["switch"]),
            ],
            "三种形式都有达标的。",
        ),
        (
            "跟着股票或国债走（相关至少 0.6）",
            [
                ("跟着走", rides[True]),
                ("没有跟着走", rides[False]),
                ("不写数字", rides[None]),
            ],
            "看不出差别，都是六到八次里一次（账的时段 2005-09 到 2025-03）。",
        ),
        (
            "下注机会",
            [
                ("很少，或共用一个开关", events["few_or_shared"]),
                ("一百次以上、互相分开", events["many_dates"]),
                ("没量过", events["not_measured"]),
            ],
            "机会多有没有用，还不知道：机会多的 9 张卡里只有 2 张做过正式测试。",
        ),
    ]
    rows = []
    for title, parts, words in blocks:
        rows.append(
            [
                title,
                "<br>".join(f"{name}：<b>{cell(t)}</b>" for name, t in parts),
                words,
            ]
        )
    by_source = Counter(c["source"] for c in cards.values())
    tested = Counter(
        cards[c]["source"] for c in {t["card"] for t in tests}
    )  # cards with a test
    need(
        by_source["trend_momentum"] == 8 and tested["trend_momentum"] == 2,
        "8 trend cards, 2 tested",
    )
    need(
        tested["volatility_premium"] == 0 and tested["structure_of_the_book"] == 0,
        "no test there",
    )
    share = math.comb(9, 4) / math.comb(31, 4)
    need(abs(share - 0.004) < 0.0005, "0.4%")
    return (
        "<p>下表每格是“达标次数 / 正式测试次数”。</p>"
        + table(["看哪一样", "达标 / 测试", "说明什么"], rows, ["24%", "32%", "44%"])
        + "<p class='t'>为什么还不能说哪一类更容易</p><ul>"
        "<li>分类是看到结果以后才做的。如果 4 次达标是随便落的，全落在这 9 次里的机会是 0.4%。"
        "但换成“全落在任意两类里”，就是大约 12%。该看后一个数。</li>"
        "<li>这一页细读了 113 张卡里的 63 张，趋势动量有 8 张，进来 2 张。没进的 6 张里，至少 4 张是看不出预测力（071、072、101、114）。"
        "另有四张看过数据的趋势类卡不在 63 张里（064、066、103、104），也没有一张进来。</li>"
        "<li>考法换过。早期 27 次达标 2 次，后来 4 次达标 2 次（2026-10-24 到 12-22）。后来的测试是先探索、"
        "改好规则再考的，070 的测试里有一段是它已经看过的年份。反例是 074：探索很强，正式测试照样没达标。</li>"
        "<li>趋势和利息是书上写过的东西。我们在差不多同一段历史上又看到一次，不算新证据。占多少没有量过。</li>"
        f"<li>没测过的不算输。卖波动 {by_source['volatility_premium']} 张、组合搭法 "
        f"{by_source['structure_of_the_book']} 张，一次正式测试也没有。</li>"
        "<li>“进来”最后是人定的，不是测试自动给的结果，而且只有两个。</li></ul>"
    )


#: (title, who pays, why it is worth a thought, against it, data not yet read, what stops it, tried, published)
DIRECTIONS = [
    (
        "跟急着换仓的商品基金做对手（新卡草稿）",
        "论文里是跟趋势的基金：它们急着换仓，让一点价给接手的人。我们自己的数据里还没量过让了多少。",
        "论文里付钱的人说得清。每周一次、很多品种，下注机会多；机会多有没有用，还不知道。",
        "它属于“被迫交易”，那一类 6 次测试一次没达标（到 2026-12-22）。",
        "每周持仓报告 2006-06 起，商品期货 2010-06 起。每周变化和后面涨跌的关系没读过；"
        "但 2022 年以后的价格别的研究描述过，到 2025-09，只能当检查，不算完全没看过。",
        "报告公布时价格已经回来了；上周的涨跌就能解释；剩下的不够两趟成本。开做前要补上每份报告真正的公布日。",
        "061、073 看的是生产商的长期持仓。061 在 12 月 22 日定了不做，开做前要先问这个决定管不管这一张。"
        "只做多可以用商品基金做出一半，完整版先做研究账。",
        "Kang、Rouwenhorst、Tang（Journal of Finance，2020）。后人重做的版本只看了摘要。扣成本后的数没查到。",
    ),
    (
        "短期利率正在追上来的货币（新卡草稿，只能先探索）",
        "顶着汇率走势的央行，和按日历做对冲的公司、养老金。这是说法，没量过。",
        "看的是利率差的变化，不是高低，所以和 067 不同。和底仓像不像，没量过。",
        "2010 到 2025 年的这批货币收益已经被别的研究看完，没有干净的一段留作最后检查。更早的汇率留着，不能动。",
        "期货 2010-06 起，“追上来”这个问题没问过。现在的数据里没有货币基金，只能做研究账。",
        "第一步不看涨跌，只看次序会不会变。次序不变，或者结果就是货币趋势、就是 067，马上停。",
        "067、102 关了，050、051 没达标。",
        "没找到直接的。最近的一篇（Menkhoff 等，2012）按过去涨跌排名，成本能解释一部分。",
    ),
    (
        f"信用债便宜时分几步买（{card('IDEA-111')}）",
        "市场紧张时必须卖信用债的人。还没量过。",
        "步子事先写死，只做多：高收益债、投资级债基金和短债之间换。",
        "017 不能当“信用债里有东西”的证据：它的信号分不出哪边会赢（t −1.60，2003-09 到 2025-03），"
        "扣掉三样每年只剩 {credit}（2005-09 到 2025-03）。"
        "好处主要来自 2009 和 2020 两次反弹。",
        "两次探索看到 2021-12，之后的正式结果没读过（2022 年以后的利差描述里看过）。1953-04 到 1969-12 的企业债减国债"
        "画过，没读过的只是它和后面收益的关系；月均数据里没有违约损失，只能当参考。",
        "去掉 2009 和 2020 两次反弹后，t 是 1.21 和 0.35（1993 到 2021），那就不够。",
        "017 没达标；100（夏普 0.15，2003-08 到 2021-12）、110 关了；111 收窄。",
        "Greenwood、Hanson（2013）：差公司发债多的时候，之后信用债收益低。样本外和成本没查到。",
    ),
    (
        f"商品：跟趋势加吃利息，代替一直拿着（{card('IDEA-105')}，已收窄）",
        "要锁价格的生产商。道理清楚。",
        "60/40 组合亏钱的月份，比一直拿商品每月多 1.09%（1994 到 2010；说法 2026-12-28 更正，原来写成“股债一起亏”）；去掉 2008 年就不那么确定。",
        "2011 到 2021 平均是零。放进简化底仓，夏普只从 1.16 到 1.17（到 2010-05），没看到它在坏月份特别有用。",
        "只剩 2022-01 到 2024-03 的 27 个月，而且这段数据还没有核对过，要先核对。",
        "先要问它和 058、061 是不是同一笔钱；061 你在 12 月 22 日说过先不做。",
        "053、058、061、073、102。只做多版本在商品基金和短债之间换。",
        "一篇 2010 年的论文说扣成本后很好，后来的研究说多数商品策略明显变弱。",
    ),
]
#: the two questions that were looked at on the day of the page: (how it ended, then the fields of DIRECTIONS)
SETTLED = [
    (
        "今天做了一次探索，先放着。最后九年（2013 到 2021）每边各拿一份本金，一年约亏 0.6%，还没扣成本。底仓不需要它。",
        f"各国国债互相比（{card('IDEA-098')}，暂停中）",
        "可能是必须拿本国国债的银行、保险和养老金。这是解释，数据里还没看到是谁在付钱。",
        "属于“拿着就有息”；买一国卖一国，不押股票，也不押利率一起涨跌。",
        "只做多做不了。要做到一年 10% 的波动，按 1987 到 2021 的波动要 4.7 倍资金，按 2013 到 2021 的要 9 倍。"
        "2013 到 2021 扣成本前就是负的。赚到的就是利差本身，曲线陡不陡猜不出利率往哪走（1987-02 到 2021-12）。",
        "看过一次：相关 0.067，t 2.82（1987-02 到 2021-12）。2022-01 到 2025-08 排名和后面收益的关系没读过，"
        "但这几年的斜率、排名和差距大小看过。",
        "研究主管定的：在六国真实的期货价格上扣掉成本以后不是正的，就关。现在缺澳洲、法国的期货，"
        "和 2010-05 以后美、英、加、德的；不为这一张卡单独买数据。",
        "049 只在美国做过；103、104 在外国国债上试过趋势，没帮上忙。",
        "Koijen 等《Carry》：十年期国债这一项扣成本后仍为正，数据到 2012-09。",
    ),
    (
        "当天做了一次，停了。2006-05 到 2021-12，美元跌了就换成五个富国的股票，扣掉成本每年多赚 1.41 个百分点（t 1.42）；"
        "完全不看美元、只看谁最近三个月涨得多，多赚 1.57 个（t 1.56）。美元没有比价格多说什么，"
        f"两个数也都和运气分不清。1996 年以前的数据没有打开。写在 {card('IDEA-116')}。",
        "美元慢慢走弱时才拿海外股票（从 051 来）",
        "说法是：借了美元的海外公司和银行，美元涨时被迫收缩。我们自己的测试没有支持它。",
        "改正以后，扣掉三样前后两半还是正的（t {half1} 和 {half2}，{span}），但都不能确定不是运气。",
        "051 的信号没有预测力（t −0.64，2006-04 到 2025-03）。剩下的可能只是海外股票刚好涨了。",
        "海外基金的收益已经描述过（1996 到 2025-09）。1996 到 2005 要用欧元、日元汇率，这段留着，用之前要先问研究主管。",
        "原来定的是：改用真实公布日以后，赢不过“一直拿同样多的海外股票”就停。这一条没有拦下它，但好出来的部分分不清是不是运气。所以又做了一次，事先写好：扣掉成本不赚，或者不比看价格的规则好，就停。",
        "051 没达标，054 没达标。",
        "国际清算银行工作论文 1000：美元弱时当地股票涨得多。说的是同时涨跌，不是能提前预测。",
    ),
]
FIELDS = ("谁付钱", "为什么值得想", "反对它的理由", "还没看过的数据", "什么情况下停", "试过类似的", "发表过什么")


def directions(numbers: dict) -> str:
    b = numbers["books"]["IDEA-051"]
    half = b["left"]["half1"], b["left"]["half2"]
    need(min(h[0] for h in half) > 0, "051 keeps something in both halves")
    need(max(h[1] for h in half) < 1.96, "no half of 051 is surely above zero")
    said = {"half1": nm(half[0][1], 1), "half2": nm(half[1][1], 1), "span": months(b)}
    kept = numbers["books"]["IDEA-017"]["left"]["all"]
    said["credit"] = f"{nm(kept[0], 1)} 个点，t {nm(kept[1], 1)}"

    def way(title, parts, ended=""):
        dl = "".join(
            f"<dt>{k}</dt><dd>{v.format(**said)}</dd>" for k, v in zip(FIELDS, parts)
        )
        ended = f"<p><b>结果：</b>{ended}</p>" if ended else ""
        return f'<div class="way"><p class="t">{title}</p>{ended}<dl>{dl}</dl></div>'

    out = [
        way(f"{i}　{title}", parts) for i, (title, *parts) in enumerate(DIRECTIONS, 1)
    ]
    seen = [way(title, parts, ended) for ended, title, *parts in SETTLED]
    return (
        "<p>次序按三样排：问题有没有问过，付钱的人有没有根据，能不能真的拿到。不是说谁会成功。"
        "都是新问题，不重跑考过的规则。“这个问题没问过”不等于“这段数据没看过”。"
        "下面说的“研究账”只在纸上算，现在没有对应的基金可买。</p>"
        f'<div class="ways">{"".join(out)}</div>'
        "<h3>今天已经看过的</h3>"
        f'<div class="ways">{"".join(seen)}</div>'
        "<p><b>还有一个旧问题可以接着问：</b>有论文说，月末调仓对股票的影响在 1961-06 到 1997-09 看不到，1997-09 到 2023-03 才有"
        "（Harvey、Mazzoleni、Melone，2025）。我们的 006 没看到（2002-09 到 2025-03，t 1.39）。"
        "是信号算法不同，还是一个月才换一次太慢？</p>"
        "<p><b>没放进来的：</b>只做美联储议息日（075），12 月 22 日定了不做；每次约 0.21%，成本 0.095%"
        "（2000 到 2021），是看了三次以后挑的。卖波动、给底仓再加警报、在同一批基金里再排名、调五类资产的权重，"
        "研究方向页已经停了。高盈利公司（115）刚关，基金 97% 跟着大盘走（2014-08 到 2021-12）。</p>"
    )


def folded(numbers: dict, cards: dict, names: dict) -> str:
    tests = numbers["tests"]
    done = Counter(t["card"] for t in tests)
    met = Counter(t["card"] for t in tests if t["met"])
    out_cards = {c: v for c, v in cards.items() if not v["in_pool"]}
    need(len(cards) == 63 and len(out_cards) == 61, "63 cards, 61 not in")
    by = Counter(v["reason"] for v in out_cards.values())
    blind = [c for c, v in out_cards.items() if v["reason"] == "no_prediction"]
    tested = sum(done[c] > 0 for c in blind)
    need(by["hidden_exposure"] == 9, "nine that are stocks or bonds")
    reasons = table(
        ["主要原因", "几张卡"],
        [[REASONS[k], str(n)] for k, n in by.most_common()],
        ["70%", "30%"],
        fold="small",
    )
    rows = []
    for c, v in sorted(cards.items()):
        tag = "" if v["readers"] == 2 else "<span class='ex'>只读过一遍</span>"
        rows.append(
            [
                f"{card(c)} {L.esc(names[c])}{tag}",
                "进了" if v["in_pool"] else "没进",
                SOURCES[v["source"]],
                REASONS[v["reason"]],
                f"{met[c]} / {done[c]}" if done[c] else "没测过",
                L.esc(v["lesson"]),
            ]
        )
    head = ["卡", "进没进", "收入来源", "主要原因", "达标 / 测试", "学到什么"]
    return (
        f"<details><summary>没进的 61 张，停在哪里</summary>"
        f"<p>读了 113 张卡里的 63 张。没进的 61 张里：{by['no_prediction']} 张没看到预测力，其中 {tested} 张做过正式测试，"
        f"另外 {len(blind) - tested} 张没走到正式测试；9 张主要是股票或国债，其中 2 张没有量过。其余 50 张卡不在这个数里："
        f"有的是方法卡，有的缺数据，有的收窄或暂停。这是数卡片，不是规律。</p>{reasons}</details>"
        f"<details><summary>全部 63 张卡：来源、原因、学到什么</summary>"
        f"{table(head, rows, ['24%', '6%', '10%', '13%', '7%', '40%'])}</details>"
        "<details><summary>这些数怎么算的</summary><ul>"
        "<li>只重读存下来的每日收益和测试账本，没有跑新的信号、规则、测试或探索，没有读 2025-09-30 以后的数据。</li>"
        "<li>重排过两张卡的账。051：打分、持仓和成本照它原来的规则，美元指数改到每周公布以后才用。"
        "用原来的日期先排一遍，和存下的账完全一样。这是改记账的错，不是新的检验。"
        "还有一处改不了：这个指数 2019 年才开始公布，更早的值是后来补算的，当时没有人看得到。"
        "017（12 月 27 日）：只改并列时怎么买，用原来的买法先排一遍，也和存下的账完全一样；又买又卖的那本没有这个错，没有动。</li>"
        "<li>图 2、图 3 按月算。底仓用整股、10 万美元的那次评审；其他账用纸面版本。两边都扣掉全部现金利息"
        "（3 个月国库券），各自调到每年 10% 波动。区间和 t 用 Newey-West（考虑相邻月份有牵连），回看 6 个月。</li>"
        "<li>图 3 每本账和底仓取共同的日子，多数是 2005-09 到 2025-03；第一个和最后一个月不是整月。</li>"
        "<li>63 张卡由两个研究助手（AI）各读一遍，有分歧的由第三个按卡片定。61 张两边都读了：进没进 100% 一致，收入来源 92%，"
        "怎么拿 85%，藏着什么 74%。所以“藏着什么”最不可靠，上面改用量出来的相关。</li>"
        "<li>图里的数由另外写的程序重算过一遍，对得上。</li></ul></details>"
        "<details><summary>没有核对的</summary><ul>"
        "<li>047 和 048 两张卡只读过一遍。</li>"
        "<li>卡片表里的数字照卡片抄，没有逐个从存下的文件重算。</li>"
        "<li>没进的账和 070 都用纸面版本比，没有按整股再画一遍。</li>"
        "<li>发表的论文多数只读了摘要或几张表，没有重做。</li>"
        "<li>050、053、067 用交易所数据，这一页只用文字，不写数字。</li>"
        "<li>12 月 22 日“061 不做”这个决定管多宽，没有问过。</li></ul></details>"
    )


CSS = """
html{overflow-y:scroll}
body{max-width:1240px}
p,li{max-width:62em}
.one{font-size:18px;font-weight:650}
.answer{padding-left:22px;font-size:17px} .answer li{margin:10px 0}
.cap{font-weight:650;margin:22px 0 4px}
.plotly-graph-div{width:100%;max-width:100%}
.ways{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:36px}
.way{border-top:2px solid #c9d2dc;padding:10px 0 14px}
.way dl{margin:4px 0 0;font-size:14.5px;line-height:1.65}
.way dt{font-weight:650;color:#566173;font-size:13px;margin-top:8px} .way dd{margin:0}
details{border-bottom:1px solid #d5dce3} summary{cursor:pointer;padding:12px 0;font-weight:650} summary:focus-visible{outline:3px solid #1553a8}
@media(max-width:800px){.ways{grid-template-columns:minmax(0,1fr)}}
@media(max-width:700px){.answer{font-size:16px} .who{font-weight:650}}
"""


def build() -> str:
    numbers = json.loads((HERE / "numbers.json").read_text(encoding="utf-8"))
    cards = json.loads((HERE / "cards.json").read_text(encoding="utf-8"))
    names = L.card_names()
    tests = numbers["tests"]
    need({t["card"] for t in tests} <= set(cards), "every tested card is in the table")
    held = {c for c, v in cards.items() if v["in_pool"]}
    need(held == {"IDEA-037", "IDEA-070"}, "two cards are in")
    words = yaml.safe_load((HERE / "study.yaml").read_text(encoding="utf-8"))
    need(words["data_cutoff"].isoformat() == END, "the cutoff of the study")
    body = (
        plotly_script() + f"<h1>{TITLE}</h1>"
        "<p class='note'>2026-12-24 做。只重读存下来的结果，其中 051 改正了一处日期，017 在 12 月 27 日改正了一处记账。没有跑新的检验，没有看 2025 年 9 月以后的数据。"
        "分类是看到结果以后做的，是线索，不是证明。</p>"
        f"<h2>一、先说结论</h2>{answer(numbers, cards)}"
        f"<h2>二、测试达标的在哪些类里</h2>{chart_tests(tests, cards)}"
        + two(
            "一条是一类，长度是正式测试次数，绿色是达标的，右边写“达标 / 测试”。上半是看到结果以后分的，" "下半是测试之前写在设定里的。",
            "上半的 4 次挤在两类里，下半的 4 次散在 4 类里。换一种分法就看不到规律，所以不能说哪类更容易进。",
        )
        + f"<h2>三、进了的两个靠什么赚钱</h2>{the_two(numbers)}"
        f"<h2>四、没进的其实赚的是什么</h2>{inside_what(numbers, names)}"
        f"<h2>五、扣掉底仓、股票、国债以后，还剩什么</h2>{what_is_left(numbers, names)}"
        f"<h2>六、换几种分法再看</h2>{pattern(numbers, cards)}"
        f"<h2>七、可以一起想的方向</h2>{directions(numbers)}"
        f"<h2>八、细账</h2>{folded(numbers, cards, names)}"
    )
    return L.document(TITLE, body, CSS)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--refresh",
        action="store_true",
        help="read the saved series and the ledger again",
    )
    if ap.parse_args().refresh:
        refresh()
    text = build()
    (HERE / NAME).write_text(text, encoding="utf-8")
    print(HERE / NAME, len(text) // 1024, "KB")


if __name__ == "__main__":
    main()
