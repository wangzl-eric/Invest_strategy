"""Does the score code find momentum that is there, and put it where it belongs? Made-up returns, code test only.

2026-12-22: researcher session rf-team-g160-bond-state (G267). No result of the card comes from these numbers.
Three made-up classes of ten names. In case "inside" each name has its own slowly changing drift, the classes
none; in case "class" each class has a drift, the names none; in case "none" neither; in case "only" the names'
drifts average zero inside each class and the classes share shocks that do not persist.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda.predictive import forward_returns
from knowledge.shared.eda.stats import row_spearman

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("idea072_within", HERE / "within.py")
within = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(within)


def made_up(case: str, seed: int, years: int = 12):
    rng = np.random.default_rng(seed)
    n, per, days = 30, 10, 252 * years
    cls_of = np.repeat(np.arange(3), per)
    day = rng.normal(0, 0.01, (days, n))
    for start in range(0, days, 504):  # a new drift every two years
        stop = min(start + 504, days)
        if case == "inside":
            day[start:stop] += rng.normal(0, 0.001, n)
        if case == "only":
            d = rng.normal(0, 0.001, n)
            day[start:stop] += d - np.repeat(d.reshape(3, per).mean(axis=1), per)
        if case == "class":
            day[start:stop] += rng.normal(0, 0.001, 3)[cls_of]
    if case == "only":
        day += rng.normal(0, 0.006, (days, 3))[:, cls_of]
    idx = pd.bdate_range("2000-01-03", periods=days)
    names = [f"N{i:02d}" for i in range(n)]
    ret = pd.DataFrame(day, index=idx, columns=names)
    close = 100 * (1 + ret).cumprod()
    panel = {"ret": ret, "close": close, "volume": close * 0 + 1e6}
    cls = pd.Series(np.array(within.ORDER[:3])[cls_of], index=names)
    return panel, cls


def ic(score: pd.DataFrame, returns: pd.DataFrame) -> float:
    return float(
        row_spearman(score, forward_returns(returns, 21).loc[score.index]).mean()
    )


if __name__ == "__main__":
    for case in ("inside", "only", "class", "none"):
        out = np.zeros(3)
        for seed in range(5):
            panel, cls = made_up(case, seed)
            m = within.build(panel, cls)
            out += [
                ic(m.z, m.rel),
                ic(m.resid, m.ret),
                ic(m.one.where(m.z.notna()), m.ret),
            ]
        print(
            f"{case:7s} inside-class IC {out[0] / 5:+.3f}  beyond the one list {out[1] / 5:+.3f}  "
            f"one list {out[2] / 5:+.3f}"
        )
    panel, cls = made_up("none", 1)
    close, ret = panel["close"].copy(), panel["ret"]
    close.iloc[1000:, 0] *= 8.0  # a 1-for-8 reverse split on day 1000
    volume = panel["volume"].copy()
    volume.iloc[1000:, 0] /= 8.0
    f = within.split_factors(close, ret)
    adj = within.on_latest_shares(volume, f)
    print(
        f"split days found {int(f.notna().sum().sum())}, factor {float(np.nanmax(f.to_numpy())):.2f}, "
        f"volume before/after {float(adj.iloc[999, 0] / adj.iloc[1000, 0]):.2f}"
    )
