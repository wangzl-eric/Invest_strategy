# 2026-12-14: created by researcher base-book-components (lead goal G134). Plan: plan.md (committed first).
"""The saved curves on two yardsticks, and each row minus its baseline with a 95% interval. Reads results/daily.csv.gz only.

    PYTHONPATH=. python <this folder>/score.py          # results/score.json

Both yardsticks multiply a curve's return over cash by one number found afterwards: to 10% volatility a year, or to a 10%
deepest fall. The bootstrap draws blocks of three whole calendar months, the same for every curve, so a month stays a month
and the curves stay paired; the yardsticks are found again on every path.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
TD, TARGET = 252, 0.10
PATHS, BLOCK, SEED, PART = 2000, 3, 20261214, 250
CRISIS = 0.10  # worst tenth of 60/40's months, as signals/condition.py
BENCH = ["60/40", "SPY"]
SCALES = ("raw", "vol10", "dd10")
SAMPLES = {  # what is cut out
    "all": [],
    "no_2020": [("2020-01-01", "2020-12-31")],
    "no_autumn_2008": [("2008-09-01", "2008-11-30")],
    "neither": [("2008-09-01", "2008-11-30"), ("2020-01-01", "2020-12-31")],
}
NAMES = (
    "sharpe",
    "excess",
    "vol",
    "max_dd",
    "calmar",
    "worst_month",
    "skew_m",
    "beta",
    "crisis",
    "k",
)


def cut_out(f: pd.DataFrame, sample: str) -> pd.DataFrame:
    keep = pd.Series(True, index=f.index)
    for a, b in SAMPLES[sample]:
        keep.loc[a:b] = False
    return f[keep]


def by_month(x: np.ndarray, index: pd.DatetimeIndex) -> tuple[np.ndarray, np.ndarray]:
    """(month x day values padded with zeros, month x day mask)."""
    month = pd.factorize(index.to_period("M"))[0]
    day = pd.Series(month).groupby(month).cumcount().to_numpy()
    out = np.zeros((month.max() + 1, day.max() + 1))
    mask = np.zeros_like(out, dtype=bool)
    out[month, day], mask[month, day] = x, True
    return out, mask


def deepest(total: np.ndarray) -> np.ndarray:
    """Deepest fall of each row's compounded path, from a start at 1. Positive number."""
    level = np.cumprod(1 + total, axis=1)
    return (1 - level / np.maximum(np.maximum.accumulate(level, axis=1), 1.0)).max(
        axis=1
    )


def k_for_fall(ex: np.ndarray, cash: np.ndarray, target: float = TARGET) -> np.ndarray:
    """The multiple of each row's excess return whose deepest fall is ``target``."""
    lo, hi = np.full(len(ex), 0.01), np.full(len(ex), 30.0)
    for _ in range(26):
        mid = np.sqrt(lo * hi)
        over = deepest(np.maximum(cash + mid[:, None] * ex, -0.99)) > target
        lo, hi = np.where(over, lo, mid), np.where(over, mid, hi)
    return lo


def numbers(
    ex: np.ndarray, cash: np.ndarray, mask: np.ndarray, spy: np.ndarray, mix: np.ndarray
) -> dict[str, np.ndarray]:
    """Every number of one curve on each scale. All inputs are path x month x day; result path x scale."""
    p = len(ex)
    flat = ex.reshape(p, -1)
    c, s = cash.reshape(p, -1), spy.reshape(p, -1)
    n = mask.reshape(p, -1).sum(axis=1)
    mean = flat.sum(axis=1) / n
    sd = np.sqrt(((flat**2).sum(axis=1) - n * mean**2) / (n - 1))
    m_s = s.sum(axis=1) / n
    beta = ((flat * s).sum(axis=1) - n * mean * m_s) / (
        (s**2).sum(axis=1) - n * m_s**2
    )
    bad = np.prod(1 + mix, axis=2) - 1  # 60/40's months
    worst = bad <= np.quantile(bad, CRISIS, axis=1)[:, None]
    ks = np.stack([np.ones(p), TARGET / (sd * np.sqrt(TD)), k_for_fall(flat, c)], 1)
    out = {x: np.empty((p, 3)) for x in NAMES}
    for j in range(3):
        k = ks[:, j]
        total = np.maximum(cash + k[:, None, None] * ex, -0.99)
        month = np.prod(1 + total, axis=2) - 1
        fall = deepest(total.reshape(p, -1))
        z = month - month.mean(axis=1)[:, None]
        out["sharpe"][:, j] = mean / sd * np.sqrt(TD)
        out["excess"][:, j] = k * mean * TD
        out["vol"][:, j] = k * sd * np.sqrt(TD)
        out["max_dd"][:, j] = -fall
        out["calmar"][:, j] = k * mean * TD / fall
        out["worst_month"][:, j] = month.min(axis=1)
        out["skew_m"][:, j] = (z**3).mean(axis=1) / (z**2).mean(axis=1) ** 1.5
        out["beta"][:, j] = k * beta
        out["crisis"][:, j] = (month * worst).sum(axis=1) / worst.sum(axis=1)
        out["k"][:, j] = k
    return out


