"""One sentence on every card with a saved curve: what is strong about it, and what is weak (G282, owner 2026-12-23).

The owner asked, on each card, why it passes: a smaller drawdown, a higher Sharpe ratio, a low correlation with the
market, or a return that does not fall when the market does. Four numbers answer that. Each is read against the S&P 500
(SPY) over the card's own days, both above cash and both at 10% volatility a year, so no line looks good because it
takes more or less risk:

- Sharpe ratio;
- maximum drawdown;
- correlation of the monthly returns with SPY's;
- the average month in the tenth of the months in which SPY did worst.

Everything comes from the saved daily returns, so a new run gets its sentence without anyone writing it. The sentence
describes one recorded history. It is not a test, and the card's 达标 / 不达标 stays what its own test said.

A screen draws its long-short book. The same run also saved a long-only book; when the strength in falling markets
is not in that one, the sentence says so. Where a study booked that long-only book again because the saved one had a
fault (``basket_faults.yaml``, ``corrected``), the corrected days are read.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

#: the checkout this module is in: the corrected books are committed files
from alpha_research.portfolio import at_close

REPO = Path(__file__).resolve().parents[3]
SPY = "data_lake/clean/yfinance/bars/etf_us/1d/symbol=SPY/part-000.parquet"
TARGET = 0.10  # volatility a year of every line that is compared
WORST = (
    0.10  # the share of months, SPY's worst, that stands for "the market falls hard"
)
MIN_WORST = 8  # with fewer such months the average says nothing
EARNS = 0.10  # below this Sharpe ratio a card earns next to nothing: cash does not fall with the market either
GAP = 0.15  # Sharpe ratios closer than this are called the same
SMALLER = 0.80  # a drawdown of at most this share of SPY's is called smaller
DEEPER = 1.25


@dataclass
class Facts:
    """The four numbers of one book beside SPY's, over the same days."""

    sharpe: Optional[float]
    dd: Optional[float]
    corr: Optional[float]
    worst: Optional[
        float
    ]  # average month while SPY did worst; None with too few months
    up: int  # how many of those months the book ended up
    n: int  # how many months those are
    mkt_sharpe: Optional[float]
    mkt_dd: Optional[float]
    mkt_worst: Optional[float]

    @property
    def share(self) -> Optional[float]:
        """The part of SPY's fall the book took in those months; below 0 it gained."""
        if self.worst is None or not self.mkt_worst:
            return None
        return self.worst / self.mkt_worst


@dataclass
class Edge:
    """The sentence of one card, in parts, with the numbers behind it."""

    why: str = ""  # what its own test found, for a card that can go into the pool
    strong: List[str] = field(default_factory=list)
    weak: List[str] = field(default_factory=list)
    facts: Optional[Facts] = None
    long_only: Optional[Facts] = None  # the long-only book of the same run

    @property
    def parts(self) -> List[Tuple[str, str]]:
        """The sentence as (label, words); an empty label where the words need none."""
        out = [("为什么过", self.why)] if self.why else []
        if self.strong:
            out.append(("强在", "，".join(self.strong)))
            if self.weak:
                out.append(("弱在", "，".join(self.weak)))
        else:
            out.append(("", "，".join(["没有明显的强项", *self.weak])))
        return out

    @property
    def text(self) -> str:
        """The sentence without markup."""
        return "；".join(
            f"{label}：{words}" if label else words for label, words in self.parts
        )


def _sharpe(x) -> Optional[float]:
    sd = float(x.std())
    return float(x.mean() / sd * 252**0.5) if sd > 1e-9 else None


def _drawdown(x) -> float:
    g = (1 + x).cumprod()
    return float((g / g.cummax() - 1).min())


def _months(x):
    return (1 + x).groupby(x.index.to_period("M")).prod() - 1


