# 2026-12-04: created by researcher afml-etf-meta, assignment G55 (owner decisions DX72-DX74).
"""Step 8 controls (H), (I), (J) and the negative control of model one (plan.md s.8, s.12 Q and U).

Only planted or shuffled labels are scored. Rows are appended as draws finish; a rerun skips them.

    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/controls_items.py smoke
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/controls_items.py items <cache.pkl> <label> [workers]
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/controls_items.py negative <cache.pkl> <label> [workers]
    PYTHONPATH=. python knowledge/studies/2026-12-04_afml_two_model/controls_items.py summary
"""

from __future__ import annotations

import pickle
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed

import base  # first: it puts the G49 and G52 study folders on the path
import control
import features_a
import features_c
import loader
import model
import numpy as np
import pandas as pd
import panel
import reads
import walk
from scipy.stats import norm
from sklearn.metrics import roc_auc_score

ITEMS = ("H", "I", "J")
DRAWS = 20
PASS_HITS = 16
IC = 0.05
SPREAD = 0.04  # dispersion of the planted per-ETF up-rate offset
BLOCK = 21
FIRST_OOS = 2006
AUC_BAND = (0.49, 0.51)
MAX_TIMING = 0.25
VOL_FLOOR = 0.05
OUT = base.HERE / "data" / "controls_items.csv"
NEG = base.HERE / "data" / "controls_negative.csv"
_STATE = {}


def block_source(n_days: int, rng, replace: bool = False) -> np.ndarray:
    """The source date of each date: whole 21-session blocks, permuted (plan.md s.12 Q) or, with ``replace``,
    each drawn at random with replacement (s.12 AA). The last dates that fill no block keep their own.
    """
    source = np.arange(n_days)
    blocks = n_days // BLOCK
    order = rng.integers(0, blocks, blocks) if replace else rng.permutation(blocks)
    source[: blocks * BLOCK] = (order[:, None] * BLOCK + np.arange(BLOCK)).ravel()
    return source


def shuffle_blocks(
    ev: pd.DataFrame, n_days: int, rng, replace: bool = False
) -> pd.DataFrame:
    """Labels moved between dates in whole 21-session blocks, the same moves for every ETF. The event keeps
    its date and ETF; the label and its length come from the source date. No source, no event.
    """
    source = block_source(n_days, rng, replace)
    have = ev.assign(length=ev["p1"] - ev["p0"])[["p0", "col", "y", "length"]].rename(
        columns={"p0": "src"}
    )
    out = (
        ev.drop(columns=["y"])
        .assign(src=source[ev["p0"].to_numpy()])
        .merge(have, on=["src", "col"], how="inner")
    )
    out["p1"] = out["p0"] + out["length"]
    out = out[out["p1"] < n_days].drop(columns=["src", "length"]).reset_index(drop=True)
    out["uniq"] = walk.uniqueness(
        out["col"].to_numpy(), out["p0"].to_numpy(), out["p1"].to_numpy()
    )
    return out


def plant_offset(ev: pd.DataFrame, rng) -> pd.DataFrame:
    """(H) after shuffling: a fixed up-rate offset per ETF, N(0, 0.04), by relabelling events one by one."""
    y = ev["y"].to_numpy().copy()
    for c in np.unique(ev["col"]):
        i = np.flatnonzero(ev["col"].to_numpy() == c)
        up = y[i] == 1
        p, d = up.mean(), rng.normal(0.0, SPREAD)
        if d > 0 and p < 1:
            turn = i[~up][rng.random((~up).sum()) < min(d / (1 - p), 1.0)]
            y[turn] = 1
        elif d < 0 and p > 0 and (~up).any():
            turn = i[up][rng.random(up.sum()) < min(-d / p, 1.0)]
            y[turn] = rng.choice(y[i][~up], size=len(turn))
    return ev.assign(y=y)


def signal(built: dict, ev: pd.DataFrame, item: str) -> np.ndarray:
    """The planted signal: 0 where it is missing, then standardised."""
    at = (ev["p0"].to_numpy(), ev["col"].to_numpy())
    own = built["own"]
    if item == "J":
        s = own["s1"].to_numpy()[at]
    else:
        m = own["mom63"].to_numpy()[at]
        s = (m - np.nanmean(m)) / np.nanstd(m) * np.sign(own["vr63"].to_numpy()[at] - 1)
    # unit variance after filling, so the planted correlation holds over all events
    s = np.nan_to_num((s - np.nanmean(s)) / np.nanstd(s))
    return (s - s.mean()) / s.std()


