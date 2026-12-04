# 2026-12-04: created by researcher afml-etf-meta, assignment G55 (owner decisions DX72-DX74).
"""Step 8 controls of model one: a synthetic column of known IC with the real labels.

plan.md s.8: per-ETF feature (IC 0 and 0.05) and date-level feature (IC 0 and 0.10), 20 draws each,
G52's synthetic shapes. Only the synthetic column's importance is written; nothing about a real column.
Rows are appended as draws finish, and a rerun skips what is on disk.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/controls.py planted <cache.pkl> <label> [workers]
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/controls.py summary
"""

from __future__ import annotations

import pickle
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed

import base  # first: it puts the G49 and G52 study folders on the path
import control
import loader
import model
import numpy as np
import pandas as pd
import panel
import reads
import walk

PLANTED = (("etf", 0.0), ("etf", 0.05), ("date", 0.0), ("date", 0.10))
DRAWS = 20
PASS_HITS, MAX_FALSE = 16, 2
OUT = base.HERE / "data" / "controls_planted.csv"
_STATE = {}


def _init(path: str, label: str) -> None:
    with open(path, "rb") as f:
        built = pickle.load(f)
    data = built["data"]
    ev = base.events(data, label, built["classes"])
    trees, linear = panel.matrices(built, ev)
    _STATE.update(
        label=label,
        ev=ev,
        frames={"logistic": linear, "hgb": trees},
        splits=reads.folds(ev, data["tr"].index),
        shape=data["tr"].shape,
    )


def one(task: tuple) -> list:
    kind, ic, draw = task
    ev = _STATE["ev"]
    seed = [
        walk.SEED,
        base.LABELS.index(_STATE["label"]),
        list(control.KINDS).index(kind),
        int(ic * 1000),
        draw,
    ]
    rng = np.random.default_rng(seed)
    syn = control.synthetic(ev.assign(meta=ev["y"]), *_STATE["shape"], kind, ic, rng)
    frames = {
        m: f.assign(syn=syn.astype(np.float32)) for m, f in _STATE["frames"].items()
    }
    group = {"syn": {m: ["syn"] for m in walk.MODELS}}
    rows = model.importance(frames, ev, _STATE["splits"], group, {}, seed)
    corr = float(np.corrcoef(syn, ev["y"])[0, 1])
    return [
        {
            "label": _STATE["label"],
            "kind": kind,
            "ic": ic,
            "draw": draw,
            "realized_corr": corr,
            **r,
        }
        for r in rows
    ]


def planted(path: str, label: str, workers: str = "5") -> None:
    done = set()
    if OUT.exists():
        old = loader.results(OUT.name)
        done = {
            tuple(r) for r in old[["label", "kind", "ic", "draw"]].to_numpy().tolist()
        }
    tasks = [
        (k, ic, d)
        for k, ic in PLANTED
        for d in range(DRAWS)
        if (label, k, ic, d) not in done
    ]
    with ProcessPoolExecutor(
        int(workers), initializer=_init, initargs=(path, label)
    ) as pool:
        futures = [pool.submit(one, t) for t in tasks]
        for n, future in enumerate(as_completed(futures), 1):
            pd.DataFrame(future.result()).to_csv(
                OUT, mode="a", header=not OUT.exists(), index=False, float_format="%.8g"
            )
            print(label, f"{n}/{len(tasks)}", flush=True)


def summary(
    name: str = OUT.name, to: str = "controls_planted_summary.csv"
) -> pd.DataFrame:
    """Per label, shape and IC: draws in which both models' 95% lower bound is above 0."""
    r = loader.results(name)
    hit = (
        r.assign(pos=r["lo"] > 0)
        .groupby(["label", "kind", "ic", "draw"])
        .agg(both=("pos", "all"), n=("pos", "size"), corr=("realized_corr", "first"))
    )
    assert (hit["n"] == 2).all()
    out = (
        hit.groupby(["label", "kind", "ic"])
        .agg(detected=("both", "sum"), draws=("both", "size"), corr=("corr", "mean"))
        .reset_index()
    )
    out["pass"] = np.where(
        out["ic"] > 0, out["detected"] >= PASS_HITS, out["detected"] <= MAX_FALSE
    )
    out.loc[out["draws"] < DRAWS, "pass"] = False
    out.to_csv(
        base.HERE / "data" / to,
        index=False,
        float_format="%.4g",
    )
    print(out.to_string(index=False))
    return out


if __name__ == "__main__":
    {"planted": planted, "summary": summary}[sys.argv[1]](*sys.argv[2:])
