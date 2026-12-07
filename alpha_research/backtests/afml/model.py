# 2026-12-07: created by researcher afml-etf-meta, goal G48 (RF-TEAM build, non-trial; DX67).
"""The meta-model (AFML 3.6): probability that the primary's trade earns more than zero.

G49's fixed settings (``walk.MetaModel``, ``walk.HGB_PARAMS``), carried over unchanged. Neither model is random:
logistic regression uses lbfgs, and the gradient-boosted trees run without early stopping or subsampling, with
``random_state`` 0. HGB results still move across scikit-learn versions (G49 saw it between 1.7.2 and 1.9.1).
"""

from __future__ import annotations

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

MODELS = ("logistic", "hgb")
LOGISTIC = dict(C=1.0, max_iter=1000)
HGB_PARAMS = dict(
    learning_rate=0.03,
    max_iter=200,
    max_depth=3,
    min_samples_leaf=200,
    l2_regularization=0.0,
    early_stopping=False,
    random_state=0,
)


class MetaModel:
    """``kind`` "logistic" (standardised features, C 1) or "hgb" (shallow boosted trees). ``fit`` takes sample
    weights, normally the labels' average uniqueness over its mean."""

    def __init__(self, kind: str, hgb_params: dict | None = None):
        if kind not in MODELS:
            raise ValueError(f"kind must be one of {MODELS}")
        self.kind = kind
        self.hgb_params = dict(HGB_PARAMS if hgb_params is None else hgb_params)

    def fit(self, x: np.ndarray, y: np.ndarray, w: np.ndarray) -> "MetaModel":
        if self.kind == "logistic":
            self.scaler = StandardScaler().fit(x)
            self.model = LogisticRegression(**LOGISTIC)
            self.model.fit(self.scaler.transform(x), y, sample_weight=w)
        else:
            self.model = HistGradientBoostingClassifier(**self.hgb_params)
            self.model.fit(x, y, sample_weight=w)
        return self

    def predict(self, x: np.ndarray) -> np.ndarray:
        if self.kind == "logistic":
            x = self.scaler.transform(x)
        return self.model.predict_proba(x)[:, 1]


__all__ = ["HGB_PARAMS", "LOGISTIC", "MODELS", "MetaModel"]
