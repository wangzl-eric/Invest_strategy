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
import re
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
#: a book that may hold more funds than this is told by class of fund, not fund by fund
MANY = 30
#: what the codes of the funds on the page stand for
TICKERS = {
    "SPY": "美股大盘",
    "IWM": "美股小盘",
    "EFA": "美国以外发达市场股票",
    "EEM": "新兴市场股票",
    "EWJ": "日本股票",
    "IEF": "7 到 10 年期美国国债",
    "TLT": "20 年以上美国国债",
    "SHY": "1 到 3 年期美国国债",
    "TIP": "通胀保值国债",
    "BIL": "1 到 3 个月国库券",
    "SGOV": "3 个月以内国库券",
    "LQD": "投资级公司债",
    "HYG": "高收益公司债",
    "EMB": "新兴市场美元债",
    "GLD": "黄金",
    "SLV": "白银",
    "CPER": "铜",
    "USO": "原油",
    "DBA": "农产品",
    "GSG": "一篮子商品",
}
_UNBROKEN = re.compile(r"\d{4}-\d{2}(?:-\d{2})?|美元")
esc = html.escape

#: the four blocks: key, title, the words the answer on top uses, and what it is called where it never happened
BLOCKS = (
    ("recessions", "经济衰退", "衰退里", "经济衰退"),
    ("storms", "波动率冲高（VIX 高过 25）", "波动冲高时", "VIX 高过 25 的日子"),
    ("falls", "股市大跌", "股市大跌时", "股市大跌"),
    ("months", "股票、国债、美元一起跌的月份", "股债美元齐跌的月份", "股、债、美元一起跌的月份"),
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


def _by_class(parts: pd.Series) -> pd.Series:
    """The parts of the holdings added up by class of fund; costs and interest are left out."""
    own = parts.drop([hd.COSTS, hd.INTEREST], errors="ignore")
    return own.groupby([_class(n) for n in own.index]).sum()


def _class(fund_name: object) -> str:
    return next(
        (k for k, funds in bp.CLASSES.items() if str(fund_name) in funds), bp.OTHER
    )


def told(parts: pd.Series, by_class: bool = False) -> List[Tuple[str, float]]:
    """The rows of who earned and who lost, which add up to the book's total: every holding where there are few, else
    the :data:`LEADERS` best and worst and the rest as one; or one row a class of fund (``by_class``); then the cash
    line and the costs.
    """
    if by_class:
        own = _by_class(parts)
    else:
        own = parts.drop([hd.COSTS, hd.INTEREST], errors="ignore")
    own = own[own.abs() > 5e-5].sort_values(ascending=False)
    if by_class or len(own) <= SHOWN:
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


def compare(
    mine: Optional[float], theirs: Optional[float]
) -> Optional[Tuple[str, float]]:
    """Which way ``mine`` stands against ``theirs`` ("better", "near", "worse") and the gap, from the two totals as
    they are printed (to a tenth of a point). Under :data:`CLOSE` they are 差不多. None where one has no number.
    """
    if mine is None or theirs is None:
        return None
    gap = round((round(mine, 3) - round(theirs, 3)) * 1000) / 1000
    return ("near" if abs(gap) < CLOSE else "better" if gap > 0 else "worse"), gap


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


def equal_shares(held: Optional[hd.Held]) -> Optional[pd.Series]:
    """Everything the recorded screen may hold that has a price that day, in equal shares set back every day, above cash,
    no cost (G308's plan, line 4): from the returns by holding that the holdings' loader gives (``held.held``), so it is
    marked at the same hour as the strategy. None without proven holdings."""
    if held is None or not held.proof:
        return None
    return held.returns.mean(axis=1).dropna()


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
    # Until every saved series is marked at the close (DX218, goal G314), a screen's day runs from open to open, and
    # what stands beside its book is read the same way. This line and the open branch of :func:`fund` go with G314.
    by_open = basket._by_open(item)
    sized, k = at_ten(daily)
    market = fund(reader, "SPY", by_open)
    mixed = sixty_forty(reader, by_open)
    if entry.simple == "sixty_forty":
        simple_name, simple = "60/40（它的简单组合）", mixed
    else:
        simple_name, simple = "简单组合（每只一样多）", equal_shares(held)
    wanted: List[Tuple[str, Optional[pd.Series]]] = [(simple_name, simple)]
    if entry.key != OLD:
        wanted.append(("旧底仓", None if old is None else old.daily))
    wanted.append((basket.MARKET_SHOWN, market))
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
    """Totals over each row's days, every line at 10%. A line with no number on any row has no column."""
    totals = {n: [total(v, days) for _, days in rows] for n, v in c.lines.items()}
    names = [
        n for n, t in totals.items() if n == "本策略" or any(x is not None for x in t)
    ]
    body = [
        [
            label,
            *(
                f"<b>{_signed(totals[n][i])}</b>"
                if n == "本策略"
                else _signed(totals[n][i])
                for n in names
            ),
        ]
        for i, (label, _) in enumerate(rows)
    ]
    return page._table([first, *names], body, 1, stack=True)


def _parts(c: Case, days: pd.DatetimeIndex) -> Optional[pd.Series]:
    """Who earned what over ``days`` at the multiple of the page; None without proven holdings."""
    h = c.held
    if h is None or not h.proof or c.item.futures or not len(days):
        return None
    try:
        return hd.earned_by_holding(h.stakes * c.k, h.returns, h.costs * c.k, days)
    except ValueError:
        return None


def _many(c: Case) -> bool:
    """Whether the book is told by class of fund: it may hold more than :data:`MANY` of them."""
    h = c.held
    return h is not None and h.weights is not None and len(h.weights.columns) > MANY


def _who(c: Case, days: pd.DatetimeIndex) -> str:
    parts = _parts(c, days)
    if parts is None:
        return ""
    by_class = (
        _many(c) and len(_by_class(parts)) > 1
    )  # one class says no more than the total
    rows = [[esc(name), _signed(v)] for name, v in told(parts, by_class)]
    rows.append(["<b>合计（本策略）</b>", f"<b>{_signed(total(c.lines['本策略'], days))}</b>"])
    return page._table(["赚亏在谁身上", "占本金（调到 10% 波动后）"], rows, 1, fit=True)


def _bills(h: hd.Held) -> list:
    """The funds of Treasury bills among the holdings."""
    return [c for c in h.weights.columns if str(c) in bp.CLASSES["短债"]]


def _bills_as_one(h: hd.Held) -> hd.Held:
    """``h`` with its funds of Treasury bills added into one column."""
    mine = _bills(h)
    if not mine:
        return h
    weights = h.weights.drop(columns=mine)
    weights[BILLS] = h.weights[mine].sum(axis=1)
    return replace(h, weights=weights)


def _as_classes(h: hd.Held) -> hd.Held:
    """``h`` with one column a class of fund."""
    weights = h.weights.T.groupby([_class(n) for n in h.weights.columns]).sum().T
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
            a = (_as_classes if _many(c) else _bills_as_one)(h).around(mine)
            if a.largest is not None and a.before is not None:
                was, now = a.before[a.largest], a.furthest[a.largest]
                moved = (
                    "没有变动"
                    if abs(now - was) < 0.005
                    else f"{esc(a.largest)}：{was:.0%} → {now:.0%}"
                )
    most = "变动最大的一类" if _many(c) else "变动最大的（短债基金合在一起算）"
    return page._table(
        ["持仓", "开始前拿着", "期间平均", f"{most}：开始前 → 期间最远"],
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
        said += f"{since} 年以来另有 {earlier} 次发生在这条记录开始之前，没有算。"
    if part:
        said += f"另有 {part} 次记录只盖住一部分，没有算（不截断）。"
    return said


def _against(mine: Optional[float], theirs: Optional[float]) -> str:
    """How ``mine`` stands against ``theirs`` in points of total return, by :func:`compare`; '' where one of the two
    has no number."""
    said = compare(mine, theirs)
    if said is None:
        return ""
    way, gap = said
    if way == "near":
        return f"和它差不多（差 {abs(gap) * 100:.1f} 个点）"
    return f"比它{'好' if way == 'better' else '差'} {abs(gap) * 100:.1f} 个点"


def _and(names: Sequence[str]) -> str:
    return "和".join(["、".join(names[:-1]), names[-1]]) if len(names) > 1 else names[0]


def _reading(
    kinds: pd.Series, mine: float, interest: float = 0.0, costs: float = 0.0
) -> str:
    """One clause on who made and who lost, decided on the book's own total after costs ``mine``.

    Where that total is neither a gain nor a loss (:data:`FLAT_TOTAL`), both sides are named and neither is credited.
    Else the side of the total leads, and one name is called the main one only where it is more than half of all that
    was gained (or lost, costs among the losses). ``costs`` and ``interest`` are signed as the holdings give them.
    """
    signed = {str(k): float(v) for k, v in kinds.items() if abs(v) > NOTHING}
    if abs(interest) > NOTHING:
        signed["现金的利息和借钱费用"] = float(interest)
    made = sorted(((v, k) for k, v in signed.items() if v > 0), reverse=True)
    lost = sorted((v, k) for k, v in signed.items() if v < 0)
    paid = max(-costs, 0.0)
    if abs(mine) <= FLAT_TOTAL:
        losers = [k for _, k in lost] + (["成本"] if paid > NOTHING else [])
        winners = [k for _, k in made]
        return f"{_and(losers)}亏掉的，由{_and(winners)}补回" if losers and winners else ""
    if mine > 0:
        if not made:
            return ""
        v, k = made[0]
        if v > sum(x for x, _ in made) / 2:
            said = f"主要靠{k}赚的（{_signed(v)}）"
        else:
            said = f"赚得最多的是{k}（{_signed(v)}），其次是{made[1][1]}（{_signed(made[1][0])}）"
        return said + (f"，{lost[0][1]}亏掉 {-lost[0][0]:.1%}" if lost else "")
    gross = paid - sum(x for x, _ in lost)
    if paid > gross / 2:
        said = "亏主要是成本"
    elif not lost:
        return ""
    else:
        v, k = lost[0]
        if -v > gross / 2:
            said = f"亏主要在{k}（{_signed(v)}）"
            if len(lost) > 1 and lost[1][0] <= v / 2:
                said += f"，其次是{lost[1][1]}（{_signed(lost[1][0])}）"
        elif len(lost) > 1:
            said = f"亏得最多的是{k}（{_signed(v)}），其次是{lost[1][1]}（{_signed(lost[1][0])}）"
        else:
            said = f"{k}亏掉 {-v:.1%}"
    return said + (f"，{made[0][1]}补回 {made[0][0]:.1%}" if made else "")


def _meaning(c: Case, days: pd.DatetimeIndex, these: str = "这些日子") -> str:
    """说明什么, by rule: in which class of fund the money was made and lost over all these days, and how the total
    stands against the simple portfolio."""
    mine = total(c.lines["本策略"], days)
    theirs = total(c.lines.get(c.simple), days)
    flat = mine is not None and abs(mine) <= FLAT_TOTAL
    said = []
    parts = _parts(c, days)
    if parts is not None and mine is not None:
        costs = float(parts[hd.COSTS])
        reading = _reading(
            _by_class(parts), mine, float(parts.get(hd.INTEREST, 0.0)), costs
        )
        if reading:
            said.append(esc(reading))
        said.append(f"成本一共 {max(-costs, 0.0):.1%}")
    out = f"{these}合起来" + ("不赚不亏" if flat else "")
    out += (("：" if flat else "，") + "，".join(said) + "。") if said else "，"
    out += f"本策略合计 {_signed(mine)}"
    gap = _against(mine, theirs)
    return out + (
        f"，{esc(c.simple.split('（')[0])} {_signed(theirs)}，{gap}。" if gap else "。"
    )


#: said under a block of stretches only where the book's holdings are proven and so shown
HOW_WHO = (
    "点开一段看持仓：持仓按原账写（原账是研究里记录下来的那本账，没有按这一页的倍数放大或缩小）；"
    "赚亏在谁身上按放大或缩小到 10% 之后算，竖着加起来等于本策略的数。"
)
#: said beside it of a book that holds funds of Treasury bills
HOW_BILLS = "短债基金的数是比国库券利率多出或少掉的部分，略低就显示为亏。"
#: said beside it of a long-only book traded with a no-trade band
HOW_BAND = "持仓有时略超过 100%、同时借一点钱：偏离不大就不调仓，旧仓位会稍稍偏大。"
HOW = {
    "recessions": "表里是这一段从头到尾一共赚亏多少（超过现金、各自按 10% 波动），不换算成一年；"
    "中间可能跌得比合计深得多；写 — 的格子是那一条没有盖满这一段。",
    "storms": "两行的天数差很多，不要上下比总数；每一行横着看，本策略和它的简单组合、标普比。再看五段里哪一段最差；"
    "每一段都是从头到尾的合计，中间可能跌得深得多。",
    "falls": "一行是一次大跌，从高点到低点；本策略这一列和它的简单组合比，看它多亏还是少亏。",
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


def _counted(c: Case, got: Sequence[float], simple: Sequence[Optional[float]]) -> str:
    """ "N 次里它赚钱 K 次。和X比：好 a 次，差不多 b 次，差 c 次。", every comparison by :func:`compare`."""
    line = f"{len(got)} 次里它赚钱 {sum(x > NOTHING for x in got)} 次。"
    ways = [w[0] for w in map(compare, got, simple) if w is not None]
    if not ways:
        return line
    some = "" if len(ways) == len(got) else f"（能比的 {len(ways)} 次）"
    return line + (
        f"和{c.simple.split('（')[0]}比{some}：好 {ways.count('better')} 次，"
        f"差不多 {ways.count('near')} 次，差 {ways.count('worse')} 次。"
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
) -> Tuple[str, Optional[pd.DatetimeIndex]]:
    """A block of named stretches (recessions, share falls): each with its totals and its own holdings. With it, the
    days of the block: empty where none happened in the record's years, None where no number can be given.
    """
    index = c.daily.index
    seen = [x for x in every if d.over(c.daily, x) is not None]
    skipped = _left_out(every, seen, c, d.calendar[0].year)
    if not seen:
        if any(x[-1] >= index[0] and x[0] <= index[-1] for x in every):
            why, none = "这条记录没有从头到尾盖住任何一次。", None
        else:
            why = f"{index[0]:%Y} 到 {index[-1]:%Y} 年里没有发生过。"
            none = pd.DatetimeIndex([])
        return _no_data(key, title, f"{rule}{why}{skipped}"), none
    named = [(label(x), bt.days_of(index, x, d.calendar)) for x in seen]
    got = [total(c.lines["本策略"], days) for _, days in named]
    simple = [total(c.lines.get(c.simple), days) for _, days in named]
    union = over_all(index, seen, d.calendar)
    body = f"<p>{rule}{skipped}</p>" + _performance(c, named, "时期")
    body += "".join(
        _one(c, stood, f"cl-{c.entry.key}-{key}-{days[0]:%Y%m%d}", label_, days)
        for label_, days in named
    )
    how = HOW[key]
    if key == "recessions" and _parts(c, union) is not None:
        how += HOW_WHO + (HOW_BILLS if _bills(c.held) else "")
        how += HOW_BAND if c.item.key.endswith(".long") else ""
    return (
        _section(key, title, _counted(c, got, simple), body, how, _meaning(c, union)),
        union,
    )


def _recessions(
    c: Case, d, stood, s: Stretches
) -> Tuple[str, Optional[pd.DatetimeIndex]]:
    key, title = BLOCKS[0][:2]
    if s.recessions is None:
        return _no_data(key, title, "读不到 NBER 的衰退月份，这一段算不了。"), None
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


def _falls(c: Case, d, stood, s: Stretches) -> Tuple[str, Optional[pd.DatetimeIndex]]:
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


def _storms(c: Case, d, stood, s: Stretches) -> Tuple[str, Optional[pd.DatetimeIndex]]:
    key, title = BLOCKS[1][:2]
    if s.storms is None or s.vix.index[0] > c.daily.index[0]:
        return _no_data(key, title, "读不到盖住这些年份的 VIX，这一段算不了。"), None
    index = c.daily.index
    inside, outside, part = bt.inside_outside(index, s.storms, d.calendar)
    if not len(inside) and not len(part):
        why = f"{index[0]:%Y} 到 {index[-1]:%Y} 年里 VIX（美股的恐慌指数）没有高过 25。"
        return _no_data(key, title, why), pd.DatetimeIndex([])
    if not len(inside) or not len(outside):
        return _no_data(key, title, "这些年份里的日子分不成两半。"), None
    seen = [x for x in s.storms if d.over(c.daily, x) is not None]
    mine = total(c.lines["本策略"], inside)
    line = (
        f"这些日子占记录的{basket._about_share(len(inside), len(index))}，它合计 {_signed(mine)}；"
        f"其余日子合计 {_signed(total(c.lines['本策略'], outside))}。"
    )
    body = (
        "<p>VIX（美股的恐慌指数）高过 25 的日子和它前后各 10 个交易日，连在一起算一段。"
        + ("记录只盖住一部分的段，这些日子和其余日子里都不算。" if part else "")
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


def _months(c: Case, d, stood, s: Stretches) -> Tuple[str, Optional[pd.DatetimeIndex]]:
    key, title = BLOCKS[3][:2]
    if s.months is None:
        return _no_data(key, title, "读不到美元指数（DTWEXBGS），这一段算不了。"), None
    index = c.daily.index
    sets = []
    for label, months in (("股、债、美元一起跌", s.months), ("股和债一起跌（不论美元）", s.two)):
        seen = [x for x in months if d.over(c.daily, x) is not None]
        sets.append((label, seen, over_all(index, seen, d.calendar)))
    label, seen, days = sets[0]
    if not seen:
        if any(x[-1] >= index[0] and x[0] <= index[-1] for x in s.months):
            return _no_data(key, title, "三样一起跌的月份，这条记录没有一个是从头到尾盖住的。"), None
        why = f"{index[0]:%Y} 到 {index[-1]:%Y} 年里没有一个月是三样一起跌的。"
        return _no_data(key, title, why), pd.DatetimeIndex([])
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
    return _section(key, title, line, body, HOW[key], _meaning(c, days, "这几个月")), days


def answer(c: Case, unions: Sequence[Tuple[str, Optional[pd.DatetimeIndex]]]) -> str:
    """One plain sentence, by rule, from the totals of the four kinds of bad days: where it made money and where it
    lost, and where it did better, about the same and worse than its simple portfolio (:func:`compare`). A kind that
    never happened in the record's years (no days) is said to be so; one without a number (None) is left out.
    """
    made, lost, flat, never = [], [], [], []
    ways: Dict[str, List[str]] = {"better": [], "near": [], "worse": []}
    for word, days in unions:
        if days is not None and not len(days):
            never.append(next(b[3] for b in BLOCKS if b[2] == word))
            continue
        mine = None if days is None else total(c.lines["本策略"], days)
        if mine is None:
            continue
        where = made if mine > FLAT_TOTAL else lost if mine < -FLAT_TOTAL else flat
        where.append(f"{word}（{_signed(mine)}）")
        way = compare(mine, total(c.lines.get(c.simple), days))
        if way is not None:
            ways[way[0]].append(word)
    missed = f"这条记录的年份里没有发生过{'、'.join(never)}。" if never else ""
    if not (made or lost or flat):
        if never and len(never) == len(unions):
            return missed + "所以说不出坏日子里它帮了还是拖了后腿。"
        which = "其余几类" if never else "这几类"
        return f"{missed}{which}坏日子它一段也没有完整记录，说不出帮了还是拖了后腿。"
    said = "回头看，它" + "，".join(
        f"在{'、'.join(x)}{verb}"
        for verb, x in (("赚钱", made), ("不赚不亏", flat), ("亏钱", lost))
        if x
    )
    name = c.simple.split("（")[0]
    if any(ways.values()):
        said += f"；和{name}比，" + "，".join(
            f"{'、'.join(ways[way])}{how}"
            for way, how in (("better", "更好"), ("near", "差不多"), ("worse", "更差"))
            if ways[way]
        )
    return said + "。" + missed


def in_part(index: pd.DatetimeIndex, s: Stretches, sessions) -> pd.DatetimeIndex:
    """The record's days of bad stretches that it covers only in part: they are in no sum, neither in a kind's own nor
    in that of the days outside."""
    days = index[:0]
    for every in (s.recessions, s.storms, s.falls, s.months):
        inside, outside, _ = bt.inside_outside(index, every or (), sessions)
        days = days.union(index.difference(inside).difference(outside))
    return days


def under_answer(
    c: Case,
    unions: Sequence[Tuple[str, Optional[pd.DatetimeIndex]]],
    partly: Optional[pd.DatetimeIndex] = None,
) -> str:
    """What the answer is measured against, and the other side of it: the days outside the kinds that have a number.
    ``partly`` are the days of stretches covered only in part (:func:`in_part`), which are left out.
    """
    simple = c.lines.get(c.simple)
    if simple is None:
        return ""
    name = c.simple.split("（")[0]
    counted = [(word, days) for word, days in unions if days is not None]
    theirs = [(word, total(simple, days)) for word, days in counted]
    theirs = [f"{word} {_signed(x)}" for word, x in theirs if x is not None]
    if not theirs:
        return ""
    lead = f"{name} " if name[-1].isascii() else name  # no space after a Chinese name
    said = f"{lead}在{'，'.join(theirs)}。差不到 {CLOSE * 100:.0f} 个点算差不多。"
    bad = pd.DatetimeIndex([])
    for _, days in counted:
        bad = bad.union(days)
    other = c.daily.index.difference(bad)
    left_out = 0 if partly is None else len(other.intersection(partly))
    if left_out:
        other = other.difference(partly)
    mine, its = total(c.lines["本策略"], other), total(simple, other)
    if mine is not None and its is not None:
        kinds = ("这一类", "这两类", "这三类", "这四类")[len(counted) - 1]
        said += f"{kinds}以外的日子，它合计 {_signed(mine)}，{lead}合计 {_signed(its)}"
        said += "（记录只盖住一部分的段，两边都不算）。" if left_out else "。"
    return said


def _facts(c: Case) -> str:
    sized = c.lines["本策略"]
    cells: List[Tuple[str, str]] = [("夏普", shapes.two(rs.sharpe(c.daily)))]
    more = beyond(c.daily, c.lines[c.simple]) if c.simple in c.lines else None
    name = c.simple.split("（")[0]
    left, value = "每年还剩", "—"
    if more is not None:
        side = "多赚" if more[2] >= 0 else "少赚"
        short = round(more[0], 3) < 0  # as it is printed
        left = "每年反而少" if short else "每年还剩"
        number = f"{-more[0]:.1%}" if short else basket._gain(more[0])
        value = f"{number}<small>t {more[1]:.2f}；同样波动直接比，每年{side} {abs(more[2]):.1%}</small>"
    cells.append((f"扣掉跟着{name}涨跌的部分，{left}", value))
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
        ("月度相关性：标普", shapes.two(spx))
        if c.entry.key == OLD
        else ("月度相关性：旧底仓 / 标普", f"{shapes.two(corr)} / {shapes.two(spx)}")
    )
    cells.append(
        ("最深回撤（10% 波动）", f"{drawdown(to_growth(sized.to_frame('x'))).min()['x']:.1%}")
    )
    return (
        '<dl class="shp-facts">'
        + "".join(f"<div><dt>{esc(k)}</dt><dd>{v}</dd></div>" for k, v in cells)
        + "</dl>"
        + ("" if more is None else f'<p class="cl-note">{esc(_two_numbers(name))}</p>')
    )


def _two_numbers(name: str) -> str:
    """Why the second cell holds two numbers, and two t's stand on the page."""
    return (
        f"第二格的大数，是把跟着{name}一起涨跌的那部分扣掉以后剩下的；小字的直接比，是把{name}赚的整个减掉。"
        "两者越不同步，两个数差得越远。格子里的 t 问剩下的这块像不像运气，下面图里的 t 问它自己赚的钱像不像运气。"
    )


def _picture(name: str, book: Optional[shapes.Book]) -> str:
    """The picture of the average with its red line, the one of ``/returns`` (the same figure, the same words)."""
    if book is None or book.shape is None:
        why = "收益分布页上没有这条记录，这张图画不出来。" if book is None else book.problem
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
    if c.entry.key == OLD:
        paid = "本策略扣过成本，60/40 和标普没有扣。"
    elif c.entry.simple == "sixty_forty":
        paid = "本策略和旧底仓扣过成本，60/40 和标普没有扣。"
    else:
        paid = "本策略和旧底仓扣过成本，简单组合、60/40 和标普没有扣。"
    said = (
        f"这条记录从 {first:%Y-%m-%d} 到 {last:%Y-%m-%d}（{bk.END:%Y-%m-%d} 以后的不看）。"
        f"收益都是超过现金的部分；{paid}"
        f"各条按一个固定倍数调到每年 10% 波动（本策略乘 {c.k:.2f}）。"
    )
    if c.entry.key == OLD or "旧底仓" in c.lines:
        what = "旧底仓是" if c.entry.key == OLD else "旧底仓这一列是"
        said += f"{what}记录下来的那一本账整段乘一个倍数；策略篮子页“现有池子”那一行每月重新定大小，所以两处的数不同。"
    said += _shorter(c)
    if c.missing:
        said += f"读不到数据、下面表里没有的：{'、'.join(c.missing)}。"
    return said


IN_SAMPLE = "下面全部是样本内、回头看：哪些日子算坏日子是按事先写好的规则划的，但策略的记录研究时就看过了，" "这里的好坏不作为通过或淘汰的依据，也不代表以后。"
LEFT_OUT = "另有一条已经结束研究的汇率策略没有放在这一页。"


def _codes(c: Case) -> str:
    """What the codes on the page stand for: the two funds of the rules, and the book's own where they are named."""
    names = ["SPY", "IEF"]
    h = c.held
    if h is not None and h.proof and not c.item.futures and not _many(c):
        names += [str(n) for n in h.weights.columns if str(n) not in names]
    said = "；".join(f"{n} {TICKERS[n]}" for n in names if n in TICKERS)
    return f"英文代号是美国上市的基金（ETF）：{said}。"


def unbroken(markup: str) -> str:
    """Dates and 美元 in the text of ``markup`` (never inside a tag) are not broken over two lines."""
    parts = re.split(r"(<[^>]*>)", markup)
    parts[::2] = [
        _UNBROKEN.sub(lambda m: f'<span class="cl-nw">{m[0]}</span>', x)
        for x in parts[::2]
    ]
    return "".join(parts)


def _top_lines(c: Case, result: str) -> str:
    """Under the name: the card's result, which version the page reads, and that all of it is in sample."""
    said = (f"这张卡在研究里的结论：{result}。" if result else "") + c.entry.note
    version = []
    if c.item.key.endswith(".long"):
        version.append("这页看的是只买的那一版（不卖空，能照着拿）；卡片上画的是有买有卖的那一版，要卖空 ETF，拿不了。")
    if c.entry.simple == "equal_shares":
        version.append("简单组合：它可以买的那些基金，每天调回每只一样多，不收费用。")
    return (
        (f'<p class="cl-state">{esc(said)}</p>' if said else "")
        + (f'<p class="cl-top">{esc("".join(version))}</p>' if version else "")
        + f'<p class="cl-top">{IN_SAMPLE}</p>'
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
    head = f"<h1>{esc(name)}</h1>" + _top_lines(c, result)
    notes = (
        f'<p class="cl-note">{esc(_window(c) + _elsewhere(c, book))}</p>'
        f'<p class="cl-note">{LEFT_OUT}</p>'
    )
    if d is None:
        return (
            unbroken(head)
            + _facts(c)
            + _picture(name, book)
            + unbroken(notes)
            + "<p>读不到这台机器上的行情数据，坏日子那几段算不了。</p>"
        )
    s = stretches(d, reader)
    held_ok = c.held is not None and c.held.proof and not c.item.futures
    blocks, unions = [], []
    for n, make in enumerate((_recessions, _storms, _falls, _months)):
        html_, days = make(c, d, stood, s)
        blocks.append(html_)
        unions.append((BLOCKS[n][2], days))
    notes += f'<p class="cl-note">{_codes(c)}</p>'
    if not held_ok:
        notes += f'<p class="cl-note">{basket.NOT_SAVED}。下面只写赚亏。</p>'
    return (
        unbroken(
            head
            + f'<p class="cl-answer">{esc(answer(c, unions))}</p>'
            + f'<p class="cl-note">{esc(under_answer(c, unions, in_part(c.daily.index, s, d.calendar)))}</p>'
        )
        + _facts(c)
        + _picture(name, book)
        + unbroken(notes + "".join(blocks))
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
.rh .rh-cl-page .rh-cl-top { margin: 4px 0; }
.rh .rh-cl-nw { white-space: nowrap; }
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
        found = chosen(listed, asked)
        entry = found or listed[0]
        unknown = (
            f'<p class="cl-top">这一页没有「{esc(asked)}」这条策略，下面是{esc(_button(entry))}。</p>'
            if asked and found is None
            else ""
        )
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
        inner = f'<div class="cl-page">{tabs}{unknown}{self._body(v, entry)}</div>'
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
        row = next((r for r in v.rows if r.id == entry.card), None)
        name = (
            "旧底仓（M-010）"
            if entry.key == OLD
            else (f"{entry.card} {row.zh}" if row is not None else entry.card)
        )
        # the base book is a book, not a card under test: no result is said of it
        key = "" if row is None or entry.key == OLD else page.result_key(row)
        # a new record can change a card's result or name, and the lake can move, while main and the curves stay
        stamp = (
            v.repo.sha,
            basket._stamp(
                [x for x in (item, old) if x is not None], basket.market(reader)
            ),
            entry,
            name,
            key,
            tuple(_filed(f) for f in _read_files(reader, item)),
        )
        with self._lock:
            kept = self._kept.get(entry.key)
            if kept and kept[0] == stamp:
                return kept[1]
        c = case(entry, item, old, reader, self.desk._stood(item))
        book = next((b for b in self.returns.books(v) if b.key == item.key), None)
        out = body_of(
            c, d, reader, self.desk._stood, name, book, words.RESULT.get(key, "")
        )
        with self._lock:
            self._kept[entry.key] = (stamp, out)
        return out


def chosen(listed: Sequence[Entry], asked: str) -> Optional[Entry]:
    """The entry an address names: by its book's key, else by a card's id or the card's other book; None for none."""
    exact = next((e for e in listed if e.key == asked), None)
    if exact is not None or not asked:
        return exact
    stem = asked.partition(".")[0]
    return next((e for e in listed if stem in (e.card, e.key.partition(".")[0])), None)


def _read_files(reader: curves.Reader, item: basket.Item) -> List[Optional[Path]]:
    """The files a page of ``item`` is worked out from, beside the curves themselves."""
    lake = reader.data.parent
    return [
        LIST,
        item.saved,
        lake / basket.SPY,
        lake / basket.SPY.replace("symbol=SPY", "symbol=IEF"),
        *(
            lake / basket.FRED.format(x)
            for x in (basket.VIX, basket.RECESSION, basket.DOLLAR)
        ),
        lake / curves.LAKE_BILLS,
    ]


def _filed(path: Optional[Path]) -> tuple:
    """When a file was written and how long it is; () where it is not there."""
    try:
        said = Path(path).stat()
    except (OSError, TypeError):
        return ()
    return (said.st_mtime_ns, said.st_size)


def _button(e: Entry) -> str:
    return "旧底仓（M-010）" if e.key == OLD else e.key.partition(".")[0]
