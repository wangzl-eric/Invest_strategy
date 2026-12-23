"""策略篮子: tick saved strategies like a cart, see them held together (G278, 2026-12-23).

``/basket`` on the research home page. On the shelf stands every strategy whose recorded run saved its daily returns:

=====  ===============================================================================================================
pool   the entries of ``strategy_pool`` that are not retired, each with the book of its run
pass   the cards the home page calls 通过 (``pipeline.Row.outcome``, DX186); this module has no rule of its own
base   the book the team works from (:data:`BASE`)
rest   every other recorded run, each marked, behind a switch that starts off; never a train-sandbox curve
=====  ===============================================================================================================

The numbers are :mod:`alpha_research.portfolio.basket`'s; this module finds the saved series, words the results and keeps
the owner's list of baskets to come back to. **No strategy is run again, and nothing here touches the strategy pool:** a
candidate goes through the review, paper and live take the owner's word in chat.

That list is one file outside git (``data/strategy_baskets/baskets.jsonl``, or ``RESEARCH_BASKETS_FILE``), a line per
action, only ever appended to. It also holds which baskets were looked at: the best of many looks good by luck, so their
number goes into ``n_trials`` of a basket that becomes a card. Adding a line is the only write the home server takes; who
may send one is checked in :mod:`server`, what it may say in :meth:`Desk.post`.
"""

from __future__ import annotations

import json
import math
import os
import re
import threading
from dataclasses import dataclass, field, replace
from datetime import datetime
from itertools import combinations
from pathlib import Path
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Sequence, Tuple
from urllib.parse import parse_qs, urlencode

import pandas as pd

from alpha_research.portfolio import basket as bk
from alpha_research.research_pack.home import curves, page, pipeline, state
from alpha_research.research_pack.home.gitsrc import SGT

#: the book the team works from: five asset groups at equal risk, no gate (DX162). Id, name, its saved daily returns
BASE = (
    "M-020",
    "风险平价核心",
    "knowledge/studies/2026-12-12_base_book_components/results/daily.csv.gz#none-cash",
)
SPY = "data_lake/clean/yfinance/bars/etf_us/1d/symbol=SPY/part-000.parquet"
MOST = 12  # strategies in one basket
TIERS = {
    "pool": "池子里的",
    "pass": "通过的，还没进池子",
    "base": "现有底仓",
    "rest": "没通过或还没定论的",
}
ACTIONS = ("look", "keep", "drop")
#: the three curves: key, id in the lineage registry and name, colour, dash
LINES = {
    "basket": ("M-228 策略篮子：勾选的几条策略放在一起", "#1f5fbf", "solid"),
    "pool": ("M-229 现有池子：策略池里的几条放在一起", "#d97706", "solid"),
    "market": ("M-002 SPY 买入持有（标普 500）", "#8c8c8c", "dash"),
}
SHORT = {"basket": "篮子", "pool": "现有池子", "market": "标普 500"}
esc = page.esc


# ----------------------------------------------------------------------------- the shelf
@dataclass(frozen=True, eq=False)
class Item:
    """One saved book that can be ticked."""

    key: str  # in the address and in the list file
    name: str  # in every table
    what: str  # which saved book of the run it is
    daily: pd.Series  # its daily return above cash
    clock: str  # the hour its day ends at (alpha_research.portfolio.basket: two clocks)
    held: bool = True  # it can be held as it stands (DX163)
    tier: str = ""
    title: str = ""  # its card's line in Chinese


@dataclass
class Card:
    """One line of the shelf: a card (or a book without one) and the books its run saved."""

    tier: str
    card: str  # '' for the base book
    title: str
    pill: Tuple[str, str]
    items: List[Item] = field(default_factory=list)
    problem: str = ""  # why nothing can be ticked


def _long_only(reader: curves.Reader, file: Path) -> bool:
    return (
        file.exists()
        and float(reader._parquet(file).select_dtypes("number").min().min()) >= -1e-9
    )


def saved_books(
    c: curves.Cover, reader: curves.Reader, key: str, name: str, tier: str
) -> List[Item]:
    """The books a recorded run saved, those that can be held first. Nothing is computed but the bill rate taken off."""
    run = (reader.data / c.path).parent
    if c.kind != "screen":  # one book, as total return; its day ends at the close
        if c.daily is None or not (c.above_cash or c.cash is not None):
            return []
        daily = c.daily
        if not c.above_cash:
            daily = daily - c.cash.reindex(daily.index).fillna(0.0)
        what = {"review": "正式评审的账", "condition": "加了门控的账"}.get(c.kind, "研究里存下来的账")
        weights = {
            "review": run / "weights.parquet",
            "condition": run.parent / "03_scores/weights_gated.parquet",
        }.get(c.kind)
        if weights is not None and _long_only(reader, weights):
            what += "，只做多"
        return [Item(key, name, what, daily, "close", True, tier)]
    futures = (
        reader._json(run.parents[1] / "signal_eval.json").get("asset_class")
        == "futures"
    )
    long, short = [], []
    for file in sorted(run.glob("portfolio_*.parquet")):
        book = file.stem[len("portfolio_") :]
        top = re.fullmatch(r"top_(\d+)", book)
        if book not in ("signal", "long_flat") and not top:
            continue  # portfolio_equal_weight is what the screen compared with
        daily = reader._parquet(file)["net"].dropna()
        if book == "signal":
            what = "多空" + ("，期货" if futures else "")
            short.append(
                Item(f"{key}.ls", f"{name} 多空", what, daily, "open", futures, tier)
            )
        else:
            what = f"只做多，排在最前的 {top[1]} 只" if top else "只做多，有信号才买"
            long.append(
                Item(f"{key}.long", f"{name} 只做多", what, daily, "open", True, tier)
            )
    return long + short


