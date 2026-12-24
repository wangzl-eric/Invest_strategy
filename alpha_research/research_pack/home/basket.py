"""策略篮子: tick saved strategies like a cart, see them held together (G278, 2026-12-23).

``/basket`` on the research home page. On the shelf stands one recorded run a card, the one on the card's cover, when it
saved its daily returns:

=====  ===============================================================================================================
pool   the entries of ``strategy_pool`` that are not retired, each with the book of its run
pass   the cards the home page calls 通过 (``pipeline.Row.outcome``, DX186); this module has no rule of its own
base   the book the team works from (:data:`BASE`)
rest   every other card with such a run, each marked, behind a switch that starts off; never a train-sandbox curve
=====  ===============================================================================================================

The numbers are :mod:`alpha_research.portfolio.basket`'s; this module finds the saved series, words the results and keeps
the owner's list of baskets to come back to. **No strategy is run again, and nothing here touches the strategy pool:** a
candidate goes through the review, paper and live take the owner's word in chat.

A saved book is weights times returns (纸面). Where its run also saved a share-by-share replay (逐股回放, :func:`_replayed`),
that one's Sharpe ratio stands beside it, and a strategy is worth adding only when both clear the hurdle: IDEA-070's
long-only book clears it on paper and not when it is bought and sold in whole shares. What a formal review saved is the
replay itself (:func:`_review_replay`).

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
from functools import lru_cache
from itertools import combinations
from pathlib import Path
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Sequence, Set, Tuple
from urllib.parse import parse_qs, urlencode

import pandas as pd
import yaml

from alpha_research.portfolio import basket as bk
from alpha_research.research_pack.home import (
    curves,
    page,
    pipeline,
    state,
    threads,
    words,
)
from alpha_research.research_pack.home.gitsrc import SGT

#: the book the team works from: five asset groups, no gate (DX162). Of the four switches of its study (G120) the old base book
#: in the pool had two, and those are what it goes without. It aims at equal risk and does not reach it, because no fund may be
#: more than 25% of it. Id, name, its saved daily returns, and what it is: two lines on the shelf, a third hides part of the switch
BASE = (
    "M-020",
    "风险平价核心",
    "knowledge/studies/2026-12-12_base_book_components/results/daily.csv.gz#none-cash",
    "旧底仓去掉趋势门控和回撤档位。五类资产的风险目标相等，实际股票 30%，国债 9%",
)
SPY = "data_lake/clean/yfinance/bars/etf_us/1d/symbol=SPY/part-000.parquet"
MOST = 12  # strategies in one basket
TIERS = {
    "pool": "池子里的",
    "pass": "通过的，还没进池子",
    "base": "现有底仓",
    "rest": "没通过或还没检验的",
}
ACTIONS = ("look", "keep", "drop")
UNREADABLE = "回放读不出来"
#: beside every number that rests on a run whose spec folder holds WITHHELD.md (G262)
PRIVATE = "只在本机看，不要外传（交易所授权）"
#: what is left to say of a formal review, by the ledger's verdict. RESEARCH_ONLY is a pass too, of a book that nobody may
#: trade yet (futures, until Phase 6): the pool keeps it at candidate and refuses to promote it
REVIEWED = {
    "PASS": "",
    "RESEARCH_ONLY": "总评审达标，但只供研究，还不能上模拟盘",
    "KILL": "总评审的结论是放弃",
    "NON_TRADABLE": "总评审的结论是不能交易",  # something the account may not hold, or an ETF sold short
}
#: any other: run past its checks, provisional, to be revised, never made. The card's own page says 还没达标 too, and why
NOT_CLEARED = "总评审还没达标"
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
    private: bool = False  # its numbers may not leave this computer (WITHHELD.md)
    state: str = ""  # its card's pill: 没通过, 还没检验, 可以入池
    long_too: bool = False  # the same run saved a long-only book as well
    unpaid: bool = False  # part of the bill rate is still in it: _cash_left could not tell how much
    funded: bool = True  # it ties up money, so more than 1 time of it is borrowed; a self-financing book does not
    #: the same book bought and sold in whole shares (_replayed): its daily return above cash
    replay: Optional[pd.Series] = None
    capital: float = 0.0  # the dollars that replay starts from
    contracts: bool = False  # it trades whole contracts of futures, not whole shares
    banded: bool = False  # on paper it was traded only to the edge of a no-trade band (screen rule set 3)
    no_replay: str = "没有回放"  # why there is none

    @property
    def traded(self) -> bool:
        """What the run saved as its book is the replay itself, as a review does now."""
        return self.replay is not None and (self.daily - self.replay).abs().max() < 1e-9


@dataclass
class Card:
    """One line of the shelf: a card (or a book without one) and the books its run saved."""

    tier: str
    card: str  # '' for the base book
    title: str
    pill: Tuple[str, str]
    #: how far a member of the pool is, and what is left to say of a formal review: 候选，总评审还没达标
    stage: str = ""
    items: List[Item] = field(default_factory=list)
    problem: str = ""  # why nothing can be ticked


def _form(reader: curves.Reader, file: Path) -> str:
    """How a book was held, by the weights its run saved."""
    if not file.exists():
        return NO_WEIGHTS
    lowest = float(reader._parquet(file).select_dtypes("number").min().min())
    return "只做多" if lowest >= -1e-9 else "多空"


def _of_futures(run: Path) -> bool:
    """Whether a review's book is one of futures: then its manifest names the roots, and the book holds nothing else
    (``review.pipeline.check_futures_review``). The manifest of a book of ETFs is saved without that key.
    """
    file = run / "manifest_snapshot.yaml"
    return file.exists() and "\nfutures_roots:" in "\n" + file.read_text("utf-8")


def _funded(told: Dict[str, Any], book: str) -> bool:
    """Whether a screen's saved book ties up money: not the long-short one of a cross-sectional signal (its shorts pay for
    its longs), and no book of futures."""
    if told.get("asset_class") == "futures":
        return False
    return book != "signal" or told["scope"] == "time_series"


def _cash_left(reader: curves.Reader, file: Path) -> Optional[pd.Series]:
    """What a screen's saved book still holds of the bill rate, a day at a time; None when it cannot be told.

    A screen takes DTB3 / 360 a session off a book that is not self-financing: over a year's 252 sessions, 70% of the
    rate. A review, a condition test and SPY here give up all of it (DTB3 / 252), and ``reporting/raw_sharpe.py`` reads
    every screen that way too, so a screen left as saved looks better than it is beside them. What the book held is
    built again from the run's own saved scores by the screen's own functions, and is believed only when it gives the
    saved ``gross`` back. A screen that took the whole rate off (PR #199) gets 0 here.
    """
    key = (f"{file} cash left", file.stat().st_mtime_ns)
    if key not in reader._cache:
        try:
            left = _cash_left_in(reader, file)
        except (OSError, KeyError, ValueError):
            left = None
        reader._cache[key] = left
    return reader._cache[key]


def _cash_left_in(reader: curves.Reader, file: Path) -> Optional[pd.Series]:
    stages, book = file.parents[1], file.stem[len("portfolio_") :]
    saved = reader._parquet(file)["gross"]
    told = reader._json(stages.parent / "signal_eval.json")
    # read once and not kept: these are the big files of a run
    taken = pd.read_parquet(stages / "04_eval/risk_free_daily.parquet").iloc[:, 0]
    if not _funded(told, book) or not taken.any():  # above cash as it comes
        return pd.Series(0.0, index=saved.index)
    from alpha_research.signals import evaluate as ev

    label = pd.read_parquet(stages / "04_eval/open_to_open.parquet")
    scores = pd.read_parquet(stages / "03_scores/scores.parquet")
    scores = scores.reindex(index=label.index, columns=label.columns)
    name, held = "signal", None
    if book == "signal":
        held = ev.positions(scores, told["scope"], told["kind"])
    else:
        name, held = ev.long_only_book(scores, told["scope"], len(label.columns))
    slot = (told.get("no_trade_band") or {}).get("fraction_of_equal_slot")

    def gross(rate: pd.Series) -> pd.Series:
        return ev.portfolio_returns(
            held,
            label,
            rate,
            rebalance_days=told["rebalance_days"],
            cost_bps=0.0,
            self_financing=False,
            band=ev.band_width(label, slot) if slot else None,
        )["gross"]

    again = gross(taken)
    if name != book or not again.index.equals(saved.index):
        return None
    if not (again - saved).abs().max() < 1e-9:
        return None
    return again - gross(reader._bill_rate(stages.parent, taken.index))


def _replayed(
    reader: curves.Reader, stages: Path, book: str, cash: Callable[[], pd.Series]
) -> Dict[str, Any]:
    """The replay a run saved of one of its books, as :class:`Item` keeps it: the same targets bought and sold in whole
    shares from a small account, at the next open, with IBKR's commissions and slippage (``research_pack/native.py``).

    ``cash`` comes off, so that it stands above cash just as its book does: the rate its idle money was paid, and no more.
    """
    folder = stages / "05b_native"
    file = folder / f"native_returns_{book}.parquet"
    if not file.exists():
        return {}
    try:
        net = reader._parquet(file)["net"].dropna()
        capital = reader._json(folder / "native.json")[book]["capital"]
        above = net - cash().reindex(net.index).ffill().fillna(0.0)
        return {"replay": above, "capital": float(capital)}
    except (OSError, KeyError, TypeError, ValueError):
        return {"no_replay": UNREADABLE}


def _review_replay(
    reader: curves.Reader, run: Path, daily: pd.Series
) -> Dict[str, Any]:
    """A formal review's: what it saves as its book is the replay itself (``review/replay.py``, D7), in whole shares or, of
    futures, in whole contracts. ``replay.json`` says from what capital; a review older than that file has no replay.
    """
    file = run / "replay.json"
    if not file.exists():
        return {}
    try:
        told = reader._json(file)
        capital = float(told["design_capital"])
    except (OSError, KeyError, TypeError, ValueError):
        return {"no_replay": UNREADABLE}
    whole = told.get("unit") == "contracts"
    return {"replay": daily, "capital": capital, "contracts": whole}


def saved_books(
    c: curves.Cover, reader: curves.Reader, key: str, name: str, tier: str
) -> List[Item]:
    """The books a recorded run saved, those that can be held first. Nothing is computed but the bill rate taken off. Each
    starts on the first day it holds something, as its cover does (``curves.held``, G277).
    """
    run = (reader.data / c.path).parent
    if c.kind != "screen":  # one book, as total return; its day ends at the close
        if c.daily is None or not (c.above_cash or c.cash is not None):
            return []
        daily = c.daily
        if not c.above_cash:
            daily = daily - c.cash.reindex(daily.index).fillna(0.0)
        # a late run: the registry names its returns, no positions, so the line cannot say whether it sold short
        what, weights, replay = "研究里存下来的账，只有每日收益", None, {}
        futures = c.kind == "review" and _of_futures(run)
        if c.kind == "review":
            what, weights = "总评审的账", run / "weights.parquet"
            replay = _review_replay(reader, run, daily)
        elif c.kind == "condition":
            what, weights = "加了门控的账", run.parent / "03_scores/weights_gated.parquet"
            replay = _replayed(reader, run.parent, "gated", lambda: c.cash)
        held = True
        if weights is not None:
            form = _form(reader, weights)
            what = f"{what}，{form}" + "，期货" * futures
            held = futures or form == "只做多"
        ties = not futures  # futures take margin, and more of them no loan
        return [
            Item(key, name, what, daily, "close", held, tier, funded=ties, **replay)
        ]
    told = reader._json(run.parents[1] / "signal_eval.json")
    futures = told.get("asset_class") == "futures"
    long, short = [], []
    for file in sorted(run.glob("portfolio_*.parquet")):
        book = file.stem[len("portfolio_") :]
        top = re.fullmatch(r"top_(\d+)", book)
        if book not in ("signal", "long_flat") and not top:
            continue  # portfolio_equal_weight is what the screen compared with
        daily, left = reader._parquet(file)["net"].dropna(), _cash_left(reader, file)
        if left is not None:
            daily = daily - left.reindex(daily.index).fillna(0.0)
        daily = daily.loc[curves.held(daily) :]

        def cash() -> pd.Series:
            """What the screen took off, and the rest that came off here. That rest is the saved book's: a replay holds
            a little less, so its Sharpe ratio comes out up to 0.005 too low."""
            taken = reader._parquet(run.parent / "04_eval/risk_free_daily.parquet")
            rate = taken.iloc[:, 0]
            return rate if left is None else rate.add(left, fill_value=0.0)

        if book == "signal":
            what = "多空" + ("，期货" if futures else "")
            form, zh, held, books = "ls", "多空", futures, short
        else:
            what = f"只做多，排在最前的 {top[1]} 只" if top else "只做多，有信号才买"
            form, zh, held, books = "long", "只做多", True, long
        books.append(
            Item(
                f"{key}.{form}",
                f"{name} {zh}",
                what,
                daily,
                "open",
                held,
                tier,
                unpaid=left is None,
                funded=_funded(told, book),
                banded=bool(told.get("no_trade_band")),
                **_replayed(reader, run.parent, book, cash),
            )
        )
    return long + short


def _withheld(row: Optional[pipeline.Row], run: str) -> bool:
    """The spec folder of this run holds WITHHELD.md. A run that names none of its card's specs counts as withheld when
    any of them is."""
    specs = row.specs if row else []
    own = [s for s in specs if s.id == run.split("@")[0]]
    return any(s.withheld for s in own or specs)


@lru_cache(maxsize=2)
def _models(registry: str) -> Dict[str, Tuple[str, str]]:
    """run -> (id, name) of the models the lineage registry ties to a run."""
    rows = yaml.safe_load(registry) or []
    return {
        str(m["run"]): (str(m["id"]), str(m.get("name", "")))
        for m in rows
        if isinstance(m, dict) and m.get("run") and m.get("id")
    }


def _member(
    v: state.View, reader: curves.Reader, entry: Dict[str, Any]
) -> Optional[curves.Cover]:
    """The review a member of the pool stands for. A card's cover is one run only and two members can name one card, so a
    member that is on no cover is read by its own run."""
    c = next((x for x in v.covers.values() if x.run == entry["run"]), None)
    if c is not None or not entry["run"]:
        return c
    files = v.repo.files
    manifest = f"alpha_research/research/pool/{entry['strategy_id']}/manifest.yaml"
    cards = (yaml.safe_load(files.get(manifest, "")) or {}).get("idea_ids") or [""]
    c = reader.review_run(entry, str(cards[0]))
    c.model, c.model_name = _models(files.get(threads.MODELS, "")).get(c.run, ("", ""))
    return c


def shelf(
    v: state.View, reader: curves.Reader, base: Optional[pd.Series]
) -> List[Card]:
    """Everything that can be ticked, tier by tier."""
    out: List[Card] = []
    rows = {r.id: r for r in v.rows}
    titles = {k: r.zh or r.slug for k, r in rows.items()}

    def put(tier, c, card, title, pill, key, name, stage="") -> None:
        line = Card(tier, card, title, pill, stage)
        try:
            books = saved_books(c, reader, key, name, tier) if c else []
            more = {
                "title": title,
                "state": pill[1],
                "long_too": any(b.held for b in books),
                "private": c is not None and _withheld(rows.get(card), c.run),
            }
            line.items = [replace(b, **more) for b in books]
        except (OSError, KeyError, ValueError) as exc:
            line.problem = c.problem or f"读不出来：{type(exc).__name__}"
        if not line.items and not line.problem:
            line.problem = (c.problem if c else "账本里没有它的运行") or "没有国库券利率，算不出超过现金的收益"
        out.append(line)

    members = [p for p in v.pool if p["state"] != "retired"]
    for p in members:
        c = _member(v, reader, p)
        short = re.split("[：（]", c.model_name)[0] if c and c.model else ""
        said = REVIEWED.get(p.get("verdict"), NOT_CLEARED)
        put(
            "pool",
            c,
            c.card if c else "",
            (titles.get(c.card) if c else "") or p["strategy_id"],
            ("pool", page.STATE_ZH["pool"]),  # the home page's own word for it
            c.model if short else p["strategy_id"],
            f"{c.model} {short}" if short else p["strategy_id"],
            pipeline.POOL_ZH.get(p["state"], p["state"]) + (f"，{said}" if said else ""),
        )
    inside = {p["run"] for p in members}
    for r in v.rows:
        c = v.covers.get(r.id)
        if c is None or c.sandbox or c.run in inside:  # one book stands here once
            continue
        result = page.result_key(r)  # the home page's rule, never one of its own
        tier, pill = "rest", (result, words.RESULT.get(result, ""))
        if r.outcome == "pass":
            key = "pool" if r.stage == "pool" else "pick"
            tier, pill = "pass", (key, page.STATE_ZH[key])
        said = REVIEWED.get(c.verdict, NOT_CLEARED) if c.kind == "review" else ""
        put(tier, c, r.id, titles[r.id], pill, r.id, r.id, said)
    line = Card("base", "", BASE[3], ("lead", "底仓"))
    if base is None:
        line.problem = "存下来的每日收益读不到"
    else:
        name = f"{BASE[0]} {BASE[1]}"
        line.items = [Item(BASE[0], name, "研究里存下来的账，只做多", base, "close", True, "base")]
    if BASE[0] not in {i.key for x in out for i in x.items}:  # else the pool holds it
        out.append(line)
    return sorted(out, key=lambda x: (list(TIERS).index(x.tier), x.card))


def market(reader: curves.Reader) -> Optional[pd.Series]:
    """SPY's daily return above cash, or None where there is no lake or its file cannot be read."""
    try:
        d = reader._parquet(reader.data.parent / SPY)
        r = pd.Series(
            d["ret_total"].astype(float).to_numpy(), pd.to_datetime(d["session_date"])
        )
        bills = reader.bills(r.index)
    except (OSError, KeyError, ValueError):
        return None
    return None if bills is None else (r - bills).dropna()


# ----------------------------------------------------------------------------- one basket
#: a newcomer, its saved book against the others, and its replay against them where there is one
Against = Tuple[Item, bk.Added, Optional[bk.Added]]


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
    real: pd.DataFrame  # and of each replay that covers these years
    sold: float  # the basket's Sharpe ratio with those replays in place of their books; NaN without any
    corr: Dict[str, bk.CorrTable]
    added: List[Against]  # each newcomer against the pool
    beside: List[Against]  # and against the base book
    down: Optional[Tuple[pd.DataFrame, pd.DataFrame]]  # bk.down_together of each pair
    bad_months: int
    notes: List[str]

    @property
    def names(self) -> List[str]:
        return [i.name for i in self.chosen]

    @property
    def mixed(self) -> bool:
        """The ticked strategies end their day at different hours."""
        return len({i.clock for i in self.chosen}) > 1

    @property
    def private(self) -> List[str]:
        """The strategies whose numbers may not leave this computer: ticked, or in the pool every result stands beside."""
        both = [*self.chosen, *self.pool]
        return list(dict.fromkeys(i.name for i in both if i.private))

    @property
    def span(self) -> Tuple[str, str]:
        return f"{self.frame.index[0]:%Y-%m-%d}", f"{self.frame.index[-1]:%Y-%m-%d}"

    @property
    def months(self) -> int:
        return self.corr["month"].n


def _at_target(daily: pd.DataFrame) -> pd.DataFrame:
    from knowledge.shared.book_chart import to_volatility

    return to_volatility(daily, bk.TARGET)[0]


def _over(replay: Optional[pd.Series], days: pd.DatetimeIndex) -> Optional[pd.Series]:
    """A replay over the basket's days, or None when it does not cover them or hardly moves: an account that only earns its
    interest has no Sharpe ratio to speak of. It may start a few days after its book."""
    if replay is None:
        return None
    replay = replay[days[0] : days[-1]]
    known = replay.index.union([days[0], days[-1]]).to_series()
    if known.diff().dt.days.max() > bk.LONGEST_HOLE:
        return None
    if not replay.std() * bk.YEAR > 0.001:
        return None
    return replay.reindex(days).fillna(0.0)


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
        notes.append("读不到标普 500 的数据，和它有关的几格是空的")
    elif mkt.reindex(frame.index).isna().mean() > bk.MARKET_MISSING:
        mkt = None
        notes.append("标普 500 的数据盖不住这些年份，和它有关的几格是空的")
    else:
        spy = mkt.reindex(frame.index).fillna(0.0).to_frame("market")
        lines["market"] = _at_target(spy)["market"]

    replays = {i.name: _over(i.replay, frame.index) for i in chosen}
    replays = {n: daily for n, daily in replays.items() if daily is not None}
    hours = {**clocks, **dict.fromkeys(replays, "close")}  # when an account is valued
    sold = math.nan
    if replays:
        again = bk.basket(frame[names].assign(**replays), method, hours)
        row = bk.numbers(again.daily.to_frame("it"), None, {"it": again.vol_times})
        sold = float(row.at["it", "sharpe"])

    def against(rest: Sequence[Item]) -> List[Against]:
        others = {r.name: frame.get(r.name, r.daily) for r in rest}

        def judged(name: str, daily: pd.Series, clock: str) -> bk.Added:
            series, at = {**others, name: daily}, {**clocks, name: clock}
            return bk.against_pool(name, series, mkt, method, at)

        out: List[Against] = []
        for i in chosen:
            if not rest or i.key in {r.key for r in rest}:
                continue
            try:
                paper, real = judged(i.name, frame[i.name], i.clock), None
                if i.name in replays:
                    real = judged(i.name, replays[i.name], hours[i.name])
            except bk.BasketError as exc:
                notes.append(f"{i.name} 没有和{'、'.join(r.name for r in rest)}比：{exc}")
                continue
            out.append((i, paper, real))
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
        real=bk.numbers(_at_target(pd.DataFrame(replays)), mkt)
        if replays
        else pd.DataFrame(),
        sold=sold,
        corr=corr,
        added=against(pool),
        beside=against([base]) if base and [i.key for i in pool] != [base.key] else [],
        down=None if mkt is None else bk.down_together(each, mkt),
        bad_months=corr["worst"].n if "worst" in corr else 0,
        notes=notes,
    )


