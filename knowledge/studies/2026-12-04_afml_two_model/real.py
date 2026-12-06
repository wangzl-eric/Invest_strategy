# 2026-12-06: created by researcher afml-etf-meta, assignment G55 (owner DX87; lead 11:15: the first real fit once
# the world builder is committed and main is merged; plan s.12 BE).
"""The real fit (plan s.4-s.7, s.12 BE): model one and model two walked forward on the real labels to 2021-12-31.

Model one (both kinds) is refitted each year from 2003 on the events whose label ended at least 21 sessions before
the year's first session, and scores that year's events; its reads start in 2006 (plan s.7). Model two (both kinds)
is refitted each year from 2006 on model one's out-of-sample signals of the same kind that ended before the same
cut, and gives q for that year's signals. The rule is ``null_worlds.fit_by_year``'s (``selftest``: equal to the
last bit); the fits only run in worker processes, one per (kind, year), and every fitted model is kept: the
random-price reference scores worlds with model one's models unchanged (plan s.12 BC).

Outputs go outside git while the job runs (PP-124), to this checkout's git-ignored ``data/ml_deliverables/g55/fit/``:
each fitted model as it finishes (a rerun after a stop fits only the rest), then per label and model
``oos_m1_<label>_<model>.parquet`` (one row per event: positions, dates, label, uniqueness, fit year, the three
probabilities, direction, and the two A5 reference scores) and ``oos_m2_<label>_<model>.parquet`` (one row per
signal), ``models_m1.pkl`` for the reference and ``run_meta_<label>.json``. Nothing about how good a prediction is
gets printed: the one real read is stage C (plan s.12 BC).

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/real.py selftest
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/real.py fit <label> [workers]
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/real.py fit-seen <label> [workers]   (plan s.12 BJ)
"""

from __future__ import annotations

import hashlib
import json
import os
import pickle
import platform
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import base  # first: it puts the G49 and G52 study folders on the path
import controls_items as items
import eda_a4
import features_e
import loader
import model
import model_two
import null_worlds
import numpy as np
import outputs
import pandas as pd
import panel
import scipy
import sklearn
import walk
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

ROOT = base.HERE.parents[2]
OUT = ROOT / "data" / "ml_deliverables" / "g55" / "fit"
OUT_SEEN = OUT.parent / "fit_seen"  # plan s.12 BJ: the seen data's fit
SEEN_CLOCK = "2025-09-30"  # plan step 7 and s.11: the seen data's clock (loader.py refuses later)
LOOKS = base.HERE / "data" / "looks.json"
FIRST_ONE = model_two.FIRST_ONE  # 2003: model one's first out-of-sample year (plan s.7)
FIRST_TWO = 2006  # model two's first out-of-sample year (plan s.7)
KINDS = ("logistic", "hgb")
_S = {}


class Model2:
    """Model two at G49's settings (``walk.MetaModel``): binary, the logistic one on the training rows' scaling;
    the tree model leaves out a column with no value in its training window (plan s.12 T, as ``model.Model3``).
    """

    def __init__(self, kind: str):
        self.kind = kind

    def fit(self, x: np.ndarray, y: np.ndarray, w: np.ndarray) -> "Model2":
        if self.kind == "logistic":
            self.scaler = StandardScaler().fit(x)
            self.model = LogisticRegression(C=1.0, max_iter=1000)
            self.model.fit(self.scaler.transform(x), y, sample_weight=w)
        else:
            self.keep = ~np.isnan(x).all(axis=0)
            self.model = HistGradientBoostingClassifier(**walk.HGB_PARAMS)
            self.model.fit(x[:, self.keep], y, sample_weight=w)
        assert tuple(self.model.classes_) == (0, 1)
        return self

    def predict(self, x: np.ndarray) -> np.ndarray:
        """P(meta = 1)."""
        if self.kind == "logistic":
            x = self.scaler.transform(x)
        else:
            x = x[:, self.keep]
        return self.model.predict_proba(x)[:, 1]


# --- the yearly refits in worker processes ---


def cuts(cal: pd.DatetimeIndex, years) -> dict:
    """Year -> the last label end a fit for that year may use is before this position (plan s.7: 21 sessions)."""
    return {y: walk.year_start(cal, y) - walk.EMBARGO for y in years}


def _init(path: str) -> None:
    with open(path, "rb") as f:
        _S.update(pickle.load(f))


