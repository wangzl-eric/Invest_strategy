# 2026-12-07: created by researcher afml-etf-meta, goal G48 (RF-TEAM build, non-trial; DX67). Plan: build_g48.md.
"""G48: G46's seeded synthetic worlds re-run on the shared package ``alpha_research.backtests.afml``.

The package's functions are bound in place of G49's ``walk.*`` functions and the triage's own copies, inside every
worker process; G46's task code (``triage_g46.run_task``) and reads (``triage_g46.cmd_reads``) then run unchanged.
Synthetic worlds only: no real forward return is paired with a score, so nothing here is a look, a screen or a
trial. Run from the repo root with PYTHONPATH=. and threads 1:

    python alpha_research/research/themes/afml-etf-meta/rerun_g48.py equivalence   # pieces the six tasks do not reach
    python alpha_research/research/themes/afml-etf-meta/rerun_g48.py subset -w 3   # six seeded tasks, row for row
    python alpha_research/research/themes/afml-etf-meta/rerun_g48.py reads         # reads rebuilt, JSON and CSV

Outputs go to the git-ignored ``data/planted_runs/g48_rerun/``; G46's stored files are only read. No ETF name is
written: the DX38 hold enters as a count only.
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse  # noqa: E402
import gzip  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from collections import Counter  # noqa: E402
from concurrent.futures import ProcessPoolExecutor  # noqa: E402
from functools import partial  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import triage_g46 as T  # noqa: E402  (G46, unchanged; imports G49's walk.py unchanged)

from alpha_research.backtests import afml  # noqa: E402
from alpha_research.backtests.afml import (  # noqa: E402
    bars,
    cv,
    fracdiff,
    labels,
    model,
    sizing,
)

walk = T.walk
G46 = T.OUT  # data/planted_runs/g46 (read only)
OUT = T.ROOT / "data" / "planted_runs" / "g48_rerun"
SUBSET = [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (59, 0)]
CALLS: Counter = Counter()
ORIGINAL: dict = {}


def counted(name: str, fn):
    def call(*a, **k):
        CALLS[name] += 1
        return fn(*a, **k)

    return call


def bind() -> None:
    """Route G46's code through the package (plan s.2). The package's defaults must equal G49's and G46's settings."""
    if ORIGINAL:
        return
    assert (bars.VOL_SPAN, bars.VOL_MIN, bars.CUSUM_MULT) == (
        walk.VOL_SPAN,
        walk.VOL_MIN,
        walk.CUSUM_MULT,
    )
    assert (
        fracdiff.FFD_THRES == walk.FFD_THRES
        and labels.BARRIER_MULT == walk.BARRIER_MULT
    )
    assert model.HGB_PARAMS == walk.HGB_PARAMS and model.MODELS == walk.MODELS
    assert (cv.EMBARGO, cv.N_FOLDS, cv.MIN_TRAIN) == (
        walk.EMBARGO,
        walk.N_FOLDS,
        walk.MIN_TRAIN,
    )
    assert (sizing.Q_KEEP, sizing.WARM) == (T.Q_KEEP, T.WARM)
    on_walk = {
        "daily_vol": afml.ewma_vol,
        "cusum_events": afml.cusum_events,
        "ffd_weights": afml.ffd_weights,
        "ffd": afml.ffd,
        "side_labels": partial(
            afml.side_labels,
            pt_mult=walk.BARRIER_MULT,
            sl_mult=walk.BARRIER_MULT,
            unit="horizon",
        ),
        "uniqueness": afml.average_uniqueness,
        "year_start": afml.year_start,
        "first_oos_year": partial(
            afml.first_oos_year, horizon=walk.HORIZON, embargo=walk.EMBARGO
        ),
        "MetaModel": afml.MetaModel,
        "purged_folds": partial(
            afml.purged_date_folds, n_folds=walk.N_FOLDS, embargo=walk.EMBARGO
        ),
        "bet_size": afml.bet_size,
        "shuffle_within": afml.shuffle_within,
    }
    on_triage = {
        "uniqueness_fast": afml.average_uniqueness,
        "Rotation": afml.SideRotation,
        "quantile_keep": partial(afml.quantile_keep, q=T.Q_KEEP),
        "past_keep": partial(afml.past_quantile_keep, q=T.Q_KEEP, warm=T.WARM),
        "walk_forward": partial(
            afml.yearly_walk_forward, models=walk.MODELS, embargo=walk.EMBARGO
        ),
        "dollar_bar_closes": partial(afml.dollar_bars, mult=10.0, window=252),
        "wilson": afml.wilson,
        "above_nominal": afml.above_nominal,
        "centred": afml.centred_power,
        "probit_min_effect": afml.probit_min_effect,
    }
    for mod, table, tag in ((walk, on_walk, "walk"), (T, on_triage, "triage")):
        for name, fn in table.items():
            ORIGINAL[f"{tag}.{name}"] = getattr(mod, name)
            setattr(mod, name, counted(f"{tag}.{name}", fn))


def run_bound(task: dict) -> dict:
    bind()
    CALLS.clear()
    out = T.run_task(task)
    return {
        "w": task["w"],
        "k": task["k"],
        "rows": len(out["rows"]),
        "timer": out["timer"],
        "calls": dict(CALLS),
    }


# ----------------------------------------------------------------------------- comparison helpers
def diffs(a, b, path: str = "") -> list:
    """Paths where two JSON values differ. Floats must match bit for bit (repr), NaN only NaN; types must match."""
    if isinstance(a, float) and isinstance(b, float):
        same = (math.isnan(a) and math.isnan(b)) or repr(a) == repr(b)
        return [] if same else [path]
    if type(a) is not type(b):
        return [path]
    if isinstance(a, dict):
        if set(a) != set(b):
            return [f"{path}{{keys}}"]
        return [d for k in a for d in diffs(a[k], b[k], f"{path}.{k}")]
    if isinstance(a, list):
        if len(a) != len(b):
            return [f"{path}[len]"]
        return [
            d for i, (x, y) in enumerate(zip(a, b)) for d in diffs(x, y, f"{path}[{i}]")
        ]
    return [] if a == b else [path]


def float_gaps(a, b, path: str = "", out: list | None = None) -> list:
    """For read 2: every float leaf (path, stored, rebuilt); non-float leaves must be equal (listed as gaps)."""
    out = [] if out is None else out
    if (
        isinstance(a, (int, float))
        and isinstance(b, (int, float))
        and not isinstance(a, bool)
    ):
        if isinstance(a, float) or isinstance(b, float):
            out.append((path, float(a), float(b)))
        elif a != b:
            out.append((path, a, b, "count"))
    elif isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            out.append((path, "keys", "keys", "keys"))
        for k in set(a) & set(b):
            float_gaps(a[k], b[k], f"{path}.{k}", out)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            float_gaps(x, y, f"{path}[{i}]", out)
    elif a != b and not (a is None and b is None):
        out.append((path, a, b, "value"))
    return out


def gz_text(path: Path) -> str:
    with gzip.open(path, "rt") as fh:
        return fh.read()


def task_path(root: Path, w: int, k: int) -> Path:
    return root / "tasks" / f"w{w:03d}_k{k}.json"


# ----------------------------------------------------------------------------- commands
def make_tasks() -> list:
    """The six tasks exactly as G46's ``cmd_power`` built them (kappa from pilot.json, the same flags)."""
    from core.universe import TradableRegistry

    settings = json.loads(T.JSON_OUT.read_text())["settings"]
    logged = [
        r for r in json.loads(T.JSON_OUT.read_text())["run_log"] if r["cmd"] == "power"
    ][-1]
    fpath = str(G46 / "facts.npz")
    facts = T.read_facts(Path(fpath))
    reg = TradableRegistry.load()
    if not reg.available:
        raise SystemExit("the local tradable list is unavailable; stopping")
    held = reg.hold_map(list(facts["tickers"]))
    hold_free = [
        t not in held for t in facts["tickers"]
    ]  # in memory only; never written per name
    assert (
        sum(hold_free) == logged["hold_free_names"]
    ), "the hold-free count moved since G46: stop (counts only)"
    pilot = json.loads((G46 / "pilot.json").read_text())
    tasks = []
    for w, k in SUBSET:
        kap = {p: pilot[p]["kappa"][str(k)] for p in walk.PRIMARIES}
        kap = {p: (v if v is not None else T.KAPPA_MAX) for p, v in kap.items()}
        tasks.append(
            {
                "facts": fpath,
                "w": w,
                "k": k,
                "kappa": kap,
                "checks": k == 0,
                "with_c": k in T.C_STEPS and w < settings["n_c"],
                "window": True,
                "side": settings["side_reads"],
                "hold_free": hold_free,
                "out": str(task_path(OUT, w, k)),
            }
        )
    return tasks