# ----------------------------------------------------------------------------- words
def _no(x: Any) -> bool:
    return x is None or not math.isfinite(float(x))


def _plain(said: str) -> str:
    """A number that shows as zero has no sign."""
    return said if said.strip("+-0.%") else said.lstrip("+-")


def _two(x: Any) -> str:
    return "—" if _no(x) else _plain(f"{x:.2f}")


def _signed(x: Any) -> str:
    return "—" if _no(x) else _plain(f"{x:+.2f}")


def _pct(x: Any) -> str:
    return _plain(page._pct(None if _no(x) else float(x)))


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


#: a saved book whose Sharpe ratio is more than this above its replay's is called better on paper
PAPER_BETTER = 0.10
#: how a review of futures traded, beside the words for whole shares; only when a basket holds one
BY_CONTRACT = "期货按整张合约，第二天的结算价成交，付每张合约的费用和滑点。"
NO_WEIGHTS = "持仓没存下来"
#: what the lead's study of the weightings found (2026-12-23)
TRIED = "试过的办法里，没有一个在样本外稳定地好过同样波动。"
#: that study's page (G281). It mixes the same saved books the same way; the Sharpe ratios it compares are by months
STUDY = (
    "knowledge/studies/2026-12-23_combination_and_optimizers/2026-12-23_组合和优化器_参考资料.html",
    "组合和优化器",
)
#: the lines of the chart that are there, in words
SEEN = {"basket": "蓝线是篮子", "pool": "橙线是现有池子", "market": "灰虚线是标普 500"}