def _fit(task: tuple) -> tuple:
    kind, year = task
    train = _S["p1"] < _S["cut"][year]
    x, y, u = _S["x"][kind][train], _S["y"][train], _S["w"][train]
    clock = time.process_time()
    if _S["stage"] == "m1":
        fitted = model.Model3(kind).fit(
            x, y, u / np.nanmean(u)
        )  # model.weights on the training rows
    else:
        fitted = Model2(kind).fit(
            x, y, u / u.mean()
        )  # the attribution weight, mean 1 on the training rows
    return kind, year, fitted, int(train.sum()), time.process_time() - clock


def walk_models(state: dict, folder: Path, tag: str, workers: int, log=print) -> tuple:
    """Every (kind, year) of ``state["tasks"]`` fitted in ``workers`` processes, the largest training sets first;
    each model is saved under ``folder`` as ``<tag>_<kind>_<year>.pkl`` as it finishes and loaded, not refitted,
    on a rerun. Returns (kind -> {year: model}, rows of training size and CPU seconds per fit).
    """
    folder.mkdir(parents=True, exist_ok=True)

    def path(kind, year):
        return folder / f"{tag}_{kind}_{year}.pkl"

    models = {k: {} for k in state["x"]}
    timing = []
    todo = []
    for kind, year in state["tasks"]:
        if path(kind, year).exists():
            with open(path(kind, year), "rb") as f:
                models[kind][year] = pickle.load(f)
        else:
            todo.append((kind, year))
    todo.sort(key=lambda t: (-int((state["p1"] < state["cut"][t[1]]).sum()), t[0]))
    if todo:
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            sp = Path(tmp) / "state.pkl"
            with open(sp, "wb") as f:
                pickle.dump(state, f, protocol=pickle.HIGHEST_PROTOCOL)
            start = time.time()
            with ProcessPoolExecutor(
                workers, initializer=_init, initargs=(str(sp),)
            ) as pool:
                futures = [pool.submit(_fit, t) for t in todo]
                for n, future in enumerate(as_completed(futures), 1):
                    kind, year, fitted, rows, cpu = future.result()
                    with open(path(kind, year), "wb") as f:
                        pickle.dump(fitted, f, protocol=pickle.HIGHEST_PROTOCOL)
                    models[kind][year] = fitted
                    timing.append(
                        {
                            "stage": tag,
                            "kind": kind,
                            "year": year,
                            "train_rows": rows,
                            "cpu_s": cpu,
                        }
                    )
                    log(
                        f"{tag} {kind} {year}: {rows:,} training rows, {cpu:.0f} s CPU; {n}/{len(todo)} done, "
                        f"{time.time() - start:.0f} s since start"
                    )
    for kind, year in state["tasks"]:
        assert year in models[kind], (kind, year)
    return models, timing


def m1_state(frames: dict, ev: pd.DataFrame, cal: pd.DatetimeIndex, first: int) -> dict:
    year = ev["t0"].dt.year.to_numpy()
    years = [y for y in range(first, cal[-1].year + 1) if (year == y).any()]
    return {
        "stage": "m1",
        "x": {
            k: f.to_numpy(np.float64 if k == "logistic" else np.float32)
            for k, f in frames.items()
        },
        "y": ev["y"].to_numpy(int),
        "w": ev["uniq"].to_numpy(float),
        "p1": ev["p1"].to_numpy(),
        "cut": cuts(cal, years),
        "tasks": [(k, y) for k in frames for y in years],
    }


def m2_state(made: dict, cal: pd.DatetimeIndex, first: int) -> dict:
    """One state for both kinds: each kind's own signals (model one of that kind) and features."""
    states = {}
    for kind, (s, x) in made.items():
        year = s["t0"].dt.year.to_numpy()
        years = [y for y in range(first, cal[-1].year + 1) if (year == y).any()]
        states[kind] = {
            "x": x.to_numpy(np.float64),  # as the model-two controls read it (reads.cv)
            "y": s["meta"].to_numpy(int),
            "w": s["w"].to_numpy(float),
            "p1": s["p1"].to_numpy(),
            "cut": cuts(cal, years),
            "years": years,
        }
    return states


