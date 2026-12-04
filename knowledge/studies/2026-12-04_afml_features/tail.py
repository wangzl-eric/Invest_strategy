# 2026-12-04: created by researcher afml-etf-meta, G52 tail addendum (PP-117, PP-118).
"""Beta, alpha and tail of the saved books against SPY, and SPY plus cash at each book's beta.

Reads deliverable/{trend,tsmom}/daily_actual.csv.gz and deliverable/events.json. No data is loaded,
nothing is fitted. Every number on 2022-01-01 onwards is on data already seen.

    python knowledge/studies/2026-12-04_afml_features/tail.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "data"
PRIMARIES = ("trend", "tsmom")
SAVED = ("primary", "gate_logistic", "gate_hgb", "g49_logistic", "g49_hgb")
BENCH = ("spy", "equal_weight")
TRAIN_END = "2021-12-31"
SCALED_TO = "gate_logistic"  # the headline gate of the backtest
LAGS = 21  # Newey-West lags for the standard errors
YEAR = 252


def scaled(frame: pd.DataFrame, k: float) -> pd.DataFrame:
    """The primary at k times its positions: the P&L over cash scales with k, cash still earns the T-bill."""
    out = frame.copy()
    out["scaled__total"] = frame["rf"] + k * (frame["primary__total"] - frame["rf"])
    out["scaled__gross"] = k * frame["primary__gross"]
    out["scaled__net"] = k * frame["primary__net"]
    return out


def regress(y: np.ndarray, x: np.ndarray, lags: int = LAGS) -> tuple:
    """OLS of y on (1, x): coefficients and Newey-West standard errors."""
    X = np.column_stack([np.ones(len(x)), x])
    bread = np.linalg.inv(X.T @ X)
    b = bread @ (X.T @ y)
    g = X * (y - X @ b)[:, None]
    meat = g.T @ g
    for lag in range(1, lags + 1):
        c = g[lag:].T @ g[:-lag]
        meat += (1 - lag / (lags + 1)) * (c + c.T)
    return b, np.sqrt(np.diag(bread @ meat @ bread))


def curve(total: np.ndarray, closes: list) -> dict:
    """Sharpe is separate; compound growth, max drawdown with its dates, Calmar."""
    equity = np.concatenate([[1.0], np.cumprod(1 + total)])
    dd = equity / np.maximum.accumulate(equity) - 1
    q = int(dd.argmin())
    p = int(equity[: q + 1].argmax())
    growth = equity[-1] ** (YEAR / len(total)) - 1
    return {
        "annual_return": growth,
        "max_drawdown": dd[q],
        "mdd_peak": closes[p],
        "mdd_trough": closes[q],
        "calmar": growth / abs(dd[q]),
    }


def sharpe(excess: np.ndarray) -> float:
    return float(excess.mean() / excess.std(ddof=1) * np.sqrt(YEAR))


def book_row(frame: pd.DataFrame, name: str) -> dict:
    rf = frame["rf"].to_numpy()
    total = frame[f"{name}__total"].to_numpy()
    spy = frame["spy__total"].to_numpy()
    y, x = total - rf, spy - rf
    b, se = regress(y, x)
    down, up = regress(y[x < 0], x[x < 0])[0], regress(y[x > 0], x[x > 0])[0]
    worst = spy <= np.quantile(spy, 0.05)
    tail = total <= np.quantile(total, 0.01)
    month = (
        pd.Series(1 + total, index=pd.DatetimeIndex(frame["date"]))
        .resample("ME")
        .prod()
        - 1
    )
    closes = list(frame["position_date"]) + [frame["date"].iloc[-1]]
    row = {
        "book": name,
        "sharpe": sharpe(y),
        "volatility": total.std(ddof=1) * np.sqrt(YEAR),
        **curve(total, closes),
        "avg_gross": frame[f"{name}__gross"].mean(),
        "avg_net": frame[f"{name}__net"].mean(),
        "beta": b[1],
        "beta_se": se[1],
        "alpha": b[0] * YEAR,
        "alpha_se": se[0] * YEAR,
        "beta_down": down[1],
        "beta_up": up[1],
        "spy_worst5_mean": total[worst].mean(),
        "es99": total[tail].mean(),
        "worst_month": month.min(),
        "worst_month_when": month.idxmin().strftime("%Y-%m"),
        "monthly_skew": month.skew(),
    }
    # SPY plus cash at the book's own beta: no costs, no borrow, beta taken from the same period
    base = rf + b[1] * x
    for key, value in {"sharpe": sharpe(base - rf), **curve(base, closes)}.items():
        row[f"base_{key}"] = value
    return row


def gap_row(frame: pd.DataFrame, name: str, against: str) -> dict:
    """Beta and alpha of one book's return minus another's: the standard error of the difference."""
    x = (frame["spy__total"] - frame["rf"]).to_numpy()
    y = (frame[f"{name}__total"] - frame[f"{against}__total"]).to_numpy()
    b, se = regress(y, x)
    return {
        "book": name,
        "against": against,
        "beta_gap": b[1],
        "beta_gap_se": se[1],
        "alpha_gap": b[0] * YEAR,
        "alpha_gap_se": se[0] * YEAR,
    }


def leg_rows(frame: pd.DataFrame, events: list, names: tuple) -> list:
    """Compound return of each book from the close of SPY's peak to the close of its trough."""
    closes = list(frame["position_date"]) + [frame["date"].iloc[-1]]
    rows = []
    for e in events:
        i, j = closes.index(e["peak"]), closes.index(e["trough"])
        row = {
            "event": e["id"],
            "peak": e["peak"],
            "trough": e["trough"],
            "sample": "train" if e["trough"] <= TRAIN_END else "seen",
        }
        for name in names:
            row[name] = np.prod(1 + frame[f"{name}__total"].to_numpy()[i:j]) - 1
        assert abs(row["spy"] - e["spy_return"]) < 2e-6
        rows.append(row)
    return rows