def _dollars(i: Item) -> str:
    return f"{i.capital / 1e4:g} 万美元"


def _account(i: Item) -> str:
    """How a replay was made, in plain words."""
    return f"从 {_dollars(i)}起，按整股买卖，付 IBKR 的手续费和滑点"


def _no_replay(i: Item) -> str:
    return i.no_replay if i.replay is None else "回放盖不住这些年份，或者几乎没有买卖"


def _better_on_paper(r: Result, i: Item) -> str:
    """The sentence for a strategy whose saved book beats its replay by more than :data:`PAPER_BETTER`, else ''. By the two
    decimals the page shows."""
    if i.name not in r.real.index:
        return ""
    paper, real = (round(x.at[i.name, "sharpe"], 2) for x in (r.own, r.real))
    if not round(paper - real, 2) > PAPER_BETTER:
        return ""
    # a long-short book of ETFs cannot be held share by share either
    return f"纸面曲线比{'真正能持有' if i.held else '逐股买卖'}的版本好，按后者看。"


def _compare(i: Item) -> str:
    """What a book that cannot be held as it stands is here for, and which one can."""
    if NO_WEIGHTS in i.what:
        return f"{NO_WEIGHTS}，看不出做没做空，只作比较"
    return "多空的版本只作比较" + ("；真要放进去的是只做多的那一版" if i.long_too else "，因为 ETF 只能做多")


def _unsettled(state: str) -> str:
    """How a card that did not pass stands, by the word of its pill; '' there: its records could not be read."""
    return f"卡片{state}" if state else "卡片的结果读不出来"


def _panel(title: str, sub: str, body: str) -> str:
    return f'<section class="panel"><div class="phead"><h2>{title}</h2><p class="sub">{sub}</p></div>{body}</section>'


def _answers(r: Result) -> str:
    """The question the page is for, answered in one line; '' when nothing ticked stands outside the pool."""
    said: Dict[str, List[str]] = {}
    for i, a, real in r.added:
        said.setdefault(_answer(i, a, real), []).append(i.name)
    line = "。".join(f"{_names(names)}，{answer}" for answer, names in said.items())
    return f"值不值得加进池子：{line}" if line else ""


def _in_numbers(r: Result) -> Tuple[str, str]:
    """(the basket beside the pool in one sentence, what that sentence leaves out).

    The worse of paper and replay speaks first, as it decides in :func:`_weaker`: the basket's Sharpe ratio with every
    replay in place of its book, where that is lower. So it does where the two are level and one of the books is better on
    paper."""
    mine = r.table.loc["basket"]
    paper, fell = _two(mine["sharpe"]), _pct(mine["max_dd"])
    itself = set(r.chosen) == set(r.pool)
    pool = r.table.loc["pool"] if r.pool and not itself else None
    said = "篮子就是现有池子：夏普" if itself else "篮子的夏普"

    def beside(sharpe: float, theirs: str = "") -> str:
        gap = _apart(sharpe, pool["sharpe"])
        return f"和池子{theirs}一样" if gap == "一样" else f"比池子{theirs}{gap}"

    turn = "" if _no(r.sold) else _apart(r.sold, mine["sharpe"])
    level = turn == "一样" and any(_better_on_paper(r, i) for i in r.chosen)
    if not (level or turn[:1] == "低"):
        said += f" {paper}，最大回撤 {fell}"
        if pool is not None:
            said += f"；现有池子 {_two(pool['sharpe'])}，{_pct(pool['max_dd'])}。篮子的夏普{beside(mine['sharpe'])}"
        return said, ""
    if len(r.chosen) > 1 and not itself:
        said = f"放在一起，{said}"
    said += f"按逐股回放是 {_two(r.sold)}"
    if pool is not None:
        said += "，" + beside(r.sold, f"（{_two(pool['sharpe'])}）")
    said += f"；纸面{'也' * level}是 {paper}。纸面的最大回撤 {fell}"
    if pool is not None:
        said += f"，池子 {_pct(pool['max_dd'])}"
    kept = "曲线、表 1、表 2 和两两相关" if len(r.chosen) > 1 else "曲线和表 1、表 2 "
    left = f"{kept}没有换成回放。"
    if none := [i.name for i in r.chosen if i.name not in r.real.index]:
        left += f"{_names(none)} 没有能用的回放，仍用纸面。"
    return said, left


def _counted(asked: Sequence[Item], pool: Sequence[Item]) -> FrozenSet[str]:
    """The basket that ticking these is a look at; empty when it is no new one. One strategy by itself is read against the
    pool, so it is a look at the pool with that strategy in it; only the pool itself is not counted.
    """
    keys, inside = {i.key for i in asked}, {i.key for i in pool}
    if len(keys) == 1:
        keys |= inside
    return frozenset(keys) if len(keys) > 1 and keys != inside else frozenset()


def _count_said(r: Result, looked: int) -> str:
    if not looked:
        if r.pool:
            return "勾的都在现有池子里，不算新的篮子，看了不计数。"
        return "只有一条策略，也没有池子可以比，看了不计数。"
    one = "只勾一条，也等于看了它和池子放在一起的结果，算看过一个篮子。" if len(r.chosen) == 1 else ""
    return (
        f"{one}到现在看过 {looked} 个不同的篮子（同样几条换一种分配，也算另一个；只有两条时，前三种办法结果一样，只算一个）。"
        "看得越多，最好的那个越可能只是运气；哪个篮子要写成卡片，这个数要算进它的试验次数。"
    )


