"""``/closeup`` (G309): what one strategy held and earned in recessions, storms, share falls and the months when
shares, Treasuries and the dollar all lost.

Display only. It reads the saved daily series and holdings that the strategy basket already offers
(:meth:`basket.Desk.cards`) and the local lake; no strategy is run again and nothing is written. The stretches are those
of :mod:`alpha_research.portfolio.bad_times`, the holdings those of :mod:`alpha_research.portfolio.held` (a book has
them only when they give its saved days back to 1e-9), and the picture of the average is the one of ``/returns``.
Every number is worked out when the page is served, so none stands in this file. The page is for this computer only:
the friends' edition never asks the server, and no date or level of VIX is written anywhere but on the served page.

Everything on the page is above cash, after costs, to :data:`alpha_research.portfolio.basket.END`, and at 10% volatility
by one multiple a series over the strategy's own days.
"""

from __future__ import annotations

import html
import threading
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import parse_qs

import pandas as pd
import yaml

from alpha_research.backtests.stats.spanning import spanning_alpha
from alpha_research.portfolio import bad_times as bt
from alpha_research.portfolio import basket as bk
from alpha_research.portfolio import basket_periods as bp
from alpha_research.portfolio import held as hd
from alpha_research.portfolio import return_shape as rs
from alpha_research.research_pack.home import basket, curves, page, shapes, state, words
from knowledge.shared import page_look
from knowledge.shared.book_chart import drawdown, to_growth, to_volatility

LIST = Path(__file__).with_name("closeup.yaml")
TITLE = "细看：坏日子里它拿着什么、赚亏多少"
OLD = "M-010"  # the old base book's key on the basket's desk
SIMPLE = ("sixty_forty", "equal_shares")
#: 60/40 as in M-001 of the lineage registry, set back every day
MIXED = {"SPY": 0.6, "IEF": 0.4}
SHOWN = 6  # up to this many holdings are all named
LEADERS = 3  # beyond it, this many that earned and this many that lost
NOTHING = 5e-4  # a holding's part this close to 0 is not named
FLAT_TOTAL = 0.005  # a total this close to 0 is neither a gain nor a loss: half a point
CLOSE = 0.03  # two totals this close are 差不多: 3 points, said on the page
#: the funds of Treasury bills: a move from one of them to another is no move
BILLS = "短债基金"
esc = html.escape

#: the four blocks: key, title, and the words the answer on top uses
BLOCKS = (
    ("recessions", "经济衰退", "衰退里"),
    ("storms", "波动率冲高（VIX 高过 25）", "波动冲高时"),
    ("falls", "股市大跌", "股市大跌时"),
    ("months", "股票、国债、美元一起跌的月份", "股债美元齐跌的月份"),
)


@dataclass(frozen=True)
class Entry:
    key: str  # the book on the basket's desk
    card: str
    simple: str  # one of SIMPLE
    #: said under the title where the card's name and the saved book are not the same thing
    note: str = ""


def entries(path: Optional[Path] = None) -> List[Entry]:
    """The strategies of the page, as the yaml beside this file lists them."""
    out = [
        Entry(**e)
        for e in yaml.safe_load((path or LIST).read_text("utf-8"))["strategies"]
    ]
    for e in out:
        if e.simple not in SIMPLE:
            raise ValueError(
                f"{e.key}: simple portfolio {e.simple!r} is not one of {SIMPLE}"
            )
    return out


def address(key: str) -> str:
    return f"/closeup?s={key}"


def link_for(keys: Sequence[str], base: str = "") -> str:
    """The line that leads here from a page that shows one of these books or cards; '' for none of them. A card's
    other book leads to the same place."""
    wanted = {k.partition(".")[0] for k in keys}
    found = [
        e for e in entries() if e.key.partition(".")[0] in wanted or e.card in wanted
    ]
    return "".join(
        f'<p><b><a href="{esc(base + address(e.key))}">{TITLE}'
        + (f"（{'旧底仓' if e.key == OLD else esc(_button(e))}）" if len(found) > 1 else "")
        + "</a></b></p>"
        for e in found
    )


# ----------------------------------------------------------------------------- numbers
def at_ten(daily: pd.Series) -> Tuple[pd.Series, float]:
    """``daily`` times the one number that brings it to 10% volatility a year, and that number."""
    scaled, k = to_volatility(daily.to_frame("x"), bk.TARGET)
    return scaled["x"], float(k["x"])


def total(daily: Optional[pd.Series], days: pd.DatetimeIndex) -> Optional[float]:
    """The compounded return of ``daily`` over ``days``; None without a number on every one of them."""
    if daily is None or not len(days):
        return None
    x = daily.reindex(days)
    return None if x.isna().any() else float((1.0 + x).prod() - 1.0)


def over_all(
    index: pd.DatetimeIndex,
    stretches: Sequence[pd.DatetimeIndex],
    sessions: pd.DatetimeIndex,
) -> pd.DatetimeIndex:
    """The days of ``index`` inside any of the stretches, each day once."""
    days: set = set()
    for x in stretches:
        days.update(bt.days_of(index, x, sessions))
    return pd.DatetimeIndex(sorted(days))


def slope(a: pd.Series, m: pd.Series) -> float:
    """How much ``a`` moves when ``m`` moves by one: covariance over variance."""
    x, y = a - a.mean(), m - m.mean()
    return float((x * y).sum() / (y * y).sum())


def betas(book: pd.Series, market: pd.Series) -> Optional[Tuple[float, float]]:
    """The two betas of the site's tables, on calendar months of the days both have: ``book`` (already at 10%
    volatility) against the S&P 500 as it is, and against the S&P 500 at 10% too. None under 12 months.
    """
    both = pd.concat({"book": book, "market": market}, axis=1).dropna()
    months = bk.monthly(both)
    if len(months) < 12:
        return None
    up = bk.monthly(at_ten(both["market"])[0].to_frame("x"))["x"]
    return slope(months["book"], months["market"]), slope(months["book"], up)


