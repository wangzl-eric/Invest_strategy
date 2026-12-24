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
from alpha_research.research_pack.home import curves, page, pipeline, state, threads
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
    "pass": "通过了，还没进池子的",
    "base": "现在的底仓",
    "rest": "没通过、还没定论的",
}
#: one label a line: how a strategy stands (the words of the plain-words plan, 2026-12-24)
LABEL = {"pool": "已在策略池", "pick": "可以入池", "base": "底仓", "open": "还没定论"}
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
#: any other: run past its checks, provisional, to be revised, never made. The card's own page says 还没过关 too, and why
NOT_CLEARED = "总评审不达标，还不能上模拟盘"
#: the three curves: key, id in the lineage registry and name, colour, dash
LINES = {
    "basket": ("M-228 策略篮子：勾选的几条策略放在一起", "#1f5fbf", "solid"),
    "pool": ("M-229 现有池子：策略池里的几条放在一起", "#d97706", "solid"),
    "market": ("M-002 SPY 买入持有（标普 500）", "#8c8c8c", "dash"),
}
SHORT = {"basket": "这个篮子", "pool": "现在的池子", "market": "标普 500"}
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
    short: str = ""  # the plain name the page calls it by (_plain_name)
    private: bool = False  # its numbers may not leave this computer (WITHHELD.md)
    state: str = ""  # its card's label: 没通过, 还没定论, 可以入池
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
    short: str  # its plain name
    #: how far a member of the pool is, and what is left to say of a formal review: 候选，正式评审还没过关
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
            what, weights = "正式评审的账", run / "weights.parquet"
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


def _plain_names(v: state.View, titles: Dict[str, str]) -> Dict[str, str]:
    """card -> the name the page calls it by: the short name of its cover's model in the lineage registry (动量停一停). Where
    two cards share one (信号组合), or a card has none, the first words of its line in Chinese.
    """
    short = {k: page._shorts(v).get(c.model, "") for k, c in v.covers.items()}
    uses = list(short.values())
    out = {}
    for card, title in titles.items():
        own = short.get(card, "")
        out[card] = (
            own if own and uses.count(own) == 1 else re.split("[，。；：]", title)[0]
        )
    return out


def shelf(
    v: state.View, reader: curves.Reader, base: Optional[pd.Series]
) -> List[Card]:
    """Everything that can be ticked, tier by tier."""
    out: List[Card] = []
    rows = {r.id: r for r in v.rows}
    titles = {k: r.zh or r.slug for k, r in rows.items()}
    plain = _plain_names(v, titles)

    def put(tier, c, card, title, pill, key, name, stage="") -> None:
        line = Card(tier, card, title, pill, plain.get(card, title), stage)
        try:
            books = saved_books(c, reader, key, name, tier) if c else []
            more = {
                "title": title,
                "state": pill[1],
                "long_too": any(b.held for b in books),
                "private": c is not None and _withheld(rows.get(card), c.run),
            }
            line.items = [
                replace(b, short=line.short + "（多空）" * (n > 0), **more)
                for n, b in enumerate(books)
            ]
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
            ("pool", LABEL["pool"]),
            c.model if short else p["strategy_id"],
            f"{c.model} {short}" if short else p["strategy_id"],
            pipeline.POOL_ZH.get(p["state"], p["state"]) + (f"，{said}" if said else ""),
        )
    inside = {p["run"] for p in members}
    for r in v.rows:
        c = v.covers.get(r.id)
        if c is None or c.sandbox or c.run in inside:  # one book stands here once
            continue
        tier, pill = "rest", ("other", LABEL["open"])  # tested, and still open
        if r.outcome == "pass":
            key = "pool" if r.stage == "pool" else "pick"
            tier, pill = "pass", (key, LABEL[key])
        elif r.outcome:
            pill = (r.outcome, pipeline.OUTCOME_ZH[r.outcome])
        said = REVIEWED.get(c.verdict, NOT_CLEARED) if c.kind == "review" else ""
        put(tier, c, r.id, titles[r.id], pill, r.id, r.id, said)
    line = Card("base", "", BASE[3], ("lead", LABEL["base"]), BASE[1])
    if base is None:
        line.problem = "存下来的每日收益读不到"
    else:
        name = f"{BASE[0]} {BASE[1]}"
        what = "研究里存下来的账，只做多"
        line.items = [
            Item(BASE[0], name, what, base, "close", True, "base", short=BASE[1])
        ]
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


def _call(*items: Item) -> str:
    """Strategies by their short names, in quotes: some of the names read like a sentence (「动量停一停」)."""
    return "".join(f"「{esc(i.short or i.name)}」" for i in items)


def _apart(new: float, old: float) -> str:
    """How far one Sharpe ratio is from another, read off the two decimals the page shows."""
    d = round(new, 2) - round(old, 2)
    return "一样" if abs(d) < 0.005 else f"{'高' if d > 0 else '低'} {abs(d):.2f}"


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


#: every number of a book: in plain words with the researcher's term behind it, its key, how it prints
ROWS = (
    ("每份风险赚多少（夏普）", "sharpe", _two),
    ("每年比现金多赚", "cagr", _pct),
    ("最多跌多少（最大回撤）", "max_dd", _pct),
    ("多赚的除以最多跌的（卡玛）", "calmar", _two),
    ("最差一个月", "worst_month", _pct),
    ("股市大跌时，平均每月", "bad", _pct),
    ("跟着股市动多少（贝塔）", "beta", _two),
)
#: the three that stand on top, large
SCORE = (
    ("每份风险赚多少", "sharpe", _two),
    ("最多跌多少", "max_dd", _pct),
    ("股市大跌时，平均每月", "bad", _pct),
)
#: the ways to split in one plain sentence each; how each is computed (bk.WEIGHTINGS) stands in the closed block
WAYS = {
    "equal_vol": "起伏小的多放钱，让每条的起伏一样大。",
    "equal_risk": "看它们怎么一起动，让每条带来的风险相等。",
    "most_diversified": "和别的越不一起动，放得越多。",
    "equal_money": "每条拿一样多的钱，不管起伏大小。",
}

#: a saved book whose Sharpe ratio is more than this above its replay's is called better on paper
PAPER_BETTER = 0.10
#: how a review of futures traded, beside the words for whole shares; only when a basket holds one
BY_CONTRACT = "期货按整张合约，第二天的结算价成交，付每张合约的费用和滑点。"
NO_WEIGHTS = "持仓没存下来"
#: a saved book bought and sold again in whole shares from a small account (逐股回放), in the words of this page
WHOLE = "按整股买卖"
#: what the lead's study of the weightings found (2026-12-23)
TRIED = "试过的分法里，没有一个在样本外稳定地好过同样波动。"
#: that study's page (G281). It mixes the same saved books the same way; the Sharpe ratios it compares are by months
STUDY = (
    "knowledge/studies/2026-12-23_combination_and_optimizers/2026-12-23_组合和优化器_参考资料.html",
    "组合和优化器",
)


def _dollars(i: Item) -> str:
    return f"{i.capital / 1e4:g} 万美元"


def _no_replay(i: Item) -> str:
    return i.no_replay if i.replay is None else "回放盖不住这些年份，或者几乎没有买卖"


def _better_on_paper(r: Result, i: Item) -> bool:
    """Whether a strategy's saved book beats its replay by more than :data:`PAPER_BETTER`, by the two decimals the page
    shows."""
    if i.name not in r.real.index:
        return False
    paper, real = (round(x.at[i.name, "sharpe"], 2) for x in (r.own, r.real))
    return round(paper - real, 2) > PAPER_BETTER


