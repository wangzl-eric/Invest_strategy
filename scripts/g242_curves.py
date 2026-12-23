"""G242: the training-only illustration book of IDEA-076 and IDEA-077, beside its same-exposure baseline (2026-12-22).

Researcher spare-1. The book is the one each plan's row ``power_at_prior`` (b) defines and the plan addendum of
2026-12-22 repeats: equal weight over the live equity ETFs at an 8% vol target, long while the card's window is
open, flat otherwise, filled at the next open (P7-1's alignment), G70 measured one-way cost, no no-trade band, no
leverage cap. The baseline holds the same ETFs at the same average exposure every session. Training years only
(to 2021-12-31). No variant. The P7-1 look itself is ``run_looks.py P7-1`` in each study folder (a counted look).

    PYTHONPATH=. DATA_LAKE_ROOT=<lake> python scripts/g242_curves.py compute IDEA-076 IDEA-077   # series + numbers
    PYTHONPATH=. python scripts/g242_curves.py page IDEA-076 IDEA-077                           # the card's page

``compute`` writes ``curve/daily_returns.csv.gz`` and ``curve/summary.json`` in the study folder; ``page`` reads only
those and the study's ``p7_looks.json`` (no data read, nothing re-run).
"""

from __future__ import annotations

import argparse
import gzip
import html
import importlib.util
import io
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TRAIN_END = pd.Timestamp("2021-12-31")
BLUE, GRAY = "#2a6fdb", "#888888"
WORD = "探索里的示意组合，不是回测报告"


@dataclass
class Card:
    folder: str
    book_id: str
    base_id: str
    window: str  # the window, in plain Chinese
    window_en: str


CARDS: Dict[str, Card] = {
    "IDEA-076": Card(
        "knowledge/studies/2026-12-07_eda_idea076_option_expiry_week",
        "M-209",
        "M-211",
        "期权到期周（含到期日的那一周）",
        "the option-expiration week",
    ),
    "IDEA-077": Card(
        "knowledge/studies/2026-12-07_eda_idea077_turn_of_month",
        "M-210",
        "M-212",
        "月末最后 4 个交易日加下月头 3 个交易日",
        "the turn-of-month window",
    ),
}


def one_way_trades(hold: pd.DataFrame) -> pd.DataFrame:
    """One-way trades per row: an entry where the book holds and the row before is flat, an exit where it holds and
    the row after is flat. One window of any length is two trades (the first version charged four).
    """
    prev = hold.shift(1).fillna(0.0)
    nxt = hold.shift(-1).fillna(0.0)
    return ((hold == 1.0) & (prev == 0.0)).astype(float) + (
        (hold == 1.0) & (nxt == 0.0)
    ).astype(float)