def walk_two(
    made: dict,
    cal: pd.DatetimeIndex,
    first: int,
    folder: Path,
    tag: str,
    workers: int,
    log=print,
):
    """Model two of each kind on its own signals; kind -> (models by year, q per signal with NaN before ``first``)."""
    out, timing = {}, []
    for kind, st in m2_state(made, cal, first).items():
        state = {
            "stage": "m2",
            "x": {kind: st["x"]},
            **{k: st[k] for k in ("y", "w", "p1", "cut")},
        }
        state["tasks"] = [(kind, y) for y in st["years"]]
        models, t = walk_models(state, folder, tag, workers, log)
        timing += t
        s = made[kind][0]
        year = s["t0"].dt.year.to_numpy()
        q = np.full(len(s), np.nan)
        for y, fitted in models[kind].items():
            test = year == y
            q[test] = fitted.predict(st["x"][test])
        out[kind] = (models[kind], q)
    return out, timing


# --- the saved outputs ---


def m1_table(
    ev: pd.DataFrame, p: np.ndarray, models: dict, cal, ref_base, ref_tsmom
) -> pd.DataFrame:
    """Plan s.12 AJ item 1: one row per event; fit year and probabilities empty where no model scored it."""
    year = ev["t0"].dt.year.to_numpy()
    fitted = np.isin(year, list(models))
    out = ev[
        ["p0", "col", "ticker", "t0", "p1", "t1", "y", "uniq", "value", "sigma", "mu"]
    ].copy()
    out["fit_year"] = pd.Series(np.where(fitted, year, np.nan), index=out.index).astype(
        "Int64"
    )
    for j, c in enumerate(model.CLASSES):
        out[f"p_{c}"] = p[:, j]
    out["side"] = np.where(
        np.isfinite(p).all(axis=1), np.sign(p[:, 2] - p[:, 0]), np.nan
    )
    for j, c in enumerate(model.CLASSES):
        out[f"ref_base_{c}"] = ref_base[:, j]
    out["ref_tsmom"] = ref_tsmom
    return out


def m2_table(s: pd.DataFrame, q: np.ndarray, models: dict) -> pd.DataFrame:
    """Plan s.12 AJ item 2: one row per signal of model one (direction not 0)."""
    year = s["t0"].dt.year.to_numpy()
    fitted = np.isin(year, list(models))
    keep = [
        "p0",
        "col",
        "ticker",
        "t0",
        "p1",
        "t1",
        "side",
        "meta",
        "gain",
        "w",
        "value",
        "sigma",
        "mu",
    ]
    out = s[keep].copy()
    out["fit_year"] = pd.Series(np.where(fitted, year, np.nan), index=out.index).astype(
        "Int64"
    )
    out["q"] = q
    return out


def digest(*arrays) -> str:
    h = hashlib.sha256()
    for a in arrays:
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()


def frame_digest(frame) -> str:
    return hashlib.sha256(
        pd.util.hash_pandas_object(frame, index=True).to_numpy().tobytes()
    ).hexdigest()


def commit() -> tuple:
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT
    ).stdout.strip()
    lines = subprocess.run(
        ["git", "status", "--porcelain", "--", str(base.HERE)],
        capture_output=True,
        text=True,
        cwd=ROOT,
    ).stdout.splitlines()
    dirty = [
        x for x in lines if not x.endswith("data/looks.json")
    ]  # the look log is written by the run itself
    return head, bool(dirty)


def log_look(step: str, what: str, clock: str) -> None:
    """Plan s.14: one row per run that pairs real labels with features (the table rows 0-22 are in plan.md only)."""
    rows = json.loads(LOOKS.read_text()) if LOOKS.exists() else []
    rows.append(
        {
            "n": max([r["n"] for r in rows], default=22) + 1,
            "time_sgt": time.strftime("%Y-%m-%d %H:%M"),
            "step": step,
            "what": what,
            "data_to": clock,
            "commit": commit()[0],
        }
    )
    LOOKS.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n")


def fit(label: str, workers: str = "6") -> None:
    _fit_run(
        label,
        workers,
        base.CLOCK_TRAIN,
        OUT,
        f"real.py fit {label}",
        "模型一（2003 年起）和模型二（2006 年起）在真实标签上按年前推，两种模型；输出存 git 以外，不打印任何表现",
    )


def fit_seen(label: str, workers: str = "6") -> None:
    """Plan s.12 BJ: the same fit to the seen data's clock (2025-09-30), once; then the training years must equal
    the saved training fit to the last bit."""
    _fit_run(
        label,
        workers,
        SEEN_CLOCK,
        OUT_SEEN,
        f"real.py fit-seen {label}",
        "看过的数据（BJ 条）：同一套按年前推接着走到 2025-09-30，模型一 2003–2025、模型二 2006–2025，两种模型；输出存 git 以外，不打印任何表现",
    )
    same = same_as_train(label)
    (OUT_SEEN / f"same_as_train_{label}.json").write_text(
        json.dumps(same, indent=1) + "\n"
    )
    print(
        f"{label}: the training years equal the training fit to the last bit",
        flush=True,
    )


