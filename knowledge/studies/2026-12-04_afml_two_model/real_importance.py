# 2026-12-06: created by researcher afml-etf-meta, assignment G55 (plan s.12 BE item 1; algorithm of s.12 AI).
"""Importance and the drop-a-family ablation on the real labels (plan s.9 item 2, s.12 AI, AJ item 3, BE).

The real read uses B5's algorithm (``model.importance``): all training events to 2021-12-31, five purged folds,
each group of columns permuted together five times on the fold's test rows (or the model refitted without it),
the rise in out-of-fold log loss with its 95% interval from whole months resampled 1,000 times (G52
``reads.Months``). Groups: every family and every feature (``negative_dx82.groups``, the 62 groups of B5); the
ablation drops families A to E, (I), S1 (family J) and the ``etf_effect`` column, each refitted without them.

The only change from ``model.importance`` is the work split: one task per (model, fold) in worker processes, each
fold's permutations from its own seed [SEED, label, 88, model, fold] instead of one stream per model
(``selftest``: with one stream the split gives ``model.importance``'s numbers to the last bit). Each task's
per-event losses are saved outside git as it finishes (PP-124); the 1,000 month draws behind every interval are
saved with the rows (AJ item 3). Nothing is printed but counts and timings: the one real read is stage C.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/real_importance.py selftest
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/real_importance.py run <label> [workers]
"""

from __future__ import annotations

import json
import pickle
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import base  # first: it puts the G49 and G52 study folders on the path
import controls_items as items
import model
import negative_dx82
import null_worlds
import numpy as np
import pandas as pd
import panel
import reads
import real
import walk

TAG = 88  # seed tag of the real read's permutations
DROPS = {  # plan s.9 item 2: the ablation, each refitted without the group
    "drop:A": "family:A",
    "drop:B": "family:B",
    "drop:C": "family:C",
    "drop:D": "family:D",
    "drop:E": "family:E",
    "drop:I": "family:I",
    "drop:S1": "family:J",  # family J is S1 alone
    "drop:etf_effect": f"feature:{panel.EFFECT}",
}
_S = {}


def fold_losses(x, cols, y, w, i, j, kind, permute: dict, drop: dict, rng) -> dict:
    """``model.importance``'s loop body for one fold: group -> the rise in log loss on the fold's test rows."""
    full = model.Model3(kind).fit(x[i], y[i], w[i])
    ref = full.loss(x[j], y[j])
    out = {}
    for name, by_model in permute.items():
        idx = [cols.index(c) for c in by_model[kind]]
        z = x[j].copy()
        total = np.zeros(len(j))
        for _ in range(reads.N_PERM):
            z[:, idx] = x[j][np.ix_(rng.permutation(len(j)), idx)]
            total += full.loss(z, y[j])
        out[name] = total / reads.N_PERM - ref
    for name, by_model in drop.items():
        keep = [k for k, c in enumerate(cols) if c not in by_model[kind]]
        less = model.Model3(kind).fit(x[np.ix_(i, keep)], y[i], w[i])
        out[name] = less.loss(x[np.ix_(j, keep)], y[j]) - ref
    return out


def month_draws(months, num: np.ndarray, den: np.ndarray) -> np.ndarray:
    """The 1,000 resampled values behind ``reads.Months.ratio``'s interval."""
    n = np.bincount(months.ids, num, months.m)
    d = np.bincount(months.ids, den, months.m)
    return (months.draws @ n) / (months.draws @ d)


def combine(
    ev: pd.DataFrame, splits: list, per_fold: dict, names: list, kinds
) -> tuple:
    """Rows (model, group, value, lo, hi) and the draws behind them, from each fold's losses: the steps after the
    fold loop in ``model.importance``."""
    w = model.weights(ev)
    months = reads.Months(ev["t0"])
    rows, draws = [], {}
    for kind in kinds:
        delta = {n: np.zeros(len(ev)) for n in names}
        tested = np.zeros(len(ev), bool)
        for f, (_, j) in enumerate(splits):
            tested[j] = True
            for n in names:
                delta[n][j] = per_fold[kind, f][n]
        used = np.where(tested, w, 0.0)
        for n in names:
            value, lo, hi = months.ratio(used * delta[n], used)
            d = month_draws(months, used * delta[n], used)
            assert np.allclose(
                np.quantile(d, [0.025, 0.975]), [lo, hi], rtol=0, atol=1e-15
            )
            rows.append({"model": kind, "group": n, "value": value, "lo": lo, "hi": hi})
            draws[kind, n] = d
    return pd.DataFrame(rows), draws


