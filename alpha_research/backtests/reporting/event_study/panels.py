"""The five panel sets of an event study, in reading order (G116).

prices -> positions -> loss by holding -> macro -> liquidity. A set holds lines on the calendar axis, where a
blank slot is a day with no value; both renderers draw exactly that. Nothing is filled or interpolated here
or later.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import pandas as pd

from .book import (
    RESIDUAL,
    Book,
    EventStudyError,
    Window,
    benchmark_prices,
    day,
    level,
    loss_table,
    mix_level,
    profit_by_holding,
    signed_off,
    trades,
)

#: Okabe-Ito hues in an order whose neighbours stay apart for colour-blind readers
HUES = ("#0072B2", "#D55E00", "#009E73", "#E69F00", "#CC79A7", "#56B4E9")
BLUE, ORANGE, GREEN, AMBER, _, _ = HUES
BLACK, GREY, PALE = "#000000", "#555555", "#9a9a9a"
#: named lines of one panel; further holdings go to the next panel or into one summed line
MOST = len(HUES)
SHADES = {"grey": "#f0f0f0", "red": "#fde0dd", "blue": "#deebf7"}
#: a value observed in the window can be published after it; FRED's slowest series here lags about a week
PUBLICATION = pd.Timedelta(days=60)


@dataclass(frozen=True)
class Line:
    label: str
    values: pd.Series  # one slot per calendar day; blank = no dot
    color: str
    joined: bool = True  # False: a weekly series, dots only


@dataclass(frozen=True)
class Panel:
    title: str
    unit: str  # the y axis in words
    lines: Sequence[Line] = ()
    digits: int = 1
    suffix: str = ""
    note: str = ""  # shown instead of a chart when there is nothing to draw


@dataclass(frozen=True)
class Section:
    key: str
    title: str
    reads: str  # what to look for
    panels: Sequence[Panel]
    notes: Sequence[str] = ()
    sources: Sequence[str] = ()
    table: Optional[pd.DataFrame] = None


@dataclass(frozen=True)
class Phase:
    """A shaded stretch, from the dot of its first day to the dot of its last."""

    start: pd.Timestamp
    end: pd.Timestamp
    shade: str
    label: str = ""

    @classmethod
    def parse(cls, text: str) -> "Phase":
        """``2020-03-06:2020-03-18:red[:forced selling]``"""
        parts = text.split(":", 3)
        if len(parts) < 3 or parts[2] not in SHADES:
            raise EventStudyError(
                f"phase {text!r}: write START:END:COLOUR[:label], colour one of {', '.join(SHADES)}"
            )
        return cls(pd.Timestamp(parts[0]), pd.Timestamp(parts[1]), *parts[2:])


@dataclass(frozen=True)
class Mark:
    """A dotted line through one day."""

    at: pd.Timestamp
    label: str

    @classmethod
    def parse(cls, text: str) -> "Mark":
        """``2020-02-28:last rebalance``"""
        at, _, label = text.partition(":")
        if not label:
            raise EventStudyError(f"mark {text!r}: write DATE:label")
        return cls(pd.Timestamp(at), label)


@dataclass(frozen=True)
class Study:
    """One window of one book, ready to draw."""

    book: Book
    window: Window
    sections: Sequence[Section]
    phases: Sequence[Phase] = ()
    marks: Sequence[Mark] = ()
    drawn: str = ""

    def key(self) -> str:
        """What the shading and the dotted lines stand for."""
        said = [
            f"{p.shade.capitalize()} band: {p.label + ', ' if p.label else ''}{day(p.start)} to {day(p.end)}."
            for p in self.phases
        ]
        return " ".join(
            said + [f"Dotted line: {m.label}, {day(m.at)}." for m in self.marks]
        )

    def assumptions(self) -> str:
        book = self.book
        return (
            f"The book is net of costs ({book.costs})"
            + (f"; {book.trading}" if book.trading else "")
            + ". A weight uses data up to the close it is decided at. SPY buy and hold and the 60/40 (60% SPY, "
            "40% IEF, reset at each month-end close) reinvest dividends and bear no costs."
        )

    def origin(self, sections: Sequence[Section]) -> str:
        """The footer: sources, the run and its date, its costs, the draw date."""
        book = self.book
        run = f"run {book.run} (made {book.made})" if book.run else book.name
        sources = dict.fromkeys(s for section in sections for s in section.sources)
        return " ".join(
            [f"{s}." for s in sources]
            + [
                f"Book: saved daily frames of {run}, re-read; costs: {book.costs}. Drawn {self.drawn}; no new "
                "backtest."
            ]
        )

    def provenance(self) -> List[Dict[str, str]]:
        """The owner's four columns: what, kind, made on, data to."""
        book = self.book
        made = book.made or "not stated"
        if book.saved and book.saved != book.made:
            made += f" (daily frames saved {book.saved})"
        rows = [
            {
                "what": f"{book.name}"
                + (f", run {book.run}" if book.run else "")
                + ": daily returns, weights, prices",
                "kind": "re-read of saved returns, no new backtest",
                "made on": made,
                "data to": str(book.net.index[-1].date()),
            }
        ]
        for source in dict.fromkeys(s for sec in self.sections for s in sec.sources):
            rows.append(
                {
                    "what": source,
                    "kind": "read from saved data",
                    "made on": self.drawn,
                    "data to": str(self.window.calendar[-1].date()),
                }
            )
        return rows