def beyond(book: pd.Series, simple: pd.Series) -> Optional[Tuple[float, float, float]]:
    """``book`` beside its simple portfolio, both at 10% volatility over the days they share: the amount a year left once
    what moves with the simple portfolio is taken off (the intercept of the daily regression), the t of it (Newey-West),
    and the plain difference of the two averages a year."""
    both = pd.concat({"book": book, "simple": simple}, axis=1).dropna()
    if len(both) < 2 or not (both.std() > 1e-9).all():
        return None
    scaled = to_volatility(both, bk.TARGET)[0]
    fit = spanning_alpha(scaled["book"], {"simple": scaled["simple"]})
    if not fit["available"] or fit["r2"] > 1.0 - 1e-10:
        return None
    direct = float((scaled["book"] - scaled["simple"]).mean() * 252)
    return fit["alpha_annual"], fit["alpha_tstat"], direct


def told(parts: pd.Series) -> List[Tuple[str, float]]:
    """The rows of who earned and who lost, which add up to the book's total: every holding where there are few, else
    the :data:`LEADERS` best and worst and the rest as one; then the cash line and the costs.
    """
    own = parts.drop([hd.COSTS, hd.INTEREST], errors="ignore")
    own = own[own.abs() > 5e-5].sort_values(ascending=False)
    if len(own) <= SHOWN:
        rows = [(str(k), float(v)) for k, v in own.items()]
    else:
        best = own[own > 0].head(LEADERS)
        worst = own[own < 0].tail(LEADERS)
        rest = own.drop(best.index.union(worst.index))
        rows = [(str(k), float(v)) for k, v in best.items()]
        if len(rest):
            rows.append((f"其余 {len(rest)} 只合计", float(rest.sum())))
        rows += [(str(k), float(v)) for k, v in worst.items()]
    cash = float(parts.get(hd.INTEREST, 0.0))
    if abs(cash) > 5e-5:
        rows.append(("现金的利息和借钱费用", cash))
    rows.append(("成本", float(parts[hd.COSTS])))
    return rows


# ----------------------------------------------------------------------------- reading
def fund(reader: curves.Reader, ticker: str, by_open: bool) -> Optional[pd.Series]:
    """A fund's daily return above cash, from one close to the next or from one open to the next (a screen's clock)."""
    try:
        if by_open:
            path = basket.SPY.replace("symbol=SPY", f"symbol={ticker}")
            d = reader._parquet(reader.data.parent / path)
            r = bt.open_to_open(
                d.set_index(pd.to_datetime(d["session_date"])).sort_index()
            )
        else:
            r = basket.total_return(reader, ticker)
        if r is None:
            return None
        bills = reader.bills(r.index)
    except (OSError, KeyError, ValueError):
        return None
    return None if bills is None else (r - bills).dropna()


def sixty_forty(reader: curves.Reader, by_open: bool) -> Optional[pd.Series]:
    """:data:`MIXED` set back every day, on the days both funds have."""
    parts = {t: fund(reader, t, by_open) for t in MIXED}
    if any(p is None for p in parts.values()):
        return None
    both = pd.concat(parts, axis=1).dropna()
    return (both * pd.Series(MIXED)).sum(axis=1)


def equal_shares(reader: curves.Reader, item: basket.Item) -> Optional[pd.Series]:
    """Everything the recorded screen may hold that has a price that day, in equal shares set back every day, from the
    run's own saved open-to-open returns, above cash, no cost (G308's plan, line 4)."""
    try:
        stages = item.saved.parent.parent
        said = reader._json(stages.parent / "signal_eval.json")
        r = (
            reader._parquet(stages / "04_eval/open_to_open.parquet")
            .mean(axis=1)
            .dropna()
        )
        if said.get("asset_class") != "futures":
            if (stages / "01_data/fred.value.parquet").exists():
                r = r - reader._bill_rate(stages.parent, r.index)
            else:
                r = r - reader.bills(r.index)
    except (OSError, KeyError, ValueError, TypeError, AttributeError):
        return None
    return r.dropna()


@dataclass(frozen=True)
class Case:
    """One strategy beside what it is read against, all on the strategy's days."""

    entry: Entry
    item: basket.Item
    daily: pd.Series  # above cash, as saved
    k: float  # the multiple that brings it to 10%
    #: name -> at 10% over the strategy's days: the strategy first
    lines: Dict[str, pd.Series]
    simple: str  # the name of the column of its simple portfolio
    market: Optional[pd.Series]  # S&P 500 above cash on the book's clock, as it is
    old: Optional[basket.Item]
    held: Optional[hd.Held]
    by_open: bool
    missing: Tuple[str, ...]  # the lines the lake could not give


def case(
    entry: Entry,
    item: basket.Item,
    old: Optional[basket.Item],
    reader: curves.Reader,
    held: Optional[hd.Held],
) -> Case:
    daily = item.daily.loc[: bk.END].dropna()
    by_open = basket._by_open(item)
    sized, k = at_ten(daily)
    market = fund(reader, "SPY", by_open)
    mixed = sixty_forty(reader, by_open)
    if entry.simple == "sixty_forty":
        simple_name, simple = "60/40（它的简单组合）", mixed
    else:
        simple_name, simple = "简单组合（每只一样多）", equal_shares(reader, item)
    wanted: List[Tuple[str, Optional[pd.Series]]] = [(simple_name, simple)]
    if entry.key != OLD:
        wanted.append(("旧底仓", None if old is None else old.daily))
    wanted.append(("标普 500", market))
    if entry.simple != "sixty_forty":
        wanted.append(("60/40", mixed))
    lines, missing = {"本策略": sized}, []
    for name, series in wanted:
        if series is None:
            missing.append(name)
            continue
        here = series.reindex(daily.index).dropna()
        if len(here) > 1 and here.std() > 1e-9:
            lines[name] = at_ten(here)[0]
        else:
            missing.append(name)
    return Case(
        entry,
        item,
        daily,
        k,
        lines,
        simple_name,
        market,
        old,
        held,
        by_open,
        tuple(missing),
    )