def cmd_subset(workers: int) -> None:
    tasks = make_tasks()
    todo = [t for t in tasks if not Path(t["out"]).exists()]
    print(f"{len(tasks)} tasks, {len(todo)} to run, {workers} workers", flush=True)
    t0 = time.perf_counter()
    runs = []
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for o in ex.map(run_bound, todo):
            runs.append(o)
            print(
                f"[{time.perf_counter() - t0:6.0f}s] w={o['w']} k={o['k']} {o['timer']['total']:.0f}s",
                flush=True,
            )
    OUT.mkdir(parents=True, exist_ok=True)
    if runs:
        (OUT / "calls.json").write_text(
            json.dumps(runs, indent=1, default=float) + "\n"
        )
    compare(time.perf_counter() - t0)


def compare(wall: float | None = None) -> dict:
    """Checks 1-3 of plan s.2, plus the null draws (npz) and the task settings."""
    res: dict = {"tasks": {}, "env": T.env(), "wall_s": wall}
    for w, k in SUBSET:
        old = json.loads(task_path(G46, w, k).read_text())
        new = json.loads(task_path(OUT, w, k).read_text())
        same_task = {a: b for a, b in old["task"].items() if a not in ("out", "facts")}
        new_task = {a: b for a, b in new["task"].items() if a not in ("out", "facts")}
        d = diffs(old["rows"], new["rows"])
        za = np.load(task_path(G46, w, k).with_suffix(".npz"))
        zb = np.load(task_path(OUT, w, k).with_suffix(".npz"))
        npz_same = sorted(za.files) == sorted(zb.files) and all(
            np.array_equal(za[f], zb[f], equal_nan=True) for f in za.files
        )
        res["tasks"][f"w{w}_k{k}"] = {
            "rows_stored": len(old["rows"]),
            "rows_rerun": len(new["rows"]),
            "parts": dict(Counter(r["part"] for r in new["rows"])),
            "fields_compared": sum(len(r) for r in new["rows"]),
            "fields_differing": len(d),
            "first_differences": d[:10],
            "null_arrays": len(za.files),
            "null_arrays_equal": bool(npz_same),
            "task_settings_equal": same_task == new_task,
        }
    rows = []
    subset = {(w, k) for w, k in SUBSET}
    for fp in sorted((G46 / "tasks").glob("w*_k*.json")):
        w, k = int(fp.stem[1:4]), int(fp.stem.split("_k")[1])
        src = task_path(OUT, w, k) if (w, k) in subset else fp
        rows += json.loads(src.read_text())["rows"]
    committed = gz_text(T.CSV_OUT)
    stored_rows = []
    for fp in sorted((G46 / "tasks").glob("w*_k*.json")):
        stored_rows += json.loads(fp.read_text())["rows"]
    T.write_worlds_csv(pd.DataFrame(stored_rows), OUT / "worlds_from_stored.csv.gz")
    T.write_worlds_csv(pd.DataFrame(rows), OUT / "worlds_with_rerun.csv.gz")
    mine = gz_text(OUT / "worlds_with_rerun.csv.gz").splitlines()
    theirs = committed.splitlines()
    key = slice(0, None)
    res["csv"] = {
        "committed_lines": len(theirs),
        "writer_reproduces_committed_from_stored_rows": gz_text(
            OUT / "worlds_from_stored.csv.gz"
        )
        == committed,
        "rerun_substituted_equals_committed": mine == theirs,
        "lines_differing": int(
            sum(a != b for a, b in zip(mine[key], theirs[key]))
            + abs(len(mine) - len(theirs))
        ),
        "rerun_rows_in_csv": int(sum(1 for r in rows if (r["w"], r["k"]) in subset)),
    }
    calls = OUT / "calls.json"
    if calls.exists():
        total: Counter = Counter()
        for r in json.loads(calls.read_text()):
            total.update(r["calls"])
        res["package_calls"] = dict(sorted(total.items()))
    ok = (
        all(
            t["fields_differing"] == 0
            and t["rows_stored"] == t["rows_rerun"]
            and t["null_arrays_equal"]
            and t["task_settings_equal"]
            for t in res["tasks"].values()
        )
        and res["csv"]["rerun_substituted_equals_committed"]
    )
    res["verdict"] = "identical" if ok else "DIFFERS: stop and report to the lead"
    (OUT / "compare.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    print(json.dumps(res, indent=1, default=float))
    return res


def cmd_reads() -> None:
    """Read 1: G46's ``cmd_reads`` on the stored rows of all 220 tasks, package bound, written to G48's folder.
    Read 2: G46's ``reads`` on the committed CSV alone."""
    bind()
    stored = json.loads(T.JSON_OUT.read_text())
    s = stored["settings"]
    extra = {p: T.HALVED[p] for p in s["extra_worlds"]}
    committed_csv = T.CSV_OUT
    T.JSON_OUT = OUT / "triage_g46_rebuilt.json"
    T.CSV_OUT = OUT / "triage_g46_worlds_rebuilt.csv.gz"
    CALLS.clear()
    T.cmd_reads(s["n0"], s["n"], s["n_c"], extra, s["side_reads"], s["lead_call"])
    rebuilt = json.loads(T.JSON_OUT.read_text())
    drop = ("env", "run_log")
    d1 = diffs(
        {a: b for a, b in stored.items() if a not in drop},
        {a: b for a, b in rebuilt.items() if a not in drop},
    )
    read1 = {
        "blocks": sorted(a for a in stored if a not in drop),
        "differences": len(d1),
        "first_differences": d1[:10],
        "env_stored": stored["env"],
        "env_now": rebuilt["env"],
        "csv_rebuilt_equals_committed": gz_text(T.CSV_OUT) == gz_text(committed_csv),
        "package_calls": dict(sorted(CALLS.items())),
    }
    # read 2: the committed CSV is all a reader outside this machine has; hold_free_names (a count) from the JSON
    df = pd.read_csv(committed_csv)
    n_hold = [r for r in stored["run_log"] if r["cmd"] == "power"][-1][
        "hold_free_names"
    ]
    df["hold_free_names"] = np.where(df["scope"] == "hold_free", n_hold, np.nan)
    real = json.loads((G46 / "real.json").read_text())
    pilot = json.loads((G46 / "pilot.json").read_text())
    r2 = T.reads(df, real["a"], pilot, s["n0"], s["n"], s["n_c"], extra)
    r2 = json.loads(json.dumps(r2, default=float))
    gaps = float_gaps({a: stored[a] for a in r2}, r2)
    floats = [g for g in gaps if len(g) == 3]
    other = [g for g in gaps if len(g) == 4]
    rel = [
        abs(b - a) / max(abs(a), 1e-12)
        for _, a, b in floats
        if np.isfinite(a) and np.isfinite(b)
    ]
    nan_mismatch = [p for p, a, b in floats if np.isnan(a) != np.isnan(b)]
    worst = sorted(
        (
            (abs(b - a) / max(abs(a), 1e-12), p, a, b)
            for p, a, b in floats
            if np.isfinite(a) and np.isfinite(b)
        ),
        reverse=True,
    )[:5]
    read2 = {
        "blocks": sorted(r2),
        "float_leaves": len(floats),
        "floats_equal_bitwise": int(sum(1 for _, a, b in floats if repr(a) == repr(b))),
        "max_relative_gap": max(rel) if rel else 0.0,
        "median_relative_gap": float(np.median(rel)) if rel else 0.0,
        "relative_gap_over_1e-3": int(sum(x > 1e-3 for x in rel)),
        "worst_five": [
            {"path": p, "stored": a, "from_csv": b, "rel": g} for g, p, a, b in worst
        ],
        "nan_mismatch": nan_mismatch[:10],
        "counts_passes_verdicts_differing": other[:20],
        "n_counts_passes_verdicts_differing": len(other),
    }
    res = {
        "read1": read1,
        "read2": read2,
        "verdict_read1": "identical" if not d1 else "DIFFERS: stop and report",
    }
    (OUT / "reads_compare.json").write_text(
        json.dumps(res, indent=1, default=str) + "\n"
    )
    print(json.dumps(res, indent=1, default=str))


def cmd_equivalence() -> None:
    """Pieces the six tasks do not reach, study code against the package on G46's world 0 (synthetic), before
    any binding: purged folds, dollar bars, G49's loop uniqueness, bet size, the within-group shuffle and the
    past-only cutoff against its brute force; plus CUSUM, labels, fracdiff and the first out-of-sample year.
    """
    assert not ORIGINAL, "equivalence runs on the unbound study code"
    facts = T.read_facts(G46 / "facts.npz")
    pilot = json.loads((G46 / "pilot.json").read_text())
    kap = {p: pilot[p]["kappa"]["0"] for p in walk.PRIMARIES}
    world = T.make_world(facts, T.world_noise(facts, 0), kap)
    tr = world["tr"]
    cal = tr.index
    ev = T.build_events(tr, world["planted"], "full")
    res: dict = {}
    y0, table = walk.first_oos_year(ev["events"], cal, walk.MIN_TRAIN)
    y0b, tableb = afml.first_oos_year(
        ev["events"], cal, walk.MIN_TRAIN, horizon=walk.HORIZON
    )
    res["first_oos_year"] = bool(y0 == y0b and table == tableb)
    n_cusum = n_lab = 0
    same_cusum = same_lab = same_ffd = True
    for k, ticker in enumerate(tr.columns[:40]):
        s = tr[ticker].dropna()
        st = walk.series_state(s, T.D)
        r, sig = st["r"].to_numpy(), st["sigma"].to_numpy()
        a, b = walk.cusum_events(r, sig), afml.cusum_events(r, sig)
        same_cusum &= all(np.array_equal(x, y) for x, y in zip(a, b))
        n_cusum += len(a[0])
        same_ffd &= np.array_equal(
            walk.ffd(np.log(s), T.D).to_numpy(),
            afml.ffd(np.log(s), T.D).to_numpy(),
            equal_nan=True,
        )
        side = np.where(np.arange(len(a[0])) % 3 == 0, -1.0, 1.0)
        for h in (5, 21):
            la = walk.side_labels(s, st["sigma"], s.index[a[0]], side, h)
            lb = afml.side_labels(s, st["sigma"], s.index[a[0]], side, h)
            same_lab &= la.equals(lb)
            n_lab += len(la)
    res["cusum_events"] = {"equal": bool(same_cusum), "events": n_cusum, "etfs": 40}
    res["side_labels"] = {"equal": bool(same_lab), "labels": n_lab}
    res["ffd"] = {
        "equal": bool(same_ffd),
        "weights_equal_every_d": all(
            np.array_equal(walk.ffd_weights(d), afml.ffd_weights(d))
            for d in walk.D_GRID
        ),
    }
    lab = ev["events"]["trend"]
    lab = lab[~lab["censored"].astype(bool)].reset_index(drop=True)
    train = lab[
        (lab["p1"] < walk.year_start(cal, y0) - walk.EMBARGO).to_numpy()
    ].reset_index(drop=True)
    fa, fb = list(walk.purged_folds(train, cal)), list(
        afml.purged_date_folds(train, cal)
    )
    res["purged_folds"] = {
        "equal": len(fa) == len(fb)
        and all(
            np.array_equal(x[0], y[0]) and np.array_equal(x[1], y[1])
            for x, y in zip(fa, fb)
        ),
        "folds": len(fa),
        "rows": int(len(train)),
    }
    col, pe, p1 = (lab[c].to_numpy() for c in ("col", "pe", "p1"))
    slow, fast, pkg = (
        walk.uniqueness(col, pe, p1),
        T.uniqueness_fast(col, pe, p1),
        afml.average_uniqueness(col, pe, p1),
    )
    res["uniqueness"] = {
        "package_equals_triage_fast_bitwise": bool(
            np.array_equal(fast, pkg, equal_nan=True)
        ),
        "package_close_to_g49_loop": bool(
            np.allclose(slow, pkg, equal_nan=True, rtol=1e-12, atol=1e-14)
        ),
        "max_abs_gap_to_g49_loop": float(np.nanmax(np.abs(slow - pkg))),
        "labels": int(len(lab)),
    }
    rng = np.random.default_rng([T.SEED, 48])
    vol = np.exp(rng.normal(0, 0.5, tr.shape)) * 1e6
    dv = tr.to_numpy() * vol
    same_bars, n_bars = True, 0
    for k in range(tr.shape[1]):
        a, b = T.dollar_bar_closes(dv[:, k], 300), afml.dollar_bars(dv[:, k], 300)
        same_bars &= np.array_equal(a, b)
        n_bars += len(a)
    res["dollar_bars"] = {
        "equal": bool(same_bars),
        "bars": n_bars,
        "etfs": int(tr.shape[1]),
        "input": "synthetic prices x made-up volume",
    }
    p = np.linspace(0.0, 1.0, 1001)
    res["bet_size"] = bool(np.array_equal(walk.bet_size(p), afml.bet_size(p)))
    group = lab["col"].to_numpy() * 2 + (lab["side"].to_numpy() > 0)
    v = rng.random(len(lab))
    res["shuffle_within"] = bool(
        np.array_equal(
            walk.shuffle_within(v, group, np.random.default_rng(1)),
            afml.shuffle_within(v, group, np.random.default_rng(1)),
        )
    )
    m = lab["p0"].to_numpy() < np.sort(lab["p0"].to_numpy())[min(3000, len(lab) - 1)]
    pk = rng.random(int(m.sum()))
    args = (pk, group[m], lab["side"].to_numpy()[m], lab["p0"].to_numpy()[m])
    res["past_quantile_keep"] = {
        "equals_brute_force": bool(
            np.array_equal(T.past_keep_slow(*args), afml.past_quantile_keep(*args))
        ),
        "equals_triage": bool(
            np.array_equal(T.past_keep(*args), afml.past_quantile_keep(*args))
        ),
        "trades": int(m.sum()),
    }
    rot_a, rot_b = T.Rotation(group, lab["p0"].to_numpy()), afml.SideRotation(
        group, lab["p0"].to_numpy()
    )
    keep = rng.random(len(lab)) < 0.7
    res["side_rotation"] = bool(
        all(
            np.array_equal(rot_a.draw(keep, u), rot_b.draw(keep, u))
            for u in (0.1, 0.37, 0.5, 0.9)
        )
    )
    res["all_equal"] = bool(
        res["first_oos_year"]
        and res["cusum_events"]["equal"]
        and res["side_labels"]["equal"]
        and res["ffd"]["equal"]
        and res["ffd"]["weights_equal_every_d"]
        and res["purged_folds"]["equal"]
        and res["uniqueness"]["package_equals_triage_fast_bitwise"]
        and res["uniqueness"]["package_close_to_g49_loop"]
        and res["dollar_bars"]["equal"]
        and res["bet_size"]
        and res["shuffle_within"]
        and res["past_quantile_keep"]["equals_brute_force"]
        and res["past_quantile_keep"]["equals_triage"]
        and res["side_rotation"]
    )
    res["env"] = T.env()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "equivalence.json").write_text(
        json.dumps(res, indent=1, default=float) + "\n"
    )
    print(json.dumps(res, indent=1, default=float))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["equivalence", "subset", "compare", "reads"])
    ap.add_argument("-w", "--workers", type=int, default=3)
    a = ap.parse_args()
    if a.cmd == "equivalence":
        cmd_equivalence()
    elif a.cmd == "subset":
        cmd_subset(a.workers)
    elif a.cmd == "compare":
        compare()
    else:
        cmd_reads()


if __name__ == "__main__":
    main()
