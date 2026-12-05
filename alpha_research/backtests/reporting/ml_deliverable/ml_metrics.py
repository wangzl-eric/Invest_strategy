"""Model quality out of sample, from saved predictions (DX79 section 1, DX82). Evaluation only: nothing is fitted.

* AUC within asset and test year: one stratum is one asset's events in one test year; the AUC of each stratum with
  both classes, uniqueness-weighted mean over strata; strata lacking a class are skipped and counted. This is the
  headline (DX82); the pooled AUC is reported beside it, never as the headline.
* Three classes: the AUC of P(+1) - P(-1) between the +1 and -1 events, and the one-vs-rest macro AUC.
* F1 with precision and recall (macro and per class, with the confusion matrix); a meta-label at its fixed threshold.
* Calibration where a probability sets the bet size: reliability curve (10 equal-frequency bins), Brier, log loss.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

import numpy as np
import pandas as pd


def _sk():
    from sklearn import metrics

    return metrics


def _score(frame: pd.DataFrame, classes: Sequence, prefix: str = "p__") -> np.ndarray:
    """The ranking score: P(+1) - P(-1) for three classes, P(1) for two."""
    if len(classes) == 3:
        return frame[f"{prefix}{classes[2]}"].to_numpy(float) - frame[
            f"{prefix}{classes[0]}"
        ].to_numpy(float)
    return frame[f"{prefix}{classes[-1]}"].to_numpy(float)


def _pairs(frame: pd.DataFrame, classes: Sequence) -> pd.DataFrame:
    """Events the AUC compares: the top against the bottom class (the middle class of three is left out)."""
    return frame[frame["y"].isin([classes[0], classes[-1]])]


def auc_pooled(frame: pd.DataFrame, classes: Sequence, prefix: str = "p__") -> float:
    f = _pairs(frame, classes)
    y = (f["y"] == classes[-1]).to_numpy(int)
    if y.min() == y.max():
        return float("nan")
    return float(
        _sk().roc_auc_score(
            y, _score(f, classes, prefix), sample_weight=f["weight"].to_numpy(float)
        )
    )


def auc_within(
    frame: pd.DataFrame,
    classes: Sequence,
    prefix: str = "p__",
    by: Sequence[str] = ("asset", "test_year"),
) -> Dict[str, float]:
    """Uniqueness-weighted mean of per-stratum AUCs; strata lacking a class are skipped and counted."""
    f = _pairs(frame, classes)
    values, weights, skipped = [], [], 0
    for _, g in f.groupby(list(by)):
        y = (g["y"] == classes[-1]).to_numpy(int)
        if y.min() == y.max():
            skipped += 1
            continue
        w = g["weight"].to_numpy(float)
        values.append(
            _sk().roc_auc_score(y, _score(g, classes, prefix), sample_weight=w)
        )
        weights.append(w.sum())
    if not values:
        return {"auc": float("nan"), "strata": 0, "skipped": skipped}
    return {
        "auc": float(np.average(values, weights=weights)),
        "strata": len(values),
        "skipped": skipped,
    }


def macro_auc(frame: pd.DataFrame, classes: Sequence, prefix: str = "p__") -> float:
    """One-vs-rest AUC averaged over classes (three classes only)."""
    if len(classes) < 3:
        return float("nan")
    sk = _sk()
    out = []
    for c in classes:
        y = (frame["y"] == c).to_numpy(int)
        if y.min() == y.max():
            continue
        out.append(
            sk.roc_auc_score(
                y,
                frame[f"{prefix}{c}"].to_numpy(float),
                sample_weight=frame["weight"].to_numpy(float),
            )
        )
    return float(np.mean(out)) if out else float("nan")


def predicted(
    frame: pd.DataFrame,
    classes: Sequence,
    prefix: str = "p__",
    threshold: Optional[float] = None,
):
    if threshold is not None:
        return np.where(
            frame[f"{prefix}{classes[-1]}"].to_numpy(float) > threshold,
            classes[-1],
            classes[0],
        )
    probs = frame[[f"{prefix}{c}" for c in classes]].to_numpy(float)
    return np.asarray(classes)[probs.argmax(axis=1)]


def f1_block(
    frame: pd.DataFrame,
    classes: Sequence,
    prefix: str = "p__",
    threshold: Optional[float] = None,
) -> Dict[str, object]:
    """Macro-F1, per-class F1, precision and recall, and the confusion matrix (rows true, columns predicted)."""
    sk = _sk()
    y, p = frame["y"].to_numpy(), predicted(frame, classes, prefix, threshold)
    prec, rec, f1, support = sk.precision_recall_fscore_support(
        y, p, labels=list(classes), zero_division=0
    )
    return {
        "macro_f1": float(np.mean(f1)),
        "per_class": {
            str(c): {
                "f1": float(f1[k]),
                "precision": float(prec[k]),
                "recall": float(rec[k]),
                "n": int(support[k]),
            }
            for k, c in enumerate(classes)
        },
        "confusion": sk.confusion_matrix(y, p, labels=list(classes)).tolist(),
    }


def calibration(prob, outcome, bins: int = 10) -> Dict[str, object]:
    """Reliability curve on equal-frequency bins, Brier score and log loss of a probability against a 0/1 outcome."""
    sk = _sk()
    prob = np.clip(np.asarray(prob, dtype=float), 1e-6, 1 - 1e-6)
    outcome = np.asarray(outcome, dtype=int)
    edges = np.unique(np.quantile(prob, np.linspace(0, 1, bins + 1)))
    which = np.clip(np.searchsorted(edges, prob, side="right") - 1, 0, len(edges) - 2)
    curve = [
        {
            "mean_p": float(prob[which == b].mean()),
            "hit": float(outcome[which == b].mean()),
            "n": int((which == b).sum()),
        }
        for b in range(len(edges) - 1)
        if (which == b).any()
    ]
    return {
        "curve": curve,
        "brier": float(sk.brier_score_loss(outcome, prob)),
        "log_loss": float(sk.log_loss(outcome, prob, labels=[0, 1])),
        "base_rate": float(outcome.mean()),
    }


def model_one_table(
    frame: pd.DataFrame, classes: Sequence, prefix: str = "p__"
) -> pd.DataFrame:
    """By test year and pooled: events, AUC within asset and year, pooled AUC, macro AUC, macro-F1."""
    rows = []
    groups: List[tuple] = [(str(y), g) for y, g in frame.groupby("test_year")] + [
        ("pooled", frame)
    ]
    for year, g in groups:
        within = auc_within(g, classes, prefix)
        rows.append(
            {
                "test_year": year,
                "events": int(len(g)),
                "auc_within": within["auc"],
                "strata": within["strata"],
                "strata_skipped": within["skipped"],
                "auc_pooled": auc_pooled(g, classes, prefix),
                "macro_auc": macro_auc(g, classes, prefix),
                "macro_f1": f1_block(g, classes, prefix)["macro_f1"],
            }
        )
    return pd.DataFrame(rows)


def model_two_table(frame: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """By test year and pooled: signals, AUC of q, F1, precision and recall at the fixed threshold, Brier, log loss."""
    rows = []
    frame = frame.assign(**{"p__0": 1 - frame["q"], "p__1": frame["q"]})
    groups: List[tuple] = [(str(y), g) for y, g in frame.groupby("test_year")] + [
        ("pooled", frame)
    ]
    for year, g in groups:
        f1 = f1_block(g, [0, 1], threshold=threshold)["per_class"]["1"]
        cal = calibration(g["q"], g["y"])
        rows.append(
            {
                "test_year": year,
                "signals": int(len(g)),
                "auc": auc_pooled(g, [0, 1]),
                "f1": f1["f1"],
                "precision": f1["precision"],
                "recall": f1["recall"],
                "brier": cal["brier"],
                "log_loss": cal["log_loss"],
                "base_rate": cal["base_rate"],
            }
        )
    return pd.DataFrame(rows)


__all__ = [
    "auc_pooled",
    "auc_within",
    "calibration",
    "f1_block",
    "macro_auc",
    "model_one_table",
    "model_two_table",
    "predicted",
]