def shelf(
    v: state.View, reader: curves.Reader, base: Optional[pd.Series]
) -> List[Card]:
    """Everything that can be ticked, tier by tier."""
    out: List[Card] = []
    pooled = set()
    titles = {r.id: r.zh or r.slug for r in v.rows}

    def put(tier, c, card, title, pill, key, name) -> None:
        line = Card(tier, card, title, pill)
        try:
            books = saved_books(c, reader, key, name, tier) if c else []
            line.items = [replace(b, title=title) for b in books]
        except (OSError, KeyError, ValueError) as exc:
            line.problem = c.problem or f"读不出来：{type(exc).__name__}"
        if not line.items and not line.problem:
            line.problem = (c.problem if c else "账本里没有它的运行") or "没有国库券利率，算不出超过现金的收益"
        out.append(line)

    for p in v.pool:
        if p["state"] == "retired":
            continue
        c = next((x for x in v.covers.values() if x.run == p["run"]), None)
        pooled.add(c.card if c else "")
        short = re.split("[：（]", c.model_name)[0] if c and c.model else ""
        put(
            "pool",
            c,
            c.card if c else "",
            titles.get(c.card, "") if c else p["strategy_id"],
            ("blocked", "策略池：" + pipeline.POOL_ZH.get(p["state"], p["state"])),
            c.model if short else p["strategy_id"],
            f"{c.model} {short}" if short else p["strategy_id"],
        )
    for r in v.rows:
        c = v.covers.get(r.id)
        if c is None or c.sandbox or r.id in pooled:
            continue
        done = pipeline.OUTCOME_ZH.get(r.outcome)  # '' = tested, and still open
        put(
            "pass" if r.outcome == "pass" else "rest",
            c,
            r.id,
            titles[r.id],
            (r.outcome, done) if done else ("other", "还没定论"),
            r.id,
            r.id,
        )
    line = Card("base", "", "五个资产袋等风险，不带门控（旧底仓去掉四个开关）", ("lead", "底仓"))
    if base is None:
        line.problem = "存下来的每日收益读不到"
    else:
        name = f"{BASE[0]} {BASE[1]}"
        line.items = [Item(BASE[0], name, "研究里存下来的账，只做多", base, "close", True, "base")]
    out.append(line)
    return sorted(out, key=lambda x: (list(TIERS).index(x.tier), x.card))


def market(reader: curves.Reader) -> Optional[pd.Series]:
    """SPY's daily return above cash, or None where there is no lake."""
    file = reader.data.parent / SPY
    if not file.exists():
        return None
    d = reader._parquet(file)
    r = pd.Series(
        d["ret_total"].astype(float).to_numpy(), pd.to_datetime(d["session_date"])
    )
    bills = reader._lake_bills(r.index)
    return None if bills is None else (r - bills).dropna()


# ----------------------------------------------------------------------------- one basket
@dataclass
class Result:
    """All the page shows of one basket, over the years its strategies and the pool share."""

    chosen: List[Item]
    pool: List[Item]
    method: str
    frame: pd.DataFrame
    held: bk.Basket
    before: Optional[bk.Basket]  # the pool, weighted the same way
    lines: pd.DataFrame  # the curves, each at 10% volatility: LINES' keys
    times: Dict[str, float]  # their vol_times
    table: pd.DataFrame  # bk.numbers of the lines
    own: pd.DataFrame  # and of each strategy by itself
    corr: Dict[str, bk.CorrTable]
    added: List[Tuple[Item, bk.Added]]  # each newcomer against the pool
    beside: List[Tuple[Item, bk.Added]]  # and against the base book
    bad_months: int
    notes: List[str]

    @property
    def names(self) -> List[str]:
        return [i.name for i in self.chosen]

    @property
    def span(self) -> Tuple[str, str]:
        return f"{self.frame.index[0]:%Y-%m-%d}", f"{self.frame.index[-1]:%Y-%m-%d}"

    @property
    def months(self) -> int:
        return self.corr["month"].n


def _at_target(daily: pd.DataFrame) -> pd.DataFrame:
    return daily * (bk.TARGET / (daily.std() * bk.YEAR))


def work(
    chosen: Sequence[Item],
    pool: Sequence[Item],
    base: Optional[Item],
    mkt: Optional[pd.Series],
    method: str,
) -> Result:
    """The basket, the pool and each newcomer. Raises :class:`bk.BasketError` with the sentence the page shows."""
    if len(chosen) > MOST:
        raise bk.BasketError(f"一次最多放 {MOST} 条")
    notes: List[str] = []
    pool = list(pool)
    everyone = {i.name: i for i in [*chosen, *pool, *([base] if base else [])]}
    clocks = {n: i.clock for n, i in everyone.items()}
    try:
        frame = bk.align({i.name: i.daily for i in [*chosen, *pool]})
    except bk.BasketError as exc:
        if all(p in chosen for p in pool):
            raise
        frame, pool = bk.align({i.name: i.daily for i in chosen}), []
        notes.append(f"没有和现有池子比：{exc}")
    names = [i.name for i in chosen]
    held = bk.basket(frame[names], method, clocks)
    lines, times = {"basket": held.daily}, {"basket": held.vol_times}
    before = None
    if pool:
        before = bk.basket(frame[[p.name for p in pool]], method, clocks)
        lines["pool"], times["pool"] = before.daily, before.vol_times
    if mkt is None:
        notes.append("这台电脑上没有标普 500 的数据，和它有关的几格是空的")
    elif mkt.reindex(frame.index).isna().mean() > bk.MARKET_MISSING:
        mkt = None
        notes.append("标普 500 的数据盖不住这些年份，和它有关的几格是空的")
    else:
        spy = mkt.reindex(frame.index).fillna(0.0).to_frame("market")
        lines["market"] = _at_target(spy)["market"]

    def against(rest: Sequence[Item]) -> List[Tuple[Item, bk.Added]]:
        out = []
        for i in chosen:
            if not rest or i in rest:
                continue
            series = {r.name: frame.get(r.name, r.daily) for r in rest}
            series[i.name] = frame[i.name]
            try:
                got = bk.against_pool(i.name, series, mkt, method, clocks)
            except bk.BasketError as exc:
                notes.append(f"{i.name} 没有和{'、'.join(r.name for r in rest)}比：{exc}")
                continue
            out.append((i, got))
        return out

    each = _at_target(
        frame[names]
    )  # as against_pool takes them: a month's compounding depends on the size
    corr = bk.correlations(each, mkt)
    drawn = pd.DataFrame(lines)
    return Result(
        chosen=list(chosen),
        pool=pool,
        method=method,
        frame=frame,
        held=held,
        before=before,
        lines=drawn,
        times=times,
        table=bk.numbers(drawn, mkt, times),
        own=bk.numbers(each, mkt),
        corr=corr,
        added=against(pool),
        beside=against([base] if base else []),
        bad_months=corr["worst"].n if "worst" in corr else 0,
        notes=notes,
    )


# ----------------------------------------------------------------------------- words
def _no(x: Any) -> bool:
    return x is None or not math.isfinite(float(x))


def _two(x: Any) -> str:
    return "—" if _no(x) else f"{x:.2f}"


def _signed(x: Any) -> str:
    return "—" if _no(x) else f"{x:+.2f}"


def _pct(x: Any) -> str:
    return page._pct(None if _no(x) else float(x))


def _names(names: Sequence[str]) -> str:
    return "、".join(esc(n) for n in names)


def _apart(new: float, old: float) -> str:
    """How far one Sharpe ratio is from another, read off the two decimals the page shows."""
    d = round(new, 2) - round(old, 2)
    return "一样" if abs(d) < 0.005 else f"{'高' if d > 0 else '低'} {abs(d):.2f}"