def same_as_train(label: str, train: Path = OUT, seen: Path = OUT_SEEN) -> dict:
    """Model one's three probabilities (test years to 2021) and model two's q (to 2021) of every event or signal of
    the training fit, found in the seen fit by (p0, col), equal to the last bit; counts only.
    """
    out = {}
    for st, cols in (("m1", [f"p_{c}" for c in model.CLASSES]), ("m2", ["q"])):
        for kind in KINDS:
            a = pd.read_parquet(train / f"oos_{st}_{label}_{kind}.parquet")
            b = pd.read_parquet(seen / f"oos_{st}_{label}_{kind}.parquet")
            b = b[(b["fit_year"] <= 2021).fillna(True).to_numpy(bool)]
            m = a.merge(
                b,
                on=["p0", "col"],
                how="left",
                suffixes=("", "_seen"),
                validate="one_to_one",
                indicator=True,
            )
            assert (m["_merge"] == "both").all(), f"{st} {kind}: a training row missing"
            for c in [*cols, "fit_year"]:
                x, y = (
                    m[k].to_numpy(dtype=float, na_value=np.nan)
                    for k in (c, f"{c}_seen")
                )
                assert np.array_equal(x, y, equal_nan=True), f"{st} {kind}: {c} moved"
            out[f"{st}_{kind}"] = {"training_rows": len(a), "seen_rows_to_2021": len(b)}
    return out


def _fit_run(
    label: str, workers: str, clock: str, out: Path, step: str, what: str
) -> None:
    assert label in base.LABELS
    OUT = out  # noqa: N806  (the body below is the training fit's, unchanged)
    final = [OUT / f"oos_m1_{label}_{k}.parquet" for k in KINDS] + [
        OUT / f"oos_m2_{label}_{k}.parquet" for k in KINDS
    ]
    if any(f.exists() for f in final):
        sys.exit(
            f"refused: the {label} fit has been run (plan s.14: one run; its outputs are in {OUT})"
        )
    head, dirty = commit()
    if dirty:
        sys.exit(
            "refused: the study folder has uncommitted changes; the fit runs on committed code only"
        )
    OUT.mkdir(parents=True, exist_ok=True)
    looks = json.loads(LOOKS.read_text()) if LOOKS.exists() else []
    if not any(
        r["step"] == step for r in looks
    ):  # a rerun after a stop is the same look
        log_look(step, what, clock)
    began = time.strftime("%Y-%m-%d %H:%M:%S")
    built = panel.build(clock)
    data, classes = built["data"], built["classes"]
    cal = data["tr"].index
    ev = base.events(data, label, classes)
    trees, linear = panel.matrices(built, ev)
    frames = {"logistic": linear, "hgb": trees}
    print(
        f"{label}: {len(ev):,} events, {linear.shape[1]} logistic and {trees.shape[1]} tree columns",
        flush=True,
    )
    models_dir = OUT / "models"
    m1, timing = walk_models(
        m1_state(frames, ev, cal, FIRST_ONE), models_dir, f"m1_{label}", int(workers)
    )
    probs = null_worlds.score_by_year(m1, frames, ev)
    ref_base = outputs.past_shares(ev, cal)
    side = eda_a4.tsmom_side(data["tr"], data["rf"]).to_numpy()
    ref_tsmom = side[ev["p0"].to_numpy(), ev["col"].to_numpy()]
    for kind, p in probs.items():
        m1_table(ev, p, m1[kind], cal, ref_base, ref_tsmom).to_parquet(
            OUT / f"oos_m1_{label}_{kind}.parquet"
        )
    store = null_worlds.store_of(m1, frames)
    null_worlds.save_models(OUT / f"models_m1_{label}.pkl", {label: store})
    stores = {}
    for lb in base.LABELS:
        if (OUT / f"models_m1_{lb}.pkl").exists():
            stores |= null_worlds.load_models(OUT / f"models_m1_{lb}.pkl")
    null_worlds.save_models(OUT / "models_m1.pkl", stores)
    events = loader.events(clock, features_e.EVENTS, "1999-01-01")
    calendar = model_two.to_next(
        cal, events.assign(day=pd.to_datetime(events["reference_date"]))
    )
    made = {}
    for kind, p in probs.items():
        s, t, lin = model_two.frame(built, ev, p, calendar)
        made[kind] = (s, lin if kind == "logistic" else t)
        print(
            f"{label} {kind}: {len(s):,} signals of model one, {made[kind][1].shape[1]} model-two columns",
            flush=True,
        )
    two, t2 = walk_two(made, cal, FIRST_TWO, models_dir, f"m2_{label}", int(workers))
    timing += t2
    for kind, (models, q) in two.items():
        m2_table(made[kind][0], q, models).to_parquet(
            OUT / f"oos_m2_{label}_{kind}.parquet"
        )
    meta = {
        "label": label,
        "began": began,
        "ended": time.strftime("%Y-%m-%d %H:%M:%S"),
        "commit": head,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scikit_learn": sklearn.__version__,
        "scipy": scipy.__version__,
        "seed": walk.SEED,
        "threads": {
            k: os.environ.get(k)
            for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
        },
        "workers": int(workers),
        "clock": clock,
        "data_sha256": {k: frame_digest(data[k]) for k in ("tr", "close", "rf")},
        "events_sha256": digest(
            *(ev[c].to_numpy() for c in ("p0", "col", "p1", "y", "uniq"))
        ),
        "columns": {k: list(f.columns) for k, f in frames.items()},
        "model_two_columns": {k: list(x.columns) for k, (_, x) in made.items()},
        "events": len(ev),
        "signals": {k: len(s) for k, (s, _) in made.items()},
        "first_oos": {"model_one": FIRST_ONE, "model_two": FIRST_TWO},
        "fits": timing,
    }
    (OUT / f"run_meta_{label}.json").write_text(json.dumps(meta, indent=1) + "\n")
    print(f"{label}: fit done; outputs in {OUT.relative_to(ROOT)}", flush=True)