@dataclass(frozen=True)
class Stretches:
    """The stretches of the four rules (all of them), and the months of shares and Treasuries alone."""

    recessions: Optional[List[pd.DatetimeIndex]]
    storms: Optional[List[pd.DatetimeIndex]]
    falls: List[pd.DatetimeIndex]
    months: Optional[List[pd.DatetimeIndex]]
    two: List[pd.DatetimeIndex]
    vix: Optional[pd.Series]
    dollar_from: Optional[pd.Timestamp]


def stretches(d: basket._Days, reader: curves.Reader) -> Stretches:
    vix = basket.fred(reader, basket.VIX)
    flag = basket.fred(reader, basket.RECESSION)
    dollar = basket.fred(reader, basket.DOLLAR, by_release=True)
    ief = (1.0 + d.ief.fillna(0.0)).cumprod()
    return Stretches(
        None if flag is None or flag.empty else bt.recessions(flag, d.calendar),
        None if vix is None or vix.empty else bt.storms(vix, d.calendar),
        bt.crashes(d.level),
        None
        if dollar is None or dollar.empty
        else bt.months_all_down([d.level, ief, dollar], d.calendar, through=bk.END),
        bt.months_all_down([d.level, ief], d.calendar, through=bk.END),
        vix,
        None if dollar is None or dollar.empty else dollar.index[0],
    )


# ----------------------------------------------------------------------------- the page
def _signed(x: Optional[float]) -> str:
    return "—" if x is None else basket._gain(x)


def _performance(
    c: Case, rows: Sequence[Tuple[str, pd.DatetimeIndex]], first: str
) -> str:
    """Totals over each row's days, every line at 10%."""
    head = [first, *c.lines]
    body = [
        [
            label,
            *(
                f"<b>{_signed(total(v, days))}</b>"
                if n == 0
                else _signed(total(v, days))
                for n, v in enumerate(c.lines.values())
            ),
        ]
        for label, days in rows
    ]
    return page._table(head, body, 1, stack=True)


def _parts(c: Case, days: pd.DatetimeIndex) -> Optional[pd.Series]:
    """Who earned what over ``days`` at the multiple of the page; None without proven holdings."""
    h = c.held
    if h is None or not h.proof or c.item.futures or not len(days):
        return None
    try:
        return hd.earned_by_holding(h.stakes * c.k, h.returns, h.costs * c.k, days)
    except ValueError:
        return None


def _who(c: Case, days: pd.DatetimeIndex) -> str:
    parts = _parts(c, days)
    if parts is None:
        return ""
    rows = [[esc(name), _signed(v)] for name, v in told(parts)]
    rows.append(["<b>合计（本策略）</b>", f"<b>{_signed(total(c.lines['本策略'], days))}</b>"])
    return page._table(["赚亏在谁身上", "占本金（调到 10% 波动后）"], rows, 1, fit=True)


def _bills_as_one(h: hd.Held) -> hd.Held:
    """``h`` with its funds of Treasury bills added into one column."""
    mine = [c for c in h.weights.columns if str(c) in bp.CLASSES["短债"]]
    if not mine:
        return h
    weights = h.weights.drop(columns=mine)
    weights[BILLS] = h.weights[mine].sum(axis=1)
    return replace(h, weights=weights)


def _positions(c: Case, stood: basket.Stood, days: pd.DatetimeIndex) -> str:
    """What the book held going in, on average, and what moved most (as a share of its capital, as saved)."""
    before = basket._holding(stood, c.item, days, before=True)
    average = basket._holding(stood, c.item, days)
    moved = "—"
    h = c.held
    if h is not None and h.proof and not c.item.futures:
        mine = h.weights.index[h.weights.index.isin(days)]
        if len(mine):
            a = _bills_as_one(h).around(mine)
            if a.largest is not None and a.before is not None:
                was, now = a.before[a.largest], a.furthest[a.largest]
                moved = (
                    "没有变动"
                    if abs(now - was) < 0.005
                    else f"{esc(a.largest)}：{was:.0%} → {now:.0%}"
                )
    return page._table(
        ["持仓", "开始前拿着", "期间平均", "变动最大的（短债基金合在一起算；开始前 → 期间最远）"],
        [["占本金（原账，没放大）", before, average, moved]],
        9,
        stack=True,
    )


def _fold(key: str, title: str, body: str) -> str:
    return (
        f'<details data-k="{esc(key)}"><summary>{title}</summary>'
        f'<div class="cl-body">{body}</div></details>'
    )


def _one(
    c: Case, stood: basket.Stood, key: str, label: str, days: pd.DatetimeIndex
) -> str:
    """One stretch opened: holdings and who earned."""
    said = _signed(total(c.lines["本策略"], days))
    return _fold(key, f"{label}：本策略 {said}", _positions(c, stood, days) + _who(c, days))