def missing(section: Section, window: Window) -> str:
    """The trading days a daily line has no value for, in words."""
    dates: Dict[str, List[str]] = {}
    often: List[str] = []
    for line in (line for p in section.panels for line in p.lines if line.joined):
        gone = window.absent(line.values)
        if len(gone) > 3:
            often.append(
                f"{line.label} on {len(gone)} of {len(window.sessions)} trading days"
            )
        for d in gone if len(gone) <= 3 else ():
            dates.setdefault(day(d), []).append(line.label)
    said = [
        f"{d} ({', '.join(dict.fromkeys(labels))})" for d, labels in dates.items()
    ] + often
    return "Missing on trading days, left blank: " + ("; ".join(said) or "none") + "."


# ---------------------------------------------------------------------------
# The book's own panels
# ---------------------------------------------------------------------------


def _need(book: Book, *names: str) -> None:
    absent = [n for n in names if getattr(book, n) is None]
    if absent:
        raise EventStudyError(
            f"{book.run or book.name}: no saved {' or '.join(absent)}, which this panel set reads"
        )


def returns_panel(book: Book, window: Window) -> Tuple[Panel, str]:
    """The book, SPY buy and hold and the 60/40 at 100 on the window's first close."""
    prices, source = benchmark_prices(book, window)
    spy = prices["SPY"].reindex(window.sessions)
    lines = {
        "the book": (level(book.net, window), BLACK),
        "SPY buy and hold": (spy / spy.loc[window.base] * 100, BLUE),
        "60/40": (mix_level(prices, window), ORANGE),
    }
    panel = Panel(
        f"The book (net of costs), SPY buy and hold and the 60/40, {day(window.base)} = 100",
        f"level, {day(window.base)} = 100, linear scale",
        [
            Line(label, window.joined(values), color)
            for label, (values, color) in lines.items()
            if values.notna().any()
        ],
    )
    return panel, f"SPY and IEF prices, dividends reinvested: {source}"


def prices_section(book: Book, window: Window) -> Section:
    """Every holding's price at 100 on the first close, one panel per sleeve."""
    _need(book, "prices", "weights")
    px = book.prices.reindex(window.sessions)
    held = (book.weights.reindex(window.sessions).abs() > 0).any()
    first = px.loc[window.base]
    panel, source = returns_panel(book, window)
    panels, unpriced = [panel], []
    for name, tickers in book.groups().items():
        priced = [t for t in tickers if pd.notna(first.get(t))]
        unpriced += [t for t in tickers if t not in priced]
        parts = [priced[i : i + MOST] for i in range(0, len(priced), MOST)]
        for at, part in enumerate(parts, 1):
            of = f" ({at} of {len(parts)})" if len(parts) > 1 else ""
            panels.append(
                Panel(
                    f"{name.capitalize()}{of}: price with dividends reinvested, {day(window.base)} = 100",
                    f"level, {day(window.base)} = 100, linear scale",
                    [
                        Line(
                            t if held[t] else f"{t} (not held)",
                            window.joined(px[t] / first[t] * 100),
                            HUES[i],
                        )
                        for i, t in enumerate(part)
                    ],
                )
            )
    notes = []
    cash = [
        f"{t} {(px[t].iloc[-1] / first[t] - 1) * 100:+.2f}%"
        for t in book.cash
        if pd.notna(first.get(t))
    ]
    if cash:
        notes.append(
            f"Cash ETFs are not drawn; over the window they returned {', '.join(cash)}."
        )
    if unpriced:
        notes.append(
            f"No price on {day(window.base)}, so not drawn: {', '.join(unpriced)}."
        )
    return Section(
        "prices",
        "Prices",
        "What fell, what held up, and what the book did meanwhile.",
        panels,
        notes,
        [source],
    )