def _in_a_fall(new: float, old: float, words: Tuple[str, str, str]) -> str:
    """The word for worse, the same or better in the market's bad months, by the one decimal of a percent the page shows."""
    a, b = round(100 * new, 1), round(100 * old, 1)
    return words[1 + (a > b) - (a < b)]


def _moves(r: float) -> str:
    """A correlation in words. Words only: no rule hangs on these cuts."""
    if r <= -0.2:
        return "常常反着动"
    for cut, word in ((0.2, "基本各走各的"), (0.5, "有一部分一起动"), (0.8, "大部分时候一起动")):
        if r < cut:
            return word
    return "几乎是同一条"


def _trough(daily: pd.Series) -> str:
    g = (1 + daily).cumprod()
    return f"{(g / g.cummax()).idxmin():%Y-%m}"


ROWS = (
    ("夏普", "sharpe", _two),
    ("每年比现金多赚", "cagr", _pct),
    ("最大回撤", "max_dd", _pct),
    ("卡玛", "calmar", _two),
    ("最差一个月", "worst_month", _pct),
    ("标普大跌时，月均", "bad", _pct),
    ("对标普的贝塔", "beta", _two),
)


def _panel(title: str, sub: str, body: str) -> str:
    return f'<section class="panel"><div class="phead"><h2>{title}</h2><p class="sub">{sub}</p></div>{body}</section>'


def _answers(r: Result) -> str:
    """The question the page is for, answered in one line."""
    said: Dict[str, List[str]] = {}
    for i, a in r.added:
        said.setdefault(_verdict(i, a, "池子")[0], []).append(i.name)
    if not said:
        return ""
    line = "；".join(f"{_names(names)}，{answer}" for answer, names in said.items())
    return f"<p>值不值得加进池子：{line}。</p>"


def _summary(r: Result, looked: int, button: str) -> str:
    """The first thing read: one sentence, then the key numbers side by side."""
    t = r.table
    mine = t.loc["basket"]
    head = f"篮子的夏普 {_two(mine['sharpe'])}，最大回撤 {_pct(mine['max_dd'])}"
    if set(r.chosen) == set(r.pool):
        head = f"篮子就是现有池子：夏普 {_two(mine['sharpe'])}，最大回撤 {_pct(mine['max_dd'])}"
    elif r.pool:
        p = t.loc["pool"]
        gap = _apart(mine["sharpe"], p["sharpe"])
        head += f"；现有池子 {_two(p['sharpe'])}，{_pct(p['max_dd'])}。篮子的夏普" + (
            "和池子一样" if gap == "一样" else f"比池子{gap}"
        )
    warns = []
    if r.months < bk.SHORT_MONTHS:
        warns.append(f"共同的年份只有 {r.months} 个月，下面的数都很不准。")
    failed = [i.name for i in r.chosen if i.tier == "rest"]
    if failed:
        warns.append(f"{_names(failed)}：检验没通过或还没定论，只供比较。")
    unheld = [i.name for i in r.chosen if not i.held]
    if unheld:
        warns.append(f"{_names(unheld)}：按 DX163 不能照着持有，只作比较。")
    warns += [esc(n) + "。" for n in r.notes]
    cols = [k for k in SHORT if k in t.index]
    body = [[zh, *(show(t.at[k, key]) for k in cols)] for zh, key, show in ROWS]
    first = {
        "basket": _pct(r.held.vol_before),
        "pool": _pct(r.before.vol_before) if r.before else "—",
        "market": "—",
    }
    body.append(["合起来的波动，调到 10% 之前", *(first[k] for k in cols)])
    means = "只有一条策略，还没有分散。"
    if len(r.chosen) > 1:
        means = f"{len(r.chosen)} 条放在一起，合起来的波动是 {_pct(r.held.vol_before)}" + (
            "：互相抵消掉一部分，所以要再放大到 10%。" if bk.WEIGHTINGS[r.method].same_vol else "。"
        )
    if r.pool and r.bad_months:
        mine_bad, pool_bad = mine["bad"], t.at["pool", "bad"]
        words = ("篮子不如池子扛跌", "两边差不多", "篮子更扛跌")
        means += (
            f"标普最差的 {r.bad_months} 个月里，篮子平均每月 {_pct(mine_bad)}，池子 {_pct(pool_bad)}："
            f"大跌的时候{_in_a_fall(mine_bad, pool_bad, words)}。"
        )
    first_day, last_day = r.span
    count = "只有一条策略，不算一个篮子，看了不计数。"
    if looked:
        count = (
            f"到现在看过 {looked} 个不同的篮子。看得越多，最好的那个越可能只是运气；"
            "哪个篮子要写成卡片，这个数要算进试验次数（n_trials）。"
        )
    return _panel(
        "结果",
        f"样本内 · {first_day} 到 {last_day}，共 {r.months} 个月 · 都调到一年 10% 波动 · {esc(bk.WEIGHTINGS[r.method].zh)}",
        f'<div class="bkhead"><p class="bksay">{head}。</p>{button}</div>'
        + _answers(r)
        + f'<p class="small">篮子里：{_names(r.names)}</p>'
        + "".join(f'<p class="warn small">{w}</p>' for w in warns)
        + page._table(["表 1", *(SHORT[k] for k in cols)], body, 1)
        + page._read(
            "三列冒的险一样大，可以直接比。夏普：每冒一份险，比现金多赚几份。卡玛：每年多赚的除以最大回撤。"
            "标普大跌时，月均：标普最差的十分之一个月里，平均每月赚赔多少。贝塔：标普动 1%，它平均跟着动百分之几"
            "（标普自己调到 10% 波动后仓位不满，所以不是 1）。",
            means,
        )
        + f'<p class="mute small">{count}</p>',
    )


def _chart(r: Result) -> str:
    from knowledge.shared.book_chart import BookSpec, book_chart

    said = {
        "basket": f"{bk.WEIGHTINGS[r.method].zh}：{'、'.join(r.names)}",
        "pool": f"池子里现在有：{'、'.join(i.name for i in r.pool)}",
        "market": "只拿 SPY，不调仓",
    }
    specs = {
        k: BookSpec(
            name,
            said[k],
            color,
            dash=dash,
            main=k == "basket",
            excess=True,
            vol_times=r.times.get(k, 1.0),
        )
        for k, (name, color, dash) in LINES.items()
        if k in r.lines
    }
    frag = book_chart(
        r.lines,
        specs,
        same_vol="open" if len(specs) > 1 else "off",
        element_id="bkchart",
        fig_label="图 1",
        table_label="表 2",
        caption="样本内：篮子和它的比较对象，超过现金的部分。",
    )
    deep = [
        f"{SHORT[k]}{' ' * SHORT[k][-1].isascii()}最深跌到 {_pct(r.table.at[k, 'max_dd'])}"
        f"（{_trough(r.lines[k])} 见底）"
        for k in r.lines
    ]
    return _panel(
        "曲线",
        "样本内，没有重新跑任何策略",
        f'<div class="bcw">{frag}</div>'
        + page._read(
            "蓝线是篮子，橙线是现有池子，灰虚线是标普 500，都调到一年 10% 波动：线越陡，夏普越高。"
            "改起点，图和它下面的表 2 会重算，页面上别的数不变。",
            "；".join(deep) + "。",
        ),
    )


