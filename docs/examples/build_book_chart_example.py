"""Example page of knowledge.shared.book_chart, from SYNTHETIC data only (G139, 2026-12-15).

    PYTHONPATH=. python docs/examples/build_book_chart_example.py

Random returns with a fixed seed: no real book, no real result, nothing after 2021-12-31.
``synthetic()`` is also what the unit tests use for the size check.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.book_chart import BookSpec, book_chart, books_table, plotly_script

HERE = Path(__file__).resolve().parent
ETFS = {
    "equity": ["SPY", "QQQ", "IWM", "EFA", "EEM", "VGK", "EWJ", "XLE"],
    "rates": ["IEF", "TLT", "SHY", "BWX", "EMB"],
    "inflation": ["TIP", "SCHP", "VTIP"],
    "credit": ["LQD", "HYG", "JNK", "BKLN"],
    "commodity": ["DBC", "GLD", "SLV", "USO", "DBA", "PDBC"],
    "cash": ["BIL", "SGOV"],
}
EXTRA = ["XYZ1", "XYZ2"]  # not in the sleeve map: drawn as 其他

SPECS = {
    "main": BookSpec("示例：风险平价底仓", "随机数据。股、债、商品按波动配平，月度再平衡", "#1f5fbf", main=True,
                     holds="30 只 ETF（示例）", differs="主账", extra={"杠杆": "约 1.3 倍"}),
    "trend": BookSpec("示例：底仓加趋势过滤", "随机数据。底仓里跌破 200 日均线的资产减半", "#e07b39",
                      holds="同主账", differs="多一条趋势规则", extra={"杠杆": "约 1.2 倍"}),
    "carry": BookSpec("示例：底仓加利差倾斜", "随机数据。利差高的资产多配", "#2a9d8f",
                      holds="同主账", differs="多一条利差规则", extra={"杠杆": "约 1.3 倍"}),
    "eqw": BookSpec("示例：等权 30 只 ETF", "随机数据。30 只等权，月度再平衡", "#8e6bbf",
                    holds="30 只 ETF", differs="不按波动配平", extra={"杠杆": "1 倍"}),
    "minvar": BookSpec("示例：最小方差组合", "随机数据。按协方差求最小波动", "#c8553d",
                       holds="30 只 ETF", differs="只看波动和相关，不看收益", extra={"杠杆": "1 倍"}),
    "momo": BookSpec("示例：12 个月动量前五", "随机数据。过去 12 个月涨得最多的 5 只", "#b5838d",
                     holds="每月 5 只", differs="集中持有", extra={"杠杆": "1 倍"}),
    "bonds": BookSpec("示例：全债券", "随机数据。IEF、TLT、TIP 各三分之一", "#6c9a8b",
                      holds="3 只债券 ETF", differs="没有股票和商品", extra={"杠杆": "1 倍"}),
    "spy": BookSpec("示例：标普 500 买入持有", "随机数据。只持有 SPY", "#555555", dash="dot",
                    holds="SPY", differs="参照", extra={"杠杆": "1 倍"}),
    "6040": BookSpec("示例：60/40 股债", "随机数据。SPY 60%、IEF 40%", "#9a9a9a", dash="dash",
                     holds="SPY、IEF", differs="参照", extra={"杠杆": "1 倍"}),
}  # fmt: skip


def synthetic(start: str = "2002-01-01", end: str = "2021-12-31", seed: int = 7):
    """Daily returns for the nine example books, the main book's holdings (% of capital, 30
    ETFs), a sleeve map and cash returns. All random."""
    rng = np.random.default_rng(seed)
    days = pd.bdate_range(start, end)
    n = len(days)
    common = rng.normal(0.0002, 0.008, n)
    returns = pd.DataFrame(
        {k: 0.00025 + 0.6 * common + rng.normal(0, 0.006, n) for k in SPECS}, index=days
    )
    tickers = [t for group in ETFS.values() for t in group] + EXTRA[:0]
    tickers = tickers[:28] + EXTRA
    raw = (
        np.abs(rng.normal(1.0, 0.3, (n, len(tickers)))).cumsum(axis=0)
        / np.arange(1, n + 1)[:, None]
    )
    gross = 100 + 40 * (1 + np.sin(np.arange(n) / 400.0)) / 2
    weights = raw / raw.sum(axis=1, keepdims=True) * gross[:, None]
    holdings = pd.DataFrame(weights, index=days, columns=tickers)
    holdings.iloc[:, -1] *= np.where(
        np.arange(n) % 900 < 120, -1, 1
    )  # a short now and then
    # Target weights change on the first trading day of each month (rebalance days only).
    holdings = holdings.groupby(holdings.index.to_period("M")).transform("first")
    sleeves = {t: s for s, group in ETFS.items() for t in group}
    cash = pd.Series(0.00005, index=days)
    return returns, holdings, sleeves, cash


def main() -> None:
    returns, holdings, sleeves, cash = synthetic()
    frag = book_chart(
        returns,
        SPECS,
        holdings=holdings,
        holdings_book="main",
        sleeves=sleeves,
        labels={"XYZ1": "示例：未分类基金一", "XYZ2": "示例：未分类基金二"},
        marks=[("2015-01-01", "示例分界 →")],
        cash=cash,
        fig_label="图 1",
        table_label="表 2",
        caption="九本示例账，1 元的增长、回撤和主账持仓（全部是随机数据）",
    )
    page = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>示例：共用收益图（随机数据）</title>{plotly_script()}
<style>body{{font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;max-width:980px;margin:0 auto;padding:18px 14px 60px;color:#191919}}</style>
</head><body>
<h1>示例：共用收益图</h1>
<p><b>这一页全部是随机数据，不是研究结果。</b>它只演示 <code>knowledge.shared.book_chart</code> 画出来的样子：
起点可以改，三块图和表 2 一起跟着变。</p>
{books_table(SPECS, "表 1", extra_columns=["杠杆"])}
{frag}
</body></html>
"""
    out = HERE / "book_chart_example.html"
    out.write_text(page, encoding="utf-8")
    print(out, out.stat().st_size)


if __name__ == "__main__":
    main()
