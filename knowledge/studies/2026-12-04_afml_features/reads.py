"""Within-side reads (plan.md s.5): purged-CV losses, block permutation importance, month-block bootstrap."""

import numpy as np
import pandas as pd
import walk

N_BOOT = 1000
N_PERM = 5
SEED = walk.SEED


class Months:
    """Whole calendar months resampled together; one fixed set of draws per sample, so reads pair."""

    def __init__(self, t0: pd.Series):
        self.ids = pd.factorize(t0.dt.to_period("M"))[0]
        self.m = int(self.ids.max()) + 1
        rng = np.random.default_rng(SEED)
        self.draws = rng.multinomial(self.m, np.full(self.m, 1 / self.m), size=N_BOOT)

    def ratio(self, num: np.ndarray, den: np.ndarray) -> tuple:
        """sum(num)/sum(den) with its 95% month-block interval."""
        n = np.bincount(self.ids, num, self.m)
        d = np.bincount(self.ids, den, self.m)
        boot = (self.draws @ n) / (self.draws @ d)
        lo, hi = np.quantile(boot, [0.025, 0.975])
        return float(n.sum() / d.sum()), float(lo), float(hi)

    def auc(self, y: np.ndarray, p: np.ndarray, w: np.ndarray) -> tuple:
        """Weighted AUC and its bootstrap draws."""
        g = np.unique(p, return_inverse=True)[1]
        out = np.empty(N_BOOT + 1)
        mult = np.vstack([np.ones(self.m), self.draws])
        for b in range(N_BOOT + 1):
            wb = w * mult[b][self.ids]
            pos = np.bincount(g, wb * y)
            neg = np.bincount(g, wb * (1 - y))
            below = np.cumsum(neg) - neg
            out[b] = (pos @ (below + 0.5 * neg)) / (pos.sum() * neg.sum())
        return float(out[0]), out[1:]


def loss(y: np.ndarray, p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-12, 1 - 1e-12)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def folds(frame: pd.DataFrame, cal: pd.DatetimeIndex) -> list:
    return list(walk.purged_folds(frame, cal))


def cv(
    frame: pd.DataFrame, splits: list, kind: str, features: list, blocks: dict, seed
) -> tuple:
    """Per-event purged-CV loss, and per block the mean loss rise when its columns are permuted together.

    ``purged_kfold_split`` never tests the last ``n_sessions % 5`` sessions (at most 4): their rows get
    weight 0 in the returned evaluation weights.
    """
    rng = np.random.default_rng(seed)
    x = frame[features].to_numpy(float)
    y = frame["meta"].to_numpy(int)
    w = frame["w"].to_numpy(float)
    base = np.full(len(frame), np.nan)
    delta = {name: np.full(len(frame), np.nan) for name in blocks}
    for i, j in splits:
        m = walk.MetaModel(kind).fit(x[i], y[i], w[i])
        base[j] = loss(y[j], m.predict(x[j]))
        for name, cols in blocks.items():
            idx = [features.index(c) for c in cols]
            total = np.zeros(len(j))
            for _ in range(N_PERM):
                z = x[j].copy()
                z[:, idx] = x[j][np.ix_(rng.permutation(len(j)), idx)]
                total += loss(y[j], m.predict(z))
            delta[name][j] = total / N_PERM - base[j]
    tested = np.isfinite(base)
    assert frame["p0"][~tested].nunique() < walk.N_FOLDS
    delta = {k: np.where(tested, v, 0.0) for k, v in delta.items()}
    return np.where(tested, base, 0.0), delta, np.where(tested, w, 0.0)
