"""One chart for every book with a return curve (G139, 2026-12-15).

Owner, by voice, 2026-12-15 (speech transcripts): "每当遇到这种收益图的话，肯定要画回撤的",
"还有…随着时间的持仓数据", "我可以调整 starting time…starting from 二二年年初", and
"候选主角、第一名、第二名…这我都分不清哪个是哪个".

So every owner page that shows how books grew uses :func:`book_chart`. It returns one HTML
fragment with

* a start-date control (a date box and preset buttons) that every part below follows;
* ONE figure, three panels on one date axis (zoom and hover move together):
  1. growth of 1 per book, rebased to 1 at the start,
  2. drawdown from the running peak since the start,
  3. what one chosen book holds, as a stacked area by sleeve (% of capital; the gross line
     shows leverage above 100%; hover lists the five largest ETFs that week);
* a table under the figure, recomputed in the browser for the chosen start: total return,
  return a year, volatility, max drawdown, Calmar, worst month, Sharpe and its t (Sharpe x
  sqrt years). From v2 (G154, 2026-12-16; the owner: "为什么你不计算 Sharpe ratio 呢？") every
  table has Sharpe: over cash for a total-return book when ``cash`` is given, over nothing for a
  book whose returns are already excess (``BookSpec(excess=True)``: a long/short leg, a futures
  book), and over nothing, marked "未扣现金", for a total-return book drawn without cash. The
  method line under the table names which books use which;
* from v3 (G275, 2026-12-23; the owner: "好多研究我们都没有用 target volatility 去 benchmark，是不是我们忘了呀？")
  a switch 同样 10% 波动 / 原样 on every chart with two books or more: each book's daily return above cash times one
  number, so that all of them run at 10% volatility a year from the chosen start (DX160, DX162). It needs ``cash`` unless
  every book is ``excess=True``. From G276 (2026-12-23; the owner: "所有的这个图或者是比较吧，我觉得都应该统一 volatility")
  the chart opens on it whenever it can, a line under the figure gives each book's multiple, and the page check refuses a
  new page of any kind with a growth chart of two lines or more that does not. Lines that are no contest (the parts of one
  return, prices) say so: ``same_vol="not-a-contest"`` with ``not_a_contest="why"``. A saved page, or a plain Plotly
  figure, is changed with :mod:`knowledge.shared.same_vol`.

Every book has a Chinese name that says what it is, never only a rank or a code
(:class:`BookSpec` refuses "第一名", "候选主角", "B2" and the like), and from G146 (2026-12-16) it
starts with the model's id in the lineage registry ``alpha_research/research/lineage/models.yaml``
("M-010 旧底仓：风险平价＋趋势门控"); made-up data starts "示例" instead. The page check refuses
a book_chart page whose curves lack a registry id. :func:`books_table`
writes the matching "每本账是什么" table.

Pages are refused without it: ``python -m knowledge.shared.book_chart check <html...>`` exits 1
when a page has a growth or cumulative-return chart and no fragment of this module (pre-commit
runs it on new or changed pages under ``knowledge/studies/`` and ``docs/``). A page that was only renamed is not a
changed page: :func:`renamed_unchanged`.

Example::

    from knowledge.shared.book_chart import BookSpec, book_chart, books_table, plotly_script

    specs = {
        "rp": BookSpec("M-010 旧底仓：风险平价＋趋势门控", "股、债、商品按波动配平", "#1f5fbf", main=True,
                       holds="SPY、IEF、TIP、DBC 等 12 只 ETF", differs="主账"),
        "6040": BookSpec("M-001 60/40 股债", "SPY 60%、IEF 40%，每月再平衡", "#8c8c8c", dash="dash",
                         holds="SPY、IEF", differs="不配商品和通胀"),
    }
    frag = book_chart(daily_returns, specs, holdings=weights_pct, holdings_book="rp",
                      marks=[("2022-01-01", "样本外 →")], cash=cash_daily, fig_label="图 1",
                      table_label="表 2", caption="两本账，都调到每年 10% 波动")
    html = "<html><head>" + plotly_script() + "</head><body>" + frag + books_table(specs, "表 1")

Daily by default (owner, 2026-12-15, "改成每日"): weekly points miss lows inside a week, so the
drawdown read too shallow. Curves and drawdown are drawn on every trading day; the table is always
computed from daily data (volatility x sqrt 252, worst month = daily returns compounded within the
calendar month). ``freq="W-FRI"`` draws fewer points and the caption says so; the table stays
daily. Holdings are embedded only on the days they change and stepped in the browser.
"""

from __future__ import annotations

import argparse
import html as _html
import json
import re
import sys
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

VERSION = "v3"  # v2 (G154): Sharpe and t in every table; v3 (G275): the same-volatility switch
TARGET_VOL = 0.10  # books are compared at 10% volatility a year (DX160, DX162)
SAME_VOL_FROM = "2026-12-23"  # a page dated from here on opens its growth charts at the same volatility (G275, G276)
MARKER = f'data-book-chart="{VERSION}"'
MARKER_RE = re.compile(r"data-book-chart=[\"']v(\d+)[\"']")

SLEEVES: Dict[str, Tuple[str, str]] = {
    "equity": ("股票", "#2f6fd0"),
    "rates": ("利率债", "#2a9d8f"),
    "inflation": ("通胀挂钩", "#e9a23b"),
    "credit": ("信用债", "#8e6bbf"),
    "commodity": ("商品", "#c8553d"),
    "cash": ("现金", "#9aa5b1"),
    "other": ("其他", "#5c5c5c"),
}

#: Names that only rank or code a book: the owner could not tell them apart.
_RANK_ONLY = re.compile(
    r"^\s*(第[一二三四五六七八九十\d]+名?|候选(?:主角|[一二三四五六七八九十\d]+|[A-Za-z]\d*)?|主角|冠军|亚军|[A-Za-z]{0,3}[-_ ]?\d+|[A-Za-z0-9_\-. ]+)\s*$"
)
_CJK = re.compile(r"[一-鿿]")
#: Every curve names its model in the lineage registry first (G146): "M-010 旧底仓：风险平价＋趋势门控".
_MODEL_ID = re.compile(r"^(M-\d{3}) ")
#: Made-up data (example pages, tests) says so instead: "示例：…".
_EXAMPLE = "示例"
_IDS: Optional[set] = None


def registry_ids() -> set:
    """The model ids of ``alpha_research/research/lineage/models.yaml`` (read once)."""
    global _IDS
    if _IDS is None:
        from alpha_research.lineage.registry import model_ids

        _IDS = set(model_ids())
    return _IDS


def model_problem(name: str) -> Optional[str]:
    """Why a curve name is refused for want of a registry id, or None (G146)."""
    if name.strip().startswith(_EXAMPLE):
        return None
    m = _MODEL_ID.match(name.strip())
    if not m:
        return "must start with its model id from the lineage registry, e.g. 'M-010 旧底仓：风险平价＋趋势门控'"
    if m.group(1) not in registry_ids():
        return f"names {m.group(1)}, which is not in alpha_research/research/lineage/models.yaml"
    return None


@dataclass
class BookSpec:
    """How one book is drawn and described.

    ``name`` starts with the model's id in the lineage registry and says what the book is, in
    Chinese ("M-010 旧底仓：风险平价＋趋势门控", "M-001 60/40 股债"); made-up data starts
    "示例" instead (G146). ``desc`` is
    one line on how it is built. ``main`` draws it thickest; give references ``dash="dash"``
    or a grey colour. ``holds``, ``differs`` and ``extra`` feed :func:`books_table`.
    ``excess=True``: the returns are already excess returns (a long/short or DV01-neutral leg, a
    futures book, which is funded by its margin), so the table's Sharpe subtracts nothing.
    ``vol_times`` is for a mix of books that close their day at different hours (G278): on one date they share only half
    a day, so the mix looks calmer than it is. It is the mix's volatility worked out from months over the one its days
    show; the volatility, the scaling to 10% and the Sharpe use it. ``vol_how`` says in the note how that volatility was
    worked out, for a page that did it another way (G307: the half day the clocks are apart counted in).
    """

    name: str
    desc: str
    color: str
    dash: str = "solid"
    width: Optional[float] = None
    main: bool = False
    holds: str = ""
    differs: str = ""
    extra: Dict[str, str] = field(default_factory=dict)
    excess: bool = False
    vol_times: float = 1.0
    vol_how: str = "改按每月的相关算"

    def __post_init__(self) -> None:
        bare = _MODEL_ID.sub("", self.name.strip())
        if (
            not _CJK.search(bare)
            or _RANK_ONLY.match(bare)
            or re.search(r"第[一二三四五六七八九十\d]+名|主角", bare)
        ):
            raise ValueError(
                f"book name {self.name!r} must say in Chinese what the book is, not only a rank or code"
            )
        why = model_problem(self.name)
        if why:
            raise ValueError(
                f"book name {self.name!r} {why} (add the model there first: python -m alpha_research.lineage list)"
            )
        if not self.desc.strip():
            raise ValueError(f"book {self.name!r} needs a one-line description")
        if self.width is None:
            self.width = 3.2 if self.main else 1.6


# --------------------------------------------------------------------------- numbers