def _left_out(
    all_of: Sequence[pd.DatetimeIndex],
    seen: Sequence[pd.DatetimeIndex],
    c: Case,
    since: int,
) -> str:
    """Which stretches are not in a table: the record does not hold all of their days."""
    earlier = part = 0
    for x in all_of:
        if any(x.equals(y) for y in seen):
            continue
        if x[-1] < c.daily.index[0]:
            earlier += 1
        elif x[0] <= c.daily.index[-1]:
            part += 1
    said = ""
    if earlier:
        said += f"更早的 {earlier} 次（{since} 年以来的）这条记录还没开始，没有算。"
    if part:
        said += f"另有 {part} 次记录只盖住一部分，没有算（不截断）。"
    return said


def _against(mine: Optional[float], theirs: Optional[float]) -> str:
    """How ``mine`` stands against ``theirs`` in points of total return, with the same 差不多 as the sentence on top;
    '' where one of the two has no number."""
    if mine is None or theirs is None:
        return ""
    gap = round(mine, 3) - round(theirs, 3)  # as the two are printed
    if abs(gap) < CLOSE:
        return f"和它差不多（差 {abs(gap) * 100:.1f} 个点）"
    return f"比它{'好' if gap > 0 else '差'} {abs(gap) * 100:.1f} 个点"


def _by_class(parts: pd.Series) -> pd.Series:
    """The parts of the holdings added up by class of fund; costs and interest are left out."""
    of = {fund: name for name, funds in bp.CLASSES.items() for fund in funds}
    own = parts.drop([hd.COSTS, hd.INTEREST], errors="ignore")
    return own.groupby([of.get(str(n), bp.OTHER) for n in own.index]).sum()


def _reading(kinds: pd.Series) -> str:
    """One clause: in which class the money was lost or made, and what stood against it."""
    made = kinds[kinds > NOTHING].sort_values(ascending=False)
    lost = kinds[kinds < -NOTHING].sort_values()
    if len(lost) and (kinds.sum() < 0 or not len(made)):
        said = f"亏主要在{lost.index[0]}（{_signed(float(lost.iloc[0]))}）"
        return said + (
            f"，{made.index[0]}补回 {_signed(float(made.iloc[0]))}" if len(made) else ""
        )
    if not len(made):
        return ""
    said = f"主要靠{made.index[0]}赚的（{_signed(float(made.iloc[0]))}）"
    return said + (
        f"，{lost.index[0]}亏掉 {_signed(float(lost.iloc[0]))}" if len(lost) else ""
    )


def _meaning(c: Case, days: pd.DatetimeIndex) -> str:
    """说明什么, by rule: in which class of fund the money was made and lost over all these days, and how the total
    stands against the simple portfolio."""
    mine = total(c.lines["本策略"], days)
    theirs = total(c.lines.get(c.simple), days)
    said = []
    parts = _parts(c, days)
    if parts is not None:
        reading = _reading(_by_class(parts))
        if reading:
            said.append(esc(reading))
        said.append(f"成本一共 {_signed(float(parts[hd.COSTS]))}")
    out = "这些日子合起来，" + ("，".join(said) + "。" if said else "")
    out += f"本策略合计 {_signed(mine)}"
    gap = _against(mine, theirs)
    return out + (
        f"，{esc(c.simple.split('（')[0])} {_signed(theirs)}，{gap}。" if gap else "。"
    )


#: said under a block of stretches only where the book's holdings are proven and so shown
HOW_WHO = (
    "点开一段看持仓：持仓按存下来的原账写；赚亏在谁身上按放大或缩小到 10% 之后算，竖着加起来等于本策略的数。"
    "短债基金的数是比国库券利率多出或少掉的部分，略低就显示为亏。"
)
HOW = {
    "recessions": "表里是这一段从头到尾一共赚亏多少（超过现金、各自按 10% 波动），不换算成一年；"
    "中间可能跌得比合计深得多；写 — 的格子是那一条没有盖满这一段。",
    "storms": "两行的天数差很多，不要上下比总数；每一行横着看，本策略和它的简单组合、标普比。再看五段里哪一段最差；"
    "每一段都是从头到尾的合计，中间可能跌得深得多。",
    "falls": "一行是一次大跌，从高点到低点；本策略这一列和它的简单组合比，看少亏了多少。",
    "months": "第一行把三样一起跌的月份连在一起算；第二行是股和债一起跌的月份，作对照。",
}


def _section(key: str, title: str, line: str, body: str, how: str, means: str) -> str:
    return (
        f'<section class="cl-blk" id="cl-{key}"><h2>{title}</h2>'
        f'<p class="cl-line">{line}</p>{body}{page._read(how, means)}</section>'
    )


def _no_data(key: str, title: str, what: str) -> str:
    return (
        f'<section class="cl-blk" id="cl-{key}"><h2>{title}</h2><p>{what}</p></section>'
    )


def _episodes(
    c: Case,
    d: basket._Days,
    stood: basket.Stood,
    key: str,
    title: str,
    every: Sequence[pd.DatetimeIndex],
    rule: str,
    label,
) -> Tuple[str, pd.DatetimeIndex]:
    """A block of named stretches (recessions, share falls): each with its totals and its own holdings."""
    seen = [x for x in every if d.over(c.daily, x) is not None]
    skipped = _left_out(every, seen, c, d.calendar[0].year)
    none = pd.DatetimeIndex([])
    if not seen:
        return _no_data(key, title, f"{rule}这条记录没有从头到尾盖住任何一次。{skipped}"), none
    index = c.daily.index
    named = [(label(x), bt.days_of(index, x, d.calendar)) for x in seen]
    got = [total(c.lines["本策略"], days) for _, days in named]
    simple = [total(c.lines.get(c.simple), days) for _, days in named]
    won = sum(x > NOTHING for x in got)
    better = sum(a - b > NOTHING for a, b in zip(got, simple) if b is not None)
    compared = sum(b is not None for b in simple)
    line = f"{len(seen)} 次里它赚钱 {won} 次"
    if compared:
        line += f"，比{c.simple.split('（')[0]}好 {better} 次"
    union = over_all(index, seen, d.calendar)
    body = f"<p>{rule}{skipped}</p>" + _performance(c, named, "时期")
    body += "".join(
        _one(c, stood, f"cl-{c.entry.key}-{key}-{days[0]:%Y%m%d}", label_, days)
        for label_, days in named
    )
    how = HOW[key] + (
        HOW_WHO if key == "recessions" and _parts(c, union) is not None else ""
    )
    return _section(key, title, line + "。", body, how, _meaning(c, union)), union