def _load(folder: Path):
    spec = importlib.util.spec_from_file_location(
        f"c_{folder.name[-8:]}", folder / "checks.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _nw_t(x: pd.Series, lags: int) -> float:
    from knowledge.shared.eda.stats import mean_nw

    return float(mean_nw(x.dropna(), lags=lags)["t"])


def compute(card_id: str) -> Path:
    from knowledge.shared.eda.predictive import nw_lag

    c = CARDS[card_id]
    folder = ROOT / c.folder
    chk = _load(folder)
    c76 = chk if "option_expiry" in c.folder else _load(ROOT / CARDS["IDEA-076"].folder)
    ctx = chk.build_context()
    eq = chk.EQUITY
    score, rv = chk.p7_inputs(
        ctx, "P7-1"
    )  # P7-1's alignment: the score shifted one row, returns open to open
    rv = rv.loc[:TRAIN_END]
    score = score.reindex(rv.index)
    live = rv.notna() & score.shift(1).notna()
    hold = (
        (score.shift(1) == 1).where(live, False).astype(float)
    )  # held over the open-to-open return of this row
    n = live.sum(axis=1)
    ok = n > 0
    rv, hold, live, n = rv[ok], hold[ok], live[ok], n[ok]
    r0 = rv.where(live, 0.0)

    # size of one ETF's slice, in units of the 8% target: VOL_TARGET / sd of the 63 returns known two rows earlier
    sd = (
        ctx.x_oo[eq]
        .rolling(c76.VOL_LOOKBACK, min_periods=c76.VOL_LOOKBACK)
        .std()
        .shift(2)
    )
    m = (c76.VOL_TARGET / sd).reindex(rv.index).where(live)
    cost_bp = c76.measured_cost_frame(rv.index, eq)

    gross = (hold * r0).sum(axis=1) / n
    trade = one_way_trades(hold)
    cost = (trade * cost_bp * m.fillna(0.0)).sum(axis=1) / n / 1e4
    book = gross - cost
    expo = float(
        hold.sum().sum() / live.sum().sum()
    )  # share of ETF-sessions in the window
    base = (
        expo * r0.sum(axis=1) / n
    )  # the same ETFs at the same average exposure every session
    gap = book - base

    # sensitivity: cost of re-sizing a held position every day (the plan's book keeps a fixed notional per entry)
    w_book = hold * m.fillna(0.0) / n.values[:, None]
    dm = (
        m.fillna(0.0).diff().abs()
    )  # change of the slice's size from one row to the next, in units of the 8% slice

    def resize(kept: pd.DataFrame, scale: float) -> float:
        """Annual cost (bp of the book) of trading the size change of positions that stay held from row to row."""
        c_ = (kept * dm * cost_bp).sum(axis=1) / n / 1e4 * scale
        return float(c_.mean() * 252 * 1e4)

    kept_book = ((hold == 1) & (hold.shift(1) == 1)).astype(float)
    kept_base = (live & live.shift(1, fill_value=False)).astype(float)
    wmax_book = float(w_book.max().max())
    mmax = float((hold * m.fillna(0.0)).max().max())
    by_year = gap.groupby(gap.index.year).sum() * 1e4

    series = pd.DataFrame({c.book_id: book, c.base_id: base})
    out = folder / "curve"
    out.mkdir(exist_ok=True)
    buf = io.StringIO()
    series.to_csv(buf, index_label="date", float_format="%.8f")
    with open(out / "daily_returns.csv.gz", "wb") as raw, gzip.GzipFile(
        fileobj=raw, mode="wb", mtime=0, filename=""
    ) as g:
        g.write(buf.getvalue().encode())

    lag5, lag1 = 5, nw_lag(1, gap.index, gap.index)
    info = {
        "card": card_id,
        "window": f"{rv.index[0].date()} to {rv.index[-1].date()}",
        "rows": int(len(rv)),
        "etfs_in_universe": len(eq),
        "etfs_live_first_day": int(n.iloc[0]),
        "etfs_live_last_day": int(n.iloc[-1]),
        "share_of_etf_sessions_in_window": round(expo, 4),
        "largest_weight_in_book": round(wmax_book, 4),
        "largest_multiple_of_8pct_slice": round(mmax, 3),
        "median_multiple_of_8pct_slice": round(float(m.stack().median()), 3),
        "days_with_a_multiple_above_1_5": int(
            ((hold * m.fillna(0.0)) > 1.5).any(axis=1).sum()
        ),
        "gross_return_bp_a_year": round(float(gross.mean() * 252 * 1e4), 1),
        "cost_bp_a_year": round(float(cost.mean() * 252 * 1e4), 1),
        "net_book_bp_a_year": round(float(book.mean() * 252 * 1e4), 1),
        "baseline_bp_a_year": round(float(base.mean() * 252 * 1e4), 1),
        "net_gap_bp_a_year": round(float(gap.mean() * 252 * 1e4), 1),
        "gap_nw_t_lag5_plan_rule": round(_nw_t(gap, lag5), 2),
        "gap_nw_t_lag_rows_rule": round(_nw_t(gap, lag1), 2),
        "nw_lag_rows_rule": lag1,
        "gross_gap_bp_a_year": round(float((gross - base).mean() * 252 * 1e4), 1),
        "gross_gap_nw_t_lag5": round(_nw_t(gross - base, lag5), 2),
        "years_gap_positive": int((by_year > 0).sum()),
        "years": int(len(by_year)),
        "worst_year_gap_bp": round(float(by_year.min()), 0),
        "best_year_gap_bp": round(float(by_year.max()), 0),
        "resize_cost_bp_a_year_book": round(resize(kept_book, 1.0), 1),
        "resize_cost_bp_a_year_baseline": round(resize(kept_base, expo), 1),
        "median_cost_bp_one_way": round(float(cost_bp.median().median()), 2),
        "years_gap_positive_note": "a year counts when its summed gap is above 0",
    }
    for tag, a, b in (("2000_2010", "2000", "2010"), ("2011_2021", "2011", "2021")):
        part = gap.loc[a:b]  # description after the fact, not a look (2026-12-22, lead)
        info[f"half_{tag}_net_gap_bp_a_year"] = round(float(part.mean() * 252 * 1e4), 1)
        info[f"half_{tag}_nw_t_lag5"] = round(_nw_t(part, lag5), 2)
    (out / "summary.json").write_text(json.dumps(info, indent=2) + "\n")
    print(json.dumps(info, indent=2))
    return out


# ---------------------------------------------------------------------------------------------- the page


#: Read at the same 10% volatility (G276): the sentence beside the chart, and what the books leave out.
SAME_VOL = {
    "IDEA-076": (
        "调到同样 10% 波动再比，差得更远：1 元变成 1.07 元，对照是 3.05 元。",
        "没有扣现金利息；两本账平均只用了约 10% 的资金，这部分的利息每年约 0.15%，扣掉也不改变谁高谁低",
    ),
    "IDEA-077": (
        "调到同样 10% 波动后，两本账几乎一样（1 元变 3.18 元对 3.05 元，夏普 0.58 对 0.56）：原来多出来的钱，主要因为它波动更大。",
        "没有扣现金利息；两本账平均只用了约 14% 的资金，这部分的利息每年约 0.21%，扣掉也不改变谁高谁低",
    ),
}


def _fmt(x, d=1):
    return f"{x:,.{d}f}"


def section(card_id: str) -> str:
    from knowledge.shared.book_chart import EXCESS_WORDS, BookSpec, book_chart
    from knowledge.shared.notation import notation_table

    c = CARDS[card_id]
    folder = ROOT / c.folder
    s = json.loads((folder / "curve" / "summary.json").read_text())
    look = json.loads((folder / "p7_looks.json").read_text())[-1]
    df = pd.read_csv(
        folder / "curve" / "daily_returns.csv.gz", index_col=0, parse_dates=True
    )
    specs = {
        c.book_id: BookSpec(
            f"{c.book_id} {card_id} 示意组合：{c.window}做多，其余空仓",
            "77 只权益 ETF 等权，每只按 8% 年化波动目标，窗口内持有，次日开盘成交，扣 G70 实测成本",
            BLUE,
            main=True,
            holds="77 只权益 ETF（任一天有行情的）",
            differs="只在窗口内持有",
            excess=True,
        ),
        c.base_id: BookSpec(
            f"{c.base_id} 对照：同一平均仓位每天都持有",
            "同样 77 只 ETF、同样 8% 波动目标，每天持有窗口占比那么多仓位，不看日历，不扣成本",
            GRAY,
            dash="dash",
            holds="同样 77 只权益 ETF",
            differs="不看日历",
            excess=True,
        ),
    }
    chart = book_chart(
        df,
        specs,
        element_id=f"g242-{card_id[-3:]}",
        fig_label="图 G242",
        table_label="表 G242-1",
        caption="训练期（到 2021-12-31），日度；两本账都未扣现金利息",
    ).replace(EXCESS_WORDS, SAME_VOL[card_id][1])
    fixed = ""
    corr = folder / "correction_2026-12-22" / "correction.json"
    if corr.exists() and card_id == "IDEA-076":
        new_look = json.loads(corr.read_text())["p7_dry_runs"]["P7-1"]["new"]
        fixed = (
            f"<b>改正编码后的同一个观察：</b>上面是 12 月记入账本第 {look['ledger_id']} 行的那一次，它用的到期日历有误"
            "（月初是周五的月份，把第四个周五当成了第三个，训练期 264 个月里有 38 个）。改正日历后重跑（不记账，仍是同一个已声明的观察，"
            f"只是改正编码，这张卡的观察次数仍是 1）：斜率 {new_look['slope']:.2e}，t {new_look['t']:.2f}，单边 p {new_look['p_value']:.3f}。"
            "两个值并排放在 eda.md 的更正表里。"
        )
    one = look["p_value"]
    verdict_word = (
        "斜率为正，单边 p 约 %.3f（BH 调整后 %.3f）" % (one, look["bh_adjusted_p"])
        if look["t"] > 0
        else "斜率为负，t 为 %.2f，没有正向的迹象" % look["t"]
    )
    gap_line = (
        f"扣成本后，示意组合比对照每年多 {_fmt(s['net_gap_bp_a_year'])} 个基点"
        if s["net_gap_bp_a_year"] >= 0
        else f"扣成本后，示意组合比对照每年少 {_fmt(-s['net_gap_bp_a_year'])} 个基点"
    )
    notation = notation_table(
        [
            [
                "t",
                "t 值",
                "估计值除以它的误差；绝对值越大，越不像是巧合（Newey-West：把相邻日子的相关也算进误差）",
                "无",
                f"P7-1：t = {look['t']:.2f}（滞后 {look['nw_lag']} 行）",
            ],
            [
                "p",
                "p 值",
                "如果真的没有效应，看到这么大的斜率的可能性（这里是单边，只问斜率是否为正）",
                "0 到 1",
                f"P7-1：p = {look['p_value']:.3f}",
            ],
            [
                "\\mathrm{bp}",
                "基点",
                "万分之一；100 个基点是 1%",
                "万分之一",
                f"每年成本 {s['cost_bp_a_year']:.1f} 个基点",
            ],
        ],
        note="这些符号在下面 eda.md 原文里也出现。",
    )
    return f"""<section id="g242-curve" lang="zh-CN">
<h2>{html.escape(WORD)}（2026-12-22 补上，G242）</h2>
<p class="g242-kind"><b>这是{html.escape(WORD)}。</b>它属于这张卡的探索页，用来看窗口里的收益是什么样子；它不是这张卡的回测报告，不能当作回测的数字引用。只用训练期（到 2021-12-31），一个观察（P7-1，记入信号账本的第 {look['ledger_id']} 行，算观察，不算试验），没有第二个变体。结论不会因为它自己改变，由主管定。</p>
<p><b>怎么做的（计划 <code>power_at_prior</code> (b) 原样）：</b>{c.window}内，对任一天有行情的 77 只权益 ETF 等权持有，每只按前 63 日波动调到 8% 年化；窗口外空仓；次日开盘成交（P7-1 的对齐）；每次进出场扣 G70 实测的单边成本，没有免交易带，没有杠杆上限。对照：同样的 ETF，每天持有同一个平均仓位（窗口占全部 ETF 交易日的 {s['share_of_etf_sessions_in_window'] * 100:.1f}%），不看日历。</p>
<p><b>P7-1 的结果：</b>{verdict_word}（斜率 {look['slope']:.2e}，t {look['t']:.2f}，{look['n_dates']} 个交易日，77 只 ETF，滞后 {look['nw_lag']} 行）。{fixed}</p>
<p><b>示意组合与对照：</b>{gap_line}（毛的差额 {_fmt(s['gross_gap_bp_a_year'])} 个基点，t {s['gross_gap_nw_t_lag5']:.2f}）；差额的 NW t（计划的滞后 5）为 {s['gap_nw_t_lag5_plan_rule']:.2f}，按行数规则的滞后 {s['nw_lag_rows_rule']} 为 {s['gap_nw_t_lag_rows_rule']:.2f}；{s['years']} 个年份里差额为正的有 {s['years_gap_positive']} 个，最差一年 {_fmt(s['worst_year_gap_bp'], 0)} 个基点，最好一年 {_fmt(s['best_year_gap_bp'], 0)} 个基点。每年的成本约 {_fmt(s['cost_bp_a_year'])} 个基点（单边成本中位数 {s['median_cost_bp_one_way']} 个基点）；若把窗口内每天重新调仓位的成本也算上，示意组合再多付约 {_fmt(s['resize_cost_bp_a_year_book'])} 个基点，对照多付约 {_fmt(s['resize_cost_bp_a_year_baseline'])} 个基点。</p>
<p><b>最大单只权重：</b>占账本的最大比例为 {s['largest_weight_in_book'] * 100:.1f}%；最大的单只仓位是 8% 目标切片的 {s['largest_multiple_of_8pct_slice']:.2f} 倍（中位数 {s['median_multiple_of_8pct_slice']:.2f} 倍）；超过 1.5 倍的天数 {s['days_with_a_multiple_above_1_5']} 天。</p>
<p><b>按前后两半看（事后描述，不是新的观察，不计数）：</b>2000 到 2010 年，扣成本后的差额每年 {_fmt(s['half_2000_2010_net_gap_bp_a_year'])} 个基点（t {s['half_2000_2010_nw_t_lag5']:.2f}）；2011 到 2021 年每年 {_fmt(s['half_2011_2021_net_gap_bp_a_year'])} 个基点（t {s['half_2011_2021_nw_t_lag5']:.2f}）。</p>
{chart}
<p><b>怎么看：</b>蓝线是只在窗口里持有的示意组合，灰虚线是同一平均仓位每天都持有的对照；两条线的差别就是“只选窗口”带来的部分，表里的夏普、最大回撤、卡玛和最差一个月都按所选起点重算。</p>
<p><b>说明什么：</b>{html.escape(_means(card_id, s, look))}</p>
{notation}
</section>
"""


def _means(card_id: str, s: dict, look: dict) -> str:
    gap, t = s["net_gap_bp_a_year"], s["gap_nw_t_lag5_plan_rule"]
    if gap <= 0:
        return (
            f"扣成本后示意组合没有跑赢同一平均仓位的对照（每年 {gap:+.1f} 个基点，t {t:.2f}），窗口里的收益没有高到付得起进出场的成本。"
            f"{SAME_VOL[card_id][0]}这是对原结论的一个输入，是否改变由主管定。"
        )
    return (
        f"扣成本后示意组合比同一平均仓位的对照每年多 {gap:.1f} 个基点（t {t:.2f}），"
        f"毛差额 {s['gross_gap_bp_a_year']:.1f} 个基点，成本吃掉 {s['cost_bp_a_year']:.1f} 个基点。"
        f"{SAME_VOL[card_id][0]}这只是训练期的一条探索曲线，不是检验结果；是否改变原结论由主管定。"
    )


def build_page(card_id: str) -> Path:
    from alpha_research.research_pack.home import mdhtml
    from knowledge.shared.book_chart import plotly_script

    c = CARDS[card_id]
    folder = ROOT / c.folder
    md_path = f"{c.folder}/eda.md"
    page, missing = mdhtml.render(
        (ROOT / md_path).read_text(encoding="utf-8"), md_path, ROOT
    )
    if missing:
        raise SystemExit(f"{card_id}: figures missing from eda.md: {missing}")
    built = '<meta name="built-by" content="scripts/g242_curves.py (G242): eda.md as converted, plus the training-only illustration book">'
    page = re.sub(
        r'<meta name="source-sha256" content="[0-9a-f]{64}">', built, page, count=1
    )
    page = page.replace("</head>", f"{plotly_script()}\n</head>", 1)
    found = sorted(
        folder.glob(f"*_{card_id}_*_数据探索.html")
    )  # the standard page name (G246)
    out = found[0] if found else ROOT / mdhtml.target(md_path, ROOT)
    old = out.read_text(encoding="utf-8") if out.exists() else ""
    box = re.search(r'<section id="lead-note".*?</section>', old, flags=re.S)
    add = (box.group(0) + "\n" if box else "") + section(card_id)
    page = re.sub(
        r'(<div class="note">.*?</div>)',
        lambda m: m.group(1) + "\n" + add,
        page,
        count=1,
        flags=re.S,
    )
    out.write_text(page, encoding="utf-8")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["compute", "page"])
    ap.add_argument("cards", nargs="+", choices=sorted(CARDS))
    a = ap.parse_args()
    for card in a.cards:
        if a.cmd == "compute":
            compute(card)
        else:
            p = build_page(card)
            print("wrote", p.relative_to(ROOT), p.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