def _largest(frame: pd.DataFrame, rest: str) -> pd.DataFrame:
    """The columns that reach furthest from zero, and one summed column for the others."""
    reach = frame.abs().max().sort_values(ascending=False)
    if len(reach) <= MOST:
        return frame[reach.index]
    kept = list(reach.index[:MOST])
    others = frame.drop(columns=kept)
    return frame[kept].assign(**{rest.format(n=others.shape[1]): others.sum(axis=1)})


def positions_section(book: Book, window: Window) -> Section:
    """Weights per day by sleeve (by holding when the run has no sleeves), and cash."""
    _need(book, "weights")
    w = book.weights.reindex(window.sessions) * 100
    if book.sleeves:
        parts = pd.DataFrame(
            {s.capitalize(): w[ts].sum(axis=1) for s, ts in book.groups().items()}
        )
    else:
        parts = w[[t for t in book.holdings if w[t].abs().max() > 0]]
    shown = _largest(parts, "{n} others")
    lines = [
        Line(
            str(c),
            window.joined(shown[c]),
            PALE if str(c).endswith(" others") else HUES[i % MOST],
        )
        for i, c in enumerate(shown)
    ]
    lines.append(Line("Cash", window.joined(100 - w[book.holdings].sum(axis=1)), BLACK))
    short = (w < 0).any(axis=None)
    if short:
        gross = w[book.holdings].abs().sum(axis=1)
        lines.append(Line("Gross, longs plus shorts", window.joined(gross), GREY))
    at = "the open" if book.opens is not None else "the close"
    done = trades(book, window)
    if done.empty:
        traded = "The book did not trade in the window."
    elif len(done) <= 6:
        traded = f"Traded at {at} of " + ", ".join(
            f"{day(d)} (bought plus sold: {x:.0%} of the book)" for d, x in done.items()
        )
        traded += "."
    else:
        traded = (
            f"Traded at {at} on {len(done)} of {len(window.sessions)} trading days; bought plus sold: "
            f"{done.sum():.0%} of the book in all."
        )
    cash = f"the cash ETFs ({', '.join(book.cash)}) and " if book.cash else ""
    proceeds = ", short-sale proceeds included" if short else ""
    return Section(
        "positions",
        "Positions",
        "What the book held going in, and what it changed when it traded.",
        [
            Panel(
                f"What the book held: weight of each {'sleeve' if book.sleeves else 'holding'}",
                "weight, % of the book, linear scale",
                lines,
                suffix="%",
            )
        ],
        [
            traded,
            f"A trade at {at} shows {'the same day' if book.opens is not None else 'from the next day'}; "
            "between trades the engine holds every weight at its target.",
            f"Cash is {cash}uninvested money{proceeds}.",
        ],
    )