def _too_much(a: bk.Added) -> bool:
    """Holding it at equal weight lowers the Sharpe ratio, in the two decimals the page shows."""
    return _apart(a.after["sharpe"], a.before["sharpe"])[0] == "低"


def _verdict(i: Item, a: bk.Added, rest: str) -> Tuple[str, str]:
    """(the answer, why) for one newcomer. Only a strategy that passed and can be held is ever told it is worth adding."""
    own, now, after = a.own["sharpe"], a.before["sharpe"], a.after["sharpe"]
    why = f"它自己的夏普 {_two(own)}，门槛 {_two(a.line)}，"
    lost = (
        now <= 0
    )  # then the hurdle still tells what a little of it does, but not what a lot does
    if lost:
        why = f"这段年份里{rest}自己就没赚到钱，门槛只能当参考。" + why
    if not a.clears:
        much = f"放一点点进去，{rest}的夏普就会变低。" if lost else f"放多少进去，{rest}的夏普都会变低。"
        return "不值得加", why + "没到门槛：" + much
    lucky = a.t < 2
    why += f"高出 {_two(a.gap)}（t {a.t:.1f}" + ("，到 2 左右才不像运气）。" if lucky else "，不太像运气）。")
    little = a.little["sharpe"]
    step = (
        f"还是 {_two(now)}"
        if _apart(little, now) == "一样"
        else f"从 {_two(now)} 到 {_two(little)}"
    )
    why += f"放一成进去，{rest}的夏普{step}；等权放进去（占 {a.share:.0%}）"
    if _too_much(a):
        why += f"反而是 {_two(after)}：放多了。"
    else:
        same = _apart(after, now) == "一样"
        why += f"{'还是' if same else '到'} {_two(after)}。"
    if lucky:
        return "过了门槛，但高出的部分可能只是运气", why
    if i.tier == "rest":
        return "过了门槛，可是它的检验没通过或还没定论，先不能加", why
    if not i.held:
        return "过了门槛，可是按 DX163 不能照着持有，只作比较", why
    return "过了门槛，值得加一点", why


def _newcomer(i: Item, a: bk.Added, rest: str) -> str:
    answer, why = _verdict(i, a, rest)
    books = (a.before, a.little, a.after, a.own)
    rows = [
        [zh, *(show(b[key]) for b in books)]
        for zh, key, show in ROWS
        if key not in ("cagr", "beta")
    ]
    seen = [
        [
            zh,
            _signed(c.value),
            f"{_signed(c.low)} 到 {_signed(c.high)}",
            f"{c.n} {'天' if kind == 'day' else '个月'}",
        ]
        for kind, zh in bk.KINDS.items()
        if (c := a.corr.get(kind))
    ]
    bad = ""
    if not _no(a.own["bad"]):
        words = ("它帮不上忙", "两边差不多", "它更扛跌")
        bad = (
            f"标普大跌的月份，它平均每月 {_pct(a.own['bad'])}，{rest} {_pct(a.before['bad'])}："
            f"那时候{_in_a_fall(a.own['bad'], a.before['bad'], words)}。"
        )
    return (
        f'<div class="bknew"><h3>{esc(i.name)}</h3><p><b>{answer}。</b>{why}{bad}</p>'
        + page._table(["", rest, "放一成", "等权放", "它自己"], rows, 1)
        + page._table([f"和{rest}的相关", "相关", "95% 范围", "用了"], seen, 1)
        + "</div>"
    )


def _worth(r: Result) -> str:
    inside = "、".join(esc(i.name) for i in r.pool)
    if not r.added:
        why = (
            "勾一条池子以外的策略，这里就会算它值不值得加进去。"
            if r.pool
            else "没有现有池子可以比：池子是空的，或者和勾选的几条没有足够的共同年份。"
        )
        return _panel("值不值得加进池子", "", f'<p class="mute">{why}</p>')
    over = [i.name for i, a in r.added if a.clears]
    much = [i.name for i, a in r.added if a.clears and _too_much(a)]
    means = f"过门槛的：{_names(over)}。" if over else "没有一条过门槛。"
    if much:
        means += f"{_names(much)}等权放进去反而拉低夏普：过门槛只说明放一点点有用，不说明能和池子平分。"
    blocks = "".join(_newcomer(i, a, "池子") for i, a in r.added)
    beside = (
        page._fold(
            "bk-base",
            f"不和池子比，改和现有底仓（{BASE[0]} {BASE[1]}）比",
            '<div class="bkgrid">'
            + "".join(_newcomer(i, a, "底仓") for i, a in r.beside)
            + "</div>",
        )
        if r.beside
        else ""
    )
    return _panel(
        "值不值得加进池子",
        f"每条都和整个池子比；池子里现在有：{inside}",
        f'<div class="bkgrid">{blocks}</div>'
        + page._read(
            "一条策略自己不强，也可能值得放。门槛 = 它和池子的相关 × 池子的夏普；它自己的夏普高过门槛，放一点点进去，"
            "池子的夏普就会变高。相关越低，门槛越低，所以光过门槛不难，还要看高出的部分像不像运气（t）。"
            "大跌的月份单看一次：平时各走各的、大跌时一起跌，等于没有分散。",
            means,
        )
        + beside,
    )


def _matrix(t: bk.CorrTable, names: Sequence[str]) -> str:
    def cell(a: str, b: str) -> str:
        if a == b:
            return '<td class="n mute">—</td>'
        c = t.of(a, b)
        if _no(c.value):
            return '<td class="n mute">—</td>'
        tone = "248,113,113" if c.value > 0 else "77,166,255"
        return (
            f'<td class="n" style="background:rgba({tone},{0.42 * abs(c.value):.2f})">{_signed(c.value)}'
            f'<span class="bkci">{_signed(c.low)} 到 {_signed(c.high)}</span></td>'
        )

    head = "".join(f'<th class="n">{esc(n)}</th>' for n in names)
    body = "".join(
        f'<tr><td>{esc(a)}</td>{"".join(cell(a, b) for b in names)}</tr>' for a in names
    )
    return f'<div class="scroll"><table class="bkm"><tr><th></th>{head}</tr>{body}</table></div>'