def _compare(i: Item) -> str:
    """Why a book cannot be held as it stands, and which one can."""
    if NO_WEIGHTS in i.what:
        return f"{NO_WEIGHTS}，看不出做没做空"
    return "要做空 ETF，账户只能做多" + "；要放就放只做多的那本" * i.long_too


def _unsettled(state: str) -> str:
    """How a card that did not pass stands, by the word of its label."""
    return "卡片没通过" if state == pipeline.OUTCOME_ZH["fail"] else "卡片还没定论"


# ----------------------------------------------------------------------------- the answer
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


def _answer(i: Item, a: bk.Added, real: Optional[bk.Added]) -> Tuple[str, str]:
    """Whether to add it, and why, in a few words each. The worse of paper and replay decides. What cannot be held, or has
    not passed, is told so before a word about luck: a hurdle cleared opens no door by itself. No 它 in the reasons: they
    are said of several strategies too."""
    low = _weaker(a, real)
    paper, stands = _stands(a), _stands(low)
    if stands < 0 and paper <= 0:
        return "不值得加", "自己赚的抵不过带来的风险"
    if not i.held:
        return "只能比较，不能加", _compare(i)
    if i.tier == "rest":
        return "先不能加", _unsettled(i.state) + "，达标也不算" * (stands > 0)
    if stands < 0:
        return "先不加", f"纸面上达标，{WHOLE}就不达标"
    if round(low.own["sharpe"], 2) <= 0:
        said = "先不加", "及格线是够了，可是自己没赚到钱"
    elif stands == 0:
        why = f"纸面上达标，{WHOLE}只是刚好" if paper > 0 else "刚好在及格线上"
        said = "加不加差不多", why
    elif low.t < 2:
        said = "还不能说值得加", "高出及格线的那一点，可能只是运气"
    else:
        said = "值得加一点", "高出及格线不少，不太像运气"
    return said[0], said[1] + "（只有纸面的数）" * (real is None)


def _headline(r: Result) -> str:
    """The question the page is for, answered in one sentence: what is ticked and stands outside the pool, does it belong
    there. The reason is said when it is one for all."""
    if not r.added:
        if not r.pool:
            return "现在没有池子可以比，只能看这几条自己。"
        return "这就是现在的池子。再勾一条，看它值不值得放进来。"
    told: Dict[Tuple[str, str], List[Item]] = {}
    for i, a, real in r.added:
        told.setdefault(_answer(i, a, real), []).append(i)
    if len(told) == 1:
        (((verdict, why), items),) = told.items()
        return f"{_who(items, len(r.added))}{verdict}：{why}。"
    short: Dict[str, List[Item]] = {}
    for (verdict, _), items in told.items():
        short.setdefault(verdict, []).extend(items)
    return "，".join(f"{_who(x, len(r.added))}{v}" for v, x in short.items()) + "。"


def _who(items: Sequence[Item], of: int) -> str:
    """Up to two by name; more are counted, with the first one named."""
    if len(items) <= 2:
        return _call(*items) + "都" * (len(items) > 1)
    return f"新勾的 {of} 条都" if len(items) == of else f"{_call(items[0])}等 {len(items)} 条"


def _speaks(r: Result) -> Tuple[float, Optional[float]]:
    """(the basket's Sharpe ratio that stands on top, the one on paper beside it when another one speaks).

    The worse of paper and replay speaks first, as it decides in :func:`_weaker`: the ratio with every replay in place of
    its book, where that is lower. So it does where the two are level and one of the books is better on paper.
    """
    paper = r.table.at["basket", "sharpe"]
    turn = "" if _no(r.sold) else _apart(r.sold, paper)
    level = turn == "一样" and any(_better_on_paper(r, i) for i in r.chosen)
    return (r.sold, paper) if level or turn[:1] == "低" else (paper, None)


def _only_here(r: Result) -> str:
    """The licence line, under the large numbers and above the chart, and again at the head of the full tables."""
    return (
        f"<caption>{'、'.join(esc(n) for n in r.private)}：{PRIVATE}。</caption>"
        * bool(r.private)
    )


def _score(r: Result) -> str:
    """Basket and pool under each other in three numbers, each row marked with its line in the chart."""
    first, paper = _speaks(r)
    itself = set(r.chosen) == set(r.pool)

    def row(key: str, zh: str) -> str:
        cells = [show(r.table.at[key, k]) for _, k, show in SCORE]
        if key == "basket":
            cells[0] = _two(first)
            if paper is not None:
                cells[0] += f"<small>纸面 {_two(paper)}</small>"
        mark = f'<i style="background:{LINES[key][1]}"></i>'
        return (
            f'<tr class="bk-{key}"><th scope="row">{mark}{zh}</th>'
            + "".join(f"<td>{c}</td>" for c in cells)
            + "</tr>"
        )

    head = "".join(f'<th scope="col">{zh}</th>' for zh, _, _ in SCORE)
    rows = row("basket", "现在的池子" if itself else "这个篮子")
    if r.pool and not itself:
        rows += row("pool", "现在的池子")
    return f'<table class="bkscore">{_only_here(r)}<thead><tr><td></td>{head}</tr></thead><tbody>{rows}</tbody></table>'


def _remarks(r: Result) -> List[str]:
    """What the reader must know of this very basket and no other line has said; mostly there is nothing."""
    said = []
    if r.months < bk.SHORT_MONTHS:
        said.append(f"共同的年份只有 {r.months} 个月，上面的数都很不准。")
    for i in r.chosen:
        if not i.held and not any(
            x is i and _answer(i, a, real)[1] == _compare(i) for x, a, real in r.added
        ):
            said.append(f"{_call(i)}只能拿来比较：{_compare(i)}。")
    new = {i.key for i, _, _ in r.added}
    for i in r.chosen:
        if i.key not in new and _better_on_paper(r, i):
            paper, real = (_two(x.at[i.name, "sharpe"]) for x in (r.own, r.real))
            said.append(f"{_call(i)}纸面上每份风险赚 {paper}，{WHOLE}只有 {real}，按后者看。")
    ideas: Dict[str, List[Item]] = {}
    for i in r.chosen:
        ideas.setdefault(i.key.partition(".")[0], []).append(i)
    for books in ideas.values():
        if len(books) > 1:
            can = [b for b in books if b.held]
            said.append(
                f"{_call(*books)}是同一个想法的两本账，一起勾等于给它双份的分量。"
                + (f"留下能持有的{_call(can[0])}就行。" if len(can) == 1 else "")
            )
    return said + [esc(n) + "。" for n in r.notes]


def _mind(r: Result) -> str:
    said = _remarks(r)
    return (
        f'<ul class="bkmind">{"".join(f"<li>{x}</li>" for x in said)}</ul>'
        if said
        else ""
    )


# ----------------------------------------------------------------------------- the chart and the numbers behind it
def _chart(r: Result) -> Tuple[str, str, str]:
    """The shared chart in three pieces: the picture, the table that follows its start date, the script that draws both.

    The script finds its parts by their ids, so the table can stand with the other numbers; it has to come last.
    """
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
    first, last = (f"{d[:4]} 年 {int(d[5:7])} 月" for d in r.span)
    frag = book_chart(
        r.lines,
        specs,
        same_vol="only",  # the lines come in at 10% volatility: no saved return to show, no multiple to name
        excess_name="已经减掉现金",
        element_id="bkchart",
        fig_label="图",
        table_label="表",
        caption=f"{first}到 {last}，{r.months} 个月，样本内",
        compact=True,  # as on a card's own page (G284): on a phone its table has a row per number
    )
    table, run = frag.index('<p class="bc-cap">表　'), frag.index("<script>")
    end = frag.rindex("</div>")
    picture = frag[:table].replace('<p class="bc-cap">图　', '<p class="bc-cap">', 1)
    numbers = re.sub(
        r'<p class="bc-cap">.*?</p>',
        f'<h3>从图上选的起点算：<span id="bkchart_from"></span> 到 {r.span[1]}</h3>',
        frag[table:run],
        count=1,
    )
    return picture + frag[end:], numbers, frag[run:end]