def to_growth(frame, kind: str = "returns"):
    """Growth of 1 per column. ``kind="returns"`` compounds simple returns and puts 1 on the
    day before the first return (one business day earlier); ``kind="growth"`` divides by the
    first value."""
    import pandas as pd

    frame = frame.sort_index()
    if kind == "growth":
        return frame / frame.iloc[0]
    if kind != "returns":
        raise ValueError("kind is 'returns' or 'growth'")
    growth = (1.0 + frame.fillna(0.0)).cumprod()
    first = frame.index[0] - pd.offsets.BDay(1)
    return pd.concat([pd.DataFrame(1.0, index=[first], columns=frame.columns), growth])


def plot_index(dates: Sequence, freq: Optional[str] = None) -> Optional[List[int]]:
    """Which daily points a chart draws: ``None`` (the default) draws every trading day; a
    pandas frequency such as ``"W-FRI"`` draws the first day and the last trading day of each
    period. The table and the drawdown numbers always use every day."""
    import pandas as pd

    if freq in (None, "D", "B"):
        return None
    idx = pd.DatetimeIndex(pd.to_datetime(list(dates)))
    pos = pd.Series(range(len(idx)), index=idx)
    last = pos.groupby(pd.Grouper(freq=freq)).last().dropna().astype(int).tolist()
    return sorted(set([0] + last))


def start_index(dates: Sequence, start) -> int:
    """Index of the day a chart restarts from: the last trading day strictly before ``start``
    (its close is the base, so the first return shown is that of ``start``); 0 if none.
    """
    import pandas as pd

    start = pd.Timestamp(start)
    idx = 0
    for i, d in enumerate(pd.to_datetime(list(dates))):
        if d < start:
            idx = i
        else:
            break
    return idx


def rebase(growth, start):
    """Growth from the start point on, divided by its value there (every column is 1 at it)."""
    i = start_index(growth.index, start)
    cut = growth.iloc[i:]
    return cut / cut.iloc[0]


def drawdown(growth):
    """Fall from the running peak, as a negative fraction (0 at a new high)."""
    return growth / growth.cummax() - 1.0


TRADING_DAYS = 252


def to_volatility(
    above_cash,
    target: float = TARGET_VOL,
    vol_times: Optional[Mapping[str, float]] = None,
):
    """Daily returns above cash, each column times the one number that brings its volatility to ``target`` a year.

    Returns (the scaled returns, the multiple of each column). A column that does not move keeps its own size.
    ``vol_times``: column -> :attr:`BookSpec.vol_times`, for the columns that need it.
    """
    import numpy as np

    vol = above_cash.std(ddof=1) * np.sqrt(TRADING_DAYS)
    for col, times in (vol_times or {}).items():
        vol[col] *= times
    k = (target / vol.where(vol > 1e-6)).fillna(1.0)
    return above_cash * k, k


def at_volatility(
    growth,
    cash=None,
    excess: Iterable[str] = (),
    target: float = TARGET_VOL,
    vol_times: Optional[Mapping[str, float]] = None,
):
    """Every book at ``target`` volatility a year, above cash: (growth of 1, the multiple of each book).

    What is scaled is the daily return above cash (a book in ``excess`` is above cash already), so a funded book and a
    futures book stand on one basis and the steeper line is the higher Sharpe. Money is borrowed at the bill rate; no other
    cost of leverage is added. ``cash`` is a growth series, as in :func:`stats`. Mirrors the page's JS (``atVol``).
    """
    r = growth.pct_change(fill_method=None)
    if cash is not None:
        less = cash.pct_change(fill_method=None)
        r = r.apply(lambda s: s if s.name in set(excess) else s - less)
    scaled, k = to_volatility(r, target, vol_times)
    return (1 + scaled.fillna(0.0)).cumprod(), k


def stats(
    growth,
    cash=None,
    excess: Iterable[str] = (),
    vol_times: Optional[Mapping[str, float]] = None,
) -> "Any":
    """The table under the figure, from DAILY growth already rebased: total return, return a
    year (compound, calendar years), volatility a year (daily standard deviation x sqrt 252),
    max drawdown (daily), Calmar, worst month (daily returns compounded within each calendar
    month; the first month from the start day), Sharpe (daily returns less cash, mean x 252
    over standard deviation x sqrt 252; nothing is subtracted for the columns in ``excess`` or
    when ``cash`` is None) and t = Sharpe x sqrt(years). ``vol_times``: column ->
    :attr:`BookSpec.vol_times`. Mirrors the page's JS."""
    import numpy as np
    import pandas as pd

    years = (growth.index[-1] - growth.index[0]).days / 365.25
    r = growth.pct_change(fill_method=None).iloc[1:]
    month_end = growth.groupby(growth.index.to_period("M")).tail(1)
    months = (
        pd.concat([growth.iloc[:1], month_end]).pct_change(fill_method=None).iloc[1:]
    )
    rows = {}
    for col in growth.columns:
        g = growth[col]
        times = (vol_times or {}).get(col, 1.0)
        total = g.iloc[-1] / g.iloc[0] - 1
        cagr = (g.iloc[-1] / g.iloc[0]) ** (1 / years) - 1
        mdd = float(drawdown(g).min())
        row = {
            "total": total,
            "cagr": cagr,
            "vol": float(r[col].std(ddof=1) * np.sqrt(TRADING_DAYS)) * times,
            "max_dd": mdd,
            "calmar": cagr / -mdd if mdd < 0 else float("nan"),
            "worst_month": float(months[col].min()),
        }
        ex = r[col]
        if cash is not None and col not in set(excess):
            ex = ex - cash.pct_change(fill_method=None).iloc[1:]
        row["sharpe"] = float(
            ex.mean() * TRADING_DAYS / (ex.std(ddof=1) * np.sqrt(TRADING_DAYS) * times)
        )
        row["sharpe_t"] = row["sharpe"] * np.sqrt(years)
        rows[col] = row
    return pd.DataFrame(rows).T


def sharpe_basis(spec: BookSpec, has_cash: bool) -> str:
    """What the table's Sharpe subtracts for a book: "excess" (nothing: already excess), "cash"
    (the cash series), "raw" (nothing, though it is a total return: no cash was given).
    """
    if spec.excess:
        return "excess"
    return "cash" if has_cash else "raw"


#: What the method line says of a book that is an excess return already, unless the page has its own words for it.
EXCESS_WORDS = "本身就是超额收益（多空或期货，资金成本已在里面；或者存之前已经减掉现金），不扣现金"


def sharpe_note(
    specs: Mapping[str, BookSpec], keys: Sequence[str], has_cash: bool, cash_name: str
) -> str:
    """The method line's Sharpe part, naming which books use which basis."""
    return sharpe_words(
        [(specs[k].name, sharpe_basis(specs[k], has_cash)) for k in keys], cash_name
    )


def sharpe_words(
    books: Sequence[Tuple[str, str]], cash_name: str, excess_name: str = EXCESS_WORDS
) -> str:
    """:func:`sharpe_note` from (name, basis) pairs, as a saved page holds them."""
    groups: Dict[str, List[str]] = {"excess": [], "cash": [], "raw": []}
    for name, basis in books:
        groups[basis].append(name)
    words = {
        "excess": excess_name,
        "cash": f"扣{cash_name}",
        "raw": "没给现金收益，未扣现金，所以偏高（约高 现金利率 ÷ 波动）",
    }
    parts = []
    for basis in ("cash", "excess", "raw"):
        names = groups[basis]
        if not names:
            continue
        who = "所有账" if len(names) == len(books) else "、".join(names)
        parts.append(f"{who}：{words[basis]}")
    return (
        "；夏普 = 每日收益（减去下面说的基准）的平均 × 252，除以它的标准差 × √252（"
        + "；".join(parts)
        + "）；t = 夏普 × √年数（从起点算），粗读 |t| ≥ 2 才算明显不是 0，没有计自相关"
    )


# --------------------------------------------------------------------------- page parts


def plotly_script() -> str:
    """Plotly.js inline, once per page (about 4.8 MB): put it in the page's ``<head>``."""
    from plotly.offline import get_plotlyjs

    # Trailing spaces stripped: the repo's whitespace hook would rewrite the page otherwise.
    js = "\n".join(line.rstrip() for line in get_plotlyjs().splitlines())
    return "<script>" + js + "</script>"


def _round(values, digits: int = 6) -> List[Optional[float]]:
    out = []
    for v in values:
        out.append(None if v != v else float(f"{v:.{digits}g}"))
    return out


LABELS_FILE = Path(__file__).with_name("etf_labels.yaml")


def etf_labels() -> Dict[str, Dict[str, str]]:
    """ticker -> {label, sleeve} for the research universe (``etf_labels.yaml``)."""
    import yaml

    return yaml.safe_load(LABELS_FILE.read_text(encoding="utf-8")) or {}


def sleeve_name(label: str, contents: Sequence[str], most: int = 4) -> str:
    """A sleeve named with what is in it, largest first: "商品（黄金、白银、铜、原油…）"."""
    seen: List[str] = []
    for c in contents:
        if c not in seen:
            seen.append(c)
    if not seen:
        return label
    more = "…" if len(seen) > most else ""
    return f"{label}（{'、'.join(seen[:most])}{more}）"