def measure(book, market) -> Optional[Facts]:
    """The four numbers of ``book``; both series are daily returns above cash. None without enough common days."""
    import pandas as pd

    book = book.dropna()
    held = book[book.abs() > 1e-12]
    if len(held) < 252:
        return None
    book = book.loc[held.index[0] :]
    market = market.loc[book.index[0] : book.index[-1]].dropna()
    if len(market) < 252 or float(market.std()) < 1e-9 or float(book.std()) < 1e-9:
        return None
    mine = book * (TARGET / (float(book.std()) * 252**0.5))
    spy = market * (TARGET / (float(market.std()) * 252**0.5))
    m = pd.concat([_months(mine), _months(spy)], axis=1, keys=["mine", "spy"]).dropna()
    n = round(len(m) * WORST)
    bad = m.nsmallest(n, "spy")
    enough = n >= MIN_WORST
    return Facts(
        sharpe=_sharpe(book),
        dd=_drawdown(mine),
        corr=float(m["mine"].corr(m["spy"])) if len(m) > 12 else None,
        worst=float(bad["mine"].mean()) if enough else None,
        up=int((bad["mine"] > 0).sum()) if enough else 0,
        n=n if enough else 0,
        mkt_sharpe=_sharpe(market),
        mkt_dd=_drawdown(spy),
        mkt_worst=float(bad["spy"].mean()) if enough else None,
    )


def _in_falls(f: Facts) -> str:
    """'gains', 'flat', 'half', 'falls' or '' (not known): what the book does while the market falls hard."""
    s = f.share
    if s is None:
        return ""
    if s <= -0.25 and f.up * 2 > f.n:
        return "gains"
    if s < 0.25:
        return "flat"
    return "half" if s <= 0.55 else "falls"


def judge(
    f: Facts,
    rival: Optional[float] = None,
    long_only: Optional[Facts] = None,
    why: str = "",
    rival_zh: str = "自己的对照",
) -> Edge:
    """The sentence. ``rival`` is the Sharpe ratio of the line the card has to beat, when it has one, ``rival_zh`` its name."""
    e = Edge(why=why, facts=f, long_only=long_only)
    own, spy = f.sharpe or 0.0, f.mkt_sharpe or 0.0
    earns = own >= EARNS
    falls = _in_falls(f)
    if falls == "gains":
        e.strong.append("标普大跌时反而赚")
    elif falls == "flat" and earns:
        e.strong.append("标普大跌时几乎不跟着跌")
    elif falls == "half" and earns:
        e.strong.append("标普大跌时只跌一半左右")
    deep = f.dd / f.mkt_dd if f.dd is not None and f.mkt_dd else None
    if deep is not None and deep <= SMALLER and earns:
        e.strong.append("回撤也小" if e.strong else "回撤比标普小")
    if own >= spy + GAP:
        e.strong.append("赚得也比标普多" if e.strong else "同样波动下赚得比标普多")
    if not e.strong and earns and f.corr is not None and abs(f.corr) < 0.2:
        e.strong.append("和标普不同步")

    if own < -0.05:
        e.weak.append("长期还不如放现金")
    elif not earns:
        e.weak.append("长期和放现金差不多")
    elif own < spy - GAP:
        e.weak.append("赚得比标普少")
    elif rival is not None and own < rival + 0.05:
        gap = [" " if t.isascii() else "" for t in (rival_zh[:1], rival_zh[-1:])]
        e.weak.append(f"没比{gap[0]}{rival_zh}{gap[1]}赚得多")
    elif own < spy + 0.05:
        e.weak.append("没比标普多赚")
    if falls in ("gains", "flat") and e.strong and long_only is not None:
        also = _in_falls(long_only)
        if also in ("half", "falls"):
            e.weak.append("只做多的版本照样跟着跌" if also == "falls" else "只做多的版本还是会跌一些")
    if len(e.weak) < 2 and falls == "falls":
        e.weak.append("标普大跌时照样跌")
    if len(e.weak) < 2 and earns and deep is not None and deep >= DEEPER:
        e.weak.append("回撤比标普深")
    return e


# what a recorded pass of each kind of test says about the card, in plain words. A condition test's line names no
# result on purpose: what it compares (falls, or rank correlation) differs between specs.
WHY_XS = "排在前面的，后来确实涨得更多"
WHY_TS = "信号能预测后来的涨跌"
WHY_GATE = "加上开关后，大跌的月份少亏很多"
WHY_GATE_IC = "加上开关后，打分预测得更准"


