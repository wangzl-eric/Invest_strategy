"""The return curve on each strategy card, read from the saved recorded run (G213).

**Drawn at the same volatility (G275, 2026-12-23; DX160, DX162).** The owner: "好多研究我们都没有用 target volatility 去
benchmark，是不是我们忘了呀？" Of the 24 covers with a line to beat, 14 drew the two lines at different volatility, up to 3.5
times apart. Now every line is its daily return above cash times one number that brings
it to 10% volatility a year (:func:`knowledge.shared.book_chart.to_volatility`), and the Sharpe and drawdown under the cover are
those of the drawn line. The files, verdicts and recorded numbers do not change. Where the bill rate is not at hand (no data
lake), a total-return run is drawn as saved and nothing says 10%.

**Drawn from the first day with a position on (G277, 2026-12-23).** A screen saves days before its data allow a first trade;
IDEA-017 has ten such years. Drawn, they are a flat line, and in the 10% they lift the trading years above it. So both lines,
the 10% and the numbers under the cover start on the book's first return above cash that is not 0. The recorded Sharpe and
drawdown stay as they are.

No run is computed again. A card's cover comes from one recorded run, in this order: the pool's latest run for the
card, a formal review that names the card, a screen or condition test that passed, the one whose folder holds the card's
backtest page (so that cover and report show the same run, G233), the latest one, then a run entered late (G200). The
curve is the saved daily return series of that run:

========== ============================================== =============================================================
run        the curve                                      the line it has to beat (thin, grey)
========== ============================================== =============================================================
screen     ``stages/05_portfolio/portfolio_signal`` net    ``portfolio_equal_weight`` net: the ETFs with a score, held equally
condition  ``stages/05_portfolio/returns_gated``           ``returns_ungated`` at the recorded vol match ``k``, the rest at
                                                           the bill rate: the pair the test compared
review     ``equity_curve.parquet`` of the run             the fixed mix the review compared with (60/40), from the prices the
                                                           run saved, when it gives the recorded Sharpe; else the cover says
                                                           that no daily series of it was saved
late run   a daily series the registry names (G237), else none  the registry's ``<run>#对照`` series of the same file
========== ============================================== =============================================================

A run with a known fault whose book a study computed again (``basket_faults.yaml``, ``corrected``) is drawn with the
corrected days, and the cover says so with the recorded Sharpe ratio (G302).

**Marked at the close (G314, DX218).** A screen books from one open to the next; both its lines are drawn with the same
trades marked at each close (:func:`alpha_research.portfolio.at_close.mark_file`), as every other book. The Sharpe ratio
under the cover is that of the drawn line; the recorded one, on the card's page, stays as recorded. A book that cannot be
marked has no curve and the cover says why.

A late run's study logs numbers only. When the lineage registry (``models.yaml``) gives the run a ``curve``
(``<repo path>#<column>[:excess][@<from>:<to>]``, a committed CSV or CSV.gz of daily returns), the cover reads that saved
column as the file holds it: a total return, or with ``:excess`` a return above cash already; its note says which. Where a
recorded number is on another basis (the holdout Sharpe is on returns above cash) the cover says that too, with the raw
line's own number beside it.

Sharpe, max drawdown and the verdict come from the same run: the files the run wrote (``signal_eval.json``,
``condition_eval.json``, ``metrics.json``, the study's log line). A screen's max drawdown is read off its saved daily
series, since the screen did not write one. A run whose curve file is missing or unreadable says so and is not rebuilt.
Every curve drawn has a model id in the lineage registry (G146); the registry's ``run`` field ties the two.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from alpha_research.lineage.registry import EXCESS
from alpha_research.portfolio import at_close

KIND_ZH = {
    "review": "总评审",
    "screen": "检验",
    "condition": "条件检验",
    "late": "研究里的一次检验",  # entered in the ledger afterwards (G200)
}
MISSING = "曲线文件缺失"
LAKE_BILLS = "data_lake/clean/fred/macro/global/native/series_id=DTB3/part-000.parquet"
SIXTY_FORTY = "M-001"  # the 60/40 of SPY and IEF in the lineage registry
POINTS = 160  # points kept per cover; the curve is cut to month ends first


@dataclass
class Cover:
    """The cover of one card: one recorded run, its curve and its three numbers."""

    card: str
    run: str  # signal_id@hash12, a review's run id, or a late row's run id
    kind: str  # review | screen | condition | late
    table: str  # the ledger the run is recorded in
    date: str  # the day the run was recorded (YYYY-MM-DD)
    verdict: str
    sharpe: Optional[float] = None
    max_dd: Optional[float] = None
    dd_read: bool = False  # read off the saved daily returns: the record gives none
    sharpe_basis: str = ""  # what the Sharpe is of
    path: str = ""  # the curve file, relative to data/
    problem: str = ""  # '' or why there is no curve
    note: str = ""  # one line about the comparison line
    bench_zh: str = "对照"  # its name in the colour key
    told: str = (
        ""  # the comparison's recorded Sharpe in words, when its line cannot be drawn
    )
    traded_from: str = (
        ""  # the first day with a position, when the run saved days before it
    )
    sandbox: bool = False  # a train-sandbox run: shown only with its label (Q8 of the reporting charter is open)
    model: str = ""  # the curve's id in the lineage registry
    bench_model: str = ""
    model_name: str = ""  # the registry's name of the model, read with the registry of the same commit
    bench_name: str = ""
    model_short: str = ""  # what the legend and the table write after the id
    bench_short: str = ""
    span: Tuple[str, str] = ("", "")
    replay: Tuple[str, str] = (
        "",
        "",
    )  # months of its whole-share replay, from its record
    curve: List[Tuple[str, float]] = field(
        default_factory=list
    )  # month-end growth of 1
    bench: List[Tuple[str, float]] = field(default_factory=list)
    daily: Optional[
        object
    ] = None  # the daily returns (pandas), kept for the topic page's chart
    bench_daily: Optional[object] = None
    above_cash: bool = False  # the saved returns are above cash already (a screen's)
    cash: Optional[object] = None  # daily bill rate of a run saved as total return
    mended: str = ""  # said beside the numbers when the drawn book is not the recorded one but its correction
    same_vol: bool = (
        False  # curve and bench are above cash, each at 10% volatility a year
    )
    mult: Optional[float] = None  # the multiple that took the book there
    bench_mult: Optional[float] = None
    drawn_sharpe: Optional[float] = None  # of the drawn line, above cash
    drawn_dd: Optional[float] = None  # its max drawdown
    bench_dd: Optional[float] = None
    bench_sharpe: Optional[float] = None
    edge: Optional[
        object
    ] = None  # what is strong and weak about it (strengths.Edge, G282)

    @property
    def kind_zh(self) -> str:
        return KIND_ZH.get(self.kind, self.kind)


#: how a legend names a run whose registry entry gives no ``short``: by what its full name says it is
_SHORT = (
    ("不加门控", "不加门控"),
    ("加门控", "加门控"),
    ("：信号组合", "信号组合"),
    ("等额", "同一批等额做多"),
    ("60/40", "60/40 股债"),
)


def short_model(m: Dict) -> str:
    """The short name of one entry of the lineage registry: its own ``short``, else read off its name, so that a new
    screen's two lines are named without anyone writing them down."""
    if m.get("short"):
        return str(m["short"])
    name = str(m.get("name", ""))
    for said, short in _SHORT:
        if said in name:
            return short
    from alpha_research.research_pack.home.figures import brief

    return brief(name).split("：")[0]