def shade(color: str, n: int, of: int) -> str:
    """Shade ``n`` of ``of`` of a sleeve colour: darker first, lighter last, same hue, so a
    ticker reads as part of its sleeve."""
    rgb = [int(color[k : k + 2], 16) for k in (1, 3, 5)]
    t = 0.0 if of <= 1 else -0.35 + 0.8 * n / (of - 1)
    mixed = [round(c * (1 + t)) if t < 0 else round(c + (255 - c) * t) for c in rgb]
    return "#" + "".join(f"{max(0, min(255, c)):02x}" for c in mixed)


def payload(
    returns,
    specs: Mapping[str, BookSpec],
    *,
    kind: str = "returns",
    holdings=None,
    holdings_book: Optional[str] = None,
    sleeves: Optional[Mapping[str, str]] = None,
    labels: Optional[Mapping[str, str]] = None,
    cash=None,
    freq: Optional[str] = None,
    holdings_view: Optional[str] = None,
) -> Dict[str, Any]:
    """The data the page embeds: daily growth per book (and cash), the indices the chart draws
    (``plot``, None = every day), and the holdings at the days they change (``at``): sleeve
    sums, each ticker, gross, net and the five largest. The browser steps holdings between
    change days."""
    import numpy as np
    import pandas as pd

    missing = [c for c in returns.columns if c not in specs]
    if missing:
        raise ValueError(f"no BookSpec for {missing}")
    growth = to_growth(returns, kind)
    if cash is not None:
        cash_growth = to_growth(
            cash.to_frame("cash") if hasattr(cash, "to_frame") else cash, "returns"
        )
        growth = growth.join(cash_growth, how="left")
        growth["cash"] = growth["cash"].ffill().fillna(1.0)
    pts = growth
    dates = [d.strftime("%Y-%m-%d") for d in pts.index]
    data: Dict[str, Any] = {
        "dates": dates,
        "freq": freq or "D",
        "plot": plot_index(pts.index, freq),
        "books": [
            {
                "key": k,
                "name": specs[k].name,
                "desc": specs[k].desc,
                "sharpe": sharpe_basis(specs[k], cash is not None),
                "y": _round(pts[k].tolist()),
                "line": {
                    "color": specs[k].color,
                    "dash": specs[k].dash,
                    "width": specs[k].width,
                },
                **({} if specs[k].vol_times == 1 else {"vt": specs[k].vol_times}),
            }
            for k in returns.columns
        ],
        "cash": _round(pts["cash"].tolist()) if cash is not None else None,
    }
    if holdings is not None:
        if holdings_book not in specs:
            raise ValueError("holdings need holdings_book, one of the books")
        h = (
            holdings.sort_index()
            .reindex(pd.DatetimeIndex(pts.index), method="ffill")
            .fillna(0.0)
            .round(6)
        )
        # Change points: the first day and every day a weight moves.
        moved = h.diff().abs().max(axis=1).fillna(1.0) > 1e-9
        moved.iloc[0] = True
        at = [int(k) for k in np.flatnonzero(moved.to_numpy())]
        h = h[moved.to_numpy()]
        known = etf_labels()
        sleeves = {**{t: v["sleeve"] for t, v in known.items()}, **dict(sleeves or {})}
        names = {**{t: v["label"] for t, v in known.items()}, **dict(labels or {})}
        unlabeled = [str(c) for c in h.columns if c not in names]
        if unlabeled:
            warnings.warn(
                f"no Chinese label for {', '.join(unlabeled)}: drawn under the code. Add it to "
                "knowledge/shared/etf_labels.yaml or pass labels=",
                stacklevel=3,
            )
        display = {c: f"{c} {names[c]}" if c in names else str(c) for c in h.columns}
        group = {
            c: sleeves.get(c, "other")
            if sleeves.get(c, "other") in SLEEVES
            else "other"
            for c in h.columns
        }
        layers, tickers = [], []
        for key, (label, color) in SLEEVES.items():
            cols = [c for c in h.columns if group[c] == key]
            if not cols:
                continue
            cols = sorted(cols, key=lambda c: -float(h[c].abs().mean()))
            layers.append(
                {
                    "name": sleeve_name(label, [names.get(c, str(c)) for c in cols]),
                    "color": color,
                    "y": _round(h[cols].sum(axis=1).tolist(), 5),
                }
            )
            for n, col in enumerate(cols):
                tickers.append(
                    {
                        "name": display[col],
                        "sleeve": label,
                        "color": shade(color, n, len(cols)),
                        "y": _round(h[col].tolist(), 5),
                    }
                )
        top = []
        for _, row in h.iterrows():
            big = (
                row[row.abs() > 0]
                .reindex(row.abs().sort_values(ascending=False).index)
                .head(5)
            )
            top.append(
                "、".join(
                    f"{display[t]} {v:.0f}%" for t, v in big.items() if abs(v) >= 0.5
                )
                or "无持仓"
            )
        data["holdings"] = {
            "book": specs[holdings_book].name,
            "layers": layers,
            "tickers": tickers,
            "gross": _round(h.abs().sum(axis=1).tolist(), 5),
            "net": _round(h.sum(axis=1).tolist(), 5),
            "top": top,
            "at": at,
            # One layer (a single sleeve, e.g. one module): the category view would be one block, so open by ETF.
            "view": holdings_view or ("ticker" if len(layers) == 1 else "sleeve"),
        }
    return data


_CORE_JS = r"""
var BookChartCore=(function(){
function startIndex(dates,s){var i=0;for(var j=0;j<dates.length;j++){if(dates[j]<s)i=j;else break;}return i;}
function days(a,b){return (Date.parse(b)-Date.parse(a))/864e5;}
function mean(a){return a.reduce(function(s,v){return s+v;},0)/a.length;}
function sd(a){var m=mean(a);return Math.sqrt(a.reduce(function(s,v){return s+(v-m)*(v-m);},0)/(a.length-1));}
/* a funded book that has not earned even cash for over 20 sessions has not started: its numbers begin where it does */
function born(y,cash,i,basis){var s=0;if(cash&&basis!=='excess')while(i+s+1<y.length&&y[i+s+1]===y[i])s++;return s>20&&i+s+2<y.length?s:0;}
function atVol(y,cash,i,basis,target,vt){var ex=[],g=[],j,c=cash&&basis!=='excess',s=born(y,cash,i,basis),i0=i+s;
  for(j=i0+1;j<y.length;j++)ex.push(y[j]/y[j-1]-1-(c?cash[j]/cash[j-1]-1:0));
  var v=sd(ex)*Math.sqrt(252)*(vt||1),k=v>1e-6?target/v:1;for(j=0;j<=i0;j++)g.push(1);
  for(j=i0+1;j<y.length;j++)g.push(g[j-1]*(1+k*ex[j-i0-1]));return {y:g,k:k,s:s};}
function stats(dates,y,cash,i,basis,vt){
  vt=vt||1;
  var x=dates.slice(i),g=y.slice(i).map(function(v){return v/y[i];}),n=g.length,yrs=days(x[0],x[n-1])/365.25,ppy=252;
  var r=[],pk=g[0],dd=0,j;for(j=1;j<n;j++){r.push(g[j]/g[j-1]-1);pk=Math.max(pk,g[j]);dd=Math.min(dd,g[j]/pk-1);}
  var cagr=Math.pow(g[n-1],1/yrs)-1,worst=Infinity,prev=g[0];
  for(j=0;j<n;j++){if(j===n-1||x[j+1].slice(0,7)!==x[j].slice(0,7)){worst=Math.min(worst,g[j]/prev-1);prev=g[j];}}
  var out={total:g[n-1]-1,cagr:cagr,vol:sd(r)*Math.sqrt(ppy)*vt,max_dd:dd,calmar:dd<0?cagr/-dd:NaN,worst_month:worst,ppy:ppy};
  var ex=r;if(cash&&basis!=='excess'){var c=cash.slice(i);ex=[];for(j=1;j<n;j++)ex.push(r[j-1]-(c[j]/c[j-1]-1));}
  out.sharpe=mean(ex)*ppy/(sd(ex)*Math.sqrt(ppy)*vt);out.sharpe_t=out.sharpe*Math.sqrt(yrs);
  return out;}
function rebased(y,i){return y.slice(i).map(function(v){return v==null?null:v/y[i];});}
function drawdown(g){var pk=-Infinity;return g.map(function(v){pk=Math.max(pk,v);return v/pk-1;});}
/* the typed start: year-month-day, a year or a year and month, kept between the first and last day; null if none */
function day(v,first,last){var m=String(v).trim().match(/^(\d{4})(?:[-\/. ]?(\d{1,2}))?(?:[-\/. ]?(\d{1,2}))?$/);if(!m)return null;
  var mo=+(m[2]||1),d=+(m[3]||1);if(mo<1||mo>12||d<1||d>31)return null;
  var s=m[1]+'-'+('0'+mo).slice(-2)+'-'+('0'+d).slice(-2);return s<first?first:s>last?last:s;}
/* the return of each calendar month above cash, from point i on (the first and the last may be part of a month) */
function months(dates,y,cash,i,basis){var c=cash&&basis!=='excess',out=[],g=1,j;
  for(j=i+1;j<y.length;j++){g*=y[j]/y[j-1]-(c?cash[j]/cash[j-1]-1:0);
    if(j===y.length-1||dates[j+1].slice(0,7)!==dates[j].slice(0,7)){out.push(g-1);g=1;}}return out;}
/* how much a moves when m moves by one: covariance over variance */
function slope(a,m){var x=mean(a),z=mean(m),c=0,v=0;for(var j=0;j<a.length;j++){c+=(a[j]-x)*(m[j]-z);v+=(m[j]-z)*(m[j]-z);}return c/v;}
/* the two betas of a line: as it is drawn against the real index; and both at the target volatility */
function betas(dates,b,cash,m,i,target,scaled){var s=i+born(b.y,cash,i,b.sharpe),real=months(dates,m,null,s,'excess');
  if(real.length<12)return [NaN,NaN];
  var up=months(dates,atVol(b.y,cash,i,b.sharpe,target,b.vt).y,null,s,'excess');
  return [slope(scaled?up:months(dates,b.y,cash,s,b.sharpe),real),slope(up,months(dates,atVol(m,null,s,'excess',target).y,null,s,'excess'))];}
return {startIndex:startIndex,stats:stats,born:born,atVol:atVol,rebased:rebased,drawdown:drawdown,day:day,months:months,slope:slope,betas:betas};})();
"""