def _by_months(r: Result, base: str) -> str:
    """Why :data:`STUDY` has another Sharpe ratio for the same books, with the pool's over the same years both ways."""
    key, zh = ("pool", "池子") if "pool" in r.lines else ("basket", "篮子")
    month = _two(bk.sharpe_by_months(r.lines[key]))
    here = _two(r.table.at[key, "sharpe"])
    both = f"同一个{zh}、同样的年份，按月是 {month}，这里是 {here}"
    if month == here:
        both = f"这个{zh}两种算法都是 {here}"
    link = page.a(page.Links(base).repo(STUDY[0]), f"“{STUDY[1]}”")
    return f"{link}那页比较用的夏普按月算，这里按天算：{both}。"


def _summary(r: Result, looked: int, button: str, base: str = "") -> str:
    """The first thing read: the answer, the basket in one sentence, then the key numbers side by side."""
    t = r.table
    mine = t.loc["basket"]
    answer, (numbers, left) = _answers(r), _in_numbers(r)
    warns = []
    if r.months < bk.SHORT_MONTHS:
        warns.append(f"共同的年份只有 {r.months} 个月，下面的数都很不准。")
    # how a strategy stands and what it cannot be used for, unless the first line has said it
    told = {i.key: _answer(i, a, real) for i, a, real in r.added}
    about: Dict[str, List[str]] = {}
    for i in r.chosen:
        if i.tier == "rest" and _unsettled(i.state) not in told.get(i.key, ""):
            how = _unsettled(i.state) + "，只供比较" * i.held  # else the next line says so
            about.setdefault(how, []).append(i.name)
    for i in r.chosen:
        if not i.held and told.get(i.key) != _compare(i):
            about.setdefault(_compare(i), []).append(i.name)
    warns += [f"{_names(names)}：{said}。" for said, names in about.items()]
    for i in r.chosen:
        if said := _better_on_paper(r, i):
            paper, real = (_two(x.at[i.name, "sharpe"]) for x in (r.own, r.real))
            warns.append(
                f"{esc(i.name)}：纸面的夏普 {paper}，逐股回放（{_account(i)}）只有 {real}。{said}"
            )
    ideas: Dict[str, List[Item]] = {}
    for i in r.chosen:
        ideas.setdefault(i.key.partition(".")[0], []).append(i)
    for books in ideas.values():
        if len(books) > 1:
            can = [b.name for b in books if b.held]
            warns.append(
                f"{_names([b.name for b in books])}是同一个想法的两本账，一起勾会给这个想法差不多双份的分量。"
                + (f"只留能持有的那本（{_names(can)}）就行。" if len(can) == 1 else "")
            )
    if r.private:
        warns.append(f"{_names(r.private)}：{PRIVATE}。")
    warns += [esc(n) + "。" for n in r.notes]
    cols = [k for k in SHORT if k in t.index]
    body = [[zh, *(show(t.at[k, key]) for k in cols)] for zh, key, show in ROWS]
    first = {
        "basket": _pct(r.held.vol_before),
        "pool": _pct(r.before.vol_before) if r.before else "—",
        "market": "—",
    }
    alone = bk.WEIGHTINGS[r.method].same_vol  # each is brought to 10% before that
    label = "每条先调到 10%，合起来剩下的波动" if alone else "合起来的波动，调到 10% 之前"
    body.append([label, *(first[k] for k in cols)])
    means = "只有一条策略，还没有分散。"
    if len(r.chosen) > 1:
        means = f"{len(r.chosen)} 条放在一起，合起来的波动是 {_pct(r.held.vol_before)}" + (
            "：互相抵消掉一部分，所以要再放大到 10%。" if alone else "。"
        )
    if r.pool and r.bad_months:
        mine_bad, pool_bad = mine["bad"], t.at["pool", "bad"]
        words = ("篮子不如池子扛跌", "两边差不多", "篮子更扛跌")
        means += (
            f"标普最差的 {r.bad_months} 个月里，篮子平均每月 {_pct(mine_bad)}，池子 {_pct(pool_bad)}："
            f"大跌的时候{_in_a_fall(mine_bad, pool_bad, words)}。"
        )
    beta = "" if _no(mine["beta"]) else "，{0} 就是 {0}%".format(_two(mine["beta"]))
    first_day, last_day = r.span
    return _panel(
        "结果",
        f"样本内 · {first_day} 到 {last_day}，共 {r.months} 个月 · 都调到一年 10% 波动 · 怎么分配：{esc(bk.WEIGHTINGS[r.method].zh)}",
        f'<div class="bkhead"><p class="bksay">{answer or numbers}。</p>{button}</div>'
        + f"<p>{numbers}。</p>" * bool(answer)
        + f'<p class="small">{left}</p>' * bool(left)
        + f'<p class="small">篮子里：{_names(r.names)}。'
        "下面的数只算共同的年份，也把现金利率扣足了，所以和卡片页上的可能不一样。"
        f"{_by_months(r, base)}</p>"
        + "".join(f'<p class="warn small">{w}</p>' for w in warns)
        + page._table(["表 1", *(SHORT[k] for k in cols)], body, 1)
        + page._read(
            "每一列冒的险一样大，可以直接比。夏普：每冒一份险，比现金多赚几份。卡玛：每年多赚的除以最大回撤。"
            "标普大跌时，月均：标普跌得最多的那十分之一月份里，平均每月赚赔多少。"
            f"贝塔：标普涨跌 1%，它平均跟着涨跌百分之几{beta}（标普自己调到 10% 波动后仓位不满，所以不是 1）。",
            means,
        )
        + f'<p class="mute small bkcount">{_count_said(r, looked)}</p>',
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
        same_vol="only",  # the lines come in at 10% volatility: no saved return to show, no multiple to name
        excess_name="已经减掉现金",
        element_id="bkchart",
        fig_label="图 1",
        table_label="表 2",
        caption="样本内：篮子和它的比较对象，超过现金的部分",
        compact=True,  # as on a card's own page (G284): on a phone its table has a row per number
    )
    deep = [
        f"{SHORT[k]}{' ' * SHORT[k][-1].isascii()}最深跌到 {_pct(r.table.at[k, 'max_dd'])}"
        f"（{_trough(r.lines[k])} 见底）"
        for k in r.lines
    ]
    return _panel(
        "曲线",
        "样本内，用每条策略存下来的收益，没有重新跑",
        f'<div class="bcw">{frag}</div>'
        + page._read(
            f"{'，'.join(SEEN[k] for k in specs)}，{'都' * (len(specs) > 1)}已经减掉现金。"
            "改起点，图和它下面的表 2 从那天重算，波动也重新调到 10%；页面上别的数不变。"
            + (
                "这里的几本账收在不同的时刻，改了起点以后是近似，夏普可能差 0.05。"
                if any(b.vol_times != 1 for b in specs.values())
                else ""
            ),
            "；".join(deep) + "。",
        ),
    )


def _too_much(a: bk.Added) -> bool:
    """Holding as much of it as the weighting says lowers the Sharpe ratio, in the two decimals the page shows."""
    return _apart(a.after["sharpe"], a.before["sharpe"])[0] == "低"


def _stands(a: bk.Added) -> int:
    """Against its hurdle: 1 above, -1 below, 0 level with it as far as the page's two decimals show."""
    if round(a.gap, 2) == 0 or _apart(a.own["sharpe"], a.line) == "一样":
        return 0
    return 1 if a.gap > 0 else -1


def _weaker(a: bk.Added, real: Optional[bk.Added]) -> bk.Added:
    """Of a newcomer's saved book and its replay, the one with the worse answer."""

    def answer(x: bk.Added) -> tuple:
        return _stands(x), round(x.own["sharpe"], 2) > 0, x.t >= 2, x.t

    return a if real is None else min(a, real, key=answer)


def _answer(i: Item, a: bk.Added, real: Optional[bk.Added]) -> str:
    """Whether to add it, in one line. The worse of paper and replay decides. What cannot be held, or has not passed, is told
    so before a word about luck: a hurdle cleared opens no door by itself."""
    low = _weaker(a, real)
    paper, stands = _stands(a), _stands(low)
    if stands < 0 and paper <= 0:
        return "不值得加"
    if not i.held:
        return _compare(i)
    if i.tier == "rest":
        return f"{_unsettled(i.state)}，先不能加" + "（过了门槛也不算）" * (stands > 0)
    if stands < 0:
        so_far = "卡片通过了，纸面也" if i.tier == "pass" else "纸面"
        return f"{so_far}过了门槛，但逐股回放不达标，先不加"
    how = "过了门槛" if stands > 0 else "和门槛一样高"
    if stands < paper:
        how = "纸面过了门槛，逐股回放只和门槛一样高"
    if round(low.own["sharpe"], 2) <= 0:
        then = "可是它自己没赚到钱，先不加"
    elif stands == 0:
        then = "加不加差不多"
    elif low.t < 2:
        then = "但高出的部分可能只是运气，还不能说值得加"
    else:
        then = "值得加一点"
    return f"{how}，{then}" + "（只有纸面的数）" * (real is None)


def _small(a: bk.Added, rest: str) -> str:
    """The small step, with what it takes of the money and of the risk: far less than the tenth it is made with."""
    took = f"占 {a.little_money:.1%} 的钱"
    if round(a.little_risk, 3) < 0:
        took += "，还抵掉一点风险"
    else:
        took += f"、{_plain(f'{a.little_risk:.1%}')} 的风险"
    return f"只放一小份（一成它、九成{rest}，{took}）"