def _together(r: Result) -> str:
    if len(r.chosen) < 2:
        return ""
    month = r.corr["month"]
    pairs = sorted(
        ((month.of(a, b), a, b) for a, b in combinations(r.names, 2)),
        key=lambda x: x[0].value,
    )
    (low, a, b), (high, c, d) = pairs[0], pairs[-1]
    if len(pairs) == 1:
        means = f"{esc(a)} 和 {esc(b)} 的每月相关是 {_signed(low.value)}（{_moves(low.value)}）。"
        if "worst" in r.corr:
            bad = r.corr["worst"].of(a, b)
            means += (
                f"标普最差的 {bad.n} 个月里是 {_signed(bad.value)}，可是月份少，范围宽"
                f"（{_signed(bad.low)} 到 {_signed(bad.high)}），只能当参考。"
            )
    else:
        means = (
            f"最不像的是 {esc(a)} 和 {esc(b)}（{_signed(low.value)}，{_moves(low.value)}），"
            f"最像的是 {esc(c)} 和 {esc(d)}（{_signed(high.value)}，{_moves(high.value)}）。"
        )
    more = {
        "worst": f"只看标普最差的 {r.bad_months} 个月",
        "beyond_market": "去掉跟着大盘动的部分以后",
        "day": "按每天算（会偏低：有的账按开盘记，有的按收盘记，同一天只重叠一部分）",
    }
    return _panel(
        "两两之间一起动吗",
        f"每月收益的相关，{month.n} 个月，样本内",
        _matrix(month, r.names)
        + page._read(
            "+1 是同涨同跌，0 是各走各的，-1 是正好相反。红色一起动，蓝色反着动，颜色越深越强。小字是 95% 的范围。",
            means,
        )
        + "".join(
            page._fold(f"bk-{k}", zh, _matrix(r.corr[k], r.names))
            for k, zh in more.items()
            if k in r.corr
        ),
    )


def _weights(r: Result) -> str:
    h = r.held
    rows = [
        [
            esc(i.name),
            f'{esc(i.what)}<br><span class="mute">{esc(i.title)}</span>',
            f"{h.weights[i.name]:.0%}",
            f"{h.risk[i.name]:.0%}",
            f"{h.times[i.name]:.2f} 倍",
            _two(r.own.at[i.name, "sharpe"]),
            _pct(r.own.at[i.name, "max_dd"]),
            f"{i.daily.index[0]:%Y-%m} 到 {i.daily.index[-1]:%Y-%m}",
        ]
        for i in r.chosen
    ]
    big = h.times.idxmax()
    way = bk.WEIGHTINGS[r.method]
    aim = "；相关先往 0 收一点再求比例，免得太信这一段历史，所以只是接近这个目标" if way.shrunk else ""
    return _panel(
        "每条放多少",
        f"{esc(way.zh)}：{esc(way.how)}{aim}",
        '<div class="bksize">'
        + page._table(
            ["表 3", "哪一本账", "占比", "占多少风险", "放大", "自己的夏普", "自己的最大回撤", "存下来的年份"],
            rows,
            2,
        )
        + "</div>"
        + page._read(
            "占比是分到的份额，占多少风险是它给篮子的波动出了几成。放大：和存下来的那本账比，要拿几倍的仓位；超过 1 倍就是加杠杆，要借钱。"
            "自己的夏普和回撤，是它单独调到 10% 波动、在同一段年份里的数。占比和放大都是看着这段年份算的，当年并不知道（样本内）。",
            f"放得最大的是 {esc(big)}，{h.times[big]:.2f} 倍"
            + ("，是加了杠杆的；借钱只按国库券利率算，实际会更贵。" if h.times[big] > 1 else "，没有加杠杆。"),
        ),
    )


def _method_notes(r: Result) -> str:
    first = r.span
    lines = [
        "只用跑完时存下来的每日收益，没有重跑，也没有接长。2025-09-30 以后的数一律不用。",
        f"所有的数都用同一段共同的年份：{first[0]} 到 {first[1]}。",
        "每条自己的交易成本已经扣掉。比例固定，每天调回去；几条策略之间调仓的成本没有算。",
        "等风险贡献和最小波动：相关用 Ledoit-Wolf 往 0 收过再求比例，和仓库里的分配器一样；表里的波动和风险占比用没收过的。",
        "相关按月算。筛选的账从开盘记到开盘，评审的账从收盘记到收盘，同一天只重叠一部分，按天算会偏低。",
        "95% 的范围和 t 都用公式算（Fisher z），没有模拟，也没有重抽。",
        "门槛的来源：Benhamou 和 Guez（2018，arXiv:1807.09864）命题 3，只做多、不加杠杆时该不该放进一个资产。",
        "“去掉大盘以后”：两边都先减去跟着标普动的那部分，再算相关。",
    ]
    if abs(r.held.vol_times - 1) > 0.001:
        extra = r.table.at["basket", "sharpe"] * (r.held.vol_times - 1)
        lines.append(
            "这个篮子里有的账按开盘记、有的按收盘记，所以合起来的波动用每月的相关算。" f"要是按天算，夏普会被抬高 {abs(extra):.2f}。"
        )
    return page._fold(
        "bk-how", "怎么算的", "<ul>" + "".join(f"<li>{x}</li>" for x in lines) + "</ul>"
    )


# ----------------------------------------------------------------------------- the list file
Basket = Tuple[FrozenSet[str], str]  # the strategies' keys and the weighting


def _told(lines: Sequence[dict]) -> Tuple[set, Dict[Basket, dict]]:
    """(the different baskets looked at, the ones on the list now with the line that put them there)."""
    seen, kept = set(), {}
    for x in lines:
        basket = (frozenset(x["s"]), x["w"])
        if len(basket[0]) > 1:
            seen.add(basket)
        if x["do"] == "keep":
            kept[basket] = x
        elif x["do"] == "drop":
            kept.pop(basket, None)
    return seen, kept


def _address(keys: Sequence[str], method: str, everything: bool) -> str:
    asked = [("go", "1"), ("w", method), *(("s", k) for k in keys)]
    return "/basket?" + urlencode(asked + ([("all", "1")] if everything else []))


def _button(do: str, words: str, keys: Sequence[str], method: str) -> str:
    said = json.dumps({"s": list(keys), "w": method})
    return f'<button type="button" class="bkb" data-do="{do}" data-basket="{esc(said)}">{words}</button>'


