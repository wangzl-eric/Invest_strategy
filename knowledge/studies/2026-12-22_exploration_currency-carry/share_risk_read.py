"""Section 4 of the pre-registration (G262, IDEA-067): the currency carry book against a share position of the same risk.

Reads the saved stages of the recorded run (nothing is screened again), rebuilds the books shown beside the rule with
the screen's own book code, and writes the table to the study's git-ignored ``data/``. No number is printed to a
committed file: they all come from CME settlement prices.

    python knowledge/studies/2026-12-22_exploration_currency-carry/share_risk_read.py [run_dir]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd

from alpha_research.signals.evaluate import (
    band_width,
    hac_mean_test,
    portfolio_returns,
    positions,
    risk_free_daily,
)

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
SPEC = (
    HERE.parents[2]
    / "alpha_research/research/signals/currency_carry_xs_idea067/signal.yaml"
)
TRAIN_END = "2021-12-31"
LATER = "2022-01-01"
END = "2025-09-30"
PERIODS = {"all": (None, END), "to 2021": (None, TRAIN_END), "2022-2025": (LATER, END)}
COST_BPS = 5.0
REBALANCE = 21
BAND = 0.25  # screen rule set 3
BAR_T = 1.645
WORST_SHARE = 0.05  # of share days, as in the study of 2026-12-22


def book(
    weights: pd.DataFrame, r_oo: pd.DataFrame, cost_mult: float = 1.0
) -> pd.DataFrame:
    """Daily gross / net of ``weights`` (unit gross) as the screen trades them: 21 sessions, the no-trade band,
    5 bp one way times ``cost_mult``; a futures return is already an excess return."""
    return portfolio_returns(
        weights,
        r_oo,
        pd.Series(0.0, index=r_oo.index),
        rebalance_days=REBALANCE,
        cost_bps=COST_BPS * cost_mult,
        self_financing=True,
        band=band_width(r_oo, BAND),
    )


def legs(weights: pd.DataFrame, r_oo: pd.DataFrame) -> Dict[str, pd.Series]:
    """Net return of the long and of the short holdings apart; each leg pays for its own trades, so they add to the book."""
    from alpha_research.signals.evaluate import banded_held

    w = banded_held(
        weights.reindex(columns=r_oo.columns).fillna(0.0),
        REBALANCE,
        band_width(r_oo, BAND),
    )
    out = {}
    for name, leg in (
        ("long leg", w.clip(lower=0.0)),
        ("short leg", w.clip(upper=0.0)),
    ):
        gross = (leg.shift(2) * r_oo).sum(axis=1, min_count=1)
        cost = leg.diff().abs().sum(axis=1).shift(2) * COST_BPS / 1e4
        out[name] = (gross - cost).dropna()
    return out


def from_first_trade(frame: pd.DataFrame) -> pd.Series:
    """The net return from the day of the first trade on: before it the book is empty, not flat at zero."""
    return frame["net"][(frame["turnover"] > 0).cummax()]


def monthly(daily: pd.Series) -> pd.Series:
    """Daily simple returns compounded within each calendar month."""
    return (1.0 + daily).groupby(daily.index.to_period("M")).prod() - 1.0


def share_excess(spy: pd.Series, rf: pd.Series) -> pd.Series:
    """SPY minus bills by month: each compounded on its own, then the difference."""
    return monthly(spy.dropna()) - monthly(rf.reindex(spy.dropna().index).fillna(0.0))


def beta(book_m: pd.Series, spy_m: pd.Series, train_end: str = TRAIN_END) -> float:
    """Slope of the book's monthly return on SPY minus bills, to ``train_end`` only."""
    both = (
        pd.concat({"y": book_m, "x": spy_m}, axis=1)
        .dropna()
        .loc[: pd.Period(train_end, "M")]
    )
    return float(both["y"].cov(both["x"]) / both["x"].var())


def worst_day_exposure(
    book: pd.Series, spy: pd.Series, rf: pd.Series, q: float = WORST_SHARE
) -> float:
    """The book's mean return on the worst ``q`` of share days over the mean of SPY minus bills on the same days.

    The days are SPY's worst by daily return among the days the book trades."""
    both = pd.concat({"book": book, "spy": spy, "rf": rf}, axis=1).dropna()
    worst = both[both["spy"] <= both["spy"].quantile(q)]
    return float(worst["book"].mean() / (worst["spy"] - worst["rf"]).mean())


def read(
    book_m: pd.Series, spy_m: pd.Series, b: float, start: Optional[str], end: str
) -> Dict[str, Any]:
    """The book, its share part and what is left, a year (12 x the monthly mean), with the Newey-West t of what is left."""
    both = pd.concat({"y": book_m, "x": spy_m}, axis=1).dropna()
    both = both.loc[
        pd.Period(start, "M") if start else both.index[0] : pd.Period(end, "M")
    ]
    left = both["y"] - b * both["x"]
    return {
        "first_month": str(both.index[0]),
        "months": int(len(both)),
        "b": float(b),
        "book_year": float(12 * both["y"].mean()),
        "share_year": float(12 * b * both["x"].mean()),
        "left_year": float(12 * left.mean()),
        "left_t": hac_mean_test(left, 1)["tstat"],
    }