def _recessions(c: Case, d, stood, s: Stretches) -> Tuple[str, pd.DatetimeIndex]:
    key, title = BLOCKS[0][:2]
    if s.recessions is None:
        return _no_data(key, title, "读不到 NBER 的衰退月份，这一段算不了。"), pd.DatetimeIndex([])
    return _episodes(
        c,
        d,
        stood,
        key,
        title,
        s.recessions,
        "NBER 认定的衰退月份（要很久以后才公布，这里只用来回头看）。",
        lambda x: f"{x[0]:%Y-%m} 到 {x[-1]:%Y-%m}",
    )


def _falls(c: Case, d, stood, s: Stretches) -> Tuple[str, pd.DatetimeIndex]:
    key, title = BLOCKS[2][:2]
    return _episodes(
        c,
        d,
        stood,
        key,
        title,
        s.falls,
        "SPY（含分红）比过去 252 个交易日的最高收盘价低 10% 或以上算一次，从那个高点算到最低收盘。",
        lambda x: f"{d.before(x):%Y-%m-%d} 到 {x[-1]:%Y-%m-%d}"
        + ("（还没走完）" if bp.still_open(d.level, x) else ""),
    )


def _storms(c: Case, d, stood, s: Stretches) -> Tuple[str, pd.DatetimeIndex]:
    key, title = BLOCKS[1][:2]
    none = pd.DatetimeIndex([])
    if s.storms is None or s.vix.index[0] > c.daily.index[0]:
        return _no_data(key, title, "读不到盖住这些年份的 VIX，这一段算不了。"), none
    index = c.daily.index
    inside, outside, part = bt.inside_outside(index, s.storms, d.calendar)
    if not len(inside) or not len(outside):
        return _no_data(key, title, "这些年份里的日子分不成两半。"), none
    seen = [x for x in s.storms if d.over(c.daily, x) is not None]
    mine = total(c.lines["本策略"], inside)
    line = (
        f"这些日子占记录的{basket._about_share(len(inside), len(index))}，它合计 {_signed(mine)}；"
        f"其余日子合计 {_signed(total(c.lines['本策略'], outside))}。"
    )
    body = (
        "<p>VIX 高过 25 的日子和它前后各 10 个交易日，连在一起算一段。"
        + ("记录只盖住一部分的段两边都不算。" if part else "")
        + "</p>"
        + _performance(c, [("这些日子合计", inside), ("其余日子合计", outside)], "时期")
        + page._table(
            ["持仓", "这些日子", "其余日子"],
            [
                [
                    "平均占本金",
                    *(
                        basket._holding(stood, c.item, x, counted=False)
                        for x in (inside, outside)
                    ),
                ]
            ],
            9,
            stack=True,
        )
        + _who(c, inside)
        + (_split(c, inside, outside) if c.entry.key == OLD else "")
    )
    worst = sorted(
        sorted(seen, key=lambda x: -s.vix.loc[x[0] : x[-1]].max())[:5],
        key=lambda x: x[0],
    )
    if worst:
        named = [
            (f"{x[0]:%Y-%m-%d} 到 {x[-1]:%Y-%m-%d}", bt.days_of(index, x, d.calendar))
            for x in worst
        ]
        body += "<p>VIX 冲得最高的五段（按时间排）：</p>" + _performance(c, named, "时期")
        body += "".join(
            _one(c, stood, f"cl-{c.entry.key}-{key}-{n}", label, days)
            for n, (label, days) in enumerate(named)
        )
    return _section(key, title, line, body, HOW[key], _meaning(c, inside)), inside


def _split(c: Case, inside: pd.DatetimeIndex, outside: pd.DatetimeIndex) -> str:
    """The old base book's two halves of the storm table before and after :data:`basket.SPLIT`."""
    cut = basket.SPLIT
    rows = [
        (label, days)
        for label, days in (
            (f"这些日子，{cut:%Y-%m} 以前", inside[inside < cut]),
            (f"其余日子，{cut:%Y-%m} 以前", outside[outside < cut]),
            (f"这些日子，{cut:%Y-%m} 起", inside[inside >= cut]),
            (f"其余日子，{cut:%Y-%m} 起", outside[outside >= cut]),
        )
        if len(days)
    ]
    return (
        f"<p>同样两类日子按 {cut.year} 年 {cut.month} 月前后分开看（策略篮子页也这样分，那一页写一年的速度，这里写合计）：</p>"
        + _performance(c, rows, "时期")
    )


def _month_table(c: Case, months: Sequence[pd.DatetimeIndex]) -> str:
    index = c.daily.index
    rows = [
        (f"{x[0]:%Y-%m}", bt.days_of(index, x, pd.DatetimeIndex(x))) for x in months
    ]
    return _performance(c, rows, "月份")