def _list_html(kept: Dict[Basket, dict], lost: int, base: str) -> str:
    rows = []
    for x in reversed(list(kept.values())):
        mine, pool = x.get("basket") or {}, x.get("pool") or {}
        rows.append(
            [
                esc(str(x.get("at", ""))[:10]),
                f'<a href="{esc(base + _address(x["s"], x["w"], bool(x.get("all"))))}">{_names(x.get("names") or x["s"])}</a>',
                esc(bk.WEIGHTINGS[x["w"]].zh if x["w"] in bk.WEIGHTINGS else x["w"]),
                _two(mine.get("sharpe")),
                _two(pool.get("sharpe")),
                _pct(mine.get("max_dd")),
                _button("drop", "拿掉", x["s"], x["w"]),
            ]
        )
    body = (
        page._table(["记的日子", "策略", "怎么分配", "夏普", "当时的池子", "最大回撤", ""], rows, 3)
        if rows
        else '<p class="mute">还没有记过。</p>'
    )
    if lost:
        body += f'<p class="warn small">备选单文件里有 {lost} 行读不出来，没有算进来。</p>'
    return _panel(
        "备选单",
        "你记下来、以后再看的篮子；点名字重新打开",
        body + '<p class="mute small">这里只是记下来，不会改策略池。要成候选，先走正式评审；要上模拟盘或实盘，要你在对话里说。</p>',
    )


class Desk:
    """The tab: its page and the lines of its file."""

    def __init__(self, home: Any, data: Path):
        self.reader = curves.Reader(data)
        self.blob: Callable[[state.Repo, str], bytes] = home._blob
        self.file = Path(
            os.getenv("RESEARCH_BASKETS_FILE")
            or data / "strategy_baskets/baskets.jsonl"
        )
        self._lock = threading.Lock()
        self._base: Tuple[str, Optional[pd.Series]] = ("", None)

    # ------------------------------------------------------------------ sources
    def cards(self, v: state.View) -> List[Card]:
        if self._base[0] != v.repo.sha:
            try:
                daily = curves.series(lambda p: self.blob(v.repo, p), BASE[2]).dropna()
            except (OSError, ValueError):
                daily = None
            self._base = (v.repo.sha, daily)
        return shelf(v, self.reader, self._base[1])

    def lines(self) -> Tuple[List[dict], int]:
        """The file's lines, and how many of them could not be read."""
        if not self.file.exists():
            return [], 0
        out, lost = [], 0
        for raw in self.file.read_text(encoding="utf-8").splitlines():
            try:
                x = json.loads(raw)
                ok = x["do"] in ACTIONS and isinstance(x["w"], str)
                ok = ok and isinstance(x["s"], list) and x["s"]
                ok = ok and all(isinstance(k, str) for k in x["s"])
            except (ValueError, KeyError, TypeError):
                ok = False
            if ok:
                out.append(x)
            else:
                lost += 1
        return out, lost

    def _work(self, cards: Sequence[Card], chosen: Sequence[Item], method: str):
        items = [i for c in cards for i in c.items]
        return work(
            chosen,
            [i for i in items if i.tier == "pool"],
            next((i for i in items if i.tier == "base"), None),
            market(self.reader),
            method,
        )

    # ------------------------------------------------------------------ the page
    def page(self, v: state.View, links: page.Links, query: str) -> str:
        """The page, or with ``part=1`` only its results. A read: opening an address never writes."""
        asked = parse_qs(query)
        cards = self.cards(v)
        everything = "all" in asked
        there = {
            i.key: i for c in cards for i in c.items if everything or c.tier != "rest"
        }
        if "go" in asked:
            keys = list(dict.fromkeys(asked.get("s", [])))
        else:  # first open: the pool and what passed, or from a card's own page that card, in the form that can be held
            one = asked.get("card", [""])[0]
            keys = [
                c.items[0].key
                for c in cards
                if c.items
                and (c.tier == "pool" or (c.card == one if one else c.tier == "pass"))
            ]
            if one and one not in {c.card for c in cards if c.items}:
                keys.append(one)  # nothing of it can be ticked: the page says so
        method = (asked.get("w") or [bk.DEFAULT])[0]
        if method not in bk.WEIGHTINGS:
            method = bk.DEFAULT
        chosen = [i for k, i in there.items() if k in keys]
        gone = [k for k in keys if k not in there]
        out = self._results(cards, chosen, method, everything, gone, links.base)
        if "part" in asked:
            return page.scope(out)
        return self._whole(
            v, links, cards, {i.key for i in chosen}, method, everything, out
        )

    def _results(self, cards, chosen, method, everything, gone, base) -> str:
        lines, lost = self.lines()
        seen, kept = _told(lines)
        out = ""
        if gone:
            out += (
                f'<p class="warn small">这几条现在不在货架上，没有算进来：{_names(gone)}。'
                "没通过、还没定论的，要先打开挑策略下面的开关。</p>"
            )
        if not chosen:
            out += _panel("结果", "", "<p>勾一条或几条策略，马上算出放在一起的结果。</p>")
        else:
            keys = [i.key for i in chosen]
            basket = (frozenset(keys), method)
            looked = len(seen | {basket}) if len(keys) > 1 else 0
            button = (
                _button("drop", "已在备选单，拿掉", keys, method)
                if basket in kept
                else _button("keep", "记进备选单", keys, method)
            )
            try:
                r = self._work(cards, chosen, method)
                out += (
                    _summary(r, looked, button)
                    + _chart(r)
                    + _worth(r)
                    + _together(r)
                    + _weights(r)
                    + _method_notes(r)
                )
            except bk.BasketError as exc:
                out += _panel("结果", "", f'<p class="warn">算不了：{esc(exc)}</p>')
        return out + _list_html(kept, lost, base)

    def _whole(self, v, links, cards, ticked, method, everything, results) -> str:
        from knowledge.shared.book_chart import plotly_script

        body = (
            f'<div class="thead"><div class="idl"><a href="{esc(links.base + "/#gal")}">← 研究主页</a>　策略篮子</div>'
            "<h1>策略篮子：挑几条策略，看放在一起怎么样</h1>"
            '<p class="small">一条策略自己不强，也可能值得放进池子，前提是它和池子不一起动。勾选几条，结果马上重算。'
            "全部是样本内的数，用来挑和比，不能证明以后也这样。</p></div>"
            f'<style>{CSS}</style><div class="bkcols">'
            + _shelf_html(cards, ticked, method, everything, links)
            + f'<div class="bkout" id="rh-bkout">{results}</div></div>'
        )
        stamp = f"读取时间 {v.now:%Y-%m-%d %H:%M:%S}；刷新页面就重新读一遍"
        return page._shell(
            "策略篮子",
            page._top(
                stamp,
                True,
                links.base + "/",
                tabs=False,
                findings=links.base + "/findings",
                basket=links.base + "/basket",
            )
            + f'<div class="rh-panes"><div class="rh-pane rh-solo">{page.scope(body)}</div></div>',
            SCRIPT,
            head=plotly_script(),
        )

    # ------------------------------------------------------------------ the one write
    def _append(self, line: dict) -> None:
        folder = self.file.parent
        if not folder.exists():
            # git must not see it: the list can hold numbers of licensed data, the repository is public, and the checkout
            # the data live in can be older than the line about this folder in its .gitignore
            folder.mkdir(parents=True)
            (folder / ".gitignore").write_text("*\n", encoding="utf-8")
        with open(self.file, "a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")

    def post(self, v: state.View, what: str, body: bytes) -> Tuple[int, Dict[str, Any]]:
        """Add one line to the file: ``{"s": [keys], "w": weighting}`` and nothing else. The numbers are computed here,
        never taken from the page. A line that would change nothing is not written."""
        try:
            asked = json.loads(body.decode("utf-8"))
        except ValueError:
            asked = None
        if (
            what not in ACTIONS
            or not isinstance(asked, dict)
            or set(asked) != {"s", "w"}
            or asked["w"] not in tuple(bk.WEIGHTINGS)
            or not isinstance(asked["s"], list)
            or not 0 < len(asked["s"]) <= MOST
            or not all(isinstance(k, str) for k in asked["s"])
            or len(set(asked["s"])) != len(asked["s"])
        ):
            return 400, {"why": "内容不是一个篮子"}
        keys, method = asked["s"], asked["w"]
        line: Dict[str, Any] = {
            "at": f"{datetime.now(SGT):%Y-%m-%dT%H:%M:%S%z}",
            "do": what,
            "s": keys,
            "w": method,
        }
        if (
            what != "drop"
        ):  # a basket can be taken off after one of its strategies has left the shelf
            cards = self.cards(v)
            there = {i.key: i for c in cards for i in c.items}
            if not set(keys) <= set(there):
                return 400, {"why": "有的策略不在货架上"}
            if what == "keep":
                try:
                    r = self._work(cards, [there[k] for k in keys], method)
                except bk.BasketError as exc:
                    return 400, {"why": str(exc)}
                line.update(_record(r, v.repo.sha))
        basket = (frozenset(keys), method)
        with self._lock:
            seen, kept = _told(self.lines()[0])
            new = {
                "look": len(keys) > 1 and basket not in seen,
                "keep": basket not in kept,
                "drop": basket in kept,
            }[what]
            if new:
                if what == "keep":
                    line["looked"] = (
                        len(seen | {basket}) if len(keys) > 1 else len(seen)
                    )
                self._append(line)
        return 200, {"ok": True, "new": new}


