"""Rule A: how the review judges a base book (G108, owner decision DX117).

A base book holds documented premia. The ordinary review asks whether the sample proves an
edge; twenty years cannot prove a Sharpe of about 0.5, so no base book could ever pass it.
Rule A asks another question: is the book not clearly worse than a 60/40 on return, and
better on losses? Four lines, and all must hold (``factory_config``
``gate_rules.review.sets.<n>.book_rule``):

1. its Sharpe is below the 60/40's by less than one standard error of the difference;
2. scaled to the 60/40's volatility, its max drawdown is no deeper than the 60/40's;
3. its mean return over the 60/40's worst tenth of months is at least 0;
4. its SPY beta is at most 0.3.

Conventions, the ones of the gate note's re-read (strategies/base_book_v1): the book is the
run's primary stream as run (daily net total returns); the 60/40 is SPY and IEF total
returns reset to 60/40 at each month's end, no costs; Sharpes and betas are on daily returns
over cash (DTB3 / 252 per session); scaling by ``k`` is ``cash + k (r - cash)``.

Every line that cannot be read fails (fail closed).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from alpha_research.factory.config import BOOK_MARKET, BookRule

TRADING_DAYS = 252
MIN_COVERAGE = 0.99  # share of the book's sessions each stream must cover
MIN_SESSIONS = 252
STREAMS = ("book", "mix", "market", "cash")


def mix_returns(leg_returns: pd.DataFrame, mix: Dict[str, float]) -> pd.Series:
    """Daily returns of ``mix``, reset to its weights at each month's end, no costs.

    Inside a month each leg grows on its own, so the weights drift until the next reset.
    """
    parts = []
    for _, month in leg_returns.groupby(leg_returns.index.to_period("M")):
        value = sum(w * (1.0 + month[t]).cumprod() for t, w in mix.items())
        parts.append(value / value.shift(1).fillna(1.0) - 1.0)
    return pd.concat(parts) if parts else pd.Series(dtype=float)


def sharpe_difference_se(a: pd.Series, b: pd.Series) -> float:
    """Standard error of the difference of two annual Sharpe ratios (Memmel 2003).

    ``a`` and ``b`` are daily returns over cash on the same days. The more two books move
    together, the less of their difference is luck and the smaller the error.
    """
    s1, s2 = a.mean() / a.std(ddof=1), b.mean() / b.std(ddof=1)
    rho = float(np.corrcoef(a, b)[0, 1])
    var = 2 - 2 * rho + 0.5 * (s1**2 + s2**2 - 2 * s1 * s2 * rho**2)
    return float(np.sqrt(max(var, 0.0) / len(a) * TRADING_DAYS))


def _max_drawdown(r: pd.Series) -> float:
    equity = (1.0 + r).cumprod()
    return float((equity / equity.cummax() - 1.0).min())


def _sharpe(excess: pd.Series) -> float:
    return float(excess.mean() / excess.std(ddof=1) * np.sqrt(TRADING_DAYS))


def _monthly(r: pd.Series) -> pd.Series:
    return (1.0 + r).groupby(r.index.to_period("M")).prod() - 1.0


def book_rule_streams(
    book: pd.Series,
    prices: pd.DataFrame,
    rf_daily: Optional[pd.Series],
    rule: BookRule,
) -> pd.DataFrame:
    """The four daily streams the rule reads, on the book's own sessions.

    A stream that cannot be built (a leg with no prices, no cash rate) is an empty column.
    """
    index = book.index
    closes = prices.reindex(columns=sorted({*rule.reference, BOOK_MARKET}))
    closes.attrs = {}  # the loader's attrs carry whole frames (the opens)
    returns = closes.ffill().pct_change(fill_method=None).dropna()
    cash = np.nan if rf_daily is None else rf_daily.reindex(index).fillna(0.0)
    return pd.DataFrame(
        {
            "book": book.astype(float),
            "mix": mix_returns(returns, rule.reference).reindex(index),
            "market": returns[BOOK_MARKET].reindex(index),
            "cash": cash,
        },
        index=index,
    )


def book_rule_input(streams: pd.DataFrame, rule: BookRule) -> Dict[str, Any]:
    """What rule A reads (``book_rule.json``), JSON-serialisable.

    ``available`` is False, with the reason, when the streams cannot carry the rule.
    """
    out: Dict[str, Any] = {
        "rule": "A",
        "reference": {k: float(v) for k, v in rule.reference.items()},
        "available": False,
    }
    coverage = {c: float(streams[c].notna().mean()) for c in STREAMS if len(streams)}
    out["coverage"] = coverage
    short = [c for c in STREAMS if not coverage.get(c, 0.0) >= MIN_COVERAGE]
    if short:
        out["reason"] = (
            f"the {', '.join(short)} stream covers less than {MIN_COVERAGE:.0%} of the "
            "book's sessions"
        )
        return out
    s = streams[list(STREAMS)].dropna()
    months = _monthly(s["mix"])
    n_worst = int(round(len(months) * rule.worst_month_share))
    if len(s) < MIN_SESSIONS or n_worst < 1:
        out["reason"] = f"only {len(s)} sessions: too short for the rule"
        return out
    book_vol, mix_vol = s["book"].std(ddof=1), s["mix"].std(ddof=1)
    if not (book_vol > 0 and mix_vol > 0):
        out["reason"] = "the book or the reference mix does not move"
        return out

    excess = s[["book", "mix", "market"]].sub(s["cash"], axis=0)
    book_sharpe, mix_sharpe = _sharpe(excess["book"]), _sharpe(excess["mix"])
    k = float(mix_vol / book_vol)
    worst = months.nsmallest(n_worst).index
    book_months, cash_months = _monthly(s["book"]), _monthly(s["cash"])
    market_var = float(np.var(excess["market"], ddof=1))
    beta = {
        c: float(np.cov(excess[c], excess["market"])[0, 1] / market_var)
        for c in ("book", "mix")
    }
    annual = float(np.sqrt(TRADING_DAYS))
    out.update(
        available=True,
        window=[str(s.index[0].date()), str(s.index[-1].date())],
        sessions=int(len(s)),
        book={
            "sharpe": book_sharpe,
            "volatility": float(book_vol) * annual,
            "max_drawdown": _max_drawdown(s["book"]),
        },
        mix={
            "sharpe": mix_sharpe,
            "volatility": float(mix_vol) * annual,
            "max_drawdown": _max_drawdown(s["mix"]),
        },
        sharpe_shortfall=mix_sharpe - book_sharpe,
        sharpe_difference_se=sharpe_difference_se(excess["book"], excess["mix"]),
        scale_to_reference_volatility=k,
        book_max_drawdown_at_reference_volatility=_max_drawdown(
            s["cash"] + k * excess["book"]
        ),
        worst_months={
            "n": n_worst,
            "of": int(len(months)),
            "mix": float(months[worst].mean()),
            "cash": float(cash_months[worst].mean()),
            "book_total": float(book_months[worst].mean()),
            "book_over_cash": float((book_months - cash_months)[worst].mean()),
        },
        spy_beta={
            "as_run": beta["book"],
            "reference_volatility": k * beta["book"],
            "mix": beta["mix"],
        },
    )
    return out


def book_rule_gates(
    rule: BookRule, inp: Optional[Dict[str, Any]]
) -> Dict[str, Dict[str, Any]]:
    """The rule's four lines as promotion gates, every one of them failed without input."""
    if not inp or not inp.get("available"):
        reason = (inp or {}).get("reason") or "no book-rule input"
        row = {"value": None, "passed": False, "note": reason}
        return {
            "book_sharpe_shortfall": {**row, "threshold": None},
            "book_drawdown": {**row, "threshold": None},
            "book_worst_months": {**row, "threshold": rule.worst_month_return_min},
            "book_spy_beta": {**row, "threshold": rule.spy_beta_max},
        }
    shortfall = inp["sharpe_shortfall"]
    allowed = rule.sharpe_shortfall_max_se * inp["sharpe_difference_se"]
    drawdown = inp["book_max_drawdown_at_reference_volatility"]
    floor = inp["mix"]["max_drawdown"] - rule.drawdown_excess_max
    worst = inp["worst_months"][f"book_{rule.worst_month_return}"]
    beta = inp["spy_beta"][rule.spy_beta_at]
    return {
        "book_sharpe_shortfall": {
            "value": shortfall,
            "threshold": allowed,
            "standard_errors": rule.sharpe_shortfall_max_se,
            # a book that is not below the mix at all holds the line whatever the error
            "passed": bool(shortfall <= 0 or shortfall < allowed),
        },
        "book_drawdown": {
            "value": drawdown,
            "threshold": floor,
            "passed": bool(drawdown >= floor),
        },
        "book_worst_months": {
            "value": worst,
            "threshold": rule.worst_month_return_min,
            "read_on": rule.worst_month_return,
            "passed": bool(worst >= rule.worst_month_return_min),
        },
        "book_spy_beta": {
            "value": beta,
            "threshold": rule.spy_beta_max,
            "read_at": rule.spy_beta_at,
            "passed": bool(beta <= rule.spy_beta_max),
        },
    }