def _why(i: Item, a: bk.Added, rest: str, method: str) -> str:
    """One version of a newcomer against its hurdle, and what a little and a lot of it do to the rest."""
    own, now, after = a.own["sharpe"], a.before["sharpe"], a.after["sharpe"]
    why = f"它自己的夏普 {_two(own)}，门槛 {_two(a.line)}，"
    # with nothing earned so far the hurdle still tells what a little of it does, but not what a lot does
    lost = now <= 0
    if lost:
        why = f"这段年份里{rest}自己就没赚到钱，门槛只能当参考。" + why
    stands, turn = _stands(a), _apart(after, now)
    little, small = a.little["sharpe"], _small(a, rest)
    still = _apart(little, now) == "一样"
    much = f"按“{bk.WEIGHTINGS[method].zh}”放进去（占 {a.money:.0%} 的钱，{a.risk:.0%} 的风险）"
    if stands < 0:
        why += f"没到门槛：往现在的{rest}里" + ("放一点点，夏普就会变低。" if lost else "放多少，夏普都会变低。")
        why += f"{small}{f'还是 {_two(now)}，差不到 0.01' if still else f'是 {_two(little)}'}；{much}是 {_two(after)}"
        if turn == "一样":
            why += "，两位小数上看不出来"
        elif turn[0] == "高" and lost and own > now:
            # a large part of what lost less, or of what earned a little
            why += f"，更高，那是因为{rest}在亏钱：放进一大份没亏那么多的，平均下来就高一些"
        elif turn[0] == "高":
            why += f"，更高，那是{rest}里原来几条的比例也变了"
        return why + "。"
    if stands == 0:
        why += f"相差不到 0.01：放一点点进去，{rest}的夏普几乎不动。"
    else:
        luck = "不太像运气"
        if a.t < 2:
            luck = "到 2 左右才不像运气"
        elif i.tier == "rest":
            luck = "可它是从许多条没通过的里挑出来的，光靠运气也可能有这么高"
        why += f"高出 {_two(a.gap)}（t {a.t:.1f}，{luck}）。"
    step = f"还是 {_two(now)}" if still else f"从 {_two(now)} 到 {_two(little)}"
    why += f"{small}，{rest}的夏普{step}；{much}"
    if _too_much(a):
        why += f"反而是 {_two(after)}：放多了。"
    else:
        why += f"{'还是' if turn == '一样' else '到'} {_two(after)}。"
    if round(own, 2) <= 0:  # it only fell less than the pool, or moved against it
        insured = f"，过门槛只因为它和{rest}的相关是负的，像花钱买保险。"
        why += "它自己没赚到钱" + (insured if stands > 0 and not lost else "。")
    return why


def _in_brief(a: bk.Added) -> str:
    """The other version of a newcomer against its hurdle, in one line."""
    told = {
        1: f"高出 {_two(a.gap)}（t {a.t:.1f}，到 2 左右才不像运气）",
        0: "和门槛一样高",
        -1: "没到门槛",
    }[_stands(a)]
    return f"它自己的夏普 {_two(a.own['sharpe'])}，门槛 {_two(a.line)}，{told}。"


def _in_the_falls(a: bk.Added, rest: str) -> str:
    """The market's bad months: how the newcomer did, and what a little of it does to the rest there."""
    if _no(a.own["bad"]):
        return ""
    now, little = a.before["bad"], a.little["bad"]
    turn = _in_a_fall(little, now, ("更不扛跌", "", "更扛跌"))
    step = f"从 {_pct(now)} 到 {_pct(little)}，{turn}" if turn else f"还是 {_pct(now)}"
    return (
        f"标普大跌的月份，它平均每月 {_pct(a.own['bad'])}；只放一小份进去，{rest}{step}。"
        f"这 {a.corr['worst'].n} 个月里，它和{rest}一起亏了 {a.both_lost:.0f} 个月。"
    )


def _newcomer(
    i: Item,
    a: bk.Added,
    real: Optional[bk.Added],
    rest: str,
    method: str,
    span: Tuple[str, str],
) -> str:
    """One newcomer's card. The version that decides speaks, in the words and in both tables; the other gets one line."""
    low = _weaker(a, real)
    by = "逐股回放" if low is real else "纸面"
    lead, other = f"按{by}：", ""
    if real is None:
        other = f"{_no_replay(i)}，只有纸面的数：小账户真去买卖会差多少，看不出来。"
    elif i.traded:
        how = "，按整张合约" if i.contracts else ""
        by, lead = "逐股回放", f"存下来的就是逐股回放（从 {_dollars(i)}起{how}）："
    elif low is real:
        other = f"纸面：{_in_brief(a)}"
    else:
        other = f"逐股回放：{_in_brief(real)}"
        if _stands(real) > _stands(a):
            other += "比纸面好，可是两个数里按差的那个看。"
    said = _why(i, low, rest, method) + _in_the_falls(low, rest)
    if (a.first, a.last) != span:  # the base book can start later than the pool
        said += f"这里只用两边都有的年份：{a.first} 到 {a.last}。"
    books = (low.before, low.little, low.after, low.own)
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
        if (c := low.corr.get(kind))
    ]
    return (
        f'<div class="bknew"><h3>{esc(i.name)}</h3><p><b>{_answer(i, a, real)}。</b>{lead}{said}</p>'
        + f"<p>{other}</p>" * bool(other)
        + page._table(
            [f"它按<wbr>{by}", rest, "放<wbr>一小份", "按所选<wbr>办法放", "它自己"], rows, 1
        )
        + page._table([f"{by}<wbr>和{rest}的相关", "相关", "95% 范围", "用了"], seen, 1)
        + "</div>"
    )


def _worth(r: Result) -> str:
    if not r.added:
        why = (
            "勾一条池子以外的策略，这里就会算它值不值得加进去。"
            if r.pool
            else "没有现有池子可以比：池子是空的、读不出它的曲线，或者和勾选的几条没有足够的共同年份。"
        )
        return _panel("值不值得加进池子", "", f'<p class="mute">{why}</p>')
    over, level, paper, much = [], [], [], []
    for i, a, real in r.added:
        low = _weaker(a, real)
        stands = _stands(low)
        if stands > 0:
            over.append(i.name)
            if _too_much(low):
                much.append(i.name)
        elif stands == 0:
            level.append(i.name)
        elif _stands(a) > 0:
            paper.append(i.name)
    means = f"过门槛的：{_names(over)}。" if over else "没有一条过门槛。"
    if paper:
        means += f"只有纸面过了、逐股回放不达标的：{_names(paper)}。"
    if level:
        means += f"和门槛一样高的：{_names(level)}。"
    if much:
        means += f"{_names(much)} 按“{bk.WEIGHTINGS[r.method].zh}”放进去反而拉低夏普：过门槛只说明放一点点有用，不说明放这么多也有用。"
    blocks = "".join(
        _newcomer(i, a, real, "池子", r.method, r.span) for i, a, real in r.added
    )
    beside = (
        page._fold(
            "bk-base",
            f"不和池子比，改和现有底仓（{BASE[0]} {BASE[1]}）比",
            '<div class="bkgrid">'
            + "".join(
                _newcomer(i, a, real, "底仓", r.method, r.span) for i, a, real in r.beside
            )
            + "</div>",
        )
        if r.beside
        else ""
    )
    return _panel(
        "值不值得加进池子",
        f"样本内 · {' 到 '.join(r.span)} · 每条都和整个池子比；池子里现在有：{'、'.join(esc(i.name) for i in r.pool)}",
        "<p>门槛 = 它和池子的相关 × 池子的夏普。它自己的夏普高过门槛，放一点点进去，池子的夏普才会变高。</p>"
        f'<div class="bkgrid">{blocks}</div>'
        + page._read(
            "一条策略自己不强，也可能值得放：相关越低，门槛越低。所以光过门槛不难，还要看高出的部分像不像运气：t 到 2 左右才不像。"
            "有逐股回放的，门槛用纸面和回放各算一次，按差的那个回答；小表里它用的也是那一个，左上角写着是哪个，池子和底仓用的是存下来的收益。"
            "放一小份：两边先调到一样的波动，再放一成它、九成池子；它实际出的风险写在上面那段里。"
            "按所选办法放：也只是池子加上它这一条，不是上面勾的整个篮子；所以勾了几条的时候，或者作答的是逐股回放的时候，它占的钱和风险会和表 3 里的不一样。"
            "标普大跌的月份单看一次：平时各走各的、大跌时一起亏，等于没有分散。",
            means,
        )
        + beside,
    )