def _months(c: Case, d, stood, s: Stretches) -> Tuple[str, pd.DatetimeIndex]:
    key, title = BLOCKS[3][:2]
    none = pd.DatetimeIndex([])
    if s.months is None:
        return _no_data(key, title, "读不到美元指数（DTWEXBGS），这一段算不了。"), none
    index = c.daily.index
    sets = []
    for label, months in (("股、债、美元一起跌", s.months), ("股和债一起跌（不论美元）", s.two)):
        seen = [x for x in months if d.over(c.daily, x) is not None]
        sets.append((label, seen, over_all(index, seen, d.calendar)))
    label, seen, days = sets[0]
    if not seen:
        return _no_data(key, title, "这条记录里没有一个月是三样一起跌的。"), none
    got = [total(c.lines["本策略"], bt.days_of(index, x, d.calendar)) for x in seen]
    lost = sum(x < -NOTHING for x in got)
    line = f"股、债、美元一起跌的 {len(seen)} 个月里，它亏钱的有 {lost} 个，合计 {_signed(total(c.lines['本策略'], days))}。"
    other = index.difference(days)
    rows = [(f"{name}<small>{len(m)} 个月合计</small>", x) for name, m, x in sets if m]
    body = (
        "<p>股票按 SPY、国债按 IEF 的总回报，美元按广义美元指数（按公布的日子记，月末比上月末）；没走完的月份不算。"
        + (
            f"美元指数从 {s.dollar_from:%Y} 年起才有，三样一起跌的那一行只能从那时起算，股和债那一行从记录开头算；"
            "“其余日子”里也有没有美元指数的年份。"
            if s.dollar_from > index[0]
            else ""
        )
        + "</p>"
        + _performance(c, rows, "时期")
        + page._table(
            ["持仓", "三样一起跌的月份", "其余日子"],
            [["平均占本金", *(basket._holding(stood, c.item, x) for x in (days, other))]],
            9,
            stack=True,
        )
        + _who(c, days)
        + _fold(f"cl-{c.entry.key}-{key}-each", "每个三样一起跌的月份", _month_table(c, seen))
    )
    return _section(key, title, line, body, HOW[key], _meaning(c, days)), days


def answer(c: Case, unions: Sequence[Tuple[str, pd.DatetimeIndex]]) -> str:
    """One plain sentence, by rule, from the totals of the four kinds of bad days: where it made money and where it
    lost, and where it did better, about the same (:data:`CLOSE`) and worse than its simple portfolio.
    """
    made, lost, flat = [], [], []
    better, near, worse = [], [], []
    for word, days in unions:
        mine = total(c.lines["本策略"], days)
        if mine is None:
            continue
        where = made if mine > FLAT_TOTAL else lost if mine < -FLAT_TOTAL else flat
        where.append(f"{word}（{_signed(mine)}）")
        theirs = total(c.lines.get(c.simple), days)
        if theirs is not None:
            gap = mine - theirs
            (near if abs(gap) < CLOSE else better if gap > 0 else worse).append(word)
    if not (made or lost or flat):
        return "这几类坏日子它一段也没有完整记录，说不出帮了还是拖了后腿。"
    said = "回头看，它" + "，".join(
        f"在{'、'.join(x)}{verb}"
        for verb, x in (("赚钱", made), ("不赚不亏", flat), ("亏钱", lost))
        if x
    )
    name = c.simple.split("（")[0]
    if better or near or worse:
        said += f"；和{name}比，" + "，".join(
            f"{'、'.join(x)}{how}"
            for how, x in (("更好", better), ("差不多", near), ("更差", worse))
            if x
        )
    return said + "。"


def under_answer(c: Case, unions: Sequence[Tuple[str, pd.DatetimeIndex]]) -> str:
    """What the answer is measured against, and the other side of it: the days outside all four kinds."""
    simple = c.lines.get(c.simple)
    if simple is None:
        return ""
    name = c.simple.split("（")[0]
    theirs = [(word, total(simple, days)) for word, days in unions]
    theirs = [f"{word} {_signed(x)}" for word, x in theirs if x is not None]
    if not theirs:
        return ""
    lead = f"{name} " if name[-1].isascii() else name  # no space after a Chinese name
    said = f"{lead}在{'，'.join(theirs)}（差 {CLOSE * 100:.0f} 个点以内算差不多）。"
    bad = pd.DatetimeIndex([])
    for _, days in unions:
        bad = bad.union(days)
    other = c.daily.index.difference(bad)
    mine, its = total(c.lines["本策略"], other), total(simple, other)
    if mine is not None and its is not None:
        said += f"这四类以外的日子，它合计 {_signed(mine)}，{lead}合计 {_signed(its)}。"
    return said


def _facts(c: Case) -> str:
    sized = c.lines["本策略"]
    cells: List[Tuple[str, str]] = [("夏普", shapes.two(rs.sharpe(c.daily)))]
    more = beyond(c.daily, c.lines[c.simple]) if c.simple in c.lines else None
    name = c.simple.split("（")[0]
    if more is None:
        value = "—"
    else:
        side = "多赚" if more[2] >= 0 else "少赚"
        value = f"{basket._gain(more[0])}<small>t {more[1]:.2f}；同样波动直接比，每年{side} {abs(more[2]):.1%}</small>"
    cells.append((f"扣掉跟着{name}涨跌的部分，每年还剩", value))
    both = None if c.market is None else betas(sized, c.market.reindex(sized.index))
    cells.append(
        ("贝塔：真实标普 / 同波动标普", "—" if both is None else f"{both[0]:.2f} / {both[1]:.2f}")
    )
    corr = None
    if c.entry.key != OLD and c.old is not None:
        side = rs.beside(c.daily, c.old.daily)
        corr = None if side is None else side.corr
    spx = None
    if c.market is not None:
        spx = rs.month_correlation(c.daily, c.market)[0]
    cells.append(
        (
            "月度相关性：旧底仓 / 标普",
            ("就是它自己" if c.entry.key == OLD else shapes.two(corr))
            + f" / {shapes.two(spx)}",
        )
    )
    cells.append(
        ("最深回撤（10% 波动）", f"{drawdown(to_growth(sized.to_frame('x'))).min()['x']:.1%}")
    )
    return (
        '<dl class="shp-facts">'
        + "".join(f"<div><dt>{esc(k)}</dt><dd>{v}</dd></div>" for k, v in cells)
        + "</dl>"
    )