def loss_section(book: Book, window: Window) -> Section:
    """Running profit by holding; the lines add up to the book."""
    _need(book, "weights", "prices")
    profit = profit_by_holding(book, window)
    total = level(book.net, window) - 100
    held = profit.drop(columns=RESIDUAL)
    shown = _largest(held.loc[:, held.abs().max() > 0], "{n} other holdings")
    lines = [
        Line(
            str(c),
            window.joined(shown[c]),
            PALE if str(c).endswith(" other holdings") else HUES[i % MOST],
        )
        for i, c in enumerate(shown)
    ]
    lines += [
        Line(RESIDUAL, window.joined(profit[RESIDUAL]), GREY),
        Line("the book", window.joined(total), BLACK),
    ]
    notes = [
        "A holding's profit is its weight times its return, day by day, at the size the book had that morning, "
        f"in % of the book's value on {day(window.base)}."
    ]
    if book.replay is not None:
        share = level(book.replay, window).iloc[-1] - 100
        notes.append(
            f"The book's {total.iloc[-1]:+.2f}% is the vectorized engine's (fractional shares, weights held at "
            f"target); the review's integer-share replay gives {share:+.2f}%."
        )
    return Section(
        "loss",
        "Loss by holding",
        "Which holdings cost the money, and on which days. Read the book's low first: a rebound can hide the loss.",
        [
            Panel(
                f"Running profit by holding since the close of {day(window.base)}; the lines add up to the book",
                f"% of the book's value on {day(window.base)}, linear scale",
                lines,
                digits=2,
                suffix="%",
            )
        ],
        notes,
        table=loss_table(book, window),
    )


# ---------------------------------------------------------------------------
# Macro and liquidity, from the research lake
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Spec:
    """One lake panel: ``series`` is (lake id, label, colour); a lake value over ``scale`` is what is drawn."""

    title: str
    unit: str
    series: Sequence[Tuple[str, str, str]]
    scale: float = 1.0
    digits: int = 2
    weekly: bool = False


MACRO = (
    Spec(
        "Implied volatility: VIX (1 month) and VIX3M (3 months)",
        "index points",
        (("VIXCLS", "VIX", ORANGE), ("VXVCLS", "VIX3M", BLUE)),
        digits=1,
    ),
    Spec(
        "Credit spread: Moody's Baa corporate yield minus the 10-year Treasury",
        "percentage points",
        (("BAA10Y", "Baa spread", AMBER),),
    ),
    Spec(
        "10-year yields: nominal, real (TIPS) and breakeven inflation",
        "percent",
        (
            ("DGS10", "nominal", BLUE),
            ("T10YIE", "breakeven", GREEN),
            ("DFII10", "real (TIPS)", ORANGE),
        ),
    ),
    Spec(
        "Broad dollar index (higher = stronger dollar)",
        "index",
        (("DTWEXBGS", "dollar", GREY),),
        digits=1,
    ),
    Spec(
        "WEEKLY by nature: new jobless claims, one dot per week (week ending Saturday), not joined",
        "millions of claims",
        (("ICSA", "jobless claims", ORANGE),),
        scale=1e6,
        weekly=True,
    ),
)
LIQUIDITY = (
    Spec(
        "WEEKLY: Treasury General Account, the government's cash at the Fed (average of the week ending "
        "Wednesday), not joined",
        "USD billion",
        (("WTREGEN", "TGA, week average", AMBER),),
        scale=1e3,
        digits=0,
        weekly=True,
    ),
    Spec(
        "WEEKLY: reserve balances banks hold at the Fed (average of the week ending Wednesday), not joined",
        "USD trillion",
        (("WRESBAL", "reserves, week average", ORANGE),),
        scale=1e6,
        weekly=True,
    ),
    Spec(
        "Overnight reverse repo: cash parked at the Fed overnight (daily)",
        "USD billion",
        (("RRPONTSYD", "ON RRP", GREY),),
        digits=1,
    ),
    Spec(
        "WEEKLY: Fed total assets (Wednesday level), not joined",
        "USD trillion",
        (("WALCL", "Fed assets", BLUE),),
        scale=1e6,
        weekly=True,
    ),
)
#: The facade kind that will serve the Treasury's daily series once someone ingests them. Until it exists
#: the liquidity set names the gap and draws nothing for them.
TREASURY_KIND = "treasury_daily"
TREASURY = (
    Spec(
        "US federal debt outstanding, total (daily, Treasury Debt to the Penny)",
        "USD trillion",
        (("federal_debt", "federal debt", BLUE),),
        scale=1e12,
    ),
    Spec(
        "Treasury General Account: the government's cash at the Fed, closing balance (daily, Daily Treasury "
        "Statement)",
        "USD billion",
        (("tga_close", "TGA, close", AMBER),),
        scale=1e9,
        digits=0,
    ),
)
GAP = Panel(
    "Federal debt and the TGA's closing balance, daily: NOT IN THE LAKE",
    "",
    note="Not in the lake, so nothing is drawn: the federal debt outstanding (daily, Treasury, Debt to the "
    "Penny) and the Treasury General Account's closing balance (daily, Daily Treasury Statement). Both are "
    "free at fiscaldata.treasury.gov; they need an ingest and a sign-off first.",
)


