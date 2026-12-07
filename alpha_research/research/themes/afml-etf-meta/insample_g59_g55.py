# 2026-12-07: created by researcher afml-etf-meta, goal G59 item 5 (diagnostic, not a trial). Plan: insample_g59.md s.11-12.
"""G59 item 5: G55's direction model (model one, three classes) in sample against out of sample, no refit.

G55's yearly fits on the training period (looks 23-24, data to 2021-12-31) are loaded from the git-ignored
``data/ml_deliverables/g55/fit/``. G55's feature state is rebuilt with G55's own code at the clock 2021-12-31 and
checked against the hashes G55 recorded (prices, events) and against G55's recorded out-of-sample scores. Then each
year's model scores the rows it was fit on (in sample) and that year's events (out of sample), on its own label
(the three-class triple-barrier label, s.12): G55's AUC within ETF x year (DX82), the confusion matrix of the arg-max
class with precision and recall against each class's base rate, F1, and log loss and Brier against G55's base-rate
predictor (each ETF's class shares over the fit's training labels, s.3). G55's saved random-price reference
(127 worlds) is quoted beside it. Run from the repo root, PYTHONPATH=.:

    python alpha_research/research/themes/afml-etf-meta/insample_g59_g55.py run
"""

from __future__ import annotations

import os

for _v in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
):
    os.environ.setdefault(_v, "1")

import json  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import f1_score, log_loss  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
G55 = ROOT / "knowledge" / "studies" / "2026-12-04_afml_two_model"
sys.path.insert(0, str(G55))

import base  # noqa: E402  (G55, unchanged; first: it puts the G49 and G52 folders on the path)
import negative_dx82  # noqa: E402
import null_worlds  # noqa: E402
import panel  # noqa: E402
import real  # noqa: E402

CLOCK = "2021-12-31"
FIT = ROOT / "data" / "ml_deliverables" / "g55" / "fit"
REFERENCE = ROOT / "data" / "ml_deliverables" / "g55" / "reference" / "worlds.csv"
RECORDED = G55 / "data" / "stage_c" / "m1_quality.csv"
OUT = HERE / "insample_g59_g55.json"
CLASSES = (-1, 0, 1)
NAMES = {-1: "down", 0: "none", 1: "up"}
READ_FROM = 2006  # G55's reads start in 2006 (plan step 7)


def shares(y: np.ndarray, col: np.ndarray, train: np.ndarray) -> tuple:
    """G55's base-rate predictor: each ETF's class shares over the training labels (unweighted), all ETFs' where none."""
    onehot = pd.DataFrame({c: y[train] == c for c in CLASSES}, dtype=float)
    return onehot.groupby(col[train]).mean(), onehot.mean()


def base_probs(table, overall, col: np.ndarray) -> np.ndarray:
    return table.reindex(col).fillna(overall).to_numpy()


def brier(y: np.ndarray, p: np.ndarray) -> float:
    onehot = np.stack([y == c for c in CLASSES], axis=1).astype(float)
    return float(((p - onehot) ** 2).sum(axis=1).mean())


def score(col, year, y, w, p, q) -> dict:
    """All on the three-class label: AUC within ETF x year, confusion matrix, precision/recall, F1, LL and Brier."""
    auc, used, skipped = negative_dx82.within_etf_year_auc(
        col, year, y, p[:, 2] - p[:, 0], w
    )
    guess = np.array(CLASSES)[p.argmax(axis=1)]
    out = {
        "auc_within": auc,
        "strata": used,
        "strata_skipped": skipped,
        "n": int(len(y)),
    }
    conf = {
        f"{NAMES[a]}->{NAMES[b]}": int(((y == a) & (guess == b)).sum())
        for a in CLASSES
        for b in CLASSES
    }
    out["confusion_true_to_pred"] = conf
    for c in CLASSES:
        k = NAMES[c]
        tp = int(((y == c) & (guess == c)).sum())
        out[f"base_{k}"] = float((y == c).mean())
        out[f"pred_share_{k}"] = float((guess == c).mean())
        out[f"prec_{k}"] = (
            tp / int((guess == c).sum()) if (guess == c).any() else float("nan")
        )
        out[f"rec_{k}"] = tp / int((y == c).sum()) if (y == c).any() else float("nan")
    per = f1_score(y, guess, labels=list(CLASSES), average=None, zero_division=0)
    out |= {f"f1_{NAMES[c]}": float(v) for c, v in zip(CLASSES, per)}
    out["macro_f1"] = float(per.mean())
    out["macro_f1_weighted"] = float(
        f1_score(
            y,
            guess,
            labels=list(CLASSES),
            average="macro",
            sample_weight=w,
            zero_division=0,
        )
    )
    out["log_loss"] = float(log_loss(y, np.clip(p, 1e-15, 1), labels=list(CLASSES)))
    out["log_loss_base"] = float(
        log_loss(y, np.clip(q, 1e-15, 1), labels=list(CLASSES))
    )
    out["brier"] = brier(y, p)
    out["brier_base"] = brier(y, q)
    return out