def _init(path: str) -> None:
    with open(path, "rb") as f:
        _S.update(pickle.load(f))


def _task(task: tuple) -> tuple:
    kind, f = task
    i, j = _S["splits"][f]
    seed = [walk.SEED, base.LABELS.index(_S["label"]), TAG, real.KINDS.index(kind), f]
    clock = time.process_time()
    out = fold_losses(
        _S["x"][kind],
        _S["cols"][kind],
        _S["y"],
        _S["w"],
        i,
        j,
        kind,
        _S["permute"],
        _S["drop"],
        np.random.default_rng(seed),
    )
    return kind, f, out, time.process_time() - clock


def run_folds(state: dict, folder: Path, workers: int, log=print) -> dict:
    """Every (model, fold) in worker processes, HGB first; each fold's losses saved under ``folder`` as it finishes
    and loaded, not recomputed, on a rerun."""
    folder.mkdir(parents=True, exist_ok=True)
    per_fold, todo = {}, []
    for kind in ("hgb", "logistic"):
        for f in range(len(state["splits"])):
            p = folder / f"{kind}_{f}.pkl"
            if p.exists():
                with open(p, "rb") as fh:
                    per_fold[kind, f] = pickle.load(fh)
            else:
                todo.append((kind, f))
    if todo:
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            sp = Path(tmp) / "state.pkl"
            with open(sp, "wb") as fh:
                pickle.dump(state, fh, protocol=pickle.HIGHEST_PROTOCOL)
            start = time.time()
            with ProcessPoolExecutor(
                workers, initializer=_init, initargs=(str(sp),)
            ) as pool:
                futures = [pool.submit(_task, t) for t in todo]
                for n, future in enumerate(as_completed(futures), 1):
                    kind, f, out, cpu = future.result()
                    with open(folder / f"{kind}_{f}.pkl", "wb") as fh:
                        pickle.dump(out, fh, protocol=pickle.HIGHEST_PROTOCOL)
                    per_fold[kind, f] = out
                    log(
                        f"{state['label']} {kind} fold {f}: {cpu:.0f} s CPU; {n}/{len(todo)}, "
                        f"{time.time() - start:.0f} s since start"
                    )
    return per_fold


def state_of(
    label: str, frames: dict, ev: pd.DataFrame, splits: list, permute: dict, drop: dict
) -> dict:
    return {
        "label": label,
        "x": {
            k: f.to_numpy(np.float64 if k == "logistic" else np.float32)
            for k, f in frames.items()
        },
        "cols": {k: list(f) for k, f in frames.items()},
        "y": ev["y"].to_numpy(int),
        "w": model.weights(ev),
        "splits": splits,
        "permute": permute,
        "drop": drop,
    }