def book_rule_lines(
    inp: Optional[Dict[str, Any]], gates: Dict[str, Dict[str, Any]]
) -> List[str]:
    """Rule A in words, for the verdict and the reports; nothing for any other book."""
    if "book_sharpe_shortfall" not in gates:
        return []
    title = ["", "## The base-book rule (rule A, DX117): all four lines must hold", ""]
    if not inp or not inp.get("available"):
        return [*title, f"Not readable, so it fails: {(inp or {}).get('reason')}.", ""]

    def mark(name: str) -> str:
        return "holds" if gates[name]["passed"] else "**fails**"

    b, m, w, beta = inp["book"], inp["mix"], inp["worst_months"], inp["spy_beta"]
    mix = " / ".join(f"{v:.0%} {k}" for k, v in inp["reference"].items())
    sharpe, worst = gates["book_sharpe_shortfall"], gates["book_worst_months"]
    spy, n = gates["book_spy_beta"], gates["book_sharpe_shortfall"]["standard_errors"]
    return [
        *title,
        f"The reference is {mix}, reset each month, no costs, {inp['window'][0]} to "
        f"{inp['window'][1]} ({inp['sessions']:,} sessions). The book ran at "
        f"{b['volatility']:.2%} volatility, the reference at {m['volatility']:.2%}.",
        "",
        "| line | the book | the reference, or the limit | result |",
        "|---|---|---|---|",
        f"| 1. Sharpe over cash, below by less than {n:g} standard "
        f"error{'' if n == 1 else 's'} of the difference | {b['sharpe']:.2f} | "
        f"{m['sharpe']:.2f}; shortfall {sharpe['value']:.2f}, allowed "
        f"{sharpe['threshold']:.2f} | {mark('book_sharpe_shortfall')} |",
        f"| 2. max drawdown, both at the reference's volatility, no deeper | "
        f"{inp['book_max_drawdown_at_reference_volatility']:.1%} | "
        f"{m['max_drawdown']:.1%} | {mark('book_drawdown')} |",
        f"| 3. mean return in the reference's {w['n']} worst months of {w['of']} "
        f"({'over cash' if worst['read_on'] == 'over_cash' else 'total return'}) | "
        f"{worst['value']:.2%} a month | at least {worst['threshold']:.2%}; the "
        f"reference {w['mix']:.2%}, cash {w['cash']:.2%} | {mark('book_worst_months')} |",
        f"| 4. SPY beta ({'as run' if spy['read_at'] == 'as_run' else 'at the reference volatility'})"
        f" | {spy['value']:.2f} | at most {spy['threshold']:.2f}; the reference "
        f"{beta['mix']:.2f} | {mark('book_spy_beta')} |",
        "",
    ]


__all__ = [
    "MIN_COVERAGE",
    "book_rule_gates",
    "book_rule_input",
    "book_rule_lines",
    "book_rule_streams",
    "mix_returns",
    "sharpe_difference_se",
]