def _record(r: Result, sha: str) -> Dict[str, Any]:
    """What the page showed when the basket was put on the list."""

    def book(name: str) -> Dict[str, Optional[float]]:
        row = r.table.loc[name]
        return {k: None if _no(row[k]) else round(float(row[k]), 4) for _, k, _ in ROWS}

    return {
        "names": r.names,
        "all": any(i.tier == "rest" for i in r.chosen),
        "first": r.span[0],
        "last": r.span[1],
        "months": r.months,
        "weights": {n: round(float(w), 4) for n, w in r.held.weights.items()},
        "basket": {**book("basket"), "vol_before": round(r.held.vol_before, 4)},
        "pool": book("pool") if r.pool else None,
        "commit": sha[:12],
    }


# ----------------------------------------------------------------------------- the shelf, drawn
def _line_html(c: Card, ticked, links: page.Links) -> str:
    name = page.a(links.topic(c.card), c.card) if c.card else esc(BASE[0])
    boxes = "".join(
        f'<label class="bki"><input type="checkbox" name="s" value="{esc(i.key)}"{" checked" if i.key in ticked else ""}>'
        f'<span>{"" if c.card and c.card in i.name else esc(i.name) + "："}{esc(i.what)}'
        + ("" if i.held else ' <span class="tag">只作比较</span>')
        + f' <span class="bky">{i.daily.index[0]:%Y}–{i.daily.index[-1]:%Y}</span></span></label>'
        for i in c.items
    )
    if c.problem:
        boxes += f'<p class="warn small">{esc(c.problem)}</p>'
    return (
        f'<div class="bkc"><div class="top2"><span class="id">{name}</span>{page._pill(*c.pill)}</div>'
        f'<div class="bkn">{esc(c.title)}</div>{boxes}</div>'
    )


def _shelf_html(
    cards: Sequence[Card], ticked, method: str, everything: bool, links: page.Links
) -> str:
    def tier(key: str) -> str:
        mine = [c for c in cards if c.tier == key]
        body = (
            "".join(_line_html(c, ticked, links) for c in mine)
            or '<p class="mute small">现在没有。</p>'
        )
        return f'<fieldset class="bkt bkt-{key}"><legend>{TIERS[key]}（{len(mine)}）</legend>{body}</fieldset>'

    options = "".join(
        f'<option value="{k}" data-how="{esc(w.how)}"{" selected" if k == method else ""}>{esc(w.zh)}'
        f'{"（默认）" if k == bk.DEFAULT else ""}</option>'
        for k, w in bk.WEIGHTINGS.items()
    )
    rest = sum(c.tier == "rest" for c in cards)
    return (
        '<form class="panel bkshelf" id="rh-bk" action="/basket" method="get" autocomplete="off"><input type="hidden" name="go" value="1">'
        '<div class="phead"><h2>挑策略</h2></div>'
        f'<label class="bkw">怎么分配<select name="w">{options}</select></label>'
        f'<p class="mute small" id="rh-bkhow">{esc(bk.WEIGHTINGS[method].how)}</p>'
        f'<input type="checkbox" class="sbx" id="rh-bkall" name="all" value="1"{" checked" if everything else ""}>'
        + "".join(tier(k) for k in ("pool", "pass", "base"))
        + f'<div class="gtools"><label class="swt" for="rh-bkall">把没通过、还没定论的也摆出来（{rest}）</label></div>'
        + tier("rest")
        + '<noscript><button class="bkb">算一下</button></noscript>'
        + '<a class="bkdown" href="#rh-bkout">看结果 ↓</a></form>'
    )