def _side_by_side(r: Result) -> str:
    """Every number of the basket, the pool and SPY."""
    t = r.table
    cols = [k for k in SHORT if k in t.index]

    def cell(k: str, key: str, show: Callable[[Any], str]) -> str:
        said = show(t.at[k, key])
        if key == "max_dd" and not _no(t.at[k, key]):
            said += f"<small>{_trough(r.lines[k])} 见底</small>"
        return said

    body = [[zh, *(cell(k, key, show) for k in cols)] for zh, key, show in ROWS]
    if not _no(r.sold):
        whole = {"basket": _two(r.sold)}
        if all(i.traded for i in r.pool):
            whole["pool"] = _two(t.at["pool", "sharpe"]) if r.pool else "—"
        body.insert(1, [f"每份风险赚多少，{WHOLE}", *(whole.get(k, "—") for k in cols)])
    before = {"basket": r.held.vol_before}
    if r.before:
        before["pool"] = r.before.vol_before
    alone = bk.WEIGHTINGS[r.method].same_vol  # each is brought to 10% before that
    label = "每条先调到 10%，合起来剩下的波动" if alone else "合起来的波动，调到 10% 之前"
    body.append([label, *(_pct(before.get(k)) for k in cols)])
    return page._table(["", *(SHORT[k] for k in cols)], body, 1, fit=True)