def run(label: str, workers: str = "6") -> None:
    assert label in base.LABELS
    rows_file = real.OUT / f"importance_{label}.parquet"
    draws_file = real.OUT / f"importance_draws_{label}.parquet"
    if rows_file.exists() or draws_file.exists():
        sys.exit(f"refused: the {label} importance has been run (plan s.14: one run)")
    head, dirty = real.commit()
    if dirty:
        sys.exit(
            "refused: the study folder has uncommitted changes; the run uses committed code only"
        )
    step = f"real_importance.py run {label}"
    looks = json.loads(real.LOOKS.read_text()) if real.LOOKS.exists() else []
    if not any(r["step"] == step for r in looks):
        real.log_look(
            step,
            "重要性（62 组排列）与去一族消融（8 组）在真实标签上，训练段全部事件，5 折清洗交叉验证；只存不打印",
            base.CLOCK_TRAIN,
        )
    built = panel.build()
    cal = built["data"]["tr"].index
    ev = base.events(built["data"], label, built["classes"])
    trees, linear = panel.matrices(built, ev)
    frames = {"logistic": linear, "hgb": trees}
    permute = negative_dx82.groups(frames)
    drop = {name: permute[g] for name, g in DROPS.items()}
    splits = reads.folds(ev, cal)
    print(
        f"{label}: {len(ev):,} events, {len(permute)} groups, {len(drop)} drops, {len(splits)} folds",
        flush=True,
    )
    per_fold = run_folds(
        state_of(label, frames, ev, splits, permute, drop),
        real.OUT / f"importance_{label}",
        int(workers),
    )
    rows, draws = combine(ev, splits, per_fold, [*permute, *drop], real.KINDS)
    rows.insert(0, "label", label)
    rows.to_parquet(rows_file)
    long = pd.DataFrame(
        [
            {"model": k, "group": n, "draw": b, "value": v}
            for (k, n), d in draws.items()
            for b, v in enumerate(d)
        ]
    )
    long.insert(0, "label", label)
    long.to_parquet(draws_file)
    meta = {
        "label": label,
        "commit": head,
        "seed": [walk.SEED, base.LABELS.index(label), TAG, "model", "fold"],
        "groups": len(permute),
        "drops": list(DROPS),
        "folds": len(splits),
        "events": len(ev),
        "ended": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    (real.OUT / f"importance_meta_{label}.json").write_text(
        json.dumps(meta, indent=1) + "\n"
    )
    print(
        f"{label}: importance done; {len(rows)} rows, {len(long):,} draws", flush=True
    )


def selftest() -> None:
    """On made-up data: the fold split with one stream per model gives ``model.importance``'s rows to the last bit
    (permuted groups and dropped groups); the worker path runs end to end with the fold seeds.
    """
    built = items.made_up_built(n=1200, k=10)
    data, classes = built["data"], built["classes"]
    cal = data["tr"].index
    rf = pd.Series(0.00008, index=cal)
    built = null_worlds.built_from(data["tr"], classes, built["market"], rf, "E00")
    ev = base.events(built["data"], "cash", classes)
    trees, linear = panel.matrices(built, ev)
    frames = {"logistic": linear, "hgb": trees}
    names = ["mom21", "mom63", "rank21"]
    permute = {
        f"feature:{n}": {"logistic": panel.related(list(linear), [n]), "hgb": [n]}
        for n in names
    }
    drop = {
        "drop:mom": {
            "logistic": panel.related(list(linear), names[:2]),
            "hgb": names[:2],
        }
    }
    splits = reads.folds(ev, cal)
    seed = [walk.SEED, 0, TAG]
    want = pd.DataFrame(model.importance(frames, ev, splits, permute, drop, seed))
    st = state_of("cash", frames, ev, splits, permute, drop)
    per_fold = {}
    for kind in frames:
        rng = np.random.default_rng(
            seed
        )  # one stream per model, as model.importance draws it
        for f, (i, j) in enumerate(splits):
            per_fold[kind, f] = fold_losses(
                st["x"][kind],
                st["cols"][kind],
                st["y"],
                st["w"],
                i,
                j,
                kind,
                permute,
                drop,
                rng,
            )
    got, draws = combine(ev, splits, per_fold, [*permute, *drop], list(frames))
    merged = want.merge(
        got, on=["model", "group"], suffixes=("_w", "_g"), validate="one_to_one"
    )
    assert len(merged) == len(want) == len(got)
    for c in ("value", "lo", "hi"):
        assert np.array_equal(
            merged[f"{c}_w"].to_numpy(), merged[f"{c}_g"].to_numpy()
        ), c
    assert all(len(d) == reads.N_BOOT for d in draws.values())
    with tempfile.TemporaryDirectory() as tmp:
        pf = run_folds(st, Path(tmp), 2, log=lambda *_: None)
        rows, _ = combine(ev, splits, pf, [*permute, *drop], list(frames))
        assert len(rows) == len(got) and rows[["value", "lo", "hi"]].notna().all().all()
        again = run_folds(
            st, Path(tmp), 2, log=lambda *_: None
        )  # loads the saved folds
        assert all(
            again[k] is not pf[k]
            and all(np.array_equal(again[k][n], pf[k][n]) for n in pf[k])
            for k in pf
        )
    print("real_importance selftest ok")


if __name__ == "__main__":
    {"selftest": selftest, "run": run}[sys.argv[1]](*sys.argv[2:])