def passed_for(runs: Iterable[Dict], card: str, metric=lambda run: "") -> str:
    """What the card's own passed tests found; '' when none passed. ``metric`` names what a condition test compared."""
    found: List[str] = []
    for r in runs:
        name = str(r.get("signal_id", ""))
        if not name or card not in (r.get("ideas") or ()) or r.get("verdict") != "PASS":
            continue
        if name.startswith("cond_"):
            kind = metric(r)
            said = {"crisis_month_mean": WHY_GATE, "delta_ic": WHY_GATE_IC}.get(
                kind, ""
            )
        else:
            said = WHY_XS if "_xs_" in name else WHY_TS
        if said and said not in found:
            found.append(said)
    return "，".join(found)


def _metric(data: Path):
    def read(run: Dict) -> str:
        file = (
            data
            / "signal_runs"
            / str(run["signal_id"])
            / str(run["spec_hash"])
            / "condition_eval.json"
        )
        try:
            return str(
                json.loads(file.read_text(encoding="utf-8"))["primary"]["metric"]
            )
        except (OSError, ValueError, KeyError, TypeError):
            return ""

    return read


def _above_cash(c: Any, daily, bills):
    if c.above_cash:
        return daily
    cash = c.cash if c.cash is not None else bills(daily.index)
    return daily - cash.reindex(daily.index).fillna(0.0)


def attach(
    covers: Dict[str, Any], rows: Sequence[Any], runs: Sequence[Dict], reader: Any
) -> None:
    """Give every cover with a curve its sentence (``cover.edge``). A file that cannot be read leaves the card without."""
    import pandas as pd

    root = Path(reader.data).parent
    try:
        raw = pd.read_parquet(root / SPY, columns=["session_date", "ret_total"])
        spy = pd.Series(
            raw["ret_total"].astype(float).to_numpy(),
            index=pd.to_datetime(raw["session_date"]),
        ).sort_index()
        bills = reader.bills(spy.index)
        if bills is None:
            return
        spy = spy - bills
    except (OSError, KeyError, ValueError):
        return
    outcome = {r.id: r.outcome for r in rows}
    how = {r.id: getattr(r, "how", "") for r in rows}
    for card, c in covers.items():
        if c.daily is None or c.problem or c.sandbox:  # a sandbox run is not a result
            continue
        try:
            facts = measure(_above_cash(c, c.daily, reader.bills), spy)
            if facts is None:
                continue
            if (
                c.same_vol
            ):  # the numbers printed on the card are the ones the sentence reads
                facts.sharpe, facts.dd = c.drawn_sharpe, c.drawn_dd
            why = (
                passed_for(runs, card, _metric(Path(reader.data)))
                if outcome.get(card) == "pass"
                else ""
            )
            if why and how.get(
                card
            ):  # what the pass turned out to rest on, written by hand
                why = f"{why}，{how[card]}"
            c.edge = judge(
                facts,
                c.bench_sharpe,
                _long_only(c, Path(reader.data), spy),
                why,
                c.bench_zh.partition("：")[2] or "自己的对照",
            )
        except (OSError, KeyError, ValueError, TypeError):
            continue


def _long_only(c: Any, data: Path, spy) -> Optional[Facts]:
    """The four numbers of the long-only book a screen saved beside its long-short one."""
    path = data / c.path
    if path.name != "portfolio_signal.parquet":
        return None
    for name in ("portfolio_long_flat.parquet", "portfolio_top_*.parquet"):
        for p in sorted(path.parent.glob(name)):
            # marked at the close and above cash already, like the signal book
            got = at_close.mark_file(p, corrected=_corrected_days(p))
            return None if got.daily is None else measure(got.daily, spy)
    return None


def _corrected(saved: Path):
    """The net days of :func:`_corrected_days`, as the study booked them; None when there are none."""
    days = _corrected_days(saved)
    return None if days is None else days["net"]


def _corrected_days(saved: Path):
    """The days (net, exposure) a study booked again for a saved book with a known fault; None when there are none, or
    a re-run of the run (``stages_v<n>``) stands in its place."""
    import pandas as pd

    from alpha_research.research_pack.home import (  # basket imports this package's state
        basket,
    )

    stages = saved.parents[1]
    if stages.name != "stages":
        return None
    run = f"{stages.parents[1].name}@{stages.parent.name[:12]}"
    fault = (basket.known_faults(b"") or {}).get(run)
    file = (fault or {}).get("corrected", {}).get(saved.stem.removeprefix("portfolio_"))
    if not file:
        return None
    days = pd.read_csv(REPO / file, index_col=0, parse_dates=True)
    return days[["net", "exposure"]].dropna()