def plant_signal(
    ev: pd.DataFrame, s: np.ndarray, shape: tuple, rng, ic: float = IC
) -> pd.DataFrame:
    """(I), (J): labels replaced by a latent normal with the real label shares, correlated ``ic`` with ``s``;
    its noise is AR(1) per ETF with a 21-session half-life, like the overlap of the labels.
    """
    y = ev["y"].to_numpy()
    share = np.array([(y == k).mean() for k in model.CLASSES])
    edges = norm.ppf(np.cumsum(share)[:-1])
    g = np.random.default_rng(0).standard_normal(1_000_000)
    kept = np.corrcoef(np.digitize(g, edges), g)[
        0, 1
    ]  # correlation left after cutting into 3 labels
    rho = ic / kept
    noise = control.ar1(rng, *shape, BLOCK)[ev["p0"].to_numpy(), ev["col"].to_numpy()]
    latent = rho * s + np.sqrt(1 - rho**2) * noise
    return ev.assign(y=np.digitize(latent, edges) - 1)


def item_family(item: str, frames: dict) -> dict:
    names = {"H": [panel.EFFECT], "I": list(panel.PERIOD), "J": ["s1"]}[item]
    return {
        "logistic": panel.related(list(frames["logistic"]), names),
        "hgb": [n for n in names if n in frames["hgb"]],
    }


def one_item(task: tuple) -> list:
    item, draw = task
    built, real, label = _STATE["built"], _STATE["ev"], _STATE["label"]
    cal, shape = built["data"]["tr"].index, built["data"]["tr"].shape
    seed = [walk.SEED, base.LABELS.index(label), 10 + ITEMS.index(item), draw]
    rng = np.random.default_rng(seed)
    if item == "H":
        ev = plant_offset(shuffle_blocks(real, shape[0], rng), rng)
        realized = np.nan
    else:
        s = signal(built, real, item)
        ev = plant_signal(real, s, shape, rng)
        realized = float(np.corrcoef(s, ev["y"])[0, 1])
    trees, linear = panel.matrices(built, ev)
    frames = {"logistic": linear, "hgb": trees}
    group = {item: item_family(item, frames)}
    permute, drop = (group, {}) if item == "H" else ({}, group)
    rows = model.importance(frames, ev, reads.folds(ev, cal), permute, drop, seed)
    return [
        {"label": label, "draw": draw, "realized_corr": realized, **r} for r in rows
    ]


def walk_forward(
    frames: dict, ev: pd.DataFrame, cal: pd.DatetimeIndex, first: int
) -> dict:
    """Annual expanding refits; kind -> (events x 3) out-of-sample probabilities, NaN before ``first``."""
    y = ev["y"].to_numpy(int)
    year = ev["t0"].dt.year.to_numpy()
    out = {}
    for kind, frame in frames.items():
        x = frame.to_numpy(np.float64 if kind == "logistic" else np.float32)
        p = np.full((len(ev), 3), np.nan)
        for target in range(first, cal[-1].year + 1):
            train = (ev["p1"] < walk.year_start(cal, target) - walk.EMBARGO).to_numpy()
            test = year == target
            if test.any():
                m = model.Model3(kind).fit(x[train], y[train], model.weights(ev[train]))
                p[test] = m.proba(x[test])
        out[kind] = p
    return out


def timing_sharpe(built: dict, signals: pd.DataFrame) -> float:
    """Model-one book, equal size (plan.md s.5, no costs, no holding rule): annualised Sharpe of the timing
    part of its return, sum_i (w - mean w_i)(r next day - mean r_i). ``signals``: p0, col, p1, side.
    """
    data = built["data"]
    shape, cal = data["tr"].shape, data["tr"].index
    total, count = np.zeros(shape), np.zeros(shape)
    for p0, p1, c, side in signals[["p0", "p1", "col", "side"]].to_numpy():
        total[int(p0) : int(p1), int(c)] += side
        count[int(p0) : int(p1), int(c)] += 1
    a = total / np.maximum(count, 1)
    sig = np.maximum(data["sigma"].to_numpy() * np.sqrt(base.YEAR), VOL_FLOOR)
    inverse = np.where(data["eligible"].to_numpy(), 1 / sig, 0.0)
    w = np.nan_to_num(
        a * inverse / np.maximum(inverse.sum(axis=1, keepdims=True), 1e-12)
    )
    week = cal.to_period("W")
    last = np.append(week[1:] != week[:-1], True)
    held = (
        pd.DataFrame(np.where(last[:, None], w, np.nan)).ffill().fillna(0.0).to_numpy()
    )
    start = int(signals["p0"].min())
    r = np.nan_to_num(data["excess"].to_numpy())[start + 1 :]
    h = held[start:-1]
    daily = ((h - h.mean(axis=0)) * (r - r.mean(axis=0))).sum(axis=1)
    return float(daily.mean() / daily.std() * np.sqrt(base.YEAR))