_DRAW_JS = r"""
(function(){
var D=__DATA__,ID='__ID__',C=BookChartCore,NARROW=window.innerWidth<700;
var FONT={family:'-apple-system,"PingFang SC","Microsoft YaHei",sans-serif',size:13,color:'#191919'};
/* no upload button: plotly.js 4 shows one by default and licensed prices stay on this machine */
var CFG={responsive:true,displaylogo:false,showSendToCloud:false,displayModeBar:NARROW?false:'hover',modeBarButtonsToRemove:['lasso2d','select2d','autoScale2d']};
var H=!!D.holdings,K=!!D.compact,V=!!(D.same_vol&&D.same_vol.open),ONLY=!!(D.same_vol&&D.same_vol.only),TV=D.same_vol?(100*D.same_vol.target).toFixed(0)+'%':'';
function pct(v,d){if(v==null||isNaN(v))return '—';return (v>=0?'+':'')+(100*v).toFixed(d==null?1:d)+'%';}
var VIS={},HV=(D.holdings&&D.holdings.view)||'sleeve',HM='stack',S=D.dates[0],GD=document.getElementById(ID+'_fig'),HPOS=[];
/* a line the site added may start hidden; it is in the table only while it is drawn */
D.books.forEach(function(b){if(b.hide)VIS['b:'+b.key]='legendonly';});
function shown(b){return !b.ref||seen('b:'+b.key)===true;}
function listed(f){return D.books.map(f).filter(function(x,n){return shown(D.books[n]);});}
/* the two beta cells of a line, when the page carries the S&P 500 (D.market) */
var BH=D.market?['贝塔：真实标普','贝塔：同波动标普']:[];
function betaCells(b,i){if(!D.market)return [];
  return C.betas(D.dates,b,D.cash,D.market.y,i,D.same_vol?D.same_vol.target:0.1,V).map(function(v){return isFinite(v)?v.toFixed(2):'—';});}
if(H){var a=D.holdings.at,q=0;for(var k=0;k<D.dates.length;k++){while(q+1<a.length&&a[q+1]<=k)q++;HPOS.push(q);}}
function pick(i){var out=[i];if(!D.plot){for(var k=i+1;k<D.dates.length;k++)out.push(k);}else D.plot.forEach(function(k){if(k>i)out.push(k);});return out;}
function take(arr,ks){return ks.map(function(k){return arr[k];});}
function step(arr,ks){return ks.map(function(k){return arr[HPOS[k]];});}
function remember(){(GD.data||[]).forEach(function(t){if(t.meta)VIS[t.meta]=t.visible===undefined?true:t.visible;});}
function seen(k){return VIS[k]===undefined?true:VIS[k];}
function holdTraces(x,ks){var h=D.holdings,items=HV==='sleeve'?h.layers:h.tickers,out=[];
  items.forEach(function(it){var y=step(it.y,ks),key=HV+':'+it.name,lab=HV==='sleeve'?it.name:it.name+'（'+it.sleeve+'）';
    var base={x:x,name:it.name,meta:key,visible:seen(key),legend:'legend2',legendgroup:key,yaxis:'y3',mode:'lines',hovertemplate:lab+'：%{y:.1f}%<extra></extra>'};
    if(HM==='stack'){var pos=y.map(function(v){return v==null?null:Math.max(v,0);}),neg=y.map(function(v){return v==null?null:Math.min(v,0);});
      out.push(Object.assign({},base,{y:pos,stackgroup:'pos',line:{width:0.4,color:it.color},fillcolor:it.color}));
      if(neg.some(function(v){return v<0;}))out.push(Object.assign({},base,{y:neg,stackgroup:'neg',showlegend:false,line:{width:0.4,color:it.color},fillcolor:it.color,hovertemplate:lab+' 空头：%{y:.1f}%<extra></extra>'}));}
    else out.push(Object.assign({},base,{y:y,line:{width:1.6,color:it.color}}));});
  out.push({x:x,y:step(h.gross,ks),name:'总敞口',meta:'gross:'+HM,visible:VIS['gross:'+HM]===undefined?(HM==='stack'?true:'legendonly'):VIS['gross:'+HM],legend:'legend2',mode:'lines',line:{color:'#111',width:1.4},yaxis:'y3',customdata:step(h.top,ks),hovertemplate:'总敞口 %{y:.0f}%，最大五只 %{customdata}<extra></extra>'});
  return out;}
/* the compact table: what is asked first stands first; on a narrow screen a row per number, a column per book */
function shortTable(SH,i){
  /* a column too narrow for one line per book takes the phone's form: one line per number (tall_table) */
  var box=document.getElementById(ID+'_tab').clientWidth,TALL=NARROW||(box>0&&box<(D.tall_table||0));
  var head=['夏普','最大回撤','每年','每年波动','卡玛','最差月份','累计','t'].concat(BH),books=listed(function(b,n){
    var s0=C.born(b.y,D.cash,i,b.sharpe),q=C.stats(D.dates,SH[n].y,V?null:D.cash,i+s0,V?'excess':b.sharpe,b.vt);
    return {name:'<span class="bc-sw" style="background:'+b.line.color+'"></span>'+b.name+(s0?'（'+D.dates[i+s0+1]+' 才开始，数字从那天算）':''),
      cells:[isFinite(q.sharpe)?q.sharpe.toFixed(2)+(b.sharpe==='raw'?'*':''):'—',pct(q.max_dd),pct(q.cagr),(100*q.vol).toFixed(1)+'%',
        isNaN(q.calmar)?'—':q.calmar.toFixed(2),pct(q.worst_month),pct(q.total),isFinite(q.sharpe_t)?q.sharpe_t.toFixed(1):'—'].concat(betaCells(b,i))};});
  var rows=TALL?head.map(function(h,k){return [h.replace('：','：<wbr>').replace('波动标普','波动<wbr>标普')].concat(books.map(function(b){return b.cells[k];}));}):books.map(function(b){return [b.name].concat(b.cells);});
  /* there a model id stays whole and only the name after it takes a second line */
  var top=TALL?[''].concat(books.map(function(b){return b.name.replace(/(M-\d+)/,'<span class="bc-id">$1</span>');})):['账本'].concat(head);
  return '<table class="bc-table'+(TALL?' bc-tall':'')+'"><thead><tr>'+top.map(function(h){return '<th>'+h+'</th>';}).join('')+'</tr></thead><tbody>'
    +rows.map(function(r){return '<tr>'+r.map(function(c){return '<td>'+c+'</td>';}).join('')+'</tr>';}).join('')+'</tbody></table>';}
/* a table wider than its column says so and keeps its first column in view (a narrow phone, or many books) */
function goesOn(el){if(el&&el.classList)el.classList.toggle('bc-more',el.scrollWidth>el.clientWidth+1);}
function draw(s,kept){
  S=s;if(!kept)remember();
  var i=C.startIndex(D.dates,s),ks=pick(i),x=take(D.dates,ks),tr=[];
  var SH=D.books.map(function(b){return V?C.atVol(b.y,D.cash,i,b.sharpe,D.same_vol.target,b.vt):{y:b.y,k:1};});
  D.books.forEach(function(b,n){var gd=C.rebased(SH[n].y,i),ddd=C.drawdown(gd),k0=ks.map(function(k){return k-i;}),g=take(gd,k0),dd=take(ddd,k0),v=seen('b:'+b.key);
    tr.push({x:x,y:g,customdata:dd,name:b.name+(b.ref?'（仅作对照）':''),meta:'b:'+b.key,visible:v,legendgroup:b.key,mode:'lines',line:b.line,yaxis:'y',hovertemplate:b.name+'：%{y:.3f}　回撤 %{customdata:.1%}<extra></extra>'});
    tr.push({x:x,y:dd,name:b.name,meta:'b:'+b.key,visible:v,legendgroup:b.key,showlegend:false,mode:'lines',line:{color:b.line.color,dash:b.line.dash,width:Math.min(b.line.width,2)},yaxis:'y2',hoverinfo:'skip'});});
  if(H)tr=tr.concat(holdTraces(x,ks));
  var shapes=[],ann=[];
  (D.marks||[]).forEach(function(m){if(m[0]<=x[0])return;
    shapes.push({type:'line',x0:m[0],x1:m[0],xref:'x',yref:'paper',y0:0,y1:1,line:{color:'#d6455d',dash:'dash',width:1.4}});
    ann.push({x:m[0],xref:'x',yref:'paper',y:1.0,yanchor:'bottom',text:m[1],showarrow:false,xanchor:'left',font:{color:'#d6455d',size:13}});});
  if(H&&HM==='stack')shapes.push({type:'line',xref:'paper',x0:0,x1:1,yref:'y3',y0:100,y1:100,line:{color:'#999',dash:'dot',width:1}});
  var L={font:FONT,height:H?(NARROW?1000:840):(NARROW?600:640),margin:{l:NARROW?(K?38:46):62,r:H&&!NARROW?240:10,t:30,b:30},hovermode:'x unified',showlegend:!K||H,
    legend:{orientation:'h',x:0,y:H&&NARROW?-0.24:-0.06,yanchor:'top'},shapes:shapes,annotations:ann,
    xaxis:{anchor:H?'y3':'y2',hoverformat:'%Y-%m-%d',gridcolor:'#eee',showspikes:true,spikemode:'across',spikethickness:1,spikecolor:'#999'},
    yaxis:{domain:H?[0.52,1]:[0.36,1],title:{text:NARROW?'增长':(V?'超过现金的增长，波动都是 '+TV:'1 元的增长（起点 = 1）')},gridcolor:'#eee'},
    yaxis2:{domain:H?[0.30,0.48]:[0,0.31],title:{text:'回撤'},tickformat:'.0%',gridcolor:'#eee',rangemode:'tozero'}};
  if(H){L.yaxis3={domain:[0,0.26],title:{text:NARROW?'持仓':'持仓（% 资本）'},ticksuffix:'%',gridcolor:'#eee'};
    L.legend2=NARROW?{orientation:'h',x:0,y:-0.05,yanchor:'top',maxheight:0.16,title:{text:'持仓：'}}:{x:1.01,xanchor:'left',y:0.3,yanchor:'top',maxheight:0.36,title:{text:HV==='sleeve'?'持仓类别':'持仓基金'}};}
  if(K){ /* the page's own words name the panels and the lines, so a narrow screen keeps its width for the curves */
    [['yaxis',V?'1 元长成多少（超过现金的部分）':'1 元长成多少'],['yaxis2','从高点跌了多少']].forEach(function(p){L[p[0]].title={text:''};
      ann.push({xref:'paper',x:0,xanchor:'left',yref:'paper',y:L[p[0]].domain[1],yanchor:'bottom',text:p[1],showarrow:false,font:{size:13,color:'#5f5f5f'}});});
    if(NARROW){L.xaxis.ticklabelstandoff=6;L.margin.b=36;}} /* a phone: the first year stays clear of the lowest loss */
  Plotly.react(ID+'_fig',tr,L,CFG);
  var MU=document.getElementById(ID+'_mult');
  if(MU&&D.same_vol)MU.textContent=V?'每条线都调到一年 '+TV+' 波动，好坏才比得了。倍数：'+listed(function(b,n){return b.name+' ×'+SH[n].k.toFixed(2);}).join('；')+'。'
    :'现在是原样：每条线冒的险不一样大，线高不等于更好。一年波动：'+listed(function(b){return b.name+' '+(100*D.same_vol.target/C.atVol(b.y,D.cash,i,b.sharpe,D.same_vol.target,b.vt).k).toFixed(1)+'%';}).join('；')+'。';
  var SY=document.getElementById(ID+'_say');if(SY)SY.textContent=V?SY.getAttribute('data-on'):'现在是原样：每条线冒的险不一样大，线高不等于更好。';
  if(K){var TB=document.getElementById(ID+'_tab');TB.innerHTML=shortTable(SH,i);goesOn(TB);}else{
  var t='<table class="bc-table"><thead><tr><th>账本</th>'+(V&&!ONLY?'<th>放大倍数</th>':'')+'<th>累计</th><th>每年</th><th>每年波动</th><th>最大回撤</th><th>卡玛</th><th>最差月份</th><th>夏普</th><th>t</th>'+BH.map(function(h){return '<th>'+h+'</th>';}).join('')+'</tr></thead><tbody>';
  D.books.forEach(function(b,n){if(!shown(b))return;var s0=C.born(b.y,D.cash,i,b.sharpe),q=C.stats(D.dates,SH[n].y,V?null:D.cash,i+s0,V?'excess':b.sharpe,b.vt);
    t+='<tr><td><span class="bc-sw" style="background:'+b.line.color+'"></span>'+b.name+(s0?'（'+D.dates[i+s0+1]+' 才开始，数字从那天算）':'')+'</td>'+(V&&!ONLY?'<td>×'+SH[n].k.toFixed(2)+'</td>':'')+'<td>'+pct(q.total)+'</td><td>'+pct(q.cagr)+'</td><td>'+(100*q.vol).toFixed(1)+'%</td><td>'+pct(q.max_dd)+'</td><td>'+(isNaN(q.calmar)?'—':q.calmar.toFixed(2))+'</td><td>'+pct(q.worst_month)+'</td><td>'+(isFinite(q.sharpe)?q.sharpe.toFixed(2)+(b.sharpe==='raw'?'*':''):'—')+'</td><td>'+(isFinite(q.sharpe_t)?q.sharpe_t.toFixed(1):'—')+'</td>'+betaCells(b,i).map(function(c){return '<td>'+c+'</td>';}).join('')+'</tr>';});
  document.getElementById(ID+'_tab').innerHTML=t+'</tbody></table>';}
  document.getElementById(ID+'_from').textContent=x[0];
  document.getElementById(ID+'_start').value=s<D.dates[0]?D.dates[0]:s;}
function press(attr,val){document.querySelectorAll('#'+ID+' button['+attr+']').forEach(function(b){b.classList.toggle('bc-on',b.getAttribute(attr)===val);});}
if(H){document.querySelectorAll('#'+ID+' button[data-hv]').forEach(function(b){b.addEventListener('click',function(){HV=b.getAttribute('data-hv');press('data-hv',HV);draw(S);});});
  document.querySelectorAll('#'+ID+' button[data-hm]').forEach(function(b){b.addEventListener('click',function(){HM=b.getAttribute('data-hm');press('data-hm',HM);draw(S);});});
  document.querySelectorAll('#'+ID+' button[data-ha]').forEach(function(b){b.addEventListener('click',function(){remember();var v=b.getAttribute('data-ha')==='show'?true:'legendonly',h=D.holdings;
    (HV==='sleeve'?h.layers:h.tickers).forEach(function(it){VIS[HV+':'+it.name]=v;});draw(S,true);});});}
document.querySelectorAll('#'+ID+' button[data-v]').forEach(function(b){b.addEventListener('click',function(){V=b.getAttribute('data-v')==='1';press('data-v',V?'1':'0');draw(S);});});
document.getElementById(ID+'_start').addEventListener('change',function(e){var t=e.target.value.trim(),s=t?C.day(t,D.dates[0],D.dates[D.dates.length-1]):D.dates[0];
  if(s===null)e.target.value=S;else draw(s);});
document.querySelectorAll('#'+ID+' button[data-s]').forEach(function(b){b.addEventListener('click',function(){draw(b.getAttribute('data-s'));});});
draw(D.dates[0]);
/* a table drawn inside a closed fold is measured again when the fold opens, and on every change of the width */
if(K&&window.ResizeObserver){var TBOX=document.getElementById(ID+'_tab');new ResizeObserver(function(){requestAnimationFrame(function(){goesOn(TBOX);});}).observe(TBOX);}
/* a click in the legend shows or hides an added line: the table follows */
if(typeof GD.on==='function'&&D.books.some(function(b){return b.ref;}))GD.on('plotly_restyle',function(){draw(S);});__LINES__})();
"""

