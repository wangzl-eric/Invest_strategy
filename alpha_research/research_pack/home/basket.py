"""策略篮子: tick saved strategies like a cart, see them held together (G278, 2026-12-23).

``/basket`` on the research home page. On the shelf stands one recorded run a card, the one on the card's cover, when it
saved its daily returns:

=====  ===============================================================================================================
pool   the entries of ``strategy_pool`` that are not retired, each with the book of its run
pass   the cards the home page calls 通过 (``pipeline.Row.outcome``, DX186); this module has no rule of its own
base   the book the team works from (:data:`BASE`)
rest   every other card with such a run, each marked, behind a switch that starts off; never a train-sandbox curve
=====  ===============================================================================================================

Under the pool and the passed ones stands the group 没通过，但能帮池子分散 (G293): the books of the rest tier that pass the
three ticks of :func:`alpha_research.portfolio.basket.three_ticks` against the present pool, the largest gain in the deepest
fall first. It is worked out from the saved runs, never from a list kept by hand, and it is a description: no card's result
moves. A run with a known fault (:data:`FAULTS`) is offered nowhere until a corrected run is saved.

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

import hashlib
import json
import math
import os
import re
import threading
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from functools import lru_cache
from itertools import combinations
from pathlib import Path
from typing import (
    Any,
    Callable,
    Dict,
    FrozenSet,
    Iterable,
    List,
    Optional,
    Sequence,
    Set,
    Tuple,
    Union,
)
from urllib.parse import parse_qs, urlencode

import numpy as np
import pandas as pd
import yaml
from plotly.offline import get_plotlyjs, get_plotlyjs_version

from alpha_research.factory.config import FactoryConfig, FactoryConfigError
from alpha_research.portfolio import at_close
from alpha_research.portfolio import bad_times as bt
from alpha_research.portfolio import basket as bk
from alpha_research.portfolio import basket_periods as bp
from alpha_research.portfolio import held as hd
from alpha_research.quant_data import pit
from alpha_research.research_pack.home import (
    curves,
    page,
    pipeline,
    state,
    threads,
    words,
)
from alpha_research.research_pack.home.gitsrc import SGT
from knowledge.shared import page_look

#: the book the team works from: five asset groups, no gate (DX162). Of the four switches of its study (G120) the old base book
#: in the pool had two, and those are what it goes without. It aims at equal risk and does not reach it, because no fund may be
#: more than 25% of it. Id, name, its saved daily returns, and what it is: two lines on the shelf, a third hides part of the switch
BASE = (
    "M-020",
    "风险平价核心",
    "knowledge/studies/2026-12-12_base_book_components/results/daily.csv.gz#none-cash",
    "旧底仓去掉趋势门控和回撤档位。五类资产的风险目标相等，实际股票 30%，国债 9%",
)
#: what it earns from, on its line of the shelf; the cards' lines say theirs
BASE_SAYS = "五类资产按风险配着长期持有"
#: 旧底仓, the book the pool holds: what 拆开看这个篮子 sets the basket beside
OLD = "M-010"
SPY = "data_lake/clean/yfinance/bars/etf_us/1d/symbol=SPY/part-000.parquet"
#: saved runs with a known fault, and where the pool's own limit on correlation is read (never typed here)
FAULTS = "alpha_research/research_pack/home/basket_faults.yaml"
#: lines of the shelf that a record says and no computation gives, one a tier (:func:`known_notes`)
NOTES = "alpha_research/research_pack/home/basket_notes.yaml"
CONFIG = "alpha_research/research/factory/factory_config.yaml"
MOST = 12  # strategies in one basket
TIERS = {
    "pool": "池子里的",
    "pass": "通过了，还没进池子的",
    "base": "现在的底仓",
    "rest": "没通过或还没检验的",
}
#: one label a line: how a strategy stands (the words of the plain-words plan, 2026-12-24)
LABEL = {
    "pool": words.STATE["pool"],
    "pick": words.STATE["pick"],
    "base": "底仓",
    "open": words.RESULT["open"],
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
SHORT = {"basket": "这个篮子", "pool": "现有池子", "market": "标普 500"}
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
    state: str = ""  # its card's label: 没通过, 还没检验, 可以入池
    long_too: bool = False  # the same run saved a long-only book as well
    unpaid: bool = False  # part of the bill rate is still in it: _cash_left could not tell how much
    funded: bool = True  # it ties up money, so more than 1 time of it is borrowed; a self-financing book does not
    #: the same book bought and sold in whole shares (_replayed): its daily return above cash
    replay: Optional[pd.Series] = None
    capital: float = 0.0  # the dollars that replay starts from
    contracts: bool = False  # it trades whole contracts of futures, not whole shares
    banded: bool = False  # on paper it was traded only to the edge of a no-trade band (screen rule set 3)
    no_replay: str = "没有回放"  # why there is none
    renewed: bool = (
        False  # its curve was computed again after a known fault (:data:`FAULTS`)
    )
    saved: Optional[
        Path
    ] = None  # the file its run saved its days in, what ``held`` rebuilds it from
    kind: str = ""  # of that run: review, screen, condition or late
    #: a book of futures: it books close to close and has no classes of fund
    futures: bool = False
    #: of the gated book of a condition test: the same method without its gate, as the same run saved it; never ticked
    plain: Optional["Item"] = None
    #: the days a study booked again for it (:func:`corrected_days`); its holdings are the ones that give them
    again: Optional[pd.DataFrame] = None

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
    #: how far a member of the pool is, and what is left to say of a formal review: 候选，总评审不达标，还不能上模拟盘
    stage: str = ""
    items: List[Item] = field(default_factory=list)
    problem: str = ""  # why nothing can be ticked
    fault: str = (
        ""  # the known fault of its run (FAULTS), while no corrected run is saved
    )
    note: str = ""  # what its line says where a study corrected its curve
    told: str = ""  # and what its details say


def known_faults(said: bytes) -> Optional[Dict[str, Dict[str, Any]]]:
    """run -> its entry of :data:`FAULTS`: why it is out, from when a re-run of it is mended, and the curves a study computed
    again with the fault mended (``corrected``: book -> file, with ``note`` for its line and ``told`` for its details).
    ``said`` is the file as the pages' commit holds it; where it is missing or cannot be read, the file beside this module is read instead. None
    where neither can be read: the page then says so and names no group, since it cannot know which runs are out.
    """
    for text in (said, Path(__file__).with_name("basket_faults.yaml").read_bytes()):
        if not text.strip():
            continue
        try:
            rows = yaml.safe_load(text) or []
            return {
                str(x["run"]): {
                    "zh": str(x["zh"]),
                    "fixed": str(x.get("fixed") or ""),
                    "corrected": {
                        str(k): str(v) for k, v in (x.get("corrected") or {}).items()
                    },
                    "note": str(x.get("note") or ""),
                    "told": str(x.get("told") or ""),
                }
                for x in rows
            }
        except (yaml.YAMLError, KeyError, TypeError, AttributeError):
            continue
    return None


def known_notes(said: bytes) -> Dict[str, Dict[str, str]]:
    """tier -> the line :data:`NOTES` puts under it: ``zh`` and the ``card`` it points to. ``said`` is the file as the pages'
    commit holds it; where it is missing or cannot be read, the file beside this module is read instead. Empty where neither
    can be read: the shelf then stands without the line.
    """
    try:
        beside = Path(__file__).with_name("basket_notes.yaml").read_bytes()
    except OSError:
        beside = b""
    for text in (said, beside):
        if not text.strip():
            continue
        try:
            rows = yaml.safe_load(text) or {}
            return {
                str(tier): {"zh": str(x["zh"]), "card": str(x.get("card") or "")}
                for tier, x in rows.items()
            }
        except (yaml.YAMLError, KeyError, TypeError, AttributeError):
            continue
    return {}


def _mended(
    reader: curves.Reader, c: curves.Cover, fixed: str
) -> Optional[curves.Cover]:
    """The same run as the mended code saved it: ``research_pack rerun`` writes ``stages_v<n>`` beside the record when a
    number moved. The newest one written at or after ``fixed``; None where there is none, and for a run without stages.
    """
    if not fixed or c.kind not in ("screen", "condition") or not c.path:
        return None
    try:
        since = datetime.fromisoformat(fixed)
    except ValueError:
        return None
    since = since if since.tzinfo else since.replace(tzinfo=timezone.utc)
    found = []
    for manifest in (reader.data / c.path).parents[2].glob("stages_v*/manifest.json"):
        n = manifest.parent.name[len("stages_v") :]
        try:
            written = datetime.fromisoformat(reader._json(manifest)["written_at"])
            if n.isdigit() and written >= since:
                found.append(int(n))
        except (OSError, KeyError, TypeError, ValueError):
            continue
    if not found:
        return None
    again = replace(c, path=c.path.replace("/stages/", f"/stages_v{max(found)}/", 1))
    if c.kind == "condition":  # this kind is read from the cover, not from its files
        try:
            book = reader._parquet(reader.data / again.path)["value"].dropna()
            again.cash = reader._bill_rate(
                (reader.data / c.path).parents[2], book.index
            )
        except (OSError, KeyError, ValueError):
            return None
        net = book - again.cash.reindex(book.index).fillna(0.0)
        again.daily = book.loc[curves.held(net.where(book.abs() > 1e-9, 0.0)) :]
    return again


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

    A screen up to rule set 3 takes DTB3 / 360 a session off a book that is not self-financing: over a year's 252
    sessions, 70% of the rate (from rule set 4 on, DTB3 / 252: all of it). A review, a condition test and SPY here give up all of it (DTB3 / 252), and ``reporting/raw_sharpe.py`` reads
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
    # screen rule set 4 took the whole rate itself, and says so in its record
    if told.get("cash_accrual") == "sessions_252":
        return pd.Series(0.0, index=saved.index)
    # read once and not kept: these are the big files of a run
    taken = pd.read_parquet(stages / "04_eval/risk_free_daily.parquet").iloc[:, 0]
    if not _funded(told, book) or not taken.any():  # above cash as it comes
        return pd.Series(0.0, index=saved.index)
    from alpha_research.signals import evaluate as ev

    label = pd.read_parquet(stages / "04_eval/open_to_open.parquet")
    scores = pd.read_parquet(stages / "03_scores/scores.parquet")
    scores = scores.reindex(index=label.index, columns=label.columns)
    name, held = "signal", None
    whole = told.get("zero_target") == "full_exit"  # screen rule set 4
    if book == "signal":
        held = ev.positions(scores, told["scope"], told["kind"], exact_zero=whole)
    else:
        name, held = ev.long_only_book(
            scores, told["scope"], len(label.columns), exact_zero=whole
        )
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
            full_exit=whole,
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


def corrected_days(
    blob: Callable[[str], bytes], files: Dict[str, str]
) -> Dict[str, pd.DataFrame]:
    """book -> the days (net, exposure) a study computed again for a run with a known fault (:data:`FAULTS`). Empty when
    any of them cannot be read: a card is shown corrected whole or not at all."""
    out: Dict[str, pd.DataFrame] = {}
    for book, path in files.items():
        try:
            out[book] = pd.DataFrame(
                {c: curves.series(blob, f"{path}#{c}") for c in ("net", "exposure")}
            ).dropna()
        except (OSError, ValueError, KeyError):
            return {}
    return out


def _above(
    reader: curves.Reader,
    run: Path,
    told: Dict[str, Any],
    book: str,
    days: pd.DataFrame,
) -> pd.Series:
    """A study's corrected days of a book, above cash as the page's other books: what the screen left of the bill rate comes
    off the money the book held that day, as :func:`_cash_left` takes it off a saved one.
    """
    taken = reader._parquet(run.parent / "04_eval/risk_free_daily.parquet").iloc[:, 0]
    if not _funded(told, book) or not taken.any():
        return days["net"]
    rest = reader._bill_rate(run.parent.parent, taken.index) - taken
    return days["net"] - rest.reindex(days.index).fillna(0.0) * days["exposure"]


def _ungated(reader: curves.Reader, c: curves.Cover, gated: Item) -> Item:
    """The book of a condition test without its gate: saved by the same run, on the same days, above the same bill rate,
    with its own replay. The group sets the two side by side."""
    run = (reader.data / c.path).parent
    file = run / "returns_ungated.parquet"
    daily = reader._parquet(file)["value"].reindex(c.daily.index).dropna()
    daily = daily - c.cash.reindex(daily.index).fillna(0.0)
    replay = {"replay": None, "capital": 0.0, "no_replay": "没有回放"}
    replay.update(_replayed(reader, run.parent, "ungated", lambda: c.cash))
    return replace(
        gated,
        key=f"{gated.key}~ungated",  # its own place in the memo
        name=f"{gated.name}（不加门控）",
        daily=daily,
        saved=file,
        **replay,
    )


def saved_books(
    c: curves.Cover,
    reader: curves.Reader,
    key: str,
    name: str,
    tier: str,
    corrected: Optional[Dict[str, pd.DataFrame]] = None,
    refused: Optional[List[str]] = None,
) -> List[Item]:
    """The books a recorded run saved, those that can be held first. Each starts on the first day it holds something, as
    its cover does (``curves.held``, G277). A screen's days are marked at the close (``at_close.mark_file``, G314), as
    every other book's; one that cannot be is left out, and why goes into ``refused``.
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
        item = Item(
            key,
            name,
            what,
            daily,
            "close",
            held,
            tier,
            funded=ties,
            futures=futures,
            saved=reader.data / c.path,
            kind=c.kind,
            **replay,
        )
        if c.kind == "condition":
            item = replace(item, plain=_ungated(reader, c, item))
        return [item]
    told = reader._json(run.parents[1] / "signal_eval.json")
    futures = told.get("asset_class") == "futures"
    # a band keeps a little of a fund whose target is zero (screen rule set 3); from set 4 a zero is sold in full
    banded = bool(told.get("no_trade_band")) and told.get("zero_target") != "full_exit"
    long, short = [], []
    for file in sorted(run.glob("portfolio_*.parquet")):
        book = file.stem[len("portfolio_") :]
        top = re.fullmatch(r"top_(\d+)", book)
        if book not in ("signal", "long_flat") and not top:
            continue  # portfolio_equal_weight is what the screen compared with
        again = None
        if (
            corrected
        ):  # a study's days stand for the saved ones; its replay was of the faulty book
            if book not in corrected:
                continue
            again = corrected[book]
            daily, left = _above(reader, run, told, book, again), pd.Series(dtype=float)
        else:
            daily, left = reader._parquet(file)["net"].dropna(), _cash_left(
                reader, file
            )
        # the open-to-open series with the whole bill off it, which the rebuilt book must give back
        shown = None
        if left is not None:
            daily = daily - left.reindex(daily.index).fillna(0.0)
            shown = daily
        got = at_close.mark_file(file, shown=shown, corrected=again)
        if got.daily is None:
            if refused is not None:
                refused.append(got.reason)
            continue
        daily = got.daily.loc[curves.held(got.daily) :]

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
                got.clock,
                held,
                tier,
                unpaid=futures and left is None,
                again=again,
                funded=_funded(told, book),
                futures=futures,
                banded=banded,
                saved=file,
                kind=c.kind,
                **(
                    {"no_replay": "改正后的曲线没有回放"}
                    if corrected
                    else _replayed(reader, run.parent, book, cash)
                ),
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
    v: state.View,
    reader: curves.Reader,
    base: Optional[pd.Series],
    faults: Optional[Dict[str, Dict[str, str]]] = None,
) -> List[Card]:
    """Everything that can be ticked, tier by tier. A run in ``faults`` is offered only as its corrected run."""
    out: List[Card] = []
    rows = {r.id: r for r in v.rows}
    titles = {k: r.zh or r.slug for k, r in rows.items()}
    plain = _plain_names(v, titles)

    def put(tier, c, card, title, pill, key, name, stage="") -> None:
        fault = (faults or {}).get(c.run) if c else None
        mine: Dict[str, pd.DataFrame] = {}
        mended: Optional[curves.Cover] = None
        if fault:
            mended = _mended(reader, c, fault["fixed"])
            if mended is None and c.kind == "screen":
                mine = fault.get("days") or {}
            if (
                mended is None and not mine
            ):  # offered nowhere: it stands in the closed list
                out.append(
                    Card(
                        "pool" if tier == "pool" else "rest",
                        card,
                        title,
                        pill,
                        plain.get(card, title),
                        stage,
                        problem=fault["zh"],
                        fault=fault["zh"],
                    )
                )
                return
            c = mended or c
        line = Card(tier, card, title, pill, plain.get(card, title), stage)
        if mine:
            line.note, line.told = fault["note"], fault["told"]
        refused: List[str] = []
        try:
            books = saved_books(c, reader, key, name, tier, mine, refused) if c else []
            more = {
                "title": title,
                "state": pill[1],
                "long_too": any(b.held for b in books),
                "private": c is not None and _withheld(rows.get(card), c.run),
            }
            line.items = [
                replace(
                    b,
                    short=line.short + "（多空）" * (n > 0),
                    renewed=bool(mine) or mended is not None,
                    **more,
                )
                for n, b in enumerate(books)
            ]
        except (OSError, KeyError, ValueError) as exc:
            line.problem = c.problem or f"读不出来：{type(exc).__name__}"
        if refused:  # one book of the run can be marked and another not
            if line.items:
                line.note = "；".join(filter(None, [line.note, refused[0]]))
            else:
                line.problem = refused[0]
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
        result = page.result_key(r)  # the home page's rule, never one of its own
        tier, pill = "rest", (result, words.RESULT.get(result, ""))
        if r.outcome == "pass":
            key = "pool" if r.stage == "pool" else "pick"
            tier, pill = "pass", (key, page.STATE_ZH[key])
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
    shorts = [i.short for x in out if x.tier == "pool" for i in x.items]
    for x in out:
        if x.tier == "pool":  # two members from one card would read alike
            x.items = [
                replace(i, short=i.name) if shorts.count(i.short) > 1 else i
                for i in x.items
            ]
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


def total_return(reader: curves.Reader, symbol: str) -> Optional[pd.Series]:
    """A fund's daily total return (dividends in, no bill rate taken off), or None where its file cannot be read."""
    try:
        d = reader._parquet(
            reader.data.parent / SPY.replace("symbol=SPY", f"symbol={symbol}")
        )
        return pd.Series(
            d["ret_total"].astype(float).to_numpy(), pd.to_datetime(d["session_date"])
        )
    except (OSError, KeyError, ValueError):
        return None


# ----------------------------------------------------------------------------- one basket
#: a newcomer, its saved book against the others, and its replay against them where there is one
Against = Tuple[Item, bk.Added, Optional[bk.Added]]
#: what judging one newcomer came to: those two, or why it cannot be told
Judged = Union[Tuple[bk.Added, Optional[bk.Added]], bk.BasketError]
Memo = Dict[Tuple[str, FrozenSet[str], str], Judged]


@dataclass
class Result:
    """All the page shows of one basket: the months after the first ``bk.WINDOW`` its strategies and the pool share."""

    chosen: List[Item]
    pool: List[Item]
    method: str
    frame: pd.DataFrame  # every common day, the ones the first sizes are read from too
    held: bk.Basket
    before: Optional[bk.Basket]  # the pool, weighted the same way
    hind: pd.DataFrame  # bk.numbers of the basket and the pool sized with the whole period known (事后定大小)
    lines: pd.DataFrame  # the curves, each at 10% volatility: LINES' keys
    times: Dict[str, float]  # their vol_times
    table: pd.DataFrame  # bk.numbers of the lines
    own: pd.DataFrame  # and of each strategy by itself, over the months shown
    real: pd.DataFrame  # and of each replay that covers these years
    sold: float  # the basket's Sharpe ratio with those replays in place of their books; NaN without any
    sold_times: float  # and the vol_times it was counted with: a replayed book is an account valued at the close
    #: what the whole basket earns a year beyond the part that moves with the pool, and one error of it: the worse of
    #: paper and whole shares, as for a single newcomer; None without a pool
    whole: Optional[Tuple[float, float]]
    corr: Dict[str, bk.CorrTable]
    added: List[Against]  # each newcomer against the pool
    beside: List[Against]  # and against the base book
    down: Optional[Tuple[pd.DataFrame, pd.DataFrame]]  # bk.down_together of each pair
    bad_months: int
    notes: List[str]
    spy_money: float = (
        math.nan
    )  # the money in the S&P at 10% volatility: the one multiple its line is drawn with

    @property
    def names(self) -> List[str]:
        return [i.name for i in self.chosen]

    @property
    def mixed(self) -> bool:
        """The ticked strategies end their day at different hours."""
        return len({i.clock for i in self.chosen}) > 1

    @property
    def itself(self) -> bool:
        """What is ticked is the pool and nothing else."""
        return {i.key for i in self.chosen} == {i.key for i in self.pool}

    @property
    def private(self) -> List[str]:
        """The strategies whose numbers may not leave this computer: ticked, or in the pool every result stands beside."""
        both = [*self.chosen, *self.pool]
        return list(dict.fromkeys(i.name for i in both if i.private))

    @property
    def span(self) -> Tuple[str, str]:
        return f"{self.lines.index[0]:%Y-%m-%d}", f"{self.lines.index[-1]:%Y-%m-%d}"

    @property
    def months(self) -> int:
        return self.corr["month"].n


def _scaled(daily: pd.DataFrame) -> Tuple[pd.DataFrame, pd.Series]:
    """Each column at 10% volatility, and the multiple it took."""
    from knowledge.shared.book_chart import to_volatility

    return to_volatility(daily, bk.TARGET)


def _at_target(daily: pd.DataFrame) -> pd.DataFrame:
    return _scaled(daily)[0]


def _alone(
    frame: pd.DataFrame, days: pd.DatetimeIndex, clocks: bk.Clocks
) -> pd.DataFrame:
    """Each column held by the rule the basket is held by (a basket of one), so that a strategy by itself reads the same
    here, in the newcomer's table and in the table of pairs. One that was flat every time its size was read was never
    held: zeros."""
    out = {}
    for name in frame.columns:
        try:
            out[name] = bk.basket(frame[[name]], bk.DEFAULT, clocks).daily
        except bk.BasketError:
            out[name] = pd.Series(0.0, index=days)
    return pd.DataFrame(out)


def _covering(mkt: Optional[pd.Series], days: pd.DatetimeIndex) -> Optional[pd.Series]:
    """The market's series, or None where its data do not cover ``days``."""
    if mkt is None or mkt.reindex(days).isna().mean() > bk.MARKET_MISSING:
        return None
    return mkt


def _sold(
    frame: pd.DataFrame, replays: Dict[str, pd.Series], method: str, hours: bk.Clocks
) -> Tuple[bk.Basket, float]:
    """The basket with each replay in place of its book, and its Sharpe ratio."""
    again = bk.basket(frame.assign(**replays), method, hours)
    row = bk.numbers(again.daily.to_frame("it"), None, {"it": again.vol_times})
    return again, float(row.at["it", "sharpe"])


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


def _judge(
    i: Item,
    rest: Sequence[Item],
    mkt: Optional[pd.Series],
    method: str,
    memo: Memo,
) -> Judged:
    """One strategy against ``rest`` as a whole, over the years those and it alone share: what else is ticked does not
    change the answer. Its saved book, and its replay where that covers the same years.
    """
    if (
        len(rest) < 2
    ):  # with two strategies the two ways give the same sizes, so it is worked out once
        method = bk.DEFAULT
    key = (i.key, frozenset(r.key for r in rest), method)
    if key not in memo:
        others = {r.name: r.daily for r in rest}
        clocks = {x.name: x.clock for x in [*rest, i]}
        try:
            days = bk.align({**others, i.name: i.daily}).index
            spy = _covering(mkt, days)
            paper = bk.against_pool(
                i.name, {**others, i.name: i.daily}, spy, method, clocks
            )
            again, real = _over(i.replay, days), None
            if again is not None:
                real = bk.against_pool(
                    i.name,
                    {**others, i.name: again},
                    spy,
                    method,
                    {**clocks, i.name: "close"},
                )
            memo[key] = paper, real
        except bk.BasketError as exc:
            memo[key] = exc
    return memo[key]