def within_etf_auc(
    col: np.ndarray, y: np.ndarray, score: np.ndarray, w: np.ndarray
) -> tuple:
    """For each ETF, the AUC between its own +1 and -1 events; then the mean over ETFs, each weighted by
    the uniqueness of those events. An ETF whose events lack either sign is skipped (plan.md s.12 U).
    Returns (AUC, ETFs used, ETFs skipped)."""
    values, sizes, skipped = [], [], 0
    for c in np.unique(col):
        use = (col == c) & (y != 0)
        up = y[use] == 1
        if not (up.any() and (~up).any()):
            skipped += 1
            continue
        values.append(roc_auc_score(up, score[use], sample_weight=w[use]))
        sizes.append(w[use].sum())
    return float(np.average(values, weights=sizes)), len(values), skipped


def one_negative(draw: int) -> list:
    """One draw of the first design (block permutation, plan.md s.12 Q and U)."""
    built, real, label = _STATE["built"], _STATE["ev"], _STATE["label"]
    rng = np.random.default_rng([walk.SEED, base.LABELS.index(label), 20, draw])
    return score_negative(
        shuffle_blocks(real, len(built["data"]["tr"].index), rng), draw
    )


def score_negative(ev: pd.DataFrame, draw: int) -> list:
    """Model one on the shuffled labels ``ev``: yearly walk-forward, AUC within ETF and pooled, and the
    Sharpe of the timing part of its book."""
    built, real, label = _STATE["built"], _STATE["ev"], _STATE["label"]
    cal = built["data"]["tr"].index
    trees, linear = panel.matrices(built, ev)
    probs = walk_forward({"logistic": linear, "hgb": trees}, ev, cal, _STATE["first"])
    rows = []
    for kind, p in probs.items():
        score = p[:, 2] - p[:, 0]
        test = np.isfinite(score)
        col, y, w = (ev[c].to_numpy()[test] for c in ("col", "y", "uniq"))
        within, used, skipped = within_etf_auc(col, y, score[test], w)
        signed = y != 0
        pooled = roc_auc_score(
            y[signed] == 1, score[test][signed], sample_weight=w[signed]
        )
        oos = ev[test][["p0", "col"]].assign(side=np.sign(score[test]))
        # a signal at (date, ETF) lives until the barrier of the real price path
        signals = oos.merge(real[["p0", "col", "p1"]], on=["p0", "col"], how="inner")
        rows.append(
            {
                "label": label,
                "draw": draw,
                "model": kind,
                "auc_within": within,  # the line applies to this one
                "auc_pooled": float(pooled),  # reported, no line
                "etfs_used": used,
                "etfs_skipped": skipped,
                "timing_sharpe": timing_sharpe(built, signals),
            }
        )
    return rows


def _init(path: str, label: str, first: int) -> None:
    with open(path, "rb") as f:
        built = pickle.load(f)
    _STATE.update(
        built=built,
        ev=base.events(built["data"], label, built["classes"]),
        label=label,
        first=first,
    )


def _run(function, tasks: list, out, path: str, label: str, workers: str) -> None:
    with ProcessPoolExecutor(
        int(workers), initializer=_init, initargs=(path, label, FIRST_OOS)
    ) as pool:
        futures = [pool.submit(function, t) for t in tasks]
        for n, future in enumerate(as_completed(futures), 1):
            pd.DataFrame(future.result()).to_csv(
                out, mode="a", header=not out.exists(), index=False, float_format="%.8g"
            )
            print(label, out.stem, f"{n}/{len(tasks)}", flush=True)


def items(path: str, label: str, workers: str = "5") -> None:
    done = set()
    if OUT.exists():
        done = {
            tuple(r)
            for r in loader.results(OUT.name)[["label", "group", "draw"]]
            .to_numpy()
            .tolist()
        }
    tasks = [(i, d) for i in ITEMS for d in range(DRAWS) if (label, i, d) not in done]
    _run(one_item, tasks, OUT, path, label, workers)


def negative(path: str, label: str, workers: str = "4") -> None:
    done = set()
    if NEG.exists():
        done = {
            tuple(r)
            for r in loader.results(NEG.name)[["label", "draw"]].to_numpy().tolist()
        }
    _run(
        one_negative,
        [d for d in range(DRAWS) if (label, d) not in done],
        NEG,
        path,
        label,
        workers,
    )