def reference() -> dict:
    """G55's saved random-price reference: the model's AUC within ETF x year on 127 flip worlds (synthetic)."""
    w = pd.read_csv(REFERENCE)
    return {
        f"{lb}/{m}": {
            "worlds": int(len(g)),
            "auc_within_mean": float(g["auc_within_year"].mean()),
            "auc_within_sd": float(g["auc_within_year"].std(ddof=1)),
            "auc_within_q05": float(g["auc_within_year"].quantile(0.05)),
            "auc_within_q95": float(g["auc_within_year"].quantile(0.95)),
        }
        for (lb, m), g in w.groupby(["label", "model"])
    }


def run() -> None:
    if OUT.exists():
        raise SystemExit(f"refused: {OUT.name} exists (one run)")
    t0 = time.time()
    stores = null_worlds.load_models(FIT / "models_m1.pkl")
    recorded = pd.read_csv(RECORDED).set_index(["label", "model"])
    built = panel.build(CLOCK)
    data, classes = built["data"], built["classes"]
    cal = data["tr"].index
    assert cal[-1] <= pd.Timestamp(CLOCK)
    out = {
        "clock": CLOCK,
        "checks": {},
        "rows": [],
        "pooled_oos": {},
        "random_price_reference": reference(),
    }
    for label in base.LABELS:
        meta = json.loads((FIT / f"run_meta_{label}.json").read_text())
        for k in ("tr", "close", "rf"):
            assert (
                real.frame_digest(data[k]) == meta["data_sha256"][k]
            ), f"{label}: {k} differs from G55's fit"
        ev = base.events(data, label, classes)
        digest = real.digest(
            *(ev[c].to_numpy() for c in ("p0", "col", "p1", "y", "uniq"))
        )
        assert digest == meta["events_sha256"], f"{label}: events differ from G55's fit"
        trees, linear = panel.matrices(built, ev)
        frames = {"logistic": linear, "hgb": trees}
        store = stores[label]
        assert {k: list(f.columns) for k, f in frames.items()} == store["columns"]
        state = real.m1_state(frames, ev, cal, real.FIRST_ONE)
        year = ev["t0"].dt.year.to_numpy()
        col, y, w = (ev[c].to_numpy() for c in ("col", "y", "uniq"))
        probs = null_worlds.score_by_year(store["models"], frames, ev)
        for kind, by_year in store["models"].items():
            x = state["x"][kind]
            q_all = np.full((len(ev), 3), np.nan)
            for target in sorted(by_year):
                if target < READ_FROM:
                    continue
                tr = state["p1"] < state["cut"][target]
                te = year == target
                table, overall = shares(y, col, tr)
                q_tr, q_te = base_probs(table, overall, col[tr]), base_probs(
                    table, overall, col[te]
                )
                q_all[te] = q_te
                fitted = by_year[target]
                row = {
                    "label": label,
                    "model": kind,
                    "year": int(target),
                    "n_train": int(tr.sum()),
                }
                row["is"] = score(
                    col[tr], year[tr], y[tr], w[tr], fitted.proba(x[tr]), q_tr
                )
                row["oos"] = score(
                    col[te], year[te], y[te], w[te], fitted.proba(x[te]), q_te
                )
                out["rows"].append(row)
            m = year >= READ_FROM
            pooled = score(col[m], year[m], y[m], w[m], probs[kind][m], q_all[m])
            out["pooled_oos"][f"{label}/{kind}"] = pooled
            rec = recorded.loc[(label, kind)]
            pairs = (
                ("auc_within", "auc_within_year"),
                ("macro_f1", "macro_f1"),
                ("macro_f1_weighted", "macro_f1_weighted"),
                ("log_loss", "m1_log_loss"),
                ("brier", "m1_brier"),
                ("log_loss_base", "base_log_loss"),
                ("brier_base", "base_brier"),
            )
            out["checks"][f"{label}/{kind}"] = {
                mine: {
                    "g59": pooled[mine],
                    "g55_recorded": float(rec[theirs]),
                    "gap": abs(pooled[mine] - float(rec[theirs])),
                }
                for mine, theirs in pairs
            }
            assert (
                out["checks"][f"{label}/{kind}"]["auc_within"]["gap"] < 1e-6
            ), f"{label}/{kind}: G55 not reproduced"
            print(f"{label} {kind} done, {time.time() - t0:.0f} s", flush=True)
    out["seconds"] = round(time.time() - t0, 1)
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    print(OUT)


if __name__ == "__main__":
    if sys.argv[1:] != ["run"]:
        raise SystemExit(__doc__)
    run()
