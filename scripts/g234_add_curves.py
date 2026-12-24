"""G234: put a card's saved return curve into its one report (2026-12-22, researcher bond-state).

The cards here have a one-report page converted from ``eda.md`` (``alpha_research.research_pack.home.mdhtml``, G224),
which cannot carry the shared book chart (G139). This script renders the same ``eda.md`` with that converter's own
``render`` (format only, no word changed), adds one section with the curve drawn by ``knowledge.shared.book_chart`` from
a saved series in the study folder, and writes the page in place of the converted one. The page then carries a
``built-by`` tag instead of the converter's ``source-sha256``, so ``home pages --convert`` keeps it; after an edit of
``eda.md``, run this script again.

Nothing is computed again beyond adding up the saved daily returns: no look, no trial, no ledger row, no data read.

    PYTHONPATH=. python scripts/g234_add_curves.py IDEA-071 [IDEA-...]
"""

from __future__ import annotations

import argparse
import html
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Tuple

import pandas as pd

from alpha_research.backtests.reporting.raw_sharpe import cash_per_session
from alpha_research.research_pack.home import mdhtml
from knowledge.shared.book_chart import BookSpec, book_chart, plotly_script
from knowledge.shared.notation import notation_table
from knowledge.shared.same_vol import bills

ROOT = Path(__file__).resolve().parents[1]
BUILT = '<meta name="built-by" content="scripts/g234_add_curves.py (G234): eda.md as converted, plus the saved curve">'
BLUE, ORANGE, GRAY = "#2a6fdb", "#d9730d", "#888888"


@dataclass
class Card:
    folder: str  # the study folder, relative to the repo
    load: Callable[
        [Path], pd.DataFrame
    ]  # date x book, daily simple returns, from the saved file
    specs: Dict[str, BookSpec]
    window: str  # which years, and whether they are training or seen
    basis: str  # gross or net, and what costs
    verdict: str  # the recorded verdict, word for word from the record it names
    source: str  # the saved file
    short: str  # what the picture adds, in one plain paragraph above it
    how: str
    means: str
    extra: List[str] = field(
        default_factory=list
    )  # further paragraphs (Chinese), shown before the chart
    marks: List[Tuple[str, str]] = field(default_factory=list)
    notation: List[List[str]] = field(
        default_factory=list
    )  # the eda.md symbols, explained (page rule)


def _idea071(folder: Path) -> pd.DataFrame:
    d = pd.read_csv(
        folder / "real_curve" / "daily_returns.csv", index_col=0, parse_dates=True
    )
    return d[["book_ibkr_tiered", "book_gross", "b1_ibkr_tiered"]]


CARDS: Dict[str, Card] = {
    "IDEA-071": Card(
        folder="knowledge/studies/2026-12-03_eda_etf_daily_timing",
        load=_idea071,
        specs={
            "book_ibkr_tiered": BookSpec(
                "M-200 IDEA-071 机器学习日频择时（样本外，扣 IBKR Tiered 佣金）",
                "每年用到上一年底的数据重训，第二天开盘成交，10 万美元、整数股",
                BLUE,
                main=True,
                holds="核心 ETF，按模型每天调仓",
                differs="主账",
            ),
            "book_gross": BookSpec(
                "M-201 IDEA-071 同一本账，不计成本",
                "同 M-200，佣金为 0",
                ORANGE,
                holds="同主账",
                differs="不计成本",
            ),
            "b1_ibkr_tiered": BookSpec(
                "M-202 IDEA-071 对照 B1：同一批 ETF 按平均仓位一直持有（扣 IBKR Tiered）",
                "每只 ETF 一直拿着主账样本外的平均仓位，不择时",
                GRAY,
                dash="dash",
                holds="同一批 ETF",
                differs="不择时",
            ),
        },
        window="2012-01-04 到 2021-12-31，训练期内的样本外（逐年扩展窗口重训）；2022 年以后没有画",
        basis="蓝线和灰线扣 IBKR Tiered 佣金（10 万美元本金），橙线不计成本；保存的收益不减现金（点“原样”看）；“同样 10% 波动”先减掉三个月国库券的利息",
        verdict="EDA 关闭（主管 2026-12-03）；这条曲线是 G41 记录的一次 P7-3 看数（t −2.28，方向是反的），是真实数据上的证据（2026-12-24 更正：研究当时写“这不是证据”，靠的是模拟世界，已不作数）。",
        source="real_curve/daily_returns.csv（G41，提交于 c61a401e）",
        short="上面第 5 点的图没有把波动调到一样。这张图把三条线都调到一年 10% 的波动，起点可以自己选。它用当时保存的每日收益画成，没有重新计算，也不是新的检验。",
        how="蓝线和灰线比：同样的 ETF、同样的成本，择时有没有比一直拿着多赚。橙线和蓝线之差就是佣金。",
        means="减掉国库券利息、调到同样波动后，不计成本的择时和一直拿着差不多（夏普 0.61 对 0.62，1 元变 1.75 元对 1.77 元），扣真实佣金后落在后面（夏普 0.43，1.47 元）：每天约 21 笔小单，几乎都碰到最低收费。",
        extra=[
            "<b>关闭的理由已查清：</b>模拟世界里的 0/20 不算证据。关闭靠真实数据：扣掉佣金后每年赚 4.2%，"
            "一直按平均权重拿着同样的 ETF 是 7.3%；唯一一次看数方向是反的（t −2.28）。",
        ],
        notation=[
            ["t", "t", "一次看数的统计量：均值除以它的标准误", "无", "P7-3 记录的 t 为 −2.28"],
            [
                "c_k",
                "c k",
                "第 k 次看数的临界值：1,000 个无信号面板里 t 的第 95 百分位",
                "无",
                "P7-1 的 c_1 为 1.99",
            ],
            ["c_1", "c 1", "P7-1（方向分数）的临界值", "无", "1.99"],
            ["c_3", "c 3", "P7-3（方向乘大小）的临界值", "无", "1.78"],
            ["z", "z", "稳健标准化后的特征值，或模拟世界里植入的信号", "无", "合并后 |z| 超过 8 的值最多 0.023%"],
            ["n", "n", "个数（这里是表格停在的名字数）", "个", "7"],
        ],
    ),
}