def selftest() -> None:
    """On made-up data: the worker path equals ``null_worlds.fit_by_year`` / ``score_by_year`` to the last bit;
    ``Model2`` equals ``walk.MetaModel`` where no column is empty; model two's walk-forward equals a plain loop.
    """
    built = items.made_up_built(n=1400, k=10)
    data, classes = built["data"], built["classes"]
    cal = data["tr"].index
    rf = pd.Series(0.00008, index=cal)
    built = null_worlds.built_from(data["tr"], classes, built["market"], rf, "E00")
    ev = base.events(built["data"], "cash", classes)
    trees, linear = panel.matrices(built, ev)
    frames = {"logistic": linear, "hgb": trees}
    first = cal[-1].year - 2
    with tempfile.TemporaryDirectory() as tmp:
        m1, _ = walk_models(
            m1_state(frames, ev, cal, first), Path(tmp), "m1_t", 2, log=lambda *_: None
        )
        ref = null_worlds.fit_by_year(frames, ev, cal, first)
        got, want = null_worlds.score_by_year(
            m1, frames, ev
        ), null_worlds.score_by_year(ref, frames, ev)
        for kind in frames:
            assert np.array_equal(got[kind], want[kind], equal_nan=True), kind
        # a rerun loads the saved models and fits nothing
        again, timing = walk_models(
            m1_state(frames, ev, cal, first), Path(tmp), "m1_t", 2, log=lambda *_: None
        )
        assert not timing and all(set(again[k]) == set(m1[k]) for k in m1)
        days = pd.date_range(cal[0], cal[-1], freq="28D")
        events = pd.DataFrame(
            {
                "id": np.resize(features_e.EVENTS, len(days)),
                "scheduled": True,
                "day": days,
            }
        )
        calendar = model_two.to_next(cal, events)
        made = {}
        for kind, p in got.items():
            s, t, lin = model_two.frame(built, ev, p, calendar, spy="E00")
            made[kind] = (s, lin if kind == "logistic" else t)
        two, _ = walk_two(
            made, cal, first + 1, Path(tmp), "m2_t", 2, log=lambda *_: None
        )
        for kind, (s, x) in made.items():
            xs = x.to_numpy(np.float64)
            y, w = s["meta"].to_numpy(int), s["w"].to_numpy(float)
            year = s["t0"].dt.year.to_numpy()
            q = np.full(len(s), np.nan)
            for target in range(first + 1, cal[-1].year + 1):
                train = s["p1"].to_numpy() < walk.year_start(cal, target) - walk.EMBARGO
                test = year == target
                if test.any():
                    fitted = Model2(kind).fit(
                        xs[train], y[train], w[train] / w[train].mean()
                    )
                    q[test] = fitted.predict(xs[test])
                    if not np.isnan(xs[train]).all(axis=0).any():
                        meta = walk.MetaModel(kind).fit(
                            xs[train], y[train], w[train] / w[train].mean()
                        )
                        assert np.array_equal(meta.predict(xs[test]), q[test]), (
                            kind,
                            target,
                        )
            assert np.array_equal(two[kind][1], q, equal_nan=True), kind
            assert (
                np.isnan(q[year <= first]).all() and np.isfinite(q[year > first]).all()
            )
        table = m1_table(
            ev,
            got["hgb"],
            m1["hgb"],
            cal,
            outputs.past_shares(ev, cal),
            np.ones(len(ev)),
        )
        assert (
            table["fit_year"].notna().sum() == np.isfinite(got["hgb"]).all(axis=1).sum()
        )
    print("real selftest ok")