def _picture(name: str, book: Optional[shapes.Book]) -> str:
    """The picture of the average with its red line, the one of ``/returns`` (the same figure, the same words)."""
    if book is None or book.shape is None:
        why = "这条记录不够长，画不出来。" if book is None else book.problem
        return f'<p class="shp-none">{esc(why)}</p>'
    a = book.shape.average
    return (
        '<article class="shp-one"><div class="shp-figs">'
        + shapes._figure(
            f"平均每年多赚多少，像不像运气：{rs.average_title(a)}",
            shapes._plot(shapes.average_fig(a), f"{name} 平均收益和红线"),
            rs.average_how(),
            rs.average_says(a),
            shapes._keys(
                ("luck", "光靠运气会落在哪里"),
                ("found", "真正的平均大概在哪里"),
                ("range", f"九成的范围 {shapes.pct(a.low)} 到 {shapes.pct(a.high)}"),
                ("red", "红线"),
            ),
        )
        + "</div></article>"
    )


def _elsewhere(c: Case, book: Optional[shapes.Book]) -> str:
    """What ``/returns`` shows otherwise for the same strategy, and why; '' where the two read the same."""
    p = None if book is None else book.beside
    if p is None:
        return ""
    said = ""
    if shapes.two(p.sharpe) != shapes.two(rs.sharpe(c.daily)):
        said += (
            f"收益分布页上它的夏普是 {shapes.two(p.sharpe)}：那一页只用它和旧底仓都有的日子"
            f"（{p.first:%Y-%m-%d} 到 {p.last:%Y-%m-%d}），这一页用它自己的整段记录。"
        )
    mine = None if c.market is None else rs.month_correlation(c.daily, c.market)[0]
    if (
        book.spx is not None
        and mine is not None
        and shapes.two(book.spx) != shapes.two(mine)
    ):
        said += (
            f"收益分布页上它跟标普的相关性是 {shapes.two(book.spx)}：那一页用另一条标普序列、只用和旧底仓都有的日子；"
            "这一页用行情库里的标普，按它记账的时间算。"
        )
    return said


def _shorter(c: Case) -> str:
    """The lines beside the strategy that begin after it or end before it, with their own dates."""
    first, last = c.daily.index[0], c.daily.index[-1]
    week = pd.Timedelta(days=7)
    out = []
    for name, x in c.lines.items():
        if name != "本策略" and (x.index[0] > first + week or x.index[-1] < last - week):
            out.append(
                f"{name.split('（')[0]} {x.index[0]:%Y-%m-%d} 到 {x.index[-1]:%Y-%m-%d}"
            )
    return f"有的比本策略短（{'；'.join(out)}），盖不满的那一格写 —。" if out else ""


def _window(c: Case) -> str:
    first, last = c.daily.index[0], c.daily.index[-1]
    said = (
        f"这条记录从 {first:%Y-%m-%d} 到 {last:%Y-%m-%d}（{bk.END:%Y-%m-%d} 以后的不看）。"
        "收益都是超过现金的部分；本策略和旧底仓扣过成本，60/40、标普和简单组合没有扣。"
        f"各条按一个固定倍数调到每年 10% 波动（本策略乘 {c.k:.2f}）。"
    )
    if c.entry.key == OLD:
        said += "旧底仓是记录下来的那一本账整段乘一个倍数，不是策略篮子页“现有池子”那一行（那一行每月重新定大小）。"
    if c.by_open:
        said += "这条按开盘到开盘记账，标普、60/40 和简单组合也按开盘算；旧底仓按收盘到收盘。"
    said += _shorter(c)
    if c.item.key.endswith(".long"):
        said += "这里看的是只买不卖空、能照着拿的那一本；卡片上画的是有买有卖的那一本，要卖空 ETF，拿不了。"
    if c.entry.simple == "equal_shares":
        said += "简单组合：它可以买的那些基金每只一样多、一直拿着，不收费用。"
    if c.missing:
        said += f"读不到数据、下面表里没有的：{'、'.join(c.missing)}。"
    return said


ALL_IN_SAMPLE = (
    "下面全部是回头看：哪些日子算坏日子是按事先写好的规则划的，但策略的记录研究时就看过了，"
    "这里的好坏不作为通过或淘汰的依据，也不代表以后。另有一条已经结束研究的汇率策略没有放在这一页。"
)


def body_of(
    c: Case,
    d: Optional[basket._Days],
    reader: curves.Reader,
    stood: basket.Stood,
    name: str,
    book,
    result: str,
) -> str:
    """Everything below the buttons for one strategy."""
    head = f"<h1>{esc(name)}</h1>"
    said = (f"这张卡在研究里的结论：{result}。" if result else "") + c.entry.note
    if said:
        head += f'<p class="cl-state">{esc(said)}</p>'
    notes = (
        f'<p class="cl-note">{esc(_window(c) + _elsewhere(c, book))}</p>'
        f'<p class="cl-note">{ALL_IN_SAMPLE}</p>'
    )
    if d is None:
        return (
            head
            + notes
            + _facts(c)
            + _picture(name, book)
            + ("<p>读不到这台机器上的行情数据，坏日子那几段算不了。</p>")
        )
    s = stretches(d, reader)
    held_ok = c.held is not None and c.held.proof and not c.item.futures
    blocks, unions = [], []
    for n, make in enumerate((_recessions, _storms, _falls, _months)):
        html_, days = make(c, d, stood, s)
        blocks.append(html_)
        unions.append((BLOCKS[n][2], days))
    if not held_ok:
        notes += f'<p class="cl-note">{basket.NOT_SAVED}。下面只写赚亏。</p>'
    return (
        head
        + f'<p class="cl-answer">{esc(answer(c, unions))}</p>'
        + f'<p class="cl-note">{esc(under_answer(c, unions))}</p>'
        + _facts(c)
        + _picture(name, book)
        + notes
        + "".join(blocks)
    )