#: The names over a compact chart without holdings are its legend: a click hides a book in both panels, another brings it
#: back, and hiding the last one shows all. ``draw(S,true)`` keeps ``VIS``, which the other controls read from the figure.
_LINES_JS = r"""
var KEYS=Array.prototype.slice.call(document.querySelectorAll('#'+ID+' button[data-line]'));
function lineOf(b){return b.getAttribute('data-line');}
KEYS.forEach(function(b){b.addEventListener('click',function(){var k=lineOf(b);VIS[k]=seen(k)===true?'legendonly':true;
  if(KEYS.every(function(o){return seen(lineOf(o))!==true;}))KEYS.forEach(function(o){VIS[lineOf(o)]=true;});
  draw(S,true);
  KEYS.forEach(function(o){var on=seen(lineOf(o))===true;o.setAttribute('aria-pressed',on?'true':'false');o.classList.toggle('bc-off',!on);});});});
"""

_STYLE = """<style>
.bc-ctl{margin:6px 0 4px;font-size:13.5px;line-height:2}.bc-ctl input{font-size:13.5px}
.bc-ctl button{font-size:13px;margin:0 4px 0 0;padding:2px 8px;border:1px solid #c8c8c8;border-radius:4px;background:#fafafa}
.bc-ctl button.bc-on{background:#1f5fbf;color:#fff;border-color:#1f5fbf}
.bc-table{border-collapse:collapse;width:100%;font-size:13.5px}.bc-table th,.bc-table td{border-bottom:1px solid #e3e3e3;padding:5px 7px;text-align:right}
.bc-table th{white-space:normal;vertical-align:bottom}.bc-table th:first-child,.bc-table td:first-child{text-align:left}.bc-sw{display:inline-block;width:10px;height:10px;margin-right:6px;border-radius:2px}
.bc-key{display:flex;flex-wrap:wrap;gap:2px 16px;font-size:13px;margin:4px 0}.bc-how{margin:8px 0;font-size:13px}.bc-how summary{cursor:pointer;color:#5f5f5f}
.bc-scroll{overflow-x:auto}.bc-cap{font-weight:600;margin:16px 0 4px;overflow-wrap:break-word}.bc-note{color:#5f5f5f;font-size:13px}
</style>"""

