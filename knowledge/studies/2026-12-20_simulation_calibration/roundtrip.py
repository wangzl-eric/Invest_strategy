# 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G177, plan_c.md section C1).
"""What survives when a known strategy is run on fake copies of its own markets. Decides nothing (DX155).

Run: PYTHONPATH=.:<this folder> python <this folder>/roundtrip.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SEED, DRAWS, BATCH, W = 20261220, 2000, 250, 52
NAMES = ("stocks", "treasury", "basket")


def roll(x: np.ndarray, n: int) -> np.ndarray:
    """Sum over the last ``n`` weeks, NaN before there are ``n``. Time is axis 1."""
    c = np.cumsum(np.concatenate([np.zeros_like(x[:, :1]), x], 1), 1)
    out = np.full(x.shape, np.nan)
    out[:, n - 1 :] = c[:, n:] - c[:, :-n]
    return out


def book(r: np.ndarray, last: np.ndarray, trend: bool) -> np.ndarray:
    """``r``: draws x weeks x markets. Positions set on weeks where ``last`` is true, earned from the next week."""
    s = roll(r, W)
    m, q = roll(r, 26) / 26, roll(r**2, 26) / 26
    vol = np.sqrt(np.maximum(q - m**2, 1e-12) * 26 / 25 * W)
    want = (np.sign(s) if trend else np.ones_like(s)) * 0.10 / vol
    want[np.isnan(s)] = 0.0
    at = np.maximum.accumulate(np.where(last, np.arange(len(last)), -1))
    held = np.where((at >= 0)[None, :, None], want[:, np.maximum(at, 0)], 0.0)
    return (held[:, :-1] * r[:, 1:]).mean(2)


def depth(x: np.ndarray) -> tuple:
    """Deepest fall of the compounded curve with its peak and trough positions (position 0 is the start)."""
    v = np.concatenate([np.zeros((len(x), 1)), np.cumsum(np.log1p(x), 1)], 1)
    fall = v - np.maximum.accumulate(v, 1)
    low = fall.argmin(1)
    top = np.array([v[i, : k + 1].argmax() for i, k in enumerate(low)])
    return np.expm1(fall.min(1)), top, low


def by_month(x: np.ndarray, month: np.ndarray) -> np.ndarray:
    starts = np.flatnonzero(np.r_[True, month[1:] != month[:-1]])
    return np.expm1(np.add.reduceat(np.log1p(x), starts, axis=1))


def reads(book_m: np.ndarray, mix_m: np.ndarray) -> dict:
    """The four numbers, on months (both arrays draws x months)."""
    down = mix_m < 0
    _, top, low = depth(mix_m)
    log = np.concatenate(
        [np.zeros((len(book_m), 1)), np.cumsum(np.log1p(book_m), 1)], 1
    )
    i = np.arange(len(book_m))
    return {
        "sharpe": book_m.mean(1) / book_m.std(1, ddof=1) * np.sqrt(12),
        "down_month_mean": (book_m * down).sum(1) / down.sum(1),
        "in_the_deepest_fall": np.expm1(log[i, low] - log[i, top]),
        "max_drawdown": depth(book_m)[0],
    }


def world(r: np.ndarray, last: np.ndarray, month: np.ndarray) -> tuple:
    """Monthly returns of trend, always long and the 60/40, after the first year."""
    use = slice(W, None)
    mix = by_month((0.6 * r[:, 1:, 0] + 0.4 * r[:, 1:, 1])[:, use], month[1:][use])
    return (
        by_month(book(r, last, True)[:, use], month[1:][use]),
        by_month(book(r, last, False)[:, use], month[1:][use]),
        mix,
    )


def blocks(n: int, size: int, draws: int, rng) -> np.ndarray:
    start = rng.integers(0, n, (draws, int(np.ceil(n / size))))
    return ((start[:, :, None] + np.arange(size)) % n).reshape(draws, -1)[:, :n]


def main() -> None:
    import calibration as K

    s = K.streams()
    real = (
        pd.concat({k: s[k] for k in NAMES}, axis=1, sort=True)
        .loc["1993-01-15":"2021-12-31"]
        .dropna()
    )
    x, month = (
        real.to_numpy(),
        real.index.year.to_numpy() * 12 + real.index.month.to_numpy(),
    )
    last = np.r_[month[1:] != month[:-1], True]
    n = len(x)
    t, lo, mix = world(x[None], last, month)
    truth = {"trend": reads(t, mix), "always long": reads(lo, mix)}
    rng = np.random.default_rng(SEED)
    root = np.linalg.cholesky(np.cov(x.T))
    makers = {
        "made-up markets": lambda d: x.mean(0) + rng.standard_normal((d, n, 3)) @ root.T
    }
    for size in (4, 13, 26, 52):
        makers[f"real weeks, blocks of {size}"] = lambda d, size=size: x[
            blocks(n, size, d, rng)
        ]
    out = {"trend": {}, "always long": {}}
    for name, make in makers.items():
        parts = {k: [] for k in out}
        for _ in range(DRAWS // BATCH):
            a, b, m = world(make(BATCH), last, month)
            parts["trend"].append(reads(a, m))
            parts["always long"].append(reads(b, m))
        for k, p in parts.items():
            out[k][name] = {q: np.concatenate([z[q] for z in p]) for q in p[0]}
    i = blocks(t.shape[1], 6, DRAWS, rng)
    for k, series in (("trend", t), ("always long", lo)):
        out[k]["its own months, blocks of 6"] = reads(series[0][i], mix[0][i])
    res = {
        "made": pd.Timestamp.now(tz="Asia/Singapore").isoformat(timespec="seconds"),
        "from": str(real.index[W + 1].date()),
        "to": str(real.index[-1].date()),
        "weeks": n - W - 1,
        "months": int(t.shape[1]),
        "down_months": int((mix < 0).sum()),
        "deepest_fall_of_the_mix": float(depth(mix)[0][0]),
        "real": {k: {q: float(v[0]) for q, v in d.items()} for k, d in truth.items()},
        "fakes": {
            k: {
                f: {
                    q: {
                        "mean": float(v.mean()),
                        "share_at_or_above_real": float((v >= truth[k][q][0]).mean()),
                    }
                    for q, v in d.items()
                }
                for f, d in g.items()
            }
            for k, g in out.items()
        },
    }
    (HERE / "results/roundtrip.json").write_text(json.dumps(res, indent=1) + "\n")
    with open(HERE / "sandbox_log.jsonl", "a") as f:
        f.write(
            json.dumps(
                {
                    "when": res["made"],
                    "event": "roundtrip.py: 12-month trend on three series and on fake copies of them",
                    "data_to": "2021-12-31",
                    "trial": False,
                }
            )
            + "\n"
        )
    print({k: v for k, v in res.items() if k not in ("real", "fakes")})
    for k in out:
        print(k, "REAL", {q: round(v, 4) for q, v in res["real"][k].items()})
        for f, d in res["fakes"][k].items():
            print(
                "   %-28s" % f,
                {
                    q: (round(v["mean"], 4), round(v["share_at_or_above_real"], 2))
                    for q, v in d.items()
                },
            )


if __name__ == "__main__":
    main()