def section(card_id: str, card: Card, folder: Path) -> str:
    df = card.load(folder)
    chart = book_chart(
        df,
        card.specs,
        cash=cash_per_session(
            bills(), df.index
        ),  # DTB3: the chart opens at the same 10% volatility, bill interest taken off
        marks=card.marks,
        element_id="g234-bc",
        fig_label="图 G1",
        table_label="表 G1",
        caption=f"{card.window}。{card.basis}。",
    )
    extra = "".join(f"<p>{p}</p>" for p in card.extra)
    if card.notation:
        extra += f'<section class="notation">{notation_table(card.notation, note="这些符号出自下面的 eda.md 原文。")}</section>'

    return f"""<section id="g234-curve" lang="zh-CN">
<h2>调到同样波动，再比一次（2026-12-22 补上）</h2>
<p>{html.escape(card.short)}</p>
{chart}
<p><b>怎么看：</b>{html.escape(card.how)}</p>
<p><b>说明什么：</b>{html.escape(card.means)}</p>
<details class="g234-source"><summary>出处、算法和符号（给研究员看）</summary>
<p class="g234-kind">从保存的每日收益画出，没有重新计算，不是新的看数或试验 · 文件：{html.escape(card.source)}</p>
<p><b>窗口：</b>{html.escape(card.window)}。<b>口径：</b>{html.escape(card.basis)}。</p>
<p><b>记录的结论（不变）：</b>{html.escape(card.verdict)}</p>
{extra}
</details>
</section>
"""


def build(card_id: str) -> Path:
    card = CARDS[card_id]
    folder = ROOT / card.folder
    md_path = f"{card.folder}/eda.md"
    page, missing = mdhtml.render(
        (ROOT / md_path).read_text(encoding="utf-8"), md_path, ROOT
    )
    if missing:
        raise SystemExit(f"{card_id}: figures missing from eda.md: {missing}")
    page = re.sub(
        r'<meta name="source-sha256" content="[0-9a-f]{64}">', BUILT, page, count=1
    )
    page = page.replace("</head>", f"{plotly_script()}\n</head>", 1)
    found = sorted(folder.glob(f"*_{card_id}_*_数据探索.html"))
    out = found[0] if found else ROOT / mdhtml.target(md_path, ROOT)
    old = out.read_text(encoding="utf-8") if out.exists() else ""
    box = re.search(r'<section id="lead-note".*?</section>', old, flags=re.S)
    add = (box.group(0) + "\n" if box else "") + section(card_id, card, folder)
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
    ap.add_argument("cards", nargs="+", choices=sorted(CARDS))
    for c in ap.parse_args().cards:
        p = build(c)
        print("wrote", p.relative_to(ROOT), p.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