#: Only for a chart whose names are buttons (:func:`_names_hide`), so every other chart keeps its bytes.
_LINE_STYLE = """<style>
.bc-key .bc-item{min-width:0;overflow-wrap:anywhere}
.bc-key button.bc-line{font:inherit;color:inherit;background:none;border:1px solid transparent;border-radius:4px;margin:0;padding:2px 6px;min-height:28px;max-width:100%;text-align:left;cursor:pointer}
.bc-key button.bc-line:hover{border-color:#8c8c8c}
.bc-key button.bc-line:focus-visible{outline:2px solid #1f5fbf;outline-offset:1px}
.bc-key button.bc-line.bc-off{opacity:.45;text-decoration:line-through}
.bc-key>.bc-note{align-self:center}
@media (max-width:760px){.bc-key .bc-item button.bc-line{min-height:40px}}
</style>"""

#: Only for the compact chart (a card's page and /basket of the home page). On a narrow column its table turns round (one
#: line per number): a column per book stays narrow, a number stays whole and a name takes more than one line. Where the
#: books still do not fit, the first column stays in view and a line says that the table goes on.
_COMPACT_STYLE = """<style>
.bc-table.bc-tall{font-size:13px}
div.bc-scroll>table.bc-table.bc-tall th,div.bc-scroll>table.bc-table.bc-tall td{padding:5px 2px}
.bc-scroll .bc-table.bc-tall th{word-break:normal}.bc-table.bc-tall td{white-space:nowrap}
.bc-table.bc-tall td:first-child{white-space:normal;word-break:keep-all}
.bc-table.bc-tall th .bc-sw{display:block;margin:0 0 2px auto}.bc-table.bc-tall .bc-id{white-space:nowrap}
.bc-scroll.bc-more::before{content:'表比屏幕宽：左右滑动看后面几列';display:block;position:sticky;left:0;font-size:13px;color:#5f5f5f;margin:0 0 4px}
.bc-scroll.bc-more .bc-table tr>:first-child{position:sticky;left:0;z-index:1;background:var(--desk-sheet,#fff);box-shadow:4px 0 5px -4px rgba(0,0,0,.3)}
@media (max-width:760px){.bc-ctl button,.bc-ctl input{min-height:40px}}
</style>"""

_FREQ_WORDS = {
    "W-FRI": "每周最后一个交易日",
    "W": "每周最后一个交易日",
    "ME": "每月最后一个交易日",
    "M": "每月最后一个交易日",
}


def not_started(y) -> int:
    """How many first sessions a funded book stood still, when over 20: it earned not even cash, so it did not exist yet
    (a fund launched later than the chart). Mirrors the page's JS (``born``)."""
    import numpy as np

    y = np.asarray(y, dtype=float)
    moved = np.flatnonzero(y != y[0])
    still = int(moved[0]) - 1 if len(moved) else 0
    return still if 20 < still < len(y) - 2 else 0


def book_multiples(data: Mapping[str, Any], start: int = 0) -> Dict[str, float]:
    """The multiple of each embedded book that brings it to the target volatility from point ``start`` on. Mirrors the
    page's JS (``atVol``)."""
    import numpy as np

    out = {}
    for b in data["books"]:
        y = np.asarray(b["y"], dtype=float)[start:]
        r = y[1:] / y[:-1] - 1
        if data.get("cash") and b.get("sharpe") != "excess":
            c = np.asarray(data["cash"], dtype=float)[start:]
            r = (r - (c[1:] / c[:-1] - 1))[not_started(y) :]
        vol = float(r.std(ddof=1) * np.sqrt(TRADING_DAYS)) * b.get("vt", 1.0)
        out[b["name"]] = TARGET_VOL / vol if vol > 1e-6 else 1.0
    return out


def multiples_line(multiples: Mapping[str, float], opened: bool = True) -> str:
    """The words under the figure: each line's multiple at the same volatility, or its own volatility as saved."""
    if opened:
        return (
            f"每条线都调到一年 {TARGET_VOL:.0%} 波动，好坏才比得了。倍数："
            + "；".join(f"{n} ×{k:.2f}" for n, k in multiples.items())
            + "。"
        )
    return (
        "现在是原样：每条线冒的险不一样大，线高不等于更好。一年波动："
        + "；".join(f"{n} {TARGET_VOL / k:.1%}" for n, k in multiples.items())
        + "。"
    )


def volatility_control(opened: bool, holdings: bool = False, words: bool = True) -> str:
    """The switch 同样 10% 波动 / 原样 of a chart; ``words=False`` leaves its explanation to the page."""
    on, off = ' class="bc-on"', ""
    buttons = (
        f'<div class="bc-ctl">怎么比：<button type="button" data-v="1"{on if opened else off}>同样 {TARGET_VOL:.0%} 波动</button>'
        f'<button type="button" data-v="0"{off if opened else on}>原样</button>'
    )
    if not words:
        return buttons + "</div>"
    return (
        buttons + '<span class="bc-note">　'
        f"“同样波动”把每本账超过现金的日收益乘一个固定倍数（见表），让从起点算的年波动都是 {TARGET_VOL:.0%}：冒的险一样大，线越陡夏普越高。"
        "借钱按国库券利率，没加别的融资成本。“原样”是保存的收益本身。"
        + ("持仓图始终是原来的仓位。" if holdings else "")
        + "</span></div>"
    )


def method_line(
    books: Sequence[Tuple[str, str]],
    cash_name: str,
    excess_name: str = EXCESS_WORDS,
    mixed: Sequence[str] = (),
    mixed_how: str = BookSpec.vol_how,
) -> str:
    """The note under the table: how each number is computed. ``books`` are (name, Sharpe basis) pairs; ``mixed`` names
    those with a :attr:`BookSpec.vol_times`, ``mixed_how`` is their :attr:`BookSpec.vol_how`.
    """
    clocks = (
        f"；{'、'.join(mixed)}里的几本账每天收在不同的时刻，它的年波动{mixed_how}（折算的倍数取自整段，改了起点就是近似），"
        "夏普和 t 也用这个波动"
        if mixed
        else ""
    )
    return (
        '<p class="bc-note">按日算：每年 = 年化复合收益（按日历年）；每年波动 = 日收益的标准差 × √252；最大回撤按每日收盘；'
        "卡玛 = 每年收益除以最大回撤；最差月份 = 每个自然月内的日收益连乘（第一个月从起点算）"
        + _html.escape(sharpe_words(books, cash_name, excess_name) + clocks)
        + ("；带 * 的夏普未扣现金" if any(b == "raw" for _, b in books) else "")
        + "。</p>"
    )


def _names_hide(data: Mapping[str, Any]) -> bool:
    """A compact chart without holdings has no Plotly legend; with two books or more its names hide and show them."""
    return bool(
        data.get("compact") and not data.get("holdings") and len(data["books"]) > 1
    )


def _line_key(data: Mapping[str, Any]) -> str:
    """The lines of a compact chart, named in ordinary text. Where the names hide lines, the part before 「：」 is a button."""
    hide, out, unseen = _names_hide(data), [], False
    for b in data["books"]:
        dash = {"solid": "solid", "dot": "dotted"}.get(b["line"]["dash"], "dashed")
        swatch = (
            '<i style="display:inline-block;width:18px;vertical-align:4px;margin-right:6px;border-top:2px '
            f'{dash} {_html.escape(b["line"]["color"])}"></i>'
        )
        tag = "（仅作对照）" if b.get("ref") else ""
        if not hide:
            out.append(f"<span>{swatch}{_html.escape(b['name'] + tag)}</span>")
            continue
        name, colon, rest = b["name"].partition("：")
        look = "bc-line bc-ref" if b.get("ref") else "bc-line"
        off = bool(b.get("hide"))
        unseen = unseen or off
        out.append(
            f'<span class="bc-item"><button type="button" class="{look}{" bc-off" if off else ""}" '
            f'data-line="b:{_html.escape(b["key"])}" aria-pressed="{"false" if off else "true"}">'
            f"{swatch}{_html.escape(name + tag)}</button>{_html.escape(colon + rest)}</span>"
        )
    if hide:
        hint = "点名字显示或藏起一条线，灰色的现在没画。" if unseen else "点名字可以藏起一条线，再点一下放回来。"
        out.append(f'<span class="bc-note">{hint}</span>')
    return "".join(out)


def chart_script(data: Mapping[str, Any], element_id: str) -> str:
    """The fragment's script: the numbers and the drawing code."""
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace(
        "</", "<\\/"
    )
    draw = _DRAW_JS.replace("__LINES__", _LINES_JS if _names_hide(data) else "")
    draw = draw.replace("__DATA__", blob).replace("__ID__", element_id)
    return f"<script>{_CORE_JS}{draw}</script>"