def passes(row: Dict[str, Any]) -> bool:
    """The extra condition: what is left is above zero with t at or above the bar."""
    return bool(
        row["left_year"] > 0 and row["left_t"] is not None and row["left_t"] >= BAR_T
    )


def table(
    books: Dict[str, pd.Series], spy_m: pd.Series, worst_b: float
) -> pd.DataFrame:
    """One row per book and period; each book has its own training-period b, and the rule is shown once more with the
    exposure measured on the worst share days."""
    rows = []
    for name, daily in books.items():
        book_m = monthly(daily)
        own = beta(book_m, spy_m)
        variants = {name: own}
        if name == "the rule":
            variants["the rule, worst-day exposure as b"] = worst_b
        for label, b in variants.items():
            for period, (start, end) in PERIODS.items():
                rows.append(
                    {
                        "book": label,
                        "period": period,
                        **read(book_m, spy_m, b, start, end),
                    }
                )
    return pd.DataFrame(rows)


def currency_books(run_dir: Path) -> Dict[str, pd.Series]:
    """The daily net return of the rule and of every book shown beside it, from the run's saved stages."""
    from alpha_research.research_pack.stages import StageStore
    from alpha_research.signals.bundle import SignalBundle
    from alpha_research.signals.library.carry import currency_carry_ranked

    store = StageStore(run_dir)
    r_oo = store.get("04_eval", "open_to_open")
    scores = store.get("03_scores", "scores")
    saved = store.get("05_portfolio", "portfolio_signal")
    weights = positions(scores, "cross_sectional")
    rule = book(weights, r_oo)
    pd.testing.assert_frame_equal(
        rule, saved, check_freq=False, check_names=False
    )  # the same book as the screen's

    data = {
        "futures_curve": {"carry": store.get("01_data", "futures_curve.carry")},
        "futures_returns": {"ret": store.get("01_data", "futures_returns.ret")},
    }
    last = r_oo.index[-1]
    out = {"the rule": from_first_trade(rule)}
    for k in (2, 3):
        out[f"the rule, costs {k}x"] = from_first_trade(book(weights, r_oo, k))

    no_peso = {
        kind: {f: x.drop(columns="6M") for f, x in frames.items()}
        for kind, frames in data.items()
    }
    seven = currency_carry_ranked(SignalBundle(research_clock=last, data=no_peso), {})
    seven = positions(seven.reindex(r_oo.index), "cross_sectional")
    out["without the peso"] = from_first_trade(book(seven, r_oo.drop(columns="6M")))

    ret = data["futures_returns"]["ret"]
    vol = pd.DataFrame(
        {c: ret[c].dropna().rolling(252, min_periods=252).std() for c in ret}
    ).reindex(r_oo.index)
    vol = vol.ffill(limit=5).where(
        scores.notna()
    )  # long only the sessions the rule holds
    out["all eight long, equal risk"] = from_first_trade(
        book(positions(1.0 / vol, "time_series"), r_oo)
    )

    # the screen's own 12-1 momentum baseline, on the sessions the rule trades
    start = out["the rule"].index[0]
    out["12-1 momentum, same eight"] = store.get(
        "05_portfolio", "baseline_portfolio_momentum_12_1"
    )["net"].loc[start:]
    for name, series in legs(weights, r_oo).items():
        out[name] = series.loc[start:]
    return out


def shares(index_start: str = "2010-05-01"):
    """SPY's daily total return and the daily bill rate from the verified lake."""
    from alpha_research.signals.bundle import load_bundle
    from alpha_research.signals.spec import SignalInput

    bundle = load_bundle(
        [
            SignalInput(kind="etf_bars", ids=["SPY"]),
            SignalInput(kind="fred", ids=["DTB3"]),
        ],
        research_clock=END,
        start=index_start,
    )
    spy = bundle.etf("ret_total")["SPY"].dropna()
    return spy, risk_free_daily(bundle, spy.index)


def main(run_dir: Path) -> Path:
    spy, rf = shares()
    books = currency_books(run_dir)
    spy_m = share_excess(spy.loc[books["the rule"].index[0] :], rf)
    worst_b = worst_day_exposure(books["the rule"], spy, rf)
    t = table(books, spy_m, worst_b)
    head = t[(t.book == "the rule") & (t.period == "all")].iloc[0].to_dict()
    DATA.mkdir(exist_ok=True)
    pd.DataFrame(books).to_csv(DATA / "books_daily.csv")
    pd.DataFrame({"spy": spy, "rf": rf}).to_csv(DATA / "shares_daily.csv")
    out = DATA / "share_risk.json"
    out.write_text(
        json.dumps(
            {
                "run_dir": str(run_dir),
                "first_position": str(books["the rule"].index[0].date()),
                "extra_condition_passes": passes(head),
                "rows": t.to_dict(orient="records"),
            },
            indent=1,
        )
    )
    print(f"written: {out}")  # no number here
    return out


if __name__ == "__main__":
    if len(sys.argv) > 1:
        target = Path(sys.argv[1])
    else:
        from alpha_research.signals.spec import load_signal_manifest
        from alpha_research.signals.store import run_dir

        target = run_dir(load_signal_manifest(SPEC))
    main(target)
