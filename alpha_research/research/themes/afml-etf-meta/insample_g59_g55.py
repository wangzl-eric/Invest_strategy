# 2026-12-07: created by researcher afml-etf-meta, goal G59 item 5 (diagnostic, not a trial). Plan: insample_g59.md s.11.
"""G59 item 5: G55's direction model (model one, three classes) in sample against out of sample, no refit.

G55's yearly fits on the training period (looks 23-24, data to 2021-12-31) are loaded from the git-ignored
``data/ml_deliverables/g55/fit/``. G55's feature state is rebuilt with G55's own code at the clock 2021-12-31 and
checked against the hashes G55 recorded (prices, events) and against G55's recorded out-of-sample AUC. Then each
year's model scores the rows it was fit on (in sample) and that year's events (out of sample), with G55's own
statistic (DX82: AUC of P(+1) - P(-1) within ETF x year) and F1 per class. Run from the repo root, PYTHONPATH=.:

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
from sklearn.metrics import f1_score  # noqa: E402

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
RECORDED = G55 / "data" / "stage_c" / "m1_quality.csv"
OUT = HERE / "insample_g59_g55.json"
CLASSES = (-1, 0, 1)
READ_FROM = 2006  # G55's reads start in 2006 (plan step 7)


def f1s(y: np.ndarray, p: np.ndarray, w: np.ndarray) -> dict:
    guess = np.array(CLASSES)[p.argmax(axis=1)]
    per = f1_score(y, guess, labels=list(CLASSES), average=None, zero_division=0)
    return {
        "f1_down": float(per[0]),
        "f1_none": float(per[1]),
        "f1_up": float(per[2]),
        "macro_f1": float(per.mean()),
        "macro_f1_weighted": float(
            f1_score(
                y,
                guess,
                labels=list(CLASSES),
                average="macro",
                sample_weight=w,
                zero_division=0,
            )
        ),
    }


def score(col, year, y, w, p) -> dict:
    auc, used, skipped = negative_dx82.within_etf_year_auc(
        col, year, y, p[:, 2] - p[:, 0], w
    )
    return {
        "auc_within": auc,
        "strata": used,
        "strata_skipped": skipped,
        **f1s(y, p, w),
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
    out = {"clock": CLOCK, "checks": {}, "rows": [], "pooled": {}}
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
            pooled = null_worlds.auc(ev, probs[kind], READ_FROM)
            rec = float(recorded.loc[(label, kind), "auc_within_year"])
            out["checks"][f"{label}/{kind}"] = {
                "pooled_oos_auc": pooled,
                "g55_recorded": rec,
                "gap": abs(pooled - rec),
            }
            assert (
                abs(pooled - rec) < 1e-6
            ), f"{label}/{kind}: G55's recorded AUC not reproduced"
            oos_rows = year >= READ_FROM
            out["pooled"][f"{label}/{kind}"] = score(
                col[oos_rows],
                year[oos_rows],
                y[oos_rows],
                w[oos_rows],
                probs[kind][oos_rows],
            )
            for k in (
                "macro_f1",
                "macro_f1_weighted",
            ):  # reported beside G55's recorded values, not asserted
                out["checks"][f"{label}/{kind}"][f"{k}_gap"] = abs(
                    out["pooled"][f"{label}/{kind}"][k]
                    - float(recorded.loc[(label, kind), k])
                )
            x = state["x"][kind]
            for target in sorted(by_year):
                if target < READ_FROM:
                    continue
                tr = state["p1"] < state["cut"][target]
                te = year == target
                fitted = by_year[target]
                row = {
                    "label": label,
                    "model": kind,
                    "year": int(target),
                    "n_train": int(tr.sum()),
                    "n_test": int(te.sum()),
                }
                row |= {
                    f"is_{k}": v
                    for k, v in score(
                        col[tr], year[tr], y[tr], w[tr], fitted.proba(x[tr])
                    ).items()
                }
                row |= {
                    f"oos_{k}": v
                    for k, v in score(
                        col[te], year[te], y[te], w[te], fitted.proba(x[te])
                    ).items()
                }
                out["rows"].append(row)
            print(f"{label} {kind} done, {time.time() - t0:.0f} s", flush=True)
    out["seconds"] = round(time.time() - t0, 1)
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    print(OUT)


if __name__ == "__main__":
    if sys.argv[1:] != ["run"]:
        raise SystemExit(__doc__)
    run()