#: the three ticks of the group, each with what a book that misses it does, said in the closed list
TICKS = ("动得不一样", "回撤不加深", "收益不拖累")
NO_TICK = ("跟着池子一起动", "回撤会更深", "收益会被拖低")
FIT_HEAD = "没通过，但能帮池子分散"


@dataclass(frozen=True, eq=False)
class Fit:
    """What one book does to the present pool, as the three ticks read it."""

    ticks: Tuple[bool, bool, bool]
    a: bk.Added  # the replay's where the run saved one, as it counts there; else the paper book's
    replayed: bool
    #: of a gated book with all three: what the same method without its gate does to the same pool
    plain: Union["Fit", bk.BasketError, None] = None

    @property
    def fits(self) -> bool:
        return all(self.ticks)

    @property
    def gain(self) -> float:
        """How much shallower the deepest fall of the two together is than the pool's alone."""
        return float(self.a.after["max_dd"]) - float(self.a.before["max_dd"])

    @property
    def why(self) -> str:
        """What it does, by the first tick it misses; '' when it has all three."""
        if not self.ticks[0] and self.a.moves < 0:
            return "和池子反着动得太紧"
        return next((no for yes, no in zip(self.ticks, NO_TICK) if not yes), "")


Fits = Dict[str, Union[Fit, bk.BasketError]]


def fits_of(
    cards: Sequence[Card],
    pool: Sequence[Item],
    mkt: Optional[pd.Series],
    limit: Optional[float],
    memo: Memo,
) -> Fits:
    """Each book that can be held and is not in the pool, against the pool, by its key: its ticks, or why it could not be
    worked out. Empty without a pool or without the pool's limit."""
    out: Fits = {}
    if limit is None or not pool:
        return out
    for c in cards:
        for i in c.items if c.tier != "pool" else []:
            if i.held:
                out[i.key] = _fit(i, pool, mkt, limit, memo)
    return out


def _fit(
    i: Item,
    pool: Sequence[Item],
    mkt: Optional[pd.Series],
    limit: float,
    memo: Memo,
) -> Union[Fit, bk.BasketError]:
    told = _judge(i, pool, mkt, bk.DEFAULT, memo)
    if isinstance(told, bk.BasketError):
        return told
    paper, real = told
    # the whole-share replay counts where there is one
    a = paper if real is None else real
    ticks = bk.three_ticks(a, limit)
    plain = None
    if i.plain is not None and all(ticks):
        plain = _fit(i.plain, pool, mkt, limit, memo)
    return Fit(ticks, a, real is not None, plain)


def helpers(cards: Sequence[Card], fits: Fits) -> List[Tuple[Card, Item]]:
    """The group: each card of the rest tier with a book that has all three ticks, with the book of it that takes the most
    off the deepest fall; the largest such gain first."""
    found = []
    for c in cards:
        mine = [
            (fits[i.key].gain, i)
            for i in (c.items if c.tier == "rest" else [])
            if isinstance(fits.get(i.key), Fit) and fits[i.key].fits
        ]
        if mine:
            found.append((max(mine, key=lambda x: x[0]), c))
    return [(c, i) for (_, i), c in sorted(found, key=lambda x: -x[0][0])]


def work(
    chosen: Sequence[Item],
    pool: Sequence[Item],
    base: Optional[Item],
    mkt: Optional[pd.Series],
    method: str,
    memo: Optional[Memo] = None,
) -> Result:
    """The basket, the pool and each newcomer. Raises :class:`bk.BasketError` with the sentence the page shows."""
    if len(chosen) > MOST:
        raise bk.BasketError(f"一次最多放 {MOST} 条")
    memo = {} if memo is None else memo
    notes: List[str] = []
    pool = list(pool)
    everyone = {i.name: i for i in [*chosen, *pool]}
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
    days = held.daily.index  # the months after the first bk.WINDOW
    lines, times = {"basket": held.daily}, {"basket": held.vol_times}
    after = {"basket": bk.hindsight(frame.loc[days, names], method, clocks)}
    before = None
    if pool:
        mine = [p.name for p in pool]
        before = bk.basket(frame[mine], method, clocks)
        lines["pool"], times["pool"] = before.daily, before.vol_times
        after["pool"] = bk.hindsight(frame.loc[days, mine], method, clocks)
    spy, spy_money = _covering(mkt, days), math.nan
    if spy is None:
        why = "读不到标普 500 的数据" if mkt is None else "标普 500 的数据盖不住这些年份"
        notes.append(f"{why}，和它有关的几格是空的")
    else:
        it = spy.reindex(days).fillna(0.0).to_frame("market")
        scaled, multiple = _scaled(it)
        lines["market"], spy_money = scaled["market"], float(multiple["market"])

    replays = {i.name: _over(i.replay, frame.index) for i in chosen}
    replays = {n: daily for n, daily in replays.items() if daily is not None}
    hours = {**clocks, **dict.fromkeys(replays, "close")}  # when an account is valued
    sold, sold_times = math.nan, 1.0
    if replays:
        again, sold = _sold(frame[names], replays, method, hours)
        sold_times = again.vol_times
    whole = None
    if "pool" in lines:
        books = [lines["basket"]] + ([again.daily] if replays else [])
        told = [bk.beyond_pool(b, lines["pool"])[:2] for b in books]
        whole = min(told, key=lambda x: x[0] / x[1] if x[1] > 0 else 0.0)

    def against(rest: Sequence[Item]) -> List[Against]:
        out: List[Against] = []
        for i in chosen:
            if not rest or i.key in {r.key for r in rest}:
                continue
            told = _judge(i, rest, mkt, method, memo)
            if isinstance(told, bk.BasketError):
                others = "、".join(r.name for r in rest)
                notes.append(f"{i.name} 没有和{others}比：{told}")
            else:
                out.append((i, *told))
        return out

    # as against_pool takes them: a month's compounding depends on the size
    each = _alone(frame[names], days, clocks)
    corr = bk.correlations(each, spy)
    drawn = pd.DataFrame(lines)
    return Result(
        chosen=list(chosen),
        pool=pool,
        method=method,
        frame=frame,
        held=held,
        before=before,
        hind=bk.numbers(
            pd.DataFrame({k: h.daily for k, h in after.items()}),
            None,
            {k: h.vol_times for k, h in after.items()},
        ),
        lines=drawn,
        times=times,
        table=bk.numbers(drawn, spy, times),
        own=bk.numbers(each, spy),
        real=bk.numbers(_alone(pd.DataFrame(replays), days, hours), spy)
        if replays
        else pd.DataFrame(),
        sold=sold,
        sold_times=sold_times,
        whole=whole,
        corr=corr,
        added=against(pool),
        beside=against([base]) if base and [i.key for i in pool] != [base.key] else [],
        down=None if spy is None else bk.down_together(each, spy),
        bad_months=corr["worst"].n if "worst" in corr else 0,
        notes=notes,
        spy_money=spy_money,
    )


# ----------------------------------------------------------------------------- words
def _no(x: Any) -> bool:
    return x is None or not math.isfinite(float(x))


_SIGN = re.compile(
    r"(?<![\w./-])-(?=\d)", re.ASCII
)  # a sign, not the hyphen of a date or of a card's number
_UNSEEN = re.compile(r"(<script\b.*?</script>|<style\b.*?</style>|<[^>]*>)", re.S)


def _true_minus(html: str) -> str:
    """The page with the true minus sign in every number a reader sees; tags, scripts and styles stay as they are."""
    parts = _UNSEEN.split(html)
    parts[::2] = [_SIGN.sub("−", x) for x in parts[::2]]
    return "".join(parts)


def _plain(said: str) -> str:
    """A number that shows as zero has no sign."""
    return said if said.strip("+-0.%") else said.lstrip("+-")


def _two(x: Any) -> str:
    return "—" if _no(x) else _plain(f"{x:.2f}")


def _signed(x: Any) -> str:
    return "—" if _no(x) else _plain(f"{x:+.2f}")


def _gain(x: float) -> str:
    """A return with its sign, the way the closer look shows every one of them."""
    return _plain(f"{x:+.1%}")


def _pct(x: Any) -> str:
    return _plain(page._pct(None if _no(x) else float(x)))


def _call(*items: Item) -> str:
    """Strategies by their short names, in quotes: some of the names read like a sentence (「动量停一停」)."""
    return "".join(f"「{esc(i.short or i.name)}」" for i in items)


def _apart(new: float, old: float) -> str:
    """How far one Sharpe ratio is from another, read off the two decimals the page shows."""
    d = round(new, 2) - round(old, 2)
    return "一样" if abs(d) < 0.005 else f"{'高' if d > 0 else '低'} {abs(d):.2f}"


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
    ("跟着股市动多少（贝塔，对真实的标普）", "beta", _two),
)
#: the three that stand on top, large
SCORE = (
    ("每冒一份风险<wbr>赚多少<small>夏普</small>", "sharpe", _two, "num"),
    ("最多跌多少", "max_dd", _pct, "pct"),
    ("股市大跌时，平均每月", "bad", _pct, "pct"),
)
#: what a newcomer earns beyond the pool, read off its t (bk.seen)
SEEN = {1: "看得出有帮助", -1: "看得出有害", 0: "看不出来"}
TONE = {1: "bkyes", -1: "bkno", 0: "bkunsure"}
#: the answer for a newcomer that can be held and whose card has passed: the test's, in these words everywhere
ADDS = {1: "看得出有帮助", -1: "看得出有害", 0: "看不出有帮助"}
#: the three scales of the answer: where the pool's notch stands, the dots of a scale, what one dot is worth
NOTCH, DOTS = 0.72, 6
STEPS = {"sharpe": 0.1, "max_dd": 0.025, "bad": 0.01}
#: the shades of the two share bars, by the order the strategies are ticked in; none is a line's colour
SHADES = 6
ROOM = 0.12  # a part of a bar smaller than this has no room for its figure: it is written under the bar

#: a saved book whose Sharpe ratio is more than this above its replay's is called better on paper
PAPER_BETTER = 0.10
#: how a review of futures traded, beside the words for whole shares; only when a basket holds one
BY_CONTRACT = "期货按整张合约，第二天的结算价成交，付每张合约的费用和滑点。"
NO_WEIGHTS = "持仓没存下来"
#: a saved book bought and sold again in whole shares from a small account (逐股回放), in the words of this page
WHOLE = "按整股买卖"
#: what the lead's study of the weightings found (2026-12-23)
TRIED = "试过的分法里，没有一个在样本外稳定地好过风险平分。"
#: that study's page (G281). It mixes the same saved books the same way; the Sharpe ratios it compares are by months
STUDY = (
    "knowledge/studies/2026-12-23_combination_and_optimizers/2026-12-23_组合和优化器_参考资料.html",
    "组合和优化器",
)
#: the rule a kept basket's numbers were computed by; a line without it was computed by the old one
RULE = "walk36"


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
    return "它要卖空 ETF" + "；能放的是只买不卖空的那本" * i.long_too


def _unsettled(state: str) -> str:
    """How a card that did not pass stands, by the word of its pill; '' there: its records could not be read."""
    return f"卡片{state}" if state else "卡片的结果读不出来"


# ----------------------------------------------------------------------------- the answer
def _turn(a: bk.Added) -> int:
    """Whether the pool with it earns more for each unit of risk (1), less (-1) or about the same (0), read off the two
    decimals the page shows."""
    d = round(round(a.after["sharpe"], 2) - round(a.before["sharpe"], 2), 2)
    return int(d > 0) - int(d < 0)


def _over_line(a: bk.Added) -> int:
    """Against its hurdle: 1 above, -1 below, 0 level with it as far as the page's two decimals show."""
    if round(a.gap, 2) == 0 or _apart(a.own["sharpe"], a.line) == "一样":
        return 0
    return 1 if a.gap > 0 else -1


def _lower(a: bk.Added, real: Optional[bk.Added]) -> bk.Added:
    """Of a newcomer's saved book and its replay, the one that says less for adding it: the answer is that one's."""

    def rank(x: bk.Added) -> tuple:
        return bk.seen(x.t), _turn(x), 0.0 if math.isnan(x.t) else x.t

    return a if real is None else min(a, real, key=rank)


def _decides(i: Item, a: bk.Added, real: Optional[bk.Added]) -> bk.Added:
    """The version the answer is read from. A review's saved curve is its replay, so it is never called paper."""
    return real if i.traded and real is not None else _lower(a, real)


def _verdict(i: Item, a: bk.Added, real: Optional[bk.Added]) -> Tuple[str, str]:
    """The answer for a newcomer, and what else must be said with it. What cannot be held, or whose card has not passed,
    is told so before anything else: no number opens that door. Otherwise the answer is the test's and nothing but the
    test's, so that no two places on the page can say different things."""
    if not i.held:
        return "只能比较，不能加", _compare(i)
    if i.tier == "rest":
        return "先不能加", _unsettled(i.state)
    low = _decides(i, a, real)
    sign = bk.seen(low.t)
    if sign > 0 and _turn(low) < 0:
        return ADDS[sign], "可是整份放进去，每冒一份风险反而赚得更少，只值得放一小份"
    return ADDS[sign], ""


def _who(items: Sequence[Item], of: int) -> str:
    """Up to two by name; more are counted, with the first one named."""
    if len(items) <= 2:
        return _call(*items) + "都" * (len(items) > 1)
    return f"新勾的 {of} 条都" if len(items) == of else f"{_call(items[0])}等 {len(items)} 条"


def _basis(i: Item, a: bk.Added, real: Optional[bk.Added], named: bool) -> str:
    """What the answer rests on, for the closed block: the hurdle, what the newcomer earns, and which book it was read on."""
    low = _decides(i, a, real)
    against = "（它和现有池子反着动）" if low.line < -0.005 else ""
    by = "只有纸面的数。" if real is None else ("按小账户实际买卖算。" if low is real else "按纸面算。")
    who = f"{_call(i)}：" if named else ""
    return f"{who}它自己每份风险至少要赚 {_two(low.line)} 才值得放{against}，它赚 {_two(low.own['sharpe'])}。{by}"


def _earns(i: Item, a: bk.Added, real: Optional[bk.Added]) -> str:
    """The one sentence under the answer, with its two numbers: what the newcomer still earns beyond the pool, and how
    sure that is."""
    low = _decides(i, a, real)
    if low.error <= 0:
        return "扣掉跟着池子动的部分，什么也没有剩下。"
    extra = _plain(f"{low.extra:+.1%}")
    return f"扣掉跟着池子动的部分，它每年 {extra}，误差 ±{2 * low.error:.1%}。"


def _headline(r: Result) -> Tuple[str, str]:
    """(the question the page is for, answered in one sentence; the one sentence under it, with two numbers at most). The
    answer is the test's (:func:`_verdict`); no other place on the page words it differently.
    """
    if not r.added:
        if not r.pool:
            return "现在没有池子可以比，只能看这几条自己。", ""
        if r.itself:
            return (
                f"这就是现有池子：{_call(*r.pool)}。",
                '<p class="bkproof">点一条策略，看它值不值得加进来。</p>',
            )
        return "勾上的都在现有池子里。", '<p class="bkproof">点一条池子外的，看它值不值得加进来。</p>'
    if len(r.added) > 1:
        return _whole_answer(r)
    i, a, real = r.added[0]
    verdict, why = _verdict(i, a, real)
    if verdict in ADDS.values():
        said = f"{_call(i)}加进来，{verdict}。"
    else:
        said = f"{_who([i], 1)}{verdict}：{why}。"
    note = why if i.held and i.tier != "rest" else ""
    under = _earns(i, a, real) + (f"{note}。" if note else "")
    return said, f'<p class="bkproof">{under}</p>'


def _whole_answer(r: Result) -> Tuple[str, str]:
    """Several newcomers: one answer for the basket as a whole, read like a single newcomer's (:attr:`Result.whole`), and
    how many of them could not be held today. Each one's own figures stand in the closed block.
    """
    extra, error = r.whole or (0.0, 0.0)
    sign = bk.seen(extra / error) if error > 0 else 0
    under = "扣掉跟着池子动的部分，什么也没有剩下。"
    if error > 0:
        under = f"扣掉跟着池子动的部分，整篮每年 {_plain(f'{extra:+.1%}')}，误差 ±{2 * error:.1%}；挑出来的组合，历史数字会偏好看。"
    failed = sum(i.held and i.tier == "rest" for i, _, _ in r.added)
    short = sum(not i.held for i, _, _ in r.added)
    parts = [f"{failed} 条卡片还没通过"] * bool(failed) + [f"{short} 条只能拿来比较"] * bool(short)
    if parts:
        under += f"新勾的 {len(r.added)} 条里，{'，'.join(parts)}。"
    return f"整个篮子合起来，{ADDS[sign]}。", f'<p class="bkproof">{under}</p>'


def _speaks(r: Result) -> Tuple[float, Optional[float]]:
    """(the basket's Sharpe ratio that stands on top, the one on paper beside it when another one speaks).

    The worse of paper and replay speaks first, as it decides in :func:`_lower`: the ratio with every replay in place of
    its book, where that is lower. So it does where the two are level and one of the books is better on paper.
    """
    paper = r.table.at["basket", "sharpe"]
    turn = "" if _no(r.sold) else _apart(r.sold, paper)
    level = turn == "一样" and any(_better_on_paper(r, i) for i in r.chosen)
    return (r.sold, paper) if level or turn[:1] == "低" else (paper, None)


def _on_paper(r: Result) -> str:
    """How many of the chosen books have no replay. The whole-share number holds their paper returns, so it says so."""
    n = sum(i.name not in r.real.index for i in r.chosen)
    return f"（{n} 条按纸面）" * bool(n)


def _only_here(r: Result) -> str:
    """The licence line, above the large numbers, and again at the head of the full tables."""
    return (
        f'<p class="bkonly">{"、".join(esc(n) for n in r.private)}：{PRIVATE}。</p>'
    ) * bool(r.private)


def _knob(mine: Any, pool: Any, step: float) -> float:
    """Where the knob stands, as a part of the scale: the pool's notch is at :data:`NOTCH`, right of it is better, and one
    dot is ``step`` of the measure."""
    if _no(mine) or _no(pool):
        return NOTCH
    return min(1.0, max(0.0, NOTCH + (float(mine) - float(pool)) / step / DOTS))


def _beyond(mine: Any, pool: Any, step: float) -> str:
    """The knob's further classes where the basket is off the scale: an arrow then says that it goes further."""
    if _no(mine) or _no(pool):
        return ""
    at = NOTCH + (float(mine) - float(pool)) / step / DOTS
    return " bkfar" if at > 1 else " bkfar bkdown" if at < 0 else ""


def _score(r: Result) -> str:
    """The basket on three scales, a knob each, with the present pool's notch at the same place on all three: right of it
    is better. The two numbers stand beside each scale, for the eye and for a screen reader alike.
    """
    first, paper = _speaks(r)
    against = bool(r.pool) and not r.itself
    who = "现有池子" if r.itself else "这个篮子"

    def row(zh: str, key: str, show: Callable[[Any], str], kind: str) -> str:
        mine = first if key == "sharpe" else r.table.at["basket", key]
        if (
            key == "sharpe" and paper is not None
        ):  # the whole-share one speaks: the tables' first line is on paper
            zh = zh.replace(
                "<small>夏普</small>",
                f'<small class="bklow">夏普，{WHOLE}{_on_paper(r)}</small>',
            )
        data = (
            "" if _no(mine) else f' data-n="{key}" data-v="{mine:.6f}" data-f="{kind}"'
        )
        rail = old = ""
        if against:
            k = _knob(mine, r.table.at["pool", key], STEPS[key])
            far = _beyond(mine, r.table.at["pool", key], STEPS[key])
            rail = f'<i class="bktrail"></i><i class="bknotch"></i><i class="bkknob{far}"></i>'
            old = f'<dd class="bkold"><span class="bksr">现有池子 </span><b>{show(r.table.at["pool", key])}</b></dd>'
        else:
            k, rail = NOTCH, '<i class="bknotch"></i>' if r.itself else ""
        scale = f'<dd class="bkrail{" bkbare" * (not r.pool)}" style="--k:{k:.4f}" aria-hidden="true">{rail}<span>更好</span></dd>'
        return (
            f'<div class="bkrow"><dt>{zh}</dt>{scale}<dd class="bkbig"{data}><span class="bksr">{who} </span>{show(mine)}</dd>'
            f"{old}</div>"
        )

    keys = f'<span class="bkme{" bkpool" * r.itself}">{who}</span>' + (
        '<span class="bkpool">现有池子</span>' if against else ""
    )
    return (
        f'<p class="bkwho">{keys}</p><dl class="bknums{" bktwo" * against}">'
        + "".join(row(*s) for s in SCORE)
        + "</dl>"
    )


def _aside(r: Result) -> str:
    """Small, beside the large numbers: the same sizes chosen with the whole period known, and the volatility there was."""
    hind = f"事后定大小（整段年份都知道时），纸面每冒一份风险赚 {_two(r.hind.at['basket', 'sharpe'])}"
    if r.pool and not r.itself:
        hind += f"，现有池子 {_two(r.hind.at['pool', 'sharpe'])}"
    return (
        f'<p class="bkaside">{hind}。按当时知道的定大小，实际波动 {r.held.vol_before:.1%}，目标 10%；'
        "上面的数都调到正好 10% 才比。样本内。</p>"
    )


def _sized_again(r: Result) -> List[str]:
    """Why the pool's figure here is not the one its own record has: the page sizes the book again every month. Said where
    the pool is one strategy; the second figure is that strategy's saved series, at one size, over the same months.
    """
    if len(r.pool) != 1:
        return []
    own = r.frame.loc[r.lines.index, r.pool[0].name]
    here = _two(r.table.at["pool", "sharpe"])
    kept = _two(bk.numbers(own.to_frame("it"), None).at["it", "sharpe"])
    if here == kept:
        return []
    return [f"这里的{_call(*r.pool)}每个月按过去三年的起伏重新定大小，所以夏普是 {here}；一直按同一个大小拿着是 {kept}。"]