def summary() -> None:
    if OUT.exists():
        r = loader.results(OUT.name)
        hit = r.assign(pos=r["lo"] > 0).groupby(["label", "group", "draw"])["pos"].all()
        out = hit.groupby(["label", "group"]).agg(["sum", "size"]).reset_index()
        out["pass"] = (out["size"] == DRAWS) & (out["sum"] >= PASS_HITS)
        out.to_csv(base.HERE / "data" / "controls_items_summary.csv", index=False)
        print(out.to_string(index=False))
    if NEG.exists():
        r = loader.results(NEG.name)
        out = (
            r.groupby(["label", "model"])
            .agg(
                auc_within=("auc_within", "mean"),
                auc_pooled=("auc_pooled", "mean"),
                etfs_used_min=("etfs_used", "min"),
                etfs_skipped_max=("etfs_skipped", "max"),
                timing_sharpe=("timing_sharpe", "mean"),
                draws=("draw", "size"),
            )
            .reset_index()
        )
        out["pass"] = (
            (out["draws"] == DRAWS)
            & out["auc_within"].between(*AUC_BAND)
            & (out["timing_sharpe"].abs() <= MAX_TIMING)
        )
        out.to_csv(
            base.HERE / "data" / "controls_negative_summary.csv",
            index=False,
            float_format="%.4g",
        )
        print(out.to_string(index=False))


def made_up_built(n: int = 1900, k: int = 18) -> dict:
    """A small made-up stand-in for panel.build: random walks, real feature code where it needs no other data."""
    data, classes = features_c.made_up(n, k)
    data["rf"] = pd.Series(0.0, index=data["tr"].index)
    a = features_a.panels(data["tr"])
    own = {
        **a,
        **features_c.panels(data, classes, a, spy="E00"),
        **features_c.dummies(data["tr"], classes),
    }
    rng = np.random.default_rng(3)
    market = pd.DataFrame(
        rng.standard_normal((n, 3)).cumsum(axis=0),
        index=data["tr"].index,
        columns=["m1", "m2", "m3"],
    )
    return {"data": data, "classes": classes, "own": own, "market": market}


def smoke() -> None:
    """Every path on small made-up data, both labels, one draw each."""
    built = made_up_built()
    cal = built["data"]["tr"].index
    for label in base.LABELS:
        real = base.events(built["data"], label, built["classes"])
        _STATE.update(built=built, ev=real, label=label, first=cal[-1].year - 1)
        shuffled = shuffle_blocks(real, len(cal), np.random.default_rng(1))
        assert abs(shuffled["y"].eq(1).mean() - real["y"].eq(1).mean()) < 0.03
        assert (
            shuffled.merge(real, on=["p0", "col"])["y_x"]
            != shuffled.merge(real, on=["p0", "col"])["y_y"]
        ).mean() > 0.2
        planted = plant_signal(
            real,
            signal(built, real, "J"),
            built["data"]["tr"].shape,
            np.random.default_rng(2),
            ic=0.3,
        )
        assert (
            abs(np.corrcoef(signal(built, real, "J"), planted["y"])[0, 1] - 0.3) < 0.06
        )
        offset = plant_offset(shuffled, np.random.default_rng(4))
        spread = offset.groupby("col")["y"].apply(lambda v: (v == 1).mean()).std()
        assert (
            spread > shuffled.groupby("col")["y"].apply(lambda v: (v == 1).mean()).std()
        )
        for item in ITEMS:
            rows = one_item((item, 0))
            assert len(rows) == 2 and all(np.isfinite(r["value"]) for r in rows), rows
        rows = one_negative(0)
        assert len(rows) == 2 and all(0.3 < r["auc_within"] < 0.7 for r in rows), rows
        print(
            label,
            "smoke ok",
            pd.DataFrame(rows).drop(columns="label").to_dict("records"),
            flush=True,
        )
    # within-ETF AUC: perfect inside each ETF scores 1 whatever the ETF levels; a score that only tells
    # the ETFs apart scores 0.5 inside, though more than 0.5 pooled; an ETF with one sign only is skipped
    col = np.array([0, 0, 0, 0, 1, 1, 1, 1, 2, 2])
    y = np.array([1, -1, 1, -1, 1, 1, 1, -1, 1, 0])
    w = np.ones(len(y))
    level = np.where(col == 1, 10.0, -10.0)
    assert within_etf_auc(col, y, y + level, w) == (1.0, 2, 1)
    assert within_etf_auc(col, y, level, w) == (0.5, 2, 1)
    assert roc_auc_score(y[y != 0] == 1, level[y != 0]) > 0.5
    # the book's timing part is positive when the side is the sign of the next day's return
    r = built["data"]["excess"]
    perfect = base.events(built["data"], "cash", built["classes"])
    perfect = perfect[perfect["p0"] >= 1000]
    side = np.sign(
        r.shift(-5).rolling(5).sum().to_numpy()[perfect["p0"], perfect["col"]]
    )
    assert timing_sharpe(built, perfect.assign(p1=perfect["p0"] + 5, side=side)) > 1
    print("smoke ok")


if __name__ == "__main__":
    {"smoke": smoke, "items": items, "negative": negative, "summary": summary}[
        sys.argv[1]
    ](*sys.argv[2:])