CSS = """
.rh .rh-tabs a[href$="/basket"] { color: var(--blue); }
.rh .rh-tabs a[href$="/basket"]::after { content: ''; position: absolute; left: 8px; right: 8px; bottom: 0; height: 2px;
  background: var(--blue); border-radius: 2px 2px 0 0; }
.rh .rh-bkcols { display: grid; grid-template-columns: 320px minmax(0, 1fr); gap: 14px; align-items: start; }
.rh .rh-bkshelf { position: sticky; top: 92px; max-height: calc(100vh - 106px); overflow-y: auto; }
.rh .rh-bkshelf, .rh .rh-bkt-rest { scrollbar-width: thin; scrollbar-color: #3a3f47 transparent; }
.rh .rh-bkw { display: flex; align-items: center; gap: 10px; font-size: 13px; color: var(--tx2); }
.rh .rh-bkw select { flex: 1; min-width: 0; background: var(--bg2); color: var(--tx); border: 1px solid var(--line);
  border-radius: 6px; padding: 7px 10px; font: 13px var(--sans); }
.rh .rh-bkt { border: 0; margin: 12px 0 0; padding: 0; min-width: 0; }
.rh .rh-bkt legend { font-size: 12px; font-weight: 600; color: var(--tx2); padding: 0; margin-bottom: 6px; }
.rh .rh-bkc { background: var(--bg2); border: 1px solid var(--line2); border-radius: 6px; padding: 8px 10px; margin-bottom: 8px; }
.rh .rh-bkn { font-size: 13px; line-height: 1.45; margin: 4px 0 2px; }
.rh .rh-bki { display: flex; gap: 8px; align-items: flex-start; font-size: 12.5px; padding: 5px 0; cursor: pointer; }
.rh .rh-bki input { width: 16px; height: 16px; margin: 1px 0 0; accent-color: var(--blue); flex: none; }
.rh .rh-bki .rh-tag { margin: 0 2px; }
.rh .rh-bky { color: var(--tx2); white-space: nowrap; }
.rh .rh-bkshelf .rh-gtools { margin: 14px 0 0; }
.rh .rh-bkshelf .rh-sbx:not(:checked) ~ .rh-bkt-rest { display: none; }
.rh .rh-bkshelf .rh-sbx:focus-visible ~ .rh-gtools .rh-swt { outline: 2px solid var(--blue); outline-offset: 2px; }
.rh .rh-bkdown { display: none; }
.rh .rh-bkout { min-width: 0; scroll-margin-top: 104px; }
.rh .rh-bkout[aria-busy=true] { opacity: .45; }
.rh .rh-bkhead { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px 16px; flex-wrap: wrap; }
.rh .rh-bksay { font-size: 16px; font-weight: 600; line-height: 1.5; margin: 0; flex: 1 1 380px; }
.rh .rh-bkb { background: var(--bg2); color: var(--blue); border: 1px solid rgba(77,166,255,.45); border-radius: 6px;
  padding: 7px 14px; font: 600 13px var(--sans); cursor: pointer; white-space: nowrap; }
.rh td .rh-bkb { padding: 3px 10px; font-weight: 500; font-size: 12px; }
.rh .rh-bkb:hover { background: var(--hover); }
.rh .rh-bkgrid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr)); gap: 14px; }
.rh .rh-bknew { background: var(--bg2); border: 1px solid var(--line2); border-radius: 6px; padding: 10px 14px 12px; min-width: 0; }
.rh .rh-bknew h3 { margin: 0 0 4px; }
.rh .rh-bknew table { margin-top: 8px; }
.rh .rh-bkm { width: auto; }
.rh .rh-bkm th { white-space: normal; text-transform: none; font-size: 12px; min-width: 86px; vertical-align: bottom; }
.rh .rh-bkm tr:hover td { background: none; }
.rh .rh-bkm td { border: 1px solid var(--card); }
.rh .rh-bkci { display: block; font-size: 11px; color: #c8ccd4; }
@media (max-width: 1100px) {
  .rh .rh-bkcols { grid-template-columns: minmax(0, 1fr); }
  .rh .rh-bkshelf { position: static; max-height: none; }
  .rh .rh-bkt-rest { max-height: 60vh; overflow-y: auto; }
  .rh .rh-bkdown { display: inline-block; margin-top: 10px; font-size: 13px; }
}
@media (max-width: 760px) {
  .rh .rh-bkout td, .rh .rh-bkout th { padding-left: 5px; padding-right: 5px; }
  .rh .rh-bki { padding: 8px 0; }
  .rh .rh-bkout .bc-table td:first-child { min-width: 132px; }
  .rh .rh-bcw { padding: 10px 8px; }
  .rh .rh-bknew td, .rh .rh-bknew th { padding-left: 4px; padding-right: 4px; }
  .rh .rh-bkout details .rh-bknew { background: none; border: 0; padding: 0; }
  .rh .rh-bksize td:first-child { min-width: 84px; }
  .rh .rh-bksize td:nth-child(2) { min-width: 168px; }
}
"""


SCRIPT = """
(function(){
  var form = document.getElementById("rh-bk"), out = document.getElementById("rh-bkout");
  if (!form || !out || !window.fetch) return;
  var turn = 0;
  function query(){ return new URLSearchParams(new FormData(form)).toString(); }
  function send(what, basket){
    return fetch("/basket/" + what, {method: "POST", body: basket,
      headers: {"Content-Type": "application/json", "X-Research-Home": "basket"}})
      .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.why); return j; }); });
  }
  // the page counts the different baskets looked at; the server writes one only once
  function look(){
    var b = out.querySelector(".rh-bkhead [data-basket]");
    if (b) send("look", b.getAttribute("data-basket")).catch(function(){});
  }
  function load(){
    var q = query(), mine = ++turn, at = window.scrollY;
    out.setAttribute("aria-busy", "true");
    fetch("/basket?part=1&" + q).then(function(r){ if (!r.ok) throw new Error(r.status); return r.text(); })
      .then(function(text){
        if (mine !== turn) return;
        out.querySelectorAll(".js-plotly-plot").forEach(function(d){ window.Plotly && Plotly.purge(d); });
        out.innerHTML = text;
        out.querySelectorAll("script").forEach(function(s){
          var n = document.createElement("script"); n.textContent = s.textContent; s.replaceWith(n);
        });
        out.removeAttribute("aria-busy");
        history.replaceState(null, "", "/basket?" + q);
        window.scrollTo(0, at);
        look();
      }).catch(function(){ if (mine === turn) location.href = "/basket?" + q; });
  }
  form.addEventListener("change", function(e){
    var how = form.elements.w.selectedOptions[0].getAttribute("data-how");
    document.getElementById("rh-bkhow").textContent = how;
    if (e.target.name === "all" && !e.target.checked)
      form.querySelectorAll(".rh-bkt-rest input").forEach(function(i){ i.checked = false; });
    load();
  });
  out.addEventListener("click", function(e){
    var b = e.target.closest("button[data-do]");
    if (!b) return;
    b.disabled = true;
    send(b.getAttribute("data-do"), b.getAttribute("data-basket")).then(load).catch(function(err){
      b.disabled = false; b.textContent = "没记上：" + err.message;
    });
  });
  look();
})();
"""