def _matrix(
    t: bk.CorrTable, names: Sequence[str], lost: Optional[pd.DataFrame] = None
) -> str:
    def cell(a: str, b: str) -> str:
        if a == b:
            return '<td class="n mute">—</td>'
        c = t.of(a, b)
        if _no(c.value):
            return '<td class="n mute">—</td>'
        tone = "248,113,113" if c.value > 0 else "77,166,255"
        return (
            f'<td class="n" style="background:rgba({tone},{0.42 * abs(c.value):.2f})">{_signed(c.value)}'
            f'<span class="bkci">{_signed(c.low)} 到 {_signed(c.high)}</span>'
            + (
                ""
                if lost is None
                else f'<span class="bkci">一起亏 {lost.at[a, b]:.0f} 个月</span>'
            )
            + "</td>"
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
    else:
        means = (
            f"最不像的是 {esc(a)} 和 {esc(b)}（{_signed(low.value)}，{_moves(low.value)}），"
            f"最像的是 {esc(c)} 和 {esc(d)}（{_signed(high.value)}，{_moves(high.value)}）。"
        )
    both = None
    if r.down is not None:
        both, usual = r.down
        a, b = max(combinations(r.names, 2), key=lambda p: both.at[p])
        who = "两条" if len(pairs) == 1 else f"最常一起亏的是 {esc(a)} 和 {esc(b)}，"
        means += (
            f"标普最差的 {r.bad_months} 个月里，{who}一起亏了 {both.at[a, b]:.0f} 个月"
            f"（{both.at[a, b] / r.bad_months:.0%}）；别的月份是 {usual.at[a, b]:.0%}。"
        )
    more = {
        "worst": f"只看标普最差的 {r.bad_months} 个月",
        "beyond_market": "去掉跟着大盘动的部分以后",
        "day": "按每天算" + ("（会偏向 0：有的账按开盘记，有的按收盘记，同一天只重叠一部分）" if r.mixed else ""),
    }
    note = (
        '<p class="mute small">相关只看各自离自己的平均多远，两条月月都亏，相关也可以是负的；'
        "而且只挑标普跌得最多的月份，相关本来就会变小。所以这里先看一起亏了几个月。</p>"
    )
    return _panel(
        "两两之间一起动吗",
        f"每月收益的相关，{month.n} 个月，样本内，用存下来的收益，没有换成逐股回放",
        _matrix(month, r.names)
        + page._read(
            "+1 是同涨同跌，0 是各走各的，-1 是正好相反。红色一起动，蓝色反着动，颜色越深越强。小字是 95% 的范围。",
            means,
        )
        + "".join(
            page._fold(
                f"bk-{k}",
                zh,
                _matrix(r.corr[k], r.names, both if k == "worst" else None)
                + (note if k == "worst" else ""),
            )
            for k, zh in more.items()
            if k in r.corr
        ),
    )


def _weights(r: Result) -> str:
    h = r.held

    def book(i: Item) -> str:
        said = _better_on_paper(r, i)
        return (
            f'{esc(i.what)}<br><span class="mute">{esc(i.title)}</span>'
            + f'<br><span class="warn">{said}</span>' * bool(said)
        )

    def replayed(i: Item) -> str:
        if i.name not in r.real.index:
            return _no_replay(i)
        real = _two(r.real.at[i.name, "sharpe"])
        same = '，<span class="nw">存下来的就是它</span>' if i.traded else ""
        return f'{real}<br><span class="mute">{_dollars(i)}{same}</span>'

    rows = [
        [
            esc(i.name),
            book(i),
            f"{h.times[i.name] / h.times.sum():.0%}",
            f"{h.risk[i.name]:.0%}",
            f"{h.times[i.name]:.2f} 倍",
            _two(r.own.at[i.name, "sharpe"]),
            replayed(i),
            _pct(r.own.at[i.name, "max_dd"]),
            f"{i.daily.index[0]:%Y-%m} 到 {i.daily.index[-1]:%Y-%m}",
        ]
        for i in r.chosen
    ]
    total = round(float(h.times.sum()), 2)
    all_of = "几条加起来" if len(r.chosen) > 1 else "这一条"
    means = f"{all_of}是 {total:.2f} 倍的仓位（每本账按存下来的大小算 1 倍，它自己里面用的杠杆没算进来）"
    free = [i.name for i in r.chosen if not i.funded]
    tied = round(float(h.times.drop(free).sum()), 2)
    need = "不用另外借钱"
    if tied > 1:
        half = "（比如 M-010，平均约一半）" * any(i.key == "M-010" for i in r.chosen)
        need = f"超过 1 倍，要借钱；不过账里本来就放着国库券或现金的{half}，真正要借的没有这么多。借钱只按国库券利率算，实际会更贵"
    if free:
        means += f"。{_names(free)} 不占本金：放大要的是更多的保证金，不是借钱"
        need = f"占本金的共 {tied:.2f} 倍，{need}"
    if len(free) < len(r.chosen):
        means += f"{'；' if free else '，'}{need}"
    means += "。"
    way = bk.WEIGHTINGS[r.method]
    aim = "；相关先往 0 收一点再求比例，免得太信这一段历史，所以只是接近这个目标" if way.shrunk else ""
    lots = "（期货按整张合约）" * any(i.contracts for i in r.chosen)
    return _panel(
        "每条放多少",
        f"{esc(way.zh)}：{esc(way.how)}{aim}",
        '<p class="mute small bkslide">往左滑，看放大几倍和两个夏普。</p><div class="bksize">'
        + page._table(
            [
                "表 3",
                "哪一本账",
                "占多少<wbr>钱",
                "占多少<wbr>风险",
                "放大",
                "自己的<wbr>夏普",
                "逐股回放<wbr>的夏普",
                "自己的<wbr>最大回撤",
                "存下来的年份",
            ],
            rows,
            2,
        )
        + "</div>"
        + page._read(
            "放大：和存下来的那本账比，要拿几倍的仓位；占本金的账加起来超过 1 倍就是加杠杆，要借钱。"
            "占多少钱：放大以后，它的仓位占全部的几成。占多少风险：篮子的波动里，它出了几成。"
            "自己的夏普和回撤，是它单独调到 10% 波动、在同一段年份里的数，用的是存下来的收益：右边写着“存下来的就是它”的，本来就是逐股回放，别的是纸面。"
            f"逐股回放的夏普：同一本账从一个小账户起，按整股{lots}再买卖一遍，每单的手续费和滑点都付；两个夏普都减掉一样的现金。"
            "放多少是看着这段年份算的，当年并不知道（样本内）。",
            means,
        ),
    )


def _method_notes(r: Result) -> str:
    first = r.span
    lots = BY_CONTRACT * any(i.contracts for i in [*r.chosen, *r.pool])
    banded = [i.name for i in r.chosen if i.banded and i.name in r.real.index]
    lines = [
        "只用跑完时存下来的每日收益，没有重跑，也没有接长。2025-09-30 以后的数一律不用。",
        "占本金的账都减掉全部的国库券利率；检验存下的横截面多空和期货的账不占本金，也没算利息，不用减。检验当年一年只扣了七成（每个交易日按 360 天算），"
        "剩下的三成这里补扣掉；单看这一条，只做多的账夏普比检验报告里的低一点，按时间序列做多空的差别很小；补不上的，结果最上面会点名。"
        "评审的账带着账户里现金的利息，期货的也一样，扣的本来就是十成。",
        f"所有的数都用同一段共同的年份：{first[0]} 到 {first[1]}。每本账从第一次有持仓的那天算起，前面空着的日子不算。"
        "卡片自己的页面和报告用的是那本账自己的全部年份（表 3 最后一列），所以同一个夏普两边会不一样，可能高也可能低。",
        "每条自己的交易成本已经扣掉。比例固定，每天调回去；几条策略之间调仓的成本没有算。",
        f"每本账的夏普按每天的收益算（× √252）。“{STUDY[1]}”那页比较用的，按每月的收益算（× √12）：涨跌隔几天就互相抵消的，按月看更稳，"
        "夏普高一些；一连几天同方向的，正好相反。" + "那页的“底仓”是 M-010，它说的“一成风险”就是这里的“放一小份”。" * bool(r.added),
        "和".join(f"“{w.zh}”" for w in bk.WEIGHTINGS.values() if w.shrunk)
        + "：相关用 Ledoit-Wolf 往 0 收过再求比例；表里的波动和风险占比用没收过的。",
        "纸面和逐股回放：纸面是目标比例乘每日收益，按成交多少扣成本。逐股回放是跑完以后把同一套目标交给一个小账户再走一遍："
        "只买整股，第二天开盘成交，付 IBKR 每单的手续费和滑点。对检验来说它只是核对，不改结论；现在的评审本来就按它下结论，存下来的也就是它。"
        f"{lots}曲线、两两的相关和表 1、表 2 用的是存下来的收益；“值不值得加进池子”里每条的答案和小表，用两个里差的那个。"
        + (
            f"{_names(banded)}的纸面账有不交易区间，只调到区间边上：目标已经是 0 的基金也各留一点，每只很少，几十只加起来可以占到持仓的四分之一，"
            "照样赚赔。逐股回放会卖干净，所以两个夏普的差别不只来自手续费和整股。"
        )
        * bool(banded),
        "相关按月算：检验的账从开盘记到开盘，总评审的账从收盘记到收盘，两种放在一起时同一天只重叠一部分，按天算会偏向 0。"
        "逐股回放按收盘记，和按收盘记的账比没有这个偏差。",
        "95% 的范围用 Fisher z 的公式算；t 是高出的部分 ÷ √(1 − 相关²) × √年数，也就是拿它对池子做回归时截距的 t。没有模拟，也没有重抽。",
        "门槛的来源：Benhamou 和 Guez（2018，arXiv:1807.09864）命题 3，只做多、不加杠杆时该不该放进一个资产。",
        "“去掉大盘以后”：两边都先减去跟着标普动的那部分，再算相关。",
        "每个数各自四舍五入，所以两个数相减，末位可能差 1。",
    ]
    if abs(r.held.vol_times - 1) > 0.001:
        extra = r.table.at["basket", "sharpe"] * (r.held.vol_times - 1)
        by_day = "几乎一样"
        if round(abs(extra), 2):
            by_day = f"会算{'高' if extra > 0 else '低'} {abs(extra):.2f}"
        lines.append(f"这个篮子里有的账按开盘记、有的按收盘记，所以合起来的波动用每月的相关算。要是按天算，夏普{by_day}。")
    title = "怎么算的" + (
        f" · {PRIVATE}" if r.private else ""
    )  # it stands outside the panels
    return page._fold(
        "bk-how", title, "<ul>" + "".join(f"<li>{x}</li>" for x in lines) + "</ul>"
    )


# ----------------------------------------------------------------------------- the list file
Basket = Tuple[FrozenSet[str], str]  # the strategies' keys and the weighting


def _same(look: FrozenSet[str], method: str) -> Basket:
    """The basket a look counts as. Two strategies at one volatility get half each under the first three weightings,
    however they move together, so those are one basket."""
    halves = len(look) == 2 and method in ("equal_risk", "most_diversified")
    return look, "equal_vol" if halves else method


def _told(lines: Sequence[dict]) -> Tuple[Set[Basket], Dict[Basket, dict]]:
    """(the different baskets looked at, the ones kept now with the line that kept them)."""
    seen, kept = set(), {}
    for x in lines:
        basket = (frozenset(x["s"]), x["w"])
        if x["do"] == "look":
            seen.add(_same(*basket))
        elif x["do"] == "keep":
            kept[basket] = x
        else:
            kept.pop(basket, None)
    return seen, kept


def _address(keys: Sequence[str], method: str, everything: bool) -> str:
    asked = [("go", "1"), ("w", method), *(("s", k) for k in keys)]
    return "/basket?" + urlencode(asked + ([("all", "1")] if everything else []))


def _button(do: str, words: str, keys: Sequence[str], method: str) -> str:
    said = json.dumps({"s": list(keys), "w": method})
    return f'<button type="button" class="bkb" data-do="{do}" data-basket="{esc(said)}">{words}</button>'


def _gone_html(gone: Sequence[str], cards: Sequence[Card], everything: bool) -> str:
    """The strategies an address names and the result leaves out, each with the reason and the way back."""
    there = {c.card: c for c in cards if c.card}
    said = []
    for key in gone:
        card, _, form = key.partition(".")
        c = there.get(card)
        why = "不在货架上"
        if c and c.tier == "rest" and not everything:
            why = f"{_unsettled(c.pill[1])}，要先打开挑策略下面的开关"
        elif c:  # a card that became a candidate shows the book of its review
            why = c.problem or f"现在用的是另一本账，请在“{TIERS[c.tier]}”里重新勾"
        name = card + {"long": " 只做多", "ls": " 多空"}.get(form, form and f".{form}")
        said.append(f"{esc(name)}（{esc(why)}）")
    return f'<p class="warn small">没有算进来：{"；".join(said)}。</p>'


def _figure(x: Any) -> bool:
    """A number, or nothing. An empty word is neither, and the table could not print it."""
    return x is None or (isinstance(x, (int, float)) and not isinstance(x, bool))


def _readable(x: Any) -> bool:
    """Whether a line of the file holds what the page reads from it: a hand edit must not take the page down."""
    if not isinstance(x, dict) or x.get("do") not in ACTIONS:
        return False
    keys, names = x.get("s"), x.get("names") or []
    books = [x.get(k) or {} for k in ("basket", "pool")]
    if not _figure(x.get("sold")):
        return False
    return (
        isinstance(x.get("w"), str)
        and isinstance(keys, list)
        and isinstance(names, list)
        and bool(keys)
        and all(isinstance(k, str) for k in [*keys, *names])
        and all(isinstance(b, dict) for b in books)
        and all(_figure(b.get(k)) for b in books for k in ("sharpe", "max_dd"))
    )


def _list_html(
    kept: Dict[Basket, dict], lost: int, base: str, private: Set[str]
) -> str:
    rows = []
    for x in reversed(list(kept.values())):
        mine, pool = x.get("basket") or {}, x.get("pool") or {}
        held_back = x.get("private") or private & set(x["s"])
        years = "–".join(str(x.get(k, ""))[:4] for k in ("first", "last"))
        names = [f'<span class="nw">{esc(n)}</span>' for n in x.get("names") or x["s"]]
        rows.append(
            [
                f'<span class="nw">{esc(str(x.get("at", ""))[:10])}</span>',
                f'<a href="{esc(base + _address(x["s"], x["w"], bool(x.get("all"))))}">{"、".join(names)}</a>'
                + (f' <span class="tag bkpv">{PRIVATE}</span>' if held_back else ""),
                esc(bk.WEIGHTINGS[x["w"]].zh if x["w"] in bk.WEIGHTINGS else x["w"]),
                f'<span class="nw">{esc(years)}</span>',
                _two(mine.get("sharpe")),
                _two(x.get("sold")),
                _two(pool.get("sharpe")),
                _pct(mine.get("max_dd")),
                _button("drop", "拿掉", x["s"], x["w"]),
            ]
        )
    body = (
        '<div class="bkkept">'
        + page._table(
            [
                "存的日子",
                "策略",
                "怎么分配",
                "年份",
                "夏普<wbr>（纸面）",
                "按逐股<wbr>回放",
                "当时的<wbr>池子",
                "最大<wbr>回撤",
                "",
            ],
            rows,
            4,
        )
        + "</div>"
        if rows
        else '<p class="mute">还没有存过。</p>'
    )
    if lost:
        body += f'<p class="warn small">存篮子的文件里有 {lost} 行读不出来，没有算进来。</p>'
    return _panel(
        "存下的篮子",
        "你存下来、以后再看的篮子；点名字重新打开。表里是存的那天算的数，样本内：按逐股回放的，是把有回放的换进去再算一次；"
        "别的都用存下来的收益。年份不一样的不能直接比",
        body + '<p class="mute small">这里只是存下来，不会改策略池。要成候选，先走总评审；要上模拟盘或实盘，要你在对话里说。</p>',
    )


def _marked(shown: str, look: FrozenSet[str], method: str, private: bool) -> str:
    """The results, with the basket the browser reports as looked at, and :data:`PRIVATE` in the head of every panel."""
    said = json.dumps({"s": sorted(look), "w": method}) if look else ""
    return (
        '<div class="bkres'
        + (f' bkpriv" style="--private: \'{PRIVATE}\'"' if private else '"')
        + (f' data-look="{esc(said)}">' if look else ">")
        + shown
        + "</div>"
    )


class Desk:
    """The tab: its page and the lines of its file."""

    def __init__(self, home: Any, data: Path):
        self.reader = curves.Reader(data)
        self.blob: Callable[[state.Repo, str], bytes] = home._blob
        named = os.getenv("RESEARCH_BASKETS_FILE")
        self.file = Path(named or data / "strategy_baskets/baskets.jsonl")
        self.own_folder = not named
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
        text = self.file.read_text(encoding="utf-8", errors="replace")
        for raw in filter(None, text.split("\n")):
            try:
                x = json.loads(raw)
            except ValueError:
                x = None
            if _readable(x):
                out.append({**x, "w": bk.RENAMED.get(x["w"], x["w"])})
            else:
                lost += 1
        return out, lost

    def _work(self, cards: Sequence[Card], chosen: Sequence[Item], method: str):
        items = [i for c in cards for i in c.items]
        r = work(
            chosen,
            [i for i in items if i.tier == "pool"],
            next((i for i in items if i.key == BASE[0]), None),
            market(self.reader),
            method,
        )
        lost = [c.card or c.title for c in cards if c.tier == "pool" and not c.items]
        if lost:
            r.notes.append(f"池子里还有 {'、'.join(lost)}，读不出它的曲线，没有算进池子")
        unpaid = [
            i.name
            for i in {i.key: i for i in [*r.chosen, *r.pool]}.values()
            if i.unpaid
        ]
        if unpaid:
            r.notes.append(
                f"{'、'.join(unpaid)}：检验时只扣了七成的国库券利率，剩下的三成补不上（中间文件不全），它的夏普会偏高一点"
            )
        return r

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
        method = bk.RENAMED.get(method, method)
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
            out += _gone_html(gone, cards, everything)
        if not chosen:
            out += _panel("结果", "", "<p>勾一条或几条策略，马上算出放在一起的结果。</p>")
        else:
            keys = [i.key for i in chosen]
            button = (
                _button("drop", "已存下，拿掉", keys, method)
                if (frozenset(keys), method) in kept
                else _button("keep", "存下这个篮子", keys, method)
            )
            try:
                r = self._work(cards, chosen, method)
                look = _counted(r.chosen, r.pool)
                looked = len(seen | {_same(look, method)}) if look else 0
                shown = (
                    _summary(r, looked, button, base)
                    + _chart(r)
                    + _worth(r)
                    + _together(r)
                    + _weights(r)
                    + _method_notes(r)
                )
                out += _marked(shown, look, method, bool(r.private))
            except bk.BasketError as exc:
                out += _panel("结果", "", f'<p class="warn">算不了：{esc(exc)}</p>')
        private = {i.key for c in cards for i in c.items if i.private}
        return out + _list_html(kept, lost, base, private)

    def _whole(self, v, links, cards, ticked, method, everything, results) -> str:
        from knowledge.shared.book_chart import plotly_script

        why = v.covers_problem or ("" if v.ledger else "账本读不到，或者里面是空的")
        body = (
            f'<div class="thead"><div class="idl"><a href="{esc(links.base + "/#gal")}">← 研究主页</a>　策略篮子</div>'
            "<h1>策略篮子：挑几条策略，看放在一起怎么样</h1>"
            '<p class="small">一条策略自己不强，也可能值得放进池子，前提是它和池子不一起动。勾选几条，结果马上重算。'
            "全部是样本内的数，用来挑和比，不能证明以后也这样。</p></div>"
            f'<style>{CSS}</style><div class="bkcols">'
            + _shelf_html(cards, ticked, method, everything, links, why)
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
                on_basket=True,
                find=links.base + "/find",
            )
            + f'<div class="rh-panes"><div class="rh-pane rh-solo">{page.scope(body)}</div></div>',
            SCRIPT,
            head=plotly_script(),
        )

    # ------------------------------------------------------------------ the one write
    def _append(self, line: dict) -> None:
        folder = self.file.parent
        hide = folder / ".gitignore"
        if not folder.exists() or (
            self.own_folder and not (hide.exists() and hide.stat().st_size)
        ):
            # git must not see it: the list can hold numbers of licensed data, the repository is public, and the checkout
            # the data live in can be older than the line about this folder in its .gitignore
            folder.mkdir(parents=True, exist_ok=True)
            hide.write_text("*\n", encoding="utf-8")
        with open(self.file, "a+b") as f:
            if f.seek(
                0, os.SEEK_END
            ):  # a last line cut short must not swallow this one
                f.seek(-1, os.SEEK_END)
                if f.read(1) != b"\n":
                    f.write(b"\n")
            f.write((json.dumps(line, ensure_ascii=False) + "\n").encode())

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
        look: FrozenSet[str] = frozenset()
        if (
            what != "drop"
        ):  # a basket can be taken off after one of its strategies has left the shelf
            cards = self.cards(v)
            there = {i.key: i for c in cards for i in c.items}
            if not set(keys) <= set(there):
                return 400, {"why": "有的策略不在货架上"}
            chosen = [there[k] for k in keys]
            pool = [i for i in there.values() if i.tier == "pool"]
            if what == "keep":
                try:
                    r = self._work(cards, chosen, method)
                except bk.BasketError as exc:
                    return 400, {"why": str(exc)}
                pool = r.pool
                line.update(_record(r, v.repo.sha))
            look = _counted(chosen, pool)
        with self._lock:
            seen, kept = _told(self.lines()[0])
            fresh = bool(look) and _same(look, method) not in seen
            if fresh:  # keeping a basket is a look at it too
                at = {"at": line["at"], "do": "look", "s": sorted(look), "w": method}
                self._append(at)
            there_now = (frozenset(keys), method) in kept
            new = {"look": fresh, "keep": not there_now, "drop": there_now}[what]
            if new and what != "look":
                if what == "keep":
                    line["looked"] = len(seen) + fresh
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
        "private": bool(r.private),
        "first": r.span[0],
        "last": r.span[1],
        "months": r.months,
        "weights": {n: round(float(w), 4) for n, w in r.held.weights.items()},
        "basket": {**book("basket"), "vol_before": round(r.held.vol_before, 4)},
        "sold": None if _no(r.sold) else round(float(r.sold), 4),
        "pool": book("pool") if r.pool else None,
        "commit": sha[:12],
    }