def not_a_contest_attr(why: str) -> str:
    """The honest exception: a chart whose lines are not compared with one another, and why."""
    if len(why.strip()) < 6:
        raise ValueError(
            "a chart that is no contest says why, in one plain Chinese sentence"
        )
    return (
        f'data-same-vol="not-a-contest" data-same-vol-why="{_html.escape(why.strip())}"'
    )


def book_chart(
    returns,
    specs: Mapping[str, BookSpec],
    *,
    kind: str = "returns",
    holdings=None,
    holdings_book: Optional[str] = None,
    sleeves: Optional[Mapping[str, str]] = None,
    labels: Optional[Mapping[str, str]] = None,
    marks: Sequence[Tuple[str, str]] = (),
    presets: Optional[Sequence[Tuple[str, str]]] = None,
    cash=None,
    cash_name: str = "3 个月国库券（DTB3，按发布日）",
    excess_name: str = EXCESS_WORDS,
    freq: Optional[str] = None,
    holdings_view: Optional[str] = None,
    same_vol: Optional[str] = None,
    not_a_contest: str = "",
    element_id: str = "bc1",
    fig_label: str = "图 1",
    table_label: str = "表 1",
    caption: str = "",
    include_style: bool = True,
    compact: bool = False,
    tall_table: int = 0,
) -> str:
    """The HTML fragment: start-date control, the figure (three panels, two without holdings) and the table under it.

    ``returns``: date x book, daily simple returns (``kind="returns"``) or levels
    (``kind="growth"``); one :class:`BookSpec` per column. ``holdings``: date x ETF in % of
    capital for ``holdings_book``. Each ETF's Chinese label and sleeve come from
    ``etf_labels.yaml`` (the research universe); ``labels`` and ``sleeves`` add or override
    (sleeve one of :data:`SLEEVES`, unknown: other). An ETF without a label is drawn under its
    code with a warning. ``marks``: (date, label) vertical lines. ``presets``: (button label, date); by
    default 全程 and one button per mark. ``cash``: daily cash returns, which the table's Sharpe
    subtracts from every book not marked ``BookSpec(excess=True)``; ``cash_name`` names it in the
    method line. Without cash a total-return book's Sharpe is over nothing and carries a *.
    ``holdings_view``: the holdings view the chart opens in, "sleeve" (按类别) or "ticker" (按基金); by default
    按类别, or 按基金 when the holdings fill one sleeve only (then the switch is hidden: one block says nothing).
    ``same_vol`` (G275, G276): by default the chart opens at the same 10% volatility whenever it can: two books or more, and
    ``cash`` unless all are ``excess=True``. "open" insists on it (an error when it cannot), "switch" opens on 原样 and "off"
    leaves the switch out (the page check refuses both on a page of 2026-12-23 or later), "not-a-contest" is for lines
    nobody compares and needs ``not_a_contest``, the reason in one plain Chinese sentence. "only" (G278) is "open" without
    原样 and without the multiples, for curves handed in at that volatility already: there is no saved return to go back
    to, and every line, one alone too, is still brought to it again from the start date chosen.
    ``excess_name``: why nothing is subtracted from the ``excess=True`` books, in the method line.
    ``compact`` (G284, the card page of the research home page): above the figure only the start and the volatility buttons,
    under it one sentence; the multiples and the definitions fold under 「这些数怎么算的」; the lines are named in ordinary
    text, the panels in a heading each, and on a phone the table has a row per number. With two books or more and no
    holdings each name is a button that hides its line in both panels and brings it back. ``tall_table``: with
    ``compact``, a column narrower than this many pixels takes that phone form of the table too (0: the window decides).
    Plotly.js is not included: put :func:`plotly_script` once in the page.
    """
    if same_vol not in (None, "switch", "open", "only", "off", "not-a-contest"):
        raise ValueError(
            "same_vol is 'open', 'only', 'switch', 'off' or 'not-a-contest'"
        )
    if holdings_view not in (None, "sleeve", "ticker"):
        raise ValueError("holdings_view is 'sleeve' (按类别) or 'ticker' (按基金)")
    if not re.fullmatch(r"[A-Za-z][\w-]*", element_id):
        raise ValueError("element_id must be a plain HTML id")
    data = payload(
        returns,
        specs,
        kind=kind,
        holdings=holdings,
        holdings_book=holdings_book,
        sleeves=sleeves,
        labels=labels,
        cash=cash,
        freq=freq,
        holdings_view=holdings_view,
    )
    data["marks"] = [[str(d)[:10], label] for d, label in marks]
    bare = [b["name"] for b in data["books"] if b["sharpe"] == "raw"]
    only = same_vol == "only"
    can = (
        same_vol not in ("off", "not-a-contest")
        and (only or len(data["books"]) > 1)
        and not bare
    )
    opened = can and same_vol in (None, "open", "only")
    if same_vol in ("open", "only") and not can:
        raise ValueError(
            f"same_vol={same_vol!r} needs {'' if only else 'two books or more, and '}cash= unless every book is excess=True"
        )
    data["same_vol"] = (
        {"target": TARGET_VOL, "open": opened, **({"only": True} if only else {})}
        if can
        else None
    )
    if compact:
        data["compact"] = True
        if tall_table:
            data["tall_table"] = tall_table
    first, last = data["dates"][0], data["dates"][-1]
    # text, not a date field: a date field is drawn in the browser's own order (month first), and this reads year first
    start_box = (
        f'<input type="text" id="{element_id}_start" value="{first}" size="11" maxlength="10" '
        'placeholder="年-月-日" aria-label="起点（年-月-日）">'
    )
    if presets is None:
        presets = [("全程", first)] + [
            (f"从 {str(d)[:10]} 起（{label.strip(' →←')}）", str(d)[:10])
            for d, label in marks
        ]
    buttons = " ".join(
        f'<button type="button" data-s="{_html.escape(str(d)[:10])}">{_html.escape(label)}</button>'
        for label, d in presets
    )
    if data["plot"] is None:
        when = "图上每个交易日一个点"
    else:
        every = _FREQ_WORDS.get(data["freq"], f"按 {data['freq']} 取的日子")
        when = f"图上只画{every}的点（回撤线也是），所以图上看不到期间的最低点；下表的数字仍按每个交易日算"
    hold = ""
    one = holdings is not None and len(data["holdings"]["layers"]) == 1
    by_etf = holdings is not None and data["holdings"]["view"] == "ticker"
    on, off = ' class="bc-on"', ""
    if holdings is not None:
        views = "按基金" if one else "可按类别或按基金"
        hold = f"；下：{_html.escape(data['holdings']['book'])}的持仓（% 资本），{views}、叠加或分开看，颜色同类同色系；黑线是总敞口（超过 100% 即加杠杆），悬停看最大的五只 ETF"
    hold_ctl = ""
    if holdings is not None:
        hold_ctl = (
            '<div class="bc-ctl">持仓图：'
            + (
                ""
                if one
                else f'<button type="button" data-hv="sleeve"{off if by_etf else on}>按类别</button>'
                f'<button type="button" data-hv="ticker"{on if by_etf else off}>按基金</button>　'
            )
            + '<button type="button" data-hm="stack" class="bc-on">叠加</button><button type="button" data-hm="lines">分开</button>　'
            '<button type="button" data-ha="show">全部显示</button><button type="button" data-ha="hide">全部隐藏</button>'
            '<span class="bc-note">　点持仓图例显示或隐藏一项，双击只看这一项；“分开”把每项画成自己的线，好比较轮动（总敞口线在“分开”里默认隐藏，点图例可打开）。</span></div>'
        )
    vol_ctl, mult = "", ""
    if can and not only:
        vol_ctl = volatility_control(opened, holdings is not None, words=not compact)
        words = _html.escape(multiples_line(book_multiples(data), opened))
        mult = f'<p class="bc-note" id="{element_id}_mult">{words}</p>\n'
    elif same_vol == "not-a-contest":
        mult = f'<p class="bc-note">这几条线不比高低：{_html.escape(not_a_contest)}</p>\n'
    elif not can and same_vol != "off" and len(data["books"]) > 1:
        vol_ctl = '<p class="bc-note">没给现金利率，所以这张图不能换成同样波动来比。</p>'
    state = (
        not_a_contest_attr(not_a_contest)
        if same_vol == "not-a-contest"
        else f'data-same-vol="{"open" if opened else "switch" if can else "none"}"'
    )
    hows = {s.vol_how for s in specs.values() if s.vol_times != 1}
    if len(hows) > 1:
        raise ValueError(
            f"one chart, one way of measuring the volatility: {sorted(hows)}"
        )
    notes = method_line(
        [(b["name"], b["sharpe"]) for b in data["books"]],
        cash_name,
        excess_name,
        [b["name"].split("：")[0] for b in data["books"] if "vt" in b],
        *hows,
    )
    panels, second = ("三块图", "中") if holdings is not None else ("两块图", "下")
    where = f"{panels}和下面的表都从所选起点重算：增长在起点记为 1 元，回撤从起点算起。"
    drawn = (
        f"上：每本账 1 元的增长（线性刻度）；{second}：从最高点跌下来多少{hold}。{when}；"
        "起点取所选日期之前的最后一个交易日，从它的收盘记为 1。"
    )
    if compact:
        who = {1: "这条线", 2: "两条线都"}.get(len(data["books"]), "每条线都")
        said = (
            f"{who}放大或缩小到一年 {TARGET_VOL:.0%} 波动，"
            f"{'冒的险一样，' * (len(data['books']) > 1)}越陡越好。"
            if can
            else ""
        )
        how = (
            volatility_control(opened, holdings is not None)
            .split('<span class="bc-note">　', 1)[1]
            .removesuffix("</span></div>")
            if can and not only
            else ""
        )
        line_style = _LINE_STYLE if _names_hide(data) else ""
        return f"""{_STYLE + _COMPACT_STYLE if include_style else ''}{line_style}<div id="{element_id}" class="book-chart" {MARKER} {state}>
<p class="bc-cap">{_html.escape(fig_label)}　{_html.escape(caption)}</p>
<div class="bc-ctl">起点：{start_box} {buttons}</div>
{vol_ctl}{hold_ctl}<div class="bc-key">{_line_key(data)}</div><div id="{element_id}_fig"></div>
{f'<p class="bc-note" id="{element_id}_say" data-on="{said}">{said}</p>' if said else ''}
<p class="bc-cap">{_html.escape(table_label)}　{_html.escape(fig_label)} 里每本账的数字，从 <span id="{element_id}_from"></span> 到 {last}（跟着起点变）</p>
<div class="bc-scroll" id="{element_id}_tab"></div>
<details class="bc-how"><summary>这些数怎么算的</summary>
{mult}<p class="bc-note">{where}{drawn}</p>
{f'<p class="bc-note">{how}</p>' if how else ''}
{notes}</details>
{chart_script(data, element_id)}</div>"""
    return f"""{_STYLE if include_style else ''}<div id="{element_id}" class="book-chart" {MARKER} {state}>
<p class="bc-cap">{_html.escape(fig_label)}　{_html.escape(caption)}</p>
<div class="bc-ctl">起点：{start_box} {buttons}
<span class="bc-note">　{where}</span></div>
{vol_ctl}{hold_ctl}<div id="{element_id}_fig"></div>
{mult}<p class="bc-note">{drawn}</p>
<p class="bc-cap">{_html.escape(table_label)}　{_html.escape(fig_label)} 里每本账的数字，从 <span id="{element_id}_from"></span> 到 {last}（跟着起点变）</p>
<div class="bc-scroll" id="{element_id}_tab"></div>
{notes}
{chart_script(data, element_id)}</div>"""