def lake_panels(
    kind: str, specs: Sequence[Spec], window: Window
) -> Tuple[List[Panel], List[str], str]:
    """The panels of ``specs``, notes on series with no value here, and the source line.

    Values sit on their observation date: the chart shows when things happened, not when they were known.
    """
    from alpha_research.quant_data import research

    ids = [series[0] for spec in specs for series in spec.series]
    first, last = window.calendar[0], window.calendar[-1]
    read = research.load(kind, ids, first, last, research_clock=last + PUBLICATION)
    wide = read.pivot(index="reference_date", columns="id", values="value")
    wide = wide.reindex(columns=ids)
    panels, notes = [], []
    for spec in specs:
        place = window.dots if spec.weekly else window.joined
        lines = []
        for sid, label, color in spec.series:
            values = place(wide[sid] / spec.scale)
            if values.notna().any():
                lines.append(Line(label, values, color, joined=not spec.weekly))
            else:
                notes.append(f"No value in the lake for this window: {label} ({sid}).")
        panels.append(
            Panel(
                spec.title,
                spec.unit,
                lines,
                spec.digits,
                note="" if lines else "No value in the lake for this window.",
            )
        )
    source = (
        f"{kind.upper().replace('_', ' ')} series {', '.join(ids)}, on observation dates: research lake, "
        f"signed off {signed_off(read.attrs)}"
    )
    return panels, notes, source


def macro_section(book: Book, window: Window) -> Section:
    panel, prices = returns_panel(book, window)
    panels, notes, source = lake_panels("fred", MACRO, window)
    return Section(
        "macro",
        "Macro",
        "Fear, credit, rates, the dollar and jobs: who was under pressure.",
        [panel, *panels],
        notes,
        [prices, source],
    )


def liquidity_section(book: Book, window: Window) -> Section:
    from alpha_research.quant_data import research

    panel, prices = returns_panel(book, window)
    panels, notes, source = lake_panels("fred", LIQUIDITY, window)
    sources = [prices, source]
    if TREASURY_KIND in research.KINDS:
        treasury, more, theirs = lake_panels(TREASURY_KIND, TREASURY, window)
        notes, sources = notes + more, sources + [theirs]
    else:
        treasury = [GAP]
    return Section(
        "liquidity",
        "Liquidity",
        "Whether cash was short: the government's cash, bank reserves, the Fed's balance sheet.",
        [panel, *treasury, *panels],
        notes,
        sources,
    )


#: in the order the episode is read
SECTIONS: Dict[str, Callable[[Book, Window], Section]] = {
    "prices": prices_section,
    "positions": positions_section,
    "loss": loss_section,
    "macro": macro_section,
    "liquidity": liquidity_section,
}


def build(
    book: Book,
    start: str,
    end: str,
    *,
    sections: Sequence[str] = tuple(SECTIONS),
    phases: Sequence[Phase] = (),
    marks: Sequence[Mark] = (),
    drawn: Optional[str] = None,
) -> Study:
    """Read everything the chosen panel sets need for one window; draws nothing."""
    unknown = [s for s in sections if s not in SECTIONS]
    if unknown or not sections:
        raise EventStudyError(
            f"unknown panel set {', '.join(unknown) or '(none given)'}; choose from {', '.join(SECTIONS)}"
        )
    window = Window.of(book, start, end)
    inside = set(window.calendar)
    for days, what in [((p.start, p.end), "phase") for p in phases] + [
        ((m.at,), "mark") for m in marks
    ]:
        for d in days:
            if d not in inside:
                raise EventStudyError(f"{what} on {d.date()} is outside the window")
    for p in phases:
        if p.start >= p.end:
            raise EventStudyError(
                f"phase {day(p.start)} to {day(p.end)} must end after it starts"
            )
    return Study(
        book,
        window,
        [SECTIONS[s](book, window) for s in SECTIONS if s in sections],
        tuple(phases),
        tuple(marks),
        drawn or date.today().isoformat(),
    )
