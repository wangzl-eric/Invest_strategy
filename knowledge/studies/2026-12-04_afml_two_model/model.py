# 2026-12-04: created by researcher afml-etf-meta, assignment G55 (owner decisions DX72-DX74).
"""Model one: three-class direction model at G49 settings, purged-CV importance of columns.

plan.md s.6 and s.8. The method follows G52's family reads: purged folds over the training events,
permutation of the columns together (or refit without them), whole months resampled for the interval.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/model.py selftest
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/model.py time <cache.pkl>
"""

from __future__ import annotations

import pickle
import sys
import time

import base  # first: it puts the G49 and G52 study folders on the path
import numpy as np
import pandas as pd
import panel
import reads
import walk
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

CLASSES = (-1, 0, 1)


class Model3:
    def __init__(self, kind: str):
        self.kind = kind

    def fit(self, x: np.ndarray, y: np.ndarray, w: np.ndarray) -> "Model3":
        if self.kind == "logistic":
            self.scaler = StandardScaler().fit(x)
            self.model = LogisticRegression(C=1.0, max_iter=1000)
            self.model.fit(self.scaler.transform(x), y, sample_weight=w)
        else:
            # an early training window can hold no value of a late-starting column: leave it out of this fit
            # (the library refuses an empty column)
            self.keep = ~np.isnan(x).all(axis=0)
            self.model = HistGradientBoostingClassifier(**walk.HGB_PARAMS)
            self.model.fit(x[:, self.keep], y, sample_weight=w)
        assert tuple(self.model.classes_) == CLASSES
        return self

    def proba(self, x: np.ndarray) -> np.ndarray:
        """Columns: P(-1), P(0), P(+1)."""
        if self.kind == "logistic":
            x = self.scaler.transform(x)
        else:
            x = x[:, self.keep]
        return self.model.predict_proba(x)

    def loss(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        p = self.proba(x)[np.arange(len(y)), y + 1]
        return -np.log(np.clip(p, 1e-12, 1.0))


def weights(ev: pd.DataFrame) -> np.ndarray:
    """Average uniqueness scaled to mean 1 (G49)."""
    u = ev["uniq"].to_numpy()
    return u / np.nanmean(u)


def importance(
    frames: dict,
    ev: pd.DataFrame,
    splits: list,
    permute: dict,
    drop: dict,
    seed,
) -> list:
    """For each model, the rise in out-of-fold log loss when a group of columns is permuted together
    (``permute``) or left out of the fit (``drop``), with its 95% month-block interval.

    ``frames``: model -> feature frame aligned with ``ev``; ``permute`` and ``drop``: name -> model -> columns.
    """
    y, w = ev["y"].to_numpy(int), weights(ev)
    months = reads.Months(ev["t0"])
    rows = []
    for kind, frame in frames.items():
        rng = np.random.default_rng(seed)
        x, cols = frame.to_numpy(
            np.float64 if kind == "logistic" else np.float32
        ), list(frame)
        delta = {n: np.zeros(len(ev)) for n in [*permute, *drop]}
        tested = np.zeros(len(ev), bool)
        for i, j in splits:
            full = Model3(kind).fit(x[i], y[i], w[i])
            ref = full.loss(x[j], y[j])
            tested[j] = True
            for name, by_model in permute.items():
                idx = [cols.index(c) for c in by_model[kind]]
                z = x[j].copy()
                total = np.zeros(len(j))
                for _ in range(reads.N_PERM):
                    z[:, idx] = x[j][np.ix_(rng.permutation(len(j)), idx)]
                    total += full.loss(z, y[j])
                delta[name][j] = total / reads.N_PERM - ref
            for name, by_model in drop.items():
                keep = [k for k, c in enumerate(cols) if c not in by_model[kind]]
                less = Model3(kind).fit(x[np.ix_(i, keep)], y[i], w[i])
                delta[name][j] = less.loss(x[np.ix_(j, keep)], y[j]) - ref
        used = np.where(tested, w, 0.0)
        for name, d in delta.items():
            value, lo, hi = months.ratio(used * d, used)
            rows.append(
                {"group": name, "model": kind, "value": value, "lo": lo, "hi": hi}
            )
    return rows


def selftest() -> None:
    """Made-up events with one informative column: found by both models; a noise column is not."""
    rng = np.random.default_rng(walk.SEED)
    n_days, k = 900, 12
    cal = pd.bdate_range("2005-01-03", periods=n_days + 30)
    p0 = np.repeat(np.arange(n_days), k)
    n = len(p0)
    good, noise = rng.standard_normal(n), rng.standard_normal(n)
    latent = 0.4 * good + rng.standard_normal(n)
    ev = pd.DataFrame(
        {
            "p0": p0,
            "p1": p0 + 5,
            "t0": cal[p0],
            "y": np.digitize(latent, [-0.5, 0.5]) - 1,
            "uniq": 0.2,
        }
    )
    x = pd.DataFrame({"good": good, "noise": noise, "other": rng.standard_normal(n)})
    both = {m: ["good"] for m in walk.MODELS}
    permute = {"good": both, "noise": {m: ["noise"] for m in walk.MODELS}}
    rows = pd.DataFrame(
        importance(
            {m: x for m in walk.MODELS},
            ev,
            reads.folds(ev, cal),
            permute,
            {"without": both},
            1,
        )
    ).set_index(["group", "model"])
    for m in walk.MODELS:
        assert (
            rows.loc[("good", m), "lo"] > 0 and rows.loc[("without", m), "lo"] > 0
        ), rows
        # a noise column's interval can exclude 0 by chance (the IC 0 controls count how often):
        # here only its size is checked
        assert (
            abs(rows.loc[("noise", m), "value"]) < 0.01 * rows.loc[("good", m), "value"]
        ), rows
    print("selftest ok")


def timing(path: str) -> None:
    """Seconds for one fold fit per model on the real feature matrix, with the labels randomly permuted
    (no real pairing is fitted)."""
    with open(path, "rb") as f:
        built = pickle.load(f)
    data = built["data"]
    for label in base.LABELS:
        ev = base.events(data, label, built["classes"])
        break
    trees, linear = panel.matrices(built, ev)
    ev = ev.assign(y=np.random.default_rng(0).permutation(ev["y"].to_numpy()))
    i, j = reads.folds(ev, data["tr"].index)[2]
    y, w = ev["y"].to_numpy(int), weights(ev)
    for kind, frame in (("logistic", linear), ("hgb", trees)):
        x = frame.to_numpy(np.float64 if kind == "logistic" else np.float32)
        t = time.time()
        m = Model3(kind).fit(x[i], y[i], w[i])
        fit = time.time() - t
        t = time.time()
        m.loss(x[j], y[j])
        print(
            kind,
            "events",
            len(ev),
            "columns",
            x.shape[1],
            "train",
            len(i),
            "fit s",
            round(fit, 1),
            "predict s",
            round(time.time() - t, 2),
            flush=True,
        )


if __name__ == "__main__":
    if sys.argv[1] == "selftest":
        selftest()
    else:
        timing(sys.argv[2])