def draw(months: int, paths: int = PATHS, seed: int = SEED) -> np.ndarray:
    """Months of each path: blocks of three in a row, around the end."""
    rng = np.random.default_rng(seed)
    at = rng.integers(0, months, (paths, int(np.ceil(months / BLOCK))))
    return ((at[:, :, None] + np.arange(BLOCK)) % months).reshape(paths, -1)[:, :months]


def score(f: pd.DataFrame, curves: list[str], paths: int = PATHS) -> tuple[dict, dict]:
    """(numbers of each curve, numbers of each curve on the drawn paths)."""
    cash, mask = by_month(f["cash"].to_numpy(), f.index)
    spy = by_month((f["SPY"] - f["cash"]).to_numpy(), f.index)[0]
    mix = by_month(f["60/40"].to_numpy(), f.index)[0]
    pick = draw(len(cash), paths)
    seen, drawn = {}, {}
    for c in curves:
        ex = by_month((f[c] - f["cash"]).to_numpy(), f.index)[0]
        one = numbers(ex[None], cash[None], mask[None], spy[None], mix[None])
        seen[c] = {
            s: {x: float(one[x][0, j]) for x in NAMES} for j, s in enumerate(SCALES)
        }
        parts = [
            numbers(ex[i], cash[i], mask[i], spy[i], mix[i])
            for i in np.array_split(pick, max(1, paths // PART))
        ]
        drawn[c] = {x: np.concatenate([q[x] for q in parts]) for x in NAMES}
    return seen, drawn


def differences(seen: dict, drawn: dict, pairs: list[tuple[str, str]]) -> dict:
    """Row minus baseline: the number, the 95% interval, and the share of paths above 0."""
    out = {}
    for row, base in pairs:
        out[row] = {}
        for j, s in enumerate(SCALES):
            out[row][s] = {}
            for x in NAMES[:-1]:
                d = drawn[row][x][:, j] - drawn[base][x][:, j]
                lo, hi = np.percentile(d, [2.5, 97.5])
                out[row][s][x] = [
                    seen[row][s][x] - seen[base][s][x],
                    float(lo),
                    float(hi),
                    float((d > 0).mean()),
                ]
    return out


def fall_dates(f: pd.DataFrame, c: str) -> list:
    level = (1 + f[c]).cumprod()
    dd = level / np.maximum(level.cummax(), 1.0) - 1
    low = dd.idxmin()
    top = dd.loc[:low]
    top = top[top >= 0].index
    return [str((top[-1] if len(top) else f.index[0]).date()), str(low.date())]


def by_alarm(f: pd.DataFrame, run: dict) -> dict:
    """What each alarm added to the book, in % of NAV at raw size: from the open after ``on`` to the last session it touches."""
    out = {}
    days = f.index
    for key, alarms in run["alarms"].items():
        rows = []
        for a in alarms:
            i = days.get_loc(pd.Timestamp(a["on"])) + 1
            j = (
                days.get_loc(pd.Timestamp(a["back"])) + 1
                if a["back"]
                else len(days) - 1
            )
            line = dict(a)
            for book in ("trend", "core"):
                c = f"{key}|{book}"
                for tag, col in ((book, c), (book + "_3x", c + "|3x")):
                    d = np.log1p(f[col]) - np.log1p(f[book])
                    line[tag] = float(np.expm1(d.iloc[i : j + 1].sum()) * 100)
            rows.append(line)
        out[key] = rows
    return out


def main() -> None:
    f = pd.read_csv(OUT / "daily.csv.gz", index_col="date", parse_dates=True)
    run = json.loads((OUT / "run.json").read_text())
    if f.index.max() > pd.Timestamp(run["clock"]):
        raise SystemExit("a row after the training period")
    pairs = [(f"{r}|{b}", b) for r in run["alarms"] for b in ("trend", "core")]
    dear = [(a + "|3x", b) for a, b in pairs]
    res = {"samples": {}, "paths": PATHS, "block_months": BLOCK, "seed": SEED}
    for sample in SAMPLES:
        g = cut_out(f, sample)
        use = pairs + (dear if sample == "all" else [])
        curves = ["trend", "core", *BENCH, *[a for a, _ in use]]
        seen, drawn = score(g, curves)
        res["samples"][sample] = {
            "sessions": len(g),
            "curves": seen,
            "minus_baseline": differences(
                seen, drawn, use + [("trend", "60/40"), ("core", "60/40")]
            ),
        }
        if sample == "all":
            res["fall_dates"] = {c: fall_dates(g, c) for c in curves}
            month = (1 + g["60/40"]).groupby(g.index.to_period("M")).prod() - 1
            res["crisis_months"] = [
                str(m) for m in month[month <= month.quantile(CRISIS)].index
            ]
    res["by_alarm"] = by_alarm(f, run)
    (OUT / "score.json").write_text(json.dumps(res, indent=1) + "\n")


if __name__ == "__main__":
    main()