OUT_RAW = OUT.parent / "fit_raw"  # plan s.12 BH item 1, outside git as OUT


def fit_raw(label: str, workers: str = "6") -> None:
    """Plan s.12 BH item 1 (step 9 item 5): model one, both kinds, on the raw-unit columns (``features_raw``), the
    same walk forward from 2003 and the same events; model two is not refitted. Outputs outside git; one look.
    """
    import features_raw

    assert label in base.LABELS
    final = [OUT_RAW / f"oos_m1_{label}_{k}.parquet" for k in KINDS]
    if any(f.exists() for f in final):
        sys.exit(
            f"refused: the raw-unit {label} fit has been run (outputs in {OUT_RAW})"
        )
    head, dirty = commit()
    if dirty:
        sys.exit("refused: the study folder has uncommitted changes")
    OUT_RAW.mkdir(parents=True, exist_ok=True)
    step = f"real.py fit-raw {label}"
    looks = json.loads(LOOKS.read_text()) if LOOKS.exists() else []
    if not any(r["step"] == step for r in looks):
        log_look(
            step,
            "原始单位特征（第 9 步第 5 项，计划 BH 第 1 条）：模型一在真实标签上按年前推，两种模型；输出存 git 以外，不打印任何表现",
            base.CLOCK_TRAIN,
        )
    began = time.strftime("%Y-%m-%d %H:%M:%S")
    data_in = base.load(base.CLOCK_TRAIN)
    ext = panel.inputs(data_in)
    built = features_raw.to_raw(
        panel.assemble(data_in, ext, base.feats.peer_classes()), ext
    )
    data, classes = built["data"], built["classes"]
    cal = data["tr"].index
    ev = base.events(data, label, classes)
    trees, linear = panel.matrices(built, ev)
    frames = {"logistic": linear, "hgb": trees}
    m1, timing = walk_models(
        m1_state(frames, ev, cal, FIRST_ONE),
        OUT_RAW / "models",
        f"m1raw_{label}",
        int(workers),
    )
    probs = null_worlds.score_by_year(m1, frames, ev)
    ref_base = outputs.past_shares(ev, cal)
    side = eda_a4.tsmom_side(data["tr"], data["rf"]).to_numpy()
    ref_tsmom = side[ev["p0"].to_numpy(), ev["col"].to_numpy()]
    for kind, p in probs.items():
        m1_table(ev, p, m1[kind], cal, ref_base, ref_tsmom).to_parquet(
            OUT_RAW / f"oos_m1_{label}_{kind}.parquet"
        )
    meta = {
        "label": label,
        "began": began,
        "ended": time.strftime("%Y-%m-%d %H:%M:%S"),
        "commit": head,
        "workers": int(workers),
        "clock": base.CLOCK_TRAIN,
        "raw_columns": list(features_raw.OWN + features_raw.MARKET),
        "events_sha256": digest(
            *(ev[c].to_numpy() for c in ("p0", "col", "p1", "y", "uniq"))
        ),
        "columns": {k: list(f.columns) for k, f in frames.items()},
        "fits": timing,
    }
    (OUT_RAW / f"run_meta_{label}.json").write_text(json.dumps(meta, indent=1) + "\n")
    print(
        f"{label}: raw-unit fit done; outputs in {OUT_RAW.relative_to(ROOT)}",
        flush=True,
    )


if __name__ == "__main__":
    {"selftest": selftest, "fit": fit, "fit-raw": fit_raw, "fit-seen": fit_seen}[
        sys.argv[1]
    ](*sys.argv[2:])
