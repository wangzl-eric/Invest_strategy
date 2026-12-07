# 2026-12-07: created by researcher afml-etf-meta, goal G59 addendum (diagnostic, not a trial). Plan: insample_g59.md s.12.
"""G59 addendum: every score on the model's own label (the meta-label), at G49's settings.

Per yearly fit, in sample and out of sample, per side and both sides: the confusion matrix of G49's plain gate (take
when p > 0.5), precision of each class against its base rate, recall against the share predicted in that class, and
log loss and Brier against two base-rate predictors (the side's training rate; each ETF x side's training rate shrunk
to the side's). Real labels and the main run's 20 rotation draws (same seeds), on the main run's saved event tables.
Also quotes G46's saved strength-0 worlds (random prices, window to 2021-12-31) as the out-of-sample reference.

    python alpha_research/research/themes/afml-etf-meta/insample_g59_labels.py run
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

import gzip  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from concurrent.futures import ProcessPoolExecutor, as_completed  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import insample_g59 as G  # noqa: E402  (the main run's code: events, models, shuffles)

OUT_JSON = HERE / "insample_g59_labels.json"
OUT_ROWS = HERE / "insample_g59_labels_rows.csv.gz"
G46_WORLDS = HERE / "triage_g46_worlds.csv.gz"
SHRINK = 20.0  # pseudo-labels pulling an ETF x side's rate to its side's rate
N_DRAWS = G.N_DRAWS_G49
EXACT = 1e-12  # same code, same inputs: the predictions should be bit-equal
ROWS_PRECISION = 5.0e-11 * (
    1 + 1e-6
)  # half a unit of the 10th significant digit, for an AUC in [0.1, 1)


def brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((p - y) ** 2)) if len(y) else float("nan")


def scores(y, p, side, q_side, q_cell, tag: str) -> dict:
    """Confusion matrix of the plain gate and the label scores, per side and both sides."""
    out = {}
    for name, m in (("L", side > 0), ("S", side < 0), ("both", np.ones(len(y), bool))):
        yy, pp = y[m], p[m]
        take = pp > 0.5
        tp, fp = int((take & (yy == 1)).sum()), int((take & (yy == 0)).sum())
        fn, tn = int((~take & (yy == 1)).sum()), int((~take & (yy == 0)).sum())
        k = f"{tag}_{name}_"
        out |= {
            k + "n": int(len(yy)),
            k + "tp": tp,
            k + "fp": fp,
            k + "fn": fn,
            k + "tn": tn,
        }
        out[k + "base1"] = float(yy.mean()) if len(yy) else float("nan")
        out[k + "share_take"] = float(take.mean()) if len(yy) else float("nan")
        out[k + "prec1"] = tp / (tp + fp) if tp + fp else float("nan")
        out[k + "rec1"] = tp / (tp + fn) if tp + fn else float("nan")
        out[k + "prec0"] = tn / (tn + fn) if tn + fn else float("nan")
        out[k + "rec0"] = tn / (tn + fp) if tn + fp else float("nan")
        out[k + "ll"] = G.log_loss(yy, pp)
        out[k + "ll_side"] = G.log_loss(yy, q_side[m])
        out[k + "ll_cell"] = G.log_loss(yy, q_cell[m])
        out[k + "brier"] = brier(yy, pp)
        out[k + "brier_side"] = brier(yy, q_side[m])
        out[k + "brier_cell"] = brier(yy, q_cell[m])
        if name != "both":
            out[k + "auc"] = G.auc(yy, pp)
    return out


def base_rates(y, w, side, group, n_groups):
    """The side's weighted training rate, and each ETF x side's, shrunk to its side's with SHRINK pseudo-labels."""
    r_side = {s: float(np.average(y[side == s], weights=w[side == s])) for s in (-1, 1)}
    num = np.bincount(group, w * y, n_groups)
    den = np.bincount(group, w, n_groups)
    prior = np.array([r_side[-1], r_side[1]] * (n_groups // 2))
    return r_side, (num + SHRINK * prior) / (den + SHRINK)


def task(spec: tuple) -> dict:
    primary, kind, point, scheme, draw = spec
    d = G._D[primary]
    y = G.labels_for(d, primary, scheme, draw)
    group = d["col"] * 2 + (d["side"] > 0)
    n_groups = int(2 * (d["col"].max() + 1))
    rows = []
    pooled = {k: np.full(len(y), np.nan) for k in ("p", "q_side", "q_cell")}
    for yr in d["years"]:
        tr, w = d["train"][yr], d["weight"][yr]
        te = np.flatnonzero(d["year"] == yr)
        m = G.Model(kind, point).fit(d["x"][tr], y[tr], w)
        r_side, r_cell = base_rates(y[tr], w, d["side"][tr], group[tr], n_groups)
        row = {"year": yr}
        for tag, idx in (("is", tr), ("oos", te)):
            p = m.predict(d["x"][idx])
            q_side = np.where(d["side"][idx] > 0, r_side[1], r_side[-1])
            q_cell = r_cell[group[idx]]
            row |= scores(y[idx], p, d["side"][idx], q_side, q_cell, tag)
            if tag == "oos":
                pooled["p"][idx], pooled["q_side"][idx], pooled["q_cell"][idx] = (
                    p,
                    q_side,
                    q_cell,
                )
        rows.append(row)
    m = np.isfinite(pooled["p"])
    pool = scores(
        y[m],
        pooled["p"][m],
        d["side"][m],
        pooled["q_side"][m],
        pooled["q_cell"][m],
        "oos",
    )
    p_oos = pooled["p"] if scheme == "real" else None
    return {"spec": spec, "rows": rows, "pooled": pool, "p_oos": p_oos}


def g46_reference() -> dict:
    """G46's strength-0 worlds, window to 2021-12-31: the model's out-of-sample AUC on random prices (synthetic)."""
    w = pd.read_csv(G46_WORLDS)
    w = w[(w["part"] == "b_to2021") & (w["k"] == 0) & (w["scope"] == "pooled")]
    out = {}
    for (p, m), g in w.groupby(["primary", "model"]):
        ws = (g["auc_L"] + g["auc_S"]) / 2
        out[f"{p}/{m}"] = {
            "worlds": int(len(g)),
            "within_auc_mean": float(ws.mean()),
            "within_auc_sd": float(ws.std(ddof=1)),
            "within_auc_q05": float(ws.quantile(0.05)),
            "within_auc_q95": float(ws.quantile(0.95)),
            "auc_L_mean": float(g["auc_L"].mean()),
            "auc_S_mean": float(g["auc_S"].mean()),
        }
    return out


def summarise(rows: pd.DataFrame, pooled: pd.DataFrame) -> dict:
    keys = [c for c in rows.columns if c.startswith(("is_", "oos_"))]
    by_task = rows.groupby(["primary", "model", "scheme", "draw"])[keys].mean()
    out = {}
    for (p, kind), g in by_task.groupby(level=["primary", "model"]):
        real = g.xs("real", level="scheme").iloc[0]
        rot = g.xs("rotation", level="scheme")
        pr = pooled[(pooled.primary == p) & (pooled.model == kind)]
        out[f"{p}/{kind}"] = {
            "real_mean_over_fits": {k: float(v) for k, v in real.items()},
            "rotation_mean": {k: float(v) for k, v in rot.mean().items()},
            "rotation_min": {k: float(v) for k, v in rot.min().items()},
            "rotation_max": {k: float(v) for k, v in rot.max().items()},
            "real_pooled_oos": {
                k: v
                for k, v in pr[pr.scheme == "real"].iloc[0].items()
                if k.startswith("oos_")
            },
            "rotation_pooled_oos_mean": {
                k: float(v)
                for k, v in pr[pr.scheme == "rotation"]
                .filter(like="oos_")
                .mean()
                .items()
            },
        }
    return out


def run() -> None:
    if OUT_JSON.exists():
        raise SystemExit(f"refused: {OUT_JSON.name} exists (one run)")
    t0 = time.time()
    paths = {p: str(G.OUT / f"events_{p}.parquet") for p in G.PRIMARIES}
    cal_path = G.OUT / "calendar.parquet"
    y0 = json.loads(G.SUMMARY.read_text())["counts"]["first_oos_year"]
    specs = []
    for p in G.PRIMARIES:
        for kind in ("hgb", "logistic"):
            point = G.G49_POINT[kind]
            specs.append((p, kind, point, "real", 0))
            specs += [(p, kind, point, "rotation", k) for k in range(N_DRAWS)]
    res = []
    with ProcessPoolExecutor(
        G.WORKERS, initializer=G._init, initargs=(paths, str(cal_path), y0)
    ) as ex:
        futures = [
            ex.submit(task, s) for s in sorted(specs, key=lambda s: s[1] != "hgb")
        ]
        for k, f in enumerate(as_completed(futures), 1):
            res.append(f.result())
            if k % 20 == 0 or k == len(specs):
                print(
                    f"  tasks {k}/{len(specs)} done, {time.time() - t0:.0f} s",
                    flush=True,
                )
    recs, pools = [], []
    for r in res:
        key = dict(zip(("primary", "model", "point", "scheme", "draw"), r["spec"]))
        recs += [{**key, **row} for row in r["rows"]]
        pools.append({**key, **r["pooled"]})
    rows, pooled = pd.DataFrame(recs), pd.DataFrame(pools)
    # check 1, exact: the real-label out-of-sample predictions equal the main run's saved, unrounded ones
    exact = {}
    for r in res:
        if r["p_oos"] is None:
            continue
        p, kind, point = r["spec"][:3]
        saved = np.load(G.OUT / f"oos_{p}_{kind}_{point}.npy")
        same_nan = bool(np.array_equal(np.isnan(saved), np.isnan(r["p_oos"])))
        gap = float(np.nanmax(np.abs(saved - r["p_oos"])))
        exact[f"{p}/{kind}/{point}"] = gap
        assert (
            same_nan and gap <= EXACT
        ), f"{p}/{kind}: predictions differ from the main run ({gap})"
    # check 2: per-side AUCs, every year, real labels and every rotation draw, against the main run's rows file,
    # which keeps 10 significant digits (an AUC in [0.1, 1) is stored to +-5e-11)
    main = pd.read_csv(G.ROWS)
    main = main[
        (main["year"] != "pooled") & main["scheme"].isin(["real", "rotation"])
    ].copy()
    main["year"] = main["year"].astype(int)
    keys = ["primary", "model", "point", "scheme", "draw", "year"]
    both = rows.merge(main, on=keys, how="inner")
    gaps = [
        float(np.nanmax(np.abs(both[f"{t}_{s}_auc"] - both[f"{t}_auc_{s}"])))
        for t in ("is", "oos")
        for s in ("L", "S")
    ]
    assert (
        len(both) == len(rows) and max(gaps) <= ROWS_PRECISION
    ), f"label pass differs from the main run: {gaps}"
    with open(OUT_ROWS, "wb") as raw, gzip.GzipFile(
        fileobj=raw, mode="wb", mtime=0, filename=""
    ) as gz:
        gz.write(
            pd.concat([rows, pooled.assign(year="pooled")])
            .to_csv(index=False, float_format="%.10g")
            .encode()
        )
    out = {
        "goal": "G59 addendum",
        "nature": "diagnostic on the model's own label (meta-label); training data to 2021-12-31 only",
        "shrink_pseudo_labels": SHRINK,
        "check_same_fits_as_main_run": {
            "exact_oos_prediction_gap": exact,
            "rows": int(len(both)),
            "max_auc_gap": max(gaps),
            "rows_file_precision": ROWS_PRECISION,
            "first_attempt": "stopped at this check with gaps up to 4.9998e-11 under a 1e-12 tolerance that "
            "ignored the rows file's 10-digit rounding; check 1 added, check 2 set to the file's precision",
        },
        "summary": summarise(rows, pooled),
        "random_price_reference_g46": g46_reference(),
        "seconds": round(time.time() - t0, 1),
    }
    OUT_JSON.write_text(json.dumps(out, indent=1, default=float) + "\n")
    print(OUT_JSON)
    print(OUT_ROWS)


if __name__ == "__main__":
    if sys.argv[1:] != ["run"]:
        raise SystemExit(__doc__)
    run()