def _each(r: Result, links: page.Links) -> str:
    """How much of each strategy the basket holds, and how it does by itself."""
    h = r.held

    def replayed(i: Item) -> str:
        if i.name not in r.real.index:
            return f'<span class="bkwrap">{_no_replay(i)}</span>'
        same = "，存下来的就是它" if i.traded else ""
        return f'{_two(r.real.at[i.name, "sharpe"])}<small>{_dollars(i)}{same}</small>'

    rows = [
        [
            f"<b>{esc(i.short or i.name)}</b><small>{_named(i, links)}　{esc(i.what)}</small>",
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
    head = ["", "占多少钱", "占多少风险", "放大", "每份风险赚多少", WHOLE, "最多跌多少", "存下来的年份"]
    return page._table(head, rows, 1)


def _named(i: Item, links: page.Links) -> str:
    """The id of a strategy: its card's page where it has one."""
    card = i.key.partition(".")[0]
    return (
        page.a(links.topic(card), i.name) if card.startswith("IDEA-") else esc(i.name)
    )


def _newcomer(
    i: Item,
    a: bk.Added,
    real: Optional[bk.Added],
    rest: str,
    method: str,
    span: Tuple[str, str],
) -> str:
    """One newcomer in numbers: against its hurdle on paper and in whole shares, then what a little and a lot of it do. The
    second table is of the version that decides."""
    low = _weaker(a, real)
    verdict, _ = _answer(i, a, real)
    versions = [(WHOLE, real)] if i.traded else [("纸面", a), (WHOLE, real)]
    bars = []
    for zh, x in versions:
        if x is None:
            bars.append(
                [zh, f'<span class="bkwrap">{_no_replay(i)}</span>', "", "", "", ""]
            )
            continue
        stands = _stands(x)
        bars.append(
            [
                zh,
                _two(x.own["sharpe"]),
                _two(x.line),
                _signed(x.gap) if stands else "0.00",
                f"{x.t:.1f}" if stands > 0 else "—",
                {1: "达标", 0: "刚好", -1: "不达标"}[stands],
            ]
        )
    books = (low.before, low.little, low.after, low.own)
    rows = [
        ["它占的钱", "—", f"{low.little_money:.1%}", f"{low.money:.0%}", "100%"],
        ["它占的风险", "—", _plain(f"{low.little_risk:.1%}"), f"{low.risk:.0%}", "100%"],
        *(
            [zh, *(show(b[key]) for b in books)]
            for zh, key, show in ROWS
            if key not in ("cagr", "beta")
        ),
    ]
    seen = [
        [
            zh,
            _signed(c.value),
            f"{_signed(c.low)} 到 {_signed(c.high)}",
            f"{c.n} {'天' if kind == 'day' else '个月'}",
            f"{a.both_lost:.0f} 个月" if kind == "worst" and not _no(a.both_lost) else "",
        ]
        for kind, zh in bk.KINDS.items()
        if (c := low.corr.get(kind))
    ]
    by = WHOLE if low is real else "纸面"
    return (
        f'<div class="bknew"><h4>{_call(i)}{verdict}</h4>'
        + "".join(f"<p>{x}</p>" for x in _odd(i, low, rest, span))
        + page._table(["", "它自己", "及格线", "高出", "t", ""], bars, 1, fit=True)
        + page._table([by, rest, "放一小份", "按所选分法放", "它自己"], rows, 1, fit=True)
        + page._table([f"和{rest}一起动吗", "相关", "95% 范围", "用了", "一起亏"], seen, 1, fit=True)
        + "</div>"
    )


def _odd(i: Item, a: bk.Added, rest: str, span: Tuple[str, str]) -> List[str]:
    """What the numbers of one newcomer cannot say by themselves; mostly nothing."""
    own, now = a.own["sharpe"], a.before["sharpe"]
    stands, turn, said = _stands(a), _apart(a.after["sharpe"], now), []
    lost = (
        now <= 0
    )  # the hurdle still tells what a little of it does, not what a lot does
    if lost:
        said.append(f"这段年份里{rest}自己就没赚到钱，及格线只能当参考。")
    if stands < 0 and turn[0] == "高":
        why = f"{rest}里原来几条的比例也变了"
        if lost and own > now:
            why = f"{rest}在亏钱，放进一大份没亏那么多的，平均下来就高一些"
        said.append(f"按所选分法放反而更高，那是因为{why}。")
    if stands > 0 and _too_much(a):
        said.append("放一点点有用，按所选分法放这么多就反而拉低。")
    if stands > 0 and a.t >= 2 and i.tier == "rest":
        said.append("它是从许多条没通过的里挑出来的，光靠运气也可能有这么高。")
    if stands > 0 and round(own, 2) <= 0 and not lost:
        said.append(f"它自己没赚到钱，达标只因为和{rest}反着动，像花钱买保险。")
    if (a.first, a.last) != span:  # the base book can start later than the pool
        said.append(f"这里只用两边都有的年份：{a.first} 到 {a.last}。")
    return said


def _matrix(
    t: bk.CorrTable, items: Sequence[Item], lost: Optional[pd.DataFrame] = None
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
            f"<small>{_signed(c.low)} 到 {_signed(c.high)}</small>"
            + ("" if lost is None else f"<small>一起亏 {lost.at[a, b]:.0f} 个月</small>")
            + "</td>"
        )

    head = "".join(f'<th class="n">{esc(i.short or i.name)}</th>' for i in items)
    body = "".join(
        f'<tr><td>{esc(i.short or i.name)}</td>{"".join(cell(i.name, j.name) for j in items)}</tr>'
        for i in items
    )
    return f'<div class="scroll"><table class="bkm"><tr><th></th>{head}</tr>{body}</table></div>'


def _together(r: Result) -> str:
    """The ticked strategies two by two: a table for a pair, else a matrix for each way to look at it."""
    kinds = {
        "month": f"每月（{r.corr['month'].n} 个月）",
        "worst": f"标普最差的 {r.bad_months} 个月",
        "beyond_market": "去掉跟着大盘动的部分",
        "day": "每天" + "（会偏向 0：两本账收在不同的时刻）" * r.mixed,
    }
    kinds = {k: zh for k, zh in kinds.items() if k in r.corr}
    both, usual = r.down if r.down is not None else (None, None)
    if len(r.chosen) == 2:
        a, b = r.names
        rows = []
        for k, zh in kinds.items():
            c = r.corr[k].of(a, b)
            lost = (
                f"{both.at[a, b]:.0f} 个月" if k == "worst" and both is not None else ""
            )
            rows.append(
                [zh, _signed(c.value), f"{_signed(c.low)} 到 {_signed(c.high)}", lost]
            )
        shown = page._table(["", "相关", "95% 范围", "一起亏"], rows, 1, fit=True)
    else:
        shown = "".join(
            f"<h4>{zh}</h4>"
            + _matrix(r.corr[k], r.chosen, both if k == "worst" else None)
            for k, zh in kinds.items()
        )
    said = ""
    if both is not None and r.bad_months:
        a, b = max(combinations(r.names, 2), key=lambda p: both.at[p])
        who = {i.name: i for i in r.chosen}
        said = (
            f"<p>标普最差的 {r.bad_months} 个月里，{_call(who[a], who[b])}一起亏了 {both.at[a, b]:.0f} 个月"
            f"（{both.at[a, b] / r.bad_months:.0%}）；别的月份是 {usual.at[a, b]:.0%}。</p>"
        )
    return said + shown


def _numbers(r: Result, chart_table: str, links: page.Links) -> str:
    """Behind one button: every number of the basket, as tables. How they are made stands in :func:`_how`."""
    only = f"<p>{'、'.join(esc(n) for n in r.private)}：{PRIVATE}。</p>" * bool(r.private)
    out = "<h3>篮子、池子和标普 500</h3>" + _side_by_side(r)
    out += "<h3>每条占多少，自己怎么样</h3>" + _each(r, links)
    if r.added:
        out += '<h3>新勾的，放进池子会怎样</h3><div class="bkgrid">'
        out += "".join(
            _newcomer(i, a, real, "池子", r.method, r.span) for i, a, real in r.added
        )
        out += "</div>"
    if len(r.chosen) > 1:
        out += "<h3>两两一起动吗</h3>" + _together(r)
    out += chart_table
    if r.beside:
        out += page._fold(
            "bk-base",
            f"不和池子比，改和现在的底仓（{BASE[0]} {BASE[1]}）比",
            '<div class="bkgrid">'
            + "".join(
                _newcomer(i, a, real, "底仓", r.method, r.span) for i, a, real in r.beside
            )
            + "</div>",
        )
    return (
        '<details class="bkall" data-k="bk-all"><summary>全部数字</summary>'
        f'<div class="bkbody">{only}{out}</div></details>'
    )


# ----------------------------------------------------------------------------- how the money is split
def _ways(r: Result) -> str:
    """The ways to split, each with the share of the money it gives what is ticked now. Those that give the same share stand
    as one: of two strategies that is always so for the first three (:func:`_same`)."""
    if len(r.chosen) < 2:  # nothing to split; the form still has to know the choice
        return (
            f'<section class="bksec"><input type="hidden" name="w" value="{r.method}" form="rh-bk">'
            f"<h2>钱怎么分</h2><p>只有一条，不用分。{_borrow(r)}</p></section>"
        )
    clocks = {i.name: i.clock for i in r.chosen}
    alike: Dict[Tuple[str, ...], List[str]] = {}
    for m in bk.WEIGHTINGS:
        try:
            times = bk.basket(r.frame[r.names], m, clocks).times
        except bk.BasketError:
            continue
        alike.setdefault(tuple(f"{x:.0%}" for x in times / times.sum()), []).append(m)
    choices = ""
    for shares, methods in alike.items():
        now = r.method in methods
        key = r.method if now else methods[0]
        others = "".join(f"“{bk.WEIGHTINGS[m].zh}”" for m in methods if m != key)
        bars = "".join(
            f'<span class="bkb1"><span>{esc(i.short or i.name)}</span><i><b style="width:{s}"></b></i><span>{s}</span></span>'
            for i, s in zip(r.chosen, shares)
        )
        choices += (
            f'<label class="bkway{" on" if now else ""}"><input type="radio" name="w" value="{key}" form="rh-bk"'
            f'{" checked" if now else ""}><b>{esc(bk.WEIGHTINGS[key].zh)}</b><span>{WAYS.get(key, esc(bk.WEIGHTINGS[key].how) + "。")}'
            + (f"{others}现在分出来也一样。" if others else "")
            + f'</span><span class="bkbars">{bars}</span></label>'
        )
    return (
        '<section class="bksec"><h2>钱怎么分</h2>'
        f'<div class="bkways" role="radiogroup" aria-label="钱怎么分">{choices}</div><p>{_borrow(r)}</p></section>'
    )


def _borrow(r: Result) -> str:
    """How large the positions are, and whether that takes a loan."""
    h = r.held
    total = round(float(h.times.sum()), 2)
    free = [i for i in r.chosen if not i.funded]
    tied = round(float(h.times.drop([i.name for i in free]).sum()), 2)
    said = f"要到一年 10% 的波动，加起来得拿 {total:.2f} 倍的仓位"
    need = "超过 1 倍的部分要借钱" if tied > 1 else "不用借钱"
    if not free:
        return f"{said}，{need}。"
    said += f"。{_call(*free)}不占本金，放大要的是保证金"
    return said + (f"；占本金的共 {tied:.2f} 倍，{need}。" if len(free) < len(r.chosen) else "。")


# ----------------------------------------------------------------------------- how the numbers come about
def _how(r: Result, looked: int, base: str) -> str:
    """Every explanation of the page, once, in one closed block at its end."""
    first = r.span
    lots = BY_CONTRACT * any(i.contracts for i in [*r.chosen, *r.pool])
    banded = [i for i in r.chosen if i.banded and i.name in r.real.index]
    none = [i for i in r.chosen if i.name not in r.real.index]
    month = _two(
        bk.sharpe_by_months(r.lines["pool" if "pool" in r.lines else "basket"])
    )
    here = _two(r.table.at["pool" if "pool" in r.lines else "basket", "sharpe"])
    beta = _two(r.table.at["basket", "beta"])
    study = page.a(page.Links(base).repo(STUDY[0]), f"“{STUDY[1]}”")
    parts = [
        (
            "先说清楚",
            f"全部是样本内的数，只用 {first[0]} 到 {first[1]} 这段共同的年份，用来挑和比，不能证明以后也这样。",
            "只用每条策略跑完时存下来的每日收益，没有重跑，也没有接长；2025-09-30 以后的数一律不用。"
            "卡片自己的页面用的是那本账自己的全部年份，所以同一个数两边会不一样，可能高也可能低。",
            "篮子、池子、标普和每条策略，都先放大或缩小到一年 10% 的波动，冒的险一样大，才能直接比。",
        ),
        (
            "每个数是什么",
            "每份风险赚多少：每冒一份险，比现金多赚几份，也叫夏普。",
            "股市大跌时：标普 500 跌得最多的那十分之一月份"
            + (f"（这里是 {r.bad_months} 个月）" if r.bad_months else "")
            + "里，平均每月赚赔多少。",
            f"贝塔：标普涨跌 1%，它平均跟着涨跌百分之几{'' if beta == '—' else f'，{beta} 就是 {beta}%'}。标普自己调到 10% 波动后仓位不满，所以不是 1。",
        ),
        (
            "值不值得放：及格线",
            "及格线 = 它和池子的相关 × 池子每份风险赚的。它自己高过这条线，放一点点进去，池子才会变好。"
            "和池子越不一起动，及格线越低，所以一条策略自己不强，也可能值得放。",
            "光达标不够，还要看高出的部分像不像运气：t 到 2 左右才不像。达标只说明放一点点有用，不说明放很多也有用。",
            "放一小份：两边先调到一样的波动，再放一成它、九成池子。按所选分法放：只是池子加上它这一条，不是勾上的整个篮子。",
            "出处：Benhamou 和 Guez（2018，arXiv:1807.09864）命题 3。t 是高出的部分 ÷ √(1 − 相关²) × √年数。",
        ),
        (
            f"纸面和{WHOLE}",
            f"纸面：目标比例乘每日收益，扣掉估计的成本。{WHOLE}：跑完以后把同一套目标交给一个小账户再走一遍，只买整股，第二天开盘成交，"
            f"付 IBKR 每单的手续费和滑点，研究里叫逐股回放。{lots}",
            "两个数里按差的那个回答，也是它写在最上面。曲线、最多跌多少、两两的相关，用的都是存下来的收益，没有换成回放。",
            f"{_call(*none)}没有能用的回放，只有纸面的数：小账户真去买卖会差多少，看不出来。" if none else "",
            f"{_call(*banded)}的纸面账只调到不交易区间的边上：目标已经是 0 的基金也各留一点，几十只加起来可以占到持仓的四分之一。回放会卖干净，"
            "所以两个数的差别不只来自手续费和整股。"
            if banded
            else "",
        ),
        (
            "一起动吗",
            "相关：+1 是同涨同跌，0 是各走各的，-1 是正好相反。表里红色一起动，蓝色反着动，颜色越深越强。95% 的范围用 Fisher z 的公式算，没有模拟，也没有重抽。",
            "大跌的月份先看一起亏了几个月：平时各走各的、大跌时一起亏，等于没有分散。只挑这些月份，相关本来就会变小；两条月月都亏，相关也可以是负的。",
            "去掉大盘：两边都先减去跟着标普动的那部分，再算相关。相关按月算，因为筛选的账从开盘记到开盘，评审和回放的账从收盘记到收盘，"
            "同一天只重叠一部分，按天算会偏向 0。",
        ),
        (
            "钱怎么分",
            *(
                f"{w.zh}：{w.how}。"
                + "相关用 Ledoit-Wolf 往 0 收过再求比例，免得太信这一段历史，所以只是接近这个目标。" * w.shrunk
                for w in bk.WEIGHTINGS.values()
            ),
            TRIED + "比例看着整段年份定，当年并不知道；定了就不变，每天调回去，几条策略之间调仓的成本没有算。",
            "放大：和存下来的那本账比，要拿几倍的仓位；那本账自己里面用的杠杆没算进来。借钱只按国库券利率算，实际会更贵。"
            + "旧底仓（M-010）平均约一半本来就是国库券和现金，真正要借的没有那么多。"
            * any(i.key == "M-010" for i in r.chosen),
        ),
        (
            "减掉现金",
            "占本金的账都减掉全部的国库券利率。筛选存下的横截面多空和期货的账不占本金，也没算利息，不用减。筛选当年一年只扣了七成（每个交易日按 360 天算），"
            "剩下的三成这里补扣，所以只做多的账比筛选报告里的低一点；补不上的，会在图下面点名。评审的账带着现金的利息，扣的本来就是十成。",
            "每条自己的交易成本已经扣掉。每本账从第一次有持仓的那天算起，前面空着的日子不算。",
        ),
        (
            "别处的数为什么不同",
            f"{study}那页的夏普按每月的收益算，这里按每天的：同一个{'池子' if 'pool' in r.lines else '篮子'}、同样的年份，按月是 {month}，这里是 {here}。"
            "涨跌隔几天就互相抵消的，按月看高一些；一连几天同方向的，正好相反。那页的“底仓”是旧底仓（M-010），“一成风险”就是这里的“放一小份”。",
            "改图上的起点，图和它的表从那天重算，波动也重新调到 10%；页面上别的数不变。"
            + "这里的几本账收在不同的时刻，改了起点以后是近似，每份风险赚的可能差 0.05。"
            * any(x != 1 for x in r.times.values()),
            _by_day(r),
            "每个数各自四舍五入，所以两个数相减，末位可能差 1。",
        ),
        ("看过几个篮子", _count_said(r, looked)),
    ]
    body = "".join(
        f"<section><h3>{head}</h3>"
        + "".join(f"<p>{x}</p>" for x in said if x)
        + "</section>"
        for head, *said in parts
    )
    return page._fold("bk-how", "这些数怎么来的", f'<div class="bkhow">{body}</div>')


def _by_day(r: Result) -> str:
    """What the basket's Sharpe ratio would be with its volatility taken day by day, where its books end their day at
    different hours."""
    if abs(r.held.vol_times - 1) <= 0.001:
        return ""
    extra = r.table.at["basket", "sharpe"] * (r.held.vol_times - 1)
    said = "几乎一样"
    if round(abs(extra), 2):
        said = f"会算{'高' if extra > 0 else '低'} {abs(extra):.2f}"
    return f"这个篮子里有的账按开盘记、有的按收盘记，所以合起来的波动用每月的相关算。要是按天算，每份风险赚的{said}。"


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
            return "勾的都在池子里，不算新的篮子，看了不计数。"
        return "只有一条策略，也没有池子可以比，看了不计数。"
    one = "只勾一条，也等于看了它和池子放在一起的结果，算看过一个篮子。" if len(r.chosen) == 1 else ""
    return (
        f"{one}到现在看过 {looked} 个不同的篮子（同样几条换一种分配，也算另一个；只有两条时，前三种办法结果一样，只算一个）。"
        "看得越多，最好的那个越可能只是运气；哪个篮子要写成卡片，这个数要算进它的试验次数。"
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


def _kept_html(
    kept: Dict[Basket, dict],
    lost: int,
    base: str,
    there: Dict[str, Item],
    button: str,
    looks: int,
) -> str:
    """The baskets to come back to, each with the numbers of the day it was kept."""
    rows = []
    for x in reversed(list(kept.values())):
        mine, pool = x.get("basket") or {}, x.get("pool") or {}
        items = [there.get(k) for k in x["s"]]
        held_back = x.get("private") or any(i and i.private for i in items)
        old = x.get("names") or x["s"]
        names = [i.short or i.name for i in items if i] if all(items) else old
        years = "–".join(str(x.get(k, ""))[:4] for k in ("first", "last"))
        way = bk.WEIGHTINGS[x["w"]].zh if x["w"] in bk.WEIGHTINGS else x["w"]
        sharpe, whole = mine.get("sharpe"), x.get("sold")
        shown = _two(sharpe)
        if not _no(whole) and not _no(sharpe) and round(whole, 2) < round(sharpe, 2):
            shown = f"{_two(whole)}<small>纸面 {_two(sharpe)}</small>"
        rows.append(
            [
                f'<a href="{esc(base + _address(x["s"], x["w"], bool(x.get("all"))))}">{"、".join(esc(n) for n in names)}</a>'
                f'<small>{esc(str(x.get("at", ""))[:10])} 存，{esc(way)}，{esc(years)}</small>'
                + (f"<small>{PRIVATE}</small>" if held_back else ""),
                shown,
                _two(pool.get("sharpe")),
                _pct(mine.get("max_dd")),
                _button("drop", "拿掉", x["s"], x["w"]),
            ]
        )
    head = ["", "每份风险赚多少", "当时的池子", "最多跌多少", ""]
    body = page._table(head, rows, 1, fit=True) if rows else ""
    if lost:
        body += f'<p class="warn">存篮子的文件里有 {lost} 行读不出来，没有算进来。</p>'
    said = "存下来只是方便以后再看，不会改策略池。" if rows else "还没有存过。存下来只是方便以后再看，不会改策略池。"
    if looks:
        said += f"到现在看过 {looks} 个不同的篮子：看得越多，最好的那个越可能只是运气。"
    return (
        f'<section class="bksec bkkept"><div class="bkhd"><h2>存下的篮子</h2>{button}</div>'
        f"{body}<p>{said}</p></section>"
    )


def _marked(shown: str, look: FrozenSet[str], method: str) -> str:
    """The results, with the basket the browser reports as looked at."""
    said = json.dumps({"s": sorted(look), "w": method}) if look else ""
    return (
        '<div class="bkres"'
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
                f"{'、'.join(unpaid)}：筛选时只扣了七成的国库券利率，剩下的三成补不上（中间文件不全），它的夏普会偏高一点"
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
        out = self._results(cards, there, chosen, method, everything, gone, links)
        if "part" in asked:
            return page.scope(out)
        return self._whole(v, links, cards, chosen, method, everything, out)

    def _results(self, cards, there, chosen, method, everything, gone, links) -> str:
        lines, lost = self.lines()
        seen, kept = _told(lines)
        out = _gone_html(gone, cards, everything) if gone else ""
        keys, button, looked = [i.key for i in chosen], "", len(seen)
        split = f'<input type="hidden" name="w" value="{method}" form="rh-bk">'
        how = script = ""
        if not chosen:
            out += '<p class="bksay">勾一条策略，马上看它值不值得放进池子。</p>'
        else:
            try:
                r = self._work(cards, chosen, method)
                look = _counted(r.chosen, r.pool)
                looked = len(seen | {_same(look, method)}) if look else 0
                picture, table, script = _chart(r)
                shown = (
                    f'<p class="bksay">{_headline(r)}</p>{_score(r)}'
                    f'<div class="bcw bkpic">{picture}</div>{_mind(r)}'
                )
                out += _marked(shown + _numbers(r, table, links), look, method)
                split, how = _ways(r), _how(r, looked, links.base)
                looked = looked or len(seen)
                button = (
                    _button("drop", "已存下，拿掉", keys, method)
                    if (frozenset(keys), method) in kept
                    else _button("keep", "存下这个篮子", keys, method)
                )
            except bk.BasketError as exc:
                out += f'<p class="bksay">算不了：{esc(exc)}。</p>'
        every = {i.key: i for c in cards for i in c.items}
        listed = _kept_html(kept, lost, links.base, every, button, looked)
        return f'{out}<div class="bksecs">{split}{listed}</div>{how}{script}'

    def _whole(self, v, links, cards, chosen, method, everything, results) -> str:
        from knowledge.shared.book_chart import plotly_script

        why = v.covers_problem or ("" if v.ledger else "账本读不到，或者里面是空的")
        body = (
            f'<style>{CSS}</style><div class="bkcols">'
            + _shelf_html(cards, chosen, method, everything, links, why)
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
def _box(i: Item, ticked, says: str) -> str:
    return (
        f'<label class="bki"><input type="checkbox" name="s" value="{esc(i.key)}" data-name="{esc(i.short or i.name)}"'
        f'{" checked" if i.key in ticked else ""}><span>{says}</span></label>'
    )


def _line_html(c: Card, ticked, links: page.Links) -> str:
    """One strategy: a tick, its plain name, one label. The rest opens on the right end of the line."""
    main, *more = c.items or [None]
    name = main.short if main and main.short else c.short
    line = (
        _box(main, ticked, esc(name))
        if main
        else f'<span class="bki"><span>{esc(name)}</span></span>'
    )
    own = (
        page.a(links.topic(c.card), c.card)
        if c.card
        else esc(BASE[0] if c.tier == "base" else "")
    )
    said = [f"<p>{esc(c.title)}</p>"] if c.title else []
    if main:
        said.append(f"<p>{esc(main.what)}，{_years(main)}。</p>")
    if c.stage:
        said.append(f"<p>{esc(c.stage)}。</p>")
    if c.problem:
        said.append(f'<p class="warn">{esc(c.problem)}</p>')
    if any(i.private for i in c.items):
        said.append(f"<p>{PRIVATE}</p>")
    said += [
        _box(i, ticked, f"{esc(i.what)}，{_years(i)}" + ("" if i.held else "，只能比较"))
        for i in more
    ]
    if own:
        said.append(f"<p>{own}</p>")
    return (
        f'<li class="bkl">{line}{page._pill(*c.pill)}<details data-k="bk-l-{esc(c.card or c.short)}">'
        f'<summary aria-label="{esc(name)}：细节"></summary><div class="bkmore">{"".join(said)}</div></details></li>'
    )


def _years(i: Item) -> str:
    return f"{i.daily.index[0]:%Y} 到 {i.daily.index[-1]:%Y} 年"


def _chips(chosen: Sequence[Item], method: str, everything: bool) -> str:
    """What is ticked, each one a way to take it out. Links, so they work without the script, which draws the same."""
    keys = [i.key for i in chosen]
    return "".join(
        f'<a class="bkchip" data-key="{esc(i.key)}" href="{esc(_address([k for k in keys if k != i.key], method, everything))}"'
        f' aria-label="拿掉{esc(i.short or i.name)}">{esc(i.short or i.name)}</a>'
        for i in chosen
    )


def _shelf_html(
    cards: Sequence[Card],
    chosen: Sequence[Item],
    method: str,
    everything: bool,
    links: page.Links,
    why: str,
) -> str:
    """The picking column. Groups are told apart by the space between them: the label on each line names the group."""
    ticked = {i.key for i in chosen}

    def tier(key: str) -> str:
        mine = [c for c in cards if c.tier == key]
        lines = "".join(_line_html(c, ticked, links) for c in mine)
        return (
            f'<ul class="bkt bkt-{key}" aria-label="{TIERS[key]}">{lines}</ul>'
            if mine
            else ""
        )

    rest = sum(c.tier == "rest" for c in cards)
    return (
        '<form class="bkpick" id="rh-bk" action="/basket" method="get" autocomplete="off"><input type="hidden" name="go" value="1">'
        "<h1>策略篮子</h1><p>勾几条策略，看放在一起值不值。</p>"
        f'<div class="bkchips" id="rh-bkchips" aria-label="现在勾上的">{_chips(chosen, method, everything)}</div>'
        '<p class="bklive" id="rh-bklive" role="status"></p>'
        + (f'<p class="warn">这里不全：{esc(why)}。</p>' if why else "")
        + '<input type="checkbox" class="sbx" id="rh-bkopen"><label class="bkb bkopen" for="rh-bkopen">挑策略</label>'
        '<div class="bklist">'
        f'<input type="checkbox" class="sbx" id="rh-bkall" name="all" value="1"{" checked" if everything else ""}>'
        + "".join(tier(k) for k in ("pool", "pass", "base"))
        + (
            f'<div class="gtools"><label class="swt" for="rh-bkall">没通过、还没定论的也摆出来（{rest}）</label></div>'
            + tier("rest")
            if rest
            else ""
        )
        + '</div><noscript><button class="bkb">算一下</button></noscript></form>'
    )


CSS = """
.rh .rh-panes, .rh .rh-top .rh-in { max-width: none; padding-left: 32px; padding-right: 32px; }
.rh .rh-panes { padding-top: 28px; padding-bottom: 64px; }
.rh .rh-bkcols { display: grid; grid-template-columns: 284px minmax(0, 1fr); gap: 56px; align-items: start; }
.rh .rh-bkcols p { margin: 0; }
.rh .rh-bkcols small { display: block; font-size: 12px; font-weight: 400; color: var(--tx2); line-height: 1.45; }
.rh .rh-bkcols :focus-visible { outline: 2px solid var(--blue); outline-offset: 2px; border-radius: 4px; }

.rh .rh-bkpick { position: sticky; top: 104px; max-height: calc(100vh - 120px); overflow-y: auto; padding: 2px 10px 2px 2px;
  scrollbar-width: thin; scrollbar-color: var(--line) transparent; }
.rh .rh-bkpick h1 { font-size: 20px; line-height: 1.3; }
.rh .rh-bkpick h1 + p { color: var(--tx2); font-size: 13px; margin-top: 2px; }
.rh .rh-bkchips { display: flex; flex-wrap: wrap; gap: 8px; margin: 18px 0 0; }
.rh a.rh-bkchip { display: inline-flex; align-items: center; gap: 8px; padding: 5px 10px 5px 12px; border-radius: 4px;
  background: var(--say); color: var(--tx); font-size: 13px; line-height: 1.4; }
.rh a.rh-bkchip::after { content: "×"; font-size: 16px; line-height: 1; color: var(--tx2); }
.rh a.rh-bkchip:hover { text-decoration: none; background: var(--sayline); }
.rh .rh-bklive { min-height: 20px; margin-top: 6px !important; font-size: 13px; color: var(--tx2); }
.rh .rh-bkb.rh-bkopen { display: none; }
.rh .rh-bkt { list-style: none; margin: 0 0 22px; padding: 0; }
.rh .rh-bkl { position: relative; display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: start; gap: 0 8px;
  padding-right: 26px; }
.rh .rh-bki { display: flex; gap: 10px; align-items: flex-start; padding: 6px 0; font-size: 14px; line-height: 1.45; cursor: pointer; }
.rh .rh-bki input { width: 16px; height: 16px; margin: 2px 0 0; accent-color: var(--blue); flex: none; }
.rh .rh-bkl > .rh-pill { margin-top: 7px; }
.rh .rh-bkl > details { grid-column: 1 / -1; margin: 0; border: 0; background: none; }
.rh .rh-bkl > details > summary { position: absolute; right: 0; top: 3px; width: 24px; height: 28px; padding: 0; text-align: center;
  line-height: 28px; cursor: pointer; }
.rh .rh-bkl > details > summary::before { margin: 0; }
.rh .rh-bkmore { padding: 0 0 12px 26px; font-size: 13px; line-height: 1.55; color: var(--tx2); }
.rh .rh-bkmore p + p { margin-top: 4px; }
.rh .rh-bkmore .rh-bki { font-size: 13px; color: var(--tx); }
.rh .rh-bkpick .rh-gtools { margin: 0 0 12px; }
.rh .rh-bkpick .rh-gtools .rh-swt { font-size: 13px; }
.rh .rh-bkpick .rh-sbx:not(:checked) ~ .rh-bkt-rest { display: none; }
.rh .rh-bkpick .rh-sbx:focus-visible ~ .rh-gtools .rh-swt { outline: 2px solid var(--blue); outline-offset: 2px; }

.rh .rh-bkout { min-width: 0; scroll-margin-top: 104px; }
.rh .rh-bkout[aria-busy=true] { opacity: .45; }
.rh .rh-bksay { font-size: 30px; font-weight: 600; line-height: 1.35; letter-spacing: -.01em; max-width: 34em; text-wrap: balance; }
.rh .rh-bkscore { width: auto; margin: 26px 0 0; font-size: 14px; }
.rh .rh-bkscore th, .rh .rh-bkscore td { border: 0; padding: 0 64px 0 0; background: none; text-align: left; vertical-align: baseline; }
.rh .rh-bkscore tr:hover td { background: none; }
.rh .rh-bkscore thead th { font-size: 13px; color: var(--tx2); font-weight: 400; padding-bottom: 6px; white-space: nowrap; }
.rh .rh-bkscore tbody th { font-size: 14px; font-weight: 500; color: var(--tx); white-space: nowrap; }
.rh .rh-bkscore tbody th i { display: inline-block; width: 18px; height: 3px; margin-right: 10px; vertical-align: 4px; }
.rh .rh-bkscore tbody td { font-family: var(--num); font-size: 26px; line-height: 1.35; color: var(--tx2); white-space: nowrap; }
.rh .rh-bkscore .rh-bk-basket td { font-size: 44px; line-height: 1.15; color: var(--tx); }
.rh .rh-bkscore td small { display: inline-block; margin-left: 10px; font-family: var(--sans); font-size: 13px; }
.rh .rh-bkscore caption { caption-side: bottom; text-align: left; padding-top: 8px; font-size: 13px; color: var(--tx); }
.rh .rh-bkpic.rh-bcw { margin: 26px 0 0; padding: 0; }
.rh.rh-dark .rh-bkpic.rh-bcw { padding: 12px 14px; }
.rh .rh-bkmind { margin: 10px 0 0; padding: 0; list-style: none; font-size: 14px; max-width: 60em; }
.rh .rh-bkmind li + li { margin-top: 4px; }
.rh .rh-bkb { display: inline-block; background: var(--card); color: var(--blue); border: 1px solid var(--sayline); border-radius: 4px;
  padding: 7px 14px; font: 600 13px/1.5 var(--sans); cursor: pointer; white-space: nowrap; }
.rh .rh-bkb:hover { background: var(--say); }
.rh td .rh-bkb { padding: 2px 10px; font-weight: 500; font-size: 12px; }

.rh details.rh-bkall { margin: 20px 0 0; border: 0; background: none; }
.rh details.rh-bkall > summary { display: inline-block; border: 1px solid var(--sayline); border-radius: 4px; padding: 7px 16px 7px 12px;
  font-size: 13px; font-weight: 600; color: var(--blue); }
.rh details.rh-bkall > summary:hover { background: var(--say); }
.rh .rh-bkbody { padding: 4px 0 8px; }
.rh .rh-bkbody h3 { font-size: 15px; margin: 28px 0 8px; }
.rh .rh-bkbody h4 { font-size: 14px; margin: 18px 0 6px; }
.rh .rh-bkbody table { width: auto; min-width: min(100%, 560px); }
.rh .rh-bkbody th { white-space: normal; word-break: keep-all; vertical-align: bottom; }
.rh .rh-bkwrap { display: inline-block; max-width: 14em; white-space: normal; text-align: left; color: var(--tx2); font-size: 12px; }
.rh .rh-bkgrid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 520px), 1fr)); gap: 12px 56px; }
.rh .rh-bknew { min-width: 0; }
.rh .rh-bknew > .rh-scroll { margin-top: 12px; }
.rh .rh-bkm th { min-width: 86px; }
.rh .rh-bkm td { border: 1px solid var(--card); }
.rh .rh-bkm tr:hover td { background: none; }

.rh .rh-bksecs { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 600px), 1fr)); gap: 52px 72px; margin: 56px 0 44px; }
.rh .rh-bksec { min-width: 0; }
.rh .rh-bksec h2 { font-size: 18px; }
.rh .rh-bksec > p { margin-top: 14px; font-size: 13px; color: var(--tx2); max-width: 60em; }
.rh .rh-bkhd { display: flex; align-items: center; justify-content: space-between; gap: 16px; }
.rh .rh-bkhd + .rh-scroll { margin-top: 10px; }
.rh .rh-bkways { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr)); gap: 24px 32px; margin-top: 14px; }
.rh .rh-bkway { display: grid; grid-template-columns: 16px minmax(0, 1fr); gap: 4px 10px; align-content: start; border-top: 2px solid var(--line);
  padding-top: 12px; cursor: pointer; }
.rh .rh-bkway.rh-on { border-top-color: var(--blue); }
.rh .rh-bkway input { width: 16px; height: 16px; margin: 3px 0 0; accent-color: var(--blue); }
.rh .rh-bkway b { font-size: 14px; font-weight: 600; }
.rh .rh-bkway > span { grid-column: 2; font-size: 13px; color: var(--tx2); }
.rh .rh-bkbars { display: grid; grid-template-columns: fit-content(9em) minmax(40px, 1fr) auto; gap: 5px 10px; align-items: center; margin-top: 8px; }
.rh .rh-bkb1 { display: contents; }
.rh .rh-bkb1 > span { font-size: 12px; color: var(--tx); }
.rh .rh-bkb1 > i { height: 8px; background: var(--bg2); border-radius: 2px; overflow: hidden; }
.rh .rh-bkb1 > i > b { display: block; height: 100%; background: var(--tx3); }
.rh .rh-bkway.rh-on .rh-bkb1 > i > b { background: var(--blue); }

.rh .rh-bkhow { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr)); gap: 20px 56px; padding: 8px 6px 12px; }
.rh .rh-bkhow h3 { font-size: 14px; margin-bottom: 4px; }
.rh .rh-bkhow p { font-size: 13px; color: var(--tx2); }
.rh .rh-bkhow p + p { margin-top: 6px; }

@media (max-width: 1100px) {
  .rh .rh-bkcols { grid-template-columns: minmax(0, 1fr); gap: 20px; }
  .rh .rh-bkpick { position: static; max-height: none; padding: 0; }
  .rh .rh-bkb.rh-bkopen { display: inline-block; }
  .rh .rh-bklist { padding-top: 14px; max-width: 420px; }
  .rh .rh-bkpick > .rh-sbx:not(:checked) ~ .rh-bklist { display: none; }
  .rh .rh-bkpick > .rh-sbx:focus-visible + .rh-bkopen { outline: 2px solid var(--blue); outline-offset: 2px; }
}
@media (max-width: 760px) {
  .rh .rh-panes, .rh .rh-top .rh-in { padding-left: 12px; padding-right: 12px; }
  .rh .rh-panes { padding-top: 16px; }
  .rh .rh-bksay { font-size: 22px; }
  .rh .rh-bkscore, .rh .rh-bkscore tbody, .rh .rh-bkscore thead { width: 100%; }
  .rh .rh-bkscore { table-layout: fixed; }
  .rh .rh-bkscore thead td { width: 0; padding: 0; }
  .rh .rh-bkscore tr { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); column-gap: 10px; }
  .rh .rh-bkscore thead td { display: none; }
  .rh .rh-bkscore thead th { white-space: normal; font-size: 12px; padding: 0; }
  .rh .rh-bkscore tbody th { grid-column: 1 / -1; padding: 12px 0 2px; }
  .rh .rh-bkscore td, .rh .rh-bkscore th { padding: 0; }
  .rh .rh-bkscore tbody td { font-size: 22px; padding: 0; }
  .rh .rh-bkscore .rh-bk-basket td { font-size: 30px; }
  .rh .rh-bkscore td small { display: block; margin-left: 0; font-size: 12px; }
  .rh .rh-bki { padding: 9px 0; }
  .rh .rh-bkl > .rh-pill { margin-top: 10px; }
  .rh .rh-bkl > details > summary { top: 0; width: 40px; height: 40px; line-height: 40px; right: -8px; }
  .rh .rh-bkl { padding-right: 34px; }
  .rh .rh-bksecs { margin: 40px 0 32px; gap: 40px; }
}
"""


SCRIPT = """
(function(){
  var form = document.getElementById("rh-bk"), out = document.getElementById("rh-bkout");
  var chips = document.getElementById("rh-bkchips"), live = document.getElementById("rh-bklive");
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
      live.textContent = "看过几个篮子，这一次没记进去：" + err.message + "。";
    });
  }
  // what is ticked, as the server draws it on opening
  function chipsNow(){
    chips.textContent = "";
    form.querySelectorAll("input[name=s]:checked").forEach(function(i){
      var a = document.createElement("a"), name = i.getAttribute("data-name");
      a.className = "rh-bkchip"; a.href = "#"; a.textContent = name;
      a.setAttribute("data-key", i.value); a.setAttribute("aria-label", "拿掉" + name);
      chips.appendChild(a);
    });
  }
  function load(){
    var q = query(), mine = ++turn, at = window.scrollY, on = document.activeElement;
    var way = out.contains(on) && on.name === "w" ? on.value : "";
    var open = Array.prototype.map.call(out.querySelectorAll("details[data-k][open]"), function(d){ return d.getAttribute("data-k"); });
    chipsNow();
    out.setAttribute("aria-busy", "true"); live.textContent = "正在算…";
    fetch("/basket?part=1&" + q).then(function(r){ if (!r.ok) throw new Error(r.status); return r.text(); })
      .then(function(text){
        if (mine !== turn) return;
        out.querySelectorAll(".js-plotly-plot").forEach(function(d){ window.Plotly && Plotly.purge(d); });
        out.innerHTML = text;
        out.querySelectorAll("details[data-k]").forEach(function(d){ if (open.indexOf(d.getAttribute("data-k")) >= 0) d.open = true; });
        out.querySelectorAll("script").forEach(function(s){
          var n = document.createElement("script"); n.textContent = s.textContent; s.replaceWith(n);
        });
        out.removeAttribute("aria-busy"); live.textContent = "";
        history.replaceState(null, "", "/basket?" + q);
        var again = way && out.querySelector('input[name=w][value="' + way + '"]');
        if (again) again.focus({preventScroll: true});
        window.scrollTo(0, at);
        look();
      }).catch(function(){ if (mine === turn) location.href = "/basket?" + q; });
  }
  form.addEventListener("change", function(e){
    if (e.target.id === "rh-bkopen") return;
    if (e.target.name === "all" && !e.target.checked)
      form.querySelectorAll(".rh-bkt-rest input").forEach(function(i){ i.checked = false; });
    load();
  });
  out.addEventListener("change", function(e){ if (e.target.name === "w") load(); });
  chips.addEventListener("click", function(e){
    var a = e.target.closest("a[data-key]");
    if (!a) return;
    e.preventDefault();
    form.querySelectorAll("input[name=s]").forEach(function(i){ if (i.value === a.getAttribute("data-key")) i.checked = false; });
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