# ----------------------------------------------------------------------------- the shelf, drawn
def _line_html(c: Card, ticked, links: page.Links) -> str:
    own = BASE[0] if c.tier == "base" else c.title  # a pool entry without a card
    name = page.a(links.topic(c.card), c.card) if c.card else esc(own)
    boxes = "".join(
        f'<label class="bki"><input type="checkbox" name="s" value="{esc(i.key)}"{" checked" if i.key in ticked else ""}>'
        f'<span>{"" if c.card and c.card in i.name else esc(i.name) + "："}{esc(i.what)}'
        + ("" if i.held else ' <span class="tag">只作比较</span>')
        + f' <span class="bky">{i.daily.index[0]:%Y}–{i.daily.index[-1]:%Y}</span></span></label>'
        for i in c.items
    )
    if any(i.private for i in c.items):
        boxes += f'<span class="tag bkpv">{PRIVATE}</span>'
    if c.problem:
        boxes += f'<p class="warn small">{esc(c.problem)}</p>'
    return (
        f'<div class="bkc"><div class="top2"><span class="id">{name}</span>{page._pill(*c.pill) if c.pill[1] else ""}</div>'
        f'<div class="bkn">{esc("" if name == esc(c.title) else c.title)}</div>'
        + (f'<div class="mute small">{esc(c.stage)}</div>' if c.stage else "")
        + f"{boxes}</div>"
    )