def books_table(
    specs: Mapping[str, BookSpec],
    label: str = "表 1",
    extra_columns: Sequence[str] = (),
) -> str:
    """The "每本账是什么" table: name, how it is built, what it holds, how it differs from the
    main book, and any ``extra`` columns named in ``extra_columns``."""
    head = ["账本", "怎么构建", "持有什么", "和主账的区别", *extra_columns]
    rows = []
    for spec in specs.values():
        cells = [
            spec.name + ("（主账）" if spec.main else ""),
            spec.desc,
            spec.holds,
            spec.differs,
        ]
        cells += [spec.extra.get(c, "") for c in extra_columns]
        swatch = (
            f'<span class="bc-sw" style="background:{_html.escape(spec.color)}"></span>'
        )
        rows.append(
            "<tr>"
            + "".join(
                f"<td>{swatch if j == 0 else ''}{_html.escape(c)}</td>"
                for j, c in enumerate(cells)
            )
            + "</tr>"
        )
    th = "".join(f"<th>{_html.escape(h)}</th>" for h in head)
    return (
        f'<p class="bc-cap">{_html.escape(label)}　每本账是什么</p><div class="bc-scroll">'
        f'<table class="bc-table bc-what"><thead><tr>{th}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
    )


# --------------------------------------------------------------------------- the check

#: Words of a growth or cumulative-return axis or line. English counts only as phrases, so an
#: event label such as "growth scare" does not; "占净值" (a share of capital) does not either.
_GROWTH_WORDS = re.compile(
    r"增长|累计|(?<!占)净值|1\s*元|growth of|cumulative|equity curve|wealth",
    re.IGNORECASE,
)
#: Chart titles, axis titles and trace names (``title: "..."``, ``title: {text: "..."}``,
#: ``name: "..."``), in JSON or plain JS. Annotations and hover text are not read.
_LABELS = re.compile(
    r"""["']?(?:title|name)["']?\s*:\s*(?:\{\s*["']?text["']?\s*:\s*)?(["'])((?:(?!\1).){0,200})\1""",
    re.DOTALL,
)
_UNI = re.compile(r"\\u([0-9a-fA-F]{4})")


def _plotly_page(text: str) -> bool:
    return (
        "Plotly.newPlot" in text or "Plotly.react" in text or "plotly-graph-div" in text
    )


def growth_labels(text: str) -> List[str]:
    """Axis titles and trace names on a page that read as a growth / cumulative-return chart."""
    text = _UNI.sub(lambda m: chr(int(m.group(1), 16)), text)
    return sorted(
        {m.group(2) for m in _LABELS.finditer(text) if _GROWTH_WORDS.search(m.group(2))}
    )


def curve_names(text: str) -> List[str]:
    """The book names a book_chart page embeds."""
    return [
        json.loads(f'"{n}"')
        for n in re.findall(
            r'\{"key":"(?:[^"\\]|\\.)*","name":"((?:[^"\\]|\\.)*)"', text
        )
    ]


_DATED = re.compile(r"^(\d{4}-\d{2}-\d{2})_")


def page_date(path: Path) -> str:
    """The date in a page's file name, else in the nearest dated folder above it, else ""."""
    for part in [Path(path).name, *(q.name for q in Path(path).parents)]:
        m = _DATED.match(part)
        if m:
            return m.group(1)
    return ""


def check_page(path: Path) -> Optional[str]:
    """None if the page is fine, else why it is refused."""
    text = path.read_text(encoding="utf-8", errors="replace")
    found = MARKER_RE.search(text)
    if page_date(path) >= SAME_VOL_FROM:
        from knowledge.shared.same_vol import unequal_charts

        late = unequal_charts(text)
        if late:
            return (
                'a growth chart that compares lines without the same volatility (data-same-vol="open", G276): '
                + "; ".join(late[:3])
            )
    if found:
        if int(found.group(1)) < 2:
            return "a book_chart table without Sharpe (built before v2, G154)"
        bad = [n for n in curve_names(text) if model_problem(n)]
        if bad:
            return f"curves without a model id from the lineage registry ({', '.join(repr(b[:40]) for b in bad[:3])})"
        return None
    if not _plotly_page(text):
        return None
    hits = growth_labels(text)
    if not hits:
        return None
    return f"growth chart without knowledge.shared.book_chart ({', '.join(repr(h[:40]) for h in hits[:3])})"


def renamed_unchanged(path: Path, root: Optional[Path] = None) -> bool:
    """True for a page older than today's rules that was only renamed (G246): ``report_names.yaml`` lists it under
    ``unchanged`` with its SHA-256, and its bytes are still those. A changed page is checked like a new one.
    """
    import hashlib

    import yaml

    root = root or Path(__file__).resolve().parents[2]
    table = root / "alpha_research/research/report_names.yaml"
    try:
        rel = Path(path).resolve().relative_to(root.resolve()).as_posix()
        listed = yaml.safe_load(table.read_text(encoding="utf-8")).get("unchanged", {})
        return listed.get(rel) == hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except (ValueError, OSError, AttributeError, yaml.YAMLError):
        return False


def check(paths: Iterable[str]) -> int:
    bad = 0
    for p in paths:
        path = Path(p)
        if path.suffix.lower() not in (".html", ".htm") or not path.exists():
            continue
        if renamed_unchanged(path):
            continue
        why = check_page(path)
        if why:
            bad += 1
            fix = (
                "Name each curve by its registry id (python -m alpha_research.lineage list)"
                if "lineage" in why
                else "Rebuild the page with the current knowledge.shared.book_chart"
                if "before v2" in why
                else "Run python -m knowledge.shared.same_vol apply on it, or `leave --why` when the lines are no contest"
                if "same volatility" in why
                else "Draw it with book_chart (growth, drawdown, holdings, start date)"
            )
            print(f"{p}: {why}. {fix}.")
        from alpha_research.research_pack.home.mdhtml import is_copy_of_sibling
        from knowledge.shared.notation import problems as notation_problems

        # A page made word for word from the Markdown beside it (G224) is that Markdown's format, not a new page.
        note = (
            None
            if is_copy_of_sibling(path)
            else notation_problems(path.read_text(encoding="utf-8", errors="replace"))
        )
        if note:
            bad += 1
            print(
                f"{p}: {note}. Explain each symbol with knowledge.shared.notation.notation_table "
                "(符号 | 读法 | 意思（白话） | 单位 | 例子（真实数据）)."
            )
    return 1 if bad else 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m knowledge.shared.book_chart")
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser(
        "check",
        help="refuse pages with a growth chart that does not use book_chart, or math without a notation table",
    )
    c.add_argument("html", nargs="*")
    args = parser.parse_args(argv)
    return check(args.html)


if __name__ == "__main__":
    sys.exit(main())