def main() -> None:
    events = json.loads((HERE / "deliverable" / "events.json").read_text())["events"]
    books, legs, gaps = [], [], []
    names = ("primary", "scaled", *SAVED[1:], *BENCH)
    for p in PRIMARIES:
        daily = pd.read_csv(HERE / "deliverable" / p / "daily_actual.csv.gz")
        train = daily["date"] <= TRAIN_END
        factors = {}
        for sample, mask in (("train", train), ("seen", ~train)):
            part = daily[mask].reset_index(drop=True)
            k = part[f"{SCALED_TO}__gross"].mean() / part["primary__gross"].mean()
            factors[sample] = k
            part = scaled(part, k)
            saved = pd.read_csv(
                HERE
                / "deliverable"
                / p
                / ("stats.csv" if sample == "train" else "stats_seen.csv")
            ).set_index("book")
            for name in names:
                row = book_row(part, name)
                if name in saved.index:  # same numbers as the backtest's own tables
                    for key in ("sharpe", "max_drawdown", "calmar", "avg_gross"):
                        assert abs(row[key] - saved.loc[name, key]) < 1e-6, (name, key)
                books.append({"signal": p, "sample": sample, "k": k, **row})
            for name in SAVED[1:]:
                row = gap_row(part, name, "primary")
                gaps.append({"signal": p, "sample": sample, **row})
        # legs run on the whole series, each sample scaled by its own k
        whole = pd.concat(
            [
                scaled(daily[train], factors["train"]),
                scaled(daily[~train], factors["seen"]),
            ]
        ).reset_index(drop=True)
        legs += [{"signal": p, **r} for r in leg_rows(whole, events, names)]
    pd.DataFrame(books).to_csv(OUT / "tail_books.csv", index=False, float_format="%.6g")
    pd.DataFrame(legs).to_csv(OUT / "tail_legs.csv", index=False, float_format="%.6g")
    pd.DataFrame(gaps).to_csv(OUT / "tail_gaps.csv", index=False, float_format="%.6g")


if __name__ == "__main__":
    main()