def _shelf_html(
    cards: Sequence[Card],
    ticked,
    method: str,
    everything: bool,
    links: page.Links,
    why: str,
) -> str:
    def tier(key: str) -> str:
        mine = [c for c in cards if c.tier == key]
        body = (
            "".join(_line_html(c, ticked, links) for c in mine)
            or '<p class="mute small">现在没有。</p>'
        )
        return f'<fieldset class="bkt bkt-{key}"><legend>{TIERS[key]}（{len(mine)}）</legend>{body}</fieldset>'

    options = "".join(
        f'<option value="{k}" data-how="{esc(w.how)}。"{" selected" if k == method else ""}>{esc(w.zh)}'
        f'{"（默认）" if k == bk.DEFAULT else ""}</option>'
        for k, w in bk.WEIGHTINGS.items()
    )
    rest = sum(c.tier == "rest" for c in cards)
    return (
        '<form class="panel bkshelf" id="rh-bk" action="/basket" method="get" autocomplete="off"><input type="hidden" name="go" value="1">'
        '<div class="phead"><h2>挑策略</h2></div><p class="mute small">每张卡片只摆它封面上那次运行存下来的账。'
        "标了“只在本机看”的不能外传；没标的，也不等于可以外传。</p>"
        + (f'<p class="warn small">这里不全：{esc(why)}。</p>' if why else "")
        + f'<label class="bkw">怎么分配<select name="w">{options}</select></label>'
        f'<p class="mute small" id="rh-bkhow">{esc(bk.WEIGHTINGS[method].how)}。</p>'
        f'<p class="mute small">{TRIED}</p>'
        f'<input type="checkbox" class="sbx" id="rh-bkall" name="all" value="1"{" checked" if everything else ""}>'
        + "".join(tier(k) for k in ("pool", "pass", "base"))
        + f'<div class="gtools"><label class="swt" for="rh-bkall">把没通过、还没检验的也摆出来（{rest}）</label></div>'
        + tier("rest")
        + '<noscript><button class="bkb">算一下</button></noscript>'
        + '<a class="bkdown" href="#rh-bkout">看结果 ↓</a></form>'
    )


CSS = """
.rh .rh-bkcols { display: grid; grid-template-columns: 320px minmax(0, 1fr); gap: 14px; align-items: start; }
.rh .rh-bkshelf { position: sticky; top: 92px; max-height: calc(100vh - 106px); overflow-y: auto; }
.rh .rh-bkshelf, .rh .rh-bkt-rest { scrollbar-width: thin; scrollbar-color: var(--line) transparent; }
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
.rh .rh-tag.rh-bkpv { color: var(--tx); border-color: var(--tx2); }
.rh .rh-bkpriv .rh-phead::after { content: var(--private); color: var(--tx); border: 1px solid var(--tx2);
  border-radius: 4px; padding: 1px 7px; font-size: 11px; }
.rh .rh-bky { color: var(--tx2); white-space: nowrap; }
.rh .rh-bkshelf .rh-gtools { margin: 14px 0 0; }
.rh .rh-bkshelf .rh-sbx:not(:checked) ~ .rh-bkt-rest { display: none; }
.rh .rh-bkshelf .rh-sbx:focus-visible ~ .rh-gtools .rh-swt { outline: 2px solid var(--blue); outline-offset: 2px; }
.rh .rh-bkdown { display: none; }
.rh .rh-bkout { min-width: 0; scroll-margin-top: 104px; }
.rh .rh-bkout[aria-busy=true] { opacity: .45; }
.rh .rh-bkhead { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px 16px; flex-wrap: wrap; }
.rh .rh-bksay { font-size: 16px; font-weight: 600; line-height: 1.5; margin: 0; flex: 1 1 380px; }
.rh .rh-bkb { background: var(--bg2); color: var(--blue); border: 1px solid var(--sayline); border-radius: 6px;
  padding: 7px 14px; font: 600 13px var(--sans); cursor: pointer; white-space: nowrap; }
.rh td .rh-bkb { padding: 3px 10px; font-weight: 500; font-size: 12px; }
.rh .rh-bkb:hover { background: var(--hover); }
.rh .rh-bkgrid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr)); gap: 14px; }
.rh .rh-bknew { background: var(--bg2); border: 1px solid var(--line2); border-radius: 6px; padding: 10px 14px 12px; min-width: 0; }
.rh .rh-bknew h3 { margin: 0 0 4px; }
.rh .rh-bknew table { margin-top: 8px; }
.rh .rh-bkm { width: auto; }
.rh .rh-bkm th { white-space: normal; text-transform: none; font-size: 12px; min-width: 86px; vertical-align: bottom; }
.rh .rh-bkm th, .rh .rh-bkm td:first-child { word-break: keep-all; }
.rh .rh-bkm tr:hover td { background: none; }
.rh .rh-bkm td { border: 1px solid var(--card); }
.rh .rh-bkci { display: block; font-size: 11px; color: var(--tx2); }
.rh .rh-bksize th { white-space: normal; word-break: keep-all; vertical-align: bottom; }
.rh .rh-bksize td:first-child { min-width: 84px; word-break: keep-all; }
.rh .rh-bksize td:nth-child(2) { min-width: 168px; }
.rh .rh-bksize td:nth-child(7) { min-width: 92px; white-space: normal; }
.rh .rh-bkkept td:nth-child(3) { min-width: 84px; }
.rh .rh-bkslide { display: none; }
@media (max-width: 1100px) {
  .rh .rh-bkcols { grid-template-columns: minmax(0, 1fr); }
  .rh .rh-bkshelf { position: static; max-height: none; }
  .rh .rh-bkt-rest { max-height: 60vh; overflow-y: auto; }
  .rh .rh-bkdown { display: inline-block; margin-top: 10px; font-size: 13px; }
}
@media (max-width: 760px) {
  .rh .rh-bkout td, .rh .rh-bkout th { padding-left: 5px; padding-right: 5px; }
  .rh .rh-bki { padding: 8px 0; }
  .rh .rh-bkslide { display: block; }
  .rh .rh-bcw { padding: 10px 8px; }
  .rh .rh-bknew td, .rh .rh-bknew th { padding-left: 4px; padding-right: 4px; }
  .rh .rh-bknew th { white-space: normal; word-break: keep-all; vertical-align: bottom; }
  .rh .rh-bknew td:first-child { min-width: 66px; }
  .rh .rh-bkout details .rh-bknew { background: none; border: 0; padding: 0; }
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
      .catch(function(){ throw new Error("主页服务器没有回应"); })
      .then(function(r){ return r.json().catch(function(){ return {}; }).then(function(j){
        if (!r.ok) throw new Error(j.why || "主页服务器没收下（" + r.status + "）"); return j; }); });
  }
  // the page counts the different baskets looked at; the server writes one only once
  function look(){
    var b = out.querySelector("[data-look]");
    if (b) send("look", b.getAttribute("data-look")).catch(function(err){
      b.querySelector(".rh-bkcount").append("这一次没记进去：" + err.message + "。");
    });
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
      b.disabled = false; b.textContent = (b.getAttribute("data-do") === "drop" ? "没拿掉：" : "没存上：") + err.message;
    });
  });
  look();
})();
"""
