"""Does the score code find a lag that is there, and nothing when there is none? Made-up returns, code test only.

2026-12-22: researcher session rf-team-g160-bond-state (G266). No result of the card comes from these numbers.
Five groups of eight names share a factor each; with ``lag`` > 0 a name also earns, over the next 21 sessions,
``lag`` times what its group's other names made minus what it made itself in the last 21.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda.predictive import forward_returns
from knowledge.shared.eda.stats import row_spearman

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("idea068_linked", HERE / "linked.py")
linked = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(linked)


def made_up(lag: float, seed: int, months: int = 120) -> dict:
    rng = np.random.default_rng(seed)
    n, per = 40, 8
    group = np.repeat(np.arange(5), per)
    out, last = [], np.zeros(n)
    for _ in range(months):
        factor = rng.normal(0, 0.008, (21, 5))
        day = factor[:, group] + rng.normal(0, 0.008, (21, n))
        gap = np.array(
            [
                last[(group == group[i]) & (np.arange(n) != i)].mean() - last[i]
                for i in range(n)
            ]
        )
        day = day + lag * gap / 21
        last = np.prod(1 + day, axis=0) - 1
        out.append(day)
    idx = pd.bdate_range("2001-01-01", periods=21 * months)
    ret = pd.DataFrame(
        np.vstack(out), index=idx, columns=[f"N{i:02d}" for i in range(n)]
    )
    return {
        "ret": ret,
        "close": pd.DataFrame(100.0, index=idx, columns=ret.columns),
        "volume": pd.DataFrame(1e6, index=idx, columns=ret.columns),
    }


if __name__ == "__main__":
    for lag in (0.3, 0.0):
        panel = made_up(lag, seed=68)
        m = linked.build(panel)
        ic = row_spearman(m.Z, forward_returns(panel["ret"], 21)).dropna()
        same = np.mean(
            [
                np.mean([int(x[1:]) // 8 == int(k[1:]) // 8 for x in v])
                for k, v in m.links[m.Z.index[-1]].items()
            ]
        )
        print(
            f"planted lag {lag}: mean rank IC {ic.mean():+.3f} over {len(ic)} month-ends; "
            f"linked names from the own group {same:.0%}"
        )
