"""Positive control (plan.md s.6): a synthetic feature of known within-side IC on the real labels."""

from concurrent.futures import ProcessPoolExecutor, as_completed

import feats
import numpy as np
import pandas as pd
import reads
import walk
from scipy.signal import lfilter

KINDS = {"etf": 21, "date": 21, "level": 252}  # AR(1) half-life in sessions
ICS = (0.0, 0.02, 0.05, 0.10)
DRAWS = 20
PRIMARIES = ("trend", "reversion")
_STATE = {}


def ar1(rng, n: int, k: int, half_life: float) -> np.ndarray:
    phi = 0.5 ** (1 / half_life)
    e = rng.standard_normal((n, k)) * np.sqrt(1 - phi**2)
    e[0] = rng.standard_normal(k)
    return lfilter([1.0], [1.0, -phi], e, axis=0)


def synthetic(frame: pd.DataFrame, n_days: int, n_cols: int, kind: str, ic: float, rng):
    y = frame["meta"].to_numpy(float)
    z = (y - y.mean()) / y.std()
    p0, col = frame["p0"].to_numpy(), frame["col"].to_numpy()
    if kind == "etf":
        noise = ar1(rng, n_days, n_cols, KINDS[kind])[p0, col]
        return noise + ic / np.sqrt(1 - ic**2) * z
    noise = ar1(rng, n_days, 1, KINDS[kind])[p0, 0]
    m = pd.Series(z).groupby(p0).transform("mean").to_numpy()
    v = float(np.mean(m**2))
    return noise + ic / np.sqrt(v**2 - ic**2 * v) * m


def _init(state):
    _STATE.update(state)


def one(task: tuple) -> list:
    primary, side, kind, ic, draw = task
    frame, splits, months = _STATE[(primary, side)]
    seed = [
        walk.SEED,
        feats.PRIMARIES.index(primary),
        side + 1,
        list(KINDS).index(kind),
        int(ic * 1000),
        draw,
    ]
    rng = np.random.default_rng(seed)
    x = synthetic(frame, _STATE["n_days"], _STATE["n_cols"], kind, ic, rng)
    f = frame.assign(syn=x)
    features = feats.g49_features(primary) + ["syn"]
    rows = []
    for model in walk.MODELS:
        _, delta, w = reads.cv(f, splits, model, features, {"syn": ["syn"]}, seed)
        value, lo, hi = months.ratio(w * delta["syn"], w)
        rows.append(
            {
                "primary": primary,
                "side": side,
                "kind": kind,
                "ic": ic,
                "draw": draw,
                "model": model,
                "mda": value,
                "lo": lo,
                "hi": hi,
                "realized_corr": float(np.corrcoef(x, f["meta"])[0, 1]),
            }
        )
    return rows


def run(
    state: dict, path, workers: int = 4, primaries=PRIMARIES, kinds=tuple(KINDS)
) -> None:
    done = set()
    if path.exists():
        old = pd.read_csv(path)
        done = {
            tuple(r)
            for r in old[["primary", "side", "kind", "ic", "draw"]].to_numpy().tolist()
        }
    tasks = [
        (p, s, k, ic, d)
        for k in kinds
        for d in range(DRAWS)
        for ic in ICS
        for p in primaries
        for s in (1, -1)
        if (p, s, k, ic, d) not in done
    ]
    with ProcessPoolExecutor(workers, initializer=_init, initargs=(state,)) as pool:
        futures = [pool.submit(one, t) for t in tasks]
        for n, fut in enumerate(as_completed(futures), 1):
            pd.DataFrame(fut.result()).to_csv(
                path,
                mode="a",
                header=not path.exists(),
                index=False,
                float_format="%.8g",
            )
            if n % 80 == 0:
                print(f"{n}/{len(tasks)}", flush=True)


def summary(path) -> pd.DataFrame:
    r = pd.read_csv(path)
    hit = (
        r.assign(pos=r["lo"] > 0)
        .groupby(["primary", "side", "kind", "ic", "draw"])
        .agg(both=("pos", "all"), n=("pos", "size"))
    )
    assert (hit["n"] == 2).all()
    return (
        hit.groupby(["primary", "side", "kind", "ic"])["both"]
        .agg(["sum", "size"])
        .reset_index()
    )