CSS = """
.rh .rh-cl-tabs { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 var(--desk-gap-4); }
.rh .rh-cl-tabs a { display: inline-block; padding: 8px 16px; border-radius: 999px; background: var(--desk-sheet);
  color: var(--desk-ink); box-shadow: 0 2px 0 var(--desk-well); text-decoration: none; }
.rh .rh-cl-tabs a[aria-current] { background: var(--desk-accent-soft); color: var(--desk-accent); font-weight: 700; }
.rh .rh-cl-page { min-width: 0; color: var(--desk-ink); font-size: var(--desk-size-text); line-height: 1.6; }
.rh .rh-cl-page h1 { margin: 0 0 8px; font-size: var(--desk-size-head); }
.rh .rh-cl-page p { max-width: 56em; }
.rh .rh-cl-answer { font-size: var(--desk-size-head); font-weight: 700; }
.rh .rh-cl-state { font-weight: 700; color: var(--desk-ink2); }
.rh .rh-cl-note { font-size: var(--desk-size-small); color: var(--desk-ink2); }
.rh .rh-cl-page .rh-shp-facts dd small { display: block; line-height: 1.5; }
.rh .rh-cl-line { font-weight: 700; }
.rh .rh-cl-blk { margin: var(--desk-gap-5) 0 0; padding: 16px; border-radius: 20px; background: var(--desk-sheet); }
.rh .rh-cl-blk h2 { margin: 0 0 8px; font-size: var(--desk-size-head); }
.rh .rh-cl-blk details { margin: 8px 0; }
.rh .rh-cl-blk summary { cursor: pointer; min-height: 32px; }
.rh .rh-cl-body { padding: 4px 0 8px; }
@media (max-width: 640px) { .rh .rh-cl-answer { font-size: var(--desk-size-text); } .rh .rh-cl-blk { padding: 12px; } }
"""


class Closeup:
    """The page, read through the basket's desk and /returns' books, kept while nothing it reads has changed."""

    def __init__(self, desk: basket.Desk, returns: "shapes.Returns"):
        self.desk, self.returns = desk, returns
        self._lock = threading.Lock()
        self._kept: Dict[str, Tuple[tuple, str]] = {}

    def page(self, v: state.View, links: page.Links, query: str = "") -> str:
        listed = entries()
        asked = parse_qs(query).get("s", [""])[0]
        entry = next((e for e in listed if e.key == asked), listed[0])
        tabs = (
            '<nav class="cl-tabs">'
            + "".join(
                f'<a href="{esc(address(e.key))}"'
                + (' aria-current="page"' if e == entry else "")
                + ">"
                f"{esc(_button(e))}</a>"
                for e in listed
            )
            + "</nav>"
        )
        inner = f'<div class="cl-page">{tabs}{self._body(v, entry)}</div>'
        stamp = f"读取时间 {v.now:%Y-%m-%d %H:%M:%S}；刷新页面就重新读一遍"
        top = page._top(
            stamp,
            True,
            links.base + "/",
            tabs=False,
            findings=links.base + "/findings",
            basket=links.base + "/basket",
            find=links.base + "/find",
        )
        whole = page._shell(
            "细看",
            top + f"<style>{page_look.desk_css()}{shapes.CSS}{CSS}</style>"
            f'<div class="rh-panes"><div class="rh-pane rh-solo">{page.scope(inner)}</div></div>',
            shapes._js(links) + "window.rhShp.draw(document.getElementById('rh'));",
        )
        return basket._true_minus(whole)

    def _body(self, v: state.View, entry: Entry) -> str:
        items = {i.key: i for card in self.desk.cards(v) for i in card.items}
        item = items.get(entry.key)
        if item is None or item.daily.loc[: bk.END].dropna().empty:
            return "<p>读不到这条策略存下来的每日收益，这一页算不了。</p>"
        old = items.get(OLD)
        reader = self.desk.reader
        d = basket._Days.of(reader)
        stamp = (
            v.repo.sha,
            basket._stamp(
                [x for x in (item, old) if x is not None], basket.market(reader)
            ),
        )
        with self._lock:
            kept = self._kept.get(entry.key)
            if kept and kept[0] == stamp:
                return kept[1]
        c = case(entry, item, old, reader, self.desk._stood(item))
        book = next((b for b in self.returns.books(v) if b.key == item.key), None)
        row = next((r for r in v.rows if r.id == entry.card), None)
        name = (
            "旧底仓（M-010）"
            if entry.key == OLD
            else (f"{entry.card} {row.zh}" if row is not None else entry.card)
        )
        # the base book is a book, not a card under test: no result is said of it
        key = "" if row is None or entry.key == OLD else page.result_key(row)
        out = body_of(
            c, d, reader, self.desk._stood, name, book, words.RESULT.get(key, "")
        )
        with self._lock:
            self._kept[entry.key] = (stamp, out)
        return out


def _button(e: Entry) -> str:
    return "旧底仓（M-010）" if e.key == OLD else e.key.partition(".")[0]