def _remarks(r: Result) -> List[str]:
    """What the reader must know of this very basket and no other line has said."""
    said = _sized_again(r)
    if r.months < bk.SHORT_MONTHS:
        said.append(f"能比的只有 {r.months} 个月，上面的数都很不准。")
    one = (
        len({_verdict(i, a, real) for i, a, real in r.added}) == 1
    )  # one verdict: the headline gives its reason
    for i in r.chosen:
        if not i.held and not (
            one
            and any(
                x is i and _verdict(i, a, real)[1] == _compare(i)
                for x, a, real in r.added
            )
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


# ----------------------------------------------------------------------------- how the money and the risk are split
def _split(r: Result) -> str:
    """钱怎么分 and 风险怎么分 as two slots, the switch from three strategies on, and what has to be borrowed."""
    h = r.held
    total = float(h.times.sum())
    money = {n: float(h.times[n]) / total if total > 0 else 0.0 for n in r.names}
    risk = {n: float(h.risk[n]) for n in r.names}
    shade = {i.name: f"bks{k % SHADES}" for k, i in enumerate(r.chosen)}

    def key(i: Item, said: str) -> str:
        return f'<span><i class="{shade[i.name]}"></i>{esc(said)}</span>'

    def bar(zh: str, shares: Dict[str, float]) -> str:
        parts = "".join(
            f'<b class="{shade[i.name]}" style="width:{shares[i.name]:.2%}">'
            f'{f"{shares[i.name]:.0%}" if shares[i.name] >= ROOM else ""}</b>'
            for i in r.chosen
            if shares[i.name] > 0.0005
        )
        every = "，".join(f"{i.short or i.name} {shares[i.name]:.0%}" for i in r.chosen)
        under = "".join(
            key(i, f"{i.short or i.name} {shares[i.name]:.0%}")
            for i in r.chosen
            if shares[i.name] < ROOM
        )
        return (
            f'<div class="bkshare"><h3>{zh}</h3>'
            f'<div class="bkbar" role="img" aria-label="{esc(f"{zh}：{every}")}">{parts}</div>'
            + (f"<p>{under}</p>" if under else "")
            + "</div>"
        )

    keep = f'<input type="hidden" name="w" value="{r.method}" form="rh-bk">'
    if len(r.chosen) < 2:
        head = f"{keep}<p>只有一条，不用分。</p>"
    else:
        keys = "".join(key(i, i.short or i.name) for i in r.chosen)
        head = (
            f'<p class="bklegend">{keys}</p>' + bar("钱怎么分", money) + bar("风险怎么分", risk)
        )
        if len(r.chosen) == 2:
            head += keep
        else:
            ways = "".join(
                f'<label><input type="radio" name="w" value="{k}" form="rh-bk"{" checked" * (k == r.method)}>'
                f"<span>{esc(w.zh)}</span></label>"
                for k, w in bk.WEIGHTINGS.items()
            )
            head = (
                f'<div class="bkway"><div class="bkseg" role="radiogroup" aria-label="怎么分">{ways}</div>'
                f"<p>{esc(bk.WEIGHTINGS[r.method].how)}。</p></div>"
            ) + head
    return f'<section class="bksplit">{head}{_borrow(r)}</section>'


FOR_TEN = "（为了把波动调到一年 10%）"  # what a book is held larger or smaller for


def _borrow(r: Result) -> str:
    """One plain line for each strategy held at more than 3 times its saved size, and for one that could not be sized."""
    h, said = r.held, []
    for i in r.chosen:
        now, most = float(h.times[i.name]), float(h.most[i.name])
        if most > 3:
            loan = "要借钱放大到" if i.funded else "要靠保证金放大到"
            if now > 3:  # the reason first: two brackets would stand back to back
                said.append(
                    f"为了把波动调到一年 10%，{_call(i)}{loan} {now:.1f} 倍（历史上最多 {most:.1f} 倍）。"
                )
            elif now > 1:
                said.append(
                    f"{_call(i)}现在放大到 {now:.1f} 倍{FOR_TEN}，历史上最多{loan} {most:.1f} 倍。"
                )
            else:  # held at less than its saved size now: "enlarged to 0.4 times" would read as a mistake
                said.append(
                    f"{_call(i)}现在只拿 {now:.1f} 倍{FOR_TEN}，历史上最多{loan} {most:.1f} 倍。"
                )
        if h.idle[i.name]:
            said.append(
                f"有 {h.idle[i.name]:.0f} 个月，{_call(i)}前 {bk.WINDOW} 个月一直空仓，没法定大小，那几个月不拿它。"
            )
    return "".join(f'<p class="bkwarn">{x}</p>' for x in said)


# ----------------------------------------------------------------------------- the chart and the numbers behind it
def _start_control(r: Result) -> str:
    """The page's own control for where the chart starts, a month a step; it drives the shared chart's date."""
    days = r.lines.index
    months = days.to_period("M").unique()
    firsts = [f"{days[0]:%Y-%m-%d}"] + [
        f"{m.start_time:%Y-%m-%d}" for m in months[1:-12]
    ]
    if len(firsts) < 2:
        return ""
    return (
        '<div class="bkstart"><label for="bkrange">图从哪个月算起</label>'
        f'<input type="range" id="bkrange" min="0" max="{len(firsts) - 1}" value="0" step="1"'
        f' data-d="{esc(json.dumps(firsts))}" aria-valuetext="{firsts[0][:7]}">'
        f'<output id="bkfromsay">{firsts[0][:7]}</output>'
        # moving the start restarts the chart and its table only: say so, or the sentence above seems to contradict it
        '<span class="bkfromnote" hidden>只有图和下面的起点表从这个月起算；上面的结论和三个数仍按全部年份</span></div>'
    )


def _chart(r: Result) -> Tuple[str, str, str]:
    """The shared chart in three pieces: the picture, the table that follows its start date, the script that draws both.

    The script finds its parts by their ids, so the table can stand with the other numbers; it has to come last.
    """
    from knowledge.shared.book_chart import BookSpec, book_chart

    # a basket that is the pool itself has one line for both
    lines = (
        r.lines.drop(columns="basket") if r.itself and "pool" in r.lines else r.lines
    )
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
        if k in lines
    }
    frag = book_chart(
        lines,
        specs,
        same_vol="only",  # the lines come in at 10% volatility: no saved return to show, no multiple to name
        excess_name="已经减掉现金",
        element_id="bkchart",
        fig_label="图",
        table_label="表",
        caption=f"1 元长成多少（超过现金的部分，{'每' if len(specs) > 1 else '这'}条线都调到一年波动 10%，样本内）",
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


# ----------------------------------------------------------------------------- every number
def _side_by_side(r: Result) -> str:
    """Every number of the basket, the pool and SPY."""
    t = r.table
    cols = [k for k in SHORT if k in t.index]

    def cell(k: str, key: str, show: Callable[[Any], str]) -> str:
        said = show(t.at[k, key])
        if key == "max_dd" and not _no(t.at[k, key]):
            said += f"<small>{_trough(r.lines[k])} 见底</small>"
        if key == "beta" and k == "market" and not _no(r.spy_money):
            # why it is not 1, beside the number and not only under 这些数怎么来的
            verb = "只" if r.spy_money < 1 else "要"
            said += f"<small>10% 波动下{verb}投约 {r.spy_money:.0%} 的钱</small>"
        return said

    body = [[zh, *(cell(k, key, show) for k in cols)] for zh, key, show in ROWS]
    # beside the beta, which is the last of ROWS: against the S&P held at the same 10%, month by month over the same months,
    # by the arithmetic of the shared chart's table below (G312). Dividing by the S&P's own first beta is not the same: a
    # month of a scaled series is not that many times a month of the S&P.
    second = pd.Series(math.nan, index=cols)
    if "market" in cols:
        months = bk.monthly(r.lines[cols])
        second = (
            months.apply(lambda x: x.cov(months["market"])) / months["market"].var()
        )
    body.append(["贝塔，对同样调到 10% 波动的标普", *(_two(second[k]) for k in cols)])
    if not _no(r.sold):
        whole = {"basket": _two(r.sold)}
        if all(i.traded for i in r.pool):
            whole["pool"] = _two(t.at["pool", "sharpe"]) if r.pool else "—"
        body.insert(
            1, [f"每份风险赚多少，{WHOLE}{_on_paper(r)}", *(whole.get(k, "—") for k in cols)]
        )
    hind = {k: _two(r.hind.at[k, "sharpe"]) for k in r.hind.index}
    body.insert(1, ["每份风险赚多少，事后定大小", *(hind.get(k, "—") for k in cols)])
    real = {"basket": r.held.vol_before}
    if r.before:
        real["pool"] = r.before.vol_before
    body.append(["按当时定的大小，实际波动（目标 10%）", *(_pct(real.get(k)) for k in cols)])
    return page._table(["", *(SHORT[k] for k in cols)], body, 1, fit=True)


def _each(r: Result, links: page.Links) -> str:
    """How much of each strategy the basket holds, and how it does by itself."""
    h = r.held

    def replayed(i: Item) -> str:
        if i.name not in r.real.index:
            return f'<span class="bkwrap">{_no_replay(i)}</span>'
        same = "，存下来的就是它" if i.traded else ""
        return f'{_two(r.real.at[i.name, "sharpe"])}<small>{_dollars(i)}{same}</small>'

    total = float(h.times.sum())
    rows = [
        [
            f"<b>{esc(i.short or i.name)}</b><small>{_named(i, links)}　{esc(i.what)}</small>",
            f"{h.times[i.name] / total if total > 0 else 0:.0%}",
            f"{h.risk[i.name]:.0%}",
            f"{h.times[i.name]:.2f} 倍",
            f"{h.most[i.name]:.2f} 倍",
            _two(r.own.at[i.name, "sharpe"]),
            replayed(i),
            _pct(r.own.at[i.name, "max_dd"]),
            f"{i.daily.index[0]:%Y-%m} 到 {i.daily.index[-1]:%Y-%m}",
        ]
        for i in r.chosen
    ]
    head = ["", "占多少钱", "占多少风险", "现在放大", "最多放大", "每份风险赚多少", WHOLE, "最多跌多少", "存下来的年份"]
    return f'<div class="bkeach">{page._table(head, rows, 1)}</div>'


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
    span: Tuple[str, str],
) -> str:
    """One newcomer in numbers: on paper and in whole shares, then what a little and all of it do. The second table is of
    the version that decides."""
    low = _decides(i, a, real)
    verdict, _ = _verdict(i, a, real)
    versions = [(WHOLE, real)] if i.traded else [("纸面", a), (WHOLE, real)]
    bars = []
    for zh, x in versions:
        if x is None:
            blank = [""] * 5
            bars.append([zh, f'<span class="bkwrap">{_no_replay(i)}</span>', *blank])
            continue
        bars.append(
            [
                zh,
                _two(x.own["sharpe"]),
                _two(x.line),
                _plain(f"{x.extra:+.1%}"),
                f"± {2 * x.error:.1%}" if x.error > 0 else "—",
                "—" if _no(x.t) else f"{x.t:.1f}",
                SEEN[bk.seen(x.t)],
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
    together = [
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
    head = ["", "它自己", "及格线", "扣掉池子后一年", "两倍误差", "t", ""]
    return (
        f'<div class="bknew"><h4>{_call(i)}{verdict}</h4>'
        + "".join(f"<p>{x}</p>" for x in _odd(i, low, rest, span))
        + page._table(head, bars, 1, fit=True)
        + page._table([by, rest, "放一小份", "放进去以后", "它自己"], rows, 1, fit=True)
        + page._table(
            [
                f"和{rest}一起动吗" + f"（{by}）" * (by == WHOLE),
                *("相关", "95% 范围", "用了", "一起亏"),
            ],
            together,
            1,
            fit=True,
        )
        + "</div>"
    )


def _odd(i: Item, a: bk.Added, rest: str, span: Tuple[str, str]) -> List[str]:
    """What the numbers of one newcomer cannot say by themselves; mostly nothing."""
    own, now = a.own["sharpe"], a.before["sharpe"]
    stands, turn, said = _over_line(a), _turn(a), []
    lost = now <= 0  # the hurdle still tells what a little of it does, not a lot
    if lost:
        said.append(f"这段年份里{rest}自己就没赚到钱，及格线只能当参考。")
    if stands < 0 and turn > 0:
        why = f"{rest}里原来几条的比例也变了"
        if lost and own > now:
            why = f"{rest}在亏钱，放进一大份没亏那么多的，平均下来就高一些"
        said.append(f"放进去反而更高，那是因为{why}。")
    if stands > 0 and turn < 0:
        said.append("放一点点有用，放进去这么多就反而拉低。")
    if bk.seen(a.t) > 0 and i.tier == "rest":
        said.append("它是从许多条没通过的里挑出来的，光靠运气也可能有这么高。")
    if stands > 0 and round(own, 2) <= 0 and not lost:
        said.append(f"它自己没赚到钱，高过及格线只因为和{rest}反着动，像花钱买保险。")
    if (a.first, a.last) != span:  # the base book can start later than the pool
        said.append(f"这里用的是 {a.first} 到 {a.last}，两边都有的年份。")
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


# ----------------------------------------------------------------------------- a closer look at the basket
def _old_line(r: Result, old: Optional[Item]) -> Optional[pd.Series]:
    """旧底仓 held by the basket's rule over the basket's days; None where it cannot be, or where the basket is it."""
    if old is None or [i.key for i in r.chosen] == [old.key]:
        return None
    column = (
        r.frame[old.name]
        if old.name in r.frame.columns
        else _over(old.daily, r.frame.index)
    )
    if column is None:
        return None
    try:
        return bk.basket(
            column.to_frame(old.name), bk.DEFAULT, {old.name: old.clock}
        ).daily
    except bk.BasketError:
        return None


TELLS = 0.05  # a Sharpe ratio this far from the basket's is marked; a nearer one only says the gap


def _long(words: str) -> str:
    """Words a phone has no room for, where the line reads the same without them."""
    return f'<span class="bklong">{words}</span>'


def _without(r: Result) -> str:
    """The basket without each of its strategies in turn: which one carries it, and how sure that can be."""
    title = "<h3>去掉它以后</h3>"
    if len(r.chosen) < 2:
        return title + "<p>只勾了一条，没有可以拿掉的。</p>"
    names = [i.name for i in r.chosen]
    clocks = {i.name: i.clock for i in [*r.chosen, *r.pool]}
    replays = {i.name: _over(i.replay, r.frame.index) for i in r.chosen}
    replays = {n: daily for n, daily in replays.items() if daily is not None}
    hours = {**clocks, **dict.fromkeys(replays, "close")}
    whole = not _no(r.sold)
    rest = bk.without(r.frame[names], r.method, clocks)

    def score(b: bk.Basket) -> Tuple[float, float, float]:
        row = bk.numbers(b.daily.to_frame("it"), None, {"it": b.vol_times})
        return (
            float(row.at["it", "sharpe"]),
            float(row.at["it", "max_dd"]),
            2 * bk.sharpe_gap_error(r.held.daily, b.daily),
        )

    full, deep = (float(r.table.at["basket", k]) for k in ("sharpe", "max_dd"))
    left = {
        n: x if isinstance(x, bk.BasketError) else score(x) for n, x in rest.items()
    }
    # the Sharpe ratio without each in whole shares (a book with no replay on paper); NaN where it cannot be counted so
    sold: Dict[str, float] = {}
    for n in names:
        others = [x for x in names if x != n]
        sold[n] = math.nan
        if not whole:
            continue
        # nothing left has a replay: its number is the paper one
        if not any(x in replays for x in others):
            if not isinstance(left[n], bk.BasketError):
                sold[n] = left[n][0]
            continue
        try:
            sold[n] = _sold(
                r.frame[others],
                {x: replays[x] for x in others if x in replays},
                r.method,
                hours,
            )[1]
        except bk.BasketError:
            pass
    # how much lower the Sharpe ratio is without each, on the saved books and, where it can be counted, in whole shares
    paper = {
        n: round(full, 2) - round(x[0], 2)
        for n, x in left.items()
        if not isinstance(x, bk.BasketError)
    }
    shares = {
        n: round(r.sold, 2) - round(sold[n], 2) for n in paper if not _no(sold[n])
    }
    most = max([d for d in paper.values() if round(d, 2) >= TELLS], default=None)

    def mark(n: str) -> str:
        """夏普掉得最多 or 夏普反而更高; where whole shares are counted, only where both ways of counting say so."""
        other = shares.get(n)
        if whole and other is None:
            return ""
        if most is not None and abs(paper[n] - most) < 0.005:
            if not whole or (other > 0.005 and other > max(shares.values()) - 0.005):
                return '<small class="bkmost">夏普掉得最多</small>'
        if round(paper[n], 2) <= -TELLS and (not whole or other < -0.005):
            return '<small class="bkdrag">夏普反而更高</small>'
        return ""

    def against(x: float, error: float) -> str:
        gap = round(x, 2) - round(full, 2)
        said = (
            f"{_long('和现在')}一样"
            if abs(gap) < 0.005
            else f"{_long('比现在')}{'高' if gap > 0 else '低'} {abs(gap):.2f}"
        )
        return said if _no(error) else f'{said} <span class="bkpm">±{error:.2f}</span>'

    def deeper(x: float) -> str:
        gap = round(x * 100, 1) - round(deep * 100, 1)
        return (
            "一样深"
            if abs(gap) < 0.05
            else f"{'浅' if gap > 0 else '深'} {abs(gap):.1f} {_long('个')}点"
        )

    def on_paper(cell: str, books: Sequence[str]) -> str:
        unsaved = sum(n not in replays for n in books)
        note = f'<small class="bkpaper">{unsaved} 条<wbr>按纸面</small>'
        return cell + note * bool(unsaved)

    # said on the row where it is so: that column's volatility, and so its Sharpe ratio, is then not the days' own
    slow = ""
    paper_slow = abs(r.held.vol_times - 1) > 0.001
    sold_slow = abs(r.sold_times - 1) > 0.001 if whole else paper_slow
    if paper_slow or sold_slow:
        which = ""
        if paper_slow != sold_slow:
            which = "纸面的数：" if paper_slow else "整股那列："
        slow = f'<small class="bkslow">{which}波动用每月的相关算</small>'
    now = ["都留着（现在的篮子）" + slow, _two(full)]
    now += [on_paper(_two(r.sold), names)] if whole else []
    rows = [[*now, _pct(deep)]]
    for i in r.chosen:
        name = f"去掉{esc(i.short or i.name)}"
        # what cannot be held may not be read as a part to keep
        held = "" if i.held else "<small>这条只能比较</small>"
        x = left[i.name]
        if isinstance(x, bk.BasketError):
            rows.append(
                [
                    name + held,
                    f'<span class="bkwrap">{esc(x)}</span>',
                    *[""] * whole,
                    "",
                ]
            )
            continue
        sharpe, fall, error = x
        cells = [
            name + mark(i.name) + held,
            f"{_two(sharpe)}<small>{against(sharpe, error)}</small>",
        ]
        if whole:
            others = [n for n in names if n != i.name]
            said = _two(sold[i.name])
            if not any(n in replays for n in others):
                cells.append(said + "<small>都按纸面</small>")
            else:
                cells.append(said if _no(sold[i.name]) else on_paper(said, others))
        rows.append([*cells, f"{_pct(fall)}<small>{deeper(fall)}</small>"])
    head = ["拿掉哪一条", "夏普", *([f"夏普，{WHOLE}"] * whole), "最多跌多少"]
    told = f"差到 {TELLS} 才标出来"
    if whole:
        told = f"纸面上差到 {TELLS}、整股算法也这么说才标出来"
    said = (
        f"看哪一行的夏普掉得最多、哪一行反而更高（{told}）；小字是跟现在的篮子比，差比 ± 后面的数（两倍误差）小，就分不清是不是运气。"
        f"每一行都和现在的篮子用同样的日子（{r.held.daily.index[0]:%Y-%m-%d} 起）；真把一条勾掉，起止日子可能变，页面上的数就不一样。"
        "这些少一条的篮子没有记进「看过几个篮子」。"
    )
    return f"{title}<p>{said}</p>" + page._table(head, rows, 1, fit=True)


def _by_year(r: Result, old: Optional[pd.Series]) -> str:
    """Every calendar year beside 旧底仓, the losing years marked."""
    lines = {"basket": r.held.daily, **({} if old is None else {"old": old})}
    years = bk.yearly(pd.DataFrame(lines))
    days = r.held.daily.index
    named = {"basket": "篮子", "old": "旧底仓"}

    def cell(x: float) -> str:
        said = _gain(x)
        return f'<span class="bkneg">{said}</span>' if round(x, 3) < 0 else said

    rows = []
    for year, row in years.iterrows():
        part = []
        if year == days[0].year and days[0].month > 1:
            part.append(f"{days[0].month} 月起")
        if year == days[-1].year and days[-1].month < 12:
            part.append(f"到 {days[-1].month} 月")
        rows.append(
            [
                f"{year}" + f"<small>{'，'.join(part)}</small>" * bool(part),
                *(cell(row[k]) for k in lines),
            ]
        )
    lost = "，".join(f"{named[k]} {int((years[k].round(3) < 0).sum())} 年" for k in lines)
    look = "：看篮子亏的那几年，旧底仓是不是也亏" * (old is not None)
    said = f"标出底色的是亏钱的年份{look}。亏钱的年份：{lost}。"
    head = ["年份", "这个篮子", *(["旧底仓"] if old is not None else [])]
    return f"<h3>每一年</h3><p>{said}</p>" + page._table(head, rows, 1, fit=True)


def _points(shares: Sequence[float], total: float) -> List[float]:
    """``shares`` (percentage points) to one decimal so that they add up to ``total`` rounded to one decimal: the
    tenths left over go to those that lose most by the rounding."""
    scaled = [x * 10 for x in shares]
    out = [math.floor(x) for x in scaled]
    spare = int(round(total * 10)) - sum(out)
    for k in sorted(range(len(out)), key=lambda k: out[k] - scaled[k])[: max(spare, 0)]:
        out[k] += 1
    return [x / 10 for x in out]


def _falls(r: Result, old: Optional[pd.Series]) -> str:
    """The three deepest falls, and how many points of each came from each strategy."""
    title = "<h3>最深的三次下跌</h3>"
    falls = bk.deepest_falls(bk.parts(r.held), 3)
    if not falls:
        return title + "<p>这些年份里没有跌过。</p>"
    names = [i.name for i in r.chosen]
    points = [
        _points([float(f.shares[n]) * 100 for n in names], f.depth * 100) for f in falls
    ]

    def day(d: pd.Timestamp) -> str:
        said = f"{d:%Y-%m-%d}"
        return _long(said[:2]) + said[2:]  # without the century three falls fit a phone

    rows = [
        [
            "从高点开始跌",
            *(
                day(f.start) + "<small>已经在跌</small>" * f.from_the_first_day
                for f in falls
            ),
        ],
        ["跌到最低", *(day(f.bottom) for f in falls)],
        ["回到原高点", *(day(f.back) if f.back is not None else "还没回到" for f in falls)],
        ["篮子一共跌了", *(f"<b>{_pct(f.depth)}</b>" for f in falls)],
    ]
    for k, i in enumerate(r.chosen):
        cells = [_plain(f"{p[k]:+.1f}") + " 点" for p in points]
        rows.append([f'<span class="bkpart">{esc(i.short or i.name)}</span>', *cells])
    if old is not None:
        rows.append(
            [
                "只拿旧底仓",
                *(
                    _gain(float((1 + old[f.first : f.bottom]).prod() - 1))
                    for f in falls
                ),
            ]
        )
    head = ["", *["最深", "第二深", "第三深"][: len(falls)]]
    said = "缩进的几行是每条策略在这次下跌里占的点数（1 点 = 1 个百分点），竖着加起来就是篮子跌的幅度；看是哪一条拖下去的。"
    said += "最后一行是同一段时间只拿旧底仓会怎样。" * (old is not None)
    return f"{title}<p>{said}</p>" + page._table(head, rows, 1, fit=True)


def _joint(
    r: Result,
    old: Optional[pd.Series],
    stocks: Optional[pd.Series],
    bonds: Optional[pd.Series],
) -> str:
    """The months in which shares and Treasuries lost money together, and what the basket and 旧底仓 did in them."""
    title = "<h3>股票和国债一起跌的月份</h3>"
    days = r.held.daily.index
    if _covering(stocks, days) is None or _covering(bonds, days) is None:
        return title + "<p>读不到盖住这些年份的 SPY 或 IEF 数据，这一块算不了。</p>"
    # a month the funds did not yet (or no longer) trade is no month in which they held up
    days = days[
        (days >= max(stocks.index[0], bonds.index[0]))
        & (days <= min(stocks.index[-1], bonds.index[-1]))
    ]
    both = bk.both_fell(days, stocks, bonds)
    lines = {"basket": r.held.daily, **({} if old is None else {"old": old})}
    months = bk.monthly(pd.DataFrame(lines).loc[days]).loc[
        bk.whole_months(days, stocks.index)
    ]
    if not len(both):
        return title + f"<p>这些年份的 {len(months)} 个月里，没有股票和国债同时下跌的月份。</p>"
    inside, outside = months.loc[both], months.drop(both)
    rows = [
        ["这些月份里，平均每月", *(_gain(float(inside[k].mean())) for k in lines)],
        ["其中亏钱的", *(f"{int((inside[k] < 0).sum())} / {len(both)} 个月" for k in lines)],
        [
            "最差的一个月",
            *(
                f"{_gain(float(inside[k].min()))}<small>{inside[k].idxmin()}</small>"
                for k in lines
            ),
        ],
        ["其余月份里，平均每月", *(_gain(float(outside[k].mean())) for k in lines)],
    ]
    said = (
        "股票和国债一起跌的时候，分散最不管用：看篮子这时是不是照样亏" + "，亏得比旧底仓多还是少" * (old is not None) + "。"
        f"股票按 SPY、国债按 IEF（7 到 10 年期美国国债）的总回报算，一个月里两个都跌才算，头尾不满一个月的不算。这 {len(months)} 个月里有 {len(both)} 个。"
    )
    head = ["", "这个篮子", *(["旧底仓"] if old is not None else [])]
    return f"{title}<p>{said}</p>" + page._table(head, rows, 1, fit=True)


def _books_counted(r: Result, old: Optional[Item], line: Optional[pd.Series]) -> str:
    """What a fold's numbers are counted on: saved books, on paper but for those the run itself traded in whole shares."""
    books = list(r.chosen)
    if line is not None and old.key not in {i.key for i in books}:
        books.append(old)
    traded = [i for i in books if i.traded]
    how = (
        f"：{_call(*traded)}的账本来就按整股买卖" + "，其余按纸面" * (len(traded) < len(books))
        if traded
        else "（纸面）"
    )
    return "用的是存下来的账，和上面的图一样" + how


def _basis_of_closer(r: Result, old: Optional[Item], line: Optional[pd.Series]) -> str:
    """The small print at the head of the closer look: what it counts on, and what the lines beside it are."""
    first, last = r.span
    said = [f"下面都按 10% 波动、超过现金的部分算（{first} 到 {last}），{_books_counted(r, old, line)}。"]
    if not _no(r.sold) and len(r.chosen) > 1:
        unreplayed = [i for i in r.chosen if _over(i.replay, r.frame.index) is None]
        said.append(
            "「去掉它以后」另给一列按整股买卖的夏普"
            + (f"，里面{_call(*unreplayed)}没有回放，照纸面算" if unreplayed else "")
            + "。"
        )
    if line is not None:
        said.append(
            "旧底仓也按这个篮子的整段时间调到 10% 波动，所以换一个篮子，它的数会略有不同"
            + ("；它就是上面的现有池子" if [i.key for i in r.pool] == [old.key] else "")
            + "。"
        )
    return f"<p>{''.join(said)}</p>"


def _closer(
    r: Result,
    old: Optional[Item],
    stocks: Optional[pd.Series],
    bonds: Optional[pd.Series],
) -> str:
    """拆开看这个篮子: which strategy carries it, each year, the three deepest falls, and the months in which shares and
    bonds fell together. Closed until the reader opens it."""
    line = _old_line(r, old)
    return (
        _only_here(r)
        + _basis_of_closer(r, old, line)
        + _without(r)
        + _by_year(r, line)
        + _falls(r, line)
        + _joint(r, line, stocks, bonds)
    )


#: a FRED series of the lake
FRED = "data_lake/clean/fred/macro/global/native/series_id={}/part-000.parquet"
#: the broad dollar index, the VIX and NBER's recession months, as the lake holds them
DOLLAR, VIX, RECESSION = "DTWEXBGS", "VIXCLS", "USREC"
#: the old base book's own record is shown split here on the stormy days (G293)
SPLIT = pd.Timestamp("2009-09-01")
MARKET_SHOWN = "标普（10%波动）"
#: the line of a book whose holdings cannot be proven (G309)
NOT_SAVED = "持仓没有存下来，对不上，所以不写"
FUTURES_HELD = "期货合约，不按这几类分"
#: a book's proven holdings (alpha_research.portfolio.held), or None where its run saved none
Stood = Callable[[Item], Optional[hd.Held]]
#: how many books' holdings a desk keeps
PROOFS_KEPT = 24


def proven(reader: curves.Reader, item: Item) -> Optional[hd.Held]:
    """A book's holdings as its run saved them, with their proof (``held.held``, G309): they give its days back to 1e-9.
    None where the run names no file or it cannot be read."""
    if item.saved is None:
        return None
    try:
        bill = None
        if item.kind == "review":  # a replay's cash earns the bill rate
            days = pd.to_datetime(reader._parquet(item.saved).set_index("date").index)
            bill = reader.bills(days)
        return hd.held(item.saved, bill=bill, shown=item.daily, corrected=item.again)
    except (OSError, KeyError, ValueError):
        return None


def fred(
    reader: curves.Reader, series: str, by_release: bool = False
) -> Optional[pd.Series]:
    """A FRED series of the lake up to the last day the page reads, dated by the period it describes, or by the day it
    could first be read; None without it."""
    try:
        d = reader._parquet(reader.data.parent / FRED.format(series))
        when = pd.DatetimeIndex(pd.to_datetime(d["date"]))
        out = pd.Series(d["value"].astype(float).to_numpy(), when).dropna().sort_index()
    except (OSError, KeyError, ValueError):
        return None
    if by_release:
        out.index = pit.available_dates(series, out.index)
    out = out.loc[: bk.END]
    return out[~out.index.duplicated(keep="last")]


def _open_market(reader: curves.Reader) -> Optional[pd.Series]:
    """SPY's daily return above cash from one open to the next, the clock of a screen's book; None without it."""
    try:
        d = reader._parquet(reader.data.parent / SPY)
        bars = d.set_index(pd.to_datetime(d["session_date"])).sort_index()
        r = bt.open_to_open(bars)
        bills = reader.bills(r.index)
    except (OSError, KeyError, ValueError):
        return None
    return None if bills is None else (r - bills).dropna()


def _by_open(item: Item) -> bool:
    """A screen's book earns from one open to the next; a screen of futures settles at the close."""
    return item.clock == "open" and not item.futures


def _sp_beside(r: Result, reader: curves.Reader) -> Tuple[Optional[pd.Series], str]:
    """The S&P at the basket's 10% over the basket's days, on the basket's own clock, and what is said of it."""
    days = r.held.daily.index
    if all(_by_open(i) for i in r.chosen):
        mkt = _covering(_open_market(reader), days)
        if mkt is None:
            return None, ""
        line = _at_target(mkt.reindex(days).fillna(0.0).to_frame("x"))["x"]
        return line, "这些策略都按开盘到开盘记账，旁边的标普也按开盘算。"
    return (r.lines["market"] if "market" in r.lines else None), ""


def _held_words(held: Dict[str, Tuple[float, float]]) -> str:
    """What stood in a book, in plain words, as parts of the book's own money."""

    def said(side: int) -> List[str]:
        return [
            f"{name} {abs(x[side]):.0%}"
            for name, x in held.items()
            if abs(x[side]) >= 0.005
        ]

    long, short = said(0), said(1)
    if short:
        return "多：" + ("、".join(long) or "没有") + "；空：" + "、".join(short)
    spare = 1.0 - sum(x[0] for x in held.values())
    if spare >= 0.005:
        long.append(f"现金 {spare:.0%}")
    elif spare <= -0.005:
        long.append(f"借钱 {-spare:.0%}")
    return "、".join(long) or "现金 100%"


def _holding(
    stood: Stood,
    item: Item,
    days: pd.DatetimeIndex,
    before: bool = False,
    counted: bool = True,
) -> str:
    """A book's holdings over ``days``, the average of them; ``before``: what it held the day before them. ``counted``:
    number the days without a price (never where the days are those around a high VIX).
    """
    h = stood(item)
    if h is None or not h.proof:
        return NOT_SAVED
    if item.futures:
        return FUTURES_HELD
    have = h.weights.index
    mine = have[have.isin(days)]
    if not len(mine):
        return "—"
    if before:
        if days[0] not in have:  # the saved holdings begin after the stretch did
            return "那时还没有记录"
        first = h.around(mine).before
        return (
            "那时还没有持仓" if first is None else _held_words(bp.by_class(first.to_frame().T))
        )
    said = _held_words(bp.by_class(h.weights.loc[mine]))
    gap = h.without_a_price(mine)
    for k, v in gap.items():
        some = f"有 {v} 天" if counted else "有的日子"
        said += f"<small>{k} {some}没有价格，按 0 记</small>"
    return said


def _holders(r: Result, old: Optional[Item]) -> List[Tuple[str, Item]]:
    """The books whose holdings the block says: the ticked ones, and the old base book beside them."""
    books = [(i.short or i.name, i) for i in r.chosen]
    if old is not None and old.key not in {i.key for i in r.chosen}:
        books.append(("旧底仓（对照，不在篮子里）", old))
    return books


def _averages(
    r: Result,
    old: Optional[Item],
    stood: Stood,
    days: pd.DatetimeIndex,
    other: pd.DatetimeIndex,
    counted: bool = True,
) -> str:
    """What each book held on average through ``days`` and through ``other``, the basket's other days."""
    rows = [
        [esc(name)] + [_holding(stood, item, x, counted=counted) for x in (days, other)]
        for name, item in _holders(r, old)
    ]
    said = "<p>每条策略平均拿着什么（占它自己的钱，还没乘篮子给它的份额，也没调到 10% 波动；持仓要能算回它存下来的每日收益才写）：</p>"
    return said + page._table(["策略", "这些日子", "其余日子"], rows, stack=True)


def _paced(x: Optional[float]) -> str:
    """A year's pace with its sign; a dash where there are too few days to tell."""
    return "—" if x is None or x != x else _gain(x)


def _rough(x: Optional[float]) -> str:
    return "—" if x is None or x != x else f"{x:.1%}"


@dataclass(frozen=True)
class _Days:
    """The market's calendar and the two funds the crisis block reads, up to the last day the page reads."""

    calendar: pd.DatetimeIndex
    spy: pd.Series  # total return, close to close
    ief: pd.Series
    level: pd.Series  # SPY's total return index, what the falls are read from

    @staticmethod
    def of(reader: curves.Reader) -> Optional["_Days"]:
        spy, ief = (total_return(reader, t) for t in ("SPY", "IEF"))
        if spy is None or ief is None:
            return None
        spy, ief = spy.loc[: bk.END], ief.loc[: bk.END]
        return _Days(spy.index, spy, ief, (1.0 + spy.fillna(0.0)).cumprod())

    def over(
        self, daily: Optional[pd.Series], stretch: pd.DatetimeIndex
    ) -> Optional[float]:
        """The return of ``daily`` over a stretch of G309, or None where it does not cover all of it."""
        return None if daily is None else bt.result_in(daily, stretch, self.calendar)

    def before(self, stretch: pd.DatetimeIndex) -> pd.Timestamp:
        """The session before a stretch (the stretch's own first one where there is none before it)."""
        at = self.calendar.get_loc(stretch[0])
        return self.calendar[max(at - 1, 0)]


def _crisis(r: Result, old: Optional[Item], reader: curves.Reader, stood: Stood) -> str:
    """危机时期: the share-market falls, the months when shares, Treasuries and the dollar all lost, the stormy days and
    the recessions, and what the basket, 旧底仓 and the S&P at the same 10% did in them. The stretches are those of
    ``alpha_research.portfolio.bad_times`` (G309). A display, not a rule.
    """
    days = r.held.daily.index
    d = _Days.of(reader)
    if d is None or days[0] < d.calendar[0] or d.ief.index[0] > days[0]:
        return "<p>读不到盖住这些年份的 SPY 或 IEF 数据，这一栏算不了。</p>"
    lines = {"篮子": r.held.daily}
    line = _old_line(r, old)
    if line is not None:
        lines["旧底仓"] = line
    beside, clock_said = _sp_beside(r, reader)
    if beside is not None:
        lines[MARKET_SHOWN] = beside
    headline, falls = _share_falls(r, old, stood, d, lines)
    vix, dollar, flag = (
        fred(reader, VIX),
        fred(reader, DOLLAR, by_release=True),
        fred(reader, RECESSION),
    )
    head = (
        f"<p>下面都是回头看，什么也不因此通过或淘汰。几类时期按事先定好的规则从市场数据里算出来。{_books_counted(r, old, line)}。"
        f"篮子、旧底仓和调到 10% 波动的标普是超过现金的部分；标普本身和 IEF（7 到 10 年期美国国债）是总回报。{clock_said}</p>"
    )
    return (
        _only_here(r)
        + f"<p><b>{headline}</b></p>"
        + head
        + falls
        + _three_down(r, old, stood, d, lines, dollar)
        + _fearful(r, old, stood, d, lines, vix, market(reader))
        + _recessions(r, old, reader, stood, d, lines, flag)
    )


def _share_falls(
    r: Result,
    old: Optional[Item],
    stood: Stood,
    d: _Days,
    lines: Dict[str, pd.Series],
) -> Tuple[str, str]:
    """The headline of the block, and the falls of the share market: a table, and under it each fall opened."""
    title = "<h3>股灾</h3>"
    basket = r.held.daily
    days = basket.index
    falls = bt.crashes(d.level)
    seen = [x for x in falls if d.over(basket, x) is not None]
    rule = (
        "<p>规则：SPY（含分红）的收盘价比过去 252 个交易日的最高收盘价低 10% 或以上算一次；从那个高点算到又创出一年新高之前的最低收盘。"
        "天数是交易日。看篮子在股市大跌时跟着跌多少。" + _not_seen(falls, seen, d, days) + "</p>"
    )
    if not seen:
        return "篮子记录没有从头到尾盖住任何一次股灾。", title + rule
    parts = bk.parts(r.held)
    others = [k for k in lines if k != "篮子"]
    rows, opened = [], []
    better, worst = 0, None
    for x in seen:
        got = {k: d.over(v, x) for k, v in lines.items()}
        if got.get(MARKET_SHOWN) is not None:
            better += round(got["篮子"] * 100, 1) > round(got[MARKET_SHOWN] * 100, 1)
        if worst is None or got["篮子"] < worst[1]:
            worst = (x, got["篮子"])
        high = d.before(x)
        rows.append(
            [
                f"{high:%Y-%m-%d}<small>到 {x[-1]:%Y-%m-%d}</small>"
                + "<small>还没走完</small>" * bp.still_open(d.level, x),
                f"{len(x)}",
                _signed_or_dash(d.over(d.spy, x)),
                f"<b>{_gain(got['篮子'])}</b>",
                *(_signed_or_dash(got[k]) for k in others),
                _signed_or_dash(d.over(d.ief, x)),
            ]
        )
        opened.append(_one_fall(r, old, stood, parts, d, x, got["篮子"]))
    head = ["从", "天数", "标普本身", "篮子", *others, "美债（IEF）"]
    headline = _falls_headline(
        len(seen), better if MARKET_SHOWN in lines else None, d, *worst
    )
    said = (
        "<p>点开某一次，看每条策略占几点、开始时拿着什么。占几点是这条策略在这段时间里给篮子赚赔的钱（每天的盈亏按那天手里的钱算，"
        "所以竖着加起来正好是篮子的数；1 点 = 1 个百分点）。开始时持仓是高点那天收盘时拿着的，占这条策略自己的钱，"
        "还没乘篮子给它的份额，也没调到 10% 波动。</p>"
    )
    table = f'<div class="bkfalls">{page._table(head, rows, 1, stack=True)}</div>'  # on a phone two cells a line
    return headline, title + rule + table + said + "".join(opened)


def _signed_or_dash(x: Optional[float]) -> str:
    return "—" if x is None else _gain(x)


def _not_seen(
    falls: Sequence[pd.DatetimeIndex],
    seen: Sequence[pd.DatetimeIndex],
    d: _Days,
    days: pd.DatetimeIndex,
) -> str:
    """Which falls are not in the table, and why: the basket's record does not hold all of them."""
    said, earlier = [], 0
    for x in falls:
        if any(x.equals(y) for y in seen):
            continue
        high = f"{d.before(x):%Y-%m-%d}"
        if x[-1] < days[0]:
            earlier += 1
        elif x[0] <= days[-1] < x[-1]:
            said.append(
                f"{high} 起的那次没有算：低点在 {x[-1]:%Y-%m-%d}，篮子记录到 {days[-1]:%Y-%m-%d} 为止。"
            )
        elif x[0] < days[0]:
            said.append(f"{high} 起的那次没有算：篮子记录从 {days[0]:%Y-%m-%d} 才开始。")
        elif x[0] > days[-1]:
            said.append(f"{high} 起的那次在篮子记录（到 {days[-1]:%Y-%m-%d}）之后，没有算。")
        else:
            said.append(f"{high} 起的那次篮子记录不完整，没有算。")
    if earlier:
        said.insert(0, f"更早的 {earlier} 次篮子还没有记录，没有算。")
    return "".join(said)


def _falls_headline(
    n: int, better: Optional[int], d: _Days, x: pd.DatetimeIndex, got: float
) -> str:
    """One sentence out of the numbers: how many falls, in how many the basket did better than the S&P at the same
    volatility, and its worst one."""
    said = f"{n} 次股灾"
    if better is not None:
        said += f"里有 {better} 次比同样波动的标普好"
    high = d.before(x)
    when = f"{high.year} 年 {high.month} 月起的那次"
    if got < 0:
        return said + f"；最差是 {when}，{len(x)} 个交易日亏 {abs(got):.1%}。"
    return said + f"；每一次都没亏（赚得最少的是 {when}，{_gain(got)}）。"


def _one_fall(
    r: Result,
    old: Optional[Item],
    stood: Stood,
    parts: pd.DataFrame,
    d: _Days,
    x: pd.DatetimeIndex,
    got: float,
) -> str:
    """One fall opened: what each strategy made of the basket's figure, and what it held going in."""
    money = bk.money_weighted(parts.loc[bt.days_of(parts.index, x, d.calendar)])
    names = [i.name for i in r.chosen]
    points = dict(
        zip(names, _points([float(money[n]) * 100 for n in names], got * 100))
    )
    rows = []
    for name, item in _holders(r, old):
        mine = (
            _plain(f"{points[item.name]:+.1f}") + " 点" if item.name in points else "—"
        )
        rows.append([esc(name), _holding(stood, item, x, before=True), mine])
    high = d.before(x)
    return (
        f'<details data-k="bk-fall-{high:%Y%m%d}"><summary>{high:%Y-%m-%d} 起的这一次</summary>'
        f'<div class="bkbody">{page._table(["策略", "开始时持仓", "占几点"], rows, 2, stack=True)}</div></details>'
    )


def _three_down(
    r: Result,
    old: Optional[Item],
    stood: Stood,
    d: _Days,
    lines: Dict[str, pd.Series],
    dollar: Optional[pd.Series],
) -> str:
    """The months in which shares, Treasuries and the dollar all lost, and what the books did and held in them."""
    title = "<h3>股、债、美元一起跌的月份</h3>"
    if dollar is None or dollar.empty:
        return title + "<p>读不到美元指数（DTWEXBGS），这一段算不了。</p>"
    days = r.held.daily.index
    level = (1.0 + d.ief.fillna(0.0)).cumprod()
    months = [
        m
        for m in bt.months_all_down(
            [d.level, level, dollar], d.calendar, through=bk.END
        )
        if d.over(r.held.daily, m) is not None
    ]
    whole = bk.whole_months(days, d.calendar)
    later = f"美元指数从 {dollar.index[0]:%Y 年}起才有。" if dollar.index[0] > days[0] else ""
    two = len(bk.both_fell(days, d.spy, d.ief))
    said = (
        f"这 {len(whole)} 个整月里，股、债、美元一起跌的有 {len(months)} 个（股票按 SPY、国债按 IEF 的总回报；美元按广义美元指数，"
        "按它公布的日子记，月末比上月末；三个都跌才算）。"
        f"「拆开看这个篮子」里股票和国债一起跌的月份是 {two} 个，这里是其中美元也跌的。三个一起跌时分散最不管用，看篮子亏不亏。{later}"
    )
    if not months:
        return title + f"<p>{said}</p>"
    got = {k: [d.over(v, m) for m in months] for k, v in lines.items()}
    got = {k: [x for x in v if x is not None] for k, v in got.items()}
    rows = [
        [
            "这些月份里亏钱的",
            *(f"{sum(x < 0 for x in v)} / {len(v)} 个月" for v in got.values()),
        ],
        ["平均每月", *(_signed_or_dash(np.mean(v) if v else None) for v in got.values())],
    ]
    inside = pd.DatetimeIndex(sorted(set().union(*(set(m) for m in months))))
    return (
        f"{title}<p>{said}</p>"
        + page._table(["", *got], rows, 1, fit=True)
        + _averages(r, old, stood, days.intersection(inside), days.difference(inside))
    )


def _about_share(part: int, whole: int) -> str:
    """A share in whole tenths, in words. The storm share is written no finer than this: exact day counts beside a
    book's number of days would give away a VIX date."""
    tenths = (20 * part + whole) // (2 * whole)  # halves go up, on whole numbers
    if tenths < 1:
        return "不到半成"
    return "几乎全部" if tenths >= 10 else f"约{'一两三四五六七八九'[tenths - 1]}成"


def _fearful(
    r: Result,
    old: Optional[Item],
    stood: Stood,
    d: _Days,
    lines: Dict[str, pd.Series],
    vix: Optional[pd.Series],
    mkt: Optional[pd.Series],
) -> str:
    """The stormy stretches (VIX above 25 and ten sessions either side): a year's pace and volatility in and out."""
    title = "<h3>恐慌指数高过 25 的日子，前后各 10 个交易日</h3>"
    days = r.held.daily.index
    if vix is None or vix.empty or vix.index[0] > days[0]:
        return title + "<p>读不到盖住这些年份的 VIX，这一段算不了。</p>"
    storms = bt.storms(vix, d.calendar)
    inside, outside, part = bt.inside_outside(days, storms, d.calendar)
    if not len(inside) or not len(outside):
        return title + "<p>这些年份里的日子分不成两半。</p>"
    paced, rough = [], []
    for name, daily in lines.items():
        here = bp.yearly(daily.reindex(inside).fillna(0.0))
        there = bp.yearly(daily.reindex(outside).fillna(0.0))
        paced.append([name, _paced(here[0]), _paced(there[0])])
        rough.append([name, _rough(here[1]), _rough(there[1])])
    partly = "篮子记录只盖住一部分的段，两边都不算。" if part else ""
    said = (
        f"VIX（美股恐慌指数）高过 25 的日子和它前后各 10 个交易日，连在一起算一段；这些段占篮子记录天数的{_about_share(len(inside), len(days))}。{partly}"
        "下面比这些日子和其余日子：“一年的速度”是平均一天的收益乘 252，波动是按天起伏换成一年。看篮子在怕的时候赚得多不多、晃得凶不凶。"
    )
    return (
        f"{title}<p>{said}</p>"
        + page._table(["一年的速度", "这些日子", "其余日子"], paced, 1, fit=True)
        + page._table(["波动", "这些日子", "其余日子"], rough, 1, fit=True)
        + _averages(r, old, stood, inside, outside, counted=False)
        + _old_split(old, d, storms, mkt)
    )


def _old_split(
    old: Optional[Item],
    d: _Days,
    storms: Sequence[pd.DatetimeIndex],
    mkt: Optional[pd.Series],
) -> str:
    """The old base book over its whole record, sized after the fact, before and after :data:`SPLIT`; beside it the S&P
    at the same volatility over the same days."""
    if old is None:
        return ""
    record = old.daily.loc[: bk.END]
    if not len(record) or not (record.index[0] < SPLIT <= record.index[-1]):
        return ""
    sized = {"旧底仓": _at_target(record.to_frame("x"))["x"]}
    if mkt is not None:
        beside = mkt.reindex(record.index).fillna(0.0).to_frame("x")
        sized[MARKET_SHOWN] = _at_target(beside)["x"]
    days = sized["旧底仓"].index
    inside, outside, _ = bt.inside_outside(days, storms, d.calendar)
    rows = []
    for label, lo, hi in (
        (f"{days[0]:%Y-%m} 到 {SPLIT - pd.Timedelta(days=1):%Y-%m}", days[0], SPLIT),
        (f"{SPLIT:%Y-%m} 到 {days[-1]:%Y-%m}", SPLIT, days[-1] + pd.Timedelta(days=1)),
    ):
        for name, daily in sized.items():
            here, there = (
                bp.yearly(daily.reindex(x[(x >= lo) & (x < hi)]))[0]
                for x in (inside, outside)
            )
            rows.append([f"{name}<small>{label}</small>", _paced(here), _paced(there)])
    said = (
        "<p>旧底仓按它自己的整段记录看（事后调到 10% 波动），旁边是同一批日子的标普（同样办法调到 10%），"
        "同样一年的速度，分开 2009 年 9 月前后：</p>"
    )
    return said + page._table(["", "这些日子", "其余日子"], rows, 1, fit=True)


def _recessions(
    r: Result,
    old: Optional[Item],
    reader: curves.Reader,
    stood: Stood,
    d: _Days,
    lines: Dict[str, pd.Series],
    flag: Optional[pd.Series],
) -> str:
    """NBER's recessions, whole-stretch totals. One the basket does not cover is shown from the strategies' own records,
    sized after the fact."""
    title = "<h3>经济衰退</h3>"
    if flag is None or flag.empty:
        return title + "<p>读不到 NBER 的衰退月份，这一段算不了。</p>"
    days = r.held.daily.index
    first_of_all = min(i.daily.index[0] for _, i in _holders(r, old))
    by_close, by_open = market(reader), _open_market(reader)
    blocks = []
    for x in bt.recessions(flag, d.calendar):
        if x[-1] < first_of_all:
            continue
        name = f"<b>{x[0]:%Y-%m} 到 {x[-1]:%Y-%m}</b>"
        ends = [["标普本身", _signed_or_dash(d.over(d.spy, x))]]
        if d.over(d.ief, x) is not None:
            ends.append(["美债（IEF）", _gain(d.over(d.ief, x))])
        if d.over(r.held.daily, x) is not None:
            rows = [[k, _signed_or_dash(d.over(v, x))] for k, v in lines.items()]
            inside = days.intersection(x)
            blocks.append(
                f"<p>{name}</p>"
                + page._table(["", "这一段一共"], rows + ends, 1, fit=True)
                + _averages(r, old, stood, inside, days.difference(inside))
            )
            continue
        rows = []
        for label, i in _holders(r, old):
            record = i.daily.loc[: bk.END]
            got = d.over(_at_target(record.to_frame("x"))["x"], x)
            if got is None:
                continue
            sp = by_open if _by_open(i) else by_close
            beside = None
            if sp is not None:
                k = _sizing(sp.loc[sp.index.intersection(record.index)])
                beside = d.over(sp * k, x)
            rows.append([esc(label), _gain(got), _signed_or_dash(beside)])
        said = f"<p>{name}：篮子的记录从 {days[0]:%Y-%m} 到 {days[-1]:%Y-%m}，盖不住这一段。"
        if not rows:
            blocks.append(said + "里面的策略和旧底仓也没有一条有完整记录。</p>")
            continue
        said += "下面是记录够长的那几条自己，各按自己的整段记录事后调到 10% 波动；标普用和它一样的记账时间，也调到 10%。</p>"
        blocks.append(
            said
            + page._table(["", "这一段一共", "同期标普（10%波动）"], rows, 1, fit=True)
            + f"<p>同一段里，标普本身 {ends[0][1]}{''.join(f'，美债（IEF）{v}' for _, v in ends[1:])}。</p>"
        )
    head = (
        "<p>NBER 认定的衰退月份要很久以后才公布，这里只用来回头看。衰退从经济见顶的下一个月算到谷底那个月，整段一共，不换算成一年。"
        "看整段里篮子和旁边几条各赚赔多少。</p>"
    )
    apart = "".join(f'<div class="bkrec">{b}</div>' for b in blocks)
    return title + head + (apart or "<p>这些年份里没有碰到衰退。</p>")


def _sizing(daily: pd.Series) -> float:
    """The one number that brings ``daily`` to the page's target volatility, over its own days."""
    from knowledge.shared.book_chart import to_volatility

    return float(to_volatility(daily.to_frame("x"), bk.TARGET)[1]["x"])


def _numbers(r: Result, chart_table: str, links: page.Links) -> str:
    """Every number of the basket, as tables. How they are made stands in :func:`_how`."""
    out = _only_here(r)
    out += "<h3>篮子、现有池子和标普 500</h3>" + _side_by_side(r)
    out += "<h3>每条占多少，自己怎么样</h3>" + _each(r, links)
    if r.added:
        out += '<h3>新勾的，放进池子会怎样</h3><div class="bkgrid">'
        out += "".join(_newcomer(i, a, real, "池子", r.span) for i, a, real in r.added)
        out += "</div>"
    if len(r.chosen) > 1:
        out += "<h3>两两一起动吗</h3>" + _together(r)
    out += chart_table
    if r.beside:
        out += page._fold(
            "bk-base",
            f"不和池子比，改和现在的底仓（{BASE[0]} {BASE[1]}）比",
            '<div class="bkgrid">'
            + "".join(_newcomer(i, a, real, "底仓", r.span) for i, a, real in r.beside)
            + "</div>",
        )
    return out


def _method(asked: Dict[str, List[str]]) -> str:
    """The way of sizing an address names, or the default."""
    method = (asked.get("w") or [bk.DEFAULT])[0]
    method = bk.RENAMED.get(method, method)
    return method if method in bk.WEIGHTINGS else bk.DEFAULT


def _foot(numbers: str, how: str = "", deeper: bool = False) -> str:
    """The closed blocks at the end of the page: the closer look (computed when it is opened, :meth:`Desk._deep`), every
    number (with the kept baskets), and how they come about."""
    out = (
        '<details class="bkall" data-k="bk-deep"><summary>拆开看这个篮子</summary>'
        '<div class="bkbody">打开这一栏时才算。</div></details>'
        '<details class="bkall" data-k="bk-crisis"><summary>危机时期</summary>'
        '<div class="bkbody">打开这一栏时才算。</div></details>'
    ) * deeper
    out += (
        '<details class="bkall" data-k="bk-all"><summary>全部数字</summary>'
        f'<div class="bkbody">{numbers}</div></details>'
    )
    if how:
        out += (
            '<details class="bkall bkwhat" data-k="bk-how"><summary>这些数怎么来的</summary>'
            f'<div class="bkbody">{how}</div></details>'
        )
    return out


# ----------------------------------------------------------------------------- how the numbers come about
def _how(r: Result, looked: int, base: str) -> str:
    """Every explanation of the page, once."""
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
    first_ym, last_ym = (f"{d[:4]} 年 {int(d[5:7])} 月" for d in first)
    wait = "三年" if bk.WINDOW == 36 else f" {bk.WINDOW} 个月"
    paper = _speaks(r)[1]
    basis = [_basis(i, a, real, len(r.added) > 1) for i, a, real in r.added]
    mine = [
        f"前{wait}用来量波动，所以从 {first_ym}开始算；到 {last_ym}，{r.months} 个月，样本内。"
        "图上每条线都调到一年 10% 波动，冒的险一样，越陡越好。",
        (
            "上面三条横轨：橙线是现有池子（同样调到一年 10% 波动），往右是更好；一个点是夏普 0.1、最深回撤 2.5 个点、"
            "股市大跌时 1 个点；蓝点里是箭头时，实际超出了这条尺子。"
        )
        * bool(r.pool and not r.itself),
        *basis,
        f"上面那个夏普是按小账户实际买卖算的（两个里取低的），纸面 {_two(paper)}。" if paper is not None else "",
    ]
    parts = [
        (
            "先说清楚",
            f"全部是样本内的数，只看 {first[0]} 到 {first[1]}，用来挑和比，不能证明以后也这样。"
            f"再往前的 {bk.WINDOW} 个月只用来定大小，不算进成绩。",
            "本页自己不重跑，也不接长：用的是每条策略跑完时存下来的每日收益（改过旧错的那几条，用改正后重跑存下的那份）；"
            "2025-09-30 以后的数一律不用。"
            "卡片自己的页面用的是那本账自己的全部年份，所以同一个数两边会不一样，可能高也可能低。",
            "每张卡片只摆它封面上那次运行存下来的账。标了“只在本机看”的不能外传；没标的，也不等于可以外传。",
        ),
        (
            "每条放多大：风险平分",
            f"每个月末：每条按它自己过去 {bk.WINDOW} 个月的起伏调到一样大，平分；几条一起的起伏按这之前所有月份的相关估"
            "（往 0 收过，Ledoit-Wolf），整个篮子调到一年 10%。下个月一直拿这个大小。只用当时知道的数，没有试别的窗口。"
            "下面表里每条策略“它自己”的数，也按这个办法定大小。",
            "算上相关性（勾三条以上才有）：常常一起涨跌的几条，合起来占一份（风险平价）。",
            "只有两条时，算不算相关性结果一样：两条各担一半风险。" * (len(r.chosen) == 2),
            "事后定大小：同样的办法，可是整段年份一次看全再定大小。只拿来对照，不当答案。"
            + TRIED
            + "几条策略之间调仓的成本没有算（每条自己的交易成本已经扣掉）。",
            "放大：和存下来的那本账比，要拿几倍的仓位；那本账里面用的杠杆没算进来。借钱只按国库券利率算，实际会更贵。"
            + "旧底仓（M-010）平均约一半本来就是国库券和现金，真正要借的没有那么多。"
            * any(i.key == "M-010" for i in r.chosen),
        ),
        (
            "值不值得加",
            "把它每月的收益对现有池子每月的收益做回归，跟着池子动的部分扣掉，剩下的就是它多给的。一年多少，加减两倍误差"
            "（Newey-West）：t 高过 1.65 看得出有帮助，低过 −1.65 看得出有害，中间看不出来。",
            "及格线 = 它和池子的相关 × 池子每份风险赚的。它自己高过这条线，放一小份进去池子才会变好；"
            "和池子越不一起动，及格线越低。放一小份：两边先调到一样大，再放一成它、九成池子。",
            "出处：Benhamou 和 Guez（2018，arXiv:1807.09864）命题 3。这是这个页面的说法，不是通过与否的标准；进不进池子还是你定。",
        ),
        (
            f"纸面和{WHOLE}",
            f"纸面：目标比例乘每日收益，扣掉估计的成本。{WHOLE}：跑完以后把同一套目标交给一个小账户再走一遍，只买整股，第二天开盘成交，"
            f"付 IBKR 每单的手续费和滑点，研究里叫逐股回放。{lots}",
            "回答那一句按两个数里差的那个。上面的曲线和表，用的都是存下来的收益，没有换成回放；"
            "三个勾和“没通过，但能帮池子分散”那一组，有回放的就用回放，不管高低。",
            f"{_call(*none)}没有能用的回放，只有纸面的数：小账户真去买卖会差多少，看不出来。" if none else "",
            f"{_call(*banded)}的纸面账只调到不交易区间的边上：目标已经是 0 的基金也各留一点，几十只加起来可以占到持仓的四分之一。回放会卖干净，"
            "所以两个数的差别不只来自手续费和整股。"
            if banded
            else "",
        ),
        (
            "一起动吗",
            "相关：+1 是同涨同跌，0 是各走各的，-1 是正好相反。表里红色一起动，蓝色反着动，颜色越深越强。95% 的范围用 Fisher z 的公式算，没有模拟，也没有重抽。",
            "每条策略下面三条里的“一起动”，用两本账全部共同月份的收益算（有整股回放的那本用回放，不管大小）；这里的表从定得出大小的那个月算起，数会差一点。",
            "大跌的月份先看一起亏了几个月：平时各走各的、大跌时一起亏，等于没有分散。只挑这些月份，相关本来就会变小；两条月月都亏，相关也可以是负的。",
            "去掉大盘：两边都先减去跟着标普动的那部分，再算相关。相关按月算，因为检验的账从开盘记到开盘，总评审和回放的账从收盘记到收盘，"
            "同一天只重叠一部分，按天算会偏向 0。",
        ),
        (
            "每个数是什么",
            "每份风险赚多少：每冒一份险，比现金多赚几份，也叫夏普。",
            "最多跌多少：超过现金的部分，从前面的最高点往下掉得最深的一次，也叫最大回撤。",
            "t：扣掉池子后一年多给的，是它标准误差的几倍；越大越不像运气。",
            "一份账：一条策略按一种做法跑出来的一串每日收益。",
            "股市大跌时：标普 500 跌得最多的那十分之一月份"
            + (f"（这里是 {r.bad_months} 个月）" if r.bad_months else "")
            + "里，平均每月赚赔多少。",
            f"贝塔：标普涨跌 1%，它平均跟着涨跌百分之几{'' if beta == '—' else f'，{beta} 就是 {beta}%'}。标普自己调到 10% 波动后仓位不满，所以不是 1；"
            "第二个贝塔同样按月算，只是对着调到 10% 波动的标普，所以标普自己就是 1。",
        ),
        (
            "减掉现金",
            "占本金的账都减掉全部的国库券利率。检验存下的横截面多空和期货的账不占本金，也没算利息，不用减。第 4 套规则起的检验自己就扣十成；"
            "更早记录的检验一年只扣了七成（每个交易日按 360 天算），剩下的三成这里补扣，所以那些只做多的账比检验报告里的低一点；"
            "补不上的，会在答案下面点名。总评审的账带着现金的利息，扣的本来就是十成。",
            "每条自己的交易成本已经扣掉。每本账从第一次有持仓的那天算起，前面空着的日子不算。",
        ),
        (
            "别处的数为什么不同",
            f"{study}那页的夏普按每月的收益算，这里按每天的：同一个{'池子' if 'pool' in r.lines else '篮子'}、同样的年份，按月是 {month}，这里是 {here}。"
            "涨跌隔几天就互相抵消的，按月看高一些；一连几天同方向的，正好相反。那页的“底仓”是旧底仓（M-010），“一成风险”就是这里的“放一小份”。",
            "改图的起点，图和它的表从那天重算，波动也重新调到 10%；页面上别的数不变。"
            + "这里的几本账收在不同的时刻，改了起点以后是近似，每份风险赚的可能差 0.05。"
            * any(x != 1 for x in r.times.values()),
            _by_day(r),
            "每个数各自四舍五入，所以两个数相减，末位可能差 1。",
        ),
        ("看过几个篮子", _count_said(looked)),
    ]
    body = "".join(
        f"<section><h3>{head}</h3>"
        + "".join(f"<p>{x}</p>" for x in said if x)
        + "</section>"
        for head, *said in parts
    )
    own = "".join(f"<p>{x}</p>" for x in mine if x) + _aside(r)
    return f'<h3>这些数怎么来的</h3><div class="bkhow"><section><h3>这一次的数</h3>{own}</section>{body}</div>'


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


def _count_said(looked: int) -> str:
    if not looked:
        return "还没有看过别的篮子。"
    return (
        f"到现在看过 {looked} 个不同的篮子（清单里每条下面的那一行各算看过一个；同样几条换一种分法也算另一个，只有两条时两种分法一样）。"
        "看得越多，最好的那个越可能只是运气；哪个篮子要写成卡片，这个数要算进它的试验次数。"
    )


# ----------------------------------------------------------------------------- the list file
Basket = Tuple[FrozenSet[str], str]  # the strategies' keys and the weighting


def _same(look: FrozenSet[str], method: str) -> Basket:
    """The basket a look counts as. With two strategies the two ways give the same, so they are one basket."""
    halves = len(look) == 2 and method == "equal_risk"
    return look, bk.DEFAULT if halves else method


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


def _gone_html(gone: Sequence[str], cards: Sequence[Card]) -> str:
    """The strategies an address names and the result leaves out, each with the reason and the way back."""
    there = {c.card: c for c in cards if c.card}
    said = []
    for key in gone:
        card, _, form = key.partition(".")
        c = there.get(card)
        why = "不在货架上"
        if c and c.fault:
            why = c.fault
        elif c:  # a card that became a candidate shows the book of its review
            why = c.problem or f"现在用的是另一本账，请在“{TIERS[c.tier]}”里重新勾"
        name = card + {"long": " 只做多", "ls": " 多空"}.get(form, form and f".{form}")
        said.append(f"{esc(name)}（{esc(why)}）")
    return f'<p class="bkwarn">没有算进来：{"；".join(said)}。</p>'


def _figure(x: Any) -> bool:
    """A number, or nothing. An empty word is neither, and the table could not print it."""
    return x is None or (isinstance(x, (int, float)) and not isinstance(x, bool))


def _readable(x: Any) -> bool:
    """Whether a line of the file holds what the page reads from it: a hand edit must not take the page down."""
    if not isinstance(x, dict) or x.get("do") not in ACTIONS:
        return False
    keys, names = x.get("s"), x.get("names") or []
    books = [x.get(k) or {} for k in ("basket", "pool")]
    said = x.get("curves") or {}
    if not isinstance(said, dict) or not all(isinstance(k, str) for k in said.values()):
        return False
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


def _old_way(x: dict) -> str:
    """What is said of a basket that was kept under an earlier rule; '' for one kept under this one."""
    was = bk.OLD.get(x.get("was") or "")
    if was:
        return f"旧办法：{was}"
    return "" if x.get("rule") == RULE else "旧办法：整段年份定大小"


def _kept_html(
    kept: Dict[Basket, dict], lost: int, base: str, there: Dict[str, Item]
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
        way = _old_way(x) or way
        sharpe, whole = mine.get("sharpe"), x.get("sold")
        shown = _two(sharpe)
        if not _no(whole) and not _no(sharpe) and round(whole, 2) < round(sharpe, 2):
            shown = f"{_two(whole)}<small>纸面 {_two(sharpe)}</small>"
        rows.append(
            [
                f'<a href="{esc(base + _address(x["s"], x["w"], bool(x.get("all"))))}">{"、".join(esc(n) for n in names)}</a>'
                f'<small>{esc(str(x.get("at", ""))[:10])} 存，{esc(way)}，{esc(years)}</small>'
                + '<small class="bkstale">存的时候用的是旧曲线</small>' * _new_curve(x, there)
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
        body += f'<p class="bkwarn">存篮子的文件里有 {lost} 行读不出来，没有算进来。</p>'
    said = "存下来只是方便以后再看，不会改策略池。" if rows else "还没有存过。存下来只是方便以后再看，不会改策略池。"
    return f'<div class="bkkept" id="rh-bkkept"><h3>存下的篮子</h3>{body}<p>{said}</p></div>'


def _actions(button: str, looked: int, saved: int = 0, held: bool = False) -> str:
    """Under the answer's column: keep this basket, whether it is kept, and how many are; from the sixth basket looked at on,
    how many have been.
    """
    many = f"<span>到现在看过 {looked} 个不同的篮子：看得越多，最好的那个越可能只是运气。</span>" * (looked >= 6)
    state = '<span class="bkunsaved">还没存</span>' * (not held)
    back = f'<a class="bkkeptlink" href="#rh-bkkept">已存 {saved} 个</a>' * (saved > 0)
    return (
        f'<div class="bkacts">{button}{state}{back}<span>可以存很多个，互不顶掉</span>{many}</div>'
    )


def _marked(
    shown: str, look: FrozenSet[str], method: str, private: bool = False
) -> str:
    """The results, with the basket the browser reports as looked at. With a book in it whose numbers may not leave this
    computer, :data:`PRIVATE` stands under the chart and on each heading of the closed blocks too, so that a picture of
    any one part of the page says so."""
    said = json.dumps({"s": sorted(look), "w": method}) if look else ""
    return (
        '<div class="bkres'
        + (f' bkpriv" style="--private: \'{PRIVATE}\'"' if private else '"')
        + (f' data-look="{esc(said)}"' if look else "")
        + f">{shown}</div>"
    )


#: the chart library, a file of its own that the browser keeps (server.py)
PLOTLY_URL = f"/assets/plotly-{get_plotlyjs_version()}.min.js"


def _stamp(items: Iterable[Item], mkt: Optional[pd.Series]) -> tuple:
    """What the answers are worked out from: the curves themselves, so that a study run again shows at once."""

    def one(s: Optional[pd.Series]) -> tuple:
        return (
            ()
            if s is None or not len(s)
            else (len(s), s.index[0], s.index[-1], float(s.sum()))
        )

    books = [
        x for i in items for x in (i, i.plain) if x is not None
    ]  # and the books without a gate
    return (one(mkt), *((i.key, i.clock, one(i.daily), one(i.replay)) for i in books))


@lru_cache(maxsize=1)
def plotly_library() -> bytes:
    return get_plotlyjs().encode()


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
        # the basket last shown, for the closer look that is asked for after it
        self._last: Tuple[tuple, Any] = ((), None)
        # the holdings of books already looked at under 危机时期: working one out takes a second or two
        self._proofs: Dict[tuple, Optional[hd.Held]] = {}
        self._days: Tuple[str, Dict[str, Dict[str, pd.DataFrame]]] = (
            "",
            {},
        )  # corrected curves, by commit
        self._limit: Tuple[str, Optional[float]] = ("", None)
        # each strategy against the pool, kept while the curves are the same
        self._memo: Tuple[tuple, Memo] = ((), {})

    def _answers(self, cards: Sequence[Card], mkt: Optional[pd.Series]) -> Memo:
        stamp = _stamp([i for c in cards for i in c.items], mkt)
        with self._lock:
            if self._memo[0] != stamp:
                self._memo = (stamp, {})
            return self._memo[1]

    # ------------------------------------------------------------------ sources
    def cards(self, v: state.View) -> List[Card]:
        if self._base[0] != v.repo.sha:
            try:
                daily = curves.series(lambda p: self.blob(v.repo, p), BASE[2]).dropna()
            except (OSError, ValueError):
                daily = None
            self._base = (v.repo.sha, daily)
        faults = known_faults(self.blob(v.repo, FAULTS)) or {}
        if self._days[0] != v.repo.sha:
            blob = lambda p: self.blob(v.repo, p)  # noqa: E731
            self._days = (
                v.repo.sha,
                {
                    run: corrected_days(blob, f["corrected"])
                    for run, f in faults.items()
                },
            )
        for run, f in faults.items():
            f["days"] = self._days[1].get(run, {})
        return shelf(v, self.reader, self._base[1], faults)

    def limit(self, v: state.View) -> Optional[float]:
        """How closely two of the pool's members may move together (``gates.candidate_to_paper.max_abs_correlation``), as
        the pages' commit holds it; None where it cannot be read. Read, never typed here and never changed.
        """
        if self._limit[0] != v.repo.sha:
            try:
                raw = yaml.safe_load(self.blob(v.repo, CONFIG))
                said: Optional[float] = FactoryConfig(raw=raw).max_abs_correlation()
            except (yaml.YAMLError, FactoryConfigError, TypeError, ValueError):
                said = None
            self._limit = (v.repo.sha, said)
        return self._limit[1]

    def lines(self) -> Tuple[List[dict], int]:
        """The file's lines, and how many of them could not be read. A weighting no longer offered is read as the default;
        ``was`` keeps its old key."""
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
                was = x["w"] if x["w"] in bk.RENAMED else ""
                out.append({**x, "w": bk.RENAMED.get(x["w"], x["w"]), "was": was})
            else:
                lost += 1
        return out, lost

    def _work(
        self,
        cards: Sequence[Card],
        chosen: Sequence[Item],
        method: str,
        mkt: Optional[pd.Series],
        memo: Memo,
    ) -> Result:
        items = [i for c in cards for i in c.items]
        r = work(
            chosen,
            [i for i in items if i.tier == "pool"],
            next((i for i in items if i.key == BASE[0]), None),
            mkt,
            method,
            memo,
        )
        lost = [c for c in cards if c.tier == "pool" and not c.items]
        if lost:
            said = "；".join(
                f"{c.card or c.title}（{c.fault or '读不出它的曲线'}）" for c in lost
            )
            r.notes.append(f"池子里的 {said}，没有算进池子")
        unpaid = [
            i.name
            for i in {i.key: i for i in [*r.chosen, *r.pool]}.values()
            if i.unpaid
        ]
        if unpaid:
            r.notes.append(
                f"{'、'.join(unpaid)}：第 4 套规则以前的检验只扣了七成的国库券利率，剩下的三成补不上（中间文件不全），它的夏普会偏高一点"
            )
        return r

    # ------------------------------------------------------------------ the closer look
    def _asked(
        self,
        cards: Sequence[Card],
        chosen: Sequence[Item],
        method: str,
        mkt: Optional[pd.Series],
    ) -> tuple:
        return (
            _stamp([i for c in cards for i in c.items], mkt),
            tuple(i.key for i in chosen),
            method,
        )

    def _deep(self, cards: Sequence[Card], asked: Dict[str, List[str]]) -> str:
        """What stands under 拆开看这个篮子, for the basket an address names. A read."""

        def draw(r: Result, old: Optional[Item]) -> str:
            return _closer(
                r, old, *(total_return(self.reader, t) for t in ("SPY", "IEF"))
            )

        return self._behind(cards, asked, draw)

    def _periods(self, cards: Sequence[Card], asked: Dict[str, List[str]]) -> str:
        """What stands under 危机时期, for the basket an address names. A read."""
        return self._behind(
            cards, asked, lambda r, old: _crisis(r, old, self.reader, self._stood)
        )

    def _stood(self, item: Item) -> Optional[hd.Held]:
        """A book's holdings as its run saved them (:func:`proven`), kept while its file and its days are the same."""
        if item.saved is None:
            return None
        try:
            changed = item.saved.stat().st_mtime_ns
        except OSError:
            return None
        daily = item.daily
        key = (str(item.saved), item.key, changed, len(daily), float(daily.sum()))
        with self._lock:
            if key in self._proofs:
                return self._proofs[key]
        out = proven(self.reader, item)
        with self._lock:
            while len(self._proofs) >= PROOFS_KEPT:
                self._proofs.pop(next(iter(self._proofs)))
            self._proofs[key] = out
        return out

    def _behind(
        self,
        cards: Sequence[Card],
        asked: Dict[str, List[str]],
        draw: Callable[[Result, Optional[Item]], str],
    ) -> str:
        """A fold that is computed when it is opened: the basket an address names, drawn by ``draw``."""
        keys = set(asked.get("s", []))
        chosen = [i for c in cards for i in c.items if i.key in keys]
        if not chosen:
            return "<p>还没有勾策略。</p>"
        method, mkt = _method(asked), market(self.reader)
        said, r = self._last
        try:
            if said != self._asked(cards, chosen, method, mkt):
                r = self._work(cards, chosen, method, mkt, self._answers(cards, mkt))
            old = next((i for c in cards for i in c.items if i.key == OLD), None)
            return draw(r, old)
        except bk.BasketError as exc:
            return f"<p>算不了：{esc(exc)}。</p>"

    # ------------------------------------------------------------------ the page
    def page(self, v: state.View, links: page.Links, query: str) -> str:
        """The page, or with ``part=1`` only its results, or with ``part=deep`` only what stands under 拆开看这个篮子.
        A read: opening an address never writes."""
        asked = parse_qs(query)
        cards = self.cards(v)
        if asked.get("part") == ["deep"]:
            return _true_minus(page.scope(self._deep(cards, asked)))
        if asked.get("part") == ["crisis"]:
            return _true_minus(page.scope(self._periods(cards, asked)))
        named = set(asked.get("s", [])) if "go" in asked else set()
        # an address that names a book of the closed list opens with that list open: a kept address stays whole
        everything = "all" in asked or any(
            i.key in named for c in cards if c.tier == "rest" for i in c.items
        )
        mkt = market(self.reader)
        limit = self.limit(v)
        # without the fault table no group is named: it could hold a run that is known to be wrong
        unread = known_faults(self.blob(v.repo, FAULTS)) is None
        fits = (
            {}
            if unread
            else fits_of(
                cards,
                [i for c in cards for i in c.items if i.tier == "pool"],
                mkt,
                limit,
                self._answers(cards, mkt),
            )
        )
        shown = {id(c) for c, _ in helpers(cards, fits)}  # ticked like any other
        there = {
            i.key: i
            for c in cards
            for i in c.items
            if everything or c.tier != "rest" or id(c) in shown
        }
        if "go" in asked:
            keys = list(dict.fromkeys(asked.get("s", [])))
        else:  # first open: the pool, and from a card's own page that card too, in the form that can be held
            one = asked.get("card", [""])[0]
            keys = [
                c.items[0].key
                for c in cards
                if c.items and (c.tier == "pool" or (one and c.card == one))
            ]
            if one and one not in {c.card for c in cards if c.items}:
                keys.append(one)  # nothing of it can be ticked: the page says so
        method = _method(asked)
        chosen = [i for k, i in there.items() if k in keys]
        gone = [k for k in keys if k not in there]
        out = self._results(cards, chosen, method, everything, gone, links, fits)
        if "part" in asked:
            return _true_minus(page.scope(out))
        whole = self._whole(
            v,
            links,
            cards,
            chosen,
            method,
            everything,
            out,
            fits,
            limit,
            unread,
        )
        return _true_minus(whole)

    def _results(
        self, cards, chosen, method, everything, gone, links, fits: Fits
    ) -> str:
        lines, lost = self.lines()
        looks, kept = _told(lines)
        mkt = market(self.reader)
        memo = self._answers(cards, mkt)
        every = {i.key: i for c in cards for i in c.items}
        looks = looks | self._beside_baskets(every, fits)
        said = _gone_html(gone, cards) if gone else ""
        keys = [i.key for i in chosen]
        script, look, private = "", frozenset(), False
        numbers = how = button = ""
        deeper = False
        split = f'<input type="hidden" name="w" value="{method}" form="rh-bk">'
        if not chosen:
            said += f'<h2 class="bksay">{_nothing_ticked(cards)}</h2>{split}'
        else:
            try:
                r = self._work(cards, chosen, method, mkt, memo)
                look = _counted(r.chosen, r.pool)
                looked = len(looks | {_same(look, method)}) if look else len(looks)
                picture, table, script = _chart(r)
                sentence, proof = _headline(r)
                private = bool(r.private)
                said += (
                    f'<h2 class="bksay">{sentence}</h2>{proof}<a class="bkjump" href="#rh-bk">去挑策略</a>'
                    f"{_only_here(r)}{_score(r)}{_mind(r)}"
                    f'<div class="bcw bkpic" data-short="{esc(json.dumps(SHORT, ensure_ascii=False))}">'
                    f"{_start_control(r)}{picture}</div>{_split(r)}"
                )
                held = (frozenset(keys), method) in kept
                button = _actions(
                    (
                        _button("drop", "已存下，拿掉", keys, method)
                        if held
                        else _button("keep", "存下这个篮子", keys, method)
                    ),
                    looked,
                    len(kept),
                    held=held,
                )
                numbers, how = _numbers(r, table, links), _how(r, looked, links.base)
                self._last = (self._asked(cards, chosen, method, mkt), r)
                deeper = True
            except bk.BasketError as exc:
                said += f'<h2 class="bksay">算不了：{esc(exc)}。</h2>{split}'
        numbers += _kept_html(kept, lost, links.base, every)
        shown = f'<div class="bkmain">{said}<div class="bkkeys">{button}{_foot(numbers, how, deeper)}</div></div>'
        out = _marked(shown, look, method, private)
        if (
            script
        ):  # the library first: the chart's own script draws as soon as it is read
            out += f'<script src="{links.base}{PLOTLY_URL}"></script>{script}'
        return out

    def _whole(
        self,
        v,
        links,
        cards,
        chosen,
        method,
        everything,
        results,
        fits,
        limit,
        unread,
    ) -> str:
        why = v.covers_problem or ("" if v.ledger else "账本读不到，或者里面是空的")
        why = "；".join(filter(None, (why, "读不到已知旧错的名单" if unread else "")))
        picking = _shelf_html(
            cards,
            chosen,
            method,
            everything,
            links,
            why,
            fits,
            limit,
            unread,
            known_notes(self.blob(v.repo, NOTES)),
        )
        pooled = any(c.tier == "pool" and c.items for c in cards) and any(
            i.tier == "pool" for i in chosen
        )
        # with nothing ticked the answer's own column says what a click does: not twice
        asked = "现有池子已经勾上。再点一条策略，马上回答。" if pooled else "点一条策略，马上回答。" * bool(chosen)
        head = f'<div class="bkhead"><h1>再放一条策略，值不值？</h1>{f"<p>{asked}</p>" * bool(asked)}</div>'
        body = (
            f'<style>{page_look.desk_css()}{CSS}</style><div class="bkcols">'
            + head
            + picking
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

    def _beside_baskets(self, there: Dict[str, Item], fits: Fits) -> Set[Basket]:
        """The baskets whose results stand beside the shelf: under each strategy with a book that was read against the
        pool stands what it does, or why it is not in the group. Each is shown, so each counts as looked at.
        """
        inside = {i.key for i in there.values() if i.tier == "pool"}
        return {
            _same(frozenset(inside | {k}), bk.DEFAULT)
            for k, f in fits.items()
            if isinstance(f, Fit)
        }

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
        beside: Set[Basket] = set()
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
                mkt = market(self.reader)
                memo = self._answers(cards, mkt)
                try:
                    r = self._work(cards, chosen, method, mkt, memo)
                except bk.BasketError as exc:
                    return 400, {"why": str(exc)}
                members = [i for i in there.values() if i.tier == "pool"]
                fits = fits_of(cards, members, mkt, self.limit(v), memo)
                beside = self._beside_baskets(there, fits)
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
                    mine = {_same(look, method)} if look else set()
                    line["looked"] = len(seen | mine | beside)
                self._append(line)
        return 200, {"ok": True, "new": new}


def _curve_id(daily: pd.Series, last: str) -> str:
    """The curve a basket was computed from, up to its last day: a later visit tells by it that the curve has changed. The
    days and the values, to 8 places, are hashed as bytes: the list marks every strategy of every line on each visit.
    """
    d = daily.loc[:last] if last else daily
    days = d.index.values.astype("datetime64[D]").tobytes()
    values = (np.round(d.to_numpy(dtype=float), 8) + 0.0).tobytes()  # + 0.0: no -0.0
    return hashlib.sha1(days + values).hexdigest()[:12]


def _new_curve(x: dict, there: Dict[str, "Item"]) -> bool:
    """A strategy of this kept basket has another curve than the one it was kept with. A line of the page before this one
    says no curves; that page had none of the corrected ones, so it is so when one of its strategies has one now.
    """
    then = x.get("curves")
    for key in x["s"]:
        item = there.get(key)
        if item is None:
            continue
        if then is None:
            if item.renewed:
                return True
        elif key in then and then[key] != _curve_id(
            item.daily, str(x.get("last") or "")
        ):
            return True
    return False


def _record(r: Result, sha: str) -> Dict[str, Any]:
    """What the page showed when the basket was put on the list."""

    def book(name: str) -> Dict[str, Optional[float]]:
        row = r.table.loc[name]
        return {k: None if _no(row[k]) else round(float(row[k]), 4) for _, k, _ in ROWS}

    return {
        "rule": RULE,
        "names": r.names,
        "all": any(i.tier == "rest" for i in r.chosen),
        "private": bool(r.private),
        "first": r.span[0],
        "last": r.span[1],
        "months": r.months,
        "weights": {n: round(float(w), 4) for n, w in r.held.weights.items()},
        "times": {n: round(float(w), 4) for n, w in r.held.times.items()},
        "basket": {**book("basket"), "vol_before": round(r.held.vol_before, 4)},
        "sold": None if _no(r.sold) else round(float(r.sold), 4),
        "pool": book("pool") if r.pool else None,
        "curves": {i.key: _curve_id(i.daily, r.span[1]) for i in r.chosen},
        "commit": sha[:12],
    }


# ----------------------------------------------------------------------------- the shelf, drawn
def _nothing_ticked(cards: Sequence[Card]) -> str:
    """The sentence where nothing is ticked: what a click does, or why there is no pool to compare with."""
    pool = [c for c in cards if c.tier == "pool"]
    if any(c.items for c in pool):
        return "点一条策略，马上看它值不值得加进现有池子。"
    why = "；".join(dict.fromkeys(c.problem for c in pool if c.problem)) or "策略池是空的"
    return f"现在读不到现有池子（{esc(why)}），没法比。点一条策略，先看它自己。"


def _box(i: Item, ticked, says: str) -> str:
    return (
        f'<label class="bki"><input type="checkbox" name="s" value="{esc(i.key)}" data-name="{esc(i.short or i.name)}"'
        f'{" checked" if i.key in ticked else ""}><span>{says}</span></label>'
    )


def _does(c: Card) -> str:
    """What the strategy earns from, in the words of its card."""
    return BASE_SAYS if c.tier == "base" else c.title


def _after_name(name: str, what: str) -> str:
    """``what`` without the name it begins with: a card with no short name is called by the first words of its line, and
    the line under it must not say them twice."""
    if what.startswith(name) and (len(what) == len(name) or what[len(name)] in "，。；："):
        return what[len(name) :].lstrip("，。；：")
    return what


def _fall(x: Any) -> str:
    """A deepest fall as the lines say it: 27%."""
    return "—" if _no(x) else f"{abs(float(x)):.0%}"


def _third(c: Card, main: Optional[Item], fits: Fits, grouped: bool) -> str:
    """The third line of a strategy: what its book does to the pool (in the group and for the other lines on the shelf);
    in the closed list, the one reason it is not in the group."""
    f = fits.get(main.key) if main else None
    if not grouped:
        if c.fault:
            return f'<span class="bkwhy">{esc(c.fault)}</span>'
        if c.tier == "rest":
            if main is None:
                return '<span class="bkwhy">读不出它的账</span>' if c.problem else ""
            if not main.held:
                why = "只作比较"
            elif isinstance(f, bk.BasketError):
                why = "算不了"
            else:
                why = f.why if f else ""
            return f'<span class="bkwhy">{why}</span>' if why else ""
    if not isinstance(f, Fit):
        return ""
    # no-break spaces: the line turns only at a comma
    said = f"最深回撤\xa0{_fall(f.a.before['max_dd'])}\xa0→\xa0{_fall(f.a.after['max_dd'])}，一起动\xa0{_two(f.a.moves)}"
    mark = f"<small>{PRIVATE}</small>" if main.private else ""
    return f'<span class="bkdoes">{said}{mark}</span>' + (
        _ungated_line(f) if grouped else ""
    )


def _ungated_line(f: Fit) -> str:
    """Under a gated book of the group: the three ticks of the same method without its gate, so that what the gate adds can
    be read off. '' for a book with no gate."""
    p = f.plain
    if p is None:
        return ""
    if isinstance(p, bk.BasketError):
        said = "算不了"
    else:
        said = " ".join(f"{'✓' if y else '✗'}\xa0{t}" for y, t in zip(p.ticks, TICKS))
        if p.replayed != f.replayed:  # the two are then not read the same way
            said += f"（{WHOLE if p.replayed else '纸面'}）"
    return f'<span class="bkdoes">不加门控时：{said}</span>'


def _decimals(x: float, y: float, usual: int, kind: str) -> int:
    """The fewest decimals from ``usual`` on, up to two more, at which ``x`` and ``y`` print differently."""
    return next(
        (d for d in range(usual, usual + 3) if f"{x:.{d}{kind}}" != f"{y:.{d}{kind}}"),
        usual + 2,
    )


def _ticks_html(f: Fit, limit: float) -> str:
    """The three ticks of one book with their numbers, among the line's details."""
    a = f.a
    (early, early_with), (late, late_with) = a.halves
    before, after = a.before, a.after
    # beside a cross the two numbers get as many decimals as it takes to print them differently
    near = 2 if f.ticks[0] else _decimals(abs(a.moves), limit, 2, "f")
    deep = (
        0
        if f.ticks[1]
        else _decimals(abs(before["max_dd"]), abs(after["max_dd"]), 0, "%")
    )
    fine = 2 if f.ticks[2] else _decimals(before["sharpe"], after["sharpe"], 2, "f")

    def fall(x):
        return "—" if _no(x) else f"{abs(float(x)):.{deep}%}"

    def share(x):
        return "—" if _no(x) else _plain(f"{x:.{fine}f}")

    moves = "—" if _no(a.moves) else _plain(f"{a.moves:.{near}f}")
    numbers = (
        f"一起动 {moves}，不论正负，大小低于 {limit:g} 才算",
        f"最深回撤 {fall(before['max_dd'])} → {fall(after['max_dd'])}"
        f"（前一半 {fall(early)} → {fall(early_with)}，后一半 {fall(late)} → {fall(late_with)}）",
        f"每份风险赚 {share(before['sharpe'])} → {share(after['sharpe'])}",
    )
    said = "".join(
        f'<li class="{"bkyes" if yes else "bkno"}"><b>{"✓" if yes else "✗"} {tick}</b> {n}</li>'
        for yes, tick, n in zip(f.ticks, TICKS, numbers)
    )
    how = WHOLE if f.replayed else "纸面"
    idle = f"有 {a.idle} 个月它一直空仓，量不出波动，这些月先不放。" if a.idle else ""
    since, until = (f"{d[:4]} 年 {int(d[5:7])} 月" for d in (a.first, a.last))
    lead = f"放进现有池子（都调到 10% 波动，{how}，从 {since}比到 {until}）："
    return f'<p>{lead}</p><ul class="bkticks">{said}</ul>' + (
        f"<p>{idle}</p>" if idle else ""
    )


def _line_html(
    c: Card,
    ticked,
    links: page.Links,
    fits: Optional[Fits] = None,
    limit: Optional[float] = None,
    book: Optional[Item] = None,
) -> str:
    """One strategy: a strip with a round key, its plain name and how it stands, what it earns from, and one line of what it
    does to the pool. The rest opens on the right end of the strip. ``book`` is the one the strip stands for in the group of
    those that help the pool spread its risk.
    """
    fits = fits or {}
    main = book or (c.items[0] if c.items else None)
    more = [i for i in c.items if i is not main]
    name = main.short if main and main.short else c.short
    what = _after_name(name, _does(c))
    tag = (
        f'<em class="bktag bk-{c.pill[0]}">{c.pill[1]}</em>'
        if c.pill[1] and not book
        else ""
    )
    says = f"<b>{esc(name)}</b>{tag}" + (f"<span>{esc(what)}</span>" if what else "")
    says += _third(c, main, fits, book is not None)
    says += f'<span class="bkfix">{esc(c.note)}</span>' if c.note else ""
    line = (
        _box(main, ticked, says)
        if main
        else f'<span class="bki bkno"><span>{says}</span></span>'
    )
    own = (
        page.a(links.topic(c.card), c.card)
        if c.card
        else esc(BASE[0] if c.tier == "base" else "")
    )
    said = []
    if main:
        said.append(f"<p>{esc(main.what)}，{_years(main)}。</p>")
    mine = fits.get(main.key) if main else None
    if isinstance(mine, Fit) and limit is not None:
        said.append(_ticks_html(mine, limit))
    elif isinstance(mine, bk.BasketError):
        said.append(f"<p>三条算不了：{esc(mine)}。</p>")
    if c.tier == "base":
        said.append(f"<p>{esc(c.title)}</p>")
    if c.told:
        said.append(f"<p>{esc(c.told)}。</p>")
    if c.stage:
        said.append(f"<p>{esc(c.stage)}。</p>")
    if c.problem:
        said.append(f'<p class="bkwarn">{esc(c.problem)}</p>')
    if any(i.private for i in c.items):
        said.append(f"<p>{PRIVATE}</p>")
    said += [
        _box(i, ticked, f"{esc(i.what)}，{_years(i)}" + ("" if i.held else "，只能比较"))
        for i in more
    ]
    if own:
        said.append(f"<p>{own}</p>")
    shown = " open" * any(
        i.key in ticked for i in more
    )  # a book ticked under 说明 is not hidden
    return (
        f'<li class="bkl">{line}<details data-k="bk-l-{esc(c.card or c.short)}"{shown}>'
        f'<summary aria-label="{esc(name)}：说明">说明</summary><div class="bkmore">{"".join(said)}</div></details></li>'
    )


def _years(i: Item) -> str:
    return f"{i.daily.index[0]:%Y} 到 {i.daily.index[-1]:%Y} 年"


def _shelf_html(
    cards: Sequence[Card],
    chosen: Sequence[Item],
    method: str,
    everything: bool,
    links: page.Links,
    why: str,
    fits: Optional[Fits] = None,
    limit: Optional[float] = None,
    unread: bool = False,
    notes: Optional[Dict[str, Dict[str, str]]] = None,
) -> str:
    """The column of strategies: one strip each, the way back to the pool under them. Under the pool and the passed ones
    stands the group that helps the pool spread its risk; its cards are not in the closed list again.
    """
    ticked = {i.key for i in chosen}
    pool = [c.items[0].key for c in cards if c.tier == "pool" and c.items]
    fits = fits or {}
    group = helpers(cards, fits)
    grouped = {id(c) for c, _ in group}

    def tier(key: str) -> str:
        mine = [c for c in cards if c.tier == key and id(c) not in grouped]
        lines = "".join(_line_html(c, ticked, links, fits, limit) for c in mine)
        return (
            f'<ul class="bkt bkt-{key}" aria-label="{TIERS[key]}">{lines}</ul>'
            if mine
            else ""
        )

    rest = sum(c.tier == "rest" and id(c) not in grouped for c in cards)
    switch = ("其余" if grouped else "") + "没通过、还没检验的也摆出来"
    return (
        '<form class="bkpick" id="rh-bk" action="/basket" method="get" autocomplete="off"><input type="hidden" name="go" value="1">'
        '<p class="bklive" id="rh-bklive" role="status"></p>'
        + (f'<p class="bkwarn">这里不全：{esc(why)}。</p>' if why else "")
        + '<div class="bklist">'
        + "".join(tier(k) for k in ("pool", "pass"))
        + _group_html(cards, group, ticked, links, fits, limit, unread)
        + tier("base")
        + (_tier_note((notes or {}).get("base"), links) if tier("base") else "")
        + f'<a class="bkreset" href="/basket" data-pool="{esc(json.dumps(pool))}" data-way="{bk.DEFAULT}">恢复成现有池子</a>'
        + (
            f'<input type="checkbox" class="sbx" id="rh-bkall" name="all" value="1"{" checked" if everything else ""}>'
            f'<div class="gtools"><label class="swt" for="rh-bkall">{switch}（{rest}）</label></div>'
            + tier("rest")
            if rest
            else ""
        )
        + '</div><noscript><button class="bkb">算一下</button></noscript></form>'
    )


def _tier_note(note: Optional[Dict[str, str]], links: page.Links) -> str:
    """A record's line under a tier, with its card as a link where the line names it."""
    if not note:
        return ""
    said, card = esc(note["zh"]), esc(note["card"])
    if card:
        link = f'<a href="{esc(links.topic(note["card"]))}">{card}</a>'
        said = said.replace(card, link, 1) if card in said else f"{said} {link}"
    return f'<p class="bkfitsay">{said}</p>'


def _group_html(
    cards: Sequence[Card],
    group: Sequence[Tuple[Card, Item]],
    ticked,
    links: page.Links,
    fits: Fits,
    limit: Optional[float],
    unread: bool = False,
) -> str:
    """没通过，但能帮池子分散: the books that pass the three ticks, and one line saying how they were picked."""
    head = f'<h2 class="bkfit">{FIT_HEAD}</h2>'
    if unread or limit is None or not any(c.tier == "pool" and c.items for c in cards):
        lost = "已知旧错的名单" if unread else "策略池的相关性上限" if limit is None else "现有池子"
        return f'{head}<p class="bkwarn">读不到{lost}，这一组这次不列。</p>'
    looked = sum(
        isinstance(fits.get(i.key), Fit)
        for c in cards
        if c.tier == "rest"
        for i in c.items
    )
    lines = "".join(_line_html(c, ticked, links, fits, limit, book=i) for c, i in group)
    failed = all(c.pill[1] == words.RESULT["fail"] for c, _ in group)
    card = "卡片还是没通过" if failed else "卡片还没有通过"
    said = (
        f"从 {looked} 份账里按同一段历史挑出来的，有运气成分；{card}，放进策略池前要单独检验一次。"
        if group
        else f"{looked} 份账里，现在没有一份三条都过。"
    )
    return (
        head
        + (
            f'<ul class="bkt bkt-fit" aria-label="{FIT_HEAD}">{lines}</ul>'
            * bool(group)
        )
        + f'<p class="bkfitsay">{said}</p>'
    )


CSS = """
html, body { background: var(--desk-ground); }
.rh { background: var(--desk-ground); color: var(--desk-ink); }
/* what the closer look adds would otherwise push the view down to its end, holding what stands below in place */
html:has(details[data-k="bk-deep"][open], details[data-k="bk-crisis"][open]) { overflow-anchor: none; }
.rh .rh-top { background: var(--desk-ground); border-bottom: 0; }
.rh .rh-tabs { gap: 4px; padding-bottom: 8px; }
.rh .rh-tabs label, .rh .rh-tabs a { border-radius: var(--desk-corner-round); font-size: var(--desk-size-small); padding: 7px 14px; }
.rh .rh-tabs a[aria-current] { background: var(--desk-sheet); color: var(--desk-accent); }
.rh .rh-tabs a[aria-current]::after { display: none; }
.rh .rh-find input { background: var(--desk-sheet); border-color: var(--desk-well); border-radius: var(--desk-corner-round); }
.rh .rh-panes, .rh .rh-top .rh-in { max-width: none; padding-left: 32px; padding-right: 32px; }
.rh .rh-panes { padding-top: 14px; padding-bottom: 64px; }

/* the desk: the question and the strategies stand on it, the answer and what proves it on one white sheet */
.rh .rh-bkcols { display: grid; grid-template-columns: var(--desk-list) minmax(0, 1fr); grid-template-areas: "head out" "list out";
  grid-template-rows: auto 1fr; column-gap: var(--desk-gap-5); max-width: var(--desk-most); margin: 0 auto;
  font-size: var(--desk-size-text); line-height: 1.55; }
.rh .rh-bkcols p { margin: 0; max-width: none; }
.rh .rh-bkcols li { max-width: none; }
.rh .rh-bkcols small { display: block; font-size: 13px; font-weight: 400; color: var(--desk-ink2); line-height: 1.45; }
.rh .rh-bkcols .rh-pill { font-size: 13px; }
.rh .rh-bkcols :focus-visible { outline: 3px solid var(--desk-accent); outline-offset: 2px; }
.rh .rh-bkhead { grid-area: head; margin-bottom: var(--desk-gap-4); }
.rh .rh-bkhead h1 { margin: 0; font-size: var(--desk-size-title); font-weight: 600; line-height: 1.3; word-break: keep-all; }
.rh .rh-bkcols .rh-bkhead p { margin-top: 6px; font-size: var(--desk-size-small); color: var(--desk-ink2); }

.rh .rh-bkpick { grid-area: list; align-self: start; position: sticky; top: var(--bktop, 96px);
  max-height: calc(100vh - var(--bktop, 96px) - 8px); overflow-y: auto; padding: 2px; scrollbar-width: thin;
  scrollbar-color: var(--desk-well) transparent; }
.rh .rh-bkpick::after { content: ""; display: block; position: sticky; bottom: -2px; height: 44px; margin-top: -4px;
  background: linear-gradient(transparent, var(--desk-ground) 85%); pointer-events: none; }
.rh .rh-bkcols p.rh-bklive { font-size: var(--desk-size-small); color: var(--desk-ink2); }
.rh .rh-bkt { list-style: none; display: flex; flex-direction: column; gap: var(--desk-gap-2); margin: 0 0 var(--desk-gap-5); padding: 0; }
.rh .rh-bkl { position: relative; background: var(--desk-sheet); border-radius: 28px; }
.rh .rh-bki { display: flex; gap: 12px; align-items: center; min-height: 72px; padding: 10px 38px 10px 12px; cursor: pointer; }
.rh .rh-bki.rh-bkno { cursor: default; padding-left: 20px; }
.rh .rh-bki b { margin-right: 8px; font-size: var(--desk-size-name); font-weight: 600; line-height: 1.4; }
.rh .rh-bki > span > span { display: block; font-size: var(--desk-size-small); color: var(--desk-ink2); line-height: 1.5; }
.rh .rh-bktag { display: inline-block; font-style: normal; font-size: 13px; line-height: 1.5; padding: 0 8px; white-space: nowrap;
  border-radius: var(--desk-corner-round); background: var(--desk-accent-soft); color: var(--desk-accent-dark); }
.rh .rh-bki > span > span.rh-bkdoes { color: var(--desk-ink); font-variant-numeric: tabular-nums; word-break: keep-all; }
.rh .rh-bki > span > span.rh-bkwhy { color: var(--desk-warn); }
.rh .rh-bki > span > span.rh-bkfix { color: var(--desk-ink2); font-size: 13px; }
/* one round key everywhere: a plus puts a strategy in, a tick says it is in */
.rh .rh-bkcols input[type=checkbox]:not(.rh-sbx) { -webkit-appearance: none; appearance: none; width: 44px; height: 44px; margin: 0;
  flex: none; border: 0; border-radius: 50%; cursor: pointer; background: var(--desk-accent-soft) center / 18px no-repeat;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 18 18'%3E%3Cpath d='M9 3.5v11M3.5 9h11' stroke='%231553a8' stroke-width='2.4' stroke-linecap='round'/%3E%3C/svg%3E"); }
.rh .rh-bkcols input[type=checkbox]:not(.rh-sbx):checked { background-color: var(--desk-accent);
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 18 18'%3E%3Cpath d='M3.5 9.5 7.5 13 14.5 5.5' fill='none' stroke='%23fff' stroke-width='2.4' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E"); }
.rh .rh-bkl > details { margin: 0; border: 0; background: none; }
.rh .rh-bkl > details > summary { display: flex; align-items: center; gap: 4px; width: max-content; min-height: 32px;
  margin: -4px 12px 8px auto; padding: 0 14px 0 12px; border-radius: var(--desk-corner-round); background: var(--desk-accent-soft);
  color: var(--desk-accent-dark); font-size: var(--desk-size-small); line-height: 1.5; cursor: pointer; }
.rh .rh-bkl > details > summary::before { margin: 0; }
.rh .rh-bkmore { padding: 0 16px 14px 24px; font-size: var(--desk-size-small); color: var(--desk-ink2); }
.rh .rh-bkmore p + p { margin-top: 4px; }
.rh .rh-bkmore .rh-bki { min-height: 0; padding: 8px 0; font-size: var(--desk-size-small); color: var(--desk-ink); }
.rh .rh-bkpick h2.rh-bkfit { margin: 0 0 var(--desk-gap-3); padding: 0; border: 0; font-size: var(--desk-size-head);
  font-weight: 600; line-height: 1.4; }
.rh .rh-bkpick .rh-bkt-fit { margin-bottom: var(--desk-gap-2); }
.rh .rh-bkcols p.rh-bkfitsay { margin: 0 0 var(--desk-gap-5); font-size: var(--desk-size-small); color: var(--desk-ink2); }
.rh .rh-bkfitsay a { color: var(--desk-accent-dark); }
.rh a.rh-bkreset { display: inline-block; margin: 0 0 var(--desk-gap-4); padding: 10px 18px; border-radius: var(--desk-corner-key);
  background: var(--desk-sheet); box-shadow: 0 3px 0 var(--desk-well); font-size: var(--desk-size-small); font-weight: 600; }
.rh a.rh-bkreset:hover { text-decoration: none; background: var(--desk-accent-soft); }
.rh .rh-bkpick .rh-gtools { margin: 0 0 var(--desk-gap-3); }
.rh .rh-bkpick .rh-gtools .rh-swt { font-size: var(--desk-size-small); }
.rh .rh-bkpick .rh-sbx:not(:checked) ~ .rh-bkt-rest { display: none; }
.rh .rh-bkpick .rh-sbx:focus-visible ~ .rh-gtools .rh-swt { outline: 3px solid var(--desk-accent); outline-offset: 2px; }
.rh .rh-bkmore .rh-bkticks { list-style: none; margin: 4px 0 8px; padding: 0; }
.rh .rh-bkticks li + li { margin-top: 2px; }
.rh .rh-bkticks li b { margin-right: 6px; font-weight: 600; color: var(--desk-ink); }
.rh .rh-bkticks li.rh-bkyes b { color: var(--green); }
.rh .rh-bkticks li.rh-bkno b { color: var(--red); }

.rh .rh-bkans { display: inline-block; font-size: 13px; font-weight: 600; line-height: 20px; padding: 0 8px; border-radius: 4px;
  white-space: nowrap; }
.rh .rh-bkans.rh-bkyes { color: var(--green); background: rgba(23, 112, 63, .10); }
.rh .rh-bkans.rh-bkno { color: var(--red); background: rgba(173, 47, 39, .09); }
.rh .rh-bkans.rh-bkunsure { color: var(--tx2); background: var(--bg2); }
.rh .rh-bkans.rh-bkin { color: var(--blue2); background: var(--say); }

/* the sheet */
.rh .rh-bkout { grid-area: out; min-width: 0; padding: 36px 40px 32px; border-radius: var(--desk-corner-sheet);
  background: var(--desk-sheet); scroll-margin-top: 104px; }
.rh .rh-bkres { transition: opacity .25s; }
.rh .rh-bkout[aria-busy=true] .rh-bkres { opacity: .5; }
.rh .rh-bksay { margin: 0; font-size: var(--desk-size-answer); font-weight: 600; line-height: 1.35; letter-spacing: -.01em;
  max-width: 30em; text-wrap: balance; word-break: keep-all; overflow-wrap: anywhere; }
.rh .rh-bkcols p.rh-bkproof { margin-top: 10px; max-width: 46em; }
.rh a.rh-bkjump { display: none; }
.rh .rh-bkcols p.rh-bkonly { margin-top: 10px; font-size: var(--desk-size-small); color: var(--desk-warn); }

/* the three scales: the pool's notch at one place on all of them, right of it is better */
.rh .rh-bkcols p.rh-bkwho, .rh .rh-bkrow { display: grid; grid-template-columns: 224px minmax(0, 1fr) 136px 92px; column-gap: 16px; }
.rh .rh-bkcols p.rh-bkwho { margin-top: var(--desk-gap-5); align-items: center; font-size: var(--desk-size-small); color: var(--desk-ink2); }
.rh .rh-bkwho > span { justify-self: end; white-space: nowrap; }
.rh .rh-bkwho > span::before { content: ""; display: inline-block; margin-right: 6px; vertical-align: -1px; }
.rh .rh-bkme { grid-column: 3; }
.rh .rh-bkme::before { width: 10px; height: 10px; border-radius: 50%; background: var(--desk-basket); }
.rh .rh-bkpool { grid-column: 4; }
.rh .rh-bkpool::before { width: 5px; height: 13px; border-radius: 2px; background: var(--desk-pool); }
.rh .rh-bkme.rh-bkpool { grid-column: 3; }
.rh .rh-bknums { display: flex; flex-direction: column; gap: var(--desk-gap-2); margin: 8px 0 0; }
.rh .rh-bkrow { align-items: center; }
.rh .rh-bkrow::before { content: ""; grid-column: 1 / 3; grid-row: 1; align-self: stretch; border-radius: var(--desk-corner-round);
  background: var(--desk-slot); }
.rh .rh-bkrow > * { grid-row: 1; position: relative; }
.rh .rh-bkrow dt { grid-column: 1; padding-left: 20px; font-weight: 600; word-break: keep-all; overflow-wrap: anywhere; }
.rh .rh-bkrow dt small { display: inline; margin-left: 6px; }
.rh .rh-bkrow dd { margin: 0; }
.rh .rh-bkrail { grid-column: 2; height: var(--desk-slot-height); }
.rh .rh-bkrail::before { content: ""; position: absolute; top: 0; bottom: 0; left: calc(20px - 0.0305 * (100% - 84px));
  width: calc(100% - 84px); background: radial-gradient(circle, var(--desk-edge) 3px, transparent 3.5px) 0 0 / calc(100% / 6) 100%; }
.rh .rh-bkrail.rh-bkbare { visibility: hidden; }
.rh .rh-bkrail i { position: absolute; display: block; }
.rh .rh-bkrail span { position: absolute; right: 14px; top: 50%; margin-top: -10px; font-size: var(--desk-size-small); line-height: 20px;
  font-weight: 600; color: var(--desk-ink2); }
.rh .rh-bktrail { top: 50%; height: 30px; margin-top: -15px; left: calc(20px + min(var(--k), 0.72) * (100% - 84px));
  width: calc(max(var(--k) - 0.72, 0.72 - var(--k)) * (100% - 84px)); background: var(--desk-basket-trail); animation: rh-bktrail .5s ease-out; }
.rh .rh-bknotch { top: -4px; bottom: -4px; width: 6px; margin-left: -3px; left: calc(20px + 0.72 * (100% - 84px));
  border-radius: 3px; background: var(--desk-pool); }
.rh .rh-bkknob { top: 50%; width: 30px; height: 30px; margin: -15px 0 0 -15px; left: calc(20px + var(--k) * (100% - 84px));
  border-radius: 50%; background: var(--desk-basket); animation: rh-bkthrow .5s cubic-bezier(.3, 1.35, .5, 1); }
.rh .rh-bkknob::after { content: ""; position: absolute; left: 13px; top: 7px; width: 4px; height: 16px; border-radius: 2px; background: #fff; }
@keyframes rh-bkthrow { from { left: calc(20px + 0.72 * (100% - 84px)); } }
@keyframes rh-bktrail { from { left: calc(20px + 0.72 * (100% - 84px)); width: 0; } }
.rh .rh-bkrow dd.rh-bkbig { grid-column: 3; text-align: right; font-family: var(--desk-figure-font); font-size: var(--desk-size-figure);
  font-weight: 800; line-height: 1.2; font-variant-numeric: tabular-nums; }
.rh .rh-bkrow dd.rh-bkold { grid-column: 4; text-align: right; font-family: var(--desk-figure-font); font-size: 24px;
  color: var(--desk-ink2); font-variant-numeric: tabular-nums; }
.rh .rh-bkold b { font-weight: 500; }
.rh .rh-bksr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
.rh .rh-bkmind { margin: var(--desk-gap-4) 0 0; padding: 0; list-style: none; max-width: 46em; }
.rh .rh-bkmind li + li { margin-top: 4px; }

.rh .rh-bkpic.rh-bcw { margin: var(--desk-gap-5) 0 0; padding: 0; border: 0; background: none; }
.rh.rh-dark .rh-bkpic.rh-bcw { padding: 12px 14px; border-radius: 12px; background: #fff; }
.rh .rh-bkpic .bc-cap { margin: 0 0 6px; font-size: var(--desk-size-head); font-weight: 600; color: #18202c; }
/* each name is a button that hides its line and brings it back (G301): shown at every width, dark ink on white */
.rh .rh-bkpic .bc-key { font-size: var(--desk-size-small); color: #18202c; }
.rh .rh-bkpic .bc-key button.bc-line { margin-right: -5px; max-width: calc(100% + 5px); }  /* the colon stays by the name */
/* what the chart's note says stands in the closed block, with the rest of the small print */
.rh .rh-bkpic #bkchart_say { display: none; }
.rh .rh-bkpic .rh-bkstart ~ .book-chart .bc-ctl { display: none; }
.rh .rh-bkstart { display: flex; flex-wrap: wrap; justify-content: flex-end; align-items: center; gap: 4px 14px;
  font-size: var(--desk-size-small); color: #4f5b6d; }
.rh .rh-bkstart input[type=range] { -webkit-appearance: none; appearance: none; width: min(300px, 100%); height: 28px; margin: 0;
  background: transparent; cursor: pointer; }
.rh .rh-bkstart input[type=range]::-webkit-slider-runnable-track { height: 14px; border-radius: 7px; background: #dbe4ee; }
.rh .rh-bkstart input[type=range]::-webkit-slider-thumb { -webkit-appearance: none; width: 22px; height: 22px; margin-top: -4px;
  border: 3px solid #1553a8; border-radius: 50%; background: #fff; }
.rh .rh-bkstart input[type=range]::-moz-range-track { height: 14px; border-radius: 7px; background: #dbe4ee; }
.rh .rh-bkstart input[type=range]::-moz-range-thumb { width: 16px; height: 16px; border: 3px solid #1553a8; border-radius: 50%; background: #fff; }
.rh .rh-bkstart output { font-family: var(--desk-figure-font); font-size: var(--desk-size-text); color: #18202c;
  font-variant-numeric: tabular-nums; }
.rh .rh-bkstart .rh-bkfromnote { flex: 1 0 100%; text-align: right; color: #18202c; }
/* nothing on this page stands below 13 px: the drawn chart's own labels are 12 */
.rh #bkchart svg text { font-size: 13px !important; }
.rh #bkchart .g-ytitle { display: none; }  /* the caption says it */

.rh .rh-bksplit { display: flex; flex-direction: column; gap: var(--desk-gap-3); margin-top: var(--desk-gap-5); }
.rh .rh-bkway { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 14px; }
.rh .rh-bkcols .rh-bkway p, .rh .rh-bksplit > p { font-size: var(--desk-size-small); color: var(--desk-ink2); }
.rh .rh-bkshare { display: grid; grid-template-columns: 96px minmax(0, 1fr); align-items: center; gap: 4px 14px; }
.rh .rh-bkshare h3 { margin: 0; font-size: var(--desk-size-text); font-weight: 600; }
.rh .rh-bkbar { display: flex; gap: 3px; height: 34px; padding: 4px; border-radius: var(--desk-corner-round); background: var(--desk-slot); }
.rh .rh-bkbar b { display: flex; align-items: center; height: 100%; padding-left: 12px; overflow: hidden; color: #fff;
  font: 700 var(--desk-size-small)/1 var(--desk-figure-font); font-variant-numeric: tabular-nums; }
.rh .rh-bkbar b:first-child { border-radius: 99px 0 0 99px; }
.rh .rh-bkbar b:last-child { border-radius: 0 99px 99px 0; }
.rh .rh-bkbar b:only-child { border-radius: 99px; }
.rh .rh-bkcols p.rh-bklegend, .rh .rh-bkcols .rh-bkshare p { display: flex; flex-wrap: wrap; gap: 2px 16px;
  font-size: var(--desk-size-small); color: var(--desk-ink2); }
.rh .rh-bkcols p.rh-bklegend { margin-left: 110px; }
.rh .rh-bkcols .rh-bkshare p { grid-column: 2; }
.rh .rh-bklegend i, .rh .rh-bkshare p i { display: inline-block; width: 10px; height: 10px; margin-right: 6px; border-radius: 3px; }
.rh .rh-bks0 { background: #5f7086; }
.rh .rh-bks1 { background: #a9b6c6; }
.rh .rh-bks2 { background: #34455c; }
.rh .rh-bks3 { background: #c9d2dd; }
.rh .rh-bks4 { background: #7f8ea3; }
.rh .rh-bks5 { background: #1f2c40; }
.rh .rh-bkbar b.rh-bks1, .rh .rh-bkbar b.rh-bks3, .rh .rh-bkbar b.rh-bks4 { color: #18202c; }
.rh .rh-bkseg { display: inline-flex; gap: 2px; padding: 4px; border-radius: var(--desk-corner-round); background: var(--desk-slot); }
.rh .rh-bkseg label { position: relative; cursor: pointer; }
.rh .rh-bkseg input { position: absolute; opacity: 0; pointer-events: none; }
.rh .rh-bkseg span { display: block; padding: 6px 16px; border-radius: var(--desk-corner-round); font-size: var(--desk-size-small);
  font-weight: 600; color: var(--desk-accent); }
.rh .rh-bkseg input:checked + span { background: var(--desk-sheet); color: var(--desk-ink); box-shadow: 0 1px 0 var(--desk-well); }
.rh .rh-bkseg input:focus-visible + span { outline: 3px solid var(--desk-accent); outline-offset: 1px; }
.rh .rh-bkcols p.rh-bkwarn, .rh .rh-bkwarn { font-size: var(--desk-size-small); color: var(--desk-warn); }

.rh .rh-bkkeys { display: flex; flex-wrap: wrap; align-items: flex-start; gap: var(--desk-gap-3); margin-top: var(--desk-gap-5); }
.rh .rh-bkacts { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; font-size: var(--desk-size-small); color: var(--desk-ink2); }
.rh .rh-bkb { display: inline-block; padding: 10px 18px; border: 0; border-radius: var(--desk-corner-key); cursor: pointer;
  background: var(--desk-sheet); color: var(--desk-accent); font: 600 var(--desk-size-small)/1.5 var(--sans); white-space: nowrap;
  box-shadow: 0 3px 0 var(--desk-well); }
.rh .rh-bkb:hover { background: var(--desk-accent-soft); }
.rh .rh-bkacts .rh-bkb { background: var(--desk-accent); color: #fff; box-shadow: 0 3px 0 var(--desk-accent-dark); }
.rh .rh-bkacts .rh-bkb:hover { background: var(--desk-accent-dark); }
.rh td .rh-bkb { padding: 2px 10px; font-weight: 500; box-shadow: 0 2px 0 var(--desk-well); }
.rh details.rh-bkall { margin: 0; border: 0; background: none; min-width: 0; }
.rh details.rh-bkall > summary { display: inline-block; padding: 10px 18px 10px 14px; border-radius: var(--desk-corner-key);
  background: var(--desk-accent-soft); box-shadow: 0 3px 0 var(--desk-well); font-size: var(--desk-size-small); font-weight: 600;
  color: var(--desk-accent-dark); }
.rh details.rh-bkall[open] { flex: 1 1 100%; }
.rh details:is([data-k="bk-deep"], [data-k="bk-crisis"]) h3 + p { text-wrap: pretty; margin-bottom: 10px; }
.rh details.rh-bkwhat { flex: 1 1 100%; }
.rh details.rh-bkwhat > summary { display: block; }
.rh .rh-bkbody { padding: 12px 0 8px; min-width: 0; font-size: var(--desk-size-small); }
.rh .rh-bkbody td:first-child { min-width: 150px; }
.rh .rh-bkbody h3 { font-size: var(--desk-size-head); margin: 24px 0 8px; }
.rh .rh-bkpriv .rh-bkpic::after, .rh .rh-bkpriv .rh-bkbody > h3::after { content: var(--private); color: var(--tx);
  border: 1px solid var(--tx2); border-radius: 4px; padding: 1px 7px; font-size: 13px; font-weight: 400; }
.rh .rh-bkpriv .rh-bkpic::after { display: inline-block; margin-top: 4px; }
.rh .rh-bkpriv .rh-bkbody > h3::after { margin-left: 10px; }
.rh .rh-bkbody h4 { font-size: var(--desk-size-text); margin: 18px 0 6px; }
.rh .rh-bkbody details > .rh-bkbody { background: var(--desk-sheet); padding: 4px 8px 8px; }  /* one fall: on white */
.rh .rh-bkbody .rh-bkrec { margin-top: 18px; }  /* one recession apart from the next */
.rh .rh-bkbody td small.rh-bkmost, .rh .rh-bkbody td small.rh-bkdrag { font-weight: 600; color: var(--desk-accent-dark); }
.rh .rh-bkbody td small.rh-bkdrag { color: var(--desk-warn); }
.rh .rh-bkbody td span.rh-bkpart { display: inline-block; padding-left: 1em; }
.rh .rh-bkbody .rh-bkneg { display: inline-block; padding: 0 6px; border-radius: 5px; color: var(--desk-warn);
  background: color-mix(in srgb, var(--desk-warn) 12%, transparent); font-weight: 600; }
.rh .rh-bkbody table { width: auto; min-width: min(100%, 560px); }
.rh .rh-bkbody th { font-size: 13px; white-space: normal; word-break: keep-all; vertical-align: bottom; }
.rh .rh-bkbody .bc-table { font-size: 13px; }
.rh .rh-bkwrap { display: inline-block; max-width: 14em; white-space: normal; text-align: left; color: var(--tx2); }
.rh .rh-bkgrid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 520px), 1fr)); gap: 12px 56px; }
.rh .rh-bknew { min-width: 0; }
.rh .rh-bknew > .rh-scroll { margin-top: 12px; }
.rh .rh-bkm th { min-width: 86px; }
.rh .rh-bkm td { border: 1px solid var(--card); }
.rh .rh-bkm tr:hover td { background: none; }
.rh .rh-bkkept { margin-top: 8px; }
.rh .rh-bkcols .rh-bkkept > p { margin-top: 8px; color: var(--desk-ink2); }
.rh .rh-bkhow { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr)); gap: 20px 56px; padding: 8px 6px 12px; }
.rh .rh-bkhow h3 { font-size: var(--desk-size-text); margin: 0 0 4px; }
.rh .rh-bkcols .rh-bkhow p { font-size: var(--desk-size-small); color: var(--desk-ink2); }
.rh .rh-bkcols .rh-bkhow p + p { margin-top: 6px; }

.rh .rh-bkrow dt small.rh-bklow { display: block; margin-left: 0; }
.rh .rh-bkknob.rh-bkfar::after { left: 7px; top: 10px; width: 7px; height: 7px; border-radius: 0; background: none;
  border-top: 3px solid #fff; border-right: 3px solid #fff; transform: rotate(45deg); }  /* off the scale */
.rh .rh-bkknob.rh-bkfar.rh-bkdown::after { left: 13px; transform: rotate(-135deg); }
.rh .rh-bkkeptlink { font-size: var(--desk-size-small); color: var(--desk-accent-dark); }
.rh .rh-bkkept { scroll-margin-top: 96px; }
.rh .rh-bkkept .rh-bkstale, .rh .rh-bkacts .rh-bkunsaved { color: var(--desk-warn); }
.rh .rh-bkeach small { white-space: normal; min-width: 7em; }
.rh .rh-bkbody .rh-scroll { background:  /* a shadow at the edge while there is more to the right, at any width */
  linear-gradient(to left, var(--desk-sheet) 40%, transparent) right / 40px 100% no-repeat local,
  radial-gradient(farthest-side at 100% 50%, rgba(16, 24, 40, 0.22), transparent) right / 14px 100% no-repeat scroll; }
.rh .rh-bkeach td:last-child { white-space: normal; }
.rh .rh-bkpick .rh-gtools .rh-swt { color: var(--desk-ink); }
.rh .rh-bkpick .rh-gtools .rh-swt::before { width: 34px; height: 20px; flex: none; border: 1px solid var(--desk-ink2);
  border-radius: 11px; box-shadow: none;
  background: radial-gradient(circle at 10px 10px, var(--desk-ink2) 6px, transparent 7px) var(--desk-sheet); }
.rh .rh-bkpick .rh-sbx:checked ~ .rh-gtools .rh-swt::before { border-color: var(--desk-accent); box-shadow: none;
  background: radial-gradient(circle at 24px 10px, #fff 6px, transparent 7px) var(--desk-accent); }
@media (min-width: 1101px) {
  .rh .rh-panes, .rh .rh-top .rh-in { padding-left: var(--desk-side); padding-right: var(--desk-side); }
}
@media (min-width: 761px) and (max-width: 1280px) {  /* the rail keeps its length on a narrow desktop */
  .rh .rh-bkcols p.rh-bkwho, .rh .rh-bkrow { grid-template-columns: 200px minmax(0, 1fr) 136px 92px; column-gap: 12px; }
}
@media (max-width: 1100px) {
  .rh .rh-bkcols { grid-template-columns: minmax(0, 1fr); grid-template-areas: "head" "out" "list"; grid-template-rows: auto; }
  .rh .rh-bkpick { position: static; max-height: none; overflow: visible; margin-top: var(--desk-gap-5); scroll-margin-top: 96px; }
  .rh .rh-bkpick::after { display: none; }
  .rh a.rh-bkjump { display: inline-block; margin-top: 12px; padding: 9px 16px; border-radius: var(--desk-corner-key);
    background: var(--desk-accent-soft); font-size: var(--desk-size-small); font-weight: 600; }
}
@media (max-width: 760px) {
  .rh .rh-panes, .rh .rh-top .rh-in { padding-left: 12px; padding-right: 12px; }
  .rh .rh-panes { padding-top: 10px; }
  .rh .rh-tabs label, .rh .rh-tabs a { font-size: 13px; padding: 6px 6px 7px; }  /* seven entries on one row */
  .rh .rh-bkpic .bc-key { font-size: 13px; }
  .rh .rh-bkhead h1 { font-size: 24px; }
  .rh .rh-bkout { padding: 22px 16px 24px; border-radius: 24px; }
  .rh .rh-bksay { font-size: 24px; }
  .rh .rh-bkcols p.rh-bkwho, .rh .rh-bkrow { grid-template-columns: minmax(0, 1fr) 112px 72px; column-gap: 8px; }
  .rh .rh-bkme { grid-column: 2; }
  .rh .rh-bkpool { grid-column: 3; }
  .rh .rh-bkme.rh-bkpool { grid-column: 2; }
  .rh .rh-bkrow { row-gap: 4px; }
  .rh .rh-bkrow::before { grid-column: 1 / -1; grid-row: 2; }
  .rh .rh-bkrow dt { grid-column: 1; padding-left: 0; }
  .rh .rh-bkrow dt small { display: block; margin-left: 0; }
  .rh .rh-bkrow dd.rh-bkbig { grid-column: 2; font-size: 26px; }
  .rh .rh-bkrow dd.rh-bkold { grid-column: 3; font-size: 19px; }
  .rh .rh-bkrow > .rh-bkrail { grid-column: 1 / -1; grid-row: 2; height: 36px; }
  .rh .rh-bktrail { height: 22px; margin-top: -11px; }
  .rh .rh-bkknob { width: 24px; height: 24px; margin: -12px 0 0 -12px; }
  .rh .rh-bkknob::after { left: 10px; top: 5px; height: 14px; }
  .rh .rh-bkshare { grid-template-columns: minmax(0, 1fr); }
  .rh .rh-bkcols p.rh-bklegend { margin-left: 0; }
  .rh .rh-bkcols .rh-bkshare p { grid-column: 1; }
  .rh .rh-bkstart { justify-content: flex-start; }
  .rh .rh-bkl > details > summary { min-height: 40px; }
  .rh .rh-bkseg span { padding: 9px 18px; }
  .rh .rh-bkknob.rh-bkfar::after { left: 5px; top: 8px; width: 6px; height: 6px; border-width: 2px 2px 0 0; }
  .rh .rh-bkknob.rh-bkfar.rh-bkdown::after { left: 11px; }
  .rh .rh-bkbody td, .rh .rh-bkbody th { padding-left: 5px; padding-right: 5px; }
  .rh .rh-bkbody td small { white-space: normal; }
  .rh details:is([data-k="bk-deep"], [data-k="bk-crisis"]) td small { white-space: nowrap; }  /* each note on one line */
  .rh details[data-k="bk-deep"] .rh-bkpm { display: block; }  /* but the error under its gap: four columns fit so */
  .rh details:is([data-k="bk-deep"], [data-k="bk-crisis"]) table.rh-fit td:first-child { min-width: 6.5em; }  /* 360px */
  .rh details[data-k="bk-deep"] td:first-child small.rh-bkslow { white-space: normal; }  /* a note on one line is too wide */
  .rh details[data-k="bk-deep"] td small.rh-bkpaper { white-space: normal; word-break: keep-all; }  /* 10 条 / 按纸面 */
  /* the falls of the share market: a date, then two cells a line, the basket beside 旧底仓 */
  .rh .rh-bkbody .rh-bkfalls table.rh-stack tr:not(.rh-h) { display: grid; grid-template-columns: minmax(0, 1.12fr) minmax(0, 1fr); column-gap: 6px; }
  .rh .rh-bkbody .rh-bkfalls table.rh-stack td:first-child { grid-column: 1 / -1; position: static; font-weight: 600; }
  .rh .rh-bklong { display: none; }
  .rh .rh-bkbody td:first-child, .rh .rh-bkbody th:first-child { position: sticky; left: 0; z-index: 1; min-width: 6.5em;
    white-space: normal; background: var(--desk-sheet); }  /* the row's name stays while the numbers scroll */
  .rh .rh-bkbody th:first-child { background: var(--bg2); }
}
@media (prefers-reduced-motion: reduce) {
  .rh .rh-bkres { transition: none; }
  .rh .rh-bkknob, .rh .rh-bktrail { animation: none; }
}
"""


SCRIPT = """
(function(){
  var form = document.getElementById("rh-bk"), out = document.getElementById("rh-bkout");
  var live = document.getElementById("rh-bklive");
  // the true minus sign also in what the browser writes: the chart's hover boxes and tables, the moving numbers
  var SIGN = /(^|[^A-Za-z0-9_./-])-(?=[0-9])/g;
  function minus(n){
    if (n.nodeType === 3 && !/^(SCRIPT|STYLE)$/.test(n.parentNode && n.parentNode.nodeName)) {
      var t = n.nodeValue.replace(SIGN, "$1\u2212"); if (t !== n.nodeValue) n.nodeValue = t;
    } else if (n.nodeType === 1 && !/^(SCRIPT|STYLE)$/.test(n.nodeName)) Array.prototype.forEach.call(n.childNodes, minus);
  }
  if (window.MutationObserver) {
    new MutationObserver(function(list){
      list.forEach(function(m){
        if (m.type === "characterData") minus(m.target); else Array.prototype.forEach.call(m.addedNodes, minus);
      });
    }).observe(document.body, {subtree: true, childList: true, characterData: true});
    minus(document.body);
  }
  if (!form || !out || !window.fetch) return;
  var turn = 0, wait = 0, picked = null, still = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  var head = document.querySelector(".rh-top");
  function headed(){ if (head) document.getElementById("rh").style.setProperty("--bktop", head.offsetHeight + "px"); }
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
  // the shared chart draws itself. On top of it: the basket's line softly filled, and each shown line named where
  // it ends. A name clicked or another start date draws it anew, and it is dressed again
  function dress(){
    var box = out.querySelector(".rh-bkpic"), gd = document.getElementById("bkchart_fig");
    if (!box || !gd || !gd.on || !window.Plotly || gd.rhDressed) return;
    gd.rhDressed = true;
    var names = JSON.parse(box.getAttribute("data-short") || "{}");
    function go(){
      var data = gd.data || [], at = -1, lo = Infinity, hi = -Infinity, ends = [];
      if (data.rhDone) return;  // a new drawing brings a new list of lines
      data.forEach(function(t, n){
        if (t.yaxis !== "y" || t.visible === "legendonly" || t.visible === false) return;
        t.y.forEach(function(v){ if (v !== null) { lo = Math.min(lo, v); hi = Math.max(hi, v); } });
        var key = String(t.meta).slice(2);
        if (key === "basket" || (key === "pool" && at < 0)) at = n;
        ends.push({key: key, line: t, x: t.x[t.x.length - 1], y: t.y[t.y.length - 1], color: t.line.color});
      });
      if (!ends.length) return;
      data.rhDone = true;
      var pad = (hi - lo) * 0.07, range = [lo - pad, hi + pad], wide = gd.clientWidth > 640;
      var line = at < 0 ? ends[0].line : data[at], first = line.x[0], last = line.x[line.x.length - 1];
      // the chart's own caption names the first panel, so the panel's label goes
      var notes = (gd.layout.annotations || []).filter(function(a){ return !a.rhEnd && String(a.text).indexOf("1 元长成") !== 0; });
      if (wide) {
        var per = gd._fullLayout._size.h * (gd.layout.yaxis.domain[1] - gd.layout.yaxis.domain[0]) / (range[1] - range[0]);
        var above = -Infinity;
        ends.sort(function(a, b){ return a.y - b.y; }).forEach(function(e){
          var px = Math.max((e.y - range[0]) * per, above + 18);
          above = px;
          notes.push({rhEnd: true, xref: "x", x: e.x, yref: "y", y: range[0] + px / per, xanchor: "left", xshift: 6, showarrow: false,
            text: '<span style="color:' + e.color + '">●</span> ' + (names[e.key] || e.key), font: {size: 13, color: "#18202c"}});
        });
      }
      var lay = {"yaxis.range": range, "xaxis.range": [first, last], "margin.r": wide ? 104 : 10, annotations: notes};
      if (at < 0) { Plotly.relayout(gd, lay); return; }  // the market's line alone is not filled
      var c = String(line.line.color), tint = /^#[0-9a-fA-F]{6}$/.test(c) ?
        "rgba(" + [1, 3, 5].map(function(n){ return parseInt(c.substr(n, 2), 16); }).join(",") + ",0.08)" : "rgba(31,95,191,0.07)";
      Plotly.update(gd, {fill: "tozeroy", fillcolor: tint}, lay, [at]);
    }
    gd.on("plotly_afterplot", go);
    go();
  }
  // the three large numbers move from what stood there to what stands there now
  function numbers(){
    var got = {};
    out.querySelectorAll("[data-n]").forEach(function(d){ got[d.getAttribute("data-n")] = parseFloat(d.getAttribute("data-v")); });
    return got;
  }
  // the number itself: what stands after the words that only a screen reader reads
  function figure(d){
    return Array.prototype.filter.call(d.childNodes, function(n){ return n.nodeType === 3; }).pop();
  }
  function move(was){
    if (still) return;
    var cells = Array.prototype.filter.call(out.querySelectorAll("[data-n]"), function(d){
      var a = was[d.getAttribute("data-n")];
      return a !== undefined && a !== parseFloat(d.getAttribute("data-v")) && figure(d);
    });
    var from = cells.map(function(d){ return was[d.getAttribute("data-n")]; });
    var texts = cells.map(figure), said = texts.map(function(t){ return t.nodeValue; }), start = null;
    function step(now){
      if (start === null) start = now;
      var k = Math.min(1, (now - start) / 250), eased = 1 - Math.pow(1 - k, 3);
      cells.forEach(function(d, n){
        var v = from[n] + (parseFloat(d.getAttribute("data-v")) - from[n]) * eased;
        texts[n].nodeValue = k === 1 ? said[n] : d.getAttribute("data-f") === "pct" ? (100 * v).toFixed(1) + "%" : v.toFixed(2);
      });
      if (k < 1) requestAnimationFrame(step);
    }
    if (cells.length) requestAnimationFrame(step);
  }
  // the scripts of new results, one after the other; the library only where the page does not have it yet
  function run(then){
    var list = Array.prototype.slice.call(out.querySelectorAll("script"));
    (function next(){
      var s = list.shift();
      if (!s) return then();
      var n = document.createElement("script"), far = s.getAttribute("src");
      if (far && window.Plotly) { s.remove(); return next(); }
      if (far) { n.src = far; n.onload = next; n.onerror = next; } else n.textContent = s.textContent;
      s.replaceWith(n);
      if (!far) next();
    })();
  }
  // 拆开看这个篮子 is worked out when its fold is opened, for the basket then ticked
  var LAZY = {"bk-deep": "deep", "bk-crisis": "crisis"};  // the folds computed when they are opened
  function deeper(){
    Object.keys(LAZY).forEach(function(k){
      var fold = out.querySelector('details[data-k="' + k + '"]');
      if (!fold || !fold.open) return;
      var body = fold.querySelector(".rh-bkbody"), q = query();
      if (body.getAttribute("data-q") === q) return;
      body.setAttribute("data-q", q);
      body.textContent = "正在算…";
      fetch("/basket?part=" + LAZY[k] + "&" + q).then(function(r){ if (!r.ok) throw new Error(r.status); return r.text(); })
        .then(function(text){
          if (body.getAttribute("data-q") === q) { body.innerHTML = text; body.style.minHeight = ""; }
        })
        .catch(function(){ if (body.getAttribute("data-q") !== q) return; body.removeAttribute("data-q");
          body.textContent = "没算出来：收起这一栏再打开，试一次。"; body.style.minHeight = ""; });
    });
  }
  out.addEventListener("toggle", deeper, true);  // the event of a fold does not bubble
  function load(toAnswer){
    var q = query(), mine = ++turn, at = window.scrollY, on = document.activeElement;
    var way = out.contains(on) && on.name === "w" ? on.value : "";
    var open = Array.prototype.map.call(out.querySelectorAll("details[data-k][open]"), function(d){ return d.getAttribute("data-k"); });
    var tall = {};
    Object.keys(LAZY).forEach(function(k){
      var shown = out.querySelector('details[data-k="' + k + '"][open] .rh-bkbody');
      if (shown) tall[k] = shown.offsetHeight;
    });
    out.setAttribute("aria-busy", "true"); live.textContent = "正在算…";
    fetch("/basket?part=1&" + q).then(function(r){ if (!r.ok) throw new Error(r.status); return r.text(); })
      .then(function(text){
        if (mine !== turn) return;
        var was = numbers();
        out.style.minHeight = out.offsetHeight + "px";  // the page does not shrink, and jump, while the chart is drawn
        out.querySelectorAll(".js-plotly-plot").forEach(function(d){ window.Plotly && Plotly.purge(d); });
        out.innerHTML = text;
        out.querySelectorAll("details[data-k]").forEach(function(d){ if (open.indexOf(d.getAttribute("data-k")) >= 0) d.open = true; });
        Object.keys(tall).forEach(function(k){
          var held = out.querySelector('details[data-k="' + k + '"] .rh-bkbody');
          if (held && tall[k]) held.style.minHeight = tall[k] + "px";  // until it is computed again
        });
        run(function(){
          if (mine !== turn) return;
          dress(); move(was); out.style.minHeight = "";
          out.removeAttribute("aria-busy"); live.textContent = "";
          history.replaceState(null, "", "/basket?" + q);
          var again = way && out.querySelector('input[name=w][value="' + way + '"]');
          if (again) again.focus({preventScroll: true});
          // on a narrow screen the list stands under the answer: go up to it
          if (toAnswer && window.matchMedia && matchMedia("(max-width: 1100px)").matches)
            out.scrollIntoView({block: "start", behavior: still ? "auto" : "smooth"});
          else window.scrollTo(0, at);
          look();
        });
      }).catch(function(){ if (mine === turn) location.href = "/basket?" + q; });
  }
  form.addEventListener("change", function(e){
    if (e.target.name === "all" && !e.target.checked)
      form.querySelectorAll(".rh-bkt-rest input").forEach(function(i){ i.checked = false; });
    if (e.target.name === "s") picked = e.target.closest("li") || e.target.closest("label");
    load(e.target.name === "s");
  });
  out.addEventListener("change", function(e){ if (e.target.name === "w") load(); });
  // where the chart starts: our own control sets the shared chart's date
  out.addEventListener("input", function(e){
    if (e.target.id !== "bkrange") return;
    var day = JSON.parse(e.target.getAttribute("data-d"))[+e.target.value], pick = document.getElementById("bkchart_start");
    document.getElementById("bkfromsay").textContent = day.slice(0, 7);
    var note = out.querySelector(".rh-bkfromnote");
    if (note) note.hidden = +e.target.value === 0;
    e.target.setAttribute("aria-valuetext", day.slice(0, 7));
    if (!pick) return;
    pick.value = day;
    clearTimeout(wait);
    wait = setTimeout(function(){ pick.dispatchEvent(new Event("change")); }, 40);
  });
  var reset = form.querySelector(".rh-bkreset");
  if (reset) reset.addEventListener("click", function(e){
    e.preventDefault();
    var pool = JSON.parse(reset.getAttribute("data-pool"));
    form.querySelectorAll("input[name=s]").forEach(function(i){ i.checked = pool.indexOf(i.value) >= 0; });
    var first = reset.getAttribute("data-way");  // and the way of sharing goes back to the first one
    Array.prototype.forEach.call(form.elements, function(i){
      if (i.name === "w") { if (i.type === "radio") i.checked = i.value === first; else i.value = first; }
    });
    picked = null;
    load(true);
  });
  function bring(to, block){ to.scrollIntoView({block: block, behavior: still ? "auto" : "smooth"}); }
  out.addEventListener("click", function(e){
    // back to the strategy ticked last, not to the top of the list
    if (picked && e.target.closest(".rh-bkjump")) { e.preventDefault(); bring(picked, "center"); return; }
    var kept = e.target.closest(".rh-bkkeptlink") && out.querySelector("#rh-bkkept");
    if (kept) {
      var shut = kept.closest("details");
      e.preventDefault();
      if (shut) shut.open = true;
      bring(kept, "start");
      return;
    }
    var b = e.target.closest("button[data-do]");
    if (!b) return;
    b.disabled = true;
    send(b.getAttribute("data-do"), b.getAttribute("data-basket")).then(function(){ load(); }).catch(function(err){
      b.disabled = false; b.textContent = (b.getAttribute("data-do") === "drop" ? "没拿掉：" : "没存上：") + err.message;
    });
  });
  // the list ends where the window ends, so that its fade shows that it goes on; on a narrow screen it runs with the page
  function fit(){
    if (window.matchMedia && matchMedia("(max-width: 1100px)").matches) { form.style.maxHeight = ""; return; }
    var top = Math.max(form.getBoundingClientRect().top, head ? head.offsetHeight : 96);
    form.style.maxHeight = Math.max(240, window.innerHeight - top - 8) + "px";
  }
  headed();
  fit();
  window.addEventListener("resize", function(){ headed(); fit(); });
  window.addEventListener("scroll", fit, {passive: true});
  dress();
  look();
})();
"""