def held(above_cash):
    """The first day a book holds something: its first return above cash that is not 0 (its first day if none is)."""
    return (above_cash.fillna(0.0).abs() > 1e-9).idxmax()


def waited(saved, first) -> bool:
    """Whether the days before the first position are worth a word: more than a month of them."""
    return (first - saved).days > 31


def _growth(daily) -> List[Tuple[str, float]]:
    g = (1 + daily.fillna(0)).cumprod()
    m = g.groupby([g.index.year, g.index.month]).tail(1)
    if len(m) > POINTS:
        step = -(-len(m) // POINTS)
        m = m.iloc[list(range(0, len(m) - 1, step)) + [len(m) - 1]]
    return [(f"{d:%Y-%m-%d}", round(float(x), 5)) for d, x in m.items()]


def _max_dd(daily) -> float:
    g = (1 + daily.fillna(0)).cumprod()
    return float((g / g.cummax() - 1).min())


class Reader:
    """Reads saved runs under ``data/``; files are read again only when they change."""

    def __init__(self, data: Path):
        self.data = data
        self._cache: Dict[Tuple[str, int], object] = {}

    def _parquet(self, path: Path):
        import pandas as pd

        key = (str(path), path.stat().st_mtime_ns)
        if key not in self._cache:
            self._cache[key] = pd.read_parquet(path)
        return self._cache[key]

    def _json(self, path: Path) -> dict:
        return json.loads(path.read_text(encoding="utf-8"))

    def _bill_rate(self, folder: Path, index):
        """Bill rate per session from the run's own saved DTB3, as ``signals.condition`` pays it on idle money."""
        rate = self._parquet(folder / "stages/01_data/fred.value.parquet")["DTB3"]
        rate = rate.reindex(index.union(rate.index)).ffill().reindex(index)
        return (rate / 100.0 / 252).fillna(0.0)

    def bills(self, index):
        """The same rate from the lake, for a run or a page that saved none; None where there is no lake (CI)."""
        file = self.data.parent / LAKE_BILLS
        if not file.exists():
            return None
        rate = self._parquet(file).set_index("date")["value"].astype(float)
        rate = rate.reindex(index.union(rate.index)).ffill().reindex(index)
        return (rate / 100.0 / 252).fillna(0.0)

    def _replay_months(self, folder: Path) -> Tuple[str, str]:
        """The months a run's replay in whole shares covers, from its ``native.json``; ('', '') when it saved none."""
        try:
            books = self._json(folder / "stages/05b_native/native.json")
            windows = [b["window"] for b in books.values() if b.get("window")]
            return min(w[0] for w in windows)[:7], max(w[1] for w in windows)[:7]
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
            return "", ""

    def _booked_again(self, c: Cover, book):
        """The signal book of a run with a known fault, with the days a study booked again (``basket_faults.yaml``,
        ``corrected``), as the card's strengths and the basket already read it (G302): line, Sharpe ratio and drawdown
        are then the corrected ones and the cover says what the record has. Any other book comes back as saved.
        """
        import pandas as pd

        from alpha_research.research_pack.home import (
            strengths,  # it imports this module
        )

        again = strengths._corrected(self.data / c.path)
        if again is None:
            return book
        again.index = pd.to_datetime(again.index)
        if again.index.equals(book.index) and float((again - book).abs().max()) < 1e-9:
            return book  # the fault did not touch this book (IDEA-017's long-short one)
        was, c.sharpe = c.sharpe, _sharpe(again)
        c.mended = "这本账后来改正过" + ("" if was is None else f"，当时记下的夏普是 {was:.2f}")
        c.sharpe_basis += "；" + c.mended
        return again

    # ---------------------------------------------------------------- one run
    def signal_run(self, run: Dict, card: str) -> Cover:
        rel = f"signal_runs/{run['signal_id']}/{run['spec_hash']}"
        folder = self.data / rel
        condition = (folder / "condition_eval.json").exists() or run[
            "signal_id"
        ].startswith("cond_")
        c = Cover(
            card=card,
            run=run["run"],
            kind="condition" if condition else "screen",
            table="signal_ledger",
            date=f"{run['at']:%Y-%m-%d}",
            verdict=run["verdict"],
        )
        c.replay = self._replay_months(folder)
        try:
            if condition:
                ev = self._json(folder / "condition_eval.json")
                raw = ev.get("raw", {})
                c.sharpe = raw.get("gated", {}).get("sharpe")
                c.max_dd = raw.get("gated", {}).get("max_drawdown")
                c.sharpe_basis = "加门控的账，未调波动"
                c.path = f"{rel}/stages/05_portfolio/returns_gated.parquet"
                book = self._parquet(self.data / c.path)["value"]
                base = self._parquet(
                    folder / "stages/05_portfolio/returns_ungated.parquet"
                )["value"]
                c.bench_zh = "对照：不加门控"
                match = ev.get("vol_match") or {}
                k = float(match.get("k") or 0)
                if k:
                    if match.get("de_levered") == "gated":
                        k = (
                            1 / k
                        )  # the gated book was the riskier one: lift the other to it
                    idle = (1 - k) * self._bill_rate(folder, base.index)
                    c.bench_daily = k * base + idle
                    c.note = f"灰线：不加门控的同一本账，按记录的系数 {k:.2f} 调到同样波动，" + (
                        "其余的钱按国库券利率计息" if k <= 1 else "多出的仓位按国库券利率借钱"
                    )
                else:
                    c.bench_daily = base
                    c.note = "灰线：不加门控的同一本账（记录里没有调波动的系数）"
                try:
                    c.cash = self._bill_rate(folder, book.index)
                except (OSError, KeyError):
                    c.cash = self.bills(book.index)
            else:
                ev = self._json(folder / "signal_eval.json")
                c.sharpe = (
                    ((ev.get("portfolios") or {}).get("signal") or {}).get("net") or {}
                ).get("sharpe")
                c.sharpe_basis = "信号组合扣成本后"
                c.path = f"{rel}/stages/05_portfolio/portfolio_signal.parquet"
                c.above_cash = True  # signals.evaluate takes the bill rate off every book that is not self-financing
                file = self.data / c.path
                saved = self._parquet(file)["net"]
                days = None
                if self._booked_again(c, saved) is not saved:
                    from alpha_research.research_pack.home import strengths

                    days = strengths._corrected_days(file)
                got = at_close.mark_file(file, corrected=days)
                if got.daily is None:
                    c.problem = got.reason
                    return c
                book = got.daily
                c.max_dd = _max_dd(book)
                beside = at_close.mark_file(
                    folder / "stages/05_portfolio/portfolio_equal_weight.parquet"
                )
                if beside.daily is None:
                    c.note = "没有画对照线：同一批品种等额做多的账没法按收盘价记账"
                else:
                    c.bench_zh = "对照：同一批品种等额做多"
                    c.bench_daily = beside.daily
                    c.note = "灰线：当天有打分的品种等额做多，没有打分的日子空仓；扣成本后"
        except (OSError, KeyError, ValueError) as exc:
            c.problem = f"{MISSING}（{type(exc).__name__}：{_short(exc)}）"
            return c
        self._finish(c, book)
        return c

    def review_run(self, run: Dict, card: str) -> Cover:
        rel = f"backtest_runs/{run['run']}"
        c = Cover(
            card=card,
            run=run["run"],
            kind="review",
            table="experiment_ledger",
            date=f"{run['at']:%Y-%m-%d}",
            verdict=run["verdict"],
            sharpe=run.get("sharpe"),
            sharpe_basis="评审记录的夏普",
            path=f"{rel}/equity_curve.parquet",
        )
        try:
            m = self._json(self.data / rel / "metrics.json")
            c.sharpe = m.get("sharpe_ratio", c.sharpe)
            c.max_dd = m.get("max_drawdown")
            eq = self._parquet(self.data / c.path)
            import pandas as pd

            v = eq.set_index("date")["portfolio_value"]
            v.index = pd.to_datetime(v.index)
            book = v.ffill().pct_change(fill_method=None).fillna(0.0)
        except (OSError, KeyError, ValueError) as exc:
            c.problem = f"{MISSING}（{type(exc).__name__}：{_short(exc)}）"
            return c
        c.note = "这次评审没有保存比较对象的曲线，所以只画这本账"
        try:
            self._mix(c, self.data / rel)
        except (OSError, KeyError, ValueError, TypeError):
            pass  # a review without a mix, or without its prices: the note above stands
        c.cash = self.bills(book.index)
        self._finish(c, book)
        return c

    def _mix(self, c: Cover, folder: Path) -> None:
        """The fixed mix a review compared its book with, day by day.

        The review wrote only its numbers (``benchmark_portfolio.json``). The daily line is the same weights on the
        closes the run saved, set back to the weights every day; it is drawn only when its Sharpe is the recorded one to
        0.01 and its volatility to 0.2 points, so the line is the comparison the review made and not a new one.
        """
        saved = self._json(folder / "benchmark_portfolio.json")
        mix, told = saved["mix"], saved["streams"]["mix_raw"]
        px = self._parquet(folder / "stages/01_data/prices.parquet")[list(mix)]
        daily = (
            px.ffill().pct_change(fill_method=None).mul(list(mix.values())).sum(axis=1)
        )
        daily = daily.loc[slice(*saved["window"])]
        rate = self._parquet(folder / "stages/01_data/rf_daily.parquet")["rf"]
        ours = _sharpe(daily - rate.reindex(daily.index).fillna(0.0))
        same = (
            ours is not None
            and abs(ours - told["sharpe"]) < 0.01
            and abs(float(daily.std() * 252**0.5) - told["vol"]) < 0.002
        )
        name = "/".join(f"{w * 100:g}" for w in mix.values())
        parts = "、".join(f"{t} {w * 100:g}%" for t, w in mix.items())
        if not same:
            c.note = (
                f"比较对象 {name}（{parts}）只存了汇总数（夏普 {told['sharpe']:.2f}），没有每日曲线，所以图上只画这本账"
            )
            c.told = f"对照 {told['sharpe']:.2f}（{name}，评审记录的数）"
            return
        c.bench_daily, c.bench_zh = daily, f"对照：{name}"
        c.bench_model = SIXTY_FORTY if mix == {"SPY": 0.6, "IEF": 0.4} else ""
        c.note = (
            f"灰线：{name}（{parts}），按这次运行自己存的收盘价每天配平；评审只存了它的汇总数，"
            f"记录的夏普 {told['sharpe']:.2f}，这条线也是 {ours:.2f}"
        )

    def late_run(
        self,
        run: Dict,
        card: str,
        text: Callable[[str], str],
        curves: Optional[Dict[str, str]] = None,
        blob: Optional[Callable[[str], bytes]] = None,
    ) -> Cover:
        c = Cover(
            card=card,
            run=run["run"],
            kind="late",
            table="experiment_ledger",
            date=f"{run['at']:%Y-%m-%d}",
            verdict=run["verdict"],
            sharpe=run.get("sharpe"),
            sharpe_basis="研究记录里的数",
        )
        ref = run.get("source_ref", "")
        log = ref.split("·")[-1].strip() if ref else ""
        line = _log_line(text(log) if log else "", run["at"])
        if line:
            num = line.get("number") or {}
            c.max_dd = num.get("max_dd")
            if c.sharpe is None:
                c.sharpe = num.get("sharpe")
            c.sandbox = not (line.get("trial") or "trial" in str(line.get("kind", "")))
        c.path = log
        spec = (curves or {}).get(c.run)
        if not spec or blob is None:
            c.problem = f"{MISSING}（研究只记了数字，没有保存每天的收益）"
            return c
        try:
            c.path = spec.split("#", 1)[0]
            book = series(blob, spec)
            bench_spec = (curves or {}).get(f"{c.run}#对照")
            c.above_cash = bool(book.attrs.get("above_cash"))
            if bench_spec:
                c.bench_daily = series(blob, bench_spec)
                if bool(c.bench_daily.attrs.get("above_cash")) != c.above_cash:
                    raise ValueError("the line to beat is on another basis")
                name = bench_spec.partition("#")[2].partition("@")[0]
                c.bench_zh = f"对照：{name.removesuffix(EXCESS)}"
            if not c.above_cash:
                c.cash = self.bills(book.index)
            c.note = _late_note(c, book, bool(bench_spec))
            if c.max_dd is None:
                c.max_dd = _max_drawdown(book)
                c.dd_read = True
        except (
            Exception
        ) as exc:  # noqa: BLE001 (the cover says why, as the other readers do)
            c.problem = f"{MISSING}（{type(exc).__name__}：{_short(exc)}）"
            return c
        self._finish(c, book)
        return c

    def _finish(self, c: Cover, book) -> None:
        book = book.dropna()
        if book.empty:
            c.problem = f"{MISSING}（文件是空的）"
            return
        net = book
        if not c.above_cash and c.cash is not None:
            net = book - c.cash.reindex(book.index).fillna(0.0)
        first = held(net.where(book.abs() > 1e-9, 0.0))
        if waited(book.index[0], first):
            c.traded_from = f"{first:%Y-%m-%d}"
        book = book.loc[first:]
        c.daily = book
        c.span = (f"{book.index[0]:%Y-%m-%d}", f"{book.index[-1]:%Y-%m-%d}")
        c.curve = _growth(book)
        if c.bench_daily is not None:
            b = c.bench_daily.reindex(book.index)
            c.bench_daily = b
            c.bench = _growth(b)
        if c.above_cash or c.cash is not None:
            _same_volatility(c)


def _same_volatility(c: Cover) -> None:
    """Redraw the lines above cash at 10% volatility a year; their Sharpe ratios and drawdowns go with them."""
    import pandas as pd

    from knowledge.shared.book_chart import to_volatility

    lines = {"book": c.daily}
    if c.bench_daily is not None:
        lines["bench"] = c.bench_daily
    pair = pd.DataFrame(lines).fillna(0.0)
    if not c.above_cash:
        pair = pair.sub(c.cash.reindex(pair.index).fillna(0.0), axis=0)
    drawn, k = to_volatility(pair)
    c.curve, c.mult = _growth(drawn["book"]), float(k["book"])
    c.drawn_sharpe, c.drawn_dd = _sharpe(pair["book"]), _max_dd(drawn["book"])
    if "bench" in pair:
        c.bench, c.bench_mult = _growth(drawn["bench"]), float(k["bench"])
        c.bench_sharpe, c.bench_dd = _sharpe(pair["bench"]), _max_dd(drawn["bench"])
    c.same_vol = True


def _sharpe(above_cash) -> Optional[float]:
    sd = float(above_cash.std())
    return float(above_cash.mean() / sd * 252**0.5) if sd > 1e-9 else None


def series(blob: Callable[[str], bytes], spec: str):
    """``path#col``, ``path#col-col2``, ``path#col:excess`` or ``path#col@from:to``: a daily-return column of a committed CSV
    (or CSV.gz).

    The second form subtracts a column (cash); the third says that the file's column is above cash already, so nobody takes
    the bill rate off it again. A column name that holds ``-`` is matched whole first. ``@from:to`` keeps one window of the
    file, ISO dates, both ends included. Raises ``ValueError`` for a missing file or column.
    """
    import gzip
    import io

    import pandas as pd

    path, _, expr = spec.partition("#")
    expr, _, window = expr.partition("@")
    excess, expr = expr.endswith(EXCESS), expr.removesuffix(EXCESS)
    raw = blob(path)
    if not raw:
        raise ValueError(f"{path.rsplit('/', 1)[-1]} is not on main")
    if path.endswith(".gz"):
        raw = gzip.decompress(raw)
    d = pd.read_csv(io.BytesIO(raw), index_col=0, parse_dates=True)
    if expr in d.columns:
        col, minus = expr, ""
    else:
        col, _, minus = expr.partition("-")
    for name in (col, minus):
        if name and name not in d.columns:
            raise ValueError(f"column {name!r} is not in {path.rsplit('/', 1)[-1]}")
    out = d[col] - d[minus] if minus else d[col]
    if window:
        lo, _, hi = window.partition(":")
        out = out.loc[lo or None : hi or None]
    out.attrs["above_cash"] = excess or bool(minus)
    return out


def _max_drawdown(book) -> float:
    g = (1 + book.dropna()).cumprod()
    return float((g / g.cummax() - 1).min())


def _late_note(c: Cover, book, has_bench: bool) -> str:
    """What the drawn line is, in one or two sentences: raw as saved, and where a recorded number is on another basis."""
    b = book.dropna()
    cash = "已经减掉现金" if c.above_cash else "没有减现金"
    note = f"文件里保存的每日收益{cash}，“原样”那一档画的就是它。"
    if has_bench:
        note += "灰线是同一个文件里的 60/40，同一个口径。"
    if c.sharpe is not None and len(b) > 1 and float(b.std()) > 0:
        own = float(b.mean() / b.std() * 252**0.5)
        if abs(own - c.sharpe) > 0.01:
            why = "对不上" if c.above_cash else "是减掉现金之后的超额夏普，所以两个数不同"
            note += f"这条原始线的夏普是 {own:.2f}；记录里的 {c.sharpe:.2f} {why}。"
    return note


def _short(exc: Exception) -> str:
    s = str(exc)
    return s.rsplit("/", 1)[-1][:80] if s else ""


def _log_line(text: str, at) -> Optional[dict]:
    """The study log line written at the run's time, or None."""
    want = f"{at:%Y-%m-%dT%H:%M:%S}"
    for raw in text.splitlines():
        try:
            line = json.loads(raw)
        except ValueError:
            continue
        if str(line.get("time", "")).startswith(want):
            return line
    return None


ORDER = {"review": 0, "screen": 2, "condition": 2, "late": 3}


def choose(
    runs: Sequence[Dict], pool: Sequence[Dict], card: str, own: str = ""
) -> Optional[Dict]:
    """The run a card's cover is drawn from, or None when the card has no recorded run.

    ``own`` is the spec folder that holds the card's backtest page. Among runs of one kind and verdict it comes first:
    IDEA-047's comparator was recorded right after the card's own gate and, being the newest, stood on its cover (G233).
    """
    mine = [r for r in runs if card in r["ideas"]]
    if not mine:
        return None
    pooled = {p["run"] for p in pool if p.get("run")}

    def rank(r: Dict) -> Tuple:
        if r["table"] == "experiment_ledger":
            kind = "late" if r.get("late") else "review"
        else:
            kind = "screen"
        return (
            0 if r["run"] in pooled else 1,
            ORDER[kind],
            0 if r["verdict"] == "PASS" else 1,
            0 if own and r["run"].split("@")[0] == own else 1,
            -r["at"].timestamp(),
            -r["id"],
        )

    return sorted(mine, key=rank)[0]


def covers(
    runs: Sequence[Dict],
    pool: Sequence[Dict],
    cards: Sequence[str],
    reader: Reader,
    text: Callable[[str], str],
    models: Dict[str, str],
    curve_files: Optional[Dict[str, str]] = None,
    blob: Optional[Callable[[str], bytes]] = None,
    own: Optional[Dict[str, str]] = None,
) -> Dict[str, Cover]:
    """card -> its cover, for every card that has a recorded run. ``models`` maps a registry ``run`` to its id;
    ``curve_files`` maps a late run to the committed daily series its registry entry names (G237); ``own`` maps a card
    to the spec folder that holds its backtest page.
    """
    out: Dict[str, Cover] = {}
    for card in cards:
        run = choose(runs, pool, card, (own or {}).get(card, ""))
        if run is None:
            continue
        if run["table"] == "signal_ledger":
            c = reader.signal_run(run, card)
        elif run.get("late"):
            c = reader.late_run(run, card, text, curve_files, blob)
        else:
            c = reader.review_run(run, card)
        c.model = models.get(c.run, "")
        c.bench_model = models.get(f"{c.run}#对照", c.bench_model)
        out[card] = c
    return out


def chart(c: Cover) -> Tuple[str, bool]:
    """``(the shared book chart of a cover's run, whether its comparison is in it)``: growth, drawdown and the table that
    follows the start date. The card's page and the page of the review itself both call this, so the two show one chart.
    Raises ``ValueError`` for a run without a lineage id (the shared chart refuses it).
    """
    import pandas as pd

    from knowledge.shared.book_chart import BookSpec, book_chart

    specs = {
        "book": BookSpec(
            f"{c.model} {c.model_short or c.model_name}",
            f"{c.kind_zh}记录的这本账",
            "#1f5fbf",
            main=True,
            excess=c.above_cash,
        )
    }
    cols = {"book": c.daily}
    if c.bench_daily is not None and c.bench_model:
        specs["bench"] = BookSpec(
            f"{c.bench_model} {c.bench_short or c.bench_name}",
            c.note.removeprefix("灰线："),
            "#8c8c8c",
            dash="dash",
            excess=c.above_cash,
        )
        cols["bench"] = c.bench_daily
    same = c.same_vol and "bench" in cols
    frag = book_chart(
        pd.DataFrame(cols).fillna(0.0),
        specs,
        fig_label="图 1",
        table_label="表 1",
        cash=c.cash,
        same_vol="open" if same else "switch",
        caption="这本账和对照，1 元长成多少（同样 10% 波动）" if same else "这本账，1 元长成多少",
        compact=True,
        tall_table=680,  # one line per book needs about this much: a half-screen column is narrower
    )
    return frag, "bench" in cols


def scale(all_covers: Sequence[Cover]) -> Tuple[float, float]:
    """One log scale for every cover: the lowest and highest growth any curve reaches, widened to round steps."""
    import math

    vals = [x for c in all_covers for _, x in c.curve + c.bench if x > 0]
    if not vals:
        return (0.5, 2.0)
    lo, hi = min(vals), max(vals)
    steps = [0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0]
    lo = max([s for s in steps if s <= lo] or [lo])
    hi = min([s for s in steps if s >= hi] or [math.ceil(hi)])
    return (lo, hi)
